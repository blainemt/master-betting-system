"""Reproduce exact prior-season/earlier-position SOG rate with date-batched raw boxes."""
import os,sys,json,pickle
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='2'
ROOT=Path(__file__).resolve().parents[3];here=ROOT/'models/v2/nhl';sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).parent));sys.path.insert(0,str(here))
import core
import pandas as pd
import numpy as np
from collections import defaultdict
from p0 import Core,nhl_features
from v3_runner import market_frame,folds
from v3_common import score,summary,combine
art=here/'artifacts/p0';df=pd.read_pickle(art/'features.pkl.gz');games,_,_=core.load();ph=defaultdict(list);positions=defaultdict(lambda:[0.,0.]);mapping={};groups=defaultdict(list)
for g in games:groups[g['gameDate']].append(g)
for day,batch in sorted(groups.items()):
 pending=[]
 for g in batch:
  season=str(g['id'])[:4]
  for side in ('awayTeam','homeTeam'):
   for group in ('forwards','defense'):
    for p in g['playerByGameStats'][side].get(group,[]):
     toi=core.v1.toi_min(p.get('toi','0:00'))
     if toi<=0:continue
     pid=p['playerId'];pos=p.get('position','D' if group=='defense' else 'C');s,m=positions[pos];f=nhl_features(ph[pid],season,s/m if m else .12);mapping[(g['id'],pid)]=f
     pending.append((pid,pos,dict(date=day,season=season,sog=p.get('sog',0),toi=toi)))
 for pid,pos,r in pending:ph[pid].append(r);positions[pos][0]+=r['sog'];positions[pos][1]+=r['toi']
for c in ('sog_p0_chain','sog_p0_replicated'):df[c]=[mapping[(r.gid,r.pid)][c] for r in df.itertuples()]
df.to_pickle(art/'features.pkl.gz');z=market_frame(df,'nhl','player_shots_on_goal','sog');r=json.loads((here/'results.json').read_text());e=r['markets']['player_shots_on_goal'];cv={}
for f in ('p0_shrunk_toi_nb2','p0_shrunk_toi_opponent_nb2','p0_shrunk_toi_rest_nb2'):
 pred=[];hp=[]
 for name,tr,va in folds(z,'nhl'):
  m=Core(f,[],'sog_p0_chain',True).fit(tr);pred.append(score(va,m.mean(va),m.dist))
 a=combine(pred);cv[f]=a['loss'].mean();e['families'][f]['cv']=summary(a)[0]
 for name,tr,va in folds(z,'nhl',True):
  m=Core(f,[],'sog_p0_chain',True).fit(tr);hp.append(score(va,m.mean(va),m.dist))
 a=combine(hp);e['families'][f]['holdout']=summary(a)[0];rep=dict(zip(z.row_id,z.sog_p0_replicated));mask=np.array([bool(rep[x]) for x in a['id']]);e['families'][f]['replicated_holdout']=summary({k:v[mask] for k,v in a.items()})[0];e['families'][f]['fallback_holdout']=summary({k:v[~mask] for k,v in a.items()})[0]
 live=z[z.season=='2026'];m=Core(f,[],'sog_p0_chain',True).fit(z[z.date<live.date.min()]);e['families'][f]['live']=summary(score(live,m.mean(live),m.dist))[0]
 np.savez_compressed(art/(f+'_corrected_cv.npz'),**combine(pred))
 print(f,'corrected CV',cv[f],flush=True)
best=min(cv,key=cv.get)
if cv[best]<e['families'][e['chosen']]['cv']['logloss']:
 e['chosen']=best;m=Core(best,[],'sog_p0_chain',True).fit(z[z.date<'2026-10-20']);m.market='player_shots_on_goal';m.train_max_date=z[z.date<'2026-10-20'].date.max();pickle.dump(m,open(art/'player_shots_on_goal.pkl','wb'))
e['p0_rate_note']='Exact preceding-season prior, else earlier-date position prior; replicated >=10 same-season appearances and low-history fallback scored separately.'
(here/'results.json').write_text(json.dumps(r,indent=2,allow_nan=False))
