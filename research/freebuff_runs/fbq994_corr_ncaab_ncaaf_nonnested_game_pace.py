#!/usr/bin/env python3
"""FBQ-994: College pace and margin correlation beyond nested spread lines.

Research only. Read-only inputs. No bets, no live system edits, no DB writes.
Produces compact metrics JSON, work summaries, and (until disk-hygiene cleanup)
an OOS prediction CSV at research/freebuff_runs/.
"""
from __future__ import annotations

import gzip
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import duckdb
from scipy import stats, optimize

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
WORK = OUT / "fbq994_work"
WORK.mkdir(parents=True, exist_ok=True)
STUDY = "FBQ-994"
SEED = 20261230
B = 2000
FEE_RATE = 0.07


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------------------
# fee / metrics helpers
# ---------------------------------------------------------------------------
def fee_ceil(price, rate=FEE_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def leg_pnl(outcome, ask):
    """Flat $1 stake: contracts=1/ask; exact ceil taker fee per contract.
    Returns profit and capital (cost including fee)."""
    y = np.asarray(outcome, dtype=float)
    a = np.asarray(ask, dtype=float)
    c = 1.0 / a
    f = fee_ceil(a)
    capital = c * a + c * f  # dollars = 1 + fee/ask
    profit = c * y - capital
    return profit, capital


def roi_metrics(outcome, ask):
    p, cap = leg_pnl(outcome, ask)
    return {
        "n": int(len(p)),
        "roi_post_fee": float(p.sum() / cap.sum()) if cap.sum() > 0 else float("nan"),
        "roi_pre_fee": float(((np.asarray(outcome) - np.asarray(ask)) * (1.0 / np.asarray(ask))).sum() / len(p))
        if len(p) else float("nan"),
        "hit_rate": float(np.mean(outcome)) if len(p) else float("nan"),
        "mean_ask": float(np.mean(ask)) if len(p) else float("nan"),
        "edge_hit_minus_ask": float(np.mean(np.asarray(outcome) - np.asarray(ask))) if len(p) else float("nan"),
    }


def cluster_bootstrap_ratio(outcome, ask, clusters, B=B, seed=SEED):
    """Cluster bootstrap 95% CI for post-fee ROI and one-sided p(ROI<=0)."""
    p, cap = leg_pnl(outcome, ask)
    if len(p) == 0:
        return None, None, None
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    num = np.bincount(codes, weights=p, minlength=C)
    den = np.bincount(codes, weights=cap, minlength=C)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        d = den[ii].sum()
        stats_b[b] = num[ii].sum() / d if d > 0 else np.nan
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return float("nan"), float("nan"), 1.0
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    return float(lo), float(hi), p_le0


def cluster_bootstrap_stat(values, clusters, B=B, seed=SEED, one_sided=True):
    """Cluster bootstrap CI for mean(values); returns lo, hi, one-sided p(mean<=0)."""
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return None, None, None, None
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    s = np.bincount(codes, weights=v, minlength=C)
    n = np.bincount(codes, minlength=C)
    rng = np.random.default_rng(seed)
    means = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        means[b] = s[ii].sum() / n[ii].sum()
    lo, hi = np.percentile(means, [2.5, 97.5])
    p = float((np.sum(means <= 0) + 1) / (len(means) + 1)) if one_sided else float(
        2 * min((np.sum(means <= 0) + 0.5) / (len(means) + 1), (np.sum(means >= 0) + 0.5) / (len(means) + 1))
    )
    return float(means.mean()), float(lo), float(hi), p


def cluster_bootstrap_diff(hi_vals, hi_clusters, lo_vals, lo_clusters, B=1000, seed=SEED):
    """Cluster bootstrap CI/p for mean(hi)-mean(lo), resampling clusters within each group."""
    yh = np.asarray(hi_vals, dtype=float)
    yl = np.asarray(lo_vals, dtype=float)
    if len(yh) == 0 or len(yl) == 0:
        return float("nan"), float("nan"), float("nan"), 1.0
    point = float(np.mean(yh) - np.mean(yl))

    def prep(y, cl):
        codes, uniq = pd.factorize(pd.Series(list(cl)).astype(str))
        C = len(uniq)
        return np.bincount(codes, weights=y, minlength=C), np.bincount(codes, minlength=C), C

    sh, nh, Ch = prep(yh, hi_clusters)
    sl, nl, Cl = prep(yl, lo_clusters)
    rng = np.random.default_rng(seed)
    stats_d = np.empty(B)
    for b in range(B):
        ih = rng.integers(0, Ch, Ch)
        il = rng.integers(0, Cl, Cl)
        dh = nh[ih].sum(); dl = nl[il].sum()
        stats_d[b] = sh[ih].sum() / dh - sl[il].sum() / dl if (dh > 0 and dl > 0) else np.nan
    stats_d = stats_d[np.isfinite(stats_d)]
    if len(stats_d) == 0:
        return point, float("nan"), float("nan"), 1.0
    lo, hi = np.percentile(stats_d, [2.5, 97.5])
    p = float(2 * min((np.sum(stats_d <= 0) + 0.5) / (len(stats_d) + 1),
                      (np.sum(stats_d >= 0) + 0.5) / (len(stats_d) + 1)))
    return point, float(lo), float(hi), p


def dependence_delta(outcome1, outcome2):
    y1 = np.asarray(outcome1, dtype=float)
    y2 = np.asarray(outcome2, dtype=float)
    m = np.isfinite(y1) & np.isfinite(y2)
    y1, y2 = y1[m], y2[m]
    if len(y1) == 0:
        return float("nan")
    return float(np.mean(y1 * y2) - np.mean(y1) * np.mean(y2))


def boot_dependence_diff(o1e, o2e, o1n, o2n, clusters_e, clusters_n, B=B, seed=SEED):
    """Bootstrap delta_extreme - delta_nonextreme with separate cluster resampling."""
    rng = np.random.default_rng(seed)

    def prep(o1, o2, cl):
        y1 = np.asarray(o1, float)
        y2 = np.asarray(o2, float)
        cl = np.asarray(list(cl), dtype=object)
        m = np.isfinite(y1) & np.isfinite(y2)
        y1, y2, cl = y1[m], y2[m], cl[m]
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        C = len(uniq)
        j = np.bincount(codes, weights=y1 * y2, minlength=C)
        a = np.bincount(codes, weights=y1, minlength=C)
        b = np.bincount(codes, weights=y2, minlength=C)
        n = np.bincount(codes, minlength=C)
        return j, a, b, n, C

    je, ae, be, ne, Ce = prep(o1e, o2e, clusters_e)
    jn, an, bn, nn, Cn = prep(o1n, o2n, clusters_n)
    de = dependence_delta(o1e, o2e)
    dn = dependence_delta(o1n, o2n)
    stats_d = np.empty(B)
    for i in range(B):
        ie = rng.integers(0, Ce, Ce)
        inn = rng.integers(0, Cn, Cn)
        n1 = ne[ie].sum()
        n2 = nn[inn].sum()
        if n1 == 0 or n2 == 0:
            stats_d[i] = np.nan
            continue
        d1 = je[ie].sum() / n1 - (ae[ie].sum() / n1) * (be[ie].sum() / n1)
        d2 = jn[inn].sum() / n2 - (an[inn].sum() / n2) * (bn[inn].sum() / n2)
        stats_d[i] = d1 - d2
    stats_d = stats_d[np.isfinite(stats_d)]
    if len(stats_d) == 0:
        return float(de), float(dn), float(de - dn), float("nan"), float("nan"), 1.0
    lo, hi = np.percentile(stats_d, [2.5, 97.5])
    p = float((np.sum(stats_d <= 0) + 1) / (len(stats_d) + 1))
    return float(de), float(dn), float(de - dn), float(lo), float(hi), p


def holm_bh(pvals):
    """Return Holm and BH adjusted p-values; NaNs treated as p=1."""
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v))) for v in pvals])
    m = len(p)
    order = np.argsort(p)
    ranked = p[order]
    # Holm
    holm = np.empty(m)
    running = 0.0
    for i, pv in enumerate(ranked):
        adj = (m - i) * pv
        running = max(running, adj)
        holm[order[i]] = min(1.0, running)
    # BH
    bh = np.empty(m)
    running = 1.0
    for i in range(m - 1, -1, -1):
        adj = ranked[i] * m / (i + 1)
        running = min(running, adj)
        bh[order[i]] = min(1.0, running)
    return holm, bh


# ---------------------------------------------------------------------------
# bivariate skewed-t copula model helpers
# ---------------------------------------------------------------------------
def skew_t_logpdf(x, mu, omega, alpha, nu):
    z = (np.asarray(x, dtype=float) - mu) / omega
    lp = (math.log(2.0) - math.log(omega) + stats.t.logpdf(z, nu)
          + stats.t.logcdf(alpha * z * np.sqrt((nu + 1.0) / (nu + z * z)), nu + 1.0))
    return lp


class SkewTCDF:
    """Fast skew-t CDF via fine numerical integration grid over z."""

    def __init__(self, mu, omega, alpha, nu, lo=-45.0, hi=45.0, n=4001):
        self.mu = float(mu)
        self.omega = float(omega)
        self.grid = np.linspace(lo, hi, n)
        dx = self.grid[1] - self.grid[0]
        # pdf is density in x; integrate over z gives same because dz=dx/omega and pdf_x*omega=pdf_z
        pdf_z = np.exp(math.log(2.0) + stats.t.logpdf(self.grid, nu)
                       + stats.t.logcdf(alpha * self.grid * np.sqrt((nu + 1.0) / (nu + self.grid * self.grid)), nu + 1.0))
        self.cdf_grid = np.concatenate(([0.0], np.cumsum(0.5 * (pdf_z[1:] + pdf_z[:-1]) * dx)))
        self.cdf_grid = self.cdf_grid / self.cdf_grid[-1]

    def __call__(self, x):
        z = (np.asarray(x, dtype=float) - self.mu) / self.omega
        return np.interp(z, self.grid, self.cdf_grid, left=0.0, right=1.0)


class SkewTModel:
    def __init__(self, beta, omega, alpha, nu):
        self.beta = np.asarray(beta)
        self.omega = float(omega)
        self.alpha = float(alpha)
        self.nu = float(nu)
        self.cdf = SkewTCDF(0.0, self.omega, self.alpha, self.nu)

    def mu(self, X):
        return np.asarray(X) @ self.beta

    def pdf(self, y, mu):
        return np.exp(skew_t_logpdf(y, mu, self.omega, self.alpha, self.nu))

    def cdf_at(self, x, mu):
        return self.cdf(np.asarray(x) - np.asarray(mu))

    def quantile_u(self, y, mu):
        return np.clip(self.cdf_at(y, mu), 1e-5, 1 - 1e-5)


def fit_skew_t_reg(X, y):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    p = X.shape[1]
    # init via OLS
    beta0, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta0
    sd0 = max(np.std(resid), 1.0)
    p0 = np.concatenate([beta0, [math.log(sd0), 0.0, math.log(max(6.0 - 2.0, 2.0))]])

    def unpack(th):
        beta = th[:p]
        omega = math.exp(np.clip(th[p], -1.0, 5.0))
        alpha = float(np.clip(th[p + 1], -8.0, 8.0))
        nu = 2.05 + math.exp(np.clip(th[p + 2], -3.0, 4.0))
        return beta, omega, alpha, nu

    def nll(th):
        beta, omega, alpha, nu = unpack(th)
        mu = X @ beta
        lp = skew_t_logpdf(y, mu, omega, alpha, nu)
        if not np.all(np.isfinite(lp)):
            return 1e12
        return -float(np.sum(lp))

    bounds = [(None, None)] * p + [(-1.0, 5.0), (-8.0, 8.0), (-3.0, 4.0)]
    res = optimize.minimize(nll, p0, method="L-BFGS-B", bounds=bounds, options={"maxiter": 300, "ftol": 1e-8})
    beta, omega, alpha, nu = unpack(res.x)
    return SkewTModel(beta, omega, alpha, nu), {"nll": float(res.fun), "converged": bool(res.success), "nu": float(nu), "alpha": float(alpha), "omega": float(omega)}


def fit_copula_rho(z1, z2, m_z):
    """Fit Gaussian copula rho_i=tanh(c0+c1*m_z) by pseudo-likelihood."""
    z1 = np.asarray(z1, float)
    z2 = np.asarray(z2, float)
    m_z = np.asarray(m_z, float)

    def nll(c):
        r = np.tanh(c[0] + c[1] * m_z)
        r = np.clip(r, -0.95, 0.95)
        one = 1.0 - r * r
        return float(np.sum(0.5 * np.log(one) + (z1 * z1 - 2 * r * z1 * z2 + z2 * z2) / (2 * one)))

    res = optimize.minimize(nll, np.array([0.0, 0.0]), method="Nelder-Mead", options={"maxiter": 500})
    c = res.x
    rho_train = np.tanh(c[0] + c[1] * m_z)
    return c, {"rho_mean": float(np.mean(rho_train)), "c0": float(c[0]), "c1": float(c[1]), "converged": bool(res.success)}


GH_X, GH_W = np.polynomial.hermite.hermgauss(32)
GH_Z = GH_X * math.sqrt(2.0)
GH_WN = GH_W / math.sqrt(math.pi)


def biv_prob(z1, z2, rho, upper1=True, upper2=False):
    """Gaussian copula probability P(U1 side upper/lower z1, U2 side upper/lower z2).
    z1,z2 are normal quantiles of marginal probabilities for the *upper tail* definition:
    For event U > u: quantile z=Phi^{-1}(u). For event U < u: quantile z=Phi^{-1}(1-u).
    Here upper1/upper2 indicate whether event is U>u (True) or U<u (False)."""
    u1 = stats.norm.cdf(z1)
    u2 = stats.norm.cdf(z2)
    if not upper1:
        u1 = 1.0 - u1
    if not upper2:
        u2 = 1.0 - u2
    u1 = np.clip(u1, 1e-8, 1 - 1e-8)
    u2 = np.clip(u2, 1e-8, 1 - 1e-8)
    # Event signs: probability that U1 is upper-tail > u1 (or lower-tail < u1)
    q1 = stats.norm.ppf(u1)
    q2 = stats.norm.ppf(u2)
    rho = np.clip(np.asarray(rho, float), -0.95, 0.95)
    out = np.zeros_like(q1, dtype=float)
    for z, w in zip(GH_Z, GH_WN):
        s = math.sqrt(1.0 - 1e-12)
        # conditional on latent z: U_i = Phi(rho*z + sqrt(1-rho^2)*e)
        # upper tail > u: 1 - Phi((q - sqrt(rho)*z? no: corr sqrt(rho) representation for Gaussian copula)
        pass
    # Gaussian copula with correlation rho: latent Z1 = sqrt(rho)*Z + sqrt(1-rho)*E1
    sr = np.sqrt(np.clip(rho, 0, 1))
    sc = np.sqrt(np.clip(1.0 - rho, 1e-9, 1.0))
    for z, w in zip(GH_Z, GH_WN):
        p1 = stats.norm.cdf((q1 - sr * z) / sc)
        p2 = stats.norm.cdf((q2 - sr * z) / sc)
        out += w * p1 * p2
    return out


# ---------------------------------------------------------------------------
# data loading helpers
# ---------------------------------------------------------------------------
def con_ro():
    c = duckdb.connect()
    c.execute("SET threads=1")
    c.execute("SET memory_limit='512MB'")
    return c


def load_ncaab_panel():
    log("loading NCAAB schedule/team_box/closing/fs...")
    con = con_ro()
    sched = con.execute("""
        SELECT game_id, season, CAST(game_date AS DATE) game_date, home_id, away_id,
               home_abbreviation, away_abbreviation, home_abbreviation h, away_abbreviation a,
               home_display_name, away_display_name,
               home_score, away_score, neutral_site, conference_competition, is_holdout, season_type, game_date_time
        FROM read_parquet('data/lake/sport=ncaab/table=schedule/season=*/part.parquet', hive_partitioning=1, union_by_name=True)
        WHERE season BETWEEN 2022 AND 2027
    """).fetchdf()
    sched["game_date"] = pd.to_datetime(sched["game_date"]).dt.date
    sched = sched.sort_values(["game_date", "game_id"]).reset_index(drop=True)

    tb = con.execute("""
        SELECT game_id, season, CAST(game_date AS DATE) game_date, team_id, team_home_away,
               team_score, field_goals_made fgm, field_goals_attempted fga,
               three_point_field_goals_made fg3m, three_point_field_goals_attempted fg3a,
               free_throws_attempted fta, offensive_rebounds orb, turnovers tov, opponent_team_score opp_score
        FROM read_parquet('data/lake/sport=ncaab/table=team_box/season=*/part.parquet', hive_partitioning=1, union_by_name=True)
        WHERE season BETWEEN 2022 AND 2027
    """).fetchdf()
    tb["game_date"] = pd.to_datetime(tb["game_date"]).dt.date
    tb["poss"] = (tb["fga"] + 0.44 * tb["fta"] - tb["orb"] + tb["tov"]).clip(lower=30, upper=120)
    tb["efg"] = np.where(tb["fga"] > 0, (tb["fgm"] + 0.5 * tb["fg3m"]) / tb["fga"], np.nan)
    tb["tov_rate"] = np.where(tb["poss"] > 0, tb["tov"] / tb["poss"], np.nan)
    tb["orb_rate"] = np.where((tb["fga"] + 0.44 * tb["fta"]) > 0, tb["orb"] / (tb["fga"] + 0.44 * tb["fta"]), np.nan)
    tb["ftr"] = np.where(tb["fga"] > 0, tb["fta"] / tb["fga"], np.nan)
    tb["margin_team"] = tb["team_score"] - tb["opp_score"]
    tb["win_team"] = (tb["margin_team"] > 0).astype(float)
    tb["close_game"] = (tb["margin_team"].abs() <= 5).astype(float)
    tb = tb.sort_values(["team_id", "game_date", "game_id"]).reset_index(drop=True)

    # prior-season team averages for shrinkage
    prior_seas = tb.groupby(["team_id", "season"]).agg(
        seas_poss=("poss", "mean"), seas_efg=("efg", "mean"), seas_tov=("tov_rate", "mean"),
        seas_orb=("orb_rate", "mean"), seas_ftr=("ftr", "mean"), seas_margin=("margin_team", "mean"),
        seas_win=("win_team", "mean"), seas_close=("close_game", "mean"), seas_n=("poss", "size")
    ).reset_index()
    prior_seas["season_next"] = prior_seas["season"] + 1
    pmap = prior_seas.rename(columns={"season": "prev_season"}).copy()
    pmap = pmap.rename(columns={c: "prev_" + c for c in ["seas_poss", "seas_efg", "seas_tov", "seas_orb", "seas_ftr", "seas_margin", "seas_win", "seas_close"]})
    tb = tb.merge(pmap[["team_id", "season_next", "prev_seas_poss", "prev_seas_efg", "prev_seas_tov",
                        "prev_seas_orb", "prev_seas_ftr", "prev_seas_margin", "prev_seas_win", "prev_seas_close"]],
                  left_on=["team_id", "season"], right_on=["team_id", "season_next"], how="left")

    # expanding prior sums within season (strictly earlier dates; team plays <=1 game/date)
    g = tb.groupby(["team_id", "season"], sort=False)
    for col in ["poss", "efg", "tov_rate", "orb_rate", "ftr", "margin_team", "win_team", "close_game"]:
        tb["cum_" + col] = g[col].cumsum() - tb[col]  # excludes current game
    tb["n_prior"] = g.cumcount()
    tb["prior_pace"] = (tb["cum_poss"] + 5.0 * tb["prev_seas_poss"].fillna(69.0)) / (tb["n_prior"] + 5.0)
    tb["prior_efg"] = (tb["cum_efg"] + 5.0 * tb["prev_seas_efg"].fillna(0.50)) / (tb["n_prior"] + 5.0)
    tb["prior_tov"] = (tb["cum_tov_rate"] + 5.0 * tb["prev_seas_tov"].fillna(0.18)) / (tb["n_prior"] + 5.0)
    tb["prior_orb"] = (tb["cum_orb_rate"] + 5.0 * tb["prev_seas_orb"].fillna(0.28)) / (tb["n_prior"] + 5.0)
    tb["prior_ftr"] = (tb["cum_ftr"] + 5.0 * tb["prev_seas_ftr"].fillna(0.30)) / (tb["n_prior"] + 5.0)
    tb["prior_margin"] = (tb["cum_margin_team"] + 5.0 * tb["prev_seas_margin"].fillna(0.0)) / (tb["n_prior"] + 5.0)
    tb["prior_win"] = (tb["cum_win_team"] + 5.0 * tb["prev_seas_win"].fillna(0.5)) / (tb["n_prior"] + 5.0)
    tb["prior_close"] = (tb["cum_close_game"] + 5.0 * tb["prev_seas_close"].fillna(0.15)) / (tb["n_prior"] + 5.0)
    # rest days from previous game date
    tb["prev_date"] = g["game_date"].shift(1)
    tb["rest_days"] = (pd.to_datetime(tb["game_date"]) - pd.to_datetime(tb["prev_date"])).dt.days
    tb["rest_days"] = tb["rest_days"].fillna(7.0).clip(0, 21)

    # team game features keyed by game_id & team_id
    cols_keep = ["game_id", "team_id", "prior_pace", "prior_efg", "prior_tov", "prior_orb", "prior_ftr",
                 "prior_margin", "prior_win", "prior_close", "rest_days"]
    home_t = tb[tb["team_home_away"] == "home"][["game_id"] + cols_keep[2:]].add_prefix("h_")
    home_t = home_t.rename(columns={"h_game_id": "game_id"})
    away_t = tb[tb["team_home_away"] == "away"][["game_id"] + cols_keep[2:]].add_prefix("a_")
    away_t = away_t.rename(columns={"a_game_id": "game_id"})
    game = sched.merge(home_t, on="game_id", how="left").merge(away_t, on="game_id", how="left")
    game["tempo_mismatch"] = (game["h_prior_pace"] - game["a_prior_pace"]).abs()
    game["pace_sum"] = game["h_prior_pace"] + game["a_prior_pace"]
    game["prior_close_avg"] = 0.5 * (game["h_prior_close"] + game["a_prior_close"])
    game["prior_margin_diff"] = game["h_prior_margin"] - game["a_prior_margin"]
    game["prior_efg_diff"] = (game["h_prior_efg"] - game["a_prior_efg"]).abs()
    game["prior_tov_diff"] = (game["h_prior_tov"] - game["a_prior_tov"]).abs()
    game["prior_orb_diff"] = (game["h_prior_orb"] - game["a_prior_orb"]).abs()
    game["prior_ftr_diff"] = (game["h_prior_ftr"] - game["a_prior_ftr"]).abs()
    game["prior_strength_diff"] = (game["h_prior_win"] - game["a_prior_win"]).abs()
    game["rest_diff_abs"] = (game["h_rest_days"] - game["a_rest_days"]).abs()
    game["total_pts"] = game["home_score"] + game["away_score"]
    game["margin"] = game["home_score"] - game["away_score"]
    game["completed"] = game["home_score"].notna() & game["away_score"].notna()
    game["et_date"] = game["game_date"].astype(str)

    # closing lines from lake.duckdb explicit close
    con_lake = duckdb.connect(str(ROOT / "data/lake/lake.duckdb"), read_only=True)
    close = con_lake.execute("""
        SELECT game_id, season, home_spread, home_ml, away_ml, total,
               home_spread_odds, away_spread_odds, over_odds, under_odds
        FROM ncaab_closing_lines WHERE season BETWEEN 2024 AND 2027
    """).fetchdf()
    con_lake.close()
    game = game.merge(close, on="game_id", how="left", suffixes=("", "_close"))
    # devig helpers
    def amer_to_imp(o):
        o = np.asarray(o, dtype=float)
        with np.errstate(divide="ignore", invalid="ignore"):
            out = np.where(o < 0, -o / (-o + 100.0), 100.0 / (o + 100.0))
        return np.where(np.isfinite(out), out, np.nan)

    hs_o = amer_to_imp(game["home_spread_odds"].values)
    as_o = amer_to_imp(game["away_spread_odds"].values)
    norm_s = np.where(np.isfinite(hs_o) & np.isfinite(as_o) & ((hs_o + as_o) > 0), hs_o + as_o, np.nan)
    game["p_close_home_covers"] = hs_o / norm_s
    ov_o = amer_to_imp(game["over_odds"].values)
    un_o = amer_to_imp(game["under_odds"].values)
    norm_t = np.where(np.isfinite(ov_o) & np.isfinite(un_o) & ((ov_o + un_o) > 0), ov_o + un_o, np.nan)
    game["p_close_over"] = ov_o / norm_t
    game["p_close_under"] = un_o / norm_t
    # favorite side from home_spread: negative = home favorite
    game["fav_is_home"] = np.where(game["home_spread"] < 0, 1.0,
                                    np.where(game["home_spread"] > 0, 0.0, np.nan))
    game["p_close_fav"] = np.where(game["fav_is_home"] == 1, game["p_close_home_covers"], 1.0 - game["p_close_home_covers"])
    game["p_close_home_fav"] = game["p_close_home_covers"]
    con.close()

    # fs_parlay_legs NCAAB real-vig main lines
    con = con_ro()
    fs = con.execute("""
        SELECT CAST(date AS DATE) et_date, gid, market, side, line, ask, fair, hit, price_source, season
        FROM read_parquet('research/gb200_zero_miss/inputs/fs_parlay_legs.parquet')
        WHERE sport='NCAAB'
    """).fetchdf()
    con.close()
    fs["et_date"] = pd.to_datetime(fs["et_date"]).dt.date.astype(str)
    fs["ask"] = pd.to_numeric(fs["ask"], errors="coerce")
    fs["fair"] = pd.to_numeric(fs["fair"], errors="coerce")
    fs["line"] = pd.to_numeric(fs["line"], errors="coerce")
    fs_sp = fs[fs["market"] == "spread"].copy()
    fs_tot = fs[fs["market"] == "total"].copy()
    piv_sp = fs_sp.pivot_table(index="gid", columns="side", values=["line", "ask", "fair"], aggfunc="first")
    piv_sp.columns = ["_".join(c) for c in piv_sp.columns]
    piv_sp["fs_home_spread"] = -piv_sp["line_YES"]
    piv_sp = piv_sp.reset_index()
    piv_tot = fs_tot.pivot_table(index="gid", columns="side", values=["line", "ask", "fair"], aggfunc="first")
    piv_tot.columns = ["_".join(c) for c in piv_tot.columns]
    piv_tot = piv_tot.reset_index()
    fs_pairs = piv_sp.merge(piv_tot, on="gid", how="inner", suffixes=("_sp", "_tot"))
    fs_pairs["fav_is_home"] = np.where(fs_pairs["fs_home_spread"] < 0, 1.0,
                                       np.where(fs_pairs["fs_home_spread"] > 0, 0.0, np.nan))
    fs_pairs["fav_ask"] = np.where(fs_pairs["fav_is_home"] == 1, fs_pairs["ask_YES_sp"], fs_pairs["ask_NO_sp"])
    fs_pairs["fav_fair"] = np.where(fs_pairs["fav_is_home"] == 1, fs_pairs["fair_YES_sp"], fs_pairs["fair_NO_sp"])
    fs_pairs["fav_side"] = np.where(fs_pairs["fav_is_home"] == 1, "YES", "NO")
    fs_pairs["under_ask"] = fs_pairs["ask_NO_tot"]
    fs_pairs["under_fair"] = fs_pairs["fair_NO_tot"]
    fs_pairs["over_ask"] = fs_pairs["ask_YES_tot"]
    fs_pairs["over_fair"] = fs_pairs["fair_YES_tot"]
    fs_pairs["total_line"] = fs_pairs["line_NO_tot"]
    fs_pairs["spread_line"] = fs_pairs["line_YES_sp"]
    fs_pairs = fs_pairs.rename(columns={"gid": "game_id"})
    fs_pairs["game_id"] = pd.to_numeric(fs_pairs["game_id"], errors="coerce").astype("int64")
    keep_game = ["game_id", "season", "et_date", "game_date", "home_score", "away_score", "home_spread", "total",
                 "p_close_fav", "p_close_under", "p_close_over", "p_close_home_covers", "is_holdout",
                 "home_abbreviation", "away_abbreviation", "h_prior_pace", "a_prior_pace", "tempo_mismatch",
                 "pace_sum", "prior_close_avg", "prior_margin_diff", "prior_efg_diff", "prior_tov_diff",
                 "prior_orb_diff", "prior_ftr_diff", "prior_strength_diff", "rest_diff_abs", "neutral_site",
                 "conference_competition"]
    fs_full = fs_pairs.merge(game[keep_game], on="game_id", how="left", suffixes=("", "_g"))
    if "et_date_g" in fs_full.columns:
        fs_full["et_date"] = fs_full["et_date"].fillna(fs_full["et_date_g"])
        fs_full = fs_full.drop(columns=["et_date_g"])
    fs_full["margin"] = fs_full["home_score"] - fs_full["away_score"]
    fs_full["total_pts"] = fs_full["home_score"] + fs_full["away_score"]
    hs_fs = fs_full["fs_home_spread"]
    fs_full["fav_cover"] = np.where(
        fs_full["margin"] == -hs_fs, np.nan,
        np.where(hs_fs < 0, (fs_full["margin"] > -hs_fs).astype(float),
                 (fs_full["margin"] < -hs_fs).astype(float))
    )
    fs_full["under_hit"] = np.where(fs_full["total_pts"] == fs_full["total_line"], np.nan,
                                     (fs_full["total_pts"] < fs_full["total_line"]).astype(float))
    fs_full["over_hit"] = np.where(fs_full["total_pts"] == fs_full["total_line"], np.nan,
                                    (fs_full["total_pts"] > fs_full["total_line"]).astype(float))
    fs_full["close_home_spread"] = fs_full["home_spread"].fillna(fs_full["fs_home_spread"])
    fs_full["close_total"] = fs_full["total"].fillna(fs_full["total_line"])
    fs_full["close_fav_is_home"] = np.where(fs_full["close_home_spread"] < 0, 1.0,
                                            np.where(fs_full["close_home_spread"] > 0, 0.0, np.nan))
    # closing-line columns on game for model fit / B1 baseline / outcome labels
    game["margin"] = pd.to_numeric(game["home_score"], errors="coerce") - pd.to_numeric(game["away_score"], errors="coerce")
    game["total_pts"] = pd.to_numeric(game["home_score"], errors="coerce") + pd.to_numeric(game["away_score"], errors="coerce")
    game["close_home_spread"] = pd.to_numeric(game["home_spread"], errors="coerce")
    game["close_total"] = pd.to_numeric(game["total"], errors="coerce")
    hs_c = game["close_home_spread"]
    game["fav_cover"] = np.where(game["margin"] == -hs_c, np.nan,
                                 np.where(hs_c < 0, (game["margin"] > -hs_c).astype(float),
                                          (game["margin"] < -hs_c).astype(float)))
    game["under_hit"] = np.where(game["total_pts"] == game["close_total"], np.nan,
                                 (game["total_pts"] < game["close_total"]).astype(float))
    game["over_hit"] = np.where(game["total_pts"] == game["close_total"], np.nan,
                                (game["total_pts"] > game["close_total"]).astype(float))
    return game, fs_full


def home_team_flag(tc, hs, as_):
    tc = "" if tc is None else str(tc)
    hs = "" if hs is None else str(hs)
    as_ = "" if as_ is None else str(as_)
    if tc in ("", "nan", "None"):
        return False
    if tc == hs:
        return True
    if tc != as_ and (hs.startswith(tc) or tc.startswith(hs)):
        return True
    return False


def load_kalshi_panel(sport, game, feat_cols_ncaab, ncaaf_game=None):
    log(f"loading Kalshi 85-95 panel {sport}...")
    con = con_ro()
    path = "research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz"
    if sport == "NCAAB":
        q = f"""
        WITH raw AS (
          SELECT *, CAST(ask AS DOUBLE) askd, CAST(bid AS DOUBLE) bidd,
            substr(split_part(game,':',2),8) teams, CAST(date AS DATE) d,
            split_part(kalshi_ticker,'-',3) suf
          FROM read_csv_auto('{path}') WHERE sport='NCAAB'
        ), k AS (SELECT * FROM raw WHERE askd-bidd <= 0.051 AND askd BETWEEN 0.85 AND 0.95),
        s AS (
          SELECT game_id, season, CAST(game_date AS DATE) gd, home_abbreviation h, away_abbreviation a,
                 home_score hs, away_score as_, is_holdout
          FROM read_parquet('data/lake/sport=ncaab/table=schedule/season=*/part.parquet',
                            hive_partitioning=1, union_by_name=True)
          WHERE season IN (2026,2027)
        )
        SELECT k.date et_date, k.game, k.kalshi_ticker, k.stat_family, k.side, k.askd ask, k.bidd bid,
               k.quote_minutes_before_start qmb, k.outcome_hit, k.suf, s.game_id, s.season, s.gd game_date,
               s.h, s.a, s.hs, s.as_, s.is_holdout, k.teams
        FROM k JOIN s ON k.d=s.gd AND (k.teams=s.a||s.h)
        """
    else:
        q = f"""
        WITH raw AS (
          SELECT *, CAST(ask AS DOUBLE) askd, CAST(bid AS DOUBLE) bidd,
            substr(split_part(game,':',2),8) teams, CAST(date AS DATE) d,
            split_part(kalshi_ticker,'-',3) suf
          FROM read_csv_auto('{path}') WHERE sport='NCAAF'
        ), k AS (SELECT * FROM raw WHERE askd-bidd <= 0.051 AND askd BETWEEN 0.85 AND 0.95),
        s AS (
          SELECT game_id, season, CAST(timezone('America/New_York', CAST(start_date AS TIMESTAMPTZ)) AS DATE) gd,
                 home_abbreviation h, away_abbreviation a, home_points hs, away_points as_, is_holdout
          FROM read_parquet('data/lake/sport=ncaaf/table=schedule/season=2026/part.parquet')
        )
        SELECT k.date et_date, k.game, k.kalshi_ticker, k.stat_family, k.side, k.askd ask, k.bidd bid,
               k.quote_minutes_before_start qmb, k.outcome_hit, k.suf, s.game_id, s.season, s.gd game_date,
               s.h, s.a, s.hs, s.as_, s.is_holdout, k.teams
        FROM k JOIN s ON k.d=s.gd AND (k.teams=s.a||s.h)
        """
    df = con.execute(q).fetchdf()
    con.close()
    if len(df) == 0:
        return df
    df["et_date"] = pd.to_datetime(df["et_date"]).dt.date.astype(str)
    df["game_date"] = pd.to_datetime(df["game_date"]).dt.date.astype(str)
    df["mid"] = 0.5 * (df["ask"] + df["bid"])
    df["stat_family"] = df["stat_family"].astype(str)
    sm = {"yes": "yes", "no": "no", "true": "yes", "false": "no", "1": "yes", "0": "no"}
    df["side"] = df["side"].astype(str).str.lower().map(sm).fillna(df["side"].astype(str).str.lower())
    df["outcome"] = pd.to_numeric(df["outcome_hit"], errors="coerce").astype(float)
    df["line"] = np.nan
    df["tcode"] = None
    df["num"] = np.nan
    m_sp = df["stat_family"] == "Spread"
    m_tot = df["stat_family"] == "Total"
    ex = df["suf"].astype(str).str.extract(r"^([A-Za-z]+)([0-9]+)$")
    df.loc[m_sp, "tcode"] = ex.loc[m_sp, 0]
    df.loc[m_sp, "num"] = pd.to_numeric(ex.loc[m_sp, 1], errors="coerce")
    df.loc[m_sp, "line"] = df.loc[m_sp, "num"] - 0.5
    df.loc[m_tot, "line"] = pd.to_numeric(df.loc[m_tot, "suf"], errors="coerce") - 0.5
    # validate recomputed outcome against scores
    total_pts = df["hs"] + df["as_"]
    margin_h = df["hs"] - df["as_"]
    # total: yes = over line, no = under
    tot_ok = np.where(df["side"] == "yes", (total_pts > df["line"]).astype(float),
                      (total_pts < df["line"]).astype(float))
    # spread: yes = team wins by over line (num-0.5), no = under
    tcode_s = df["tcode"].astype(str)
    h_s = df["h"].astype(str)
    a_s = df["a"].astype(str)
    is_home_team = np.array([home_team_flag(tc, hs, as_) for tc, hs, as_ in zip(tcode_s, h_s, a_s)], dtype=bool)
    team_margin = np.where(is_home_team, margin_h, -margin_h)
    spread_ok = np.where(df["side"] == "yes", (team_margin > df["line"]).astype(float),
                         (team_margin < df["line"]).astype(float))
    df["recomputed_outcome"] = np.where(m_sp, spread_ok, np.where(m_tot, tot_ok, np.nan))
    both = df["recomputed_outcome"].notna() & df["outcome"].notna()
    df["outcome_match"] = np.where(both, (df["recomputed_outcome"] == df["outcome"]).astype(float), np.nan)
    # attach game features
    if sport == "NCAAB":
        df = df.merge(game[["game_id"] + [c for c in feat_cols_ncaab if c in game.columns]].drop_duplicates("game_id"),
                      on="game_id", how="left", suffixes=("", "_g"))
    else:
        df = df.merge(ncaaf_game[["game_id"] + [c for c in feat_cols_ncaab if c in ncaaf_game.columns]].drop_duplicates("game_id"),
                      on="game_id", how="left", suffixes=("", "_g"))
    return df


def load_quote_f3():
    log("loading quote_time_log F3 NCAAB panel...")
    con = con_ro()
    q = """
    WITH base AS (
      SELECT ticker, side, market_type, line, ask, bid, mid, game_id, game_key, game_date_pt,
             minutes_to_tip, snapshot_id, snapshot_ts_utc, kalshi_title, yes_sub_title,
             ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC) rn
      FROM read_parquet('research/model_continuous/quote_time_log/log/snap_*.parquet', union_by_name=True)
      WHERE sport='NCAAB' AND game_date_pt >= '2026-12-01' AND pregame AND ask_valid AND ask IS NOT NULL AND minutes_to_tip > 0
    )
    SELECT ticker, side, market_type, line, ask, bid, mid, game_id, game_key, game_date_pt,
           minutes_to_tip, snapshot_id, snapshot_ts_utc, kalshi_title, yes_sub_title
    FROM base WHERE rn=1
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["game_date_pt"] = df["game_date_pt"].astype(str)
    df["et_date"] = df["game_date_pt"]
    df["side"] = df["side"].astype(str).str.lower()
    df["mid"] = 0.5 * (df["ask"] + df["bid"])
    df["ask_spread"] = df["ask"] - df["bid"]
    # load results for NCAAB tickers
    results = {}
    with open(ROOT / "research/forward_tracker/results.jsonl") as f:
        for line in f:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            if t.startswith("KXNCAAMB") or t.startswith("KXNCAAB"):
                results[t] = d.get("result")
    df["result"] = df["ticker"].map(results)
    df["outcome"] = np.where(df["result"] == "yes", np.where(df["side"] == "yes", 1.0, 0.0),
                             np.where(df["result"] == "no", np.where(df["side"] == "no", 1.0, 0.0), np.nan))
    # join schedule season 2027 by game_id else game_key date+teams
    con = con_ro()
    sched = con.execute("""
      SELECT game_id, season, CAST(game_date AS DATE) gd, home_abbreviation h, away_abbreviation a,
             home_score hs, away_score as_, is_holdout
      FROM read_parquet('data/lake/sport=ncaab/table=schedule/season=2027/part.parquet')
    """).fetchdf()
    con.close()
    sched["game_date"] = pd.to_datetime(sched["gd"]).dt.date.astype(str)
    sched = sched.drop(columns=["gd"])
    df["game_id_num"] = pd.to_numeric(df["game_id"], errors="coerce")
    df = df.merge(sched.drop_duplicates("game_id"), left_on="game_id_num", right_on="game_id",
                  how="left", suffixes=("", "_s"))
    # fallback by game_key code
    miss = df["game_id_s"].isna()
    if miss.any():
        code = df.loc[miss, "game_key"].astype(str).str.split("|").str[1].str[7:].reset_index(drop=True)
        d = pd.to_datetime(df.loc[miss, "game_date_pt"]).dt.date.astype(str).reset_index(drop=True)
        s2 = sched.copy()
        s2["teams"] = s2["a"] + s2["h"]
        s2["key"] = s2["game_date"] + "|" + s2["teams"]
        s2 = s2.drop_duplicates("key").set_index("key")
        key = d + "|" + code
        m2 = s2.reindex(key.values)
        for c in ["game_id", "season", "h", "a", "hs", "as_", "is_holdout", "game_date"]:
            vals = pd.Series(m2[c].values)
            df[c] = df[c].astype(object)
            df.loc[miss, c] = vals.astype(object).where(vals.notna(), None).values
        df["game_id_s"] = df["game_id_s"].astype(object)
        vals = pd.Series(m2["game_id"].values)
        df.loc[miss, "game_id_s"] = vals.astype(object).where(vals.notna(), None).values
    df["game_id_use"] = df["game_id_s"].fillna(df["game_id_num"]).astype("Int64")
    df["schedule_game_date"] = df["game_date"]
    df["match_type"] = df["market_type"].astype(str)
    df["num"] = np.nan
    df["tcode"] = None
    df["parsed_line"] = np.where(df["line"].notna(), df["line"], np.nan)
    # spread ticker suffix encodes team code + number; line column in quote log is e.g. 5.5
    m_sp = df["match_type"].isin(["spread"])
    suf = df["ticker"].astype(str).str.split("-").str[-1]
    ex = suf.str.extract(r"^([A-Za-z]+)([0-9]+)$")
    df.loc[m_sp, "tcode"] = ex.loc[m_sp, 0]
    df.loc[m_sp, "num"] = pd.to_numeric(ex.loc[m_sp, 1], errors="coerce")
    df.loc[m_sp, "parsed_line"] = pd.to_numeric(df.loc[m_sp, "line"], errors="coerce").fillna(df.loc[m_sp, "num"] - 0.5)
    # validate outcome against schedule scores
    total_pts = df["hs"] + df["as_"]
    margin_h = df["hs"] - df["as_"]
    tot_ok = np.where(df["side"] == "yes", (total_pts > df["parsed_line"]).astype(float),
                      (total_pts < df["parsed_line"]).astype(float))
    tcode_s = df["tcode"].astype(str)
    h_s = df["h"].astype(str)
    a_s = df["a"].astype(str)
    is_home_team = np.array([home_team_flag(tc, hs, as_) for tc, hs, as_ in zip(tcode_s, h_s, a_s)], dtype=bool)
    team_margin = np.where(is_home_team, margin_h, -margin_h)
    spread_ok = np.where(df["side"] == "yes", (team_margin > df["parsed_line"]).astype(float),
                         (team_margin < df["parsed_line"]).astype(float))
    df["recomputed_outcome"] = np.where(df["match_type"] == "total", tot_ok,
                                        np.where(df["match_type"] == "spread", spread_ok, np.nan))
    both = df["recomputed_outcome"].notna() & df["outcome"].notna()
    df["outcome_match"] = np.where(both, (df["recomputed_outcome"] == df["outcome"]).astype(float), np.nan)
    return df


def load_ncaaf_panel():
    log("loading NCAAF schedule/closing/Kalshi...")
    con = con_ro()
    sched = con.execute("""
      SELECT game_id, season, week, start_date,
             CAST(timezone('America/New_York', CAST(start_date AS TIMESTAMPTZ)) AS DATE) game_date,
             home_id, away_id, home_team, away_team, home_abbreviation h, away_abbreviation a,
             home_points, away_points, neutral_site, conference_game, is_holdout
      FROM read_parquet('data/lake/sport=ncaaf/table=schedule/season=*/part.parquet', hive_partitioning=1, union_by_name=True)
      WHERE season BETWEEN 2022 AND 2026
    """).fetchdf()
    con.close()
    sched["game_date"] = pd.to_datetime(sched["game_date"]).dt.date.astype(str)
    sched["total_pts"] = sched["home_points"] + sched["away_points"]
    sched["margin"] = sched["home_points"] - sched["away_points"]
    # build team-game rows
    rows = []
    for side in ["home", "away"]:
        t = pd.DataFrame({
            "game_id": sched["game_id"], "season": sched["season"], "game_date": sched["game_date"],
            "team_id": sched[f"{side}_id"], "team_abbr": sched[side[0] if side == "home" else "a"],
            "pts": sched[f"{side}_points"], "opp_pts": sched["away_points" if side == "home" else "home_points"],
            "is_home": 1 if side == "home" else 0,
        })
        rows.append(t)
    tb = pd.concat(rows, ignore_index=True)
    tb["game_total"] = tb["pts"] + tb["opp_pts"]
    tb["team_pace"] = tb["game_total"] / 2.0  # scoring pace proxy per team-game
    tb["margin_team"] = tb["pts"] - tb["opp_pts"]
    tb["win_team"] = (tb["margin_team"] > 0).astype(float)
    tb["close_game"] = (tb["margin_team"].abs() <= 5).astype(float)
    tb = tb.dropna(subset=["pts", "opp_pts"]).sort_values(["team_id", "game_date", "game_id"]).reset_index(drop=True)
    prior_seas = tb.groupby(["team_id", "season"]).agg(
        seas_pace=("team_pace", "mean"), seas_margin=("margin_team", "mean"),
        seas_win=("win_team", "mean"), seas_close=("close_game", "mean")
    ).reset_index()
    prior_seas["season_next"] = prior_seas["season"] + 1
    pmap = prior_seas.rename(columns={"seas_pace": "prev_seas_pace", "seas_margin": "prev_seas_margin",
                                      "seas_win": "prev_seas_win", "seas_close": "prev_seas_close"})
    tb = tb.merge(pmap[["team_id", "season_next", "prev_seas_pace", "prev_seas_margin", "prev_seas_win", "prev_seas_close"]],
                  left_on=["team_id", "season"], right_on=["team_id", "season_next"], how="left")
    g = tb.groupby(["team_id", "season"], sort=False)
    for col in ["team_pace", "margin_team", "win_team", "close_game"]:
        tb["cum_" + col] = g[col].cumsum() - tb[col]
    tb["n_prior"] = g.cumcount()
    tb["prior_pace"] = (tb["cum_team_pace"] + 4.0 * tb["prev_seas_pace"].fillna(27.5)) / (tb["n_prior"] + 4.0)
    tb["prior_margin"] = (tb["cum_margin_team"] + 4.0 * tb["prev_seas_margin"].fillna(0.0)) / (tb["n_prior"] + 4.0)
    tb["prior_win"] = (tb["cum_win_team"] + 4.0 * tb["prev_seas_win"].fillna(0.5)) / (tb["n_prior"] + 4.0)
    tb["prior_close"] = (tb["cum_close_game"] + 4.0 * tb["prev_seas_close"].fillna(0.15)) / (tb["n_prior"] + 4.0)
    tb["prev_date"] = g["game_date"].shift(1)
    tb["rest_days"] = (pd.to_datetime(tb["game_date"]) - pd.to_datetime(tb["prev_date"])).dt.days
    tb["rest_days"] = tb["rest_days"].fillna(7.0).clip(0, 21)
    home_t = tb[tb["is_home"] == 1][["game_id", "prior_pace", "prior_margin", "prior_win", "prior_close", "rest_days"]].add_prefix("h_")
    home_t = home_t.rename(columns={"h_game_id": "game_id"})
    away_t = tb[tb["is_home"] == 0][["game_id", "prior_pace", "prior_margin", "prior_win", "prior_close", "rest_days"]].add_prefix("a_")
    away_t = away_t.rename(columns={"a_game_id": "game_id"})
    game = sched.merge(home_t, on="game_id", how="left").merge(away_t, on="game_id", how="left")
    game["tempo_mismatch"] = (game["h_prior_pace"] - game["a_prior_pace"]).abs()
    game["pace_sum"] = game["h_prior_pace"] + game["a_prior_pace"]
    game["prior_close_avg"] = 0.5 * (game["h_prior_close"] + game["a_prior_close"])
    game["prior_margin_diff"] = game["h_prior_margin"] - game["a_prior_margin"]
    game["rest_diff_abs"] = (game["h_rest_days"] - game["a_rest_days"]).abs()
    game["prior_strength_diff"] = (game["h_prior_win"] - game["a_prior_win"]).abs()
    game["et_date"] = game["game_date"]
    game["completed"] = game["home_points"].notna() & game["away_points"].notna()

    # closing lines consensus from ncaaf_closing_lines_espn
    con_lake = duckdb.connect(str(ROOT / "data/lake/lake.duckdb"), read_only=True)
    cl = con_lake.execute("""
      SELECT game_id, season, game_date,
        home_spread, total,
        home_spread_odds, away_spread_odds,
        over_odds, under_odds,
        1 AS n_books
      FROM ncaaf_closing_lines_espn
      WHERE season IN (2023,2024) AND provider_id=58
        AND home_spread IS NOT NULL AND total IS NOT NULL
    """).fetchdf()
    con_lake.close()
    cl["game_date"] = cl["game_date"].astype(str)
    game = game.merge(cl.drop(columns=["season", "game_date"]), on="game_id", how="left")

    # build closing consensus leg panel (under/fav/over) for games with odds
    def amer_to_imp(o):
        o = np.asarray(o, dtype=float)
        with np.errstate(divide="ignore", invalid="ignore"):
            out = np.where(o < 0, -o / (-o + 100.0), 100.0 / (o + 100.0))
        return np.where(np.isfinite(out), out, np.nan)

    gcl = game[game["home_spread"].notna() & game["total"].notna() & game["completed"]].copy()
    for oc in ["home_spread_odds", "away_spread_odds", "over_odds", "under_odds"]:
        ov = pd.to_numeric(gcl[oc], errors="coerce")
        gcl = gcl[ov.notna() & (ov.abs() >= 100) & (ov.abs() <= 500)].copy()
    hs_o = amer_to_imp(gcl["home_spread_odds"].values)
    as_o = amer_to_imp(gcl["away_spread_odds"].values)
    ns = np.where(np.isfinite(hs_o) & np.isfinite(as_o) & ((hs_o + as_o) > 0), hs_o + as_o, np.nan)
    ov_o = amer_to_imp(gcl["over_odds"].values)
    un_o = amer_to_imp(gcl["under_odds"].values)
    nt = np.where(np.isfinite(ov_o) & np.isfinite(un_o) & ((ov_o + un_o) > 0), ov_o + un_o, np.nan)
    gcl["p_close_home_covers"] = hs_o / ns
    gcl["p_close_over"] = ov_o / nt
    gcl["p_close_under"] = un_o / nt
    gcl["fav_is_home"] = np.where(gcl["home_spread"] < 0, 1.0, np.where(gcl["home_spread"] > 0, 0.0, np.nan))
    gcl["p_close_fav"] = np.where(gcl["fav_is_home"] == 1, gcl["p_close_home_covers"], 1 - gcl["p_close_home_covers"])
    gcl["fav_cover"] = np.where(gcl["margin"] == -gcl["home_spread"], np.nan,
                                 np.where(gcl["home_spread"] < 0, (gcl["margin"] > -gcl["home_spread"]).astype(float),
                                          (gcl["margin"] < -gcl["home_spread"]).astype(float)))
    gcl["under_hit"] = (gcl["total_pts"] < gcl["total"]).astype(float)
    gcl["over_hit"] = (gcl["total_pts"] > gcl["total"]).astype(float)
    # implied price (with vig) for favorite spread / under / over
    # Real-vig consensus price in probability dollars = raw implied probability (includes vig/overround)
    gcl["ask_under"] = np.clip(un_o, 0.01, 0.99)
    gcl["ask_over"] = np.clip(ov_o, 0.01, 0.99)
    hs, as2 = hs_o, as_o
    gcl["ask_fav_cover"] = np.clip(np.where(gcl["fav_is_home"] == 1, hs, as2), 0.01, 0.99)
    gcl["close_home_spread"] = gcl["home_spread"]
    gcl["close_total"] = gcl["total"]
    close_cols = ["game_id", "home_spread", "total", "p_close_fav", "p_close_under", "p_close_over",
                  "fav_is_home", "fav_cover", "under_hit", "over_hit", "ask_fav_cover", "ask_under", "ask_over"]
    game2 = game.merge(gcl[close_cols].rename(columns={"home_spread": "close_home_spread", "total": "close_total"}),
                       on="game_id", how="left")
    return game2, gcl


# ---------------------------------------------------------------------------
# feature standardization and fit functions
# ---------------------------------------------------------------------------
def prep_fit_features(train_df, test_dfs, cols):
    """Standardize continuous features using train stats; fills NaN with train median."""
    stats_map = {}
    for c in cols:
        tr = pd.to_numeric(train_df[c], errors="coerce")
        med = float(tr.median()) if tr.notna().any() else 0.0
        tr_f = tr.fillna(med)
        mu = float(tr_f.mean()) if len(tr_f) else 0.0
        sd = float(tr_f.std()) if len(tr_f) > 1 and tr_f.std() > 1e-9 else 1.0
        stats_map[c] = (mu, sd, med)
    def tx(df):
        out = {}
        for c in cols:
            mu, sd, med = stats_map[c]
            v = pd.to_numeric(df[c], errors="coerce").fillna(med)
            out[c] = (v - mu) / sd
        return pd.DataFrame(out, index=df.index)
    return tx(train_df), [tx(d) for d in test_dfs], stats_map


def fit_bivariate_model(train, test_list, extra_cols=None):
    """Fit skew-t marginals for margin/total with closing-line anchors + tempo features,
    then fit tempo-conditioned Gaussian copula. train and test are game-level frames."""
    feat_cols = ["pace_sum", "tempo_mismatch", "rest_diff_abs", "prior_margin_diff", "prior_close_avg"]
    tr_f, te_fs, stats_map = prep_fit_features(train, test_list, feat_cols)
    Xm_tr = np.column_stack([
        np.ones(len(train)), -train["close_home_spread"].values,
        tr_f["pace_sum"].values, tr_f["tempo_mismatch"].values,
        tr_f["prior_margin_diff"].values, tr_f["rest_diff_abs"].values
    ])
    Xt_tr = np.column_stack([
        np.ones(len(train)), train["close_total"].values,
        tr_f["pace_sum"].values, tr_f["tempo_mismatch"].values, tr_f["prior_close_avg"].values
    ])
    tmask = train["margin"].notna().values & train["total_pts"].notna().values
    m_model, m_info = fit_skew_t_reg(Xm_tr[tmask], train["margin"].values[tmask])
    t_model, t_info = fit_skew_t_reg(Xt_tr[tmask], train["total_pts"].values[tmask])
    # residuals -> copula
    mu_m_tr = m_model.mu(Xm_tr[tmask])
    mu_t_tr = t_model.mu(Xt_tr[tmask])
    u_m = m_model.quantile_u(train["margin"].values[tmask], mu_m_tr)
    u_t = t_model.quantile_u(train["total_pts"].values[tmask], mu_t_tr)
    z_m = stats.norm.ppf(u_m)
    z_t = stats.norm.ppf(u_t)
    mm_z = tr_f["tempo_mismatch"].values[tmask]
    cop_c, cop_info = fit_copula_rho(z_m, z_t, mm_z)
    out = []
    for te, te_f in zip(test_list, te_fs):
        Xm = np.column_stack([
            np.ones(len(te)), -te["close_home_spread"].values,
            te_f["pace_sum"].values, te_f["tempo_mismatch"].values,
            te_f["prior_margin_diff"].values, te_f["rest_diff_abs"].values
        ])
        Xt = np.column_stack([
            np.ones(len(te)), te["close_total"].values,
            te_f["pace_sum"].values, te_f["tempo_mismatch"].values, te_f["prior_close_avg"].values
        ])
        mu_m = m_model.mu(Xm)
        mu_t = t_model.mu(Xt)
        rho = np.tanh(cop_c[0] + cop_c[1] * te_f["tempo_mismatch"].values)
        out.append({
            "mu_margin": mu_m, "mu_total": mu_t, "rho": rho,
            "m_model": m_model, "t_model": t_model,
            "m_cdf": m_model.cdf, "t_cdf": t_model.cdf,
        })
    info = {"margin_model": m_info, "total_model": t_info, "copula": cop_info, "feature_stats": stats_map}
    return out, info


def prob_leg_from_model(pred, event, threshold):
    """Compute marginal probability from model prediction dict.
    event: 'margin_gt','margin_lt','total_gt','total_lt'."""
    mu_m = pred["mu_margin"]
    mu_t = pred.get("mu_total")
    if event == "margin_gt":
        return 1.0 - pred["m_cdf"](np.asarray(threshold) - mu_m)
    if event == "margin_lt":
        return pred["m_cdf"](np.asarray(threshold) - mu_m)
    if event == "total_gt":
        return 1.0 - pred["t_cdf"](np.asarray(threshold) - mu_t)
    if event == "total_lt":
        return pred["t_cdf"](np.asarray(threshold) - mu_t)
    raise ValueError(event)


def prob_pair_from_model(pred, ev1, th1, ev2, th2):
    """Joint probability via Gaussian copula using marginal skew-t CDFs.
    Event suffix _gt = P(X > threshold), _lt = P(X < threshold)."""
    p1 = prob_leg_from_model(pred, ev1, th1)
    p2 = prob_leg_from_model(pred, ev2, th2)
    p1 = np.clip(np.asarray(p1, float), 1e-8, 1 - 1e-8)
    p2 = np.clip(np.asarray(p2, float), 1e-8, 1 - 1e-8)
    p1, p2 = np.broadcast_arrays(p1, p2)
    upper1 = ev1.endswith("_gt")
    upper2 = ev2.endswith("_gt")
    # latent normal threshold such that P(event)=p
    z1 = np.where(upper1, -stats.norm.ppf(p1), stats.norm.ppf(p1))
    z2 = np.where(upper2, -stats.norm.ppf(p2), stats.norm.ppf(p2))
    rho = np.clip(np.asarray(pred["rho"], float), -0.99, 0.99)
    sr = np.sign(rho) * np.sqrt(np.abs(rho))
    sc = np.sqrt(np.clip(1.0 - np.abs(rho), 1e-9, 1.0))
    out = np.zeros_like(z1, dtype=float)
    for z, w in zip(GH_Z, GH_WN):
        q1 = (z1 - sr * z) / sc
        q2 = (z2 - sr * z) / sc
        p1c = 1.0 - stats.norm.cdf(q1) if upper1 else stats.norm.cdf(q1)
        p2c = 1.0 - stats.norm.cdf(q2) if upper2 else stats.norm.cdf(q2)
        out += w * p1c * p2c
    return np.clip(out, 1e-8, 1 - 1e-8)


# ---------------------------------------------------------------------------
# NCAAB main pipeline
# ---------------------------------------------------------------------------
def run_ncaab():
    game, fs = load_ncaab_panel()
    feat_cols_ncaab = ["tempo_mismatch", "pace_sum", "prior_close_avg", "prior_margin_diff", "prior_efg_diff",
                       "prior_tov_diff", "prior_orb_diff", "prior_ftr_diff", "prior_strength_diff", "rest_diff_abs",
                       "neutral_site", "conference_competition", "h_prior_pace", "a_prior_pace"]
    kalshi = load_kalshi_panel("NCAAB", game, feat_cols_ncaab)
    f3 = load_quote_f3()
    # attach game features to f3
    f3 = f3.rename(columns={"h": "h_g", "a": "a_g", "hs": "hs_g", "as_": "as_g", "is_holdout": "is_holdout_g"})
    if "game_id" in f3.columns:
        f3 = f3.drop(columns=["game_id"])
    gsel = game[["game_id"] + feat_cols_ncaab + ["home_spread", "total", "is_holdout", "neutral_site", "conference_competition"]].drop_duplicates("game_id").copy()
    gsel = gsel.rename(columns={"game_id": "game_id_gm"})
    f3 = f3.merge(gsel, left_on="game_id_use", right_on="game_id_gm", how="left")
    # audit
    audit = {
        "ncaab_schedule_rows": int(len(game)),
        "ncaab_completed_games": int(game["completed"].sum()),
        "ncaab_holdout_games": int((game["is_holdout"] == 1).sum()),
        "ncaab_fs_pairs": int(len(fs)),
        "ncaab_fs_join_rate": float(fs["home_score"].notna().mean()),
        "ncaab_fs_price_sources": ["book_game_contract"],
        "ncaab_fs_fair_lt_ask_frac": float((fs["under_fair"] < fs["under_ask"]).mean()),
        "ncaab_kalshi_rows_matched": int(len(kalshi)),
        "ncaab_kalshi_games_matched": int(kalshi["game_id"].nunique()) if len(kalshi) else 0,
        "ncaab_kalshi_outcome_match": float(kalshi["outcome_match"].mean()) if len(kalshi) else None,
        "ncaab_f3_rows": int(len(f3)),
        "ncaab_f3_matched_games": int(f3["game_id_use"].notna().sum()),
        "ncaab_f3_outcome_match": float(f3["outcome_match"].mean()) if len(f3) else None,
        "ncaab_f3_prehold_tickers": int(f3.loc[f3["et_date"] <= "2026-12-27", "ticker"].nunique()),
        "ncaab_f3_prehold_dates": int(f3.loc[f3["et_date"] <= "2026-12-27", "et_date"].nunique()),
        "ncaab_f3_all_tickers": int(f3["ticker"].nunique()),
        "ncaab_f3_all_dates": int(f3["et_date"].nunique()),
    }
    log(f"NCAAB audit: {json.dumps(audit)}")

    # fold definitions
    folds = [
        ("F1_2024-25", 2024, 2025),
        ("F2_2025-26", 2025, 2026),
        ("F3_2026-27", 2026, 2027),
    ]
    oos_legs = []
    oos_pairs = []
    fold_models = {}
    train_thresholds = {}
    for fold_name, train_max_season, test_season in folds:
        tr = game[(game["season"] <= train_max_season) & game["completed"] &
                  (game["is_holdout"] != 1) &
                  ~game["game_date"].astype(str).isin(["2026-11-28", "2026-11-29"])].copy()
        tr = tr[tr["close_home_spread"].notna() & tr["close_total"].notna() &
                tr["margin"].notna() & tr["total_pts"].notna()].copy()
        te = game[(game["season"] == test_season) & game["completed"] &
                  (game["is_holdout"] != 1) &
                  ~game["game_date"].astype(str).isin(["2026-11-28", "2026-11-29"])].copy()
        te = te[te["close_home_spread"].notna() & te["close_total"].notna() &
                te["margin"].notna() & te["total_pts"].notna()].copy()
        assert len(set(tr["game_id"]) & set(te["game_id"])) == 0
        q75 = float(tr["tempo_mismatch"].quantile(0.75))
        med_pace = float(tr["pace_sum"].median())
        q75_close = float(tr["prior_close_avg"].quantile(0.75))
        train_thresholds[fold_name] = {"q75_mismatch": q75, "median_pace_sum": med_pace, "q75_close_rate": q75_close}
        log(f"{fold_name}: train_games={len(tr)} test_games={len(te)} q75_mm={q75:.3f} med_pace={med_pace:.3f}")
        pred_list, info = fit_bivariate_model(tr, [te], None)
        pred = pred_list[0]
        fold_models[fold_name] = {"train_n": int(len(tr)), "test_n": int(len(te)), **train_thresholds[fold_name],
                                  "model_info": info}
        # attach predictions to te
        te = te.copy()
        te["rho"] = pred["rho"]
        te["p_model_under"] = prob_leg_from_model(pred, "total_lt", te["close_total"].values)
        # favorite spread margin threshold: home favorite: margin > -home_spread => margin > close_home_spread_abs? If home_spread<0, favorite home covers if margin > -home_spread; threshold = -close_home_spread. If away favorite (home_spread>0), favorite away covers if margin < -home_spread (line negative?) away spread = -home_spread; away covers if margin < -home_spread = threshold. General: thr = -close_home_spread; if fav_is_home: margin > thr else margin < thr.
        te["fav_thr"] = -te["close_home_spread"]
        ev_fav = np.where(te["fav_is_home"] == 1, "margin_gt", "margin_lt")
        p_fav = np.zeros(len(te))
        m1 = te["fav_is_home"] == 1
        if m1.any():
            p_fav[m1.values] = prob_leg_from_model({"mu_margin": pred["mu_margin"][m1.values], "m_cdf": pred["m_cdf"]},
                                                   "margin_gt", te.loc[m1, "fav_thr"].values)
        m0 = te["fav_is_home"] == 0
        if m0.any():
            p_fav[m0.values] = prob_leg_from_model({"mu_margin": pred["mu_margin"][m0.values], "m_cdf": pred["m_cdf"]},
                                                   "margin_lt", te.loc[m0, "fav_thr"].values)
        te["p_model_fav"] = p_fav
        # joint pair probability (fav & under)
        te["p_model_joint"] = prob_pair_from_model(pred, "margin_gt", te["fav_thr"].values, "total_lt", te["close_total"].values)
        # fix for away favorite (margin_lt) by computing separately? use generic calls:
        pj = np.ones(len(te))
        if m1.any():
            sub = {"mu_margin": pred["mu_margin"][m1.values], "mu_total": pred["mu_total"][m1.values],
                   "m_cdf": pred["m_cdf"], "t_cdf": pred["t_cdf"], "rho": pred["rho"][m1.values]}
            pj[m1.values] = prob_pair_from_model(sub, "margin_gt", te.loc[m1, "fav_thr"].values, "total_lt", te.loc[m1, "close_total"].values)
        if m0.any():
            sub = {"mu_margin": pred["mu_margin"][m0.values], "mu_total": pred["mu_total"][m0.values],
                   "m_cdf": pred["m_cdf"], "t_cdf": pred["t_cdf"], "rho": pred["rho"][m0.values]}
            pj[m0.values] = prob_pair_from_model(sub, "margin_lt", te.loc[m0, "fav_thr"].values, "total_lt", te.loc[m0, "close_total"].values)
        te["p_model_joint"] = pj
        te["extreme"] = (te["tempo_mismatch"] >= q75).astype(int)
        te["high_tempo"] = (te["pace_sum"] >= med_pace).astype(int)
        te["close_spread"] = (te["home_spread"].abs() <= 3).astype(int)
        te["ot_prone"] = (te["prior_close_avg"] >= q75_close).astype(int)
        te["fold"] = fold_name
        # model means for diagnostics
        te["mu_margin"] = pred["mu_margin"]
        te["mu_total"] = pred["mu_total"]

        # create leg rows for fs test seasons only (F1,F2) and also F3 fs absent
        fs_te = fs[(fs["season"] == test_season) & (fs["is_holdout"] != 1) &
                   ~fs["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()
        # match to te by game_id (te has features & predictions)
        if len(fs_te):
            mg = te[["game_id", "p_model_under", "p_model_fav", "p_model_joint", "extreme", "rho",
                     "tempo_mismatch", "pace_sum", "prior_close_avg", "prior_margin_diff", "prior_efg_diff",
                     "prior_tov_diff", "prior_orb_diff", "prior_ftr_diff", "prior_strength_diff", "rest_diff_abs",
                     "neutral_site", "conference_competition", "high_tempo", "close_spread", "ot_prone",
                     "fold", "mu_margin", "mu_total", "home_spread", "total"]]
            drop_ov = [c for c in mg.columns if c in fs_te.columns and c != "game_id"]
            fs_m = fs_te.drop(columns=drop_ov).merge(mg, on="game_id", how="inner")
            # under legs
            u = fs_m.copy()
            u["leg_type"] = "under_book"
            u["p_model"] = u["p_model_under"]
            u["p_market"] = u["under_ask"]
            u["p_close"] = u["p_close_under"]
            u["p_fair_market"] = u["under_fair"]
            u["outcome"] = u["under_hit"]
            u["ask"] = u["under_ask"]
            u["line_used"] = u["total_line"]
            # fav spread legs
            f = fs_m.copy()
            f["leg_type"] = "fav_spread_book"
            f["p_model"] = f["p_model_fav"]
            f["p_market"] = f["fav_ask"]
            f["p_close"] = f["p_close_fav"]
            f["p_fair_market"] = f["fav_fair"]
            f["outcome"] = f["fav_cover"]
            f["ask"] = f["fav_ask"]
            f["line_used"] = f["spread_line"]
            # over legs
            o = fs_m.copy()
            o["leg_type"] = "over_book"
            o["p_model"] = 1.0 - o["p_model_under"]
            o["p_market"] = o["over_ask"]
            o["p_close"] = o["p_close_over"]
            o["p_fair_market"] = o["over_fair"]
            o["outcome"] = o["over_hit"]
            o["ask"] = o["over_ask"]
            o["line_used"] = o["total_line"]
            for d in [u, f, o]:
                d["fold"] = fold_name
                cols = ["game_id", "et_date", "fold", "leg_type", "p_model", "p_market", "ask", "outcome",
                        "p_close", "p_fair_market", "p_model_joint", "extreme", "tempo_mismatch", "pace_sum",
                        "prior_close_avg", "prior_margin_diff", "prior_efg_diff", "prior_tov_diff",
                        "prior_orb_diff", "prior_ftr_diff", "prior_strength_diff", "rest_diff_abs",
                        "neutral_site", "conference_competition", "high_tempo", "close_spread", "ot_prone",
                        "rho", "line_used", "mu_margin", "mu_total"]
                oos_legs.append(d[[c for c in cols if c in d.columns]].copy())
            # pair table
            pair = fs_m.copy()
            pair["p_market_indep"] = pair["p_close_fav"] * pair["p_close_under"]
            pair["p_model_indep"] = pair["p_model_fav"] * pair["p_model_under"]
            pair["p_market_indep_fair"] = pair["fav_fair"] * pair["under_fair"]
            pair["outcome_joint"] = pair["fav_cover"] * pair["under_hit"]
            pair["fold"] = fold_name
            cols_p = ["game_id", "et_date", "fold", "p_model_fav", "p_model_under", "p_model_joint",
                      "p_close_fav", "p_close_under", "p_market_indep", "p_model_indep", "p_market_indep_fair",
                      "fav_cover", "under_hit", "outcome_joint", "extreme", "tempo_mismatch", "pace_sum",
                      "prior_close_avg", "high_tempo", "close_spread", "ot_prone", "rho",
                      "home_score", "away_score", "home_spread", "total", "total_line", "spread_line"]
            oos_pairs.append(pair[[c for c in cols_p if c in pair.columns]].copy())

        # F3: Kalshi 85-95 and quote_time_log legs on season 2027 non-holdout
        if test_season == 2027:
            # quote_time_log pre-holdout legs with matched game
            f3_te = f3[(f3["et_date"] <= "2026-12-27") & (f3["schedule_game_date"].astype(str) != "NaT")].copy()
            f3_te = f3_te[f3_te["et_date"].isin(te["et_date"].unique()) | True]
            # join on game_id_use
            mg_cols = te[["game_id", "p_model_under", "p_model_fav", "p_model_joint", "rho", "extreme",
                          "tempo_mismatch", "pace_sum", "prior_close_avg", "prior_margin_diff", "prior_efg_diff",
                          "prior_tov_diff", "prior_orb_diff", "prior_ftr_diff", "prior_strength_diff",
                          "rest_diff_abs", "neutral_site", "conference_competition", "high_tempo",
                          "close_spread", "ot_prone", "fold", "mu_margin", "mu_total", "home_spread",
                          "total", "home_abbreviation", "away_abbreviation"]].copy()
            te_m = te[["game_id"] + [c for c in mg_cols.columns if c != "game_id"]].copy()
            te_m["game_id_key"] = te_m["game_id"].astype(str)
            # need model cdfs for each game; use pred arrays keyed by game_id
            pred_index = {gid: i for i, gid in enumerate(te["game_id"].values)}
            f3_te["game_id_key"] = f3_te["game_id_use"].astype(str)
            f3j = f3_te.merge(te_m, on="game_id_key", how="inner", suffixes=("", "_te"))
            f3j["game_id"] = pd.to_numeric(f3j["game_id"], errors="coerce")
            # compute p_model per row using model cdfs and game-specific mu/rho
            p_mod = np.full(len(f3j), np.nan)
            ev = np.array(["none"] * len(f3j), dtype=object)
            thr = np.full(len(f3j), np.nan)
            for i, row in enumerate(f3j.itertuples(index=False)):
                gid = row.game_id
                if gid not in pred_index:
                    continue
                j = pred_index[gid]
                mt = str(row.match_type)
                side = str(row.side)
                line = float(row.parsed_line) if pd.notna(row.parsed_line) else np.nan
                if not np.isfinite(line):
                    continue
                if mt == "total":
                    if side == "yes":
                        ev[i] = "total_gt"
                    else:
                        ev[i] = "total_lt"
                    thr[i] = line
                elif mt == "spread":
                    tcode = str(row.tcode)
                    if tcode == str(row.home_abbreviation) or tcode == str(row.h_g):
                        if side == "yes":
                            ev[i] = "margin_gt"
                        else:
                            ev[i] = "margin_lt"
                        thr[i] = line
                    else:
                        # away team margin = -home margin; away wins by > line => home margin < -line
                        if side == "yes":
                            ev[i] = "margin_lt"
                        else:
                            ev[i] = "margin_gt"
                        thr[i] = -line
                else:
                    continue
                mu_m = pred["mu_margin"][j]
                mu_t = pred["mu_total"][j]
                if ev[i].startswith("margin"):
                    v = float(pred["m_cdf"](thr[i] - mu_m))
                    p_mod[i] = 1.0 - v if ev[i].endswith("_gt") else v
                else:
                    v = float(pred["t_cdf"](thr[i] - mu_t))
                    p_mod[i] = 1.0 - v if ev[i].endswith("_gt") else v
            f3j["event"] = ev
            f3j["threshold"] = thr
            f3j["p_model"] = p_mod
            f3j["p_market"] = f3j["ask"]
            f3j["p_fair_market"] = f3j["mid"]
            f3j["ask_spread"] = f3j["ask"] - f3j["bid"]
            f3j["outcome"] = f3j["outcome"]
            f3j["line_used"] = f3j["threshold"]
            f3j["fold"] = fold_name
            # filter valid real ask rows: spread<=0.05, ask 0..1, outcome known, pregame; keep only total/spread
            f3v = f3j[(f3j["ask_spread"] <= 0.051) & f3j["ask"].between(0.02, 0.98) &
                      f3j["outcome"].notna() & f3j["p_model"].notna() &
                      f3j["match_type"].isin(["total", "spread"])].copy()
            # keep under legs (total side=no) and spread legs on favorite team or all eligible; tag leg type
            f3v["favorite_team"] = np.where(f3v["home_spread"] < 0, f3v["home_abbreviation"], f3v["away_abbreviation"])
            f3v["is_fav_team_spread"] = (f3v["match_type"] == "spread") & (f3v["tcode"].astype(str) == f3v["favorite_team"].astype(str))
            f3v["leg_type"] = np.where(f3v["match_type"] == "total", np.where(f3v["side"] == "no", "under_kalshi_f3", "over_kalshi_f3"),
                                       np.where(f3v["is_fav_team_spread"], "fav_spread_kalshi_f3", "other_spread_kalshi_f3"))
            # pair rows for under+fav spread same game
            cols_leg = ["game_id", "et_date", "fold", "leg_type", "p_model", "p_market", "ask", "outcome",
                        "p_fair_market", "extreme", "tempo_mismatch", "pace_sum", "prior_close_avg",
                        "prior_margin_diff", "prior_efg_diff", "prior_tov_diff", "prior_orb_diff",
                        "prior_ftr_diff", "prior_strength_diff", "rest_diff_abs", "neutral_site",
                        "conference_competition", "high_tempo", "close_spread", "ot_prone", "rho",
                        "line_used", "mu_margin", "mu_total", "ask_spread"]
            # compute pair dependence on f3v directly
            # (pair table for f3 using favorite spread yes? use any spread leg matched with under leg)
            oos_legs.append(f3v[[c for c in cols_leg if c in f3v.columns]].copy())
            if len(f3v):
                # pair: under leg + fav spread leg per game (prefer is_fav_team_spread, else any spread)
                sp = f3v[f3v["match_type"] == "spread"].copy()
                un = f3v[f3v["leg_type"] == "under_kalshi_f3"].copy()
                if len(sp) and len(un):
                    sp1 = sp.sort_values(["is_fav_team_spread", "ask_spread"], ascending=[False, True]).drop_duplicates("game_id")
                    pair3 = un.merge(sp1[["game_id", "p_model", "p_market", "outcome", "ask", "leg_type", "tcode", "p_fair_market"]],
                                     on="game_id", suffixes=("_u", "_s"))
                    pair3["outcome_joint"] = pair3["outcome_u"] * pair3["outcome_s"]
                    pair3["p_model_indep"] = pair3["p_model_u"] * pair3["p_model_s"]
                    pair3["p_market_indep_fair"] = pair3["p_fair_market_u"] * pair3["p_fair_market_s"]
                    pair3["fold"] = fold_name
                    pair3 = pair3.rename(columns={"outcome_u": "under_hit", "outcome_s": "fav_cover",
                                                  "p_model_u": "p_model_under", "p_model_s": "p_model_fav",
                                                  "p_market_u": "p_close_under", "p_market_s": "p_close_fav"})
                    cols_p3 = ["game_id", "et_date", "fold", "p_model_under", "p_model_fav", "p_model_indep",
                               "p_close_under", "p_close_fav", "p_market_indep_fair", "under_hit", "fav_cover",
                               "outcome_joint", "extreme", "tempo_mismatch", "pace_sum", "prior_close_avg",
                               "high_tempo", "close_spread", "ot_prone", "rho"]
                    oos_pairs.append(pair3[[c for c in cols_p3 if c in pair3.columns]].copy())
            # Kalshi 85-95 NCAAB valid tight panel (season 2027 pre-holdout, matched)
            k_te = kalshi[(kalshi["season"] == 2027) & (kalshi["is_holdout"] != 1) &
                          ~kalshi["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()
            k_te["game_id_key"] = k_te["game_id"].astype(str)
            kj = k_te.merge(te_m, on="game_id_key", how="inner", suffixes=("", "_te"))
            kj["game_id"] = pd.to_numeric(kj["game_id"], errors="coerce")
            p_mod = np.full(len(kj), np.nan)
            ev = np.array(["none"] * len(kj), dtype=object)
            thr = np.full(len(kj), np.nan)
            for i, row in enumerate(kj.itertuples(index=False)):
                gid = row.game_id
                if gid not in pred_index:
                    continue
                j = pred_index[gid]
                fam = str(row.stat_family)
                side = str(row.side)
                if fam == "Total":
                    line = float(row.line)
                    ev[i] = "total_gt" if side == "yes" else "total_lt"
                    thr[i] = line
                elif fam == "Spread":
                    num = float(row.num)
                    tcode = str(row.tcode)
                    if tcode == str(row.home_abbreviation) or tcode == str(row.h):
                        ev[i] = "margin_gt" if side == "yes" else "margin_lt"
                        thr[i] = num
                    else:
                        ev[i] = "margin_lt" if side == "yes" else "margin_gt"
                        thr[i] = -num
                else:
                    continue
                mu_m = pred["mu_margin"][j]
                mu_t = pred["mu_total"][j]
                if ev[i].startswith("margin"):
                    v = float(pred["m_cdf"](thr[i] - mu_m))
                    p_mod[i] = 1.0 - v if ev[i].endswith("_gt") else v
                else:
                    v = float(pred["t_cdf"](thr[i] - mu_t))
                    p_mod[i] = 1.0 - v if ev[i].endswith("_gt") else v
            kj["event"] = ev
            kj["threshold"] = thr
            kj["p_model"] = p_mod
            kj["p_market"] = kj["ask"]
            kj["p_fair_market"] = kj["mid"]
            kj["ask_spread"] = kj["ask"] - kj["bid"]
            kj["line_used"] = kj["threshold"]
            kj["favorite_team"] = np.where(kj["home_spread"] < 0, kj["home_abbreviation"], kj["away_abbreviation"])
            kj["is_fav_team_spread"] = (kj["stat_family"] == "Spread") & (kj["tcode"].astype(str) == kj["favorite_team"].astype(str))
            kj["leg_type"] = np.where(kj["stat_family"] == "Total", np.where(kj["side"] == "no", "under_kalshi", "over_kalshi"),
                                      np.where(kj["is_fav_team_spread"], "fav_spread_kalshi", "dog_spread_kalshi"))
            kjv = kj[kj["p_model"].notna() & kj["outcome"].notna()].copy()
            # keep pair diagnostic for under + spread per game (separate from H3)
            oos_legs.append(kjv[[c for c in cols_leg if c in kjv.columns]].copy())

    for i_, d_ in enumerate(oos_legs):
        if d_.columns.duplicated().any():
            log(f"WARN oos_legs[{i_}] duplicate cols: {list(d_.columns[d_.columns.duplicated()])}")
            d_ = d_.loc[:, ~d_.columns.duplicated()]
            oos_legs[i_] = d_
    for i_, d_ in enumerate(oos_pairs):
        if d_.columns.duplicated().any():
            log(f"WARN oos_pairs[{i_}] duplicate cols: {list(d_.columns[d_.columns.duplicated()])}")
            d_ = d_.loc[:, ~d_.columns.duplicated()]
            oos_pairs[i_] = d_
    legs = pd.concat(oos_legs, ignore_index=True) if oos_legs else pd.DataFrame()
    pairs = pd.concat(oos_pairs, ignore_index=True) if oos_pairs else pd.DataFrame()
    log(f"OOS legs: {len(legs)} rows; pairs: {len(pairs)} rows")
    return game, fs, kalshi, f3, legs, pairs, audit, fold_models, train_thresholds


# ---------------------------------------------------------------------------
# NCAAF pipeline
# ---------------------------------------------------------------------------
def run_ncaaf():
    game, gcl = load_ncaaf_panel()
    audit = {
        "ncaaf_schedule_rows": int(len(game)),
        "ncaaf_completed_games": int(game["completed"].sum()),
        "ncaaf_holdout_games": int((game["is_holdout"] == 1).sum()),
        "ncaaf_closing_games_2023_2024": int(len(gcl)),
        "ncaaf_closing_seasons": sorted(gcl["season"].dropna().astype(int).unique().tolist()),
    }
    log(f"NCAAF audit: {json.dumps(audit)}")
    oos_legs = []
    oos_pairs = []
    fold_models = {}
    gclose = game[game["close_home_spread"].notna() & game["close_total"].notna()].copy()
    tr = gclose[(gclose["season"] <= 2023) & gclose["completed"] & (gclose["is_holdout"] != 1)].copy()
    te = gclose[(gclose["season"] == 2024) & gclose["completed"] & (gclose["is_holdout"] != 1)].copy()
    if len(tr) > 100 and len(te) > 100:
        q75 = float(tr["tempo_mismatch"].quantile(0.75))
        pred_list, info = fit_bivariate_model(tr, [te], None)
        pred = pred_list[0]
        fold_models["NCAAF_F1_2024-25"] = {"train_n": int(len(tr)), "test_n": int(len(te)), "q75_mismatch": q75, "model_info": info}
        te = te.copy()
        te["rho"] = pred["rho"]
        te["extreme"] = (te["tempo_mismatch"] >= q75).astype(int)
        te["fold"] = "NCAAF_F1_2024-25"
        te["p_model_under"] = prob_leg_from_model(pred, "total_lt", te["close_total"].values)
        m1 = te["fav_is_home"] == 1
        m0 = te["fav_is_home"] == 0
        p_fav = np.zeros(len(te))
        thr = -te["close_home_spread"].values
        if m1.any():
            p_fav[m1.values] = prob_leg_from_model({"mu_margin": pred["mu_margin"][m1.values], "m_cdf": pred["m_cdf"]}, "margin_gt", thr[m1.values])
        if m0.any():
            p_fav[m0.values] = prob_leg_from_model({"mu_margin": pred["mu_margin"][m0.values], "m_cdf": pred["m_cdf"]}, "margin_lt", thr[m0.values])
        te["p_model_fav"] = p_fav
        u = te.copy()
        u["leg_type"] = "under_book"
        u["p_model"] = u["p_model_under"]
        u["p_market"] = u["ask_under"]
        u["ask"] = u["ask_under"]
        u["outcome"] = u["under_hit"]
        u["p_close"] = u["p_close_under"]
        u["p_fair_market"] = u["p_close_under"]
        u["line_used"] = u["close_total"]
        f = te.copy()
        f["leg_type"] = "fav_spread_book"
        f["p_model"] = f["p_model_fav"]
        f["p_market"] = f["ask_fav_cover"]
        f["ask"] = f["ask_fav_cover"]
        f["outcome"] = f["fav_cover"]
        f["p_close"] = f["p_close_fav"]
        f["p_fair_market"] = f["p_close_fav"]
        f["line_used"] = f["close_home_spread"]
        cols = ["game_id", "et_date", "fold", "leg_type", "p_model", "p_market", "ask", "outcome", "p_close",
                "p_fair_market", "extreme", "tempo_mismatch", "pace_sum", "prior_close_avg", "rho",
                "line_used", "prior_margin_diff", "rest_diff_abs", "neutral_site", "conference_game"]
        oos_legs.append(pd.concat([u[[c for c in cols if c in u.columns]], f[[c for c in cols if c in f.columns]]], ignore_index=True))
        pair = te.copy()
        pair["p_market_indep"] = pair["p_close_fav"] * pair["p_close_under"]
        pair["p_model_indep"] = pair["p_model_fav"] * pair["p_model_under"]
        pair["outcome_joint"] = pair["fav_cover"] * pair["under_hit"]
        pair["p_model_joint"] = prob_pair_from_model({"mu_margin": pred["mu_margin"], "mu_total": pred["mu_total"],
                                                      "m_cdf": pred["m_cdf"], "t_cdf": pred["t_cdf"], "rho": pred["rho"]},
                                                     "margin_gt", thr, "total_lt", te["close_total"].values)
        if m0.any():
            sub = {"mu_margin": pred["mu_margin"][m0.values], "mu_total": pred["mu_total"][m0.values],
                   "m_cdf": pred["m_cdf"], "t_cdf": pred["t_cdf"], "rho": pred["rho"][m0.values]}
            pair.loc[m0.values, "p_model_joint"] = prob_pair_from_model(sub, "margin_lt", thr[m0.values],
                                                                         "total_lt", te.loc[m0, "close_total"].values)
        cols_p = ["game_id", "et_date", "fold", "p_model_fav", "p_model_under", "p_model_joint", "p_close_fav",
                  "p_close_under", "p_market_indep", "p_model_indep", "fav_cover", "under_hit", "outcome_joint",
                  "extreme", "tempo_mismatch", "pace_sum", "prior_close_avg", "rho"]
        oos_pairs.append(pair[[c for c in cols_p if c in pair.columns]].copy())
    # F2 2025-26: missing real pricing -> INCONCLUSIVE
    feat_cols_ncaaf = ["tempo_mismatch", "pace_sum", "prior_close_avg", "prior_margin_diff", "rest_diff_abs",
                       "neutral_site", "conference_game"]
    kalshi = load_kalshi_panel("NCAAF", None, feat_cols_ncaaf, ncaaf_game=game)
    audit["ncaaf_kalshi_rows_matched"] = int(len(kalshi))
    audit["ncaaf_kalshi_games_matched"] = int(kalshi["game_id"].nunique()) if len(kalshi) else 0
    audit["ncaaf_kalshi_outcome_match"] = float(kalshi["outcome_match"].mean()) if len(kalshi) else None
    # F3 Kalshi 2026-27 single-season dependence diagnostic (no model probabilities; pricing missing for model anchor)
    if len(kalshi):
        k = kalshi[(kalshi["is_holdout"] != 1) & ~kalshi["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()
        k_test = k[k["et_date"] >= "2026-11-01"].copy()
        k_train_diag = k[k["et_date"] < "2026-11-01"].copy()
        q75 = float(k_train_diag["tempo_mismatch"].quantile(0.75)) if len(k_train_diag) > 20 else float(k["tempo_mismatch"].quantile(0.75))
        k_test["extreme"] = (k_test["tempo_mismatch"] >= q75).astype(int)
        k_test["fold"] = "NCAAF_F3_Kalshi_diag"
        k_test["p_model"] = np.nan
        k_test["p_market"] = k_test["ask"]
        k_test["p_close"] = np.nan
        k_test["p_fair_market"] = k_test["mid"]
        k_test["line_used"] = k_test["line"]
        k_test["leg_type"] = np.where(k_test["stat_family"] == "Total",
                                      np.where(k_test["side"] == "no", "under_kalshi_ncaaf", "over_kalshi_ncaaf"),
                                      "spread_kalshi_ncaaf")
        # pair dependence: under total leg + spread leg per game (any)
        sp = k_test[k_test["stat_family"] == "Spread"].drop_duplicates("game_id")
        un = k_test[k_test["stat_family"].eq("Total") & k_test["side"].eq("no")].drop_duplicates("game_id")
        if len(sp) and len(un):
            pp = un.merge(sp[["game_id", "outcome", "extreme", "tempo_mismatch", "et_date"]], on="game_id",
                          suffixes=("_u", "_s"))
            te_ = pp[pp["extreme_s"] == 1]
            tn_ = pp[pp["extreme_s"] == 0]
            if len(te_) > 5 and len(tn_) > 5:
                de, dn, diff, lo, hi, pv = boot_dependence_diff(
                    te_["outcome_u"].values, te_["outcome_s"].values,
                    tn_["outcome_u"].values, tn_["outcome_s"].values,
                    te_["game_id"].values, tn_["game_id"].values, B=B, seed=SEED + 9)
                fold_models["NCAAF_F3_Kalshi_diag"] = {"n": int(len(pp)), "n_ext": int(len(te_)), "n_non": int(len(tn_)),
                                                       "delta_extreme": de, "delta_nonextreme": dn, "diff": diff,
                                                       "game_ci95": [lo, hi], "p_game": pv}
    return game, gclose, kalshi, oos_legs, oos_pairs, audit, fold_models


# ---------------------------------------------------------------------------
# H2/H3/candidates and evaluation
# ---------------------------------------------------------------------------
def evaluate_leg_cell(df, name, hypothesis, sport):
    if len(df):
        df = df.replace([np.inf, -np.inf], np.nan).dropna(subset=["outcome", "ask"])
        df = df[pd.to_numeric(df["ask"], errors="coerce").between(0.01, 0.99)]
    if len(df) == 0:
        return {"id": name, "hypothesis": hypothesis, "sport": sport, "n": 0, "p_value": 1.0,
                "note": "empty cell"}, None
    m = roi_metrics(df["outcome"].values, df["ask"].values)
    lo_g, hi_g, p_g = cluster_bootstrap_ratio(df["outcome"].values, df["ask"].values, df["game_id"].values, B=B, seed=SEED)
    lo_d, hi_d, p_d = cluster_bootstrap_ratio(df["outcome"].values, df["ask"].values, df["et_date"].values, B=B, seed=SEED + 1)
    # p-value from game cluster one-sided ROI<=0
    p = p_g if p_g is not None else 1.0
    rec = {"id": name, "hypothesis": hypothesis, "sport": sport, "n": int(len(df)),
           "n_games": int(df["game_id"].nunique()), "n_et_dates": int(df["et_date"].nunique()),
           **m, "game_ci95": [lo_g, hi_g], "date_ci95": [lo_d, hi_d], "p_value": float(p),
           "p_date": float(p_d) if p_d is not None else None}
    return rec, (lo_g, hi_g, p_g, lo_d, hi_d, p_d)


def run():
    ledger = []
    results = {"study": STUDY, "generated_local": "2026-12-30", "research_only": True}
    game, fs, kalshi, f3, legs, pairs, audit_ncaab, fold_models_ncaab, thresholds = run_ncaab()
    results["audit_ncaab"] = audit_ncaab
    results["fold_models_ncaab"] = {k: {kk: vv for kk, vv in v.items() if kk != "model_info"} for k, v in fold_models_ncaab.items()}
    results["fold_model_details_ncaab"] = {k: v["model_info"] for k, v in fold_models_ncaab.items()}

    # ---- H1 primary cells NCAAB fs OOS folds ----
    fs_legs = legs[legs["fold"].isin(["F1_2024-25", "F2_2025-26"])].copy()
    fs_pairs = pairs[pairs["fold"].isin(["F1_2024-25", "F2_2025-26"])].copy()
    # dependence test
    def pair_dep(pd_):
        pe = pd_[pd_["extreme"] == 1]
        pn = pd_[pd_["extreme"] == 0]
        de, dn, diff, lo, hi, p = boot_dependence_diff(
            pe["fav_cover"].values, pe["under_hit"].values, pn["fav_cover"].values, pn["under_hit"].values,
            pe["game_id"].values, pn["game_id"].values, B=B, seed=SEED)
        # date cluster bootstrap for diff
        _, _, _, lo_d, hi_d, p_d = boot_dependence_diff(
            pe["fav_cover"].values, pe["under_hit"].values, pn["fav_cover"].values, pn["under_hit"].values,
            pe["et_date"].values, pn["et_date"].values, B=B, seed=SEED + 2)
        return {"delta_extreme": de, "delta_nonextreme": dn, "diff": diff, "n_ext": int(len(pe)), "n_non": int(len(pn)),
                "game_ci95": [lo, hi], "p_game": p, "date_ci95": [lo_d, hi_d], "p_date": p_d}
    dep = pair_dep(fs_pairs)
    results["H1_NCAAB_dependence_fs_OOS"] = dep
    ledger.append({"id": "H1_NCAAB_dependence_extreme_vs_non", "hypothesis": "H1", "sport": "NCAAB",
                   "n": len(fs_pairs), "metric": dep["diff"], "p_value": dep["p_game"],
                   "ci95_game": dep["game_ci95"], "ci95_date": dep["date_ci95"]})
    # leg cells
    cells = {
        "H1_NCAAB_under_extreme": fs_legs[(fs_legs["leg_type"] == "under_book") & (fs_legs["extreme"] == 1)],
        "H1_NCAAB_under_nonextreme_placebo": fs_legs[(fs_legs["leg_type"] == "under_book") & (fs_legs["extreme"] == 0)],
        "H1_NCAAB_favspread_extreme": fs_legs[(fs_legs["leg_type"] == "fav_spread_book") & (fs_legs["extreme"] == 1)],
        "H1_NCAAB_favspread_nonextreme": fs_legs[(fs_legs["leg_type"] == "fav_spread_book") & (fs_legs["extreme"] == 0)],
        "H1_NCAAB_over_extreme": fs_legs[(fs_legs["leg_type"] == "over_book") & (fs_legs["extreme"] == 1)],
        "H1_NCAAB_over_nonextreme": fs_legs[(fs_legs["leg_type"] == "over_book") & (fs_legs["extreme"] == 0)],
    }
    # model-filtered legs: p_model >= ask + fee
    fs_legs["fee_per_contr"] = fee_ceil(fs_legs["ask"].values)
    mf = fs_legs[fs_legs["p_model"] >= fs_legs["ask"] + fs_legs["fee_per_contr"]]
    cells["H1_NCAAB_model_filtered_all"] = mf
    cells["H1_NCAAB_model_filtered_under"] = mf[mf["leg_type"] == "under_book"]
    for name, dfc in cells.items():
        rec, _ = evaluate_leg_cell(dfc, name, "H1", "NCAAB")
        results[name] = rec
        ledger.append({"id": name, "hypothesis": "H1", "sport": "NCAAB", "n": rec["n"],
                       "metric": rec.get("roi_post_fee"), "p_value": rec["p_value"], "ci95_game": rec.get("game_ci95"),
                       "ci95_date": rec.get("date_ci95")})
    # fold consistency for primary under extreme
    fold_dir = {}
    for f in ["F1_2024-25", "F2_2025-26"]:
        dl = fs_legs[(fs_legs["leg_type"] == "under_book") & (fs_legs["extreme"] == 1) & (fs_legs["fold"] == f)]
        if len(dl):
            fold_dir[f] = {"n": int(len(dl)), "roi": float(roi_metrics(dl["outcome"].values, dl["ask"].values)["roi_post_fee"]),
                           "edge": float(roi_metrics(dl["outcome"].values, dl["ask"].values)["edge_hit_minus_ask"])}
    results["H1_NCAAB_under_extreme_by_fold"] = fold_dir
    # joint calibration Brier/logloss
    jp = fs_pairs.dropna(subset=["outcome_joint", "p_model_joint", "p_market_indep", "p_market_indep_fair"])
    if len(jp):
        y = jp["outcome_joint"].values.astype(float)
        def ll(p, y):
            p = np.clip(p, 1e-6, 1 - 1e-6)
            return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
        results["H1_NCAAB_joint_calibration"] = {
            "n": int(len(jp)),
            "brier_model_joint": float(np.mean((jp["p_model_joint"].values - y) ** 2)),
            "brier_indep_close_product": float(np.mean((jp["p_market_indep"].values - y) ** 2)),
            "brier_indep_fair_product": float(np.mean((jp["p_market_indep_fair"].values - y) ** 2)),
            "logloss_model_joint": ll(jp["p_model_joint"].values, y),
            "logloss_indep_close_product": ll(jp["p_market_indep"].values, y),
            "logloss_indep_fair_product": ll(jp["p_market_indep_fair"].values, y),
            "joint_hit_rate": float(y.mean()),
            "indep_close_mean": float(jp["p_market_indep"].values.mean()),
            "model_joint_mean": float(jp["p_model_joint"].values.mean()),
        }
    # single-leg calibration vs B1 close and Kalshi mid (F3)
    for lt in ["under_book", "fav_spread_book"]:
        d = fs_legs[(fs_legs["leg_type"] == lt)].dropna(subset=["outcome", "p_model", "p_close"])
        if len(d):
            y = d["outcome"].values.astype(float)
            def ll2(p, y):
                p = np.clip(p, 1e-6, 1 - 1e-6)
                return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
            results[f"H1_NCAAB_calibration_{lt}"] = {
                "n": int(len(d)),
                "brier_model": float(np.mean((d["p_model"].values - y) ** 2)),
                "brier_B1_close": float(np.mean((d["p_close"].values - y) ** 2)),
                "logloss_model": ll2(d["p_model"].values, y),
                "logloss_B1_close": ll2(d["p_close"].values, y),
            }
    # F3 Kalshi / quote_time_log OOS cells (fold F3)
    f3_legs = legs[legs["fold"] == "F3_2026-27"].copy()
    f3_legs["fee_per_contr"] = fee_ceil(f3_legs["ask"].values)
    f3_pairs = pairs[pairs["fold"] == "F3_2026-27"].copy()
    if len(f3_pairs):
        pe = f3_pairs[f3_pairs["extreme"] == 1]
        pn = f3_pairs[f3_pairs["extreme"] == 0]
        if len(pe) > 5 and len(pn) > 5:
            de, dn, diff, lo, hi, p = boot_dependence_diff(pe["fav_cover"].values, pe["under_hit"].values,
                                                           pn["fav_cover"].values, pn["under_hit"].values,
                                                           pe["game_id"].values, pn["game_id"].values, B=B, seed=SEED + 3)
            results["H1_NCAAB_F3_dependence"] = {"delta_extreme": de, "delta_nonextreme": dn, "diff": diff,
                                                  "game_ci95": [lo, hi], "p_game": p, "n_ext": int(len(pe)), "n_non": int(len(pn))}
            ledger.append({"id": "H1_NCAAB_F3_dependence", "hypothesis": "H1", "sport": "NCAAB", "n": len(f3_pairs),
                           "metric": diff, "p_value": p, "ci95_game": [lo, hi]})
    f3_cells = {
        "H1_NCAAB_F3_under_extreme": f3_legs[(f3_legs["leg_type"].isin(["under_kalshi_f3", "under_kalshi"])) & (f3_legs["extreme"] == 1)],
        "H1_NCAAB_F3_under_nonextreme": f3_legs[(f3_legs["leg_type"].isin(["under_kalshi_f3", "under_kalshi"])) & (f3_legs["extreme"] == 0)],
        "H1_NCAAB_F3_favspread_extreme": f3_legs[(f3_legs["leg_type"].isin(["fav_spread_kalshi_f3", "fav_spread_kalshi"])) & (f3_legs["extreme"] == 1)],
        "H1_NCAAB_F3_model_filtered": f3_legs[f3_legs["p_model"] >= f3_legs["ask"] + f3_legs["fee_per_contr"]],
    }
    for name, dfc in f3_cells.items():
        rec, _ = evaluate_leg_cell(dfc, name, "H1_F3", "NCAAB")
        results[name] = rec
        ledger.append({"id": name, "hypothesis": "H1_F3", "sport": "NCAAB", "n": rec["n"],
                       "metric": rec.get("roi_post_fee"), "p_value": rec["p_value"], "ci95_game": rec.get("game_ci95"),
                       "ci95_date": rec.get("date_ci95")})
    if len(f3_legs):
        for lt in ["under_kalshi_f3", "fav_spread_kalshi_f3"]:
            d = f3_legs[(f3_legs["leg_type"] == lt)].dropna(subset=["outcome", "p_model", "p_fair_market"])
            if len(d):
                y = d["outcome"].values.astype(float)
                def ll3(p, y):
                    p = np.clip(p, 1e-6, 1 - 1e-6)
                    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
                results[f"H1_NCAAB_F3_calibration_{lt}"] = {
                    "n": int(len(d)),
                    "brier_model": float(np.mean((d["p_model"].values - y) ** 2)),
                    "brier_kalshi_mid": float(np.mean((d["p_fair_market"].values - y) ** 2)),
                    "logloss_model": ll3(d["p_model"].values, y),
                    "logloss_kalshi_mid": ll3(d["p_fair_market"].values, y),
                }

    # ---- H2 ----
    fs_games = fs_pairs.copy()
    # both-team overs from game panel/fs pairs need scores; use fs_pairs + game info from fs? use game df
    g_te = game[(game["season"].isin([2025, 2026])) & game["completed"] & (game["is_holdout"] != 1)].copy()
    # thresholds per fold from training
    def h2_arm(fold_name, train_season_max, test_season):
        tr = game[(game["season"] <= train_season_max) & game["completed"] & (game["is_holdout"] != 1)]
        te = game[(game["season"] == test_season) & game["completed"] & (game["is_holdout"] != 1)].copy()
        med_pace = float(tr["pace_sum"].median()); q75_close = float(tr["prior_close_avg"].quantile(0.75))
        te["high_tempo"] = te["pace_sum"] >= med_pace
        te["close_spread"] = te["home_spread"].abs() <= 3
        te["ot_prone"] = te["prior_close_avg"] >= q75_close
        base = te[te["high_tempo"] & te["close_spread"]].copy()
        home_imp = base["total"] / 2.0 - base["home_spread"] / 2.0
        away_imp = base["total"] / 2.0 + base["home_spread"] / 2.0
        base["home_over"] = (base["home_score"] > home_imp).astype(float)
        base["away_over"] = (base["away_score"] > away_imp).astype(float)
        base["both_over"] = base["home_over"] * base["away_over"]
        base["fold"] = fold_name
        # join to fs over legs for ROI
        fs_over = fs[(fs["season"] == test_season) & (fs["is_holdout"] != 1) & (fs["over_hit"].notna())].copy()
        fs_over = fs_over.merge(base[["game_id", "ot_prone", "fold"]], on="game_id", how="inner")
        fs_over["outcome"] = fs_over["over_hit"]
        fs_over["ask"] = fs_over["over_ask"]
        fs_over["leg_type"] = "over_book"
        fs_over["fold"] = fold_name
        return base, fs_over
    h2_ot = []; h2_non = []; h2_over_legs = []
    for fname, tr_max, tst in [("F1_2024-25", 2024, 2025), ("F2_2025-26", 2025, 2026)]:
        base, fso = h2_arm(fname, tr_max, tst)
        h2_ot.append(base[base["ot_prone"]])
        h2_non.append(base[~base["ot_prone"]])
        h2_over_legs.append(fso[fso["ot_prone"]])
    h2_ot = pd.concat(h2_ot, ignore_index=True) if h2_ot else pd.DataFrame()
    h2_non = pd.concat(h2_non, ignore_index=True) if h2_non else pd.DataFrame()
    if len(h2_ot) > 5 and len(h2_non) > 5:
        de, dn, diff, lo, hi, p = boot_dependence_diff(h2_ot["home_over"].values, h2_ot["away_over"].values,
                                                       h2_non["home_over"].values, h2_non["away_over"].values,
                                                       h2_ot["game_id"].values, h2_non["game_id"].values, B=B, seed=SEED + 4)
        results["H2_both_team_overs_dependence"] = {
            "delta_ot_prone": de, "delta_non_ot": dn, "diff": diff, "game_ci95": [lo, hi], "p_game": p,
            "n_ot": int(len(h2_ot)), "n_non": int(len(h2_non)),
            "both_over_rate_ot": float(h2_ot["both_over"].mean()), "both_over_rate_non": float(h2_non["both_over"].mean()),
        }
        ledger.append({"id": "H2_both_team_overs_ot_prone_vs_not", "hypothesis": "H2", "sport": "NCAAB",
                       "n": int(len(h2_ot) + len(h2_non)), "metric": diff, "p_value": p, "ci95_game": [lo, hi]})
    h2_over_legs = pd.concat(h2_over_legs, ignore_index=True) if h2_over_legs else pd.DataFrame()
    if len(h2_over_legs):
        om = legs[legs["leg_type"] == "over_book"][["game_id", "fold", "p_model"]].drop_duplicates(["game_id", "fold"])
        h2_over_legs = h2_over_legs.drop(columns=[c for c in ["p_model", "p_market"] if c in h2_over_legs.columns])
        h2_over_legs = h2_over_legs.merge(om, on=["game_id", "fold"], how="left")
        h2_over_legs["p_market"] = h2_over_legs["ask"]
        h2_over_legs["p_model"] = pd.to_numeric(h2_over_legs["p_model"], errors="coerce").fillna(h2_over_legs["p_market"])
    rec, _ = evaluate_leg_cell(h2_over_legs, "H2_NCAAB_high_tempo_close_otprone_over", "H2", "NCAAB")
    results["H2_NCAAB_high_tempo_close_otprone_over"] = rec
    ledger.append({"id": "H2_NCAAB_high_tempo_close_otprone_over", "hypothesis": "H2", "sport": "NCAAB",
                   "n": rec["n"], "metric": rec.get("roi_post_fee"), "p_value": rec["p_value"],
                   "ci95_game": rec.get("game_ci95"), "ci95_date": rec.get("date_ci95")})

    # ---- H3 ----
    kn = kalshi[(kalshi["is_holdout"] != 1) & ~kalshi["et_date"].isin(["2026-11-28", "2026-11-29"])].copy() if len(kalshi) else pd.DataFrame()
    if len(kn):
        valid_legs = kn[kn["outcome"].notna()].copy()
        # partner = any valid same-game leg in a different market family (Total or ML) present in panel
        partner_games = set(valid_legs.loc[valid_legs["stat_family"].isin(["Total", "ML"]), "game_id"].dropna().unique())
        sp = valid_legs[valid_legs["stat_family"] == "Spread"].copy()
        sp["has_partner"] = sp["game_id"].isin(partner_games).astype(int)
        # also define partner specifically same-game Total
        total_games = set(valid_legs.loc[valid_legs["stat_family"] == "Total", "game_id"].dropna().unique())
        sp["has_total_partner"] = sp["game_id"].isin(total_games).astype(int)
        results["H3_ncaab_spread_counts"] = {
            "n_spread_valid": int(len(sp)), "isolated": int((sp["has_partner"] == 0).sum()),
            "partnered": int((sp["has_partner"] == 1).sum()),
            "n_dates": int(sp["et_date"].nunique()),
            "by_fold_isolated": sp[sp["has_partner"] == 0].groupby("et_date").size().shape[0],
        }
        rec_p, _ = evaluate_leg_cell(sp[sp["has_partner"] == 1], "H3_NCAAB_spread_partnered", "H3", "NCAAB")
        rec_i, _ = evaluate_leg_cell(sp[sp["has_partner"] == 0], "H3_NCAAB_spread_isolated", "H3", "NCAAB")
        results["H3_NCAAB_spread_partnered"] = rec_p
        results["H3_NCAAB_spread_isolated"] = rec_i
        ledger.append({"id": "H3_NCAAB_spread_partnered", "hypothesis": "H3", "sport": "NCAAB",
                       "n": rec_p["n"], "metric": rec_p.get("roi_post_fee"), "p_value": rec_p["p_value"],
                       "ci95_game": rec_p.get("game_ci95"), "ci95_date": rec_p.get("date_ci95")})
        ledger.append({"id": "H3_NCAAB_spread_isolated", "hypothesis": "H3", "sport": "NCAAB",
                       "n": rec_i["n"], "metric": rec_i.get("roi_post_fee"), "p_value": rec_i["p_value"],
                       "ci95_game": rec_i.get("game_ci95"), "ci95_date": rec_i.get("date_ci95")})
        # difference in edge (hit - ask) and ROI
        if len(sp[sp["has_partner"] == 1]) > 10 and len(sp[sp["has_partner"] == 0]) > 10:
            e_p = sp.loc[sp["has_partner"] == 1, "outcome"].values - sp.loc[sp["has_partner"] == 1, "ask"].values
            e_i = sp.loc[sp["has_partner"] == 0, "outcome"].values - sp.loc[sp["has_partner"] == 0, "ask"].values
            diff_edge = float(np.mean(e_i) - np.mean(e_p))
            val = np.concatenate([e_p, -e_i])
            cl = np.concatenate([sp.loc[sp["has_partner"] == 1, "game_id"].astype(str).values,
                                 sp.loc[sp["has_partner"] == 0, "game_id"].astype(str).values])
            mean_v, lo, hi, p = cluster_bootstrap_stat(val, cl, B=B, seed=SEED + 5, one_sided=False)
            results["H3_NCAAB_isolated_minus_partner_edge"] = {
                "diff_edge": diff_edge, "ci95": [lo, hi], "p_two_sided": p,
                "mean_isolated_edge": float(np.mean(e_i)), "mean_partnered_edge": float(np.mean(e_p)),
            }
            ledger.append({"id": "H3_NCAAB_isolated_minus_partner_edge", "hypothesis": "H3", "sport": "NCAAB",
                           "n": int(len(val)), "metric": diff_edge, "p_value": p, "ci95_game": [lo, hi]})
        # chronological folds by date
        dates = sorted(sp["et_date"].unique())
        if len(dates) >= 3:
            cuts = np.array_split(np.array(dates), 3)
            fold_stats = {}
            for ii, cut in enumerate(cuts):
                dsub = sp[sp["et_date"].isin(list(cut))]
                fold_stats[f"fold{ii+1}"] = {
                    "dates": [str(cut[0]), str(cut[-1])],
                    "n_iso": int((dsub["has_partner"] == 0).sum()), "n_par": int((dsub["has_partner"] == 1).sum()),
                }
            results["H3_ncaab_date_folds"] = fold_stats
    else:
        results["H3_ncaab_spread_counts"] = {"note": "no kalshi NCAAB rows"}

    # ---- NCAAF ----
    game_f, gclose_f, kalshi_f, legs_f_list, pairs_f_list, audit_ncaaf, fold_models_ncaaf = run_ncaaf()
    results["audit_ncaaf"] = audit_ncaaf
    results["fold_models_ncaaf"] = {k: {kk: vv for kk, vv in v.items() if kk != "model_info"} for k, v in fold_models_ncaaf.items()}
    results["fold_model_details_ncaaf"] = {k: v.get("model_info") for k, v in fold_models_ncaaf.items() if "model_info" in v}
    if legs_f_list:
        legs_f = pd.concat(legs_f_list, ignore_index=True)
        pairs_f = pd.concat(pairs_f_list, ignore_index=True) if pairs_f_list else pd.DataFrame()
        results["H1_NCAAF_F1_legs_n"] = int(len(legs_f))
        if len(pairs_f):
            pf_clean = pairs_f.dropna(subset=["fav_cover", "under_hit"])
            pe = pf_clean[pf_clean["extreme"] == 1]
            pn = pf_clean[pf_clean["extreme"] == 0]
            if len(pe) > 5 and len(pn) > 5:
                de, dn, diff, lo, hi, p = boot_dependence_diff(pe["fav_cover"].values, pe["under_hit"].values,
                                                               pn["fav_cover"].values, pn["under_hit"].values,
                                                               pe["game_id"].values, pn["game_id"].values, B=B, seed=SEED + 6)
                results["H1_NCAAF_F1_dependence"] = {"delta_extreme": de, "delta_nonextreme": dn, "diff": diff,
                                                      "game_ci95": [lo, hi], "p_game": p, "n_ext": int(len(pe)), "n_non": int(len(pn))}
                ledger.append({"id": "H1_NCAAF_F1_dependence", "hypothesis": "NCAAF_H1", "sport": "NCAAF",
                               "n": len(pairs_f), "metric": diff, "p_value": p, "ci95_game": [lo, hi]})
        cells_f = {
            "H1_NCAAF_F1_under_extreme": legs_f[(legs_f["leg_type"] == "under_book") & (legs_f["extreme"] == 1)],
            "H1_NCAAF_F1_under_nonextreme": legs_f[(legs_f["leg_type"] == "under_book") & (legs_f["extreme"] == 0)],
            "H1_NCAAF_F1_favspread_extreme": legs_f[(legs_f["leg_type"] == "fav_spread_book") & (legs_f["extreme"] == 1)],
        }
        for name, dfc in cells_f.items():
            rec, _ = evaluate_leg_cell(dfc, name, "NCAAF_H1", "NCAAF")
            results[name] = rec
            ledger.append({"id": name, "hypothesis": "NCAAF_H1", "sport": "NCAAF", "n": rec["n"],
                           "metric": rec.get("roi_post_fee"), "p_value": rec["p_value"], "ci95_game": rec.get("game_ci95"),
                           "ci95_date": rec.get("date_ci95")})
    else:
        results["H1_NCAAF_F1_legs_n"] = 0
    results["NCAAF_verdict_note"] = "INCONCLUSIVE for full multi-season walk-forward: 2025-26 real pricing missing; 2026-27 only single-season Kalshi (joint to schedule 33.5%); F1 2024-25 closing consensus reported separately."

    # ---- Feature discovery candidates ----
    cand_defs = [
        ("cand_rest_diff_abs", "rest_diff_abs", "schedule: prior game dates per team"),
        ("cand_neutral_site", "neutral_site", "schedule: neutral_site"),
        ("cand_conf_game", "conference_competition", "schedule: conference_competition"),
        ("cand_prior_efg_diff", "prior_efg_diff", "ncaab team_box: FGM/FGA/3PM prior"),
        ("cand_prior_tov_rate_diff", "prior_tov_diff", "ncaab team_box: TOV/FGA/FTA/ORB prior"),
        ("cand_prior_orb_rate_diff", "prior_orb_diff", "ncaab team_box: ORB/FGA/FTA prior"),
        ("cand_prior_ftr_diff", "prior_ftr_diff", "ncaab team_box: FTA/FGA prior"),
        ("cand_prior_close_rate_avg", "prior_close_avg", "schedule: prior |margin|<=5 rate"),
        ("cand_prior_strength_diff", "prior_strength_diff", "schedule prior season win pct"),
    ]
    # use fs under legs OOS for candidate tests
    base_legs = fs_legs[fs_legs["leg_type"] == "under_book"].copy()
    base_legs["cand_edge"] = base_legs["outcome"] - base_legs["ask"]
    for cid, col, src in cand_defs:
        if col not in base_legs.columns:
            ledger.append({"id": cid, "hypothesis": "feature_discovery", "sport": "NCAAB", "n": 0,
                           "metric": None, "p_value": 1.0, "note": f"column {col} unavailable; source {src}"})
            continue
        v = pd.to_numeric(base_legs[col], errors="coerce")
        if v.notna().sum() < 50 or v.nunique() < 2:
            ledger.append({"id": cid, "hypothesis": "feature_discovery", "sport": "NCAAB", "n": int(v.notna().sum()),
                           "metric": None, "p_value": 1.0, "note": f"insufficient variance; source {src}"})
            continue
        # fold-specific median split using training games
        high_rows = []
        low_rows = []
        for fname, tr_max, tst in [("F1_2024-25", 2024, 2025), ("F2_2025-26", 2025, 2026)]:
            tr_g = game[(game["season"] <= tr_max) & game["completed"] & (game["is_holdout"] != 1)]
            med = float(pd.to_numeric(tr_g[col], errors="coerce").median()) if col in tr_g.columns else np.nan
            sub = base_legs[base_legs["fold"] == fname].copy()
            vv = pd.to_numeric(sub[col], errors="coerce")
            if vv.nunique() <= 2:
                lv = sorted(vv.dropna().unique().tolist())
                if len(lv) == 2:
                    high_rows.append(sub[vv == lv[-1]])
                    low_rows.append(sub[vv == lv[0]])
            elif np.isfinite(med):
                high_rows.append(sub[vv >= med])
                low_rows.append(sub[vv < med])
        if not high_rows:
            ledger.append({"id": cid, "hypothesis": "feature_discovery", "sport": "NCAAB", "n": 0,
                           "metric": None, "p_value": 1.0, "note": "no split"})
            continue
        hi = pd.concat(high_rows, ignore_index=True)
        lo = pd.concat(low_rows, ignore_index=True)
        n_hi, n_lo = len(hi), len(lo)
        if n_hi < 20 or n_lo < 20:
            ledger.append({"id": cid, "hypothesis": "feature_discovery", "sport": "NCAAB", "n": n_hi + n_lo,
                           "metric": None, "p_value": 1.0, "note": f"small groups {n_hi}/{n_lo}; source {src}"})
            continue
        diff = float(hi["cand_edge"].mean() - lo["cand_edge"].mean())
        _, lci, hci, pval = cluster_bootstrap_diff(hi["cand_edge"].values, hi["game_id"].astype(str).values,
                                                    lo["cand_edge"].values, lo["game_id"].astype(str).values,
                                                    B=1000, seed=SEED + 7)
        rec = {"id": cid, "hypothesis": "feature_discovery", "sport": "NCAAB", "n": n_hi + n_lo,
               "n_high": n_hi, "n_low": n_lo, "metric_diff_edge_high_minus_low": diff,
               "ci95": [lci, hci], "p_value": pval, "source": src}
        results[cid] = rec
        ledger.append({"id": cid, "hypothesis": "feature_discovery", "sport": "NCAAB", "n": n_hi + n_lo,
                       "metric": diff, "p_value": pval, "ci95_game": [lci, hci], "source": src})
    # KenPom candidate untestable
    ledger.append({"id": "cand_kenpom_tempo_mismatch", "hypothesis": "feature_discovery", "sport": "NCAAB",
                   "n": 0, "metric": None, "p_value": 1.0,
                   "source": "kenpom_team_ratings_pit as_of_date/qualifies_for_target_date_ge/adj_tempo; only 4 snapshots 2026-12-26..30, no overlap with priced leg panel (Kalshi 85-95 ends 2026-12-23; quote pre-holdout ends 2026-12-23); INCONCLUSIVE"})
    # NCAAF feature candidates using F1 underlying game? use closing legs? build candidate test with schedule game features joined to F1 leg panel via game_id
    if legs_f_list:
        legs_f = pd.concat(legs_f_list, ignore_index=True)
        uf = legs_f[legs_f["leg_type"] == "under_book"].copy()
        uf = uf.merge(game_f[["game_id", "tempo_mismatch", "rest_diff_abs", "neutral_site", "conference_game",
                              "prior_margin_diff", "prior_strength_diff"]].drop_duplicates("game_id"),
                      on="game_id", how="left", suffixes=("", "_g"))
        uf["cand_edge"] = uf["outcome"] - uf["ask"]
        for cid, col, src in [
            ("cand_ncaaf_ppg_mismatch", "tempo_mismatch", "ncaaf schedule: prior team ppg mismatch"),
            ("cand_ncaaf_rest_diff_abs", "rest_diff_abs", "ncaaf schedule: prior start_date ET rest days"),
            ("cand_ncaaf_neutral_site", "neutral_site", "ncaaf schedule: neutral_site"),
            ("cand_ncaaf_conf_game", "conference_game", "ncaaf schedule: conference_game"),
        ]:
            if col not in uf.columns or uf[col].notna().sum() < 20:
                ledger.append({"id": cid, "hypothesis": "feature_discovery", "sport": "NCAAF", "n": 0,
                               "metric": None, "p_value": 1.0, "note": f"unavailable {col}"})
                continue
            vv = pd.to_numeric(uf[col], errors="coerce")
            if vv.nunique() <= 2:
                lv = sorted(vv.dropna().unique().tolist())
                if len(lv) == 2:
                    hi = uf[vv == lv[-1]]; lo = uf[vv == lv[0]]
                else:
                    hi = uf.iloc[0:0]; lo = uf.iloc[0:0]
            else:
                med = float(vv.median())
                hi = uf[vv >= med]; lo = uf[vv < med]
            if len(hi) < 10 or len(lo) < 10:
                ledger.append({"id": cid, "hypothesis": "feature_discovery", "sport": "NCAAF", "n": len(uf),
                               "metric": None, "p_value": 1.0, "note": "small groups"})
                continue
            diff = float(hi["cand_edge"].mean() - lo["cand_edge"].mean())
            _, lci, hci, pval = cluster_bootstrap_diff(hi["cand_edge"].values, hi["game_id"].astype(str).values,
                                                        lo["cand_edge"].values, lo["game_id"].astype(str).values,
                                                        B=1000, seed=SEED + 8)
            results[cid] = {"id": cid, "sport": "NCAAF", "n": int(len(uf)), "metric_diff_edge": diff,
                            "ci95": [lci, hci], "p_value": pval, "source": src}
            ledger.append({"id": cid, "hypothesis": "feature_discovery", "sport": "NCAAF",
                           "n": int(len(uf)), "metric": diff, "p_value": pval, "ci95_game": [lci, hci], "source": src})

    # ---- multiplicity correction ----
    pvals = [r.get("p_value") for r in ledger]
    holm, bh = holm_bh(pvals)
    for r, h, q in zip(ledger, holm, bh):
        r["holm_adj_p"] = float(h)
        r["bh_q"] = float(q)
    results["multiplicity_ledger"] = ledger
    results["multiplicity_summary"] = {
        "n_tests": len(ledger),
        "n_bh_q_le_05": int(np.sum(bh <= 0.05)),
        "n_holm_le_05": int(np.sum(holm <= 0.05)),
    }

    # ---- assemble full OOS preds CSV ----
    all_legs = legs.copy()
    if legs_f_list:
        lf = pd.concat(legs_f_list, ignore_index=True)
        if lf.columns.duplicated().any():
            lf = lf.loc[:, ~lf.columns.duplicated()]
        all_cols = list(all_legs.columns)
        extra_cols = [c for c in lf.columns if c not in all_cols]
        for c in extra_cols:
            all_legs[c] = np.nan
        for c in all_cols:
            if c not in lf.columns:
                lf[c] = np.nan
        all_cols = list(all_legs.columns)
        all_legs = pd.concat([all_legs[all_cols], lf[all_cols]], ignore_index=True)
    preds_path = OUT / "fbq994_corr_ncaab_ncaaf_nonnested_game_pace_preds.csv"
    # required columns: p_model, p_market, ask, outcome, et_date, game_id, fold
    all_legs_out = all_legs.copy()
    all_legs_out.to_csv(preds_path, index=False)
    results["preds_rows"] = int(len(all_legs_out))
    log(f"wrote preds {preds_path} rows={len(all_legs_out)}")

    results["H1_NCAAB_under_extreme_n"] = int(len(cells["H1_NCAAB_under_extreme"]))
    results["H1_NCAAB_under_extreme_bets_over_15_dates"] = bool(
        cells["H1_NCAAB_under_extreme"]["et_date"].nunique() >= 15 if len(cells["H1_NCAAB_under_extreme"]) else False)
    # placeholders for frozen evaluator outputs (filled by run_all.sh / driver)
    (WORK / "ncaab_results_part1.json").write_text(json.dumps(results, indent=2, default=str))
    all_legs_out.to_parquet(WORK / "oos_legs_working.parquet", index=False) if False else None
    # compact dependency matrices for driver variants
    cells_to_save = {
        "H1_NCAAB_under_extreme": cells["H1_NCAAB_under_extreme"],
        "H1_NCAAB_under_nonextreme_placebo": cells["H1_NCAAB_under_nonextreme_placebo"],
        "H1_NCAAB_favspread_extreme": cells["H1_NCAAB_favspread_extreme"],
        "H1_NCAAB_model_filtered_all": cells["H1_NCAAB_model_filtered_all"],
        "H2_NCAAB_high_tempo_close_otprone_over": h2_over_legs,
        "H3_NCAAB_spread_partnered": kn[(kn["stat_family"] == "Spread") & (kn["game_id"].isin(
            set(kn.loc[kn["stat_family"].isin(["Total", "ML"]), "game_id"].dropna().unique())))].copy() if len(kn) else pd.DataFrame(),
        "H3_NCAAB_spread_isolated": kn[(kn["stat_family"] == "Spread") & (~kn["game_id"].isin(
            set(kn.loc[kn["stat_family"].isin(["Total", "ML"]), "game_id"].dropna().unique())))].copy() if len(kn) else pd.DataFrame(),
    }
    # map H3 legs to canonical columns for frozen eval
    for kk in ["H3_NCAAB_spread_partnered", "H3_NCAAB_spread_isolated"]:
        d = cells_to_save[kk]
        if len(d):
            d = d.copy()
            d["p_model"] = d["ask"]  # frozen evaluator needs p_model; use ask as placeholder, not an edge claim
            d["p_market"] = d["ask"]
            d["outcome"] = pd.to_numeric(d["outcome"], errors="coerce")
            d["et_date"] = d["et_date"].astype(str)
            d["fold"] = "H3"
            cells_to_save[kk] = d
    # save variant frames as small csvs for frozen evaluator
    vdir = WORK / "eval_variants"
    vdir.mkdir(exist_ok=True)
    for kk, d in cells_to_save.items():
        if d is None or len(d) == 0:
            continue
        cols_req = [c for c in ["p_model", "p_market", "ask", "outcome", "et_date", "game_id", "fold"] if c in d.columns]
        d[cols_req].to_csv(vdir / f"{kk}.csv", index=False)
    # save compact JSON
    (OUT / "fbq994_corr_ncaab_ncaaf_nonnested_game_pace.json").write_text(json.dumps(results, indent=2, default=str))
    log("wrote results JSON; done part1")
    return results


if __name__ == "__main__":
    res = run()
    print(json.dumps({
        "audit_ncaab": res.get("audit_ncaab"),
        "audit_ncaaf": res.get("audit_ncaaf"),
        "H1_dep": res.get("H1_NCAAB_dependence_fs_OOS"),
        "H1_under_extreme": {k: v for k, v in res.get("H1_NCAAB_under_extreme", {}).items() if k in ("n", "roi_post_fee", "game_ci95", "date_ci95", "p_value")},
        "H1_under_non": {k: v for k, v in res.get("H1_NCAAB_under_nonextreme_placebo", {}).items() if k in ("n", "roi_post_fee", "game_ci95", "date_ci95", "p_value")},
        "mult": res.get("multiplicity_summary"),
    }, indent=2, default=str))
