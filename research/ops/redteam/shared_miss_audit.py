"""Shared-leg (correlation) audit on graded real tickets: how many lost tickets died on a leg that also
killed other tickets the same slate. Latest leg_grades row per ticket. Usage: shared_miss_audit.py [since]"""
import json, collections, re, sys
since = sys.argv[1] if len(sys.argv) > 1 else "2026-12-27"
MON = {"JAN":1,"FEB":2,"MAR":3,"APR":4,"MAY":5,"JUN":6,"JUL":7,"AUG":8,"SEP":9,"OCT":10,"NOV":11,"DEC":12}
def date_of(t):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", t)
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}" if m else ""
rows = [json.loads(l) for l in open("research/ops/redteam/leg_grades_latest.jsonl")]
tickets = []
for r in rows:
    ds = collections.Counter(date_of(L["market_ticker"]) for L in r["legs"])
    d = ds.most_common(1)[0][0] if ds else ""
    if d < since: continue
    tickets.append((d, r))
by_day = collections.defaultdict(list)
for d, r in tickets:
    by_day[d].append(r)
for d in sorted(by_day):
    ts = by_day[d]
    lost = [r for r in ts if r.get("ticket_result") == "no"]
    won = [r for r in ts if r.get("ticket_result") == "yes"]
    miss_count = collections.Counter()
    for r in lost:
        for L in r["legs"]:
            if L["outcome"] == "miss":
                miss_count[(L["market_ticker"], L["side"])] += 1
    # lost tickets whose every missed leg is shared with >=1 other lost ticket
    shared_only = 0
    for r in lost:
        ms = [(L["market_ticker"], L["side"]) for L in r["legs"] if L["outcome"] == "miss"]
        if ms and all(miss_count[m] >= 2 for m in ms):
            shared_only += 1
    distinct_miss = len(miss_count)
    top = miss_count.most_common(3)
    print(f"{d}: tickets={len(ts)} lost={len(lost)} won={len(won)} distinct_missed_legs={distinct_miss} "
          f"lost_tickets_killed_only_by_shared_misses={shared_only} top_shared={[(k[0], k[1], v) for k, v in top]}")
# exposure: for each slate, max tickets containing one leg
print()
for d in sorted(by_day):
    cnt = collections.Counter()
    for r in by_day[d]:
        for L in r["legs"]:
            cnt[(L["market_ticker"], L["side"])] += 1
    n = len(by_day[d])
    top = cnt.most_common(1)[0]
    ge_half = sum(1 for v in cnt.values() if v >= n / 2)
    print(f"{d}: tickets={n} distinct_legs={len(cnt)} most_reused_leg={top[0]} on {top[1]} tickets; legs on >=half of tickets: {ge_half}")
