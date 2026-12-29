#!/usr/bin/env python3
"""Strategy Lab Exp 7 data pull (PAPER ONLY, read-only).
For every past placed Kalshi combo with >=10 legs and a legs file, collect per-leg ask, game start (Kalshi public
/milestones), leg settlement_ts/result (public GET /markets/{t}) and, when the legs file has no ask, a reconstructed
ask at placement time from PUBLIC candlesticks (1-min yes_ask close / 1-yes_bid close for NO). No auth, no orders.
Output: research/strategy_lab/exp7_cache/exp7_legs.json (+ http cache)."""
import json, os, re, sys, time, glob, urllib.request, urllib.error, datetime as dt, collections
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'research/strategy_lab'))
from collect_legs import num, sport_of
CDIR = os.path.join(ROOT, 'research/strategy_lab/exp7_cache'); os.makedirs(CDIR, exist_ok=True)
HC = os.path.join(CDIR, 'http_cache.json')
API = 'https://api.elections.kalshi.com/trade-api/v2'
cache = json.load(open(HC)) if os.path.exists(HC) else {}

def get(url):
    if url in cache: return cache[url]
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=20) as r:
                cache[url] = json.load(r); return cache[url]
        except urllib.error.HTTPError as e:
            if e.code == 404: cache[url] = {'_404': True}; return cache[url]
            time.sleep(1.5 * (i + 1))
        except Exception:
            time.sleep(1.5 * (i + 1))
    return None

def ts(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def leg_list(path):
    d = json.load(open(path))
    L = d if isinstance(d, list) else d.get('legs')
    out = []
    for l in L:
        t = l.get('ticker') or l.get('kalshi_ticker') or l.get('market_ticker')
        if not t or 'MVE' in t: continue
        side = (l.get('side') or 'yes').lower()
        ask = num(l.get('live_ask'), l.get('price'), l.get('ask_now'), l.get('market_ask'), l.get('ask'), l.get('yes_ask'))
        p = num(l.get('p'), l.get('model_p'), l.get('paper_model_p'), l.get('hit_prob'), l.get('calibrated'), l.get('model'))
        out.append(dict(ticker=t, side=side, ask_file=ask, p=p, event=l.get('event_ticker') or t.rsplit('-', 1)[0],
                        live=bool(l.get('live') or l.get('in_game') or l.get('placed_in_game'))))
    return out

def main():
    rows = [json.loads(x) for x in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl'))]
    G = {(g['ticker'], g['side']): g for g in json.load(open(os.path.join(ROOT, 'research/strategy_lab/real_legs_graded.json')))}
    tix, seen = [], {}
    for r in rows:
        if r.get('event') or not r.get('legs_file') or not os.path.exists(os.path.join(ROOT, r['legs_file'])): continue
        L = leg_list(os.path.join(ROOT, r['legs_file']))
        if max(len(L), int(r.get('size') or 0)) < 10: continue
        dup = seen.get(r['legs_file'])
        seen.setdefault(r['legs_file'], r.get('id'))
        tix.append(dict(id=r.get('id'), dup_of=dup, legs_file=r['legs_file'], size=r.get('size'), n_legs=len(L),
                        placed_at=r.get('placed_at'), yes_price=r.get('yes_price'), multiplier=r.get('multiplier'),
                        quoted_mult=r.get('quoted_mult'), posted_mult=r.get('posted_mult'), prod_ask=r.get('prod_ask'),
                        fees=r.get('fees'), cost=r.get('cost'), stake=r.get('stake'), contracts=r.get('contracts'),
                        max_payout=r.get('max_payout'), rfq_id=r.get('rfq_id'), in_game=r.get('in_game'), legs=L))
    print('tickets', len(tix), 'unique legs files', len(seen))
    for t in tix:
        for l in t['legs']:
            g = G.get((l['ticker'], l['side'])) or {}
            l['ask_graded'] = g.get('ask'); l['hit_graded'] = g.get('hit'); l['p_graded'] = g.get('p')
    mk = sorted({l['ticker'] for t in tix for l in t['legs']})
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda m: get(f'{API}/markets/{m}'), mk))
    json.dump(cache, open(HC, 'w'))
    for t in tix:  # authoritative event ticker from the public market GET (props have player suffixes)
        for l in t['legs']:
            m = (cache.get(f'{API}/markets/{l["ticker"]}') or {}).get('market') or {}
            if m.get('event_ticker'): l['event'] = m['event_ticker']
    ev = sorted({l['event'] for t in tix for l in t['legs']})
    print('markets', len(mk), 'events', len(ev))
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda e: get(f'{API}/milestones?limit=5&related_event_ticker={e}'), ev))
    json.dump(cache, open(HC, 'w'))
    # candlestick reconstruction for legs with no ask in file or graded table
    need = []
    for t in tix:
        if not t['placed_at']: continue
        pa = int(ts(t['placed_at']).timestamp())
        for l in t['legs']:
            if l['ask_file'] is None and l['ask_graded'] is None:
                m = (cache.get(f'{API}/markets/{l["ticker"]}') or {}).get('market') or {}
                ser = l['ticker'].split('-')[0]
                need.append((l, f'{API}/series/{ser}/markets/{l["ticker"]}/candlesticks?start_ts={pa-3600*6}&end_ts={pa+60}&period_interval=1'))
    print('candlestick pulls', len(need))
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda x: get(x[1]), need))
    json.dump(cache, open(HC, 'w'))
    for l, u in need:
        cs = (cache.get(u) or {}).get('candlesticks') or []
        val = None
        for c in reversed(cs):  # last candle at/before placement with a quote
            ya = (c.get('yes_ask') or {}).get('close_dollars'); yb = (c.get('yes_bid') or {}).get('close_dollars')
            if l['side'] == 'yes' and ya is not None and 0 < float(ya) < 1: val = float(ya); break
            if l['side'] == 'no' and yb is not None and 0 < float(yb) < 1: val = round(1 - float(yb), 4); break
        l['ask_candle'] = val
    for t in tix:
        for l in t['legs']:
            m = (cache.get(f'{API}/markets/{l["ticker"]}') or {}).get('market') or {}
            l['result'] = m.get('result'); l['settlement_ts'] = m.get('settlement_ts'); l['close_time'] = m.get('close_time')
            l['status'] = m.get('status'); l['sport'] = sport_of(l['ticker'])
            ms = (cache.get(f'{API}/milestones?limit=5&related_event_ticker={l["event"]}') or {}).get('milestones') or []
            ms = [x for x in ms if x.get('start_date')]
            l['game_start'] = ms[0]['start_date'] if ms else None
            l['game_id'] = (ms[0].get('details') or {}).get('main_game_event_ticker') or ms[0].get('id') if ms else l['event'].split('-', 1)[-1]
            l['ask'] = l['ask_file'] if l['ask_file'] is not None else l['ask_graded'] if l['ask_graded'] is not None else l.get('ask_candle')
            l['ask_src'] = 'file' if l['ask_file'] is not None else 'graded' if l['ask_graded'] is not None else 'candle' if l.get('ask_candle') is not None else None
            l['hit'] = (int(l['result'] == l['side']) if l['result'] in ('yes', 'no') else l['hit_graded'])
    json.dump(tix, open(os.path.join(CDIR, 'exp7_legs.json'), 'w'), indent=0)
    c = collections.Counter(l['ask_src'] for t in tix for l in t['legs']); print('ask src', c)
    print('no start', sum(1 for t in tix for l in t['legs'] if not l['game_start']))

if __name__ == '__main__':
    main()
