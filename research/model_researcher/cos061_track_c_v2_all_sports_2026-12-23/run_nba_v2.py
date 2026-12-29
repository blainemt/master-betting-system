"""Sport 1 — NBA CoS-061 Track C v2 (Joint Game-Script MC C1 + State-Space C2)
Powered by Matchup Engineer's Track A/B (nba_tactical_features.parquet) + pre-tip teammate-OUT shocks (nba_shocks.parquet, pretip_* ONLY).
Zero post-game starter_pf leakage (strictly prior-only ta_nba_starter_rate10 / ta_nba_starter_stab10).
"""
import gc
import json
import os
import time
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize

from common_eval import (
    SEED, BOOT_B, peak_rss_mb, clip_p, logit, sigmoid,
    brier_vec, ll_vec, fit_per_market_calibrators, apply_per_market_calibrators,
    eval_pair, adjust_bh_holm,
)

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
STATS = ["pts", "reb", "ast", "tpm"]
N_SIM = 1500
CHUNK_SIZE = 4000


def ridge_fit(X, y, l2=100.0):
    mu = X.mean(axis=0)
    sd = np.where(X.std(axis=0) > 1e-8, X.std(axis=0), 1.0)
    Xs = np.clip((X - mu) / sd, -5.0, 5.0)
    Xa = np.column_stack([np.ones(len(Xs)), Xs])
    P = np.eye(Xa.shape[1]) * l2
    P[0, 0] = 1e-6
    w = np.linalg.solve(Xa.T @ Xa + P, Xa.T @ y)
    return {"w": w, "mu": mu, "sd": sd}


def ridge_pred(mod, X):
    Xs = np.clip((X - mod["mu"]) / mod["sd"], -5.0, 5.0)
    Xa = np.column_stack([np.ones(len(Xs)), Xs])
    return Xa @ mod["w"]


def load_nba_data():
    base_cols = [
        "event_id", "gid", "pid", "date_et", "season", "market", "stat",
        "team", "opp", "line", "nv_over", "over",
        "actual", "min_actual", "pf_actual", "margin_actual",
        "n_prior", "mean_stat", "sd_stat", "min_mean", "min_sd",
        "home", "rest_days", "b2b", "three_in_four",
        "posg_pf", "p_pf36", "blowout_sens", "dvp_stat",
        "pace_game", "spread_proxy_home", "prior_over_main",
        "pts", "reb", "ast", "tpm",
    ]
    df = pq.read_table(f"{BASE}/research/freebuff_runs/fs_nba_base.parquet", columns=base_cols).to_pandas()
    df["gid"] = df["gid"].astype(str)
    df["pid"] = df["pid"].astype(str)

    # Load Track A/B tactical features
    tac = pd.read_parquet(f"{BASE}/research/matchup_features/cos061_tactical/nba_tactical_features.parquet")
    tac["gid"] = tac["gid"].astype(str)
    tac["pid"] = tac["pid"].astype(str)
    ta_cols = sorted([c for c in tac.columns if c.startswith("ta_nba_")])
    tb_cols = sorted([c for c in tac.columns if c.startswith("tb_nba_")])

    # Load pre-tip shocks (STRICTLY pretip_* ONLY — assert ZERO oracle_*)
    shk = pd.read_parquet(f"{BASE}/research/matchup_features/cos058_shocks/nba_shocks.parquet")
    shk["gid"] = shk["gid"].astype(str)
    shk["pid"] = shk["pid"].astype(str)
    pretip_cols = sorted([c for c in shk.columns if c.startswith("pretip_")])
    assert len(pretip_cols) == 18, f"Expected 18 pretip_* cols, got {len(pretip_cols)}"
    assert not any("oracle" in c for c in pretip_cols), "Leakage: oracle col in pretip_cols!"

    n0 = len(df)
    df = df.merge(tac[["gid", "pid"] + ta_cols + tb_cols], on=["gid", "pid"], how="inner")
    df = df.merge(shk[["gid", "pid"] + pretip_cols], on=["gid", "pid"], how="inner")
    assert len(df) == n0, f"Join row mismatch: {len(df)} != {n0}"
    del tac, shk
    gc.collect()

    # Strict causal sort
    df = df.sort_values(["date_et", "gid", "pid", "market"]).reset_index(drop=True)
    df["threshold_int"] = np.ceil(df["line"]).astype(np.int32)
    df["team_spread_proxy"] = np.where(df["home"] == 1, df["spread_proxy_home"], -df["spread_proxy_home"])

    # Verify zero event_id and gid overlap across seasons
    seasons = sorted(df["season"].unique())
    for i in range(len(seasons)):
        for j in range(i + 1, len(seasons)):
            s1_e = set(df.loc[df["season"] == seasons[i], "event_id"])
            s2_e = set(df.loc[df["season"] == seasons[j], "event_id"])
            s1_g = set(df.loc[df["season"] == seasons[i], "gid"])
            s2_g = set(df.loc[df["season"] == seasons[j], "gid"])
            assert len(s1_e & s2_e) == 0, f"event_id overlap {seasons[i]} vs {seasons[j]}"
            assert len(s1_g & s2_g) == 0, f"gid overlap {seasons[i]} vs {seasons[j]}"

    return df, ta_cols, tb_cols, pretip_cols


def build_player_games(df):
    """Deduplicate to unique player-games in strict causal order for C2 Kalman filter."""
    keep_cols = [
        "gid", "pid", "date_et", "season", "team", "opp", "home",
        "min_actual", "pf_actual", "margin_actual", "pts", "reb", "ast", "tpm",
        "posg_pf", "rest_days", "b2b", "three_in_four", "pace_game", "team_spread_proxy",
    ] + [c for c in df.columns if c.startswith(("ta_nba_", "tb_nba_", "pretip_"))]
    pg = df[keep_cols].drop_duplicates(subset=["gid", "pid"]).sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    return pg


def run_kalman_c2(pg, train_mask, use_v2_features=True):
    """Strictly causal player-trajectory Kalman state-space filter on (minutes, per-min rates).
    Returns prior predictions (before observing game t) for every player-game row in pg.
    """
    pg_tr = pg.loc[train_mask]
    # Empirical-Bayes priors by (posg_pf, prior_starter_bin) — strictly prior-only!
    prior_st_tr = (pg_tr["ta_nba_starter_rate10"].values >= 0.5).astype(int)
    glob = {
        "m_mu": float(pg_tr["min_actual"].mean()),
        "m_var": float(max(pg_tr["min_actual"].var(), 16.0)),
    }
    for s in STATS:
        r = pg_tr[s].values / np.maximum(pg_tr["min_actual"].values, 1.0)
        glob[f"r_mu_{s}"] = float(np.mean(r))
        glob[f"r_var_{s}"] = float(max(np.var(r), 1e-4))

    priors = {}
    for (posg, st), sub in pg_tr.groupby([pg_tr["posg_pf"].astype(str), prior_st_tr]):
        if len(sub) < 25:
            continue
        d = {"m_mu": float(sub["min_actual"].mean()), "m_var": float(max(sub["min_actual"].var(), 12.0))}
        for s in STATS:
            r = sub[s].values / np.maximum(sub["min_actual"].values, 1.0)
            d[f"r_mu_{s}"] = float(np.mean(r))
            d[f"r_var_{s}"] = float(max(np.var(r), 1e-4))
        priors[(str(posg), int(st))] = d

    n = len(pg)
    mu_min_prior = np.empty(n, dtype=np.float64)
    var_min_prior = np.empty(n, dtype=np.float64)
    mu_rate_prior = {s: np.empty(n, dtype=np.float64) for s in STATS}
    var_rate_prior = {s: np.empty(n, dtype=np.float64) for s in STATS}

    pids = pg["pid"].values
    seasons = pg["season"].values
    teams = pg["team"].values
    posgs = pg["posg_pf"].astype(str).values
    st_prior_bin = (pg["ta_nba_starter_rate10"].values >= 0.5).astype(int)
    min_act = pg["min_actual"].values.astype(np.float64)
    stat_act = {s: pg[s].values.astype(np.float64) for s in STATS}

    # Regime-jump indicators (strictly causal pre-tip)
    first_back = pg["pretip_first_back"].values if use_v2_features else np.zeros(n)
    st_jump = np.abs(pg["pretip_starter_jump"].values) if use_v2_features else np.zeros(n)
    star_out = pg["pretip_star_out_team"].values if use_v2_features else np.zeros(n)
    min_cv10 = pg["ta_nba_min_cv10"].values if use_v2_features else np.full(n, 0.2)

    # State-space hyperparameters (AR1 shrinkage toward role prior + heteroskedastic Q)
    phi_m, Q_m, R_m = 0.94, 4.5, 30.0
    phi_r = {"pts": 0.95, "reb": 0.95, "ast": 0.95, "tpm": 0.94}
    Q_r = {"pts": 0.0025, "reb": 0.0008, "ast": 0.0007, "tpm": 0.0003}
    R_r = {"pts": 0.032, "reb": 0.011, "ast": 0.009, "tpm": 0.0045}

    prev_pid = None
    prev_season = None
    prev_team = None
    m_s = m_v = 0.0
    r_s = {}
    r_v = {}
    pr = glob

    for i in range(n):
        pid = pids[i]
        sea = seasons[i]
        tm = teams[i]
        pr_now = priors.get((posgs[i], int(st_prior_bin[i])), glob)

        if pid != prev_pid:
            pr = pr_now
            m_s, m_v = pr["m_mu"], pr["m_var"]
            for s in STATS:
                r_s[s] = pr[f"r_mu_{s}"]
                r_v[s] = pr[f"r_var_{s}"]
        else:
            # Regime-shift Q inflation (strictly causal)
            q_mult = 1.0
            if sea != prev_season:
                m_s = 0.55 * m_s + 0.45 * pr_now["m_mu"]
                for s in STATS:
                    r_s[s] = 0.60 * r_s[s] + 0.40 * pr_now[f"r_mu_{s}"]
                q_mult += 3.0
            if tm != prev_team:
                q_mult += 2.0
            if use_v2_features:
                q_mult += 1.5 * float(first_back[i] > 0) + 2.0 * float(st_jump[i]) + 0.5 * float(star_out[i] > 0)
                q_mult *= float(np.clip(min_cv10[i] / 0.20, 0.7, 2.0))

            m_s = phi_m * m_s + (1.0 - phi_m) * pr_now["m_mu"]
            m_v = (phi_m ** 2) * m_v + Q_m * q_mult
            for s in STATS:
                r_s[s] = phi_r[s] * r_s[s] + (1.0 - phi_r[s]) * pr_now[f"r_mu_{s}"]
                r_v[s] = (phi_r[s] ** 2) * r_v[s] + Q_r[s] * min(q_mult, 4.0)

        # Record STRICTLY PRIOR (pre-game) predictions BEFORE seeing game i outcomes
        mu_min_prior[i] = m_s
        var_min_prior[i] = m_v + R_m
        for s in STATS:
            mu_rate_prior[s][i] = max(r_s[s], 0.005)
            var_rate_prior[s][i] = r_v[s] + R_r[s]

        # Kalman update AFTER observing game i
        y_m = min_act[i]
        if y_m >= 1.0:
            K_m = m_v / (m_v + R_m)
            m_s = m_s + K_m * (y_m - m_s)
            m_v = max((1.0 - K_m) * m_v, 1.5)
            for s in STATS:
                obs_r = stat_act[s][i] / y_m
                # Weight observation variance inversely by minutes played
                R_eff = R_r[s] * (28.0 / max(y_m, 6.0))
                K_r = r_v[s] / (r_v[s] + R_eff)
                r_s[s] = max(r_s[s] + K_r * (obs_r - r_s[s]), 0.002)
                r_v[s] = max((1.0 - K_r) * r_v[s], 1e-5)

        prev_pid, prev_season, prev_team = pid, sea, tm

    # Fit structural innovation shifts strictly on training fold
    out = pd.DataFrame({"gid": pg["gid"].values, "pid": pg["pid"].values})
    if use_v2_features:
        min_cov_cols = [
            "pretip_vac_min_team", "pretip_star_out_team", "pretip_vac_pos_team",
            "pretip_hist_min_lift_vac", "pretip_starter_jump", "pretip_min_role_jump",
            "pretip_min_last1_jump", "pretip_backup_x_vac_pos", "pretip_redistr_spike",
            "pretip_star_out_x_lift", "pretip_first_back", "pretip_missed_prev_games",
            "ta_nba_starter_rate10", "ta_nba_starter_stab10", "ta_nba_coach_rot10_prior",
            "ta_nba_coach_top8share_prior", "ta_nba_abs_spread", "ta_nba_spread_x_starter",
            "ta_nba_blowout_min_diff15", "b2b", "three_in_four", "rest_days", "home",
        ]
        rate_cov_cols = [
            "pretip_vac_usg_team", "pretip_vac_reb_team", "pretip_vac_ast_team",
            "pretip_usg_role_jump", "pretip_opp_c_out", "pretip_redistr_spike",
            "pretip_star_out_x_lift", "pretip_first_back", "pace_game", "home", "b2b",
            "tb_nba_opp_rim_rate_allowed", "tb_nba_opp_rim_fg_allowed", "tb_nba_opp_mid_rate_allowed",
            "tb_nba_opp_3pa_rate_allowed", "tb_nba_opp_ast_per_fgm_allowed", "tb_nba_opp_blk_rate",
            "tb_nba_opp_tov_forced", "tb_nba_opp_fta_allowed", "tb_nba_opp_oreb_allowed",
            "tb_nba_ix_3pa_x_3pa_conc", "tb_nba_ix_3pa_x_help_rot", "tb_nba_ix_ast_x_help_rot",
            "tb_nba_ix_fta_x_foul_conc", "tb_nba_ix_mid_x_drop", "tb_nba_ix_oreb_x_oreb_conc",
            "tb_nba_ix_rim_x_rim_conc", "tb_nba_ix_rim_x_rim_prot",
        ]
    else:
        min_cov_cols = ["b2b", "three_in_four", "rest_days", "home", "pace_game"]
        rate_cov_cols = ["pace_game", "home", "b2b"]

    X_min = pg[min_cov_cols].fillna(0.0).values.astype(np.float64)
    y_min_res = min_act - mu_min_prior
    m_mod = ridge_fit(X_min[train_mask], y_min_res[train_mask], l2=250.0)
    mu_min_adj = np.clip(mu_min_prior + ridge_pred(m_mod, X_min), 4.0, 44.0)
    out["c2_min_mu"] = mu_min_adj
    out["c2_min_sd"] = np.sqrt(np.clip(var_min_prior, 9.0, 120.0))

    X_rate = pg[rate_cov_cols].fillna(0.0).values.astype(np.float64)
    for s in STATS:
        obs_r = stat_act[s] / np.maximum(min_act, 1.0)
        y_r_res = obs_r - mu_rate_prior[s]
        valid_tr = train_mask & (min_act >= 5.0)
        r_mod = ridge_fit(X_rate[valid_tr], y_r_res[valid_tr], l2=300.0)
        out[f"c2_rate_mu_{s}"] = np.clip(mu_rate_prior[s] + ridge_pred(r_mod, X_rate), 0.005, 2.0)
        out[f"c2_rate_sd_{s}"] = np.sqrt(np.clip(var_rate_prior[s], 1e-4, 0.25))

    return out


def fit_dispersion_k(df_tr, stat):
    """Fit Gamma-Poisson rate overdispersion shape k_stat strictly on training fold via NLL."""
    sub = df_tr[df_tr["stat"] == stat]
    lam = np.maximum(sub["c2_min_mu"].values * sub[f"c2_rate_mu_{stat}"].values, 0.1)
    y = sub["actual"].values.astype(np.float64)
    # Method of moments for NegBin: Var(Y) = lam + lam^2 / k
    excess = np.mean((y - lam) ** 2 - lam)
    denom = np.mean(lam ** 2)
    if excess <= 1e-4:
        return 80.0
    return float(np.clip(denom / excess, 3.0, 80.0))


def simulate_c1_nba(df, k_map, use_v2_features=True, seed=SEED):
    """Joint Correlated Game-Script MC Simulator (Layer 1 margin/pace -> Layer 2 asymmetric Q4 blowout
    + pure left-tail Gamma(6) foul-out cascade -> Layer 3 Gamma-Poisson rate draws).
    Chunked to keep peak RSS < 400 MB.
    """
    n = len(df)
    p_over = np.empty(n, dtype=np.float64)
    rng = np.random.default_rng(seed)

    # Pre-extract arrays
    stat_arr = df["stat"].values
    thresh_arr = df["threshold_int"].values
    min_mu = df["c2_min_mu"].values
    min_sd = df["c2_min_sd"].values
    if use_v2_features:
        spread = df["ta_nba_team_spread"].fillna(0.0).values
        st_rate = np.clip(df["ta_nba_starter_rate10"].fillna(0.5).values, 0.0, 1.0)
        min_std10 = np.clip(df["ta_nba_min_std10"].fillna(5.0).values, 2.0, 12.0)
        pull_lead = np.clip(df["ta_nba_coach_pull_lead_prior"].fillna(0.0).values, -10.0, 10.0)
        pull_trail = np.clip(df["ta_nba_coach_pull_trail_prior"].fillna(0.0).values, -10.0, 10.0)
        lead_sens = np.clip(df["ta_nba_lead_blowout_sens15"].fillna(0.0).values, -10.0, 10.0)
        trail_sens = np.clip(df["ta_nba_trail_blowout_sens15"].fillna(0.0).values, -10.0, 10.0)
        garb_rate = np.clip(df["ta_nba_coach_garbage_rate_prior"].fillna(0.15).values, 0.0, 0.6)
        pf36 = np.clip(df["ta_nba_p_pf36_15g"].fillna(2.5).values, 0.5, 7.5)
        foul_casc = np.clip(df["ta_nba_foul_cascade_ref"].fillna(0.0).values, -3.0, 5.0)
    else:
        spread = df["team_spread_proxy"].fillna(0.0).values
        st_rate = np.full(n, 0.5)
        min_std10 = np.clip(df["min_sd"].fillna(5.0).values, 2.0, 12.0)
        pull_lead = np.zeros(n)
        pull_trail = np.zeros(n)
        lead_sens = np.zeros(n)
        trail_sens = np.zeros(n)
        garb_rate = np.full(n, 0.15)
        pf36 = np.clip(df["p_pf36"].fillna(2.5).values, 0.5, 7.5)
        foul_casc = np.zeros(n)

    rate_mu = np.empty(n, dtype=np.float64)
    k_vec = np.empty(n, dtype=np.float64)
    for s in STATS:
        m = (stat_arr == s)
        rate_mu[m] = df.loc[m, f"c2_rate_mu_{s}"].values
        k_vec[m] = k_map[s]

    # Blend C2 posterior SD and Track A 10g empirical SD
    eff_min_sd = 0.55 * min_sd + 0.45 * min_std10

    for start in range(0, n, CHUNK_SIZE):
        end = min(start + CHUNK_SIZE, n)
        m_len = end - start

        # Layer 1: Fat-tailed Student-t(df=7) margin around pregame spread (SD=14.18) + pace shock
        t_raw = rng.standard_t(df=7.0, size=(m_len, N_SIM))
        # Var(t_7) = 7/5 = 1.4 -> scale by 14.18 / sqrt(1.4)
        margin = spread[start:end, None] + t_raw * (14.18 / np.sqrt(1.4))
        z_pace = rng.normal(0.0, 0.045, size=(m_len, N_SIM))

        # Layer 2: Base minutes + asymmetric Q4 blowout truncation + bench garbage boost
        m_draw = min_mu[start:end, None] + rng.normal(0.0, 1.0, size=(m_len, N_SIM)) * eff_min_sd[start:end, None]

        # Blowout intensity ramps smoothly from |M|=12 to |M|=28 (matching ecfa649fb)
        lead_blow = np.clip((margin - 12.0) / 16.0, 0.0, 1.5)
        trail_blow = np.clip((-margin - 12.0) / 16.0, 0.0, 1.5)
        st = st_rate[start:end, None]

        # Starters lose Q4 minutes in blowouts (trailing pulls slightly earlier); bench gains garbage minutes
        lead_cut = st * lead_blow * (2.6 + 0.25 * np.maximum(-lead_sens[start:end, None], 0.0) + 0.20 * np.maximum(-pull_lead[start:end, None], 0.0))
        trail_cut = st * trail_blow * (3.1 + 0.25 * np.maximum(-trail_sens[start:end, None], 0.0) + 0.20 * np.maximum(-pull_trail[start:end, None], 0.0))
        bench_gain = (1.0 - st) * np.maximum(lead_blow, trail_blow) * (2.0 + 4.0 * garb_rate[start:end, None])
        m_draw = np.clip(m_draw - lead_cut - trail_cut + bench_gain, 0.0, 48.0)

        # Pure left-tail Gamma(6) foul-out cascade
        pf_rate_min = (pf36[start:end, None] / 36.0) * np.clip(1.0 + 0.06 * foul_casc[start:end, None], 0.65, 1.55)
        t_foul = rng.gamma(shape=6.0, scale=1.0 / np.maximum(pf_rate_min, 0.01), size=(m_len, N_SIM))
        m_draw = np.minimum(m_draw, t_foul)

        # Layer 3: Gamma-Poisson rate draw coupled with pace
        k_c = k_vec[start:end, None]
        r_mean = rate_mu[start:end, None] * np.exp(z_pace)
        r_draw = rng.gamma(shape=k_c, scale=r_mean / k_c)
        lam = np.maximum(m_draw * r_draw, 1e-4)
        y_sim = rng.poisson(lam)

        p_over[start:end] = np.mean(y_sim >= thresh_arr[start:end, None], axis=1)

    return clip_p(p_over, eps=5e-4)


def run_causality_mutation_test(df, pg):
    """Mutate all target outcomes on the last date (2026-04-12) to 999.0 and verify max_diff == 0.0."""
    last_dt = df["date_et"].max()
    tr_mask = (pg["season"] != "2025-26").values

    pg_orig = pg.copy()
    c2_orig = run_kalman_c2(pg_orig, tr_mask, use_v2_features=True)

    pg_mut = pg.copy()
    mut_mask = (pg_mut["date_et"] == last_dt)
    for col in ["min_actual", "pf_actual", "margin_actual", "pts", "reb", "ast", "tpm"]:
        pg_mut.loc[mut_mask, col] = 999.0
    c2_mut = run_kalman_c2(pg_mut, tr_mask, use_v2_features=True)

    check_idx = (pg["date_et"] == last_dt).values
    max_diff = 0.0
    for col in ["c2_min_mu", "c2_min_sd"] + [f"c2_rate_mu_{s}" for s in STATS]:
        d = float(np.max(np.abs(c2_orig.loc[check_idx, col].values - c2_mut.loc[check_idx, col].values)))
        max_diff = max(max_diff, d)
    assert max_diff == 0.0, f"CAUSALITY MUTATION FAILED: max_diff={max_diff}"
    return {"last_date": str(last_dt), "n_mutated_pg": int(mut_mask.sum()), "max_diff": max_diff}


def main():
    t0 = time.time()
    print("[NBA v2] Loading data...")
    df, ta_cols, tb_cols, pretip_cols = load_nba_data()
    pg = build_player_games(df)
    print(f"[NBA v2] Loaded {len(df)} contracts, {len(pg)} player-games, RSS={peak_rss_mb()} MB")

    # Causality mutation assertion
    mut_res = run_causality_mutation_test(df, pg)
    print(f"[NBA v2] Causality mutation check PASSED: {mut_res}")

    folds = [
        ("F1_2425", ["2023-24"], "2024-25"),
        ("F2_2526", ["2023-24", "2024-25"], "2025-26"),
    ]

    out = {
        "sport": "NBA",
        "n_contracts": int(len(df)),
        "n_player_games": int(len(pg)),
        "n_ta_cols": len(ta_cols),
        "n_tb_cols": len(tb_cols),
        "n_pretip_cols": len(pretip_cols),
        "causality_mutation": mut_res,
        "folds": {},
    }

    pvals_family = {}

    for fname, tr_seasons, te_season in folds:
        print(f"[NBA v2] Running fold {fname} (train={tr_seasons} -> test={te_season})...")
        pg_tr_mask = pg["season"].isin(tr_seasons).values
        df_tr_mask = df["season"].isin(tr_seasons).values
        df_te_mask = (df["season"] == te_season).values

        # Run v1 (no Track A/B or pretip shocks) AND v2 (with Track A/B + pretip shocks)
        c2_v1 = run_kalman_c2(pg, pg_tr_mask, use_v2_features=False)
        c2_v2 = run_kalman_c2(pg, pg_tr_mask, use_v2_features=True)

        # Merge onto train+test subset only to keep RAM low
        sub_idx = df_tr_mask | df_te_mask
        sub = df.loc[sub_idx].copy().reset_index(drop=True)
        is_tr = sub["season"].isin(tr_seasons).values
        is_te = (sub["season"] == te_season).values

        sub_v1 = sub.merge(c2_v1, on=["gid", "pid"], how="left")
        k_v1 = {s: fit_dispersion_k(sub_v1.loc[is_tr], s) for s in STATS}
        p_c1c2_v1 = simulate_c1_nba(sub_v1, k_v1, use_v2_features=False, seed=SEED)
        del sub_v1
        gc.collect()

        sub_v2 = sub.merge(c2_v2, on=["gid", "pid"], how="left")
        k_v2 = {s: fit_dispersion_k(sub_v2.loc[is_tr], s) for s in STATS}
        p_c1c2_v2 = simulate_c1_nba(sub_v2, k_v2, use_v2_features=True, seed=SEED)
        del sub_v2
        gc.collect()

        sub["p_v1"] = p_c1c2_v1
        sub["p_v2"] = p_c1c2_v2
        sub["p_b0"] = clip_p(sub["prior_over_main"].fillna(0.5).values)

        # Fit strictly per-market B1_recal and B1_recal + C1C2_v2 (and v1) on train
        cal_v2 = fit_per_market_calibrators(sub.loc[is_tr], "market", "nv_over", "p_v2", "over", l2_res=10.0)
        cal_v1 = fit_per_market_calibrators(sub.loc[is_tr], "market", "nv_over", "p_v1", "over", l2_res=10.0)

        te = sub.loc[is_te].reset_index(drop=True)
        p_b1_recal, p_b1_plus_v2 = apply_per_market_calibrators(te, "market", "nv_over", "p_v2", cal_v2)
        _, p_b1_plus_v1 = apply_per_market_calibrators(te, "market", "nv_over", "p_v1", cal_v1)

        y_te = te["over"].values.astype(np.float64)
        p_b1_raw = clip_p(te["nv_over"].values)
        g_cl = te["gid"].values
        d_cl = te["date_et"].astype(str).values

        fold_res = {
            "n_train": int(is_tr.sum()),
            "n_test": int(len(te)),
            "n_games": int(te["gid"].nunique()),
            "n_dates": int(te["date_et"].nunique()),
            "k_v2": {s: round(v, 3) for s, v in k_v2.items()},
            "calibrators_v2": cal_v2,
            "standalone_v2_vs_v1": eval_pair(te["p_v2"].values, te["p_v1"].values, y_te, g_cl, d_cl),
            "standalone_v2_vs_B0": eval_pair(te["p_v2"].values, te["p_b0"].values, y_te, g_cl, d_cl),
            "standalone_v2_vs_B1_raw": eval_pair(te["p_v2"].values, p_b1_raw, y_te, g_cl, d_cl),
            "B1_recal_plus_v2_vs_B1_recal": eval_pair(p_b1_plus_v2, p_b1_recal, y_te, g_cl, d_cl),
            "B1_recal_plus_v2_vs_B1_raw": eval_pair(p_b1_plus_v2, p_b1_raw, y_te, g_cl, d_cl),
            "B1_recal_plus_v2_vs_B1_recal_plus_v1": eval_pair(p_b1_plus_v2, p_b1_plus_v1, y_te, g_cl, d_cl),
            "per_market_vs_B1_recal": {},
        }
        for mkt, idx in te.groupby("market").groups.items():
            idx = np.asarray(idx)
            fold_res["per_market_vs_B1_recal"][str(mkt)] = eval_pair(
                p_b1_plus_v2[idx], p_b1_recal[idx], y_te[idx], g_cl[idx], d_cl[idx]
            )

        pvals_family[f"{fname}_brier_game"] = fold_res["B1_recal_plus_v2_vs_B1_recal"]["brier_game"]["p_one"]
        pvals_family[f"{fname}_ll_game"] = fold_res["B1_recal_plus_v2_vs_B1_recal"]["ll_game"]["p_one"]
        pvals_family[f"{fname}_brier_date"] = fold_res["B1_recal_plus_v2_vs_B1_recal"]["brier_date"]["p_one"]
        pvals_family[f"{fname}_ll_date"] = fold_res["B1_recal_plus_v2_vs_B1_recal"]["ll_date"]["p_one"]

        out["folds"][fname] = fold_res
        print(
            f"[NBA v2] {fname}: standalone v2 vs v1 dBrier={fold_res['standalone_v2_vs_v1']['brier_game']['delta']:+.6f} "
            f"| B1_recal+v2 vs B1_recal dBrier={fold_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['delta']:+.6f} "
            f"CI={fold_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['ci_lo']:+.6f},{fold_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['ci_hi']:+.6f} "
            f"dLL={fold_res['B1_recal_plus_v2_vs_B1_recal']['ll_game']['delta']:+.6f} RSS={peak_rss_mb()} MB"
        )
        del sub, te, c2_v1, c2_v2
        gc.collect()

    out["multiplicity_nba"] = adjust_bh_holm(pvals_family)
    out["peak_rss_mb"] = peak_rss_mb()
    out["runtime_sec"] = round(time.time() - t0, 2)

    out_path = os.path.join(OUT_DIR, "nba_results.json")
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"[NBA v2] DONE in {out['runtime_sec']}s, peak RSS={out['peak_rss_mb']} MB -> {out_path}")


if __name__ == "__main__":
    main()
