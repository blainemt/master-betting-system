"""Fetch 2026-27 regular-season per-game skater TOI split (EV/PP/SH) from the public NHL stats API (api.nhle.com).
Polite: paged, 1.5 s between requests. Output: small gzipped CSV (scratch, git-ignored)."""
import json, time, urllib.request, csv, gzip
D = '/workspace/master-betting/research/matchup_features'
URL = ('https://api.nhle.com/stats/rest/en/skater/timeonice?isAggregate=false&isGame=true&start={s}&limit=5000'
       '&sort=%5B%7B%22property%22:%22gameId%22,%22direction%22:%22ASC%22%7D,%7B%22property%22:%22playerId%22,%22direction%22:%22ASC%22%7D%5D'
       '&cayenneExp=seasonId=20262027%20and%20gameTypeId=2%20and%20gameId%3E{g}')
cols = ['gameId', 'gameDate', 'playerId', 'skaterFullName', 'teamAbbrev', 'opponentTeamAbbrev', 'homeRoad', 'positionCode',
        'timeOnIce', 'evTimeOnIce', 'ppTimeOnIce', 'shTimeOnIce', 'shifts']
import os
import datetime, urllib.error
from zoneinfo import ZoneInfo
import pandas as pd

def web(u):
    req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (research; low volume)'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                return json.load(response)
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2: raise
            time.sleep(2 * (attempt + 1))

def fallback():
    # Preserve previously fetched rows; add only completed official games that are missing.
    existing = []
    raw = f'{D}/scratch_nhl_toi.csv.gz'
    derived = f'{D}/scratch_nhl_games.pkl'
    derived_df = pd.read_pickle(derived) if os.path.exists(derived) else None
    if os.path.exists(raw):
        with gzip.open(raw, 'rt', newline='') as f:
            existing = list(csv.DictReader(f))
    have = {int(r['gameId']) for r in existing}
    if derived_df is not None:
        teams = {int(gid): list(v.team.unique()) for gid, v in derived_df.groupby('gameId')}
        for r in derived_df.itertuples(index=False):
            gid = int(r.gameId)
            if gid in have: continue
            other = [t for t in teams[gid] if t != r.team]
            sec = lambda v: '' if pd.isna(v) else int(round(float(v) * 60))
            existing.append(dict(gameId=gid, gameDate=r.date, playerId=int(r.playerId), skaterFullName=r.name,
                                 teamAbbrev=r.team, opponentTeamAbbrev=other[0] if len(other)==1 else '',
                                 homeRoad='', positionCode=r.positionCode, timeOnIce=sec(r.toi),
                                 evTimeOnIce=sec(r.ev), ppTimeOnIce=sec(r.pp), shTimeOnIce='', shifts=''))
    names = {int(r['playerId']): r['skaterFullName'] for r in existing}
    have = {int(r['gameId']) for r in existing}
    today = datetime.datetime.now(ZoneInfo('America/New_York')).date()
    day = datetime.date(2026, 9, 1)
    if existing:
        # Recheck the whole season so earlier gaps are not silently retained.
        day = min(day, min(datetime.date.fromisoformat(r['gameDate']) for r in existing))
    completed = {}
    while day <= today:
        schedule = web(f'https://api-web.nhle.com/v1/schedule/{day.isoformat()}')
        for wk in schedule.get('gameWeek', []):
            wd = datetime.date.fromisoformat(wk['date'])
            if not (day <= wd <= today): continue
            for game in wk.get('games', []):
                if game.get('gameType') == 2 and game.get('gameState') in ('OFF', 'FINAL'):
                    completed[int(game['id'])] = wk['date']
        nxt = schedule.get('nextStartDate')
        day = datetime.date.fromisoformat(nxt) if nxt and datetime.date.fromisoformat(nxt) > day else day + datetime.timedelta(days=7)
    added = 0
    missing = sorted(set(completed) - have, key=lambda gid: (completed[gid], gid))
    for gid in missing:
        b = web(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore')
        if b.get('gameState') not in ('OFF', 'FINAL') or b.get('gameDate') != completed[gid]:
            raise RuntimeError(f'Unexpected NHL boxscore state or date for {gid}')
        skaters = [(side, p) for side in ('awayTeam', 'homeTeam') for grp in ('forwards', 'defense')
                   for p in b.get('playerByGameStats', {}).get(side, {}).get(grp, [])]
        if not skaters or any(not any(side == s for s, _ in skaters) for side in ('awayTeam', 'homeTeam')):
            raise RuntimeError(f'Missing NHL skater data for {gid}')
        game_names = dict(names)
        if any(int(p['playerId']) not in game_names for _, p in skaters):
            pbp = web(f'https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play')
            for p in pbp.get('rosterSpots', []):
                pid = int(p['playerId'])
                if pid not in game_names:
                    game_names[pid] = f"{p['firstName']['default']} {p['lastName']['default']}"
        for side, p in skaters:
            pid = int(p['playerId'])
            if pid not in game_names:
                raise RuntimeError(f'Missing full player name for {pid} in game {gid}')
            opp = 'homeTeam' if side == 'awayTeam' else 'awayTeam'
            toi = ''
            if p.get('toi'):
                mins, secs = p['toi'].split(':'); toi = int(mins) * 60 + int(secs)
            existing.append(dict(gameId=gid, gameDate=b['gameDate'], playerId=pid, skaterFullName=game_names[pid],
                                 teamAbbrev=b[side]['abbrev'], opponentTeamAbbrev=b[opp]['abbrev'],
                                 homeRoad='H' if side == 'homeTeam' else 'R', positionCode=p.get('position'),
                                 timeOnIce=toi, evTimeOnIce='', ppTimeOnIce='', shTimeOnIce='',
                                 shifts=p.get('shifts', '')))
            names.setdefault(pid, game_names[pid])
            added += 1
        time.sleep(.2)
    print(f'NHL boxscore fallback: added {len(missing)} completed games, {added} skater rows. New EV/PP TOI splits unavailable; left missing.', flush=True)
    if not existing: raise RuntimeError('NHL fallback produced no rows')
    return existing

try:
    rows, s, g = [], 0, 0
    while True:
        req = urllib.request.Request(URL.format(s=s, g=g), headers={'User-Agent': 'Mozilla/5.0 (research; low volume)'})
        d = json.load(urllib.request.urlopen(req, timeout=60))
        data = d.get('data', []); rows += data
        total = d.get('total', 0)
        print(s, len(data), total, flush=True)
        s += len(data)
        if not data: break
        if s >= total:
            if total < 10000: break
            g = max(int(r['gameId']) for r in rows); s = 0
            rows = [r for r in rows if int(r['gameId']) < g]; g -= 1  # refetch the boundary game whole
        time.sleep(1.5)
except urllib.error.HTTPError as e:
    if e.code != 400: raise
    body = e.read().decode('utf-8', errors='replace')
    if 'Unsupported request' not in body: raise
    print(f'NHL stats API HTTP 400: {body}; using official api-web boxscore fallback.', flush=True)
    rows = fallback()
tmp = f'{D}/scratch_nhl_toi.csv.gz.tmp'
with gzip.open(tmp, 'wt', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
os.replace(tmp, f'{D}/scratch_nhl_toi.csv.gz')
print('rows', len(rows))
