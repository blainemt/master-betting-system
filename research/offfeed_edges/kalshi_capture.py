"""Standalone, read-only Kalshi public market-data poller for offfeed_edges (does NOT touch the recorder or snapshots.db).
Captures top-of-book bid/ask/sizes for: football totals (W1) every run; NBA AST/BLK/REB ladders (S1) when the game is <= 8 h away.
Also back-fills settlement results for tickers in our paper table. Public endpoints only; no auth, no orders."""
import sys, json
from common_oe import *
API = 'https://api.elections.kalshi.com/trade-api/v2'
FOOT = ['KXNFLTOTAL', 'KXNCAAFTOTAL']; NBA = ['KXNBAAST', 'KXNBABLK', 'KXNBAREB', 'KXNBAPTS']
def f(x):
    try: return float(x)
    except Exception: return None
def markets(series, status='open'):
    cur = ''; out = []
    while True:
        js = get(f'{API}/markets?series_ticker={series}&status={status}&limit=1000' + (f'&cursor={cur}' if cur else ''))
        out += js.get('markets', []); cur = js.get('cursor')
        if not cur or not js.get('markets'): return out
def store(c, series, ms, t):
    c.executemany('insert or ignore into kalshi_ladder values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', [(t, series, m['event_ticker'], m['ticker'], m.get('yes_sub_title'),
        f(m.get('floor_strike')), f(m.get('yes_bid_dollars')), f(m.get('yes_ask_dollars')), f(m.get('no_bid_dollars')), f(m.get('no_ask_dollars')),
        f(m.get('yes_bid_size_fp')), f(m.get('yes_ask_size_fp')), f(m.get('last_price_dollars')), f(m.get('volume_fp')), m.get('close_time'), m.get('status'), m.get('result')) for m in ms])
def run(c, nba=True):
    t = iso(); n = 0
    for s in FOOT:
        try:
            for e in get(f'{API}/events?series_ticker={s}&status=open&limit=200').get('events', []):
                c.execute('insert or ignore into kalshi_events values(?,?,?,?,?)', (e['event_ticker'], s, e.get('title'), e.get('sub_title'), t))
        except Exception as e: log('kalshi', f'{s} events fail {e}')
        try: ms = markets(s); store(c, s, ms, t); n += len(ms)
        except Exception as e: log('kalshi', f'{s} fail {e}')
    if nba:
        for s in NBA:
            try: ms = markets(s); store(c, s, ms, t); n += len(ms)
            except Exception as e: log('kalshi', f'{s} fail {e}')
    c.commit(); return t, n
def settle(c):
    k = 0
    for (tk,) in c.execute("select distinct ticker from paper where result is null").fetchall():
        try: m = get(f'{API}/markets/{tk}')['market']
        except Exception as e: log('kalshi', f'settle fail {tk} {e}'); continue
        if m.get('result') in ('yes', 'no'):
            for pid, side, price, fe in c.execute('select id, side, price, fee from paper where ticker=? and result is null', (tk,)).fetchall():
                win = (m['result'] == side); c.execute('update paper set result=?, pnl=?, graded_utc=? where id=?', (m['result'], (1 - price - fe) if win else (-price - fe), iso(), pid)); k += 1
    c.commit(); return k
if __name__ == '__main__':
    c = db(); nba = '--no-nba' not in sys.argv
    t, n = run(c, nba); k = settle(c); log('kalshi', f'captured {n} markets at {t}; settled {k} paper rows'); print(n, k)
