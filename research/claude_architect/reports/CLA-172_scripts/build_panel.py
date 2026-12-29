#!/usr/bin/env python3
"""CLA-172: build last-pre-tip leg panel from the forward tracker (read-only inputs).
Inputs : research/forward_tracker/log.jsonl, results.jsonl   (JSONL, no database)
Output : research/claude_architect/reports/CLA-172_scripts/panel.jsonl
One row per leg = last snapshot logged strictly before tip, joined to Kalshi settled result.
Ungraded legs are kept with y = null so that count features see the whole quoted universe.
"""
import json, collections
from datetime import datetime
ROOT = "/workspace/master-betting/"
LOG = ROOT + "research/forward_tracker/log.jsonl"
RES = ROOT + "research/forward_tracker/results.jsonl"
OUT = ROOT + "research/claude_architect/reports/CLA-172_scripts/panel.jsonl"

res = {}
with open(RES) as f:
    for line in f:
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("result") in ("yes", "no"):
            res[r["ticker"]] = r["result"]

last = {}
nrows = 0; bad = 0; seed = 0; posttip = 0
keys = collections.Counter()
with open(LOG) as f:
    for line in f:
        try:
            r = json.loads(line)
        except Exception:
            bad += 1; continue
        nrows += 1
        if nrows % 5000 == 0:
            keys.update(r.keys())
        if str(r.get("src", "")).startswith("import"):
            seed += 1; continue
        try:
            t = datetime.fromisoformat(r["logged_at"]); tip = datetime.fromisoformat(r["tip"])
        except Exception:
            bad += 1; continue
        if t >= tip:
            posttip += 1; continue
        k = r["leg"]
        cur = last.get(k)
        if cur is None or t > cur[0]:
            last[k] = (t, tip, r)
n = 0; ng = 0
with open(OUT, "w") as o:
    for k, (t, tip, r) in last.items():
        n += 1
        res_y = res.get(r["ticker"])
        y = None if res_y is None else (1 if res_y == r.get("side") else 0)
        if y is not None:
            ng += 1
        row = dict(l=k, tk=r["ticker"], sp=r.get("sport"), mk=r.get("market"), sd=r.get("side"),
                   th=r.get("threshold"), pl=r.get("player"), tm=r.get("team"), g=str(r.get("game_id")),
                   ev=r.get("event"), d=tip.strftime("%Y-%m-%d"), tip=r["tip"], t=r["logged_at"],
                   lead=int((tip - t).total_seconds() // 60), a=r.get("ask"), b=r.get("bid"),
                   mp=r.get("model_p"), cp=r.get("cal_p"), y=y)
        o.write(json.dumps(row) + "\n")
print(json.dumps(dict(rows=nrows, bad=bad, seed=seed, posttip=posttip, legs=n, graded=ng)))
print("sampled keys:", dict(keys))
