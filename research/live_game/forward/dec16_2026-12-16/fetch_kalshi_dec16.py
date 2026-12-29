#!/usr/bin/env python3
"""Fetch public Kalshi market lists and 1-min candlesticks for the 13 Dec 16 2026 NBA games (SPREAD, TOTAL, ML).
Historical public GETs only, paced >=0.6 s, backoff on 429. Same candle endpoint as ladder_2026-12-15/fetch_candles_missing.py.
Cache (gitignored): kalshi_hist/markets/, kalshi_hist/candles/. Paper only."""
import json, time, urllib.request, urllib.error, collections
from pathlib import Path
from datetime import datetime
HERE = Path(__file__).resolve().parent
H = HERE / 'kalshi_hist'; MK = H / 'markets'; CD = H / 'candles'
BASE = 'https://api.elections.kalshi.com/trade-api/v2'
SUFS = ['WASBOS','LACCHA','PHXDET','GSWIND','CLEORL','DALBKN','SASTOR','UTACHI','MIAMEM','NYKNOP','SACOKC','MILHOU','LALMIN']
stats = collections.Counter()
def get(url):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'master-betting-paper-research'}), timeout=30) as r:
                stats['ok'] += 1; time.sleep(0.6); return json.loads(r.read())
        except urllib.error.HTTPError as e:
            stats[f'http_{e.code}'] += 1; time.sleep(0.6)
            if e.code == 404: return None
            time.sleep(15 * (i + 1) if e.code == 429 else 3)
        except Exception:
            stats['err'] += 1; time.sleep(3)
    return None
for suf in SUFS:
    for ser in ('KXNBASPREAD', 'KXNBATOTAL', 'KXNBAGAME'):
        ke = f'{ser}-26DEC16{suf}'; mf = MK / f'{ke}.json'
        if not mf.exists():
            d = get(f'{BASE}/events/{ke}')
            if d is None: print('MISSING', ke); continue
            mf.write_text(json.dumps(d))
        d = json.loads(mf.read_text()); ms = d.get('markets') or d['event'].get('markets')
        for m in ms:
            tk = m['ticker']; p = CD / f'{tk}.json'
            if p.exists() and json.loads(p.read_text()): continue
            start = datetime.fromisoformat(m['open_time'].replace('Z', '+00:00')).timestamp()
            close = datetime.fromisoformat(m['close_time'].replace('Z', '+00:00')).timestamp()
            start = max(start, close - 2 * 86400)   # ML markets open days early; API caps a request at 5000 candles (HTTP 400)
            close = datetime.fromisoformat(m['close_time'].replace('Z', '+00:00')).timestamp()
            r = get(f'{BASE}/series/{ser}/markets/{tk}/candlesticks?start_ts={int(start)}&end_ts={int(close) + 60}&period_interval=1')
            if r is None: stats['failed'] += 1; continue
            p.write_text(json.dumps(r.get('candlesticks', [])))
        print(ke, len(ms), dict(stats), flush=True)
print('done', dict(stats))
