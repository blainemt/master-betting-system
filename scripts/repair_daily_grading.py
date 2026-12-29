"""Bounded, offline settlement repair. Never imports receipts or creates picks.

The date window is fixed to Nov 15–16 PT for the research recovery. NFL forward
games starting Nov 16 09:00Z are excluded in SQL before reading outcomes.
Writes only NULL pick results, separate list grades, and paper spread grades.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from models.grade_evidence import statistic
from scripts.daily_dabble_20261115 import grade_pick

START = '2026-11-15T08:00:00+00:00'
END = '2026-11-17T08:00:00+00:00'
SAFE_EVENTS = "start_utc>=? AND start_utc<? AND NOT(league='nfl' AND start_utc>='2026-11-16T09:00:00+00:00')"


def ro(path):
    c = sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=60)
    c.row_factory = sqlite3.Row
    return c


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ticker_side(row):
    flags = json.loads(row.get('flags') or '[]')
    ticker = next((f.split(':', 1)[1] for f in flags if f.startswith('kalshi-ticker:')), None)
    ticker = ticker or next((f.split('=', 1)[1] for f in flags if f.startswith('kalshi_ticker=')), None)
    side = next((f.split(':', 1)[1] for f in flags if f.startswith('kalshi-side:')), None)
    if side is None and row.get('selection') in ('over', 'under'):
        side = 'yes' if row['selection'] == 'over' else 'no'
    return ticker, side


class Finals:
    def __init__(self, root=ROOT, extra_dir=None):
        self.root = root
        self.extra_dir = extra_dir
        self.boxes = {}
        self.sources = {}

    def get(self, event):
        key = (event['league'], event['event_id'])
        if key in self.boxes:
            return self.boxes[key]
        league, ident = key
        candidates = [self.root/f'data/raw/grading/espn_{league}_{ident}.json']
        if self.extra_dir is not None:
            candidates.insert(0, self.extra_dir/f'{league}_{ident}.json')
        candidates += sorted((self.root/'data/iteration').glob(f'dabble_*/evidence/{league}_{ident}.json'), reverse=True)
        candidates += [self.root/f'data/raw/{league}_v2/summary/{ident}.json',
                       self.root/f'data/raw/{league}_v2/box/{ident}.json',
                       self.root/f'data/raw/{league}_box/{ident}.json']
        for path in candidates:
            if not path.exists():
                continue
            data = json.loads(path.read_text())
            comp = data.get('header', {}).get('competitions', [{}])[0]
            if comp:
                if str(comp.get('id')) != ident or comp.get('status', {}).get('type', {}).get('completed') is not True:
                    continue
                scores = {r.get('homeAway'): str(r.get('score')) for r in comp.get('competitors', [])}
                if scores and any(scores.get(side) != str(event[side+'_score']) for side in ('home', 'away')):
                    continue
            else:
                # These caches are explicit event-ID boxes. Require independent
                # recorded final status; never accept arbitrary player tables.
                if str(data.get('id')) != ident or not event['completed']:
                    continue
                data = {'boxscore': data, 'header': {'competitions': [{
                    'id': ident, 'status': {'type': {'completed': True}}}]}}
            if 'boxscore' not in data:
                continue
            self.boxes[key] = data
            self.sources[f'{league}:{ident}'] = dict(path=str(path.relative_to(self.root)), sha256=digest(path))
            return data
        self.boxes[key] = None
        return None


def decide(row, event, finals, market=None):
    """A result plus its evidence; unknown and scalar never become binary."""
    if market is not None:
        ticker, side = ticker_side(row)
        if market.get('ticker') == ticker and market.get('status') in ('settled', 'finalized'):
            if market.get('result') == 'scalar':
                return dict(result=None, actual=None, reason='scalar_venue_settlement')
            if market.get('result') in ('yes', 'no') and side in ('yes', 'no'):
                return dict(result='win' if market['result'] == side else 'loss', actual=None, reason='saved_exact_venue_final')
    if not event or not event.get('completed'):
        return dict(result=None, actual=None, reason='missing_recorded_final')
    market_name, side = row.get('market', ''), row.get('selection')
    hs, away = event['home_score'], event['away_score']
    if market_name in ('ML', 'SPREAD', 'TOTAL') and hs is not None and away is not None:
        if market_name == 'ML' and side in ('home', 'away'):
            residual = (hs-away)*(1 if side == 'home' else -1)
        elif market_name == 'SPREAD' and side in ('home', 'away') and row.get('line') is not None:
            residual = (hs-away)*(1 if side == 'home' else -1)+row['line']
        elif market_name == 'TOTAL' and side in ('over', 'under') and row.get('line') is not None:
            residual = (hs+away-row['line'])*(1 if side == 'over' else -1)
        else:
            return dict(result=None, actual=None, reason='unsupported_contract')
        return dict(result='push' if residual == 0 else 'win' if residual > 0 else 'loss',
                    actual=hs+away if market_name == 'TOTAL' else hs-away, reason='recorded_final_score')
    if not market_name.startswith('PROP:') or side not in ('over', 'under') or row.get('line') is None:
        return dict(result=None, actual=None, reason='unsupported_contract')
    box = finals.get(event)
    stat = market_name.removeprefix('PROP:').removeprefix('player_')
    stat = {'targets6': 'targets', 'anytime_touchdown': 'anytime_td', 'touchdowns': 'anytime_td'}.get(stat, stat)
    if event['league'] == 'nfl' and stat in ('assists', 'goals', 'points'):
        return dict(result=None, actual=None, reason='unsupported_NFL_market_semantics')
    if stat == 'targets':
        value = statistic(box or {}, event['league'], row['player'], [('receiving', 'TGTS')])
        if value is not None:
            return dict(result='push' if value == row['line'] else 'win' if (value > row['line']) == (side == 'over') else 'loss', actual=value, reason='explicit_final_targets')
    if stat == 'pass_attempts' and event['league'] == 'nfl':
        from models.grade_evidence import matched_rows
        values = set()
        for cat, athlete in matched_rows(box or {}, 'nfl', row['player']):
            labels, stats = cat.get('labels') or [], athlete.get('stats') or []
            if cat.get('name') == 'passing' and 'C/ATT' in labels and labels.index('C/ATT') < len(stats):
                pair = str(stats[labels.index('C/ATT')]).split('/')
                if len(pair) == 2 and all(x.isdigit() for x in pair):
                    values.add(float(pair[1]))
        if len(values) == 1:
            value = values.pop()
            return dict(result='push' if value == row['line'] else 'win' if (value > row['line']) == (side == 'over') else 'loss', actual=value, reason='explicit_final_pass_attempts')
    decision = grade_pick(dict(row, market=stat, side='more' if side == 'over' else 'less'), box)
    if decision['result'] == 'unresolved':
        decision['result'] = None
    if decision['result'] == 'void' and row.get('venue') != 'Dabble':
        decision.update(result=None, reason='DNP_requires_venue_settlement')
    return decision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).isoformat()
    c = ro(ROOT/'data/master.db')
    events = {r['event_id']: dict(r) for r in c.execute('SELECT * FROM events WHERE '+SAFE_EVENTS, (START, END))}
    columns = [r['name'] for r in c.execute('PRAGMA table_info(pick_log)') if r['name'] != 'book_prices_json']
    select = ','.join('p."'+col+'"' for col in columns)
    pending = [dict(r) for r in c.execute(f'SELECT {select} FROM pick_log p JOIN events e USING(event_id) WHERE p.result IS NULL AND '+SAFE_EVENTS.replace('start_utc', 'e.start_utc').replace('league=', 'e.league='), (START, END))]
    finals = Finals(extra_dir=args.output_dir/'finals')
    sc = ro(ROOT/'data/snapshots.db')
    changes, unresolved = [], []
    for row in pending:
        ticker, _ = ticker_side(row)
        saved = sc.execute('SELECT body FROM kalshi_alt_cache WHERE key=?', ('settlement:'+ticker,)).fetchone() if ticker else None
        decision = decide(row, events.get(row['event_id']), finals, json.loads(saved[0]) if saved else None)
        item = dict(id=row['id'], event_id=row['event_id'], league=row['league'], market=row['market'], **decision)
        (changes if decision['result'] else unresolved).append(item)
    list_hashes, list_changes = {}, []
    list_rows = 0
    for snap in c.execute("SELECT * FROM list_snapshots WHERE list_date IN ('2026-11-15','2026-11-16')"):
        list_hashes[str(snap['id'])] = hashlib.sha256(snap['rows_json'].encode()).hexdigest()
        done = {r[0] for r in c.execute('SELECT idx FROM list_grades WHERE snapshot_id=?', (snap['id'],))}
        rows = json.loads(snap['rows_json']); list_rows += len(rows)
        for idx, row in enumerate(rows):
            event = events.get(row.get('event_id'))
            if idx in done or event is None:
                continue
            decision = decide(row, event, finals)
            if decision['result']:
                list_changes.append(dict(snapshot_id=snap['id'], idx=idx, **decision))
    slip_grades = []
    for path in sorted((ROOT/'research/dabble_tracking/slips').glob('2026-11-1[56]*.json')):
        # There is no Nov16 slip currently. If one appears, refuse its NFL pool.
        if path.name.startswith('2026-11-16'):
            continue
        slip = json.loads(path.read_text())
        legs = []
        for idx, row in enumerate(slip['legs']):
            event = events.get(str(row.get('event_id')))
            decision = decide(dict(row, venue='Dabble'), event, finals) if event else dict(result=None, actual=None, reason='event_outside_safe_window')
            legs.append(dict(idx=idx, player=row.get('player'), **decision))
        slip_grades.append(dict(path=str(path.relative_to(ROOT)), sha256=digest(path), slip_id=slip['slip_id'], legs=legs))
    spread_changes = []
    spread_path = ROOT/'data/early_season_spreads.sqlite'
    if spread_path.exists():
        paper = ro(spread_path)
        for row in paper.execute('SELECT o.* FROM observations o LEFT JOIN grades g ON o.id=g.observation_id WHERE g.observation_id IS NULL AND o.start_utc>=? AND o.start_utc<?', (START, END)):
            event = events.get(row['event_id'])
            if not event or not event['completed'] or row['handicap'] is None or row['closing_status'] == 'live_not_close':
                continue
            margin = event['home_score']-event['away_score']
            residual = margin+row['handicap']
            home = 'push' if residual == 0 else 'win' if residual > 0 else 'loss'
            selected = home if row['selection'] == 'home' else ('push' if home == 'push' else 'win' if home == 'loss' else 'loss') if row['selection'] == 'away' else None
            spread_changes.append(dict(id=row['id'], margin=margin, home=home, selected=selected))
        paper.close()
    applied = 0
    if args.apply:
        with sqlite3.connect(ROOT/'data/master.db', timeout=60) as target:
            for item in changes:
                applied += target.execute('UPDATE pick_log SET result=?,actual=?,graded_at=? WHERE id=? AND result IS NULL', (item['result'], item['actual'], stamp, item['id'])).rowcount
            target.executemany('INSERT OR IGNORE INTO list_grades VALUES(?,?,?,?)', [(r['snapshot_id'], r['idx'], r['result'], stamp) for r in list_changes])
        if spread_changes:
            with sqlite3.connect(spread_path, timeout=60) as paper:
                paper.executemany('INSERT OR IGNORE INTO grades VALUES(?,?,?,?,?)', [(r['id'], stamp, r['margin'], r['home'], r['selected']) for r in spread_changes])
    doc = dict(at=stamp, apply=args.apply, window=[START, END], protected_nfl_forward_excluded=True,
               pending_before=len(pending), planned=len(changes), applied=applied,
               results=dict(Counter(r['result'] for r in changes)),
               unresolved_n=len(unresolved), unresolved_reasons=dict(Counter(r['reason'] for r in unresolved)),
               unresolved_by_market=dict(Counter(r['league']+':'+r['market'] for r in unresolved)),
               list_source_hashes=list_hashes, list_source_rows=list_rows, list_new_grades=len(list_changes),
               paper_spread_grades=spread_changes, evidence=finals.sources, slips=slip_grades)
    basename = 'settlement_repair' if args.apply else 'settlement_plan'
    (args.output_dir/(basename+'.json')).write_text(json.dumps(doc, indent=2)+'\n')
    with (args.output_dir/(basename+'_rows.jsonl')).open('w') as f:
        for r in changes+unresolved:
            f.write(json.dumps(r, separators=(',', ':'))+'\n')
    print(json.dumps({k: doc[k] for k in ('pending_before', 'planned', 'applied', 'results', 'unresolved_n', 'unresolved_reasons', 'list_source_rows', 'paper_spread_grades')}, indent=2))


if __name__ == '__main__':
    main()
