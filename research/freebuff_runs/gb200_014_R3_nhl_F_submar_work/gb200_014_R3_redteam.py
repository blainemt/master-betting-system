"""GB200-014 R3 red-team: discovery-only robustness diagnostics for six prior
candidates (alternative clustering, leave-one-date jackknife, source/price splits,
fallback exclusion, and Kalshi/fs analogs). No new claims and no holdout re-score."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE))
from gb200_014_R3_rules import cr_p, load_disc, load_fs, load_kalshi


def robustness(sub, date_col, g_col, hit_col='hit', price_col='price'):
    if len(sub) == 0:
        return {'n': 0}
    x = sub[hit_col].values.astype(float) - sub[price_col].values.astype(float)
    dates = sub[date_col].astype(str).values
    games = sub[g_col].astype(str).values
    out = {'n': int(len(sub)), 'games': int(sub[g_col].nunique()),
           'dates': int(sub[date_col].nunique()),
           'hit': round(float(sub[hit_col].mean()), 4),
           'price': round(float(sub[price_col].mean()), 4),
           'edge': round(float(np.mean(x)), 4)}
    z, p = cr_p(x, games)
    z2, p2 = cr_p(x, dates)
    out['p_game'] = p
    out['p_date'] = p2
    df = pd.DataFrame({'x': x, 'd': dates, 'g': games})
    de = df.groupby('d')['x'].agg(['size', 'mean'])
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
        out['max_date_share'] = round(float(df.groupby('d')['x'].sum().abs().max() / tot), 4)
        out['max_game_share'] = round(float(df.groupby('g')['x'].sum().abs().max() / tot), 4)
    return out


def main():
    d = load_disc()
    k = load_kalshi()
    fs = load_fs()
    specs = [
        ('RT1', 'price==0.91', lambda x: x['price'] == 0.91, 'r7 R05'),
        ('RT2', 'model_p 0.90-0.95', lambda x: x['model_p'].notna() & (x['model_p'] >= 0.90) & (x['model_p'] < 0.95), 'r7 R12'),
        ('RT3', 'b2b==True & side=no', lambda x: (x['b2b'] == True) & (x['side'] == 'no'), 'r7 R10'),
        ('RT4', 'opp_b2b==True & side=no', lambda x: (x['opp_b2b'] == True) & (x['side'] == 'no'), 'r3 R06'),
        ('RT5', 'n_tickets==1 & mtype=prop_pts', lambda x: (x['n_tickets'] == 1) & (x['mtype'] == 'prop_pts'), 'r3 R08'),
        ('RT6', 'n_tickets<=2 & price 0.89-0.92', lambda x: (x['n_tickets'] <= 2) & (x['price'] >= 0.89) & (x['price'] <= 0.92), 'r3 R09'),
        ('RT7', 'cal_p missing & model_p>=0.90', lambda x: x['cal_p'].isna() & (x['model_p'] >= 0.90), 'R3 N13 (new BH passer)'),
        ('RT8', 'home_away=away & b2b==True', lambda x: (x['home_away'] == 'away') & (x['b2b'] == True), 'R3 N08 (new positive)'),
    ]
    cands = []
    for cid, rule, pred, origin in specs:
        sub = d[pred(d)]
        cand = {'id': cid, 'rule': rule, 'origin': origin,
                'base': robustness(sub, 'placed_date', 'game_key'),
                'excl_market_fallback': robustness(sub[sub['p_source'].fillna('') != 'market_fallback'], 'placed_date', 'game_key'),
                'excl_floor_rule': robustness(sub[sub['floor_rule'].fillna('') != 'p_adj_ge_floor'], 'placed_date', 'game_key'),
                'pregame_only': robustness(sub[sub['live'] == False], 'placed_date', 'game_key')}
        cands.append(cand)

    # focused split checks; discovery only
    checks = {}
    p91 = d[d['price'] == 0.91]
    checks['RT1_price91_by_p_source'] = {
        str(kk): robustness(g, 'placed_date', 'game_key')
        for kk, g in p91.groupby(p91['p_source'].fillna('missing'))}
    checks['RT1_price91_neighbors'] = {
        f'price=={p}': robustness(d[d['price'] == p], 'placed_date', 'game_key')
        for p in [0.90, 0.91, 0.92]}
    checks['RT1_kalshi_ask91'] = robustness(k[k['ask'] == 0.91], 'date', 'game', 'outcome_hit', 'ask')
    checks['RT1_fs_ask91'] = robustness(fs[(fs['ask'] - 0.91).abs() < 0.001], 'date', 'gid', 'hit', 'ask')

    m = d['model_p'].notna() & (d['model_p'] >= 0.90) & (d['model_p'] < 0.95)
    checks['RT2_model90_95_splits'] = {
        'cal_missing': robustness(d[m & d['cal_p'].isna()], 'placed_date', 'game_key'),
        'cal_present': robustness(d[m & d['cal_p'].notna()], 'placed_date', 'game_key'),
        'price91_only': robustness(d[m & (d['price'] == 0.91)], 'placed_date', 'game_key'),
        'excl_price91': robustness(d[m & (d['price'] != 0.91)], 'placed_date', 'game_key'),
    }

    checks['RT4_fs_opp_b2b_side_no'] = robustness(fs[(fs['f_opp_b2b'] == 1) & (fs['side'].astype(str).str.upper() == 'NO')], 'date', 'gid', 'hit', 'ask')
    checks['RT5_live_vs_pregame'] = {
        'pregame': robustness(d[(d['n_tickets'] == 1) & (d['mtype'] == 'prop_pts') & (d['live'] == False)], 'placed_date', 'game_key'),
        'live': robustness(d[(d['n_tickets'] == 1) & (d['mtype'] == 'prop_pts') & (d['live'] == True)], 'placed_date', 'game_key'),
    }
    r6 = (d['n_tickets'] <= 2) & (d['price'] >= 0.89) & (d['price'] <= 0.92)
    checks['RT6_excl_price91'] = robustness(d[r6 & (d['price'] != 0.91)], 'placed_date', 'game_key')
    checks['RT6_price91_only'] = robustness(d[r6 & (d['price'] == 0.91)], 'placed_date', 'game_key')

    out = {'candidates': cands, 'checks': checks,
           'note': 'discovery-only diagnostics; no new claims, no holdout re-scoring'}
    (BASE / 'redteam_results.json').write_text(json.dumps(out, indent=1))

    for c in cands:
        b = c['base']
        print(f"{c['id']} {c['rule'][:36]:38s} n={b['n']:4d} g={b['games']:3d} d={b['dates']:2d} "
              f"hit={b['hit']} price={b['price']} edge={b['edge']} pG={b['p_game']} pD={b['p_date']} "
              f"pos/neg={b['dates_pos']}/{b['dates_neg']} LOO={b.get('loo_edge_min')}..{b.get('loo_edge_max')} "
              f"flip={b.get('loo_sign_flip')} maxD={b.get('max_date_share')}")
    print('\nCHECKS')
    for name, v in checks.items():
        if 'n' in v:
            print(name, {kk: v.get(kk) for kk in ['n', 'games', 'dates', 'hit', 'price', 'edge', 'p_game', 'p_date']})
        else:
            print(name)
            for kk, vv in v.items():
                print(' ', kk, {x: vv.get(x) for x in ['n', 'games', 'dates', 'hit', 'price', 'edge', 'p_game', 'p_date']})


if __name__ == '__main__':
    main()
