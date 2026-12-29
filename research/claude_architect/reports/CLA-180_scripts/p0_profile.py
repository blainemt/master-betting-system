"""CLA-180 P0: profile the placed-leg ledger and the combo ledger (read-only)."""
import json
import collections

R = 'research/loss_autopsy/legs_all.jsonl'
rows = [json.loads(l) for l in open(R)]
print('legs_all rows', len(rows))
c = collections.Counter()
for r in rows:
    c['placed' if r.get('placed') else 'noplaced'] += 1
    c['event_id' if r.get('event_id') else 'noevent'] += 1
    c['lead_h' if r.get('lead_h') is not None else 'nolead'] += 1
    c['live:' + str(r.get('live_state_reason'))[:40]] += 1
    c['res:' + str(r.get('result'))] += 1
    c['ko:' + str(r.get('kalshi_outcome'))] += 1
    c['sport:' + str(r.get('sport'))] += 1
for k, v in sorted(c.items(), key=lambda x: -x[1])[:60]:
    print('  ', k, v)
print('dates', min(r['slate_date'] for r in rows), max(r['slate_date'] for r in rows))

ev = collections.Counter()
n = 0
d26 = []
allkeys = collections.Counter()
for l in open('data/real_kalshi_combos.jsonl'):
    try:
        r = json.loads(l)
    except Exception:
        continue
    n += 1
    ev[str(r.get('event')) + '|' + str(r.get('mode'))] += 1
    pa = str(r.get('placed_at') or '')
    if pa.startswith('2026-12-26') or pa.startswith('2026-12-27'):
        d26.append(r)
        for k in r:
            allkeys[k] += 1
print(n)
for k, v in ev.most_common(25):
    print('  ', k, v)
print('placed dec26/27 rows', len(d26))
print(allkeys.most_common(80))
for r in d26[:2]:
    print(dict((k, str(v)[:140]) for k, v in r.items() if k not in ('legs', 'leg_grades')))
    if r.get('legs'):
        print('leg0', r['legs'][0])
