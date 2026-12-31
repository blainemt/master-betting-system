#!/usr/bin/env python3
"""GB200-013 refill pass 1: NEW NHL live-state variants (discovery only).
Reads inputs/live_states_preholdout.jsonl (NHL, ET date < 2026-12-28) + Dec 9-13 joined spread ladders.
Does NOT read holdout. Writes ledger/summary in this work dir.
"""
import json, glob, csv, os, collections, statistics
from live_features import load_states, match_rule, cluster_se, norm_sf

BASE = '/workspace/master-betting/research'
OUT = os.path.dirname(os.path.abspath(__file__))
LIVE = f'{BASE}/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
JOINED = sorted(glob.glob(f'{BASE}/live_game/capture/joined_ladder/2026-12-*.jsonl'))
BATCHES = sorted(glob.glob(f'{BASE}/live_game/capture/joined_ladder/batches_2026-12-*.jsonl'))
PRIOR_LEDGER = f'{BASE}/freebuff_runs/gb200_013_nhl_live_state_work/discovery_variant_ledger.csv'

HOLDOUT_START = '2026-12-28'

# ---------- load discovery states with derived features ----------
raw, ded, finals, bad = load_states([LIVE], max_date='2026-12-27', dedup=True)
raw_disc = [r for r in raw if r.get('et_date', '') < HOLDOUT_START]
print('discovery in-state raw', len(raw_disc), 'dedup', len(ded),
      'events', len(set(r['event_id'] for r in ded)),
      'dates', len(set(r['et_date'] for r in ded)))
missing = sorted(set(r['event_id'] for r in ded) - set(finals))
print('events missing final', missing)

# folds same boundaries as prior lane
def fold_of(d):
    if d <= '2026-12-12':
        return 'F1'
    if d <= '2026-12-18':
        return 'F2'
    return 'F3'
for r in ded:
    r['fold'] = fold_of(r['et_date'])

# ---------- live spread price proxy join (Dec 9-13 only) ----------
rungs_by_batch = {}
for bf in BATCHES:
    with open(bf) as f:
        for line in f:
            try:
                b = json.loads(line)
            except Exception:
                continue
            if b.get('league') == 'nhl':
                rungs_by_batch[b.get('batch_id')] = b.get('rungs') or []

price_lookup = {}
for jf in JOINED:
    with open(jf) as f:
        for line in f:
            try:
                j = json.loads(line)
            except Exception:
                continue
            if j.get('league') != 'nhl':
                continue
            sp = (j.get('markets') or {}).get('SPREAD')
            if not sp:
                continue
            rs = rungs_by_batch.get(sp.get('batch_id'))
            if not rs:
                continue
            by_team = collections.defaultdict(dict)
            for rg in rs:
                tk = rg.get('ticker') or ''
                suffix = tk.split('-')[-1] if '-' in tk else ''
                if len(suffix) >= 2 and suffix[-1].isdigit():
                    team = suffix[:-1]
                    by_team[team][rg.get('line')] = rg
            price_lookup[j.get('snap_id')] = {'age_s': sp.get('age_s'), 'by_team': by_team}

def match_price(r):
    sid = f"{r['event_id']}|{r['fetched_at']}"
    p = price_lookup.get(sid)
    if not p:
        return None
    team = r['home_abbr'] if r['lead_side'] == 'home' else r['away_abbr']
    rs = p['by_team'].get(team)
    if not rs:
        return None
    rg = rs.get(-1.5)
    if rg is None:
        lines = sorted(rs.keys())
        if not lines:
            return None
        rg = rs[min(lines, key=lambda x: abs(x + 1.5))]
    return {'ask': rg.get('yes_ask'), 'line': rg.get('line'), 'age_s': p['age_s']}

for r in ded:
    r['price'] = match_price(r)
matched = [r for r in ded if r.get('price') and r['price'].get('ask') is not None]
print('dedup rows with leading -1.5 spread price', len(matched),
      'dates', dict(collections.Counter(r['et_date'] for r in matched)))

# ---------- new variant grid ----------
variants = []

def add(family, label, spec):
    spec = dict(spec)
    spec['id'] = len(variants) + 1
    spec['family'] = family
    spec['name'] = label
    variants.append(spec)

# Family A: new state cells (periods/margins/time bins not in prior 121 grid)
# A1 P1 cells (prior grid had no P1)
for mop, mval in [('>=', 2), ('>=', 3), ('>=', 4), ('==', 2), ('==', 3)]:
    for tlo, thi in [(2400, 3600), (2400, 2700), (3300, 3600)]:
        add('A_new_cells', f"P1|margin{mop}{mval}|t[{tlo},{thi}]",
            {'pmin': 1, 'pmax': 1, 'mop': mop, 'mval': mval, 'tlo': tlo, 'thi': thi})

# A2 P3 new margins (>=5, ==4, ==5) over all 12 prior time bins
p3_bins = [(0, 60), (0, 120), (0, 180), (0, 300), (0, 420), (0, 600), (0, 900), (0, 1200),
           (120, 300), (300, 600), (600, 900), (900, 1200)]
for mop, mval in [('>=', 5), ('==', 4), ('==', 5)]:
    for tlo, thi in p3_bins:
        add('A_new_cells', f"P3|margin{mop}{mval}|t[{tlo},{thi}]",
            {'pmin': 3, 'pmax': 3, 'mop': mop, 'mval': mval, 'tlo': tlo, 'thi': thi})

# A3 P2 new margins (>=5, ==4, ==5) over 5 prior bins
p2_bins = [(1200, 2400), (1200, 1500), (1500, 1800), (1800, 2100), (2100, 2400)]
for mop, mval in [('>=', 5), ('==', 4), ('==', 5)]:
    for tlo, thi in p2_bins:
        add('A_new_cells', f"P2|margin{mop}{mval}|t[{tlo},{thi}]",
            {'pmin': 2, 'pmax': 2, 'mop': mop, 'mval': mval, 'tlo': tlo, 'thi': thi})

# A4 P2 finer late bins for margin>=3/>=4
for mop, mval in [('>=', 3), ('>=', 4)]:
    for tlo, thi in [(1200, 1320), (1320, 1500)]:
        add('A_new_cells', f"P2|margin{mop}{mval}|t[{tlo},{thi}]",
            {'pmin': 2, 'pmax': 2, 'mop': mop, 'mval': mval, 'tlo': tlo, 'thi': thi})

# A5 P3 finer bins for margin>=2
for tlo, thi in [(60, 180), (180, 300), (180, 420), (420, 600)]:
    add('A_new_cells', f"P3|margin>=2|t[{tlo},{thi}]",
        {'pmin': 3, 'pmax': 3, 'mop': '>=', 'mval': 2, 'tlo': tlo, 'thi': thi})

# A6 OT sub-bins (margin==1 only in P4; P5 shootout excluded)
for tlo, thi in [(0, 60), (60, 120), (0, 120), (120, 300)]:
    add('A_new_cells', f"OT|margin==1|t[{tlo},{thi}]",
        {'pmin': 4, 'pmax': 4, 'mop': '==', 'mval': 1, 'tlo': tlo, 'thi': thi})

# Family B: total-goals context
total_bins = [('le3', None, 3), ('4to5', 4, 5), ('ge6', 6, None)]
for tag, tmin, tmax in total_bins:
    add('B_total_goals', f"P3|margin>=2|t[0,1200]|total_{tag}",
        {'pmin': 3, 'pmax': 3, 'mop': '>=', 'mval': 2, 'tlo': 0, 'thi': 1200,
         'total_min': tmin, 'total_max': tmax})
    add('B_total_goals', f"P3|margin>=2|t[0,300]|total_{tag}",
        {'pmin': 3, 'pmax': 3, 'mop': '>=', 'mval': 2, 'tlo': 0, 'thi': 300,
         'total_min': tmin, 'total_max': tmax})
    add('B_total_goals', f"P3|margin>=3|t[0,1200]|total_{tag}",
        {'pmin': 3, 'pmax': 3, 'mop': '>=', 'mval': 3, 'tlo': 0, 'thi': 1200,
         'total_min': tmin, 'total_max': tmax})
    add('B_total_goals', f"P2|margin>=3|t[1200,2400]|total_{tag}",
        {'pmin': 2, 'pmax': 2, 'mop': '>=', 'mval': 3, 'tlo': 1200, 'thi': 2400,
         'total_min': tmin, 'total_max': tmax})
    add('B_total_goals', f"P3|margin>=1|t[0,60]|total_{tag}",
        {'pmin': 3, 'pmax': 3, 'mop': '>=', 'mval': 1, 'tlo': 0, 'thi': 60,
         'total_min': tmin, 'total_max': tmax})

# Family C: leader side home/away
side_combos = [
    ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200),
    ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300),
    ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200),
    ('P3|margin==3|t[0,1200]', 3, '==', 3, 0, 1200),
    ('P2|margin>=3|t[1200,2400]', 2, '>=', 3, 1200, 2400),
    ('P3|margin>=1|t[0,120]', 3, '>=', 1, 0, 120),
]
for base_label, p, mop, mval, tlo, thi in side_combos:
    for side in ['home', 'away']:
        add('C_leader_side', f"{base_label}|leader_{side}",
            {'pmin': p, 'pmax': p, 'mop': mop, 'mval': mval, 'tlo': tlo, 'thi': thi, 'side': side})

# Family D: sustained lead age / margin sustain duration
dur_specs = [
    ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, {'min_lead_age': 120}),
    ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, {'min_lead_age': 300}),
    ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, {'min_lead_age': 600}),
    ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, {'min_lead_age': 120}),
    ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, {'min_lead_age': 300}),
    ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200, {'min_lead_age': 300}),
    ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200, {'min_lead_age': 600}),
    ('P2|margin>=3|t[1200,2400]', 2, '>=', 3, 1200, 2400, {'min_lead_age': 300}),
    ('P2|margin>=3|t[1200,2400]', 2, '>=', 3, 1200, 2400, {'min_lead_age': 600}),
    ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, {'min_sustain': 120}),
    ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, {'min_sustain': 300}),
    ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, {'min_sustain': 600}),
    ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, {'min_sustain': 120}),
    ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, {'min_sustain': 300}),
    ('P3|margin>=1|t[0,120]', 3, '>=', 1, 0, 120, {'min_lead_age': 120}),
    ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200, {'min_sustain': 300}),
    ('P2|margin>=3|t[1200,2400]', 2, '>=', 3, 1200, 2400, {'min_sustain': 300}),
]
for base_label, p, mop, mval, tlo, thi, extra in dur_specs:
    k, v = next(iter(extra.items()))
    add('D_sustained', f"{base_label}|{k}>={v}",
        {'pmin': p, 'pmax': p, 'mop': mop, 'mval': mval, 'tlo': tlo, 'thi': thi, **extra})

# Family E: momentum / lead shrink / comeback leader
mom_specs = [
    ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, 'trailing_recent'),
    ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, 'trailing_recent'),
    ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, 'lead_shrank'),
    ('P3|margin>=3|t[0,1200]', 3, '>=', 3, 0, 1200, 'lead_shrank'),
    ('P3|margin>=2|t[0,1200]', 3, '>=', 2, 0, 1200, 'was_behind'),
    ('P2|margin>=3|t[1200,2400]', 2, '>=', 3, 1200, 2400, 'was_behind'),
    ('P3|margin>=1|t[0,120]', 3, '>=', 1, 0, 120, 'trailing_recent'),
    ('P3|margin>=2|t[0,300]', 3, '>=', 2, 0, 300, 'lead_shrank'),
]
for base_label, p, mop, mval, tlo, thi, feat in mom_specs:
    for val in [True, False]:
        add('E_momentum', f"{base_label}|{feat}={val}",
            {'pmin': p, 'pmax': p, 'mop': mop, 'mval': mval, 'tlo': tlo, 'thi': thi, feat: val})

# guard: no name collision with prior 121 variants
prior_names = set()
if os.path.exists(PRIOR_LEDGER):
    with open(PRIOR_LEDGER) as f:
        for row in csv.DictReader(f):
            prior_names.add(row['name'])
collisions = [v['name'] for v in variants if v['name'] in prior_names]
assert not collisions, collisions
print('new variants', len(variants), 'prior names', len(prior_names), 'collisions', len(collisions))

# ---------- evaluate ----------
ledger = []
for v in variants:
    sel = [r for r in ded if r['y'] is not None and match_rule(v, r)]
    n = len(sel)
    base = {k: v.get(k) for k in ['id', 'name', 'family', 'pmin', 'pmax', 'mop', 'mval', 'tlo', 'thi',
                                   'total_min', 'total_max', 'side', 'min_lead_age', 'min_sustain',
                                   'trailing_recent', 'lead_shrank', 'was_behind']}
    if n == 0:
        ledger.append({**base, 'n_snap': 0, 'n_games': 0, 'n_dates': 0, 'hit': '', 'hit_by2': '',
                       'price_proxy': '', 'price_proxy_n': 0, 'cluster_se': '', 'p_cluster': '',
                       'p_cons': '', 'q_bh': '', 'bh_pass': False, 'bonf_pass': False,
                       'fold_stable': False, 'fold_stats': '', 'games_with_loss': '',
                       'worst_game_hit': '', 'pass97': False})
        continue
    G = len(set(r['event_id'] for r in sel))
    k = sum(r['y'] for r in sel)
    hit = k / n
    se = cluster_se(sel)
    z = (hit - 0.97) / se if se > 0 else None
    p_cluster = norm_sf(z) if z is not None else None
    p_cons = (0.97 ** G) if k == n else (p_cluster if p_cluster is not None else 0.97 ** G)
    # game-level stats
    by_game = collections.defaultdict(list)
    for r in sel:
        by_game[r['event_id']].append(r['y'])
    game_hits = [sum(v) / len(v) for v in by_game.values()]
    games_with_loss = sum(1 for v in by_game.values() if sum(v) < len(v))
    worst_game_hit = min(game_hits) if game_hits else None
    # folds
    fstats = {}
    for fold in ['F1', 'F2', 'F3']:
        fs = [r for r in sel if r['fold'] == fold]
        if fs:
            fstats[fold] = {'n': len(fs), 'games': len(set(r['event_id'] for r in fs)),
                            'hit': round(sum(r['y'] for r in fs) / len(fs), 4)}
    valid_folds = [f for f, s in fstats.items() if s['games'] >= 5]
    fold_stable = bool(len(valid_folds) >= 2 and all(fstats[f]['hit'] >= 0.97 for f in valid_folds))
    pr = [r['price']['ask'] for r in sel if r.get('price') and r['price'].get('ask') is not None
          and (r['price'].get('age_s') or 9999) <= 600]
    y2 = [r['y_by2'] for r in sel if r.get('y_by2') is not None]
    ledger.append({**base, 'n_snap': n, 'n_games': G,
                   'n_dates': len(set(r['et_date'] for r in sel)),
                   'hit': round(hit, 4),
                   'hit_by2': round(sum(y2) / len(y2), 4) if y2 else '',
                   'price_proxy': round(statistics.mean(pr), 4) if pr else '',
                   'price_proxy_n': len(pr),
                   'cluster_se': round(se, 5),
                   'p_cluster': round(p_cluster, 6) if p_cluster is not None else '',
                   'p_cons': round(p_cons, 6),
                   'fold_stats': json.dumps(fstats, sort_keys=True),
                   'fold_stable': fold_stable,
                   'games_with_loss': games_with_loss,
                   'worst_game_hit': round(worst_game_hit, 4) if worst_game_hit is not None else '',
                   'pass97': bool(hit >= 0.97)})

# BH q=0.10 and Bonferroni 0.05/m across nonempty variants
tested = [x for x in ledger if x['n_snap'] > 0 and x['p_cons'] != '']
m = len(tested)
order = sorted(tested, key=lambda x: x['p_cons'])
prev = 1.0
for i in range(m - 1, -1, -1):
    rank = i + 1
    q = min(prev, order[i]['p_cons'] * m / rank)
    order[i]['q_bh'] = round(q, 6)
    prev = q
for x in ledger:
    if 'q_bh' not in x:
        x['q_bh'] = ''
    x['bh_pass'] = bool(x['q_bh'] != '' and float(x['q_bh']) <= 0.10)
    x['bonf_pass'] = bool(x['p_cons'] != '' and float(x['p_cons']) <= 0.05 / max(m, 1))

fields = ['id', 'name', 'family', 'pmin', 'pmax', 'mop', 'mval', 'tlo', 'thi', 'total_min', 'total_max',
          'side', 'min_lead_age', 'min_sustain', 'trailing_recent', 'lead_shrank', 'was_behind',
          'n_snap', 'n_games', 'n_dates', 'hit', 'hit_by2', 'price_proxy', 'price_proxy_n',
          'cluster_se', 'p_cluster', 'p_cons', 'q_bh', 'bh_pass', 'bonf_pass', 'fold_stable',
          'fold_stats', 'games_with_loss', 'worst_game_hit', 'pass97']
with open(f'{OUT}/refill_variant_ledger.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for x in ledger:
        w.writerow({k: x.get(k, '') for k in fields})

pass97 = [x for x in ledger if x['pass97'] and x['n_snap'] > 0]
print('\nvariant count', len(variants), 'm nonempty', m)
print('pass97 (hit>=.97) variants', len(pass97))
print('bh_pass', sum(1 for x in ledger if x.get('bh_pass')),
      'bonf_pass', sum(1 for x in ledger if x.get('bonf_pass')))
print('\ntop pass97 & fold_stable & games>=5:')
for x in sorted([x for x in pass97 if x['fold_stable'] and x['n_games'] >= 5],
                key=lambda z: (-z['n_games'], -z['hit']))[:30]:
    print(f"{x['name']:48s} n={x['n_snap']:4d} g={x['n_games']:2d} hit={x['hit']:.4f} "
          f"p_cons={x['p_cons']} q={x['q_bh']} bh={x['bh_pass']} price={x['price_proxy']}")

meta = {
    'universe': {
        'raw_state_rows': len(raw_disc), 'dedup_state_rows': len(ded),
        'events': len(set(r['event_id'] for r in ded)),
        'dates': len(set(r['et_date'] for r in ded)),
        'date_min': min(r['et_date'] for r in ded), 'date_max': max(r['et_date'] for r in ded),
        'date_counts': dict(collections.Counter(r['et_date'] for r in ded)),
        'fold_counts': {f: {'rows': sum(1 for r in ded if r['fold'] == f),
                            'events': len(set(r['event_id'] for r in ded if r['fold'] == f)),
                            'dates': sorted(set(r['et_date'] for r in ded if r['fold'] == f))}
                        for f in ['F1', 'F2', 'F3']},
    },
    'variant_count': len(variants), 'm_nonempty': m,
    'bh_pass_count': sum(1 for x in ledger if x.get('bh_pass')),
    'bonf_pass_count': sum(1 for x in ledger if x.get('bonf_pass')),
    'pass97_count': len(pass97),
    'price_matched_rows': len(matched),
    'price_dates': dict(collections.Counter(r['et_date'] for r in matched)),
    'feature_coverage': {
        'lead_age_zero_rows': sum(1 for r in ded if r.get('lead_age') == 0.0),
        'lead_age_nonzero_rows': sum(1 for r in ded if (r.get('lead_age') or 0) > 0),
    },
}
with open(f'{OUT}/discovery_summary.json', 'w') as f:
    json.dump(meta, f, indent=2)
print('\nmeta written')
