from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import numpy as np
import chess

ROOT = Path(__file__).resolve().parent.parent


def _load_module():
    path = ROOT / "scripts" / "experiment_calibration.py"
    spec = importlib.util.spec_from_file_location("experiment_calibration", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_softmax_probs_normalizes():
    mod = _load_module()
    probs = mod.softmax_probs(np.array([0.0, 0.0, 0.0]), 1.0)
    assert np.allclose(probs, [1 / 3, 1 / 3, 1 / 3])
    probs = mod.softmax_probs(np.array([10.0, 0.0]), 1.0)
    assert probs.sum() == 1.0
    assert probs[0] > 0.99


def test_score_and_temperature_fit():
    mod = _load_module()
    # An under-confident model (all logits near equal) benefits from T < 1;
    # an over-confident model benefits from T > 1.
    samples = [
        {"logits": np.array([2.0, 0.0]), "target": 0},
        {"logits": np.array([0.0, 2.0]), "target": 1},
    ]
    nll, top1 = mod.score_predictions(samples, 1.0)
    assert top1 == 1.0
    assert abs(nll - (-math.log(1.0 / (1.0 + math.exp(-2.0))))) < 1e-9
    best_t, best_nll, base_nll = mod.fit_temperature(samples, [0.5, 1.0, 2.0])
    assert base_nll == nll
    assert best_nll <= base_nll
    assert best_t in (0.5, 1.0, 2.0)


def test_elo_band_boundaries():
    mod = _load_module()
    assert mod.elo_band(400) == "<600"
    assert mod.elo_band(600) == "600-1199"
    assert mod.elo_band(1200) == "1200-1599"
    assert mod.elo_band(1600) == "1600-1999"
    assert mod.elo_band(2000) == "2000-2599"
    assert mod.elo_band(2600) == ">=2600"


def test_load_pgn_and_jsonl_examples(tmp_path):
    mod = _load_module()
    pgn = tmp_path / "sample.pgn"
    pgn.write_text(
        '[Event "Test"]\n[Site "unit"]\n[White "A"]\n[Black "B"]\n'
        '[WhiteElo "1600"]\n[BlackElo "1700"]\n[Result "*"]\n\n'
        "1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 *\n",
        encoding="utf-8",
    )
    examples = mod.load_pgn_examples(pgn, skip_plies=2)
    assert len(examples) == 4
    assert examples[0]["move_uci"] == "g1f3"
    assert examples[0]["elo_self"] == 1600
    assert examples[0]["elo_oppo"] == 1700
    assert len(examples[0]["history_fens"]) == 3

    jsonl = tmp_path / "sample.jsonl"
    jsonl.write_text(
        '{"fen":"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1","move_san":"e4","elo":"1200"}\n',
        encoding="utf-8",
    )
    rows = mod.load_jsonl_examples(jsonl)
    assert len(rows) == 1
    assert rows[0]["move_uci"] == "e2e4"
    assert rows[0]["elo_self"] == 1200
