#!/usr/bin/env python3
"""CLA-681 extract: full pre-tip Kalshi quote path per tracker leg, with player/team and outcome.

Research only. Reads research/forward_tracker/log.jsonl and results.jsonl (JSONL, not SQLite).
Keeps tips before 2026-12-27 (holdout sealed) and quotes logged before tip.
Times are TRUE UTC epoch seconds (ISO strings carry their -08:00 offset), unlike CLA-637's
rows.jsonl, which wrote the PT clock as Z (true epoch - 28,800 s).

Output: paths681.jsonl, one row per settled leg:
  l leg, s sport, mk market, pl player, tm team, g game id, tk ticker, sd side, tip,
  q = [[t, ask, bid], ...] sorted by t, y outcome (1 = leg side won)
"""
import json, sys
from datetime import datetime

ROOT = "/workspace/master-betting/"
OUT = ROOT + "research/claude_architect/reports/CLA-681_scripts/paths681.jsonl"


def ep(s):
    return datetime.fromisoformat(s).timestamp()


res = {}
with open(ROOT + "research/forward_tracker/results.jsonl") as f:
    for line in f:
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("status") == "finalized" and r.get("result") in ("yes", "no"):
            res[r["ticker"]] = r["result"]

legs = {}
n_rows = 0
with open(ROOT + "research/forward_tracker/log.jsonl") as f:
    for line in f:
        try:
            r = json.loads(line)
        except Exception:
            continue
        tip_s = r.get("tip")
        if not tip_s or tip_s >= "2026-12-27":
            continue
        try:
            tip = ep(tip_s)
            t = ep(r["logged_at"])
        except Exception:
            continue
        if t >= tip:
            continue
        a, b = r.get("ask"), r.get("bid")
        if a is None:
            continue
        lg = r["leg"]
        o = legs.get(lg)
        if o is None:
            o = legs[lg] = dict(l=lg, s=r.get("sport"), mk=r.get("market"), pl=r.get("player"),
                                tm=r.get("team"), g=r.get("game_id"), tk=r.get("ticker"),
                                sd=r.get("side"), tip=tip, q=[])
        o["q"].append([int(t), a, b if b is not None else 0.0])
        n_rows += 1

n_out = 0
with open(OUT, "w") as w:
    for lg, o in legs.items():
        rr = res.get(o["tk"])
        if rr is None:
            continue
        o["q"].sort()
        o["y"] = 1 if rr == o["sd"] else 0
        w.write(json.dumps(o, separators=(",", ":")) + "\n")
        n_out += 1
print(json.dumps({"pre_tip_rows": n_rows, "legs_seen": len(legs), "settled_legs_written": n_out}))
