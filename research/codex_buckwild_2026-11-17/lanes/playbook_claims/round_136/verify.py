from pathlib import Path
import json,hashlib,math,subprocess
p=Path(__file__).resolve().parent
root=Path('/workspace/master-betting')
d=json.loads((p/'results.json').read_text()); checks=[]
def ck(name,condition):
 checks.append(name)
 if not condition: raise AssertionError(name)
ck('prereg_commit', subprocess.check_output(['git','show',f"{d['prereg_commit']}:{(p/'PREREG.md').relative_to(root)}"])==(p/'PREREG.md').read_bytes())
for source,digest in d['sources'].items(): ck('hash '+source,hashlib.sha256((root/source).read_bytes()).hexdigest()==digest)
ps=d['multiplicity']['p'];m=4
ck('family',len(ps)==m and d['family_m']==m and ps[2:]==[1.,1.])
for label,factor in [('BH',1),('BY',sum(1/i for i in range(1,m+1)))]:
 order=sorted(range(m),key=lambda i:ps[i]);q=[None]*m;v=1
 for r in range(m-1,-1,-1):
  i=order[r];v=min(v,ps[i]*m*factor/(r+1));q[i]=v
 ck(label,all(abs(a-b)<1e-12 for a,b in zip(q,d['multiplicity'][label])))
for f in ['1','2']:
 obj=d['predictive'][f];ss=obj['splits'];pool=ss['pooled'];seasons=[ss['2024-25'],ss['2025-26']]
 ck(f+' sample',pool['n']==sum(s['n'] for s in seasons) and pool['games']==sum(s['games'] for s in seasons))
 for k,s in ss.items():
  ck(f+' '+k+' gain',abs(s['gain']-(s['baseline_ll']-s['challenger_ll']))<1e-12)
  ck(f+' '+k+' bounds',0<=s['hit']<=1 and 0<=s['missing_share_mean']<=1 and 0<=s['missing_share_positive']<=s['n'] and s['ci95_date'][0]<=s['ci95_date'][1] and s['ci95_game'][0]<=s['ci95_game'][1])
 expected=all(s['games']>=100 and s['dates']>=30 and s['gain']>0 for s in seasons) and pool['ci95_date'][0]>0 and pool['ci95_game'][0]>0 and d['multiplicity']['BY'][int(f)-1]<.10
 ck(f+' gate',expected==obj['lead'])
out={'checks_passed':len(checks),'checks':checks,'limits':'Accounting and source hashes only; no independent feature reconstruction, model refit, randomization, input vintage, game identity, or execution verification.'}
(p/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
