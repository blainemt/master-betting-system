# Quote-only for C1 + C2: create combo, RFQ, watch quotes ~75s, DELETE RFQ. Places nothing.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,math
LOG='/workspace/master-betting/data/live_snipe/combos_2026-10-29.jsonl'
SETS={'C1':('research/live_snipe/c1/legs_C1.json','yes'),'C2':('research/live_snipe/c2/legs_C2.json','no')}
out={}
for t,(f,side) in SETS.items():
    L=json.load(open('/workspace/master-betting/'+f))
    s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=r['ticker'],event_ticker=r['event'],side=side) for r in L],with_market_payload=True))
    if s!=200: print(t,'create fail',s,j); continue
    mt=j['market_ticker']; pa=math.prod(r['ask'] for r in L)
    s,r=req('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=13900,rest_remainder=False))
    print(t,mt,'rfq',s,r.get('id'),'n',len(L),'prod_ask',f'{pa:.3e}',flush=True)
    if s in (200,201): out[t]=dict(mt=mt,rfq=r['id'],pa=pa,n=len(L),q=[])
t0=time.time()
while time.time()-t0<75:
    for t,v in out.items():
        s,q=req('GET',f"/trade-api/v2/communications/quotes?rfq_id={v['rfq']}")
        for x in q.get('quotes') or []:
            if x['rfq_id']==v['rfq']: v['q'].append((round(time.time()-t0),x['status'],1-float(x['no_bid_dollars'])))
    time.sleep(5)
for t,v in out.items():
    req('DELETE',f"/trade-api/v2/communications/rfqs/{v['rfq']}")
    ys=[y for _,st,y in v['q'] if st=='open']; best=min(ys) if ys else None
    print(t,'n',v['n'],'best_yes',best,'mult',round(1/best,1) if best else None,'haircut',round(best/v['pa'],2) if best else None,'seen',v['q'][-4:],flush=True)
    open(LOG,'a').write(json.dumps(dict(stage='quote_only',tag=t,ts=time.time(),market=v['mt'],rfq=v['rfq'],n=v['n'],prod_ask=v['pa'],best_yes=best))+'\n')
