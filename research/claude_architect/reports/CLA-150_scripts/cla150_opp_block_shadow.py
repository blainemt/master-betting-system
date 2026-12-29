#!/usr/bin/env python3
"""CLA-150 prototype: opponent shot-blocking index, shadow output only.

NOT EXECUTED in the research runner (Python is refused there). Run
`python3 cla150_opp_block_shadow.py --selftest` before any other use.

What it does
------------
1. Reads NHL play-by-play JSON files (api-web `gamecenter/{id}/play-by-play`).
2. Counts, per game and shooting side, shots on goal, missed shots, opponent
   blocks and teammate blocks. The shooting side comes from the roster entry of
   `shootingPlayerId` (the event owner is not reliable for blocked shots).
   Teammate-blocked attempts (`details.reason == "teammate-blocked"`) are NOT
   opponent blocks.
3. Builds a strictly prior-date state per team and writes one shadow row per
   team-game on the slate.

It never changes a model probability, never gates a leg and never sizes a
stake. Every constant below is frozen at the CLA-150 report values.
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from collections import defaultdict

K_ATT = 600.0          # pseudo-attempts at the league block share (report 4.2)
K_GAMES = 10.0         # pseudo-games for the shots-allowed index
MIN_GAMES = 10         # team games before the index is used
CUT_LO, CUT_HI = 0.981, 1.027   # block-index terciles learned before 2026-12-03
SFA_HI = 1.020         # upper tercile cut of the shots-allowed index
POS_PRIOR = {"F": (0.2205, 0.2690), "D": (0.3650, 0.2261)}  # blocked, missed (2025-26)
SHOT_TYPES = {"shot-on-goal", "goal", "missed-shot", "blocked-shot"}


def game_counts(pbp: dict) -> dict:
    """Per-side attempt counts for one game. Shootout plays are dropped."""
    home_id = pbp["homeTeam"]["id"]
    side_of = {r["playerId"]: ("h" if r["teamId"] == home_id else "a")
               for r in pbp.get("rosterSpots", [])}
    out = {"h": defaultdict(int), "a": defaultdict(int)}
    for ev in pbp.get("plays", []):
        if ev.get("periodDescriptor", {}).get("periodType") == "SO":
            continue
        kind = ev.get("typeDescKey")
        if kind not in SHOT_TYPES:
            continue
        det = ev.get("details") or {}
        shooter = det.get("shootingPlayerId") or det.get("scoringPlayerId")
        side = side_of.get(shooter)
        if side is None:
            continue
        if kind == "blocked-shot":
            key = "tb" if det.get("reason") == "teammate-blocked" else "b"
        elif kind == "missed-shot":
            key = "m"
        else:
            key = "s"
        out[side][key] += 1
        out[side]["att"] += 1
    return {
        "gid": pbp["id"], "d": pbp["gameDate"],
        "h": pbp["homeTeam"]["abbrev"], "a": pbp["awayTeam"]["abbrev"],
        "H": dict(out["h"]), "A": dict(out["a"]),
    }


class State:
    """Cumulative team and league sums. Update only after a date is complete."""

    def __init__(self) -> None:
        self.team = defaultdict(lambda: defaultdict(float))
        self.lg = defaultdict(float)

    def update(self, g: dict) -> None:
        for defence, shots in ((g["h"], g["A"]), (g["a"], g["H"])):
            t = self.team[defence]
            t["n"] += 1
            t["af"] += shots.get("att", 0)
            t["bk"] += shots.get("b", 0)
            t["sf"] += shots.get("s", 0)
            self.lg["tg"] += 1
            self.lg["af"] += shots.get("att", 0)
            self.lg["bk"] += shots.get("b", 0)
            self.lg["sf"] += shots.get("s", 0)

    def features(self, defence: str) -> dict | None:
        t, lg = self.team.get(defence), self.lg
        if not t or t["n"] < MIN_GAMES or lg["af"] <= 0:
            return None
        b_lg = lg["bk"] / lg["af"]
        s_lg = lg["sf"] / lg["tg"]
        idx = ((t["bk"] + K_ATT * b_lg) / (t["af"] + K_ATT)) / b_lg
        sfa = ((t["sf"] + K_GAMES * s_lg) / (t["n"] + K_GAMES)) / s_lg
        return {"n": int(t["n"]), "blocks": int(t["bk"]), "att_faced": int(t["af"]),
                "league_block_share": round(b_lg, 5),
                "opp_block_idx": round(idx, 5), "opp_sog_allowed_idx": round(sfa, 5)}


def tilt_factor(pos: str, idx: float) -> float:
    """Mean-shots multiplier implied by the index at elasticity 1 (report 6.4)."""
    b, m = POS_PRIOR["D" if pos == "D" else "F"]
    return (1.0 - b * idx - m) / (1.0 - b - m)


def tilt_pmf(pmf: list[float], factor: float) -> list[float]:
    w = [p * factor ** x for x, p in enumerate(pmf)]
    z = sum(w)
    return [v / z for v in w]


def label(idx: float) -> str:
    return "low_block" if idx < CUT_LO else ("high_block" if idx >= CUT_HI else "mid")


def shadow_rows(games: list[dict], slate: list[dict], asof: str) -> list[dict]:
    """games: finished games; slate: [{gid, d, h, a}] to be predicted."""
    st = State()
    for g in sorted(games, key=lambda x: (x["d"], x["gid"])):
        if g["d"] < asof:                      # strictly earlier dates only
            st.update(g)
    rows = []
    for s in slate:
        for team, opp in ((s["h"], s["a"]), (s["a"], s["h"])):
            f = st.features(opp)
            row = {"schema": "cla150_opp_block_v1", "asof_date": asof, "game_id": s["gid"],
                   "team": team, "opponent": opp, "status": "ok" if f else "insufficient_games"}
            if f:
                row.update(f)
                row["block_label"] = label(f["opp_block_idx"])
                row["leaky_low_block"] = bool(f["opp_block_idx"] < CUT_LO
                                              and f["opp_sog_allowed_idx"] >= SFA_HI)
                row["sog_tilt_F"] = round(tilt_factor("F", f["opp_block_idx"]), 4)
                row["sog_tilt_D"] = round(tilt_factor("D", f["opp_block_idx"]), 4)
            row["action"] = "log_only"
            rows.append(row)
    return rows


def selftest() -> None:
    def pbp(gid, date, n_block, n_tb):
        plays = [{"typeDescKey": "shot-on-goal", "details": {"shootingPlayerId": 1}}] * 30
        plays += [{"typeDescKey": "blocked-shot",
                   "details": {"shootingPlayerId": 1, "reason": "blocked"}}] * n_block
        plays += [{"typeDescKey": "blocked-shot",
                   "details": {"shootingPlayerId": 1, "reason": "teammate-blocked"}}] * n_tb
        plays += [{"typeDescKey": "missed-shot", "details": {"shootingPlayerId": 2}}] * 10
        plays += [{"typeDescKey": "goal", "periodDescriptor": {"periodType": "SO"},
                   "details": {"scoringPlayerId": 1}}]
        return {"id": gid, "gameDate": date, "homeTeam": {"id": 10, "abbrev": "AAA"},
                "awayTeam": {"id": 20, "abbrev": "BBB"},
                "rosterSpots": [{"playerId": 1, "teamId": 10}, {"playerId": 2, "teamId": 20}],
                "plays": plays}

    g = game_counts(pbp(1, "2026-10-01", 12, 3))
    assert g["H"] == {"s": 30, "att": 45, "b": 12, "tb": 3}, g["H"]   # shootout goal dropped
    assert g["A"] == {"m": 10, "att": 10}, g["A"]
    games = [game_counts(pbp(i, f"2026-10-{i:02d}", 12, 3)) for i in range(1, 13)]
    rows = shadow_rows(games, [{"gid": 99, "d": "2026-10-13", "h": "AAA", "a": "BBB"}], "2026-10-13")
    by_team = {r["team"]: r for r in rows}
    # BBB defends against AAA shooters: 12 opponent blocks on 45 attempts per game.
    assert by_team["AAA"]["blocks"] == 144 and by_team["AAA"]["att_faced"] == 540
    assert all(r["action"] == "log_only" for r in rows)
    # Same-date games must not leak into the state.
    rows2 = shadow_rows(games, [{"gid": 98, "d": "2026-10-05", "h": "AAA", "a": "BBB"}], "2026-10-05")
    assert rows2[0]["status"] == "insufficient_games"
    assert abs(tilt_factor("F", 1.0) - 1.0) < 1e-12 and tilt_factor("D", 1.05) < 1.0
    p = tilt_pmf([0.2, 0.3, 0.3, 0.2], 0.9)
    assert abs(sum(p) - 1.0) < 1e-12 and p[0] > 0.2
    print("selftest ok")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pbp-glob", help="finished-game play-by-play JSON files")
    ap.add_argument("--slate", help="JSON list of {gid, d, h, a}")
    ap.add_argument("--asof", help="slate date YYYY-MM-DD; only earlier dates feed the state")
    ap.add_argument("--out", help="shadow JSONL path (written, never read by production)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    if not (a.pbp_glob and a.slate and a.asof and a.out):
        ap.error("--pbp-glob, --slate, --asof and --out are required")
    games = []
    for path in sorted(glob.glob(a.pbp_glob)):
        with open(path) as fh:
            games.append(game_counts(json.load(fh)))
    with open(a.slate) as fh:
        slate = json.load(fh)
    with open(a.out, "w") as fh:
        for row in shadow_rows(games, slate, a.asof):
            fh.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
