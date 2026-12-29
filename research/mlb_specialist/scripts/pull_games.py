#!/usr/bin/env python3
"""Pull MLB Stats API games (schedule w/ probables, lineups, umpires, weather, linescore)
and boxscore batter/pitcher lines for one season -> zstd parquet under data/.
Resumable (progress file in data/_work). Usage: pull_games.py 2025 [--no-box]
Polite: 3 worker threads, retry w/ backoff. Aborts if free disk < 5 GB."""
import sys, os, json, time, shutil, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import requests, pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
D = os.path.join(ROOT, 'data')
S = requests.Session(); S.headers['User-Agent'] = 'Mozilla/5.0 (research; mlb_specialist)'
HY = 'probablePitcher,lineups,officials,weather,venue,decisions,linescore'
TYPES = 'R,F,D,L,W'

def get(url, tries=5):
    for i in range(tries):
        try:
            r = S.get(url, timeout=60)
            if r.status_code == 200: return r.json()
            if r.status_code in (429, 500, 502, 503): time.sleep(2 ** i)
            else: raise RuntimeError(f'{r.status_code} {url}')
        except requests.RequestException:
            time.sleep(2 ** i)
    raise RuntimeError('failed ' + url)

def free_gb(): return shutil.disk_usage(D).free / 1e9

def sched_games(season):
    rows = []
    start = dt.date(season, 3, 1); end = dt.date(season, 11, 15)
    d = start
    while d <= end:
        e = min(d + dt.timedelta(days=13), end)
        j = get(f'https://statsapi.mlb.com/api/v1/schedule?sportId=1&gameType={TYPES}&startDate={d}&endDate={e}&hydrate={HY}')
        for day in j.get('dates', []):
            for g in day['games']:
                rows.append(g)
        d = e + dt.timedelta(days=1); time.sleep(0.3)
    return rows

def flat_game(g):
    t, a, h = g['teams'], g['teams']['away'], g['teams']['home']
    off = {o['officialType']: (o['official']['id'], o['official']['fullName']) for o in g.get('officials', [])}
    w = g.get('weather') or {}
    ls = g.get('linescore') or {}
    inn = ls.get('innings', [])
    lu = g.get('lineups') or {}
    def ip(x): return (x or {}).get('id')
    return dict(
        game_pk=g['gamePk'], season=int(g['season']), official_date=g['officialDate'], game_utc=g['gameDate'],
        game_type=g['gameType'], status=g['status']['detailedState'], day_night=g.get('dayNight'),
        double_header=g.get('doubleHeader'), game_number=g.get('gameNumber'), sched_innings=g.get('scheduledInnings'),
        venue_id=g['venue']['id'], venue=g['venue']['name'],
        away_id=a['team']['id'], away=a['team']['name'], home_id=h['team']['id'], home=h['team']['name'],
        away_score=a.get('score'), home_score=h.get('score'),
        away_sp_id=ip(a.get('probablePitcher')), home_sp_id=ip(h.get('probablePitcher')),
        hp_ump_id=off.get('Home Plate', (None, None))[0], hp_ump=off.get('Home Plate', (None, None))[1],
        ump_1b=off.get('First Base', (None, None))[1], ump_2b=off.get('Second Base', (None, None))[1], ump_3b=off.get('Third Base', (None, None))[1],
        wx_condition=w.get('condition'), wx_temp_f=w.get('temp'), wx_wind=w.get('wind'),
        away_runs_by_inn=json.dumps([i.get('away', {}).get('runs') for i in inn]),
        home_runs_by_inn=json.dumps([i.get('home', {}).get('runs') for i in inn]),
        n_innings=len(inn),
        away_lineup=json.dumps([p['id'] for p in lu.get('awayPlayers', [])]),
        home_lineup=json.dumps([p['id'] for p in lu.get('homePlayers', [])]),
        wp_id=ip((g.get('decisions') or {}).get('winner')), lp_id=ip((g.get('decisions') or {}).get('loser')),
        sv_id=ip((g.get('decisions') or {}).get('save')),
    )

BAT = ['atBats','plateAppearances','hits','doubles','triples','homeRuns','runs','rbi','baseOnBalls','intentionalWalks','strikeOuts','hitByPitch','stolenBases','caughtStealing','totalBases','sacBunts','sacFlies','groundIntoDoublePlay','leftOnBase']
PIT = ['inningsPitched','outs','battersFaced','numberOfPitches','strikes','balls','hits','runs','earnedRuns','homeRuns','baseOnBalls','intentionalWalks','strikeOuts','hitBatsmen','wildPitches','balks','gamesStarted','wins','losses','saves','holds','blownSaves','inheritedRunners','inheritedRunnersScored','groundOuts','airOuts']

def parse_box(gp):
    j = get(f'https://statsapi.mlb.com/api/v1/game/{gp}/boxscore')
    bat, pit = [], []
    for side in ('away', 'home'):
        t = j['teams'][side]
        order = {pid: i + 1 for i, pid in enumerate(t.get('battingOrder', []))}
        for seq, pid in enumerate(t.get('pitchers', []), 1):
            pl = t['players'].get(f'ID{pid}')
            if not pl: continue
            st = pl['stats']['pitching']
            r = dict(game_pk=gp, side=side, team_id=t['team']['id'], player_id=pid, name=pl['person']['fullName'], appearance_seq=seq, is_starter=int(seq == 1))
            r.update({k: st.get(k) for k in PIT}); pit.append(r)
        for pid_s, pl in t['players'].items():
            st = pl['stats']['batting']
            if not st or not st.get('plateAppearances') and not st.get('atBats') and pl['person']['id'] not in order: continue
            pid = pl['person']['id']
            bo = pl.get('battingOrder')
            r = dict(game_pk=gp, side=side, team_id=t['team']['id'], player_id=pid, name=pl['person']['fullName'],
                     pos=pl['position']['abbreviation'], bat_order=int(bo) // 100 if bo else None, bat_sub=int(bo) % 100 if bo else None,
                     starter=int(bool(bo) and int(bo) % 100 == 0))
            r.update({k: st.get(k) for k in BAT}); bat.append(r)
    ump = [(o['officialType'], o['official']['fullName']) for o in j.get('officials', [])]
    return bat, pit

def main():
    season = int(sys.argv[1]); box = '--no-box' not in sys.argv
    if free_gb() < 5: sys.exit('disk < 5 GB free, abort')
    gp_path = f'{D}/games/{season}.parquet'
    t0 = time.time()
    if not os.path.exists(gp_path):
        gs = sched_games(season)
        df = pd.DataFrame([flat_game(g) for g in gs])
        df = df[df.status.isin(['Final', 'Completed Early', 'Game Over'])].drop_duplicates('game_pk').sort_values(['official_date', 'game_pk'])
        for c in ('wx_temp_f',): df[c] = pd.to_numeric(df[c], errors='coerce')
        df.to_parquet(gp_path, compression='zstd', compression_level=9, index=False)
        print(season, 'games', len(df), 'schedule secs', round(time.time() - t0), flush=True)
    df = pd.read_parquet(gp_path)
    if not box: return
    work = f'{D}/_work/box_{season}.jsonl'
    done = set()
    if os.path.exists(work):
        for ln in open(work):
            try: done.add(json.loads(ln)['gp'])
            except Exception: pass
    todo = [int(x) for x in df.game_pk if int(x) not in done]
    print(season, 'boxscores todo', len(todo), 'done', len(done), flush=True)
    with open(work, 'a') as fh, ThreadPoolExecutor(3) as ex:
        def job(gp):
            try: return gp, parse_box(gp)
            except Exception as e: return gp, None
        for n, (gp, res) in enumerate(ex.map(job, todo), 1):
            if res: fh.write(json.dumps({'gp': gp, 'bat': res[0], 'pit': res[1]}) + '\n')
            if n % 200 == 0:
                fh.flush(); print(season, 'box', n, '/', len(todo), round(time.time() - t0), 's', f'free {free_gb():.1f}GB', flush=True)
    bat, pit = [], []
    for ln in open(work):
        o = json.loads(ln); bat += o['bat']; pit += o['pit']
    ids = {json.loads(l)['gp'] for l in open(work)}
    miss = set(map(int, df.game_pk)) - ids
    pd.DataFrame(bat).to_parquet(f'{D}/box_bat/{season}.parquet', compression='zstd', compression_level=9, index=False)
    pd.DataFrame(pit).to_parquet(f'{D}/box_pit/{season}.parquet', compression='zstd', compression_level=9, index=False)
    print(season, 'DONE bat', len(bat), 'pit', len(pit), 'games missing box', len(miss), round(time.time() - t0), 's', flush=True)
    if not miss: os.remove(work)

main()
