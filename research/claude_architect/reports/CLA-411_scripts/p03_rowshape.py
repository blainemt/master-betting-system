"""CLA-411 p03: shape of real_kalshi_combos rows that carry graded NFL legs (read-only)."""
import json, collections
ROOT = "/workspace/master-betting/"
shape = collections.Counter()
samples = {}
idc = collections.Counter()
for line in open(ROOT + "data/real_kalshi_combos.jsonl"):
    try:
        r = json.loads(line)
    except Exception:
        continue
    L = r.get("legs")
    if not isinstance(L, list):
        continue
    if not any(isinstance(g, dict) and "KXNFL" in (g.get("market_ticker") or g.get("ticker") or "") for g in L):
        continue
    k = (r.get("row_type"), r.get("source"), r.get("is_correction"))
    shape[k] += 1
    if k not in samples:
        samples[k] = dict((kk, (str(v)[:120] if kk != "legs" else len(v))) for kk, v in r.items())
    idc[(r.get("ticker") or "")[:12]] += 1
for k, v in shape.most_common():
    print(v, k)
for k, s in samples.items():
    print("----", k)
    print(json.dumps(s)[:1800])
print(idc.most_common(5))
