"""Nov 29 ~3 PM PT Blaine two $1 tickets (500x, 250x). Quote collector. UNCALIBRATED / NOT 90/90."""
import json,sys,math
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles')
SETS=json.load(open('sets.json')); POOL={c['t']:c for c in json.load(open('pool.json'))}
TC=int(sys.argv[1]) if len(sys.argv)>1 else 10450
only=sys.argv[2:] 
allt=sorted({t for s in SETS.values() for t in s}); A={}
for i in range(0,len(allt),100):
    s,j=kq.req('GET',P+'/markets?limit=200&tickers='+','.join(allt[i:i+100])); A.update({m['ticker']:m for m in j['markets']})
try: R=json.load(open('rfqs.json'))
except: R={}
for tag,legs in SETS.items():
    if only and tag not in only: continue
    lg=[]
    for t in legs:
        m=A[t]; c=POOL[t]
        lg.append(dict(ticker=t,leg=c['player'],game=c['game'],tip=c['tip'],market=c['ser'],line=c['line'],side='yes',live_ask=float(m['yes_ask_dollars']),pool_ask=c['ask'],model_p=c['model_p'],status=m['status'],injury=c['injury'],stat_state='at rfq',live_stat_at_rfq=c.get('live_stat'),espn_at_rfq=c.get('espn'),calibration='UNCALIBRATED / NOT 90/90'))
    if any(l['status']!='active' for l in lg): print(tag,'inactive leg skip'); continue
    pa=math.prod(l['live_ask'] for l in lg)
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=t,event_ticker=POOL[t]['ev'],side='yes') for t in legs],with_market_payload=False))
    if s!=200: print(tag,'create fail',s,str(j)[:300]); continue
    mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
    if s not in(200,201): print(tag,'rfq fail',s,r); continue
    key=tag if tag not in R else tag+f'_tc{TC}'
    R[key]=dict(tag=key,n_legs=len(lg),games=sorted({l['game'] for l in lg}),legs=lg,mve=mt,rfq=r['id'],tc=TC,posted_mult=round(1/pa,2),ask_joint=pa,model_joint=math.prod(l['model_p'] for l in lg),ts_rfq=datetime.now(PT).isoformat(timespec='seconds'))
    print(key,len(lg),'posted',R[key]['posted_mult'],mt,flush=True)
json.dump(R,open('rfqs.json','w'),default=str)
