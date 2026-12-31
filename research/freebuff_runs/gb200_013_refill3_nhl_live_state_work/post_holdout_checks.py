#!/usr/bin/env python3
"""Post-holdout robustness and red-team checks for GB200-013 refill pass 3.

Uses discovery (Dec 9-27) and holdout evaluation (Dec 28-29 scored once).
No rule is changed here.
"""
import json, os, collections
from live_features_r3 import load_states, match_rule

OUT = os.path.dirname(os.path.abspath(__file__))
LIVE = '/workspace/master-betting/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
CAP = '/workspace/master-betting/research/live_game/capture'

frozen = json.load(open(f'{OUT}/frozen_rules_refill3.json'))
hold = json.load(open(f'{OUT}/holdout_eval_refill3.json'))
disc_res = load_states([LIVE], max_date='2026-12-27')
disc_y = [r for r in disc_res['ded'] if r.get('y') is not None]
hold_res = load_states([f'{CAP}/2026-12-28.jsonl', f'{CAP}/2026-12-29.jsonl',
                        f'{CAP}/2026-12-30.jsonl'], min_date='2026-12-28')
hold_y = [r for r in hold_res['ded'] if r.get('y') is not None]

hold_by_id = {r['id']: r for r in hold['results']}
checks = []
for rule in frozen['rules']:
    rid = rule['id']
    sel = [r for r in disc_y if match_rule(rule['spec'], r)]
    n = len(sel)
    k = sum(r['y'] for r in sel)
    # LOO-date
    dates = sorted(set(r['et_date'] for r in sel))
    loo = []
    for d in dates:
        sub = [r for r in sel if r['et_date'] != d]
        if sub:
            loo.append(sum(r['y'] for r in sub) / len(sub))
    # coverage-restricted
    cov_sel = [r for r in sel if (r.get('game_n_states') or 0) >= 30
               and (r.get('game_clock_span') or 0) >= 600]
    by_game = collections.defaultdict(list)
    for r in sel:
        by_game[r['event_id']].append(r['y'])
    game_hits = [sum(v) / len(v) for v in by_game.values()]
    h = hold_by_id[rid]['holdout']
    checks.append({
        'id': rid, 'variant_name': rule['variant_name'],
        'disc_n': n, 'disc_games': len(by_game),
        'disc_hit': round(k / n, 4) if n else None,
        'coverage_restricted_hit': round(sum(r['y'] for r in cov_sel) / len(cov_sel), 4)
        if cov_sel else None,
        'loo_min_hit': round(min(loo), 4) if loo else None,
        'loo_max_hit': round(max(loo), 4) if loo else None,
        'n_loo_lt97': sum(1 for x in loo if x < 0.97),
        'loo_dates': len(dates),
        'max_date_share': round(max(sum(1 for r in sel if r['et_date'] == d)
                                    for d in dates) / n, 3) if n else None,
        'worst_game_hit': round(min(game_hits), 4) if game_hits else None,
        'holdout_n': h['n'], 'holdout_games': h['games'],
        'holdout_hit': h['hit'],
        'holdout_losses': h['losses'],
        'holdout_loss_event_ids': list(h['loss_events'].keys()),
        'verdict': hold_by_id[rid]['verdict'],
    })

# union diagnostics by verdict group
def union_score(rule_ids, pool):
    seen = {}
    for rule in frozen['rules']:
        if rule['id'] not in rule_ids:
            continue
        for r in pool:
            if match_rule(rule['spec'], r):
                key = (r['event_id'], r['period'], r['sec_remaining'],
                       r['home_score'], r['away_score'])
                seen[key] = r
    rows = list(seen.values())
    if not rows:
        return {'n': 0, 'games': 0, 'hit': None, 'losses': 0}
    k = sum(r['y'] for r in rows)
    by = collections.defaultdict(list)
    for r in rows:
        by[r['event_id']].append(r['y'])
    return {'n': len(rows), 'games': len(by),
            'hit': round(k / len(rows), 4), 'losses': len(rows) - k,
            'loss_games': sorted(eid for eid, v in by.items() if sum(v) < len(v))}


confirmed_ids = [r['id'] for r in hold['results'] if r['verdict'] == 'CONFIRMED']
not_conf_ids = [r['id'] for r in hold['results'] if r['verdict'] == 'NOT CONFIRMED']
inconcl_ids = [r['id'] for r in hold['results'] if r['verdict'] == 'INCONCLUSIVE']
anchors_ids = [x['id'] for x in frozen['rules'] if x['id'].startswith('R3_B')]
two_goal_ids = [x['id'] for x in frozen['rules'] if x['id'].startswith('R3_A')]
one_goal_ids = [x['id'] for x in frozen['rules'] if x['id'].startswith('R3_C')]

summary = {
    'frozen_rules': len(frozen['rules']),
    'confirmed_count': len(confirmed_ids),
    'not_confirmed_count': len(not_conf_ids),
    'inconclusive_count': len(inconcl_ids),
    'confirmed_ids': confirmed_ids,
    'holdout_games': hold['holdout_finals'],
    'holdout_events_raw_including_nonfinal': hold['holdout_events'],
    'holdout_dates_scored': sorted(set(
        d for r in hold['results'] for d in r['holdout']['date_breakdown'])),
    'holdout_partial_excluded_events': sorted(
        set(r['event_id'] for r in hold_res['raw_in']) - set(hold_res['finals'])),
    'all_loss_events_single_game': all(
        len(r['holdout']['loss_events']) <= 1 for r in hold['results']),
    'loss_games_all_rules': sorted(set(
        eid for r in hold['results'] for eid in r['holdout']['loss_events'])),
    'union_confirmed_disc': union_score(confirmed_ids, disc_y),
    'union_confirmed_holdout': union_score(confirmed_ids, hold_y),
    'union_anchors_holdout': union_score(anchors_ids, hold_y),
    'union_two_goal_holdout': union_score(two_goal_ids, hold_y),
    'union_one_goal_holdout': union_score(one_goal_ids, hold_y),
    'n_rules_with_loss_in_nshtb': sum(
        1 for r in hold['results'] if '401893021' in r['holdout']['loss_events']),
}
out = {'summary': summary, 'rules': checks}
with open(f'{OUT}/post_holdout_checks.json', 'w') as f:
    json.dump(out, f, indent=2)

print(json.dumps(summary, indent=2))
print('\nRules with discovery LOO min <97 or cover<97:')
for c in checks:
    if (c['loo_min_hit'] is not None and c['loo_min_hit'] < 0.97) or \
       (c['coverage_restricted_hit'] is not None and c['coverage_restricted_hit'] < 0.97):
        print(f"  {c['id']:40s} loo_min={c['loo_min_hit']} cov={c['coverage_restricted_hit']} "
              f"verdict={c['verdict']}")
