#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import csv, gzip, hashlib, json, subprocess
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
import pyarrow.dataset as ds

ROOT=Path('/workspace/master-betting')
HERE=Path(__file__).resolve().parent
CSV=HERE.parent/'round_15/discovery_slice.csv.gz'
PQ=ROOT/'research/grok_work/nba_edge_2026-11-24/b_bets.parquet'
DATES=['2026-11-06']+[f'2026-11-{d:02}' for d in range(10,15)]
cols=['date_pt','ticker','eid','side','mins_before','yes_bid','yes_ask','ask','ask_size','quote_stale_min']
prereg=str((HERE/'PREREG.md').relative_to(ROOT))
commit=subprocess.check_output(['git','-C',str(ROOT),'log','-1','--format=%H','--',prereg],text=True).strip()
assert subprocess.check_output(['git','-C',str(ROOT),'show',f'{commit}:{prereg}'])==(HERE/'PREREG.md').read_bytes()
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
source=ds.dataset(PQ,format='parquet').to_table(columns=cols,filter=ds.field('date_pt').isin(DATES)).to_pandas()
source=source[source.ticker.fillna('').str.match(r'^KXNBA3PT-.*-[12]$') & source.side.isin(['yes','no'])].copy()
keys=['ticker','side','date_pt','eid']
source_groups={k:g for k,g in source.groupby(keys,dropna=False,sort=False)}
rows=[]
with gzip.open(CSV,'rt',newline='') as f:
 for row in csv.DictReader(f):
  if row['date_pt'] not in DATES: continue
  t=row['ticker'].split('-')
  if t[0]!='KXNBA3PT' or t[-1] not in ('1','2'): continue
  # The CSV physically contains other columns, but their values are neither selected nor examined.
  rows.append({k:row[k] for k in ['date_pt','ticker','eid','side','ask','yes_bid','yes_ask']})
d=pd.DataFrame(rows)
audit=Counter(csv_candidate_rows=len(d)); pairs=[]
for ticker,g in d.groupby('ticker',sort=True):
 if not (len(g)==2 and set(g.side)=={'yes','no'} and g.eid.nunique()==1 and g.eid.iloc[0] and g.date_pt.nunique()==1):
  audit['invalid_csv_pairs']+=1;continue
 audit['candidate_pairs']+=1
 joined=[]
 for _,r in g.iterrows():
  key=tuple(r[k] for k in keys)
  matches=source_groups.get(key)
  if matches is None: audit['source_missing_rows']+=1; continue
  if len(matches)!=1: audit['source_duplicate_rows']+=1; continue
  s=matches.iloc[0]
  try:
   same=all(np.isfinite(float(r[k])) and np.isfinite(float(s[k])) and abs(float(r[k])-float(s[k]))<=1e-9 for k in ['ask','yes_bid','yes_ask'])
   lead=np.isfinite(float(s.mins_before)) and 15<=float(s.mins_before)<=480
  except (ValueError,TypeError): same=lead=False
  if not same: audit['source_price_mismatch_rows']+=1
  if not lead: audit['source_invalid_lead_rows']+=1
  if not(same and lead):continue
  joined.append({'side':r.side,'size':s.ask_size,'lead':s.mins_before,'stale':s.quote_stale_min})
 if len(joined)!=2: audit['excluded_pairs_after_join']+=1;continue
 a={x['side']:x for x in joined}
 pairs.append({'ticker':ticker,'rung':int(ticker.split('-')[-1]),'game':g.eid.iloc[0],'date':g.date_pt.iloc[0],**{f'{side}_{k}':a[side][k] for side in ['yes','no'] for k in ['size','lead','stale']}})
audit['joined_pairs']=len(pairs)
p=pd.DataFrame(pairs)
def category(s):
 s=pd.to_numeric(s,errors='coerce').to_numpy(float); finite=np.isfinite(s)
 return {'positive_at_least_one':int(np.sum(finite & (s>=1))),'finite_below_one':int(np.sum(finite & (s<1))),'missing_or_nonfinite':int(np.sum(~finite))}
def dist(s):
 x=pd.to_numeric(s,errors='coerce').to_numpy(float); x=x[np.isfinite(x)]
 return {'finite':len(x),'min':float(x.min()) if len(x) else None,'median':float(np.median(x)) if len(x) else None,'max':float(x.max()) if len(x) else None}
rng=np.random.default_rng(133005); ends=[]
for rung in (1,2):
 x=p[p.rung==rung].copy()
 for side in ('yes','no'):
  size=pd.to_numeric(x[f'{side}_size'],errors='coerce').to_numpy(float)
  x[f'{side}_positive']=np.isfinite(size)&(size>=1)
 x['diff']=x.yes_positive.astype(int)-x.no_positive.astype(int)
 games=x.groupby('game')['diff'].agg(['sum','count']) if len(x) else pd.DataFrame(columns=['sum','count'])
 n=len(games); estimate=float(x['diff'].mean()) if len(x) else None
 valid=n>=10 and len(x)>0
 ci=None; pv=1.; finite_n=0
 if valid:
  w=rng.multinomial(n,np.full(n,1/n),size=5000)
  den=w@games['count'].to_numpy(); num=w@games['sum'].to_numpy()
  b=np.divide(num,den,out=np.full(5000,np.nan),where=den>0); b=b[np.isfinite(b)]; finite_n=len(b)
  if finite_n>=4950:
   ci=[float(z) for z in np.quantile(b,[.025,.975])]; pv=float((1+np.sum(np.abs(b-estimate)>=abs(estimate)))/5001)
  else: valid=False
 ends.append({'rung':rung,'pairs':len(x),'games':n,'dates':int(x.date.nunique()),'size':{side:category(x[f'{side}_size']) for side in ('yes','no')},'lead':{side:dist(x[f'{side}_lead']) for side in ('yes','no')},'stale':{side:dist(x[f'{side}_stale']) for side in ('yes','no')},'estimate_yes_minus_no':estimate,'ci95':ci,'p_two_sided':pv,'finite_bootstraps':finite_n,'testable':valid})
def adjust(p,f):
 p=np.array(p);m=len(p); order=np.argsort(p); q=np.minimum.accumulate((p[order]*m*f/np.arange(1,m+1))[::-1])[::-1];out=np.empty(m);out[order]=np.minimum(q,1);return out
ps=[e['p_two_sided'] for e in ends]
for e,bh,by in zip(ends,adjust(ps,1),adjust(ps,1.5)):e.update(bh_q=float(bh),by_q=float(by))
out={'prereg_commit':commit,'csv_sha256':sha(CSV),'parquet_sha256':sha(PQ),'audit':dict(audit),'family_size':2,'endpoints':ends}
(HERE/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
