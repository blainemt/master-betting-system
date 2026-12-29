"""CLA-107: quote latency detail. Read-only. Run: python3 -I latency.py"""
import json, sys, collections, statistics as st
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-107_scripts")
import analyze as A

lat = []; best_lat = []; per_rfq_max = []; slow = []
for f in ("rfq_round1_results.json", "rfq_round2_results.json"):
    for r in json.load(open(A.GB + f)):
        t0 = A.ts(r.get("ts_pt")); qs = r.get("quotes") or []
        if not qs or t0 is None:
            continue
        rows = sorted((A.ts(x["created_ts"]) - t0, 1 - float(x["no_bid_dollars"]), x.get("creator_id", "")[:8]) for x in qs)
        first = rows[0][0]
        rel = [x[0] - first for x in rows]
        lat += [x[0] for x in rows]
        b = min(rows, key=lambda z: z[1])
        best_lat.append((b[0], b[0] - first))
        per_rfq_max.append(max(rel))
        if rows[0][0] > 10:
            slow.append((r.get("name"), round(rows[0][0], 1), len(rows)))
print("GB-145 quotes", len(lat), "latency from script stamp: p10 %.2f p50 %.2f p90 %.2f p99 %.2f" % (A.q(lat, 0.1), A.q(lat, 0.5), A.q(lat, 0.9), A.q(lat, 0.99)))
print("share <=5s %.3f <=6s %.3f <=6.5s %.3f <=8s %.3f" % tuple(sum(1 for x in lat if x <= c) / len(lat) for c in (5, 6, 6.5, 8)))
print("best quote: latency median %.2f max %.2f | delay after the first quote: median %.3f p90 %.3f max %.3f" % (st.median([b[0] for b in best_lat]), max(b[0] for b in best_lat), st.median([b[1] for b in best_lat]), A.q([b[1] for b in best_lat], 0.9), max(b[1] for b in best_lat)))
print("last quote arrives after the first by: median %.3f p90 %.3f max %.3f" % (st.median(per_rfq_max), A.q(per_rfq_max, 0.9), max(per_rfq_max)))
print("RFQs whose first quote came more than 10 s after the script stamp:", slow)

n_lists = 0; upd = 0; nq = 0; spread = []; first_best = 0
for l in open(A.REQ):
    try:
        d = json.loads(l)
    except Exception:
        continue
    qs = d.get("quotes")
    if not isinstance(qs, list) or not qs or not isinstance(qs[0], dict) or not qs[0].get("created_ts"):
        continue
    rows = []
    for x in qs:
        c = A.ts(x.get("created_ts")); u = A.ts(x.get("updated_ts"))
        if c is None or not x.get("no_bid_dollars"):
            continue
        nq += 1
        if u is not None and abs(u - c) > 0.001:
            upd += 1
        rows.append((c, 1 - float(x["no_bid_dollars"])))
    if len(rows) >= 2:
        n_lists += 1
        rows.sort()
        spread.append(rows[-1][0] - rows[0][0])
        if min(rows, key=lambda z: z[1])[0] == rows[0][0]:
            first_best += 1
print("requote-log quote lists with timestamps:", n_lists, "quotes", nq, "revised (updated_ts != created_ts)", upd)
if spread:
    print("first-to-last quote creation spread: median %.2f s p90 %.2f max %.2f | first-in-time was best on %d of %d" % (st.median(spread), A.q(spread, 0.9), max(spread), first_best, n_lists))
