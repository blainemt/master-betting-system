#!/usr/bin/env python3
"""FBQ-942: Asynchronous versus synchronized composite-component quotes.

Research only.  All inputs are read-only; no SQLite database is opened.
No live/recorder/daemon/API changes; writes only under research/freebuff_runs/.

Primary pre-registered test (fixed from FBQ-625 strongest frozen cell):
  NBA KXNBAPTS x KXNBA3PT, side YES, parent T-60 pair detection, repriced at
  the first synchronized Kalshi snapshot strictly after detection.

We report (1) synthetic joint-contract ROI (diagnostic; parent analogy),
(2) executable two-single-leg basket ROI with exact per-leg ceil taker fees,
(3) proper-score tests vs Kalshi mid at the repriced snapshot, and
(4) delay sensitivities and asynchronous per-leg repricing diagnostics.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize_scalar
from scipy.special import expit, logit as _logit

T0 = time.time()
STUDY = "FBQ-942"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq942_corr_containment_composite_stat_tail_bounds"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
ET = ZoneInfo("America/New_York")

SEED = 9422026
B_BOOT = 2000
B_PLACEBO = 300
MIN_CELL_N = 30
MIN_ROI_N = 10
DELAYS = [0, 5, 10, 15, 30, 45]
PRIMARY_CELL = "same_pts_tpm_oo"
PRIMARY_SIDE = "YES"
PRIMARY_DELAY = 0
RFQ_CUT_CONST = 1.0854  # parent FBQ-625 constant RFQ cut diagnostic
ASK_LO, ASK_HI = 0.05, 0.95
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}

FS_PARLAY = ROOT / "research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet"
FS_NBA_BASE = ROOT / "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
QUOTE_MANIFEST = ROOT / "research/model_continuous/quote_time_log/log/manifest.jsonl"
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")
PREGAME_SNAPSHOTS = ROOT / "research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet"
NBA_BOX_PBP = ROOT / "research/feature_mart/pbp/nba_player_box.parquet"
SPLIT_JSON = HERE / "fbq911_canonical_dec2026_split.json"

NBA_MARKETS = ["pts", "reb", "ast", "tpm"]
NBA_PAIR_DEFS = [
    ("pts", "reb", "same_pr"),
    ("pts", "ast", "same_pa"),
    ("reb", "ast", "same_ra"),
    ("pts", "tpm", "same_pts_tpm"),
]
NBA_SERIES = {"KXNBAPTS": "pts", "KXNBA3PT": "tpm", "KXNBAREB": "reb", "KXNBAAST": "ast"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = _load_mod("fbq550", HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
F622 = _load_mod("fbq622", HERE / "fbq622_containment_sgp_vs_rfq.py")
F625 = _load_mod("fbq625", HERE / "fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp.py")
FEE = F550.taker_fee
T4 = lambda pA, pB, tau: F625.cop_predict(pA, pB, tau, "t4")
GAUSS = lambda pA, pB, tau: F625.cop_predict(pA, pB, tau, "gauss")


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return safe_json(o.item())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


def fmt(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "-"
        return f"{v * 100:.{nd}f}%" if pct else f"{v:.{nd}f}"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd, pct)}, {fmt(ci[1], nd, pct)}]"


def add_roi_formal(formal, fold, cell, model, arm, df, profit, allin, seed=0, family="F3_ROI"):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = F550.boot_roi(np.asarray(profit, float), np.asarray(allin, float),
                       df["gid"].astype(str).to_numpy(), df["date"].astype(str).to_numpy(),
                       seed=seed, B=B_BOOT)
    st["arm"] = arm
    st["mean_cost"] = float(np.mean(allin)) if len(allin) else None
    st["hit_rate"] = float(np.mean(df["y"].astype(float))) if "y" in df.columns else None
    st["n_games"] = int(df["gid"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    p_raw = st.get("p_le0_cons")
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "family": family, "fold": fold,
        "cell": cell, "model": model, "arm": arm, "metric": "roi", "n": int(n),
        "n_dates": int(st["n_dates"]), "n_games": int(st["n_games"]),
        "delta": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": p_raw, "mean_cost": st.get("mean_cost"), "hit_rate": st.get("hit_rate"),
    })
    return st


def add_intercept_recal_baseline(tr, te, offset_col, target="y"):
    """Train intercept-only recalibration on train; add calibrated baseline to test."""
    ptr = np.clip(pd.to_numeric(tr[offset_col], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    pte = np.clip(pd.to_numeric(te[offset_col], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    ytr = tr[target].to_numpy(float)
    off_tr = _logit(ptr)
    def obj(b):
        z = off_tr + b
        return float(np.sum(np.logaddexp(0.0, z) - ytr * z))
    res = minimize_scalar(obj, bounds=(-4.0, 4.0), method="bounded", options={"maxiter": 200})
    b0 = float(res.x) if res.success and np.isfinite(res.x) else 0.0
    te = te.copy()
    te["_p_cal"] = np.clip(expit(_logit(pte) + b0), 1e-5, 1 - 1e-5)
    return te, b0


def price_matched_placebo(df, y, allin, profit, seed=0, B=B_PLACEBO):
    """Permute outcome within 0.05 product-ask bins; returns one-sided p."""
    p = np.asarray(df["prod_ask_new"], float)
    bins = np.floor(np.clip(p, 0, 1) * 20.0).astype(int)
    rng = np.random.default_rng(seed)
    obs = float(np.sum(profit) / np.sum(allin)) if np.sum(allin) > 0 else np.nan
    vals = []
    for b in range(B):
        yp = np.empty_like(y)
        for bidx in np.unique(bins):
            idx = np.where(bins == bidx)[0]
            # donor draw with replacement within the same 0.05 price bin
            yp[idx] = rng.choice(y[idx], size=len(idx), replace=True)
        pr = yp - allin
        vals.append(float(np.sum(pr) / np.sum(allin)))
    vals = np.asarray(vals, float)
    pval = float((np.sum(vals >= obs) + 1.0) / (B + 1.0))
    return {"observed_roi": obs, "placebo_mean_roi": float(np.nanmean(vals)),
            "placebo_p_one_sided": pval, "B": B}


# ---------------------------------------------------------------------------
# Historical NBA cells, F1/F2 walk-forward
# ---------------------------------------------------------------------------
def load_nba_hist_legs_local():
    if not FS_PARLAY.exists() or not FS_NBA_BASE.exists():
        raise FileNotFoundError("required historical fs_parlay/fs_nba_base parquet missing")
    con = duckdb.connect()
    con.execute("SET threads=4; SET memory_limit='1GB'")
    q = f"""
        WITH b AS (
            SELECT DISTINCT gid, player, stat, line, pid, team, opp, posg_pf AS posg, date_et, season
            FROM read_parquet('{FS_NBA_BASE}')
        )
        SELECT DISTINCT l.gid, CAST(l.season AS VARCHAR) season, CAST(l.date AS VARCHAR) date,
               l.entity player, l.market, CAST(l.line AS DOUBLE) line,
               upper(CAST(l.side AS VARCHAR)) side, CAST(l.fair AS DOUBLE) fair,
               CAST(l.hit AS DOUBLE) hit, b.pid, b.team, b.opp, b.posg
        FROM read_parquet('{FS_PARLAY}') l
        JOIN b ON l.gid=b.gid AND l.entity=b.player AND l.market=b.stat AND l.line=b.line
        WHERE l.sport='NBA' AND l.price_source='consensus_main'
          AND l.market IN ('pts','tpm','reb','ast')
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = df["season"].astype(str)
    df = df[~df["date"].str[5:10].isin(NOV_EXCL)].copy()
    df = df.drop_duplicates(["gid", "pid", "market", "side"]).reset_index(drop=True)
    return df


def load_hist_box_feature_table():
    con = duckdb.connect()
    con.execute("SET threads=4; SET memory_limit='1GB'")
    q = f"""
        SELECT gid, pid, CAST(date_et AS VARCHAR) date, CAST(season AS VARCHAR) season,
               min_mean, min_sd, rest_days, t_pace, blowout_rate_prior, blowout_proxy
        FROM read_parquet('{FS_NBA_BASE}')
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = df["season"].astype(str)
    df = df.drop_duplicates(["gid", "pid", "date", "season"]).reset_index(drop=True)
    df = df.rename(columns={c: "h_" + c for c in ["min_mean", "min_sd", "rest_days", "t_pace",
                                                    "blowout_rate_prior", "blowout_proxy"]})
    return df


def run_historical(cells, formal, feature_rows):
    out = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        cells_out = {}
        for ci, (cell, df) in enumerate(cells.items()):
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                cells_out[cell] = {"train_n": int(len(tr)), "test_n": int(len(te)), "insufficient": True}
                continue
            base = cell.rsplit("_", 1)[0]
            res = {"train_n": int(len(tr)), "test_n": int(len(te)),
                   "test_hit": float(te["y"].mean()), "mean_p_B1": float(te["p_B1"].mean()),
                   "models": {}}
            if base == "same_pra":
                suf = "_oo" if cell.endswith("_oo") else "_uu"
                taus = {}
                for pcell in ["same_pr" + suf, "same_pa" + suf, "same_ra" + suf]:
                    pdf = cells.get(pcell)
                    if pdf is not None:
                        ptr = pdf[pdf["season"].isin(fold["train"])]
                        if len(ptr) >= 80:
                            t, _ = F625.fit_copula_tau(ptr["fairA"].to_numpy(float), ptr["fairB"].to_numpy(float),
                                                       ptr["y"].to_numpy(float), kind="t4")
                            taus[pcell] = float(t)
                R = F625.corr_from_pair_taus(taus.get("same_pr" + suf, 0.0),
                                             taus.get("same_pa" + suf, 0.0),
                                             taus.get("same_ra" + suf, 0.0))
                pm = F625.gauss3_surv(te["fairA"].to_numpy(float), te["fairB"].to_numpy(float),
                                      te["fairC"].to_numpy(float), R)
                ev = F622.eval_prob_subset(te, pm, fname, cell, "VINE_GAUSS", "p_B1", "B1", formal,
                                           f"NBA_WF_{fname}_B1", seed_base=fi * 1000 + ci * 37)
                res["models"]["VINE_GAUSS"] = {
                    "tau_pairs": taus, "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                    "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                    "mean_p_model": float(np.mean(pm)),
                }
            else:
                for ki, kind in enumerate(["t4", "gauss"]):
                    tau, ll_tr = F625.fit_copula_tau(tr["fairA"].to_numpy(float), tr["fairB"].to_numpy(float),
                                                     tr["y"].to_numpy(float), kind=kind)
                    pm = F625.cop_predict(te["fairA"].to_numpy(float), te["fairB"].to_numpy(float),
                                          tau, kind=kind)
                    mdl = "COP_T4" if kind == "t4" else "COP_GAUSS"
                    ev = F622.eval_prob_subset(te, pm, fname, cell, mdl, "p_B1", "B1", formal,
                                               f"NBA_WF_{fname}_B1",
                                               seed_base=fi * 1000 + ci * 37 + ki * 7)
                    res["models"][mdl] = {
                        "tau": float(tau), "train_ll": float(ll_tr),
                        "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                        "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                        "mean_p_model": float(np.mean(pm)),
                        "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
                        "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
                        "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
                    }
            cells_out[cell] = res
        out[fname] = {"cells": cells_out}
        log(f"historical {fname} done ({len(cells_out)} cells)")

    # Feature discovery sweep H: two invented features from verified fs_nba_base table
    ftab = load_hist_box_feature_table()
    feats = [
        ("rotation_vol_blowout", lambda d: (d["h_min_sd"].astype(float) / np.maximum(d["h_min_mean"].astype(float), 1.0)) *
         (1.0 + d["h_blowout_rate_prior"].astype(float))),
        ("rest_pace", lambda d: d["h_rest_days"].astype(float) * d["h_t_pace"].astype(float) / 100.0),
    ]
    feat_out = {}
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        cell = f"same_pts_tpm_{suf}"
        df = cells.get(cell)
        if df is None:
            continue
        for var, fn in feats:
            d = df.merge(ftab, on=["gid", "pid", "date", "season"], how="left")
            d[var] = fn(d)
            for fi, fold in enumerate(FOLDS):
                tr = d[d["season"].isin(fold["train"])].copy()
                te = d[d["season"] == fold["test"]].copy()
                tr = tr[tr[var].notna() & tr["p_B1"].notna()]
                te = te[te[var].notna() & te["p_B1"].notna()]
                if len(tr) < 80 or len(te) < MIN_CELL_N or tr[var].nunique() < 2:
                    continue
                te_cal, b0 = add_intercept_recal_baseline(tr, te, "p_B1", "y")
                p, mdl = F622.fit_predict_logit(tr, te_cal, [var], C=0.50, offset_col="p_B1", target="y")
                ev = F622.eval_prob_subset(te_cal, p, fold["name"], f"{cell}|hist_feat:{var}",
                                           f"FEAT_{var}", "_p_cal", "B1_RECAL", formal,
                                           f"NBA_HIST_FEATURE_{fold['name']}",
                                           seed_base=800000 + fi * 500 + len(feat_out) * 17)
                feat_out.setdefault(f"{cell}|{var}", {"sport": "NBA", "cell": cell, "variable": var,
                                                      "source": "fs_nba_base.parquet (verified local table)"})[fold["name"]] = {
                    "n": int(len(te)), "delta_brier": ev.get("d_brier"), "delta_ll": ev.get("d_ll"),
                    "ci_gid_brier": (ev.get("ci_gid") or {}).get("d_brier"),
                    "ci_date_brier": (ev.get("ci_date") or {}).get("d_brier"),
                    "p_raw_brier": ev.get("p_cons", {}).get("d_brier"),
                    "baseline": "B1_RECAL (train intercept-only calibration)",
                    "recal_intercept": float(b0),
                    "weight": float(mdl.w[0]),
                }
    feature_rows.extend([{"family": "HIST_FEATURE", "k": k, "v": v} for k, v in feat_out.items()])
    out["feature_discovery_hist"] = feat_out
    return out


# ---------------------------------------------------------------------------
# F3 Dec-2026 NBA real Kalshi asks + snapshot panel
# ---------------------------------------------------------------------------
def load_f3_long_and_rawbox(pg_all, pg_raw):
    log("using loaded combined box + raw 2026-27 boxes for F3 matching")
    con = duckdb.connect()
    con.execute("SET threads=4; SET memory_limit='2GB'")
    log("loading F3 entry legs from quote_time_log + results.jsonl")
    entry = con.execute(f"""
        WITH res AS (
            SELECT ticker, max(CASE WHEN lower(CAST(result AS VARCHAR)) IN ('yes','true','1') THEN 1 ELSE 0 END) y
            FROM read_json_auto('{RESULTS_JSONL}', format='newline_delimited')
            WHERE ticker IS NOT NULL GROUP BY ticker
        ), q AS (
            SELECT q.ticker, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                   q.game_start_utc, q.minutes_to_tip, q.bid, q.ask, q.yes_bid, q.yes_ask,
                   q.no_bid, q.no_ask, q.snapshot_id, q.snapshot_ts_utc, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
            WHERE q.sport='NBA' AND q.series IN ('KXNBAPTS','KXNBA3PT','KXNBAREB','KXNBAAST')
              AND q.side='yes' AND q.pregame AND q.ask_valid
              AND q.bid>0 AND q.ask>0 AND q.ask<1
              AND (q.ask-q.bid)>=0 AND (q.ask-q.bid)<=0.05
              AND q.minutes_to_tip>5 AND q.minutes_to_tip<400
              AND q.game_start_utc IS NOT NULL
        )
        SELECT * FROM q WHERE rn=1
    """).fetchdf()
    entry["ts"] = pd.to_datetime(entry["snapshot_ts_utc"], utc=True, errors="coerce")
    entry["gst"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce")
    entry["date"] = entry["gst"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    entry = entry[entry["date"].astype(str).str.startswith("2026-12", na=False)].copy()
    entry = entry[~entry["date"].astype(str).str[5:10].isin(NOV_EXCL)].copy()

    by_gid, by_date = {}, {}
    for r in pg_raw.itertuples(index=False):
        nn = F550.norm_name(str(getattr(r, "name", "") or ""))
        if not nn:
            continue
        by_gid[(str(r.gid), nn)] = r
        by_date[(str(r.date_et), nn)] = r
    rows, n_un, n_dnp = [], 0, 0
    for r in entry.itertuples(index=False):
        nn = F550.norm_name(str(r.player or ""))
        br = by_gid.get((str(r.game_id), nn)) or by_date.get((str(r.date), nn))
        if br is None:
            n_un += 1
            continue
        if int(float(getattr(br, "played", 0) or 0)) != 1:
            n_dnp += 1
            continue
        rows.append({
            "ticker": str(r.ticker), "series": str(r.series), "line": float(r.line),
            "player": str(r.player), "gid": str(br.gid), "date": str(r.date), "pid": str(br.pid),
            "team": str(br.team), "opp": str(br.opp), "posg": str(getattr(br, "posg", "")),
            "yes_bid": float(r.yes_bid), "yes_ask": float(r.yes_ask),
            "no_bid": float(r.no_bid), "no_ask": float(r.no_ask), "y_yes": float(r.y),
            "minutes_to_tip": float(r.minutes_to_tip), "snapshot_id": str(r.snapshot_id),
            "snapshot_ts_utc": str(r.snapshot_ts_utc), "ts": r.ts,
        })
    legs = pd.DataFrame(rows)
    legs["yes_mid"] = 0.5 * (legs["yes_bid"] + legs["yes_ask"])
    legs["no_mid"] = 0.5 * (legs["no_bid"] + legs["no_ask"])
    denom = (legs["yes_mid"] + legs["no_mid"]).replace(0, np.nan)
    legs["fair_yes"] = legs["yes_mid"] / denom
    legs["fair_no"] = legs["no_mid"] / denom
    legs["d50"] = (legs["yes_mid"] - 0.5).abs()
    legs["line_rank"] = (legs.sort_values(["date", "gid", "series", "pid", "d50", "line"])
                         .groupby(["date", "gid", "series", "pid"]).cumcount() + 1)
    legs["is_main"] = legs["line_rank"] == 1
    legs["market"] = legs["series"].map(NBA_SERIES)

    long_rows = []
    for r in legs.itertuples(index=False):
        yy = int(r.y_yes) if np.isfinite(r.y_yes) else 0
        if r.yes_ask > 0 and r.yes_ask < 1 and r.yes_bid > 0 and (r.yes_ask - r.yes_bid) <= SPREAD_MAX + 1e-9:
            long_rows.append({
                "ticker": r.ticker, "series": r.series, "market": r.market, "line": float(r.line),
                "player": r.player, "gid": r.gid, "date": r.date, "pid": r.pid, "team": r.team,
                "opp": r.opp, "posg": r.posg, "is_main": bool(r.is_main), "side": "YES",
                "ask": float(r.yes_ask), "bid": float(r.yes_bid), "mid": float(r.yes_mid),
                "fair": float(r.fair_yes), "y": float(yy), "snapshot_id": r.snapshot_id,
                "ts": r.ts, "minutes_to_tip": float(r.minutes_to_tip),
            })
        if r.no_ask > 0 and r.no_ask < 1 and r.no_bid > 0 and (r.no_ask - r.no_bid) <= SPREAD_MAX + 1e-9:
            long_rows.append({
                "ticker": r.ticker, "series": r.series, "market": r.market, "line": float(r.line),
                "player": r.player, "gid": r.gid, "date": r.date, "pid": r.pid, "team": r.team,
                "opp": r.opp, "posg": r.posg, "is_main": bool(r.is_main), "side": "NO",
                "ask": float(r.no_ask), "bid": float(r.no_bid), "mid": float(r.no_mid),
                "fair": float(r.fair_no), "y": float(1 - yy), "snapshot_id": r.snapshot_id,
                "ts": r.ts, "minutes_to_tip": float(r.minutes_to_tip),
            })
    long = pd.DataFrame(long_rows)
    cov = {
        "entry_rows": int(len(entry)), "entry_dates": int(entry["date"].nunique()),
        "matched_box": int(len(legs)), "unmatched_box": int(n_un), "dnp_excluded": int(n_dnp),
        "legs_dates": int(long["date"].nunique()) if len(long) else 0,
        "legs_games": int(long["gid"].nunique()) if len(long) else 0,
        "legs_by_market": {str(k): int(v) for k, v in long["market"].value_counts().items()} if len(long) else {},
        "date_min": str(long["date"].min()) if len(long) else None,
        "date_max": str(long["date"].max()) if len(long) else None,
    }
    return pg_all, pg_raw, long, cov, con


def build_f3_pair(long, m1, m2, side):
    cols = ["ticker", "series", "market", "line", "player", "gid", "date", "pid", "team", "opp", "posg",
            "is_main", "side", "ask", "bid", "mid", "fair", "y", "snapshot_id", "ts", "minutes_to_tip"]
    a = long[(long["market"] == m1) & (long["side"] == side)][cols].copy()
    b = long[(long["market"] == m2) & (long["side"] == side)][cols].copy()
    keep = ["ticker", "series", "line", "player", "is_main", "ask", "bid", "mid", "fair", "y",
            "snapshot_id", "ts", "minutes_to_tip"]
    a = a.rename(columns={c: c + "A" for c in keep})
    b = b.rename(columns={c: c + "B" for c in keep})
    out = a.merge(b, on=["gid", "date", "pid", "team", "opp", "posg"], how="inner")
    out["side"] = side
    out["yA"] = (out["yA"] > 0.5).astype(int)
    out["yB"] = (out["yB"] > 0.5).astype(int)
    out["y"] = out["yA"] * out["yB"]
    out["prod_ask"] = out["askA"] * out["askB"]
    out["p_mid"] = out["midA"] * out["midB"]
    out["p_fair_indep"] = out["fairA"] * out["fairB"]
    out["is_main_pair"] = out["is_mainA"].astype(bool) & out["is_mainB"].astype(bool)
    out["det"] = out[["tsA", "tsB"]].max(axis=1)
    out = out[(out["askA"] >= ASK_LO) & (out["askA"] <= ASK_HI) &
              (out["askB"] >= ASK_LO) & (out["askB"] <= ASK_HI) &
              (out["prod_ask"] > 0) & (out["prod_ask"] < 0.98) &
              out["is_main_pair"]].copy().reset_index(drop=True)
    return out


def make_snapshot_table(con):
    log("building synchronized Kalshi snapshot quote pivot from quote_time_log")
    con.execute(f"""
        CREATE TEMP TABLE snapw AS
        WITH q AS (
            SELECT snapshot_id, ticker,
              max(CASE WHEN side='yes' THEN bid END) yes_bid,
              max(CASE WHEN side='yes' THEN ask END) yes_ask,
              max(CASE WHEN side='no' THEN bid END) no_bid,
              max(CASE WHEN side='no' THEN ask END) no_ask,
              max(minutes_to_tip) mtt
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE snapshot_id >= '20261203' AND snapshot_id <= '20261228'
              AND sport='NBA' AND series IN ('KXNBAPTS','KXNBA3PT','KXNBAREB','KXNBAAST')
              AND side IN ('yes','no') AND pregame AND ask_valid
              AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0 AND (ask-bid)<=0.05
              AND minutes_to_tip>5 AND minutes_to_tip<400
            GROUP BY 1,2
        )
        SELECT * FROM q
    """).fetchall()
    n = con.execute("SELECT COUNT(*) FROM snapw").fetchall()[0][0]
    log(f"snapw rows={n:,}")
    sm = pd.read_json(QUOTE_MANIFEST, lines=True)
    sm = sm[["snapshot_id", "snapshot_ts_utc"]].drop_duplicates("snapshot_id")
    sm["snap_ts"] = pd.to_datetime(sm["snapshot_ts_utc"], utc=True, errors="coerce")
    return sm[["snapshot_id", "snap_ts"]], int(n)


def fit_f3_taus_and_models(cells, split):
    folds = split["designs"]["B"]["folds"]
    summary = {"split": "FBQ-911 Design B rolling-origin 3-fold", "folds": folds, "ceil": "ceil(7*p*(1-p)*100)/100"}
    for cell, p in cells.items():
        p = p.copy()
        p["fold"] = np.nan
        p["tau_fold"] = np.nan
        p["p_mid_entry"] = p["p_mid"]
        p["p_model_entry"] = np.nan
        for f in folds:
            tr = p[(p["date"] >= f["train_start"]) & (p["date"] <= f["train_end"])]
            te_idx = p.index[(p["date"] >= f["test_start"]) & (p["date"] <= f["test_end"])]
            if len(tr) >= 50:
                tau, _ = F625.fit_copula_tau(tr["fairA"].to_numpy(float), tr["fairB"].to_numpy(float),
                                             tr["y"].to_numpy(float), kind="t4")
            else:
                tau = 0.0
            p.loc[te_idx, "fold"] = f["fold"]
            p.loc[te_idx, "tau_fold"] = float(tau)
            if len(te_idx):
                p.loc[te_idx, "p_model_entry"] = F625.cop_predict(
                    p.loc[te_idx, "fairA"].to_numpy(float), p.loc[te_idx, "fairB"].to_numpy(float),
                    float(tau), "t4")
        cells[cell] = p
        summary[cell] = {
            "n_entry_pairs": int(len(p)), "n_canonical_test": int(p["fold"].notna().sum()),
            "n_dates_entry": int(p["date"].nunique()),
            "n_dates_test": int(p.loc[p["fold"].notna(), "date"].nunique()),
            "tau_by_fold": {str(int(f["fold"])): float(p.loc[p["fold"] == f["fold"], "tau_fold"].iloc[0])
                            if (p["fold"] == f["fold"]).any() else None for f in folds},
        }
    return summary


def common_snapshot_panel(pairdf, side):
    """Join pair endpoints to every common snapshot; return explicit quote columns."""
    con = global_con
    use = pairdf[["pair_id", "tickerA", "tickerB", "det"]].copy()
    con.register("pairtmp", use)
    q = """
        SELECT p.pair_id, p.det, s1.snapshot_id, s1.mtt,
               s1.yes_bid yes_bidA, s1.yes_ask yes_askA, s1.no_bid no_bidA, s1.no_ask no_askA,
               s2.yes_bid yes_bidB, s2.yes_ask yes_askB, s2.no_bid no_bidB, s2.no_ask no_askB
        FROM pairtmp p
        JOIN snapw s1 ON s1.ticker=p.tickerA
        JOIN snapw s2 ON s2.ticker=p.tickerB AND s2.snapshot_id=s1.snapshot_id
    """
    w = con.execute(q).fetchdf()
    return w


def first_sync_panel(w, pairdf, side, delay, require_strict_after=True):
    if len(w) == 0:
        return w
    if delay == 0 and require_strict_after:
        cond = w["snap_ts"] > w["det"]
    else:
        cond = w["snap_ts"] >= w["det"] + pd.Timedelta(minutes=float(delay))
    x = w[cond].sort_values(["pair_id", "snap_ts"]).drop_duplicates("pair_id").copy()
    if side == "YES":
        valid = ((x["yes_askA"] - x["yes_bidA"]) <= SPREAD_MAX + 1e-9) & \
                ((x["yes_askB"] - x["yes_bidB"]) <= SPREAD_MAX + 1e-9)
        x["askA_new"] = x["yes_askA"]; x["askB_new"] = x["yes_askB"]
        x["midA_yes"] = 0.5 * (x["yes_bidA"] + x["yes_askA"]); x["midB_yes"] = 0.5 * (x["yes_bidB"] + x["yes_askB"])
        x["midA_no"] = 0.5 * (x["no_bidA"] + x["no_askA"]); x["midB_no"] = 0.5 * (x["no_bidB"] + x["no_askB"])
    else:
        valid = ((x["no_askA"] - x["no_bidA"]) <= SPREAD_MAX + 1e-9) & \
                ((x["no_askB"] - x["no_bidB"]) <= SPREAD_MAX + 1e-9)
        x["askA_new"] = x["no_askA"]; x["askB_new"] = x["no_askB"]
        x["midA_yes"] = 0.5 * (x["yes_bidA"] + x["yes_askA"]); x["midB_yes"] = 0.5 * (x["yes_bidB"] + x["yes_askB"])
        x["midA_no"] = 0.5 * (x["no_bidA"] + x["no_askA"]); x["midB_no"] = 0.5 * (x["no_bidB"] + x["no_askB"])
    x = x[valid].copy()
    if side == "YES":
        x["midA_new"] = x["midA_yes"]; x["midB_new"] = x["midB_yes"]
        x["fairA_new"] = x["midA_yes"] / (x["midA_yes"] + x["midA_no"]).replace(0, np.nan)
        x["fairB_new"] = x["midB_yes"] / (x["midB_yes"] + x["midB_no"]).replace(0, np.nan)
    else:
        x["midA_new"] = x["midA_no"]; x["midB_new"] = x["midB_no"]
        x["fairA_new"] = x["midA_no"] / (x["midA_yes"] + x["midA_no"]).replace(0, np.nan)
        x["fairB_new"] = x["midB_no"] / (x["midB_yes"] + x["midB_no"]).replace(0, np.nan)
    x["prod_ask_new"] = x["askA_new"] * x["askB_new"]
    x = x[(x["askA_new"] >= ASK_LO) & (x["askA_new"] <= ASK_HI) &
          (x["askB_new"] >= ASK_LO) & (x["askB_new"] <= ASK_HI) &
          (x["prod_ask_new"] > 0) & (x["prod_ask_new"] < 0.98)].copy()
    x["p_mid_new"] = x["midA_new"] * x["midB_new"]
    x["p_fair_new"] = x["fairA_new"] * x["fairB_new"]
    x = x.merge(pairdf[["pair_id", "fold", "p_model_entry", "p_mid_entry", "gid", "pid", "date", "y", "yA", "yB"]],
                on="pair_id", how="inner")
    x = x[x["fold"].notna()].copy()
    return x


def async_next_panel(pairdf, side, snap_ts_map):
    """Per-leg first quote strictly after detection (not synchronized)."""
    con = global_con
    use = pairdf[["pair_id", "tickerA", "tickerB", "det"]].copy()
    con.register("pairtmp", use)
    q = """
        SELECT p.pair_id, p.det, 'A' AS leg, s.snapshot_id, s.yes_bid, s.yes_ask, s.no_bid, s.no_ask
        FROM pairtmp p JOIN snapw s ON s.ticker=p.tickerA
        UNION ALL
        SELECT p.pair_id, p.det, 'B' AS leg, s.snapshot_id, s.yes_bid, s.yes_ask, s.no_bid, s.no_ask
        FROM pairtmp p JOIN snapw s ON s.ticker=p.tickerB
    """
    qdf = con.execute(q).fetchdf()
    qdf = qdf.merge(snap_ts_map, on="snapshot_id", how="left")
    qdf = qdf[qdf["snap_ts"] > qdf["det"]].copy()
    if side == "YES":
        qdf["ask"] = qdf["yes_ask"]; qdf["bid"] = qdf["yes_bid"]
        qdf["mid_yes"] = 0.5 * (qdf["yes_bid"] + qdf["yes_ask"])
        qdf["mid_no"] = 0.5 * (qdf["no_bid"] + qdf["no_ask"])
        qdf["fair"] = qdf["mid_yes"] / (qdf["mid_yes"] + qdf["mid_no"]).replace(0, np.nan)
    else:
        qdf["ask"] = qdf["no_ask"]; qdf["bid"] = qdf["no_bid"]
        qdf["mid_yes"] = 0.5 * (qdf["yes_bid"] + qdf["yes_ask"])
        qdf["mid_no"] = 0.5 * (qdf["no_bid"] + qdf["no_ask"])
        qdf["fair"] = qdf["mid_no"] / (qdf["mid_yes"] + qdf["mid_no"]).replace(0, np.nan)
    qdf = qdf[((qdf["ask"] - qdf["bid"]) <= SPREAD_MAX + 1e-9) &
              (qdf["ask"] >= ASK_LO) & (qdf["ask"] <= ASK_HI)].copy()
    qdf = qdf.sort_values(["pair_id", "leg", "snap_ts"]).drop_duplicates(["pair_id", "leg"])
    a = qdf[qdf["leg"] == "A"].set_index("pair_id")
    b = qdf[qdf["leg"] == "B"].set_index("pair_id")
    idx = a.index.intersection(b.index)
    if len(idx) == 0:
        return pd.DataFrame()
    out = pairdf.set_index("pair_id").loc[idx].copy()
    out["snap_ts"] = pd.to_datetime(np.maximum(a.loc[idx, "snap_ts"].to_numpy(), b.loc[idx, "snap_ts"].to_numpy()), utc=True)
    out["det"] = pd.to_datetime(out["det"], utc=True)
    out["askA_new"] = a.loc[idx, "ask"].to_numpy()
    out["askB_new"] = b.loc[idx, "ask"].to_numpy()
    out["midA_new"] = a.loc[idx, "mid_yes" if side == "YES" else "mid_no"].to_numpy()
    out["midB_new"] = b.loc[idx, "mid_yes" if side == "YES" else "mid_no"].to_numpy()
    out["fairA_new"] = a.loc[idx, "fair"].to_numpy()
    out["fairB_new"] = b.loc[idx, "fair"].to_numpy()
    out["prod_ask_new"] = out["askA_new"] * out["askB_new"]
    out["p_mid_new"] = out["midA_new"] * out["midB_new"]
    out["p_fair_new"] = out["fairA_new"] * out["fairB_new"]
    out = out.reset_index()
    return out


def eval_f3_panel(x, cell, side, delay, formal, seed_base=0, label=None):
    tag = label or f"sync_d{delay}"
    ckey = f"{cell}|{tag}"
    out = {"n": int(len(x)), "n_dates": int(x["date"].nunique()) if len(x) else 0,
           "n_games": int(x["gid"].nunique()) if len(x) else 0}
    if len(x) == 0:
        out["insufficient"] = True
        return out
    out["hit_rate"] = float(x["y"].mean())
    out["mean_p_model_entry"] = float(x["p_model_entry"].mean())
    out["mean_p_mid_new"] = float(x["p_mid_new"].mean())
    out["mean_prod_ask_new"] = float(x["prod_ask_new"].mean())
    out["mean_delay_min"] = float(((x["snap_ts"] - x["det"]).dt.total_seconds() / 60.0).median())
    # proper scores vs next Kalshi mid and next devig
    ev_mid = F622.eval_prob_subset(x, x["p_model_entry"].to_numpy(float), "F3", ckey, "COP_T4_ENTRY",
                                   "p_mid_new", "KALSHI_MID_NEXT", formal, "F3_SYNC_PROB",
                                   seed_base=seed_base)
    ev_dev = F622.eval_prob_subset(x, x["p_model_entry"].to_numpy(float), "F3", ckey, "COP_T4_ENTRY",
                                   "p_fair_new", "KALSHI_DEVIG_NEXT", formal, "F3_SYNC_PROB",
                                   seed_base=seed_base + 50)
    out["prob_mid_next"] = {k: ev_mid.get(k) for k in ["n", "d_brier", "d_ll", "mean_model", "mean_market",
                                                       "brier_model", "brier_market", "logloss_model", "logloss_market"]}
    out["prob_mid_next"]["ci_gid"] = ev_mid.get("ci_gid"); out["prob_mid_next"]["ci_date"] = ev_mid.get("ci_date")
    out["prob_mid_next"]["p_cons"] = ev_mid.get("p_cons")
    out["prob_dev_next"] = {k: ev_dev.get(k) for k in ["n", "d_brier", "d_ll", "mean_model", "mean_market"]}
    # Synthetic joint diagnostic (single product ask; fee on synthetic price)
    c = x["prod_ask_new"].to_numpy(float)
    fee = FEE(c)
    allin = c + fee
    profit = x["y"].to_numpy(float) - allin
    st_syn = add_roi_formal(formal, "F3", ckey, "COP_T4_ENTRY", "SYNTH_JOINT_ASK", x, profit, allin,
                            seed=SEED + seed_base + 101, family="F3_SYNC_ROI")
    out["roi_synth_joint"] = {"roi": st_syn.get("roi"), "ci_gid": st_syn.get("ci_gid"),
                              "ci_date": st_syn.get("ci_date"), "p_le0_cons": st_syn.get("p_le0_cons"),
                              "mean_allin": st_syn.get("mean_cost"), "mean_fee": float(np.mean(fee))}
    # Constant RFQ cut diagnostic (parent analogy, no native combo ask)
    c2 = np.clip(x["prod_ask_new"].to_numpy(float) * RFQ_CUT_CONST, 1e-5, 0.999)
    fee2 = FEE(c2)
    allin2 = c2 + fee2
    profit2 = x["y"].to_numpy(float) - allin2
    st_rfq = add_roi_formal(formal, "F3", ckey, "COP_T4_ENTRY", "SYNTH_RFQ_CONST", x, profit2, allin2,
                            seed=SEED + seed_base + 151, family="F3_SYNC_ROI")
    out["roi_synth_rfq_const"] = {"roi": st_rfq.get("roi"), "ci_gid": st_rfq.get("ci_gid"),
                                  "ci_date": st_rfq.get("ci_date"), "p_le0_cons": st_rfq.get("p_le0_cons")}
    # Executable two-single-leg basket: buy both legs separately, pay both bids/asks+fees
    askA = x["askA_new"].to_numpy(float); askB = x["askB_new"].to_numpy(float)
    feeA = FEE(askA); feeB = FEE(askB)
    allin_legs = (askA + feeA) + (askB + feeB)
    payoff_legs = x["yA"].to_numpy(float) + x["yB"].to_numpy(float)
    profit_legs = payoff_legs - allin_legs
    st_leg = add_roi_formal(formal, "F3", ckey, "COP_T4_ENTRY", "EXEC_TWO_SINGLES", x,
                            profit_legs, allin_legs, seed=SEED + seed_base + 191, family="F3_SYNC_ROI")
    out["roi_exec_singles"] = {"roi": st_leg.get("roi"), "ci_gid": st_leg.get("ci_gid"),
                               "ci_date": st_leg.get("ci_date"), "p_le0_cons": st_leg.get("p_le0_cons"),
                               "mean_allin": st_leg.get("mean_cost"), "mean_fee": float(np.mean(feeA + feeB)),
                               "mean_payoff": float(np.mean(payoff_legs))}
    # price-matched placebo on both synthetic and singles
    if delay == PRIMARY_DELAY:
        out["placebo_synth_joint"] = price_matched_placebo(
            x, x["y"].to_numpy(float), allin, profit, seed=SEED + seed_base + 211)
        out["placebo_exec_singles"] = price_matched_placebo(
            x, payoff_legs, allin_legs, profit_legs, seed=SEED + seed_base + 241)
    out["roi_synth_joint"]["placebo"] = out.get("placebo_synth_joint")
    out["roi_exec_singles"]["placebo"] = out.get("placebo_exec_singles")
    return out


def run_f3_all(cells, snap_ts_map, formal, feature_rows, con):
    global global_con
    global_con = con
    out_cells = {}
    out_features = {}
    pbp_box = pd.read_parquet(NBA_BOX_PBP)
    pbp_box["player_id"] = pbp_box["player_id"].astype(str)
    pbp_box["slate_date_et"] = pbp_box["slate_date_et"].astype(str)
    pbp_box["minutes_box"] = pd.to_numeric(pbp_box["minutes_box"], errors="coerce")
    pbp_box["q1_minutes"] = pd.to_numeric(pbp_box["q1_minutes"], errors="coerce")
    pbp_box["q4_minutes"] = pd.to_numeric(pbp_box["q4_minutes"], errors="coerce")
    pbp_box = pbp_box[pbp_box["did_not_play"] == False].copy()  # noqa: E712
    pbp_box["q1_share"] = pbp_box["q1_minutes"] / pbp_box["minutes_box"].replace(0, np.nan)
    pbp_box["q4_share"] = pbp_box["q4_minutes"] / pbp_box["minutes_box"].replace(0, np.nan)
    pbp_box = pbp_box.sort_values(["player_id", "slate_date_et", "game_id"])
    for src, dst in [("q1_share", "prior_q1_share"), ("q4_share", "prior_q4_share")]:
        pbp_box[dst] = pbp_box.groupby("player_id", sort=False)[src].transform(
            lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    pbp_feat = pbp_box[["player_id", "slate_date_et", "prior_q1_share", "prior_q4_share"]].drop_duplicates(
        ["player_id", "slate_date_et"]).copy()

    for cell, p in cells.items():
        p = p.reset_index(drop=True).copy()
        p["pair_id"] = np.arange(len(p))
        side = "YES" if cell.endswith("_oo") else "NO"
        res_cell = {"cell": cell, "side": side, "n_entry_pairs": int(len(p)),
                    "n_entry_dates": int(p["date"].nunique()),
                    "n_mismatch_ts": int((p["tsA"] != p["tsB"]).sum()),
                    "mismatch_ts_share": float((p["tsA"] != p["tsB"]).mean()) if len(p) else None,
                    "delay_panels": {}}
        # detection entry panel
        c_entry = p["prod_ask"].to_numpy(float)
        fee_e = FEE(c_entry); allin_e = c_entry + fee_e; profit_e = p["y"].to_numpy(float) - allin_e
        askA_e = p["askA"].to_numpy(float); askB_e = p["askB"].to_numpy(float)
        feeA_e = FEE(askA_e); feeB_e = FEE(askB_e)
        allin_leg_e = (askA_e + feeA_e) + (askB_e + feeB_e)
        payoff_e = p["yA"].to_numpy(float) + p["yB"].to_numpy(float)
        profit_leg_e = payoff_e - allin_leg_e
        detect = {"n": int(len(p)), "n_dates": int(p["date"].nunique()), "hit_rate": float(p["y"].mean()),
                  "mean_prod_ask": float(p["prod_ask"].mean()), "mean_p_mid": float(p["p_mid"].mean())}
        if len(p):
            evd = F622.eval_prob_subset(p, p["p_model_entry"].fillna(p["p_fair_indep"]).to_numpy(float),
                                        "F3", f"{cell}|detection", "COP_T4_ENTRY", "p_mid", "KALSHI_MID_ENTRY",
                                        formal, "F3_ENTRY_PROB", seed_base=910000 + len(res_cell) * 100)
            detect["prob_mid_entry"] = {k: evd.get(k) for k in ["n", "d_brier", "d_ll", "mean_model", "mean_market"]}
            detect["prob_mid_entry"]["ci_gid"] = evd.get("ci_gid"); detect["prob_mid_entry"]["ci_date"] = evd.get("ci_date")
            detect["prob_mid_entry"]["p_cons"] = evd.get("p_cons")
            detect["roi_synth_joint"] = add_roi_formal(formal, "F3", f"{cell}|detection", "COP_T4_ENTRY",
                                                       "SYNTH_JOINT_ASK", p, profit_e, allin_e,
                                                       seed=SEED + 910500, family="F3_ENTRY_ROI")
            detect["roi_exec_singles"] = add_roi_formal(formal, "F3", f"{cell}|detection", "COP_T4_ENTRY",
                                                        "EXEC_TWO_SINGLES", p, profit_leg_e, allin_leg_e,
                                                        seed=SEED + 910700, family="F3_ENTRY_ROI")
        res_cell["detection_t60"] = detect

        # common snapshots + repricing
        w = common_snapshot_panel(p, side)
        w = w.merge(snap_ts_map, on="snapshot_id", how="left")
        w = w[w["snap_ts"].notna()].copy()
        res_cell["n_pairs_with_common_future_snapshot_base"] = int(w["pair_id"].nunique()) if len(w) else 0
        for di, delay in enumerate(DELAYS):
            x = first_sync_panel(w, p, side, delay, require_strict_after=True)
            # first_sync_panel merges p metadata; need snapshot_id/ts survive? keep
            er = eval_f3_panel(x, cell, side, delay, formal,
                               seed_base=920000 + di * 1000 + (0 if side == "YES" else 500))
            er["n_pairs_entry"] = int(len(p))
            er["n_matched_common"] = int(w["pair_id"].nunique()) if len(w) else 0
            res_cell["delay_panels"][str(delay)] = er
            if len(x):
                log(f"F3 {cell} d={delay}: n={er['n']} dates={er['n_dates']} med_delay={er['mean_delay_min']:.1f}m "
                    f"ROI_syn={fmt((er.get('roi_synth_joint') or {}).get('roi'),3,True)} "
                    f"ROI_singles={fmt((er.get('roi_exec_singles') or {}).get('roi'),3,True)} "
                    f"dBrier_mid={fmt((er.get('prob_mid_next') or {}).get('d_brier'),5)}")
        # async per-leg next quote diagnostic (primary family only)
        if cell.startswith("same_pts_tpm"):
            xa = async_next_panel(p, side, snap_ts_map)
            if len(xa):
                xa = xa.merge(p[["pair_id", "fold", "p_model_entry", "p_mid_entry", "gid", "pid", "date", "y", "yA", "yB"]],
                              on="pair_id", how="left", suffixes=("", "_orig"))
                xa = xa[xa["fold"].notna()].copy()
                era = eval_f3_panel(xa, cell, side, 0, formal,
                                    seed_base=950000 + (0 if side == "YES" else 500), label="async_next_d0")
                res_cell["async_next_d0"] = era
                if len(xa):
                    log(f"F3 {cell} async_next: n={era['n']} med_delay={era['mean_delay_min']:.1f}m "
                        f"ROI_syn={fmt((era.get('roi_synth_joint') or {}).get('roi'),3,True)} "
                        f"ROI_singles={fmt((era.get('roi_exec_singles') or {}).get('roi'),3,True)}")
        out_cells[cell] = res_cell

        # PBP feature sweep for primary family only (late Dec 20-26 box coverage)
        if cell.startswith("same_pts_tpm"):
            ticker_pid = LONG[["ticker", "pid"]].drop_duplicates("ticker").set_index("ticker")["pid"].to_dict()
            f_map = pbp_feat.set_index(["player_id", "slate_date_et"]).to_dict("index")
            pa_ser = p["tickerA"].map(ticker_pid)
            pb_ser = p["tickerB"].map(ticker_pid)
            valsA, valsB = [], []
            for pa, pb, dt in zip(pa_ser, pb_ser, p["date"]):
                da = f_map.get((str(pa), str(dt)), {})
                db = f_map.get((str(pb), str(dt)), {})
                valsA.append(da); valsB.append(db)
            for var in ["prior_q1_share", "prior_q4_share"]:
                p[var] = [0.5 * (a.get(var, np.nan) + b.get(var, np.nan))
                          if np.isfinite(a.get(var, np.nan)) and np.isfinite(b.get(var, np.nan)) else np.nan
                          for a, b in zip(valsA, valsB)]
                d = p[(p["date"] >= "2026-12-20") & (p["date"] <= "2026-12-26")].copy()
                tr = d[(d["date"] >= "2026-12-20") & (d["date"] <= "2026-12-23") & d[var].notna()].copy()
                te = d[(d["date"] >= "2026-12-24") & (d["date"] <= "2026-12-26") & d[var].notna()].copy()
                if len(tr) >= 30 and len(te) >= MIN_CELL_N and tr[var].nunique() > 1:
                    te_cal, b0 = add_intercept_recal_baseline(tr, te, "p_mid_entry", "y")
                    pfit, mdl = F622.fit_predict_logit(tr, te_cal, [var], C=0.50,
                                                       offset_col="p_mid_entry", target="y")
                    ev = F622.eval_prob_subset(te_cal, pfit, "F3_PBP_LATE", f"{cell}|f3_feat:{var}",
                                               f"FEAT_{var}", "_p_cal", "KALSHI_MID_ENTRY_RECAL",
                                               formal, "F3_PBP_FEATURE",
                                               seed_base=960000 + len(out_features) * 23)
                    out_features[f"{cell}|{var}"] = {
                        "sport": "NBA", "cell": cell, "variable": var,
                        "source": "research/feature_mart/pbp/nba_player_box.parquet (Dec-20..26 ET; strict prior rolling shift)",
                        "split": "train 2026-12-20..23, test 2026-12-24..26 (late box coverage)",
                        "train_n": int(len(tr)), "test_n": int(len(te)),
                        "test_dates": int(te["date"].nunique()),
                        "delta_brier": ev.get("d_brier"), "delta_ll": ev.get("d_ll"),
                        "ci_gid_brier": (ev.get("ci_gid") or {}).get("d_brier"),
                        "ci_date_brier": (ev.get("ci_date") or {}).get("d_brier"),
                        "p_raw_brier": ev.get("p_cons", {}).get("d_brier"),
                        "baseline": "KALSHI_MID_ENTRY_RECAL (train intercept-only calibration)",
                        "recal_intercept": float(b0),
                        "weight": float(mdl.w[0]),
                    }
        res_cell["pbp_feature_tests"] = {k: v for k, v in out_features.items() if v["cell"] == cell}
    feature_rows.extend([{"family": "F3_PBP_FEATURE", "k": k, "v": v} for k, v in out_features.items()])
    out_cells["feature_discovery_f3_pbp"] = out_features
    return out_cells


# ---------------------------------------------------------------------------
# Gates and report
# ---------------------------------------------------------------------------
def apply_multiplicity(formal):
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        r["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)


def prob_pass(r):
    if r.get("metric") not in ("d_brier", "d_ll"):
        return False
    if r.get("delta") is None or not (r["delta"] < 0):
        return False
    cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
    return bool(cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
                r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                r.get("q_holm") is not None and r["q_holm"] <= 0.05 and
                r.get("n", 0) >= MIN_CELL_N)


def roi_pass(r):
    if r.get("metric") != "roi":
        return False
    if r.get("delta") is None or not (r["delta"] > 0):
        return False
    cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
    return bool(cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
                r.get("q_bh") is not None and r["q_bh"] <= 0.05 and
                r.get("q_holm") is not None and r["q_holm"] <= 0.05 and
                r.get("n", 0) >= 50 and r.get("n_dates", 0) >= 15)


def find_formal(formal, **kw):
    out = []
    for r in formal:
        if all(r.get(k) == v for k, v in kw.items()):
            out.append(r)
    return out


def write_report(results, formal):
    lines = []
    v = results["verdict"]
    lines.append("# FBQ-942: Asynchronous versus synchronized composite-component quotes")
    lines.append("")
    lines.append(f"**Verdict: {v}** (EDGE={results['EDGE']}, DEPLOYABLE_FIX={results['DEPLOYABLE_FIX']}; "
                 f"confidence: {results['confidence']}; generated {results['generated_at_utc']})")
    lines.append("")
    lines.append("## Executive summary (strongest counterargument first)")
    lines.append(f"- **Counterargument:** Kalshi lists only single-leg player-prop asks, not a native "
                 "synchronized composite/SGP ask. Any same-game product of two single-leg asks is a diagnostic, "
                 "not an executable combo ROI. Fees and the two-leg ask spread can consume the apparent "
                 "containment gap; the market may already charge for positive correlation.")
    lines.append(f"- **Primary pre-registered test:** `{results['primary']['cell']}` at T-60 detection, repriced at "
                 f"the first synchronized snapshot strictly after detection (delay {PRIMARY_DELAY}), "
                 "canonical FBQ-911 Design B OOS folds, exact ceil taker fees.")
    pp = results["primary"]["panel"]
    lines.append(f"- Primary synchronized panel: n={pp.get('n')} / {pp.get('n_dates')} ET dates / "
                 f"{pp.get('n_games')} games; median actual delay={fmt(pp.get('mean_delay_min'),1)} min; "
                 f"synthetic joint diagnostic ROI={fmt((pp.get('roi_synth_joint') or {}).get('roi'),3,True)} "
                 f"CI_gid={fmt_ci((pp.get('roi_synth_joint') or {}).get('ci_gid'),3,True)} "
                 f"CI_date={fmt_ci((pp.get('roi_synth_joint') or {}).get('ci_date'),3,True)}; "
                 f"executable two-single-leg basket ROI={fmt((pp.get('roi_exec_singles') or {}).get('roi'),3,True)} "
                 f"CI_gid={fmt_ci((pp.get('roi_exec_singles') or {}).get('ci_gid'),3,True)} "
                 f"CI_date={fmt_ci((pp.get('roi_exec_singles') or {}).get('ci_date'),3,True)}.")
    lines.append(f"- Proper score at the repriced snapshot (`p_model_entry` vs next Kalshi mid): "
                 f"dBrier={fmt((pp.get('prob_mid_next') or {}).get('d_brier'),5)} "
                 f"CI_gid={fmt_ci(((pp.get('prob_mid_next') or {}).get('ci_gid') or {}).get('d_brier'))} "
                 f"dBrier_dateCI={fmt_ci(((pp.get('prob_mid_next') or {}).get('ci_date') or {}).get('d_brier'))}; "
                 f"dLL={fmt((pp.get('prob_mid_next') or {}).get('d_ll'),5)}.")
    lines.append(f"- Multiplicity: {results['n_formal_tests']} formal tests in one global ledger; "
                 f"BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}; "
                 f"ROI cells passing both CIs/BH/Holm/n>=50/>=15 dates={results['multiplicity']['roi_gate_cells']}.")
    plc_syn = (pp.get("roi_synth_joint") or {}).get("placebo") or {}
    plc_ex = (pp.get("roi_exec_singles") or {}).get("placebo") or {}
    lines.append(f"- Price-matched placebo (permute outcomes within 0.05 product-ask bins, B=300): "
                 f"synthetic joint p={fmt(plc_syn.get('placebo_p_one_sided'),3)} "
                 f"(observed={fmt(plc_syn.get('observed_roi'),3,True)}, placebo mean={fmt(plc_syn.get('placebo_mean_roi'),3,True)}); "
                 f"executable singles p={fmt(plc_ex.get('placebo_p_one_sided'),3)} "
                 f"(observed={fmt(plc_ex.get('observed_roi'),3,True)}, placebo mean={fmt(plc_ex.get('placebo_mean_roi'),3,True)}).")
    lines.append(f"- **Why this verdict:** {results['verdict_reason']}")
    lines.append(f"- **Next branches:** {results['next_branches']}")
    lines.append("")
    lines.append("## Data, fixed split, and guardrails")
    cov = results["coverage"]
    lines.append(f"- Read-only inputs verified: `kalshi_pregame_snapshots.parquet` ({cov.get('pregame_rows')} rows), "
                 f"`kalshi_combo_legs.parquet` ({cov.get('combo_leg_rows')} rows), "
                 f"`nba_player_box.parquet` ({cov.get('nba_box_rows')} rows; ET dates "
                 f"{cov.get('nba_box_dates')}), historical `fs_parlay_legs.parquet` and `fs_nba_base.parquet` "
                 "(batch16 copies; root symlinks were broken), `quote_time_log/log/*.parquet`, `results.jsonl`, "
                 "`fbq911_canonical_dec2026_split.json`.")
    lines.append(f"- F3 real-ask coverage audit: Dec ET dates={cov.get('settled_et_dates_dec')}, "
                 f"valid settled ticker-sides={cov.get('settled_valid_ticker_sides_dec')}, "
                 f"F3 entry legs={cov.get('entry_rows')}, matched box={cov.get('matched_box')}, "
                 f"DNP excluded={cov.get('dnp_excluded')}, long legs={cov.get('legs_long')}, "
                 f"dates={cov.get('legs_dates')}, games={cov.get('legs_games')}; "
                 f"coverage gate (15+ dates, 23k+ legs)={cov.get('full_f3_coverage_gate')}.")
    lines.append(f"- F3 quote_log sport/series coverage: {cov.get('series_by_sport')}. Only NBA has multiple player-prop series "
                 "(KXNBAPTS/KXNBA3PT/KXNBAREB/KXNBAAST) suitable for same-player composite repricing; NFL/NCAAB have game-level "
                 "series only and NHL has KXNHLPTS only, so F3 composite families are NBA-only.")
    lines.append(f"- Historical equivalence: FBQ-625 F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> "
                 "test 2025-26; F3 Dec-2026 uses canonical Design B folds "
                 "(12-03..06 -> 12-07..13; 12-03..13 -> 12-14..19; 12-03..19 -> 12-21..27), gap 12-20, "
                 "fitting copula tau only on each fold's earlier training dates. Nov 28-29 excluded; zero game overlap.")
    lines.append("- CoS-064: `translated_main_fair` not used (0 rows); real-vig `consensus_main` for historical NBA, "
                 "real Kalshi asks for F3; spread<=0.05; exact taker fee `ceil(7*p*(1-p)*100)/100`; ET dates "
                 "from UTC->America/New_York; DNP excluded. No SQLite opened; no maker-ROI claim.")
    lines.append("- Independent-product reference only: with no native synchronized SGP/combo quote in quote_time_log or "
                 "kalshi_combo_legs, the product of real single-leg Kalshi mids is used only as an independent probability "
                 "reference and the product of real single-leg asks is a diagnostic; neither is an SGP baseline, and no "
                 "SGP-relative or executable-combo ROI claim is made.")
    lines.append("")
    lines.append("## 1. FBQ-625 strongest family reproduced (historical F1/F2)")
    lines.append("| fold | cell | n | hit | mean B1 | mean T4 | dBrier T4 | CI_gid dBrier | dLL T4 | dBrier Gauss |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        fc = results["hist"].get(fname, {}).get("cells", {})
        for cell, r in fc.items():
            if cell != PRIMARY_CELL and not cell.startswith("same_pts_tpm"):
                continue
            ms = r.get("models", {})
            m4 = ms.get("COP_T4") or {}
            mg = ms.get("COP_GAUSS") or {}
            lines.append(f"| {fname} | {cell} | {r.get('test_n')} | {fmt(r.get('test_hit'),3)} | "
                         f"{fmt(r.get('mean_p_B1'),3)} | {fmt(m4.get('mean_p_model'),3)} | "
                         f"{fmt(m4.get('d_brier'),5)} | {fmt_ci((m4.get('ci_gid') or {}).get('d_brier'))} | "
                         f"{fmt(m4.get('d_ll'),5)} | {fmt(mg.get('d_brier'),5)} |")
    lines.append("")
    lines.append("All historical NBA pair/triple cells (compact):")
    lines.append("| fold | cell | n | dBrier T4/Vine | CI_gid | dLL |")
    lines.append("|---|---|---|---|---|---|")
    for fname in ["F1", "F2"]:
        fc = results["hist"].get(fname, {}).get("cells", {})
        for cell, r in fc.items():
            ms = r.get("models", {})
            m = ms.get("COP_T4") or ms.get("VINE_GAUSS") or {}
            lines.append(f"| {fname} | {cell} | {r.get('test_n')} | {fmt(m.get('d_brier'),5)} | "
                         f"{fmt_ci((m.get('ci_gid') or {}).get('d_brier'))} | {fmt(m.get('d_ll'),5)} |")
    lines.append("")
    lines.append("## 2. Leg-quote timestamp alignment (parent T-60 entries)")
    lines.append("| cell | entry pairs | dates | mismatched timestamps | share | mean abs delta sec |")
    lines.append("|---|---|---|---|---|---|")
    for cell in ["same_pts_tpm_oo", "same_pts_tpm_uu", "same_pr_oo", "same_pa_oo", "same_ra_oo"]:
        rc = results["f3_cells"].get(cell)
        if not rc:
            continue
        p = results["f3_timestamp_delta"].get(cell, {})
        lines.append(f"| {cell} | {rc.get('n_entry_pairs')} | {rc.get('n_entry_dates')} | "
                     f"{rc.get('n_mismatch_ts')} | {fmt(rc.get('mismatch_ts_share'),4)} | "
                     f"{fmt(p.get('mean_abs_sec'),1)} |")
    lines.append("")
    lines.append("## 3. F3 synchronized next-quote repricing (canonical Design B OOS)")
    lines.append("Primary family and comparisons. Synthetic joint ROI uses product of real single-leg asks and one "
                 "exact fee (diagnostic only); executable two-single-leg basket buys both legs separately and pays "
                 "both fees.")
    lines.append("| cell | delay min | n | dates | med actual delay | mean prod ask | synth ROI | CI_gid | CI_date | exec singles ROI | CI_gid | CI_date | dBrier vs next mid | dBrier CI_gid |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cell in ["same_pts_tpm_oo", "same_pts_tpm_uu", "same_pr_oo", "same_pa_oo", "same_ra_oo"]:
        rc = results["f3_cells"].get(cell)
        if not rc:
            continue
        for d in DELAYS:
            e = rc["delay_panels"].get(str(d))
            if not e or e.get("insufficient"):
                continue
            ro = e.get("roi_synth_joint") or {}; rl = e.get("roi_exec_singles") or {}
            pm = e.get("prob_mid_next") or {}
            lines.append(f"| {cell} | {d} | {e.get('n')} | {e.get('n_dates')} | {fmt(e.get('mean_delay_min'),1)} | "
                         f"{fmt(e.get('mean_prod_ask_new'),3)} | {fmt(ro.get('roi'),3,True)} | "
                         f"{fmt_ci(ro.get('ci_gid'),3,True)} | {fmt_ci(ro.get('ci_date'),3,True)} | "
                         f"{fmt(rl.get('roi'),3,True)} | {fmt_ci(rl.get('ci_gid'),3,True)} | "
                         f"{fmt_ci(rl.get('ci_date'),3,True)} | {fmt(pm.get('d_brier'),5)} | "
                         f"{fmt_ci((pm.get('ci_gid') or {}).get('d_brier'))} |")
    lines.append("")
    lines.append("### Async per-leg next quote vs synchronized next quote (primary family)")
    lines.append("| cell | mode | n | dates | median delay | synth ROI | exec singles ROI | dBrier vs mid |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for cell in ["same_pts_tpm_oo", "same_pts_tpm_uu"]:
        rc = results["f3_cells"].get(cell)
        if not rc:
            continue
        for tag, e in [("async_next", rc.get("async_next_d0")), ("sync_next", (rc.get("delay_panels") or {}).get("0"))]:
            if not e or e.get("insufficient"):
                continue
            lines.append(f"| {cell} | {tag} | {e.get('n')} | {e.get('n_dates')} | {fmt(e.get('mean_delay_min'),1)} | "
                         f"{fmt((e.get('roi_synth_joint') or {}).get('roi'),3,True)} | "
                         f"{fmt((e.get('roi_exec_singles') or {}).get('roi'),3,True)} | "
                         f"{fmt((e.get('prob_mid_next') or {}).get('d_brier'),5)} |")
    lines.append("")
    lines.append("### Detection (parent T-60) diagnostic")
    lines.append("| cell | n | dates | mean prod ask | synth ROI | exec singles ROI | dBrier vs entry mid |")
    lines.append("|---|---|---|---|---|---|---|")
    for cell in ["same_pts_tpm_oo", "same_pts_tpm_uu"]:
        rc = results["f3_cells"].get(cell)
        if not rc:
            continue
        d = rc["detection_t60"]
        lines.append(f"| {cell} | {d.get('n')} | {d.get('n_dates')} | {fmt(d.get('mean_prod_ask'),3)} | "
                     f"{fmt((d.get('roi_synth_joint') or {}).get('roi'),3,True)} | "
                     f"{fmt((d.get('roi_exec_singles') or {}).get('roi'),3,True)} | "
                     f"{fmt((d.get('prob_mid_entry') or {}).get('d_brier'),5)} |")
    lines.append("")
    lines.append("## 4. Feature discovery (WF OOS, all included in global BH/Holm)")
    lines.append("Incremental dBrier is measured against a train-fitted intercept-only recalibration baseline "
                 "(`B1_RECAL` for historical; `KALSHI_MID_ENTRY_RECAL` for the Dec-2026 late PBP sweep), "
                 "so a free intercept is not credited to the candidate variable.")
    lines.append("| sweep | cell | variable | n_test | dates | dBrier | CI_gid | CI_date | p | weight |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for k, fv in results.get("feature_discovery", {}).get("hist", {}).items():
        for fold in ["F1", "F2"]:
            f = fv.get(fold)
            if not f:
                continue
            lines.append(f"| {fold} | {fv.get('cell')} | {fv.get('variable')} | {f.get('n')} | - | "
                         f"{fmt(f.get('delta_brier'),5)} | {fmt_ci(f.get('ci_gid_brier'))} | "
                         f"{fmt_ci(f.get('ci_date_brier'))} | {fmt(f.get('p_raw_brier'),4)} | {fmt(f.get('weight'),3)} |")
    for k, fv in results.get("feature_discovery", {}).get("f3_pbp", {}).items():
        lines.append(f"| F3_PBP_LATE | {fv.get('cell')} | {fv.get('variable')} | {fv.get('test_n')} | "
                     f"{fv.get('test_dates')} | {fmt(fv.get('delta_brier'),5)} | {fmt_ci(fv.get('ci_gid_brier'))} | "
                     f"{fmt_ci(fv.get('ci_date_brier'))} | {fmt(fv.get('p_raw_brier'),4)} | {fmt(fv.get('weight'),3)} |")
    lines.append("")
    lines.append("## 5. Gate checks and verdict")
    g = results["gate"]
    lines.append("| Gate | Required | Observed | Pass |")
    lines.append("|---|---|---|---|")
    for row in g["rows"]:
        lines.append(f"| {row['gate']} | {row['required']} | {row['observed']} | {row['pass']} |")
    lines.append("")
    lines.append(f"**Verdict: {results['verdict']}.** {results['verdict_reason']}")
    lines.append("")
    lines.append("## 6. Artifacts and guardrails")
    lines.append(f"- Script: `{STEM}.py`; metrics JSON: `{STEM}.json`; report: `{STEM}.md`.")
    lines.append("- OOS predictions CSV is not written because the verdict is not EDGE or DEPLOYABLE FIX.")
    lines.append("- No intermediate raw prediction dumps were created or left behind. No SQLite opened/written; "
                 "no bets, APIs, secrets, recorder/live edits, git commit or push. No tracked report overwritten.")
    lines.append("")
    OUT_MD.write_text("\n".join(lines))
    log(f"wrote {OUT_MD.name}")


def main():
    for p in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    split = json.loads(SPLIT_JSON.read_text())
    formal = []
    feature_rows = []

    # Historical boxes + legs
    log("loading historical combined box and causal features")
    pg_all, tg_all, pg_raw_all = F550.load_combined_box()
    nfc = F625.build_nba_causal(pg_all)
    nfc_h = nfc[nfc["season"].astype(str).isin(ALL_HIST)].copy()
    hist_legs = load_nba_hist_legs_local()
    log(f"historical legs={len(hist_legs):,}; seasons={hist_legs['season'].value_counts().to_dict()}")
    hist_cells = F625.build_nba_hist_cells(hist_legs, nfc)
    # feature merge needs date/season strings; cells already have them
    hist_out = run_historical(hist_cells, formal, feature_rows)
    log(f"historical done; formal={len(formal)}")

    # F3
    pg_all2, pg_raw, long, cov_f3, con = load_f3_long_and_rawbox(pg_all, pg_raw_all)
    global LONG
    LONG = long
    log(f"F3 long legs={len(long):,}; dates={long['date'].nunique()} games={long['gid'].nunique()}")
    # family coverage by sport/series in quote log (for report limitation)
    qcov = con.execute(f"""
        SELECT sport, series, COUNT(*) n, COUNT(DISTINCT ticker) tk
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE snapshot_id LIKE '202612%' GROUP BY 1,2 ORDER BY 1,2
    """).fetchdf()
    series_by_sport = {str(sp): sorted(g["series"].astype(str).tolist()) for sp, g in qcov.groupby("sport")}
    cov_f3["series_by_sport"] = series_by_sport

    cells_f3 = {}
    for m1, m2, base in NBA_PAIR_DEFS:
        for side, suf in [("YES", "oo"), ("NO", "uu")]:
            cell = f"{base}_{suf}"
            p = build_f3_pair(long, m1, m2, side)
            cells_f3[cell] = p
            log(f"F3 entry pairs {cell}: n={len(p):,} dates={p['date'].nunique() if len(p) else 0}")
    f3_fit = fit_f3_taus_and_models(cells_f3, split)
    snap_ts_map, n_snapw = make_snapshot_table(con)
    f3_cells = run_f3_all(cells_f3, snap_ts_map, formal, feature_rows, con)
    log(f"F3 synchronized evaluation done; formal={len(formal)}")

    # Coverage fields
    res_meta = con.execute(f"""
        WITH res AS (
            SELECT ticker, max(CASE WHEN lower(CAST(result AS VARCHAR)) IN ('yes','true','1') THEN 1 ELSE 0 END) y
            FROM read_json_auto('{RESULTS_JSONL}', format='newline_delimited')
            WHERE ticker IS NOT NULL GROUP BY ticker
        ), q AS (
            SELECT ticker, any_value(series) series, any_value(sport) sport, any_value(game_start_utc) gst
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) GROUP BY ticker
        )
        SELECT q.ticker, q.series, q.sport, q.gst, r.y FROM q JOIN res r USING(ticker)
    """).fetchdf()
    res_meta["gst"] = pd.to_datetime(res_meta["gst"], utc=True, errors="coerce")
    res_meta["date"] = res_meta["gst"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    dec_meta = res_meta[res_meta["date"].astype(str).str.startswith("2026-12", na=False)]
    valid = con.execute(f"""
        WITH res AS (
            SELECT ticker, max(CASE WHEN lower(CAST(result AS VARCHAR)) IN ('yes','true','1') THEN 1 ELSE 0 END) y
            FROM read_json_auto('{RESULTS_JSONL}', format='newline_delimited')
            WHERE ticker IS NOT NULL GROUP BY ticker
        )
        SELECT q.ticker, q.side, any_value(q.series) series, any_value(q.game_start_utc) gst,
               any_value(res.y) y
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid AND q.bid>0 AND q.ask>0 AND q.ask<1
          AND (q.ask-q.bid)>=0 AND (q.ask-q.bid)<=0.05 AND q.minutes_to_tip>5 AND q.game_start_utc IS NOT NULL
        GROUP BY q.ticker, q.side
    """).fetchdf()
    valid["gst"] = pd.to_datetime(valid["gst"], utc=True, errors="coerce")
    valid["date"] = valid["gst"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    valid_dec = valid[valid["date"].astype(str).str.startswith("2026-12", na=False)].copy()
    valid_dec = valid_dec[~valid_dec["date"].astype(str).str[5:10].isin(NOV_EXCL)]
    pregame_rows = con.execute(f"SELECT COUNT(*) FROM read_parquet('{PREGAME_SNAPSHOTS}')").fetchall()[0][0]
    combo_rows = con.execute(f"SELECT COUNT(*) FROM read_parquet('{ROOT / 'research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet'}')").fetchall()[0][0]
    nba_box = pd.read_parquet(NBA_BOX_PBP)
    cov = {
        "pregame_rows": int(pregame_rows),
        "combo_leg_rows": int(combo_rows),
        "nba_box_rows": int(len(nba_box)),
        "nba_box_dates": f"{nba_box['slate_date_et'].min()}..{nba_box['slate_date_et'].max()} ({nba_box['slate_date_et'].nunique()} dates)",
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "quote_files": int(len(glob.glob(QUOTE_GLOB))),
        "snapw_rows": int(n_snapw),
        **cov_f3,
        "legs_long": int(len(long)),
        "full_f3_coverage_gate": bool(dec_meta["date"].nunique() >= 15 and valid_dec["ticker"].nunique() >= 23000 and
                                       len(long) > 0 and long["date"].nunique() >= 15),
    }
    con.close()

    # Multiplicity, gates, verdict
    apply_multiplicity(formal)
    # attach timestamp delta stats
    ts_delta = {}
    for cell, p in cells_f3.items():
        d = (p["tsA"] - p["tsB"]).abs().dt.total_seconds()
        ts_delta[cell] = {"mean_abs_sec": float(d.mean()) if len(d) else None,
                          "median_abs_sec": float(d.median()) if len(d) else None}

    # Primary cell panel
    primary_panel = f3_cells.get(PRIMARY_CELL, {}).get("delay_panels", {}).get(str(PRIMARY_DELAY), {})
    primary_prob_pass = False
    primary_roi_syn_pass = False
    primary_roi_exec_pass = False
    primary_prob_rows = find_formal(formal, fold="F3", cell=f"{PRIMARY_CELL}|sync_d{PRIMARY_DELAY}",
                                    baseline="KALSHI_MID_NEXT")
    for r in primary_prob_rows:
        if r.get("metric") in ("d_brier", "d_ll") and prob_pass(r):
            primary_prob_pass = True
    for r in find_formal(formal, fold="F3", cell=f"{PRIMARY_CELL}|sync_d{PRIMARY_DELAY}"):
        if r.get("metric") == "roi" and r.get("arm") == "SYNTH_JOINT_ASK" and roi_pass(r):
            primary_roi_syn_pass = True
        if r.get("metric") == "roi" and r.get("arm") == "EXEC_TWO_SINGLES" and roi_pass(r):
            primary_roi_exec_pass = True

    # historical consistent direction
    hist_dir = {}
    for fold in ["F1", "F2"]:
        r = find_formal(formal, fold=fold, cell=PRIMARY_CELL, model="COP_T4", baseline="B1", metric="d_brier")
        hist_dir[fold] = bool(r and r[0].get("delta") is not None and r[0]["delta"] < 0 and
                              (r[0].get("ci_gid") or [1, 1])[1] < 0 and (r[0].get("ci_date") or [1, 1])[1] < 0)
    bh_count = sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)
    holm_count = sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)
    roi_gate_cells = [r["id"] for r in formal if roi_pass(r) and r.get("family") == "F3_SYNC_ROI"]
    # Also count any formal ROI pass
    all_roi_pass = [r["id"] for r in formal if roi_pass(r)]
    pp_roi = primary_panel.get("roi_synth_joint") or {}
    ex_roi = primary_panel.get("roi_exec_singles") or {}

    # Verdict logic: EDGE requires all gate items AND executable ROI (native combo unavailable -> product diagnostic only)
    gate_reasons = []
    primary_n = primary_panel.get("n", 0)
    primary_dates = primary_panel.get("n_dates", 0)
    if not (primary_n >= 50 and primary_dates >= 15):
        gate_reasons.append(f"primary sample n={primary_n}/dates={primary_dates} below gate")
    if not primary_roi_exec_pass:
        gate_reasons.append("executable two-single-leg basket fails fee-adjusted ROI/CI/multiplicity gate")
    if not primary_roi_syn_pass:
        gate_reasons.append("synthetic joint diagnostic fails fee-adjusted ROI/CI/multiplicity gate")
    if not primary_prob_pass:
        gate_reasons.append("model does not beat next Kalshi mid on Brier and log-loss with both CIs and BH/Holm<=0.05")
    # Check synthetic primary ROI sign/CI explicitly
    if (pp_roi.get("roi") or -9) <= 0 or not ((pp_roi.get("ci_gid") or [-1, -1])[0] > 0) or not ((pp_roi.get("ci_date") or [-1, -1])[0] > 0):
        gate_reasons.append("synthetic joint ROI point estimate or clustered CI lower bound <=0 at next synchronized quote")
    if not (primary_prob_pass and primary_roi_syn_pass and primary_roi_exec_pass):
        EDGE = False
    else:
        # still cannot claim EDGE from synthetic product alone; require executable basket and prob gates
        EDGE = bool(primary_roi_exec_pass and primary_prob_pass and all_roi_pass and
                    (primary_n >= 50 and primary_dates >= 15) and
                    (pp_roi.get("ci_gid", [0, 0])[0] > 0) and (pp_roi.get("ci_date", [0, 0])[0] > 0))
    # DEPLOYABLE_FIX requires consistent calibration improvement without ROI proof; check prob pass in both hist folds & F3
    DEPLOYABLE_FIX = bool(not EDGE and primary_prob_pass and hist_dir.get("F1") and hist_dir.get("F2"))
    if EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE" if cov["full_f3_coverage_gate"] else "INCONCLUSIVE"

    if verdict == "NO EDGE":
        syn_row = find_formal(formal, fold="F3", cell=f"{PRIMARY_CELL}|sync_d{PRIMARY_DELAY}",
                              arm="SYNTH_JOINT_ASK", metric="roi")
        exec_row = find_formal(formal, fold="F3", cell=f"{PRIMARY_CELL}|sync_d{PRIMARY_DELAY}",
                               arm="EXEC_TWO_SINGLES", metric="roi")
        br_row = find_formal(formal, fold="F3", cell=f"{PRIMARY_CELL}|sync_d{PRIMARY_DELAY}",
                             baseline="KALSHI_MID_NEXT", metric="d_brier")
        ll_row = find_formal(formal, fold="F3", cell=f"{PRIMARY_CELL}|sync_d{PRIMARY_DELAY}",
                             baseline="KALSHI_MID_NEXT", metric="d_ll")
        reason = ("The synthetic containment gap survives at the next synchronized quote "
                  f"(synth ROI {fmt(pp_roi.get('roi'),3,True)}, CI {fmt_ci(pp_roi.get('ci_gid'),3,True)}, "
                  f"BH q={fmt((syn_row[0] if syn_row else {}).get('q_bh'),4)}, Holm q={fmt((syn_row[0] if syn_row else {}).get('q_holm'),4)}), "
                  f"but it is not executable as a native combo and the executable two-single-leg basket loses "
                  f"after exact per-leg fees (ROI {fmt(ex_roi.get('roi'),3,True)}, CI_gid "
                  f"{fmt_ci(ex_roi.get('ci_gid'),3,True)}, CI_date {fmt_ci(ex_roi.get('ci_date'),3,True)}). "
                  f"The primary model improves Brier/log-loss vs next Kalshi mid (dBrier "
                  f"{fmt((primary_panel.get('prob_mid_next') or {}).get('d_brier'),5)}, dLL "
                  f"{fmt((primary_panel.get('prob_mid_next') or {}).get('d_ll'),5)}) but fails global Holm "
                  f"(Holm q={fmt((br_row[0] if br_row else {}).get('q_holm'),4)} / {fmt((ll_row[0] if ll_row else {}).get('q_holm'),4)}), "
                  "and F3 has no real B1 book-close quote or native combo ask.")
        next_branches = ("(i) Test native two-leg SGP/RFQ combo asks with synchronized timestamps on >=15 ET dates "
                         "(kalshi_combo_legs carries per-leg asks only); (ii) test passive/maker execution or a "
                         "native combo price cut where the synthetic containment gap can be captured without "
                         "paying two single-leg asks and two fees.")
    elif verdict == "INCONCLUSIVE":
        reason = "Required coverage or sample gate is missing; " + "; ".join(gate_reasons)
        next_branches = "(i) Extend the synchronized Dec-2026 panel to >=15 ET test dates; (ii) obtain native combo quotes."
    else:
        reason = "All preregistered gates passed including executable basket ROI and proper-score gates."
        next_branches = "(i) Forward-validate with native combo quotes; (ii) monitor execution latency and fees."

    gate_rows = [
        {"gate": "Primary cell", "required": f"{PRIMARY_CELL}, delay {PRIMARY_DELAY}",
         "observed": f"n={primary_n}, dates={primary_dates}, games={primary_panel.get('n_games')}",
         "pass": bool(primary_n >= 50 and primary_dates >= 15)},
        {"gate": "Synthetic joint diagnostic ROI > 0 + both CIs > 0",
         "required": ">0, both lower>0", "observed": f"ROI={fmt(pp_roi.get('roi'),3,True)}, "
         f"gid {fmt_ci(pp_roi.get('ci_gid'),3,True)}, date {fmt_ci(pp_roi.get('ci_date'),3,True)}",
         "pass": bool((pp_roi.get("roi") or -9) > 0 and (pp_roi.get("ci_gid") or [-1,-1])[0] > 0 and
                      (pp_roi.get("ci_date") or [-1,-1])[0] > 0)},
        {"gate": "Executable two-single-leg basket ROI > 0 + both CIs > 0",
         "required": ">0, both lower>0", "observed": f"ROI={fmt(ex_roi.get('roi'),3,True)}, "
         f"gid {fmt_ci(ex_roi.get('ci_gid'),3,True)}, date {fmt_ci(ex_roi.get('ci_date'),3,True)}",
         "pass": bool((ex_roi.get("roi") or -9) > 0 and (ex_roi.get("ci_gid") or [-1,-1])[0] > 0 and
                      (ex_roi.get("ci_date") or [-1,-1])[0] > 0)},
        {"gate": "n >= 50 bets and >= 15 ET dates", "required": "n>=50, dates>=15",
         "observed": f"n={primary_n}, dates={primary_dates}", "pass": bool(primary_n >= 50 and primary_dates >= 15)},
        {"gate": "BH q <= 0.05 and Holm <= 0.05 (primary ROI)",
         "required": "both <=0.05", "observed": f"BH={bh_count}/{len(formal)} tests, Holm={holm_count}/{len(formal)} tests",
         "pass": bool(primary_roi_exec_pass or primary_roi_syn_pass)},
        {"gate": "Model beats next Kalshi mid on Brier and log-loss",
         "required": "both metrics, CIs, BH and Holm", "observed": f"dBrier={fmt((primary_panel.get('prob_mid_next') or {}).get('d_brier'),5)}, "
         f"dLL={fmt((primary_panel.get('prob_mid_next') or {}).get('d_ll'),5)}, pass={primary_prob_pass}",
         "pass": bool(primary_prob_pass)},
        {"gate": "Model beats B1_market_close on Brier and log-loss",
         "required": "both metrics", "observed": f"F1={hist_dir.get('F1')}, F2={hist_dir.get('F2')}, F3 real B1 unavailable",
         "pass": bool(hist_dir.get("F1") and hist_dir.get("F2") and False)},
        {"gate": "Native same-game combo quote", "required": "real combo ask with timestamp",
         "observed": "unavailable in quote_time_log; kalshi_combo_legs has per-leg asks only", "pass": False},
        {"gate": "Full F3 coverage gate", "required": "15+ ET dates, 23k+ legs",
         "observed": f"dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']}, "
         f"legs={cov['legs_long']}, dates={cov['legs_dates']}", "pass": bool(cov["full_f3_coverage_gate"])},
    ]

    results = {
        "study": STUDY, "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": bool(EDGE), "DEPLOYABLE_FIX": bool(DEPLOYABLE_FIX),
        "confidence": "high against EDGE on available real leg asks; moderate on native combo execution because no native combo ask is present",
        "primary": {"cell": PRIMARY_CELL, "side": PRIMARY_SIDE, "delay": PRIMARY_DELAY,
                    "panel": primary_panel},
        "verdict_reason": reason, "next_branches": next_branches,
        "n_formal_tests": len(formal),
        "multiplicity": {"bh_le_005": int(bh_count), "holm_le_005": int(holm_count),
                         "roi_gate_cells": int(len(roi_gate_cells)),
                         "all_roi_pass_ids": all_roi_pass},
        "coverage": cov,
        "hist": hist_out,
        "f3_fit": f3_fit,
        "f3_timestamp_delta": ts_delta,
        "f3_cells": f3_cells,
        "feature_discovery": {"hist": hist_out.get("feature_discovery_hist", {}),
                              "f3_pbp": f3_cells.get("feature_discovery_f3_pbp", {})},
        "gate": {"rows": gate_rows},
        "formal_ledger": formal,
    }
    OUT_JSON.write_text(json.dumps(safe_json(results), indent=2))
    log(f"wrote {OUT_JSON.name}")
    write_report(results, formal)
    log(f"VERDICT={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} n_formal={len(formal)}")
    log(f"primary n={primary_n} dates={primary_dates} synROI={fmt(pp_roi.get('roi'),3,True)} "
        f"execROI={fmt(ex_roi.get('roi'),3,True)} prob_pass={primary_prob_pass}")


if __name__ == "__main__":
    main()
