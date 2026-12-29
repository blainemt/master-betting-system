# Quote-only: create MVE combo + RFQ, poll quotes, then DELETE the RFQ. Places nothing.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,sys,math
LOG='/workspace/master-betting/data/live_snipe/combos_2026-10-29.jsonl'
out={}
for mode in sys.argv[1:]:
    legs=json.load(open(f'/tmp/b29_{mode}.json'))
    sel=[dict(market_ticker=r['ticker'],event_ticker=r['event'],side='yes') for r in legs]
    s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=sel,with_market_payload=True))
    if s!=200: print(mode,'create fail',s,j); continue
    mt=j['market_ticker']; pa=math.prod(r['ask'] for r in legs)
    s,r=req('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=14000,rest_remainder=False))
    print(mode,mt,'rfq',s,r,'n',len(legs),'prod_ask',f'{pa:.3e}')
    out[mode]=dict(mt=mt,rfq=r.get('id'),pa=pa,n=len(legs),quotes=[])
s,me=req('GET','/trade-api/v2/communications/id'); uid=me.get('user_id')
t0=time.time()
while time.time()-t0<40:
    for mode,v in out.items():
        s,q=req('GET',f"/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&market_ticker={v['mt']}")
        for x in q.get('quotes') or []:
            if x['rfq_id']==v['rfq'] and x['status']=='open':
                y=1-float(x['no_bid_dollars']); v['quotes'].append(y)
    time.sleep(4)
for mode,v in out.items():
    best=min(v['quotes']) if v['quotes'] else None
    print(mode,'n',v['n'],'prod_ask',f"{v['pa']:.3e}",'best_yes',best,'mult',round(1/best,1) if best else None,'haircut',round(best/v['pa'],2) if best else None)
    req('DELETE',f"/trade-api/v2/communications/rfqs/{v['rfq']}")
    open(LOG,'a').write(json.dumps(dict(stage='quote_only',tag='b29_'+mode,ts=time.time(),market=v['mt'],rfq=v['rfq'],n=v['n'],prod_ask=v['pa'],best_yes=best))+'\n')
