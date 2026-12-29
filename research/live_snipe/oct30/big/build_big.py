# Oct 30 ~1:55 PM PT: Combo A replacement, posted 250-1000x Kalshi combo (Blaine: "Like I want 250-1000x").
# Candidates from preview_refresh_1145 (latest Model build), LIVE re-quoted now, live injury gate (fresh 13:39 PT sweep).
# Rules: NBA pregame, exp min>=28, |spread|<=10.5, book anchor with |incumbent-book|<15pp, Model >= live price (positive edge),
# NO legs only on threes/assists floors (unders); YES legs: rebounds/threes floors (no points Mores), assists only >=93%.
# <=2 legs per game, no player repeated. Maximize sum log Model s.t. posted mult in [250,1000].
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,math,sys,itertools
from datetime import datetime,timezone,timedelta
sys.path.insert(0,'/workspace/master-betting'); from engine import injury_gate as ig
now=datetime.now(timezone.utc); E=ig.load(now)
d=json.load(open('/workspace/master-betting/research/loop_runs/preview_2026-10-30/preview_refresh_1145.json'))
rows=[]
for r in d['all_list_a_rows']:
    if r.get('league')!='nba' or datetime.fromisoformat(r['start_utc'])<=now+timedelta(minutes=10): continue
    if (r.get('emin') or 0)<28 or (r.get('spread') is not None and abs(r['spread'])>10.5): continue
    if r.get('book_nb') is None or abs(r.get('model_incumbent',r['model'])-r['book_nb'])>=.15: continue
    f=E.fields(r)
    if not f.get('injury_soft_ok') or f.get('injury_blocked'): continue
    rows.append(r)
# live quotes (batched)
tick=sorted({r['ticker'] for r in rows}); Q={}
for i in range(0,len(tick),100):
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(tick[i:i+100])+'&limit=200')
    for m in j.get('markets',[]): Q[m['ticker']]=m
print('rows',len(rows),'quoted',len(Q))
C={}
for r in rows:
    m=Q.get(r['ticker'])
    if not m or m.get('status')!='active': continue
    ya=float(m.get('yes_ask_dollars') or 0); na=float(m.get('no_ask_dollars') or 0); p=r['model']
    base=dict(game=r['game'],event_id=r['event_id'],start_pt=r['start_pt'],player=r['player'],ticker=r['ticker'],event=r['ticker'].rsplit('-',1)[0].rsplit('-',1)[0] if False else '-'.join(r['ticker'].split('-')[:2]),stat=r['stat'],k=r['k'],book_nb=r['book_nb'])
    if r['stat']!='points' and .05<ya<.99 and p>=.60 and p>=ya and not (r['stat']=='assists' and p<.93):
        C.setdefault(r['game'],[]).append(dict(base,side='yes',leg=r['strike'],p=p,price=ya))
    if r['stat'] in ('threes','assists') and .05<na<.99 and 1-p>=.60 and 1-p>=na:
        C.setdefault(r['game'],[]).append(dict(base,side='no',leg=f"UNDER {r['k']} {r['stat']} (NO on {r['strike']})",p=1-p,price=na))
print({g:len(v) for g,v in C.items()})
STEP=0.01; LO,HI=math.log(250),math.log(1000); MAXB=int(HI/STEP)+1
def opts(g):
    L=C[g]; o=[[]]+[[c] for c in L]
    o+= [[a,b] for a,b in itertools.combinations(L,2) if a['player']!=b['player']]
    return o
S={0:(0.0,[])}
for g in C:
    N=dict(S)
    for bk,(lp,legs) in S.items():
        for o in opts(g)[1:]:
            add=sum(-math.log(c['price']) for c in o); nb=bk+int(round(add/STEP))
            if nb>MAXB: continue
            v=lp+sum(math.log(c['p']) for c in o)
            if nb not in N or N[nb][0]<v: N[nb]=(v,legs+o)
    S=N
ok=[(v,l) for bk,(v,l) in S.items() if LO<=sum(-math.log(c['price']) for c in l)<=HI]
v,l=max(ok,key=lambda t:t[0]); pa=math.prod(c['price'] for c in l)
out=dict(built_at=now.isoformat(),n=len(l),prod_ask=pa,posted_mult=1/pa,min_accept_mult=.8/pa,joint_model=math.exp(v),ev_posted=math.exp(v)/pa-1,
  legs=[dict(ticker=c['ticker'],event=c['event'],side=c['side'],player=c['player'],game=c['game'],start_pt=c['start_pt'],leg=c['leg'],model=round(c['p'],4),ask=c['price'],book_nb=c['book_nb']) for c in sorted(l,key=lambda c:(c['start_pt'],c['game']))])
json.dump(out,open('combo_A_big.json','w'),indent=1)
print(f"posted {out['posted_mult']:.0f}x  model {out['joint_model']*100:.2f}%  EV {out['ev_posted']*100:+.0f}%  legs {len(l)}")
for c in out['legs']: print(' ',c['game'],c['player'],c['leg'],c['side'],f"{c['model']*100:.1f}%",f"{c['ask']*100:.0f}c")
