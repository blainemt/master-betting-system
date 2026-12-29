"""Nov 29 noon PT one-time Blaine 750x attempt (five $1 parlays). Quote collector. ALL LEGS UNCALIBRATED / NOT 90/90."""
import json,time,sys,math
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); uid='<redacted>'; SELF='<redacted>'
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
SETS=json.load(open('sets.json')); POOL={c['t']:c for c in json.load(open('pool.json'))}
TC=10450
allt=sorted({l[0] for s in SETS.values() for l in s}); A={}
for i in range(0,len(allt),100):
    s,j=kq.req('GET',P+'/markets?limit=200&tickers='+','.join(allt[i:i+100])); A.update({m['ticker']:m for m in j['markets']})
R={}
for tag,legs in SETS.items():
    lg=[]
    for t,side in legs:
        m=A[t]; c=POOL[t]; ask=float(m['yes_ask_dollars']) if side=='yes' else float(m['no_ask_dollars'])
        lg.append(dict(ticker=t,leg=c['player'],game=c['game'],tip=c['tip'],market=c['ser'],line=c['line'],side=side,live_ask=ask,pool_ask=c['ask'],model_p=c['model_p'],status=m['status'],injury=c['injury'],calibration='UNCALIBRATED / NOT 90/90'))
    if any(l['status']!='active' for l in lg): print(tag,'inactive leg skip'); continue
    pa=math.prod(l['live_ask'] for l in lg)
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=t,event_ticker=POOL[t]['ev'],side=sd) for t,sd in legs],with_market_payload=False))
    if s!=200: print(tag,'create fail',s,j); continue
    mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
    if s not in(200,201): print(tag,'rfq fail',s,r); continue
    R[tag]=dict(tag=tag,n_legs=len(lg),games=sorted({l['game'] for l in lg}),legs=lg,mve=mt,rfq=r['id'],posted_mult=round(1/pa,2),ask_joint=pa,ts_rfq=datetime.now(PT).isoformat(timespec='seconds'))
    print(tag,len(lg),'posted',R[tag]['posted_mult'],flush=True)
json.dump(R,open('rfqs.json','w'),default=str)
