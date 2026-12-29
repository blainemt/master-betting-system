"""Extract pre-2026-10-01 NBA/NHL boxes only; do not open holdout boxes."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
RAW = ROOT / 'data/raw'


def clock(value):
    parts = str(value or '0').split(':')
    try:
        return float(parts[0]) + (float(parts[1]) / 60 if len(parts) > 1 else 0)
    except (ValueError, IndexError):
        return 0.0


def split_attempts(value):
    try:
        return float(str(value).split('-')[1])
    except (ValueError, IndexError):
        return 0.0


def nba(first='', end='2026-10-01'):
    players, teams = [], []
    done = set()
    for path in sorted((RAW / 'nba_v2/scoreboard').glob('*.json')):
        if path.stem < first or path.stem >= end:
            continue
        for event in json.loads(path.read_text()).get('events', []):
            gid = str(event['id'])
            if gid in done or event.get('season', {}).get('type') != 2:
                continue
            comp = event['competitions'][0]
            if not first and not comp.get('status', {}).get('type', {}).get('completed'):
                continue
            box_path = RAW / 'nba_v2/box' / f'{gid}.json'
            if not box_path.exists() and first:
                box_path = RAW / 'nba_box' / f'{gid}.json'
            if not box_path.exists():
                box_path = HERE / 'archive_train/nba_box' / f'{gid}.json'
            if not box_path.exists():
                continue
            box = json.loads(box_path.read_text())
            if first and len(box.get('players', [])) != 2:
                continue
            start = event['date']
            day = path.stem
            competitors = comp['competitors']
            if len(competitors) != 2:
                continue
            opponents = {c['team']['abbreviation']: o['team']['abbreviation'] for c, o in
                         ((competitors[0], competitors[1]), (competitors[1], competitors[0]))}
            summed = {}
            for side in box.get('players', []):
                team = side.get('team', {}).get('abbreviation')
                if team not in opponents:
                    continue
                for stat_group in side.get('statistics', [])[:1]:
                    for athlete in stat_group.get('athletes', []):
                        ident = athlete.get('athlete', {})
                        stat = dict(zip(stat_group.get('keys', []), athlete.get('stats', [])))
                        minutes = clock(stat.get('minutes'))
                        if not ident.get('id') or minutes <= 0:
                            continue
                        pos = ident.get('position', {}).get('abbreviation', '')
                        posg = 'C' if 'C' in pos else 'G' if 'G' in pos else 'F' if 'F' in pos else None
                        def number(key):
                            try:
                                return float(stat.get(key, 0) or 0)
                            except ValueError:
                                return 0.0
                        points, rebounds, assists = number('points'), number('rebounds'), number('assists')
                        totals = summed.setdefault(team, [0.0, 0.0, 0.0, 0.0, 0.0])
                        totals[0] += split_attempts(stat.get('fieldGoalsMade-fieldGoalsAttempted'))
                        totals[1] += split_attempts(stat.get('freeThrowsMade-freeThrowsAttempted'))
                        totals[2] += number('offensiveRebounds')
                        totals[3] += number('turnovers')
                        totals[4] += points
                        try:
                            threes = float(str(stat.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted', '0-0')).split('-')[0])
                        except ValueError:
                            threes = 0.0
                        players.append({'sport': 'nba', 'gid': gid, 'date': day, 'start': start,
                                        'season': int(day[:4]) - int(day[5:7] < '07'),
                                        'pid': str(ident['id']), 'name': ident.get('displayName'),
                                        'team': team, 'opp': opponents[team], 'pos': posg,
                                        'exposure': minutes, 'points': points, 'rebounds': rebounds,
                                        'assists': assists, 'threes': threes,
                                        'pra': points + rebounds + assists})
            stats_by_team = {}
            for side in box.get('teams', []):
                tm = side.get('team', {}).get('abbreviation')
                stats_by_team[tm] = {x['name']: x.get('displayValue') for x in side.get('statistics', [])}
            for side in competitors:
                tm = side['team']['abbreviation']
                stats = stats_by_team.get(tm, {})
                try:
                    if stats:
                        poss = (split_attempts(stats['fieldGoalsMade-fieldGoalsAttempted']) +
                                0.44 * split_attempts(stats['freeThrowsMade-freeThrowsAttempted']) -
                                float(stats['offensiveRebounds']) + float(stats['turnovers']))
                    else:
                        fga, fta, oreb, tov, _ = summed[tm]
                        poss = fga + 0.44 * fta - oreb + tov
                    score = summed[tm][4] if first else float(side['score'])
                except (KeyError, ValueError):
                    continue
                teams.append({'sport': 'nba', 'gid': gid, 'date': day, 'start': start,
                              'season': int(day[:4]) - int(day[5:7] < '07'), 'team': tm,
                              'opp': opponents[tm], 'home': side.get('homeAway') == 'home',
                              'score': score, 'pace': poss})
            done.add(gid)
    return players, teams


def nhl(first='', end='2026-10-01'):
    players, teams = [], []
    # Only 2023-season game IDs are opened: local box files with 2026 IDs
    # belong to the sealed 2026-27 season. No other NHL seasons exist here.
    if first:
        paths = list((RAW / 'nhl_v2/box').glob('2026*.json'))
        paths += list((RAW / 'nhl_box').glob('2026*.json'))
    else:
        paths = list((RAW / 'nhl_v2/box').glob('2023*.json'))
        paths += [p for p in (HERE / 'archive_train/nhl_box').glob('*.json')
                  if p.name[:4] in ('2023', '2024', '2025')]
    seen_games = set()
    for path in sorted(paths):
        box = json.loads(path.read_text())
        day = box.get('gameDate', '')
        if day < first or day >= end or box.get('gameState') not in ('OFF', 'FINAL'):
            continue
        gid, start = str(box['id']), box['startTimeUTC']
        if gid in seen_games:
            continue
        seen_games.add(gid)
        for side, other in (('homeTeam', 'awayTeam'), ('awayTeam', 'homeTeam')):
            team, opp = box[side]['abbrev'], box[other]['abbrev']
            teams.append({'sport': 'nhl', 'gid': gid, 'date': day, 'start': start,
                          'season': int(gid[:4]), 'team': team, 'opp': opp,
                          'home': side == 'homeTeam', 'score': float(box[side]['score']),
                          'pace': float(box[side].get('sog', 0))})
            for kind in ('forwards', 'defense'):
                for athlete in box.get('playerByGameStats', {}).get(side, {}).get(kind, []):
                    minutes = clock(athlete.get('toi'))
                    if minutes <= 0:
                        continue
                    players.append({'sport': 'nhl', 'gid': gid, 'date': day, 'start': start,
                                    'season': int(gid[:4]), 'pid': str(athlete['playerId']),
                                    'name': athlete.get('name', {}).get('default'), 'team': team,
                                    'opp': opp, 'pos': 'F' if kind == 'forwards' else 'D',
                                    'exposure': minutes, 'points': float(athlete.get('points', 0))})
    # Earlier complete game-log pages fill the 2024-25 and 2025-26 gap.
    # A calendar-date batch as-of rule needs no intraday start timestamp.
    seen = {(p['gid'], p['pid']) for p in players}
    for season in (() if first else (2024, 2025)):
        pattern = f'{season}_summary_*.json'
        for path in sorted((RAW / 'nhl_v2/complete_stats').glob(pattern)):
            for row in json.loads(path.read_text()).get('data', []):
                gid, pid = str(row.get('gameId')), str(row.get('playerId'))
                day = row.get('gameDate') or ''
                if not day or day >= '2026-10-01' or (gid, pid) in seen:
                    continue
                exposure = float(row.get('timeOnIcePerGame') or 0) / 60
                if exposure <= 0:
                    continue
                seen.add((gid, pid))
                players.append({'sport': 'nhl', 'gid': gid, 'date': day, 'start': None,
                                'season': season, 'pid': pid, 'name': row.get('skaterFullName'),
                                'team': row.get('teamAbbrev'), 'opp': row.get('opponentTeamAbbrev'),
                                'pos': 'D' if row.get('positionCode') == 'D' else 'F',
                                'exposure': exposure, 'points': float(row.get('points') or 0)})
    return players, teams


def main():
    player_rows, team_rows = [], []
    for extract in (nba, nhl):
        players, teams = extract()
        player_rows.extend(players)
        team_rows.extend(teams)
    for name, rows in (('players', player_rows), ('teams', team_rows)):
        frame = pd.DataFrame(rows)
        frame.to_parquet(HERE / f'boxes_train_{name}.parquet', index=False)
        print(name, frame.groupby('sport').agg(rows=('gid', 'size'), games=('gid', 'nunique'),
                                               first=('date', 'min'), last=('date', 'max')).to_string())


if __name__ == '__main__':
    main()
