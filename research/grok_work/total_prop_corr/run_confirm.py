"""CONFIRM variant (pre-stated 2026-11-11 23:20 PT): ladder = last pregame snapshot <= tip-5min; tails relaxed to >=0.8/<=0.2; graded ONLY on games NOT in result.json first run (disjoint). Success iff points corr CI > 0.
Original: Pre-stated 2026-11-11 23:15 PT before computing: does the game-total surprise move player-prop outcomes beyond prices?
Game total surprise s = actual total - market-implied mean total (Kalshi TOTAL ladder, last pregame snapshot at/before the panel quote_at;
mean = L_min + sum step*P(over k), P monotone-cleaned). Prop residual e = y_over - m (one line per player-market, closest to 50/50).
Statistic: corr(e, s) by market, game-cluster bootstrap. SUCCESS iff points corr CI > 0. Also report P(all-over) inflation implied for a
'game over + k player overs' combo. Frozen panels Nov 5/6/7/10/11. Paper only, read-only DB."""
import gzip,json,math,random,sqlite3
ROOT='/workspace/master-betting'
exec(open(f'{ROOT}/research/grok_work/lateout_retro/analyze.py').read().split("Q=('")[0])
P={'2026-11-05':'../lateout_retro/panel_2026-11-05_frozen.jsonl.gz','2026-11-06':'../lateout_retro/panel_2026-11-06_frozen.jsonl.gz',
 '2026-11-07':'../lateout_retro/panel_2026-11-07_frozen.jsonl.gz','2026-11-10':'../minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz',
 '2026-11-11':'../daily_panel/panel_2026-11-11_frozen.jsonl.gz'}
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True)
def implied_mean(g,before):
    q=c.execute("select selection,line,price,fetched_at,receipt_id from quotes where event_id=? and book='Kalshi' and market='TOTAL' and pregame=1 and fetched_at<=? order by fetched_at",(g,before)).fetchall()
    if not q:return None
    last=q[-1][3][:16];S={}
    for sel,l,p,fa,_ in q:
        if fa[:16]==last and p and 0<p<1:S.setdefault(l,{})[sel]=p
    L=sorted(l for l in S if 'over' in S[l]);
    if len(L)<5:return None
    pr=[S[l]['over']/(S[l]['over']+S[l]['under']) if 'under' in S[l] else S[l]['over'] for l in L]
    for i in range(1,len(pr)):pr[i]=min(pr[i],pr[i-1])  # monotone non-increasing
    if pr[0]<0.8 or pr[-1]>0.2:return None
    m=L[0]
    for i in range(len(L)-1):m+=(L[i+1]-L[i])*pr[i]
    return m
from datetime import datetime,timedelta
def tip(g):return datetime.fromisoformat(json.load(open(f'{ROOT}/data/raw/nba_v2/box/{g}.json'))['date'].replace('Z','+00:00'))
FIRST={'401909943', '401909937', '401909939', '401909941', '401909936', '401909938', '401909940', '401909293', '401909942', '401909944', '401909973'}
rows=[];games={}
for d,f in P.items():
    R=[json.loads(l) for l in gzip.open(f,'rt')];Bx={g:box(g) for g in {r['g'] for r in R}}
    for g in {r['g'] for r in R}:
        qa=(tip(g)-timedelta(minutes=5)).isoformat()
        mu=implied_mean(g,qa)
        hd=json.load(open(f'{ROOT}/data/raw/nba_v2/box/{g}.json'))['header']['competitions'][0]
        tot=sum(float(x['score']) for x in hd['competitors'])
        if mu and g not in FIRST:games[g]=dict(mu=round(mu,1),tot=tot,s=tot-mu)
    for r in R:
        s=Bx[r['g']].get(r['player'])
        if s is None or r['g'] not in games:continue
        y=int(s[r['market'].replace('PROP:','')]>=math.ceil(r['line']))
        rows.append(dict(g=r['g'],pl=r['player'],mk=r['market'].replace('PROP:player_',''),e=y-r['m'],v=r['m']*(1-r['m'])))
best={}
for r in rows:
    k=(r['g'],r['pl'],r['mk'])
    if k not in best or abs(r['v']-0.25)<abs(best[k]['v']-0.25):best[k]=r
rows=list(best.values())
sd_s=math.sqrt(sum(v['s']**2 for v in games.values())/len(games))
def corr(X):
    if not X:return float('nan')
    num=sum(r['e']*games[r['g']]['s'] for r in X);den=math.sqrt(sum(r['e']**2 for r in X)*sum(games[r['g']]['s']**2 for r in X))
    return num/den
out=dict(games=len(games),rows=len(rows),total_surprise_sd=round(sd_s,1),mean_surprise=round(sum(v['s'] for v in games.values())/len(games),1))
for mk in sorted({r['mk'] for r in rows}):
    X=[r for r in rows if r['mk']==mk];G={};[G.setdefault(r['g'],[]).append(r) for r in X];gs=list(G);random.seed(9);bs=[]
    for _ in range(2000):
        s=[random.choice(gs) for _ in gs];bs.append(corr([r for g in s for r in G[g]]))
    bs.sort();out[mk]=dict(n=len(X),corr=round(corr(X),3),ci=[round(bs[50],3),round(bs[1949],3)])
out['success']=out.get('points',{}).get('ci',[0])[0]>0
json.dump(out,open('result_confirm.json','w'),indent=1);print(json.dumps(out,indent=1))
