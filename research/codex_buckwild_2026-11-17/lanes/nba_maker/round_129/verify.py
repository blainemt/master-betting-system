#!/usr/bin/env python3
"""Independently check initial ages and observed crossing counts, not outcomes."""
from pathlib import Path
from datetime import datetime, timezone
import json
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
D=Path(__file__).resolve().parent
q=pq.read_table(D.parent/'round_1/discovery_quotes.parquet',columns=['id','ticker','time','tip','yes_ask','yes_ask_size'],filters=[('tip','>=',datetime(2026,11,17,8,tzinfo=timezone.utc)),('tip','<',datetime(2026,11,20,8,tzinfo=timezone.utc))]).to_pandas().sort_values(['ticker','time','id']).drop_duplicates(['ticker','time'],keep='last')
x=pd.read_csv(D.parent/'round_14/discovery_slice.csv.gz');x=x[x.date.isin(['2026-11-17','2026-11-18','2026-11-19'])&x.side.eq('yes')]
H={'6h':360,'2h':120,'60m':60,'15m':15}; out=[]
for ticker, group in x.groupby('ticker',sort=False):
 g=q[q.ticker.eq(ticker)]
 if g.empty:raise ValueError(ticker)
 times=list(g.time);tip=g.tip.iloc[0]; ask=g.yes_ask.to_numpy();size=g.yes_ask_size.to_numpy()
 for v in group.itertuples(index=False):
  target=tip-pd.Timedelta(minutes=H[v.horizon]);before=[i for i,t in enumerate(times) if t<=target]
  if not before:raise AssertionError('missing initial')
  i=before[-1];age=(target-times[i]).total_seconds();
  crossing=any(target<t<tip and pd.notna(sz) and sz>0 and float(a)<float(v.price)-1e-9 for t,a,sz in zip(times[i+1:],ask[i+1:],size[i+1:]))
  out.append((age,crossing,v.horizon))
a=np.array([v[0] for v in out]); cross=sum(v[1] for v in out); source=json.loads((D/'results.json').read_text())
assert len(a)==source['matched']==14246 and cross==source['naive']==1029
assert int((a<=120).sum())==source['fresh_eligible']==0
result={'matched':len(a),'naive_crossings':cross,'fresh_le_120s':int((a<=120).sum()),'age_seconds_min':float(a.min()),'age_seconds_median':float(np.median(a)),'age_seconds_max':float(a.max()),'per_horizon':{h:{'n':sum(v[2]==h for v in out),'min_age_seconds':min((v[0] for v in out if v[2]==h),default=None),'naive_crossings':sum(v[1] for v in out if v[2]==h)} for h in H},'scope':'Independently verifies age and naive crossings only; not custody, queues, fees, settlement or strict-path classifier.'}
(D/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
