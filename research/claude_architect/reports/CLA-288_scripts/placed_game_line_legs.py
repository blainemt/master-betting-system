#!/usr/bin/env python3
"""Placed total/spread legs in research/loss_autopsy/legs_all.jsonl (read-only): counts, hit rate vs ask,
split by pre-game vs in-game. Output: placed_game_line_legs.jsonl (unique ticker+side, first placement)."""
import json
import os
import re
from collections import defaultdict

here = os.path.dirname(os.path.abspath(__file__))
SRC = "/workspace/master-betting/research/loss_autopsy/legs_all.jsonl"
PAT = re.compile(r"^KX(NFL|NBA|NHL|MLB|NCAAF|NCAAB|NCAAMB)(TOTAL|SPREAD)")
seen = {}
for line in open(SRC):
    if "TOTAL" not in line and "SPREAD" not in line:
        continue
    r = json.loads(line)
    t = r.get("ticker") or ""
    m = PAT.match(t)
    if not m:
        continue
    k = (t, r.get("side"))
    if k in seen:
        continue
    seen[k] = {"ticker": t, "side": r.get("side"), "series": m.group(0), "date": r.get("slate_date"),
               "ask": r.get("ask"), "result": r.get("result"), "in_game": bool(r.get("placed_in_game")),
               "lead_h": r.get("lead_h"), "thr": r.get("thr"), "actual": r.get("actual"), "p_source": r.get("p_source")}
rows = list(seen.values())
with open(os.path.join(here, "placed_game_line_legs.jsonl"), "w") as fh:
    for r in rows:
        fh.write(json.dumps(r) + "\n")
cells = defaultdict(list)
for r in rows:
    if r["result"] not in ("hit", "miss"):
        continue
    cells[(r["series"], r["side"], "in_game" if r["in_game"] else "pregame")].append(r)
for k, rs in sorted(cells.items()):
    n = len(rs)
    h = sum(r["result"] == "hit" for r in rs) / n
    a = sum(r["ask"] for r in rs if r["ask"] is not None) / max(1, sum(r["ask"] is not None for r in rs))
    print(k, f"n={n} dates={len({r['date'] for r in rs})} hit={h*100:.1f} ask={a*100:.1f}")
print("unique legs", len(rows), "ungraded", sum(r["result"] not in ("hit", "miss") for r in rows))
