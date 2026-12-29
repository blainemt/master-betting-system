import sys,json,math
sys_b1=sys.argv[1] if len(sys.argv)>1 else '20_32_K2'
sys.argv=['build_dkbig.py','0.04']
src=open('build_dkbig.py').read().split('R={}')[0]; exec(src)
R0=json.load(open('dkbig_tol0.04.json'))['R']; b1=R0[sys_b1]; ban={l['player'] for l in b1['legs']}
# market-priced game total unders (Model = Kalshi mid; our NBA totals model is NOT calibrated -> no edge claimed)
st,j=req('GET','/trade-api/v2/markets?series_ticker=KXNBATOTAL&status=open&limit=1000')
G={}
for m in j['markets']:
    if '26OCT30' not in m['ticker']: continue
    ya=float(m['yes_ask_dollars'] or 0); yb=float(m['yes_bid_dollars'] or 0); na=float(m['no_ask_dollars'] or 0)
    if not (.35<na<.65): continue
    ev=m['ticker'].split('-')[1]; G.setdefault(ev,[]).append((abs(na-.5),m,1-(ya+yb)/2,na))
gm={'CHAWAS':'CHA@WSH','NYKPHI':'NY@PHI','ORLTOR':'ORL@TOR','DETBKN':'DET@BKN','CHIBOS':'CHI@BOS','HOUDAL':'HOU@DAL','LACMIN':'LAC@MIN','INDMIA':'IND@MIA','DENPHX':'DEN@PHX','LALGSW':'LAL@GS'}
TOT=[]
for ev,L in G.items():
    _,m,p,na=min(L,key=lambda t:t[0]); game=gm.get(ev[7:],ev)
    ref=next((c for v in C.values() for c in v if c['game']==game),None)
    if not ref: continue
    line=m.get('yes_sub_title','').replace('Over ','').replace(' points','')
    TOT.append(dict(game=game,start_pt=ref['start_pt'],start_utc=ref['start_utc'],player=f'{game} total',ticker=m['ticker'],event=ev,stat='total',k=line,book_nb=p,side='no',leg=f'Under {line} total points',p=p,price=na))
for t in TOT: print('TOT',t['game'],t['leg'],'mid %.2f ask %.2f'%(t['p'],t['price']))
C2={g:list(v) for g,v in C.items()}
for t in TOT: C2.setdefault(t['game'],[]).append(t)
R={}
for name,CC in [('props',C),('props+totals',C2)]:
    for lo,hi in [(50,110),(75,150)]:
        for K in (2,4,8):
            R[f'{name}_{lo}_{hi}_K{K}']=summ(f'{name}_{lo}_{hi}_K{K}',solve(CC,lo,hi,K,ban=ban))
json.dump(dict(bet1=b1,ban=sorted(ban),R=R,totals=TOT),open('bet2.json','w'),indent=1)
