#!/usr/bin/env python3
"""CLA-039 q40: clustering sanity checks + build cla039_lookup.json from out_*.json + print value grids."""
import json
import math
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    return json.load(open(os.path.join(HERE, name)))


def get(tabs, title, event, by):
    for t in tabs:
        if t.get("title") == title and t.get("event") == event and t.get("by") == by:
            return {r["cell"]: r for r in t["rows"]}, t
    raise KeyError((title, event, by))


# ---- sanity: NBA clustering of exits per game (pbp-gap detector) ----
nb = pd.read_csv(os.path.join(HERE, "nba_player_games.csv.gz"))
st = nb[nb["starter"] == 1]
ex = st[st["ev_1h_only"]]
per_game = ex.groupby("gid").size()
print("NBA starter exits per game:", per_game.value_counts().sort_index().to_dict(), "| games:", st["gid"].nunique())
print("NBA games with >=3 starter exits:", per_game[per_game >= 3].to_dict())
allx = nb[nb["ev_1h_only"]].groupby("gid").size()
print("NBA all-player exits per game distribution:", allx.value_counts().sort_index().to_dict())
excl = set(per_game[per_game >= 3].index)
s2 = st[~st["gid"].isin(excl)]
print("NBA starters excl. games with >=3 starter exits: %d/%d = %.3f%%" % (int(s2["ev_1h_only"].sum()), len(s2), 100 * s2["ev_1h_only"].mean()))
print("NBA starter exits ejected:", int(ex["ej1h"].sum()), "of", len(ex), "| exit minutes median", ex["min"].median())
ne = st[(st["ej1h"] == 0)]
print("NBA starters non-ejection 1H-only: %d/%d = %.3f%%" % (int(ne["ev_1h_only"].sum()), len(st), 100 * ne["ev_1h_only"].sum() / len(st)))

nba, nfl, nflc, nhl = load("out_nba.json"), load("out_nfl.json"), load("out_nfl_checks.json"), load("out_nhl.json")
LK = {"meta": {"built_from": ["out_nba.json", "out_nfl.json", "out_nfl_checks.json", "out_nhl.json"],
               "event": "enters in first half, no appearance after halftime (any cause)",
               "rates": "empirical-Bayes shrunk posterior means; lo/hi are Wilson 95% on the raw cell"},
      "cells": {}, "modifiers": {}, "cleared_share": {}}


def add(sport, key, r, quality, note=""):
    LK["cells"]["%s|%s" % (sport, key)] = {"e": r.get("shrunk", r["rate"]), "raw": r["rate"], "lo": r["wilson_lo"], "hi": r["wilson_hi"],
                                           "k": r["k"], "n": r["n"], "quality": quality, "note": note}


rows, _ = get(nba, "NBA starters", "ev_1h_only", "tier")
for c, r in rows.items():
    add("NBA", "starter|" + c, r, "measured")
rows, _ = get(nba, "NBA bench", "ev_1h_only", "tier")
for c, r in rows.items():
    add("NBA", "bench|" + c, r, "measured")
rows, _ = get(nba, "NBA all entered-1H", "ev_1h_only", "role")
for c, r in rows.items():
    add("NBA", c + "|all", r, "measured")
rows, _ = get(nflc, "NFL regulars weeks 1-16", "ev_1h_only", "pos")
for c, r in rows.items():
    add("NFL", c + "|regular|wk1-16", r, "measured")
rows, _ = get(nflc, "NFL regulars weeks 17-18", "ev_1h_only", "pos")
for c, r in rows.items():
    add("NFL", c + "|regular|wk17-18", r, "measured", "starter rest / meaningless games")
for posn in ("QB", "RB", "WR", "TE"):
    rows, _ = get(nfl, "NFL %s by prior-share tier" % posn, "ev_1h_only", "tier")
    for c, r in rows.items():
        add("NFL", "%s|tier %s|all weeks" % (posn, c), r, "measured")
rows, _ = get(nhl, "NHL skaters", "ev_p1_strict", "tier")
for c, r in rows.items():
    add("NHL", "skater|" + c + "|P1-only proxy", r, "proxy")
rows, _ = get(nhl, "NHL skaters", "ev_mid_proxy", "tier")
for c, r in rows.items():
    add("NHL", "skater|" + c + "|gone-by-midgame proxy", r, "proxy")
for ev in ("ev_p1_only", "ev_first_half_only", "ev_out_before_p3", "ev_out_before_p3_ga_le2"):
    rows, _ = get(nhl, "NHL starting goalies", ev, "all")
    add("NHL", "goalie|starter|" + ev, rows["starting goalies"], "measured (TOI)")


def ratio(tabs, title, event, by, num, den=None):
    rows, t = get(tabs, title, event, by)
    base = t["pooled"] if den is None else rows[den]["shrunk"]
    return {"mult_shrunk": rows[num]["shrunk"] / base, "mult_raw": rows[num]["rate"] / base, "k": rows[num]["k"], "n": rows[num]["n"]}


M = LK["modifiers"]
M["NBA|b2b_second_night"] = ratio(nba, "NBA starters", "ev_1h_only", "b2b_s", "B2B (2nd night)")
M["NBA|rested"] = ratio(nba, "NBA starters", "ev_1h_only", "b2b_s", "rest>=1d")
M["NBA|missed_1_2_prev_team_games"] = ratio(nba, "NBA starters", "ev_1h_only", "layoff", "missed 1-2")
M["NBA|missed_3plus_prev_team_games"] = ratio(nba, "NBA starters", "ev_1h_only", "layoff", "missed>=3")
M["NFL|questionable_played"] = ratio(nflc, "NFL 2026 regulars who played: snap share <50% of baseline (early-exit proxy)", "ev_share_lt50pct_base", "status", "Questionable", "not on report")
M["NFL|listed_no_status"] = ratio(nflc, "NFL 2026 regulars who played: snap share <50% of baseline (early-exit proxy)", "ev_share_lt50pct_base", "status", "listed, no game status", "not on report")
M["NFL|short_week"] = ratio(nfl, "NFL regulars", "ev_1h_only", "rest_bucket", "short(<=5d)")
M["NHL|b2b_second_night"] = ratio(nhl, "NHL skaters", "ev_mid_proxy", "b2b_s", "B2B (2nd night)")
cl = [t for t in nba if t.get("title") == "nba_exit_already_cleared"][0]
LK["cleared_share"] = {"NBA": {k: {"k": v[0], "n": v[1], "share": (v[0] + 0.5) / (v[1] + 1.0)} for k, v in cl["rows"].items()},
                       "NFL_default_assumption": 0.15, "NHL_default_assumption": 0.10}
json.dump(LK, open(os.path.join(HERE, "cla039_lookup.json"), "w"), indent=1)
print("\nlookup cells:", len(LK["cells"]))
print("| cell | k | n | raw % | Wilson 95% | shrunk e % | quality |")
print("|---|---|---|---|---|---|---|")
for k, v in LK["cells"].items():
    print("| %s | %d | %d | %.2f | %.2f-%.2f | %.2f | %s |" % (k, v["k"], v["n"], 100 * v["raw"], 100 * v["lo"], 100 * v["hi"], 100 * v["e"], v["quality"]))
print("\nmodifiers:")
for k, v in M.items():
    print("  %-36s shrunk x%.2f raw x%.2f (k=%d n=%d)" % (k, v["mult_shrunk"], v["mult_raw"], v["k"], v["n"]))
print("cleared:", {k: round(v["share"], 3) for k, v in LK["cleared_share"]["NBA"].items()})

print("\nvalue grid: e_u -> fair premium (cents) at q, and ticket ratios for N legs")
print("| e_u % | prem@q=.80 | prem@.85 | prem@.90 | prem@.95 | EVx N=4 | N=8 | N=16 | N=32 | surv uplift N=16 (q=.90) | N=32 (q=.90) |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
for eu in (0.002, 0.003, 0.005, 0.0075, 0.0095, 0.0125, 0.0175, 0.02, 0.025, 0.05):
    prem = [100 * q * eu / (1 - eu) for q in (0.80, 0.85, 0.90, 0.95)]
    evx = [(1 - eu) ** (-n) for n in (4, 8, 16, 32)]
    su = [(1 + eu / 0.90) ** n for n in (16, 32)]
    print("| %.2f | %.2f | %.2f | %.2f | %.2f | %.3f | %.3f | %.3f | %.3f | %.3f | %.3f |" % tuple([100 * eu] + prem + evx + su))
print("\nmultiple pass-through: per-leg premium d cents on q=0.90 leg -> multiple ratio (0.90/(0.90+d/100))^N")
for d in (0.5, 0.85, 1.0, 1.67, 3.19):
    print("  d=%.2f:" % d, {n: round((0.90 / (0.90 + d / 100)) ** n, 3) for n in (4, 8, 16, 32)})
