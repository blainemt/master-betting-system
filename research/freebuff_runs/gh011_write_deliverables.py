#!/usr/bin/env python3
"""Assemble the GH-011 deliverable JSON from per-variant frozen-harness outputs
(gh011_work/eval/) and the hazard statistics."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'gh011_work')
EVALDIR = os.path.join(WORK, 'eval')
VARIANTS = ['base', 'model', 'hazard']
WINDOWS = ['hist', 'fwd']
CLUSTERS = ['gid', 'date']


def load_json(p):
    with open(p) as fh:
        return json.load(fh)


def main():
    final = {
        'study_id': 'GH-011',
        'issue': 'Injury-report timestamp hazard for late scratches in NBA/NCAAB high-prob legs',
        'harness_version': 'eval_harness/1.0.0',
        'core_harness_version': 'frozen_evaluator/1.0.0',
        'method': {
            'prediction_frame': 'gh011_pred_{variant}_{window}.parquet',
            'outcome': 'hit (1 = the leg side contract won)',
            'price': 'ask (Kalshi/book ask for the leg side)',
            'p_model_base': 'price (ask) - static availability baseline',
            'p_model_model': 'fair (player-stat model probability)',
            'p_model_hazard': 'fair flipped to 1-fair for rows with late_to_out_final=1',
            'historical_split': 'walk_forward n_folds=2 on date; OOS test rows start 2024-11-30',
            'forward_split': 'date_range 2026-12-01..2026-12-16',
            'clusters': ['gid (game)', 'date (day)'],
        },
        'windows': {},
        'verdict': 'NO EDGE',
    }
    summary = load_json(os.path.join(WORK, 'gh011_eval_summary.json'))
    hazard_stats = load_json(os.path.join(WORK, 'gh011_hazard_stats.json'))
    for w in WINDOWS:
        variants = {}
        for v in VARIANTS:
            e = {}
            for c in CLUSTERS:
                e[c] = load_json(os.path.join(EVALDIR, f'gh011_{v}_{w}_{c}.json'))
            g = e['gid']
            variants[v] = {
                'n': g['n'],
                'brier': g['brier'],
                'log_loss': g['log_loss'],
                'hit_rate': g['hit_rate'],
                'roi_pre_fee': g['roi_pre_fee'],
                'roi_post_fee': g['roi_post_fee'],
                'roi_post_fee_boot95_row': g['roi_post_fee_boot95_row'],
                'roi_post_fee_boot95_cluster': {
                    'gid': g['roi_post_fee_boot95_cluster'],
                    'date': e['date']['roi_post_fee_boot95_cluster'],
                },
                'p_value_roi_post_fee_le0': g['p_value_roi_post_fee_le0'],
                'files': {c: os.path.basename(f'gh011_{v}_{w}_{c}.json') for c in CLUSTERS},
            }
            variants[v]['auc'] = summary['windows'][w][f'auc_{v}']
        win = {'n_test_rows': summary['windows'][w]['n_test_rows'],
               'test_rows_date_min': summary['windows'][w]['test_rows_date_min'],
               'test_rows_date_max': summary['windows'][w]['test_rows_date_max'],
               'variants': variants,
               'auc_by_variant': {v: summary['windows'][w][f'auc_{v}'] for v in VARIANTS},
               'hazard_stats': hazard_stats['groups_all'],
               'hazard_auc_by_flag': {k: v for k, v in hazard_stats['auc_by_flag'].items()}}
        final['windows'][w] = win
    # multiplicity over the collected ROI p-values (BH and Holm)
    import numpy as np
    pvals = []
    for w in WINDOWS:
        for v in VARIANTS:
            g = load_json(os.path.join(EVALDIR, f'gh011_{v}_{w}_gid.json'))
            pvals.append(g['p_value_roi_post_fee_le0'])
    m = len(pvals)
    order = np.argsort(pvals)
    ranked = np.array(pvals)[order]
    adj = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        adj[i] = min(prev, (m - i) * ranked[i])
        prev = adj[i]
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    holm = np.empty(m)
    c = 0.0
    for i in range(m - 1, -1, -1):
        c = max(c, (m - i) * pvals[order[i]])
        holm[order[i]] = min(c, 1.0)
    final['multiplicity'] = {
        'n_tests': m,
        'pvals': [float(x) for x in pvals],
        'pvals_sorted': [float(x) for x in ranked],
        'bh_adjusted': [float(x) for x in adj],
        'holm_adjusted': [float(x) for x in holm],
        'alpha': 0.05,
    }
    out = os.path.join(HERE, 'gh011_injury_report_latency_hazard.json')
    with open(out, 'w') as fh:
        json.dump(final, fh, indent=1, allow_nan=False)
    print('wrote', out)

if __name__ == '__main__':
    main()
