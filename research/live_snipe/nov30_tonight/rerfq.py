import json,sys;sys.path.insert(0,'/tmp');import kq
from datetime import datetime
from zoneinfo import ZoneInfo
P='/trade-api/v2'; R=json.load(open('rfqs.json')); LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
for tag in sys.argv[1:]:
    r=R[tag]
    d=kq.req('DELETE',P+'/communications/rfqs/'+r['rfq'])[0]
    s,x=kq.req('POST',P+'/communications/rfqs',dict(market_ticker=r['mve'],target_cost_centi_cents=r['tc'],rest_remainder=False)); print(tag,'del',d,'new',s,x.get('id'))
    if s in(200,201):
        r.setdefault('old_rfqs',[]).append(r['rfq']); r['rfq']=x['id']; r['ts_rfq']=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(timespec='seconds')
        open(LOG,'a').write(json.dumps(dict(ts_pt=r['ts_rfq'],source='nov30_tonight',event='re_rfq',tag=tag,deleted=r['old_rfqs'][-1],del_status=d,rfq=x['id'],tc=r['tc']))+'\n')
json.dump(R,open('rfqs.json','w'),default=str)
