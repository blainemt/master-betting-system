"""Check that NBA/NHL prediction files cover the games in an events sidecar.

Read-only. For NBA, prediction players carry the ESPN event id, which is the events.event_id.
For NHL, prediction players carry the NHL API game id (e.g. 2026020499), not the ESPN id, so a
mapping built from the NHL API schedule (same start time + home team) is used.

Usage: python3 check_predictions_vs_sidecar.py <events_sidecar.json> <day> [prediction.json ...]
Default prediction files: data/predictions/{nba,nhl}_<day>_rerun.json then {nba,nhl}_<day>.json
"""
import json, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ALIAS = {'TB': 'TBL', 'NJ': 'NJD', 'LA': 'LAK', 'SJ': 'SJS'}


def t(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def nhl_map(side_rows, day):
    sched = sorted((Path(__file__).resolve().parent / 'espn_raw').glob(f'nhlapi_schedule_{day}_*.json'))
    if not sched:
        return {}
    games = [g for w in json.loads(sched[-1].read_text()).get('gameWeek', []) if w['date'] == day for g in w.get('games', [])]
    out = {}
    for r in side_rows:
        m = [g for g in games if t(g['startTimeUTC']) == t(r['start_utc'])
             and ALIAS.get(r['home_abbr'], r['home_abbr']) == g['homeTeam']['abbrev']]
        if len(m) == 1:
            out[r['event_id']] = str(m[0]['id'])
    return out


def main():
    side_path, day = sys.argv[1], sys.argv[2]
    side = json.loads(Path(side_path).read_text())
    given = sys.argv[3:]
    rc = 0
    for lg in ('nba', 'nhl'):
        rows = [r for r in side['events'] if r['league'] == lg]
        cands = [Path(p) for p in given if f'/{lg}_' in p or Path(p).name.startswith(f'{lg}_')] or \
            [ROOT / f'data/predictions/{lg}_{day}_rerun.json', ROOT / f'data/predictions/{lg}_{day}.json']
        pred = next((p for p in cands if p.exists()), None)
        ids = {r['event_id'] for r in rows}
        mapping = nhl_map(rows, day) if lg == 'nhl' else {i: i for i in ids}
        if pred is None:
            print(f'{lg}: sidecar games={len(ids)}; no prediction file yet ({", ".join(p.name for p in cands)})')
            continue
        players = json.loads(pred.read_text()).get('players', {})
        pev = {str(p.get('event_id')) for p in players.values()}
        covered = {e for e in ids if mapping.get(e) in pev}
        extra = pev - set(mapping.values())
        print(f'{lg}: file={pred.relative_to(ROOT) if pred.is_relative_to(ROOT) else pred} players={len(players)} '
              f'sidecar games={len(ids)} covered={len(covered)} missing={sorted(ids - covered)} '
              f'prediction events not in sidecar={sorted(extra)}')
        if lg == 'nhl':
            print('   nhl espn->nhlapi id map:', json.dumps(mapping, sort_keys=True))
        if ids - covered:
            rc = 1
    sys.exit(rc)


if __name__ == '__main__':
    main()
