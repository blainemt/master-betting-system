#!/usr/bin/env python3
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
import hashlib,json,subprocess
from pathlib import Path
from collections import Counter
import numpy as np
from scipy.stats import rankdata
P=Path(__file__).resolve().parent
root=P.parents[4]
reg=P/'PREREG.md'
hash_commit=subprocess.check_output(['git','log','-1','--format=%H','--',str(reg.relative_to(root))],cwd=root,text=True).strip()
assert hash_commit.startswith('98688c7a1') and subprocess.check_output(['git','show',hash_commit+':'+str(reg.relative_to(root))],cwd=root)==reg.read_bytes()
source=P.parent/'round_132'/'results.json'; selection=P.parent/'round_132'/'selection.json'
data=json.loads(source.read_bytes()); selected={x['game_id']:x for x in json.loads(selection.read_bytes())}
seasons=['2022-23','2023-24','2024-25','2025-26']; teams=[]; excluded=Counter()
for t in data['teams']:
 s=t['season']; a=selected[t['game_id']]; assert s in seasons and s==a['season'] and f'{s[:4]}1001'<=a['date']<=f'{int(s[:4])+1}0630'
 n=t['official_players']; m=t['matched']; total=t['official_total_seconds']
 if t['missing'] or t['unresolved'] or len(m)!=n: excluded['incomplete_or_unresolved']+=1;continue
 if abs(sum(z['seconds'] for z in m)-total)>5: excluded['team_clock_mismatch']+=1;continue
 v=np.array([z['seconds'] for z in m],dtype=float); f=np.floor(v/60)*60; residual=total-f.sum()
 if not 0<=residual<=59*n: excluded['infeasible_constraint']+=1;continue
 rank=rankdata(f,method='average'); x=(rank-rank.mean())/n; off=residual/n
 assert abs(x.sum())<1e-12
 teams.append({'game':t['game_id'],'season':s,'team':t['team'],'v':v,'f':f,'x':x,'off':off,'total':total})
disc=[t for t in teams if t['season'] in seasons[:2]]; valid=[t for t in teams if t['season'] in seasons[2:]]
assert disc and valid
num=sum(np.dot(t['x'],t['v']-t['f']-t['off']) for t in disc); den=sum(np.dot(t['x'],t['x']) for t in disc); beta=float(np.clip(num/den if den else 0,-30,30))
rows=[]
for t in teams:
 b=t['f']+t['off']; c=b+beta*t['x']; e0=b-t['v'];e1=c-t['v']; assert abs(c.sum()-t['total'])<1e-8
 rows.append({'game':t['game'],'season':t['season'],'team':t['team'],'n':len(b),'offset':t['off'],'mae0':float(abs(e0).sum()),'mae1':float(abs(e1).sum()),'mse0':float((e0**2).sum()),'mse1':float((e1**2).sum()),'infeasible':int(((c-t['f']<0)|(c-t['f']>59)).sum()),'max_clock_error':float(abs(c.sum()-t['total']))})
def summary(a):
 n=sum(t['n'] for t in a)
 if not n:return {'players':0,'teams':0,'games':0}
 return {'players':n,'teams':len(a),'games':len({t['game'] for t in a}),'baseline_mae':sum(t['mae0'] for t in a)/n,'challenger_mae':sum(t['mae1'] for t in a)/n,'baseline_mse':sum(t['mse0'] for t in a)/n,'challenger_mse':sum(t['mse1'] for t in a)/n,'infeasible':sum(t['infeasible'] for t in a)}
v=[t for t in rows if t['season'] in seasons[2:]]; games=sorted({t['game'] for t in v}); g=[]
for game in games:
 z=[t for t in v if t['game']==game];g.append([sum(t['n'] for t in z),sum(t['mae0']-t['mae1'] for t in z),sum(t['mse0']-t['mse1'] for t in z)])
g=np.array(g);obs=g[:,1:].sum(axis=0)/g[:,0].sum();rng=np.random.default_rng(13401); idx=rng.integers(0,len(g),(10000,len(g))); z=g[idx].sum(axis=1); boot=z[:,1:]/z[:,[0]]
rng=np.random.default_rng(13402); signs=rng.choice([-1,1],(20000,len(g)));flips=signs@g[:,1:]/g[:,0].sum()
tests=[]
for i,name in enumerate(['mae','mse']):
 tests.append({'metric':name,'gain':float(obs[i]),'ci':list(map(float,np.quantile(boot[:,i],[.025,.975]))),'p':(1+int((np.abs(flips[:,i])>=abs(obs[i])-1e-12).sum()))/20001})
bh=by=1
for rank in (2,1):
 i=sorted(range(2),key=lambda j:tests[j]['p'])[rank-1];bh=min(bh,2*tests[i]['p']/rank);by=min(by,3*tests[i]['p']/rank);tests[i].update(bh=bh,by=by)
out={'prereg_commit':hash_commit,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'selection_sha256':hashlib.sha256(selection.read_bytes()).hexdigest(),'excluded':dict(excluded),'fit':{'numerator':float(num),'denominator':float(den),'beta':beta},'discovery':summary([t for t in rows if t['season'] in seasons[:2]]),'validation':summary(v),'seasons':{s:summary([t for t in rows if t['season']==s]) for s in seasons},'tests':tests,'teams':rows}
(P/'results.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps({k:v for k,v in out.items() if k!='teams'},indent=2))
