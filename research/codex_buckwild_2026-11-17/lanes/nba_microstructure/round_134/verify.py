from pathlib import Path
import json,hashlib
import numpy as np,pandas as pd
from scipy.optimize import brentq
from sklearn.linear_model import LogisticRegression
p=Path(__file__).resolve().parent
r=json.loads((p/'results.json').read_text());d=pd.read_csv(p/'predictions.csv.gz',dtype={'gid':str,'name':str,'date_p':str}); checks=0
def chk(v):
 global checks
 assert v;checks+=1
def near(a,b,tol=1e-10):chk(abs(float(a)-float(b))<tol)
src=p.parent/'round_37'/'selected_slice.csv.gz'
chk(hashlib.sha256(src.read_bytes()).hexdigest()==r['source_sha256'])
source=pd.read_csv(src,dtype={'gid':str,'event_id':str,'name':str,'date':str,'snapshot_ts':str});clock=pd.to_datetime(source.snapshot_ts,utc=True,errors='coerce')
for col in ['line','y','p_low','p_peers']:source[col]=pd.to_numeric(source[col],errors='coerce')
valid=(source.date.between('2023-10-24','2024-04-14')&source.market.isin(['player_assists','player_rebounds'])&source.event_id.notna()&source.event_id.str.strip().ne('')&source.gid.notna()&source.gid.str.strip().ne('')&source.name.notna()&source.name.str.strip().ne('')&source.y.isin([0,1])&np.isfinite(source[['line','p_low','p_peers']]).all(axis=1)&source.line.gt(0)&np.isclose(source.line%1,.5)&source.p_low.between(0,1,inclusive='neither')&source.p_peers.between(0,1,inclusive='neither')&clock.notna())
s=source.loc[valid].copy();s['batch']=clock.loc[s.index];s=s.loc[~s.duplicated(['event_id','market','name','line'],keep=False)];s=s.loc[~s.duplicated(['gid','name','market'],keep=False)];t=s[s.market.eq('player_assists')].merge(s[s.market.eq('player_rebounds')],on=['gid','name','batch'],suffixes=('_p','_t'),validate='one_to_one');t=t[t.event_id_p==t.event_id_t]
chk(len(t)==r['splits']['train']['rows'])
for a in [0,1]:
 for b in [0,1]:chk(int(((t.y_p==a)&(t.y_t==b)).sum())==r['training_cells'][f'{a}{b}'])
for i,suffix in enumerate(['p','t']):
 f=np.column_stack([np.log(t['p_peers_'+suffix]/(1-t['p_peers_'+suffix])),(t['p_low_'+suffix]-t['p_peers_'+suffix])/.05]);m=LogisticRegression(C=1,solver='lbfgs',max_iter=2000).fit(f,t['y_'+suffix]);near(m.intercept_[0],r['models'][i]['intercept']);
 for a,b in zip(m.coef_[0],r['models'][i]['coefficients']):near(a,b)
chk(len(d)==4*(r['splits']['a']['rows']+r['splits']['b']['rows']))
# Independently rebuild both replay joins and outcome labels from raw selected source.
for split,lo,hi in [('a','2024-10-22','2025-04-13'),('b','2025-10-21','2026-04-12')]:
 v=source.loc[(source.date.between(lo,hi)) & source.market.isin(['player_assists','player_rebounds'])].copy()
 vc=pd.to_datetime(v.snapshot_ts,utc=True,errors='coerce')
 mask=(v.event_id.notna()&v.event_id.str.strip().ne('')&v.gid.notna()&v.gid.str.strip().ne('')&v.name.notna()&v.name.str.strip().ne('')&v.y.isin([0,1])&np.isfinite(v[['line','p_low','p_peers']]).all(axis=1)&v.line.gt(0)&np.isclose(v.line%1,.5)&v.p_low.between(0,1,inclusive='neither')&v.p_peers.between(0,1,inclusive='neither')&vc.notna())
 v=v.loc[mask].copy();v['batch']=vc.loc[v.index];v=v.loc[~v.duplicated(['event_id','market','name','line'],keep=False)];v=v.loc[~v.duplicated(['gid','name','market'],keep=False)]
 v=v[v.market.eq('player_assists')].merge(v[v.market.eq('player_rebounds')],on=['gid','name','batch'],suffixes=('_p','_t'),validate='one_to_one');v=v[v.event_id_p==v.event_id_t]
 chk(len(v)==r['splits'][split]['rows'])
 for label,yp,yt in [('OO',1,1),('OU',1,0),('UO',0,1),('UU',0,0)]:
  w=d[(d.split==split)&(d.cell==label)].merge(v[['gid','name','date_p','y_p','y_t']],on=['gid','name','date_p'],validate='one_to_one')
  chk(len(w)==len(v));chk(((w.y==((w.y_p==yp)&(w.y_t==yt)).astype(int))).all())
for i,res in enumerate(r['results']):
 z=d[d.cell.eq(res['cell'])].copy();chk(len(z)==res['n']);chk(z.gid.nunique()==res['games']);chk(z.date_p.nunique()==res['dates'])
 y=z.y.to_numpy();b=z.base.to_numpy();c=z.challenger.to_numpy();gain=(-y*np.log(b)-(1-y)*np.log1p(-b))-(-y*np.log(c)-(1-y)*np.log1p(-c))
 near(y.mean(),res['baseline']['hit']);near(b.mean(),res['baseline']['mean']);near(c.mean(),res['challenger']['mean']);near(gain.mean(),res['gain']);near(np.mean((y-b)**2),res['baseline']['brier']);near(np.mean((y-c)**2),res['challenger']['brier'])
 z['gain']=gain
 for col,seed,key in [('gid',1342026+2*i,'game_ci'),('date_p',1342027+2*i,'date_ci')]:
  a=z.groupby(col,sort=True).gain.agg(['sum','count']).to_numpy();rg=np.random.default_rng(seed);draw=[]
  for _ in range(30):
   ix=rg.integers(0,len(a),size=(100,len(a)));v=a[ix].sum(axis=1);draw.extend(v[:,0]/v[:,1])
  draw=np.array(draw); ci=np.quantile(draw,[.025,.975]);near(ci[0],res[key][0]);near(ci[1],res[key][1])
  if col=='gid':near((1+np.count_nonzero(abs(draw-gain.mean())>=abs(gain.mean())))/3001,res['p_value'])
 for sp in ['a','b']:
  sub=z[z.split.eq(sp)];near(sub.gain.mean(),res['seasons'][sp]['gain']);chk(len(sub)==res['seasons'][sp]['n'])
 # Independent root solver on evenly spaced records tests odds equation and cell margins.
 for _,v in z.iloc[np.linspace(0,len(z)-1,40,dtype=int)].iterrows():
  pp=v.p;qq=v.q;OR=r['odds_ratio'];f=lambda x:x*(1-pp-qq+x)-OR*(pp-x)*(qq-x)
  j=brentq(f,max(0,pp+qq-1),min(pp,qq),xtol=1e-14)
  expected={'OO':j,'OU':pp-j,'UO':qq-j,'UU':1-pp-qq+j}[res['cell']];near(v.challenger,expected,1e-9)
ps=[v['p_value'] for v in r['results']]+[1]*4
for typ,factor in [('bh',1),('by',sum(1/k for k in range(1,9)))]:
 order=sorted(range(8),key=lambda k:ps[k]);acc=1.
 for rank,k in reversed(list(enumerate(order,1))):
  acc=min(acc,ps[k]*8*factor/rank)
  if k<4:near(acc,r['results'][k][typ+'_q'])
output={'checks_passed':checks,'scope':'rebuild training joins and fits; saved validation scores, bootstraps and multiplicity; scipy root sample; validation source labels also reconstructed; no provenance, timing, settlement or execution authentication'}
(p/'verification.json').write_text(json.dumps(output,indent=2)+'\n');print(json.dumps(output))
