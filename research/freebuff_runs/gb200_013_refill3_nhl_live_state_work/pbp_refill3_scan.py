#!/usr/bin/env python3
"""PBP support base-rate scan for NEW GB200-013 refill-3 variants.

Streams nhl_pbp_cache/*.json.gz read-only (periods 1-3 at 30s ticks, regular
season gameType==2). Uses the same Tracker3 + annotate_sequence + match_rule
as live discovery. Also re-scores a validation set of refill-2 variants with
the R3 tracker to confirm backward compatibility.
"""
import json, glob, gzip, csv, collections, os, math, time
from live_features_r3 import Tracker, annotate_sequence, match_rule
from variants_r3 import build_variants

OUT = os.path.dirname(os.path.abspath(__file__))
CACHE = '/workspace/master-betting/research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz'

variants = []
for v in build_variants():
    s = dict(v)
    s['pbp_na'] = bool(s.get('obs_ge2') or s.get('min_game_states') is not None
                      or s.get('min_clock_span') is not None)
    variants.append(s)

# --- validation set of prior refill-2 variants ---
VAL_NAMES = [
    'P3|margin>=2|t[0,480]',
    'P3|margin>=2|t[0,360]',
    'P3|margin==2|t[0,480]',
    'P3|margin>=3|t[0,360]',
    'P3|margin>=1|t[0,180]|next_confirm',
    'P3|margin>=2|t[0,600]|next_confirm',
    'P3|margin>=2|t[0,300]|next_confirm',
    'P3|margin>=1|t[0,120]|next_confirm',
    'P3|margin>=2|t[0,300]|lead_shrank=False',
    'P3|margin>=2|t[0,300]|trailing_recent=False',
    'P3|margin>=2|t[0,300]|noshrank_norecent',
    'P3|margin==2|t[0,300]|lead_shrank=False',
    'P3|margin>=1|t[0,180]|lead_shrank=False',
    'P3|margin>=2|t[0,600]|total_ge6',
    'P3|margin>=2|t[0,300]|min_sustain>=60',
    'P3|margin>=2|t[0,300]|quiet>=120',
    'P3|margin>=2|t[0,300]|was_behind=False',
    'P3|margin>=2|t[0,300]|led_since_p2',
    'P3|margin>=2|t[0,300]|lead_changes_max=0',
    'P3|margin>=3|t[0,1200]|lead_changes_max=0',
]


def _opt(row, key, cast):
    v = row.get(key, '')
    if v == '' or v is None:
        return None
    if cast == bool:
        return v == 'True'
    return cast(v)


def spec_from_r2_row(row):
    spec = {
        'id': int(row['id']), 'name': row['name'], 'family': row['family'],
        'pmin': int(row['pmin']), 'pmax': int(row['pmax']),
        'mop': row['mop'], 'mval': int(row['mval']),
        'tlo': float(row['tlo']), 'thi': float(row['thi']),
        'total_min': _opt(row, 'total_min', int), 'total_max': _opt(row, 'total_max', int),
        'side': row['side'] if row['side'] else None,
        'min_lead_age': _opt(row, 'min_lead_age', float),
        'min_sustain': _opt(row, 'min_sustain', float),
        'trailing_recent': _opt(row, 'trailing_recent', bool),
        'lead_shrank': _opt(row, 'lead_shrank', bool),
        'was_behind': _opt(row, 'was_behind', bool),
        'min_sec_remaining': _opt(row, 'min_sec_remaining', float),
        'min_quiet': _opt(row, 'min_quiet', float),
        'next_confirm': bool(row.get('next_confirm') == 'True'),
        'obs_ge2': bool(row.get('obs_ge2') == 'True'),
        'lead_changes_max': _opt(row, 'lead_changes_max', int),
        'led_since_p2': _opt(row, 'led_since_p2', bool),
        'min_game_states': _opt(row, 'min_game_states', int),
        'min_clock_span': _opt(row, 'min_clock_span', float),
    }
    spec['pbp_na'] = bool(spec['obs_ge2'] or spec['min_game_states'] is not None
                          or spec['min_clock_span'] is not None)
    return spec


val_variants = []
r2_ledger = {r['name']: r for r in
             csv.DictReader(open('/workspace/master-betting/research/freebuff_runs/'
                                 'gb200_013_refill2_nhl_live_state_work/refill2_variant_ledger.csv'))}
for nm in VAL_NAMES:
    if nm not in r2_ledger:
        print('WARN validation name missing', nm)
        continue
    spec = spec_from_r2_row(r2_ledger[nm])
    spec['id'] = 10000 + int(spec['id'])
    spec['is_validation'] = True
    val_variants.append(spec)
print('new variants', len(variants), 'validation variants', len(val_variants))

# map validation id -> stored R2 PBP values for comparison later
r2_pbp = {r['name']: r for r in
          csv.DictReader(open('/workspace/master-betting/research/freebuff_runs/'
                              'gb200_013_refill2_nhl_live_state_work/pbp_refill2_ledger.csv'))}


def parse_time(s):
    try:
        m, sec = s.split(':')
        return int(m) * 60 + int(sec)
    except Exception:
        return 0


all_variants = variants + val_variants
acc = {v['id']: {} for v in all_variants}
season_games = collections.Counter()
nfiles = 0
t0 = time.time()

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

    led_p2_end = 'unknown'
    for t in ticks:
        if t['period'] == 2:
            led_p2_end = t['lead_side']
    for t in ticks:
        if t['period'] == 3:
            t['led_since_p2'] = bool(led_p2_end in ('home', 'away') and
                                     led_p2_end == t['lead_side'])
        else:
            t['led_since_p2'] = False

    ts = [t['elapsed'] for t in ticks]
    annotate_sequence(ticks, ts)

    feats = []
    for t in ticks:
        if t['lead_side'] is None:
            continue
        t['y'] = 1 if ((t['lead_side'] == 'home') == winner_home) else 0
        feats.append(t)

    for v in all_variants:
        if v['pbp_na']:
            continue
        n = k = 0
        for r in feats:
            if match_rule(v, r):
                n += 1
                k += r['y']
        if n:
            acc[v['id']][key] = [n, k, season]

print('pbp files', nfiles, 'games by season', dict(season_games),
      'scan_seconds', round(time.time() - t0, 1))


def norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2.0))


def summarize(v, recs):
    if v['pbp_na']:
        return {'id': v['id'], 'name': v['name'], 'family': v['family'],
                'n_snap': 0, 'n_games': 0, 'hit': '', 'games_with_loss': '',
                'cluster_se': '', 'p_vs_97': '', 'season_stats': '', 'pbp_na': True}
    if not recs:
        return {'id': v['id'], 'name': v['name'], 'family': v['family'],
                'n_snap': 0, 'n_games': 0, 'hit': '', 'games_with_loss': '',
                'cluster_se': '', 'p_vs_97': '', 'season_stats': '', 'pbp_na': False}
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
    return {'id': v['id'], 'name': v['name'], 'family': v['family'],
            'n_snap': n, 'n_games': G, 'hit': round(hit, 4),
            'games_with_loss': games_with_loss,
            'cluster_se': round(se, 5),
            'p_vs_97': round(p_val, 8) if p_val is not None else '',
            'season_stats': json.dumps(seasons, sort_keys=True), 'pbp_na': False}


rows = [summarize(v, acc[v['id']]) for v in variants]
fields = ['id', 'name', 'family', 'n_snap', 'n_games', 'hit', 'games_with_loss',
          'cluster_se', 'p_vs_97', 'season_stats', 'pbp_na']
with open(f'{OUT}/pbp_refill3_ledger.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, '') for k in fields})

# validation output
val_rows = []
for v in val_variants:
    s = summarize(v, acc[v['id']])
    stored = r2_pbp.get(v['name'], {})
    s['stored_r2_hit'] = stored.get('hit', '')
    s['stored_r2_games'] = stored.get('n_games', '')
    val_rows.append(s)
with open(f'{OUT}/pbp_refill3_validation.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields + ['stored_r2_hit', 'stored_r2_games'])
    w.writeheader()
    for r in val_rows:
        w.writerow({k: r.get(k, '') for k in fields + ['stored_r2_hit', 'stored_r2_games']})

with open(f'{OUT}/pbp_refill3_summary.json', 'w') as f:
    json.dump({'files': nfiles,
               'games_by_season': {str(k): v for k, v in season_games.items()},
               'variant_count': len(variants),
               'pbp_na_variants': sum(1 for v in variants if v['pbp_na']),
               'validation_count': len(val_variants),
               'validation_mismatches': sum(
                   1 for r in val_rows
                   if r.get('hit') != '' and r.get('stored_r2_hit') != ''
                   and abs(float(r['hit']) - float(r['stored_r2_hit'])) > 0.0002),
               'scan_seconds': round(time.time() - t0, 1),
               'note': ('PBP evaluates periods 1-3 at 30s ticks; no OT. '
                        'P3 start = first P3 tick (sec_remaining=1170, >=1100 threshold).')},
              f, indent=2)

# print key rows
rank = {r['id']: r for r in rows}
with open(f'{OUT}/refill3_variant_ledger.csv') as f:
    disc = {r['name']: r for r in csv.DictReader(f)}
interesting = sorted([r for r in rows if r.get('n_snap', 0) > 0],
                     key=lambda z: -z['n_snap'])[:25]
print('\nTop PBP-covered new variants (by n):')
for r in interesting:
    d = disc[r['name']]
    print(f"{r['name']:66s} disc_hit={d['hit']:>6s} disc_g={d['n_games']:>2s} "
          f"pbp_hit={r['hit']:.4f} pbp_g={r['n_games']:4d} p_vs97={r['p_vs_97']} "
          f"seasons={r['season_stats']}")
print('\nBH-pass discovery variants PBP:')
for r in rows:
    if disc[r['name']].get('bh_pass') == 'True':
        print(r['name'], 'pbp', r.get('hit'), r.get('n_games'), r.get('season_stats'))
print('\nValidation vs stored R2 PBP:')
for r in val_rows:
    print(f"{r['name']:62s} new={r.get('hit')} ({r.get('n_games')}g) "
          f"stored={r.get('stored_r2_hit')} ({r.get('stored_r2_games')}g)")
