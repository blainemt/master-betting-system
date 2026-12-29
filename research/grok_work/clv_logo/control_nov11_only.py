"""Control (pre-stated before running, ~00:55 PT): the positive slope could be mid noise reverting (p-m0 correlates with -noise in m0).
Baseline predictor b = mean of earlier same-day no-vig mids for the same line (before quote_at) minus m0.
Fit delta ~ a + s1*x + s2*b (OLS). Model info SURVIVES iff s1 game-cluster CI excludes 0 (>0). Rows lacking earlier mids dropped."""
import json,random
exec(open('run_with_nov11.py').read().split("out={};allp=[]")[0])
def ols2(X):
    import numpy as np
    A=np.array([[1,x,b] for x,b,_ in X]);y=np.array([d for *_,d in X]);return np.linalg.lstsq(A,y,rcond=None)[0]
P={'2026-11-11':P['2026-11-11']}
rows=[];per={}
for d,f in P.items():
    R=[json.loads(l) for l in gzip.open(f,'rt')];T={g:tip(g) for g in {r['g'] for r in R}}
    nd=(datetime.fromisoformat(d)+timedelta(days=1)).strftime('%Y-%m-%d');Q={}
    for eid,mk,sel,line,price,fa,pl in c.execute("select event_id,market,selection,line,price,fetched_at,player from quotes where book='Kalshi' and league='nba' and market like 'PROP:%' and pregame=1 and fetched_at>=? and fetched_at<?",(d+'T12',nd+'T08')):
        if eid not in T or datetime.fromisoformat(fa)>T[eid]-timedelta(minutes=5):continue
        Q.setdefault((eid,mk,norm(pl or ''),line),{}).setdefault(fa[:16],{})[sel]=price
    for r in R:
        S=Q.get((r['g'],r['market'],norm(r['player']),r['line']));qa=r['quote_at'][:16]
        if not S:continue
        mids=sorted((ts,s['over']/(s['over']+s['under'])) for ts,s in S.items() if s.get('over') and s.get('under') and 0<s['over']<1 and 0<s['under']<1)
        early=[m for ts,m in mids if ts<qa];late=[(ts,m) for ts,m in mids if ts>qa]
        if not early or not late:continue
        rows.append((r['g'],r['p']-r['m'],sum(early)/len(early)-r['m'],late[-1][1]-r['m']));per[d]=per.get(d,0)+1
G={};[G.setdefault(g,[]).append((x,b,y)) for g,x,b,y in rows];gs=list(G);random.seed(7);bs=[]
for _ in range(2000):
    s=[random.choice(gs) for _ in gs];bs.append(ols2([p for g in s for p in G[g]]))
co=ols2([p for g in gs for p in G[g]]);s1=sorted(b[1] for b in bs);s2=sorted(b[2] for b in bs)
out=dict(n=len(rows),per_date=per,games=len(gs),s1_model=round(co[1],4),s1_ci=[round(s1[50],4),round(s1[1949],4)],s2_baseline=round(co[2],4),s2_ci=[round(s2[50],4),round(s2[1949],4)],survives=bool(s1[50]>0));out={k:(float(v) if hasattr(v,"dtype") else v) for k,v in out.items()}
json.dump(out,open('control_nov11_only.json','w'),indent=1);print(json.dumps(out,indent=1))
