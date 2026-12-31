#!/usr/bin/env python3
"""Post-holdout robustness checks for the 28 frozen refill-2 rules."""
import json, os, collections
from live_features_r2 import load_states, match_rule

OUT = os.path.dirname(os.path.abspath(__file__))
BASE = '/workspace/master-betting/research'
LIVE = f'{BASE}/gb200_zero_miss/inputs/live_states_preholdout.jsonl'

res = load_states([LIVE], max_date='2026-12-27')
ded = [r for r in res['ded'] if r.get('y') is not None]
frozen = json.load(open(f'{OUT}/frozen_rules_refill2.json'))
hold = json.load(open(f'{OUT}/holdout_eval_refill2.json'))
hres = {r['id']: r for r in hold['results']}

good_events = {e for e, n, sp in [(r['event_id'], r['game_n_states'], r['game_clock_span']) for r in ded]
               if n >= 30 and sp >= 600}
ded_good = [r for r in ded if r['event_id'] in good_events]

out_rows = []
for rule in frozen['rules']:
    spec = rule['spec']
    sel = [r for r in ded if match_rule(spec, r)]
    n = len(sel)
    k = sum(r['y'] for r in sel)
    # raw-weighted approximation via obs_count
    wsum = sum(r.get('obs_count', 1) for r in sel)
    wk = sum(r.get('obs_count', 1) * r['y'] for r in sel)
    raw_hit = round(wk / wsum, 4) if wsum else None
    # coverage-restricted
    sel_g = [r for r in ded_good if match_rule(spec, r)]
    cov_hit = round(sum(r['y'] for r in sel_g) / len(sel_g), 4) if sel_g else None
    # leave-one-date-out discovery
    dates = sorted(set(r['et_date'] for r in sel))
    loo = {}
    for d in dates:
        sub = [r for r in sel if r['et_date'] != d]
        if sub:
            loo[d] = round(sum(r['y'] for r in sub) / len(sub), 4)
    by_date = collections.Counter(r['et_date'] for r in sel)
    by_game = collections.defaultdict(list)
    for r in sel:
        by_game[r['event_id']].append(r['y'])
    worst_game = min((sum(v) / len(v) for v in by_game.values()), default=None)
    h = hres[rule['id']]['holdout']
    out_rows.append({
        'id': rule['id'], 'variant_name': rule['variant_name'],
        'disc_n': n, 'disc_games': len(by_game), 'disc_hit': round(k / n, 4) if n else None,
        'raw_weighted_hit': raw_hit,
        'coverage_restricted_hit': cov_hit,
        'cov_n': len(sel_g), 'cov_games': len(set(r['event_id'] for r in sel_g)),
        'loo_min_hit': min(loo.values()) if loo else None,
        'loo_max_hit': max(loo.values()) if loo else None,
        'n_loo_lt97': sum(1 for v in loo.values() if v < 0.97),
        'looo_dates': len(loo),
        'max_date_share': round(max(by_date.values()) / n, 3) if by_date and n else None,
        'worst_game_hit': round(worst_game, 4) if worst_game is not None else None,
        'holdout': h,
        'verdict': hres[rule['id']]['verdict'],
        'pbp_effective': hres[rule['id']]['pbp_effective'],
    })

# union of holdout-confirmed rules (diagnostic)
confirmed_ids = [r['id'] for r in hold['results'] if r['verdict'] == 'CONFIRMED']
import importlib.util
spec_loader = importlib.util.spec_from_file_location('lr2', f'{OUT}/live_features_r2.py')
# holdout states with features
hres_states = load_states([f'{BASE}/live_game/capture/2026-12-28.jsonl',
                           f'{BASE}/live_game/capture/2026-12-29.jsonl'],
                          min_date='2026-12-28', max_date='2026-12-29')
hded = [r for r in hres_states['ded'] if r.get('y') is not None]
rules_by_id = {r['id']: r for r in frozen['rules']}
union_sel = [r for r in hded if any(match_rule(rules_by_id[cid]['spec'], r) for cid in confirmed_ids)]
union_stats = {
    'rule_ids': confirmed_ids, 'n': len(union_sel),
    'games': len(set(r['event_id'] for r in union_sel)),
    'hit': round(sum(r['y'] for r in union_sel) / len(union_sel), 4) if union_sel else None,
    'losses': sum(1 - r['y'] for r in union_sel),
    'dates': sorted(set(r['et_date'] for r in union_sel)),
}
summary = {
    'coverage_games_total': len(set(r['event_id'] for r in ded)),
    'coverage_games_ge30_ge600': len(good_events),
    'frozen_rules': len(out_rows),
    'confirmed_count': sum(1 for r in out_rows if r['verdict'] == 'CONFIRMED'),
    'not_confirmed_count': sum(1 for r in out_rows if r['verdict'] == 'NOT CONFIRMED'),
    'inconclusive_count': sum(1 for r in out_rows if r['verdict'] == 'INCONCLUSIVE'),
    'all_loss_events_single_game': all(
        len(r['holdout'].get('loss_events', {})) <= 1 for r in out_rows if r['holdout']['losses'] > 0),
    'union_confirmed_holdout': union_stats,
}
with open(f'{OUT}/post_holdout_checks.json', 'w') as f:
    json.dump({'summary': summary, 'rules': out_rows}, f, indent=2)

print(json.dumps(summary, indent=2))
print('\nrule checks:')
for r in out_rows:
    print(f"{r['id']:26s} disc {r['disc_hit']} raw {r['raw_weighted_hit']} cov {r['coverage_restricted_hit']} "
          f"loo_min {r['loo_min_hit']} maxdate {r['max_date_share']} hold {r['holdout']['hit']} -> {r['verdict']}")
