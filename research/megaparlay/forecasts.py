"""Task-local NBA forecasts for a future slate; no operational output writes.

Uses the frozen selected production artifacts and prior completed boxes. Fresh
rosters/injuries are captured here. This base-model variant deliberately labels
the absence of the separate serving vacated-role correction; it is uncertified.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import pickle
import sys
import numpy as np
import pandas as pd
import requests

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from research.megaparlay.common import ROOT, read, write, digest, now, key, stamp


def nba(day, capture, out):
    if day < datetime.now(timezone.utc).date().isoformat():
        raise ValueError('No retrospective forecasts with current rosters/news')
    out = Path(out); cap = Path(capture)
    sb = read(cap/f'espn_nba_{day}.json.gz')['payload']
    events = sb.get('events', [])
    if any(stamp(e['date']) <= datetime.now(timezone.utc) for e in events):
        raise ValueError('Slate has started; use locked forecasts instead')
    nba_dir = ROOT/'models/v2/nba'; market_dir = ROOT/'models/v2/market'
    sys.path[:0] = [str(nba_dir), str(market_dir)]
    from features import load_games
    from v3_features import V3State
    from modeling import predict, pmf
    from p0 import Core, NFLCore
    from models.lab.projection import apply
    state = V3State(); games = load_games(); byday = defaultdict(list)
    for g in games:
        if g['date'] < day:
            byday[g['date']].append(g)
    # Reconstruct the same historical absence membership as build3 without
    # recomputing a training feature frame that is not used for this forecast.
    for past, batch in sorted(byday.items()):
        candidates = defaultdict(set)
        for pid, h in state.players.items():
            if h and (pd.Timestamp(past)-pd.Timestamp(h[-1]['date'])).days <= 180:
                candidates[h[-1]['team']].add(pid)
        for g in batch:
            present = defaultdict(set)
            for r in g['rows']:
                present[r['team']].add(r['pid'])
            for r in g['rows']:
                missing = candidates[r['team']]-present[r['team']]
                r['missing_rotation'] = [pid for pid in missing if state.players[pid]
                      and state.players[pid][-1]['team'] == r['team']
                      and np.mean([x['minutes'] for x in state.players[pid][-10:]]) >= 20]
        for g in batch:
            state.update(g)
    print('NBA prior history warmed', len(games), 'games', len(state.players), 'players', flush=True)
    inj = read(cap/'injuries_nba.json.gz')
    statuses = {key(i['athlete']['displayName']): i.get('status', 'unknown')
                for t in inj['payload'].get('injuries', []) for i in t.get('injuries', [])}
    frame = []; entries = []
    for e in events:
        cc = e['competitions'][0]['competitors']
        for c in cc:
            team = c['team']; opp = next(x['team'] for x in cc if x['id'] != c['id'])
            url = f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team["id"]}/roster'
            response = requests.get(url, timeout=45); response.raise_for_status(); roster = response.json()
            write(out/f'roster_{team["id"]}.json.gz', dict(url=url, captured_at=now(), payload=roster))
            athletes = roster.get('athletes', [])
            missing = [str(a['id']) for a in athletes if statuses.get(key(a.get('displayName')), '').lower() == 'out']
            for a in athletes:
                pid = str(a['id']); display = a.get('displayName') or a['fullName']
                f, asof, _ = state.make3(pid, team['abbreviation'], opp['abbreviation'], c['homeAway']=='home', day, missing)
                frame.append(f)
                entries.append(dict(display=display, athlete_id=pid, team=team['abbreviation'],
                    event_id=e['id'], start_utc=e['date'], injury_status=statuses.get(key(display), 'Not listed'),
                    cold_start=len(state.players[pid]) < 3, projected_minutes=float(f['minutes_h7']),
                    projected_minutes_adjusted=float(f['minutes_h7']), history_n=len(state.players[pid]),
                    features_asof=asof, markets={}))
    if not entries:
        write(out/f'nba_{day}.json', dict(date=day, generated=now(), players={}, note='No games')); return
    df = pd.DataFrame(frame); df['pra_prior10'] = df.points_prior10+df.rebounds_prior10+df.assists_prior10
    selections = read(nba_dir/'results.json')['markets']; hashes = {}
    for market, s in selections.items():
        chosen = s['chosen']; path = nba_dir/'artifacts'/('p0' if s.get('p0_notes') else 'v3' if chosen.startswith('v3_') else '')/(market+'.pkl')
        hashes[str(path.relative_to(ROOT))] = digest(path)
        with path.open('rb') as f:
            bundle = pickle.load(f)
        cutoff = bundle['train_max_date'] if isinstance(bundle, dict) else bundle.train_max_date
        if cutoff >= day:
            raise ValueError('Training cutoff must be earlier than slate')
        mu = predict(bundle, df, chosen) if isinstance(bundle, dict) else apply(bundle, df, 'nba', market, day)
        for i, p in enumerate(entries):
            m = 0. if p['injury_status'].lower() == 'out' else float(mu[i])
            dist = dict(mean=m, pmf=[1.]) if m == 0 else (dict(mean=m, pmf=pmf(m, bundle['dispersion'][chosen])) if isinstance(bundle, dict) else bundle.dist.export(m))
            p['markets'][market] = dict(dist, family=chosen, training_cutoff=cutoff,
                  features_asof=p['features_asof'], sample_n=min(p['history_n'], 100), uncertainty_validated=False)
    write(out/f'nba_{day}.json', dict(date=day, league='nba', generated=now(),
        model_version='selected-nba-base-plus-frozen-projection-correction; no serving vacated correction',
        players={key(p['display']): p for p in entries}, hashes=hashes,
        note='Research only; conditional on playing; fresh current roster/injury status; no certified new-model tails'))
    print('NBA task-local forecasts', len(entries), day, flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--date', required=True); ap.add_argument('--capture', required=True)
    ap.add_argument('--out', required=True); a = ap.parse_args(); nba(a.date, a.capture, a.out)
