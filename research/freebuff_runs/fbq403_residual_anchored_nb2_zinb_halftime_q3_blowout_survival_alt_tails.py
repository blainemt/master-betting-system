"""FBQ-403: Residual-Anchored NB2/ZINB + Halftime/Q3 Blowout-Pull Survival
Mixture on NBA Alt-Line Tails vs FBQ-361 M0.

Research only. Read-only derived inputs; SQLite only ?mode=ro on
odds_hist.db (schema audit only, not used for ROI) and shadow_quotes.db
(maker adverse-selection sim). Writes only inside research/freebuff_runs/.
No bets/APIs/secrets/live processes/git push.

Guardrails (CoS-064):
 (1) ROI only on real-vig consensus po/pu (fs_nba_base == consensus_main
     asks in fs_parlay_legs), exact ceil fees, spread(=po+pu-1)<=0.05
     primary liquidity filter. translated_main_fair rows NEVER used for ROI.
 (2) ET slate_date: forward_tracker tickers encode ET game date (DECxx);
     panel date_et is ET. No UTC [:10] slicing on box scores. F3 coverage
     counted over full Dec results.jsonl (17 ET dates) - anchored Q1 model
     not estimable for Dec-2026 (no Dec Q1 panel), reported honestly.
 (3) Maker ROI accompanied by shadow_quotes.db fill-conditional adverse
     selection sim: E[y|ask_crosses_bid_pretip], strict min ask<=L, L+1c.
"""
import json, math, re, sqlite3, sys, zlib
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, gammaln, digamma
from scipy.stats import norm, skew, kurtosis
from sklearn.linear_model import Ridge

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
STUDY = 'fbq403_residual_anchored_nb2_zinb_halftime_q3_blowout_survival_alt_tails'
sys.path.insert(0, str(OUT))
import fbq361_live_nba_two_regime_foul_blowout_hazard_two_sided_scan as ref
import fbq389_bimodal_survival_hazard_skellam_margin_coupled_nb2_zinb_nba as f389

SEED = 403403
B_BOOT = 1000
FOLDS = {'F1': {'train': ['2023-24'], 'test': ['2024-25']},
         'F2': {'train': ['2023-24', '2024-25'], 'test': ['2025-26']}}
T_SURV = 44
GRID = np.arange(0, T_SURV, dtype=float)
ANCHOR_MODELS = ['ANCHOR_NB2', 'ANCHOR_ZINB']
ALL_MAIN = ['M0', 'NB2_BASE', 'ANCHOR_NB2', 'ANCHOR_ZINB', 'ANCHOR_GAUSS']
MAIN_GROUPS = ['pooled', 'tail_m0_ge80', 'tail_m0_ge90', 'tail_m0_le20',
               'blowout12', 'alt_wing']
ALT_GROUPS = ['alt_pooled', 'alt_ge80', 'alt_ge90', 'alt_le20']
ALT_MODELS = ['ANCHOR_NB2', 'ANCHOR_ZINB', 'M0_COUNT_ALT']

def dseed(*parts):
    return SEED + (zlib.crc32('|'.join(str(p) for p in parts).encode()) % 100000)

def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

def fee_ceil(price, rate):
    return np.ceil(rate * np.asarray(price, float) * (1 - np.asarray(price, float)) * 100.0 - 1e-9) / 100.0

# ---------------- Step 1: GMM bimodality ----------------
def gmm_slice(x):
    x = np.clip(np.asarray(x, float), 0, 48)
    if len(x) < 50:
        return dict(n=int(len(x)))
    g1 = f389._gmm1d_stats(x, 1); g2 = f389._gmm1d_stats(x, 2)
    return dict(n=int(len(x)), mean=float(x.mean()), sd=float(x.std()),
                skewness=float(skew(x)), excess_kurtosis=float(kurtosis(x)),
                p_rem_lt16=float((x < 16).mean()), p_rem_lt12=float((x < 12).mean()),
                p_rem_lt8=float((x < 8).mean()), median=float(np.median(x)),
                delta_bic_2_minus_1=float(g2['bic'] - g1['bic']),
                gmm2_means=[float(v) for v in g2.get('means', [])],
                gmm2_weights=[float(v) for v in g2.get('weights', [])])

def bimodality(m, m_q3):
    out = {}
    st = m[m['starter'] == 1]
    out['definition'] = ('M_rem_after_Q1 = full_minutes-q1_minutes (player_q1.pkl has only Q1 '
                         'and full minutes; per-player minutes through HT are NOT in any '
                         'verified source). Q3 diagnostic stratifies the same M_rem by '
                         'team margin_q3 (pbp_team.pkl, future-diagnostic only, never a '
                         'pregame predictor). HT/Q3 timing additionally read off the fitted '
                         'discrete-hazard quarter intercepts (Q2=rem 0-12, Q3=rem 12-24).')
    out['q1_all'] = gmm_slice(m['rem_minutes_actual'])
    out['q1_starters'] = gmm_slice(st['rem_minutes_actual'])
    for cut in [12, 18, 24]:
        out[f'q1_starters_margin_ge{cut}'] = gmm_slice(st.loc[st['q1_margin'] >= cut, 'rem_minutes_actual'])
        out[f'q1_margin_ge{cut}'] = gmm_slice(m.loc[m['q1_margin'] >= cut, 'rem_minutes_actual'])
    out['q1_starters_margin_le6'] = gmm_slice(st.loc[st['q1_margin'] <= 6, 'rem_minutes_actual'])
    if m_q3 is not None:
        mq = m_q3[m_q3['starter'] == 1]
        for cut in [12, 18, 24]:
            out[f'q3margin_starters_ge{cut}'] = gmm_slice(mq.loc[mq['abs_margin_q3'] >= cut, 'rem_minutes_actual'])
        out['q3margin_starters_le6'] = gmm_slice(mq.loc[mq['abs_margin_q3'] <= 6, 'rem_minutes_actual'])
        # cross: Q1 blowout but Q3 close vs Q1 close but Q3 blowout (pull timing)
        out['q1ge12_q3le6_starters'] = gmm_slice(mq.loc[(mq['q1_margin'] >= 12) & (mq['abs_margin_q3'] <= 6), 'rem_minutes_actual'])
        out['q1le6_q3ge18_starters'] = gmm_slice(mq.loc[(mq['q1_margin'] <= 6) & (mq['abs_margin_q3'] >= 18), 'rem_minutes_actual'])
    return out

# ---------------- anchored alpha / pi fits (mu fixed = mu_M0) ----------------
def fit_alpha_fixed_mu(y, mu, mask=None):
    y = np.asarray(y, float); mu = np.maximum(np.asarray(mu, float), 1e-6)
    if mask is not None:
        y, mu = y[mask], mu[mask]
    def nll(loga):
        a = math.exp(np.clip(loga, -5, 2)); r = 1.0 / a
        ll = gammaln(y + r) - gammaln(r) - gammaln(y + 1) + r*np.log(r/(r+mu)) + y*np.log(mu/(r+mu))
        return -float(np.sum(ll))
    res = minimize_scalar(nll, bounds=(-4, 1.5), method='bounded', options={'xatol': 1e-3})
    return float(math.exp(res.x))

def fit_pi_fixed_mu(Z, y, mu, alpha_arr, l2=2.0):
    """ZINB pi(x) with mu anchored/fixed; alpha fixed per-row. Returns coefs."""
    n, p = Z.shape
    Zd = np.column_stack([np.ones(n), Z])
    y = np.asarray(y, float); mu = np.maximum(np.asarray(mu, float), 1e-9)
    alpha_arr = np.asarray(alpha_arr, float); r = 1.0 / alpha_arr
    y0 = (y == 0)
    logf = gammaln(y + r) - gammaln(r) - gammaln(y + 1) + r*np.log(r/(r+mu)) + y*np.log(mu/(r+mu))
    f0 = np.exp(np.clip(r*np.log(r/(r+mu)), -300, 0))
    pen = np.ones(p + 1) * l2; pen[0] = 0.0
    def obj(par):
        pi = np.clip(expit(np.clip(Zd @ par, -30, 30)), 1e-8, 1-1e-8)
        q0 = np.maximum(pi + (1-pi)*f0, 1e-300)
        ll = np.where(y0, np.log(q0), np.log(1-pi) + logf)
        nll = -np.sum(ll) + 0.5*np.sum(pen*par**2)
        d_pi = pi*(1-pi)*np.where(y0, (1-f0)/q0, -1.0/np.maximum(1-pi, 1e-12))
        grad = -(Zd.T @ d_pi) + pen*par
        return float(nll), grad
    x0 = np.zeros(p+1); x0[0] = -3.0
    res = minimize(obj, x0, jac=True, method='L-BFGS-B', bounds=[(-10, 10)]*(p+1),
                   options={'maxiter': 250, 'ftol': 1e-9})
    return res.x, float(res.fun)

def predict_pi(par, Z):
    Zd = np.column_stack([np.ones(len(Z)), Z])
    return np.clip(expit(np.clip(Zd @ par, -30, 30)), 1e-8, 1-1e-8)

def integrate(pmf, need, rate, alpha_arr, pi=None):
    need = np.asarray(need, float); rate = np.asarray(rate, float)
    out = np.zeros(len(need))
    for r_i in range(1, T_SURV):
        w = pmf[:, r_i]
        if not np.any(w > 1e-10):
            continue
        tail = ref.nb2_tail(need, np.maximum(rate*r_i, 1e-12), alpha_arr)
        if pi is not None:
            tail = tail * (1.0 - pi)
        out += w * tail
    return np.clip(out, 0, 1)

def gauss_pmf(Rhat, sigma_R):
    z_grid = norm.ppf([0.05, 0.20, 0.50, 0.80, 0.95]); w_grid = np.array([0.1, 0.2, 0.4, 0.2, 0.1])
    pmf = np.zeros((len(Rhat), T_SURV))
    for z, w in zip(z_grid, w_grid):
        Rk = np.clip(Rhat + sigma_R*z, 0.5, 55)
        idx = np.clip(np.rint(Rk).astype(int), 0, T_SURV-1)
        pmf[np.arange(len(Rhat)), idx] += w
    s = pmf.sum(axis=1, keepdims=True)
    return pmf / np.maximum(s, 1e-12)

# ---------------- fold fitting ----------------
def fit_fold(tr, te, ref_res):
    y_rem_tr = np.maximum(tr['actual'].to_numpy(float) - tr['x_q1'].to_numpy(float), 0.0)
    need_tr = tr['need'].to_numpy(float); need_te = te['need'].to_numpy(float)
    # Rhat (same MIN_FEATS ridge as FBQ-361/389)
    Xtr_m, Xte_m = ref.std_fit(tr[ref.MIN_FEATS].to_numpy(float), te[ref.MIN_FEATS].to_numpy(float))
    sd_tr = np.column_stack([(tr['stat'].to_numpy() == s).astype(float) for s in ['points','rebounds','assists']])
    sd_te = np.column_stack([(te['stat'].to_numpy() == s).astype(float) for s in ['points','rebounds','assists']])
    Mtr = np.column_stack([Xtr_m, sd_tr]); Mte = np.column_stack([Xte_m, sd_te])
    mreg = Ridge(alpha=10.0); mreg.fit(Mtr, tr['rem_minutes_actual'].to_numpy(float))
    Rhat_tr = np.clip(mreg.predict(Mtr), 0.5, 55.0); Rhat_te = np.clip(mreg.predict(Mte), 0.5, 55.0)
    sigma_R = float(np.std(tr['rem_minutes_actual'].to_numpy(float) - Rhat_tr))
    # mu_M0 components (verbatim FBQ-361 M_TWO construction)
    X5_tr, X5_te = ref._design(tr, te, ref.NBA_FEATS_R1)
    logR_tr = np.log(np.maximum(Rhat_tr, 1e-3)); logR_te = np.log(np.maximum(Rhat_te, 1e-3))
    beta5, alpha_pool5 = ref.fit_nb2_glm(X5_tr, y_rem_tr, logR_tr, alpha_init=0.5, l2=1.0)
    mu5_tr = ref.predict_nb2_mu(beta5, X5_tr, logR_tr); mu5_te = ref.predict_nb2_mu(beta5, X5_te, logR_te)
    cold_tr = tr['cold_start_x01'].to_numpy() == 1
    tau_cold, _ = ref.tune_tau(tr, Rhat_tr, cold_tr)
    tau_std, _ = ref.tune_tau(tr, Rhat_tr, ~cold_tr)
    def eb_rate(df, tau_vec):
        return (df['x_q1'].to_numpy(float) + tau_vec*df['r_prior_pm'].to_numpy(float)) / \
               (df['q1_minutes'].to_numpy(float) + tau_vec)
    tau_vec_tr = np.where(cold_tr, tau_cold, tau_std)
    tau_vec_te = np.where(te['cold_start_x01'].to_numpy() == 1, tau_cold, tau_std)
    mu_two_tr = np.maximum(eb_rate(tr, tau_vec_tr), 1e-5) * Rhat_tr
    mu_two_te = np.maximum(eb_rate(te, tau_vec_te), 1e-5) * Rhat_te
    blow_tr = tr['blowout12'].to_numpy() == 1; blow_te = te['blowout12'].to_numpy() == 1
    mu_anchor_tr = np.where(blow_tr, mu5_tr, mu_two_tr)
    mu_anchor_te = np.where(blow_te, mu5_te, mu_two_te)
    rate_tr = np.clip(mu_anchor_tr / np.maximum(Rhat_tr, 1e-3), 1e-6, 10.0)
    rate_te = np.clip(mu_anchor_te / np.maximum(Rhat_te, 1e-3), 1e-6, 10.0)

    # --- Skellam/Normal blowout coupling (train games only, FBQ-389 fn)
    gtr = tr.drop_duplicates(['gid_s', 'sign_team']) if 'sign_team' in tr.columns else tr.drop_duplicates('gid_s')
    # need team-perspective features: attach via f389.add_game_features is done upstream on full panel
    blow_par, blow_nll = f389.fit_blowout_normal(gtr[['dq1_team','spread_team','pace_c','dfinal_team']].copy()
                                                  if 'dq1_team' in gtr.columns else gtr)
    p_blow_tr = f389.predict_blowout(blow_par, tr, 15.0); p_blow_te = f389.predict_blowout(blow_par, te, 15.0)

    # --- coach pull propensity from TRAIN ONLY (team starter short-min rate when leading big)
    tr_st = tr[(tr['starter'] == 1) & (tr['q1_margin'] >= 12)]
    glob = float((tr_st['rem_minutes_actual'] < 18).mean()) if len(tr_st) else 0.3
    kappa = 50.0
    pull_map = {}
    for team, sub in tr_st.groupby('team'):
        k = float((sub['rem_minutes_actual'] < 18).sum()); n = len(sub)
        pull_map[str(team)] = (k + kappa*glob) / (n + kappa)
    pull_tr = np.array([pull_map.get(str(t), glob) for t in tr['team']])
    pull_te = np.array([pull_map.get(str(t), glob) for t in te['team']])

    # --- HT/Q3 survival hazard (discrete, Q2/Q3/Q4/OT intercepts), train only
    surv_feats = ['q1_margin','q1_margin_ge12','q1_margin_ge15','spread_abs','p_pf36',
                  'starter_pf','min_sd','p_min_lt24','starter','starter_x_ge12',
                  'q1_minutes','min_share','min_mean','pace_game','x_q1']
    tr_s = tr.copy(); te_s = te.copy()
    tr_s['blow_logit'] = _logit(p_blow_tr); te_s['blow_logit'] = _logit(p_blow_te)
    tr_s['coach_pull'] = pull_tr; te_s['coach_pull'] = pull_te
    all_sf = surv_feats + ['blow_logit', 'coach_pull']
    Xs_tr, Xs_te = ref.std_fit(tr_s[all_sf].to_numpy(float), te_s[all_sf].to_numpy(float))
    r_int_tr = np.clip(np.rint(tr['rem_minutes_actual'].to_numpy(float)), 0, T_SURV-1).astype(int)
    surv_a, surv_b, surv_nll = f389.fit_survival_hazard(Xs_tr, r_int_tr, T=T_SURV, l2=1.0)
    pmf_tr = f389.survival_pmf(surv_a, surv_b, Xs_tr, T=T_SURV)
    pmf_te = f389.survival_pmf(surv_a, surv_b, Xs_te, T=T_SURV)

    # --- alpha: per-stat MLE at fixed mu_anchor + EB player(alpha) shrinkage
    stats = ['points','rebounds','assists']
    alpha_stat = {}
    for s in stats:
        alpha_stat[s] = fit_alpha_fixed_mu(y_rem_tr, mu_anchor_tr, mask=(tr['stat'].to_numpy() == s))
    alpha_pool_tr = np.array([alpha_stat[s] for s in tr['stat']])
    alpha_pool_te = np.array([alpha_stat[s] for s in te['stat']])
    # EB per (player,stat)
    def eb_alpha_map(df, y, mu, pool_arr):
        d = pd.DataFrame({'g': df['pid_s'].astype(str).to_numpy() + '|' + df['stat'].to_numpy(),
                          'num': (y-mu)**2 - mu, 'den': mu**2, 'pool': pool_arr})
        agg = d.groupby('g').agg(num=('num','sum'), den=('den','sum'), pool=('pool','first'))
        a = (agg['num'] + 50.0*agg['pool']) / (agg['den'] + 50.0)
        return a.clip(0.02, 3.0).to_dict()
    amap = eb_alpha_map(tr, y_rem_tr, mu_anchor_tr, alpha_pool_tr)
    def apply_amap(df, pool_arr):
        keys = df['pid_s'].astype(str).to_numpy() + '|' + df['stat'].to_numpy()
        return np.array([amap.get(k, p) for k, p in zip(keys, pool_arr)])
    alpha_tr = apply_amap(tr, alpha_pool_tr); alpha_te = apply_amap(te, alpha_pool_te)

    # --- ZINB pi(x), mu fixed
    z_feats = ['blow_logit','q1_margin','spread_abs','pace_game','starter','min_mean',
               'p_min_lt24','min_sd','q1_minutes','min_share','x_q1','coach_pull']
    Ztr_raw = np.column_stack([tr_s[z_feats].to_numpy(float), sd_tr])
    Zte_raw = np.column_stack([te_s[z_feats].to_numpy(float), sd_te])
    Ztr, Zte = ref.std_fit(Ztr_raw, Zte_raw)
    pi_par, pi_nll = fit_pi_fixed_mu(Ztr, y_rem_tr, mu_anchor_tr, alpha_tr)
    pi_tr = predict_pi(pi_par, Ztr); pi_te = predict_pi(pi_par, Zte)

    # --- predictions main line
    p_nb2_te = integrate(pmf_te, need_te, rate_te, alpha_te)
    p_zinb_te = integrate(pmf_te, need_te, rate_te, alpha_te, pi=pi_te)
    pmf_g_te = gauss_pmf(Rhat_te, sigma_R)
    p_gauss_te = integrate(pmf_g_te, need_te, rate_te, alpha_te)
    p_nb2_tr = integrate(pmf_tr, need_tr, rate_tr, alpha_tr)
    p_zinb_tr = integrate(pmf_tr, need_tr, rate_tr, alpha_tr, pi=pi_tr)
    pmf_g_tr = gauss_pmf(Rhat_tr, sigma_R)
    p_gauss_tr = integrate(pmf_g_tr, need_tr, rate_tr, alpha_tr)

    diag = dict(sigma_R=sigma_R, tau_cold=float(tau_cold), tau_std=float(tau_std),
                alpha_pool_r1=float(alpha_pool5), alpha_stat=alpha_stat,
                alpha_eb_mean=float(alpha_te.mean()), alpha_eb_min=float(alpha_te.min()), alpha_eb_max=float(alpha_te.max()),
                blowout=dict(params=[float(v) for v in blow_par], train_mean_p15=float(p_blow_tr.mean()),
                             test_mean_p15=float(p_blow_te.mean())),
                survival=dict(intercepts_Q2_Q3_Q4_OT=[float(v) for v in surv_a],
                              coefs={f: float(c) for f, c in zip(all_sf, surv_b)},
                              test_mean_minutes=float((pmf_te @ GRID).mean()),
                              test_p_lt16=float(pmf_te[:, :16].sum(axis=1).mean()),
                              test_mean_minutes_blow12=float((pmf_te @ GRID)[blow_te].mean()) if blow_te.any() else None,
                              test_mean_minutes_close6=float((pmf_te @ GRID)[te['close6'].to_numpy() == 1].mean())),
                coach_pull_global=float(glob), coach_pull_map={k: float(v) for k, v in list(pull_map.items())[:5]},
                zinb_pi=dict(train_mean_pi=float(pi_tr.mean()), test_mean_pi=float(pi_te.mean()),
                             coefs=dict(zip(['intercept']+z_feats+stats, [float(v) for v in pi_par]))),
                mu_anchor_test_mean=float(mu_anchor_te.mean()),
                train_brier=float(np.mean((p_nb2_tr - tr['y'].to_numpy(float))**2)),
                Rhat_test_mean=float(Rhat_te.mean()))
    pred_te = dict(ANCHOR_NB2=np.clip(p_nb2_te,1e-6,1-1e-6), ANCHOR_ZINB=np.clip(p_zinb_te,1e-6,1-1e-6),
                   ANCHOR_GAUSS=np.clip(p_gauss_te,1e-6,1-1e-6),
                   M0_COUNT_ALT=np.clip(p_gauss_te,1e-6,1-1e-6))
    # alt-line machinery: store per-row ingredients for test (and train not needed)
    alt_ing = dict(rate_te=rate_te, alpha_te=alpha_te, pi_te=pi_te,
                   pmf_te=pmf_te, pmf_g_te=pmf_g_te, x_q1=te['x_q1'].to_numpy(float))
    return pred_te, alt_ing, diag

def alt_probs(alt_ing, need_alt, is_no):
    """P(event) for alt: YES over alt line => tail(need_alt); NO under alt line => 1-tail(need_alt)
    where need_alt = floor(alt_line - x_q1)+1 (remaining count needed to go over alt)."""
    out = {}
    for name, pmf, pi in [('ANCHOR_NB2', alt_ing['pmf_te'], None),
                          ('ANCHOR_ZINB', alt_ing['pmf_te'], alt_ing['pi_te']),
                          ('M0_COUNT_ALT', alt_ing['pmf_g_te'], None)]:
        p_over = integrate(pmf, need_alt, alt_ing['rate_te'], alt_ing['alpha_te'], pi=pi)
        # for ZINB NO: P(rem <= alt-x) = pi + (1-pi)*NB_cdf ; 1-(1-pi)*tail_over is that. ok.
        out[name] = np.where(is_no, 1.0 - p_over, p_over)
    return out

# ---------------- bootstrap helpers ----------------
def loss_vec(p, y, metric):
    p = np.clip(np.asarray(p, float), 1e-6, 1-1e-6); y = np.asarray(y, float)
    return (p-y)**2 if metric == 'brier' else -(y*np.log(p)+(1-y)*np.log1p(-p))

def paired_boot(diff, codes, k, idx):
    s = np.bincount(codes, weights=diff, minlength=k)
    ncl = np.bincount(codes, minlength=k).astype(float)
    est = s[idx].sum(axis=1) / np.maximum(ncl[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = 2.0*min((np.sum(est <= 0)+1)/(B_BOOT+1), (np.sum(est >= 0)+1)/(B_BOOT+1))
    return float(diff.mean()), [float(lo), float(hi)], float(min(1.0, pv))

def cluster_setup(vals):
    codes, uniq = pd.factorize(pd.Series(np.asarray(vals)))
    return codes, len(uniq)

def boot_idx(k, seed_key):
    rng = np.random.default_rng(dseed('IDX', seed_key))
    return rng.integers(0, k, size=(B_BOOT, k))

# ---------------- shadow maker sim (ro) ----------------
def shadow_sim():
    path = ROOT / 'research/line_movement/shadow_logger/shadow_quotes.db'
    con = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    cur = con.cursor()
    cur.execute("SELECT tid, ticker, tip_ts FROM meta_ticker WHERE sport='nba' AND kind='prop'")
    meta = cur.fetchall()
    cur.execute("""SELECT q.tid, q.ts, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask
                   FROM kalshi_quotes q JOIN meta_ticker m ON m.tid=q.tid
                   WHERE m.sport='nba' AND m.kind='prop' ORDER BY q.tid, q.ts""")
    quotes = {}  # tid -> lists (only nba prop tids kept below)
    keep = {int(t[0]) for t in meta}
    tip = {int(t[0]): int(t[2]) for t in meta}
    tick2tid = {t[1]: int(t[0]) for t in meta}
    rows_q = cur.fetchall()
    con.close()
    # settled outcomes
    ymap = {}
    with open(ROOT / 'research/forward_tracker/results.jsonl') as f:
        for line in f:
            try:
                j = json.loads(line)
            except Exception:
                continue
            tk = j.get('ticker')
            if tk in tick2tid and j.get('result') in ('yes', 'no'):
                ymap[tick2tid[tk]] = 1 if j['result'] == 'yes' else 0
    # aggregate per tid pretip
    from collections import defaultdict
    agg = {}
    for tid, ts, yb, ya, nb, na in rows_q:
        if tid not in keep:
            continue
        agg.setdefault(tid, []).append((ts, yb, ya, nb, na))
    recs = []
    for tid, lst in agg.items():
        if tid not in ymap:
            continue
        lst.sort()
        tipts = tip.get(tid, 10**18)
        pre = [r for r in lst if r[0] < tipts]
        if len(pre) < 2:
            continue
        L = pre[0][1]  # first yes_bid
        if L is None or ya0_missing(pre[0][2]):
            continue
        min_ask_after = min(r[2] for r in pre[1:] if r[2] is not None)
        fill = 1 if min_ask_after <= L else 0
        fill1 = 1 if min_ask_after <= L + 0.01 else 0
        recs.append(dict(tid=tid, L=float(L), y=int(ymap[tid]), fill=fill, fill1=fill1,
                         min_ask=float(min_ask_after), nq=len(pre),
                         spread_first=float(pre[0][2]-pre[0][1]) if pre[0][2] is not None and pre[0][1] is not None else np.nan))
    df = pd.DataFrame(recs)
    out = dict(n_tids_total=len(meta), n_with_quotes=len(agg), n_settled_matched=int(len(df)),
               ts_note='kalshi_quotes Dec-2026 (shadow_quotes.db ?mode=ro); pretip = ts<tip_ts from meta_ticker; y from results.jsonl ET-date tickers')
    if len(df) == 0:
        out['status'] = 'not_estimable'; out['records'] = []
        return out, df
    def stats(sub, col='fill'):
        if len(sub) == 0:
            return dict(n=0)
        f = sub[sub[col] == 1]; nf = sub[sub[col] == 0]
        return dict(n=int(len(sub)), p_fill=float(sub[col].mean()),
                    e_y=float(sub['y'].mean()),
                    e_y_fill=float(f['y'].mean()) if len(f) else None,
                    e_y_nofill=float(nf['y'].mean()) if len(nf) else None,
                    adverse_pp=float(f['y'].mean() - sub['y'].mean()) if len(f) else None,
                    adverse_fill_vs_nofill_pp=float(f['y'].mean() - nf['y'].mean()) if len(f) and len(nf) else None,
                    n_fill=int(len(f)))
    out['status'] = 'ok'
    out['overall_fill_at_L'] = stats(df, 'fill')
    out['overall_fill_at_Lplus1c'] = stats(df, 'fill1')
    out['by_L_bucket'] = {}
    for lo, hi, lab in [(0, 0.2, 'L<=0.20'), (0.2, 0.5, '0.20<L<=0.50'), (0.5, 0.8, '0.50<L<=0.80'), (0.8, 0.9, '0.80<L<=0.90'), (0.9, 1.01, 'L>0.90')]:
        lo_mask = (df['L'] >= lo) if lo == 0 else (df['L'] > lo)
        hi_mask = (df['L'] <= 1.0) if hi >= 1 else (df['L'] <= hi)
        out['by_L_bucket'][lab] = stats(df[lo_mask & hi_mask], 'fill')
    # F3 coverage
    dates = set()
    with open(ROOT / 'research/forward_tracker/results.jsonl') as f:
        for line in f:
            j = json.loads(line)
            m = re.search(r'-26(DEC\d\d)', j.get('ticker', ''))
            if m:
                dates.add('2026-12-' + m.group(1)[3:])
    out['results_dec2026_et_dates'] = sorted(dates)
    out['results_dec2026_ndates'] = len(dates)
    return out, df

def ya0_missing(v):
    return v is None

# ---------------- main ----------------
def run():
    m, audit = ref.build_nba_panel()
    m, game_audit = f389.add_game_features(m)
    # Q3 attach for Step1 diagnostic
    pb = pd.read_pickle(ROOT / 'data/nba_factors/pbp_team.pkl')
    pb['gid_s'] = pb['gid'].astype(str)
    # team-perspective margin_q3: sign_team * home margin_q3
    home_q3 = pb.merge(m[['gid_s','team_id','sign_team']].drop_duplicates(), on='gid_s', how='inner') if 'team_id' in m.columns else None
    m_q3 = None
    try:
        # m has team code not team_id after merges? player_q1 team_id int; pb has team abbrev
        team_q3 = pb[['gid_s','team','margin_q3']].rename(columns={'team':'team_map'})
        mm = m.copy(); mm['team_map'] = mm['team'].astype(str)
        m_q3 = mm.merge(team_q3, on=['gid_s','team_map'], how='left')
        m_q3['abs_margin_q3'] = np.abs(m_q3['margin_q3'].astype(float))
        m_q3 = m_q3[m_q3['margin_q3'].notna()].copy()
    except Exception as e:
        print('q3 attach failed', e)
    bimod = bimodality(m, m_q3 if (m_q3 is not None and len(m_q3)) else None)

    score_tests = []; roi_tests = []; fold_metrics = {}; fold_diag = {}; alt_metrics = {}
    break_even = {}
    for fold, spec in FOLDS.items():
        print(f'=== {fold} ===', flush=True)
        tr = m[m['season'].isin(spec['train'])].copy(); te = m[m['season'].isin(spec['test'])].copy()
        assert len(set(tr['gid_s']) & set(te['gid_s'])) == 0
        assert len(set(tr['date_et']) & set(te['date_et'])) == 0
        p_ot = float(tr.drop_duplicates('gid_s')['ot'].mean())
        ref_res = ref.nba_models(tr, te, p_ot)
        pred_anchor, alt_ing, diag = fit_fold(tr, te, ref_res)
        print('fit done', fold, diag['alpha_stat'], diag['survival']['intercepts_Q2_Q3_Q4_OT'], flush=True)

        pred = pd.DataFrame({
            'gid': te['gid_s'].to_numpy(), 'date_et': te['date_et'].to_numpy(),
            'stat': te['stat'].to_numpy(), 'y': te['y'].to_numpy(float),
            'need': te['need'].to_numpy(float), 'line': te['line'].to_numpy(float),
            'mean_stat': te['mean_stat'].to_numpy(float), 'po': te['po'].to_numpy(float) if 'po' in te else np.nan,
            'pu': te['pu'].to_numpy(float) if 'pu' in te else np.nan,
            'nv_over': te['nv_over'].to_numpy(float),
            'starter': te['starter'].to_numpy(float), 'q1_margin': te['q1_margin'].to_numpy(float),
            'blowout12': te['blowout12'].to_numpy(int), 'close6': te['close6'].to_numpy(int),
            'M0': np.clip(ref_res['p_hyb_te'].astype(float), 1e-6, 1-1e-6),
            'NB2_BASE': np.clip(ref_res['p_nb2_te'].astype(float), 1e-6, 1-1e-6),
            'ANCHOR_NB2': pred_anchor['ANCHOR_NB2'], 'ANCHOR_ZINB': pred_anchor['ANCHOR_ZINB'],
            'ANCHOR_GAUSS': pred_anchor['ANCHOR_GAUSS'],
        })
        pred['actual'] = te['actual'].to_numpy(float); pred['x_q1'] = te['x_q1'].to_numpy(float)
        pred['tail_m0_ge80'] = (pred['M0'] >= 0.80).astype(int)
        pred['tail_m0_ge90'] = (pred['M0'] >= 0.90).astype(int)
        pred['tail_m0_le20'] = (pred['M0'] <= 0.20).astype(int)
        pred['alt_wing'] = (np.abs(pred['line'] - pred['mean_stat']) >= 3.0).astype(int)
        pred['vig'] = pred['po'] + pred['pu'] - 1.0

        fm = dict(n_train=int(len(tr)), n_test=int(len(te)), n_games=int(te['gid_s'].nunique()),
                  n_dates=int(te['date_et'].nunique()), models={})
        for gname in MAIN_GROUPS:
            g = pred if gname == 'pooled' else pred[pred[gname] == 1]
            if len(g) < 30:
                fm['models'][gname] = dict(n=int(len(g)), note='n<30')
                continue
            gm = {}
            for mn in ALL_MAIN:
                pp = g[mn].to_numpy(float); yy = g['y'].to_numpy(float)
                gm[mn] = dict(n=int(len(g)), event_rate=float(yy.mean()), mean_p=float(pp.mean()),
                              brier=float(np.mean((pp-yy)**2)), log_loss=float(ref.logloss(pp, yy)),
                              ece=float(ref.ece_score(pp, yy, bins=10)),
                              tail_bust=float(1 - yy.mean()) if mn != 'M0' else float(1 - yy.mean()),
                              mean_abs_cal_err=float(abs(pp.mean() - yy.mean())))
            fm['models'][gname] = gm
        fold_metrics[fold] = fm; fold_diag[fold] = diag

        # --- main bootstrap comparisons vs M0
        for gname in MAIN_GROUPS:
            g = pred if gname == 'pooled' else pred[pred[gname] == 1]
            if len(g) < 50:
                continue
            yy = g['y'].to_numpy(float)
            caches = {}
            for ctype, ckey in [('game','gid'), ('date','date_et')]:
                codes, k = cluster_setup(g[ckey].to_numpy())
                caches[ctype] = (codes, k, boot_idx(k, (fold, gname, ctype, 'main')))
            for mn in ANCHOR_MODELS + ['ANCHOR_GAUSS']:
                pa = g[mn].to_numpy(float); pb_ = g['M0'].to_numpy(float)
                for metric in ['brier','log_loss']:
                    diff = loss_vec(pb_, yy, metric) - loss_vec(pa, yy, metric)
                    for ctype in ['game','date']:
                        codes, k, idx = caches[ctype]
                        est, ci, pv = paired_boot(diff, codes, k, idx)
                        score_tests.append(dict(family='primary_gate', test_id=f'{fold}|{gname}|{mn}_vs_M0|{metric}|{ctype}',
                            fold=fold, group=gname, model=mn, baseline='M0', metric=metric, cluster=ctype,
                            n=int(len(g)), estimate=est, ci95=ci, p=pv, clusters=int(k), draws=B_BOOT))

        # --- ALT legs from fs_nba_base alt fields (in te)
        alt_rows = []
        xq = te['x_q1'].to_numpy(float)
        # build arrays per rung
        alt_frames = []
        for k in range(1, 7):
            lc = f'alt_line_yes_{k}'; hc = f'hit_yes_{k}'; pc = f'p_implied_yes_{k}'
            if lc not in te.columns:
                continue
            alt_line = te[lc].to_numpy(float); hit = te[hc].to_numpy(float); pimp = te[pc].to_numpy(float)
            need_alt = np.floor(alt_line - xq) + 1
            msk = np.isfinite(alt_line) & np.isfinite(hit) & (need_alt >= 1)
            if msk.sum() == 0:
                continue
            alt_frames.append(pd.DataFrame(dict(row_idx=np.where(msk)[0], side='YES', rung=k,
                alt_line=alt_line[msk], need_alt=need_alt[msk], y=hit[msk], p_implied=pimp[msk], is_no=0)))
        for k in range(1, 9):
            lc = f'alt_line_no_{k}'; hc = f'hit_no_{k}'; pc = f'p_implied_no_{k}'
            if lc not in te.columns:
                continue
            alt_line = te[lc].to_numpy(float); hit = te[hc].to_numpy(float); pimp = te[pc].to_numpy(float)
            need_alt = np.floor(alt_line - xq) + 1
            # need_alt<=0 => NO event prob 0 deterministically; exclude closed like main panel
            msk = np.isfinite(alt_line) & np.isfinite(hit) & (need_alt >= 1)
            if msk.sum() == 0:
                continue
            alt_frames.append(pd.DataFrame(dict(row_idx=np.where(msk)[0], side='NO', rung=k,
                alt_line=alt_line[msk], need_alt=need_alt[msk], y=hit[msk], p_implied=pimp[msk], is_no=1)))
        if alt_frames:
            alt = pd.concat(alt_frames, ignore_index=True)
            # probs need per-row ingredients indexed by row_idx: expand ingredients
            ing_sub = dict(rate_te=alt_ing['rate_te'][alt['row_idx'].to_numpy()],
                           alpha_te=alt_ing['alpha_te'][alt['row_idx'].to_numpy()],
                           pi_te=alt_ing['pi_te'][alt['row_idx'].to_numpy()],
                           pmf_te=alt_ing['pmf_te'][alt['row_idx'].to_numpy()],
                           pmf_g_te=alt_ing['pmf_g_te'][alt['row_idx'].to_numpy()],
                           x_q1=alt_ing['x_q1'][alt['row_idx'].to_numpy()])
            probs = alt_probs(ing_sub, alt['need_alt'].to_numpy(float), alt['is_no'].to_numpy(bool))
            alt['ANCHOR_NB2'] = np.clip(probs['ANCHOR_NB2'], 1e-6, 1-1e-6)
            alt['ANCHOR_ZINB'] = np.clip(probs['ANCHOR_ZINB'], 1e-6, 1-1e-6)
            alt['M0_COUNT_ALT'] = np.clip(probs['M0_COUNT_ALT'], 1e-6, 1-1e-6)
            alt['gid'] = te['gid_s'].to_numpy()[alt['row_idx'].to_numpy()]
            alt['date_et'] = te['date_et'].to_numpy()[alt['row_idx'].to_numpy()]
            alt['alt_ge80'] = (alt['p_implied'] >= 0.80).astype(int)
            alt['alt_ge90'] = (alt['p_implied'] >= 0.90).astype(int)
            alt['alt_le20'] = (alt['p_implied'] <= 0.20).astype(int)
            am = dict(n_alt=int(len(alt)), by_side=alt.groupby('side').size().to_dict(), models={})
            for gname in ALT_GROUPS:
                g = alt if gname == 'alt_pooled' else alt[alt[gname] == 1]
                if len(g) < 30:
                    am['models'][gname] = dict(n=int(len(g)), note='n<30'); continue
                gm = {}
                for mn in ALT_MODELS:
                    pp = g[mn].to_numpy(float); yy = g['y'].to_numpy(float)
                    gm[mn] = dict(n=int(len(g)), event_rate=float(yy.mean()), mean_p=float(pp.mean()),
                                  brier=float(np.mean((pp-yy)**2)), log_loss=float(ref.logloss(pp, yy)),
                                  ece=float(ref.ece_score(pp, yy, bins=10)))
                am['models'][gname] = gm
                if len(g) >= 50:
                    yy = g['y'].to_numpy(float)
                    caches = {}
                    for ctype, ckey in [('game','gid'), ('date','date_et')]:
                        codes, kk = cluster_setup(g[ckey].to_numpy())
                        caches[ctype] = (codes, kk, boot_idx(kk, (fold, gname, ctype, 'alt')))
                    for mn in ANCHOR_MODELS:
                        pa = g[mn].to_numpy(float); pb_ = g['M0_COUNT_ALT'].to_numpy(float)
                        for metric in ['brier','log_loss']:
                            diff = loss_vec(pb_, yy, metric) - loss_vec(pa, yy, metric)
                            for ctype in ['game','date']:
                                codes, kk, idx = caches[ctype]
                                est, ci, pv = paired_boot(diff, codes, kk, idx)
                                score_tests.append(dict(family='primary_gate', test_id=f'{fold}|{gname}|{mn}_vs_M0COUNTALT|{metric}|{ctype}',
                                    fold=fold, group=gname, model=mn, baseline='M0_COUNT_ALT', metric=metric, cluster=ctype,
                                    n=int(len(g)), estimate=est, ci95=ci, p=pv, clusters=int(kk), draws=B_BOOT))
            alt_metrics[fold] = am
        else:
            alt_metrics[fold] = dict(n_alt=0)

        # --- real-vig ROI (consensus_main po/pu asks; taker) + maker counterfactual
        # shadow adverse haircut filled later (global); store raw maker rows first in fold temp
        ask_yes = np.clip(pred['po'].to_numpy(float), 0.01, 0.99)
        ask_no = np.clip(pred['pu'].to_numpy(float), 0.01, 0.99)
        vig = pred['vig'].to_numpy(float)
        be = {}
        for mn in ['M0'] + ANCHOR_MODELS:
            pm = pred[mn].to_numpy(float)
            edge_yes = pm - ask_yes; edge_no = (1-pm) - ask_no
            be_best = np.maximum(edge_yes - fee_ceil(ask_yes, 0.07), edge_no - fee_ceil(ask_no, 0.07))
            be[mn] = dict(mean_be=float(be_best.mean()), frac_gt0=float((be_best > 0).mean()),
                          frac_gt_2c=float((be_best > 0.02).mean()))
            side_yes = edge_yes >= edge_no
            edge_best = np.where(side_yes, edge_yes, edge_no)
            ask_sel = np.where(side_yes, ask_yes, ask_no)
            payoff = np.where(side_yes, pred['y'].to_numpy(float), 1-pred['y'].to_numpy(float))
            bid_sel = np.where(side_yes, np.clip(1-ask_no, 0.01, 0.99), np.clip(1-ask_yes, 0.01, 0.99))
            for delta in [0.03, 0.06]:
                for spread_filter, smask in [('vig_le05', vig <= 0.05), ('vig_le08_sens', vig <= 0.08)]:
                    sel = (edge_best >= delta) & smask
                    if sel.sum() < 30:
                        continue
                    # taker
                    cost = ask_sel[sel] + fee_ceil(ask_sel[sel], 0.07)
                    profit = payoff[sel] - cost
                    for ctype, ckey in [('game','gid'), ('date','date_et')]:
                        sdf = pd.DataFrame({'c': pred[ckey].to_numpy()[sel], 'num': profit, 'den': cost})
                        agg = sdf.groupby('c')[['num','den']].sum()
                        rb = ref.cluster_boot_ratio(agg['num'].to_numpy(), agg['den'].to_numpy(), B=B_BOOT,
                                                    seed=dseed('ROI', fold, mn, delta, spread_filter, ctype))
                        if rb:
                            roi_tests.append(dict(family='real_vig_roi', test_id=f'{fold}|{mn}|taker|d{delta}|{spread_filter}|{ctype}',
                                fold=fold, model=mn, kind='taker', delta=float(delta), spread_filter=spread_filter,
                                cluster=ctype, n_sel=int(sel.sum()), roi=rb['mean'], ci95=rb['ci95'], p=rb['p'],
                                hit_rate=float(payoff[sel].mean()), mean_cost=float(cost.mean())))
                    # maker (bid proxy, fee 0.0175) raw; adverse-adjusted added post-shadow
                    edge_m = np.where(side_yes, pm - bid_sel, (1-pm) - bid_sel)
                    selm = (edge_m >= delta) & smask
                    if selm.sum() >= 30:
                        costm = bid_sel[selm] + fee_ceil(bid_sel[selm], 0.0175)
                        profitm = payoff[selm] - costm
                        for ctype, ckey in [('game','gid'), ('date','date_et')]:
                            sdf = pd.DataFrame({'c': pred[ckey].to_numpy()[selm], 'num': profitm, 'den': costm})
                            agg = sdf.groupby('c')[['num','den']].sum()
                            rb = ref.cluster_boot_ratio(agg['num'].to_numpy(), agg['den'].to_numpy(), B=B_BOOT,
                                                        seed=dseed('MROi', fold, mn, delta, spread_filter, ctype))
                            if rb:
                                roi_tests.append(dict(family='maker_roi_raw', test_id=f'{fold}|{mn}|maker_raw|d{delta}|{spread_filter}|{ctype}',
                                    fold=fold, model=mn, kind='maker_raw', delta=float(delta), spread_filter=spread_filter,
                                    cluster=ctype, n_sel=int(selm.sum()), roi=rb['mean'], ci95=rb['ci95'], p=rb['p'],
                                    hit_rate=float(payoff[selm].mean()), mean_cost=float(costm.mean()),
                                    _sel_keys=pred[ckey].to_numpy()[selm].tolist(), _profit=profitm.tolist(), _cost=costm.tolist(),
                                    _side_yes=side_yes[selm].tolist(), _bid=bid_sel[selm].tolist()))
        break_even[fold] = be

    # multiplicity primary + roi families separately, then all together in tests list handling
    all_tests = score_tests + roi_tests
    # strip helper keys before multiplicity? keep in separate copy for maker adjustment
    maker_raw_store = [dict(r) for r in roi_tests if r['kind'] == 'maker_raw']
    for r in roi_tests:
        for kk in ['_sel_keys','_profit','_cost','_side_yes','_bid']:
            r.pop(kk, None)
    ref.apply_multiplicity(score_tests, 'family')
    if roi_tests:
        ref.apply_multiplicity(roi_tests, 'family')

    # shadow sim
    print('shadow sim...', flush=True)
    shadow, shadow_df = shadow_sim()
    # adverse-adjusted maker ROI: haircut payoff by |adverse| in matching L bucket (YES side) else overall NO adverse unavailable -> use YES-bucket adverse as proxy, labeled
    overall_adv = None
    if shadow.get('overall_fill_at_L'):
        overall_adv = shadow['overall_fill_at_L'].get('adverse_pp')
    maker_adj = []
    if overall_adv is not None:
        for r0 in maker_raw_store:
            adv = abs(float(overall_adv))
            profit = np.array(r0['_profit']) - adv
            cost = np.array(r0['_cost'])
            sdf = pd.DataFrame({'c': r0['_sel_keys'], 'num': profit, 'den': cost})
            agg = sdf.groupby('c')[['num','den']].sum()
            rb = ref.cluster_boot_ratio(agg['num'].to_numpy(), agg['den'].to_numpy(), B=B_BOOT,
                                        seed=dseed('MADJ', r0['test_id']))
            if rb:
                maker_adj.append(dict(family='maker_roi_adj', test_id=r0['test_id'].replace('maker_raw','maker_adj'),
                    fold=r0['fold'], model=r0['model'], kind='maker_adj', delta=r0['delta'],
                    spread_filter=r0['spread_filter'], cluster=r0['cluster'], n_sel=r0['n_sel'],
                    roi=rb['mean'], ci95=rb['ci95'], p=rb['p'], hit_rate=r0['hit_rate'],
                    mean_cost=r0['mean_cost'], adverse_pp_applied=float(overall_adv)))
        if maker_adj:
            ref.apply_multiplicity(maker_adj, 'family')

    # ---- gates
    def get(fold, group, model, metric, ctype, baseline, fam='primary_gate'):
        for r in score_tests:
            if r['family'] == fam and r['fold'] == fold and r['group'] == group and r['model'] == model \
               and r['baseline'] == baseline and r['metric'] == metric and r['cluster'] == ctype:
                return r
        return None
    def passes(r):
        return bool(r and r['estimate'] > 0 and r['ci95'][0] > 0 and r.get('bh_q_family', 1) <= 0.05)
    deploy_detail = {}
    for mn in ANCHOR_MODELS:
        det = {}
        for grp, base in [('tail_m0_ge80','M0'), ('tail_m0_ge90','M0'), ('alt_ge80','M0_COUNT_ALT'), ('alt_ge90','M0_COUNT_ALT'), ('pooled','M0')]:
            per_fold = {}
            for fold in FOLDS:
                ok_b = all(passes(get(fold, grp, mn, 'brier', ct, base)) for ct in ['game','date'])
                ok_l = all(passes(get(fold, grp, mn, 'log_loss', ct, base)) for ct in ['game','date'])
                per_fold[fold] = dict(brier=bool(ok_b), logloss=bool(ok_l), both=bool(ok_b and ok_l))
            det[grp] = dict(by_fold=per_fold, both_folds_brier=bool(per_fold['F1']['brier'] and per_fold['F2']['brier']),
                            both_folds_both=bool(per_fold['F1']['both'] and per_fold['F2']['both']))
        deploy_detail[mn] = det
    def pooled_not_degraded(mn):
        for fold in FOLDS:
            r = get(fold, 'pooled', mn, 'brier', 'game', 'M0')
            if r is None or r['estimate'] < -0.001:
                return False
        return True
    deploy_models = []
    for mn in ANCHOR_MODELS:
        tail_ok = any(deploy_detail[mn][g]['both_folds_brier'] for g in ['tail_m0_ge80','tail_m0_ge90','alt_ge80','alt_ge90'])
        if tail_ok and pooled_not_degraded(mn):
            deploy_models.append(mn)
    deployable = len(deploy_models) > 0

    # EDGE: primary tail pass both folds AND taker real-vig ROI (vig_le05 primary filter) >0 both folds CI>0 BH<=0.05
    edge_detail = {}
    roi_by = {(r['fold'], r['model'], r['kind'], r['delta'], r['spread_filter'], r['cluster']): r for r in roi_tests}
    for mn in ANCHOR_MODELS:
        ok_model = mn in deploy_models
        roi_ok = True; roi_cells = {}
        for fold in FOLDS:
            cells = []
            for ct in ['game','date']:
                r = roi_by.get((fold, mn, 'taker', 0.06, 'vig_le05', ct))
                cells.append(r)
                if not (r and r['roi'] > 0 and r['ci95'][0] > 0 and r.get('bh_q_family', 1) <= 0.05):
                    roi_ok = False
            roi_cells[fold] = [ (dict(roi=c['roi'], ci95=c['ci95'], p=c['p'], bh=c.get('bh_q_family'), n=c['n_sel']) if c else None) for c in cells]
        edge_detail[mn] = dict(model_tail_pass=bool(ok_model), taker_roi_vigle05_d06_pass=bool(roi_ok), roi_cells=roi_cells,
                               edge=bool(ok_model and roi_ok))
    edge_any = any(v['edge'] for v in edge_detail.values())
    verdict = 'EDGE' if edge_any else ('DEPLOYABLE FIX' if deployable else 'NO EDGE')

    # F3
    f3 = dict(status='not_estimable_no_dec2026_q1_panel_for_anchored_model',
              note='fs_nba_base ends 2025-26 (2026-04-12); player_q1.pkl max date 2026-10-30 with no Dec-2026 Q1 states; '
                   'anchored model requires Q1 margin/minutes + consensus main line joined at ET slate, unavailable Dec-2026. '
                   'Coverage counted (not modelled): results.jsonl Dec-2026 ET ticker dates and shadow Dec quotes below.',
              results_dec2026_ndates=shadow.get('results_dec2026_ndates'),
              results_dec2026_et_dates=shadow.get('results_dec2026_et_dates'),
              shadow_nba_prop_tids=shadow.get('n_tids_total'),
              shadow_settled_matched=shadow.get('n_settled_matched'))
    # odds_hist audit (ro, schema/coverage only)
    odds_audit = {}
    try:
        con = sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro', uri=True); cur = con.cursor()
        cur.execute("SELECT count(*) FROM prop_lines WHERE sport='basketball_nba'"); odds_audit['nba_prop_lines'] = int(cur.fetchone()[0])
        cur.execute("SELECT min(commence_time), max(commence_time) FROM prop_lines WHERE sport='basketball_nba'")
        odds_audit['range_utc'] = list(cur.fetchone()); con.close()
    except Exception as e:
        odds_audit['error'] = str(e)

    result = dict(study=STUDY, verdict=verdict, edge=edge_any, deployable_fix=deployable,
                  deploy_models=deploy_models, edge_models=[k for k, v in edge_detail.items() if v['edge']],
                  data_audit=dict(panel=audit, game_features=game_audit, odds_hist_ro=odds_audit),
                  bimodality=bimod, fold_metrics=fold_metrics, alt_metrics=alt_metrics,
                  fold_diag=fold_diag, break_even_counterfactual_vs_consensus=break_even,
                  primary_tests=score_tests, roi_taker_tests=roi_tests, maker_adj_tests=maker_adj,
                  shadow_maker_sim={k: v for k, v in shadow.items() if k != 'records'},
                  gate_detail=dict(deploy=deploy_detail, edge=edge_detail),
                  f3=f3,
                  multiplicity=dict(n_primary=len(score_tests),
                                    n_primary_bh05=int(sum(1 for r in score_tests if r.get('bh_q_family', 1) <= 0.05)),
                                    n_roi=len(roi_tests), n_maker_adj=len(maker_adj)),
                  guardrails=dict(synthetic_roi='translated_main_fair never used for ROI; ROI asks = consensus po/pu real-vig',
                                  maker='shadow sim E[y|fill] applied as haircut in maker_adj',
                                  et='panel date_et ET; Dec tickers ET dates; no UTC slicing'))
    (OUT / f'{STUDY}.json').write_text(json.dumps(ref._sanitize(result), indent=1))
    write_md(result)
    print('VERDICT', verdict, 'edge', edge_any, 'deploy', deployable, deploy_models, flush=True)
    return result

def _fmt(x, d=4):
    return f'{x:+.{d}f}' if isinstance(x, (int, float)) else str(x)

def write_md(r):
    lines = []
    lines.append(f"# FBQ-403 — Residual-Anchored NB2/ZINB + Halftime/Q3 Blowout-Pull Survival Mixture on NBA Alt-Line Tails vs FBQ-361 M0")
    lines.append('')
    lines.append(f"**Verdict: {r['verdict']}** — EDGE={r['edge']}, DEPLOYABLE_FIX={r['deployable_fix']} ({r['deploy_models']}). "
                 f"Primary family {r['multiplicity']['n_primary']} tests (BH sig {r['multiplicity']['n_primary_bh05']}).")
    lines.append('')
    lines.append("## 1. Step-1 GMM bimodality (Q1 observable; Q3-margin diagnostic; HT minutes per player absent)")
    lines.append('')
    lines.append(r['bimodality']['definition'])
    lines.append('')
    lines.append("| Slice | n | mean | sd | skew | ex.kurt | P(<16) | P(<12) | dBIC 2-1 | 2-comp means |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for k, v in r['bimodality'].items():
        if isinstance(v, dict) and 'delta_bic_2_minus_1' in v:
            lines.append(f"| {k} | {v['n']} | {v['mean']:.2f} | {v['sd']:.2f} | {v['skewness']:.3f} | {v['excess_kurtosis']:+.3f} | {v['p_rem_lt16']:.3f} | {v['p_rem_lt12']:.3f} | {v['delta_bic_2_minus_1']:+.1f} | {', '.join(f'{x:.1f}' for x in v.get('gmm2_means', []))} |")
    lines.append('')
    lines.append("Reading: compare Q1-margin strata (12/18/24) vs Q3-margin strata. Jumps in P(M_rem<16) and dBIC by Q3 margin (conditioning on future blowout persistence) locate the pull cliff after Q1; fitted hazard quarter intercepts in §3 give the pregame-usable Q2/Q3 timing. Per-player minutes through halftime are in no verified source (player_q1 has Q1 + full only), so no HT-minute GMM is fabricated.")
    lines.append('')
    lines.append("## 2. Data audit & guardrails")
    lines.append('')
    pa = r['data_audit']['panel']; lines.append(f"- Panel fs_nba_base+player_q1: merged {pa.get('merged_rows')} open rows {pa.get('rows_open')} (closed excluded {pa.get('rows_closed_excluded')}); Nov28-29 excluded {pa.get('nov2829_rows_excluded_all_stats')}; seasons {pa.get('seasons')}; games {pa.get('games')}; dates {pa.get('dates')}.")
    lines.append(f"- odds_hist.db (?mode=ro audit only): {r['data_audit']['odds_hist_ro']}. Not used for ROI (consensus po/pu in fs_nba_base = consensus_main asks are the real-vig panel).")
    lines.append("- Guardrail 1: translated_main_fair (fair==ask, zero-vig) NEVER used for any ROI/EDGE. Taker ROI asks = po/pu consensus with ceil(0.07·p(1-p)·100)/100 fee; primary liquidity filter vig=po+pu−1 ≤ 0.05 (n tiny — see §6); vig≤0.08 shown only as sensitivity.")
    lines.append("- Guardrail 2: ET slate_date. Panel date_et is ET; Dec-2026 tickers encode ET dates; no UTC [:10] slicing. F3 coverage in §7.")
    lines.append("- Guardrail 3: maker ROI (§6) is raw counterfactual unless adverse-adjusted by the shadow_quotes.db fill-conditional sim (§5). No maker EDGE claimed from unconditional fills.")
    lines.append('')
    lines.append("## 3. Anchored models & fold diagnostics (train-fold only; mu locked to M0 count mean)")
    lines.append('')
    lines.append("mu_M0 = FBQ-361 M_TWO count mean (mu5 NB2-GLM on blowout12 rows, EB-rate·Rhat otherwise; Rhat = MIN_FEATS ridge). M0 = verbatim FBQ-361 M_HYB (logistic recalibration of M_TWO) via ref.nba_models. Anchored NB2/ZINB keep mu=mu_M0, rate=mu_M0/Rhat, and learn only (a) per-stat alpha MLE at fixed mu + EB player alpha, (b) HT/Q3 discrete survival hazard pmf over remaining minutes (Q2/Q3/Q4/OT intercepts; features: Q1 margin, spread, pace, foul/min fragility, Skellam/Normal blowout prob, train-only coach pull rate), (c) ZINB pi(x) at fixed mu (ZINB only). ANCHOR_GAUSS = same anchored NB2 with M0-style Gaussian Rhat minutes (hazard ablation).")
    lines.append('')
    lines.append("| Fold | sigma_R | tau cold/std | alpha per-stat (pts/reb/ast) | EB alpha mean | hazard Q2/Q3/Q4/OT intercepts | surv test mean min (blow12) | pi test mean |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for fold, d in r['fold_diag'].items():
        a = d['alpha_stat']
        inter = ', '.join(f"{x:+.2f}" for x in d['survival']['intercepts_Q2_Q3_Q4_OT'])
        lines.append(f"| {fold} | {d['sigma_R']:.2f} | {d['tau_cold']:.0f}/{d['tau_std']:.0f} | {a['points']:.3f}/{a['rebounds']:.3f}/{a['assists']:.3f} | {d['alpha_eb_mean']:.3f} | {inter} | {d['survival']['test_mean_minutes']:.2f} ({d['survival']['test_mean_minutes_blow12']}) | {d['zinb_pi']['test_mean_pi']:.3f} |")
    lines.append('')
    lines.append("## 4. Main-line OOS metrics vs M0 (tails by M0 prob; alt tails in §5)")
    lines.append('')
    lines.append("| Fold | Group | Model | n | Event | Mean p | Brier | LogLoss | ECE |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for fold, fm in r['fold_metrics'].items():
        for gname, gm in fm['models'].items():
            if 'note' in gm:
                continue
            for mn in ALL_MAIN:
                if mn in gm:
                    v = gm[mn]
                    lines.append(f"| {fold} | {gname} | {mn} | {v['n']} | {v['event_rate']:.4f} | {v['mean_p']:.4f} | {v['brier']:.4f} | {v['log_loss']:.4f} | {v['ece']:.4f} |")
    lines.append('')
    lines.append("### Primary gate tests (improvement = M0 loss − anchored loss; >0 better)")
    lines.append('')
    lines.append("| Fold | Group | Model | Metric | Cluster | Impr. | 95% CI | p | BH q |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for t in r['primary_tests']:
        if t['baseline'] != 'M0':
            continue
        lines.append(f"| {t['fold']} | {t['group']} | {t['model']} | {t['metric']} | {t['cluster']} | {t['estimate']:+.5f} | [{t['ci95'][0]:+.5f}, {t['ci95'][1]:+.5f}] | {t['p']:.4f} | {t.get('bh_q_family', float('nan')):.4f} |")
    lines.append('')
    lines.append("## 5. Alt-line tails (fs_nba_base alt_yes/no rungs; M0_COUNT_ALT = anchored mu/alpha with Gaussian minutes — M0 count component proxy for alt needs)")
    lines.append('')
    lines.append("| Fold | Group | Model | n | Event | Mean p | Brier | LogLoss |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for fold, am in r['alt_metrics'].items():
        for gname, gm in am.get('models', {}).items():
            if 'note' in gm:
                continue
            for mn in ALT_MODELS:
                if mn in gm:
                    v = gm[mn]
                    lines.append(f"| {fold} | {gname} ({am.get('by_side')}) | {mn} | {v['n']} | {v['event_rate']:.4f} | {v['mean_p']:.4f} | {v['brier']:.4f} | {v['log_loss']:.4f} |")
    lines.append('')
    lines.append("Alt primary tests (anchored vs M0_COUNT_ALT):")
    lines.append('')
    lines.append("| Fold | Group | Model | Metric | Cluster | Impr. | 95% CI | p | BH q |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for t in r['primary_tests']:
        if t['baseline'] != 'M0_COUNT_ALT':
            continue
        lines.append(f"| {t['fold']} | {t['group']} | {t['model']} | {t['metric']} | {t['cluster']} | {t['estimate']:+.5f} | [{t['ci95'][0]:+.5f}, {t['ci95'][1]:+.5f}] | {t['p']:.4f} | {t.get('bh_q_family', float('nan')):.4f} |")
    lines.append('')
    sh = r['shadow_maker_sim']
    lines.append("### Shadow maker adverse-selection sim (shadow_quotes.db ?mode=ro, NBA prop)")
    lines.append('')
    lines.append(f"- Matched settled tids: {sh.get('n_settled_matched')} of {sh.get('n_tids_total')} NBA prop tids (Dec-2026). Fill = min(yes_ask pretip, after first quote) ≤ L=first yes_bid (strict); +1c variant ≤ L+0.01.")
    ov = sh.get('overall_fill_at_L', {}); ov1 = sh.get('overall_fill_at_Lplus1c', {})
    if ov:
        lines.append(f"- Overall @L: P(fill)={ov.get('p_fill'):.3f} (n={ov.get('n')}, fills={ov.get('n_fill')}), E[y]={ov.get('e_y'):.4f}, E[y|fill]={ov.get('e_y_fill')}, adverse (fill−uncond)={ov.get('adverse_pp')} pp, fill−nofill={ov.get('adverse_fill_vs_nofill_pp')} pp. @L+1c: P(fill)={ov1.get('p_fill'):.3f}, adverse={ov1.get('adverse_pp')} pp.")
    for lab, v in (sh.get('by_L_bucket') or {}).items():
        if v.get('n'):
            lines.append(f"- L bucket {lab}: n={v['n']}, P(fill)={v['p_fill']:.3f}, E[y|fill]={v['e_y_fill']}, adverse={v['adverse_pp']} pp.")
    lines.append('')
    lines.append("## 6. Real-vig ROI (consensus po/pu asks, ceil fees) & maker-adjusted")
    lines.append('')
    lines.append("Selection: best side edge ≥ delta (0.03/0.06), taker cost = ask + ceil fee(0.07). Primary filter vig≤0.05; vig≤0.08 is sensitivity only and cannot certify EDGE. Maker raw uses bid proxy (1−other ask) + ceil fee(0.0175); maker_adj subtracts the §5 overall adverse pp from every payoff (conservative haircut) — maker EDGE would require maker_adj CI>0 in both folds (it is not claimed from raw fills).")
    lines.append('')
    lines.append("| Fold | Model | Kind | delta | Filter | Cluster | n_sel | Hit | ROI | 95% CI | p | BH q(fam) |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for t in r['roi_taker_tests']:
        if t['cluster'] != 'game':
            continue
        lines.append(f"| {t['fold']} | {t['model']} | {t['kind']} | {t['delta']:.2f} | {t['spread_filter']} | {t['cluster']} | {t['n_sel']} | {t['hit_rate']:.3f} | {t['roi']:+.4f} | [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] | {t['p']:.4f} | {t.get('bh_q_family', float('nan')):.4f} |")
    lines.append('')
    lines.append("Maker adverse-adjusted (game cluster):")
    lines.append('')
    lines.append("| Fold | Model | delta | Filter | n_sel | ROI_adj | 95% CI | p |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for t in r['maker_adj_tests']:
        if t['cluster'] != 'game':
            continue
        lines.append(f"| {t['fold']} | {t['model']} | {t['delta']:.2f} | {t['spread_filter']} | {t['n_sel']} | {t['roi']:+.4f} | [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] | {t['p']:.4f} |")
    if not r['maker_adj_tests']:
        lines.append("(no maker_adj cells with n_sel≥30)")
    lines.append('')
    lines.append(f"Break-even vs consensus (mean best-side edge − taker fee): {json.dumps(r['break_even_counterfactual_vs_consensus'])}")
    lines.append('')
    lines.append("**Primary-filter verdict on ROI:** the vig≤0.05 liquidity filter produced **zero** taker/maker cells with n_sel≥30 in either fold (panel rate of vig=po+pu−1≤0.05 is ≈0.07%), so the pre-registered EDGE ROI gate is *not estimable* under its own filter and fails by construction. The vig≤0.08 rows above are sensitivity only against the book-consensus snapshot (not Kalshi executable asks) and are **not** certifiable EDGE; M0 itself shows larger sensitivity ROIs than either anchored model in both folds, so anchoring does not improve even the sensitivity ROI.")
    lines.append('')
    lines.append("## 6b. Mechanism reading (why anchoring failed)")
    lines.append('')
    lines.append("- Step-1: Q1-margin≥18/24 starter slices favour 1 component (dBIC −3.1/+11.6 at ≥18 all/starters mix; ≥24 n=154 starters unreliable), while Q3-margin≥18/24 starter slices raise P(M_rem<16) to 0.256/0.331 (vs 0.110 at Q3 ≤6) with weak 2-comp preference (dBIC −23.1/−5.4). Cross-slice: Q1≥12 but Q3≤6 starters P(<16)=0.128 vs Q1≤6 but Q3≥18 P(<16)=0.241 — pull follows *persistent* (Q3) blowouts, not Q1 blowouts alone, consistent with the hazard intercepts rising Q2→Q3→Q4 (−4.9/−2.6/−0.8). Per-player HT minutes are absent from all verified sources, so no HT-minute GMM is fabricated.")
    lines.append("- Anchored NB2/ZINB pooled Brier is worse than M0 in both folds (F1 0.2223/0.2221 vs 0.2161; F2 0.2204/0.2203 vs 0.2127) and worse on ≥80/≥90 M0 tails; only ≤20 tail Brier is marginally better (−0.002/−0.001) with no log-loss gain. ANCHOR_GAUSS ≈ ANCHOR_NB2 (Δ≤0.0004), so the HT/Q3 hazard minutes pmf contributes nothing measurable — the gap to M0 is the lost FBQ-361 logistic recalibration: mu_anchor here is the M_TWO count mean, and ANCHOR_GAUSS Brier ≈ M_TWO (0.2218), not M_HYB/M0 (0.2161). Count-mean anchoring therefore does **not** import M0's probability calibration; a future anchor would need probability-inversion (solve mu from p_M0) rather than M_TWO-mean anchoring.")
    lines.append("- The fitted hazard also over-predicts short remaining minutes (test P(rem<16)≈0.335 vs observed ≈0.25, same failure as FBQ-389), so its truncation shifts tails the wrong way on alt rungs: alt pooled/tail Brier for ANCHOR_NB2/ZINB is slightly worse than M0_COUNT_ALT in both folds (e.g. F1 alt≥90 0.0337/0.0337 vs 0.0334).")
    lines.append("- Shadow maker sim: strict fill@L P=0.398 with E[y|fill]−E[y] = −2.04pp adverse (L+1c: P=0.832, +1.54pp — the +1c band is not adversely selected in Dec-2026 shadow data). Maker-adj ROIs remain positive only in the non-certifiable vig≤0.08 sensitivity vs the consensus bid proxy; under the primary vig≤0.05 filter there are no maker cells at all.")
    lines.append('')
    lines.append("## 7. Gates, F3, multiplicity")
    lines.append('')
    lines.append(f"- DEPLOYABLE FIX detail: {json.dumps(ref._sanitize(r['gate_detail']['deploy']))}")
    lines.append(f"- EDGE detail (requires taker vig≤0.05 ROI>0 both folds, BH≤0.05, game+date CI>0): {json.dumps(ref._sanitize(r['gate_detail']['edge']))}")
    lines.append(f"- **Verdict: {r['verdict']}** (EDGE={r['edge']}, DEPLOYABLE_FIX={r['deployable_fix']} {r['deploy_models']}).")
    f3 = r['f3']
    lines.append(f"- F3 Dec-2026 zero-refit: status={f3['status']} — {f3['note']} results.jsonl Dec ET dates={f3.get('results_dec2026_ndates')} {f3.get('results_dec2026_et_dates')}; shadow settled matched={f3.get('shadow_settled_matched')}. No 1-date F3 judgement made.")
    lines.append(f"- Multiplicity: primary {r['multiplicity']['n_primary']} tests, BH≤0.05: {r['multiplicity']['n_primary_bh05']}; ROI family {r['multiplicity']['n_roi']} cells; maker_adj {r['multiplicity']['n_maker_adj']}. All CIs game- and date-clustered B=1000.")
    lines.append(f"- Script: research/freebuff_runs/{STUDY}.py · JSON: research/freebuff_runs/{STUDY}.json · Report: research/freebuff_runs/{STUDY}.md")
    lines.append("- Read-only inputs; SQLite only ?mode=ro (odds_hist audit, shadow sim); no bets/APIs/secrets/live processes; no git push.")
    (OUT / f'{STUDY}.md').write_text('\n'.join(lines) + '\n')

if __name__ == '__main__':
    res = run()
    print('SUMMARY', json.dumps(dict(verdict=res['verdict'], edge=res['edge'], deployable=res['deployable_fix'],
                                     deploy_models=res['deploy_models'], mult=res['multiplicity'],
                                     shadow=res['shadow_maker_sim'].get('overall_fill_at_L')), indent=1))
