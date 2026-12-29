"""Nov 30 tonight: create combo + RFQ per set. UNCALIBRATED / NOT 90/90. Usage: rfq.py TC tag..."""
import json,sys,math
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
SETS=json.load(open('sets.json')); POOL={c['t']:c for c in json.load(open('pool.json'))}
TC=int(sys.argv[1]); only=sys.argv[2:]
allt=sorted({t for k,s in SETS.items() if k in only for t in s}); A={}
for i in range(0,len(allt),100):
    s,j=kq.req('GET',P+'/markets?limit=200&tickers='+','.join(allt[i:i+100])); A.update({m['ticker']:m for m in j['markets']})
try: R=json.load(open('rfqs.json'))
except Exception: R={}
for tag in only:
    legs=SETS[tag]; lg=[]
    for t in legs:
        m=A[t]; c=POOL[t]
        lg.append(dict(ticker=t,leg=c['player'],game=c['game'],tip=c['tip'],market=c['ser'],line=c['line'],side='yes',live_ask=float(m['yes_ask_dollars']),pool_ask=c['ask'],model_p=c['model_p'],status=m['status'],injury=c['injury'],calibration='UNCALIBRATED / NOT 90/90'))
    if any(l['status']!='active' for l in lg): print(tag,'inactive leg skip'); continue
    pa=math.prod(l['live_ask'] for l in lg)
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=t,event_ticker=POOL[t]['ev'],side='yes') for t in legs],with_market_payload=False))
    if s!=200: print(tag,'create fail',s,str(j)[:300]); continue
    mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
    if s not in(200,201): print(tag,'rfq fail',s,r); continue
    mj=math.prod(l['model_p'] for l in lg)
    R[tag]=dict(tag=tag,n_legs=len(lg),games=sorted({l['game'] for l in lg}),legs=lg,mve=mt,rfq=r['id'],tc=TC,posted_mult=round(1/pa,2),ask_joint=pa,model_joint=mj,model_1inN=round(1/mj,1),exp_miss=round(sum(1-l['model_p'] for l in lg),3),ts_rfq=datetime.now(PT).isoformat(timespec='seconds'))
    open(LOG,'a').write(json.dumps(dict(ts_pt=R[tag]['ts_rfq'],source='nov30_tonight',event='rfq_variant',tag=tag,mve=mt,rfq=r['id'],tc=TC,n_legs=len(lg),posted_mult=R[tag]['posted_mult'],model_1inN=R[tag]['model_1inN'],exp_miss=R[tag]['exp_miss'],legs=[l['ticker'] for l in lg],calibration='UNCALIBRATED / NOT 90/90'))+'\n')
    print(tag,len(lg),'posted',R[tag]['posted_mult'],'model 1in',R[tag]['model_1inN'],'expmiss',R[tag]['exp_miss'],mt,flush=True)
json.dump(R,open('rfqs.json','w'),default=str)
