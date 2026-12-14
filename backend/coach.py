from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

import chess

from .fallback_engine import (
    PIECE_VALUES,
    cp_to_win_prob,
    evaluate_board_cp,
    evaluate_moves,
)
from .maia_engine import Maia3OnnxEngine
from .stockfish_engine import StockfishEngine

PIECE_NAMES_ZH = {
    chess.PAWN: "兵",
    chess.KNIGHT: "马",
    chess.BISHOP: "象",
    chess.ROOK: "车",
    chess.QUEEN: "后",
    chess.KING: "王",
}

CENTER_SQUARES = {chess.E4, chess.D4, chess.E5, chess.D5}
HINT_NODES = 250_000
_HINT_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}


def piece_name(piece_type: int | None) -> str:
    return PIECE_NAMES_ZH.get(piece_type or 0, "棋子")


def _square_risk_after_move(board_before: chess.Board, move: chess.Move) -> tuple[str, str]:
    """
    Beginner-friendly hanging-piece / blunder detector for a single candidate move.
    Returns (risk_level, short_reason_zh).
    risk_level: "mate" | "good" | "safe" | "caution" | "danger"
    """
    mover = board_before.turn
    opp = not mover
    moving_piece = board_before.piece_at(move.from_square)
    if moving_piece is None:
        return "safe", ""

    captured_piece = board_before.piece_at(move.to_square)
    moved_val = PIECE_VALUES[move.promotion or moving_piece.piece_type]
    cap_val = PIECE_VALUES[captured_piece.piece_type] if captured_piece else 0

    b = board_before.copy(stack=False)
    b.push(move)

    if b.is_checkmate():
        return "mate", "绝杀！这步直接将死对手！"

    # Check if opponent has immediate mate-in-1 after this move
    for opp_mv in b.legal_moves:
        b.push(opp_mv)
        is_m1 = b.is_checkmate()
        b.pop()
        if is_m1:
            return "danger", "极度危险！走这步后对手下一步就能将死你！"

    # Only count opponent pieces that can LEGALLY capture on to_square
    # (excludes enemy king on defended squares, pinned pieces, and non-evading pieces during check)
    attackers = {
        mv.from_square
        for mv in b.legal_moves
        if mv.to_square == move.to_square
    }
    defenders = b.attackers(mover, move.to_square)

    if attackers:
        # Lowest value opponent attacker
        min_att_val = min(
            PIECE_VALUES[b.piece_at(sq).piece_type]
            for sq in attackers
            if b.piece_at(sq) is not None
        )
        # Case 1: Moving piece lands on an attacked square with NO defenders
        if not defenders and moved_val > cap_val:
            return (
                "danger",
                f"小心送子！{piece_name(moving_piece.piece_type)}走到 {chess.square_name(move.to_square)} 没有保护，会被直接吃掉",
            )
        # Case 2: Attacked by a significantly cheaper opponent piece (e.g. Queen to pawn-attacked square)
        if min_att_val + 80 < moved_val and cap_val + 80 < moved_val:
            return (
                "danger",
                f"不划算！你的{piece_name(moving_piece.piece_type)}会被更便宜的棋子吃掉",
            )
        # Case 3: More attackers than defenders
        if len(attackers) > len(defenders) and moved_val > cap_val + 50:
            return (
                "caution",
                f"注意：{chess.square_name(move.to_square)} 处对方火力更强，容易吃亏",
            )

    # Check if leaving another valuable piece completely hanging (excluding pawns)
    for sq, p in b.piece_map().items():
        if p.color == mover and p.piece_type not in (chess.KING, chess.PAWN) and sq != move.to_square:
            if b.attackers(opp, sq) and not b.attackers(mover, sq):
                # Only warn if it wasn't already hanging before, or it's a major piece
                was_hanging = bool(board_before.attackers(opp, sq) and not board_before.attackers(mover, sq))
                if not was_hanging and PIECE_VALUES[p.piece_type] > cap_val + 100:
                    return (
                        "caution",
                        f"留意后方！位于 {chess.square_name(sq)} 的{piece_name(p.piece_type)}失去了保护",
                    )

    if cap_val >= 300 and (not attackers or cap_val >= moved_val):
        return "good", f"不错的吃子！可以赢下对方的{piece_name(captured_piece.piece_type)}"

    return "safe", ""


def get_legal_move_hints(board: chess.Board) -> dict[str, list[dict[str, Any]]]:
    """
    Grouped by from_square UCI (e.g. 'e2'), returns legal destinations with risk tags.
    """
    grouped: dict[str, list[dict[str, Any]]] = {}
    for mv in board.legal_moves:
        from_sq = chess.square_name(mv.from_square)
        to_sq = chess.square_name(mv.to_square)
        risk, note = _square_risk_after_move(board, mv)
        entry = {
            "uci": mv.uci(),
            "san": board.san(mv),
            "from": from_sq,
            "to": to_sq,
            "promotion": chess.piece_symbol(mv.promotion) if mv.promotion else None,
            "is_capture": board.is_capture(mv),
            "is_check": board.gives_check(mv),
            "risk": risk,
            "note": note,
        }
        grouped.setdefault(from_sq, []).append(entry)
    return grouped


def _detect_fork(board_after: chess.Board, moved_sq: int, mover: bool) -> list[str]:
    """Detect if the moved piece simultaneously attacks >=2 valuable enemy pieces."""
    opp = not mover
    attacks = board_after.attacks(moved_sq)
    targets: list[str] = []
    for sq in attacks:
        p = board_after.piece_at(sq)
        if p and p.color == opp and p.piece_type in (chess.KING, chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT):
            if p.piece_type == chess.KING or not board_after.attackers(opp, sq) or PIECE_VALUES[p.piece_type] >= 500:
                targets.append(f"{piece_name(p.piece_type)}({chess.square_name(sq)})")
    return targets


def classify_game_phase(board: chess.Board) -> str:
    """Classify board into opening / middlegame / endgame."""
    if board.fullmove_number <= 10:
        return "opening"
    non_pawn_material = 0
    for p in board.piece_map().values():
        if p.piece_type not in (chess.KING, chess.PAWN):
            non_pawn_material += PIECE_VALUES[p.piece_type]
    if non_pawn_material <= 2600:
        return "endgame"
    return "middlegame"


@dataclass
class MoveReview:
    grade: str  # brilliant | great | good | inaccuracy | mistake | blunder
    label_zh: str
    mood: str  # cheering | happy | thinking | worried | shocked
    message_zh: str
    best_move_uci: str
    best_move_san: str
    cp_loss: int
    move_accuracy: float  # 0..100
    eval_cp_white: int
    win_prob_white: float
    judge: str = "fallback"
    phase: str = "middlegame"
    tags: list[str] | None = None
    hung_piece_name: str | None = None
    refutation_uci: str | None = None
    refutation_san: str | None = None
    opp_mate_in: int | None = None


def review_player_move(
    board_before: chess.Board,
    move: chess.Move,
    maia: Maia3OnnxEngine | None = None,
    stockfish: StockfishEngine | None = None,
) -> MoveReview:
    """Evaluate a beginner's move and return an Oscar-style Chinese coaching comment."""
    mover = board_before.turn
    moving_piece = board_before.piece_at(move.from_square)
    captured_piece = board_before.piece_at(move.to_square)
    san = board_before.san(move)

    board_after = board_before.copy(stack=False)
    board_after.push(move)

    phase = classify_game_phase(board_before)

    # Special case first: Checkmate!
    if board_after.is_checkmate():
        return MoveReview(
            grade="brilliant",
            label_zh="绝杀！",
            mood="cheering",
            message_zh=f"太漂亮了！{san} 直接将死对手，恭喜赢下这局！",
            best_move_uci=move.uci(),
            best_move_san=san,
            cp_loss=0,
            move_accuracy=100.0,
            eval_cp_white=30000 if mover == chess.WHITE else -30000,
            win_prob_white=1.0 if mover == chess.WHITE else 0.0,
            judge="stockfish" if (stockfish and stockfish.available) else "fallback",
            phase=phase,
            tags=["checkmate"],
        )

    judge_name = "fallback"
    refutation_uci: str | None = None
    refutation_san: str | None = None
    opp_mate_in: int | None = None
    sf_before = stockfish.analyze(board_before, multipv=1, time_limit=0.07) if (stockfish and stockfish.available) else None
    if sf_before is not None:
        judge_name = f"{stockfish.version_name} (d{sf_before.depth})"
        best_move = sf_before.best_move
        best_cp = sf_before.score_cp_white if mover == chess.WHITE else -sf_before.score_cp_white
        if move == best_move:
            eval_white = sf_before.score_cp_white
            played_cp = best_cp
        else:
            sf_after = stockfish.analyze(board_after, multipv=1, time_limit=0.06)
            if sf_after is not None:
                eval_white = sf_after.score_cp_white
                played_cp = eval_white if mover == chess.WHITE else -eval_white
                refutation_uci = sf_after.best_move.uci()
                refutation_san = board_after.san(sf_after.best_move)
                if sf_after.mate_in is not None:
                    # Opponent mates mover if mate_in has opposite sign to mover
                    opp_m = -sf_after.mate_in if mover == chess.WHITE else sf_after.mate_in
                    if opp_m > 0:
                        opp_mate_in = opp_m
            else:
                eval_white, _ = stockfish.evaluate_position_cp(board_after, time_limit=0.06)
                played_cp = eval_white if mover == chess.WHITE else -eval_white
        cp_loss = max(0, best_cp - played_cp)
    else:
        scored = evaluate_moves(board_before, depth=2)
        best_move, best_cp = scored[0]
        score_map = dict(scored)
        played_cp = score_map.get(move, best_cp)
        cp_loss = max(0, best_cp - played_cp)
        eval_white = played_cp if mover == chess.WHITE else -played_cp

    best_san = board_before.san(best_move)

    # Smooth win probability for the eval bar
    win_prob_white = cp_to_win_prob(eval_white)
    if sf_before is None and maia and maia.available and not board_after.is_game_over():
        pred = maia.predict(board_after, self_elo=1800, oppo_elo=1800, deterministic=True)
        if pred is not None:
            maia_white_wp = pred.win_prob if board_after.turn == chess.WHITE else (1.0 - pred.win_prob)
            win_prob_white = 0.55 * win_prob_white + 0.45 * maia_white_wp

    # Convert cp_loss into intuitive 0..100 move accuracy
    move_acc = max(5.0, min(100.0, 100.0 * (2.71828 ** (-cp_loss / 220.0))))

    # Detect tactical & behavioral tags for long-term analytics
    tags: list[str] = []
    hung_piece_name: str | None = None
    fork_targets = _detect_fork(board_after, move.to_square, mover)
    is_castle = board_before.is_castling(move)
    is_center_dev = (
        moving_piece is not None
        and moving_piece.piece_type in (chess.PAWN, chess.KNIGHT, chess.BISHOP)
        and move.to_square in CENTER_SQUARES
        and board_before.fullmove_number <= 8
    )

    if is_castle:
        tags.append("castled")
    if is_center_dev and cp_loss <= 65:
        tags.append("center_control")
    if len(fork_targets) >= 2 and cp_loss <= 35:
        tags.append("tactic_fork")
    if captured_piece and cp_loss <= 35:
        tags.append("good_capture")

    risk_level, risk_note = _square_risk_after_move(board_before, move)
    if cp_loss >= 200 and risk_level == "danger":
        tags.append("hung_piece")
        if moving_piece is not None:
            hung_piece_name = piece_name(moving_piece.piece_type)
    if best_cp >= 25000 and cp_loss >= 260:
        tags.append("missed_mate")
    if opp_mate_in is not None and opp_mate_in > 0 and cp_loss >= 260:
        tags.append("allowed_mate")

    # Classify move quality
    if cp_loss <= 15 and (len(fork_targets) >= 2 or (captured_piece and PIECE_VALUES[captured_piece.piece_type] >= 500)):
        grade, label, mood = "brilliant", "妙手！", "cheering"
        if len(fork_targets) >= 2:
            msg = f"漂亮的一招“捉双”！{san} 同时瞄准了对手的 {' 和 '.join(fork_targets[:2])}！"
        else:
            msg = f"眼光犀利！{san} 精准拿下对手的大子，局面瞬间明朗！"
    elif cp_loss <= 25:
        grade, label, mood = "great", "好棋", "happy"
        if is_castle:
            msg = f"教科书般的王车易位（{san}）！把王藏进安全堡垒，同时出动了车。"
        elif is_center_dev:
            msg = f"稳健的开局（{san}）！积极抢占棋盘中心，子力非常舒展。"
        elif board_after.is_check():
            msg = f"漂亮的一步将军（{san}）！给对手制造了不小的压力。"
        elif captured_piece:
            msg = f"果断吃子（{san}）！收下对方的{piece_name(captured_piece.piece_type)}，扩大了优势。"
        else:
            msg = f"这步 {san} 下得很扎实，Stockfish 裁判也高度认可！"
    elif cp_loss <= 65:
        grade, label, mood = "good", "稳健", "happy"
        msg = f"{san} 是完全可行的稳健招法。如果想更积极，也可以留意 {best_san}。"
    elif cp_loss <= 135:
        grade, label, mood = "inaccuracy", "缓手", "thinking"
        msg = f"{san} 稍微慢了一点节奏。刚才其实有更主动的选择：{best_san}。"
    elif cp_loss <= 260:
        grade, label, mood = "mistake", "失误", "worried"
        msg = f"哎呀，{san} 让你丢掉了一些主动权。回头可以看看 {best_san}，能更好地保护子力或争抢先手。"
    else:
        grade, label, mood = "blunder", "漏着", "shocked"
        if opp_mate_in is not None and opp_mate_in > 0:
            ref_txt = f"（对手走 {refutation_san}）" if refutation_san else ""
            msg = f"极度危险！走 {san} 会让对手形成 {opp_mate_in} 步必杀{ref_txt}，就算你原本瞄着下一步将死对方也来不及！推荐改走 {best_san}。"
        elif best_cp >= 25000:
            msg = f"可惜！刚才其实有强制杀棋机会（{best_san}），走 {san} 错过了绝杀良机！"
        elif risk_level == "danger" and risk_note:
            msg = f"当心！{risk_note}。这里更稳妥的是走 {best_san}（可以随时点「悔棋」重来哦）。"
        elif refutation_san:
            msg = f"这一步 {san} 漏算了对手的反击 {refutation_san}，损失比较大。推荐改走 {best_san}，不妨点「悔棋」再试试！"
        else:
            msg = f"这一步 {san} 漏算了对手的反击，损失比较大。推荐改走 {best_san}，不妨点「悔棋」再试试！"

    return MoveReview(
        grade=grade,
        label_zh=label,
        mood=mood,
        message_zh=msg,
        best_move_uci=best_move.uci(),
        best_move_san=best_san,
        cp_loss=cp_loss,
        move_accuracy=round(move_acc, 1),
        eval_cp_white=eval_white,
        win_prob_white=round(win_prob_white, 4),
        judge=judge_name,
        phase=phase,
        tags=tags,
        hung_piece_name=hung_piece_name,
        refutation_uci=refutation_uci,
        refutation_san=refutation_san,
        opp_mate_in=opp_mate_in,
    )


def _describe_pv_line(board: chess.Board, pv: list[chess.Move]) -> tuple[str, list[dict[str, str]]]:
    """Turn a 2-4 ply Stockfish PV into a beginner-friendly Chinese continuation & step list."""
    if not pv:
        return "", []
    b = board.copy(stack=False)
    mover = board.turn
    parts: list[str] = []
    steps: list[dict[str, str]] = []
    for idx, mv in enumerate(pv[:4]):
        if mv not in b.legal_moves:
            break
        who = "你" if b.turn == mover else "对手"
        s = b.san(mv)
        parts.append(f"{who} {s}")
        steps.append(
            {
                "who": "player" if b.turn == mover else "opponent",
                "san": s,
                "from": chess.square_name(mv.from_square),
                "to": chess.square_name(mv.to_square),
            }
        )
        b.push(mv)
    return " → ".join(parts), steps


def _explain_move_reasons(
    board: chess.Board,
    move: chess.Move,
    mate_note: str,
    second_gap_cp: int | None,
) -> str:
    """Generate concrete, multi-factor Chinese chess reasoning for why a recommended move is strong."""
    mover = board.turn
    opp = not mover
    san = board.san(move)
    from_name = chess.square_name(move.from_square)
    to_name = chess.square_name(move.to_square)
    moving_piece = board.piece_at(move.from_square)
    captured = board.piece_at(move.to_square)

    b_after = board.copy(stack=False)
    b_after.push(move)

    if b_after.is_checkmate():
        return f"绝杀机会！走 {san}（{from_name} → {to_name}）可以直接将死对手！"
    if mate_note:
        return f"发现杀机{mate_note} 推荐走 {san}（{from_name} → {to_name}），连续施压直取对方王！"

    reasons: list[str] = []

    # 1. Escaping danger (saving the moving piece itself)
    if moving_piece is not None and moving_piece.piece_type not in (chess.KING, chess.PAWN):
        att_before = board.attackers(opp, move.from_square)
        def_before = board.attackers(mover, move.from_square)
        if att_before:
            min_att_b = min(
                PIECE_VALUES[board.piece_at(sq).piece_type]
                for sq in att_before
                if board.piece_at(sq) is not None
            )
            moved_val = PIECE_VALUES[moving_piece.piece_type]
            if not def_before or min_att_b + 80 < moved_val:
                reasons.append(f"把正受威胁的{piece_name(moving_piece.piece_type)}从 {from_name} 撤到安全位置")

    # 2. Saving / defending another hanging friendly piece
    saved_allies: list[str] = []
    for sq, p in board.piece_map().items():
        if p.color == mover and p.piece_type not in (chess.KING, chess.PAWN) and sq != move.from_square:
            was_hanging = bool(board.attackers(opp, sq) and not board.attackers(mover, sq))
            now_safe = bool(b_after.piece_at(sq) and (not b_after.attackers(opp, sq) or b_after.attackers(mover, sq)))
            if was_hanging and now_safe:
                saved_allies.append(f"{piece_name(p.piece_type)}({chess.square_name(sq)})")
    if saved_allies:
        reasons.append(f"顺手保护/化解了己方 {saved_allies[0]} 的危险")

    # 3. Castling
    if board.is_castling(move):
        reasons.append("完成王车易位，把王藏进安全堡垒并激活车")

    # 4. Capture
    if captured is not None:
        m_val = PIECE_VALUES[moving_piece.piece_type] if moving_piece else 100
        c_val = PIECE_VALUES[captured.piece_type]
        if not b_after.attackers(opp, move.to_square):
            reasons.append(f"白吃掉对方无保护的{piece_name(captured.piece_type)}({to_name})")
        elif c_val > m_val:
            reasons.append(f"用{piece_name(moving_piece.piece_type if moving_piece else None)}吃掉更贵的{piece_name(captured.piece_type)}({to_name})，净赚子力")
        else:
            reasons.append(f"吃掉 {to_name} 上的{piece_name(captured.piece_type)}，简化并改善局面")

    # 5. Check / Fork / Direct attack on enemy valuable pieces
    if b_after.is_check():
        reasons.append("将军对手，抢占先手逼迫对方防守")

    forks = _detect_fork(b_after, move.to_square, mover)
    if len(forks) >= 2:
        reasons.append(f"形成“捉双”，同时威胁对方的 {' 和 '.join(forks[:2])}")
    elif moving_piece is not None and moving_piece.piece_type != chess.KING:
        # Check if newly attacking an undefended or more valuable enemy piece
        m_val = PIECE_VALUES[move.promotion or moving_piece.piece_type]
        threatened: list[str] = []
        for sq in b_after.attacks(move.to_square):
            p = b_after.piece_at(sq)
            if p and p.color == opp and p.piece_type != chess.KING:
                p_val = PIECE_VALUES[p.piece_type]
                if (p_val >= 300 and not b_after.attackers(opp, sq)) or p_val > m_val + 80:
                    threatened.append(f"{piece_name(p.piece_type)}({chess.square_name(sq)})")
        if threatened:
            reasons.append(f"直接攻击并驱赶对方的 {threatened[0]}")

    # 6. Development / Center / Open file / Promotion push
    if not reasons and moving_piece is not None:
        from_rank = chess.square_rank(move.from_square)
        back_rank = 0 if mover == chess.WHITE else 7
        if moving_piece.piece_type in (chess.KNIGHT, chess.BISHOP) and from_rank == back_rank:
            reasons.append(f"把底线沉睡的{piece_name(moving_piece.piece_type)}出动参战")
        elif move.to_square in CENTER_SQUARES and board.fullmove_number <= 12:
            reasons.append("积极抢占棋盘中心要道，打开子力通道")
        elif moving_piece.piece_type == chess.ROOK:
            f_idx = chess.square_file(move.to_square)
            has_own_pawn = any(
                b_after.piece_at(chess.square(f_idx, r))
                and b_after.piece_at(chess.square(f_idx, r)).piece_type == chess.PAWN
                and b_after.piece_at(chess.square(f_idx, r)).color == mover
                for r in range(8)
            )
            if not has_own_pawn:
                reasons.append(f"把车调到开放的 {chess.FILE_NAMES[f_idx]} 线，掌控纵线火力")
        elif moving_piece.piece_type == chess.PAWN:
            to_rank = chess.square_rank(move.to_square)
            if (mover == chess.WHITE and to_rank >= 5) or (mover == chess.BLACK and to_rank <= 2):
                reasons.append("推进前线兵逼近底线，制造升变威胁")
            else:
                reasons.append("推进兵抢占空间，为后方子力打开线路")

    if not reasons:
        reasons.append("巩固己方阵型、限制对手反击，同时为下一步进攻做好准备")

    # 7. Highlight uniqueness if Stockfish says there's a huge gap to 2nd best
    uniq_note = ""
    if second_gap_cp is not None and second_gap_cp >= 150:
        if second_gap_cp >= 10000:
            uniq_note = "（注意：这是唯一的救命/制胜招，走别的会直接崩盘！）"
        else:
            uniq_note = f"（唯一好棋！走其他步至少会多亏 {second_gap_cp / 100.0:.1f} 个兵）"

    return f"推荐走 {san}（{from_name} → {to_name}）：{'；'.join(reasons[:2])}。{uniq_note}"


def _hint_cache_key(
    board: chess.Board,
    player_elo: int,
    maia: Maia3OnnxEngine | None,
    stockfish: StockfishEngine | None,
) -> tuple[Any, ...]:
    maia_key = None
    if maia is not None and getattr(maia, "available", False):
        maia_key = (
            getattr(maia, "model_name", None),
            getattr(maia, "backend", None),
            bool(getattr(maia, "_has_history_input", False)),
        )
    sf_key = None
    if stockfish is not None and getattr(stockfish, "available", False):
        sf_key = getattr(stockfish, "version_name", None)
    return (
        board.fen(),
        int(player_elo),
        tuple(m.uci() for m in board.move_stack[-8:]),
        maia_key,
        sf_key,
    )


def get_coach_hint(
    board: chess.Board,
    player_elo: int,
    maia: Maia3OnnxEngine | None = None,
    stockfish: StockfishEngine | None = None,
) -> dict[str, Any]:
    """Generate a beginner-friendly recommended move backed by Stockfish 19 + Maia-3 human intuition."""
    cache_key = _hint_cache_key(board, player_elo, maia, stockfish)
    cached = _HINT_CACHE.get(cache_key)
    if cached is not None:
        return copy.deepcopy(cached)

    sf_eval = None
    if stockfish and stockfish.available:
        analyze_hint = getattr(stockfish, "analyze_hint", None)
        if callable(analyze_hint):
            sf_eval = analyze_hint(board, multipv=3, nodes=HINT_NODES)
        else:
            sf_eval = stockfish.analyze(board, multipv=3, time_limit=0.10)
    mate_note = ""

    if sf_eval is not None and sf_eval.top_moves:
        scored = sf_eval.top_moves
        best_move, best_cp = scored[0]
        if sf_eval.mate_in is not None:
            mover_mate = sf_eval.mate_in if board.turn == chess.WHITE else -sf_eval.mate_in
            if mover_mate > 0:
                mate_note = f"（Stockfish 发现 {mover_mate} 步必杀！）"
    else:
        scored = evaluate_moves(board, depth=2)
        if not scored:
            return {"move": None, "reason": "当前已经没有合法走法了。"}
        best_move, best_cp = scored[0]

    # Blend with Maia-3 at (player_elo + 400) so the hint feels natural to humans when scores are close
    chosen_move = best_move
    if maia and maia.available and best_cp < 20000:
        coach_elo = min(2200, max(1200, player_elo + 400))
        pred = maia.predict(board, self_elo=coach_elo, oppo_elo=player_elo, deterministic=True)
        if pred is not None:
            score_map = dict(scored)
            maia_cp = score_map.get(pred.move, -99999)
            if best_cp - maia_cp <= 35:
                chosen_move = pred.move

    second_gap_cp: int | None = None
    if len(scored) >= 2 and chosen_move == scored[0][0]:
        second_gap_cp = max(0, scored[0][1] - scored[1][1])

    pv_moves: list[chess.Move] = []
    if sf_eval is not None and sf_eval.top_pvs and chosen_move in sf_eval.top_pvs:
        pv_moves = sf_eval.top_pvs[chosen_move]
    elif sf_eval is not None and sf_eval.pv and chosen_move == sf_eval.best_move:
        pv_moves = sf_eval.pv

    pv_text, pv_steps = _describe_pv_line(board, pv_moves)
    reason = _explain_move_reasons(board, chosen_move, mate_note, second_gap_cp)
    san = board.san(chosen_move)

    result = {
        "uci": chosen_move.uci(),
        "san": san,
        "from": chess.square_name(chosen_move.from_square),
        "to": chess.square_name(chosen_move.to_square),
        "reason": reason,
        "pv_text": pv_text,
        "pv_steps": pv_steps,
    }
    if len(_HINT_CACHE) >= 128:
        _HINT_CACHE.clear()
    _HINT_CACHE[cache_key] = copy.deepcopy(result)
    return result


def compute_adaptive_ai_elo(
    player_elo: int,
    ai_win_prob: float,
    streak: int,
    dda_enabled: bool = True,
) -> tuple[int, str]:
    """
    Oscar-style In-game Dynamic Difficulty Adjustment (DDA):
    Keeps matches right in the beginner's flow zone without unnatural throwing.
    Returns (effective_elo, dda_status_zh).
    """
    if not dda_enabled:
        return max(200, min(2600, player_elo)), "固定匹配你的 Elo"

    offset = 0
    note = "棋逢对手（心流区）"

    # Streak gentle calibration
    if streak >= 2:
        offset += min(120, streak * 40)
        note = "你状态火热，奥斯卡稍微认真了一点"
    elif streak <= -2:
        offset -= min(120, abs(streak) * 40)
        note = "稍微放缓节奏，帮你找回手感"

    # In-game flow balancing
    if ai_win_prob > 0.78:
        offset -= 180
        note = "局势偏难，奥斯卡留出反击空间"
    elif ai_win_prob > 0.65:
        offset -= 80
        note = "适度控盘，保持对局悬念"
    elif ai_win_prob < 0.25:
        offset += 140
        note = "你优势很大！奥斯卡全力抵抗中"
    elif ai_win_prob < 0.38:
        offset += 60
        note = "你占上风，奥斯卡加强防守"

    effective = max(200, min(2600, player_elo + offset))
    return effective, note
