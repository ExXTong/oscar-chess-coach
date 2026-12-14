from __future__ import annotations

import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chess
import numpy as np

MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
PIECE_ORDER = "PNBRQKpnbrqk"
PROMO_ORDER = {
    chess.QUEEN: 0,
    chess.ROOK: 1,
    chess.BISHOP: 2,
    chess.KNIGHT: 3,
}


@dataclass
class MaiaPrediction:
    move: chess.Move
    probabilities: list[tuple[str, float]]  # top (uci, prob)
    wdl: tuple[float, float, float]  # (loss, draw, win) from side-to-move perspective
    win_prob: float  # win + 0.5 * draw from side-to-move perspective
    effective_elo: int
    latency_ms: float
    backend: str
    model_name: str


def _mirror_move(move: chess.Move) -> chess.Move:
    return chess.Move(
        chess.square_mirror(move.from_square),
        chess.square_mirror(move.to_square),
        promotion=move.promotion,
    )


def _move_to_index(move: chess.Move) -> int:
    if move.promotion is not None:
        from_file = chess.square_file(move.from_square)
        to_file = chess.square_file(move.to_square)
        return 4096 + from_file * 32 + to_file * 4 + PROMO_ORDER[move.promotion]
    return move.from_square * 64 + move.to_square


def encode_board(board: chess.Board) -> tuple[np.ndarray, chess.Board]:
    """
    Encode board into Maia-3 ONNX token tensor [1, 64, 12] float32.
    Board is mirrored when Black is to move so side-to-move is always White perspective.
    """
    canonical = board.mirror() if board.turn == chess.BLACK else board
    tokens = np.zeros((1, 64, 12), dtype=np.float32)
    for sq in range(64):
        piece = canonical.piece_at(sq)
        if piece is not None:
            tokens[0, sq, PIECE_ORDER.index(piece.symbol())] = 1.0
    return tokens, canonical


class Maia3OnnxEngine:
    def __init__(self, prefer_npu: bool = True) -> None:
        self.session: Any = None
        self.backend: str = "unavailable"
        self.model_name: str = "none"
        self.npu_note: str = ""
        self.available: bool = False
        self._load(prefer_npu=prefer_npu)

    def _find_model(self) -> Path | None:
        if not MODELS_DIR.exists():
            return None
        # Prefer our pure-4D NPU-ready Maia-3 ONNX (79M -> 23M -> 5M)
        for name in (
            "maia3-79m.npu4d.onnx",
            "maia3-23m.npu4d.onnx",
            "maia3-5m.npu4d.onnx",
            "maia3-5m.fp32.qnn.onnx",
            "maia3-79m.fp32.onnx",
            "maia3-79m.fp16.onnx",
            "maia3-23m.fp32.onnx",
            "maia3-23m.fp16.onnx",
            "maia3-5m.fp32.onnx",
            "maia3-5m.fp16.onnx",
            "maia3-3m-ablation.fp16.onnx",
        ):
            p = MODELS_DIR / name
            if p.exists():
                return p
        for p in MODELS_DIR.glob("*.onnx"):
            return p
        return None

    def _load(self, prefer_npu: bool = True) -> None:
        model_path = self._find_model()
        if model_path is None:
            self.npu_note = "未找到 ONNX 模型文件，当前使用内置自适应教学引擎"
            return

        try:
            import onnxruntime as ort
        except Exception as exc:
            self.npu_note = f"onnxruntime 未安装: {exc}"
            return

        self.model_name = model_path.stem

        # 1. Try Qualcomm Hexagon NPU via onnxruntime-qnn if available
        if prefer_npu:
            try:
                import onnxruntime_qnn as qnn

                try:
                    ort.register_execution_provider_library(
                        qnn.get_ep_name(), qnn.get_library_path()
                    )
                except Exception:
                    # Already registered in this process
                    pass

                npu_devs = [
                    d
                    for d in ort.get_ep_devices()
                    if d.ep_name == "QNNExecutionProvider"
                    and d.device.type == ort.OrtHardwareDeviceType.NPU
                ]
                if npu_devs:
                    so = ort.SessionOptions()
                    so.graph_optimization_level = (
                        ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
                    )
                    so.add_free_dimension_override_by_name("batch_size", 1)
                    so.log_severity_level = 3
                    so.add_provider_for_devices(
                        npu_devs,
                        {
                            "htp_performance_mode": "burst",
                            "enable_htp_fp16_precision": "1",
                        },
                    )
                    self.session = ort.InferenceSession(str(model_path), sess_options=so)
                    # Warmup once to confirm execution works cleanly
                    dummy = np.zeros((1, 64, 12), dtype=np.float32)
                    self.session.run(
                        None,
                        {
                            "tokens": dummy,
                            "elo_self": np.array([1200.0], dtype=np.float32),
                            "elo_oppo": np.array([1200.0], dtype=np.float32),
                        },
                    )
                    self.backend = "Qualcomm Hexagon NPU (QNN)"
                    self.npu_note = "已启用高通 Hexagon NPU 加速"
                    self.available = True
                    return
            except Exception as exc:
                self.npu_note = f"NPU 不可用或当前模型图不支持 HTP，已自动切换至 Oryon CPU ({type(exc).__name__})"

        # 2. Fast ARM64 CPU fallback (measured ~21ms on Snapdragon X Elite)
        try:
            so = ort.SessionOptions()
            so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
            so.intra_op_num_threads = 4
            so.log_severity_level = 3
            self.session = ort.InferenceSession(
                str(model_path),
                sess_options=so,
                providers=["CPUExecutionProvider"],
            )
            self.backend = "ONNX CPU (ARM64 Oryon)"
            if not self.npu_note:
                self.npu_note = "运行于 ARM64 CPU（单步约 20ms）"
            self.available = True
        except Exception as exc:
            self.npu_note = f"ONNX 加载失败: {exc}"
            self.available = False

    def predict(
        self,
        board: chess.Board,
        self_elo: int,
        oppo_elo: int,
        temperature: float = 0.75,
        deterministic: bool = False,
    ) -> MaiaPrediction | None:
        if not self.available or self.session is None:
            return None

        legal_moves = list(board.legal_moves)
        if not legal_moves:
            return None

        # Maia-3 was trained on 600..2600 Lichess Elo.
        # For true beginners (200..599), we condition the network at 600 and smoothly extrapolate
        # downward via higher sampling temperature & wider candidate pool so it plays naturally softly.
        target_elo = max(200, min(2600, int(self_elo)))
        clamped_self = max(600, target_elo)
        clamped_oppo = max(600, min(2600, int(oppo_elo)))

        tokens, canonical = encode_board(board)
        is_black = board.turn == chess.BLACK

        t0 = time.perf_counter()
        logits_move, logits_value = self.session.run(
            None,
            {
                "tokens": tokens,
                "elo_self": np.array([float(clamped_self)], dtype=np.float32),
                "elo_oppo": np.array([float(clamped_oppo)], dtype=np.float32),
            },
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0

        move_logits = logits_move[0]
        scored_moves: list[tuple[chess.Move, float]] = []
        for mv in legal_moves:
            cmv = _mirror_move(mv) if is_black else mv
            idx = _move_to_index(cmv)
            scored_moves.append((mv, float(move_logits[idx])))

        # Softmax over legal moves
        max_l = max(s for _, s in scored_moves)
        raw_probs = [math.exp((s - max_l)) for _, s in scored_moves]
        raw_sum = sum(raw_probs) or 1.0
        base_probs = [(mv, p / raw_sum) for (mv, _), p in zip(scored_moves, raw_probs)]
        base_probs.sort(key=lambda x: -x[1])

        if deterministic:
            chosen = base_probs[0][0]
        else:
            # Smoothly broaden temperature & top-k below 600 Elo for novice-friendly sparring
            sub600_ratio = max(0.0, (600.0 - target_elo) / 400.0)  # 0 at 600 -> 1.0 at 200
            temp = max(0.05, float(temperature) + sub600_ratio * 1.9)
            top_k = min(len(scored_moves), int(round(6 + sub600_ratio * 14)))
            top_n = scored_moves[:]
            top_n.sort(key=lambda x: -x[1])
            top_n = top_n[:top_k]
            t_max = top_n[0][1]
            weights = np.array(
                [math.exp((s - t_max) / temp) for _, s in top_n], dtype=np.float64
            )
            weights /= weights.sum()
            pick_idx = int(np.random.choice(len(top_n), p=weights))
            chosen = top_n[pick_idx][0]

        # WDL probabilities [loss, draw, win]
        v = logits_value[0]
        v_exp = np.exp(v - np.max(v))
        v_prob = v_exp / np.sum(v_exp)
        loss_p, draw_p, win_p = float(v_prob[0]), float(v_prob[1]), float(v_prob[2])
        win_score = win_p + 0.5 * draw_p

        top_summary = [(mv.uci(), round(p, 4)) for mv, p in base_probs[:5]]
        return MaiaPrediction(
            move=chosen,
            probabilities=top_summary,
            wdl=(round(loss_p, 3), round(draw_p, 3), round(win_p, 3)),
            win_prob=round(win_score, 4),
            effective_elo=target_elo,
            latency_ms=round(latency_ms, 2),
            backend=self.backend,
            model_name=self.model_name,
        )
