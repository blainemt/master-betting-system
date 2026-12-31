"""GB200-014 r7 red-team: robustness diagnostics on frozen prior candidates
(discovery-only re-estimation with alternative clustering / jackknife; no new
holdout scoring, no new discovery claims -> no multiplicity burden).

Candidates (chosen because r6 did not red-team them and they are the lane's
surviving descriptive / forward candidates):
  RT1 obscure=obscure & side=no        (r3, fold-stable, holdout n=29 NOT CONFIRMED)
  RT2 price>=0.93 & side=no            (r3, fold-stable, holdout n=13 NOT CONFIRMED)
  RT3 n_tickets>=5                     (r4, holdout n=17 NOT CONFIRMED)
  RT4 start_et_hour 19-20              (r4, holdout n=34 NOT CONFIRMED)
  RT5 mtype=prop_ast                   (r1, cautious negative, prop sub-market)
  RT6 price==0.91 (new r7, BH+Bonf passer; holdout n=7 sign flip)
  RT7 model_p 0.90-0.95 (new r7, BH+Bonf passer; holdout n=0)
"""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))
from gb200_014_r7_rules import BASE, cr_p, load_disc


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
    df = pd.DataFrame({'x': x, 'd': dates})
    de = df.groupby('d')['x'].agg(['size', 'mean'])
    out['n_dates'] = int(len(de))
    out['dates_pos'] = int((de['mean'] > 0).sum())
    out['dates_neg'] = int((de['mean'] < 0).sum())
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
    tot = abs(float(np.sum(x)))
    if tot > 0:
        date_sums = df.groupby('d')['x'].sum().abs()
        out['max_date_share'] = round(float(date_sums.max() / tot), 4)
    return out


def main():
    disc = load_disc()
    cands = []
    obsc = disc['mtype'].isin(['prop_ast', 'prop_goal', 'team_total', 'spread', 'moneyline'])

    specs = [
        ('RT1', 'obscure=obscure & side=no', obsc & (disc['side'] == 'no')),
        ('RT2', 'price>=0.93 & side=no', (disc['price'] >= 0.93) & (disc['side'] == 'no')),
        ('RT3', 'n_tickets>=5', disc['n_tickets'] >= 5),
        ('RT4', 'start_et_hour 19-20', disc['start_et_hour'].between(19, 20)),
        ('RT5', 'mtype=prop_ast', disc['mtype'] == 'prop_ast'),
        ('RT6', 'price==0.91', disc['price'] == 0.91),
        ('RT7', 'model_p 0.90-0.95',
         disc['model_p'].notna() & (disc['model_p'] >= 0.90) & (disc['model_p'] < 0.95)),
    ]
    for cid, rule, mask in specs:
        sub = disc[mask]
        cands.append({'id': cid, 'rule': rule, 'source': 'real', 'n': int(len(sub)),
                      'games': int(sub['game_key'].nunique()),
                      'rob': robustness(sub, 'placed_date', 'game_key')})

    out = {'candidates': cands,
           'note': 'discovery-only robustness diagnostics; no new claims, no holdout re-scoring'}
    (BASE / 'redteam_results.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
