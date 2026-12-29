#!/usr/bin/env python3
"""OT-mixture total distribution & spread heteroskedasticity vs 2027 actuals and real Kalshi alt-line asks.
Strict chronological split: fit on 2024-2026 finals only. Eval A = 2027 finals. Eval B = Dec 1-22 2026 Kalshi pre-tip asks.
PREREG: research/ncaab/ot_mixture_alt_totals/PREREG.md (commit 45ba64c5e).
"""
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, ndtr

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
FLIPPED_NEUTRAL = {401921688, 401917677, 401911216, 401909692}
BOOT_B = 2000
BOOT_SEED = 20261223
EPS = 1e-6


def norm_pdf(x, mu, sd):
    z = (x - mu) / sd
    return np.exp(-0.5 * z * z) / (sd * math.sqrt(2.0 * math.pi))


def norm_gt(k, mu, sd):
    # Integer continuity correction: floor(k) + 0.5
    kp = np.floor(k) + 0.5
    return 1.0 - ndtr((kp - mu) / sd)


def brier(p, y):
    return (p - y) ** 2


def logloss(p, y):
    pc = np.clip(p, EPS, 1.0 - EPS)
    return -(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))


def taker_fee(ask):
    return 0.07 * ask * (1.0 - ask)


def ceil_fee(ask):
    return np.ceil(taker_fee(ask) * 100.0 - 1e-12) / 100.0


def cluster_boot_ci(values, clusters, B=BOOT_B, seed=BOOT_SEED, two_sided_p=True):
    values = np.asarray(values, dtype=float)
    clusters = np.asarray(clusters)
    ok = np.isfinite(values)
    values = values[ok]
    clusters = clusters[ok]
    n = len(values)
    if n == 0:
        return dict(n=0, n_cl=0, mean=None, lo=None, hi=None, p=None)
    uniq, inv = np.unique(clusters, return_inverse=True)
    k = len(uniq)
    sums = np.bincount(inv, weights=values, minlength=k)
    cnts = np.bincount(inv, minlength=k).astype(float)
    mean = float(sums.sum() / cnts.sum())
    if k < 2:
        return dict(n=int(n), n_cl=int(k), mean=mean, lo=None, hi=None, p=None)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    boots = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p = None
    if two_sided_p:
        p = float(min(1.0, 2.0 * min((boots >= 0).mean(), (boots <= 0).mean())))
    return dict(n=int(n), n_cl=int(k), mean=mean, lo=float(lo), hi=float(hi), p=p)


def paired_diff_summary(p_cand, p_bench, y, game_ids, pt_dates, seed_offset=0):
    db = brier(p_cand, y) - brier(p_bench, y)
    dl = logloss(p_cand, y) - logloss(p_bench, y)
    return dict(
        brier_cand=float(np.mean(brier(p_cand, y))),
        brier_bench=float(np.mean(brier(p_bench, y))),
        ll_cand=float(np.mean(logloss(p_cand, y))),
        ll_bench=float(np.mean(logloss(p_bench, y))),
        dB_game=cluster_boot_ci(db, game_ids, seed=BOOT_SEED + seed_offset),
        dLL_game=cluster_boot_ci(dl, game_ids, seed=BOOT_SEED + seed_offset + 1),
        dB_date=cluster_boot_ci(db, pt_dates, seed=BOOT_SEED + seed_offset + 2),
        dLL_date=cluster_boot_ci(dl, pt_dates, seed=BOOT_SEED + seed_offset + 3),
    )


def bh_fdr(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    q = np.empty(m, dtype=float)
    prev = 1.0
    for rank_rev in range(m - 1, -1, -1):
        i = order[rank_rev]
        val = min(prev, pvals[i] * m / (rank_rev + 1))
        q[i] = val
        prev = val
    return q.tolist()


def compute_min_games(games):
    # Strictly chronological prior finals per (season, team_id)
    g = games[games['final']].sort_values(['season', 'start_utc', 'game_id']).copy()
    counts = {}
    mg = np.empty(len(g), dtype=int)
    for i, (s, h, a) in enumerate(zip(g['season'].values, g['home_id'].values, g['away_id'].values)):
        kh, ka = (int(s), int(h)), (int(s), int(a))
        ch, ca = counts.get(kh, 0), counts.get(ka, 0)
        mg[i] = min(ch, ca)
        counts[kh] = ch + 1
        counts[ka] = ca + 1
    g['min_games'] = mg
    return g


def main():
    games = pd.read_parquet(ROOT / 'data/cbb/games.parquet')
    cl = pd.read_parquet(ROOT / 'data/cbb/closing_lines.parquet')
    g_fin = compute_min_games(games)
    m = g_fin.merge(cl[['game_id', 'home_spread', 'total']], on='game_id', how='inner', suffixes=('', '_close'))
    m = m.rename(columns={'total': 'close_total'})
    m['actual_total'] = m['home_score'] + m['away_score']
    m['actual_margin'] = m['home_score'] - m['away_score']
    m['close_margin'] = -m['home_spread']
    m['abs_close_sp'] = m['close_margin'].abs()
    m['early_lt5'] = (m['min_games'] < 5).astype(float)
    m['e_total'] = m['actual_total'] - m['close_total']
    m['e_margin'] = m['actual_margin'] - m['close_margin']

    n_pre_drop = len(m)
    bad_per = m['periods'].isna() | m['regulation_periods'].isna() | m['actual_total'].isna() | m['close_total'].isna() | m['close_margin'].isna()
    m = m[~bad_per].copy()
    m['is_ot'] = (m['periods'] > m['regulation_periods']).astype(int)
    m['ot_periods'] = (m['periods'] - m['regulation_periods']).clip(lower=0).astype(int)

    # Sign sanity checks
    corr_m = float(m['actual_margin'].corr(m['close_margin']))
    corr_t = float(m['actual_total'].corr(m['close_total']))
    assert corr_m > 0.6, f"Bad margin sign corr={corr_m}"
    assert corr_t > 0.4, f"Bad total sign corr={corr_t}"

    tr = m[m['season'].isin([2024, 2025, 2026])].copy()
    te = m[m['season'] == 2027].copy()

    # ---------- Fit parameters strictly on 2024-2026 ----------
    # 1) Total Gaussian baseline (exact mean = mu_T)
    sd_T = float(np.sqrt(np.mean(tr['e_total'] ** 2)))
    mean_e_T = float(tr['e_total'].mean())
    sd_T_centered = float(tr['e_total'].std(ddof=1))

    # 2) Logistic p_OT(|spread|) MLE
    abs_sp_tr = tr['abs_close_sp'].values
    y_ot_tr = tr['is_ot'].values.astype(float)

    def ot_nll(theta):
        eta = theta[0] + theta[1] * abs_sp_tr
        p = expit(eta)
        return -np.sum(y_ot_tr * np.log(np.clip(p, EPS, 1 - EPS)) + (1 - y_ot_tr) * np.log(np.clip(1 - p, EPS, 1 - EPS)))

    res_ot = minimize(ot_nll, x0=[-2.3, -0.1], method='BFGS')
    a0, a1 = float(res_ot.x[0]), float(res_ot.x[1])

    # 3) OT shift & component SDs
    reg_tr = tr[tr['is_ot'] == 0]
    ot_tr = tr[tr['is_ot'] == 1]
    e_reg_mean = float(reg_tr['e_total'].mean())
    e_ot_mean = float(ot_tr['e_total'].mean())
    delta_OT = e_ot_mean - e_reg_mean
    sd_reg = float(reg_tr['e_total'].std(ddof=1))
    sd_OT = float(ot_tr['e_total'].std(ddof=1))

    # 4) Heteroskedastic regulation SD: log(sd_reg) = b0 + b1*early_lt5 + b2*|spread|
    e_reg_c = (reg_tr['e_total'] - e_reg_mean).values
    early_reg = reg_tr['early_lt5'].values
    abs_sp_reg = reg_tr['abs_close_sp'].values

    def reg_het_nll(theta):
        log_sd = theta[0] + theta[1] * early_reg + theta[2] * abs_sp_reg
        sd = np.exp(np.clip(log_sd, -2, 5))
        return float(np.sum(log_sd + 0.5 * (e_reg_c / sd) ** 2))

    res_rh = minimize(reg_het_nll, x0=[math.log(sd_reg), 0.05, 0.0], method='BFGS')
    b0, b1, b2 = [float(x) for x in res_rh.x]

    # 5) Margin Gaussian baseline & heteroskedastic Gaussian
    sd_M = float(tr['e_margin'].std(ddof=1))
    e_m_tr = (tr['e_margin'] - tr['e_margin'].mean()).values
    early_tr = tr['early_lt5'].values

    def m_het_nll(theta):
        log_sd = theta[0] + theta[1] * early_tr + theta[2] * abs_sp_tr
        sd = np.exp(np.clip(log_sd, -2, 5))
        return float(np.sum(log_sd + 0.5 * (e_m_tr / sd) ** 2))

    res_mh = minimize(m_het_nll, x0=[math.log(sd_M), 0.05, 0.01], method='BFGS')
    c0, c1, c2 = [float(x) for x in res_mh.x]

    # Empirical calibration table of p_OT by |spread| bucket (Train vs 2027)
    bins = [0, 3, 6, 10, 16, 100]
    ot_cal = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        sub_tr = tr[(tr['abs_close_sp'] > lo - (1e-9 if lo == 0 else 0)) & (tr['abs_close_sp'] <= hi)]
        sub_te = te[(te['abs_close_sp'] > lo - (1e-9 if lo == 0 else 0)) & (te['abs_close_sp'] <= hi)]
        ot_cal.append(dict(
            bucket=f"({lo},{hi}]" if lo > 0 else "[0,3]",
            n_tr=len(sub_tr), ot_tr=float(sub_tr['is_ot'].mean()),
            pred_tr=float(expit(a0 + a1 * sub_tr['abs_close_sp']).mean()),
            n_te=len(sub_te), ot_te=float(sub_te['is_ot'].mean()) if len(sub_te) else None,
            pred_te=float(expit(a0 + a1 * sub_te['abs_close_sp']).mean()) if len(sub_te) else None,
        ))

    params = dict(
        n_dropped_null_periods=int(bad_per.sum()),
        n_pre_drop=int(n_pre_drop),
        n_train=int(len(tr)), n_test=int(len(te)),
        corr_margin_sign=corr_m, corr_total_sign=corr_t,
        train_ot_rate=float(tr['is_ot'].mean()),
        test_ot_rate=float(te['is_ot'].mean()),
        train_mean_e_total=mean_e_T,
        sd_T_centered=sd_T_centered, sd_T_rms=sd_T,
        p_ot_logistic=dict(a0=a0, a1=a1),
        e_reg_mean=e_reg_mean, e_ot_mean=e_ot_mean, delta_OT=delta_OT,
        sd_reg=sd_reg, sd_OT=sd_OT,
        reg_het_logsd=dict(b0=b0, b1=b1, b2=b2),
        sd_M_centered=sd_M,
        margin_het_logsd=dict(c0=c0, c1=c1, c2=c2),
        ot_cal_buckets=ot_cal,
    )

    # ---------- Eval A: 2027 Actuals OOS (DK-close anchored, exact mean) ----------
    def eval_total_nll(df, alpha=1.0):
        y = df['actual_total'].values
        mu = df['close_total'].values
        abs_sp = df['abs_close_sp'].values
        early = df['early_lt5'].values
        p_ot = np.clip(alpha * expit(a0 + a1 * abs_sp), 0.0, 0.99)
        mu_reg = mu - p_ot * delta_OT
        mu_ot = mu_reg + delta_OT
        sd_r_het = np.exp(b0 + b1 * early + b2 * abs_sp)

        nll_g = -np.log(np.clip(norm_pdf(y, mu, sd_T_centered), 1e-30, None))
        pdf_ot = (1 - p_ot) * norm_pdf(y, mu_reg, sd_reg) + p_ot * norm_pdf(y, mu_ot, sd_OT)
        nll_ot = -np.log(np.clip(pdf_ot, 1e-30, None))
        pdf_oth = (1 - p_ot) * norm_pdf(y, mu_reg, sd_r_het) + p_ot * norm_pdf(y, mu_ot, sd_OT)
        nll_oth = -np.log(np.clip(pdf_oth, 1e-30, None))
        return nll_g, nll_ot, nll_oth

    nll_g_te, nll_ot_te, nll_oth_te = eval_total_nll(te)
    te_dates = pd.to_datetime(te['start_utc'], utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d').values
    h1 = dict(
        mean_nll_T_G=float(nll_g_te.mean()),
        mean_nll_T_OT=float(nll_ot_te.mean()),
        dNLL_game=cluster_boot_ci(nll_ot_te - nll_g_te, te['game_id'].values, seed=BOOT_SEED + 10),
        dNLL_date=cluster_boot_ci(nll_ot_te - nll_g_te, te_dates, seed=BOOT_SEED + 11),
        by_ot=dict(
            ot_n=int((te['is_ot'] == 1).sum()),
            ot_dNLL=float((nll_ot_te - nll_g_te)[te['is_ot'] == 1].mean()),
            reg_n=int((te['is_ot'] == 0).sum()),
            reg_dNLL=float((nll_ot_te - nll_g_te)[te['is_ot'] == 0].mean()),
        ),
        by_close_spread=dict(
            close_le6_n=int((te['abs_close_sp'] <= 6).sum()),
            close_le6_dNLL=float((nll_ot_te - nll_g_te)[te['abs_close_sp'] <= 6].mean()),
            mid_6_12_n=int(((te['abs_close_sp'] > 6) & (te['abs_close_sp'] <= 12)).sum()),
            mid_6_12_dNLL=float((nll_ot_te - nll_g_te)[(te['abs_close_sp'] > 6) & (te['abs_close_sp'] <= 12)].mean()),
            big_gt12_n=int((te['abs_close_sp'] > 12).sum()),
            big_gt12_dNLL=float((nll_ot_te - nll_g_te)[te['abs_close_sp'] > 12].mean()),
        ),
    )
    h2 = dict(
        mean_nll_T_OT=float(nll_ot_te.mean()),
        mean_nll_T_OTH=float(nll_oth_te.mean()),
        dNLL_vs_OT_game=cluster_boot_ci(nll_oth_te - nll_ot_te, te['game_id'].values, seed=BOOT_SEED + 20),
        dNLL_vs_G_game=cluster_boot_ci(nll_oth_te - nll_g_te, te['game_id'].values, seed=BOOT_SEED + 21),
    )

    # Margin 2027 OOS
    ym = te['actual_margin'].values
    mum = te['close_margin'].values
    sd_m_het_te = np.exp(c0 + c1 * te['early_lt5'].values + c2 * te['abs_close_sp'].values)
    nll_mg = -np.log(np.clip(norm_pdf(ym, mum, sd_M), 1e-30, None))
    nll_mh = -np.log(np.clip(norm_pdf(ym, mum, sd_m_het_te), 1e-30, None))
    h6_actuals = dict(
        mean_nll_M_G=float(nll_mg.mean()),
        mean_nll_M_HET=float(nll_mh.mean()),
        dNLL_game=cluster_boot_ci(nll_mh - nll_mg, te['game_id'].values, seed=BOOT_SEED + 60),
        dNLL_date=cluster_boot_ci(nll_mh - nll_mg, te_dates, seed=BOOT_SEED + 61),
    )

    # ---------- Eval B: Real Pre-Tip Kalshi Asks (Dec 1-22 2026) ----------
    fc = pd.read_parquet(ROOT / 'research/ncaab/ask_gap_diagnosis/fresh_contracts.parquet')
    gmi = pd.read_parquet(ROOT / 'research/ncaab/ask_gap_diagnosis/game_market_implied.parquet')
    fc = fc.merge(gmi[['game_id', 'mkt_margin', 'mkt_total']], on='game_id', how='left')

    # Apply prereg exclusions
    n_fc_all = len(fc)
    fc = fc[fc['series'] != 'KXNCAAMBTEAMTOTAL'].copy()
    fc = fc[~fc['game_id'].isin(FLIPPED_NEUTRAL)].copy()
    fc = fc[(fc['lag_min'] <= 60) & (fc['two_sided']) & (fc['ya'] > 0) & (fc['ya'] < 1) & (fc['na'] > 0) & (fc['na'] < 1)].copy()
    fc['is_d1'] = fc['home_conference'].notna() & fc['away_conference'].notna() & (fc['home_conference'].astype(str).str.strip() != '') & (fc['away_conference'].astype(str).str.strip() != '')
    fc['early_lt5'] = (fc['min_games'] < 5).astype(float)

    # Sign sanity check on Kalshi SPREAD: outcome = (hs-as)*side > strike
    sp_all = fc[(fc['series'] == 'KXNCAAMBSPREAD') & fc['mkt_margin'].notna() & fc['is_d1']].copy()
    p_sp_sanity = norm_gt(sp_all['strike'].values, sp_all['mkt_margin'].values * sp_all['side'].values, sd_M)
    assert float(np.corrcoef(p_sp_sanity, sp_all['mid'].values)[0, 1]) > 0.90, "Spread sign mismatch vs Kalshi mid!"

    # --- Totals (KXNCAAMBTOTAL) ---
    tot_all = fc[(fc['series'] == 'KXNCAAMBTOTAL') & fc['mkt_total'].notna() & fc['mkt_margin'].notna()].copy()
    tot = tot_all[tot_all['is_d1']].copy()

    def predict_total_probs(df, alpha=1.0):
        k = df['strike'].values
        mu = df['mkt_total'].values
        abs_sp = df['mkt_margin'].abs().values
        early = df['early_lt5'].values
        p_ot = np.clip(alpha * expit(a0 + a1 * abs_sp), 0.0, 0.99)
        mu_reg = mu - p_ot * delta_OT
        mu_ot = mu_reg + delta_OT
        sd_r_het = np.exp(b0 + b1 * early + b2 * abs_sp)

        p_g = norm_gt(k, mu, sd_T_centered)
        p_ot_m = (1 - p_ot) * norm_gt(k, mu_reg, sd_reg) + p_ot * norm_gt(k, mu_ot, sd_OT)
        p_oth_m = (1 - p_ot) * norm_gt(k, mu_reg, sd_r_het) + p_ot * norm_gt(k, mu_ot, sd_OT)
        return p_g, p_ot_m, p_oth_m

    p_g, p_ot_m, p_oth_m = predict_total_probs(tot)
    yt = tot['outcome'].values.astype(float)
    gt_ids = tot['game_id'].values
    gt_dates = tot['pt_date'].values

    assert float(np.corrcoef(p_g, tot['mid'].values)[0, 1]) > 0.92, "Total sign mismatch vs Kalshi mid!"

    h3 = paired_diff_summary(p_ot_m, p_g, yt, gt_ids, gt_dates, seed_offset=30)
    h4 = paired_diff_summary(p_oth_m, p_g, yt, gt_ids, gt_dates, seed_offset=40)
    h4_vs_ot = paired_diff_summary(p_oth_m, p_ot_m, yt, gt_ids, gt_dates, seed_offset=45)

    tot_vs_mid = dict(
        T_G_minus_mid=paired_diff_summary(p_g, tot['mid'].values, yt, gt_ids, gt_dates, seed_offset=100),
        T_OT_minus_mid=paired_diff_summary(p_ot_m, tot['mid'].values, yt, gt_ids, gt_dates, seed_offset=110),
        T_OTH_minus_mid=paired_diff_summary(p_oth_m, tot['mid'].values, yt, gt_ids, gt_dates, seed_offset=120),
    )

    # Kalshi-mid-implied alpha (how much OT mixture Kalshi's own ladder implies!)
    mid_vals = tot['mid'].values
    def alpha_obj(a):
        _, p_tmp, _ = predict_total_probs(tot, alpha=float(a))
        return float(np.mean((p_tmp - mid_vals) ** 2))

    alphas = np.linspace(0.0, 3.0, 61)
    mses = [alpha_obj(a) for a in alphas]
    alpha_hat = float(alphas[int(np.argmin(mses))])
    rng = np.random.default_rng(BOOT_SEED + 150)
    uniq_g = tot['game_id'].unique()
    g_groups = {g: np.where(gt_ids == g)[0] for g in uniq_g}
    ag = np.linspace(0.0, 3.0, 31)
    err_mat = np.zeros((len(uniq_g), len(ag)))
    for j, a in enumerate(ag):
        _, p_tmp, _ = predict_total_probs(tot, alpha=a)
        sq = (p_tmp - mid_vals) ** 2
        for i, g in enumerate(uniq_g):
            err_mat[i, j] = sq[g_groups[g]].sum()
    idx_b = rng.integers(0, len(uniq_g), size=(500, len(uniq_g)))
    a_boots = ag[np.argmin(err_mat[idx_b].sum(axis=1), axis=1)]
    alpha_implied = dict(
        alpha_hat=alpha_hat,
        ci_95=[float(np.percentile(a_boots, 2.5)), float(np.percentile(a_boots, 97.5))],
        mse_alpha0=float(mses[0]),
        mse_alpha1=float(alpha_obj(1.0)),
        mse_alpha_hat=float(min(mses)),
        n_contracts=int(len(tot)), n_games=int(len(uniq_g)),
    )

    # Kalshi-mid-implied residual SD on totals
    def sd_obj(sd_val):
        p_tmp = norm_gt(tot['strike'].values, tot['mkt_total'].values, float(sd_val))
        return float(np.mean((p_tmp - mid_vals) ** 2))
    sds = np.linspace(11.0, 23.0, 121)
    sd_implied_kalshi = float(sds[int(np.argmin([sd_obj(s) for s in sds]))])

    # Standalone official model vs T_OT (using official mean_total)
    mu_off = tot['mean_total'].values
    p_ot_off = np.clip(expit(a0 + a1 * tot['mkt_margin'].abs().values), 0.0, 0.99)
    mu_r_off = mu_off - p_ot_off * delta_OT
    p_off_g = norm_gt(tot['strike'].values, mu_off, tot['sd_total'].values)
    p_off_ot = (1 - p_ot_off) * norm_gt(tot['strike'].values, mu_r_off, sd_reg) + p_ot_off * norm_gt(tot['strike'].values, mu_r_off + delta_OT, sd_OT)
    off_diag = paired_diff_summary(p_off_ot, p_off_g, yt, gt_ids, gt_dates, seed_offset=200)

    # --- H5: Real YES/NO Ask Tail Pockets (T_OT market-anchored, edge >= 0.02) ---
    tot['p_G'] = p_g
    tot['p_OT'] = p_ot_m
    tot['p_OTH'] = p_oth_m
    tot['edge_yes'] = tot['p_OT'] - tot['ya']
    tot['edge_no'] = (1.0 - tot['p_OT']) - tot['na']
    tot['roi_yes_exact'] = (tot['outcome'] - tot['ya'] - taker_fee(tot['ya'])) / tot['ya']
    tot['roi_yes_ceil'] = (tot['outcome'] - tot['ya'] - ceil_fee(tot['ya'])) / tot['ya']
    tot['roi_no_exact'] = ((1 - tot['outcome']) - tot['na'] - taker_fee(tot['na'])) / tot['na']
    tot['roi_no_ceil'] = ((1 - tot['outcome']) - tot['na'] - ceil_fee(tot['na'])) / tot['na']
    tot['abs_mkt_sp'] = tot['mkt_margin'].abs()
    tot['diff_strike'] = tot['strike'] - tot['mkt_total']

    def summarize_pocket(sub, side, name, seed_off):
        rc = 'roi_yes_ceil' if side == 'YES' else 'roi_no_ceil'
        re_ = 'roi_yes_exact' if side == 'YES' else 'roi_no_exact'
        ask_c = 'ya' if side == 'YES' else 'na'
        hit_s = sub['outcome'].values if side == 'YES' else (1 - sub['outcome'].values)
        p_s = sub['p_OT'].values if side == 'YES' else (1.0 - sub['p_OT'].values)
        return dict(
            pocket=name, side=side,
            n=int(len(sub)), n_games=int(sub['game_id'].nunique()), n_dates=int(sub['pt_date'].nunique()),
            mean_ask=float(sub[ask_c].mean()) if len(sub) else None,
            mean_p=float(p_s.mean()) if len(sub) else None,
            hit=float(hit_s.mean()) if len(sub) else None,
            roi_exact=cluster_boot_ci(sub[re_].values, sub['game_id'].values, seed=BOOT_SEED + seed_off),
            roi_ceil=cluster_boot_ci(sub[rc].values, sub['game_id'].values, seed=BOOT_SEED + seed_off + 1),
            roi_ceil_date=cluster_boot_ci(sub[rc].values, sub['pt_date'].values, seed=BOOT_SEED + seed_off + 2),
        )

    h5 = [
        summarize_pocket(tot[(tot['abs_mkt_sp'] <= 6) & (tot['diff_strike'] >= 4) & (tot['edge_yes'] >= 0.02)], 'YES', 'close_high_over', 300),
        summarize_pocket(tot[(tot['abs_mkt_sp'] <= 6) & (tot['diff_strike'] >= 4) & (tot['edge_no'] >= 0.02)], 'NO', 'close_high_under', 310),
        summarize_pocket(tot[(tot['abs_mkt_sp'] >= 12) & (tot['diff_strike'] <= -8) & (tot['edge_yes'] >= 0.02)], 'YES', 'big_low_over', 320),
        summarize_pocket(tot[(tot['abs_mkt_sp'] >= 12) & (tot['diff_strike'] <= -8) & (tot['edge_no'] >= 0.02)], 'NO', 'big_low_under', 330),
        summarize_pocket(tot[tot['edge_yes'] >= 0.02], 'YES', 'all_edge2pp_yes', 340),
        summarize_pocket(tot[tot['edge_no'] >= 0.02], 'NO', 'all_edge2pp_no', 350),
    ]

    tail_desc = [
        summarize_pocket(tot[(tot['abs_mkt_sp'] <= 6) & (tot['diff_strike'] >= 4)], 'YES', 'uncond_close_high_over', 360),
        summarize_pocket(tot[(tot['abs_mkt_sp'] <= 6) & (tot['diff_strike'] >= 4)], 'NO', 'uncond_close_high_under', 370),
        summarize_pocket(tot[(tot['abs_mkt_sp'] >= 12) & (tot['diff_strike'] <= -8)], 'YES', 'uncond_big_low_over', 380),
        summarize_pocket(tot[(tot['abs_mkt_sp'] >= 12) & (tot['diff_strike'] <= -8)], 'NO', 'uncond_big_low_under', 390),
        summarize_pocket(tot[tot['diff_strike'] <= -8], 'YES', 'uncond_all_low_over_m8', 400),
        summarize_pocket(tot[tot['diff_strike'] <= -8], 'NO', 'uncond_all_low_under_m8', 410),
        summarize_pocket(tot[tot['diff_strike'] >= 8], 'YES', 'uncond_all_high_over_p8', 420),
        summarize_pocket(tot[tot['diff_strike'] >= 8], 'NO', 'uncond_all_high_under_p8', 430),
    ]

    p_g_all, p_ot_all, _ = predict_total_probs(tot_all)
    tot_unfiltered_h3 = paired_diff_summary(p_ot_all, p_g_all, tot_all['outcome'].values.astype(float), tot_all['game_id'].values, tot_all['pt_date'].values, seed_offset=450)

    # --- Spreads (KXNCAAMBSPREAD) ---
    sp = sp_all.copy()
    mu_sp = sp['mkt_margin'].values * sp['side'].values
    p_sp_g = norm_gt(sp['strike'].values, mu_sp, sd_M)
    sd_sp_het = np.exp(c0 + c1 * sp['early_lt5'].values + c2 * sp['mkt_margin'].abs().values)
    p_sp_h = norm_gt(sp['strike'].values, mu_sp, sd_sp_het)
    ys = sp['outcome'].values.astype(float)
    h6_kalshi = paired_diff_summary(p_sp_h, p_sp_g, ys, sp['game_id'].values, sp['pt_date'].values, seed_offset=500)
    h6_vs_mid = dict(
        M_G_minus_mid=paired_diff_summary(p_sp_g, sp['mid'].values, ys, sp['game_id'].values, sp['pt_date'].values, seed_offset=520),
        M_HET_minus_mid=paired_diff_summary(p_sp_h, sp['mid'].values, ys, sp['game_id'].values, sp['pt_date'].values, seed_offset=530),
    )

    def sp_sd_obj(sd_val):
        p_tmp = norm_gt(sp['strike'].values, mu_sp, float(sd_val))
        return float(np.mean((p_tmp - sp['mid'].values) ** 2))
    sp_sds = np.linspace(8.0, 16.0, 81)
    sd_sp_implied = float(sp_sds[int(np.argmin([sp_sd_obj(s) for s in sp_sds]))])

    # BH-FDR across 6 primary tests
    raw_ps = [
        h1['dNLL_game']['p'],
        h2['dNLL_vs_OT_game']['p'],
        h3['dB_game']['p'],
        h4['dB_game']['p'],
        h6_actuals['dNLL_game']['p'],
        h6_kalshi['dB_game']['p'],
    ]
    qs = bh_fdr(raw_ps)
    fdr_table = [
        dict(test='H1_actuals_TOT_vs_TG', p=raw_ps[0], q=qs[0], mean=h1['dNLL_game']['mean'], lo=h1['dNLL_game']['lo'], hi=h1['dNLL_game']['hi']),
        dict(test='H2_actuals_TOTH_vs_TOT', p=raw_ps[1], q=qs[1], mean=h2['dNLL_vs_OT_game']['mean'], lo=h2['dNLL_vs_OT_game']['lo'], hi=h2['dNLL_vs_OT_game']['hi']),
        dict(test='H3_kalshi_TOT_vs_TG', p=raw_ps[2], q=qs[2], mean=h3['dB_game']['mean'], lo=h3['dB_game']['lo'], hi=h3['dB_game']['hi']),
        dict(test='H4_kalshi_TOTH_vs_TG', p=raw_ps[3], q=qs[3], mean=h4['dB_game']['mean'], lo=h4['dB_game']['lo'], hi=h4['dB_game']['hi']),
        dict(test='H6a_actuals_MHET_vs_MG', p=raw_ps[4], q=qs[4], mean=h6_actuals['dNLL_game']['mean'], lo=h6_actuals['dNLL_game']['lo'], hi=h6_actuals['dNLL_game']['hi']),
        dict(test='H6b_kalshi_MHET_vs_MG', p=raw_ps[5], q=qs[5], mean=h6_kalshi['dB_game']['mean'], lo=h6_kalshi['dB_game']['lo'], hi=h6_kalshi['dB_game']['hi']),
    ]

    sample = dict(
        fc_rows_initial=int(n_fc_all),
        tot_clean_d1_rows=int(len(tot)), tot_clean_d1_games=int(tot['game_id'].nunique()), tot_clean_d1_dates=int(tot['pt_date'].nunique()),
        tot_all_rows=int(len(tot_all)),
        sp_clean_d1_rows=int(len(sp)), sp_clean_d1_games=int(sp['game_id'].nunique()), sp_clean_d1_dates=int(sp['pt_date'].nunique()),
        kalshi_implied_total_sd=sd_implied_kalshi,
        kalshi_implied_spread_sd=sd_sp_implied,
    )

    out = dict(
        params=params,
        sample=sample,
        fdr_table=fdr_table,
        H1_actuals_total_OT_vs_G=h1,
        H2_actuals_total_OTH_vs_OT=h2,
        H3_kalshi_total_OT_vs_G=h3,
        H4_kalshi_total_OTH_vs_G=h4,
        H4_kalshi_total_OTH_vs_OT=h4_vs_ot,
        H3_unfiltered_sensitivity=tot_unfiltered_h3,
        total_vs_mid_diag=tot_vs_mid,
        alpha_implied_kalshi=alpha_implied,
        official_standalone_OT_diag=off_diag,
        H5_real_ask_pockets=h5,
        uncond_total_tail_base_rates=tail_desc,
        H6_actuals_margin_HET_vs_G=h6_actuals,
        H6_kalshi_spread_HET_vs_G=h6_kalshi,
        H6_vs_mid_diag=h6_vs_mid,
    )
    (OUT / 'results.json').write_text(json.dumps(out, indent=2))
    print("DONE. Saved results.json")
    print("PARAMS:", json.dumps({k: params[k] for k in ['n_train','n_test','train_ot_rate','test_ot_rate','sd_T_centered','p_ot_logistic','delta_OT','sd_reg','sd_OT','reg_het_logsd','sd_M_centered','margin_het_logsd']}, indent=2))
    print("SAMPLE:", json.dumps(sample, indent=2))
    print("FDR TABLE:")
    for r in fdr_table:
        print(f"  {r['test']:26s} mean={r['mean']:+.6f} [{r['lo']:+.6f}, {r['hi']:+.6f}] p={r['p']:.4f} q={r['q']:.4f}")
    print("ALPHA IMPLIED (Kalshi mid):", json.dumps(alpha_implied))
    print("H5 POCKETS (ceil fee ROI):")
    for r in h5:
        c = r['roi_ceil']
        print(f"  {r['pocket']:20s} {r['side']:3s} n={r['n']:5d} g={r['n_games']:3d} d={r['n_dates']:2d} ask={r['mean_ask'] or 0:.3f} hit={r['hit'] or 0:.3f} roi_ceil={c['mean'] or 0:+.4f} [{c['lo'] or 0:+.4f}, {c['hi'] or 0:+.4f}]")
    print("UNCOND TOTAL TAIL BASE RATES (real YES/NO asks, ceil fee ROI):")
    for r in tail_desc:
        c = r['roi_ceil']
        print(f"  {r['pocket']:24s} {r['side']:3s} n={r['n']:5d} g={r['n_games']:3d} d={r['n_dates']:2d} ask={r['mean_ask'] or 0:.3f} hit={r['hit'] or 0:.3f} roi_ceil={c['mean'] or 0:+.4f} [{c['lo'] or 0:+.4f}, {c['hi'] or 0:+.4f}]")


if __name__ == '__main__':
    main()
