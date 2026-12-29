"""Nov 29 ~1:50 PM PT Blaine live 40+ leg attempt. ONE ticket. ALL LEGS UNCALIBRATED / NOT 90/90 (ranking only)."""
import json,math,sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; PT=ZoneInfo('America/Los_Angeles'); import os; TC=int(os.environ.get('TC','10500'))
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
S=json.load(open(sys.argv[1])); tags=sys.argv[2:] or list(S)
try: R=json.load(open('rfqs.json'))
except Exception: R={}
for tag in tags:
    legs=S[tag]; tk=[c['t'] for c in legs]
    s,j=kq.req('GET',P+'/markets?limit=200&tickers='+','.join(tk)); A={m['ticker']:m for m in j['markets']}
    if any(A[t]['status']!='active' for t in tk): print(tag,'inactive leg'); continue
    lg=[dict(ticker=c['t'],leg=c['player'],game=c['game'],market=c['ser'],line=c['line'],side='yes',live_ask=float(A[c['t']]['yes_ask_dollars']),model_p=c['model_p_live'],model_p_pre=c['model_p_pre'],cur_stat_at_build=c['cur'],calibration='UNCALIBRATED / ranking only') for c in legs]
    pa=math.prod(l['live_ask'] for l in lg)
    s,j=kq.req('POST',P+'/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=c['t'],event_ticker=c['ev'],side='yes') for c in legs],with_market_payload=False))
    if s!=200: print(tag,'create fail',s,j); continue
    mt=j['market_ticker']; s,r=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TC,rest_remainder=False))
    if s not in(200,201): print(tag,'rfq fail',s,r); continue
    R[tag]=dict(tag=tag,n_legs=len(lg),games=sorted({l['game'] for l in lg}),legs=lg,mve=mt,rfq=r['id'],posted_mult=round(1/pa,2),ask_joint=pa,ts_rfq=datetime.now(PT).isoformat(timespec='seconds'),source='nov29_live40plus_RFQ')
    open(LOG,'a').write(json.dumps(R[tag],default=str)+'\n')
    print(tag,len(lg),'posted',R[tag]['posted_mult'],mt,flush=True)
json.dump(R,open('rfqs.json','w'),default=str)
