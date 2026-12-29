"""Free ESPN backfill of modern-era game results + open/close lines (NBA/NHL/MLB/CFB) for the historical_trends lane.
Public ESPN site + core APIs, no keys. One scoreboard call per date, one odds call per event. Output: data/espn_<sport>.csv.
Provider choice is fixed before looking at results: first provider in PRIORITY that has a close spread/total, else first with any close."""
import json, os, sys, time, datetime as dt, csv, urllib.request, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__))
PATH = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl', 'mlb': 'baseball/mlb', 'cfb': 'football/college-football'}
CORE = {'nba': 'basketball/leagues/nba', 'nhl': 'hockey/leagues/nhl', 'mlb': 'baseball/leagues/mlb', 'cfb': 'football/leagues/college-football'}
PRIORITY = ['ESPN BET', 'DraftKings', 'Caesars Sportsbook (New Jersey)', 'William Hill (New Jersey)', 'consensus', 'BetMGM', 'FanDuel']
def get(u, tries=4):
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r: return json.loads(r.read())
        except Exception as e:
            time.sleep(2 * (a + 1))
    return None
def am(x):
    try: return float(x['alternateDisplayValue']) if x and x.get('alternateDisplayValue') not in (None, 'EVEN', 'OFF', '') else (100.0 if x and x.get('alternateDisplayValue') == 'EVEN' else None)
    except Exception: return None
def pv(x):
    try:
        v = float(x['value'])
        if v == 0 and x.get('american') not in (None, '', '0', 'EVEN', 'PK', 'pk'):
            try: return float(str(x['american']).lstrip('ou'))
            except Exception: pass
        return v
    except Exception: return None
def odds(sport, eid):
    d = get(f'https://sports.core.api.espn.com/v2/sports/{CORE[sport]}/events/{eid}/competitions/{eid}/odds?limit=50')
    items = (d or {}).get('items', [])
    def score(it):
        n = it.get('provider', {}).get('name', '')
        return PRIORITY.index(n) if n in PRIORITY else 99
    best = None
    for it in sorted(items, key=score):
        h = it.get('homeTeamOdds', {}) or {}; a = it.get('awayTeamOdds', {}) or {}
        hc = h.get('close') or {}; ac = a.get('close') or {}; ho = h.get('open') or {}; ao = a.get('open') or {}
        tc = (it.get('close') or {}); to = (it.get('open') or {})
        row = dict(provider=it.get('provider', {}).get('name'),
            spread_close=pv(hc.get('pointSpread')), spread_open=pv(ho.get('pointSpread')),
            home_spread_odds_close=am(hc.get('spread')), away_spread_odds_close=am(ac.get('spread')),
            home_ml_close=am(hc.get('moneyLine')), away_ml_close=am(ac.get('moneyLine')),
            home_ml_open=am(ho.get('moneyLine')), away_ml_open=am(ao.get('moneyLine')),
            total_close=pv((tc.get('total') or {})) if isinstance(tc.get('total'), dict) else None,
            total_open=pv((to.get('total') or {})) if isinstance(to.get('total'), dict) else None,
            over_odds_close=am(tc.get('over')), under_odds_close=am(tc.get('under')))
        if row['total_close'] is None and it.get('overUnder') is not None: row['total_close'] = float(it['overUnder'])
        if row['spread_close'] is None and it.get('spread') is not None: row['spread_close'] = float(it['spread'])
        if row['home_ml_close'] is None and h.get('moneyLine') is not None: row['home_ml_close'] = float(h['moneyLine']); row['away_ml_close'] = float(a.get('moneyLine')) if a.get('moneyLine') is not None else None
        if row['spread_close'] is not None or row['home_ml_close'] is not None:
            best = row; break
    return best or {}
def main(sport, start, end):
    out = os.path.join(HERE, 'data', f'espn_{sport}.csv'); seen = set(); rows = []
    if os.path.exists(out):
        rows = list(csv.DictReader(open(out))); seen = {r['event_id'] for r in rows}
    d0 = dt.date.fromisoformat(start); d1 = dt.date.fromisoformat(end); evs = []
    dates = [d0 + dt.timedelta(days=i) for i in range((d1 - d0).days + 1)]
    extra = '&groups=80&limit=400' if sport == 'cfb' else '&limit=400'
    def sb(day):
        j = get(f'https://site.api.espn.com/apis/site/v2/sports/{PATH[sport]}/scoreboard?dates={day:%Y%m%d}{extra}')
        res = []
        for e in (j or {}).get('events', []):
            c = e['competitions'][0]
            if not c.get('status', {}).get('type', {}).get('completed'): continue
            t = {x['homeAway']: x for x in c['competitors']}
            res.append(dict(event_id=e['id'], sport=sport, date_utc=c.get('date'), season=e.get('season', {}).get('year'), season_type=e.get('season', {}).get('type'),
                neutral=int(bool(c.get('neutralSite'))), home=t['home']['team'].get('abbreviation'), away=t['away']['team'].get('abbreviation'),
                home_id=t['home']['team'].get('id'), away_id=t['away']['team'].get('id'),
                home_score=t['home'].get('score'), away_score=t['away'].get('score'), venue=(c.get('venue') or {}).get('fullName'),
                venue_city=((c.get('venue') or {}).get('address') or {}).get('city'), periods=c.get('status', {}).get('period')))
        return res
    with cf.ThreadPoolExecutor(6) as ex:
        for r in ex.map(sb, dates): evs += [e for e in r if e['event_id'] not in seen]
    print(sport, 'new events', len(evs), flush=True)
    def full(e): e.update(odds(sport, e['event_id'])); return e
    with cf.ThreadPoolExecutor(8) as ex:
        for i, e in enumerate(ex.map(full, evs)):
            rows.append(e)
            if i % 500 == 0: print(sport, i, flush=True)
    keys = sorted({k for r in rows for k in r})
    w = csv.DictWriter(open(out, 'w'), fieldnames=keys); w.writeheader(); w.writerows(rows)
    print(sport, 'total rows', len(rows), 'with close spread/ML', sum(1 for r in rows if r.get('spread_close') not in (None, '') or r.get('home_ml_close') not in (None, '')))
def refix(sport):
    """re-fetch odds for rows whose close total parsed as 0 (ESPN puts the number in 'american' for some MLB rows)"""
    out = os.path.join(HERE, 'data', f'espn_{sport}.csv'); rows = list(csv.DictReader(open(out)))
    bad = [r for r in rows if r.get('total_close') in ('0.0', '0', '') or r.get('total_open') in ('0.0', '0')]
    print(sport, 'refix', len(bad), flush=True)
    def fx(r):
        o = odds(sport, r['event_id'])
        for k, v in o.items(): r[k] = v
        return r
    with cf.ThreadPoolExecutor(8) as ex: list(ex.map(fx, bad))
    keys = sorted({k for r in rows for k in r}); w = csv.DictWriter(open(out, 'w'), fieldnames=keys); w.writeheader(); w.writerows(rows); print('refixed')
if __name__ == '__main__':
    if sys.argv[1] == 'refix': refix(sys.argv[2])
    else: main(*sys.argv[1:4])
