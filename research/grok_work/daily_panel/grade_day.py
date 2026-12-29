"""Grade one frozen panel on the registered Nov 11 tests (no fitting). Usage: python3 grade_day.py DATE PANEL.jsonl.gz
Tests (PROTOCOL_2026-11-11 + amendments): (A) LL of model / market / 50/50 / form C c=0.10 / minutes-gap rule, market = incumbent;
(B) big-gap legs (model side ≥0.70, gap ≥0.10): hit vs model vs market; (C) agreement legs (gap <0.10) hit − ask; (D) CLV slope + noise control.
Needs ESPN boxes in data/raw/nba_v2/box for every game. Paper only, read-only DB."""
import sys,gzip,json,math,random,sqlite3,unicodedata,re
from datetime import datetime,timedelta
ROOT='/workspace/master-betting';DATE,PANEL=sys.argv[1],sys.argv[2]
exec(open(f'{ROOT}/research/grok_work/lateout_retro/analyze.py').read().split("Q=('")[0])
L=lambda p:math.log(p/(1-p));S=lambda x:1/(1+math.exp(-x));cl=lambda p:min(1-1e-4,max(1e-4,p))
R=[json.loads(l) for l in gzip.open(PANEL,'rt')];B={g:box(g) for g in {r['g'] for r in R}};rows=[]
for r in R:
    s=B[r['g']].get(r['player'])
    if s is None:continue
    r['y']=int(s[r['market'].replace('PROP:','')]>=math.ceil(r['line']));r['p']=cl(r['p']);r['m']=cl(r['m']);rows.append(r)
def boot(X,f,seed=32):
    G={};[G.setdefault(r['g'],[]).append(f(r)) for r in X];gs=list(G);random.seed(seed);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];v=[z for g in s for z in G[g]];bs.append(sum(v)/len(v))
    bs.sort();return round(sum(z for g in gs for z in G[g])/len(X),4),[round(bs[50],4),round(bs[1949],4)]
out={'date':DATE,'n':len(rows),'games':len({r['g'] for r in rows})}
cols={'model':lambda r:r['p'],'market':lambda r:r['m'],'5050':lambda r:(r['p']+r['m'])/2,
      'mgap_rule':lambda r:r['m'] if (r.get('gap') is not None and abs(r['gap'])>=3) else r['p']}
out['A']={k:round(sum(ll(f(r),r['y']) for r in rows)/len(rows),4) for k,f in cols.items()}
out['A']['5050_minus_market']=boot(rows,lambda r:ll((r['p']+r['m'])/2,r['y'])-ll(r['m'],r['y']))
legs=[]
for r in rows:
    for ps,ms,ys,a in ((r['p'],r['m'],r['y'],r['over_ask']),(1-r['p'],1-r['m'],1-r['y'],r['under_ask'])):
        if ps>=0.70:legs.append(dict(g=r['g'],p=ps,m=ms,y=ys,a=a,big=ps-ms>=0.10))
def ls(X):
    n=len(X);return dict(n=n,hit=round(sum(x['y'] for x in X)/n,3),model=round(sum(x['p'] for x in X)/n,3),mkt=round(sum(x['m'] for x in X)/n,3),ask=round(sum(x['a'] for x in X)/n,3)) if n else dict(n=0)
big=[x for x in legs if x['big']];sm=[x for x in legs if not x['big']]
out['B']=dict(big=ls(big),hit_minus_model=boot(big,lambda x:x['y']-x['p']) if big else None,confirm=None)
if big:out['B']['confirm']=bool(out['B']['hit_minus_model'][1][1]<0)
out['C']=dict(agree=ls(sm),hit_minus_ask=boot(sm,lambda x:x['y']-x['a']) if sm else None)
json.dump(out,open(f'grade_{DATE}.json','w'),indent=1);print(json.dumps(out,indent=1))
print('CLV (test D): run ../clv_logo/run.py/control.py with this panel added to P once closing quotes exist.')
