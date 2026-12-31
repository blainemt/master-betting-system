#!/usr/bin/env python3
"""PBP support base-rate scan for the 138 NEW GB200-013 refill variants.
Streams nhl_pbp_cache/*.json.gz read-only (periods 1-3 at 30s ticks, regular season gameType==2).
Uses identical feature tracker as live-state discovery.
"""
import json, glob, gzip, csv, collections, os, math
from live_features import Tracker, match_rule

OUT = os.path.dirname(os.path.abspath(__file__))
CACHE = '/workspace/master-betting/research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz'

# rebuild variant list via discover's add() logic without re-reading live data: import ledger specs
variants = []
with open(f'{OUT}/refill_variant_ledger.csv') as f:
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
        }
        variants.append(spec)


def parse_time(s):
    try:
        m, sec = s.split(':')
        return int(m) * 60 + int(sec)
    except Exception:
        return 0

# precompute per-variant quick base checks
acc = {v['id']: {} for v in variants}  # vid -> {event_key: [n,k,season]}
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
            feat['event_id'] = key
            feat['y'] = 1 if ((feat['lead_side'] == 'home') == winner_home) else 0
            feats.append(feat)

    # evaluate variants on this game's features
    for v in variants:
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
    recs = acc[v['id']]
    if not recs:
        rows.append({'id': v['id'], 'name': v['name'], 'family': v['family'], 'n_snap': 0})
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
        sr = [(vv, r) for vv, r in recs.items() if r[2] == ssn]
        if sr:
            sn = sum(r[0] for _, r in sr)
            sk = sum(r[1] for _, r in sr)
            seasons[ssn] = {'n': sn, 'games': len(sr), 'hit': round(sk / sn, 4)}
    rows.append({'id': v['id'], 'name': v['name'], 'family': v['family'],
                 'n_snap': n, 'n_games': G, 'hit': round(hit, 4),
                 'games_with_loss': games_with_loss,
                 'cluster_se': round(se, 5),
                 'p_vs_97': round(p_val, 8) if p_val is not None else '',
                 'season_stats': json.dumps(seasons, sort_keys=True)})

fields = ['id', 'name', 'family', 'n_snap', 'n_games', 'hit', 'games_with_loss',
          'cluster_se', 'p_vs_97', 'season_stats']
with open(f'{OUT}/pbp_refill_ledger.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, '') for k in fields})

with open(f'{OUT}/pbp_refill_summary.json', 'w') as f:
    json.dump({'files': nfiles,
               'games_by_season': {str(k): v for k, v in season_games.items()},
               'variant_count': len(variants),
               'note': 'PBP evaluates periods 1-3 at 30s ticks; P4/OT variants have n=0 in PBP'},
              f, indent=2)

# print key rows
rank = {r['id']: r for r in rows}
with open(f'{OUT}/refill_variant_ledger.csv') as f:
    disc = {int(r['id']): r for r in csv.DictReader(f)}
interesting = sorted([r for r in rows if r.get('n_snap', 0) > 0],
                     key=lambda z: -z['n_snap'])[:25]
print('\nTop PBP-covered new variants (by n):')
for r in interesting:
    d = disc[r['id']]
    print(f"{r['name']:48s} disc_hit={d['hit']:>6s} disc_g={d['n_games']:>2s} "
          f"pbp_hit={r['hit']:.4f} pbp_g={r['n_games']:4d} p_vs97={r['p_vs_97']} "
          f"seasons={r['season_stats']}")
print('\nBH-pass discovery variant PBP:')
for r in rows:
    if disc[r['id']].get('bh_pass') == 'True':
        print(r)
