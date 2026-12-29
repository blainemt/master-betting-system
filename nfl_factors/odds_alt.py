"""Odds API NFL alt ladders for PREREG_ALT_DIST §3/§5. Shares odds_hist's ledger + lock; hard cap and floor.
Key from env ODDS_API_KEY (never logged). Raw JSON -> data/raw/nfl_factors/odds_alt/."""
import fcntl
import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import urlopen
from urllib.error import HTTPError
from odds_hist.pull import database, data_dir, iso

RUN_SET = 'nfl_alt_dist'
CAP, FLOOR = 300, 10000
SPORT = 'americanfootball_nfl'


class Budget(Exception):
    pass


class Odds:
    def __init__(self):
        self.root = data_dir(); self.db = database(self.root); self.run = uuid.uuid4().hex
        self.lock = (self.root / 'odds_hist.lock').open('a'); fcntl.flock(self.lock, fcntl.LOCK_EX)
        self.db.execute('INSERT OR IGNORE INTO runs VALUES(?,?,?)', (self.run, SPORT, RUN_SET)); self.db.commit()
        self.remaining = None
        self.out = self.root / 'raw' / 'nfl_factors' / 'odds_alt'; self.out.mkdir(parents=True, exist_ok=True)

    def spent(self):
        return self.db.execute('SELECT COALESCE(SUM(l.cost),0) FROM ledger l JOIN runs r USING(run_id) WHERE r.run_set=?', (RUN_SET,)).fetchone()[0]

    def get(self, endpoint, params, bound):
        q = urlencode(sorted(params.items()))
        path = self.out / (hashlib.sha256((endpoint + '?' + q).encode()).hexdigest() + '.json')
        if path.exists(): return json.loads(path.read_text())
        if bound:
            if self.remaining is None: raise Budget('remaining unknown; make a free call first')
            if self.spent() + bound > CAP: raise Budget('run-set cap %s reached (spent %s)' % (CAP, self.spent()))
            if self.remaining - bound < FLOOR: raise Budget('floor: remaining %s - %s < %s' % (self.remaining, bound, FLOOR))
        url = 'https://api.the-odds-api.com' + endpoint + '?' + q + '&' + urlencode({'apiKey': os.environ['ODDS_API_KEY']})
        try: resp = urlopen(url, timeout=60)
        except HTTPError as e: resp = e
        with resp:
            h = resp.headers; status = resp.getcode(); body = resp.read()
        num = lambda k: int(float(h[k])) if h.get(k) is not None else None
        last, rem, used = num('x-requests-last'), num('x-requests-remaining'), num('x-requests-used')
        cost = last if last is not None else bound
        self.remaining = rem if rem is not None else self.remaining
        self.db.execute('INSERT INTO ledger VALUES(NULL,?,?,?,?,?,?,?,?)', (self.run, iso(datetime.now(timezone.utc)), endpoint + '?' + q, cost, rem, used, None, status)); self.db.commit()
        print(json.dumps(dict(endpoint=endpoint, cost=cost, remaining=rem, set_spent=self.spent(), status=status)), file=sys.stderr, flush=True)
        if status != 200: raise RuntimeError('HTTP %s (no retry)' % status)
        data = json.loads(body); path.write_text(json.dumps(data)); return data


def current(max_days=7, markets='spreads,totals,alternate_spreads,alternate_totals'):
    o = Odds()
    events = o.get('/v4/sports/%s/events' % SPORT, {'dateFormat': 'iso', 'stamp': datetime.now(timezone.utc).strftime('%Y%m%d%H')}, 0)
    now = datetime.now(timezone.utc); out = []
    for e in sorted(events, key=lambda e: e['commence_time']):
        t = datetime.fromisoformat(e['commence_time'].replace('Z', '+00:00'))
        if not 0 < (t - now).total_seconds() < max_days * 86400: continue
        try:
            out.append(o.get('/v4/sports/%s/events/%s/odds' % (SPORT, e['id']), {'regions': 'us', 'markets': markets, 'oddsFormat': 'american', 'dateFormat': 'iso', 'stamp': now.strftime('%Y%m%d%H')}, len(markets.split(','))))
        except Budget as b:
            print('stop:', b, file=sys.stderr); break
    return out, o




def historical(weeks=(12, 13), season=2025, max_events=20):
    """PREREG_ALT_DIST §5: alternate_spreads at kickoff-60m, 2025 weeks 12 then 13 in kickoff order."""
    import pandas as pd
    from datetime import timedelta
    from zoneinfo import ZoneInfo
    from .alt_dist import CSV
    g = pd.read_csv(CSV, low_memory=False)
    g = g[(g.season == season) & (g.game_type == 'REG') & g.week.isin(weeks)].copy()
    g['ko'] = [datetime.fromisoformat(f'{d}T{t}').replace(tzinfo=ZoneInfo('America/New_York')).astimezone(timezone.utc) for d, t in zip(g.gameday, g.gametime)]
    g = g.sort_values(['week', 'ko']); o = Odds(); out = []
    for wk in weeks:
        first = g[g.week == wk].ko.min() - timedelta(minutes=60)
        o.get('/v4/sports/%s/events' % SPORT, {}, 0)  # free: refresh remaining from headers
        ev = o.get('/v4/historical/sports/%s/events' % SPORT, {'date': first.strftime('%Y-%m-%dT%H:%M:%SZ')}, 1)['data']
        for _, r in g[g.week == wk].iterrows():
            if len(out) >= max_events: return out, o
            e = next((e for e in ev if _abbr(e['home_team']) == r.home_team and _abbr(e['away_team']) == r.away_team and abs((datetime.fromisoformat(e['commence_time'].replace('Z', '+00:00')) - r.ko).total_seconds()) < 6 * 3600), None)
            if e is None: print('no event for', r.game_id, file=sys.stderr); continue
            snap = (r.ko - timedelta(minutes=60)).strftime('%Y-%m-%dT%H:%M:%SZ')
            try:
                d = o.get('/v4/historical/sports/%s/events/%s/odds' % (SPORT, e['id']), {'date': snap, 'regions': 'us', 'markets': 'alternate_spreads', 'oddsFormat': 'american'}, 10)
            except Budget as b:
                print('stop:', b, file=sys.stderr); return out, o
            out.append(dict(game_id=r.game_id, snap=snap, data=d.get('data')))
    return out, o


def _abbr(name):
    A = {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF', 'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI', 'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE', 'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN', 'Detroit Lions': 'DET', 'Green Bay Packers': 'GB', 'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX', 'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC', 'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA', 'Minnesota Vikings': 'MIN', 'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG', 'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT', 'San Francisco 49ers': 'SF', 'Seattle Seahawks': 'SEA', 'Tampa Bay Buccaneers': 'TB', 'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'}
    return A.get(name)


if __name__ == '__main__':
    if sys.argv[1:] == ['historical']:
        out, o = historical(); json.dump(out, open(o.out / 'historical_2025_w12_13.json', 'w'))
        print(json.dumps(dict(events=len(out), remaining=o.remaining, set_spent=o.spent())))
    else:
        evs, o = current()
        print(json.dumps(dict(events=len(evs), remaining=o.remaining, set_spent=o.spent())))
