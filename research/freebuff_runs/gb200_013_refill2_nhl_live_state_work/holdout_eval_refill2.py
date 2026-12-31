#!/usr/bin/env python3
"""Score frozen refill-2 rules ONCE on holdout NHL live states.

Holdout = ET slate dates 2026-12-28 and 2026-12-29 (capture jsonl, read-only).
Run only after frozen_rules_refill2.json exists.
"""
import json, os, collections, hashlib
from live_features_r2 import load_states, match_rule

OUT = os.path.dirname(os.path.abspath(__file__))
BASE = '/workspace/master-betting/research'
CAP = [f'{BASE}/live_game/capture/2026-12-28.jsonl',
       f'{BASE}/live_game/capture/2026-12-29.jsonl']

frozen = json.load(open(f'{OUT}/frozen_rules_refill2.json'))
fsha = hashlib.sha256(open(f'{OUT}/frozen_rules_refill2.json', 'rb').read()).hexdigest()

res = load_states(CAP, min_date='2026-12-28', max_date='2026-12-29')
raw, ded, finals, bad = res['raw_in'], res['ded'], res['finals'], res['bad']
print('holdout raw in-states', len(raw), 'dedup', len(ded), 'finals', len(finals),
      'events', len(set(r['event_id'] for r in ded)),
      'dates', sorted(set(r['et_date'] for r in ded)), 'bad', bad)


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
    sel = [r for r in ded if r.get('y') is not None and match_rule(rule['spec'], r)]
    sc = score(sel)
    disc = rule['discovery']
    pp = rule['pbp_support']
    pbp_eff = pp.get('hit')
    pbp_min = pp.get('min_season')
    pbp_note = None
    if pbp_eff is None and pp.get('proxy'):
        pbp_eff = pp['proxy'].get('hit')
        pbp_min = pp['proxy'].get('min_season')
        pbp_note = pp['proxy'].get('note')
    pbp_available = pbp_eff is not None
    if sc['n'] == 0:
        verdict = 'INCONCLUSIVE'
    elif sc['games'] >= 3 and (sc['hit'] < 0.97 or
                               (pbp_available and (pbp_eff < 0.97 or
                                                   (pbp_min is not None and pbp_min < 0.97)))):
        verdict = 'NOT CONFIRMED'
    elif (sc['games'] >= 5 and sc['hit'] >= 0.97 and disc['hit'] >= 0.97
          and disc['fold_stable'] and disc['n_games'] >= 8
          and pbp_available and pbp_eff >= 0.97
          and (pbp_min is None or pbp_min >= 0.97)):
        verdict = 'CONFIRMED'
    else:
        verdict = 'INCONCLUSIVE'
    results.append({
        'id': rule['id'], 'label': rule['label'], 'variant_name': rule['variant_name'],
        'discovery': disc, 'pbp_support': pp,
        'pbp_effective': {'hit': pbp_eff, 'min_season': pbp_min,
                          'available': pbp_available, 'note': pbp_note},
        'holdout': sc, 'verdict': verdict,
    })

out = {
    'frozen_sha256': fsha,
    'holdout_raw_in_states': len(raw), 'holdout_dedup_rows': len(ded),
    'holdout_events': len(set(r['event_id'] for r in ded)),
    'holdout_finals': len(finals), 'bad_json_lines': bad,
    'holdout_et_dates': sorted(set(r['et_date'] for r in ded)),
    'results': results,
}
with open(f'{OUT}/holdout_eval_refill2.json', 'w') as f:
    json.dump(out, f, indent=2)

print('frozen sha', fsha)
for res_ in results:
    h = res_['holdout']
    print(f"{res_['id']:26s} disc {res_['discovery']['hit']} pbp {res_['pbp_effective']['hit']} "
          f"hold n={h['n']:3d} g={h['games']:2d} hit={h['hit']} losses={h['losses']} -> {res_['verdict']}")
