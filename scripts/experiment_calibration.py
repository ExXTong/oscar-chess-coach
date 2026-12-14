from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import chess
import chess.pgn
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.maia_engine import (
    Maia3OnnxEngine,
    _mirror_move,
    _move_to_index,
)


def softmax_probs(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    if temperature <= 0:
        raise ValueError("temperature must be positive")
    scaled = np.asarray(logits, dtype=np.float64) / float(temperature)
    scaled = scaled - np.max(scaled)
    exp = np.exp(scaled)
    return exp / np.sum(exp)


def score_predictions(
    samples: list[dict[str, Any]],
    temperature: float = 1.0,
) -> tuple[float, float]:
    """Return (mean negative log-likelihood, top-1 accuracy)."""
    if not samples:
        return float("nan"), float("nan")
    total_nll = 0.0
    correct = 0
    for sample in samples:
        probs = softmax_probs(sample["logits"], temperature)
        target = int(sample["target"])
        total_nll -= math.log(max(float(probs[target]), 1e-12))
        if int(np.argmax(probs)) == target:
            correct += 1
    n = len(samples)
    return total_nll / n, correct / n


def fit_temperature(
    samples: list[dict[str, Any]],
    grid: list[float],
) -> tuple[float, float, float]:
    """Return (best_temperature, best_nll, baseline_nll_at_T1)."""
    baseline, _ = score_predictions(samples, 1.0)
    best_t = 1.0
    best_nll = baseline
    for temperature in grid:
        nll, _ = score_predictions(samples, temperature)
        if nll < best_nll:
            best_t = temperature
            best_nll = nll
    return best_t, best_nll, baseline


def elo_band(elo: int) -> str:
    if elo < 600:
        return "<600"
    if elo < 1200:
        return "600-1199"
    if elo < 1600:
        return "1200-1599"
    if elo < 2000:
        return "1600-1999"
    if elo < 2600:
        return "2000-2599"
    return ">=2600"


def _parse_elo(value: Any, default: int = 1500) -> int:
    try:
        elo = int(str(value))
    except (TypeError, ValueError):
        return default
    return elo if elo > 0 else default


def load_pgn_examples(path: Path, skip_plies: int = 10) -> list[dict[str, Any]]:
    examples: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8", errors="ignore") as fh:
        while True:
            game = chess.pgn.read_game(fh)
            if game is None:
                break
            headers = game.headers
            white_elo = _parse_elo(headers.get("WhiteElo"), 1500)
            black_elo = _parse_elo(headers.get("BlackElo"), 1500)
            source = headers.get("Site") or headers.get("GameId") or path.name
            board = game.board()
            recent_fens = [board.fen()]
            for ply, move in enumerate(game.mainline_moves(), start=1):
                if ply > skip_plies:
                    mover_white = board.turn == chess.WHITE
                    examples.append(
                        {
                            "fen": board.fen(),
                            "history_fens": recent_fens[-8:],
                            "move_uci": move.uci(),
                            "elo_self": white_elo if mover_white else black_elo,
                            "elo_oppo": black_elo if mover_white else white_elo,
                            "source": f"{source}:ply{ply}",
                        }
                    )
                board.push(move)
                recent_fens.append(board.fen())
    return examples


def load_jsonl_examples(path: Path) -> list[dict[str, Any]]:
    examples: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.open("r", encoding="utf-8"), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        obj = json.loads(line)
        if "fen" not in obj:
            raise ValueError(f"{path}:{line_no}: missing fen")
        board = chess.Board(obj["fen"])
        if "move_uci" in obj:
            move_uci = str(obj["move_uci"])
        elif "move_san" in obj:
            move_uci = board.parse_san(obj["move_san"]).uci()
        else:
            raise ValueError(f"{path}:{line_no}: missing move_uci/move_san")
        elo_self = _parse_elo(obj.get("elo_self", obj.get("elo", 1500)))
        elo_oppo = _parse_elo(obj.get("elo_oppo", elo_self))
        examples.append(
            {
                "fen": obj["fen"],
                "history_fens": obj.get("history_fens"),
                "move_uci": move_uci,
                "elo_self": elo_self,
                "elo_oppo": elo_oppo,
                "source": obj.get("source", f"{path}:{line_no}"),
            }
        )
    return examples


def evaluate_examples(
    engine: Maia3OnnxEngine,
    examples: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    samples: list[dict[str, Any]] = []
    for example in examples:
        board = chess.Board(example["fen"])
        try:
            target_move = chess.Move.from_uci(example["move_uci"])
        except ValueError:
            continue
        legal_moves = list(board.legal_moves)
        if target_move not in legal_moves:
            continue
        # Evaluate with the production range clamp so the experiment matches
        # the behaviour of the app.
        self_elo = max(600, min(2600, int(example["elo_self"])))
        oppo_elo = max(600, min(2600, int(example["elo_oppo"])))
        logits_move, _ = engine.session.run(
            None,
            engine.build_feeds(
                board,
                self_elo,
                oppo_elo,
                history_fens=example.get("history_fens"),
            ),
        )
        move_logits = logits_move[0]
        is_black = board.turn == chess.BLACK
        legal_logits = []
        for mv in legal_moves:
            cmv = _mirror_move(mv) if is_black else mv
            legal_logits.append(float(move_logits[_move_to_index(cmv)]))
        samples.append(
            {
                "elo": int(example["elo_self"]),
                "logits": np.asarray(legal_logits, dtype=np.float64),
                "target": legal_moves.index(target_move),
                "source": example.get("source", ""),
            }
        )
    return samples


def summarize_samples(
    samples: list[dict[str, Any]],
    grid: list[float],
) -> dict[str, Any]:
    baseline_nll, top1 = score_predictions(samples, 1.0)
    best_t, best_nll, _ = fit_temperature(samples, grid)
    return {
        "count": len(samples),
        "nll_t1": round(baseline_nll, 4),
        "top1": round(top1, 4),
        "best_temperature": best_t,
        "nll_calibrated": round(best_nll, 4),
        "nll_gain": round(baseline_nll - best_nll, 4),
    }


def run_experiment(
    engine: Maia3OnnxEngine,
    examples: list[dict[str, Any]],
    temperature_grid: list[float],
) -> dict[str, Any]:
    samples = evaluate_examples(engine, examples)
    groups: dict[str, list[dict[str, Any]]] = {}
    for sample in samples:
        groups.setdefault(elo_band(sample["elo"]), []).append(sample)
    report = {
        "model": engine.model_name,
        "backend": engine.backend,
        "has_history_input": bool(getattr(engine, "_has_history_input", False)),
        "requested_examples": len(examples),
        "evaluated_examples": len(samples),
        "temperature_grid": temperature_grid,
        "overall": summarize_samples(samples, temperature_grid),
        "elo_bands": {
            band: summarize_samples(band_samples, temperature_grid)
            for band, band_samples in sorted(groups.items())
        },
    }
    return report


def _load_examples(args: argparse.Namespace) -> list[dict[str, Any]]:
    examples: list[dict[str, Any]] = []
    for pgn_path in args.pgn or []:
        examples.extend(load_pgn_examples(Path(pgn_path), skip_plies=args.skip_plies))
    for jsonl_path in args.jsonl or []:
        examples.extend(load_jsonl_examples(Path(jsonl_path)))
    if args.max_positions is not None and len(examples) > args.max_positions:
        examples = examples[: args.max_positions]
    return examples


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate Maia-3 policy NLL/Top-1 on human positions and fit per-Elo temperature calibration."
    )
    parser.add_argument("--pgn", action="append", help="PGN file containing human games (repeatable)")
    parser.add_argument("--jsonl", action="append", help="JSONL file with fen/move_uci fields (repeatable)")
    parser.add_argument("--model", help="ONNX model path (default: auto-detect, or OSCAR_MAIA_MODEL)")
    parser.add_argument("--npu", action="store_true", help="Prefer QNN NPU when available")
    parser.add_argument("--skip-plies", type=int, default=10, help="Skip first N plies in PGN games (default: 10)")
    parser.add_argument("--max-positions", type=int, default=None)
    parser.add_argument("--temperature-grid", default="0.5,0.75,1.0,1.25,1.5,2.0,2.5,3.0")
    parser.add_argument("--json", dest="json_path", help="Write report JSON to this path")
    args = parser.parse_args()
    if not args.pgn and not args.jsonl:
        parser.error("provide at least one --pgn or --jsonl input")

    try:
        grid = [float(x.strip()) for x in args.temperature_grid.split(",") if x.strip()]
    except ValueError as exc:
        parser.error(f"invalid --temperature-grid: {exc}")

    examples = _load_examples(args)
    if not examples:
        raise SystemExit("No examples loaded (check --skip-plies and input files)")

    engine = Maia3OnnxEngine(prefer_npu=args.npu, model_path=args.model)
    if not engine.available:
        raise SystemExit(f"Maia-3 ONNX not available: {engine.npu_note}")

    report = run_experiment(engine, examples, grid)
    print(
        f"Model={report['model']} backend={report['backend']} "
        f"history_input={report['has_history_input']} "
        f"examples={report['evaluated_examples']}/{report['requested_examples']}"
    )
    print(f"{'Elo band':<12} {'N':>5} {'NLL@T=1':>9} {'Top-1':>7} {'BestT':>6} {'NLL@BestT':>10} {'Gain':>7}")
    print("-" * 64)
    rows = [("<all>", report["overall"])] + list(report["elo_bands"].items())
    for label, row in rows:
        print(
            f"{label:<12} {row['count']:>5} {row['nll_t1']:>9.4f} {row['top1']:>7.3f} "
            f"{row['best_temperature']:>6.2f} {row['nll_calibrated']:>10.4f} {row['nll_gain']:>7.4f}"
        )
    if args.json_path:
        out = Path(args.json_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"[JSON] {out}")


if __name__ == "__main__":
    main()
