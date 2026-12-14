from __future__ import annotations

from typing import Any

import chess

from .coach import get_legal_move_hints
from .fallback_engine import evaluate_moves
from .stockfish_engine import StockfishEngine

PLACEMENT_QUESTIONS: list[dict[str, Any]] = [
    {
        "id": "pt_1",
        "difficulty": 400,
        "title": "第 1 题 · 一步底线杀",
        "category": "将杀嗅觉",
        "fen": "6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1",
        "prompt": "白先。黑王被自己的三个兵堵在了底线，找出一步直接将死黑王的走法！",
        "explanation_zh": "走 Rd8# 直接完成经典底线将杀！",
    },
    {
        "id": "pt_2",
        "difficulty": 600,
        "title": "第 2 题 · 抓住白送大子",
        "category": "子力观察",
        "fen": "5k2/ppp2ppp/8/3q4/8/2N5/PPP2PPP/4R1K1 w - - 0 1",
        "prompt": "白先。仔细观察棋盘，黑方有一枚极其昂贵的棋子正处于无保护状态。",
        "explanation_zh": "走 Nxd5 直接白吃黑后，建立压倒性子力优势！",
    },
    {
        "id": "pt_3",
        "difficulty": 800,
        "title": "第 3 题 · 马捉双赢车",
        "category": "基础战术",
        "fen": "r3k3/pp3ppp/8/1N6/8/8/PPP2PPP/6K1 w - - 0 1",
        "prompt": "白先。目前你少一个车，但白马可以一步同时威胁黑王和黑车，扭转局势！",
        "explanation_zh": "走 Nc7+ 形成“捉双”，同时将军并瞄准 a8 的黑车，下步白吃黑车！",
    },
    {
        "id": "pt_4",
        "difficulty": 1000,
        "title": "第 4 题 · 底线牵制赢后",
        "category": "战术组合",
        "fen": "6k1/pp3ppp/8/2q5/8/2P5/PP3PPP/4R1K1 w - - 0 1",
        "prompt": "白先。你落后一个后，但黑方底线非常脆弱，找出反败为胜的致胜一击！",
        "explanation_zh": "走 Re8+ 底线将军！黑方被迫垫后 Qf8，白方 Rxf8+ 净赢黑后！",
    },
    {
        "id": "pt_5",
        "difficulty": 1200,
        "title": "第 5 题 · 闪击抽将赢后",
        "category": "闪击战术",
        "fen": "5rk1/ppp2ppp/8/3q4/8/3B4/PPP2PPP/3R2K1 w - - 0 1",
        "prompt": "白先。白车和黑后在 d 线上隔着白象对望，如何利用白象抽将直接赢下黑后？",
        "explanation_zh": "走 Bxh7+ 闪击将军！黑王被迫应将，d1 的白车立刻露出火力吃掉 d5 的黑后。",
    },
    {
        "id": "pt_6",
        "difficulty": 1400,
        "title": "第 6 题 · 经典闷杀前奏",
        "category": "杀棋计算",
        "fen": "r4rk1/ppp2Npp/8/8/8/1Q6/PPP2PPP/6K1 w - - 0 1",
        "prompt": "白先。这是国际象棋最著名的「菲利多尔闷杀」前奏，找出强制 3 步必杀的第一步！",
        "explanation_zh": "走 Nh6+ 双将！黑王只能退 Kh8，随后 Qg8+ 弃后逼黑车 Rxg8，最后 Nf7# 闷杀！",
    },
    {
        "id": "pt_7",
        "difficulty": 1600,
        "title": "第 7 题 · 冷静防杀保胜势",
        "category": "防守意识",
        "fen": "2r3k1/pp3ppp/8/3Q4/7P/6P1/Pq2PN2/R2K1B1R w - - 1 22",
        "prompt": "白先。你子力占优，但千万别贪攻（走 Qd7 会遭 Qxa1+ 被反杀！），找出稳妥防守并保持胜势的好棋。",
        "explanation_zh": "走 Ke1（最佳，若黑 Qxa1+ 可 Nd1 垫将）或 Nd3（先手攻击黑后，Qxa1+ 后 Kd2 仍保持胜势）都能化解黑方反击，稳稳拿下胜局。",
    },
    {
        "id": "pt_8",
        "difficulty": 1800,
        "title": "第 8 题 · 残局三兵突破",
        "category": "残局计算",
        "fen": "8/5ppp/8/5PPP/8/8/1k6/6K1 w - - 0 1",
        "prompt": "白先。经典的三兵对三兵残局突破！找出唯一能强行制造通路兵升变的妙手。",
        "explanation_zh": "走 g6! 是经典三兵突破：若 hxg6 则 f6!，若 fxg6 则 h6!，白兵势不可挡冲底升变！",
    },
]

PLACEMENT_MAP = {q["id"]: q for q in PLACEMENT_QUESTIONS}


def get_placement_questions() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for idx, q in enumerate(PLACEMENT_QUESTIONS):
        board = chess.Board(q["fen"])
        out.append(
            {
                "index": idx,
                "total": len(PLACEMENT_QUESTIONS),
                "id": q["id"],
                "difficulty": q["difficulty"],
                "title": q["title"],
                "category": q["category"],
                "fen": q["fen"],
                "turn": "white" if board.turn == chess.WHITE else "black",
                "prompt": q["prompt"],
                "legal_moves": get_legal_move_hints(board),
            }
        )
    return out


def evaluate_placement_move(
    question_id: str,
    uci: str | None,
    stockfish: StockfishEngine | None = None,
) -> dict[str, Any]:
    q = PLACEMENT_MAP.get(question_id)
    if not q:
        raise ValueError("题目不存在")

    board = chess.Board(q["fen"])
    mover = board.turn

    # Get reference best move from Stockfish (or fallback)
    if stockfish and stockfish.available:
        sf_ev = stockfish.analyze(board, multipv=1, time_limit=0.1)
        if sf_ev is not None:
            best_mv = sf_ev.best_move
            best_cp = sf_ev.score_cp_white if mover == chess.WHITE else -sf_ev.score_cp_white
        else:
            scored = evaluate_moves(board, depth=2)
            best_mv, best_cp = scored[0]
    else:
        scored = evaluate_moves(board, depth=2)
        best_mv, best_cp = scored[0]

    best_san = board.san(best_mv)
    best_from = chess.square_name(best_mv.from_square)
    best_to = chess.square_name(best_mv.to_square)

    if not uci:
        return {
            "question_id": question_id,
            "difficulty": q["difficulty"],
            "score": 0.0,
            "status": "skipped",
            "label_zh": "已跳过",
            "played_san": None,
            "best_move_san": best_san,
            "best_from": best_from,
            "best_to": best_to,
            "cp_loss": 500,
            "explanation_zh": q["explanation_zh"],
        }

    move = chess.Move.from_uci(uci)
    if move not in board.legal_moves:
        promo_q = chess.Move(move.from_square, move.to_square, promotion=chess.QUEEN)
        if promo_q in board.legal_moves:
            move = promo_q
        else:
            raise ValueError("非法走法")

    played_san = board.san(move)
    b_after = board.copy(stack=False)
    b_after.push(move)

    if b_after.is_checkmate() or move == best_mv:
        cp_loss = 0
    elif stockfish and stockfish.available:
        cp_after_w, _ = stockfish.evaluate_position_cp(b_after, time_limit=0.08)
        played_cp = cp_after_w if mover == chess.WHITE else -cp_after_w
        cp_loss = max(0, best_cp - played_cp)
    else:
        scored = evaluate_moves(board, depth=2)
        played_cp = dict(scored).get(move, best_cp - 400)
        cp_loss = max(0, best_cp - played_cp)

    if cp_loss <= 30:
        score = 1.0
        status = "correct"
        label = "完全正确！"
    elif cp_loss <= 85:
        score = 0.5
        status = "partial"
        label = "思路不错"
    else:
        score = 0.0
        status = "wrong"
        label = "偏离正解"

    return {
        "question_id": question_id,
        "difficulty": q["difficulty"],
        "score": score,
        "status": status,
        "label_zh": label,
        "played_san": played_san,
        "best_move_san": best_san,
        "best_from": best_from,
        "best_to": best_to,
        "cp_loss": cp_loss,
        "explanation_zh": q["explanation_zh"],
    }


def compute_placement_elo(results: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Compute estimated initial Elo from tiered placement question results.
    Uses weighted performance across difficulty tiers (400..1800) so getting
    harder questions right lifts Elo smoothly into [250, 2000].
    """
    if not results:
        return {"estimated_elo": 600, "tier_zh": "入门新手", "score_sum": 0.0, "total": len(PLACEMENT_QUESTIONS)}

    total_weight = 0.0
    weighted_score = 0.0
    raw_sum = 0.0
    for r in results:
        diff = float(r.get("difficulty", 800))
        sc = float(r.get("score", 0.0))
        # Harder questions carry slightly higher weight
        w = 0.7 + (diff - 400.0) / 1400.0
        total_weight += w
        weighted_score += w * sc
        raw_sum += sc

    ratio = weighted_score / max(1e-6, total_weight)
    # Map ratio [0.0 .. 1.0] -> Elo [250 .. 1900], rounded to nearest 50
    raw_elo = 250.0 + ratio * 1650.0
    estimated = int(round(raw_elo / 50.0) * 50)
    estimated = max(250, min(2000, estimated))

    if estimated < 500:
        tier = "萌新启蒙"
    elif estimated < 800:
        tier = "入门新手"
    elif estimated < 1150:
        tier = "业余初阶"
    elif estimated < 1500:
        tier = "俱乐部进阶"
    else:
        tier = "战术高手"

    return {
        "estimated_elo": estimated,
        "tier_zh": tier,
        "score_sum": round(raw_sum, 1),
        "total": len(results),
    }
