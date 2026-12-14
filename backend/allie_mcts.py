from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any

import chess
import numpy as np

from .maia_engine import Maia3OnnxEngine, _mirror_move, _move_to_index, encode_board


@dataclass
class MCTSNode:
    prior: float = 1.0
    visits: int = 0
    value_sum: float = 0.0  # sum of values in [-1, 1] from THIS node's side-to-move perspective
    children: dict[chess.Move, MCTSNode] = field(default_factory=dict)
    expanded: bool = False

    @property
    def q_value(self) -> float:
        return (self.value_sum / self.visits) if self.visits > 0 else 0.0


@dataclass
class AllieSearchResult:
    move: chess.Move
    simulations: int
    entropy: float  # normalized policy entropy in [0, 1]
    ai_human_win_prob: float  # [0, 1] from AI's perspective using Maia human value head
    effective_elo: int
    latency_ms: float
    backend: str
    model_name: str
    top_probs: list[tuple[str, float]]  # (uci, visit_share or prob)


def _evaluate_maia_raw(
    maia: Maia3OnnxEngine,
    board: chess.Board,
    self_elo: int,
    oppo_elo: int,
) -> tuple[dict[chess.Move, float], float, float]:
    """
    Single forward pass on Maia-3 ONNX (Hexagon NPU / CPU).
    Returns:
      - policy_probs: {legal_move: probability}
      - value_signed: P(win) - P(loss) in [-1, +1] from side-to-move perspective
      - win_prob: P(win) + 0.5 * P(draw) in [0, 1] from side-to-move perspective
    """
    legal_moves = list(board.legal_moves)
    if not legal_moves:
        return {}, 0.0, 0.5

    clamped_self = max(600, min(2600, int(self_elo)))
    clamped_oppo = max(600, min(2600, int(oppo_elo)))
    tokens, _ = encode_board(board)
    is_black = board.turn == chess.BLACK

    logits_move, logits_value = maia.session.run(
        None,
        {
            "tokens": tokens,
            "elo_self": np.array([float(clamped_self)], dtype=np.float32),
            "elo_oppo": np.array([float(clamped_oppo)], dtype=np.float32),
        },
    )

    mv_logits = logits_move[0]
    raw_scores = []
    for mv in legal_moves:
        cmv = _mirror_move(mv) if is_black else mv
        raw_scores.append(float(mv_logits[_move_to_index(cmv)]))

    max_l = max(raw_scores)
    exps = [math.exp(s - max_l) for s in raw_scores]
    total = sum(exps) or 1.0
    policy = {mv: e / total for mv, e in zip(legal_moves, exps)}

    v = logits_value[0]
    v_exp = np.exp(v - np.max(v))
    v_prob = v_exp / np.sum(v_exp)
    loss_p, draw_p, win_p = float(v_prob[0]), float(v_prob[1]), float(v_prob[2])
    value_signed = win_p - loss_p
    win_prob = win_p + 0.5 * draw_p
    return policy, value_signed, win_prob


def _normalized_entropy(policy: dict[chess.Move, float]) -> float:
    n = len(policy)
    if n <= 1:
        return 0.0
    h = -sum(p * math.log(max(p, 1e-12)) for p in policy.values())
    max_h = math.log(n)
    return max(0.0, min(1.0, h / max_h)) if max_h > 0 else 0.0


def compute_adaptive_budget(
    effective_elo: int,
    policy: dict[chess.Move, float],
    is_npu: bool,
) -> tuple[int, float]:
    """
    Allie-inspired adaptive search budget:
    - Scales simulation count with both skill tier (Elo) and position uncertainty (policy entropy).
    - Keeps obvious/forced replies super fast (1-6 sims) while thinking deeper on complex branching positions.
    """
    entropy = _normalized_entropy(policy)
    if len(policy) <= 1:
        return 1, 0.0

    top_prob = max(policy.values())
    # Obvious recapture or book reply -> minimal search like a human playing quickly
    if top_prob >= 0.78:
        return 1 if effective_elo < 1200 else 4, round(entropy, 3)

    if effective_elo < 600:
        return 1, round(entropy, 3)

    if effective_elo < 850:
        base = 4
    elif effective_elo < 1100:
        base = 12
    elif effective_elo < 1400:
        base = 24
    elif effective_elo < 1750:
        base = 44
    elif effective_elo < 2100:
        base = 68
    else:
        base = 96

    # On CPU fallback (~7ms/call), cap gently so responses stay snappy (<250ms)
    if not is_npu:
        base = min(base, 24)

    complexity_scale = 0.45 + 0.95 * entropy
    budget = int(round(base * complexity_scale))
    budget = max(1, min(110 if is_npu else 28, budget))
    return budget, round(entropy, 3)


def _select_child(node: MCTSNode, c_puct: float) -> tuple[chess.Move, MCTSNode]:
    sqrt_n = math.sqrt(max(1, node.visits))
    best_score = -1e9
    best_move = None
    best_child = None

    for mv, child in node.children.items():
        # Child's Q is from opponent's perspective -> negate for current player
        q = -child.q_value if child.visits > 0 else 0.0
        u = c_puct * child.prior * sqrt_n / (1 + child.visits)
        score = q + u
        if score > best_score:
            best_score = score
            best_move = mv
            best_child = child

    assert best_move is not None and best_child is not None
    return best_move, best_child


def run_allie_mcts(
    maia: Maia3OnnxEngine,
    board: chess.Board,
    ai_elo: int,
    player_elo: int,
    c_puct: float = 1.35,
) -> AllieSearchResult | None:
    """
    Allie-style 'A Bit of Search':
    Uses Maia-3's human policy prior + Maia-3's human WDL value head (NOT Stockfish)
    to run a lightweight adaptive MCTS tailored to the target Elo.
    """
    if not maia.available or maia.session is None or board.is_game_over():
        return None

    t0 = time.perf_counter()
    ai_color = board.turn
    target_ai_elo = max(200, min(2600, int(ai_elo)))
    clamped_ai_elo = max(600, target_ai_elo)
    clamped_player_elo = max(600, min(2600, int(player_elo)))

    # Root evaluation
    root = MCTSNode()
    root_policy, root_val, root_wp = _evaluate_maia_raw(
        maia, board, self_elo=clamped_ai_elo, oppo_elo=clamped_player_elo
    )
    for mv, prob in root_policy.items():
        root.children[mv] = MCTSNode(prior=prob)
    root.expanded = True
    root.visits = 1
    root.value_sum = root_val

    is_npu = "NPU" in maia.backend
    budget, entropy = compute_adaptive_budget(target_ai_elo, root_policy, is_npu=is_npu)

    # Run adaptive MCTS simulations (budget - 1 additional evaluations)
    sims_done = 1
    for _ in range(max(0, budget - 1)):
        sim_board = board.copy(stack=False)
        node = root
        path = [node]

        # 1. Selection
        while node.expanded and node.children and not sim_board.is_game_over():
            mv, node = _select_child(node, c_puct=c_puct)
            sim_board.push(mv)
            path.append(node)

        # 2. Evaluation & Expansion using Maia's HUMAN value head
        if sim_board.is_game_over():
            if sim_board.is_checkmate():
                # Side to move is checkmated -> -1.0 for side to move
                leaf_val = -1.0
            else:
                leaf_val = 0.0
        else:
            if sim_board.turn == ai_color:
                s_elo, o_elo = clamped_ai_elo, clamped_player_elo
            else:
                s_elo, o_elo = clamped_player_elo, clamped_ai_elo
            pol, leaf_val, _ = _evaluate_maia_raw(maia, sim_board, self_elo=s_elo, oppo_elo=o_elo)
            for mv, prob in pol.items():
                node.children[mv] = MCTSNode(prior=prob)
            node.expanded = True
            sims_done += 1

        # 3. Backpropagation (alternating sign at each ply)
        val = leaf_val
        for n in reversed(path):
            n.visits += 1
            n.value_sum += val
            val = -val

    latency_ms = (time.perf_counter() - t0) * 1000.0

    # Pick move from root visit distribution (or raw policy if budget == 1)
    if budget <= 1:
        sorted_pol = sorted(root_policy.items(), key=lambda x: -x[1])
        sub600_ratio = max(0.0, (600.0 - target_ai_elo) / 400.0)
        top_k_n = min(len(sorted_pol), int(round(5 + sub600_ratio * 15)))
        top_k = sorted_pol[:top_k_n]
        base_temp = 0.85 if target_ai_elo < 1100 else 0.55
        temp = base_temp + sub600_ratio * 1.9
        weights = np.array([max(p, 1e-6) ** (1.0 / temp) for _, p in top_k], dtype=np.float64)
        weights /= weights.sum()
        chosen = top_k[int(np.random.choice(len(top_k), p=weights))][0]
        top_summary = [(mv.uci(), round(p, 4)) for mv, p in sorted_pol[:3]]
        ai_wp = root_wp
    else:
        child_items = list(root.children.items())
        # Rank by visits, breaking ties by prior
        child_items.sort(key=lambda kv: (kv[1].visits, kv[1].prior), reverse=True)
        total_v = sum(c.visits for _, c in child_items) or 1

        if clamped_ai_elo < 1300:
            # Gentle temperature sampling over visited moves to preserve beginner variety
            top_c = [kv for kv in child_items[:4] if kv[1].visits > 0]
            if not top_c:
                top_c = child_items[:3]
            temp = 0.75 if clamped_ai_elo < 1000 else 0.45
            w = np.array([max(1, c.visits) ** (1.0 / temp) for _, c in top_c], dtype=np.float64)
            w /= w.sum()
            chosen = top_c[int(np.random.choice(len(top_c), p=w))][0]
        else:
            chosen = child_items[0][0]

        top_summary = [
            (mv.uci(), round(c.visits / total_v, 4))
            for mv, c in child_items[:3]
            if c.visits > 0
        ]
        # Convert MCTS root Q [-1, 1] back to [0, 1] human win prob
        ai_wp = max(0.0, min(1.0, 0.5 * (root.q_value + 1.0)))

    return AllieSearchResult(
        move=chosen,
        simulations=sims_done,
        entropy=entropy,
        ai_human_win_prob=round(ai_wp, 4),
        effective_elo=target_ai_elo,
        latency_ms=round(latency_ms, 2),
        backend=maia.backend,
        model_name=maia.model_name,
        top_probs=top_summary,
    )
