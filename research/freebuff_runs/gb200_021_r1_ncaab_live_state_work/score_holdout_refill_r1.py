#!/usr/bin/env python3
"""GB200-021-R1 NCAAB E_live_state refill pass 1: single holdout scoring pass.
Reads frozen rules/models written before any holdout read. Holdout = ET dates
2026-12-28..2026-12-29 (capture files 2026-12-28/29.jsonl; y known).
"""
import json, os, math
import numpy as np
import pandas as pd
from common_r1 import (FOLDS, cluster_metrics, add_state_keys, apply_state_spec,
                       apply_price_spec, prepare_quotes, cushion_bucket, time_bucket)

HERE = os.path.dirname(os.path.abspath(__file__))
s, q = prepare_quotes(HERE)
s = s[s['period'] >= 1].copy()
hold_s = s[(s['is_holdout'] == 1) & (s['y'] >= 0)].copy()
hold_q = q[q['is_holdout'] == 1].copy()
print('holdout states', len(hold_s), 'events', hold_s['event_id'].nunique(),
      'dates', sorted(hold_s['et_date'].unique()))

frozen_state = json.load(open(f'{HERE}/results/frozen_state_rules_refill.json'))['rules']
frozen_price = json.load(open(f'{HERE}/results/frozen_price_rules_refill.json'))['variants']
st_model = json.load(open(f'{HERE}/results/state_model_full.json'))
cv_model = json.load(open(f'{HERE}/results/cover_model_full.json'))
print('frozen state', len(frozen_state), 'frozen price', len(frozen_price))


def wilson_lower(h, n, z=1.96):
    if n == 0:
        return 0.0
    p = h / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - m) / d


# ---------- 1) frozen state rules on holdout ----------
state_results = []
for r in frozen_state:
    sub = hold_s[apply_state_spec(hold_s, r['spec'])]
    n = len(sub); hits = int(sub['y'].sum())
    first = sub.groupby('event_id', sort=False).head(1)
    gn = len(first); gh = int(first['y'].sum())
    hit = round(hits / n, 6) if n else None
    ghit = round(gh / gn, 6) if gn else None
    if gn < 10:
        verdict = 'INCONCLUSIVE'
    elif r.get('neg_control'):
        verdict = 'NOT CONFIRMED'
    elif n > 0 and hits / n >= 0.97 and gn > 0 and gh / gn >= 0.97:
        verdict = 'CONFIRMED'
    else:
        verdict = 'NOT CONFIRMED'
    state_results.append(dict(
        rule=r['rule'], family=r['family'], neg_control=bool(r.get('neg_control')),
        discovery_n=r['discovery_n'], discovery_hit=r['discovery_hit'],
        discovery_games=r['discovery_games'], discovery_folds=r['discovery_folds'],
        discovery_bh_q=r['discovery_bh_q'],
        holdout_n=n, holdout_hits=hits, holdout_hit=hit,
        holdout_games=gn, holdout_game_hits=gh, holdout_game_hit=ghit,
        holdout_wilson_lb_state=(None if not n else round(wilson_lower(hits, n), 6)),
        holdout_wilson_lb_game=(None if not gn else round(wilson_lower(gh, gn), 6)),
        verdict=verdict))
from collections import Counter
vc = Counter(x['verdict'] for x in state_results)
print('\n--- Frozen state rules on holdout ---')
print('verdicts:', dict(vc))
for x in sorted(state_results, key=lambda z: (z['neg_control'], z['holdout_n']), reverse=False)[:12]:
    print(f"{x['rule']:62s} D n={x['discovery_n']:5d} hit={x['discovery_hit']:.4f} | "
          f"H n={x['holdout_n']:5d} hit={x['holdout_hit']} g={x['holdout_games']:3d} "
          f"ghit={x['holdout_game_hit']} -> {x['verdict']}")
# show any NOT CONFIRMED non-negative rules
ncf = [x for x in state_results if x['verdict'] == 'NOT CONFIRMED' and not x['neg_control']]
print('non-negative NOT CONFIRMED:', [(x['rule'], x['holdout_n'], x['holdout_hit'], x['holdout_games']) for x in ncf][:10])

# ---------- 2) frozen price rules on holdout ----------
q_h = hold_q[hold_q['lead_match'] & hold_q['two_sided']].copy()
print('\nholdout leader two-sided quote rows: ML',
      int((q_h['series'] == 'KXNCAAMBGAME').sum()),
      'SPR', int((q_h['series'] == 'KXNCAAMBSPREAD').sum()),
      'events', q_h['event_id'].nunique())

# apply frozen full discovery models
qh2 = add_state_keys(q_h)
q_h['state_prob'] = [st_model['table'].get(k, st_model['p0']) for k in qh2['skey'].values]
p = q_h['period'].astype(int)
pgrp = np.where(p == 1, 'P1', np.where(p == 2, 'P2', 'OT'))
cb = q_h['cushion'].map(cushion_bucket).values
tb = q_h['state_sec'].map(lambda x: time_bucket(x, 2)).values
q_h['cover_prob'] = [cv_model['table'].get(f'{pgrp[i]}|{cb[i]}|{tb[i]}', cv_model['p0'])
                     for i in range(len(q_h))]

price_results = []
for v in frozen_price:
    sub = apply_price_spec(q_h, v['spec'])
    m = cluster_metrics(sub, v['label'], v['family'], v['kind'])
    if m is None:
        m = dict(label=v['label'], family=v['family'], kind=v['kind'], n=0, games=0,
                 dates=0, hit=None, ask=None, edge_pp=None, roi_pre_pct=None,
                 roi_post_pct=None, p_game=None, p_date=None, fold_pass=0, fold_n=0)
    n = m['n']
    dfp, dfn = map(int, str(v['discovery_folds']).split('/')) if '/' in str(v['discovery_folds']) else (0, 0)
    holdout_pos = bool(n >= 10 and m['edge_pp'] is not None and m['edge_pp'] > 0 and m['p_game'] <= 0.05)
    disc_ok = bool(v['discovery_edge_pp'] > 0 and v['discovery_bh_q'] <= 0.10 and dfp >= max(1, dfn - 1))
    if n < 10:
        verdict = 'INCONCLUSIVE'
    elif holdout_pos and disc_ok:
        verdict = 'CONFIRMED'
    else:
        verdict = 'NOT CONFIRMED'
    price_results.append(dict(
        label=v['label'], family=v['family'], kind=v['kind'],
        discovery_n=v['discovery_n'], discovery_hit=v['discovery_hit'],
        discovery_ask=v['discovery_ask'], discovery_edge_pp=v['discovery_edge_pp'],
        discovery_roi_post_pct=v['discovery_roi_post_pct'],
        discovery_bh_q=v['discovery_bh_q'], discovery_folds=v['discovery_folds'],
        holdout=m, holdout_pos=holdout_pos, disc_ok=disc_ok, verdict=verdict))

vc2 = Counter(x['verdict'] for x in price_results)
print('\n--- Frozen price rules on holdout ---')
print('verdicts:', dict(vc2))
for x in sorted(price_results, key=lambda z: (-(z['holdout']['n'] or 0)))[:18]:
    h = x['holdout']
    print(f"{x['label']:48s} D n={x['discovery_n']:4d} edge={x['discovery_edge_pp']:7.2f} | "
          f"H n={h['n']:4d} hit={h['hit']} ask={h['ask']} edge={h['edge_pp']} "
          f"post={h['roi_post_pct']} p={h['p_game']} -> {x['verdict']}")
print('CONFIRMED rows:')
for x in price_results:
    if x['verdict'] == 'CONFIRMED':
        h = x['holdout']
        print(f"  {x['label']:48s} D n={x['discovery_n']} edge={x['discovery_edge_pp']} folds={x['discovery_folds']} q={x['discovery_bh_q']:.3g} | H n={h['n']} hit={h['hit']} ask={h['ask']} edge={h['edge_pp']} p={h['p_game']}")
print('STALE rows:')
for x in price_results:
    if 'stale' in x['label']:
        h = x['holdout']
        print(f"  {x['label']:48s} D n={x['discovery_n']} edge={x['discovery_edge_pp']} q={x['discovery_bh_q']:.3g} | H n={h['n']} hit={h['hit']} ask={h['ask']} edge={h['edge_pp']} p={h['p_game']} -> {x['verdict']}")

# ---------- 3) holdout base diagnostics ----------
def diag(kind, mask, label):
    sub = q_h[mask]
    m = cluster_metrics(sub, label, 'diag', kind)
    return m


serml = q_h['series'] == 'KXNCAAMBGAME'
serspr = q_h['series'] == 'KXNCAAMBSPREAD'
base_diag = dict(
    holdout_state_rows=len(hold_s), holdout_events=int(hold_s['event_id'].nunique()),
    holdout_quote_rows=int(len(q_h)),
    all_state_holdout_leader_win=round(float(hold_s['y'].mean()), 6),
    ml_80_95_all=diag('ml', serml & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95), 'diag'),
    ml_80_95_tight=diag('ml', serml & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) & (q_h['width'] <= 0.05), 'diag'),
    ml_80_95_stale120=diag('ml', serml & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) & (q_h['state_age_s'] > 120), 'diag'),
    spr_80_95_all=diag('spread', serspr & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95), 'diag'),
    spr_80_95_tight=diag('spread', serspr & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) & (q_h['width'] <= 0.05), 'diag'),
    spr_80_95_tight_stale120=diag('spread', serspr & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) & (q_h['width'] <= 0.05) & (q_h['state_age_s'] > 120), 'diag'),
)
print('\nbase diag:', {k: (v if not isinstance(v, dict) else
                           {kk: v[kk] for kk in ['n', 'hit', 'ask', 'edge_pp', 'roi_post_pct', 'p_game']})
                      for k, v in base_diag.items() if isinstance(v, dict)})

out = dict(
    holdout_dates=sorted(hold_s['et_date'].unique().tolist()),
    holdout_state_rows=len(hold_s),
    holdout_events=int(hold_s['event_id'].nunique()),
    holdout_leader_quote_rows=int(len(q_h)),
    state_rule_results=state_results,
    price_rule_results=price_results,
    base_diag=base_diag,
    state_verdict_counts=dict(vc),
    price_verdict_counts=dict(vc2),
)
json.dump(out, open(f'{HERE}/results/holdout_results_refill.json', 'w'), indent=1, default=str)
print('\nsaved holdout_results_refill.json')
