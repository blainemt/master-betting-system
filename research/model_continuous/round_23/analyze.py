#!/usr/bin/env python3
"""Reproduce the preregistered exposed diagnostic from frozen local extracts."""
import collections
import gzip
import hashlib
import json
import math
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
source = ROOT / 'research/model_continuous/round_18/results_refreshed.json'
quotes_path = ROOT / 'research/gameline_backfill_2026-11-28/quotes.json.gz'
data = json.loads(source.read_text())
rows = data['rows']
game = lambda t: re.match(r'^KXNHLPTS-(26NOV\d\d[A-Z]+)-', t).group(1)
assert len(rows) == 381 and len({(r['date'], r['ticker'], r['side']) for r in rows}) == len(rows)
assert all(r['side'] == 'no' and r['hit'] in (0, 1) and 0 < r['p'] < 1 and 0 < r['ask'] < 1 for r in rows)

def loss(p, y):
    return -y * math.log(p) - (1-y) * math.log1p(-p)

def aggregate(rs):
    n = len(rs)
    return {'n': n, 'games': len({game(r['ticker']) for r in rs}),
            'nights': len({r['date'] for r in rs}), 'wins': sum(r['hit'] for r in rs),
            'mean_p': sum(r['p'] for r in rs)/n, 'mean_ask': sum(r['ask'] for r in rs)/n,
            'hit_rate': sum(r['hit'] for r in rs)/n,
            'brier_delta': sum((r['p']-r['hit'])**2-(r['ask']-r['hit'])**2 for r in rs)/n,
            'll_delta': sum(loss(r['p'], r['hit'])-loss(r['ask'], r['hit']) for r in rs)/n}

def interval(rs, cluster):
    groups = collections.defaultdict(list)
    for r in rs:
        groups[cluster(r)].append(r)
    blocks = []
    for k in sorted(groups):
        a = aggregate(groups[k]); blocks.append((a['n'],a['n']*a['brier_delta'],a['n']*a['ll_delta']))
    rng = random.Random(23); b=[]; l=[]
    for _ in range(10000):
        draw = [blocks[rng.randrange(len(blocks))] for _ in blocks]
        n = sum(x[0] for x in draw)
        b.append(sum(x[1] for x in draw)/n); l.append(sum(x[2] for x in draw)/n)
    b.sort(); l.sort()
    return {'brier_ci': [b[249],b[9749]], 'll_ci': [l[249],l[9749]]}

def rho_for(rs):
    d = collections.defaultdict(list)
    for r in rs:
        p=r['p']; d[r['date']].append((r['hit']-p)/math.sqrt(p*(1-p)))
    numerator = sum(sum(z)**2-sum(x*x for x in z) for z in d.values())
    denominator = sum((len(z)-1)*sum(x*x for x in z) for z in d.values())
    return numerator/denominator

bydate = {}
for date in sorted({r['date'] for r in rows}):
    r = [x for x in rows if x['date']==date]
    bydate[date] = {**aggregate(r),**interval(r,lambda x: game(x['ticker']))}
overall = {**aggregate(rows),**interval(rows,lambda x:x['date'])}
rho = rho_for(rows)
groups = [[r for r in rows if r['date']==d] for d in sorted(bydate)]
rng = random.Random(23); rb=[]
for _ in range(10000):
    # Relabel duplicate resampled blocks: each draw is a separate night.
    drawn=[]
    for j in range(len(groups)):
        drawn.extend(dict(r,date=str(j)) for r in groups[rng.randrange(len(groups))])
    rb.append(rho_for(drawn))
rb.sort()
denom = len(rows)+rho*sum(len(g)*(len(g)-1) for g in groups)

# Only a per-leg observation or capture timestamp can anchor the matching rule.
# A ticket placement or game start is not an observation timestamp.
time_keys = ('observed_at','observation_time','quote_at','quote_time','quoted_at',
             'captured_at','capture_time','fetched_at','recorded_at','as_of','asof','timestamp')
timestamps=[]; match_key_counts=collections.Counter(); paths=set()
for r in rows:
    hits=[]
    for name in r['matched_files']:
        path=ROOT/name; paths.add(path); obj=json.loads(path.read_text())
        ls=obj if isinstance(obj,list) else obj.get('legs',[])
        for leg in ls:
            if not isinstance(leg,dict): continue
            if (leg.get('ticker') or leg.get('kalshi_ticker') or leg.get('market_ticker')) != r['ticker']: continue
            for key in time_keys:
                if leg.get(key): hits.append((name,key,leg[key]));match_key_counts[key]+=1
    timestamps.append(hits)
with gzip.open(quotes_path,'rt') as f: quotes=json.load(f)
valid=collections.defaultdict(list)
for q in quotes:
    if q.get('series')!='KXNHLTOTAL' or q.get('side')!='yes' or q.get('floor_strike')!=5.5: continue
    if not (0 < q.get('ask',0) < 1): continue
    if 'over 5.5' not in str(q.get('yes_sub_title','')).lower(): continue
    if 'more than 5.5' not in str(q.get('rules_primary','')).lower(): continue
    m=re.match(r'^KXNHLTOTAL-(26NOV\d\d[A-Z]+)-',q['ticker'])
    if m: valid[m.group(1)].append(q)
assert not any(timestamps), 'per-leg timestamps require implementing preregistered time matching'
unclocked=[r for r in rows if game(r['ticker']) in valid]

results={'input_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted({source,quotes_path,*paths})},
 'cohort':overall,'per_night':bydate,'live_flags':dict(collections.Counter(str(r.get('live')) for r in rows)),
 'dependence':{'rho':rho,'rho_ci':[rb[249],rb[9749]],'effective_size':len(rows)**2/denom if denom>0 else None,
               'night_sizes':[len(g) for g in groups]},
 'total':{'with_per_leg_observation_timestamp':sum(bool(x) for x in timestamps),'timestamp_key_counts':dict(match_key_counts),
          'legs_with_matching_over55_game_ignoring_observation_time':len(unclocked),
          'games_with_matching_over55_ignoring_observation_time':len({game(r['ticker']) for r in unclocked}),
          'paired_eligible_legs':0,'paired_eligible_games':0,'reason':'no matched per-leg observation timestamps; placement time cannot establish quote-before-observation'}}
(OUT/'results.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in results.items() if k!='input_sha256'},indent=2))
