from __future__ import annotations

import json
import os
import platform
import shutil
import stat
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINES_DIR = ROOT / "engines" / "stockfish"
API_URL = "https://api.github.com/repos/official-stockfish/Stockfish/releases/latest"


def _pick_asset(assets: list[dict]) -> dict | None:
    sys_name = sys.platform
    arch = platform.machine().lower()
    is_arm64 = "arm" in arch or "aarch64" in arch

    if sys_name == "win32":
        pool = [a for a in assets if "windows" in a["name"].lower() and a["name"].lower().endswith(".zip")]
        prefs = ("armv8-dotprod", "arm64", "armv8", "aarch64") if is_arm64 else ("x86-64-avx2", "x86-64-sse41", "x86-64.zip")
    elif sys_name == "darwin":
        pool = [a for a in assets if "macos" in a["name"].lower() and (a["name"].lower().endswith(".tar") or a["name"].lower().endswith(".tar.gz"))]
        prefs = ("m1-apple-silicon", "apple-silicon", "arm64") if is_arm64 else ("x86-64-avx2", "x86-64-sse41", "x86-64")
    else:
        pool = [a for a in assets if "ubuntu" in a["name"].lower() and (a["name"].lower().endswith(".tar") or a["name"].lower().endswith(".tar.gz"))]
        prefs = ("armv8-dotprod", "arm64", "armv8", "aarch64") if is_arm64 else ("x86-64-avx2", "x86-64-sse41", "x86-64")

    for kw in prefs:
        for a in pool:
            if kw in a["name"].lower():
                return a
    return pool[0] if pool else None


def main() -> None:
    ENGINES_DIR.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(API_URL, headers={"User-Agent": "chess-coach-downloader"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        release = json.loads(resp.read().decode("utf-8"))

    tag = release.get("tag_name", "unknown")
    assets = release.get("assets", [])
    print(f"Latest Stockfish release: {tag} ({len(assets)} assets)")

    chosen = _pick_asset(assets)
    if chosen is None:
        raise RuntimeError(f"No Stockfish binary archive found for {sys.platform}/{platform.machine()}")

    archive_path = ENGINES_DIR / chosen["name"]
    print(f"Downloading {chosen['name']} ({chosen['size'] / 1024 / 1024:.1f} MB)...")
    dl_req = urllib.request.Request(
        chosen["browser_download_url"],
        headers={"User-Agent": "chess-coach-downloader"},
    )
    with urllib.request.urlopen(dl_req, timeout=180) as r, open(archive_path, "wb") as f:
        shutil.copyfileobj(r, f)

    print("Extracting...")
    if archive_path.suffix == ".zip":
        with zipfile.ZipFile(archive_path, "r") as zf:
            zf.extractall(ENGINES_DIR)
    else:
        with tarfile.open(archive_path, "r:*") as tf:
            tf.extractall(ENGINES_DIR)

    if sys.platform == "win32":
        bins = list(ENGINES_DIR.rglob("stockfish*.exe"))
        target_bin = ENGINES_DIR / "stockfish.exe"
    else:
        bins = [
            p for p in ENGINES_DIR.rglob("stockfish*")
            if p.is_file() and not p.suffix and p.name != "stockfish"
        ]
        target_bin = ENGINES_DIR / "stockfish"

    if not bins:
        raise RuntimeError("No Stockfish binary found after extraction")

    if bins[0] != target_bin:
        shutil.copy2(bins[0], target_bin)
    if sys.platform != "win32":
        st = os.stat(target_bin)
        os.chmod(target_bin, st.st_mode | stat.S_IEXEC)

    archive_path.unlink(missing_ok=True)
    print(f"[OK] Stockfish ready -> {target_bin} (from {chosen['name']})")


if __name__ == "__main__":
    main()
