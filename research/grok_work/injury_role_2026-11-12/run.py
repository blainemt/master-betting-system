"""PRE-STATED (2026-11-12 01:15 PT, before looking at outcomes by tag): on frozen Nov 11 panel,
H: legs on injury-tagged players (injury field non-empty, e.g. Day-To-Day/Questionable) have worse model-vs-market LL than untagged.
Rule R = market mid if injury-tagged else 50/50 blend. Success iff LL(R)-LL(5050) game-bootstrap 95% CI < 0. No fitting; paper only."""
import sys,gzip,json,math,random
ROOT='/workspace/master-betting';sys.argv=['x','2026-11-11',f'{ROOT}/research/grok_work/daily_panel/panel_2026-11-11_frozen.jsonl.gz']
exec(open(f'{ROOT}/research/grok_work/lateout_retro/analyze.py').read().split("Q=('")[0])
cl=lambda p:min(1-1e-4,max(1e-4,p))
R=[json.loads(l) for l in gzip.open(sys.argv[2],'rt')];B={g:box(g) for g in {r['g'] for r in R}};rows=[]
for r in R:
    s=B[r['g']].get(r['player'])
    if s is None:continue
    r['y']=int(s[r['market'].replace('PROP:','')]>=math.ceil(r['line']));r['p']=cl(r['p']);r['m']=cl(r['m']);r['tag']=r.get('injury') not in (None,'','Not listed');r['min']=s.get('min') or s.get('minutes');rows.append(r)
def boot(X,f,seed=32):
    G={};[G.setdefault(r['g'],[]).append(f(r)) for r in X];gs=list(G);random.seed(seed);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];v=[z for g in s for z in G[g]];bs.append(sum(v)/len(v))
    bs.sort();return round(sum(z for g in gs for z in G[g])/len(X),4),[round(bs[50],4),round(bs[1949],4)]
out={'n':len(rows),'tagged':sum(r['tag'] for r in rows),'injury_values':sorted({str(r.get('injury')) for r in rows})}
for k,X in (('tagged',[r for r in rows if r['tag']]),('untagged',[r for r in rows if not r['tag']])):
    if X:out[k]={'n':len(X),'model_minus_mkt':boot(X,lambda r:ll(r['p'],r['y'])-ll(r['m'],r['y'])),'5050_minus_mkt':boot(X,lambda r:ll((r['p']+r['m'])/2,r['y'])-ll(r['m'],r['y']))}
Rf=lambda r:r['m'] if r['tag'] else (r['p']+r['m'])/2
out['R_minus_5050']=boot(rows,lambda r:ll(Rf(r),r['y'])-ll((r['p']+r['m'])/2,r['y']))
out['success']=out['R_minus_5050'][1][1]<0
mm=[(r['projected_minutes'],float(r['min'])) for r in rows if r.get('projected_minutes') and r['min'] not in (None,'')]
for k in (True,False):
    e=[abs(a-float(b)) for (a,b),r in zip([(r['projected_minutes'],r['min']) for r in rows],rows) if r['tag']==k and r.get('projected_minutes') and r['min'] not in (None,'')]
    out[f'min_mae_tag_{k}']=(round(sum(e)/len(e),2),len(e)) if e else None
json.dump(out,open('result.json','w'),indent=1);print(json.dumps(out,indent=1))
