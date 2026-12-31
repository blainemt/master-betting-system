"""Calibration of graded real-ticket legs by band, distinct (market_ticker, side), latest leg_grades row per ticket.
Input: research/ops/redteam/leg_grades_latest.jsonl (from extract_leg_grades.py). Wilson 95% CI on realized rate."""
import json, collections, re, math, sys
rows = [json.loads(l) for l in open("research/ops/redteam/leg_grades_latest.jsonl")]
MON = {"JAN":1,"FEB":2,"MAR":3,"APR":4,"MAY":5,"JUN":6,"JUL":7,"AUG":8,"SEP":9,"OCT":10,"NOV":11,"DEC":12}
def date_of(t):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", t)
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}" if m else ""
def wilson(h, n, z=1.96):
    if n == 0: return (float('nan'), float('nan'))
    p = h / n; d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d; w = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return c - w, c + w
legs = {}
for r in rows:
    for L in r["legs"]:
        legs.setdefault((L["market_ticker"], L["side"]), L)
since = sys.argv[1] if len(sys.argv) > 1 else "2026-12-23"
for field in ["model_p", "p_cal", "side_ask"]:
    for label, lo_date in [("all", ""), (f">={since}", since)]:
        agg = collections.defaultdict(lambda: [0, 0, 0.0])
        for k, L in legs.items():
            if L["outcome"] not in ("hit", "miss"): continue
            if date_of(k[0]) < lo_date: continue
            p = L.get(field)
            if p is None: continue
            for lo, hi in [(0.85, 0.90), (0.90, 0.95), (0.85, 0.95)]:
                if lo <= p < hi:
                    a = agg[(lo, hi)]; a[0] += L["outcome"] == "hit"; a[1] += 1; a[2] += p
        print(f"== {field} {label}")
        for (lo, hi), (h, n, s) in sorted(agg.items()):
            cl, ch = wilson(h, n)
            flag = " OVERCONFIDENT (pred > CI high)" if s/n > ch else ""
            print(f"  {lo:.2f}-{hi:.2f}: n={n} hit={h} realized={h/n:.3f} CI95=[{cl:.3f},{ch:.3f}] mean_pred={s/n:.3f} gap={h/n - s/n:+.3f}{flag}")
# by sport for model_p 0.85-0.95 since date
agg = collections.defaultdict(lambda: [0, 0, 0.0])
for k, L in legs.items():
    if L["outcome"] not in ("hit", "miss") or date_of(k[0]) < since: continue
    p = L.get("model_p")
    if p is None or not 0.85 <= p < 0.95: continue
    s = (L.get("sport") or L.get("sport_from_series") or "?").upper()
    a = agg[s]; a[0] += L["outcome"] == "hit"; a[1] += 1; a[2] += p
print(f"== model_p 0.85-0.95 by sport, >={since}")
for s, (h, n, sp) in sorted(agg.items(), key=lambda x: -x[1][1]):
    cl, ch = wilson(h, n)
    print(f"  {s}: n={n} hit={h} realized={h/n:.3f} CI95=[{cl:.3f},{ch:.3f}] mean_pred={sp/n:.3f} gap={h/n - sp/n:+.3f}")
