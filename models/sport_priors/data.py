"""Read cached source data only. Never opens an operational DB for writing."""
from collections import defaultdict
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MARKETS = {
    'nhl': {'player_shots_on_goal': [.5, 1.5, 2.5, 3.5], 'player_points': [.5, 1.5],
            'player_goals': [.5, 1.5], 'player_assists': [.5, 1.5], 'player_saves': [19.5, 24.5, 29.5]},
    'nfl': {'player_rush_yds': [24.5, 49.5, 74.5], 'player_reception_yds': [24.5, 49.5, 74.5],
            'player_pass_yds': [174.5, 224.5, 274.5], 'player_receptions': [2.5, 3.5, 5.5],
            'player_anytime_td': [.5]},
    'cfb': {'player_rush_yds': [24.5, 49.5, 74.5], 'player_reception_yds': [24.5, 49.5, 74.5],
            'player_pass_yds': [174.5, 224.5, 274.5], 'player_receptions': [2.5, 3.5, 5.5],
            'player_pass_tds': [.5, 1.5, 2.5], 'player_pass_completions': [14.5, 19.5, 24.5]},
}
COUNT = {'player_shots_on_goal', 'player_points', 'player_goals', 'player_assists',
         'player_saves', 'player_receptions', 'player_anytime_td', 'player_pass_tds', 'player_pass_completions'}


def num(x, default=None):
    try:
        v = float(x)
        return v if math.isfinite(v) else default
    except (ValueError, TypeError):
        return default


def minutes(x):
    try:
        m, s = str(x).split(':')
        return float(m) + float(s) / 60
    except (ValueError, TypeError):
        return 0.


def nhl():
    games = {}
    for folder in ('data/raw/nhl_v2/box', 'data/raw/nhl_box'):
        for p in sorted((ROOT / folder).glob('*.json')):
            d = json.loads(p.read_text())
            if d.get('playerByGameStats') and d.get('gameDate') and d.get('gameState') in ('OFF', 'FINAL'):
                games[str(d['id'])] = d
    names_path = ROOT / 'data/raw/nhl_names.json'
    names = json.loads(names_path.read_text()) if names_path.exists() else {}
    rows, game_rows = [], []
    for gid, d in sorted(games.items(), key=lambda z: (z[1]['gameDate'], z[0])):
        game_rows.append(dict(gid=gid, date=d['gameDate'], season=int(gid[:4]),
                              home=d['homeTeam']['abbrev'], away=d['awayTeam']['abbrev'],
                              home_score=d['homeTeam']['score'], away_score=d['awayTeam']['score']))
        for side, other in [('homeTeam', 'awayTeam'), ('awayTeam', 'homeTeam')]:
            team, opp = d[side]['abbrev'], d[other]['abbrev']
            for group in ('forwards', 'defense', 'goalies'):
                for p in d['playerByGameStats'][side].get(group, []):
                    toi = minutes(p.get('toi'))
                    # Saves model is conditional on the explicitly marked starter.
                    if toi <= 0 or group == 'goalies' and p.get('starter') is not True:
                        continue
                    pid = str(p['playerId'])
                    saves = num(p.get('saves'))
                    if saves is None and group == 'goalies':
                        saves = num(str(p.get('saveShotsAgainst', '0/0')).split('/')[0], 0.)
                    y = ({'player_saves': saves} if group == 'goalies' else
                         {'player_shots_on_goal': num(p.get('sog'), 0.), 'player_points': num(p.get('goals'), 0.) + num(p.get('assists'), 0.),
                          'player_goals': num(p.get('goals'), 0.), 'player_assists': num(p.get('assists'), 0.)})
                    rows.append(dict(pid=pid, name=names.get(pid, p['name']['default']), team=team, opp=opp,
                                     pos='G' if group == 'goalies' else 'D' if group == 'defense' else 'F',
                                     date=d['gameDate'], season=int(gid[:4]), gid=gid, exposure=toi,
                                     exposure_missing=False, home=side == 'homeTeam', y=y))
    return rows, game_rows


def nfl():
    with (ROOT / 'data/raw/nfl_games.csv').open() as f:
        games = {g['game_id']: g for g in csv.DictReader(f)}
    from models.harness import norm_name
    snaps = {}
    for path in sorted((ROOT / 'data/raw/nfl_v2').glob('snap_counts_*.csv')):
        with path.open() as f:
            for r in csv.DictReader(f):
                key = (r['game_id'], r['team'], norm_name(r['player']))
                value = num(r.get('offense_pct'))
                if value is not None:
                    snaps[key] = max(value, snaps.get(key, 0.))
    raw, totals = [], defaultdict(float)
    for path in sorted((ROOT / 'data/raw').glob('nfl_week_*.csv')):
        with path.open() as f:
            for r in csv.DictReader(f):
                if r['game_id'] not in games or not r.get('player_id'):
                    continue
                raw.append(r)
                totals[(r['game_id'], r['team'])] += num(r.get('attempts'), 0.) + num(r.get('carries'), 0.)
    rows = []
    for r in raw:
        pos = r['position']
        if pos not in ('QB', 'RB', 'WR', 'TE', 'FB'):
            continue
        g = games[r['game_id']]
        if num(g['home_score']) is None or num(g['away_score']) is None:
            continue
        # The contract is the binary scoring event. This also avoids double
        # counting a return TD that appears in multiple summary categories.
        y = {'player_anytime_td': float(any(num(r.get(k), 0.) > 0 for k in
                                    ('rushing_tds', 'receiving_tds', 'special_teams_tds', 'def_tds', 'fumble_recovery_tds')))}
        if pos == 'QB':
            y['player_pass_yds'] = num(r.get('passing_yards'), 0.)
        if pos in ('RB', 'QB', 'FB'):
            y['player_rush_yds'] = num(r.get('rushing_yards'), 0.)
        if pos in ('WR', 'TE', 'RB', 'FB'):
            y.update(player_reception_yds=num(r.get('receiving_yards'), 0.), player_receptions=num(r.get('receptions'), 0.))
        share = snaps.get((r['game_id'], r['team'], norm_name(r['player_display_name'])))
        plays = totals[(r['game_id'], r['team'])]
        rows.append(dict(pid=r['player_id'], name=r['player_display_name'], team=r['team'], opp=r['opponent_team'], pos=pos,
                         date=g['gameday'], season=int(r['season']), gid=r['game_id'], home=r['team'] == g['home_team'],
                         exposure=share * plays if share is not None and plays > 0 else None,
                         snap_share=share, team_plays=plays, exposure_missing=share is None, y=y))
    game_rows = [dict(gid=g['game_id'], date=g['gameday'], season=int(g['season']), home=g['home_team'], away=g['away_team'],
                      home_score=num(g['home_score']), away_score=num(g['away_score']), home_spread=-num(g['spread_line'], 0.),
                      total_line=num(g['total_line']), roof=g['roof']) for g in games.values() if int(g['season']) >= 2020]
    return rows, game_rows


def cfb():
    base = ROOT / 'data/raw/cfb'
    games = {g['event']: g for g in map(json.loads, (base / 'games.jsonl').read_text().splitlines())}
    raw = list(map(json.loads, (base / 'players.jsonl').read_text().splitlines()))
    # Add recent immutable public boxscores captured by this research run. The
    # original normalized panel and all operational source caches stay intact.
    from models.v2.cfb.data import parse_summary
    recent = ROOT / 'research/codex_allsports_2026-11-02/sources/cfb_summary'
    for p in sorted(recent.glob('*.json')):
        if '.receipt.' in p.name:
            continue
        new_games, new_players = parse_summary(json.loads(p.read_text()))
        for g in new_games:
            games[g['event']] = g
        raw.extend(new_players)
    raw = list({(r['event'], r['player_id']): r for r in raw}.values())
    totals = defaultdict(float)
    for r in raw:
        totals[(r['event'], r['team'])] += num(r.get('attempts'), 0.) + num(r.get('carries'), 0.)
    rows = []
    for r in raw:
        g = games.get(r['event'])
        if not g or not g['completed']:
            continue
        t = next((t for t in g['teams'] if t['id'] == r['team']), None)
        if not t:
            continue
        y = {k: float(r[k]) for k in MARKETS['cfb'] if num(r.get(k)) is not None}
        if not y:
            continue
        # College boxscores have no snaps. Team plays are an explicit exposure proxy.
        plays = totals[(r['event'], r['team'])]
        rows.append(dict(pid=str(r['player_id']), name=r['display'], team=r['team'], opp=t['opponent'], pos=r['position'],
                         date=g['date'], season=int(g['season']), gid=r['event'], exposure=plays if plays > 0 else None,
                         exposure_missing=plays <= 0, home=t['home'], y=y))
    game_rows = []
    from models.v2.cfb.games import odds
    for g in games.values():
        if len(g['teams']) != 2:
            continue
        h = next((t for t in g['teams'] if t['home']), g['teams'][0])
        a = next(t for t in g['teams'] if t['id'] != h['id'])
        o = odds(g)
        game_rows.append(dict(gid=g['event'], date=g['date'], season=int(g['season']), home=h['id'], away=a['id'],
                              home_score=h['score'] if g['completed'] else None, away_score=a['score'] if g['completed'] else None,
                              home_spread=o.get('home_spread'), total_line=o.get('total'), timing_certified=False))
    return rows, game_rows


def load(sport):
    rows, games = {'nhl': nhl, 'nfl': nfl, 'cfb': cfb}[sport]()
    unique = {(r['gid'], r['pid']): r for r in rows}
    return sorted(unique.values(), key=lambda r: (r['date'], r['gid'], r['pid'])), sorted(games, key=lambda g: (g['date'], g['gid']))
