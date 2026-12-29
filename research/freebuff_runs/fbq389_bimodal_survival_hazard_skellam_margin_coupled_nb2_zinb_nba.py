"""FBQ-389: Bimodal Competing-Risks Survival/Hazard Minutes Mixture &
Skellam/Normal Margin-Coupled ZINB vs Unimodal Gaussian M_rem (FBQ-361 Extension).

Research only. Read-only derived inputs; writes only inside research/freebuff_runs/.
No SQLite, no live APIs, no bets, no secrets, no git push.

Models (fit strictly on train per fold):
  M0 = FBQ-361 deployable fix (M_HYB: unimodal Gaussian M_rem mixture + two-regime
       NB2 + logistic residual recalibration), imported verbatim from the reference
       script so the benchmark is exact.
  M1 = Two-component Mixture-of-Gaussians M_rem coupled to a Skellam/Normal
       remaining-margin blowout probability P(|FinalMargin|>=15 | Q1_margin,
       pregame_spread, pace) + pooled-alpha NB2 remaining scoring.
  M2 = Discrete competing-risks survival hazard (Q2/Q3/Q4/OT pull hazards h_q)
       + zero-inflated NB2 (ZINB) remaining scoring.
  M3 = Hierarchical Empirical-Bayes player-rate shrinkage + EB dispersion + M1/M2
       hybrid logistic ensemble.
"""
import json
import math
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln, digamma
from scipy.stats import norm, skew, kurtosis

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
STUDY = 'fbq389_bimodal_survival_hazard_skellam_margin_coupled_nb2_zinb_nba'

sys.path.insert(0, str(OUT))
import fbq361_live_nba_two_regime_foul_blowout_hazard_two_sided_scan as ref  # noqa: E402

SEED = 389389
B_BOOT = 1000
FOLDS = {
    'F1': {'train': ['2023-24'], 'test': ['2024-25']},
    'F2': {'train': ['2023-24', '2024-25'], 'test': ['2025-26']},
}
T_SURV = 44  # integer remaining-minute bins 0..43 (max observed rem_minutes ~42.9)
GRID = np.arange(0, T_SURV, dtype=float)
MARGIN_CUTS = [12.0, 15.0]
TAIL_LO = 0.25
TAIL_HI = 0.75
ALT_WING_DELTA = 3.0
USAGE_CUT = 26.0
EDGE_DELTAS = [0.03, 0.06, 0.10]
STRESSES = [0.0, 0.01, 0.02, 0.034]
FEE_MODES = {'taker': 0.07, 'maker_stress': 0.0175}
HAIRCUT = 0.95
ROI_MODELS = ['M0', 'M1', 'M2', 'M3']
GATE_GROUPS = ['pooled', 'blowout12', 'blowout15', 'tail_low', 'tail_high', 'alt_wing']
ALL_GROUPS = ['pooled', 'points', 'rebounds', 'assists', 'blowout12', 'blowout15',
              'close6', 'tail_low', 'tail_high', 'alt_wing']
MODEL_NAMES = ['NB2_BASE', 'M0', 'M1', 'M2', 'M3']


def dseed(*parts):
    s = '|'.join(str(p) for p in parts)
    return SEED + (zlib.crc32(s.encode('utf-8')) % 100000)


def _sanitize(o):
    return ref._sanitize(o)


def _logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _std2(train_arr, test_arr):
    return ref.std_fit(np.asarray(train_arr, float), np.asarray(test_arr, float))


# ------------------------------------------------------------------ game features
def add_game_features(m):
    """Attach team-perspective Q1 margin, final margin, and signed pregame spread."""
    q = pd.read_pickle(ROOT / 'data/nba_1q/player_q1.pkl')
    q['gid_s'] = q['game_id'].astype(str)
    q['pid_s'] = q['player_id'].astype(str)
    keep_gids = set(m['gid_s'].astype(str).unique())
    q = q[q['gid_s'].isin(keep_gids)].copy()
    tg = (q.groupby(['gid_s', 'team_id'])
          .agg(q1_pts=('points', 'sum'), full_pts=('full_points', 'sum'),
               home=('home', 'first'))
          .reset_index())
    home = tg[tg['home'] == 1].set_index('gid_s')
    away = tg[tg['home'] == 0].set_index('gid_s')
    both = sorted(set(home.index) & set(away.index))
    game = pd.DataFrame({
        'gid_s': both,
        'q1_margin_home': (home.loc[both, 'q1_pts'].to_numpy(float) -
                           away.loc[both, 'q1_pts'].to_numpy(float)),
        'final_margin_home': (home.loc[both, 'full_pts'].to_numpy(float) -
                              away.loc[both, 'full_pts'].to_numpy(float)),
    })
    team_map = q[['gid_s', 'pid_s', 'team_id', 'home']].drop_duplicates(['gid_s', 'pid_s'])
    team_map = team_map.merge(game, on='gid_s', how='inner')
    sign = np.where(team_map['home'].to_numpy() == 1, 1.0, -1.0)
    team_map['sign_team'] = sign
    team_map['dq1_team'] = sign * team_map['q1_margin_home'].to_numpy(float)
    team_map['dfinal_team'] = sign * team_map['final_margin_home'].to_numpy(float)
    team_map = team_map[['gid_s', 'pid_s', 'team_id', 'dq1_team', 'dfinal_team', 'sign_team']]

    out = m.merge(team_map, on=['gid_s', 'pid_s'], how='left')
    # signed pregame spread from home perspective: positive = home expected to win
    out['spread_team'] = out['sign_team'].to_numpy(float) * out['spread_proxy_home'].to_numpy(float)
    out['dq1_team'] = out['dq1_team'].fillna(0.0)
    out['dfinal_team'] = out['dfinal_team'].fillna(0.0)
    out['spread_team'] = out['spread_team'].fillna(0.0)
    out['pace_c'] = out['pace_game'].astype(float) - 100.0
    audit = dict(
        game_feature_rows=int(len(out)),
        missing_team_features=int((out['sign_team'].isna()).sum()),
        corr_abs_dq1_vs_q1_margin=float(
            np.corrcoef(np.abs(out['dq1_team']), out['q1_margin'].astype(float))[0, 1]),
        corr_dfinal_vs_spread_team=float(
            np.corrcoef(out['dfinal_team'], out['spread_team'])[0, 1]),
        final_margin_abs_mean=float(np.abs(out['dfinal_team']).mean()),
        blowout15_event_rate=float((np.abs(out['dfinal_team']) >= 15).mean()),
    )
    return out, audit


# ------------------------------------------------------------------ bimodality diag
def _gmm1d_stats(x, k=2):
    x = np.asarray(x, float)
    n = len(x)
    if k == 1:
        mu = float(x.mean())
        var = float(max(x.var(), 1e-6))
        ll = float(np.sum(norm.logpdf(x, mu, math.sqrt(var))))
        bic = -2 * ll + 2 * math.log(n)
        return dict(ll=ll, bic=bic)
    rng = np.random.default_rng(SEED)
    mus = np.quantile(x, [0.2, 0.8])
    vars_ = np.array([x.var() / 2, x.var() / 2]) + 1e-3
    ws = np.array([0.5, 0.5])
    for _ in range(100):
        lp = (np.log(ws[0] + 1e-12) + norm.logpdf(x, mus[0], math.sqrt(vars_[0])),
              np.log(ws[1] + 1e-12) + norm.logpdf(x, mus[1], math.sqrt(vars_[1])))
        lp = np.vstack(lp).T
        mx = lp.max(axis=1, keepdims=True)
        resp = np.exp(lp - mx)
        resp = resp / np.maximum(resp.sum(axis=1, keepdims=True), 1e-12)
        nk = resp.sum(axis=0) + 1e-9
        ws = nk / n
        mus = (resp * x[:, None]).sum(axis=0) / nk
        vars_ = (resp * (x[:, None] - mus[None, :]) ** 2).sum(axis=0) / nk
        vars_ = np.maximum(vars_, 1e-4)
    lp = np.vstack([np.log(ws[j] + 1e-12) + norm.logpdf(x, mus[j], math.sqrt(vars_[j]))
                    for j in range(2)]).T
    mx = lp.max(axis=1, keepdims=True)
    ll = float(np.sum(mx[:, 0] + np.log(np.exp(lp - mx).sum(axis=1))))
    bic = -2 * ll + 5 * math.log(n)
    return dict(ll=ll, bic=bic,
                means=[float(mus[0]), float(mus[1])],
                sds=[float(math.sqrt(vars_[0])), float(math.sqrt(vars_[1]))],
                weights=[float(ws[0]), float(ws[1])])


def bimodality_diagnostics(m):
    def _slice(sub):
        x = sub['rem_minutes_actual'].to_numpy(float)
        x = np.clip(x, 0.0, 48.0)
        g1 = _gmm1d_stats(x, 1)
        g2 = _gmm1d_stats(x, 2)
        return dict(
            n=int(len(x)),
            mean=float(x.mean()), sd=float(x.std()),
            skewness=float(skew(x)), excess_kurtosis=float(kurtosis(x)),
            p_rem_lt16=float((x < 16).mean()),
            p_rem_lt12=float((x < 12).mean()),
            p_rem_lt8=float((x < 8).mean()),
            q10=float(np.quantile(x, 0.10)), q25=float(np.quantile(x, 0.25)),
            q50=float(np.quantile(x, 0.50)), q75=float(np.quantile(x, 0.75)),
            q90=float(np.quantile(x, 0.90)),
            gmm1_bic=float(g1['bic']), gmm2_bic=float(g2['bic']),
            delta_bic_2_minus_1=float(g2['bic'] - g1['bic']),
            gmm2_means=g2['means'], gmm2_sds=g2['sds'], gmm2_weights=g2['weights'],
        )

    out = dict(
        definition='M_rem = full_minutes - q1_minutes on open panel rows (need>=1), Nov 28-29 excluded',
        all=_slice(m),
        starters=_slice(m[m['starter'] == 1]),
        bench=_slice(m[m['starter'] == 0]),
        blowout12=_slice(m[m['q1_margin'] >= 12.0]),
        blowout15=_slice(m[m['q1_margin'] >= 15.0]),
        close6=_slice(m[m['q1_margin'] <= 6.0]),
        starters_blowout12=_slice(m[(m['starter'] == 1) & (m['q1_margin'] >= 12.0)]),
        starters_close6=_slice(m[(m['starter'] == 1) & (m['q1_margin'] <= 6.0)]),
    )
    return out


# ------------------------------------------------------------------ blowout normal
def fit_blowout_normal(games):
    """Fit D_final_team = D_q1 + N(mu(Dq1,spread,pace), sigma(...)^2) by MLE."""
    Dq1 = games['dq1_team'].to_numpy(float)
    spr = games['spread_team'].to_numpy(float)
    pace = games['pace_c'].to_numpy(float)
    Df = games['dfinal_team'].to_numpy(float)

    def nll(par):
        a0, a1, a2, a3, c0, c1, c2 = par
        mu = a0 + a1 * Dq1 + a2 * spr + a3 * pace
        logs = np.clip(c0 + c1 * np.abs(spr) + c2 * np.abs(Dq1) / 10.0, -3.0, 4.0)
        sig = np.exp(logs)
        r = (Df - (Dq1 + mu)) / sig
        return float(np.sum(logs + 0.5 * r * r))

    x0 = np.array([0.0, 0.7, 0.5, 0.0, math.log(10.0), 0.0, 0.0])
    res = minimize(nll, x0, method='L-BFGS-B',
                   bounds=[(-30, 30), (-5, 5), (-5, 5), (-2, 2),
                           (-1, 4), (-0.5, 0.5), (-0.5, 0.5)],
                   options={'maxiter': 300})
    return res.x.astype(float), float(res.fun)


def predict_blowout(par, df, thresh=15.0):
    a0, a1, a2, a3, c0, c1, c2 = par
    Dq1 = df['dq1_team'].to_numpy(float)
    spr = df['spread_team'].to_numpy(float)
    pace = df['pace_c'].to_numpy(float)
    mu = Dq1 + a0 + a1 * Dq1 + a2 * spr + a3 * pace
    logs = np.clip(c0 + c1 * np.abs(spr) + c2 * np.abs(Dq1) / 10.0, -3.0, 4.0)
    sig = np.exp(logs)
    p = norm.cdf((-thresh - mu) / sig) + 1.0 - norm.cdf((thresh - mu) / sig)
    return np.clip(p, 1e-4, 1 - 1e-4)


# ------------------------------------------------------------------ MoG (M1)
def _fit_weighted_ridge(X, y, w, alpha=10.0):
    Xd = np.column_stack([np.ones(len(X)), X])
    W = w[:, None]
    A = (Xd * W).T @ Xd
    b = (Xd * W).T @ y
    pen = np.ones(Xd.shape[1]) * alpha
    pen[0] = 0.0
    A = A + np.diag(pen)
    try:
        return np.linalg.solve(A, b)
    except np.linalg.LinAlgError:
        return np.linalg.lstsq(A, b, rcond=None)[0]


def _fit_soft_logistic(Z, t, l2=2.0, init=None, maxiter=200):
    n, p = Z.shape
    Zd = np.column_stack([np.ones(n), Z])
    t = np.clip(np.asarray(t, float), 1e-6, 1 - 1e-6)
    pen = np.ones(p + 1) * l2
    pen[0] = 0.0

    def obj(par):
        eta = np.clip(Zd @ par, -30, 30)
        pr = expit(eta)
        ll = np.sum(t * np.log(pr + 1e-12) + (1 - t) * np.log(1 - pr + 1e-12))
        nll = -ll + 0.5 * np.sum(pen * par ** 2)
        grad = -(Zd.T @ (t - pr)) + pen * par
        return nll, grad

    x0 = np.zeros(p + 1) if init is None else init.copy()
    res = minimize(obj, x0, jac=True, method='L-BFGS-B',
                   options={'maxiter': maxiter, 'ftol': 1e-9})
    return res.x


def _normal_pdf(x, mu, sd):
    sd = np.maximum(sd, 1e-3)
    z = (x - mu) / sd
    return np.exp(-0.5 * z * z) / (sd * math.sqrt(2 * math.pi))


def fit_mog_m_rem(train, p_blow_tr, test, p_blow_te):
    """Feature-dependent 2-component Gaussian mixture of remaining minutes.

    Gate P(early_pull | x) includes logit of Skellam/Normal blowout hazard.
    """
    mean_feats = ref.MIN_FEATS + ['posg_G', 'posg_C', 'posg_F']
    Xm_tr_raw = train[mean_feats].to_numpy(float)
    Xm_te_raw = test[mean_feats].to_numpy(float)
    sd_tr = np.column_stack([(train['stat'].to_numpy() == s).astype(float)
                             for s in ['points', 'rebounds', 'assists']])
    sd_te = np.column_stack([(test['stat'].to_numpy() == s).astype(float)
                             for s in ['points', 'rebounds', 'assists']])
    Xm_tr, Xm_te = _std2(Xm_tr_raw, Xm_te_raw)
    Xm_tr = np.column_stack([Xm_tr, sd_tr])
    Xm_te = np.column_stack([Xm_te, sd_te])

    gate_feats = ['blow_logit', 'q1_margin', 'spread_abs', 'pace_game',
                  'p_pf36', 'starter_pf', 'min_sd', 'p_min_lt24', 'starter',
                  'starter_x_ge12', 'min_mean', 'q1_minutes', 'min_share', 'x_q1']
    tr_g = train.copy()
    te_g = test.copy()
    tr_g['blow_logit'] = _logit(p_blow_tr)
    te_g['blow_logit'] = _logit(p_blow_te)
    Xg_tr, Xg_te = _std2(tr_g[gate_feats].to_numpy(float),
                         te_g[gate_feats].to_numpy(float))

    y = train['rem_minutes_actual'].to_numpy(float)
    n = len(y)

    # init 1D 2-component GMM (constant params)
    mus = np.array([np.quantile(y, 0.20), np.quantile(y, 0.80)]) + np.array([-1.0, 1.0])
    vars_ = np.array([y.var() / 2, y.var() / 2]) + 1e-3
    ws = np.array([0.4, 0.6])
    for _ in range(40):
        lp = np.vstack([np.log(ws[j] + 1e-12) + norm.logpdf(y, mus[j], math.sqrt(vars_[j]))
                        for j in range(2)]).T
        mx = lp.max(axis=1, keepdims=True)
        resp = np.exp(lp - mx)
        resp = resp / np.maximum(resp.sum(axis=1, keepdims=True), 1e-12)
        nk = resp.sum(axis=0) + 1e-9
        ws = nk / n
        mus = (resp * y[:, None]).sum(axis=0) / nk
        vars_ = (resp * (y[:, None] - mus[None, :]) ** 2).sum(axis=0) / nk
        vars_ = np.maximum(vars_, 1e-3)
    if mus[0] > mus[1]:
        mus = mus[::-1]
        resp = resp[:, ::-1]
        ws = ws[::-1]
        vars_ = vars_[::-1]
    r_early = resp[:, 0]
    # initial linear mean regressors: constant init coefficients
    beta_e = np.zeros(Xm_tr.shape[1] + 1)
    beta_e[0] = mus[0]
    beta_n = np.zeros(Xm_tr.shape[1] + 1)
    beta_n[0] = mus[1]
    s_e = float(math.sqrt(vars_[0]))
    s_n = float(math.sqrt(vars_[1]))
    gate_par = np.zeros(Xg_tr.shape[1] + 1)
    gate_par[0] = math.log(max(ws[0], 1e-3) / max(ws[1], 1e-3))

    Xm_tr_d = np.column_stack([np.ones(len(Xm_tr)), Xm_tr])
    mu_e = Xm_tr_d @ beta_e
    mu_n = Xm_tr_d @ beta_n

    for _ in range(8):
        # E-step
        w_e = expit(np.clip(gate_par[0] + Xg_tr @ gate_par[1:], -20, 20))
        w_e = np.clip(w_e, 1e-6, 1 - 1e-6)
        lp_e = np.log(w_e) + np.log(np.maximum(_normal_pdf(y, mu_e, s_e), 1e-300))
        lp_n = np.log(1 - w_e) + np.log(np.maximum(_normal_pdf(y, mu_n, s_n), 1e-300))
        r_early = expit(np.clip(lp_e - lp_n, -30, 30))
        # M-step means + sigmas
        beta_e = _fit_weighted_ridge(Xm_tr, y, np.clip(r_early, 1e-6, 1), alpha=10.0)
        beta_n = _fit_weighted_ridge(Xm_tr, y, np.clip(1 - r_early, 1e-6, 1), alpha=10.0)
        mu_e = Xm_tr_d @ beta_e
        mu_n = Xm_tr_d @ beta_n
        s_e = float(np.clip(math.sqrt(np.sum(r_early * (y - mu_e) ** 2) /
                                      max(np.sum(r_early), 1e-9)), 1.5, 12.0))
        s_n = float(np.clip(math.sqrt(np.sum((1 - r_early) * (y - mu_n) ** 2) /
                                      max(np.sum(1 - r_early), 1e-9)), 1.5, 12.0))
        # M-step gate
        gate_par = _fit_soft_logistic(Xg_tr, r_early, l2=2.0, init=gate_par, maxiter=100)

    # final responsibilities & train LL
    w_e_tr = np.clip(expit(np.clip(gate_par[0] + Xg_tr @ gate_par[1:], -20, 20)), 1e-6, 1 - 1e-6)
    pdf_tr = (w_e_tr[:, None] * _normal_pdf(y[:, None], mu_e[:, None], s_e) +
              (1 - w_e_tr)[:, None] * _normal_pdf(y[:, None], mu_n[:, None], s_n))
    ll_train = float(np.sum(np.log(np.maximum(pdf_tr, 1e-300))))
    # predictions
    Xm_te_d = np.column_stack([np.ones(len(Xm_te)), Xm_te])
    mu_e_te = Xm_te_d @ beta_e
    mu_n_te = Xm_te_d @ beta_n
    w_e_te = np.clip(expit(np.clip(gate_par[0] + Xg_te @ gate_par[1:], -20, 20)), 1e-6, 1 - 1e-6)
    pmf_tr = _mog_pmf(w_e_tr, mu_e, s_e, mu_n, s_n)
    pmf_te = _mog_pmf(w_e_te, mu_e_te, s_e, mu_n_te, s_n)
    diag = dict(
        s_early=s_e, s_normal=s_n,
        train_mean_mu_early=float(mu_e.mean()),
        train_mean_mu_normal=float(mu_n.mean()),
        test_mean_mu_early=float(mu_e_te.mean()),
        test_mean_mu_normal=float(mu_n_te.mean()),
        gate_mean_w_early_train=float(w_e_tr.mean()),
        gate_mean_w_early_test=float(w_e_te.mean()),
        train_loglik=ll_train,
        gate_intercept=float(gate_par[0]),
        gate_blow_logit_coef=float(gate_par[1]),
        gate_coefs={f: float(c) for f, c in zip(gate_feats, gate_par[1:])},
    )
    return dict(pmf_tr=pmf_tr, pmf_te=pmf_te, w_e_tr=w_e_tr, w_e_te=w_e_te,
                mu_e_tr=mu_e, mu_n_tr=mu_n, mu_e_te=mu_e_te, mu_n_te=mu_n_te,
                diag=diag)


def _mog_pmf(w_e, mu_e, s_e, mu_n, s_n):
    g = GRID[None, :]
    d = (w_e[:, None] * _normal_pdf(g, mu_e[:, None], s_e) +
         (1 - w_e)[:, None] * _normal_pdf(g, mu_n[:, None], s_n))
    d = np.maximum(d, 1e-12)
    d = d / d.sum(axis=1, keepdims=True)
    return d


# ------------------------------------------------------------------ ZINB glm
def fit_zinb_glm(X, y, offset, Z, alpha_init=0.5, l2=1.0, maxiter=200):
    n = len(y)
    Xd = np.column_stack([np.ones(n), X])
    Zd = np.column_stack([np.ones(n), Z])
    px = Xd.shape[1]
    pz = Zd.shape[1]
    y = np.asarray(y, float)
    y0 = (y == 0)
    pen_x = np.ones(px) * l2
    pen_x[0] = 0.0
    pen_z = np.ones(pz) * l2
    pen_z[0] = 0.0

    def obj(par):
        beta = par[:px]
        gamma = par[px:px + pz]
        loga = float(np.clip(par[-1], -5.0, 2.0))
        a = math.exp(loga)
        r = 1.0 / a
        eta = np.clip(offset + Xd @ beta, -20, 20)
        mu = np.exp(eta)
        pi = np.clip(expit(np.clip(Zd @ gamma, -30, 30)), 1e-8, 1 - 1e-8)
        logf = (gammaln(y + r) - gammaln(r) - gammaln(y + 1)
                + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))
        f0 = np.exp(gammaln(r) - gammaln(r) - gammaln(1) +
                    r * np.log(r / (r + mu)) + 0.0)  # == (r/(r+mu))^r
        f0 = np.maximum(f0, 1e-300)
        q0 = np.maximum(pi + (1 - pi) * f0, 1e-300)
        ll = np.where(y0, np.log(q0), np.log(1 - pi) + logf)
        nll = -np.sum(ll) + 0.5 * np.sum(pen_x * beta ** 2) + 0.5 * np.sum(pen_z * gamma ** 2)
        # gradients
        w_mu = np.where(y0, (1 - pi) * f0 / q0, 1.0)
        d_eta_mu = w_mu * (y - mu) / (1.0 + a * mu)
        d_eta_pi = pi * (1 - pi) * np.where(y0, (1 - f0) / q0, -1.0 / (1 - pi))
        d_ll_dr = (digamma(y + r) - digamma(r) + np.log(r / (r + mu))
                   + 1.0 - r / (r + mu) - y / (r + mu))
        d_loga = w_mu * (-r * d_ll_dr)
        g_beta = -(Xd.T @ d_eta_mu) + pen_x * beta
        g_gamma = -(Zd.T @ d_eta_pi) + pen_z * gamma
        g_loga = -np.sum(d_loga)
        return float(nll), np.concatenate([g_beta, g_gamma, [g_loga]])

    x0 = np.concatenate([np.zeros(px), np.zeros(pz),
                         np.array([math.log(max(alpha_init, 1e-3))])])
    bounds = [(-10, 10)] * (px + pz) + [(-5.0, 2.0)]
    res = minimize(obj, x0, jac=True, method='L-BFGS-B', bounds=bounds,
                   options={'maxiter': maxiter, 'ftol': 1e-9})
    beta = res.x[:px]
    gamma = res.x[px:px + pz]
    alpha = float(math.exp(np.clip(res.x[-1], -5.0, 2.0)))
    return beta, gamma, alpha, float(res.fun)


def predict_zinb(beta, gamma, alpha, X, Z, offset):
    n = len(X)
    Xd = np.column_stack([np.ones(n), X])
    Zd = np.column_stack([np.ones(n), Z])
    mu = np.exp(np.clip(offset + Xd @ beta, -20, 10))
    pi = np.clip(expit(np.clip(Zd @ gamma, -30, 30)), 1e-8, 1 - 1e-8)
    return mu, pi


# ------------------------------------------------------------------ survival (M2)
def fit_survival_hazard(X, r_int, T=T_SURV, l2=1.0, maxiter=250):
    """Discrete-time competing-risks pull hazard with Q2/Q3/Q4/OT intercepts.

    r_int in {0,...,T-1}; event at e=r_int+1 if r_int<T-1, censored at T-1.
    h_t = sigmoid(a_q(t) + x.b), q(t): Q2 t<=12, Q3 13-24, Q4 25-36, OT>=37.
    """
    n, p = X.shape
    r_int = np.asarray(r_int, int)
    event = (r_int < T - 1).astype(float)
    e = r_int + 1  # 1-based exit slot for event rows
    t_idx = np.arange(1, T + 1)
    qbin = np.where(t_idx <= 12, 0, np.where(t_idx <= 24, 1,
                     np.where(t_idx <= 36, 2, 3)))
    t_pos = np.arange(T)
    # precompute masks
    row_idx = np.arange(n)
    e_clip = np.clip(e, 1, T) - 1  # 0-based slot of exit for event rows
    # active prefix mask: s <= e-1 for event, all s for censored
    prefix_end = np.where(event > 0, e - 1, T)  # number of survival terms
    mask_prefix = t_pos[None, :] < prefix_end[:, None]
    active_end = np.where(event > 0, e, T)
    mask_active = t_pos[None, :] < active_end[:, None]

    def obj(par):
        a = par[:4]
        b = par[4:]
        U = np.clip(X @ b, -20, 20)[:, None] + a[qbin][None, :]
        h = expit(np.clip(U, -30, 30))
        log1m = np.log(1.0 - h + 1e-12)
        ll_prefix = np.sum(log1m * mask_prefix)
        ll_event = np.sum(event * np.log(h[row_idx, e_clip] + 1e-12))
        nll = -(ll_prefix + ll_event) + 0.5 * l2 * np.sum(b ** 2)
        # gradient (only active slots contribute)
        d = np.where(mask_active, -h, 0.0)
        d[row_idx, e_clip] += event
        gb = -(X.T @ d.sum(axis=1)) + l2 * b
        ga = -np.array([d[:, qbin == k].sum() for k in range(4)])
        grad = np.concatenate([ga, gb])
        return float(nll), grad

    x0 = np.concatenate([np.array([-3.0, -3.0, -3.0, -3.0]), np.zeros(p)])
    bounds = [(-9, 3)] * 4 + [(-5, 5)] * p
    res = minimize(obj, x0, jac=True, method='L-BFGS-B', bounds=bounds,
                   options={'maxiter': maxiter, 'ftol': 1e-9})
    return res.x[:4].astype(float), res.x[4:].astype(float), float(res.fun)


def survival_pmf(a, b, X, T=T_SURV):
    t_idx = np.arange(1, T + 1)
    qbin = np.where(t_idx <= 12, 0, np.where(t_idx <= 24, 1,
                     np.where(t_idx <= 36, 2, 3)))
    U = np.clip(X @ b, -20, 20)[:, None] + a[qbin][None, :]
    h = expit(np.clip(U, -30, 30))
    surv = np.cumprod(1.0 - h, axis=1)
    pmf = np.zeros_like(h)
    pmf[:, 0] = h[:, 0]
    pmf[:, 1:T - 1] = surv[:, 0:T - 2] * h[:, 1:T - 1]
    pmf[:, T - 1] = surv[:, T - 2]
    pmf = np.maximum(pmf, 1e-12)
    pmf = pmf / pmf.sum(axis=1, keepdims=True)
    return pmf


# ------------------------------------------------------------------ integration
def integrate_tail(pmf, need, rate, alpha, pi=None, B=T_SURV):
    n = len(need)
    out = np.zeros(n, dtype=float)
    need = np.asarray(need, float)
    rate = np.asarray(rate, float)
    alpha_arr = (np.full(n, float(alpha)) if np.ndim(alpha) == 0
                 else np.asarray(alpha, float))
    for r in range(1, B):
        w = pmf[:, r]
        if not np.any(w > 1e-10):
            continue
        mu = np.maximum(rate * r, 1e-12)
        tail = ref.nb2_tail(need, mu, alpha_arr)
        if pi is not None:
            tail = tail * (1.0 - pi)
        out += w * tail
    return np.clip(out, 0.0, 1.0)


def eb_player_rate_factor(pid_tr, y_tr, mu_tr, kappa=50.0, clipv=(0.6, 1.6)):
    """Hierarchical EB player-rate multiplier from train residuals."""
    df = pd.DataFrame({'pid': np.asarray(pid_tr, str), 'y': y_tr, 'mu': mu_tr})
    agg = df.groupby('pid')[['y', 'mu']].sum()
    fac = (agg['y'] + kappa) / np.maximum(agg['mu'] + kappa, 1e-6)
    fac = fac.clip(*clipv)
    return fac.to_dict(), dict(n_players=int(len(fac)), kappa=kappa,
                               factor_mean=float(fac.mean()),
                               factor_min=float(fac.min()),
                               factor_max=float(fac.max()))


def apply_player_rate_factor(pid_rows, pid_tr, y_tr, mu_tr, fac_map, loo=False):
    """Apply EB factor; optionally leave-one-out on train rows."""
    pids = np.asarray(pid_rows, str)
    out = np.array([fac_map.get(p, 1.0) for p in pids], dtype=float)
    if loo:
        df = pd.DataFrame({'pid': np.asarray(pid_tr, str), 'y': y_tr, 'mu': mu_tr})
        agg = df.groupby('pid')[['y', 'mu']].sum()
        sy = pd.Series(np.asarray(pid_tr, str)).map(agg['y']).to_numpy(float)
        sm = pd.Series(np.asarray(pid_tr, str)).map(agg['mu']).to_numpy(float)
        num = (sy - y_tr) + 50.0
        den = np.maximum((sm - mu_tr) + 50.0, 1e-6)
        out = np.clip(num / den, 0.6, 1.6)
    return out


# ------------------------------------------------------------------ fold models
def _design_with(tr, te, feats):
    return _std2(tr[feats].to_numpy(float), te[feats].to_numpy(float))


def fit_fold_models(train, test, ref_res):
    """Fit M1/M2/M3 on train; return test (and train) predictions + diagnostics."""
    ytr = train['y'].to_numpy(int)
    yte = test['y'].to_numpy(int)
    need_tr = train['need'].to_numpy(float)
    need_te = test['need'].to_numpy(float)
    y_rem_tr = np.maximum(train['actual'].to_numpy(float) -
                          train['x_q1'].to_numpy(float), 0.0)
    x_tr = train['x_q1'].to_numpy(float)
    x_te = test['x_q1'].to_numpy(float)
    pid_tr = train['pid_s'].astype(str).to_numpy()
    pid_te = test['pid_s'].astype(str).to_numpy()

    # ---- Skellam/Normal blowout probability from Q1 margin, spread, pace
    gtr = train.drop_duplicates(['gid_s', 'team_id']) if 'team_id' in train.columns \
        else train.drop_duplicates(['gid_s', 'dq1_team', 'spread_team'])
    gtr = train.drop_duplicates(['gid_s', 'sign_team'])
    blow_par, blow_nll = fit_blowout_normal(gtr)
    p_blow15_tr = predict_blowout(blow_par, train, 15.0)
    p_blow15_te = predict_blowout(blow_par, test, 15.0)
    p_blow12_tr = predict_blowout(blow_par, train, 12.0)
    p_blow12_te = predict_blowout(blow_par, test, 12.0)
    blow_diag = dict(
        params=dict(a0=float(blow_par[0]), a1_dq1=float(blow_par[1]),
                    a2_spread=float(blow_par[2]), a3_pace=float(blow_par[3]),
                    c0=float(blow_par[4]), c1_abs_spread=float(blow_par[5]),
                    c2_abs_dq1=float(blow_par[6])),
        train_nll=float(blow_nll),
        train_mean_pblow15=float(p_blow15_tr.mean()),
        train_obs_blowout15=float((np.abs(train['dfinal_team'].to_numpy()) >= 15).mean()),
        test_mean_pblow15=float(p_blow15_te.mean()),
        test_obs_blowout15=float((np.abs(test['dfinal_team'].to_numpy()) >= 15).mean()),
        test_mean_pblow12=float(p_blow12_te.mean()),
        test_obs_blowout12=float((np.abs(test['dfinal_team'].to_numpy()) >= 12).mean()),
    )

    # ---- unimodal Rhat baseline (same as FBQ-361 M_R1 offset basis)
    Xtr_m, Xte_m = _std2(train[ref.MIN_FEATS].to_numpy(float),
                         test[ref.MIN_FEATS].to_numpy(float))
    sd_tr_m = np.column_stack([(train['stat'].to_numpy() == s).astype(float)
                               for s in ['points', 'rebounds', 'assists']])
    sd_te_m = np.column_stack([(test['stat'].to_numpy() == s).astype(float)
                               for s in ['points', 'rebounds', 'assists']])
    Mtr = np.column_stack([Xtr_m, sd_tr_m])
    Mte = np.column_stack([Xte_m, sd_te_m])
    from sklearn.linear_model import Ridge, LogisticRegression
    minutes_reg = Ridge(alpha=10.0)
    minutes_reg.fit(Mtr, train['rem_minutes_actual'].to_numpy(float))
    Rhat_tr = np.clip(minutes_reg.predict(Mtr), 0.5, 55.0)
    Rhat_te = np.clip(minutes_reg.predict(Mte), 0.5, 55.0)
    sigma_R = float(np.std(train['rem_minutes_actual'].to_numpy(float) - Rhat_tr))
    logR_tr = np.log(np.maximum(Rhat_tr, 1e-3))
    logR_te = np.log(np.maximum(Rhat_te, 1e-3))

    # ---- NB2 GLM on FBQ-361 R1 features (pooled alpha for M1)
    X5_tr, X5_te = ref._design(train, test, ref.NBA_FEATS_R1)
    beta_nb, alpha_pool = ref.fit_nb2_glm(X5_tr, y_rem_tr, logR_tr,
                                          alpha_init=0.5, l2=1.0)
    mu_nb_tr = ref.predict_nb2_mu(beta_nb, X5_tr, logR_tr)
    mu_nb_te = ref.predict_nb2_mu(beta_nb, X5_te, logR_te)
    lam_nb_tr = np.clip(mu_nb_tr / np.maximum(Rhat_tr, 1e-3), 1e-6, 10.0)
    lam_nb_te = np.clip(mu_nb_te / np.maximum(Rhat_te, 1e-3), 1e-6, 10.0)

    # ---- M1: MoG M_rem + pooled-alpha NB2
    mog = fit_mog_m_rem(train, p_blow15_tr, test, p_blow15_te)
    p_m1_tr = integrate_tail(mog['pmf_tr'], need_tr, lam_nb_tr, alpha_pool)
    p_m1_te = integrate_tail(mog['pmf_te'], need_te, lam_nb_te, alpha_pool)

    # ---- M2: discrete survival hazard + ZINB
    surv_feats = ['blow_logit', 'q1_margin', 'q1_margin_ge12', 'q1_margin_ge15',
                  'spread_abs', 'p_pf36', 'starter_pf', 'min_sd', 'p_min_lt24',
                  'starter', 'starter_x_ge12', 'starter_x_ge15', 'q1_minutes',
                  'min_share', 'min_mean', 'pace_game', 'x_q1',
                  'posg_G', 'posg_C', 'posg_F']
    tr_s = train.copy()
    te_s = test.copy()
    tr_s['blow_logit'] = _logit(p_blow15_tr)
    te_s['blow_logit'] = _logit(p_blow15_te)
    Xs_tr, Xs_te = _std2(tr_s[surv_feats].to_numpy(float),
                         te_s[surv_feats].to_numpy(float))
    r_int_tr = np.clip(np.rint(train['rem_minutes_actual'].to_numpy(float)),
                       0, T_SURV - 1).astype(int)
    r_int_te = np.clip(np.rint(test['rem_minutes_actual'].to_numpy(float)),
                       0, T_SURV - 1).astype(int)
    surv_a, surv_b, surv_nll = fit_survival_hazard(Xs_tr, r_int_tr, T=T_SURV, l2=1.0)
    pmf_surv_tr = survival_pmf(surv_a, surv_b, Xs_tr, T=T_SURV)
    pmf_surv_te = survival_pmf(surv_a, surv_b, Xs_te, T=T_SURV)
    surv_diag = dict(
        intercepts_Q2_Q3_Q4_OT=[float(v) for v in surv_a],
        train_nll=float(surv_nll),
        train_mean_pmf_minutes=float((pmf_surv_tr @ GRID).mean()),
        test_mean_pmf_minutes=float((pmf_surv_te @ GRID).mean()),
        test_mean_pmf_lt16=float(pmf_surv_te[:, :16].sum(axis=1).mean()),
        test_obs_lt16=float((np.rint(test['rem_minutes_actual'].to_numpy()) < 16).mean()),
        coefs={f: float(c) for f, c in zip(surv_feats, surv_b)},
    )

    Zfeat = ['blow_logit', 'q1_margin', 'spread_abs', 'pace_game', 'starter',
             'min_mean', 'p_min_lt24', 'min_sd', 'q1_minutes', 'min_share',
             'x_q1', 'starter_x_ge12', 'posg_G', 'posg_C', 'posg_F']
    Ztr_raw = np.column_stack([tr_s[Zfeat].to_numpy(float), sd_tr_m])
    Zte_raw = np.column_stack([te_s[Zfeat].to_numpy(float), sd_te_m])
    Ztr, Zte = _std2(Ztr_raw, Zte_raw)
    beta_z, gamma_z, alpha_zinb, zinb_nll = fit_zinb_glm(
        X5_tr, y_rem_tr, logR_tr, Ztr, alpha_init=0.5, l2=1.0, maxiter=200)
    mu_z_tr, pi_z_tr = predict_zinb(beta_z, gamma_z, alpha_zinb, X5_tr, Ztr, logR_tr)
    mu_z_te, pi_z_te = predict_zinb(beta_z, gamma_z, alpha_zinb, X5_te, Zte, logR_te)
    lam_z_tr = np.clip(mu_z_tr / np.maximum(Rhat_tr, 1e-3), 1e-6, 10.0)
    lam_z_te = np.clip(mu_z_te / np.maximum(Rhat_te, 1e-3), 1e-6, 10.0)
    p_m2_tr = integrate_tail(pmf_surv_tr, need_tr, lam_z_tr, alpha_zinb, pi=pi_z_tr)
    p_m2_te = integrate_tail(pmf_surv_te, need_te, lam_z_te, alpha_zinb, pi=pi_z_te)
    zinb_diag = dict(
        alpha=float(alpha_zinb), train_nll=float(zinb_nll),
        train_mean_pi=float(pi_z_tr.mean()), test_mean_pi=float(pi_z_te.mean()),
        train_zero_rem_frac=float((y_rem_tr == 0).mean()),
        test_zero_rem_frac=float((np.maximum(test['actual'].to_numpy(float) -
                                             test['x_q1'].to_numpy(float), 0) == 0).mean()),
    )

    # ---- M3: hierarchical EB player-rate shrinkage + EB dispersion + M1/M2 ensemble
    fac_map, fac_diag = eb_player_rate_factor(pid_tr, y_rem_tr, mu_nb_tr, kappa=50.0)
    f_tr_m1 = apply_player_rate_factor(pid_tr, pid_tr, y_rem_tr, mu_nb_tr, fac_map,
                                       loo=False)  # filled via LOO below
    # LOO factor for train rows (avoid in-sample overfit in blend fit)
    dfr = pd.DataFrame({'pid': pid_tr, 'y': y_rem_tr, 'mu': mu_nb_tr})
    agg_r = dfr.groupby('pid')[['y', 'mu']].sum()
    sy = pd.Series(pid_tr).map(agg_r['y']).to_numpy(float)
    sm = pd.Series(pid_tr).map(agg_r['mu']).to_numpy(float)
    f_tr_m1 = np.clip(((sy - y_rem_tr) + 50.0) / np.maximum((sm - mu_nb_tr) + 50.0, 1e-6),
                      0.6, 1.6)
    f_te = np.array([fac_map.get(p, 1.0) for p in pid_te], dtype=float)
    lam_eb_tr = lam_nb_tr * f_tr_m1
    lam_eb_te = lam_nb_te * f_te

    # EB dispersion (player alpha shrinkage) for both scoring families
    amap_nb, aaudit_nb = ref.eb_alphas(pid_tr, y_rem_tr, mu_nb_tr, alpha_pool, 50.0)
    alpha_eb_tr = np.array([amap_nb.get(p, alpha_pool) for p in pid_tr], dtype=float)
    alpha_eb_te = np.array([amap_nb.get(p, alpha_pool) for p in pid_te], dtype=float)
    amap_z, aaudit_z = ref.eb_alphas(pid_tr, y_rem_tr, mu_z_tr, alpha_zinb, 50.0)
    alpha_z_eb_tr = np.array([amap_z.get(p, alpha_zinb) for p in pid_tr], dtype=float)
    alpha_z_eb_te = np.array([amap_z.get(p, alpha_zinb) for p in pid_te], dtype=float)

    p_m1eb_tr = integrate_tail(mog['pmf_tr'], need_tr, lam_eb_tr, alpha_eb_tr)
    p_m1eb_te = integrate_tail(mog['pmf_te'], need_te, lam_eb_te, alpha_eb_te)
    p_m2eb_tr = integrate_tail(pmf_surv_tr, need_tr,
                               np.clip(lam_z_tr * f_tr_m1, 1e-6, 10.0),
                               alpha_z_eb_tr, pi=pi_z_tr)
    p_m2eb_te = integrate_tail(pmf_surv_te, need_te,
                               np.clip(lam_z_te * f_te, 1e-6, 10.0),
                               alpha_z_eb_te, pi=pi_z_te)

    # ensemble blend fitted on train logits
    Btr = np.column_stack([_logit(p_m1eb_tr), _logit(p_m2eb_tr)])
    Bte = np.column_stack([_logit(p_m1eb_te), _logit(p_m2eb_te)])
    clf_blend = LogisticRegression(C=100.0, max_iter=1000, solver='lbfgs')
    clf_blend.fit(Btr, ytr)
    p_m3_tr = np.clip(clf_blend.predict_proba(Btr)[:, 1], 1e-6, 1 - 1e-6)
    p_m3_te = np.clip(clf_blend.predict_proba(Bte)[:, 1], 1e-6, 1 - 1e-6)
    blend_diag = dict(
        coef_m1=float(clf_blend.coef_[0, 0]),
        coef_m2=float(clf_blend.coef_[0, 1]),
        intercept=float(clf_blend.intercept_[0]),
        eb_rate_factor=fac_diag,
        eb_alpha_nb=aaudit_nb,
        eb_alpha_zinb=aaudit_z,
        m1brier_train=float(np.mean((p_m1eb_tr - ytr) ** 2)),
        m2brier_train=float(np.mean((p_m2eb_tr - ytr) ** 2)),
        m3brier_train=float(np.mean((p_m3_tr - ytr) ** 2)),
    )

    diag = dict(
        sigma_R=sigma_R,
        blowout=blow_diag,
        mog=mog['diag'],
        survival=surv_diag,
        zinb=zinb_diag,
        blend=blend_diag,
        p_m1_tr=p_m1_tr, p_m1_te=p_m1_te,
        p_m2_tr=p_m2_tr, p_m2_te=p_m2_te,
        p_m3_tr=p_m3_tr, p_m3_te=p_m3_te,
        p_blow15_tr=p_blow15_tr, p_blow15_te=p_blow15_te,
        Rhat_tr=Rhat_tr, Rhat_te=Rhat_te,
    )
    return diag


# ------------------------------------------------------------------ evaluation
def _loss_vec(p, y, metric):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if metric == 'brier':
        return (p - y) ** 2
    return -(y * np.log(p) + (1 - y) * np.log1p(-p))


def _paired_boot(diff, codes, k, idx, B=B_BOOT):
    s = np.bincount(codes, weights=diff, minlength=k)
    ncl = np.bincount(codes, minlength=k).astype(float)
    est = s[idx].sum(axis=1) / np.maximum(ncl[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = 2.0 * min((np.sum(est <= 0) + 1) / (B + 1),
                   (np.sum(est >= 0) + 1) / (B + 1))
    return float(diff.mean()), [float(lo), float(hi)], float(min(1.0, pv))


def run():
    m, audit = ref.build_nba_panel()
    m, game_audit = add_game_features(m)

    bimod = bimodality_diagnostics(m)

    score_tests = []
    roi_rows = []
    fold_metrics = {}
    fold_diag = {}
    break_even = {}
    f3 = None

    for fold, spec in FOLDS.items():
        tr = m[m['season'].isin(spec['train'])].copy()
        te = m[m['season'].isin(spec['test'])].copy()
        ov_gid = len(set(tr['gid_s']) & set(te['gid_s']))
        ov_date = len(set(tr['date_et']) & set(te['date_et']))
        assert ov_gid == 0, f'{fold} gid overlap {ov_gid}'
        assert ov_date == 0, f'{fold} date overlap {ov_date}'

        # exact FBQ-361 benchmark M0 (M_HYB) and NB2_BASE
        p_ot_train = float(tr.drop_duplicates('gid_s')['ot'].mean())
        ref_res = ref.nba_models(tr, te, p_ot_train)
        p_nb2_te = np.clip(ref_res['p_nb2_te'].astype(float), 1e-6, 1 - 1e-6)
        p_m0_te = np.clip(ref_res['p_hyb_te'].astype(float), 1e-6, 1 - 1e-6)
        p_nb2_tr = np.clip(ref_res['p_nb2_tr'].astype(float), 1e-6, 1 - 1e-6)
        p_m0_tr = np.clip(ref_res['p_hyb_tr'].astype(float), 1e-6, 1 - 1e-6)

        fd = fit_fold_models(tr, te, ref_res)

        yte = te['y'].to_numpy(float)
        pred = pd.DataFrame({
            'gid': te['gid_s'].to_numpy(),
            'date_et': te['date_et'].to_numpy(),
            'stat': te['stat'].to_numpy(),
            'y': yte,
            'need': te['need'].to_numpy(float),
            'x_q1': te['x_q1'].to_numpy(float),
            'line': te['line'].to_numpy(float),
            'mean_stat': te['mean_stat'].to_numpy(float),
            'min_mean': te['min_mean'].to_numpy(float),
            'starter': te['starter'].to_numpy(float),
            'q1_minutes': te['q1_minutes'].to_numpy(float),
            'q1_margin': te['q1_margin'].to_numpy(float),
            'blowout12': te['blowout12'].to_numpy(int),
            'blowout15': te['blowout15'].to_numpy(int),
            'close6': te['close6'].to_numpy(int),
            'p_blow15': fd['p_blow15_te'],
            'NB2_BASE': p_nb2_te,
            'M0': p_m0_te,
            'M1': np.clip(fd['p_m1_te'], 1e-6, 1 - 1e-6),
            'M2': np.clip(fd['p_m2_te'], 1e-6, 1 - 1e-6),
            'M3': np.clip(fd['p_m3_te'], 1e-6, 1 - 1e-6),
        })
        pred['tail_low'] = (pred['M0'] < TAIL_LO).astype(int)
        pred['tail_high'] = (pred['M0'] > TAIL_HI).astype(int)
        pred['alt_wing'] = (np.abs(pred['line'] - pred['mean_stat']) >= ALT_WING_DELTA).astype(int)

        fm = {
            'fold': fold, 'train_seasons': spec['train'], 'test_seasons': spec['test'],
            'n_train': int(len(tr)), 'n_test': int(len(te)),
            'n_games_test': int(te['gid_s'].nunique()),
            'n_dates_test': int(te['date_et'].nunique()),
            'gid_overlap': ov_gid, 'date_overlap': ov_date,
            'p_ot_train': p_ot_train, 'R_eff': ref_res['R_eff'],
            'models': {}, 'tail_bin_logloss': {},
            'n_tail_low': int(pred['tail_low'].sum()),
            'n_tail_high': int(pred['tail_high'].sum()),
            'n_alt_wing': int(pred['alt_wing'].sum()),
        }

        # OOS metrics by group
        for gname in ALL_GROUPS:
            if gname == 'pooled':
                g = pred
            elif gname in ('points', 'rebounds', 'assists'):
                g = pred[pred['stat'] == gname]
            else:
                g = pred[pred[gname] == 1]
            if len(g) < 50:
                continue
            yy = g['y'].to_numpy(float)
            gm = {}
            for mn in MODEL_NAMES:
                pp = np.clip(g[mn].to_numpy(float), 1e-6, 1 - 1e-6)
                gm[mn] = dict(
                    n=int(len(g)), event_rate=float(yy.mean()),
                    mean_p=float(pp.mean()), brier=ref.brier(pp, yy),
                    log_loss=ref.logloss(pp, yy),
                    ece=ref.ece_score(pp, yy, bins=10))
            fm['models'][gname] = gm
            if gname == 'tail_low':
                fm['tail_bin_logloss'][gname] = {mn: gm[mn]['log_loss'] for mn in MODEL_NAMES}
            if gname == 'tail_high':
                fm['tail_bin_logloss'][gname] = {mn: gm[mn]['log_loss'] for mn in MODEL_NAMES}

        # cluster caches per group
        cl_cache = {}
        group_data = {}
        for gname in GATE_GROUPS:
            if gname == 'pooled':
                g = pred
            else:
                g = pred[pred[gname] == 1]
            group_data[gname] = g
            for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
                cvals = g[ckey].to_numpy()
                codes, uniq = pd.factorize(pd.Series(cvals))
                k = len(uniq)
                rng = np.random.default_rng(dseed('IDX', fold, gname, ctype))
                idx = rng.integers(0, k, size=(B_BOOT, k))
                cl_cache[(gname, ctype)] = (codes, k, idx)

        def add_comparison(gname, model, baseline, family, comp_name):
            g = group_data[gname] if gname in group_data else None
            if g is None:
                return
            if gname not in group_data:
                return
            if len(g) < 50:
                return
            yy = g['y'].to_numpy(float)
            pa = np.clip(g[model].to_numpy(float), 1e-6, 1 - 1e-6)
            pb = np.clip(g[baseline].to_numpy(float), 1e-6, 1 - 1e-6)
            for metric in ['brier', 'log_loss']:
                diff = _loss_vec(pb, yy, metric) - _loss_vec(pa, yy, metric)
                point = float(diff.mean())
                for ctype in ['game', 'date']:
                    codes, k, idx = cl_cache[(gname, ctype)]
                    est, ci, pv = _paired_boot(diff, codes, k, idx)
                    score_tests.append(dict(
                        family=family,
                        test_id=f'{fold}|{gname}|{comp_name}|{metric}|{ctype}',
                        fold=fold, group=gname, comparison=comp_name,
                        model=model, baseline=baseline,
                        metric=metric, cluster=ctype, n=int(len(g)),
                        estimate=point, ci95=ci, p=float(pv),
                        clusters=int(k), draws=B_BOOT))

        for gname in GATE_GROUPS:
            g = group_data[gname]
            if len(g) < 50:
                continue
            for mn in MODEL_NAMES:
                gm = dict(
                    n=int(len(g)), event_rate=float(g['y'].mean()),
                    mean_p=float(g[mn].mean()),
                    brier=ref.brier(g[mn].to_numpy(float), g['y'].to_numpy(float)),
                    log_loss=ref.logloss(g[mn].to_numpy(float), g['y'].to_numpy(float)),
                    ece=ref.ece_score(g[mn].to_numpy(float), g['y'].to_numpy(float), bins=10))
                fm['models'].setdefault(gname, {})[mn] = gm

        for mn in ['M1', 'M2', 'M3']:
            for gname in GATE_GROUPS:
                add_comparison(gname, mn, 'M0', 'primary_gate', f'{mn}_vs_M0')
        # secondary descriptive comparisons
        for gname in ['points', 'rebounds', 'assists', 'close6']:
            g = pred if gname == 'pooled' else (
                pred[pred['stat'] == gname] if gname in ('points', 'rebounds', 'assists')
                else pred[pred[gname] == 1])
            if len(g) < 50:
                continue
            group_data[gname] = g
            for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
                cvals = g[ckey].to_numpy()
                codes, uniq = pd.factorize(pd.Series(cvals))
                k = len(uniq)
                rng = np.random.default_rng(dseed('IDX', fold, gname, ctype))
                idx = rng.integers(0, k, size=(B_BOOT, k))
                cl_cache[(gname, ctype)] = (codes, k, idx)
        for mn in ['M1', 'M2', 'M3']:
            for gname in ['points', 'rebounds', 'assists', 'close6']:
                add_comparison(gname, mn, 'M0', 'secondary_score', f'{mn}_vs_M0')
            for gname in GATE_GROUPS:
                add_comparison(gname, mn, 'NB2_BASE', 'secondary_score', f'{mn}_vs_NB2')

        # counterfactual ROI & break-even spread vs NB2_BASE
        p_ref = pred['NB2_BASE'].to_numpy(float)
        ask_yes = np.clip(1.0 - HAIRCUT * (1.0 - p_ref), 1e-4, 1.0 - 1e-4)
        ask_no = np.clip(1.0 - HAIRCUT * p_ref, 1e-4, 1.0 - 1e-4)

        def fee(price, rate):
            return np.ceil(rate * price * (1.0 - price) * 100.0 - 1e-9) / 100.0

        fee_t_yes = fee(ask_yes, FEE_MODES['taker'])
        fee_t_no = fee(ask_no, FEE_MODES['taker'])
        be_diag = {}
        for mn in ROI_MODELS:
            pm = np.clip(pred[mn].to_numpy(float), 1e-6, 1 - 1e-6)
            edge_yes = pm - ask_yes
            edge_no = (1.0 - pm) - ask_no
            be_yes = edge_yes - fee_t_yes
            be_no = edge_no - fee_t_no
            be_best = np.maximum(be_yes, be_no)
            be_diag[mn] = dict(
                mean_breakeven_spread=float(be_best.mean()),
                median_breakeven_spread=float(np.median(be_best)),
                frac_be_gt_0=float((be_best > 0).mean()),
                frac_be_gt_1c=float((be_best > 0.01).mean()),
                frac_be_gt_2c=float((be_best > 0.02).mean()),
                frac_be_gt_3p4c=float((be_best > 0.034).mean()),
                mean_edge_yes=float(edge_yes.mean()),
                mean_edge_no=float(edge_no.mean()),
            )
            # selection rule (counterfactual only)
            side_yes = edge_yes >= edge_no
            edge_best = np.where(side_yes, edge_yes, edge_no)
            ask_sel = np.where(side_yes, ask_yes, ask_no)
            payoff = np.where(side_yes, pred['y'].to_numpy(float),
                              1.0 - pred['y'].to_numpy(float))
            for delta in EDGE_DELTAS:
                sel = edge_best >= delta
                if sel.sum() < 30:
                    continue
                for fee_mode, fee_rate in FEE_MODES.items():
                    fp_sel = fee(ask_sel[sel], fee_rate)
                    for stress in STRESSES:
                        cost = ask_sel[sel] + fp_sel + stress
                        profit = payoff[sel] - cost
                        sdf = pd.DataFrame({
                            'gid': pred['gid'].to_numpy()[sel],
                            'date_et': pred['date_et'].to_numpy()[sel],
                            'num': profit, 'den': cost, 'hit': payoff[sel]})
                        for ctype, ckey in [('game', 'gid'), ('date', 'date_et')]:
                            agg = sdf.groupby(ckey)[['num', 'den']].sum()
                            rb = ref.cluster_boot_ratio(
                                agg['num'].to_numpy(), agg['den'].to_numpy(),
                                B=B_BOOT,
                                seed=dseed('ROI', fold, mn, delta, fee_mode,
                                           stress, ctype))
                            if rb is None:
                                continue
                            roi_rows.append(dict(
                                family='counterfactual_roi',
                                test_id=(f'{fold}|{mn}|d{delta:.2f}|{fee_mode}|'
                                         f'{stress:.3f}|{ctype}'),
                                fold=fold, model=mn, side='two_sided',
                                delta=float(delta), fee_mode=fee_mode,
                                fee_rate=float(fee_rate), spread_stress=float(stress),
                                cluster=ctype, n_sel=int(sel.sum()),
                                games_sel=int(sdf['gid'].nunique()),
                                hit_rate=float(sdf['hit'].mean()),
                                mean_cost=float(cost.mean()),
                                roi=rb['mean'], ci95=rb['ci95'], p=rb['p'],
                                clusters=rb['clusters'], draws=rb['draws']))
        break_even[fold] = be_diag

        fold_metrics[fold] = fm
        fold_diag[fold] = {
            'sigma_R': fd['sigma_R'],
            'blowout': fd['blowout'],
            'mog': fd['mog'],
            'survival': fd['survival'],
            'zinb': fd['zinb'],
            'blend': fd['blend'],
            'ref_audit': ref_res['audit'],
            'Rhat_test_mean': float(fd['Rhat_te'].mean()),
        }

    # ---- multiplicity (primary, secondary, ROI families + all)
    all_rows = score_tests + roi_rows
    ref.apply_multiplicity(all_rows, 'family')

    # ---- gates
    def get_test(fold, group, model, metric, ctype, baseline='M0', family='primary_gate'):
        for r in score_tests:
            if (r['fold'] == fold and r['group'] == group and
                    r['model'] == model and r['baseline'] == baseline and
                    r['metric'] == metric and r['cluster'] == ctype and
                    r['family'] == family):
                return r
        return None

    def cell_passes(r):
        if r is None:
            return False
        return bool(r['estimate'] > 0 and r['ci95'][0] > 0 and
                    r['bh_q_family'] <= 0.05)

    gate_detail = {}
    for mn in ['M1', 'M2', 'M3']:
        model_detail = {}
        for fold in FOLDS:
            per_group = {}
            for gname in GATE_GROUPS:
                ok_brier = all(cell_passes(get_test(fold, gname, mn, 'brier', ct))
                               for ct in ['game', 'date'])
                ok_ll = all(cell_passes(get_test(fold, gname, mn, 'log_loss', ct))
                            for ct in ['game', 'date'])
                per_group[gname] = dict(
                    brier_pass=bool(ok_brier), log_loss_pass=bool(ok_ll),
                    both_pass=bool(ok_brier and ok_ll))
            primary = next((g for g in GATE_GROUPS if per_group[g]['both_pass']), None)
            model_detail[fold] = dict(
                pass_any_group=bool(primary is not None),
                passing_group=primary,
                groups=per_group)
        # same group both folds or pooled in both folds
        both_fold_groups = [g for g in GATE_GROUPS
                            if model_detail['F1']['groups'][g]['both_pass'] and
                            model_detail['F2']['groups'][g]['both_pass']]
        # per-fold pass (any burnable group) both folds
        passed = bool(model_detail['F1']['pass_any_group'] and
                      model_detail['F2']['pass_any_group'])
        gate_detail[mn] = dict(
            pass_both_folds=passed,
            same_group_both_folds=both_fold_groups,
            by_fold=model_detail)

    passing_models = [mn for mn in ['M1', 'M2', 'M3']
                      if gate_detail[mn]['pass_both_folds']]
    deployable_fix = len(passing_models) > 0
    best_model = passing_models[0] if passing_models else None

    # EDGE: no real executable live ask panel -> EDGE=False always
    edge_certified = False
    edge_executable = False
    verdict = 'DEPLOYABLE FIX' if deployable_fix else 'NO EDGE'

    # ---- F3 Dec-2026 zero-refit sanity
    b = pd.read_parquet(OUT / 'fs_nba_base.parquet', columns=['season', 'date_et'])
    q = pd.read_pickle(ROOT / 'data/nba_1q/player_q1.pkl')
    q['date_s'] = q['date'].astype(str)
    q_dec = q[q['date_s'].str.slice(0, 7).isin(['2026-10', '2026-11', '2026-12'])]
    base_2627 = int((b['season'] == '2026-27').sum())
    fwd_path = OUT / 'fs_parlay_forward_legs.parquet'
    fwd_nba_rows = 0
    fwd_range = None
    fwd_markets = []
    if fwd_path.exists():
        fwd = pd.read_parquet(fwd_path, columns=['sport', 'season', 'date', 'market'])
        fn = fwd[fwd['sport'] == 'NBA']
        fwd_nba_rows = int(len(fn))
        if len(fn):
            fwd_range = [str(fn['date'].min()), str(fn['date'].max())]
            fwd_markets = sorted(fn['market'].dropna().unique().tolist())
    f3 = dict(
        status='not_estimable_no_2026_27_q1_market_panel',
        fs_nba_base_seasons=sorted(b['season'].dropna().unique().tolist()),
        fs_nba_base_max_date=str(b['date_et'].max()),
        fs_nba_base_2026_27_rows=base_2627,
        player_q1_oct_dec_2026_rows=int(len(q_dec)),
        player_q1_oct_dec_2026_dates=sorted(q_dec['date_s'].unique().tolist()),
        parlay_forward_nba_rows=fwd_nba_rows,
        parlay_forward_nba_date_range=fwd_range,
        parlay_forward_nba_markets=fwd_markets,
        matched_rows_2026_27=0,
        note=('fs_nba_base has no 2026-27 rows; player_q1 has 2026-27 October Q1 '
              'states but no joined Q1 market line panel; zero temporal overlap -> '
              'F3 Dec-2026 zero-refit real-ask evaluation not estimable. No live '
              'ask panel exists, so EDGE=False by construction.'),
    )

    # ---- summaries
    n_score = len(score_tests)
    n_roi = len(roi_rows)
    prim_rows = [r for r in score_tests if r['family'] == 'primary_gate']
    mult = dict(
        n_tests_total=int(len(all_rows)),
        n_score_tests=int(n_score), n_primary_gate_tests=int(len(prim_rows)),
        n_secondary_score_tests=int(len([r for r in score_tests
                                         if r['family'] == 'secondary_score'])),
        n_roi_cells=int(n_roi),
        n_bh_all_05=int(sum(1 for r in all_rows if r['bh_q_all'] <= 0.05)),
        n_holm_all_05=int(sum(1 for r in all_rows if r['holm_p_all'] <= 0.05)),
        n_bh_primary_05=int(sum(1 for r in prim_rows if r['bh_q_family'] <= 0.05)),
        n_holm_primary_05=int(sum(1 for r in prim_rows if r['holm_p_family'] <= 0.05)),
        n_bh_primary_model_better_05=int(sum(
            1 for r in prim_rows if r['bh_q_family'] <= 0.05 and r['estimate'] > 0)),
        n_bh_primary_model_worse_05=int(sum(
            1 for r in prim_rows if r['bh_q_family'] <= 0.05 and r['estimate'] < 0)),
        n_bh_secondary_vs_nb2_better_05=int(sum(
            1 for r in score_tests if r['family'] == 'secondary_score' and
            r['baseline'] == 'NB2_BASE' and r['bh_q_family'] <= 0.05 and
            r['estimate'] > 0)),
        min_bh_q_primary=(float(min(r['bh_q_family'] for r in prim_rows))
                          if prim_rows else None),
        min_holm_p_primary=(float(min(r['holm_p_family'] for r in prim_rows))
                            if prim_rows else None),
        min_p_primary=(float(min(r['p'] for r in prim_rows)) if prim_rows else None),
    )
    best_roi_primary = sorted(
        [r for r in roi_rows if r['cluster'] == 'game'],
        key=lambda x: -x['roi'])[:20]

    result = dict(
        study_id='FBQ-389',
        title=('Bimodal Competing-Risks Survival/Hazard Minutes Mixture & '
               'Skellam/Normal Margin-Coupled ZINB vs Unimodal Gaussian M_rem '
               '(FBQ-361 Extension)'),
        generated='2026-12-23',
        verdict=verdict,
        edge_certified=bool(edge_certified),
        edge_executable=bool(edge_executable),
        deployable_fix=bool(deployable_fix),
        best_model=best_model,
        passing_models=passing_models,
        gate_verdicts=dict(
            EDGE=dict(
                passed=False,
                executable=False,
                scope=('No real live executable ask panel exists. All ROI and '
                       'break-even-spread numbers are counterfactual vs NB2_BASE '
                       'with a synthetic haircut ask proxy; EDGE=False.'),
                criteria=('EDGE requires real live asks; none exist -> False.'),
            ),
            DEPLOYABLE_FIX=dict(
                passed=bool(deployable_fix),
                best_model=best_model,
                passing_models=passing_models,
                criteria=('At least one of M1/M2/M3 strictly beats FBQ-361 M0 on '
                          'OOS Brier AND log-loss in BOTH folds (pooled OR in '
                          'blowout/tail bins), paired game- and date-clustered '
                          '95% CI strictly > 0 for improvement (M0 loss - model '
                          'loss > 0), primary-family BH q<=0.05.'),
                detail=gate_detail,
            ),
        ),
        data_audit=dict(
            source='research/freebuff_runs/fs_nba_base.parquet + '
                   'data/nba_1q/player_q1.pkl (Q1 checkpoint t=12 min), read-only',
            nba_audit=audit,
            game_feature_audit=game_audit,
            live_kalshi_quotes=dict(
                systematic_live_panel_exists=False,
                note=('No executable live player-prop ask/bid panel; all ROI cells '
                      'are counterfactual vs a synthetic NB2_BASE-anchored ask '
                      'proxy (haircut 0.95, exact Kalshi ceil fees, spread stress).'),
            ),
            f3_dec2026=f3,
        ),
        evaluation_design=dict(
            folds=FOLDS,
            exclude_dates=sorted(ref.EXCLUDE_DATES),
            nov2829_exclusion='all calendar dates with month-day 11-28 or 11-29',
            nba_checkpoint_min=[12], nba_remaining_reg_min=36.0,
            clustering='game (gid) and date (date_et) percentile bootstrap',
            bootstrap_draws=B_BOOT, seed=SEED,
            tail_bins={'tail_low': f'M0 p < {TAIL_LO}', 'tail_high': f'M0 p > {TAIL_HI}'},
            alt_wing_definition=f'|line - mean_stat| >= {ALT_WING_DELTA}',
            fee_formula=('taker ceil(0.07*p*(1-p)*100)/100; maker stress '
                         'ceil(0.0175*p*(1-p)*100)/100'),
            ask_spread_stress=STRESSES,
            ask_proxy=('YES ask=1-0.95*(1-p_NB2_BASE), NO ask=1-0.95*p_NB2_BASE; '
                       'stress added to cost; all counterfactual.'),
            multiplicity=('Benjamini-Hochberg + Holm within pre-registered primary '
                          'gate family (M1-M3 vs M0, 6 groups x 2 metrics x 2 '
                          'clusters x 2 folds = 144 tests), within secondary score '
                          'family, within counterfactual ROI family, and across the '
                          'full family.'),
            gates=('EDGE=False by construction (no real live asks); DEPLOYABLE_FIX '
                   'uses primary-family BH q<=0.05 and paired clustered CI>0 for '
                   'improvement on both Brier and log-loss in both folds.'),
        ),
        models=dict(
            NB2_BASE='FBQ-361 NB2 GLM baseline on base features, EB alpha, no minutes truncation.',
            M0=('FBQ-361 deployable fix (M_HYB): unimodal Gaussian M_rem mixture '
                'over 5-point z-grid around Ridge Rhat (sigma_R), two-regime NB2 '
                '(blowout/foul truncation vs cold-start EB mean reversion) + '
                'logistic residual recalibration; imported verbatim from the '
                'reference script for an exact benchmark.'),
            M1=('Two-component Mixture-of-Gaussians M_rem with feature-dependent '
                'means and logistic early-pull gate including logit of a '
                'Skellam/Normal remaining-margin blowout probability '
                'P(|FinalMargin|>=15 | Q1_margin, pregame_spread, pace), coupled '
                'to pooled-alpha NB2 remaining scoring integrated over the '
                'discretized bimodal minutes distribution.'),
            M2=('Competing-risks discrete-time survival hazard over remaining '
                'minutes with Q2/Q3/Q4/OT pull-hazard intercepts and covariate '
                'slopes (Q1 margin, spread, pace, foul proxies, starter/minutes '
                'fragility, blowout hazard), coupled to a joint zero-inflated NB2 '
                '(ZINB) remaining-scoring GLM integrated over the hazard pmf.'),
            M3=('Hierarchical Empirical-Bayes player-rate shrinkage (LOO on train, '
                'kappa=50) + EB player dispersion shrinkage + M1/M2 hybrid logistic '
                'ensemble fitted on train logits.'),
        ),
        bimodality_diagnostics=bimod,
        fold_metrics=fold_metrics,
        fold_diagnostics=fold_diag,
        multiplicity=mult,
        primary_score_tests=prim_rows,
        secondary_score_tests=[r for r in score_tests if r['family'] == 'secondary_score'],
        counterfactual_break_even_vs_NB2_BASE=dict(
            note=('Counterfactual only: break-even live spread in probability '
                  'units above the NB2_BASE-anchored synthetic ask; EDGE=False.'),
            haircut=HAIRCUT, by_fold=break_even),
        counterfactual_roi=dict(
            note=('Counterfactual only vs NB2_BASE-anchored synthetic ask proxy; '
                  'not executable edge; EDGE=False.'),
            spreads=STRESSES, fee_modes=FEE_MODES, haircut=HAIRCUT,
            edge_deltas=EDGE_DELTAS,
            best_cells_game_cluster=best_roi_primary,
            all_cells=roi_rows,
        ),
    )
    (OUT / f'{STUDY}.json').write_text(json.dumps(_sanitize(result), indent=2, default=str))
    print('WROTE json', flush=True)
    write_report(result)
    return result


# ------------------------------------------------------------------ report
def _fmt_ci(ci):
    if not ci:
        return 'n/a'
    return f'[{ci[0]:+.4f}, {ci[1]:+.4f}]'


def write_report(r):
    md = []
    bm = r['bimodality_diagnostics']
    md.append(f"# FBQ-389 — Bimodal Survival/Hazard Minutes Mixture & "
              f"Skellam/Normal Margin-Coupled ZINB vs Unimodal Gaussian M_rem "
              f"(FBQ-361 Extension)\n")
    md.append(f"**Verdict: {r['verdict']}** — EDGE={r['edge_certified']} "
              f"(executable={r['edge_executable']}, no real live ask panel), "
              f"DEPLOYABLE_FIX={r['deployable_fix']} (best_model={r['best_model']}, "
              f"passing_models={r['passing_models']}). "
              f"Primary BH+Holm over {r['multiplicity']['n_primary_gate_tests']} "
              f"pre-registered tests; full family {r['multiplicity']['n_tests_total']} tests "
              f"({r['multiplicity']['n_score_tests']} score + "
              f"{r['multiplicity']['n_roi_cells']} counterfactual ROI cells).\n")

    md.append('## 1. Empirical bimodality check of remaining minutes (M_rem)\n')
    md.append('M_rem = full_minutes - q1_minutes on open panel rows (need>=1), '
              'Nov 28-29 excluded. Two-component 1D GMM BIC vs one-component GMM '
              '(negative delta BIC = 2-component preferred).\n')
    md.append('| Slice | n | mean | sd | skewness | excess kurtosis | P(M_rem<16) | '
              'P(<12) | delta BIC (2 vs 1 comp) | 2-comp means |')
    md.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|---|')
    labels = [('all', 'All rows'), ('starters', 'Starters'), ('bench', 'Bench'),
              ('blowout12', 'Q1 margin>=12'), ('blowout15', 'Q1 margin>=15'),
              ('close6', 'Q1 margin<=6'), ('starters_blowout12', 'Starters, margin>=12'),
              ('starters_close6', 'Starters, margin<=6')]
    for k, lab in labels:
        x = bm[k]
        means = ', '.join(f'{v:.1f}' for v in x['gmm2_means'])
        md.append(f"| {lab} | {x['n']:,} | {x['mean']:.2f} | {x['sd']:.2f} | "
                  f"{x['skewness']:+.3f} | {x['excess_kurtosis']:+.3f} | "
                  f"{x['p_rem_lt16']:.3f} | {x['p_rem_lt12']:.3f} | "
                  f"{x['delta_bic_2_minus_1']:+.1f} | {means} |")
    md.append('')
    a_bm = bm['all']
    b_bm = bm['blowout15']
    c_bm = bm['close6']
    md.append(f"Reading: pooled M_rem is only mildly negatively skewed "
              f"(skew {a_bm['skewness']:+.3f}, excess kurtosis "
              f"{a_bm['excess_kurtosis']:+.3f}, P(M_rem<16)="
              f"{a_bm['p_rem_lt16']:.3f}); the 2-component GMM improves BIC pooled "
              f"(delta BIC {a_bm['delta_bic_2_minus_1']:+.1f}) largely by fitting "
              f"left skew, not a deep cliff. In Q1 blowout15 games the evidence is "
              f"weaker (skew {b_bm['skewness']:+.3f}, excess kurtosis "
              f"{b_bm['excess_kurtosis']:+.3f}, P(M_rem<16)="
              f"{b_bm['p_rem_lt16']:.3f}, delta BIC "
              f"{b_bm['delta_bic_2_minus_1']:+.1f} favours 1 component). Close-game "
              f"rows are also negatively skewed (skew {c_bm['skewness']:+.3f}, "
              f"P(M_rem<16)={c_bm['p_rem_lt16']:.3f}). Starter slices show stronger "
              f"negative skew (starters skew "
              f"{bm['starters']['skewness']:+.3f}, excess kurtosis "
              f"{bm['starters']['excess_kurtosis']:+.3f}). Thus the data support a "
              f"left tail and mild two-component structure, but not a strong "
              f"blowout-specific bimodal cliff.\n")

    na = r['data_audit']['nba_audit']
    ga = r['data_audit']['game_feature_audit']
    md.append('## 2. Data audit\n')
    md.append(f"- Panel: `fs_nba_base.parquet` merged with `data/nba_1q/player_q1.pkl` "
              f"at end-of-Q1 checkpoint; open rows {na['rows_open']:,} (closed need<=0 "
              f"excluded {na['rows_closed_excluded']:,}); Nov 28-29 rows excluded "
              f"{na['nov2829_rows_excluded_all_stats']}; games {na['games']}, dates "
              f"{na['dates']}; stats {na['by_stat']}; OT games {na['ot_games']} "
              f"({na['ot_frac']:.3f}).")
    md.append(f"- Remaining minutes mean {na['rem_minutes_mean']:.2f} min; blowout12 "
              f"{na['rem_minutes_blowout12_mean']:.2f} vs non-blowout "
              f"{na['rem_minutes_nonblowout_mean']:.2f}.")
    md.append(f"- Team-perspective game features: corr(|dq1_team|, q1_margin)="
              f"{ga['corr_abs_dq1_vs_q1_margin']:.4f}; corr(final_margin, signed spread)="
              f"{ga['corr_dfinal_vs_spread_team']:.4f}; observed |final margin|>=15 rate="
              f"{ga['blowout15_event_rate']:.3f}.")
    md.append(f"- Live quotes: none. All ROI / break-even spread cells are counterfactual "
              f"vs the NB2_BASE-anchored synthetic ask proxy (haircut "
              f"{r['counterfactual_roi']['haircut']}); EDGE=False.\n")

    md.append('## 3. Walk-forward folds\n')
    md.append('| Fold | Train | Test | Train n | Test n | Test games | Test dates | '
              'gid overlap | date overlap | R_eff |')
    md.append('|---|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for f, fm in r['fold_metrics'].items():
        md.append(f"| {f} | {fm['train_seasons']} | {fm['test_seasons']} | "
                  f"{fm['n_train']:,} | {fm['n_test']:,} | {fm['n_games_test']} | "
                  f"{fm['n_dates_test']} | {fm['gid_overlap']} | {fm['date_overlap']} | "
                  f"{fm['R_eff']:.1f} |")
    md.append('\nZero gid/date overlap asserted in code; Nov 28-29 excluded from all '
              'fitting and evaluation.\n')

    md.append('## 4. Fitted model diagnostics (train-fold only)\n')
    md.append('| Fold | sigma_R | blowout p15 train/test (obs) | MoG s_early/s_normal | '
              'MoG w_early test | survival mean min test (obs<16) | ZINB alpha / mean pi | '
              'blend coef M1/M2 |')
    md.append('|---|---:|---|---:|---:|---|---:|---|')
    for f, d in r['fold_diagnostics'].items():
        bl = d['blowout']
        mo = d['mog']
        su = d['survival']
        zi = d['zinb']
        bn = d['blend']
        md.append(f"| {f} | {d['sigma_R']:.3f} | "
                  f"{bl['train_mean_pblow15']:.3f}/{bl['test_mean_pblow15']:.3f} "
                  f"({bl['test_obs_blowout15']:.3f}) | "
                  f"{mo['s_early']:.2f}/{mo['s_normal']:.2f} | "
                  f"{mo['gate_mean_w_early_test']:.3f} | "
                  f"{su['test_mean_pmf_minutes']:.2f} ({su['test_obs_lt16']:.3f}) | "
                  f"{zi['alpha']:.3f} / {zi['test_mean_pi']:.3f} | "
                  f"{bn['coef_m1']:.3f}/{bn['coef_m2']:.3f} |")
    md.append('')

    md.append('## 5. OOS metrics (pooled and key slices)\n')
    md.append('| Fold | Group | Model | n | Event rate | Mean p | Brier | Log-loss | ECE |')
    md.append('|---|---|---|---:|---:|---:|---:|---:|---:|')
    for f, fm in r['fold_metrics'].items():
        for gname in ['pooled', 'blowout12', 'blowout15', 'tail_low', 'tail_high',
                      'alt_wing']:
            gm = fm['models'].get(gname)
            if not gm:
                continue
            for mn in MODEL_NAMES:
                if mn not in gm:
                    continue
                x = gm[mn]
                md.append(f"| {f} | {gname} | {mn} | {x['n']:,} | "
                          f"{x['event_rate']:.4f} | {x['mean_p']:.4f} | "
                          f"{x['brier']:.4f} | {x['log_loss']:.4f} | {x['ece']:.4f} |")
    md.append('\nTail bins are defined by M0 probability (low: p<0.25, high: p>0.75); '
              'alt_wing: |line - mean_stat| >= 3.0. Per-stat and close6 slices are in '
              'the JSON `fold_metrics`.\n')

    md.append('## 6. Primary gate tests: M1/M2/M3 vs M0 (improvement > 0 = model better; negative = model worse)\n')
    md.append('| Fold | Model | Group | Metric | Cluster | Improvement | 95% CI | '
              'p | BH q | Holm p |')
    md.append('|---|---|---|---|---|---:|---|---:|---:|---:|')
    for t in r['primary_score_tests']:
        if t['group'] not in ('pooled', 'blowout12', 'blowout15', 'tail_low',
                              'tail_high', 'alt_wing'):
            continue
        md.append(f"| {t['fold']} | {t['model']} | {t['group']} | {t['metric']} | "
                  f"{t['cluster']} | {t['estimate']:+.5f} | {_fmt_ci(t['ci95'])} | "
                  f"{t['p']:.4f} | {t['bh_q_family']:.4f} | {t['holm_p_family']:.4f} |")
    md.append('')

    md.append('## 7. Gate verdict\n')
    gv = r['gate_verdicts']
    md.append(f"- **EDGE:** passed={gv['EDGE']['passed']}, executable="
              f"{gv['EDGE']['executable']}. {gv['EDGE']['scope']}")
    md.append(f"- **DEPLOYABLE FIX:** passed={gv['DEPLOYABLE_FIX']['passed']}, "
              f"best_model={r['best_model']}, passing_models={r['passing_models']}. "
              f"Criteria: {gv['DEPLOYABLE_FIX']['criteria']}")
    for mn in ['M1', 'M2', 'M3']:
        det = gv['DEPLOYABLE_FIX']['detail'][mn]
        md.append(f"  - {mn}: pass_both_folds={det['pass_both_folds']}, "
                  f"same_group_both_folds={det['same_group_both_folds']}, "
                  f"F1={det['by_fold']['F1']['passing_group']}, "
                  f"F2={det['by_fold']['F2']['passing_group']}")
    md.append('')
    pm1 = r['fold_metrics']
    md.append('Reading: every M1/M2/M3 vs M0 primary estimate is negative in both '
              'folds and all slices (models are significantly WORSE than FBQ-361 M0), '
              'so no DEPLOYABLE_FIX model exists. M1/M2/M3 do beat NB2_BASE on pooled '
              'Brier and log-loss in both folds (secondary family BH q<=0.05, but not '
              'Holm). M0 keeps a large edge because its two-regime NB2 + logistic '
              'residual recalibration corrects calibration broadly (pooled ECE 0.019/'
              '0.024 vs 0.026-0.059 for M1-M3). The survival hazard pmf over-predicts '
              'short remaining minutes (test mean P(R<16) 0.338/0.348 vs observed '
              '0.249/0.265), and M3 degrades the high-probability tail because its EB '
              'rate/dispersion shrinkage and blend shift probabilities upward.\n')

    md.append('## 8. Counterfactual break-even live spread vs NB2_BASE\n')
    md.append('Break-even spread = best-side gross edge over the NB2_BASE-anchored '
              'synthetic ask minus taker ceil fee (probability units). All '
              'counterfactual; EDGE=False.\n')
    md.append('| Fold | Model | Mean BE | Median BE | Frac >0 | Frac >1c | Frac >2c | '
              'Frac >3.4c |')
    md.append('|---|---|---:|---:|---:|---:|---:|---:|')
    for f, d in r['counterfactual_break_even_vs_NB2_BASE']['by_fold'].items():
        for mn in ROI_MODELS:
            x = d[mn]
            md.append(f"| {f} | {mn} | {x['mean_breakeven_spread']:+.4f} | "
                      f"{x['median_breakeven_spread']:+.4f} | {x['frac_be_gt_0']:.3f} | "
                      f"{x['frac_be_gt_1c']:.3f} | {x['frac_be_gt_2c']:.3f} | "
                      f"{x['frac_be_gt_3p4c']:.3f} |")
    md.append('')

    md.append('## 9. Counterfactual two-sided ROI (vs NB2_BASE synthetic ask)\n')
    md.append('| Fold | Model | Delta | Fee | Stress | n | Hit rate | Mean cost | ROI | '
              '95% CI (game) | p | BH q (ROI family) |')
    md.append('|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|')
    prim = [x for x in r['counterfactual_roi']['all_cells']
            if x['cluster'] == 'game' and x['spread_stress'] in (0.0, 0.02, 0.034)
            and x['delta'] == 0.06]
    for x in sorted(prim, key=lambda z: (z['fold'], z['model'], z['fee_mode'],
                                         z['spread_stress'])):
        md.append(f"| {x['fold']} | {x['model']} | {x['delta']:.2f} | "
                  f"{x['fee_mode']} | {x['spread_stress']:.3f} | {x['n_sel']:,} | "
                  f"{x['hit_rate']:.4f} | {x['mean_cost']:.4f} | {x['roi']:+.4f} | "
                  f"{_fmt_ci(x['ci95'])} | {x['p']:.4f} | {x['bh_q_family']:.4f} |")
    md.append('\nAll ROI cells (models, deltas, fee modes, stresses, clusters) are in '
              'the JSON `counterfactual_roi.all_cells`. Counterfactual only.\n')

    md.append('## 10. Multiplicity, F3 and artifacts\n')
    mult = r['multiplicity']
    md.append(f"- Multiplicity: primary gate family {mult['n_primary_gate_tests']} tests, "
              f"BH<=0.05 {mult['n_bh_primary_05']} (model better "
              f"{mult['n_bh_primary_model_better_05']}, model worse "
              f"{mult['n_bh_primary_model_worse_05']}), Holm<=0.05 "
              f"{mult['n_holm_primary_05']}, min BH q={mult['min_bh_q_primary']:.6g}, "
              f"min Holm p={mult['min_holm_p_primary']:.6g}, min raw p="
              f"{mult['min_p_primary']:.6g}. Secondary M vs NB2_BASE cells BH<=0.05 "
              f"model better: {mult['n_bh_secondary_vs_nb2_better_05']}. Full family "
              f"{mult['n_tests_total']} tests, BH<=0.05 {mult['n_bh_all_05']}, "
              f"Holm<=0.05 {mult['n_holm_all_05']}.")
    f3 = r['data_audit']['f3_dec2026']
    md.append(f"- F3 Dec-2026 zero-refit: status={f3['status']} — {f3['note']}")
    md.append(f"- Script: `research/freebuff_runs/{STUDY}.py`")
    md.append(f"- JSON: `research/freebuff_runs/{STUDY}.json`")
    md.append(f"- Report: `research/freebuff_runs/{STUDY}.md`")
    md.append('- Read-only derived inputs only; no SQLite opened; no bets/APIs/secrets/'
              'live processes; no raw prediction dumps retained; no git push.')
    (OUT / f'{STUDY}.md').write_text('\n'.join(md) + '\n')
    print('WROTE md', flush=True)


if __name__ == '__main__':
    res = run()
    print('SUMMARY', json.dumps(_sanitize(dict(
        verdict=res['verdict'], edge=res['edge_certified'],
        deployable=res['deployable_fix'], best=res['best_model'],
        passing=res['passing_models'],
        mult=res['multiplicity'],
    )), indent=1))
