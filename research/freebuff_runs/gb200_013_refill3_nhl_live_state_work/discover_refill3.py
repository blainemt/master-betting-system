#!/usr/bin/env python3
"""GB200-013 refill pass 3: NEW NHL live-state variants (discovery only).

Reads inputs/live_states_preholdout.jsonl (NHL, ET date <= 2026-12-27).
Does NOT read holdout (Dec 28-29 capture). Writes ledger/summary in work dir.
"""
import json, csv, os, collections
from live_features_r3 import load_states, match_rule, cluster_se, norm_sf
from variants_r3 import build_variants, SPEC_FIELDS

BASE = '/workspace/master-betting/research'
OUT = os.path.dirname(os.path.abspath(__file__))
LIVE = f'{BASE}/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
PRIOR0 = f'{BASE}/freebuff_runs/gb200_013_nhl_live_state_work/discovery_variant_ledger.csv'
PRIOR1 = f'{BASE}/freebuff_runs/gb200_013_refill1_nhl_live_state_work/refill_variant_ledger.csv'
PRIOR2 = f'{BASE}/freebuff_runs/gb200_013_refill2_nhl_live_state_work/refill2_variant_ledger.csv'

res = load_states([LIVE], max_date='2026-12-27')
raw_disc, ded, finals, bad = res['raw_in'], res['ded'], res['finals'], res['bad']
print('discovery in-state raw', len(raw_disc), 'dedup', len(ded),
      'events', len(set(r['event_id'] for r in ded)),
      'dates', len(set(r['et_date'] for r in ded)),
      'finals', len(finals), 'bad', bad, 'date_mismatch', res['date_mismatch'])
missing = sorted(set(r['event_id'] for r in ded) - set(finals))
print('events missing final', missing)


def fold_of(d):
    if d <= '2026-12-12':
        return 'F1'
    if d <= '2026-12-18':
        return 'F2'
    return 'F3'


for r in ded:
    r['fold'] = fold_of(r['et_date'])

variants = build_variants()
prior_names = set()
for p in (PRIOR0, PRIOR1, PRIOR2):
    if os.path.exists(p):
        with open(p) as f:
            for row in csv.DictReader(f):
                prior_names.add(row['name'])
names = [v['name'] for v in variants]
dups = [n for n, c in collections.Counter(names).items() if c > 1]
collisions = [n for n in names if n in prior_names]
assert not dups, dups
assert not collisions, collisions
print('new variants', len(variants), 'prior names', len(prior_names),
      'dups', len(dups), 'collisions', len(collisions))

ded_y = [r for r in ded if r.get('y') is not None]
cov = {
    'goal_history_complete': sum(1 for r in ded_y if r.get('goal_history_complete')),
    'trail_goal_age_eff_known': sum(1 for r in ded_y if r.get('trail_goal_age_eff') is not None),
    'last_goal_by_trailer_known': sum(1 for r in ded_y if r.get('last_goal_by_trailer') is not None),
    'margin_change_300_known': sum(1 for r in ded_y if r.get('margin_change_300') is not None),
    'same_leader_300s_known': sum(1 for r in ded_y if r.get('same_leader_300s') is not None),
    'since_lead_decrease_known': sum(1 for r in ded_y if r.get('since_lead_decrease') is not None),
    'p3_rows': sum(1 for r in ded_y if r['period'] == 3),
    'p3_start_known_rows': sum(1 for r in ded_y if r['period'] == 3 and r.get('p3_start_known')),
    'next2_exists': sum(1 for r in ded_y if r.get('next2_exists')),
    'prev_exists': sum(1 for r in ded_y if r.get('prev_exists')),
    'next_confirm_exists': sum(1 for r in ded_y if r.get('next_exists')),
    'obs_ge2': sum(1 for r in ded_y if (r.get('obs_count') or 0) >= 2),
    'game_n_states_ge30': sum(1 for r in ded_y if (r.get('game_n_states') or 0) >= 30),
    'game_span_ge600': sum(1 for r in ded_y if (r.get('game_clock_span') or 0) >= 600),
}
print('coverage', cov)

ledger = []
for v in variants:
    sel = [r for r in ded_y if match_rule(v, r)]
    n = len(sel)
    base = {k: v.get(k) for k in SPEC_FIELDS}
    if n == 0:
        ledger.append({**base, 'n_snap': 0, 'n_games': 0, 'n_dates': 0, 'hit': '',
                       'hit_by2': '', 'price_proxy': '', 'price_proxy_n': 0,
                       'cluster_se': '', 'p_cluster': '', 'p_cons': '', 'q_bh': '',
                       'bh_pass': False, 'bonf_pass': False, 'fold_stable': False,
                       'fold_stats': '', 'games_with_loss': '', 'worst_game_hit': '',
                       'pass97': False})
        continue
    G = len(set(r['event_id'] for r in sel))
    k = sum(r['y'] for r in sel)
    hit = k / n
    se = cluster_se(sel)
    z = (hit - 0.97) / se if se > 0 else None
    p_cluster = norm_sf(z) if z is not None else None
    p_cons = (0.97 ** G) if k == n else (p_cluster if p_cluster is not None else 0.97 ** G)
    by_game = collections.defaultdict(list)
    for r in sel:
        by_game[r['event_id']].append(r['y'])
    game_hits = [sum(vv) / len(vv) for vv in by_game.values()]
    games_with_loss = sum(1 for vv in by_game.values() if sum(vv) < len(vv))
    worst_game_hit = min(game_hits) if game_hits else None
    fstats = {}
    for fold in ['F1', 'F2', 'F3']:
        fs = [r for r in sel if r['fold'] == fold]
        if fs:
            fstats[fold] = {'n': len(fs), 'games': len(set(r['event_id'] for r in fs)),
                            'hit': round(sum(r['y'] for r in fs) / len(fs), 4)}
    valid_folds = [f for f, s in fstats.items() if s['games'] >= 5]
    fold_stable = bool(len(valid_folds) >= 2 and
                       all(fstats[f]['hit'] >= 0.97 for f in valid_folds))
    y2 = [r['y_by2'] for r in sel if r.get('y_by2') is not None]
    ledger.append({**base, 'n_snap': n, 'n_games': G,
                   'n_dates': len(set(r['et_date'] for r in sel)),
                   'hit': round(hit, 4),
                   'hit_by2': round(sum(y2) / len(y2), 4) if y2 else '',
                   'price_proxy': '', 'price_proxy_n': 0,
                   'cluster_se': round(se, 5),
                   'p_cluster': round(p_cluster, 6) if p_cluster is not None else '',
                   'p_cons': round(p_cons, 6),
                   'fold_stats': json.dumps(fstats, sort_keys=True),
                   'fold_stable': fold_stable,
                   'games_with_loss': games_with_loss,
                   'worst_game_hit': round(worst_game_hit, 4) if worst_game_hit is not None else '',
                   'pass97': bool(hit >= 0.97)})

# BH q=0.10 within this pass (all nonempty variants)
m = sum(1 for x in ledger if x['p_cons'] != '')
order = sorted([x for x in ledger if x['p_cons'] != ''],
               key=lambda x: float(x['p_cons']))
prev = 1.0
for i in range(len(order) - 1, -1, -1):
    rank = i + 1
    q = min(prev, float(order[i]['p_cons']) * m / rank)
    order[i]['q_bh'] = round(q, 6)
    prev = q
for x in ledger:
    if 'q_bh' not in x:
        x['q_bh'] = ''
    x['bh_pass'] = bool(x['q_bh'] != '' and float(x['q_bh']) <= 0.10)
    x['bonf_pass'] = bool(x['p_cons'] != '' and float(x['p_cons']) <= 0.05 / max(m, 1))

fields = SPEC_FIELDS + ['n_snap', 'n_games', 'n_dates', 'hit', 'hit_by2',
                        'price_proxy', 'price_proxy_n', 'cluster_se', 'p_cluster',
                        'p_cons', 'q_bh', 'bh_pass', 'bonf_pass', 'fold_stable',
                        'fold_stats', 'games_with_loss', 'worst_game_hit', 'pass97']
with open(f'{OUT}/refill3_variant_ledger.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for x in ledger:
        w.writerow({k: x.get(k, '') for k in fields})

pass97 = [x for x in ledger if x.get('pass97') and x['n_snap'] > 0]
print('\nvariant count', len(variants), 'm nonempty', m)
print('pass97 (hit>=.97) variants', len(pass97))
print('bh_pass', sum(1 for x in ledger if x.get('bh_pass')),
      'bonf_pass', sum(1 for x in ledger if x.get('bonf_pass')))
print('\ntop pass97 & fold_stable & games>=5:')
for x in sorted([x for x in pass97 if x['fold_stable'] and x['n_games'] >= 5],
                key=lambda z: (-z['n_games'], -z['hit']))[:40]:
    print(f"{x['name']:72s} n={x['n_snap']:4d} g={x['n_games']:2d} hit={x['hit']:.4f} "
          f"p_cons={x['p_cons']} q={x['q_bh']} bh={x['bh_pass']}")

print('\nfamily summary:')
fam = collections.defaultdict(lambda: {'n': 0, 'pass97': 0, 'stable': 0,
                                       'nonempty': 0, 'bh': 0})
for x in ledger:
    fm = fam[x['family']]
    fm['n'] += 1
    if x['n_snap'] > 0:
        fm['nonempty'] += 1
    if x.get('pass97'):
        fm['pass97'] += 1
    if x.get('fold_stable'):
        fm['stable'] += 1
    if x.get('bh_pass'):
        fm['bh'] += 1
for k, v in sorted(fam.items()):
    print(k, v)

meta = {
    'universe': {
        'raw_state_rows': len(raw_disc), 'dedup_state_rows': len(ded),
        'events': len(set(r['event_id'] for r in ded)),
        'dates': len(set(r['et_date'] for r in ded)),
        'date_min': min(r['et_date'] for r in ded),
        'date_max': max(r['et_date'] for r in ded),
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
    'feature_coverage': cov,
    'prior_names': len(prior_names),
    'collisions': len(collisions),
    'price_note': 'joined_ladder raw files absent; no new live price join possible',
}
with open(f'{OUT}/discovery_summary.json', 'w') as f:
    json.dump(meta, f, indent=2)
print('\nmeta written')
