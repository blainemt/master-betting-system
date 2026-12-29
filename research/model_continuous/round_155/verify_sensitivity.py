#!/usr/bin/env python3
"""Independently verify each changed-row event prefix and loss arithmetic."""
import csv,gzip,json,math
from pathlib import Path
root=Path('research/model_continuous/round_155')
with gzip.open(root/'changed_rows.csv.gz','rt') as f: changed=list(csv.DictReader(f))
wanted={(r['gid'],r['pid'],r['market'],r['bucket']):r for r in changed}
assert len(wanted)==len(changed)==15
saved={}
with gzip.open('research/model_continuous/round_125/live_clock_rows.csv.gz','rt') as f:
 for r in csv.DictReader(f):
  key=tuple(r[z] for z in ('gid','pid','market','bucket'))
  if key in wanted: saved[key]=r
assert set(saved)==set(wanted)
def tail(lam,k):
 if k<=0:return 1.
 return max(0.,1.-sum(math.exp(-lam)*lam**j/math.factorial(j) for j in range(k)))
def prob(c,k,mu,t):
 if c>=k:return (1.,1.)
 return tail(mu,k)/tail(mu,c),tail(mu*t/48.,k-c)
def loss(p,y):
 p=min(.999,max(.001,p)); return -math.log(p if y else 1-p)
for key,row in wanted.items():
 old=saved[key]; gid,pid,market,bucket=key; p=Path('data/nba_factors/summary_slim')/(gid+'.json'); plays=json.loads(p.read_text())['plays']
 ph=pa=0; n=0; found=False
 for e in plays:
  h=e.get('h'); a=e.get('a'); txt=e.get('x') or ''; low=txt.lower(); ids=e.get('ath') or []
  if ids and str(ids[0])==pid and ' makes ' in txt and 'free throw' not in low and 'three point' not in low and 'three pointer' not in low and all(isinstance(v,(int,float)) for v in (h,a,ph,pa)) and ((h-ph,a-pa) in ((3,0),(0,3))): n+=1
  per=e.get('p'); c=str(e.get('c')); sec=None
  try:
   cparts=c.split(':'); sec=60*int(cparts[0])+float(cparts[1]) if len(cparts)==2 else float(c)
  except ValueError:pass
  target=(bucket in ('Q1','Q2','Q3') and per==int(bucket[1]) and e.get('t')=='End Period') or (bucket=='Q4_last6' and per==4 and sec is not None and 0<sec<=360)
  if target:found=True; break
  ph=h; pa=a
 assert found and n==int(row['adjusted'])-int(row['current'])==1
 c=int(old['current']); k=int(old['threshold']); mu=float(old['pregame_mean']); t=float(old['remaining']); y=int(old['y'])
 pi,pc=prob(c,k,mu,t); ai,ac=prob(c+n,k,mu,t)
 assert abs(pi-float(old['p_ignore']))<1e-9 and abs(pc-float(old['p_clock']))<1e-9
 assert abs(ai-float(row['new_ignore']))<1e-9 and abs(ac-float(row['new_clock']))<1e-9
 assert abs(((ac-y)**2-(ai-y)**2)-float(row['new_b']))<1e-9
 assert abs((loss(ac,y)-loss(ai,y))-float(row['new_l']))<1e-9
res=json.loads((root/'shot_sensitivity.json').read_text()); delta_b=math.fsum(float(x['new_b'])-float(x['old_b']) for x in changed)/res['overall']['n']; delta_l=math.fsum(float(x['new_l'])-float(x['old_l']) for x in changed)/res['overall']['n']
assert abs(delta_b-res['overall']['change_in_brier_delta'])<1e-12 and abs(delta_l-res['overall']['change_in_logloss_delta'])<1e-12
out={'independently_verified_changed_rows':len(changed),'changed_games':len({r['gid'] for r in changed}),'changed_player_games':len({(r['gid'],r['pid']) for r in changed}),'brier_change':delta_b,'logloss_change':delta_l,'method':'Reparsed saved source PBP for every changed prefix; independently computed Poisson tails and losses and matched to original rows.'}
(root/'sensitivity_verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
