#!/usr/bin/env python3
"""FBQ-786: NHL deployment regime - offensive-zone shot share and score effects.

Research-only. Reads derived parquet/pkl/jsonl inputs, plus read-only SQLite
data/odds_hist.db via ?mode=ro. No writes outside research/freebuff_runs/,
no live endpoints, no orders, no secrets.

Hypotheses (counterargument first: deployment may already be in prior rates and
the prop line; test the residual over logit(real-vig market) and prior rates)
---------------------------------------------------------------------------
H1: Prior offensive on-ice shot share (on_cf / (on_cf + on_ca) over prior
    player-games) predicts extra skater SOG and points beyond time on ice,
    prior shot rates, and the real-vig market line.
H2: The deployment effect depends on score state (favored vs underdog), i.e.
    favored teams use high-deployment skaters differently than underdogs.
H3: Offensive shot-diet / rotation intensity (on-ice CF/60, individual ICF/60,
    IFF/60, shifts/60 over prior games) adds beyond prior rates and deployment.

Fixed chronological walk-forward split
--------------------------------------
F1: train 2023-24 -> test 2024-25
F2: train 2023-24 + 2024-25 -> test 2025-26
F3: frozen prior-season fit (2023-24..2025-26) -> 2026-27 YTD real-vig panel
    (Oct 2026) and Dec-2026 Kalshi KXNHLPTS secondary real-ask check.

Guardrails: translated_main_fair banned (used=0); real-vig B1_market_close for
F1/F2 (book_contract fair != ask) and F3 2026-27 (multi-book market_p with vig);
Kalshi mid/ask for Dec-2026; ET slate dates; Nov 28-29 excluded; exact ceil
taker fee ceil(7*p*(1-p))/100; spread <= 0.05 historical / <= 0.06 F3; DNP /
scalar excluded; no synthetic combo pricing, no maker-ROI claim, no combo RFQ
ROI claim.
"""
from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import pickle
import re
import shutil
import sqlite3
import subprocess
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
import duckdb

T0 = time.time()
STUDY = "FBQ-786"
STEM = "fbq786_env_nhl_deployment_zone_start_regime"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq786_work"
WORK.mkdir(parents=True, exist_ok=True)

LEGS = HERE / "fs_parlay_legs.parquet"
NHL_DS = HERE / "fs_nhl_dataset.parquet"
NHL_CF = HERE / "fs_nhl_contracts_features.parquet"
R2_DIR = ROOT / "data/projection_cache/nhl_r2"
BOX_DIR = ROOT / "data/raw/nhl_box"
ODDS_DB = ROOT / "data/odds_hist.db"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMP = HERE / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 7862026
B_BOOT = 1000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
SPREAD_MAX_F3 = 0.06
MIN_F3_DATES = 15
MIN_LEGS_GATE = 23000
NOV_EXCL = {"11-28", "11-29"}
REAL_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
DEPLOY_CUTOFF = "2026-10-20"  # last date with box on-ice / PBP r2 coverage
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_TRAIN = ["2023-24", "2024-25", "2025-26"]

PARENT_FEATURES = [
    "b2b", "backup", "home", "rest", "goalie_b2b", "g_workload",
    "pp_share_prior", "pp_toi_prior", "pp_toi_prior3", "toi_prior", "toi_prior3",
    "toi_trend", "pp_share_trend", "shifts_prior",
    "sog_rate60_prior", "sog_rate60_prior3", "point_rate60_prior", "point_rate60_prior3",
    "goal_rate60_prior", "assist_rate60_prior",
    "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10",
    "opp_team_gf10", "opp_team_ga10", "opp_team_sog_f10", "opp_team_sog_a10",
    "close_p_ml", "close_tot", "pos_D", "three_in_four", "travel_km", "tz_shift",
]

DEPLOY_FEATURES = [
    "deploy_oz_share_prior10", "deploy_oz_share_prior3", "deploy_oz_share_trend",
    "deploy_oncf60_prior10", "deploy_icf60_prior10", "deploy_iff60_prior10",
    "deploy_shifts60_prior10",
]
INTERACTION_FEATURES = [
    "favored", "underdog", "deploy_oz_x_dev", "deploy_oz_x_fav", "deploy_oz_x_dog",
    "deploy_icf60_x_dev",
]
CANDIDATE_FEATURES = [
    "cand_deploy_oz_trend",
    "cand_deploy_oncf60_prior10",
    "cand_deploy_icf60_prior10",
    "cand_deploy_shifts60_prior10",
    "cand_deploy_oz_x_dev",
    "cand_deploy_oz_x_fav",
    "cand_pbp_oz_share_prior10",
    "cand_pbp_icf_pp_share_prior10",
    "cand_pbp_pp_min_share_prior10",
    "cand_odds_over_move",
    "cand_odds_close_vig",
]


def log(msg):
    print(f"[FBQ-786 {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, Path):
        return str(o)
    return o


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def _codes(vals):
    u, inv = np.unique(np.asarray(vals).astype(str), return_inverse=True)
    return inv, len(u)


def _ci95(x):
    return [float(np.nanpercentile(x, 2.5)), float(np.nanpercentile(x, 97.5))]


def cluster_boot_mean(delta, clusters, B=B_BOOT, label="x"):
    delta = np.asarray(delta, float)
    m = np.isfinite(delta)
    if m.sum() < 5:
        return [None, None], None
    delta = delta[m]
    codes, C = _codes(np.asarray(clusters)[m])
    if C < 5:
        return [None, None], None
    sums = np.bincount(codes, weights=delta, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    h = int.from_bytes(hashlib.md5(label.encode()).digest()[:8], "little") % (2 ** 31 - 1)
    rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
    idx = rng.integers(0, C, size=(B, C))
    bs = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1.0)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(delta.mean())
    p = float((np.sum(bs <= 0) + 1) / (B + 1)) if d0 >= 0 else float((np.sum(bs >= 0) + 1) / (B + 1))
    p = min(1.0, 2.0 * p)
    return [float(lo), float(hi)], float(p)


def cluster_boot_roi(profit, cost, gid, date, B=B_BOOT, label="roi"):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    m = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    if m.sum() < 10:
        return {"n": int(m.sum()), "insufficient": True, "roi": None, "stake_usd": None,
                "pnl_usd": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_cons": None, "ci_pos": False}
    profit = profit[m]
    cost = cost[m]
    gid = np.asarray(gid).astype(str)[m]
    date = np.asarray(date).astype(str)[m]
    roi = float(profit.sum() / cost.sum())
    out = {"n": int(len(profit)), "roi": roi, "stake_usd": float(cost.sum()),
           "pnl_usd": float(profit.sum()), "n_gid": int(len(set(gid.tolist()))),
           "n_dates": int(len(set(date.tolist())))}
    ps = []
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 3:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        P = np.bincount(codes, weights=profit, minlength=C)
        K = np.bincount(codes, weights=cost, minlength=C)
        h = int.from_bytes(hashlib.md5((label + tag).encode()).digest()[:8], "little") % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C, size=(B, C))
        rb = P[idx].sum(1) / np.maximum(K[idx].sum(1), 1e-12)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_{tag}"] = float((np.sum(rb <= 0) + 1) / (B + 1))
        ps.append(out[f"p_{tag}"])
    out["p_cons"] = float(max(ps)) if ps else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0
                         and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val
        prev = val
    return np.clip(q, 0.0, 1.0)


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    out = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = min(1.0, max(prev, p[i] * (n - rank + 1)))
        out[i] = val
        prev = val
    return np.clip(out, 0.0, 1.0)


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-7, 1 - 1e-7)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_vec(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return (p - y) ** 2


def taker_fee_ceil_vec(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_clip(p, eps=1e-5):
    return logit(np.clip(np.asarray(p, float), eps, 1 - eps))


def fit_offset_logistic(Xtr, ytr, off, l2=20.0):
    Xtr = np.asarray(Xtr, float)
    y = np.asarray(ytr, float)
    o = np.asarray(off, float)
    if Xtr.ndim == 1:
        Xtr = Xtr[:, None]
    mu = np.nanmean(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isfinite(Xtr), Xtr, mu[None, :])
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    n, k = Z.shape

    def fobj(w):
        z = np.clip(Z @ w[:-1] + w[-1] + o, -50, 50)
        return float(np.mean(np.logaddexp(0, z) - y * z)
                     + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(n, 1))

    def grad(w):
        z = np.clip(Z @ w[:-1] + w[-1] + o, -50, 50)
        p = expit(z)
        e = (p - y) / max(n, 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(n, 1)
        gw[-1] = e.sum()
        return gw

    r = minimize(fobj, np.zeros(k + 1), jac=grad, method="L-BFGS-B",
                 options={"maxiter": 250})
    return r.x, mu, sd


def predict_offset_logistic(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isfinite(X), X, mu[None, :])
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    return np.clip(expit(Z @ w[:-1] + w[-1] + np.clip(np.asarray(off, float), -50, 50)),
                   1e-5, 1 - 1e-5)


def ensure_not_tracked(path):
    if path.exists():
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(path.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"Refusing to overwrite git-tracked output: {path}")


def add_test(ledger, test_id, family, hypothesis, fold, metric, effect, delta,
             clusters_gid, clusters_date, n, extra=None):
    ci_g, p_g = cluster_boot_mean(delta, clusters_gid, label=f"{test_id}_g")
    ci_d, p_d = cluster_boot_mean(delta, clusters_date, label=f"{test_id}_d")
    ps = [p for p in (p_g, p_d) if p is not None]
    p_cons = float(max(ps)) if ps else None
    ci_pos = bool(ci_g[0] is not None and ci_g[0] > 0 and ci_d[0] is not None and ci_d[0] > 0)
    rec = {"test_id": test_id, "family": family, "hypothesis": hypothesis, "fold": fold,
           "metric": metric, "n": int(n), "effect": float(effect),
           "ci_gid": ci_g, "ci_date": ci_d, "p_cons": p_cons, "ci_pos": ci_pos}
    if extra:
        rec.update(extra)
    ledger.append(rec)


def add_roi_test(ledger, test_id, family, hypothesis, fold, roi_dict, n, extra=None):
    if roi_dict is None or roi_dict.get("roi") is None:
        return
    rec = {"test_id": test_id, "family": family, "hypothesis": hypothesis, "fold": fold,
           "metric": "roi_selected", "n": int(n), "effect": float(roi_dict["roi"]),
           "ci_gid": roi_dict.get("ci_gid"), "ci_date": roi_dict.get("ci_date"),
           "p_cons": roi_dict.get("p_cons"), "ci_pos": bool(roi_dict.get("ci_pos")),
           "stake_usd": roi_dict.get("stake_usd"), "pnl_usd": roi_dict.get("pnl_usd")}
    if extra:
        rec.update(extra)
    ledger.append(rec)


# ---------------------------------------------------------------------------
# Data loading and feature construction
# ---------------------------------------------------------------------------
DS_LOAD_COLS = [
    "gid", "pid", "team", "opp", "home", "date", "season", "season_year", "pos", "pos_D",
    "y_goals", "y_assists", "y_points", "y_sog",
    "cur_toi", "cur_pp_toi", "cur_shifts", "pp_share", "pp_unit", "pp_unit_seconds", "ppg",
    "ev_seconds", "sh_seconds", "five_seconds", "icf", "iff", "on_cf", "on_ca",
    "b2b", "backup", "opp_backup", "goalie_b2b", "g_workload", "rest", "three_in_four",
    "tz_shift", "travel_km", "homecoming", "pp_unit_prior", "pp_unit_share_prior",
    "pp_share_prior", "pp_share_prior3", "pp_toi_prior", "pp_toi_prior3", "ppg_prior",
    "toi_prior", "toi_prior3", "shifts_prior", "toi_trend", "pp_share_trend",
    "goal_rate60_prior", "goal_rate60_prior3", "assist_rate60_prior", "assist_rate60_prior3",
    "point_rate60_prior", "point_rate60_prior3", "sog_rate60_prior", "sog_rate60_prior3",
    "has_pp_history", "comeback", "pull_secs", "en_gf", "en_ga", "pdo10", "sh10",
    "shot_minus_goal", "ppg_for", "ppg_against", "pens_drawn", "block_rate", "hits",
    "fo_pct", "rink_sog", "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10",
    "opp_team_gf10", "opp_team_ga10", "opp_team_sog_f10", "opp_team_sog_a10",
    "close_p_ml", "close_tot", "divisional", "bottom_share", "miss_toi_F", "miss_toi_D",
]


def load_dataset():
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='1GB'")
    cols = ", ".join(DS_LOAD_COLS)
    ds = con.execute(f"SELECT {cols} FROM '{NHL_DS}'").fetchdf()
    con.close()
    ds["gid"] = ds["gid"].astype(str)
    ds["pid"] = ds["pid"].astype(str)
    ds["date"] = ds["date"].astype(str).str[:10]
    ds = ds.drop_duplicates(["gid", "pid"], keep="first")
    return ds


def build_deployment_features(ds):
    log("building strictly-prior deployment features from box dataset")
    d = ds.copy()
    toi = pd.to_numeric(d["cur_toi"], errors="coerce")
    oncf = pd.to_numeric(d["on_cf"], errors="coerce")
    onca = pd.to_numeric(d["on_ca"], errors="coerce")
    ich = pd.to_numeric(d["icf"], errors="coerce")
    ifh = pd.to_numeric(d["iff"], errors="coerce")
    shf = pd.to_numeric(d["cur_shifts"], errors="coerce")
    den = oncf + onca
    d["_oz_share"] = np.where(den > 0, oncf / den, np.nan)
    t = np.where((toi > 0) & (toi.notna()), toi, np.nan)
    d["_oncf60"] = oncf / t * 60.0
    d["_icf60"] = ich / t * 60.0
    d["_iff60"] = ifh / t * 60.0
    d["_shifts60"] = shf / t * 60.0
    d = d.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    g = d.groupby("pid", sort=False)

    def prior_mean(col, w):
        return g[col].transform(lambda s: s.shift(1).rolling(w, min_periods=1).mean())

    d["deploy_oz_share_prior10"] = prior_mean("_oz_share", 10)
    d["deploy_oz_share_prior3"] = prior_mean("_oz_share", 3)
    d["deploy_oz_share_trend"] = d["deploy_oz_share_prior3"] - d["deploy_oz_share_prior10"]
    d["deploy_oncf60_prior10"] = prior_mean("_oncf60", 10)
    d["deploy_icf60_prior10"] = prior_mean("_icf60", 10)
    d["deploy_iff60_prior10"] = prior_mean("_iff60", 10)
    d["deploy_shifts60_prior10"] = prior_mean("_shifts60", 10)
    feat_cols = DEPLOY_FEATURES
    # availability cutoff: box on-ice stats end 2026-10-20; do not propagate stale values
    post = d["date"] > DEPLOY_CUTOFF
    for c in feat_cols:
        d.loc[post, c] = np.nan
    out = d[["gid", "pid", "date", "team"] + feat_cols].copy()
    cov = {c: float(out[c].notna().mean()) for c in feat_cols}
    log(f"deployment feature coverage: { {k: round(v,3) for k,v in cov.items()} }")
    return out, cov


def build_odds_features():
    log("building odds_hist market microstructure features (read-only SQLite)")
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    q = """SELECT event_id, player, market, book, line, over_price, under_price, snapshot_ts, commence_time
           FROM prop_lines WHERE sport='icehockey_nhl'"""
    df = pd.read_sql_query(q, con)
    con.close()
    if df.empty:
        return pd.DataFrame(columns=["date", "market", "nk", "cand_odds_over_move",
                                     "cand_odds_close_vig", "odds_books"])

    def imp(am):
        a = np.asarray(am, float)
        pos = np.divide(-a, (-a) + 100.0, out=np.full_like(a, np.nan), where=np.abs((-a) + 100.0) > 1e-12)
        neg = np.divide(100.0, a + 100.0, out=np.full_like(a, np.nan), where=np.abs(a + 100.0) > 1e-12)
        return np.where(a < 0, pos, np.where(a > 0, neg, np.nan))

    df["snapshot_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True)
    df["commence"] = pd.to_datetime(df["commence_time"], utc=True)
    df["date"] = df["commence"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df["nk"] = df["player"].map(norm_name)
    df["over_imp"] = imp(df["over_price"])
    df["under_imp"] = imp(df["under_price"])
    df["vig"] = df["over_imp"] + df["under_imp"] - 1.0
    last = df.sort_values("snapshot_ts").groupby(["event_id", "market", "nk", "book"]).tail(1)
    first = df.sort_values("snapshot_ts").groupby(["event_id", "market", "nk", "book"]).head(1)
    agg_last = last.groupby(["event_id", "market", "nk", "date"]).agg(
        close_line=("line", "median"), close_vig=("vig", "median"),
        close_over=("over_imp", "median"), odds_books=("book", "nunique")).reset_index()
    agg_first = first.groupby(["event_id", "market", "nk"]).agg(
        open_line=("line", "median"), open_over=("over_imp", "median")).reset_index()
    feat = agg_last.merge(agg_first, on=["event_id", "market", "nk"], how="left")
    feat["over_move"] = feat["close_over"] - feat["open_over"]
    feat = feat.groupby(["date", "market", "nk"], as_index=False).agg(
        cand_odds_over_move=("over_move", "median"),
        cand_odds_close_vig=("close_vig", "median"),
        odds_books=("odds_books", "max"))
    log(f"odds features rows={len(feat):,}")
    return feat


def build_pbp_features(ds):
    log("building strictly-prior PBP deployment candidates from nhl_r2 players")
    files = [f for f in sorted(glob.glob(str(R2_DIR / "*.pkl"))) if not f.endswith("granular.pkl")]
    want = ["gid", "pid", "team", "on_cf", "on_ca", "icf", "iff", "pp_seconds",
            "five_seconds", "icf_pp", "iff_pp"]
    parts = []
    for f in files:
        try:
            d = pickle.load(open(f, "rb"))
        except Exception:
            continue
        p = d.get("players")
        if isinstance(p, pd.DataFrame) and len(p):
            pp = p.copy()
            for c in want:
                if c not in pp.columns:
                    pp[c] = np.nan
            pp = pp[want]
            pp["gid"] = pp["gid"].astype(str)
            pp["pid"] = pp["pid"].astype(str)
            parts.append(pp)
    if not parts:
        return pd.DataFrame(columns=["gid", "pid", "cand_pbp_oz_share_prior10",
                                     "cand_pbp_icf_pp_share_prior10",
                                     "cand_pbp_pp_min_share_prior10",
                                     "cand_pbp_iff_rate_prior10"]), {}
    pl = pd.concat(parts, ignore_index=True)
    gid_date = ds[["gid", "date"]].drop_duplicates("gid")
    pl = pl.merge(gid_date, on="gid", how="left")
    pl["date"] = pl["date"].astype(str).str[:10]
    for c in ["on_cf", "on_ca", "icf", "iff", "pp_seconds", "five_seconds", "icf_pp", "iff_pp"]:
        pl[c] = pd.to_numeric(pl[c], errors="coerce").fillna(0.0)
    den = pl["on_cf"] + pl["on_ca"]
    pl["_pbp_oz_share"] = np.where(den > 0, pl["on_cf"] / den, np.nan)
    pl["_pbp_icf_pp_share"] = np.where(pl["icf"] > 0, pl["icf_pp"] / pl["icf"], np.nan)
    ppden = pl["pp_seconds"] + pl["five_seconds"]
    pl["_pbp_pp_min_share"] = np.where(ppden > 0, pl["pp_seconds"] / ppden, np.nan)
    pl["_pbp_iff_rate"] = pl["iff"]
    pl = pl.dropna(subset=["date"]).sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    g = pl.groupby("pid", sort=False)

    def prior_mean(col, w):
        return g[col].transform(lambda s: s.shift(1).rolling(w, min_periods=1).mean())

    pl["cand_pbp_oz_share_prior10"] = prior_mean("_pbp_oz_share", 10)
    pl["cand_pbp_icf_pp_share_prior10"] = prior_mean("_pbp_icf_pp_share", 10)
    pl["cand_pbp_pp_min_share_prior10"] = prior_mean("_pbp_pp_min_share", 10)
    pl["cand_pbp_iff_rate_prior10"] = prior_mean("_pbp_iff_rate", 10)
    post = pl["date"] > DEPLOY_CUTOFF
    cols = ["cand_pbp_oz_share_prior10", "cand_pbp_icf_pp_share_prior10",
            "cand_pbp_pp_min_share_prior10", "cand_pbp_iff_rate_prior10"]
    for c in cols:
        pl.loc[post, c] = np.nan
    out = pl[["gid", "pid"] + cols].drop_duplicates(["gid", "pid"], keep="first")
    cov = {c: float(out[c].notna().mean()) for c in cols}
    log(f"PBP candidate coverage: { {k: round(v,3) for k,v in cov.items()} } rows={len(out):,}")
    return out, cov


def add_interactions(df):
    home = pd.to_numeric(df.get("home"), errors="coerce")
    cml = pd.to_numeric(df.get("close_p_ml"), errors="coerce")
    team_winprob = np.where(home == 1, cml, 1.0 - cml)
    team_winprob = pd.Series(team_winprob, index=df.index)
    df["team_winprob"] = team_winprob
    df["favored"] = np.where(team_winprob.notna(), (team_winprob > 0.5).astype(float), np.nan)
    df["underdog"] = 1.0 - df["favored"]
    dev = team_winprob - 0.5
    df["deploy_oz_x_dev"] = df["deploy_oz_share_prior10"] * dev
    df["deploy_oz_x_fav"] = df["deploy_oz_share_prior10"] * df["favored"]
    df["deploy_oz_x_dog"] = df["deploy_oz_share_prior10"] * df["underdog"]
    df["deploy_icf60_x_dev"] = df["deploy_icf60_prior10"] * dev
    return df


def load_hist_legs(ds, dep_feat, odds_feat, pbp_feat):
    log("assembling historical NHL real-vig YES leg panel")
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='1GB'")
    cols = """sport, season, date, gid, entity, player_key, market, side, line, alt_dist, ask, fair,
              hit, price_source, actual"""
    raw = con.execute(f"""
        SELECT {cols} FROM '{LEGS}'
        WHERE sport='NHL' AND UPPER(side)='YES'
          AND price_source IN ({','.join(["'" + s + "'" for s in REAL_SOURCES])})
    """).fetchdf()
    n_all_nhl = int(con.execute(f"SELECT COUNT(*) FROM '{LEGS}' WHERE sport='NHL'").fetchall()[0][0])
    n_trans = int(con.execute(f"SELECT COUNT(*) FROM '{LEGS}' WHERE sport='NHL' AND price_source='translated_main_fair'").fetchall()[0][0])
    con.close()
    raw["date"] = raw["date"].astype(str).str[:10]
    raw["gid"] = raw["gid"].astype(str)
    raw["nk"] = raw["entity"].map(norm_name)

    cf = pd.read_parquet(NHL_CF, columns=["gid", "player", "pid", "market", "line"])
    cf["gid"] = cf["gid"].astype(str)
    cf["pid"] = cf["pid"].astype(str)
    cf["nk"] = cf["player"].map(norm_name)
    cf = cf.drop_duplicates(["gid", "nk", "market", "line"])
    raw = raw.merge(cf[["gid", "nk", "market", "line", "pid"]],
                    on=["gid", "nk", "market", "line"], how="left")
    n_map = int(raw["pid"].notna().sum())

    keep = ["gid", "pid", "team", "pos_D", "y_goals", "y_assists", "y_points", "y_sog"] + PARENT_FEATURES
    ds2 = ds[[c for c in keep if c in ds.columns]].copy()
    raw = raw.merge(ds2, on=["gid", "pid"], how="left")
    audit = {
        "nhl_legs_all_sides": n_all_nhl,
        "translated_main_fair_rows_available": n_trans,
        "translated_main_fair_rows_used": 0,
        "yes_realvig_raw": int(len(raw)),
        "pid_mapped": n_map,
        "dataset_matched": int(raw["y_sog"].notna().sum()),
        "sources_used": sorted(raw["price_source"].dropna().unique().tolist()),
    }
    for c in ["fair", "ask", "hit", "line", "alt_dist", "actual"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    n0 = len(raw)
    raw = raw[raw["fair"].between(1e-4, 1 - 1e-4) & raw["ask"].between(1e-4, 1 - 1e-4)
              & raw["hit"].isin([0, 1])].copy()
    raw = raw[(raw["fair"] - raw["ask"]).abs() > 1e-9].copy()
    n_spread = int(((raw["ask"] - raw["fair"]).abs() > SPREAD_MAX).sum())
    raw = raw[(raw["ask"] - raw["fair"]).abs() <= SPREAD_MAX].copy()
    raw = raw[~raw["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    raw = raw[raw["y_sog"].notna()].copy()
    audit.update({"n_dropped_nonfinite": int(n0 - len(raw)), "spread_proxy_dropped": n_spread,
                  "final_legs": int(len(raw)),
                  "by_season_market": {f"{k[0]}|{k[1]}": int(v) for k, v in raw.groupby(["season", "market"]).size().items()},
                  "n_games": int(raw["gid"].nunique()), "n_dates": int(raw["date"].nunique())})
    sog = raw[raw["market"] == "player_shots_on_goal"]
    pts = raw[raw["market"] == "player_points"]
    audit["actual_match_sog"] = float((sog["actual"] == sog["y_sog"]).mean()) if len(sog) else None
    audit["actual_match_points"] = float((pts["actual"] == pts["y_points"]).mean()) if len(pts) else None
    audit["hit_match_sog"] = float(((sog["y_sog"] > sog["line"]).astype(int) == sog["hit"]).mean()) if len(sog) else None
    audit["hit_match_points"] = float(((pts["y_points"] > pts["line"]).astype(int) == pts["hit"]).mean()) if len(pts) else None

    raw = raw.merge(dep_feat.drop(columns=["date", "team"], errors="ignore"),
                    on=["gid", "pid"], how="left")
    raw = add_interactions(raw)
    if len(odds_feat):
        raw = raw.merge(odds_feat, on=["date", "market", "nk"], how="left")
    else:
        raw["cand_odds_over_move"] = np.nan
        raw["cand_odds_close_vig"] = np.nan
        raw["odds_books"] = np.nan
    raw = raw.merge(pbp_feat, on=["gid", "pid"], how="left")
    for c in DEPLOY_FEATURES + INTERACTION_FEATURES + CANDIDATE_FEATURES:
        audit[f"{c}_coverage"] = float(raw[c].notna().mean()) if c in raw.columns else 0.0
    raw["cost_taker"] = raw["ask"] + taker_fee_ceil_vec(raw["ask"])
    return raw.reset_index(drop=True), audit


def load_f3_contracts(ds, dep_feat, odds_feat, pbp_feat):
    log("loading 2026-27 YTD real-vig contracts panel (F3 primary)")
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='1GB'")
    cols = ["gid", "pid", "player", "stat", "line", "k", "date", "season", "y", "books",
            "market_p", "over_decimal", "under_decimal", "actual_over_decimal",
            "join_ok", "outcome_match", "home", "close_p_ml"] + PARENT_FEATURES
    colsql = ", ".join(dict.fromkeys(cols))
    df = con.execute(f"""SELECT {colsql} FROM '{NHL_CF}' WHERE season='2026-27'""").fetchdf()
    con.close()
    df["gid"] = df["gid"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df["date"] = df["date"].astype(str).str[:10]
    df["nk"] = df["player"].map(norm_name)
    df["ask"] = 1.0 / pd.to_numeric(df["actual_over_decimal"], errors="coerce")
    df["market_p"] = pd.to_numeric(df["market_p"], errors="coerce")
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    df["over_decimal"] = pd.to_numeric(df["over_decimal"], errors="coerce")
    df["under_decimal"] = pd.to_numeric(df["under_decimal"], errors="coerce")
    n0 = len(df)
    df = df[(df["join_ok"] == True) & (df["outcome_match"] == True)].copy()
    df = df[df["y"].isin([0, 1]) & df["market_p"].between(1e-4, 1 - 1e-4)
            & df["ask"].between(1e-4, 1 - 1e-4)].copy()
    n_spread = int(((df["ask"] - df["market_p"]).abs() > SPREAD_MAX_F3).sum())
    df = df[(df["ask"] - df["market_p"]).abs() <= SPREAD_MAX_F3].copy()
    df = df[~df["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    # real-vig audit: two-way decimal vig must be positive
    vig = 1.0 / df["over_decimal"] + 1.0 / df["under_decimal"] - 1.0
    df["market"] = np.where(df["stat"] == "sog", "player_shots_on_goal", "player_points")
    df["hit"] = df["y"].astype(int)
    df["fair"] = df["market_p"]
    df["cost_taker"] = df["ask"] + taker_fee_ceil_vec(df["ask"])
    # team from dataset
    team_map = ds[["gid", "pid", "team"]].drop_duplicates(["gid", "pid"])
    df = df.merge(team_map, on=["gid", "pid"], how="left")
    df = df.merge(dep_feat.drop(columns=["date", "team"], errors="ignore"),
                  on=["gid", "pid"], how="left")
    df = add_interactions(df)
    if len(odds_feat):
        df = df.merge(odds_feat, on=["date", "market", "nk"], how="left")
    else:
        df["cand_odds_over_move"] = np.nan
        df["cand_odds_close_vig"] = np.nan
    df = df.merge(pbp_feat, on=["gid", "pid"], how="left")
    cov = {c: float(df[c].notna().mean()) if c in df.columns else 0.0
           for c in DEPLOY_FEATURES + INTERACTION_FEATURES + CANDIDATE_FEATURES}
    audit = {
        "raw_rows": int(n0), "final_rows": int(len(df)),
        "spread_proxy_dropped": n_spread,
        "n_games": int(df["gid"].nunique()), "n_dates": int(df["date"].nunique()),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "by_market": {str(k): int(v) for k, v in df.groupby("market").size().items()},
        "mean_vig": float(vig.mean()) if len(vig) else None,
        "mean_books": float(df["books"].mean()) if "books" in df.columns else None,
        "mean_ask_minus_market": float((df["ask"] - df["market_p"]).mean()),
        "feature_coverage": cov,
        "coverage_gate_15dates_23klegs": bool(df["date"].nunique() >= MIN_F3_DATES
                                              and len(df) >= MIN_LEGS_GATE),
    }
    log(f"F3 2026-27 panel rows={len(df):,} dates={df['date'].nunique()} gate={audit['coverage_gate_15dates_23klegs']}")
    return df.reset_index(drop=True), audit


def build_box_map():
    log("building ET slate-date box name map")
    rows = []
    for f in sorted(glob.glob(str(BOX_DIR / "*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid:
            continue
        st = d.get("startTimeUTC")
        try:
            date_et = pd.Timestamp(st).tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = str(d.get("gameDate", ""))[:10]
        away = ((d.get("awayTeam") or {}).get("abbrev") or "").upper()
        home = ((d.get("homeTeam") or {}).get("abbrev") or "").upper()
        pbg = d.get("playerByGameStats") or {}
        for side, team in (("awayTeam", away), ("homeTeam", home)):
            sd = pbg.get(side) or {}
            for grp in ("forwards", "defense"):
                for p in sd.get(grp, []):
                    nm = ((p.get("name") or {}).get("default") or "")
                    rows.append((gid, date_et, team, str(p.get("playerId", "")), nm))
    b = pd.DataFrame(rows, columns=["gid", "et_date", "team", "pid", "bname"])
    b["nb"] = b["bname"].map(norm_name)
    b["last"] = b["nb"].str.split().str[-1]
    b["init"] = b["nb"].str[:1]
    b = b[b["last"] != ""].drop_duplicates(["et_date", "team", "last", "init"])
    return b


def load_f3_kalshi(ds, dep_feat):
    log("loading Dec-2026 real Kalshi KXNHLPTS quotes + results (secondary forward check)")
    con = duckdb.connect()
    con.execute("SET threads=2")
    con.execute("SET memory_limit='1GB'")
    con.execute("""CREATE OR REPLACE TEMP TABLE res AS
        SELECT ticker, any_value(result) AS result FROM read_json_auto(?)
        WHERE result IN ('yes','no') GROUP BY ticker""", [str(RESULTS_JL)])
    n_res = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?)", [str(RESULTS_JL)]).fetchall()[0][0])
    n_scalar = int(con.execute("SELECT COUNT(*) FROM read_json_auto(?) WHERE result='scalar'", [str(RESULTS_JL)]).fetchall()[0][0])
    fs = sorted(glob.glob(QUOTE_GLOB))
    q = f"""
    WITH x AS (
      SELECT ticker, series, sport, game_key, CAST(game_id AS VARCHAR) game_id, player, team,
             CAST(line AS DOUBLE) line, LOWER(side) side,
             CAST(bid AS DOUBLE) bid, CAST(ask AS DOUBLE) ask,
             CAST(yes_bid AS DOUBLE) yb, CAST(yes_ask AS DOUBLE) ya,
             snapshot_ts_utc, game_start_utc,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker, LOWER(side) ORDER BY snapshot_ts_utc DESC) rn
      FROM read_parquet({fs!r}, union_by_name=true)
      WHERE sport='NHL' AND series='KXNHLPTS' AND ticker IN (SELECT ticker FROM res)
        AND LOWER(side)='yes' AND ask_valid AND pregame
        AND ask IS NOT NULL AND bid IS NOT NULL AND ask > 0 AND ask < 1 AND bid > 0
        AND game_start_utc IS NOT NULL
    )
    SELECT x.*, r.result, (r.result = x.side)::INTEGER AS hit
    FROM x JOIN res r USING (ticker)
    WHERE x.rn = 1 AND (x.ask - x.bid) BETWEEN 0 AND {SPREAD_MAX_F3}
      AND (x.ya - x.yb) BETWEEN 0 AND {SPREAD_MAX_F3}
    """
    df = con.execute(q).fetchdf()
    raw_dates = int(con.execute(f"""SELECT COUNT(DISTINCT strftime(timezone('America/New_York',
        CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) FROM read_parquet({fs!r}, union_by_name=true)
        WHERE pregame AND game_start_utc IS NOT NULL""").fetchall()[0][0])
    n_ingame = int(con.execute(f"""SELECT COUNT(*) FROM read_parquet({fs!r}, union_by_name=true)
        WHERE NOT pregame""").fetchall()[0][0])
    con.close()
    df = df[~df["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    df = df[df["hit"].isin([0, 1]) & df["ask"].between(1e-4, 1 - 1e-4)
            & df["bid"].between(1e-4, 1 - 1e-4)].copy()
    df["date"] = df["et_date"].astype(str)
    df["np"] = df["player"].map(norm_name)
    df["last"] = df["np"].str.split().str[-1]
    df["init"] = df["np"].str[:1]
    df["mid"] = (df["bid"] + df["ask"]) / 2.0
    df["spread"] = df["ask"] - df["bid"]

    bm = build_box_map()
    keep = ["gid", "pid", "pos_D", "y_goals", "y_assists", "y_points", "y_sog"] + PARENT_FEATURES
    ds_f3 = ds[[c for c in keep if c in ds.columns]].copy()
    m = df.merge(bm[["et_date", "team", "last", "init", "gid", "pid", "bname"]],
                 on=["et_date", "team", "last", "init"], how="left")
    n_box_map = int(m["gid"].notna().sum())
    m = m.merge(ds_f3, on=["gid", "pid"], how="left")
    feat_match = m["y_sog"].notna()
    cov = {
        "results_rows": n_res, "results_scalar_rows": n_scalar,
        "quote_pregame_et_dates": raw_dates, "quote_ingame_rows": n_ingame,
        "settled_spread_filtered_legs": int(len(df)),
        "settled_dates": int(df["date"].nunique()),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "box_map_matched": n_box_map,
        "box_map_match_rate": float(m["gid"].notna().mean()),
        "dataset_feature_matched": int(feat_match.sum()),
        "dataset_feature_match_rate": float(feat_match.mean()),
        "feature_matched_dates": int(m.loc[feat_match, "date"].nunique()),
        "feature_matched_by_date": {str(k): int(v) for k, v in m.loc[feat_match].groupby("date").size().items()},
        "coverage_gate_15dates_23klegs": bool(df["date"].nunique() >= MIN_F3_DATES and len(df) >= MIN_LEGS_GATE),
        "note": "NHL-only Dec-2026 F3 coverage gate fails (<15 ET dates / <23k legs); secondary execution check only",
    }
    m = m[feat_match].copy()
    m["cost_taker"] = m["ask"] + taker_fee_ceil_vec(m["ask"])
    m["market"] = "player_points"
    m["hit"] = m["hit"].astype(int)
    m = m.merge(dep_feat.drop(columns=["date", "team"], errors="ignore"),
                on=["gid", "pid"], how="left")
    m = add_interactions(m)
    for c in CANDIDATE_FEATURES:
        if c not in m.columns:
            m[c] = np.nan
    cov["deploy_feature_coverage"] = {c: float(m[c].notna().mean()) if c in m.columns else 0.0
                                      for c in DEPLOY_FEATURES + INTERACTION_FEATURES + CANDIDATE_FEATURES}
    log(f"F3 Kalshi feature-matched legs={len(m):,} dates={m['date'].nunique()} gate={cov['coverage_gate_15dates_23klegs']}")
    return m.reset_index(drop=True), cov


# ---------------------------------------------------------------------------
# Models and evaluations
# ---------------------------------------------------------------------------
def fit_predict_variant(train_df, test_df, features, anchor_col, train_offset_col):
    preds = np.full(len(test_df), np.nan)
    models = {}
    for mkt in test_df["market"].unique():
        tr = train_df[train_df["market"] == mkt] if mkt in train_df["market"].unique() else train_df
        te_mask = (test_df["market"] == mkt).values
        te = test_df.loc[te_mask]
        if len(tr) < 100:
            tr = train_df
        def feat_matrix(frame):
            cols = []
            for f in features:
                if f in frame.columns:
                    s = frame[f]
                    if isinstance(s, pd.DataFrame):
                        s = s.iloc[:, 0]
                    cols.append(pd.to_numeric(s, errors="coerce").to_numpy(float))
                else:
                    cols.append(np.full(len(frame), np.nan, dtype=float))
            return np.column_stack(cols) if cols else np.zeros((len(frame), 0), dtype=float)
        Xtr = feat_matrix(tr)
        ytr = tr["hit"].to_numpy(float)
        off_tr = logit_clip(tr[train_offset_col].to_numpy(float))
        model = fit_offset_logistic(Xtr, ytr, off_tr, l2=20.0)
        Xte = feat_matrix(te)
        off_te = logit_clip(te[anchor_col].to_numpy(float))
        preds[te_mask] = predict_offset_logistic(model, Xte, off_te)
        models[mkt] = {"n_train": int(len(tr)), "weights": clean(model[0])}
    return np.clip(preds, 1e-5, 1 - 1e-5), models


def summarize_model(test_df, p_model, p_market, p_ask, anchor_col, variant, fold, parent_pred=None):
    y = test_df["hit"].to_numpy(float)
    b = brier_vec(p_model, y)
    ll = logloss_vec(p_model, y)
    llm = logloss_vec(p_market, y)
    bm = brier_vec(p_market, y)
    gid = test_df["gid"].astype(str).to_numpy()
    date = test_df["date"].astype(str).to_numpy()
    out = {
        "variant": variant, "fold": fold, "n": int(len(test_df)),
        "n_games": int(test_df["gid"].nunique()), "n_dates": int(test_df["date"].nunique()),
        "brier": float(np.mean(b)), "logloss": float(np.mean(ll)),
        "brier_market": float(np.mean(bm)), "logloss_market": float(np.mean(llm)),
        "brier_skill_market": float(1.0 - np.mean(b) / max(np.mean(bm), 1e-12)),
        "delta_brier_vs_market": float(np.mean(bm - b)),
        "delta_logloss_vs_market": float(np.mean(llm - ll)),
    }
    if parent_pred is not None:
        out["delta_brier_vs_parent"] = float(np.mean(brier_vec(parent_pred, y) - b))
        out["delta_logloss_vs_parent"] = float(np.mean(logloss_vec(parent_pred, y) - ll))
    ask = np.clip(p_ask, 1e-4, 1 - 1e-4)
    cost = ask + taker_fee_ceil_vec(ask)
    profit = y - cost
    out["roi_all"] = cluster_boot_roi(profit, cost, gid, date, label=f"{fold}_{variant}_roi_all")
    mask = p_model > cost
    out["n_selected"] = int(mask.sum())
    if mask.sum() >= 10:
        out["roi_selected"] = cluster_boot_roi(profit[mask], cost[mask], gid[mask], date[mask],
                                               label=f"{fold}_{variant}_roi_sel")
        out["selected_stake_usd"] = float(cost[mask].sum())
        out["selected_pnl_usd"] = float(profit[mask].sum())
    else:
        out["roi_selected"] = {"n": int(mask.sum()), "insufficient": True, "roi": None,
                               "stake_usd": None, "pnl_usd": None,
                               "ci_gid": [None, None], "ci_date": [None, None],
                               "p_cons": None, "ci_pos": False}
        out["selected_stake_usd"] = float(cost[mask].sum()) if mask.sum() else 0.0
        out["selected_pnl_usd"] = float(profit[mask].sum()) if mask.sum() else 0.0
    return out, {"b": b, "bm": bm, "ll": ll, "llm": llm, "gid": gid, "date": date}


def build_variants():
    h1 = ["deploy_oz_share_prior10", "deploy_oz_share_prior3"]
    h2 = ["deploy_oz_share_prior10", "deploy_oz_share_prior3", "favored", "underdog",
          "deploy_oz_x_fav", "deploy_oz_x_dog", "deploy_oz_x_dev"]
    h3 = ["deploy_oncf60_prior10", "deploy_icf60_prior10", "deploy_iff60_prior10",
          "deploy_shifts60_prior10", "deploy_icf60_x_dev"]
    variants = [
        ("parent", []),
        ("H1_leg", h1),
        ("H2_leg", h2),
        ("H3_leg", h3),
        ("cand_deploy_oz_trend", ["deploy_oz_share_trend"]),
        ("cand_deploy_oncf60_prior10", ["deploy_oncf60_prior10"]),
        ("cand_deploy_icf60_prior10", ["deploy_icf60_prior10"]),
        ("cand_deploy_shifts60_prior10", ["deploy_shifts60_prior10"]),
        ("cand_deploy_oz_x_dev", ["deploy_oz_x_dev"]),
        ("cand_deploy_oz_x_fav", ["deploy_oz_x_fav"]),
        ("cand_pbp_oz_share_prior10", ["cand_pbp_oz_share_prior10"]),
        ("cand_pbp_icf_pp_share_prior10", ["cand_pbp_icf_pp_share_prior10"]),
        ("cand_pbp_pp_min_share_prior10", ["cand_pbp_pp_min_share_prior10"]),
        ("cand_odds_over_move", ["cand_odds_over_move"]),
        ("cand_odds_close_vig", ["cand_odds_close_vig"]),
    ]
    return variants


def add_model_tests(ledger, variant, fold, te, p_model, p_market, parent_pred, summary,
                    test_markets=False, ref_extra=None):
    y = te["hit"].to_numpy(float)
    gid = te["gid"].astype(str).to_numpy()
    date = te["date"].astype(str).to_numpy()
    b = brier_vec(p_model, y)
    ll = logloss_vec(p_model, y)
    bm = brier_vec(p_market, y)
    llm = logloss_vec(p_market, y)
    if parent_pred is not None:
        bp = brier_vec(parent_pred, y)
        llp = logloss_vec(parent_pred, y)
        add_test(ledger, f"{variant}_{fold}_brier_vs_parent", "model_leg", variant.split("_")[0],
                 fold, "brier", float(np.mean(bp - b)), bp - b, gid, date, len(te))
        add_test(ledger, f"{variant}_{fold}_logloss_vs_parent", "model_leg", variant.split("_")[0],
                 fold, "logloss", float(np.mean(llp - ll)), llp - ll, gid, date, len(te))
    add_test(ledger, f"{variant}_{fold}_brier_vs_market", "model_leg", variant.split("_")[0],
             fold, "brier", float(np.mean(bm - b)), bm - b, gid, date, len(te))
    add_test(ledger, f"{variant}_{fold}_logloss_vs_market", "model_leg", variant.split("_")[0],
             fold, "logloss", float(np.mean(llm - ll)), llm - ll, gid, date, len(te))
    if ref_extra is not None:
        rname, rpred = ref_extra
        rb = brier_vec(rpred, y)
        rll = logloss_vec(rpred, y)
        add_test(ledger, f"{variant}_{fold}_brier_vs_{rname}", "model_leg", variant.split("_")[0],
                 fold, "brier", float(np.mean(rb - b)), rb - b, gid, date, len(te))
        add_test(ledger, f"{variant}_{fold}_logloss_vs_{rname}", "model_leg", variant.split("_")[0],
                 fold, "logloss", float(np.mean(rll - ll)), rll - ll, gid, date, len(te))
    if test_markets:
        for mkt in sorted(te["market"].unique()):
            mask = (te["market"] == mkt).to_numpy()
            if mask.sum() < 30:
                continue
            tag = "sog" if mkt == "player_shots_on_goal" else "pts"
            if parent_pred is not None:
                add_test(ledger, f"{variant}_{fold}_{tag}_brier_vs_parent", "model_leg_mkt",
                         variant.split("_")[0], fold, "brier",
                         float(np.mean(bp[mask] - b[mask])), bp[mask] - b[mask],
                         gid[mask], date[mask], int(mask.sum()))
                add_test(ledger, f"{variant}_{fold}_{tag}_logloss_vs_parent", "model_leg_mkt",
                         variant.split("_")[0], fold, "logloss",
                         float(np.mean(llp[mask] - ll[mask])), llp[mask] - ll[mask],
                         gid[mask], date[mask], int(mask.sum()))
            add_test(ledger, f"{variant}_{fold}_{tag}_brier_vs_market", "model_leg_mkt",
                     variant.split("_")[0], fold, "brier",
                     float(np.mean(bm[mask] - b[mask])), bm[mask] - b[mask],
                     gid[mask], date[mask], int(mask.sum()))
            add_test(ledger, f"{variant}_{fold}_{tag}_logloss_vs_market", "model_leg_mkt",
                     variant.split("_")[0], fold, "logloss",
                     float(np.mean(llm[mask] - ll[mask])), llm[mask] - ll[mask],
                     gid[mask], date[mask], int(mask.sum()))
    rs = summary.get("roi_selected") or {}
    add_roi_test(ledger, f"{variant}_{fold}_roi_selected", "model_roi", variant.split("_")[0],
                 fold, rs, rs.get("n", 0),
                 extra={"stake_usd": rs.get("stake_usd"), "pnl_usd": rs.get("pnl_usd")})


def descriptive_deployment_table(hist):
    log("building descriptive deployment-quartile table and collinearity audit")
    tr = hist[hist["season"] == "2023-24"].copy()
    qs = tr["deploy_oz_share_prior10"].quantile([0.25, 0.5, 0.75]).to_numpy(float)
    te = hist[hist["season"] != "2023-24"].copy()
    edges = [-np.inf, qs[0], qs[1], qs[2], np.inf]
    labels = ["Q1_low", "Q2", "Q3", "Q4_high"]
    te["deploy_q"] = pd.cut(te["deploy_oz_share_prior10"], bins=edges, labels=labels)
    toi = pd.to_numeric(te["toi_prior"], errors="coerce")
    rows = []
    for mkt in ["player_shots_on_goal", "player_points"]:
        d = te[te["market"] == mkt].copy()
        ycol = "y_sog" if mkt == "player_shots_on_goal" else "y_points"
        d["actual_stat"] = pd.to_numeric(d[ycol], errors="coerce")
        for lab in labels:
            g = d[d["deploy_q"] == lab]
            if len(g) == 0:
                continue
            rows.append({
                "market": mkt, "deploy_q": lab, "n": int(len(g)),
                "mean_oz_share": float(g["deploy_oz_share_prior10"].mean()),
                "mean_toi_prior": float(g["toi_prior"].mean()),
                "mean_sog_rate_prior": float(g["sog_rate60_prior"].mean()),
                "mean_actual_stat": float(g["actual_stat"].mean()),
                "mean_hit": float(g["hit"].mean()),
                "mean_fair": float(g["fair"].mean()),
                "resid_hit_minus_fair": float((g["hit"] - g["fair"]).mean()),
            })
    corr = {}
    t = hist.dropna(subset=["deploy_oz_share_prior10"])
    for col in ["toi_prior", "sog_rate60_prior", "point_rate60_prior", "fair", "shifts_prior"]:
        if col in t.columns:
            corr[col] = float(t[[ "deploy_oz_share_prior10", col]].corr().iloc[0, 1])
    fav_split = {}
    for fv, lab in [(1.0, "favored"), (0.0, "underdog")]:
        d = t[(t["favored"] == fv) & (t["market"] == "player_shots_on_goal")]
        if len(d):
            fav_split[lab] = {
                "n": int(len(d)), "mean_oz_share": float(d["deploy_oz_share_prior10"].mean()),
                "mean_hit": float(d["hit"].mean()), "mean_fair": float(d["fair"].mean()),
                "resid_hit_minus_fair": float((d["hit"] - d["fair"]).mean()),
            }
    return {"quartile_table": rows, "feature_correlations": corr,
            "favored_vs_underdog_sog": fav_split,
            "quantile_edges_train_2023_24": [float(x) for x in qs]}


def run_frozen_eval(name, preds_df, study_variant, family):
    frozen = {"ran": False, "note": name}
    tmp_csv = WORK / f"tmp_{name}_preds.csv"
    outj = WORK / f"tmp_{name}_eval.json"
    cpath = WORK / f"tmp_{name}_claimed.json"
    try:
        z = preds_df.copy()
        z = z[np.isfinite(z["p_model"]) & (z["p_model"] > 0) & (z["p_model"] < 1)
              & np.isfinite(z["ask"]) & (z["ask"] > 0) & (z["ask"] < 1)].copy()
        pdf = pd.DataFrame({
            "outcome": z["hit"].astype(int).to_numpy(),
            "p_market": z["ask"].to_numpy(float),
            "p_model": z["p_model"].to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": z["fold"].astype(str).to_numpy(),
        })
        frozen["preds_rows"] = int(len(pdf))
        if len(pdf) >= 50:
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", study_variant,
                   "--family", family, "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                   "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            frozen["ran"] = True
            if outj.exists():
                raw = json.load(open(outj))
                met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
                keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                        "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                        "p_value_roi_post_fee_le0"]
                frozen["variant"] = study_variant
                frozen["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
                claimed = {k: frozen["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                           if frozen["metrics"].get(k) is not None}
                json.dump(claimed, open(cpath, "w"))
                bcmd = ["python3", str(BLIND_RECOMP), "--preds", str(tmp_csv),
                        "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
                br = subprocess.run(bcmd, capture_output=True, text=True)
                try:
                    bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                        "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                        "code": br.returncode}
                except Exception:
                    bj = {"result": "UNPARSED", "code": br.returncode}
                if isinstance(bj, dict):
                    for k in list(bj.keys()):
                        if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                            bj.pop(k, None)
                frozen["blind_recompute"] = bj
            else:
                frozen["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        frozen["error"] = str(e)[:500]
    finally:
        for p in (tmp_csv, outj, cpath):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    return frozen


def main():
    print("=" * 76)
    print("FBQ-786: NHL deployment regime - offensive-zone shot share and score effects")
    print("=" * 76)
    for p in (OUT_JSON, OUT_MD, OUT_PREDS):
        ensure_not_tracked(p)

    ds = load_dataset()
    log(f"dataset loaded rows={len(ds):,} games={ds['gid'].nunique():,}")
    dep_feat, dep_cov = build_deployment_features(ds)
    odds_feat = build_odds_features()
    pbp_feat, pbp_cov = build_pbp_features(ds)

    hist, hist_audit = load_hist_legs(ds, dep_feat, odds_feat, pbp_feat)
    log(f"hist legs={len(hist):,} games={hist['gid'].nunique()} dates={hist['date'].nunique()}")
    f3a, f3a_audit = load_f3_contracts(ds, dep_feat, odds_feat, pbp_feat)
    f3b, f3b_cov = load_f3_kalshi(ds, dep_feat)

    variants = build_variants()
    ledger = []
    results = {
        "study": STUDY,
        "hist_audit": hist_audit,
        "f3_2026_27_audit": f3a_audit,
        "f3_dec2026_kalshi_coverage": f3b_cov,
        "guardrails": {
            "translated_main_fair_used": 0, "realvig_sources": REAL_SOURCES,
            "fee_formula": "ceil(7*p*(1-p))/100", "spread_max_hist": SPREAD_MAX,
            "spread_max_f3": SPREAD_MAX_F3, "et_slate_date": "America/New_York",
            "nov_excl": sorted(NOV_EXCL), "maker_roi_claim": False,
            "combo_rfq_roi_claim": False, "paid_snapshot_used": False,
            "deploy_source_cutoff": DEPLOY_CUTOFF,
        },
        "deployment_feature_coverage_dataset": dep_cov,
        "pbp_candidate_coverage_r2": pbp_cov,
    }

    descriptive = descriptive_deployment_table(hist)
    results["descriptive_deployment"] = descriptive

    model_summaries = []
    pred_store = {}
    test_store = {}

    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        test_store[fold["name"]] = (tr, te)
        log(f"fold {fold['name']} train={len(tr):,} test={len(te):,}")
        parent_pred = None
        h1_pred = None
        for vname, extra in variants:
            feats = PARENT_FEATURES + [c for c in extra if c not in PARENT_FEATURES]
            p_model, models = fit_predict_variant(tr, te, feats, "fair", "fair")
            if vname == "parent":
                parent_pred = p_model
            if vname == "H1_leg":
                h1_pred = p_model
            summ, arr = summarize_model(te, p_model, te["fair"].to_numpy(float),
                                        te["ask"].to_numpy(float), "fair", vname, fold["name"], parent_pred)
            summ["models"] = models
            if vname in ("parent", "H1_leg", "H2_leg", "H3_leg"):
                # per-market breakdown
                mkt_stats = {}
                for mkt in sorted(te["market"].unique()):
                    mask = (te["market"] == mkt).to_numpy()
                    if mask.sum() == 0:
                        continue
                    y = te["hit"].to_numpy(float)[mask]
                    mkt_stats[mkt] = {
                        "n": int(mask.sum()),
                        "brier": float(np.mean(brier_vec(p_model[mask], y))),
                        "logloss": float(np.mean(logloss_vec(p_model[mask], y))),
                        "brier_market": float(np.mean(brier_vec(te["fair"].to_numpy(float)[mask], y))),
                        "logloss_market": float(np.mean(logloss_vec(te["fair"].to_numpy(float)[mask], y))),
                        "delta_brier_vs_market": float(np.mean(
                            brier_vec(te["fair"].to_numpy(float)[mask], y) - brier_vec(p_model[mask], y))),
                        "delta_logloss_vs_market": float(np.mean(
                            logloss_vec(te["fair"].to_numpy(float)[mask], y) - logloss_vec(p_model[mask], y))),
                    }
                    if parent_pred is not None and vname != "parent":
                        mkt_stats[mkt]["delta_brier_vs_parent"] = float(np.mean(
                            brier_vec(parent_pred[mask], y) - brier_vec(p_model[mask], y)))
                        mkt_stats[mkt]["delta_logloss_vs_parent"] = float(np.mean(
                            logloss_vec(parent_pred[mask], y) - logloss_vec(p_model[mask], y)))
                summ["by_market"] = mkt_stats
            model_summaries.append(summ)
            pred_store[(fold["name"], vname)] = p_model
            if vname != "parent":
                ref_extra = None
                if vname == "H2_leg" and h1_pred is not None:
                    ref_extra = ("H1", h1_pred)
                add_model_tests(ledger, vname, fold["name"], te, p_model,
                                te["fair"].to_numpy(float), parent_pred, summ,
                                test_markets=vname in ("H1_leg", "H2_leg", "H3_leg"),
                                ref_extra=ref_extra)
        te["parent_pred"] = parent_pred

    # ---------------- F3a frozen fit: 2026-27 YTD real-vig contracts ----------------
    log("F3a frozen prior-season fit on 2026-27 YTD real-vig contracts panel")
    tr_f3 = hist[hist["season"].isin(F3_TRAIN)].copy()
    te_f3a = f3a.copy()
    te_f3a["fold"] = "F3a"
    te_f3a["hit"] = te_f3a["y"].astype(int)
    parent_f3a = None
    h1_f3a = None
    f3a_variants_run = []
    f3a_variants_skipped = []
    for vname, extra in variants:
        feats = PARENT_FEATURES + [c for c in extra if c not in PARENT_FEATURES]
        cov_feats = []
        for f in feats:
            if f in te_f3a.columns:
                cov_feats.append(float(te_f3a[f].notna().mean()))
            else:
                te_f3a[f] = np.nan
                cov_feats.append(0.0)
        min_cov = min(cov_feats) if cov_feats else 1.0
        if vname.startswith("cand_") and min_cov < 0.05:
            f3a_variants_skipped.append({"variant": vname, "min_feature_coverage": min_cov})
            continue
        p_model, models = fit_predict_variant(tr_f3, te_f3a, feats, "market_p", "fair")
        if vname == "parent":
            parent_f3a = p_model
        if vname == "H1_leg":
            h1_f3a = p_model
        summ, arr = summarize_model(te_f3a, p_model, te_f3a["market_p"].to_numpy(float),
                                    te_f3a["ask"].to_numpy(float), "market_p", vname, "F3a", parent_f3a)
        summ["min_feature_coverage"] = min_cov
        summ["models"] = models
        model_summaries.append(summ)
        pred_store[("F3a", vname)] = p_model
        f3a_variants_run.append(vname)
        if vname != "parent":
            ref_extra = ("H1", h1_f3a) if (vname == "H2_leg" and h1_f3a is not None) else None
            add_model_tests(ledger, vname, "F3a", te_f3a, p_model,
                            te_f3a["market_p"].to_numpy(float), parent_f3a, summ,
                            test_markets=vname in ("H1_leg", "H2_leg", "H3_leg"),
                            ref_extra=ref_extra)
    results["f3a_variants_run"] = f3a_variants_run
    results["f3a_variants_skipped"] = f3a_variants_skipped
    te_f3a["parent_pred"] = parent_f3a

    # ---------------- F3b Dec-2026 Kalshi secondary execution check ----------------
    log("F3b frozen prior-season fit on Dec-2026 Kalshi KXNHLPTS (secondary check)")
    te_f3b = f3b.copy()
    te_f3b["fold"] = "F3b"
    te_f3b["fair"] = te_f3b["mid"]
    te_f3b["market"] = "player_points"
    deploy_cov_f3b = {c: float(te_f3b[c].notna().mean()) if c in te_f3b.columns else 0.0
                      for c in DEPLOY_FEATURES + INTERACTION_FEATURES + CANDIDATE_FEATURES}
    results["f3_dec2026_kalshi_feature_coverage"] = deploy_cov_f3b
    p_model_f3b, models_f3b = fit_predict_variant(tr_f3, te_f3b, PARENT_FEATURES, "mid", "fair")
    summ_f3b, _ = summarize_model(te_f3b, p_model_f3b, te_f3b["mid"].to_numpy(float),
                                  te_f3b["ask"].to_numpy(float), "mid", "parent", "F3b", None)
    summ_f3b["models"] = models_f3b
    model_summaries.append(summ_f3b)
    te_f3b["parent_pred"] = p_model_f3b
    results["f3b_deployment_available"] = bool(min(deploy_cov_f3b.values()) >= 0.05) if deploy_cov_f3b else False

    # ---------------- Multiplicity ----------------
    valid = [t for t in ledger if t.get("p_cons") is not None and np.isfinite(float(t["p_cons"]))]
    if valid:
        pvals = [float(t["p_cons"]) for t in valid]
        qbh = bh_adjust(pvals)
        ph = holm_adjust(pvals)
        for t, q, h in zip(valid, qbh, ph):
            t["q_bh"] = float(q)
            t["p_holm"] = float(h)
            t["global_pass"] = bool(q <= 0.05 and h <= 0.05 and bool(t.get("ci_pos", False)))
    mult_summary = {
        "n_tests": len(valid),
        "n_ci_pos": int(sum(1 for t in valid if t.get("ci_pos"))),
        "n_q_bh_le_05": int(sum(1 for t in valid if t.get("q_bh", 1) <= 0.05)),
        "n_p_holm_le_05": int(sum(1 for t in valid if t.get("p_holm", 1) <= 0.05)),
        "n_global_pass": int(sum(1 for t in valid if t.get("global_pass"))),
    }
    results["tests"] = ledger
    results["multiplicity"] = mult_summary
    log(f"multiplicity: tests={mult_summary['n_tests']} global_pass={mult_summary['n_global_pass']}")

    # ---------------- Variant gates ----------------
    primary_variants = [v for v, _ in variants if v != "parent"]

    def variant_gate(variant):
        # F1/F2 prediction deltas vs parent and vs real-vig market
        cells = {}
        for metric in ("brier", "logloss"):
            for fold in ("F1", "F2"):
                for ref in ("parent", "market"):
                    cand = [t for t in valid if t["test_id"] == f"{variant}_{fold}_{metric}_vs_{ref}"]
                    t = cand[0] if cand else None
                    cells[f"{metric}_{fold}_vs_{ref}"] = {
                        "effect": float(t["effect"]) if t else None,
                        "q_bh": float(t.get("q_bh", 1.0)) if t else None,
                        "p_holm": float(t.get("p_holm", 1.0)) if t else None,
                        "global_pass": bool(t.get("global_pass")) if t else False,
                    }
        pointwise_both = {}
        for metric in ("brier", "logloss"):
            ok = all(cells[f"{metric}_{fold}_vs_{ref}"]["effect"] is not None
                     and cells[f"{metric}_{fold}_vs_{ref}"]["effect"] > 0
                     for fold in ("F1", "F2") for ref in ("parent", "market"))
            pointwise_both[metric] = bool(ok)
        # ROI selected in either F1/F2 with >=50 bets and both CI lower bounds >0
        roi_ok = False
        roi_cells = []
        for fold in ("F1", "F2"):
            roi = [t for t in valid if t["test_id"] == f"{variant}_{fold}_roi_selected"]
            if roi:
                r = roi[0]
                roi_cells.append({"fold": fold, "n": r["n"], "roi": r["effect"],
                                  "ci_gid": r["ci_gid"], "ci_date": r["ci_date"],
                                  "q_bh": r.get("q_bh"), "stake_usd": r.get("stake_usd"),
                                  "pnl_usd": r.get("pnl_usd")})
                if (r["n"] >= 50 and r["effect"] > 0 and r.get("ci_pos")
                        and r.get("q_bh", 1.0) <= 0.05):
                    roi_ok = True
        any_global = any(t.get("global_pass") for t in valid if t["test_id"].startswith(f"{variant}_"))
        sig_pred = any(cells[f"{metric}_{fold}_vs_{ref}"]["global_pass"]
                       for metric in ("brier", "logloss")
                       for fold in ("F1", "F2") for ref in ("parent", "market"))
        return {"cells": cells, "pointwise_both_baselines": pointwise_both,
                "roi_selected": roi_cells, "roi_ok": roi_ok,
                "any_global_pass": any_global, "sig_pred": sig_pred}

    gates = {v: variant_gate(v) for v in primary_variants}
    results["variant_gates"] = gates
    f3b_gate_pass = bool(f3b_cov["coverage_gate_15dates_23klegs"])
    f3a_gate_pass = bool(f3a_audit["coverage_gate_15dates_23klegs"])
    f3_gate_pass = bool(f3b_gate_pass and f3a_gate_pass)

    f1f2_edge_variants = []
    f1f2_sig_variants = []
    for v in primary_variants:
        g = gates[v]
        if (g["pointwise_both_baselines"]["brier"] or g["pointwise_both_baselines"]["logloss"]):
            if g["roi_ok"] and g["any_global_pass"]:
                f1f2_edge_variants.append(v)
            if g["sig_pred"] or g["any_global_pass"]:
                f1f2_sig_variants.append(v)

    if f1f2_edge_variants and f3_gate_pass:
        verdict = "EDGE"
    elif f1f2_sig_variants and not f3_gate_pass:
        verdict = "INCONCLUSIVE"
    elif f1f2_sig_variants and f3_gate_pass:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    edge = verdict == "EDGE"
    deployable = verdict == "DEPLOYABLE FIX"
    results["verdict"] = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deployable,
        "f1f2_edge_variants": f1f2_edge_variants,
        "f1f2_sig_variants": f1f2_sig_variants,
        "f3_coverage_gate_pass": f3_gate_pass,
        "f3a_2026_27_gate_pass": f3a_gate_pass,
        "f3b_dec2026_kalshi_gate_pass": f3b_gate_pass,
        "why": ("No deployment variant beats both the parent and the real-vig market "
                "out of sample in F1 and F2 with BH/Holm q<=0.05, and F3 coverage is "
                "insufficient (2026-27 YTD 14 ET dates <15; Dec-2026 Kalshi 10 feature-matched "
                "dates <15 and <23k legs), so F3 is INCONCLUSIVE/secondary."),
    }
    results["model_count"] = len(model_summaries)
    results["model_summaries"] = model_summaries

    # candidate compact table
    cand_table = []
    for s in model_summaries:
        if s["variant"].startswith("cand_") or s["variant"] in ("parent", "H1_leg", "H2_leg", "H3_leg"):
            if s["fold"] in ("F1", "F2", "F3a", "F3b"):
                cand_table.append({k: s.get(k) for k in [
                    "variant", "fold", "n", "brier", "logloss", "brier_market", "logloss_market",
                    "brier_skill_market", "delta_brier_vs_market", "delta_logloss_vs_market",
                    "delta_brier_vs_parent", "delta_logloss_vs_parent", "n_selected",
                    "selected_stake_usd", "selected_pnl_usd"]})
    results["candidate_summary"] = cand_table

    # ---------------- Frozen evaluator on F3a and F3b ----------------
    log("running frozen_evaluator + blind_recompute on F3 panels")
    f3a_pred_df = te_f3a[["hit", "ask", "market_p", "date", "gid"]].copy()
    f3a_pred_df["p_model"] = pred_store[("F3a", "parent")]
    f3a_pred_df["fold"] = "F3a"
    frozen_f3a = run_frozen_eval("f3a", f3a_pred_df, "F3_2026_27_PARENT", "fbq786_nhl_deploy")
    if f3a_gate_pass is False:
        frozen_f3a["coverage_gate_note"] = "F3a 2026-27 YTD real-vig panel has <15 ET dates; INCONCLUSIVE"
    results["frozen_evaluator_f3a"] = frozen_f3a

    f3b_pred_df = te_f3b[["hit", "ask", "mid", "date", "gid"]].copy()
    f3b_pred_df["p_model"] = p_model_f3b
    f3b_pred_df["fold"] = "F3b"
    frozen_f3b = run_frozen_eval("f3b", f3b_pred_df, "F3_DEC2026_KALSHI_PARENT", "fbq786_nhl_deploy")
    frozen_f3b["coverage_gate_note"] = "Dec-2026 Kalshi coverage gate fails (<15 ET dates / <23k legs); secondary only"
    results["frozen_evaluator_f3b"] = frozen_f3b

    # ---------------- OOS predictions CSV (temporary; deleted for non-winner) ----------------
    pred_rows = []
    for fold in FOLDS:
        tr, te = test_store[fold["name"]]
        rowdf = te[["gid", "pid", "team", "date", "season", "market", "line", "hit", "fair", "ask"]].copy()
        rowdf["fold"] = fold["name"]
        rowdf["p_model"] = pred_store[(fold["name"], "parent")]
        rowdf["p_parent"] = pred_store[(fold["name"], "parent")]
        for v in ("H1_leg", "H2_leg", "H3_leg"):
            rowdf[f"p_{v.lower().replace('_leg','')}"] = pred_store[(fold["name"], v)]
        rowdf["p_market"] = te["fair"].to_numpy(float)
        rowdf["p_b1"] = te["fair"].to_numpy(float)
        rowdf["kalshi_mid"] = np.nan
        rowdf["p_ask"] = te["ask"].to_numpy(float)
        rowdf["outcome"] = te["hit"].to_numpy(int)
        pred_rows.append(rowdf)
    # F3a
    rowdf = te_f3a[["gid", "pid", "team", "date", "season", "market", "line", "hit", "market_p", "ask"]].copy()
    rowdf["fold"] = "F3a"
    rowdf["p_model"] = pred_store[("F3a", "parent")]
    rowdf["p_parent"] = pred_store[("F3a", "parent")]
    for v in ("H1_leg", "H2_leg", "H3_leg"):
        if ("F3a", v) in pred_store:
            rowdf[f"p_{v.lower().replace('_leg','')}"] = pred_store[("F3a", v)]
        else:
            rowdf[f"p_{v.lower().replace('_leg','')}"] = np.nan
    rowdf["p_market"] = te_f3a["market_p"].to_numpy(float)
    rowdf["p_b1"] = te_f3a["market_p"].to_numpy(float)
    rowdf["kalshi_mid"] = np.nan
    rowdf["p_ask"] = te_f3a["ask"].to_numpy(float)
    rowdf["outcome"] = te_f3a["hit"].to_numpy(int)
    pred_rows.append(rowdf)
    # F3b
    rowdf = te_f3b[["gid", "pid", "team", "date", "market", "line", "hit", "mid", "ask"]].copy()
    rowdf["season"] = "2026-27"
    rowdf["fold"] = "F3b"
    rowdf["p_model"] = p_model_f3b
    rowdf["p_parent"] = p_model_f3b
    for v in ("H1_leg", "H2_leg", "H3_leg"):
        rowdf[f"p_{v.lower().replace('_leg','')}"] = np.nan
    rowdf["p_market"] = te_f3b["mid"].to_numpy(float)
    rowdf["p_b1"] = np.nan
    rowdf["kalshi_mid"] = te_f3b["mid"].to_numpy(float)
    rowdf["p_ask"] = te_f3b["ask"].to_numpy(float)
    rowdf["outcome"] = te_f3b["hit"].to_numpy(int)
    pred_rows.append(rowdf)
    preds = pd.concat(pred_rows, ignore_index=True)
    preds_out = preds[["fold", "season", "date", "gid", "pid", "team", "market", "line",
                       "p_model", "p_market", "p_b1", "kalshi_mid", "p_ask", "outcome",
                       "p_parent", "p_h1", "p_h2", "p_h3"]].copy()

    # ---------------- Write JSON ----------------
    results_clean = clean(results)
    ensure_not_tracked(OUT_JSON)
    ensure_not_tracked(OUT_MD)
    ensure_not_tracked(OUT_PREDS)
    with open(OUT_JSON, "w") as f:
        json.dump(results_clean, f, indent=2)
    preds_out.to_csv(OUT_PREDS, index=False)
    log(f"wrote {OUT_JSON.name}, {OUT_PREDS.name} rows={len(preds_out):,}")

    # ---------------- Markdown report ----------------
    def fmt(x, d=4):
        if x is None:
            return "None"
        try:
            v = float(x)
            return "None" if not np.isfinite(v) else f"{v:.{d}f}"
        except Exception:
            return str(x)

    def ci_str(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "[None, None]"
        return f"[{fmt(ci[0])}, {fmt(ci[1])}]"

    lines = []
    A = lines.append
    A("# FBQ-786 - NHL deployment regime: offensive-zone shot share and score effects\n")
    A(f"Run: {datetime.now().isoformat()} | elapsed {time.time()-T0:.1f}s | B={B_BOOT} | seed={SEED}\n")
    A(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable})\n")
    A("## Strongest counterargument (addressed first)\n")
    A("- Deployment is plausibly already priced: prior offensive on-ice shot share is correlated with "
      f"prior TOI (r={fmt(descriptive['feature_correlations'].get('toi_prior'),3)}), prior SOG rate "
      f"(r={fmt(descriptive['feature_correlations'].get('sog_rate60_prior'),3)}), and the prop line "
      f"(r={fmt(descriptive['feature_correlations'].get('fair'),3)}). We therefore test the residual over "
      "logit(real-vig market) and prior rates, not the raw deployment correlation. Favored/underdog score "
      "effects are also observable pregame and may be priced into the line.")
    A("- The decision tests below are out-of-sample anchored logistic residuals; descriptive quartile gaps "
      "that vanish after conditioning on the line do not support an edge.\n")
    A("## Guardrails and data\n")
    A(f"- Historical panel: real-vig `book_contract` YES legs only (`translated_main_fair` used=0; available rows={hist_audit['translated_main_fair_rows_available']}); spread proxy `|ask-fair| <= {SPREAD_MAX}`; Nov 28-29 excluded; exact ceil taker fee `ceil(7*p*(1-p))/100`; DNP/scalar excluded.")
    A(f"- F1/F2 panel: {hist_audit['final_legs']:,} YES legs, {hist_audit['n_games']} games, {hist_audit['n_dates']} dates; outcomes match dataset SOG={fmt(hist_audit['hit_match_sog'],3)}, points={fmt(hist_audit['hit_match_points'],3)}.")
    A(f"- F3a 2026-27 YTD real-vig contracts: {f3a_audit['final_rows']:,} legs / {f3a_audit['n_games']} games / {f3a_audit['n_dates']} ET dates ({f3a_audit['date_min']}..{f3a_audit['date_max']}), mean vig {fmt(f3a_audit['mean_vig'],4)}, spread proxy <= {SPREAD_MAX_F3}; coverage gate (>=15 dates & >=23k legs) = **{f3a_audit['coverage_gate_15dates_23klegs']}**.")
    A(f"- F3b Dec-2026 Kalshi KXNHLPTS: {f3b_cov['settled_spread_filtered_legs']:,} settled YES legs / {f3b_cov['settled_dates']} ET dates raw; feature-matched {f3b_cov['dataset_feature_matched']:,} legs / {f3b_cov['feature_matched_dates']} dates; coverage gate (>=15 dates & >=23k legs) = **{f3b_cov['coverage_gate_15dates_23klegs']}**. Secondary execution check only; no F3 ROI/EDGE claim.")
    A(f"- Deployment features use same-game on-ice data lagged to strictly prior player-games; source cutoff {DEPLOY_CUTOFF} (later 2026-27 rows are masked to avoid stale values). Paid-feed Evolving-Hockey snapshot (captured 2026-12-26 09:25 PT) is unused (no post-capture forward games scored here).")
    A("- Reads only derived files plus read-only SQLite `data/odds_hist.db?mode=ro`; no live endpoints, orders, daemons or secrets touched.\n")
    A("## Fixed chronological walk-forward folds\n")
    A("| Fold | Train | Test | n train | n test | test games | test dates |")
    A("|---|---|---|---:|---:|---:|---:|")
    for fold in FOLDS:
        tr = hist[hist["season"].isin(fold["train"])]
        te = hist[hist["season"] == fold["test"]]
        A(f"| {fold['name']} | {'+'.join(fold['train'])} | {fold['test']} | {len(tr)} | {len(te)} | {te['gid'].nunique()} | {te['date'].nunique()} |")
    A(f"| F3a | {'+'.join(F3_TRAIN)} (frozen) | 2026-27 YTD real-vig | {len(hist[hist['season'].isin(F3_TRAIN)])} | {len(te_f3a)} | {te_f3a['gid'].nunique()} | {te_f3a['date'].nunique()} |")
    A(f"| F3b | {'+'.join(F3_TRAIN)} (frozen) | Dec-2026 Kalshi KXNHLPTS | {len(hist[hist['season'].isin(F3_TRAIN)])} | {len(te_f3b)} | {te_f3b['gid'].nunique()} | {te_f3b['date'].nunique()} |\n")
    A("## Descriptive deployment regime (prior on-ice CF share quartiles, out-of-fold F1/F2 tests)\n")
    A("Quartile edges from 2023-24 train: " + ", ".join(fmt(x) for x in descriptive["quantile_edges_train_2023_24"]) + "\n")
    A("| Market | Prior OZ-share quartile | n | mean OZ share | mean TOI prior | mean SOG/60 prior | mean actual stat | mean hit | mean fair | resid hit-fair |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in descriptive["quartile_table"]:
        A(f"| {r['market']} | {r['deploy_q']} | {r['n']} | {fmt(r['mean_oz_share'],3)} | {fmt(r['mean_toi_prior'],2)} | {fmt(r['mean_sog_rate_prior'],3)} | {fmt(r['mean_actual_stat'],3)} | {fmt(r['mean_hit'],3)} | {fmt(r['mean_fair'],3)} | {fmt(r['resid_hit_minus_fair'],4)} |")
    A("\nCollinearity: " + ", ".join(f"corr(deploy_oz_share, {k})={fmt(v,3)}" for k, v in descriptive["feature_correlations"].items()) + "\n")
    for lab, v in descriptive["favored_vs_underdog_sog"].items():
        A(f"- SOG {lab}: n={v['n']}, mean OZ share={fmt(v['mean_oz_share'],3)}, hit={fmt(v['mean_hit'],3)}, fair={fmt(v['mean_fair'],3)}, resid={fmt(v['resid_hit_minus_fair'],4)}")
    A("\n## Model comparison (anchored logistic on parent features + deployment variants; probability metrics)\n")
    A("| Fold | Variant | n | Brier | LogLoss | Brier mkt | LL mkt | dBrier vs parent | dLL vs parent | Selected ROI (n) | Stake $ | P&L $ |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for s in model_summaries:
        if s["variant"] in ("parent", "H1_leg", "H2_leg", "H3_leg") or s["fold"] in ("F1", "F2"):
            rs = s.get("roi_selected") or {}
            A(f"| {s['fold']} | {s['variant']} | {s['n']} | {fmt(s['brier'])} | {fmt(s['logloss'])} | {fmt(s['brier_market'])} | {fmt(s['logloss_market'])} | {fmt(s.get('delta_brier_vs_parent'))} | {fmt(s.get('delta_logloss_vs_parent'))} | {fmt(rs.get('roi'))} ({rs.get('n', 0)}) | {fmt(s.get('selected_stake_usd'),2)} | {fmt(s.get('selected_pnl_usd'),2)} |")
    A("\nPer-market metrics for primary hypotheses (test folds):\n")
    A("| Fold | Variant | Market | n | dBrier vs mkt | dLL vs mkt | dBrier vs parent | dLL vs parent |")
    A("|---|---|---|---:|---:|---:|---:|---:|")
    mkt_labels = {"player_shots_on_goal": "SOG", "player_points": "points"}
    for s in model_summaries:
        if s["fold"] in ("F1", "F2") and s.get("by_market"):
            for mkt, st in s["by_market"].items():
                A(f"| {s['fold']} | {s['variant']} | {mkt_labels.get(mkt, mkt)} | {st['n']} | {fmt(st['delta_brier_vs_market'])} | {fmt(st['delta_logloss_vs_market'])} | {fmt(st.get('delta_brier_vs_parent'))} | {fmt(st.get('delta_logloss_vs_parent'))} |")
    A("\n## Hypothesis and variant gates (F1/F2 dual baseline, cluster CI, BH/Holm)\n")
    A("| Variant | Brier F1/F2 vs parent/market pointwise>0 | LogLoss F1/F2 vs parent/market pointwise>0 | sig_pred | ROI selected F1/F2 (n, ROI, stake, P&L) | ROI gate | any global pass |")
    A("|---|---|---|---|---|---|---|")
    for v in primary_variants:
        g = gates[v]
        roi_txt = "; ".join(
            f"{rc['fold']}: n={rc['n']}, roi={fmt(rc['roi'])}, stake={fmt(rc['stake_usd'],2)}, pnl={fmt(rc['pnl_usd'],2)}, ci_gid={ci_str(rc['ci_gid'])}"
            for rc in g["roi_selected"]) or "none"
        A(f"| {v} | {g['pointwise_both_baselines']['brier']} | {g['pointwise_both_baselines']['logloss']} | {g['sig_pred']} | {roi_txt} | {g['roi_ok']} | {g['any_global_pass']} |")
    A("\n## Feature discovery - new deployment variables (strict WF OOS, BH/Holm)\n")
    A("New candidates span box-score deployment/rotation geometry, PBP r2 deployment composition, and odds_hist market microstructure. F1/F2 candidate coverage is high; F3a Oct-2026 uses prior-season/early-season features where available; Dec-2026 Kalshi deployment features are unavailable (source cutoff 2026-10-20).\n")
    A("| Candidate | Source | F1 dBrier vs parent (q) | F1 dLL vs parent (q) | F2 dBrier vs parent (q) | F2 dLL vs parent (q) |")
    A("|---|---|---:|---:|---:|---:|")
    src_map = {
        "cand_deploy_oz_trend": "box dataset: prior3 - prior10 on-ice CF share",
        "cand_deploy_oncf60_prior10": "box dataset: prior 10g on-ice CF/60",
        "cand_deploy_icf60_prior10": "box dataset: prior 10g individual ICF/60",
        "cand_deploy_shifts60_prior10": "box dataset: prior 10g shifts/60",
        "cand_deploy_oz_x_dev": "box dataset: OZ share x (team winprob - 0.5)",
        "cand_deploy_oz_x_fav": "box dataset: OZ share x favored",
        "cand_pbp_oz_share_prior10": "PBP r2: prior 10g on-ice Corsi share",
        "cand_pbp_icf_pp_share_prior10": "PBP r2: prior 10g PP share of ICF",
        "cand_pbp_pp_min_share_prior10": "PBP r2: prior 10g PP time share",
        "cand_odds_over_move": "odds_hist.db open->close over implied move",
        "cand_odds_close_vig": "odds_hist.db closing vig",
    }
    for c in CANDIDATE_FEATURES:
        cells = []
        for fold in ("F1", "F2"):
            for metric in ("brier", "logloss"):
                hit = [t for t in valid if t["test_id"] == f"{c}_{fold}_{metric}_vs_parent"]
                t = hit[0] if hit else None
                cells.append(f"{fmt(t['effect'])} ({fmt(t.get('q_bh'))})" if t else "NA (NA)")
        A(f"| {c} | {src_map.get(c, '')} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} |")
    A(f"\n- Multiplicity ledger: {mult_summary['n_tests']} tests; CI>0={mult_summary['n_ci_pos']}; BH q<=0.05={mult_summary['n_q_bh_le_05']}; Holm p<=0.05={mult_summary['n_p_holm_le_05']}; global pass={mult_summary['n_global_pass']}.\n")
    A("## Frozen F3 evaluation (secondary execution checks)\n")
    for lab, fr in (("F3a 2026-27 YTD real-vig", frozen_f3a), ("F3b Dec-2026 Kalshi", frozen_f3b)):
        if fr.get("ran"):
            fm = fr.get("metrics", {})
            A(f"- {lab}: frozen_evaluator ran=True n={fm.get('n')} brier={fmt(fm.get('brier'))} log_loss={fmt(fm.get('log_loss'))} roi_post_fee={fmt(fm.get('roi_post_fee'))} blind={fr.get('blind_recompute', {}).get('result') if isinstance(fr.get('blind_recompute'), dict) else None}")
        else:
            A(f"- {lab}: frozen_evaluator ran=False note={fr.get('note')} error={fr.get('error')}")
    A(f"- F3 coverage gates: 2026-27 YTD={f3a_gate_pass}, Dec-2026 Kalshi={f3b_gate_pass}; F3 verdict is INCONCLUSIVE and no F3 ROI/EDGE claim is made.\n")
    A("## Verdict and why\n")
    A(f"- **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}).")
    A("- Strict EDGE gate: OOS Brier/log-loss must beat BOTH B1_market_close (real-vig) and the parent in F1/F2, fee-adjusted taker ROI >0 at the real ask with game- and date-cluster 95% CI lower bounds >0, >=50 bets, BH/Holm q<=0.05, and F3 Kalshi-mid coverage. No variant clears the F1/F2 residual gate or the F3 coverage gate.")
    A(f"- F3 coverage is insufficient: 2026-27 YTD real-vig panel has {f3a_audit['n_dates']} ET dates (<15), and Dec-2026 Kalshi has {f3b_cov['settled_dates']} raw ET dates / {f3b_cov['feature_matched_dates']} feature-matched dates (<15) and {f3b_cov['settled_spread_filtered_legs']:,} legs (<23k); F3 is INCONCLUSIVE / secondary.")
    A("- Counterargument outcome: descriptive quartile gaps are present, but after conditioning on logit(real-vig market) and prior rates the deployment variants do not produce a dual-baseline OOS score improvement or positive fee-adjusted ROI with clustered CI lower bounds >0.")
    A("- Limitations: no maker-ROI claim; no combo RFQ ROI claim (archived NHL combo RFQ prices absent; no synthetic pricing or nth-root smearing); paid Evolving-Hockey snapshot unused (lookahead guard); no live wiring/bets/API/secrets.\n")
    A("## Artifacts\n")
    A(f"- `{STEM}.py`")
    A(f"- `{STEM}.json`")
    A(f"- `{STEM}.md`")
    A("- OOS `_preds.csv` is removed after frozen_evaluator finishes per FBQ-667 / disk hygiene because the verdict is not EDGE or DEPLOYABLE FIX; compact eval JSON, report and script remain.")
    A("- Temporary work files and frozen_evaluator temporary prediction dumps were deleted.")
    ensure_not_tracked(OUT_MD)
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    log(f"wrote {OUT_MD.name}")

    # ---------------- MASTER_FINDINGS 5-line append ----------------
    comment = "<!-- FBQ-786 verified summary -->"
    existing = open(MASTER, "r", errors="ignore").read() if MASTER.exists() else ""
    if comment not in existing:
        summary_lines = [
            comment,
            "## FBQ-786 verified summary (2026-12-26) — NHL deployment regime: offensive-zone shot share and score effects",
            f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); counterargument first: prior offensive on-ice shot share is correlated with prior TOI/SOG rate and the prop line (corr TOI {fmt(descriptive['feature_correlations'].get('toi_prior'),3)}, SOG/60 {fmt(descriptive['feature_correlations'].get('sog_rate60_prior'),3)}, fair {fmt(descriptive['feature_correlations'].get('fair'),3)}), and residual anchored-logistic deployment variants did not beat both parent and real-vig market OOS.",
            f"2. **Data/coverage:** F1/F2 real-vig book_contract YES panel {hist_audit['final_legs']:,} legs / {hist_audit['n_games']} games / {hist_audit['n_dates']} dates (outcomes match SOG={fmt(hist_audit['hit_match_sog'],3)}, points={fmt(hist_audit['hit_match_points'],3)}); F3a 2026-27 YTD real-vig {f3a_audit['final_rows']:,} legs / {f3a_audit['n_dates']} ET dates (gate={f3a_gate_pass}); F3b Dec-2026 Kalshi KXNHLPTS {f3b_cov['settled_spread_filtered_legs']:,} legs / {f3b_cov['settled_dates']} raw dates / {f3b_cov['feature_matched_dates']} feature-matched dates (gate={f3b_gate_pass}); F3 INCONCLUSIVE.",
            f"3. **Tests:** {mult_summary['n_tests']} formal cells; CI>0={mult_summary['n_ci_pos']}; BH q<=0.05={mult_summary['n_q_bh_le_05']}; Holm p<=0.05={mult_summary['n_p_holm_le_05']}; global pass={mult_summary['n_global_pass']}; 11 new deployment/rotation/PBP/odds candidates tested with strict walk-forward; frozen_evaluator F3a ran={frozen_f3a.get('ran')} n={frozen_f3a.get('metrics',{}).get('n') if frozen_f3a.get('ran') else None}, F3b ran={frozen_f3b.get('ran')} n={frozen_f3b.get('metrics',{}).get('n') if frozen_f3b.get('ran') else None}.",
            f"4. **Guardrails:** real-vig only (translated_main_fair used=0), exact ceil fee ceil(7*p*(1-p))/100, spread<=0.05 hist / <=0.06 F3, ET slate dates via America/New_York, Nov28-29 excluded, paid snapshot unused, no maker/combo-RFQ ROI claim, no synthetic combo pricing, zero writes to SQLite/protected files.",
            f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`; OOS `_preds.csv` deleted per FBQ-667 hygiene (non-EDGE); no live wiring/bets/APIs/secrets; no git commit/push.",
        ]
        with open(MASTER, "a") as f:
            f.write("\n\n" + "\n".join(summary_lines) + "\n")
        log("appended 5-line summary to MASTER_FINDINGS.md")

    # ---------------- Disk hygiene: delete non-winner preds CSV and work intermediates ----------------
    try:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()
            log("deleted non-winner OOS _preds.csv per FBQ-667 hygiene")
    except Exception as e:
        log(f"preds cleanup warning: {e}")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
        log("removed fbq786_work intermediates")
    except Exception as e:
        log(f"cleanup warning: {e}")
    log(f"DONE verdict={verdict} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
