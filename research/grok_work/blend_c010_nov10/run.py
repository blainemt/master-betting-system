"""Nov 10 grade of fixed (unfitted) blends on Grok's own frozen pregame panel (sha e8ddbcd9, 20:36 UTC, all 6 games).
Columns: model p, market m (no-vig asks), 50/50 (p+m)/2, form C c=0.10: q=p+min(1,|p-m|/0.10)*(m-p). Paper only.
Criterion (stated before running; formulas fixed by calibaudit_58/coach66): blend beats model LL with game-cluster CI excluding 0."""
import json,math,random,sys,io,contextlib
sys.path.insert(0,'../minutes_gap_shrink_2026-11-10');import os
os.chdir('../minutes_gap_shrink_2026-11-10');buf=io.StringIO()
with contextlib.redirect_stdout(buf):exec(open('grade_nov10.py').read())
os.chdir('../blend_c010_nov10')
def ll(p,y):p=min(1-1e-6,max(1e-6,p));return -(y*math.log(p)+(1-y)*math.log(1-p))
C=lambda p,m:p+min(1,abs(p-m)/0.10)*(m-p)
cols={'model':lambda r:r['p'],'market':lambda r:r['m'],'b5050':lambda r:(r['p']+r['m'])/2,'formC':lambda r:C(r['p'],r['m'])}
def score(R):return {k:sum(ll(f(r),r['y']) for r in R)/len(R) for k,f in cols.items()}
def brier(R):return {k:sum((f(r)-r['y'])**2 for r in R)/len(R) for k,f in cols.items()}
games=sorted({r['g'] for r in rows});byg={g:[r for r in rows if r['g']==g] for g in games}
rng=random.Random(32);bs={k:[] for k in ('b5050','formC','market')}
for _ in range(2000):
    R=[x for g in (rng.choice(games) for _ in games) for x in byg[g]];s=score(R)
    for k in bs:bs[k].append(s[k]-s['model'])
ci={k:sorted(v)[50:1950:1899] for k,v in bs.items()}
pg={g:{k:round(v,4) for k,v in score(byg[g]).items()} for g in games}
mid=[r for r in rows if 0.15<r['p']<0.85]
out=dict(n=len(rows),games=len(games),LL=score(rows),Brier=brier(rows),dLL_vs_model_CI95=ci,
 per_game=pg,wins_vs_model={k:sum(pg[g][k]<pg[g]['model'] for g in games) for k in ('b5050','formC','market')},
 midrange=dict(n=len(mid),LL=score(mid)),ex_NY_MIA_UTAH=score([r for r in rows if r['team'] not in('NY','MIA','UTAH')]))
out['success']={k:ci[k][1]<0 for k in ('b5050','formC')}
json.dump(out,open('result.json','w'),indent=1);print(json.dumps(out,indent=1))
