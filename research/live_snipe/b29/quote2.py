exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,math,sys
LOG='/workspace/master-betting/data/live_snipe/combos_2026-10-29.jsonl'
legs=json.load(open('/tmp/b29_big.json'))
sel=[dict(market_ticker=r['ticker'],event_ticker=r['event'],side='yes') for r in legs]
s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=sel,with_market_payload=True)); mt=j['market_ticker']
s,r=req('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=14000,rest_remainder=False)); rid=r['id']; print(mt,rid,flush=True)
seen=[];t0=time.time()
while time.time()-t0<120:
    s,q=req('GET',f"/trade-api/v2/communications/quotes?rfq_id={rid}")
    for x in q.get('quotes') or []:
        if x['rfq_id']==rid: seen.append((round(time.time()-t0),x['status'],1-float(x['no_bid_dollars'])))
    time.sleep(5)
req('DELETE',f"/trade-api/v2/communications/rfqs/{rid}")
ys=[y for _,st,y in seen]
print('quotes',seen[-10:],'best',min(ys) if ys else None, 'mult',round(1/min(ys),1) if ys else None)
open(LOG,'a').write(json.dumps(dict(stage='quote_only',tag='b29_big_retry',ts=time.time(),market=mt,rfq=rid,n=len(legs),best_yes=min(ys) if ys else None))+'\n')
