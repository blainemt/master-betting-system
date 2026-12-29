"""Sport 3 — NFL CoS-061 Track C v2 (Opportunity-Tree Compound MC C1 + State-Space C2)
Powered by Matchup Engineer's Track A/B (nfl_tactical_features.parquet) across 2023-2025.
Evaluating strictly expanding walk-forward:
  - F1: 2023 -> 2024
  - F2: 2023 + 2024 -> 2025
Against strictly re-calibrated B1_recal (and raw B1), B=2000 game & date CIs, BH & Holm.
"""
import gc
import json
import math
import os
import time
import numpy as np
import pandas as pd

from common_eval import (
    SEED, BOOT_B, peak_rss_mb, clip_p, logit, sigmoid,
    brier_vec, ll_vec, fit_per_market_calibrators, apply_per_market_calibrators,
    eval_pair, adjust_bh_holm,
)

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
N_SIM = 1500
CHUNK_SIZE = 1000
MARKETS = ["player_receptions", "player_reception_yds", "player_rush_yds"]


def ridge_fit(X, y, l2=250.0):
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


def load_nfl_data():
    c_cols = [
        "event_id", "gid", "pid", "date", "nfl_season", "week", "market", "player",
        "line", "actual", "y", "market_p", "home",
        "snap_pct", "is_qb", "is_rb", "is_wr", "is_te",
    ]
    cdf = pd.read_parquet(f"{BASE}/research/freebuff_runs/fs_nfl_contracts_features.parquet", columns=c_cols)
    cdf["gid"] = cdf["gid"].astype(str)
    cdf["pid"] = cdf["pid"].astype(str)
    cdf["date_str"] = pd.to_datetime(cdf["date"]).dt.strftime("%Y-%m-%d")

    tac = pd.read_parquet(f"{BASE}/research/matchup_features/cos061_tactical/nfl_tactical_features.parquet")
    tac["gid"] = tac["gid"].astype(str)
    tac["pid"] = tac["pid"].astype(str)
    ta_cols = sorted([c for c in tac.columns if c.startswith("ta_nfl_")])
    tb_cols = sorted([c for c in tac.columns if c.startswith("tb_nfl_")])

    # Verify zero gid overlap across seasons
    seasons = sorted(cdf["nfl_season"].unique())
    for i in range(len(seasons)):
        for j in range(i + 1, len(seasons)):
            s1 = set(cdf.loc[cdf["nfl_season"] == seasons[i], "gid"])
            s2 = set(cdf.loc[cdf["nfl_season"] == seasons[j], "gid"])
            assert len(s1 & s2) == 0, f"NFL gid overlap {seasons[i]} vs {seasons[j]}"

    # Build unique player-game table (8,134 rows) with observed outcomes per market
    piv = cdf.pivot_table(index=["gid", "pid"], columns="market", values="actual", aggfunc="first").reset_index()
    pg_meta = cdf.groupby(["gid", "pid"], as_index=False).agg(
        date_str=("date_str", "first"),
        nfl_season=("nfl_season", "first"),
        week=("week", "first"),
        snap_pct=("snap_pct", "first"),
        is_qb=("is_qb", "first"),
        is_rb=("is_rb", "first"),
        is_wr=("is_wr", "first"),
        is_te=("is_te", "first"),
    )
    pg = pg_meta.merge(piv, on=["gid", "pid"], how="left").merge(
        tac[["gid", "pid", "team", "opp"] + ta_cols + tb_cols], on=["gid", "pid"], how="inner"
    )
    assert len(pg) == len(tac), f"NFL pg/tac mismatch: {len(pg)} != {len(tac)}"
    for c in ta_cols + tb_cols:
        pg[c] = pg[c].astype(np.float32)
    pg = pg.sort_values(["pid", "date_str", "gid"]).reset_index(drop=True)

    # Position code for empirical-Bayes priors
    pg["pos_code"] = np.where(pg["is_rb"] == 1, "RB", np.where(pg["is_wr"] == 1, "WR", np.where(pg["is_te"] == 1, "TE", "QB")))

    return pg, cdf, ta_cols, tb_cols


def run_nfl_kalman_c2(pg, train_mask, ta_cols, tb_cols):
    """Strictly causal NFL Kalman state-space filter on (snap_pct, rec, rec_yds, rush_yds)."""
    pg_tr = pg.loc[train_mask]
    priors = {}
    glob = {
        "snap_mu": float(pg_tr["snap_pct"].dropna().mean()),
        "snap_var": float(max(pg_tr["snap_pct"].dropna().var(), 0.02)),
        "rec_mu": float(pg_tr["player_receptions"].dropna().mean()),
        "rec_var": float(max(pg_tr["player_receptions"].dropna().var(), 2.0)),
        "rec_yds_mu": float(pg_tr["player_reception_yds"].dropna().mean()),
        "rec_yds_var": float(max(pg_tr["player_reception_yds"].dropna().var(), 200.0)),
        "rush_yds_mu": float(pg_tr["player_rush_yds"].dropna().mean()),
        "rush_yds_var": float(max(pg_tr["player_rush_yds"].dropna().var(), 200.0)),
    }
    for pos, sub in pg_tr.groupby("pos_code"):
        d = dict(glob)
        if sub["snap_pct"].notna().sum() >= 15:
            d["snap_mu"] = float(sub["snap_pct"].dropna().mean())
            d["snap_var"] = float(max(sub["snap_pct"].dropna().var(), 0.02))
        for k_name, col, vmin in [
            ("rec", "player_receptions", 1.5),
            ("rec_yds", "player_reception_yds", 150.0),
            ("rush_yds", "player_rush_yds", 150.0),
        ]:
            vals = sub[col].dropna()
            if len(vals) >= 15:
                d[f"{k_name}_mu"] = float(vals.mean())
                d[f"{k_name}_var"] = float(max(vals.var(), vmin))
        priors[str(pos)] = d

    n = len(pg)
    mu_snap = np.empty(n, dtype=np.float64)
    sd_snap = np.empty(n, dtype=np.float64)
    mu_rec = np.empty(n, dtype=np.float64)
    mu_rec_yds = np.empty(n, dtype=np.float64)
    mu_rush_yds = np.empty(n, dtype=np.float64)

    pids = pg["pid"].values
    seasons = pg["nfl_season"].values
    teams = pg["team"].values
    pos_arr = pg["pos_code"].values
    snap_act = pg["snap_pct"].values.astype(np.float64)
    rec_act = pg["player_receptions"].values.astype(np.float64)
    ry_act = pg["player_reception_yds"].values.astype(np.float64)
    ru_act = pg["player_rush_yds"].values.astype(np.float64)
    snap_cv = pg["ta_nfl_snap_cv5"].values.astype(np.float64)

    phi_sn, Q_sn, R_sn = 0.90, 0.008, 0.030
    phi_rc, Q_rc, R_rc = 0.92, 0.35, 5.5
    phi_ry, Q_ry, R_ry = 0.92, 35.0, 950.0
    phi_ru, Q_ru, R_ru = 0.92, 40.0, 900.0

    prev_pid = prev_sea = prev_tm = None
    sn_s = sn_v = rc_s = rc_v = ry_s = ry_v = ru_s = ru_v = 0.0

    for i in range(n):
        pid = pids[i]
        sea = seasons[i]
        tm = teams[i]
        pr = priors.get(str(pos_arr[i]), glob)

        if pid != prev_pid:
            sn_s, sn_v = pr["snap_mu"], pr["snap_var"]
            rc_s, rc_v = pr["rec_mu"], pr["rec_var"]
            ry_s, ry_v = pr["rec_yds_mu"], pr["rec_yds_var"]
            ru_s, ru_v = pr["rush_yds_mu"], pr["rush_yds_var"]
        else:
            qm = 1.0
            if sea != prev_sea:
                sn_s = 0.55 * sn_s + 0.45 * pr["snap_mu"]
                rc_s = 0.60 * rc_s + 0.40 * pr["rec_mu"]
                ry_s = 0.60 * ry_s + 0.40 * pr["rec_yds_mu"]
                ru_s = 0.60 * ru_s + 0.40 * pr["rush_yds_mu"]
                qm += 2.5
            if tm != prev_tm:
                qm += 2.0
            qm *= float(np.clip(snap_cv[i] / 0.20, 0.7, 2.0))

            sn_s = phi_sn * sn_s + (1.0 - phi_sn) * pr["snap_mu"]
            sn_v = (phi_sn ** 2) * sn_v + Q_sn * qm
            rc_s = phi_rc * rc_s + (1.0 - phi_rc) * pr["rec_mu"]
            rc_v = (phi_rc ** 2) * rc_v + Q_rc * qm
            ry_s = phi_ry * ry_s + (1.0 - phi_ry) * pr["rec_yds_mu"]
            ry_v = (phi_ry ** 2) * ry_v + Q_ry * qm
            ru_s = phi_ru * ru_s + (1.0 - phi_ru) * pr["rush_yds_mu"]
            ru_v = (phi_ru ** 2) * ru_v + Q_ru * qm

        # Strictly PRIOR pre-game state
        mu_snap[i] = np.clip(sn_s, 0.05, 1.0)
        sd_snap[i] = math.sqrt(max(sn_v + R_sn, 0.005))
        mu_rec[i] = max(rc_s, 0.3)
        mu_rec_yds[i] = max(ry_s, 3.0)
        mu_rush_yds[i] = max(ru_s, 3.0)

        # Causal update AFTER game i
        if np.isfinite(snap_act[i]):
            K = sn_v / (sn_v + R_sn)
            sn_s = np.clip(sn_s + K * (snap_act[i] - sn_s), 0.02, 1.0)
            sn_v = max((1.0 - K) * sn_v, 0.003)
        if np.isfinite(rec_act[i]):
            K = rc_v / (rc_v + R_rc)
            rc_s = max(rc_s + K * (rec_act[i] - rc_s), 0.1)
            rc_v = max((1.0 - K) * rc_v, 0.1)
        if np.isfinite(ry_act[i]):
            K = ry_v / (ry_v + R_ry)
            ry_s = max(ry_s + K * (ry_act[i] - ry_s), 1.0)
            ry_v = max((1.0 - K) * ry_v, 10.0)
        if np.isfinite(ru_act[i]):
            K = ru_v / (ru_v + R_ru)
            ru_s = max(ru_s + K * (ru_act[i] - ru_s), 1.0)
            ru_v = max((1.0 - K) * ru_v, 10.0)

        prev_pid, prev_sea, prev_tm = pid, sea, tm

    # Fit Track A/B structural innovation shifts strictly on training fold
    X_ta = pg[ta_cols].fillna(0.0).values.astype(np.float64)
    X_tb = pg[tb_cols].fillna(0.0).values.astype(np.float64)
    X_ab = np.hstack([X_ta, X_tb])

    m_sn = np.isfinite(snap_act) & train_mask
    mod_sn = ridge_fit(X_ta[m_sn], snap_act[m_sn] - mu_snap[m_sn], l2=300.0)
    c2_snap = np.clip(mu_snap + ridge_pred(mod_sn, X_ta), 0.05, 1.0)

    m_rc = np.isfinite(rec_act) & train_mask
    mod_rc = ridge_fit(X_ab[m_rc], rec_act[m_rc] - mu_rec[m_rc], l2=400.0)
    c2_rec = np.clip(mu_rec + ridge_pred(mod_rc, X_ab), 0.3, 14.0)

    m_ry = np.isfinite(ry_act) & train_mask
    mod_ry = ridge_fit(X_ab[m_ry], ry_act[m_ry] - mu_rec_yds[m_ry], l2=400.0)
    c2_ry = np.clip(mu_rec_yds + ridge_pred(mod_ry, X_ab), 3.0, 160.0)

    m_ru = np.isfinite(ru_act) & train_mask
    mod_ru = ridge_fit(X_ab[m_ru], ru_act[m_ru] - mu_rush_yds[m_ru], l2=400.0)
    c2_ru = np.clip(mu_rush_yds + ridge_pred(mod_ru, X_ab), 3.0, 160.0)

    return pd.DataFrame({
        "gid": pg["gid"].values,
        "pid": pg["pid"].values,
        "c2_snap_mu": c2_snap,
        "c2_snap_sd": sd_snap,
        "c2_rec_mu": c2_rec,
        "c2_rec_yds_mu": c2_ry,
        "c2_rush_yds_mu": c2_ru,
    })


def fit_nfl_dispersion(df_tr):
    disp = {}
    for mkt, col in [
        ("player_receptions", "c2_rec_mu"),
        ("player_reception_yds", "c2_rec_yds_mu"),
        ("player_rush_yds", "c2_rush_yds_mu"),
    ]:
        sub = df_tr[df_tr["market"] == mkt]
        mu = np.maximum(sub[col].values.astype(np.float64), 0.5)
        y = sub["actual"].values.astype(np.float64)
        # Fit Gamma/NB shape alpha: Var(Y) = mu^2 / alpha (+ mu for count)
        if mkt == "player_receptions":
            ex = np.mean((y - mu) ** 2 - mu)
            dn = np.mean(mu ** 2)
            disp[mkt] = 40.0 if ex <= 1e-4 else float(np.clip(dn / ex, 2.0, 40.0))
        else:
            # CV^2 = Var(Y) / E[mu^2]
            var_y = np.mean((y - mu) ** 2)
            dn = np.mean(mu ** 2)
            disp[mkt] = float(np.clip(dn / max(var_y, 1.0), 0.8, 12.0))
    return disp


def simulate_c1_nfl(df, disp, seed=SEED):
    """NFL Opportunity-Tree Compound MC Simulator:
    Team Plays x P(Trailing/Neutral/Leading | spread, total) x State PROE & Role Share -> Compound outcomes.
    """
    n = len(df)
    p_over = np.empty(n, dtype=np.float64)
    rng = np.random.default_rng(seed)

    mkt_arr = df["market"].values
    line_arr = df["line"].values.astype(np.float32)

    spread = df["ta_nfl_team_spread"].fillna(0.0).values.astype(np.float32)
    tot_line = df["ta_nfl_total_line"].fillna(44.0).values.astype(np.float32)
    proe = np.clip(df["ta_nfl_team_proe_prior6"].fillna(0.0).values, -0.15, 0.15).astype(np.float32)
    tgt_tr = np.clip(df["ta_nfl_p_tgt_share_trail7"].fillna(0.15).values, 0.01, 0.50).astype(np.float32)
    tgt_ne = np.clip(df["ta_nfl_p_tgt_share_neutral"].fillna(0.15).values, 0.01, 0.50).astype(np.float32)
    tgt_ld = np.clip(df["ta_nfl_p_tgt_share_lead7"].fillna(0.15).values, 0.01, 0.50).astype(np.float32)
    car_ld = np.clip(df["ta_nfl_p_carry_share_lead7"].fillna(0.30).values, 0.01, 0.85).astype(np.float32)
    car_tr = np.clip(df["ta_nfl_p_carry_share_trail7"].fillna(0.30).values, 0.01, 0.85).astype(np.float32)

    snap_mu = df["c2_snap_mu"].values.astype(np.float32)
    snap_sd = (0.55 * df["c2_snap_sd"].values + 0.45 * np.clip(df["ta_nfl_snap_std5"].fillna(0.12).values, 0.03, 0.35)).astype(np.float32)
    rec_mu = df["c2_rec_mu"].values.astype(np.float32)
    ry_mu = df["c2_rec_yds_mu"].values.astype(np.float32)
    ru_mu = df["c2_rush_yds_mu"].values.astype(np.float32)

    for start in range(0, n, CHUNK_SIZE):
        end = min(start + CHUNK_SIZE, n)
        ml = end - start

        # Layer 1: Simulated game script (point differential DG) + total team plays
        dg = spread[start:end, None] + rng.normal(0.0, 13.5, size=(ml, N_SIM)).astype(np.float32)
        plays_mult = np.clip((np.float32(63.0) + np.float32(0.35) * (tot_line[start:end, None] - np.float32(44.0)) + rng.normal(0.0, 6.0, size=(ml, N_SIM)).astype(np.float32)) / np.float32(63.0), 0.70, 1.35)

        # Continuous state probabilities: trailing (DG <= -7), leading (DG >= +7), neutral
        w_trail = sigmoid((-dg - np.float32(4.0)) / np.float32(6.0)).astype(np.float32)
        w_lead = sigmoid((dg - np.float32(4.0)) / np.float32(6.0)).astype(np.float32)
        w_neut = np.clip(np.float32(1.0) - np.float32(0.5) * (w_trail + w_lead), 0.1, 1.0)
        w_sum = w_trail + w_neut + w_lead
        w_trail, w_neut, w_lead = w_trail / w_sum, w_neut / w_sum, w_lead / w_sum

        # Layer 2: Snap-share shock + script-modulated pass/rush opportunity multiplier
        sn_sim = np.clip(snap_mu[start:end, None] + rng.normal(0.0, 1.0, size=(ml, N_SIM)).astype(np.float32) * snap_sd[start:end, None], 0.05, 1.0)
        sn_mult = np.clip(sn_sim / np.maximum(snap_mu[start:end, None], np.float32(0.10)), 0.35, 1.75)

        # Pass-script multiplier (trailing boosts pass plays + trailing target share; leading boosts rush)
        pass_script = (np.float32(1.0) + np.float32(0.18) * (w_trail - w_lead) + np.float32(0.6) * proe[start:end, None])
        rush_script = (np.float32(1.0) + np.float32(0.24) * (w_lead - w_trail) - np.float32(0.6) * proe[start:end, None])

        tgt_role_sim = w_trail * tgt_tr[start:end, None] + w_neut * tgt_ne[start:end, None] + w_lead * tgt_ld[start:end, None]
        tgt_role_base = np.maximum(np.float32(0.33) * (tgt_tr[start:end, None] + tgt_ne[start:end, None] + tgt_ld[start:end, None]), np.float32(0.03))
        tgt_mult = np.clip(plays_mult * pass_script * (tgt_role_sim / tgt_role_base) * np.sqrt(sn_mult), 0.25, 2.5)

        car_role_sim = w_lead * car_ld[start:end, None] + (np.float32(1.0) - w_lead) * car_tr[start:end, None]
        car_role_base = np.maximum(np.float32(0.5) * (car_ld[start:end, None] + car_tr[start:end, None]), np.float32(0.05))
        car_mult = np.clip(plays_mult * rush_script * (car_role_sim / car_role_base) * np.sqrt(sn_mult), 0.25, 2.5)

        # Layer 3: Market-specific compound draws
        sub_mkt = mkt_arr[start:end]
        sub_line = line_arr[start:end]
        for loc_i in range(ml):
            g_i = start + loc_i
            mk = sub_mkt[loc_i]
            ln = sub_line[loc_i]
            if mk == "player_receptions":
                k_r = np.float32(disp[mk])
                lam_r = np.clip(rec_mu[g_i] * tgt_mult[loc_i], 0.05, 25.0)
                r_rate = rng.gamma(shape=k_r, scale=lam_r / k_r)
                y_s = rng.poisson(np.clip(np.nan_to_num(r_rate, nan=2.0), 0.01, 30.0))
                p_over[g_i] = float(np.mean(y_s > ln))
            elif mk == "player_reception_yds":
                # Compound: Rec ~ Poisson(lam_rec) -> sum of Rec Gamma yards/rec draws (exact 0-mass when Rec=0!)
                lam_rec = np.clip(rec_mu[g_i] * tgt_mult[loc_i], 0.1, 20.0)
                rec_draw = rng.poisson(lam_rec)
                ypr = np.clip(ry_mu[g_i] / max(rec_mu[g_i], 0.8), 4.0, 24.0)
                # Shape per reception ~ 1.6 gives realistic right-skewed YPR tail
                alpha_ypr = np.float32(1.6)
                y_s = np.zeros(N_SIM, dtype=np.float32)
                pos_m = rec_draw > 0
                if np.any(pos_m):
                    y_s[pos_m] = rng.gamma(shape=rec_draw[pos_m] * alpha_ypr, scale=ypr / alpha_ypr).astype(np.float32)
                p_over[g_i] = float(np.mean(y_s > ln))
            else:  # player_rush_yds
                alpha_ru = np.float32(disp[mk])
                mu_ru = np.clip(ru_mu[g_i] * car_mult[loc_i], 1.0, 220.0)
                y_s = rng.gamma(shape=alpha_ru, scale=mu_ru / alpha_ru).astype(np.float32)
                p_over[g_i] = float(np.mean(y_s > ln))

    return clip_p(p_over, eps=5e-4)


def run_causality_mutation_test(pg, ta_cols, tb_cols):
    last_dt = pg["date_str"].max()
    tr_mask = (pg["nfl_season"] < 2025).values
    c2_orig = run_nfl_kalman_c2(pg, tr_mask, ta_cols, tb_cols)

    pg_mut = pg.copy()
    mut_mask = (pg_mut["date_str"] == last_dt)
    for col in ["snap_pct", "player_receptions", "player_reception_yds", "player_rush_yds"]:
        pg_mut.loc[mut_mask, col] = 999.0
    c2_mut = run_nfl_kalman_c2(pg_mut, tr_mask, ta_cols, tb_cols)

    idx = mut_mask.values
    max_diff = 0.0
    for col in ["c2_snap_mu", "c2_snap_sd", "c2_rec_mu", "c2_rec_yds_mu", "c2_rush_yds_mu"]:
        d = float(np.max(np.abs(c2_orig.loc[idx, col].values - c2_mut.loc[idx, col].values)))
        max_diff = max(max_diff, d)
    assert max_diff == 0.0, f"NFL CAUSALITY MUTATION FAILED: {max_diff}"
    return {"last_date": str(last_dt), "n_mutated_pg": int(mut_mask.sum()), "max_diff": max_diff}


def main():
    t0 = time.time()
    print("[NFL v2] Loading data...")
    pg, cdf, ta_cols, tb_cols = load_nfl_data()
    print(f"[NFL v2] Loaded {len(pg)} player-games, {len(cdf)} contracts, RSS={peak_rss_mb()} MB")

    mut_res = run_causality_mutation_test(pg, ta_cols, tb_cols)
    print(f"[NFL v2] Causality mutation check PASSED: {mut_res}")

    folds = [
        ("F1_2024", [2023], 2024),
        ("F2_2025", [2023, 2024], 2025),
    ]

    out = {
        "sport": "NFL",
        "n_player_games": int(len(pg)),
        "n_contracts": int(len(cdf)),
        "n_ta_cols": len(ta_cols),
        "n_tb_cols": len(tb_cols),
        "causality_mutation": mut_res,
        "folds": {},
    }
    pvals_family = {}

    mc_cols = [
        "gid", "pid", "ta_nfl_team_spread", "ta_nfl_total_line", "ta_nfl_team_proe_prior6",
        "ta_nfl_p_tgt_share_trail7", "ta_nfl_p_tgt_share_neutral", "ta_nfl_p_tgt_share_lead7",
        "ta_nfl_p_carry_share_lead7", "ta_nfl_p_carry_share_trail7", "ta_nfl_snap_std5",
    ]

    for fname, tr_seasons, te_season in folds:
        print(f"[NFL v2] Running fold {fname} (train={tr_seasons} -> test={te_season})...")
        pg_tr_mask = pg["nfl_season"].isin(tr_seasons).values
        c2_df = run_nfl_kalman_c2(pg, pg_tr_mask, ta_cols, tb_cols)

        sub = cdf[cdf["nfl_season"].isin(tr_seasons + [te_season])].copy().reset_index(drop=True)
        sub = sub.merge(c2_df, on=["gid", "pid"], how="inner").merge(pg[mc_cols], on=["gid", "pid"], how="inner")
        is_tr = sub["nfl_season"].isin(tr_seasons).values
        is_te = (sub["nfl_season"] == te_season).values

        disp = fit_nfl_dispersion(sub.loc[is_tr])
        sub["p_v2"] = simulate_c1_nfl(sub, disp, seed=SEED)

        cal_v2 = fit_per_market_calibrators(sub.loc[is_tr], "market", "market_p", "p_v2", "y", l2_res=10.0)
        te = sub.loc[is_te].reset_index(drop=True)
        p_b1_recal, p_b1_plus_v2 = apply_per_market_calibrators(te, "market", "market_p", "p_v2", cal_v2)

        y_te = te["y"].values.astype(np.float64)
        p_b1_raw = clip_p(te["market_p"].values)
        g_cl = te["gid"].values
        d_cl = te["date_str"].values

        fold_res = {
            "n_train": int(is_tr.sum()),
            "n_test": int(len(te)),
            "n_games": int(te["gid"].nunique()),
            "n_dates": int(te["date_str"].nunique()),
            "disp_v2": {k: round(v, 3) for k, v in disp.items()},
            "calibrators_v2": cal_v2,
            "standalone_v2_vs_B1_raw": eval_pair(te["p_v2"].values, p_b1_raw, y_te, g_cl, d_cl),
            "B1_recal_plus_v2_vs_B1_recal": eval_pair(p_b1_plus_v2, p_b1_recal, y_te, g_cl, d_cl),
            "B1_recal_plus_v2_vs_B1_raw": eval_pair(p_b1_plus_v2, p_b1_raw, y_te, g_cl, d_cl),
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
            f"[NFL v2] {fname}: B1_recal+v2 vs B1_recal dBrier={fold_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['delta']:+.6f} "
            f"CI={fold_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['ci_lo']:+.6f},{fold_res['B1_recal_plus_v2_vs_B1_recal']['brier_game']['ci_hi']:+.6f} "
            f"dLL={fold_res['B1_recal_plus_v2_vs_B1_recal']['ll_game']['delta']:+.6f} RSS={peak_rss_mb()} MB"
        )
        del sub, te, c2_df
        gc.collect()

    out["multiplicity_nfl"] = adjust_bh_holm(pvals_family)
    out["peak_rss_mb"] = peak_rss_mb()
    out["runtime_sec"] = round(time.time() - t0, 2)

    out_path = os.path.join(OUT_DIR, "nfl_results.json")
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"[NFL v2] DONE in {out['runtime_sec']}s, peak RSS={out['peak_rss_mb']} MB -> {out_path}")


if __name__ == "__main__":
    main()
