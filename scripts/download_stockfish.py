from __future__ import annotations

import json
import os
import platform
import shutil
import stat
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINES_DIR = ROOT / "engines" / "stockfish"
API_URL = "https://api.github.com/repos/official-stockfish/Stockfish/releases/latest"


def _pick_asset(
    assets: list[dict],
    sys_name: str | None = None,
    arch: str | None = None,
) -> dict | None:
    sys_name = sys_name or sys.platform
    arch = (arch or platform.machine()).lower()
    is_arm64 = any(k in arch for k in ("arm64", "aarch64", "armv8"))
    is_x86_64 = any(k in arch for k in ("x86_64", "amd64", "x64"))
    is_riscv64 = "riscv64" in arch

    if sys_name == "win32":
        platform_match = lambda n: "windows" in n and n.endswith(".zip")
    elif sys_name == "darwin":
        platform_match = lambda n: "macos" in n and n.endswith((".tar", ".tar.gz", ".tgz"))
    elif sys_name.startswith("linux"):
        platform_match = lambda n: ("linux" in n or "ubuntu" in n) and n.endswith((".tar", ".tar.gz", ".tgz"))
    else:
        return None

    pool = [a for a in assets if platform_match(a["name"].lower())]
    if not pool:
        return None

    if is_arm64:
        arch_tokens = ("arm64", "aarch64", "armv8", "apple-silicon", "m1")
    elif is_x86_64:
        arch_tokens = ("x86-64", "x86_64", "amd64", "x64")
    elif is_riscv64:
        arch_tokens = ("riscv64",)
    else:
        arch_tokens = ()

    for a in pool:
        name = a["name"].lower()
        if any(token in name for token in arch_tokens):
            return a

    # macOS ships a single universal build; other platforms must match an
    # explicit architecture, otherwise we could silently download the wrong
    # binary (e.g. Windows arm64 on x86_64).
    if sys_name == "darwin":
        for a in pool:
            if "universal" in a["name"].lower():
                return a
    return None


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
        available = ", ".join(a["name"] for a in assets)
        raise RuntimeError(
            f"No Stockfish binary archive found for {sys.platform}/{platform.machine()} "
            f"(available: {available})"
        )

    archive_path = ENGINES_DIR / chosen["name"]
    print(f"Downloading {chosen['name']} ({chosen['size'] / 1024 / 1024:.1f} MB)...")
    dl_req = urllib.request.Request(
        chosen["browser_download_url"],
        headers={"User-Agent": "chess-coach-downloader"},
    )
    with urllib.request.urlopen(dl_req, timeout=180) as r, open(archive_path, "wb") as f:
        shutil.copyfileobj(r, f)

    print("Extracting...")
    extract_dir = Path(tempfile.mkdtemp(prefix="stockfish-extract-", dir=ENGINES_DIR))
    target_bin = ENGINES_DIR / ("stockfish.exe" if sys.platform == "win32" else "stockfish")
    try:
        if archive_path.suffix == ".zip":
            with zipfile.ZipFile(archive_path, "r") as zf:
                zf.extractall(extract_dir)
        else:
            with tarfile.open(archive_path, "r:*") as tf:
                tf.extractall(extract_dir)

        if sys.platform == "win32":
            bins = list(extract_dir.rglob("stockfish*.exe"))
        else:
            bins = [
                p for p in extract_dir.rglob("stockfish*")
                if p.is_file() and not p.suffix
            ]

        if not bins:
            raise RuntimeError("No Stockfish binary found after extraction")

        shutil.copy2(bins[0], target_bin)
        if sys.platform != "win32":
            st = os.stat(target_bin)
            os.chmod(target_bin, st.st_mode | stat.S_IEXEC)
    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)
        archive_path.unlink(missing_ok=True)

    print(f"[OK] Stockfish ready -> {target_bin} (from {chosen['name']})")


if __name__ == "__main__":
    main()
