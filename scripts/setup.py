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
    if model_tier not in ("maia3-5m", "maia3-23m", "maia3-79m"):
        print("Usage: python scripts/setup.py [maia3-5m | maia3-23m | maia3-79m]")
        sys.exit(1)

    py = sys.executable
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
