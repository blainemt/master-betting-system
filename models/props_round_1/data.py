"""Fresh, deduplicated completed boxes; no shared caches or database mutations."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import unicodedata

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
STATS = {'nba': ('points', 'rebounds', 'assists', 'threes', 'pra'),
         'nhl': ('sog', 'points')}
MARKETS = {'player_points': 'points', 'player_rebounds': 'rebounds',
           'player_assists': 'assists', 'player_threes': 'threes',
           'player_points_rebounds_assists': 'pra', 'player_shots_on_goal': 'sog'}


def norm(s):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower())


def number(x):
    try:
        a = str(x).split(':')
        v = float(a[0]) + (float(a[1])/60 if len(a) == 2 else 0)
        return v if np.isfinite(v) else None
    except (ValueError, TypeError):
        return None


def stamp(s):
    d = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    if d.tzinfo is None:
        raise ValueError('timezone required')
    return d


def season(day):
    return int(day[:4]) - (int(day[5:7]) < 8)


def boxes(root=ROOT):
    """UTC date batches for NBA, official gameDate batches for NHL.

    Target starter, final margin and position are labels, never model inputs.
    NBA schedules independently verify regular-season completion.
    """
    root = Path(root)
    manifest, rows, counts = {}, [], Counter()
    def read(p):
        b = p.read_bytes()
        manifest[str(p.relative_to(root))] = hashlib.sha256(b).hexdigest()
        return json.loads(b)
    events = {}
    for directory in ('scoreboard', 'scoreboard_updates'):
        for p in sorted((root/'data/raw/nba_v2'/directory).glob('*.json')):
            for e in read(p).get('events', []):
                if e.get('season', {}).get('type') == 2:
                    events[str(e['id'])] = e
    seen = set()
    for directory in ('nba_v2/box', 'nba_box'):
        for p in sorted((root/'data/raw'/directory).glob('*.json')):
            d = read(p); gid = str(d.get('id')); e = events.get(gid)
            if gid in seen or not e:
                continue
            c = e['competitions'][0]
            if not c.get('status', {}).get('type', {}).get('completed') or c.get('type', {}).get('abbreviation') == 'CC':
                continue
            teams = c['competitors']
            if any(not 1 <= int(t['team']['id']) <= 30 for t in teams):
                continue
            seen.add(gid)
            scores = {str(t['team']['id']): number(t.get('score')) for t in teams}
            for t in d.get('players', []):
                tid = str(t['team']['id'])
                for cat in t.get('statistics', [])[:1]:
                    for a in cat.get('athletes', []):
                        v = dict(zip(cat.get('keys', []), a.get('stats', [])))
                        mins = number(v.get('minutes'))
                        if a.get('didNotPlay') or not mins or mins <= 0:
                            counts['nba_dnp_or_zero_minutes'] += 1; continue
                        if any(number(v.get(k)) is None for k in ('points', 'rebounds', 'assists')):
                            counts['nba_missing_counts'] += 1; continue
                        athlete = a['athlete']; pos = athlete.get('position', {}).get('abbreviation', '')
                        position = 'C' if 'C' in pos else 'G' if 'G' in pos else 'F' if 'F' in pos else 'unknown'
                        r = dict(sport='nba', gid=gid, pid=str(athlete['id']), name=athlete['displayName'],
                                 date=e['date'][:10], start=e['date'], team=tid,
                                 opponent=next(str(x['team']['id']) for x in teams if str(x['team']['id']) != tid),
                                 team_abbr=t['team'].get('abbreviation', tid),
                                 opportunity=mins, position=position,
                                 starter=int(bool(a.get('starter', False))))
                        for k in ('points', 'rebounds', 'assists'):
                            r[k] = number(v[k])
                        shot = str(v.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted', '')).split('-')
                        r['threes'] = number(shot[0]) if len(shot) == 2 else None
                        r['attempts'] = number(shot[1]) if len(shot) == 2 else None
                        if r['threes'] is None or r['attempts'] is None:
                            counts['nba_missing_attempts'] += 1
                        r['pra'] = r['points'] + r['rebounds'] + r['assists']
                        vals = [x for x in scores.values() if x is not None]
                        r['final_margin'] = max(vals)-min(vals) if len(vals) == 2 else None
                        r['team_margin'] = 2*scores[tid]-sum(vals) if len(vals) == 2 and scores.get(tid) is not None else None
                        rows.append(r)
    seen = set()
    for directory in ('nhl_v2/box', 'nhl_box'):
        for p in sorted((root/'data/raw'/directory).glob('*.json')):
            d = read(p); gid = str(d.get('id'))
            regular = str(d.get('gameType')) == '2' if d.get('gameType') is not None else len(gid) == 10 and gid[4:6] == '02'
            if gid in seen or not regular or d.get('gameState') not in ('FINAL', 'OFF'):
                continue
            seen.add(gid)
            for side in ('homeTeam', 'awayTeam'):
                for group in ('forwards', 'defense'):
                    for a in d.get('playerByGameStats', {}).get(side, {}).get(group, []):
                        mins = number(a.get('toi'))
                        if not mins or mins <= 0:
                            counts['nhl_zero_toi'] += 1; continue
                        name = a.get('name', {}).get('default', '')
                        rows.append(dict(sport='nhl', gid=gid, pid=str(a['playerId']), name=name,
                            date=d['gameDate'], start=d['startTimeUTC'], team=d[side]['abbrev'],
                            opponent=d['awayTeam' if side == 'homeTeam' else 'homeTeam']['abbrev'],
                            team_abbr=d[side]['abbrev'], opportunity=mins,
                            position='D' if group == 'defense' else 'F', starter=0,
                            points=a.get('points', a.get('goals', 0)+a.get('assists', 0)),
                            sog=a.get('sog', 0), team_margin=d[side].get('score',0)-d['awayTeam' if side == 'homeTeam' else 'homeTeam'].get('score',0), final_margin=abs(d['homeTeam'].get('score', 0)-d['awayTeam'].get('score', 0))))
    # Older raw boxes are absent from the current directories. Retained raw
    # panels and player sufficient statistics preserve the earlier observations;
    # read them explicitly instead of silently testing only the latest fortnight.
    archived = []
    for sport in STATS:
        p = root/f'data/projection_cache/{sport}_raw.pkl'
        if not p.exists(): continue
        manifest[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
        old = pd.read_pickle(p); old = old[old.opportunity > 0].copy()
        old['sport'] = sport; old['name'] = ''; old['start'] = None
        old['gid'] = old.gid.astype(str); old['pid'] = old.pid.astype(str)
        old['team_abbr'] = old.team; old['position'] = 'unknown'; old['final_margin'] = np.nan
        qpath = root/f'data/engine/quotes_{sport}.pkl'
        if qpath.exists():
            manifest[str(qpath.relative_to(root))] = hashlib.sha256(qpath.read_bytes()).hexdigest()
            q = pd.read_pickle(qpath)
            names = q.drop_duplicates('pid').assign(pid=lambda x: x.pid.astype(str)).set_index('pid').player.to_dict()
            starts = q.drop_duplicates('gid').assign(gid=lambda x: x.gid.astype(str)).set_index('gid').commence.to_dict()
            old['name'] = old.pid.map(names).fillna(''); old['start'] = old.gid.map(starts)
        if sport == 'nba':
            p = root/'data/nba_factors/player_features.pkl'
            if p.exists():
                manifest[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
                # Only actual sufficient statistics/identity; no cached fitted predictors.
                f = pd.read_pickle(p)[['gid','pid','date','posg','tpa','team','margin']].drop_duplicates(['gid','pid'])
                f['gid'] = f.gid.astype(str); f['pid'] = f.pid.astype(str)
                old = old.merge(f, on=['gid','pid'], how='left', suffixes=('', '_verified'), validate='one_to_one')
                old['position'] = old.posg.fillna('unknown'); old['attempts'] = old.tpa
                old['team_abbr'] = old.team_verified.fillna(old.team); old['final_margin'] = old.margin.abs()
                old['team_margin'] = old.margin
                old['date'] = old.date_verified.fillna(old.date)
                old = old.drop(columns=['date_verified','posg','tpa','team_verified','margin'])
            old['pra'] = old.points+old.rebounds+old.assists
        else:
            old['position'] = np.where(old.defense == 1, 'D', 'F'); old['starter'] = 0
            p = root/'research/overnight_nov3/nhl_fb_round_2/nhl_panel.jsonl.gz'
            if p.exists():
                manifest[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
                results = pd.read_json(p,lines=True,convert_dates=False)
                outcomes = {str(r.gid):r for r in results.itertuples()}
                old['team_margin'] = [float(outcomes[g].home_score-outcomes[g].away_score)*(1 if t==outcomes[g].home else -1) if g in outcomes else np.nan for g,t in zip(old.gid,old.team)]
                old['final_margin'] = old.team_margin.abs()
        opponents = {str(g): list(h.team.unique()) for g,h in old.groupby('gid')}
        old['opponent'] = [next((t for t in opponents[g] if t != team), None) for g,team in zip(old.gid,old.team)]
        old['history_source'] = 'retained_raw_panel'
        counts[sport+'_retained_panel_rows'] = len(old)
        archived.extend(old.to_dict('records'))
    frame = pd.DataFrame(rows+archived).drop_duplicates(['sport', 'gid', 'pid'], keep='first').sort_values(['date', 'sport', 'gid', 'pid'])
    # Never include a cached scheduled/future game as a completed observation.
    now = datetime.now(timezone.utc)
    known = frame.start.notna()
    allowed = ~known & frame.date.lt(now.date().isoformat())
    allowed.loc[known] = frame.loc[known, 'start'].map(stamp) < now
    frame = frame[allowed]
    return frame.reset_index(drop=True), manifest, dict(counts)


def college(root=ROOT, nba_ids=None):
    """Last completed college seasons, ID joins only; no name-based identity guesses."""
    rows, manifest = [], {}
    cols = ['athlete_id', 'game_id', 'game_date', 'minutes', 'points', 'rebounds', 'assists',
            'three_point_field_goals_made', 'three_point_field_goals_attempted', 'athlete_position_abbreviation']
    for p in sorted((Path(root)/'data/cbb').glob('player_box_*.parquet')):
        manifest[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
        d = pd.read_parquet(p, columns=cols).dropna(subset=['athlete_id'])
        d['pid'] = d.athlete_id.astype(int).astype(str)
        if nba_ids is not None:
            d = d[d.pid.isin(nba_ids)]
        d['date'] = d.game_date.astype(str)
        d = d[(pd.to_numeric(d.minutes, errors='coerce') > 0)]
        d['year'] = d.date.str[:4].astype(int) - (d.date.str[5:7].astype(int) < 8)
        for (pid, year), g in d.groupby(['pid', 'year']):
            g = g.drop_duplicates('game_id'); m = float(g.minutes.sum())
            if len(g) < 5 or m < 100: continue
            rates = {s: float(g[c].sum()/m) for s, c in [('points', 'points'), ('rebounds', 'rebounds'),
                ('assists', 'assists'), ('threes', 'three_point_field_goals_made'), ('attempts', 'three_point_field_goals_attempted')]}
            rates['pra'] = rates['points']+rates['rebounds']+rates['assists']
            pos = str(g.iloc[-1].athlete_position_abbreviation)
            pos = 'C' if 'C' in pos else 'G' if 'G' in pos else 'F' if 'F' in pos else 'unknown'
            rows.append(dict(pid=pid, year=int(year), asof=max(g.date), minutes=m, games=len(g), rates=rates, position=pos))
    drafts = {}
    for p in sorted((Path(root)/'data/nba_factors/athletes').glob('*.json')):
        d = json.loads(p.read_text()); draft = d.get('draft') or {}
        if draft.get('year') and draft.get('selection'):
            # Historical draft year/pick is an immutable fact; current experience is not used.
            drafts[str(d['id'])] = dict(year=int(draft['year']), pick=int(draft['selection']))
            manifest[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return rows, drafts, manifest


def contracts(panel, root=ROOT):
    """Union earliest pregame DB/list captures, exact box-verified binary outcomes.

    NHL names may be abbreviated in NHL boxes, so use the public names cache,
    then the ESPN/native schedule bridge (time plus both teams) for event IDs.
    """
    root = Path(root); stats = Counter(); raw = []
    db = sqlite3.connect(f'file:{root}/data/master.db?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    for r in db.execute("""SELECT p.id,p.league,p.event_id,p.player,p.market,p.selection,p.line,p.venue,
      p.model_prob,p.cal_p,p.result,p.actual,p.flags,p.model_version,p.entry_snapshot_json,p.shown_at,
      COALESCE(p.start_utc,e.start_utc) start_utc,e.home_abbr,e.away_abbr
      FROM pick_log p LEFT JOIN events e USING(event_id)
      WHERE p.league IN ('nba','nhl') AND p.venue IN ('Dabble','Kalshi')"""):
        raw.append(dict(r, source='pick_log'))
    stats['pick_log_rows'] = len(raw)
    grades = {(r['snapshot_id'], r['idx']): r['result'] for r in db.execute('SELECT * FROM list_grades')}
    for snap in db.execute('SELECT id,created_at,rows_json FROM list_snapshots ORDER BY created_at,id'):
        for i, r in enumerate(json.loads(snap['rows_json'])):
            if r.get('league') in STATS and r.get('venue') in ('Dabble', 'Kalshi'):
                raw.append(dict(r, source='list_snapshot', id=f"list:{snap['id']}:{i}",
                    shown_at=r.get('frozen_at') or snap['created_at'], model_prob=r.get('hit_prob'),
                    result=grades.get((snap['id'], i))))
                stats['list_rows'] += 1
    db.close()
    names = {}
    p = root/'data/raw/nhl_names.json'
    if p.exists():
        names = {norm(v): str(k) for k, v in json.loads(p.read_text()).items()}
    by_name = {(r.sport, str(r.gid), norm(r.name)): r for r in panel.itertuples()}
    by_pid = {(r.sport, str(r.gid), str(r.pid)): r for r in panel.itertuples()}
    games = panel.drop_duplicates(['sport', 'gid'])
    by_pid_time = {(r.sport, stamp(r.start), str(r.pid)): r for r in panel[panel.start.notna()].itertuples()}
    for r in panel[panel.sport.eq('nhl') & panel.name.ne('')].itertuples():
        # Historical quote identity mapping fills the absent names cache.
        names.setdefault(norm(r.name), str(r.pid))
    accepted, seen = [], set()
    for r in sorted(raw, key=lambda x: (x.get('shown_at') or '9999', str(x.get('id')))):
        sport = r['league']; stat = MARKETS.get(str(r.get('market', '')).removeprefix('PROP:'))
        if stat not in STATS[sport]: stats['unsupported_market'] += 1; continue
        if r.get('result') not in ('win', 'loss'): stats['ungraded_void_push'] += 1; continue
        if r.get('selection') not in ('over', 'under'): stats['invalid_side'] += 1; continue
        try:
            shown, start = stamp(r.get('shown_at')), stamp(r.get('start_utc'))
            if shown >= start or 'placed_in_game' in str(r.get('flags') or ''): raise ValueError()
        except (ValueError, TypeError): stats['unproven_pregame'] += 1; continue
        try:
            line, p = float(r['line']), float(r['model_prob'])
            if not np.isfinite(line) or not 0 < p < 1: raise ValueError()
        except (ValueError, TypeError): stats['invalid_p_or_line'] += 1; continue
        gid = str(r['event_id']); name = norm(r['player'])
        box = by_name.get((sport, gid, name))
        if box is None and sport == 'nhl':
            pid = names.get(name)
            candidate = by_pid.get((sport, gid, pid)) or by_pid_time.get((sport, start, pid))
            # Full-name/native-ID join and exact start; never fuzzy abbreviated-name matching.
            if candidate is not None and stamp(candidate.start) == start:
                box = candidate
        if box is None: stats['missing_final_box_or_identity'] += 1; continue
        key = (sport, box.gid, box.pid, stat, r['selection'], line, r['venue'])
        if key in seen: stats['duplicate_contract'] += 1; continue
        seen.add(key)
        actual = getattr(box, stat)
        if actual is None or not np.isfinite(actual): stats['missing_stat'] += 1; continue
        if actual == line: stats['final_push'] += 1; continue
        y = int(actual > line) if r['selection'] == 'over' else int(actual < line)
        if y != int(r['result'] == 'win'): stats['grade_disagreement'] += 1; continue
        accepted.append(dict(sport=sport, gid=str(box.gid), pid=str(box.pid), date=box.date,
            team=box.team_abbr, stat=stat, line=line, side=r['selection'], venue=r['venue'],
            p_logged=p, y=y, actual=actual, shown_at=r['shown_at'], start_utc=r['start_utc'],
            source=r['source'], source_id=str(r['id']), flags=r.get('flags'),
            model_version=r.get('model_version'), entry_snapshot_json=r.get('entry_snapshot_json')))
    stats['accepted'] = len(accepted)
    return pd.DataFrame(accepted), dict(stats)
