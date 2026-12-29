#!/usr/bin/env python3
"""Independent as-of join verification for midpoint decisions and summary counts."""
from pathlib import Path
from datetime import datetime, timezone
import json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
D=Path(__file__).resolve().parent
j=json.loads((D/'results.json').read_text())
lo=datetime(2026,11,17,8,tzinfo=timezone.utc);hi=datetime(2026,11,20,8,tzinfo=timezone.utc)
q=pq.read_table(D.parent/'round_1/discovery_quotes.parquet',columns=['id','ticker','time','tip','yes_bid','yes_ask','yes_ask_size'],filters=[('tip','>=',lo),('tip','<',hi)]).to_pandas()
q=q.sort_values(['ticker','time','id']).drop_duplicates(['ticker','time'],keep='last')
q['time']=pd.to_datetime(q.time,utc=True).dt.as_unit('ns');q['tip']=pd.to_datetime(q.tip,utc=True).dt.as_unit('ns')
x=pd.read_csv(D.parent/'round_14/discovery_slice.csv.gz')
x=x[x.date.isin(['2026-11-17','2026-11-18','2026-11-19'])&x.side.eq('yes')&x.rule.eq('mid')].copy()
tips=q.groupby('ticker').tip.agg(['first','nunique']);x=x.join(tips,on='ticker');assert (x['nunique']==1).all()
x['target']=x['first']-pd.to_timedelta(x.horizon.map({'6h':360,'2h':120,'60m':60,'15m':15}),unit='m')
qs=q.sort_values('time')
a=pd.merge_asof(x.sort_values('target'),qs[['ticker','time','yes_bid','yes_ask']].rename(columns={'time':'before','yes_bid':'bid0','yes_ask':'ask0'}),left_on='target',right_on='before',by='ticker',direction='backward')
a=pd.merge_asof(a.sort_values('target'),qs[['ticker','time','yes_ask','yes_ask_size']].rename(columns={'time':'after','yes_ask':'ask1','yes_ask_size':'depth1'}),left_on='target',right_on='after',by='ticker',direction='forward',allow_exact_matches=False)
assert ((a.target-a.before).dt.total_seconds().between(0,1800)).all()
assert np.allclose((a.bid0+a.ask0)/2,a.mid,atol=1e-8) and np.allclose(a.ask0,a.ask,atol=1e-8)
a['valid']=(a.after.notna()&(a.after<a['first']-pd.Timedelta(seconds=60))&((a.after-a.target).dt.total_seconds()<=900)&a.ask1.between(0,1)&(a.depth1>0))
checks=[]
for h in ('6h','2h','60m','15m'):
    w=a[a.horizon.eq(h)];c=w[w.valid];want=next(r for r in j['horizons'] if r['horizon']==h);cell=next(r for r in j['cells'] if r['horizon']==h and r['rule']=='mid')
    drift=(c.ask1-c.ask0)*100
    result={'horizon':h,'n':len(w),'comparable':len(c),'rising':int((drift>1e-8).sum()),'falling':int((drift< -1e-8).sum()),'unchanged':int((drift.abs()<=1e-8).sum()),'base_later_marketable':int((c.price>=c.ask1-1e-9).sum()),'stress_later_marketable':int((c.price+.01>=c.ask1-1e-9).sum()),'stress_initial_marketable':int((w.price+.01>=w.ask0-1e-9).sum())}
    assert result['n']==want['n'] and result['comparable']==want['comparable']
    if len(c): assert all(result[k]==want[k] for k in ('rising','falling','unchanged'))
    assert result['base_later_marketable']==cell['base']['later_marketable'] and result['stress_later_marketable']==cell['stress']['later_marketable'] and result['stress_initial_marketable']==cell['stress']['initial_marketable']
    checks.append(result)
out={'method':'independent pandas as-of joins, midpoint rule only','passed':True,'checks':checks,'limitations':'same inputs; no external timestamp, tip, quote, queue, settlement, fee or other rule authentication'}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
