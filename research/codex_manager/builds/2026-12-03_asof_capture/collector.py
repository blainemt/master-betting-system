#!/usr/bin/env python3
"""Paper-only, forward ESPN as-of feature capture. No wagering or message APIs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import fcntl
import glob
import gzip
import json
import os
from pathlib import Path
import sys
import threading
import time
import urllib.request
import urllib.parse
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ARCHIVE = ROOT / 'research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_16/public_snapshot/summary'
DATA = HERE / 'data'
UTC = dt.timezone.utc
PT = ZoneInfo('America/Los_Angeles')
BASE = 'https://site.api.espn.com/apis/site/v2/sports/basketball'
WEB = 'https://site.web.api.espn.com/apis/common/v3/sports/basketball'
LEAGUES = ('nba', 'mens-college-basketball')
_last_request = 0.0
_request_lock = threading.Lock()


def now():
    return dt.datetime.now(UTC)


def stamp(x):
    d = dt.datetime.fromisoformat(str(x).replace('Z', '+00:00'))
    if d.tzinfo is None:
        raise ValueError('timezone required')
    return d.astimezone(UTC)


def iso(x):
    return x.astimezone(UTC).isoformat().replace('+00:00', 'Z')


def get(url):
    global _last_request
    with _request_lock:
        delay = 0.35 - (time.monotonic() - _last_request)
        if delay > 0:
            time.sleep(delay)
        _last_request = time.monotonic()
    req = urllib.request.Request(url, headers={'User-Agent': 'asof-research-collector/1.0 (paper-only; public data)', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=8) as response:
        if response.status != 200:
            raise ValueError('HTTP ' + str(response.status))
        return json.load(response)


def scoreboard(league, day):
    extra = '&groups=50' if league != 'nba' else ''
    url = f'{BASE}/{league}/scoreboard?dates={day:%Y%m%d}&limit=1000{extra}'
    payload = get(url)
    events = []
    for e in payload.get('events', []):
        try:
            comp = e['competitions'][0]
            tip = stamp(e['date'])
            # ESPN's date filter sometimes returns events outside the PT slate.
            if tip.astimezone(PT).date() != day or comp['status']['type'].get('name') in ('STATUS_CANCELED', 'STATUS_POSTPONED'):
                continue
            teams = [{'id': str(c['team']['id']), 'name': c['team']['displayName']} for c in comp['competitors']]
            if len(teams) == 2:
                events.append({'id': str(e['id']), 'tip': iso(tip), 'teams': teams})
        except (KeyError, ValueError, IndexError):
            continue
    return url, sorted(events, key=lambda e: e['tip'])


def slot_for(current, first_tip, has_boot):
    remaining = (first_tip - current).total_seconds()
    if remaining <= 0:
        return None
    if remaining <= 45 * 60:
        return 't45m'
    if remaining <= 3 * 3600:
        return 't3h'
    return None if has_boot else 'bootstrap'


def num(s):
    try:
        s = str(s)
        if ':' in s:
            a, b = s.split(':', 1)
            return int(a) + int(b) / 60
        return float(s)
    except (ValueError, TypeError):
        return None


def rolling(log, asof, older_log=None):
    """Only dated prior games with a score and numerical stat lines; no game results emitted."""
    labels = log.get('labels', [])
    required = ['MIN', 'PTS', 'REB', 'AST', '3PT']
    if not all(k in labels for k in required):
        return []
    found = {}
    for payload in (log, older_log or {}):
      for season in payload.get('seasonTypes', []):
        for cat in season.get('categories', []):
            if 'regular season' not in (season.get('displayName', '') + ' ' + cat.get('displayName', '')).lower():
                continue
            for entry in cat.get('events', []):
                event = payload.get('events', {}).get(str(entry.get('eventId')), {})
                try:
                    played = stamp(event['gameDate'])
                    # A scheduled game time alone is not proof of completion.
                    if played >= asof or not event.get('score') or not event.get('gameResult'):
                        continue
                    line = entry['stats']
                    vals = {k: num(line[labels.index(k)].split('-')[0] if k == '3PT' else line[labels.index(k)]) for k in required}
                    if all(v is not None for v in vals.values()):
                        found[str(entry['eventId'])] = (played, vals)
                except (KeyError, ValueError, IndexError, TypeError):
                    continue
    games = sorted(found.values(), key=lambda x: x[0], reverse=True)
    result = []
    for window in (5, 10, 30):
        selected = games[:window]
        sums = {k: sum(v[k] for _, v in selected) / len(selected) for k in required} if selected else None
        result.append({'window': window, 'games_available': len(selected), 'complete_window': len(selected) == window,
                       'averages': sums, 'latest_game_at': iso(selected[0][0]) if selected else None})
    return result


def historical_games(asof, season_year, extra_records=(), include_archive=True):
    """Existing NBA capture is observed now, never assigned to an earlier decision."""
    games = []
    def records():
        for path in glob.iglob(str(ARCHIVE / '*.json.gz')) if include_archive else ():
            try:
                with gzip.open(path, 'rt') as f:
                    yield json.load(f)
            except (OSError, ValueError):
                continue
        yield from extra_records
    seen = set()
    for record in records():
        try:
            if stamp(record['known_at']) > asof:
                continue
            p = record['payload']; h = p['header']; c = h['competitions'][0]
            if h['season']['year'] not in (season_year, season_year - 1) or not c['status']['type']['completed'] or stamp(c['date']) >= asof or str(h['id']) in seen:
                continue
            seen.add(str(h['id']))
            teams = c['competitors']
            if len(teams) != 2:
                continue
            score = {str(t['id']): int(t['score']) for t in teams}
            players = {}
            for group in p.get('boxscore', {}).get('players', []):
                tid = str(group['team']['id']); players[tid] = []
                for section in group.get('statistics', []):
                    labels = section.get('labels', [])
                    for a in section.get('athletes', []):
                        line = a.get('stats', [])
                        if a.get('didNotPlay') or len(line) < len(labels):
                            continue
                        vals = dict(zip(labels, line)); athlete = a.get('athlete', {})
                        values = {k: num(vals.get(k, '').split('-')[0] if k == '3PT' else vals.get(k)) for k in ('MIN', 'PTS', 'REB', 'AST', '3PT')}
                        if all(v is not None for v in values.values()):
                            players[tid].append({'id': str(athlete.get('id')), 'position': athlete.get('position', {}).get('abbreviation'), 'starter': bool(a.get('starter')), 'values': values})
            teamstats = {}
            for group in p.get('boxscore', {}).get('teams', []):
                teamstats[str(group['team']['id'])] = {v.get('name'): v.get('displayValue') for v in group.get('statistics', [])}
            games.append({'id':str(h['id']), 'season_year':h['season']['year'], 'date': stamp(c['date']), 'score': score, 'players': players, 'teamstats': teamstats, 'url': record['url']})
        except (OSError, ValueError, KeyError, TypeError, IndexError, json.JSONDecodeError):
            continue
    return sorted(games, key=lambda g: g['date'], reverse=True)


def possessions(stats):
    try:
        fga = float(stats['fieldGoalsMade-fieldGoalsAttempted'].split('-')[1])
        fta = float(stats['freeThrowsMade-freeThrowsAttempted'].split('-')[1])
        return fga + .44 * fta - float(stats['offensiveRebounds']) + float(stats['turnovers'])
    except (ValueError, KeyError, IndexError, TypeError):
        try:
            return float(stats['fieldGoalsMade-fieldGoalsAttempted'].split('-')[1]) + .44 * float(stats['freeThrowsMade-freeThrowsAttempted'].split('-')[1]) - float(stats['offensiveRebounds']) + float(stats['turnovers'])
        except (ValueError, KeyError, IndexError, TypeError):
            return None


def historical_features(games, team_id, season_year=None):
    matching = [g for g in games if team_id in g['score']]
    close = [g for g in matching if abs(list(g['score'].values())[0] - list(g['score'].values())[1]) <= 5]
    starts = defaultdict(list)
    for g in close[:20]:
        for p in g['players'].get(team_id, []):
            if p['starter']:
                starts[p['id']].append(p['values']['MIN'])
    rotations = [{'player_id': k, 'starts_observed': len(v), 'mean_minutes': sum(v)/len(v)} for k,v in starts.items()]
    allowed = []
    for window in (10, 30):
        gs = matching[:window]; positions = defaultdict(lambda: defaultdict(float)); counts = Counter()
        for g in gs:
            opponent = next((k for k in g['score'] if k != team_id), None)
            seen = set()
            for p in g['players'].get(opponent, []):
                pos = p['position']
                if not pos:
                    continue
                seen.add(pos)
                for k, v in p['values'].items():
                    positions[pos][k] += v
            counts.update(seen)
        for pos, sums in positions.items():
            allowed.append({'window':window, 'games_available':len(gs), 'complete_window':len(gs)==window, 'position':pos,
                            'games_with_position':counts[pos], 'per_game':{k:v/counts[pos] for k,v in sums.items()}})
    ratings = []
    for g in matching:
        if season_year is not None and g['season_year'] != season_year:
            continue
        other = next((k for k in g['score'] if k != team_id), None)
        a = possessions(g['teamstats'].get(team_id, {})); b = possessions(g['teamstats'].get(other, {}))
        if a and b:
            poss = (a+b)/2
            ratings.append((poss, g['score'][team_id], g['score'][other]))
    return matching, close, rotations, allowed, ratings


class Writer:
    def __init__(self, path, sport, day, slot, first_tip):
        self.path, self.sport, self.day, self.slot, self.first_tip = path, sport, str(day), slot, first_tip
        self.keys = set()
        self.lock = threading.Lock()
        if path.exists():
            with path.open() as f:
                for line in f:
                    try: self.keys.add(json.loads(line)['key'])
                    except (ValueError, KeyError): continue
    def emit(self, key, kind, source_url, data):
        with self.lock:
            if key in self.keys:
                return False
            known = now()
            if known >= self.first_tip:
                raise TimeoutError('first tip reached; refusing all subsequent rows')
            if not source_url or not source_url.startswith('https://'):
                raise ValueError('source URL required')
            row = {**data, 'key': key, 'kind': kind, 'sport': self.sport, 'slate_date_pt': self.day, 'capture_slot': self.slot,
                   'known_at': iso(known), 'first_tip': iso(self.first_tip), 'source_url': source_url}
            with self.path.open('a') as f:
                f.write(json.dumps(row, separators=(',', ':'), allow_nan=False) + '\n'); f.flush(); os.fsync(f.fileno())
            self.keys.add(key)
            return True


def tenure_source(team_name, coach_name):
    """Match both identities, then read only a current P286 start qualifier."""
    urls = []
    ids = []
    for name in (team_name, coach_name):
        query = urllib.parse.urlencode({'action':'wbsearchentities', 'search':name, 'language':'en', 'format':'json', 'limit':10})
        url = 'https://www.wikidata.org/w/api.php?' + query
        urls.append(url)
        matches = [x for x in get(url).get('search', []) if x.get('label','').casefold() == name.casefold() and 'basketball' in x.get('description','').lower()]
        if len(matches) != 1:
            raise ValueError('no unique basketball entity matching ' + name)
        ids.append(matches[0]['id'])
    entity_url = f'https://www.wikidata.org/wiki/Special:EntityData/{ids[0]}.json'
    urls.append(entity_url)
    entity = get(entity_url)['entities'][ids[0]]
    matches = []
    for claim in entity.get('claims', {}).get('P286', []):
        if claim.get('rank') == 'deprecated' or 'P582' in claim.get('qualifiers', {}):
            continue
        value = claim.get('mainsnak', {}).get('datavalue', {}).get('value', {})
        if value.get('id') != ids[1]:
            continue
        for q in claim.get('qualifiers', {}).get('P580', []):
            val = q.get('datavalue', {}).get('value', {})
            if val.get('precision', 0) >= 9:
                matches.append(val)
    if len(matches) != 1:
        raise ValueError('no unique current team-coach start qualifier')
    value = matches[0]; raw = value['time'].lstrip('+'); precision = value['precision']
    # Never invent a day from a month- or year-precision Wikidata statement.
    exact = raw[:10] if precision >= 11 else None
    if exact and dt.date.fromisoformat(exact) > now().date():
        raise ValueError('coach tenure start is in the future')
    partial = raw[:7] if precision == 10 else (raw[:4] if precision == 9 else None)
    return entity_url, urls, exact, partial, precision


def flattened_athletes(data):
    for item in data.get('athletes', []):
        if 'items' in item:
            yield from item['items']
        else:
            yield item


def capture(league, day, slot, score_url, events):
    if not events:
        return
    tip = stamp(events[0]['tip']); DATA.mkdir(parents=True, exist_ok=True)
    out = DATA / f'{day}_{league}_{slot}.jsonl'
    w = Writer(out, league, day, slot, tip)
    if '__complete__' in w.keys:
        return
    w.emit('slate', 'slate', score_url, {'events': events})
    teams = {t['id']:t for e in events for t in e['teams']}
    year = day.year + (1 if day.month >= 7 else 0)
    games = historical_games(now(), year) if league == 'nba' else []
    # Refresh slate teams' last 30 current-season finals; only NBA has a local
    # archive. Older NBA archive observations are never backdated.
    if league in LEAGUES:
        known_ids = {g['id'] for g in games}
        extras = []
        requested = set()
        for team_id in teams:
            schedule_url = f'{BASE}/{league}/teams/{team_id}/schedule?season={year}'
            try:
                schedule = get(schedule_url)
                finals = [e for e in schedule.get('events', []) if e.get('competitions') and e['competitions'][0].get('status', {}).get('type', {}).get('completed') and stamp(e['date']) < now()]
                finals.sort(key=lambda e:e['date'], reverse=True)
                for event in finals[:30]:
                    eid = str(event['id'])
                    if eid in known_ids or eid in requested:
                        continue
                    requested.add(eid)
                    url = f'{BASE}/{league}/summary?event={eid}'
                    try:
                        payload = get(url)
                        extras.append({'url':url, 'known_at':iso(now()), 'payload':payload})
                    except Exception as exc:
                        w.emit(f'game:{eid}:missing', 'missing', url, {'team_id':team_id, 'field':'historical_summary', 'reason':str(exc)})
            except Exception as exc:
                w.emit(f'team:{team_id}:schedule_missing', 'missing', schedule_url, {'team_id':team_id, 'field':'historical_schedule', 'reason':str(exc)})
        if extras:
            games = historical_games(now(), year, extras, include_archive=(league == 'nba'))
    allratings = []
    if games and league == 'nba':
        allids = {t for g in games if g['season_year'] == year for t in g['score']}
        for tid in allids:
            _, _, _, _, ratings = historical_features(games, tid, year)
            allratings += ratings
        if allratings:
            p = sum(x[0] for x in allratings); n = len(allratings)
            w.emit('league:baseline', 'league_baseline', games[0]['url'], {'source_urls': list(dict.fromkeys(g['url'] for g in games if g['season_year'] == year)), 'games_team_observations': n, 'estimated_possessions_per_team_game': p/n, 'estimated_points_per_100_possessions': sum(x[1] for x in allratings)*100/p, 'method': 'FGA + 0.44 FTA - OREB + TO; paired team possessions averaged, unadjusted for overtime; archive may be incomplete'})
    if league != 'nba':
        w.emit('league:baseline:missing', 'missing', score_url, {'field':'league_baseline', 'reason':'no college-wide possession and rating source integrated'})
    elif not allratings:
        w.emit('league:baseline:missing', 'missing', score_url, {'field':'league_baseline', 'reason':'no eligible NBA box scores with possession inputs'})
    def capture_team(item):
        team_id, team = item
        if now() >= tip:
            return
        roster_url = f'{BASE}/{league}/teams/{team_id}/roster'
        try:
            roster = get(roster_url)
        except Exception as exc:
            w.emit(f'team:{team_id}:error', 'missing', roster_url, {'team_id':team_id, 'field':'roster', 'reason':str(exc)})
            return
        coaches = roster.get('coach') or []
        w.emit(f'team:{team_id}:coach', 'coach', roster_url, {'team_id':team_id, 'team_name':team['name'], 'coaches':[{'id':str(c.get('id','')), 'name':(c.get('firstName','')+' '+c.get('lastName','')).strip()} for c in coaches], 'tenure_start_date':None, 'tenure_missing_reason':'ESPN roster does not provide a verified team-specific start date; see separate coach_tenure row'})
        if len(coaches) == 1:
            coach_name = (coaches[0].get('firstName','') + ' ' + coaches[0].get('lastName','')).strip()
            try:
                entity_url, source_urls, exact, partial, precision = tenure_source(team['name'], coach_name)
                w.emit(f'team:{team_id}:tenure', 'coach_tenure', entity_url, {'team_id':team_id, 'coach_id':str(coaches[0].get('id','')), 'coach_name':coach_name, 'tenure_start_date':exact, 'tenure_start_partial':partial, 'wikidata_time_precision':precision, 'source_urls':[roster_url] + source_urls})
            except Exception as exc:
                w.emit(f'team:{team_id}:tenure_missing', 'missing', roster_url, {'team_id':team_id, 'field':'coach_tenure', 'reason':str(exc), 'attempted_source':'https://www.wikidata.org/w/api.php'})
        else:
            w.emit(f'team:{team_id}:tenure_missing', 'missing', roster_url, {'team_id':team_id, 'field':'coach_tenure', 'reason':'roster does not have exactly one identified coach'})
        if league in LEAGUES:
            matching, close, rotations, allowed, ratings = historical_features(games, team_id, year)
            urls = list(dict.fromkeys(g['url'] for g in matching))
            if not urls:
                w.emit(f'team:{team_id}:history_missing', 'missing', roster_url, {'team_id':team_id, 'field':'close_minutes_position_defense_team_rating', 'reason':'no eligible archived or refreshed final game summaries'})
            if urls:
                w.emit(f'team:{team_id}:close', 'close_starter_minutes', urls[0], {'team_id':team_id, 'definition':'final margin <= 5 points; last 20 observed qualifying games in current and prior seasons', 'qualifying_games':min(len(close),20), 'players':rotations, 'source_urls':list(dict.fromkeys(g['url'] for g in close[:20])), 'archive_may_be_incomplete':True})
                for a in allowed:
                    w.emit(f'team:{team_id}:allowed:{a["position"]}:{a["window"]}', 'position_defense', urls[0], {'team_id':team_id, **a, 'definition':'opposing box-score position, summed per game; positions as ESPN labels them', 'source_urls':urls[:a['window']], 'archive_may_be_incomplete':True})
                if ratings:
                    total = sum(r[0] for r in ratings)
                    w.emit(f'team:{team_id}:rating', 'team_rating', urls[0], {'team_id':team_id, 'games_available':len(ratings), 'estimated_offensive_rating':sum(r[1] for r in ratings)*100/total, 'estimated_defensive_rating':sum(r[2] for r in ratings)*100/total, 'estimated_possessions_per_game':total/len(ratings), 'method':'box-score estimated possessions, unadjusted for overtime; archive may be incomplete', 'source_urls':urls})
        for athlete in flattened_athletes(roster):
            aid = str(athlete.get('id', ''))
            if not aid:
                continue
            version = ':v2' if league != 'nba' else ''
            prefix = f'player:{team_id}:{aid}:'
            if prefix + '5' + version in w.keys and prefix + '10' + version in w.keys and prefix + '30:extended' + version in w.keys:
                continue
            url = f'{WEB}/{league}/athletes/{aid}/gamelog?season={year}'
            try:
                log = get(url)
                windows = rolling(log, now())
                if not windows:
                    raise ValueError('game log lacks required statistic labels')
                urls = [url]
                if windows[-1]['games_available'] < 30:
                    prior_url = f'{WEB}/{league}/athletes/{aid}/gamelog?season={year-1}'
                    try:
                        older = get(prior_url)
                        if older.get('labels') == log.get('labels'):
                            windows = rolling(log, now(), older)
                            urls.append(prior_url)
                    except Exception as exc:
                        w.emit(f'player:{team_id}:{aid}:prior_missing', 'missing', prior_url, {'team_id':team_id, 'player_id':aid, 'field':'prior_season_form', 'reason':str(exc)})
                for item in windows:
                    # An extended row supersedes an earlier incomplete bootstrap row.
                    suffix = ':extended' if len(urls) > 1 and item['window'] == 30 else ''
                    w.emit(f'player:{team_id}:{aid}:{item["window"]}{suffix}{version}', 'player_form', url, {'team_id':team_id, 'player_id':aid, 'player_name':athlete.get('displayName'), 'position':athlete.get('position',{}).get('abbreviation'), 'source_urls':urls, **item})
            except Exception as exc:
                w.emit(f'player:{team_id}:{aid}:missing', 'missing', url, {'team_id':team_id, 'player_id':aid, 'field':'player_form', 'reason':str(exc)})
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(capture_team, teams.items()))
    w.emit('__complete__', 'capture_complete', score_url, {'team_count':len(teams), 'event_count':len(events)})
    print(iso(now()), league, day, slot, 'complete', len(w.keys), 'rows', flush=True)


def run_cycle(only_league=None):
    day = now().astimezone(PT).date()
    # Collect both schedules before long per-player fetches; NBA is processed first.
    schedules = []
    for league in ((only_league,) if only_league else LEAGUES):
        try:
            url, events = scoreboard(league, day)
            if not events:
                print(iso(now()), league, 'no upcoming same-PT-date slate', flush=True); continue
            tip = stamp(events[0]['tip'])
            boot_path = DATA / f'{day}_{league}_bootstrap.jsonl'
            boot_complete = boot_path.exists() and any('\"key\":\"__complete__\"' in line for line in boot_path.open())
            slot = slot_for(now(), tip, boot_complete)
            if slot: schedules.append((league, day, slot, url, events))
        except Exception as exc:
            print(iso(now()), league, 'schedule error', repr(exc), flush=True)
    # Record both schedules immediately, even if the other league takes time.
    for league, slate_day, slot, url, events in schedules:
        try:
            first = stamp(events[0]['tip'])
            Writer(DATA / f'{slate_day}_{league}_{slot}.jsonl', league, slate_day, slot, first).emit('slate', 'slate', url, {'events': events})
        except Exception as exc:
            print(iso(now()), league, 'slate write failed', repr(exc), flush=True)
    # Independent league workers prevent a large college slate from delaying NBA.
    def run_one(args):
        try: capture(*args)
        except Exception as exc: print(iso(now()), args[0], args[2], 'capture incomplete:', repr(exc), flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run_one, schedules))


def main():
    p = argparse.ArgumentParser(); p.add_argument('--once', action='store_true'); p.add_argument('--poll-seconds', type=int, default=120)
    args = p.parse_args(); DATA.mkdir(parents=True, exist_ok=True)
    with (HERE / 'collector.lock').open('a') as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: print('collector already running', flush=True); return 1
        if args.once:
            run_cycle()
            return 0
        def league_loop(league):
            while True:
                try:
                    run_cycle(league)
                except Exception as exc:
                    print(iso(now()), league, 'cycle error', repr(exc), flush=True)
                time.sleep(max(15, args.poll_seconds))
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(league_loop, LEAGUES))

if __name__ == '__main__':
    sys.exit(main())
