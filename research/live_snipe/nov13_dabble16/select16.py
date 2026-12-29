"""Nov 13 Dabble 16 (single slip, all sports pooled). BUILD ONLY. Read-only on inputs.
Candidates:
 A) model-backed NBA/NHL (cands.json): two-sided, ESPN-injury clean, gap(model - each market) < 8pt (Nov 13 rule d239536d),
    model >= market_mean - 5pt, no PRA/combos, NBA proj min >= 20 (More >= 26). p_est = mean(model, market_mean).
 B) market-only (no model pmf): NHL Less 0.5 goals/assists, NBA steals/blocks, CBB/CFB board props. p_est = market_mean
    (Kalshi mid if present & Dabble no-vig; Kalshi/Dabble must agree within 8pt). Single-source (Dabble-only) legs haircut 1pt.
Exclusions: NO players (Murphy/McGowens newly Out, Murray DTD after the Nov 12 21:15 model), ESPN Out/DTD/Q players, EXCL args.
Caps: 1 stat per player; <=2 legs per game (2nd must be other team AND other stat) except NHL <=3 per game, <=2 per team.
Greedy by p_est (max joint under caps)."""
import json,sys,math,collections
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting')
import dabble_payouts as dp
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(timezone.utc)
EXCL=set(json.load(open('excl.json'))) if len(sys.argv)>1 and sys.argv[1]=='--excl' else set()
C=json.load(open('cands.json'))['cands']
def amer(d): return None if not d else (round((d-1)*100) if d>=2 else round(-100/(d-1)))
COMBO={'points_rebounds_assists','points_rebounds','points_assists','rebounds_assists','blocks_steals'}
X=[]
for c in C:
    if not c['two_sided'] or c['injury_flag'] or c['dabble_novig_p'] is None or c['stat'] in COMBO: continue
    if c['team']=='NO' or c['player'] in EXCL: continue
    d=c['dabble_novig_p']; k=c['kalshi_mid_p']; m=c['model_p']
    mk=[v for v in (d,k) if v is not None]; mm=sum(mk)/len(mk)
    if k is not None and abs(d-k)>=.08: continue
    if m is not None:
        if any(m-v>=.08 for v in mk) or m<mm-.05: continue
        if c['league']=='nba':
            pm=c['proj_min'] or 0
            if pm<20 or (pm<26 and c['side']=='More'): continue
        pe=(m+mm)/2; src='model+market'
    else:
        ok=(c['league']=='nhl' and c['side']=='Less' and c['stat'] in('goals','assists') and c['line']==0.5) or \
           (c['league']=='nba' and c['stat'] in('steals','blocks','turnovers') and (c['proj_min'] or 0)>=20)
        if not ok: continue
        pe=mm-(0 if k is not None else .01); src='market-only'
    X.append(dict(c,mkt_mean=round(mm,4),p_est=round(pe,4),source=src))
# CBB/CFB market-only from board_extra.json
b=json.load(open('board_extra.json'))
for r in b['rows']:
    st=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'))
    if st.astimezone(PT).date().isoformat()!='2026-11-13' or st<now+timedelta(minutes=20): continue
    if not(r['over'] and r['under'] and r['over_price'] and r['under_price']) or r['player'] in EXCL: continue
    io,iu=1/r['over_price'],1/r['under_price']; dn=io/(io+iu)
    for side,p,dec in (('More',dn,r['over_price']),('Less',1-dn,r['under_price'])):
        X.append(dict(league=r['league'],game=r['game'],fixture_id=r['fixture_id'],start_utc=r['start_utc'],start_pt=st.astimezone(PT).strftime('%-I:%M %p PT'),
            player=r['player'],team=None,stat=r['stat'],line=float(r['line']),side=side,model_p=None,kalshi_mid_p=None,kalshi_ticker=None,kalshi_bid_ask=None,
            dabble_novig_p=round(p,4),board_decimal=dec,two_sided=True,injury='not checked (no ESPN CBB/CFB injury feed)',injury_flag=False,proj_min=None,
            market_id=r['market_id'],selection_id=r['over_selection_id' if side=='More' else 'under_selection_id'],price_id=r['over_price_id' if side=='More' else 'under_price_id'],
            mkt_mean=round(p,4),p_est=round(p-.01,4),source='market-only'))
for c in X:
    opp=[x for x in X if x['market_id']==c['market_id'] and x['side']!=c['side']]
    a=amer(c['board_decimal']); o=amer(opp[0]['board_decimal']) if opp else None
    t=dp.leg_tier(a,o); c.update(american=a,opp_american=o,mult_inferred=t['multiplier'],mult_status=t['status'])
X.sort(key=lambda c:-c['p_est'])
json.dump(X,open('pool16.json','w'),indent=1)
S=[];pc=set();gc=collections.Counter();tc=collections.Counter()
for c in X:
    if len(S)==16: break
    if c['player'] in pc: continue
    g=c['game']; cap=3 if c['league']=='nhl' else 2
    if gc[g]>=cap: continue
    same=[s for s in S if s['game']==g]
    if c['league']!='nhl' and same and (same[0]['team']==c['team'] or same[0]['stat']==c['stat'] or c['team'] is None): continue
    if c['league']=='nhl' and c['team'] and tc[(g,c['team'])]>=2: continue
    S.append(c);pc.add(c['player']);gc[g]+=1;tc[(g,c['team'])]+=1
S.sort(key=lambda c:(c['start_utc'],c['game']))
for c in S: print(f"{c['start_pt']:>11} {c['league']} {c['game'][:30]:30} {c['player'][:22]:22} {c['team']} {c['side']:4} {c['line']:>5} {c['stat'][:13]:13} pe{c['p_est']:.3f} m{c['model_p']} d{c['dabble_novig_p']} k{c['kalshi_mid_p']} {c['american']}/{c['opp_american']} x{c['mult_inferred']} {c['source']} min{round(c['proj_min'] or 0)}")
print('n',len(S),'joint p_est %.5f'%math.prod(c['p_est'] for c in S))
json.dump(S,open('sel16.json','w'),indent=1)
print('--- next best not selected');k=0
for c in X:
    if c not in S and c['player'] not in pc:
        print(f"   {c['league']} {c['game'][:28]:28} {c['player'][:22]:22} {c['team']} {c['side']} {c['line']} {c['stat']} pe{c['p_est']} m{c['model_p']} d{c['dabble_novig_p']} k{c['kalshi_mid_p']}");k+=1
        if k>30:break
