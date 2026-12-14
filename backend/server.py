from __future__ import annotations

import atexit
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import chess
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .allie_mcts import run_allie_mcts
from .analytics import append_game_record, build_player_analytics, load_game_records
from .coach import (
    compute_adaptive_ai_elo,
    get_coach_hint,
    get_legal_move_hints,
    review_player_move,
)
from .fallback_engine import (
    choose_adaptive_fallback_move,
    cp_to_win_prob,
    evaluate_board_cp,
)
from .maia_engine import Maia3OnnxEngine
from .placement import (
    compute_placement_elo,
    evaluate_placement_move,
    get_placement_questions,
)
from .puzzles import PUZZLES
from .review import analyze_game_for_review
from .simulator import compare_two_lines
from .stockfish_engine import StockfishEngine
from .storage import (
    ALLOWED_AVATARS,
    create_profile,
    delete_profile,
    get_active_profile_id,
    list_profiles,
    load_profile,
    mark_puzzle_solved,
    set_active_profile_id,
    set_manual_elo,
    update_player_elo,
    update_profile_meta,
)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(title="Oscar Chess Coach — 本地动态 Elo 国际象棋陪练")
maia_engine = Maia3OnnxEngine(prefer_npu=True)
stockfish_engine = StockfishEngine(threads=2, hash_mb=64)
atexit.register(stockfish_engine.close)

PUZZLE_MAP = {p["id"]: p for p in PUZZLES}


@dataclass
class GameSession:
    game_id: str
    profile_id: str
    board: chess.Board
    player_color: chess.Color
    engine_mode: str  # "maia_allie" | "maia_sf" | "maia" | "stockfish" | "fallback"
    dda_enabled: bool
    base_opponent_elo: int
    puzzle_id: str | None = None
    puzzle_solved: bool = False
    is_placement: bool = False
    placement_est_elo: int = 600
    placement_ai_elos: list[int] = field(default_factory=list)
    placement_valid_accuracies: list[float] = field(default_factory=list)
    placement_blunders: int = 0
    move_log: list[dict[str, Any]] = field(default_factory=list)
    player_accuracies: list[float] = field(default_factory=list)
    finished: bool = False
    recorded: bool = False
    last_eval_cp_white: int = 0
    last_win_prob_white: float = 0.5
    ai_losing_streak: int = 0
    resign_declined: bool = False
    ai_resign_offered: bool = False


GAMES: dict[str, GameSession] = {}


def _captured_pieces(board: chess.Board) -> dict[str, list[str]]:
    start_counts = {
        "P": 8, "N": 2, "B": 2, "R": 2, "Q": 1,
        "p": 8, "n": 2, "b": 2, "r": 2, "q": 1,
    }
    current: dict[str, int] = {k: 0 for k in start_counts}
    for p in board.piece_map().values():
        sym = p.symbol()
        if sym in current:
            current[sym] += 1

    # White captured black pieces (lowercase), Black captured white pieces (uppercase)
    white_captured: list[str] = []
    for sym in ("q", "r", "b", "n", "p"):
        missing = max(0, start_counts[sym] - current[sym])
        white_captured.extend([sym] * missing)

    black_captured: list[str] = []
    for sym in ("Q", "R", "B", "N", "P"):
        missing = max(0, start_counts[sym] - current[sym])
        black_captured.extend([sym] * missing)

    return {"white": white_captured, "black": black_captured}


def _game_over_info(board: chess.Board, player_color: chess.Color) -> dict[str, Any] | None:
    if not board.is_game_over():
        return None
    outcome = board.outcome()
    if outcome is None:
        return None
    if outcome.winner is None:
        result = "draw"
        reason_map = {
            chess.Termination.STALEMATE: "逼和（无子可动）",
            chess.Termination.INSUFFICIENT_MATERIAL: "子力不足和棋",
            chess.Termination.SEVENTYFIVE_MOVES: "75 步规则和棋",
            chess.Termination.FIVEFOLD_REPETITION: "五次重复局面和棋",
            chess.Termination.THREEFOLD_REPETITION: "三次重复局面和棋",
        }
        reason = reason_map.get(outcome.termination, "和棋")
    elif outcome.winner == player_color:
        result = "win"
        reason = "将杀获胜！"
    else:
        result = "loss"
        reason = "被对手将杀"

    return {"result": result, "reason": reason}


def _ai_play_turn(session: GameSession, profile_elo: int, streak: int) -> dict[str, Any] | None:
    if session.board.is_game_over():
        return None

    ai_color = not session.player_color
    ai_win_prob = (
        session.last_win_prob_white
        if ai_color == chess.WHITE
        else (1.0 - session.last_win_prob_white)
    )
    effective_elo, dda_note = compute_adaptive_ai_elo(
        player_elo=session.base_opponent_elo,
        ai_win_prob=ai_win_prob,
        streak=streak,
        dda_enabled=session.dda_enabled,
    )

    # 1. Allie-style Adaptive Human-Value MCTS on Maia-3 (Hexagon NPU / CPU)
    use_allie = session.engine_mode == "maia_allie" and maia_engine.available
    if use_allie:
        allie_res = run_allie_mcts(
            maia=maia_engine,
            board=session.board,
            ai_elo=effective_elo,
            player_elo=profile_elo,
        )
        if allie_res is not None:
            san = session.board.san(allie_res.move)
            session.board.push(allie_res.move)

            # Stockfish 19 stays strictly as the objective outside referee for the eval bar
            if stockfish_engine.available:
                eval_cp, _ = stockfish_engine.evaluate_position_cp(session.board, time_limit=0.05)
                wp_white = cp_to_win_prob(eval_cp)
            else:
                eval_cp = evaluate_board_cp(session.board)
                wp_white = (
                    allie_res.ai_human_win_prob
                    if ai_color == chess.WHITE
                    else (1.0 - allie_res.ai_human_win_prob)
                )

            session.last_eval_cp_white = eval_cp
            session.last_win_prob_white = round(wp_white, 4)

            entry = {
                "by": "ai",
                "uci": allie_res.move.uci(),
                "san": san,
                "from": chess.square_name(allie_res.move.from_square),
                "to": chess.square_name(allie_res.move.to_square),
                "effective_elo": allie_res.effective_elo,
                "dda_note": dda_note,
                "latency_ms": allie_res.latency_ms,
                "backend": allie_res.backend,
                "model_name": allie_res.model_name,
                "top_probs": allie_res.top_probs,
                "mcts_nodes": allie_res.simulations,
                "entropy": allie_res.entropy,
                "ai_human_wp": allie_res.ai_human_win_prob,
            }
            session.move_log.append(entry)
            return entry

    use_stockfish_player = session.engine_mode == "stockfish" and stockfish_engine.available
    if use_stockfish_player:
        sf_play = stockfish_engine.play_adaptive(session.board, target_elo=effective_elo)
        if sf_play is not None:
            san = session.board.san(sf_play.move)
            session.board.push(sf_play.move)
            session.last_eval_cp_white = sf_play.eval_cp_white
            session.last_win_prob_white = round(cp_to_win_prob(sf_play.eval_cp_white), 4)
            entry = {
                "by": "ai",
                "uci": sf_play.move.uci(),
                "san": san,
                "from": chess.square_name(sf_play.move.from_square),
                "to": chess.square_name(sf_play.move.to_square),
                "effective_elo": sf_play.effective_elo,
                "dda_note": dda_note,
                "latency_ms": sf_play.latency_ms,
                "backend": stockfish_engine.version_name,
                "model_name": "Stockfish-UCI",
                "top_probs": [],
            }
            session.move_log.append(entry)
            return entry

    use_maia = session.engine_mode in ("maia_sf", "maia") and maia_engine.available
    if use_maia:
        # Beginners get slightly higher temperature for natural human variety
        temp = 0.85 if effective_elo < 1100 else 0.65
        pred = maia_engine.predict(
            session.board,
            self_elo=effective_elo,
            oppo_elo=profile_elo,
            temperature=temp,
        )
        if pred is not None:
            chosen_move = pred.move
            guardrail_note = dda_note

            # Hybrid Maia-3 + Stockfish guardrail for mid/high Elo so AI doesn't miss obvious M1 or hang queens unnaturally
            if session.engine_mode == "maia_sf" and stockfish_engine.available and effective_elo >= 1200:
                sf_check = stockfish_engine.analyze(session.board, multipv=1, time_limit=0.05)
                if sf_check is not None and sf_check.mate_in is not None:
                    ai_mate = sf_check.mate_in if ai_color == chess.WHITE else -sf_check.mate_in
                    if ai_mate == 1:
                        chosen_move = sf_check.best_move
                        guardrail_note = f"{dda_note} · Stockfish 捕捉到一步杀"

            san = session.board.san(chosen_move)
            session.board.push(chosen_move)

            if stockfish_engine.available:
                eval_cp, _ = stockfish_engine.evaluate_position_cp(session.board, time_limit=0.05)
                wp_white = cp_to_win_prob(eval_cp)
            else:
                eval_cp = evaluate_board_cp(session.board)
                maia_wp_white = pred.win_prob if ai_color == chess.WHITE else (1.0 - pred.win_prob)
                wp_white = 0.5 * cp_to_win_prob(eval_cp) + 0.5 * maia_wp_white

            session.last_eval_cp_white = eval_cp
            session.last_win_prob_white = round(wp_white, 4)

            entry = {
                "by": "ai",
                "uci": chosen_move.uci(),
                "san": san,
                "from": chess.square_name(chosen_move.from_square),
                "to": chess.square_name(chosen_move.to_square),
                "effective_elo": pred.effective_elo,
                "dda_note": guardrail_note,
                "latency_ms": pred.latency_ms,
                "backend": pred.backend,
                "model_name": pred.model_name,
                "top_probs": pred.probabilities[:3],
                "mcts_nodes": 1,
                "ai_human_wp": pred.win_prob,
            }
            session.move_log.append(entry)
            return entry

    # Fallback adaptive teaching engine
    fb = choose_adaptive_fallback_move(session.board, target_elo=effective_elo)
    san = session.board.san(fb.move)
    session.board.push(fb.move)
    session.last_eval_cp_white = fb.eval_cp_white
    session.last_win_prob_white = round(cp_to_win_prob(fb.eval_cp_white), 4)
    entry = {
        "by": "ai",
        "uci": fb.move.uci(),
        "san": san,
        "from": chess.square_name(fb.move.from_square),
        "to": chess.square_name(fb.move.to_square),
        "effective_elo": fb.effective_elo,
        "dda_note": dda_note,
        "latency_ms": fb.latency_ms,
        "backend": "内置自适应教学引擎",
        "model_name": "AlphaBeta-Adaptive",
        "top_probs": [],
    }
    session.move_log.append(entry)
    return entry


def _evaluate_ai_resign_offer(session: GameSession, ai_move: dict[str, Any] | None) -> dict[str, Any] | None:
    """
    Allie-inspired human-like resignation behavior:
    When AI is hopelessly lost for 2 consecutive moves after move 12,
    Oscar politely offers resignation while letting beginners choose to finish the checkmate.
    """
    if session.finished or session.puzzle_id or session.resign_declined:
        return None
    if session.board.fullmove_number < 12:
        return None

    ai_color = not session.player_color
    ai_cp = session.last_eval_cp_white if ai_color == chess.WHITE else -session.last_eval_cp_white
    ai_human_wp = ai_move.get("ai_human_wp") if ai_move else None

    hopeless_by_human_val = ai_human_wp is not None and ai_human_wp < 0.08
    hopeless_by_eval = ai_cp <= -900  # Down a full Queen+ or facing forced mate

    if hopeless_by_human_val or hopeless_by_eval:
        session.ai_losing_streak += 1
    else:
        session.ai_losing_streak = 0

    if session.ai_losing_streak >= 2:
        session.ai_resign_offered = True
        return {
            "offered": True,
            "message_zh": "这盘你压制得太漂亮了，我已经无力回天，决定认输！你是想直接收下胜利，还是想继续下完练习残局将杀？",
        }
    return None


def _own_non_king_material(board: chess.Board, color: chess.Color) -> int:
    piece_vals = {
        chess.PAWN: 100,
        chess.KNIGHT: 320,
        chess.BISHOP: 330,
        chess.ROOK: 500,
        chess.QUEEN: 900,
    }
    total = 0
    for p in board.piece_map().values():
        if p.color == color and p.piece_type in piece_vals:
            total += piece_vals[p.piece_type]
    return total


def _update_placement_probe(
    session: GameSession,
    review,
    board_before: chess.Board,
) -> None:
    """
    Duolingo-style adaptive Elo probing during a 1-game placement match.
    Guards against forced-move / garbage-time accuracy inflation:
    - Single legal move (forced reply): ignored completely.
    - Very few legal moves (2-3, e.g. king escaping checks): heavily damped.
    - Hopelessly lost position (<= -600 cp) or stripped king (material <= 200):
      freezes positive Elo gain and excludes garbage-time moves from valid accuracy.
    """
    legal_count = board_before.legal_moves.count()
    own_mat = _own_non_king_material(board_before, session.player_color)
    player_cp = (
        review.eval_cp_white
        if session.player_color == chess.WHITE
        else -review.eval_cp_white
    )

    is_forced = legal_count <= 1
    is_garbage_time = player_cp <= -1200 or own_mat <= 200

    # Only count meaningful, non-forced, non-garbage-time moves in valid accuracy
    if not is_forced and not is_garbage_time:
        session.placement_valid_accuracies.append(review.move_accuracy)

    if is_forced:
        session.placement_ai_elos.append(session.placement_est_elo)
        return

    moves_n = max(1, len(session.placement_valid_accuracies))
    scale = max(0.35, 1.0 - (moves_n - 1) * 0.03)

    if review.grade == "brilliant":
        delta = 55.0
    elif review.grade == "great":
        delta = 35.0
    elif review.grade == "good":
        delta = 12.0
    elif review.grade == "inaccuracy":
        delta = -20.0
    elif review.grade == "mistake":
        delta = -45.0
    else:
        delta = -75.0
        if not is_garbage_time:
            session.placement_blunders += 1

    # Opening first 2 moves (e.g. e4/d4/Nf3) are routine; halve positive boost
    if len(session.player_accuracies) <= 2 and delta > 0:
        delta *= 0.5

    # Dampen low-choice positions (e.g. only 2-3 king escape squares)
    if legal_count <= 3 and delta > 0:
        delta *= 0.15

    # Freeze positive Elo gain only in true garbage time (stripped king / forced mate);
    # allow normal comeback climbing during regular middlegame deficits
    if is_garbage_time:
        delta = min(0.0, delta * 0.25)
    elif player_cp <= -600 and delta > 0:
        delta *= 0.45
    elif player_cp >= 350 and delta > 0:
        delta += 15.0

    new_est = int(round(session.placement_est_elo + delta * scale))
    # Keep live sparring opponent >= 400 Elo so Maia-3 stays human-like instead of pure random
    session.placement_est_elo = max(400, min(2200, new_est))
    session.base_opponent_elo = session.placement_est_elo
    session.placement_ai_elos.append(session.placement_est_elo)


def _build_placement_report(session: GameSession, result: str = "ongoing") -> dict[str, Any]:
    moves_n = len(session.player_accuracies)
    valid_accs = session.placement_valid_accuracies or session.player_accuracies
    avg_acc = (
        round(sum(valid_accs) / len(valid_accs), 1)
        if valid_accs
        else 55.0
    )
    probe_elos = session.placement_ai_elos or [session.placement_est_elo]
    # Weight the second half of the game more heavily (converged Elo)
    tail = probe_elos[len(probe_elos) // 2 :]
    converged_elo = sum(tail) / max(1, len(tail))
    peak_probe = max(probe_elos)

    # Stricter convex accuracy -> Elo curve (closer to Duolingo / Chess.com scale):
    # 50% -> ~400, 65% -> ~640, 75% -> ~900, 85% -> ~1280, 95% -> ~1800
    norm_acc = max(0.0, min(1.0, (avg_acc - 30.0) / 68.0))
    acc_anchor = 200.0 + (norm_acc ** 1.65) * 1750.0
    blended = 0.60 * converged_elo + 0.40 * acc_anchor

    player_cp = (
        session.last_eval_cp_white
        if session.player_color == chess.WHITE
        else -session.last_eval_cp_white
    )
    if result == "win":
        blended += 50.0
    elif result == "loss":
        blended -= 120.0
    else:
        blended += max(-120.0, min(70.0, player_cp / 8.0))

    blunder_rate = session.placement_blunders / max(1, len(valid_accs))
    blended -= min(240.0, blunder_rate * 600.0)

    # If lost cleanly, cap estimated Elo so it doesn't overshoot the converged opponent level
    if result == "loss":
        blended = min(blended, converged_elo)

    estimated = int(round(blended / 50.0) * 50)
    estimated = max(200, min(2200, estimated))

    if estimated < 500:
        tier = "萌新启蒙"
    elif estimated < 800:
        tier = "入门新手"
    elif estimated < 1150:
        tier = "业余初阶"
    elif estimated < 1500:
        tier = "俱乐部进阶"
    elif estimated < 1850:
        tier = "战术高手"
    else:
        tier = "大师水准"

    return {
        "estimated_elo": estimated,
        "tier_zh": tier,
        "moves_played": moves_n,
        "avg_accuracy": avg_acc,
        "peak_probe_elo": peak_probe,
        "blunders": session.placement_blunders,
        "result": result,
        "summary_zh": (
            f"你在本局定级赛走了 {moves_n} 步，Stockfish 平均准确度 {avg_acc}%，"
            f"最高应对 {peak_probe} Elo 强度，出现 {session.placement_blunders} 次漏着。"
            f"综合定级为 {estimated} Elo（{tier}）！"
        ),
    }


def _persist_finished_game(session: GameSession, result: str, reason: str, avg_acc: float) -> None:
    """Persist detailed per-move analytics into data/games.jsonl once per finished normal game."""
    if session.recorded or session.puzzle_id or session.is_placement:
        return
    player_moves = [
        {
            "san": m.get("san"),
            "uci": m.get("uci"),
            "grade": m.get("grade"),
            "cp_loss": m.get("cp_loss", 0),
            "accuracy": m.get("accuracy", 100.0),
            "phase": m.get("phase", "middlegame"),
            "tags": m.get("tags", []),
            "hung_piece_name": m.get("hung_piece_name"),
        }
        for m in session.move_log
        if m.get("by") == "player"
    ]
    if not player_moves:
        return
    append_game_record(
        {
            "game_id": session.game_id,
            "player_color": "white" if session.player_color == chess.WHITE else "black",
            "opponent_elo": session.base_opponent_elo,
            "engine_mode": session.engine_mode,
            "result": result,
            "reason": reason,
            "accuracy": round(avg_acc, 1),
            "total_plies": len(session.move_log),
            "san_moves": [m.get("san") for m in session.move_log if m.get("san")],
            "player_moves": player_moves,
        },
        profile_id=session.profile_id,
    )
    session.recorded = True


def _profile_dict(profile) -> dict[str, Any]:
    return {
        "id": profile.id,
        "name": profile.name,
        "avatar": profile.avatar,
        "elo": profile.elo,
        "peak_elo": profile.peak_elo,
        "games_played": profile.games_played,
        "wins": profile.wins,
        "draws": profile.draws,
        "losses": profile.losses,
        "streak": profile.streak,
        "solved_puzzles": profile.solved_puzzles,
        "history": profile.history,
    }


def _serialize_state(
    session: GameSession,
    coach_payload: dict[str, Any] | None = None,
    ai_move: dict[str, Any] | None = None,
    game_over: dict[str, Any] | None = None,
    elo_delta: int | None = None,
    ai_resign_offer: dict[str, Any] | None = None,
    placement_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    profile = load_profile(session.profile_id)
    avg_acc = (
        round(sum(session.player_accuracies) / len(session.player_accuracies), 1)
        if session.player_accuracies
        else 100.0
    )
    legal_hints = (
        get_legal_move_hints(session.board)
        if not session.finished and session.board.turn == session.player_color
        else {}
    )
    moves_n = len(session.player_accuracies)
    placement_info = (
        {
            "active": True,
            "moves_played": moves_n,
            "min_moves": 12,
            "confidence": 100 if session.finished else min(100, int(round(moves_n / 14.0 * 100))),
            "current_est_elo": session.placement_est_elo,
            "can_finish": moves_n >= 12 or session.finished,
        }
        if session.is_placement
        else None
    )
    return {
        "game_id": session.game_id,
        "fen": session.board.fen(),
        "turn": "white" if session.board.turn == chess.WHITE else "black",
        "player_color": "white" if session.player_color == chess.WHITE else "black",
        "in_check": session.board.is_check(),
        "king_square": (
            chess.square_name(session.board.king(session.board.turn))
            if session.board.king(session.board.turn) is not None
            else None
        ),
        "legal_moves": legal_hints,
        "captured": _captured_pieces(session.board),
        "eval_cp_white": session.last_eval_cp_white,
        "win_prob_white": session.last_win_prob_white,
        "move_log": session.move_log,
        "avg_accuracy": avg_acc,
        "engine_mode": session.engine_mode,
        "dda_enabled": session.dda_enabled,
        "puzzle": PUZZLE_MAP.get(session.puzzle_id) if session.puzzle_id else None,
        "puzzle_solved": session.puzzle_solved,
        "is_placement": session.is_placement,
        "placement_info": placement_info,
        "placement_report": placement_report,
        "ai_move": ai_move,
        "ai_resign_offer": ai_resign_offer,
        "coach": coach_payload,
        "finished": session.finished,
        "game_over": game_over,
        "elo_delta": elo_delta,
        "profile": _profile_dict(profile),
        "profiles": list_profiles(),
    }


class NewGameRequest(BaseModel):
    player_color: str = "white"
    engine_mode: str = "maia_allie"
    dda_enabled: bool = True
    puzzle_id: str | None = None
    is_placement: bool = False


class MoveRequest(BaseModel):
    game_id: str
    uci: str


class GameIdRequest(BaseModel):
    game_id: str


class ResignOfferActionRequest(BaseModel):
    game_id: str
    action: str  # "accept" | "continue"


class SetEloRequest(BaseModel):
    elo: int


class CreateProfileRequest(BaseModel):
    name: str
    starting_elo: int = 600
    avatar: str = "🦊"


class SwitchProfileRequest(BaseModel):
    profile_id: str


class RenameProfileRequest(BaseModel):
    profile_id: str
    name: str | None = None
    avatar: str | None = None


class ReviewAnalyzeRequest(BaseModel):
    game_id: str


class PlacementSubmitRequest(BaseModel):
    question_id: str
    uci: str | None = None


class PlacementFinishRequest(BaseModel):
    results: list[dict[str, Any]]
    apply: bool = False


class PlacementMatchFinishRequest(BaseModel):
    game_id: str
    apply: bool = False


class CompareLinesRequest(BaseModel):
    fen: str
    move_a_uci: str
    move_b_uci: str | None = None
    player_color: str = "white"
    min_win_prob: float = 0.15
    max_plies: int = 12


class SandboxStepRequest(BaseModel):
    fen: str
    uci: str | None = None


@app.get("/api/profiles")
def api_list_profiles() -> dict[str, Any]:
    active_id = get_active_profile_id()
    return {
        "active_id": active_id,
        "avatars": ALLOWED_AVATARS,
        "profiles": list_profiles(),
    }


@app.post("/api/profiles")
def api_create_profile(req: CreateProfileRequest) -> dict[str, Any]:
    prof = create_profile(req.name, req.starting_elo, req.avatar)
    return {
        "active_id": prof.id,
        "profile": _profile_dict(prof),
        "profiles": list_profiles(),
        "analytics": build_player_analytics(prof.id),
    }


@app.post("/api/profiles/switch")
def api_switch_profile(req: SwitchProfileRequest) -> dict[str, Any]:
    try:
        pid = set_active_profile_id(req.profile_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    prof = load_profile(pid)
    return {
        "active_id": pid,
        "profile": _profile_dict(prof),
        "profiles": list_profiles(),
        "analytics": build_player_analytics(pid),
    }


@app.post("/api/profiles/rename")
def api_rename_profile(req: RenameProfileRequest) -> dict[str, Any]:
    try:
        prof = update_profile_meta(req.profile_id, name=req.name, avatar=req.avatar)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "active_id": get_active_profile_id(),
        "profile": _profile_dict(prof),
        "profiles": list_profiles(),
    }


@app.delete("/api/profiles/{profile_id}")
def api_delete_profile(profile_id: str) -> dict[str, Any]:
    try:
        new_active = delete_profile(profile_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    prof = load_profile(new_active)
    return {
        "active_id": new_active,
        "profile": _profile_dict(prof),
        "profiles": list_profiles(),
        "analytics": build_player_analytics(new_active),
    }


@app.get("/api/analytics")
def api_analytics() -> dict[str, Any]:
    return build_player_analytics()


@app.get("/api/status")
def api_status() -> dict[str, Any]:
    profile = load_profile()
    return {
        "engine": {
            "maia_available": maia_engine.available,
            "backend": maia_engine.backend,
            "model_name": maia_engine.model_name,
            "npu_note": maia_engine.npu_note,
            "stockfish_available": stockfish_engine.available,
            "stockfish_name": stockfish_engine.version_name,
        },
        "profile": _profile_dict(profile),
        "profiles": list_profiles(),
        "avatars": ALLOWED_AVATARS,
        "puzzles": PUZZLES,
        "analytics": build_player_analytics(profile.id),
    }


@app.post("/api/game/new")
def api_new_game(req: NewGameRequest) -> dict[str, Any]:
    profile = load_profile()
    gid = uuid.uuid4().hex[:12]

    if req.puzzle_id:
        puzzle = PUZZLE_MAP.get(req.puzzle_id)
        if not puzzle:
            raise HTTPException(status_code=404, detail="未找到该练习题")
        board = chess.Board(puzzle["fen"])
        player_color = board.turn
        session = GameSession(
            game_id=gid,
            profile_id=profile.id,
            board=board,
            player_color=player_color,
            engine_mode=req.engine_mode,
            dda_enabled=False,
            base_opponent_elo=puzzle["difficulty"],
            puzzle_id=puzzle["id"],
            last_eval_cp_white=evaluate_board_cp(board),
            last_win_prob_white=round(cp_to_win_prob(evaluate_board_cp(board)), 4),
        )
        GAMES[gid] = session
        coach = {
            "grade": "info",
            "label_zh": f"练习：{puzzle['category']}",
            "mood": "happy",
            "message_zh": puzzle["prompt"],
        }
        return _serialize_state(session, coach_payload=coach)

    board = chess.Board()
    player_color = chess.WHITE if req.player_color != "black" else chess.BLACK
    mode = req.engine_mode
    if mode in ("maia_allie", "maia_sf", "maia") and not maia_engine.available:
        mode = "stockfish" if stockfish_engine.available else "fallback"
    elif mode == "stockfish" and not stockfish_engine.available:
        mode = "fallback"

    session = GameSession(
        game_id=gid,
        profile_id=profile.id,
        board=board,
        player_color=player_color,
        engine_mode=mode,
        dda_enabled=False if req.is_placement else req.dda_enabled,
        base_opponent_elo=600 if req.is_placement else profile.elo,
        is_placement=req.is_placement,
        placement_est_elo=600,
    )
    GAMES[gid] = session

    ai_move = None
    if player_color == chess.BLACK:
        ai_move = _ai_play_turn(session, session.base_opponent_elo, 0 if req.is_placement else profile.streak)

    if req.is_placement:
        coach_msg = (
            "欢迎来到严格模式「实战定级赛」！我将从 600 Elo 起步，根据你每步的发挥实时升降强度"
            "（定级期间自动关闭防送子红标以测真实棋力）。下满 12 步可提前结算，或下完整局出分！"
        )
        label_zh = "实战定级赛开始"
    else:
        coach_msg = (
            f"你好！我是你的动态 Elo 陪练奥斯卡（当前为你匹配约 {profile.elo} Elo 水平）。"
            "选中棋子后会标出合法步和危险预警，放轻松，尽情下吧！"
        )
        if ai_move:
            coach_msg = f"我执白先走了 {ai_move['san']}！轮到你执黑应对，选中棋子可以看到安全与危险提示哦。"
        label_zh = "新对局开始"

    return _serialize_state(
        session,
        coach_payload={
            "grade": "info",
            "label_zh": label_zh,
            "mood": "happy",
            "message_zh": coach_msg,
        },
        ai_move=ai_move,
    )


@app.post("/api/game/move")
def api_move(req: MoveRequest) -> dict[str, Any]:
    session = GAMES.get(req.game_id)
    if not session:
        raise HTTPException(status_code=404, detail="对局不存在，请重新开局")
    if session.finished:
        raise HTTPException(status_code=400, detail="对局已结束")

    try:
        move = chess.Move.from_uci(req.uci)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="非法走法格式") from exc

    if move not in session.board.legal_moves:
        # Handle auto-queen promotion convenience if user didn't pick promotion piece
        promo_q = chess.Move(move.from_square, move.to_square, promotion=chess.QUEEN)
        if promo_q in session.board.legal_moves:
            move = promo_q
        else:
            raise HTTPException(status_code=400, detail="该走法不符合国际象棋规则")

    # Puzzle mode handling
    if session.puzzle_id:
        puzzle = PUZZLE_MAP[session.puzzle_id]
        san = session.board.san(move)
        b_test = session.board.copy(stack=False)
        b_test.push(move)

        is_correct = move.uci() in puzzle["solution"] or (
            puzzle["category"] == "一步将杀" and b_test.is_checkmate()
        )
        if is_correct:
            session.board.push(move)
            session.puzzle_solved = True
            session.finished = True
            session.move_log.append(
                {
                    "by": "player",
                    "uci": move.uci(),
                    "san": san,
                    "from": chess.square_name(move.from_square),
                    "to": chess.square_name(move.to_square),
                    "grade": "brilliant",
                    "label_zh": "正解！",
                }
            )
            mark_puzzle_solved(puzzle["id"], profile_id=session.profile_id)
            return _serialize_state(
                session,
                coach_payload={
                    "grade": "brilliant",
                    "label_zh": "练习通关！",
                    "mood": "cheering",
                    "message_zh": puzzle["success_msg"],
                },
                game_over={"result": "win", "reason": "练习题完成！"},
            )
        else:
            return _serialize_state(
                session,
                coach_payload={
                    "grade": "mistake",
                    "label_zh": "再想想哦",
                    "mood": "thinking",
                    "message_zh": f"走 {san} 还不是本题最优解哦！提示：{puzzle['hint']}",
                },
            )

    # Normal match mode
    board_before = session.board.copy(stack=False)
    san = board_before.san(move)
    review = review_player_move(
        board_before,
        move,
        maia=maia_engine if session.engine_mode in ("maia_allie", "maia_sf", "maia") else None,
        stockfish=stockfish_engine if stockfish_engine.available else None,
    )

    session.board.push(move)
    session.player_accuracies.append(review.move_accuracy)
    session.last_eval_cp_white = review.eval_cp_white
    session.last_win_prob_white = review.win_prob_white
    if session.is_placement:
        _update_placement_probe(session, review, board_before)
    session.move_log.append(
        {
            "by": "player",
            "uci": move.uci(),
            "san": san,
            "from": chess.square_name(move.from_square),
            "to": chess.square_name(move.to_square),
            "grade": review.grade,
            "label_zh": review.label_zh,
            "cp_loss": review.cp_loss,
            "accuracy": review.move_accuracy,
            "phase": review.phase,
            "tags": review.tags or [],
            "hung_piece_name": review.hung_piece_name,
            "fen_before": board_before.fen(),
            "best_move_uci": review.best_move_uci,
            "best_move_san": review.best_move_san,
        }
    )

    coach_payload = {
        "grade": review.grade,
        "label_zh": review.label_zh,
        "mood": review.mood,
        "message_zh": review.message_zh,
        "best_move_san": review.best_move_san,
        "best_move_uci": review.best_move_uci,
        "cp_loss": review.cp_loss,
        "move_accuracy": review.move_accuracy,
        "judge": review.judge,
    }

    # Check if player's move ended the game
    over = _game_over_info(session.board, session.player_color)
    if over:
        session.finished = True
        if session.is_placement:
            p_report = _build_placement_report(session, result=over["result"])
            return _serialize_state(
                session,
                coach_payload=coach_payload,
                game_over=over,
                placement_report=p_report,
            )
        avg_acc = sum(session.player_accuracies) / max(1, len(session.player_accuracies))
        _persist_finished_game(session, over["result"], over["reason"], avg_acc)
        _, delta = update_player_elo(
            result=over["result"],
            opponent_elo=session.base_opponent_elo,
            accuracy=avg_acc,
            engine_mode=session.engine_mode,
            profile_id=session.profile_id,
        )
        return _serialize_state(
            session,
            coach_payload=coach_payload,
            game_over=over,
            elo_delta=delta,
        )

    # AI replies
    profile = load_profile(session.profile_id)
    ai_move = _ai_play_turn(
        session,
        session.placement_est_elo if session.is_placement else profile.elo,
        0 if session.is_placement else profile.streak,
    )

    over = _game_over_info(session.board, session.player_color)
    elo_delta = None
    placement_report = None
    if over:
        session.finished = True
        if session.is_placement:
            placement_report = _build_placement_report(session, result=over["result"])
        else:
            avg_acc = sum(session.player_accuracies) / max(1, len(session.player_accuracies))
            _persist_finished_game(session, over["result"], over["reason"], avg_acc)
            _, elo_delta = update_player_elo(
                result=over["result"],
                opponent_elo=session.base_opponent_elo,
                accuracy=avg_acc,
                engine_mode=session.engine_mode,
                profile_id=session.profile_id,
            )
        if over["result"] == "loss":
            coach_payload = {
                "grade": "blunder",
                "label_zh": "对局结束",
                "mood": "worried",
                "message_zh": f"奥斯卡走了 {ai_move['san']} 完成将杀！别气馁，下局我会自动微调难度，陪你继续进步。",
            }
        elif over["result"] == "draw":
            coach_payload = {
                "grade": "good",
                "label_zh": "平局握手",
                "mood": "happy",
                "message_zh": f"双方弈和（{over['reason']}）！很稳健的一盘棋。",
            }

    ai_resign_offer = None if over else _evaluate_ai_resign_offer(session, ai_move)

    return _serialize_state(
        session,
        coach_payload=coach_payload,
        ai_move=ai_move,
        game_over=over,
        elo_delta=elo_delta,
        ai_resign_offer=ai_resign_offer,
        placement_report=placement_report,
    )


@app.post("/api/game/undo")
def api_undo(req: GameIdRequest) -> dict[str, Any]:
    session = GAMES.get(req.game_id)
    if not session:
        raise HTTPException(status_code=404, detail="对局不存在")
    if session.puzzle_id:
        puzzle = PUZZLE_MAP[session.puzzle_id]
        session.board = chess.Board(puzzle["fen"])
        session.finished = False
        session.puzzle_solved = False
        session.move_log.clear()
        return _serialize_state(
            session,
            coach_payload={
                "grade": "info",
                "label_zh": "重置练习",
                "mood": "happy",
                "message_zh": puzzle["prompt"],
            },
        )

    if not session.board.move_stack:
        return _serialize_state(
            session,
            coach_payload={
                "grade": "info",
                "label_zh": "已在开局",
                "mood": "happy",
                "message_zh": "现在已经是第一步啦，直接开始走棋吧！",
            },
        )

    # Undo back to player's turn (typically 2 plies: AI + Player)
    popped = 0
    while session.board.move_stack and popped < 2:
        session.board.pop()
        if session.move_log:
            last = session.move_log.pop()
            if last.get("by") == "player" and session.player_accuracies:
                session.player_accuracies.pop()
        popped += 1
        if session.board.turn == session.player_color:
            break

    session.finished = False
    cp = evaluate_board_cp(session.board)
    session.last_eval_cp_white = cp
    session.last_win_prob_white = round(cp_to_win_prob(cp), 4)

    return _serialize_state(
        session,
        coach_payload={
            "grade": "info",
            "label_zh": "已悔棋",
            "mood": "happy",
            "message_zh": "没关系！回到上一步重新思考，发现更好的走法正是提升棋力的秘诀。",
        },
    )


@app.post("/api/game/hint")
def api_hint(req: GameIdRequest) -> dict[str, Any]:
    session = GAMES.get(req.game_id)
    if not session:
        raise HTTPException(status_code=404, detail="对局不存在")
    if session.finished:
        return {"hint": None, "reason": "对局已结束"}

    if session.puzzle_id:
        puzzle = PUZZLE_MAP[session.puzzle_id]
        sol_uci = puzzle["solution"][0]
        mv = chess.Move.from_uci(sol_uci)
        return {
            "uci": sol_uci,
            "san": session.board.san(mv),
            "from": chess.square_name(mv.from_square),
            "to": chess.square_name(mv.to_square),
            "reason": puzzle["hint"],
        }

    profile = load_profile(session.profile_id)
    return get_coach_hint(
        session.board,
        player_elo=profile.elo,
        maia=maia_engine if session.engine_mode in ("maia_allie", "maia_sf", "maia") else None,
        stockfish=stockfish_engine if stockfish_engine.available else None,
    )


@app.post("/api/game/resign-offer")
def api_resign_offer(req: ResignOfferActionRequest) -> dict[str, Any]:
    session = GAMES.get(req.game_id)
    if not session:
        raise HTTPException(status_code=404, detail="对局不存在")
    if session.finished:
        return _serialize_state(session)

    if req.action == "accept":
        session.finished = True
        session.ai_resign_offered = False
        if session.is_placement:
            p_report = _build_placement_report(session, result="win")
            return _serialize_state(
                session,
                coach_payload={
                    "grade": "brilliant",
                    "label_zh": "定级赛完胜！",
                    "mood": "cheering",
                    "message_zh": "太强了！奥斯卡已认输，实战定级报告已生成！",
                },
                game_over={"result": "win", "reason": "奥斯卡主动认输"},
                placement_report=p_report,
            )
        avg_acc = (
            sum(session.player_accuracies) / len(session.player_accuracies)
            if session.player_accuracies
            else 80.0
        )
        _persist_finished_game(session, "win", "奥斯卡主动认输", avg_acc)
        _, delta = update_player_elo(
            result="win",
            opponent_elo=session.base_opponent_elo,
            accuracy=avg_acc,
            engine_mode=session.engine_mode,
            profile_id=session.profile_id,
        )
        return _serialize_state(
            session,
            coach_payload={
                "grade": "brilliant",
                "label_zh": "对手认输！",
                "mood": "cheering",
                "message_zh": "恭喜获胜！这盘棋你的优势建立得非常扎实，奥斯卡心服口服！",
            },
            game_over={"result": "win", "reason": "奥斯卡主动认输"},
            elo_delta=delta,
        )

    session.resign_declined = True
    session.ai_resign_offered = False
    return _serialize_state(
        session,
        coach_payload={
            "grade": "great",
            "label_zh": "继续将杀训练",
            "mood": "happy",
            "message_zh": "好志气！那我继续陪你把这盘棋下完，亲自把黑/白王将死吧！",
        },
    )


@app.post("/api/game/resign")
def api_resign(req: GameIdRequest) -> dict[str, Any]:
    session = GAMES.get(req.game_id)
    if not session:
        raise HTTPException(status_code=404, detail="对局不存在")
    if session.finished:
        return _serialize_state(session)

    session.finished = True
    if session.is_placement:
        p_report = _build_placement_report(session, result="loss")
        return _serialize_state(
            session,
            coach_payload={
                "grade": "info",
                "label_zh": "定级赛结束",
                "mood": "happy",
                "message_zh": "已根据你在本局定级赛中的实战表现生成初始 Elo 报告！",
            },
            game_over={"result": "loss", "reason": "结束定级赛"},
            placement_report=p_report,
        )
    if session.puzzle_id:
        return _serialize_state(
            session,
            coach_payload={
                "grade": "info",
                "label_zh": "结束练习",
                "mood": "thinking",
                "message_zh": "可以先看看提示，或换一道练习题试试！",
            },
            game_over={"result": "loss", "reason": "放弃练习"},
        )

    avg_acc = (
        sum(session.player_accuracies) / len(session.player_accuracies)
        if session.player_accuracies
        else 55.0
    )
    _persist_finished_game(session, "loss", "主动认输", avg_acc)
    _, delta = update_player_elo(
        result="loss",
        opponent_elo=session.base_opponent_elo,
        accuracy=avg_acc,
        engine_mode=session.engine_mode,
        profile_id=session.profile_id,
    )
    return _serialize_state(
        session,
        coach_payload={
            "grade": "info",
            "label_zh": "已认输",
            "mood": "happy",
            "message_zh": "没关系，及时总结、开启新局最重要！我已经根据你的表现更新了动态 Elo。",
        },
        game_over={"result": "loss", "reason": "主动认输"},
        elo_delta=delta,
    )


@app.post("/api/profile/elo")
def api_set_elo(req: SetEloRequest) -> dict[str, Any]:
    profile = set_manual_elo(req.elo)
    return {
        "elo": profile.elo,
        "peak_elo": profile.peak_elo,
        "history": profile.history,
    }


@app.get("/api/review/games")
def api_review_games() -> dict[str, Any]:
    records = load_game_records(limit=30)
    games = [
        {
            "game_id": g.get("game_id", ""),
            "timestamp": g.get("timestamp", 0),
            "player_color": g.get("player_color", "white"),
            "opponent_elo": g.get("opponent_elo", 600),
            "result": g.get("result", "loss"),
            "reason": g.get("reason", ""),
            "accuracy": g.get("accuracy", 0.0),
            "total_plies": g.get("total_plies", len(g.get("san_moves", []))),
            "blunders": sum(1 for m in g.get("player_moves", []) if m.get("grade") == "blunder"),
        }
        for g in reversed(records)
        if g.get("san_moves")
    ]
    return {"games": games}


@app.post("/api/review/analyze")
def api_review_analyze(req: ReviewAnalyzeRequest) -> dict[str, Any]:
    # 1. Check active in-memory session first
    session = GAMES.get(req.game_id)
    if session is not None and not session.puzzle_id:
        san_moves = [m["san"] for m in session.move_log if m.get("san")]
        if not san_moves:
            raise HTTPException(status_code=400, detail="当前对局还没有走棋记录")
        over = _game_over_info(session.board, session.player_color)
        return analyze_game_for_review(
            game_id=session.game_id,
            san_moves=san_moves,
            player_color="white" if session.player_color == chess.WHITE else "black",
            opponent_elo=session.base_opponent_elo,
            result=over["result"] if over else "ongoing",
            reason=over["reason"] if over else "对局进行中",
            stockfish=stockfish_engine if stockfish_engine.available else None,
            use_cache=session.finished,
        )

    # 2. Search saved games in active profile
    records = load_game_records(limit=100)
    target = next((g for g in reversed(records) if g.get("game_id") == req.game_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="未找到该对局记录")
    san_moves = target.get("san_moves") or []
    if not san_moves:
        raise HTTPException(status_code=400, detail="该历史对局缺少完整棋谱，无法复盘")

    return analyze_game_for_review(
        game_id=str(target.get("game_id", req.game_id)),
        san_moves=san_moves,
        player_color=str(target.get("player_color", "white")),
        opponent_elo=int(target.get("opponent_elo", 800)),
        result=str(target.get("result", "win")),
        reason=str(target.get("reason", "")),
        stockfish=stockfish_engine if stockfish_engine.available else None,
        use_cache=True,
    )


@app.get("/api/placement/questions")
def api_placement_questions() -> dict[str, Any]:
    return {"questions": get_placement_questions()}


@app.post("/api/placement/submit")
def api_placement_submit(req: PlacementSubmitRequest) -> dict[str, Any]:
    try:
        return evaluate_placement_move(
            question_id=req.question_id,
            uci=req.uci,
            stockfish=stockfish_engine if stockfish_engine.available else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/placement/finish")
def api_placement_finish(req: PlacementFinishRequest) -> dict[str, Any]:
    summary = compute_placement_elo(req.results)
    if req.apply:
        profile = set_manual_elo(summary["estimated_elo"])
        summary["profile"] = _profile_dict(profile)
    return summary


@app.post("/api/game/compare")
def api_compare_lines(req: CompareLinesRequest) -> dict[str, Any]:
    try:
        return compare_two_lines(
            fen=req.fen,
            move_a_uci=req.move_a_uci,
            move_b_uci=req.move_b_uci,
            player_color_str=req.player_color,
            stockfish=stockfish_engine if stockfish_engine.available else None,
            min_win_prob=req.min_win_prob,
            max_plies=req.max_plies,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/sandbox/step")
def api_sandbox_step(req: SandboxStepRequest) -> dict[str, Any]:
    try:
        board = chess.Board(req.fen)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="非法 FEN 局面") from exc

    played_san = None
    played_uci = None
    played_from = None
    played_to = None

    if req.uci:
        try:
            mv = chess.Move.from_uci(req.uci)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="非法走法格式") from exc
        if mv not in board.legal_moves:
            promo_q = chess.Move(mv.from_square, mv.to_square, promotion=chess.QUEEN)
            if promo_q in board.legal_moves:
                mv = promo_q
            else:
                raise HTTPException(status_code=400, detail="该走法不符合国际象棋规则")
        played_san = board.san(mv)
        played_uci = mv.uci()
        played_from = chess.square_name(mv.from_square)
        played_to = chess.square_name(mv.to_square)
        board.push(mv)

    top_lines: list[dict[str, Any]] = []
    eval_cp_white = evaluate_board_cp(board)
    mate_in: int | None = None

    if board.is_checkmate():
        eval_cp_white = -30000 if board.turn == chess.WHITE else 30000
        mate_in = 0
    elif board.is_game_over():
        eval_cp_white = 0
    elif stockfish_engine.available:
        ev = stockfish_engine.analyze(board, multipv=3, time_limit=0.06)
        if ev is not None:
            eval_cp_white = ev.score_cp_white
            mate_in = ev.mate_in
            for mv_cand, cp_mover in ev.top_moves[:3]:
                cp_w = cp_mover if board.turn == chess.WHITE else -cp_mover
                if abs(cp_w) >= 20000:
                    ev_txt = "+M" if cp_w > 0 else "-M"
                else:
                    ev_txt = f"{cp_w / 100.0:+.1f}"
                pv_sans: list[str] = []
                if ev.top_pvs and mv_cand in ev.top_pvs:
                    bt = board.copy(stack=False)
                    for pm in ev.top_pvs[mv_cand][:4]:
                        if pm not in bt.legal_moves:
                            break
                        pv_sans.append(bt.san(pm))
                        bt.push(pm)
                top_lines.append(
                    {
                        "san": board.san(mv_cand),
                        "uci": mv_cand.uci(),
                        "from": chess.square_name(mv_cand.from_square),
                        "to": chess.square_name(mv_cand.to_square),
                        "eval_text": ev_txt,
                        "pv_text": " ".join(pv_sans),
                    }
                )

    return {
        "fen": board.fen(),
        "turn": "white" if board.turn == chess.WHITE else "black",
        "san": played_san,
        "uci": played_uci,
        "from": played_from,
        "to": played_to,
        "in_check": board.is_check(),
        "game_over": board.is_game_over(),
        "king_square": (
            chess.square_name(board.king(board.turn))
            if board.king(board.turn) is not None
            else None
        ),
        "captured": _captured_pieces(board),
        "legal_moves": {} if board.is_game_over() else get_legal_move_hints(board),
        "eval_cp_white": eval_cp_white,
        "win_prob_white": round(cp_to_win_prob(eval_cp_white), 4),
        "mate_in": mate_in,
        "top_lines": top_lines,
    }


@app.post("/api/placement/match/finish")
def api_placement_match_finish(req: PlacementMatchFinishRequest) -> dict[str, Any]:
    session = GAMES.get(req.game_id)
    if not session or not session.is_placement:
        raise HTTPException(status_code=404, detail="未找到进行中的实战定级赛")
    if len(session.player_accuracies) < 6 and not session.finished:
        raise HTTPException(status_code=400, detail="请至少走满 6 步再结算定级")

    over = _game_over_info(session.board, session.player_color)
    result = over["result"] if over else "ongoing"
    session.finished = True
    report = _build_placement_report(session, result=result)
    if req.apply:
        profile = set_manual_elo(report["estimated_elo"], profile_id=session.profile_id)
        report["profile"] = _profile_dict(profile)
    return report


@app.middleware("http")
async def no_cache_static(request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        if not request.url.path.endswith(".svg"):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


@app.get("/")
def index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")


app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")
