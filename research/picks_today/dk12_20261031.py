# Oct 31 2026: DK Predictions 10/12-leg slip from EASIER (lower) N+ lines: legs with Model% >= T that beat the price,
# maximize posted payout. Read-only (public Kalshi GET as DK price proxy). Places nothing.
import json, math, urllib.request, sys, itertools
from datetime import datetime, timezone, timedelta
ROOT='/workspace/master-betting'; K=ROOT+'/research/live_snipe/oct31/k12/'
sys.path.insert(0,ROOT); from engine import injury_gate as ig
now=datetime.now(timezone.utc); E=ig.load(now)
A=json.load(open(K+'list_a_all.json')); C=[]
for r in A:
    if r['league']!='nba' or datetime.fromisoformat(r['start_utc'])<=now+timedelta(minutes=20): continue
    f=E.fields(r)
    if not f.get('injury_soft_ok') or f.get('injury_blocked'): continue
    if r.get('flags') or (r.get('emin') or 0)<28: continue
    C.append(dict(game=r['game'],start_utc=r['start_utc'],player=r['player'],team=r['ticker'].split('-')[2][:3],ticker=r['ticker'],leg=r['strike'],k=r['k'],
                  p=min(r['model'],r.get('model_raw',1)),inj=f.get('injury_status')))
Q={}; t=sorted({x['ticker'] for x in C})
for i in range(0,len(t),100):
    u='https://api.elections.kalshi.com/trade-api/v2/markets?limit=200&tickers='+','.join(t[i:i+100])
    for m in json.load(urllib.request.urlopen(u,timeout=30)).get('markets',[]): Q[m['ticker']]=m
pool=[]
for x in C:
    m=Q.get(x['ticker'])
    if not m or m.get('status')!='active': continue
    ya=float(m.get('yes_ask_dollars') or 0)
    if .03<ya<.99: pool.append(dict(x,price=ya))
def feas(S):
    pl=set(); g={}
    for l in S:
        if l['player'] in pl: return False
        pl.add(l['player']); g[l['game']]=g.get(l['game'],0)+1
        if g[l['game']]>3: return False
    return True
def solve(T, beat=True, N=8):
    P=[l for l in pool if l['p']>=T and (not beat or l['p']>l['price'])]
    P.sort(key=lambda l:(l['price'],-l['p']))
    S=[]
    for l in P:
        if len(S)<N and feas(S+[l]): S.append(l)
    improved=True                                # 1-swap local search on payout, tie-break joint p
    while improved and len(S)==N:
        improved=False
        for i in range(N):
            for c in P:
                S2=S[:i]+[c]+S[i+1:]
                if feas(S2) and math.prod(x['price'] for x in S2)<math.prod(x['price'] for x in S)-1e-9:
                    S=S2; improved=True
    return S
res={}
for T,N in ((.85,12),(.80,12),(.75,10),(.75,12)):
    for beat in (False,):
        S=solve(T,beat,N)
        if len(S)<N: print(T,beat,'only',len(S)); continue
        mult=1/math.prod(l['price'] for l in S); jp=math.prod(l['p'] for l in S)
        hc=math.prod(l['p']-(.10 if l['p']>=.85 else .03) for l in S)
        res[f'{T}_{N}']=dict(mult=mult,joint=jp,hc=hc,legs=sorted(S,key=lambda l:(l['start_utc'],-l['p'])))
        print(f'== T={T} N={N} mult={mult:.1f} joint={jp:.4f} hc={hc:.4f}')
        for l in res[f'{T}_{N}']['legs']: print(f"   {l['player']} ({l['team']}) | {l['leg']} | {l['p']:.3f} | {l['price']:.2f} | {l['game']} | inj={l['inj']}")
json.dump(dict(generated_at=now.isoformat(),res=res),open(ROOT+'/research/picks_today/dk12_2026-10-31.json','w'),indent=1)
