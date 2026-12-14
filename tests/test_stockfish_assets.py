from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_downloader():
    path = ROOT / "scripts" / "download_stockfish.py"
    spec = importlib.util.spec_from_file_location("download_stockfish", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


NEW_ASSETS = [
    {"name": "stockfish-android-arm64-universal.tar.gz"},
    {"name": "stockfish-android-armv7-neon.tar.gz"},
    {"name": "stockfish-linux-arm64-universal.tar.gz"},
    {"name": "stockfish-linux-riscv64-universal.tar.gz"},
    {"name": "stockfish-linux-x86-64-universal.tar.gz"},
    {"name": "stockfish-macos-universal.tar.gz"},
    {"name": "stockfish-windows-arm64-universal.zip"},
    {"name": "stockfish-windows-x86-64-universal.zip"},
]

LEGACY_ASSETS = [
    {"name": "stockfish-ubuntu-x86-64-avx2.tar"},
    {"name": "stockfish-ubuntu-armv8-dotprod.tar"},
    {"name": "stockfish-macos-m1-apple-silicon.tar"},
    {"name": "stockfish-macos-x86-64-avx2.tar"},
    {"name": "stockfish-windows-x86-64-avx2.zip"},
    {"name": "stockfish-windows-armv8-dotprod.zip"},
]


def test_new_asset_names_select_correct_architecture():
    ds = _load_downloader()
    assert ds._pick_asset(NEW_ASSETS, "win32", "AMD64")["name"] == "stockfish-windows-x86-64-universal.zip"
    assert ds._pick_asset(NEW_ASSETS, "win32", "ARM64")["name"] == "stockfish-windows-arm64-universal.zip"
    assert ds._pick_asset(NEW_ASSETS, "darwin", "arm64")["name"] == "stockfish-macos-universal.tar.gz"
    assert ds._pick_asset(NEW_ASSETS, "darwin", "x86_64")["name"] == "stockfish-macos-universal.tar.gz"
    assert ds._pick_asset(NEW_ASSETS, "linux", "x86_64")["name"] == "stockfish-linux-x86-64-universal.tar.gz"
    assert ds._pick_asset(NEW_ASSETS, "linux", "aarch64")["name"] == "stockfish-linux-arm64-universal.tar.gz"
    assert ds._pick_asset(NEW_ASSETS, "linux", "riscv64")["name"] == "stockfish-linux-riscv64-universal.tar.gz"


def test_legacy_asset_names_still_work():
    ds = _load_downloader()
    assert ds._pick_asset(LEGACY_ASSETS, "win32", "AMD64")["name"] == "stockfish-windows-x86-64-avx2.zip"
    assert ds._pick_asset(LEGACY_ASSETS, "win32", "ARM64")["name"] == "stockfish-windows-armv8-dotprod.zip"
    assert ds._pick_asset(LEGACY_ASSETS, "darwin", "arm64")["name"] == "stockfish-macos-m1-apple-silicon.tar"
    assert ds._pick_asset(LEGACY_ASSETS, "darwin", "x86_64")["name"] == "stockfish-macos-x86-64-avx2.tar"
    assert ds._pick_asset(LEGACY_ASSETS, "linux", "x86_64")["name"] == "stockfish-ubuntu-x86-64-avx2.tar"
    assert ds._pick_asset(LEGACY_ASSETS, "linux", "aarch64")["name"] == "stockfish-ubuntu-armv8-dotprod.tar"


def test_wrong_architecture_is_not_selected():
    ds = _load_downloader()
    only_windows = [{"name": "stockfish-windows-arm64-universal.zip"}]
    assert ds._pick_asset(only_windows, "win32", "AMD64") is None
    only_linux_arm = [{"name": "stockfish-linux-arm64-universal.tar.gz"}]
    assert ds._pick_asset(only_linux_arm, "linux", "x86_64") is None
    assert ds._pick_asset([], "linux", "x86_64") is None
    assert ds._pick_asset(NEW_ASSETS, "sunos", "x86_64") is None


def test_download_archive_reuses_complete_part_file(tmp_path):
    ds = _load_downloader()
    dest = tmp_path / "stockfish.tar.gz"
    part = tmp_path / "stockfish.tar.gz.part"
    part.write_bytes(b"complete-archive")
    ds._download_archive(
        "file:///nonexistent-source",
        dest,
        expected_size=len(b"complete-archive"),
        attempts=1,
    )
    assert dest.read_bytes() == b"complete-archive"
    assert not part.exists()
