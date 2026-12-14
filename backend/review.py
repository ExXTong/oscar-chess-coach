from __future__ import annotations

from collections import Counter
from typing import Any

import chess

from .coach import _detect_fork, _square_risk_after_move, piece_name
from .fallback_engine import PIECE_VALUES, cp_to_win_prob, evaluate_board_cp, evaluate_moves
from .stockfish_engine import StockfishEngine

_REVIEW_CACHE: dict[str, dict[str, Any]] = {}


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

    white_captured: list[str] = []
    for sym in ("q", "r", "b", "n", "p"):
        white_captured.extend([sym] * max(0, start_counts[sym] - current[sym]))

    black_captured: list[str] = []
    for sym in ("Q", "R", "B", "N", "P"):
        black_captured.extend([sym] * max(0, start_counts[sym] - current[sym]))

    return {"white": white_captured, "black": black_captured}


def _eval_position(
    board: chess.Board,
    stockfish: StockfishEngine | None,
    time_limit: float = 0.035,
) -> tuple[chess.Move | None, int, int | None]:
    """Return (best_move, score_cp_white, mate_in_white_pov)."""
    if board.is_checkmate():
        return None, (-30000 if board.turn == chess.WHITE else 30000), 0
    if board.is_game_over():
        return None, 0, None

    if stockfish and stockfish.available:
        ev = stockfish.analyze(board, multipv=1, time_limit=time_limit)
        if ev is not None:
            return ev.best_move, ev.score_cp_white, ev.mate_in

    scored = evaluate_moves(board, depth=2)
    if not scored:
        return None, evaluate_board_cp(board), None
    best_mv, best_cp_mover = scored[0]
    cp_white = best_cp_mover if board.turn == chess.WHITE else -best_cp_mover
    return best_mv, cp_white, None


def _mate_for_mover(mate_white: int | None, mover: chess.Color) -> int | None:
    """Convert a mate-in-N score from White's perspective to the mover's perspective."""
    if mate_white is None or mate_white == 0:
        return None
    return mate_white if mover == chess.WHITE else -mate_white


def analyze_game_for_review(
    game_id: str,
    san_moves: list[str],
    player_color: str,
    opponent_elo: int = 800,
    result: str = "win",
    reason: str = "",
    stockfish: StockfishEngine | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    """
    Replay a full game from initial position, evaluate every ply once with Stockfish,
    and produce frame-by-frame review data with best-move & refutation arrows.
    """
    cache_key = f"{game_id}:{len(san_moves)}"
    if use_cache and cache_key in _REVIEW_CACHE:
        return _REVIEW_CACHE[cache_key]

    p_color = chess.WHITE if player_color == "white" else chess.BLACK

    # 1. Replay all boards
    boards: list[chess.Board] = [chess.Board()]
    moves: list[chess.Move] = []
    clean_sans: list[str] = []

    b = chess.Board()
    for s in san_moves:
        try:
            mv = b.parse_san(s)
        except Exception:
            break
        clean_sans.append(b.san(mv))
        moves.append(mv)
        b.push(mv)
        boards.append(b.copy(stack=False))

    # 2. Evaluate each position once (N+1 calls total)
    evals: list[tuple[chess.Move | None, int, int | None]] = [
        _eval_position(pos, stockfish=stockfish, time_limit=0.035)
        for pos in boards
    ]

    # 3. Build frames
    frames: list[dict[str, Any]] = []
    init_cp = evals[0][1]
    frames.append(
        {
            "ply": 0,
            "fen": boards[0].fen(),
            "san": None,
            "uci": None,
            "from": None,
            "to": None,
            "by": None,
            "in_check": False,
            "king_square": None,
            "captured": _captured_pieces(boards[0]),
            "eval_cp_white": init_cp,
            "win_prob_white": round(cp_to_win_prob(init_cp), 4),
            "mate_in": evals[0][2],
            "grade": "info",
            "label_zh": "开局",
            "mood": "happy",
            "cp_loss": 0,
            "accuracy": 100.0,
            "best_move_san": None,
            "best_move_from": None,
            "best_move_to": None,
            "refutation_san": None,
            "refutation_from": None,
            "refutation_to": None,
            "comment_zh": "复盘模式：点击下方按钮、胜率曲线、棋谱或按键盘 ← / → 逐手回顾对局。",
        }
    )

    player_accs: list[float] = []
    grade_counts: Counter[str] = Counter()
    critical_plies: list[int] = []

    for idx, mv in enumerate(moves, start=1):
        b_before = boards[idx - 1]
        b_after = boards[idx]
        mover = b_before.turn
        by = "player" if mover == p_color else "ai"
        san = clean_sans[idx - 1]

        best_mv, cp_before_w, mate_before = evals[idx - 1]
        ref_mv, cp_after_w, mate_after = evals[idx]

        best_san = b_before.san(best_mv) if best_mv is not None else None
        ref_san = b_after.san(ref_mv) if ref_mv is not None else None

        # Mate scores are converted to the mover's perspective:
        # positive = mover mates in N, negative = mover gets mated in N.
        mover_best_mate = _mate_for_mover(mate_before, mover)
        mover_after_mate = _mate_for_mover(mate_after, mover)
        opp_mate_in: int | None = (
            -mover_after_mate
            if mover_after_mate is not None and mover_after_mate < 0
            else None
        )
        missed_mate_in: int | None = None
        if (
            mover_best_mate is not None
            and mover_best_mate > 0
            and best_mv is not None
            and mv != best_mv
            and not b_after.is_checkmate()
            and (mover_after_mate is None or mover_after_mate > mover_best_mate)
        ):
            missed_mate_in = mover_best_mate

        mate_loss = False
        cp_loss: int | None
        if b_after.is_checkmate() or (best_mv is not None and mv == best_mv):
            cp_loss = 0
            acc = 100.0
        elif opp_mate_in is not None:
            mate_loss = True
            cp_loss = None
            acc = 5.0
        elif missed_mate_in is not None:
            mate_loss = True
            cp_loss = None
            acc = 10.0
        else:
            best_cp_mover = cp_before_w if mover == chess.WHITE else -cp_before_w
            played_cp_mover = cp_after_w if mover == chess.WHITE else -cp_after_w
            cp_loss = max(0, best_cp_mover - played_cp_mover)
            acc = round(max(5.0, min(100.0, 100.0 * (2.71828 ** (-cp_loss / 220.0)))), 1)

        captured_piece = b_before.piece_at(mv.to_square)
        fork_targets = _detect_fork(b_after, mv.to_square, mover)
        risk_level, risk_note = _square_risk_after_move(b_before, mv)

        # Grade & explanation
        who = "你" if by == "player" else "对手"
        if b_after.is_checkmate():
            grade, label, mood = "brilliant", "绝杀！", "cheering"
            comment = f"第 {idx} 步：{who}走出 {san} 直接将杀，锁定胜局！"
        elif missed_mate_in is not None:
            grade, label, mood = "blunder", "漏着", "shocked"
            comment = (
                f"错过绝杀！此时走绿箭头 {best_san} 其实有 {missed_mate_in} 步必杀，"
                f"走 {san} 让对手逃出生天。"
            )
        elif opp_mate_in is not None:
            grade, label, mood = "blunder", "漏着", "shocked"
            ref_part = f"红箭头 {ref_san} " if ref_san else ""
            comment = (
                f"致命漏算！{who}走 {san} 后，对方其实有 {ref_part}开始的 {opp_mate_in} 步必杀！"
                f"（哪怕{who}瞄着下一步将死对手也来不及）。正确应走绿箭头 {best_san}。"
            )
        elif cp_loss is not None and cp_loss <= 15 and (
            len(fork_targets) >= 2
            or (captured_piece and PIECE_VALUES[captured_piece.piece_type] >= 500)
        ):
            grade, label, mood = "brilliant", "妙手！", "cheering"
            if len(fork_targets) >= 2:
                comment = f"漂亮的一招“捉双”！{who}走 {san} 同时威胁 {' 和 '.join(fork_targets[:2])}。"
            else:
                comment = f"精准吃掉对方大子（{san}），几乎无损！"
        elif cp_loss is not None and cp_loss <= 25:
            grade, label, mood = "great", "好棋", "happy"
            comment = f"{who}这步 {san} 下得非常精准（损失 {cp_loss} cp），完全符合引擎思路。"
        elif cp_loss is not None and cp_loss <= 65:
            grade, label, mood = "good", "稳健", "happy"
            comment = f"{san} 是稳健着法（损失 {cp_loss} cp）。引擎最推荐的是 {best_san}。"
        elif cp_loss is not None and cp_loss <= 135:
            grade, label, mood = "inaccuracy", "缓手", "thinking"
            comment = f"{who}走 {san} 稍慢了一步（损失 {cp_loss} cp）。绿箭头 {best_san} 更主动。"
        elif cp_loss is not None and cp_loss <= 260:
            grade, label, mood = "mistake", "失误", "worried"
            ref_part = f"对手可走红箭头 {ref_san} 反击。" if ref_san else ""
            comment = f"{who}走 {san} 出现失误（损失 {cp_loss} cp）。{ref_part}推荐改走绿箭头 {best_san}。"
        else:
            grade, label, mood = "blunder", "漏着", "shocked"
            if risk_level == "danger" and risk_note:
                loss_str = f"损失 {cp_loss} cp" if cp_loss is not None else "必杀局面"
                comment = f"{risk_note}。推荐改走绿箭头 {best_san}（{loss_str}）。"
            else:
                ref_part = f"对方走红箭头 {ref_san} 即可抓住破绽。" if ref_san else ""
                loss_str = (
                    f"损失较大（{cp_loss} cp）"
                    if cp_loss is not None
                    else "局势急转直下"
                )
                comment = f"{who}走 {san} {loss_str}。{ref_part}更佳选择是绿箭头 {best_san}。"

        if by == "player":
            player_accs.append(acc)
            grade_counts[grade] += 1
            if grade in ("mistake", "blunder"):
                critical_plies.append(idx)

        show_best_arrow = (
            best_mv is not None
            and mv != best_mv
            and grade in ("inaccuracy", "mistake", "blunder")
        )
        show_ref_arrow = (
            ref_mv is not None
            and (opp_mate_in is not None or grade in ("mistake", "blunder"))
        )

        frames.append(
            {
                "ply": idx,
                "fen": b_after.fen(),
                "san": san,
                "uci": mv.uci(),
                "from": chess.square_name(mv.from_square),
                "to": chess.square_name(mv.to_square),
                "by": by,
                "in_check": b_after.is_check(),
                "king_square": (
                    chess.square_name(b_after.king(b_after.turn))
                    if b_after.king(b_after.turn) is not None
                    else None
                ),
                "captured": _captured_pieces(b_after),
                "eval_cp_white": cp_after_w,
                "win_prob_white": round(cp_to_win_prob(cp_after_w), 4),
                "mate_in": mate_after,
                "mate_loss": mate_loss,
                "grade": grade,
                "label_zh": label,
                "mood": mood,
                "cp_loss": cp_loss,
                "accuracy": acc,
                "best_move_san": best_san if show_best_arrow else None,
                "best_move_from": chess.square_name(best_mv.from_square) if show_best_arrow and best_mv else None,
                "best_move_to": chess.square_name(best_mv.to_square) if show_best_arrow and best_mv else None,
                "refutation_san": ref_san if show_ref_arrow else None,
                "refutation_from": chess.square_name(ref_mv.from_square) if show_ref_arrow and ref_mv else None,
                "refutation_to": chess.square_name(ref_mv.to_square) if show_ref_arrow and ref_mv else None,
                "comment_zh": comment,
            }
        )

    avg_acc = round(sum(player_accs) / max(1, len(player_accs)), 1)
    report = {
        "game_id": game_id,
        "player_color": player_color,
        "opponent_elo": opponent_elo,
        "result": result,
        "reason": reason,
        "accuracy": avg_acc,
        "total_plies": len(moves),
        "critical_plies": critical_plies,
        "grades": {
            "brilliant": grade_counts["brilliant"],
            "great": grade_counts["great"],
            "good": grade_counts["good"],
            "inaccuracy": grade_counts["inaccuracy"],
            "mistake": grade_counts["mistake"],
            "blunder": grade_counts["blunder"],
        },
        "frames": frames,
    }

    if len(_REVIEW_CACHE) > 20:
        _REVIEW_CACHE.clear()
    _REVIEW_CACHE[cache_key] = report
    return report
