from __future__ import annotations

from typing import Any

import chess

from .fallback_engine import cp_to_win_prob, evaluate_board_cp, evaluate_moves
from .stockfish_engine import StockfishEngine


def _eval_and_best(
    board: chess.Board,
    stockfish: StockfishEngine | None,
    time_limit: float = 0.045,
) -> tuple[chess.Move | None, int, int | None]:
    """Return (best_move, eval_cp_white, mate_in_white_pov)."""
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
    mv, cp_mover = scored[0]
    cp_w = cp_mover if board.turn == chess.WHITE else -cp_mover
    return mv, cp_w, None


def _player_wp(eval_cp_white: int, player_color: chess.Color) -> float:
    wp_w = cp_to_win_prob(eval_cp_white)
    return wp_w if player_color == chess.WHITE else (1.0 - wp_w)


def _format_eval_text(eval_cp_white: int, mate_in: int | None, player_color: chess.Color) -> str:
    if mate_in is not None and mate_in != 0:
        p_m = mate_in if player_color == chess.WHITE else -mate_in
        return f"我方 {abs(p_m)} 步必杀" if p_m > 0 else f"遭对手 {abs(p_m)} 步必杀"
    p_cp = eval_cp_white if player_color == chess.WHITE else -eval_cp_white
    if p_cp >= 20000:
        return "我方将杀"
    if p_cp <= -20000:
        return "被对手将杀"
    pawns = p_cp / 100.0
    return f"+{pawns:.1f} 兵" if pawns >= 0 else f"{pawns:.1f} 兵"


def _simulate_single_line(
    start_board: chess.Board,
    first_move: chess.Move,
    player_color: chess.Color,
    stockfish: StockfishEngine | None,
    min_win_prob: float = 0.15,
    max_plies: int = 12,
    time_limit: float = 0.045,
) -> dict[str, Any]:
    """
    Simulate a line starting with `first_move`, where BOTH sides subsequently play
    full-strength Stockfish moves, stopping early when:
    - Game ends (checkmate / draw)
    - Player's win probability drops below `min_win_prob` (after at least 2 plies so refutation is visible)
    - `max_plies` reached
    """
    b = start_board.copy(stack=False)
    first_san = b.san(first_move)
    _, init_cp_w, init_mate = _eval_and_best(b, stockfish, time_limit=time_limit)
    init_p_wp = _player_wp(init_cp_w, player_color)

    frames: list[dict[str, Any]] = [
        {
            "ply": 0,
            "fen": b.fen(),
            "san": None,
            "uci": None,
            "from": None,
            "to": None,
            "by": None,
            "in_check": b.is_check(),
            "king_square": chess.square_name(b.king(b.turn)) if b.king(b.turn) is not None else None,
            "eval_cp_white": init_cp_w,
            "win_prob_white": round(cp_to_win_prob(init_cp_w), 4),
            "player_win_prob": round(init_p_wp, 4),
            "mate_in": init_mate,
            "eval_text": _format_eval_text(init_cp_w, init_mate, player_color),
        }
    ]

    stop_reason = f"推演满 {max_plies} 步（{max_plies // 2} 回合）"
    stopped_early = False
    next_move: chess.Move | None = first_move

    for ply in range(1, max_plies + 1):
        if next_move is None or next_move not in b.legal_moves:
            break
        mover = b.turn
        by = "player" if mover == player_color else "opponent"
        san = b.san(next_move)
        from_sq = chess.square_name(next_move.from_square)
        to_sq = chess.square_name(next_move.to_square)
        b.push(next_move)

        sf_next, cp_w, mate_in = _eval_and_best(b, stockfish, time_limit=time_limit)
        p_wp = _player_wp(cp_w, player_color)

        frames.append(
            {
                "ply": ply,
                "fen": b.fen(),
                "san": san,
                "uci": next_move.uci(),
                "from": from_sq,
                "to": to_sq,
                "by": by,
                "in_check": b.is_check(),
                "king_square": chess.square_name(b.king(b.turn)) if b.king(b.turn) is not None else None,
                "eval_cp_white": cp_w,
                "win_prob_white": round(cp_to_win_prob(cp_w), 4),
                "player_win_prob": round(p_wp, 4),
                "mate_in": mate_in,
                "eval_text": _format_eval_text(cp_w, mate_in, player_color),
            }
        )

        if b.is_checkmate():
            winner_is_player = mover == player_color
            stop_reason = "我方完成将杀！" if winner_is_player else "被对手将杀，推演结束"
            stopped_early = True
            break
        if b.is_game_over():
            stop_reason = "双方弈和，推演结束"
            stopped_early = True
            break

        # Stop early when player's win prob drops below threshold (after opponent shows at least 1 reply)
        if ply >= 2 and p_wp < min_win_prob:
            opp_m = None
            if mate_in is not None and mate_in != 0:
                m_p = mate_in if player_color == chess.WHITE else -mate_in
                if m_p < 0:
                    opp_m = abs(m_p)
            # If opponent is only 1-2 moves from checkmating us, play out to checkmate for clarity!
            if opp_m is not None and opp_m <= 2 and ply + opp_m * 2 <= max_plies + 2:
                next_move = sf_next
                continue
            stop_reason = (
                f"第 {ply} 步我方胜率跌至 {round(p_wp * 100)}%（低于 {round(min_win_prob * 100)}% 阈值），"
                f"局势已崩，提前结束推演"
            )
            stopped_early = True
            break

        next_move = sf_next

    last = frames[-1]
    return {
        "first_move_san": first_san,
        "first_move_uci": first_move.uci(),
        "total_plies": len(frames) - 1,
        "final_eval_cp_white": last["eval_cp_white"],
        "final_player_win_prob": last["player_win_prob"],
        "final_eval_text": last["eval_text"],
        "stop_reason": stop_reason,
        "stopped_early": stopped_early,
        "frames": frames,
    }


def compare_two_lines(
    fen: str,
    move_a_uci: str,
    move_b_uci: str | None,
    player_color_str: str,
    stockfish: StockfishEngine | None,
    min_win_prob: float = 0.15,
    max_plies: int = 12,
) -> dict[str, Any]:
    """
    Simulate two candidate moves (A = player's choice, B = engine hint or second choice)
    with full-strength Stockfish playing both sides, and compare their outcomes.
    """
    board = chess.Board(fen)
    player_color = chess.WHITE if player_color_str == "white" else chess.BLACK

    mv_a = chess.Move.from_uci(move_a_uci)
    if mv_a not in board.legal_moves:
        promo_q = chess.Move(mv_a.from_square, mv_a.to_square, promotion=chess.QUEEN)
        if promo_q in board.legal_moves:
            mv_a = promo_q
        else:
            raise ValueError(f"走法 A ({move_a_uci}) 在当前局面不合法")

    if move_b_uci:
        mv_b = chess.Move.from_uci(move_b_uci)
        if mv_b not in board.legal_moves:
            promo_q = chess.Move(mv_b.from_square, mv_b.to_square, promotion=chess.QUEEN)
            if promo_q in board.legal_moves:
                mv_b = promo_q
            else:
                raise ValueError(f"走法 B ({move_b_uci}) 在当前局面不合法")
    else:
        best_mv, _, _ = _eval_and_best(board, stockfish, time_limit=0.08)
        if best_mv is None:
            raise ValueError("当前局面没有合法走法")
        mv_b = best_mv

    clamped_min_wp = max(0.05, min(0.45, float(min_win_prob)))
    clamped_plies = max(4, min(18, int(max_plies)))

    line_a = _simulate_single_line(
        board,
        mv_a,
        player_color=player_color,
        stockfish=stockfish,
        min_win_prob=clamped_min_wp,
        max_plies=clamped_plies,
    )
    if mv_b == mv_a:
        line_b = line_a
    else:
        line_b = _simulate_single_line(
            board,
            mv_b,
            player_color=player_color,
            stockfish=stockfish,
            min_win_prob=clamped_min_wp,
            max_plies=clamped_plies,
        )

    wp_a = round(line_a["final_player_win_prob"] * 100)
    wp_b = round(line_b["final_player_win_prob"] * 100)
    wp_diff = wp_b - wp_a

    if mv_a == mv_b:
        summary = f"你想走的 {line_a['first_move_san']} 正是 Stockfish 最优解！双线一致，推演后胜率 {wp_a}%（{line_a['final_eval_text']}）。"
    elif wp_diff >= 20:
        opp_reply_a = line_a["frames"][2]["san"] if len(line_a["frames"]) >= 3 else ""
        reply_hint = f"（对手走 {opp_reply_a} 后局势急转直下）" if opp_reply_a else ""
        summary = (
            f"差距明显！走 {line_a['first_move_san']} 推演 {line_a['total_plies']} 步后胜率跌到 {wp_a}%"
            f"（{line_a['final_eval_text']}）{reply_hint}；而走推荐的 {line_b['first_move_san']} "
            f"胜率可达 {wp_b}%（{line_b['final_eval_text']}），足足高出 {wp_diff}%！"
        )
    elif wp_diff >= 6:
        summary = (
            f"走 {line_b['first_move_san']} 更稳健：推演后胜率 {wp_b}%（{line_b['final_eval_text']}），"
            f"比走 {line_a['first_move_san']}（{wp_a}%，{line_a['final_eval_text']}）高出 {wp_diff}%。"
        )
    elif wp_diff <= -6:
        summary = (
            f"你的想法 {line_a['first_move_san']}（胜率 {wp_a}%）在深度推演里甚至略优于 {line_b['first_move_san']}（{wp_b}%）！"
        )
    else:
        summary = (
            f"两条线路结果非常接近：{line_a['first_move_san']}（胜率 {wp_a}%）vs "
            f"{line_b['first_move_san']}（胜率 {wp_b}%），两者都是可行选择。"
        )

    return {
        "start_fen": fen,
        "player_color": player_color_str,
        "min_win_prob": clamped_min_wp,
        "max_plies": clamped_plies,
        "summary_zh": summary,
        "line_a": line_a,
        "line_b": line_b,
    }
