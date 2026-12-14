from __future__ import annotations

import json
import platform
import shutil
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINES_DIR = ROOT / "engines" / "stockfish"
API_URL = "https://api.github.com/repos/official-stockfish/Stockfish/releases/latest"


def main() -> None:
    ENGINES_DIR.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(API_URL, headers={"User-Agent": "chess-coach-downloader"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        release = json.loads(resp.read().decode("utf-8"))

    tag = release.get("tag_name", "unknown")
    assets = release.get("assets", [])
    print(f"Latest Stockfish release: {tag} ({len(assets)} assets)")

    is_arm64 = "arm" in platform.machine().lower() or "aarch64" in platform.machine().lower()
    win_assets = [a for a in assets if "windows" in a["name"].lower() and a["name"].lower().endswith(".zip")]
    for a in win_assets:
        print("  available:", a["name"])

    chosen = None
    if is_arm64:
        for kw in ("armv8-dotprod", "arm64", "armv8", "aarch64"):
            for a in win_assets:
                if kw in a["name"].lower():
                    chosen = a
                    break
            if chosen:
                break
    if chosen is None:
        for kw in ("x86-64-avx2", "x86-64-sse41", "x86-64.zip"):
            for a in win_assets:
                if kw in a["name"].lower():
                    chosen = a
                    break
            if chosen:
                break
    if chosen is None and win_assets:
        chosen = win_assets[0]

    if chosen is None:
        raise RuntimeError("No Windows zip asset found in latest Stockfish release")

    zip_path = ENGINES_DIR / chosen["name"]
    print(f"Downloading {chosen['name']} ({chosen['size'] / 1024 / 1024:.1f} MB)...")
    dl_req = urllib.request.Request(
        chosen["browser_download_url"],
        headers={"User-Agent": "chess-coach-downloader"},
    )
    with urllib.request.urlopen(dl_req, timeout=120) as r, open(zip_path, "wb") as f:
        shutil.copyfileobj(r, f)

    print("Extracting...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(ENGINES_DIR)

    # Locate the extracted .exe
    exes = list(ENGINES_DIR.rglob("stockfish*.exe"))
    if not exes:
        raise RuntimeError("No stockfish*.exe found after extraction")

    target_exe = ENGINES_DIR / "stockfish.exe"
    if exes[0] != target_exe:
        shutil.copy2(exes[0], target_exe)
    zip_path.unlink(missing_ok=True)
    print(f"[OK] Stockfish ready -> {target_exe} (from {chosen['name']})")


if __name__ == "__main__":
    main()
