"""Grade frozen Nov 10 minutes-gap panel against ESPN finals (data/raw/nba_v2/box/<eid>.json). Paper only.
Frozen rule: p' = market when |gap|>=3 else model. Usage: python3 grade_nov10.py [panel] (default frozen Nov 10)."""
import gzip,json,math,random,sys,os,hashlib
from collections import defaultdict
ROOT='/workspace/master-betting'
PANEL=sys.argv[1] if len(sys.argv)>1 else 'panel_nov10_frozen.jsonl.gz'
if PANEL=='panel_nov10_frozen.jsonl.gz':
    assert hashlib.sha256(open(PANEL,'rb').read()).hexdigest().startswith('e8ddbcd9'),'frozen panel changed'
R=[json.loads(l) for l in gzip.open(PANEL,'rt')]
def boxstats(eid):
    f=f'{ROOT}/data/raw/nba_v2/box/{eid}.json'
    if not os.path.exists(f):return None
    b=json.load(open(f));out={}
    for t in b.get('players',[]):
        for st in t.get('statistics',[]):
            k=st.get('keys',[])
            if 'minutes' not in k:continue
            for a in st.get('athletes',[]):
                s=a.get('stats') or []
                if len(s)!=len(k):continue
                try:m=float(s[k.index('minutes')])
                except Exception:continue
                if m<=0:continue
                g=lambda key:float(s[k.index(key)])
                th=int(s[k.index('threePointFieldGoalsMade-threePointFieldGoalsAttempted')].split('-')[0])
                pts,reb,ast=g('points'),g('rebounds'),g('assists')
                out[a['athlete']['displayName']]=dict(player_points=pts,player_rebounds=reb,player_assists=ast,player_threes=th,player_points_rebounds_assists=pts+reb+ast)
    return out
cache={};rows=[];missing_games=set()
for r in R:
    if r['g'] not in cache:cache[r['g']]=boxstats(r['g'])
    bs=cache[r['g']]
    if bs is None:missing_games.add(r['g']);continue
    s=bs.get(r['player'])
    if s is None:continue  # DNP / name mismatch -> void
    r=dict(r,y=int(s[r['market'].replace('PROP:','')]>=math.ceil(r['line'])));rows.append(r)
def ll(p,y):p=min(1-1e-6,max(1e-6,p));return -(y*math.log(p)+(1-y)*math.log(1-p))
def d(sub):return sum(ll(r['p'],r['y'])-ll(r['m'],r['y']) for r in sub)/len(sub)
G=[r for r in rows if r['gap'] is not None]
hi=[r for r in G if abs(r['gap'])>=3];lo=[r for r in G if abs(r['gap'])<3]
res=dict(graded=len(rows),missing_games=sorted(missing_games),games=len({r['g'] for r in rows}),n_gap=len(G),n_hi=len(hi),n_lo=len(lo))
if hi and lo:
    games=sorted({r['g'] for r in G});bh=defaultdict(list);bl=defaultdict(list)
    for r in hi:bh[r['g']].append(r)
    for r in lo:bl[r['g']].append(r)
    rng=random.Random(7);bs=[]
    for _ in range(2000):
        s=[rng.choice(games) for _ in games];H=[x for g in s for x in bh[g]];L=[x for g in s for x in bl[g]]
        if H and L:bs.append(d(H)-d(L))
    bs.sort()
    inc=sum(ll(r['p'],r['y']) for r in G)/len(G);rule=sum(ll(r['m'] if abs(r['gap'])>=3 else r['p'],r['y']) for r in G)/len(G);mk=sum(ll(r['m'],r['y']) for r in G)/len(G)
    up=[r for r in G if r['gap']>=3];dn=[r for r in G if r['gap']<=-3]
    res.update(dLL_hi=d(hi),dLL_lo=d(lo),diff=d(hi)-d(lo),ci=[bs[int(.025*len(bs))],bs[int(.975*len(bs))]],
        LL_incumbent=inc,LL_rule=rule,LL_market=mk,dLL_recent_above=d(up) if up else None,dLL_recent_below=d(dn) if dn else None,n_above=len(up),n_below=len(dn))
    res['success']=bool(res['diff']>0 and rule<inc and (res['dLL_recent_above'] or 0)>(res['dLL_recent_below'] or 0))
    res['underpowered']=res['games']<4 or len(hi)<150
print(json.dumps(res,indent=1))
if PANEL=='panel_nov10_frozen.jsonl.gz' and not missing_games:json.dump(res,open('grade_nov10.json','w'),indent=1)
