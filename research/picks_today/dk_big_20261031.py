# Oct 31 2026: DK Predictions "big" 8-leg Yes-on-N+ slip. Read-only (public Kalshi GET for price proxy). Does not place anything.
import json, math, random, urllib.request, sys
from datetime import datetime, timezone, timedelta
ROOT='/workspace/master-betting'; K=ROOT+'/research/live_snipe/oct31/k12/'
now=datetime.now(timezone.utc)
A={r['ticker']:r for r in json.load(open(K+'list_a_all.json'))}
sys.path.insert(0,ROOT); from engine import injury_gate as ig
E=ig.load(now); C=[]
for r in A.values():
    if r['league']!='nba' or datetime.fromisoformat(r['start_utc'])<=now+timedelta(minutes=20): continue
    f=E.fields(r)
    if not f.get('injury_soft_ok') or f.get('injury_blocked'): continue   # injury gate
    C.append(dict(game=r['game'],start_utc=r['start_utc'],player=r['player'],ticker=r['ticker'],stat=r['stat'],k=r['k'],leg=r['strike'],p=r['model'],emin=r.get('emin'),flags=r.get('flags',[]),inj=f.get('injury_status')))
# refresh prices (public endpoint)
Q={}; t=sorted({x['ticker'] for x in C})
for i in range(0,len(t),100):
    u='https://api.elections.kalshi.com/trade-api/v2/markets?limit=200&tickers='+','.join(t[i:i+100])
    for m in json.load(urllib.request.urlopen(u,timeout=30)).get('markets',[]): Q[m['ticker']]=m
pool=[]
for x in C:
    m=Q.get(x['ticker']); a=A.get(x['ticker'],{})
    if not m or m.get('status')!='active': continue
    ya=float(m.get('yes_ask_dollars') or 0)
    if not .03<ya<.97: continue
    if x['flags'] or (x.get('emin') or 0)<28: continue          # no blowout/low-minute flags
    p=min(x['p'], a.get('model_raw',1), a.get('model',1))       # most conservative available
    if p<.50: continue
    pool.append(dict(x,p=p,price=ya,live=m.get('yes_ask_dollars')))
placed={l['ticker'] for l in json.load(open(K+'chosen_K85B.json'))['legs']}
LO,HI=float(sys.argv[1]) if len(sys.argv)>1 else 80,float(sys.argv[2]) if len(sys.argv)>2 else 130
N=int(sys.argv[3]) if len(sys.argv)>3 else 8
def ok(S):
    pl={};g={}
    for l in S:
        if l['player'] in pl: return False
        pl[l['player']]=1; g[l['game']]=g.get(l['game'],0)+1
        if g[l['game']]>3: return False
    return True
def score(S):
    mult=1/math.prod(l['price'] for l in S); jp=math.prod(l['p'] for l in S)
    pen=0 if LO<=mult<=HI else 5*abs(math.log(mult/(LO if mult<LO else HI)))
    dup=0.02*sum(l['ticker'] in placed for l in S)
    return math.log(jp)-pen-dup
best=None; random.seed(1)
for r in range(300):
    S=random.sample(pool,N)
    while not ok(S): S=random.sample(pool,N)
    cur=score(S); T=1.0
    for it in range(4000):
        i=random.randrange(N); c=random.choice(pool); S2=S[:i]+[c]+S[i+1:]
        if not ok(S2): continue
        s2=score(S2)
        if s2>cur or random.random()<math.exp((s2-cur)/T): S,cur=S2,s2
        T*=0.999
    if best is None or cur>best[0]: best=(cur,S)
S=sorted(best[1],key=lambda l:(l['start_utc'],-l['p']))
mult=1/math.prod(l['price'] for l in S); jp=math.prod(l['p'] for l in S)
hc=math.prod((l['p']-0.10 if l['p']>=.85 else l['p']-0.03) for l in S)
out=dict(generated_at=now.isoformat(),band=[LO,HI],n=N,mult=mult,joint_raw=jp,joint_haircut=hc,legs=S)
print(json.dumps(dict(mult=round(mult,1),joint=round(jp,4),hc=round(hc,4)),))
for l in S: print(f"{l['player']} | {l['game']} | {l['leg']} | p={l['p']:.3f} | {l['price']:.2f} | emin={l['emin']} | {'K12dup' if l['ticker'] in placed else ''}")
json.dump(out,open(ROOT+f'/research/picks_today/dk_big_{int(LO)}_{int(HI)}_{N}.json','w'),indent=1,default=str)
