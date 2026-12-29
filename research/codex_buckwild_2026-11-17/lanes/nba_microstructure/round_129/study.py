from pathlib import Path
import hashlib, json
import numpy as np
import pandas as pd

out=Path(__file__).resolve().parent
src=out.parent/'round_37'/'selected_slice.csv.gz'
predfile=out.parent/'round_128'/'predictions.csv.gz'
windows=[('2023-10-24','2024-04-14','train'),('2024-10-22','2025-04-13','a'),('2025-10-21','2026-04-12','b')]
cols=['event_id','gid','date','market','name','line','y','snapshot_ts','p_low','p_peers']
chunks=[]
for v in pd.read_csv(src,usecols=cols,dtype={'event_id':str,'gid':str,'name':str,'date':str,'snapshot_ts':str},chunksize=10000):
    mask=np.zeros(len(v),dtype=bool)
    for lo,hi,_ in windows: mask|=v.date.between(lo,hi).to_numpy()
    chunks.append(v.loc[mask & v.market.isin(['player_points','player_threes'])])
d=pd.concat(chunks,ignore_index=True); raw=len(d)
window=pd.Series('',index=d.index)
for lo,hi,s in windows: window.loc[d.date.between(lo,hi)]=s
for c in ['line','y','p_low','p_peers']: d[c]=pd.to_numeric(d[c],errors='coerce')
clock=pd.to_datetime(d.snapshot_ts,utc=True,errors='coerce')
valid=(window.ne('') & d.market.isin(['player_points','player_threes']) & d.event_id.notna() & d.event_id.str.strip().ne('') & d.gid.notna() & d.gid.str.strip().ne('') & d.name.notna() & d.name.str.strip().ne('') & d.y.isin([0,1]) & np.isfinite(d[['line','p_low','p_peers']]).all(axis=1) & d.line.gt(0) & np.isclose(d.line%1,.5) & d.p_low.between(0,1,inclusive='neither') & d.p_peers.between(0,1,inclusive='neither') & clock.notna())
d=d.loc[valid].copy();d['split']=window.loc[d.index];d['batch']=clock.loc[d.index];nv=len(d)
d=d.loc[~d.duplicated(['event_id','market','name','line'],keep=False)].copy();nd=len(d)
d=d.loc[~d.duplicated(['gid','name','market'],keep=False)].copy();nu=len(d)
x=d[d.market.eq('player_points')].merge(d[d.market.eq('player_threes')],on=['gid','name','batch'],suffixes=('_p','_t'),validate='one_to_one');nm=len(x)
x=x[(x.event_id_p==x.event_id_t)&(x.split_p==x.split_t)].copy();nx=len(x)
x=x[x.split_p.isin(['a','b'])].copy()
x=x[['gid','name','date_p','split_p','line_p','line_t','y_p','y_t']].rename(columns={'split_p':'split'})
assert not x.duplicated(['gid','name','date_p','split']).any()
pr=pd.read_csv(predfile,dtype={'gid':str,'name':str,'date_p':str,'split':str,'cell':str})
assert set(pr.cell)=={'OO','OU','UO','UU'}
assert not pr.duplicated(['gid','name','date_p','split','cell']).any()
assert (pr.groupby(['gid','name','date_p','split']).size()==4).all()
for col in ['p','q']:
    assert (pr.groupby(['gid','name','date_p','split'])[col].nunique()==1).all()
assert (pr.groupby(['gid','name','date_p','split']).y.sum()==1).all()
paired=pr.merge(x,on=['gid','name','date_p','split'],how='outer',indicator=True,validate='many_to_one')
join_counts=paired._merge.value_counts().to_dict()
assert (paired._merge=='both').all()
assert len(paired)==len(pr)
expected={'OO':(1,1),'OU':(1,0),'UO':(0,1),'UU':(0,0)}
assert all((paired.loc[paired.cell.eq(k),'y'].to_numpy()==((paired.loc[paired.cell.eq(k),'y_p']==a)&(paired.loc[paired.cell.eq(k),'y_t']==b)).astype(int).to_numpy()).all() for k,(a,b) in expected.items())
wide=paired.pivot(index=['gid','name','date_p','split'],columns='cell',values='challenger')
assert np.allclose(wide.sum(axis=1),1,atol=1e-7)
elig=paired[3*np.ceil(paired.line_t)>=np.ceil(paired.line_p)].copy()
uniq=elig[elig.cell.eq('OO')].copy()
viol=int(((uniq.y_p==0)&(uniq.y_t==1)).sum())
def counts(z):
 return {'pairs':len(z),'games':int(z.gid.nunique()),'dates':int(z.date_p.nunique())}
cs={s:counts(uniq[uniq.split.eq(s)]) for s in ['a','b']}
summary={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'prediction_sha256':hashlib.sha256(predfile.read_bytes()).hexdigest(),'target_rows_windows':raw,'valid_rows':nv,'duplicates_removed':nv-nd,'ambiguous_removed':nd-nu,'paired_before_event_split':nm,'event_split_mismatch':nm-nx,'prediction_join':{str(k):int(v) for k,v in join_counts.items()},'development_pairs_before_filter':len(x),'eligible_by_split':cs,'violations':viol,'eligible_total':counts(uniq),'inverted_marginals':int((uniq.q>uniq.p).sum()),'mean_q_adjustment':float(np.maximum(uniq.q-uniq.p,0).mean()) if len(uniq) else None,'planned_predictive':4,'tests_run':0,'planned_economic':4,'economic_run':0,'results':[]}
if viol: summary['status']='integrity_failure'
elif not all(v['pairs']>=100 and v['games']>=50 and v['dates']>=20 for v in cs.values()):summary['status']='insufficient_coverage'
else:
 summary['status']='scored'
 def bootstrap(z,col,seed):
  a=z.groupby(col,sort=True).gain.agg(['sum','count']).to_numpy();rng=np.random.default_rng(seed);draw=[]
  for _ in range(30):
   ix=rng.integers(0,len(a),(100,len(a)));v=a[ix].sum(axis=1);draw.extend(v[:,0]/v[:,1])
  return np.array(draw)
 def metrics(y,p):
  p=np.clip(np.asarray(p),1e-9,1-1e-9);y=np.asarray(y)
  return {'ll':float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),'brier':float(np.mean((y-p)**2)),'hit':float(y.mean()),'mean':float(p.mean()),'calibration':float((y-p).mean())}
 for i,k in enumerate(['OO','OU','UO','UU']):
  z=elig[elig.cell.eq(k)].copy(); q=np.minimum(z.q,z.p)
  z['new']={'OO':q,'OU':z.p-q,'UO':np.zeros(len(z)),'UU':1-z.p}[k]
  y=z.y.to_numpy();b=np.clip(z.challenger.to_numpy(),1e-9,1-1e-9);n=np.clip(np.asarray(z.new),1e-9,1-1e-9)
  z['gain']=(-y*np.log(b)-(1-y)*np.log1p(-b))-(-y*np.log(n)-(1-y)*np.log1p(-n))
  g=float(z.gain.mean());bg=bootstrap(z,'gid',1292026+2*i);bd=bootstrap(z,'date_p',1292027+2*i)
  est=bool(np.isfinite(bg).all() and np.isfinite(bd).all() and bg.std()>0 and bd.std()>0)
  r={'cell':k,'n':len(z),'baseline':metrics(y,b),'challenger':metrics(y,n),'gain':g,'game_ci':np.quantile(bg,[.025,.975]).tolist(),'date_ci':np.quantile(bd,[.025,.975]).tolist(),'season_gain':{s:float(z.loc[z.split.eq(s),'gain'].mean()) for s in ['a','b']},'estimable':est,'p_value':float((1+np.count_nonzero(abs(bg-g)>=abs(g)))/3001) if est else 1.}
  summary['results'].append(r)
 ps=[r['p_value'] for r in summary['results']]+[1.]*4
 for typ,fac in [('bh',1),('by',sum(1/j for j in range(1,9)))]:
  adj=1.
  for rank,k in reversed(list(enumerate(sorted(range(8),key=lambda k:ps[k]),1))):
   adj=min(adj,ps[k]*8*fac/rank)
   if k<4:summary['results'][k][typ+'_q']=min(1.,float(adj))
 for r in summary['results']:
  r['gate']='developmental_lead' if r['estimable'] and all(r['season_gain'][s]>0 for s in ['a','b']) and r['game_ci'][0]>0 and r['date_ci'][0]>0 and r['by_q']<.1 and r['challenger']['brier']<=r['baseline']['brier'] else ('NOT_GO' if r['estimable'] else 'NEEDS_FORWARD_DATA')
 summary['tests_run']=sum(r['estimable'] for r in summary['results'])
(out/'results.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
print(json.dumps(summary,indent=2,allow_nan=False))
