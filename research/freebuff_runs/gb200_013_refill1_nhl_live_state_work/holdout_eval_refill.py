#!/usr/bin/env python3
"""Score frozen refill rules ONCE on holdout NHL live states (ET slate dates 2026-12-28/29).
Reads research/live_game/capture/2026-12-28.jsonl and 2026-12-29.jsonl read-only."""
import json, os, collections
from live_features import load_states, match_rule

OUT = os.path.dirname(os.path.abspath(__file__))
BASE = '/workspace/master-betting/research'
CAP = [f'{BASE}/live_game/capture/2026-12-28.jsonl',
       f'{BASE}/live_game/capture/2026-12-29.jsonl']

frozen = json.load(open(f'{OUT}/frozen_rules_refill.json'))
raw, ded, finals, bad = load_states(CAP, min_date='2026-12-28', dedup=True)
print('holdout raw in-states', len(raw), 'dedup', len(ded), 'finals', len(finals),
      'events', len(set(r['event_id'] for r in ded)), 'bad', bad)
print('holdout dates', sorted(set(r['et_date'] for r in ded)))


def score(sel):
    n = len(sel)
    if n == 0:
        return {'n': 0, 'games': 0, 'dates': 0, 'hit': None, 'hit_by2': None,
                'losses': 0, 'date_breakdown': {}, 'loss_events': {}}
    k = sum(r['y'] for r in sel)
    y2 = [r['y_by2'] for r in sel if r.get('y_by2') is not None]
    by_game_loss = collections.Counter()
    loss_events = {}
    for r in sel:
        if r['y'] == 0:
            by_game_loss[r['event_id']] += 1
            loss_events[r['event_id']] = {
                'event_id': r['event_id'], 'et_date': r['et_date'],
                'home': r.get('home_abbr'), 'away': r.get('away_abbr'),
                'snapshots_lost': by_game_loss[r['event_id']],
                'example_state': f"P{r['period']} {int(r['sec_remaining'])}s "
                                 f"{r['home_score']}-{r['away_score']} ({r['lead_side']} led)",
            }
    return {
        'n': n, 'games': len(set(r['event_id'] for r in sel)),
        'dates': len(set(r['et_date'] for r in sel)),
        'hit': round(k / n, 4),
        'hit_by2': round(sum(y2) / len(y2), 4) if y2 else None,
        'losses': n - k,
        'date_breakdown': {d: {'n': sum(1 for r in sel if r['et_date'] == d),
                               'hit': round(sum(r['y'] for r in sel if r['et_date'] == d) /
                                            max(1, sum(1 for r in sel if r['et_date'] == d)), 4)}
                           for d in sorted(set(r['et_date'] for r in sel))},
        'loss_events': loss_events,
    }


results = []
for rule in frozen['rules']:
    sel = [r for r in ded if r['y'] is not None and match_rule(rule['spec'], r)]
    sc = score(sel)
    disc_hit = rule['discovery']['hit']
    pbp_hit = rule['pbp_support']['hit']
    fold_stable = rule['discovery']['fold_stable']
    if sc['n'] == 0:
        verdict = 'INCONCLUSIVE'
    elif sc['games'] >= 3 and (sc['hit'] < 0.97 or (pbp_hit is not None and pbp_hit < 0.97)):
        verdict = 'NOT CONFIRMED'
    elif (sc['games'] >= 3 and sc['hit'] >= 0.97 and disc_hit >= 0.97 and fold_stable
          and pbp_hit is not None and pbp_hit >= 0.97):
        verdict = 'CONFIRMED'
    else:
        verdict = 'INCONCLUSIVE'
    results.append({
        'id': rule['id'], 'label': rule['label'], 'variant_name': rule['variant_name'],
        'discovery': rule['discovery'], 'pbp_support': rule['pbp_support'],
        'holdout': sc, 'verdict': verdict,
    })

pol = frozen['combined_policy']
pol_sel = [r for r in ded if r['y'] is not None and
           any(match_rule(rule['spec'], r) for rule in frozen['rules']
               if rule['id'] in pol['rule_ids'])]
pol_sc = score(pol_sel)
pbp_hits = [rule['pbp_support']['hit'] for rule in frozen['rules']
            if rule['id'] in pol['rule_ids'] and rule['pbp_support']['hit'] is not None]
min_pbp = min(pbp_hits) if pbp_hits else None
if pol_sc['n'] == 0 or pol_sc['games'] < 3:
    pol_verdict = 'INCONCLUSIVE'
elif pol_sc['hit'] < 0.97 or (min_pbp is not None and min_pbp < 0.97):
    pol_verdict = 'NOT CONFIRMED'
else:
    pol_verdict = 'CONFIRMED'
results.append({
    'id': pol['id'], 'label': 'union of new P3 97%+ refill rules', 'variant_name': '+'.join(pol['rule_ids']),
    'discovery': {'hit': None, 'note': 'union'}, 'pbp_support': {'hit': min_pbp, 'note': 'min component PBP hit'},
    'holdout': pol_sc, 'verdict': pol_verdict,
})

out = {
    'holdout_raw_in_states': len(raw), 'holdout_dedup_rows': len(ded),
    'holdout_events': len(set(r['event_id'] for r in ded)),
    'holdout_finals': len(finals), 'bad_json_lines': bad,
    'holdout_et_dates': sorted(set(r['et_date'] for r in ded)),
    'results': results,
}
with open(f'{OUT}/holdout_eval_refill.json', 'w') as f:
    json.dump(out, f, indent=2)

for res in results:
    h = res['holdout']
    print(f"{res['id']:28s} disc {res['discovery'].get('hit')} pbp {res['pbp_support'].get('hit')} "
          f"holdout n={h['n']} g={h['games']} hit={h['hit']} -> {res['verdict']}")
