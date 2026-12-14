from __future__ import annotations

import re

import chess
import numpy as np

from backend import placement, puzzles
from backend.fallback_engine import cp_to_win_prob
from backend.maia_engine import _mirror_move, _move_to_index, encode_board
from backend.review import _eval_position


def test_encode_board_shape_and_white_piece_channel():
    board = chess.Board()
    tokens, canonical = encode_board(board)
    assert tokens.shape == (1, 64, 12)
    assert canonical.turn == chess.WHITE
    # PIECE_ORDER = "PNBRQKpnbrqk": king is channel 5
    assert tokens[0, chess.E1, 5] == 1.0
    assert tokens[0, chess.D1, 5] == 0.0


def test_encode_board_mirrors_when_black_to_move():
    board = chess.Board()
    board.push_san("e4")
    assert board.turn == chess.BLACK
    tokens, canonical = encode_board(board)
    assert canonical == board.mirror()
    assert np.array_equal(tokens, encode_board(canonical)[0])


def test_move_index_and_promotion_range():
    move = chess.Move.from_uci("e2e4")
    assert _move_to_index(move) == chess.E2 * 64 + chess.E4
    promo = chess.Move.from_uci("e7e8q")
    idx = _move_to_index(promo)
    assert 4096 <= idx < 4352
    assert _move_to_index(_mirror_move(promo)) >= 4096


def test_review_mate_sentinel():
    board = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
    assert board.is_checkmate()
    best_move, cp_white, mate_in = _eval_position(board, None)
    assert best_move is None
    assert cp_white == 30000
    assert mate_in == 0


def test_cp_to_win_prob_is_monotonic():
    values = [cp_to_win_prob(cp) for cp in (-3000, -500, 0, 500, 3000)]
    assert values == sorted(values)
    assert all(0.0 <= v <= 1.0 for v in values)
    assert cp_to_win_prob(30000) > 0.99
    assert cp_to_win_prob(-30000) < 0.01


def test_puzzle_fens_and_solutions_are_legal():
    ids = [p["id"] for p in puzzles.PUZZLES]
    assert len(ids) == len(set(ids))
    for puzzle in puzzles.PUZZLES:
        board = chess.Board(puzzle["fen"])
        assert board.is_valid(), puzzle["id"]
        assert puzzle["solution"], puzzle["id"]
        for uci in puzzle["solution"]:
            move = chess.Move.from_uci(uci)
            assert move in board.legal_moves, f"{puzzle['id']}: {uci}"
            after = board.copy()
            after.push(move)
            if puzzle["category"] == "一步将杀" or puzzle["id"] in ("endgame_ladder_mate", "endgame_kq_mate"):
                assert after.is_checkmate(), f"{puzzle['id']}: {uci}"


def test_placement_fens_are_valid_and_quoted_moves_legal():
    ids = [q["id"] for q in placement.PLACEMENT_QUESTIONS]
    assert len(ids) == len(set(ids))
    for question in placement.PLACEMENT_QUESTIONS:
        board = chess.Board(question["fen"])
        assert board.is_valid(), question["id"]
        for san in re.findall(r"(?:走|或)\s+([KQRBNa-h][A-Za-z0-9+#=-]*)", question["explanation_zh"]):
            # The explanation may mention a move in a line, but its leading
            # recommended move must be legal in the starting position.
            assert board.parse_san(san) in board.legal_moves, f"{question['id']}: {san}"

