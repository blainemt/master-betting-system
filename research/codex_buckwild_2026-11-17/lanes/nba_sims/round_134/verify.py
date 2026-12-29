#!/usr/bin/env python3
import itertools,json,math,hashlib
from pathlib import Path
P=Path(__file__).resolve().parent
out=json.loads((P/'results.json').read_text()); raw=(P.parent/'round_132'/'results.json').read_bytes(); assert hashlib.sha256(raw).hexdigest()==out['source_sha256']
data=json.loads(raw); rec=[]
for t in data['teams']:
 m=t['matched']; n=t['official_players']; total=t['official_total_seconds']
 if t['missing'] or t['unresolved'] or len(m)!=n or abs(sum(z['seconds'] for z in m)-total)>5:continue
 s=[z['seconds'] for z in m]; f=[60*(v//60) for v in s]; residual=total-sum(f)
 if not 0<=residual<=59*n:continue
 # Mean tied rank with a separate count-based implementation.
 x=[(sum(v<w for v in f)+(sum(v==w for v in f)+1)/2-(n+1)/2)/n for w in f]
 rec.append((t,s,f,x,residual/n))
fit=[r for r in rec if r[0]['season'] in ('2022-23','2023-24')]
num=sum(x*(s-f-off) for t,ss,ff,xx,off in fit for s,f,x in zip(ss,ff,xx)); den=sum(x*x for t,ss,ff,xx,off in fit for x in xx)
beta=max(-30,min(30,num/den));assert math.isclose(beta,out['fit']['beta'],abs_tol=1e-12)
v=[r for r in rec if r[0]['season'] in ('2024-25','2025-26')]; games=sorted({r[0]['game_id'] for r in v}); diffs={g:[0.,0.,0] for g in games}; infeasible=0
for t,ss,ff,xx,off in v:
 for s,f,x in zip(ss,ff,xx):
  b=f+off;c=b+beta*x; a=diffs[t['game_id']];a[0]+=abs(b-s)-abs(c-s);a[1]+=(b-s)**2-(c-s)**2;a[2]+=1;infeasible+=not (0<=c-f<=59)
N=sum(a[2] for a in diffs.values())
for j in range(2):
 gain=sum(a[j] for a in diffs.values())/N;assert math.isclose(gain,out['tests'][j]['gain'],abs_tol=1e-12)
 vals=[diffs[g][j] for g in games]; observed=abs(sum(vals)); extreme=sum(abs(sum(v*s for v,s in zip(vals,signs)))>=observed-1e-10 for signs in itertools.product((-1,1),repeat=len(vals))); out['tests'][j]['exact_p_independent']=extreme/(2**len(vals))
assert infeasible==out['validation']['infeasible']
print(json.dumps({'beta':beta,'validation_games':len(games),'validation_players':N,'infeasible':infeasible,'exact_sign_flip_p':[x['exact_p_independent'] for x in out['tests']],'checks':'rank fit and validation gains independently reconstructed; exact sign flips enumerated; no bootstrap or source authentication'},indent=2))
