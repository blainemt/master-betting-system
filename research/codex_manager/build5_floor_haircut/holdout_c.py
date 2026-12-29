from pathlib import Path
import sys,json
import numpy as np
sys.path.insert(0,'/workspace/master-betting/research/strategy_lab')
from exp176_cbb_common import build
from cbb_haircut import haircut
D=Path(__file__).resolve().parent
L,_,_=build(lo='2026-11-01',hi='2026-11-27',floor=.80)
def bucket(r):
 if r.family=='ml': return 'ML'
 if r.family=='total': return 'totals'
 if r.is_fav is None or r.is_fav != r.is_fav: return 'unclassified'
 if r.side=='yes': return 'spread YES'
 return 'spread fav-NO' if r.is_fav else 'spread dog-NO'
L['bucket']=L.apply(bucket,axis=1)
def score(d):
 if not len(d): return None
 a=d.a.to_numpy(); y=d.y.to_numpy(); pb=np.clip(a-np.where(d.family.isin(['spread','total']),.02,0),1e-6,1-1e-6)
 hs=np.array([haircut(r.family.upper() if r.family!='ml' else 'ML',r.side,'dog' if r.bucket=='spread dog-NO' else 'fav' if r.bucket=='spread fav-NO' else 'unclassified') for r in d.itertuples()]); pc=np.clip(a-hs,1e-6,1-1e-6)
 def met(p): return {'brier':float(np.mean((p-y)**2)),'logloss':float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p)))}
 return {'n':len(d),'n_games':int(d.game.nunique()),'n_days':int(d.day.nunique()),'b':met(pb),'c':met(pc)}
res={}
for name,lo,hi in [('full','2026-11-01','2026-11-27'),('late','2026-11-21','2026-11-27'),('early','2026-11-01','2026-11-13')]:
 d=L[(L.day>=lo)&(L.day<=hi)]; res[name]={'overall':score(d)}
 for b in ['spread dog-NO','spread fav-NO','spread YES','totals','unclassified','ML']: res[name][b]=score(d[d.bucket==b])
(D/'holdout_c.json').write_text(json.dumps(res,indent=2)+'\n')
