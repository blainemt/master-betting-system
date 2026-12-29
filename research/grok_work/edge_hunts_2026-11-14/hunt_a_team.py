"""Hunt A step 3: for genuine surprise news (player had a live Kalshi ladder before an active->out/questionable/doubtful/scratch),
measure staleness and paper taker P&L on (a) teammates' over ladders (ex-ante: buy YES) and (b) game alt-spread ladders
(ex-ante: buy NO on 'injured team wins by over N', YES on 'opponent wins by over N'). Settled via public Kalshi API (read-only)."""
import json, sqlite3, math, random, statistics as st, time, urllib.request, collections
from datetime import datetime
API='https://api.elections.kalshi.com/trade-api/v2'
def get(u):
    for i in range(5):
        try:
            with urllib.request.urlopen(u, timeout=30) as r: return json.load(r)
        except Exception as e: err=e; time.sleep(1.5*(i+1))
    raise err
T=lambda s: datetime.fromisoformat(s)
mins=lambda a,b:(T(a)-T(b)).total_seconds()/60
fee=lambda p: math.ceil(7*p*(1-p))/100 if p and 0<p<1 else 0
ev=json.load(open('hunt_a_events.json'))
sel=[e for e in ev if e['trans'] in('active->out','active->questionable','active->doubtful','confirmed->scratched')]
c=sqlite3.connect('file:/workspace/master-betting/data/snapshots.db?mode=ro',uri=True)
settle=json.load(open('hunt_a_settlements.json'))
out=[]
for e in sel:
    own=e['tickers'][0]['ticker']; code=own.split('-')[1]; pteam=None
    third=own.split('-')[2]
    rows=c.execute("select ticker,market,player_norm,yes_bid,yes_ask,no_bid,no_ask,fetched_at from kalshi_ladder_snapshot where event_id=? and fetched_at<? order by fetched_at",(e['event_id'],e['start'])).fetchall()
    teams=[code[7:7+k] for k in (2,3,4)]+[code[-k:] for k in (2,3,4)]
    pteam=max((t for t in teams if third.startswith(t)), key=len)
    need={'-'.join(r[0].split('-')[:2]) for r in rows}
    for evt in need:
        if not any(t.startswith(evt+'-') for t in settle):
            j=get(f'{API}/markets?event_ticker={evt}&limit=1000')
            for m in j.get('markets',[]): settle[m['ticker']]=m.get('result')
            time.sleep(0.1)
    ser=collections.defaultdict(list); info={}
    for r in rows:
        if r[3] is None or r[4] is None: continue
        ser[r[0]].append(r); info[r[0]]=(r[1],r[2])
    for t,s in ser.items():
        mk,pn=info[t]; part=t.split('-')[2] if t.count('-')>=2 else ''
        if mk.startswith('PROP'):
            if pn==e['tickers'][0].get('pn') or t.split('-')[2].rsplit('-',1)[0]==third: continue
            if not part.startswith(pteam) or part.startswith(e['player'].split()[-1].upper()): continue
            if t.split('-')[2]==third: continue
            kind='teammate_prop'; d=+1
        elif mk=='SPREAD':
            kind='spread'; d=-1 if part.startswith(pteam) else +1
        else: continue
        pre=[x for x in s if x[7]<=e['prev_seen']]; post=[x for x in s if x[7]>=e['first_seen']]
        if not pre or not post: continue
        s0,s1,sf=pre[-1],post[0],post[-1]
        m0,m1,mf=[(x[3]+x[4])/2 for x in (s0,s1,sf)]
        if not (0.05<=m0<=0.95): continue
        ask=s1[4] if d>0 else s1[6]
        res=settle.get(t)
        rec=dict(news=f"{e['player']}|{e['trans']}|{e['event_id']}",trans=e['trans'],kind=kind,ticker=t,m0=m0,m1=m1,mf=mf,
                 move_s0_s1=d*(m1-m0),move_total=d*(mf-m0),s1_gap=mins(s1[7],e['first_seen']),ask=ask,result=res)
        if ask and 0<ask<1 and res in('yes','no'):
            win=(res=='yes') if d>0 else (res=='no')
            rec['pnl']=(1.0 if win else 0.0)-ask-fee(ask)
        out.append(rec)
json.dump(settle,open('hunt_a_settlements.json','w'))
json.dump(out,open('hunt_a_team_legs.json','w'),indent=0)
def boot(R,key='pnl',B=4000,seed=14):
    g=collections.defaultdict(list)
    for r in R:
        if key in r: g[r['news']].append(r[key])
    G=list(g.values()); rnd=random.Random(seed); bs=[]
    if not G: return None
    for _ in range(B):
        v=[x for gg in (rnd.choice(G) for _ in G) for x in gg]; bs.append(st.mean(v))
    bs.sort(); allv=[x for gg in G for x in gg]
    return dict(mean=round(st.mean(allv),4),lo=round(bs[100],4),hi=round(bs[3899],4),n_legs=len(allv),n_events=len(G))
rep={}
for kind in('teammate_prop','spread'):
    for grp,f in [('out_or_scratch',lambda r:r['trans'] in('active->out','confirmed->scratched')),('q_or_d',lambda r:r['trans'] in('active->questionable','active->doubtful'))]:
        R=[r for r in out if r['kind']==kind and f(r)]
        if not R: continue
        rep[f'{kind}|{grp}']=dict(legs=len(R),events=len({r['news'] for r in R}),
            mean_move_total=round(st.mean(r['move_total'] for r in R),4),mean_move_s0_s1=round(st.mean(r['move_s0_s1'] for r in R),4),
            median_s1_gap_min=round(st.median(r['s1_gap'] for r in R),1),
            pnl_all=boot(R),pnl_stale_only=boot([r for r in R if abs(r['move_s0_s1'])<0.02]))
json.dump(rep,open('hunt_a_team_summary.json','w'),indent=1); print(json.dumps(rep,indent=1))
