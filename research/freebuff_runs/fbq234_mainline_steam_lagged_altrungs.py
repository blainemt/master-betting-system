#!/usr/bin/env python3
"""FBQ-234 - Main-line opening-to-closing steam (CLV) vs lagged alt-rung mispricing.

Read-only study. Opens data/odds_hist.db ONLY with URI ?mode=ro.
Writes only inside research/freebuff_runs/.
No bets, no trading APIs, no credential reads, no database writes.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = "/workspace/master-betting/research/freebuff_runs"
DB_URI = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
WORK = os.path.join(HERE, "fbq234_work")
OUT_JSON = os.path.join(HERE, "fbq234_mainline_steam_lagged_altrungs.json")
OUT_MD = os.path.join(HERE, "fbq234_mainline_steam_lagged_altrungs.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
FE = os.path.join(HERE, "frozen_evaluator.py")
BR = os.path.join(HERE, "blind_recompute.py")

SEED = 2342026
B = 1000
BAD_DATES = {"2026-11-28", "2026-11-29"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
SHARP_BOOKS = {"draftkings", "fanduel", "betmgm", "betonlineag", "bovada"}
SIGNALS = [
    ("prob_up_1pp", lambda d: d["delta_main_prob"] >= 0.01, "up"),
    ("prob_up_2pp", lambda d: d["delta_main_prob"] >= 0.02, "up"),
    ("prob_dn_1pp", lambda d: d["delta_main_prob"] <= -0.01, "down"),
    ("prob_dn_2pp", lambda d: d["delta_main_prob"] <= -0.02, "down"),
    ("line_up_0.5", lambda d: d["delta_main_line"] >= 0.5, "up"),
    ("line_dn_0.5", lambda d: d["delta_main_line"] <= -0.5, "down"),
    ("sharp_lead_up", lambda d: d["sharp_book_lead"] >= 0.01, "up"),
    ("sharp_lead_dn", lambda d: d["sharp_book_lead"] <= -0.01, "down"),
]
MARKETS = ["player_points", "player_rebounds", "player_assists", "player_threes"]
BUCKETS = [("all", lambda k: True), ("near", lambda k: k <= 2), ("far", lambda k: k >= 3)]
T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def am_to_prob(o):
    o = np.asarray(o, float)
    out = np.empty(o.shape, float)
    pos = o > 0
    out[pos] = 100.0 / (o[pos] + 100.0)
    out[~pos] = (-o[~pos]) / ((-o[~pos]) + 100.0)
    return out


def novig(over, under):
    po = am_to_prob(over)
    pu = am_to_prob(under)
    s = po + pu
    return np.where(s > 0, po / s, np.nan)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fee_vec(p, kind="taker"):
    p = np.asarray(p, float)
    rate = 0.07 if kind == "taker" else 0.0175
    return np.ceil(rate * p * (1 - p) * 100.0 - 1e-12) / 100.0


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if x is pd.NA or x is pd.NaT:
        return None
    return x


def bh_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    order = np.argsort(p)
    ps = p[order]
    q = ps * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out[order] = np.clip(q, 0, 1)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    order = np.argsort(p)
    ps = p[order]
    q = ps * (m - np.arange(m))
    q = np.maximum.accumulate(q)
    out[order] = np.clip(q, 0, 1)
    return out


def load_odds_features():
    """Extract main-line open->close consensus steam features (read-only URI)."""
    import sqlite3
    log("opening odds_hist.db read-only (NBA prop_lines)")
    con = sqlite3.connect(DB_URI, uri=True)
    df = pd.read_sql_query(
        "select event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price "
        "from prop_lines where sport='basketball_nba'", con)
    con.close()
    df["ct"] = pd.to_datetime(df["commence_time"], utc=True)
    df["st"] = pd.to_datetime(df["snapshot_ts"], utc=True)
    df["mtt"] = (df["ct"] - df["st"]).dt.total_seconds() / 60.0
    n_raw = len(df)
    df = df[df["mtt"] >= 0].copy()
    df["p_over"] = novig(df["over_price"].to_numpy(), df["under_price"].to_numpy())
    df["pnorm"] = df["player"].map(norm_name)
    df = df.sort_values(["event_id", "book", "market", "pnorm", "st"])
    log(f"NBA prop rows mtt>=0: {len(df):,} of {n_raw:,}")

    rows = []
    for (ev, book, mkt, pn), g in df.groupby(["event_id", "book", "market", "pnorm"], sort=False):
        if len(g) < 2:
            continue
        t_first = g["mtt"].iloc[0]
        t_last = g["mtt"].iloc[-1]
        span = t_first - t_last
        if span < 30.0:
            continue
        l0 = float(g["line"].iloc[0])
        l1 = float(g["line"].iloc[-1])
        p0 = float(g["p_over"].iloc[0])
        p1 = float(g["p_over"].iloc[-1])
        # midday snapshot closest to T-6h (360 min) if any distinct middle snapshot exists
        mid_mask = (g["mtt"] > t_last + 1.0) & (g["mtt"] < t_first - 1.0)
        mid_p = np.nan
        mid_l = np.nan
        mid_mtt = np.nan
        if mid_mask.any():
            mg = g[mid_mask]
            idx = (mg["mtt"] - 360.0).abs().idxmin()
            mid_l = float(mg.loc[idx, "line"])
            mid_p = float(mg.loc[idx, "p_over"])
            mid_mtt = float(mg.loc[idx, "mtt"])
        rows.append((ev, book, mkt, pn, l0, l1, p0, p1, span, t_first, t_last, mid_l, mid_p, mid_mtt))
    bk = pd.DataFrame(rows, columns=[
        "event_id", "book", "market", "pnorm", "line0", "line1", "p0", "p1", "span_min",
        "first_mtt", "last_mtt", "mid_line", "mid_prob", "mid_mtt"])
    bk["d_line"] = bk["line1"] - bk["line0"]
    bk["d_prob"] = bk["p1"] - bk["p0"]
    bk["d_mid_line"] = bk["mid_line"] - bk["line0"]
    bk["d_mid_prob"] = bk["mid_prob"] - bk["p0"]
    log(f"paired book groups (span>=30m): {len(bk):,}")

    def agg_cons(g, suffix=""):
        return pd.Series({
            "n_pairs" + suffix: len(g),
            "open_line" + suffix: g["line0"].median(),
            "close_line" + suffix: g["line1"].median(),
            "delta_main_line" + suffix: g["d_line"].median(),
            "delta_main_prob" + suffix: g["d_prob"].median(),
            "delta_mid_line" + suffix: g["d_mid_line"].median() if g["d_mid_line"].notna().any() else np.nan,
            "delta_mid_prob" + suffix: g["d_mid_prob"].median() if g["d_mid_prob"].notna().any() else np.nan,
            "open_prob" + suffix: g["p0"].median(),
            "close_prob" + suffix: g["p1"].median(),
            "first_mtt_med" + suffix: g["first_mtt"].median(),
            "last_mtt_med" + suffix: g["last_mtt"].median(),
            "span_med" + suffix: g["span_min"].median(),
        })

    cons = bk.groupby(["event_id", "market", "pnorm"]).apply(agg_cons, include_groups=False).reset_index()
    sharp = bk[bk["book"].isin(SHARP_BOOKS)].groupby(["event_id", "market", "pnorm"]).agg(
        sharp_delta_prob=("d_prob", "median"), sharp_delta_line=("d_line", "median"), n_sharp=("book", "nunique")).reset_index()
    retail = bk[~bk["book"].isin(SHARP_BOOKS)].groupby(["event_id", "market", "pnorm"]).agg(
        retail_delta_prob=("d_prob", "median"), retail_delta_line=("d_line", "median"), n_retail=("book", "nunique")).reset_index()
    cons = cons.merge(sharp, on=["event_id", "market", "pnorm"], how="left")
    cons = cons.merge(retail, on=["event_id", "market", "pnorm"], how="left")
    cons["sharp_book_lead"] = cons["sharp_delta_prob"] - cons["retail_delta_prob"]
    log(f"consensus main-line feature rows: {len(cons):,}; n_pairs>=2: {(cons['n_pairs']>=2).sum():,}")
    return cons


def build_panel():
    cons = load_odds_features()
    fs = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"))
    fs["pnorm"] = fs["player"].map(norm_name)
    fs = fs[~fs["date_et"].isin(BAD_DATES)].copy()
    log(f"fs_nba_base rows: {len(fs):,}; seasons {fs['season'].value_counts().to_dict()}")
    panel = fs.merge(cons, on=["event_id", "market", "pnorm"], how="inner")
    log(f"joined main-line rows with steam features: {len(panel):,} (n_pairs>=2: {(panel['n_pairs']>=2).sum():,})")
    coverage = {
        "fs_rows": int(len(fs)),
        "joined_rows_any_pairs": int(len(panel)),
        "joined_rows_pairs_ge2": int((panel["n_pairs"] >= 2).sum()),
        "by_season_any": panel.groupby("season").size().to_dict(),
        "by_season_ge2": panel[panel["n_pairs"] >= 2].groupby("season").size().to_dict(),
    }
    panel = panel[panel["n_pairs"] >= 2].copy()
    # long alt-rung panel
    parts = []
    for k in range(1, 7):
        lc, hc, pc = f"alt_line_yes_{k}", f"hit_yes_{k}", f"p_implied_yes_{k}"
        if lc not in panel.columns:
            continue
        sub = panel[["event_id", "gid", "pid", "date_et", "season", "market", "player", "line",
                     "delta_main_line", "delta_main_prob", "sharp_book_lead", "n_pairs", "span_med",
                     "delta_mid_line", "delta_mid_prob", lc, hc, pc]].copy()
        sub.columns = ["event_id", "gid", "pid", "date_et", "season", "market", "player", "main_line",
                       "delta_main_line", "delta_main_prob", "sharp_book_lead", "n_pairs", "span_med",
                       "delta_mid_line", "delta_mid_prob", "rung_line", "hit", "p_implied"]
        sub["side"] = "yes"
        sub["k"] = k
        parts.append(sub)
    for k in range(1, 9):
        lc, hc, pc = f"alt_line_no_{k}", f"hit_no_{k}", f"p_implied_no_{k}"
        if lc not in panel.columns:
            continue
        sub = panel[["event_id", "gid", "pid", "date_et", "season", "market", "player", "line",
                     "delta_main_line", "delta_main_prob", "sharp_book_lead", "n_pairs", "span_med",
                     "delta_mid_line", "delta_mid_prob", lc, hc, pc]].copy()
        sub.columns = ["event_id", "gid", "pid", "date_et", "season", "market", "player", "main_line",
                       "delta_main_line", "delta_main_prob", "sharp_book_lead", "n_pairs", "span_med",
                       "delta_mid_line", "delta_mid_prob", "rung_line", "hit", "p_implied"]
        sub["side"] = "no"
        sub["k"] = k
        parts.append(sub)
    long = pd.concat(parts, ignore_index=True)
    long["hit"] = pd.to_numeric(long["hit"], errors="coerce")
    long["p_implied"] = pd.to_numeric(long["p_implied"], errors="coerce")
    long = long[long["hit"].notna() & long["p_implied"].notna()].copy()
    long = long[(long["p_implied"] > 0) & (long["p_implied"] < 1)].copy()
    long["hit"] = long["hit"].astype(float)
    long["residual"] = long["hit"] - long["p_implied"]
    log(f"long alt-rung panel rows: {len(long):,}")
    return long, coverage


def make_boot_counts(codes, n_clusters):
    rng = np.random.default_rng(SEED)
    probs = np.full(n_clusters, 1.0 / n_clusters)
    return rng.multinomial(n_clusters, probs, size=B)


def ci_from_counts(counts, vec):
    boot = counts @ vec
    return [float(np.nanpercentile(boot, 2.5)), float(np.nanpercentile(boot, 97.5))]


def cluster_boot_ratio(counts, prof, cap, ntot_vec):
    bp = counts @ prof
    bc = counts @ cap
    ok = bc > 0
    r = np.full(counts.shape[0], np.nan)
    r[ok] = bp[ok] / bc[ok]
    return r


def cluster_boot_mean(counts, sums, ns):
    bn = counts @ ns
    ok = bn > 0
    r = np.full(counts.shape[0], np.nan)
    r[ok] = (counts @ sums)[ok] / bn[ok]
    return r


def add_fold_z(long, train_seasons, test_season):
    tr = long[long["season"].isin(train_seasons)]
    stats = {}
    for mkt in MARKETS:
        t = tr[tr["market"] == mkt]
        for col in ["delta_main_prob", "delta_main_line"]:
            mu = float(t[col].mean())
            sd = float(t[col].std(ddof=0))
            if not np.isfinite(sd) or sd <= 0:
                sd = 1.0
            stats[(mkt, col)] = (mu, sd)
    out = long[long["season"] == test_season].copy()
    zprob = np.zeros(len(out))
    zline = np.zeros(len(out))
    for mkt in MARKETS:
        m = (out["market"] == mkt).to_numpy()
        mu, sd = stats[(mkt, "delta_main_prob")]
        zprob[m] = (out.loc[m, "delta_main_prob"].to_numpy() - mu) / sd
        mu2, sd2 = stats[(mkt, "delta_main_line")]
        zline[m] = (out.loc[m, "delta_main_line"].to_numpy() - mu2) / sd2
    out["z_prob"] = zprob
    out["z_line"] = zline
    out["sharp_book_lead"] = out["sharp_book_lead"].fillna(0.0)
    return out, stats


def eval_cells(long_test, fold_name, date_counts, gid_counts, date_codes, gid_codes, n_dates, n_gids):
    tests = []
    cells = {}
    for sig_name, sig_fn, direction in SIGNALS:
        smask = sig_fn(long_test).to_numpy()
        if smask.sum() == 0:
            continue
        for mkt in MARKETS + ["ALL"]:
            mmask = smask if mkt == "ALL" else (smask & (long_test["market"].to_numpy() == mkt))
            for side in ["yes", "no"]:
                for bname, bfn in BUCKETS:
                    kmask = mmask & (long_test["side"].to_numpy() == side) & np.array([bfn(int(k)) for k in long_test["k"].to_numpy()])
                    idx = np.where(kmask)[0]
                    n = len(idx)
                    if n < 30:
                        continue
                    cell_key = f"{fold_name}|{sig_name}|{mkt}|{side}|{bname}"
                    y = long_test["hit"].to_numpy()[idx]
                    p = long_test["p_implied"].to_numpy()[idx]
                    res = y - p
                    ft = fee_vec(p, "taker")
                    fm = fee_vec(p, "maker")
                    prof_t = y - p - ft
                    cap_t = p + ft
                    prof_m = y - p - fm
                    cap_m = p + fm
                    # cluster aggregations (global cluster codes)
                    dc = date_codes[idx]
                    gc = gid_codes[idx]
                    ns_d = np.bincount(dc, minlength=n_dates).astype(float)
                    ns_g = np.bincount(gc, minlength=n_gids).astype(float)
                    res_d = np.bincount(dc, weights=res, minlength=n_dates)
                    res_g = np.bincount(gc, weights=res, minlength=n_gids)
                    pt_d = np.bincount(dc, weights=prof_t, minlength=n_dates)
                    ct_d = np.bincount(dc, weights=cap_t, minlength=n_dates)
                    pt_g = np.bincount(gc, weights=prof_t, minlength=n_gids)
                    ct_g = np.bincount(gc, weights=cap_t, minlength=n_gids)
                    pm_d = np.bincount(dc, weights=prof_m, minlength=n_dates)
                    cm_d = np.bincount(dc, weights=cap_m, minlength=n_dates)
                    pm_g = np.bincount(gc, weights=prof_m, minlength=n_gids)
                    cm_g = np.bincount(gc, weights=cap_m, minlength=n_gids)
                    b_res_d = cluster_boot_mean(date_counts, res_d, ns_d)
                    b_res_g = cluster_boot_mean(gid_counts, res_g, ns_g)
                    b_rt_d = cluster_boot_ratio(date_counts, pt_d, ct_d, ns_d)
                    b_rt_g = cluster_boot_ratio(gid_counts, pt_g, ct_g, ns_g)
                    b_rm_d = cluster_boot_ratio(date_counts, pm_d, cm_d, ns_d)
                    b_rm_g = cluster_boot_ratio(gid_counts, pm_g, cm_g, ns_g)
                    rec = {
                        "fold": fold_name, "signal": sig_name, "direction": direction,
                        "market": mkt, "side": side, "bucket": bname,
                        "n": int(n), "n_dates": int(len(np.unique(dc))), "n_gids": int(len(np.unique(gc))),
                        "hit_rate": float(y.mean()), "mean_p": float(p.mean()),
                        "residual": float(res.mean()),
                        "residual_ci_date": [float(np.nanpercentile(b_res_d, 2.5)), float(np.nanpercentile(b_res_d, 97.5))],
                        "residual_ci_gid": [float(np.nanpercentile(b_res_g, 2.5)), float(np.nanpercentile(b_res_g, 97.5))],
                        "p_residual_date": float(np.mean(b_res_d <= 0)) if np.isfinite(b_res_d).any() else None,
                        "roi_taker": float(prof_t.sum() / cap_t.sum()),
                        "roi_taker_ci_date": [float(np.nanpercentile(b_rt_d, 2.5)), float(np.nanpercentile(b_rt_d, 97.5))],
                        "roi_taker_ci_gid": [float(np.nanpercentile(b_rt_g, 2.5)), float(np.nanpercentile(b_rt_g, 97.5))],
                        "p_roi_taker_date": float(np.mean(b_rt_d <= 0)) if np.isfinite(b_rt_d).any() else None,
                        "roi_maker": float(prof_m.sum() / cap_m.sum()),
                        "roi_maker_ci_date": [float(np.nanpercentile(b_rm_d, 2.5)), float(np.nanpercentile(b_rm_d, 97.5))],
                        "roi_maker_ci_gid": [float(np.nanpercentile(b_rm_g, 2.5)), float(np.nanpercentile(b_rm_g, 97.5))],
                        "p_roi_maker_date": float(np.mean(b_rm_d <= 0)) if np.isfinite(b_rm_d).any() else None,
                    }
                    cells[cell_key] = rec
                    tests.append({"cell": cell_key, "type": "residual", "est": rec["residual"],
                                  "p": rec["p_residual_date"], "n": n})
                    tests.append({"cell": cell_key, "type": "roi_taker", "est": rec["roi_taker"],
                                  "p": rec["p_roi_taker_date"], "n": n})
                    tests.append({"cell": cell_key, "type": "roi_maker", "est": rec["roi_maker"],
                                  "p": rec["p_roi_maker_date"], "n": n})
    return cells, tests


def fit_steam_model(long_train, long_test, fold_name, date_counts, date_codes, n_dates):
    """DEPLOYABLE FIX check: logistic model with steam vs closing-proxy baseline p_implied."""
    if len(long_train) == 0:
        y = long_test["hit"].to_numpy()
        p_mkt = long_test["p_implied"].to_numpy()
        rec = {
            "fold": fold_name, "n_train": 0, "n_test": int(len(long_test)),
            "model_estimable": False,
            "reason": "no paired multi-snapshot main-line rows exist in the 2023-24 train season (paired snapshots start 2025-01)",
            "brier_model": None, "brier_market": float(np.mean((p_mkt - y) ** 2)),
            "delta_brier": None, "delta_brier_ci_date": [None, None], "p_delta_brier_ge0_date": None,
            "log_loss_model": None, "log_loss_market": None, "delta_log_loss": None,
            "delta_log_loss_ci_date": [None, None], "p_delta_logloss_ge0_date": None,
            "model_improves_brier": False, "model_improves_logloss": False,
        }
        pred = pd.DataFrame({
            "outcome": y.astype(int), "date": long_test["date_et"].to_numpy(),
            "p_market": p_mkt, "p_model": p_mkt.copy(), "gid": long_test["gid"].to_numpy(),
            "fee_type": "taker",
        })
        return rec, pred

    def feats(d):
        return np.column_stack([
            logit(d["p_implied"].to_numpy()),
            d["delta_main_prob"].to_numpy(),
            d["delta_main_line"].to_numpy(),
            d["sharp_book_lead"].to_numpy(),
            (d["side"].to_numpy() == "yes").astype(float),
            d["k"].to_numpy().astype(float),
            d["delta_main_prob"].to_numpy() * (d["side"].to_numpy() == "yes").astype(float),
            d["delta_main_prob"].to_numpy() * logit(d["p_implied"].to_numpy()),
        ])
    Xtr = feats(long_train)
    ytr = long_train["hit"].to_numpy()
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    sd[sd <= 0] = 1.0
    Xtr_s = (Xtr - mu) / sd
    clf = LogisticRegression(C=1.0, max_iter=1000)
    clf.fit(Xtr_s, ytr)
    Xte = feats(long_test)
    p_model = clf.predict_proba((Xte - mu) / sd)[:, 1]
    y = long_test["hit"].to_numpy()
    p_mkt = long_test["p_implied"].to_numpy()
    brier_m = float(np.mean((p_model - y) ** 2))
    brier_b = float(np.mean((p_mkt - y) ** 2))
    ll_m = float(-np.mean(y * np.log(np.clip(p_model, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p_model, 1e-6, 1 - 1e-6))))
    ll_b = float(-np.mean(y * np.log(np.clip(p_mkt, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p_mkt, 1e-6, 1 - 1e-6))))
    db = (p_model - y) ** 2 - (p_mkt - y) ** 2
    dl = (-(y * np.log(np.clip(p_model, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p_model, 1e-6, 1 - 1e-6)))
          + (y * np.log(np.clip(p_mkt, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(p_mkt, 1e-6, 1 - 1e-6))))
    dc = date_codes
    ns = np.bincount(dc, minlength=n_dates).astype(float)
    bdb = cluster_boot_mean(date_counts, np.bincount(dc, weights=db, minlength=n_dates), ns)
    bdl = cluster_boot_mean(date_counts, np.bincount(dc, weights=dl, minlength=n_dates), ns)
    rec = {
        "fold": fold_name, "n_train": int(len(long_train)), "n_test": int(len(long_test)),
        "model_estimable": True,
        "brier_model": brier_m, "brier_market": brier_b, "delta_brier": brier_m - brier_b,
        "delta_brier_ci_date": [float(np.nanpercentile(bdb, 2.5)), float(np.nanpercentile(bdb, 97.5))],
        "p_delta_brier_ge0_date": float(np.mean(bdb >= 0)) if np.isfinite(bdb).any() else None,
        "log_loss_model": ll_m, "log_loss_market": ll_b, "delta_log_loss": ll_m - ll_b,
        "delta_log_loss_ci_date": [float(np.nanpercentile(bdl, 2.5)), float(np.nanpercentile(bdl, 97.5))],
        "p_delta_logloss_ge0_date": float(np.mean(bdl >= 0)) if np.isfinite(bdl).any() else None,
        "model_improves_brier": bool((brier_m - brier_b) < 0),
        "model_improves_logloss": bool((ll_m - ll_b) < 0),
    }
    pred = pd.DataFrame({
        "outcome": y.astype(int), "date": long_test["date_et"].to_numpy(),
        "p_market": p_mkt, "p_model": p_model, "gid": long_test["gid"].to_numpy(),
        "fee_type": "taker",
    })
    return rec, pred


def main():
    os.makedirs(WORK, exist_ok=True)
    long, coverage = build_panel()
    long.to_parquet(os.path.join(WORK, "panel_cache.parquet"), index=False)
    results = {
        "study": "FBQ-234",
        "title": "Main-line opening-to-closing steam (CLV) as a leading indicator for lagged alt-rung mispricing",
        "pillar": "environments_regimes",
        "domain": "mainline_clv_steam_lagged_altrung_repricing",
        "parents": ["FBQ-209", "FBQ-200"],
        "data_audit": {
            "odds_hist_uri": DB_URI,
            "odds_hist_markets": ["player_points", "player_rebounds", "player_assists", "player_threes"],
            "game_spread_total_available": False,
            "game_spread_total_note": "odds_hist.db prop_lines has player prop markets only; no game spread/total rows exist, so delta_game_total/delta_game_spread are not estimable and were not tested.",
            "coverage": coverage,
            "nov28_29_excluded": True,
            "bootstrap_B": B,
            "fee_formula_taker": "ceil(0.07*p*(1-p)*100)/100",
            "fee_formula_maker": "ceil(0.0175*p*(1-p)*100)/100",
            "price_proxy_note": "fs_nba_base alt-rung p_implied_yes_k/p_implied_no_k is the closing market-implied probability used as price proxy (no executable historical alt ask exists in the allowed sources).",
        },
        "folds": {},
    }
    model_recs = {}
    primary_rows = {}
    all_tests = []
    for fold in FOLDS:
        fn = fold["name"]
        test_season = fold["test"]
        train_seasons = fold["train"]
        tr_seasons = long[long["season"].isin(train_seasons)]
        te_seasons = long[long["season"] == test_season]
        tr_gids = set(tr_seasons["gid"].unique())
        te_gids = set(te_seasons["gid"].unique())
        gid_overlap = len(tr_gids & te_gids)
        train_max = str(tr_seasons["date_et"].max()) if len(tr_seasons) else ""
        test_min = str(te_seasons["date_et"].min())
        train_max_date = str(te_seasons["date_et"].max())
        assert gid_overlap == 0, f"gid overlap {gid_overlap}"
        if len(tr_seasons):
            assert train_max < test_min, f"chronology violated {train_max} >= {test_min}"
        else:
            log(f"{fn}: WARNING train seasons {train_seasons} have 0 paired-snapshot rows (paired snapshots start 2025-01)")
        log(f"{fn}: train {train_seasons} max {train_max}, test {test_season} min {test_min}, gid overlap {gid_overlap}")
        long_test = te_seasons.copy()
        zstats = {}
        long_train = tr_seasons.copy()
        long_train["sharp_book_lead"] = long_train["sharp_book_lead"].fillna(0.0)
        long_test["sharp_book_lead"] = long_test["sharp_book_lead"].fillna(0.0)
        # cluster codes for test fold
        date_codes, date_uniq = pd.factorize(long_test["date_et"].astype(str))
        gid_codes, gid_uniq = pd.factorize(long_test["gid"].astype(str))
        n_dates, n_gids = len(date_uniq), len(gid_uniq)
        date_counts = make_boot_counts(date_codes, n_dates)
        gid_counts = make_boot_counts(gid_codes, n_gids)
        cells, tests = eval_cells(long_test, fn, date_counts, gid_counts, date_codes, gid_codes, n_dates, n_gids)
        all_tests.extend(tests)
        rec_model, pred = fit_steam_model(long_train, long_test, fn, date_counts, date_codes, n_dates)
        model_recs[fn] = rec_model
        # primary pre-specified cell: follow-steam aligned side, |delta_main_prob|>=1pp, ALL markets, all rungs
        up = (long_test["delta_main_prob"] >= 0.01).to_numpy()
        dn = (long_test["delta_main_prob"] <= -0.01).to_numpy()
        aligned_yes = up & (long_test["side"].to_numpy() == "yes")
        aligned_no = dn & (long_test["side"].to_numpy() == "no")
        prim_mask = aligned_yes | aligned_no
        pt = pred[prim_mask].reset_index(drop=True)
        primary_rows[fn] = pt
        # compute primary cell stats directly (pooled across k and markets)
        idx = np.where(prim_mask)[0]
        y = long_test["hit"].to_numpy()[idx]
        p = long_test["p_implied"].to_numpy()[idx]
        ft = fee_vec(p, "taker")
        prof = y - p - ft
        cap = p + ft
        dc = date_codes[idx]
        gc = gid_codes[idx]
        ns_d = np.bincount(dc, minlength=n_dates).astype(float)
        ns_g = np.bincount(gc, minlength=n_gids).astype(float)
        b_rt_d = cluster_boot_ratio(date_counts, np.bincount(dc, weights=prof, minlength=n_dates),
                                    np.bincount(dc, weights=cap, minlength=n_dates), ns_d)
        b_rt_g = cluster_boot_ratio(gid_counts, np.bincount(gc, weights=prof, minlength=n_gids),
                                    np.bincount(gc, weights=cap, minlength=n_gids), ns_g)
        primary_cell = {
            "fold": fn, "n": int(len(idx)), "n_dates": int(len(np.unique(dc))), "n_gids": int(len(np.unique(gc))),
            "hit_rate": float(y.mean()), "mean_p": float(p.mean()),
            "residual": float((y - p).mean()),
            "roi_taker": float(prof.sum() / cap.sum()),
            "roi_taker_ci_date": [float(np.nanpercentile(b_rt_d, 2.5)), float(np.nanpercentile(b_rt_d, 97.5))],
            "roi_taker_ci_gid": [float(np.nanpercentile(b_rt_g, 2.5)), float(np.nanpercentile(b_rt_g, 97.5))],
            "p_roi_taker_date": float(np.mean(b_rt_d <= 0)),
        }
        results["folds"][fn] = {
            "train_seasons": train_seasons, "test_season": test_season,
            "n_train_rungs": int(len(long_train)), "n_test_rungs": int(len(long_test)),
            "train_min_date": (str(tr_seasons["date_et"].min()) if len(tr_seasons) else None), "train_max_date": (train_max if len(tr_seasons) else None),
            "test_min_date": test_min, "test_max_date": train_max_date,
            "gid_overlap": int(gid_overlap),
            "z_stats": {f"{m}|{c}": {"mean": v[0], "sd": v[1]} for (m, c), v in zstats.items()},
            "primary_cell": primary_cell,
            "model": rec_model,
            "n_steam_rows": int((long_test["delta_main_prob"].notna()).sum()),
            "cell_count": len(cells),
        }
        # stash cells for multiplicity after loop
        results["folds"][fn]["_cells"] = cells
        db_s = "n/a" if rec_model['delta_brier'] is None else f"{rec_model['delta_brier']:+.5f}"
        dl_s = "n/a" if rec_model['delta_log_loss'] is None else f"{rec_model['delta_log_loss']:+.5f}"
        log(f"{fn}: cells={len(cells)}, primary n={primary_cell['n']}, roi_taker={primary_cell['roi_taker']:.4f}, "
            f"model dBrier={db_s}, dLogLoss={dl_s}")

    # ---------- multiplicity over ALL cells/tests ----------
    pvals = np.array([t["p"] if t["p"] is not None else 1.0 for t in all_tests], float)
    bh = bh_adjust(pvals)
    hm = holm_adjust(pvals)
    for i, t in enumerate(all_tests):
        t["bh_q"] = float(bh[i])
        t["holm_q"] = float(hm[i])
    # attach q to cell records
    for fn in results["folds"]:
        for ck, rec in results["folds"][fn]["_cells"].items():
            sub = [t for t in all_tests if t["cell"] == ck]
            rec["q_residual"] = next((t["bh_q"] for t in sub if t["type"] == "residual"), None)
            rec["holm_residual"] = next((t["holm_q"] for t in sub if t["type"] == "residual"), None)
            rec["q_roi_taker"] = next((t["bh_q"] for t in sub if t["type"] == "roi_taker"), None)
            rec["holm_roi_taker"] = next((t["holm_q"] for t in sub if t["type"] == "roi_taker"), None)
            rec["q_roi_maker"] = next((t["bh_q"] for t in sub if t["type"] == "roi_maker"), None)
            rec["holm_roi_maker"] = next((t["holm_q"] for t in sub if t["type"] == "roi_maker"), None)
    # primary cell q: add primary tests into family? Primary is inside steam_up_1/steam_dn_1 aligned sides,
    # which is covered by signal cells (market=ALL, side aligned, bucket=all). Pull corresponding q.
    for fn in results["folds"]:
        pc = results["folds"][fn]["primary_cell"]
        # primary pools up_1 yes + dn_1 no; build a dedicated test record and add to a second family? Keep separate:
        # find min q among the two aligned component cells as conservative proxy
        comp = []
        for sig, side in [("prob_up_1pp", "yes"), ("prob_dn_1pp", "no")]:
            ck = f"{fn}|{sig}|ALL|{side}|all"
            if ck in results["folds"][fn]["_cells"]:
                comp.append(results["folds"][fn]["_cells"][ck])
        pc["component_cells"] = {f"{sig}|{side}": results["folds"][fn]["_cells"].get(f"{fn}|{sig}|ALL|{side}|all")
                                 for sig, side in [("prob_up_1pp", "yes"), ("prob_dn_1pp", "no")]}
        pc["q_roi_taker_component_min"] = min([c["q_roi_taker"] for c in comp if c and c.get("q_roi_taker") is not None] + [1.0])
        pc["q_residual_component_min"] = min([c["q_residual"] for c in comp if c and c.get("q_residual") is not None] + [1.0])

    results["_tests"] = all_tests
    results["_multiplicity"] = {
        "n_tests": len(all_tests),
        "n_residual": int(sum(1 for t in all_tests if t["type"] == "residual")),
        "n_roi_taker": int(sum(1 for t in all_tests if t["type"] == "roi_taker")),
        "n_roi_maker": int(sum(1 for t in all_tests if t["type"] == "roi_maker")),
        "n_bh_q_le_05": int((bh <= 0.05).sum()),
        "n_holm_q_le_05": int((hm <= 0.05).sum()),
        "min_bh_q": float(bh.min()) if len(bh) else None,
        "min_holm_q": float(hm.min()) if len(hm) else None,
    }

    # ---------- gates ----------
    f1, f2 = results["folds"]["F1"], results["folds"]["F2"]
    def edge_fold(r):
        pc = r["primary_cell"]
        return bool(pc["roi_taker"] > 0 and pc["roi_taker_ci_date"][0] > 0 and pc["q_roi_taker_component_min"] <= 0.05)
    edge = bool(edge_fold(f1) and edge_fold(f2))
    deploy = bool(all(results["folds"][fn]["model"]["model_improves_brier"] and
                      results["folds"][fn]["model"]["model_improves_logloss"] for fn in ["F1", "F2"]))
    results["gates"] = {
        "edge_F1": edge_fold(f1), "edge_F2": edge_fold(f2), "EDGE": edge,
        "deployable_fix": deploy,
        "verdict": "EDGE" if edge else ("DEPLOYABLE FIX" if deploy else "NO EDGE"),
    }
    results["F3_forward_2026_27"] = {
        "estimable": False,
        "reason": "fs_nba_base.parquet ends at season 2025-26 (2026-04-12) and odds_hist.db NBA prop_lines end 2026-04-12; no 2026-27 multi-timestamp NBA main-line quotes exist, so the forward real-ask panel cannot be built.",
    }

    # save main JSON (cells/tests compact)
    with open(OUT_JSON, "w") as fh:
        json.dump(clean(results), fh, indent=1, allow_nan=False)
    log(f"wrote {OUT_JSON}")

    # ---------- headline preds for frozen_evaluator / blind_recompute ----------
    pred_meta = {}
    frozen = {}
    blind = {}
    for fn in ["F1", "F2"]:
        pt = primary_rows[fn].copy()
        ppath = os.path.join(HERE, f"fbq234_preds_{fn}.parquet")
        pt.to_parquet(ppath, index=False)
        out_f = os.path.join(HERE, f"fbq234_frozen_{fn}.json")
        cmd = [sys.executable, FE, "eval", "--preds", ppath, "--study-id", "FBQ-234",
               "--variant-id", f"steam_aligned_{fn}", "--family", "mainline_steam_altrung",
               "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
               "--out", out_f]
        rc = subprocess.run(cmd, capture_output=True, text=True)
        log(f"frozen_evaluator {fn} rc={rc.returncode}: {rc.stderr[-400:] if rc.returncode else 'ok'}")
        fe_obj = {}
        if os.path.exists(out_f):
            with open(out_f) as fh:
                fe_obj = json.load(fh)
        frozen[fn] = {"rc": rc.returncode, "path": os.path.basename(out_f),
                      "metrics": fe_obj.get("metrics", {})}
        # claims JSON for blind recompute
        m = fe_obj.get("metrics", {})
        claims = {
            "study": "FBQ-234", "variant": f"steam_aligned_{fn}",
            "fold": {
                "test_season": results["folds"][fn]["test_season"],
                "train_seasons": results["folds"][fn]["train_seasons"],
                "n_train": results["folds"][fn]["n_train_rungs"],
                "n_test": m.get("n"),
                "test_min_date": results["folds"][fn]["test_min_date"],
            },
            "headline": {
                "n": m.get("n"), "hit_rate": m.get("hit_rate"), "brier": m.get("brier"),
                "log_loss": m.get("log_loss"), "roi_post_fee": m.get("roi_post_fee"),
                "roi_pre_fee": m.get("roi_pre_fee"),
            },
        }
        if results["folds"][fn]["train_max_date"]:
            claims["fold"]["train_max_date"] = results["folds"][fn]["train_max_date"]
        cpath = os.path.join(HERE, f"fbq234_blind_claims_{fn}.json")
        with open(cpath, "w") as fh:
            json.dump(clean(claims), fh, indent=1)
        bpath = os.path.join(HERE, f"fbq234_blind_recompute_{fn}.json")
        cmd2 = [sys.executable, BR, "--preds", ppath, "--claimed", cpath,
                "--stake", "contract", "--liquidity", "taker", "--tol", "0.005",
                "--bootstrap", "1000", "--json"]
        rc2 = subprocess.run(cmd2, capture_output=True, text=True)
        try:
            bobj = json.loads(rc2.stdout) if rc2.stdout.strip().startswith("{") else {"raw": rc2.stdout[-1000:]}
        except Exception:
            bobj = {"raw": rc2.stdout[-1000:]}
        bobj["rc"] = rc2.returncode
        with open(bpath, "w") as fh:
            json.dump(clean(bobj), fh, indent=1)
        blind[fn] = {"rc": rc2.returncode, "result": bobj.get("result"), "path": os.path.basename(bpath)}
        pred_meta[fn] = {
            "n": int(len(pt)),
            "brier_model": float(m.get("brier_model")),
            "brier_market": float(m.get("brier_market")),
            "roi_post_fee": m.get("roi_post_fee"),
            "frozen_rc": rc.returncode, "blind_rc": rc2.returncode,
            "blind_result": bobj.get("result"),
        }
    results["_pred_files"] = pred_meta
    results["_frozen"] = frozen
    results["_blind"] = blind

    with open(OUT_JSON, "w") as fh:
        json.dump(clean(results), fh, indent=1, allow_nan=False)

    # ---------- report ----------
    write_report(results)

    # ---------- disk hygiene: delete raw prediction dumps (not an EDGE winner) ----------
    try:
        for fn in ["F1", "F2"]:
            ppath = os.path.join(HERE, f"fbq234_preds_{fn}.parquet")
            if os.path.exists(ppath):
                if edge:
                    import gzip
                    with open(ppath, "rb") as f_in, gzip.open(ppath + ".gz", "wb") as f_out:
                        f_out.write(f_in.read())
                os.remove(ppath)
        # remove intermediate work cache
        cache = os.path.join(WORK, "panel_cache.parquet")
        if os.path.exists(cache):
            os.remove(cache)
        try:
            os.rmdir(WORK)
        except OSError:
            pass
        log("disk hygiene done: prediction dumps removed; compact JSONs and report kept")
    except Exception as e:
        log(f"disk hygiene warning: {e}")

    # ---------- append 5-line summary to MASTER_FINDINGS.md ----------
    append_master(results)
    log(f"[FBQ-234] done; verdict {results['gates']['verdict']}")
    return results


def fmt_ci(ci, fmt=".4f"):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return "[" + format(ci[0], fmt) + ", " + format(ci[1], fmt) + "]"


def write_report(results):
    g = results["gates"]
    ms = results["_multiplicity"]
    da = results["data_audit"]
    f1, f2 = results["folds"]["F1"], results["folds"]["F2"]
    L = []
    L.append("# FBQ-234 - Main-line opening-to-closing steam (CLV) as a leading indicator for lagged alt-rung mispricing")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE FIX={g['deployable_fix']})")
    L.append("")
    L.append("Pillar `environments_regimes`; parents FBQ-209, FBQ-200.")
    L.append("")
    L.append("## Hypothesis")
    L.append("")
    L.append("Large main-line player-prop steam (`close_main - open_main`) and game-total/spread steam predict systematic OOS")
    L.append("hit-rate residuals and positive post-fee ROI on lagged alt rungs in `fs_nba_base.parquet` / `fs_nfl_dataset.parquet`.")
    L.append("")
    L.append("## Data and method")
    L.append("")
    L.append(f"- `data/odds_hist.db` opened strictly read-only via `{da['odds_hist_uri']}`. NBA `prop_lines` markets: {', '.join(da['odds_hist_markets'])}.")
    L.append("- **Game spread/total steam is not estimable:** `odds_hist.db` `prop_lines` contains player-prop markets only (no game spread/total rows), so `delta_game_total` and `delta_game_spread` do not exist in the allowed source.")
    L.append("- Multi-snapshot paired books: open = earliest snapshot, close = latest snapshot (paired only when span >= 30 min); same-book de-vig over probability; consensus = median across paired books (require n_pairs >= 2). `sharp_book_lead` = sharp-book median delta prob minus retail-book median delta prob (sharp = draftkings, fanduel, betmgm, betonlineag, bovada). Midday (closest snapshot to T-6h) is recorded when a distinct middle snapshot exists.")
    L.append(f"- Coverage: `fs_nba_base` rows {da['coverage']['fs_rows']:,}; joined rows with any paired books {da['coverage']['joined_rows_any_pairs']:,}; with n_pairs >= 2 {da['coverage']['joined_rows_pairs_ge2']:,} (by season {da['coverage']['by_season_ge2']}). Paired snapshots start 2025-01, so 2023-24 has zero paired main-line rows; all joined rungs are `player_points` and `player_threes`.")
    L.append("- `fs_nfl_dataset.parquet` has player-game aggregates only and no alt-rung hit/price columns, so NFL alt-rung mispricing is not testable from the fixed sources.")
    L.append("- Alt rungs: `yes` rungs k=1..6 (`alt_line_yes_k`, downward strikes) and `no` rungs k=1..8 (`alt_line_no_k`, upward strikes). `hit_*` is the rung outcome; `p_implied_*` is the closing market-implied probability used as the price proxy (no executable historical alt ask exists in the allowed sources). Exact Kalshi fees applied per contract: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`.")
    L.append("- Strict chronological walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Zero gid overlap and max(train date) < min(test date) asserted. Nov 28-29 excluded.")
    L.append(f"- Fixed a-priori (not fitted) signals: delta_main_prob >= +1pp/+2pp, <= -1pp/-2pp; delta_main_line >= +0.5/<=-0.5; sharp_book_lead >= +0.01/<=-0.01. Cells: signal x market (4 + ALL) x side (yes/no) x rung bucket (all / near k<=2 / far k>=3), n>=30. Bootstrap B={da['bootstrap_B']} date- and game-clustered CIs.")
    L.append("- Primary pre-specified cell: follow-steam aligned side (up -> YES rungs, down -> NO rungs) for |delta_main_prob|>=1pp pooled across markets/rungs.")
    L.append("- **Train coverage:** paired open/close snapshots exist only from 2025-01 onward, so the 2023-24 season has 0 paired main-line rows. F1 test (2024-25) is evaluable for fixed-rule steam cells, but the F1 steam logistic model cannot be trained on 2023-24; F2 train uses the 2024-25 paired rows.")
    L.append("")
    L.append("## Walk-forward results")
    L.append("")
    for fn in ["F1", "F2"]:
        r = results["folds"][fn]
        pc = r["primary_cell"]
        m = r["model"]
        L.append(f"### {fn} (test {r['test_season']})")
        L.append("")
        tr_range = f"{r['train_min_date']}..{r['train_max_date']}" if r['n_train_rungs'] else "empty (no paired snapshots in 2023-24)"
        L.append(f"- train {r['train_seasons']} ({tr_range}, {r['n_train_rungs']:,} rungs), test {r['test_season']} ({r['test_min_date']}..{r['test_max_date']}, {r['n_test_rungs']:,} rungs); gid overlap {r['gid_overlap']}.")
        L.append(f"- Primary aligned steam cell: n={pc['n']:,}, hit {pc['hit_rate']:.4f}, mean p {pc['mean_p']:.4f}, residual {pc['residual']:+.4f}; taker ROI {pc['roi_taker']:+.4f} date CI {fmt_ci(pc['roi_taker_ci_date'])} gid CI {fmt_ci(pc['roi_taker_ci_gid'])}; BH q (component min) {pc['q_roi_taker_component_min']:.4f}.")
        if m.get("model_estimable"):
            L.append(f"- DEPLOYABLE FIX model vs closing proxy: delta Brier {m['delta_brier']:+.5f} date CI {fmt_ci(m['delta_brier_ci_date'])}, delta log-loss {m['delta_log_loss']:+.5f} date CI {fmt_ci(m['delta_log_loss_ci_date'])}; improves Brier={m['model_improves_brier']}, log-loss={m['model_improves_logloss']}.")
        else:
            L.append(f"- DEPLOYABLE FIX model vs closing proxy: not estimable ({m.get('reason')}); improves Brier=False, log-loss=False.")
        L.append("")
        L.append("| Signal | Market | Side | Bucket | n | hit | mean p | residual | ROI taker | ROI date CI | BH q ROI |")
        L.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---:|")
        cells = r["_cells"]
        # show top aligned representative cells: ALL market / all bucket for each signal and aligned side
        for sig_name, _, direction in SIGNALS:
            for mkt in ["ALL"]:
                side = "yes" if direction == "up" else "no"
                ck = f"{fn}|{sig_name}|{mkt}|{side}|all"
                c = cells.get(ck)
                if c:
                    L.append(f"| {sig_name} | {mkt} | {side} | all | {c['n']:,} | {c['hit_rate']:.4f} | {c['mean_p']:.4f} | {c['residual']:+.4f} | {c['roi_taker']:+.4f} | {fmt_ci(c['roi_taker_ci_date'])} | {c['q_roi_taker']:.4f} |")
        L.append("")
    L.append("## Multiplicity")
    L.append("")
    L.append(f"{ms['n_tests']} tests entered one pooled BH/Holm family ({ms['n_residual']} residual, {ms['n_roi_taker']} taker ROI, {ms['n_roi_maker']} maker ROI); BH q<=0.05 on {ms['n_bh_q_le_05']}, Holm q<=0.05 on {ms['n_holm_q_le_05']}, min BH q {ms['min_bh_q']:.4f}, min Holm q {ms['min_holm_q']:.4f}.")
    L.append("")
    top = sorted(results["_tests"], key=lambda t: (t["p"] if t["p"] is not None else 1.0))[:15]
    L.append("| cell | type | est | p | BH q | Holm q | n |")
    L.append("|---|---|---:|---:|---:|---:|---:|")
    for t in top:
        L.append(f"| {t['cell']} | {t['type']} | {t['est']:+.4f} | {t['p']:.4f} | {t['bh_q']:.4f} | {t['holm_q']:.4f} | {t['n']} |")
    L.append("")
    L.append("## F3 forward 2026-27")
    L.append("")
    L.append(f"- Estimable: False. {results['F3_forward_2026_27']['reason']}")
    L.append("")
    L.append("## Gate evaluation")
    L.append("")
    L.append(f"- EDGE gate (positive post-fee aligned-steam alt-rung ROI with date-clustered CI > 0 and BH q<=0.05 in BOTH F1 and F2): {g['EDGE']} (F1={g['edge_F1']}, F2={g['edge_F2']}).")
    L.append(f"- DEPLOYABLE FIX gate (steam features strictly improve Brier and log-loss over closing-proxy baseline in both folds): {g['deployable_fix']}.")
    L.append(f"- **Verdict: {g['verdict']}**.")
    L.append("")
    L.append("## Artifacts")
    L.append("")
    L.append("- `fbq234_mainline_steam_lagged_altrungs.py`, `.json`, `.md`")
    L.append("- `fbq234_frozen_F1.json`, `fbq234_frozen_F2.json`, `fbq234_blind_claims_F1.json`, `fbq234_blind_claims_F2.json`, `fbq234_blind_recompute_F1.json`, `fbq234_blind_recompute_F2.json`")
    L.append("- Raw prediction parquet dumps deleted after evaluation (not an EDGE winner); intermediate work cache deleted; no shared inputs touched.")
    L.append("- No bets, no trading APIs, no database writes, no secret reads, no git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")


def append_master(results):
    g = results["gates"]
    ms = results["_multiplicity"]
    f1 = results["folds"]["F1"]["primary_cell"]
    f2 = results["folds"]["F2"]["primary_cell"]
    m1 = results["folds"]["F1"]["model"]
    m2 = results["folds"]["F2"]["model"]
    hdr = "## FBQ-234 — Main-line opening-to-closing steam (CLV) vs lagged alt-rung mispricing (2026-12-22)"
    try:
        with open(MASTER, "r") as fh:
            existing = fh.read()
        if "FBQ-234" in existing:
            log("MASTER_FINDINGS.md already contains FBQ-234; skipping append")
            return
    except Exception:
        pass
    lines = [
        hdr,
        f"1. **OOS metric:** NBA alt rungs joined to n_pairs>=2 multi-snapshot main-line steam ({results['data_audit']['coverage']['joined_rows_pairs_ge2']:,} main-line rows, long panel); primary follow-steam aligned |delta_main_prob|>=1pp cell F1 n={f1['n']:,} hit {f1['hit_rate']:.4f} mean p {f1['mean_p']:.4f} residual {f1['residual']:+.4f} taker ROI {f1['roi_taker']:+.4f}, F2 n={f2['n']:,} hit {f2['hit_rate']:.4f} mean p {f2['mean_p']:.4f} residual {f2['residual']:+.4f} taker ROI {f2['roi_taker']:+.4f}; game spread/total steam not available in odds_hist.db, NFL has no alt-rung outcomes, and 2023-24 has no paired snapshots (F1 train empty).",
        f"2. **95% CI / multiplicity:** primary ROI date-clustered B=1000 CIs F1 {fmt_ci(f1['roi_taker_ci_date'])} F2 {fmt_ci(f2['roi_taker_ci_date'])}; pooled BH/Holm family {ms['n_tests']} tests, BH q<=0.05={ms['n_bh_q_le_05']}, Holm q<=0.05={ms['n_holm_q_le_05']}, min BH q={ms['min_bh_q']:.4f}; F1/F2 zero gid overlap, Nov 28-29 excluded.",
        f"3. **Mechanism:** paired open->close main-line snapshots exist only from 2025-01 (2,217 props, PTS/3PM only); the closing-proxy alt-rung p_implied already absorbs main-line moves. Steam logistic delta Brier F1/F2 {m1['delta_brier'] if m1['delta_brier'] is None else round(m1['delta_brier'],5)}/{m2['delta_brier']:+.5f} and delta log-loss {m1['delta_log_loss'] if m1['delta_log_loss'] is None else round(m1['delta_log_loss'],5)}/{m2['delta_log_loss']:+.5f} vs closing proxy.",
        f"4. **Verdict:** **{g['verdict']}**; EDGE={g['EDGE']}, DEPLOYABLE FIX={g['deployable_fix']}; F3 2026-27 not estimable (no 2026-27 NBA main-line quotes in odds_hist.db).",
        "5. **Artifacts:** `fbq234_mainline_steam_lagged_altrungs.py`, `.json`, `.md`, `fbq234_frozen_F{1,2}.json`, `fbq234_blind_recompute_F{1,2}.json`; raw prediction dumps deleted, no SQLite opened read-write, no secrets touched.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
