"""CLA-671 s5: gate-input coverage on the current prewarm pool (prices/metadata only; no results).

Reads data/prewarm_pool/latest_pool.json (a single named JSON file; no directory scan).
Reports, per sport: legs, phase values, start-time field presence, sharp_p presence, sharp_age_min distribution,
injury_status None share for player props, best_p presence.
"""
import json, os, collections, statistics, datetime as dt

P = "/workspace/master-betting/data/prewarm_pool/latest_pool.json"
st = os.stat(P)
d = json.load(open(P))
legs = d.get("legs") if isinstance(d, dict) else d
meta = {k: v for k, v in d.items() if k != "legs" and not isinstance(v, (list, dict))} if isinstance(d, dict) else {}
print("file mtime", dt.datetime.fromtimestamp(st.st_mtime).isoformat(), "legs", len(legs))
print("meta", {k: meta[k] for k in list(meta)[:15]})
keys = collections.Counter()
for l in legs:
    keys.update(l.keys())
print("keys", sorted(keys))
by = collections.defaultdict(list)
for l in legs:
    by[str(l.get("sport"))].append(l)
for sp, L in sorted(by.items()):
    ph = collections.Counter(str(l.get("phase")) for l in L)
    sh = sum(1 for l in L if l.get("sharp_p") is not None)
    ages = [l["sharp_age_min"] for l in L if isinstance(l.get("sharp_age_min"), (int, float))]
    props = [l for l in L if "player" in str(l.get("market") or l.get("kind") or "").lower() or l.get("player")]
    inj_none = sum(1 for l in props if l.get("injury_status") in (None, ""))
    start = sum(1 for l in L if l.get("start_utc") or l.get("start_time") or l.get("commence_time"))
    srcs = collections.Counter(str(l.get("sharp_source")) for l in L if l.get("sharp_p") is not None)
    print(sp, "n", len(L), "phase", dict(ph), "start_field", start, "sharp_p", sh,
          "sharp_age_min med/max", (statistics.median(ages) if ages else None), (max(ages) if ages else None),
          "props", len(props), "inj_none", inj_none, "best_p", sum(1 for l in L if l.get("best_p") is not None))
    print("   sharp sources", srcs.most_common(6))
