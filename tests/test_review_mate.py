from __future__ import annotations

from types import SimpleNamespace

import chess

from backend.review import analyze_game_for_review


class FakeStockfish:
    available = True

    def __init__(self, overrides: dict[str, SimpleNamespace]):
        self.overrides = overrides

    def analyze(self, board: chess.Board, multipv: int = 1, time_limit: float = 0.0):
        if board.fen() in self.overrides:
            return self.overrides[board.fen()]
        return SimpleNamespace(
            best_move=next(iter(board.legal_moves)),
            score_cp_white=0,
            mate_in=None,
        )


def _build_boards(sans: list[str]) -> list[chess.Board]:
    board = chess.Board()
    boards = [board.copy()]
    for san in sans:
        board.push_san(san)
        boards.append(board.copy())
    return boards


def test_missed_mate_is_mate_aware_not_sentinel_cp_loss():
    sans = ["e4", "e5", "Qh5", "Nc6", "Bc4", "Nf6", "Qh3"]
    boards = _build_boards(sans)
    best_mate = SimpleNamespace(
        best_move=chess.Move.from_uci("h5f7"),
        score_cp_white=29900,
        mate_in=1,
    )
    after_blunder = SimpleNamespace(
        best_move=next(iter(boards[7].legal_moves)),
        score_cp_white=50,
        mate_in=None,
    )
    sf = FakeStockfish({boards[6].fen(): best_mate, boards[7].fen(): after_blunder})
    report = analyze_game_for_review(
        "test-missed-mate",
        sans,
        "white",
        stockfish=sf,
        use_cache=False,
    )
    frame = report["frames"][7]
    assert frame["mate_loss"] is True
    assert frame["cp_loss"] is None
    assert frame["grade"] == "blunder"
    assert frame["accuracy"] == 10.0
    assert "错过绝杀" in frame["comment_zh"]
    assert report["grades"]["blunder"] == 1


def test_walking_into_mate_records_mate_loss():
    sans = ["f3", "e5", "g4", "Qh4#"]
    boards = _build_boards(sans)
    before_g4 = SimpleNamespace(
        best_move=chess.Move.from_uci("g2g3"),
        score_cp_white=0,
        mate_in=None,
    )
    after_g4 = SimpleNamespace(
        best_move=chess.Move.from_uci("d8h4"),
        score_cp_white=-29900,
        mate_in=-1,
    )
    sf = FakeStockfish({boards[2].fen(): before_g4, boards[3].fen(): after_g4})
    report = analyze_game_for_review(
        "test-walked-into-mate",
        sans,
        "white",
        stockfish=sf,
        use_cache=False,
    )
    frame = report["frames"][3]
    assert frame["mate_loss"] is True
    assert frame["cp_loss"] is None
    assert frame["grade"] == "blunder"
    assert frame["accuracy"] == 5.0
    assert "必杀" in frame["comment_zh"]
    # The final checkmate move is still graded as a brilliant finish.
    assert report["frames"][4]["grade"] == "brilliant"
    assert report["frames"][4]["accuracy"] == 100.0


def test_non_mate_moves_still_use_cp_loss_accuracy():
    sans = ["e4", "e5"]
    boards = _build_boards(sans)
    before_e4 = SimpleNamespace(
        best_move=chess.Move.from_uci("e2e4"),
        score_cp_white=20,
        mate_in=None,
    )
    after_e4_before_e5 = SimpleNamespace(
        best_move=chess.Move.from_uci("e7e5"),
        score_cp_white=10,
        mate_in=None,
    )
    after_e5 = SimpleNamespace(
        best_move=chess.Move.from_uci("g1f3"),
        score_cp_white=10,
        mate_in=None,
    )
    sf = FakeStockfish(
        {
            boards[0].fen(): before_e4,
            boards[1].fen(): after_e4_before_e5,
            boards[2].fen(): after_e5,
        }
    )
    report = analyze_game_for_review(
        "test-normal",
        sans,
        "white",
        stockfish=sf,
        use_cache=False,
    )
    frame = report["frames"][1]
    assert frame["mate_loss"] is False
    assert frame["cp_loss"] == 0
    assert frame["accuracy"] == 100.0
