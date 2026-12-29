#!/usr/bin/env python3
"""Integrity checks for replay cutoffs, quote clocks, matching and scoring."""
import json,collections
from pathlib import Path
from datetime import datetime,timedelta
import pandas as pd
O=Path(__file__).resolve().parent
p=lambda x:datetime.fromisoformat(x.replace('Z','+00:00'))
g=json.loads((O/'distributions.json').read_text());ev=json.loads((O/'events.json').read_text());f=pd.read_parquet(O/'joined.parquet')
assert len(g)==len(ev)==len({r['gid'] for r in g})
for r in g:
 assert r['features_asof']<r['date']
 assert r['mean_fit_cutoff'] is None or r['mean_fit_cutoff']<r['date']
 assert r['variance_cutoff'] is None or r['variance_cutoff']<r['date']
for x in f.itertuples():
 assert p(x.fetched_at)<=p(x.start_utc)-timedelta(minutes=int(x.horizon))
 assert 0<x.bid<=x.ask<1 and 0<=x.p<=1
 if pd.notna(x.ref_at):assert p(x.ref_at)<=p(x.fetched_at)
 assert x.market in ('SPREAD','TOTAL','ML','TEAM_TOTAL')
 if x.y==x.y:assert x.y in (0,1)
# With both sides present at any quote time, the distribution is complementary.
wide=f.pivot_table(index=['horizon','gid','ticker'],columns='side',values='p',aggfunc='first').dropna()
assert ((wide['yes']+wide['no']-1).abs()<1e-9).all()
res=json.loads((O/'results.json').read_text());assert len(res['cells'])==26
assert all(v['fit'] is None or v['fit']['games']>=30 for v in res['cells'].values())
print(json.dumps(dict(distributions=len(g),paired_contracts=len(wide),side_quotes=len(f),family=len(res['cells']),numerical_gate_passes=sum(v['gate_numerical'] for v in res['cells'].values())),indent=2))
