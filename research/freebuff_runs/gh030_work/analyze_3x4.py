import math, json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting/research/freebuff_runs')
WORK = ROOT / 'gh030_work'
SEED = 20261227
SCENARIOS = ['fee_only', 'rfq_064_allin', 'rfq_064_fee_sep', 'rfq_022_allin', 'rfq_095_allin']
ARCHS = ['singles3', 'parlay', '3x4_equal']
PAY = {'singles3': 'pay_s', 'parlay': 'pay_p', '3x4_equal': 'pay_3'}
EV = {'singles3': 'ev_s', 'parlay': 'ev_p', '3x4_equal': 'ev_3'}
E2 = {'singles3': 'e2_s', 'parlay': 'e2_p', '3x4_equal': 'e2_3'}
SAME_KEY_FAMILIES = {
    'ncaab_same_game_markets', 'nba_same_player_multi',
    'nba_same_game_diff_players', 'nfl_same_game_diff_players', 'nhl_same_game_diff_players'
}

def fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def cluster_of(df):
    return np.where(df['family'].isin(SAME_KEY_FAMILIES), 'g|' + df['gid0'].astype(str), 'd|' + df['date'].astype(str))

def boot_mean_ci(vals, clusters, B=1000, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    clusters = np.asarray(clusters)
    uniq, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=vals)
    cnts = np.bincount(inv).astype(float)
    n = len(vals)
    rng = np.random.default_rng(seed)
    means = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, len(uniq), len(uniq))
        means[b] = sums[idx].sum() / cnts[idx].sum()
    lo, hi = np.quantile(means, [0.025, 0.975])
    p = 2.0 * min(np.mean(means <= 0.0), np.mean(means >= 0.0))
    return float(vals.mean()), float(lo), float(hi), float(min(p, 1.0))

def prep_costs(a, scenario):
    a = np.asarray(a, dtype=float)
    a1, a2, a3 = a[:, 0], a[:, 1], a[:, 2]
    singles = a + fee(a)
    raw12 = a1 * a2; raw13 = a1 * a3; raw23 = a2 * a3; raw123 = a1 * a2 * a3
    if scenario == 'fee_only':
        mode, h = 'fee', 0.0
    elif scenario == 'rfq_064_allin':
        mode, h = 'divide', 0.64
    elif scenario == 'rfq_064_fee_sep':
        mode, h = 'divide_plus_fee', 0.64
    elif scenario == 'rfq_022_allin':
        mode, h = 'divide', 0.22
    elif scenario == 'rfq_095_allin':
        mode, h = 'divide', 0.9465
    else:
        raise ValueError(scenario)
    def cc(raw):
        if mode == 'fee':
            return raw + fee(raw)
        d = raw / h
        if mode == 'divide':
            return d
        return d + fee(raw)
    return singles, cc(raw12), cc(raw13), cc(raw23), cc(raw123)

def eval_core(df):
    df = df[df['family'] != 'nested_lines'].copy()
    df['cl'] = cluster_of(df)
    return df

def all_arch_table(df):
    rows = []
    for sc in SCENARIOS:
        for era_name, era in [('train', 'train'), ('oos_hist', 'oos_hist'), ('f3', 'f3')]:
            g = df[df['era'] == era]
            if len(g) == 0:
                continue
            for a in ARCHS:
                pay = g[f'{PAY[a]}_{sc}'].to_numpy()
                ev = g[f'{EV[a]}_{sc}'].to_numpy()
                rows.append({'scenario': sc, 'era': era_name, 'arch': a, 'n': len(g),
                             'mean_pay': float(pay.mean()), 'roi': float((pay - 1).mean()),
                             'mean_model_ev_payout': float(ev.mean()),
                             'p_any_return': float((pay > 0).mean()),
                             'p_recover': float((pay >= 1).mean())})
    return pd.DataFrame(rows)

def policy_universe(df, policy):
    # rows whose cell is selected, for each scenario; compare all architectures on same rows
    rows = []; cell_rows = []; boot_rows = []
    for sc in SCENARIOS:
        pol = policy[policy.scenario == sc]
        if len(pol) == 0:
            continue
        cells = set(pol['cell'])
        archmap = dict(zip(pol['cell'], pol['arch']))
        for era_name, era in [('oos_hist', 'oos_hist'), ('f3', 'f3')]:
            g = df[(df['era'] == era) & (df['cell'].isin(cells))].copy()
            if len(g) == 0:
                continue
            g['sel_arch'] = g['cell'].map(archmap)
            pay_sel = np.empty(len(g)); ev_sel = np.empty(len(g))
            for a in ARCHS:
                mk = (g['sel_arch'] == a).to_numpy()
                if mk.any():
                    pay_sel[mk] = g.loc[mk, f'{PAY[a]}_{sc}'].to_numpy()
                    ev_sel[mk] = g.loc[mk, f'{EV[a]}_{sc}'].to_numpy()
            g['pay_sel'] = pay_sel; g['ev_sel'] = ev_sel
            mean, lo, hi, p = boot_mean_ci(g['pay_sel'].to_numpy() - 1.0, g['cl'].to_numpy(), B=1000, seed=SEED)
            boot_rows.append({'scenario': sc, 'era': era_name, 'n': len(g), 'n_cells': len(cells),
                              'roi': mean, 'ci_lo': lo, 'ci_hi': hi, 'p_zero': p,
                              'p_any_return': float((g['pay_sel'] > 0).mean()),
                              'p_recover': float((g['pay_sel'] >= 1).mean()),
                              'mean_model_ev_payout': float(g['ev_sel'].mean())})
            for a in ARCHS:
                pay = g[f'{PAY[a]}_{sc}'].to_numpy(); ev = g[f'{EV[a]}_{sc}'].to_numpy()
                rows.append({'scenario': sc, 'era': era_name, 'arch': a, 'n': len(g),
                             'mean_pay': float(pay.mean()), 'roi': float((pay - 1).mean()),
                             'mean_model_ev_payout': float(ev.mean()),
                             'p_any_return': float((pay > 0).mean()),
                             'p_recover': float((pay >= 1).mean())})
            for cname, ca, cb in [('3x4_minus_parlay', '3x4_equal', 'parlay'),
                                  ('3x4_minus_singles3', '3x4_equal', 'singles3'),
                                  ('parlay_minus_singles3', 'parlay', 'singles3')]:
                d = (g[f'{PAY[ca]}_{sc}'] - g[f'{PAY[cb]}_{sc}']).to_numpy()
                m, lo2, hi2, p2 = boot_mean_ci(d, g['cl'].to_numpy(), B=1000, seed=SEED + 17)
                boot_rows.append({'scenario': sc, 'era': era_name, 'contrast': cname, 'n': len(g),
                                  'diff': m, 'ci_lo': lo2, 'ci_hi': hi2, 'p_zero': p2})
            # per-cell comparisons, only n>=50; contrasts for 3x4 vs parlay and 3x4 vs singles
            for cell, gc in g.groupby('cell'):
                if len(gc) < 50:
                    continue
                rec = {'scenario': sc, 'era': era_name, 'cell': cell, 'n': len(gc),
                       'sel_arch': gc['sel_arch'].iloc[0]}
                for a in ARCHS:
                    rec[f'roi_{a}'] = float((gc[f'{PAY[a]}_{sc}'] - 1.0).mean())
                    rec[f'pay_{a}'] = float(gc[f'{PAY[a]}_{sc}'].mean())
                    rec[f'ev_{a}'] = float(gc[f'{EV[a]}_{sc}'].mean())
                for cname, ca, cb in [('3x4_minus_parlay', '3x4_equal', 'parlay'),
                                      ('3x4_minus_singles3', '3x4_equal', 'singles3')]:
                    d = (gc[f'{PAY[ca]}_{sc}'] - gc[f'{PAY[cb]}_{sc}']).to_numpy()
                    m, lo3, hi3, p3 = boot_mean_ci(d, gc['cl'].to_numpy(), B=400, seed=SEED + 31)
                    rec[f'{cname}_diff'] = m; rec[f'{cname}_lo'] = lo3; rec[f'{cname}_hi'] = hi3; rec[f'{cname}_p'] = p3
                cell_rows.append(rec)
    # BH q-values per scenario/era for cell p-values
    cdf = pd.DataFrame(cell_rows)
    for contrast in ['3x4_minus_parlay', '3x4_minus_singles3']:
        pc = contrast + '_p'
        qc = contrast + '_q'
        cdf[qc] = np.nan
        for (sc, era), idx in cdf.groupby(['scenario', 'era']).groups.items():
            pv = cdf.loc[idx, pc].to_numpy()
            order = np.argsort(pv); m = len(pv)
            q = np.empty(m)
            prev = 1.0
            for k in range(m - 1, -1, -1):
                j = order[k]
                prev = min(prev, pv[j] * m / (k + 1))
                q[j] = prev
            cdf.loc[idx, qc] = q
    return pd.DataFrame(rows), pd.DataFrame(boot_rows), cdf

def simulate_bankroll(g, scenario, W0, method='kelly', seed=SEED):
    # g: selected policy rows for one scenario/era, core, already includes sel arch
    # de-overlap: keep best model edge per game (same-game) or per date (cross/mixed)
    g = g.copy()
    g['sel_arch'] = g['sel_arch'] if 'sel_arch' in g.columns else g['arch']
    g['model_pay'] = [g.loc[i, f'{EV[g.loc[i, "sel_arch"]]}_{scenario}'] for i in g.index]
    g['model_e2'] = [g.loc[i, f'{E2[g.loc[i, "sel_arch"]]}_{scenario}'] for i in g.index]
    g['model_edge'] = g['model_pay'] - 1.0
    g['model_var'] = np.maximum(g['model_e2'] - g['model_pay'] ** 2, 0.0)
    g['is_same'] = g['family'].isin(SAME_KEY_FAMILIES)
    g['overlap_key'] = np.where(g['is_same'], 'g|' + g['gid0'].astype(str), 'd|' + g['date'].astype(str))
    if method == 'kelly':
        g = g[g['model_edge'] > 0]
    g = g.sort_values('model_edge', ascending=False)
    g = g.drop_duplicates('overlap_key', keep='first').sort_values(['date', 'model_edge'], ascending=[True, False])
    pending = {}
    cash = float(W0); peak = cash; maxdd = 0.0; n_bets = 0; n_skip = 0; turnover = 0.0; payouts = 0.0
    by_date = sorted(g['date'].unique())
    for d in by_date:
        for k in [k for k in list(pending) if k <= d]:
            cash += pending.pop(k)
        if cash > peak: peak = cash
        if peak > 0: maxdd = max(maxdd, 1.0 - cash / peak)
        if cash < 1.0:
            n_skip += int((g['date'] == d).sum())
            continue
        for idx, row in g[g['date'] == d].iterrows():
            if cash < 1.0:
                n_skip += 1; continue
            a = np.array([[row['a1'], row['a2'], row['a3']]], dtype=float)
            cs, c12, c13, c23, c123 = prep_costs(a, scenario)
            if row['sel_arch'] == 'singles3':
                costs = np.array([cs[0, 0], cs[0, 1], cs[0, 2]])
                wins = np.array([row['y1'], row['y2'], row['y3']], dtype=float)
            elif row['sel_arch'] == 'parlay':
                costs = np.array([c123[0]])
                wins = np.array([float(row['y1'] * row['y2'] * row['y3'])])
            else:
                costs = np.array([c12[0], c13[0], c23[0], c123[0]])
                wins = np.array([row['y1'] * row['y2'], row['y1'] * row['y3'],
                                 row['y2'] * row['y3'], row['y1'] * row['y2'] * row['y3']], dtype=float)
            edge = float(row['model_edge']); var = float(row['model_var'])
            if method == 'kelly':
                denom = max(var + edge * edge, 1e-9)
                f = float(np.clip(0.25 * edge / denom, 0.0, 0.05))
            else:
                f = 0.01
            if f <= 0:
                n_skip += 1; continue
            budget = f * cash
            nt = len(costs)
            unit_cost = float(costs.sum())
            if budget < unit_cost or cash < unit_cost:
                n_skip += 1; continue
            with np.errstate(divide='ignore', invalid='ignore'):
                cont = np.floor((budget / nt) / costs)
            cont = np.where(cont < 1.0, 1.0, cont)
            total_cost = float(np.sum(cont * costs))
            if total_cost > cash or total_cost <= 0:
                n_skip += 1; continue
            cash -= total_cost; turnover += total_cost
            payout = float(np.sum(cont * wins))
            payouts += payout
            nd = str((pd.Timestamp(row['date']) + pd.Timedelta(days=1)).date())
            pending[nd] = pending.get(nd, 0.0) + payout
            n_bets += 1
    for nd in sorted(pending):
        cash += pending[nd]
    if cash > peak: peak = cash
    if peak > 0: maxdd = max(maxdd, 1.0 - cash / peak)
    return {'W0': W0, 'final_W': cash, 'roi': (cash - W0) / W0, 'max_drawdown': maxdd,
            'ruin': int(cash < 1.0), 'n_bets': n_bets, 'n_skipped': n_skip,
            'turnover': turnover, 'payouts': payouts}

if __name__ == '__main__':
    df = pd.read_parquet(WORK / 'eval_sets.parquet')
    policy = pd.read_csv(WORK / 'policy_train.csv')
    core = eval_core(df)
    core['cl'] = cluster_of(core)
    all_tab = all_arch_table(core)
    all_tab.to_csv(WORK / 'all_arch_core.csv', index=False)
    puniv, pboot, cellc = policy_universe(core, policy)
    puniv.to_csv(WORK / 'policy_universe_arch.csv', index=False)
    pboot.to_csv(WORK / 'policy_boot.csv', index=False)
    cellc.to_csv(WORK / 'policy_contrasts_cells.csv', index=False)
    # nested descriptive only
    nested = df[df['family'] == 'nested_lines']
    nested_rows = []
    for sc in SCENARIOS:
        for a in ARCHS:
            pay = nested[f'{PAY[a]}_{sc}'].to_numpy()
            nested_rows.append({'scenario': sc, 'arch': a, 'n': len(nested), 'mean_pay': float(pay.mean()),
                                'roi': float((pay - 1).mean()), 'p_any_return': float((pay > 0).mean()),
                                'p_recover': float((pay >= 1).mean())})
    pd.DataFrame(nested_rows).to_csv(WORK / 'nested_f3_descriptive.csv', index=False)
    # Bankroll sims on selected cells, core, de-overlapped
    bank_rows = []
    archmap = {}
    for sc in SCENARIOS:
        pol = policy[policy.scenario == sc]
        if len(pol) == 0: continue
        cells = set(pol['cell']); amap = dict(zip(pol['cell'], pol['arch']))
        for era_name, era in [('oos_hist', 'oos_hist'), ('f3', 'f3')]:
            g = core[(core['era'] == era) & (core['cell'].isin(cells))].copy()
            if len(g) == 0: continue
            g['sel_arch'] = g['cell'].map(amap)
            for method in ['kelly', 'flat_1pct']:
                for W0 in [10.0, 100.0, 1000.0]:
                    r = simulate_bankroll(g, sc, W0, method=method)
                    r.update({'scenario': sc, 'era': era_name, 'method': method})
                    bank_rows.append(r)
    pd.DataFrame(bank_rows).to_csv(WORK / 'bankroll_sim.csv', index=False)
    print('ALL ARCH CORE\n', all_tab[all_tab.era.isin(['oos_hist','f3'])].to_string(index=False))
    print('\nPOLICY BOOT (selected)\n', pboot[pboot.get('contrast').isna()].to_string(index=False) if 'contrast' in pboot.columns else pboot.to_string(index=False))
    print('\nPOLICY UNIVERSE ARCH\n', puniv.to_string(index=False))
    print('\nCONTRASTS OVERALL\n', pboot[pboot.get('contrast').notna()].to_string(index=False) if 'contrast' in pboot.columns else '')
    print('\nBANKROLL summary\n', pd.DataFrame(bank_rows).groupby(['scenario','era','method','W0']).agg(n_bets=('n_bets','mean'),final_W=('final_W','mean'),roi=('roi','mean'),maxdd=('max_drawdown','mean'),ruin=('ruin','mean')).to_string())
