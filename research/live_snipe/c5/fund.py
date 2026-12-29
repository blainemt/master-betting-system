# C5: internal shard transfer 0 -> 1 ($1.40) for Blaine's live C5 combo [pt371u]. Nothing leaves the account.
exec(open('/tmp/kq.py').read().split('import sys')[0])
body=dict(source='event_contract',destination='event_contract',amount=14000,source_exchange_shard=0,destination_exchange_shard=1,client_transfer_id='c5c5d3a1-4b5f-4e6a-8c9d-20261029c5c5')
print(req('POST','/trade-api/v2/portfolio/intra_exchange_instance_transfer',body))
import time; time.sleep(4)
print(req('GET','/trade-api/v2/portfolio/balance'))
