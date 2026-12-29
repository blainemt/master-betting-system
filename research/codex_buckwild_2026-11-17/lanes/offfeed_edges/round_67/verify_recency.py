import json,math
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import poisson
P=Path(__file__).resolve().parent
x=pd.read_csv(P.parent/'round_30'/'nhl_team_games.csv',dtype={'gid':str})
x=x[x.season.between(2021,2025)]
a=x[x.side.eq('away')][['gid','season','game_date','team','sog']].rename(columns={'team':'away'})
h=x[x.side.eq('home')][['gid','team']].rename(columns={'team':'home'})
g=a.merge(h,on='gid',validate='one_to_one').sort_values(['game_date','gid']).reset_index(drop=True)
valid=g[g.home.notna() & g.away.notna() & g.sog.notna()].copy(); selected=valid[valid.season.eq(2025)]
loss=[];probs=[]
for r in selected.itertuples(index=False):
 past=valid[valid.game_date<r.game_date];pa=past[past.away==r.away];pd_=past[past.home==r.home]
 if len(pa)<10 or len(pd_)<10 or len(past)<100:continue
 lg=past.tail(300).sog.mean();base=(pa.sog.sum()+280)/(len(pa)+10)*(pd_.sog.sum()+280)/(len(pd_)+10)/28
 aa=pa.tail(20).sog;dd=pd_.tail(20).sog;alt=(aa.sum()+10*lg)/(len(aa)+10)*(dd.sum()+10*lg)/(len(dd)+10)/lg
 p=float(np.clip(poisson.sf(29,base),.005,.995));q=float(np.clip(poisson.sf(29,alt),.005,.995));y=int(r.sog>=30)
 loss.append((-math.log(p if y else 1-p),-math.log(q if y else 1-q)));probs.append((p,q,y))
z=json.loads((P/'recency_results.json').read_text())['results']['2025'][1];arr=np.array(loss);pr=np.array(probs)
out={'games':len(arr),'baseline_logloss':float(arr[:,0].mean()),'challenger_logloss':float(arr[:,1].mean()),'baseline_probability':float(pr[:,0].mean()),'challenger_probability':float(pr[:,1].mean()),'hit_rate':float(pr[:,2].mean())}
out['matches_original']=len(arr)==z['n'] and abs(out['baseline_logloss']-z['baseline_logloss'])<1e-11 and abs(out['challenger_logloss']-z['challenger_logloss'])<1e-11
(P/'recency_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
