exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time
LOG='/workspace/master-betting/data/live_snipe/combos_2026-10-21.jsonl'
L=json.load(open('/tmp/b8_sel.json'))
s,b=req('GET','/trade-api/v2/portfolio/balance'); bal=b['balance']/100
tgt=int(min(9.2,bal/1.075)*10000)
HH=[l for l in L if l['stat']!='KXNBAGAME']; OPT={'H':HH,'H2':L}
out={}
for k,legs in OPT.items():
    pa=ps=1
    for l in legs: pa*=l['ask']; ps*=l['shrunk']; l['ok']=True
    sel=[dict(market_ticker=l['ticker'],event_ticker='-'.join(l['ticker'].split('-')[:2]),side=l['side']) for l in legs]
    s,j=req('POST','/trade-api/v2/multivariate_event_collections/KXMVESPORTSMULTIGAMEEXTENDED-R',dict(selected_markets=sel,with_market_payload=True))
    if s!=200: print(k,'create fail',s,j); continue
    mt=j['market_ticker']
    s,r=req('POST','/trade-api/v2/communications/rfqs',dict(market_ticker=mt,target_cost_centi_cents=tgt,rest_remainder=False))
    print(k,mt,s,r,'prod_ask',round(pa,4),'shrunk',round(ps,4))
    out[k]=dict(legs=legs,market=mt,rfq=r.get('id') if isinstance(r,dict) else None,prod_ask=pa,joint_shrunk=ps,balance=bal,target_cost=tgt/10000)
    open(LOG,'a').write(json.dumps(dict(stage='candidate',tag='bet8_'+k,ts=time.time(),**out[k]),default=str)+'\n')
json.dump(out,open('/tmp/b8.json','w'),default=str)
