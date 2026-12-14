from __future__ import annotations

import shutil
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chess
import chess.engine

ENGINES_DIR = Path(__file__).resolve().parent.parent / "engines" / "stockfish"


def _find_stockfish_bin() -> Path | None:
    candidates = (
        [ENGINES_DIR / "stockfish.exe", ENGINES_DIR / "stockfish"]
        if sys.platform == "win32"
        else [ENGINES_DIR / "stockfish", ENGINES_DIR / "stockfish.exe"]
    )
    for p in candidates:
        if p.exists():
            return p
    sys_sf = shutil.which("stockfish")
    return Path(sys_sf) if sys_sf else None


@dataclass
class StockfishEval:
    best_move: chess.Move
    score_cp_white: int  # centipawns from White's perspective; mate mapped to +/-30000
    mate_in: int | None  # +N if White mates in N, -N if Black mates in N
    depth: int
    top_moves: list[tuple[chess.Move, int]]  # (move, cp_from_mover)
    latency_ms: float
    pv: list[chess.Move] | None = None
    top_pvs: dict[chess.Move, list[chess.Move]] | None = None


@dataclass
class StockfishPlayResult:
    move: chess.Move
    eval_cp_white: int
    effective_elo: int
    latency_ms: float


def _score_to_cp_white(pov_score: chess.engine.PovScore) -> tuple[int, int | None]:
    w = pov_score.white()
    if w.is_mate():
        m = w.mate()
        if m is None:
            return 0, None
        cp = (30000 - min(50, abs(m)) * 100) if m > 0 else (-30000 + min(50, abs(m)) * 100)
        return cp, m
    cp = w.score()
    return (int(cp) if cp is not None else 0), None


class StockfishEngine:
    def __init__(self, threads: int = 2, hash_mb: int = 64) -> None:
        self.available: bool = False
        self.version_name: str = "unavailable"
        self._engine: chess.engine.SimpleEngine | None = None
        self._lock = threading.Lock()
        self._threads = threads
        self._hash_mb = hash_mb
        self._start()

    def _start(self) -> None:
        sf_bin = _find_stockfish_bin()
        if sf_bin is None:
            return
        try:
            eng = chess.engine.SimpleEngine.popen_uci(str(sf_bin))
            eng.configure({"Threads": self._threads, "Hash": self._hash_mb})
            self._engine = eng
            self.version_name = eng.id.get("name", "Stockfish")
            self.available = True
        except Exception:
            self.available = False
            self._engine = None

    def close(self) -> None:
        with self._lock:
            if self._engine is not None:
                try:
                    self._engine.quit()
                except Exception:
                    pass
                self._engine = None
                self.available = False

    def analyze(
        self,
        board: chess.Board,
        multipv: int = 3,
        time_limit: float = 0.08,
        *,
        depth: int | None = None,
        nodes: int | None = None,
        deterministic: bool = False,
    ) -> StockfishEval | None:
        if not self.available or self._engine is None or board.is_game_over():
            return None

        if depth is not None:
            limit = chess.engine.Limit(depth=int(depth))
        elif nodes is not None:
            limit = chess.engine.Limit(nodes=int(nodes))
        else:
            limit = chess.engine.Limit(time=time_limit)

        with self._lock:
            try:
                # Ensure full strength for accurate coaching & analysis
                self._engine.configure({"UCI_LimitStrength": False, "Skill Level": 20})
                if deterministic:
                    self._engine.configure({"Threads": 1})
                t0 = time.perf_counter()
                legal_count = board.legal_moves.count()
                k = max(1, min(multipv, legal_count))
                infos = self._engine.analyse(
                    board,
                    limit,
                    multipv=k,
                )
                latency_ms = (time.perf_counter() - t0) * 1000.0
            except Exception:
                return None
            finally:
                if deterministic:
                    try:
                        self._engine.configure({"Threads": self._threads})
                    except Exception:
                        pass

        if isinstance(infos, dict):
            infos = [infos]
        if not infos:
            return None

        top_moves: list[tuple[chess.Move, int]] = []
        top_pvs: dict[chess.Move, list[chess.Move]] = {}
        best_cp_white = 0
        best_mate: int | None = None
        best_depth = 0
        best_move = next(iter(board.legal_moves))
        best_pv: list[chess.Move] = []

        for idx, info in enumerate(infos):
            pv = info.get("pv")
            sc = info.get("score")
            if not pv or sc is None:
                continue
            mv = pv[0]
            cp_w, mate = _score_to_cp_white(sc)
            cp_mover = cp_w if board.turn == chess.WHITE else -cp_w
            top_moves.append((mv, cp_mover))
            top_pvs[mv] = list(pv[:6])
            if idx == 0:
                best_move = mv
                best_cp_white = cp_w
                best_mate = mate
                best_depth = int(info.get("depth", 0))
                best_pv = list(pv[:6])

        return StockfishEval(
            best_move=best_move,
            score_cp_white=best_cp_white,
            mate_in=best_mate,
            depth=best_depth,
            top_moves=top_moves,
            latency_ms=round(latency_ms, 2),
            pv=best_pv,
            top_pvs=top_pvs,
        )

    def analyze_hint(
        self,
        board: chess.Board,
        multipv: int = 3,
        nodes: int = 250_000,
    ) -> StockfishEval | None:
        """Deterministic, fixed-node hint search (single-threaded for reproducibility)."""
        return self.analyze(
            board,
            multipv=multipv,
            nodes=nodes,
            deterministic=True,
        )

    def evaluate_position_cp(self, board: chess.Board, time_limit: float = 0.06) -> tuple[int, int | None]:
        if board.is_checkmate():
            return (-30000, 0) if board.turn == chess.WHITE else (30000, 0)
        if board.is_stalemate() or board.is_insufficient_material():
            return 0, None
        ev = self.analyze(board, multipv=1, time_limit=time_limit)
        if ev is None:
            return 0, None
        return ev.score_cp_white, ev.mate_in

    def play_adaptive(self, board: chess.Board, target_elo: int) -> StockfishPlayResult | None:
        if not self.available or self._engine is None or board.is_game_over():
            return None

        clamped = max(200, min(2800, int(target_elo)))
        with self._lock:
            try:
                t0 = time.perf_counter()
                if clamped >= 1320:
                    self._engine.configure(
                        {"UCI_LimitStrength": True, "UCI_Elo": clamped}
                    )
                    limit = chess.engine.Limit(time=0.12)
                else:
                    # Below Stockfish UCI_Elo minimum (1320), use lowest Skill Level + shallow depth
                    skill = max(0, min(4, int((clamped - 600) / 180)))
                    depth = 1 if clamped < 850 else (2 if clamped < 1100 else 3)
                    self._engine.configure(
                        {"UCI_LimitStrength": False, "Skill Level": skill}
                    )
                    limit = chess.engine.Limit(depth=depth, time=0.08)

                result = self._engine.play(board, limit, info=chess.engine.INFO_SCORE)
                latency_ms = (time.perf_counter() - t0) * 1000.0
                # Restore full strength right after playing
                self._engine.configure({"UCI_LimitStrength": False, "Skill Level": 20})
            except Exception:
                return None

        if result.move is None:
            return None

        cp_w = 0
        if result.info and "score" in result.info:
            cp_w, _ = _score_to_cp_white(result.info["score"])
        else:
            b_after = board.copy(stack=False)
            b_after.push(result.move)
            cp_w, _ = self.evaluate_position_cp(b_after, time_limit=0.05)

        return StockfishPlayResult(
            move=result.move,
            eval_cp_white=cp_w,
            effective_elo=clamped,
            latency_ms=round(latency_ms, 2),
        )
