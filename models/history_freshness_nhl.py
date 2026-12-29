"""Point-in-time NHL team-history refresh + loud staleness check (2026-11-10).

The NHL game-line forecast uses only teams, dates and final scores (goals for/against;
pace fixed at 1), so a refresh needs no box rates. Evidence that a final was known
before as_of, strongest first:
  1. first completed ESPN NHL scoreboard receipt in the append-only recorder
     (data/snapshots.db raw_blob, fetched_at);
  2. master.db `events` row with completed=1 whose updated_at <= as_of (proxy: updated_at
     is the LAST update, so it can only be later than true completion -> conservative).
Verified 2026-11-10: recorder finals match snapshot rows on all 51 overlapping gids after
ESPN alias mapping (LA/NJ/SJ/TB), master.db on all 70 overlapping gids (scores incl. OT/SO).

Completeness check: a game whose identity (master.db events) started > PENDING_H hours
before as_of but has no known final counts as an unresolved gap and makes the team stale.
Read-only; no network.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from models.history_freshness import PT, ROOT, SNAPSHOT, StaleHistoryError, _utc, pt_day, recorder_finals as _nba_rec

RECORDER = ROOT / 'data/snapshots.db'
MASTER = ROOT / 'data/master.db'
ALIASES = {'LA': 'LAK', 'NJ': 'NJD', 'SJ': 'SJS', 'TB': 'TBL'}
PENDING_H = 6.0


def canon(a):
    return ALIASES.get(str(a), str(a))


def _season(day):
    return int(day[:4]) - (int(day[5:7]) < 7)


def recorder_finals(as_of, db=RECORDER, since='2026-10-01'):
    import zlib
    as_of = _utc(as_of)
    out = {}
    if not Path(db).exists():
        return out
    con = sqlite3.connect(Path(db).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        for rid, body, fetched in con.execute(
                "SELECT id, body, fetched_at FROM raw_blob WHERE league='nhl' AND source='ESPN scoreboard' "
                "AND fetched_at>=? AND fetched_at<=? ORDER BY fetched_at, id", (since, as_of.isoformat())):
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
                out[gid] = dict(gid=gid, start_utc=e['date'], home=canon(t['home']['team']['abbreviation']),
                                away=canon(t['away']['team']['abbreviation']),
                                home_score=float(t['home']['score']), away_score=float(t['away']['score']),
                                known_at=_utc(fetched).isoformat(), evidence=f'recorder raw_blob id {rid}')
    finally:
        con.close()
    return out


def master_events(db=MASTER, since='2026-10-01'):
    if not Path(db).exists():
        return []
    con = sqlite3.connect(Path(db).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        return con.execute("SELECT event_id, start_utc, home_abbr, away_abbr, completed, home_score, away_score, updated_at "
                           "FROM events WHERE league='nhl' AND start_utc>=?", (since,)).fetchall()
    finally:
        con.close()


def known_finals(as_of, events=None, rec=None):
    as_of = _utc(as_of)
    out = {g: dict(f, start_day=pt_day(f['start_utc'])) for g, f in (recorder_finals(as_of) if rec is None else rec).items()
           if _utc(f['start_utc']) < as_of}
    for gid, start, h, a, done, hs, as_, upd in (master_events() if events is None else events):
        gid = str(gid)
        if gid in out or not done or hs is None or as_ is None or not upd or _utc(upd) > as_of or _utc(start) >= as_of:
            continue
        out[gid] = dict(gid=gid, start_utc=start, start_day=pt_day(start), home=canon(h), away=canon(a),
                        home_score=float(hs), away_score=float(as_), known_at=_utc(upd).isoformat(),
                        evidence='master.db events updated_at (proxy)')
    return out


def pending(as_of, finals, events=None):
    """Scheduled games started > PENDING_H before as_of with no known final (unresolved gaps)."""
    as_of = _utc(as_of)
    out = {}
    for gid, start, h, a, *_ in (master_events() if events is None else events):
        gid = str(gid)
        if gid not in finals and _utc(start) < as_of - timedelta(hours=PENDING_H):
            out[gid] = dict(gid=gid, start_utc=start, start_day=pt_day(start), home=canon(h), away=canon(a))
    return out


def _ids(history):
    s = set()
    for r in history:
        s.add(str(r['gid']))
        s.update(str(x) for x in r.get('id_aliases', []) or [])
    return s


def refresh(history, as_of, finals):
    have = _ids(history)
    phys = {(r['date'], r['home'], r['away']) for r in history}
    added = []
    for gid, f in sorted(finals.items(), key=lambda kv: (kv[1]['start_utc'], kv[0])):
        if gid in have or (f['start_day'], f['home'], f['away']) in phys:
            continue
        day = f['start_day']
        added.append(dict(sport='nhl', gid=gid, date=day, season=_season(day), home=f['home'], away=f['away'],
                          home_score=f['home_score'], away_score=f['away_score'], start_utc=f['start_utc'],
                          id_aliases=[gid], source='history_freshness_nhl refresh: ' + f['evidence'], known_at=f['known_at']))
    return list(history) + added, added


def audit(history, as_of, target_day, finals, gaps=None):
    have = _ids(history)
    last_inc, last_known, missing = {}, {}, {}
    for r in history:
        if r['date'] < target_day:
            for s in ('home', 'away'):
                last_inc[r[s]] = max(last_inc.get(r[s], ''), r['date'])
    for src in (finals, gaps or {}):
        for gid, f in src.items():
            if f['start_day'] >= target_day:
                continue
            for s in ('home', 'away'):
                last_known[f[s]] = max(last_known.get(f[s], ''), f['start_day'])
                if gid not in have:
                    missing.setdefault(f[s], []).append(gid)
    teams = sorted(set(last_inc) | set(last_known))
    rows = [dict(team=t, last_included=last_inc.get(t), latest_known=last_known.get(t),
                 missing=sorted(missing.get(t, [])), stale=bool(missing.get(t))) for t in teams]
    return dict(as_of=_utc(as_of).isoformat(), target_day=target_day, finals_known=len(finals),
                unresolved_gaps=sorted(gaps or {}), stale_teams=[r['team'] for r in rows if r['stale']], teams=rows)


def fresh_nhl_history(as_of, target_day=None, snapshot=SNAPSHOT):
    as_of = _utc(as_of)
    day = target_day or as_of.astimezone(PT).date().isoformat()
    base = [r for r in json.loads(Path(snapshot).read_text())['nhl'] if r['date'] < day]
    events = master_events()
    finals = known_finals(as_of, events)
    gaps = {g: v for g, v in pending(as_of, finals, events).items() if g not in _ids(base)}
    hist, added = refresh(base, as_of, finals)
    hist = [r for r in hist if r['date'] < day]
    rep = audit(hist, as_of, day, finals, gaps)
    if rep['stale_teams']:
        bad = [r for r in rep['teams'] if r['stale']]
        raise StaleHistoryError(f"stale NHL team history as of {rep['as_of']}: {len(bad)} teams: " +
                                '; '.join(f"{r['team']} last={r['last_included']} missing={len(r['missing'])}" for r in bad[:8]))
    return hist, dict(rep, appended=len(added))


def main(argv=None):
    ap = argparse.ArgumentParser(description='Loud NHL team-history freshness check (read-only).')
    ap.add_argument('--as-of', default=datetime.now(timezone.utc).isoformat())
    ap.add_argument('--target-day', default=None)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    try:
        _, rep = fresh_nhl_history(a.as_of, a.target_day)
        print(json.dumps(rep, indent=1) if a.json else
              f"FRESH: {len(rep['teams'])} NHL teams current as of {rep['as_of']} for {rep['target_day']}; appended {rep['appended']} finals")
        return 0
    except StaleHistoryError as ex:
        print('STALE: ' + str(ex), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
