"""CLA-322 p0: schema inspection of reusable extracts (read-only; no databases)."""
import json, collections
R = "/workspace/master-betting/research/claude_architect/reports/"
c = collections.Counter()
for l in open(R + "CLA-227_scripts/wf_legs.jsonl"):
    r = json.loads(l)
    c[(r["c"], r["mk"])] += 1
print(sorted(c.items()))
c = collections.Counter()
ks = set()
rows = [json.loads(l) for l in open(R + "CLA-315_scripts/nfl_graded_legs.jsonl")]
for r in rows:
    c[(r["fam"], r["ser"], r["side"])] += 1
    ks |= set(r)
print(sorted(c.items()))
print(ks)
print([r for r in rows if r["fam"] != "qb"][:2])
k = collections.Counter()
mx = 0
first_slate = None
for l in open(R + "CLA-227_scripts/stage_b_asof.jsonl"):
    r = json.loads(l)
    k[(r["kind"], r.get("s"))] += 1
    if r["kind"] == "slate" and first_slate is None:
        first_slate = r
    if r["kind"] == "hist" and r["s"] == 2026:
        mx = max(mx, r["w"])
print(sorted(k.items(), key=str))
print(json.dumps(first_slate)[:900])
print("max hist week 2026", mx)
f = "/workspace/master-betting/data/real_bets/2026-12-27_D27_PROT_A_100X.json"
d = json.load(open(f))
print(type(d), list(d.keys())[:40] if isinstance(d, dict) else len(d))
if isinstance(d, dict):
    for kk, v in d.items():
        if isinstance(v, list) and v and isinstance(v[0], dict):
            print("LIST", kk, len(v), list(v[0].keys())[:40])
            for kk2, v2 in v[0].items():
                if isinstance(v2, list) and v2 and isinstance(v2[0], dict):
                    print("  SUBLIST", kk2, len(v2), json.dumps(v2[0])[:700])
        elif not isinstance(v, (list, dict)):
            print("  ", kk, str(v)[:80])
p = json.load(open("/workspace/master-betting/data/prewarm_pool/pool_20261227T0805.json"))
print(type(p), list(p.keys())[:20] if isinstance(p, dict) else len(p))
legs = p["legs"] if isinstance(p, dict) and "legs" in p else p
if isinstance(legs, list):
    nfl = [x for x in legs if "NFL" in str(x.get("ticker", ""))]
    print(len(legs), len(nfl))
    rec = [x for x in nfl if "REC" in x.get("ticker", "")]
    print(len(rec), json.dumps(rec[0])[:900] if rec else None)
