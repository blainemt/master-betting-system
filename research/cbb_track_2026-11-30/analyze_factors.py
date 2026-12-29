#!/usr/bin/env python3
"""Factor vs actual results, separate from Kalshi comparison.

Is each factor real (in-sample 2024-2026 and OOS 2026-27 through 28 Nov)?
Does it add information over a ratings-only baseline?
Is it already priced into Kalshi mid / sportsbook close?
Does not write to data/cbb. Does not open paper-trial settlements.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, LogisticRegression
from scipy.stats import chi2

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRE = ROOT / "research" / "college_pregame_2026-11-28"
SRC = ROOT / "data" / "cbb"
SEED = 20261130
BOOT = 2000
OUT = HERE / "data"

FACTORS = ["ratings", "pace", "home_court", "rest", "travel"]


def american_to_prob(odds):
    odds = pd.to_numeric(odds, errors="coerce")
    return np.where(odds >= 0, 100.0 / (odds + 100.0), (-odds) / (-odds + 100.0))


def cluster_slope(x, y, groups, n=BOOT, seed=SEED):
    """Simple OLS slope of y on x (and intercept), game-clustered percentile CI.

    For unique games, groups are game ids (one row each). Returns slope, se-like CI, n.
    """
    df = pd.DataFrame({"x": np.asarray(x, float), "y": np.asarray(y, float), "g": np.asarray(groups).astype(str)})
    df = df.replace([np.inf, -np.inf], np.nan).dropna()
    if len(df) < 30 or df.x.nunique() < 2:
        return {"n": int(len(df)), "slope": None}
    X = np.column_stack([np.ones(len(df)), df.x.to_numpy()])
    yv = df.y.to_numpy()
    beta, _, _, _ = np.linalg.lstsq(X, yv, rcond=None)
    xv, yv2, gv = df.x.to_numpy(), df.y.to_numpy(), df.g.to_numpy()
    games, inv = np.unique(gv, return_inverse=True)
    idx_by = [np.where(inv == i)[0] for i in range(len(games))]
    rng = np.random.default_rng(seed)
    slopes = np.empty(n)
    for i in range(n):
        draw = rng.integers(0, len(games), size=len(games))
        sel = np.concatenate([idx_by[j] for j in draw])
        xs, ys = xv[sel], yv2[sel]
        xm = xs.mean(); ym = ys.mean()
        var = np.sum((xs - xm) ** 2)
        slopes[i] = (np.sum((xs - xm) * (ys - ym)) / var) if var else 0.0
    return {
        "n": int(len(df)),
        "n_games": int(len(games)),
        "slope": float(beta[1]),
        "intercept": float(beta[0]),
        "ci95": [float(np.percentile(slopes, 2.5)), float(np.percentile(slopes, 97.5))],
        "excludes_zero": bool(np.percentile(slopes, 2.5) > 0 or np.percentile(slopes, 97.5) < 0),
    }


def rmse(y, pred):
    y = np.asarray(y, float)
    pred = np.asarray(pred, float)
    return float(np.sqrt(np.mean((y - pred) ** 2)))


def brier_win(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def bootstrap_rmse_diff(y, pred_base, pred_full, groups, n=BOOT, seed=SEED):
    """RMSE(full) - RMSE(base); negative means full is better."""
    df = pd.DataFrame({
        "y": np.asarray(y, float),
        "b": np.asarray(pred_base, float),
        "f": np.asarray(pred_full, float),
        "g": np.asarray(groups).astype(str),
    }).dropna()
    if len(df) < 30:
        return {"n": int(len(df)), "diff": None}
    games, inv = np.unique(df.g.to_numpy(), return_inverse=True)
    idx_by = [np.where(inv == i)[0] for i in range(len(games))]
    yv, bv, fv = df.y.to_numpy(), df.b.to_numpy(), df.f.to_numpy()
    rng = np.random.default_rng(seed)
    diffs = np.empty(n)
    for i in range(n):
        draw = rng.integers(0, len(games), size=len(games))
        sel = np.concatenate([idx_by[j] for j in draw])
        diffs[i] = rmse(yv[sel], fv[sel]) - rmse(yv[sel], bv[sel])
    point = rmse(df.y, df.f) - rmse(df.y, df.b)
    return {
        "n": int(len(df)),
        "n_games": int(len(games)),
        "rmse_base": rmse(df.y, df.b),
        "rmse_full": rmse(df.y, df.f),
        "diff": float(point),
        "ci95": [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))],
        "full_better_ci": bool(np.percentile(diffs, 97.5) < 0),
    }


def lr_test(y, X_base, X_full):
    """OLS residual-sum LR analog: n*log(SSR_base/SSR_full), chi2 df=k."""
    y = np.asarray(y, float)
    def ssr(X):
        X = np.column_stack([np.ones(len(y)), X])
        beta, residual, _, _ = np.linalg.lstsq(X, y, rcond=None)
        pred = X @ beta
        return float(np.sum((y - pred) ** 2)), pred
    s0, _ = ssr(X_base)
    s1, _ = ssr(X_full)
    k = X_full.shape[1] - X_base.shape[1]
    if s0 <= 0 or s1 <= 0 or k <= 0:
        return {"stat": None, "df": k, "p": None}
    stat = len(y) * np.log(s0 / s1)
    return {"stat": float(stat), "df": int(k), "p": float(chi2.sf(stat, k)), "ssr_base": s0, "ssr_full": s1}


def assemble():
    games = pd.read_parquet(HERE / "data" / "games.parquet")
    pre = pd.read_parquet(PRE / "cbb_games.parquet")
    games["start_utc"] = pd.to_datetime(games.start_utc, utc=True)
    pre["start_utc"] = pd.to_datetime(pre.start_utc, utc=True)
    # prefer finals; paper + pregame union for 2027 through 28 Nov
    both = pd.concat([games, pre], ignore_index=True)
    both["game_id"] = pd.to_numeric(both.game_id, errors="coerce")
    both = both.dropna(subset=["game_id"])
    both["game_id"] = both.game_id.astype(int)
    both = both.sort_values(["final", "start_utc"]).drop_duplicates("game_id", keep="last")
    both["margin"] = both.home_score - both.away_score
    both["total"] = both.home_score + both.away_score
    both["home_win"] = (both.margin > 0).astype(float)
    both.loc[both.margin == 0, "home_win"] = np.nan
    feat = pd.read_parquet(PRE / "cbb_v2_features.parquet")
    feat["game_id"] = pd.to_numeric(feat.game_id, errors="coerce").astype(int)
    fore = pd.read_parquet(HERE / "data" / "forecasts.parquet")
    fore["game_id"] = pd.to_numeric(fore.game_id, errors="coerce").astype(int)
    # training rows: features + travel from forecasts + actuals
    train = feat.merge(both[["game_id", "margin", "total", "home_win", "final", "start_utc", "neutral"]], on="game_id", how="inner", suffixes=("", "_g"))
    trv = fore[["game_id", "away_travel_miles", "home_travel_miles", "away_tz_shift", "home_tz_shift",
                "away_b2b", "home_b2b", "away_rest_days", "home_rest_days", "mean_margin", "mean_total",
                "new_mean_margin", "new_mean_total", "travel_margin_adj", "travel_total_adj", "new_p_home_win", "sd_margin"]]
    train = train.merge(trv, on="game_id", how="left")
    train = train[train.season.isin([2024, 2025, 2026]) & train.final & train.margin.notna()].copy()
    # 2027 OOS: forecasts (v2 + travel) + actuals through 28 Nov (no T0)
    hold = fore[fore.season == 2027].merge(both[["game_id", "margin", "total", "home_win", "final", "start_utc"]], on="game_id", how="left", suffixes=("", "_act"))
    # forecasts already has margin/total/final from fit time; prefer both's scores if present
    if "margin_act" in hold.columns:
        hold["margin"] = hold["margin_act"].combine_first(hold["margin"])
        hold["total"] = hold["total_act"].combine_first(hold["total"])
    hold = hold[hold.final.fillna(False) & hold.margin.notna()].copy()
    T0 = pd.Timestamp("2026-11-29 00:25:44-08:00")
    hold["start_utc"] = pd.to_datetime(hold.start_utc, utc=True)
    hold = hold[hold.start_utc <= pd.Timestamp("2026-11-28 19:00:00+00:00")].copy()
    hold = hold[hold.start_utc < T0.tz_convert("UTC")].copy()
    return train, hold, both


def factor_columns(df):
    """Scalar factor exposures used in slope tests (game level)."""
    out = pd.DataFrame({"game_id": df.game_id})
    # ratings: expected margin from the ratings/v2 base (raw in-sample; v2 mean on 2027)
    if "raw_margin_base" in df.columns:
        out["ratings"] = df.raw_margin_base
        out["ratings_total"] = df.raw_total_base
    else:
        out["ratings"] = df.mean_margin
        out["ratings_total"] = df.mean_total
    if "pace" in df.columns:
        out["pace"] = df.pace
    else:
        out["pace"] = np.nan
    # home court: team HFA if present, else 1-neutral
    if "home_hfa" in df.columns:
        out["home_court"] = df.home_hfa
    else:
        out["home_court"] = (~df.neutral.astype(bool)).astype(float) if "neutral" in df.columns else np.nan
    if "neutral" in df.columns:
        out["neutral"] = df.neutral.astype(float)
    # rest: rest_diff if present else home-away rest
    if "rest_diff" in df.columns:
        out["rest"] = df.rest_diff
    elif "home_rest_days" in df.columns:
        out["rest"] = df.home_rest_days.fillna(7) - df.away_rest_days.fillna(7)
    else:
        out["rest"] = np.nan
    # travel: away miles minus home miles (road travel disadvantage for away, so +miles should lift home margin)
    if "away_travel_miles" in df.columns:
        out["travel"] = pd.to_numeric(df.away_travel_miles, errors="coerce").fillna(0) - pd.to_numeric(df.home_travel_miles, errors="coerce").fillna(0)
    else:
        out["travel"] = np.nan
    return out


def score_split(df, label):
    fac = factor_columns(df)
    # Keep outcome columns from df; factor exposures come only from fac (avoid name collisions).
    outcome_cols = [c for c in ["game_id", "margin", "total", "home_win", "final", "start_utc",
                                "mean_margin", "mean_total", "new_mean_margin", "new_mean_total",
                                "season", "neutral"] if c in df.columns]
    work = df[outcome_cols].merge(fac, on="game_id", how="left")
    work = work[work.margin.notna()].copy()
    # drop ties for win
    cell = {"split": label, "n_games": int(len(work))}
    for name in FACTORS:
        if name not in work.columns or work[name].notna().sum() < 30:
            cell[name] = {"status": "insufficient"}
            continue
        sub = work.dropna(subset=[name, "margin"])
        nunique = int(sub[name].nunique())
        iqr_pre = float(sub[name].quantile(0.75) - sub[name].quantile(0.25))
        # Skip only when constant, or a nearly-constant binary (IQR 0 and <=2 unique values).
        # Continuous factors can have IQR 0 (rest_diff is 0 for most mid-season games) and still have tail variation.
        if nunique < 2 or (nunique <= 2 and abs(iqr_pre) == 0.0):
            cell[name] = {"status": "degenerate_or_missing", "n": int(len(sub)), "nunique": nunique, "iqr": iqr_pre, "note": "No usable variation in this split (for example a 2027 binary home flag with IQR 0, or a missing team HFA). Not treated as a real/not-real result."}
            continue
        rec = {
            "margin": cluster_slope(sub[name], sub.margin, sub.game_id),
            "total": cluster_slope(sub[name], sub.total, sub.game_id) if sub.total.notna().all() else None,
        }
        w = sub.dropna(subset=["home_win"])
        rec["win"] = cluster_slope(w[name], w.home_win, w.game_id) if len(w) >= 30 else None
        # effect size: slope * interquartile range of the factor (margin points per IQR)
        q = sub[name].quantile
        iqr = float(q(0.75) - q(0.25))
        rec["iqr"] = iqr
        rec["margin_effect_per_iqr"] = None if rec["margin"]["slope"] is None else float(rec["margin"]["slope"] * iqr)
        rec["real"] = bool(rec["margin"].get("excludes_zero"))
        cell[name] = rec
    # adds over ratings-only (in-sample LR + OOS RMSE)
    # ratings-only prediction: raw_margin_base / mean_margin already in factor 'ratings'
    adds = {}
    base_name = "ratings"
    if work[base_name].notna().sum() >= 30:
        y = work.margin.to_numpy()
        xb = work[[base_name]].to_numpy(float)
        extra_cols = [c for c in ["pace", "home_court", "rest", "travel"] if c in work.columns and work[c].notna().all()]
        # individual additions
        for c in extra_cols:
            xf = work[[base_name, c]].to_numpy(float)
            # in-sample style LR always computed; interpret as in-sample only when label says train
            lr = lr_test(y, xb, xf)
            # predicted values from OLS for RMSE difference
            def fitpred(X, yy):
                Z = np.column_stack([np.ones(len(yy)), X])
                beta, _, _, _ = np.linalg.lstsq(Z, yy, rcond=None)
                return Z @ beta
            pred_b = fitpred(xb, y)
            pred_f = fitpred(xf, y)
            # NOTE: this RMSE is in-sample if coefficients were fit on the same split.
            # For the training split, also report LR p. For OOS, refit on train later.
            adds[c] = {"same_split_lr": lr, "same_split_rmse": bootstrap_rmse_diff(y, pred_b, pred_f, work.game_id)}
        if extra_cols:
            xf = work[[base_name] + extra_cols].to_numpy(float)
            adds["all_non_ratings"] = {
                "same_split_lr": lr_test(y, xb, xf),
                "same_split_rmse": bootstrap_rmse_diff(y, fitpred(xb, y), fitpred(xf, y), work.game_id),
            }
    cell["adds_over_ratings_same_split"] = adds
    return cell, work


def oos_adds(train_work, hold_work):
    """Fit OLS on training seasons, score RMSE difference on 2027 holdout."""
    results = {}
    base = "ratings"
    extra = [c for c in ["pace", "home_court", "rest", "travel"] if c in train_work.columns and c in hold_work.columns]
    tr = train_work.dropna(subset=[base, "margin"] + [c for c in extra if train_work[c].notna().all()])
    ho = hold_work.dropna(subset=[base, "margin"])
    # pace may be missing on hold
    def pred(cols, trd, hod):
        use = trd.dropna(subset=cols + ["margin"])
        ho2 = hod.dropna(subset=cols + ["margin"])
        Xtr = np.column_stack([np.ones(len(use)), use[cols].to_numpy(float)])
        beta, _, _, _ = np.linalg.lstsq(Xtr, use.margin.to_numpy(float), rcond=None)
        Xho = np.column_stack([np.ones(len(ho2)), ho2[cols].to_numpy(float)])
        return ho2, Xho @ beta
    ho2, pbase = pred([base], tr, ho)
    for c in extra:
        if ho[c].notna().sum() < 30:
            results[c] = {"status": "insufficient_oos"}
            continue
        ho_nunique = int(ho[c].nunique(dropna=True))
        ho_iqr = float(ho[c].quantile(0.75) - ho[c].quantile(0.25))
        if ho_nunique < 2 or (ho_nunique <= 2 and abs(ho_iqr) == 0.0):
            results[c] = {"status": "degenerate_oos", "n": int(ho[c].notna().sum()), "nunique": ho_nunique, "iqr": ho_iqr, "note": "Holdout encoding has no usable variation (2027 home_court is a nearly-constant ~neutral flag, not team HFA). Not treated as an OOS add."}
            continue
        ho3, pfull = pred([base, c], tr, ho)
        # align to intersection
        common = ho2.set_index("game_id").index.intersection(ho3.set_index("game_id").index)
        a = ho2.set_index("game_id").loc[common]
        b = ho3.set_index("game_id").loc[common]
        # recompute preds on common
        ho_a, pb = pred([base], tr, a.reset_index())
        ho_b, pf = pred([base, c], tr, b.reset_index())
        results[c] = bootstrap_rmse_diff(ho_a.margin, pb, pf, ho_a.game_id)
        results[c]["fit_on"] = "seasons 2024-2026"
        results[c]["scored_on"] = "2026-27 finals through 2026-11-28 (exposed chronological holdout, not T0)"
    present = [c for c in extra if c in ho.columns and ho[c].notna().sum() >= 30]
    if present:
        ho_a, pb = pred([base], tr, ho)
        ho_b, pf = pred([base] + present, tr, ho)
        common = ho_a.set_index("game_id").index.intersection(ho_b.set_index("game_id").index)
        ho_a = ho_a.set_index("game_id").loc[common].reset_index()
        ho_b = ho_b.set_index("game_id").loc[common].reset_index()
        _, pb = pred([base], tr, ho_a)
        _, pf = pred([base] + present, tr, ho_b)
        results["all_available"] = bootstrap_rmse_diff(ho_a.margin, pb, pf, ho_a.game_id)
    # travel increment already in frozen model: v2 mean vs travel-adjusted mean, coefficients not refit
    if "mean_margin" in hold_work.columns and "new_mean_margin" in hold_work.columns:
        h = hold_work.dropna(subset=["margin", "mean_margin", "new_mean_margin"])
        results["travel_frozen_residual"] = bootstrap_rmse_diff(h.margin, h.mean_margin, h.new_mean_margin, h.game_id)
        results["travel_frozen_residual"]["note"] = "Frozen travel residual applied to v2 means; not an OLS refit."
    return results


def priced_in(train, hold, both):
    """Does the factor predict (actual minus market) residuals?"""
    closes = pd.read_parquet(SRC / "closing_lines.parquet")
    prices = pd.read_parquet(PRE / "replay_2026_rows.parquet")
    # winner contracts: use mid as market p, one or both sides; we collapse to home side when mappable is hard.
    # Use game-level: for winner family, average mid of the home-win orientation if we can detect from model vs 0.5.
    # Safer: use sportsbook close no-vig home win and close spread implied, plus Kalshi winner mid from scored_contracts if present.
    scored_path = OUT / "scored_contracts.parquet"
    out = {"kalshi_winner_mid": {}, "sportsbook_close": {}}
    if scored_path.exists():
        sc = pd.read_parquet(scored_path)
        win = sc[(sc.family == "winner")].copy()
        # two sides per game; residual at contract level clustered by game, using mid
        # actual y already on the contract. residual = y - mid. Factor must be game-level joined.
    else:
        win = prices[(prices.sport == "cbb") & (prices.family == "winner")].copy()
    # Join factors from train+hold
    fac_all = pd.concat([factor_columns(train), factor_columns(hold)], ignore_index=True).drop_duplicates("game_id")
    act = both[["game_id", "margin", "total", "home_win"]].drop_duplicates("game_id")
    fac_all = fac_all.merge(act, on="game_id", how="left")
    if scored_path.exists():
        sc = pd.read_parquet(scored_path)
        win = sc[(sc.family == "winner")].copy()
        win["game_id"] = win.game_id.astype(int)
        win = win.merge(fac_all, on="game_id", how="left")
        win["resid"] = win.y - win.mid
        # only 2026-27 replay_2026 is the priced sample we have; development is earlier
        for phase, part in win.groupby("phase"):
            recs = {}
            for name in FACTORS:
                if name not in part.columns or part[name].notna().sum() < 30:
                    continue
                recs[name] = cluster_slope(part[name], part.resid, part.game_id)
                recs[name]["priced_in"] = not recs[name].get("excludes_zero", False) if recs[name].get("slope") is not None else None
                recs[name]["note"] = "If slope CI includes 0, the factor does not predict (y-mid); market already absorbs it on this sample. Exposed/development as labeled; not a T0 look."
            out["kalshi_winner_mid"][str(phase)] = {"n_rows": int(len(part)), "n_games": int(part.game_id.nunique()), "factors": recs}
    # sportsbook close, all seasons with a close
    c = closes.rename(columns={"total": "close_total"})
    m = fac_all.merge(c, on="game_id", how="inner")
    if len(m):
        recs = {}
        m2 = m[m.home_ml.notna() & m.away_ml.notna() & m.home_win.notna()].copy()
        if len(m2):
            ph = american_to_prob(m2.home_ml)
            pa = american_to_prob(m2.away_ml)
            m2["close_p_home"] = ph / (ph + pa)
            m2["resid_win"] = m2.home_win - m2.close_p_home
            recs_win = {}
            for name in FACTORS:
                if name not in m2.columns or m2[name].notna().sum() < 30:
                    continue
                recs_win[name] = cluster_slope(m2[name], m2.resid_win, m2.game_id)
                recs_win[name]["priced_in"] = not recs_win[name].get("excludes_zero", False) if recs_win[name].get("slope") is not None else None
            recs["win_residual"] = recs_win
        if "home_spread" in m.columns:
            sm = m[m.home_spread.notna() & m.margin.notna()].copy()
            sm = sm[~np.isclose(sm.margin + sm.home_spread, 0.0)]
            # implied market margin ≈ -home_spread (points)
            sm["resid_margin"] = sm.margin - (-sm.home_spread)
            recs_m = {}
            for name in FACTORS:
                if name not in sm.columns or sm[name].notna().sum() < 30:
                    continue
                recs_m[name] = cluster_slope(sm[name], sm.resid_margin, sm.game_id)
                recs_m[name]["priced_in"] = not recs_m[name].get("excludes_zero", False) if recs_m[name].get("slope") is not None else None
            recs["margin_residual_vs_close_spread"] = recs_m
        out["sportsbook_close"] = {
            "n_joined": int(len(m)),
            "by_season": m.groupby("season").size().to_dict() if "season" in m.columns else {},
            "tests": recs,
            "note": "Closes are retrospective ESPN explicit_close, context only. 2027 n is thin. Not Kalshi n_ask.",
        }
    return out


def verdict(margin_rec, adds_oos, priced):
    real = bool(margin_rec and margin_rec.get("real"))
    adds = None
    if adds_oos and adds_oos.get("diff") is not None:
        adds = bool(adds_oos.get("full_better_ci"))
    priced_in = None
    if priced and priced.get("slope") is not None:
        priced_in = bool(priced.get("priced_in"))
    return real, adds, priced_in


def main():
    if OUT.resolve() == SRC.resolve():
        raise SystemExit("refusing to write to data/cbb")
    train, hold, both = assemble()
    train_cell, train_work = score_split(train, "train_2024_2026")
    hold_cell, hold_work = score_split(hold, "oos_2027_through_Nov28")
    oos = oos_adds(train_work, hold_work)
    priced = priced_in(train, hold, both)
    # summary table
    table = {}
    for name in FACTORS:
        tr = train_cell.get(name, {})
        ho = hold_cell.get(name, {})
        # priced-in preferred: kalshi replay_2026 if present else close
        kalshi = (((priced.get("kalshi_winner_mid") or {}).get("replay_2026") or {}).get("factors") or {}).get(name)
        close_m = (((priced.get("sportsbook_close") or {}).get("tests") or {}).get("margin_residual_vs_close_spread") or {}).get(name)
        # A factor is "already priced in" if it does not predict market residuals on the better Kalshi sample when available
        priced_rec = kalshi or close_m
        table[name] = {
            "real_in_sample_margin": tr.get("real") if isinstance(tr, dict) else None,
            "real_oos_2027_margin": ho.get("real") if isinstance(ho, dict) else None,
            "in_sample_margin_slope": (tr.get("margin") or {}).get("slope") if isinstance(tr, dict) else None,
            "in_sample_margin_ci": (tr.get("margin") or {}).get("ci95") if isinstance(tr, dict) else None,
            "oos_margin_slope": (ho.get("margin") or {}).get("slope") if isinstance(ho, dict) else None,
            "oos_margin_ci": (ho.get("margin") or {}).get("ci95") if isinstance(ho, dict) else None,
            "adds_over_ratings_oos_rmse_diff": (oos.get(name) or oos.get("travel_frozen_residual") if name == "travel" else None),
            "priced_in_kalshi_replay_2026": None if not kalshi else kalshi.get("priced_in"),
            "priced_in_close_spread_residual": None if not close_m else close_m.get("priced_in"),
        }
    doc = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "n_train": int(len(train)),
        "n_oos_2027": int(len(hold)),
        "oos_window": "2026-27 finals with forecasts, starts through 2026-11-28T19:00Z, before T0; already exposed chronologically; not a sealed T0 look",
        "train": train_cell,
        "oos_2027": hold_cell,
        "adds_over_ratings_true_oos": oos,
        "priced_in": priced,
        "table": table,
        "notes": [
            "In-sample 'adds' LR is not OOS evidence. True OOS adds use coefficients fit on 2024-2026 only.",
            "2027 OOS ratings column uses v2 mean_margin (ratings plus v2 form/rest/home/pace), not a raw-only engine output, except where raw_margin_base exists (training seasons).",
            "Kalshi residual tests use already-exposed replay rows; not the sealed 14-day shadow look.",
        ],
    }
    dest = HERE / "factor_results.json"
    dest.write_text(json.dumps(doc, indent=2, default=str) + "\n")
    print(json.dumps({"wrote": str(dest), "n_train": doc["n_train"], "n_oos_2027": doc["n_oos_2027"]}, indent=2))


if __name__ == "__main__":
    main()
