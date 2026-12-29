# Oct 30 ~2:05 PM PT: DRAFT ONLY (not placed) ~500x Kalshi combo for $2 (Blaine [pt422u]: "make one to win $1k with $2").
# Same rules as big/build_big.py (NBA pregame, emin>=28, |spread|<=10.5, |incumbent-book|<15pp, Model>=live ask,
# NO only on threes/assists floors, YES rebounds/threes floors (no points), assists YES only >=93%, <=2 legs/game, no player repeat).
# Adds: overlap control vs already-placed A_big (213x) and B_5x (4.5x): mode strict = no player from A or B.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,math,sys,itertools
from datetime import datetime,timezone,timedelta
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT); from engine import injury_gate as ig
now=datetime.now(timezone.utc); E=ig.load(now)
d=json.load(open(ROOT+'/research/loop_runs/preview_2026-10-30/preview_refresh_1145.json'))
A=json.load(open(ROOT+'/research/live_snipe/oct30/big/legs_A.json')); B=json.load(open(ROOT+'/research/live_snipe/oct30/big/legs_B.json'))
PA={x['player'] for x in A}; PB={x['player'] for x in B}; TK={(x['ticker'],x.get('side','yes')) for x in A+B}
rows=[]
for r in d['all_list_a_rows']:
    if r.get('league')!='nba' or datetime.fromisoformat(r['start_utc'])<=now+timedelta(minutes=10): continue
    if (r.get('emin') or 0)<28 or (r.get('spread') is not None and abs(r['spread'])>10.5): continue
    if r.get('book_nb') is None or abs(r.get('model_incumbent',r['model'])-r['book_nb'])>=.15: continue
    f=E.fields(r)
    if not f.get('injury_soft_ok') or f.get('injury_blocked'): continue
    rows.append(r)
tick=sorted({r['ticker'] for r in rows}); Q={}
for i in range(0,len(tick),100):
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(tick[i:i+100])+'&limit=200')
    for m in j.get('markets',[]): Q[m['ticker']]=m
print('rows',len(rows),'quoted',len(Q))
TOL=float(sys.argv[1]) if len(sys.argv)>1 else 0.0
CALL={}
for r in rows:
    m=Q.get(r['ticker'])
    if not m or m.get('status')!='active': continue
    ya=float(m.get('yes_ask_dollars') or 0); na=float(m.get('no_ask_dollars') or 0); p=r['model']
    base=dict(game=r['game'],start_pt=r['start_pt'],start_utc=r['start_utc'],player=r['player'],ticker=r['ticker'],event='-'.join(r['ticker'].split('-')[:2]),stat=r['stat'],k=r['k'],book_nb=r['book_nb'])
    if r['stat']!='points' and .05<ya<.99 and p>=.60 and p>=ya-TOL and not (r['stat']=='assists' and p<.93):
        CALL.setdefault(r['game'],[]).append(dict(base,side='yes',leg=r['strike'],p=p,price=ya))
    if r['stat'] in ('threes','assists') and .05<na<.99 and 1-p>=.60 and 1-p>=na-TOL:
        CALL.setdefault(r['game'],[]).append(dict(base,side='no',leg=f"UNDER {r['k']} {r['stat']} (NO on {r['strike']})",p=1-p,price=na))
STEP=0.01
def solve(C,LO,HI):
    MAXB=int(math.log(HI)/STEP)+1; S={0:(0.0,[])}
    for g in C:
        L=C[g]; o=[[c] for c in L]+[[a,b] for a,b in itertools.combinations(L,2) if a['player']!=b['player']]
        N=dict(S)
        for bk,(lp,legs) in S.items():
            for oo in o:
                nb=bk+int(round(sum(-math.log(c['price']) for c in oo)/STEP))
                if nb>MAXB: continue
                v=lp+sum(math.log(c['p']) for c in oo)
                if nb not in N or N[nb][0]<v: N[nb]=(v,legs+oo)
        S=N
    ok=[(v,l) for v,l in S.values() if math.log(LO)<=sum(-math.log(c['price']) for c in l)<=math.log(HI)]
    return max(ok,key=lambda t:t[0]) if ok else None
def summarize(name,res):
    if not res: print(name,'INFEASIBLE'); return None
    v,l=res; pa=math.prod(c['price'] for c in l)
    out=dict(variant=name,n=len(l),prod_ask=pa,posted_mult=1/pa,min_accept_mult=.8/pa,joint_model=math.exp(v),ev_posted=math.exp(v)/pa-1,
      overlap_A=sorted({c['player'] for c in l}&PA),overlap_B=sorted({c['player'] for c in l}&PB),same_leg_as_placed=[c['ticker'] for c in l if (c['ticker'],c['side']) in TK],
      games=sorted({c['game'] for c in l}),
      legs=[dict(ticker=c['ticker'],event=c['event'],side=c['side'],player=c['player'],game=c['game'],start_pt=c['start_pt'],leg=c['leg'],model=round(c['p'],4),ask=c['price'],book_nb=round(c['book_nb'],4)) for c in sorted(l,key=lambda c:(c['start_utc'],c['game']))])
    print(f"{name}: posted {out['posted_mult']:.0f}x model {out['joint_model']*100:.3f}% EV {out['ev_posted']*100:+.0f}% n {len(l)} ovA {out['overlap_A']} ovB {out['overlap_B']}")
    return out
strict={g:[c for c in v if c['player'] not in PA|PB] for g,v in CALL.items()}
noB={g:[c for c in v if c['player'] not in PB] for g,v in CALL.items()}
print('cands',sum(map(len,CALL.values())),'strict',sum(map(len,strict.values())))
R={}
for lo,hi in [(450,600),(500,650)]:
    R[f'strict_{lo}_{hi}']=summarize(f'strict_{lo}_{hi}',solve(strict,lo,hi))
    R[f'noB_{lo}_{hi}']=summarize(f'noB_{lo}_{hi}',solve(noB,lo,hi))
    R[f'free_{lo}_{hi}']=summarize(f'free_{lo}_{hi}',solve(CALL,lo,hi))
json.dump(dict(built_at=now.isoformat(),source='preview_refresh_1145 + live Kalshi asks',variants=R),open(f'variants_tol{TOL}.json','w'),indent=1)
# Frontier: best Model chance with at most K players shared with A or B (posted 500-650x)
def solve_k(C,LO,HI,KMAX):
    MAXB=int(math.log(HI)/STEP)+1; S={(0,0):(0.0,[])}
    for g in C:
        L=C[g]; o=[[c] for c in L]+[[a,b] for a,b in itertools.combinations(L,2) if a['player']!=b['player']]
        N=dict(S)
        for (bk,k),(lp,legs) in S.items():
            for oo in o:
                nb=bk+int(round(sum(-math.log(c['price']) for c in oo)/STEP)); nk=k+sum(c['player'] in PA|PB for c in oo)
                if nb>MAXB or nk>KMAX: continue
                v=lp+sum(math.log(c['p']) for c in oo)
                if (nb,nk) not in N or N[(nb,nk)][0]<v: N[(nb,nk)]=(v,legs+oo)
        S=N
    ok=[(v,l) for v,l in S.values() if math.log(LO)<=sum(-math.log(c['price']) for c in l)<=math.log(HI)]
    return max(ok,key=lambda t:t[0]) if ok else None
F={}
for K in range(0,16):
    F[K]=summarize(f'K{K}_500_650',solve_k(CALL,500,650,K))
json.dump(F,open(f'frontier_tol{TOL}.json','w'),indent=1)
