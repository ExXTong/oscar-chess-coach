from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import chess

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.placement import PLACEMENT_QUESTIONS
from backend.puzzles import PUZZLES
from backend.stockfish_engine import StockfishEngine

SAN_RE = re.compile(r"(?:走|或)\s+([KQRBNa-h][A-Za-z0-9+#=-]*)")


def _quoted_moves(question: dict) -> list[str]:
    seen: list[str] = []
    for san in SAN_RE.findall(question["explanation_zh"]):
        if san not in seen:
            seen.append(san)
    return seen


def static_checks() -> list[str]:
    errors: list[str] = []
    puzzle_ids = [p["id"] for p in PUZZLES]
    placement_ids = [q["id"] for q in PLACEMENT_QUESTIONS]
    if len(puzzle_ids) != len(set(puzzle_ids)):
        errors.append("duplicate puzzle ids")
    if len(placement_ids) != len(set(placement_ids)):
        errors.append("duplicate placement ids")

    for puzzle in PUZZLES:
        pid = puzzle["id"]
        try:
            board = chess.Board(puzzle["fen"])
        except ValueError as exc:
            errors.append(f"{pid}: invalid FEN: {exc}")
            continue
        if not board.is_valid():
            errors.append(f"{pid}: invalid board")
            continue
        for uci in puzzle.get("solution", []):
            try:
                move = chess.Move.from_uci(uci)
                if move not in board.legal_moves:
                    errors.append(f"{pid}: illegal solution {uci}")
                    continue
                after = board.copy()
                after.push(move)
                if puzzle["category"] == "一步将杀" or pid in ("endgame_ladder_mate", "endgame_kq_mate"):
                    if not after.is_checkmate():
                        errors.append(f"{pid}: solution {uci} is not checkmate")
            except ValueError as exc:
                errors.append(f"{pid}: bad UCI {uci}: {exc}")

    for question in PLACEMENT_QUESTIONS:
        qid = question["id"]
        try:
            board = chess.Board(question["fen"])
        except ValueError as exc:
            errors.append(f"{qid}: invalid FEN: {exc}")
            continue
        if not board.is_valid():
            errors.append(f"{qid}: invalid board")
            continue
        quoted = _quoted_moves(question)
        if not quoted:
            errors.append(f"{qid}: no recommended move quoted in explanation_zh")
            continue
        for san in quoted:
            try:
                board.parse_san(san)
            except ValueError:
                errors.append(f"{qid}: quoted move {san} is illegal in starting position")
    return errors


def engine_checks(engine: StockfishEngine, time_limit: float = 0.25) -> list[str]:
    errors: list[str] = []
    for puzzle in PUZZLES:
        pid = puzzle["id"]
        board = chess.Board(puzzle["fen"])
        ev = engine.analyze(board, multipv=4, time_limit=time_limit)
        if ev is None:
            errors.append(f"{pid}: Stockfish analysis failed")
            continue
        top = [board.san(mv) for mv, _ in ev.top_moves[:4]]
        solutions = [board.san(chess.Move.from_uci(u)) for u in puzzle["solution"]]
        if not any(sol in top for sol in solutions):
            errors.append(f"{pid}: solution {solutions} not in Stockfish top-4 {top}")

    for question in PLACEMENT_QUESTIONS:
        qid = question["id"]
        board = chess.Board(question["fen"])
        ev = engine.analyze(board, multipv=4, time_limit=time_limit)
        if ev is None:
            errors.append(f"{qid}: Stockfish analysis failed")
            continue
        top = [board.san(mv) for mv, _ in ev.top_moves[:4]]
        quoted = _quoted_moves(question)
        if quoted and not any(move in top for move in quoted):
            errors.append(f"{qid}: recommended move {quoted} not in Stockfish top-4 {top}")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit puzzles and placement questions.")
    parser.add_argument("--static-only", action="store_true", help="Skip Stockfish engine checks")
    args = parser.parse_args()

    errors = static_checks()
    print(f"[static] {len(PUZZLES)} puzzles, {len(PLACEMENT_QUESTIONS)} placement questions: "
          f"{'OK' if not errors else str(len(errors)) + ' error(s)'}")

    if not args.static_only:
        engine = StockfishEngine(threads=2, hash_mb=64)
        try:
            if engine.available:
                print(f"[engine] {engine.version_name}")
                engine_errors = engine_checks(engine)
                print(f"[engine] checks: {'OK' if not engine_errors else str(len(engine_errors)) + ' error(s)'}")
                errors.extend(engine_errors)
            else:
                print("[engine] Stockfish not available; skipped engine checks")
        finally:
            engine.close()

    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if errors:
        raise SystemExit(1)
    print("ALL CONTENT CHECKS PASSED")


if __name__ == "__main__":
    main()
