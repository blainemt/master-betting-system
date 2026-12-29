"""Unauthenticated football GET receipts; no shared board writes or DB writes."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import urllib.request
from feeds.dabble_board import API, UA, parse_fixtures

ROOT = Path(__file__).resolve().parents[1]

class Cache:
    def __init__(self, root=None, capture=None):
        self.root = root or ROOT / 'data/raw/weekend_football'
        now=datetime.now(timezone.utc)
        self.capture=capture or now.strftime('%Y%m%dT%H')+f'{now.minute//10*10:02d}'
        self.receipts = []
    def get(self, url):
        path = self.root / self.capture / (hashlib.sha256(url.encode()).hexdigest() + '.json')
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
                    result = {'url': url, 'fetched_at': datetime.now(timezone.utc).isoformat(), 'data': json.load(r)}
            except Exception as ex:
                result = {'url': url, 'error': str(ex), 'data': {}}
            with path.open('x') as f: json.dump(result, f)
        result = json.loads(path.read_text())
        self.receipts.append(str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path))
        return result

def dabble(cache):
    data = cache.get(API + '/competitions/active')['data']
    comps = data.get('data', {}).get('activeCompetitions', [])
    rows = []
    for c in comps:
        code = str(c.get('code', '')).upper()
        name = str(c.get('name', '')).upper()
        lg = 'nfl' if code == 'NFL' else 'cfb' if code in ('CFB','NCAAF','NCAA FOOTBALL') or name in ('COLLEGE FOOTBALL','NCAA FOOTBALL','NCAAF') else None
        if lg:
            raw = cache.get(f"{API}/frontend-api/competitions/{c['id']}/sport-fixtures")
            rows.extend(dict(r, source='dabble', fetched_at=raw.get('fetched_at')) for r in parse_fixtures(lg, raw['data']))
    return rows

def kalshi(cache):
    # Series-targeted discovery avoids paging through unrelated sports/combos.
    from urllib.parse import urlencode
    catalog = cache.get('https://api.elections.kalshi.com/trade-api/v2/series?category=Sports')['data'].get('series', [])
    suffixes={'PASSYDS','RECYDS','RSHYDS','RUSHYDS','REC','PASSTD','PASSTDS','RUSHTD','RECTD','ANYTD','TD','SPREAD','TOTAL','GAME','TEAMTOTAL','TEAMTOTALS'}
    series={s['ticker'] for s in catalog if any(s.get('ticker','').startswith(prefix) and s['ticker'][len(prefix):] in suffixes for prefix in ('KXNFL','KXNCAAF','KXCFB'))}
    series.update(('KXNFLPASSYDS','KXNFLRECYDS','KXNFLRSHYDS','KXNFLREC','KXNFLSPREAD','KXNFLTOTAL','KXNFLGAME','KXNCAAFGAME','KXNCAAFSPREAD','KXNCAAFTOTAL'))
    out = []
    for ticker in sorted(series):
        cursor = ''
        for _ in range(10):
            params = dict(series_ticker=ticker,status='open',with_nested_markets='true',limit=200)
            if cursor: params['cursor'] = cursor
            raw = cache.get('https://api.elections.kalshi.com/trade-api/v2/events?' + urlencode(params))
            for event in raw['data'].get('events', []):
                for m in event.get('markets', []):
                    out.append(dict(m, series=ticker, event_title=event.get('title'), fetched_at=raw.get('fetched_at')))
            cursor = raw['data'].get('cursor')
            if not cursor: break
    return out
