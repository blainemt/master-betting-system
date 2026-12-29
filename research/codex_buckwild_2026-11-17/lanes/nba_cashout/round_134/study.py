from pathlib import Path
import hashlib, json
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
SOURCE=HERE.parent.parent/'nba_microstructure'/'round_133'/'predictions.csv.gz'
d=pd.read_csv(SOURCE,dtype={'gid':str,'date_p':str,'name':str,'split':str,'cell':str})
key=['gid','date_p','name','split']
assert d[key+['cell']].notna().all().all()
assert set(d.split)=={'a','b'} and set(d.cell)=={'OO','OU','UO','UU'}
assert not d.duplicated(key+['cell']).any()
assert d.groupby(key,dropna=False).size().eq(4).all()
for c in ['y','p','q','base','challenger']:
 d[c]=pd.to_numeric(d[c],errors='raise')
 assert np.isfinite(d[c]).all()
assert d.y.isin([0,1]).all()
assert ((d[['p','q','base','challenger']]>0)&(d[['p','q','base','challenger']]<1)).all().all()
assert d.groupby(key).y.sum().eq(1).all()
for c in ['p','q']:
 assert (d.groupby(key)[c].max()-d.groupby(key)[c].min()).abs().max()<1e-12
w=d.set_index(key+['cell'])[['y','p','q','base','challenger']].unstack('cell').sort_index()
p=w[('p','OO')].to_numpy();q=w[('q','OO')].to_numpy();j=w[('challenger','OO')].to_numpy()
assert ((j>=np.maximum(0,p+q-1)-1e-8)&(j<=np.minimum(p,q)+1e-8)).all()
expected={'OO':j,'OU':p-j,'UO':q-j,'UU':1-p-q+j}
base={'OO':p*q,'OU':p*(1-q),'UO':(1-p)*q,'UU':(1-p)*(1-q)}
for cell in expected:
 assert np.allclose(w[('challenger',cell)],expected[cell],atol=1e-8,rtol=0)
 assert np.allclose(w[('base',cell)],base[cell],atol=1e-8,rtol=0)

def metric(y,p):
 p=np.clip(p,1e-9,1-1e-9)
 return {'ll':float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),'brier':float(np.mean((y-p)**2)),'mean':float(p.mean()),'hit':float(y.mean())}
def boot(z,col,seed):
 a=z.groupby(col,sort=True).gain.agg(['sum','count']).to_numpy(); rng=np.random.default_rng(seed);o=[]
 for _ in range(30):
  v=a[rng.integers(0,len(a),size=(100,len(a)))].sum(axis=1);o.extend(v[:,0]/v[:,1])
 return np.array(o)
rows=[]
for i,(state,a,b) in enumerate([('over','OO','OU'),('under','UO','UU')]):
 mask=(w[('y',a)]+w[('y',b)]).to_numpy()==1
 z=w.index.to_frame(index=False).loc[mask].copy();z['y']=w[('y',a)].to_numpy()[mask]
 z['base']=q[mask];z['cond']=(j/p if state=='over' else (q-j)/(1-p))[mask]
 assert ((z['cond']>=-1e-8)&(z['cond']<=1+1e-8)).all()
 z['base']=z['base'].clip(1e-9,1-1e-9);z['cond']=z['cond'].clip(1e-9,1-1e-9)
 z['gain']=(-z.y*np.log(z.base)-(1-z.y)*np.log1p(-z.base))-(-z.y*np.log(z['cond'])-(1-z.y)*np.log1p(-z['cond']))
 seasons={}
 for s in ['a','b']:
  x=z[z['split']==s]
  seasons[s]={'n':len(x),'games':int(x.gid.nunique()),'dates':int(x.date_p.nunique()),'labels':int(x.y.nunique()),'gain':float(x.gain.mean()) if len(x) else None,'baseline':metric(x.y,x.base) if len(x) else None,'conditional':metric(x.y,x['cond']) if len(x) else None}
 ok=all(v['n']>=100 and v['games']>=50 and v['dates']>=20 and v['labels']==2 for v in seasons.values())
 r={'state':state,'n':len(z),'games':int(z.gid.nunique()),'dates':int(z.date_p.nunique()),'baseline':metric(z.y,z.base),'conditional':metric(z.y,z['cond']),'gain':float(z.gain.mean()),'seasons':seasons,'estimable':bool(ok)}
 if ok:
  bg=boot(z,'gid',134100+2*i);bd=boot(z,'date_p',134101+2*i);g=r['gain']
  r.update(game_ci=np.quantile(bg,[.025,.975]).tolist(),date_ci=np.quantile(bd,[.025,.975]).tolist(),p_value=float((1+np.count_nonzero(abs(bg-g)>=abs(g)))/3001))
 else:r.update(game_ci=None,date_ci=None,p_value=1.)
 rows.append(r)
ps=[r['p_value'] for r in rows]+[1.,1.]
for kind,factor in [('bh',1),('by',sum(1/i for i in range(1,5)))]:
 adj=1.
 for rank,k in reversed(list(enumerate(sorted(range(4),key=lambda k:ps[k]),1))):
  adj=min(adj,ps[k]*4*factor/rank)
  if k<2: rows[k][kind+'_q']=min(1.,float(adj))
for r in rows:
 r['gate']='NEEDS_FORWARD_DATA' if not r['estimable'] else ('developmental_lead' if r['gain']>0 and all(x['gain']>0 for x in r['seasons'].values()) and r['game_ci'][0]>0 and r['date_ci'][0]>0 and r['by_q']<.1 and r['conditional']['brier']<=r['baseline']['brier'] else 'NOT_GO')
result={'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'pairs':len(w),'raw_rows':len(d),'predictive_tests_run':sum(r['estimable'] for r in rows),'economic_tests_run':0,'family_slots':4,'results':rows}
(HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
print(json.dumps(result,indent=2,allow_nan=False))
