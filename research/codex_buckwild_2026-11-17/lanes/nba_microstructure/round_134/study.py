from pathlib import Path
import hashlib,json,warnings
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.exceptions import ConvergenceWarning

out=Path(__file__).resolve().parent
src=out.parent/'round_37'/'selected_slice.csv.gz'
d=pd.read_csv(src,dtype={'event_id':str,'gid':str,'name':str,'date':str,'snapshot_ts':str})
raw=len(d); window=pd.Series('',index=d.index)
for lo,hi,s in [('2023-10-24','2024-04-14','train'),('2024-10-22','2025-04-13','a'),('2025-10-21','2026-04-12','b')]:window.loc[d.date.between(lo,hi)]=s
for c in ['line','y','p_low','p_peers']:d[c]=pd.to_numeric(d[c],errors='coerce')
clock=pd.to_datetime(d.snapshot_ts,utc=True,errors='coerce')
valid=(window.ne('')&d.market.isin(['player_assists','player_rebounds'])&d.event_id.notna()&d.event_id.str.strip().ne('')&d.gid.notna()&d.gid.str.strip().ne('')&d.name.notna()&d.name.str.strip().ne('')&d.y.isin([0,1])&np.isfinite(d[['line','p_low','p_peers']]).all(axis=1)&d.line.gt(0)&np.isclose(d.line%1,.5)&d.p_low.between(0,1,inclusive='neither')&d.p_peers.between(0,1,inclusive='neither')&clock.notna())
d=d.loc[valid].copy();d['split']=window.loc[d.index];d['batch']=clock.loc[d.index];nv=len(d)
d=d.loc[~d.duplicated(['event_id','market','name','line'],keep=False)].copy();nd=len(d)
d=d.loc[~d.duplicated(['gid','name','market'],keep=False)].copy();nu=len(d)
x=d[d.market.eq('player_assists')].merge(d[d.market.eq('player_rebounds')],on=['gid','name','batch'],suffixes=('_p','_t'),validate='one_to_one');nm=len(x)
x=x[(x.event_id_p==x.event_id_t)&(x.split_p==x.split_t)].copy()
for s in ['p','t']:
 x['L'+s]=np.log(x['p_peers_'+s]/(1-x['p_peers_'+s]));x['D'+s]=(x['p_low_'+s]-x['p_peers_'+s])/.05
splits={s:x[x.split_p.eq(s)].copy() for s in ['train','a','b']}
def desc(z):return {'rows':len(z),'games':int(z.gid.nunique()),'dates':int(z.date_p.nunique()),'assist_classes':int(z.y_p.nunique()),'rebound_classes':int(z.y_t.nunique())}
counts={s:desc(z) for s,z in splits.items()}
ok=all(c['rows']>=100 and c['games']>=50 and c['dates']>=20 and c['assist_classes']==2 and c['rebound_classes']==2 for c in counts.values())
train=splits['train'];tab={f'{a}{b}':int(((train.y_p==a)&(train.y_t==b)).sum()) for a in [0,1] for b in [0,1]}
ok=ok and all(tab.values()); models=[]; modelinfo=[]
if ok:
 for s in ['p','t']:
  m=LogisticRegression(C=1,solver='lbfgs',max_iter=2000)
  with warnings.catch_warnings(record=True) as w:
   warnings.simplefilter('always',ConvergenceWarning);m.fit(train[['L'+s,'D'+s]],train['y_'+s])
  if any(issubclass(v.category,ConvergenceWarning) for v in w):ok=False
  models.append(m);modelinfo.append({'intercept':float(m.intercept_[0]),'coefficients':m.coef_[0].tolist(),'iterations':int(m.n_iter_[0])})
def stats(y,p):
 p=np.clip(p,1e-9,1-1e-9)
 return {'ll':float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),'brier':float(np.mean((y-p)**2)),'mean':float(p.mean()),'hit':float(y.mean()),'calibration_hit_minus_forecast':float((y-p).mean())}
def boot(z,col,seed):
 a=z.groupby(col,sort=True).gain.agg(['sum','count']).to_numpy(); rng=np.random.default_rng(seed); draws=[]
 for _ in range(30):
  ix=rng.integers(0,len(a),size=(100,len(a))); v=a[ix].sum(axis=1);draws.extend(v[:,0]/v[:,1])
 return np.array(draws)
rows=[]; preds=[];odds=None
if ok:
 odds=tab['11']*tab['00']/(tab['10']*tab['01'])
 for split in ['a','b']:
  z=splits[split].copy();p=np.clip(models[0].predict_proba(z[['Lp','Dp']])[:,1],1e-6,1-1e-6);q=np.clip(models[1].predict_proba(z[['Lt','Dt']])[:,1],1e-6,1-1e-6)
  lo=np.maximum(0,p+q-1);hi=np.minimum(p,q)
  for _ in range(60):
   mid=(lo+hi)/2; f=mid*(1-p-q+mid)-odds*(p-mid)*(q-mid);lo=np.where(f<0,mid,lo);hi=np.where(f>=0,mid,hi)
  j=(lo+hi)/2
  for label,b,c,yp,yt in [('OO',p*q,j,1,1),('OU',p*(1-q),p-j,1,0),('UO',(1-p)*q,q-j,0,1),('UU',(1-p)*(1-q),1-p-q+j,0,0)]:
   t=z[['gid','date_p','name']].copy(); t['split']=split;t['cell']=label;t['y']=((z.y_p==yp)&(z.y_t==yt)).astype(int);t['base']=np.clip(b,1e-9,1-1e-9);t['challenger']=np.clip(c,1e-9,1-1e-9);t['p']=p;t['q']=q
   preds.append(t)
 pred=pd.concat(preds,ignore_index=True)
 for i,label in enumerate(['OO','OU','UO','UU']):
  z=pred[pred.cell.eq(label)].copy(); y=z.y.to_numpy();b=z.base.to_numpy();c=z.challenger.to_numpy();z['gain']=(-y*np.log(b)-(1-y)*np.log1p(-b))-(-y*np.log(c)-(1-y)*np.log1p(-c))
  g=float(z.gain.mean());bg=boot(z,'gid',1342026+2*i);bd=boot(z,'date_p',1342027+2*i); estimable=bool(np.isfinite(bg).all() and np.isfinite(bd).all() and bg.std()>0 and bd.std()>0)
  season={}
  for s in ['a','b']:
   v=z[z.split.eq(s)];season[s]={'n':len(v),'baseline':stats(v.y,v.base),'challenger':stats(v.y,v.challenger),'gain':float(v.gain.mean())}
  rows.append({'cell':label,'n':len(z),'games':int(z.gid.nunique()),'dates':int(z.date_p.nunique()),'baseline':stats(y,b),'challenger':stats(y,c),'gain':g,'game_ci':np.quantile(bg,[.025,.975]).tolist(),'date_ci':np.quantile(bd,[.025,.975]).tolist(),'p_value':float((1+np.count_nonzero(abs(bg-g)>=abs(g)))/3001) if estimable else 1.,'estimable':estimable,'seasons':season})
 ps=[r['p_value'] for r in rows]+[1.]*4
 for typ,fac in [('bh',1),('by',sum(1/j for j in range(1,9)))]:
  adj=1.
  for rank,k in reversed(list(enumerate(sorted(range(8),key=lambda k:ps[k]),1))):
   adj=min(adj,ps[k]*8*fac/rank)
   if k<4:rows[k][typ+'_q']=min(1.,float(adj))
 for r in rows:r['gate']=('developmental_lead' if r['estimable'] and r['gain']>0 and all(r['seasons'][s]['gain']>0 for s in ['a','b']) and r['game_ci'][0]>0 and r['date_ci'][0]>0 and r['by_q']<.10 and r['challenger']['brier']<=r['baseline']['brier'] else ('NOT_GO' if r['estimable'] else 'NEEDS_FORWARD_DATA'))
 pred.to_csv(out/'predictions.csv.gz',index=False,compression={'method':'gzip','mtime':0})
summary={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'raw_rows':raw,'valid_rows':nv,'duplicate_key_removed':nv-nd,'ambiguous_group_removed':nd-nu,'matched_before_event_split_check':nm,'mismatch_removed':nm-len(x),'splits':counts,'training_cells':tab,'odds_ratio':odds,'models':modelinfo,'valid_for_test':bool(ok),'planned_predictive_tests':4,'predictive_tests_run':len(rows),'planned_economic_tests':4,'economic_tests_run':0,'results':rows}
(out/'results.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
print(json.dumps(summary,indent=2,allow_nan=False))
