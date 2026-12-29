#!/usr/bin/env python3
"""GET-only Nov 3 discovery; uses only the requested place_ab.py preamble."""
from pathlib import Path
import sys
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
ns = {}
exec((ROOT/'research/live_snipe/nov2/k3/place_ab.py').read_text().split('from datetime')[0], ns)
_req = ns['req']
from datetime import datetime, timezone
import json
from urllib.parse import urlencode

OUT = Path(__file__).resolve().parent/'capture_20261103'
OUT.mkdir(exist_ok=False)
receipts = []

def get(path):
    started = datetime.now(timezone.utc).isoformat()
    status, body = _req('GET', path)
    receipts.append(dict(method='GET', path=path, status=status, fetched_at=started))
    if status != 200:
        raise RuntimeError(f'GET {path}: HTTP {status}')
    return body

def save(name, value):
    (OUT/name).write_text(json.dumps(value, indent=2)+'\n')

def main():
    collection = get('/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R')
    save('collection.json', collection)
    contract = collection.get('multivariate_contract', collection)
    assoc = {r['ticker']:r for r in contract.get('associated_events', [])}
    prefixes = sorted({e.split('-')[0] for e in assoc if e.startswith(('KXNHL','KXNCAAF','KXCFB'))})
    print('Associated sports series:', prefixes, flush=True)
    requested = {'KXNHLSOG','KXNHLPTS','KXNHLAST','KXNHLSAVES','KXNHLSAVE',
                 'KXNHLTOTAL','KXNHLGAME','KXNHLTEAMTOTAL',
                 'KXNCAAFGAME','KXNCAAFSPREAD','KXNCAAFTOTAL','KXNCAAFTEAMTOTAL'}
    forbidden = {'KXNHLGOAL','KXNHLSPREAD','KXNHLFIRSTGOAL'}
    series = sorted(requested | (set(prefixes)-forbidden))
    all_markets, inventory = [], []
    for sr in series:
        cursor = None
        pages, total = 0, 0
        tonight = []
        while True:
            params = dict(series_ticker=sr, status='open', limit=1000)
            if cursor:
                params['cursor'] = cursor
            body = get('/trade-api/v2/markets?'+urlencode(params))
            pages += 1
            markets = body.get('markets', [])
            total += len(markets)
            for m in markets:
                if '26NOV03' in m['event_ticker']:
                    m['_capture_utc'] = receipts[-1]['fetched_at']
                    m['_combo_eligible_event'] = m['event_ticker'] in assoc
                    m['_combo_rules'] = assoc.get(m['event_ticker'], {})
                    tonight.append(m)
            nxt = body.get('cursor')
            if not nxt or not markets:
                break
            if nxt == cursor:
                raise RuntimeError('Pagination cursor repeated')
            cursor = nxt
        save('markets_'+sr+'.json', tonight)
        all_markets.extend(tonight)
        inventory.append(dict(series=sr,pages=pages,open_markets=total,tonight=len(tonight),
                              combo_eligible=sum(m['_combo_eligible_event'] for m in tonight)))
        print(inventory[-1], flush=True)
    save('markets.json', all_markets)
    save('inventory.json', inventory)
    save('receipts.json', receipts)
    print('Finished GET-only discovery:', len(all_markets), flush=True)

if __name__ == '__main__':
    main()
