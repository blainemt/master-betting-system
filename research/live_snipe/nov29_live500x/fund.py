# Nov 29 live500x: internal shard transfer 0 -> 1 ($1.30). Nothing leaves the account.
import sys,json,uuid,time; sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'
def bal():
    s,b=kq.req('GET',P+'/portfolio/balance'); return {x['exchange_index']:float(x['balance']) for x in b.get('balance_breakdown',[])}, b.get('balance')
print('before',bal())
body=dict(source='event_contract',destination='event_contract',amount=13000,source_exchange_shard=0,destination_exchange_shard=1,client_transfer_id=str(uuid.uuid4()))
print('transfer',kq.req('POST',P+'/portfolio/intra_exchange_instance_transfer',body))
time.sleep(4); print('after',bal())
