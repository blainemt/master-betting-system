"""CLA-180 P0b: how are Dec 26 tickets recorded in the combo ledger? (read-only)"""
import json
import collections

rows = []
for l in open('data/real_kalshi_combos.jsonl'):
    if '26DEC26' not in l and '2026-12-26' not in l:
        continue
    try:
        rows.append(json.loads(l))
    except Exception:
        pass
print('rows mentioning Dec 26:', len(rows))
by = collections.defaultdict(list)
for r in rows:
    by[str(r.get('event')) + '|' + str(r.get('mode'))].append(r)
for k, v in by.items():
    keys = collections.Counter()
    for r in v:
        keys.update(r.keys())
    print('==', k, len(v))
    print('   keys:', [kk for kk, _ in keys.most_common(60)])
    r = v[0]
    print('   sample:', dict((kk, str(vv)[:110]) for kk, vv in r.items() if kk not in ('legs', 'leg_grades', 'missed_legs_final', 'missed_legs')))
    for lk in ('legs', 'leg_grades'):
        if isinstance(r.get(lk), list) and r[lk]:
            print('   ', lk, len(r[lk]), str(r[lk][0])[:400])

# lead_h sanity in legs_all
la = [json.loads(l) for l in open('research/loss_autopsy/legs_all.jsonl')]
vals = sorted(r['lead_h'] for r in la if r.get('lead_h') is not None)
n = len(vals)
print('lead_h n', n, 'min', vals[0], 'p10', vals[n // 10], 'p25', vals[n // 4], 'med', vals[n // 2], 'p75', vals[3 * n // 4], 'p90', vals[9 * n // 10], 'max', vals[-1])
print('neg lead', sum(1 for v in vals if v < 0), 'live rows', sum(1 for r in la if r.get('live_state_reason')))
print('live rows with lead', [(r['lead_h'], r['placed'], r['ticker']) for r in la if r.get('live_state_reason')][:6])
nol = collections.Counter((r['sport'], r['slate_date']) for r in la if r.get('lead_h') is None)
print('no-lead by sport', collections.Counter(r['sport'] for r in la if r.get('lead_h') is None))
print('no-lead by date', sorted(collections.Counter(r['slate_date'] for r in la if r.get('lead_h') is None).items()))
print('slates', sorted(collections.Counter(r['slate_date'] for r in la).items()))
print('placed hour (PT) hist', sorted(collections.Counter(r['placed'][11:13] for r in la).items()))
print('markets', collections.Counter(r['market'] for r in la).most_common(60))
print('spread known', sum(1 for r in la if r.get('spread') is not None))
