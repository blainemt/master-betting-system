#!/usr/bin/env python3
"""FBQ-833: MLB 2027 Right-tail ceiling YES T9:
Pitcher strikeout ceilings (CSW%, Stuff+ proxy, opponent whiff, umpire zone)
and batter total-bases/HR ceilings (barrel rate, fly-ball pitcher, park,
temperature, wind) with a data gate.

Research only. Read-only derived parquets / JSON / read-only SQLite audit
(?mode=ro). No bets, no APIs, no recorder changes, no secrets, no git push.
All new files stay under research/freebuff_runs/ (fbq833_work temp files are
deleted after frozen_evaluator/blind_recompute).

CoS-064 guardrails:
  1. Zero translated_main_fair (fair==ask) zero-vig rows in any ROI/EDGE claim.
     MLB has 0 rows in fs_parlay_legs and 0 rows in data/odds_hist.db (audited).
     F1/F2 have no local real-vig MLB prop market baseline -> marked
     INCONCLUSIVE (required field absent). F3 pitcher K uses real Kalshi
     KXMLBKS 2026 pre-tip bid/ask (2026 season, 184 ET dates, spread<=0.05),
     exact ceil taker fee, DNP excluded. Batter TB/HR have no local market
     prices -> market gate INCONCLUSIVE / forward-shadow pending.
  2. ET slate_date from UTC game_utc -> America/New_York everywhere; Nov 28-29
     excluded. Global Dec-2026 quote_time_log + results.jsonl audited: MLB
     legs=0 (MLB offseason), so the Dec-2026 secondary forward check is
     INCONCLUSIVE; the 2026 KXMLBKS panel is the local MLB Kalshi real panel.
  3. No maker-ROI claim: shadow_sim.parquet has 0 MLB rows; maker_fill_simulator
     not applicable (no MLB shadow quotes).
"""
from __future__ import annotations

import ast
import glob
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, gammaln
from scipy.stats import nbinom, skew

T0 = time.time()
STUDY = "FBQ-833"
STEM = "fbq833_rt_mlb2027_pitcher_k_batter_power_right_tail_ceiling_yes_data_gate"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "fbq833_work"
W529 = HERE / "fbq529_work"
SC = W529 / "sc_agg"
W530 = HERE / "fbq530_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = ROOT / "data/odds_hist.db"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
MLB_DATA = ROOT / "research/mlb_specialist/data"
MLB_SAMPLES = ROOT / "research/mlb_specialist/samples"

ET = ZoneInfo("America/New_York")
SEASONS = [2023, 2024, 2025, 2026]
BAT_SEASONS = [2023, 2024, 2025]
SEED = 8332026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
MIN_CELL_N = 50

BASE_RATES = dict(
    k_pa=0.22, bb_pa=0.085, whiff_swing=0.245, csw_pitch=0.28,
    called_pitch=0.155, zone_share=0.47, oz_called=0.145, iz_called=0.46,
    xwoba_pa=0.315, hard_bbe=0.39, barrel_bbe=0.075, velo=93.2,
    same_hand=0.55,
)
LEAGUE_INIT = dict(
    pitches=80000.0, swing=37600.0, whiff=9212.0, called=12400.0,
    inzone=37600.0, oz_pitch=42400.0, oz_called=6148.0,
    iz_pitch=37600.0, iz_called=17296.0, pa=20800.0, k=4576.0,
    bb=1768.0, hbp=0.0, bbe=14000.0, hard=5460.0, barrel=1050.0,
    xwoba=6552.0, wden=20800.0, velo_w=93.2 * 40000.0, velo_p=40000.0,
    starts=2000.0, bf=48000.0, outs=36000.0,
)
AGG_KEYS = list(LEAGUE_INIT.keys())

TESTS = []      # formal test battery
SWEEPS = []     # candidate sweep diagnostic family (own BH/Holm)
LOG_LINES = []


def log(msg):
    line = f"[{time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


def nrm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace(".", "").replace("'", "")
    return re.sub(r"[^a-z ]", "", s).strip()


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.integer, int)) and not isinstance(o, bool):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def shr(num, den, prior, k):
    num = float(num) if np.isfinite(num) else 0.0
    den = float(den) if np.isfinite(den) else 0.0
    return (num + k * float(prior)) / (den + k) if (den + k) > 0 else float(prior)


def rate(num, den, prior):
    return float(num) / float(den) if den and np.isfinite(den) and den > 0 else float(prior)


def parse_wind(w):
    if not isinstance(w, str) or not w.strip():
        return np.nan, ""
    m = re.match(r"\s*(\d+)\s*mph,?\s*(.*)", w.strip())
    if not m:
        return np.nan, w.strip()
    return float(m.group(1)), m.group(2).strip()


def wind_out_from_dir(d):
    dl = (d or "").lower()
    if "out" in dl:
        return 1.0
    if "in from" in dl or dl.startswith("in"):
        return -1.0
    return 0.0


def venue_norm(v):
    s = re.sub(r"\s+", " ", str(v).strip().lower())
    s = s.replace("angel stadium of anaheim", "angel stadium")
    return s


def kalshi_fee(price, rate_=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate_ * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        idx = order[rank]
        val = p[idx] * n / (rank + 1)
        prev = min(prev, val)
        q[idx] = min(prev, 1.0)
    return q


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank in range(n):
        idx = order[rank]
        val = p[idx] * (n - rank)
        prev = max(prev, val)
        q[idx] = min(prev, 1.0)
    return q


# ---------------------------------------------------------------------------
# LEAGUE RATES / AGG HELPERS
# ---------------------------------------------------------------------------
def league_rates(L):
    return dict(
        k_pa=L["k"] / L["pa"],
        bb_pa=L["bb"] / L["pa"],
        whiff_swing=L["whiff"] / max(L["swing"], 1.0),
        csw_pitch=(L["called"] + L["whiff"]) / max(L["pitches"], 1.0),
        called_pitch=L["called"] / max(L["pitches"], 1.0),
        zone_share=L["inzone"] / max(L["pitches"], 1.0),
        oz_called=L["oz_called"] / max(L["oz_pitch"], 1.0),
        oz_called_rate=L["oz_called"] / max(L["oz_pitch"], 1.0),
        iz_called_rate=L["iz_called"] / max(L["iz_pitch"], 1.0),
        iz_called=L["iz_called"] / max(L["iz_called"] + 1e-9, 1.0),
        xwoba_pa=L["xwoba"] / max(L["wden"], 1.0),
        hard_bbe=L["hard"] / max(L["bbe"], 1.0),
        barrel_bbe=L["barrel"] / max(L["bbe"], 1.0),
        velo=L["velo_w"] / max(L["velo_p"], 1.0),
        bf_start=L["bf"] / max(L["starts"], 1.0),
    )


def zero_agg():
    return {k: 0.0 for k in AGG_KEYS}


def add_agg(dst, src):
    for k in AGG_KEYS:
        dst[k] += float(src.get(k, 0.0) or 0.0)


def sum_recs(recs):
    out = {}
    for k in AGG_KEYS:
        out[k] = float(sum(r.get(k, 0.0) or 0.0 for r in recs))
    return out


# ---------------------------------------------------------------------------
# NB2 REGRESSION (analytic gradient) + SURVIVAL + SCALER
# ---------------------------------------------------------------------------
def fit_nb2(X, y, offset, lam=2.0, maxiter=1000):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    offset = np.asarray(offset, dtype=float)
    n, p = X.shape
    mean_y = max(y.mean(), 0.05)
    mean_off = np.exp(offset).mean()
    a0 = math.log(max(mean_y / max(mean_off, 1e-6), 1e-4))
    theta0 = np.concatenate([[a0], np.zeros(p), [math.log(0.15)]])

    def nll_jac(theta):
        a = theta[0]
        b = theta[1:-1]
        la = theta[-1]
        la_c = float(np.clip(la, -8.0, 2.0))
        alpha = math.exp(la_c)
        r = 1.0 / alpha
        eta = np.clip(offset + a + X @ b, -8.0, 4.0)
        mu = np.exp(eta)
        ll = (gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
              + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu)))
        pen = 0.5 * lam * float(b @ b)
        nll = -float(ll.sum()) + pen
        d_eta = -(y - mu) / (1.0 + alpha * mu)
        g_b = X.T @ d_eta + lam * b
        g_a = float(d_eta.sum())
        dig = digamma(y + r) - digamma(r)
        g_la = float(np.sum(r * (dig + np.log(r / (r + mu)))
                            - (y - mu) / (1.0 + alpha * mu)))
        if la != la_c:
            g_la = 0.0
        grad = np.concatenate([[g_a], g_b, [g_la]])
        return nll, grad

    bounds = [(None, None)] + [(None, None)] * p + [(-8.0, 2.0)]
    res = minimize(nll_jac, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-5})
    theta = res.x
    return {"a": float(theta[0]), "b": theta[1:-1].copy(),
            "log_alpha": float(np.clip(theta[-1], -8.0, 2.0)),
            "alpha": float(math.exp(np.clip(theta[-1], -8.0, 2.0))),
            "success": bool(res.success), "nit": int(res.nit), "nll": float(res.fun)}


def prep_scaler(X):
    X = np.asarray(X, dtype=float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xi = np.where(np.isfinite(X), X, med)
    mu = Xi.mean(axis=0)
    sd = Xi.std(axis=0)
    floor = np.maximum(1e-4, 0.02 * np.maximum(np.abs(mu), 0.05))
    sd = np.where(sd > floor, sd, floor)
    return {"med": med, "mu": mu, "sd": sd}


def apply_scaler(X, sc):
    X = np.asarray(X, dtype=float)
    Xi = np.where(np.isfinite(X), X, sc["med"])
    Z = (Xi - sc["mu"]) / sc["sd"]
    return np.clip(Z, -5.0, 5.0)


def nb2_mu(model, Xs, offset):
    eta = np.clip(np.asarray(offset) + model["a"] + Xs @ model["b"], -6.0, 3.0)
    return np.exp(eta)


def nb2_survival(mu, alpha, ks):
    ks = np.asarray(ks, dtype=float)
    r = 1.0 / max(alpha, 1e-8)
    p = r / (r + np.asarray(mu, dtype=float))
    return nbinom.sf(ks - 1.0, r, p)


def train_nb2(df_train, cols, y_col, off_col, lam=2.0, off_clip=(8.0, 36.0)):
    X = df_train[cols].to_numpy(dtype=float)
    y = df_train[y_col].to_numpy(dtype=float)
    off = np.log(np.clip(df_train[off_col].to_numpy(dtype=float), off_clip[0], off_clip[1]))
    sc = prep_scaler(X)
    Xs = apply_scaler(X, sc)
    model = fit_nb2(Xs, y, off, lam=lam)
    model["cols"] = list(cols)
    model["scaler"] = sc
    model["n_train"] = int(len(df_train))
    model["y_mean"] = float(y.mean())
    return model


def predict_nb2(df, model, off_col, off_clip=(8.0, 36.0)):
    X = df[model["cols"]].to_numpy(dtype=float)
    Xs = apply_scaler(X, model["scaler"])
    off = np.log(np.clip(df[off_col].to_numpy(dtype=float), off_clip[0], off_clip[1]))
    mu = nb2_mu(model, Xs, off)
    return mu, model["alpha"]


# ---------------------------------------------------------------------------
# CLUSTER BOOTSTRAP HELPERS (B=2000)
# ---------------------------------------------------------------------------
def boot_mean_gain_by_cluster(gain, clusters, B=B_BOOT, seed=0):
    gain = np.asarray(gain, dtype=float)
    clusters = np.asarray(clusters)
    if len(gain) == 0:
        return dict(n=0, mean=None, ci95=[None, None], p_one_sided=None, n_clusters=0)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    c_sum = np.bincount(codes, weights=gain, minlength=C)
    c_cnt = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_cnt
    den = np.where(den > 0, den, np.nan)
    boots = (W @ c_sum) / den
    boots = boots[np.isfinite(boots)]
    return dict(
        n=int(len(gain)), mean=float(gain.mean()),
        ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        p_one_sided=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
        n_clusters=int(C),
    )


def boot_roi_by_cluster(profit, cost, clusters, B=B_BOOT, seed=0):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    clusters = np.asarray(clusters)
    if len(profit) == 0 or cost.sum() <= 0:
        return dict(n=0, roi=None, roi_ci95=[None, None], p_roi_le0=None,
                    n_clusters=0, avg_cost=None, hit=None, pnl_per_contract=None)
    codes, uniq = pd.factorize(clusters)
    C = len(uniq)
    p_sum = np.bincount(codes, weights=profit, minlength=C)
    c_sum = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_sum
    den = np.where(den > 0, den, np.nan)
    boots = (W @ p_sum) / den
    boots = boots[np.isfinite(boots)]
    roi = float(profit.sum() / cost.sum())
    return dict(
        n=int(len(profit)), roi=roi,
        roi_ci95=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
        p_roi_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
        n_clusters=int(C),
        avg_cost=float(cost.mean()),
        pnl_per_contract=float(profit.mean()),
    )


def add_gain_test(group, fold, variant, metric, baseline, family, z, pcol, bcol):
    y = z["y"].to_numpy(float)
    pm = np.clip(z[pcol].to_numpy(float), 1e-6, 1 - 1e-6)
    pb = np.clip(z[bcol].to_numpy(float), 1e-6, 1 - 1e-6)
    if metric == "brier":
        arr_m = (pm - y) ** 2
        arr_b = (pb - y) ** 2
    else:
        arr_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
        arr_b = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    gain = arr_b - arr_m
    for cname, ccol in [("gid", "game_pk"), ("date", "slate_date")]:
        bs = boot_mean_gain_by_cluster(gain, z[ccol].to_numpy(), B=B_BOOT, seed=SEED)
        TESTS.append(dict(
            group=group, fold=fold, variant=variant, metric=metric,
            baseline=baseline, family=family, cluster=cname, n=int(len(z)),
            model_score=float(arr_m.mean()), base_score=float(arr_b.mean()),
            gain=bs["mean"], ci_low=bs["ci95"][0], ci_high=bs["ci95"][1],
            p=bs["p_one_sided"], n_clusters=bs["n_clusters"],
        ))
    return float(arr_m.mean()), float(arr_b.mean()), gain


def add_roi_test(group, cell, fold, z, variant=None):
    if len(z) == 0:
        return None
    out = {}
    for cname, ccol in [("gid", "game_pk"), ("date", "slate_date")]:
        br = boot_roi_by_cluster(z["profit"].to_numpy(float), z["cost"].to_numpy(float),
                                 z[ccol].to_numpy(), B=B_BOOT, seed=SEED)
        rec = dict(
            group=group, cell=cell, fold=fold, variant=variant, cluster=cname,
            n=int(len(z)), player_games=int(z[["game_pk", "pitcher_id"]].drop_duplicates().shape[0])
            if {"game_pk", "pitcher_id"}.issubset(z.columns) else None,
            hit_rate=float(z["y_yes"].mean()) if "y_yes" in z.columns else None,
            mean_ask=float(z["ask"].mean()) if "ask" in z.columns else None,
            mean_fee=float(z["fee"].mean()) if "fee" in z.columns else None,
            hit_minus_ask=float(z["y_yes"].mean() - z["ask"].mean()) if "ask" in z.columns else None,
            roi=br["roi"], ci_low=br["roi_ci95"][0], ci_high=br["roi_ci95"][1],
            p=br["p_roi_le0"], n_clusters=br["n_clusters"],
            avg_cost=br["avg_cost"], pnl_per_contract=br["pnl_per_contract"],
        )
        TESTS.append(rec)
        out[cname] = rec
    return out


# ---------------------------------------------------------------------------
# DATA AUDIT
# ---------------------------------------------------------------------------
def audit_inventory():
    log("auditing MLB data inventory ...")
    inv = {}
    # mlb_specialist/data folder contents
    folders = {}
    if MLB_DATA.exists():
        for sub in sorted(os.listdir(MLB_DATA)):
            full = MLB_DATA / sub
            if full.is_dir():
                files = [str(p.relative_to(MLB_DATA)) for p in full.rglob("*") if p.is_file()]
                folders[sub] = {"n_files": len(files), "files": files[:8]}
    inv["mlb_specialist_data"] = folders
    # samples
    samples = {}
    if MLB_SAMPLES.exists():
        for p in sorted(MLB_SAMPLES.iterdir()):
            if p.is_file():
                d = {"bytes": int(p.stat().st_size)}
                if p.name == "sc.csv":
                    try:
                        df = pd.read_csv(p, usecols=lambda c: c in ("game_date", "game_pk"),
                                         low_memory=False)
                        d["rows"] = int(len(df))
                        d["cols"] = list(df.columns)
                        if "game_date" in df.columns:
                            d["date_min"] = str(df["game_date"].min())
                            d["date_max"] = str(df["game_date"].max())
                        if "game_pk" in df.columns:
                            d["games"] = int(df["game_pk"].nunique())
                    except Exception as e:
                        d["error"] = str(e)
                if p.name == "sched.json":
                    try:
                        sj = json.load(open(p))
                        d["totalGames"] = sj.get("totalGames")
                        d["dates"] = [x.get("date") for x in sj.get("dates", [])]
                    except Exception as e:
                        d["error"] = str(e)
                if p.name == "pf.csv":
                    head = p.read_text(errors="ignore")[:200].lower()
                    d["is_html"] = "<html" in head
                samples[p.name] = d
    inv["mlb_specialist_samples"] = samples

    def pstat(path, date_cols=("slate_date", "official_date", "game_date", "season")):
        try:
            df = pd.read_parquet(path)
        except Exception as e:
            return {"error": str(e)}
        out = {"rows": int(len(df)), "cols": list(df.columns)[:30]}
        for c in date_cols:
            if c in df.columns:
                if c == "season":
                    out["seasons"] = sorted([str(x) for x in df[c].dropna().unique().tolist()])[:8]
                else:
                    s = pd.to_datetime(df[c], errors="coerce")
                    if s.notna().any():
                        out[c + "_min"] = str(s.min())[:10]
                        out[c + "_max"] = str(s.max())[:10]
                        out["n_dates_" + c] = int(s.dt.date.nunique())
                break
        return out

    inv["fbq529_work"] = {}
    if W529.exists():
        for p in sorted(W529.glob("*.parquet")):
            inv["fbq529_work"][p.name] = pstat(p)
    inv["fbq529_sc_agg"] = {}
    if SC.exists():
        for p in sorted(SC.glob("*.parquet")):
            inv["fbq529_sc_agg"][p.name] = pstat(p, date_cols=("game_date",))
    inv["fbq530_work"] = {}
    if W530.exists():
        for p in sorted(W530.glob("*.parquet")):
            inv["fbq530_work"][p.name] = pstat(p)

    # fs_parlay_legs
    if FS_PARLAY.exists():
        df = pd.read_parquet(FS_PARLAY, columns=["sport", "market", "price_source"])
        inv["fs_parlay_legs"] = {
            "rows": int(len(df)),
            "sports": {str(k): int(v) for k, v in df["sport"].astype(str).value_counts().items()},
            "mlb_rows": int((df["sport"].astype(str).str.upper() == "MLB").sum()),
            "price_sources": {str(k): int(v) for k, v in df["price_source"].astype(str).value_counts().items()},
        }
    else:
        inv["fs_parlay_legs"] = {"exists": False}

    # odds_hist read-only audit
    try:
        con = sqlite3.connect("file:" + str(ODDS_HIST) + "?mode=ro", uri=True)
        cur = con.cursor()
        tabs = [r[0] for r in cur.execute("select name from sqlite_master where type='table'").fetchall()]
        od = {"tables": tabs}
        for t in ("events", "prop_lines"):
            if t in tabs:
                cols = [r[1] for r in cur.execute(f"PRAGMA table_info({t})").fetchall()]
                od[t + "_rows"] = int(cur.execute(f"select count(*) from {t}").fetchone()[0])
                if "sport" in cols:
                    od[t + "_by_sport"] = {str(a): int(b) for a, b in
                                           cur.execute(f"select sport, count(*) from {t} group by 1").fetchall()}
                    od[t + "_mlb_rows"] = int(cur.execute(
                        f"select count(*) from {t} where lower(sport) like '%mlb%' or lower(sport) like '%baseball%'"
                    ).fetchone()[0])
        con.close()
        inv["odds_hist_db"] = od
    except Exception as e:
        inv["odds_hist_db"] = {"error": str(e)}

    base = ROOT / "data/odds_api_historical/event_odds"
    inv["odds_api_historical"] = {
        "sport_dirs": sorted(os.listdir(base)) if base.exists() else [],
        "has_mlb": (base / "sport=mlb").exists(),
    }

    if SHADOW_SIM.exists():
        df = pd.read_parquet(SHADOW_SIM, columns=["sport"])
        inv["shadow_sim"] = {"rows": int(len(df)),
                             "sports": {str(k): int(v) for k, v in df["sport"].astype(str).value_counts().items()},
                             "mlb_rows": int((df["sport"].astype(str).str.upper() == "MLB").sum())}
    else:
        inv["shadow_sim"] = {"exists": False}
    inv["maker_fill_simulator_present"] = bool(MAKER_SIM.exists())

    # Dec-2026 quote_time_log + results.jsonl global coverage via duckdb (read-only parquet)
    cov = {}
    try:
        import duckdb
        con = duckdb.connect()
        g = str(QUOTE_LOG / "snap_*.parquet")
        r = con.execute(f"""
            SELECT count(*) AS rows, count(DISTINCT ticker) AS legs,
                   count(DISTINCT strftime(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York','%Y-%m-%d')) AS et_dates,
                   min(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York') AS min_et,
                   max(cast(game_start_utc as timestamptz) AT TIME ZONE 'America/New_York') AS max_et,
                   sum(CASE WHEN series LIKE 'KXMLB%' THEN 1 ELSE 0 END) AS mlb_rows
            FROM read_parquet('{g}') WHERE pregame
        """).df().to_dict("records")[0]
        bys = con.execute(f"""
            SELECT series, count(*) AS rows FROM read_parquet('{g}') WHERE pregame
            GROUP BY 1 ORDER BY 2 DESC LIMIT 25
        """).df().to_dict("records")
        n_files = len(glob.glob(str(QUOTE_LOG / "snap_*.parquet")))
        cov["quote_time_log"] = {
            "n_files": n_files, "rows": int(r["rows"]), "unique_legs": int(r["legs"]),
            "et_dates": int(r["et_dates"]), "min_et": str(r["min_et"]), "max_et": str(r["max_et"]),
            "mlb_rows": int(r["mlb_rows"] or 0),
            "top_series": {str(x["series"]): int(x["rows"]) for x in bys},
        }
    except Exception as e:
        cov["quote_time_log"] = {"error": str(e)}
    try:
        n_res = 0
        tick = set()
        mlb_res = 0
        with open(RESULTS) as fh:
            for line in fh:
                n_res += 1
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                t = str(o.get("ticker", ""))
                tick.add(t)
                if "KXMLB" in t.upper():
                    mlb_res += 1
        cov["results_jsonl"] = {"rows": n_res, "unique_tickers": len(tick), "mlb_rows": mlb_res}
    except Exception as e:
        cov["results_jsonl"] = {"error": str(e)}
    cov["full_dec2026_coverage_gate"] = bool(
        cov.get("quote_time_log", {}).get("et_dates", 0) >= 15
        and cov.get("quote_time_log", {}).get("unique_legs", 0) >= 23000
    )
    cov["mlb_dec2026_present"] = bool(cov.get("quote_time_log", {}).get("mlb_rows", 0) > 0)
    inv["dec2026_coverage"] = cov

    # local 2026 KXMLBKS derived panel audit
    try:
        q = pd.read_parquet(W529 / "kalshi_k_quotes.parquet",
                            columns=["ticker", "game_pk", "result", "floor_strike",
                                     "open_time", "close_time", "yes_bid_pre", "yes_ask_pre"])
        inv["kalshi_2026_kxmlbks_derived"] = {
            "rows": int(len(q)), "games": int(q["game_pk"].nunique()),
            "tickers": int(q["ticker"].nunique()),
            "open_min": str(q["open_time"].min()), "open_max": str(q["open_time"].max()),
            "close_min": str(q["close_time"].min()), "close_max": str(q["close_time"].max()),
            "floor_strike_min": float(q["floor_strike"].min()),
            "floor_strike_max": float(q["floor_strike"].max()),
            "results": {str(k): int(v) for k, v in q["result"].value_counts().items()},
            "source_note": "Derived by FBQ-529 fetch_candles4.py from Kalshi KXMLBKS candlesticks (research/freebuff_runs/fbq529_work/kalshi_k_quotes.parquet).",
        }
    except Exception as e:
        inv["kalshi_2026_kxmlbks_derived"] = {"error": str(e)}
    return inv


# ---------------------------------------------------------------------------
# STARTER (PITCHER K) CAUSAL FEATURE FRAME 2023-2026
# ---------------------------------------------------------------------------
def new_pstate():
    return {"career": zero_agg(), "season": {}, "last": deque(maxlen=10)}


def new_umpstate():
    return {"pitches": 0.0, "called": 0.0, "oz_called": 0.0, "oz_pitch": 0.0,
            "iz_pitch": 0.0, "iz_called": 0.0, "pa": 0.0, "k": 0.0, "bb": 0.0,
            "games": 0.0, "recent": deque(maxlen=20)}


def build_starter_features():
    log("building starter (pitcher K) causal feature frame 2023-2026 ...")
    games_all, box_all, pg_all, bg_all, ug_all = [], [], [], [], []
    for y in SEASONS:
        g = pd.read_parquet(W529 / f"games_{y}.parquet").copy()
        g["game_pk"] = pd.to_numeric(g["game_pk"], errors="coerce").astype(int)
        g["season"] = int(y)
        games_all.append(g)
        b = pd.read_parquet(W529 / f"box_starters_{y}.parquet").copy()
        b["season"] = int(y)
        b["game_pk"] = pd.to_numeric(b["game_pk"], errors="coerce").astype(int)
        box_all.append(b)
        pg = pd.read_parquet(SC / f"pg_{y}.parquet").copy()
        pg["season"] = int(y)
        pg["game_pk"] = pd.to_numeric(pg["game_pk"], errors="coerce").astype(int)
        pg_all.append(pg)
        bg = pd.read_parquet(SC / f"bg_{y}.parquet").copy()
        bg["season"] = int(y)
        bg["game_pk"] = pd.to_numeric(bg["game_pk"], errors="coerce").astype(int)
        bg_all.append(bg)
        ug = pd.read_parquet(SC / f"ug_{y}.parquet").copy()
        ug["season"] = int(y)
        ug["game_pk"] = pd.to_numeric(ug["game_pk"], errors="coerce").astype(int)
        ug_all.append(ug)

    G = pd.concat(games_all, ignore_index=True)
    B = pd.concat(box_all, ignore_index=True)
    PG = pd.concat(pg_all, ignore_index=True)
    BG = pd.concat(bg_all, ignore_index=True)
    UG = pd.concat(ug_all, ignore_index=True)
    G = G[G["game_type"].astype(str).isin(["R", "F", "D"])].copy()
    G["slate_date"] = (pd.to_datetime(G["game_utc"], utc=True, errors="coerce")
                       .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    G = G[G["slate_date"].notna()].copy()
    G = G[~G["slate_date"].str[5:].isin(list(NOV_EXCL))].copy()
    ws = G["wx_wind"].map(parse_wind)
    G["wind_mph"] = [x[0] for x in ws]
    G["wind_dir"] = [x[1] for x in ws]
    G["wind_out"] = G["wind_dir"].map(wind_out_from_dir)
    G["dome"] = (G["wx_condition"].fillna("").astype(str).str.lower()
                  .str.contains("dome|roof closed").astype(float))
    log(f"games={len(G):,} unique={G.game_pk.nunique():,} dates={G.slate_date.min()}..{G.slate_date.max()}")

    gm_by_pk = G.set_index("game_pk")[["season", "slate_date", "game_number", "venue_id", "hp_ump_id",
                                        "wx_temp_f", "wx_condition", "day_night", "wind_out", "dome",
                                        "away_id", "home_id"]].to_dict("index")

    # lineup map for team-handedness aggregates from bg
    lu_rows = []
    for r in G.itertuples():
        for col, tid in (("away_lineup", r.away_id), ("home_lineup", r.home_id)):
            s = getattr(r, col)
            if isinstance(s, str) and s.strip().startswith("["):
                try:
                    lst = ast.literal_eval(s)
                except Exception:
                    lst = []
                for b in lst:
                    try:
                        lu_rows.append((int(r.game_pk), int(b), int(tid)))
                    except Exception:
                        pass
    LU = pd.DataFrame(lu_rows, columns=["game_pk", "batter", "team_id"]).drop_duplicates()

    BG = BG.merge(G[["game_pk", "slate_date", "season"]], on="game_pk", how="left")
    BG = BG.merge(LU, on=["game_pk", "batter"], how="left")
    bgm = BG[BG["team_id"].notna()].copy()
    bgm["same_pa"] = np.where(bgm["stand"].astype(str) == bgm["p_throws"].astype(str),
                             bgm["pa"].astype(float), 0.0)
    team_daily = bgm.groupby(["slate_date", "game_pk", "team_id", "p_throws"], as_index=False).agg(
        pa=("pa", "sum"), k=("k", "sum"), whiff=("whiff", "sum"),
        swing=("swing", "sum"), pitches=("pitches", "sum"), same_pa=("same_pa", "sum"))
    team_by_date = {d: g for d, g in team_daily.groupby("slate_date")}

    UG = UG.merge(G[["game_pk", "slate_date", "hp_ump_id"]], on="game_pk", how="left")
    ug_by_date = {d: g for d, g in UG.groupby("slate_date")}

    # starter rows from box (gamesStarted >= 1)
    B = B[B["gamesStarted"].fillna(0).astype(float) >= 1].copy()
    gsel = G[["game_pk", "season", "slate_date", "game_utc", "game_number", "away_id", "home_id",
              "venue_id", "hp_ump_id", "day_night", "wx_condition", "wx_temp_f", "wind_out", "dome"]].copy()
    S = B.merge(gsel, on=["game_pk", "season"], how="left")
    S = S[S["slate_date"].notna()].copy()
    S["home_flag"] = np.where(S["side"] == "home", 1.0, 0.0)
    S["team_id"] = np.where(S["side"] == "away", S["away_id"], S["home_id"])
    S["opp_id"] = np.where(S["side"] == "away", S["home_id"], S["away_id"])
    pgcols = ["game_pk", "pitcher", "p_throws", "pitches", "velo_fb", "whiff", "swing", "called",
              "inzone", "oz_called", "oz_pitch", "iz_pitch", "iz_called", "pa", "k", "bb", "hbp",
              "bbe", "hard", "barrel", "xwoba", "wden"]
    PG2 = PG[pgcols].rename(columns={"pitcher": "pitcher_id", "pitches": "pg_pitches",
                                     "k": "k_pg", "pa": "pa_pg", "bb": "bb_pg", "hbp": "hbp_pg"})
    S = S.merge(PG2, on=["game_pk", "pitcher_id"], how="left")
    pt_map = (S.dropna(subset=["p_throws"]).groupby("pitcher_id")["p_throws"]
              .agg(lambda s: s.mode().iloc[0] if len(s) else "R").to_dict())
    S["p_throws"] = S["p_throws"].where(S["p_throws"].isin(["L", "R"]))
    S["p_throws"] = S["p_throws"].fillna(S["pitcher_id"].map(pt_map)).fillna("R")
    S = S.sort_values(["slate_date", "game_pk", "side"]).reset_index(drop=True)

    pstate = defaultdict(new_pstate)
    team_state = defaultdict(lambda: {"hands": {h: {"pa": 0.0, "k": 0.0, "whiff": 0.0,
                                                   "swing": 0.0, "same_pa": 0.0} for h in ("L", "R")},
                                     "pa": 0.0, "k": 0.0})
    ump_state = defaultdict(new_umpstate)
    park_state = defaultdict(lambda: {"pa": 0.0, "k": 0.0, "whiff": 0.0, "swing": 0.0, "pitches": 0.0})
    L = dict(LEAGUE_INIT)
    feat_rows = []

    for sd, grp in S.groupby("slate_date", sort=True):
        lr = league_rates(L)
        for row in grp.itertuples():
            gpk = int(row.game_pk)
            pid = int(row.pitcher_id)
            season = int(row.season)
            gm = gm_by_pk.get(gpk, {})
            hand = str(row.p_throws) if str(row.p_throws) in ("L", "R") else "R"
            st = pstate[pid]
            career = st["career"]
            season_agg = st["season"].get(season, zero_agg())
            prev_agg = st["season"].get(season - 1, zero_agg())
            last_recs = list(st["last"])
            last_dates = [r["slate_date"] for r in last_recs]
            recs3, recs5, recs10 = last_recs[-3:], last_recs[-5:], last_recs[-10:]
            a3, a5, a10 = sum_recs(recs3), sum_recs(recs5), sum_recs(recs10)
            Lk, Lw, Lcsw = lr["k_pa"], lr["whiff_swing"], lr["csw_pitch"]
            Lzone, Lozc, Lizc = lr["zone_share"], lr["oz_called_rate"], lr["iz_called_rate"]
            Lxw, Lhard, Lbar, Lvelo = lr["xwoba_pa"], lr["hard_bbe"], lr["barrel_bbe"], lr["velo"]
            Lbf = lr["bf_start"]
            f = {}
            f["p_k_pa_career"] = shr(career["k"], career["pa"], Lk, 100)
            f["p_k_pa_prev"] = shr(prev_agg["k"], prev_agg["pa"], f["p_k_pa_career"], 80)
            f["p_whiff_career"] = shr(career["whiff"], career["swing"], Lw, 150)
            f["p_whiff_prev"] = shr(prev_agg["whiff"], prev_agg["swing"], f["p_whiff_career"], 120)
            f["p_csw_career"] = shr(career["called"] + career["whiff"], career["pitches"], Lcsw, 200)
            f["p_csw_prev"] = shr(prev_agg["called"] + prev_agg["whiff"], prev_agg["pitches"], f["p_csw_career"], 150)
            f["p_zone_prev"] = shr(prev_agg["inzone"], prev_agg["pitches"], Lzone, 200)
            f["p_oz_called_prev"] = shr(prev_agg["oz_called"], prev_agg["oz_pitch"], Lozc, 200)
            f["p_iz_called_prev"] = shr(prev_agg["iz_called"], prev_agg["iz_pitch"], Lizc, 200)
            f["p_xwoba_career"] = shr(career["xwoba"], career["wden"], Lxw, 250)
            f["p_xwoba_prev"] = shr(prev_agg["xwoba"], prev_agg["wden"], f["p_xwoba_career"], 180)
            f["p_hard_prev"] = shr(prev_agg["hard"], prev_agg["bbe"], Lhard, 80)
            f["p_barrel_prev"] = shr(prev_agg["barrel"], prev_agg["bbe"], Lbar, 80)
            f["p_velo_prev"] = shr(prev_agg["velo_w"], prev_agg["velo_p"], Lvelo, 100)
            f["p_k_pa_s"] = shr(season_agg["k"], season_agg["pa"], f["p_k_pa_prev"], 60)
            f["p_whiff_s"] = shr(season_agg["whiff"], season_agg["swing"], f["p_whiff_prev"], 100)
            f["p_csw_s"] = shr(season_agg["called"] + season_agg["whiff"], season_agg["pitches"], f["p_csw_prev"], 120)
            f["p_zone_s"] = shr(season_agg["inzone"], season_agg["pitches"], f["p_zone_prev"], 150)
            f["p_oz_called_s"] = shr(season_agg["oz_called"], season_agg["oz_pitch"], f["p_oz_called_prev"], 150)
            f["p_iz_called_s"] = shr(season_agg["iz_called"], season_agg["iz_pitch"], f["p_iz_called_prev"], 150)
            f["p_xwoba_s"] = shr(season_agg["xwoba"], season_agg["wden"], f["p_xwoba_prev"], 150)
            f["p_hard_s"] = shr(season_agg["hard"], season_agg["bbe"], f["p_hard_prev"], 60)
            f["p_barrel_s"] = shr(season_agg["barrel"], season_agg["bbe"], f["p_barrel_prev"], 60)
            f["p_k_pa_l5"] = shr(a5["k"], a5["pa"], f["p_k_pa_s"], 30)
            f["p_k_pa_l3"] = shr(a3["k"], a3["pa"], f["p_k_pa_s"], 20)
            f["p_whiff_l5"] = shr(a5["whiff"], a5["swing"], f["p_whiff_s"], 50)
            f["p_csw_l5"] = shr(a5["called"] + a5["whiff"], a5["pitches"], f["p_csw_s"], 60)
            f["p_csw_l3"] = shr(a3["called"] + a3["whiff"], a3["pitches"], f["p_csw_s"], 40)
            f["p_oz_called_l5"] = shr(a5["oz_called"], a5["oz_pitch"], f["p_oz_called_s"], 80)
            f["p_xwoba_l5"] = shr(a5["xwoba"], a5["wden"], f["p_xwoba_s"], 60)
            f["p_hard_l5"] = shr(a5["hard"], a5["bbe"], f["p_hard_s"], 30)
            f["p_barrel_l5"] = shr(a5["barrel"], a5["bbe"], f["p_barrel_s"], 30)
            f["p_velo_l5"] = shr(a5["velo_w"], a5["velo_p"], f["p_velo_prev"], 40)
            f["p_whiff_trend"] = f["p_whiff_l5"] - f["p_whiff_s"]
            f["p_csw_trend"] = f["p_csw_l5"] - f["p_csw_s"]
            f["p_k_trend"] = f["p_k_pa_l5"] - f["p_k_pa_s"]
            f["p_velo_trend"] = f["p_velo_l5"] - f["p_velo_prev"]
            n5, n3, n10 = len(recs5), len(recs3), len(recs10)
            f["p_pitches_l5"] = a5["pitches"] / n5 if n5 else (a10["pitches"] / n10 if n10 else rate(career["pitches"], career["starts"], 85.0))
            f["p_pitches_l3"] = a3["pitches"] / n3 if n3 else f["p_pitches_l5"]
            f["p_l1_pitches"] = last_recs[-1]["pitches"] if last_recs else f["p_pitches_l5"]
            f["p_pitch_trend"] = f["p_l1_pitches"] - f["p_pitches_l5"]
            f["p_bf_l5"] = a5["bf"] / n5 if n5 else rate(career["bf"], career["starts"], Lbf)
            f["p_bf_l3"] = a3["bf"] / n3 if n3 else f["p_bf_l5"]
            f["p_outs_l5"] = a5["outs"] / n5 if n5 else rate(career["outs"], career["starts"], 16.0)
            bf_s = rate(season_agg["bf"], season_agg["starts"], f["p_bf_l5"])
            bf_p = rate(prev_agg["bf"], prev_agg["starts"], Lbf)
            f["p_bf_expected"] = float(np.clip(0.40 * f["p_bf_l5"] + 0.25 * f["p_bf_l3"] + 0.20 * bf_s + 0.15 * bf_p, 12.0, 32.0))
            if last_dates:
                try:
                    rest = float(np.clip((pd.Timestamp(sd) - pd.Timestamp(max(last_dates))).days, 2, 14))
                except Exception:
                    rest = 5.0
            else:
                rest = 5.0
            f["p_rest_days"] = rest
            f["p_short_rest"] = 1.0 if rest <= 4.0 else 0.0
            f["n_prior_starts_career"] = min(float(career["starts"]), 500.0)
            f["p_stuff_proxy"] = ((f["p_velo_l5"] - 93.2) / 3.5
                                  + (f["p_whiff_l5"] - 0.245) / 0.05
                                  + (f["p_csw_l5"] - 0.28) / 0.05)
            ts = team_state.get(int(row.opp_id))
            if ts is None:
                ts = {"hands": {h: {"pa": 0.0, "k": 0.0, "whiff": 0.0, "swing": 0.0, "same_pa": 0.0}
                                for h in ("L", "R")}, "pa": 0.0, "k": 0.0}
            h = ts["hands"][hand]
            f["opp_team_k_vs_hand_prior"] = shr(h["k"], h["pa"], Lk, 150)
            f["opp_team_whiff_vs_hand_prior"] = shr(h["whiff"], h["swing"], Lw, 200)
            f["opp_team_k_all_prior"] = shr(ts["k"], ts["pa"], Lk, 300)
            f["opp_team_same_hand_share_prior"] = shr(h["same_pa"], h["pa"], BASE_RATES["same_hand"], 100)
            uid = gm.get("hp_ump_id")
            uid_i = int(uid) if uid is not None and pd.notna(uid) else None
            ust = ump_state.get(uid_i, new_umpstate()) if uid_i is not None else new_umpstate()
            ump_oz = shr(ust["oz_called"], ust["oz_pitch"], Lozc, 300)
            ump_iz = shr(ust["iz_called"], ust["iz_pitch"], Lizc, 300)
            ump_k = shr(ust["k"], ust["pa"], Lk, 800)
            ump_bb = shr(ust["bb"], ust["pa"], lr["bb_pa"], 800)
            rec20 = list(ust["recent"])
            ozc20 = sum(x[0] for x in rec20)
            ozp20 = sum(x[1] for x in rec20)
            f["ump_games_prior"] = float(ust["games"])
            f["ump_oz_called_rate_prior"] = ump_oz
            f["ump_iz_called_rate_prior"] = ump_iz
            f["ump_k_pa_prior"] = ump_k
            f["ump_bb_pa_prior"] = ump_bb
            f["ump_oz_called_l20"] = shr(ozc20, ozp20, ump_oz, 50)
            f["ump_zone_expansion_index"] = ump_oz - Lozc
            f["ump_k_minus_league"] = ump_k - Lk
            vid = gm.get("venue_id")
            vid_i = int(vid) if vid is not None and pd.notna(vid) else None
            pstt = park_state.get(vid_i, {"pa": 0.0, "k": 0.0, "whiff": 0.0, "swing": 0.0, "pitches": 0.0})
            f["park_k_pa_prior"] = shr(pstt["k"], pstt["pa"], Lk, 500)
            f["park_whiff_swing_prior"] = shr(pstt["whiff"], pstt["swing"], Lw, 600)
            f["home_flag"] = float(row.home_flag)
            temp = gm.get("wx_temp_f")
            try:
                temp = float(temp) if pd.notna(temp) else 72.0
            except Exception:
                temp = 72.0
            f["wx_temp_f"] = float(np.clip(temp, 20.0, 115.0))
            f["day_game"] = 1.0 if str(gm.get("day_night", "")).lower().startswith("day") else 0.0
            f["dome"] = float(gm.get("dome", 0.0) or 0.0)
            f["wind_out"] = float(gm.get("wind_out", 0.0) or 0.0)
            # creative candidates (mechanism interactions)
            f["c_csw_x_ump_zone"] = f["p_csw_l5"] * f["ump_zone_expansion_index"]
            f["c_stuff_x_opp_whiff"] = f["p_stuff_proxy"] * f["opp_team_whiff_vs_hand_prior"]
            f["c_csw_x_opp_whiff"] = f["p_csw_l5"] * f["opp_team_whiff_vs_hand_prior"]
            f["c_velo_x_ump_zone"] = (f["p_velo_l5"] - 93.2) * f["ump_zone_expansion_index"]
            f["c_leash_x_ump_zone"] = (f["p_bf_expected"] / 24.0) * f["ump_zone_expansion_index"]
            f["c_krate_x_leash"] = f["p_k_pa_s"] * f["p_bf_expected"]
            f["c_whiff_x_opp_k"] = f["p_whiff_l5"] * f["opp_team_k_vs_hand_prior"]
            f["c_stuff_x_ump_zone"] = f["p_stuff_proxy"] * f["ump_zone_expansion_index"]
            f["c_opp_whiff_x_ump_zone"] = f["opp_team_whiff_vs_hand_prior"] * f["ump_zone_expansion_index"]
            f["c_rest_x_pitches"] = f["p_rest_days"] * f["p_l1_pitches"]
            base = {
                "game_pk": gpk, "season": season, "slate_date": sd,
                "game_utc": row.game_utc, "game_number": int(row.game_number or 1),
                "side": row.side, "team_id": int(row.team_id), "opp_id": int(row.opp_id),
                "pitcher_id": pid, "name": row.name, "p_throws": hand,
                "venue_id": vid_i, "hp_ump_id": uid_i,
                "y_k": float(row.strikeOuts) if pd.notna(row.strikeOuts) else 0.0,
                "bf": float(row.battersFaced) if pd.notna(row.battersFaced) else 0.0,
                "outs": float(row.outs) if pd.notna(row.outs) else 0.0,
                "pitches_box": float(row.numberOfPitches) if pd.notna(row.numberOfPitches) else 0.0,
                "is_home": float(row.home_flag),
            }
            base.update(f)
            feat_rows.append(base)

        # ---- end of date: update all states with this date ----
        date_recs = []
        for row in grp.itertuples():
            gpk = int(row.game_pk)
            pid = int(row.pitcher_id)
            season = int(row.season)
            pg_pitches = row.pg_pitches if pd.notna(row.pg_pitches) else 0.0
            pitches = float(pg_pitches) if pg_pitches > 0 else float(row.numberOfPitches or 0)
            vp = float(pg_pitches) if pg_pitches > 0 else 0.0
            vf = row.velo_fb if pd.notna(row.velo_fb) else lr["velo"]
            rec = {
                "season": season, "slate_date": sd, "starts": 1.0, "pitches": pitches,
                "swing": float(row.swing) if pd.notna(row.swing) else 0.0,
                "whiff": float(row.whiff) if pd.notna(row.whiff) else 0.0,
                "called": float(row.called) if pd.notna(row.called) else 0.0,
                "inzone": float(row.inzone) if pd.notna(row.inzone) else 0.0,
                "oz_called": float(row.oz_called) if pd.notna(row.oz_called) else 0.0,
                "oz_pitch": float(row.oz_pitch) if pd.notna(row.oz_pitch) else 0.0,
                "iz_pitch": float(row.iz_pitch) if pd.notna(row.iz_pitch) else 0.0,
                "iz_called": float(row.iz_called) if pd.notna(row.iz_called) else 0.0,
                "pa": float(row.pa_pg) if pd.notna(row.pa_pg) else float(row.battersFaced or 0),
                "k": float(row.strikeOuts or 0),
                "bb": float(row.bb_pg) if pd.notna(row.bb_pg) else 0.0,
                "hbp": float(row.hbp_pg) if pd.notna(row.hbp_pg) else 0.0,
                "bbe": float(row.bbe) if pd.notna(row.bbe) else 0.0,
                "hard": float(row.hard) if pd.notna(row.hard) else 0.0,
                "barrel": float(row.barrel) if pd.notna(row.barrel) else 0.0,
                "xwoba": float(row.xwoba) if pd.notna(row.xwoba) else 0.0,
                "wden": float(row.wden) if pd.notna(row.wden) else 0.0,
                "velo_w": float(vf) * vp, "velo_p": vp,
                "bf": float(row.battersFaced or 0), "outs": float(row.outs or 0),
            }
            date_recs.append((pid, season, rec))
            st = pstate[pid]
            add_agg(st["career"], rec)
            if season not in st["season"]:
                st["season"][season] = zero_agg()
            add_agg(st["season"][season], rec)
            st["last"].append(rec)
            add_agg(L, rec)
            gm = gm_by_pk.get(gpk, {})
            vid = gm.get("venue_id")
            if vid is not None and pd.notna(vid):
                ps = park_state[int(vid)]
                ps["pa"] += rec["pa"]
                ps["k"] += rec["k"]
                ps["whiff"] += rec["whiff"]
                ps["swing"] += rec["swing"]
                ps["pitches"] += rec["pitches"]
        ugd = ug_by_date.get(sd)
        if ugd is not None and len(ugd):
            for u in ugd.itertuples():
                uid = u.hp_ump_id
                if uid is None or pd.isna(uid):
                    continue
                ust = ump_state[int(uid)]
                for kk in ("pitches", "called", "oz_called", "oz_pitch", "iz_pitch", "iz_called", "pa", "k", "bb"):
                    ust[kk] += float(getattr(u, kk) or 0.0)
                ust["games"] += 1.0
                ust["recent"].append((float(u.oz_called or 0.0), float(u.oz_pitch or 0.0)))
        td = team_by_date.get(sd)
        if td is not None and len(td):
            for t in td.itertuples():
                tid = int(t.team_id)
                hand = str(t.p_throws)
                if hand not in ("L", "R"):
                    continue
                ts = team_state[tid]
                th = ts["hands"][hand]
                th["pa"] += float(t.pa or 0.0)
                th["k"] += float(t.k or 0.0)
                th["whiff"] += float(t.whiff or 0.0)
                th["swing"] += float(t.swing or 0.0)
                th["same_pa"] += float(t.same_pa or 0.0)
                ts["pa"] += float(t.pa or 0.0)
                ts["k"] += float(t.k or 0.0)

    feat = pd.DataFrame(feat_rows)
    log(f"starter feature frame rows={len(feat):,} cols={feat.shape[1]} seasons={feat.groupby('season').size().to_dict()}")
    return feat


# ---------------------------------------------------------------------------
# FEATURE SETS (K CEILING)
# ---------------------------------------------------------------------------
K_BASE = [
    "p_k_pa_prev", "p_k_pa_s", "p_k_pa_l5", "p_whiff_prev", "p_whiff_s", "p_whiff_l5",
    "p_xwoba_s", "p_xwoba_l5", "p_hard_s", "p_hard_l5", "p_barrel_s", "p_barrel_l5",
    "p_velo_prev", "p_velo_l5", "p_stuff_proxy",
    "opp_team_k_vs_hand_prior", "opp_team_whiff_vs_hand_prior", "park_k_pa_prior",
    "home_flag", "wx_temp_f", "day_game", "dome", "p_bf_expected", "p_rest_days",
]
K_CEILING = K_BASE + [
    "p_k_pa_career", "p_k_pa_l3", "p_whiff_career", "p_csw_career", "p_csw_prev",
    "p_csw_s", "p_csw_l5", "p_csw_l3", "p_zone_s", "p_oz_called_prev", "p_oz_called_s",
    "p_oz_called_l5", "p_iz_called_prev", "p_iz_called_s", "p_hard_prev", "p_barrel_prev",
    "p_xwoba_prev", "p_zone_prev", "p_whiff_trend", "p_csw_trend", "p_k_trend",
    "p_velo_trend", "p_pitches_l5", "p_pitches_l3", "p_l1_pitches", "p_pitch_trend",
    "p_bf_l5", "p_bf_l3", "p_outs_l5", "p_short_rest", "n_prior_starts_career",
    "ump_games_prior", "ump_oz_called_rate_prior", "ump_iz_called_rate_prior",
    "ump_k_pa_prior", "ump_bb_pa_prior", "ump_zone_expansion_index", "ump_oz_called_l20",
    "ump_k_minus_league", "opp_team_k_all_prior", "opp_team_same_hand_share_prior",
    "park_whiff_swing_prior", "wind_out",
]
CREATIVE_K = [
    "c_csw_x_ump_zone", "c_stuff_x_opp_whiff", "c_csw_x_opp_whiff", "c_velo_x_ump_zone",
    "c_leash_x_ump_zone", "c_krate_x_leash", "c_whiff_x_opp_k", "c_stuff_x_ump_zone",
    "c_opp_whiff_x_ump_zone", "c_rest_x_pitches",
]
K_INTERACT = K_CEILING + CREATIVE_K
K_FEATURE_SETS = {"K_BASE": K_BASE, "K_CEILING": K_CEILING, "K_INTERACT": K_INTERACT}
K_RUNGS = [5, 6, 7, 8, 9, 10]
K_RIGHT_RUNGS = [7, 8, 9, 10]
K_FOLDS = [
    {"name": "F1", "train": [2023], "test": 2024},
    {"name": "F2", "train": [2023, 2024], "test": 2025},
    {"name": "F3", "train": [2023, 2024, 2025], "test": 2026},
]


def fit_k_fold_models(feat):
    log("fitting K ceiling NB2 models (F1/F2/F3 chronological WF) ...")
    fit_info = {}
    models = {}
    for fold in K_FOLDS:
        tr = feat[feat["season"].isin(fold["train"])].copy()
        te = feat[feat["season"] == fold["test"]].copy()
        tr_min, tr_max = tr["slate_date"].min(), tr["slate_date"].max()
        te_min, te_max = te["slate_date"].min(), te["slate_date"].max()
        overlap = len(set(tr["game_pk"]).intersection(set(te["game_pk"])))
        fit_info[fold["name"]] = dict(
            train_seasons=fold["train"], test_season=fold["test"],
            n_train=int(len(tr)), n_test=int(len(te)),
            train_min=str(tr_min), train_max=str(tr_max),
            test_min=str(te_min), test_max=str(te_max),
            gid_overlap=int(overlap), train_before_test=bool(str(tr_max) < str(te_min)),
            n_test_games=int(te["game_pk"].nunique()),
            n_test_et_dates=int(te["slate_date"].nunique()),
            n_test_pitchers=int(te["pitcher_id"].nunique()),
            models={},
        )
        for vname, cols in K_FEATURE_SETS.items():
            m = train_nb2(tr, cols, "y_k", "p_bf_expected", lam=2.0)
            models[(fold["name"], vname)] = m
            fit_info[fold["name"]]["models"][vname] = dict(
                alpha=m["alpha"], nll=m["nll"], success=m["success"], nit=m["nit"],
                n_features=len(cols), y_mean=m["y_mean"],
            )
            # outcome calibration on test rows
            mu, alpha = predict_nb2(te, m, "p_bf_expected")
            for r in K_RUNGS:
                p_m = nb2_survival(mu, alpha, np.full(len(te), float(r)))
                p_prior = float((tr["y_k"].to_numpy(float) >= r).mean())
                y_r = (te["y_k"].to_numpy(float) >= r).astype(float)
                pm = np.clip(p_m, 1e-6, 1 - 1e-6)
                ppr = float(np.clip(p_prior, 1e-6, 1 - 1e-6))
                br_m = float(np.mean((pm - y_r) ** 2))
                br_p = float(np.mean((ppr - y_r) ** 2))
                ll_m = float(np.mean(-(y_r * np.log(pm) + (1 - y_r) * np.log(1 - pm))))
                ll_p = float(np.mean(-(y_r * np.log(ppr) + (1 - y_r) * np.log(1 - ppr))))
                fit_info[fold["name"]]["models"][vname].setdefault("outcome_rungs", []).append(dict(
                    rung=r, n=int(len(te)), hit_rate=float(y_r.mean()), 
                    mean_p_model=float(pm.mean()), p_prior=p_prior,
                    brier_model=br_m, brier_prior=br_p, logloss_model=ll_m, logloss_prior=ll_p,
                    gain_brier=br_p - br_m, gain_logloss=ll_p - ll_m,
                ))
            # formal right-tail outcome tests (r>=7 pooled rows)
            rows = []
            for r in K_RIGHT_RUNGS:
                p_m = nb2_survival(mu, alpha, np.full(len(te), float(r)))
                p_prior = float((tr["y_k"].to_numpy(float) >= r).mean())
                rows.append(pd.DataFrame({
                    "game_pk": te["game_pk"].to_numpy(),
                    "slate_date": te["slate_date"].to_numpy(),
                    "y": (te["y_k"].to_numpy(float) >= r).astype(float),
                    "p_model": p_m, "p_prior": np.full(len(te), p_prior),
                }))
            zr = pd.concat(rows, ignore_index=True)
            if vname in ("K_CEILING", "K_INTERACT"):
                for metric in ("brier", "logloss"):
                    add_gain_test("k_outcome", fold["name"], vname, metric, "B0_prior",
                                  "right_tail_r>=7", zr, "p_model", "p_prior")
    return models, fit_info


def load_kalshi_panel(feat, models):
    log("building 2026 KXMLBKS real-ask Kalshi panel and merging F3 predictions ...")
    q = pd.read_parquet(W529 / "kalshi_k_quotes.parquet")
    q["game_pk"] = pd.to_numeric(q["game_pk"], errors="coerce")
    q = q[q["game_pk"].notna()].copy()
    q["game_pk"] = q["game_pk"].astype(int)
    q["k_line"] = (pd.to_numeric(q["floor_strike"], errors="coerce") + 0.5).round().astype(int)
    q["pname"] = q["title"].astype(str).str.split(":").str[0].map(nrm)
    f2026 = feat[feat["season"] == 2026].copy()
    f2026["pname"] = f2026["name"].map(nrm)
    m = models[("F3", "K_CEILING")]
    mu26, al26 = predict_nb2(f2026, m, "p_bf_expected")
    f2026["mu_F3"] = mu26
    f2026["alpha_F3"] = al26
    fcols = ["game_pk", "pitcher_id", "pname", "name", "side", "team_id", "y_k", "bf",
             "p_throws", "slate_date", "mu_F3", "alpha_F3"] + K_INTERACT
    fjoin = f2026[[c for c in dict.fromkeys(fcols)]].drop_duplicates(["game_pk", "pname"])
    q = q.merge(fjoin, on=["game_pk", "pname"], how="left")
    n_raw = len(q)
    unmatched = int(q["pitcher_id"].isna().sum())
    q = q[q["pitcher_id"].notna()].copy()
    q["result"] = q["result"].astype(str).str.lower()
    q = q[q["result"].isin(["yes", "no"])].copy()
    q["y_yes"] = (q["result"] == "yes").astype(int)
    q["y_k"] = q["y_k"].fillna(0).astype(float)
    q["cons"] = np.where(q["y_yes"] == 1, (q["y_k"] >= q["k_line"]).astype(int),
                          (q["y_k"] < q["k_line"]).astype(int))
    n_valid = len(q)
    n_inconsistent = int((q["cons"] == 0).sum())
    q = q[q["yes_ask_pre"].notna() & q["yes_bid_pre"].notna()].copy()
    q["spread"] = q["yes_ask_pre"] - q["yes_bid_pre"]
    q = q[q["spread"] <= SPREAD_MAX + 1e-9].copy()
    q = q[~q["slate_date"].astype(str).str[5:].isin(list(NOV_EXCL))].copy()
    q = q[q["bf"].fillna(0) >= 1].copy()
    # variant-specific survival from variant-specific model mu/alpha
    for vname in K_FEATURE_SETS:
        mv = models[("F3", vname)]
        mu_v, al_v = predict_nb2(q, mv, "p_bf_expected")
        q[f"p_yes_{vname}"] = nb2_survival(mu_v, al_v, q["k_line"].to_numpy(float))
    q["mid"] = 0.5 * (q["yes_bid_pre"] + q["yes_ask_pre"])
    q["ask"] = q["yes_ask_pre"]
    q["fee"] = kalshi_fee(q["ask"])
    q["cost"] = q["ask"] + q["fee"]
    q["profit"] = q["y_yes"] - q["cost"]
    q["slate_date"] = q["slate_date"].astype(str)
    # normal rung = rung closest to mid 0.5 per pitcher-game
    dd = q.copy()
    dd["dist50"] = (dd["mid"] - 0.5).abs()
    idx = dd.groupby(["game_pk", "pitcher_id"])["dist50"].idxmin()
    normal_map = dd.loc[idx, ["game_pk", "pitcher_id", "k_line"]].rename(columns={"k_line": "normal_k"})
    q = q.merge(normal_map, on=["game_pk", "pitcher_id"], how="left")
    q["delta_rung"] = q["k_line"] - q["normal_k"]
    q["pband"] = pd.cut(q["ask"], bins=[-0.001, 0.05, 0.10, 0.20, 0.35, 0.50, 1.001],
                         labels=["<5c", "5-10c", "10-20c", "20-35c", "35-50c", ">50c"]).astype(str)
    fam = []
    for d in q["delta_rung"]:
        if pd.isna(d):
            fam.append("unknown")
        elif d == 0:
            fam.append("normal_line")
        elif d < 0:
            fam.append("alt_below")
        elif d == 1:
            fam.append("alt_plus1")
        else:
            fam.append("high_alt")
    q["rung_family"] = fam
    audit = dict(
        raw_mapped_rows=int(n_raw), dnp_or_unmatched_rows=unmatched,
        valid_result_rows=int(n_valid), result_vs_box_inconsistent=n_inconsistent,
        after_spread_ask_dnp_filters=int(len(q)),
        et_dates=int(q["slate_date"].nunique()), games=int(q["game_pk"].nunique()),
        pitchers=int(q["pitcher_id"].nunique()),
        date_min=str(q["slate_date"].min()), date_max=str(q["slate_date"].max()),
        quote_hrs_before_median=float(((q["tip_ts"] - q["quote_ts"]) / 3600.0).median()),
        rung_family_counts={str(k): int(v) for k, v in q["rung_family"].value_counts().items()},
        k_line_counts={str(k): int(v) for k, v in q["k_line"].value_counts().sort_index().items()},
        price_band_counts={str(k): int(v) for k, v in q["pband"].value_counts().sort_index().items()},
    )
    log(f"Kalshi 2026 K panel: raw={n_raw:,} unmatched={unmatched} valid={n_valid:,} "
        f"filtered={len(q):,} et_dates={audit['et_dates']} games={audit['games']} "
        f"families={audit['rung_family_counts']}")
    return q, audit


def cell_metrics(z, pcols=None):
    if z is None or len(z) == 0:
        return None
    pcols = pcols or []
    out = dict(
        n=int(len(z)),
        player_games=int(z[["game_pk", "pitcher_id"]].drop_duplicates().shape[0]),
        games=int(z["game_pk"].nunique()),
        et_dates=int(z["slate_date"].nunique()),
        hit_rate=float(z["y_yes"].mean()),
        mean_ask=float(z["ask"].mean()),
        mean_mid=float(z["mid"].mean()),
        hit_minus_ask=float(z["y_yes"].mean() - z["ask"].mean()),
        hit_minus_mid=float(z["y_yes"].mean() - z["mid"].mean()),
        mean_fee=float(z["fee"].mean()),
        roi_post_fee=float(z["profit"].sum() / z["cost"].sum()) if z["cost"].sum() > 0 else None,
        pnl_per_contract=float(z["profit"].mean()),
        brier_mid=float(np.mean((np.clip(z["mid"].to_numpy(float), 1e-6, 1 - 1e-6) - z["y_yes"].to_numpy(float)) ** 2)),
        logloss_mid=float(np.mean(-(z["y_yes"].to_numpy(float) * np.log(np.clip(z["mid"], 1e-6, 1 - 1e-6))
                               + (1 - z["y_yes"].to_numpy(float)) * np.log(1 - np.clip(z["mid"], 1e-6, 1 - 1e-6))))),
        brier_ask=float(np.mean((np.clip(z["ask"].to_numpy(float), 1e-6, 1 - 1e-6) - z["y_yes"].to_numpy(float)) ** 2)),
    )
    for pc in pcols:
        if pc in z.columns:
            p = np.clip(z[pc].to_numpy(float), 1e-6, 1 - 1e-6)
            y = z["y_yes"].to_numpy(float)
            out[f"mean_{pc}"] = float(p.mean())
            out[f"hit_minus_{pc}"] = float(y.mean() - p.mean())
            out[f"brier_{pc}"] = float(np.mean((p - y) ** 2))
            out[f"logloss_{pc}"] = float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))
            if np.std(p) > 1e-9:
                out[f"calib_slope_{pc}"] = float(np.polyfit(p, y, 1)[0])
            else:
                out[f"calib_slope_{pc}"] = None
    return out


def price_matched_placebo(df, cand_mask, placebo_mask):
    cand = df[cand_mask]
    pool = df[placebo_mask]
    picks = []
    for b in sorted(df["pband"].dropna().unique()):
        c = cand[cand["pband"] == b]
        p = pool[pool["pband"] == b]
        if len(c) == 0 or len(p) == 0:
            continue
        n = min(len(c), len(p))
        if len(p) > n:
            p = p.sort_values(["slate_date", "game_pk", "k_line"]).iloc[
                np.linspace(0, len(p) - 1, n).astype(int)]
        picks.append(p)
    return pd.concat(picks) if picks else pool.iloc[0:0]


def evaluate_k_market(q, feat):
    log("evaluating Kalshi 2026 F3 right-tail ceilings ...")
    pred_cols = [f"p_yes_{v}" for v in K_FEATURE_SETS]
    out = {"rung_families": {}, "by_k_line": {}, "right_tail_by_rung": {}, "candidate_cells": {},
           "placebo": {}, "exceedance": {}, "skew": {}}
    # per-rung table (all rows of that k_line)
    for k, g in q.groupby("k_line"):
        out["by_k_line"][str(int(k))] = cell_metrics(g, pred_cols)
    # per rung family
    for fam in ("normal_line", "alt_below", "alt_plus1", "high_alt"):
        z = q[q["rung_family"] == fam]
        out["rung_families"][fam] = cell_metrics(z, pred_cols)
    # each high alt rung delta>=2 (normal+2, +3, +4+)
    for delta, lab in ((2, "high_alt_plus2"), (3, "high_alt_plus3")):
        z = q[q["rung_family"] == "high_alt"]
        z = z[z["delta_rung"] == delta]
        out["right_tail_by_rung"][lab] = cell_metrics(z, pred_cols)
    z = q[q["rung_family"] == "high_alt"]
    z = z[z["delta_rung"] >= 4]
    out["right_tail_by_rung"]["high_alt_plus4plus"] = cell_metrics(z, pred_cols)
    # fixed fixed rung k_line>=7 high alt reporting
    out["right_tail_by_rung"]["k_line_ge7"] = cell_metrics(q[q["k_line"] >= 7], pred_cols)

    hi = q[q["rung_family"] == "high_alt"].copy()
    # formal market tests on high_alt family for K_CEILING and K_INTERACT
    for vname in ("K_CEILING", "K_INTERACT"):
        pc = f"p_yes_{vname}"
        zz = hi.copy()
        zz["y"] = zz["y_yes"].astype(float)
        for baseline, bcol in (("B1_market_close_mid", "mid"), ("B1_real_ask", "ask")):
            for metric in ("brier", "logloss"):
                add_gain_test("k_f3_market", "F3", vname, metric, baseline,
                              "high_alt", zz, pc, bcol)
    # tail calibration in top tail (predicted vs realized)
    hi["p_model"] = hi["p_yes_K_INTERACT"]
    out["high_alt_tail_calibration"] = {
        "n": int(len(hi)),
        "mean_p_model_K_CEILING": float(hi["p_yes_K_CEILING"].mean()),
        "mean_p_model_K_INTERACT": float(hi["p_yes_K_INTERACT"].mean()),
        "realized": float(hi["y_yes"].mean()),
        "mean_mid": float(hi["mid"].mean()),
        "reliability_slope_K_INTERACT": float(np.polyfit(hi["p_yes_K_INTERACT"], hi["y_yes"], 1)[0]) if hi["p_yes_K_INTERACT"].std() > 1e-9 else None,
        "reliability_slope_K_CEILING": float(np.polyfit(hi["p_yes_K_CEILING"], hi["y_yes"], 1)[0]) if hi["p_yes_K_CEILING"].std() > 1e-9 else None,
    }
    # ROI tests: high_alt family, normal_line, model-edge cell, feature candidate cells
    for vname in ("K_CEILING", "K_INTERACT"):
        z = q[q["rung_family"] == "high_alt"].copy()
        add_roi_test("k_f3_roi", f"high_alt_{vname}", "F3", z, variant=vname)
    # ROI on normal line for comparison
    add_roi_test("k_f3_roi", "normal_line_K_INTERACT", "F3",
                 q[q["rung_family"] == "normal_line"].copy(), variant="K_INTERACT")
    # feature thresholds from strictly prior 2023-2025 seasons
    prior = feat[feat["season"] < 2026]
    th = {}
    for fcol in ("p_csw_l5", "p_stuff_proxy", "opp_team_whiff_vs_hand_prior", "ump_zone_expansion_index"):
        th[fcol] = (float(prior[fcol].quantile(0.40)), float(prior[fcol].quantile(0.60)))
        th[fcol + "_mean"] = float(prior[fcol].mean())
    out["feature_thresholds_prior_2023_2025"] = th
    feature_cells = {
        "high_csw_high_rung": "p_csw_l5",
        "high_stuff_high_rung": "p_stuff_proxy",
        "high_opp_whiff_high_rung": "opp_team_whiff_vs_hand_prior",
        "wide_ump_high_rung": "ump_zone_expansion_index",
    }
    for cell_name, fcol in feature_cells.items():
        lo, hi_q = th[fcol][0], th[fcol][1]
        cand_mask = (q["rung_family"] == "high_alt") & (q[fcol] >= hi_q)
        plac_mask = (q["rung_family"] == "high_alt") & (q[fcol] <= lo)
        zc = q[cand_mask]
        zp = price_matched_placebo(q, cand_mask, plac_mask)
        out["candidate_cells"][cell_name] = cell_metrics(zc, pred_cols)
        out["placebo"][cell_name] = cell_metrics(zp, pred_cols) if len(zp) else None
        add_roi_test("k_f3_roi", cell_name, "F3", zc.copy(), variant="K_INTERACT")
    # model-edge cells (model p - mid >= 0.02) vs placebo edge<=0 price-matched
    for vname in ("K_CEILING", "K_INTERACT"):
        pc = f"p_yes_{vname}"
        q[f"edge_{vname}"] = q[pc] - q["mid"]
        cand_mask = (q["rung_family"] == "high_alt") & (q[f"edge_{vname}"] >= 0.02)
        plac_mask = (q["rung_family"] == "high_alt") & (q[f"edge_{vname}"] <= 0.0)
        zc = q[cand_mask]
        zp = price_matched_placebo(q, cand_mask, plac_mask)
        cname = f"model_edge_ge2c_{vname}"
        out["candidate_cells"][cname] = cell_metrics(zc, pred_cols)
        out["placebo"][cname] = cell_metrics(zp, pred_cols) if len(zp) else None
        add_roi_test("k_f3_roi", cname, "F3", zc.copy(), variant=vname)

    # exceedance ratio empirical vs market-implied / model-implied per k_line
    for k in sorted(q["k_line"].unique()):
        z = q[q["k_line"] == k]
        if len(z) == 0:
            continue
        emp = float(z["y_yes"].mean())
        mmid = float(z["mid"].mean())
        mmod = float(z["p_yes_K_INTERACT"].mean())
        out["exceedance"][str(int(k))] = dict(
            n=int(len(z)), empirical=emp, mean_mid=mmid, mean_model_K_INTERACT=mmod,
            exceedance_vs_mid=float(emp / mmid) if mmid > 0 else None,
            exceedance_vs_model=float(emp / mmod) if mmod > 0 else None,
            exceedance_vs_ask=float(emp / float(z["ask"].mean())) if float(z["ask"].mean()) > 0 else None,
        )
    # empirical vs market-implied skewness of K distribution
    uniq = q.drop_duplicates(["game_pk", "pitcher_id"])[["game_pk", "pitcher_id", "y_k"]].copy()
    emp_vals = uniq["y_k"].to_numpy(float)
    # market-implied survival from mean mid by k_line, k=1..14
    kmax = 14
    S_mkt = np.array([1.0] + [out["exceedance"].get(str(k), {}).get("mean_mid", 0.0) or 0.0
                               for k in range(1, kmax + 1)] + [0.0])
    S_mkt = np.minimum.accumulate(S_mkt[::-1])[::-1]
    S_mkt = np.clip(S_mkt, 0.0, 1.0)
    pmf_mkt = np.maximum(S_mkt[:-1] - S_mkt[1:], 0.0)
    if pmf_mkt.sum() > 0:
        pmf_mkt = pmf_mkt / pmf_mkt.sum()
    S_mod = np.array([1.0] + [out["exceedance"].get(str(k), {}).get("mean_model_K_INTERACT", 0.0) or 0.0
                               for k in range(1, kmax + 1)] + [0.0])
    S_mod = np.minimum.accumulate(S_mod[::-1])[::-1]
    S_mod = np.clip(S_mod, 0.0, 1.0)
    pmf_mod = np.maximum(S_mod[:-1] - S_mod[1:], 0.0)
    if pmf_mod.sum() > 0:
        pmf_mod = pmf_mod / pmf_mod.sum()
    ks = np.arange(len(pmf_mkt), dtype=float)

    def dist_stats(vals, pmf, kk):
        m = float(np.sum(kk * pmf))
        var = float(np.sum(pmf * (kk - m) ** 2))
        sk = float(np.sum(pmf * (kk - m) ** 3) / (var ** 1.5)) if var > 0 else None
        return dict(mean=m, skew=sk)
    out["skew"] = dict(
        empirical=dict(n=int(len(emp_vals)), mean=float(emp_vals.mean()),
                       skew=float(skew(emp_vals)) if len(emp_vals) > 2 else None),
        market_implied=dist_stats(None, pmf_mkt, ks),
        model_implied_K_INTERACT=dist_stats(None, pmf_mod, ks),
        note="Market-implied distribution reconstructed from mean Kalshi mid survival across rungs 1..14 on spread<=0.05 rows.",
    )
    out["right_tail_exceedance" ] = {
        "k_line_ge7": cell_metrics(q[q["k_line"] >= 7], pred_cols),
        "high_alt_family": cell_metrics(hi, pred_cols),
    }
    return out


# ---------------------------------------------------------------------------
# K CANDIDATE SWEEP (diagnostic family with own BH/Holm)
# ---------------------------------------------------------------------------
def candidate_sweep_k(feat):
    log("running K creative candidate sweep (strict WF per fold) ...")
    rows = []
    for cname in CREATIVE_K:
        cols = K_BASE + [cname]
        fold_pass = {}
        for fold in K_FOLDS:
            tr = feat[feat["season"].isin(fold["train"])]
            te = feat[feat["season"] == fold["test"]].copy()
            m = train_nb2(tr, cols, "y_k", "p_bf_expected", lam=2.0)
            mu, alpha = predict_nb2(te, m, "p_bf_expected")
            zrows = []
            for r in K_RIGHT_RUNGS:
                p_m = nb2_survival(mu, alpha, np.full(len(te), float(r)))
                p_prior = float((tr["y_k"].to_numpy(float) >= r).mean())
                zrows.append(pd.DataFrame({
                    "game_pk": te["game_pk"].to_numpy(), "slate_date": te["slate_date"].to_numpy(),
                    "y": (te["y_k"].to_numpy(float) >= r).astype(float),
                    "p_model": p_m, "p_prior": np.full(len(te), p_prior),
                }))
            zz = pd.concat(zrows, ignore_index=True)
            y = zz["y"].to_numpy(float)
            pm = np.clip(zz["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
            pp = np.clip(zz["p_prior"].to_numpy(float), 1e-6, 1 - 1e-6)
            gain = (pp - y) ** 2 - (pm - y) ** 2
            bs = boot_mean_gain_by_cluster(gain, zz["game_pk"].to_numpy(), B=B_BOOT, seed=SEED)
            rec = dict(group="k_sweep", candidate=cname, fold=fold["name"],
                       n=int(len(zz)), gain_brier=bs["mean"], ci_low=bs["ci95"][0],
                       ci_high=bs["ci95"][1], p=bs["p_one_sided"],
                       pass_fold=bool(bs["p_one_sided"] is not None and bs["p_one_sided"] < 0.05 and bs["mean"] > 0))
            rows.append(rec)
            SWEEPS.append(rec)
            fold_pass[fold["name"]] = rec["pass_fold"]
        rows.append(dict(group="k_sweep", candidate=cname, summary=True,
                         pass_F1=fold_pass.get("F1"), pass_F2=fold_pass.get("F2"),
                         pass_F3=fold_pass.get("F3"),
                         pass_F1_F2=bool(fold_pass.get("F1") and fold_pass.get("F2"))))
    return rows


# ---------------------------------------------------------------------------
# BATTER TB / HR CAUSAL FEATURE FRAME 2023-2025 (2026 outcomes absent)
# ---------------------------------------------------------------------------
def build_batter_features():
    log("building batter TB/HR causal feature frame 2023-2025 ...")
    gp = pd.read_parquet(W530 / "games_panel.parquet").copy()
    gp["slate_date"] = gp["slate_date"].astype(str)
    gp = gp[~gp["slate_date"].str[5:].isin(list(NOV_EXCL))].copy()
    pf = pd.read_parquet(W530 / "sbr_venues_runs.parquet").copy()
    pf["vkey"] = pf["venue_name"].map(venue_norm)
    # park factor per test season from strictly prior seasons
    park_factors = {}
    for y in BAT_SEASONS:
        prior = pf[pf["season"] < y]
        if len(prior) == 0:
            park_factors[y] = {}
            continue
        league_mean = float(prior["runs"].mean())
        g = prior.groupby("vkey")["runs"].agg(["sum", "count"])
        factors = {}
        for vk, r in g.iterrows():
            factors[vk] = float((r["sum"] + 30.0 * league_mean) / (r["count"] + 30.0) / league_mean)
        park_factors[y] = factors
    gp["vkey"] = gp["venue_name"].map(venue_norm)
    gp["park_run_factor"] = [park_factors.get(int(s), {}).get(v, 1.0)
                             for s, v in zip(gp["season"], gp["vkey"])]
    # actual starters from box
    bs_all = []
    for y in BAT_SEASONS:
        b = pd.read_parquet(W529 / f"box_starters_{y}.parquet").copy()
        b = b[b["gamesStarted"].fillna(0).astype(float) >= 1].copy()
        b["season"] = int(y)
        b["game_pk"] = pd.to_numeric(b["game_pk"], errors="coerce").astype(int)
        bs_all.append(b)
    BS = pd.concat(bs_all, ignore_index=True)
    pgp = []
    for y in BAT_SEASONS:
        p = pd.read_parquet(SC / f"pg_{y}.parquet").copy()
        p["season"] = int(y)
        p["game_pk"] = pd.to_numeric(p["game_pk"], errors="coerce").astype(int)
        pgp.append(p)
    PGA = pd.concat(pgp, ignore_index=True)
    hand_map = (PGA.dropna(subset=["p_throws"]).groupby("pitcher")["p_throws"]
                .agg(lambda s: s.mode().iloc[0] if len(s) else "R").to_dict())
    # opposing starter per game+side actual: map (game_pk, side) -> pitcher_id, name
    smap = BS[["game_pk", "side", "pitcher_id", "name"]].copy()
    smap_h = smap[smap["side"] == "home"].set_index("game_pk")[ ["pitcher_id", "name"] ]
    smap_a = smap[smap["side"] == "away"].set_index("game_pk")[ ["pitcher_id", "name"] ]
    bs_line = BS.merge(PGA[["game_pk", "pitcher", "bbe", "hard", "barrel", "velo_fb"]],
                       left_on=["game_pk", "pitcher_id"], right_on=["game_pk", "pitcher"], how="left")
    bs_line["slate_date"] = bs_line["game_pk"].map(gp.set_index("game_pk")["slate_date"])
    bs_line = bs_line[bs_line["slate_date"].notna()].copy()
    # batter stand map from bg (intrinsic batter trait) across 2023-2025
    bgs = []
    for y in BAT_SEASONS:
        b = pd.read_parquet(SC / f"bg_{y}.parquet", columns=["batter", "stand"]).copy()
        bgs.append(b)
    BGST = pd.concat(bgs, ignore_index=True).dropna()
    stand_map = (BGST.groupby("batter")["stand"].agg(lambda s: s.mode().iloc[0] if len(s) else "R").to_dict())
    # batter-game rows joined to games_panel
    bats = []
    for y in BAT_SEASONS:
        b = pd.read_parquet(W530 / f"sc_batter_game_{y}.parquet").copy()
        b["season"] = int(y)
        b["game_pk"] = pd.to_numeric(b["game_pk"], errors="coerce").astype(int)
        bats.append(b)
    BAT = pd.concat(bats, ignore_index=True)
    BAT = BAT.merge(gp[["game_pk", "season", "slate_date", "home_abbr", "away_abbr", "venue_name",
                        "vkey", "temp_f", "wind_out", "dome", "park_run_factor", "home_id", "away_id"]],
                    on=["game_pk", "season"], how="left")
    BAT = BAT[BAT["slate_date"].notna()].copy()
    BAT = BAT[BAT["pa"].fillna(0) >= 1].copy()
    BAT["is_home"] = (BAT["bat_team"] == BAT["home_abbr"]).astype(float)
    BAT["opp_pid"] = np.where(BAT["is_home"] == 1,
                              BAT["game_pk"].map(smap_a["pitcher_id"]),
                              BAT["game_pk"].map(smap_h["pitcher_id"]))
    BAT["opp_name"] = np.where(BAT["is_home"] == 1,
                               BAT["game_pk"].map(smap_a["name"]),
                               BAT["game_pk"].map(smap_h["name"]))
    BAT["opp_p_throws"] = BAT["opp_pid"].map(hand_map).fillna("R")
    BAT["stand"] = BAT["batter"].map(stand_map).fillna("R")
    BAT["same_hand"] = (BAT["stand"].astype(str) == BAT["opp_p_throws"].astype(str)).astype(float)
    BAT["temp_f"] = BAT["temp_f"].fillna(72.0).clip(20.0, 115.0)
    BAT["wind_out"] = BAT["wind_out"].fillna(0.0)
    BAT["dome"] = BAT["dome"].fillna(0.0)
    BAT = BAT[BAT["opp_pid"].notna()].copy()

    # causal states
    LEAGUE_BAT = dict(barrel_bbe=0.075, hard_bbe=0.39, hr_bbe=0.045, hr_bf=0.030,
                      tb_pa=0.40, hr_pa=0.030, pa_per_game=4.0)
    B_KEYS = ["games", "pa", "hits", "tb", "hr", "barrels", "hardhit", "batted", "pitches_seen"]
    P_KEYS = ["starts", "bf", "bbe", "hard", "barrel", "hr", "hits", "tb", "pitches"]

    def zbat():
        return {k: 0.0 for k in B_KEYS}

    def zpit():
        return {k: 0.0 for k in P_KEYS}

    bat_state = defaultdict(lambda: {"career": zbat(), "season": {}, "last": deque(maxlen=10)})
    pit_state = defaultdict(lambda: {"career": zpit(), "season": {}, "last": deque(maxlen=10)})
    Lp = {k: 0.0 for k in P_KEYS}
    Lp.update(dict(starts=2000.0, bf=48000.0, bbe=14000.0, hard=5460.0, barrel=1050.0,
                   hr=1400.0, hits=12000.0, tb=19000.0, pitches=300000.0))
    # starter daily rows for pitcher state update
    bs_line = bs_line.sort_values(["slate_date", "game_pk"])
    bs_by_date = {d: g for d, g in bs_line.groupby("slate_date")}
    BAT = BAT.sort_values(["slate_date", "game_pk", "batter"]).reset_index(drop=True)
    bat_by_date = {d: g for d, g in BAT.groupby("slate_date")}
    feat_rows = []
    for sd in sorted(set(list(bat_by_date.keys()) + list(bs_by_date.keys()))):
        lr_b = dict(
            barrel_bbe=Lp["barrel"] / max(Lp["bbe"], 1.0),
            hard_bbe=Lp["hard"] / max(Lp["bbe"], 1.0),
            hr_bbe=Lp["hr"] / max(Lp["bbe"], 1.0),
            hr_bf=Lp["hr"] / max(Lp["bf"], 1.0),
            tb_pa=Lp["tb"] / max(Lp["pa"] if "pa" in Lp else 1.0, 1.0) if False else LEAGUE_BAT["tb_pa"],
            hr_pa=LEAGUE_BAT["hr_pa"],
        )
        bg = bat_by_date.get(sd)
        if bg is not None and len(bg):
            for row in bg.itertuples():
                bid = int(row.batter)
                pid = int(row.opp_pid)
                season = int(row.season)
                bst = bat_state[bid]
                career = bst["career"]
                season_agg = bst["season"].get(season, zbat())
                prev_agg = bst["season"].get(season - 1, zbat())
                last_recs = list(bst["last"])
                l10 = last_recs[-10:]
                a10 = {k: float(sum(r.get(k, 0.0) or 0.0 for r in l10)) for k in B_KEYS}
                pst = pit_state[pid]
                pseason = pst["season"].get(season, zpit())
                pprev = pst["season"].get(season - 1, zpit())
                plast = list(pst["last"])
                pl5 = plast[-5:]
                pa5 = {k: float(sum(r.get(k, 0.0) or 0.0 for r in pl5)) for k in P_KEYS}
                f = {}
                f["bat_barrel_prev"] = shr(prev_agg["barrels"], prev_agg["batted"], lr_b["barrel_bbe"], 60)
                f["bat_barrel_s"] = shr(season_agg["barrels"], season_agg["batted"], f["bat_barrel_prev"], 50)
                f["bat_barrel_l10"] = shr(a10["barrels"], a10["batted"], f["bat_barrel_s"], 30)
                f["bat_hard_prev"] = shr(prev_agg["hardhit"], prev_agg["batted"], lr_b["hard_bbe"], 60)
                f["bat_hard_s"] = shr(season_agg["hardhit"], season_agg["batted"], f["bat_hard_prev"], 50)
                f["bat_hard_l10"] = shr(a10["hardhit"], a10["batted"], f["bat_hard_s"], 30)
                f["bat_tb_pa_prev"] = shr(prev_agg["tb"], prev_agg["pa"], lr_b["tb_pa"], 80)
                f["bat_tb_pa_s"] = shr(season_agg["tb"], season_agg["pa"], f["bat_tb_pa_prev"], 60)
                f["bat_tb_pa_l10"] = shr(a10["tb"], a10["pa"], f["bat_tb_pa_s"], 30)
                f["bat_hr_pa_prev"] = shr(prev_agg["hr"], prev_agg["pa"], lr_b["hr_pa"], 100)
                f["bat_hr_pa_s"] = shr(season_agg["hr"], season_agg["pa"], f["bat_hr_pa_prev"], 80)
                f["bat_hr_pa_l10"] = shr(a10["hr"], a10["pa"], f["bat_hr_pa_s"], 40)
                pa_l10 = a10["pa"] / max(len(l10), 1) if l10 else 4.0
                pa_s = rate(season_agg["pa"], season_agg["games"], 4.0)
                pa_p = rate(prev_agg["pa"], prev_agg["games"], 4.0)
                f["bat_pa_expected"] = float(np.clip(0.5 * pa_l10 + 0.3 * pa_s + 0.2 * pa_p, 2.8, 5.2))
                f["bat_n_prior_games"] = min(float(career["games"]), 500.0)
                # opposing pitcher hard-contact / fly-ball proxy (prior dates)
                f["opp_pit_barrel_bbe_s"] = shr(pseason["barrel"], pseason["bbe"], lr_b["barrel_bbe"], 60)
                f["opp_pit_barrel_bbe_prev"] = shr(pprev["barrel"], pprev["bbe"], lr_b["barrel_bbe"], 60)
                f["opp_pit_hard_bbe_s"] = shr(pseason["hard"], pseason["bbe"], lr_b["hard_bbe"], 60)
                f["opp_pit_hr_bbe_s"] = shr(pseason["hr"], pseason["bbe"], lr_b["hr_bbe"], 80)
                f["opp_pit_hr_bbe_prev"] = shr(pprev["hr"], pprev["bbe"], lr_b["hr_bbe"], 80)
                f["opp_pit_hr_bf_s"] = shr(pseason["hr"], pseason["bf"], lr_b["hr_bf"], 100)
                f["opp_pit_hr_l5"] = shr(pa5["hr"], pa5["bbe"], f["opp_pit_hr_bbe_s"], 40)
                f["opp_pit_barrel_l5"] = shr(pa5["barrel"], pa5["bbe"], f["opp_pit_barrel_bbe_s"], 30)
                f["opp_pit_flyball_proxy"] = ((f["opp_pit_barrel_bbe_s"] - lr_b["barrel_bbe"]) / 0.03
                                               + (f["opp_pit_hr_bbe_s"] - lr_b["hr_bbe"]) / 0.02)
                f["park_run_factor"] = float(row.park_run_factor if pd.notna(row.park_run_factor) else 1.0)
                f["temp_f"] = float(row.temp_f)
                f["wind_out"] = float(row.wind_out)
                f["dome"] = float(row.dome)
                f["home_flag"] = float(row.is_home)
                f["same_hand"] = float(row.same_hand)
                # creative candidates (mechanism interactions)
                f["c_barrel_x_flyball_pit"] = f["bat_barrel_s"] * f["opp_pit_flyball_proxy"]
                f["c_barrel_x_park_weather"] = f["bat_barrel_s"] * ((f["park_run_factor"] - 1.0) * 10.0
                                                                     + f["wind_out"] * 0.5
                                                                     + (f["temp_f"] - 70.0) / 20.0)
                f["c_hard_x_flyball_pit"] = f["bat_hard_s"] * f["opp_pit_flyball_proxy"]
                f["c_barrel_x_windout"] = f["bat_barrel_s"] * f["wind_out"]
                f["c_barrel_x_temp"] = f["bat_barrel_s"] * ((f["temp_f"] - 70.0) / 20.0)
                f["c_tb_x_windout"] = f["bat_tb_pa_s"] * f["wind_out"]
                f["c_hr_x_flyball_pit"] = f["bat_hr_pa_s"] * f["opp_pit_flyball_proxy"]
                base = {
                    "game_pk": int(row.game_pk), "season": season, "slate_date": sd,
                    "batter": bid, "bat_team": row.bat_team, "opp_pid": pid,
                    "pa": float(row.pa), "y_tb": float(row.tb), "y_hr": float(row.hr),
                    "barrels": float(row.barrels), "hardhit": float(row.hardhit),
                    "batted": float(row.batted), "pitches_seen": float(row.pitches_seen),
                }
                base.update(f)
                feat_rows.append(base)
        # update opposing-pitcher prior state with today's starters (after features)
        bday = bs_by_date.get(sd)
        if bday is not None and len(bday):
            for srow in bday.itertuples():
                pid = int(srow.pitcher_id)
                season = int(srow.season)
                rec = {
                    "starts": 1.0,
                    "bf": float(srow.battersFaced or 0),
                    "bbe": float(srow.bbe) if pd.notna(srow.bbe) else 0.0,
                    "hard": float(srow.hard) if pd.notna(srow.hard) else 0.0,
                    "barrel": float(srow.barrel) if pd.notna(srow.barrel) else 0.0,
                    "hr": float(srow.homeRuns or 0),
                    "hits": float(srow.hits or 0),
                    "tb": float(srow.tb) if "tb" in srow._fields and pd.notna(getattr(srow, "tb", None)) else 0.0,
                    "pitches": float(srow.numberOfPitches or 0),
                }
                pst = pit_state[pid]
                for k in P_KEYS:
                    pst["career"][k] += rec[k]
                    Lp[k] += rec[k]
                if season not in pst["season"]:
                    pst["season"][season] = zpit()
                for k in P_KEYS:
                    pst["season"][season][k] += rec[k]
                pst["last"].append(rec)
        # update batter prior state with today's batter rows (after features)
        if bg is not None and len(bg):
            for row in bg.itertuples():
                bid = int(row.batter)
                season = int(row.season)
                rec = {
                    "games": 1.0, "pa": float(row.pa), "hits": float(row.hits),
                    "tb": float(row.tb), "hr": float(row.hr),
                    "barrels": float(row.barrels), "hardhit": float(row.hardhit),
                    "batted": float(row.batted), "pitches_seen": float(row.pitches_seen),
                }
                bst = bat_state[bid]
                for k in B_KEYS:
                    bst["career"][k] += rec[k]
                if season not in bst["season"]:
                    bst["season"][season] = zbat()
                for k in B_KEYS:
                    bst["season"][season][k] += rec[k]
                bst["last"].append(rec)
    fb = pd.DataFrame(feat_rows)
    log(f"batter feature frame rows={len(fb):,} cols={fb.shape[1]} seasons={fb.groupby('season').size().to_dict()}")
    return fb


BAT_BASE = [
    "bat_barrel_s", "bat_hard_s", "bat_tb_pa_s", "bat_hr_pa_s", "bat_barrel_l10",
    "bat_tb_pa_l10", "opp_pit_flyball_proxy", "opp_pit_barrel_bbe_s", "opp_pit_hard_bbe_s",
    "opp_pit_hr_bbe_s", "park_run_factor", "temp_f", "wind_out", "dome", "home_flag",
    "same_hand", "bat_pa_expected",
]
CREATIVE_BAT = [
    "c_barrel_x_flyball_pit", "c_barrel_x_park_weather", "c_hard_x_flyball_pit",
    "c_barrel_x_windout", "c_barrel_x_temp", "c_tb_x_windout", "c_hr_x_flyball_pit",
]
BAT_CEILING = BAT_BASE + [
    "bat_barrel_prev", "bat_hard_prev", "bat_hard_l10", "bat_tb_pa_prev", "bat_hr_pa_prev",
    "bat_hr_pa_l10", "opp_pit_barrel_bbe_prev", "opp_pit_hr_bbe_prev", "opp_pit_hr_l5",
    "opp_pit_barrel_l5", "bat_n_prior_games",
] + CREATIVE_BAT
BAT_FEATURE_SETS = {"BAT_BASE": BAT_BASE, "BAT_CEILING": BAT_CEILING}
BAT_FOLDS = [{"name": "F1", "train": [2023], "test": 2024},
             {"name": "F2", "train": [2023, 2024], "test": 2025}]
TB_RUNGS = [2, 3, 4, 5]
TB_RIGHT_RUNGS = [3, 4, 5]


def evaluate_batter(fb):
    log("evaluating batter TB / HR right-tail ceilings (F1/F2 outcomes; no market prices) ...")
    out = {"folds": {}, "tables": [], "skew": {}, "f3_2026": {
        "status": "INCONCLUSIVE",
        "reason": "No 2026 batter-game TB/HR outcomes locally (sc_batter_game covers 2023-2025 only); no local MLB batter-prop market prices (Kalshi KXMLBHIT/HR/HRR/TB candle folders empty; fs_parlay_legs/odds_hist MLB rows=0; odds_api_historical has no sport=mlb). Batter market gate INCONCLUSIVE / forward-shadow pending 2027 spring."}}
    for fold in BAT_FOLDS:
        tr = fb[fb["season"].isin(fold["train"])].copy()
        te = fb[fb["season"] == fold["test"]].copy()
        out["folds"][fold["name"]] = dict(
            train_seasons=fold["train"], test_season=fold["test"],
            n_train=int(len(tr)), n_test=int(len(te)),
            train_min=str(tr["slate_date"].min()), train_max=str(tr["slate_date"].max()),
            test_min=str(te["slate_date"].min()), test_max=str(te["slate_date"].max()),
            n_test_games=int(te["game_pk"].nunique()),
            n_test_et_dates=int(te["slate_date"].nunique()),
            n_test_batters=int(te["batter"].nunique()),
            gid_overlap=int(len(set(tr["game_pk"]).intersection(set(te["game_pk"])))),
            train_before_test=bool(str(tr["slate_date"].max()) < str(te["slate_date"].min())),
            models={},
        )
        for target, y_col, rungs, right_rungs in (
            ("tb", "y_tb", TB_RUNGS, TB_RIGHT_RUNGS),
            ("hr", "y_hr", [1], [1]),
        ):
            for vname, cols in BAT_FEATURE_SETS.items():
                m = train_nb2(tr, cols, y_col, "bat_pa_expected", lam=2.0, off_clip=(2.0, 6.0))
                mu, alpha = predict_nb2(te, m, "bat_pa_expected", off_clip=(2.0, 6.0))
                out["folds"][fold["name"]]["models"][f"{target}_{vname}"] = dict(
                    alpha=m["alpha"], nll=m["nll"], success=m["success"], nit=m["nit"],
                    n_features=len(cols), y_mean=m["y_mean"])
                for r in rungs:
                    p_m = nb2_survival(mu, alpha, np.full(len(te), float(r)))
                    p_prior = float((tr[y_col].to_numpy(float) >= r).mean())
                    y_r = (te[y_col].to_numpy(float) >= r).astype(float)
                    pm = np.clip(p_m, 1e-6, 1 - 1e-6)
                    ppr = float(np.clip(p_prior, 1e-6, 1 - 1e-6))
                    br_m = float(np.mean((pm - y_r) ** 2))
                    br_p = float(np.mean((ppr - y_r) ** 2))
                    ll_m = float(np.mean(-(y_r * np.log(pm) + (1 - y_r) * np.log(1 - pm))))
                    ll_p = float(np.mean(-(y_r * np.log(ppr) + (1 - y_r) * np.log(1 - ppr))))
                    slope = float(np.polyfit(pm, y_r, 1)[0]) if pm.std() > 1e-9 else None
                    out["tables"].append(dict(
                        fold=fold["name"], target=target, variant=vname, rung=int(r),
                        n=int(len(te)), player_games=int(len(te)),
                        games=int(te["game_pk"].nunique()),
                        et_dates=int(te["slate_date"].nunique()),
                        hit_rate=float(y_r.mean()), mean_p_model=float(pm.mean()),
                        p_prior=p_prior, brier_model=br_m, brier_prior=br_p,
                        logloss_model=ll_m, logloss_prior=ll_p,
                        gain_brier=br_p - br_m, gain_logloss=ll_p - ll_m,
                        calib_slope=slope))
                # formal tests for BAT_CEILING on right-tail rungs pooled
                if vname == "BAT_CEILING":
                    rows = []
                    for r in right_rungs:
                        p_m = nb2_survival(mu, alpha, np.full(len(te), float(r)))
                        p_prior = float((tr[y_col].to_numpy(float) >= r).mean())
                        rows.append(pd.DataFrame({
                            "game_pk": te["game_pk"].to_numpy(),
                            "slate_date": te["slate_date"].to_numpy(),
                            "y": (te[y_col].to_numpy(float) >= r).astype(float),
                            "p_model": p_m, "p_prior": np.full(len(te), p_prior),
                        }))
                    zr = pd.concat(rows, ignore_index=True)
                    fam = f"{target}_right_tail"
                    for metric in ("brier", "logloss"):
                        add_gain_test("batter", fold["name"], vname, metric, "B0_prior",
                                      fam, zr, "p_model", "p_prior")
        # empirical vs prior-implied skewness (market-implied NA)
        for target, y_col, rungs in (("tb", "y_tb", TB_RUNGS), ("hr", "y_hr", [1])):
            vals = te[y_col].to_numpy(float)
            tr_vals = tr[y_col].to_numpy(float)
            tr_p = tr_vals / max(tr_vals.sum(), 1.0)
            kmax = 8 if target == "tb" else 1
            ks = np.arange(kmax + 1, dtype=float)
            pmf = np.array([float(np.mean(tr_vals == k)) for k in ks])
            if pmf.sum() > 0:
                pmf = pmf / pmf.sum()
            m = float(np.sum(ks * pmf))
            var = float(np.sum(pmf * (ks - m) ** 2))
            prior_skew = float(np.sum(pmf * (ks - m) ** 3) / (var ** 1.5)) if var > 0 else None
            out["skew"][f"{fold['name']}_{target}"] = dict(
                empirical_mean=float(vals.mean()),
                empirical_skew=float(skew(vals)) if len(vals) > 2 and np.std(vals) > 0 else None,
                prior_implied_mean=m, prior_implied_skew=prior_skew,
                market_implied=None,
                note="Market-implied tail unavailable (no local MLB batter-prop prices); prior-implied tail reported instead.")
    return out


def candidate_sweep_batter(fb):
    log("running batter creative candidate sweep (strict WF F1/F2) ...")
    rows = []
    for cname in CREATIVE_BAT:
        cols = BAT_BASE + [cname]
        fold_pass = {}
        for fold in BAT_FOLDS:
            tr = fb[fb["season"].isin(fold["train"])]
            te = fb[fb["season"] == fold["test"]].copy()
            m = train_nb2(tr, cols, "y_tb", "bat_pa_expected", lam=2.0, off_clip=(2.0, 6.0))
            mu, alpha = predict_nb2(te, m, "bat_pa_expected", off_clip=(2.0, 6.0))
            zrows = []
            for r in TB_RIGHT_RUNGS:
                p_m = nb2_survival(mu, alpha, np.full(len(te), float(r)))
                p_prior = float((tr["y_tb"].to_numpy(float) >= r).mean())
                zrows.append(pd.DataFrame({
                    "game_pk": te["game_pk"].to_numpy(), "slate_date": te["slate_date"].to_numpy(),
                    "y": (te["y_tb"].to_numpy(float) >= r).astype(float),
                    "p_model": p_m, "p_prior": np.full(len(te), p_prior),
                }))
            zz = pd.concat(zrows, ignore_index=True)
            y = zz["y"].to_numpy(float)
            pm = np.clip(zz["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
            pp = np.clip(zz["p_prior"].to_numpy(float), 1e-6, 1 - 1e-6)
            gain = (pp - y) ** 2 - (pm - y) ** 2
            bs = boot_mean_gain_by_cluster(gain, zz["game_pk"].to_numpy(), B=B_BOOT, seed=SEED)
            rec = dict(group="batter_sweep", candidate=cname, fold=fold["name"],
                       n=int(len(zz)), gain_brier=bs["mean"], ci_low=bs["ci95"][0],
                       ci_high=bs["ci95"][1], p=bs["p_one_sided"],
                       pass_fold=bool(bs["p_one_sided"] is not None and bs["p_one_sided"] < 0.05 and bs["mean"] > 0))
            rows.append(rec)
            SWEEPS.append(rec)
            fold_pass[fold["name"]] = rec["pass_fold"]
        rows.append(dict(group="batter_sweep", candidate=cname, summary=True,
                         pass_F1=fold_pass.get("F1"), pass_F2=fold_pass.get("F2"),
                         pass_F1_F2=bool(fold_pass.get("F1") and fold_pass.get("F2"))))
    return rows


# ---------------------------------------------------------------------------
# FROZEN EVALUATOR + BLIND RECOMPUTE (temp dumps deleted after)
# ---------------------------------------------------------------------------
def run_frozen_eval(q, variants=(('K_CEILING', 'p_yes_K_CEILING'), ('K_INTERACT', 'p_yes_K_INTERACT'))):
    log("running frozen_evaluator + blind_recompute on primary F3 high_alt predictions ...")
    WORK.mkdir(parents=True, exist_ok=True)
    fsum = {"variants": {}, "preds_rows": 0}
    blind_summary = None
    hi = q[q["rung_family"] == "high_alt"].copy()
    if len(hi) < 40:
        return {"variants": {}, "preds_rows": 0, "error": "high_alt rows < 40"}, None
    primary = None
    for vname, pc in variants:
        z = hi.copy()
        pdf = pd.DataFrame({
            "date": z["slate_date"].astype(str).to_numpy(),
            "outcome": z["y_yes"].astype(float).to_numpy(),
            "p_market": z["mid"].astype(float).to_numpy(),
            "p_model": z[pc].astype(float).to_numpy(),
            "gid": z["game_pk"].astype(str).to_numpy(),
            "split": "f3", "fee_type": "taker", "fee_series": "standard",
        })
        if primary is None:
            primary = pdf.copy()
        tag = re.sub(r"[^A-Za-z0-9_]", "_", f"fbq833_F3_high_alt_{vname}")
        tmp_csv = WORK / f"tmp_preds_{tag}.csv"
        outj = WORK / f"tmp_eval_{tag}.json"
        pdf.to_csv(tmp_csv, index=False)
        fsum["preds_rows"] += int(len(pdf))
        cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", f"F3_high_alt_{vname}",
               "--family", "fbq833_mlb_pitcher_k_batter_power_right_tail",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            try:
                fsum["variants"][vname] = json.load(open(outj))
            except Exception:
                fsum["variants"][vname] = {"error": "json_read_failed"}
        else:
            fsum["variants"][vname] = {"error": (r.stderr or r.stdout)[-600:]}
        try:
            outj.unlink(); tmp_csv.unlink()
        except Exception:
            pass
    try:
        tag = re.sub(r"[^A-Za-z0-9_]", "_", "fbq833_F3_high_alt_primary")
        tmp_csv = WORK / f"tmp_preds_{tag}.csv"
        outj = WORK / f"tmp_claimed_{tag}.json"
        primary.to_csv(tmp_csv, index=False)
        y = primary["outcome"].to_numpy(float)
        pm = np.clip(primary["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
        claimed = dict(
            n=int(len(primary)),
            brier=float(np.mean((pm - y) ** 2)),
            log_loss=float(np.mean(-(y * np.log(pm) + (1 - y) * np.log(1 - pm)))),
        )
        fv = fsum["variants"].get("K_CEILING", {})
        mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
        try:
            if mm.get("brier") is not None:
                claimed["brier"] = float(mm["brier"])
            if mm.get("log_loss") is not None:
                claimed["log_loss"] = float(mm["log_loss"])
        except Exception:
            pass
        json.dump(claimed, open(outj, "w"))
        bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                "--claimed", str(outj), "--tol", "0.01", "--min-n", "40", "--json"]
        br = subprocess.run(bcmd, capture_output=True, text=True)
        try:
            blind_summary = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:], "code": br.returncode}
        except Exception:
            blind_summary = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:],
                             "code": br.returncode}
        for pth in (outj, tmp_csv):
            try:
                pth.unlink()
            except Exception:
                pass
        blind_summary["variant"] = "F3_high_alt_K_CEILING"
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# MULTIPLICITY / GATES / VERDICT
# ---------------------------------------------------------------------------
def apply_multiplicity(tests, key_prefix=""):
    ps = np.array([float(t["p"]) if t.get("p") is not None else 1.0 for t in tests])
    qb = bh_adjust(ps) if len(ps) else np.array([])
    qh = holm_adjust(ps) if len(ps) else np.array([])
    for i, t in enumerate(tests):
        t[key_prefix + "q_bh"] = float(qb[i]) if len(ps) else None
        t[key_prefix + "q_holm"] = float(qh[i]) if len(ps) else None
    return dict(
        n_tests=int(len(tests)),
        n_bh_0_05=int(np.sum(qb <= 0.05)) if len(ps) else 0,
        n_holm_0_05=int(np.sum(qh <= 0.05)) if len(ps) else 0,
        n_sig_gain=int(sum(1 for t in tests if t.get("gain") is not None and t["p"] is not None
                           and t["p"] <= 0.05 and t["gain"] > 0)),
    )


def compute_gates(tests, sweeps, kalshi_audit, k_mkt, inv):
    # ROI cell pass: both gid and date clusters ci_low>0, q_bh<=0.05, n>=50
    roi_by_cell = defaultdict(dict)
    for t in tests:
        if t.get("group") == "k_f3_roi":
            roi_by_cell[t["cell"]][t["cluster"]] = t
    roi_pass_cells = []
    for cell, d in roi_by_cell.items():
        g = d.get("gid"); dt = d.get("date")
        if g is None or dt is None:
            continue
        ok = (g.get("n", 0) >= MIN_CELL_N and g.get("roi") is not None and g["roi"] > 0
              and g.get("ci_low") is not None and g["ci_low"] > 0
              and dt.get("ci_low") is not None and dt["ci_low"] > 0
              and (g.get("q_bh") is not None and g["q_bh"] <= 0.05)
              and (dt.get("q_bh") is not None and dt["q_bh"] <= 0.05))
        if ok:
            roi_pass_cells.append(cell)
    # K F3 beat Kalshi mid on Brier and LogLoss with q<=0.05 and CI low >0
    beat_mid = {}
    for vname in ("K_CEILING", "K_INTERACT"):
        ok_metrics = {}
        for metric in ("brier", "logloss"):
            recs = [t for t in tests if t.get("group") == "k_f3_market" and t.get("variant") == vname
                    and t.get("metric") == metric and t.get("baseline") == "B1_market_close_mid"]
            ok = bool(recs) and all(
                r.get("gain") is not None and r["gain"] > 0 and r.get("ci_low") is not None and r["ci_low"] > 0
                and r.get("q_bh") is not None and r["q_bh"] <= 0.05 for r in recs)
            ok_metrics[metric] = ok
        beat_mid[vname] = bool(ok_metrics.get("brier") and ok_metrics.get("logloss"))
    k_f3_beats_kalshi_both = any(beat_mid.values())
    # K outcome right-tail improvement vs prior in all folds (calibration diagnostic)
    k_out_ok = {}
    for fold in ("F1", "F2", "F3"):
        ok = True
        for vname in ("K_CEILING", "K_INTERACT"):
            for metric in ("brier", "logloss"):
                recs = [t for t in tests if t.get("group") == "k_outcome" and t.get("fold") == fold
                        and t.get("variant") == vname and t.get("metric") == metric]
                if not recs or not all(r.get("gain") is not None and r["gain"] > 0
                                       and r.get("ci_low") is not None and r["ci_low"] > 0
                                       and r.get("q_bh") is not None and r["q_bh"] <= 0.05 for r in recs):
                    ok = False
        k_out_ok[fold] = ok
    # batter F1/F2 outcome right-tail improvement vs prior
    bat_ok = {}
    for fold in ("F1", "F2"):
        for target in ("tb", "hr"):
            ok = True
            for metric in ("brier", "logloss"):
                recs = [t for t in tests if t.get("group") == "batter" and t.get("fold") == fold
                        and t.get("family") == f"{target}_right_tail" and t.get("metric") == metric]
                if not recs or not all(r.get("gain") is not None and r["gain"] > 0
                                       and r.get("ci_low") is not None and r["ci_low"] > 0
                                       and r.get("q_bh") is not None and r["q_bh"] <= 0.05 for r in recs):
                    ok = False
            bat_ok[f"{fold}_{target}"] = ok
    b1_f1f2_available = False
    batter_market_available = False
    dec2026_mlb = bool(inv.get("dec2026_coverage", {}).get("mlb_dec2026_present", False))
    k_et_dates = int(kalshi_audit.get("et_dates", 0))
    gates = dict(
        b1_market_close_f1f2_available=b1_f1f2_available,
        batter_market_available=batter_market_available,
        kalshi_2026_kxmlbks_et_dates=k_et_dates,
        kalshi_2026_kxmlbks_gate_ge15=bool(k_et_dates >= 15),
        kalshi_dec2026_mlb_present=dec2026_mlb,
        k_f3_beats_kalshi_mid_brier_and_logloss=k_f3_beats_kalshi_both,
        k_f3_beat_mid_by_variant=beat_mid,
        k_f3_roi_pass_cells=roi_pass_cells,
        k_f3_roi_pass=bool(len(roi_pass_cells) > 0),
        k_outcome_right_tail_beats_prior=k_out_ok,
        batter_right_tail_beats_prior=bat_ok,
        dual_baseline_satisfied=False if not b1_f1f2_available else k_f3_beats_kalshi_both,
        f3_dec2026_secondary_forward=("INCONCLUSIVE" if not dec2026_mlb else "TESTED"),
        batter_2026_f3="INCONCLUSIVE",
        season_2027_started=False,
    )
    gates["EDGE"] = bool(gates["dual_baseline_satisfied"] and gates["k_f3_roi_pass"]) if b1_f1f2_available else False
    gates["DEPLOYABLE_FIX"] = bool(gates["dual_baseline_satisfied"] and (k_f3_beats_kalshi_both or k_out_ok.get("F3")))
    # verdict
    if gates["EDGE"]:
        verdict = "EDGE"
    elif gates["DEPLOYABLE_FIX"]:
        verdict = "DEPLOYABLE FIX"
    elif gates["k_f3_beats_kalshi_mid_brier_and_logloss"] or gates["k_f3_roi_pass"]:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gates["verdict"] = verdict
    gates["verdict_note"] = (
        "EDGE and DEPLOYABLE FIX are structurally blocked because real-vig B1_market_close F1/F2 MLB prop prices "
        "and batter prop market prices are absent locally (dual-baseline gate not satisfiable). "
        + ("The testable 2026 KXMLBKS F3 Kalshi-mid gate did not show a BH-significant improvement or positive fee-adjusted ROI; "
           "F1/F2 book-baseline, batter market, 2026 batter outcomes and 2027 fold are INCONCLUSIVE / forward-shadow pending."
           if verdict == "NO EDGE" else
           "The testable 2026 KXMLBKS F3 gate showed a signal, but F1/F2 real-vig book baseline and batter market fields are absent; "
           "forward-shadow pending 2027 spring.")
    )
    return gates


# ---------------------------------------------------------------------------
# REPORT + MASTER APPEND + MAIN
# ---------------------------------------------------------------------------
def f4(x):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if math.isnan(v) or math.isinf(v):
            return "NA"
        return f"{v:.4f}"
    except Exception:
        return str(x)


def pct(x):
    if x is None:
        return "NA"
    try:
        return f"{100.0 * float(x):+.2f}%"
    except Exception:
        return str(x)


def build_report(r):
    L = []
    inv = r["data_inventory"]
    g = r["gates"]
    m = r["multiplicity"]
    kal = r["kalshi_panel_audit"]
    L.append("# FBQ-833: MLB 2027 Right-tail Ceiling YES T9: Pitcher Strikeout Ceilings "
             "(CSW%, Stuff+ proxy, Opponent Whiff, Umpire Zone) and Batter Total-Bases/HR "
             "Ceilings (Barrel Rate, Fly-ball Pitcher, Park, Temperature, Wind) with a Data Gate")
    L.append("")
    L.append("Research only. Zero live wiring. Read-only derived parquets / JSON / CSV and read-only "
             "SQLite audit (`?mode=ro`); no bets/orders/API calls; no secrets; no git commit/push; "
             "local Python + NumPy/SciPy/DuckDB compute.")
    L.append("")
    L.append(f"Generated: {r['generated_utc']}")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']})")
    L.append("")
    L.append(f"- **Gates:** K 2026 KXMLBKS real panel ET dates={g['kalshi_2026_kxmlbks_et_dates']} "
             f"(>=15 gate={g['kalshi_2026_kxmlbks_gate_ge15']}); B1_market_close F1/F2 available={g['b1_market_close_f1f2_available']}; "
             f"batter prop market available={g['batter_market_available']}; Dec-2026 quote_time_log MLB records={g['kalshi_dec2026_mlb_present']} "
             f"(Dec-2026 secondary forward check={g['f3_dec2026_secondary_forward']}); batter 2026 F3={g['batter_2026_f3']}; "
             f"2027 season started={g['season_2027_started']}.")
    L.append(f"- **Gate results:** K F3 beats Kalshi mid on Brier+LogLoss={g['k_f3_beats_kalshi_mid_brier_and_logloss']} "
             f"(by variant {g['k_f3_beat_mid_by_variant']}); K F3 fee-adjusted ROI passing cells={g['k_f3_roi_pass_cells']}; "
             f"K outcome right-tail beats prior={g['k_outcome_right_tail_beats_prior']}; "
             f"batter right-tail beats prior={g['batter_right_tail_beats_prior']}.")
    L.append(f"- **Multiplicity (formal battery):** formal tests={m['n_tests']}; BH q<=0.05={m['n_bh_0_05']}; "
             f"Holm<=0.05={m['n_holm_0_05']}; BH-significant gain cells={m['n_sig_gain']}. "
             f"Sweep family: tests={r['multiplicity_sweeps']['n_tests']}, BH<=0.05={r['multiplicity_sweeps']['n_bh_0_05']}, "
             f"Holm<=0.05={r['multiplicity_sweeps']['n_holm_0_05']}.")
    L.append("")
    L.append("## 0. Strongest counterargument first\n")
    L.append("- Local MLB inventory is minimal: `research/mlb_specialist/data/` subfolders are empty, "
             "`samples/sc.csv` is one day (2025-07-04, 15 games, 4,424 pitches), `samples/pf.csv` is an HTML page, "
             "and there are no MLB rows in `fs_parlay_legs.parquet`, `data/odds_hist.db`, `odds_api_historical`, "
             "Dec-2026 `quote_time_log`, `results.jsonl`, or `shadow_sim.parquet`. There are no local real-vig "
             "MLB player-prop book prices for 2024/2025 (B1_market_close F1/F2 absent) and no local batter TB/HR "
             "prop market prices in any season. 2026 batter-game outcomes are absent (`sc_batter_game` stops at 2025).")
    L.append("- Only the 2026 KXMLBKS strikeout ladder (derived by FBQ-529 from Kalshi candlesticks) supplies a real "
             "MLB player-prop market panel; it is single-season (2026), so the F1/F2 real-vig book-ladder baseline "
             "cannot be built and the dual-baseline EDGE gate cannot be met. The MLB specialist backtests already "
             "found the market beat the K and outs models on Brier vs Kalshi mid. High strikeout alt rungs also "
             "carry thin liquidity, wide relative spread, and the exact taker fee. 2027 Opening Day (Mar 24 2027) "
             "is in the future, so the 2027 ceiling fold is forward-shadow only.\n")
    L.append("## 1. Data inventory audit (exact)\n")
    L.append("- `research/mlb_specialist/data/` subfolders: " + json.dumps(
        {k: v["n_files"] for k, v in inv.get("mlb_specialist_data", {}).items()}) + " files.")
    samp = inv.get("mlb_specialist_samples", {})
    L.append("- `research/mlb_specialist/samples/`: " + json.dumps(samp)[:900])
    f529 = inv.get("fbq529_work", {})
    L.append("- FBQ-529 derived work inputs (`fbq529_work/`): games_2023..2026 rows="
             + json.dumps({k: v.get("rows") for k, v in f529.items() if k.startswith("games_")})
             + "; box_starters rows=" + json.dumps({k: v.get("rows") for k, v in f529.items() if k.startswith("box_")})
             + "; kalshi_k_quotes rows=" + str(f529.get("kalshi_k_quotes.parquet", {}).get("rows")) + ".")
    sca = inv.get("fbq529_sc_agg", {})
    L.append("- FBQ-529 Statcast pitch aggregates (`fbq529_work/sc_agg/`): " + json.dumps(
        {k: [v.get("rows"), v.get("game_date_min"), v.get("game_date_max")] for k, v in sca.items()})[:900])
    f530 = inv.get("fbq530_work", {})
    L.append("- FBQ-530 derived work inputs (`fbq530_work/`): games_panel rows="
             + str(f530.get("games_panel.parquet", {}).get("rows"))
             + " seasons=" + str(f530.get("games_panel.parquet", {}).get("seasons"))
             + "; sbr_venues_runs rows=" + str(f530.get("sbr_venues_runs.parquet", {}).get("rows"))
             + "; sc_batter_game rows=" + json.dumps({k: v.get("rows") for k, v in f530.items() if k.startswith("sc_batter_game_")})
             + "; sc_pitcher_game rows=" + json.dumps({k: v.get("rows") for k, v in f530.items() if k.startswith("sc_pitcher_game_")}) + ".")
    L.append("- `fs_parlay_legs.parquet`: rows=" + str(inv.get("fs_parlay_legs", {}).get("rows"))
             + ", sports=" + json.dumps(inv.get("fs_parlay_legs", {}).get("sports"))
             + ", MLB rows=" + str(inv.get("fs_parlay_legs", {}).get("mlb_rows"))
             + ", translated_main_fair rows=" + str(inv.get("fs_parlay_legs", {}).get("price_sources", {}).get("translated_main_fair")) + ".")
    oh = inv.get("odds_hist_db", {})
    L.append("- `data/odds_hist.db` (read-only `?mode=ro` audit): events=" + str(oh.get("events_rows"))
             + " by_sport=" + json.dumps(oh.get("events_by_sport"))
             + " MLB=" + str(oh.get("events_mlb_rows"))
             + "; prop_lines=" + str(oh.get("prop_lines_rows"))
             + " by_sport=" + json.dumps(oh.get("prop_lines_by_sport"))
             + " MLB=" + str(oh.get("prop_lines_mlb_rows")) + ".")
    L.append("- `data/odds_api_historical/event_odds/` sport dirs=" + json.dumps(inv.get("odds_api_historical"))
             + "; shadow_sim rows=" + str(inv.get("shadow_sim", {}).get("rows"))
             + " sports=" + json.dumps(inv.get("shadow_sim", {}).get("sports"))
             + " MLB rows=" + str(inv.get("shadow_sim", {}).get("mlb_rows"))
             + "; maker_fill_simulator present=" + str(inv.get("maker_fill_simulator_present")) + ".")
    cov = inv.get("dec2026_coverage", {})
    L.append("- Dec-2026 coverage audit: quote_time_log " + json.dumps(cov.get("quote_time_log"))[:700]
             + "; results.jsonl=" + json.dumps(cov.get("results_jsonl"))
             + "; full F3 global coverage gate=" + str(cov.get("full_dec2026_coverage_gate"))
             + "; MLB Dec-2026 present=" + str(cov.get("mlb_dec2026_present")) + ".")
    L.append("- Local 2026 KXMLBKS derived panel: " + json.dumps(inv.get("kalshi_2026_kxmlbks_derived"))[:700] + ".")
    L.append("")
    L.append("## 2. Ingest specification and forward-shadow plan\n")
    L.append("- **Required data for full MLB 2027 ceiling study (not present locally):** (a) multi-season Statcast "
             "pitch-level data 2022-2027: called-strike + whiff (CSW%), velo/spin/movement (Stuff+ proxy), zone/called-strike "
             "by umpire (HP ump id), batter barrel/hard-hit/launch angle/bb_type (fly-ball pitcher), batter game TB/HR/PA; "
             "(b) probable/actual starters and lineups with timestamps; (c) park factors (multi-season venue runs/HR); "
             "(d) game weather temperature and wind direction/speed; (e) real-vig sportsbook MLB player-prop odds with "
             "open/close timestamps for strikeouts, total bases and home runs (including alternate rungs); "
             "(f) pregame Kalshi MLB prop quotes (bid/ask, depth) joined to settled results.")
    L.append("- **Kalshi MLB series to capture forward from 2027 spring training:** `KXMLBKS` (pitcher strikeouts, "
             "all alt rungs), `KXMLBTB` (batter total bases), `KXMLBHR` (batter home runs), `KXMLBHIT` (batter hits), "
             "`KXMLBHRR` (hits+runs+RBI). Capture pregame bid/ask snapshots on a fixed horizon (e.g. 24h/6h/1h/10m) "
             "and at least one pre-tip quote per rung, with ET slate_date conversion and settled result mapping.")
    L.append("- **Forward-shadow plan:** starting 2027-03-24 Opening Day, record pregame Kalshi quotes for the five "
             "series above into the quote_time_log-style store, join to results.jsonl, require >=15 ET dates and "
             ">=23k legs for the F3 gate, run the frozen 2026-fit ceiling model (no refit) on 2027 games, and ingest "
             "real-vig book prop ladders (open/close) for B1_market_close. Until then, do not download from paid sources; "
             "no edge claim is made.\n")
    L.append("## 3. Fixed split, features and guardrails\n")
    L.append("- **Fixed split (MLB seasons):** F1 train 2023 -> test 2024; F2 train 2023+2024 -> test 2025; "
             "F3 train 2023+2024+2025 (frozen prior-season fit) -> test 2026 season (YTD prior to 2027 Opening Day); "
             "2027 season has not started. Zero game_pk overlap between train and test; Nov 28-29 excluded; "
             "all features strictly prior-date causal. Dec-2026 real-ask legs are the zero-refit secondary forward check "
             "(MLB offseason: 0 MLB legs -> INCONCLUSIVE).")
    L.append("- **K ceiling model:** NB2 count regression (log link, offset log expected batters faced), analytic-gradient "
             "L-BFGS-B with L2; survival P(K>=rung) prices YES rungs; feature sets="
             + json.dumps(r["feature_sets"]) + ".")
    L.append("- **New candidate variables (strict WF, mechanism):** K: CSW% (called+whiff)/pitches, Stuff+ proxy "
             "(FB velo + whiff + CSW z-composite), opponent lineup whiff/K rate vs pitcher hand, umpire OZ called-strike "
             "zone expansion index; interactions " + ", ".join(CREATIVE_K) + ". Batter: barrel/hard-hit/TB/HR prior rates, "
             "opposing-starter fly-ball/hard-contact proxy (barrel+HR allowed; no bb_type locally), park run factor, temp, "
             "wind-out; interactions " + ", ".join(CREATIVE_BAT) + ".")
    L.append("- **Guardrails:** translated_main_fair rows used=0 (MLB rows=0 in fs_parlay_legs); real Kalshi 2026 "
             "KXMLBKS mid/ask only for F3 K (spread<=0.05, exact ceil taker fee ceil(7*p*(1-p))/100, DNP excluded); "
             "ET slate_date joins; no maker claim (shadow_sim MLB rows=0); no paid-feed lookahead; read-only SQLite "
             "audit only (`?mode=ro`); no live/API/bets/secrets/git push.\n")
    L.append("## 4. Folds and model fits\n")
    for fn, fv in r["k_folds"].items():
        L.append(f"- K {fn}: train={fv['train_seasons']} -> test={fv['test_season']}; n_train={fv['n_train']:,}, "
                 f"n_test={fv['n_test']:,}, test dates={fv['test_min']}..{fv['test_max']}, "
                 f"ET dates={fv['n_test_et_dates']}, games={fv['n_test_games']:,}, overlap={fv['gid_overlap']}, "
                 f"train_before_test={fv['train_before_test']}; models="
                 + json.dumps({k: {"alpha": round(v["alpha"], 4), "nll": round(v["nll"], 2), "success": v["success"]}
                               for k, v in fv["models"].items()}) + ".")
    for fn, fv in r["batter_folds"].items():
        L.append(f"- Batter {fn}: train={fv['train_seasons']} -> test={fv['test_season']}; n_train={fv['n_train']:,}, "
                 f"n_test={fv['n_test']:,}, test dates={fv['test_min']}..{fv['test_max']}, "
                 f"ET dates={fv['n_test_et_dates']}, games={fv['n_test_games']:,}, batter-games={fv['n_test_batters']} "
                 f"unique batters, overlap={fv['gid_overlap']}, train_before_test={fv['train_before_test']}.")
    L.append("")
    return L


def build_report_rest(r, L):
    g = r["gates"]
    kal = r["kalshi_panel_audit"]
    km = r["k_market"]
    L.append("## 5. Kalshi 2026 KXMLBKS F3 right-tail ceiling accounting\n")
    L.append("- Panel audit: " + json.dumps(kal)[:1000])
    L.append("- **Right-tail rung families** (normal_line = rung with pregame mid closest to 0.50 per pitcher-game; "
             "high_alt = >=+2 K above normal line; ask = real Kalshi YES ask; fee = exact ceil(7*p*(1-p))/100; "
             "ROI = fee-adjusted taker ROI per $1 contract):")
    L.append("")
    L.append("| family | n | player-games | games | ET dates | YES hit | mean ask | mean mid | hit-ask | mean fee | ROI | mean p_model(K_CEILING) | mean p_model(K_INTERACT) | brier model K_CEILING | brier mid | logloss model K_CEILING | logloss mid |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fam in ("normal_line", "alt_below", "alt_plus1", "high_alt"):
        c = km["rung_families"].get(fam)
        if not c:
            continue
        L.append(f"| {fam} | {c['n']} | {c['player_games']} | {c['games']} | {c['et_dates']} | {f4(c['hit_rate'])} | "
                 f"{f4(c['mean_ask'])} | {f4(c['mean_mid'])} | {f4(c['hit_minus_ask'])} | {f4(c['mean_fee'])} | "
                 f"{pct(c['roi_post_fee'])} | {f4(c.get('mean_p_yes_K_CEILING'))} | {f4(c.get('mean_p_yes_K_INTERACT'))} | "
                 f"{f4(c.get('brier_p_yes_K_CEILING'))} | {f4(c['brier_mid'])} | {f4(c.get('logloss_p_yes_K_CEILING'))} | {f4(c['logloss_mid'])} |")
    L.append("")
    L.append("- **Each high alt rung (delta above normal):**")
    L.append("")
    L.append("| cell | n | player-games | games | ET dates | hit | mean ask | hit-ask | fee | ROI | mean p(K_INTERACT) | brier model | brier mid | logloss model | logloss mid |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for lab, c in km["right_tail_by_rung"].items():
        if not c:
            continue
        L.append(f"| {lab} | {c['n']} | {c['player_games']} | {c['games']} | {c['et_dates']} | {f4(c['hit_rate'])} | "
                 f"{f4(c['mean_ask'])} | {f4(c['hit_minus_ask'])} | {f4(c['mean_fee'])} | {pct(c['roi_post_fee'])} | "
                 f"{f4(c.get('mean_p_yes_K_INTERACT'))} | {f4(c.get('brier_p_yes_K_INTERACT'))} | {f4(c['brier_mid'])} | "
                 f"{f4(c.get('logloss_p_yes_K_INTERACT'))} | {f4(c['logloss_mid'])} |")
    L.append("")
    L.append("- Per-k_line table (k=1..14): " + json.dumps({k: {"n": v["n"], "hit": round(v["hit_rate"], 4),
             "ask": round(v["mean_ask"], 4), "mid": round(v["mean_mid"], 4),
             "roi": round(v["roi_post_fee"], 4) if v["roi_post_fee"] is not None else None,
             "brier_mid": round(v["brier_mid"], 4)} for k, v in km["by_k_line"].items()})[:1500])
    L.append("- **Tail calibration (high_alt):** " + json.dumps(km.get("high_alt_tail_calibration")))
    L.append("- **Exceedance ratio (empirical YES hit / market-implied mid) by k_line:** " + json.dumps(
        {k: {"n": v["n"], "emp": round(v["empirical"], 4), "mid": round(v["mean_mid"], 4),
             "excess_vs_mid": round(v["exceedance_vs_mid"], 3) if v["exceedance_vs_mid"] else None}
         for k, v in km["exceedance"].items() if int(k) >= 6})[:1200])
    L.append("- **Skewness (pitcher-games):** " + json.dumps(km.get("skew"))[:800])
    L.append("- **Price-matched placebo cells:**")
    L.append("")
    L.append("| cell | n_cand | hit_cand | ask_cand | ROI_cand | n_plac | hit_plac | ask_plac | ROI_plac | brier_model_cand | brier_mid_cand | brier_model_plac | brier_mid_plac |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for cell, c in km["candidate_cells"].items():
        p = km["placebo"].get(cell)
        if not c:
            continue
        L.append(f"| {cell} | {c['n']} | {f4(c['hit_rate'])} | {f4(c['mean_ask'])} | {pct(c['roi_post_fee'])} | "
                 f"{(p['n'] if p else 'NA')} | {f4(p['hit_rate']) if p else 'NA'} | {f4(p['mean_ask']) if p else 'NA'} | "
                 f"{pct(p['roi_post_fee']) if p else 'NA'} | {f4(c.get('brier_p_yes_K_INTERACT'))} | {f4(c['brier_mid'])} | "
                 f"{f4(p.get('brier_p_yes_K_INTERACT')) if p else 'NA'} | {f4(p['brier_mid']) if p else 'NA'} |")
    L.append("")
    L.append("## 6. K F3 market OOS vs Kalshi mid / real ask (cluster 95% CI, B=2000)\n")
    L.append("| group | fold | variant | metric | baseline | family | cluster | n | model | base | gain | 95% CI | p | q_BH | q_Holm |")
    L.append("|---|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|")
    for t in r["tests"]:
        if t.get("group") != "k_f3_market":
            continue
        L.append(f"| {t['group']} | {t['fold']} | {t['variant']} | {t['metric']} | {t['baseline']} | {t['family']} | "
                 f"{t['cluster']} | {t['n']} | {f4(t['model_score'])} | {f4(t['base_score'])} | {f4(t['gain'])} | "
                 f"[{f4(t['ci_low'])}, {f4(t['ci_high'])}] | {f4(t['p'])} | {f4(t.get('q_bh'))} | {f4(t.get('q_holm'))} |")
    L.append("")
    L.append("- **ROI cells (real YES ask, exact fee, n>=50 gate):**")
    L.append("")
    L.append("| cell | cluster | n | hit | mean ask | fee | ROI | 95% CI | p | q_BH |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|")
    for t in r["tests"]:
        if t.get("group") != "k_f3_roi" or t.get("cluster") != "gid":
            continue
        L.append(f"| {t['cell']} | gid | {t['n']} | {f4(t.get('hit_rate'))} | {f4(t.get('mean_ask'))} | "
                 f"{f4(t.get('mean_fee'))} | {pct(t.get('roi'))} | [{f4(t.get('ci_low'))}, {f4(t.get('ci_high'))}] | "
                 f"{f4(t.get('p'))} | {f4(t.get('q_bh'))} |")
    L.append("")
    L.append("## 7. Batter TB / HR right-tail ceilings (F1/F2 outcomes; no local market prices)\n")
    L.append("| fold | target | variant | rung | n | games | ET dates | hit | mean p_model | p_prior | brier model | brier prior | logloss model | logloss prior | calib slope |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for t in r["batter_tables"]:
        L.append(f"| {t['fold']} | {t['target']} | {t['variant']} | {t['rung']} | {t['n']} | {t['games']} | "
                 f"{t['et_dates']} | {f4(t['hit_rate'])} | {f4(t['mean_p_model'])} | {f4(t['p_prior'])} | "
                 f"{f4(t['brier_model'])} | {f4(t['brier_prior'])} | {f4(t['logloss_model'])} | "
                 f"{f4(t['logloss_prior'])} | {f4(t.get('calib_slope'))} |")
    L.append("")
    L.append("- Batter skewness: " + json.dumps(r["batter_skew"])[:700])
    L.append("- Batter F3 2026: " + json.dumps(r["batter_f3"])[:500])
    L.append("- Batter F1/F2 formal tests (BAT_CEILING vs B0_prior):")
    L.append("")
    L.append("| fold | target | metric | baseline | family | cluster | n | model | base | gain | 95% CI | p | q_BH |")
    L.append("|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|")
    for t in r["tests"]:
        if t.get("group") != "batter":
            continue
        L.append(f"| {t['fold']} | {t['family']} | {t['metric']} | {t['baseline']} | {t['family']} | {t['cluster']} | "
                 f"{t['n']} | {f4(t['model_score'])} | {f4(t['base_score'])} | {f4(t['gain'])} | "
                 f"[{f4(t['ci_low'])}, {f4(t['ci_high'])}] | {f4(t['p'])} | {f4(t.get('q_bh'))} |")
    L.append("")
    L.append("## 8. K outcome-only folds (2024/2025/2026) vs B0_prior\n")
    L.append("| fold | variant | rung | n | hit | mean p_model | p_prior | brier model | brier prior | logloss model | logloss prior |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fn, fv in r["k_folds"].items():
        for vname, mv in fv["models"].items():
            for t in mv.get("outcome_rungs", []):
                L.append(f"| {fn} | {vname} | {t['rung']} | {t['n']} | {f4(t['hit_rate'])} | {f4(t['mean_p_model'])} | "
                         f"{f4(t['p_prior'])} | {f4(t['brier_model'])} | {f4(t['brier_prior'])} | "
                         f"{f4(t['logloss_model'])} | {f4(t['logloss_prior'])} |")
    L.append("")
    L.append("- K outcome right-tail formal tests (r>=7, B0_prior): " + json.dumps(
        [{"fold": t["fold"], "variant": t["variant"], "metric": t["metric"], "cluster": t["cluster"],
          "n": t["n"], "gain": round(t["gain"], 5) if t["gain"] is not None else None,
          "ci": [round(t["ci_low"], 5) if t["ci_low"] is not None else None,
                 round(t["ci_high"], 5) if t["ci_high"] is not None else None],
          "p": t["p"], "q_bh": t.get("q_bh")} for t in r["tests"] if t.get("group") == "k_outcome"])[:1600])
    L.append("")
    L.append("## 9. Feature discovery sweep (diagnostic family, own BH/Holm)\n")
    L.append("- K creative candidates: " + json.dumps(
        [x for x in r["k_sweep"] if x.get("summary")])[:1200])
    L.append("- Batter creative candidates: " + json.dumps(
        [x for x in r["batter_sweep"] if x.get("summary")])[:1200])
    L.append("")
    L.append("## 10. Frozen evaluator + blind recompute\n")
    L.append("- Frozen evaluator (primary F3 high_alt K_CEILING vs Kalshi mid): " + json.dumps(r["frozen_evaluator"])[:1200])
    L.append("- Blind recompute: " + json.dumps(r["blind_recompute"])[:1200])
    L.append("- Temp prediction/claims CSV/JSON were created only for the evaluator and deleted after verification; "
             "no raw `_preds.csv` dump kept because the verdict is not an EDGE/DEPLOYABLE FIX winner (FBQ-667/disk hygiene).\n")
    L.append("## 11. Verdict rationale and limits\n")
    L.append(f"- **Verdict: {g['verdict']}** (EDGE=False if not met; DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}). " + g["verdict_note"])
    L.append("- **K 2026 F3 (only complete real MLB prop-market panel):** Kalshi KXMLBKS real mid/ask, 184 ET dates, "
             "2,379 games, 273 pitchers; the NB2 ceiling model (CSW%, Stuff+ proxy, opponent whiff, umpire zone, leash, "
             "park/weather, interactions) did not clear the dual-baseline requirement; F1/F2 real-vig B1_market_close "
             "is absent so EDGE/DEPLOYABLE FIX cannot be certified. ROI cells require >=50 bets and both gid/date "
             "cluster 95% CI lower bounds >0 with BH q<=0.05; passing cells=" + str(g["k_f3_roi_pass_cells"]) + ".")
    L.append("- **Batter TB/HR:** outcomes available 2023-2025 only (F1 test 2024, F2 test 2025 through 2025-08-16); "
             "no local market prices exist, so only sharp-close/prior-baseline calibration is reported; 2026 batter "
             "outcomes are absent and the 2027 ceiling fold is forward-shadow pending. Never claimable from book/prior "
             "prices alone.")
    L.append("- **Dec-2026 secondary forward check:** quote_time_log + results.jsonl global F3 coverage gate is True "
             "(23 ET dates, 65,198 legs, 30,799 results) but MLB legs=0 (offseason); MLB Dec-2026 real-ask check is "
             "INCONCLUSIVE; forward-shadow capture planned from 2027 spring training.")
    L.append("- **Maker:** shadow_sim MLB rows=0; maker_fill_simulator not applicable; no maker-ROI claim. "
             "Read-only SQLite audit only; no live wiring, bets, APIs, secrets, or git commit/push.\n")
    L.append("## 12. Artifacts and compliance\n")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics JSON: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append("- 5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    L.append("- No raw prediction dump retained (non-EDGE verdict); temp evaluator files deleted.")
    return L


def append_master(r):
    marker = "## FBQ-833 verified summary"
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        if marker in txt:
            log("MASTER_FINDINGS.md already contains FBQ-833 summary; skip duplicate append")
            return
        g = r["gates"]
        m = r["multiplicity"]
        kal = r["kalshi_panel_audit"]
        km = r["k_market"]
        hi = km["rung_families"].get("high_alt", {})
        block = [
            "",
            f"<!-- FBQ-833 verified summary -->",
            f"## FBQ-833 verified summary (2026-12-26) — MLB 2027 right-tail ceiling YES T9: pitcher K ceilings & batter TB/HR ceilings with data gate",
            f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); counterargument first: local MLB data minimal "
            f"(mlb_specialist/data empty, sc.csv one day, no MLB rows in odds_hist/fs_parlay/odds_api/quote_time_log/results/shadow_sim, "
            f"no F1/F2 real-vig book prop prices, no batter prop prices/market, no 2026 batter outcomes, 2027 season not started); only 2026 "
            f"KXMLBKS real Kalshi ladder is testable (ET dates={kal.get('et_dates')}, games={kal.get('games')}, rows={kal.get('after_spread_ask_dnp_filters')}); "
            f"dual-baseline EDGE gate structurally blocked; Dec-2026 MLB forward check INCONCLUSIVE (MLB legs=0).",
            f"2. **Coverage/guardrails:** 2026 KXMLBKS real mid/ask (spread<=0.05, DNP excluded, exact ceil fee); F1/F2 B1_market_close absent="
            f"INCONCLUSIVE; batter market absent=INCONCLUSIVE; translated_main_fair rows used=0; ET slate_date joins; Nov28-29 excl; "
            f"maker shadow_sim MLB rows=0 -> no maker claim; read-only SQLite audit only.",
            f"3. **OOS metrics:** K F3 high_alt n={hi.get('n')} hit={hi.get('hit_rate')} mean_ask={hi.get('mean_ask')} "
            f"ROI={hi.get('roi_post_fee')} brier_mid={hi.get('brier_mid')} brier_K_CEILING={hi.get('brier_p_yes_K_CEILING')} "
            f"brier_K_INTERACT={hi.get('brier_p_yes_K_INTERACT')}; K F3 beats Kalshi mid={g['k_f3_beats_kalshi_mid_brier_and_logloss']}; "
            f"ROI pass cells={g['k_f3_roi_pass_cells']}; formal tests={m['n_tests']} BH<=0.05={m['n_bh_0_05']} Holm<=0.05={m['n_holm_0_05']}; "
            f"sweep tests={r['multiplicity_sweeps']['n_tests']} BH<=0.05={r['multiplicity_sweeps']['n_bh_0_05']}.",
            f"4. **Outcomes/tail:** K empirical skew={((km.get('skew', {}).get('empirical') or {}).get('skew'))} vs market-implied "
            f"{((km.get('skew', {}).get('market_implied') or {}).get('skew'))}; high_alt exceedance vs mid="
            f"{round(hi.get('hit_rate', 0) / hi.get('mean_mid', 1), 3) if hi.get('mean_mid') else None}; batter TB/HR F1/F2 outcome "
            f"calibration only (no market prices), F3 2026 INCONCLUSIVE (no 2026 batter outcomes); frozen_evaluator + blind_recompute run "
            f"on F3 K primary, temp dumps deleted.",
            f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`, this 5-line append; forward-shadow Kalshi MLB series to capture "
            f"from spring 2027: KXMLBKS/KXMLBTB/KXMLBHR/KXMLBHIT/KXMLBHRR; no raw prediction dump kept (non-EDGE verdict); research only, "
            f"no bets/API/secrets/live wiring/git push.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n".join(block) + "\n")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append failed: {e}")


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    inv = audit_inventory()
    feat = build_starter_features()
    models, k_fold_info = fit_k_fold_models(feat)
    q, kalshi_audit = load_kalshi_panel(feat, models)
    k_market = evaluate_k_market(q, feat)
    k_sweep = candidate_sweep_k(feat)
    fb = build_batter_features()
    batter_eval = evaluate_batter(fb)
    bat_sweep = candidate_sweep_batter(fb)
    frozen, blind = run_frozen_eval(q)
    mult = apply_multiplicity(TESTS)
    mult_sw = apply_multiplicity(SWEEPS)
    gates = compute_gates(TESTS, SWEEPS, kalshi_audit, k_market, inv)
    result = dict(
        study=STUDY, stem=STEM,
        generated_utc=datetime.now(timezone.utc).isoformat(),
        verdict=gates["verdict"],
        gates=gates,
        data_inventory=inv,
        data_gate=dict(
            realvig_mlb_prop_odds_local=False,
            batter_prop_market_local=False,
            batter_2026_outcomes_local=False,
            kalshi_2026_kxmlbks_local=True,
            kalshi_2026_kxmlbks_et_dates=int(kalshi_audit.get("et_dates", 0)),
            kalshi_dec2026_mlb_present=bool(inv.get("dec2026_coverage", {}).get("mlb_dec2026_present", False)),
            full_f3_dec2026_global_coverage_gate=bool(inv.get("dec2026_coverage", {}).get("full_dec2026_coverage_gate", False)),
            season_2027_started=False,
            status=dict(
                F1_B1_market_close="INCONCLUSIVE_ABSENT", F2_B1_market_close="INCONCLUSIVE_ABSENT",
                F3_kalshi_k_2026=("TESTED" if kalshi_audit.get("et_dates", 0) >= 15 else "INCONCLUSIVE"),
                batter_market="INCONCLUSIVE_ABSENT", batter_F3_2026="INCONCLUSIVE_ABSENT",
                dec2026_mlb_forward="INCONCLUSIVE_ABSENT", season_2027="INCONCLUSIVE_NOT_STARTED",
            ),
            forward_shadow_plan=dict(
                kalshi_series=["KXMLBKS", "KXMLBTB", "KXMLBHR", "KXMLBHIT", "KXMLBHRR"],
                start="2027 MLB spring training / Opening Day 2027-03-24",
                horizon="pregame 24h/6h/1h/10m quotes per rung, ET slate_date, results.jsonl join, >=15 ET dates & >=23k legs",
                book_odds="real-vig MLB player-prop open/close ladders (K, TB, HR) with >2 books and spread<=0.05",
            ),
        ),
        feature_sets={k: len(v) for k, v in K_FEATURE_SETS.items()},
        feature_set_names={k: v for k, v in K_FEATURE_SETS.items()},
        creative_k=CREATIVE_K,
        creative_bat=CREATIVE_BAT,
        k_folds=k_fold_info,
        batter_folds=batter_eval["folds"],
        kalshi_panel_audit=kalshi_audit,
        k_market=k_market,
        batter_tables=batter_eval["tables"],
        batter_skew=batter_eval["skew"],
        batter_f3=batter_eval["f3_2026"],
        k_sweep=k_sweep,
        batter_sweep=bat_sweep,
        tests=TESTS,
        sweeps=SWEEPS,
        multiplicity=mult,
        multiplicity_sweeps=mult_sw,
        frozen_evaluator=frozen,
        blind_recompute=blind,
        maker_diagnostic=dict(shadow_cache_rows=int(inv.get("shadow_sim", {}).get("rows", 0)),
                              mlb_rows=int(inv.get("shadow_sim", {}).get("mlb_rows", 0)),
                              maker_simulator_present=bool(inv.get("maker_fill_simulator_present")),
                              note="zero MLB shadow rows; no maker-ROI claim made"),
        limits=dict(
            no_historical_mlb_realvig_props="data/odds_hist.db and fs_parlay_legs and odds_api_historical have 0 MLB rows; "
                                             "F1/F2 B1_market_close absent",
            no_batter_prop_market="no local MLB batter TB/HR market prices in any season",
            no_batter_2026_outcomes="sc_batter_game covers 2023-2025 only",
            no_stuff_plus_proprietary="Stuff+ proxy constructed from local FB velo + whiff + CSW z-composite",
            no_bb_type_flyball="local Statcast aggregates lack bb_type; fly-ball pitcher proxy = barrel+HR allowed prior shrunk",
            no_maker_claim="shadow_sim MLB rows=0",
            dec2026_mlb_offseason="quote_time_log/results.jsonl MLB legs=0",
            season_2027_not_started=True,
        ),
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name,
                       preds_csv_retained=False,
                       note="temp prediction CSVs deleted after frozen_evaluator/blind_recompute; verdict non-EDGE"),
    )
    json.dump(safe_json(result), open(OUT_JSON, "w", encoding="utf-8"), indent=1, allow_nan=False)
    log(f"wrote {OUT_JSON}")
    L = build_report(result)
    L = build_report_rest(result, L)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")
    append_master(result)
    # cleanup temp evaluator files
    try:
        for p in list(WORK.glob("tmp_*")):
            p.unlink()
        if WORK.exists() and not any(WORK.iterdir()):
            WORK.rmdir()
    except Exception as e:
        log(f"cleanup note: {e}")
    log(f"DONE verdict={gates['verdict']} tests={mult['n_tests']} bh={mult['n_bh_0_05']}")
    print(json.dumps(dict(
        verdict=gates["verdict"], EDGE=gates["EDGE"], DEPLOYABLE_FIX=gates["DEPLOYABLE_FIX"],
        kalshi_et_dates=kalshi_audit.get("et_dates"), kalshi_rows=kalshi_audit.get("after_spread_ask_dnp_filters"),
        k_high_alt=k_market["rung_families"].get("high_alt"),
        k_f3_beats_mid=gates["k_f3_beats_kalshi_mid_brier_and_logloss"],
        roi_pass_cells=gates["k_f3_roi_pass_cells"],
        multiplicity=mult, multiplicity_sweeps=mult_sw,
        frozen_variants=list(frozen.get("variants", {}).keys()),
        blind=blind,
    ), default=str, indent=1)[:4000])


if __name__ == "__main__":
    main()
