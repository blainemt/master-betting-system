#!/usr/bin/env python3
"""GB200-013 supporting historical PBP base-rate scan (NHL 3 seasons).
Streams research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz read-only.
Samples state every 30s of P2/P3 (and at OT goals) and evaluates the same 121-variant grid.
"""
import json, glob, gzip, math, csv, collections, os

OUT = os.path.dirname(os.path.abspath(__file__))
CACHE = '/workspace/master-betting/research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz'

def parse_time(s):
    try:
        m, sec = s.split(':')
        return int(m) * 60 + int(sec)
    except Exception:
        return 0

p3_bins = [(0,60),(0,120),(0,180),(0,300),(0,420),(0,600),(0,900),(0,1200),
           (120,300),(300,600),(600,900),(900,1200)]
p2_bins = [(1200,2400),(1200,1500),(1500,1800),(1800,2100),(2100,2400)]
margin_rules = [('>=',1),('>=',2),('>=',3),('>=',4),('==',1),('==',2),('==',3)]
variants = []
def add_variant(period_label, pmin, pmax, margin_op, margin_val, tlo, thi):
    name = f"{period_label}|margin{margin_op}{margin_val}|t[{tlo},{thi}]"
    def pred(period, margin, sec_rem):
        if period < pmin or period > pmax or margin == 0: return False
        a = abs(margin)
        if margin_op == '>=' and a < margin_val: return False
        if margin_op == '==' and a != margin_val: return False
        return tlo <= sec_rem <= thi
    variants.append({'id': len(variants)+1, 'name': name, 'pred': pred})
for op, val in margin_rules:
    for tlo, thi in p3_bins:
        add_variant('P3', 3, 3, op, val, tlo, thi)
for op, val in margin_rules:
    for tlo, thi in p2_bins:
        add_variant('P2', 2, 2, op, val, tlo, thi)
add_variant('OT', 4, 5, '>=', 1, 0, 400)
add_variant('P4', 4, 4, '>=', 1, 0, 300)

# Precompute microcell -> matching variant ids
micromap = {}
for period in (2, 3, 4):
    if period == 3:
        secs = list(range(0, 1201, 30))
    elif period == 2:
        secs = list(range(1200, 2401, 30))
    else:
        secs = list(range(0, 401, 30))
    for margin in range(1, 9):
        for sec in secs:
            ids = []
            for v in variants:
                if v['pred'](period, margin, sec):
                    ids.append(v['id'])
            if ids:
                micromap[(period, margin, sec)] = ids

acc = {v['id']: [] for v in variants}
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
    season = d.get('season')
    season_games[season] += 1
    winner_home = hs > as_

    plays = d.get('plays') or []
    goals = []
    for p in plays:
        if p.get('type') == 'goal' and p.get('period') is not None:
            gh, ga = p.get('homeScore'), p.get('awayScore')
            if gh is not None and ga is not None:
                goals.append((p['period'], parse_time(p.get('time', '0:00')), gh, ga, p.get('sortOrder') or 0))
    goals.sort(key=lambda x: (x[0], x[1], x[4]))

    # build microcell counts for this game
    cells = {}  # key -> [n, k]
    gi = 0
    ng = len(goals)
    for period in (2, 3):
        h = a = 0
        for tick in range(30, 1201, 30):
            while gi < ng and (goals[gi][0] < period or (goals[gi][0] == period and goals[gi][1] <= tick)):
                h, a = goals[gi][2], goals[gi][3]
                gi += 1
            if h == a:
                continue
            margin = min(8, abs(h - a))
            sec = (1200 if period == 3 else 2400) - tick
            key = (period, margin, sec)
            lead_home = h > a
            hit = 1 if lead_home == winner_home else 0
            if key in cells:
                cells[key][0] += 1; cells[key][1] += hit
            else:
                cells[key] = [1, hit]
    # OT goals after the fact
    for gp, gt, gh, ga, so in goals:
        if gp == 4 and gh != ga:
            sec = min(390, max(0, (300 - gt) // 30 * 30))
            key = (4, min(8, abs(gh - ga)), sec)
            lead_home = gh > ga
            hit = 1 if lead_home == winner_home else 0
            if key in cells:
                cells[key][0] += 1; cells[key][1] += hit
            else:
                cells[key] = [1, hit]

    # accumulate per variant for this game
    vn = {}
    vk = {}
    for key, (n, k) in cells.items():
        ids = micromap.get(key)
        if not ids:
            continue
        for vid in ids:
            vn[vid] = vn.get(vid, 0) + n
            vk[vid] = vk.get(vid, 0) + k
    for vid, n in vn.items():
        acc[vid].append((season, n, vk.get(vid, 0)))

print('pbp files', nfiles, 'games by season', dict(season_games))

def norm_sf(z): return 0.5 * math.erfc(z / math.sqrt(2.0))

rows = []
for v in variants:
    recs = acc[v['id']]
    if not recs:
        rows.append({'id': v['id'], 'name': v['name'], 'n_snap': 0})
        continue
    n = sum(r[1] for r in recs)
    k = sum(r[2] for r in recs)
    G = len(recs)
    hit = k / n
    p = hit
    s = sum((kk - nn * p) ** 2 for _, nn, kk in recs)
    se = math.sqrt((G / (G - 1.0)) * s / (n * n)) if G > 1 else 0.0
    z = (hit - 0.97) / se if se > 0 else None
    p_val = norm_sf(z) if z is not None else (0.97 ** G if k == n else None)
    seasons = {}
    for ssn in sorted(season_games):
        sr = [r for r in recs if r[0] == ssn]
        if sr:
            sn = sum(r[1] for r in sr); sk = sum(r[2] for r in sr)
            seasons[str(ssn)] = {'n': sn, 'games': len(sr), 'hit': round(sk / sn, 4)}
    rows.append({'id': v['id'], 'name': v['name'], 'n_snap': n, 'n_games': G, 'hit': round(hit, 4),
                 'cluster_se': round(se, 5), 'p_vs_97': round(p_val, 6) if p_val is not None else '',
                 'season_stats': json.dumps(seasons, sort_keys=True)})

fields = ['id','name','n_snap','n_games','hit','cluster_se','p_vs_97','season_stats']
with open(f'{OUT}/pbp_support_ledger.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, '') for k in fields})

with open(f'{OUT}/pbp_support_summary.json', 'w') as f:
    json.dump({'files': nfiles, 'games_by_season': {str(k): v for k, v in season_games.items()},
               'variant_count': len(variants)}, f, indent=2)

import pandas as pd
df = pd.DataFrame(rows)
keynames = ['P3|margin>=2|t[0,600]','P3|margin>=3|t[0,1200]','P3|margin>=1|t[0,60]','P3|margin>=1|t[0,120]',
            'P3|margin>=2|t[0,1200]','P3|margin>=4|t[0,1200]','P3|margin>=2|t[0,300]','P3|margin>=3|t[0,600]',
            'P2|margin>=3|t[1200,2400]','P3|margin>=1|t[0,1200]']
print(df[df['name'].isin(keynames)][['name','n_snap','n_games','hit','cluster_se','p_vs_97','season_stats']].to_string())
print('\nTop by games among hit>=.97:')
print(df[df['hit']>=0.97].sort_values('n_games',ascending=False)[['name','n_snap','n_games','hit','season_stats']].head(15).to_string())
