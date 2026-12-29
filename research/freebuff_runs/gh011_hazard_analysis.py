#!/usr/bin/env python3
"""GH-011 hazard descriptive analysis on the historical high-prob leg table."""
import json
import os
import sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'gh011_work')

def roc_auc(y, p):
    y = np.asarray(y, dtype=float); p = np.asarray(p, dtype=float)
    n1 = float((y == 1).sum()); n0 = float((y == 0).sum())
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
    return float((ranks[y == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))

def grp_stats(df, key):
    out = []
    for k, g in df.groupby(key):
        out.append({'group': str(k), 'n': int(len(g)),
                     'hit_rate': float(g['hit'].mean()) if len(g) else None,
                     'bust_rate': float((1 - g['hit'].mean())) if len(g) else None,
                     'auc_model': roc_auc(g['hit'].values.astype(float), g['fair'].values.astype(float))})
    return out

def main():
    h = pd.read_parquet(os.path.join(WORK, 'gh011_hist_hp_legs.parquet'))
    # OOS test subset: rows with date >= 2024-11-30 (union of walk-forward test rows)
    sub = h[h['date'] >= '2024-11-30'].copy()
    all_df = h
    res = {'n_all': int(len(all_df)), 'n_oos_test': int(len(sub)),
           'hit_rate_all': float(all_df['hit'].mean()),
           'groups_all': {}, 'groups_oos_test': {}, 'auc_by_flag': {}}
    for key in ['late_to_out_final', 'late_out_from_q', 'late_out_from_d', 'late_out_new',
                 'late_upgrade_after_freeze', 'status_at_freeze', 'static_restricted',
                 'st_out_freeze', 'gtd_freeze']:
        res['groups_all'][key] = grp_stats(all_df, key)
        res['groups_oos_test'][key] = grp_stats(sub, key)
    # AUC of model probability within hazard flag groups (all rows)
    for key in ['late_to_out_final', 'late_out_from_q', 'late_out_from_d', 'late_out_new']:
        g = grp_stats(all_df, key)
        for r in g:
            res['auc_by_flag'][f'{key}={r["group"]}'] = r['auc_model']
    out = os.path.join(WORK, 'gh011_hazard_stats.json')
    with open(out, 'w') as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps({'n_all': len(all_df), 'n_oos_test': len(sub),
                      'hit_rate_all': res['hit_rate_all'],
                      'groups_all': {k: [ (r['group'], round(r['hit_rate'],3) if r['hit_rate'] is not None else None) for r in v] for k,v in res['groups_all'].items()}}, indent=1))

if __name__ == '__main__':
    main()
