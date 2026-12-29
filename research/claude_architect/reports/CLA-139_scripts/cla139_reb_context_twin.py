#!/usr/bin/env python3
"""CLA-139 prototype: rebound-context twin and opponent crash-rate flag (shadow only).

NOT EXECUTED in the research session (Python is refused in that runner).
Run `python3 cla139_reb_context_twin.py --selftest` before any other use.

What it does
- Classifies every player-credited rebound in an ESPN NBA summary by the miss it
  came from (three, long two, paint, blocked, free throw).
- Keeps strictly as-of accumulators (state through the previous UTC day only).
- Emits one shadow row per player-game with the contested-like share features
  and the opponent offensive-rebound rate.

It reads ESPN summary JSON files only. It opens no database, places no order and
writes only the output file named on the command line.
"""
from __future__ import annotations

import argparse
import glob
import json
import re
import sys
from collections import defaultdict

TWIN_VERSION = "cla139-v1"
K_SHARE = 40.0          # shrinkage, in rebounds, for cl/n and O/n
K_CD = 30.0             # shrinkage, in defensive rebounds, for cd/D
CUT_CTW_HI = 0.156      # top tercile of ctw_z10 before 2026-12-03
CUT_CTW_LO = -0.231     # bottom tercile
CUT_OPP_HI = 0.2936     # top tercile of opponent offensive-rebound rate
CUT_OPP_LO = 0.2560
MIN_OPP_GAMES = 5

RIM_RE = re.compile(r"Layup|Dunk|Tip|Hook|Finger Roll|Putback|Alley")
FOOT_RE = re.compile(r"(\d+)-foot")


def classify_game(summary):
    """Return {athlete_id: {context_key: count}} for one ESPN summary dict."""
    out = defaultdict(lambda: defaultdict(int))
    miss = None
    for e in summary.get("plays") or []:
        tt = (e.get("type") or {}).get("text") or ""
        text = e.get("text") or ""
        parts = e.get("participants") or []
        if e.get("shootingPlay") is True and e.get("scoringPlay") is not True:
            m = FOOT_RE.search(text)
            shooter = None
            if parts:
                shooter = (parts[0].get("athlete") or {}).get("id")
            miss = {
                "ft": "Free Throw" in tt,
                "p3": e.get("pointsAttempted") == 3,
                "blk": "blocks" in text,
                "d": int(m.group(1)) if m else None,
                "rim": bool(RIM_RE.search(tt)),
                "sh": shooter,
            }
        elif "Rebound" in tt and parts:
            pid = (parts[0].get("athlete") or {}).get("id")
            if pid is None:
                continue
            side = "d" if "Defensive" in tt else "o"
            if miss is None:
                ctx = "u"
            elif miss["ft"]:
                ctx = "f"
            elif miss["blk"]:
                ctx = "b"
            elif miss["p3"]:
                ctx = "3"
            elif miss["d"] is not None:
                ctx = "j" if miss["d"] >= 10 else "p"
            elif miss["rim"]:
                ctx = "p"
            else:
                ctx = "j"
            out[pid][side + ctx] += 1
            if side == "o" and miss is not None and miss["sh"] == pid:
                out[pid]["os"] += 1
            miss = None
    return {k: dict(v) for k, v in out.items()}


def totals(c):
    """Collapse a context dict to the sums the features need."""
    o = sum(v for k, v in c.items() if k.startswith("o") and k != "os")
    d = sum(v for k, v in c.items() if k.startswith("d"))
    cd = c.get("dp", 0) + c.get("db", 0)
    return {"n": o + d, "O": o, "D": d, "cd": cd, "cl": o + cd}


def box_players(summary):
    """Yield (team_abbr, athlete_id, name, position) for players with a stat line."""
    for team in (summary.get("boxscore") or {}).get("players") or []:
        abbr = (team.get("team") or {}).get("abbreviation")
        stats = team.get("statistics") or []
        if not stats:
            continue
        for a in stats[0].get("athletes") or []:
            if not a.get("stats"):
                continue
            ath = a.get("athlete") or {}
            pos = (ath.get("position") or {}).get("abbreviation") or "F"
            yield abbr, ath.get("id"), ath.get("displayName"), pos


class AsOfState:
    """Accumulators. Call features first for every game of a day, then update."""

    def __init__(self):
        self.player = defaultdict(lambda: defaultdict(float))
        self.pos = defaultdict(lambda: defaultdict(float))
        self.team = defaultdict(lambda: defaultdict(float))
        self.league = defaultdict(float)
        self.last_day = None

    def player_features(self, pid, pos):
        s = self.player.get(pid)
        pm = self.pos.get(pos)
        if not s or not pm or pm["n"] <= 0 or s["n"] < 1:
            return None
        m_c = pm["cl"] / pm["n"]
        m_o = pm["O"] / pm["n"]
        m_d = pm["cd"] / pm["D"] if pm["D"] > 0 else 0.0
        cz = ((s["cl"] + K_SHARE * m_c) / (s["n"] + K_SHARE) - m_c) * 10.0
        oz = ((s["O"] + K_SHARE * m_o) / (s["n"] + K_SHARE) - m_o) * 10.0
        dz = ((s["cd"] + K_CD * m_d) / (s["D"] + K_CD) - m_d) * 10.0
        return {
            "n_reb_prior": int(s["n"]),
            "ctw_share_raw": s["cl"] / s["n"],
            "pos_mean_asof": m_c,
            "ctw_z10": cz,
            "orsh_z10": oz,
            "cdsh_z10": dz,
            "flag_ctw_hi": cz >= CUT_CTW_HI,
            "flag_ctw_lo": cz < CUT_CTW_LO,
        }

    def opp_features(self, opp_team):
        t = self.team.get(opp_team)
        lg = None
        if self.league["O"] + self.league["xD"] > 0:
            lg = self.league["O"] / (self.league["O"] + self.league["xD"])
        if not t or t["g"] < MIN_OPP_GAMES or (t["O"] + t["xD"]) <= 0:
            return {"opp_orb_asof": None, "opp_games_prior": int(t["g"]) if t else 0,
                    "lg_orb_asof": lg, "flag_opp_crash": None, "flag_opp_soft": None}
        rate = t["O"] / (t["O"] + t["xD"])
        return {"opp_orb_asof": rate, "opp_games_prior": int(t["g"]), "lg_orb_asof": lg,
                "flag_opp_crash": rate >= CUT_OPP_HI, "flag_opp_soft": rate < CUT_OPP_LO}

    def update(self, contexts, players):
        """Add one finished game. `players` is a list of (team, id, name, pos)."""
        team_of = {pid: team for team, pid, _, _ in players}
        pos_of = {pid: pos for _, pid, _, pos in players}
        team_sum = defaultdict(lambda: defaultdict(float))
        for pid, c in contexts.items():
            t = totals(c)
            for k, v in t.items():
                self.player[pid][k] += v
                self.pos[pos_of.get(pid, "F")][k] += v
            team = team_of.get(pid)
            if team is not None:
                team_sum[team]["O"] += t["O"]
                team_sum[team]["D"] += t["D"]
        if len(team_sum) == 2:
            a, b = list(team_sum.keys())
            for me, other in ((a, b), (b, a)):
                self.team[me]["g"] += 1
                self.team[me]["O"] += team_sum[me]["O"]
                self.team[me]["xD"] += team_sum[other]["D"]
                self.league["O"] += team_sum[me]["O"]
                self.league["xD"] += team_sum[other]["D"]


def shadow_rows(summaries):
    """Yield shadow rows for a list of summary dicts, strictly as-of by UTC day."""
    by_day = defaultdict(list)
    for s in summaries:
        comp = ((s.get("header") or {}).get("competitions") or [{}])[0]
        day = (comp.get("date") or "")[:10]
        by_day[day].append(s)
    state = AsOfState()
    for day in sorted(by_day):
        parsed = []
        for s in by_day[day]:
            players = list(box_players(s))
            teams = sorted({t for t, _, _, _ in players if t})
            gid = (s.get("header") or {}).get("id")
            for team, pid, name, pos in players:
                opp = next((t for t in teams if t != team), None)
                row = {"twin_version": TWIN_VERSION, "slate_utc_day": day,
                       "espn_event_id": gid, "player_id": pid, "player": name,
                       "team": team, "opp": opp, "pos": pos,
                       "asof_last_game_day": state.last_day,
                       "source": "espn_pbp_twin", "action": "log_only"}
                f = state.player_features(pid, pos)
                if f:
                    row.update(f)
                row.update(state.opp_features(opp))
                yield row
            parsed.append((classify_game(s), players))
        for contexts, players in parsed:
            state.update(contexts, players)
        state.last_day = day


def _play(tt, text, pid, shooting=False, scoring=False, pts=0):
    return {"type": {"text": tt}, "text": text, "shootingPlay": shooting,
            "scoringPlay": scoring, "pointsAttempted": pts,
            "participants": [{"athlete": {"id": pid}}] if pid else []}


def selftest():
    plays = [
        _play("Jump Shot", "A misses 25-foot three point jumper", "a", True, False, 3),
        _play("Defensive Rebound", "B defensive rebound", "b"),
        _play("Layup Shot", "B misses 3-foot layup", "b", True, False, 2),
        _play("Offensive Rebound", "B offensive rebound", "b"),
        _play("Layup Shot", "X blocks B 's 2-foot layup", "b", True, False, 2),
        _play("Defensive Rebound", "A defensive rebound", "a"),
        _play("Free Throw - 2 of 2", "A misses free throw 2 of 2", "a", True, False, 1),
        _play("Defensive Rebound", "B defensive rebound", "b"),
        _play("Pullup Jump Shot", "A misses 14-foot pullup jump shot", "a", True, False, 2),
        _play("Defensive Rebound", "Team defensive team rebound", None),
        _play("Driving Dunk Shot", "A misses driving dunk", "a", True, False, 2),
        _play("Defensive Rebound", "B defensive rebound", "b"),
    ]
    got = classify_game({"plays": plays})
    assert got["b"] == {"d3": 1, "op": 1, "os": 1, "df": 1, "dp": 1}, got["b"]
    assert got["a"] == {"db": 1}, got["a"]
    tb = totals(got["b"])
    assert tb == {"n": 4, "O": 1, "D": 3, "cd": 1, "cl": 2}, tb
    st = AsOfState()
    st.update(got, [("AAA", "a", "A", "G"), ("BBB", "b", "B", "C")])
    f = st.player_features("b", "C")
    assert f is not None and abs(f["ctw_z10"]) < 1e-9, f   # only centre so far: share equals the mean
    o = st.opp_features("BBB")
    assert o["opp_orb_asof"] is None and o["opp_games_prior"] == 1, o
    for _ in range(MIN_OPP_GAMES):
        st.update(got, [("AAA", "a", "A", "G"), ("BBB", "b", "B", "C")])
    o = st.opp_features("BBB")
    assert abs(o["opp_orb_asof"] - 0.5) < 1e-9 and o["flag_opp_crash"] is True, o
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--summaries-glob", help="e.g. data/raw/nba_v2/summary/*.json")
    ap.add_argument("--out", help="output JSONL path (shadow rows)")
    args = ap.parse_args(argv)
    if args.selftest:
        selftest()
        return 0
    if not args.summaries_glob or not args.out:
        ap.error("--summaries-glob and --out are required unless --selftest")
    summaries = []
    for path in sorted(glob.glob(args.summaries_glob)):
        if path.endswith(".receipt.json"):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                summaries.append(json.load(fh))
        except (OSError, ValueError) as exc:
            print(f"skip {path}: {exc}", file=sys.stderr)
    n = 0
    with open(args.out, "w", encoding="utf-8") as out:
        for row in shadow_rows(summaries):
            out.write(json.dumps(row) + "\n")
            n += 1
    print(f"wrote {n} rows to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
