# C4: internal shard transfer 0 -> 1 ($1.26) for Blaine's C4 combo [pt353u]. Nothing leaves the account.
exec(open('/tmp/kq.py').read().split('import sys')[0])
body=dict(source='event_contract',destination='event_contract',amount=12600,source_exchange_shard=0,destination_exchange_shard=1,client_transfer_id='7c2e1d3a-4b5f-4e6a-8c9d-20261029c4c4')
print(req('POST','/trade-api/v2/portfolio/intra_exchange_instance_transfer',body))
import time; time.sleep(4)
print(req('GET','/trade-api/v2/portfolio/balance'))
