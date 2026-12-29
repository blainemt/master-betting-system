"""CLA-649 P3: forward check of pool source-status fields on the Dec 26 slate (the last unsealed slate).

Read-only. Only lines that contain the ticker token 26DEC26 are parsed from the outcome files,
so no result for a Dec 27+ game is opened (holdout lock).
Outcome sources, in priority order:
  1. data/real_kalshi_combos.jsonl leg_grades legs (exact market, PROT included; hit/miss/void)
  2. research/forward_tracker/results.jsonl (market result; *PROT tickers mapped to the standard
     series with the same suffix; PROT protected exits are therefore graded as the standard market)
Writes p3_dec26_legs.jsonl (one row per unique ticker:side, first and last pregame pool view).
"""
import json, os, re
from datetime import datetime

ROOT = "/workspace/master-betting"
S = os.path.join(ROOT, "research/claude_architect/reports/CLA-649_scripts")

exact = {}
with open(os.path.join(ROOT, "data/real_kalshi_combos.jsonl")) as f:
    for line in f:
        if "26DEC26" not in line or '"leg_grades"' not in line:
            continue
        r = json.loads(line)
        if r.get("row_type") != "leg_grades":
            continue
        for l in r.get("legs") or []:
            t = l.get("market_ticker") or ""
            if "-26DEC26" not in t:
                continue
            exact["%s:%s" % (t, l.get("side"))] = l.get("outcome")

mres = {}
with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as f:
    for line in f:
        if "26DEC26" not in line:
            continue
        r = json.loads(line)
        t = r.get("ticker") or ""
        if "-26DEC26" in t and r.get("result") in ("yes", "no"):
            mres[t] = r["result"]

legs = {}
for line in open(os.path.join(S, "p1_pool_legs.jsonl")):
    r = json.loads(line)
    if "-26DEC26" not in (r["t"] or ""):
        continue
    k = "%s:%s" % (r["t"], r["sd"])
    legs.setdefault(k, []).append(r)

out = []
for k, rows in legs.items():
    rows.sort(key=lambda x: x["run"])
    pre = [x for x in rows if x["ph"] == "pregame"]
    first = rows[0]
    lastpre = pre[-1] if pre else None
    t, sd = k.rsplit(":", 1)
    oc, src = exact.get(k), "leg_grades"
    if oc is None:
        std = re.sub(r"^([A-Z0-9]+?)PROT-", r"\1-", t)
        res = mres.get(std)
        src = "tracker_std" if std != t else "tracker"
        if res is not None:
            oc = "hit" if res == sd else "miss"
    out.append({
        "k": k, "sport": first["sport"], "kind": first["kind"], "lt": first["lt"], "player": first["player"],
        "n_views": len(rows), "first_phase": first["ph"], "any_live_view": any(x["ph"] == "live" for x in rows),
        "f": {x: first[x] for x in ("run", "ask", "bid", "w", "mp", "shp", "sha", "shs", "bp", "inj", "min_to_start")},
        "lp": ({x: lastpre[x] for x in ("run", "ask", "bid", "w", "mp", "shp", "sha", "shs", "bp", "inj", "min_to_start")}
               if lastpre else None),
        "live_last": ({x: rows[-1][x] for x in ("run", "ask", "min_to_start")} if rows[-1]["ph"] == "live" else None),
        "oc": oc, "oc_src": src if oc else None,
    })
with open(os.path.join(S, "p3_dec26_legs.jsonl"), "w") as f:
    for r in out:
        f.write(json.dumps(r) + "\n")
print(len(out), "unique Dec 26 pool legs;", sum(1 for r in out if r["oc"]), "graded;",
      sum(1 for r in out if r["oc"] == "void"), "void")
