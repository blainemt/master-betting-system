#!/usr/bin/env python3
"""GH-011 OOS evaluation driver.

Runs the frozen evaluation harness (eval_harness / frozen_evaluator) over the
GH-011 prediction frames (base / model / hazard variants) for the historical
window (strict walk-forward, n_folds=2) and the forward window (2026-27 real
asks), with game-clustered and date-clustered bootstrap CIs. Also computes
high-prob bust AUCs on the OOS test rows and applies BH / Holm to the ROI
p-values. Writes:
  gh011_work/eval/gh011_<variant>_<window>_<cluster>.json
  gh011_work/gh011_eval_summary.json
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import eval_harness as eh  # noqa: E402
import frozen_evaluator as fe  # noqa: E402

WORK = os.path.join(HERE, 'gh011_work')
EVALDIR = os.path.join(WORK, 'eval')
VARIANTS = ['base', 'model', 'hazard']
WINDOWS = ['hist', 'fwd']

HIST_SPEC = {"mode": "walk_forward", "date_col": "date", "group_col": "gid", "n_folds": 2}
FWD_SPEC = {"mode": "date_range", "test_start": "2026-12-01", "test_end": "2026-12-16"}
WINDOW_SPEC = {'hist': HIST_SPEC, 'fwd': FWD_SPEC}
CLUSTER_COLS = ['gid', 'date']


def pred_path(src, variant):
    return os.path.join(WORK, f'gh011_pred_{variant}_{src}.parquet')


def oos_row_indices(src):
    df = fe.load_table(pred_path(src, 'base'))
    if src == 'hist':
        folds = fe.walk_forward_splits(df, 'date', 2, 0.4)
        idx = np.concatenate([te for _, te in folds])
    else:
        idx = np.arange(len(df))
    return idx


def roc_auc(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    n1 = float((y == 1).sum())
    n0 = float((y == 0).sum())
    if n1 == 0 or n0 == 0:
        return float('nan')
    order = np.argsort(p, kind='mergesort')
    ranks = np.empty(len(p), dtype=float)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and p[order[j + 1]] == p[order[i]]:
            j += 1
        r = (i + j) / 2.0 + 1.0
        ranks[order[i:j + 1]] = r
        i = j + 1
    n1c = n1
    n0c = n0
    auc = (ranks[y == 1].sum() - n1c * (n1c + 1) / 2.0) / (n1c * n0c)
    return float(auc)


def bh_holm(pvals):
    """Benjamini-Hochberg and Holm step-up adjusted p-values (over given list)."""
    m = len(pvals)
    if m == 0:
        return [], []
    order = np.argsort(pvals)
    ranked = pvals[order]
    adj = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        adj[i] = min(prev, (m - i) * ranked[i])
        prev = adj[i]
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    # Holm: step-down
    holm = np.empty(m)
    c = 0.0
    for i in range(m - 1, -1, -1):
        c = max(c, (m - i) * pvals[order[i]])
        holm[order[i]] = min(c, 1.0)
    return adj.tolist(), holm.tolist()


def collect(src):
    base = fe.load_table(pred_path(src, 'base'))
    idx = oos_row_indices(src)
    sub = base.iloc[idx].reset_index(drop=True)
    aucs = {}
    for v in VARIANTS:
        df = fe.load_table(pred_path(src, v))
        p = df.iloc[idx]['p_model'].to_numpy(dtype=float)
        y = df.iloc[idx]['outcome'].to_numpy(dtype=float)
        aucs[v] = float(roc_auc(y, p))
    return sub, aucs


def run_variant(src, variant, cluster_col, B=2000):
    spec = dict(WINDOW_SPEC[src])
    res = eh.evaluate_with_spec(pred_path(src, variant), spec, cluster_col=cluster_col, B=B)
    return res


def main():
    os.makedirs(EVALDIR, exist_ok=True)
    summary = {'study': 'GH-011', 'harness_version': None, 'windows': {}, 'multiplicity': {}}
    p_roi = []
    for src in WINDOWS:
        sub, aucs = collect(src)
        win = {'n_test_rows': int(len(sub)),
               'test_row_index_count': int(len(sub)),
               'auc_base': aucs['base'], 'auc_model': aucs['model'], 'auc_hazard': aucs['hazard'],
               'variants': {}}
        for v in VARIANTS:
            for cc in CLUSTER_COLS:
                res = run_variant(src, v, cc)
                tag = f"{v}_{src}_{cc}"
                outpath = os.path.join(EVALDIR, f'gh011_{tag}.json')
                with open(outpath, 'w') as fh:
                    json.dump(res, fh, indent=1, allow_nan=False)
                entry = {'file': os.path.basename(outpath),
                         'brier': res.get('brier'), 'log_loss': res.get('log_loss'),
                         'hit_rate': res.get('hit_rate'),
                         'roi_pre_fee': res.get('roi_pre_fee'),
                         'roi_post_fee': res.get('roi_post_fee'),
                         'roi_post_fee_boot95_row': res.get('roi_post_fee_boot95_row'),
                         'p_value_roi_post_fee_le0_row': res.get('p_value_roi_post_fee_le0_row'),
                         'roi_post_fee_boot95_cluster': res.get('roi_post_fee_boot95_cluster'),
                         'cluster_col': res.get('cluster_col'),
                         'n_clusters': res.get('n_clusters'),
                         'p_value_roi_post_fee_le0': res.get('p_value_roi_post_fee_le0'),
                         'n': res.get('n'),
                         'ece_10bin': res.get('ece_10bin')}
                win['variants'].setdefault(v, {})[cc] = entry
                pv = res.get('p_value_roi_post_fee_le0')
                if pv is not None and pv is not None:
                    p_roi.append(float(pv))
        win['test_rows_date_min'] = str(sub['date'].min()) if len(sub) else None
        win['test_rows_date_max'] = str(sub['date'].max()) if len(sub) else None
        summary['windows'][src] = win
    # multiplicity over the collected ROI p-values
    p_sorted = sorted(p_roi)
    adj, holm = bh_holm(np.array(p_sorted))
    summary['multiplicity'] = {'n_tests': len(p_sorted),
                               'pvals_sorted': [float(x) for x in p_sorted],
                               'bh_adjusted': [float(x) for x in adj],
                               'holm_adjusted': [float(x) for x in holm],
                               'alpha': 0.05}
    with open(os.path.join(WORK, 'gh011_eval_summary.json'), 'w') as fh:
        json.dump(summary, fh, indent=1, allow_nan=False)
    print(json.dumps(summary, indent=1)[:4000])


if __name__ == '__main__':
    main()
