from pathlib import Path
import json, hashlib, math
P=Path(__file__).resolve().parent
root=Path('/workspace/master-betting')
r=json.loads((P/'results.json').read_text())
checks={}
checks['prereg_commit']=r['prereg_commit']=='424276955'
checks['family_size']=r['family_m']==4 and len(r['multiplicity']['p'])==4 and r['multiplicity']['p'][2:]==[1.,1.]
for floor in ('1','2'):
 d=r['predictive'][floor]['splits']; a=d['2024-25'];b=d['2025-26'];c=d['pooled'];n=a['n']+b['n']
 checks[f'{floor}_count']=n==c['n'] and a['games']+b['games']==c['games'] and a['dates']+b['dates']==c['dates']
 for key in ('hit','baseline_mean','challenger_mean','baseline_ll','challenger_ll','baseline_brier','challenger_brier','gain'):
  checks[f'{floor}_{key}']=math.isclose((a[key]*a['n']+b[key]*b['n'])/n,c[key],rel_tol=1e-11,abs_tol=1e-11)
 checks[f'{floor}_gain_identity']=math.isclose(c['baseline_ll']-c['challenger_ll'],c['gain'],abs_tol=1e-12)
 checks[f'{floor}_interaction_bounds']=0<=c['interaction_mean']<=1
 checks[f'{floor}_lead']=r['predictive'][floor]['lead']==(all(d[k]['games']>=100 and d[k]['dates']>=30 and d[k]['gain']>0 for k in ('2024-25','2025-26')) and c['ci95_date'][0]>0 and c['ci95_game'][0]>0 and r['multiplicity']['BY'][int(floor)-1]<.10)
p=r['multiplicity']['p'];m=len(p); order=sorted(range(m),key=lambda i:p[i]);
for label,fac in [('BH',1),('BY',sum(1/i for i in range(1,m+1)))]:
 q=[None]*m;running=1.
 for rank in range(m,0,-1):
  i=order[rank-1];running=min(running,p[i]*m*fac/rank);q[i]=running
 checks[label]=all(abs(x-y)<1e-12 for x,y in zip(q,r['multiplicity'][label]))
# Independent hashes without retaining more than one small block at a time.
for filename,digest in r['sources'].items():
 h=hashlib.sha256()
 with (root/filename).open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 checks['hash_'+filename]=h.hexdigest()==digest
out={'checks':checks,'all_pass':all(checks.values()),'scope':'Checks source hashes, reported accounting, weighted seasonal metrics, lead logic and BH/BY arithmetic; does not reconstruct features, refit, rerun bootstraps, authenticate historical vintages, or validate quotes.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
assert out['all_pass']
