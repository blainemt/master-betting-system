#!/usr/bin/env python3
"""PBP support validation scan for the 24 PRIOR GB200-013 rules (pass 0 + refill 1).

Recomputes PBP overall + season stats with the refill-2 tracker and compares
to the stored pbp_support values from prior frozen rule files.
"""
import json, glob, gzip, csv, collections, os, math
from live_features_r2 import Tracker, match_rule

OUT = os.path.dirname(os.path.abspath(__file__))
BASE = '/workspace/master-betting/research'
CACHE = f'{BASE}/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz'

rules = []
# pass 0
p0 = json.load(open(f'{BASE}/freebuff_runs/gb200_013_nhl_live_state_work/frozen_rules.json'))
for r in p0['rules']:
    mop = r['margin_op']
    mval = int(r['margin_val'])
    p = int(r['period_label'][1:]) if r['period_label'].startswith('P') else 4
    spec = {'id': 'P0_' + r['id'], 'name': r['variant_name'], 'pmin': p, 'pmax': p,
            'mop': mop, 'mval': mval, 'tlo': float(r['tlo']), 'thi': float(r['thi']),
            'total_min': None, 'total_max': None, 'side': None, 'min_lead_age': None,
            'min_sustain': None, 'trailing_recent': None, 'lead_shrank': None,
            'was_behind': None, 'min_sec_remaining': None, 'min_quiet': None,
            'next_confirm': False, 'obs_ge2': False, 'lead_changes_max': None,
            'led_since_p2': None, 'min_game_states': None, 'min_clock_span': None,
            'stored_pbp': r.get('pbp_support', {}), 'origin': 'pass0'}
    rules.append(spec)
# refill 1
p1 = json.load(open(f'{BASE}/freebuff_runs/gb200_013_refill1_nhl_live_state_work/frozen_rules_refill.json'))
for r in p1['rules']:
    spec = dict(r['spec'])
    spec['id'] = 'R1_' + r['id']
    spec['name'] = r['variant_name']
    spec['stored_pbp'] = r.get('pbp_support', {})
    spec['origin'] = 'refill1'
    rules.append(spec)


def parse_time(s):
    try:
        m, sec = s.split(':')
        return int(m) * 60 + int(sec)
    except Exception:
        return 0


acc = {v['id']: {} for v in rules}
season_games = collections.Counter()
nfiles = 0

for f in sorted(glob.glob(CACHE)):
    try:
        with gzip.open(f, 'rt') as fh:
            d = json.load(fh)
    except Exception:
        continue
    nfiles += 1
    if d.get('gameType') != 2:
        continue
    hs = (d.get('homeTeam') or {}).get('score')
    as_ = (d.get('awayTeam') or {}).get('score')
    if hs is None or as_ is None or hs == as_:
        continue
    season = str(d.get('season'))
    season_games[season] += 1
    winner_home = hs > as_
    key = d.get('id') or os.path.basename(f)
    goals = []
    for p in (d.get('plays') or []):
        if p.get('type') == 'goal' and p.get('period') is not None:
            gh, ga = p.get('homeScore'), p.get('awayScore')
            if gh is not None and ga is not None:
                goals.append((int(p['period']), parse_time(p.get('time', '0:00')),
                              int(gh), int(ga), p.get('sortOrder') or 0))
    goals.sort(key=lambda x: (x[0], x[1], x[4]))
    tr = Tracker()
    gi = 0
    ng = len(goals)
    cur_h = cur_a = 0
    feats = []
    for period in (1, 2, 3):
        for tick in range(30, 1201, 30):
            while gi < ng and (goals[gi][0] < period or
                               (goals[gi][0] == period and goals[gi][1] <= tick)):
                cur_h, cur_a = goals[gi][2], goals[gi][3]
                gi += 1
            sec_rem = (4 - period) * 1200.0 - tick
            feat = tr.update(period, sec_rem, cur_h, cur_a)
            if feat['lead_side'] is None:
                continue
            feat['y'] = 1 if ((feat['lead_side'] == 'home') == winner_home) else 0
            feat['next_confirm_ok'] = False
            feat['next_abs_margin'] = None
            feat['led_since_p2'] = False
            feat['obs_count'] = 0
            feat['game_n_states'] = 0
            feat['game_clock_span'] = 0.0
            feats.append(feat)
    for v in rules:
        n = k = 0
        for r in feats:
            if match_rule(v, r):
                n += 1
                k += r['y']
        if n:
            acc[v['id']][key] = [n, k, season]

rows = []
mismatch = []
for v in rules:
    recs = acc[v['id']]
    n = sum(r[0] for r in recs.values())
    k = sum(r[1] for r in recs.values())
    G = len(recs)
    hit = round(k / n, 4) if n else None
    seasons = {}
    for ssn in sorted(season_games):
        sr = [r for r in recs.values() if r[2] == ssn]
        if sr:
            sn = sum(r[0] for r in sr)
            sk = sum(r[1] for r in sr)
            seasons[ssn] = {'n': sn, 'games': len(sr), 'hit': round(sk / sn, 4)}
    stored = v.get('stored_pbp') or {}
    stored_hit = stored.get('hit')
    if stored_hit is not None and (abs(stored_hit - hit) > 0.0002 or stored.get('n_games') != G):
        mismatch.append({'id': v['id'], 'name': v['name'], 'recomputed_hit': hit,
                         'recomputed_games': G, 'stored_hit': stored_hit,
                         'stored_games': stored.get('n_games')})
    rows.append({'id': v['id'], 'origin': v['origin'], 'name': v['name'],
                 'n_snap': n, 'n_games': G, 'hit': hit,
                 'season_stats': json.dumps(seasons, sort_keys=True),
                 'stored_hit': stored_hit, 'stored_games': stored.get('n_games'),
                 'stored_season_stats': json.dumps(stored.get('season_stats', {}), sort_keys=True)})

with open(f'{OUT}/pbp_prior_ledger.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    for r in rows:
        w.writerow(r)
with open(f'{OUT}/pbp_prior_validation.json', 'w') as f:
    json.dump({'files': nfiles, 'games_by_season': dict(season_games),
               'rules': len(rules), 'mismatches': mismatch}, f, indent=2)
print('pbp prior rules', len(rules), 'files', nfiles, 'mismatches', len(mismatch))
for m in mismatch:
    print('MISMATCH', m)
