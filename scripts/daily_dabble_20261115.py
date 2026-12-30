#!/usr/bin/env python3
"""Read-only Dabble grading, with auditable final ESPN evidence and side scorecards.

Usage: python3 research/dabble_tracking/grade_dabble.py --output-dir NEW_DIRECTORY
The default output is data/real_bets, but existing ledger/summary files are never
overwritten. Use --check to reproduce and compare them without writing either.
Add a JSON manifest under slips/ (see existing examples) for each new delivery.
No imports of services, order placement, live models or mutable database helpers.
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
import urllib.request
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / 'research/dabble_tracking'
sys.path.insert(0, str(ROOT))
from models.grade_evidence import explicit_dnp, matched_rows, statistic
from models.harness import norm_name
from research.dabble_tracking.common import norm_market, side_of

PT = ZoneInfo('America/Los_Angeles')
SPORTS = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl', 'nfl': 'football/nfl',
          'cfb': 'football/college-football', 'mlb': 'baseball/mlb'}
SPECS = {
    'nba': {'points': [('PTS',)], 'rebounds': [('REB',)], 'assists': [('AST',)],
            'threes': [('3PT',)], 'steals': [('STL',)], 'blocks': [('BLK',)],
            'points_rebounds_assists': [('PTS',), ('REB',), ('AST',)],
            'points_rebounds': [('PTS',), ('REB',)],
            'points_assists': [('PTS',), ('AST',)],
            'blocks_steals': [('BLK',), ('STL',)],
            'rebounds_assists': [('REB',), ('AST',)]},
    'nhl': {'points': [('G',), ('A',)], 'goals': [('G',)], 'assists': [('A',)],
            'shots_on_goal': [('S',)], 'saves': [('goalies', 'SV')],
            'blocks': [('BS',)]},
    'nfl': {'receptions': [('receiving', 'REC')], 'reception_yds': [('receiving', 'YDS')],
            'rush_yds': [('rushing', 'YDS')], 'pass_yds': [('passing', 'YDS')],
            'pass_tds': [('passing', 'TD')], 'rush_tds': [('rushing', 'TD')],
            'rec_tds': [('receiving', 'TD')],
            # 2026-11-15: defensive sacks (category-scoped so QB 'SACKS' taken never counts).
            'sacks': [('defensive', 'SACKS')]},
}
# College football uses the same ESPN category/label contract for these stats.
# Keep it explicit: unsupported stats and absent players still stay unresolved.
SPECS['cfb'] = {market: list(specs) for market, specs in SPECS['nfl'].items()}
TD_MARKETS = {'anytime_td', 'rush_tds', 'rec_tds', 'pass_tds'}


def dateof(value):
    try:
        return dt.datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(PT).date().isoformat()
    except (AttributeError, TypeError, ValueError):
        return None


def pregame(row):
    try:
        return dt.datetime.fromisoformat(row['shown_at'].replace('Z', '+00:00')) < dt.datetime.fromisoformat(row['start_utc'].replace('Z', '+00:00'))
    except (AttributeError, TypeError, ValueError):
        return False


def comp(box):
    return box.get('header', {}).get('competitions', [{}])[0]


def final(box):
    return comp(box).get('status', {}).get('type', {}).get('completed') is True


def digest(data):
    return hashlib.sha256(data).hexdigest()


def dumps(value):
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n'


def save_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as fh:
        fh.write(dumps(value))


def wilson(wins, n):
    if not n:
        return [None, None]
    z = 1.959963984540054
    p = wins / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0., center - half), min(1., center + half)]


def break_even(table, n, mode='hedge'):
    """Homogeneous independent per-leg p, including every Hedge partial tier."""
    tiers = table.get(mode, {}).get(str(n))
    if tiers is None:
        return None
    if mode == 'all_in':
        tiers = {'0': tiers}
    lo, hi = 0., 1.
    for _ in range(70):
        p = (lo + hi) / 2
        ev = sum(math.comb(n, int(k)) * p ** (n - int(k)) * (1-p) ** int(k) * v
                 for k, v in tiers.items())
        if ev < 1:
            lo = p
        else:
            hi = p
    return (lo + hi) / 2


def stat_value(box, league, player, market, period='full_game'):
    rows = matched_rows(box, league, player)
    if not rows:
        return None
    if period == '1q':
        # Require a complete final PBP and exact athlete ID. Full-game absence
        # never becomes a quarter zero. Reconcile full-game scoring first.
        ids = {str(row['athlete']['id']) for _, row in rows}
        if len(ids) != 1 or not box.get('plays'):
            return None
        pid = next(iter(ids))
        plays = box['plays']
        if max(p.get('period', {}).get('number', 0) for p in plays) < 4:
            return None
        points = sum(float(p.get('scoreValue') or 0) for p in plays
                     if p.get('scoringPlay') and p.get('participants')
                     and str(p['participants'][0].get('athlete', {}).get('id')) == pid)
        if points != statistic(box, league, player, [('PTS',)]):
            return None
        qplays = [p for p in plays if p.get('period', {}).get('number') == 1
                  and p.get('participants')
                  and str(p['participants'][0].get('athlete', {}).get('id')) == pid]
        if market == 'points':
            return sum(float(p.get('scoreValue') or 0) for p in qplays if p.get('scoringPlay'))
        if market == 'rebounds':
            return float(sum(p.get('type', {}).get('text') in ('Offensive Rebound', 'Defensive Rebound')
                             and 'team rebound' not in p.get('text', '').lower()
                             and 'deadball' not in p.get('text', '').lower() for p in qplays))
        return None
    if market in ('double_double', 'triple_double') and league == 'nba':
        # 2026-11-15: count of PTS/REB/AST/STL/BLK >= 10; any missing stat stays unresolved.
        vals = [statistic(box, league, player, [(k,)]) for k in ('PTS', 'REB', 'AST', 'STL', 'BLK')]
        if any(v is None for v in vals):
            return None
        tens = sum(v >= 10 for v in vals)
        return float(tens >= (2 if market == 'double_double' else 3))
    if market == 'anytime_td' and league == 'nfl':
        categories = ['rushing', 'receiving', 'kickReturns', 'puntReturns']
        # Missing category rows can mean zero only with participation elsewhere
        # and complete final team categories; passing TDs never count.
        categories_present = {c.get('name') for t in box.get('boxscore', {}).get('players', [])
                              for c in t.get('statistics', [])}
        if not set(categories) <= categories_present:
            return None
        result = 0.
        for category in categories:
            if any(c.get('name') == category and not r.get('didNotPlay') for c, r in rows):
                value = statistic(box, league, player, [(category, 'TD')])
                if value is None:
                    return None
                result += value
        return result
    value = statistic(box, league, player, SPECS.get(league, {}).get(market, [])) if market in SPECS.get(league, {}) else None
    if value is None and league == 'nfl' and market in ('rush_tds', 'rec_tds'):
        cat = 'rushing' if market == 'rush_tds' else 'receiving'
        cats = {c.get('name') for t in box.get('boxscore', {}).get('players', []) for c in t.get('statistics', [])}
        if cat in cats and all(c.get('name') != cat for c, _ in rows) and any(not r.get('didNotPlay') for _, r in rows):
            return 0.
    return value


def grade_pick(row, box):
    if not box or not final(box):
        return {'result': 'unresolved', 'actual': None, 'reason': 'missing_final_box'}
    if explicit_dnp(box, row['league'], row['player']):
        return {'result': 'void', 'actual': None, 'reason': 'explicit_DNP'}
    value = stat_value(box, row['league'], row['player'], row['market'], row.get('period', 'full_game'))
    if value is None:
        return {'result': 'unresolved', 'actual': None, 'reason': 'missing_player_or_stat_evidence'}
    if value == row['line']:
        return {'result': 'push', 'actual': value, 'reason': 'tie_drops_out'}
    hit = value > row['line'] if row['side'] == 'more' else value < row['line']
    return {'result': 'win' if hit else 'loss', 'actual': value, 'reason': 'final_box_stat'}


def slim_box(box, include_plays=False):
    c = comp(box)
    out = {'header': {'id': box.get('header', {}).get('id'), 'competitions': [{
        'id': c.get('id'), 'date': c.get('date'), 'status': {'type': {'completed': final(box)}},
        'competitors': [{k: x.get(k) for k in ('id', 'homeAway', 'score', 'team')} for x in c.get('competitors', [])]
    }]}, 'boxscore': {'players': []}}
    for t in box.get('boxscore', {}).get('players', []):
        tnew = {'team': {k: t.get('team', {}).get(k) for k in ('id', 'abbreviation', 'displayName')}, 'statistics': []}
        for cat in t.get('statistics', []):
            cn = {k: cat.get(k) for k in ('name', 'labels', 'keys') if cat.get(k) is not None}
            cn['athletes'] = []
            for r in cat.get('athletes', []):
                rn = {k: r.get(k) for k in ('stats', 'didNotPlay', 'starter', 'reason') if k in r}
                rn['athlete'] = {k: r.get('athlete', {}).get(k) for k in ('id', 'displayName')}
                cn['athletes'].append(rn)
            tnew['statistics'].append(cn)
        out['boxscore']['players'].append(tnew)
    if include_plays:
        out['plays'] = [{k: p[k] for k in ('period', 'participants', 'scoringPlay', 'scoreValue', 'type', 'text') if k in p}
                        for p in box.get('plays', [])]
    return out


class Evidence:
    def __init__(self, allow_network=False):
        self.allow_network = allow_network
        self.boxes = {}
        self.sources = {}
        self.cache = ROOT / 'data/iteration/dabble_2026-11-15/evidence'
        self.cache.mkdir(parents=True, exist_ok=True)
        self.manifest = self.cache / 'manifest.json'
        self.participation_path = self.cache / 'participation.json'
        self.participation = json.loads(self.participation_path.read_text()) if self.participation_path.exists() else {}
        if self.manifest.exists():
            self.sources = json.loads(self.manifest.read_text())

    def get(self, league, event, period='full_game'):
        if not event:
            return None
        basic_key = f'{league}_{event}'
        key = basic_key + ('_1q' if period == '1q' else '')
        if key in self.boxes:
            return self.boxes[key]
        cached = self.cache / f'{key}.json'
        candidates = [cached, ROOT/f'data/iteration/dabble_2026-11-14/evidence/{key}.json', ROOT/f'data/iteration/dabble_2026-11-13/evidence/{key}.json', ROOT/f'data/iteration/dabble_2026-11-11/evidence/{key}.json', ROOT/f'data/iteration/dabble_2026-11-05/evidence/{key}.json', ROOT/f'data/iteration/dabble_2026-11-04/evidence/{key}.json', HERE/'evidence'/f'{key}.json', ROOT/f'data/raw/grading/espn_{basic_key}.json',
                      ROOT/f'research/postmortems/final_2026-10-29_work/boxes/{basic_key}.json',
                      ROOT/f'research/codex_review_2026-11-02/evidence/box_{basic_key}.json',
                      ROOT/f'data/raw/nba_v2/summary/{event}.json',
                      ROOT/f'data/nba_1q/summary/{event}.json']
        # The dedicated 1Q cache retains complete PBP.
        if period == '1q':
            candidates.insert(1, ROOT/f'data/nba_1q/summary/{event}.json')
        box, origin, raw = None, None, None
        for path in candidates:
            if not path.exists():
                continue
            content = path.read_bytes()
            obj = json.loads(content)
            if final(obj) and (period != '1q' or obj.get('plays')):
                box, origin, raw = obj, str(path.relative_to(ROOT)), content
                break
        url = f'https://site.api.espn.com/apis/site/v2/sports/{SPORTS[league]}/summary?event={event}'
        if box is None and self.allow_network:
            try:
                with urllib.request.urlopen(url, timeout=20) as response:
                    raw = response.read()
                obj = json.loads(raw)
                if final(obj):
                    box, origin = obj, url
            except (OSError, ValueError) as ex:
                print(f'Unresolved {key}: {ex}', file=sys.stderr)
        if box is not None:
            if not cached.exists():
                box = slim_box(box, include_plays=period == '1q')
                save_new(cached, box)
                self.sources[key] = {'source': origin, 'source_sha256': digest(raw), 'url': url,
                                     'cache_sha256': digest(cached.read_bytes()), 'final': True}
                self.manifest.write_text(dumps(self.sources))
            self.boxes[key] = box
        return box

    def core_get(self, url):
        url = url.replace('http:', 'https:')
        key = 'core_' + digest(url.encode())[:24]
        path = self.cache / (key + '.json')
        if path.exists():
            return json.loads(path.read_text())
        if not self.allow_network:
            return None
        with urllib.request.urlopen(url, timeout=20) as response:
            body = response.read()
        obj = json.loads(body)
        save_new(path, obj)
        self.sources[key] = {'url': url, 'source_sha256': digest(body), 'cache_sha256': digest(path.read_bytes())}
        self.manifest.write_text(dumps(self.sources))
        return obj

    def supplemental(self, row, box):
        """Resolve box-absent zero-stat players via an exact ESPN game roster.

        A positive game-specific gamesPlayed is required for a zero. Merely
        being on a season roster or having active=False proves nothing.
        """
        key = f"{row['league']}:{row.get('event_id')}:{norm_name(row['player'])}"
        if key in self.participation:
            return self.participation[key]
        if not row.get('slip_pick') or not self.allow_network or not box or not final(box):
            return None
        league = row['league']
        if league not in ('nfl', 'nba'):
            return None
        sport = SPORTS[league].split('/')[0]
        event = row['event_id']
        base = f'https://sports.core.api.espn.com/v2/sports/{sport}/leagues/{league}'
        found = []
        for team in comp(box).get('competitors', []):
            tid = team.get('id') or team.get('team', {}).get('id')
            url = f'{base}/events/{event}/competitions/{event}/competitors/{tid}/roster?limit=100'
            try:
                roster = self.core_get(url)
                for entry in (roster or {}).get('entries', []):
                    display = norm_name(entry.get('displayName', ''))
                    if not display or norm_name(row['player']).split()[-1] not in display.split():
                        continue
                    athlete = self.core_get(entry['athlete']['$ref'])
                    names = {norm_name(athlete.get(k, '')) for k in ('displayName', 'fullName')}
                    names.add(norm_name(athlete.get('firstName', '')+' '+athlete.get('lastName', '')))
                    if norm_name(row['player']) not in names:
                        continue
                    rawstats = self.core_get(entry['statistics']['$ref']) if entry.get('statistics') else None
                    cats = {c['name']: {s['name']: s.get('value') for s in c.get('stats', [])}
                            for c in (rawstats or {}).get('splits', {}).get('categories', [])}
                    values = {}
                    for market, cat, name in [('rush_tds','rushing','rushingTouchdowns'),
                            ('rec_tds','receiving','receivingTouchdowns'), ('receptions','receiving','receptions'),
                            ('rush_yds','rushing','rushingYards'), ('reception_yds','receiving','receivingYards')]:
                        if name in cats.get(cat, {}):
                            values[market] = cats[cat][name]
                    parts = [('rushing','rushingTouchdowns'), ('receiving','receivingTouchdowns'),
                             ('returning','kickReturnTouchdowns'), ('returning','puntReturnTouchdowns')]
                    if all(name in cats.get(cat, {}) for cat, name in parts):
                        values['anytime_td'] = sum(cats[cat][name] for cat, name in parts)
                    found.append({'athlete_id': str(athlete['id']), 'player': athlete['displayName'],
                                  'team': team.get('team', {}).get('abbreviation'),
                                  'didNotPlay': entry.get('didNotPlay'),
                                  'gamesPlayed': cats.get('general', {}).get('gamesPlayed'),
                                  'actuals': values, 'roster_url': url,
                                  'statistics_url': (entry.get('statistics') or {}).get('$ref')})
            except (OSError, KeyError, ValueError) as ex:
                print(f'Participation unresolved {key}: {ex}', file=sys.stderr)
        if len(found) == 1:
            self.participation[key] = found[0]
            self.participation_path.write_text(dumps(self.participation))
            return found[0]
        return None


def load_picklog(snapshot_dir=HERE):
    """Freeze the read-only query once, allowing completely offline replays."""
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    snapshot = snapshot_dir / 'pick_log_snapshot.json.gz'
    if snapshot.exists():
        return json.loads(gzip.decompress(snapshot.read_bytes()))
    cols = ('id,shown_at,page,league,event_id,player,market,selection,line,venue,'
            'dabble_line,venue_price,model_prob,result,actual,start_utc,flags')
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as con:
        con.row_factory = sqlite3.Row
        rows = [dict(r) for r in con.execute(f'SELECT {cols} FROM pick_log WHERE '
                "venue IN ('Dabble','Kalshi') AND player IS NOT NULL ORDER BY shown_at,id")]
        events = {r['event_id']: dict(r) for r in con.execute('SELECT * FROM events')}
    for r in rows:
        e = events.get(r['event_id'], {})
        r['start_utc'] = r['start_utc'] or e.get('start_utc')
        r['game_date'] = dateof(r['start_utc'])
        r['game'] = f"{e.get('away_abbr') or e.get('away')}@{e.get('home_abbr') or e.get('home')}"
    snapshot.write_bytes(gzip.compress(dumps(rows).encode(), mtime=0))
    return rows


def normalized_log(rows):
    out = []
    for r in rows:
        try:
            item = dict(r, market=norm_market(r['market']), side=side_of(r['selection']), line=float(r['line']))
        except (TypeError, ValueError):
            continue
        out.append(item)
    return out


class LogIndex:
    def __init__(self, rows, snapshot_dir=HERE):
        self.rows = rows
        self.picks = collections.defaultdict(list)
        self.players = collections.defaultdict(list)
        self.games = collections.defaultdict(set)
        event_file = snapshot_dir / 'event_snapshot.json'
        if not event_file.exists():
            with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as con:
                con.row_factory = sqlite3.Row
                save_new(event_file, [dict(r) for r in con.execute('SELECT event_id,league,start_utc,home,away,home_abbr,away_abbr FROM events')])
        self.events = json.loads(event_file.read_text())
        for r in rows:
            k = (r['game_date'], norm_name(r['player']))
            self.picks[k + (r['market'], r['line'], r['side'])].append(r)
            self.players[k].append(r)
            self.games[(r['game_date'], r['game'])].add((r['league'], r['event_id']))

    def __iter__(self):
        return iter(self.rows)


def enrich(row, date, logs, evidence):
    row = dict(row)
    row['market'] = norm_market(row['market'])
    row['side'] = side_of(row['side'])
    row['period'] = row.get('period', 'full_game')
    row['source_team'] = row.get('team')
    k = (date, norm_name(row['player']))
    matches = [x for x in logs.picks[k + (row['market'], row['line'], row['side'])]
               if not row.get('league') or x['league'] == row['league']]
    bindings = matches or logs.players[k]
    if not row.get('event_id') and len({m['event_id'] for m in bindings}) == 1:
        row['event_id'] = bindings[0]['event_id']
    if not row.get('league') and len({m['league'] for m in bindings}) == 1:
        row['league'] = bindings[0]['league']
    if not row.get('event_id'):
        # A source game without a stored contract can still bind unambiguously.
        game = re.sub(r'\s+', '', row.get('game', '')).upper()
        evs = {(lg, ev) for lg, ev in logs.games[(date, game)] if not row.get('league') or row['league'] == lg}
        if len(evs) == 1:
            row['league'], row['event_id'] = next(iter(evs))
    if not row.get('event_id'):
        game = re.sub(r'\s+', '', row.get('game', '')).lower()
        candidates = []
        for e in logs.events:
            day = dateof(e['start_utc'])
            if not day or day < date or (day != date and not row.get('allow_multiday')):
                continue
            if row.get('league') and e['league'] != row['league']:
                continue
            if abs((dt.date.fromisoformat(day) - dt.date.fromisoformat(date)).days) > 1:
                continue
            aliases = [f"{e['away']}@{e['home']}", f"{e['away_abbr']}@{e['home_abbr']}"]
            if game in [re.sub(r'\s+', '', x).lower() for x in aliases]:
                candidates.append(e)
        if len(candidates) == 1:
            row['league'], row['event_id'] = candidates[0]['league'], candidates[0]['event_id']
    if not row.get('league'):
        row['league'] = 'unknown'
    row['pick_log_id'] = next((m['id'] for m in matches if m['event_id'] == row.get('event_id')), None)
    box = evidence.get(row['league'], row.get('event_id'), row['period']) if row['league'] in SPORTS else None
    if box:
        teams = []
        for team in box.get('boxscore', {}).get('players', []):
            if any(norm_name(r.get('athlete', {}).get('displayName')) == norm_name(row['player'])
                   for c in team.get('statistics', []) for r in c.get('athletes', [])):
                teams.append(team.get('team', {}).get('abbreviation'))
        if len(set(teams)) == 1:
            row['team'] = teams[0]
        row['event_date'] = dateof(comp(box).get('date'))
        key = f"{row['league']}_{row['event_id']}" + ('_1q' if row['period'] == '1q' else '')
        row['box_source'] = str((evidence.cache / f'{key}.json').relative_to(ROOT))
        row['box_url'] = evidence.sources.get(key, {}).get('url')
        if row['event_date'] != date and not row.get('allow_multiday'):
            row.update(result='unresolved', actual=None, reason='event_date_mismatch')
            return row
    row.update(grade_pick(row, box))
    if row['result'] == 'unresolved':
        extra = evidence.supplemental(row, box)
        if extra:
            row['team'] = extra['team'] or row.get('team')
            row['participation_url'] = extra['roster_url']
            if extra['didNotPlay'] is True:
                row.update(result='void', actual=None, reason='explicit_game_roster_DNP')
            elif extra['gamesPlayed'] == 1 and row['market'] in extra['actuals']:
                value = extra['actuals'][row['market']]
                hit = value > row['line'] if row['side'] == 'more' else value < row['line']
                row.update(result='push' if value == row['line'] else 'win' if hit else 'loss',
                           actual=value, reason='exact_game_roster_gamesPlayed_and_stat')
    return row


def contract_key(r):
    return (r['league'], r.get('event_id'), norm_name(r['player']), r['market'], r['line'], r['side'], r.get('period', 'full_game'))


def stats(rows, benchmark):
    settled = [r for r in rows if r['result'] in ('win', 'loss')]
    n = len(settled)
    wins = sum(r['result'] == 'win' for r in settled)
    ci = wilson(wins, n)
    return {'n': n, 'wins': wins, 'losses': n-wins, 'hit_rate': wins/n if n else None,
            'wilson_95': ci, 'void': sum(r['result'] == 'void' for r in rows),
            'push': sum(r['result'] == 'push' for r in rows),
            'unresolved': sum(r['result'] == 'unresolved' for r in rows),
            'standard_16_hedge_break_even': benchmark,
            'above_break_even_at_95': bool(n and ci[0] > benchmark),
            'below_break_even_at_95': bool(n and ci[1] < benchmark)}


def scorecard(rows, benchmark):
    groups = collections.defaultdict(list)
    for r in rows:
        for key in [('ALL', 'ALL', r['side']), (r['league'], 'ALL', r['side']),
                    (r['league'], r['market'], r['side'])]:
            groups[key].append(r)
    # Include absent More/Less cells explicitly (N=0) for useful comparison.
    for lg, market, _ in list(groups):
        for side in ('more', 'less'):
            groups.setdefault((lg, market, side), [])
    return [dict(league=k[0], market=k[1], side=k[2], **stats(v, benchmark)) for k, v in sorted(groups.items())]


def summarize(slip, rows, payouts):
    counts = collections.Counter(r['result'] for r in rows)
    n = len(rows) - counts['void'] - counts['push']
    status = 'L' if counts['loss'] else 'unresolved' if counts['unresolved'] else 'refund' if n < 2 else 'W'
    tiers = payouts.get(slip.get('mode', 'hedge'), {}).get(str(n))
    base = None
    if not counts['unresolved'] and tiers is not None:
        base = (tiers.get(str(counts['loss']), 0) if isinstance(tiers, dict)
                else tiers if status == 'W' else 0)
    if n < 2 and not counts['unresolved']:
        base = 1.
    # These are STANDARD TABLE scenarios, never actual ticket payouts. A saved
    # tap or screenshot is not enough to reconstruct all correlated adjustments.
    return {'slip_id': slip['slip_id'], 'date': slip['date'], 'title': slip['title'],
            'source': slip['source'], 'mode': slip.get('mode', 'hedge'), 'original_legs': len(rows),
            'hits': counts['win'], 'active_legs': n, 'counts': dict(counts), 'status': status,
            'full_win': status == 'W' and 2 <= n <= 16 and slip.get('cohort', 'delivered') in ('delivered', 'offered_variant', 'archived_revision', 'pre_window'),
            'reconstruction': slip.get('reconstruction', 'exact_delivered_top_legs'),
            'cohort': slip.get('cohort', 'delivered'), 'placed_status': slip.get('placed_status', 'placed_per_user'),
            'standard_table_return_x': base,
            'standard_table_partial_payout': bool(base and base > 0 and status == 'L'),
            'actual_return_x': None, 'actual_profit': None,
            'payout_note': 'standard unadjusted scenario only; actual boosts/shields/correlation/stake not fully saved',
            'stake_if_saved': slip.get('stake'), 'note': slip.get('note', ''),
            'losing_picks': [f"{r['player']} {r['side']} {r['line']} {r['market']} (actual {r['actual']})" for r in rows if r['result'] == 'loss'],
            'unresolved_picks': [r['player'] for r in rows if r['result'] == 'unresolved']}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--since', default='2026-10-25')
    ap.add_argument('--through', default='2026-11-02')
    ap.add_argument('--output-dir', type=Path, default=ROOT/'data/real_bets')
    ap.add_argument('--snapshot-dir', type=Path, default=HERE,
                    help='new directory to freeze a new read-only DB snapshot for future grading runs')
    ap.add_argument('--allow-network', action='store_true', help='GET missing final ESPN summaries')
    ap.add_argument('--check', action='store_true', help='compare existing outputs without modifying them')
    args = ap.parse_args()
    targets = [args.output_dir/'dabble_ledger.csv', args.output_dir/'dabble_slips_summary.json']
    if not args.check and any(p.exists() for p in targets):
        ap.error('Output already exists: choose a NEW --output-dir, or use --check (never overwrites existing real_bets files).')
    payouts = json.loads((ROOT/'data/dabble_payouts.json').read_text())
    benchmark = break_even(payouts, 16)
    logs = LogIndex(normalized_log(load_picklog(args.snapshot_dir)), args.snapshot_dir)
    evidence = Evidence(args.allow_network)
    slips = []
    for path in sorted((HERE/'slips').glob('*.json')):
        slip=json.loads(path.read_text())
        # Capture-blocker notes record days when no slip could be built.
        if isinstance(slip, dict) and slip.get('exclude_from_grading') is True and 'legs' not in slip:
            print('Skipping excluded record without legs:', path.name)
            continue
        # Missing metadata is annotated in memory; immutable deliveries stay intact.
        slip.setdefault('source',str(path.relative_to(ROOT)))
        slip.setdefault('date', slip.get('slate_date') or path.stem[:10])
        if 'date' not in slip or 'slip_id' not in slip or any('market' not in l for l in slip['legs']):
            # Relook/candidate schema (pl/lg/stat keys): normalize in memory only.
            slip.setdefault('slip_id', path.stem); slip.setdefault('title', 'Relook 16 (candidate, pending badges) '+path.stem); slip.setdefault('size', len(slip['legs']))
            slip.setdefault('cohort', 'delivered' if (slip['slip_id'].endswith('_model_0850') or '_delivered' in slip['slip_id']) else (slip.get('status') or 'candidate'))  # was hardcoded to Nov 11 '_model_0850' only
            slip.setdefault('placed_status', slip.get('status') or 'unknown')
            slip['legs'] = [dict(player=l.get('player', l.get('pl')), team=l.get('team', l.get('tm')), league=l.get('league', l.get('lg')),
                                 market=l.get('market') or 'PROP:player_' + l['stat'], line=l['line'], side=str(l['side']).lower(),
                                 game=l.get('game', ''), model_p=l.get('model_p', l.get('p')), probability_label='unvalidated_diagnostic')
                            for l in slip['legs']]
        slip.setdefault('title', str(slip['slip_id']))
        # Prepared slips are paper evaluations unless a delivery cohort is recorded.
        if slip.get('status') == 'ready_to_enter' and 'cohort' not in slip:
            slip['cohort'] = 'ready_to_enter'
            slip.setdefault('placed_status', 'NOT placed' if slip.get('placed') is False else 'unknown')
            if 'payout_mode' in slip:
                slip.setdefault('mode', slip['payout_mode'])
        slip.setdefault('mode','unknown')
        slips.append(slip)
    summaries, ledger, delivered = [], [], []
    for slip in slips:
        rows = [enrich(dict(r, allow_multiday=True, slip_pick=True), slip['date'], logs, evidence) for r in slip['legs']]
        summary = summarize(slip, rows, payouts)
        summaries.append(summary)
        in_window = args.since <= slip['date'] <= args.through
        for i, row in enumerate(rows, 1):
            row.update(slip_id=slip['slip_id'], date=slip['date'], leg_number=i,
                       source=slip['source'], cohort=slip.get('cohort', 'delivered'),
                       reconstruction=summary['reconstruction'], in_window=in_window)
            ledger.append(row)
        if in_window and slip.get('cohort', 'delivered') == 'delivered':
            delivered.extend(rows)
        print(slip['slip_id'], f"{summary['hits']}/{summary['active_legs']}", summary['status'], summary['counts'])
    unique = list({contract_key(r): r for r in delivered if r.get('period', 'full_game') == 'full_game'}.values())
    # Exact normal Dabble strikes, no alt-floor substitutions. Shield/boost taps
    # at the SAME strike stay normal-line for accuracy, not for actual payout EV.
    comparisons = {}
    refs = set()
    for r in logs:
        if (r['venue'] == 'Dabble' and args.since <= (r['game_date'] or '') <= args.through
                and pregame(r)
                and r.get('dabble_line') == r['line']):
            refs.add(contract_key(r)[:5])
    for venue in ('Dabble', 'Kalshi'):
        chosen = {}
        for r in logs:
            if (r['venue'] != venue or not args.since <= (r['game_date'] or '') <= args.through
                    or not pregame(r)
                    or contract_key(r)[:5] not in refs):
                continue
            if venue == 'Dabble' and r.get('dabble_line') != r['line']:
                continue
            chosen.setdefault(contract_key(r), r)
        graded = [enrich(dict(r, side=r['side']), r['game_date'], logs, evidence) for r in chosen.values()]
        comparisons[venue] = {'definition': 'first pregame capture per exact event/player/stat/strike/side; exact Dabble normal-strike match; displayed forecasts, not placed tickets',
                              'scorecard': scorecard(graded, benchmark),
                              'coverage': stats(graded, benchmark),
                              'row_count': len(graded),
                              'game_count': len({(r['league'], r.get('event_id')) for r in graded}),
                              'audit_rows': [{k: r.get(k) for k in ('id', 'league', 'event_id', 'player', 'market', 'line', 'side',
                                                                   'shown_at', 'game_date', 'result', 'actual', 'reason', 'box_source')}
                                             for r in graded]}
        print(venue, 'normal comparison', stats(graded, benchmark))
    if not args.check:
        args.output_dir.mkdir(parents=True, exist_ok=True)  # fix 2026-11-20: audit written before dir existed
    audit_path = args.output_dir / f'normal_line_audit_{args.since}_{args.through}.json.gz'
    audit_body = dumps({v: c.pop('audit_rows') for v, c in comparisons.items()}).encode()
    if audit_path.exists():
        if gzip.decompress(audit_path.read_bytes()) != audit_body:
            raise SystemExit('Comparison evidence differs: use a new --snapshot-dir for a new audit.')
    else:
        audit_path.write_bytes(gzip.compress(audit_body, mtime=0))
    for c in comparisons.values():
        c['audit_rows_file'] = str(audit_path.relative_to(ROOT)) if audit_path.is_relative_to(ROOT) else str(audit_path)
        c['audit_rows_sha256'] = digest(audit_path.read_bytes())
    data = {'schema_version': 1, 'window': {'since': args.since, 'through': args.through, 'timezone': str(PT)},
            'method': 'final ESPN boxes; explicit DNP and pushes drop out; unresolved never becomes zero',
            'placement_basis': 'Blaine says every delivered slip was placed; file-only revisions and candidate pools separately labeled',
            'slips': summaries, 'full_winners': [s['slip_id'] for s in summaries if s['full_win'] and args.since <= s['date'] <= args.through and s['cohort'] == 'delivered'],
            'overall_pick_exposures': stats(delivered, benchmark), 'unique_normal_line_picks': stats(unique, benchmark),
            'more_less_scorecard': scorecard(unique, benchmark),
            'non_td_scorecard': scorecard([r for r in unique if r['market'] not in TD_MARKETS], benchmark),
            'comparisons': comparisons,
            'break_even': {mode: {str(n): break_even(payouts, int(n), mode) for n in payouts[mode]} for mode in ('all_in', 'hedge')},
            'uncertainty_note': 'Wilson intervals are marginal descriptive binomial intervals. Opposite sides, repeated players and same-game legs are dependent; no causal More-vs-Less or profitability claim.',
            'payout_source': payouts['_source']}
    fields = ['slip_id', 'date', 'leg_number', 'cohort', 'reconstruction', 'in_window', 'player', 'team', 'source_team',
              'league', 'event_id', 'event_date', 'market', 'line', 'side', 'period', 'actual', 'result', 'reason',
              'model_p', 'tap', 'pick_log_id', 'game', 'source', 'box_source', 'box_url', 'participation_url']
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore', lineterminator='\n')
    writer.writeheader()
    writer.writerows(ledger)
    contents = [stream.getvalue(), dumps(data)]
    if args.check:
        for p, content in zip(targets, contents):
            if p.read_text() != content:
                raise SystemExit(f'Reproduction differs: {p}')
        print('PASS: both output files reproduce exactly; no ledger/summary writes')
    else:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for path, content in zip(targets, contents):
            with path.open('x') as fh:
                fh.write(content)
    print('Full winners:', data['full_winners'])


if __name__ == '__main__':
    main()
