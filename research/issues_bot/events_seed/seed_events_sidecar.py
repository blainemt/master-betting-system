"""Seed the app's `events` rows for one PT slate day into a SIDECAR (never master.db).

Replicates app.refresh() (app.py ~175-203): same ESPN scoreboard URL, same field mapping, same
event ids (ESPN event id). Differences, by design:
  * app.fetch() writes a receipts row into master.db; here the raw body is saved under
    research/issues_bot/events_seed/espn_raw/ and its sha256 recorded in the sidecar instead.
  * rows go to a sidecar SQLite file with the exact master.db `events` schema, plus a JSON copy.
  * master.db is opened read-only, only to report which ids it already has.
ESPN scoreboard dates are US/Eastern dates, so a late PT game can sit on the next ESPN date;
both the PT day and the next ESPN date are fetched and rows are kept when their start is on the
PT slate day.

Usage: python3 seed_events_sidecar.py --day 2026-12-10 [--leagues nba,nhl]
"""
import argparse, hashlib, json, os, sqlite3, sys, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PT = ZoneInfo('America/Los_Angeles')
LEAGUES = {"mlb": "baseball/mlb", "nfl": "football/nfl", "nba": "basketball/nba", "nhl": "hockey/nhl"}
MASTER = ROOT / 'data' / 'master.db'
COLS = ['event_id', 'league', 'start_utc', 'home', 'away', 'status', 'completed', 'home_score',
        'away_score', 'updated_at', 'home_abbr', 'away_abbr', 'home_logo', 'away_logo', 'state']


def master_events_schema():
    c = sqlite3.connect(MASTER.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        return c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='events'").fetchone()[0]
    finally:
        c.close()


def master_ids(ids):
    if not ids:
        return set()
    c = sqlite3.connect(MASTER.resolve().as_uri() + '?mode=ro', uri=True)
    try:
        q = ','.join('?' * len(ids))
        return {r[0] for r in c.execute(f'SELECT event_id FROM events WHERE event_id IN ({q})', list(ids))}
    finally:
        c.close()


def fetch_scoreboard(lg, espn_day, stamp):
    url = f"https://site.api.espn.com/apis/site/v2/sports/{LEAGUES[lg]}/scoreboard?dates={espn_day:%Y%m%d}"
    req = urllib.request.Request(url, headers={"User-Agent": "master-betting/0.1"})
    raw = urllib.request.urlopen(req, timeout=30).read()
    now = datetime.now(timezone.utc).isoformat()
    out = HERE / 'espn_raw' / f'espn_{lg}_{espn_day:%Y%m%d}_{stamp}.json'
    out.write_bytes(raw)
    return json.loads(raw), url, now, hashlib.sha256(raw).hexdigest(), str(out.relative_to(ROOT))


def rows_from(lg, data, now):
    """Exact copy of the events mapping in app.refresh()."""
    rows = []
    for e in data.get("events", []):
        comp = e["competitions"][0]; teams = {t["homeAway"]: t for t in comp["competitors"]}
        h, a = teams["home"], teams["away"]; st = comp["status"]["type"]
        start = datetime.fromisoformat(e["date"].replace("Z", "+00:00")).isoformat()
        sc = lambda t: int(t["score"]) if t.get("score") not in (None, "") and st["state"] != "pre" else None
        rows.append(dict(zip(COLS, (
            e["id"], lg, start, h["team"]["displayName"], a["team"]["displayName"], st["shortDetail"],
            int(st["completed"]), sc(h), sc(a), now, h["team"].get("abbreviation"), a["team"].get("abbreviation"),
            h["team"].get("logo"), a["team"].get("logo"), st.get("state")))))
    return rows


def pt_day(start_utc):
    return datetime.fromisoformat(start_utc).astimezone(PT).date().isoformat()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--day', required=True, help='PT slate day YYYY-MM-DD')
    ap.add_argument('--leagues', default='nba,nhl')
    ap.add_argument('--out-json', default=None)
    ap.add_argument('--out-sqlite', default=None)
    a = ap.parse_args()
    day = datetime.fromisoformat(a.day).date()
    leagues = [x.strip() for x in a.leagues.split(',') if x.strip()]
    out_json = Path(a.out_json) if a.out_json else ROOT / 'data' / f'events_seed_{day}.json'
    out_sqlite = Path(a.out_sqlite) if a.out_sqlite else HERE / f'events_seed_{day}.sqlite'
    for p in (out_json, out_sqlite):
        if p.exists():
            sys.exit(f'refuse overwrite {p}')
    stamp = datetime.now(PT).strftime('%Y%m%dT%H%M%S')
    schema = master_events_schema()
    all_rows, sources, counts = [], [], {}
    for lg in leagues:
        seen = {}
        espn_total = {}
        for espn_day in (day, day + timedelta(days=1)):
            data, url, now, sha, path = fetch_scoreboard(lg, espn_day, stamp)
            sources.append(dict(league=lg, espn_date=f'{espn_day:%Y%m%d}', url=url, fetched_at=now,
                                sha256=sha, raw_file=path, events_in_response=len(data.get('events', []))))
            for r in rows_from(lg, data, now):
                if pt_day(r['start_utc']) == day.isoformat():
                    seen.setdefault(r['event_id'], r)
        rows = sorted(seen.values(), key=lambda r: (r['start_utc'], r['event_id']))
        present = master_ids([r['event_id'] for r in rows])
        counts[lg] = dict(sidecar=len(rows), espn_pt_day=len(rows), in_master_db=len(present),
                          espn_response_counts={s['espn_date']: s['events_in_response'] for s in sources if s['league'] == lg})
        all_rows.extend(rows)

    tmp = out_sqlite.with_suffix('.sqlite.tmp')
    c = sqlite3.connect(tmp)
    c.execute(schema)
    c.execute('CREATE TABLE seed_sources(league TEXT, espn_date TEXT, url TEXT, fetched_at TEXT, sha256 TEXT, raw_file TEXT, events_in_response INTEGER)')
    c.executemany(f"INSERT INTO events({','.join(COLS)}) VALUES({','.join('?' * len(COLS))})",
                  [tuple(r[k] for k in COLS) for r in all_rows])
    c.executemany('INSERT INTO seed_sources VALUES(?,?,?,?,?,?,?)',
                  [tuple(s[k] for k in ('league', 'espn_date', 'url', 'fetched_at', 'sha256', 'raw_file', 'events_in_response')) for s in sources])
    c.commit()
    assert c.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    side_schema = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='events'").fetchone()[0]
    c.close()
    os.replace(tmp, out_sqlite)

    doc = dict(kind='events_seed_sidecar', slate_day_pt=day.isoformat(),
               generated_at_pt=datetime.now(PT).isoformat(timespec='seconds'), by='Issues Bot',
               method='app.refresh() events mapping (app.py ~189-203) run out of process; no write to master.db',
               events_schema=side_schema, schema_matches_master=side_schema == schema,
               sqlite_sidecar=str(out_sqlite.relative_to(ROOT)), counts=counts, sources=sources, events=all_rows)
    tmpj = out_json.with_suffix('.json.tmp')
    tmpj.write_text(json.dumps(doc, indent=2))
    os.replace(tmpj, out_json)
    print(json.dumps(dict(json=str(out_json), sqlite=str(out_sqlite), counts=counts,
                          schema_matches_master=side_schema == schema), indent=2))


if __name__ == '__main__':
    main()
