# QUOTE ONLY - never accepts. Creates MVE combo ticker, opens RFQ, collects quotes ~60s, then DELETES the RFQ.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time,math
uid='<redacted>'
V={'K13_226x':json.load(open('frontier_225_265_tol0.04.json'))['13'],'K7_225x':json.load(open('frontier_225_265_tol0.04.json'))['7'],'K13_247x':json.load(open('frontier_245_290_tol0.04.json'))['13']}
TARGET_CC=46000  # ~$4.60 + fee
out={}
rf={}
for t,v in V.items():
    L=v['legs']; pa=math.prod(r['ask'] for r in L)
    s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R',dict(selected_markets=[dict(market_ticker=r['ticker'],event_ticker=r['event'],side=r['side']) for r in L],with_market_payload=True))
    if s!=200: print(t,'create fail',s,j); continue
    mt=j['market_ticker']
    s,r=req('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=TARGET_CC,rest_remainder=False))
    if s not in (200,201): print(t,'rfq fail',s,r); continue
    rf[t]=dict(rfq=r['id'],mt=mt,pa=pa); print(time.strftime('%H:%M:%S'),t,mt,'pa',pa,flush=True)
t0=time.time(); best={}
while time.time()-t0<60:
    for t,v in rf.items():
        s,q=req('GET',f"/trade-api/v2/communications/quotes?rfq_creator_user_id={uid}&rfq_id={v['rfq']}&limit=100")
        qs=[x for x in q.get('quotes') or [] if x['rfq_id']==v['rfq'] and x['status']=='open']
        for x in qs:
            y=1-float(x['no_bid_dollars'])
            if y>0 and (t not in best or y<best[t]['yes']): best[t]=dict(yes=y,mult=1/y,quote_id=x['id'],at=time.strftime('%H:%M:%S'),n_open=len(qs))
    time.sleep(5)
for t,v in rf.items():
    s,_=req('DELETE',f"/trade-api/v2/communications/rfqs/{v['rfq']}"); print(t,'rfq deleted',s)
    b=best.get(t); out[t]=dict(market=v['mt'],rfq=v['rfq'],prod_ask=v['pa'],posted_mult=1/v['pa'],best=b,ratio_vs_posted=(b['mult']*v['pa']) if b else None,gate_ok=(b['mult']*v['pa']>=0.8) if b else None)
    print(t,json.dumps(out[t]))
json.dump(out,open('quotes.json','w'),indent=1)
s,bal=req('GET','/trade-api/v2/portfolio/balance'); print('balance',bal.get('balance_dollars', bal.get('balance')))
