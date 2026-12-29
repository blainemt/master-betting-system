# Oct 30 ~3:00 PM PT: DRAFT ONLY. DK Predictions app = YES-only on 'Player N+ stat' boxes (Blaine [pt446u]). Places nothing.
# Same gates as build_dkbig.py (strict injury gate, emin>=28, |spread|<=10.5, |model-book|<15pp, Model>=ask-TOL, no points, assists YES only >=93%)
# but side=='yes' props only; plus market-priced game totals (both sides, Model = Kalshi mid, no edge claimed; DK availability unverified).
import sys,json,math
sys.argv=['build_dkbig.py',sys.argv[1] if len(sys.argv)>1 else '0.04']
src=open('build_dkbig.py').read().split('R={}')[0]; exec(src)
CY={g:[c for c in v if c['side']=='yes'] for g,v in C.items()}
print('yes cands',sum(map(len,CY.values())))
st,j=req('GET','/trade-api/v2/markets?series_ticker=KXNBATOTAL&status=open&limit=1000')
gm={'CHAWAS':'CHA@WSH','NYKPHI':'NY@PHI','ORLTOR':'ORL@TOR','DETBKN':'DET@BKN','CHIBOS':'CHI@BOS','HOUDAL':'HOU@DAL','LACMIN':'LAC@MIN','INDMIA':'IND@MIA','DENPHX':'DEN@PHX','LALGSW':'LAL@GS'}
G={}
for m in j['markets']:
    if '26OCT30' not in m['ticker']: continue
    ya=float(m['yes_ask_dollars'] or 0); yb=float(m['yes_bid_dollars'] or 0); na=float(m['no_ask_dollars'] or 0)
    if not (.38<ya<.62): continue
    G.setdefault(m['ticker'].split('-')[1],[]).append((abs(ya-.5),m,(ya+yb)/2,ya,na))
TOT=[]
for ev,L in G.items():
    _,m,mid,ya,na=min(L,key=lambda t:t[0]); game=gm.get(ev[7:],ev)
    ref=next((c for v in C.values() for c in v if c['game']==game),None)
    if not ref: continue
    line=m.get('yes_sub_title','').replace('Over ','').replace(' points','')
    b=dict(game=game,start_pt=ref['start_pt'],start_utc=ref['start_utc'],player=f'{game} total',ticker=m['ticker'],event=ev,stat='total',k=line,book_nb=mid)
    TOT.append(dict(b,side='yes',leg=f'Over {line}',p=mid,price=ya))
    TOT.append(dict(b,side='no',leg=f'Under {line}',p=1-mid,price=na))
for t in TOT: print('TOT',t['game'],t['leg'],'mid %.2f ask %.2f'%(t['p'],t['price']))
C2={g:list(v) for g,v in CY.items()}
for t in TOT: C2.setdefault(t['game'],[]).append(t)
R={}
for K in (2,4,8):
    R[f'b1_K{K}']=summ(f'b1_K{K}',solve(C2,18,24,K))
for K in (2,4,8):
    b1=R[f'b1_K{K}']
    if not b1: continue
    ban={l['player'] for l in b1['legs']}
    for lo,hi in [(50,80),(60,90)]:
        R[f'b2_{lo}_{hi}_K{K}_banb1K{K}']=summ(f'b2_{lo}_{hi}_K{K}',solve(C2,lo,hi,K,ban=ban))
json.dump(dict(R=R,totals=TOT,cands={g:[(c['player'],c['leg'],round(c['p'],3),c['price']) for c in v] for g,v in CY.items()}),open(f'yesonly_tol{TOL}.json','w'),indent=1)
