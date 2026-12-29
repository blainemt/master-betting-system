"""CLA-411 p01: inventory of NFL/NCAAF passed winners and per-leg grades in ledgers (read-only)."""
import json, collections

ROOT = "/workspace/master-betting/"
c = collections.Counter()
ex = None
for line in open(ROOT + "research/loss_autopsy/counterfactuals_all.jsonl"):
    r = json.loads(line)
    if r["type"] == "passed_winner":
        c[(r.get("sport"), (r.get("date") or "")[:7])] += 1
        if r.get("sport") == "nfl" and ex is None:
            ex = r
print(sorted(c.items()))
print(json.dumps(ex)[:1500] if ex else None)

cnt = collections.Counter()
exl = None
for line in open(ROOT + "data/real_kalshi_combos.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    for fld in ("leg_grades", "legs"):
        L = r.get(fld)
        if not isinstance(L, list):
            continue
        for g in L:
            if isinstance(g, dict):
                t = g.get("ticker") or g.get("market_ticker") or ""
            else:
                t = str(g)
            if "KXNFL" in t or "KXNCAAF" in t:
                graded = isinstance(g, dict) and any(k in g for k in ("result", "outcome", "hit"))
                cnt[(fld, t.split("-")[0], graded)] += 1
                if exl is None and isinstance(g, dict) and graded:
                    meta = dict((k, r.get(k)) for k in ("slate_date", "placed_at", "ts_pt", "graded_at", "tag", "ticket_result", "won"))
                    exl = (fld, g, meta)
for k, v in sorted(cnt.items(), key=lambda x: -x[1])[:40]:
    print(k, v)
print(json.dumps(exl, default=str)[:1500])
