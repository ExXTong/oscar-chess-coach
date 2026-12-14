from __future__ import annotations

import sys
from pathlib import Path
from huggingface_hub import HfApi, hf_hub_download

REPO_ID = "bqrio/maia3-onnx"
MODELS_DIR = Path(__file__).resolve().parent.parent / "models"


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    api = HfApi()
    files = api.list_repo_files(REPO_ID)
    print(f"Files in {REPO_ID}:")
    for f in files:
        print("  -", f)

    # Download README if present
    for readme_name in ("README.md", "readme.md"):
        if readme_name in files:
            p = hf_hub_download(
                repo_id=REPO_ID,
                filename=readme_name,
                local_dir=str(MODELS_DIR),
            )
            print(f"Downloaded {readme_name} -> {p}")
            break

    # Pick preferred model: maia3-5m.fp16.onnx or maia3-5m.onnx (small, fast, ideal for local NPU/CPU)
    preferred = [
        "maia3-5m.fp16.onnx",
        "maia3-5m.onnx",
        "maia3-23m.fp16.onnx",
    ]
    target = None
    if len(sys.argv) > 1:
        target = sys.argv[1]
    else:
        for cand in preferred:
            if cand in files:
                target = cand
                break
        if target is None:
            onnx_files = [f for f in files if f.endswith(".onnx")]
            if onnx_files:
                target = onnx_files[0]

    if not target:
        print("No ONNX file found in repo.")
        sys.exit(1)

    print(f"Downloading {target} ...")
    model_path = hf_hub_download(
        repo_id=REPO_ID,
        filename=target,
        local_dir=str(MODELS_DIR),
    )
    print(f"Saved model -> {model_path}")

    # Download external data file if present (e.g. .onnx_data or .data)
    for ext in (".data", "_data", ".onnx_data"):
        cand = target + ext
        if cand in files:
            dp = hf_hub_download(
                repo_id=REPO_ID,
                filename=cand,
                local_dir=str(MODELS_DIR),
            )
            print(f"Saved external data -> {dp}")

    # Also download any json/txt metadata files (e.g. moves vocab)
    for f in files:
        if f.endswith(".json") and "/" not in f:
            jp = hf_hub_download(
                repo_id=REPO_ID,
                filename=f,
                local_dir=str(MODELS_DIR),
            )
            print(f"Saved metadata -> {jp}")


if __name__ == "__main__":
    main()
