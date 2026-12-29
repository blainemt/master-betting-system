#!/usr/bin/env python3
"""Fetch public Kalshi 1-min candlesticks for NBA SPREAD/TOTAL ladders of games with no stored ladder join
(Dec 11 SA vs BOS; Dec 12 ATL@POR; Dec 13 NO@SAC; Dec 14 slate; Dec 15 slate). Read-only public endpoint, paced >=0.6 s,
backs off on 429. Caches to kalshi_hist/candles/. Paper only."""
import json, time, urllib.request, urllib.error, collections
from pathlib import Path
from datetime import datetime
HERE = Path(__file__).resolve().parent
H = HERE / 'kalshi_hist'; CD = H / 'candles'
BASE = 'https://api.elections.kalshi.com/trade-api/v2'
stats = collections.Counter()
def get(url):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'master-betting-paper-research'}), timeout=30) as r:
                stats['ok'] += 1; return json.loads(r.read())
        except urllib.error.HTTPError as e:
            stats[f'http_{e.code}'] += 1
            if e.code == 404: return None
            time.sleep(15 * (i + 1) if e.code == 429 else 3)
        except Exception:
            stats['err'] += 1; time.sleep(3)
    return None
for mf in sorted((H / 'markets').glob('*.json')):
    ke = mf.stem
    if ke == 'KXNBASPREAD-26DEC12CHAWAS': continue
    series = ke.split('-')[0]
    d = json.loads(mf.read_text()); ms = d.get('markets') or d['event'].get('markets')
    for m in ms:
        tk = m['ticker']; p = CD / f'{tk}.json'
        if p.exists() and json.loads(p.read_text()): continue
        start = datetime.fromisoformat(m['open_time'].replace('Z', '+00:00')).timestamp()
        close = datetime.fromisoformat(m['close_time'].replace('Z', '+00:00')).timestamp()
        r = get(f'{BASE}/series/{series}/markets/{tk}/candlesticks?start_ts={int(start)}&end_ts={int(close) + 60}&period_interval=1')
        time.sleep(0.6)
        if r is None: stats['failed'] += 1; continue
        p.write_text(json.dumps(r.get('candlesticks', [])))
    print(ke, len(ms), dict(stats), flush=True)
print('done', dict(stats))
