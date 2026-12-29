"""Cached public ESPN ingestion. Six workers maximum; no historical injury inference."""
import concurrent.futures as cf
import datetime as dt
import json
import re
from zoneinfo import ZoneInfo
from pathlib import Path
import time
import urllib.request
ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / 'data/raw/nba_v2'
BASE = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/'

def cached(url, path):
    path = Path(path)
    if path.exists():
        return json.loads(path.read_text())
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'nba-prop-research/2.0'})
            with urllib.request.urlopen(req, timeout=35) as response:
                obj = json.load(response)
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix('.tmp')
            temp.write_text(json.dumps(obj)); temp.replace(path)
            return obj
        except Exception:
            if attempt == 2: raise
            time.sleep(1 + attempt)

PT = ZoneInfo('America/Los_Angeles')


def effective_status(row):
    """Use explicit next-game availability to correct ESPN's last-game Out."""
    status = row.get('status') or 'Unknown'
    if status.strip().lower() != 'out':
        return status
    comment = (row.get('shortComment') or '').lower()
    # Explicit exclusions take precedence over incidental positive wording.
    if re.search(r'\bout for\b|\bruled out\b|\bwill not play\b|\bwon.t play\b|season[- ]ending', comment):
        return 'Out'
    if re.search(r'\b(probable|questionable|cleared|available)\b|\bwill play\b|\bexpected to play\b', comment):
        return 'Questionable'
    return 'Out'


def fetch_injuries_fresh(day, events, now=None, max_age=dt.timedelta(minutes=90)):
    """Return (ESPN payload, source filename, fetch time); preserve the dated audit file.

    Near any upcoming tip, require a snapshot fetched within max_age before
    every tip whose freshness window has opened. Missing or future-dated
    snapshots are never trusted; retain the existing three-hour age check.
    """
    now = now or dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        raise ValueError('now must be timezone-aware')
    tips = [dt.datetime.fromisoformat(e['date'].replace('Z', '+00:00')) for e in events]
    if not tips:
        raise ValueError('Cannot determine injury freshness without slate tip times')
    upcoming = [tip for tip in tips if tip >= now]
    tip = min(upcoming or tips)
    directory = RAW / 'injuries'
    dated = directory / (day + '.json')
    snapshots = []
    if directory.exists():
        # Only inspect this slate's timestamped files, not other data directories.
        for path in directory.glob(day + '_T[0-9][0-9][0-9][0-9].json'):
            try:
                stamp = dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc)
                if stamp <= now:
                    snapshots.append((stamp, path))
            except ValueError:
                continue
    if snapshots:
        stamp, source = max(snapshots, key=lambda pair: pair[0].timestamp())
    elif dated.exists():
        source = dated
        stamp = dt.datetime.fromtimestamp(dated.stat().st_mtime, dt.timezone.utc)
    else:
        stamp, source = None, None
    stale = stamp is None or stamp > now
    if not stale and now >= tip - dt.timedelta(hours=3):
        stale = now - stamp > max_age
    if not stale:
        open_tips = [t for t in upcoming if now >= t - max_age]
        stale = any(stamp < t - max_age for t in open_tips)
    if not stale:
        return json.loads(source.read_text()), source.name, stamp.isoformat()
    # Use cached's existing HTTP retry behavior on a new, timestamped path.
    directory.mkdir(parents=True, exist_ok=True)
    source = directory / (day + '_T' + now.astimezone(PT).strftime('%H%M') + '.json')
    if source.exists():
        raise RuntimeError('Cannot safely replace an existing injury snapshot: ' + str(source))
    obj = cached(BASE + 'injuries', source)
    import os
    os.utime(source, (now.timestamp(), now.timestamp()))
    if not dated.exists():
        # Exclusive creation keeps any concurrently created audit copy intact.
        try:
            with dated.open('x') as file:
                json.dump(obj, file)
        except FileExistsError:
            pass
    return obj, source.name, now.isoformat()

def scoreboard(day):
    return cached(BASE + 'scoreboard?dates=' + day.replace('-', '') + '&limit=100', RAW / 'scoreboard' / (day + '.json'))

def regular_events(sb):
    return [e for e in sb.get('events', []) if e.get('season', {}).get('type') == 2]

def fetch_game(event):
    gid = event['id']; path = RAW / 'box' / (gid + '.json')
    if path.exists(): return 'cached'
    # Existing 2025-26 boxscores are immutable; schedule metadata is joined separately.
    if (ROOT / 'data/raw/nba_box' / (gid + '.json')).exists(): return 'existing'
    obj = cached(BASE + 'summary?event=' + gid, RAW / 'summary' / (gid + '.json'))
    if not obj.get('boxscore', {}).get('players'): raise ValueError('Missing boxscore ' + gid)
    out = {'id': gid, 'date': event['date'], 'players': obj['boxscore']['players'],
           'teams': obj['boxscore'].get('teams', []), 'header': obj.get('header', {}),
           'season_type': 2}
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(out))
    return 'downloaded'

def fetch_range(start, end):
    days = []; d = dt.date.fromisoformat(start)
    while d <= dt.date.fromisoformat(end): days.append(d.isoformat()); d += dt.timedelta(days=1)
    errors = []; events = []
    def day_job(day):
        try: return regular_events(scoreboard(day))
        except Exception as ex: errors.append((day, str(ex))); return []
    with cf.ThreadPoolExecutor(6) as pool:
        for es in pool.map(day_job, days): events.extend(es)
    completed = [e for e in events if e['competitions'][0]['status']['type'].get('completed')]
    def job(e):
        try: return fetch_game(e)
        except Exception as ex: errors.append((e['id'], str(ex))); return 'error'
    with cf.ThreadPoolExecutor(6) as pool: statuses = list(pool.map(job, completed))
    result = {'start': start, 'end': end, 'regular_games': len(events), 'completed': len(completed),
              'statuses': {s: statuses.count(s) for s in set(statuses)}, 'errors': errors}
    print(json.dumps(result), flush=True)
    if errors: raise RuntimeError('Incomplete ESPN fetch; rerun to retry cached failures')
    return result

if __name__ == '__main__':
    reports = [fetch_range('2023-10-24', '2024-04-14'), fetch_range('2024-10-22', '2025-04-13'),
               fetch_range('2025-10-21', '2026-04-12')]
    (RAW / 'fetch_report.json').write_text(json.dumps(reports, indent=2))
