#!/usr/bin/env python3
"""CLA-795 s5: is the placed early-window shortfall a timing effect or a game effect?

Tests on the 9 NBA games that hold placed 0-20 min legs ("E9"):
  a) placed PREGAME legs in E9 vs placed pregame legs in other NBA games (same game shock, different timing);
  b) market grid residual in E9 vs the other grid games, by window (does the market lose in E9 at every window?);
  c) market grid 0-20 window excluding E9.
Output: s5_results.json
"""
import json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cl795 import cell, win

R0 = "/workspace/master-betting/research/claude_architect/reports"
U = [json.loads(l) for l in open(f"{R0}/CLA-704_scripts/u704.jsonl")]
U = [dict(r, y=r["hit"], ask=r["a"]) for r in U if r["a"] is not None and r["hit"] is not None and r["sp"] == "nba"]
grid_games = set()
G = [json.loads(l) for l in open(os.path.join(HERE, "grid795.jsonl"))]
for r in G:
    r["gc"] = r["tk"].split("-")[1]
    grid_games.add(r["gc"])
E9 = sorted({r["g"] for r in U if -20 <= r["lead"] < 0 and r["g"] in grid_games})
out = {"E9": E9}
pre = [r for r in U if r["lead"] >= 0 and r["g"] in grid_games]
out["placed_pregame_E9"] = cell([r for r in pre if r["g"] in E9])
out["placed_pregame_other_grid_games"] = cell([r for r in pre if r["g"] not in E9])
out["placed_inplay60p_E9"] = cell([r for r in U if r["lead"] < -60 and r["g"] in E9])
# market, first observation per (tk, side, window), 85-99c
G.sort(key=lambda r: r["ts"])
seen, F = set(), []
for r in G:
    if not (0.85 <= r["ask"] < 0.99):
        continue
    w = win(r["m"])
    k = (r["tk"], r["side"], w)
    if k in seen:
        continue
    seen.add(k)
    F.append(dict(r, g=r["gc"], win=w))
out["market_E9"] = {w: cell([r for r in F if r["g"] in E9 and r["win"] == w]) for w in ("ip_0_20", "ip_20_60", "ip_60p")}
out["market_other"] = {w: cell([r for r in F if r["g"] not in E9 and r["win"] == w]) for w in ("ip_0_20", "ip_20_60", "ip_60p")}
# market at the first grid point only (m == 0, effectively the quote standing at tip)
out["market_m0_E9"] = cell([r for r in F if r["g"] in E9 and r["m"] == 0])
out["market_m0_other"] = cell([r for r in F if r["g"] not in E9 and r["m"] == 0])
json.dump(out, open(os.path.join(HERE, "s5_results.json"), "w"), indent=1)
for k, v in out.items():
    print(k, v)
