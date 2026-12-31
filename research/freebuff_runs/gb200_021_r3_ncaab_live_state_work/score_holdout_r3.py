#!/usr/bin/env python3
"""GB200-021-R3 NCAAB E_live_state refill pass 3: single holdout scoring pass.
Reads frozen rules/models written before any holdout read. Holdout = ET dates
2026-12-28..2026-12-29 (capture files 2026-12-28/29.jsonl; y / y_1h known).
"""
import json, os, math
from collections import Counter
import numpy as np
import pandas as pd
from common_r3 import (cluster_metrics, apply_state_spec, apply_price_spec,
                       prepare_quotes_r3, STATE_KEEP)
from model_r3 import predict_logit

HERE = os.path.dirname(os.path.abspath(__file__))
s, q = prepare_quotes_r3(HERE)
hold = s[(s['is_holdout'] == 1) & (s['y'] >= 0)].copy()
hold_p1 = hold[(hold['period'] == 1) & (hold['y_1h'] >= 0)].copy()
hold_q = q[q['is_holdout'] == 1].copy()
print('holdout states', len(hold), 'events', hold['event_id'].nunique(),
      '| P1 1H states', len(hold_p1), 'events', hold_p1['event_id'].nunique(),
      '| dates', sorted(hold['et_date'].unique()))

frozen_state = json.load(open(f'{HERE}/results/frozen_state_rules_r3.json'))['rules']
frozen_price = json.load(open(f'{HERE}/results/frozen_price_rules_r3.json'))['variants']
models = json.load(open(f'{HERE}/results/models_r3.json'))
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
    base = hold_p1 if r.get('outcome') == '1h' else hold
    ycol = 'y_1h' if r.get('outcome') == '1h' else 'y'
    sub = base[apply_state_spec(base, r['spec'])]
    n = len(sub); hits = int(sub[ycol].sum())
    first = sub.groupby('event_id', sort=False).head(1)
    gn = len(first); gh = int(first[ycol].sum())
    hit = round(hits / n, 6) if n else None
    ghit = round(gh / gn, 6) if gn else None
    if r.get('neg_control'):
        verdict = 'NOT CONFIRMED'
    elif gn < 10:
        verdict = 'INCONCLUSIVE'
    elif n > 0 and hits / n >= 0.97 and gn > 0 and gh / gn >= 0.97:
        verdict = 'CONFIRMED'
    else:
        verdict = 'NOT CONFIRMED'
    state_results.append(dict(
        rule=r['rule'], family=r['family'], outcome=r.get('outcome', 'fg'),
        neg_control=bool(r.get('neg_control')),
        discovery_n=r['discovery_n'], discovery_hit=r['discovery_hit'],
        discovery_games=r['discovery_games'], discovery_folds=r['discovery_folds'],
        discovery_bh_q=r['discovery_bh_q'],
        holdout_n=n, holdout_hits=hits, holdout_hit=hit,
        holdout_games=gn, holdout_game_hits=gh, holdout_game_hit=ghit,
        holdout_state_win=round(float(sub[ycol].mean()), 4) if n else None,
        holdout_wilson_lb_state=(None if not n else round(wilson_lower(hits, n), 6)),
        holdout_wilson_lb_game=(None if not gn else round(wilson_lower(gh, gn), 6)),
        verdict=verdict))
vc = Counter(x['verdict'] for x in state_results)
print('\n--- Frozen state rules on holdout ---')
print('verdicts:', dict(vc))
print('1H outcome rules:', sum(1 for x in state_results if x['outcome'] == '1h'))
for x in sorted(state_results, key=lambda z: (z['neg_control'], z['holdout_n']), reverse=True)[:20]:
    print(f"{x['rule']:58s} D n={x['discovery_n']:5d} hit={x['discovery_hit']:.4f} | "
          f"H n={x['holdout_n']:5d} hit={x['holdout_hit']} g={x['holdout_games']:3d} "
          f"ghit={x['holdout_game_hit']} -> {x['verdict']}")
ncf = [x for x in state_results if x['verdict'] == 'NOT CONFIRMED' and not x['neg_control']]
print('non-negative NOT CONFIRMED:', [(x['rule'], x['holdout_n'], x['holdout_hit'], x['holdout_games']) for x in ncf][:15])
inc = [x for x in state_results if x['verdict'] == 'INCONCLUSIVE']
print('INCONCLUSIVE:', [(x['rule'], x['holdout_n'], x['holdout_hit'], x['holdout_games']) for x in inc][:15])

# ---------- 2) frozen price rules on holdout ----------
q_h = hold_q[hold_q['lead_match'] & hold_q['two_sided']].copy()
print('\nholdout leader two-sided quote rows: FG ML',
      int((q_h['series'] == 'KXNCAAMBGAME').sum()),
      'FG SPR', int((q_h['series'] == 'KXNCAAMBSPREAD').sum()),
      '1H ML', int((q_h['series'] == 'KXNCAAMB1H').sum()),
      '1H SPR', int((q_h['series'] == 'KXNCAAMB1HSPREAD').sum()),
      'events', q_h['event_id'].nunique())

# frozen logistic models on holdout quote rows
q_h['win_prob'] = np.nan
m_ml = q_h['series'] == 'KXNCAAMBGAME'
if m_ml.any():
    q_h.loc[m_ml, 'win_prob'] = predict_logit(q_h.loc[m_ml], models['fg_win'])
m_1ml = q_h['series'] == 'KXNCAAMB1H'
if m_1ml.any():
    q_h.loc[m_1ml, 'win_prob'] = predict_logit(q_h.loc[m_1ml], models['h1_win'])
q_h['cover_prob'] = np.nan
m_spr = (q_h['series'] == 'KXNCAAMBSPREAD') & q_h['floor_strike'].notna()
if m_spr.any():
    q_h.loc[m_spr, 'cover_prob'] = predict_logit(q_h.loc[m_spr], models['fg_cover'])
m_1spr = (q_h['series'] == 'KXNCAAMB1HSPREAD') & q_h['floor_strike'].notna()
if m_1spr.any():
    q_h.loc[m_1spr, 'cover_prob'] = predict_logit(q_h.loc[m_1spr], models['h1_cover'])
spread_mask = q_h['series'].isin(['KXNCAAMBSPREAD', 'KXNCAAMB1HSPREAD'])
q_h['model_prob'] = np.where(spread_mask, q_h['cover_prob'], q_h['win_prob'])
print('holdout model coverage: ML', round(float(q_h.loc[m_ml, 'win_prob'].notna().mean()), 3),
      'SPR', round(float(q_h.loc[m_spr, 'cover_prob'].notna().mean()), 3),
      '1H ML', round(float(q_h.loc[m_1ml, 'win_prob'].notna().mean()), 3),
      '1H SPR', round(float(q_h.loc[m_1spr, 'cover_prob'].notna().mean()), 3))

price_results = []
for v in frozen_price:
    kind = v['kind']
    sub = apply_price_spec(q_h, v['spec'])
    if kind in ('ml1h', 'spread1h'):
        sub = sub[sub['y_1h'] >= 0]
    if kind in ('spread', 'spread1h'):
        sub = sub[sub['floor_strike'].notna()]
    m = cluster_metrics(sub, v['label'], v['family'], kind)
    if m is None:
        m = dict(label=v['label'], family=v['family'], kind=kind, n=0, games=0,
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
        label=v['label'], family=v['family'], kind=kind,
        discovery_n=v['discovery_n'], discovery_hit=v['discovery_hit'],
        discovery_ask=v['discovery_ask'], discovery_edge_pp=v['discovery_edge_pp'],
        discovery_roi_post_pct=v['discovery_roi_post_pct'],
        discovery_bh_q=v['discovery_bh_q'], discovery_folds=v['discovery_folds'],
        holdout=m, holdout_pos=holdout_pos, disc_ok=disc_ok, verdict=verdict))

vc2 = Counter(x['verdict'] for x in price_results)
print('\n--- Frozen price rules on holdout ---')
print('verdicts:', dict(vc2))
for x in sorted(price_results, key=lambda z: (-(z['holdout']['n'] or 0)))[:25]:
    h = x['holdout']
    print(f"{x['label']:48s} D n={x['discovery_n']:4d} edge={x['discovery_edge_pp']:7.2f} | "
          f"H n={h['n']:4d} hit={h['hit']} ask={h['ask']} edge={h['edge_pp']} "
          f"post={h['roi_post_pct']} p={h['p_game']} -> {x['verdict']}")
print('CONFIRMED rows:')
for x in price_results:
    if x['verdict'] == 'CONFIRMED':
        h = x['holdout']
        print(f"  {x['label']:48s} D n={x['discovery_n']} edge={x['discovery_edge_pp']} folds={x['discovery_folds']} q={x['discovery_bh_q']:.3g} | H n={h['n']} hit={h['hit']} ask={h['ask']} edge={h['edge_pp']} p={h['p_game']}")
print('NOT CONFIRMED with holdout n>=10:')
for x in price_results:
    if x['verdict'] == 'NOT CONFIRMED' and (x['holdout']['n'] or 0) >= 10:
        h = x['holdout']
        print(f"  {x['label']:48s} D n={x['discovery_n']} edge={x['discovery_edge_pp']} q={x['discovery_bh_q']:.3g} | H n={h['n']} hit={h['hit']} ask={h['ask']} edge={h['edge_pp']} post={h['roi_post_pct']} p={h['p_game']}")

# ---------- 3) holdout base diagnostics ----------
def diag(kind, mask, label):
    return cluster_metrics(q_h[mask], label, 'diag', kind)


serml = q_h['series'] == 'KXNCAAMBGAME'
serspr = q_h['series'] == 'KXNCAAMBSPREAD'
ser1ml = q_h['series'] == 'KXNCAAMB1H'
ser1spr = q_h['series'] == 'KXNCAAMB1HSPREAD'
base_diag = dict(
    holdout_state_rows=len(hold), holdout_events=int(hold['event_id'].nunique()),
    holdout_1h_state_rows=len(hold_p1), holdout_1h_events=int(hold_p1['event_id'].nunique()),
    holdout_quote_rows=int(len(q_h)),
    all_state_holdout_leader_win=round(float(hold['y'].mean()), 6),
    all_1h_state_holdout_leader_win=round(float(hold_p1['y_1h'].mean()), 6),
    ml_80_95_all=diag('ml', serml & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95), 'diag'),
    spr_80_95_all=diag('spread', serspr & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95), 'diag'),
    spr_80_95_tight=diag('spread', serspr & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) & (q_h['width'] <= 0.05), 'diag'),
    oneh_ml_80_95_all=diag('ml1h', ser1ml & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95), 'diag'),
    oneh_ml_80_95_tight=diag('ml1h', ser1ml & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) & (q_h['width'] <= 0.05), 'diag'),
    oneh_spr_80_95_all=diag('spread1h', ser1spr & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) & q_h['floor_strike'].notna(), 'diag'),
    oneh_spr_80_95_tight=diag('spread1h', ser1spr & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) & (q_h['width'] <= 0.05) & q_h['floor_strike'].notna(), 'diag'),
    model_ml_80_95_lr_prob95=diag('ml', serml & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) & (q_h['model_prob'] >= 0.95), 'diag'),
    model_spr_80_95_tight_lr_prob95=diag('spread', serspr & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) & (q_h['width'] <= 0.05) & (q_h['model_prob'] >= 0.95), 'diag'),
)
print('\nbase diag:', {k: (v if not isinstance(v, dict) else
                           {kk: v[kk] for kk in ['n', 'hit', 'ask', 'edge_pp', 'roi_post_pct', 'p_game']})
                      for k, v in base_diag.items() if isinstance(v, dict)})

# ---------- 4) live-price coverage of selected confirmed 97%+ state regions ----------
spec_map = {r['rule']: r['spec'] for r in frozen_state}
coverage_rules = [r for r in state_results if r['verdict'] == 'CONFIRMED'][:18]
coverage = []
for r in coverage_rules:
    r = dict(r, spec=spec_map[r['rule']])
    kind = 'ml1h' if r['outcome'] == '1h' else 'ml'
    sub_m = q_h[(q_h['series'] == ('KXNCAAMB1H' if r['outcome'] == '1h' else 'KXNCAAMBGAME')) &
                (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) & apply_state_spec(q_h, r['spec'])]
    sub_s_series = 'KXNCAAMB1HSPREAD' if r['outcome'] == '1h' else 'KXNCAAMBSPREAD'
    sub_s = q_h[(q_h['series'] == sub_s_series) & (q_h['ya'] >= 0.80) & (q_h['ya'] <= 0.95) &
                q_h['floor_strike'].notna() & apply_state_spec(q_h, r['spec'])]
    mm = cluster_metrics(sub_m, 'cov', 'cov', kind) if len(sub_m) else None
    ms = cluster_metrics(sub_s, 'cov', 'cov', 'spread1h' if r['outcome'] == '1h' else 'spread') if len(sub_s) else None
    coverage.append(dict(rule=r['rule'], outcome=r['outcome'],
                         holdout_state_n=r['holdout_n'], holdout_state_hit=r['holdout_hit'],
                         ml_80_95=(None if mm is None else {k: mm[k] for k in ['n', 'games', 'hit', 'ask', 'edge_pp', 'roi_post_pct', 'p_game']}),
                         spr_80_95=(None if ms is None else {k: ms[k] for k in ['n', 'games', 'hit', 'ask', 'edge_pp', 'roi_post_pct', 'p_game']})))
print('\ncoverage of selected confirmed R3 rules (holdout live 80-95):')
for c in coverage[:10]:
    print(f"  {c['rule']:55s} state {c['holdout_state_hit']} | ML {c['ml_80_95']} | SPR {c['spr_80_95']}")

out = dict(
    holdout_dates=sorted(hold['et_date'].unique().tolist()),
    holdout_state_rows=len(hold),
    holdout_events=int(hold['event_id'].nunique()),
    holdout_leader_quote_rows=int(len(q_h)),
    state_rule_results=state_results,
    price_rule_results=price_results,
    base_diag=base_diag,
    coverage=coverage,
    state_verdict_counts=dict(vc),
    price_verdict_counts=dict(vc2),
)
json.dump(out, open(f'{HERE}/results/holdout_results_r3.json', 'w'), indent=1, default=str)
print('\nsaved holdout_results_r3.json')
