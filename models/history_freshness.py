"""Point-in-time NBA team-history refresh and loud staleness check.

Root cause this addresses (2026-11-10): the game-line serving adapter and the
engine paper producers read research/gamelines_rebuild_2026_11_04/
history_snapshot.json, a one-time snapshot whose NBA history ends 2026-11-04.
Nothing ever appended later finals, so every later forecast silently used
history frozen at Nov 4 (`r['date'] < date` filters only future rows; it
never detects missing past rows).

This module:
  * known_finals(as_of)  - NBA finals whose completion was RECORDED before
    as_of. Evidence: first recorder ESPN-scoreboard receipt (data/snapshots.db,
    append-only, fetched_at) showing the game completed; fallback evidence is
    the box-score cache file mtime in data/raw/nba_box (proxy, flagged).
  * refresh(history, as_of) - returns history + appended rows for known finals
    absent from history. Existing rows are never modified. Pace/efficiency
    come from the cached box score (same definition as the snapshot:
    team poss = FGA - OREB + TOV + 0.44*FTA, poss = mean of both teams,
    pace = poss per 48 min (OT-normalised), eff = 100*points/poss); if no box was captured before as_of the row is
    appended with pace/eff None (schedule/rest only) and flagged.
  * audit(history, as_of) / require_fresh(...) - per team, last included game
    date vs latest known final before as_of; raises StaleHistoryError when any
    team is missing a known final.

Read-only on every source. No network. No writes outside the caller's path.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import zlib
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / 'research/gamelines_rebuild_2026_11_04/history_snapshot.json'
RECORDER = ROOT / 'data/snapshots.db'
BOX_DIRS = (ROOT / 'data/raw/nba_box', ROOT / 'data/raw/nba_v2/box')
PT = ZoneInfo('America/Los_Angeles')
ALIASES = {'GS': 'GSW', 'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'WAS': 'WSH', 'UTAH': 'UTA'}
MIN_BOX_LAG_H = 2.0   # a box captured < 2h after tip may be partial: not evidence of a final


class StaleHistoryError(ValueError):
    """Known pre-as-of finals are missing from the feature history."""


def canon(a):
    return ALIASES.get(str(a), str(a))


def _utc(ts):
    if isinstance(ts, datetime):
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    s = str(ts).replace('Z', '+00:00')
    if len(s) == 16 + 6 and s[13] == ':' and s.count(':') == 2:  # 2026-11-05T00:30+00:00
        s = s[:16] + ':00' + s[16:]
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def pt_day(start_utc):
    return _utc(start_utc).astimezone(PT).date().isoformat()


def _season(day):
    return int(day[:4]) - (int(day[5:7]) < 7)


def recorder_finals(as_of, db=RECORDER, since='2026-10-01'):
    """{gid: final} from the first completed ESPN scoreboard receipt <= as_of."""
    as_of = _utc(as_of)
    out = {}
    if not Path(db).exists():
        return out
    con = sqlite3.connect(Path(db).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        rows = con.execute("SELECT id, body, fetched_at FROM raw_blob WHERE league='nba' AND "
                           "source='ESPN scoreboard' AND fetched_at>=? AND fetched_at<=? ORDER BY fetched_at, id",
                           (since, as_of.isoformat()))
        for rid, body, fetched in rows:
            if _utc(fetched) > as_of:
                continue
            try:
                obj = json.loads(zlib.decompress(body))
            except Exception:
                continue
            for e in obj.get('events', []):
                if e.get('season', {}).get('type') != 2:
                    continue
                c = e['competitions'][0]
                if not c.get('status', e.get('status', {})).get('type', {}).get('completed'):
                    continue
                gid = str(e['id'])
                if gid in out:
                    continue
                t = {x['homeAway']: x for x in c['competitors']}
                if any(not 1 <= int(x['team']['id']) <= 30 for x in c['competitors']):
                    continue
                out[gid] = dict(gid=gid, start_utc=e['date'], home=canon(t['home']['team']['abbreviation']),
                                away=canon(t['away']['team']['abbreviation']),
                                home_score=float(t['home']['score']), away_score=float(t['away']['score']),
                                neutral=bool(c.get('neutralSite', False)),
                                known_at=_utc(fetched).isoformat(), evidence=f'recorder raw_blob id {rid}')
    finally:
        con.close()
    return out


def box_totals(gid, as_of=None):
    """Team totals from the cached box, only if the file existed before as_of."""
    for d in BOX_DIRS:
        p = d / f'{gid}.json'
        if not p.exists():
            continue
        mtime = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc)
        if as_of is not None and mtime > _utc(as_of):
            continue
        o = json.loads(p.read_text())
        teams = {}
        for t in o.get('players', []):
            s = (t.get('statistics') or [{}])[0]
            v = dict(zip(s.get('keys', []), s.get('totals', [])))
            try:
                fga = float(v['fieldGoalsMade-fieldGoalsAttempted'].split('-')[1])
                fta = float(v['freeThrowsMade-freeThrowsAttempted'].split('-')[1])
                poss = fga - float(v['offensiveRebounds']) + float(v['turnovers']) + 0.44 * fta
                mins = sum(float(a['stats'][0] or 0) for a in s.get('athletes', []) if a.get('stats') and
                           str(a['stats'][0]).replace('.', '', 1).isdigit())
                teams[canon(t['team']['abbreviation'])] = dict(pts=float(v['points']), poss=poss, minutes=mins)
            except (KeyError, ValueError, IndexError):
                return None
        if len(teams) == 2:
            return dict(teams=teams, start_utc=o.get('date'), captured_at=mtime.isoformat(), path=str(p.relative_to(ROOT)))
    return None


def rates(box, home, away):
    """Snapshot convention: poss = mean team possessions; pace = per-48 (OT-normalised)
    possessions; eff = 100*points/poss. Verified on 84 recent snapshot rows."""
    t = box['teams']
    poss = (t[home]['poss'] + t[away]['poss']) / 2
    ot = max(0, round((max(t[home].get('minutes', 240), t[away].get('minutes', 240)) - 240) / 25))
    return poss, poss * 240 / (240 + 25 * ot)


def known_finals(as_of, schedule=None):
    schedule = espn_schedule() if schedule is None else schedule
    """Finals known before as_of. Recorder receipts first; box-file mtime fallback
    (needs a schedule entry for home/away; flagged as proxy evidence)."""
    as_of = _utc(as_of)
    out = {g: dict(f, start_day=pt_day(f['start_utc'])) for g, f in recorder_finals(as_of).items()
           if _utc(f['start_utc']) < as_of}
    for gid, ev in (schedule or {}).items():
        if gid in out:
            continue
        b = box_totals(gid, as_of)
        if not b or _utc(ev['start_utc']) >= as_of:
            continue
        if (_utc(b['captured_at']) - _utc(ev['start_utc'])).total_seconds() < MIN_BOX_LAG_H * 3600:
            continue
        h, a = canon(ev['home']), canon(ev['away'])
        if set(b['teams']) != {h, a}:
            continue
        out[gid] = dict(gid=gid, start_utc=ev['start_utc'], start_day=pt_day(ev['start_utc']), home=h, away=a,
                        home_score=b['teams'][h]['pts'], away_score=b['teams'][a]['pts'], neutral=ev.get('neutral', False),
                        known_at=b['captured_at'], evidence='box file mtime (proxy) ' + b['path'])
    return out


def espn_schedule(dirs=(ROOT / 'data/raw/nba_v2/scoreboard', ROOT / 'data/raw/nba_v2/scoreboard_updates')):
    """Regular-season identities (gid -> start/home/away) from cached ESPN scoreboards.
    Identity only (who/where/when, known pregame); scores are never read from here."""
    out = {}
    for d in dirs:
        for p in sorted(Path(d).glob('*.json')):
            try:
                obj = json.loads(p.read_text())
            except Exception:
                continue
            for e in obj.get('events', []):
                if e.get('season', {}).get('type') != 2:
                    continue
                c = e['competitions'][0]
                if any(not 1 <= int(x['team']['id']) <= 30 for x in c['competitors']):
                    continue
                t = {x['homeAway']: x for x in c['competitors']}
                out[str(e['id'])] = dict(start_utc=e['date'], home=canon(t['home']['team']['abbreviation']),
                                         away=canon(t['away']['team']['abbreviation']), neutral=bool(c.get('neutralSite', False)))
    return out


def _ids(history):
    ids = set()
    for r in history:
        ids.add(str(r['gid']))
        ids.update(str(x) for x in r.get('id_aliases', []) or [])
    return ids


def refresh(history, as_of, finals=None):
    """history + rows for known pre-as-of finals not already present. Pure append."""
    as_of = _utc(as_of)
    finals = known_finals(as_of) if finals is None else finals
    have = _ids(history)
    phys = {(r['date'], r['home'], r['away']) for r in history}
    added = []
    for gid, f in sorted(finals.items(), key=lambda kv: (kv[1]['start_utc'], kv[0])):
        day = f['start_day']
        if gid in have or (day, f['home'], f['away']) in phys:
            continue
        row = dict(sport='nba', gid=gid, date=day, season=_season(day), home=f['home'], away=f['away'],
                   home_score=f['home_score'], away_score=f['away_score'], start_utc=f['start_utc'],
                   neutral=bool(f.get('neutral', False)), id_aliases=[gid],
                   source='history_freshness refresh: ' + f['evidence'], known_at=f['known_at'],
                   pace=None, home_eff=None, away_eff=None, rates_from_box=False)
        b = box_totals(gid, as_of)
        if b and set(b['teams']) == {f['home'], f['away']} and \
                b['teams'][f['home']]['pts'] == f['home_score'] and b['teams'][f['away']]['pts'] == f['away_score']:
            poss, pace = rates(b, f['home'], f['away'])
            row.update(pace=pace, home_eff=100 * f['home_score'] / poss, away_eff=100 * f['away_score'] / poss,
                       rates_from_box=True, box=b['path'], box_captured_at=b['captured_at'])
        added.append(row)
    return list(history) + added, added


def audit(history, as_of, target_day=None, finals=None, teams=None):
    """Per-team last included game date vs latest known final before as_of."""
    as_of = _utc(as_of)
    finals = known_finals(as_of) if finals is None else finals
    cutoff = target_day or as_of.astimezone(PT).date().isoformat()
    have = _ids(history)
    last_inc, last_known, missing = {}, {}, {}
    for r in history:
        if r['date'] < cutoff:
            for s in ('home', 'away'):
                last_inc[r[s]] = max(last_inc.get(r[s], ''), r['date'])
    for gid, f in finals.items():
        if f['start_day'] >= cutoff:
            continue
        for s in ('home', 'away'):
            last_known[f[s]] = max(last_known.get(f[s], ''), f['start_day'])
            if gid not in have:
                missing.setdefault(f[s], []).append(gid)
    teams = sorted(teams or set(last_inc) | set(last_known))
    rows = [dict(team=t, last_included=last_inc.get(t), latest_known_final=last_known.get(t),
                 missing_known_finals=sorted(missing.get(t, [])),
                 stale=bool(missing.get(t)) or (last_known.get(t) or '') > (last_inc.get(t) or ''))
            for t in teams]
    return dict(as_of=as_of.isoformat(), target_day=cutoff, finals_known=len(finals),
                stale_teams=[r['team'] for r in rows if r['stale']], teams=rows,
                note='Absence of a known gap is not proof of completeness; it only covers finals the recorder/box cache captured before as_of.')


def require_fresh(history, as_of, **kw):
    rep = audit(history, as_of, **kw)
    if rep['stale_teams']:
        worst = [r for r in rep['teams'] if r['stale']]
        msg = '; '.join(f"{r['team']} last={r['last_included']} known={r['latest_known_final']} missing={len(r['missing_known_finals'])}" for r in worst[:8])
        raise StaleHistoryError(f"stale NBA team history as of {rep['as_of']}: {len(worst)} teams: {msg}")
    return rep


def fresh_nba_history(as_of, target_day=None, snapshot=SNAPSHOT):
    """Snapshot NBA history refreshed to as_of, then checked. Raises if still stale."""
    base = json.loads(Path(snapshot).read_text())['nba']
    day = target_day or _utc(as_of).astimezone(PT).date().isoformat()
    finals = known_finals(as_of)
    hist, added = refresh([r for r in base if r['date'] < day], as_of, finals)
    hist = [r for r in hist if r['date'] < day]
    rep = require_fresh(hist, as_of, target_day=day, finals=finals)
    return hist, dict(rep, appended=len(added), appended_without_rates=sum(not r['rates_from_box'] for r in added))


def main(argv=None):
    ap = argparse.ArgumentParser(description='Loud NBA team-history freshness check (read-only).')
    ap.add_argument('--as-of', default=datetime.now(timezone.utc).isoformat())
    ap.add_argument('--target-day', default=None)
    ap.add_argument('--raw-snapshot', action='store_true', help='audit the unrefreshed snapshot (expect FAIL)')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    day = a.target_day or _utc(a.as_of).astimezone(PT).date().isoformat()
    try:
        if a.raw_snapshot:
            base = [r for r in json.loads(SNAPSHOT.read_text())['nba'] if r['date'] < day]
            rep = require_fresh(base, a.as_of, target_day=day)
        else:
            _, rep = fresh_nba_history(a.as_of, day)
        print(json.dumps(rep, indent=1) if a.json else
              f"FRESH: {len(rep['teams'])} teams current as of {rep['as_of']} for {day}; appended {rep.get('appended', 0)} finals "
              f"({rep.get('appended_without_rates', 0)} without box rates)")
        return 0
    except StaleHistoryError as ex:
        print('STALE: ' + str(ex), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
