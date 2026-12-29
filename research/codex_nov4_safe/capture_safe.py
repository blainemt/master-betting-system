"""GET-only evidence capture. No order, RFQ, combo creation or account mutations."""
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
import hashlib
import json
import sys
import urllib.request

sys.dont_write_bytecode = True
ROOT = Path('/workspace/master-betting')
BASE = ROOT/'research/codex_nov4_safe'
CAP = BASE/'capture'

def save(path, value):
    with path.open('x') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')

def main():
    CAP.mkdir(exist_ok=True)
    save(BASE/'protected_before.json', {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
         for folder in ('data/lists', 'data/real_bets') for p in (ROOT/folder).rglob('*') if p.is_file()})
    auth = {}
    exec(open(ROOT/'research/live_snipe/nov2/k3/place_live.py').read().split('from datetime')[0], auth)
    receipts = []
    def get(path):
        at = datetime.now(timezone.utc).isoformat()
        status, payload = auth['req']('GET', path)
        receipts.append(dict(method='GET', path=path, status=status, captured_at=at))
        assert status == 200, (path, status, payload)
        return payload, at
    collection, at = get('/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R')
    save(CAP/'collection.json', dict(captured_at=at, payload=collection))
    col = collection['multivariate_contract']
    assoc = {e['ticker']: e for e in col['associated_events']}
    supported = {'KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBAPTSPROT', 'KXNBAREBPROT', 'KXNBAASTPROT',
                 'KXNBAGAME', 'KXNBASPREAD', 'KXNBATOTAL', 'KXNBATEAMTOTAL', 'KXNHLPTS',
                 'KXNHLSOG', 'KXNHLSHOTS', 'KXNHLGAME', 'KXNHLSPREAD', 'KXNHLTOTAL', 'KXNHLTEAMTOTAL'}
    events = sorted(e for e in assoc if '26NOV04' in e and e.split('-')[0] in supported)
    print('eligible supported events', len(events), 'all NHL series', sorted({e.split('-')[0] for e in assoc if e.startswith('KXNHL') and '26NOV04' in e}), flush=True)
    def pull(event):
        rows = []; cursor = ''
        while True:
            q = dict(event_ticker=event, limit=1000)
            if cursor: q['cursor'] = cursor
            d, at = get('/trade-api/v2/markets?'+urlencode(q))
            for m in d['markets']:
                assert m['event_ticker'] == event
                rows.append(dict(m, _capture_utc=at, _combo_rules=assoc[event]))
            cursor = d.get('cursor')
            if not cursor: break
        return rows
    with ThreadPoolExecutor(max_workers=4) as pool:
        markets = [m for rows in pool.map(pull, events) for m in rows]
    save(CAP/'markets.json', markets)
    def public(item):
        name, url = item
        with urllib.request.urlopen(url, timeout=40) as f: payload = json.load(f)
        save(CAP/name, dict(captured_at=datetime.now(timezone.utc).isoformat(), url=url, payload=payload))
        return name
    public_jobs = []
    for sport, path in [('nba','basketball/nba'), ('nhl','hockey/nhl')]:
        public_jobs += [(f'espn_{sport}.json', f'https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates=20261104&limit=1000'),
                        (f'injuries_{sport}.json', f'https://site.api.espn.com/apis/site/v2/sports/{path}/injuries?limit=1000')]
    with ThreadPoolExecutor(max_workers=4) as pool:
        print('public', list(pool.map(public, public_jobs)), flush=True)
    save(CAP/'receipts.json', receipts)
    print('markets', len(markets), 'GET receipts', len(receipts), flush=True)

if __name__ == '__main__': main()
