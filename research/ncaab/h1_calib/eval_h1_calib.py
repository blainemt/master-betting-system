#!/usr/bin/env python3
"""Evaluate preregistered 1H distributional calibration models (research/ncaab/h1_calib/PREREG.md).

Fits STRICTLY on 2024-2026 final games from features.parquet.
Evaluates:
  (A) 2027 out-of-sample final games (discrete integer NLL + variance calibration)
  (B) Real pre-tip Kalshi asks (lag_min <= 60) on KXNCAAMB1HSPREAD, KXNCAAMB1HTOTAL, KXNCAAMB1H.

Paper only. Read-only on data/cbb and research/ncaab/capture.
"""
import glob, json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm, t as student_t

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "research/cbb"))
from model import gt_probability, eq_probability

SEED = 20261223
B = 2000


def brier(p, y):
    return (p - y) ** 2


def logloss(p, y):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def gt_prob_t(mean, scale, df, line):
    boundary = np.floor(line) + 0.5
    p = student_t.sf((boundary - mean) / scale, df=df)
    return np.clip(p, 1e-6, 1.0 - 1e-6)


def eq_prob_t(mean, scale, df, value):
    p = student_t.cdf((value + 0.5 - mean) / scale, df=df) - student_t.cdf((value - 0.5 - mean) / scale, df=df)
    return np.clip(p, 1e-6, 1.0 - 1e-6)


def discrete_nll_norm(y, mean, sd):
    p = norm.cdf((y + 0.5 - mean) / sd) - norm.cdf((y - 0.5 - mean) / sd)
    return -np.log(np.clip(p, 1e-12, 1.0))


def discrete_nll_t(y, mean, scale, df):
    p = student_t.cdf((y + 0.5 - mean) / scale, df=df) - student_t.cdf((y - 0.5 - mean) / scale, df=df)
    return -np.log(np.clip(p, 1e-12, 1.0))


def cluster_boot(df, col, b=B, seed=SEED):
    if df.empty:
        return dict(mean=None, lo=None, hi=None)
    rng = np.random.default_rng(seed)
    g = df.groupby("game_id")[col].agg(["sum", "count"])
    s = g["sum"].to_numpy()
    c = g["count"].to_numpy()
    k = len(s)
    obs = float(s.sum() / c.sum())
    if k < 2:
        return dict(mean=obs, lo=None, hi=None)
    idx = rng.integers(0, k, size=(b, k))
    boots = s[idx].sum(axis=1) / c[idx].sum(axis=1)
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return dict(mean=obs, lo=float(lo), hi=float(hi))


def verdict_ask(n_days, db_ask, dll_ask, db_off=None):
    if n_days < 14:
        return "NOT TRIGGERED"
    if db_ask["hi"] is not None and db_ask["hi"] < 0 and dll_ask["hi"] is not None and dll_ask["hi"] < 0:
        if db_off is not None and db_off["hi"] is not None and db_off["hi"] < 0:
            return "PASS"
        return "OPEN (ask<0, off spans 0)"
    if db_off is not None and db_off["hi"] is not None and db_off["hi"] < 0:
        if db_ask["lo"] is not None and db_ask["lo"] > 0:
            return "BEAT_OFF / FAIL_ASK"
        return "BEAT_OFF / OPEN_ASK"
    if db_ask["lo"] is not None and db_ask["lo"] > 0:
        return "FAIL"
    return "OPEN"


def fit_hetero_gauss(resid, X):
    """Gaussian MLE for log(sd) = X @ beta."""
    r = np.asarray(resid, float)
    s0 = np.log(max(np.std(r), 1.0))
    init = np.zeros(X.shape[1])
    init[0] = s0

    def nll(beta):
        log_sd = np.clip(X @ beta, np.log(1.0), np.log(60.0))
        sd = np.exp(log_sd)
        return float(np.mean(log_sd + 0.5 * (r / sd) ** 2))

    res = minimize(nll, init, method="BFGS")
    return res.x, float(res.fun), bool(res.success)


def fit_t_global(z):
    """Student-t MLE on standardized residuals for (scale_k, df)."""
    z = np.asarray(z, float)

    def nll(params):
        log_k, log_df_m = params
        k = np.exp(np.clip(log_k, np.log(0.5), np.log(2.0)))
        df = 2.5 + np.exp(np.clip(log_df_m, -6.0, np.log(197.5)))
        return float(-np.mean(student_t.logpdf(z, df=df, loc=0.0, scale=k)))

    res = minimize(nll, [0.0, np.log(15.0)], method="Nelder-Mead", options=dict(maxiter=2000))
    log_k, log_df_m = res.x
    k = float(np.exp(np.clip(log_k, np.log(0.5), np.log(2.0))))
    df = float(2.5 + np.exp(np.clip(log_df_m, -6.0, np.log(197.5))))
    return k, df, float(res.fun), bool(res.success)


def fit_hetero_t(resid, X):
    """Joint Student-t MLE for log(scale) = X @ beta and df in [2.5, 200]."""
    r = np.asarray(resid, float)
    bg, _, _ = fit_hetero_gauss(r, X)
    init = np.concatenate([bg, [np.log(15.0)]])

    def nll(params):
        beta = params[:-1]
        log_df_m = params[-1]
        log_sc = np.clip(X @ beta, np.log(1.0), np.log(60.0))
        sc = np.exp(log_sc)
        df = 2.5 + np.exp(np.clip(log_df_m, -6.0, np.log(197.5)))
        return float(-np.mean(student_t.logpdf(r, df=df, loc=0.0, scale=sc)))

    res = minimize(nll, init, method="BFGS", options=dict(maxiter=500))
    beta = res.x[:-1]
    df = float(2.5 + np.exp(np.clip(res.x[-1], -6.0, np.log(197.5))))
    return beta, df, float(res.fun), bool(res.success)


def make_design(df, kind, stats):
    early = (df["min_games"].astype(float) < 5).astype(float).to_numpy()
    mg_scaled = np.clip(df["min_games"].astype(float).to_numpy(), 0.0, 15.0) / 15.0
    if kind == "total":
        cov = (df["raw_total"].astype(float).to_numpy() - stats["mu"]) / stats["sd"]
    else:
        cov = (np.abs(df["raw_margin"].astype(float).to_numpy()) - stats["mu"]) / stats["sd"]
    return np.column_stack([np.ones(len(df)), early, cov, mg_scaled])


def eval_actuals_target(df27, y_col, preds_dict):
    y = df27[y_col].to_numpy(float)
    mg = df27["min_games"].to_numpy(float)
    nll0 = preds_dict["C0"]["nll"]
    out = {}
    for name, d in preds_dict.items():
        nll = d["nll"]
        diff = nll - nll0
        # z-score diagnostics (using scale/sd)
        z = (y - d["mean"]) / d["sd"]
        row = dict(
            n=int(len(y)),
            mean_nll=float(np.mean(nll)),
            d_nll_vs_c0=float(np.mean(diff)),
            d_nll_se=float(np.std(diff, ddof=1) / np.sqrt(len(diff))) if len(diff) > 1 else None,
            var_z=float(np.var(z, ddof=1)),
            sd_z=float(np.std(z, ddof=1)),
            mean_err=float(np.mean(y - d["mean"])),
            emp_sd=float(np.std(y - d["mean"], ddof=1)),
            mean_pred_sd=float(np.mean(d["sd"])),
        )
        # By min_games bucket
        buckets = {}
        for blabel, mask in [("0-4", mg < 5), ("5-8", (mg >= 5) & (mg <= 8)), ("9+", mg >= 9)]:
            if mask.sum() >= 5:
                buckets[blabel] = dict(
                    n=int(mask.sum()),
                    emp_sd=float(np.std((y - d["mean"])[mask], ddof=1)),
                    pred_sd=float(np.mean(d["sd"][mask])),
                    var_z=float(np.var(z[mask], ddof=1)),
                    mean_nll=float(np.mean(nll[mask])),
                )
        row["by_min_games"] = buckets
        # By predicted-SD tercile (when varying)
        if name in ("C1", "C3"):
            qs = np.quantile(d["sd"], [1/3, 2/3])
            tercs = {}
            for tlabel, mask in [
                ("low", d["sd"] <= qs[0]),
                ("mid", (d["sd"] > qs[0]) & (d["sd"] <= qs[1])),
                ("high", d["sd"] > qs[1]),
            ]:
                if mask.sum() >= 5:
                    tercs[tlabel] = dict(
                        n=int(mask.sum()),
                        pred_sd=float(np.mean(d["sd"][mask])),
                        emp_sd=float(np.std((y - d["mean"])[mask], ddof=1)),
                    )
            row["by_pred_sd_tercile"] = tercs
        out[name] = row
    return out


def main():
    cal = json.loads((ROOT / "data/cbb/production_calibration.json").read_text())
    feat_path = ROOT / "research/ncaab/capture/forecast_scratch/features.parquet"
    need = ["game_id", "season", "start_utc", "final", "neutral", "raw_margin", "raw_total",
            "predicted_tempo", "min_games", "h1_margin", "h1_total"]
    ff = pd.read_parquet(feat_path, columns=need)
    ff = ff[ff["final"].astype(bool)].dropna(
        subset=["raw_margin", "raw_total", "min_games", "predicted_tempo", "neutral", "h1_margin", "h1_total"]
    ).copy()
    ff["neutral_f"] = ff["neutral"].astype(float)
    ff["start_dt"] = pd.to_datetime(ff["start_utc"], utc=True)
    ff["date_pt"] = ff["start_dt"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")

    # Apply official calibration parameters
    for tgt, col in [("h1_margin", "raw_margin"), ("h1_total", "raw_total")]:
        t = cal["targets"][tgt]
        ff[f"mean_{tgt}"] = t["intercept"] + t["slope"] * ff[col].astype(float)
        ff[f"sd_{tgt}"] = np.where(
            ff["min_games"].astype(float) < 5,
            t["residual_groups"]["early"]["sd"],
            t["residual_groups"]["regular"]["sd"],
        )

    train = ff[ff["season"].isin([2024, 2025, 2026])].copy()
    test27 = ff[ff["season"] == 2027].copy()
    print(f"Loaded features.parquet: train_2426={len(train)}, test_2027={len(test27)}")

    # Standardization stats strictly from 2024-2026
    cov_stats = {
        "total": dict(mu=float(train["raw_total"].mean()), sd=float(train["raw_total"].std(ddof=0))),
        "margin": dict(mu=float(train["raw_margin"].abs().mean()), sd=float(train["raw_margin"].abs().std(ddof=0))),
    }

    fits = {}
    eval_a = {}

    for tgt, kind in [("h1_total", "total"), ("h1_margin", "margin")]:
        r_tr = (train[tgt] - train[f"mean_{tgt}"]).to_numpy(float)
        sd0_tr = train[f"sd_{tgt}"].to_numpy(float)
        X_tr = make_design(train, kind, cov_stats[kind])
        X_27 = make_design(test27, kind, cov_stats[kind])

        # C1: Heteroskedastic Gaussian
        beta_g, nll_g, ok_g = fit_hetero_gauss(r_tr, X_tr)
        # C2: Student-t homoskedastic (scaled official SD)
        k_t, df_t, nll_t, ok_t = fit_t_global(r_tr / sd0_tr)
        # C3: Heteroskedastic Student-t
        beta_ht, df_ht, nll_ht, ok_ht = fit_hetero_t(r_tr, X_tr)

        # C4: Covariate mean + official early/regular SDs recomputed on 2024-2026
        if kind == "total":
            Xm_tr = np.column_stack([np.ones(len(train)), train["raw_total"].to_numpy(float),
                                     train["predicted_tempo"].to_numpy(float), train["neutral_f"].to_numpy(float)])
            Xm_27 = np.column_stack([np.ones(len(test27)), test27["raw_total"].to_numpy(float),
                                     test27["predicted_tempo"].to_numpy(float), test27["neutral_f"].to_numpy(float)])
            mcols = ["intercept", "raw_total", "predicted_tempo", "neutral"]
        else:
            rm_tr = train["raw_margin"].to_numpy(float)
            ne_tr = train["neutral_f"].to_numpy(float)
            rm_27 = test27["raw_margin"].to_numpy(float)
            ne_27 = test27["neutral_f"].to_numpy(float)
            Xm_tr = np.column_stack([np.ones(len(train)), rm_tr, ne_tr, rm_tr * ne_tr])
            Xm_27 = np.column_stack([np.ones(len(test27)), rm_27, ne_27, rm_27 * ne_27])
            mcols = ["intercept", "raw_margin", "neutral", "raw_margin_x_neutral"]
        y_tr = train[tgt].to_numpy(float)
        bm, *_ = np.linalg.lstsq(Xm_tr, y_tr, rcond=None)
        r4_tr = y_tr - Xm_tr @ bm
        early_tr = train["min_games"].to_numpy(float) < 5
        sd4_early = float(np.std(r4_tr[early_tr], ddof=1))
        sd4_reg = float(np.std(r4_tr[~early_tr], ddof=1))

        fits[tgt] = dict(
            cov_stats=cov_stats[kind],
            C1_hetero_gauss=dict(beta=beta_g.tolist(), cols=["intercept", "early_lt5", "z_cov", "mg_cap15"], nll=nll_g, ok=ok_g),
            C2_student_t=dict(scale_k=k_t, df=df_t, nll=nll_t, ok=ok_t),
            C3_hetero_t=dict(beta=beta_ht.tolist(), df=df_ht, cols=["intercept", "early_lt5", "z_cov", "mg_cap15"], nll=nll_ht, ok=ok_ht),
            C4_cov_mean=dict(beta=bm.tolist(), cols=mcols, sd_early=sd4_early, sd_regular=sd4_reg),
        )

        # Eval A on 2027 actuals
        y27 = test27[tgt].to_numpy(float)
        m0_27 = test27[f"mean_{tgt}"].to_numpy(float)
        s0_27 = test27[f"sd_{tgt}"].to_numpy(float)
        s1_27 = np.exp(np.clip(X_27 @ beta_g, np.log(1.0), np.log(60.0)))
        s2_27 = s0_27 * k_t
        s3_27 = np.exp(np.clip(X_27 @ beta_ht, np.log(1.0), np.log(60.0)))
        m4_27 = Xm_27 @ bm
        s4_27 = np.where(test27["min_games"].to_numpy(float) < 5, sd4_early, sd4_reg)

        preds27 = {
            "C0": dict(mean=m0_27, sd=s0_27, nll=discrete_nll_norm(y27, m0_27, s0_27)),
            "C1": dict(mean=m0_27, sd=s1_27, nll=discrete_nll_norm(y27, m0_27, s1_27)),
            "C2": dict(mean=m0_27, sd=s2_27 * np.sqrt(df_t / (df_t - 2.0)), nll=discrete_nll_t(y27, m0_27, s2_27, df_t)),
            "C3": dict(mean=m0_27, sd=s3_27 * np.sqrt(df_ht / (df_ht - 2.0)), nll=discrete_nll_t(y27, m0_27, s3_27, df_ht)),
            "C4": dict(mean=m4_27, sd=s4_27, nll=discrete_nll_norm(y27, m4_27, s4_27)),
        }
        eval_a[tgt] = eval_actuals_target(test27, tgt, preds27)

    # Also evaluate 2027 actuals on strictly 2027 pre-tip Kalshi slice vs all 2027 later
    # Eval B: Real pre-tip Kalshi asks (lag_min <= 60)
    s = pd.read_parquet(ROOT / "research/ncaab/capture/settled_last_pretip.parquet")
    s = s[s["series"].isin(["KXNCAAMB1H", "KXNCAAMB1HSPREAD", "KXNCAAMB1HTOTAL"])].copy()
    g = pd.read_parquet(ROOT / "data/cbb/games.parquet")[["game_id", "start_utc", "final", "neutral"]]
    m = s.merge(g, on="game_id", how="left")
    m = m[m["final"].astype(bool)].copy()
    m["obs_dt"] = pd.to_datetime(m["observed_at"], utc=True)
    m["start_dt"] = pd.to_datetime(m["start_utc"], utc=True)
    m["lag_min"] = (m["start_dt"] - m["obs_dt"]).dt.total_seconds() / 60.0
    m["date_pt"] = m["start_dt"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    m = m[(m["lag_min"] >= 0) & (m["lag_min"] <= 60)].copy()

    # Latest pre-tip forecast per game
    fs = sorted(glob.glob(str(ROOT / "research/ncaab/capture/forecasts/forecast_*.parquet")))
    fc_cols = ["game_id", "forecast_created_at", "raw_margin", "raw_total", "predicted_tempo",
               "min_games", "neutral", "mean_h1_margin", "sd_h1_margin", "mean_h1_total", "sd_h1_total",
               "p_home_h1_win", "p_away_h1_win", "p_h1_tie"]
    fc = pd.concat([pd.read_parquet(f, columns=fc_cols) for f in fs], ignore_index=True)
    fc["fc_dt"] = pd.to_datetime(fc["forecast_created_at"], utc=True)
    fc = fc.merge(g[["game_id", "start_utc"]], on="game_id", how="left")
    fc["start_dt"] = pd.to_datetime(fc["start_utc"], utc=True)
    fc_pre = (
        fc[fc["fc_dt"] < fc["start_dt"]]
        .sort_values("fc_dt")
        .groupby("game_id", as_index=False)
        .last()
        .drop(columns=["start_utc", "start_dt"])
    )
    m = m.merge(fc_pre.drop(columns=["neutral"]), on="game_id", how="left")
    m["neutral_f"] = m["neutral"].astype(float)
    m = m.dropna(subset=["raw_margin", "raw_total", "min_games", "predicted_tempo", "neutral_f", "ya", "outcome"]).copy()

    # Per-game-series median strike for alt rung slice
    med = m.groupby(["series", "game_id"])["strike"].transform("median")
    m["dist_from_med"] = (m["strike"] - med).abs()

    # Compute probabilities for C0..C4
    eval_b = {}
    for ser, tgt, kind in [
        ("KXNCAAMB1HTOTAL", "h1_total", "total"),
        ("KXNCAAMB1HSPREAD", "h1_margin", "margin"),
        ("KXNCAAMB1H", "h1_margin", "margin"),
    ]:
        sub = m[m["series"] == ser].copy()
        if sub.empty:
            continue
        X = make_design(sub, kind, cov_stats[kind])
        m0 = sub[f"mean_{tgt}"].to_numpy(float)
        s0 = sub[f"sd_{tgt}"].to_numpy(float)
        f = fits[tgt]
        s1 = np.exp(np.clip(X @ np.array(f["C1_hetero_gauss"]["beta"]), np.log(1.0), np.log(60.0)))
        k2, df2 = f["C2_student_t"]["scale_k"], f["C2_student_t"]["df"]
        s2 = s0 * k2
        s3 = np.exp(np.clip(X @ np.array(f["C3_hetero_t"]["beta"]), np.log(1.0), np.log(60.0)))
        df3 = f["C3_hetero_t"]["df"]
        bm = np.array(f["C4_cov_mean"]["beta"])
        if kind == "total":
            Xm = np.column_stack([np.ones(len(sub)), sub["raw_total"].to_numpy(float),
                                  sub["predicted_tempo"].to_numpy(float), sub["neutral_f"].to_numpy(float)])
        else:
            rm = sub["raw_margin"].to_numpy(float)
            ne = sub["neutral_f"].to_numpy(float)
            Xm = np.column_stack([np.ones(len(sub)), rm, ne, rm * ne])
        m4 = Xm @ bm
        s4 = np.where(sub["min_games"].to_numpy(float) < 5, f["C4_cov_mean"]["sd_early"], f["C4_cov_mean"]["sd_regular"])

        if ser in ("KXNCAAMB1HTOTAL", "KXNCAAMB1HSPREAD"):
            sgn = sub["side"].to_numpy(float) if ser == "KXNCAAMB1HSPREAD" else np.ones(len(sub))
            stk = sub["strike"].to_numpy(float)
            sub["p_C0"] = gt_probability(sgn * m0, s0, stk, no_ties=False)
            sub["p_C1"] = gt_probability(sgn * m0, s1, stk, no_ties=False)
            sub["p_C2"] = gt_prob_t(sgn * m0, s2, df2, stk)
            sub["p_C3"] = gt_prob_t(sgn * m0, s3, df3, stk)
            sub["p_C4"] = gt_probability(sgn * m4, s4, stk, no_ties=False)
        else:
            is_tie = sub["ticker"].str.endswith("-TIE").to_numpy()
            sgn = sub["side"].to_numpy(float)
            for cname, mn, sc, df in [
                ("C0", m0, s0, None), ("C1", m0, s1, None),
                ("C2", m0, s2, df2), ("C3", m0, s3, df3), ("C4", m4, s4, None)
            ]:
                if df is None:
                    pw = gt_probability(sgn * mn, sc, 0.0, no_ties=False)
                    pt = eq_probability(mn, sc, 0.0, no_ties=False)
                else:
                    pw = gt_prob_t(sgn * mn, sc, df, 0.0)
                    pt = eq_prob_t(mn, sc, df, 0.0)
                sub[f"p_{cname}"] = np.where(is_tie, pt, pw)

        def score_slice(sl, sl_name):
            if sl.empty:
                return None
            y = sl["outcome"].to_numpy(float)
            ya = sl["ya"].to_numpy(float)
            p0 = sl["p_C0"].to_numpy(float)
            n_days = int(sl["date_pt"].nunique())
            n_games = int(sl["game_id"].nunique())
            res = dict(slice=sl_name, n=int(len(sl)), games=n_games, days=n_days, models={})
            for cname in ["C0", "C1", "C2", "C3", "C4"]:
                pc = sl[f"p_{cname}"].to_numpy(float)
                tmp = sl[["game_id"]].copy()
                tmp["db_ask"] = brier(pc, y) - brier(ya, y)
                tmp["dll_ask"] = logloss(pc, y) - logloss(ya, y)
                tmp["db_off"] = brier(pc, y) - brier(p0, y)
                tmp["dll_off"] = logloss(pc, y) - logloss(p0, y)
                dba = cluster_boot(tmp, "db_ask")
                dla = cluster_boot(tmp, "dll_ask")
                dbo = cluster_boot(tmp, "db_off") if cname != "C0" else dict(mean=0.0, lo=0.0, hi=0.0)
                dlo = cluster_boot(tmp, "dll_off") if cname != "C0" else dict(mean=0.0, lo=0.0, hi=0.0)
                res["models"][cname] = dict(
                    d_brier_ask=dba, d_ll_ask=dla, d_brier_off=dbo, d_ll_off=dlo,
                    verdict=verdict_ask(n_days, dba, dla, dbo if cname != "C0" else None),
                )
            return res

        ser_out = {"all": score_slice(sub, "all")}
        if ser != "KXNCAAMB1H":
            ser_out["alt_ge2"] = score_slice(sub[sub["dist_from_med"] >= 2.0], "alt_ge2")
            ser_out["tail_15"] = score_slice(sub[(sub["ya"] <= 0.15) | (sub["ya"] >= 0.85)], "tail_15")
            ser_out["sens_01_99"] = score_slice(sub[(sub["ya"] > 0.01) & (sub["ya"] < 0.99)], "sens_01_99")
            # Early/late PT date split
            dates = sorted(sub["date_pt"].unique())
            mid = dates[len(dates) // 2]
            ser_out["early_half"] = score_slice(sub[sub["date_pt"] < mid], f"date<{mid}")
            ser_out["late_half"] = score_slice(sub[sub["date_pt"] >= mid], f"date>={mid}")
        else:
            ser_out["sens_01_99"] = score_slice(sub[(sub["ya"] > 0.01) & (sub["ya"] < 0.99)], "sens_01_99")
        eval_b[ser] = ser_out

    out = dict(
        prereg="research/ncaab/h1_calib/PREREG.md",
        seed=SEED,
        n_boot=B,
        train_n=int(len(train)),
        test27_n=int(len(test27)),
        fits=fits,
        eval_a_2027_actuals=eval_a,
        eval_b_kalshi_ask=eval_b,
    )
    out_path = HERE / "results_20261223.json"
    out_path.write_text(json.dumps(out, indent=2))
    print(f"Wrote {out_path}")

    # Concise stdout summary
    print("=== FITS (2024-2026) ===")
    for tgt, f in fits.items():
        print(f"  {tgt}:")
        print(f"    C1 hetero_gauss beta={np.round(f['C1_hetero_gauss']['beta'], 4).tolist()}")
        print(f"    C2 student_t k={f['C2_student_t']['scale_k']:.4f}, df={f['C2_student_t']['df']:.2f}")
        print(f"    C3 hetero_t beta={np.round(f['C3_hetero_t']['beta'], 4).tolist()}, df={f['C3_hetero_t']['df']:.2f}")
        print(f"    C4 cov_mean beta={np.round(f['C4_cov_mean']['beta'], 4).tolist()}, sd_early={f['C4_cov_mean']['sd_early']:.3f}, sd_reg={f['C4_cov_mean']['sd_regular']:.3f}")

    print("=== EVAL A: 2027 ACTUALS ===")
    for tgt, res in eval_a.items():
        print(f"  {tgt} (n={res['C0']['n']}):")
        for cn, r in res.items():
            print(f"    {cn}: NLL={r['mean_nll']:.5f} (d={r['d_nll_vs_c0']:+.5f} SE={r['d_nll_se']:.5f}) var_z={r['var_z']:.3f} emp_sd={r['emp_sd']:.2f} pred_sd={r['mean_pred_sd']:.2f}")

    print("=== EVAL B: KALSHI ASKS (all) ===")
    for ser, d in eval_b.items():
        a = d["all"]
        print(f"  {ser} (n={a['n']}, g={a['games']}, d={a['days']}):")
        for cn, r in a["models"].items():
            print(f"    {cn}: dB_ask={r['d_brier_ask']['mean']:+.5f} [{r['d_brier_ask']['lo']:+.5f},{r['d_brier_ask']['hi']:+.5f}] | dLL_ask={r['d_ll_ask']['mean']:+.5f} | dB_off={r['d_brier_off']['mean']:+.5f} [{r['d_brier_off']['lo']:+.5f},{r['d_brier_off']['hi']:+.5f}] -> {r['verdict']}")

if __name__ == "__main__":
    main()
