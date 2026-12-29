#!/usr/bin/env python3
import collections,hashlib,json,math
from pathlib import Path
import numpy as np
from scipy.stats import ttest_1samp
P=Path(__file__).resolve().parent
out=json.loads((P/'results.json').read_text());source125=(P.parent/'round_125/results.json').read_bytes();source124=(P.parent/'round_124/results.json').read_bytes()
assert hashlib.sha256(source125).hexdigest()==out['source_125_sha256']
assert hashlib.sha256(source124).hexdigest()==out['source_124_sha256']
a={r['event']:r for r in json.loads(source125)['rows']};b={r['event']:r for r in json.loads(source124)['rows']}
receipts=[json.loads(x) for x in (P/'receipts.jsonl').read_text().splitlines()];rs={(x['event'],x['ticker']):x for x in receipts};assert len(rs)==len(receipts)==out['requests']
checks=3
fee=lambda p:p+0.07*p*(1-p)
def price(c,yes):return c['yes_ask']['close'] if yes else 1-c['yes_bid']['close']
for x in out['records']:
    r=a[x['event']]; meta=b[x['event']];cs=r['candles'];nxt=[rs[(x['event'],t)]['candle'] for t in (meta['ticker'],meta['opposing_ticker'])];yes=(True,False) if x['direction']=='A_wins' else (False,True)
    p=[price(c,y) for c,y in zip(cs,yes)];q=[price(c,y) for c,y in zip(nxt,yes)];i=0 if fee(p[0])<=fee(p[1])+1e-12 else 1;j=1-i
    assert x['date']==r['date']==meta['date'] and x['selected']==i
    assert all(c['end']==cs[0]['end']+60 for c in nxt)
    for u,v in zip(p,x['first_prices']):assert abs(u-v)<1e-12
    for u,v in zip(q,x['next_prices']):assert abs(u-v)<1e-12
    assert abs(x['first_saving']-(fee(p[j])-fee(p[i])))<1e-12
    assert abs(x['saving']-(fee(q[j])-fee(q[i])))<1e-12
    if q[i]+.01<1:assert abs(x['stress_saving']-(fee(q[j])-fee(q[i]+.01)))<1e-12
    else:assert x['stress_saving'] is None
    checks+=8
for cell in out['cells']:
    rows=[r for r in out['records'] if r['period']==cell['period'] and r['direction']==cell['direction']];n=len(rows);dates=sorted(set(r['date'] for r in rows));assert n==cell['n'] and len(dates)==cell['dates']
    if not n:continue
    x=np.array([r['saving'] for r in rows]);assert abs(x.mean()-cell['mean'])<1e-12
    assert [sum(x>1e-12),sum(abs(x)<=1e-12),sum(x< -1e-12)]==[cell['positive'],cell['zero'],cell['negative']]
    st=[r['stress_saving'] for r in rows if r['stress_saving'] is not None];assert len(st)==cell['stress_n'] and n-len(st)==cell['stress_excluded']
    if st:assert abs(np.mean(st)-cell['stress_mean'])<1e-12
    dm=np.array([np.mean([r['saving'] for r in rows if r['date']==d]) for d in dates])
    if cell['p'] is not None:assert abs(ttest_1samp(dm,0).pvalue-cell['p'])<1e-12
    checks+=6
ps=[c['p'] if c['p'] is not None else 1 for c in out['cells']];m=len(ps)
for factor,key in [(1,'bh_q'),(sum(1/i for i in range(1,m+1)),'by_q')]:
    order=sorted(range(m),key=lambda i:ps[i]);expected=[0]*m;prev=1
    for j in range(m-1,-1,-1):
        i=order[j];prev=min(prev,factor*m*ps[i]/(j+1));expected[i]=prev
    for c,e in zip(out['cells'],expected):assert abs(c[key]-e)<1e-12;checks+=1
result={'checks_passed':checks,'records_checked':len(out['records']),'receipts_checked':len(receipts),'limits':'Checks arithmetic and source joins only; does not authenticate venue, simultaneous size, settlement, bootstrap coverage or true execution.'}
(P/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
