"""CLA-787: schema of real_kalshi_combos.jsonl (keys/event counts only) and NCAAB ticker forms in st635."""
import json, collections, re
R = "/workspace/master-betting/research/claude_architect/reports"
ev = collections.Counter(); keys = collections.defaultdict(collections.Counter)
legkeys = collections.Counter(); ex = {}
with open("/workspace/master-betting/data/real_kalshi_combos.jsonl") as f:
    for l in f:
        try: r = json.loads(l)
        except Exception: continue
        e = r.get("event"); ev[e] += 1; keys[e].update(r.keys())
        if e not in ex: ex[e] = {k: (type(v).__name__) for k, v in r.items()}
        for lk in ("leg_grades", "legs"):
            if isinstance(r.get(lk), list) and r[lk] and isinstance(r[lk][0], dict):
                legkeys.update((lk + "." + k) for k in r[lk][0].keys())
print(ev)
for e, c in keys.items(): print(e, dict(c))
print(legkeys)
pref = collections.Counter()
with open(R + "/CLA-635_scripts/st635.jsonl") as f:
    for l in f:
        r = json.loads(l)
        if r["s"] == "ncaab": pref[(r["m"], r["l"].split("-")[0], r["sd"])] += 1
print(pref)
n = 0
with open(R + "/CLA-635_scripts/st635.jsonl") as f:
    for l in f:
        r = json.loads(l)
        if r["s"] == "ncaab" and r["m"] != "moneyline" and n < 8 and r["d"] == "2026-12-05":
            print(r["l"], r["lm"], r["y"]); n += 1
