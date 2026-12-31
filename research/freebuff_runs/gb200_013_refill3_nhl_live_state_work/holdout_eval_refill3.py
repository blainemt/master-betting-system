#!/usr/bin/env python3
"""Single holdout scoring pass for frozen refill-3 rules.

Reads frozen_rules_refill3.json (sha256 verified), scores once on the
>=2026-12-28 capture files, writes holdout_eval_refill3.json.
"""
import json, hashlib, os
from live_features_r3 import load_states, match_rule

OUT = os.path.dirname(os.path.abspath(__file__))
FRZ = f'{OUT}/frozen_rules_refill3.json'
CAP = '/workspace/master-betting/research/live_game/capture'
HOLDOUT_FILES = [f'{CAP}/2026-12-28.jsonl', f'{CAP}/2026-12-29.jsonl',
                 f'{CAP}/2026-12-30.jsonl']

with open(FRZ) as f:
    frozen_text = f.read()
fsha = hashlib.sha256(frozen_text.encode()).hexdigest()
stored_sha = open(f'{OUT}/frozen_rules_refill3.sha256').read().strip()
assert fsha == stored_sha, (fsha, stored_sha)
frozen = json.loads(frozen_text)

paths = [p for p in HOLDOUT_FILES if os.path.exists(p)]
res = load_states(paths, min_date='2026-12-28')
raw, ded, finals, bad = res['raw_in'], res['ded'], res['finals'], res['bad']
print('holdout raw in-states', len(raw), 'dedup', len(ded),
      'events', len(set(r['event_id'] for r in ded)),
      'finals', len(finals), 'bad_json', bad,
      'dates', sorted(set(r['et_date'] for r in ded)))
missing = sorted(set(r['event_id'] for r in ded) - set(finals))
print('events missing final (excluded from scoring)', missing)
ded_y = [r for r in ded if r.get('y') is not None]


def score(sel):
    n = len(sel)
    if n == 0:
        return {'n': 0, 'games': 0, 'dates': 0, 'hit': None, 'hit_by2': None,
                'losses': 0, 'date_breakdown': {}, 'loss_events': {}}
    k = sum(r['y'] for r in sel)
    y2 = [r['y_by2'] for r in sel if r.get('y_by2') is not None]
    losses = [r for r in sel if r['y'] == 0]
    loss_events = {}
    for r in losses:
        eid = r['event_id']
        if eid not in loss_events:
            loss_events[eid] = {
                'event_id': eid, 'et_date': r['et_date'],
                'home': r.get('home_abbr'), 'away': r.get('away_abbr'),
                'snapshots_lost': 0,
                'example_state': f"P{r['period']} {int(r['sec_remaining'])}s "
                                 f"{r['home_score']}-{r['away_score']} ({r['lead_side']} led)",
            }
        loss_events[eid]['snapshots_lost'] += 1
    return {
        'n': n, 'games': len(set(r['event_id'] for r in sel)),
        'dates': len(set(r['et_date'] for r in sel)),
        'hit': round(k / n, 4),
        'hit_by2': round(sum(y2) / len(y2), 4) if y2 else None,
        'losses': n - k,
        'date_breakdown': {
            d: {'n': sum(1 for r in sel if r['et_date'] == d),
                'games': len(set(r['event_id'] for r in sel if r['et_date'] == d)),
                'hit': round(sum(r['y'] for r in sel if r['et_date'] == d) /
                             max(1, sum(1 for r in sel if r['et_date'] == d)), 4)}
            for d in sorted(set(r['et_date'] for r in sel))},
        'loss_events': loss_events,
    }


results = []
for rule in frozen['rules']:
    sel = [r for r in ded_y if match_rule(rule['spec'], r)]
    sc = score(sel)
    disc = rule['discovery']
    pp = rule['pbp_support']
    pbp_eff = pp.get('hit')
    pbp_min = pp.get('min_season')
    pbp_available = pbp_eff is not None
    if sc['n'] == 0:
        verdict = 'INCONCLUSIVE'
    elif sc['games'] >= 3 and (
            sc['hit'] < 0.97 or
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
        'id': rule['id'], 'label': rule['label'],
        'variant_name': rule['variant_name'],
        'discovery': disc, 'pbp_support': pp,
        'pbp_effective': {'hit': pbp_eff, 'min_season': pbp_min,
                          'available': pbp_available},
        'holdout': sc, 'verdict': verdict,
    })

out = {
    'frozen_sha256': fsha,
    'holdout_files': [os.path.basename(p) for p in paths],
    'holdout_raw_in_states': len(raw),
    'holdout_dedup_rows': len(ded),
    'holdout_events': len(set(r['event_id'] for r in ded)),
    'holdout_finals': len(finals),
    'bad_json_lines': bad,
    'holdout_et_dates': sorted(set(r['et_date'] for r in ded)),
    'results': results,
}
with open(f'{OUT}/holdout_eval_refill3.json', 'w') as f:
    json.dump(out, f, indent=2)

print('frozen sha', fsha)
for res_ in results:
    h = res_['holdout']
    print(f"{res_['id']:40s} disc {res_['discovery']['hit']}/{res_['discovery']['n_games']}g "
          f"pbp {res_['pbp_effective']['hit']} hold n={h['n']:3d} g={h['games']:2d} "
          f"hit={h['hit']} losses={h['losses']} -> {res_['verdict']}")
