raise SystemExit('RETIRED 2026-10-29: blind accept of a hard-coded quote; use research/live_snipe/quote_accept.choose()')
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,time
R='60bd5b12-06e7-4703-95f7-82c1e5ad95db';Q='c3777c12-b327-4aa7-b266-d5247b92eec2';MT='KXMVECROSSCATEGORY-S20267SQBYZ5QJOJGS4RP-CWFTQHWZJ'
s,q=req('GET',f'/trade-api/v2/communications/quotes/{Q}'); print('pre',s,{k:q.get('quote',q).get(k) for k in ('status','no_bid_dollars','executed_ts')} if isinstance(q,dict) else q)
s,p=req('GET',f'/trade-api/v2/portfolio/positions?ticker={MT}'); print('prepos',s,p.get('market_positions') if isinstance(p,dict) else p)
t0=time.time()
s,r=req('PUT',f'/trade-api/v2/communications/rfqs/{R}/quotes/{Q}/accept',{"accepted_side":"no"}); print('accept',s,r)
open('/workspace/master-betting/data/live_snipe/combos_2026-10-21.jsonl','a').write(json.dumps(dict(stage='accept_sent',tag='bet7_D5',ts=t0,rfq=R,quote=Q,market=MT,resp=[s,str(r)]))+'\n')
