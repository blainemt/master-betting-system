"""Dec 1 2026 forced-attempt parlays (Blaine: 'we only do parlays'). Builds 3 tickets x 2 variants from clean NBA legs, creates combos + OWN RFQs."""
import json,sys,math,collections
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); TC=10200
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
TIP={'MEMPHI':'4:00 PM','INDCLE':'4:00 PM','ATLMIA':'4:30 PM','NYKCHI':'5:00 PM','LACPHX':'6:00 PM','UTAGSW':'7:00 PM','MINPOR':'8:00 PM'}
C=[c for c in json.load(open('pool.json')) if c['ask']<=0.95 and c['model_p']>=0.85]
for c in C:
    gap=c['model_p']-c['ask']; c['cal_use']=min(c['cal_p'],c['ask']) if gap>0.08 else c['cal_p']
C.sort(key=lambda c:-c['cal_use'])
# ticket game groups (<=2 legs/game, distinct players, legs not reused across tickets)
GROUPS={'T1':['LACPHX','MINPOR','UTAGSW'],'T2':['NYKCHI','ATLMIA','MEMPHI'],'T3':['INDCLE','LACPHX','UTAGSW']}
used=set(); T={}
for tid,gs in GROUPS.items():
    legs=[]
    for g in gs:
        pick=[]
        for c in C:
            if c['game']==g and c['t'] not in used and c['player'] not in {x['player'] for x in legs+pick} and not any(p['player']==c['player'] for p in pick):
                pick.append(c)
            if len(pick)==2: break
        legs+=pick
    for c in legs: used.add(c['t'])
    T[tid]=legs
VAR={}
for tid,legs in T.items():
    VAR[tid+'a']=legs                       # 6 legs, 3 games, 2/game
    VAR[tid+'b']=[l for i,l in enumerate(legs) if i%2==0]  # 3 legs, 1/game
allt=sorted({c['t'] for v in VAR.values() for c in v}); A={}
s,j=kq.req('GET',P+'/markets?limit=200&tickers='+','.join(allt)); A.update({m['ticker']:m for m in j['markets']})
R=json.load(open('rfqs.json')); ONLY=sys.argv[1:]
for tag,legs in VAR.items():
    if ONLY and tag not in ONLY: continue
    lg=[]
    for c in legs:
        m=A[c['t']]; lg.append(dict(ticker=c['t'],leg=c['player'],game=c['game'],tip=TIP[c['game']]+' PT',market=c['ser'],line=f"{c['k']}+",side='yes',live_ask=float(m['yes_ask_dollars']),model_p=c['model_p'],cal_p=c['cal_p'],cal_use=c['cal_use'],status=m['status'],ev=m['event_ticker']))
    if any(l['status']!='active' for l in lg): print(tag,'inactive'); continue
    pa=math.prod(l['live_ask'] for l in lg)
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=l['ticker'],event_ticker=l['ev'],side='yes') for l in lg],with_market_payload=False))
    if s!=200: print(tag,'create fail',s,str(j)[:300]); continue
    mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
    if s not in(200,201): print(tag,'rfq fail',s,r); continue
    cj=math.prod(l['cal_use'] for l in lg); mj=math.prod(l['model_p'] for l in lg)
    R[tag]=dict(tag=tag,n_legs=len(lg),games=sorted({l['game'] for l in lg}),legs=lg,mve=mt,rfq=r['id'],tc=TC,posted_mult=round(1/pa,2),ask_joint=pa,cal_joint=cj,model_joint=mj,exp_miss=round(sum(1-l['model_p'] for l in lg),3),ts_rfq=datetime.now(PT).isoformat(timespec='seconds'),label='forced attempt')
    open(LOG,'a').write(json.dumps(dict(ts_pt=R[tag]['ts_rfq'],source='dec01_today_forced',event='rfq_variant',tag=tag,mve=mt,rfq=r['id'],tc=TC,n_legs=len(lg),posted_mult=R[tag]['posted_mult'],cal_joint=cj,legs=[l['ticker'] for l in lg],label='forced attempt'))+'\n')
    print(tag,len(lg),R[tag]['games'],'posted',R[tag]['posted_mult'],'cal_joint',round(cj,3),'model',round(mj,3),'expmiss',R[tag]['exp_miss'],flush=True)
json.dump(R,open('rfqs.json','w'),default=str)
