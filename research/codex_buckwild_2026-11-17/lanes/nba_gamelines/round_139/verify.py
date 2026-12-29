#!/usr/bin/env python3
"""Independently recompute saved-row arithmetic, chronology and custody only."""
import collections, datetime as dt, hashlib, json, math
from pathlib import Path
P=Path(__file__).resolve().parent
raw=(P/'cohort.json').read_bytes(); d=json.loads(raw)
assert d['protocol_sha256']==hashlib.sha256((P/'PREREG.md').read_bytes()).hexdigest()
assert d['code_sha256']==hashlib.sha256((P/'capture.py').read_bytes()).hexdigest()
assert d['error'] is None and d['complete_pagination']
cut=dt.datetime.fromisoformat(d['cutoff']); prev={'20261201':'20261130','20261202':'20261201','20261203':'20261202'}
rows=d['selected']; tickers=set(); sums=collections.Counter()
for r in rows:
    ticker=r['market']['ticker']; assert ticker not in tickers; tickers.add(ticker)
    e=next(e for e in d['schedule'][r['date']] if e['id']==r['game_id'])
    before={team for game in d['schedule'][prev[r['date']]] for team in game['teams']}
    x=sum(t in before for t in e['teams']); assert x==r['short_rest_count'] and x in (1,2)
    assert e['state']=='pre' and (dt.datetime.fromisoformat(e['start'])-cut).total_seconds()>=95*60
    m=r['market']; b=float(m['yes_bid_dollars']); a=float(m['yes_ask_dollars']); n=float(m['no_ask_dollars'])
    assert r['no_ask_source']=='native' and 0<b<=a<1 and 0<n<1
    mid=(a+b)/2
    for c in (-.08,.08):
        y=1/(1+math.exp(-(math.log(mid/(1-mid))+c*x)))
        for side,p,ask in [('YES',y,a),('NO',1-y,n)]:
            key=f'{c:+.2f}_{side}'; z=r['scenarios'][key]
            edge=p-ask-.07*ask*(1-ask); stress=ask+.01
            assert abs(z['probability']-p)<1e-12 and abs(z['edge']-edge)<1e-12
            assert z['screen']==(edge>0)
            if stress<1: assert abs(z['stress_edge']-(p-stress-.07*stress*(1-stress)))<1e-12
            else: assert z['stress_edge'] is None
            sums[key+'_screens']+=int(edge>0)
            sums[key+'_stress_screens']+=int(z['stress_edge'] is not None and z['stress_edge']>0)
assert len(rows)==d['counts']['eligible_rungs']
assert len({r['game_id'] for r in rows})==d['counts']['eligible_games']
result={'cohort_sha256':hashlib.sha256(raw).hexdigest(),'rows':len(rows),'games':len({r['game_id'] for r in rows}),
        'screens':dict(sums),'checks':'PASS','limits':'Saved-row arithmetic and custody only; not exhaustive selection, execution, quote freshness, settlement or source authentication.'}
out=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
with (P/'verification.json').open('xb') as f:f.write(out)
print(json.dumps(result,sort_keys=True))
