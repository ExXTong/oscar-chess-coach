from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path
from typing import Any

from .puzzles import PUZZLES
from .storage import get_active_profile_id, load_profile, profile_games_path

PUZZLE_MAP = {p["id"]: p for p in PUZZLES}


def append_game_record(record: dict[str, Any], profile_id: str | None = None) -> None:
    pid = profile_id or get_active_profile_id()
    gpath = profile_games_path(pid)
    gpath.parent.mkdir(parents=True, exist_ok=True)
    record.setdefault("timestamp", int(time.time()))
    with open(gpath, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_game_records(limit: int = 50, profile_id: str | None = None) -> list[dict[str, Any]]:
    pid = profile_id or get_active_profile_id()
    gpath = profile_games_path(pid)
    if not gpath.exists():
        return []
    records: list[dict[str, Any]] = []
    try:
        for line in gpath.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except Exception:
                continue
    except Exception:
        return []
    return records[-limit:]


def _avg(nums: list[float]) -> float | None:
    return round(sum(nums) / len(nums), 1) if nums else None


def build_player_analytics(profile_id: str | None = None) -> dict[str, Any]:
    """
    Aggregate full game logs + profile history for a specific profile into an actionable
    beginner strengths & weaknesses report with tailored puzzle recommendations.
    """
    pid = profile_id or get_active_profile_id()
    profile = load_profile(pid)
    records = load_game_records(limit=50, profile_id=pid)

    # Phase accuracies
    phase_accs: dict[str, list[float]] = {
        "opening": [],
        "middlegame": [],
        "endgame": [],
    }
    grade_counts: Counter[str] = Counter()
    tag_counts: Counter[str] = Counter()
    lost_pieces: Counter[str] = Counter()

    color_stats = {
        "white": {"games": 0, "wins": 0, "draws": 0, "losses": 0},
        "black": {"games": 0, "wins": 0, "draws": 0, "losses": 0},
    }
    castled_games = 0
    eligible_castle_games = 0
    total_player_moves = 0

    for g in records:
        col = g.get("player_color", "white")
        res = g.get("result", "loss")
        if col in color_stats:
            color_stats[col]["games"] += 1
            if res == "win":
                color_stats[col]["wins"] += 1
            elif res == "draw":
                color_stats[col]["draws"] += 1
            else:
                color_stats[col]["losses"] += 1

        moves = g.get("player_moves", [])
        if len(moves) >= 6:
            eligible_castle_games += 1
            if any("castled" in m.get("tags", []) for m in moves):
                castled_games += 1

        for m in moves:
            total_player_moves += 1
            ph = m.get("phase", "middlegame")
            acc = m.get("accuracy")
            if ph in phase_accs and isinstance(acc, (int, float)):
                phase_accs[ph].append(float(acc))
            gr = m.get("grade")
            if gr:
                grade_counts[gr] += 1
            for tg in m.get("tags", []):
                tag_counts[tg] += 1
            lp = m.get("hung_piece_name")
            if lp:
                lost_pieces[lp] += 1

    opening_acc = _avg(phase_accs["opening"])
    middle_acc = _avg(phase_accs["middlegame"])
    endgame_acc = _avg(phase_accs["endgame"])

    blunder_count = grade_counts["blunder"]
    mistake_count = grade_counts["mistake"]
    good_or_better = grade_counts["brilliant"] + grade_counts["great"] + grade_counts["good"]
    blunder_rate = round(blunder_count / total_player_moves * 100, 1) if total_player_moves else None
    castle_rate = (
        round(castled_games / eligible_castle_games * 100, 1)
        if eligible_castle_games
        else None
    )

    # Historical win vs loss accuracy split from profile.json (works even before detailed games exist)
    hist_games = [h for h in profile.history if h.get("result") in ("win", "draw", "loss")]
    win_accs = [float(h["accuracy"]) for h in hist_games if h.get("result") == "win" and h.get("accuracy")]
    loss_accs = [float(h["accuracy"]) for h in hist_games if h.get("result") == "loss" and h.get("accuracy")]
    avg_win_acc = _avg(win_accs)
    avg_loss_acc = _avg(loss_accs)

    strengths: list[str] = []
    weaknesses: list[str] = []
    recommended_ids: list[str] = []

    if records and total_player_moves > 0:
        # Phase comparison
        named_phases = [
            ("开局（前 10 回合）", opening_acc, "opening_italian"),
            ("中局对抗", middle_acc, "tactic_knight_fork"),
            ("残局收官", endgame_acc, "endgame_kq_mate"),
        ]
        valid_phases = [(n, a, pid) for n, a, pid in named_phases if a is not None]
        if valid_phases:
            valid_phases.sort(key=lambda x: -x[1])
            best_name, best_val, _ = valid_phases[0]
            worst_name, worst_val, worst_pid = valid_phases[-1]
            if best_val >= 68:
                strengths.append(f"{best_name}表现最稳健（平均准确度 {best_val}%）")
            if len(valid_phases) >= 2 and (best_val - worst_val >= 8 or worst_val < 62):
                weaknesses.append(f"{worst_name}相对薄弱（平均准确度 {worst_val}%），容易在这里丢分")
                recommended_ids.append(worst_pid)

        # Tactical highlights
        if tag_counts["tactic_fork"] >= 1:
            strengths.append(f"具备战术嗅觉，实战中成功走出 {tag_counts['tactic_fork']} 次“捉双”！")
        if tag_counts["center_control"] >= 3:
            strengths.append("开局抢占中心意识不错，子力展开比较主动")
        if good_or_better / total_player_moves >= 0.65:
            strengths.append(f"基本着法扎实，{round(good_or_better / total_player_moves * 100)}% 的步法达到稳健或好棋以上")

        # Blunder / Hanging pieces / Missed mates / Castling
        if tag_counts["hung_piece"] >= 2 or (blunder_rate is not None and blunder_rate >= 12):
            top_lost = lost_pieces.most_common(1)
            piece_hint = f"（尤其容易丢「{top_lost[0][0]}」）" if top_lost else ""
            weaknesses.append(
                f"白送子偏多{piece_hint}：累计出现 {tag_counts['hung_piece']} 次送子、漏着率 {blunder_rate}%，落子前记得扫一眼红色预警"
            )
            recommended_ids.append("opening_defend_scholar")

        if tag_counts["missed_mate"] >= 1:
            weaknesses.append(f"曾错过 {tag_counts['missed_mate']} 次必杀机会，建议加强一步杀与底线杀敏感度")
            recommended_ids.append("mate1_backrank")

        if castle_rate is not None and castle_rate < 50:
            weaknesses.append(f"王车易位率偏低（仅 {castle_rate}%），王停在中心容易被偷袭")
            recommended_ids.append("opening_italian")
        elif castle_rate is not None and castle_rate >= 70:
            strengths.append(f"王翼安全意识很棒，{castle_rate}% 的对局都及时完成了王车易位")

        # Color balance
        w_g, b_g = color_stats["white"]["games"], color_stats["black"]["games"]
        if w_g >= 2 and b_g >= 2:
            w_wr = color_stats["white"]["wins"] / w_g
            b_wr = color_stats["black"]["wins"] / b_g
            if w_wr - b_wr >= 0.25:
                strengths.append(f"执白先手胜率高（{round(w_wr * 100)}%）")
                weaknesses.append(f"执黑后手防守稍弱（胜率 {round(b_wr * 100)}%），可多开执黑练习反击")
            elif b_wr - w_wr >= 0.25:
                strengths.append(f"执黑反击稳健（胜率 {round(b_wr * 100)}%）")
                weaknesses.append(f"执白进攻转化率偏低（胜率 {round(w_wr * 100)}%）")
    else:
        # Fallback insight from existing profile.json history before detailed logs accumulate
        if avg_win_acc is not None and avg_win_acc >= 66:
            strengths.append(f"手感上限很高：赢下的对局平均准确度达到 {avg_win_acc}%")
        if profile.streak >= 2:
            strengths.append(f"正处于 {profile.streak} 连胜上升期，棋感越下越顺")
        if avg_win_acc is not None and avg_loss_acc is not None and avg_win_acc - avg_loss_acc >= 10:
            weaknesses.append(
                f"稳定性波动较大：胜局均值 {avg_win_acc}% vs 负局均值 {avg_loss_acc}%，输棋多源于一两步关键大漏"
            )
            recommended_ids.extend(["mate1_backrank", "tactic_knight_fork"])
        if not strengths:
            strengths.append("刚刚起步，完成 1 盘新对局后即可自动解锁开局/中局/残局详细画像！")
        if not weaknesses:
            weaknesses.append("暂无足够详细棋谱，再下一局系统就会自动追踪你的送子与漏杀习惯")

    # Fill defaults so UI always looks rich & encouraging
    if not strengths:
        strengths.append("对局态度积极，保持开启防送子预警很快就能稳定上分！")
    if not weaknesses:
        weaknesses.append("近期发挥非常稳健，可以适当把陪练 Elo 调高 50~100 分继续突破！")

    # Pick up to 2 unsolved recommended puzzles
    solved_set = set(profile.solved_puzzles)
    default_order = [
        "mate1_backrank",
        "tactic_knight_fork",
        "opening_italian",
        "opening_defend_scholar",
        "endgame_kq_mate",
        "tactic_pin_bishop",
    ]
    final_rec_ids: list[str] = []
    for pid in recommended_ids + default_order:
        if pid in PUZZLE_MAP and pid not in final_rec_ids and pid not in solved_set:
            final_rec_ids.append(pid)
        if len(final_rec_ids) >= 2:
            break
    if not final_rec_ids:
        final_rec_ids = default_order[:2]

    recommendations = [
        {
            "id": pid,
            "title": PUZZLE_MAP[pid]["title"],
            "category": PUZZLE_MAP[pid]["category"],
            "difficulty": PUZZLE_MAP[pid]["difficulty"],
        }
        for pid in final_rec_ids
    ]

    recent_games = [
        {
            "game_id": g.get("game_id", ""),
            "timestamp": g.get("timestamp", 0),
            "player_color": g.get("player_color", "white"),
            "result": g.get("result", "loss"),
            "reason": g.get("reason", ""),
            "opponent_elo": g.get("opponent_elo", 600),
            "accuracy": g.get("accuracy", 0.0),
            "moves": len(g.get("player_moves", [])),
            "blunders": sum(1 for m in g.get("player_moves", []) if m.get("grade") == "blunder"),
        }
        for g in reversed(records[-8:])
    ]

    return {
        "detailed_games_count": len(records),
        "total_games_count": profile.games_played,
        "total_analyzed_moves": total_player_moves,
        "phases": {
            "opening": opening_acc,
            "middlegame": middle_acc,
            "endgame": endgame_acc,
        },
        "grades": {
            "brilliant": grade_counts["brilliant"],
            "great": grade_counts["great"],
            "good": grade_counts["good"],
            "inaccuracy": grade_counts["inaccuracy"],
            "mistake": grade_counts["mistake"],
            "blunder": grade_counts["blunder"],
        },
        "metrics": {
            "blunder_rate": blunder_rate,
            "castle_rate": castle_rate,
            "hung_pieces": tag_counts["hung_piece"],
            "missed_mates": tag_counts["missed_mate"],
            "forks": tag_counts["tactic_fork"],
            "avg_win_acc": avg_win_acc,
            "avg_loss_acc": avg_loss_acc,
            "top_lost_pieces": [{"piece": k, "count": v} for k, v in lost_pieces.most_common(3)],
        },
        "colors": color_stats,
        "strengths": strengths[:3],
        "weaknesses": weaknesses[:3],
        "recommendations": recommendations,
        "recent_games": recent_games,
    }
