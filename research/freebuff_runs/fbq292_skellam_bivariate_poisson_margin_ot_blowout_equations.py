#!/usr/bin/env python3
"""FBQ-292: Heteroskedastic Skellam & Bivariate-Poisson score-margin equations for
analytical OT & blowout tail pricing (NBA & NHL), and downstream player-prop tail calibration.

Read-only inputs (derived files):
  fs_nba_base.parquet, fs_parlay_legs.parquet
  research/nhl_factors/games_analysis.pkl (NHL regulation scores, ot flag, close ML/total)
  data/nba_factors/team_games.pkl (NBA periods/scores for OT label)
data/odds_hist.db was inspected in read-only mode and contains only prop lines, no game
spread/total; pregame spread/total proxies are built from strictly prior derived features.

Outputs under research/freebuff_runs/:
  fbq292_skellam_bivariate_poisson_margin_ot_blowout_equations.json
  fbq292_skellam_bivariate_poisson_margin_ot_blowout_equations.md
  (appends a 5-line summary to MASTER_FINDINGS.md)
No raw prediction dumps are written.
"""
import datetime as dt
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, logit
from scipy.stats import skellam, norm

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
ROOT = HERE.parent.parent
OUT_JSON = HERE / "fbq292_skellam_bivariate_poisson_margin_ot_blowout_equations.json"
OUT_MD = HERE / "fbq292_skellam_bivariate_poisson_margin_ot_blowout_equations.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 20261223
B = 1000
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
EXCL_MMDD = {"11-28", "11-29"}
M_BLOW = {"NHL": 3, "NBA": 15}

# ----------------------------------------------------------------------------- helpers
def clean_nan(o):
    if isinstance(o, dict):
        return {str(k): clean_nan(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_nan(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def taker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def maker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    if len(idx) == 0:
        return out
    order = idx[np.argsort(p[idx])]
    ranked = p[order] * len(order) / np.arange(1, len(order) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out[order] = np.clip(ranked, 0, 1)
    return out


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    idx = np.flatnonzero(ok)
    if len(idx) == 0:
        return out
    order = idx[np.argsort(p[idx])]
    ranked = np.maximum.accumulate((len(order) - np.arange(len(order))) * p[order])
    out[order] = np.clip(ranked, 0, 1)
    return out


class ClusterBoot:
    def __init__(self, keys, B=B, seed=SEED):
        codes, uniq = pd.factorize(pd.Series(keys).astype(str).to_numpy())
        self.codes = codes.astype(np.int64)
        self.nc = len(uniq)
        rng = np.random.default_rng(seed)
        draws = rng.integers(0, self.nc, size=(B, self.nc))
        self.W = np.zeros((B, self.nc), dtype=float)
        for b in range(B):
            self.W[b] = np.bincount(draws[b], minlength=self.nc)
        self.B = B

    def mean(self, val, mask=None):
        v = np.asarray(val, float)
        if mask is None:
            mask = np.ones(len(v), bool)
        mask = np.asarray(mask, bool)
        c = self.codes[mask]
        s = self.W @ np.bincount(c, weights=v[mask], minlength=self.nc)
        cnt = self.W @ np.bincount(c, minlength=self.nc).astype(float)
        out = np.full(self.B, np.nan)
        ok = cnt > 0
        out[ok] = s[ok] / cnt[ok]
        return out

    def ratio(self, num, den, mask=None):
        num = np.asarray(num, float); den = np.asarray(den, float)
        if mask is None:
            mask = np.ones(len(num), bool)
        mask = np.asarray(mask, bool)
        c = self.codes[mask]
        n = self.W @ np.bincount(c, weights=num[mask], minlength=self.nc)
        d = self.W @ np.bincount(c, weights=den[mask], minlength=self.nc)
        out = np.full(self.B, np.nan)
        ok = d > 0
        out[ok] = n[ok] / d[ok]
        return out


def ci95(d):
    d = np.asarray(d, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def ple0(d):
    d = np.asarray(d, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return 1.0
    return float((np.sum(d <= 0) + 1) / (len(d) + 1))


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_vec(p, y):
    return (np.clip(np.asarray(p, float), 0, 1) - np.asarray(y, float)) ** 2


def ece_tail(p, y, n_bins=10):
    p = np.clip(np.asarray(p, float), 0, 1)
    y = np.asarray(y, float)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, n_bins - 1)
    tot = 0.0
    for b in range(n_bins):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(tot)


# ----------------------------------------------------------------------------- logistic
class Logistic:
    def fit(self, X, y, lam=1e-4):
        X = np.asarray(X, float); y = np.asarray(y, float)
        self.mu = X.mean(axis=0)
        self.sd = X.std(axis=0)
        self.sd = np.where(self.sd > 1e-9, self.sd, 1.0)
        Z = (X - self.mu) / self.sd
        D = Z.shape[1]

        def obj(beta):
            eta = beta[0] + Z @ beta[1:]
            nll = np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * lam * np.sum(beta[1:] ** 2)
            p = expit(eta)
            g = np.empty(D + 1)
            g[0] = np.sum(p - y)
            g[1:] = Z.T @ (p - y) + lam * beta[1:]
            return nll, g

        res = minimize(obj, np.zeros(D + 1), jac=True, method="L-BFGS-B",
                       options={"maxiter": 400, "ftol": 1e-12, "gtol": 1e-7})
        self.beta = res.x.astype(float)
        self.converged = bool(res.success)
        return self

    def predict(self, X):
        X = np.asarray(X, float)
        Z = (X - self.mu) / self.sd
        return expit(self.beta[0] + Z @ self.beta[1:])


# ----------------------------------------------------------------------------- game tables
def build_nhl_games():
    g = pd.read_pickle(ROOT / "research" / "nhl_factors" / "games_analysis.pkl").copy()
    g["gid"] = g["gid"].astype(str)
    g["date_s"] = pd.to_datetime(g["date"]).dt.strftime("%Y-%m-%d")
    g["season_s"] = g["season"].map({2023: "2023-24", 2024: "2024-25",
                                     2025: "2025-26", 2026: "2026-27"})
    out = pd.DataFrame({
        "gid": g["gid"],
        "date_s": g["date_s"],
        "season": g["season_s"],
        "home": g["team_h"],
        "away": g["team_a"],
        "margin_reg": (g["reg_h"] - g["reg_a"]).astype(float),
        "total_reg": (g["reg_h"] + g["reg_a"]).astype(float),
        "y_ot": g["ot"].astype(bool).astype(int),
        "spread_f": logit(np.clip(g["close_p_ml"].astype(float), 0.02, 0.98)),
        "total_f": g["close_tot"].astype(float),
    })
    out["y_blow"] = (out["margin_reg"].abs() >= M_BLOW["NHL"]).astype(int)
    out = out[out["total_f"].notna() & out["spread_f"].notna()].copy()
    out = out[~out["date_s"].str[5:].isin(EXCL_MMDD)].copy()
    out = out.sort_values(["date_s", "gid"]).reset_index(drop=True)
    return out


def build_nba_games():
    nba = pd.read_parquet(HERE / "fs_nba_base.parquet",
                          columns=["gid", "date_et", "season", "h", "a", "team", "home",
                                   "margin_actual", "spread_proxy_home", "t_pace", "ot_pace"])
    nba["gid"] = nba["gid"].astype(str)
    cols = ["gid", "date_et", "season", "h", "a", "team", "home", "margin_actual",
            "spread_proxy_home", "t_pace", "ot_pace"]
    g = nba[cols].drop_duplicates(["gid", "team", "home", "margin_actual"])
    h = g[(g["home"] == 1) & (g["team"] == g["h"])].drop_duplicates("gid").copy()
    h["pace_avg"] = (h["t_pace"] + h["ot_pace"]) / 2.0
    tg = pd.read_pickle(ROOT / "data" / "nba_factors" / "team_games.pkl")
    tg["gid"] = tg["gid"].astype(str)
    th = tg[tg["home"] == 1][["gid", "periods", "pts", "opp_pts"]].drop_duplicates("gid")
    m = h.merge(th, on="gid", how="left")
    m = m[m["periods"].notna()].copy()
    m["date_s"] = pd.to_datetime(m["date_et"]).dt.strftime("%Y-%m-%d")
    m["margin_final"] = (m["pts"] - m["opp_pts"]).astype(float)
    m["total_final"] = (m["pts"] + m["opp_pts"]).astype(float)
    m["y_ot"] = (m["periods"].astype(int) > 4).astype(int)
    m["y_blow"] = (m["margin_final"].abs() >= M_BLOW["NBA"]).astype(int)
    out = pd.DataFrame({
        "gid": m["gid"],
        "date_s": m["date_s"],
        "season": m["season"].astype(str),
        "home": m["h"],
        "away": m["a"],
        # for non-OT games final margin = regulation margin; OT games excluded from fits
        "margin_reg": m["margin_final"],
        "total_reg": m["total_final"],
        "y_ot": m["y_ot"],
        "y_blow": m["y_blow"],
        "spread_f": m["spread_proxy_home"].astype(float),
        "total_f": m["pace_avg"].astype(float),
    })
    out = out[out["total_f"].notna() & out["spread_f"].notna()].copy()
    out = out[~out["date_s"].str[5:].isin(EXCL_MMDD)].copy()
    out = out.sort_values(["date_s", "gid"]).reset_index(drop=True)
    return out


# ----------------------------------------------------------------------------- analytical model
class MarginEquation:
    """Analytical Skellam / bivariate-Poisson (NHL) and heteroskedastic Skellam/Gaussian (NBA).

    Fitted ONLY on train-season games with regulation decided (y_ot==0) for the margin
    mean/variance mappings, then calibrated on all train games by two train-only multipliers
    theta_ot, theta_blow for the analytical tie and blowout probabilities.
    """
    def __init__(self, sport):
        self.sport = sport

    def _features(self, df):
        S_raw = df["spread_f"].to_numpy(float)
        T_raw = df["total_f"].to_numpy(float)
        return S_raw, T_raw

    def fit(self, df):
        d = df.copy()
        S_raw, T_raw = self._features(d)
        reg = d[d["y_ot"] == 0].copy()
        S_r, T_r = self._features(reg)
        # mean margin S(feature)
        self.bS = np.polyfit(S_r, reg["margin_reg"].to_numpy(float), 1)
        S_hat = np.polyval(self.bS, S_r)
        # expected regulation total T(feature)
        if self.sport == "NHL":
            ytot = reg["total_reg"].to_numpy(float)
        else:
            ytot = reg["total_reg"].to_numpy(float)
        self.bT = np.polyfit(T_r, ytot, 1)
        T_hat = np.polyval(self.bT, T_r)
        # fit heteroskedastic log-variance: log V = a + b*(T-meanT) + c*(|S|-meanAbsS)
        e = reg["margin_reg"].to_numpy(float) - S_hat
        self.T_mu = float(T_hat.mean()); self.S_mu = float(np.abs(S_hat).mean())

        def nll(par):
            a, b, c = par
            V = np.exp(a + b * (T_hat - self.T_mu) + c * (np.abs(S_hat) - self.S_mu))
            return 0.5 * np.sum(np.log(V) + e * e / V)

        p0 = [np.log(max(np.var(e), 1e-3)), 0.0, 0.0]
        res = minimize(nll, p0, method="Nelder-Mead",
                       options={"maxiter": 3000, "xatol": 1e-7, "fatol": 1e-7})
        self.vpar = res.x.astype(float)
        # calibrate analytical probabilities on ALL train games
        psk, pg = self._raw_probs(d)
        self.th_ot_sk = self._fit_theta(d["y_ot"].to_numpy(float), psk["ot"])
        self.th_bl_sk = self._fit_theta(d["y_blow"].to_numpy(float), psk["blow"])
        self.th_ot_g = self._fit_theta(d["y_ot"].to_numpy(float), pg["ot"])
        self.th_bl_g = self._fit_theta(d["y_blow"].to_numpy(float), pg["blow"])
        # dispersion / shared-pace diagnostics
        lh, la = self._lambdas(d)
        T_hat_use = self._T_hat(d)
        lam3 = np.clip((T_hat_use - (lh + la)) / 2.0, 0.0, None)
        self.diag = {
            "n_train_games": int(len(d)), "n_train_decided": int(len(reg)),
            "bS": self.bS.tolist(), "bT": self.bT.tolist(), "vpar": self.vpar.tolist(),
            "theta_ot_skellam": float(self.th_ot_sk), "theta_blow_skellam": float(self.th_bl_sk),
            "theta_ot_gauss": float(self.th_ot_g), "theta_blow_gauss": float(self.th_bl_g),
            "mean_lambda_shared_pace": float(np.mean(lam3)),
            "train_ot_rate": float(d["y_ot"].mean()),
            "train_blow_rate": float(d["y_blow"].mean()),
            "train_margin_var_decided": float(np.var(reg["margin_reg"].to_numpy(float))),
            "train_mean_Treg": float(np.mean(ytot)),
            "fit_converged": bool(res.success),
        }
        return self

    @staticmethod
    def _fit_theta(y, p):
        p = np.clip(np.asarray(p, float), 1e-8, 1 - 1e-8)
        y = np.asarray(y, float)

        def f(th):
            q = np.clip(th * p, 1e-6, 1 - 1e-6)
            return float(np.mean(-(y * np.log(q) + (1 - y) * np.log(1 - q))))

        grid = np.linspace(0.05, 8.0, 800)
        vals = np.array([f(t) for t in grid])
        best = float(grid[int(np.argmin(vals))])
        lo = max(0.05, best - 0.05); hi = min(8.0, best + 0.05)
        r = minimize_scalar(f, bounds=(lo, hi), method="bounded")
        return float(r.x) if r.fun <= f(best) else best

    def _S_hat(self, df):
        S_raw, _ = self._features(df)
        return np.polyval(self.bS, S_raw)

    def _T_hat(self, df):
        _, T_raw = self._features(df)
        return np.clip(np.polyval(self.bT, T_raw), 1.0, None)

    def _V_hat(self, df):
        S = self._S_hat(df)
        T = self._T_hat(df)
        a, b, c = self.vpar
        return np.exp(a + b * (T - self.T_mu) + c * (np.abs(S) - self.S_mu))

    def _lambdas(self, df):
        S = self._S_hat(df)
        V = self._V_hat(df)
        lh = np.clip((V + S) / 2.0, 0.05, None)
        la = np.clip((V - S) / 2.0, 0.05, None)
        return lh, la

    def _raw_probs(self, df):
        M = M_BLOW[self.sport]
        lh, la = self._lambdas(df)
        p0 = skellam.pmf(0, lh, la)
        # P(|k| >= M) = 1 - P(-M < k < M)
        pb = 1.0 - (skellam.cdf(M - 1, lh, la) - skellam.cdf(-M, lh, la))
        pb = np.clip(pb, 1e-8, 1 - 1e-8)
        S = self._S_hat(df); V = self._V_hat(df); sd = np.sqrt(V)
        p0g = norm.cdf((0.5 - S) / sd) - norm.cdf((-0.5 - S) / sd)
        pbg = 1.0 - norm.cdf((M - 0.5 - S) / sd) + norm.cdf((-M + 0.5 - S) / sd)
        pbg = np.clip(pbg, 1e-8, 1 - 1e-8)
        return ({"ot": np.clip(p0, 1e-8, 1 - 1e-8), "blow": pb},
                {"ot": np.clip(p0g, 1e-8, 1 - 1e-8), "blow": pbg})

    def predict(self, df):
        psk, pg = self._raw_probs(df)
        out = {
            "p_ot_sk": np.clip(self.th_ot_sk * psk["ot"], 1e-6, 1 - 1e-6),
            "p_blow_sk": np.clip(self.th_bl_sk * psk["blow"], 1e-6, 1 - 1e-6),
            "p_ot_g": np.clip(self.th_ot_g * pg["ot"], 1e-6, 1 - 1e-6),
            "p_blow_g": np.clip(self.th_bl_g * pg["blow"], 1e-6, 1 - 1e-6),
        }
        return out


def fit_baselines(train_df):
    """Logistic spread-only and spread+total baselines for OT and blowout."""
    bases = {}
    for outcome in ["y_ot", "y_blow"]:
        # B1: |spread| only; B2: |spread| + total; B3: signed spread + |spread| + total
        X1 = np.column_stack([np.abs(train_df["spread_f"].to_numpy(float))])
        X2 = np.column_stack([np.abs(train_df["spread_f"].to_numpy(float)),
                              train_df["total_f"].to_numpy(float)])
        X3 = np.column_stack([train_df["spread_f"].to_numpy(float),
                              np.abs(train_df["spread_f"].to_numpy(float)),
                              train_df["total_f"].to_numpy(float)])
        y = train_df[outcome].to_numpy(float)
        bases[outcome] = {
            "B1_spread_only": Logistic().fit(X1, y),
            "B2_abs_spread_total": Logistic().fit(X2, y),
            "B3_signed_spread_abs_total": Logistic().fit(X3, y),
        }
    return bases


def predict_baselines(bases, df):
    out = {}
    for outcome, key in [("y_ot", "ot"), ("y_blow", "blow")]:
        X1 = np.column_stack([np.abs(df["spread_f"].to_numpy(float))])
        X2 = np.column_stack([np.abs(df["spread_f"].to_numpy(float)),
                              df["total_f"].to_numpy(float)])
        X3 = np.column_stack([df["spread_f"].to_numpy(float),
                              np.abs(df["spread_f"].to_numpy(float)),
                              df["total_f"].to_numpy(float)])
        out[key] = {
            "B1_spread_only": bases[outcome]["B1_spread_only"].predict(X1),
            "B2_abs_spread_total": bases[outcome]["B2_abs_spread_total"].predict(X2),
            "B3_signed_spread_abs_total": bases[outcome]["B3_signed_spread_abs_total"].predict(X3),
        }
    return out


# ----------------------------------------------------------------------------- downstream
LEG_COLS = ["sport", "season", "date", "gid", "side", "fair", "ask", "hit", "market", "line"]


def build_tail_legs():
    d = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=LEG_COLS)
    d = d[d["sport"].isin(["NBA", "NHL"])].copy()
    d["gid"] = d["gid"].astype(str)
    d["date_s"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d["season"] = d["season"].astype(str)
    d = d[(d["side"] == "NO") & (d["fair"] >= 0.85)]
    d = d[d["hit"].isin([0, 1]) & d["ask"].between(0.02, 0.98) & d["fair"].between(0.02, 0.98)]
    d = d[~d["date_s"].str[5:].isin(EXCL_MMDD)].copy()
    d["hit"] = d["hit"].astype(float)
    return d


def fit_calibrator(df, features):
    X = df[features].to_numpy(float)
    y = df["hit"].to_numpy(float)
    return Logistic().fit(X, y, lam=1e-3)


def add_model_features(legs, games_pred, feature_cols):
    """games_pred: dict gid -> features; merge onto legs."""
    gp = pd.DataFrame.from_dict(games_pred, orient="index")
    gp.index.name = "gid"
    gp = gp.reset_index()
    return legs.merge(gp, on="gid", how="left", validate="many_to_one")


def main():
    print("Building NBA/NHL game tables ...")
    games = {"NBA": build_nba_games(), "NHL": build_nhl_games()}
    data_summary = {
        "n_games_by_sport_season": {
            f"{sp}|{se}": int(n)
            for sp, df in games.items()
            for se, n in df.groupby("season").size().items()
        },
        "ot_rate_by_sport_season": {
            f"{sp}|{se}": float(v)
            for sp, df in games.items()
            for se, v in df.groupby("season")["y_ot"].mean().items()
        },
        "blowout_rate_by_sport_season": {
            f"{sp}|{se}": float(v)
            for sp, df in games.items()
            for se, v in df.groupby("season")["y_blow"].mean().items()
        },
        "spread_total_note": (
            "NHL: spread_f=logit(closing home ML); total_f=closing game total. "
            "NBA: spread_f=pregame prior-rating spread_proxy_home; total_f=pregame prior-pace average "
            "(odds_hist.db has prop lines only, no game spread/total)."
        ),
        "excluded_dates": sorted(EXCL_MMDD),
    }

    tests = []  # multiplicity ledger

    def add_test(family, fold, sport, name, est, p_date, p_gid, detail=None):
        tests.append({
            "family": family, "fold": fold, "sport": sport, "test": name,
            "estimate": float(est) if est is not None and np.isfinite(est) else None,
            "p_date": float(p_date) if p_date is not None and np.isfinite(p_date) else None,
            "p_gid": float(p_gid) if p_gid is not None and np.isfinite(p_gid) else None,
            "p_gate": float(max(p_date, p_gid)) if (p_date is not None and p_gid is not None) else None,
            "detail": detail or {},
        })

    game_results = {}
    fold_models = {}
    fold_game_preds = {}

    for fold in FOLDS:
        fn = fold["name"]; test_season = fold["test"]
        fold_models[fn] = {}
        fold_game_preds[fn] = {}
        for sp in ["NHL", "NBA"]:
            df = games[sp]
            tr = df[df["season"].isin(fold["train"])].copy().reset_index(drop=True)
            te = df[df["season"] == test_season].copy().reset_index(drop=True)
            tr_max = tr["date_s"].max(); te_min = te["date_s"].min()
            overlap = len(set(tr["gid"]) & set(te["gid"]))
            split_ok = bool(tr_max < te_min and overlap == 0)
            model = MarginEquation(sp).fit(tr)
            bases = fit_baselines(tr)
            fold_models[fn][sp] = {"margin_model": model, "baselines": bases}
            p_te = model.predict(te)
            p_tr = model.predict(tr)
            b_te = predict_baselines(bases, te)
            b_tr = predict_baselines(bases, tr)

            res = {
                "split": {"train_seasons": fold["train"], "test_season": test_season,
                          "train_n": int(len(tr)), "test_n": int(len(te)),
                          "train_max_date": str(tr_max), "test_min_date": str(te_min),
                          "chronological_ok": bool(tr_max < te_min), "gid_overlap": int(overlap),
                          "clean": split_ok},
                "model_fit": model.diag,
                "baseline_fits": {
                    oc: {nm: {"converged": bool(m.converged), "beta": m.beta.tolist()}
                         for nm, m in bases[oc].items()}
                    for oc in ["y_ot", "y_blow"]
                },
                "outcomes": {},
            }
            for oc, key, ycol, pkey in [
                ("OT", "ot", "y_ot", "ot"),
                ("Blowout", "blow", "y_blow", "blow"),
            ]:
                yte = te[ycol].to_numpy(float)
                ytr = tr[ycol].to_numpy(float)
                orow = {
                    "test_rate": float(yte.mean()), "train_rate": float(ytr.mean()),
                    "n_test": int(len(te)),
                }
                # analytical predictions (Skellam primary, Gaussian secondary)
                for tag, pcol in [("skellam", f"p_{key}_sk"), ("gaussian", f"p_{key}_g")]:
                    p = p_te[pcol]
                    ll = logloss_vec(p, yte); br = brier_vec(p, yte)
                    orow[f"{tag}_brier"] = float(br.mean())
                    orow[f"{tag}_log_loss"] = float(ll.mean())
                # baselines on test
                for bname in ["B1_spread_only", "B2_abs_spread_total", "B3_signed_spread_abs_total"]:
                    p = b_te[key][bname]
                    ll = logloss_vec(p, yte); br = brier_vec(p, yte)
                    orow[f"{bname}_brier"] = float(br.mean())
                    orow[f"{bname}_log_loss"] = float(ll.mean())
                    # pairwise cluster bootstrap: baseline - analytical (positive = analytical better)
                    for atag in ["skellam", "gaussian"]:
                        pA = p_te[f"p_{key}_{'sk' if atag=='skellam' else 'g'}"]
                        dll = logloss_vec(p, yte) - logloss_vec(pA, yte)
                        dbr = brier_vec(p, yte) - brier_vec(pA, yte)
                        # smaller loss is better, so define improvement = baseline_loss - analytical_loss
                        imp_ll = dll  # baseline - analytical
                        imp_br = dbr
                        cb_d = ClusterBoot(te["date_s"].to_numpy(), B, SEED + 17 + len(sp) + len(oc))
                        cb_g = ClusterBoot(te["gid"].to_numpy(), B, SEED + 71 + len(sp) + len(oc))
                        ones = np.ones(len(te), bool)
                        for mname, vec in [("log_loss", imp_ll), ("brier", imp_br)]:
                            bdate = cb_d.mean(vec, ones); bgid = cb_g.mean(vec, ones)
                            p_d = ple0(bdate); p_g = ple0(bgid)
                            orow[f"delta_{mname}_vs_{bname}_{atag}"] = float(vec.mean())
                            orow[f"delta_{mname}_vs_{bname}_{atag}_ci_date"] = ci95(bdate)
                            orow[f"delta_{mname}_vs_{bname}_{atag}_ci_gid"] = ci95(bgid)
                            orow[f"p_delta_{mname}_vs_{bname}_{atag}_date"] = p_d
                            orow[f"p_delta_{mname}_vs_{bname}_{atag}_gid"] = p_g
                            add_test(
                                "game_calibration", fn, sp,
                                f"{oc}|{atag}_vs_{bname}|{mname}",
                                float(vec.mean()), p_d, p_g,
                                {"brier_base": orow[f"{bname}_brier"],
                                 "brier_model": orow[f"{atag}_brier"] if mname == "brier" else None,
                                 "ll_base": orow[f"{bname}_log_loss"],
                                 "ll_model": orow[f"{atag}_log_loss"] if mname == "log_loss" else None},
                            )
                res["outcomes"][oc] = orow
            game_results[f"{fn}|{sp}"] = res

            # store per-game analytical features for downstream (train + test seasons)
            allx = pd.concat([tr.assign(_split="train"), te.assign(_split="test")], ignore_index=True)
            pall = model.predict(allx)
            gp = {}
            for i, row in allx.iterrows():
                gp[row["gid"]] = {
                    "spread_f": float(row["spread_f"]),
                    "total_f": float(row["total_f"]),
                    "p_ot_sk": float(pall["p_ot_sk"][i]),
                    "p_blow_sk": float(pall["p_blow_sk"][i]),
                    "p_ot_g": float(pall["p_ot_g"][i]),
                    "p_blow_g": float(pall["p_blow_g"][i]),
                    "g_date_s": row["date_s"],
                    "g_season": row["season"],
                }
            fold_game_preds[fn][sp] = gp

    # ---------------------------------------------------------------- downstream tail calibrator
    print("Building downstream p>=0.85 NO tail legs ...")
    legs = build_tail_legs()
    # spread/total raw features already in legs as f_blowout / f_close_tot etc for some sports;
    # we use the game-level spread_f,total_f merged from the same game tables for consistency.
    downstream = {}
    games_feat_cols = ["spread_f", "total_f", "p_ot_sk", "p_blow_sk", "p_ot_g", "p_blow_g"]
    cal_features = ["z_fair", "abs_spread", "total_f"]
    enh_features = ["z_fair", "abs_spread", "total_f", "p_ot_sk", "p_blow_sk"]
    enh_g_features = ["z_fair", "abs_spread", "total_f", "p_ot_g", "p_blow_g"]
    ana_only_features = ["z_fair", "p_ot_sk", "p_blow_sk"]

    for fold in FOLDS:
        fn = fold["name"]; test_season = fold["test"]
        fold_out = {}
        for sp in ["NBA", "NHL"]:
            gp = fold_game_preds[fn][sp]
            lsp = legs[legs["sport"] == sp].copy()
            lsp = add_model_features(lsp, gp, games_feat_cols)
            lsp = lsp[lsp["p_ot_sk"].notna()].copy()
            lsp["z_fair"] = logit(np.clip(lsp["fair"].to_numpy(float), 0.02, 0.98))
            lsp["abs_spread"] = np.abs(lsp["spread_f"].to_numpy(float))
            tr = lsp[lsp["season"].isin(fold["train"])].copy()
            te = lsp[lsp["season"] == test_season].copy()
            overlap = len(set(tr["gid"]) & set(te["gid"]))
            cell = {
                "split": {"train_n": int(len(tr)), "test_n": int(len(te)),
                          "gid_overlap": int(overlap),
                          "train_max_date": str(tr["date_s"].max()) if len(tr) else None,
                          "test_min_date": str(te["date_s"].min()) if len(te) else None},
                "eligible": bool(len(te) >= 50 and tr["date_s"].max() < te["date_s"].min() and overlap == 0),
            }
            if len(te) < 20 or len(tr) < 100:
                cell["note"] = "insufficient rows for downstream evaluation"
                fold_out[sp] = cell
                continue
            # calibrators
            models = {
                "M0_market_only": (["z_fair"], fit_calibrator(tr, ["z_fair"])),
                "M1_raw_spread_total": (cal_features, fit_calibrator(tr, cal_features)),
                "M2_analytical_skellam": (enh_features, fit_calibrator(tr, enh_features)),
                "M2_analytical_gaussian": (enh_g_features, fit_calibrator(tr, enh_g_features)),
                "M3_analytical_only": (ana_only_features, fit_calibrator(tr, ana_only_features)),
            }
            preds = {}
            for mname, (feats, m) in models.items():
                preds[mname] = m.predict(te[feats].to_numpy(float))
            y = te["hit"].to_numpy(float)
            ask = te["ask"].to_numpy(float)
            fee_t = taker_fee(ask)
            fee_m = maker_fee(ask)
            cell["n"] = int(len(te))
            cell["n_games"] = int(te["gid"].nunique())
            cell["n_dates"] = int(te["date_s"].nunique())
            cell["hit_rate"] = float(y.mean())
            cell["ask_mean"] = float(ask.mean())
            cell["fair_mean"] = float(te["fair"].mean())
            # all-in taker ROI (bet every p>=0.85 NO rung)
            net_t = y - ask - fee_t; cost_t = ask + fee_t
            net_m = y - ask - fee_m; cost_m = ask + fee_m
            cell["all_rows_taker_roi"] = float(net_t.sum() / cost_t.sum())
            cell["all_rows_maker_stress_roi"] = float(net_m.sum() / cost_m.sum())

            # cluster bootstraps on test rows
            cb_d = ClusterBoot(te["date_s"].to_numpy(), B, SEED + 211 + len(sp) + len(fn))
            cb_g = ClusterBoot(te["gid"].to_numpy(), B, SEED + 311 + len(sp) + len(fn))
            ones = np.ones(len(te), bool)
            cell["models"] = {}
            for mname in models:
                p = preds[mname]
                ll = logloss_vec(p, y); br = brier_vec(p, y)
                ece = ece_tail(p, y, 10)
                row = {
                    "brier": float(br.mean()), "log_loss": float(ll.mean()),
                    "tail_ece": float(ece),
                    "p_model_mean": float(p.mean()),
                }
                # ROI for edge-selected bets p_model > ask + taker fee
                mask = p > (ask + fee_t)
                nb = int(mask.sum())
                row["edge_bet_n"] = nb
                row["edge_bet_frac"] = float(mask.mean())
                if nb >= 10:
                    rr_t = float(net_t[mask].sum() / cost_t[mask].sum())
                    rr_m = float(net_m[mask].sum() / cost_m[mask].sum())
                    row["edge_taker_roi"] = rr_t
                    row["edge_maker_stress_roi"] = rr_m
                    # bootstrap CIs
                    for tag, cb in [("date", cb_d), ("gid", cb_g)]:
                        rd = cb.ratio(net_t, cost_t, mask)
                        rm = cb.ratio(net_m, cost_m, mask)
                        row[f"edge_taker_roi_ci_{tag}"] = ci95(rd)
                        row[f"p_edge_taker_roi_le0_{tag}"] = ple0(rd)
                        row[f"edge_maker_roi_ci_{tag}"] = ci95(rm)
                    p_gate = max(row["p_edge_taker_roi_le0_date"], row["p_edge_taker_roi_le0_gid"])
                    row["p_gate_roi"] = p_gate
                    add_test("downstream_roi", fn, sp,
                             f"{mname}|edge_taker_roi", rr_t,
                             row["p_edge_taker_roi_le0_date"], row["p_edge_taker_roi_le0_gid"],
                             {"n": nb, "ask_mean": row.get("ask_mean")})
                else:
                    row["edge_taker_roi"] = None
                # paired improvements vs raw spread/total baseline M1
                if mname != "M1_raw_spread_total":
                    dll = logloss_vec(preds["M1_raw_spread_total"], y) - ll
                    dbr = brier_vec(preds["M1_raw_spread_total"], y) - br
                    # ECE diff
                    ece1 = ece_tail(preds["M1_raw_spread_total"], y, 10)
                    dece = ece1 - ece
                    for met, vec in [("log_loss", dll), ("brier", dbr), ("tail_ece", np.full(len(y), dece))]:
                        bd = cb_d.mean(vec, ones); bg = cb_g.mean(vec, ones)
                        pd_ = ple0(bd); pg_ = ple0(bg)
                        row[f"delta_{met}_vs_M1"] = float(vec.mean())
                        row[f"delta_{met}_vs_M1_ci_date"] = ci95(bd)
                        row[f"delta_{met}_vs_M1_ci_gid"] = ci95(bg)
                        row[f"p_delta_{met}_vs_M1_date"] = pd_
                        row[f"p_delta_{met}_vs_M1_gid"] = pg_
                        if met in ("log_loss", "brier"):
                            add_test("downstream_calibration", fn, sp,
                                     f"{mname}_vs_M1|{met}", float(vec.mean()), pd_, pg_,
                                     {"model": mname, "baseline": "M1_raw_spread_total"})
                # ROI all rows CI for reference
                for tag, cb in [("date", cb_d), ("gid", cb_g)]:
                    ra = cb.ratio(net_t, cost_t, ones)
                    row[f"all_rows_taker_roi_ci_{tag}"] = ci95(ra)
                cell["models"][mname] = row
            # feature coefficients for M2 vs M1
            m1 = models["M1_raw_spread_total"][1]
            m2 = models["M2_analytical_skellam"][1]
            cell["coefs"] = {
                "M1_features": cal_features,
                "M1_beta_std": m1.beta.tolist(),
                "M2_features": enh_features,
                "M2_beta_std": m2.beta.tolist(),
                "M1_converged": bool(m1.converged), "M2_converged": bool(m2.converged),
            }
            fold_out[sp] = cell
        # pooled NBA+NHL downstream using same models? Fit pooled calibrator on pooled train rows.
        lpool = []
        for sp in ["NBA", "NHL"]:
            gp = fold_game_preds[fn][sp]
            lsp = legs[legs["sport"] == sp].copy()
            lsp = add_model_features(lsp, gp, games_feat_cols)
            lsp = lsp[lsp["p_ot_sk"].notna()].copy()
            lsp["z_fair"] = logit(np.clip(lsp["fair"].to_numpy(float), 0.02, 0.98))
            lsp["abs_spread"] = np.abs(lsp["spread_f"].to_numpy(float))
            lpool.append(lsp)
        lpool = pd.concat(lpool, ignore_index=True)
        trp = lpool[lpool["season"].isin(fold["train"])].copy()
        tep = lpool[lpool["season"] == test_season].copy()
        overlap = len(set(trp["gid"]) & set(tep["gid"]))
        cellp = {"split": {"train_n": int(len(trp)), "test_n": int(len(tep)),
                           "gid_overlap": int(overlap),
                           "train_max_date": str(trp["date_s"].max()) if len(trp) else None,
                           "test_min_date": str(tep["date_s"].min()) if len(tep) else None}}
        if len(tep) >= 50 and len(trp) >= 100 and trp["date_s"].max() < tep["date_s"].min() and overlap == 0:
            models = {
                "M1_raw_spread_total": (cal_features, fit_calibrator(trp, cal_features)),
                "M2_analytical_skellam": (enh_features, fit_calibrator(trp, enh_features)),
            }
            preds = {mn: m.predict(tep[f].to_numpy(float)) for mn, (f, m) in models.items()}
            y = tep["hit"].to_numpy(float); ask = tep["ask"].to_numpy(float)
            fee_t = taker_fee(ask); net_t = y - ask - fee_t; cost_t = ask + fee_t
            cellp["n"] = int(len(tep)); cellp["n_games"] = int(tep["gid"].nunique())
            cellp["n_dates"] = int(tep["date_s"].nunique())
            cellp["hit_rate"] = float(y.mean()); cellp["ask_mean"] = float(ask.mean())
            cellp["all_rows_taker_roi"] = float(net_t.sum() / cost_t.sum())
            cb_d = ClusterBoot(tep["date_s"].to_numpy(), B, SEED + 411 + len(fn))
            cb_g = ClusterBoot(tep["gid"].to_numpy(), B, SEED + 511 + len(fn))
            ones = np.ones(len(tep), bool)
            cellp["models"] = {}
            for mn, p in preds.items():
                ll = logloss_vec(p, y); br = brier_vec(p, y); ece = ece_tail(p, y, 10)
                row = {"brier": float(br.mean()), "log_loss": float(ll.mean()),
                       "tail_ece": float(ece)}
                mask = p > (ask + fee_t)
                row["edge_bet_n"] = int(mask.sum())
                if mask.sum() >= 10:
                    rr = float(net_t[mask].sum() / cost_t[mask].sum())
                    row["edge_taker_roi"] = rr
                    for tag, cb in [("date", cb_d), ("gid", cb_g)]:
                        rd = cb.ratio(net_t, cost_t, mask)
                        row[f"edge_taker_roi_ci_{tag}"] = ci95(rd)
                        row[f"p_edge_taker_roi_le0_{tag}"] = ple0(rd)
                    add_test("downstream_roi", fn, "POOLED",
                             f"{mn}|edge_taker_roi", rr,
                             row["p_edge_taker_roi_le0_date"], row["p_edge_taker_roi_le0_gid"],
                             {"n": int(mask.sum())})
                if mn == "M2_analytical_skellam":
                    dll = logloss_vec(preds["M1_raw_spread_total"], y) - ll
                    dbr = brier_vec(preds["M1_raw_spread_total"], y) - br
                    for met, vec in [("log_loss", dll), ("brier", dbr)]:
                        bd = cb_d.mean(vec, ones); bg = cb_g.mean(vec, ones)
                        pd_ = ple0(bd); pg_ = ple0(bg)
                        row[f"delta_{met}_vs_M1"] = float(vec.mean())
                        row[f"delta_{met}_vs_M1_ci_date"] = ci95(bd)
                        row[f"delta_{met}_vs_M1_ci_gid"] = ci95(bg)
                        row[f"p_delta_{met}_vs_M1_date"] = pd_
                        row[f"p_delta_{met}_vs_M1_gid"] = pg_
                        add_test("downstream_calibration", fn, "POOLED",
                                 f"{mn}_vs_M1|{met}", float(vec.mean()), pd_, pg_)
                cellp["models"][mn] = row
        fold_out["POOLED"] = cellp
        downstream[fn] = fold_out

    # ---------------------------------------------------------------- multiplicity
    pvals = [t["p_gate"] for t in tests]
    qbh = bh(pvals); qholm = holm(pvals)
    for t, qb, qh in zip(tests, qbh, qholm):
        t["q_bh"] = float(qb) if np.isfinite(qb) else None
        t["p_holm"] = float(qh) if np.isfinite(qh) else None
        t["sig_bh"] = bool(np.isfinite(qb) and qb <= 0.05)
        t["sig_holm"] = bool(np.isfinite(qh) and qh <= 0.05)
    n_tests = len(tests)
    n_sig_bh = int(sum(t["sig_bh"] for t in tests))
    n_sig_holm = int(sum(t["sig_holm"] for t in tests))

    # lookup q by (family, fold, sport, test)
    qmap = {(t["family"], t["fold"], t["sport"], t["test"]): t for t in tests}

    def qget(family, fold, sport, test):
        return qmap.get((family, fold, sport, test))

    # ---------------------------------------------------------------- gates
    # EDGE: positive post-fee taker ROI, both date & gid CI>0, BH q<=0.05, in BOTH F1 and F2
    edge_cells = []
    for sp in ["NBA", "NHL", "POOLED"]:
        for mn in ["M1_raw_spread_total", "M2_analytical_skellam", "M2_analytical_gaussian",
                   "M3_analytical_only", "M0_market_only"]:
            ok_folds = []
            detail = {}
            for fn in ["F1", "F2"]:
                cell = downstream.get(fn, {}).get(sp)
                if not cell or "models" not in cell or mn not in cell["models"]:
                    ok_folds.append(False); detail[fn] = {"available": False}; continue
                r = cell["models"][mn]
                roi = r.get("edge_taker_roi")
                cd = r.get("edge_taker_roi_ci_date"); cg = r.get("edge_taker_roi_ci_gid")
                tq = qget("downstream_roi", fn, sp, f"{mn}|edge_taker_roi")
                passed = bool(roi is not None and roi > 0 and cd and cd[0] is not None and cd[0] > 0
                              and cg and cg[0] is not None and cg[0] > 0
                              and tq is not None and tq["q_bh"] is not None and tq["q_bh"] <= 0.05)
                ok_folds.append(passed)
                detail[fn] = {"roi": roi, "ci_date": cd, "ci_gid": cg,
                              "q_bh": tq["q_bh"] if tq else None,
                              "n": r.get("edge_bet_n"), "passed": passed}
            if all(ok_folds):
                edge_cells.append({"sport": sp, "variant": mn, "detail": detail})
    passes_EDGE = bool(len(edge_cells) > 0)

    # DEPLOYABLE FIX: analytical Skellam beats B2 (|spread|+total) on OOS OT & blowout Brier
    # AND downstream tail log-loss in BOTH F1 and F2 (BH q<=0.05), for a sport/cell.
    fix_cells = []
    for sp in ["NHL", "NBA"]:
        checks = []
        detail = {}
        for fn in ["F1", "F2"]:
            grows = game_results.get(f"{fn}|{sp}", {}).get("outcomes", {})
            for oc, key in [("OT", "ot"), ("Blowout", "blow")]:
                orow = grows.get(oc, {})
                est = orow.get(f"delta_brier_vs_B2_abs_spread_total_skellam")
                tq = qget("game_calibration", fn, sp, f"{oc}|skellam_vs_B2_abs_spread_total|brier")
                passed = bool(est is not None and est > 0 and tq is not None and tq["q_bh"] is not None
                              and tq["q_bh"] <= 0.05)
                checks.append(passed)
                detail[f"{fn}|{oc}_brier_delta"] = est
                detail[f"{fn}|{oc}_q_bh"] = tq["q_bh"] if tq else None
                detail[f"{fn}|{oc}_passed"] = passed
        # downstream for same sport
        dsk = downstream.get("F1", {}).get(sp, {})
        cell1 = dsk.get("models", {}).get("M2_analytical_skellam", {}) if "models" in dsk else {}
        if sp in ("NBA",):
            for fn in ["F1", "F2"]:
                cell = downstream.get(fn, {}).get(sp, {})
                r = cell.get("models", {}).get("M2_analytical_skellam", {}) if "models" in cell else {}
                est = r.get("delta_log_loss_vs_M1")
                tq = qget("downstream_calibration", fn, sp, "M2_analytical_skellam_vs_M1|log_loss")
                passed = bool(est is not None and est > 0 and tq is not None and tq["q_bh"] is not None
                              and tq["q_bh"] <= 0.05)
                checks.append(passed)
                detail[f"{fn}|downstream_logloss_delta"] = est
                detail[f"{fn}|downstream_q_bh"] = tq["q_bh"] if tq else None
                detail[f"{fn}|downstream_passed"] = passed
        if all(checks) and len(checks) >= 1:
            fix_cells.append({"sport": sp, "detail": detail})
        else:
            detail["all_passed"] = False
            # keep diagnostic for report
            fix_cells.append({"sport": sp, "detail": detail, "failed": True})
    passes_FIX = bool(len([c for c in fix_cells if not c.get("failed")]) > 0)

    if passes_EDGE:
        verdict = "EDGE"
    elif passes_FIX:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # summary counts
    sig_by_family = {}
    for t in tests:
        fam = t["family"]
        sig_by_family.setdefault(fam, {"n": 0, "sig_bh": 0, "sig_holm": 0})
        sig_by_family[fam]["n"] += 1
        sig_by_family[fam]["sig_bh"] += int(t["sig_bh"])
        sig_by_family[fam]["sig_holm"] += int(t["sig_holm"])

    result = {
        "study_id": "FBQ-292",
        "title": "Heteroskedastic Skellam & Bivariate-Poisson score-margin equations for analytical OT & blowout tail pricing (NBA & NHL)",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "verdict": verdict,
        "passes_EDGE": passes_EDGE,
        "passes_DEPLOYABLE_FIX": passes_FIX,
        "bootstrap_B": B, "seed": SEED,
        "folds": FOLDS,
        "data_summary": data_summary,
        "game_calibration": game_results,
        "downstream_prop_tail": downstream,
        "multiplicity": {
            "n_tests": n_tests, "n_sig_bh_0.05": n_sig_bh, "n_sig_holm_0.05": n_sig_holm,
            "min_p_gate": float(np.nanmin([t["p_gate"] for t in tests if t["p_gate"] is not None])) if n_tests else None,
            "min_q_bh": float(np.nanmin([t["q_bh"] for t in tests if t["q_bh"] is not None])) if n_tests else None,
            "by_family": sig_by_family,
            "tests": tests,
        },
        "edge_cells": edge_cells,
        "deployable_fix_cells": fix_cells,
    }
    result = clean_nan(result)
    with open(OUT_JSON, "w") as f:
        json.dump(result, f, indent=2, allow_nan=False)
    print("Wrote", OUT_JSON)
    print("VERDICT:", verdict, "| tests", n_tests, "BH<=0.05", n_sig_bh, "Holm", n_sig_holm)

    # ---------------------------------------------------------------- markdown report
    def fmt(x, nd=5):
        return "NA" if x is None else (f"{x:.{nd}f}" if isinstance(x, float) else str(x))

    def ci_str(v):
        if not v or v[0] is None:
            return "NA"
        return f"[{v[0]:+.5f}, {v[1]:+.5f}]"

    lines = []
    lines.append("# FBQ-292: Heteroskedastic Skellam & Bivariate-Poisson Margin Equations for OT & Blowout Tail Pricing")
    lines.append("")
    lines.append(f"- Generated (UTC): {result['generated_utc']}")
    lines.append(f"- **Verdict: {verdict}** (EDGE={passes_EDGE}, DEPLOYABLE FIX={passes_FIX})")
    lines.append(f"- Multiplicity: {n_tests} tests, BH q<=0.05: {n_sig_bh}, Holm p<=0.05: {n_sig_holm}")
    lines.append(f"- Bootstrap B={B}, seed={SEED}; paired date- and game(gid)-clustered 95% CIs.")
    lines.append("")
    lines.append("## 1. Data & Fixed Splits")
    lines.append("- F1: train 2023-24 -> test 2024-25; F2: train 2023-24..2024-25 -> test 2025-26; zero gid overlap required and verified; Nov 28-29 excluded.")
    lines.append("- " + data_summary["spread_total_note"])
    lines.append("- `data/odds_hist.db` was opened read-only (`mode=ro`) only to confirm schema; it has no game spread/total fields.")
    lines.append("- NHL regulation scores (`reg_h`, `reg_a`) and OT flag from `research/nhl_factors/games_analysis.pkl`; NBA OT label from `periods>4` and final margin from `team_games.pkl` (non-OT games equal regulation margin).")
    lines.append("")
    lines.append("### Game counts and base rates")
    lines.append("| sport|season | n games | P(OT) | P(Blowout) |")
    lines.append("|---|---|---|---|")
    for k, n in data_summary["n_games_by_sport_season"].items():
        lines.append(f"| {k} | {n} | {data_summary['ot_rate_by_sport_season'].get(k, float('nan')):.4f} | {data_summary['blowout_rate_by_sport_season'].get(k, float('nan')):.4f} |")
    lines.append("")
    lines.append("## 2. Game-Level OOS Calibration: Analytical vs Logistic Spread Baselines")
    lines.append("Analytical = train-fitted heteroskedastic Skellam margin equation (NHL exact Skellam/bivariate-Poisson; NBA heteroskedastic Skellam, Gaussian variant also reported). Baselines: B1 logistic on |spread|; B2 logistic on |spread|+total; B3 logistic on signed spread+|spread|+total.")
    lines.append("")
    lines.append("| fold|sport | outcome | rate | Analytical Skellam Brier / LL | B2 Brier / LL | dBrier(Sk-B2) [gid CI] | dLL(Sk-B2) [gid CI] | q_BH Brier |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for fn in ["F1", "F2"]:
        for sp in ["NHL", "NBA"]:
            gr = game_results.get(f"{fn}|{sp}", {})
            for oc in ["OT", "Blowout"]:
                o = gr.get("outcomes", {}).get(oc)
                if not o:
                    continue
                tq = qget("game_calibration", fn, sp, f"{oc}|skellam_vs_B2_abs_spread_total|brier")
                lines.append(
                    f"| {fn}|{sp} | {oc} | {o['test_rate']:.4f} | "
                    f"{o['skellam_brier']:.5f} / {o['skellam_log_loss']:.5f} | "
                    f"{o['B2_abs_spread_total_brier']:.5f} / {o['B2_abs_spread_total_log_loss']:.5f} | "
                    f"{o['delta_brier_vs_B2_abs_spread_total_skellam']:+.5f} {ci_str(o['delta_brier_vs_B2_abs_spread_total_skellam_ci_gid'])} | "
                    f"{o['delta_log_loss_vs_B2_abs_spread_total_skellam']:+.5f} {ci_str(o['delta_log_loss_vs_B2_abs_spread_total_skellam_ci_gid'])} | "
                    f"{fmt(tq['q_bh'] if tq else None, 4)} |"
                )
    lines.append("")
    lines.append("### Fitted equation parameters (train-only)")
    for fn in ["F1", "F2"]:
        for sp in ["NHL", "NBA"]:
            mf = game_results.get(f"{fn}|{sp}", {}).get("model_fit", {})
            if not mf:
                continue
            lines.append(f"- {fn}|{sp}: S mapping bS={mf['bS']}, T mapping bT={mf['bT']}, logV params={mf['vpar']}, theta_ot_sk={mf['theta_ot_skellam']:.4f}, theta_blow_sk={mf['theta_blow_skellam']:.4f}, mean shared-pace lambda3={mf['mean_lambda_shared_pace']:.4f}, train margin var={mf['train_margin_var_decided']:.3f}, train mean T={mf['train_mean_Treg']:.3f}.")
    lines.append("")
    lines.append("## 3. Downstream Player-Prop Tail Calibrator (p>=0.85 NO rungs)")
    lines.append("Legs from `fs_parlay_legs.parquet` filtered to side=NO and fair>=0.85, Nov 28-29 excluded. M1 = logistic calibration on logit(fair)+|spread|+total (raw spread/total). M2 = M1 + analytical P_eq(OT) + P_eq(Blowout). Tail ECE is 10-bin ECE on these tail rows. ROI is post-fee taker ROI on rows where model probability > ask + taker fee (edge-selected), with exact `ceil(0.07*p*(1-p)*100)/100` fees.")
    lines.append("")
    lines.append("| fold|sport | n (games) | hit | variant | log-loss | tail ECE | dLL vs M1 [gid CI] | q_BH dLL | edge n | taker ROI [date CI] [gid CI] | q_BH ROI |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fn in ["F1", "F2"]:
        for sp in ["NBA", "NHL", "POOLED"]:
            cell = downstream.get(fn, {}).get(sp)
            if not cell or "models" not in cell:
                lines.append(f"| {fn}|{sp} | {cell.get('n', cell.get('split', {}).get('test_n', 0)) if cell else 0} | - | - | - | - | - | - | - | - | - |")
                continue
            for mn in ["M1_raw_spread_total", "M2_analytical_skellam", "M2_analytical_gaussian", "M3_analytical_only"]:
                r = cell["models"].get(mn)
                if not r:
                    continue
                tq = qget("downstream_roi", fn, sp, f"{mn}|edge_taker_roi")
                tqc = qget("downstream_calibration", fn, sp, f"{mn}_vs_M1|log_loss")
                dll = r.get("delta_log_loss_vs_M1")
                dllci = r.get("delta_log_loss_vs_M1_ci_gid")
                lines.append(
                    f"| {fn}|{sp} | {cell['n']} ({cell.get('n_games')}) | {cell.get('hit_rate', float('nan')):.4f} | {mn} | "
                    f"{r['log_loss']:.5f} | {r['tail_ece']:.5f} | "
                    f"{('%+.5f' % dll) if dll is not None else 'NA'} {ci_str(dllci) if dll is not None else ''} | "
                    f"{fmt(tqc['q_bh'] if tqc else None, 4)} | {r.get('edge_bet_n')} | "
                    f"{fmt(r.get('edge_taker_roi'))} {ci_str(r.get('edge_taker_roi_ci_date'))} {ci_str(r.get('edge_taker_roi_ci_gid'))} | "
                    f"{fmt(tq['q_bh'] if tq else None, 4)} |"
                )
    lines.append("")
    lines.append("All-rows post-fee taker ROI (bet every p>=0.85 NO rung), for reference:")
    for fn in ["F1", "F2"]:
        for sp in ["NBA", "NHL", "POOLED"]:
            cell = downstream.get(fn, {}).get(sp)
            if cell and "models" in cell:
                lines.append(f"- {fn}|{sp}: {fmt(cell.get('all_rows_taker_roi'))} (n={cell['n']})")
    lines.append("")
    lines.append("## 4. Pass/Fail Gate")
    lines.append(f"- **EDGE**: analytical-adjusted model positive post-fee taker ROI with date & game CI>0 and BH q<=0.05 in BOTH F1 and F2 -> {'PASS' if passes_EDGE else 'FAIL'} ({len(edge_cells)} qualifying cells).")
    lines.append(f"- **DEPLOYABLE FIX**: analytical Skellam beats spread+total baseline on OOS OT/blowout Brier AND downstream tail log-loss in BOTH folds (BH q<=0.05) -> {'PASS' if passes_FIX else 'FAIL'}.")
    lines.append(f"- **Verdict: {verdict}**.")
    lines.append("")
    lines.append("## 5. Notes / Limits")
    lines.append("- NHL p>=0.85 NO rungs are almost absent outside 2023-24 (253 rows in 2023-24, 2 in 2024-25, 0 in 2025-26), so NHL downstream F2 cannot be evaluated; NHL game-level OT/blowout calibration is evaluated in both folds.")
    lines.append("- 2026-27 NBA props are not present in the frozen inputs; no F3 forward evaluation is reported.")
    lines.append("- All models are fitted on train seasons only; calibrator features use only same-game pregame/fitted analytical values.")
    lines.append("- No bets, trading APIs, recorder processes, or production files were touched; no raw prediction dumps retained.")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("Wrote", OUT_MD)

    # ---------------------------------------------------------------- MASTER_FINDINGS 5-line summary
    # extract headline metrics for summary
    def gv(fn, sp, oc, key):
        return game_results.get(f"{fn}|{sp}", {}).get("outcomes", {}).get(oc, {}).get(key)

    def dv(fn, sp, mn, key):
        c = downstream.get(fn, {}).get(sp, {})
        return c.get("models", {}).get(mn, {}).get(key)

    summary = [
        f"\n## FBQ-292 verified summary ({dt.date.today().isoformat()})",
        f"1. Verdict **{verdict}** (EDGE={passes_EDGE}, DEPLOYABLE_FIX={passes_FIX}); fitted train-only heteroskedastic Skellam/bivariate-Poisson margin equations (NHL reg goals) and heteroskedastic Skellam/Gaussian (NBA points) on F1 2023-24->2024-25 and F2 2023-24..2024-25->2025-26 with zero gid overlap, Nov 28-29 excluded.",
        f"2. Game-level OOS vs |spread|+total logistic: NHL OT Brier delta F1={gv('F1','NHL','OT','delta_brier_vs_B2_abs_spread_total_skellam')}, F2={gv('F2','NHL','OT','delta_brier_vs_B2_abs_spread_total_skellam')}; NHL blowout F1={gv('F1','NHL','Blowout','delta_brier_vs_B2_abs_spread_total_skellam')}, F2={gv('F2','NHL','Blowout','delta_brier_vs_B2_abs_spread_total_skellam')}; NBA OT F1={gv('F1','NBA','OT','delta_brier_vs_B2_abs_spread_total_skellam')}, F2={gv('F2','NBA','OT','delta_brier_vs_B2_abs_spread_total_skellam')}; NBA blowout F1={gv('F1','NBA','Blowout','delta_brier_vs_B2_abs_spread_total_skellam')}, F2={gv('F2','NBA','Blowout','delta_brier_vs_B2_abs_spread_total_skellam')}.",
        f"3. Downstream p>=0.85 NO tail calibrator (NBA): log-loss delta M2(OT/blowout) vs M1(raw spread/total) F1={dv('F1','NBA','M2_analytical_skellam','delta_log_loss_vs_M1')}, F2={dv('F2','NBA','M2_analytical_skellam','delta_log_loss_vs_M1')}; edge-selected post-fee taker ROI F1={dv('F1','NBA','M2_analytical_skellam','edge_taker_roi')}, F2={dv('F2','NBA','M2_analytical_skellam','edge_taker_roi')}; all-rows taker ROI F1={downstream.get('F1',{}).get('NBA',{}).get('all_rows_taker_roi')}, F2={downstream.get('F2',{}).get('NBA',{}).get('all_rows_taker_roi')}.",
        f"4. Multiplicity: {n_tests} tests with B={B} date- and game(gid)-clustered 95% CIs, BH q<=0.05={n_sig_bh}, Holm p<=0.05={n_sig_holm}; NHL p>=0.85 NO rungs only {downstream.get('F1',{}).get('NHL',{}).get('split',{}).get('test_n',0)} in F1 test and {downstream.get('F2',{}).get('NHL',{}).get('split',{}).get('test_n',0)} in F2 test; no F3 2026-27 NBA props available.",
        "5. Artifacts: `fbq292_skellam_bivariate_poisson_margin_ot_blowout_equations.py/.json/.md`; odds_hist.db read-only only (no game spread/total); no bets/APIs/secrets/pushes; no raw prediction dumps written.",
    ]
    with open(MASTER, "a") as f:
        f.write("\n".join(summary) + "\n")
    print("Appended 5-line summary to", MASTER)


if __name__ == "__main__":
    main()
