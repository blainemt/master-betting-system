#!/usr/bin/env python3
"""Read-only pre-tip NFL pool capture for the served-haircut look 2 (paper-only).

Fetches open Kalshi KXNFL* markets (public API, no auth, no orders), builds the pool with
scripts/nfl_pool.build_pool (sides yes,no; keeps model_pre_nfl_haircut and ask per leg) and
writes forward/<date>_<HHMM>_pool.json plus _mkts.json and _meta.json. Never overwrites.
Only legs whose game ESPN still shows as 'pre' (not kicked off) are kept; writes nothing
if no leg matches (e.g. the week's predictions file is not built yet). Usage: python3 capture_pool.py [--pred FILE] [--games FILE]
"""
import argparse, glob, json, os, sys, time, urllib.request, urllib.parse, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from nfl_pool import build_pool, SER, canon  # noqa: E402
API = 'https://api.elections.kalshi.com/trade-api/v2/markets'
SERIES = list(SER) + ['KXNFLGAME']

def fetch(series):
    out, cursor = [], None
    for _ in range(50):
        q = {'series_ticker': series, 'status': 'open', 'limit': 1000}
        if cursor: q['cursor'] = cursor
        req = urllib.request.Request(API + '?' + urllib.parse.urlencode(q), headers={'User-Agent': 'mb-paper-capture'})
        d = json.load(urllib.request.urlopen(req, timeout=30))
        out += d.get('markets') or []
        cursor = d.get('cursor')
        if not cursor or not d.get('markets'): break
        time.sleep(0.3)
    return out

def newest(pattern):
    fs = sorted(glob.glob(os.path.join(ROOT, 'data', 'predictions', pattern)), key=os.path.getmtime)
    return fs[-1] if fs else None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--pred'); ap.add_argument('--games')
    a = ap.parse_args()
    now = dt.datetime.now().astimezone()
    stem = os.path.join(HERE, now.strftime('%Y-%m-%d_%H%M'))
    if any(os.path.exists(stem + s) for s in ('_pool.json', '_mkts.json', '_meta.json')):
        sys.exit('refusing to overwrite ' + stem)
    pred = a.pred or newest('nfl_2*.json')
    games = a.games or newest('games_2*.json')
    mk = []
    for s in SERIES: mk += fetch(s)
    # Kalshi NFL markets stay 'active' after kickoff (close_time is days later), so pre-tip is
    # decided from ESPN's public scoreboard: keep only games whose state is still 'pre'.
    days = sorted({'20' + m['event_ticker'].split('-')[1][:7] for m in mk})
    pre = set()
    for d in days:
        ymd = dt.datetime.strptime(d, '%Y%b%d').strftime('%Y%m%d')
        sb = json.load(urllib.request.urlopen('https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=' + ymd, timeout=30))
        for e in sb.get('events', []):
            c = e['competitions'][0]; st = c['status']['type']['state']
            tm = {x['homeAway']: canon(x['team']['abbreviation']) for x in c['competitors']}
            if st == 'pre': pre.add(d[2:] + tm['away'] + tm['home'])
    live = [m for m in mk if m.get('status') == 'active' and m['event_ticker'].split('-')[1] in pre]
    P = json.load(open(pred)); G = json.load(open(games))['games'] if games else None
    rows = build_pool(live, P, G, ('yes', 'no'))
    if not rows:
        print(f'NO_LEGS: pred={os.path.relpath(pred, ROOT)} date={P.get("date")} active_pre_tip_markets={len(live)}; nothing written')
        return
    for r in rows: r['captured_at'] = now.isoformat(timespec='seconds')
    json.dump(mk, open(stem + '_mkts.json', 'w'))
    json.dump(rows, open(stem + '_pool.json', 'w'), indent=0)
    meta = dict(captured_at=now.isoformat(timespec='seconds'), pred=os.path.relpath(pred, ROOT),
                pred_date=P.get('date'), games=os.path.relpath(games, ROOT) if games else None,
                markets_fetched=len(mk), markets_active=len(live), legs=len(rows),
                events=sorted({r['ev'] for r in rows}), paper_only=True)
    json.dump(meta, open(stem + '_meta.json', 'w'), indent=1)
    print(json.dumps({k: meta[k] for k in ('captured_at', 'pred', 'pred_date', 'markets_fetched', 'markets_active', 'legs')}))
    print('events', meta['events'][:20])

if __name__ == '__main__':
    main()
