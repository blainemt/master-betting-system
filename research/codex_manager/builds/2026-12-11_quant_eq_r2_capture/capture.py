"""Read-only paper capture of public Kalshi team-total and NHL spread ladders for quant_eq_r2 forward inputs.
No orders, no auth, no outcomes read. Appends snapshots; never overwrites. Started 2026-12-11 by Codex Manager (Grok work)."""
import json, time, sys, urllib.request, urllib.parse
from datetime import datetime, timezone
from pathlib import Path
BASE = 'https://api.elections.kalshi.com/trade-api/v2/markets'
SERIES = ['KXNCAAMBTEAMTOTAL', 'KXNHLTEAMTOTAL', 'KXNFLTEAMTOTAL', 'KXNBATEAMTOTAL', 'KXNHLSPREAD']
OUT = Path(__file__).resolve().parent / 'data'
KEEP = ('ticker', 'event_ticker', 'title', 'yes_sub_title', 'no_sub_title', 'status', 'close_time', 'expected_expiration_time',
        'occurrence_datetime', 'floor_strike', 'strike_type', 'yes_bid_dollars', 'yes_ask_dollars', 'no_bid_dollars', 'no_ask_dollars',
        'yes_bid', 'yes_ask', 'no_bid', 'no_ask', 'yes_bid_size_fp', 'yes_ask_size_fp', 'no_bid_size_fp', 'no_ask_size_fp',
        'last_price_dollars', 'volume_fp', 'open_interest_fp', 'liquidity_dollars', 'rules_primary')

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'master-betting-paper-capture/1.0'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())

def snap():
    now = datetime.now(timezone.utc)
    OUT.mkdir(exist_ok=True)
    path = OUT / (now.astimezone().strftime('%Y-%m-%d') + '.jsonl')
    n = 0
    with open(path, 'a') as f:
        for s in SERIES:
            cursor = ''
            for _ in range(50):
                q = {'series_ticker': s, 'status': 'open', 'limit': 1000}
                if cursor: q['cursor'] = cursor
                try:
                    d = get(BASE + '?' + urllib.parse.urlencode(q))
                except Exception as e:
                    print(now.isoformat(), s, 'ERR', e, flush=True); break
                for m in d.get('markets', []):
                    row = {k: m.get(k) for k in KEEP if k in m}
                    row['series'] = s; row['captured_at'] = now.isoformat()
                    f.write(json.dumps(row) + '\n'); n += 1
                cursor = d.get('cursor') or ''
                if not cursor: break
                time.sleep(0.5)
    print(now.isoformat(), 'rows', n, flush=True)

if __name__ == '__main__':
    loop = '--loop' in sys.argv
    while True:
        snap()
        if not loop: break
        time.sleep(1200)
