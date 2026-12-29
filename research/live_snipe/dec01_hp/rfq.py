"""Build high-payout forced-attempt tickets (2 legs/game max, distinct players, our model p only) + OWN RFQs.  usage: rfq.py"""
import json,sys,math
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); TC=10600
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
TIP={'LACPHX':'6:00 PM','UTAGSW':'7:00 PM','MINPOR':'8:00 PM','DALSEA':'6:40 PM','MINANA':'7:00 PM','VGKLA':'7:00 PM'}
D=json.load(open('pool.json')); C=D['legs']
for c in C:
    c['cal_use']=min(c['cal_p'],c['ask']) if c['model_p']-c['ask']>0.08 else c['cal_p']; c['r']=c['cal_use']/(c['ask']+c['fee'])
SPEC={'H50':(['LACPHX','UTAGSW','MINPOR','VGKLA'],0.58),'H100':(['LACPHX','UTAGSW','MINPOR','MINANA','DALSEA'],0.60),'H250':(['LACPHX','UTAGSW','MINPOR','MINANA','DALSEA','VGKLA'],0.61)}
if len(sys.argv)>1 and sys.argv[1]=='spec': SPEC=json.loads(sys.argv[2])
used=set();T={}
try: used|={l['ticker'] for r in json.load(open('rfqs.json')).values() if r.get('tag') in('H50','H100') for l in r['legs']}
except Exception: pass
for tid,(gs,a) in SPEC.items():
    legs=[]
    for g in gs:
        pick=[]
        for c in sorted([c for c in C if c['game']==g and c['t'] not in used],key=lambda c:-(c['r']-1.5*abs(c['ask']-a))):
            if c['player'] in {x['player'] for x in pick}: continue
            pick.append(c)
            if len(pick)==2: break
        legs+=pick
    for c in legs: used.add(c['t'])
    T[tid]=legs
allt=sorted({c['t'] for v in T.values() for c in v}); A={}
s,j=kq.req('GET',P+'/markets?limit=200&tickers='+','.join(allt)); A.update({m['ticker']:m for m in j['markets']})
try: R=json.load(open('rfqs.json'))
except Exception: R={}
for tag,legs in T.items():
    lg=[]
    for c in legs:
        m=A[c['t']]; lg.append(dict(ticker=c['t'],leg=c['player'],game=c['game'],tip=TIP[c['game']]+' PT',market=c['ser'],line=f"{c['k']}+",side='yes',live_ask=float(m['yes_ask_dollars']),model_p=c['model_p'],cal_p=c['cal_p'],cal_use=c['cal_use'],status=m['status'],ev=m['event_ticker'],espn_status=c['espn_status'],off_status=c['off_status']))
    if any(l['status']!='active' for l in lg): print(tag,'inactive'); continue
    pa=math.prod(l['live_ask'] for l in lg)
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=l['ticker'],event_ticker=l['ev'],side='yes') for l in lg],with_market_payload=False))
    if s!=200: print(tag,'create fail',s,str(j)[:300]); continue
    mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
    if s not in(200,201): print(tag,'rfq fail',s,r); continue
    cj=math.prod(l['cal_use'] for l in lg); mj=math.prod(l['model_p'] for l in lg)
    R[tag]=dict(tag=tag,n_legs=len(lg),games=sorted({l['game'] for l in lg}),legs=lg,mve=mt,rfq=r['id'],tc=TC,posted_mult=round(1/pa,2),ask_joint=pa,cal_joint=cj,model_joint=mj,exp_miss=round(sum(1-l['model_p'] for l in lg),3),ts_rfq=datetime.now(PT).isoformat(timespec='seconds'),label='forced attempt/high-payout')
    open(LOG,'a').write(json.dumps(dict(ts_pt=R[tag]['ts_rfq'],source='dec01_hp_forced',event='rfq_variant',tag=tag,mve=mt,rfq=r['id'],tc=TC,n_legs=len(lg),posted_mult=R[tag]['posted_mult'],cal_joint=cj,legs=[l['ticker'] for l in lg],label='forced attempt/high-payout'))+'\n')
    print(tag,len(lg),R[tag]['games'],'posted',R[tag]['posted_mult'],'cal_joint',round(cj,4),'model',round(mj,4),'expmiss',R[tag]['exp_miss'],flush=True)
    for l in lg: print('    ',l['ticker'],l['live_ask'],round(l['model_p'],3))
json.dump(R,open('rfqs.json','w'),default=str)
