#!/usr/bin/env python3
"""Step 2: historical fetch (NOT a poller) of public Kalshi market lists and 1-minute candlesticks for the 4 gate series of every
sample game (sample_games.json). Public read-only endpoints, requests paced >= 0.6 s apart, backoff on 429.
Candle window: scheduled tip - 15 min to tip + 4 h. Cache is compact (end_period_ts, yes_bid close, yes_ask close) gzip JSON under
ncaab_forward/kalshi_hist/. Never writes master.db/snapshots.db. Same endpoints as forward/ladder_2026-12-15/fetch_candles_missing.py,
using the batch /markets/candlesticks form (verified Dec 16 on GW @ BC). Paper only."""
import json, time, gzip, urllib.request, urllib.error, collections
from datetime import datetime
from pathlib import Path
HERE = Path(__file__).resolve().parent
H = HERE / 'kalshi_hist'; (H / 'markets').mkdir(parents=True, exist_ok=True); (H / 'candles').mkdir(parents=True, exist_ok=True)
BASE = 'https://api.elections.kalshi.com/trade-api/v2'
SERIES = ('KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNCAAMBTEAMTOTAL')
stats = collections.Counter(); last = [0.0]
def get(url):
    for i in range(6):
        w = 0.6 - (time.time() - last[0])
        if w > 0: time.sleep(w)
        last[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'master-betting-paper-research'}), timeout=30) as r:
                stats['ok'] += 1; return json.loads(r.read())
        except urllib.error.HTTPError as e:
            stats[f'http_{e.code}'] += 1
            if e.code == 404: return None
            time.sleep(15 * (i + 1) if e.code == 429 else 3)
        except Exception:
            stats['err'] += 1; time.sleep(3)
    stats['gave_up'] += 1
    return None
def f(x):
    try: return float(x)
    except (TypeError, ValueError): return None
S = json.loads((HERE / 'sample_games.json').read_text())['games']
for gid, g in sorted(S.items(), key=lambda kv: kv[1]['start_utc_capture']):
    tip = datetime.fromisoformat(g['start_utc_capture']).timestamp()
    lo, hi = int(tip - 900), int(tip + 4 * 3600)
    for code in g['candidate_codes']:
        for s in SERIES:
            ek = f'{s}-{code}'; mf = H / 'markets' / f'{ek}.json'; cf = H / 'candles' / f'{ek}.json.gz'
            if mf.exists(): ms = json.loads(mf.read_text())
            else:
                d = get(f'{BASE}/events/{ek}?with_nested_markets=true')
                ms = [] if d is None else [{k: m.get(k) for k in ('ticker', 'floor_strike', 'strike_type', 'open_time', 'close_time', 'status', 'result', 'yes_sub_title', 'custom_strike')}
                                           for m in (d.get('markets') or (d.get('event') or {}).get('markets') or [])]
                mf.write_text(json.dumps(ms))
            if not ms or cf.exists(): continue
            out = {}
            tks = [m['ticker'] for m in ms]
            for i in range(0, len(tks), 20):
                ch = tks[i:i + 20]
                d = get(f"{BASE}/markets/candlesticks?market_tickers={','.join(ch)}&start_ts={lo}&end_ts={hi}&period_interval=1")
                if d is None: stats['candle_chunk_failed'] += 1; continue
                for x in d.get('markets', []):
                    out[x['market_ticker']] = [[c['end_period_ts'], f((c.get('yes_bid') or {}).get('close_dollars')), f((c.get('yes_ask') or {}).get('close_dollars'))]
                                               for c in x.get('candlesticks', [])]
                if d.get('cursor'): stats['cursor_seen'] += 1
            with gzip.open(cf, 'wt') as fo: json.dump(out, fo)
    print(gid, g['candidate_codes'], dict(stats), flush=True)
print('done', dict(stats), flush=True)
