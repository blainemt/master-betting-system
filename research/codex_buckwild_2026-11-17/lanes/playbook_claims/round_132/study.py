#!/usr/bin/env python3
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import csv, gzip, hashlib, json, subprocess
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
R=Path('/workspace/master-betting'); H=Path(__file__).resolve().parent
src=H.parent/'round_15/discovery_slice.csv.gz'
sha=hashlib.sha256(src.read_bytes()).hexdigest()
assert sha=='47e55a39569d2518629a4ffc2d91ca383c2fb5653194bc8503bf866af8f965b3'
rel=str((H/'PREREG.md').relative_to(R))
commit=subprocess.check_output(['git','-C',str(R),'log','-1','--format=%H','--',rel],text=True).strip()
assert subprocess.check_output(['git','-C',str(R),'show',f'{commit}:{rel}'])==(H/'PREREG.md').read_bytes()
allowed={'2026-11-06','2026-11-10','2026-11-11','2026-11-12','2026-11-13','2026-11-14'}
rows=[]; audit=Counter()
with gzip.open(src,'rt',newline='') as f:
 for row in csv.DictReader(f):
  if row['date_pt'] not in allowed: audit['outside_dates']+=1; continue
  t=row['ticker'].split('-')
  if t[0]!='KXNBA3PT' or t[-1] not in ('1','2'): audit['other_rows']+=1; continue
  rows.append({k:row[k] for k in ('date_pt','ticker','eid','side','ask','y','mid','yes_bid','yes_ask')})
d=pd.DataFrame(rows)
for c in ['ask','y','mid','yes_bid','yes_ask']: d[c]=pd.to_numeric(d[c],errors='coerce')
audit['candidate_rows']=len(d); kept=[]
for ticker,g in d.groupby('ticker',sort=True):
 ok=(len(g)==2 and set(g.side)=={'yes','no'} and g.eid.nunique()==1 and g.date_pt.nunique()==1 and g.eid.notna().all() and g.eid.ne('').all() and g.y.isin([0,1]).all() and g.y.sum()==1 and g.ask.between(0,1,inclusive='neither').all() and all(g[c].nunique()==1 for c in ['mid','yes_bid','yes_ask']) and 0<g.yes_bid.iloc[0]<=g.yes_ask.iloc[0]<1 and np.isclose(g.mid.iloc[0],(g.yes_bid.iloc[0]+g.yes_ask.iloc[0])/2))
 if ok: kept.append(g)
 else: audit['invalid_tickers']+=1
d=pd.concat(kept,ignore_index=True)
assert not d.duplicated(['ticker','side']).any() and set(d.date_pt)<=allowed
assert d.groupby('eid').date_pt.nunique().max()<=1
d['rung']=d.ticker.str.rsplit('-',n=1).str[-1].astype(int)
d['width_cents']=np.rint(100*(d.yes_ask-d.yes_bid)).astype(int)
medians={int(r):float(x.width_cents.median()) for r,x in d[d.side.eq('yes')].groupby('rung')}
d['width_group']=[('narrow' if w<=medians[r] else 'wide') for w,r in zip(d.width_cents,d.rung)]
def fee(p): return np.ceil(100*.07*p*(1-p)-1e-12)/100
d['fee']=fee(d.ask.to_numpy()); d['net']=d.y-d.ask-d.fee
d['residual']=d.y-d.mid
cells=[]
for rung in (1,2):
 for group in ('narrow','wide'):
  yes=d[(d.rung==rung)&(d.width_group==group)&(d.side=='yes')]; no=d[(d.rung==rung)&(d.width_group==group)&(d.side=='no')]
  p=yes['ask'].to_numpy(); y=yes.y.to_numpy(); pn=no['ask'].to_numpy(); yn=no.y.to_numpy(); s=pn+.01; valid=s<1
  cell={'rung':rung,'group':group,'n':len(yes),'games':int(yes.eid.nunique()),'dates':int(yes.date_pt.nunique())}
  if len(yes):
   cell.update(width_min=int(yes.width_cents.min()),width_max=int(yes.width_cents.max()),mean_mid=float(yes.mid.mean()),yes_hit=float(yes.y.mean()),yes_mid_residual=float(yes.residual.mean()),yes_ask=float(yes.ask.mean()),yes_ask_ll=float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),yes_ask_brier=float(np.mean((y-p)**2)),no_ask=float(no.ask.mean()),no_hit=float(no.y.mean()),no_mid=float((1-no.mid).mean()),no_ask_ll=float(np.mean(-yn*np.log(pn)-(1-yn)*np.log1p(-pn))),no_ask_brier=float(np.mean((yn-pn)**2)),no_net=float(no.net.mean()),no_roi=float(no.net.sum()/(no.ask+no.fee).sum()),no_stress_roi=float(np.sum(yn[valid]-s[valid]-fee(s[valid]))/np.sum(s[valid]+fee(s[valid]))) if valid.any() else None,stress_excluded=int((~valid).sum()))
  cells.append(cell)

def matrices(cluster):
 keys=sorted(d[cluster].unique()); idx={k:i for i,k in enumerate(keys)}; a=np.zeros((len(keys),4,2,2))
 for j,(rung,side,col) in enumerate([(1,'yes','residual'),(1,'no','net'),(2,'yes','residual'),(2,'no','net')]):
  for gi,grp in enumerate(('narrow','wide')):
   z=d[(d.rung==rung)&(d.side==side)&(d.width_group==grp)].groupby(cluster)[col].agg(['count','sum'])
   for key,row in z.iterrows(): a[idx[key],j,gi]=[row['count'],row['sum']]
 return a
def stat(a):
 with np.errstate(invalid='ignore',divide='ignore'):
  m=a[...,1]/a[...,0]; return m[...,1]-m[...,0]
def boot(a,seed):
 n=len(a); rng=np.random.default_rng(seed); w=rng.multinomial(n,np.full(n,1/n),size=5000)
 return stat(np.einsum('ij,jklm->iklm',w,a,optimize=True))
gm=matrices('eid'); dm=matrices('date_pt'); point=stat(gm.sum(axis=0)); gb=boot(gm,132018); db=boot(dm,132019)
ends=[]
for j,(rung,metric) in enumerate([(1,'yes_mid_residual'),(1,'no_net'),(2,'yes_mid_residual'),(2,'no_net')]):
 cs=[x for x in cells if x['rung']==rung]; enough=all(x['games']>=10 and x['dates']>=5 for x in cs)
 g=gb[:,j]; dt=db[:,j]; gf=np.isfinite(g); df=np.isfinite(dt); ok=enough and gf.mean()>=.99 and np.isfinite(point[j]); dok=enough and df.mean()>=.99
 ends.append({'rung':rung,'metric':metric,'estimate':float(point[j]) if np.isfinite(point[j]) else None,'eligible':bool(ok),'game_finite':int(gf.sum()),'date_finite':int(df.sum()),'game_ci95':np.quantile(g[gf],[.025,.975]).tolist() if ok else None,'date_ci95':np.quantile(dt[df],[.025,.975]).tolist() if dok else None,'p':float((1+np.count_nonzero(np.abs(g[gf]-point[j])>=abs(point[j])))/5001) if ok else 1.0})
def adjust(ps,f):
 p=np.array(ps); m=len(p); order=np.argsort(p); q=np.minimum.accumulate((p[order]*m*f/np.arange(1,m+1))[::-1])[::-1]; out=np.empty(m); out[order]=np.minimum(1,q); return out
ps=[e['p'] for e in ends]
for e,bh,by in zip(ends,adjust(ps,1),adjust(ps,sum(1/i for i in range(1,5)))): e.update(bh_q=float(bh),by_q=float(by))
out={'prereg_commit':commit,'source_sha256':sha,'audit':dict(audit),'width_medians_cents':medians,'family_size':4,'cells':cells,'endpoints':ends}
(H/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
