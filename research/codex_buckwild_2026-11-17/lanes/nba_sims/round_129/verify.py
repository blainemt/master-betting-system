from pathlib import Path
import json, hashlib
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent
r=json.loads((P/'results.json').read_text()); d=pd.read_csv(P/'predictions.csv.gz',dtype={'gid':str});e=pd.read_csv(P/'economics.csv',dtype={'gid':str})
assert len(d)==r['validation_games'] and not d.duplicated(['season','gid']).any()
assert d.date1.max()<'2026-07-01' and set(d.season)=={'2024-25','2025-26'}
def ll(y,p):
 p=np.clip(p,1e-8,1-1e-8);return -y*np.log(p)-(1-y)*np.log1p(-p)
for x in r['results']:
 name=x['name'];y=d['y_'+name].to_numpy();b=d['base_'+name].to_numpy();a=d['chall_'+name].to_numpy()
 if name=='both_appear':
  assert np.array_equal(y,(1-d.missing1)*(1-d.missing2));base=d.p1*d.p2;adj=np.clip(base+r['signed_residual_covariance'],np.maximum(0,d.p1+d.p2-1)+1e-8,np.minimum(d.p1,d.p2)-1e-8)
 else:
  assert np.array_equal(y,(d.target1.ge(20)&d.target2.ge(20)).astype(int));base=d.p1*d.p2*d.s1*d.s2;adj=np.clip(d.p1*d.p2+r['signed_residual_covariance'],np.maximum(0,d.p1+d.p2-1)+1e-8,np.minimum(d.p1,d.p2)-1e-8)*d.s1*d.s2
 assert np.allclose(b,base) and np.allclose(a,adj)
 assert np.isclose((ll(y,b)-ll(y,a)).mean(),x['gain']) and np.isclose(((y-b)**2-(y-a)**2).mean(),x['brier_gain'])
 for label,p in [('baseline',b),('challenger',a)]:
  assert np.isclose(ll(y,p).mean(),x[label]['ll']) and np.isclose(((y-p)**2).mean(),x[label]['brier'])
 for season,z in x['seasons'].items():
  m=d.season.eq(season).to_numpy();assert np.isclose((ll(y[m],b[m])-ll(y[m],a[m])).mean(),z['gain'])
for x in r['economics']:
 name=x['name'];y=e[name+'_win'].to_numpy();q=e[name+'_ask'].to_numpy();c=q+.07*q*(1-q);ok=q+.01<1;q1=q[ok]+.01;c1=q1+.07*q1*(1-q1)
 assert x['n']==len(y) and x['wins']==y.sum() and np.isclose(x['roi'],(y-c).sum()/c.sum()) and np.isclose(x['stress_roi'],(y[ok]-c1).sum()/c1.sum())
 assert np.isclose(ll(y,q).mean(),x['ask_ll']) and np.isclose(((y-q)**2).mean(),x['ask_brier'])
ps=np.array([z['p'] for z in r['results']+r['economics']]);order=np.argsort(ps)
for label,f in [('bh_q',1),('by_q',sum(1/i for i in range(1,5)))]:
 a=np.empty(4);a[order]=np.minimum(1,np.minimum.accumulate((ps[order]*4*f/np.arange(1,5))[::-1])[::-1]);assert np.allclose(a,[z[label] for z in r['results']+r['economics']])
assert len(r['checks'])==40 and all(z['passed']==(abs(z['expected']-z['observed'])<=z['tolerance']) for z in r['checks'])
out={'passed':True,'validation_games':len(d),'economic_games':len(e),'simulation_checks_recorded':len(r['checks']),'predictions_sha256':hashlib.sha256((P/'predictions.csv.gz').read_bytes()).hexdigest(),'scope':'Recalculates saved outcomes, joint equations, losses, season gains, economic costs and multiplicity; checks recorded Monte Carlo pass flags. Does not rederive source histories, refit, repeat bootstraps or authenticate prices.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
