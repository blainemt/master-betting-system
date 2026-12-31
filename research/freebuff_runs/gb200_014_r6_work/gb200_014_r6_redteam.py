"""GB200-014 r6 red-team: robustness diagnostics on frozen prior candidates
(discovery-only re-estimation with alternative clustering / jackknife; no new
holdout scoring, no new discovery claims -> no multiplicity burden).

Candidates (frozen by prior passes, chosen for red-team because they are the
lane's forward-test hypotheses / only global passer):
  RT1 placed_et_hour 12-13            (r5, smallest new p, 10/10 holdout published)
  RT2 n_tickets==1                    (r5, 10/10 holdout published)
  RT3 opp_b2b & side=no & price .89-.95 (r1)
  RT4 rest_days >= 3 & price .90-.95  (r1)
  RT5 quote >=360m                    (r5 kalshi, fold-stable)
  RT6 close_ml_b=<0.45                (413 ledger, only global BH+Bonferroni passer)
"""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))
from gb200_014_r6_rules import (BASE, FOLD_CUTS_FS, FOLD_CUTS_KALSHI, cr_p,
                               load_disc, load_fs, load_kalshi)


def robustness(sub, date_col, g_col, hit_col='hit', price_col='price'):
    x = sub[hit_col].values.astype(float) - sub[price_col].values.astype(float)
    dates = sub[date_col].astype(str).values
    games = sub[g_col].astype(str).values
    out = {}
    z, p = cr_p(x, games)
    out['p_game_cluster'] = p
    z2, p2 = cr_p(x, dates)
    out['p_date_cluster'] = p2
    out['edge'] = round(float(np.mean(x)), 4)
    # per-date signs
    df = pd.DataFrame({'x': x, 'd': dates})
    de = df.groupby('d')['x'].agg(['size', 'mean'])
    out['n_dates'] = int(len(de))
    out['dates_pos'] = int((de['mean'] > 0).sum())
    out['dates_neg'] = int((de['mean'] < 0).sum())
    # leave-one-date-out
    loo_edges, loo_ps = [], []
    for d in de.index:
        m = dates != d
        if m.sum() < 5:
            continue
        loo_edges.append(float(np.mean(x[m])))
        _, pp = cr_p(x[m], games[m])
        loo_ps.append(pp)
    if loo_edges:
        out['loo_edge_min'] = round(min(loo_edges), 4)
        out['loo_edge_max'] = round(max(loo_edges), 4)
        out['loo_p_max'] = round(max(loo_ps), 4)
        out['loo_p_min'] = round(min(loo_ps), 4)
        out['loo_sign_flip'] = bool(min(loo_edges) <= 0 <= max(loo_edges))
    # concentration: largest |date sum| / |total sum|
    tot = abs(float(np.sum(x)))
    if tot > 0:
        date_sums = df.groupby('d')['x'].sum().abs()
        out['max_date_share'] = round(float(date_sums.max() / tot), 4)
    return out


def main():
    disc = load_disc()
    k = load_kalshi()
    fs = load_fs()

    cands = []

    # RT1
    sub = disc[disc['placed_et_hour'].between(12, 13)]
    cands.append({'id': 'RT1', 'rule': 'placed_et_hour 12-13', 'source': 'real',
                  'n': len(sub), 'rob': robustness(sub, 'placed_date', 'game_key')})
    # RT2
    sub = disc[disc['n_tickets'] == 1]
    cands.append({'id': 'RT2', 'rule': 'n_tickets==1', 'source': 'real',
                  'n': len(sub), 'rob': robustness(sub, 'placed_date', 'game_key')})
    # RT3 (r1 mask: price band lower bound exclusive -> matches published n=87)
    sub = disc[(disc['opp_b2b'] == True) & (disc['side'] == 'no') &
               (disc['price'] > 0.89) & (disc['price'] <= 0.95)]
    cands.append({'id': 'RT3', 'rule': 'opp_b2b & side=no & price .89-.95', 'source': 'real',
                  'n': len(sub), 'rob': robustness(sub, 'placed_date', 'game_key')})
    # RT4 (r1 mask: price>0.90 exclusive -> matches published n=78)
    sub = disc[(disc['rest_days'] >= 3) & (disc['price'] > 0.90) & (disc['price'] <= 0.95)]
    cands.append({'id': 'RT4', 'rule': 'rest_days >= 3 & price .90-.95', 'source': 'real',
                  'n': len(sub), 'rob': robustness(sub, 'placed_date', 'game_key')})
    # RT5 (kalshi)
    sub = k[k['quote_minutes_before_start'] >= 360]
    cands.append({'id': 'RT5', 'rule': 'quote >=360m', 'source': 'kalshi',
                  'n': len(sub), 'rob': robustness(sub, 'date', 'game',
                                                   hit_col='outcome_hit', price_col='ask')})
    # RT6 (fs close_ml<0.45) + extra splits
    sub = fs[fs['f_close_ml'] < 0.45]
    rob = robustness(sub, 'date', 'gid', hit_col='hit', price_col='ask')
    # leave-one-game-out + season/side splits
    x = sub['hit'].values.astype(float) - sub['ask'].values.astype(float)
    games = sub['gid'].astype(str).values
    loo_g = []
    for g in np.unique(games):
        m = games != g
        if m.sum() < 5:
            continue
        _, pp = cr_p(x[m], games[m])
        loo_g.append(pp)
    rob['loo_game_p_max'] = round(max(loo_g), 4) if loo_g else None
    rob['by_season'] = {s: {'n': int(len(g)), 'edge': round(float(
        (g['hit'] - g['ask']).mean()), 4)} for s, g in sub.groupby('season')}
    rob['by_side'] = {s: {'n': int(len(g)), 'edge': round(float(
        (g['hit'] - g['ask']).mean()), 4)} for s, g in sub.groupby('side')}
    cands.append({'id': 'RT6', 'rule': 'close_ml_b=<0.45 (fs book_contract)', 'source': 'fs',
                  'n': len(sub), 'rob': rob})

    out = {'candidates': cands,
           'note': 'discovery-only robustness diagnostics; no new claims, no holdout re-scoring'}
    (BASE / 'redteam_results.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
