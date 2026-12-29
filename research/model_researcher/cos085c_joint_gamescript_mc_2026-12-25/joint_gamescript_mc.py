"""Joint NBA Game-Script Monte Carlo Simulator (CoS-085C Deliverable 3).

Models coupled game-level and player-level mechanisms behind simultaneous
downside-tail prop busts (e.g. 2026-12-25 MIA@BOS):
  1. Heavy-tailed Student-t game margin M_g around pregame expected spread.
  2. Symmetric blowout starter-pull minutes haircuts on BOTH losing & winning teams.
  3. 2-component player minutes mixture (normal rotation + foul-trouble/early-exit
     downside regime) with soft teammate minutes conservation.
  4. Shared game pace multiplier P_g.
  5. Margin-coupled team offensive efficiency / shooting shock E_{t,g} driving
     PTS, 3PM, and AST simultaneously (team-shooting-to-assist coupling) and
     missed-shot REB environment.
  6. Conditional NB2 (Poisson-Gamma) discrete count production driven by a
     within-team empirical Gaussian residual copula.

Strictly paper-only; all parameters fit on TRAIN (2023-24 & 2024-25 seasons)
and frozen before OOS evaluation.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats as sp_stats


STATS = ("pts", "reb", "ast", "tpm")
MARGIN_BINS = (0.0, 8.0, 15.0, 20.0, 25.0, 30.0, 1e9)
MARGIN_BIN_LABELS = ("0_8", "8_15", "15_20", "20_25", "25_30", "30_plus")


def _margin_bucket_idx(abs_margin: np.ndarray) -> np.ndarray:
    edges = np.array([8.0, 15.0, 20.0, 25.0, 30.0], dtype=np.float64)
    return np.digitize(abs_margin, edges, right=False)


def _nearest_psd(mat: np.ndarray) -> np.ndarray:
    a = 0.5 * (mat + mat.T)
    vals, vecs = np.linalg.eigh(a)
    vals = np.maximum(vals, 1e-6)
    a = (vecs * vals) @ vecs.T
    d = np.sqrt(np.maximum(np.diag(a), 1e-12))
    a = a / np.outer(d, d)
    np.fill_diagonal(a, 1.0)
    return a


def compute_lag1_player_expectations(
    pf: pd.DataFrame,
    prior_games: float = 6.0,
) -> pd.DataFrame:
    """Compute strictly lag-1 expanding/EWMA pregame player expectations.

    Zero lookahead: for each (pid, game), uses only games with strictly earlier date.
    """
    df = pf.sort_values(["date", "gid", "pid"]).copy()
    df["date_str"] = df["date"].astype(str)

    # Role priors computed on training rows only or global lag-1; we use simple
    # starter/bench defaults shrunk toward lag-1 expanding history.
    role_min = {1: 31.0, 0: 17.0}
    role_rates = {
        "pts": {1: 0.50, 0: 0.42},
        "reb": {1: 0.19, 0: 0.18},
        "ast": {1: 0.11, 0: 0.09},
        "tpm": {1: 0.055, 0: 0.048},
    }

    n = len(df)
    exp_min = np.zeros(n, dtype=np.float64)
    exp_rates = {s: np.zeros(n, dtype=np.float64) for s in STATS}
    prior_n = np.zeros(n, dtype=np.int32)

    # Vectorized groupby-shift cumulative sums per player (fast & strictly lag-1)
    # Note: one player plays at most 1 game per date, so cumsum - current is strictly lag-1.
    g = df.groupby("pid", sort=False)
    cnt = g.cumcount().to_numpy(dtype=np.float64)
    prior_n[:] = cnt.astype(np.int32)

    # Exponentially weighted moving average (halflife ~15 games) via lag-1 shift
    # For speed and exactness, blend season-to-date expanding mean + recent 10g rolling mean
    min_vals = df["min"].to_numpy(dtype=np.float64)
    starter_vals = df["starter"].to_numpy(dtype=np.int32)

    cum_min = g["min"].cumsum().to_numpy(dtype=np.float64) - min_vals
    roll10_min = (
        g["min"]
        .transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
        .to_numpy(dtype=np.float64)
    )
    prior_m = np.where(starter_vals == 1, role_min[1], role_min[0])
    exp_all_min = (cum_min + prior_games * prior_m) / (cnt + prior_games)
    has_roll = np.isfinite(roll10_min) & (cnt >= 3)
    exp_min = np.where(has_roll, 0.55 * exp_all_min + 0.45 * roll10_min, exp_all_min)
    # Starter/bench adjustment if role switched relative to recent average
    df["exp_min"] = np.clip(exp_min, 4.0, 42.0)
    df["prior_games"] = prior_n

    for s in STATS:
        s_vals = df[s].to_numpy(dtype=np.float64)
        cum_s = g[s].cumsum().to_numpy(dtype=np.float64) - s_vals
        pr = np.where(starter_vals == 1, role_rates[s][1], role_rates[s][0])
        # Shrink per-minute rate with prior_games * prior_m minutes
        prior_min_wt = prior_games * prior_m
        rate_exp = (cum_s + prior_min_wt * pr) / np.maximum(cum_min + prior_min_wt, 1.0)
        # Recent 12-game rate blend
        roll_s = (
            g[s]
            .transform(lambda x: x.shift(1).rolling(12, min_periods=1).sum())
            .to_numpy(dtype=np.float64)
        )
        roll_m = (
            g["min"]
            .transform(lambda x: x.shift(1).rolling(12, min_periods=1).sum())
            .to_numpy(dtype=np.float64)
        )
        rate_roll = (roll_s + 60.0 * rate_exp) / np.maximum(roll_m + 60.0, 1.0)
        has_r = np.isfinite(rate_roll) & (cnt >= 5)
        rate = np.where(has_r, 0.60 * rate_exp + 0.40 * rate_roll, rate_exp)
        df[f"exp_{s}_pm"] = np.clip(rate, 0.002, 2.0)

    return df


def compute_lag1_team_expectations(tg: pd.DataFrame) -> pd.DataFrame:
    """Strictly lag-1 team net rating, pace, and offensive rating expectations."""
    df = tg.sort_values(["date", "gid", "team"]).copy()
    g = df.groupby(["season", "team"], sort=False)
    cnt = g.cumcount().to_numpy(dtype=np.float64)

    # Lag-1 expanding team margin, pace, ortg (shrunk with 8-game prior)
    prior_g = 8.0
    for col, default, out_col in [
        ("margin", 0.0, "exp_net_rtg"),
        ("pace", 99.0, "exp_team_pace"),
    ]:
        vals = df[col].fillna(default).to_numpy(dtype=np.float64)
        cs = g[col].transform(lambda s: s.fillna(default).cumsum()).to_numpy(dtype=np.float64) - vals
        df[out_col] = (cs + prior_g * default) / (cnt + prior_g)

    ortg = (df["pts_box"] / np.maximum(df["poss"], 50.0) * 100.0).fillna(113.0)
    df["ortg"] = ortg
    cs_o = df.groupby(["season", "team"], sort=False)["ortg"].cumsum().to_numpy(dtype=np.float64) - ortg.to_numpy(dtype=np.float64)
    df["exp_ortg"] = (cs_o + prior_g * 113.0) / (cnt + prior_g)
    return df


def fit_gamescript_params(train_pf: pd.DataFrame, train_tg: pd.DataFrame) -> Dict:
    """Fit all structural Joint Game-Script MC parameters strictly on TRAIN data."""
    tg = compute_lag1_team_expectations(train_tg)
    pf = compute_lag1_player_expectations(train_pf)

    # Merge home/away game-level expectations
    home_tg = tg[tg["home"] == 1][["gid", "team", "opp", "margin", "pace", "ortg", "exp_net_rtg", "exp_team_pace", "exp_ortg"]].copy()
    away_tg = tg[tg["home"] == 0][["gid", "team", "ortg", "exp_net_rtg", "exp_team_pace", "exp_ortg"]].copy()
    away_tg = away_tg.rename(columns={
        "team": "away_team",
        "ortg": "away_ortg",
        "exp_net_rtg": "away_exp_net_rtg",
        "exp_team_pace": "away_exp_pace",
        "exp_ortg": "away_exp_ortg",
    })
    games = home_tg.merge(away_tg, on="gid", how="inner")

    # 1. Heavy-tailed Student-t game margin residual around pregame expected margin
    # Simple pregame margin model: home court + 0.85 * (home_net - away_net)
    hca = float(games["margin"].mean())
    games["exp_margin"] = hca + 0.85 * (games["exp_net_rtg"] - games["away_exp_net_rtg"])
    eps_m = (games["margin"] - games["exp_margin"]).dropna().to_numpy(dtype=np.float64)
    df_m, loc_m, scale_m = sp_stats.t.fit(eps_m)
    df_m = float(np.clip(df_m, 4.0, 50.0))
    scale_m = float(np.clip(scale_m, 6.0, 20.0))

    # 2. Shared game pace shock P_g
    games["exp_pace"] = 0.5 * (games["exp_team_pace"] + games["away_exp_pace"])
    log_pace_resid = np.log(np.clip(games["pace"] / np.maximum(games["exp_pace"], 80.0), 0.75, 1.30)).dropna()
    sigma_pace = float(np.clip(log_pace_resid.std(ddof=1), 0.01, 0.12))

    # 3. Team offensive efficiency shock E_{t,g} correlated with game margin M_g
    e_home = np.log(np.clip(games["ortg"] / np.maximum(games["exp_ortg"], 80.0), 0.65, 1.45)).to_numpy(dtype=np.float64)
    e_away = np.log(np.clip(games["away_ortg"] / np.maximum(games["away_exp_ortg"], 80.0), 0.65, 1.45)).to_numpy(dtype=np.float64)
    e_diff = e_home - e_away
    e_sum = e_home + e_away
    # Regress e_diff on eps_m (home margin residual)
    valid_e = np.isfinite(e_diff) & np.isfinite(eps_m) & np.isfinite(e_sum)
    slope_ediff_m = float(np.cov(e_diff[valid_e], eps_m[valid_e])[0, 1] / np.var(eps_m[valid_e]))
    resid_ediff = e_diff[valid_e] - slope_ediff_m * eps_m[valid_e]
    sigma_ediff_resid = float(np.std(resid_ediff, ddof=1))
    sigma_esum = float(np.std(e_sum[valid_e], ddof=1))
    corr_ediff_m = float(np.corrcoef(e_diff[valid_e], eps_m[valid_e])[0, 1])

    # Attach team/opp efficiency shocks and pace shock to player rows
    tg_eff = pd.concat([
        games[["gid", "team"]].assign(e_team=e_home, e_opp=e_away, pace_mult=games["pace"] / np.maximum(games["exp_pace"], 80.0)),
        games[["gid", "away_team"]].rename(columns={"away_team": "team"}).assign(e_team=e_away, e_opp=e_home, pace_mult=games["pace"] / np.maximum(games["exp_pace"], 80.0)),
    ], ignore_index=True)

    pf = pf.merge(tg_eff, on=["gid", "team"], how="inner")
    pf = pf[pf["prior_games"] >= 5].copy()
    pf["r_min"] = pf["min"] / np.maximum(pf["exp_min"], 4.0)
    pf["abs_margin"] = pf["margin"].abs()
    pf["leading"] = (pf["margin"] > 0).astype(int)
    pf["m_bucket"] = _margin_bucket_idx(pf["abs_margin"].to_numpy())

    # 4. Symmetric blowout minutes multiplier table: [bucket, starter, leading]
    blowout_mult = {}
    for starter in (0, 1):
        base_sub = pf[pf["starter"] == starter]
        base_r = float(base_sub["r_min"].mean()) if len(base_sub) else 1.0
        for leading in (0, 1):
            for b_idx, b_lbl in enumerate(MARGIN_BIN_LABELS):
                sub = pf[(pf["starter"] == starter) & (pf["leading"] == leading) & (pf["m_bucket"] == b_idx)]
                if len(sub) >= 30:
                    mult = float(sub["r_min"].mean() / max(base_r, 0.5))
                else:
                    mult = 1.0
                blowout_mult[f"{b_lbl}_s{starter}_l{leading}"] = round(float(np.clip(mult, 0.55, 1.35)), 4)

    # 5. 2-component player minutes shock mixture on close games (|margin| < 15)
    min_mixture = {}
    close_pf = pf[pf["abs_margin"] < 15.0]
    for starter in (0, 1):
        sub = close_pf[close_pf["starter"] == starter]["r_min"].dropna().to_numpy(dtype=np.float64)
        sub = np.clip(sub, 0.08, 1.85)
        short_mask = sub < 0.65
        p_short = float(np.mean(short_mask))
        short_vals = sub[short_mask]
        norm_vals = sub[~short_mask]
        short_mean = float(np.mean(short_vals)) if len(short_vals) >= 10 else 0.45
        short_std = float(np.std(short_vals, ddof=1)) if len(short_vals) >= 10 else 0.14
        log_norm = np.log(np.clip(norm_vals, 0.65, 1.85))
        norm_mu = float(np.mean(log_norm))
        norm_sd = float(np.clip(np.std(log_norm, ddof=1), 0.05, 0.40))
        # Compute mixture mean so simulator can mean-normalize to 1.00
        mix_mean = p_short * short_mean + (1.0 - p_short) * math.exp(norm_mu + 0.5 * norm_sd * norm_sd)
        min_mixture[str(starter)] = {
            "p_short": round(p_short, 4),
            "short_mean": round(short_mean, 4),
            "short_std": round(short_std, 4),
            "norm_mu": round(norm_mu, 4),
            "norm_sd": round(norm_sd, 4),
            "mix_mean": round(mix_mean, 4),
        }

    # 6. Empirical elasticities on team efficiency shock E_{t,g} and opponent efficiency shock E_{opp,g}
    elasticities = {}
    for s, eps_add in [("pts", 0.5), ("tpm", 0.25), ("ast", 0.25)]:
        mu0 = pf["min"] * pf[f"exp_{s}_pm"] * np.clip(pf["pace_mult"], 0.85, 1.15)
        y_log = np.log((pf[s] + eps_add) / (mu0 + eps_add))
        x = pf["e_team"].to_numpy(dtype=np.float64)
        v = np.isfinite(y_log) & np.isfinite(x) & (pf["min"] >= 12.0)
        beta = float(np.cov(y_log[v], x[v])[0, 1] / max(np.var(x[v]), 1e-8))
        elasticities[f"beta_{s}_eteam"] = round(float(np.clip(beta, 0.0, 2.0)), 4)

    # Rebounds: own & opponent missed shots (-e_team, -e_opp)
    mu0_reb = pf["min"] * pf["exp_reb_pm"] * np.clip(pf["pace_mult"], 0.85, 1.15)
    y_reb = np.log((pf["reb"] + 0.5) / (mu0_reb + 0.5)).to_numpy(dtype=np.float64)
    v_reb = np.isfinite(y_reb) & np.isfinite(pf["e_team"]) & np.isfinite(pf["e_opp"]) & (pf["min"] >= 12.0)
    X_reb = np.column_stack([np.ones(v_reb.sum()), pf["e_team"].to_numpy()[v_reb], pf["e_opp"].to_numpy()[v_reb]])
    coef_reb, _, _, _ = np.linalg.lstsq(X_reb, y_reb[v_reb], rcond=None)
    elasticities["beta_reb_eteam"] = round(float(np.clip(coef_reb[1], -1.5, 0.5)), 4)
    elasticities["beta_reb_eopp"] = round(float(np.clip(coef_reb[2], -1.5, 0.5)), 4)

    # 7. Conditional NB2 overdispersion alpha_cond (conditional on min, pace, e_team, e_opp)
    #    AND unconditional NB2 overdispersion alpha_uncond (for B0_INDEP_NB baseline)
    alpha_cond = {}
    alpha_uncond = {}
    std_resids = {}
    for s in STATS:
        # Unconditional mean (using exp_min only)
        mu_u = np.maximum(pf["exp_min"] * pf[f"exp_{s}_pm"], 0.05)
        y = pf[s].to_numpy(dtype=np.float64)
        # Method of moments: E[(y - mu)^2 - mu] / E[mu^2]
        num_u = np.mean((y - mu_u) ** 2 - mu_u)
        den_u = np.mean(mu_u ** 2)
        alpha_uncond[s] = round(float(np.clip(num_u / max(den_u, 1e-6), 0.01, 1.5)), 4)

        # Conditional mean (given realized min, pace_mult, e_team, e_opp)
        if s in ("pts", "tpm", "ast"):
            eff_mult = np.exp(elasticities[f"beta_{s}_eteam"] * pf["e_team"].to_numpy())
        else:
            eff_mult = np.exp(
                elasticities["beta_reb_eteam"] * pf["e_team"].to_numpy()
                + elasticities["beta_reb_eopp"] * pf["e_opp"].to_numpy()
            )
        mu_c = np.maximum(pf["min"] * pf[f"exp_{s}_pm"] * np.clip(pf["pace_mult"], 0.85, 1.15) * eff_mult, 0.05)
        num_c = np.mean((y - mu_c) ** 2 - mu_c)
        den_c = np.mean(mu_c ** 2)
        a_c = float(np.clip(num_c / max(den_c, 1e-6), 0.01, 1.5))
        alpha_cond[s] = round(a_c, 4)

        sd_c = np.sqrt(mu_c + a_c * (mu_c ** 2))
        std_resids[s] = np.clip((y - mu_c) / np.maximum(sd_c, 0.1), -5.0, 5.0)

    # 8. Residual correlation structure (same-player cross-stat & same-team different-player)
    # Same-player cross-stat
    sp_corr = {}
    for i, s1 in enumerate(STATS):
        for j in range(i + 1, len(STATS)):
            s2 = STATS[j]
            r = float(np.corrcoef(std_resids[s1], std_resids[s2])[0, 1])
            sp_corr[f"{s1}_{s2}"] = round(float(np.clip(r, -0.5, 0.7)), 4)

    # Same-team different-player residual correlations (sampled across TRAIN games for speed)
    pf_res = pf[["gid", "team", "starter"]].copy()
    for s in STATS:
        pf_res[f"z_{s}"] = std_resids[s]
    # Keep top 8 rotation players per team-game
    pf_res = pf_res.sort_values(["gid", "team", "starter"], ascending=[True, True, False])
    tm_pairs = {f"{s1}_{s2}": [] for s1 in STATS for s2 in STATS}
    for (_, _), grp in pf_res.groupby(["gid", "team"], sort=False):
        if len(grp) < 2:
            continue
        Z = grp[[f"z_{s}" for s in STATS]].to_numpy(dtype=np.float64)
        k = min(len(Z), 6)
        Z = Z[:k]
        # Sum of off-diagonal products
        for i1, s1 in enumerate(STATS):
            for i2, s2 in enumerate(STATS):
                outer = np.outer(Z[:, i1], Z[:, i2])
                np.fill_diagonal(outer, np.nan)
                tm_pairs[f"{s1}_{s2}"].append(np.nanmean(outer))

    tm_corr = {}
    for k, vals in tm_pairs.items():
        r = float(np.nanmean(vals)) if vals else 0.0
        tm_corr[k] = round(float(np.clip(r, -0.25, 0.25)), 4)

    return {
        "train_seasons": sorted(int(x) for x in train_pf["season"].unique()),
        "train_games": int(games["gid"].nunique()),
        "train_player_games": int(len(pf)),
        "hca": round(hca, 4),
        "margin_t_df": round(df_m, 4),
        "margin_t_loc": round(float(loc_m), 4),
        "margin_t_scale": round(scale_m, 4),
        "sigma_pace": round(sigma_pace, 4),
        "slope_ediff_m": round(slope_ediff_m, 6),
        "sigma_ediff_resid": round(sigma_ediff_resid, 4),
        "sigma_esum": round(sigma_esum, 4),
        "corr_ediff_m": round(corr_ediff_m, 4),
        "blowout_mult": blowout_mult,
        "min_mixture": min_mixture,
        "elasticities": elasticities,
        "alpha_cond": alpha_cond,
        "alpha_uncond": alpha_uncond,
        "sp_corr": sp_corr,
        "tm_corr": tm_corr,
    }


def _build_game_copula_chol(players: List[Dict], params: Dict) -> np.ndarray:
    """Build Cholesky factor for (N_players * 4) residual Gaussian copula."""
    n_p = len(players)
    dim = n_p * 4
    C = np.eye(dim, dtype=np.float64)
    sp = params["sp_corr"]
    tm = params["tm_corr"]

    for i in range(n_p):
        ti = players[i]["team"]
        for s1_i, s1 in enumerate(STATS):
            idx1 = i * 4 + s1_i
            for s2_i in range(s1_i + 1, 4):
                s2 = STATS[s2_i]
                idx2 = i * 4 + s2_i
                r = sp.get(f"{s1}_{s2}", sp.get(f"{s2}_{s1}", 0.0))
                C[idx1, idx2] = C[idx2, idx1] = r
        for j in range(i + 1, n_p):
            if players[j]["team"] != ti:
                continue
            for s1_i, s1 in enumerate(STATS):
                for s2_i, s2 in enumerate(STATS):
                    r = tm.get(f"{s1}_{s2}", 0.0)
                    C[i * 4 + s1_i, j * 4 + s2_i] = r
                    C[j * 4 + s2_i, i * 4 + s1_i] = r

    C = _nearest_psd(C)
    return np.linalg.cholesky(C)


def simulate_game(
    players: List[Dict],
    game_ctx: Dict,
    params: Dict,
    S: int = 4000,
    seed: int = 42,
) -> Dict[str, np.ndarray]:
    """Run S vectorized Monte Carlo game-script draws for one NBA game.

    Each player dict must contain:
      team: str, is_home: int (0/1), starter: int (0/1),
      exp_min: float, exp_pts_pm: float, exp_reb_pm: float,
      exp_ast_pm: float, exp_tpm_pm: float
    game_ctx contains:
      exp_margin_home: float (positive = home favored),
      pace_scale: float (optional, default 1.0)
    """
    rng = np.random.default_rng(seed)
    n_p = len(players)
    if n_p == 0:
        raise ValueError("players list is empty")

    # 1. Draw heavy-tailed Student-t game margin M_g (home - away)
    mu_m = float(game_ctx.get("exp_margin_home", params["hca"]))
    eps_m = sp_stats.t.rvs(
        df=params["margin_t_df"],
        loc=0.0,
        scale=params["margin_t_scale"],
        size=S,
        random_state=rng,
    )
    margin_home = mu_m + eps_m
    abs_margin = np.abs(margin_home)
    m_bkt = _margin_bucket_idx(abs_margin)  # (S,) in 0..5

    # 2. Draw shared game pace multiplier P_g
    pace_base = float(game_ctx.get("pace_scale", 1.0))
    z_pace = rng.normal(0.0, params["sigma_pace"], size=S)
    pace_mult = np.clip(pace_base * np.exp(z_pace - 0.5 * params["sigma_pace"] ** 2), 0.80, 1.25)

    # 3. Draw margin-coupled team offensive efficiency shocks (e_home, e_away)
    e_diff = params["slope_ediff_m"] * eps_m + rng.normal(0.0, params["sigma_ediff_resid"], size=S)
    e_sum = rng.normal(0.0, params["sigma_esum"], size=S)
    e_home = np.clip(0.5 * (e_sum + e_diff), -0.35, 0.35)
    e_away = np.clip(0.5 * (e_sum - e_diff), -0.35, 0.35)

    # 4. Player minutes: blowout pull * 2-component minutes mixture + soft conservation
    is_home = np.array([int(p["is_home"]) for p in players], dtype=np.int32)
    starter = np.array([int(p["starter"]) for p in players], dtype=np.int32)
    exp_min = np.array([float(p["exp_min"]) for p in players], dtype=np.float64)

    # Lookup blowout multiplier (S, n_p)
    bm = params["blowout_mult"]
    # Prebuild (6, 2, 2) table: [bucket, starter, leading]
    b_tbl = np.ones((6, 2, 2), dtype=np.float64)
    for bi, bl in enumerate(MARGIN_BIN_LABELS):
        for s_i in (0, 1):
            for l_i in (0, 1):
                b_tbl[bi, s_i, l_i] = bm.get(f"{bl}_s{s_i}_l{l_i}", 1.0)

    player_leading = np.where(
        is_home[None, :] == 1,
        (margin_home[:, None] > 0).astype(np.int32),
        (margin_home[:, None] < 0).astype(np.int32),
    )
    blow_m = b_tbl[m_bkt[:, None], starter[None, :], player_leading]

    # 2-component player minutes shock mixture (independent across players, then conserved per team)
    u_mix = rng.random((S, n_p))
    min_shock = np.ones((S, n_p), dtype=np.float64)
    for s_i in (0, 1):
        cols = np.where(starter == s_i)[0]
        if len(cols) == 0:
            continue
        cfg = params["min_mixture"][str(s_i)]
        is_short = u_mix[:, cols] < cfg["p_short"]
        short_draw = np.clip(
            rng.normal(cfg["short_mean"], cfg["short_std"], size=(S, len(cols))),
            0.10,
            0.65,
        )
        norm_draw = np.clip(
            np.exp(rng.normal(cfg["norm_mu"], cfg["norm_sd"], size=(S, len(cols)))),
            0.65,
            1.75,
        )
        raw = np.where(is_short, short_draw, norm_draw)
        min_shock[:, cols] = raw / max(cfg["mix_mean"], 0.5)

    sim_min = exp_min[None, :] * blow_m * min_shock

    # Soft teammate minutes conservation: if we have >= 6 players on a team, pull total
    # minutes halfway toward sum(exp_min) so foul trouble / early exit shifts minutes to teammates
    for h_flag in (0, 1):
        cols = np.where(is_home == h_flag)[0]
        if len(cols) >= 6:
            target_sum = float(np.sum(exp_min[cols]))
            cur_sum = np.sum(sim_min[:, cols], axis=1, keepdims=True)
            scale = np.clip((target_sum / np.maximum(cur_sum, 1.0)) ** 0.55, 0.85, 1.18)
            sim_min[:, cols] *= scale

    sim_min = np.clip(sim_min, 0.0, 48.0)

    # 5. Conditional expected rates & NB2 (Gamma-Poisson) draws with within-team Gaussian copula
    el = params["elasticities"]
    e_team_p = np.where(is_home[None, :] == 1, e_home[:, None], e_away[:, None])
    e_opp_p = np.where(is_home[None, :] == 1, e_away[:, None], e_home[:, None])

    # Correlated standard normals -> Uniforms -> Gamma(r, scale=mu/r)
    L = _build_game_copula_chol(players, params)
    Z = rng.standard_normal((S, n_p * 4)) @ L.T
    U = sp_stats.norm.cdf(Z)
    U = np.clip(U, 1e-6, 1.0 - 1e-6)


    out_counts = {}
    out_latent = {}
    for s_idx, s in enumerate(STATS):
        base_pm = np.array([float(p[f"exp_{s}_pm"]) for p in players], dtype=np.float64)
        if s in ("pts", "tpm", "ast"):
            eff_m = np.exp(el[f"beta_{s}_eteam"] * e_team_p)
        else:
            eff_m = np.exp(el["beta_reb_eteam"] * e_team_p + el["beta_reb_eopp"] * e_opp_p)
        mu = np.maximum(sim_min * base_pm[None, :] * pace_mult[:, None] * eff_m, 1e-4)

        alpha = float(params["alpha_cond"][s])
        r = 1.0 / max(alpha, 1e-4)
        u_s = U[:, s_idx::4]
        gamma_unit = sp_stats.gamma.ppf(u_s, a=r, scale=1.0 / r)
        lam = np.maximum(mu * gamma_unit, 1e-6)
        counts = rng.poisson(lam)
        out_counts[s] = counts.astype(np.int32)
        out_latent[s] = lam.astype(np.float32)

    out_counts["pra"] = out_counts["pts"] + out_counts["reb"] + out_counts["ast"]
    out_latent["pra"] = out_latent["pts"] + out_latent["reb"] + out_latent["ast"]

    return {
        "min": sim_min.astype(np.float32),
        "margin_home": margin_home.astype(np.float32),
        "pace_mult": pace_mult.astype(np.float32),
        "eff_home": e_home.astype(np.float32),
        "eff_away": e_away.astype(np.float32),
        "counts": out_counts,
        "latent": out_latent,
    }


def indep_nb_prob(mu: float, alpha: float, line: float) -> float:
    """Exact NB2 survival probability P(X > line) = P(X >= floor(line)+1)."""
    k = int(math.floor(line))
    if k < 0:
        return 1.0
    mu = max(float(mu), 1e-6)
    r = 1.0 / max(float(alpha), 1e-4)
    p = r / (r + mu)
    return float(np.clip(sp_stats.nbinom.sf(k, r, p), 1e-6, 1.0 - 1e-6))


def indep_gauss_prob(mu: float, alpha: float, line: float) -> float:
    """Independent Gaussian approximation P(X > line) using NB2 variance."""
    mu = max(float(mu), 1e-6)
    sd = math.sqrt(mu + max(float(alpha), 1e-4) * mu * mu)
    return float(np.clip(sp_stats.norm.sf(line, loc=mu, scale=max(sd, 0.25)), 1e-6, 1.0 - 1e-6))


def pairwise_copula_joint_prob(
    leg_probs: np.ndarray,
    leg_meta: List[Dict],
    nba_corr_cfg: Dict,
    S: int = 4000,
    seed: int = 123,
) -> Tuple[float, float, float]:
    """Repo engine/sim.py-style static pairwise Gaussian copula baseline.

    Returns (p_all_hit, p_2plus_miss, p_all_miss).
    """
    m = len(leg_probs)
    p = np.clip(np.asarray(leg_probs, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    C = np.eye(m, dtype=np.float64)

    def _pair_rho(a: Dict, b: Dict) -> float:
        if a["game_id"] != b["game_id"]:
            return 0.0
        if a["player_id"] == b["player_id"]:
            if a["stat"] == b["stat"]:
                return 0.99
            pair = tuple(sorted([a["stat"], b["stat"]]))
            key_map = {
                ("pts", "reb"): "points_rebounds",
                ("ast", "pts"): "points_assists",
                ("ast", "reb"): "rebounds_assists",
                ("pts", "tpm"): "points_threes",
                ("reb", "tpm"): "rebounds_threes",
                ("ast", "tpm"): "assists_threes",
            }
            k = key_map.get(pair)
            if k and k in nba_corr_cfg:
                return float(nba_corr_cfg[k]["pit"]["value"])
            return 0.15
        if a["team"] == b["team"]:
            k = "teammates_same_stat" if a["stat"] == b["stat"] else "teammates_diff_stat"
            if k in nba_corr_cfg:
                return float(nba_corr_cfg[k]["pit"]["value"])
            return 0.0
        k = "opponents_same_stat" if a["stat"] == b["stat"] else "opponents_diff_stat"
        if k in nba_corr_cfg:
            return float(nba_corr_cfg[k]["pit"]["value"])
        return 0.0

    for i in range(m):
        for j in range(i + 1, m):
            r = _pair_rho(leg_meta[i], leg_meta[j])
            C[i, j] = C[j, i] = np.clip(r, -0.95, 0.99)
    C = _nearest_psd(C)
    L = np.linalg.cholesky(C)
    rng = np.random.default_rng(seed)
    Z = rng.standard_normal((S, m)) @ L.T
    thresh = sp_stats.norm.ppf(1.0 - p)
    hits = Z > thresh[None, :]
    n_miss = np.sum(~hits, axis=1)
    return (
        float(np.mean(n_miss == 0)),
        float(np.mean(n_miss >= 2)),
        float(np.mean(n_miss == m)),
    )


def sklar_anchored_hits(
    sim_counts: np.ndarray,
    sim_latent: np.ndarray,
    anchor_p: float,
) -> np.ndarray:
    """Return boolean (S,) hit vector with EXACT marginal rate anchor_p using
    the Game-Script MC empirical rank ordering (Sklar's theorem)."""
    S = len(sim_counts)
    p = float(np.clip(anchor_p, 1e-6, 1.0 - 1e-6))
    score = sim_counts.astype(np.float64) + 1e-4 * np.argsort(np.argsort(sim_latent)) / float(S)
    n_hits = int(round(p * S))
    n_hits = max(1, min(S - 1, n_hits))
    order = np.argsort(score)
    hits = np.zeros(S, dtype=bool)
    hits[order[-n_hits:]] = True
    return hits


if __name__ == "__main__":
    pf = pd.read_pickle("data/nba_factors/player_features.pkl")
    tg = pd.read_pickle("data/nba_factors/team_games.pkl")
    tr_pf = pf[pf["season"].isin([2023, 2024])].copy()
    tr_tg = tg[tg["season"].isin([2023, 2024])].copy()
    params = fit_gamescript_params(tr_pf, tr_tg)
    print(json.dumps(params, indent=2))
