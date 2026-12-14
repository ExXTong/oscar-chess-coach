from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import chess
import chess.engine
import numpy as np
import onnxruntime as ort

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
SF_EXE = ROOT / "engines" / "stockfish" / "stockfish.exe"

ORDER = "PNBRQKpnbrqk"


def make_sample_feeds() -> dict[str, np.ndarray]:
    b = chess.Board("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
    tok = np.zeros((1, 64, 12), dtype=np.float32)
    for sq in range(64):
        p = b.piece_at(sq)
        if p:
            tok[0, sq, ORDER.index(p.symbol())] = 1.0
    return {
        "tokens": tok,
        "elo_self": np.array([1500.0], dtype=np.float32),
        "elo_oppo": np.array([1500.0], dtype=np.float32),
    }


def _run_single(kind: str, model_file: str, param: str) -> dict:
    feeds = make_sample_feeds()
    path = MODELS_DIR / model_file
    if not path.exists():
        return {"error": f"Model not found: {model_file}"}

    # Reference CPU FP32 output for numerical accuracy check (match 5m vs 23m)
    so_ref = ort.SessionOptions()
    so_ref.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    so_ref.intra_op_num_threads = 4
    so_ref.log_severity_level = 3
    prefix = model_file.split(".")[0]
    ref_path = MODELS_DIR / f"{prefix}.fp32.onnx"
    ref_sess = ort.InferenceSession(str(ref_path if ref_path.exists() else path), sess_options=so_ref, providers=["CPUExecutionProvider"])
    ref_logits = ref_sess.run(None, feeds)[0]

    so = ort.SessionOptions()
    so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    so.log_severity_level = 3

    t0 = time.perf_counter()
    if kind == "cpu":
        threads = int(param)
        so.intra_op_num_threads = threads
        sess = ort.InferenceSession(str(path), sess_options=so, providers=["CPUExecutionProvider"])
        label = f"CPU ({threads}T) · {model_file}"
    elif kind == "npu":
        import onnxruntime_qnn as qnn

        try:
            ort.register_execution_provider_library(qnn.get_ep_name(), qnn.get_library_path())
        except Exception:
            pass
        devs = [
            d for d in ort.get_ep_devices()
            if d.ep_name == "QNNExecutionProvider" and d.device.type == ort.OrtHardwareDeviceType.NPU
        ]
        if not devs:
            return {"error": "No QNN NPU device found"}
        so.add_free_dimension_override_by_name("batch_size", 1)
        opts = {
            "htp_performance_mode": "burst",
            "enable_htp_fp16_precision": "1",
        }
        if param == "opt3":
            opts["htp_graph_finalization_optimization_mode"] = "3"
        so.add_provider_for_devices(devs, opts)
        sess = ort.InferenceSession(str(path), sess_options=so)
        label = f"Hexagon NPU (QNN HTP) · {model_file}"
    elif kind == "gpu":
        import onnxruntime_qnn as qnn

        try:
            ort.register_execution_provider_library(qnn.get_ep_name(), qnn.get_library_path())
        except Exception:
            pass
        devs = [
            d for d in ort.get_ep_devices()
            if d.ep_name == "QNNExecutionProvider" and d.device.type == ort.OrtHardwareDeviceType.GPU
        ]
        if not devs:
            return {"error": "No QNN GPU device found"}
        so.add_free_dimension_override_by_name("batch_size", 1)
        opts = {}
        if param in ("fp16", "fp32"):
            opts["qnn_gpu_precision_mode"] = param
        so.add_provider_for_devices(devs, opts)
        sess = ort.InferenceSession(str(path), sess_options=so)
        label = f"Adreno GPU (QNN-{param}) · {model_file}"
    else:
        return {"error": f"Unknown kind {kind}"}

    init_ms = (time.perf_counter() - t0) * 1000.0
    for _ in range(5):
        out = sess.run(None, feeds)

    iters = 40
    lat = []
    for _ in range(iters):
        ts = time.perf_counter()
        out = sess.run(None, feeds)
        lat.append((time.perf_counter() - ts) * 1000.0)

    arr = np.array(lat)
    max_err = float(np.max(np.abs(out[0] - ref_logits)))
    return {
        "label": label,
        "init_ms": round(init_ms, 1),
        "avg_ms": round(float(np.mean(arr)), 2),
        "p50_ms": round(float(np.percentile(arr, 50)), 2),
        "p95_ms": round(float(np.percentile(arr, 95)), 2),
        "qps": round(float(1000.0 / np.mean(arr)), 1),
        "max_err": round(max_err, 4),
    }


def run_all() -> None:
    cases = [
        ("cpu", "maia3-5m.fp32.onnx", "4"),
        ("cpu", "maia3-5m.npu4d.onnx", "4"),
        ("npu", "maia3-5m.npu4d.onnx", "default"),
        ("cpu", "maia3-23m.fp32.onnx", "4"),
        ("cpu", "maia3-23m.npu4d.onnx", "4"),
        ("npu", "maia3-23m.npu4d.onnx", "default"),
    ]

    print("=== Maia-3 5M vs 23M ONNX Benchmark (Batch=1) ===", flush=True)
    print(f"{'Backend / Model':<42} {'Init(ms)':>9} {'Avg(ms)':>9} {'P50(ms)':>9} {'P95(ms)':>9} {'QPS':>8} {'MaxErr':>9}", flush=True)
    print("-" * 100, flush=True)

    for kind, model, param in cases:
        proc = subprocess.run(
            [sys.executable, str(Path(__file__)), "--worker", kind, model, param],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            lines = [l for l in proc.stdout.strip().splitlines() if l.startswith("{")]
            if lines:
                r = json.loads(lines[-1])
                if "error" in r:
                    print(f"[{kind.upper()} {model} {param}] {r['error']}", flush=True)
                else:
                    print(
                        f"{r['label']:<42} {r['init_ms']:>9.1f} {r['avg_ms']:>9.2f} "
                        f"{r['p50_ms']:>9.2f} {r['p95_ms']:>9.2f} {r['qps']:>8.1f} {r['max_err']:>9.4f}",
                        flush=True,
                    )
            else:
                print(f"[{kind.upper()} {model} {param}] no output: {proc.stdout.strip()}", flush=True)
        else:
            err_tail = (proc.stderr or proc.stdout or "").strip().splitlines()
            msg = err_tail[-1] if err_tail else f"exit code {proc.returncode}"
            print(f"[{kind.upper()} {model} {param}] FAILED: {msg}", flush=True)

    if SF_EXE.exists():
        print("\n=== Stockfish 19 ARM64 Benchmark (1.0s per test) ===", flush=True)
        b = chess.Board("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        for threads in (1, 4, 8):
            eng = chess.engine.SimpleEngine.popen_uci(str(SF_EXE))
            try:
                eng.configure({"Threads": threads, "Hash": 64})
                t0 = time.perf_counter()
                info = eng.analyse(b, chess.engine.Limit(time=1.0))
                dt = time.perf_counter() - t0
                nodes = info.get("nodes", 0)
                nps = info.get("nps", int(nodes / max(dt, 1e-6)))
                depth = info.get("depth", 0)
                score = info.get("score")
                print(f"Stockfish 19 ({threads}T): depth={depth}, nodes={nodes:,}, nps={nps:,}/s, score={score}", flush=True)
            finally:
                eng.quit()


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--worker":
        try:
            res = _run_single(sys.argv[2], sys.argv[3], sys.argv[4])
        except Exception as e:
            res = {"error": f"{type(e).__name__}: {e}"}
        print(json.dumps(res, ensure_ascii=False), flush=True)
    else:
        run_all()
