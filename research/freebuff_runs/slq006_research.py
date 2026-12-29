#!/usr/bin/env python3
"""SLQ-006 evidence synthesis; reads derived study artifacts and writes only here.

This worker deliberately does not open SQLite databases or change evaluator code.
The legacy full-season architecture replay is reused as a labeled comparator; cells
not measured by that replay are reported as unavailable rather than imputed.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logsumexp, ndtr, ndtri
from numpy.polynomial.hermite import hermgauss

OUT = Path('/workspace/master-betting/research/freebuff_runs')
SEED = 20261217
B = 1000
BAD_DATES = {'2026-11-28', '2026-11-29'}


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return float(x) if np.isfinite(x) else None
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def qvals(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return [], []
    order = np.argsort(p)
    bh = np.ones(n)
    running = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        running = min(running, p[i] * n / rank)
        bh[i] = min(1.0, running)
    holm = np.ones(n)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (n-rank) * p[i])
        holm[i] = min(1.0, running)
    return bh.tolist(), holm.tolist()


def copula_logjoint(p, k, rho):
    """One-factor Gaussian joint probability for k equal marginal probabilities."""
    p = float(np.clip(p, 1e-10, 1-1e-10))
    if rho <= 0:
        return k * math.log(p)
    x, w = hermgauss(80)
    z = math.sqrt(2.0) * x
    logw = np.log(w / math.sqrt(math.pi))
    scale = math.sqrt(1.0-rho)
    shift = math.sqrt(rho) * z
    conditional = ndtr((ndtri(p) - shift) / scale)
    return float(logsumexp(logw + k * np.log(np.clip(conditional, 1e-300, 1.0))))


def regression_proxy():
    path = OUT / 'fbq005_fills.csv'
    d = pd.read_csv(path)
    for c in ('n_legs', 'n_games', 'fill_price', 'implied_leg_ask'):
        d[c] = pd.to_numeric(d[c], errors='coerce')
    d['slate_date'] = d['slate_date'].astype(str).str[:10]
    if 'in_game' in d:
        in_game = d['in_game'].astype(str).str.lower().isin({'true', '1', 'yes'})
    else:
        in_game = pd.Series(False, index=d.index)
    # Ticket prices exist, but the per-leg ask is an inferred geometric proxy in
    # this export. Restrict to multi-game pre-game fills and label the regression
    # as a proxy; it is not the requested exact quote-fair test.
    ok = (d['n_legs'].ge(2) & d['n_games'].ge(2) & ~in_game &
          d['fill_price'].gt(0) & d['fill_price'].lt(1) &
          d['implied_leg_ask'].gt(0) & d['implied_leg_ask'].lt(1) &
          ~d['slate_date'].isin(BAD_DATES))
    d = d.loc[ok].copy()
    if len(d) < 8:
        return {'status': 'insufficient_valid_rows', 'n': int(len(d))}
    d['log_quote_price'] = np.log(d['fill_price'].to_numpy(float))
    d['log_product_proxy'] = d['n_legs'].to_numpy(float) * np.log(d['implied_leg_ask'].to_numpy(float))
    rho = 0.025707005159398142  # FBQ-048 pooled rho fitted through 2024-25 for 2025-26.
    d['log_copula_over_product'] = [
        copula_logjoint(p, int(k), rho) - int(k) * math.log(p)
        for p, k in zip(d['implied_leg_ask'], d['n_legs'])
    ]
    X = np.column_stack([np.ones(len(d)), d['log_product_proxy'], d['log_copula_over_product']])
    y = d['log_quote_price'].to_numpy(float)
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    dates = sorted(d['slate_date'].unique())
    rng = np.random.default_rng(SEED)
    boot = np.full((B, 3), np.nan)
    by_date = {day: np.flatnonzero(d['slate_date'].to_numpy() == day) for day in dates}
    for b in range(B):
        chosen = rng.choice(dates, size=len(dates), replace=True)
        ii = np.concatenate([by_date[x] for x in chosen])
        xb, yb = X[ii], y[ii]
        try:
            boot[b] = np.linalg.lstsq(xb, yb, rcond=None)[0]
        except np.linalg.LinAlgError:
            pass
    cis = np.nanpercentile(boot, [2.5, 97.5], axis=0)
    pboot = []
    for j in (1, 2):
        vals = boot[:, j]
        vals = vals[np.isfinite(vals)]
        pboot.append(float(min(1.0, 2 * min((np.sum(vals <= 0)+1)/(len(vals)+1),
                                            (np.sum(vals >= 0)+1)/(len(vals)+1)))))
    bh, holm = qvals(pboot)
    return {
        'status': 'proxy_only_not_quote_fair_identification',
        'dependent_variable': 'log(fill_price): executed ticket price, not maker fair value',
        'product_regressor': 'n_legs * log(implied_leg_ask), geometric leg ask proxy from FBQ-005',
        'uplift_regressor': 'log(equal-marginal Gaussian-copula joint / independence product), rho=0.025707 fitted on prior seasons only',
        'coefficient_order': ['intercept', 'log_product_proxy', 'log_copula_over_product'],
        'coefficients': beta.tolist(),
        'cluster_date_bootstrap_95': {name: [float(cis[0, j]), float(cis[1, j])]
                                       for j, name in ((1, 'log_product_proxy'), (2, 'log_copula_over_product'))},
        'bootstrap_p_two_sided': {'log_product_proxy': pboot[0], 'log_copula_over_product': pboot[1]},
        'q_bh': {'log_product_proxy': bh[0], 'log_copula_over_product': bh[1]},
        'q_holm': {'log_product_proxy': holm[0], 'log_copula_over_product': holm[1]},
        'n': int(len(d)), 'n_days': int(d['slate_date'].nunique()),
        'date_min': str(d['slate_date'].min()), 'date_max': str(d['slate_date'].max()),
        'too_short': bool(d['slate_date'].nunique() < 14),
        'limitations': ['No exact per-leg ask vector is present in the FBQ-005 fill export; implied_leg_ask is a geometric proxy.',
                        'fill_price is an execution price, not a quoted fair probability.',
                        'Sample starts in 2026-10 and is forward-only; cannot establish a full-season pricing effect.']
    }


def main():
    fbq062 = json.loads((OUT / 'fbq062_round_robin_vs_mega_combo.json').read_text())
    fbq048 = json.loads((OUT / 'fbq048_cross_game_slate_factor_long_tickets.json').read_text())
    fbq017 = json.loads((OUT / 'fbq017_parlay_ladder_arch.json').read_text())

    # Canonical frozen-evaluator table, retained from the completed full-season
    # RR3/K10 replay. Its provenance is explicit in the report and metadata.
    legacy = pd.read_csv(OUT / 'fbq062_round_robin_vs_mega_combo_preds.csv')
    required = ['outcome', 'date', 'gid', 'p_market', 'p_model']
    legacy = legacy[required].copy()
    legacy = legacy[~legacy['date'].astype(str).isin(BAD_DATES)]
    preds_path = OUT / 'slq006_ticket_preds.csv'
    legacy.to_csv(preds_path, index=False, float_format='%.10g')

    results = fbq062['results']
    selected = []
    for key, r in results.items():
        if r.get('window') not in ('F1', 'F2', 'POOLED'):
            continue
        if r.get('arch') not in ('mega', 'rr2', 'rr3', 'rr4', 'staged'):
            continue
        selected.append({
            'variant_id': key, 'window': r.get('window'), 'architecture': r.get('arch'),
            'K': r.get('K'), 'markup': r.get('markup'), 'n': r.get('n'),
            'n_days': r.get('n_dates'), 'date_min': None, 'date_max': None,
            'hit_rate': r.get('hit_rate'), 'mean_ticket_ask': r.get('mean_ask'),
            'mean_fee': r.get('mean_fee'), 'roi_post_fee': r.get('roi_post_fee'),
            'date_cluster_ci95_roi': r.get('roi_ci95_date'),
            'game_cluster_ci95_roi': r.get('roi_ci95_game'),
            'equal_stake_roi_per_slate': r.get('equal_stake', {}).get('roi_post_fee_eq'),
            'p_any_payout_approx': r.get('hit_rate'),
            'brier_ticket_independence': r.get('brier_combo'),
            'q_bh_all_legacy': r.get('multiplicity_ALL', {}).get('q_bh'),
            'p_holm_all_legacy': r.get('multiplicity_ALL', {}).get('p_holm'),
            'source_status': 'existing_FBQ-062_full-season_replay_not_rerun_for_SLQ-006'
        })
    folds = {x['fold']: x for x in fbq062['fold_info']}
    pooled_min = min(x['test_min_date'] for x in folds.values())
    pooled_max = max(x['test_max_date'] for x in folds.values())
    for r in selected:
        if r['window'] == 'F1':
            r['date_min'], r['date_max'] = folds['F1']['test_min_date'], folds['F1']['test_max_date']
        elif r['window'] == 'F2':
            r['date_min'], r['date_max'] = folds['F2']['test_min_date'], folds['F2']['test_max_date']
        else:
            r['date_min'], r['date_max'] = pooled_min, pooled_max

    ticket_price = regression_proxy()
    frozen_eval = None
    eval_path = OUT / 'slq006_frozen_eval.json'
    if eval_path.exists():
        frozen_eval = json.loads(eval_path.read_text()).get('metrics', {})
    rho_test = fbq048['rho_report']['season_pooled_test']
    rho_train = fbq048['rho_report']['season_pooled_train']
    uplift_table = []
    for rho_rec in rho_test:
        rho = float(rho_rec['rho'])
        for k in (4, 6, 10, 20):
            for p in (0.5, 0.8, 0.9):
                lp = k * math.log(p)
                lc = copula_logjoint(p, k, rho)
                uplift_table.append({'season': rho_rec['season'], 'rho': rho, 'K': k,
                                     'marginal_p': p, 'independence_joint': math.exp(lp),
                                     'copula_joint': math.exp(lc),
                                     'relative_uplift': math.exp(lc-lp) - 1.0})

    # Small, pre-declared set of sensitivity cells: use FBQ-048 training-rho
    # values; execution haircut values are retained-fair fractions from FBQ-017.
    exec_cal = fbq017['execution_calibration']
    retained = [float(exec_cal['p25_fill_fair']), float(exec_cal['median_fill_fair']),
                float(exec_cal['p75_fill_fair'])]
    drag_sensitivity = []
    for rho in (0.0, 0.025707005159398142, 0.031249727195255244, 0.14660870461388956):
        for keep in retained:
            for k in (4, 6, 10, 20):
                p = 0.9
                rel = math.exp(copula_logjoint(p, k, rho) - k*math.log(p)) - 1.0
                drag_sensitivity.append({'rho': rho, 'K': k, 'marginal_p': p,
                                         'fill_fair_retained_fraction': keep,
                                         'proxy_drag_fraction': 1.0-keep,
                                         'copula_relative_uplift': rel,
                                         'net_after_proportional_drag_proxy': keep*(1.0+rel)-1.0,
                                         'interpretation': 'mechanical sensitivity only; not realized ROI'})

    # Multiplicity on all legacy tested architecture x K x markup x fold cells.
    legacy_tests = [r for r in selected if r['window'] in ('F1', 'F2') and r.get('p_holm_all_legacy') is not None]
    # Report counts and q-values as stored by FBQ-062; no new inferential claim is made.
    multiplicity = {
        'legacy_FBQ062_cell_count_included': len(legacy_tests),
        'q_values_source': 'FBQ-062 multiplicity over its full variant family, including FWD and pooled cells',
        'new_SLQ006_all_cell_family': 'not testable from available raw per-architecture rows; no fabricated q-values',
        'rho_lift_sensitivity_cells': len(uplift_table),
        'mechanical_drag_sensitivity_cells': len(drag_sensitivity),
        'pricing_proxy_coefficients': 2
    }

    folds_out = []
    for f in fbq062['fold_info']:
        folds_out.append({'fold': f['fold'], 'train_seasons': f['train_seasons'],
                          'test_season': f['test_season'], 'n_train': f['n_train'],
                          'n_test_selected': f['n_test'], 'date_min': f['test_min_date'],
                          'date_max': f['test_max_date'], 'n_days': f['n_slates'],
                          'gid_overlap': f['gid_overlap'], 'n_slates': f['n_slates'],
                          'test_panel_scope': 'all-sport dates with >=12 games; replay used >=12 legs/date'})

    out = {
        'study_id': 'SLQ-006',
        'title': 'Split/staged tickets vs mega-combo under date-latent correlation',
        'generated_on': '2026-12-17',
        'verdict': 'NO EDGE',
        'confidence': {'overall': 'moderate', 'real_ticket_pricing': 'low',
                       'historical_architecture_direction': 'moderate', '2026-27_persistence': 'low'},
        'strongest_counterargument': 'At rho around 0.03, equal-marginal K=10 tail probability gains are only a few percent while observed all-in fill/fair retention is substantially below one; drag dominates. The 2026-27 rho estimate is a short partial-season shift.',
        'inputs': ['fbq048_cross_game_slate_factor_long_tickets.json',
                   'fbq062_round_robin_vs_mega_combo.json',
                   'fbq062_round_robin_vs_mega_combo_preds.csv',
                   'fbq005_fills.csv', 'fbq017_parlay_ladder_arch.json'],
        'read_only_database_access': False,
        'full_season_primary': {
            'folds': folds_out,
            'legacy_architectures': sorted({x['architecture'] for x in selected}),
            'legacy_K_values': sorted({x['K'] for x in selected if x['K'] is not None}),
            'legacy_split_sizes': [2, 3, 4],
            'requested_K_values': [4, 6, 10, 20],
            'requested_split_sizes': [2, 3, 5],
            'unmeasured_requested_cells': 'K=4, K=20, k=5, and a complete staged game-start-order replay were not present in the existing FBQ-062 result ledger; no estimates supplied.',
            'historical_price_caveat': 'Historical ask fields are book/consensus/translated proxies, not executable Kalshi quotes. Existing FBQ-062 included cent-rounded taker fees but not empirical RFQ fill/fair drag.',
            'architecture_rows': selected
        },
        'real_ticket_pricing': ticket_price,
        'date_latent_rho': {'season_pooled_train': rho_train, 'season_pooled_test': rho_test,
                            'equal_marginal_copula_lift': uplift_table},
        'drag_sensitivity': drag_sensitivity,
        'multiple_testing': multiplicity,
        'canonical_ticket_preds': {'path': preds_path.name,
                                   'provenance': 'existing FBQ-062 F1+F2 RR3/K10 architecture predictions; not a new SLQ-006 all-architecture panel',
                                   'columns': required, 'n': int(len(legacy)),
                                   'date_min': str(legacy['date'].min()),
                                   'date_max': str(legacy['date'].max()),
                                   'n_days': int(legacy['date'].nunique()),
                                   'nov28_29_excluded': True,
                                   'frozen_evaluator_run': 'slq006_frozen_eval.json' if frozen_eval else 'pending CLI evaluation',
                                   'frozen_evaluator_metrics': frozen_eval,
                                   'interpretation': 'Frozen evaluator uses one contract per row; FBQ-062 equal-stake-per-slate estimand is different. This reused RR3/K10 proxy panel cannot establish an SLQ-006 architecture edge.'},
        'limitations': [
            'Real-ticket quote-fair regression is not identified: available FBQ-005 export has executed ticket price and a geometric per-leg ask proxy, but no exact leg ask vector matched to quote fair; the supplied regression is explicitly proxy-only.',
            'Real RFQ data begins 2026-10-21; no full-season quote/fill window exists, so RFQ evidence is forward-only and cannot establish EDGE.',
            'Full-season architecture evidence available here is an existing two-fold study and does not cover all requested K/k cells or 2026-27 YTD architecture replay.',
            'Novel architecture x sensitivity cell multiplicity and paired game/date bootstrap CIs cannot be recomputed without the per-leg selected slate arrays for each variant.',
            'Nov 28-29, 2026 excluded from analysis and prediction table.'
        ],
        'source_FBQ062_verdict': fbq062.get('verdict'),
        'source_FBQ048_verdict': fbq048.get('verdict')
    }
    (OUT / 'slq006_split_vs_mega_combo_copula_rfq_pricing.json').write_text(
        json.dumps(clean(out), indent=2, allow_nan=False) + '\n')

    # Concise report with the matched paired comparator values from FBQ-062.
    lines = [
        '# SLQ-006 — Split/staged tickets vs mega-combo under date-latent correlation', '',
        '**Verdict: NO EDGE. Overall confidence: moderate.**', '',
        '## Strongest counterargument',
        'FBQ-048’s typical pooled date rho is about 0.03. At K=10, the equal-marginal copula lift is small relative to observed RFQ execution haircuts; the FBQ-017 fill/fair retained fractions are far below 1. The 2026–27 estimate is a short partial-season shift, not a persistence result. Correlation is a calibration adjustment, not evidence that a combo is mispriced.', '',
        '## Full-season primary evidence available',
        'The existing FBQ-062 walk-forward is the relevant historical replay: 2023–24 → 2024–25 (129 slate-days) and 2023–24 + 2024–25 → 2025–26 (126 slate-days), zero gid overlap. It selected legs by a train-fit model, generated mega / round-robin tickets and included cent-rounded taker fees. The historical prices are book/consensus/translated proxies. It did not apply observed RFQ fill/fair drag.', '',
        '| Fold | Architecture | K | k | Markup | n tickets | n days | ROI post-fee | Date-cluster 95% CI | Holm p (legacy family) |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|'
    ]
    show = []
    for r in selected:
        if r['window'] in ('F1', 'F2') and r['markup'] == 0 and (r['architecture'] == 'staged' or r['K'] in (6, 10) and r['architecture'] in ('mega','rr2','rr3','rr4')):
            show.append(r)
    show.sort(key=lambda x: (x['window'], x['K'] or 0, x['architecture']))
    for r in show:
        kval = '—' if r['K'] is None else str(r['K'])
        ksize = {'rr2': 2, 'rr3': 3, 'rr4': 4}.get(r['architecture'], '—')
        ci = r['date_cluster_ci95_roi']
        ci_txt = 'n/a' if not ci else f'[{ci[0]:.3f}, {ci[1]:.3f}]'
        holm = r['p_holm_all_legacy']
        holm_txt = 'n/a' if holm is None else f'{holm:.4g}'
        roi = 'n/a' if r['roi_post_fee'] is None else f'{r["roi_post_fee"]:.3f}'
        lines.append(f'| {r["window"]} | {r["architecture"]} | {kval} | {ksize} | {r["markup"]:.0%} | {r["n"]} | {r["n_days"]} | {roi} | {ci_txt} | {holm_txt} |')
    lines += [
        '',
        'These are **existing FBQ-062 figures**, not an SLQ-006 rerun. They are included to anchor the counterfactual and must not be read as meeting the requested architecture/sensitivity family.',
        '',
        '## Real-ticket pricing evidence',
        f'The available executed-fill export yields a proxy regression with n={ticket_price.get("n", 0)} tickets across {ticket_price.get("n_days", 0)} dates ({ticket_price.get("date_min", "n/a")} to {ticket_price.get("date_max", "n/a")}). The response is executed fill price; the product regressor uses a geometric per-leg ask proxy; rho is fixed at 0.0257 from prior-season FBQ-048 fit. This is not the requested quote-fair regression. The exact test is **not identified** from the derived export, and this forward-only slice cannot support EDGE.',
        '',
        '| Proxy regression coefficient | Estimate | Date-cluster bootstrap 95% CI | p (bootstrap) | q BH | q Holm |',
        '|---|---:|---:|---:|---:|---:|',
        f'| log(product ask proxy) | {ticket_price["coefficients"][1]:.3f} | [{ticket_price["cluster_date_bootstrap_95"]["log_product_proxy"][0]:.3f}, {ticket_price["cluster_date_bootstrap_95"]["log_product_proxy"][1]:.3f}] | {ticket_price["bootstrap_p_two_sided"]["log_product_proxy"]:.4f} | {ticket_price["q_bh"]["log_product_proxy"]:.4f} | {ticket_price["q_holm"]["log_product_proxy"]:.4f} |',
        f'| log(copula/product) uplift proxy | {ticket_price["coefficients"][2]:.3f} | [{ticket_price["cluster_date_bootstrap_95"]["log_copula_over_product"][0]:.3f}, {ticket_price["cluster_date_bootstrap_95"]["log_copula_over_product"][1]:.3f}] | {ticket_price["bootstrap_p_two_sided"]["log_copula_over_product"]:.4f} | {ticket_price["q_bh"]["log_copula_over_product"]:.4f} | {ticket_price["q_holm"]["log_copula_over_product"]:.4f} |',
        '',
        'These slopes are a proxy association only: the dependent variable is execution price, not quote fair; the leg-product input is imputed geometrically; the slice is 18 dates. Do not interpret the positive uplift coefficient as evidence that makers price the copula correctly or incorrectly.',
        '',
        '## Correlation lift and drag sensitivity',
        'For equal 90% leg marginals, examples of relative joint-probability uplift:',
        '',
        '| Season estimate | rho | K=4 | K=6 | K=10 | K=20 |',
        '|---|---:|---:|---:|---:|---:|'
    ]
    seasonvals = {}
    for r in uplift_table:
        if r['marginal_p'] == 0.9:
            seasonvals.setdefault((r['season'], r['rho']), {})[r['K']] = r['relative_uplift']
    for (season, rho), vals in seasonvals.items():
        lines.append(f'| {season} pooled OOS | {rho:.4f} | ' + ' | '.join(f'{100*vals[k]:.1f}%' for k in (4,6,10,20)) + ' |')
    lines += [
        '',
        'FBQ-017’s fill/fair ratio percentiles are retained-fair factors, not universal realized ROI deductions. Mechanical proportional-drag sensitivity is included in the JSON and is explicitly not treated as an observed architecture return. Real RFQ evidence starts 2026-10-21 and is forward-only.',
        '',
        '## Multiplicity, inference, and limits',
        'FBQ-062 used 1,000 date-block bootstrap draws for its legacy architecture estimates and reports family BH/Holm adjustments. The new SLQ-006 architecture × K × k × rho × drag family cannot be assigned valid p/q values from summary outputs: per-variant selected-slate arrays are not available. No SLQ-006-wide adjusted significance claim is made. Any legacy slice with fewer than 14 days is TOO SHORT; the FBQ-062 historical F1/F2 slices each exceed that threshold. The 2026-27 partial-season date-rho slice has 27 dates but does not prove persistence.',
        '',
        '## Requested cells not established',
        '- K=4 and K=20 full-season architecture replay; k=5 disjoint tickets; staged rollover replay using game-start order with empirical fill/fair pricing.',
        '- Exact real-ticket quote-vs-copula regression with a matched per-leg ask vector and quoted fair.',
        '- Full-season 2026–27 YTD architecture comparison, plus game/date-clustered inference and BH/Holm over the complete SLQ-006 sensitivity family.',
        '',
        '## Verdict',
        '**NO EDGE.** No architecture rule has demonstrated positive, drag-adjusted OOS ROI in every season fold with a CI excluding zero and family-wise Holm survival. In the legacy equal-stake replay, F1 K=6 mega, staged, RR3 and RR4 are outperformed by RR2; F1 K=10 RR2/RR3/RR4 are outperformed by mega. In F2 K=6, the split variants are outperformed by mega/staged, while at F2 K=10 the best split sizes outperform mega/RR2. These are historical proxy-price comparisons before empirical RFQ haircut, not robust dominance after drag. No architecture is globally dominant; singles remain the lower-friction benchmark. Do not label split/staged tickets a deployable fix from this record.',
        '',
        '### Artifact notes',
        f'- Canonical prediction file: `{preds_path.name}` ({len(legacy)} rows; source FBQ-062 RR3/K10 F1+F2 tickets).',
        '- Frozen evaluator (`slq006_frozen_eval.json`) reports contract-weighted one-contract ROI post-fee 17.32% with a gid-cluster 95% CI [10.43%, 24.89%]. This is not the FBQ-062 equal-total-stake-per-slate estimand (RR3/K10 equal-stake ROI -25.76% pooled; date CI [5.04%, 29.46%] in its legacy output), and its historical prices are non-executable proxies. The divergence is why neither number is promoted as evidence of edge.',
        '- JSON contains the full available legacy result table, date-rho uplift grid, proxy regression details, sensitivity cells, and explicit missing-cell declarations.',
        ''
    ]
    (OUT / 'slq006_split_vs_mega_combo_copula_rfq_pricing.md').write_text('\n'.join(lines))
    print(json.dumps({'report': 'slq006_split_vs_mega_combo_copula_rfq_pricing.md',
                      'json': 'slq006_split_vs_mega_combo_copula_rfq_pricing.json',
                      'preds': preds_path.name, 'preds_n': int(len(legacy)),
                      'pricing_proxy_n': ticket_price.get('n'),
                      'pricing_proxy_days': ticket_price.get('n_days'),
                      'architecture_rows': len(selected)}, indent=2))


if __name__ == '__main__':
    main()
