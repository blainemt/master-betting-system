#!/usr/bin/env python3
"""CLA-152 shadow feature builder: NHL power-play time-on-ice share ("PP1 share").

STATUS: NOT EXECUTED. python3 is refused in the research runner, so this file was
written by hand from the jq programs in README.md. First action for whoever picks
it up:

    python3 cla152_pp1_share_shadow.py --selftest      # must print "selftest ok"

What it does
    Reads ESPN NHL summary JSON files (the layout of data/raw/grading/espn_nhl_*.json),
    builds strictly-prior power-play share features per skater, and writes one JSONL
    shadow row per skater for a slate. It changes no probability, gates no leg and
    never opens a database.

What it must never do
    Feed a gate, a veto or a probability shift. CLA-152 rejected all three.
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone

# ---- fixed definitions (CLA-152 report section 3) ---------------------------
SKATERS_ON_PP = 5.0        # team PP seconds = sum of skater PP seconds / 5
L_WINDOW = 10              # player's last 10 dressed games with this team
SHORT_WINDOW = 3
RANK_WINDOW = 5            # team's last 5 games, rank by summed PP seconds
PP1_RANK_MAX = 5
PP1_SHARE_MIN = 0.45
PP2_SHARE_MIN = 0.15
MIN_PRIOR_GAMES = 5        # features are null-flagged below this
STALE_DAYS = 4.0           # feature older than this is flagged, not dropped
JUMP = 0.25                # |last-game share - L10 share| that counts as a role change
STAR_SHARE = 0.80          # report-only star-floor tag


def _sec(mmss: str) -> int:
    m, s = mmss.split(":")
    return int(m) * 60 + int(s)


def parse_summary(doc: dict):
    """Return {"gid", "ts", "teams": {abbr: [{"id","name","pp","toi"}]}} or None."""
    comp = doc["header"]["competitions"][0]
    if comp["status"]["type"]["name"] != "STATUS_FINAL":
        return None
    ts = datetime.strptime(comp["date"][:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc).timestamp()
    teams = {}
    for blk in doc["boxscore"]["players"]:
        rows = []
        for grp in blk["statistics"]:
            if grp["name"] == "goalies":
                continue
            keys = grp["keys"]
            for a in grp.get("athletes", []):
                st = a.get("stats") or []
                if not st:
                    continue
                s = dict(zip(keys, st))
                rows.append({
                    "id": str(a["athlete"]["id"]),
                    "name": a["athlete"]["displayName"],
                    "pp": _sec(s["powerPlayTimeOnIce"]),
                    "toi": _sec(s["timeOnIce"]),
                })
        teams[blk["team"]["abbreviation"]] = rows
    return {"gid": str(doc["header"]["id"]), "ts": ts, "teams": teams}


class History:
    """Per-team list of finished games, oldest first."""

    def __init__(self):
        self.h = defaultdict(list)   # team -> [{"ts","tpp","pl": {id: pp}, "names": {id: name}}]

    def add_game(self, game: dict) -> None:
        for team, rows in game["teams"].items():
            self.h[team].append({
                "ts": game["ts"],
                "tpp": sum(r["pp"] for r in rows) / SKATERS_ON_PP,
                "pl": {r["id"]: r["pp"] for r in rows},
                "names": {r["id"]: r["name"] for r in rows},
            })
            self.h[team].sort(key=lambda g: g["ts"])

    @staticmethod
    def _share(games):
        den = sum(g[1] for g in games)
        return (sum(g[0] for g in games) / den) if games and den >= 1 else None

    def features(self, team: str, pid: str, now_ts: float, min_prior: int = MIN_PRIOR_GAMES) -> dict:
        """Strictly-prior features for one skater. Uses only games with ts < now_ts."""
        prior = [g for g in self.h.get(team, []) if g["ts"] < now_ts]
        mine = [(g["pl"][pid], g["tpp"], g["ts"]) for g in prior if pid in g["pl"]]
        sums = defaultdict(float)
        for g in prior[-RANK_WINDOW:]:
            for k, v in g["pl"].items():
                sums[k] += v
        order = sorted(sums, key=lambda k: (-sums[k], k))
        rank5 = (order.index(pid) + 1) if pid in sums else 99
        sh10 = self._share(mine[-L_WINDOW:])
        sh3 = self._share(mine[-SHORT_WINDOW:])
        shl = self._share(mine[-1:])
        n = len(mine)
        ok = n >= min_prior and sh10 is not None
        age = ((now_ts - mine[-1][2]) / 86400.0) if mine else None
        delta = (shl - sh10) if (ok and shl is not None) else None
        if not ok:
            cls = "unknown"
        elif rank5 <= PP1_RANK_MAX and sh10 >= PP1_SHARE_MIN:
            cls = "PP1"
        elif sh10 >= PP2_SHARE_MIN:
            cls = "PP2"
        else:
            cls = "noPP"
        return {
            "pp_share_l10": sh10, "pp_share_l3": sh3, "pp_share_last": shl,
            "pp_rank5": rank5, "pp_prior_games": n, "pp_class": cls,
            "pp_share_delta_last": delta,
            "pp_role_change": (None if delta is None else ("up" if delta >= JUMP else "down" if delta <= -JUMP else "none")),
            "pp_star_floor_tag": bool(ok and sh10 >= STAR_SHARE),
            "pp_feature_age_days": age,
            "pp_feature_stale": bool(age is not None and age > STALE_DAYS),
            "team_pp_sec_l10": (sum(g["tpp"] for g in prior[-L_WINDOW:]) / len(prior[-L_WINDOW:])) if prior else None,
        }


def build_history(paths) -> History:
    hist = History()
    for p in sorted(paths):
        with open(p, "r", encoding="utf-8") as fh:
            g = parse_summary(json.load(fh))
        if g:
            hist.add_game(g)
    return hist


def shadow_rows(hist: History, slate_ts: float, slate_date: str):
    """One row per skater seen in a team's last RANK_WINDOW games before slate_ts."""
    for team, games in hist.h.items():
        prior = [g for g in games if g["ts"] < slate_ts]
        seen = {}
        for g in prior[-RANK_WINDOW:]:
            seen.update(g["names"])
        for pid, name in seen.items():
            row = {"schema": "cla152_pp1_share_shadow_v1", "slate_date": slate_date,
                   "asof_ts": slate_ts, "team": team, "espn_athlete_id": pid, "player": name,
                   "applied": False}
            row.update(hist.features(team, pid, slate_ts))
            yield row


def _selftest() -> None:
    hist = History()
    def game(ts, pps):
        return {"gid": str(ts), "ts": float(ts),
                "teams": {"AAA": [{"id": k, "name": k, "pp": v, "toi": 900} for k, v in pps.items()]}}
    base = {"p1": 120, "p2": 120, "p3": 120, "p4": 120, "p5": 120, "p6": 0}
    hist.add_game(game(86400, base))
    hist.add_game(game(2 * 86400, base))
    swap = dict(base, p1=0, p6=120)          # p6 replaces p1 on the top unit
    hist.add_game(game(3 * 86400, swap))
    now = 4 * 86400
    f1 = hist.features("AAA", "p1", now, min_prior=3)
    f6 = hist.features("AAA", "p6", now, min_prior=3)
    f2 = hist.features("AAA", "p2", now, min_prior=3)
    assert abs(f1["pp_share_l10"] - 240 / 360) < 1e-9, f1
    assert f1["pp_share_last"] == 0.0 and f1["pp_role_change"] == "down", f1
    assert abs(f6["pp_share_l10"] - 120 / 360) < 1e-9 and f6["pp_share_last"] == 1.0, f6
    assert f6["pp_role_change"] == "up" and f6["pp_class"] == "PP2", f6
    assert f2["pp_share_l10"] == 1.0 and f2["pp_class"] == "PP1" and f2["pp_star_floor_tag"], f2
    assert f1["pp_rank5"] == 5 and f6["pp_rank5"] == 6 and f2["pp_rank5"] == 1, (f1, f6, f2)
    # look-ahead guard: a game stamped at or after now must not move the feature
    hist.add_game(game(now, dict(base, p1=600)))
    assert abs(hist.features("AAA", "p1", now, min_prior=3)["pp_share_l10"] - 240 / 360) < 1e-9
    assert hist.features("AAA", "p1", now)["pp_class"] == "unknown"      # default needs 5 prior games
    assert abs(f1["pp_feature_age_days"] - 1.0) < 1e-9 and not f1["pp_feature_stale"]
    print("selftest ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--summaries", default="data/raw/grading/espn_nhl_*.json")
    ap.add_argument("--slate-date", help="YYYY-MM-DD (Pacific); features use games that started before 00:00 PT")
    ap.add_argument("--out", help="JSONL path for shadow rows")
    a = ap.parse_args()
    if a.selftest:
        _selftest()
        return 0
    if not (a.slate_date and a.out):
        ap.error("--slate-date and --out are required")
    slate_ts = datetime.strptime(a.slate_date, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() + 8 * 3600
    hist = build_history(glob.glob(a.summaries))
    with open(a.out, "w", encoding="utf-8") as fh:
        for row in shadow_rows(hist, slate_ts, a.slate_date):
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
