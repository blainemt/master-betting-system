#!/usr/bin/env python3
"""Score preregistered 1H markets & alt lines vs real Kalshi asks (PREREG_1H_ALTS_VS_KALSHI_ASK.md).

Paper only. Read-only on data/cbb and research/ncaab/capture.
Outputs: research/ncaab/h1_look/results_20261222.json and summary stdout.
"""
import glob, json, sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "research/cbb"))
from model import gt_probability
sys.path.insert(0, str(ROOT / "research/cbb_track_2026-11-30"))
from fit_eval import rest_flags

SEED = 20261222
B = 2000
FEE = 0.07


def brier(p, y):
    return (p - y) ** 2


def logloss(p, y):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def cluster_boot(df, col, b=B, seed=SEED):
    """Game-clustered bootstrap mean and 95% CI."""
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


def cluster_ols_slope(df, xcol, ycol, b=B, seed=SEED):
    """One row per game OLS slope of y on x with game-level bootstrap 95% CI."""
    d = df.drop_duplicates("game_id")[[xcol, ycol]].dropna()
    if len(d) < 10:
        return dict(n_games=int(len(d)), slope=None, lo=None, hi=None)
    x = d[xcol].to_numpy(float)
    y = d[ycol].to_numpy(float)
    rng = np.random.default_rng(seed)
    def sl(xx, yy):
        vx = np.var(xx)
        return float(np.cov(xx, yy, ddof=0)[0, 1] / vx) if vx > 1e-12 else 0.0
    obs = sl(x, y)
    idx = rng.integers(0, len(x), size=(b, len(x)))
    boots = np.array([sl(x[i], y[i]) for i in idx])
    lo, hi = np.quantile(boots, [0.025, 0.975])
    return dict(n_games=int(len(d)), slope=obs, lo=float(lo), hi=float(hi))


def fit_ols_prior(train_df, x_raw, x_fac, y_col):
    d = train_df[[x_raw, x_fac, y_col]].dropna()
    X = np.column_stack([np.ones(len(d)), d[x_raw].to_numpy(float), d[x_fac].to_numpy(float)])
    y = d[y_col].to_numpy(float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return dict(n_train=int(len(d)), a=float(beta[0]), b=float(beta[1]), c=float(beta[2]))


def verdict(n_days, d_brier_ask, d_ll_ask, d_brier_off=None):
    if n_days < 14:
        return "NOT TRIGGERED"
    if d_brier_ask["hi"] is not None and d_brier_ask["hi"] < 0 and d_ll_ask["hi"] is not None and d_ll_ask["hi"] < 0:
        if d_brier_off is None or (d_brier_off["hi"] is not None and d_brier_off["hi"] < 0):
            return "PASS"
    if d_brier_ask["lo"] is not None and d_brier_ask["lo"] > 0:
        return "FAIL"
    return "OPEN"


def summarize_prob(df, p_cand, p_off, label, is_factor=False):
    d = df.copy()
    d = d[d[p_cand].notna() & d[p_off].notna() & d["ya"].notna() & d["outcome"].notna()].copy()
    if d.empty:
        return dict(label=label, n=0, games=0, n_days=0, verdict="NO DATA")
    y = d["outcome"].to_numpy(float)
    pa = d["ya"].to_numpy(float)
    po = d[p_off].to_numpy(float)
    pc = d[p_cand].to_numpy(float)
    d["d_brier_ask"] = brier(pc, y) - brier(pa, y)
    d["d_ll_ask"] = logloss(pc, y) - logloss(pa, y)
    d["d_brier_off"] = brier(pc, y) - brier(po, y)
    d["d_ll_off"] = logloss(pc, y) - logloss(po, y)
    nd = int(d["pt_date"].nunique())
    dba = cluster_boot(d, "d_brier_ask")
    dla = cluster_boot(d, "d_ll_ask")
    dbo = cluster_boot(d, "d_brier_off") if is_factor else None
    dlo = cluster_boot(d, "d_ll_off") if is_factor else None
    return dict(
        label=label,
        n=int(len(d)),
        games=int(d["game_id"].nunique()),
        n_days=nd,
        mean_ask=float(pa.mean()),
        mean_p_cand=float(pc.mean()),
        hit=float(y.mean()),
        median_lag_min=float(d["lag_min"].median()),
        d_brier_ask=dba,
        d_ll_ask=dla,
        d_brier_off=dbo,
        d_ll_off=dlo,
        verdict=verdict(nd, dba, dla, dbo),
    )


def summarize_roi(df, label):
    out = dict(label=label)
    for side_name, a_col, y_col in [
        ("YES", "ya", "outcome"),
        ("NO", "no_ask", "no_outcome"),
    ]:
        d = df[df[a_col].notna() & df[y_col].notna()].copy()
        d = d[(d[a_col] >= 0.01) & (d[a_col] <= 0.99)].copy()
        if d.empty:
            out[side_name] = dict(n=0)
            continue
        a = d[a_col].to_numpy(float)
        y = d[y_col].to_numpy(float)
        d["r"] = (y - a - FEE * a * (1.0 - a)) * 100.0
        rb = cluster_boot(d, "r")
        out[side_name] = dict(
            n=int(len(d)),
            games=int(d["game_id"].nunique()),
            n_days=int(d["pt_date"].nunique()),
            mean_ask=float(a.mean()),
            hit=float(y.mean()),
            r_cents=rb,
        )
    return out


def main():
    s = pd.read_parquet(ROOT / "research/ncaab/capture/settled_last_pretip.parquet")
    s = s[s["series"].isin(["KXNCAAMB1H", "KXNCAAMB1HSPREAD", "KXNCAAMB1HTOTAL"])].copy()

    g = pd.read_parquet(ROOT / "data/cbb/games.parquet")[
        ["game_id", "season", "start_utc", "state", "final", "home_h1", "away_h1", "home_score", "away_score"]
    ]
    m = s.merge(g, on="game_id", how="left")
    m["obs"] = pd.to_datetime(m["observed_at"], utc=True)
    m["start"] = pd.to_datetime(m["start_utc"], utc=True)
    m["lag_min"] = (m["start"] - m["obs"]).dt.total_seconds() / 60.0
    m["pt_date"] = m["start"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    m["no_ask"] = np.where(m["yb"].notna(), 1.0 - m["yb"].astype(float), np.nan)
    m["no_outcome"] = np.where(m["outcome"].notna(), 1.0 - m["outcome"].astype(float), np.nan)
    m["actual_h1_margin"] = m["home_h1"].astype(float) - m["away_h1"].astype(float)
    m["actual_h1_total"] = m["home_h1"].astype(float) + m["away_h1"].astype(float)

    # Latest pre-tip forecasts
    fs = sorted(glob.glob(str(ROOT / "research/ncaab/capture/forecasts/forecast_*.parquet")))
    fc_cols = [
        "game_id", "forecast_created_at", "raw_margin", "raw_total",
        "mean_h1_margin", "sd_h1_margin", "mean_h1_total", "sd_h1_total",
        "p_home_h1_win", "p_away_h1_win", "p_h1_tie",
    ]
    fc = pd.concat([pd.read_parquet(f, columns=fc_cols) for f in fs], ignore_index=True)
    fc["fc_at"] = pd.to_datetime(fc["forecast_created_at"], utc=True)
    fc = fc.merge(g[["game_id", "start_utc"]], on="game_id", how="left")
    fc["start"] = pd.to_datetime(fc["start_utc"], utc=True)
    fc_pre = (
        fc[fc["fc_at"] < fc["start"]]
        .sort_values("fc_at")
        .groupby("game_id", as_index=False)
        .last()
        .drop(columns=["start_utc", "start"])
    )
    m = m.merge(fc_pre, on="game_id", how="left")

    # Factors (strictly as-of, leak-free from coaching_pace_look) + rest_flags (exact match to score_factor_looks.py)
    ff = pd.read_parquet(ROOT / "research/ncaab/coaching_pace_look/factor_frame_form_travel.parquet")
    feat = pd.read_parquet(ROOT / "research/ncaab/capture/forecast_scratch/features.parquet")[["game_id", "raw_total", "raw_margin"]]
    g_rest_in = pd.read_parquet(ROOT / "data/cbb/games.parquet")[["game_id", "season", "start_utc", "home_id", "away_id"]]
    g_rest_in = g_rest_in[g_rest_in["season"] >= 2024].copy()
    g_rest_in["start_utc"] = pd.to_datetime(g_rest_in["start_utc"], utc=True)
    rest = rest_flags(g_rest_in[["game_id", "start_utc", "home_id", "away_id"]])
    rest["fatigue_rest"] = np.where(
        rest["home_rest_days"].notna() & rest["away_rest_days"].notna(),
        rest["home_rest_days"].clip(upper=30) - rest["away_rest_days"].clip(upper=30),
        np.nan,
    )
    ff = ff.drop(columns=[c for c in ["raw_total", "raw_margin", "fatigue_rest"] if c in ff.columns])
    ff = ff.merge(feat, on="game_id", how="left").merge(rest[["game_id", "fatigue_rest"]], on="game_id", how="left")
    ff["actual_h1_total"] = ff["home_h1"].astype(float) + ff["away_h1"].astype(float)
    ff["actual_h1_margin"] = ff["home_h1"].astype(float) - ff["away_h1"].astype(float)
    train_2426 = ff[ff["season"].isin([2024, 2025, 2026]) & ff["final"].astype(bool)].copy()

    m = m.merge(
        ff[["game_id", "coaching_pace", "coaching_foul_tendency", "fatigue_rest", "form_l3"]],
        on="game_id", how="left",
    )

    # Official 1H probabilities
    p_off = np.full(len(m), np.nan)
    is_1h = m["series"] == "KXNCAAMB1H"
    is_tie = is_1h & m["ticker"].str.endswith("-TIE")
    is_h1_h = is_1h & (~is_tie) & (m["side"] == 1.0)
    is_h1_a = is_1h & (~is_tie) & (m["side"] == -1.0)
    p_off[is_tie] = m.loc[is_tie, "p_h1_tie"].to_numpy(float)
    p_off[is_h1_h] = m.loc[is_h1_h, "p_home_h1_win"].to_numpy(float)
    p_off[is_h1_a] = m.loc[is_h1_a, "p_away_h1_win"].to_numpy(float)

    is_sp = m["series"] == "KXNCAAMB1HSPREAD"
    p_off[is_sp] = gt_probability(
        m.loc[is_sp, "side"].to_numpy(float) * m.loc[is_sp, "mean_h1_margin"].to_numpy(float),
        m.loc[is_sp, "sd_h1_margin"].to_numpy(float),
        m.loc[is_sp, "strike"].to_numpy(float),
        no_ties=False,
    )

    is_tot = m["series"] == "KXNCAAMB1HTOTAL"
    p_off[is_tot] = gt_probability(
        m.loc[is_tot, "mean_h1_total"].to_numpy(float),
        m.loc[is_tot, "sd_h1_total"].to_numpy(float),
        m.loc[is_tot, "strike"].to_numpy(float),
        no_ties=False,
    )
    m["p_off"] = p_off

    # Alt rung distance from per-game median strike
    med_strike = m.groupby(["series", "game_id"])["strike"].transform("median")
    m["dist_from_med"] = (m["strike"] - med_strike).abs()

    # Check KXNCAAMB1H probability sum sanity (home + away + tie == 1.0)
    h1_sanity = m[is_1h & m["p_off"].notna()].groupby("game_id")["p_off"].sum()
    sanity = dict(
        h1_prob_sum_min=float(h1_sanity.min()) if len(h1_sanity) else None,
        h1_prob_sum_max=float(h1_sanity.max()) if len(h1_sanity) else None,
        h1_games_checked=int(len(h1_sanity)),
    )

    # Fit isolated 2024-2026 OLS for each preregistered factor
    coefs = {}
    for name, ser, x_raw, x_fac, y_col, sd_col, use_side in [
        ("coaching_pace", "KXNCAAMB1HTOTAL", "raw_total", "coaching_pace", "actual_h1_total", "sd_h1_total", False),
        ("coaching_foul_tendency", "KXNCAAMB1HTOTAL", "raw_total", "coaching_foul_tendency", "actual_h1_total", "sd_h1_total", False),
        ("form_l3_total", "KXNCAAMB1HTOTAL", "raw_total", "form_l3", "actual_h1_total", "sd_h1_total", False),
        ("fatigue_rest", "KXNCAAMB1HSPREAD", "raw_margin", "fatigue_rest", "actual_h1_margin", "sd_h1_margin", True),
        ("form_l3_spread", "KXNCAAMB1HSPREAD", "raw_margin", "form_l3", "actual_h1_margin", "sd_h1_margin", True),
    ]:
        if x_fac not in train_2426.columns:
            coefs[name] = dict(error=f"missing {x_fac}")
            continue
        cf = fit_ols_prior(train_2426, x_raw, x_fac, y_col)
        coefs[name] = cf
        pcol = f"p_{name}"
        m[pcol] = np.nan
        mask = (m["series"] == ser) & m[x_raw].notna() & m[x_fac].notna() & m[sd_col].notna()
        if mask.any():
            adj = cf["a"] + cf["b"] * m.loc[mask, x_raw].to_numpy(float) + cf["c"] * m.loc[mask, x_fac].to_numpy(float)
            if use_side:
                adj = m.loc[mask, "side"].to_numpy(float) * adj
            m.loc[mask, pcol] = gt_probability(
                adj,
                m.loc[mask, sd_col].to_numpy(float),
                m.loc[mask, "strike"].to_numpy(float),
                no_ties=False,
            )

    # Residual columns for vs-actuals slopes on 2027 OOS games
    m["resid_h1_total"] = m["actual_h1_total"] - m["mean_h1_total"]
    m["resid_h1_margin"] = m["actual_h1_margin"] - m["mean_h1_margin"]

    fresh = m[m["lag_min"] <= 60].copy()
    fresh_mid = fresh[(fresh["ya"] > 0.01) & (fresh["ya"] < 0.99)].copy()

    results = dict(
        prereg="research/ncaab/PREREG_1H_ALTS_VS_KALSHI_ASK.md",
        sanity=sanity,
        coefs_2024_2026=coefs,
        H0_baseline_fresh=[],
        H0_alt_ge2_fresh=[],
        H0_sens_mid_ya=[],
        H0_sens_all_pretip=[],
        H1_H2_factors_fresh=[],
        H1_H2_alt_ge2_fresh=[],
        H3_roi_fresh=[],
    )

    for ser in ["KXNCAAMB1H", "KXNCAAMB1HSPREAD", "KXNCAAMB1HTOTAL"]:
        results["H0_baseline_fresh"].append(summarize_prob(fresh[fresh["series"] == ser], "p_off", "p_off", f"{ser} official (lag<=60m)"))
        results["H0_sens_mid_ya"].append(summarize_prob(fresh_mid[fresh_mid["series"] == ser], "p_off", "p_off", f"{ser} official (0.01<ya<0.99)"))
        results["H0_sens_all_pretip"].append(summarize_prob(m[m["series"] == ser], "p_off", "p_off", f"{ser} official (all pretip)"))
        results["H3_roi_fresh"].append(summarize_roi(fresh[fresh["series"] == ser], f"{ser} (lag<=60m)"))
        if ser in ("KXNCAAMB1HSPREAD", "KXNCAAMB1HTOTAL"):
            results["H0_alt_ge2_fresh"].append(
                summarize_prob(fresh[(fresh["series"] == ser) & (fresh["dist_from_med"] >= 2.0)], "p_off", "p_off", f"{ser} alt>=2pts official")
            )

    for name, ser, x_fac, resid_col in [
        ("coaching_pace", "KXNCAAMB1HTOTAL", "coaching_pace", "resid_h1_total"),
        ("coaching_foul_tendency", "KXNCAAMB1HTOTAL", "coaching_foul_tendency", "resid_h1_total"),
        ("form_l3_total", "KXNCAAMB1HTOTAL", "form_l3", "resid_h1_total"),
        ("fatigue_rest", "KXNCAAMB1HSPREAD", "fatigue_rest", "resid_h1_margin"),
        ("form_l3_spread", "KXNCAAMB1HSPREAD", "form_l3", "resid_h1_margin"),
    ]:
        pcol = f"p_{name}"
        if pcol not in fresh.columns:
            continue
        sub = fresh[fresh["series"] == ser]
        r = summarize_prob(sub, pcol, "p_off", f"{name} on {ser} (lag<=60m)", is_factor=True)
        r["coef"] = coefs[name]
        r["vs_actuals_slope"] = cluster_ols_slope(sub, x_fac, resid_col)
        results["H1_H2_factors_fresh"].append(r)

        sub_alt = sub[sub["dist_from_med"] >= 2.0]
        ra = summarize_prob(sub_alt, pcol, "p_off", f"{name} on {ser} alt>=2pts", is_factor=True)
        results["H1_H2_alt_ge2_fresh"].append(ra)

    out_path = HERE / "results_20261222.json"
    out_path.write_text(json.dumps(results, indent=2, default=str))

    print("=== SANITY ===", sanity)
    print("\n=== H0 BASELINE (fresh <=60m, candidate=official vs ya) ===")
    for r in results["H0_baseline_fresh"]:
        b, l = r["d_brier_ask"], r["d_ll_ask"]
        print(f"  {r['label']:32s} n={r['n']:4d} g={r['games']:3d} d={r['n_days']:2d} ask={r['mean_ask']:.3f} p={r['mean_p_cand']:.3f} hit={r['hit']:.3f} dBrier={b['mean']:+.5f} [{b['lo']:+.5f},{b['hi']:+.5f}] dLL={l['mean']:+.5f} [{l['lo']:+.5f},{l['hi']:+.5f}] {r['verdict']}")
    print("\n=== H0 ALT>=2pts (fresh <=60m) ===")
    for r in results["H0_alt_ge2_fresh"]:
        b, l = r["d_brier_ask"], r["d_ll_ask"]
        print(f"  {r['label']:32s} n={r['n']:4d} g={r['games']:3d} d={r['n_days']:2d} dBrier={b['mean']:+.5f} [{b['lo']:+.5f},{b['hi']:+.5f}] dLL={l['mean']:+.5f} [{l['lo']:+.5f},{l['hi']:+.5f}] {r['verdict']}")
    print("\n=== H0 SENS (0.01 < ya < 0.99) ===")
    for r in results["H0_sens_mid_ya"]:
        b, l = r["d_brier_ask"], r["d_ll_ask"]
        print(f"  {r['label']:36s} n={r['n']:4d} g={r['games']:3d} d={r['n_days']:2d} dBrier={b['mean']:+.5f} [{b['lo']:+.5f},{b['hi']:+.5f}] {r['verdict']}")
    print("\n=== H1/H2 FACTORS (fresh <=60m, vs ask & vs official 1H model) ===")
    for r in results["H1_H2_factors_fresh"]:
        b, l, bo, lo = r["d_brier_ask"], r["d_ll_ask"], r["d_brier_off"], r["d_ll_off"]
        sl = r["vs_actuals_slope"]
        print(f"  {r['label']:42s} n={r['n']:4d} g={r['games']:3d} d={r['n_days']:2d} c={r['coef']['c']:+.4f} "
              f"dB_ask={b['mean']:+.5f} [{b['lo']:+.5f},{b['hi']:+.5f}] dB_off={bo['mean']:+.5f} [{bo['lo']:+.5f},{bo['hi']:+.5f}] "
              f"dLL_off={lo['mean']:+.5f} [{lo['lo']:+.5f},{lo['hi']:+.5f}] slope={sl['slope']:+.4f} [{sl['lo']:+.4f},{sl['hi']:+.4f}] {r['verdict']}")
    print("\n=== H1/H2 ALT>=2pts (fresh <=60m) ===")
    for r in results["H1_H2_alt_ge2_fresh"]:
        b, bo = r["d_brier_ask"], r["d_brier_off"]
        print(f"  {r['label']:42s} n={r['n']:4d} g={r['games']:3d} d={r['n_days']:2d} dB_ask={b['mean']:+.5f} [{b['lo']:+.5f},{b['hi']:+.5f}] dB_off={bo['mean']:+.5f} [{bo['lo']:+.5f},{bo['hi']:+.5f}] {r['verdict']}")
    print("\n=== H3 ROI (fee-adj cents per $1 contract, descriptive) ===")
    for r in results["H3_roi_fresh"]:
        for side in ("YES", "NO"):
            x = r[side]
            if x.get("n"):
                rc = x["r_cents"]
                print(f"  {r['label']:28s} {side:3s} n={x['n']:4d} g={x['games']:3d} d={x['n_days']:2d} ask={x['mean_ask']:.3f} hit={x['hit']:.3f} r={rc['mean']:+.2f} [{rc['lo']:+.2f},{rc['hi']:+.2f}]")


if __name__ == "__main__":
    main()
