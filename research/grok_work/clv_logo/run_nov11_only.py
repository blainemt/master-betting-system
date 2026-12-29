"""Does model disagreement predict Kalshi prop line movement (CLV)? Pre-stated 2026-11-11 ~00:50 PT, before computing.
For each frozen panel row: m0 = frozen no-vig mid; mc = latest no-vig mid with both sides fetched <= tip-5min (tip from ESPN box date),
and fetched after the panel's quote_at. delta = mc - m0. x = p_model - m0.
SUCCESS iff OLS slope of delta on x > 0 with game-cluster bootstrap 95% CI excluding 0 (pooled), AND slope > 0 on every date with closing data.
Paper only, read-only DB."""
import gzip,json,math,random,sqlite3,unicodedata,re
from datetime import datetime,timedelta
ROOT='/workspace/master-betting'
P={'2026-11-05':'../lateout_retro/panel_2026-11-05_frozen.jsonl.gz','2026-11-06':'../lateout_retro/panel_2026-11-06_frozen.jsonl.gz',
 '2026-11-07':'../lateout_retro/panel_2026-11-07_frozen.jsonl.gz','2026-11-10':'../minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz','2026-11-11':'../daily_panel/panel_2026-11-11_frozen.jsonl.gz'}
norm=lambda s:re.sub(r'[^a-z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower().replace(' jr','').replace(' iii','').replace(' ii',''))
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True)
def tip(g):return datetime.fromisoformat(json.load(open(f'{ROOT}/data/raw/nba_v2/box/{g}.json'))['date'].replace('Z','+00:00'))
def slope(X):
    n=len(X);mx=sum(x for x,_ in X)/n;my=sum(y for _,y in X)/n;sxx=sum((x-mx)**2 for x,_ in X)
    return sum((x-mx)*(y-my) for x,y in X)/sxx if sxx else 0
P={'2026-11-11':P['2026-11-11']}
out={};allp=[]
for d,f in P.items():
    R=[json.loads(l) for l in gzip.open(f,'rt')];T={g:tip(g) for g in {r['g'] for r in R}}
    nd=(datetime.fromisoformat(d)+timedelta(days=1)).strftime('%Y-%m-%d')
    Q={}
    for eid,mk,sel,line,price,fa,pl in c.execute("select event_id,market,selection,line,price,fetched_at,player from quotes where book='Kalshi' and league='nba' and market like 'PROP:%' and pregame=1 and fetched_at>=? and fetched_at<?",(d+'T12',nd+'T08')):
        if eid not in T or datetime.fromisoformat(fa)>T[eid]-timedelta(minutes=5):continue
        k=(eid,mk,norm(pl or ''),line,fa[:16]);Q.setdefault(k,{})[sel]=price
    close={}
    for (eid,mk,pl,line,ts),s in Q.items():
        o,u=s.get('over'),s.get('under')
        if not(o and u and 0<o<1 and 0<u<1):continue
        k=(eid,mk,pl,line)
        if k not in close or ts>close[k][0]:close[k]=(ts,o/(o+u))
    pts=[]
    for r in R:
        k=(r['g'],r['market'],norm(r['player']),r['line'])
        if k in close and close[k][0]>r['quote_at'][:16]:pts.append((r['g'],r['p']-r['m'],close[k][1]-r['m']))
    if len(pts)<30:out[d]=dict(n=len(pts),note='no closing data');continue
    X=[(x,y) for _,x,y in pts];moved=sum(abs(y)>1e-9 for _,y in X)
    out[d]=dict(n=len(pts),games=len({g for g,_,_ in pts}),moved=moved,slope=round(slope(X),4),
      dir_agree=round(sum((x>0)==(y>0) for x,y in X if abs(y)>1e-9)/max(1,moved),3),mean_abs_move=round(sum(abs(y) for _,y in X)/len(X),4));allp+=pts
G={};[G.setdefault(g,[]).append((x,y)) for g,x,y in allp];gs=list(G);random.seed(7);bs=[]
for _ in range(2000):
    s=[random.choice(gs) for _ in gs];bs.append(slope([p for g in s for p in G[g]]))
bs.sort();sl=slope([(x,y) for _,x,y in allp])
dates=[d for d in out if 'slope' in out[d]]
out['pooled']=dict(n=len(allp),games=len(gs),slope=round(sl,4),ci=[round(bs[50],4),round(bs[1949],4)],dates_with_close=dates)
out['success']=bs[50]>0 and all(out[d]['slope']>0 for d in dates)
json.dump(out,open('result_nov11_only.json','w'),indent=1);print(json.dumps(out,indent=1))
