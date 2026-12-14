from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass

import chess

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 20000,
}

# Classic simplified PeSTO-style piece-square tables (from White's perspective, a1=0 .. h8=63)
# Defined top-to-bottom (rank 8 to rank 1) for readability, then flipped to chess.SQUARES order.
def _flip_table(rows: list[int]) -> list[int]:
    out = [0] * 64
    for r in range(8):
        for f in range(8):
            out[(7 - r) * 8 + f] = rows[r * 8 + f]
    return out


PST = {
    chess.PAWN: _flip_table([
         0,  0,  0,  0,  0,  0,  0,  0,
        50, 50, 50, 50, 50, 50, 50, 50,
        10, 10, 20, 30, 30, 20, 10, 10,
         5,  5, 10, 27, 27, 10,  5,  5,
         0,  0,  0, 24, 24,  0,  0,  0,
         5, -5,-10,  0,  0,-10, -5,  5,
         5, 10, 10,-20,-20, 10, 10,  5,
         0,  0,  0,  0,  0,  0,  0,  0,
    ]),
    chess.KNIGHT: _flip_table([
        -50,-40,-30,-30,-30,-30,-40,-50,
        -40,-20,  0,  0,  0,  0,-20,-40,
        -30,  0, 10, 15, 15, 10,  0,-30,
        -30,  5, 15, 20, 20, 15,  5,-30,
        -30,  0, 15, 20, 20, 15,  0,-30,
        -30,  5, 10, 15, 15, 10,  5,-30,
        -40,-20,  0,  5,  5,  0,-20,-40,
        -50,-40,-30,-30,-30,-30,-40,-50,
    ]),
    chess.BISHOP: _flip_table([
        -20,-10,-10,-10,-10,-10,-10,-20,
        -10,  0,  0,  0,  0,  0,  0,-10,
        -10,  0,  5, 10, 10,  5,  0,-10,
        -10,  5,  5, 10, 10,  5,  5,-10,
        -10,  0, 10, 10, 10, 10,  0,-10,
        -10, 10, 10, 10, 10, 10, 10,-10,
        -10,  5,  0,  0,  0,  0,  5,-10,
        -20,-10,-10,-10,-10,-10,-10,-20,
    ]),
    chess.ROOK: _flip_table([
          0,  0,  0,  0,  0,  0,  0,  0,
          5, 10, 10, 10, 10, 10, 10,  5,
         -5,  0,  0,  0,  0,  0,  0, -5,
         -5,  0,  0,  0,  0,  0,  0, -5,
         -5,  0,  0,  0,  0,  0,  0, -5,
         -5,  0,  0,  0,  0,  0,  0, -5,
         -5,  0,  0,  0,  0,  0,  0, -5,
          0,  0,  0,  5,  5,  0,  0,  0,
    ]),
    chess.QUEEN: _flip_table([
        -20,-10,-10, -5, -5,-10,-10,-20,
        -10,  0,  0,  0,  0,  0,  0,-10,
        -10,  0,  5,  5,  5,  5,  0,-10,
         -5,  0,  5,  5,  5,  5,  0, -5,
          0,  0,  5,  5,  5,  5,  0, -5,
        -10,  5,  5,  5,  5,  5,  0,-10,
        -10,  0,  5,  0,  0,  0,  0,-10,
        -20,-10,-10, -5, -5,-10,-10,-20,
    ]),
    chess.KING: _flip_table([
        -30,-40,-40,-50,-50,-40,-40,-30,
        -30,-40,-40,-50,-50,-40,-40,-30,
        -30,-40,-40,-50,-50,-40,-40,-30,
        -30,-40,-40,-50,-50,-40,-40,-30,
        -20,-30,-30,-40,-40,-30,-30,-20,
        -10,-20,-20,-20,-20,-20,-20,-10,
         20, 20,  0,  0,  0,  0, 20, 20,
         20, 30, 10,  0,  0, 10, 30, 20,
    ]),
}


def evaluate_board_cp(board: chess.Board) -> int:
    """Static evaluation in centipawns from White's perspective."""
    if board.is_checkmate():
        return -30000 if board.turn == chess.WHITE else 30000
    if board.is_stalemate() or board.is_insufficient_material():
        return 0

    score = 0
    for sq, piece in board.piece_map().items():
        val = PIECE_VALUES[piece.piece_type]
        if piece.color == chess.WHITE:
            score += val + PST[piece.piece_type][sq]
        else:
            score -= val + PST[piece.piece_type][chess.square_mirror(sq)]
    return score


def cp_to_win_prob(cp_from_white: int) -> float:
    """Convert White centipawn score to White winning probability [0.02..0.98]."""
    clamped = max(-2500, min(2500, cp_from_white))
    return 1.0 / (1.0 + math.exp(-clamped / 280.0))


def _move_order_key(board: chess.Board, move: chess.Move) -> int:
    score = 0
    if board.is_capture(move):
        captured = board.piece_at(move.to_square)
        attacker = board.piece_at(move.from_square)
        cap_val = PIECE_VALUES[captured.piece_type] if captured else 100
        att_val = PIECE_VALUES[attacker.piece_type] if attacker else 100
        score += 10 * cap_val - att_val
    if move.promotion:
        score += PIECE_VALUES.get(move.promotion, 800)
    if board.gives_check(move):
        score += 150
    return score


def _quiescence(board: chess.Board, alpha: int, beta: int, maximizing: bool, qdepth: int = 2) -> int:
    stand_pat = evaluate_board_cp(board)
    if qdepth <= 0 or board.is_game_over():
        return stand_pat
    if maximizing:
        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat
        captures = [m for m in board.legal_moves if board.is_capture(m) or m.promotion]
        captures.sort(key=lambda m: _move_order_key(board, m), reverse=True)
        for m in captures[:8]:
            board.push(m)
            val = _quiescence(board, alpha, beta, False, qdepth - 1)
            board.pop()
            if val >= beta:
                return beta
            if val > alpha:
                alpha = val
        return alpha
    else:
        if stand_pat <= alpha:
            return alpha
        if stand_pat < beta:
            beta = stand_pat
        captures = [m for m in board.legal_moves if board.is_capture(m) or m.promotion]
        captures.sort(key=lambda m: _move_order_key(board, m), reverse=True)
        for m in captures[:8]:
            board.push(m)
            val = _quiescence(board, alpha, beta, True, qdepth - 1)
            board.pop()
            if val <= alpha:
                return alpha
            if val < beta:
                beta = val
        return beta


def _alphabeta(board: chess.Board, depth: int, alpha: int, beta: int, maximizing: bool) -> int:
    if board.is_game_over():
        if board.is_checkmate():
            return (-29000 - depth * 10) if board.turn == chess.WHITE else (29000 + depth * 10)
        return 0
    if depth <= 0:
        return _quiescence(board, alpha, beta, maximizing, qdepth=2)

    moves = list(board.legal_moves)
    moves.sort(key=lambda m: _move_order_key(board, m), reverse=True)

    if maximizing:
        best = -40000
        for m in moves:
            board.push(m)
            val = _alphabeta(board, depth - 1, alpha, beta, False)
            board.pop()
            if val > best:
                best = val
            if val > alpha:
                alpha = val
            if beta <= alpha:
                break
        return best
    else:
        best = 40000
        for m in moves:
            board.push(m)
            val = _alphabeta(board, depth - 1, alpha, beta, True)
            board.pop()
            if val < best:
                best = val
            if val < beta:
                beta = val
            if beta <= alpha:
                break
        return best


def evaluate_moves(board: chess.Board, depth: int = 2) -> list[tuple[chess.Move, int]]:
    """
    Evaluate all legal moves and return list of (move, cp_from_mover_perspective) sorted descending.
    """
    maximizing = board.turn == chess.WHITE
    moves = list(board.legal_moves)
    moves.sort(key=lambda m: _move_order_key(board, m), reverse=True)

    results: list[tuple[chess.Move, int]] = []
    for m in moves:
        board.push(m)
        cp_white = _alphabeta(board, depth - 1, -40000, 40000, not maximizing)
        board.pop()
        cp_mover = cp_white if maximizing else -cp_white
        results.append((m, cp_mover))

    results.sort(key=lambda x: -x[1])
    return results


@dataclass
class FallbackMoveResult:
    move: chess.Move
    eval_cp_white: int
    effective_elo: int
    latency_ms: float


def choose_adaptive_fallback_move(board: chess.Board, target_elo: int) -> FallbackMoveResult:
    """
    Offline adaptive teaching engine when ONNX is unavailable or selected manually.
    Scales search depth and centipawn noise smoothly with target_elo (400..2200).
    """
    t0 = time.perf_counter()
    depth = 1 if target_elo < 900 else 2
    scored = evaluate_moves(board, depth=depth)
    if not scored:
        raise ValueError("No legal moves")

    # Map target_elo to noise sigma (higher Elo = tighter accuracy)
    clamped = max(200, min(2400, target_elo))
    sigma = max(12.0, (2000.0 - clamped) * 0.25)

    noisy = [(mv, score + random.gauss(0, sigma)) for mv, score in scored]
    noisy.sort(key=lambda x: -x[1])
    chosen_move = noisy[0][0]

    # Recover true eval for the chosen move
    true_mover_cp = dict(scored)[chosen_move]
    eval_white = true_mover_cp if board.turn == chess.WHITE else -true_mover_cp
    latency_ms = (time.perf_counter() - t0) * 1000.0

    return FallbackMoveResult(
        move=chosen_move,
        eval_cp_white=eval_white,
        effective_elo=clamped,
        latency_ms=round(latency_ms, 2),
    )
