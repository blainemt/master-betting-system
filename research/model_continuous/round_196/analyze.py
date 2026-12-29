#!/usr/bin/env python3
"""Frozen, exposed paper-allocation calculation; no external access."""
from collections import defaultdict
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
import hashlib, json
import numpy as np
from scipy.optimize import minimize

root=Path('research/model_continuous/round_196')
source=Path('research/model_continuous/round_194/legs.jsonl')
rows=[json.loads(x) for x in source.open()]
paired=sorted((r for r in rows if r['status']=='graded' and r.get('p') is not None and r.get('ask') is not None), key=lambda r:(r['ticket'],r['leg_index']))
unique={}
for r in paired: unique.setdefault((r['ticket_date_pt'],r['ticker'],r['side']),r)
selected=[]
for r in unique.values():
 p,a=float(r['p']),float(r['ask'])
 if not (r.get('game') and 0<a<1 and 0<=p<.95): continue
 x=Decimal(str(r['ask']))
 fee=float((Decimal('100')*Decimal('.07')*x*(1-x)).to_integral_value(rounding=ROUND_CEILING)/100)
 c=a+fee
 if c<1 and p>c: selected.append({'date':r['ticket_date_pt'],'ticker':r['ticker'],'side':r['side'],'game':r['game'],'p':p,'ask':a,'cost':c,'hit':int(r['hit'])})
assert selected
by_day=defaultdict(list)
for r in selected: by_day[r['date']].append(r)
daily=[]
for day,rr in sorted(by_day.items()):
 p=np.array([r['p'] for r in rr]); a=np.array([r['ask'] for r in rr]); c=np.array([r['cost'] for r in rr]); y=np.array([r['hit'] for r in rr]); g=np.array([r['game'] for r in rr]); n=len(rr)
 raw=(p-a)*c; base=raw/raw.sum()
 J=np.where(g[:,None]==g[None,:],1-np.maximum(p[:,None],p[None,:]),(1-p[:,None])*(1-p[None,:]))
 eig=float(np.linalg.eigvalsh(J).min()); assert eig > -1e-8
 Q=J/(c[:,None]*c[None,:]); gain=(p-c)/c
 def obj(w): return float(-gain@w + .2*w@Q@w)
 def jac(w): return -gain+.4*Q@w
 opt=minimize(obj,base,jac=jac,method='SLSQP',bounds=[(0.,1.)]*n,constraints={'type':'eq','fun':lambda w:w.sum()-1,'jac':lambda w:np.ones(n)},options={'ftol':1e-10,'maxiter':1000})
 w=opt.x
 assert opt.success and np.all(np.isfinite(w)) and w.min()>-1e-8 and abs(w.sum()-1)<1e-8 and obj(w)<=obj(base)+1e-7,(day,opt.message)
 def report(v):
  return {'return':float(v@(y/c-1)),'max_game_share':float(max(v[g==game].sum() for game in set(g))),'scenario_miss_exposure':float((v/c)@(1-p)),'scenario_squared_miss':float(v@Q@v),'objective':obj(v)}
 for row,b,v in zip(rr,base,w): row.update(base_weight=float(b),candidate_weight=float(v))
 daily.append({'date':day,'n':n,'games':len(set(g)),'hits':int(y.sum()),'base':report(base),'candidate':report(w),'optimizer_iterations':int(opt.nit),'min_scenario_eigenvalue':eig})
rng=np.random.default_rng(196); idx=rng.integers(0,len(daily),size=(5000,len(daily)))
delta=np.array([d['candidate']['return']-d['base']['return'] for d in daily]); p=np.array([r['p'] for r in selected]); a=np.array([r['ask'] for r in selected]); y=np.array([r['hit'] for r in selected]); pc=np.clip(p,.001,.999); ac=np.clip(a,.001,.999)
out={'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'prereg_sha256':hashlib.sha256((root/'PREREG.md').read_bytes()).hexdigest(),'paired_occurrences':len(paired),'paired_unique':len(unique),'paired_games':len({r['game'] for r in unique.values() if r.get('game')}),'selected_n':len(selected),'selected_games':len({r['game'] for r in selected}),'selected_dates':len(daily),'selected_hits':int(y.sum()),'mean_p':float(p.mean()),'mean_ask':float(a.mean()),'brier_model_minus_ask':float(np.mean((p-y)**2-(a-y)**2)),'logloss_model_minus_ask':float(np.mean(-y*np.log(pc)-(1-y)*np.log1p(-pc)+y*np.log(ac)+(1-y)*np.log1p(-ac))),'mean_base_return':float(np.mean([d['base']['return'] for d in daily])),'mean_candidate_return':float(np.mean([d['candidate']['return'] for d in daily])),'candidate_minus_base':float(delta.mean()),'date_bootstrap_95':np.quantile(delta[idx].mean(axis=1),[.025,.975]).tolist(),'mean_base_max_game_share':float(np.mean([d['base']['max_game_share'] for d in daily])),'mean_candidate_max_game_share':float(np.mean([d['candidate']['max_game_share'] for d in daily])),'mean_base_scenario_miss_exposure':float(np.mean([d['base']['scenario_miss_exposure'] for d in daily])),'mean_candidate_scenario_miss_exposure':float(np.mean([d['candidate']['scenario_miss_exposure'] for d in daily])),'daily':daily}
(root/'allocations.json').write_text(json.dumps(selected,indent=2)+'\n'); (root/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n'); print(json.dumps(out,indent=2,sort_keys=True))
