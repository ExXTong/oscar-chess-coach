from __future__ import annotations

import concurrent.futures
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "frontend" / "pieces"

SETS = ["maestro", "staunty", "kosal", "cardinal"]
PIECES = ["wK", "wQ", "wR", "wB", "wN", "wP", "bK", "bQ", "bR", "bB", "bN", "bP"]
BASE_URL = "https://raw.githubusercontent.com/lichess-org/lila/master/public/piece"


def fetch_one(item: tuple[str, str]) -> tuple[str, str, int]:
    piece_set, code = item
    target_dir = OUT_DIR / piece_set
    target_dir.mkdir(parents=True, exist_ok=True)
    url = f"{BASE_URL}/{piece_set}/{code}.svg"
    req = urllib.request.Request(url, headers={"User-Agent": "oscar-chess-coach"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read()
    (target_dir / f"{code}.svg").write_bytes(data)
    return piece_set, code, len(data)


def main() -> None:
    tasks = [(s, p) for s in SETS for p in PIECES]
    ok = 0
    total_bytes = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for piece_set, code, size in ex.map(fetch_one, tasks):
            ok += 1
            total_bytes += size
    print(f"[OK] Downloaded {ok} SVG pieces across {len(SETS)} sets ({total_bytes / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
