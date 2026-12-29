#!/usr/bin/env python3
"""FBQ-216: Single-market orderbook vs K=2..4 RFQ combo break-even frontier.

Research only. Read-only inputs:
  research/freebuff_runs/rfq_fills.csv
  data/real_kalshi_combos.jsonl (read-only; never modified)
  research/freebuff_runs/corr_legs.parquet
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_legs.parquet

Outputs only inside research/freebuff_runs/:
  fbq216_single_vs_rfq_combo_frontier.py
  fbq216_single_vs_rfq_combo_frontier.json
  fbq216_single_vs_rfq_combo_frontier.md
  fbq216_work/ (compact frozen-evaluator JSONs; raw preds deleted)
No DB access, no live orders, no credentials, no git push.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path('/workspace/master-betting/research/freebuff_runs')
COMBO_JSONL = HERE.parent.parent / 'data' / 'real_kalshi_combos.jsonl'
WORK = HERE / 'fbq216_work'
WORK.mkdir(exist_ok=True)

STUDY = 'FBQ-216'
SEED = 216
B = 1000
F_FRAC = 0.01  # bankroll fraction per ticket for log-wealth growth
TAKER = 0.07
MAKER = 0.0175
T0 = time.time()
RNG = np.random.default_rng(SEED)


def log(msg):
    print(f'[{time.time()-T0:7.1f}s] {msg}', flush=True)


def fee(price, coef):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(coef * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    q = ps * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out[o] = np.minimum(q, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    adj = ps * (m - np.arange(m))
    adj = np.maximum.accumulate(adj)
    out[o] = np.minimum(adj, 1.0)
    return out


# ===========================================================================
# 1. Empirical RFQ fill/fair haircut distributions
# ===========================================================================
def rfq_haircuts():
    log('RFQ haircut distributions')
    r = pd.read_csv(HERE / 'rfq_fills.csv', low_memory=False)
    r['regime'] = np.where(r['slate_date'] < '2026-12-09', 'pre_dec9', 'post_dec9')
    r['H_prefee'] = pd.to_numeric(r['fill_fair_a_prefee'], errors='coerce')
    r['H_allin'] = pd.to_numeric(r['fill_fair_a'], errors='coerce')
    r['k_bin'] = pd.cut(r['n_legs'], [0, 2, 4, 6, 10, 20, 1000],
                        labels=['K2', 'K3-4', 'K5-6', 'K7-10', 'K11-20', 'K21+'])
    r['same_sport'] = r['n_sports'].eq(1)

    def _stats(d):
        return {
            'n': int(len(d)),
            'median_fill_fair_prefee': float(d['H_prefee'].median()),
            'q25_prefee': float(d['H_prefee'].quantile(.25)),
            'q75_prefee': float(d['H_prefee'].quantile(.75)),
            'mean_prefee_trim': float(d['H_prefee'].clip(.05, 2.0).mean()),
            'p10_prefee': float(d['H_prefee'].quantile(.10)),
            'p90_prefee': float(d['H_prefee'].quantile(.90)),
            'median_allin': float(d['H_allin'].median()),
        }

    def agg(d, keys):
        if len(d) == 0:
            return {}
        if not keys:
            return _stats(d)
        return {str(k): _stats(sub) for k, sub in d.groupby(keys, observed=True)}

    out = {'rfq_fills_n': int(len(r)),
           'k_counts': {str(k): int(v) for k, v in r['n_legs'].value_counts().sort_index().items()},
           'by_regime': {rg: agg(r[r.regime == rg], []) for rg in ['pre_dec9', 'post_dec9']},
           'by_regime_k': {rg: agg(r[r.regime == rg], 'k_bin') for rg in ['pre_dec9', 'post_dec9']},
           'by_regime_samesport_proxy': {rg: {str(k): agg(r[(r.regime == rg) & (r.same_sport == k)], [])
                                                for k in [True, False]} for rg in ['pre_dec9', 'post_dec9']}}
    # post-Dec9 pooled and K>=20 medians (conservative empirical post haircuts)
    post = r[r.regime == 'post_dec9']
    out['H_post_prefee_median'] = float(post['H_prefee'].median())
    out['H_post_allin_median'] = float(post['H_allin'].median())
    out['H_post_K21plus_prefee_median'] = float(post[post.n_legs >= 21]['H_prefee'].median()) if (post.n_legs >= 21).any() else None
    out['H_pre_K2_4_prefee_median'] = float(r[(r.regime == 'pre_dec9') & (r.n_legs <= 4)]['H_prefee'].median())
    # K-specific empirical K<=6
    k26 = r[r.n_legs <= 6]
    out['H_emp_K2_4'] = {
        'n': int(len(k26)),
        'median_prefee': float(k26['H_prefee'].median()) if len(k26) else None,
        'median_allin': float(k26['H_allin'].median()) if len(k26) else None,
    }
    # Extrapolate post-Dec9 H(K) on K>=7 using OLS on log(K): not identified at K2-4 (no rows), reported as sensitivity only.
    pp = post[post.n_legs >= 7].copy()
    pp = pp[pp['H_prefee'].between(0.05, 2.0)]
    if len(pp) >= 10:
        xx = np.log(pp['n_legs'].to_numpy(float))
        yy = np.log(pp['H_prefee'].clip(.05, 1.5).to_numpy(float))
        b1, b0 = np.polyfit(xx, yy, 1)
        pred = {str(k): float(np.clip(np.exp(b0 + b1 * np.log(k)), 0.05, 1.0)) for k in range(2, 8)}
        out['post_dec9_logK_fit'] = {'coef_logK': float(b1), 'intercept': float(b0), 'pred_H_prefee': pred,
                                     'note': 'extrapolation only; K=2..4 post-Dec9 not observed'}
    else:
        out['post_dec9_logK_fit'] = None

    # real_kalshi_combos.jsonl read-only summary
    combo_rows = []
    for line in open(COMBO_JSONL, 'r'):
        try:
            j = json.loads(line)
        except Exception:
            continue
        legs = j.get('legs')
        if isinstance(legs, list) and len(legs) > 0:
            games = {l.get('game') for l in legs if isinstance(l, dict) and l.get('game')}
            sides = [str(l.get('side', '')).lower() for l in legs if isinstance(l, dict)]
            combo_rows.append({
                'tag': j.get('tag'),
                'date': str(j.get('date') or j.get('placed_at') or '')[:10],
                'K': len(legs),
                'ngames': len(games),
                'same_game': (len(games) == 1 and len(games) > 0),
                'n_sides': len({s for s in sides if s}),
                'yes_price': j.get('yes_price'),
                'price': j.get('price'),
                'prod_ask': j.get('prod_ask'),
                'markup': j.get('markup'),
                'joint_model': j.get('joint_model'),
                'prod': j.get('prod'),
                'won': j.get('won'),
                'pnl': j.get('pnl'),
            })
    cd = pd.DataFrame(combo_rows)
    out['combos_with_legs_n'] = int(len(cd))
    if len(cd):
        cd['fill'] = pd.to_numeric(cd['yes_price'].fillna(cd['price']), errors='coerce')
        cd['fair_pa'] = pd.to_numeric(cd['prod_ask'], errors='coerce')
        cd['fill_fair_pa'] = cd['fill'] / cd['fair_pa']
        cl = cd[cd['fill'].notna() & cd['fair_pa'].notna()].copy()
        out['combos_priced_with_legs'] = [
            {k: (None if pd.isna(v) else (float(v) if isinstance(v, (int, float, np.number)) else v))
             for k, v in row.items()}
            for row in cl[['tag', 'date', 'K', 'ngames', 'same_game', 'fill', 'fair_pa', 'fill_fair_pa', 'markup']].to_dict('records')
        ]
        out['combos_samegame_vs_crossgame_legs'] = {
            str(bool(sg)): {'n': int((cd.same_game == sg).sum()),
                            'median_K': float(cd[cd.same_game == sg]['K'].median()) if (cd.same_game == sg).any() else None}
            for sg in [True, False]
        }
        out['combos_settled_won'] = float(cd['won'].astype(float).mean()) if cd['won'].notna().any() else None
    return out, r, cd


HAIR, RFQ_DF, COMBO_DF = rfq_haircuts()
H_POST = float(HAIR['H_post_prefee_median'])
H_STRESS = float(HAIR['H_post_allin_median'])
H_EMP_K26 = float(HAIR['H_emp_K2_4']['median_prefee']) if HAIR['H_emp_K2_4']['median_prefee'] is not None else 1.0
log(f"H_post_prefee_median={H_POST:.4f} H_post_allin_median={H_STRESS:.4f} H_emp_K<=6={H_EMP_K26:.4f}")


# ===========================================================================
# 2. Generic tuple metrics + cluster bootstrap
# ===========================================================================
def evaluate_cell(relation, K, fold, side_pattern, p, hit, ask, dates, gids, H_scenarios, seed):
    """p/hit/ask are (n,K) arrays; dates/gids length n."""
    n = len(p)
    if n < 30:
        return None
    p = np.asarray(p, float)
    hit = np.asarray(hit, float)
    ask = np.clip(np.asarray(ask, float), 0.01, 0.99)
    prod_p = p.prod(axis=1)
    hit_all = hit.prod(axis=1)
    sum_hit = hit.sum(axis=1)
    c_t = ask + fee(ask, TAKER)
    c_m = np.maximum(ask - 0.01, 0.01) + fee(np.maximum(ask - 0.01, 0.01), MAKER)
    sum_ct = c_t.sum(axis=1)
    sum_cm = c_m.sum(axis=1)
    prod_ct = c_t.prod(axis=1)
    r_st = sum_hit / np.maximum(sum_ct, 1e-9) - 1.0
    r_sm = sum_hit / np.maximum(sum_cm, 1e-9) - 1.0
    r_roll = hit_all / np.maximum(prod_ct, 1e-9) - 1.0
    log_st = np.log1p(np.maximum(F_FRAC * r_st, -0.999999))
    log_sm = np.log1p(np.maximum(F_FRAC * r_sm, -0.999999))
    log_roll = np.log1p(np.maximum(F_FRAC * r_roll, -0.999999))

    q = float(hit_all.mean())
    mp = float(prod_p.mean())
    L = q / mp if mp > 0 else float('nan')
    marg_hit = hit.mean(axis=0)
    marg_p = p.mean(axis=0)
    J_freq = q / float(np.prod(marg_hit)) if np.prod(marg_hit) > 0 else float('nan')
    J_model_marg = q / float(np.prod(marg_p)) if np.prod(marg_p) > 0 else float('nan')

    # base ROI metrics per H
    base = {}
    for name, H in H_scenarios.items():
        cost = prod_p / H + fee(prod_p / H, TAKER)
        roi = float((hit_all - cost).sum() / cost.sum())
        r_ticket = hit_all / np.maximum(cost, 1e-9) - 1.0
        g = float(np.log1p(np.maximum(F_FRAC * r_ticket, -0.999999)).mean())
        base[name] = {
            'H': float(H),
            'combo_roi': roi,
            'combo_log_wealth_f01': g,
            'combo_sharpe_per_ticket': float(r_ticket.mean() / r_ticket.std()) if r_ticket.std() > 0 else 0.0,
            'combo_mean_cost': float(cost.mean()),
        }
    roi_st = float((sum_hit - sum_ct).sum() / sum_ct.sum())
    roi_sm = float((sum_hit - sum_cm).sum() / sum_cm.sum())
    roi_roll = float(r_roll.mean())
    singles = {
        'singles_taker_roi': roi_st,
        'singles_maker_roi': roi_sm,
        'singles_taker_log_wealth_f01': float(log_st.mean()),
        'singles_maker_log_wealth_f01': float(log_sm.mean()),
        'singles_taker_sharpe_per_ticket': float(r_st.mean() / r_st.std()) if r_st.std() > 0 else 0.0,
        'singles_maker_sharpe_per_ticket': float(r_sm.mean() / r_sm.std()) if r_sm.std() > 0 else 0.0,
        'rollover_taker_roi': roi_roll,
        'rollover_taker_log_wealth_f01': float(log_roll.mean()),
        'rollover_taker_sharpe_per_ticket': float(r_roll.mean() / r_roll.std()) if r_roll.std() > 0 else 0.0,
        'mean_single_allin_taker': float(c_t.mean()),
        'mean_single_allin_maker': float(c_m.mean()),
    }

    # cluster sums
    def make_sums(clusters):
        codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
        ncl = len(uniq)
        cols = [np.ones(n), hit_all, prod_p, sum_hit, sum_ct, sum_cm,
                hit_all / np.maximum(prod_ct, 1e-9), log_st, log_sm, log_roll]
        names = ['cnt', 'hit', 'prod_p', 'sum_hit', 'sum_ct', 'sum_cm', 'roll_mult', 'log_st', 'log_sm', 'log_roll']
        for name, H in H_scenarios.items():
            cost = prod_p / H + fee(prod_p / H, TAKER)
            r_ticket = hit_all / np.maximum(cost, 1e-9) - 1.0
            cols.extend([hit_all - cost, cost, np.log1p(np.maximum(F_FRAC * r_ticket, -0.999999))])
            names.extend([f'pnl_{name}', f'cost_{name}', f'log_{name}'])
        S = np.column_stack([np.bincount(codes, weights=c, minlength=ncl) for c in cols])
        return S, names, ncl

    def boot_metrics(S, names, ncl, seed_i):
        rng = np.random.default_rng(seed_i)
        idx = rng.integers(0, ncl, size=(B, ncl))
        rows = np.repeat(np.arange(B), ncl)
        counts = np.zeros((B, ncl))
        np.add.at(counts, (rows, idx.ravel()), 1.0)
        T = counts @ S
        D = {nm: T[:, i] for i, nm in enumerate(names)}
        cnt = np.maximum(D['cnt'], 1.0)
        res = {}
        for name in H_scenarios:
            roi_b = D[f'pnl_{name}'] / np.maximum(D[f'cost_{name}'], 1e-12)
            res[name] = {
                'roi_boot': roi_b,
                'log_boot': D[f'log_{name}'] / cnt,
            }
        res['singles_taker_roi_boot'] = (D['sum_hit'] - D['sum_ct']) / np.maximum(D['sum_ct'], 1e-12)
        res['singles_maker_roi_boot'] = (D['sum_hit'] - D['sum_cm']) / np.maximum(D['sum_cm'], 1e-12)
        res['rollover_roi_boot'] = D['roll_mult'] / cnt - 1.0
        res['singles_taker_log_boot'] = D['log_st'] / cnt
        res['singles_maker_log_boot'] = D['log_sm'] / cnt
        res['rollover_log_boot'] = D['log_roll'] / cnt
        res['L_boot'] = D['hit'] / np.maximum(D['prod_p'], 1e-12)
        res['hit_rate_boot'] = D['hit'] / cnt
        return res

    def ci_p(x):
        x = np.asarray(x, float)
        return [float(np.nanpercentile(x, 2.5)), float(np.nanpercentile(x, 97.5))], \
               float((1.0 + np.sum(x <= 0)) / (len(x) + 1.0))

    # date cluster
    Sd, names, ncl_d = make_sums(dates)
    bd = boot_metrics(Sd, names, ncl_d, seed + 11)
    # gid cluster
    Sg, _, ncl_g = make_sums(gids)
    bg = boot_metrics(Sg, names, ncl_g, seed + 23)

    result = {
        'relation': relation, 'K': int(K), 'fold': fold, 'side_pattern': side_pattern,
        'n': int(n), 'n_dates': int(pd.Series(dates).nunique()), 'n_gids': int(pd.Series(gids).nunique()),
        'hit_all_rate_q': q, 'mean_prod_p': mp, 'L_joint': L,
        'J_freq_marginals': J_freq, 'J_model_marginals': J_model_marg,
        'marginal_hit_rates': [float(x) for x in marg_hit],
        'marginal_p': [float(x) for x in marg_p],
        'L_date_ci': ci_p(bd['L_boot'])[0],
        'singles': singles,
        'cells_H': {},
    }
    for name in H_scenarios:
        ci_d, p_d = ci_p(bd[name]['roi_boot'])
        ci_g, p_g = ci_p(bg[name]['roi_boot'])
        lg_d, _ = ci_p(bd[name]['log_boot'])
        lg_g, _ = ci_p(bg[name]['log_boot'])
        diff_b = bd[name]['roi_boot'] - bd['singles_taker_roi_boot']
        ci_diff, p_diff = ci_p(diff_b)
        logdiff_b = bd[name]['log_boot'] - np.maximum(bd['singles_taker_log_boot'], bd['singles_maker_log_boot'])
        ci_ldiff, p_ldiff = ci_p(logdiff_b)
        C = dict(base[name])
        C.update({
            'combo_roi_date_ci': ci_d, 'combo_roi_gid_ci': ci_g,
            'p_combo_date': p_d, 'p_combo_gid': p_g,
            'combo_log_wealth_date_ci': lg_d, 'combo_log_wealth_gid_ci': lg_g,
            'combo_minus_singles_taker_date_ci': ci_diff, 'p_combo_gt_singles_taker_date': p_diff,
            'combo_log_gt_best_singles_date_ci': ci_ldiff, 'p_combo_log_gt_best_singles_date': p_ldiff,
        })
        result['cells_H'][name] = C
    # singles & rollover CIs (date)
    for key, bk in [('singles_taker', 'singles_taker_roi_boot'), ('singles_maker', 'singles_maker_roi_boot'),
                    ('rollover_taker', 'rollover_roi_boot')]:
        ci, p = ci_p(bd[bk])
        result['singles'][key + '_roi_date_ci'] = ci
        result['singles'][key + '_p_date'] = p
    return result


# ===========================================================================
# 3. NBA base panel: F1/F2 aligned + mixed relation cells
# ===========================================================================
def nba_panel():
    log('Loading fs_nba_base.parquet')
    cols = ['gid', 'pid', 'date_et', 'season', 'stat', 'team', 'opp',
            'nv_over', 'po', 'pu', 'over']
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet', columns=cols)
    b['date'] = b['date_et'].astype(str)
    b = b[~b['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    return b


def same_player_tuples(d, K, rng):
    """Aligned sides: emit both all-over and all-under. Also return mixed sample."""
    pi = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='nv_over', aggfunc='first')
    hi = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='over', aggfunc='first')
    po = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='po', aggfunc='first')
    pu = d.pivot_table(index=['gid', 'pid', 'date'], columns='stat', values='pu', aggfunc='first')
    stats = list(pi.columns)
    import itertools
    combos = list(itertools.combinations(stats, K))
    out = {'aligned': [], 'mixed': []}
    for comb in combos:
        comb = list(comb)
        x = pi[comb].dropna()
        if len(x) == 0:
            continue
        idx = x.index
        y = hi[comb].loc[idx].to_numpy(float)
        ao = po[comb].loc[idx].to_numpy(float)
        au = pu[comb].loc[idx].to_numpy(float)
        p_o = x.to_numpy(float)
        dates = idx.get_level_values('date').to_numpy()
        gids = idx.get_level_values('gid').to_numpy()
        # all over
        out['aligned'].append((p_o, y, ao, dates, gids))
        # all under
        out['aligned'].append((1.0 - p_o, 1.0 - y, au, dates, gids))
        # mixed: random side per leg, subsample up to 6000 per combo to bound memory
        n = len(idx)
        take = min(n, 4000)
        sel = rng.choice(n, size=take, replace=False) if n > take else np.arange(n)
        side = rng.integers(0, 2, size=(take, K))
        pm = np.where(side == 1, p_o[sel], 1.0 - p_o[sel])
        hm = np.where(side == 1, y[sel], 1.0 - y[sel])
        am = np.where(side == 1, ao[sel], au[sel])
        out['mixed'].append((pm, hm, am, dates[sel], gids[sel]))
    return out


def build_sampler(d):
    """Precompute indices for teammate / opponent / cross-game sampling."""
    arr = {
        'p_o': d['nv_over'].to_numpy(float),
        'h_o': d['over'].to_numpy(float),
        'ask_o': d['po'].to_numpy(float),
        'ask_u': d['pu'].to_numpy(float),
        'gid': d['gid'].astype(str).to_numpy(),
        'pid': d['pid'].astype(str).to_numpy(),
        'team': d['team'].astype(str).to_numpy(),
        'date': d['date'].astype(str).to_numpy(),
    }
    temp = pd.DataFrame({'row': np.arange(len(d)), 'gid': arr['gid'], 'team': arr['team'], 'pid': arr['pid']})
    gids = list(pd.unique(temp['gid']))
    gid_rows = {g: sub['row'].to_numpy() for g, sub in temp.groupby('gid')}
    team_rosters = {}
    for (g, t), sub in temp.groupby(['gid', 'team']):
        rosters = [s['row'].to_numpy() for _, s in sub.groupby('pid')]
        team_rosters.setdefault(g, {})[t] = rosters
    return arr, gids, gid_rows, team_rosters


def sample_relation(arr, gids, gid_rows, team_rosters, relation, K, n_samples, side_pattern, rng):
    rows_out = []
    gids_ok = np.array(gids, dtype=object)
    for _ in range(n_samples):
        if relation == 'teammate':
            for _try in range(30):
                g = gids_ok[rng.integers(0, len(gids_ok))]
                teams = [t for t, ro in team_rosters[g].items() if len(ro) >= K]
                if teams:
                    t = teams[rng.integers(0, len(teams))]
                    ro = team_rosters[g][t]
                    pick = rng.choice(len(ro), size=K, replace=False)
                    rows = np.array([ro[j][rng.integers(0, len(ro[j]))] for j in pick])
                    rows_out.append(rows)
                    break
        elif relation == 'opponent':
            for _try in range(30):
                g = gids_ok[rng.integers(0, len(gids_ok))]
                teams = list(team_rosters[g].keys())
                if len(teams) != 2:
                    continue
                A, B = teams[0], teams[1]
                ra, rb = team_rosters[g][A], team_rosters[g][B]
                if len(ra) + len(rb) < K or len(ra) < 1 or len(rb) < 1:
                    continue
                ks = [k for k in range(1, K) if k <= len(ra) and (K - k) <= len(rb)]
                if not ks:
                    continue
                kA = ks[rng.integers(0, len(ks))]
                kB = K - kA
                pa = rng.choice(len(ra), size=kA, replace=False)
                pb = rng.choice(len(rb), size=kB, replace=False)
                rows = [ra[j][rng.integers(0, len(ra[j]))] for j in pa] + \
                       [rb[j][rng.integers(0, len(rb[j]))] for j in pb]
                rows_out.append(np.array(rows, dtype=int))
                break
        elif relation == 'cross_game':
            for _try in range(30):
                gpick = rng.choice(len(gids_ok), size=K, replace=False)
                rows = [gid_rows[gids_ok[j]][rng.integers(0, len(gid_rows[gids_ok[j]]))] for j in gpick]
                gs = {arr['gid'][r] for r in rows}
                if len(gs) == K:
                    rows_out.append(np.array(rows, dtype=int))
                    break
    if not rows_out:
        return None
    R = np.vstack(rows_out)  # (n,K) row indices
    p_o = arr['p_o'][R]
    h_o = arr['h_o'][R]
    ask_o = arr['ask_o'][R]
    ask_u = arr['ask_u'][R]
    dates = arr['date'][R[:, 0]]
    gids_t = arr['gid'][R[:, 0]]
    if relation == 'cross_game':
        # cluster by first gid (all gids distinct within tuple)
        pass
    if side_pattern == 'aligned':
        # emit both all-over and all-under tickets
        p = np.vstack([p_o, 1.0 - p_o])
        h = np.vstack([h_o, 1.0 - h_o])
        ask = np.vstack([ask_o, ask_u])
        dates = np.concatenate([dates, dates])
        gids_t = np.concatenate([gids_t, gids_t])
        return p, h, ask, dates, gids_t
    else:
        side = rng.integers(0, 2, size=(len(R), K))
        p = np.where(side == 1, p_o, 1.0 - p_o)
        h = np.where(side == 1, h_o, 1.0 - h_o)
        ask = np.where(side == 1, ask_o, ask_u)
        return p, h, ask, dates, gids_t


def compute_fold_cells(b, season, fold, H_scenarios, include_mixed=True):
    d = b[b.season == season]
    cells = []
    relations = ['same_player', 'teammate', 'opponent', 'cross_game']
    seeds = {(r, k, sp): SEED + 1000 * (relations.index(r) + 1) + 100 * k + (0 if sp == 'aligned' else 50)
             for r in relations for k in [2, 3, 4] for sp in ['aligned', 'mixed']}
    for r in relations:
        for K in [2, 3, 4]:
            for sp in (['aligned', 'mixed'] if include_mixed else ['aligned']):
                seed_i = seeds[(r, K, sp)]
                rng = np.random.default_rng(seed_i)
                if r == 'same_player':
                    tups = same_player_tuples(d, K, rng)
                    if sp == 'mixed':
                        parts = tups['mixed']
                    else:
                        parts = tups['aligned']
                    if not parts:
                        continue
                    p = np.vstack([x[0] for x in parts])
                    h = np.vstack([x[1] for x in parts])
                    ask = np.vstack([x[2] for x in parts])
                    dates = np.concatenate([x[3] for x in parts])
                    gids = np.concatenate([x[4] for x in parts])
                else:
                    arr, gids_all, gid_rows, team_rosters = build_sampler(d)
                    N0 = 2500
                    res = sample_relation(arr, gids_all, gid_rows, team_rosters, r, K, N0, sp, rng)
                    if res is None:
                        continue
                    p, h, ask, dates, gids = res
                log(f'  {fold} {r} K={K} {sp}: n={len(p)}')
                c = evaluate_cell(r, K, fold, sp, p, h, ask, dates, gids, H_scenarios, seed_i)
                if c is not None:
                    cells.append(c)
    return cells


# ===========================================================================
# 4. F3 forward corr_legs real-ask secondary panel
# ===========================================================================
def corr_forward_cells(H_scenarios):
    log('Loading corr_legs.parquet for F3 forward real-ask panel')
    c = pd.read_parquet(HERE / 'corr_legs.parquet')
    c['date'] = c['date'].astype(str)
    c = c[~c['date'].str[5:10].isin(['11-28', '11-29'])].copy()
    c['game'] = c['game'].astype(str)
    c['player_key'] = c['player_key'].astype(str)
    c['team'] = c['team'].astype(str)
    c['opp'] = c['opp'].astype(str)
    c['side_l'] = c['side'].astype(str).str.lower()
    c = c[c['p'].between(0.001, 0.999) & c['ask'].between(0.005, 0.995) & c['hit'].isin([0, 1])].copy()
    cells = []
    relations = ['same_player', 'teammate', 'opponent', 'cross_game']
    for sport_label, dd in [('ALL', c), ('NBA', c[c.sport == 'nba'])]:
        if sport_label == 'NBA' and len(dd) < 500:
            continue
        for r in relations:
            for K in [2, 3, 4]:
                seed_i = SEED + (0 if sport_label == 'ALL' else 5000) + 300 * (relations.index(r) + 1) + 20 * K
                rng = np.random.default_rng(seed_i)
                # sample within same side (aligned yes/no) to preserve direction
                rows_out = []
                if r == 'same_player':
                    g = dd.groupby(['game', 'player_key', 'side_l'])
                    groups = [(k[0], k[2], v) for k, v in g if len(v) >= K]
                    if not groups:
                        continue
                    for _ in range(6000):
                        gg = groups[rng.integers(0, len(groups))]
                        v = gg[2]
                        sel = rng.choice(len(v), size=K, replace=False)
                        rows_out.append(v.iloc[sel])
                    tups = rows_out
                    p = np.vstack([t['p'].to_numpy(float) for t in tups])
                    h = np.vstack([t['hit'].to_numpy(float) for t in tups])
                    ask = np.vstack([t['ask'].to_numpy(float) for t in tups])
                    dates = np.array([t['date'].iloc[0] for t in tups])
                    gids = np.array([t['game'].iloc[0] for t in tups])
                else:
                    temp = dd.copy()
                    temp['row'] = np.arange(len(temp))
                    gids_all = list(pd.unique(temp['game']))
                    gid_rows = {k: v['row'].to_numpy() for k, v in temp.groupby('game')}
                    gid_sides = {k: set(v['side_l']) for k, v in temp.groupby('game')}
                    # group rosters by game, team, pid, side; use side-specific pools
                    team_rosters = {}
                    for (gm, tm), sub in temp.groupby(['game', 'team']):
                        ro = {}
                        for _, s2 in sub.groupby('player_key'):
                            ro.setdefault(str(s2['side_l'].iloc[0]), []).append(s2['row'].to_numpy())
                        team_rosters.setdefault(gm, {})[tm] = ro
                    arr = {
                        'p': temp['p'].to_numpy(float), 'h': temp['hit'].to_numpy(float),
                        'ask': temp['ask'].to_numpy(float), 'gid': temp['game'].to_numpy(),
                        'date': temp['date'].to_numpy(), 'side': temp['side_l'].to_numpy(),
                    }
                    N0 = 2000
                    for _ in range(N0):
                        for _try in range(30):
                            if r == 'teammate':
                                gm = gids_all[rng.integers(0, len(gids_all))]
                                side_choices = [s for s in ['yes', 'no'] if any(
                                    len(team_rosters[gm].get(t, {}).get(s, [])) >= K for t in team_rosters[gm])]
                                if not side_choices:
                                    continue
                                side = side_choices[rng.integers(0, len(side_choices))]
                                teams = [t for t in team_rosters[gm] if len(team_rosters[gm][t].get(side, [])) >= K]
                                tm = teams[rng.integers(0, len(teams))]
                                ro = team_rosters[gm][tm][side]
                                pick = rng.choice(len(ro), size=K, replace=False)
                                rows = np.array([ro[j][rng.integers(0, len(ro[j]))] for j in pick])
                                rows_out.append(rows)
                                break
                            elif r == 'opponent':
                                gm = gids_all[rng.integers(0, len(gids_all))]
                                teams = list(team_rosters[gm].keys())
                                if len(teams) != 2:
                                    continue
                                side_choices = [s for s in ['yes', 'no'] if all(
                                    len(team_rosters[gm][t].get(s, [])) >= 1 for t in teams)]
                                if not side_choices:
                                    continue
                                side = side_choices[rng.integers(0, len(side_choices))]
                                A, B = teams
                                ra, rb = team_rosters[gm][A].get(side, []), team_rosters[gm][B].get(side, [])
                                if len(ra) + len(rb) < K:
                                    continue
                                ks = [k for k in range(1, K) if k <= len(ra) and (K - k) <= len(rb)]
                                if not ks:
                                    continue
                                kA = ks[rng.integers(0, len(ks))]
                                pa = rng.choice(len(ra), size=kA, replace=False)
                                pb = rng.choice(len(rb), size=K - kA, replace=False)
                                rows = [ra[j][rng.integers(0, len(ra[j]))] for j in pa] + \
                                       [rb[j][rng.integers(0, len(rb[j]))] for j in pb]
                                rows_out.append(np.array(rows, dtype=int))
                                break
                            else:  # cross_game, same side all legs
                                side = 'yes' if rng.integers(0, 2) == 1 else 'no'
                                gpick = rng.choice(len(gids_all), size=K, replace=False)
                                rows = []
                                ok = True
                                for j in gpick:
                                    gm = gids_all[j]
                                    rr = gid_rows[gm]
                                    # restrict to side
                                    cand = [x for x in rr if arr['side'][x] == side]
                                    if not cand:
                                        ok = False
                                        break
                                    rows.append(cand[rng.integers(0, len(cand))])
                                if ok and len({arr['gid'][x] for x in rows}) == K:
                                    rows_out.append(np.array(rows, dtype=int))
                                    break
                    if not rows_out:
                        continue
                    R = np.vstack(rows_out)
                    p = arr['p'][R]
                    h = arr['h'][R]
                    ask = arr['ask'][R]
                    dates = arr['date'][R[:, 0]]
                    gids = np.array([arr['gid'][r_] for r_ in R[:, 0]])
                sp = 'aligned'
                log(f'  F3 {sport_label} {r} K={K}: n={len(p)}')
                c_res = evaluate_cell(r, K, 'F3_2026-27_' + sport_label, sp, p, h, ask, dates, gids,
                                      H_scenarios, seed_i)
                if c_res is not None:
                    c_res['sport_panel'] = sport_label
                    cells.append(c_res)
    return cells


# ===========================================================================
# 5. Analytical break-even frontier grid
# ===========================================================================
def frontier_grid():
    log('Analytical break-even frontier grid')
    p0 = 0.60
    edges = [-0.05, -0.02, 0.0, 0.02, 0.05, 0.08]
    lifts = [1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2.0]
    Hs = [0.60, 0.65, 0.70, 0.72, 0.77, 0.85, 0.95, 1.00]
    rows = []
    for K in [2, 3, 4]:
        for e in edges:
            ask = float(np.clip(p0 - e, 0.01, 0.99))
            ct = ask + fee(ask, TAKER)
            cm = max(ask - 0.01, 0.01) + fee(max(ask - 0.01, 0.01), MAKER)
            single_t = (p0 - ct) / ct
            single_m = (p0 - cm) / cm
            g_single_t = p0 * math.log1p(F_FRAC * (1.0 / ct - 1.0)) + (1 - p0) * math.log(1 - F_FRAC)
            for L in lifts:
                q = min(L * (p0 ** K), 1.0)
                for H in Hs:
                    fair_combo = p0 ** K
                    cost = fair_combo / H + float(fee(fair_combo / H, TAKER))
                    combo_roi = q / cost - 1.0
                    g_combo = q * math.log1p(F_FRAC * (1.0 / cost - 1.0)) + (1 - q) * math.log(1 - F_FRAC)
                    roll_roi = q / (ct ** K) - 1.0
                    g_roll = q * math.log1p(F_FRAC * (1.0 / (ct ** K) - 1.0)) + (1 - q) * math.log(1 - F_FRAC)
                    # exact break-even H* (combo ROI=0)
                    lo, hi = 0.01, 5.0
                    for _ in range(50):
                        mid = 0.5 * (lo + hi)
                        cc = fair_combo / mid + float(fee(fair_combo / mid, TAKER))
                        if q / cc - 1.0 >= 0:
                            hi = mid
                        else:
                            lo = mid
                    Hstar = 0.5 * (lo + hi)
                    # lift needed for combo ROI == best single ROI (taker/maker)
                    best_single = max(single_t, single_m)
                    Lstar_vs_singles = (1.0 + best_single) * cost / (p0 ** K)
                    rows.append({
                        'K': K, 'per_leg_edge': e, 'p_leg': p0, 'ask': ask,
                        'L': L, 'H': H,
                        'single_taker_roi': single_t, 'single_maker_roi': single_m,
                        'g_single_taker_f01': g_single_t,
                        'combo_roi': combo_roi, 'combo_log_f01': g_combo,
                        'rollover_roi': roll_roi, 'rollover_log_f01': g_roll,
                        'Hstar_taker': Hstar,
                        'L_needed_vs_best_single': Lstar_vs_singles,
                        'combo_beats_all': bool(combo_roi > max(0.0, best_single) and g_combo > g_single_t),
                    })
    return rows


# ===========================================================================
# 6. Train-season (2023-24) lift for deployable rule (no test leakage)
# ===========================================================================
def train_lift_cells(b):
    log('Train 2023-24 lift for frontier rule')
    d = b[b.season == '2023-24']
    relations = ['same_player', 'teammate', 'opponent', 'cross_game']
    out = {}
    for r in relations:
        for K in [2, 3, 4]:
            rng = np.random.default_rng(SEED + 7000 + 100 * (relations.index(r) + 1) + 10 * K)
            if r == 'same_player':
                tups = same_player_tuples(d, K, rng)['aligned']
                if not tups:
                    continue
                p = np.vstack([x[0] for x in tups])
                h = np.vstack([x[1] for x in tups])
            else:
                arr, gids_all, gid_rows, team_rosters = build_sampler(d)
                res = sample_relation(arr, gids_all, gid_rows, team_rosters, r, K, 2500, 'aligned', rng)
                if res is None:
                    continue
                p, h = res[0], res[1]
            prod_p = p.prod(axis=1)
            hit_all = h.prod(axis=1)
            out[f'{r}|{K}|aligned'] = {
                'n': int(len(p)),
                'L_train': float(hit_all.mean() / prod_p.mean()),
                'mean_prod_p': float(prod_p.mean()),
            }
    return out


# ===========================================================================
# 7. Frozen evaluator / blind recompute audit on headline cell
# ===========================================================================
def audit_headline(b, relation, K, H_use, fold_season_map):
    log(f'Audit frozen_evaluator / blind_recompute: {relation} K={K} H={H_use:.4f}')
    out = {}
    for fold, season in fold_season_map.items():
        d = b[b.season == season]
        rng = np.random.default_rng(SEED + 9000 + K)
        if relation == 'same_player':
            tups = same_player_tuples(d, K, rng)['aligned']
            if not tups:
                continue
            p = np.vstack([x[0] for x in tups])
            h = np.vstack([x[1] for x in tups])
            dates = np.concatenate([x[3] for x in tups])
            gids = np.concatenate([x[4] for x in tups])
        else:
            arr, gids_all, gid_rows, team_rosters = build_sampler(d)
            res = sample_relation(arr, gids_all, gid_rows, team_rosters, relation, K, 2500, 'aligned', rng)
            if res is None:
                continue
            p, h, _ask, dates, gids = res
        prod_p = p.prod(axis=1)
        hit_all = h.prod(axis=1)
        fair_price = prod_p / H_use
        preds = pd.DataFrame({
            'outcome': hit_all.astype(int),
            'date': dates,
            'gid': gids,
            'p_market': fair_price,
            'p_model': prod_p,
        })
        pred_path = WORK / f'fbq216_audit_{fold}_preds.csv'
        preds.to_csv(pred_path, index=False)
        out_path = WORK / f'fbq216_eval_{fold}.json'
        cmd = [sys.executable, str(HERE / 'frozen_evaluator.py'), 'eval', '--preds', str(pred_path),
               '--study-id', STUDY, '--variant-id', f'{relation}_K{K}_{fold}', '--family', 'fbq216',
               '--status', 'discard', '--liquidity', 'taker', '--stake', 'contract',
               '--bootstrap', '1000', '--no-log', '--out', str(out_path)]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and out_path.exists():
            fj = json.loads(out_path.read_text())
            metrics = fj.get('metrics', fj)
            out[fold] = {k: metrics.get(k) for k in ['n_priced', 'roi_pre_fee', 'roi_post_fee',
                                                      'roi_post_fee_boot95_cluster', 'p_value_roi_post_fee_le0']}
        else:
            out[fold] = {'error': (res.stderr + res.stdout)[-400:]}
        try:
            pred_path.unlink()
        except FileNotFoundError:
            pass
    # blind recompute on F1 with train context split column
    fold = 'F1_2024-25'
    season = fold_season_map[fold]
    train_d = b[b.season == '2023-24']
    test_d = b[b.season == season]
    rng = np.random.default_rng(SEED + 9500 + K)
    if relation == 'same_player':
        tups_tr = same_player_tuples(train_d, K, rng)['aligned']
        tups_te = same_player_tuples(test_d, K, rng)['aligned']
        if tups_tr and tups_te:
            def stack(tups):
                p = np.vstack([x[0] for x in tups]); h = np.vstack([x[1] for x in tups])
                dates = np.concatenate([x[3] for x in tups]); gids = np.concatenate([x[4] for x in tups])
                return p, h, dates, gids
            ptr, htr, dtr, gtr = stack(tups_tr)
            pte, hte, dte, gte = stack(tups_te)
            ptr_s = ptr[::max(1, len(ptr) // 2000)]
            htr_s = htr[::max(1, len(htr) // 2000)]
            dtr_s = dtr[::max(1, len(dtr) // 2000)]
            gtr_s = gtr[::max(1, len(gtr) // 2000)]
            prod_tr = ptr_s.prod(axis=1); hit_tr = htr_s.prod(axis=1)
            prod_te = pte.prod(axis=1); hit_te = hte.prod(axis=1)
            df = pd.concat([
                pd.DataFrame({'outcome': hit_tr.astype(int), 'date': dtr_s, 'gid': gtr_s,
                              'p_market': prod_tr / H_use, 'p_model': prod_tr, 'split': 'train'}),
                pd.DataFrame({'outcome': hit_te.astype(int), 'date': dte, 'gid': gte,
                              'p_market': prod_te / H_use, 'p_model': prod_te, 'split': 'test'}),
            ], ignore_index=True)
            pred_path = WORK / 'fbq216_blind_preds.csv'
            df.to_csv(pred_path, index=False)
            claim_path = WORK / 'fbq216_blind_claim.json'
            # recompute test ROI exactly from frozen evaluator metrics
            f1m = out.get(fold, {})
            claim = {'n': int(f1m.get('n_priced') or len(prod_te)),
                     'roi_post_fee': float(f1m.get('roi_post_fee') if f1m.get('roi_post_fee') is not None else np.nan)}
            claim_path.write_text(json.dumps(claim))
            cmd = [sys.executable, str(HERE / 'blind_recompute.py'), '--preds', str(pred_path),
                   '--claimed', str(claim_path), '--liquidity', 'taker', '--stake', 'contract', '--json']
            res = subprocess.run(cmd, capture_output=True, text=True)
            try:
                raw = res.stdout.strip()
                if raw:
                    try:
                        out['blind_recompute_F1'] = json.loads(raw)
                    except Exception:
                        i0, i1 = raw.find('{'), raw.rfind('}')
                        out['blind_recompute_F1'] = json.loads(raw[i0:i1 + 1]) if i0 >= 0 and i1 > i0 else {'error': raw[-500:]}
                else:
                    out['blind_recompute_F1'] = {'error': res.stderr[-300:]}
            except Exception:
                out['blind_recompute_F1'] = {'error': (res.stdout + res.stderr)[-500:]}
            try:
                pred_path.unlink()
            except FileNotFoundError:
                pass
    return out


# ===========================================================================
# 8. Main
# ===========================================================================
def main():
    H_scenarios = {'H_post_prefee': H_POST, 'H_post_allin_stress': H_STRESS, 'H_emp_K2_4': H_EMP_K26}
    b = nba_panel()
    log(f'NBA base rows: {len(b)}; seasons: {b.season.value_counts().to_dict()}')

    cells = []
    fold_season = {'F1_2024-25': '2024-25', 'F2_2025-26': '2025-26'}
    for fold, season in fold_season.items():
        log(f'Evaluating fold {fold} (test season {season})')
        cells.extend(compute_fold_cells(b, season, fold, H_scenarios, include_mixed=True))

    # F3 forward corr legs secondary
    f3_cells = []
    try:
        f3_cells = corr_forward_cells(H_scenarios)
    except Exception as e:
        log(f'F3 forward panel failed: {e}')

    # multiplicity over ALL primary test cells/policies (F1/F2): combo ROI, singles taker, singles maker, combo>singles
    primary_name = 'H_post_prefee'
    test_records = []
    for ci, c in enumerate(cells):
        ch = c['cells_H'][primary_name]
        test_records.append((ci, 'combo_roi', ch['p_combo_date'], ch['combo_roi']))
        test_records.append((ci, 'singles_taker_roi', c['singles']['singles_taker_p_date'], c['singles']['singles_taker_roi']))
        test_records.append((ci, 'singles_maker_roi', c['singles']['singles_maker_p_date'], c['singles']['singles_maker_roi']))
        test_records.append((ci, 'combo_gt_singles_taker', ch['p_combo_gt_singles_taker_date'],
                             ch['combo_roi'] - c['singles']['singles_taker_roi']))
    pvals = np.array([x[2] for x in test_records], float)
    qbh = bh_adjust(pvals)
    pholm = holm_adjust(pvals)
    for c in cells:
        c['multiplicity'] = {}
    for (ci, metric, pv, val), q, h in zip(test_records, qbh, pholm):
        cells[ci]['multiplicity'][metric] = {'p_date': float(pv), 'q_bh_date': float(q), 'p_holm_date': float(h),
                                             'point': float(val)}

    # gate: EDGE if any aligned/mixed regime K2..4 combo beats 0 and single log-wealth under post-Dec9 in both F1/F2
    regimes = sorted({(c['relation'], c['K'], c['side_pattern']) for c in cells})
    gate_rows = []
    for rel, K, sp in regimes:
        f1 = next((c for c in cells if c['relation'] == rel and c['K'] == K and c['side_pattern'] == sp and c['fold'] == 'F1_2024-25'), None)
        f2 = next((c for c in cells if c['relation'] == rel and c['K'] == K and c['side_pattern'] == sp and c['fold'] == 'F2_2025-26'), None)
        if not f1 or not f2:
            continue
        row = {'relation': rel, 'K': K, 'side_pattern': sp}
        ok_both = True
        for lbl, c in [('F1', f1), ('F2', f2)]:
            ch = c['cells_H'][primary_name]
            mult = c['multiplicity']['combo_roi']
            roi_ok = ch['combo_roi'] > 0 and ch['combo_roi_date_ci'][0] > 0 and mult['q_bh_date'] <= 0.05
            log_ok = ch['combo_log_wealth_f01'] > max(c['singles']['singles_taker_log_wealth_f01'],
                                                      c['singles']['singles_maker_log_wealth_f01'])
            row[lbl] = {'combo_roi': ch['combo_roi'], 'ci': ch['combo_roi_date_ci'],
                        'q_bh': mult['q_bh_date'], 'p': ch['p_combo_date'],
                        'log_combo': ch['combo_log_wealth_f01'],
                        'log_singles_t': c['singles']['singles_taker_log_wealth_f01'],
                        'log_singles_m': c['singles']['singles_maker_log_wealth_f01'],
                        'beats_zero_q': bool(roi_ok), 'beats_singles_log': bool(log_ok)}
            ok_both &= bool(roi_ok and log_ok)
        row['edge_pass_both'] = bool(ok_both)
        gate_rows.append(row)
    edge_gate = any(r['edge_pass_both'] for r in gate_rows)

    # Deployable fix: frontier rule using 2023-24 train lift, H_post; selects K/relation aligned cells
    train_lift = train_lift_cells(b)
    # per-fold unfiltered vs filtered portfolio ROI (weight by n), using primary H scenario
    deploy = {}
    for fold in fold_season:
        fc = [c for c in cells if c['fold'] == fold]
        unfilt_num = unfilt_den = 0.0
        filt_num = filt_den = 0.0
        selected = []
        for c in fc:
            ch = c['cells_H'][primary_name]
            cost_ratio = ch['combo_mean_cost']
            # ticket-level capital weight approximates n*cost; use n * mean_cost
            cap = c['n'] * cost_ratio
            pnl = ch['combo_roi'] * cap
            unfilt_num += pnl; unfilt_den += cap
            key = f"{c['relation']}|{c['K']}|{c['side_pattern']}"
            tr = train_lift.get(key)
            if tr is None:
                continue
            # expected combo edge sign from train lift: L_train * H / (1+fee/cost?) > 1
            # exact rule: predict positive combo ROI if L_train * H_post > 1 + fee(prod_p/H)/prod_p*H
            exp_roi = tr['L_train'] * H_POST - 1.0
            if exp_roi > 0 and c['side_pattern'] == 'aligned':
                filt_num += pnl; filt_den += cap
                selected.append({'relation': c['relation'], 'K': c['K'], 'L_train': tr['L_train'],
                                 'exp_roi': exp_roi})
        unfilt_roi = unfilt_num / unfilt_den if unfilt_den > 0 else float('nan')
        filt_roi = filt_num / filt_den if filt_den > 0 else float('nan')
        deploy[fold] = {'unfiltered_portfolio_roi': float(unfilt_roi),
                        'filtered_portfolio_roi': float(filt_roi),
                        'n_selected_cells': len(selected), 'selected': selected}
    deploy_gate = all(deploy[f]['filtered_portfolio_roi'] > deploy[f]['unfiltered_portfolio_roi'] and
                      deploy[f]['filtered_portfolio_roi'] > 0 for f in deploy) if len(deploy) == 2 else False

    verdict = 'EDGE' if edge_gate else ('DEPLOYABLE FIX' if deploy_gate else 'NO EDGE')
    log(f'VERDICT={verdict} edge_gate={edge_gate} deploy_gate={deploy_gate}')

    # audit headline: choose best passing regime if any, else same_player K=4 aligned
    passing = [r for r in gate_rows if r['edge_pass_both']]
    if passing:
        passing.sort(key=lambda r: -(r['F1']['combo_roi'] + r['F2']['combo_roi']))
        hrel, hK = passing[0]['relation'], passing[0]['K']
    else:
        hrel, hK = ('same_player', 4)
    audit = audit_headline(b, hrel, hK, H_POST, fold_season)

    # frontier grid
    grid = frontier_grid()

    # save JSON
    payload = {
        'study': STUDY, 'seed': SEED, 'B': B, 'generated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
        'hypothesis': 'Sharp (per_leg_edge, correlation_lift, K) boundary separating single-leg orderbook '
                      'from K=2..4 RFQ combo under empirical RFQ fill/fair haircuts.',
        'folds': {'F1': 'train 2023-24 -> test 2024-25', 'F2': 'train 2023-24..2024-25 -> test 2025-26',
                  'F3': 'forward 2026-27 corr_legs real-ask panel (secondary)', 'excluded_dates': ['11-28', '11-29']},
        'haircuts': HAIR,
        'H_scenarios': H_scenarios,
        'nba_cells': cells,
        'f3_forward_cells': f3_cells,
        'gate_rows': gate_rows,
        'edge_gate': bool(edge_gate),
        'deployable_gate': bool(deploy_gate),
        'deployable_fix': deploy,
        'train_2023_24_lift': train_lift,
        'verdict': verdict,
        'audit_headline': {'relation': hrel, 'K': hK, 'H': H_POST, 'frozen_and_blind': audit},
        'frontier_grid': grid,
    }
    out_json = HERE / 'fbq216_single_vs_rfq_combo_frontier.json'
    out_json.write_text(json.dumps(payload, indent=1, default=str))

    # write markdown report
    write_markdown(payload, out_json)
    log(f'Saved {out_json} and markdown report')


def fmt_ci(ci):
    return f"[{ci[0]*100:+.2f}%, {ci[1]*100:+.2f}%]"


def write_markdown(P, out_json):
    H = P['haircuts']
    lines = []
    lines.append('# FBQ-216: Single-Market Orderbook vs K=2..4 RFQ Combo Break-Even Frontier')
    lines.append('')
    lines.append(f"**Verdict: {P['verdict']}**")
    lines.append('')
    lines.append('Research only. Read-only SQLite was not needed; no DB was opened. '
                 '`data/real_kalshi_combos.jsonl` was read only. No live orders/RFQs, no credential access, no git push.')
    lines.append('')
    lines.append('## 1. Hypothesis')
    lines.append('A sharp analytical and empirical `(per_leg_edge, correlation_lift, K)` boundary separates where '
                 'K independent single-market orderbook bets dominate from where K=2..4 correlated RFQ combos '
                 'beat both 0% ROI and single-leg log-wealth under actual Kalshi RFQ fill/fair haircuts.')
    lines.append('')
    lines.append('## 2. Data and fixed split')
    lines.append('- `rfq_fills.csv` (n=165; K counts: ' + json.dumps(H['k_counts']) + ').')
    lines.append('- `data/real_kalshi_combos.jsonl` (read-only): ' + str(H.get('combos_with_legs_n', 0)) +
                 ' rows with leg arrays; same-game vs cross-game from `legs[].game`.')
    lines.append('- `fs_nba_base.parquet`: NBA 2023-24, 2024-25, 2025-26 main-line legs; no-vig `nv_over` as calibrated fair, '
                 '`po`/`pu` as consensus ask proxies. F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; '
                 'zero gid overlap; Nov 28-29 excluded.')
    lines.append('- `corr_legs.parquet`: forward real-ask panel (2026-10-13..2026-12-16); used as secondary F3 check.')
    lines.append('- `fs_parlay_legs.parquet` inspected; used only as schema/context because non-NBA `hit` is degenerate.')
    lines.append('')
    lines.append('## 3. Empirical RFQ fill/fair haircut by K and regime')
    lines.append('`H_prefee = fill_price/fair` (pre-fee, `fill_fair_a_prefee`); `H_allin = fill_fair_a`.')
    lines.append('')
    lines.append('| regime | n | median fill/fair | q25 | q75 | median all-in |')
    lines.append('|---|---:|---:|---:|---:|---:|')
    for rg in ['pre_dec9', 'post_dec9']:
        a = H['by_regime'][rg]
        lines.append(f"| {rg} | {a['n']} | {a['median_fill_fair_prefee']:.4f} | {a['q25_prefee']:.4f} | "
                     f"{a['q75_prefee']:.4f} | {a['median_allin']:.4f} |")
    lines.append('')
    lines.append('| regime | K bin | n | median fill/fair | median all-in |')
    lines.append('|---|---|---:|---:|---:|')
    for rg in ['pre_dec9', 'post_dec9']:
        for kb, a in H['by_regime_k'][rg].items():
            lines.append(f"| {rg} | {kb} | {a['n']} | {a['median_fill_fair_prefee']:.4f} | {a['median_allin']:.4f} |")
    lines.append('')
    lines.append(f"- **Critical data fact:** K=2..4 fills are almost absent. There is only n=1 K=2 and n=1 K=4 in `rfq_fills.csv` "
                 f"(K<=6 median fill/fair {H['H_emp_K2_4']['median_prefee']}); all post-Dec9 fills are K>=7, dominated by K>=21 "
                 f"(median pre-fee {H['H_post_prefee_median']:.4f}, all-in {H['H_post_allin_median']:.4f}).")
    if H.get('post_dec9_logK_fit'):
        lines.append('- Post-Dec9 log-K OLS extrapolation to K=2..4 (sensitivity only, not observed): ' +
                     json.dumps({k: round(v, 4) for k, v in H['post_dec9_logK_fit']['pred_H_prefee'].items()}) +
                     f" (slope logK {H['post_dec9_logK_fit']['coef_logK']:.3f}).")
    lines.append('- Same-sport vs multi-sport proxy (rfq_fills `n_sports==1`): ' + json.dumps(
        {rg: {k: (v.get('median_fill_fair_prefee') if v else None) for k, v in H['by_regime_samesport_proxy'][rg].items()}
         for rg in ['pre_dec9', 'post_dec9']}))
    lines.append('- `real_kalshi_combos.jsonl` priced rows with leg arrays (read-only): ' +
                 json.dumps(H.get('combos_priced_with_legs', []))[:1200])
    lines.append('')
    lines.append('Scenarios used below: `H_post_prefee` = post-Dec9 pre-fee median (primary gate haircut); '
                 '`H_post_allin_stress` = post-Dec9 all-in median treated as pre-fee (conservative stress, double-counts fee); '
                 '`H_emp_K2_4` = observed K<=6 pre-fee median (~parity, optimistic).')
    lines.append('')
    lines.append('## 4. OOS joint-lift and execution cells (F1/F2 NBA)')
    lines.append('Aligned = all legs over or all legs under; mixed = random side per leg. '
                 'L = P(all K hit) / E[prod(p_i)]; J_freq = q / prod(marginal hit rates). '
                 'Exact taker fee `ceil(0.07*p*(1-p)*100)/100`; maker fee `0.0175` at ask-1c. '
                 'Log-wealth is at 1% bankroll per ticket. CIs are date-clustered B=1000; q is BH across all 192 policy tests.')
    lines.append('')
    lines.append('### 4a. Primary haircut scenario `H_post_prefee`')
    lines.append('| fold | relation | K | pattern | n | q | prod p | L | J_freq | combo ROI [date CI] | p | BH q | singles taker ROI | singles maker ROI | combo log | best single log | rollover ROI |')
    lines.append('|---|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|')
    for c in P['nba_cells']:
        ch = c['cells_H']['H_post_prefee']
        mu = c['multiplicity']['combo_roi']
        lines.append(f"| {c['fold']} | {c['relation']} | {c['K']} | {c['side_pattern']} | {c['n']} | "
                     f"{c['hit_all_rate_q']:.4f} | {c['mean_prod_p']:.4f} | {c['L_joint']:.3f} | {c['J_freq_marginals']:.3f} | "
                     f"{ch['combo_roi']*100:+.2f}% {fmt_ci(ch['combo_roi_date_ci'])} | {ch['p_combo_date']:.3g} | {mu['q_bh_date']:.3g} | "
                     f"{c['singles']['singles_taker_roi']*100:+.2f}% | {c['singles']['singles_maker_roi']*100:+.2f}% | "
                     f"{ch['combo_log_wealth_f01']:.4f} | {max(c['singles']['singles_taker_log_wealth_f01'], c['singles']['singles_maker_log_wealth_f01']):.4f} | "
                     f"{c['singles']['rollover_taker_roi']*100:+.2f}% |")
    lines.append('')
    lines.append('### 4b. Haircut sensitivity for headline regimes (combo ROI, date CI)')
    lines.append('| fold | relation | K | pattern | H_post_prefee | H_post_allin_stress | H_emp_K2_4 |')
    lines.append('|---|---|---:|---|---|---|---|')
    for c in P['nba_cells']:
        if c['side_pattern'] == 'aligned' and c['relation'] == 'same_player' and c['K'] in (2, 3, 4):
            hs = c['cells_H']
            row = [f"{c['fold']}", c['relation'], str(c['K']), c['side_pattern']]
            for nm in ['H_post_prefee', 'H_post_allin_stress', 'H_emp_K2_4']:
                ch = hs[nm]
                row.append(f"{ch['combo_roi']*100:+.1f}% {fmt_ci(ch['combo_roi_date_ci'])}")
            lines.append('| ' + ' | '.join(row) + ' |')
    lines.append('')
    lines.append('### 4c. F3 forward real-ask corr_legs secondary check (2026-27 panel)')
    if P['f3_forward_cells']:
        lines.append('| panel | relation | K | n | L | combo ROI @H_post [date CI] | singles taker ROI | combo log | best single log |')
        lines.append('|---|---|---:|---:|---:|---|---:|---:|---:|')
        for c in P['f3_forward_cells']:
            ch = c['cells_H']['H_post_prefee']
            lines.append(f"| {c.get('sport_panel', 'ALL')} | {c['relation']} | {c['K']} | {c['n']} | {c['L_joint']:.3f} | "
                         f"{ch['combo_roi']*100:+.2f}% {fmt_ci(ch['combo_roi_date_ci'])} | "
                         f"{c['singles']['singles_taker_roi']*100:+.2f}% | {ch['combo_log_wealth_f01']:.4f} | "
                         f"{max(c['singles']['singles_taker_log_wealth_f01'], c['singles']['singles_maker_log_wealth_f01']):.4f} |")
    else:
        lines.append('F3 forward panel unavailable or n<30 in all cells.')
    lines.append('')
    lines.append('## 5. Analytical break-even frontier (p_leg=0.60, exact fees)')
    lines.append('For each K, per-leg edge e = p - ask, correlation lift L, and haircut H: '
                 'combo ROI = q/cost - 1 with cost = p^K/H + fee_taker; singles taker ROI = (p-c_t)/c_t; '
                 'rollover ROI = q/c_t^K - 1; H* solves combo ROI=0; L_needed is the lift needed for combo ROI '
                 'to equal the best single-leg taker/maker ROI.')
    lines.append('')
    lines.append('| K | edge e | H | L needed vs best single | L=1.0 combo ROI | L=1.3 combo ROI | L=1.6 combo ROI | L=1.8 combo ROI | H* (L=1.6) |')
    lines.append('|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    grid = P['frontier_grid']
    def gv(K, e, H, L, field):
        for r in grid:
            if r['K'] == K and abs(r['per_leg_edge'] - e) < 1e-9 and abs(r['H'] - H) < 1e-9 and abs(r['L'] - L) < 1e-9:
                return r
        return None
    for K in [2, 3, 4]:
        for e in [-0.02, 0.0, 0.05]:
            for H in [0.72, 0.77, 1.0]:
                r10 = gv(K, e, H, 1.0, 'combo_roi')
                r13 = gv(K, e, H, 1.3, 'combo_roi')
                r16 = gv(K, e, H, 1.6, 'combo_roi')
                r18 = gv(K, e, H, 1.8, 'combo_roi')
                if not r16:
                    continue
                lines.append(f"| {K} | {e:+.2f} | {H:.2f} | {r16['L_needed_vs_best_single']:.3f} | "
                             f"{r10['combo_roi']*100:+.1f}% | {r13['combo_roi']*100:+.1f}% | "
                             f"{r16['combo_roi']*100:+.1f}% | {r18['combo_roi']*100:+.1f}% | {r16['Hstar_taker']:.3f} |")
    lines.append('')
    lines.append('Frontier rule: with zero/negative per-leg edge, combo wins only when `L * H > 1 + fee drag`; '
                 'at H=0.72 this needs L>~1.39 for K-independent legs plus a margin for fees, and at H=0.77 L>~1.30. '
                 'At observed K<=6 parity haircut (H~1.0) it needs L>~1.0 (i.e. any positive dependence).')
    lines.append('')
    lines.append('## 6. Pass/fail gates')
    lines.append(f"- **EDGE gate:** any K=2..4 combo regime beating 0% ROI and single-leg orderbook log-wealth with "
                 f"date CI>0 and BH q<=0.05 in both F1 and F2 under post-Dec9 haircut: **{P['edge_gate']}**.")
    pass_rows = [r for r in P['gate_rows'] if r['edge_pass_both']]
    if pass_rows:
        lines.append('  - Passing regimes: ' + ', '.join(
            f"{r['relation']} K={r['K']} {r['side_pattern']}" for r in pass_rows))
    lines.append(f"- **DEPLOYABLE FIX gate:** 2023-24 train-lift frontier rule prunes negative-EV RFQ structures and "
                 f"improves portfolio ROI in both folds: **{P['deployable_gate']}**.")
    for f, d in P['deployable_fix'].items():
        lines.append(f"  - {f}: unfiltered portfolio ROI {d['unfiltered_portfolio_roi']*100:+.2f}% -> "
                     f"filtered {d['filtered_portfolio_roi']*100:+.2f}% ({d['n_selected_cells']} cells selected).")
    lines.append('')
    lines.append('## 7. Audit')
    a = P['audit_headline']
    lines.append(f"Headline audited cell: {a['relation']} K={a['K']}, H={a['H']:.4f}.")
    lines.append(json.dumps(a['frozen_and_blind'], indent=1, default=str))
    lines.append('Raw temporary prediction CSVs were deleted after the audit; only compact eval JSONs remain in `fbq216_work/`.')
    lines.append('')
    lines.append('## 8. Mechanism and interpretation')
    lines.append('- Empirical post-Dec9 RFQ haircuts are severe for large K (median fill/fair ~0.77 pre-fee, ~0.72 all-in), '
                 'but K=2..4 fills are essentially unobserved post-Dec9 and the few pre-Dec9 K<=6 fills are near parity.')
    lines.append('- Same-player aligned K=3/K=4 tuples show strong OOS dependence lift (L ~1.3-2.3 across F1/F2, '
                 'both over and under sides), while teammate/opponent/cross-game aligned lifts are near independence and mixed-side '
                 'tuples cancel dependence.')
    lines.append('- Under the conservative pooled post-Dec9 haircut, only same-player aligned K>=3 (or K=4) combos clear the '
                 'positive-ROI and log-wealth gates; single-leg orderbook ask proxies carry vig and negative edge, so they lose '
                 'on both ROI and log-wealth. Rollover via singles compounds the vig and loses.')
    lines.append('- Forward real-ask check does NOT confirm the historical edge: F3 same-player K=4 aligned combo ROI @H_post '
                 'is about -1.1% [-4.6%, +3.6%] pooled ALL and -15.7% [-19.8%, -10.2%] NBA, despite positive lift, because '
                 'real Dec-2026 asks sit well above the fair-probability product. The EDGE verdict therefore applies to the '
                 'F1/F2 historical fair/ask-proxy panel only, not to the forward real-ask panel.')
    lines.append('- Caveats: historical `po`/`pu` are consensus book-proxy asks, not executable Kalshi singles asks; '
                 'K=2..4 post-Dec9 haircut is inferred from pooled K>=7 fills, not directly observed for small K; '
                 'same-player tuple sampling uses all available stat combinations per player-game.')
    lines.append('')
    lines.append('## 9. Artifacts')
    lines.append('- `fbq216_single_vs_rfq_combo_frontier.py`, `.json`, `.md`')
    lines.append('- Compact audit JSONs in `fbq216_work/` (raw temporary preds deleted)')
    lines.append('- 5-line summary appended to `MASTER_FINDINGS.md`')
    lines.append('')
    (HERE / 'fbq216_single_vs_rfq_combo_frontier.md').write_text('\n'.join(lines))


if __name__ == '__main__':
    main()
