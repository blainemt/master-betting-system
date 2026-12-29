#!/usr/bin/env python3
import os
for v in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[v]='1'
import hashlib,json
from collections import Counter
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
source=P.parent/'round_132'/'results.json'
raw=source.read_bytes(); data=json.loads(raw)
allowed=('2022-23','2023-24','2024-25','2025-26')
assert all(t['season'] in allowed for t in data['teams'])
excluded=Counter(); teams=[]
for t in data['teams']:
    n=t['official_players']; m=t['matched']; official=t['official_total_seconds']
    if t['missing'] or t['unresolved'] or len(m)!=n:
        excluded['incomplete_or_unresolved']+=1; continue
    if abs(sum(z['seconds'] for z in m)-official)>5:
        excluded['team_clock_mismatch']+=1;continue
    seconds=np.array([z['seconds'] for z in m],dtype=float)
    floors=np.floor(seconds/60)*60
    residual=official-floors.sum()
    if not 0<=residual<=59*n:
        excluded['infeasible_constraint']+=1;continue
    baseline=floors+29.5; challenger=floors+residual/n
    eb=baseline-seconds; ec=challenger-seconds
    ranked=np.sort(floors)[::-1]
    teams.append(dict(game=t['game_id'],season=t['season'],team=t['team'],n=n,offset=float(residual/n),mae0=float(np.abs(eb).sum()),mae1=float(np.abs(ec).sum()),mse0=float((eb**2).sum()),mse1=float((ec**2).sum()),fifth_sixth_tie=bool(n>=6 and ranked[4]==ranked[5]), clock_residual=float(official-(challenger.sum()))))
assert len(teams)+sum(excluded.values())==len(data['teams'])
def summary(ts):
    n=sum(t['n'] for t in ts)
    if not n:return {'games':0,'teams':0,'players':0}
    return dict(games=len({t['game'] for t in ts}),teams=len(ts),players=n,baseline_mae=sum(t['mae0'] for t in ts)/n,challenger_mae=sum(t['mae1'] for t in ts)/n,baseline_mse=sum(t['mse0'] for t in ts)/n,challenger_mse=sum(t['mse1'] for t in ts)/n,ties=sum(t['fifth_sixth_tie'] for t in ts),mean_offset=sum(t['offset']*t['n'] for t in ts)/n)
seasons={s:summary([t for t in teams if t['season']==s]) for s in allowed}
discovery=[t for t in teams if t['season'] in allowed[:2]]
validation=[t for t in teams if t['season'] in allowed[2:]]
games=sorted({t['game'] for t in validation}); G=[]
for gid in games:
    group=[t for t in validation if t['game']==gid]
    G.append([sum(t['n'] for t in group),sum(t['mae0']-t['mae1'] for t in group),sum(t['mse0']-t['mse1'] for t in group)])
g=np.array(G,dtype=float); results=[]
if len(g):
    rng=np.random.default_rng(13301); idx=rng.integers(0,len(g),size=(10000,len(g)))
    bg=g[idx].sum(axis=1); bootstrap=bg[:,1:]/bg[:,[0]]
    rng=np.random.default_rng(13302); signs=rng.choice(np.array([-1,1]),size=(20000,len(g))); flipped=signs@g[:,1:]/g[:,0].sum()
    observed=g[:,1:].sum(axis=0)/g[:,0].sum()
    for i,name in enumerate(('mae','mse')):
        p=(1+int(np.sum(np.abs(flipped[:,i])>=abs(observed[i])-1e-12)))/20001
        results.append(dict(metric=name,gain=float(observed[i]),ci=list(map(float,np.quantile(bootstrap[:,i],[.025,.975]))),p=p))
else:
    results=[dict(metric=x,gain=None,ci=None,p=1.0) for x in ('mae','mse')]
order=sorted(range(2),key=lambda i:results[i]['p']);bh=by=1.
for rank in (2,1):
    i=order[rank-1];bh=min(bh,2*results[i]['p']/rank);by=min(by,3*results[i]['p']/rank);results[i].update(bh=bh,by=by)
out=dict(source_sha256=hashlib.sha256(raw).hexdigest(),source_team_count=len(data['teams']),excluded=excluded,discovery=summary(discovery),validation=summary(validation),seasons=seasons,tests=results,team_results=teams,method='Postgame known official team clock; all floors simulated from official matched seconds; prior web extracts and match decisions reused.')
(P/'results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='team_results'},indent=2))
