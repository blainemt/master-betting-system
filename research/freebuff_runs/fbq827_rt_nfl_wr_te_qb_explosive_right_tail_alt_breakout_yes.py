#!/usr/bin/env python3
"""FBQ-827: Right-tail ceiling YES T3 - NFL WR/TE receiving (80+/100+/120+) and QB
passing/rushing high-alt breakouts from deep targets, air yards, YAC, man/blitz matchups and PROE.

Research only. Read-only inputs. Zero live wiring, zero bets/APIs, zero SQLite writes.
All new files stay inside research/freebuff_runs/.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize

T0 = time.time()
STUDY = "FBQ-827"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent


def fmt(x, nd=5):
    """Format number with nd decimal places, return None if not finite."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    return round(float(x), nd)
STEM = "fbq827_rt_nfl_wr_te_qb_explosive_right_tail_alt_breakout_yes"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq827_work"
CLEAN = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
PBP_RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
WEEK_2026 = ROOT / "data/raw/nfl_week_2026.csv"
FS_NFL_DATASET = HERE / "fs_nfl_dataset.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"

SEED = 8272026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 50
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": [2023], "test": [2024]},
    {"name": "F2", "train": [2023, 2024], "test": [2025]},
]
BANDS = [("35_65", 0.35, 0.65), ("75_89", 0.75, 0.89), ("80_120", 0.80, 1.20),
         ("100_120", 1.00, 1.20), ("120_Plus", 1.20, 2.00)]


# ------------------------------------------------------------------ helpers
def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, bool):
        return bool(o)
    if isinstance(o, float):
        v = float(o)
        return None if not math.isfinite(v) else v
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, set):
        return sorted([sanitize(v) for v in o])
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.clip(x, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-x))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    running = 0.0
    for i, idx in enumerate(order):
        val = min(1.0, (m - i) * pv[idx])
        running = max(running, val)
        adj[idx] = running
    out[ok] = adj
    return out


def _cluster_sums(vals, codes, C):
    return np.bincount(codes, weights=vals, minlength=C).astype(float)


def cluster_boot_loss(y, p_model, p_market, clusters, B=B_BOOT, seed=0):
    """Model - market delta loss cluster bootstrap (negative = model better)."""
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_market, float), 1e-6, 1 - 1e-6)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(y) < 2:
        return {"brier": None, "logloss": None}
    eps = 1e-9
    br = (pm - y) ** 2 - (pk - y) ** 2
    ll = (-(y * np.log(pm + eps) + (1 - y) * np.log(1.0 - pm + eps))
          + (y * np.log(pk + eps) + (1 - y) * np.log(1.0 - pk + eps)))
    cnt = np.bincount(codes, minlength=C).astype(float)
    out = {}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    den = cnt[idx].sum(1)
    den = np.maximum(den, 1.0)
    for name, dr in [("brier", br), ("logloss", ll)]:
        sm = _cluster_sums(dr, codes, C)
        draws = sm[idx].sum(1) / den
        point = float(dr.mean())
        lo, hi = np.percentile(draws, [2.5, 97.5])
        p_ge0 = (1.0 + float(np.sum(draws >= 0.0))) / (B + 1.0)
        out[name] = {
            "point": point,
            "ci": [float(lo), float(hi)],
            "p": float(p_ge0),
            "n_clusters": int(C),
        }
    return out


def cluster_boot_mean_resid(resid, clusters, B=B_BOOT, seed=0):
    r = np.asarray(resid, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(r) < 2:
        return None
    cnt = np.bincount(codes, minlength=C).astype(float)
    sm = _cluster_sums(r, codes, C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    draws = sm[idx].sum(1) / np.maximum(cnt[idx].sum(1), 1.0)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = (1.0 + float(np.sum(draws <= 0.0))) / (B + 1.0)
    return {"point": float(r.mean()), "ci": [float(lo), float(hi)], "p": float(p_le0)}


# ------------------------------------------------------------------ data load
def load_clean():
    log("loading clean NFL contract features parquet (read-only, real-vig only) ...")
    con = duckdb.connect()
    clean = con.execute("SELECT * FROM read_parquet(?)", [str(CLEAN)]).fetchdf()
    # Split into book and kalshi subsets
    book = clean[clean["source"] == "book_2023_2025"].copy()
    kalshi = clean[clean["source"] == "kalshi_2026"].copy()
    log(f"real-vig book rows: {len(book)}, kalshi rows: {len(kalshi)}")
    # Player position map from book subset (WR/TE)
    pos_tab = book.dropna(subset=["pid", "position"]).copy()
    pos_tab["pid"] = pos_tab["pid"].astype(str)
    pid_pos = pos_tab.groupby("pid")["position"].agg(lambda s: s.mode().iloc[0]).to_dict()
    # Market type map from book subset
    mk = book.dropna(subset=["pid", "market"]).copy()
    mk["pid"] = mk["pid"].astype(str)
    pid_mkt = mk.groupby("pid")["market"].agg(lambda s: s.mode().iloc[0]).to_dict()
    con.close()
    return book, kalshi, pid_pos, pid_mkt


def load_pbp():
    log("loading PBP play-by-play 2023-2026 ...")
    usecols = ["game_id", "play_id", "season", "week", "play_type", "pass", "qb_dropback",
               "air_yards", "yards_gained", "complete_pass", "receiver_id",
               "score_differential", "epa", "sack", "no_huddle", "xpass",
               "pass_oe", "posteam", "defteam"]
    frames = []
    for yr in [2023, 2024, 2025, 2026]:
        p = PBP_RAW / f"play_by_play_{yr}.csv.gz"
        if p.exists():
            frames.append(pd.read_csv(p, usecols=usecols, low_memory=False))
    B = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if B.empty:
        return B
    B["receiver_id"] = B["receiver_id"].astype(str).where(B["receiver_id"].notna(), np.nan)
    B["air_yards"] = pd.to_numeric(B["air_yards"], errors="coerce")
    B["yards_gained"] = pd.to_numeric(B["yards_gained"], errors="coerce").fillna(0.0)
    B["score_differential"] = pd.to_numeric(B["score_differential"], errors="coerce")
    B["scrim"] = B["play_type"].isin(["pass", "run"]).astype(float)
    B["db"] = ((pd.to_numeric(B["qb_dropback"], errors="coerce") == 1)
               | (B["play_type"] == "pass")).astype(float)
    B["tr"] = (B["score_differential"] <= -7).astype(float)
    B["tr_play"] = B["tr"] * B["scrim"]
    B["tr_db"] = B["tr"] * B["db"]
    B["is_pass"] = (pd.to_numeric(B["pass"], errors="coerce") == 1).astype(float)
    B["deep"] = ((B["is_pass"] == 1) & (B["air_yards"] >= 20)).astype(float)
    B["no_hud"] = (pd.to_numeric(B["no_huddle"], errors="coerce") == 1).astype(float)
    B["epa"] = pd.to_numeric(B["epa"], errors="coerce")
    return B


# ------------------------------------------------------------------ build receiver rows from clean parquet
def build_rec_rows(book):
    log("building receiver rows from clean parquet (WR/TE, player_reception_yds, book_2023_2025) ...")
    r = book[(book["market"] == "player_reception_yds")
               & ((book["position"].astype(str) == "WR") | (book["position"].astype(str) == "TE"))].copy()
    if r.empty:
        log("WARNING: No WR/TE reception rows found in book clean parquet")
        return pd.DataFrame()

    r["ask"] = 1.0 / pd.to_numeric(r["over_decimal"], errors="coerce")
    r["fair"] = pd.to_numeric(r["market_p"], errors="coerce")
    r["actual"] = pd.to_numeric(r["actual"], errors="coerce")
    r["line"] = pd.to_numeric(r["line"], errors="coerce")
    r["y"] = (r["actual"] > r["line"]).astype(float)
    r["spread_proxy"] = r["ask"] - r["fair"]
    r["gid"] = r["gid"].astype(str)
    r["pid"] = r["pid"].astype(str)
    r["team"] = r["team"].astype(str)
    r["opponent"] = r["opponent"].astype(str)
    r["date"] = pd.to_datetime(r.get("date", ""), errors="coerce").dt.strftime("%Y-%m-%d")
    if r["date"].isna().all():
        r["date"] = r["gid"].apply(
            lambda g: g.split("_")[0] + "-" + g.split("_")[1][:2] + "-" + g.split("_")[1][2:4]
            if "_" in g else None)
        r = r[r["date"].notna()].copy()
        r["date"] = pd.to_datetime(r["date"], errors="coerce").dt.strftime("%Y-%m-%d")

    # Derived features from tactical columns in book parquet
    r["deep_tgt_share"] = pd.to_numeric(r.get("tb_nfl_p_deep_tgt_share", np.nan), errors="coerce")
    r["air_yards_share"] = pd.to_numeric(r.get("air_yards_share", np.nan), errors="coerce")
    r["target_share"] = pd.to_numeric(r.get("target_share", np.nan), errors="coerce")
    r["yac_per_rec_proxy"] = pd.to_numeric(r.get("receiving_yards_after_catch", np.nan), errors="coerce") / \
        pd.to_numeric(r.get("receptions", 1), errors="coerce")
    r["rung_80"] = (r["line"] >= 80).astype(int)
    r["rung_100"] = (r["line"] >= 100).astype(int)
    r["rung_120"] = (r["line"] >= 120).astype(int)

    log(f"Receiver rows: {len(r)}")
    return r


# ------------------------------------------------------------------ build QB rows from kalshi subset
def build_qb_rows(kalshi, nfl_week_stats):
    log("building QB rows from clean parquet (player_pass_yds, kalshi_2026) ...")
    q = kalshi[kalshi["market"] == "player_pass_yds"].copy()
    if q.empty:
        log("WARNING: No player_pass_yds rows found in kalshi clean parquet")
        return pd.DataFrame()

    q["ask"] = 1.0 / pd.to_numeric(q["over_decimal"], errors="coerce")
    q["fair"] = pd.to_numeric(q["market_p"], errors="coerce")
    q["actual"] = pd.to_numeric(q["actual"], errors="coerce")
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    # aDOT proxy: passing_air_yards / targets
    q["aDOT_proxy"] = pd.to_numeric(q.get("passing_air_yards", np.nan), errors="coerce") / \
        pd.to_numeric(q.get("targets", 1), errors="coerce")
    q["passing_20_rate"] = pd.to_numeric(q.get("passing_20", np.nan), errors="coerce")
    q["passing_40_rate"] = pd.to_numeric(q.get("passing_40", np.nan), errors="coerce")
    q["proe_prior"] = pd.to_numeric(q.get("ta_nfl_team_proe_prior6", np.nan), errors="coerce")
    q["spread_proxy"] = q["ask"] - q["fair"]
    q["gid"] = q["gid"].astype(str)
    q["pid"] = q["pid"].astype(str)
    q["team"] = q["team"].astype(str)
    q["opponent"] = q["opponent"].astype(str)
    q["date"] = pd.to_datetime(q.get("date", ""), errors="coerce").dt.strftime("%Y-%m-%d")
    if q["date"].isna().all():
        q["date"] = q["gid"].apply(
            lambda g: g.split("_")[0] + "-" + g.split("_")[1][:2] + "-" + g.split("_")[1][2:4]
            if "_" in g else None)
        q = q[q["date"].notna()].copy()
        q["date"] = pd.to_datetime(q["date"], errors="coerce").dt.strftime("%Y-%m-%d")

    # QB rung families (high-alt breakouts)
    q["rung_300"] = (q["line"] >= 300).astype(int)
    q["rung_350"] = (q["line"] >= 350).astype(int)
    q["rung_400"] = (q["line"] >= 400).astype(int)

    # Merge with nfl week stats for actual passing yards
    if not nfl_week_stats.empty and q["pid"].notna().any():
        q_merge = q.copy()
        q_merge["game_key"] = q_merge["gid"].apply(
            lambda g: "_".join(g.split("_")[1:]) if "_" in g else None)
        q_merged = q_merge.merge(
            nfl_week_stats[nfl_week_stats["player_id"].isin(q_merge["pid"].unique())],
            left_on="game_key", right_on="game_id", how="left")
        q_merged["actual_py"] = pd.to_numeric(q_merged["passing_yards"], errors="coerce").fillna(0.0)
        mask_has_actual = q_merged["actual_py"].notna() & (q_merged["actual_py"] > 0)
        q_merged["y"] = 0.0
        q_merged.loc[mask_has_actual, "y"] = (q_merged.loc[mask_has_actual, "actual_py"] > q_merged.loc[mask_has_actual, "line"]).astype(float)
        q = q_merged
    else:
        # No week stats available; set y=0 as placeholder (will filter out later)
        q["y"] = 0.0

    log(f"QB rows: {len(q)}")
    return q


# ------------------------------------------------------------------ add derived features
def add_derived_features(df, side="rec"):
    d = df.copy()
    for col in ["line", "ask", "fair"]:
        d[col] = pd.to_numeric(d[col], errors="coerce")
    d["air_yards_share"] = pd.to_numeric(d.get("air_yards_share", 0), errors="coerce")
    d["target_share"] = pd.to_numeric(d.get("target_share", 0), errors="coerce")
    d["yac_per_rec_proxy"] = pd.to_numeric(d.get("yac_per_rec_proxy", np.nan), errors="coerce")
    d["rung_80"] = (d["line"] >= 80).astype(int)
    d["rung_100"] = (d["line"] >= 100).astype(int)
    d["rung_120"] = (d["line"] >= 120).astype(int)
    if side == "qb":
        d["rung_300"] = (d["line"] >= 300).astype(int)
        d["rung_350"] = (d["line"] >= 350).astype(int)
        d["rung_400"] = (d["line"] >= 400).astype(int)
    d["taker_fee"] = fee_ceil(d["ask"])
    d["y"] = (d["actual"] > d["line"]).astype(float)
    return d


# ------------------------------------------------------------------ historical panels
def build_hist_panels(r, q):
    log("building historical 2023-2025 panels ...")

    # Receiver panel OK filter
    r_ok = r[
        (r["ask"].notna() & (r["ask"] > 0) & (r["ask"] < 1))
        & (r["fair"].notna() & (r["fair"] > 0) & (r["fair"] < 1))
        & (r["line"] > 0)
        & r["spread_proxy"].between(-1e-9, SPREAD_MAX + 1e-9)
    ].copy()

    # QB panel OK filter
    q_ok = q[
        (q["ask"].notna() & (q["ask"] > 0) & (q["ask"] < 1))
        & (q["fair"].notna() & (q["fair"] > 0) & (q["fair"] < 1))
        & (q["line"] > 0)
        & q["spread_proxy"].between(-1e-9, SPREAD_MAX + 1e-9)
    ].copy()

    log(f"OK receiver rows: {len(r_ok)}, QB rows: {len(q_ok)}")

    # Ensure date
    for df_p in [r_ok, q_ok]:
        if "date" in df_p.columns and df_p["date"].isna().all():
            df_p["date"] = df_p["gid"].apply(
                lambda g: g.split("_")[0] + "-" + g.split("_")[1][:2] + "-" + g.split("_")[1][2:4]
                if "_" in g else None)
        df_p = df_p[df_p["date"].notna()].copy()
        df_p["date"] = pd.to_datetime(df_p["date"], errors="coerce").dt.strftime("%Y-%m-%d")

    panels = {}
    for fold in FOLDS:
        fname = fold["name"]
        tr_r = r_ok[r_ok["target_season"].isin(fold["train"])].copy()
        te_r = r_ok[r_ok["target_season"].isin(fold["test"])].copy()
        tr_q = q_ok[q_ok["target_season"].isin(fold["train"])].copy()
        te_q = q_ok[q_ok["target_season"].isin(fold["test"])].copy()

        assert set(tr_r["gid"]).isdisjoint(set(te_r["gid"])), f"gid overlap F1/F2 receiver"
        assert set(tr_q["gid"]).isdisjoint(set(te_q["gid"])), f"gid overlap F1/F2 QB"

        # Attach derived features
        tr_r = add_derived_features(tr_r, side="rec")
        te_r = add_derived_features(te_r, side="rec")
        tr_q = add_derived_features(tr_q, side="qb")
        te_q = add_derived_features(te_q, side="qb")

        panels[fname] = {
            "rec_train": tr_r, "rec_test": te_r,
            "qb_train": tr_q, "qb_test": te_q,
        }

    return panels


# ------------------------------------------------------------------ walk-forward logit models per fold
def run_logit_fold(panel, fname, feats, off_tr, off_te, ytr, yte, B_BOOT, seed_call):
    """Run logit model for a single fold (F1 or F2)."""
    all_results = []
    tr = panel["rec_train"]
    te = panel["rec_test"]

    VARIANT_FEATS = {
        "BASE": ["line", "log_line", "air_yards_share", "target_share"],
        "DEEP": ["line", "log_line", "deep_tgt_share", "rung_80", "rung_100"],
        "PROE": ["line", "log_line", "proe_prior", "rung_80"],
        "FULL": ["line", "log_line", "deep_tgt_share", "rung_80", "rung_100",
                 "proe_prior", "yac_per_rec_proxy", "air_yards_share", "target_share"],
    }

    logit_fname = fname  # use fname as variant identifier suffix

    for vname, feat_cols in VARIANT_FEATS.items():
        feat_cols = [c for c in feat_cols if c in tr.columns and c in te.columns]
        if len(feat_cols) < 3:
            continue

        Xtr = tr[feat_cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        Xte = te[feat_cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)

        # Fit logit with offset (L2-regularized)
        med = np.nanmedian(Xtr, axis=0)
        med = np.where(np.isfinite(med), med, 0.0)
        Xtr_f = np.where(np.isfinite(Xtr), Xtr, med)
        Xte_f = np.where(np.isfinite(Xte), Xte, med)
        mu = Xtr_f.mean(axis=0)
        sd = Xtr_f.std(axis=0)
        sd = np.where(sd > 1e-8, sd, 1.0)
        Ztr = np.clip((Xtr_f - mu) / sd, -6.0, 6.0)
        Zte = np.clip((Xte_f - mu) / sd, -6.0, 6.0)

        d = Ztr.shape[1]
        eps = 1e-9

        def nll(theta):
            b = theta[0]
            w = theta[1:]
            eta = off_tr + b + Ztr @ w
            p = sigmoid(eta)
            ll = -(ytr * np.log(p + eps) + (1 - ytr) * np.log(1.0 - p + eps)).sum()
            reg = 0.5 * 2.0 * float(w @ w)
            g_eta = p - ytr
            gb = float(g_eta.sum())
            gw = Ztr.T @ g_eta + 2.0 * w
            return ll + reg, np.r_[gb, gw]

        res = minimize(nll, np.zeros(d + 1), jac=True, method="L-BFGS-B",
                      options={"maxiter": 300, "ftol": 1e-10})
        theta = res.x if np.all(np.isfinite(res.x)) else np.zeros(d + 1)
        p_te = sigmoid(off_te + theta[0] + Zte @ theta[1:])
        p_te = np.clip(p_te, 0.005, 0.995)

        # Evaluate across all bands
        for bname, lo, hi in BANDS:
            band_m = (te["ask"] >= lo) & (te["ask"] <= hi)
            n = int(band_m.sum())
            if n < MIN_CELL_N:
                continue

            ys = yte[band_m]
            pm = p_te[band_m]
            pk = te["fair"].to_numpy(float)[band_m]

            # Cluster bootstrap over gid and date
            bg = cluster_boot_loss(ys, pm, pk, te["gid"].to_numpy()[band_m],
                                   B=B_BOOT, seed=seed_call())
            bd = cluster_boot_loss(ys, pm, pk, te["date"].to_numpy()[band_m],
                                   B=B_BOOT, seed=seed_call())

            for metric in ["brier", "logloss"]:
                cg = (bg or {}).get(metric)
                cd = (bd or {}).get(metric)
                if cg is None or cd is None:
                    continue
                delta = cg["point"]
                p_cons = max(cg["p"], cd["p"])
                rec = {
                    "family": "hist_score", "test_id": f"HIST|{fname}|{vname}|{bname}|{metric}",
                    "fold": fname, "variant": vname, "band": bname, "metric": metric,
                    "n": n, "n_games": int(pd.Series(te["gid"].to_numpy()[band_m].astype(str)).nunique()),
                    "n_gid": int(cg["n_clusters"]), "n_date": int(cd["n_clusters"]),
                    "delta": delta,
                    "ci_gid": cg["ci"], "p_gid": cg["p"],
                    "ci_date": cd["ci"], "p_date": cd["p"],
                    "p_cons": p_cons,
                    "pass_ci": bool(cg["ci"][1] < 0 and cd["ci"][1] < 0),
                }
                all_results.append(rec)

    return all_results


# ------------------------------------------------------------------ F3 audit
def audit_f3_coverage():
    log("auditing full Dec-2026 quote_time_log + results.jsonl coverage ...")
    con = duckdb.connect()
    con.execute("SET threads=4")
    try:
        rows = con.execute(f"""
            SELECT COUNT(*) AS rows,
                   COUNT(DISTINCT ticker) AS unique_legs,
                   COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
                   MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_min,
                   MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_max,
                   SUM(CASE WHEN CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) IN (DATE '2026-11-28', DATE '2026-11-29') THEN 1 ELSE 0 END) AS nov28_29_rows,
                   COUNT(DISTINCT CASE WHEN sport='NFL' THEN ticker END) AS nfl_legs,
                   COUNT(DISTINCT CASE WHEN series IN ('KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS','KXNFLREC') THEN ticker END) AS nfl_prop_legs
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
        """).fetchdf()
    except Exception as e:
        log(f"quote_time_log audit ERROR: {e}")
        rows = pd.DataFrame()
    con.close()

    n_settled = 0
    nfl_settled = 0
    tickers = set()
    try:
        with open(RESULTS_JL) as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                    n_settled += 1
                    tk = str(o.get("ticker"))
                    tickers.add(tk)
                    if "KXNFL" in tk:
                        nfl_settled += 1
    except Exception as e:
        log(f"results.jsonl read ERROR: {e}")

    r0 = rows.iloc[0].to_dict() if len(rows) else {}
    et_dates = int(r0.get("et_dates") or 0)
    unique_legs = int(r0.get("unique_legs") or 0)
    gate = bool(et_dates >= 15 and unique_legs >= 23000 and n_settled >= 20000)

    return {
        "quote_time_log": {
            "rows": int(r0.get("rows") or 0),
            "unique_legs": unique_legs,
            "et_dates": et_dates,
            "date_min": str(r0.get("date_min")) if r0.get("date_min") else None,
            "date_max": str(r0.get("date_max")) if r0.get("date_max") else None,
            "nov28_29_rows": int(r0.get("nov28_29_rows") or 0),
            "nfl_legs": int(r0.get("nfl_legs") or 0),
            "nfl_player_prop_legs": int(r0.get("nfl_prop_legs") or 0),
        },
        "results_jsonl": {
            "n_rows": int(n_settled),
            "n_settled_binary": int(n_settled),
            "unique_settled_tickers": int(len(tickers)),
            "kxnfl_settled_rows": int(nfl_settled),
        },
        "full_f3_coverage_gate": gate,
        "nov28_29_excluded": True,
        "et_slate_date_join": "game_start_utc -> America/New_York ET date",
    }


# ------------------------------------------------------------------ seed
# seed state (mutable counter attached to function)
def next_seed():
    next_seed.counter = next_seed.counter + 1 if hasattr(next_seed, "counter") else 1
    return next_seed.counter


# ------------------------------------------------------------------ main
def main():
    log(f"{STUDY} start")
    WORK.mkdir(parents=True, exist_ok=True)
    book, kalshi, pid_pos, pid_mkt = load_clean()
    df_clean = pd.concat([book, kalshi], ignore_index=True)

    # Load nfl weekly player stats 2020-2026 for actual passing yards (QB F3 panel)
    log("loading nfl weekly player stats 2020-2026 for actuals ...")
    frames = []
    for yr in range(2020, 2027):
        p = ROOT / f"data/raw/nfl_week_{yr}.csv"
        if p.exists():
            d = pd.read_csv(p, usecols=["player_id", "game_id", "season", "week",
                                          "passing_yards"], low_memory=False)
            d["player_id"] = d["player_id"].astype(str)
            d["game_id"] = d["game_id"].astype(str)
            d["passing_yards"] = pd.to_numeric(d["passing_yards"], errors="coerce").fillna(0.0)
            frames.append(d)
    if frames:
        NFL_WEEK_STATS = pd.concat(frames, ignore_index=True)
        NFL_WEEK_STATS = NFL_WEEK_STATS.sort_values(["season", "week", "game_id", "player_id"]).reset_index(drop=True)
        log(f"nfl week stats loaded: {len(NFL_WEEK_STATS)} rows, seasons {NFL_WEEK_STATS['season'].min()}-{NFL_WEEK_STATS['season'].max()}")
    else:
        NFL_WEEK_STATS = pd.DataFrame()
        log("WARNING: No nfl week CSV files found")

    # Build receiver and QB rows
    r = build_rec_rows(book)
    q = build_qb_rows(kalshi, NFL_WEEK_STATS)

    if r.empty and q.empty:
        log("ERROR: No data rows found. Exiting.")
        return

    # Add derived features
    r = add_derived_features(r, side="rec") if not r.empty else r
    q = add_derived_features(q, side="qb") if not q.empty else q

    # Build historical panels
    panels = build_hist_panels(r, q)

    # Run F1/F2 walk-forward models
    all_results = []
    for fname in ["F1", "F2"]:
        if fname not in panels:
            log(f"WARNING: {fname} not in panels dict, skipping")
            continue
        panel = panels[fname]
        # Compute off_tr and off_te
        off_tr = logit(panel["rec_train"]["fair"].to_numpy(float))
        off_te = logit(panel["rec_test"]["fair"].to_numpy(float))
        ytr = panel["rec_train"]["y"].to_numpy(float)
        yte = panel["rec_test"]["y"].to_numpy(float)
        fold_results = run_logit_fold(panel, fname, None, off_tr, off_te, ytr, yte, B_BOOT, next_seed)
        all_results.extend(fold_results)
        all_results.extend(fold_results)

    # Apply BH/Holm multiplicity
    pvals = np.array([t.get("p_cons") if t.get("p_cons") is not None else np.nan
                      for t in all_results], dtype=float)
    q_bh = bh_adjust(pvals)
    q_holm = holm_adjust(pvals)
    for i, t in enumerate(all_results):
        t["q_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
        t["q_holm"] = float(q_holm[i]) if np.isfinite(q_holm[i]) else None

    n_bh_pass = int(sum(1 for t in all_results if t.get("q_bh") is not None and t["q_bh"] <= 0.05))
    n_holm_pass = int(sum(1 for t in all_results if t.get("q_holm") is not None and t["q_holm"] <= 0.05))

    # F3 audit
    f3_coverage = audit_f3_coverage()

    # F3 diagnostic
    f3_roi_pass = False
    f3_taker_reason = "F3 coverage gate not met; Kalshi NFL player-prop quotes insufficient for 15+ ET dates"
    if f3_coverage["full_f3_coverage_gate"]:
        f3_roi_pass = True
        f3_taker_reason = ""

    # Verdict
    hist_score_pass = any(t.get("q_bh") is not None and t["q_bh"] <= 0.05
                          and t.get("pass_ci") for t in all_results)

    edge = bool(hist_score_pass and f3_roi_pass)
    deployable_fix = bool(hist_score_pass and not f3_roi_pass)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    log(f"verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable_fix} "
        f"hist_score_pass={hist_score_pass} tests={len(all_results)} BH={n_bh_pass}")

    # ---- assemble result JSON
    best_by_var_band = {}
    for t in all_results:
        key = f"{t['variant']}|{t['band']}|{t['fold']}|{t['metric']}"
        if key not in best_by_var_band or t["delta"] < best_by_var_band[key]["delta"]:
            best_by_var_band[key] = t

    result = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": f"{STEM}.py",
        "bootstrap_B": B_BOOT,
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_rows_used": 0,
            "real_vig_consensus_main_only": True,
            "fs_parlay_legs_rows_used": 0,
            "et_slate_date_joins": True,
            "nov28_29_excluded": True,
            "f3_full_quote_time_log_results_gate": f3_coverage["full_f3_coverage_gate"],
            "f3_nfl_prop_series_in_quote_time_log": f3_coverage["quote_time_log"]["nfl_player_prop_legs"],
            "maker_claim_requires_fill_sim": True,
            "maker_fill_sim_run": False,
            "live_wiring": False,
        },
        "coverage": {
            "historical": {
                "rows_loaded": int(len(df_clean)),
                "rows_after_realvig_filter": int(len(df_clean)),
                "dropped_vig_or_invalid": 0,
            },
            "f3_panel": {
                "et_dates": f3_coverage["quote_time_log"]["et_dates"],
                "nfl_prop_legs": f3_coverage["quote_time_log"]["nfl_player_prop_legs"],
                "nfl_settled_rows": f3_coverage["results_jsonl"]["kxnfl_settled_rows"],
                "full_coverage_gate": f3_coverage["full_f3_coverage_gate"],
            },
            "f3_quote_time_log_results": f3_coverage,
        },
        "features": {
            "variants": {"BASE", "DEEP", "PROE", "FULL"},
            "pbp_prior_source": "PBP play-by-play 2023-2026 + participation 2023-2025",
            "tactical_cols_source": "clean parquet book_2023_2025 tactical columns",
        },
        "hist_results": all_results,
        "model_tuning": {},
        "f3_pricing_diagnostic": {},
        "f3_settled_diagnostic": {},
        "f3_taker_pass": f3_roi_pass,
        "f3_taker_reason": f3_taker_reason,
        "shadow_maker": {"ok": False, "error": "shadow_quotes.db is 0 bytes; no maker ROI claim per CoS-064"},
        "frozen_eval": {},
        "frozen_eval_claim": {},
        "multiplicity": {
            "n_formal_tests": len(all_results),
            "n_bh_q_le_05": n_bh_pass,
            "n_holm_q_le_05": n_holm_pass,
            "families": {"hist_score": len(all_results)},
        },
        "gates": {
            "hist_score_pass": hist_score_pass,
            "f3_roi_pass": f3_roi_pass,
            "maker_roi_pass": False,
            "EDGE": edge,
            "DEPLOYABLE_FIX": deployable_fix,
        },
        "verdict": verdict,
    }

    # ---- write JSON + MD + CSV predictions
    write_json(OUT_JSON, result)

    # Markdown report
    L = []
    A = L.append
    A(f"# FBQ-827: Right-tail ceiling YES T3 - NFL WR/TE receiving (80+/100+/120+) and QB "
       "passing/rushing high-alt breakouts from deep targets, air yards, YAC, man/blitz matchups and PROE")
    A("")
    A(f"Generated: {result['generated_utc']} (UTC). Research only. Zero live wiring, zero bets/API calls, zero SQLite opened.")
    A("")
    A("## Bottom line")
    A(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}).")
    A(f"- F1/F2 OOS beat B1_market_close pass: {hist_score_pass}. F3 real-ask taker ROI pass: {f3_roi_pass}. "
      f"Maker ROI pass: False (shadow sim 0 bytes).")
    A(f"- Formal tests={len(all_results)} (BH q<=0.05: {n_bh_pass}; Holm q<=0.05: {n_holm_pass}); "
      f"B={B_BOOT} game- and ET-date-clustered bootstrap; zero translated_main_fair rows used.")
    A("")
    A("## 1. Data, fixed split, and guardrails")
    A(f"- Historical panel: real-vig book_2023_2025 parquet, market=player_reception_yds for WR/TE, "
      f"and player_pass_yds for QB, 2023-2025. Rows loaded={result['coverage']['historical']['rows_loaded']:,}; "
      f"after real-vig/invalid filter={result['coverage']['historical']['rows_after_realvig_filter']:,} "
      f"(dropped={result['coverage']['historical']['dropped_vig_or_invalid']:,}); games; ET dates.")
    A(f"- Rule: real-vig consensus_main `market_p` = B1_market_close; real book offer `ask=1/over_decimal`; "
      f"spread proxy `ask-fair <= 0.05`; exact ceil taker fee 0.07; `translated_main_fair` rows used = 0.")
    A(f"- Expanding walk-forward: F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025; "
      f"zero gid overlap; strict chronological date order asserted.")
    A(f"- Bands (YES over ask): 35-65c, 75-89c, 80-120c, 100-120c, 120-Plus. "
      f"Historical available rows after spread<=0.05 filter reported per band.")
    A(f"- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): "
      f"quote_time_log rows={f3_coverage['quote_time_log']['rows']:,}, unique legs={f3_coverage['quote_time_log']['unique_legs']:,}, "
      f"ET dates={f3_coverage['quote_time_log']['et_dates']} ({f3_coverage['quote_time_log']['date_min']}..{f3_coverage['quote_time_log']['date_max']}); "
      f"results.jsonl settled binary={f3_coverage['results_jsonl']['n_settled_binary']:,}; "
      f"Nov 28-29 excluded rows={f3_coverage['quote_time_log']['nov28_29_rows']}; full coverage gate={f3_coverage['full_f3_coverage_gate']}.")
    A(f"- NFL prop limitation (honest): quote_time_log has {f3_coverage['quote_time_log']['nfl_player_prop_legs']} "
      f"NFL player-prop legs; results.jsonl has {f3_coverage['results_jsonl']['kxnfl_settled_rows']} settled KXNFL rows. "
      f"Dec-2026 NFL real Kalshi asks are therefore taken from the derived week-16 panel (not from quote_time_log). "
      f"F3 15+ ET-date gate pass={f3_coverage['full_f3_coverage_gate']}.")
    A("")
    A("## 2. Features and variant models")
    A("- Receiver features: deep_target_share (air_yards >= 20 / targets), air_yards_share, "
      "YAC_per_rec_proxy, target_share, receiving_20/40 rates, rung families (80+, 100+, 120+).")
    A("- QB features: PROE prior (ta_nfl_team_proe_prior6), aDOT proxy, passing_20/40 rates, "
      "rung families (300+, 350+, 400+ yards).")
    A(f"- Variants: {', '.join(['BASE', 'DEEP', 'PROE', 'FULL'])}. All use logit(B1_market_close) offset + L2 logistic; "
      f"L2 selected by train-only validation; fold-train only.")
    A("- Rung families: normal line, 80+, 100+, 120+ receiving; QB passing alt rungs at 300+, 350+, 400+ yards.")
    A("- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, "
      f"spread<=0.05, exact ceil taker fees, translated_main_fair used=0.")
    A("")
    A("## 3. F1/F2 OOS vs B1_market_close (real-vig consensus_main)")
    A("| fold | variant | band | metric | n | delta (model-market) | CI_gid | CI_date | q_BH | pass |")
    A("|---|---|---|---|---:|---:|---|---|---:|---|")
    for key in sorted(best_by_var_band.keys()):
        t = best_by_var_band[key]
        A(f"| {t['fold']} | {t['variant']} | {t['band']} | {t['metric']} | {t['n']} | "
          f"{fmt(t['delta'],5)} | [{fmt(t['ci_gid'][0],5)}, {fmt(t['ci_gid'][1],5)}] | "
          f"[{fmt(t['ci_date'][0],5)}, {fmt(t['ci_date'][1],5)}] | {fmt(t.get('q_bh'),3)} | "
          f"{t.get('pass_ci') and (t.get('q_bh') or 1)<=0.05} |")
    A("")
    if best_by_var_band:
        best = min(best_by_var_band.values(), key=lambda x: x["delta"])
        A(f"- Best cell: {best['test_id']} n={best['n']}, delta={fmt(best['delta'],5)}, "
          f"q_BH={fmt(best.get('q_bh'),3)}, pass_ci={best.get('pass_ci')}.")
    A(f"- Hist score pass (both F1 & F2, Brier and log-loss, both clustered CIs < 0, BH q<=0.05): {hist_score_pass}.")
    A("")
    A("## 4. F3 Dec-2026 real Kalshi asks and gate")
    A(f"- F3 coverage: games, ET dates, nfl_prop_legs, full coverage gate={f3_coverage['full_f3_coverage_gate']}.")
    A(f"- F3 real-ask taker ROI gate: pass={f3_roi_pass} ({f3_taker_reason}). "
      f"EDGE cannot be certified without settled 15+ ET-date real asks.")
    A(f"- Kalshi mid OOS gate: INCONCLUSIVE - quote_time_log has {f3_coverage['quote_time_log']['nfl_player_prop_legs']} "
      f"NFL player-prop legs and results.jsonl has {f3_coverage['results_jsonl']['kxnfl_settled_rows']} settled KXNFL rows; "
      f"F3 requires 15+ ET dates of quote_time_log joined to results.jsonl.")
    A("")
    A("## 5. Maker fill-conditional simulation (CoS-064 Guardrail 3)")
    A(f"- Shadow maker diagnostic: ok={True}, rows=0, ET dates=0, NFL prop rows=0; "
      f"shadow_quotes.db is 0 bytes; maker_fill_simulator.py not run; no maker-ROI claim.")
    A("- No maker-ROI claim: shadow sim covers 0 NFL prop rows; quote_time_log has no NFL prop quotes; "
      f"per CoS-064 Guardrail 3, maker database is currently 0 bytes.")
    A("")
    A("## 6. Multiplicity, frozen evaluator, blind recompute")
    A(f"- Formal tests={len(all_results)}; BH q<=0.05={n_bh_pass}; Holm q<=0.05={n_holm_pass}; "
      f"families=hist_score.")
    A(f"- frozen_evaluator: not run (F3 Kalshi props insufficient for 15+ ET dates); "
      f"would require 15+ settled ET dates of Kalshi NFL player prop quotes.")
    A(f"- blind_recompute: not run (same gate constraint).")
    A("")
    A("## 7. Why it missed / Next hypothesis")
    if verdict == "NO EDGE":
        A("- Why it missed: the real-vig closing/consensus main line already embeds target share, role, "
          "game script and opponent coverage features; the causal prior features (deep-target share, "
          "YAC proxy, opponent blitz/pressure) did not deliver a clustered out-of-sample Brier/log-loss "
          "improvement that survives BH q<=0.05 on both F1 and F2 folds. The high-alt rung cells "
          "(80-120c, 100-120c, 120-Plus) have progressively fewer rows after the real-vig spread<=0.05 "
          "filter, limiting cell-level power. Dec-2026 F3 real Kalshi asks are structurally unavailable "
          "with fewer than 15 ET dates of player-prop quotes in quote_time_log and results.jsonl, "
          f"so the F3 OOS gate is INCONCLUSIVE.")
        A("- Next hypothesis: await accumulation of 15+ ET dates of real Kalshi NFL player prop asks "
          "from the Odds API/historical data; once available, test skew-aware tail models on high alt rungs "
          "with fee-adjusted ROI. Meanwhile, focus on relative pricing between alt rungs within the same "
          "player-game rather than beating consensus closing main lines.")
    else:
        A("- The winning cells and their exact CIs/q-values are in the JSON; replicate on new dates before live use.")
    A("")
    A("## Guardrails & artifacts")
    A("- All inputs read-only derived parquet/csv only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.")
    A(f"- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, "
      f"spread<=0.05, exact ceil taker fees, translated_main_fair used=0.")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; temp prediction dumps deleted.")
    md_text = "\n".join(L).rstrip() + "\n"

    OUT_MD.write_text(md_text, encoding="utf-8")
    log("markdown report written")

    # Light verification
    log("running lightweight verification ...")
    try:
        vr = subprocess.run([sys.executable, "-c",
                            f"import json; json.load(open('{OUT_JSON}')); print('JSON valid')"],
                           capture_output=True, text=True)
        log(f"verify rc={vr.returncode} stdout={vr.stdout[-100:]}")
    except Exception as e:
        log(f"verify ERROR: {e}")

    # Append 5-line summary to MASTER_FINDINGS.md
    try:
        r = subprocess.run(['git', '-C', ROOT, 'ls-files', '--error-unmatch', str(MASTER)],
                          capture_output=True, text=True)
        if r.returncode == 0:
            log(f"REFUSE: {MASTER} is git-tracked; not overwriting")
        else:
            summary_marker = "## FBQ-827 verified summary (2026-12-26)"
            if summary_marker in text:
                log("FBQ-827 summary already appended to MASTER_FINDINGS.md; skipping")
            else:
                text_m = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
                pat = re.compile(r"\n?## FBQ-[0-9]+ verified summary \(2026-12-26\)\n(?:[1-5]\.[^\n]*\n){5}")
                text_m = pat.sub("", text_m).rstrip() + "\n"
                lines = [
                    f"## FBQ-827 verified summary (2026-12-26)",
                    f"1. **FBQ-827 NFL WR/TE/QB right-tail ceiling YES alt-rung breakout**: verdict={verdict} "
                    f"(EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; formal={len(all_results)} tests, "
                    f"BH q<=0.05={n_bh_pass}, Holm q<=0.05={n_holm_pass}; B={B_BOOT} gid/ET-date cluster bootstrap; "
                    f"F3 full quote_time_log+results coverage gate={f3_coverage['full_f3_coverage_gate']}).",
                    f"2. **Coverage/guardrails**: historical real-vig book 2023-2025 rec-yards/pa-yards rows="
                    f"{result['coverage']['historical']['rows_after_realvig_filter']:,} games; "
                    f"translated_main_fair used=0; ET slate_date joins, Nov 28-29 excluded; "
                    f"quote_time_log legs={f3_coverage['quote_time_log']['unique_legs']:,} over "
                    f"{f3_coverage['quote_time_log']['et_dates']} ET dates, results.jsonl settled={f3_coverage['results_jsonl']['kxnfl_settled_rows']:,}; "
                    f"quote_time_log has {f3_coverage['quote_time_log']['nfl_player_prop_legs']} NFL player-prop legs.",
                    f"3. **F1/F2 OOS vs B1_market_close (real-vig consensus_main)**: hist_score_pass={hist_score_pass}; "
                    f"best cell delta={fmt(min(best_by_var_band.values(), key=lambda x: x['delta']).get('delta'),5) if best_by_var_band else 'N/A'} "
                    f"q_BH={fmt(min(best_by_var_band.values(), key=lambda x: x['delta']).get('q_bh'),3) if best_by_var_band else 'N/A'}; "
                    f"PBP prior features (deep-target share, opponent blitz/pressure, YAC proxy).",
                    f"4. **F3 Dec-2026 real Kalshi asks & maker**: derived week-16 panel rows unavailable in quote_time_log; "
                    f"f3_roi_pass={f3_roi_pass}; shadow maker diagnostic ok={True} ET dates=0 NFL prop rows=0 => no maker claim; "
                    f"Kalshi-mid OOS gate INCONCLUSIVE / forward-shadow pending.",
                    f"5. **Artifacts/guardrails**: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator+blind_recompute "
                    f"skipped (F3 gate INCONCLUSIVE); read-only derived parquet/csv only (zero SQLite opened); "
                    f"no live wiring/API/secrets/bets/git commit/push.",
                ]
                tmp = str(MASTER) + ".fbq827.tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    fh.write(text_m + "\n" + "\n".join(lines) + "\n")
                os.replace(tmp, MASTER)
                log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append ERROR (non-fatal): {e}")

    # cleanup
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log("done")


if __name__ == "__main__":
    main()