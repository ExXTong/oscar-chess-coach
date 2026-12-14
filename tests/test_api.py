from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import backend.server as server
import backend.storage as storage


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "PROFILES_DIR", tmp_path / "profiles")
    monkeypatch.setattr(storage, "ACTIVE_FILE", tmp_path / "active_profile.json")
    monkeypatch.setattr(storage, "LEGACY_PROFILE_PATH", tmp_path / "profile.json")
    monkeypatch.setattr(storage, "LEGACY_GAMES_PATH", tmp_path / "games.jsonl")

    monkeypatch.setattr(server.maia_engine, "available", False)
    monkeypatch.setattr(server.maia_engine, "session", None)
    monkeypatch.setattr(server.maia_engine, "backend", "disabled")
    monkeypatch.setattr(server.stockfish_engine, "available", False)
    server.GAMES.clear()
    try:
        yield TestClient(server.app)
    finally:
        server.GAMES.clear()


def test_status_and_static_assets(client):
    r = client.get("/api/status")
    assert r.status_code == 200
    data = r.json()
    assert data["engine"]["maia_available"] is False
    assert data["engine"]["stockfish_available"] is False
    assert client.get("/").status_code == 200
    for path in ("/static/style.css", "/static/pieces.js", "/static/js/core.js", "/static/js/main.js"):
        assert client.get(path).status_code == 200, path


def test_new_game_move_undo_hint_and_review(client):
    r = client.post(
        "/api/game/new",
        json={"player_color": "white", "engine_mode": "maia_allie", "dda_enabled": False},
    )
    assert r.status_code == 200
    state = r.json()
    gid = state["game_id"]
    assert "e2" in state["legal_moves"]

    r = client.post("/api/game/move", json={"game_id": gid, "uci": "e2e4"})
    assert r.status_code == 200
    moved = r.json()
    assert moved["move_log"]
    assert moved["ai_move"] is not None
    assert moved["ai_move"]["by"] == "ai"
    assert moved["turn"] == "white"

    r = client.post("/api/game/hint", json={"game_id": gid})
    assert r.status_code == 200
    assert "reason" in r.json()

    r = client.post("/api/game/undo", json={"game_id": gid})
    assert r.status_code == 200
    assert r.json()["move_log"] == []

    client.post("/api/game/move", json={"game_id": gid, "uci": "e2e4"})
    r = client.post("/api/review/analyze", json={"game_id": gid})
    assert r.status_code == 200
    review = r.json()
    assert review["total_plies"] == len(review["frames"]) - 1
    assert review["frames"][0]["ply"] == 0


def test_puzzle_flow(client):
    r = client.post("/api/game/new", json={"puzzle_id": "mate1_backrank", "engine_mode": "fallback"})
    assert r.status_code == 200
    gid = r.json()["game_id"]
    r = client.post("/api/game/move", json={"game_id": gid, "uci": "d1d8"})
    assert r.status_code == 200
    data = r.json()
    assert data["puzzle_solved"] is True
    assert data["finished"] is True


def test_resign_offer_accept_flow(client):
    r = client.post("/api/game/new", json={"player_color": "white", "engine_mode": "fallback"})
    gid = r.json()["game_id"]
    r = client.post("/api/game/resign-offer", json={"game_id": gid, "action": "accept"})
    assert r.status_code == 200
    data = r.json()
    assert data["finished"] is True
    assert data["game_over"]["result"] == "win"


def test_placement_endpoints(client):
    r = client.get("/api/placement/questions")
    assert r.status_code == 200
    questions = r.json()["questions"]
    assert len(questions) == 8
    assert questions[0]["id"] == "pt_1"

    r = client.post("/api/placement/submit", json={"question_id": "pt_1", "uci": "d1d8"})
    assert r.status_code == 200
    data = r.json()
    assert data["question_id"] == "pt_1"
    assert data["status"] in ("correct", "partial", "wrong")

    r = client.post(
        "/api/placement/finish",
        json={"results": [{"difficulty": 400, "score": 1.0}], "apply": False},
    )
    assert r.status_code == 200
    assert 250 <= r.json()["estimated_elo"] <= 2000


def test_sandbox_and_compare_endpoints(client):
    r = client.post(
        "/api/sandbox/step",
        json={"fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", "uci": "e2e4"},
    )
    assert r.status_code == 200
    assert r.json()["san"] == "e4"

    r = client.post(
        "/api/game/compare",
        json={
            "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            "move_a_uci": "e2e4",
            "move_b_uci": "d2d4",
            "player_color": "white",
            "max_plies": 4,
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["line_a"]["first_move_uci"] == "e2e4"
    assert data["line_b"]["first_move_uci"] == "d2d4"
