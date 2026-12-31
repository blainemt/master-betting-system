#!/usr/bin/env python3
"""GB200-013 refill-2 discovery red-team checks.

- Re-verdicts prior pass-0 (10) and refill-1 (14) frozen rules under stricter
  R2 criteria using corrected PBP recomputation + stored holdout summaries
  (does NOT read holdout raw states).
- Recomputes combined multiple-testing BH/Bonferroni across 121 + 138 + 141
  = 400 logged variants.
- Documents prior PBP discrepancy (pass-0 scan had a period-score reset bug;
  refill-1 scan matches refill-2 tracker exactly).
"""
import json, csv, os, collections, statistics
from live_features_r2 import load_states, match_rule

OUT = os.path.dirname(os.path.abspath(__file__))
BASE = '/workspace/master-betting/research'
LIVE = f'{BASE}/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
W0 = f'{BASE}/freebuff_runs/gb200_013_nhl_live_state_work'
W1 = f'{BASE}/freebuff_runs/gb200_013_refill1_nhl_live_state_work'

res = load_states([LIVE], max_date='2026-12-27')
ded = [r for r in res['ded'] if r.get('y') is not None]
for r in ded:
    d = r['et_date']
    r['fold'] = 'F1' if d <= '2026-12-12' else ('F2' if d <= '2026-12-18' else 'F3')

# ---- load prior rules ----
prior = []
p0f = json.load(open(f'{W0}/frozen_rules.json'))
p0h = {r['id']: r for r in json.load(open(f'{W0}/holdout_eval.json'))['results']}
p0d = {r['name']: r for r in csv.DictReader(open(f'{W0}/discovery_variant_ledger.csv'))}
for r in p0f['rules']:
    pl = r['period_label']
    p = int(pl[1:]) if pl.startswith('P') and pl[1:].isdigit() else 4
    spec = {'pmin': p, 'pmax': p, 'mop': r['margin_op'], 'mval': int(r['margin_val']),
            'tlo': float(r['tlo']), 'thi': float(r['thi'])}
    hold = p0h.get(r['id'], {}).get('holdout', {})
    prior.append({'pass': 'pass0', 'id': r['id'], 'name': r['variant_name'], 'label': r['label'],
                  'spec': spec, 'holdout': hold,
                  'price_proxy': p0d.get(r['variant_name'], {}).get('price_proxy', ''),
                  'prior_verdict': p0h.get(r['id'], {}).get('verdict'),
                  'stored_pbp': r.get('pbp_support', {})})

p1f = json.load(open(f'{W1}/frozen_rules_refill.json'))
p1h = {r['id']: r for r in json.load(open(f'{W1}/holdout_eval_refill.json'))['results']}
p1p = {r['rule_id']: r for r in csv.DictReader(open(f'{W1}/live_price_comparison_refill.csv'))}
for r in p1f['rules']:
    hold = p1h.get(r['id'], {}).get('holdout', {})
    prior.append({'pass': 'refill1', 'id': r['id'], 'name': r['variant_name'], 'label': r['label'],
                  'spec': r['spec'], 'holdout': hold,
                  'price_proxy': p1p.get(r['id'], {}).get('mean_spread_minus1_5_ask', ''),
                  'prior_verdict': p1h.get(r['id'], {}).get('verdict'),
                  'stored_pbp': r.get('pbp_support', {})})

pbp_prior = {r['id']: r for r in csv.DictReader(open(f'{OUT}/pbp_prior_ledger.csv'))}


def min_season(season_stats_json, min_games=10):
    if not season_stats_json:
        return None
    ss = json.loads(season_stats_json) if isinstance(season_stats_json, str) else season_stats_json
    hs = [v['hit'] for v in ss.values() if v.get('games', 0) >= min_games]
    return min(hs) if hs else None


def eval_disc(spec):
    sel = [r for r in ded if match_rule(spec, r)]
    n = len(sel)
    if n == 0:
        return {'n': 0, 'games': 0, 'hit': None, 'fold_stable': False, 'games_with_loss': 0}
    G = len(set(r['event_id'] for r in sel))
    hit = sum(r['y'] for r in sel) / n
    fstats = {}
    for f in ['F1', 'F2', 'F3']:
        fs = [r for r in sel if r['fold'] == f]
        if fs:
            fstats[f] = {'n': len(fs), 'games': len(set(r['event_id'] for r in fs)),
                         'hit': round(sum(r['y'] for r in fs) / len(fs), 4)}
    valid = [f for f, s in fstats.items() if s['games'] >= 5]
    stable = bool(len(valid) >= 2 and all(fstats[f]['hit'] >= 0.97 for f in valid))
    byg = collections.defaultdict(list)
    for r in sel:
        byg[r['event_id']].append(r['y'])
    return {'n': n, 'games': G, 'hit': round(hit, 4), 'fold_stable': stable,
            'games_with_loss': sum(1 for v in byg.values() if sum(v) < len(v)),
            'fold_stats': fstats}


def r2_verdict(d, pbp_hit, pbp_minss, hold):
    hn = hold.get('n') or 0
    hg = hold.get('games') or 0
    hh = hold.get('hit')
    if hn == 0 or hg == 0 or hh is None:
        return 'INCONCLUSIVE'
    pbp_ok = (pbp_hit is not None and pbp_hit >= 0.97 and
              (pbp_minss is None or pbp_minss >= 0.97))
    if hg >= 3 and (hh < 0.97 or (pbp_hit is not None and not pbp_ok)):
        return 'NOT CONFIRMED'
    if (hg >= 5 and hh >= 0.97 and d['hit'] is not None and d['hit'] >= 0.97
            and d['fold_stable'] and d['games'] >= 8 and pbp_hit is not None and pbp_ok):
        return 'CONFIRMED'
    return 'INCONCLUSIVE'


prior_out = []
for r in prior:
    d = eval_disc(r['spec'])
    p = pbp_prior.get(f"P{0 if r['pass'] == 'pass0' else 1}_{r['id']}" if False else '', {})
    # ids in pbp_prior are P0_<id> / R1_<id>
    key = ('P0_' + r['id']) if r['pass'] == 'pass0' else ('R1_' + r['id'])
    p = pbp_prior.get(key, {})
    ph = float(p['hit']) if p and p.get('hit') else None
    pms = min_season(p.get('season_stats')) if p else None
    v = r2_verdict(d, ph, pms, r['holdout'])
    stored_ph = (r.get('stored_pbp') or {}).get('hit')
    stored_pms = min_season((r.get('stored_pbp') or {}).get('season_stats'))
    prior_out.append({
        'pass': r['pass'], 'id': r['id'], 'name': r['name'], 'label': r['label'],
        'discovery': d,
        'pbp_recomputed': {'hit': ph, 'n_games': int(p['n_games']) if p and p.get('n_games') else 0,
                           'min_season': pms},
        'pbp_stored': {'hit': stored_ph, 'n_games': (r.get('stored_pbp') or {}).get('n_games'),
                       'min_season': stored_pms},
        'holdout': {'n': r['holdout'].get('n'), 'games': r['holdout'].get('games'),
                    'hit': r['holdout'].get('hit')},
        'price_proxy_discovery': r['price_proxy'],
        'prior_verdict': r['prior_verdict'], 'r2_verdict': v,
    })

# ---- combined multiple-testing across all 3 passes (400 variants) ----
l0 = list(csv.DictReader(open(f'{W0}/discovery_variant_ledger.csv')))
l1 = list(csv.DictReader(open(f'{W1}/refill_variant_ledger.csv')))
l2 = list(csv.DictReader(open(f'{OUT}/refill2_variant_ledger.csv')))
combined = []
for tag, rows in [('pass0', l0), ('refill1', l1), ('refill2', l2)]:
    for r in rows:
        pc = r.get('p_cons', '')
        if pc == '' or not r.get('n_snap') or int(r['n_snap']) == 0:
            continue
        combined.append({'pass': tag, 'name': r['name'], 'p_cons': float(pc),
                         'hit': float(r['hit']) if r.get('hit') not in ('', None) else None,
                         'n_snap': int(r['n_snap']), 'n_games': int(r['n_games'])})
M = len(combined)
order = sorted(combined, key=lambda x: x['p_cons'])
prev = 1.0
for i in range(M - 1, -1, -1):
    rank = i + 1
    q = min(prev, order[i]['p_cons'] * M / rank)
    order[i]['q_combined'] = q
    prev = q
for x in combined:
    x['bh_combined'] = bool(x['q_combined'] <= 0.10)
    x['bonf_combined'] = bool(x['p_cons'] <= 0.05 / M)
by_pass = {t: {'variants': sum(1 for x in combined if x['pass'] == t),
               'bh_combined_pass': sum(1 for x in combined if x['pass'] == t and x['bh_combined']),
               'bonf_combined_pass': sum(1 for x in combined if x['pass'] == t and x['bonf_combined'])}
           for t in ['pass0', 'refill1', 'refill2']}
mt = {
    'total_testable_variants': M,
    'by_pass': by_pass,
    'combined_bh_pass': sum(1 for x in combined if x['bh_combined']),
    'combined_bonf_pass': sum(1 for x in combined if x['bonf_combined']),
    'combined_bh_passing_names': [x['name'] for x in combined if x['bh_combined']],
    'min_p_by_pass': {t: min((x['p_cons'] for x in combined if x['pass'] == t), default=None)
                      for t in ['pass0', 'refill1', 'refill2']},
}

out = {
    'note': 'Prior rules re-verdict under R2 strict criteria. Holdout values are stored prior summaries; no raw holdout read.',
    'pbp_discrepancy': ('Pass-0 PBP scan reset scores at the start of each period (P3 rebound states '
                        'counted from 0-0); refill-1/refill-2 tracker streams cumulative score and '
                        'reproduces refill-1 stored PBP exactly (14/14 rules match). Use recomputed PBP.'),
    'prior_rules': prior_out,
    'combined_multiple_testing': mt,
}
with open(f'{OUT}/redteam_discovery_r2.json', 'w') as f:
    json.dump(out, f, indent=2)

print('PRIOR RULES R2 strict re-verdict:')
for r in prior_out:
    d = r['discovery']
    h = r['holdout']
    print(f"{r['pass']:7s} {r['id']:26s} disc {d['hit']} g={d['games']} fs={d['fold_stable']} "
          f"pbp {r['pbp_recomputed']['hit']} ms={r['pbp_recomputed']['min_season']} "
          f"hold n={h['n']} g={h['games']} hit={h['hit']} prior={r['prior_verdict']} -> {r['r2_verdict']}")
print('\nCOMBINED MT:', json.dumps({k: v for k, v in mt.items() if k != 'combined_bh_passing_names'}, indent=2))
print('combined BH passing:', mt['combined_bh_passing_names'])
