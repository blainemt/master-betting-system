#!/usr/bin/env python3
"""CLA-156 prototype: NHL referee whistle-rate shadow rows.

NOT EXECUTED. Python is refused in the research runner, so every number in the
CLA-156 report came from the inline jq programs in README.md. This file is the
same logic in Python for whoever wires the shadow log. Run `--selftest` first.

Reads only JSONL/JSON files. Opens no database, places no order, edits nothing
outside the output path given on the command line.

Inputs
  --games   JSONL, one finished game per line, any order:
            {"gid": str, "d": "YYYY-MM-DD", "s": season_start_year, "h": str,
             "a": str, "refs": [name, name], "ppo": int, "ot": bool}
  --slate   JSONL, one upcoming game per line:
            {"event_id": str, "d": "YYYY-MM-DD", "h": str, "a": str,
             "refs": [name, name], "fetched_at": iso, "start": iso}
  --legs    optional JSONL of candidate legs on the slate:
            {"ticker": str, "event_id": str, "side": "yes"|"no", "cls": str,
             "pp_role": "pp1"|"pp2"|"none", "p_base": float, "ask": float,
             "bid": float}
Outputs (stdout): one game row per slate game, then one row per leg.
"""
import argparse
import json
import math
import re
import sys
from collections import defaultdict

K_REF = 100.0        # referee shrinkage, pseudo-games (walk-forward choice, report section 4)
K_TEAM = 8.0         # team shrinkage, pseudo-games
PRIOR_W = 30.0       # weight of last season's league mean, games
CARRY = 0.6          # share of a referee's sums carried into a new season
N_MIN = 10.0         # smallest effective prior-game count for a rated crew
Z_SCALE = 0.2102     # SD of the crew index in 2025-26 (PP chances per 60)
Z_FLAG = 1.0         # |z| at or above this sets a log-only flag
OT_MINUTES = 63.0    # assumed mean length of a game that went past regulation
C_SHADOW = 0.0       # logit offset per signed z; stays 0 until promotion
IDX_VERSION = "cla156_nhl_v1"


def norm(name):
    return re.sub(r"[^a-z]", "", name.lower())


def per60(ppo, ot):
    return ppo * 60.0 / (OT_MINUTES if ot else 60.0)


class Rater:
    """Chronological rater. Features for a date use only earlier dates."""

    def __init__(self):
        self.season = None
        self.prev_mean = None
        self.lg_n = 0.0
        self.lg_s = 0.0
        self.team = defaultdict(lambda: [0.0, 0.0])   # n, sum of (y - league)
        self.ref = defaultdict(lambda: [0.0, 0.0])    # n, sum of residual

    def _roll_season(self, season):
        if self.season is not None and season != self.season:
            if self.lg_n > 0:
                self.prev_mean = self.lg_s / self.lg_n
            self.lg_n = self.lg_s = 0.0
            self.team.clear()
            for v in self.ref.values():
                v[0] *= CARRY
                v[1] *= CARRY
        self.season = season

    def league(self, fallback):
        if self.prev_mean is None:
            return self.lg_s / self.lg_n if self.lg_n > 0 else fallback
        return (self.lg_s + PRIOR_W * self.prev_mean) / (self.lg_n + PRIOR_W)

    def team_adj(self, t):
        n, s = self.team[t]
        return s / (n + K_TEAM)

    def crew(self, refs):
        rr = [self.ref[norm(r)] for r in refs]
        idx = sum(s / (n + K_REF) for n, s in rr)
        nmin = min(n for n, _ in rr) if rr else 0.0
        return idx, nmin

    def fit(self, games):
        by_date = defaultdict(list)
        for g in games:
            if len(g.get("refs") or []) >= 2 and g.get("ppo") is not None:
                by_date[g["d"]].append(g)
        for d in sorted(by_date):
            day = sorted(by_date[d], key=lambda g: g["gid"])
            self._roll_season(day[0]["s"])
            ys = [per60(g["ppo"], g.get("ot", False)) for g in day]
            lg = self.league(sum(ys) / len(ys))
            staged = []
            for g, y in zip(day, ys):          # features first, for every game on d
                th, ta = self.team_adj(g["h"]), self.team_adj(g["a"])
                staged.append((g, y, y - lg, y - lg - th - ta))
            for g, y, dl, e in staged:         # updates only after d is complete
                self.lg_n += 1
                self.lg_s += y
                for t in (g["h"], g["a"]):
                    self.team[t][0] += 1
                    self.team[t][1] += dl
                for r in g["refs"]:
                    v = self.ref[norm(r)]
                    v[0] += 1
                    v[1] += e
        return self


def game_row(rater, g, asof_through):
    refs = g.get("refs") or []
    known = bool(refs) and g.get("fetched_at", "") < g.get("start", "")
    idx, nmin = rater.crew(refs) if refs else (None, 0.0)
    rated = refs and nmin >= N_MIN
    z = idx / Z_SCALE if rated else None
    return {
        "idx_version": IDX_VERSION,
        "sport": "nhl",
        "event_id": g["event_id"],
        "matchup": "%s@%s" % (g["a"], g["h"]),
        "start_utc": g.get("start"),
        "ref_names": [norm(r) for r in refs],
        "ref_fetched_at": g.get("fetched_at"),
        "ref_known_pregame": known,
        "asof_through": asof_through,
        "ref_n_min": round(nmin, 1),
        "ref_idx_pp60": None if idx is None else round(idx, 4),
        "ref_z": None if z is None else round(z, 3),
        "flag_high_whistle": bool(z is not None and z >= Z_FLAG),
        "flag_low_whistle": bool(z is not None and z <= -Z_FLAG),
        "exp_pp_sec_shift_per_team": None if z is None else round(18.0 * z, 1),
    }


def leg_row(leg, grow):
    z = grow["ref_z"]
    role = leg.get("pp_role", "none")
    s = 0 if role == "none" or z is None else (1 if leg["side"] == "yes" else -1)
    p = min(max(leg["p_base"], 1e-6), 1 - 1e-6)
    logit = math.log(p / (1 - p))
    p_shadow = 1 / (1 + math.exp(-(logit + C_SHADOW * s * (z or 0.0))))
    return {
        "ticker": leg["ticker"],
        "event_id": leg["event_id"],
        "cls": leg.get("cls"),
        "side": leg["side"],
        "is_prot": leg["side"] == "yes",   # *PROT stays on every YES player prop
        "pp_role": role,
        "ask": leg.get("ask"),
        "bid": leg.get("bid"),
        "width": None if leg.get("ask") is None or leg.get("bid") is None
        else round(leg["ask"] - leg["bid"], 4),
        "p_base": leg["p_base"],
        "ref_z": z,
        "signed_z": None if z is None else s * z,
        "ref_aligned_against": bool(z is not None and s * z <= -Z_FLAG),
        "p_shadow": round(p_shadow, 5),
        "c_shadow": C_SHADOW,
        "gate_effect": "none",             # log only; never blocks or resizes a leg
        "result": None,
    }


def read_jsonl(path):
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def selftest():
    games = []
    for i in range(60):
        heavy = i % 2 == 0
        games.append({"gid": "g%03d" % i, "d": "2026-10-%02d" % (1 + i // 3),
                      "s": 2026, "h": "AAA" if i % 3 else "BBB", "a": "CCC",
                      "refs": ["Heavy One", "Heavy Two"] if heavy else ["Light One", "Light Two"],
                      "ppo": 8 if heavy else 4, "ot": False})
    r = Rater().fit(games)
    hi, n_hi = r.crew(["Heavy One", "Heavy Two"])
    lo, n_lo = r.crew(["Light One", "Light Two"])
    assert hi > 0 > lo, (hi, lo)
    assert n_hi == 30 and n_lo == 30, (n_hi, n_lo)
    assert abs(hi) < 4.0, "shrinkage must keep the index below the raw gap"
    g = {"event_id": "e1", "d": "2026-11-01", "h": "AAA", "a": "CCC",
         "refs": ["Heavy One", "Heavy Two"], "fetched_at": "2026-11-01T10:00:00-08:00",
         "start": "2026-11-01T16:00:00-08:00"}
    row = game_row(r, g, "2026-10-20")
    assert row["ref_known_pregame"] and row["flag_high_whistle"], row
    leg = leg_row({"ticker": "T", "event_id": "e1", "side": "no", "pp_role": "pp1",
                   "p_base": 0.93, "ask": 0.93, "bid": 0.91}, row)
    assert leg["ref_aligned_against"] and leg["p_shadow"] == 0.93 and not leg["is_prot"], leg
    blank = game_row(r, dict(g, refs=[]), "2026-10-20")
    assert blank["ref_z"] is None and not blank["flag_high_whistle"], "missing crew must fail open"
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games")
    ap.add_argument("--slate")
    ap.add_argument("--legs")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.games and a.slate):
        ap.error("--games and --slate are required")
    games = read_jsonl(a.games)
    slate = read_jsonl(a.slate)
    first = min(g["d"] for g in slate)
    prior = [g for g in games if g["d"] < first]      # strictly earlier dates only
    rater = Rater().fit(prior)
    through = max((g["d"] for g in prior), default=None)
    rows = {g["event_id"]: game_row(rater, g, through) for g in slate}
    for row in rows.values():
        sys.stdout.write(json.dumps(row) + "\n")
    for leg in read_jsonl(a.legs) if a.legs else []:
        if leg["event_id"] in rows:
            sys.stdout.write(json.dumps(leg_row(leg, rows[leg["event_id"]])) + "\n")


if __name__ == "__main__":
    main()
