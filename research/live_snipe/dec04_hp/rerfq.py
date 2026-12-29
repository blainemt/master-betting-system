"""Re-post OWN RFQ for an existing tag (same mve leg set): delete our old RFQ (stale quotes), create fresh one. usage: rerfq.py TAG"""
import json,sys; sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); import kq
from datetime import datetime; from zoneinfo import ZoneInfo
P='/trade-api/v2'; R=json.load(open('rfqs.json'))
for tag in sys.argv[1:]:
    r=R[tag]; s,d=kq.req('DELETE',P+f"/communications/rfqs/{r['rfq']}"); print(tag,'delete old',r['rfq'],s)
    s,n=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=r['mve'],target_cost_centi_cents=r['tc'],rest_remainder=False)); print(tag,'new',s,n)
    if s in(200,201): r.setdefault('old_rfqs',[]).append(r['rfq']); r['rfq']=n['id']; r['ts_rfq']=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(timespec='seconds')
json.dump(R,open('rfqs.json','w'),default=str)
