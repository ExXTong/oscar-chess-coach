from __future__ import annotations

import threading
from types import SimpleNamespace

import chess
import chess.engine

import backend.coach as coach
from backend.stockfish_engine import StockfishEngine


class FakeHintStockfish:
    available = True
    version_name = "fake-stockfish"

    def __init__(self):
        self.calls = 0

    def analyze_hint(self, board, multipv=3, nodes=0):
        self.calls += 1
        legal = list(board.legal_moves)
        moves = legal[: max(1, min(multipv, len(legal)))]
        return SimpleNamespace(
            best_move=moves[0],
            score_cp_white=0,
            mate_in=None,
            top_moves=[(mv, 100 - i) for i, mv in enumerate(moves)],
            pv=None,
            top_pvs={},
        )


def test_hint_is_deterministic_and_cached_per_position():
    coach._HINT_CACHE.clear()
    sf = FakeHintStockfish()
    board = chess.Board()
    first = coach.get_coach_hint(board, 800, stockfish=sf)
    second = coach.get_coach_hint(board, 800, stockfish=sf)
    assert first == second
    assert sf.calls == 1

    board.push_san("e4")
    coach.get_coach_hint(board, 800, stockfish=sf)
    assert sf.calls == 2
    coach._HINT_CACHE.clear()


def test_analyze_hint_uses_single_thread_fixed_nodes_and_restores_threads():
    class FakeEngine:
        def __init__(self):
            self.configs: list[dict] = []
            self.limit = None
            self.multipv = 1

        def configure(self, options):
            self.configs.append(dict(options))

        def analyse(self, board, limit, multipv=1):
            self.limit = limit
            self.multipv = multipv
            move = next(iter(board.legal_moves))
            return [
                {
                    "pv": [move],
                    "score": chess.engine.PovScore(chess.engine.Cp(25), board.turn),
                    "depth": 15,
                }
            ]

    fake = FakeEngine()
    engine = StockfishEngine.__new__(StockfishEngine)
    engine.available = True
    engine._engine = fake
    engine._lock = threading.Lock()
    engine._threads = 2
    engine.version_name = "fake"

    result = engine.analyze_hint(chess.Board(), multipv=2, nodes=12345)
    assert result is not None
    assert fake.limit.nodes == 12345
    assert fake.limit.time is None
    assert fake.multipv == 2
    assert {"Threads": 1} in fake.configs
    assert fake.configs[-1] == {"Threads": 2}
