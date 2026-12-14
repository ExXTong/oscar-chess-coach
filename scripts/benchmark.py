from __future__ import annotations

import importlib.metadata
import json
import platform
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
POSITIONS_FILE = ROOT / "benchmarks" / "positions.json"
sys.path.insert(0, str(ROOT))

from backend.maia_engine import _mirror_move, _move_to_index, encode_board
from backend.stockfish_engine import _find_stockfish_bin


def load_positions() -> list[tuple[str, int]]:
    raw = json.loads(POSITIONS_FILE.read_text(encoding="utf-8"))
    positions = raw.get("positions", raw) if isinstance(raw, dict) else raw
    return [(item["fen"], int(item.get("elo", 1500))) for item in positions]


TEST_FENS: list[tuple[str, int]] = load_positions()


def _eval_outputs(sess: ort.InferenceSession, board: chess.Board, elo: int):
    tokens, _ = encode_board(board)
    is_black = board.turn == chess.BLACK
    logits_m, logits_v = sess.run(
        None,
        {
            "tokens": tokens,
            "elo_self": np.array([float(elo)], dtype=np.float32),
            "elo_oppo": np.array([float(elo)], dtype=np.float32),
        },
    )
    mv_l = logits_m[0]
    scores = []
    for mv in board.legal_moves:
        cmv = _mirror_move(mv) if is_black else mv
        scores.append((mv.uci(), float(mv_l[_move_to_index(cmv)])))
    scores.sort(key=lambda x: -x[1])
    v = logits_v[0]
    ve = np.exp(v - np.max(v))
    vp = ve / np.sum(ve)
    wp = float(vp[2] + 0.5 * vp[1])
    return mv_l, scores[0][0], wp


def _run_single(kind: str, model_file: str, param: str) -> dict:
    path = MODELS_DIR / model_file
    if not path.exists():
        return {"error": f"Model not found: {model_file}"}

    # Only compare against original CPU FP32 reference if it genuinely exists
    tier = model_file.split(".")[0]
    ref_path = MODELS_DIR / f"{tier}.fp32.onnx"
    ref_sess = None
    if ref_path.exists():
        so_ref = ort.SessionOptions()
        so_ref.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
        so_ref.intra_op_num_threads = 4
        so_ref.log_severity_level = 3
        ref_sess = ort.InferenceSession(str(ref_path), sess_options=so_ref, providers=["CPUExecutionProvider"])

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
        so.add_provider_for_devices(devs, opts)
        sess = ort.InferenceSession(str(path), sess_options=so)
        label = f"Hexagon NPU (FP16) · {model_file}"
    else:
        return {"error": f"Unknown kind {kind}"}

    init_ms = (time.perf_counter() - t0) * 1000.0

    # Latency benchmark (warmup=5, iters=40)
    b0 = chess.Board(TEST_FENS[1][0])
    tok0, _ = encode_board(b0)
    feeds0 = {
        "tokens": tok0,
        "elo_self": np.array([1500.0], dtype=np.float32),
        "elo_oppo": np.array([1500.0], dtype=np.float32),
    }
    for _ in range(5):
        sess.run(None, feeds0)

    lats = []
    for _ in range(40):
        ts = time.perf_counter()
        sess.run(None, feeds0)
        lats.append((time.perf_counter() - ts) * 1000.0)
    arr = np.array(lats)

    # Consistency check across 20 positions (only if true FP32 reference exists)
    max_logit_err = None
    top1_str = "N/A"
    max_wp_err = None
    if ref_sess is not None:
        max_l = 0.0
        max_w = 0.0
        matches = 0
        for fen, elo in TEST_FENS:
            b = chess.Board(fen)
            rl, rmv, rwp = _eval_outputs(ref_sess, b, elo)
            tl, tmv, twp = _eval_outputs(sess, b, elo)
            max_l = max(max_l, float(np.max(np.abs(tl - rl))))
            max_w = max(max_w, abs(twp - rwp))
            if tmv == rmv:
                matches += 1
        max_logit_err = round(max_l, 4)
        top1_str = f"{matches}/{len(TEST_FENS)}"
        max_wp_err = round(max_w, 4)

    return {
        "label": label,
        "init_ms": round(init_ms, 1),
        "avg_ms": round(float(np.mean(arr)), 2),
        "p50_ms": round(float(np.percentile(arr, 50)), 2),
        "p95_ms": round(float(np.percentile(arr, 95)), 2),
        "qps": round(float(1000.0 / np.mean(arr)), 1),
        "max_logit_err": max_logit_err,
        "top1": top1_str,
        "max_wp_err": max_wp_err,
    }


def run_all(json_path: str | None = None) -> None:
    try:
        qnn_ver = importlib.metadata.version("onnxruntime-qnn")
    except Exception:
        qnn_ver = "not-installed"
    env = {
        "python": platform.python_version(),
        "os": platform.platform(),
        "arch": platform.machine(),
        "onnxruntime": ort.__version__,
        "onnxruntime_qnn": qnn_ver,
        "warmup": 5,
        "iters": 40,
        "positions": len(TEST_FENS),
    }
    report: dict = {
        "environment": env,
        "positions_file": str(POSITIONS_FILE.relative_to(ROOT)),
        "results": [],
        "stockfish": [],
    }
    print(
        f"ENV: Python={platform.python_version()} | OS={platform.platform()} | "
        f"Arch={platform.machine()} | ORT={ort.__version__} | ORT-QNN={qnn_ver}",
        flush=True,
    )

    cases = [
        ("cpu", "maia3-5m.fp32.onnx", "4"),
        ("cpu", "maia3-5m.npu4d.onnx", "4"),
        ("npu", "maia3-5m.npu4d.onnx", "default"),
        ("cpu", "maia3-23m.fp32.onnx", "4"),
        ("cpu", "maia3-23m.npu4d.onnx", "4"),
        ("npu", "maia3-23m.npu4d.onnx", "default"),
        ("cpu", "maia3-79m.fp32.onnx", "4"),
        ("cpu", "maia3-79m.npu4d.onnx", "4"),
        ("npu", "maia3-79m.npu4d.onnx", "default"),
    ]

    print("\n=== Maia-3 (5M / 23M / 79M) ONNX Benchmark (Batch=1, warmup=5, iters=40, 20-pos consistency) ===", flush=True)
    print(
        f"{'Backend / Model':<42} {'Init':>7} {'Avg':>7} {'P50':>7} {'P95':>7} {'QPS':>7} {'|Δlogit|':>9} {'Top-1':>7} {'|Δwp|':>7}",
        flush=True,
    )
    print("-" * 112, flush=True)

    for kind, model, param in cases:
        if not (MODELS_DIR / model).exists():
            continue
        proc = subprocess.run(
            [sys.executable, str(Path(__file__)), "--worker", kind, model, param],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            lines = [l for l in proc.stdout.strip().splitlines() if l.startswith("{")]
            if lines:
                r = json.loads(lines[-1])
                if "error" in r:
                    print(f"[{kind.upper()} {model}] {r['error']}", flush=True)
                    report["results"].append({"kind": kind, "model": model, "param": param, "error": r["error"]})
                else:
                    report["results"].append({"kind": kind, "model": model, "param": param, **r})
                    l_err = f"{r['max_logit_err']:.4f}" if r["max_logit_err"] is not None else "N/A"
                    w_err = f"{r['max_wp_err']:.4f}" if r["max_wp_err"] is not None else "N/A"
                    print(
                        f"{r['label']:<42} {r['init_ms']:>7.1f} {r['avg_ms']:>7.2f} {r['p50_ms']:>7.2f} "
                        f"{r['p95_ms']:>7.2f} {r['qps']:>7.1f} {l_err:>9} {r['top1']:>7} {w_err:>7}",
                        flush=True,
                    )
        else:
            err_tail = (proc.stderr or proc.stdout or "").strip().splitlines()
            msg = err_tail[-1] if err_tail else f"exit code {proc.returncode}"
            print(f"[{kind.upper()} {model}] FAILED: {msg}", flush=True)
            report["results"].append({"kind": kind, "model": model, "param": param, "error": msg})

    sf_bin = _find_stockfish_bin()
    if sf_bin is not None:
        print("\n=== Stockfish Benchmark (1.0s per test) ===", flush=True)
        b = chess.Board("r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4")
        for threads in (1, 4, 8):
            eng = chess.engine.SimpleEngine.popen_uci(str(sf_bin))
            try:
                eng.configure({"Threads": threads, "Hash": 64})
                t0 = time.perf_counter()
                info = eng.analyse(b, chess.engine.Limit(time=1.0))
                dt = time.perf_counter() - t0
                nodes = info.get("nodes", 0)
                nps = info.get("nps", int(nodes / max(dt, 1e-6)))
                depth = info.get("depth", 0)
                score = info.get("score")
                score_white = score.white() if score is not None else None
                score_cp = (
                    int(score_white.score())
                    if score_white is not None and score_white.is_score()
                    else None
                )
                score_mate = (
                    int(score_white.mate())
                    if score_white is not None and score_white.is_mate()
                    else None
                )
                print(f"Stockfish ({threads}T): depth={depth}, nodes={nodes:,}, nps={nps:,}/s, score={score}", flush=True)
                report["stockfish"].append(
                    {
                        "threads": threads,
                        "depth": depth,
                        "nodes": nodes,
                        "nps": nps,
                        "score_cp_white": score_cp,
                        "score_mate_white": score_mate,
                    }
                )
            finally:
                eng.quit()

    if json_path:
        out = Path(json_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"\n[JSON] report written to {out}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--worker":
        try:
            res = _run_single(sys.argv[2], sys.argv[3], sys.argv[4])
        except Exception as e:
            res = {"error": f"{type(e).__name__}: {e}"}
        print(json.dumps(res, ensure_ascii=False), flush=True)
    else:
        json_path = None
        args = sys.argv[1:]
        if "--json" in args:
            idx = args.index("--json")
            if idx + 1 >= len(args):
                raise SystemExit("Usage: python scripts/benchmark.py [--json OUTPUT.json]")
            json_path = args[idx + 1]
        run_all(json_path=json_path)
