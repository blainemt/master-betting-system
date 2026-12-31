#!/usr/bin/env python3
"""PBP support base-rate scan for the NEW GB200-013 refill-2 variants.

Streams nhl_pbp_cache/*.json.gz read-only (periods 1-3 at 30s ticks, regular
season gameType==2). Uses the same Tracker as live discovery.

PBP approximations:
  - next_confirm: next 30s tick still has same leader with abs_margin >= mval
  - quiet_age: elapsed time since last observed goal at 30s tick resolution
  - led_since_p2: leader at last P2 tick (sec_rem=0)
  - obs_ge2 / game coverage filters: not applicable (marked pbp_na)
"""
import json, glob, gzip, csv, collections, os, math
from live_features_r2 import Tracker, match_rule

OUT = os.path.dirname(os.path.abspath(__file__))
CACHE = '/workspace/master-betting/research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz'

variants = []
with open(f'{OUT}/refill2_variant_ledger.csv') as f:
    for row in csv.DictReader(f):
        def _opt(key, cast):
            v = row.get(key, '')
            if v == '' or v is None:
                return None
            if cast == bool:
                return v == 'True'
            return cast(v)
        spec = {
            'id': int(row['id']), 'name': row['name'], 'family': row['family'],
            'pmin': int(row['pmin']), 'pmax': int(row['pmax']),
            'mop': row['mop'], 'mval': int(row['mval']),
            'tlo': float(row['tlo']), 'thi': float(row['thi']),
            'total_min': _opt('total_min', int), 'total_max': _opt('total_max', int),
            'side': row['side'] if row['side'] else None,
            'min_lead_age': _opt('min_lead_age', float),
            'min_sustain': _opt('min_sustain', float),
            'trailing_recent': _opt('trailing_recent', bool),
            'lead_shrank': _opt('lead_shrank', bool),
            'was_behind': _opt('was_behind', bool),
            'min_sec_remaining': _opt('min_sec_remaining', float),
            'min_quiet': _opt('min_quiet', float),
            'next_confirm': bool(row.get('next_confirm') == 'True'),
            'obs_ge2': bool(row.get('obs_ge2') == 'True'),
            'lead_changes_max': _opt('lead_changes_max', int),
            'led_since_p2': _opt('led_since_p2', bool),
            'min_game_states': _opt('min_game_states', int),
            'min_clock_span': _opt('min_clock_span', float),
        }
        spec['pbp_na'] = bool(spec['obs_ge2'] or spec['min_game_states'] is not None
                              or spec['min_clock_span'] is not None)
        variants.append(spec)


def parse_time(s):
    try:
        m, sec = s.split(':')
        return int(m) * 60 + int(sec)
    except Exception:
        return 0


acc = {v['id']: {} for v in variants}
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
    ticks = []
    for period in (1, 2, 3):
        for tick in range(30, 1201, 30):
            while gi < ng and (goals[gi][0] < period or
                               (goals[gi][0] == period and goals[gi][1] <= tick)):
                cur_h, cur_a = goals[gi][2], goals[gi][3]
                gi += 1
            sec_rem = (4 - period) * 1200.0 - tick
            feat = tr.update(period, sec_rem, cur_h, cur_a)
            feat['event_id'] = key
            ticks.append(feat)

    # led at last captured P2 tick (sec_remaining==1200 in total-clock convention)
    led_p2_end = 'unknown'
    for t in ticks:
        if t['period'] == 2:
            led_p2_end = t['lead_side']
    for t in ticks:
        if t['period'] == 3:
            t['led_since_p2'] = bool(led_p2_end in ('home', 'away') and led_p2_end == t['lead_side'])
        else:
            t['led_since_p2'] = False

    # next-tick confirmation + outcome
    feats = []
    for i, t in enumerate(ticks):
        if i + 1 < len(ticks):
            nxt = ticks[i + 1]
            t['next_exists'] = True
            t['next_lead_same'] = bool(t['lead_side'] is not None and nxt['lead_side'] == t['lead_side'])
            t['next_abs_margin'] = nxt['abs_margin']
            t['next_clock_ok'] = True
        else:
            t['next_exists'] = False
            t['next_lead_same'] = False
            t['next_abs_margin'] = None
            t['next_clock_ok'] = False
        t['next_confirm_ok'] = bool(t['next_clock_ok'] and t['next_lead_same'])
        if t['lead_side'] is None:
            continue
        t['y'] = 1 if ((t['lead_side'] == 'home') == winner_home) else 0
        feats.append(t)

    for v in variants:
        if v['pbp_na']:
            continue
        n = k = 0
        for r in feats:
            if match_rule(v, r):
                n += 1
                k += r['y']
        if n:
            acc[v['id']][key] = [n, k, season]

print('pbp files', nfiles, 'games by season', dict(season_games))


def norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2.0))


rows = []
for v in variants:
    if v['pbp_na']:
        rows.append({'id': v['id'], 'name': v['name'], 'family': v['family'],
                     'n_snap': 0, 'n_games': 0, 'hit': '', 'games_with_loss': '',
                     'cluster_se': '', 'p_vs_97': '', 'season_stats': '',
                     'pbp_na': True})
        continue
    recs = acc[v['id']]
    if not recs:
        rows.append({'id': v['id'], 'name': v['name'], 'family': v['family'],
                     'n_snap': 0, 'n_games': 0, 'hit': '', 'games_with_loss': '',
                     'cluster_se': '', 'p_vs_97': '', 'season_stats': '',
                     'pbp_na': False})
        continue
    n = sum(r[0] for r in recs.values())
    k = sum(r[1] for r in recs.values())
    G = len(recs)
    hit = k / n
    p = hit
    s = sum((r[1] - r[0] * p) ** 2 for r in recs.values())
    se = math.sqrt((G / (G - 1.0)) * s / (n * n)) if G > 1 else 0.0
    z = (hit - 0.97) / se if se > 0 else None
    p_val = norm_sf(z) if z is not None else (0.97 ** G if k == n else None)
    games_with_loss = sum(1 for r in recs.values() if r[1] < r[0])
    seasons = {}
    for ssn in sorted(season_games):
        sr = [r for r in recs.values() if r[2] == ssn]
        if sr:
            sn = sum(r[0] for r in sr)
            sk = sum(r[1] for r in sr)
            seasons[ssn] = {'n': sn, 'games': len(sr), 'hit': round(sk / sn, 4)}
    rows.append({'id': v['id'], 'name': v['name'], 'family': v['family'],
                 'n_snap': n, 'n_games': G, 'hit': round(hit, 4),
                 'games_with_loss': games_with_loss,
                 'cluster_se': round(se, 5),
                 'p_vs_97': round(p_val, 8) if p_val is not None else '',
                 'season_stats': json.dumps(seasons, sort_keys=True),
                 'pbp_na': False})

fields = ['id', 'name', 'family', 'n_snap', 'n_games', 'hit', 'games_with_loss',
          'cluster_se', 'p_vs_97', 'season_stats', 'pbp_na']
with open(f'{OUT}/pbp_refill2_ledger.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, '') for k in fields})

with open(f'{OUT}/pbp_refill2_summary.json', 'w') as f:
    json.dump({'files': nfiles,
               'games_by_season': {str(k): v for k, v in season_games.items()},
               'variant_count': len(variants),
               'pbp_na_variants': sum(1 for v in variants if v['pbp_na']),
               'note': ('PBP evaluates periods 1-3 at 30s ticks; no OT. '
                        'obs_ge2/coverage filters not applicable in PBP (pbp_na).')},
              f, indent=2)

# print key rows
rank = {r['id']: r for r in rows}
with open(f'{OUT}/refill2_variant_ledger.csv') as f:
    disc = {int(r['id']): r for r in csv.DictReader(f)}
interesting = sorted([r for r in rows if r.get('n_snap', 0) > 0],
                     key=lambda z: -z['n_snap'])[:25]
print('\nTop PBP-covered new variants (by n):')
for r in interesting:
    d = disc[r['id']]
    print(f"{r['name']:62s} disc_hit={d['hit']:>6s} disc_g={d['n_games']:>2s} "
          f"pbp_hit={r['hit']:.4f} pbp_g={r['n_games']:4d} p_vs97={r['p_vs_97']} "
          f"seasons={r['season_stats']}")
print('\nBH-pass discovery variants PBP:')
for r in rows:
    if disc[r['id']].get('bh_pass') == 'True':
        print(r['name'], 'pbp', r.get('hit'), r.get('n_games'), r.get('season_stats'))
