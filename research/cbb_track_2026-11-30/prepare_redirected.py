"""Redirected CBB prepare. Reads data/cbb, writes ONLY to this track data dir."""
import json
import re
import gzip
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "cbb"
OUT = Path(__file__).resolve().parent / "data"
if SRC.resolve() == OUT.resolve():
    raise SystemExit("refusing to write: OUT equals data/cbb")
if not str(OUT.resolve()).endswith("research/cbb_track_2026-11-30/data"):
    raise SystemExit("refusing unexpected OUT path: " + str(OUT))


def save_json(path, value):
    path = Path(path)
    if not path.resolve().is_relative_to(OUT.resolve()):
        raise ValueError("Writes must stay in the paper data directory")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


def half_score(value):
    """Archive stores numpy repr, sometimes without commas; never use eval."""
    if isinstance(value, (list, np.ndarray)):
        if len(value) and isinstance(value[0], dict):
            return float(value[0]['value'])
    matches = re.findall(r"['\"]value['\"]\s*:\s*(\d+(?:\.\d+)?)", str(value))
    return float(matches[0]) if len(matches) >= 2 else np.nan


def normalize_schedule(frame):
    rows = []
    for r in frame.to_dict('records'):
        row = dict(game_id=int(r['game_id']), season=int(r['season']), start_utc=r['date'],
                   neutral=bool(r['neutral_site']), periods=r['status_period'],
                   final=bool(r['status_type_completed']) and str(r['status_type_name']).startswith('STATUS_FINAL'),
                   state=r['status_type_state'], regulation_periods=r['format_regulation_periods'])
        for side in ('home', 'away'):
            row.update({f'{side}_id': int(r[f'{side}_id']),
                        f'{side}_abbr': r[f'{side}_abbreviation'],
                        f'{side}_name': r[f'{side}_location'],
                        f'{side}_display': r[f'{side}_display_name'],
                        f'{side}_conference': r[f'{side}_conference_id'],
                        f'{side}_score': r[f'{side}_score'] if row['final'] else np.nan,
                        f'{side}_h1': half_score(r[f'{side}_linescores']) if row['final'] else np.nan})
        rows.append(row)
    return rows


def normalize_board(board):
    rows = []
    for e in board.get('events', []):
        c = e['competitions'][0]
        status = c.get('status', e['status'])
        t = status['type']
        final = bool(t['completed']) and t['name'].startswith('STATUS_FINAL')
        row = dict(game_id=int(e['id']), season=int(e['season']['year']), start_utc=e['date'],
                   neutral=bool(c.get('neutralSite')), periods=status['period'], final=final,
                   state=t['state'], regulation_periods=2)
        for s in c['competitors']:
            side, team = s['homeAway'], s['team']
            row.update({f'{side}_id': int(team['id']), f'{side}_abbr': team['abbreviation'],
                        f'{side}_name': team['location'], f'{side}_display': team['displayName'],
                        f'{side}_conference': team.get('conferenceId', np.nan),
                        f'{side}_score': float(s['score']) if final else np.nan,
                        f'{side}_h1': half_score(s.get('linescores', [])) if final else np.nan})
        rows.append(row)
    return rows


def main():
    rows = []
    for season in range(2023, 2028):
        rows.extend(normalize_schedule(pd.read_parquet(SRC / f'schedule_{season}.parquet')))
    frame = pd.DataFrame(rows).drop_duplicates('game_id', keep='last')
    live = []
    for path in sorted(SRC.glob('scoreboard_*.json')):
        live.extend(normalize_board(json.loads(path.read_text())))
    if live:
        new = pd.DataFrame(live).drop_duplicates('game_id', keep='last').set_index('game_id')
        old = frame.set_index('game_id')
        # Live feed omits conference IDs. Keep archive conference metadata.
        for key in ('home_conference', 'away_conference'):
            new[key] = new[key].combine_first(old[key].reindex(new.index))
        frame = pd.concat([old.drop(index=new.index, errors='ignore'), new]).reset_index()
    frame['start_utc'] = pd.to_datetime(frame.start_utc, utc=True)
    for key in ('home_conference', 'away_conference'):
        frame[key] = pd.to_numeric(frame[key], errors='coerce')
    frame['game_day'] = frame.start_utc.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    frame = frame[frame.regulation_periods == 2].copy()
    poss = []
    for season in range(2023, 2028):
        box = pd.read_parquet(SRC / f'team_box_{season}.parquet')
        for key in ('field_goals_attempted', 'offensive_rebounds', 'turnovers', 'free_throws_attempted'):
            box[key] = pd.to_numeric(box[key], errors='coerce')
        box['estimated_possessions'] = box.field_goals_attempted - box.offensive_rebounds + box.turnovers + .475 * box.free_throws_attempted
        grouped = box.groupby('game_id').estimated_possessions.agg(['mean', 'count'])
        grouped = grouped[grouped['count'] == 2]
        poss.append(grouped['mean'])
    p = pd.concat(poss)
    p = p[~p.index.duplicated(keep='last')]
    summary_players = []
    for path in sorted((SRC / 'summaries').glob('*.json')):
        summary = json.loads(path.read_text())
        comp = summary['header']['competitions'][0]
        status = comp['status']['type']
        if not (status.get('completed') and status['name'].startswith('STATUS_FINAL')):
            continue
        game_id, estimates = int(summary['header']['id']), []
        for team in summary.get('boxscore', {}).get('teams', []):
            stats = {s['name']: s['displayValue'] for s in team.get('statistics', [])}
            try:
                fga = float(stats['fieldGoalsMade-fieldGoalsAttempted'].split('-')[1])
                fta = float(stats['freeThrowsMade-freeThrowsAttempted'].split('-')[1])
                estimates.append(fga - float(stats['offensiveRebounds']) + float(stats['turnovers']) + .475*fta)
            except (KeyError, ValueError, IndexError):
                pass
        if len(estimates) == 2:
            p.loc[game_id] = np.mean(estimates)
        for team in summary.get('boxscore', {}).get('players', []):
            for group in team.get('statistics', []):
                if 'MIN' not in group.get('names', []):
                    continue
                index = group['names'].index('MIN')
                for player in group.get('athletes', []):
                    try:
                        minutes = float(player['stats'][index])
                        if minutes > 0:
                            summary_players.append(dict(season=int(summary['header']['season']['year']),
                                game_id=game_id, team_id=int(team['team']['id']),
                                athlete_id=int(player['athlete']['id']), minutes=minutes))
                    except (KeyError, ValueError, IndexError):
                        pass
    frame['possessions'] = frame.game_id.map(p)
    frame['minutes'] = 40 + 5 * (frame.periods.fillna(2) - 2).clip(lower=0)
    frame['tempo'] = frame.possessions * 40 / frame.minutes
    frame['box_valid'] = frame.possessions.between(35, 130) & frame.tempo.between(40, 100)
    frame.loc[~frame.box_valid, ['possessions', 'tempo']] = np.nan
    frame = frame.sort_values(['start_utc', 'game_id']).reset_index(drop=True)
    frame.to_parquet(OUT / 'games.parquet', index=False)

    # Compressed participation data are used only AFTER a previous game day.
    players = []
    for season in range(2023, 2028):
        pb = pd.read_parquet(SRC / f'player_box_{season}.parquet')
        pb['minutes'] = pd.to_numeric(pb.minutes, errors='coerce')
        pb = pb[pb.minutes > 0][['season', 'game_id', 'team_id', 'athlete_id', 'minutes']].dropna()
        players.append(pb)
    if summary_players:
        players.append(pd.DataFrame(summary_players))
    pd.concat(players).drop_duplicates(['game_id', 'team_id', 'athlete_id'], keep='last').to_parquet(OUT / 'participation.parquet', index=False)

    # Current rosters are a separate input with a retrieval timestamp, never
    # silently passed off as preseason historical roster snapshots.
    prior = players[3].groupby(['team_id', 'athlete_id']).minutes.sum()
    roster = pd.read_parquet(SRC / 'rosters_2027.parquet').drop_duplicates(['team_id', 'athlete_id'])
    roster_set = set(map(tuple, roster[['team_id', 'athlete_id']].values))
    continuity = []
    for team_id, mins in prior.groupby(level=0):
        returning = sum(value for key, value in mins.items() if key in roster_set)
        continuity.append(dict(team_id=int(team_id), season=2027, returning_minutes_share=returning / mins.sum(),
                               prior_minutes=float(mins.sum()), source='rosters_2027 + player_box_2026'))
    pd.DataFrame(continuity).to_csv(OUT / 'roster_continuity_2027.csv', index=False)
    snapshots = []
    raw_dir = SRC / 'raw/rosters_2027'
    for path in sorted(raw_dir.glob('*.receipt.json')):
        receipt = json.loads(path.read_text())
        archive_roster = pd.read_parquet(BytesIO(gzip.decompress((raw_dir/receipt['body']).read_bytes())))
        keys = set(map(tuple, archive_roster[['team_id', 'athlete_id']].drop_duplicates().values))
        fractions = {}
        for team_id, mins in prior.groupby(level=0):
            fractions[str(int(team_id))] = sum(v for key, v in mins.items() if key in keys) / mins.sum()
        snapshots.append(dict(fetched_at=receipt['fetched_at'], sha256=receipt['sha256'], teams=fractions))
    save_json(OUT / 'roster_continuity_snapshots.json', snapshots)
    summary = []
    for season, g in frame.groupby('season'):
        final = g[g.final]
        summary.append(dict(season=int(season), games=len(g), final_games=len(final),
                            with_possessions=int(final.box_valid.sum()),
                            with_first_half=int((final.home_h1.notna() & final.away_h1.notna()).sum())))
    save_json(OUT / 'coverage.json', summary)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    print('SRC', SRC.resolve())
    print('OUT', OUT.resolve())
    main()
    print('wrote coverage to', (OUT / 'coverage.json').resolve())
