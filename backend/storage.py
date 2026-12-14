from __future__ import annotations

import json
import shutil
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PROFILES_DIR = DATA_DIR / "profiles"
ACTIVE_FILE = DATA_DIR / "active_profile.json"
LEGACY_PROFILE_PATH = DATA_DIR / "profile.json"
LEGACY_GAMES_PATH = DATA_DIR / "games.jsonl"

DEFAULT_PROFILE_ID = "default"
ALLOWED_AVATARS = ["🙂", "🦊", "🐼", "🦉", "🚀", "👑", "🧠", "🐱"]


@dataclass
class RatingPoint:
    timestamp: int
    elo: int
    delta: int
    opponent_elo: int
    result: str  # "win" | "draw" | "loss" | "init" | "adjust"
    accuracy: float  # 0..100
    engine_mode: str


@dataclass
class PlayerProfile:
    id: str = DEFAULT_PROFILE_ID
    name: str = "初学者"
    avatar: str = "🙂"
    elo: int = 800
    peak_elo: int = 800
    games_played: int = 0
    wins: int = 0
    draws: int = 0
    losses: int = 0
    streak: int = 0
    solved_puzzles: list[str] = field(default_factory=list)
    history: list[dict[str, Any]] = field(default_factory=list)


def _profile_dir(profile_id: str) -> Path:
    safe_id = "".join(ch for ch in profile_id if ch.isalnum() or ch in ("_", "-")) or DEFAULT_PROFILE_ID
    return PROFILES_DIR / safe_id


def profile_json_path(profile_id: str) -> Path:
    return _profile_dir(profile_id) / "profile.json"


def profile_games_path(profile_id: str) -> Path:
    return _profile_dir(profile_id) / "games.jsonl"


def _ensure_migrated() -> None:
    """Seamlessly migrate legacy data/profile.json & data/games.jsonl into data/profiles/default/."""
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    default_dir = _profile_dir(DEFAULT_PROFILE_ID)
    default_pjson = profile_json_path(DEFAULT_PROFILE_ID)
    default_glog = profile_games_path(DEFAULT_PROFILE_ID)

    if not default_pjson.exists():
        default_dir.mkdir(parents=True, exist_ok=True)
        if LEGACY_PROFILE_PATH.exists():
            shutil.copy2(LEGACY_PROFILE_PATH, default_pjson)
        else:
            init_profile = PlayerProfile(
                id=DEFAULT_PROFILE_ID,
                name="主档案",
                avatar="🙂",
                elo=800,
                peak_elo=800,
                history=[
                    {
                        "timestamp": int(time.time()),
                        "elo": 800,
                        "delta": 0,
                        "opponent_elo": 800,
                        "result": "init",
                        "accuracy": 0.0,
                        "engine_mode": "init",
                    }
                ],
            )
            save_profile(init_profile)

    if not default_glog.exists() and LEGACY_GAMES_PATH.exists():
        default_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(LEGACY_GAMES_PATH, default_glog)

    if not ACTIVE_FILE.exists():
        set_active_profile_id(DEFAULT_PROFILE_ID)


def get_active_profile_id() -> str:
    _ensure_migrated()
    try:
        raw = json.loads(ACTIVE_FILE.read_text(encoding="utf-8"))
        pid = str(raw.get("active_id", DEFAULT_PROFILE_ID))
        if profile_json_path(pid).exists():
            return pid
    except Exception:
        pass
    # Fall back to first available profile
    all_p = list_profiles()
    if all_p:
        pid = all_p[0]["id"]
        set_active_profile_id(pid)
        return pid
    return DEFAULT_PROFILE_ID


def set_active_profile_id(profile_id: str) -> str:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not profile_json_path(profile_id).exists():
        raise ValueError("目标档案不存在")
    ACTIVE_FILE.write_text(
        json.dumps({"active_id": profile_id}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return profile_id


def load_profile(profile_id: str | None = None) -> PlayerProfile:
    _ensure_migrated()
    pid = profile_id or get_active_profile_id()
    pjson = profile_json_path(pid)
    if not pjson.exists():
        pid = DEFAULT_PROFILE_ID
        pjson = profile_json_path(pid)
    try:
        raw = json.loads(pjson.read_text(encoding="utf-8"))
        elo = int(raw.get("elo", 800))
        return PlayerProfile(
            id=str(raw.get("id", pid)),
            name=str(raw.get("name", "主档案" if pid == DEFAULT_PROFILE_ID else pid)),
            avatar=str(raw.get("avatar", "🙂")),
            elo=elo,
            peak_elo=int(raw.get("peak_elo", elo)),
            games_played=int(raw.get("games_played", 0)),
            wins=int(raw.get("wins", 0)),
            draws=int(raw.get("draws", 0)),
            losses=int(raw.get("losses", 0)),
            streak=int(raw.get("streak", 0)),
            solved_puzzles=list(raw.get("solved_puzzles", [])),
            history=list(raw.get("history", [])),
        )
    except Exception:
        prof = PlayerProfile(id=pid)
        save_profile(prof)
        return prof


def save_profile(profile: PlayerProfile) -> None:
    pdir = _profile_dir(profile.id)
    pdir.mkdir(parents=True, exist_ok=True)
    profile_json_path(profile.id).write_text(
        json.dumps(asdict(profile), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def list_profiles() -> list[dict[str, Any]]:
    _ensure_migrated()
    items: list[dict[str, Any]] = []
    if not PROFILES_DIR.exists():
        return items
    for sub in sorted(PROFILES_DIR.iterdir(), key=lambda p: (0 if p.name == DEFAULT_PROFILE_ID else 1, p.name)):
        if sub.is_dir() and (sub / "profile.json").exists():
            prof = load_profile(sub.name)
            items.append(
                {
                    "id": prof.id,
                    "name": prof.name,
                    "avatar": prof.avatar,
                    "elo": prof.elo,
                    "peak_elo": prof.peak_elo,
                    "games_played": prof.games_played,
                    "wins": prof.wins,
                    "draws": prof.draws,
                    "losses": prof.losses,
                    "streak": prof.streak,
                }
            )
    return items


def create_profile(name: str, starting_elo: int = 600, avatar: str = "🦊") -> PlayerProfile:
    _ensure_migrated()
    clean_name = name.strip()[:20] or "新棋手"
    clamped_elo = max(200, min(2200, int(starting_elo)))
    clean_avatar = avatar if avatar in ALLOWED_AVATARS else "🦊"
    pid = f"p_{uuid.uuid4().hex[:8]}"
    prof = PlayerProfile(
        id=pid,
        name=clean_name,
        avatar=clean_avatar,
        elo=clamped_elo,
        peak_elo=clamped_elo,
        history=[
            {
                "timestamp": int(time.time()),
                "elo": clamped_elo,
                "delta": 0,
                "opponent_elo": clamped_elo,
                "result": "init",
                "accuracy": 0.0,
                "engine_mode": "init",
            }
        ],
    )
    save_profile(prof)
    set_active_profile_id(pid)
    return prof


def update_profile_meta(profile_id: str, name: str | None = None, avatar: str | None = None) -> PlayerProfile:
    _ensure_migrated()
    if not profile_json_path(profile_id).exists():
        raise ValueError("档案不存在")
    prof = load_profile(profile_id)
    if name is not None and name.strip():
        prof.name = name.strip()[:20]
    if avatar is not None and avatar in ALLOWED_AVATARS:
        prof.avatar = avatar
    save_profile(prof)
    return prof


def delete_profile(profile_id: str) -> str:
    """Delete a profile (keeps at least 1 profile). Returns the new active_id."""
    _ensure_migrated()
    all_p = list_profiles()
    if len(all_p) <= 1:
        raise ValueError("至少需要保留 1 个棋手档案")
    pdir = _profile_dir(profile_id)
    if not pdir.exists():
        raise ValueError("档案不存在")
    active = get_active_profile_id()
    shutil.rmtree(pdir)
    if active == profile_id:
        remaining = list_profiles()
        new_active = remaining[0]["id"]
        set_active_profile_id(new_active)
        return new_active
    return active


def update_player_elo(
    result: str,
    opponent_elo: int,
    accuracy: float,
    engine_mode: str,
    profile_id: str | None = None,
) -> tuple[PlayerProfile, int]:
    profile = load_profile(profile_id)
    score_map = {"win": 1.0, "draw": 0.5, "loss": 0.0}
    score = score_map.get(result, 0.5)

    if profile.games_played < 10:
        k = 44.0
    elif profile.games_played < 30:
        k = 32.0
    else:
        k = 24.0

    diff = max(-400.0, min(400.0, opponent_elo - profile.elo))
    expected = 1.0 / (1.0 + 10.0 ** (diff / 400.0))

    raw_delta = k * (score - expected)
    acc_clamped = max(0.0, min(100.0, accuracy))
    quality_bonus = (acc_clamped - 60.0) * 0.15
    delta = int(round(raw_delta + quality_bonus))

    if result == "win" and delta < 4:
        delta = 4
    elif result == "loss" and delta > -4:
        delta = -4

    new_elo = max(200, min(2600, profile.elo + delta))
    actual_delta = new_elo - profile.elo

    profile.elo = new_elo
    profile.peak_elo = max(profile.peak_elo, new_elo)
    profile.games_played += 1

    if result == "win":
        profile.wins += 1
        profile.streak = profile.streak + 1 if profile.streak > 0 else 1
    elif result == "loss":
        profile.losses += 1
        profile.streak = profile.streak - 1 if profile.streak < 0 else -1
    else:
        profile.draws += 1
        profile.streak = 0

    profile.history.append(
        asdict(
            RatingPoint(
                timestamp=int(time.time()),
                elo=new_elo,
                delta=actual_delta,
                opponent_elo=opponent_elo,
                result=result,
                accuracy=round(acc_clamped, 1),
                engine_mode=engine_mode,
            )
        )
    )
    profile.history = profile.history[-100:]
    save_profile(profile)
    return profile, actual_delta


def mark_puzzle_solved(puzzle_id: str, profile_id: str | None = None) -> PlayerProfile:
    profile = load_profile(profile_id)
    if puzzle_id not in profile.solved_puzzles:
        profile.solved_puzzles.append(puzzle_id)
        save_profile(profile)
    return profile


def set_manual_elo(new_elo: int, profile_id: str | None = None) -> PlayerProfile:
    profile = load_profile(profile_id)
    clamped = max(200, min(2600, int(new_elo)))
    delta = clamped - profile.elo
    profile.elo = clamped
    profile.peak_elo = max(profile.peak_elo, clamped)
    profile.history.append(
        asdict(
            RatingPoint(
                timestamp=int(time.time()),
                elo=clamped,
                delta=delta,
                opponent_elo=clamped,
                result="adjust",
                accuracy=0.0,
                engine_mode="manual",
            )
        )
    )
    profile.history = profile.history[-100:]
    save_profile(profile)
    return profile
