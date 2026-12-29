"""Polite, resumable fetch of NHL play-by-play, shift charts (free NHL API) and ESPN NHL closing odds.
Stores gzip JSON under data/raw/nhl_pbp, nhl_shifts, nhl_espn. ~2.5 req/s total, backoff on 429/5xx.
Usage: python3 -m models.nhl_r2.fetch [--limit N]"""
import glob, gzip, json, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'raw')
UA = {'User-Agent': 'master-betting-research/0.2 (personal analytics; polite)'}
GAP = 0.4
_last = [0.0]

def get(url, tries=5):
    for k in range(tries):
        wait = _last[0] + GAP - time.time()
        if wait > 0: time.sleep(wait)
        _last[0] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(min(120, 5 * 2 ** k) if e.code in (429, 500, 502, 503, 504) else 2)
        except Exception:
            time.sleep(3 * (k + 1))
    return None

def save(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with gzip.open(tmp, 'wt') as f: json.dump(obj, f)
    os.replace(tmp, path)

def game_ids():
    ids = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(ROOT, 'nhl_v2/box/*.json')) + glob.glob(os.path.join(ROOT, 'nhl_box/*.json'))}
    return sorted(i for i in ids if i[4:6] == '02')

def pbp(gid):
    fp = os.path.join(ROOT, 'nhl_pbp', gid + '.json.gz')
    if os.path.exists(fp): return 'cached'
    d = get(f'https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play')
    if not d or d.get('gameState') not in ('OFF', 'FINAL'): return 'skip'
    keep = {k: d.get(k) for k in ('id', 'season', 'gameDate', 'venue', 'startTimeUTC', 'awayTeam', 'homeTeam', 'gameState', 'rosterSpots')}
    keep['plays'] = [{k: p.get(k) for k in ('eventId', 'periodDescriptor', 'timeInPeriod', 'situationCode', 'typeDescKey', 'details', 'sortOrder', 'homeTeamDefendingSide')} for p in d.get('plays', [])]
    save(fp, keep); return 'ok'

def shifts(gid):
    fp = os.path.join(ROOT, 'nhl_shifts', gid + '.json.gz')
    if os.path.exists(fp): return 'cached'
    d = get(f'https://api.nhle.com/stats/rest/en/shiftcharts?cayenneExp=gameId={gid}')
    if not d or not d.get('data'): return 'skip'
    save(fp, [{k: r.get(k) for k in ('playerId', 'teamId', 'teamAbbrev', 'period', 'startTime', 'endTime', 'duration', 'typeCode', 'detailCode')} for r in d['data']]); return 'ok'

def espn_dates():
    days = set()
    for p in glob.glob(os.path.join(ROOT, 'nhl_pbp', '*.json.gz')):
        with gzip.open(p, 'rt') as f: d = json.load(f)
        t = datetime.fromisoformat(d['startTimeUTC'].replace('Z', '+00:00')) - timedelta(hours=8)
        days.add(t.strftime('%Y%m%d'))
    return sorted(days)

def espn(day):
    fp = os.path.join(ROOT, 'nhl_espn', day + '.json.gz')
    if os.path.exists(fp): return 'cached'
    sb = get(f'https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={day}&limit=50')
    if sb is None: return 'skip'
    out = []
    for e in sb.get('events', []):
        c = e['competitions'][0]
        teams = {t['homeAway']: {'name': t['team'].get('displayName'), 'abbr': t['team'].get('abbreviation')} for t in c['competitors']}
        odds = get(f"https://sports.core.api.espn.com/v2/sports/hockey/leagues/nhl/events/{e['id']}/competitions/{e['id']}/odds")
        out.append({'id': e['id'], 'date': e['date'], 'teams': teams, 'odds': (odds or {}).get('items', [])})
    save(fp, {'day': day, 'fetched_at': datetime.now(timezone.utc).isoformat(), 'events': out}); return 'ok'

if __name__ == '__main__':
    limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else None
    ids = game_ids()[:limit]
    from collections import Counter
    c = Counter()
    for i, gid in enumerate(ids):
        c['pbp_' + pbp(gid)] += 1; c['sh_' + shifts(gid)] += 1
        if i % 200 == 0: print(i, len(ids), dict(c), flush=True)
    for day in espn_dates(): c['espn_' + espn(day)] += 1
    print('done', dict(c), flush=True)
