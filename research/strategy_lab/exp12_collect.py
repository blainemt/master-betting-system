#!/usr/bin/env python3
"""Strategy Lab Exp 12 data pull (PAPER ONLY, public unauthenticated GETs only; no orders, no auth).
Universe: Exp 10/11 favourite-side two-sided props with de-vig p in [.70,.80). For each: snapshot = that day's
candidates.json.gz frozen_at_pt; game start = Kalshi /milestones start_date (NOT occurrence_datetime); public trades
GET /markets/trades?ticker&min_ts=snapshot&max_ts=start (paged). Cache: exp12_cache/http_cache.json (do not commit)."""
import json, gzip, os, sys, time, urllib.request, urllib.error, datetime as dt, threading
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SL = os.path.join(ROOT, 'research/strategy_lab'); sys.path.insert(0, SL)
from exp11_idea32_under import load, PT
API = 'https://api.elections.kalshi.com/trade-api/v2'
CD = os.path.join(SL, 'exp12_cache'); HC = os.path.join(CD, 'http_cache.json')
cache = json.load(open(HC)) if os.path.exists(HC) else {}
lock = threading.Lock()
def get(url):
    if url in cache: return cache[url]
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=25) as r:
                d = json.load(r)
            with lock: cache[url] = d
            return d
        except urllib.error.HTTPError as e:
            if e.code == 404:
                with lock: cache[url] = {'_404': True}
                return cache[url]
            time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    return None
def trades(t, a, b):
    out, cur = [], ''
    for _ in range(50):
        d = get(f'{API}/markets/trades?ticker={t}&min_ts={a}&max_ts={b}&limit=1000' + (f'&cursor={cur}' if cur else ''))
        if not d or d.get('_404'): return None
        out += [dict(ts=x['created_time'], yp=float(x['yes_price_dollars']), np=float(x['no_price_dollars']), tk=x['taker_side'], c=float(x['count_fp'])) for x in d.get('trades', [])]
        cur = d.get('cursor') or ''
        if not cur: break
    return out
def main():
    K, _ = load()
    U = K[(K.p_dv >= .70) & (K.p_dv < .80)].copy()
    snap = {}
    for d in sorted(U.date.unique()):
        c = json.load(gzip.open(os.path.join(PT, d, 'candidates.json.gz')))
        snap[d] = c['frozen_at_pt']
    U['snapshot_pt'] = U.date.map(snap)
    U['event'] = U.ticker.map(lambda t: '-'.join(t.split('-')[:2]))
    ev = sorted(U.event.unique()); print('legs', len(U), 'events', len(ev))
    with ThreadPoolExecutor(8) as ex: list(ex.map(lambda e: get(f'{API}/milestones?limit=5&related_event_ticker={e}'), ev))
    json.dump(cache, open(HC, 'w'))
    st = {}
    for e in ev:
        ms = [m for m in ((cache.get(f'{API}/milestones?limit=5&related_event_ticker={e}') or {}).get('milestones') or []) if m.get('start_date')]
        st[e] = ms[0]['start_date'] if ms else None
    U['game_start'] = U.event.map(st)
    rows = U.to_dict('records')
    def work(r):
        if not r['game_start']: r['trades'] = None; return r
        a = int(dt.datetime.fromisoformat(r['snapshot_pt']).timestamp()); b = int(dt.datetime.fromisoformat(r['game_start'].replace('Z', '+00:00')).timestamp())
        r['trades'] = trades(r['ticker'], a, b) if b > a else []
        return r
    done = 0
    with ThreadPoolExecutor(8) as ex:
        for r in ex.map(work, rows):
            done += 1
            if done % 500 == 0:
                print(done, flush=True)
                with lock: json.dump(cache, open(HC, 'w'))
    json.dump(cache, open(HC, 'w'))
    keep = ['date', 'ticker', 'sport', 'gk', 'mtype', 'market', 'side', 'p_dv', 'ask', 'yes_ask', 'no_ask', 'model', 'hit', 'snapshot_pt', 'event', 'game_start', 'trades']
    json.dump([{k: r[k] for k in keep} for r in rows], open(os.path.join(CD, 'exp12_legs.json'), 'w'))
    print('no start', sum(1 for r in rows if not r['game_start']), 'trade fetch fail', sum(1 for r in rows if r['game_start'] and r['trades'] is None))
if __name__ == '__main__':
    main()
