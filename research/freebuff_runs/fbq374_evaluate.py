"""FBQ-374 Step 2: prior-season calibrated tactical scoring, forward-CLV, Brier/LL and clustered CIs."""
import json
import math
import os
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

BASE = '/workspace/master-betting'
RUN = BASE + '/research/freebuff_runs'
WORK = RUN + '/fbq374_work'
TACT = BASE + '/research/matchup_features/cos061_tactical'
BAD_MMDD = {'11-28', '11-29'}
B = 1000
SEED = 3742026

SIGNALS = {
    'basketball_nba': {
        'nba_hazard_z': ['ta_nba_foul5_x_opp_early', 'ta_nba_foul_cascade_3way',
                         'ta_nba_spread_x_blowout_sens', 'ta_nba_blowout_min_diff15'],
        'ta_nba_foul5_x_opp_early': ['ta_nba_foul5_x_opp_early'],
        'ta_nba_foul_cascade_3way': ['ta_nba_foul_cascade_3way'],
        'ta_nba_spread_x_blowout_sens': ['ta_nba_spread_x_blowout_sens'],
        'ta_nba_blowout_min_diff15': ['ta_nba_blowout_min_diff15'],
    },
    'icehockey_nhl': {
        'nhl_line_xg_z': ['tb_nhl_p_xg60_prior', 'tb_nhl_ix_xg_x_opp_gsax',
                          'tb_nhl_ix_top_x_home_last_change'],
        'tb_nhl_p_xg60_prior': ['tb_nhl_p_xg60_prior'],
        'tb_nhl_ix_xg_x_opp_gsax': ['tb_nhl_ix_xg_x_opp_gsax'],
        'tb_nhl_ix_top_x_home_last_change': ['tb_nhl_ix_top_x_home_last_change'],
        'ta_nhl_home_last_change_top': ['ta_nhl_home_last_change_top'],
    },
    'americanfootball_nfl': {
        'nfl_blitz_adot_z': ['tb_nfl_ix_adot_x_blitz', 'tb_nfl_ix_low_adot_x_blitz',
                             'tb_nfl_p_adot_prior', 'tb_nfl_opp_blitz_rate'],
        'tb_nfl_ix_adot_x_blitz': ['tb_nfl_ix_adot_x_blitz'],
        'tb_nfl_ix_low_adot_x_blitz': ['tb_nfl_ix_low_adot_x_blitz'],
        'tb_nfl_p_adot_prior': ['tb_nfl_p_adot_prior'],
        'tb_nfl_opp_blitz_rate': ['tb_nfl_opp_blitz_rate'],
    },
}
FOLDS = {
    'F1': ({'basketball_nba': ['2023-24'], 'icehockey_nhl': ['2023-24'], 'americanfootball_nfl': ['2023']},
           {'basketball_nba': ['2024-25'], 'icehockey_nhl': ['2024-25'], 'americanfootball_nfl': ['2024']}),
    'F2': ({'basketball_nba': ['2023-24', '2024-25'], 'icehockey_nhl': ['2023-24', '2024-25'],
            'americanfootball_nfl': ['2023', '2024']},
           {'basketball_nba': ['2025-26'], 'icehockey_nhl': ['2025-26'], 'americanfootball_nfl': ['2025']}),
    'F3': ({'basketball_nba': ['2023-24', '2024-25', '2025-26'],
            'icehockey_nhl': ['2023-24', '2024-25', '2025-26'],
            'americanfootball_nfl': ['2023', '2024', '2025']},
           {'basketball_nba': ['2026-27'], 'icehockey_nhl': ['2026-27'], 'americanfootball_nfl': ['2026']}),
}


def fee(p):
    p = float(p)
    if not (np.isfinite(p) and 0 < p < 1):
        return np.nan
    return math.ceil(0.07 * p * (1 - p) * 100 - 1e-12) / 100.0


def clip(p, eps=1e-6):
    return np.clip(np.asarray(p, float), eps, 1 - eps)


def cluster_boot(vals, clusters, B=B, seed=SEED):
    v = np.asarray(vals, float)
    c = np.asarray(clusters)
    ok = np.isfinite(v)
    v, c = v[ok], c[ok]
    n = len(v)
    if n == 0:
        return dict(n=0, mean=np.nan, lo=np.nan, hi=np.nan, G=0, p_boot=np.nan)
    df = pd.DataFrame({'v': v, 'c': c})
    gs = [g['v'].values for _, g in df.groupby('c', sort=False)]
    G = len(gs)
    mean = float(v.mean())
    if G < 2 or n < 2:
        return dict(n=n, mean=mean, lo=np.nan, hi=np.nan, G=G, p_boot=np.nan)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    lens = np.array([len(x) for x in gs], float)
    sums = np.array([x.sum() for x in gs], float)
    boot = np.empty(B)
    for b in range(B):
        s = idx[b]
        boot[b] = sums[s].sum() / lens[s].sum()
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_boot = float(2 * min(np.mean(boot >= 0), np.mean(boot <= 0)))
    return dict(n=n, mean=mean, lo=float(lo), hi=float(hi), G=G, p_boot=p_boot)


def bh(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    ranked = np.minimum.accumulate((pv[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(ranked, 1.0)
    q[ok] = out
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return q
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    adj = np.empty(n)
    run = 0.0
    for i, idx in enumerate(order):
        run = max(run, (n - i) * pv[idx])
        adj[i] = min(run, 1.0)
    out = np.empty(n)
    out[order] = adj
    q[ok] = out
    return q


def fit_logistic(X, y, lam=1.0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    Z = (X - mu) / sd
    A = np.column_stack([np.ones(len(Z)), Z])

    def nll(w):
        z = A @ w
        p = clip(1.0 / (1.0 + np.exp(-z)))
        val = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)) + 0.5 * lam * np.sum(w[1:] ** 2) / len(y)
        g = A.T @ (p - y) / len(y)
        g[1:] += lam * w[1:] / len(y)
        return val, g

    r = minimize(nll, np.zeros(A.shape[1]), jac=True, method='L-BFGS-B')
    return dict(mu=mu, sd=sd, w=r.x)


def predict_logistic(model, X):
    Z = (np.asarray(X, float) - model['mu']) / model['sd']
    A = np.column_stack([np.ones(len(Z)), Z])
    return clip(1.0 / (1.0 + np.exp(-(A @ model['w']))))


def build_train_panel(sport, train_seasons):
    """Full labeled tactical panel for prior-season calibration (not early-snapshot restricted)."""
    if sport == 'basketball_nba':
        br = pd.read_parquet(RUN + '/sharp_legs.parquet',
                             columns=['gid', 'pid', 'line', 'stat', 'actual', 'season'])
        br['season'] = br.season.astype(str)
    elif sport == 'icehockey_nhl':
        br = pd.read_parquet(RUN + '/fs_nhl_contracts_features.parquet',
                             columns=['gid', 'pid', 'line', 'stat', 'actual', 'season'])
        br['season'] = br.season.astype(str)
    else:
        br = pd.read_parquet(RUN + '/fs_nfl_contracts_features.parquet',
                             columns=['gid', 'pid', 'line', 'market', 'actual', 'nfl_season'])
        br['season'] = br.nfl_season.astype(str)
    br['gid'] = br.gid.astype(str)
    br['pid'] = br.pid.astype(str)
    br = br[br.season.isin(train_seasons)].copy()
    br['over'] = np.where(br.actual > br.line, 1.0, np.where(br.actual < br.line, 0.0, np.nan))
    br = br.dropna(subset=['over'])
    br['tkey'] = br.gid + '|' + br.pid
    fn = {'basketball_nba': 'nba', 'icehockey_nhl': 'nhl', 'americanfootball_nfl': 'nfl'}[sport]
    fcols = sorted({c for v in SIGNALS[sport].values() for c in v})
    tac = pd.read_parquet(TACT + f'/{fn}_tactical_features.parquet', columns=['gid', 'pid'] + fcols)
    tac['gid'] = tac.gid.astype(str)
    tac['pid'] = tac.pid.astype(str)
    tac['tkey'] = tac.gid + '|' + tac.pid
    tac = tac.drop_duplicates('tkey')
    return br[['tkey', 'season', 'over']].merge(tac.drop(columns=['gid', 'pid']), on='tkey', how='inner')


def base_stats(df, sport, sig_name):
    feats = SIGNALS[sport][sig_name]
    X = df[feats].astype(float).values
    return dict(mu=np.nanmean(X, axis=0), sd=np.where(np.nanstd(X, axis=0) > 1e-8, np.nanstd(X, axis=0), 1.0))


def make_signal_features(df, sport, sig_name, bstats=None):
    feats = SIGNALS[sport][sig_name]
    X = df[feats].astype(float).values
    if bstats is not None:
        z = (X - bstats['mu']) / bstats['sd']
    else:
        z = (X - np.nanmean(X, axis=0)) / np.where(np.nanstd(X, axis=0) > 1e-8, np.nanstd(X, axis=0), 1.0)
    if len(feats) > 1:
        z = np.nanmean(z, axis=1, keepdims=True)
    return np.nan_to_num(z, nan=0.0)


def evaluate_cell(panel, sport, sig_name, model, bstats):
    X = make_signal_features(panel, sport, sig_name, bstats)
    p_cal = predict_logistic(model, X)
    p0 = clip(panel.p_open.values)
    p1 = clip(panel.p_close.values)
    y = panel.over.values
    br_cal = (p_cal - y) ** 2
    br_b0 = (p0 - y) ** 2
    ll_cal = -(y * np.log(p_cal) + (1 - y) * np.log(1 - p_cal))
    ll_b0 = -(y * np.log(p0) + (1 - y) * np.log(1 - p0))
    dbrier = br_cal - br_b0
    dlogloss = ll_cal - ll_b0
    sign = np.where(p_cal >= p0, 1.0, -1.0)
    clv_signed = (p1 - p0) * sign
    clv_over = p1 - p0
    gids = panel.gid.values
    dates = panel.date.values

    def pair(v):
        return cluster_boot(v, gids, seed=SEED), cluster_boot(v, dates, seed=SEED + 1)

    out = dict(
        n=int(len(y)), n_games=int(panel.gid.nunique()), n_dates=int(panel.date.nunique()),
        mean_ask=float(np.mean(p0)), mean_p_cal=float(np.mean(p_cal)),
        mean_p_close=float(np.mean(p1)),
        realized_hit_rate=float(np.mean(y)), realized_minus_ask=float(np.mean(y - p0)),
        realized_minus_p_cal=float(np.mean(y - p_cal)),
        brier_cal=float(np.mean(br_cal)), brier_b0=float(np.mean(br_b0)),
        logloss_cal=float(np.mean(ll_cal)), logloss_b0=float(np.mean(ll_b0)),
        dbrier=float(np.mean(dbrier)), dlogloss=float(np.mean(dlogloss)),
        clv_signed=float(np.mean(clv_signed)), clv_over=float(np.mean(clv_over)),
        brier_gid_ci=None, brier_date_ci=None, dbrier_gid=None, dbrier_date=None,
        dlogloss_gid=None, dlogloss_date=None, clv_gid=None, clv_date=None,
    )
    for nm, v in [('dbrier', dbrier), ('dlogloss', dlogloss), ('clv_signed', clv_signed), ('clv_over', clv_over)]:
        cg, cd = pair(v)
        out[nm + '_gid'] = dict(mean=cg['mean'], lo=cg['lo'], hi=cg['hi'], G=cg['G'], p=cg['p_boot'])
        out[nm + '_date'] = dict(mean=cd['mean'], lo=cd['lo'], hi=cd['hi'], G=cd['G'], p=cd['p_boot'])
    # historical ask-proxy ROI (taker) using p0 as ask, exact ceil fee
    ask = p0
    fee_o = np.array([fee(x) for x in ask])
    taker_roi = (y - ask - fee_o) / (ask + fee_o)
    bid = np.clip(ask - 0.01, 0.01, 0.98)
    fee_m = np.array([fee(x) for x in bid])
    maker_roi = (y - bid - fee_m) / (bid + fee_m)
    out['hist_proxy_taker_roi_all'] = float(np.mean(taker_roi))
    out['hist_proxy_maker_roi_all'] = float(np.mean(maker_roi))
    sel = p_cal > ask + fee_o
    out['hist_proxy_taker_roi_sel'] = float(np.mean(taker_roi[sel])) if sel.any() else None
    out['hist_proxy_sel_n'] = int(sel.sum())
    return out


def main():
    panel = pd.read_parquet(WORK + '/fbq374_early_panel.parquet')
    print('panel', panel.shape, flush=True)
    cells = []
    fits = {}
    for fold, (tr, te) in FOLDS.items():
        for sport in SIGNALS:
            tr_se = tr[sport]
            te_se = te[sport]
            tp = panel[(panel.sport == sport) & (panel.season.isin(te_se))]
            if len(tp) == 0:
                continue
            train = build_train_panel(sport, tr_se)
            models = {}
            for sig in SIGNALS[sport]:
                Xtr = make_signal_features(train, sport, sig)
                ytr = train.over.values
                models[sig] = fit_logistic(Xtr, ytr, lam=1.0)
            fits[f'{fold}|{sport}'] = {s: dict(w=m['w'].tolist(), mu=m['mu'].tolist(), sd=m['sd'].tolist())
                                      for s, m in models.items()}
            bstats_all = {s: base_stats(train, sport, s) for s in SIGNALS[sport]}
            for win in ['gt6', 'gt12', '6_12']:
                sub = tp[tp.window == win]
                if len(sub) < 30:
                    continue
                for sig in SIGNALS[sport]:
                    r = evaluate_cell(sub, sport, sig, models[sig], bstats_all[sig])
                    r.update(dict(fold=fold, sport=sport, signal=sig, window=win,
                                  train_seasons=tr_se, test_seasons=te_se))
                    cells.append(r)
                    print(f"{fold}|{sport}|{sig}|{win} n={r['n']} dBrier={r['dbrier']:+.5f} "
                          f"dLL={r['dlogloss']:+.5f} CLV={r['clv_signed']:+.5f} "
                          f"hit={r['realized_hit_rate']:.4f} p0={r['mean_ask']:.4f} pcal={r['mean_p_cal']:.4f}",
                          flush=True)
    with open(WORK + '/fbq374_cells.json', 'w') as f:
        json.dump(dict(cells=cells, fits=fits), f, indent=1)
    print('cells', len(cells), 'saved', flush=True)


if __name__ == '__main__':
    main()
