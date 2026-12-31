#!/usr/bin/env python3
"""FBQ-990: Do the GB-200 robust AVOID buckets raise zero-miss on ~2x tickets
when stripped from every sport?

Research only. Read-only derived inputs; no SQLite opened; no bets, trading
APIs, live model/recorder changes, no secrets, no push. All new files stay
inside research/freebuff_runs/. Exact Kalshi taker ceil fee. No synthetic
translated_main_fair rows. ET slate dates only (UTC converted to
America/New_York for F3 quotes; primary panel date verified equal to ticker ET
date). Product-of-asks ticket payout is a diagnostic combo proxy, not an
executable RFQ combo quote.

Stages (one script, run `eval`):
  eval -> writes JSON metrics, Markdown report, appends 5-line summary to
          MASTER_FINDINGS.md, and writes _preds.csv only if EDGE/DEPLOYABLE_FIX.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression

BASE = Path("/workspace/master-betting")
HERE = BASE / "research" / "freebuff_runs"
STEM = "fbq990_strat_avoid_bucket_filter_zero_miss_2x_tickets"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
PREREG = HERE / "fbq990_preregistration.json"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 9902026
B_PRIMARY = 2000
B_BUCKET = 1000
B_FEAT = 500
F3_CUTOFF_UTC = datetime(2026, 12, 31, 4, 0, tzinfo=timezone.utc)
FOLDS_2026 = [
    ("F1_2026-08-27_2026-10-17", "2026-08-27", "2026-10-17"),
    ("F2_2026-10-18_2026-11-09", "2026-10-18", "2026-11-09"),
    ("F3_2026-11-10_2026-12-26", "2026-11-10", "2026-12-26"),
]
DESIGN_B = [
    {"fold": 1, "train_start": "2026-12-03", "train_end": "2026-12-06",
     "test_start": "2026-12-07", "test_end": "2026-12-13"},
    {"fold": 2, "train_start": "2026-12-03", "train_end": "2026-12-13",
     "test_start": "2026-12-14", "test_end": "2026-12-19"},
    {"fold": 3, "train_start": "2026-12-03", "train_end": "2026-12-19",
     "test_start": "2026-12-21", "test_end": "2026-12-27"},
]
NBA_TEAM_MAP = {
    "ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
    "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS",
    "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL", "MEM": "MEM",
    "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NOP": "NO", "NYK": "NY",
    "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR",
    "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTAH", "WAS": "WSH",
}


def log(msg):
    print(f"[fbq990] {msg}", flush=True)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def fee_exact(p):
    p = float(p)
    if not np.isfinite(p):
        return np.nan
    return float(np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0)


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    h = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, h
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv, kind="mergesort")
    ranks = np.arange(1, m + 1)
    # BH q-values
    raw_q = pv[order] * m / ranks
    q_sorted = np.minimum.accumulate(raw_q[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    # Holm adjusted p-values
    raw_h = (m - ranks + 1) * pv[order]
    h_sorted = np.maximum.accumulate(raw_h)
    h_sorted = np.clip(h_sorted, 0.0, 1.0)
    idx = np.where(ok)[0]
    q[idx[order]] = q_sorted
    h[idx[order]] = h_sorted
    return q, h


def cluster_t_p(values, clusters, alternative="greater"):
    """Liang-Zeger cluster-robust t-test for the mean with df=G-1."""
    v = np.asarray(values, dtype=float)
    c = pd.Series(clusters).astype(str).to_numpy()
    ok = np.isfinite(v)
    v, c = v[ok], c[ok]
    if len(v) == 0:
        return np.nan, np.nan, 0
    s = pd.Series(v).groupby(c).agg(["sum", "count"])
    G = len(s)
    if G < 2:
        return np.nan, np.nan, G
    S = s["sum"].to_numpy(float)
    N = s["count"].to_numpy(float)
    est = S.sum() / N.sum()
    var = (G / (G - 1.0)) * np.sum((S - est * N) ** 2) / (N.sum() ** 2)
    se = math.sqrt(max(var, 0.0))
    if se <= 1e-15:
        return est, (0.0 if abs(est) > 1e-15 else np.nan), G
    t = est / se
    df = G - 1
    if alternative == "greater":
        p = float(stats.t.sf(t, df))
    elif alternative == "less":
        p = float(stats.t.cdf(t, df))
    else:
        p = float(2.0 * min(stats.t.sf(t, df), stats.t.cdf(t, df)))
        p = min(max(p, 0.0), 1.0)
    return est, p, G


def boot_mean_by_cluster(values, clusters, B=B_BUCKET, seed=SEED):
    """Nonparametric cluster bootstrap CI for the mean (returns ci, est, draws)."""
    v = np.asarray(values, dtype=float)
    c = pd.Series(clusters).astype(str).to_numpy()
    ok = np.isfinite(v)
    v, c = v[ok], c[ok]
    if len(v) == 0:
        return [None, None], None, np.array([np.nan])
    s = pd.Series(v).groupby(c).agg(["sum", "count"])
    sums = s["sum"].to_numpy(float)
    cnts = s["count"].to_numpy(float)
    G = len(sums)
    if G < 2:
        est = float(sums.sum() / cnts.sum())
        return [est, est], est, np.array([est])
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    for b in range(B):
        idx = rng.integers(0, G, size=G)
        draws[b] = sums[idx].sum() / cnts[idx].sum()
    est = float(sums.sum() / cnts.sum())
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))], est, draws


def boot_mean_ci_simple(values, clusters, B=B_PRIMARY, seed=SEED):
    ci, est, _ = boot_mean_by_cluster(values, clusters, B=B, seed=seed)
    return ci, est


def boot_diff_by_cluster(gaps, bad, clusters, B=B_FEAT, seed=SEED):
    """Bootstrap difference of means good(bad=0) - bad(bad=1) clustered."""
    g = np.asarray(gaps, dtype=float)
    bad = np.asarray(bad, dtype=int)
    c = pd.Series(clusters).astype(str).to_numpy()
    ok = np.isfinite(g)
    g, bad, c = g[ok], bad[ok], c[ok]
    if len(g) == 0:
        return None
    df = pd.DataFrame({"g": g, "bad": bad, "c": c})
    df["sg"] = np.where(df.bad == 0, df.g, 0.0)
    df["cg"] = (df.bad == 0).astype(float)
    df["sb"] = np.where(df.bad == 1, df.g, 0.0)
    df["cb"] = (df.bad == 1).astype(float)
    agg = df.groupby("c")[["sg", "cg", "sb", "cb"]].sum()
    sg, cg = agg.sg.to_numpy(float), agg.cg.to_numpy(float)
    sb, cb = agg.sb.to_numpy(float), agg.cb.to_numpy(float)
    if cg.sum() == 0 or cb.sum() == 0:
        return None
    est = float(sg.sum() / cg.sum() - sb.sum() / cb.sum())
    G = len(agg)
    if G < 2:
        return {"estimate": est, "ci": [est, est], "p_greater": 1.0,
                "p_two": 1.0, "n_clusters": G, "n": int(len(g))}
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    for b in range(B):
        idx = rng.integers(0, G, size=G)
        dg = cg[idx].sum()
        db = cb[idx].sum()
        draws[b] = (sg[idx].sum() / dg if dg > 0 else np.nan) - (sb[idx].sum() / db if db > 0 else np.nan)
    p_greater = float((1.0 + np.sum(draws <= 0.0)) / (B + 1.0))
    p_less = float((1.0 + np.sum(draws >= 0.0)) / (B + 1.0))
    p_two = float(min(1.0, 2.0 * min(p_greater, p_less)))
    return {
        "estimate": est,
        "ci": [float(np.nanpercentile(draws, 2.5)), float(np.nanpercentile(draws, 97.5))],
        "p_greater": p_greater,
        "p_two": p_two,
        "n_clusters": int(G),
        "n": int(len(g)),
    }


def paired_contrast(m, valcol, B=B_PRIMARY, seed=SEED):
    """Paired diff (filtered - unfiltered) stored in valcol, clusters date/anchor."""
    d = np.asarray(m[valcol], dtype=float)
    date_ci, est, draws = boot_mean_by_cluster(d, m["date"].astype(str), B=B, seed=seed)
    game_ci = boot_mean_ci_simple(d, m["anchor_game"].astype(str), B=B, seed=seed + 1)[0]
    dates = m["date"].astype(str).to_numpy()
    est_t, p_greater_t, gcount = cluster_t_p(d, dates, "greater")
    p_greater_boot = float((1.0 + np.sum(draws <= 0.0)) / (B + 1.0))
    p_less_boot = float((1.0 + np.sum(draws >= 0.0)) / (B + 1.0))
    p_two_boot = float(min(1.0, 2.0 * min(p_greater_boot, p_less_boot)))
    return {
        "estimate": float(np.mean(d)) if len(d) else None,
        "ci_date": date_ci,
        "ci_game": game_ci,
        "p_greater_boot": p_greater_boot,
        "p_two_boot": p_two_boot,
        "p_greater_t_date": p_greater_t,
        "n": int(len(d)),
        "n_dates": int(m["date"].nunique()),
        "n_clusters_date": int(gcount),
    }


def add_ledger(ledger, **kw):
    kw["id"] = len(ledger)
    kw.setdefault("family", "")
    kw.setdefault("hypothesis", "")
    kw.setdefault("panel", "")
    kw.setdefault("statistic", "")
    kw.setdefault("estimate", None)
    kw.setdefault("ci_date", [None, None])
    kw.setdefault("ci_game", [None, None])
    kw.setdefault("p", None)
    kw.setdefault("n", None)
    kw.setdefault("dates", None)
    ledger.append(kw)
    return kw


def build_tickets(df, ask_col="ask", bid_col="bid", sport_col="sport", date_col="date",
                  game_col="game", ticker_col="kalshi_ticker", side_col="side",
                  hit_col="outcome_hit", use_filter=False, k=5, floor=0.85, cap=0.95):
    d = df if not use_filter else df[df["avoid"] == 0]
    d = d[d[ask_col].notna() & d[hit_col].notna()]
    d = d[(d[ask_col] >= floor) & (d[ask_col] <= cap)]
    if len(d) == 0:
        return pd.DataFrame()
    d = d.sort_values([sport_col, date_col, ask_col, ticker_col, side_col], kind="mergesort")
    per = d.drop_duplicates([sport_col, date_col, game_col], keep="first")
    rows = []
    for (sport, date), g in per.groupby([sport_col, date_col], sort=True):
        if len(g) < k:
            continue
        sel = g.head(k)
        asks = sel[ask_col].to_numpy(float)
        if np.any(asks <= 0) or np.any(asks >= 1):
            continue
        p = float(np.prod(asks))
        fee = fee_exact(p)
        hit = int(sel[hit_col].astype(int).all())
        cost = p + fee
        ev = float((hit - cost) / cost)
        rows.append({
            sport_col: sport,
            date_col: date,
            "hit": hit,
            "p": p,
            "fee": fee,
            "cost": cost,
            "ev": ev,
            "payout": float(1.0 / p),
            "ask_mean": float(asks.mean()),
            "width_mean": float((sel[ask_col] - sel[bid_col]).mean()) if bid_col in sel else np.nan,
            "anchor_game": str(sel.iloc[0][game_col]),
            "leg_asks": tuple(float(x) for x in asks),
            "leg_games": tuple(str(x) for x in sel[game_col]),
            "leg_tickers": tuple(str(x) for x in sel[ticker_col]),
        })
    out = pd.DataFrame(rows)
    if len(out):
        out = out.rename(columns={sport_col: "sport", date_col: "date"})
        if "sport" not in out.columns:
            out["sport"] = None
    return out


def pair_arms(u, f):
    if len(u) == 0 or len(f) == 0:
        return pd.DataFrame()
    m = u.merge(f, on=["sport", "date"], suffixes=("_u", "_f"))
    if len(m) == 0:
        return m
    m["d_zm"] = m["hit_f"] - m["hit_u"]
    m["d_ev"] = m["ev_f"] - m["ev_u"]
    m["d_payout"] = m["payout_f"] - m["payout_u"]
    m["anchor_game"] = m["anchor_game_f"].astype(str) if "anchor_game_f" in m.columns else m["anchor_game_u"].astype(str)
    return m


def arm_summary(t):
    if len(t) == 0:
        return {"n_tickets": 0, "n_dates": 0}
    return {
        "n_tickets": int(len(t)),
        "n_sport_dates": int(t.groupby(["sport", "date"]).ngroups),
        "n_dates": int(t["date"].nunique()),
        "zero_miss_rate": float(t["hit"].mean()),
        "median_payout": float(t["payout"].median()),
        "mean_payout": float(t["payout"].mean()),
        "mean_fee_adjusted_ev_per_dollar": float(t["ev"].mean()),
        "mean_p": float(t["p"].mean()),
        "mean_fee": float(t["fee"].mean()),
        "sports": t.groupby("sport").size().to_dict(),
    }


def primary_filter_avoid(panel):
    """Set avoid flags for primary/F3 leg panels with generic columns."""
    for c in ["width", "avoid"]:
        if c in panel.columns:
            panel = panel.drop(columns=[c])
    panel = panel.copy()
    panel["width"] = panel["ask"] - panel["bid"]
    if "stat_family" in panel.columns:
        is_total = panel["stat_family"].astype(str).eq("Total")
    else:
        is_total = panel["market_type"].astype(str).str.lower().str.contains("total")
    panel["avoid"] = (
        (panel["width"] > 0.05) | is_total | (panel["side"].astype(str) == "yes") |
        panel["ask"].between(0.89, 0.91)
    ).astype(int)
    return panel


def bucket_cells(panel, panel_name, ledger, B=B_BUCKET, seed=SEED, sports=None,
                 do_folds=False, date_col="date", game_col="game"):
    buckets = {
        "width>5c": lambda d: d["width"] > 0.05,
        "Totals": lambda d: (
            d["stat_family"].astype(str).eq("Total") if "stat_family" in d.columns
            else d["market_type"].astype(str).str.lower().str.contains("total")),
        "side=yes": lambda d: d["side"].astype(str) == "yes",
        "ask 0.89-0.91": lambda d: d["ask"].between(0.89, 0.91),
    }
    if sports is None:
        sports = sorted(panel["sport"].dropna().unique().tolist())
    cells = []
    for bname, bfun in buckets.items():
        cond_all = bfun(panel)
        for sport in sports:
            sub = panel[panel["sport"] == sport]
            if len(sub) == 0:
                continue
            cond = cond_all.loc[sub.index]
            x = sub[cond]
            n = int(len(x))
            entry = {
                "bucket": bname, "sport": sport, "panel": panel_name,
                "n": n, "n_dates": int(x[date_col].nunique()) if n else 0,
                "n_games": int(x[game_col].nunique()) if n else 0,
            }
            if n == 0:
                entry.update({"hit": None, "ask": None, "gap_pp": None,
                              "ci_date": [None, None], "ci_game": [None, None],
                              "p_one_lower": None, "folds_negative": 0,
                              "folds_evaluable": 0})
                cells.append(entry)
                add_ledger(ledger, family=f"bucket_sport_{panel_name}",
                           hypothesis="AVOID bucket gap<0 (negative hit-ask)",
                           panel=panel_name, statistic=f"{bname} x {sport}", estimate=None,
                           p=None, n=0, dates=0,
                           extra={"bucket": bname, "sport": sport})
                continue
            gap = x["outcome_hit"].astype(float) - x["ask"].astype(float)
            est_pp = float(100.0 * gap.mean())
            _, p_one, _ = cluster_t_p(gap.to_numpy(float), x[date_col].astype(str).to_numpy(), "less")
            dci = boot_mean_by_cluster(gap.to_numpy(float), x[date_col].astype(str).to_numpy(),
                                       B=min(B, 500), seed=seed)[0]
            gci = boot_mean_by_cluster(gap.to_numpy(float), x[game_col].astype(str).to_numpy(),
                                       B=min(B, 500), seed=seed + 1)[0]
            entry.update({
                "hit": float(x["outcome_hit"].mean()),
                "ask": float(x["ask"].mean()),
                "gap_pp": est_pp,
                "ci_date_pp": [None if v is None else 100.0 * v for v in dci],
                "ci_game_pp": [None if v is None else 100.0 * v for v in gci],
                "p_one_lower": p_one,
            })
            if do_folds:
                fold_results = []
                # sport-season fold(s)
                if sport == "NCAAB":
                    fold_masks = [("NCAAB_2025-26", x[date_col].astype(str) < "2026-07-01"),
                                  ("NCAAB_2026-27", x[date_col].astype(str) >= "2026-07-01")]
                else:
                    fold_masks = [(f"{sport}_2026-27", pd.Series(True, index=x.index))]
                for flabel, fa, fb in FOLDS_2026:
                    fm = (x[date_col].astype(str) >= fa) & (x[date_col].astype(str) <= fb)
                    fold_masks.append((flabel, fm))
                for flabel, fm in fold_masks:
                    fx = x[fm]
                    if len(fx) < 20:
                        continue
                    fgap = 100.0 * (fx["outcome_hit"].astype(float) - fx["ask"].astype(float)).mean()
                    fold_results.append({"fold": flabel, "n": int(len(fx)),
                                         "gap_pp": float(fgap), "negative": bool(fgap < 0)})
                entry["folds"] = fold_results
                entry["folds_negative"] = int(sum(1 for r in fold_results if r["negative"]))
                entry["folds_evaluable"] = int(len(fold_results))
            cells.append(entry)
            add_ledger(ledger, family=f"bucket_sport_{panel_name}",
                       hypothesis="AVOID bucket gap<0 (negative hit-ask)",
                       panel=panel_name, statistic=f"{bname} x {sport}",
                       estimate=est_pp, ci_date=entry.get("ci_date_pp", [None, None]),
                       ci_game=entry.get("ci_game_pp", [None, None]),
                       p=p_one, n=n, dates=entry["n_dates"],
                       extra={"bucket": bname, "sport": sport,
                              "folds_negative": entry.get("folds_negative"),
                              "folds_evaluable": entry.get("folds_evaluable")})
    return cells


# ---------------------------------------------------------------------------
# Feature discovery helpers
# ---------------------------------------------------------------------------

def add_prior_features(g, key_col, date_col, val_cols):
    g = g.sort_values([key_col, date_col]).copy()
    for c in val_cols:
        v = pd.to_numeric(g[c], errors="coerce")
        csum = v.groupby(g[key_col]).cumsum()
        cnt = v.notna().astype(int).groupby(g[key_col]).cumsum()
        cur_cnt = v.notna().astype(int)
        prior_sum = csum - v.fillna(0.0)
        prior_cnt = cnt - cur_cnt
        g["prior_" + c] = np.where(prior_cnt > 0, prior_sum / prior_cnt, np.nan)
    return g


def wf_date_feature_test(df, feature, date_col, game_col, min_train_dates=3,
                         min_train_rows=100, B=B_FEAT, seed=SEED):
    """Strict date-expanding WF test of a candidate feature on leg gap."""
    d = df[[date_col, game_col, feature, "outcome_hit", "ask"]].copy()
    d["gap"] = pd.to_numeric(d["outcome_hit"], errors="coerce") - pd.to_numeric(d["ask"], errors="coerce")
    d[feature] = pd.to_numeric(d[feature], errors="coerce")
    d = d.dropna(subset=[date_col, game_col, feature, "gap"])
    if len(d) == 0:
        return {"evaluable": False, "reason": "no matched rows"}
    d[date_col] = d[date_col].astype(str)
    dates = sorted(d[date_col].unique())
    recs = []
    direction_records = []
    for di, dt in enumerate(dates):
        prior = d[d[date_col] < dt]
        if len(prior) == 0:
            continue
        if prior[date_col].nunique() < min_train_dates or len(prior) < min_train_rows:
            continue
        thr = float(prior[feature].median())
        high = prior[feature] > thr
        low = ~high
        if high.sum() == 0 or low.sum() == 0:
            continue
        high_gap = float(prior.loc[high, "gap"].mean())
        low_gap = float(prior.loc[low, "gap"].mean())
        bad_high = bool(high_gap < low_gap)
        test = d[d[date_col] == dt]
        if len(test) == 0:
            continue
        is_high_t = test[feature] > thr
        bad = is_high_t.to_numpy() if bad_high else (~is_high_t).to_numpy()
        test_bad = pd.DataFrame({
            "date": test[date_col].to_numpy(),
            "game": test[game_col].astype(str).to_numpy(),
            "gap": test["gap"].to_numpy(float),
            "bad": bad.astype(int),
        })
        recs.append(test_bad)
        direction_records.append({"test_date": dt, "threshold": thr,
                                  "bad_high": bad_high, "n_test": int(len(test))})
    if len(recs) == 0:
        return {"evaluable": False, "reason": "insufficient prior dates/rows",
                "n_matched": int(len(d)), "n_dates": int(d[date_col].nunique())}
    oos = pd.concat(recs, ignore_index=True)
    if oos["bad"].nunique() < 2:
        return {"evaluable": False, "reason": "one class in OOS", "n_matched": int(len(d))}
    date_res = boot_diff_by_cluster(oos["gap"], oos["bad"], oos["date"], B=B, seed=seed)
    game_res = boot_diff_by_cluster(oos["gap"], oos["bad"], oos["game"], B=B, seed=seed + 1)
    pool_diff = float(oos.loc[oos.bad == 0, "gap"].mean() - oos.loc[oos.bad == 1, "gap"].mean())
    return {
        "evaluable": True,
        "n_matched": int(len(d)),
        "n_dates_matched": int(d[date_col].nunique()),
        "n_oos_rows": int(len(oos)),
        "n_oos_dates": int(oos["date"].nunique()),
        "n_oos_games": int(oos["game"].nunique()),
        "estimate_pp": 100.0 * pool_diff,
        "ci_date_pp": [100.0 * v for v in date_res["ci"]],
        "ci_game_pp": [100.0 * v for v in game_res["ci"]] if game_res else [None, None],
        "p_greater_date_boot": date_res["p_greater"],
        "p_two_date_boot": date_res["p_two"],
        "p_two_game_boot": game_res["p_two"] if game_res else None,
        "n_direction_dates": len(direction_records),
        "frac_dates_bad_high": float(np.mean([r["bad_high"] for r in direction_records])),
    }


def wf_season_feature_test(df, feature, season_col, date_col, game_col,
                           test_seasons=("2024-25", "2025-26"),
                           season_order=("2023-24", "2024-25", "2025-26"),
                           min_train_rows=1000, B=B_FEAT, seed=SEED):
    d = df[[season_col, date_col, game_col, feature, "outcome_hit", "ask"]].copy()
    d["gap"] = pd.to_numeric(d["outcome_hit"], errors="coerce") - pd.to_numeric(d["ask"], errors="coerce")
    d[feature] = pd.to_numeric(d[feature], errors="coerce")
    d = d.dropna(subset=[season_col, date_col, game_col, feature, "gap"])
    if len(d) == 0:
        return {"evaluable": False, "reason": "no matched rows"}
    recs = []
    dirs = []
    for ts in test_seasons:
        prior = d[d[season_col].isin([s for s in season_order if s < ts])]
        test = d[d[season_col] == ts]
        if len(prior) < min_train_rows or len(test) == 0:
            continue
        thr = float(prior[feature].median())
        high = prior[feature] > thr
        low = ~high
        if high.sum() == 0 or low.sum() == 0:
            continue
        bad_high = bool(prior.loc[high, "gap"].mean() < prior.loc[low, "gap"].mean())
        is_high_t = test[feature] > thr
        bad = is_high_t.to_numpy() if bad_high else (~is_high_t).to_numpy()
        recs.append(pd.DataFrame({
            "season": ts,
            "date": test[date_col].astype(str).to_numpy(),
            "game": test[game_col].astype(str).to_numpy(),
            "gap": test["gap"].to_numpy(float),
            "bad": bad.astype(int),
        }))
        dirs.append({"test_season": ts, "threshold": thr, "bad_high": bad_high,
                     "n_train": int(len(prior)), "n_test": int(len(test))})
    if len(recs) == 0:
        return {"evaluable": False, "reason": "insufficient prior seasons/rows",
                "n_matched": int(len(d))}
    oos = pd.concat(recs, ignore_index=True)
    if oos["bad"].nunique() < 2:
        return {"evaluable": False, "reason": "one class in OOS", "n_matched": int(len(d))}
    date_res = boot_diff_by_cluster(oos["gap"], oos["bad"], oos["date"], B=B, seed=seed)
    game_res = boot_diff_by_cluster(oos["gap"], oos["bad"], oos["game"], B=B, seed=seed + 1)
    pool_diff = float(oos.loc[oos.bad == 0, "gap"].mean() - oos.loc[oos.bad == 1, "gap"].mean())
    return {
        "evaluable": True,
        "n_matched": int(len(d)),
        "n_dates_matched": int(d[date_col].nunique()),
        "n_oos_rows": int(len(oos)),
        "n_oos_dates": int(oos["date"].nunique()),
        "n_oos_games": int(oos["game"].nunique()),
        "estimate_pp": 100.0 * pool_diff,
        "ci_date_pp": [100.0 * v for v in date_res["ci"]],
        "ci_game_pp": [100.0 * v for v in game_res["ci"]] if game_res else [None, None],
        "p_greater_date_boot": date_res["p_greater"],
        "p_two_date_boot": date_res["p_two"],
        "p_two_game_boot": game_res["p_two"] if game_res else None,
        "directions": dirs,
    }


def parse_nfl_code_to_key(code, teams):
    s = str(code)
    for t in teams:
        if s.startswith(t):
            rest = s[len(t):]
            m = re.match(r"^([A-Z])([A-Z]+)(\d+)$", rest)
            if m:
                return f"{t}|{m.group(1)}{m.group(2)}"
    return None


def parse_nba_code_to_key(code):
    s = str(code)
    if len(s) < 5:
        return None
    team = s[:3]
    if team not in NBA_TEAM_MAP:
        return None
    rest = s[3:]
    m = re.match(r"^([A-Z])([A-Z]+)(\d+)$", rest)
    if not m:
        return None
    return f"{NBA_TEAM_MAP[team]}|{m.group(1)}{m.group(2)}"


def build_nfl_feature_panel(kalshi):
    cols = ["game_id", "game_date", "team", "player", "norm_name", "position",
            "offense_snaps", "offense_pct", "team_pass_oe", "route_participation_proxy",
            "targets", "air_yards", "red_zone_share", "red_zone_opps",
            "rec_yards", "receptions", "carries"]
    nfl = pd.read_parquet(BASE / "research/feature_mart/pbp/nfl_opportunity.parquet")
    keep = [c for c in cols if c in nfl.columns]
    keep = sorted(set(keep))
    nfl = nfl[keep].copy()
    nfl["norm"] = nfl["norm_name"].astype(str).str.lower().str.replace(r"[^a-z ]", "", regex=True).str.strip()
    parts = nfl["norm"].str.split()
    nfl["key"] = nfl["team"].astype(str) + "|" + parts.str[0].str[:1].str.upper() + \
        parts.str[-1].str.upper().str.replace("'", "", regex=False)
    nfl["game_date"] = nfl["game_date"].astype(str)
    # team rest days from unique team game dates
    td = nfl[["team", "game_date"]].drop_duplicates().sort_values(["team", "game_date"])
    td["prev_date"] = td.groupby("team")["game_date"].shift()
    td["rest_days"] = (pd.to_datetime(td["game_date"]) - pd.to_datetime(td["prev_date"])).dt.days
    nfl = nfl.merge(td[["team", "game_date", "rest_days"]], on=["team", "game_date"], how="left")
    # player-game values
    nfl["v_pass_oe"] = pd.to_numeric(nfl["team_pass_oe"], errors="coerce")
    nfl["v_route"] = pd.to_numeric(nfl["route_participation_proxy"], errors="coerce")
    tgt = pd.to_numeric(nfl["targets"], errors="coerce")
    ay = pd.to_numeric(nfl["air_yards"], errors="coerce")
    nfl["v_adot"] = np.where(tgt > 0, ay / tgt, np.nan)
    nfl["v_rz"] = pd.to_numeric(nfl["red_zone_share"], errors="coerce")
    nfl["v_snap"] = pd.to_numeric(nfl["offense_pct"], errors="coerce")
    rec = pd.to_numeric(nfl["receptions"], errors="coerce")
    ry = pd.to_numeric(nfl["rec_yards"], errors="coerce")
    nfl["v_yac"] = np.where(rec > 0, (ry - ay) / rec, np.nan)
    nfl["v_rest"] = pd.to_numeric(nfl["rest_days"], errors="coerce")
    val_cols = ["v_pass_oe", "v_route", "v_adot", "v_rz", "v_snap", "v_yac", "v_rest"]
    # aggregate duplicate (date,key)
    nfl_pg = nfl.groupby(["game_date", "key"], as_index=False)[val_cols].mean()
    nfl_pg = add_prior_features(nfl_pg, "key", "game_date",
                                [c for c in val_cols if c != "v_rest"] + ["v_rest"])
    # Kalshi NFL player legs
    kf = kalshi[kalshi["sport"] == "NFL"].copy()
    teams = sorted(set(nfl["team"].dropna().astype(str).unique()), key=len, reverse=True)
    kf["key"] = kf["player"].map(lambda c: parse_nfl_code_to_key(c, teams))
    kf["date"] = kf["date"].astype(str)
    matched = kf[kf["key"].notna()].merge(
        nfl_pg, left_on=["date", "key"], right_on=["game_date", "key"], how="left")
    prior_cols = ["prior_" + c for c in val_cols]
    matched = matched[matched[prior_cols].notna().any(axis=1)].copy()
    matched["game_cluster"] = matched["game"].astype(str)
    return matched, {
        "source_file": "research/feature_mart/pbp/nfl_opportunity.parquet",
        "verified_columns": keep,
        "kalshi_nfl_legs": int(len(kf)),
        "matched_legs": int(matched["key"].isin(nfl_pg["key"]).sum()),
        "matched_dates": int(matched["date"].nunique()),
        "nfl_pbp_dates": [str(nfl["game_date"].min()), str(nfl["game_date"].max())],
    }


def build_nba_feature_panel(kalshi):
    box = pd.read_parquet(BASE / "research/feature_mart/pbp/nba_player_box.parquet")
    keep_box = [c for c in ["game_id", "slate_date_et", "team_abbrev", "player_name",
                            "starter", "did_not_play", "minutes_box", "q1_minutes",
                            "q4_minutes", "fga", "tpa", "tpm", "usage_proxy_per_min"]
                if c in box.columns]
    box = box[keep_box].copy()
    box["norm"] = box["player_name"].astype(str).str.lower().str.replace(r"[^a-z ]", "", regex=True).str.strip()
    parts = box["norm"].str.split()
    box["key"] = box["team_abbrev"].astype(str) + "|" + parts.str[0].str[:1].str.upper() + parts.str[-1].str.upper()
    box["slate_date_et"] = box["slate_date_et"].astype(str)
    mb = pd.to_numeric(box["minutes_box"], errors="coerce")
    box["v_q1share"] = np.where(mb > 0, pd.to_numeric(box["q1_minutes"], errors="coerce") / mb, np.nan)
    box["v_usage"] = pd.to_numeric(box["usage_proxy_per_min"], errors="coerce")
    fga = pd.to_numeric(box["fga"], errors="coerce")
    box["v_three_rate"] = np.where(fga > 0, pd.to_numeric(box["tpa"], errors="coerce") / fga, np.nan)
    # stint microstructure from nba_stints
    st = pd.read_parquet(BASE / "research/feature_mart/pbp/nba_stints.parquet")
    st_cols = [c for c in ["game_id", "slate_date_et", "player_name", "duration_sec"] if c in st.columns]
    st = st[st_cols].copy()
    st["v_stint_min"] = pd.to_numeric(st["duration_sec"], errors="coerce") / 60.0
    stg = st.groupby(["game_id", "player_name"], as_index=False)["v_stint_min"].mean()
    box = box.merge(stg, on=["game_id", "player_name"], how="left")
    val_cols = ["v_q1share", "v_usage", "v_three_rate", "v_stint_min"]
    pg = box.groupby(["slate_date_et", "key"], as_index=False)[val_cols].mean()
    pg = add_prior_features(pg, "key", "slate_date_et", val_cols)
    kn = kalshi[kalshi["sport"] == "NBA"].copy()
    kn["key"] = kn["player"].map(parse_nba_code_to_key)
    kn["date"] = kn["date"].astype(str)
    matched = kn[kn["key"].notna()].merge(
        pg, left_on=["date", "key"], right_on=["slate_date_et", "key"], how="left")
    prior_cols = ["prior_" + c for c in val_cols]
    matched = matched[matched[prior_cols].notna().any(axis=1)].copy()
    matched["game_cluster"] = matched["game"].astype(str)
    return matched, {
        "source_files": ["research/feature_mart/pbp/nba_player_box.parquet",
                         "research/feature_mart/pbp/nba_stints.parquet"],
        "verified_columns": keep_box + st_cols,
        "kalshi_nba_legs": int(len(kn)),
        "matched_legs": int(matched["key"].isin(pg["key"]).sum()),
        "matched_dates": int(matched["date"].nunique()),
        "pbp_dates": sorted(box["slate_date_et"].dropna().unique().tolist()),
    }


def build_duckdb_market_panel():
    f = pd.read_parquet(BASE / "research/gb200_zero_miss/inputs/fs_parlay_legs.parquet",
                        columns=["sport", "season", "date", "gid", "player_key", "market",
                                 "side", "line", "ask", "fair", "price_source", "hit"])
    cm = f[(f["price_source"] == "consensus_main") & (f["side"] == "YES")].copy()
    cm["abs_spread"] = cm["ask"] - cm["fair"]
    cm = cm[(cm["ask"] > 0) & (cm["ask"] < 1) & (cm["abs_spread"] > 0) & (cm["abs_spread"] <= 0.05)].copy()
    try:
        pl = pd.read_parquet(
            BASE / "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet",
            columns=["slate_date_et", "player", "market", "line", "book", "vig",
                     "over_fair_novig", "hours_before_commence", "is_pregame", "snapshot_ts"])
    except Exception as e:
        log(f"prop_lines load error: {e}")
        return pd.DataFrame(), {"error": str(e)}
    pl = pl[pl["is_pregame"] == True].copy()
    pl["player_key"] = pl["player"].astype(str).str.lower().str.strip()
    pl["market2"] = pl["market"].map({"player_points": "pts", "player_rebounds": "reb",
                                      "player_assists": "ast", "player_threes": "tpm"})
    pl = pl[pl["market2"].notna() & pl["line"].notna()].copy()
    pl["hours"] = pd.to_numeric(pl["hours_before_commence"], errors="coerce")
    # last-hour pregame window (closest to tip); fallback to wider pregame if match is thin
    for window in [(0, 6), (0, 24)]:
        pw = pl[(pl["hours"] >= window[0]) & (pl["hours"] <= window[1])].copy()
        agg = pw.groupby(["slate_date_et", "player_key", "market2", "line"]).agg(
            n_books=("book", "nunique"),
            vig=("vig", "mean"),
            disp=("over_fair_novig", "std"),
            hours=("hours", "min"),
            n_rows=("book", "size"),
        ).reset_index()
        m = cm.merge(agg, left_on=["date", "player_key", "market", "line"],
                     right_on=["slate_date_et", "player_key", "market2", "line"], how="left")
        matched_n = int(m["n_books"].notna().sum())
        if matched_n >= 50000:
            break
    m = m[m["n_books"].notna()].copy()
    m = m.rename(columns={"vig": "v_vig", "disp": "v_disp",
                          "n_books": "v_n_books", "hours": "v_hours"})
    m["outcome_hit"] = pd.to_numeric(m["hit"], errors="coerce")
    m["date"] = m["date"].astype(str)
    m["game_cluster"] = m["gid"].astype(str)
    return m, {
        "source_file": "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet (from read-only data/odds_hist.db derived feature_mart)",
        "verified_columns": ["slate_date_et", "player", "market", "line", "book",
                             "vig", "over_fair_novig", "hours_before_commence",
                             "is_pregame", "snapshot_ts"],
        "consensus_main_yes_legs_after_spread_filter": int(len(cm)),
        "matched_rows": int(len(m)),
        "matched_dates": int(m["date"].nunique()),
        "seasons": cm["season"].value_counts().to_dict(),
        "window_used": window,
        "total_consensus_main_ask_85_95": int(((f["price_source"] == "consensus_main") &
                                               f["side"].isin(["YES", "NO"]) &
                                               f["ask"].between(0.85, 0.95)).sum()),
    }


def f3_model_check(panel):
    """Design B fold-train-only logistic model vs Kalshi mid on test dates."""
    d = panel[(panel["ask"] > 0) & (panel["ask"] < 1) & panel["bid"].notna()].copy()
    d = d[d["outcome_hit"].notna()].copy()
    d["mid"] = (pd.to_numeric(d["bid"], errors="coerce") + pd.to_numeric(d["ask"], errors="coerce")) / 2.0
    d = d[d["mid"].between(0.01, 0.99)].copy()
    # feature matrix
    Xdf = pd.DataFrame(index=d.index)
    Xdf["logit_ask"] = np.log(d["ask"] / (1.0 - d["ask"]))
    Xdf["width"] = d["ask"] - d["bid"]
    Xdf["side_yes"] = (d["side"].astype(str) == "yes").astype(float)
    Xdf["avoid_width"] = (d["width"] > 0.05).astype(float)
    Xdf["avoid_total"] = d["market_type"].astype(str).str.lower().str.contains("total").astype(float)
    Xdf["avoid_askband"] = d["ask"].between(0.89, 0.91).astype(float)
    Xdf["avoid_yes"] = (d["side"].astype(str) == "yes").astype(float)
    mt = pd.get_dummies(d["market_type"].astype(str), prefix="mt", drop_first=True, dtype=float)
    sp = pd.get_dummies(d["sport"].astype(str), prefix="sp", drop_first=True, dtype=float)
    Xdf = pd.concat([Xdf, mt, sp], axis=1)
    y = d["outcome_hit"].astype(int).to_numpy()
    test_records = []
    fold_metrics = []
    for fold in DESIGN_B:
        tr = (d["date"] >= fold["train_start"]) & (d["date"] <= fold["train_end"])
        te = (d["date"] >= fold["test_start"]) & (d["date"] <= fold["test_end"])
        if tr.sum() < 100 or te.sum() < 20 or y[tr].min() == y[tr].max():
            fold_metrics.append({"fold": fold["fold"], "evaluable": False,
                                 "n_train": int(tr.sum()), "n_test": int(te.sum())})
            continue
        clf = LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs")
        clf.fit(Xdf.loc[tr].to_numpy(float), y[tr])
        p_model = clf.predict_proba(Xdf.loc[te].to_numpy(float))[:, 1]
        p_mid = d.loc[te, "mid"].to_numpy(float)
        yt = y[te]
        eps = 1e-6
        brier_m = (p_model - yt) ** 2
        brier_mid = (p_mid - yt) ** 2
        ll_m = -(yt * np.log(np.clip(p_model, eps, 1 - eps)) + (1 - yt) * np.log(np.clip(1 - p_model, eps, 1 - eps)))
        ll_mid = -(yt * np.log(np.clip(p_mid, eps, 1 - eps)) + (1 - yt) * np.log(np.clip(1 - p_mid, eps, 1 - eps)))
        fd = pd.DataFrame({
            "fold": fold["fold"], "date": d.loc[te, "date"].to_numpy(),
            "game": d.loc[te, "game"].astype(str).to_numpy(),
            "brier_delta": brier_m - brier_mid,
            "ll_delta": ll_m - ll_mid,
            "brier_model": brier_m, "brier_mid": brier_mid,
        })
        test_records.append(fd)
        fold_metrics.append({
            "fold": fold["fold"], "evaluable": True,
            "n_train": int(tr.sum()), "n_test": int(te.sum()),
            "brier_model": float(brier_m.mean()), "brier_mid": float(brier_mid.mean()),
            "brier_delta": float((brier_m - brier_mid).mean()),
            "logloss_model": float(ll_m.mean()), "logloss_mid": float(ll_mid.mean()),
            "logloss_delta": float((ll_m - ll_mid).mean()),
            "train_dates": [fold["train_start"], fold["train_end"]],
            "test_dates": [fold["test_start"], fold["test_end"]],
        })
    if not test_records:
        return {"evaluable": False, "fold_metrics": fold_metrics}
    oos = pd.concat(test_records, ignore_index=True)
    out = {"evaluable": True, "n_oos_rows": int(len(oos)), "n_oos_dates": int(oos["date"].nunique()),
           "fold_metrics": fold_metrics, "b1_market_close": None,
           "b1_note": "B1_market_close full real-vig close is not archived for this quote panel; Kalshi mid is available."}
    for met, col in [("brier", "brier_delta"), ("logloss", "ll_delta")]:
        vals = oos[col].to_numpy(float)
        est = float(vals.mean())
        dci = boot_mean_by_cluster(vals, oos["date"].astype(str), B=500, seed=SEED + (11 if met == "brier" else 12))[0]
        gci = boot_mean_by_cluster(vals, oos["game"].astype(str), B=500, seed=SEED + (21 if met == "brier" else 22))[0]
        _, p_less, _ = cluster_t_p(vals, oos["date"].astype(str), "less")
        out[met] = {
            "delta_model_minus_mid": est,
            "ci_date": dci, "ci_game": gci,
            "p_less_t_date": p_less,
            "n": int(len(vals)), "n_dates": int(oos["date"].nunique()),
        }
    return out


# ---------------------------------------------------------------------------
# Main evaluation
# ---------------------------------------------------------------------------

def main():
    # No-overwrite guard for untracked existing study reports
    for p in [OUT_MD, OUT_JSON, OUT_PREDS]:
        if p.exists():
            try:
                r = subprocess.run(["git", "-C", str(BASE), "ls-files", "--error-unmatch", str(p.relative_to(BASE))],
                                   capture_output=True, text=True)
                if r.returncode == 0:
                    raise SystemExit(f"Refusing to overwrite git-tracked file: {p}")
            except FileNotFoundError:
                pass
    ledger = []
    analysis = {"study": "FBQ-990", "generated_utc": utc_now(),
                "preregistration": str(PREREG.relative_to(BASE)),
                "preregistration_written_before_scoring": True}

    # ---------------- Primary panel ----------------
    log("loading primary Kalshi 85-95c leg panel")
    kp = pd.read_csv(BASE / "research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz",
                     compression="gzip")
    kp["date"] = kp["date"].astype(str)
    kp["game"] = kp["game"].astype(str)
    kp["outcome_hit"] = pd.to_numeric(kp["outcome_hit"], errors="coerce")
    kp["ask"] = pd.to_numeric(kp["ask"], errors="coerce")
    kp["bid"] = pd.to_numeric(kp["bid"], errors="coerce")
    kp = kp[kp["ask"].notna() & kp["outcome_hit"].notna()].copy()
    kp["outcome_hit"] = kp["outcome_hit"].astype(int)
    kp = primary_filter_avoid(kp)
    primary_cov = {
        "rows": int(len(kp)),
        "sports": kp.groupby("sport").size().to_dict(),
        "date_min": str(kp["date"].min()), "date_max": str(kp["date"].max()),
        "unique_et_dates": int(kp["date"].nunique()),
        "unique_ticker_side": int(kp.groupby(["kalshi_ticker", "side"]).ngroups),
        "qmb_min": float(pd.to_numeric(kp["quote_minutes_before_start"], errors="coerce").min()),
        "qmb_negative_rows": int((pd.to_numeric(kp["quote_minutes_before_start"], errors="coerce") < 0).sum()),
        "outcome_hit_rate": float(kp["outcome_hit"].mean()),
        "ask_mean": float(kp["ask"].mean()),
        "width_gt_5c_rows": int((kp["width"] > 0.05).sum()),
        "avoid_row_share": float(kp["avoid"].mean()),
        "holdout_rows_ge_2026_12_28": int((kp["date"] >= "2026-12-28").sum()),
        "translated_main_fair_used": 0,
    }
    analysis["primary_data_coverage"] = primary_cov
    log(f"primary panel rows={len(kp)} sports={primary_cov['sports']}")

    # Primary tickets
    u = build_tickets(kp, ticker_col="kalshi_ticker", game_col="game", date_col="date",
                      sport_col="sport", use_filter=False)
    f = build_tickets(kp, ticker_col="kalshi_ticker", game_col="game", date_col="date",
                      sport_col="sport", use_filter=True)
    paired = pair_arms(u, f)
    prim_u = arm_summary(u)
    prim_f = arm_summary(f)
    prim = {
        "unfiltered": prim_u, "filtered": prim_f,
        "paired_n_tickets": int(len(paired)),
        "paired_n_dates": int(paired["date"].nunique()) if len(paired) else 0,
        "paired_n_sports": int(paired["sport"].nunique()) if len(paired) else 0,
    }
    if len(paired):
        prim["paired_zero_miss_diff"] = paired_contrast(paired, "d_zm", B=B_PRIMARY, seed=SEED)
        prim["paired_ev_diff"] = paired_contrast(paired, "d_ev", B=B_PRIMARY, seed=SEED + 2)
        prim["median_payout_unfiltered"] = float(paired["payout_u"].median())
        prim["median_payout_filtered"] = float(paired["payout_f"].median())
        prim["median_payout_condition_met"] = bool(
            prim["median_payout_filtered"] >= prim["median_payout_unfiltered"])
        # per-sport paired
        per_sport = {}
        for sport in sorted(paired["sport"].unique()):
            sub = paired[paired["sport"] == sport]
            if len(sub) == 0:
                continue
            zr = paired_contrast(sub, "d_zm", B=1000, seed=SEED + 3)
            er = paired_contrast(sub, "d_ev", B=1000, seed=SEED + 4)
            per_sport[sport] = {
                "n_paired": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                "zero_miss_u": float(sub["hit_u"].mean()), "zero_miss_f": float(sub["hit_f"].mean()),
                "zero_miss_diff": zr, "ev_diff": er,
                "median_payout_u": float(sub["payout_u"].median()),
                "median_payout_f": float(sub["payout_f"].median()),
                "mean_ev_u": float(sub["ev_u"].mean()), "mean_ev_f": float(sub["ev_f"].mean()),
            }
            add_ledger(ledger, family="primary_ticket_sport", hypothesis="filtered raises zero-miss",
                       panel="primary_kalshi_85_95", statistic=f"zero_miss_diff|{sport}",
                       estimate=zr["estimate"], ci_date=zr["ci_date"], ci_game=zr["ci_game"],
                       p=zr["p_greater_boot"], n=zr["n"], dates=zr["n_dates"])
            add_ledger(ledger, family="primary_ticket_sport", hypothesis="filtered raises fee-adjusted EV",
                       panel="primary_kalshi_85_95", statistic=f"ev_diff|{sport}",
                       estimate=er["estimate"], ci_date=er["ci_date"], ci_game=er["ci_game"],
                       p=er["p_greater_boot"], n=er["n"], dates=er["n_dates"])
        prim["per_sport"] = per_sport
        # season-fold paired results (full-season folds)
        fold_defs = [
            ("NCAAB_2025-26", "NCAAB", "2025-11-03", "2026-03-31"),
            ("NCAAB_2026-27", "NCAAB", "2026-11-01", "2026-12-26"),
            ("NBA_2026-27", "NBA", "2026-10-21", "2026-12-26"),
            ("NCAAF_2026-27", "NCAAF", "2026-08-27", "2026-11-28"),
            ("NFL_2026-27", "NFL", "2026-09-27", "2026-12-26"),
            ("NHL_2026-27", "NHL", "2026-10-21", "2026-12-26"),
        ]
        fold_out = []
        for label, sport, d0, d1 in fold_defs:
            sub = paired[(paired["sport"] == sport) & (paired["date"] >= d0) & (paired["date"] <= d1)]
            if len(sub) == 0:
                fold_out.append({"fold": label, "n_paired": 0, "evaluable": False})
                continue
            zr = paired_contrast(sub, "d_zm", B=1000, seed=SEED + 5)
            er = paired_contrast(sub, "d_ev", B=1000, seed=SEED + 6)
            fold_out.append({
                "fold": label, "n_paired": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                "evaluable": True,
                "zero_miss_u": float(sub["hit_u"].mean()),
                "zero_miss_f": float(sub["hit_f"].mean()),
                "zero_miss_diff": float(sub["d_zm"].mean()),
                "ev_u": float(sub["ev_u"].mean()), "ev_f": float(sub["ev_f"].mean()),
                "ev_diff": float(sub["d_ev"].mean()),
                "median_payout_u": float(sub["payout_u"].median()),
                "median_payout_f": float(sub["payout_f"].median()),
                "zero_miss_p": zr["p_greater_boot"], "ev_p": er["p_greater_boot"],
            })
            add_ledger(ledger, family="primary_ticket_season_fold",
                       hypothesis="filtered raises zero-miss in full-season fold",
                       panel="primary_kalshi_85_95", statistic=f"zero_miss_diff|{label}",
                       estimate=float(sub["d_zm"].mean()), ci_date=zr["ci_date"],
                       ci_game=zr["ci_game"], p=zr["p_greater_boot"],
                       n=int(len(sub)), dates=int(sub["date"].nunique()))
            add_ledger(ledger, family="primary_ticket_season_fold",
                       hypothesis="filtered raises fee-adjusted EV in full-season fold",
                       panel="primary_kalshi_85_95", statistic=f"ev_diff|{label}",
                       estimate=float(sub["d_ev"].mean()), ci_date=er["ci_date"],
                       ci_game=er["ci_game"], p=er["p_greater_boot"],
                       n=int(len(sub)), dates=int(sub["date"].nunique()))
        prim["season_folds"] = fold_out
        eval_folds = [r for r in fold_out if r.get("evaluable")]
        prim["full_season_folds_evaluable"] = len(eval_folds)
        prim["full_season_folds_zero_miss_positive"] = int(sum(1 for r in eval_folds if r["zero_miss_diff"] > 0))
        prim["full_season_folds_ev_positive"] = int(sum(1 for r in eval_folds if r["ev_diff"] > 0))
        # G1-strict narrow-spread sensitivity
        kp_narrow = kp[kp["width"] <= 0.05].copy()
        kp_narrow["avoid"] = (
            kp_narrow["stat_family"].astype(str).eq("Total") |
            (kp_narrow["side"].astype(str) == "yes") |
            kp_narrow["ask"].between(0.89, 0.91)
        ).astype(int)
        un = build_tickets(kp_narrow, ticker_col="kalshi_ticker", game_col="game",
                           date_col="date", sport_col="sport", use_filter=False)
        fn = build_tickets(kp_narrow, ticker_col="kalshi_ticker", game_col="game",
                           date_col="date", sport_col="sport", use_filter=True)
        mn = pair_arms(un, fn)
        narrow = {"unfiltered": arm_summary(un), "filtered": arm_summary(fn),
                  "paired_n_tickets": int(len(mn)),
                  "paired_n_dates": int(mn["date"].nunique()) if len(mn) else 0}
        if len(mn):
            narrow["paired_zero_miss_diff"] = paired_contrast(mn, "d_zm", B=1000, seed=SEED + 7)
            narrow["paired_ev_diff"] = paired_contrast(mn, "d_ev", B=1000, seed=SEED + 8)
            narrow["median_payout_u"] = float(mn["payout_u"].median())
            narrow["median_payout_f"] = float(mn["payout_f"].median())
            add_ledger(ledger, family="primary_g1_narrow_sensitivity",
                       hypothesis="narrow-spread pool filtered raises zero-miss",
                       panel="primary_kalshi_85_95_width_le_5c",
                       statistic="zero_miss_diff",
                       estimate=narrow["paired_zero_miss_diff"]["estimate"],
                       ci_date=narrow["paired_zero_miss_diff"]["ci_date"],
                       ci_game=narrow["paired_zero_miss_diff"]["ci_game"],
                       p=narrow["paired_zero_miss_diff"]["p_greater_boot"],
                       n=int(len(mn)), dates=int(mn["date"].nunique()))
            add_ledger(ledger, family="primary_g1_narrow_sensitivity",
                       hypothesis="narrow-spread pool filtered raises fee-adjusted EV",
                       panel="primary_kalshi_85_95_width_le_5c",
                       statistic="ev_diff",
                       estimate=narrow["paired_ev_diff"]["estimate"],
                       ci_date=narrow["paired_ev_diff"]["ci_date"],
                       ci_game=narrow["paired_ev_diff"]["ci_game"],
                       p=narrow["paired_ev_diff"]["p_greater_boot"],
                       n=int(len(mn)), dates=int(mn["date"].nunique()))
        prim["g1_narrow_spread_sensitivity"] = narrow
        # price-matched placebo
        pool = kp[(kp["ask"] >= 0.85) & (kp["ask"] <= 0.95) & kp["outcome_hit"].notna()].copy()
        pool = pool.sort_values(["sport", "date", "ask", "kalshi_ticker", "side"], kind="mergesort")
        pool_per_game = pool.drop_duplicates(["sport", "date", "game"], keep="first")
        pool_groups = {k: g for k, g in pool_per_game.groupby(["sport", "date"], sort=False)}
        rng = np.random.default_rng(SEED + 99)
        n_placebo = 200
        placebo_zm = np.empty(n_placebo)
        placebo_ev = np.empty(n_placebo)
        for draw in range(n_placebo):
            dzm_list = []
            dev_list = []
            for _, row in paired.iterrows():
                key = (row["sport"], row["date"])
                if key not in pool_groups:
                    continue
                g = pool_groups[key]
                asks = g["ask"].to_numpy(float)
                hits = g["outcome_hit"].to_numpy(int)
                used = np.zeros(len(g), dtype=bool)
                chosen = []
                for target in row["leg_asks_f"]:
                    avail = np.where(~used)[0]
                    if len(avail) == 0:
                        break
                    diff = np.abs(asks[avail] - target)
                    best = diff.min()
                    cand = avail[diff <= best + 1e-12]
                    j = int(cand[rng.integers(0, len(cand))])
                    used[j] = True
                    chosen.append(j)
                if len(chosen) < 5:
                    continue
                ch_asks = asks[chosen]
                p = float(np.prod(ch_asks))
                fee = fee_exact(p)
                hit = int(hits[chosen].all())
                ev = (hit - (p + fee)) / (p + fee)
                dzm_list.append(hit - row["hit_u"])
                dev_list.append(ev - row["ev_u"])
            placebo_zm[draw] = float(np.mean(dzm_list)) if dzm_list else np.nan
            placebo_ev[draw] = float(np.mean(dev_list)) if dev_list else np.nan
        actual_zm = float(paired["d_zm"].mean())
        actual_ev = float(paired["d_ev"].mean())
        prim["price_matched_placebo"] = {
            "n_draws": n_placebo,
            "actual_zero_miss_diff": actual_zm,
            "placebo_zero_miss_diff_mean": float(np.nanmean(placebo_zm)),
            "placebo_zero_miss_diff_q95": float(np.nanpercentile(placebo_zm, 95)),
            "p_filtered_gt_placebo_zm": float((1.0 + np.sum(placebo_zm >= actual_zm)) / (n_placebo + 1.0)),
            "actual_ev_diff": actual_ev,
            "placebo_ev_diff_mean": float(np.nanmean(placebo_ev)),
            "placebo_ev_diff_q95": float(np.nanpercentile(placebo_ev, 95)),
            "p_filtered_gt_placebo_ev": float((1.0 + np.sum(placebo_ev >= actual_ev)) / (n_placebo + 1.0)),
        }
        prim["primary_zero_miss_ledger_id"] = add_ledger(
            ledger, family="primary_ticket_contrast",
            hypothesis="filtered raises zero-miss", panel="primary_kalshi_85_95",
            statistic="paired_zero_miss_diff",
            estimate=prim["paired_zero_miss_diff"]["estimate"],
            ci_date=prim["paired_zero_miss_diff"]["ci_date"],
            ci_game=prim["paired_zero_miss_diff"]["ci_game"],
            p=prim["paired_zero_miss_diff"]["p_greater_boot"],
            n=prim["paired_zero_miss_diff"]["n"], dates=prim["paired_zero_miss_diff"]["n_dates"])["id"]
        prim["primary_ev_ledger_id"] = add_ledger(
            ledger, family="primary_ticket_contrast",
            hypothesis="filtered raises fee-adjusted EV", panel="primary_kalshi_85_95",
            statistic="paired_ev_diff",
            estimate=prim["paired_ev_diff"]["estimate"],
            ci_date=prim["paired_ev_diff"]["ci_date"],
            ci_game=prim["paired_ev_diff"]["ci_game"],
            p=prim["paired_ev_diff"]["p_greater_boot"],
            n=prim["paired_ev_diff"]["n"], dates=prim["paired_ev_diff"]["n_dates"])["id"]
    analysis["primary_ticket_test"] = prim

    # ---------------- Bucket replication primary (20 cells) ----------------
    log("bucket replication primary")
    prim_cells = bucket_cells(kp, "primary_kalshi_85_95", ledger, B=B_BUCKET,
                              seed=SEED + 30, sports=["NBA", "NCAAB", "NCAAF", "NFL", "NHL"],
                              do_folds=True, date_col="date", game_col="game")
    analysis["bucket_replication_primary"] = prim_cells

    # ---------------- Historical multi-season panels ----------------
    log("historical multi-season panels")
    fs = pd.read_parquet(BASE / "research/gb200_zero_miss/inputs/fs_parlay_legs.parquet",
                         columns=["sport", "season", "date", "gid", "market", "side",
                                  "ask", "fair", "price_source", "hit"])
    bg = fs[fs["price_source"] == "book_game_contract"].copy()
    bg["date"] = bg["date"].astype(str)
    bg["ask"] = pd.to_numeric(bg["ask"], errors="coerce")
    bg["hit"] = pd.to_numeric(bg["hit"], errors="coerce")
    bg = bg[bg["ask"].notna() & bg["hit"].notna()].copy()
    bg_hist = {}
    for seas in ["2024-25", "2025-26"]:
        x = bg[(bg["season"] == seas) & (bg["ask"].between(0.85, 0.95))].copy()
        cell_list = []
        for bname, cond in [
            ("Totals", x["market"].astype(str).eq("total")),
            ("side=yes", x["side"].astype(str) == "YES"),
            ("ask 0.89-0.91", x["ask"].between(0.89, 0.91)),
        ]:
            xb = x[cond]
            if len(xb) == 0:
                cell_list.append({"bucket": bname, "season": seas, "n": 0, "gap_pp": None, "p_one_lower": None})
                add_ledger(ledger, family="historical_bucket_book_game_contract",
                           hypothesis="AVOID bucket gap<0", panel=f"NCAAB_book_game_contract_{seas}",
                           statistic=f"{bname}", estimate=None, p=None, n=0, dates=0)
                continue
            gap = xb["hit"] - xb["ask"]
            est_pp = float(100.0 * gap.mean())
            _, p_one, _ = cluster_t_p(gap.to_numpy(float), xb["date"].astype(str).to_numpy(), "less")
            dci = boot_mean_by_cluster(gap.to_numpy(float), xb["date"].astype(str).to_numpy(), B=500, seed=SEED + 40)[0]
            cell_list.append({"bucket": bname, "season": seas, "n": int(len(xb)),
                              "hit": float(xb["hit"].mean()), "ask": float(xb["ask"].mean()),
                              "gap_pp": est_pp,
                              "ci_date_pp": [100.0 * v for v in dci],
                              "p_one_lower": p_one,
                              "n_dates": int(xb["date"].nunique())})
            add_ledger(ledger, family="historical_bucket_book_game_contract",
                       hypothesis="AVOID bucket gap<0",
                       panel=f"NCAAB_book_game_contract_{seas}", statistic=bname,
                       estimate=est_pp, ci_date=[100.0 * v for v in dci], p=p_one,
                       n=int(len(xb)), dates=int(xb["date"].nunique()))
        # ticket attempt 2024-25 / 2025-26
        def build_bg_tickets(xx, filt):
            dd = xx if not filt else xx[~((xx["market"].astype(str) == "total") |
                                          (xx["side"].astype(str) == "YES") |
                                          xx["ask"].between(0.89, 0.91))]
            if len(dd) == 0:
                return pd.DataFrame()
            dd = dd.sort_values(["date", "ask"], kind="mergesort")
            per = dd.drop_duplicates(["date", "gid"], keep="first")
            rows = []
            for dt, g in per.groupby("date", sort=True):
                if len(g) < 5:
                    continue
                sel = g.head(5)
                asks = sel["ask"].to_numpy(float)
                p = float(np.prod(asks))
                fee = fee_exact(p)
                hit = int(sel["hit"].astype(int).all())
                rows.append({"sport": "NCAAB", "date": dt, "hit": hit, "p": p,
                             "fee": fee, "ev": (hit - (p + fee)) / (p + fee),
                             "payout": 1.0 / p, "anchor_game": str(sel.iloc[0]["gid"]),
                             "leg_asks": tuple(float(v) for v in asks)})
            return pd.DataFrame(rows)
        bu = build_bg_tickets(x, False)
        bf = build_bg_tickets(x, True)
        bm = pair_arms(bu, bf)
        bg_hist[seas] = {
            "bucket_cells": cell_list,
            "ticket_unfiltered": arm_summary(bu),
            "ticket_filtered": arm_summary(bf),
            "ticket_paired_n": int(len(bm)),
        }
    # NBA consensus_main historical coverage
    cm_all = fs[(fs["price_source"] == "consensus_main")]
    bg_hist["consensus_main_nba_coverage"] = {
        "rows_all_sides": int(len(cm_all)),
        "rows_ask_85_95": int(cm_all["ask"].between(0.85, 0.95).sum()),
        "rows_ask_89_91": int(cm_all["ask"].between(0.89, 0.91).sum()),
        "seasons": cm_all.groupby("season").size().to_dict(),
        "note": "not evaluable for 85-95c ticket buckets: too few high-ask rows and no Total market / no Kalshi bid-ask width",
    }
    bc_all = fs[fs["price_source"] == "book_contract"]
    bg_hist["book_contract_nfl_nhl_coverage"] = {
        "rows_ask_85_95": int(bc_all["ask"].between(0.85, 0.95).sum()),
        "by_season_ask_85_95": bc_all[bc_all["ask"].between(0.85, 0.95)].groupby("season").size().to_dict(),
        "note": "concentrated in 2023-24; later seasons too thin for multi-season folds",
    }
    # NCAAB Kalshi 2025-26 vs 2026-27 season folds already in primary season_folds
    analysis["historical_multi_season"] = bg_hist

    # ---------------- F3 Dec-2026 panel ----------------
    log("building F3 Dec-2026 quote panel from quote_time_log + results")
    results = {}
    with open(BASE / "research/forward_tracker/results.jsonl") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            results[r.get("ticker")] = r
    res_tickers = set(results.keys())
    files = sorted(glob.glob(str(BASE / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    use_files = []
    for fp in files:
        name = os.path.basename(fp)
        m = re.match(r"snap_(\d{8}T\d{4}Z)\.parquet$", name)
        if not m:
            continue
        try:
            ts = datetime.strptime(m.group(1), "%Y%m%dT%H%MZ").replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if ts <= F3_CUTOFF_UTC:
            use_files.append((ts, fp))
    use_files.sort()
    cols_use2 = ["ticker", "side", "sport", "market_type", "minutes_to_tip", "ask", "bid",
                 "game_key", "game_start_utc", "pregame", "ask_valid"]
    frames = []
    for ts, fp in use_files:
        x = pd.read_parquet(fp, columns=cols_use2)
        x = x[(x["pregame"] == True) & (x["ask_valid"] == True) &
              (x["minutes_to_tip"] >= 5) & (x["minutes_to_tip"] <= 240)]
        if len(x) == 0:
            continue
        x = x[x["ticker"].isin(res_tickers)]
        if len(x):
            frames.append(x)
    if frames:
        f3 = pd.concat(frames, ignore_index=True)
    else:
        f3 = pd.DataFrame(columns=cols_use2)
    del frames
    f3["game_start_utc"] = pd.to_datetime(f3["game_start_utc"], utc=True, errors="coerce")
    f3["et_date"] = f3["game_start_utc"].dt.tz_convert("America/New_York").dt.date.astype(str)
    f3["dist30"] = (pd.to_numeric(f3["minutes_to_tip"], errors="coerce") - 30.0).abs()
    f3 = f3.sort_values(["dist30", "minutes_to_tip"], ascending=[True, False], kind="mergesort")
    f3 = f3.drop_duplicates(["ticker", "side"], keep="first")
    f3["result"] = f3["ticker"].map(lambda t: results.get(t, {}).get("result"))
    f3["status"] = f3["ticker"].map(lambda t: results.get(t, {}).get("status"))
    f3_full_dedup_n = int(len(f3))
    f3_full_dedup_dates = int(f3["et_date"].nunique())
    f3 = f3[(f3["status"] == "finalized") & (f3["result"].isin(["yes", "no"]))].copy()
    f3["hit"] = (((f3["side"] == "yes") & (f3["result"] == "yes")) |
                 ((f3["side"] == "no") & (f3["result"] == "no"))).astype(int)
    f3 = f3.rename(columns={"ticker": "kalshi_ticker", "side": "side", "game_key": "game",
                            "et_date": "date", "hit": "outcome_hit"})
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["bid"] = pd.to_numeric(f3["bid"], errors="coerce")
    f3 = f3[f3["ask"].notna() & f3["bid"].notna() & f3["outcome_hit"].notna()].copy()
    f3 = primary_filter_avoid(f3)
    f3_any_n = int(len(f3))
    f3_any_dates = int(f3["date"].nunique())
    f3_band = f3[f3["ask"].between(0.85, 0.95)].copy()
    coverage_gate = bool(f3_any_dates >= 15 and f3_any_n >= 23000)
    f3_cov = {
        "files_read": len(use_files),
        "cutoff_utc": F3_CUTOFF_UTC.isoformat(),
        "dedup_rows_all_before_settle_filter": f3_full_dedup_n,
        "dedup_dates_all_before_settle_filter": f3_full_dedup_dates,
        "settled_dedup_rows": f3_any_n,
        "settled_dedup_dates": f3_any_dates,
        "settled_band_85_95_rows": int(len(f3_band)),
        "settled_band_85_95_dates": int(f3_band["date"].nunique()),
        "settled_band_spread_le_5c_rows": int((f3_band["width"] <= 0.05).sum()),
        "coverage_gate_15dates_23klegs": coverage_gate,
        "sports_band": f3_band.groupby("sport").size().to_dict(),
        "date_min": str(f3["date"].min()) if len(f3) else None,
        "date_max": str(f3["date"].max()) if len(f3) else None,
        "et_date_method": "game_start_utc converted to America/New_York (never UTC slice)",
    }
    log(f"F3 settled rows={f3_any_n} dates={f3_any_dates} band={len(f3_band)} gate={coverage_gate}")

    # F3 bucket cells
    f3_cells = bucket_cells(f3_band, "f3_dec2026_quote_log", ledger, B=500,
                            seed=SEED + 50, sports=["NBA", "NCAAB", "NFL", "NHL"],
                            do_folds=False, date_col="date", game_col="game")
    analysis["bucket_replication_f3"] = f3_cells

    # F3 tickets: full band
    fu = build_tickets(f3_band, ticker_col="kalshi_ticker", game_col="game", date_col="date",
                       sport_col="sport", use_filter=False)
    ff = build_tickets(f3_band, ticker_col="kalshi_ticker", game_col="game", date_col="date",
                       sport_col="sport", use_filter=True)
    f3_paired_all = pair_arms(fu, ff)
    test_date_set = set()
    for fold in DESIGN_B:
        dd = f3_paired_all["date"]
        test_date_set |= set(dd[(dd >= fold["test_start"]) & (dd <= fold["test_end"])].unique().tolist())
    f3_db = f3_paired_all[f3_paired_all["date"].isin(test_date_set)].copy() if len(f3_paired_all) else pd.DataFrame()
    f3_res = {
        "coverage": f3_cov,
        "tickets_unfiltered_all_dates": arm_summary(fu),
        "tickets_filtered_all_dates": arm_summary(ff),
        "paired_all_dates_n": int(len(f3_paired_all)),
        "design_b_test_dates": sorted(test_date_set),
        "design_b_paired_n": int(len(f3_db)),
        "design_b_paired_dates": int(f3_db["date"].nunique()) if len(f3_db) else 0,
    }
    if len(f3_db):
        zr = paired_contrast(f3_db, "d_zm", B=1000, seed=SEED + 60)
        er = paired_contrast(f3_db, "d_ev", B=1000, seed=SEED + 61)
        f3_res["design_b_zero_miss_diff"] = zr
        f3_res["design_b_ev_diff"] = er
        f3_res["design_b_median_payout_u"] = float(f3_db["payout_u"].median())
        f3_res["design_b_median_payout_f"] = float(f3_db["payout_f"].median())
        f3_res["design_b_zero_miss_u"] = float(f3_db["hit_u"].mean())
        f3_res["design_b_zero_miss_f"] = float(f3_db["hit_f"].mean())
        f3_res["design_b_ev_u"] = float(f3_db["ev_u"].mean())
        f3_res["design_b_ev_f"] = float(f3_db["ev_f"].mean())
        f3_res["f3_zero_miss_ledger_id"] = add_ledger(
            ledger, family="f3_design_b_contrast", hypothesis="filtered raises zero-miss",
            panel="f3_dec2026_quote_log_designB", statistic="paired_zero_miss_diff",
            estimate=zr["estimate"], ci_date=zr["ci_date"], ci_game=zr["ci_game"],
            p=zr["p_greater_boot"], n=zr["n"], dates=zr["n_dates"])["id"]
        f3_res["f3_ev_ledger_id"] = add_ledger(
            ledger, family="f3_design_b_contrast", hypothesis="filtered raises fee-adjusted EV",
            panel="f3_dec2026_quote_log_designB", statistic="paired_ev_diff",
            estimate=er["estimate"], ci_date=er["ci_date"], ci_game=er["ci_game"],
            p=er["p_greater_boot"], n=er["n"], dates=er["n_dates"])["id"]
        folds_f3 = []
        for fold in DESIGN_B:
            sub = f3_db[(f3_db["date"] >= fold["test_start"]) & (f3_db["date"] <= fold["test_end"])]
            if len(sub) == 0:
                folds_f3.append({"fold": fold["fold"], "n_paired": 0, "evaluable": False})
                continue
            fz = paired_contrast(sub, "d_zm", B=500, seed=SEED + 62 + fold["fold"])
            fe = paired_contrast(sub, "d_ev", B=500, seed=SEED + 72 + fold["fold"])
            folds_f3.append({
                "fold": fold["fold"], "test_dates": [fold["test_start"], fold["test_end"]],
                "n_paired": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                "evaluable": True,
                "zero_miss_u": float(sub["hit_u"].mean()), "zero_miss_f": float(sub["hit_f"].mean()),
                "zero_miss_diff": float(sub["d_zm"].mean()),
                "ev_u": float(sub["ev_u"].mean()), "ev_f": float(sub["ev_f"].mean()),
                "ev_diff": float(sub["d_ev"].mean()),
                "zero_miss_p": fz["p_greater_boot"], "ev_p": fe["p_greater_boot"],
            })
            add_ledger(ledger, family="f3_design_b_fold",
                       hypothesis="filtered raises zero-miss in fold",
                       panel="f3_dec2026_quote_log_designB",
                       statistic=f"zero_miss_diff|fold{fold['fold']}",
                       estimate=float(sub["d_zm"].mean()), ci_date=fz["ci_date"],
                       ci_game=fz["ci_game"], p=fz["p_greater_boot"],
                       n=int(len(sub)), dates=int(sub["date"].nunique()))
            add_ledger(ledger, family="f3_design_b_fold",
                       hypothesis="filtered raises fee-adjusted EV in fold",
                       panel="f3_dec2026_quote_log_designB",
                       statistic=f"ev_diff|fold{fold['fold']}",
                       estimate=float(sub["d_ev"].mean()), ci_date=fe["ci_date"],
                       ci_game=fe["ci_game"], p=fe["p_greater_boot"],
                       n=int(len(sub)), dates=int(sub["date"].nunique()))
        f3_res["design_b_folds"] = folds_f3
    # F3 narrow-spread sensitivity
    f3_narrow = f3_band[f3_band["width"] <= 0.05].copy()
    if len(f3_narrow):
        f3_narrow["avoid"] = (
            f3_narrow["market_type"].astype(str).str.lower().str.contains("total") |
            (f3_narrow["side"].astype(str) == "yes") |
            f3_narrow["ask"].between(0.89, 0.91)
        ).astype(int)
    fnu = build_tickets(f3_narrow, ticker_col="kalshi_ticker", game_col="game", date_col="date",
                        sport_col="sport", use_filter=False)
    fnf = build_tickets(f3_narrow, ticker_col="kalshi_ticker", game_col="game", date_col="date",
                        sport_col="sport", use_filter=True)
    fnm = pair_arms(fnu, fnf)
    if len(fnm):
        fnm_db = fnm[fnm["date"].isin(test_date_set)].copy()
        if len(fnm_db):
            fnz = paired_contrast(fnm_db, "d_zm", B=500, seed=SEED + 80)
            fne = paired_contrast(fnm_db, "d_ev", B=500, seed=SEED + 81)
            f3_res["narrow_spread_sensitivity"] = {
                "unfiltered": arm_summary(fnu), "filtered": arm_summary(fnf),
                "design_b_paired_n": int(len(fnm_db)),
                "design_b_zero_miss_diff": fnz, "design_b_ev_diff": fne,
            }
            add_ledger(ledger, family="f3_g1_narrow_sensitivity",
                       hypothesis="narrow-spread F3 filtered raises zero-miss",
                       panel="f3_dec2026_quote_log_width_le_5c",
                       statistic="zero_miss_diff", estimate=fnz["estimate"],
                       ci_date=fnz["ci_date"], ci_game=fnz["ci_game"],
                       p=fnz["p_greater_boot"], n=int(len(fnm_db)),
                       dates=int(fnm_db["date"].nunique()))
            add_ledger(ledger, family="f3_g1_narrow_sensitivity",
                       hypothesis="narrow-spread F3 filtered raises fee-adjusted EV",
                       panel="f3_dec2026_quote_log_width_le_5c",
                       statistic="ev_diff", estimate=fne["estimate"],
                       ci_date=fne["ci_date"], ci_game=fne["ci_game"],
                       p=fne["p_greater_boot"], n=int(len(fnm_db)),
                       dates=int(fnm_db["date"].nunique()))
    # F3 model check
    f3_res["model_vs_kalshi_mid"] = f3_model_check(f3_band)
    if f3_res["model_vs_kalshi_mid"].get("evaluable"):
        for met in ["brier", "logloss"]:
            mm = f3_res["model_vs_kalshi_mid"][met]
            add_ledger(ledger, family="f3_model_vs_mid",
                       hypothesis=f"model beats Kalshi mid on {met}",
                       panel="f3_dec2026_quote_log_designB", statistic=met,
                       estimate=mm["delta_model_minus_mid"],
                       ci_date=mm["ci_date"], ci_game=mm["ci_game"],
                       p=mm["p_less_t_date"], n=mm["n"], dates=mm["n_dates"])
    analysis["f3_secondary_execution_check"] = f3_res

    # ---------------- Holdout scoring (once) ----------------
    log("holdout scoring")
    holdout = {"primary_pool_rows_ge_2026_12_28": int((kp["date"] >= "2026-12-28").sum())}
    # F3 quote panel holdout tickets
    if len(f3_paired_all):
        ho = f3_paired_all[f3_paired_all["date"] >= "2026-12-28"].copy()
        holdout["f3_quote_panel_holdout"] = {
            "n_paired": int(len(ho)),
            "n_dates": int(ho["date"].nunique()) if len(ho) else 0,
            "dates": sorted(ho["date"].unique().tolist()) if len(ho) else [],
            "tickets": ho[["sport", "date", "hit_u", "hit_f", "p_u", "p_f",
                           "payout_u", "payout_f", "ev_u", "ev_f"]].to_dict("records") if len(ho) else [],
        }
        if len(ho):
            hz = paired_contrast(ho, "d_zm", B=500, seed=SEED + 90)
            he = paired_contrast(ho, "d_ev", B=500, seed=SEED + 91)
            holdout["f3_quote_panel_holdout"].update({
                "zero_miss_u": float(ho["hit_u"].mean()),
                "zero_miss_f": float(ho["hit_f"].mean()),
                "zero_miss_diff": hz, "ev_diff": he,
                "median_payout_u": float(ho["payout_u"].median()),
                "median_payout_f": float(ho["payout_f"].median()),
            })
            add_ledger(ledger, family="holdout_f3_quote_panel",
                       hypothesis="holdout filtered raises zero-miss",
                       panel="holdout_ge_2026_12_28_f3", statistic="zero_miss_diff",
                       estimate=hz["estimate"], ci_date=hz["ci_date"], ci_game=hz["ci_game"],
                       p=hz["p_greater_boot"], n=hz["n"], dates=hz["n_dates"])
            add_ledger(ledger, family="holdout_f3_quote_panel",
                       hypothesis="holdout filtered raises fee-adjusted EV",
                       panel="holdout_ge_2026_12_28_f3", statistic="ev_diff",
                       estimate=he["estimate"], ci_date=he["ci_date"], ci_game=he["ci_game"],
                       p=he["p_greater_boot"], n=he["n"], dates=he["n_dates"])
    # Selected real legs holdout: real_distinct_legs
    rdl = pd.read_parquet(BASE / "research/gb200_zero_miss/inputs/real_distinct_legs.parquet")
    rdho = rdl[rdl["is_holdout"] == 1].copy()
    rd_items = []
    if len(rdho):
        rdho["hit"] = pd.to_numeric(rdho["hit"], errors="coerce")
        rdho["price"] = pd.to_numeric(rdho["price"], errors="coerce")
        rdho = rdho[rdho["hit"].notna() & rdho["price"].notna()].copy()
        holdout["real_distinct_legs_holdout"] = {
            "n": int(len(rdho)), "n_dates": int(rdho["placed_date"].nunique()),
            "hit": float(rdho["hit"].mean()), "price_mean": float(rdho["price"].mean()),
            "sports": rdho.groupby("sport").size().to_dict(),
            "note": "selected ticket legs (selection bias); width not recorded; price is fill price not ask",
        }
        for bname, cond in [
            ("Totals", rdho["mtype"].astype(str).str.contains("total")),
            ("side=yes", rdho["side"].astype(str) == "yes"),
            ("price 0.89-0.91", rdho["price"].between(0.89, 0.91)),
        ]:
            xb = rdho[cond]
            if len(xb) == 0:
                rd_items.append({"bucket": bname, "n": 0, "gap_pp": None, "p_one_lower": None})
                add_ledger(ledger, family="holdout_selected_real_distinct", hypothesis="holdout AVOID bucket gap<0",
                           panel="real_distinct_legs_holdout", statistic=bname, estimate=None, p=None, n=0, dates=0)
                continue
            gap = xb["hit"] - xb["price"]
            est_pp = float(100.0 * gap.mean())
            _, p_one, _ = cluster_t_p(gap.to_numpy(float), xb["placed_date"].astype(str).to_numpy(), "less")
            rd_items.append({"bucket": bname, "n": int(len(xb)),
                             "hit": float(xb["hit"].mean()), "price": float(xb["price"].mean()),
                             "gap_pp": est_pp, "p_one_lower": p_one,
                             "n_dates": int(xb["placed_date"].nunique())})
            add_ledger(ledger, family="holdout_selected_real_distinct",
                       hypothesis="holdout AVOID bucket gap<0",
                       panel="real_distinct_legs_holdout", statistic=bname,
                       estimate=est_pp, p=p_one, n=int(len(xb)),
                       dates=int(xb["placed_date"].nunique()))
    holdout["real_distinct_legs_holdout_buckets"] = rd_items
    # Selected real legs holdout: real_ticket_legs_export
    exp_path = BASE / "research/claude_handoff/real_ticket_legs_export.csv"
    if exp_path.exists():
        ex = pd.read_csv(exp_path)
        ex["et_date"] = pd.to_datetime(ex["time_placed_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.date.astype(str)
        ex["hit"] = np.where(ex["leg_result"] == "hit", 1.0, np.where(ex["leg_result"] == "miss", 0.0, np.nan))
        ex["fill_price"] = pd.to_numeric(ex["fill_price"], errors="coerce")
        exh = ex[(ex["et_date"] >= "2026-12-28") & ex["hit"].notna() & ex["fill_price"].notna()].copy()
        holdout["real_ticket_legs_export_holdout"] = {
            "n_rows_ge_2026_12_28": int((ex["et_date"] >= "2026-12-28").sum()),
            "n_settled": int(len(exh)),
            "sports": exh.groupby("sport").size().to_dict(),
            "hit": float(exh["hit"].mean()) if len(exh) else None,
            "fill_price_mean": float(exh["fill_price"].mean()) if len(exh) else None,
            "note": "selected ticket legs (selection bias); fill_price not ask; width not recorded",
        }
        for bname, cond in [
            ("Totals", exh["market_or_ticker"].astype(str).str.upper().str.contains("TOTAL")),
            ("side=yes", exh["side"].astype(str).str.lower() == "yes"),
            ("fill 0.89-0.91", exh["fill_price"].between(0.89, 0.91)),
        ]:
            xb = exh[cond]
            if len(xb) == 0:
                add_ledger(ledger, family="holdout_selected_export",
                           hypothesis="holdout AVOID bucket gap<0",
                           panel="real_ticket_legs_export_holdout", statistic=bname,
                           estimate=None, p=None, n=0, dates=0)
                continue
            gap = xb["hit"] - xb["fill_price"]
            est_pp = float(100.0 * gap.mean())
            _, p_one, _ = cluster_t_p(gap.to_numpy(float), xb["et_date"].astype(str).to_numpy(), "less")
            holdout.setdefault("real_ticket_legs_export_holdout_buckets", []).append({
                "bucket": bname, "n": int(len(xb)),
                "hit": float(xb["hit"].mean()), "fill_price": float(xb["fill_price"].mean()),
                "gap_pp": est_pp, "p_one_lower": p_one,
                "n_dates": int(xb["et_date"].nunique()),
            })
            add_ledger(ledger, family="holdout_selected_export",
                       hypothesis="holdout AVOID bucket gap<0",
                       panel="real_ticket_legs_export_holdout", statistic=bname,
                       estimate=est_pp, p=p_one, n=int(len(xb)),
                       dates=int(xb["et_date"].nunique()))
    analysis["holdout"] = holdout

    # ---------------- Feature discovery ----------------
    log("feature discovery")
    features = []
    # NFL PBP panel
    try:
        nfl_matched, nfl_cov = build_nfl_feature_panel(kp)
    except Exception as e:
        log(f"NFL feature panel error: {e}")
        nfl_matched, nfl_cov = pd.DataFrame(), {"error": str(e)}
    nfl_meta = [
        ("pbp_nfl_team_pass_oe_prior", "prior_v_pass_oe", "coach/play-calling scheme"),
        ("pbp_nfl_route_proxy_prior", "prior_v_route", "opportunity/role"),
        ("pbp_nfl_adot_prior", "prior_v_adot", "scheme/shot-diet geometry"),
        ("pbp_nfl_redzone_share_prior", "prior_v_rz", "opportunity quality"),
        ("pbp_nfl_snap_share_prior", "prior_v_snap", "rotation/physicality"),
        ("pbp_nfl_yac_per_rec_prior", "prior_v_yac", "hidden luck/YAC"),
        ("pbp_nfl_rest_days_prior", "prior_v_rest", "schedule/fatigue"),
    ]
    if len(nfl_matched):
        for name, col, cat in nfl_meta:
            res = wf_date_feature_test(nfl_matched, col, "date", "game_cluster",
                                       min_train_dates=5, min_train_rows=100,
                                       B=B_FEAT, seed=SEED + 100 + len(features))
            row = {"name": name, "category": cat,
                   "source": nfl_cov.get("source_file"),
                   "verified_columns": nfl_cov.get("verified_columns"),
                   "panel": "kalshi_nfl_85_95_matched_pbp", "panel_coverage": nfl_cov,
                   "result": res}
            features.append(row)
            add_ledger(ledger, family="feature_discovery", hypothesis="WF OOS candidate feature separates leg gap",
                       panel=row["panel"], statistic=name,
                       estimate=res.get("estimate_pp"),
                       ci_date=res.get("ci_date_pp"), ci_game=res.get("ci_game_pp"),
                       p=res.get("p_greater_date_boot") if res.get("evaluable") else None,
                       n=res.get("n_oos_rows"), dates=res.get("n_oos_dates"),
                       extra={"category": cat, "source": row["source"]})
    # NBA PBP panel
    try:
        nba_matched, nba_cov = build_nba_feature_panel(kp)
    except Exception as e:
        log(f"NBA feature panel error: {e}")
        nba_matched, nba_cov = pd.DataFrame(), {"error": str(e)}
    nba_meta = [
        ("pbp_nba_q1_minute_share_prior", "prior_v_q1share", "coach/rotation microstructure"),
        ("pbp_nba_usage_per_min_prior", "prior_v_usage", "opportunity quality"),
        ("pbp_nba_three_rate_prior", "prior_v_three_rate", "scheme/shot-diet geometry"),
        ("pbp_nba_stint_length_prior", "prior_v_stint_min", "rotation microstructure"),
    ]
    if len(nba_matched):
        for name, col, cat in nba_meta:
            res = wf_date_feature_test(nba_matched, col, "date", "game_cluster",
                                       min_train_dates=2, min_train_rows=50,
                                       B=B_FEAT, seed=SEED + 120 + len(features))
            row = {"name": name, "category": cat,
                   "source": "research/feature_mart/pbp/nba_player_box.parquet;nba_stints.parquet",
                   "verified_columns": nba_cov.get("verified_columns"),
                   "panel": "kalshi_nba_85_95_matched_pbp", "panel_coverage": nba_cov,
                   "result": res}
            features.append(row)
            add_ledger(ledger, family="feature_discovery", hypothesis="WF OOS candidate feature separates leg gap",
                       panel=row["panel"], statistic=name,
                       estimate=res.get("estimate_pp"),
                       ci_date=res.get("ci_date_pp"), ci_game=res.get("ci_game_pp"),
                       p=res.get("p_greater_date_boot") if res.get("evaluable") else None,
                       n=res.get("n_oos_rows"), dates=res.get("n_oos_dates"),
                       extra={"category": cat, "source": row["source"]})
    # DuckDB market microstructure features on NBA consensus_main
    try:
        mkt_matched, mkt_cov = build_duckdb_market_panel()
    except Exception as e:
        log(f"market feature panel error: {e}")
        mkt_matched, mkt_cov = pd.DataFrame(), {"error": str(e)}
    mkt_meta = [
        ("duckdb_nba_mkt_vig_latest", "v_vig", "market microstructure"),
        ("duckdb_nba_mkt_book_disagreement", "v_disp", "market microstructure/information"),
        ("duckdb_nba_mkt_n_books", "v_n_books", "market microstructure/liquidity"),
        ("duckdb_nba_mkt_hours_before_commence", "v_hours", "market microstructure/timing"),
    ]
    if len(mkt_matched):
        for name, col, cat in mkt_meta:
            res = wf_season_feature_test(mkt_matched, col, "season", "date", "game_cluster",
                                         B=B_FEAT, seed=SEED + 140 + len(features))
            row = {"name": name, "category": cat,
                   "source": mkt_cov.get("source_file"),
                   "verified_columns": mkt_cov.get("verified_columns"),
                   "panel": "nba_consensus_main_2023_24_2025_26_matched_prop_lines",
                   "panel_coverage": mkt_cov,
                   "result": res}
            features.append(row)
            add_ledger(ledger, family="feature_discovery", hypothesis="WF OOS candidate feature separates leg gap",
                       panel=row["panel"], statistic=name,
                       estimate=res.get("estimate_pp"),
                       ci_date=res.get("ci_date_pp"), ci_game=res.get("ci_game_pp"),
                       p=res.get("p_greater_date_boot") if res.get("evaluable") else None,
                       n=res.get("n_oos_rows"), dates=res.get("n_oos_dates"),
                       extra={"category": cat, "source": row["source"]})
    analysis["feature_discovery"] = {
        "n_candidates": len(features),
        "n_evaluable": int(sum(1 for r in features if r["result"].get("evaluable"))),
        "candidates": features,
    }

    # ---------------- Multiplicity ----------------
    pvals = [e.get("p") for e in ledger]
    finite = [p for p in pvals if p is not None and np.isfinite(p)]
    q, h = bh_holm([p if p is not None else np.nan for p in pvals])
    for e, qq, hh in zip(ledger, q, h):
        e["bh_q"] = None if not np.isfinite(qq) else float(qq)
        e["holm_p"] = None if not np.isfinite(hh) else float(hh)
    q_finite = [x for x in q if np.isfinite(x)]
    h_finite = [x for x in h if np.isfinite(x)]
    analysis["multiple_testing"] = {
        "total_ledger_cells": len(ledger),
        "finite_p_cells": len(finite),
        "none_p_cells": int(sum(1 for p in pvals if p is None or not np.isfinite(p))),
        "bh_q_le_0_05": int(sum(1 for x in q_finite if x <= 0.05)),
        "holm_le_0_05": int(sum(1 for x in h_finite if x <= 0.05)),
        "min_bh_q": float(min(q_finite)) if q_finite else None,
        "min_holm_p": float(min(h_finite)) if h_finite else None,
        "families": pd.Series([e["family"] for e in ledger]).value_counts().to_dict(),
    }
    analysis["ledger"] = ledger

    # ---------------- Verdict/gates ----------------
    checks = {}
    if len(paired):
        pzm = prim.get("paired_zero_miss_diff", {})
        pev = prim.get("paired_ev_diff", {})
        checks["n_paired_ge_50"] = bool(len(paired) >= 50)
        checks["n_dates_ge_15"] = bool(paired["date"].nunique() >= 15)
        checks["primary_zero_miss_diff_positive"] = bool(pzm.get("estimate", 0) > 0)
        checks["primary_zero_miss_ci_date_lo_positive"] = bool(
            pzm.get("ci_date", [None, None])[0] is not None and pzm["ci_date"][0] > 0)
        checks["primary_zero_miss_ci_game_lo_positive"] = bool(
            pzm.get("ci_game", [None, None])[0] is not None and pzm["ci_game"][0] > 0)
        checks["primary_ev_filtered_positive"] = bool(prim_f.get("mean_fee_adjusted_ev_per_dollar", 0) > 0)
        checks["primary_ev_diff_positive"] = bool(pev.get("estimate", 0) > 0)
        checks["primary_ev_ci_date_lo_positive"] = bool(
            pev.get("ci_date", [None, None])[0] is not None and pev["ci_date"][0] > 0)
        checks["primary_ev_ci_game_lo_positive"] = bool(
            pev.get("ci_game", [None, None])[0] is not None and pev["ci_game"][0] > 0)
        checks["median_payout_condition_met"] = bool(prim.get("median_payout_condition_met", False))
        checks["consistent_direction_full_season_folds"] = bool(
            prim.get("full_season_folds_evaluable", 0) > 0 and
            prim.get("full_season_folds_zero_miss_positive", 0) == prim.get("full_season_folds_evaluable", 0) and
            prim.get("full_season_folds_ev_positive", 0) == prim.get("full_season_folds_evaluable", 0))
        pzm_id = prim.get("primary_zero_miss_ledger_id")
        pev_id = prim.get("primary_ev_ledger_id")
        for cid, key in [(pzm_id, "primary_zero_miss"), (pev_id, "primary_ev")]:
            e = ledger[cid]
            checks[f"{key}_bh_q_le_0.05"] = bool(e.get("bh_q") is not None and e["bh_q"] <= 0.05)
            checks[f"{key}_holm_le_0.05"] = bool(e.get("holm_p") is not None and e["holm_p"] <= 0.05)
        pl = prim.get("price_matched_placebo", {})
        checks["beats_price_matched_placebo_zm"] = bool(
            pl.get("p_filtered_gt_placebo_zm", 1.0) <= 0.05)
        checks["beats_price_matched_placebo_ev"] = bool(
            pl.get("p_filtered_gt_placebo_ev", 1.0) <= 0.05)
    else:
        for k in ["n_paired_ge_50", "n_dates_ge_15", "primary_zero_miss_diff_positive",
                  "primary_zero_miss_ci_date_lo_positive", "primary_zero_miss_ci_game_lo_positive",
                  "primary_ev_filtered_positive", "primary_ev_diff_positive",
                  "primary_ev_ci_date_lo_positive", "primary_ev_ci_game_lo_positive",
                  "median_payout_condition_met", "consistent_direction_full_season_folds",
                  "primary_zero_miss_bh_q_le_0.05", "primary_ev_bh_q_le_0.05",
                  "primary_zero_miss_holm_le_0.05", "primary_ev_holm_le_0.05",
                  "beats_price_matched_placebo_zm", "beats_price_matched_placebo_ev"]:
            checks[k] = False
    mv = f3_res.get("model_vs_kalshi_mid", {})
    checks["f3_model_beats_mid_brier"] = bool(mv.get("evaluable") and mv.get("brier", {}).get("delta_model_minus_mid", 1) < 0)
    checks["f3_model_beats_mid_logloss"] = bool(mv.get("evaluable") and mv.get("logloss", {}).get("delta_model_minus_mid", 1) < 0)
    checks["model_beats_b1_market_close"] = None  # not archived
    hold = analysis.get("holdout", {})
    ho = hold.get("f3_quote_panel_holdout", {})
    checks["holdout_confirms"] = bool(
        ho.get("n_paired", 0) >= 50 and ho.get("n_dates", 0) >= 15 and
        ho.get("zero_miss_diff", {}).get("estimate", -1) > 0 and
        ho.get("zero_miss_diff", {}).get("ci_date", [None, None])[0] is not None and
        ho["zero_miss_diff"]["ci_date"][0] > 0)
    edge_required = [v for k, v in checks.items() if v is not None]
    edge = bool(all(edge_required) and checks.get("primary_zero_miss_diff_positive") and
                checks.get("median_payout_condition_met"))
    # deployable fix: replicated calibration/process improvement without ROI proof -> not met here
    deployable = False
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    elif (not checks.get("n_paired_ge_50", False)) or (not checks.get("n_dates_ge_15", False)) or \
            (not analysis["f3_secondary_execution_check"]["coverage"].get("coverage_gate_15dates_23klegs", False)):
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    analysis["verdict"] = verdict
    analysis["edge"] = edge
    analysis["deployable_fix"] = deployable
    analysis["gate_checks"] = checks
    analysis["confidence"] = (
        "moderate-high for NO EDGE on the primary 2026-27 discovery panel and F3 Dec-2026 check; "
        "moderate for holdout because the primary 85-95c extract has zero rows >= 2026-12-28 and the "
        "supplemental F3 holdout is only 2 ET dates / 5 tickets; multi-season real Kalshi 85-95c history is limited to NCAAB 2025-26 -> 2026-27."
    )
    analysis["strongest_counterargument_first"] = (
        "The market may already price these signals; exact Kalshi taker fees and bid-ask spread may exceed any remaining advantage; "
        "Blaine's selected legs are selection-biased toward high-ask favorites; the primary 85-95c extract has zero rows >= 2026-12-28."
    )
    analysis["guardrails"] = {
        "translated_main_fair_used": 0,
        "sqlite_opened": False,
        "databases_touched": False,
        "fee_rule": "ceil(0.07*p*(1-p)*100)/100 per contract",
        "spread_filter": "primary full real-Kalshi 85-95 pool keeps width>5c as the treatment bucket; G1-strict width<=0.05 sensitivity reported separately for primary and F3",
        "et_dates_only": True,
        "dnp_void_excluded": True,
        "maker_roi_claim": False,
        "sgp_product_claim": False,
        "product_of_asks_note": "Ticket payout = product(1/ask) and ticket price = product(ask) are diagnostic combo proxies, not executable RFQ combo quotes; real selected-leg holdout checks are separate.",
        "compute_note": "Local lightweight Python/NumPy/pandas/sklearn (no heavy offload needed; <512MB RAM, small summary outputs).",
    }
    analysis["limitations"] = [
        "Primary 85-95c extract has 0 rows on/after 2026-12-28; official primary holdout is missing. Supplemental F3 quote-panel holdout has only 2 ET dates / 5 paired tickets and selected real-leg holdout is selection-biased.",
        "Real Kalshi 85-95c history is only NCAAB 2025-26 and 2026-27 fall; other sports have only 2026-27 partial. Multi-season real-vig consensus_main NBA has 16 rows in 0.85-0.95 and 0 in 0.89-0.91.",
        "Ticket payout/price = product of single-leg asks is a diagnostic proxy for a combo quote, not an executable Kalshi RFQ combo price; fees are exact taker ceil at the product price.",
        "PBP feature discovery coverage is partial: NFL matched 4772/5910 legs across 29 matched dates; NBA PBP spans 2026-12-20..26 with 1395 matched legs across 4 matched dates (only 2 OOS test dates); DuckDB market features use NBA consensus_main 2023-24..2025-26 (asks mostly below 0.85) and cannot be joined to 2026-27 fall Kalshi legs.",
        "B1_market_close full real-vig close is not archived for the F3 quote panel; only Kalshi mid is available for Brier/log-loss model check.",
    ]

    # ---------------- Write JSON + report ----------------
    log("writing JSON and report")
    OUT_JSON.write_text(json.dumps(analysis, indent=1, default=str))
    md = build_report_md(analysis)
    OUT_MD.write_text(md)

    # Append 5-line verified summary to MASTER_FINDINGS.md (append only; idempotent)
    marker = "## FBQ-990 — GB-200 AVOID-bucket filter on deterministic ~2x tickets"
    mf_text = MASTER.read_text() if MASTER.exists() else ""
    if marker not in mf_text:
        pzm = prim.get("paired_zero_miss_diff", {}) if len(paired) else {}
        pev = prim.get("paired_ev_diff", {}) if len(paired) else {}
        lines = [
            marker,
            f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}). Primary paired 2026-27 Kalshi 85-95c: n={prim.get('paired_n_tickets','NA')} tickets / {prim.get('paired_n_dates','NA')} ET dates; zero-miss u={prim_u.get('zero_miss_rate',float('nan')):.4f} vs f={prim_f.get('zero_miss_rate',float('nan')):.4f}, d_zm={pzm.get('estimate','NA')} (date CI {pzm.get('ci_date','NA')}); EV/$1 u={prim_u.get('mean_fee_adjusted_ev_per_dollar',float('nan')):.4f} vs f={prim_f.get('mean_fee_adjusted_ev_per_dollar',float('nan')):.4f}, d_ev={pev.get('estimate','NA')}; median payout u={prim.get('median_payout_unfiltered','NA'):.3f} vs f={prim.get('median_payout_filtered','NA'):.3f}." if len(paired) else "- **Verdict: INCONCLUSIVE/NO EDGE**; no paired primary tickets.",
            f"- **Data/split/F3:** primary rows={primary_cov['rows']} 5 sports 234 dates; F3 coverage gate={coverage_gate} ({f3_any_n} settled legs / {f3_any_dates} ET dates; band {len(f3_band)} legs); F3 Design B paired n={f3_res.get('design_b_paired_n','NA')}, d_zm={f3_res.get('design_b_zero_miss_diff',{}).get('estimate','NA') if isinstance(f3_res.get('design_b_zero_miss_diff'),dict) else 'NA'}; holdout primary rows={holdout.get('primary_pool_rows_ge_2026_12_28')}.",
            f"- **Multiplicity:** {len(ledger)} ledger cells, {len(finite)} finite p, BH q<=0.05={analysis['multiple_testing']['bh_q_le_0_05']}, Holm<=0.05={analysis['multiple_testing']['holm_le_0_05']}; 4x5=20 bucket-sport cells + 12 F3 cells (NBA/NCAAB/NHL; NFL 0 settled band rows) + {analysis['feature_discovery']['n_candidates']} invented PBP/DuckDB candidates all in BH/Holm.",
            f"- **Artifacts/guardrails:** `research/freebuff_runs/{STEM}.md/.json/.py` + `fbq990_preregistration.json`; translated_main_fair=0; exact ceil fee; ET dates; no SQLite/bets/maker/SGP claims; prediction CSV not kept (not EDGE/DEPLOYABLE FIX).",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n" + "\n".join(lines) + "\n")

    # Write preds CSV ONLY if EDGE or DEPLOYABLE_FIX
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        rows = []
        if len(paired):
            for _, r in paired.iterrows():
                rows.append({"study": "primary", "sport": r["sport"], "et_date": r["date"],
                             "ticket_u": "|".join(r["leg_tickers_u"]),
                             "ticket_f": "|".join(r["leg_tickers_f"]),
                             "p_model": r.get("p_f"), "p_market": r.get("p_u"),
                             "ask": r.get("p_f"), "hit": int(r["hit_f"]),
                             "game_id": r["anchor_game"], "fold": "primary"})
        pd.DataFrame(rows).to_csv(OUT_PREDS, index=False)
    else:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()

    # Compact stdout summary
    summary = {
        "verdict": verdict,
        "edge": edge,
        "primary": {
            "unfiltered": prim_u,
            "filtered": prim_f,
            "paired_n": prim.get("paired_n_tickets"),
            "paired_dates": prim.get("paired_n_dates"),
            "d_zm": prim.get("paired_zero_miss_diff", {}).get("estimate") if len(paired) else None,
            "d_ev": prim.get("paired_ev_diff", {}).get("estimate") if len(paired) else None,
            "median_payout_u": prim.get("median_payout_unfiltered"),
            "median_payout_f": prim.get("median_payout_filtered"),
        },
        "f3": {
            "coverage_gate": coverage_gate,
            "settled_legs": f3_any_n,
            "settled_dates": f3_any_dates,
            "band_legs": int(len(f3_band)),
            "design_b_paired_n": f3_res.get("design_b_paired_n"),
            "design_b_d_zm": f3_res.get("design_b_zero_miss_diff", {}).get("estimate") if isinstance(f3_res.get("design_b_zero_miss_diff"), dict) else None,
            "design_b_d_ev": f3_res.get("design_b_ev_diff", {}).get("estimate") if isinstance(f3_res.get("design_b_ev_diff"), dict) else None,
            "model_brier_delta": mv.get("brier", {}).get("delta_model_minus_mid") if mv.get("evaluable") else None,
            "model_logloss_delta": mv.get("logloss", {}).get("delta_model_minus_mid") if mv.get("evaluable") else None,
        },
        "features": analysis["feature_discovery"]["n_candidates"],
        "feature_evaluable": analysis["feature_discovery"]["n_evaluable"],
        "ledger": analysis["multiple_testing"],
        "files": [str(OUT_MD), str(OUT_JSON), str(PREREG)],
    }
    print(json.dumps(summary, indent=1, default=str))


def build_report_md(a):
    prim = a.get("primary_ticket_test", {})
    f3 = a.get("f3_secondary_execution_check", {})
    cov = f3.get("coverage", {})
    prim_cov = a.get("primary_ticket_test", {}).get("unfiltered", {})
    L = []
    L.append("# FBQ-990: Do the GB-200 robust AVOID buckets raise zero-miss on ~2x tickets when stripped from every sport?\n")
    L.append(f"Generated: {a['generated_utc']}. Research only; no bets, no trading APIs, no live changes, no SQLite, no maker-ROI claim, no synthetic-ask ROI claim.\n")
    L.append("## Verdict and strongest counterargument\n")
    L.append(f"- **Verdict: {a['verdict']}** (EDGE={a['edge']}, DEPLOYABLE_FIX={a['deployable_fix']}). Confidence: {a['confidence']}")
    L.append(f"- **Strongest counterargument first:** {a['strongest_counterargument_first']}")
    pu = prim.get("unfiltered", {})
    pf = prim.get("filtered", {})
    pzm = prim.get("paired_zero_miss_diff", {})
    pev = prim.get("paired_ev_diff", {})
    L.append(f"- **Primary paired 2026-27 Kalshi 85-95c test:** n={prim.get('paired_n_tickets','NA')} paired sport-date tickets over {prim.get('paired_n_dates','NA')} ET dates; unfiltered zero-miss {pu.get('zero_miss_rate', float('nan'))*100:.2f}% vs filtered {pf.get('zero_miss_rate', float('nan'))*100:.2f}%; paired zero-miss diff {pzm.get('estimate', float('nan'))*100:+.2f}pp (date CI [{pzm.get('ci_date',[None,None])[0]} , {pzm.get('ci_date',[None,None])[1]}], game CI [{pzm.get('ci_game',[None,None])[0]} , {pzm.get('ci_game',[None,None])[1]}]), p_one={pzm.get('p_greater_boot','NA')}.")
    L.append(f"- **Fee-adjusted EV per $1:** unfiltered {pu.get('mean_fee_adjusted_ev_per_dollar', float('nan')):.4f} vs filtered {pf.get('mean_fee_adjusted_ev_per_dollar', float('nan')):.4f}; paired EV diff {pev.get('estimate', float('nan')):+.4f} (date CI {pev.get('ci_date','NA')}, game CI {pev.get('ci_game','NA')}), p_one={pev.get('p_greater_boot','NA')}.")
    L.append(f"- **Median payout (gross product 1/ask):** unfiltered {prim.get('median_payout_unfiltered', float('nan')):.3f}x vs filtered {prim.get('median_payout_filtered', float('nan')):.3f}x; equal-or-higher median payout condition met: **{prim.get('median_payout_condition_met')}**.")
    L.append(f"- **Season folds:** {prim.get('full_season_folds_zero_miss_positive','NA')}/{prim.get('full_season_folds_evaluable','NA')} evaluable folds positive on zero-miss; {prim.get('full_season_folds_ev_positive','NA')}/{prim.get('full_season_folds_evaluable','NA')} positive on fee-adjusted EV. F3 Design B paired d_zm={f3.get('design_b_zero_miss_diff',{}).get('estimate','NA') if isinstance(f3.get('design_b_zero_miss_diff'),dict) else 'NA'}, d_ev={f3.get('design_b_ev_diff',{}).get('estimate','NA') if isinstance(f3.get('design_b_ev_diff'),dict) else 'NA'}.")
    pl = prim.get("price_matched_placebo", {})
    if pl:
        L.append(f"- **Price-matched placebo:** actual zero-miss diff {pl.get('actual_zero_miss_diff', float('nan'))*100:+.2f}pp vs placebo mean {pl.get('placebo_zero_miss_diff_mean', float('nan'))*100:+.2f}pp (95th pct {pl.get('placebo_zero_miss_diff_q95', float('nan'))*100:+.2f}pp), p_filtered_gt_placebo={pl.get('p_filtered_gt_placebo_zm','NA')}; EV placebo p={pl.get('p_filtered_gt_placebo_ev','NA')}.")
    L.append("\n## Data, coverage and guardrails\n")
    pc = a.get("primary_data_coverage", {})
    L.append(f"- **Primary panel:** `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz`, rows={pc.get('rows','NA')} over {pc.get('unique_et_dates','NA')} ET dates ({pc.get('date_min','NA')}..{pc.get('date_max','NA')}); sports {pc.get('sports','NA')}; real Kalshi bid/ask, unique ticker-side={pc.get('unique_ticker_side','NA')}, quote_minutes_before_start min={pc.get('qmb_min','NA')} (negative rows={pc.get('qmb_negative_rows','NA')}); outcome_hit rate={pc.get('outcome_hit_rate',float('nan')):.4f}; translated_main_fair used=0.")
    L.append(f"- **Primary pool width/avoid:** width>5c rows={pc.get('width_gt_5c_rows','NA')}; AVOID-row share={pc.get('avoid_row_share',float('nan')):.4f}; Primary extract holdout rows >= 2026-12-28: **{pc.get('holdout_rows_ge_2026_12_28','NA')}**.")
    L.append(f"- **F3 panel:** quote_time_log snapshots <= 2026-12-31T04:00Z ({cov.get('files_read','NA')} files) + results.jsonl; ET date from game_start_utc -> America/New_York; settled dedup legs={cov.get('settled_dedup_rows','NA')} over {cov.get('settled_dedup_dates','NA')} ET dates; 85-95c band legs={cov.get('settled_band_85_95_rows','NA')} over {cov.get('settled_band_85_95_dates','NA')} dates; coverage gate (>=15 dates, >=23k legs) = **{cov.get('coverage_gate_15dates_23klegs')}**.")
    L.append(f"- **Guardrails:** exact ceil taker fee ceil(0.07*p*(1-p)*100)/100; translated_main_fair used=0; no SQLite opened; ET slate dates only (UTC converted to ET, never sliced); DNP/void excluded; no maker-ROI claim; no same-game/executable combo ROI claim; product-of-asks ticket payout is a diagnostic proxy, not an executable Kalshi RFQ quote.")
    L.append(f"- **Holiday holdout exclusion:** 2026-11-28/29 never used for fitting (rule frozen from parent; no model fitted on outcome dates).")
    L.append("\n## Primary ticket test details\n")
    L.append("Deterministic ticket per (sport, ET slate date): candidates with 0.85 <= ask <= 0.95; one bottom-ask leg per game (lowest ask, tie-break ticker/side); require >=5 distinct games; select K=5 bottom-ask legs among distinct games. Unfiltered vs AVOID-filtered (exclude width>0.05 OR stat_family Total OR side yes OR 0.89<=ask<=0.91). Paired on sport-date when both arms form a ticket.\n")
    L.append("| Arm | Tickets | Dates | Zero-miss | Median payout | Mean EV/$1 |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for nm, t in [("Unfiltered", pu), ("AVOID-filtered", pf)]:
        L.append(f"| {nm} | {t.get('n_tickets','NA')} | {t.get('n_dates','NA')} | {t.get('zero_miss_rate',float('nan'))*100:.2f}% | {t.get('median_payout',float('nan')):.3f}x | {t.get('mean_fee_adjusted_ev_per_dollar',float('nan')):+.4f} |")
    if prim.get("per_sport"):
        L.append("\nPer-sport paired results:\n")
        L.append("| Sport | Paired n | Zero-miss u | Zero-miss f | d_zm pp | d_ev | Median payout u/f |")
        L.append("|---|---:|---:|---:|---:|---:|---:|")
        for s, r in prim["per_sport"].items():
            L.append(f"| {s} | {r['n_paired']} | {r['zero_miss_u']*100:.2f}% | {r['zero_miss_f']*100:.2f}% | {r['zero_miss_diff']['estimate']*100:+.2f} | {r['ev_diff']['estimate']:+.4f} | {r['median_payout_u']:.3f}/{r['median_payout_f']:.3f} |")
    if prim.get("g1_narrow_spread_sensitivity"):
        ng = prim["g1_narrow_spread_sensitivity"]
        L.append(f"\n**G1-strict width<=0.05 sensitivity:** unfiltered n={ng['unfiltered'].get('n_tickets')}, filtered n={ng['filtered'].get('n_tickets')}, paired n={ng['paired_n_tickets']}; zero-miss diff {ng.get('paired_zero_miss_diff',{}).get('estimate','NA') if isinstance(ng.get('paired_zero_miss_diff'),dict) else 'NA'}, EV diff {ng.get('paired_ev_diff',{}).get('estimate','NA') if isinstance(ng.get('paired_ev_diff'),dict) else 'NA'}; median payout u/f {ng.get('median_payout_u','NA')}/{ng.get('median_payout_f','NA')}.")
    if prim.get("season_folds"):
        L.append("\nFull-season folds:\n")
        L.append("| Fold | Paired n | Dates | ZM u | ZM f | d_zm pp | EV u | EV f | d_ev | Payout u/f |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for r in prim["season_folds"]:
            if not r.get("evaluable"):
                L.append(f"| {r['fold']} | 0 | — | — | — | — | — | — | — | — |")
            else:
                L.append(f"| {r['fold']} | {r['n_paired']} | {r['n_dates']} | {r['zero_miss_u']*100:.2f}% | {r['zero_miss_f']*100:.2f}% | {r['zero_miss_diff']*100:+.2f} | {r['ev_u']:+.4f} | {r['ev_f']:+.4f} | {r['ev_diff']:+.4f} | {r['median_payout_u']:.3f}/{r['median_payout_f']:.3f} |")
    L.append("\n## AVOID bucket replication by sport (leg-level)\n")
    L.append("Gap = hit - mean real ask in probability points (pp); negative = AVOID direction. Every bucket-sport cell is in the global BH/Holm ledger.\n")
    L.append("| Bucket | Sport | n | Hit | Ask | Gap pp | Date CI pp | Game CI pp | p_one_lower | Folds negative/evaluable |")
    L.append("|---|---|---:|---:|---:|---:|---|---|---:|---:|")
    for c in a.get("bucket_replication_primary", []):
        if c["n"] == 0:
            continue
        L.append(f"| {c['bucket']} | {c['sport']} | {c['n']} | {c['hit']*100:.2f}% | {c['ask']*100:.2f}% | {c['gap_pp']:+.2f} | {c.get('ci_date_pp','NA')} | {c.get('ci_game_pp','NA')} | {c['p_one_lower']:.4g} | {c.get('folds_negative','NA')}/{c.get('folds_evaluable','NA')} |")
    L.append("\n## F3 Dec-2026 secondary execution check\n")
    L.append(f"Canonical FBQ-911 Design B folds; train/test windows frozen. Panel build uses quote_time_log+results (full 15+ date Dec-2026 coverage gate = {cov.get('coverage_gate_15dates_23klegs')}). No fitting on Nov 28-29, 2026.\n")
    if f3.get("design_b_zero_miss_diff"):
        L.append(f"- Design B pooled paired tickets: n={f3.get('design_b_paired_n')} over {f3.get('design_b_paired_dates')} ET dates; zero-miss u={f3.get('design_b_zero_miss_u',0)*100:.2f}% vs f={f3.get('design_b_zero_miss_f',0)*100:.2f}%, d_zm={f3['design_b_zero_miss_diff']['estimate']*100:+.2f}pp (date CI {f3['design_b_zero_miss_diff']['ci_date']}, game CI {f3['design_b_zero_miss_diff']['ci_game']}, p_one={f3['design_b_zero_miss_diff']['p_greater_boot']:.4g}).")
        L.append(f"- Design B EV/$1: u={f3.get('design_b_ev_u',0):+.4f} vs f={f3.get('design_b_ev_f',0):+.4f}; d_ev={f3['design_b_ev_diff']['estimate']:+.4f} (date CI {f3['design_b_ev_diff']['ci_date']}, game CI {f3['design_b_ev_diff']['ci_game']}, p_one={f3['design_b_ev_diff']['p_greater_boot']:.4g}); median payout u/f={f3.get('design_b_median_payout_u',0):.3f}/{f3.get('design_b_median_payout_f',0):.3f}x.")
    if f3.get("design_b_folds"):
        L.append("\n| F3 Fold | Test dates | Paired n | ZM u | ZM f | d_zm pp | EV u | EV f | d_ev |")
        L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
        for r in f3["design_b_folds"]:
            if not r.get("evaluable"):
                L.append(f"| {r['fold']} | — | 0 | — | — | — | — | — | — |")
            else:
                L.append(f"| {r['fold']} | {r['test_dates'][0]}..{r['test_dates'][1]} | {r['n_paired']} | {r['zero_miss_u']*100:.2f}% | {r['zero_miss_f']*100:.2f}% | {r['zero_miss_diff']*100:+.2f} | {r['ev_u']:+.4f} | {r['ev_f']:+.4f} | {r['ev_diff']:+.4f} |")
    bc3 = a.get("bucket_replication_f3", [])
    if bc3:
        sp3 = sorted(set(c.get("sport") for c in bc3))
        L.append(f"\nF3 AVOID bucket replication by sport (leg-level, settled 85-95c band; sports with settled band rows: {sp3}; NFL had 0 settled band rows so no NFL F3 bucket cells):\n")
        L.append("| Bucket | Sport | n | Dates | Hit | Ask | Gap pp | Date CI pp | p_one_lower |")
        L.append("|---|---|---:|---:|---:|---:|---:|---|---:|")
        for c in bc3:
            if not c.get("n") or c.get("hit") is None or c.get("ask") is None or c.get("gap_pp") is None:
                L.append(f"| {c['bucket']} | {c['sport']} | {c.get('n',0)} | — | — | — | — | — | — |")
                continue
            ci = c.get("ci_date_pp")
            ci_s = "NA" if ci is None else f"[{ci[0]:.2f}, {ci[1]:.2f}]"
            pv = c.get("p_one_lower")
            p_s = "NA" if pv is None or (isinstance(pv, float) and math.isnan(pv)) else f"{pv:.4g}"
            L.append(f"| {c['bucket']} | {c['sport']} | {c['n']} | {c.get('n_dates','NA')} | {c['hit']*100:.2f}% | {c['ask']*100:.2f}% | {c['gap_pp']:+.2f} | {ci_s} | {p_s} |")
    mv = f3.get("model_vs_kalshi_mid", {})
    if mv.get("evaluable"):
        L.append(f"\n- F3 fold-train-only L2 logistic model vs Kalshi mid on Design B test dates: n={mv.get('n_oos_rows')} rows / {mv.get('n_oos_dates')} dates; Brier delta model-mid {mv['brier']['delta_model_minus_mid']:+.4f} (date CI {mv['brier']['ci_date']}, p_less={mv['brier']['p_less_t_date']:.4g}); log-loss delta {mv['logloss']['delta_model_minus_mid']:+.4f} (date CI {mv['logloss']['ci_date']}, p_less={mv['logloss']['p_less_t_date']:.4g}). B1_market_close: NOT archived (unavailable).")
    L.append("\n## Historical multi-season and fixed-split check\n")
    hm = a.get("historical_multi_season", {})
    for seas in ["2024-25", "2025-26"]:
        r = hm.get(seas, {})
        L.append(f"- **NCAAB book_game_contract {seas} (real-vig book contract, ask!=fair; width unavailable):** ticket unfiltered n={r.get('ticket_unfiltered',{}).get('n_tickets')}, filtered n={r.get('ticket_filtered',{}).get('n_tickets')}, paired n={r.get('ticket_paired_n')}; bucket cells: " + "; ".join(f"{c['bucket']} n={c['n']} gap={None if c.get('gap_pp') is None else round(c['gap_pp'],2)}" for c in r.get("bucket_cells", [])) + ".")
    L.append(f"- **NBA consensus_main 2023-24..2025-26 coverage:** {hm.get('consensus_main_nba_coverage',{}).get('note')}; rows in 0.85-0.95={hm.get('consensus_main_nba_coverage',{}).get('rows_ask_85_95')}, rows in 0.89-0.91={hm.get('consensus_main_nba_coverage',{}).get('rows_ask_89_91')}.")
    L.append(f"- **NFL/NHL book_contract coverage:** rows in 0.85-0.95={hm.get('book_contract_nfl_nhl_coverage',{}).get('rows_ask_85_95')}, by season={hm.get('book_contract_nfl_nhl_coverage',{}).get('by_season_ask_85_95')}; {hm.get('book_contract_nfl_nhl_coverage',{}).get('note')}.")
    L.append(f"- **2026-27 transfer:** frozen rule evaluated on primary Kalshi 2026-27 panel (above); no fitting on 2026-11-28/29.")
    L.append("\n## Holdout scoring (frozen once)\n")
    ho = a.get("holdout", {})
    L.append(f"- Primary 85-95c extract holdout rows >= 2026-12-28: **{ho.get('primary_pool_rows_ge_2026_12_28')}** (cannot score primary holdout).")
    fho = ho.get("f3_quote_panel_holdout", {})
    if fho:
        L.append(f"- F3 quote-panel holdout (>= 2026-12-28): paired n={fho.get('n_paired')} over {fho.get('n_dates')} ET dates ({fho.get('dates')}); zero-miss u={fho.get('zero_miss_u', float('nan'))*100:.2f}% vs f={fho.get('zero_miss_f', float('nan'))*100:.2f}%; median payout u/f={fho.get('median_payout_u', float('nan')):.3f}/{fho.get('median_payout_f', float('nan')):.3f}; d_zm={fho.get('zero_miss_diff',{}).get('estimate','NA') if isinstance(fho.get('zero_miss_diff'),dict) else 'NA'}; n<50/dates<15 -> cannot confirm EDGE.")
    rdh = ho.get("real_distinct_legs_holdout", {})
    if rdh:
        L.append(f"- Selected real legs holdout (`real_distinct_legs.parquet` is_holdout=1, selection bias, fill price not ask): n={rdh.get('n')}, dates={rdh.get('n_dates')}, hit={rdh.get('hit', float('nan'))*100:.2f}%, price mean={rdh.get('price_mean', float('nan'))*100:.2f}c. Bucket checks: " + "; ".join(f"{c['bucket']} n={c['n']} gap={round(c['gap_pp'],2) if c.get('gap_pp') is not None else None}pp p={None if c.get('p_one_lower') is None else round(c['p_one_lower'],4)}" for c in ho.get("real_distinct_legs_holdout_buckets", [])) + ".")
    exh = ho.get("real_ticket_legs_export_holdout", {})
    if exh:
        L.append(f"- Selected real ticket legs export holdout ET>=2026-12-28 (selection bias, fill price not ask): rows={exh.get('n_rows_ge_2026_12_28')}, settled={exh.get('n_settled')}, hit={exh.get('hit', float('nan'))*100:.2f}%. Bucket checks: " + "; ".join(f"{c['bucket']} n={c['n']} gap={round(c['gap_pp'],2) if c.get('gap_pp') is not None else None}pp p={None if c.get('p_one_lower') is None else round(c['p_one_lower'],4)}" for c in ho.get("real_ticket_legs_export_holdout_buckets", [])) + ".")
    L.append("\n## Mandatory autonomous feature discovery\n")
    L.append(f"Invented and strictly WF-tested {a['feature_discovery']['n_candidates']} candidate variables (PBP + locally verified DuckDB-derived feature_mart tables); all finite p-values included in global BH/Holm. Sources and verified columns are recorded in JSON.\n")
    L.append("| Candidate | Category | Panel | Matched legs | OOS rows/dates | WF estimate pp | Date CI pp | Game CI pp | p_one_greater |")
    L.append("|---|---|---|---:|---|---:|---|---|---:|")
    for c in a["feature_discovery"]["candidates"]:
        r = c["result"]
        L.append(f"| {c['name']} | {c['category']} | {c['panel']} | {r.get('n_matched','NA')} | {r.get('n_oos_rows','—')}/{r.get('n_oos_dates','—')} | {r.get('estimate_pp','NA') if r.get('evaluable') else 'not evaluable'} | {r.get('ci_date_pp','—') if r.get('evaluable') else '—'} | {r.get('ci_game_pp','—') if r.get('evaluable') else '—'} | {r.get('p_greater_date_boot','NA') if r.get('evaluable') else '—'} |")
    if any(not c["result"].get("evaluable") for c in a["feature_discovery"]["candidates"]):
        L.append("\nNot evaluable reasons: " + "; ".join(f"{c['name']}: {c['result'].get('reason')}" for c in a["feature_discovery"]["candidates"] if not c["result"].get("evaluable")) + ".")
    L.append("\n## Multiplicity\n")
    mt = a["multiple_testing"]
    L.append(f"- Global ledger: {mt['total_ledger_cells']} cells, {mt['finite_p_cells']} finite p-values, {mt['none_p_cells']} not evaluable; BH q<=0.05: **{mt['bh_q_le_0_05']}**, Holm<=0.05: **{mt['holm_le_0_05']}**, min BH q={mt['min_bh_q']}.")
    n_f3_cells = len(a.get('bucket_replication_f3', []))
    L.append(f"- Families: {mt['families']}. Includes all 20 primary bucket-sport cells, {n_f3_cells} F3 bucket-sport cells (NBA/NCAAB/NHL; NFL had 0 settled band rows), primary paired contrasts, season folds, F3 Design B contrasts/folds/model checks, holdout checks, historical bucket cells, and every invented feature candidate.")
    L.append("\n## Gate checks\n")
    for k, v in a["gate_checks"].items():
        L.append(f"- `{k}`: {v}")
    L.append("\n## Limitations and next branches\n")
    for x in a["limitations"]:
        L.append(f"- {x}")
    L.append("- **Next branch 1:** Wait for >=15 settled ET dates on/after 2026-12-28 with full real Kalshi 85-95c candidate legs and run the frozen primary paired test unchanged.")
    L.append("- **Next branch 2:** Test a different lever than stripping AVOID buckets: lower-ask balanced tickets or a calibrated leg-hit model trained only on pre-2026-11-28 real-vig rows, with executable combo quotes and fill-conditional maker simulation before any ROI claim.")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
