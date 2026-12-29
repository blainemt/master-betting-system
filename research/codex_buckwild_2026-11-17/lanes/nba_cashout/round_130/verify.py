#!/usr/bin/env python3
"""Reconcile aggregate R130 results independently; no source rows or venue data."""
import json, math, subprocess
from pathlib import Path
p=Path(__file__).resolve().parent
r=json.loads((p/'results.json').read_text())
checks={}
def check(name,condition): checks[name]=bool(condition)
def near(a,b): return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)
rel='research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_130/PREREG.md'
b=subprocess.check_output(['git','show',r['prereg_commit']+':'+rel])
check('prereg_bytes',b==(p/'PREREG.md').read_bytes())
check('test_counts',r['tests_planned']==4 and r['diagnostic_tests_run']==2 and r['economic_tests_run']==0)
a,b=r['seasons']['2025'],r['seasons']['2026']; c=r['pooled']
check('pairs_sum',a['pairs']+b['pairs']==c['pairs'])
check('dates_sum',a['dates']+b['dates']==c['dates'])
check('wins_sum',a['joint_wins']+b['joint_wins']==c['joint_wins'])
for name,x in [('2025',a),('2026',b),('pooled',c)]:
 check(name+'_observed',near(x['joint_observed'],x['joint_wins']/x['pairs']))
 check(name+'_calibration',near(x['joint_calibration'],x['joint_observed']-x['mean_joint_prediction']))
 check(name+'_bounds',all(0<=x[k]<=1 for k in ('joint_observed','mean_joint_prediction','leg_predicted','leg_observed','joint_brier')) and x['joint_log_loss']>=0)
 for endpoint in ('joint_inference','residual_inference'):
  ci=x[endpoint]['ci_95']; check(name+'_'+endpoint+'_ci',len(ci)==2 and ci[0]<=ci[1] and all(math.isfinite(v) for v in ci))
for key in ['mean_joint_prediction','joint_observed','joint_calibration','leg_predicted','leg_observed','residual_cross_product','joint_log_loss','joint_brier']:
 check('pooled_'+key,near(c[key],(a[key]*a['pairs']+b[key]*b['pairs'])/c['pairs']))
ps=[c['joint_inference']['p_two_sided'],c['residual_inference']['p_two_sided'],1.,1.]
def adjust(p,factor):
 idx=sorted(range(len(p)),key=lambda j:p[j]);out=[0.]*len(p);running=1.
 for rank in range(len(p),0,-1):
  j=idx[rank-1];running=min(running,p[j]*len(p)*factor/rank);out[j]=running
 return out
for label,expected in [('bh_q',adjust(ps,1)),('by_q',adjust(ps,sum(1/i for i in range(1,5))) )]:
 check(label,all(near(x,y) for x,y in zip(r[label],expected)))
for i,(metric,inf) in enumerate([('joint_calibration','joint_inference'),('residual_cross_product','residual_inference')]):
 ci=c[inf]['ci_95'];gate=a[metric]*b[metric]>0 and ci[0]*ci[1]>0 and r['by_q'][i]<.05
 check('gate_'+str(i),gate==r['diagnostic_gates'][i])
out={'checks':checks,'passed':sum(checks.values()),'total':len(checks),'scope':'Aggregate arithmetic, q values, gates and prereg bytes only; not source validation, bootstrap reproducibility, game timing, execution or finality.'}
(p/'verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,indent=2))
if not all(checks.values()): raise SystemExit(1)
