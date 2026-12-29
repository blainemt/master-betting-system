#!/usr/bin/env python3
"""Read-only fetch + parse of Dabble's PUBLIC feed (api.dabble.com, no auth, no app, no login).

Writes one JSON snapshot of every open, two-sided, full-game player prop: both decimal prices per
(player, stat, line). The feed carries NO boost/shield/multiplier field; see shield_fit.py for the
decimal->app-multiplier inference. Usage: python3 dabble_feed.py [--out PATH] [--leagues nba,nhl,nfl,cfb]
Importable: fetch_board(leagues) -> list[dict]
"""
import argparse, json, re, sys, time, urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

PT = ZoneInfo('America/Los_Angeles')
UA = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'}
CODES = {'NBA': 'nba', 'NHL': 'nhl', 'NFL': 'nfl', 'CFB': 'cfb'}
PERIOD = ('first-', 'second-', 'third-', 'fourth-', '1st', '2nd', '3rd', 'period', 'quarter', 'half', 'inning')
BASE = 'https://api.dabble.com'


def _get(url):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))


def _is_period(text):
    text = (text or '').lower()
    return any(p in text for p in PERIOD)


def fetch_raw(leagues=('nba', 'nhl', 'nfl', 'cfb')):
    comps = _get(f'{BASE}/competitions/active')['data']['activeCompetitions']
    raw = defaultdict(list)
    for comp in comps:
        lg = CODES.get(comp.get('code'))
        if lg in leagues:  # several competitions can share a code; merge
            raw[lg].extend(_get(f"{BASE}/frontend-api/competitions/{comp['id']}/sport-fixtures").get('data', []))
    return raw


def parse(raw):
    rows = []
    for lg, events in raw.items():
        for e in events:
            st = e.get('advertisedStart')
            if not st:
                continue
            sdt = datetime.fromisoformat(st.replace('Z', '+00:00'))
            prices = {p['selectionId']: p for p in e.get('prices', [])}
            by_market = defaultdict(list)
            for s in e.get('selections', []):
                if prices.get(s['id']):
                    by_market[prices[s['id']]['marketId']].append((s, prices[s['id']]))
            for m in e.get('markets', []):
                rt = m.get('resultingType') or ''
                if str(m.get('status', 'open')).lower() != 'open' or m.get('isDisplayed') is False or m.get('isDfsAllowed') is False:
                    continue
                suffix = r'\s*\+\s*'.join(re.escape(x) for x in rt.split('_'))
                lines = {}
                for s, p in by_market.get(m['id'], []):
                    if s.get('isScratched') or s.get('isDisplayed') is False:
                        continue
                    if str(s.get('status', 'open')).lower() not in ('open', 'active', 'available'):
                        continue
                    if str(p.get('status', 'open')).lower() not in ('open', 'active', 'available'):
                        continue
                    if not isinstance(p.get('price'), (int, float)) or p['price'] <= 1:
                        continue
                    sm = re.match(r'(.+)\s+([\d.]+)\s+(over|under)$', s.get('name') or '', re.I)
                    if not sm:
                        continue
                    player = re.sub(r'\s+' + suffix + r'$', '', sm[1], flags=re.I).strip()
                    if '&' in player or re.search(r'\btotal\b', player, re.I):
                        continue
                    r = lines.setdefault((player, float(sm[2])), dict(
                        league=lg, game=e['name'], fixture_id=e['id'], start_utc=st,
                        start_pt=sdt.astimezone(PT).strftime('%-I:%M %p PT'), player=player, line=float(sm[2]),
                        raw_type=rt, period=_is_period(rt) or _is_period(m.get('name'))))
                    side = sm[3].lower()
                    r[side + '_price'] = p['price']
                    r[side + '_upd'] = p.get('updated')
                rows += [r for r in lines.values() if r.get('over_price') and r.get('under_price')]
    return rows


def fetch_board(leagues=('nba', 'nhl', 'nfl', 'cfb')):
    return parse(fetch_raw(leagues))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default='feed_snapshot.json')
    ap.add_argument('--leagues', default='nba,nhl,nfl,cfb')
    a = ap.parse_args()
    rows = fetch_board(tuple(a.leagues.split(',')))
    json.dump(dict(fetched_at=datetime.now(PT).isoformat(), source=BASE, rows=rows), open(a.out, 'w'))
    from collections import Counter
    print(len(rows), 'two-sided rows', dict(Counter(r['league'] for r in rows)), '->', a.out)
