# Internal shard transfer 0 -> 1 (combos settle on exchange_index 1). Nothing leaves the account.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,uuid
body=dict(source='event_contract',destination='event_contract',amount=24500,source_exchange_shard=0,destination_exchange_shard=1,client_transfer_id='6b1f0c2e-29c1-4c2a-9d10-20261029c1c2')
print(req('POST','/trade-api/v2/portfolio/intra_exchange_instance_transfer',body))
import time; time.sleep(4)
print(req('GET','/trade-api/v2/portfolio/balance'))
