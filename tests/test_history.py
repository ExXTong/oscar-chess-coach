from __future__ import annotations

import types

import chess
import numpy as np

import backend.maia_engine as maia_engine_module
from backend.maia_engine import (
    Maia3OnnxEngine,
    encode_board,
    encode_history,
    encode_history_fens,
)


def test_encode_history_shape_and_current_slot():
    board = chess.Board()
    for san in ("e4", "e5", "Nf3", "Nc6"):
        board.push_san(san)
    history = encode_history(board)
    assert history.shape == (1, 64, 96)
    assert history.dtype == np.float32
    current_tokens, _ = encode_board(board)
    assert np.array_equal(history[:, :, 84:96], current_tokens)


def test_encode_history_orders_oldest_first_and_pads_earliest():
    board = chess.Board()
    board.push_san("e4")  # ply 1, black to move
    after_e4 = board.copy()
    board.push_san("e5")
    board.push_san("Nf3")
    history = encode_history(board)
    # 3 plies -> boards [start, e4, e5, Nf3], padded with 4 copies of start
    # at the front: slots = [start, start, start, start, e4, e5, Nf3]?
    # Wait: 4 boards padded to 8 slots => 4 copies of start + e4 + e5 + Nf3
    # is only 7? No: start, e4, e5, Nf3 = 4 boards; need 4 extra copies
    # of the earliest => 5 copies of start in total, then e4, e5, Nf3.
    start_tokens, _ = encode_board(chess.Board())
    e4_tokens, _ = encode_board(after_e4)
    for i in range(5):
        assert np.array_equal(history[:, :, 12 * i : 12 * (i + 1)], start_tokens)
    assert np.array_equal(history[:, :, 60:72], e4_tokens)


def test_build_feeds_adds_history_only_when_model_expects_it():
    engine = Maia3OnnxEngine.__new__(Maia3OnnxEngine)
    engine._has_history_input = True
    board = chess.Board()
    feeds = engine.build_feeds(board, 1500, 1600)
    assert set(feeds) == {"tokens", "elo_self", "elo_oppo", "history"}
    assert feeds["tokens"].shape == (1, 64, 12)
    assert feeds["history"].shape == (1, 64, 96)

    engine._has_history_input = False
    feeds = engine.build_feeds(board, 1500, 1600)
    assert set(feeds) == {"tokens", "elo_self", "elo_oppo"}

    engine._has_history_input = True
    fens = [board.fen()]
    feeds = engine.build_feeds(board, 1500, 1600, history_fens=fens)
    assert feeds["history"].shape == (1, 64, 96)


def test_encode_history_fens_matches_board_history():
    board = chess.Board()
    fens = [board.fen()]
    for san in ("e4", "e5"):
        board.push_san(san)
        fens.append(board.fen())
    assert np.array_equal(encode_history_fens(fens), encode_history(board))


def test_session_info_detects_history_input():
    engine = Maia3OnnxEngine.__new__(Maia3OnnxEngine)
    engine.session = types.SimpleNamespace(
        get_inputs=lambda: [
            types.SimpleNamespace(name="tokens"),
            types.SimpleNamespace(name="elo_self"),
            types.SimpleNamespace(name="elo_oppo"),
            types.SimpleNamespace(name="history"),
        ]
    )
    engine._init_session_info()
    assert engine.input_names == {"tokens", "elo_self", "elo_oppo", "history"}
    assert engine._has_history_input is True


def test_find_model_prefers_history_variant(tmp_path, monkeypatch):
    monkeypatch.setattr(maia_engine_module, "MODELS_DIR", tmp_path)
    (tmp_path / "maia3-79m.npu4d.onnx").write_bytes(b"")
    (tmp_path / "maia3-79m.history.npu4d.onnx").write_bytes(b"")
    engine = Maia3OnnxEngine.__new__(Maia3OnnxEngine)
    assert engine._find_model().name == "maia3-79m.history.npu4d.onnx"
    other = tmp_path / "custom.onnx"
    other.write_bytes(b"")
    assert engine._find_model(model_path=other) == other
