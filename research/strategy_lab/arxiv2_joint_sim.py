#!/usr/bin/env python3
"""
NBA Joint Game Simulator v1 (arXiv 2611.10152 — Gaussian Copula Box-Score Simulator).
Spec: research/strategy_lab/arxiv2_joint_sim_spec.md
Strict guardrails:
  - HOLDOUT: Strictly NO game on or after 2026-12-28 ET.
  - Paper-only, read-only on all files, zero live wiring, zero DB writes.
  - NO synthetic-ask ROI claims on fs_parlay_legs.parquet (Brier/log-loss/calibration ONLY).
  - Real Kalshi Dec 3-27, 2026 F3 panel (quote_time_log + results.jsonl + nba_box.parquet),
    explicitly dropping scalar/void_scalar DNP settlements, ET dates, spread <= 0.05.
  - Date- and game-clustered 95% bootstrap CIs (B=2000), BH & Holm across N_cells=36.
"""
from __future__ import annotations

import gc
import glob
import hashlib
import json
import math
import re
import resource
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import betainc, ndtr, ndtri

REPO = Path("/workspace/master-betting")
SPEC_PATH = REPO / "research/strategy_lab/arxiv2_joint_sim_spec.md"
OUT_JSON = REPO / "research/strategy_lab/arxiv2_joint_sim.json"
OUT_MD = REPO / "research/strategy_lab/arxiv2_joint_sim.md"

ET = ZoneInfo("America/New_York")
HOLDOUT_CUTOFF = "2026-12-27"  # Strictly NO game on or after 2026-12-28 ET
BAD_MMDD = ("11-28", "11-29")
SPREAD_MAX = 0.05
STATS = ("pts", "reb", "ast", "tpm")
STAT_IDX = {s: i for i, s in enumerate(STATS)}
S_DRAWS = 5000
B_BOOT = 2000
SEED = 20261230

PROP_SERIES_TO_STAT = {
    "KXNBAPTS": "pts",
    "KXNBAREB": "reb",
    "KXNBAAST": "ast",
    "KXNBA3PT": "tpm",
}
ALL_NBA_SERIES = {
    "KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL",
    "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT",
}
TEAM_NORM = {
    "GS": "GSW", "GSW": "GSW",
    "NO": "NOP", "NOP": "NOP",
    "NY": "NYK", "NYK": "NYK",
    "SA": "SAS", "SAS": "SAS",
    "UTAH": "UTA", "UTA": "UTA",
    "WSH": "WAS", "WAS": "WAS",
}

T0 = time.time()


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s | RSS {rss_mb():5.1f}MB] {msg}", flush=True)


def norm_team(t: str) -> str:
    s = str(t or "").upper().strip()
    return TEAM_NORM.get(s, s)


def norm_name(s: str) -> str:
    s = str(s or "").lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def brier_vec(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return (y - p) ** 2


def logloss_vec(y: np.ndarray, p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def bh_holm(pvals: list[float | None]):
    m = len(pvals)
    bh = [None] * m
    holm = [None] * m
    valid = [(i, float(p)) for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    k = len(valid)
    if k == 0:
        return bh, holm
    valid.sort(key=lambda x: x[1])
    running = 1.0
    for rank in range(k, 0, -1):
        idx, pv = valid[rank - 1]
        q = min(running, pv * k / rank)
        running = q
        bh[idx] = float(min(1.0, q))
    running = 0.0
    for rank in range(1, k + 1):
        idx, pv = valid[rank - 1]
        q = max(running, pv * (k - rank + 1))
        running = q
        holm[idx] = float(min(1.0, q))
    return bh, holm


def paired_cluster_boot(loss_sim: np.ndarray, loss_base: np.ndarray, clusters: np.ndarray, seed: int, Bn: int = B_BOOT):
    """Test H1: mean(loss_sim - loss_base) < 0 (improvement)."""
    diff = np.asarray(loss_sim, dtype=np.float64) - np.asarray(loss_base, dtype=np.float64)
    n = len(diff)
    if n == 0:
        return {"delta": None, "ci95": [None, None], "p_raw": None, "n_clusters": 0}
    est = float(diff.mean())
    _, inv = np.unique(np.asarray(clusters, dtype=str), return_inverse=True)
    C = int(inv.max()) + 1
    if C < 2:
        return {"delta": est, "ci95": [est, est], "p_raw": 1.0, "n_clusters": C}
    sums = np.bincount(inv, weights=diff, minlength=C)
    cnts = np.bincount(inv, minlength=C).astype(np.float64)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn).astype(np.float64)
    draws = (W @ sums) / np.maximum(W @ cnts, 1.0)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_raw = float((np.sum(draws >= 0.0) + 1) / (Bn + 1))
    return {"delta": est, "ci95": [float(lo), float(hi)], "p_raw": p_raw, "n_clusters": C}


def eval_cell(name: str, y: np.ndarray, p_sim: np.ndarray, p_base: np.ndarray, dates: np.ndarray, gids: np.ndarray, metric: str, seed: int):
    if len(y) == 0:
        return {
            "cell": name, "metric": metric, "n": 0, "n_games": 0, "n_days": 0,
            "date_min": None, "date_max": None,
            "sim_val": None, "base_val": None, "delta": None,
            "date_ci95": [None, None], "date_p": None,
            "game_ci95": [None, None], "game_p": None,
            "p_raw": None,
        }
    fn = brier_vec if metric == "brier" else logloss_vec
    ls = fn(y, p_sim)
    lb = fn(y, p_base)
    d_boot = paired_cluster_boot(ls, lb, dates, seed)
    g_boot = paired_cluster_boot(ls, lb, gids, seed + 17)
    # Conservative p-value: max of date-clustered and game-clustered p_raw
    p_cons = max(d_boot["p_raw"], g_boot["p_raw"])
    dts = np.unique(dates)
    return {
        "cell": name,
        "metric": metric,
        "n": int(len(y)),
        "n_games": int(len(np.unique(gids))),
        "n_days": int(len(dts)),
        "date_min": str(dts[0]),
        "date_max": str(dts[-1]),
        "sim_val": float(ls.mean()),
        "base_val": float(lb.mean()),
        "delta": float((ls - lb).mean()),
        "date_ci95": d_boot["ci95"],
        "date_p": d_boot["p_raw"],
        "game_ci95": g_boot["ci95"],
        "game_p": g_boot["p_raw"],
        "p_raw": float(p_cons),
    }


def fast_nb_ppf(U: np.ndarray, Z: np.ndarray, r: float, lam: np.ndarray) -> np.ndarray:
    """Exact Negative Binomial quantile inversion (100% identical to scipy.stats.nbinom.ppf)."""
    p = r / (r + lam)
    v = lam + (lam * lam) / r
    sd = np.sqrt(v)
    skew = (1.0 + 2.0 * lam / r) / np.maximum(sd, 1e-6)
    z_cf = Z + (skew / 6.0) * (Z * Z - 1.0)
    x = np.maximum(0, np.floor(lam + sd * z_cf)).astype(np.int32)
    idx = np.flatnonzero(betainc(r, x + 1.0, p) < U)
    while len(idx) > 0:
        x[idx] += 1
        idx = idx[betainc(r, x[idx] + 1.0, p[idx]) < U[idx]]
    pos = np.flatnonzero(x > 0)
    if len(pos) > 0:
        idx = pos[betainc(r, x[pos].astype(np.float64), p[pos]) >= U[pos]]
        while len(idx) > 0:
            x[idx] -= 1
            idx = idx[x[idx] > 0]
            if len(idx) > 0:
                idx = idx[betainc(r, x[idx].astype(np.float64), p[idx]) >= U[idx]]
    return x.astype(np.int16)


def make_psd_corr(mat: np.ndarray, eps: float = 1e-3) -> np.ndarray:
    mat = 0.5 * (mat + mat.T)
    vals, vecs = np.linalg.eigh(mat)
    vals = np.maximum(vals, eps)
    res = vecs @ np.diag(vals) @ vecs.T
    d = np.sqrt(np.diag(res))
    res = res / np.outer(d, d)
    np.fill_diagonal(res, 1.0)
    return res


# ---------------------------------------------------------------------------
# 1. Fit Walk-Forward Structural Parameters from Historical Seasons
# ---------------------------------------------------------------------------
def fit_sim_params(tg_train: pd.DataFrame, pf_train: pd.DataFrame) -> dict:
    """Strictly causal structural fit on training seasons only."""
    # Team-level game table (home rows only)
    hg = tg_train[tg_train["home"] == 1].copy()
    hg["total"] = hg["pts"] + hg["opp_pts"]
    hg["ot"] = (hg["periods"] > 4).astype(int)
    reg = hg[hg["ot"] == 0]
    ot = hg[hg["ot"] == 1]

    # Margin & Total residuals around simple team prior (or season mean)
    sigma_M = float(np.clip(reg["margin"].std(ddof=1), 10.0, 15.0))
    # Pace -> total slope
    reg_p = reg[["pace", "total", "margin"]].dropna()
    sigma_pace = float(reg_p["pace"].std(ddof=1))
    cov_pt = np.cov(reg_p["pace"], reg_p["total"])[0, 1]
    beta_pace = float(cov_pt / max(sigma_pace ** 2, 1e-6))
    tot_resid = reg_p["total"] - (reg_p["total"].mean() + beta_pace * (reg_p["pace"] - reg_p["pace"].mean()))
    sigma_T_perp = float(np.clip(tot_resid.std(ddof=1), 10.0, 22.0))
    sigma_T = float(np.sqrt((beta_pace * sigma_pace) ** 2 + sigma_T_perp ** 2))
    rho_TM = float(np.clip(np.corrcoef(tot_resid, reg_p["margin"])[0, 1], -0.25, 0.25))

    # OT increment
    mu_ot = float(max(12.0, ot["total"].mean() - reg["total"].mean())) if len(ot) >= 5 else 21.0
    sigma_ot = float(np.clip(ot["total"].std(ddof=1) * 0.5, 4.0, 12.0)) if len(ot) >= 5 else 7.0
    ot_rate = float(hg["ot"].mean())

    # Player-level played rows
    pl = pf_train[(pf_train["dnp"] == 0) & (pf_train["min"] > 0)].copy()
    # Attach game total/team pts and OT from tg_train
    tg_sub = tg_train[["gid", "team", "pts", "margin", "periods"]].drop_duplicates(["gid", "team"]).rename(columns={"pts": "team_pts"})
    pl = pl.merge(tg_sub, on=["gid", "team"], how="left", suffixes=("", "_tg"))
    pl["abs_margin"] = pl["margin"].abs()
    pl["ot"] = (pl["periods"] > 4).astype(float)

    # Player mean minutes in training set for blowout/OT slope
    p_min_mean = pl.groupby("pid")["min"].transform("mean")
    pl["min_dev"] = pl["min"] - p_min_mean
    abs_m_dev = pl["abs_margin"] - pl["abs_margin"].mean()

    gamma_blow = {}
    gamma_ot = {}
    for role_val, role_name in [(1, "starter"), (0, "bench")]:
        sub = pl[pl["starter"] == role_val].dropna(subset=["min_dev", "abs_margin", "ot"])
        if len(sub) > 100:
            X = np.column_stack([sub["abs_margin"] - sub["abs_margin"].mean(), sub["ot"] - sub["ot"].mean()])
            coef, _, _, _ = np.linalg.lstsq(X, sub["min_dev"].to_numpy(), rcond=None)
            gamma_blow[role_name] = float(np.clip(coef[0], -0.40, 0.40))
            gamma_ot[role_name] = float(np.clip(coef[1], 0.0, 6.0))
        else:
            gamma_blow[role_name] = -0.15 if role_val == 1 else 0.12
            gamma_ot[role_name] = 3.5 if role_val == 1 else 1.0

    # Within-team teammate minutes correlation (negative due to 240-min budget)
    # Estimate via team-game sum of variance vs variance of sum
    tm_grp = pl.groupby(["gid", "team"])["min_dev"]
    var_sum = float(tm_grp.sum().var(ddof=1))
    sum_var = float(pl.groupby(["gid", "team"])["min_dev"].apply(lambda s: (s ** 2).sum()).mean())
    n_avg = float(tm_grp.size().mean())
    rho_min_tm = float(np.clip((var_sum / max(sum_var, 1e-6) - 1.0) / max(n_avg - 1.0, 1.0), -0.12, -0.01))

    # Stat elasticities (alpha_k for minutes, delta_k for team_pts) & overdispersion phi_k
    alpha = {}
    delta = {}
    phi = {}
    p_means = pl.groupby("pid")[list(STATS)].transform("mean")
    t_pts_mean = pl["team_pts"].mean()
    resid_cols = {}
    for st in STATS:
        mu_p = p_means[st].to_numpy()
        y_s = pl[st].to_numpy(dtype=np.float64)
        min_r = np.clip(pl["min"].to_numpy() / np.maximum(p_min_mean.to_numpy(), 1.0), 0.1, 3.0)
        tp_r = np.clip(pl["team_pts"].fillna(t_pts_mean).to_numpy() / max(t_pts_mean, 80.0), 0.6, 1.5)
        ok = (mu_p >= 0.5) & (y_s >= 0) & np.isfinite(min_r) & np.isfinite(tp_r)
        # Fit log((y+0.5)/(mu+0.5)) ~ alpha * log(min_r) + delta * log(tp_r)
        X = np.column_stack([np.log(min_r[ok]), np.log(tp_r[ok])])
        Y = np.log((y_s[ok] + 0.5) / (mu_p[ok] + 0.5))
        coef, _, _, _ = np.linalg.lstsq(X, Y, rcond=None)
        a_k = float(np.clip(coef[0], 0.3, 1.4))
        d_k = float(np.clip(coef[1], -0.2, 1.5))
        alpha[st] = a_k
        delta[st] = d_k
        # Conditional expected value
        lam = np.maximum(mu_p, 0.05) * (min_r ** a_k) * (tp_r ** d_k)
        # NB overdispersion: Var(Y|lam) = lam + lam^2 / r -> r = mean(lam^2) / max(mean((Y-lam)^2 - lam), eps)
        excess_var = float(np.mean((y_s[ok] - lam[ok]) ** 2 - lam[ok]))
        mean_lam2 = float(np.mean(lam[ok] ** 2))
        if excess_var > 0.02 * mean_lam2:
            r_k = float(np.clip(mean_lam2 / excess_var, 1.5, 80.0))
        else:
            r_k = 80.0  # near-Poisson
        phi[st] = r_k
        # Standardized residual for copula correlation
        sd_lam = np.sqrt(lam + (lam ** 2) / r_k)
        resid_cols[st] = np.clip((y_s - lam) / np.maximum(sd_lam, 0.25), -5.0, 5.0)

    for st in STATS:
        pl[f"res_{st}"] = resid_cols[st]

    # Hierarchical Gaussian copula correlation matrices: sport -> posg -> player (pid)
    res_mat = pl[[f"res_{s}" for s in STATS]].dropna()
    sigma_sport = make_psd_corr(res_mat.corr().to_numpy())

    sigma_pos = {}
    if "posg" in pl.columns:
        for pg, grp in pl.groupby("posg"):
            sub = grp[[f"res_{s}" for s in STATS]].dropna()
            if len(sub) >= 200:
                sigma_pos[str(pg)] = make_psd_corr(sub.corr().to_numpy())

    sigma_player = {}
    n_player = {}
    for pid, grp in pl.groupby("pid"):
        sub = grp[[f"res_{s}" for s in STATS]].dropna()
        n_g = len(sub)
        if n_g >= 15:
            c = sub.corr().to_numpy()
            if np.all(np.isfinite(c)):
                sigma_player[str(pid)] = make_psd_corr(c)
                n_player[str(pid)] = int(n_g)

    # Weak teammate residual usage-competition correlation per stat
    rho_tm = {}
    for st in STATS:
        col = f"res_{st}"
        gsum_var = float(pl.groupby(["gid", "team"])[col].sum().var(ddof=1))
        gvar_sum = float(pl.groupby(["gid", "team"])[col].apply(lambda s: (s ** 2).sum()).mean())
        rho_tm[st] = float(np.clip((gsum_var / max(gvar_sum, 1e-6) - 1.0) / max(n_avg - 1.0, 1.0), -0.08, 0.08))

    return {
        "sigma_M": sigma_M,
        "sigma_T": sigma_T,
        "sigma_pace": sigma_pace,
        "beta_pace": beta_pace,
        "sigma_T_perp": sigma_T_perp,
        "rho_TM": rho_TM,
        "mu_ot": mu_ot,
        "sigma_ot": sigma_ot,
        "ot_rate": ot_rate,
        "gamma_blow": gamma_blow,
        "gamma_ot": gamma_ot,
        "rho_min_tm": rho_min_tm,
        "alpha": alpha,
        "delta": delta,
        "nb_r": phi,
        "sigma_sport": sigma_sport,
        "sigma_pos": sigma_pos,
        "sigma_player": sigma_player,
        "n_player": n_player,
        "rho_tm": rho_tm,
        "n_train_games": int(hg["gid"].nunique()),
        "n_train_player_games": int(len(pl)),
    }


def get_player_corr(params: dict, pid: str | None, posg: str | None, kappa: float = 30.0) -> np.ndarray:
    s_sport = params["sigma_sport"]
    s_pos = params["sigma_pos"].get(str(posg), s_sport) if posg is not None else s_sport
    base = 0.5 * s_pos + 0.5 * s_sport
    if pid is not None and str(pid) in params["sigma_player"]:
        n_i = params["n_player"][str(pid)]
        w_i = n_i / (n_i + kappa)
        return make_psd_corr(w_i * params["sigma_player"][str(pid)] + (1.0 - w_i) * base)
    return make_psd_corr(base)


# ---------------------------------------------------------------------------
# 2. Vectorized Single-Game Joint Simulator (S = 5,000 draws)
# ---------------------------------------------------------------------------
def simulate_game(
    gid: str,
    mu_M: float,
    mu_T: float,
    players: list[dict],
    params: dict,
    S: int = S_DRAWS,
    anchor_targets: dict | None = None,
) -> dict:
    """
    Simulate one NBA game jointly:
      - Pace, regulation total & margin, OT state, home/away scores, Q1/1H shares
      - Blowout- & OT-adjusted minutes with within-team conservation
      - Correlated discrete player box stats (PTS, REB, AST, 3PM) via shrunk Gaussian copula
    players: list of dicts with keys:
      key, team_is_home (0/1), starter (0/1), posg, pid, mu_min, sd_min, mu_stats (dict of 4 stats)
    anchor_targets: optional dict[(player_key, stat)] -> (line, target_p_over) for SIM_MARKET_ANCHORED
    """
    seed_val = int(hashlib.md5(f"{SEED}:{gid}".encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed_val)

    # 1. Pace & Team Scores
    z_pace = rng.standard_normal(S)
    z_t = rng.standard_normal(S)
    rho_tm_g = params["rho_TM"]
    z_m = rho_tm_g * z_t + math.sqrt(max(1.0 - rho_tm_g ** 2, 1e-6)) * rng.standard_normal(S)

    T_reg = mu_T + params["beta_pace"] * params["sigma_pace"] * z_pace + params["sigma_T_perp"] * z_t
    M_reg = mu_M + params["sigma_M"] * z_m

    # OT trigger when regulation margin rounds to 0 (|M_reg| < 0.5)
    ot_mask = np.abs(M_reg) < 0.5
    n_ot = int(ot_mask.sum())
    T_g = T_reg.copy()
    M_g = M_reg.copy()
    if n_ot > 0:
        dT_ot = np.maximum(4.0, params["mu_ot"] + params["sigma_ot"] * rng.standard_normal(n_ot))
        # OT margin breaks ties (cannot be 0)
        dM_ot = 0.25 * mu_M + 4.5 * rng.standard_normal(n_ot)
        dM_ot = np.where(np.abs(dM_ot) < 0.5, np.where(dM_ot >= 0, 1.0, -1.0), dM_ot)
        T_g[ot_mask] += dT_ot
        M_g[ot_mask] = dM_ot

    Y_H = np.maximum(60.0, 0.5 * (T_g + M_g))
    Y_A = np.maximum(60.0, 0.5 * (T_g - M_g))
    mu_YH = max(80.0, 0.5 * (mu_T + mu_M))
    mu_YA = max(80.0, 0.5 * (mu_T - mu_M))
    abs_M = np.abs(M_g)
    mean_abs_M = float(abs_M.mean())
    ot_f = ot_mask.astype(np.float64)

    # Quarter splits (Q1 & 1H derived from regulation scores — guarantees sum == Y_reg)
    # Empirical NBA quarter share ~ 0.25 each, SD ~ 0.035 per quarter
    q_raw_H = np.maximum(0.05, 0.25 + 0.035 * rng.standard_normal((4, S)))
    q_raw_H /= q_raw_H.sum(axis=0, keepdims=True)
    q_raw_A = np.maximum(0.05, 0.25 + 0.035 * rng.standard_normal((4, S)))
    q_raw_A /= q_raw_A.sum(axis=0, keepdims=True)
    Y_H_reg = np.maximum(60.0, 0.5 * (T_reg + M_reg))
    Y_A_reg = np.maximum(60.0, 0.5 * (T_reg - M_reg))
    Q1_H = Y_H_reg * q_raw_H[0]
    Q1_A = Y_A_reg * q_raw_A[0]
    H1_H = Y_H_reg * (q_raw_H[0] + q_raw_H[1])
    H1_A = Y_A_reg * (q_raw_A[0] + q_raw_A[1])

    # 2. Blowout-adjusted Minutes & Correlated Discrete Box Stats
    # Shared team-level minute & usage shocks per side (home=1, away=0)
    team_min_shock = {0: rng.standard_normal(S), 1: rng.standard_normal(S)}
    team_stat_shock = {
        0: rng.standard_normal((4, S)),
        1: rng.standard_normal((4, S)),
    }

    player_draws = {}
    rho_min_neg = abs(params["rho_min_tm"])

    for p in players:
        pkey = p["key"]
        is_h = int(p["team_is_home"])
        role = "starter" if int(p["starter"]) == 1 else "bench"
        mu_min = float(np.clip(p["mu_min"], 6.0, 42.0))
        sd_min = float(np.clip(p["sd_min"], 2.0, 12.0))

        # Minutes draw with slight negative teammate competition via alternating/independent mix
        # (Exact negative equicorrelation across teammates via subtracting team mean shock)
        u_min = rng.standard_normal(S) - math.sqrt(rho_min_neg) * team_min_shock[is_h]
        u_min /= math.sqrt(1.0 + rho_min_neg)
        m_s = (
            mu_min
            + params["gamma_blow"][role] * (abs_M - mean_abs_M)
            + params["gamma_ot"][role] * ot_f
            + sd_min * u_min
        )
        m_s = np.clip(m_s, 1.0, 48.0 + 5.0 * ot_f)

        min_ratio = np.clip(m_s / mu_min, 0.08, 2.5)
        tp_ratio = np.clip((Y_H / mu_YH) if is_h == 1 else (Y_A / mu_YA), 0.65, 1.45)

        # Correlated 4-stat Gaussian copula draws (4 x S)
        corr_i = get_player_corr(params, p.get("pid"), p.get("posg"))
        L = np.linalg.cholesky(corr_i)
        Z = L @ rng.standard_normal((4, S))

        # Mix weak teammate usage-competition shock per stat
        for k_idx, st in enumerate(STATS):
            rtm = params["rho_tm"][st]
            if abs(rtm) > 1e-4:
                sgn = 1.0 if rtm > 0 else -1.0
                w_tm = math.sqrt(abs(rtm))
                Z[k_idx] = math.sqrt(1.0 - abs(rtm)) * Z[k_idx] + sgn * w_tm * team_stat_shock[is_h][k_idx]

        U = np.clip(ndtr(Z), 1e-6, 1.0 - 1e-6)

        draws_c = {}
        draws_a = {}
        active_stats = p.get("active_stats") or list(p["mu_stats"].keys())
        for k_idx, st in enumerate(STATS):
            if st not in active_stats:
                continue
            a_k = params["alpha"][st]
            d_k = params["delta"][st]
            r_k = params["nb_r"][st]
            scale_s = (min_ratio ** a_k) * (tp_ratio ** d_k)
            mu_c = float(max(0.05, p["mu_stats"].get(st, 0.5)))

            lam_c = np.maximum(0.01, mu_c * scale_s)
            draws_c[st] = fast_nb_ppf(U[k_idx], Z[k_idx], r_k, lam_c)

            if anchor_targets is not None and (pkey, st) in anchor_targets:
                line_a, p_tgt = anchor_targets[(pkey, st)]
                k_thr = float(math.floor(line_a + 1e-9))
                sc_sub = scale_s[::20]
                lo, hi = 0.02, max(60.0, mu_c * 4.0 + line_a * 2.0)
                for _ in range(9):
                    mid_mu = 0.5 * (lo + hi)
                    lam_try = mid_mu * sc_sub
                    p_nb = r_k / (r_k + lam_try)
                    p_over = float(1.0 - betainc(r_k, k_thr + 1.0, p_nb).mean())
                    if p_over < p_tgt:
                        lo = mid_mu
                    else:
                        hi = mid_mu
                mu_a = 0.5 * (lo + hi)
                lam_a = np.maximum(0.01, mu_a * scale_s)
                draws_a[st] = fast_nb_ppf(U[k_idx], Z[k_idx], r_k, lam_a)
            else:
                draws_a[st] = draws_c[st]

        player_draws[pkey] = (draws_c, draws_a)

    return {
        "Y_H": Y_H,
        "Y_A": Y_A,
        "M_g": M_g,
        "T_g": T_g,
        "Q1_H": Q1_H,
        "Q1_A": Q1_A,
        "H1_H": H1_H,
        "H1_A": H1_A,
        "players": player_draws,
    }


# ---------------------------------------------------------------------------
# 3. Historical OOS Evaluation (F1: 2024-25, F2: 2025-26)
# ---------------------------------------------------------------------------
def run_historical_folds(tg: pd.DataFrame, pf: pd.DataFrame):
    log("Loading fs_parlay_legs.parquet (NBA subset, probability/Brier/LL ONLY)...")
    cols = [
        "sport", "season", "date", "gid", "entity", "player_key", "market", "side",
        "line", "fair", "hit", "price_source", "f_mean", "f_sd",
        "f_min_mean", "f_min_sd", "f_pct_min24", "f_blowout", "f_pace",
    ]
    fs = pd.read_parquet(REPO / "research/freebuff_runs/fs_parlay_legs.parquet", columns=cols)
    fs = fs[fs["sport"] == "NBA"].copy()
    fs["date"] = fs["date"].astype(str).str[:10]
    fs = fs[~fs["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    fs = fs[fs["market"].isin(STATS)].copy()
    fs["gid"] = fs["gid"].astype(str)
    fs["side_yes"] = (fs["side"].astype(str).str.upper() == "YES").astype(int)
    fs["y"] = pd.to_numeric(fs["hit"], errors="coerce")
    fs["fair"] = pd.to_numeric(fs["fair"], errors="coerce")
    fs = fs.dropna(subset=["y", "fair", "line", "f_mean", "f_min_mean"]).reset_index(drop=True)
    fs["y"] = fs["y"].astype(int)

    # Map player_key / entity to team_is_home using pf (strictly pregame roster membership)
    # Build causal team-game prior spread & total from tg
    tg_s = tg.copy()
    tg_s["gid"] = tg_s["gid"].astype(str)
    hg = tg_s[tg_s["home"] == 1].sort_values(["date", "gid"]).copy()
    # Use strictly causal rolling team net_rtg & pace already in team_games.pkl (t_net_rtg, t_pace)
    t_prior = tg_s[["gid", "team", "t_net_rtg", "t_pace", "t_def_rtg"]].drop_duplicates(["gid", "team"])
    hg = hg.merge(t_prior.rename(columns={"team": "opp", "t_net_rtg": "opp_net_rtg", "t_pace": "opp_pace", "t_def_rtg": "opp_def_rtg"}), on=["gid", "opp"], how="left")
    hg["mu_M_prior"] = (hg["t_net_rtg"].fillna(0.0) - hg["opp_net_rtg"].fillna(0.0)) + 2.5
    pace_est = 0.5 * (hg["t_pace"].fillna(99.5) + hg["opp_pace"].fillna(99.5))
    hg["mu_T_prior"] = np.clip(2.26 * pace_est, 205.0, 245.0)
    game_anchors = {
        str(r.gid): (float(r.mu_M_prior), float(r.mu_T_prior), str(r.team), str(r.opp))
        for r in hg.itertuples(index=False)
    }

    # Build (gid, norm_name) -> (team, home, starter, posg, pid) lookup from athletes + pf
    ath_map = {}
    for ap in glob.glob(str(REPO / "data/nba_factors/athletes/*.json")):
        try:
            j = json.load(open(ap))
            pid = str(j.get("id", Path(ap).stem))
            nm = j.get("displayName") or j.get("fullName") or ""
            if nm:
                ath_map[pid] = norm_name(nm)
        except Exception:
            continue
    pf_s = pf[["gid", "pid", "team", "home", "starter", "posg"]].copy()
    pf_s["gid"] = pf_s["gid"].astype(str)
    pf_s["pid"] = pf_s["pid"].astype(str)
    pf_s["nname"] = pf_s["pid"].map(ath_map).fillna("")
    pf_lookup = {}
    for r in pf_s.itertuples(index=False):
        if r.nname:
            pf_lookup[(r.gid, r.nname)] = (str(r.team), int(r.home), int(r.starter), str(r.posg), r.pid)
    log(f"Built historical athlete lookup: {len(ath_map)} athletes, {len(pf_lookup):,} (gid, player) keys")

    fold_results = {}
    fold_cells = []

    fold_defs = [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]

    for fname, train_seasons, test_season in fold_defs:
        log(f"=== Running {fname}: fit on {train_seasons} -> test on {test_season} ===")
        tg_tr = tg[tg["season"].isin(train_seasons)]
        pf_tr = pf[pf["season"].isin(train_seasons)]
        params = fit_sim_params(tg_tr, pf_tr)
        log(
            f"  {fname} fitted: sigma_M={params['sigma_M']:.2f}, sigma_T={params['sigma_T']:.2f}, "
            f"beta_pace={params['beta_pace']:.2f}, gamma_blow={params['gamma_blow']}, "
            f"nb_r={ {k: round(v,2) for k,v in params['nb_r'].items()} }, "
            f"sport_corr_pts_tpm={params['sigma_sport'][0,3]:.3f}"
        )

        sub = fs[fs["season"] == test_season].copy()
        sub["nname"] = sub["entity"].map(norm_name)

        # Evaluate game-by-game
        causal_y, causal_psim, causal_pbase, causal_dt, causal_gid = [], [], [], [], []
        alt_y, alt_psim, alt_pbase, alt_dt, alt_gid = [], [], [], [], []
        pair_y, pair_psim, pair_pind, pair_dt, pair_gid, pair_tax = [], [], [], [], [], []

        g_groups = list(sub.groupby("gid", sort=True))
        n_g_done = 0
        for gid, gdf in g_groups:
            if gid not in game_anchors:
                continue
            mu_M, mu_T, home_tm, away_tm = game_anchors[gid]
            gdate = str(gdf["date"].iloc[0])

            # Build player list for this game
            p_info = {}
            anchor_targets = {}
            anchor_leg_ids = set()

            # Group by (nname, market) to pick 1 main anchor rung (closest to fair=0.50 on YES)
            for (nn, mk), mg in gdf.groupby(["nname", "market"]):
                if nn not in p_info:
                    lk = pf_lookup.get((gid, nn))
                    if lk is not None:
                        tm, is_h, st_r, posg, pid = lk
                    else:
                        tm, is_h, st_r, posg, pid = home_tm, 1, int(mg["f_pct_min24"].iloc[0] >= 0.5), "G", None
                    p_info[nn] = {
                        "key": nn,
                        "team": tm,
                        "team_is_home": is_h,
                        "starter": st_r,
                        "posg": posg,
                        "pid": pid,
                        "mu_min": float(mg["f_min_mean"].iloc[0]),
                        "sd_min": float(mg["f_min_sd"].iloc[0]) if np.isfinite(mg["f_min_sd"].iloc[0]) else 5.0,
                        "mu_stats": {},
                    }
                p_info[nn]["mu_stats"][mk] = float(max(0.05, mg["f_mean"].iloc[0]))

                # Pick main anchor rung (YES row closest to 0.50, or convert NO row to YES)
                yes_rows = mg[mg["side_yes"] == 1]
                if len(yes_rows) > 0:
                    best_idx = (yes_rows["fair"] - 0.50).abs().idxmin()
                    row_a = yes_rows.loc[best_idx]
                    p_over = float(np.clip(row_a["fair"], 0.02, 0.98))
                    anchor_targets[(nn, mk)] = (float(row_a["line"]), p_over)
                    anchor_leg_ids.add((nn, mk, float(row_a["line"])))
                else:
                    best_idx = (mg["fair"] - 0.50).abs().idxmin()
                    row_a = mg.loc[best_idx]
                    p_over = float(np.clip(1.0 - row_a["fair"], 0.02, 0.98))
                    anchor_targets[(nn, mk)] = (float(row_a["line"]), p_over)
                    anchor_leg_ids.add((nn, mk, float(row_a["line"])))

            players_list = list(p_info.values())
            if not players_list:
                continue

            # Run unified simulation returning both SIM_CAUSAL and SIM_MARKET_ANCHORED (shared RNG)
            sim = simulate_game(gid, mu_M, mu_T, players_list, params, S=S_DRAWS, anchor_targets=anchor_targets)

            # Score marginals
            rep_legs = []  # 1 representative YES leg per (player, stat) for pair joints
            seen_rep = set()

            for r in gdf.itertuples(index=False):
                nn = r.nname
                mk = r.market
                ln = float(r.line)
                sy = int(r.side_yes)
                draws_c = sim["players"][nn][0][mk]
                draws_a = sim["players"][nn][1][mk]
                p_over_c = float((draws_c > ln).mean())
                p_over_a = float((draws_a > ln).mean())
                pc = p_over_c if sy == 1 else (1.0 - p_over_c)
                pa = p_over_a if sy == 1 else (1.0 - p_over_a)

                causal_y.append(int(r.y))
                causal_psim.append(pc)
                causal_pbase.append(float(r.fair))
                causal_dt.append(gdate)
                causal_gid.append(gid)

                if (nn, mk, ln) not in anchor_leg_ids:
                    alt_y.append(int(r.y))
                    alt_psim.append(pa)
                    alt_pbase.append(float(r.fair))
                    alt_dt.append(gdate)
                    alt_gid.append(gid)

                # Collect 1 representative leg per (player, stat) — the main YES rung
                if sy == 1 and (nn, mk, ln) in anchor_leg_ids and (nn, mk) not in seen_rep:
                    seen_rep.add((nn, mk))
                    rep_legs.append((nn, mk, ln, int(r.y), float(r.fair), p_info[nn]["team"], draws_a > ln))

            # Score same-game pairs (up to 200 pairs per game deterministically)
            n_rep = len(rep_legs)
            if n_rep >= 2:
                pair_idx = []
                for i in range(n_rep):
                    for j in range(i + 1, n_rep):
                        pair_idx.append((i, j))
                if len(pair_idx) > 200:
                    prng = np.random.default_rng(int(hashlib.md5(f"pair:{gid}".encode()).hexdigest()[:8], 16))
                    sel = prng.choice(len(pair_idx), size=200, replace=False)
                    pair_idx = [pair_idx[k] for k in sel]
                for i, j in pair_idx:
                    n1, m1, l1, y1, f1, t1, ev1 = rep_legs[i]
                    n2, m2, l2, y2, f2, t2, ev2 = rep_legs[j]
                    p_joint = float((ev1 & ev2).mean())
                    p_ind = float(f1 * f2)
                    pair_y.append(int(y1 and y2))
                    pair_psim.append(p_joint)
                    pair_pind.append(p_ind)
                    pair_dt.append(gdate)
                    pair_gid.append(gid)
                    if n1 == n2:
                        tax = "same_player_pts_3pm" if {m1, m2} == {"pts", "tpm"} else "same_player_cross_stat"
                    elif t1 == t2:
                        tax = "teammates"
                    else:
                        tax = "opponents"
                    pair_tax.append(tax)

            n_g_done += 1
            if n_g_done % 150 == 0:
                log(f"  {fname}: simulated {n_g_done}/{len(g_groups)} games...")

        # Compute 6 formal cells for this fold
        cy, cps, cpb, cdt, cgid = np.array(causal_y), np.array(causal_psim), np.array(causal_pbase), np.array(causal_dt), np.array(causal_gid)
        ay, aps, apb, adt, agid = np.array(alt_y), np.array(alt_psim), np.array(alt_pbase), np.array(alt_dt), np.array(alt_gid)
        py, pps, ppi, pdt, pgid = np.array(pair_y), np.array(pair_psim), np.array(pair_pind), np.array(pair_dt), np.array(pair_gid)

        fold_cells.extend([
            eval_cell(f"{fname}_causal_all_brier", cy, cps, cpb, cdt, cgid, "brier", SEED + 100),
            eval_cell(f"{fname}_causal_all_ll", cy, cps, cpb, cdt, cgid, "ll", SEED + 101),
            eval_cell(f"{fname}_anchored_alt_brier", ay, aps, apb, adt, agid, "brier", SEED + 102),
            eval_cell(f"{fname}_anchored_alt_ll", ay, aps, apb, adt, agid, "ll", SEED + 103),
            eval_cell(f"{fname}_pair_joint_brier", py, pps, ppi, pdt, pgid, "brier", SEED + 104),
            eval_cell(f"{fname}_pair_joint_ll", py, pps, ppi, pdt, pgid, "ll", SEED + 105),
        ])

        # Taxonomy breakdown for historical pairs
        ptax = np.array(pair_tax)
        tax_summary = {}
        for tname in ["same_player_pts_3pm", "same_player_cross_stat", "teammates", "opponents"]:
            m = ptax == tname
            if m.sum() > 0:
                tax_summary[tname] = {
                    "n": int(m.sum()),
                    "realized_joint": float(py[m].mean()),
                    "sim_joint": float(pps[m].mean()),
                    "indep_joint": float(ppi[m].mean()),
                    "brier_sim": float(brier_vec(py[m], pps[m]).mean()),
                    "brier_indep": float(brier_vec(py[m], ppi[m]).mean()),
                    "ll_sim": float(logloss_vec(py[m], pps[m]).mean()),
                    "ll_indep": float(logloss_vec(py[m], ppi[m]).mean()),
                }

        fold_results[fname] = {
            "train_seasons": train_seasons,
            "test_season": test_season,
            "n_games_sim": n_g_done,
            "params_summary": {
                "sigma_M": round(params["sigma_M"], 3),
                "sigma_T": round(params["sigma_T"], 3),
                "beta_pace": round(params["beta_pace"], 3),
                "gamma_blow": {k: round(v, 4) for k, v in params["gamma_blow"].items()},
                "alpha": {k: round(v, 3) for k, v in params["alpha"].items()},
                "delta": {k: round(v, 3) for k, v in params["delta"].items()},
                "nb_r": {k: round(v, 2) for k, v in params["nb_r"].items()},
                "sport_corr": [[round(float(x), 3) for x in row] for row in params["sigma_sport"]],
            },
            "pair_taxonomy": tax_summary,
        }
        log(f"  {fname} done: {n_g_done} games, {len(cy):,} causal legs, {len(ay):,} alt legs, {len(py):,} pairs")

    return fold_results, fold_cells


# ---------------------------------------------------------------------------
# 4. Dec 3-27, 2026 Real Kalshi Panel (F3) — ALL 7 NBA Series
# ---------------------------------------------------------------------------
def load_f3_box_and_priors():
    nb = pd.read_parquet(REPO / "research/creative/work/nba_box.parquet")
    nb["date"] = nb["game_date"].astype(str).str[:10]
    # STRICT HOLDOUT CUTOFF
    nb = nb[nb["date"] <= HOLDOUT_CUTOFF].copy()
    nb["gid"] = nb["game_id"].astype(str)
    nb["team"] = nb["team"].map(norm_team)
    nb["nname"] = nb["athlete_display_name"].map(norm_name)
    nb["is_home"] = (nb["home_away"].astype(str).str.lower() == "home").astype(int)

    # Game-level final scores
    gm = nb[nb["is_home"] == 1].groupby("gid", as_index=False).agg(
        date=("date", "first"),
        home_team=("team", "first"),
        home_score=("team_score", "first"),
        away_score=("opponent_team_score", "first"),
    )
    away_m = nb[nb["is_home"] == 0].groupby("gid", as_index=False).agg(away_team=("team", "first"))
    gm = gm.merge(away_m, on="gid", how="left")
    gm["margin_home"] = gm["home_score"] - gm["away_score"]
    gm["total_score"] = gm["home_score"] + gm["away_score"]
    game_scores = {
        str(r.gid): {
            "date": str(r.date),
            "home_team": str(r.home_team),
            "away_team": str(r.away_team),
            "home_score": float(r.home_score),
            "away_score": float(r.away_score),
            "margin_home": float(r.margin_home),
            "total_score": float(r.total_score),
        }
        for r in gm.itertuples(index=False)
    }

    # Strictly causal player priors (.shift(1) sorted by date, gid) on played games
    played = nb[(nb["dnp"] == False) & (nb["minutes"] > 0)].sort_values(["nname", "date", "gid"]).copy()
    played["starter_f"] = played["starter"].astype(float)
    g = played.groupby("nname", sort=False)
    played["prior_n"] = g.cumcount().astype(float)
    played["prior_min_mean"] = g["minutes"].transform(lambda s: s.expanding().mean().shift(1))
    played["prior_min_sd"] = g["minutes"].transform(lambda s: s.expanding().std(ddof=0).shift(1))
    played["prior_starter"] = g["starter_f"].transform(lambda s: s.expanding().mean().shift(1))
    col_map = {"pts": "points", "reb": "rebounds", "ast": "assists", "tpm": "threes"}
    for st, col in col_map.items():
        played[f"prior_mean_{st}"] = g[col].transform(lambda s: s.expanding().mean().shift(1))

    prior_by_gid_player = {}
    for r in played.itertuples(index=False):
        prior_by_gid_player[(str(r.gid), str(r.nname))] = {
            "team": str(r.team),
            "is_home": int(r.is_home),
            "starter": int(r.prior_starter >= 0.5) if np.isfinite(r.prior_starter) else int(r.starter),
            "prior_n": float(r.prior_n),
            "mu_min": float(r.prior_min_mean) if np.isfinite(r.prior_min_mean) else float(r.minutes),
            "sd_min": float(r.prior_min_sd) if (np.isfinite(r.prior_min_sd) and r.prior_min_sd > 0.5) else 5.0,
            "mu_stats": {
                "pts": float(r.prior_mean_pts) if np.isfinite(r.prior_mean_pts) else np.nan,
                "reb": float(r.prior_mean_reb) if np.isfinite(r.prior_mean_reb) else np.nan,
                "ast": float(r.prior_mean_ast) if np.isfinite(r.prior_mean_ast) else np.nan,
                "tpm": float(r.prior_mean_tpm) if np.isfinite(r.prior_mean_tpm) else np.nan,
            },
        }
    log(f"Loaded F3 nba_box (<= {HOLDOUT_CUTOFF}): {len(gm)} games, {len(played):,} played player-game rows")
    return game_scores, prior_by_gid_player


def load_results_jsonl():
    res = {}
    n_scalar = 0
    with open(REPO / "research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            ser = t.split("-")[0]
            if ser not in PROP_SERIES_TO_STAT:
                continue
            r = str(d.get("result", "")).lower()
            if r in ("yes", "no"):
                res[t] = 1 if r == "yes" else 0
            elif "scalar" in r:
                n_scalar += 1
    log(f"Loaded results.jsonl NBA prop binary outcomes: {len(res):,} (dropped {n_scalar} scalar/void_scalar DNP)")
    return res, n_scalar


def load_f3_qtl(game_scores: dict, res_map: dict):
    """Scan quote_time_log for all 7 NBA series (strictly pregame, <= 2026-12-27 ET)."""
    snaps = sorted(glob.glob(str(REPO / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    pre_snaps = [s for s in snaps if Path(s).name <= "snap_20261228T0500Z.parquet"]

    cols = [
        "snapshot_ts_utc", "sport", "series", "ticker", "kalshi_title", "yes_sub_title",
        "line", "game_id", "game_start_utc", "game_date_pt", "minutes_to_tip",
        "pregame", "side", "bid", "ask", "ask_valid", "mid", "model_status",
    ]
    # Keep latest pregame liquid snapshot per (ticker, side) + track full coverage across all NBA tickers
    latest = {}
    cov_all = {}
    cov_modeled = {}

    for sp in pre_snaps:
        try:
            d = pd.read_parquet(sp, columns=cols)
        except Exception:
            continue
        d = d[(d["sport"] == "NBA") & (d["series"].isin(ALL_NBA_SERIES))]
        if len(d) == 0:
            continue
        d = d.copy()
        d["gid"] = d["game_id"].astype(str)
        # Filter strictly to games in game_scores (which are all <= 2026-12-27 ET!)
        d = d[d["gid"].isin(game_scores)]
        if len(d) == 0:
            continue

        # Track coverage of unique tickers per series (pre-holdout)
        for ser, g in d.groupby("series"):
            cov_all.setdefault(str(ser), set()).update(g["ticker"].unique())
            mod = g.loc[g["model_status"] == "ok", "ticker"].unique()
            cov_modeled.setdefault(str(ser), set()).update(mod)

        # Filter to pregame liquid quotes (minutes_to_tip >= 5, spread <= 0.05)
        mtt = pd.to_numeric(d["minutes_to_tip"], errors="coerce")
        bid = pd.to_numeric(d["bid"], errors="coerce")
        ask = pd.to_numeric(d["ask"], errors="coerce")
        mid = pd.to_numeric(d["mid"], errors="coerce")
        ok = (
            (d["pregame"] == True)
            & (mtt >= 5.0)
            & (d["ask_valid"] == True)
            & bid.notna() & ask.notna() & mid.notna()
            & (ask > bid - 1e-9)
            & ((ask - bid) <= SPREAD_MAX + 1e-9)
            & (mid >= 0.01) & (mid <= 0.99)
        )
        d = d[ok]
        for r in d.itertuples(index=False):
            key = (str(r.ticker), str(r.side).lower())
            ts = str(r.snapshot_ts_utc)
            prev = latest.get(key)
            if prev is None or ts > prev[0]:
                latest[key] = (
                    ts, str(r.series), str(r.gid), str(r.kalshi_title),
                    str(r.yes_sub_title), float(r.line) if pd.notna(r.line) else np.nan,
                    float(r.bid), float(r.ask), float(r.mid), float(r.minutes_to_tip),
                    str(r.model_status),
                )

    rows = []
    for (ticker, side), v in latest.items():
        ts, ser, gid, title, ysub, line, bid, ask, mid, mtt, mstat = v
        gs = game_scores[gid]
        gdate = gs["date"]
        if gdate > HOLDOUT_CUTOFF or gdate < "2026-12-03":
            continue
        sy = 1 if side == "yes" else 0

        if ser == "KXNBAGAME":
            t_code = norm_team(ticker.split("-")[-1])
            if t_code == gs["home_team"]:
                y_yes = 1 if gs["margin_home"] > 0 else 0
                is_home_bet = 1
            elif t_code == gs["away_team"]:
                y_yes = 1 if gs["margin_home"] < 0 else 0
                is_home_bet = 0
            else:
                continue
            y = y_yes if sy == 1 else (1 - y_yes)
            rows.append({
                "ticker": ticker, "series": ser, "gid": gid, "date": gdate,
                "side_yes": sy, "line": 0.0, "is_home_bet": is_home_bet,
                "player": "", "stat": "ml", "y": int(y),
                "bid": bid, "ask": ask, "mid": mid, "mtt": mtt, "model_status": mstat,
            })
        elif ser == "KXNBASPREAD":
            if not np.isfinite(line):
                continue
            suf = ticker.split("-")[-1]
            t_code = norm_team("".join(c for c in suf if c.isalpha()))
            if t_code == gs["home_team"]:
                y_yes = 1 if gs["margin_home"] > line else 0
                is_home_bet = 1
            elif t_code == gs["away_team"]:
                y_yes = 1 if (-gs["margin_home"]) > line else 0
                is_home_bet = 0
            else:
                continue
            y = y_yes if sy == 1 else (1 - y_yes)
            rows.append({
                "ticker": ticker, "series": ser, "gid": gid, "date": gdate,
                "side_yes": sy, "line": line, "is_home_bet": is_home_bet,
                "player": "", "stat": "spread", "y": int(y),
                "bid": bid, "ask": ask, "mid": mid, "mtt": mtt, "model_status": mstat,
            })
        elif ser == "KXNBATOTAL":
            if not np.isfinite(line):
                continue
            y_yes = 1 if gs["total_score"] > line else 0
            y = y_yes if sy == 1 else (1 - y_yes)
            rows.append({
                "ticker": ticker, "series": ser, "gid": gid, "date": gdate,
                "side_yes": sy, "line": line, "is_home_bet": -1,
                "player": "", "stat": "total", "y": int(y),
                "bid": bid, "ask": ask, "mid": mid, "mtt": mtt, "model_status": mstat,
            })
        elif ser in PROP_SERIES_TO_STAT:
            if ticker not in res_map or not np.isfinite(line):
                continue
            # Parse player name from kalshi_title ("Cedric Coward: 30+ points")
            p_nm = title.split(":")[0].strip() if ":" in title else ysub.split(":")[0].strip()
            nn = norm_name(p_nm)
            y_yes = res_map[ticker]
            y = y_yes if sy == 1 else (1 - y_yes)
            rows.append({
                "ticker": ticker, "series": ser, "gid": gid, "date": gdate,
                "side_yes": sy, "line": line, "is_home_bet": -1,
                "player": nn, "stat": PROP_SERIES_TO_STAT[ser], "y": int(y),
                "bid": bid, "ask": ask, "mid": mid, "mtt": mtt, "model_status": mstat,
            })

    qdf = pd.DataFrame(rows).sort_values(["date", "gid", "series", "ticker", "side_yes"]).reset_index(drop=True)
    coverage = {
        ser: {
            "total_tickers": len(cov_all.get(ser, set())),
            "currently_modeled_ok": len(cov_modeled.get(ser, set())),
            "sim_priceable": len(cov_all.get(ser, set())),
        }
        for ser in sorted(ALL_NBA_SERIES)
    }
    log(f"Loaded F3 Real-Kalshi QTL: {len(qdf):,} liquid settled legs across {qdf['date'].nunique()} dates ({qdf['date'].min()}..{qdf['date'].max()}), {qdf['gid'].nunique()} games")
    return qdf, coverage


def infer_kalshi_game_anchors(gdf: pd.DataFrame, params: dict) -> tuple[float, float]:
    """Infer strictly pregame market-implied (mu_M_home, mu_T) from Kalshi spread/total mids."""
    sig_M = params["sigma_M"]
    sig_T = params["sigma_T"]

    # Spread -> mu_M_home
    sp_est = []
    sp = gdf[(gdf["series"] == "KXNBASPREAD") & (gdf["side_yes"] == 1) & (gdf["mid"] >= 0.15) & (gdf["mid"] <= 0.85)]
    for r in sp.itertuples(index=False):
        z = float(ndtri(np.clip(r.mid, 0.01, 0.99)))
        if r.is_home_bet == 1:
            # P(M_home > L) = mid => mu_M = L + sig_M * z
            sp_est.append(float(r.line) + sig_M * z)
        else:
            # P(-M_home > L) = mid => P(M_home < -L) = mid => mu_M = -L - sig_M * z
            sp_est.append(-float(r.line) - sig_M * z)
    if sp_est:
        mu_M = float(np.median(sp_est))
    else:
        ml = gdf[(gdf["series"] == "KXNBAGAME") & (gdf["side_yes"] == 1)]
        if len(ml) > 0:
            r0 = ml.iloc[0]
            z = float(ndtri(np.clip(r0["mid"], 0.02, 0.98)))
            mu_M = sig_M * z if r0["is_home_bet"] == 1 else -sig_M * z
        else:
            mu_M = 2.5

    # Total -> mu_T
    tot_est = []
    tot = gdf[(gdf["series"] == "KXNBATOTAL") & (gdf["side_yes"] == 1) & (gdf["mid"] >= 0.15) & (gdf["mid"] <= 0.85)]
    for r in tot.itertuples(index=False):
        z = float(ndtri(np.clip(r.mid, 0.01, 0.99)))
        tot_est.append(float(r.line) + sig_T * z)
    mu_T = float(np.median(tot_est)) if tot_est else 226.0
    return float(np.clip(mu_M, -25.0, 25.0)), float(np.clip(mu_T, 195.0, 260.0))


def run_f3_kalshi(tg_all: pd.DataFrame, pf_all: pd.DataFrame):
    log("=== Running F3: fit on 2023-26 -> test on Dec 3-27, 2026 Real Kalshi ===")
    params = fit_sim_params(tg_all, pf_all)
    log(
        f"  F3 fitted: sigma_M={params['sigma_M']:.2f}, sigma_T={params['sigma_T']:.2f}, "
        f"gamma_blow={params['gamma_blow']}, nb_r={ {k: round(v,2) for k,v in params['nb_r'].items()} }, "
        f"sport_corr_pts_tpm={params['sigma_sport'][0,3]:.3f}"
    )

    # Also build historical player name -> (pid, posg) for hierarchical shrinkage on F3!
    ath_to_pid = {}
    for ap in glob.glob(str(REPO / "data/nba_factors/athletes/*.json")):
        try:
            j = json.load(open(ap))
            pid = str(j.get("id", Path(ap).stem))
            nm = j.get("displayName") or j.get("fullName") or ""
            if nm:
                ath_to_pid[norm_name(nm)] = pid
        except Exception:
            continue
    pid_to_posg = pf_all.groupby("pid")["posg"].last().to_dict()
    pid_to_posg = {str(k): str(v) for k, v in pid_to_posg.items()}

    game_scores, prior_by_gp = load_f3_box_and_priors()
    res_map, n_scalar = load_results_jsonl()
    qdf, coverage = load_f3_qtl(game_scores, res_map)

    # Collectors for Family B (marginals)
    buckets = {
        "ml": ([], [], [], [], []),
        "spread": ([], [], [], [], []),
        "total": ([], [], [], [], []),
        "prop_causal": ([], [], [], [], []),
        "prop_anc_alt": ([], [], [], [], []),
        "prop_anc_85_95": ([], [], [], [], []),
    }
    # Collectors for Family C (same-game pairs)
    pair_buckets = {
        "same_player_cross_stat": ([], [], [], [], []),
        "same_player_pts_3pm": ([], [], [], [], []),
        "teammates": ([], [], [], [], []),
        "opponents": ([], [], [], [], []),
        "prop_x_gameline": ([], [], [], [], []),
        "band_85_95": ([], [], [], [], []),
    }

    monotonic_checks = 0
    monotonic_pass = 0
    n_games_sim = 0
    n_props_matched_prior = 0

    for gid, gdf in qdf.groupby("gid", sort=True):
        gs = game_scores[gid]
        gdate = gs["date"]
        mu_M, mu_T = infer_kalshi_game_anchors(gdf, params)

        # Build player list for all props in this game that have strictly causal priors
        prop_gdf = gdf[gdf["series"].isin(PROP_SERIES_TO_STAT)]
        p_info = {}
        anchor_targets = {}
        anchor_leg_keys = set()

        for (nn, st), mg in prop_gdf.groupby(["player", "stat"]):
            pr = prior_by_gp.get((gid, nn))
            if pr is None or pr["prior_n"] < 3:
                continue
            mu_s = pr["mu_stats"].get(st, np.nan)
            if not np.isfinite(mu_s):
                continue
            if nn not in p_info:
                pid = ath_to_pid.get(nn)
                posg = pid_to_posg.get(pid) if pid else "G"
                p_info[nn] = {
                    "key": nn,
                    "team": pr["team"],
                    "team_is_home": pr["is_home"],
                    "starter": pr["starter"],
                    "posg": posg,
                    "pid": pid,
                    "mu_min": pr["mu_min"],
                    "sd_min": pr["sd_min"],
                    "mu_stats": {k: (v if np.isfinite(v) else 0.5) for k, v in pr["mu_stats"].items()},
                    "active_stats": set(),
                }
            p_info[nn]["active_stats"].add(st)
            # Main anchor rung for SIM_MARKET_ANCHORED: YES rung closest to mid=0.50
            yes_m = mg[mg["side_yes"] == 1]
            if len(yes_m) > 0:
                bidx = (yes_m["mid"] - 0.50).abs().idxmin()
                ra = yes_m.loc[bidx]
                p_over = float(np.clip(ra["mid"], 0.02, 0.98))
                anchor_targets[(nn, st)] = (float(ra["line"]), p_over)
                anchor_leg_keys.add((nn, st, float(ra["line"])))
            else:
                bidx = (mg["mid"] - 0.50).abs().idxmin()
                ra = mg.loc[bidx]
                p_over = float(np.clip(1.0 - ra["mid"], 0.02, 0.98))
                anchor_targets[(nn, st)] = (float(ra["line"]), p_over)
                anchor_leg_keys.add((nn, st, float(ra["line"])))

        players_list = list(p_info.values())
        sim_a = simulate_game(gid, mu_M, mu_T, players_list, params, S=S_DRAWS, anchor_targets=anchor_targets)
        n_games_sim += 1

        # Coherence / monotonicity check across alt rungs in sim_a
        for nn, (_, ddict) in sim_a["players"].items():
            for st, dr in ddict.items():
                probs = [(dr > k + 0.5).mean() for k in range(0, 20, 2)]
                monotonic_checks += 1
                if all(probs[i] >= probs[i + 1] - 1e-12 for i in range(len(probs) - 1)):
                    monotonic_pass += 1

        # Score game-level markets (derived from the SAME sim!)
        rep_game_legs = []  # (kind, label, y, mid, event_mask_S)
        for ser_nm, bkey in [("KXNBAGAME", "ml"), ("KXNBASPREAD", "spread"), ("KXNBATOTAL", "total")]:
            sg = gdf[gdf["series"] == ser_nm]
            best_rep = None
            best_dist = 99.0
            for r in sg.itertuples(index=False):
                if ser_nm == "KXNBAGAME":
                    ev_yes = (sim_a["M_g"] > 0) if r.is_home_bet == 1 else (sim_a["M_g"] < 0)
                elif ser_nm == "KXNBASPREAD":
                    ev_yes = (sim_a["M_g"] > r.line) if r.is_home_bet == 1 else ((-sim_a["M_g"]) > r.line)
                else:
                    ev_yes = sim_a["T_g"] > r.line
                ev = ev_yes if r.side_yes == 1 else (~ev_yes)
                ps = float(ev.mean())
                b = buckets[bkey]
                b[0].append(int(r.y)); b[1].append(ps); b[2].append(float(r.mid)); b[3].append(gdate); b[4].append(gid)
                # Representative game leg: YES side closest to 0.50 mid (home ML, main spread, main total)
                if r.side_yes == 1 and (ser_nm != "KXNBAGAME" or r.is_home_bet == 1):
                    dist = abs(float(r.mid) - 0.50)
                    if dist < best_dist:
                        best_dist = dist
                        best_rep = (bkey, r.ticker, int(r.y), float(r.mid), ev)
            if best_rep is not None:
                rep_game_legs.append(best_rep)

        # Score player props & collect representative legs for pairs
        rep_prop_legs = []  # (player, stat, team, y, mid, ev_mask_S)
        seen_prop_rep = set()
        band85_legs = []    # (entity_key, stat, team, y, mid, ev_mask_S) — 1 per (player, stat) in 0.85-0.95 ask
        seen_b85 = set()

        for r in prop_gdf.itertuples(index=False):
            nn = r.player
            st = r.stat
            if nn not in sim_a["players"] or st not in sim_a["players"][nn][0]:
                continue
            n_props_matched_prior += 1
            ln = float(r.line)
            sy = int(r.side_yes)
            dc_arr = sim_a["players"][nn][0][st]
            da_arr = sim_a["players"][nn][1][st]
            ev_c = (dc_arr > ln) if sy == 1 else (dc_arr <= ln)
            ev_a = (da_arr > ln) if sy == 1 else (da_arr <= ln)
            pc = float(ev_c.mean())
            pa = float(ev_a.mean())

            b = buckets["prop_causal"]
            b[0].append(int(r.y)); b[1].append(pc); b[2].append(float(r.mid)); b[3].append(gdate); b[4].append(gid)

            if (nn, st, ln) not in anchor_leg_keys:
                ba = buckets["prop_anc_alt"]
                ba[0].append(int(r.y)); ba[1].append(pa); ba[2].append(float(r.mid)); ba[3].append(gdate); ba[4].append(gid)
                if 0.85 <= float(r.ask) <= 0.95:
                    b85 = buckets["prop_anc_85_95"]
                    b85[0].append(int(r.y)); b85[1].append(pa); b85[2].append(float(r.mid)); b85[3].append(gdate); b85[4].append(gid)

            # Representative YES leg (main anchor rung) for same-game pair joint tests
            if sy == 1 and (nn, st, ln) in anchor_leg_keys and (nn, st) not in seen_prop_rep:
                seen_prop_rep.add((nn, st))
                rep_prop_legs.append((nn, st, p_info[nn]["team"], int(r.y), float(r.mid), ev_a))

            # Representative 0.85-0.95 ask leg (closest to 0.90 ask) per (player, stat)
            if 0.85 <= float(r.ask) <= 0.95 and (nn, st) not in seen_b85:
                seen_b85.add((nn, st))
                band85_legs.append((nn, st, p_info[nn]["team"], int(r.y), float(r.mid), ev_a))

        # Build same-game pairs (Family C)
        # Note: for pair joint probability, we also compute the sim's pure correlation ratio
        # using SIM_MARKET_ANCHORED draws (whose marginals at the main rung match Kalshi mid!).
        n_rp = len(rep_prop_legs)
        for i in range(n_rp):
            n1, s1, t1, y1, m1, ev1 = rep_prop_legs[i]
            for j in range(i + 1, n_rp):
                n2, s2, t2, y2, m2, ev2 = rep_prop_legs[j]
                pj = float((ev1 & ev2).mean())
                pi = float(m1 * m2)
                yj = int(y1 and y2)
                if n1 == n2:
                    pb = pair_buckets["same_player_cross_stat"]
                    pb[0].append(yj); pb[1].append(pj); pb[2].append(pi); pb[3].append(gdate); pb[4].append(gid)
                    if {s1, s2} == {"pts", "tpm"}:
                        pb2 = pair_buckets["same_player_pts_3pm"]
                        pb2[0].append(yj); pb2[1].append(pj); pb2[2].append(pi); pb2[3].append(gdate); pb2[4].append(gid)
                elif t1 == t2:
                    pb = pair_buckets["teammates"]
                    pb[0].append(yj); pb[1].append(pj); pb[2].append(pi); pb[3].append(gdate); pb[4].append(gid)
                else:
                    pb = pair_buckets["opponents"]
                    pb[0].append(yj); pb[1].append(pj); pb[2].append(pi); pb[3].append(gdate); pb[4].append(gid)

            # Prop x Game-line pairs
            for gkind, gtick, yg, mg_mid, evg in rep_game_legs:
                pj = float((ev1 & evg).mean())
                pi = float(m1 * mg_mid)
                yj = int(y1 and yg)
                pb = pair_buckets["prop_x_gameline"]
                pb[0].append(yj); pb[1].append(pj); pb[2].append(pi); pb[3].append(gdate); pb[4].append(gid)

        # 0.85-0.95 ask band same-game pairs (cap 150 pairs/game deterministically)
        n_b85 = len(band85_legs)
        if n_b85 >= 2:
            b_idx = [(i, j) for i in range(n_b85) for j in range(i + 1, n_b85) if not (band85_legs[i][0] == band85_legs[j][0] and band85_legs[i][1] == band85_legs[j][1])]
            if len(b_idx) > 150:
                prng = np.random.default_rng(int(hashlib.md5(f"b85:{gid}".encode()).hexdigest()[:8], 16))
                sel = prng.choice(len(b_idx), size=150, replace=False)
                b_idx = [b_idx[k] for k in sel]
            for i, j in b_idx:
                n1, s1, t1, y1, m1, ev1 = band85_legs[i]
                n2, s2, t2, y2, m2, ev2 = band85_legs[j]
                pj = float((ev1 & ev2).mean())
                pi = float(m1 * m2)
                yj = int(y1 and y2)
                pb = pair_buckets["band_85_95"]
                pb[0].append(yj); pb[1].append(pj); pb[2].append(pi); pb[3].append(gdate); pb[4].append(gid)

    # Evaluate Family B (12 cells)
    f3_cells = []
    b_map = [
        ("F3_game_ml", "ml"),
        ("F3_game_spread", "spread"),
        ("F3_game_total", "total"),
        ("F3_prop_causal_all", "prop_causal"),
        ("F3_prop_anchored_alt", "prop_anc_alt"),
        ("F3_prop_anchored_85_95", "prop_anc_85_95"),
    ]
    for idx_b, (cname, bkey) in enumerate(b_map):
        y, ps, pm, dt, gd = [np.array(x) for x in buckets[bkey]]
        f3_cells.append(eval_cell(f"{cname}_brier", y, ps, pm, dt, gd, "brier", SEED + 200 + 2 * idx_b))
        f3_cells.append(eval_cell(f"{cname}_ll", y, ps, pm, dt, gd, "ll", SEED + 201 + 2 * idx_b))

    # Evaluate Family C (12 cells) + joint calibration table
    pair_cal = {}
    c_map = [
        ("F3_pair_same_player_cross_stat", "same_player_cross_stat"),
        ("F3_pair_same_player_pts_3pm", "same_player_pts_3pm"),
        ("F3_pair_teammates", "teammates"),
        ("F3_pair_opponents", "opponents"),
        ("F3_pair_prop_x_gameline", "prop_x_gameline"),
        ("F3_pair_85_95_band", "band_85_95"),
    ]
    for idx_c, (cname, pkey) in enumerate(c_map):
        y, ps, pi, dt, gd = [np.array(x) for x in pair_buckets[pkey]]
        f3_cells.append(eval_cell(f"{cname}_brier", y, ps, pi, dt, gd, "brier", SEED + 300 + 2 * idx_c))
        f3_cells.append(eval_cell(f"{cname}_ll", y, ps, pi, dt, gd, "ll", SEED + 301 + 2 * idx_c))
        if len(y) > 0:
            real_j = float(y.mean())
            sim_j = float(ps.mean())
            ind_j = float(pi.mean())
            pair_cal[pkey] = {
                "n_pairs": int(len(y)),
                "n_games": int(len(np.unique(gd))),
                "n_days": int(len(np.unique(dt))),
                "realized_joint": real_j,
                "sim_joint": sim_j,
                "indep_joint": ind_j,
                "realized_lift_vs_indep": float(real_j / max(ind_j, 1e-6)),
                "sim_lift_vs_indep": float(sim_j / max(ind_j, 1e-6)),
                "abs_cal_err_sim": abs(real_j - sim_j),
                "abs_cal_err_indep": abs(real_j - ind_j),
            }

    f3_summary = {
        "n_games_sim": n_games_sim,
        "n_scalar_dnp_dropped": n_scalar,
        "n_props_matched_prior": n_props_matched_prior,
        "monotonicity_checks": monotonic_checks,
        "monotonicity_pass": monotonic_pass,
        "monotonicity_rate": float(monotonic_pass / max(monotonic_checks, 1)),
        "coverage": coverage,
        "coverage_totals": {
            "total_kalshi_nba_tickers": sum(v["total_tickers"] for v in coverage.values()),
            "currently_modeled_ok": sum(v["currently_modeled_ok"] for v in coverage.values()),
            "sim_priceable": sum(v["sim_priceable"] for v in coverage.values()),
            "newly_covered_game_line_tickers": sum(
                coverage[s]["total_tickers"] - coverage[s]["currently_modeled_ok"]
                for s in ["KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL"]
            ),
            "additional_unquoted_families_ready": ["Team Totals", "1Q/1H Period Lines", "STL/BLK/TOV Props"],
        },
        "pair_calibration": pair_cal,
        "params_summary": {
            "sigma_M": round(params["sigma_M"], 3),
            "sigma_T": round(params["sigma_T"], 3),
            "beta_pace": round(params["beta_pace"], 3),
            "gamma_blow": {k: round(v, 4) for k, v in params["gamma_blow"].items()},
            "alpha": {k: round(v, 3) for k, v in params["alpha"].items()},
            "delta": {k: round(v, 3) for k, v in params["delta"].items()},
            "nb_r": {k: round(v, 2) for k, v in params["nb_r"].items()},
            "sport_corr": [[round(float(x), 3) for x in row] for row in params["sigma_sport"]],
        },
    }
    return f3_summary, f3_cells


def main():
    spec_sha = hashlib.sha256(SPEC_PATH.read_bytes()).hexdigest()
    log(f"Starting arxiv2_joint_sim.py | Spec SHA-256: {spec_sha}")

    tg = pd.read_pickle(REPO / "data/nba_factors/team_games.pkl")
    pf = pd.read_pickle(REPO / "data/nba_factors/player_features.pkl")
    # Normalize integer season (2023 -> "2023-24") and filter strictly to 2023-26
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", "2023": "2023-24", "2024": "2024-25", "2025": "2025-26", "2023-24": "2023-24", "2024-25": "2024-25", "2025-26": "2025-26"}
    tg["season"] = tg["season"].map(smap)
    pf["season"] = pf["season"].map(smap)
    hist_seasons = ["2023-24", "2024-25", "2025-26"]
    tg = tg[tg["season"].isin(hist_seasons)].copy()
    pf = pf[pf["season"].isin(hist_seasons)].copy()
    log(f"Loaded nba_factors (2023-26): team_games={len(tg):,}, player_features={len(pf):,}")

    hist_res, hist_cells = run_historical_folds(tg, pf)
    gc.collect()
    f3_res, f3_cells = run_f3_kalshi(tg, pf)

    all_cells = hist_cells + f3_cells
    assert len(all_cells) == 36, f"Expected 36 formal cells, got {len(all_cells)}"

    pvals = [c["p_raw"] for c in all_cells]
    bh_q, holm_q = bh_holm(pvals)
    for c, bq, hq in zip(all_cells, bh_q, holm_q):
        c["bh_q"] = bq
        c["holm_q"] = hq
        c["ci_both_lt0"] = (
            c["date_ci95"][1] is not None
            and c["game_ci95"][1] is not None
            and c["date_ci95"][1] < 0.0
            and c["game_ci95"][1] < 0.0
        )
        c["bh_pass"] = bool(bq is not None and bq <= 0.05 and c["ci_both_lt0"])
        c["holm_pass"] = bool(hq is not None and hq <= 0.05 and c["ci_both_lt0"])

    # Determine Verdict per preregistered spec
    f3_marg_pass = [c for c in all_cells[12:24] if c["bh_pass"]]
    f3_pair_pass = [c for c in all_cells[24:36] if c["bh_pass"]]
    f3_pair_tax_passed = {c["cell"].rsplit("_", 1)[0] for c in f3_pair_pass}
    hist_pair_dir = all(
        (c["delta"] is not None and c["delta"] < 0)
        for c in all_cells if "pair_joint" in c["cell"]
    )
    f3_n_days = max((c["n_days"] for c in all_cells[12:36] if c["n_days"]), default=0)

    if f3_n_days >= 14 and (len(f3_marg_pass) >= 1 or (len(f3_pair_tax_passed) >= 2 and hist_pair_dir)):
        verdict = "SHADOW_LEAD"
    elif len(f3_pair_tax_passed) >= 1 or f3_res["coverage_totals"]["newly_covered_game_line_tickers"] > 0:
        verdict = "TOOL_ONLY"
    else:
        verdict = "NO_EDGE"

    out = {
        "spec_sha256": spec_sha,
        "holdout_cutoff_et": HOLDOUT_CUTOFF,
        "n_cells": len(all_cells),
        "n_bh_pass": sum(c["bh_pass"] for c in all_cells),
        "n_holm_pass": sum(c["holm_pass"] for c in all_cells),
        "f3_n_days": f3_n_days,
        "verdict": verdict,
        "ncaab_status": "Excluded from v1: data/cbb/summaries has 379 games and Kalshi quote_time_log/results.jsonl have 0 NCAAB player-prop markets.",
        "historical_folds": hist_res,
        "f3_real_kalshi": f3_res,
        "cells": all_cells,
        "runtime_sec": round(time.time() - T0, 1),
        "peak_rss_mb": round(rss_mb(), 1),
    }
    OUT_JSON.write_text(json.dumps(out, indent=2))

    # Write concise Markdown report
    md_lines = [
        "# NBA Joint Game Simulator v1 (arXiv 2611.10152) — Verified Results",
        "",
        f"- **Spec SHA-256:** `{spec_sha}`",
        f"- **Holdout Cutoff:** Strictly `<= {HOLDOUT_CUTOFF}` ET (Dec 28–Feb 25 untouched)",
        f"- **Formal Cells:** `N_cells = {len(all_cells)}` | **BH Pass:** `{out['n_bh_pass']}/{len(all_cells)}` | **Holm Pass:** `{out['n_holm_pass']}/{len(all_cells)}`",
        f"- **Verdict:** **`{verdict}`** (F3 `n_days = {f3_n_days}`, runtime `{out['runtime_sec']}s`, peak RSS `{out['peak_rss_mb']} MB`)",
        "",
        "## Coverage (Dec 3–27, 2026 Real Kalshi NBA Markets)",
        f"- Total Kalshi NBA tickers in QTL: **{f3_res['coverage_totals']['total_kalshi_nba_tickers']:,}** across 7 series",
        f"- Currently modeled (`model_status == 'ok'`): **{f3_res['coverage_totals']['currently_modeled_ok']:,}**",
        f"- Priceable by unified joint simulator: **{f3_res['coverage_totals']['sim_priceable']:,}** (100% of QTL NBA tickers; +{f3_res['coverage_totals']['newly_covered_game_line_tickers']:,} unmodeled game-line tickers across ML/Spread/Total)",
        f"- Cross-rung monotonicity rate: **{f3_res['monotonicity_rate']*100:.2f}%** ({f3_res['monotonicity_pass']}/{f3_res['monotonicity_checks']})",
        f"- Dropped DNP `scalar`/`void_scalar` settlements: **{f3_res['n_scalar_dnp_dropped']}**",
        "",
        "## F3 Same-Game Pair Joint-Hit Calibration (Sim vs Independence)",
        "| Taxonomy | n_pairs | n_games | n_days | Realized | Sim Joint | Indep | Real Lift | Sim Lift |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for k, v in f3_res["pair_calibration"].items():
        md_lines.append(
            f"| {k} | {v['n_pairs']:,} | {v['n_games']} | {v['n_days']} | "
            f"{v['realized_joint']:.4f} | {v['sim_joint']:.4f} | {v['indep_joint']:.4f} | "
            f"{v['realized_lift_vs_indep']:.3f}x | {v['sim_lift_vs_indep']:.3f}x |"
        )
    md_lines.extend([
        "",
        "## All 36 Preregistered Formal Cells",
        "| Cell | Metric | n | Games | Days | Sim | Base | Delta | Date 95% CI | Game 95% CI | BH q | Holm q | Pass |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|:---:|",
    ])
    for c in all_cells:
        dci = f"[{c['date_ci95'][0]:+.5f}, {c['date_ci95'][1]:+.5f}]" if c["date_ci95"][0] is not None else "n/a"
        gci = f"[{c['game_ci95'][0]:+.5f}, {c['game_ci95'][1]:+.5f}]" if c["game_ci95"][0] is not None else "n/a"
        sv = f"{c['sim_val']:.5f}" if c["sim_val"] is not None else "n/a"
        bv = f"{c['base_val']:.5f}" if c["base_val"] is not None else "n/a"
        dv = f"{c['delta']:+.5f}" if c["delta"] is not None else "n/a"
        bq = f"{c['bh_q']:.4f}" if c["bh_q"] is not None else "n/a"
        hq = f"{c['holm_q']:.4f}" if c["holm_q"] is not None else "n/a"
        md_lines.append(
            f"| {c['cell']} | {c['metric']} | {c['n']:,} | {c['n_games']} | {c['n_days']} | "
            f"{sv} | {bv} | {dv} | {dci} | {gci} | {bq} | {hq} | {'YES' if c['bh_pass'] else 'no'} |"
        )
    OUT_MD.write_text("\n".join(md_lines) + "\n")
    log(f"DONE! Verdict={verdict} | BH={out['n_bh_pass']}/36 | Holm={out['n_holm_pass']}/36 | Saved {OUT_JSON.name} & {OUT_MD.name}")


if __name__ == "__main__":
    main()
