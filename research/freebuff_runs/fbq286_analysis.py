#!/usr/bin/env python3
"""FBQ-286 step 2: walk-forward environment-regime evaluation.

Reads fbq286_work/panel.parquet (built by fbq286_build_panel.py).
Trains only on training seasons; evaluates F1 (2024-25), F2 (2025-26) and
zero-refit F3 (Dec 2026). Writes JSON metrics only under research/freebuff_runs/.

Models per sport, fitted only on training seasons:
  A: frozen market prior p = fair (no fitting).
  B: market-only baseline: logistic recalibration y ~ 1 + logit(fair).
  C: environment model: y ~ 1 + logit(fair) + env indicators + env x logit(fair).
C vs B is the primary "vs market-only baseline" test; C vs A is also reported.
"""
import datetime as dt
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
WORK = HERE / "fbq286_work"
OUT_JSON = HERE / "fbq286_fatigue_travel_altitude_favorite_underdog_environment_regimes.json"

SEED = 20261223
B = 1000
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
REGIMES = [
    ("is_b2b", "team played previous day (0 rest days)"),
    ("games_in_4d_ge3", "3+ games in 4 days"),
    ("road_b2b", "back-to-back on the road"),
    ("altitude_venue", "game at altitude venue (DEN/UTAH; NHL COL/UTA; NFL DEN)"),
    ("tz_east_ge2", "2+ timezone eastward travel"),
    ("rest_disadv", "rest_diff = team_rest - opp_rest <= -1"),
    ("heavy_favorite", "team spread <= -8.5 (NHL moneyline proxy >= 0.65)"),
    ("neutral_script", "|team spread| < 4.5 (NHL moneyline proxy 0.45-0.55)"),
    ("heavy_underdog", "team spread >= +8.5 (NHL moneyline proxy <= 0.35)"),
]
ENV_IND = [r[0] for r in REGIMES]
REGIME_COL = {
    "is_b2b": "is_b2b", "games_in_4d_ge3": "games_in_4d_ge3",
    "road_b2b": "is_road_b2b", "altitude_venue": "altitude_venue",
    "tz_east_ge2": "tz_east_ge2", "rest_disadv": "rest_diff",
    "heavy_favorite": "heavy_favorite", "neutral_script": "neutral_script",
    "heavy_underdog": "heavy_underdog",
}
BANDS = ["high_tail_NO", "mid_band"]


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


def maker_fee_stress(p):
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

    def ratio(self, num, den, mask):
        c = self.codes[mask]
        n = self.W @ np.bincount(c, weights=np.asarray(num, float)[mask], minlength=self.nc)
        d = self.W @ np.bincount(c, weights=np.asarray(den, float)[mask], minlength=self.nc)
        out = np.full(self.B, np.nan)
        ok = d > 0
        out[ok] = n[ok] / d[ok]
        return out

    def mean(self, val, mask):
        c = self.codes[mask]
        s = self.W @ np.bincount(c, weights=np.asarray(val, float)[mask], minlength=self.nc)
        cnt = self.W @ np.bincount(c, minlength=self.nc).astype(float)
        out = np.full(self.B, np.nan)
        ok = cnt > 0
        out[ok] = s[ok] / cnt[ok]
        return out


def ci(d):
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


def prep_frame(df):
    d = df.copy()
    for c in ENV_IND:
        d[c] = pd.to_numeric(d[REGIME_COL[c]], errors="coerce").fillna(0.0).astype(float)
    p = np.clip(pd.to_numeric(d["fair"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    d["_z"] = logit(p)
    return d


# ---- market-only logistic baseline: y ~ 1 + z ----
def fit_market_model(train_df):
    d = prep_frame(train_df)
    y = d["hit"].to_numpy(float)
    z = d["_z"].to_numpy(float)
    X = np.column_stack([np.ones(len(d)), z])
    lam = 1e-6

    def obj(beta):
        eta = X @ beta
        nll = np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * lam * np.sum(beta * beta)
        p = expit(eta)
        grad = X.T @ (p - y) + lam * beta
        return nll, grad

    res = minimize(obj, np.array([0.0, 1.0]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 300, "ftol": 1e-12, "gtol": 1e-7})
    return {"intercept": float(res.x[0]), "slope": float(res.x[1]),
            "converged": bool(res.success), "nir": int(res.nit),
            "train_n": int(len(d)), "train_seasons": sorted(d["season"].astype(str).unique().tolist())}


def predict_market(model, df):
    z = prep_frame(df)["_z"].to_numpy(float)
    return expit(model["intercept"] + model["slope"] * z)


# ---- environment model: y ~ 1 + z + env + env x (z - center) ----
ENV_FEATURES = ["intercept", "z"] + ENV_IND + [f"{c}_x_z" for c in ENV_IND]


def fit_env_model(train_df):
    d = prep_frame(train_df)
    y = d["hit"].to_numpy(float)
    z = d["_z"].to_numpy(float)
    c0 = float(z.mean())
    X = np.column_stack([np.ones(len(d)), z] +
                        [d[c].to_numpy(float) for c in ENV_IND] +
                        [d[c].to_numpy(float) * (z - c0) for c in ENV_IND])
    lam = 1.0

    def obj(beta):
        eta = X @ beta
        nll = np.sum(np.logaddexp(0.0, eta) - y * eta) + 0.5 * lam * np.sum(beta * beta)
        p = expit(eta)
        grad = X.T @ (p - y) + lam * beta
        return nll, grad

    init = np.zeros(X.shape[1])
    init[1] = 1.0
    res = minimize(obj, init, jac=True, method="L-BFGS-B",
                   options={"maxiter": 400, "ftol": 1e-12, "gtol": 1e-7})
    return {"beta": res.x.astype(float), "center": c0, "features": ENV_FEATURES,
            "converged": bool(res.success), "nir": int(res.nit), "train_n": int(len(d)),
            "train_seasons": sorted(d["season"].astype(str).unique().tolist()),
            "train_hit_rate": float(y.mean()), "train_z_mean": c0}


def predict_env(model, df):
    d = prep_frame(df)
    z = d["_z"].to_numpy(float)
    X = np.column_stack([np.ones(len(d)), z] +
                        [d[c].to_numpy(float) for c in ENV_IND] +
                        [d[c].to_numpy(float) * (z - model["center"]) for c in ENV_IND])
    return expit(X @ model["beta"])


def regime_mask(df, regime):
    col = REGIME_COL[regime]
    if regime == "rest_disadv":
        return (pd.to_numeric(df[col], errors="coerce") <= -1).to_numpy()
    return (pd.to_numeric(df[col], errors="coerce") == 1).to_numpy()


def evaluate_cell(x, band, regime, p_env, p_frozen, p_mkt):
    n = len(x)
    if n == 0:
        return None
    y = x["hit"].to_numpy(float)
    ask = x["ask"].to_numpy(float)
    pA = np.clip(p_frozen, 1e-6, 1 - 1e-6)
    pB = np.clip(p_mkt, 1e-6, 1 - 1e-6)
    pC = np.clip(p_env, 1e-6, 1 - 1e-6)
    llA = -(y * np.log(pA) + (1 - y) * np.log(1 - pA))
    llB = -(y * np.log(pB) + (1 - y) * np.log(1 - pB))
    llC = -(y * np.log(pC) + (1 - y) * np.log(1 - pC))
    brA = (pA - y) ** 2
    brB = (pB - y) ** 2
    brC = (pC - y) ** 2
    d_ll_A = llA - llC
    d_br_A = brA - brC
    d_ll_B = llB - llC
    d_br_B = brB - brC
    fee_t = taker_fee(ask)
    net_t = y - ask - fee_t
    cost_t = ask + fee_t
    fee_m = maker_fee_stress(ask)
    net_m = y - ask - fee_m
    cost_m = ask + fee_m
    out = {
        "sport": str(x["sport"].iloc[0]), "band": band, "regime": regime,
        "n": int(n), "n_games": int(x["gid"].nunique()),
        "n_dates": int(x["date_s"].nunique()),
        "mean_fair": float(x["fair"].mean()), "mean_ask": float(ask.mean()),
        "hit_rate": float(y.mean()),
        "frozen_log_loss": float(llA.mean()), "market_log_loss": float(llB.mean()),
        "env_log_loss": float(llC.mean()),
        "frozen_brier": float(brA.mean()), "market_brier": float(brB.mean()),
        "env_brier": float(brC.mean()),
        "delta_log_loss_vs_frozen": float(d_ll_A.mean()),
        "delta_brier_vs_frozen": float(d_br_A.mean()),
        "delta_log_loss_vs_market": float(d_ll_B.mean()),
        "delta_brier_vs_market": float(d_br_B.mean()),
        "taker_roi": float(net_t.sum() / cost_t.sum()) if cost_t.sum() > 0 else None,
        "taker_roi_pre_fee": float((y - ask).sum() / ask.sum()) if ask.sum() > 0 else None,
        "maker_stress_roi": float(net_m.sum() / cost_m.sum()) if cost_m.sum() > 0 else None,
        "env_edge_bet_n": int((pC > (ask + fee_t)).sum()),
    }
    edge = pC > (ask + fee_t)
    if edge.sum() >= 10:
        out["env_edge_bet_roi"] = float(net_t[edge].sum() / cost_t[edge].sum())
    cb_d = ClusterBoot(x["date_s"].to_numpy(), B, SEED + 11 + len(regime))
    cb_g = ClusterBoot(x["gid"].astype(str).to_numpy(), B, SEED + 101 + len(regime))
    ones = np.ones(n, bool)
    for tag, cb in [("date", cb_d), ("gid", cb_g)]:
        for key, val in [("delta_log_loss_vs_frozen", d_ll_A), ("delta_brier_vs_frozen", d_br_A),
                         ("delta_log_loss_vs_market", d_ll_B), ("delta_brier_vs_market", d_br_B)]:
            b = cb.mean(val, ones)
            out[f"{key}_ci_{tag}"] = ci(b)
            out[f"p_{key}_le0_{tag}"] = ple0(b)
        rr = cb.ratio(net_t, cost_t, ones)
        rm = cb.ratio(net_m, cost_m, ones)
        out[f"taker_roi_ci_{tag}"] = ci(rr)
        out[f"p_taker_roi_le0_{tag}"] = ple0(rr)
        out[f"maker_stress_roi_ci_{tag}"] = ci(rm)
        if edge.sum() >= 10:
            re = cb.ratio(net_t, cost_t, edge)
            out[f"env_edge_bet_roi_ci_{tag}"] = ci(re)
            out[f"p_env_edge_bet_roi_le0_{tag}"] = ple0(re)
    return out


def main():
    fbq = pd.read_parquet(WORK / "panel.parquet")
    fbq["date"] = pd.to_datetime(fbq["date"], errors="coerce")
    fbq["date_s"] = fbq["date"].dt.strftime("%Y-%m-%d")
    fbq["season"] = fbq["season"].astype(str)
    fbq["sport"] = fbq["sport"].astype(str)
    fbq["gid"] = fbq["gid"].astype(str)
    fbq["side"] = fbq["side"].astype(str).str.upper()
    fbq = fbq[~fbq["date_s"].str[5:].isin(["11-28", "11-29"])].copy()
    fbq["band"] = np.where((fbq["side"] == "NO") & (fbq["fair"] >= 0.85), "high_tail_NO",
                           np.where(fbq["fair"].between(0.35, 0.65), "mid_band", "other"))
    fbq["valid"] = (fbq["fair"].between(0.02, 0.98) & fbq["ask"].between(0.02, 0.98) &
                    fbq["hit"].isin([0, 1])).astype(bool)
    data_summary = {
        "panel_rows": int(len(fbq)),
        "rows_by_sport_season": {f"{sp}|{se}": int(n) for (sp, se), n in
                                 fbq.groupby(["sport", "season"]).size().items()},
        "rows_by_sport_season_band": {f"{sp}|{se}|{bd}": int(n) for (sp, se, bd), n in
                                      fbq[fbq["band"] != "other"].groupby(["sport", "season", "band"]).size().items()},
        "excluded_dates": ["11-28", "11-29"],
        "band_rule": "high_tail_NO = side NO and market fair >= 0.85; mid_band = fair in [0.35, 0.65] (both sides)",
        "bootstrap_B": B, "seed": SEED,
    }

    models = {}
    split_checks = {}
    cells_all = []
    band_pooled = []

    for fold in FOLDS + [{"name": "F3", "train": [], "test": "2026-27-Dec"}]:
        fn = fold["name"]
        test_season = fold["test"]
        test = fbq[(fbq["season"] == test_season) & fbq["valid"]].copy()
        for sp in ["NBA", "NHL", "NFL"]:
            te = test[test.sport == sp].copy()
            if len(te) == 0:
                continue
            if fn in ("F1", "F2"):
                tr = fbq[(fbq["sport"] == sp) & fbq["season"].isin(fold["train"]) & fbq["valid"]].copy()
                tr_max = tr["date"].max()
                te_min = te["date"].min()
                overlap = set(tr["gid"]) & set(te["gid"])
                split_checks[f"{fn}|{sp}"] = {
                    "train_seasons": fold["train"], "test_season": test_season,
                    "train_n": int(len(tr)), "test_n": int(len(te)),
                    "train_max_date": str(tr_max), "test_min_date": str(te_min),
                    "chronological_ok": bool(tr_max < te_min),
                    "gid_overlap": int(len(overlap)),
                }
                mB = fit_market_model(tr)
                mC = fit_env_model(tr)
            else:
                mB = models[(sp, "F2", "market")].copy()
                mC = models[(sp, "F2", "env")].copy()
                mB["zero_refit_from"] = "F2"
                mC["zero_refit_from"] = "F2"
            models[(sp, fn, "market")] = mB
            models[(sp, fn, "env")] = mC
            pB = predict_market(mB, te)
            pC = predict_env(mC, te)
            pA = np.clip(te["fair"].to_numpy(float), 1e-6, 1 - 1e-6)
            te["p_env"] = pC
            te["p_mkt"] = pB
            te["p_frozen"] = pA
            for band in BANDS:
                band_rows = te[te["band"] == band]
                if len(band_rows) >= 20:
                    bx = band_rows
                    y = bx["hit"].to_numpy(float)
                    p0 = np.clip(bx["p_frozen"].to_numpy(float), 1e-6, 1 - 1e-6)
                    pM = np.clip(bx["p_mkt"].to_numpy(float), 1e-6, 1 - 1e-6)
                    p1 = np.clip(bx["p_env"].to_numpy(float), 1e-6, 1 - 1e-6)
                    ll = lambda p: -(y * np.log(p) + (1 - y) * np.log(1 - p))
                    br = lambda p: (p - y) ** 2
                    bx_roi_net = y - bx["ask"].to_numpy(float) - taker_fee(bx["ask"].to_numpy(float))
                    bx_roi_cost = bx["ask"].to_numpy(float) + taker_fee(bx["ask"].to_numpy(float))
                    band_pooled.append({
                        "fold": fn, "sport": sp, "band": band, "n": int(len(bx)),
                        "frozen_log_loss": float(ll(p0).mean()),
                        "market_log_loss": float(ll(pM).mean()),
                        "env_log_loss": float(ll(p1).mean()),
                        "delta_log_loss_vs_frozen": float((ll(p0) - ll(p1)).mean()),
                        "delta_log_loss_vs_market": float((ll(pM) - ll(p1)).mean()),
                        "frozen_brier": float(br(p0).mean()),
                        "market_brier": float(br(pM).mean()),
                        "env_brier": float(br(p1).mean()),
                        "delta_brier_vs_frozen": float((br(p0) - br(p1)).mean()),
                        "delta_brier_vs_market": float((br(pM) - br(p1)).mean()),
                        "taker_roi": float(bx_roi_net.sum() / bx_roi_cost.sum()),
                    })
                for regime, desc in REGIMES:
                    mask = regime_mask(te, regime)
                    cx = te[mask & (te["band"] == band)].copy()
                    if len(cx) == 0:
                        continue
                    c = evaluate_cell(cx, band, regime, cx["p_env"].to_numpy(float),
                                      cx["p_frozen"].to_numpy(float), cx["p_mkt"].to_numpy(float))
                    if c is None:
                        continue
                    c["fold"] = fn
                    c["regime_desc"] = desc
                    c["eligible"] = bool(c["n"] >= 50 and c["n_dates"] >= 10 and c["n_games"] >= 10)
                    cells_all.append(c)

    cdf = pd.DataFrame(cells_all)
    METRICS = [
        ("roi", "taker_roi", ["p_taker_roi_le0_date", "p_taker_roi_le0_gid"]),
        ("ll_frozen", "delta_log_loss_vs_frozen", ["p_delta_log_loss_vs_frozen_le0_date", "p_delta_log_loss_vs_frozen_le0_gid"]),
        ("br_frozen", "delta_brier_vs_frozen", ["p_delta_brier_vs_frozen_le0_date", "p_delta_brier_vs_frozen_le0_gid"]),
        ("ll_market", "delta_log_loss_vs_market", ["p_delta_log_loss_vs_market_le0_date", "p_delta_log_loss_vs_market_le0_gid"]),
        ("br_market", "delta_brier_vs_market", ["p_delta_brier_vs_market_le0_date", "p_delta_brier_vs_market_le0_gid"]),
    ]
    for fn in ["F1", "F2", "F3"]:
        idx = cdf.index[cdf.fold == fn]
        elig = idx[cdf.loc[idx, "eligible"]]
        for key, _, pcols in METRICS:
            pvals = cdf.loc[elig, pcols].max(axis=1).to_numpy(float) if len(elig) else np.array([])
            q = bh(pvals)
            h = holm(pvals)
            cdf.loc[elig, f"p_gate_{key}"] = pvals
            cdf.loc[elig, f"q_bh_{key}"] = q
            cdf.loc[elig, f"p_holm_{key}"] = h

    def ci_lo(col):
        return cdf[col].apply(lambda v: v[0] if isinstance(v, list) and v and v[0] is not None else np.nan)

    cdf["roi_ci_lo_date"] = ci_lo("taker_roi_ci_date")
    cdf["roi_ci_lo_gid"] = ci_lo("taker_roi_ci_gid")
    for key in ["frozen", "market"]:
        cdf[f"ll_{key}_ci_lo_date"] = ci_lo(f"delta_log_loss_vs_{key}_ci_date")
        cdf[f"ll_{key}_ci_lo_gid"] = ci_lo(f"delta_log_loss_vs_{key}_ci_gid")
        cdf[f"br_{key}_ci_lo_date"] = ci_lo(f"delta_brier_vs_{key}_ci_date")
        cdf[f"br_{key}_ci_lo_gid"] = ci_lo(f"delta_brier_vs_{key}_ci_gid")
    cdf["roi_fold_pass"] = ((cdf["taker_roi"] > 0) & (cdf["roi_ci_lo_date"] > 0) &
                            (cdf["roi_ci_lo_gid"] > 0) & (cdf["q_bh_roi"] <= 0.05) & cdf["eligible"])
    for key in ["frozen", "market"]:
        cdf[f"ll_{key}_fold_pass"] = ((cdf[f"delta_log_loss_vs_{key}"] > 0) &
                                      (cdf[f"ll_{key}_ci_lo_date"] > 0) & (cdf[f"ll_{key}_ci_lo_gid"] > 0) &
                                      (cdf[f"q_bh_ll_{key}"] <= 0.05) & cdf["eligible"])
        cdf[f"br_{key}_fold_pass"] = ((cdf[f"delta_brier_vs_{key}"] > 0) &
                                      (cdf[f"br_{key}_ci_lo_date"] > 0) & (cdf[f"br_{key}_ci_lo_gid"] > 0) &
                                      (cdf[f"q_bh_br_{key}"] <= 0.05) & cdf["eligible"])

    edge_candidates = []
    fix_candidates = []
    for (sp, regime, band), g in cdf.groupby(["sport", "regime", "band"]):
        gf = g.set_index("fold")
        f1 = gf.loc["F1"] if "F1" in gf.index else None
        f2 = gf.loc["F2"] if "F2" in gf.index else None
        f3 = gf.loc["F3"] if "F3" in gf.index else None
        if f1 is not None and f2 is not None:
            if bool(f1["roi_fold_pass"]) and bool(f2["roi_fold_pass"]):
                f3_ok = False
                f3_info = None
                if f3 is not None and int(f3["n"]) >= 10:
                    f3_ok = bool(f3["taker_roi"] >= 0)
                    f3_info = {"n": int(f3["n"]), "taker_roi": float(f3["taker_roi"]),
                               "ci_date": f3["taker_roi_ci_date"]}
                edge_candidates.append({"sport": sp, "regime": regime, "band": band,
                                        "F1_roi": float(f1["taker_roi"]), "F2_roi": float(f2["taker_roi"]),
                                        "F1_q_bh_roi": float(f1["q_bh_roi"]), "F2_q_bh_roi": float(f2["q_bh_roi"]),
                                        "F3": f3_info, "F3_nonnegative": bool(f3_ok),
                                        "passes_EDGE": bool(f3_ok)})
            ll_mkt = bool(f1["ll_market_fold_pass"]) and bool(f2["ll_market_fold_pass"])
            br_mkt = bool(f1["br_market_fold_pass"]) and bool(f2["br_market_fold_pass"])
            ll_frz = bool(f1["ll_frozen_fold_pass"]) and bool(f2["ll_frozen_fold_pass"])
            br_frz = bool(f1["br_frozen_fold_pass"]) and bool(f2["br_frozen_fold_pass"])
            if ll_mkt or br_mkt or ll_frz or br_frz:
                fix_candidates.append({
                    "sport": sp, "regime": regime, "band": band,
                    "F1_delta_ll_vs_market": float(f1["delta_log_loss_vs_market"]),
                    "F2_delta_ll_vs_market": float(f2["delta_log_loss_vs_market"]),
                    "F1_q_bh_ll_market": float(f1["q_bh_ll_market"]),
                    "F2_q_bh_ll_market": float(f2["q_bh_ll_market"]),
                    "F1_delta_brier_vs_market": float(f1["delta_brier_vs_market"]),
                    "F2_delta_brier_vs_market": float(f2["delta_brier_vs_market"]),
                    "F1_q_bh_br_market": float(f1["q_bh_br_market"]),
                    "F2_q_bh_br_market": float(f2["q_bh_br_market"]),
                    "ll_and_brier_vs_market_both_folds": bool(ll_mkt and br_mkt),
                    "F1_delta_ll_vs_frozen": float(f1["delta_log_loss_vs_frozen"]),
                    "F2_delta_ll_vs_frozen": float(f2["delta_log_loss_vs_frozen"]),
                    "ll_and_brier_vs_frozen_both_folds": bool(ll_frz and br_frz),
                })

    edge_pass = [c for c in edge_candidates if c["passes_EDGE"]]
    deploy_market = [c for c in fix_candidates if c["ll_and_brier_vs_market_both_folds"]]
    deploy_frozen = [c for c in fix_candidates if c["ll_and_brier_vs_frozen_both_folds"]]
    if edge_pass:
        verdict = "EDGE"
    elif deploy_market:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    n_eligible = {fn: int(((cdf.fold == fn) & cdf.eligible).sum()) for fn in ["F1", "F2", "F3"]}
    sig = {}
    for fn in ["F1", "F2", "F3"]:
        m = cdf.fold == fn
        sig[fn] = {
            "roi_positive_bh_sig": int((m & (cdf.q_bh_roi <= 0.05) & (cdf.taker_roi > 0)).sum()),
            "ll_vs_frozen_bh_sig": int((m & (cdf.q_bh_ll_frozen <= 0.05) & (cdf.delta_log_loss_vs_frozen > 0)).sum()),
            "br_vs_frozen_bh_sig": int((m & (cdf.q_bh_br_frozen <= 0.05) & (cdf.delta_brier_vs_frozen > 0)).sum()),
            "ll_vs_market_bh_sig": int((m & (cdf.q_bh_ll_market <= 0.05) & (cdf.delta_log_loss_vs_market > 0)).sum()),
            "br_vs_market_bh_sig": int((m & (cdf.q_bh_br_market <= 0.05) & (cdf.delta_brier_vs_market > 0)).sum()),
        }

    result = {
        "study_id": "FBQ-286",
        "title": "Physical environment & script regimes across NBA, NHL and NFL mid-band/tail props",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "verdict": verdict,
        "baselines": {
            "A_frozen_market_prior": "prediction = market fair probability of the side held (no fitting)",
            "B_market_only": "logistic recalibration y ~ 1 + logit(fair) fitted on training seasons only",
            "C_environment": "logistic y ~ 1 + logit(fair) + 9 environment indicators + 9 env x centered logit(fair) terms, fitted on training seasons only",
            "primary_gate_baseline": "B_market_only (C vs B isolates environment features beyond market-only recalibration); C vs A also reported",
        },
        "gates": {
            "EDGE": {"met": bool(edge_pass), "candidates_passing": edge_pass},
            "DEPLOYABLE FIX": {
                "met": bool(deploy_market),
                "definition": "environment model C cuts OOS log-loss AND Brier vs market-only baseline B in both F1 and F2 (BH q<=0.05, date & gid CI>0)",
                "candidates_passing_vs_market_baseline_both_ll_brier": deploy_market,
                "candidates_passing_vs_frozen_prior_both_ll_brier": deploy_frozen,
                "all_candidates": fix_candidates,
            },
            "NO EDGE condition": "met if no EDGE or DEPLOYABLE FIX cell survives two-fold BH/Holm gates",
        },
        "data": data_summary,
        "split_checks": split_checks,
        "models": {
            f"{sp}|{fn}|{kind}": (
                {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in m.items()}
            )
            for (sp, fn, kind), m in models.items()
        },
        "regimes": {r: d for r, d in REGIMES},
        "counts": {
            "total_cell_records": int(len(cdf)),
            "eligible_cells_by_fold": n_eligible,
            "significance_by_fold": sig,
            "edge_candidates_passing_two_fold": len(edge_pass),
            "deployable_fix_cells_passing_vs_market": len(deploy_market),
            "deployable_fix_cells_passing_vs_frozen": len(deploy_frozen),
        },
        "cells": cdf.to_dict(orient="records"),
        "band_pooled": band_pooled,
        "limitations": [
            "High-tail NO (fair >= 0.85) sample is almost entirely NBA; NHL 2024-25/2025-26 and NFL have only a handful of legs in that band, so NHL/NFL high-tail cells are not estimable.",
            "NHL favorite_script uses pregame moneyline close probability as a proxy (>=0.65 heavy favorite, <=0.35 heavy underdog, 0.45-0.55 neutral) because no pregame spread is present in the verified NHL parlay panel; NBA/NFL use pregame spread (<= -8.5 / >= +8.5 / |spread|<4.5).",
            "F3 Dec 2026 has no pregame spread for forward legs, so script-regime features are unavailable (set to 0 reference) for F3; F3 is a zero-refit sanity check only.",
            "NBA F3 schedule information from fs_parlay_forward_legs starts Dec 1 2026, so rest/b2b indicators for each team's first December game are neutral/missing; F3 is secondary only.",
            "Environment features are team-level and do not model player-level minutes shocks, injuries, or late scratches.",
            "Taker ROI uses stored ask/implied quotes plus the exact Kalshi taker fee on one contract; it is not an order-book fill model. Maker stress ROI uses the exact 0.0175 maker stress fee for reference only.",
            "No SQLite/database was opened; all inputs were verified derived parquet files. Nov 28-29 excluded; folds use disjoint seasons and zero gid overlap.",
        ],
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(clean_nan(result), fh, indent=2, allow_nan=False)
    print("verdict", verdict, "cells", len(cdf), "eligible", n_eligible, flush=True)
    print("sig", sig, flush=True)
    print("edge_pass", len(edge_pass), "deploy_market", len(deploy_market), "deploy_frozen", len(deploy_frozen), flush=True)
    for c in deploy_market[:6]:
        print("DEPLOY", c, flush=True)
    for c in fix_candidates[:8]:
        print("CAND", c, flush=True)
    print("wrote", OUT_JSON, flush=True)


if __name__ == "__main__":
    main()
