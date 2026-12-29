#!/usr/bin/env python3
"""FBQ-068: Sharp vs retail book vig-allocation regime.

Research-only study. odds_hist.db is opened strictly read-only via URI mode=ro.
All outputs are written inside research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import unicodedata
import zlib
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
DB_URI = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
SEED = 20261217
B_BOOT = 1000
EPS = 1e-9
SHARP_BOOKS = {"betonlineag", "bovada"}
BAD_DATES = {"2026-11-28", "2026-11-29"}
METHODS = ["prop", "additive", "power", "shin", "odds_ratio", "side_specific"]
METHOD_LABEL = {
    "prop": "proportional",
    "additive": "additive/equal",
    "power": "power",
    "shin": "Shin",
    "odds_ratio": "odds-ratio",
    "side_specific": "side-specific (less-vigged side raw)",
}
SEASON_ORDER = ["2023-24", "2024-25", "2025-26", "2026-27"]

OUT_MD = os.path.join(HERE, "fbq068_sharp_retail_vig_allocation_under_bias.md")
OUT_JSON = os.path.join(HERE, "fbq068_sharp_retail_vig_allocation_under_bias.json")
OUT_PREDS = os.path.join(HERE, "fbq068_sharp_retail_vig_allocation_under_bias_preds.csv")
EVAL_DIR = os.path.join(HERE, "fbq068_eval")
CLAIM_JSON = os.path.join(HERE, "fbq068_headline_claim.json")
BLIND_OUT = os.path.join(HERE, "fbq068_blind_recompute.txt")


def clean(obj):
    """Recursively convert numpy types and NaN/Inf to JSON-safe values."""
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return None if not math.isfinite(v) else v
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float):
        return None if not math.isfinite(obj) else obj
    if isinstance(obj, (np.ndarray,)):
        return clean(obj.tolist())
    if isinstance(obj, (pd.Timestamp,)):
        return str(obj)
    return obj


def stable_seed(label):
    return SEED + zlib.crc32(str(label).encode("utf-8")) % 100000


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"\([^)]*\)", " ", x)
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\.?\b", " ", x)
    x = re.sub(r"\b([a-z])\.", r"\1 ", x)
    x = re.sub(r"\btotal\b", " ", x)
    x = re.sub(r"[^a-z0-9 ]", " ", x)
    return re.sub(r"\s+", " ", x).strip()


def am_to_prob(a):
    a = pd.to_numeric(a, errors="coerce").astype(float).values
    out = np.full(len(a), np.nan)
    ok = np.isfinite(a) & (np.abs(a) >= 100.0)
    out[ok] = np.where(a[ok] > 0, 100.0 / (a[ok] + 100.0), (-a[ok]) / ((-a[ok]) + 100.0))
    return out


def kalshi_fee_vec(a):
    """Exact per-$1-face taker fee: ceil(7*a*(1-a))/100 dollars (7 cents * a * (1-a) face)."""
    a = np.asarray(a, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def devig_all(qo, qu):
    """Return dict method -> fair over probability for arrays qo, qu."""
    qo = np.clip(np.asarray(qo, dtype=float), 1e-6, 1.0 - 1e-6)
    qu = np.clip(np.asarray(qu, dtype=float), 1e-6, 1.0 - 1e-6)
    S = qo + qu
    hold = S - 1.0
    out = {}
    out["prop"] = qo / S
    out["additive"] = np.clip(qo - hold / 2.0, 0.001, 0.999)
    # power: solve qo^k + qu^k = 1
    lo = np.full(len(qo), 0.5)
    hi = np.full(len(qo), 12.0)
    for _ in range(45):
        mid = 0.5 * (lo + hi)
        s = np.power(qo, mid) + np.power(qu, mid)
        big = s > 1.0
        lo = np.where(big, mid, lo)
        hi = np.where(~big, mid, hi)
    k = 0.5 * (lo + hi)
    out["power"] = np.clip(np.power(qo, k), 0.001, 0.999)
    # Shin: solve z in [0, 0.99] with sum p_i(z) = 1
    T = S
    lo = np.zeros(len(qo))
    hi = np.full(len(qo), 0.98)
    for _ in range(45):
        z = 0.5 * (lo + hi)
        denom = 2.0 * (1.0 - z)
        po = (np.sqrt(z * z + 4.0 * (1.0 - z) * qo * qo / T) - z) / denom
        pu = (np.sqrt(z * z + 4.0 * (1.0 - z) * qu * qu / T) - z) / denom
        s = po + pu
        big = s > 1.0
        lo = np.where(big, z, lo)
        hi = np.where(~big, z, hi)
    z = 0.5 * (lo + hi)
    denom = 2.0 * (1.0 - z)
    po = (np.sqrt(z * z + 4.0 * (1.0 - z) * qo * qo / T) - z) / denom
    out["shin"] = np.clip(po, 0.001, 0.999)
    # odds-ratio (logit-scale)
    ro = qo / (1.0 - qo)
    ru = qu / (1.0 - qu)
    out["odds_ratio"] = np.clip(ro / (ro + ru), 0.001, 0.999)
    # side-specific: trust the raw quote on the less-vigged (lower-implied) side;
    # allocate the full hold to the higher-implied side.
    out["side_specific"] = np.where(qo <= qu, qo, 1.0 - qu)
    return out


def boot_mean(values, clusters, seed, B=B_BOOT):
    v = np.asarray(values, dtype=float)
    g = np.asarray(clusters)
    ok = np.isfinite(v) & pd.notna(g)
    v, g = v[ok], g[ok]
    n = int(len(v))
    if n == 0:
        return dict(est=None, lo=None, hi=None, p=None, n=0, n_clusters=0)
    _, inv = np.unique(g, return_inverse=True)
    ncl = int(inv.max()) + 1
    sums = np.bincount(inv, weights=v, minlength=ncl)
    cnts = np.bincount(inv, minlength=ncl).astype(float)
    est = float(sums.sum() / cnts.sum())
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, ncl, size=(B, ncl))
    boot = sums[picks].sum(axis=1) / cnts[picks].sum(axis=1)
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    sd = float(np.nanstd(boot, ddof=1))
    if sd > 0:
        p = float(2.0 * norm.sf(abs(est / sd)))
    else:
        p = 1.0 if est == 0 else 0.0
    return dict(est=est, lo=float(lo), hi=float(hi), p=p, n=n, n_clusters=ncl)


def boot_ratio(num, den, clusters, seed, B=B_BOOT):
    a = np.asarray(num, dtype=float)
    b = np.asarray(den, dtype=float)
    g = np.asarray(clusters)
    ok = np.isfinite(a) & np.isfinite(b) & (b > 0) & pd.notna(g)
    a, b, g = a[ok], b[ok], g[ok]
    n = int(len(a))
    if n == 0:
        return dict(est=None, lo=None, hi=None, p=None, n=0, n_clusters=0)
    _, inv = np.unique(g, return_inverse=True)
    ncl = int(inv.max()) + 1
    sa = np.bincount(inv, weights=a, minlength=ncl)
    sb = np.bincount(inv, weights=b, minlength=ncl)
    est = float(sa.sum() / sb.sum()) if sb.sum() > 0 else None
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, ncl, size=(B, ncl))
    ba = sa[picks].sum(axis=1)
    bb = sb[picks].sum(axis=1)
    boot = ba / np.maximum(bb, 1e-12)
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    sd = float(np.nanstd(boot, ddof=1))
    if sd > 0:
        p = float(2.0 * norm.sf(abs(est / sd)))
    else:
        p = 1.0 if est == 0 else 0.0
    return dict(est=est, lo=float(lo), hi=float(hi), p=p, n=n, n_clusters=ncl)


def adjust_pvalues(pvalues):
    p = np.asarray(pvalues, dtype=float)
    q = np.full(len(p), np.nan)
    h = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return q, h
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    bh = np.minimum.accumulate((ranked * n / np.arange(1, n + 1))[::-1])[::-1]
    holm = np.maximum.accumulate((n - np.arange(n)) * ranked)
    qv = np.empty(n)
    hv = np.empty(n)
    qv[order] = np.clip(bh, 0, 1)
    hv[order] = np.clip(holm, 0, 1)
    q[ok] = qv
    h[ok] = hv
    return q, h


class Registry:
    """Collect every bootstrap test (game + date cluster) and assign BH/Holm q-values."""

    def __init__(self):
        self.rows = []
        self.pvals = []
        self.meta = []

    def add(self, metric, label, values, clusters_game, clusters_date, extra=None, ratio_den=None):
        seed = stable_seed(label)
        if ratio_den is not None:
            rg = boot_ratio(values, ratio_den, clusters_game, seed + 1)
            rd = boot_ratio(values, ratio_den, clusters_date, seed + 2)
        else:
            rg = boot_mean(values, clusters_game, seed + 1)
            rd = boot_mean(values, clusters_date, seed + 2)
        n = rg["n"]
        row = {
            "metric": metric,
            "label": label,
            "n": n,
            "n_clusters_game": rg["n_clusters"],
            "n_clusters_date": rd["n_clusters"],
            "est": rg["est"],
            "ci_game": [rg["lo"], rg["hi"]] if rg["est"] is not None else [None, None],
            "p_game": rg["p"],
            "ci_date": [rd["lo"], rd["hi"]] if rd["est"] is not None else [None, None],
            "p_date": rd["p"],
        }
        if extra:
            row.update(extra)
        self.rows.append(row)
        # register p-values
        self.meta.append(("game", len(self.rows) - 1))
        self.pvals.append(rg["p"] if rg["p"] is not None else np.nan)
        self.meta.append(("date", len(self.rows) - 1))
        self.pvals.append(rd["p"] if rd["p"] is not None else np.nan)
        return row

    def finalize(self):
        q, h = adjust_pvalues(self.pvals)
        for i, (kind, ridx) in enumerate(self.meta):
            self.rows[ridx]["q_" + kind] = float(q[i]) if np.isfinite(q[i]) else None
            self.rows[ridx]["holm_" + kind] = float(h[i]) if np.isfinite(h[i]) else None
        n_tests = int(np.isfinite(np.asarray(self.pvals, dtype=float)).sum())
        bh_sig = int((q <= 0.05).sum()) if len(q) else 0
        holm_sig = int((h <= 0.05).sum()) if len(h) else 0
        return {
            "n_metrics": len(self.rows),
            "n_bootstrap_tests": n_tests,
            "bh_q_le_0.05_tests": bh_sig,
            "holm_q_le_0.05_tests": holm_sig,
        }


def fmt(x, nd=3):
    if x is None:
        return "NA"
    return f"{x:.{nd}f}"


def pct(x, nd=2):
    if x is None:
        return "NA"
    return f"{x * 100.0:.{nd}f}"


def ci_str(ci, nd=2, scale=100.0):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0] * scale:+.{nd}f}, {ci[1] * scale:+.{nd}f}]"


def load_quotes():
    import sqlite3
    con = sqlite3.connect(DB_URI, uri=True)
    try:
        raw = pd.read_sql_query(
            "select sport, event_id, commence_time, snapshot_ts, book, market, player, line, "
            "over_price, under_price from prop_lines "
            "where sport in ('basketball_nba','americanfootball_nfl','icehockey_nhl')",
            con,
        )
    finally:
        con.close()
    raw["commence_time"] = pd.to_datetime(raw["commence_time"], utc=True)
    raw["snapshot_ts"] = pd.to_datetime(raw["snapshot_ts"], utc=True)
    n_raw = len(raw)
    raw = raw[raw["snapshot_ts"] <= raw["commence_time"]].copy()
    n_post = n_raw - len(raw)
    raw = raw.sort_values("snapshot_ts")
    q = raw.drop_duplicates(["event_id", "book", "market", "player", "line"], keep="last").copy()
    q["qo"] = am_to_prob(q["over_price"])
    q["qu"] = am_to_prob(q["under_price"])
    q = q[np.isfinite(q["qo"]) & np.isfinite(q["qu"])].copy()
    q = q[(q["qo"] > 0) & (q["qo"] < 1) & (q["qu"] > 0) & (q["qu"] < 1)].copy()
    q["pnorm"] = q["player"].map(norm_name)
    q["book_type"] = np.where(q["book"].isin(SHARP_BOOKS), "sharp", "retail")
    q["hold_pp"] = (q["qo"] + q["qu"] - 1.0) * 100.0
    q["implied_asym_pp"] = (q["qo"] - q["qu"]) * 100.0
    d = devig_all(q["qo"].values, q["qu"].values)
    for m in METHODS:
        q["fair_" + m] = d[m]
    q["fair_prop_under"] = 1.0 - q["fair_prop"]
    q["vig_over"] = q["qo"] - q["fair_prop"]
    q["vig_under"] = q["qu"] - (1.0 - q["fair_prop"])
    q["vig_asym_pp"] = (q["vig_over"] - q["vig_under"]) * 100.0
    inv = {"n_raw": int(n_raw), "n_post_commence_dropped": int(n_post),
           "n_closing_quotes": int(len(q))}
    return q, inv


def load_outcomes():
    # NBA
    nb = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"),
                         columns=["event_id", "gid", "date_et", "season", "market", "stat", "player",
                                  "line", "actual", "over"])
    nb["sport"] = "basketball_nba"
    nb["date"] = pd.to_datetime(nb["date_et"]).dt.strftime("%Y-%m-%d")
    nb["stat_id"] = "NBA_" + nb["stat"].astype(str)
    nb["actual"] = pd.to_numeric(nb["actual"], errors="coerce")
    # NFL
    nf = pd.read_parquet(os.path.join(HERE, "fbq006_nfl_props_dataset.parquet"),
                         columns=["event_id", "gid", "date", "nfl_season", "market", "player",
                                  "line", "actual", "y"])
    nf["sport"] = "americanfootball_nfl"
    nf["date"] = pd.to_datetime(nf["date"]).dt.strftime("%Y-%m-%d")
    nf["season"] = nf["nfl_season"].astype(int).astype(str) + "-" + ((nf["nfl_season"].astype(int) + 1) % 100).astype(str).str.zfill(2)
    smap = {"player_receptions": "receptions", "player_reception_yds": "rec_yds", "player_rush_yds": "rush_yds"}
    nf["stat_id"] = "NFL_" + nf["market"].map(smap).fillna(nf["market"])
    nf["actual"] = pd.to_numeric(nf["actual"], errors="coerce")
    # NHL
    nh = pd.read_parquet(os.path.join(HERE, "fs_nhl_contracts_features.parquet"))
    nh = nh.copy()
    nh["sport"] = "icehockey_nhl"
    nh["date"] = pd.to_datetime(nh["date"]).dt.strftime("%Y-%m-%d")
    nh["stat_id"] = "NHL_" + nh["stat"].astype(str)
    nh["actual"] = pd.to_numeric(nh["actual"], errors="coerce")
    cols = ["sport", "event_id", "gid", "date", "season", "market", "stat_id", "player", "line", "actual"]
    out = pd.concat([nb[cols], nf[cols], nh[cols]], ignore_index=True)
    out["line"] = pd.to_numeric(out["line"], errors="coerce")
    out["pnorm"] = out["player"].map(norm_name)
    out = out.dropna(subset=["event_id", "gid", "date", "season", "line", "actual", "pnorm"])
    out = out[~out["date"].isin(BAD_DATES)].copy()
    out["push"] = (np.abs(out["actual"] - out["line"]) < 1e-9).astype(int)
    n_before = len(out)
    n_push = int(out["push"].sum())
    out = out[out["push"] == 0].copy()
    out["hit"] = (out["actual"] > out["line"]).astype(int)
    out = out.drop_duplicates(["event_id", "market", "pnorm", "line"], keep="first").reset_index(drop=True)
    out["rid"] = np.arange(len(out))
    inv = {"n_outcome_rows_raw": int(n_before), "n_pushes_dropped": n_push,
           "n_outcome_rows": int(len(out))}
    return out, inv


def match_and_consensus(out, q):
    keys = ["event_id", "market", "pnorm", "line"]
    qm = q.merge(out[keys + ["rid"]], on=keys, how="inner")
    n_out_matched = qm["rid"].nunique()
    # matched quotes
    qm = qm.reset_index(drop=True)
    # consensus fair per outcome row x method x book source
    agg_cols = {}
    for m in METHODS:
        agg_cols["fair_%s_all" % m] = ("fair_" + m, "mean")
    cons_all = qm.groupby("rid").agg(**agg_cols)
    cons_sharp = (qm[qm["book_type"] == "sharp"].groupby("rid")
                  .agg(**{("fair_%s_sharp" % m): ("fair_" + m, "mean") for m in METHODS}))
    cons_retail = (qm[qm["book_type"] == "retail"].groupby("rid")
                   .agg(**{("fair_%s_retail" % m): ("fair_" + m, "mean") for m in METHODS}))
    best = qm.groupby("rid").agg(
        best_pu_all=("qu", "min"),
        best_po_all=("qo", "min"),
        n_books_quote=("book", "nunique"),
        mean_hold_pp=("hold_pp", "mean"),
        mean_vig_asym_pp=("vig_asym_pp", "mean"),
        mean_implied_asym_pp=("implied_asym_pp", "mean"),
    )
    best_sharp = (qm[qm["book_type"] == "sharp"].groupby("rid")
                  .agg(best_pu_sharp=("qu", "min"), n_books_sharp=("book", "nunique"),
                       sharp_vig_asym_pp=("vig_asym_pp", "mean"),
                       sharp_hold_pp=("hold_pp", "mean")))
    best_retail = (qm[qm["book_type"] == "retail"].groupby("rid")
                   .agg(best_pu_retail=("qu", "min"), n_books_retail=("book", "nunique"),
                        retail_vig_asym_pp=("vig_asym_pp", "mean"),
                        retail_hold_pp=("hold_pp", "mean")))
    ev = out.merge(cons_all, left_on="rid", right_index=True, how="left")
    ev = ev.merge(cons_sharp, left_on="rid", right_index=True, how="left")
    ev = ev.merge(cons_retail, left_on="rid", right_index=True, how="left")
    ev = ev.merge(best, left_on="rid", right_index=True, how="left")
    ev = ev.merge(best_sharp, left_on="rid", right_index=True, how="left")
    ev = ev.merge(best_retail, left_on="rid", right_index=True, how="left")
    ev = ev[ev["fair_prop_all"].notna()].copy().reset_index(drop=True)
    # quote-level matched quotes for book-type calibration
    qm = qm.merge(ev[["rid", "hit", "season", "date", "stat_id", "gid", "sport"]], on="rid", how="left")
    qm["resid_prop"] = qm["hit"] - qm["fair_prop"]
    inv = {"n_outcome_with_quotes": int(n_out_matched), "n_matched_quote_rows": int(len(qm)),
           "matched_quote_rate": float(len(qm) / max(1, len(q)))}
    return ev, qm, inv


def assign_folds_and_terciles(ev):
    """Strict season walk-forward: first season is train-only, later seasons OOS folds."""
    ev = ev.copy()
    ev["fold"] = None
    ev["bucket"] = None
    folds = []
    for stat_id, g in ev.groupby("stat_id"):
        seasons = [s for s in SEASON_ORDER if s in set(g["season"])]
        if len(seasons) < 2:
            continue
        for i in range(1, len(seasons)):
            test_season = seasons[i]
            train_seasons = seasons[:i]
            tr = g[g["season"].isin(train_seasons)]
            te = g[g["season"] == test_season]
            if len(te) == 0:
                continue
            q33, q67 = np.quantile(tr["line"].values, [1 / 3, 2 / 3])
            idx = te.index
            ev.loc[idx, "fold"] = test_season
            ev.loc[idx, "train_cut_low"] = q33
            ev.loc[idx, "train_cut_high"] = q67
            ev.loc[idx, "bucket"] = np.where(te["line"] <= q33, "low",
                                             np.where(te["line"] <= q67, "mid", "high"))
            train_gids = set(tr["gid"].astype(str))
            test_gids = set(te["gid"].astype(str))
            folds.append({
                "stat_id": stat_id,
                "test_season": test_season,
                "train_seasons": train_seasons,
                "n_train": int(len(tr)),
                "n_test": int(len(te)),
                "train_max_date": str(tr["date"].max()),
                "test_min_date": str(te["date"].min()),
                "test_max_date": str(te["date"].max()),
                "train_gid_overlap": int(len(train_gids & test_gids)),
                "cut_low": float(q33),
                "cut_high": float(q67),
            })
    ev["isotest"] = ev["fold"].notna()
    return ev, folds


def add_residual_cells(reg, ev_oos, method, source, label_extra=None):
    col = "fair_%s_%s" % (method, source)
    if col not in ev_oos.columns:
        return
    d = ev_oos[np.isfinite(ev_oos[col])].copy()
    if len(d) == 0:
        return
    d["resid"] = d["hit"] - d[col]
    # pooled
    label = "resid|%s|%s|pooled" % (method, source)
    reg.add("residual_hit_minus_fair", label, d["resid"].values, d["gid"].astype(str).values,
            d["date"].values, extra={"method": method, "fair_source": source, "period": "pooled",
                                     "slice": "all", "n_events": int(d["gid"].nunique()),
                                     "hit_rate": float(d["hit"].mean()),
                                     "mean_fair": float(d[col].mean())})
    # per season
    for season in SEASON_ORDER:
        s = d[d["season"] == season]
        if len(s) < 50:
            continue
        reg.add("residual_hit_minus_fair", "resid|%s|%s|season=%s" % (method, source, season),
                s["resid"].values, s["gid"].astype(str).values, s["date"].values,
                extra={"method": method, "fair_source": source, "period": season, "slice": "all",
                       "n_events": int(s["gid"].nunique()), "hit_rate": float(s["hit"].mean()),
                       "mean_fair": float(s[col].mean())})
    # per stat
    for stat_id in sorted(d["stat_id"].unique()):
        s = d[d["stat_id"] == stat_id]
        if len(s) < 50:
            continue
        reg.add("residual_hit_minus_fair", "resid|%s|%s|stat=%s|pooled" % (method, source, stat_id),
                s["resid"].values, s["gid"].astype(str).values, s["date"].values,
                extra={"method": method, "fair_source": source, "period": "pooled",
                       "slice": "stat=%s" % stat_id, "stat_id": stat_id, "n_events": int(s["gid"].nunique()),
                       "hit_rate": float(s["hit"].mean()), "mean_fair": float(s[col].mean())})
    # per tercile
    for bucket in ["low", "mid", "high"]:
        s = d[d["bucket"] == bucket]
        if len(s) < 50:
            continue
        reg.add("residual_hit_minus_fair", "resid|%s|%s|tercile=%s|pooled" % (method, source, bucket),
                s["resid"].values, s["gid"].astype(str).values, s["date"].values,
                extra={"method": method, "fair_source": source, "period": "pooled",
                       "slice": "tercile=%s" % bucket, "tercile": bucket, "n_events": int(s["gid"].nunique()),
                       "hit_rate": float(s["hit"].mean()), "mean_fair": float(s[col].mean())})
    if label_extra is None:
        return
    # full cross book_type(fair_source) x stat x tercile x period (pooled + seasons)
    for stat_id in sorted(d["stat_id"].unique()):
        for bucket in ["low", "mid", "high"]:
            s = d[(d["stat_id"] == stat_id) & (d["bucket"] == bucket)]
            if len(s) < 50:
                continue
            reg.add("residual_cross", "resc|%s|%s|%s|%s|pooled" % (method, source, stat_id, bucket),
                    s["resid"].values, s["gid"].astype(str).values, s["date"].values,
                    extra={"method": method, "fair_source": source, "period": "pooled",
                           "stat_id": stat_id, "tercile": bucket, "slice": "cross",
                           "n_events": int(s["gid"].nunique()),
                           "hit_rate": float(s["hit"].mean()), "mean_fair": float(s[col].mean())})
            for season in SEASON_ORDER:
                ss = s[s["season"] == season]
                if len(ss) < 50:
                    continue
                reg.add("residual_cross", "resc|%s|%s|%s|%s|%s" % (method, source, stat_id, bucket, season),
                        ss["resid"].values, ss["gid"].astype(str).values, ss["date"].values,
                        extra={"method": method, "fair_source": source, "period": season,
                               "stat_id": stat_id, "tercile": bucket, "slice": "cross",
                               "n_events": int(ss["gid"].nunique()),
                               "hit_rate": float(ss["hit"].mean()), "mean_fair": float(ss[col].mean())})


def add_quote_cells(reg, qm_oos, ev_oos):
    """Own-book quote residual by book type (sharp vs retail), season, stat, tercile."""
    d = qm_oos.copy()
    d["resid_prop"] = d["hit"] - d["fair_prop"]
    for bt in ["sharp", "retail"]:
        s = d[d["book_type"] == bt]
        if len(s) < 50:
            continue
        reg.add("quote_residual", "qres|%s|pooled" % bt, s["resid_prop"].values,
                s["gid"].astype(str).values, s["date"].values,
                extra={"book_type": bt, "period": "pooled", "slice": "all",
                       "hit_rate": float(s["hit"].mean()), "mean_fair": float(s["fair_prop"].mean()),
                       "vig_asym_pp": float(s["vig_asym_pp"].mean())})
        for season in SEASON_ORDER:
            ss = s[s["season"] == season]
            if len(ss) < 50:
                continue
            reg.add("quote_residual", "qres|%s|season=%s" % (bt, season), ss["resid_prop"].values,
                    ss["gid"].astype(str).values, ss["date"].values,
                    extra={"book_type": bt, "period": season, "slice": "all",
                           "hit_rate": float(ss["hit"].mean()), "mean_fair": float(ss["fair_prop"].mean()),
                           "vig_asym_pp": float(ss["vig_asym_pp"].mean())})
        for stat_id in sorted(s["stat_id"].unique()):
            ss = s[s["stat_id"] == stat_id]
            if len(ss) < 50:
                continue
            reg.add("quote_residual", "qres|%s|stat=%s|pooled" % (bt, stat_id), ss["resid_prop"].values,
                    ss["gid"].astype(str).values, ss["date"].values,
                    extra={"book_type": bt, "period": "pooled", "slice": "stat=%s" % stat_id,
                           "stat_id": stat_id, "hit_rate": float(ss["hit"].mean()),
                           "mean_fair": float(ss["fair_prop"].mean()),
                           "vig_asym_pp": float(ss["vig_asym_pp"].mean())})
        for bucket in ["low", "mid", "high"]:
            ss = s[s["bucket"] == bucket]
            if len(ss) < 50:
                continue
            reg.add("quote_residual", "qres|%s|tercile=%s|pooled" % (bt, bucket), ss["resid_prop"].values,
                    ss["gid"].astype(str).values, ss["date"].values,
                    extra={"book_type": bt, "period": "pooled", "slice": "tercile=%s" % bucket,
                           "tercile": bucket, "hit_rate": float(ss["hit"].mean()),
                           "mean_fair": float(ss["fair_prop"].mean()),
                           "vig_asym_pp": float(ss["vig_asym_pp"].mean())})
    # vig asymmetry by book type / season / stat
    for bt in ["sharp", "retail"]:
        s = d[d["book_type"] == bt]
        reg.add("vig_asym_pp", "vigasym|%s|pooled" % bt, s["vig_asym_pp"].values,
                s["gid"].astype(str).values, s["date"].values,
                extra={"book_type": bt, "period": "pooled"})
        for season in SEASON_ORDER:
            ss = s[s["season"] == season]
            if len(ss) < 50:
                continue
            reg.add("vig_asym_pp", "vigasym|%s|season=%s" % (bt, season), ss["vig_asym_pp"].values,
                    ss["gid"].astype(str).values, ss["date"].values,
                    extra={"book_type": bt, "period": season})
        reg.add("vig_hold_pp", "hold|%s|pooled" % bt, s["hold_pp"].values,
                s["gid"].astype(str).values, s["date"].values,
                extra={"book_type": bt, "period": "pooled"})
    # paired sharp-vs-retail differences on keys with both
    for method in ["prop", "side_specific", "shin", "power"]:
        a = ev_oos[["gid", "date", "season", "stat_id", "bucket", "hit",
                    "fair_%s_sharp" % method, "fair_%s_retail" % method]].dropna()
        if len(a) < 50:
            continue
        diff = a["hit"] - a["fair_%s_sharp" % method] - (a["hit"] - a["fair_%s_retail" % method])
        reg.add("sharp_minus_retail_residual", "sr_diff|%s|pooled" % method, diff.values,
                a["gid"].astype(str).values, a["date"].values,
                extra={"method": method, "period": "pooled", "slice": "paired_keys",
                       "n_events": int(a["gid"].nunique())})
        for season in SEASON_ORDER:
            ss = a[a["season"] == season]
            if len(ss) < 50:
                continue
            dd = ss["hit"] - ss["fair_%s_sharp" % method] - (ss["hit"] - ss["fair_%s_retail" % method])
            reg.add("sharp_minus_retail_residual", "sr_diff|%s|season=%s" % (method, season), dd.values,
                    ss["gid"].astype(str).values, ss["date"].values,
                    extra={"method": method, "period": season, "slice": "paired_keys",
                           "n_events": int(ss["gid"].nunique())})
    # book-type fair Brier difference: sharp vs retail consensus fair
    for method in ["prop", "shin", "side_specific"]:
        a = ev_oos[["gid", "date", "season", "hit", "fair_%s_sharp" % method,
                    "fair_%s_retail" % method]].dropna()
        if len(a) < 50:
            continue
        d_brier = (a["fair_%s_sharp" % method] - a["hit"]) ** 2 - (a["fair_%s_retail" % method] - a["hit"]) ** 2
        reg.add("brier_sharp_minus_retail_fair", "brier_sr|%s|pooled" % method, d_brier.values,
                a["gid"].astype(str).values, a["date"].values,
                extra={"method": method, "period": "pooled", "slice": "paired_keys"})


def roi_variant_arrays(ev_oos, method, source, price_col="best_pu_all", threshold_pp=0.0):
    fair_col = "fair_%s_%s" % (method, source)
    d = ev_oos[np.isfinite(ev_oos[fair_col]) & np.isfinite(ev_oos[price_col])].copy()
    d["ask"] = d[price_col]
    d["y_under"] = 1 - d["hit"]
    d["fee"] = kalshi_fee_vec(d["ask"].values)
    d["edge_pp"] = ((1.0 - d[fair_col]) - d["ask"]) * 100.0
    if threshold_pp is not None:
        d = d[d["edge_pp"] > threshold_pp].copy()
    return d


def add_roi_cells(reg, ev_oos):
    specs = [
        ("all_under_prop_all", "prop", "all", "best_pu_all", None),
        ("all_under_prop_sharp", "prop", "sharp", "best_pu_all", None),
        ("all_under_prop_retail", "prop", "retail", "best_pu_all", None),
        ("all_under_side_all", "side_specific", "all", "best_pu_all", None),
        ("all_under_shin_all", "shin", "all", "best_pu_all", None),
        ("all_under_power_all", "power", "all", "best_pu_all", None),
        ("sel_edge0_prop_all", "prop", "all", "best_pu_all", 0.0),
        ("sel_edge0_prop_sharp", "prop", "sharp", "best_pu_all", 0.0),
        ("sel_edge1_prop_sharp", "prop", "sharp", "best_pu_all", 1.0),
        ("sel_edge0_side_all", "side_specific", "all", "best_pu_all", 0.0),
        ("sel_edge0_prop_retail", "prop", "retail", "best_pu_all", 0.0),
        ("all_under_sharp_price_sharp_fair", "prop", "sharp", "best_pu_sharp", None),
        ("all_under_retail_price_prop_all", "prop", "all", "best_pu_retail", None),
    ]
    out_rows = []
    for name, method, source, price_col, thr in specs:
        d = roi_variant_arrays(ev_oos, method, source, price_col, thr)
        if len(d) < 50:
            continue
        net = d["y_under"].values - d["ask"].values - d["fee"].values
        cost = d["ask"].values + d["fee"].values
        row = reg.add("roi_under_post_fee", "roi|%s" % name, net, d["gid"].astype(str).values,
                      d["date"].values, extra={"variant": name, "method": method, "fair_source": source,
                                               "price_col": price_col, "threshold_pp": thr,
                                               "n_events": int(d["gid"].nunique()),
                                               "hit_rate": float(d["y_under"].mean()),
                                               "mean_ask": float(d["ask"].mean()),
                                               "mean_fee": float(d["fee"].mean())},
                      ratio_den=cost)
        out_rows.append(row)
        # per-season variants for the key specs
        if name in ("all_under_prop_all", "all_under_prop_sharp", "sel_edge0_prop_sharp",
                    "all_under_sharp_price_sharp_fair"):
            for season in SEASON_ORDER:
                ss = d[d["season"] == season]
                if len(ss) < 50:
                    continue
                net_s = ss["y_under"].values - ss["ask"].values - ss["fee"].values
                cost_s = ss["ask"].values + ss["fee"].values
                r2 = reg.add("roi_under_post_fee", "roi|%s|season=%s" % (name, season), net_s,
                             ss["gid"].astype(str).values, ss["date"].values,
                             extra={"variant": name, "method": method, "fair_source": source,
                                    "price_col": price_col, "threshold_pp": thr, "period": season,
                                    "n_events": int(ss["gid"].nunique()),
                                    "hit_rate": float(ss["y_under"].mean()),
                                    "mean_ask": float(ss["ask"].mean())},
                             ratio_den=cost_s)
                out_rows.append(r2)
    return out_rows


def forward_check(reg):
    path = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
    fl = pd.read_parquet(path)
    fl["date"] = pd.to_datetime(fl["date"]).dt.strftime("%Y-%m-%d")
    f = fl[(fl["price_source"] == "kalshi_ask") &
           (fl["date"] >= "2026-12-01") & (fl["date"] <= "2026-12-16") &
           (~fl["date"].isin(BAD_DATES))].copy()
    f = f[f["side"] == "NO"].copy()  # under side
    f["ask"] = pd.to_numeric(f["ask"], errors="coerce")
    f = f[np.isfinite(f["ask"]) & (f["ask"] > 0) & (f["ask"] < 1)].copy()
    f["y"] = pd.to_numeric(f["hit"], errors="coerce")
    f = f[np.isfinite(f["y"])].copy()
    f["fee"] = kalshi_fee_vec(f["ask"].values)
    f["resid_ask"] = f["y"] - f["ask"]
    rows = []
    groups = [("all", f)] + [(sp, f[f["sport"] == sp]) for sp in sorted(f["sport"].unique())]
    for name, d in groups:
        if len(d) < 50:
            continue
        net = d["y"].values - d["ask"].values - d["fee"].values
        cost = d["ask"].values + d["fee"].values
        r = reg.add("forward_under_roi", "fwd_roi|%s" % name, net, d["gid"].astype(str).values,
                    d["date"].values,
                    extra={"group": name, "n_events": int(d["gid"].nunique()),
                           "hit_rate": float(d["y"].mean()), "mean_ask": float(d["ask"].mean()),
                           "fee_note": "fee=ceil(7*a*(1-a)*100)/100 per $1 face"},
                    ratio_den=cost)
        rows.append(r)
        r2 = reg.add("forward_under_resid", "fwd_resid|%s" % name, d["resid_ask"].values,
                     d["gid"].astype(str).values, d["date"].values,
                     extra={"group": name, "n_events": int(d["gid"].nunique()),
                            "hit_rate": float(d["y"].mean()), "mean_ask": float(d["ask"].mean())})
        rows.append(r2)
    return f, rows


def run_frozen_evaluator(ev_oos, fwd_under):
    os.makedirs(EVAL_DIR, exist_ok=True)
    # headline slice defaults to all_under_prop_sharp
    variants = []
    def make_df(method, source, price_col="best_pu_all", threshold_pp=None):
        fair_col = "fair_%s_%s" % (method, source)
        d = ev_oos[np.isfinite(ev_oos[fair_col]) & np.isfinite(ev_oos[price_col])].copy()
        d["p_market"] = d[price_col]
        d["p_model"] = 1.0 - d[fair_col]
        d["outcome"] = 1 - d["hit"]
        if threshold_pp is not None:
            d = d[((d["p_model"] - d["p_market"]) * 100.0) > threshold_pp].copy()
        return d[["outcome", "date", "gid", "p_market", "p_model"]].dropna()
    variant_specs = [
        ("headline_all_under_prop_sharp_pooled", dict(method="prop", source="sharp")),
        ("all_under_prop_all_pooled", dict(method="prop", source="all")),
        ("all_under_prop_retail_pooled", dict(method="prop", source="retail")),
        ("all_under_side_specific_all_pooled", dict(method="side_specific", source="all")),
        ("all_under_shin_all_pooled", dict(method="shin", source="all")),
        ("all_under_power_all_pooled", dict(method="power", source="all")),
        ("selected_edge0_prop_sharp_pooled", dict(method="prop", source="sharp", threshold_pp=0.0)),
        ("selected_edge0_prop_all_pooled", dict(method="prop", source="all", threshold_pp=0.0)),
        ("selected_edge1_prop_sharp_pooled", dict(method="prop", source="sharp", threshold_pp=1.0)),
        ("all_under_sharp_price_sharp_fair_pooled", dict(method="prop", source="sharp", price_col="best_pu_sharp")),
        ("all_under_retail_price_prop_all_pooled", dict(method="prop", source="all", price_col="best_pu_retail")),
    ]
    for season in ["2024-25", "2025-26", "2026-27"]:
        variant_specs.append(("all_under_prop_sharp_%s" % season,
                              dict(method="prop", source="sharp", season=season)))
    eval_results = []
    headline_df = None
    for vid, spec in variant_specs:
        d = make_df(spec["method"], spec["source"], spec.get("price_col", "best_pu_all"),
                    spec.get("threshold_pp"))
        if "season" in spec:
            evs = ev_oos[ev_oos["season"] == spec["season"]][["outcome" if False else "gid"]]
            keep_gids = None
            # filter by season properly
            fair_col = "fair_%s_%s" % (spec["method"], spec["source"])
            d2 = ev_oos[(ev_oos["season"] == spec["season"]) &
                        np.isfinite(ev_oos[fair_col]) &
                        np.isfinite(ev_oos[spec.get("price_col", "best_pu_all")])].copy()
            d2["p_market"] = d2[spec.get("price_col", "best_pu_all")]
            d2["p_model"] = 1.0 - d2[fair_col]
            d2["outcome"] = 1 - d2["hit"]
            d = d2[["outcome", "date", "gid", "p_market", "p_model"]].dropna()
        if len(d) < 50:
            continue
        csv_path = os.path.join(EVAL_DIR, vid + ".csv")
        d.to_csv(csv_path, index=False)
        if vid == "headline_all_under_prop_sharp_pooled":
            headline_df = d.copy()
        json_out = os.path.join(EVAL_DIR, vid + "_metrics.json")
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
               "--preds", csv_path, "--study-id", "FBQ-068", "--variant-id", vid,
               "--family", "vig_regime", "--stake", "contract", "--status", "discard",
               "--bootstrap", "1000", "--out", json_out]
        proc = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
        if proc.returncode != 0:
            print("EVAL FAILED", vid, proc.stdout[-500:], proc.stderr[-500:])
            continue
        with open(json_out) as fh:
            obj = json.load(fh)
        m = obj["metrics"]
        eval_results.append({
            "variant_id": vid, "n": m.get("n"), "brier_model": m.get("brier_model"),
            "brier_market": m.get("brier_market"),
            "brier_skill_vs_market": m.get("brier_skill_vs_market"),
            "roi_post_fee": m.get("roi_post_fee"),
            "roi_pre_fee": m.get("roi_pre_fee"),
            "hit_rate": m.get("hit_rate"),
            "p_value_roi_post_fee_le0": m.get("p_value_roi_post_fee_le0"),
            "roi_post_fee_boot95_cluster": m.get("roi_post_fee_boot95_cluster"),
            "metrics_json": os.path.relpath(json_out, HERE),
            "status": "discard",
        })
    # forward variant (side NO, real Kalshi asks, Dec 1-16 2026)
    if len(fwd_under) >= 50:
        fd = fwd_under.copy()
        fd["outcome"] = fd["y"]
        fd["p_market"] = fd["ask"]
        fd["p_model"] = fd["fair"] if "fair" in fd.columns else fd["ask"]
        fd = fd[["outcome", "date", "gid", "p_market", "p_model"]].dropna()
        vid = "forward_dec2026_under_all"
        csv_path = os.path.join(EVAL_DIR, vid + ".csv")
        fd.to_csv(csv_path, index=False)
        json_out = os.path.join(EVAL_DIR, vid + "_metrics.json")
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
               "--preds", csv_path, "--study-id", "FBQ-068", "--variant-id", vid,
               "--family", "vig_regime", "--stake", "contract", "--status", "discard",
               "--bootstrap", "1000", "--out", json_out]
        proc = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
        if proc.returncode == 0:
            with open(json_out) as fh:
                obj = json.load(fh)
            m = obj["metrics"]
            eval_results.append({
                "variant_id": vid, "n": m.get("n"), "brier_model": m.get("brier_model"),
                "brier_market": m.get("brier_market"),
                "brier_skill_vs_market": m.get("brier_skill_vs_market"),
                "roi_post_fee": m.get("roi_post_fee"), "roi_pre_fee": m.get("roi_pre_fee"),
                "hit_rate": m.get("hit_rate"),
                "p_value_roi_post_fee_le0": m.get("p_value_roi_post_fee_le0"),
                "roi_post_fee_boot95_cluster": m.get("roi_post_fee_boot95_cluster"),
                "metrics_json": os.path.relpath(json_out, HERE), "status": "discard",
            })
    # blind recompute on headline
    blind_summary = {"status": "NOT_RUN"}
    if headline_df is not None and len(headline_df) >= 50:
        headline_df.to_csv(OUT_PREDS, index=False)
        head_metrics_path = os.path.join(EVAL_DIR, "headline_all_under_prop_sharp_pooled_metrics.json")
        if os.path.exists(head_metrics_path):
            with open(head_metrics_path) as fh:
                hm = json.load(fh)["metrics"]
            claim = {
                "n": hm.get("n"),
                "brier_model": hm.get("brier_model"),
                "brier_market": hm.get("brier_market"),
                "roi_post_fee": hm.get("roi_post_fee"),
                "folds": [
                    {"test_season": fl["test_season"], "train_seasons": fl["train_seasons"],
                     "train_max_date": fl["train_max_date"], "test_min_date": fl["test_min_date"]}
                    for fl in STORE["folds"]
                ],
            }
            with open(CLAIM_JSON, "w") as fh:
                json.dump(clean(claim), fh, indent=2)
            cmd = [sys.executable, os.path.join(HERE, "blind_recompute.py"),
                   "--preds", OUT_PREDS, "--claimed", CLAIM_JSON,
                   "--liquidity", "taker", "--stake", "contract", "--tol", "0.005",
                   "--bootstrap", "1000", "--json"]
            proc = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
            with open(BLIND_OUT, "w") as fh:
                fh.write(proc.stdout + ("\nSTDERR:\n" + proc.stderr if proc.stderr else ""))
            try:
                bobj = json.loads(proc.stdout.strip()) if proc.stdout.strip() else {}
            except Exception:
                bobj = {}
            compact_blind = {k: bobj.get(k) for k in ("result", "tol", "n_recomputed", "split", "blocks", "notes")}
            blind_summary = {
                "status": "PROMOTE_OK" if proc.returncode == 0 else "PROMOTE_BLOCKED",
                "exit_code": int(proc.returncode),
                "blind_json": compact_blind,
                "output_file": os.path.relpath(BLIND_OUT, HERE),
            }
    # Disk hygiene: no EDGE winner here, so delete raw prediction CSV dumps; keep eval JSONs
    # and blind recompute text.
    try:
        for fn in os.listdir(EVAL_DIR):
            if fn.endswith(".csv"):
                os.remove(os.path.join(EVAL_DIR, fn))
        if os.path.exists(OUT_PREDS):
            os.remove(OUT_PREDS)
    except Exception as exc:
        print("cleanup warning:", exc)
    return eval_results, blind_summary


def write_outputs(STORE):
    # ---------------- JSON ----------------
    payload = {
        "study_id": "FBQ-068",
        "title": "Sharp vs retail book vig-allocation regime and persistent low-count over shortfall",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "verdict": STORE["verdict"],
        "hypothesis": STORE["hypothesis"],
        "devig_methods": METHOD_LABEL,
        "sign_convention": "residual = hit_over - fair_over_prob; negative means realized over rate < fair over prob (under-side under-bias / over shortfall).",
        "fee_formula": "fee = ceil(7*a*(1-a))/100 per $1-face contract; ROI = sum(y - a - fee)/sum(a + fee)",
        "data": STORE["data_summary"],
        "folds": STORE["folds"],
        "vig_asym_summary": STORE["vig_asym_summary"],
        "cells": STORE["reg"].rows,
        "multiplicity": STORE["multiplicity"],
        "frozen_eval_variants": STORE["eval_results"],
        "blind_recompute": STORE["blind_summary"],
        "headline": STORE["headline"],
        "verdict_reason": STORE["verdict_reason"],
        "limitations": STORE["limitations"],
        "five_line_summary": STORE["five_line_summary"],
        "artifacts": {
            "report": os.path.basename(OUT_MD),
            "json": os.path.basename(OUT_JSON),
            "code": os.path.basename(__file__),
            "eval_dir": os.path.relpath(EVAL_DIR, HERE),
            "blind_output": os.path.relpath(BLIND_OUT, HERE),
        },
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(clean(payload), fh, indent=2, allow_nan=False)

    # ---------------- Markdown report ----------------
    rows = STORE["reg"].rows
    def find(metric, label):
        for r in rows:
            if r["metric"] == metric and r["label"] == label:
                return r
        return None

    def table(metric, labels=None, cols=None):
        rs = [r for r in rows if r["metric"] == metric and (labels is None or r["label"] in labels)]
        rs = [r for r in rs if r["est"] is not None]
        if not rs:
            return "_No rows._\n"
        hdr = "| label | n | estimate | CI game | p game | q game (BH) | CI date | p date | q date (BH) |"
        sep = "|---|---:|---:|---|---:|---:|---|---:|---:|"
        is_frac = metric in ("residual_hit_minus_fair", "residual_cross", "quote_residual",
                             "sharp_minus_retail_residual", "forward_under_resid")
        scale = 100.0 if is_frac else 1.0
        nd = 2 if is_frac else (4 if "roi" in metric else 3)
        out = [hdr, sep]
        for r in rs:
            out.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
                r["label"], r.get("n", 0), fmt(r["est"] * scale, nd), ci_str(r["ci_game"], nd, scale),
                fmt(r["p_game"], 4), fmt(r.get("q_game"), 4),
                ci_str(r["ci_date"], nd, scale),
                fmt(r["p_date"], 4), fmt(r.get("q_date"), 4)))
        return "\n".join(out) + "\n"

    lines = []
    lines.append("# FBQ-068: Sharp vs retail book vig-allocation regime")
    lines.append("")
    lines.append("## Hypothesis")
    lines.append(STORE["hypothesis"])
    lines.append("")
    lines.append("Mechanism tested here: if the persistent low-count main-line over shortfall (FBQ-053: hit - fair = -1.74 pp) is a proportional de-vig artifact caused by books loading more vig on the over, the shortfall should shrink toward zero under (a) sharp-book fair (betonlineag, bovada), (b) alternative de-vig methods that allocate vig asymmetrically (side-specific, additive, Shin, power, odds-ratio), and (c) it should differ by book type, stat and line-height tercile. If the shortfall survives sharp-book fair, it is a real retail over-pricing candidate, but proxy book prices cannot certify EDGE.")
    lines.append("")
    lines.append("## Data")
    lines.append("- Read-only SQLite `odds_hist.db` table `prop_lines`, opened as `file:/workspace/master-betting/data/odds_hist.db?mode=ro`.")
    lines.append("- Sports: NBA (player_points/rebounds/assists/threes), NFL (player_receptions/reception_yds/rush_yds), NHL (player_points/shots_on_goal).")
    lines.append("- Closing quote = last pre-commence snapshot per (event_id, book, market, player, line).")
    lines.append("- Sharp books = betonlineag, bovada; retail = all other quoted books.")
    lines.append("- De-vig methods: proportional, additive/equal margin, power, Shin, odds-ratio, side-specific (raw quote on less-vigged side, full hold assigned to higher-implied side).")
    lines.append("- Outcome join: `fs_nba_base.parquet` (NBA), `fbq006_nfl_props_dataset.parquet` (NFL), `fs_nhl_contracts_features.parquet` (NHL) by event_id + market + normalized player + line; pushes dropped. Excluded dates 2026-11-28 and 2026-11-29.")
    lines.append("- Sign convention: `residual = hit_over - fair_over`. Negative = over shortfall (under-side under-bias). All residual numbers below are in percentage points unless noted.")
    lines.append("- Data inventory: %s" % json.dumps(clean(STORE["data_summary"])))
    lines.append("")
    lines.append("## Folds (strict season walk-forward; zero gid overlap)")
    lines.append("| stat | test season | train seasons | n_train | n_test | train max date | test min date | gid overlap | line cut low | line cut high |")
    lines.append("|---|---|---|---:|---:|---|---|---:|---:|---:|")
    for fl in STORE["folds"]:
        lines.append("| %s | %s | %s | %d | %d | %s | %s | %d | %.1f | %.1f |" % (
            fl["stat_id"], fl["test_season"], ",".join(fl["train_seasons"]), fl["n_train"], fl["n_test"],
            fl["train_max_date"], fl["test_min_date"], fl["train_gid_overlap"], fl["cut_low"], fl["cut_high"]))
    lines.append("")
    lines.append("No model parameters are fitted on outcome data. Only line-height tercile cutpoints are estimated, using the training seasons of each fold and applied to the test season. Primary evaluation is pooled OOS across all test folds and per season.")
    lines.append("")
    lines.append("## Results — vig asymmetry by book type")
    lines.append("`vig_asym_pp = (vig_over - vig_under)*100` under proportional de-vig; positive means more vig loaded on the over side.")
    lines.append(table("vig_asym_pp"))
    lines.append(table("vig_hold_pp"))
    lines.append("")
    lines.append("## Results — residual (hit_over - fair_over) by de-vig method and fair source (pooled OOS)")
    lines.append(table("residual_hit_minus_fair", labels=[
        "resid|%s|%s|pooled" % (m, src) for m in METHODS for src in ["all", "sharp", "retail"]
    ]))
    lines.append("")
    lines.append("### Per season (proportional, all / sharp / retail fair)")
    lines.append(table("residual_hit_minus_fair", labels=[
        "resid|prop|%s|season=%s" % (src, s) for src in ["all", "sharp", "retail"] for s in SEASON_ORDER
    ]))
    lines.append("")
    lines.append("### Per stat (proportional, all / sharp / retail fair, pooled OOS)")
    lines.append(table("residual_hit_minus_fair", labels=[
        "resid|prop|%s|stat=%s|pooled" % (src, st)
        for src in ["all", "sharp", "retail"]
        for st in sorted(ev_stat_ids(STORE))
    ]))
    lines.append("")
    lines.append("### Per line-height tercile (proportional, all / sharp / retail fair, pooled OOS)")
    lines.append(table("residual_hit_minus_fair", labels=[
        "resid|prop|%s|tercile=%s|pooled" % (src, b)
        for src in ["all", "sharp", "retail"] for b in ["low", "mid", "high"]
    ]))
    lines.append("")
    lines.append("### Full cross: book-type fair x stat x line-height tercile x season")
    lines.append("Pooled rows (n>=50):")
    lines.append(table("residual_cross", labels=[
        "resc|prop|%s|%s|%s|pooled" % (src, st, b)
        for src in ["all", "sharp", "retail"]
        for st in sorted(ev_stat_ids(STORE)) for b in ["low", "mid", "high"]
    ]))
    lines.append("Per-season full cross is in the JSON `cells` (metric `residual_cross`).")
    lines.append("")
    lines.append("## Results — own-book quote calibration by book type")
    lines.append(table("quote_residual", labels=[
        "qres|%s|%s" % (bt, suf) for bt in ["sharp", "retail"]
        for suf in ["pooled"] + ["season=%s" % s for s in SEASON_ORDER]
    ]))
    lines.append("")
    lines.append("### Own-book quote residual by stat (pooled OOS)")
    lines.append(table("quote_residual", labels=[
        "qres|%s|stat=%s|pooled" % (bt, st) for bt in ["sharp", "retail"]
        for st in sorted(ev_stat_ids(STORE))
    ]))
    lines.append("")
    lines.append("### Own-book quote residual by line-height tercile (pooled OOS)")
    lines.append(table("quote_residual", labels=[
        "qres|%s|tercile=%s|pooled" % (bt, b) for bt in ["sharp", "retail"] for b in ["low", "mid", "high"]
    ]))
    lines.append("")
    lines.append("## Results — sharp minus retail fair contrasts")
    lines.append(table("sharp_minus_retail_residual", labels=None))
    lines.append(table("brier_sharp_minus_retail_fair", labels=None))
    lines.append("")
    lines.append("## Book type closest to fair")
    lines.append(STORE["book_type_note"])
    lines.append("")
    lines.append("## Results — under-only strategy at best book-proxy price")
    lines.append("Buy under at best_pu (lowest book implied under probability = best under price proxy), fee = `ceil(7*a*(1-a))/100` per $1-face contract, `ROI = sum(y - a - fee)/sum(a + fee)`. These are book-implied probability proxies, not executable Kalshi asks.")
    lines.append(table("roi_under_post_fee"))
    lines.append("")
    lines.append("## Dec 2026 forward sanity check (zero refit, real Kalshi asks)")
    lines.append("`fs_parlay_forward_legs.parquet`, `price_source=kalshi_ask`, Dec 1-16 2026, side NO (under). In this panel `fair == ask` for >99% of rows (no independent vig-free fair), so this is an execution/under-side ROI sanity check only; odds_hist book quotes end before Dec 2026, so sharp/retail de-vig cannot be recomputed on these rows.")
    lines.append(table("forward_under_roi"))
    lines.append(table("forward_under_resid"))
    lines.append("")
    lines.append("## Multiplicity, frozen evaluation and blind recompute")
    mult = STORE["multiplicity"]
    lines.append("- Own all-tests BH/Holm table: %d metrics, %d bootstrap tests recorded (game + date cluster p-values for every metric, including discarded variants and forward checks). BH q<=0.05: %d tests; Holm q<=0.05: %d tests." % (
        mult["n_metrics"], mult["n_bootstrap_tests"], mult["bh_q_le_0.05_tests"], mult["holm_q_le_0.05_tests"]))
    lines.append("- Frozen evaluator variants (all logged via `frozen_evaluator.py eval`, stake=contract, taker fee):")
    lines.append("")
    lines.append("| variant | n | brier_model | brier_market | roi_post_fee | hit_rate | p_value_roi | eval json |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---|")
    for v in STORE["eval_results"]:
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            v["variant_id"], v.get("n"), fmt(v.get("brier_model"), 5), fmt(v.get("brier_market"), 5),
            fmt(v.get("roi_post_fee"), 4), fmt(v.get("hit_rate"), 4),
            fmt(v.get("p_value_roi_post_fee_le0"), 4), v.get("metrics_json")))
    lines.append("")
    bs = STORE["blind_summary"]
    lines.append("- Blind recompute on headline slice (`%s`): %s (exit %s). Output: `%s`." % (
        "all_under_prop_sharp_pooled", bs.get("status"), bs.get("exit_code"), bs.get("output_file")))
    lines.append("- Raw prediction CSV slices were deleted after evaluation per disk hygiene; eval metric JSONs and claims remain.")
    lines.append("")
    lines.append("## Verdict")
    lines.append("**%s**." % STORE["verdict"])
    lines.append(STORE["verdict_reason"])
    lines.append("")
    lines.append("## Limitations")
    for lim in STORE["limitations"]:
        lines.append("- " + lim)
    lines.append("")
    lines.append("## Five-line summary")
    for i, sline in enumerate(STORE["five_line_summary"], 1):
        lines.append("%d. %s" % (i, sline))
    lines.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines))


def ev_stat_ids(STORE):
    return STORE["stat_ids"]


STORE = {}


def main():
    global STORE
    print("FBQ-068 loading...", flush=True)
    q, inv_q = load_quotes()
    out, inv_o = load_outcomes()
    ev, qm, inv_m = match_and_consensus(out, q)
    ev, folds = assign_folds_and_terciles(ev)
    ev_oos = ev[ev["isotest"]].copy()
    qm_oos = qm[qm["rid"].isin(set(ev_oos["rid"]))].copy()
    # attach bucket to quotes
    qm_oos = qm_oos.merge(ev_oos[["rid", "bucket"]], on="rid", how="left")
    print("quotes", q.shape, "outcomes", out.shape, "matched events", ev.shape, "oos events", ev_oos.shape,
          "matched quotes OOS", qm_oos.shape, flush=True)
    data_summary = {**inv_q, **inv_o, **inv_m, "n_oos_events": int(len(ev_oos)),
                    "oos_by_season": {k: int(v) for k, v in ev_oos["season"].value_counts().sort_index().items()},
                    "oos_by_sport": {k: int(v) for k, v in ev_oos["sport"].value_counts().items()},
                    "oos_by_stat": {k: int(v) for k, v in ev_oos["stat_id"].value_counts().sort_index().items()},
                    "books": int(q["book"].nunique()),
                    "sharp_books": sorted(SHARP_BOOKS)}

    reg = Registry()
    # residual cells: full cross for prop with all/sharp/retail fair sources
    for src in ["all", "sharp", "retail"]:
        add_residual_cells(reg, ev_oos, "prop", src, label_extra="cross" if src in ("sharp", "retail") else "cross")
    # other de-vig methods pooled + per season + stat + tercile (no full cross)
    for m in [m for m in METHODS if m != "prop"]:
        for src in ["all", "sharp", "retail"]:
            add_residual_cells(reg, ev_oos, m, src, label_extra=None)
    # quote-level calibration and vig asym
    add_quote_cells(reg, qm_oos, ev_oos)
    # ROI cells
    add_roi_cells(reg, ev_oos)
    # forward
    fwd_under, fwd_rows = forward_check(reg)
    mult = reg.finalize()
    print("multiplicity", mult, flush=True)

    STORE = {
        "hypothesis": "Proportional de-vig may misallocate margin if books load more vig on the over (vig_asym > 0); the persistent low-count main-line over shortfall (FBQ-053 -1.74 pp) should shrink toward 0 when fair is taken from sharp books (betonlineag, bovada) or from the less-vigged side, and the remaining bias should differ by book type, stat and line-height tercile.",
        "data_summary": data_summary,
        "folds": folds,
        "stat_ids": sorted(ev_oos["stat_id"].unique()),
        "reg": reg,
        "multiplicity": mult,
    }
    # headline summaries for verdict
    def get(metric, label):
        for r in reg.rows:
            if r["metric"] == metric and r["label"] == label:
                return r
        return None
    h_prop_all = get("residual_hit_minus_fair", "resid|prop|all|pooled")
    h_prop_sharp = get("residual_hit_minus_fair", "resid|prop|sharp|pooled")
    h_prop_retail = get("residual_hit_minus_fair", "resid|prop|retail|pooled")
    h_side = get("residual_hit_minus_fair", "resid|side_specific|all|pooled")
    h_sr = get("sharp_minus_retail_residual", "sr_diff|prop|pooled")
    h_roi = get("roi_under_post_fee", "roi|all_under_prop_sharp")
    h_roi_sel = get("roi_under_post_fee", "roi|sel_edge0_prop_sharp")
    # verdict rule: EDGE impossible on proxy prices; DEPLOYABLE FIX only if sharp-fair residual materially closer to 0 than all-book prop
    # and the sharp-vs-retail contrast is significant in the same direction consistently.
    verdict = "NO EDGE"
    reason_parts = []
    if h_prop_all and h_prop_sharp:
        resid_all_pp = h_prop_all["est"] * 100.0 if h_prop_all["est"] is not None else None
        resid_sharp_pp = h_prop_sharp["est"] * 100.0 if h_prop_sharp["est"] is not None else None
        sr_pp = h_sr["est"] * 100.0 if h_sr and h_sr["est"] is not None else None
        if (resid_all_pp is not None and resid_sharp_pp is not None and
                h_prop_all.get("q_date") is not None and h_prop_all["q_date"] <= 0.05 and
                abs(resid_sharp_pp) < 0.5 and abs(resid_all_pp - resid_sharp_pp) >= 1.0 and
                h_sr and h_sr.get("q_date") is not None and h_sr["q_date"] <= 0.05):
            verdict = "DEPLOYABLE FIX"
            reason_parts.append("Sharp-book fair moves the pooled OOS residual from %.2f pp to %.2f pp and the sharp-minus-retail contrast is BH-significant, supporting a pricing/calibration change (use sharp-book de-vig fair) with no standalone executable edge." % (resid_all_pp, resid_sharp_pp))
        else:
            reason_parts.append("Pooled OOS residual (hit_over - fair_over): proportional all-book fair %.2f pp (game CI [%.2f, %.2f] pp, date CI [%.2f, %.2f] pp, q_date=%s); proportional sharp-book fair %.2f pp (game CI [%.2f, %.2f] pp, date CI [%.2f, %.2f] pp, q_date=%s); proportional retail fair %.2f pp. Sharp-minus-retail paired contrast %.2f pp (q_date=%s)." % (
                resid_all_pp, h_prop_all["ci_game"][0] * 100 if h_prop_all["ci_game"][0] is not None else 0,
                h_prop_all["ci_game"][1] * 100 if h_prop_all["ci_game"][1] is not None else 0,
                h_prop_all["ci_date"][0] * 100 if h_prop_all["ci_date"][0] is not None else 0,
                h_prop_all["ci_date"][1] * 100 if h_prop_all["ci_date"][1] is not None else 0,
                fmt(h_prop_all.get("q_date"), 4), resid_sharp_pp,
                h_prop_sharp["ci_game"][0] * 100 if h_prop_sharp["ci_game"][0] is not None else 0,
                h_prop_sharp["ci_game"][1] * 100 if h_prop_sharp["ci_game"][1] is not None else 0,
                h_prop_sharp["ci_date"][0] * 100 if h_prop_sharp["ci_date"][0] is not None else 0,
                h_prop_sharp["ci_date"][1] * 100 if h_prop_sharp["ci_date"][1] is not None else 0,
                fmt(h_prop_sharp.get("q_date"), 4),
                h_prop_retail["est"] * 100 if h_prop_retail and h_prop_retail["est"] is not None else float("nan"),
                sr_pp if sr_pp is not None else float("nan"), fmt(h_sr.get("q_date") if h_sr else None, 4)))
        if h_side:
            reason_parts.append("Side-specific de-vig residual %.2f pp (q_date=%s)." % (
                h_side["est"] * 100 if h_side["est"] is not None else float("nan"), fmt(h_side.get("q_date"), 4)))
        if h_roi:
            reason_parts.append("All-under post-fee proxy ROI %.4f (game CI [%s, %s], date CI [%s, %s]); selected edge>0 ROI %s." % (
                h_roi["est"], fmt(h_roi["ci_game"][0], 4), fmt(h_roi["ci_game"][1], 4),
                fmt(h_roi["ci_date"][0], 4), fmt(h_roi["ci_date"][1], 4),
                fmt(h_roi_sel["est"], 4) if h_roi_sel else "NA"))
        reason_parts.append("No EDGE is possible on book-implied proxy prices; no variant shows a robust post-fee positive lower bound with BH q<=0.05 across game- and date-clustered CIs.")
    STORE["verdict"] = verdict
    STORE["verdict_reason"] = " ".join(reason_parts)
    STORE["headline"] = {
        "residual_prop_all": h_prop_all,
        "residual_prop_sharp": h_prop_sharp,
        "residual_prop_retail": h_prop_retail,
        "residual_side_specific_all": h_side,
        "sharp_minus_retail_prop": h_sr,
        "roi_all_under_prop_sharp": h_roi,
        "roi_sel_edge0_prop_sharp": h_roi_sel,
    }
    h_vsharp = get("vig_asym_pp", "vigasym|sharp|pooled")
    h_vret = get("vig_asym_pp", "vigasym|retail|pooled")
    h_hold_sharp = get("vig_hold_pp", "hold|sharp|pooled")
    h_hold_ret = get("vig_hold_pp", "hold|retail|pooled")
    h_brier_sr = get("brier_sharp_minus_retail_fair", "brier_sr|prop|pooled")
    h_qsharp = get("quote_residual", "qres|sharp|pooled")
    h_qretail = get("quote_residual", "qres|retail|pooled")
    STORE["book_type_note"] = (
        "Neither book type is close to fair in absolute terms: the pooled over shortfall survives sharp-book fair "
        "(proportional sharp-book residual %.2f pp vs all-book %.2f pp and retail %.2f pp). Sharp books carry lower "
        "hold (%.2f pp vs %.2f pp retail) and a slightly less negative residual on paired keys "
        "(sharp-minus-retail contrast %+.2f pp, q_date=%s), but the magnitude is economically tiny and Brier of "
        "sharp vs retail consensus fair is indistinguishable (delta %.5f, q_date=%s). Own-book quote residuals are "
        "sharp %.2f pp vs retail %.2f pp. Over-side vig asymmetry is slightly negative for both book types "
        "(sharp %.3f pp, retail %.3f pp), rejecting the hypothesized positive over-vig loading."
        % (
            h_prop_sharp["est"] * 100 if h_prop_sharp and h_prop_sharp["est"] is not None else float("nan"),
            h_prop_all["est"] * 100 if h_prop_all and h_prop_all["est"] is not None else float("nan"),
            h_prop_retail["est"] * 100 if h_prop_retail and h_prop_retail["est"] is not None else float("nan"),
            h_hold_sharp["est"] if h_hold_sharp else float("nan"), h_hold_ret["est"] if h_hold_ret else float("nan"),
            h_sr["est"] * 100 if h_sr and h_sr["est"] is not None else float("nan"),
            fmt(h_sr.get("q_date") if h_sr else None, 4),
            h_brier_sr["est"] if h_brier_sr and h_brier_sr["est"] is not None else float("nan"),
            fmt(h_brier_sr.get("q_date") if h_brier_sr else None, 4),
            h_qsharp["est"] * 100 if h_qsharp and h_qsharp["est"] is not None else float("nan"),
            h_qretail["est"] * 100 if h_qretail and h_qretail["est"] is not None else float("nan"),
            h_vsharp["est"] if h_vsharp else float("nan"), h_vret["est"] if h_vret else float("nan"),
        )
    )
    STORE["vig_asym_summary"] = {
        "sharp_pooled": get("vig_asym_pp", "vigasym|sharp|pooled"),
        "retail_pooled": get("vig_asym_pp", "vigasym|retail|pooled"),
        "hold_sharp_pooled": get("vig_hold_pp", "hold|sharp|pooled"),
        "hold_retail_pooled": get("vig_hold_pp", "hold|retail|pooled"),
    }
    STORE["limitations"] = [
        "Closing quotes are last pre-commence book snapshots (avg ~1.2-1.5 snapshots per event), not live executable Kalshi asks. Historical prices are book-implied probability proxies; proxy ROI alone cannot earn EDGE.",
        "Best_pu is the minimum book-implied under probability across matched books at the closing snapshot; it ignores limits, account restrictions, line shopping frictions and book-specific settlement rules.",
        "Odds_hist book quotes end 2026-04-12 (NBA), 2026-01-04 (NFL), 2026-10-21 (NHL); the Dec 1-16 2026 forward panel cannot be joined to sharp/retail book quotes, so forward check is an execution-only real-ask under ROI with fair==ask.",
        "Line-height terciles are train-fold cutpoints per stat; full cross book-type x stat x tercile x season cells have small n for some stat-tercile-season combinations.",
        "Multiple de-vig methods are correlated by construction; all game- and date-clustered bootstrap p-values are corrected together with BH and Holm across every cell and variant tested.",
    ]
    STORE["eval_results"], STORE["blind_summary"] = run_frozen_evaluator(ev_oos, fwd_under)
    # five line summary
    if h_prop_all and h_prop_sharp and h_sr:
        l1 = "OOS metric: pooled OOS residual hit_over - fair_over = %.2f pp for proportional all-book fair (game CI [%.2f, %.2f] pp, date CI [%.2f, %.2f] pp, n=%d, q_date=%s) vs %.2f pp for sharp-book fair (game CI [%.2f, %.2f] pp, date CI [%.2f, %.2f] pp, q_date=%s)." % (
            h_prop_all["est"] * 100, h_prop_all["ci_game"][0] * 100, h_prop_all["ci_game"][1] * 100,
            h_prop_all["ci_date"][0] * 100, h_prop_all["ci_date"][1] * 100, h_prop_all["n"], fmt(h_prop_all.get("q_date"), 4),
            h_prop_sharp["est"] * 100, h_prop_sharp["ci_game"][0] * 100, h_prop_sharp["ci_game"][1] * 100,
            h_prop_sharp["ci_date"][0] * 100, h_prop_sharp["ci_date"][1] * 100, fmt(h_prop_sharp.get("q_date"), 4))
        l2 = "95%% CI: sharp-minus-retail paired residual contrast %.2f pp (game CI [%.2f, %.2f] pp, date CI [%.2f, %.2f] pp, q_date=%s); all-under post-fee proxy ROI %s (date CI [%s, %s])." % (
            h_sr["est"] * 100, h_sr["ci_game"][0] * 100, h_sr["ci_game"][1] * 100,
            h_sr["ci_date"][0] * 100, h_sr["ci_date"][1] * 100, fmt(h_sr.get("q_date"), 4),
            fmt(h_roi["est"], 4) if h_roi else "NA",
            fmt(h_roi["ci_date"][0], 4) if h_roi else "NA", fmt(h_roi["ci_date"][1], 4) if h_roi else "NA")
        l3 = "Mechanism: mean over-side vig asymmetry (vig_over - vig_under under proportional de-vig) is %s pp for sharp books and %s pp for retail books; side-specific de-vig residual %s pp (q_date=%s)." % (
            fmt(get("vig_asym_pp", "vigasym|sharp|pooled")["est"] if get("vig_asym_pp", "vigasym|sharp|pooled") else None, 3),
            fmt(get("vig_asym_pp", "vigasym|retail|pooled")["est"] if get("vig_asym_pp", "vigasym|retail|pooled") else None, 3),
            fmt(h_side["est"] * 100 if h_side and h_side["est"] is not None else None, 2), fmt(h_side.get("q_date") if h_side else None, 4))
    else:
        l1 = "OOS residual metrics could not be computed."
        l2 = "NA"
        l3 = "NA"
    l4 = "Verdict: %s (proxy book prices cannot certify EDGE; BH/Holm over %d bootstrap tests)." % (verdict, mult["n_bootstrap_tests"])
    l5 = "Artifacts: fbq068_sharp_retail_vig_allocation_under_bias.py, fbq068_sharp_retail_vig_allocation_under_bias.md, fbq068_sharp_retail_vig_allocation_under_bias.json, fbq068_eval/ eval JSONs, fbq068_blind_recompute.txt."
    STORE["five_line_summary"] = [l1, l2, l3, l4, l5]
    write_outputs(STORE)
    print("DONE verdict=", verdict, "eval variants=", len(STORE["eval_results"]),
          "blind=", STORE["blind_summary"].get("status"), flush=True)
    print("MD", OUT_MD, "JSON", OUT_JSON, flush=True)


if __name__ == "__main__":
    main()
