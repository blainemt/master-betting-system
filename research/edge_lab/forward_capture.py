"""Offline R7-05 first-capture ledger. No network or production writes."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import subprocess
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r5_paper as paper
import r7_run as r7
r5 = paper.r5
ROOT = r5.ROOT
PAPER = HERE / 'r7_forward'
FROZEN_COMMIT = 'cc4536b256ea8c5ff9b99a0d39aee79e3b96a812'


def frozen():
    data = subprocess.check_output(['git', 'show', FROZEN_COMMIT + ':research/edge_lab/results_r7.json'], cwd=ROOT)
    protocol = subprocess.check_output(['git', 'show', '4c5d006:research/edge_lab/HYPOTHESES_R7.md'], cwd=ROOT)
    if (HERE / 'HYPOTHESES_R7.md').read_bytes() != protocol:
        raise ValueError('R7 protocol integrity fault')
    h = next(h for h in json.loads(data)['hypotheses'] if h['id'] == 'R7-05')
    return dict(h, frozen_at='2026-10-30T00:00:00Z', earliest_game_date='2026-10-31',
                model_sha256=hashlib.sha256(data).hexdigest())


def connect(path):
    db = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    return db


def local_quotes(at):
    """Pair actual Over/Under at identical source/book/player/strike/capture time."""
    from zoneinfo import ZoneInfo
    today = at.astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
    quotes = []
    with connect(ROOT / 'data/odds_hist.db') as db:
        for row in db.execute("SELECT * FROM prop_lines WHERE sport='icehockey_nhl' AND commence_time>=?", (today,)):
            q = dict(row); q['home_team'] = q['home']; q['away_team'] = q['away']
            q['source'] = 'data/odds_hist.db:prop_lines'; quotes.append(q)
    for filename, table, book, stamp in [('master.db', 'quotes', 'book', 'fetched_at'),
                                         ('snapshots.db', 'line_snapshot', 'source', 'fetched_at')]:
        with connect(ROOT / 'data' / filename) as db:
            if filename == 'master.db':
                events = {r['event_id']: dict(r) for r in db.execute("SELECT * FROM events WHERE league='nhl' AND start_utc>?", (today,))}
            else:
                events = {}
                for r in db.execute("SELECT * FROM event_snapshot WHERE league='nhl' AND start_utc>? ORDER BY fetched_at", (today,)):
                    events[r['event_id']] = dict(r)
            pairs = defaultdict(dict)
            conflicts = set()
            for row in db.execute(f"SELECT * FROM {table} WHERE league='nhl' AND market='PROP:player_points' ", ()):
                r = dict(row)
                if r['event_id'] not in events or r5.ev.utc(r[stamp]) > at: continue
                if filename == 'master.db' and not r['pregame']: continue
                if r['selection'] not in ('over', 'under'): continue
                key = (r['event_id'], r[book].lower(), r['player'], r['line'], r[stamp])
                old = pairs[key].get(r['selection'])
                if old is not None and old != r['price']:
                    conflicts.add(key)
                pairs[key][r['selection']] = r['price']
            for (eid, bk, player, line, ts), prices in pairs.items():
                if (eid, bk, player, line, ts) in conflicts or set(prices) != {'over', 'under'}: continue
                e = events[eid]
                quotes.append(dict(event_id=eid, book=bk, player=player, line=line, snapshot_ts=ts,
                    commence_time=e['start_utc'], home_team=e['home'], away_team=e['away'],
                    sport='icehockey_nhl', market='player_points', over_price=prices['over'],
                    under_price=prices['under'], source=f'data/{filename}:{table}'))
    return quotes


def eligible(quotes, at):
    latest = {}
    for q in quotes:
        if q['book'].lower() in {'dk pick6', 'espn odds'} or not r5.valid(q): continue
        if q['line'] is None or not math.isfinite(q['line']) or q['line'] < 0: continue
        start, ts = r5.ev.utc(q['commence_time']), r5.ev.utc(q['snapshot_ts'])
        if start <= at or ts > at or (start-ts).total_seconds() < 300: continue
        k = (q['event_id'], r5.ev.norm(q['player']), q['book'].lower())
        if k not in latest or ts > r5.ev.utc(latest[k]['snapshot_ts']): latest[k] = q
    grouped = defaultdict(lambda: defaultdict(list))
    for (eid, name, _), q in latest.items(): grouped[eid, name][q['line']].append(q)
    return {k: min(v.values(), key=lambda qs: (-len(qs), abs(np.mean([r5.ev.devig(q['over_price'], q['under_price']) for q in qs])-.5), qs[0]['line'])) for k,v in grouped.items()}


def make_entry(qs, all_quotes, identity, model, at):
    start = r5.ev.utc(qs[0]['commence_time'])
    if start <= at: raise ValueError('Refuse started game')
    if any(r5.ev.utc(q['commence_time']) != start for q in qs): return None
    if any(any(r5.ev.norm(q[k]) != r5.ev.norm(qs[0][k]) for k in ('home_team','away_team')) for q in qs): return None
    if not r5.half(qs[0]['line']): return None
    kept, contexts, menus = [], [], []
    for q in qs:
        menu = {}
        for o in all_quotes:
            if o['event_id'] != q['event_id'] or o['book'].lower() != q['book'].lower() or o['snapshot_ts'] != q['snapshot_ts']: continue
            if not r5.valid(o) or o['line'] is None or not math.isfinite(o['line']) or o['line'] < 0: continue
            if r5.ev.utc(o['snapshot_ts']) > at or (r5.ev.utc(o['commence_time'])-r5.ev.utc(o['snapshot_ts'])).total_seconds() < 300: continue
            name = r5.ev.norm(o['player']); rank = (abs(r5.ev.devig(o['over_price'],o['under_price'])-.5), o['line'])
            if name not in menu or rank < menu[name][0]: menu[name] = (rank, o)
        ctx = r7.context(q, menu)
        if ctx is None: continue
        feat, others = ctx; kept.append(q); contexts.append(feat); menus.append(dict(target=q,others=others))
    if len({q['book'].lower() for q in kept}) < 2: return None
    p0 = float(np.median([r5.ev.devig(q['over_price'],q['under_price']) for q in kept]))
    features = [math.log(qs[0]['line']+.5)] + np.median(contexts,axis=0).tolist()
    cand = paper.predict(model['candidatefit'],features,p0)
    base = paper.predict(model['basefit'],features[:1],p0)
    od, ob, ot = r5.observed_median(kept,'over'); ud, ub, ut = r5.observed_median(kept,'under')
    oe, ue = cand*od-1, (1-cand)*ud-1
    selected = ue > oe and ue >= .03 and abs(cand-p0) >= .03
    return dict(key=qs[0]['event_id']+':'+identity['pid'],event_id=qs[0]['event_id'],
        **identity, player=qs[0]['player'], commence_time=start.isoformat(), date=str(start.date()),
        captured_at=at.isoformat(), line=qs[0]['line'],features=features,p0=p0,candidate=cand,base=base,
        selected=bool(selected),selected_side='under' if selected else None,
        over_decimal=od,over_book=ob,over_snapshot=ot,under_decimal=ud,under_book=ub,under_snapshot=ut,
        quotes=kept,menus=menus,model_sha256=model['model_sha256'],family='R7-05')


def identities(qs, at):
    """Resolve only saved official schedules and rosters, never target-game boxes."""
    candidates = {}
    for path in sorted((ROOT/'data/raw/nhl_v2/schedule').glob('*.json')):
        if path.stem > str(at.date()): continue
        for day in json.loads(path.read_text()).get('gameWeek',[]):
            for g in day.get('games',[]):
                if g.get('gameType') != 2 or r5.ev.utc(g['startTimeUTC']) != r5.ev.utc(qs[0]['commence_time']): continue
                teams = [r5.ev.norm(g[k]['placeName']['default']+' '+g[k]['commonName']['default']) for k in ('homeTeam','awayTeam')]
                if teams != [r5.ev.norm(qs[0][k]) for k in ('home_team','away_team')]: continue
                candidates[str(g['id'])] = (g,path)
    if len(candidates) != 1: return None
    gid, (game, schedule) = next(iter(candidates.items()))
    matches = {}
    for team in (game['homeTeam']['abbrev'],game['awayTeam']['abbrev']):
        paths = sorted((ROOT/'data/raw/nhl_v2/rosters').glob(team+'_*.json'))
        paths = [p for p in paths if p.stem[-10:] <= str(at.date())]
        if not paths: continue
        path = paths[-1]
        for group in ('forwards','defense'):
            for p in json.loads(path.read_text()).get(group,[]):
                name = p['firstName']['default']+' '+p['lastName']['default']
                if r5.ev.norm(name) == r5.ev.norm(qs[0]['player']): matches[str(p['id'])] = path
    if len(matches) != 1: return None
    pid, roster = next(iter(matches.items()))
    return dict(gid=gid,pid=pid,identity_receipts={str(p.relative_to(ROOT)):dict(sha256=r5.digest(p),contents=p.read_text()) for p in (schedule,roster)})


def read_ledger(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def append_entries(path, entries, at):
    """Caller holds research lock; validate batch before append, never rewrite bytes."""
    existing = read_ledger(path); keys = {r['key'] for r in existing}; added = []
    for row in entries:
        if r5.ev.utc(row['commence_time']) <= at: raise ValueError('Refuse started game')
        if row['key'] not in keys: added.append(row); keys.add(row['key'])
    if added:
        with path.open('a') as f:
            for row in added: f.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n')
            f.flush()
            import os
            os.fsync(f.fileno())
    return added


def run():
    model = frozen(); at = datetime.now(timezone.utc); PAPER.mkdir(exist_ok=True)
    quotes = local_quotes(at); groups = eligible(quotes,at); exclusions = Counter(); entries = []
    for qs in groups.values():
        identity = identities(qs,at)
        if not identity: exclusions['missing_official_identity_or_schedule'] += 1; continue
        row = make_entry(qs,quotes,identity,model,at)
        if row: entries.append(row)
        else: exclusions['ineligible_strike_books_or_menu'] += 1
    with (PAPER/'ledger.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if (PAPER/'review.json').exists(): return dict(status='PAUSED_AFTER_REVIEW',added=0)
        # Recheck actual wall clock after reading sources and acquiring lock.
        at_write = datetime.now(timezone.utc)
        safe = [r for r in entries if r5.ev.utc(r['commence_time']) > at_write]
        for row in safe: row['captured_at'] = at_write.isoformat()
        added = append_entries(PAPER/'ledger.jsonl',safe,at_write)
        summary = paper.grade(folder=PAPER,ledger=read_ledger(PAPER/'ledger.jsonl'),verify=frozen)
    return dict(status='PAPER_ONLY',as_of=at_write.isoformat(),added=len(added),selected=sum(r['selected'] for r in added),
                ledger_entries=len(read_ledger(PAPER/'ledger.jsonl')),source_quotes=len(quotes),eligible_contracts=len(groups),exclusions=dict(exclusions),grader=summary)


if __name__ == '__main__':
    print(json.dumps(run(),indent=2))
