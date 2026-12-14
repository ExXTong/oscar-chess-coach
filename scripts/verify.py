from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import chess
from backend.allie_mcts import run_allie_mcts
from backend.coach import get_legal_move_hints
from backend.maia_engine import Maia3OnnxEngine
from backend.puzzles import PUZZLES


def verify_puzzles() -> None:
    for p in PUZZLES:
        b = chess.Board(p["fen"])
        assert b.is_valid(), f"Invalid FEN in {p['id']}"
        for sol in p["solution"]:
            mv = chess.Move.from_uci(sol)
            assert mv in b.legal_moves, f"Illegal solution {sol} in {p['id']}"
            b2 = b.copy()
            b2.push(mv)
            if p["category"] == "一步将杀" or p["id"] in ("endgame_ladder_mate", "endgame_kq_mate"):
                assert b2.is_checkmate(), f"Expected checkmate for {p['id']} move {sol}"
    print(f"[OK] All {len(PUZZLES)} puzzles strictly verified!")


def verify_danger_detector() -> None:
    # Queen walking onto f4 (attacked by black pawn on e5) must trigger danger alert
    b = chess.Board("4k3/8/8/4p3/8/8/3Q4/4K3 w - - 0 1")
    hints = get_legal_move_hints(b)
    q_map = {m["to"]: m for m in hints["d2"]}
    assert q_map["f4"]["risk"] == "danger", f"Expected danger on Qf4, got {q_map['f4']}"
    print("[OK] Danger-square detector:", q_map["f4"]["note"])


def verify_allie_mcts_npu() -> None:
    maia = Maia3OnnxEngine(prefer_npu=True)
    assert maia.available, "Maia ONNX must be available"
    # Complex Italian Game middlegame position
    b = chess.Board("r1bq1rk1/pppp1ppp/2n2n2/2b1p3/2B1P3/2NP1N2/PPP2PPP/R1BQ1RK1 b - - 0 6")
    print(f"[OK] Testing Allie Human-Value MCTS on {maia.backend} ({maia.model_name}):")
    prev_nodes = 0
    for elo in (800, 1500, 2200):
        res = run_allie_mcts(maia, b, ai_elo=elo, player_elo=elo)
        assert res is not None and res.move in b.legal_moves
        print(
            f"     Elo={elo}: move={b.san(res.move):<5} sims={res.simulations:<3} "
            f"entropy={res.entropy:.2f} human_wp={res.ai_human_win_prob:.2f} latency={res.latency_ms:.1f}ms"
        )
        assert res.simulations >= prev_nodes
        prev_nodes = res.simulations


def verify_http_e2e() -> None:
    port = 18765
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.server:app",
            "--app-dir",
            str(ROOT),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        status = None
        for _ in range(40):
            if proc.poll() is not None:
                out, err = proc.communicate()
                raise RuntimeError(f"Server exited early ({proc.returncode}):\n{err.decode(errors='ignore')}")
            try:
                with opener.open(f"{base}/api/status", timeout=2) as r:
                    status = json.loads(r.read().decode("utf-8"))
                    break
            except Exception:
                time.sleep(0.25)
        if status is None:
            proc.terminate()
            out, err = proc.communicate(timeout=3)
            raise RuntimeError(f"Server failed to start within 10s:\n{err.decode(errors='ignore')}")

        print("[OK] /api/status engine:", status["engine"])
        assert status["engine"]["maia_available"] is True
        assert status["engine"]["stockfish_available"] is True

        for path in (
            "/",
            "/static/style.css",
            "/static/pieces.js",
            "/static/js/core.js",
            "/static/js/board.js",
            "/static/js/panels.js",
            "/static/js/review.js",
            "/static/js/placement.js",
            "/static/js/main.js",
        ):
            with opener.open(f"{base}{path}", timeout=2) as r:
                body = r.read()
                assert r.status == 200 and len(body) > 100
        print("[OK] All static frontend assets served (HTTP 200)")

        def post(path: str, payload: dict) -> dict:
            req = urllib.request.Request(
                f"{base}{path}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with opener.open(req, timeout=10) as r:
                return json.loads(r.read().decode("utf-8"))

        # Normal game flow (Maia-3 + Allie Adaptive MCTS on Hexagon NPU + Stockfish 19 referee)
        g = post("/api/game/new", {"player_color": "white", "engine_mode": "maia_allie", "dda_enabled": True})
        gid = g["game_id"]
        assert "e2" in g["legal_moves"]

        m = post("/api/game/move", {"game_id": gid, "uci": "e2e4"})
        print("[OK] Player e2e4 -> Coach:", m["coach"]["label_zh"], "| judge:", m["coach"].get("judge"), "|", m["coach"]["message_zh"])
        am = m["ai_move"]
        print(
            f"[OK] Allie-MCTS reply: {am['san']} | eff_elo={am['effective_elo']} | nodes={am.get('mcts_nodes')} "
            f"| entropy={am.get('entropy')} | latency={am['latency_ms']}ms | backend={am['backend']}"
        )

        # Test human-like resign offer flow (continue -> accept)
        r_cont = post("/api/game/resign-offer", {"game_id": gid, "action": "continue"})
        assert r_cont["finished"] is False
        r_acc = post("/api/game/resign-offer", {"game_id": gid, "action": "accept"})
        assert r_acc["finished"] is True and r_acc["game_over"]["result"] == "win"
        print(f"[OK] Resign-offer flow verified (continue -> accept, elo_delta=+{r_acc['elo_delta']})")

        # Start fresh game for hint & undo tests
        g2 = post("/api/game/new", {"player_color": "white", "engine_mode": "maia_allie", "dda_enabled": True})
        gid = g2["game_id"]
        post("/api/game/move", {"game_id": gid, "uci": "e2e4"})

        # Stockfish limited-Elo mode test
        gsf = post("/api/game/new", {"player_color": "white", "engine_mode": "stockfish", "dda_enabled": False})
        msf = post("/api/game/move", {"game_id": gsf["game_id"], "uci": "d2d4"})
        print(
            f"[OK] Stockfish mode reply: {msf['ai_move']['san']} | eff_elo={msf['ai_move']['effective_elo']} "
            f"| latency={msf['ai_move']['latency_ms']}ms | backend={msf['ai_move']['backend']}"
        )

        h = post("/api/game/hint", {"game_id": gid})
        print("[OK] Hint:", h["san"], "|", h["reason"])

        u = post("/api/game/undo", {"game_id": gid})
        assert len(u["move_log"]) == 0
        print("[OK] Undo restored start position cleanly")

        # Black side game flow (AI plays first)
        gb = post("/api/game/new", {"player_color": "black", "engine_mode": "maia", "dda_enabled": True})
        assert gb["ai_move"] is not None
        print("[OK] Play-as-Black flow: AI opened with", gb["ai_move"]["san"])

        # Puzzle flow
        gp = post("/api/game/new", {"puzzle_id": "mate1_backrank"})
        mp = post("/api/game/move", {"game_id": gp["game_id"], "uci": "d1d8"})
        assert mp["puzzle_solved"] is True
        print("[OK] Puzzle mode solved flow verified")

        # Clean test profile so user starts fresh at Elo 800
        prof = ROOT / "data" / "profile.json"
        if prof.exists():
            prof.unlink()
        print("[OK] Reset profile.json to clean initial state")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    verify_puzzles()
    verify_danger_detector()
    verify_allie_mcts_npu()
    verify_http_e2e()
    print("\nALL CHECKS PASSED!")
