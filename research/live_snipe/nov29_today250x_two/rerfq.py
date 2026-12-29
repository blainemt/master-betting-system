import json,sys;sys.path.insert(0,'/tmp');import kq
from datetime import datetime
from zoneinfo import ZoneInfo
P='/trade-api/v2'; R=json.load(open('rfqs.json'))
for tag in sys.argv[1:]:
    r=R[tag]
    print(tag,'del',kq.req('DELETE',P+'/communications/rfqs/'+r['rfq'])[0])
    s,x=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=r['mve'],target_cost_centi_cents=13000,rest_remainder=False)); print(tag,s,x)
    if s in(200,201): r.setdefault('old_rfqs',[]).append(r['rfq']); r['rfq']=x['id']; r['tc']=13000; r['ts_rfq']=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(timespec='seconds')
json.dump(R,open('rfqs.json','w'),default=str)
