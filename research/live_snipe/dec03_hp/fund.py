# Nov 30 tonight: internal shard transfer 0 -> 1 within Blaine's own Kalshi account. Nothing leaves the account.
import sys,json,uuid,time; sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); import kq
P='/trade-api/v2'; AMT=float(sys.argv[1])
def bal():
    s,b=kq.req('GET',P+'/portfolio/balance'); return {x['exchange_index']:float(x['balance']) for x in b.get('balance_breakdown',[])}
b0=bal(); print('before',b0)
body=dict(source='event_contract',destination='event_contract',amount=int(round(AMT*10000)),source_exchange_shard=0,destination_exchange_shard=1,client_transfer_id=str(uuid.uuid4()))
r=kq.req('POST',P+'/portfolio/intra_exchange_instance_transfer',body); print('transfer',r)
time.sleep(4); b1=bal(); print('after',b1)
from datetime import datetime; from zoneinfo import ZoneInfo
open('transfers.jsonl','a').write(json.dumps(dict(ts_pt=datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(timespec='seconds'),body=body,resp=r,before=b0,after=b1),default=str)+'\n')
