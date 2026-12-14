from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT / "scripts"


def run_step(title: str, cmd: list[str]) -> None:
    print(f"\n==> {title}", flush=True)
    subprocess.run(cmd, check=True, cwd=str(ROOT))


def main() -> None:
    model_tier = sys.argv[1] if len(sys.argv) > 1 else "maia3-23m"
    if model_tier not in ("maia3-5m", "maia3-23m", "maia3-79m", "maia3-79m-history"):
        print("Usage: python scripts/setup.py [maia3-5m | maia3-23m | maia3-79m | maia3-79m-history]")
        sys.exit(1)

    py = sys.executable
    if model_tier == "maia3-79m-history":
        run_step(
            "1/3 Downloading maia3-79m.fp16.history.onnx from Hugging Face",
            [py, str(SCRIPTS_DIR / "download_model.py"), "maia3-79m.fp16.history.onnx"],
        )
        run_step(
            "2/3 Running pure-4D NPU/CPU graph surgery on maia3-79m history variant",
            [
                py,
                str(SCRIPTS_DIR / "surgery_maia3_npu.py"),
                "models/maia3-79m.fp16.history.onnx",
                "models/maia3-79m.history.npu4d.onnx",
            ],
        )
    else:
        run_step(
            f"1/3 Downloading {model_tier}.fp32.onnx from Hugging Face",
            [py, str(SCRIPTS_DIR / "download_model.py"), f"{model_tier}.fp32.onnx"],
        )
        run_step(
            f"2/3 Running pure-4D NPU/CPU graph surgery on {model_tier}",
            [py, str(SCRIPTS_DIR / "surgery_maia3_npu.py"), model_tier],
        )
    run_step(
        "3/3 Downloading latest Stockfish referee engine",
        [py, str(SCRIPTS_DIR / "download_stockfish.py")],
    )
    print("\n[OK] All models & Stockfish are ready! Run `start.ps1` or uvicorn to play.")


if __name__ == "__main__":
    main()
