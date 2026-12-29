#!/usr/bin/env python3
"""Move funds between Kalshi exchange shards within Blaine's own account (not a deposit/withdrawal).
Usage: shard_transfer.py AMOUNT_DOLLARS SRC_SHARD DST_SHARD"""
import json, sys, time, uuid
exec(open('/tmp/kq.py').read().split('import sys')[0])
amt, src, dst = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
body = {"client_transfer_id": str(uuid.uuid4()), "source": "event_contract", "destination": "event_contract",
        "amount": int(round(amt*10000)), "source_exchange_shard": src, "destination_exchange_shard": dst}
s, r = req('POST', '/trade-api/v2/portfolio/intra_exchange_instance_transfer', body)
print('POST', s, json.dumps(r)[:600])
time.sleep(4)
s, b = req('GET', '/trade-api/v2/portfolio/balance'); print('balance', json.dumps(b.get('balance_breakdown')))
open('transfers.jsonl','a').write(json.dumps(dict(ts=time.time(), body=body, status=s, resp=r))+'\n')
