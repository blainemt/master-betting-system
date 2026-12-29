#!/usr/bin/env python3
"""CLA-165 prototype: single-feature chronological walk-forward for CSW% on MLB starter strikeout legs.

STATUS: NEVER EXECUTED. The research runner that produced CLA-165 refuses python3 and duckdb, so this
file has not been run or syntax-checked. Column names were read from the parquet footers with
`strings`; value conventions (for example how `gamesStarted` and `game_type` are coded) were not seen.
Treat the first run as a debugging run and compare its row counts with the checks at the bottom.

Read-only on inputs. Reads parquet under research/freebuff_runs/fbq529_work. Writes only under
research/claude_architect/reports/CLA-165_scripts/out/. Opens no SQLite file and touches no production code.

Question answered: does a pitcher's as-of CSW% improve the hit rate and calibration of 90%+ strikeout
legs (YES floors at 2+ and 3+, NO ceilings at 7+ to 10+) beyond a baseline that already has his
strikeout rate and expected batters faced? Arms are single additions to that baseline, so the answer
is about CSW itself and not about a 43- or 52-feature bundle.

Definition note: the on-disk aggregate `whiff` counts swinging_strike, swinging_strike_blocked,
foul_tip and missed_bunt, so only the foul-tip-inclusive variant (csw_ft) can be built from it.
Strict CSW needs a re-pull that stores `swstr` separately (see the CLA-070 aggregator draft).
"""
import json
import os

import numpy as np
import pandas as pd

W = "research/freebuff_runs/fbq529_work"
OUT = "research/claude_architect/reports/CLA-165_scripts/out"
SEASONS = [2023, 2024, 2025, 2026]
RUNGS = list(range(2, 11))
FLOOR_RUNGS, CEIL_RUNGS = [2, 3], [7, 8, 9, 10]
LOCK = 0.90
# Shrinkage constants in units of the denominator (pitches, pitches, pitches, swings, plate appearances).
# 500 pitches matches a between-starter CSW spread of about 2 points; re-estimate on the first run.
M = dict(csw=500.0, cs=500.0, sw=400.0, whiff=150.0, k=110.0)
LEAGUE_2023 = dict(csw=0.28, cs=0.155, sw=0.125, whiff=0.245, k=0.22)  # constants used by FBQ-529 for the first season
BASE = ["k_c", "k_s", "k_l5", "bf_exp", "n_prior_log"]
ARMS = {
    "B0": BASE,
    "A1_csw": BASE + ["csw_s"],
    "A2_split": BASE + ["cs_s", "sw_s"],
    "A3_csw_trend": BASE + ["csw_s", "csw_trend"],
    "A4_whiff": BASE + ["whiff_s"],
    "A5_whiff_csw": BASE + ["whiff_s", "csw_s"],
    "A6_whiff_cs": BASE + ["whiff_s", "cs_s"],
}


def shr(num, den, prior, m):
    return (num + m * prior) / (den + m)


def load():
    pg = pd.concat([pd.read_parquet(f"{W}/sc_agg/pg_{s}.parquet").assign(season=s) for s in SEASONS])
    bx = pd.concat([pd.read_parquet(f"{W}/box_starters_{s}.parquet").assign(season=s) for s in SEASONS])
    gm = pd.concat([pd.read_parquet(f"{W}/games_{s}.parquet") for s in SEASONS])
    bx = bx[bx.gamesStarted == 1].rename(columns={"pitcher_id": "pitcher"})
    df = bx.merge(pg, on=["game_pk", "pitcher", "season"], how="inner")
    df = df.merge(gm[["game_pk", "official_date", "game_utc"]].drop_duplicates("game_pk"), on="game_pk", how="left")
    df["date"] = pd.to_datetime(df.official_date)
    df = df.sort_values(["date", "game_utc", "game_pk"]).reset_index(drop=True)
    df["y_k"] = df.strikeOuts.astype(int)
    return df


def asof_features(df):
    """Every feature uses starts dated before this start only (cumulative sums minus the current row)."""
    cols = ["pitches", "called", "whiff", "swing", "pa", "k"]
    g = df.groupby("pitcher", sort=False)
    gs = df.groupby(["pitcher", "season"], sort=False)
    for c in cols:
        df[c + "_c"] = g[c].cumsum() - df[c]
        df[c + "_s"] = gs[c].cumsum() - df[c]
        df[c + "_l5"] = g[c].transform(lambda s: s.shift(1).rolling(5, min_periods=1).sum()).fillna(0.0)
    df["n_prior"] = g.cumcount()
    df["n_prior_log"] = np.log1p(df.n_prior)
    # League priors come from the previous season only, so no test-season information enters a prior.
    lg = df.groupby("season")[cols].sum()
    rate = pd.DataFrame({
        "csw": (lg.called + lg.whiff) / lg.pitches, "cs": lg.called / lg.pitches,
        "sw": lg.whiff / lg.pitches, "whiff": lg.whiff / lg.swing, "k": lg.k / lg.pa,
    }).shift(1)
    rate.iloc[0] = pd.Series(LEAGUE_2023)
    L = {k: df.season.map(rate[k]) for k in rate.columns}
    bf_lg = df.groupby("season").battersFaced.mean().shift(1).fillna(22.5)
    df["bf_exp"] = g["battersFaced"].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    df["bf_exp"] = df.bf_exp.fillna(df.season.map(bf_lg))
    df["csw_c"] = shr(df.called_c + df.whiff_c, df.pitches_c, L["csw"], M["csw"])
    df["csw_s"] = shr(df.called_s + df.whiff_s, df.pitches_s, df.csw_c, M["csw"])
    df["csw_l5"] = shr(df.called_l5 + df.whiff_l5, df.pitches_l5, df.csw_s, M["csw"])
    df["csw_trend"] = df.csw_l5 - df.csw_s
    df["cs_c"] = shr(df.called_c, df.pitches_c, L["cs"], M["cs"])
    df["cs_s"] = shr(df.called_s, df.pitches_s, df.cs_c, M["cs"])
    df["sw_c"] = shr(df.whiff_c, df.pitches_c, L["sw"], M["sw"])
    df["sw_s"] = shr(df.whiff_s, df.pitches_s, df.sw_c, M["sw"])
    df["whiff_c"] = shr(df.whiff_c, df.swing_c, L["whiff"], M["whiff"])
    df["whiff_s"] = shr(df.whiff_s, df.swing_s, df.whiff_c, M["whiff"])
    df["k_c"] = shr(df.k_c, df.pa_c, L["k"], M["k"])
    df["k_s"] = shr(df.k_s, df.pa_s, df.k_c, M["k"])
    df["k_l5"] = shr(df.k_l5, df.pa_l5, df.k_s, M["k"])
    return df


def fit_logit(X, y, lam=1.0, iters=40):
    X1 = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X1.shape[1])
    R = lam * np.eye(X1.shape[1])
    R[0, 0] = 0.0
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-(X1 @ w)))
        grad = X1.T @ (p - y) + R @ w
        H = (X1 * (p * (1.0 - p))[:, None]).T @ X1 + R
        step = np.linalg.solve(H, grad)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def predict(w, X):
    return 1.0 / (1.0 + np.exp(-(np.column_stack([np.ones(len(X)), X]) @ w)))


def walk_forward(df):
    """Season folds: test season T is scored by a model fitted on seasons before T."""
    rows = []
    for T in SEASONS[1:]:
        tr, te = df[df.season < T], df[df.season == T]
        for arm, cols in ARMS.items():
            mu, sd = tr[cols].mean(), tr[cols].std().replace(0, 1.0)
            Xtr, Xte = ((tr[cols] - mu) / sd).to_numpy(float), ((te[cols] - mu) / sd).to_numpy(float)
            for r in RUNGS:
                w = fit_logit(Xtr, (tr.y_k >= r).to_numpy(float))
                out = te[["game_pk", "pitcher", "date", "season", "n_prior", "csw_s", "cs_s", "sw_s", "csw_trend"]].copy()
                out["arm"], out["rung"], out["p_yes"] = arm, r, predict(w, Xte)
                out["y"] = (te.y_k >= r).astype(int).to_numpy()
                rows.append(out)
        # Tercile cuts for the residual test come from the training seasons only.
        df.loc[df.season == T, "csw_cut_lo"] = tr.csw_s.quantile(1 / 3)
        df.loc[df.season == T, "csw_cut_hi"] = tr.csw_s.quantile(2 / 3)
    return pd.concat(rows, ignore_index=True)


def lock_side(p):
    """Favoured side of a leg and its probability on that side."""
    return np.where(p >= 0.5, "yes", "no"), np.where(p >= 0.5, p, 1.0 - p)


def date_boot(d, col, B=2000, seed=165):
    """Mean of `col` with a 95% interval from resampling whole dates."""
    rng = np.random.default_rng(seed)
    by = d.groupby("date")[col].agg(["sum", "count"])
    idx = rng.integers(0, len(by), size=(B, len(by)))
    s, c = by["sum"].to_numpy()[idx].sum(1), by["count"].to_numpy()[idx].sum(1)
    m = s / np.maximum(c, 1)
    return float(d[col].mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def score(pred):
    res = []
    base = pred[pred.arm == "B0"].set_index(["game_pk", "pitcher", "rung"]).p_yes.rename("p_b0")
    pred = pred.join(base, on=["game_pk", "pitcher", "rung"])
    for (arm, season), d in pred.groupby(["arm", "season"]):
        d = d.copy()
        d["side"], d["p_side"] = lock_side(d.p_yes.to_numpy())
        d["hit"] = np.where(d.side == "yes", d.y, 1 - d.y)
        _, d["p_side_b0"] = lock_side(d.p_b0.to_numpy())
        d["brier"], d["brier_b0"] = (d.p_yes - d.y) ** 2, (d.p_b0 - d.y) ** 2
        d["d_brier"] = d.brier - d.brier_b0
        for region, rungs, side in (("floor", FLOOR_RUNGS, "yes"), ("ceiling", CEIL_RUNGS, "no")):
            z = d[d.rung.isin(rungs) & (d.side == side)]
            lock = z[z.p_side >= LOCK]
            either = z[(z.p_side >= LOCK) | (z.p_side_b0 >= LOCK)]
            added = z[(z.p_side >= LOCK) & (z.p_side_b0 < LOCK)]
            dropped = z[(z.p_side < LOCK) & (z.p_side_b0 >= LOCK)]
            m, lo, hi = date_boot(either, "d_brier") if len(either) else (None, None, None)
            res.append(dict(arm=arm, season=int(season), region=region, n_lock=len(lock),
                            pred=float(lock.p_side.mean()) if len(lock) else None,
                            hit=float(lock.hit.mean()) if len(lock) else None,
                            brier_lock=float(lock.brier.mean()) if len(lock) else None,
                            d_brier_vs_b0=m, d_brier_lo=lo, d_brier_hi=hi,
                            n_added=len(added), hit_added=float(added.hit.mean()) if len(added) else None,
                            n_dropped=len(dropped), hit_dropped=float(dropped.hit.mean()) if len(dropped) else None))
            for band, a, b in (("90-95", 0.90, 0.95), ("95-100", 0.95, 1.0001)):
                zz = lock[(lock.p_side >= a) & (lock.p_side < b)]
                if len(zz):
                    res.append(dict(arm=arm, season=int(season), region=region, band=band, n=len(zz),
                                    pred=float(zz.p_side.mean()), hit=float(zz.hit.mean())))
    return res


def tercile_residual(pred, df):
    """Inside the baseline lock zone, does hit minus baseline probability differ by CSW tercile?"""
    cuts = df[["game_pk", "pitcher", "csw_cut_lo", "csw_cut_hi"]]
    d = pred[pred.arm == "B0"].merge(cuts, on=["game_pk", "pitcher"], how="left")
    d["side"], d["p_side"] = lock_side(d.p_yes.to_numpy())
    d["hit"] = np.where(d.side == "yes", d.y, 1 - d.y)
    d["resid"] = d.hit - d.p_side
    d["tercile"] = np.where(d.csw_s >= d.csw_cut_hi, "high", np.where(d.csw_s <= d.csw_cut_lo, "low", "mid"))
    out = []
    for region, rungs, side in (("floor", FLOOR_RUNGS, "yes"), ("ceiling", CEIL_RUNGS, "no")):
        z = d[d.rung.isin(rungs) & (d.side == side) & (d.p_side >= LOCK)]
        for (season, t), zz in z.groupby(["season", "tercile"]):
            m, lo, hi = date_boot(zz, "resid")
            out.append(dict(region=region, season=int(season), tercile=t, n=len(zz), hit=float(zz.hit.mean()),
                            pred=float(zz.p_side.mean()), resid=m, lo=lo, hi=hi))
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    df = asof_features(load())
    pred = walk_forward(df)
    with open(f"{OUT}/wf_scores.json", "w") as f:
        json.dump(dict(scores=score(pred), tercile=tercile_residual(pred, df)), f, indent=1)
    shadow = pred[pred.arm.isin(["B0", "A1_csw", "A2_split"])]
    shadow.assign(date=shadow.date.dt.strftime("%Y-%m-%d")).to_json(f"{OUT}/wf_shadow_rows.jsonl", orient="records", lines=True)
    # Checks to compare with the studies already on disk before trusting any number above:
    # starts per test season should be near 4,789 / 4,799 / 4,801 (FBQ-833 folds) and the 2+ hit rate
    # near 91.8% / 92.3% / 90.7% (FBQ-529 season walk-forward).
    print(df.groupby("season").agg(starts=("y_k", "size"), k2=("y_k", lambda s: float((s >= 2).mean()))))


if __name__ == "__main__":
    main()
