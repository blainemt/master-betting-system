# Oct 30 ~2:55 PM PT: DRAFT ONLY - 2 DK Predictions $5 bets paying more than DK A/B (~8.5x). Blaine [pt441u]. Places nothing.
# Reuses big500/build_500.py candidate filters (NBA pregame, emin>=28, |spread|<=10.5, |incumbent-book|<15pp, Model>=live Kalshi ask-TOL,
# NO only on threes/assists floors, YES non-points floors, assist YES only >=93%, injury gate). Max 8 legs, <=2 legs/game.
# Overlap penalty vs PLACED Kalshi combos (A_big 213x, B_5x, C_200x, C_500x 384.6x).
import sys,json,math,itertools
ARGV=list(sys.argv); sys.argv=['x',ARGV[1] if len(ARGV)>1 else '0.02']
OCT='/workspace/master-betting/research/live_snipe/oct30/'
src=open(OCT+'big500/build_500.py').read()
head=src.split('# Frontier')[0].replace("for lo,hi in [(450,600),(500,650)]:","for lo,hi in []:").replace("open(f'variants_tol{TOL}.json','w')","open('/dev/null','w')")
exec(head)
placed=[]
for f in ['big/legs_A.json','big/legs_B.json','big200/legs_live.json','big500/legs_live.json']: placed+=json.load(open(OCT+f))
PP={x['player'] for x in placed}; PT={(x['ticker'],x.get('side','yes')) for x in placed}
from models.harness import norm_name
_P=json.load(open(ROOT+'/data/predictions/nba_2026-10-30.json'))['players']
# strict gate (Blaine's KAT rule): drop anyone listed (Day-To-Day/Questionable/etc.) in the current ESPN injury snapshot
EXCL={'Karl-Anthony Towns'}|{n for v in CALL.values() for c in v for n in [c['player']] if (_P.get(norm_name(n)) or {}).get('injury_status','Not listed')!='Not listed'}
print('EXCL',sorted(EXCL))
C={g:[c for c in v if c['player'] not in EXCL] for g,v in CALL.items()}
def solve(C,LO,HI,KMAX,ban=set(),NMAX=8):
    MAXB=int(math.log(HI)/STEP)+1; S={(0,0,0):(0.0,[])}
    for g in C:
        L=[c for c in C[g] if c['player'] not in ban]; o=[[c] for c in L]+[[a,b] for a,b in itertools.combinations(L,2) if a['player']!=b['player']]
        N=dict(S)
        for (n,bk,k),(lp,legs) in S.items():
            for oo in o:
                nn=n+len(oo); nb=bk+int(round(sum(-math.log(c['price']) for c in oo)/STEP)); nk=k+sum(c['player'] in PP for c in oo)
                if nn>NMAX or nb>MAXB or nk>KMAX: continue
                v=lp+sum(math.log(c['p']) for c in oo)
                key=(nn,nb,nk)
                if key not in N or N[key][0]<v: N[key]=(v,legs+oo)
        S=N
    ok=[(v,l) for v,l in S.values() if math.log(LO)<=sum(-math.log(c['price']) for c in l)<=math.log(HI)]
    return max(ok,key=lambda t:t[0]) if ok else None
def summ(name,res):
    if not res: print(name,'INFEASIBLE'); return None
    v,l=res; pa=math.prod(c['price'] for c in l)
    o=dict(variant=name,n=len(l),mult=1/pa,payout5=5/pa,joint_model=math.exp(v),ev=math.exp(v)/pa-1,overlap_placed=sorted({c['player'] for c in l}&PP),
       same_leg_placed=[c['player'] for c in l if (c['ticker'],c['side']) in PT],
       legs=[dict(ticker=c['ticker'],side=c['side'],player=c['player'],game=c['game'],start_pt=c['start_pt'],start_utc=c['start_utc'],leg=c['leg'],model=round(c['p'],4),price=c['price'],book_nb=round(c['book_nb'],4)) for c in sorted(l,key=lambda c:(c['start_utc'],c['game']))])
    print(f"{name}: {o['mult']:.1f}x ${o['payout5']:.0f} model {o['joint_model']*100:.2f}% EV {o['ev']*100:+.0f}% ov {len(o['overlap_placed'])} sameleg {len(o['same_leg_placed'])}")
    return o
R={}
for lo,hi in [(20,32),(50,110)]:
    for K in (0,2,4,8):
        R[f'{lo}_{hi}_K{K}']=summ(f'{lo}_{hi}_K{K}',solve(C,lo,hi,K))
json.dump(dict(built_at=now.isoformat(),tol=TOL,R=R),open(f'dkbig_tol{TOL}.json','w'),indent=1)
