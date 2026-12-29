"""
Hard Pass Gate Evaluation for CoS-061 Track C (NBA Next-Gen Architectures):
  - F1: Train 2023-24 -> Test 2024-25 (n=25,256 main-line rows, 439 games)
  - F2: Train 2023-24 + 2024-25 -> Test 2025-26 (n=23,975 main-line rows, 435 games)
  - F3 (Real Kalshi Asks, Zero-Refit): Train strictly pre-Dec-3 (2023-24..2025-26) ->
        Test Dec 3-22, 2026 settled NBA asks (n=11,736 unique ticker+side, 89 games, 15 dates)

Models evaluated on identical test rows:
  B0: Rolling-Average Tabular Logistic Baseline (F1/F2) / live model_p & cal_p (F3)
  B1: Closing vig-free book nv_over (F1/F2) / real Kalshi mid (F3)
  C1: Joint Correlated Game-Script Monte Carlo Simulator (ecfa649fb physics)
  C2: Player-Trajectory Kalman State-Space & Regime-Shift Model
  C1+C2: Hybrid (C2 latent posteriors -> C1 MC simulator)
  B1+C1, B1+C2, B1+C1C2: Market-Anchored Residual Models fit strictly on train fold

Statistical Gate:
  - Deterministic SEED=20261223
  - B=2000 game-clustered AND date-clustered 95% CIs
  - BH & Holm multiplicity adjustment
  - Exact Kalshi taker ceil fee ceil(7*ask*(1-ask))/100 & continuous 0.07*ask*(1-ask)
"""
import os, gc, json, math, time, resource
import numpy as np
import pandas as pd
from scipy.special import logit, expit
from scipy.optimize import minimize

from data_prep import (
    load_historical_panel,
    load_2026_boxscores,
    load_2026_game_lines,
    load_f3_forward_tracker,
    STAT_MAP,
)
from statespace_c2 import StateSpaceC2, build_unique_player_games, STATS
from sim_c1 import GameScriptSimC1

SEED = 20261223
B_BOOT = 2000
OUT_DIR = "research/model_researcher/cos061_track_c_nba_2026-12-23"


def get_rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def clip_p(p: np.ndarray) -> np.ndarray:
    return np.clip(np.asarray(p, dtype=np.float64), 1e-4, 1.0 - 1e-4)


def brier_vec(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = clip_p(p)
    return (p - y) ** 2


def logloss_vec(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    p = clip_p(p)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def kalshi_fee_ceil(ask: np.ndarray) -> np.ndarray:
    return np.ceil(7.0 * ask * (1.0 - ask)) / 100.0


def kalshi_fee_cont(ask: np.ndarray) -> np.ndarray:
    return 0.07 * ask * (1.0 - ask)


def fit_b0_rolling_tabular(df_train: pd.DataFrame, df_test: pd.DataFrame) -> np.ndarray:
    """Standard rolling-average tabular L2 logistic baseline fit per market strictly on train."""
    preds = np.full(len(df_test), 0.5, dtype=np.float64)
    feat_cols = ["z_mean", "mean_stat", "sd_stat", "min_mean", "min_sd", "line", "home", "b2b", "pace_game", "dvp_stat"]

    for s in STATS:
        tr = df_train[df_train["stat"] == s]
        te_mask = (df_test["stat"].values == s)
        te = df_test[te_mask]
        if len(tr) < 50 or len(te) == 0:
            continue
        X_tr = tr[feat_cols].copy()
        med = X_tr.median()
        std = X_tr.std().replace(0, 1.0).fillna(1.0)
        X_tr_n = ((X_tr.fillna(med) - med) / std).values
        X_tr_n = np.column_stack([np.ones(len(tr)), X_tr_n])
        y_tr = tr["over"].values.astype(np.float64)

        def _obj(w):
            p = clip_p(expit(np.clip(X_tr_n @ w, -12, 12)))
            ll = -np.mean(y_tr * np.log(p) + (1 - y_tr) * np.log(1 - p))
            return float(ll + 1e-2 * np.sum(w[1:] ** 2))

        res = minimize(_obj, np.zeros(X_tr_n.shape[1]), method="BFGS", options={"maxiter": 80})
        w = res.x

        X_te_n = ((te[feat_cols].fillna(med) - med) / std).values
        X_te_n = np.column_stack([np.ones(len(te)), X_te_n])
        preds[te_mask] = clip_p(expit(np.clip(X_te_n @ w, -12, 12)))
    return preds


def fit_market_anchor(p_b1_tr: np.ndarray, p_arch_tr: np.ndarray, y_tr: np.ndarray,
                      stat_tr: np.ndarray, p_b1_te: np.ndarray, p_arch_te: np.ndarray,
                      stat_te: np.ndarray) -> tuple[np.ndarray, dict]:
    """
    Fit strictly causal market-anchored residual model per stat on train fold:
      logit(p) = a + b_mkt * logit(p_B1) + b_res * (logit(p_arch) - logit(p_B1))
    """
    preds = np.full(len(p_b1_te), 0.5, dtype=np.float64)
    coefs = {}
    lb1_tr = logit(clip_p(p_b1_tr))
    lres_tr = logit(clip_p(p_arch_tr)) - lb1_tr
    lb1_te = logit(clip_p(p_b1_te))
    lres_te = logit(clip_p(p_arch_te)) - lb1_te

    for s in STATS:
        m_tr = (stat_tr == s)
        m_te = (stat_te == s)
        if m_tr.sum() < 50:
            coefs[s] = [0.0, 1.0, 0.0]
            if m_te.sum() > 0:
                preds[m_te] = clip_p(p_b1_te[m_te])
            continue
        X = np.column_stack([np.ones(m_tr.sum()), lb1_tr[m_tr], lres_tr[m_tr]])
        y = y_tr[m_tr].astype(np.float64)

        def _obj(w):
            p = clip_p(expit(np.clip(X @ w, -12, 12)))
            ll = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
            # Regularize toward (0, 1, 0) i.e. pure closing market B1
            reg = 2e-3 * (w[0] ** 2 + (w[1] - 1.0) ** 2 + w[2] ** 2)
            return float(ll + reg)

        res = minimize(_obj, np.array([0.0, 1.0, 0.05]), method="BFGS", options={"maxiter": 60})
        w = res.x
        coefs[s] = [round(float(x), 5) for x in w]
        if m_te.sum() > 0:
            X_te = np.column_stack([np.ones(m_te.sum()), lb1_te[m_te], lres_te[m_te]])
            preds[m_te] = clip_p(expit(np.clip(X_te @ w, -12, 12)))
    return preds, coefs


def cluster_bootstrap_diff(diff_vec: np.ndarray, clusters: np.ndarray, B: int = B_BOOT, seed: int = SEED) -> dict:
    """
    Fast vectorized paired cluster bootstrap (by game or date) for mean(diff_vec).
    Negative diff_vec = improvement (lower Brier / lower LogLoss).
    """
    diff_vec = np.asarray(diff_vec, dtype=np.float64)
    uniq, inv = np.unique(clusters, return_inverse=True)
    G = len(uniq)
    n = len(diff_vec)
    point = float(np.mean(diff_vec))
    if G < 2 or n == 0:
        return {"mean": point, "ci_lo": point, "ci_hi": point, "p_two": 1.0, "n_clusters": int(G)}

    # Pre-aggregate sum and count per cluster
    c_sum = np.bincount(inv, weights=diff_vec, minlength=G).astype(np.float64)
    c_cnt = np.bincount(inv, minlength=G).astype(np.float64)

    rng = np.random.default_rng(seed)
    # Vectorized bootstrap in chunks of 500 to keep RAM tiny
    boot_means = np.empty(B, dtype=np.float64)
    for start in range(0, B, 500):
        end = min(start + 500, B)
        k = end - start
        idx = rng.integers(0, G, size=(k, G))
        num = c_sum[idx].sum(axis=1)
        den = c_cnt[idx].sum(axis=1)
        boot_means[start:end] = num / np.maximum(den, 1.0)

    ci_lo = float(np.percentile(boot_means, 2.5))
    ci_hi = float(np.percentile(boot_means, 97.5))
    # Two-sided bootstrap p-value against H0: mean == 0
    p_le = float((np.sum(boot_means <= 0.0) + 1.0) / (B + 1.0))
    p_ge = float((np.sum(boot_means >= 0.0) + 1.0) / (B + 1.0))
    p_two = float(min(1.0, 2.0 * min(p_le, p_ge)))
    return {
        "mean": round(point, 6),
        "ci_lo": round(ci_lo, 6),
        "ci_hi": round(ci_hi, 6),
        "p_two": round(p_two, 6),
        "n_clusters": int(G),
    }


def cluster_bootstrap_roi(pnl: np.ndarray, cost: np.ndarray, clusters: np.ndarray, B: int = B_BOOT, seed: int = SEED) -> dict:
    """Cluster-bootstrapped ROI = sum(pnl) / sum(cost)."""
    if len(pnl) == 0 or np.sum(cost) <= 0:
        return {"n": 0, "roi": None, "ci_lo": None, "ci_hi": None, "p_two": 1.0, "n_clusters": 0}
    uniq, inv = np.unique(clusters, return_inverse=True)
    G = len(uniq)
    point = float(np.sum(pnl) / np.sum(cost))
    if G < 2:
        return {"n": int(len(pnl)), "roi": round(point, 5), "ci_lo": round(point, 5), "ci_hi": round(point, 5), "p_two": 1.0, "n_clusters": int(G)}

    c_pnl = np.bincount(inv, weights=pnl, minlength=G).astype(np.float64)
    c_cost = np.bincount(inv, weights=cost, minlength=G).astype(np.float64)
    rng = np.random.default_rng(seed)
    boot = np.empty(B, dtype=np.float64)
    for start in range(0, B, 500):
        end = min(start + 500, B)
        idx = rng.integers(0, G, size=(end - start, G))
        boot[start:end] = c_pnl[idx].sum(axis=1) / np.maximum(c_cost[idx].sum(axis=1), 1e-9)

    p_le = float((np.sum(boot <= 0.0) + 1.0) / (B + 1.0))
    p_ge = float((np.sum(boot >= 0.0) + 1.0) / (B + 1.0))
    return {
        "n": int(len(pnl)),
        "roi": round(point, 5),
        "ci_lo": round(float(np.percentile(boot, 2.5)), 5),
        "ci_hi": round(float(np.percentile(boot, 97.5)), 5),
        "p_two": round(float(min(1.0, 2.0 * min(p_le, p_ge))), 6),
        "n_clusters": int(G),
    }


def adjust_bh_holm(pvals: list[float]) -> tuple[list[float], list[float]]:
    """Compute Benjamini-Hochberg (FDR) and Holm-Bonferroni (FWER) adjusted p-values."""
    m = len(pvals)
    if m == 0:
        return [], []
    p = np.asarray(pvals, dtype=np.float64)
    order = np.argsort(p)
    p_sorted = p[order]

    # BH
    bh_sorted = np.minimum.accumulate((p_sorted * m / np.arange(1, m + 1))[::-1])[::-1]
    bh_sorted = np.clip(bh_sorted, 0.0, 1.0)
    bh = np.empty(m, dtype=np.float64)
    bh[order] = bh_sorted

    # Holm
    holm_sorted = np.maximum.accumulate(p_sorted * (m - np.arange(m)))
    holm_sorted = np.clip(holm_sorted, 0.0, 1.0)
    holm = np.empty(m, dtype=np.float64)
    holm[order] = holm_sorted
    return [round(float(x), 6) for x in bh], [round(float(x), 6) for x in holm]


def evaluate_fold(name: str, y: np.ndarray, gids: np.ndarray, dates: np.ndarray,
                  preds_dict: dict[str, np.ndarray], b0_key: str, b1_key: str,
                  stats: np.ndarray, sides: np.ndarray | None = None,
                  price_ref: np.ndarray | None = None) -> dict:
    """Evaluate all models on a fold with game- and date-clustered CIs vs B0 and B1."""
    brier_b0 = brier_vec(preds_dict[b0_key], y)
    brier_b1 = brier_vec(preds_dict[b1_key], y)
    ll_b0 = logloss_vec(preds_dict[b0_key], y)
    ll_b1 = logloss_vec(preds_dict[b1_key], y)

    out = {
        "fold": name,
        "n": int(len(y)),
        "n_games": int(len(np.unique(gids))),
        "n_dates": int(len(np.unique(dates))),
        "base_rate": round(float(np.mean(y)), 5),
        "overall": {},
        "by_stat": {},
    }

    for mname, p in preds_dict.items():
        bv = brier_vec(p, y)
        lv = logloss_vec(p, y)
        entry = {
            "brier": round(float(np.mean(bv)), 6),
            "logloss": round(float(np.mean(lv)), 6),
            "mean_p": round(float(np.mean(p)), 5),
            "cal_gap": round(float(np.mean(p) - np.mean(y)), 5),
            "d_brier_vs_B0_game": cluster_bootstrap_diff(bv - brier_b0, gids, seed=SEED + 1),
            "d_brier_vs_B0_date": cluster_bootstrap_diff(bv - brier_b0, dates, seed=SEED + 2),
            "d_brier_vs_B1_game": cluster_bootstrap_diff(bv - brier_b1, gids, seed=SEED + 3),
            "d_brier_vs_B1_date": cluster_bootstrap_diff(bv - brier_b1, dates, seed=SEED + 4),
            "d_ll_vs_B0_game": cluster_bootstrap_diff(lv - ll_b0, gids, seed=SEED + 5),
            "d_ll_vs_B0_date": cluster_bootstrap_diff(lv - ll_b0, dates, seed=SEED + 6),
            "d_ll_vs_B1_game": cluster_bootstrap_diff(lv - ll_b1, gids, seed=SEED + 7),
            "d_ll_vs_B1_date": cluster_bootstrap_diff(lv - ll_b1, dates, seed=SEED + 8),
        }
        out["overall"][mname] = entry

    # Stratified by stat for key models
    for s in STATS:
        mask = (stats == s)
        if mask.sum() < 20:
            continue
        out["by_stat"][s] = {"n": int(mask.sum())}
        for mname in preds_dict:
            bv = brier_vec(preds_dict[mname][mask], y[mask])
            lv = logloss_vec(preds_dict[mname][mask], y[mask])
            out["by_stat"][s][mname] = {
                "brier": round(float(np.mean(bv)), 6),
                "logloss": round(float(np.mean(lv)), 6),
                "d_brier_vs_B1_game": cluster_bootstrap_diff(bv - brier_b1[mask], gids[mask], seed=SEED + 11),
                "d_ll_vs_B1_game": cluster_bootstrap_diff(lv - ll_b1[mask], gids[mask], seed=SEED + 12),
            }

    # Stratified by side (on F3)
    if sides is not None:
        out["by_side"] = {}
        for sd in ["yes", "no"]:
            mask = (sides == sd)
            if mask.sum() < 20:
                continue
            out["by_side"][sd] = {"n": int(mask.sum())}
            for mname in preds_dict:
                bv = brier_vec(preds_dict[mname][mask], y[mask])
                lv = logloss_vec(preds_dict[mname][mask], y[mask])
                out["by_side"][sd][mname] = {
                    "brier": round(float(np.mean(bv)), 6),
                    "logloss": round(float(np.mean(lv)), 6),
                    "d_brier_vs_B1_game": cluster_bootstrap_diff(bv - brier_b1[mask], gids[mask], seed=SEED + 21),
                    "d_ll_vs_B1_game": cluster_bootstrap_diff(lv - ll_b1[mask], gids[mask], seed=SEED + 22),
                }

    # Stratified by price band
    if price_ref is not None:
        bands = [("<0.40", 0.0, 0.40), ("0.40-0.60", 0.40, 0.60), ("0.60-0.80", 0.60, 0.80), ("0.80+", 0.80, 1.01)]
        out["by_price_band"] = {}
        for bname, lo, hi in bands:
            mask = (price_ref >= lo) & (price_ref < hi)
            if mask.sum() < 30:
                continue
            out["by_price_band"][bname] = {"n": int(mask.sum())}
            for mname in preds_dict:
                bv = brier_vec(preds_dict[mname][mask], y[mask])
                lv = logloss_vec(preds_dict[mname][mask], y[mask])
                out["by_price_band"][bname][mname] = {
                    "brier": round(float(np.mean(bv)), 6),
                    "logloss": round(float(np.mean(lv)), 6),
                    "d_brier_vs_B1_game": cluster_bootstrap_diff(bv - brier_b1[mask], gids[mask], seed=SEED + 31),
                }
    return out


def build_f3_causal_features(f3: pd.DataFrame, box26: pd.DataFrame, gl26: pd.DataFrame,
                             c2_frozen: StateSpaceC2, hist_pg: pd.DataFrame) -> pd.DataFrame:
    """
    Build strictly causal pre-tip features for F3 (Dec 3-22, 2026) by:
      1. Concatenating historical player-games (2023-24..2025-26) + 2026-27 boxscores + F3 target rows
      2. Running frozen C2 Kalman filter strictly date-by-date (so F3 rows use ONLY games < date_et!)
      3. Computing causal rolling means/sds (for standalone C1) strictly from prior 2026-27 boxscores
      4. Joining pre-tip game_lines.db spreads & totals
    """
    box26_s = box26.copy()
    box26_s["season"] = "2026-27"

    # Compute causal rolling stats per player from 2026-27 boxscores (strictly < date_et)
    # Also compute causal team pace proxy from prior 2026-27 boxscores
    team_pts_g = box26_s.drop_duplicates(["gid", "team"])[["gid", "date_et", "team", "team_pts", "opp_pts"]].sort_values(["date_et", "gid"])
    team_pts_g["tot_pts"] = team_pts_g["team_pts"] + team_pts_g["opp_pts"]

    # Build combined player-game history for C2 state-space filter: hist_pg + box26_s
    common_cols = ["gid", "date_et", "season", "player_norm", "team", "opp", "home",
                   "starter_pf", "posg_pf", "min_actual", "pf_actual", "margin_actual", "pts", "reb", "ast", "tpm"]
    # Add placeholder rows for F3 games that might not be in box26 (e.g. Dec 22) with NaN actuals so filter predicts them!
    existing_keys = set(zip(box26_s["gid"], box26_s["player_norm"]))
    f3_uniq = f3.drop_duplicates(["gid", "player_norm"])[["gid", "date_et", "player_norm", "team", "home"]].copy()
    # Infer starter/posg from player's latest prior 2026-27 boxscore
    last_meta = box26_s.sort_values("date_et").drop_duplicates("player_norm", keep="last").set_index("player_norm")[["starter_pf", "posg_pf"]]
    missing_rows = []
    for _, r in f3_uniq.iterrows():
        if (r["gid"], r["player_norm"]) not in existing_keys:
            st_f = int(last_meta.loc[r["player_norm"], "starter_pf"]) if r["player_norm"] in last_meta.index else 1
            posg = str(last_meta.loc[r["player_norm"], "posg_pf"]) if r["player_norm"] in last_meta.index else "F"
            missing_rows.append({
                "gid": r["gid"], "date_et": r["date_et"], "season": "2026-27",
                "player_norm": r["player_norm"], "team": r["team"], "opp": "",
                "home": int(r["home"]), "starter_pf": st_f, "posg_pf": posg,
                "min_actual": np.nan, "pf_actual": np.nan, "margin_actual": np.nan,
                "pts": np.nan, "reb": np.nan, "ast": np.nan, "tpm": np.nan,
            })
    pg_all = pd.concat([
        hist_pg[common_cols],
        box26_s[common_cols],
        pd.DataFrame(missing_rows, columns=common_cols) if missing_rows else pd.DataFrame(columns=common_cols),
    ], ignore_index=True)
    pg_all = pg_all.sort_values(["date_et", "gid", "player_norm"]).drop_duplicates(["gid", "player_norm"], keep="first").reset_index(drop=True)

    st_all = c2_frozen.filter_history(pg_all)
    # Keep only 2026-27 F3 states
    st_f3 = st_all[st_all["date_et"] >= "2026-12-01"].drop_duplicates(["gid", "player_norm"], keep="last")

    # Compute causal simple rolling averages strictly prior to each date in 2026-27 for standalone C1
    # Map player_norm -> list of (date_et, min, pts, reb, ast, tpm, pf, starter)
    p_hist = {}
    for _, r in box26_s.sort_values("date_et").iterrows():
        p_hist.setdefault(r["player_norm"], []).append((
            r["date_et"], r["min_actual"], r["pts"], r["reb"], r["ast"], r["tpm"], r["pf_actual"], r["starter_pf"]
        ))

    # Map gid -> pre-tip spread_home & total_line
    gl_map = gl26.set_index("gid")[["spread_home", "total_line"]].to_dict(orient="index")

    f3_out = f3.copy()
    f3_out["threshold_int"] = f3_out["threshold"].astype(np.int32)
    f3_out = f3_out.merge(st_f3.drop(columns=["date_et"]), on=["gid", "player_norm"], how="left")

    # Populate pre-tip spread, pace proxy, rolling min_mean/mean_stat/pf36, b2b, starter_pf
    min_mean_l, min_sd_l, mean_stat_l, pf36_l, starter_l, b2b_l, spread_l, pace_l = [], [], [], [], [], [], [], []
    stat_idx_map = {"pts": 2, "reb": 3, "ast": 4, "tpm": 5}

    for _, r in f3_out.iterrows():
        dt = r["date_et"]
        pk = r["player_norm"]
        s = r["stat"]
        s_i = stat_idx_map[s]
        prev = [x for x in p_hist.get(pk, []) if x[0] < dt]
        if prev:
            recent = prev[-20:]
            mins = np.array([x[1] for x in recent], dtype=np.float64)
            vals = np.array([x[s_i] for x in recent], dtype=np.float64)
            pfs = np.array([x[6] for x in recent], dtype=np.float64)
            min_mean_l.append(float(np.mean(mins)))
            min_sd_l.append(float(np.std(mins)) if len(mins) > 1 else 5.0)
            mean_stat_l.append(float(np.mean(vals)))
            pf36_l.append(float(np.clip(np.sum(pfs) / max(np.sum(mins), 10.0) * 36.0, 1.0, 6.0)))
            starter_l.append(int(prev[-1][7]))
            # Check B2B (previous game was yesterday)
            gap = (pd.Timestamp(dt) - pd.Timestamp(prev[-1][0])).days
            b2b_l.append(1 if gap == 1 else 0)
        else:
            min_mean_l.append(float(r["proj_min"]) if np.isfinite(r["proj_min"]) else 26.0)
            min_sd_l.append(5.5)
            mean_stat_l.append(np.nan)
            pf36_l.append(2.8)
            starter_l.append(1)
            b2b_l.append(0)

        ginfo = gl_map.get(r["gid"], {})
        sp_h = ginfo.get("spread_home", 0.0)
        if not np.isfinite(sp_h):
            sp_h = 0.0
        spread_l.append(sp_h if r["home"] == 1 else -sp_h)
        tot_l = ginfo.get("total_line", 225.0)
        if not np.isfinite(tot_l):
            tot_l = 225.0
        # Map Vegas total (~225 average) to pace_game proxy (~100 * total/225)
        pace_l.append(float(np.clip(100.0 * (tot_l / 225.0), 90.0, 112.0)))

    f3_out["min_mean"] = min_mean_l
    f3_out["min_sd"] = min_sd_l
    f3_out["mean_stat"] = mean_stat_l
    f3_out["p_pf36"] = pf36_l
    f3_out["starter_pf"] = starter_l
    f3_out["b2b"] = b2b_l
    f3_out["three_in_four"] = 0
    f3_out["team_spread_proxy"] = spread_l
    f3_out["blowout_proxy"] = np.abs(spread_l)
    f3_out["pace_game"] = pace_l
    f3_out["dvp_stat"] = 1.0
    return f3_out


def main():
    t0 = time.time()
    print(f"[Track C] Starting evaluation | SEED={SEED} | B_BOOT={B_BOOT} | RSS={get_rss_mb():.1f} MB")
    hist = load_historical_panel()
    pg_hist = build_unique_player_games(hist)
    print(f"[Track C] Loaded historical panel {hist.shape}, unique player-games {pg_hist.shape} | RSS={get_rss_mb():.1f} MB")

    results = {
        "meta": {
            "seed": SEED,
            "b_boot": B_BOOT,
            "c1_spec": "Joint Correlated Game-Script MC (M=2000, ecfa649fb asymmetric Q4 blowout + pure left-tail Gamma(6) foul truncation + Student-t margin + Gamma-Poisson counts)",
            "c2_spec": "Causal Player-Trajectory Kalman State-Space + Regime-Shift Innovation Jumps + Empirical-Bayes Priors + Heteroskedastic Rate Noise + Exact NegBin Predictive CDF",
            "zero_live_wiring": True,
        },
        "folds": {},
        "f3_kalshi_roi": {},
        "multiplicity_summary": [],
    }

    # --- FOLD F1 (Train 2023-24 -> Test 2024-25) & FOLD F2 (Train 2023-24+2024-25 -> Test 2025-26) ---
    fold_defs = [
        ("F1_2024_25", ["2023-24"], "2024-25"),
        ("F2_2025_26", ["2023-24", "2024-25"], "2025-26"),
    ]

    for fname, tr_seasons, te_season in fold_defs:
        tf0 = time.time()
        print(f"\n=== Running {fname}: Train {tr_seasons} -> Test {te_season} ===")
        tr_df = hist[hist["season"].isin(tr_seasons)].copy()
        tr_pg = pg_hist[pg_hist["season"].isin(tr_seasons)].copy()
        te_df = hist[hist["season"] == te_season].copy()

        # Verify zero event_id overlap
        assert len(set(tr_df["event_id"]) & set(te_df["event_id"])) == 0

        # 1. B0 (Rolling-Average Tabular Baseline)
        p_b0_te = fit_b0_rolling_tabular(tr_df, te_df)
        p_b1_tr = tr_df["nv_over"].values
        p_b1_te = te_df["nv_over"].values

        # 2. C2 (Player-Trajectory State-Space Model)
        c2 = StateSpaceC2(seed=SEED).fit(tr_df, tr_pg)
        # Filter strictly causally across tr + te seasons (date-by-date)
        pg_sub = pg_hist[pg_hist["season"].isin(tr_seasons + [te_season])].copy()
        st_sub = c2.filter_history(pg_sub)
        tr_df_c2 = tr_df.merge(st_sub.drop(columns=["date_et"]), on=["gid", "player_norm"], how="left")
        te_df_c2 = te_df.merge(st_sub.drop(columns=["date_et"]), on=["gid", "player_norm"], how="left")

        p_c2_tr = c2.predict_from_states(tr_df_c2)
        p_c2_te = c2.predict_from_states(te_df_c2)

        # 3. C1 (Standalone Game-Script MC Simulator) & C1+C2 Hybrid
        sim = GameScriptSimC1(n_draws=2000, batch_size=2000, seed=SEED).fit(tr_df, tr_pg)
        p_c1_tr = sim.predict(tr_df_c2, use_c2_states=False)
        p_c1_te = sim.predict(te_df_c2, use_c2_states=False)

        p_c1c2_tr = sim.predict(tr_df_c2, use_c2_states=True)
        p_c1c2_te = sim.predict(te_df_c2, use_c2_states=True)

        # 4. Market-Anchored Residual Models (fit strictly on train fold!)
        y_tr = tr_df["over"].values
        y_te = te_df["over"].values
        s_tr = tr_df["stat"].values
        s_te = te_df["stat"].values

        p_b1_c1_te, coef_c1 = fit_market_anchor(p_b1_tr, p_c1_tr, y_tr, s_tr, p_b1_te, p_c1_te, s_te)
        p_b1_c2_te, coef_c2 = fit_market_anchor(p_b1_tr, p_c2_tr, y_tr, s_tr, p_b1_te, p_c2_te, s_te)
        p_b1_c1c2_te, coef_c1c2 = fit_market_anchor(p_b1_tr, p_c1c2_tr, y_tr, s_tr, p_b1_te, p_c1c2_te, s_te)

        preds = {
            "B0_rolling": p_b0_te,
            "B1_market": p_b1_te,
            "C1_mc": p_c1_te,
            "C2_statespace": p_c2_te,
            "C1C2_hybrid": p_c1c2_te,
            "B1_plus_C1": p_b1_c1_te,
            "B1_plus_C2": p_b1_c2_te,
            "B1_plus_C1C2": p_b1_c1c2_te,
        }
        fold_res = evaluate_fold(
            fname, y_te, te_df["gid"].values, te_df["date_et"].values,
            preds, "B0_rolling", "B1_market", s_te, sides=None, price_ref=p_b1_te,
        )
        fold_res["anchor_coefs"] = {"B1_plus_C1": coef_c1, "B1_plus_C2": coef_c2, "B1_plus_C1C2": coef_c1c2}
        fold_res["c1_script_params"] = sim.script_params
        fold_res["c1_min_params"] = {k: round(float(v), 4) for k, v in sim.min_params.items()}
        results["folds"][fname] = fold_res

        print(f"  {fname} done in {time.time()-tf0:.1f}s | RSS={get_rss_mb():.1f} MB")
        for mname, e in fold_res["overall"].items():
            db1 = e["d_brier_vs_B1_game"]
            dl1 = e["d_ll_vs_B1_game"]
            print(f"    {mname:15s}: Brier={e['brier']:.5f} (dB1={db1['mean']:+.5f} [{db1['ci_lo']:+.5f},{db1['ci_hi']:+.5f}]) | LL={e['logloss']:.5f} (dB1={dl1['mean']:+.5f})")

        del tr_df, tr_pg, te_df, pg_sub, st_sub, tr_df_c2, te_df_c2, c2, sim
        gc.collect()

    # --- FOLD F3: Real Kalshi Asks (Dec 3-22, 2026), ZERO-REFIT (trained strictly pre-Dec-3: 2023-24..2025-26) ---
    tf3 = time.time()
    print(f"\n=== Running F3_Kalshi_Dec2026 (Zero-Refit, trained strictly on 2023-24..2025-26) ===")
    c2_all = StateSpaceC2(seed=SEED).fit(hist, pg_hist)
    st_all_hist = c2_all.filter_history(pg_hist)
    hist_c2 = hist.merge(st_all_hist.drop(columns=["date_et"]), on=["gid", "player_norm"], how="left")

    sim_all = GameScriptSimC1(n_draws=2000, batch_size=2000, seed=SEED).fit(hist, pg_hist)
    p_c1_hist = sim_all.predict(hist_c2, use_c2_states=False)
    p_c2_hist = c2_all.predict_from_states(hist_c2)
    p_c1c2_hist = sim_all.predict(hist_c2, use_c2_states=True)

    # Load F3 data & build causal features
    box26 = load_2026_boxscores()
    gl26 = load_2026_game_lines()
    f3_raw = load_f3_forward_tracker()
    f3 = build_f3_causal_features(f3_raw, box26, gl26, c2_all, pg_hist)

    # Compute P(X >= threshold) from C1, C2, C1+C2, then flip to 1 - P for side == "no"
    p_yes_c1 = sim_all.predict(f3, use_c2_states=False)
    p_yes_c2 = c2_all.predict_from_states(f3)
    p_yes_c1c2 = sim_all.predict(f3, use_c2_states=True)

    is_no = (f3["side"].values == "no")
    p_f3_c1 = np.where(is_no, 1.0 - p_yes_c1, p_yes_c1)
    p_f3_c2 = np.where(is_no, 1.0 - p_yes_c2, p_yes_c2)
    p_f3_c1c2 = np.where(is_no, 1.0 - p_yes_c1c2, p_yes_c1c2)
    p_f3_b0 = clip_p(f3["model_p"].values)
    p_f3_cal = clip_p(f3["cal_p"].values)
    p_f3_b1 = clip_p(f3["mid"].values)

    # Zero-refit market-anchored models: fit strictly on 2023-24..2025-26, apply to F3 using Kalshi mid as B1!
    p_f3_b1_c1, coef3_c1 = fit_market_anchor(
        hist["nv_over"].values, p_c1_hist, hist["over"].values, hist["stat"].values,
        p_f3_b1, p_f3_c1, f3["stat"].values,
    )
    p_f3_b1_c2, coef3_c2 = fit_market_anchor(
        hist["nv_over"].values, p_c2_hist, hist["over"].values, hist["stat"].values,
        p_f3_b1, p_f3_c2, f3["stat"].values,
    )
    p_f3_b1_c1c2, coef3_c1c2 = fit_market_anchor(
        hist["nv_over"].values, p_c1c2_hist, hist["over"].values, hist["stat"].values,
        p_f3_b1, p_f3_c1c2, f3["stat"].values,
    )

    f3_preds = {
        "B0_live_model_p": p_f3_b0,
        "B0_live_cal_p": p_f3_cal,
        "B1_kalshi_mid": p_f3_b1,
        "C1_mc": p_f3_c1,
        "C2_statespace": p_f3_c2,
        "C1C2_hybrid": p_f3_c1c2,
        "B1_plus_C1": p_f3_b1_c1,
        "B1_plus_C2": p_f3_b1_c2,
        "B1_plus_C1C2": p_f3_b1_c1c2,
    }
    f3_res = evaluate_fold(
        "F3_Kalshi_Dec2026", f3["y"].values, f3["gid"].values, f3["date_et"].values,
        f3_preds, "B0_live_model_p", "B1_kalshi_mid", f3["stat"].values,
        sides=f3["side"].values, price_ref=f3["ask"].values,
    )
    f3_res["anchor_coefs"] = {"B1_plus_C1": coef3_c1, "B1_plus_C2": coef3_c2, "B1_plus_C1C2": coef3_c1c2}
    results["folds"]["F3_Kalshi_Dec2026"] = f3_res

    print(f"  F3 done in {time.time()-tf3:.1f}s | RSS={get_rss_mb():.1f} MB")
    for mname, e in f3_res["overall"].items():
        db1 = e["d_brier_vs_B1_game"]
        dl1 = e["d_ll_vs_B1_game"]
        print(f"    {mname:16s}: Brier={e['brier']:.5f} (dB1={db1['mean']:+.5f} [{db1['ci_lo']:+.5f},{db1['ci_hi']:+.5f}]) | LL={e['logloss']:.5f} (dB1={dl1['mean']:+.5f})")

    # --- Real Kalshi Taker ROI on F3 (Exact Ceil Fee & Continuous Fee) ---
    asks = f3["ask"].values
    ys = f3["y"].values
    gids_f3 = f3["gid"].values
    dates_f3 = f3["date_et"].values
    f_ceil = kalshi_fee_ceil(asks)
    f_cont = kalshi_fee_cont(asks)

    for mname, p in f3_preds.items():
        if mname == "B1_kalshi_mid":
            continue
        results["f3_kalshi_roi"][mname] = {}
        for thr in (0.00, 0.02, 0.05):
            edge_ceil = p - asks - f_ceil
            sel = edge_ceil > thr
            pnl_ceil = ys[sel] - asks[sel] - f_ceil[sel]
            cost_ceil = asks[sel] + f_ceil[sel]
            pnl_cont = ys[sel] - asks[sel] - f_cont[sel]
            cost_cont = asks[sel] + f_cont[sel]
            results["f3_kalshi_roi"][mname][f"edge_gt_{int(thr*100)}pp"] = {
                "n_bets": int(sel.sum()),
                "hit_rate": round(float(np.mean(ys[sel])), 4) if sel.sum() > 0 else None,
                "mean_ask": round(float(np.mean(asks[sel])), 4) if sel.sum() > 0 else None,
                "ceil_fee_game": cluster_bootstrap_roi(pnl_ceil, cost_ceil, gids_f3[sel], seed=SEED + 41),
                "ceil_fee_date": cluster_bootstrap_roi(pnl_ceil, cost_ceil, dates_f3[sel], seed=SEED + 42),
                "cont_fee_game": cluster_bootstrap_roi(pnl_cont, cost_cont, gids_f3[sel], seed=SEED + 43),
            }

    # --- BH & Holm Multiplicity Adjustment across all Track C vs B1 tests (Overall F1, F2, F3) ---
    test_rows = []
    for fname in ["F1_2024_25", "F2_2025_26", "F3_Kalshi_Dec2026"]:
        ov = results["folds"][fname]["overall"]
        for mname in ["C1_mc", "C2_statespace", "C1C2_hybrid", "B1_plus_C1", "B1_plus_C2", "B1_plus_C1C2"]:
            e = ov[mname]
            test_rows.append({
                "fold": fname,
                "model": mname,
                "d_brier_vs_B1": e["d_brier_vs_B1_game"]["mean"],
                "p_brier_game": e["d_brier_vs_B1_game"]["p_two"],
                "p_brier_date": e["d_brier_vs_B1_date"]["p_two"],
                "d_ll_vs_B1": e["d_ll_vs_B1_game"]["mean"],
                "p_ll_game": e["d_ll_vs_B1_game"]["p_two"],
                "p_ll_date": e["d_ll_vs_B1_date"]["p_two"],
            })

    bh_bg, holm_bg = adjust_bh_holm([r["p_brier_game"] for r in test_rows])
    bh_lg, holm_lg = adjust_bh_holm([r["p_ll_game"] for r in test_rows])
    for i, r in enumerate(test_rows):
        r["bh_brier_game"] = bh_bg[i]
        r["holm_brier_game"] = holm_bg[i]
        r["bh_ll_game"] = bh_lg[i]
        r["holm_ll_game"] = holm_lg[i]
    results["multiplicity_summary"] = test_rows
    results["meta"]["runtime_sec"] = round(time.time() - t0, 2)
    results["meta"]["peak_rss_mb"] = round(get_rss_mb(), 1)

    out_path = os.path.join(OUT_DIR, "results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\n[Track C] Saved {out_path} | total time={results['meta']['runtime_sec']}s | peak RSS={results['meta']['peak_rss_mb']} MB")


if __name__ == "__main__":
    main()
