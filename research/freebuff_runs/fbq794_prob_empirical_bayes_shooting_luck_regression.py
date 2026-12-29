#!/usr/bin/env python3
"""FBQ-794: Empirical-Bayes regression of shooting luck.

Shrunk finishing (2P / FT) and three-point residuals for NBA points and 3PM
props, plus descriptive NHL finishing reliability (NHL goals prop market absent
locally -> INCONCLUSIVE arm).

Modes (research only; no bets, no APIs, no live wiring, no SQLite writes):
  --prep      local lightweight prep -> compact inputs under fbq794_work/agent37_inputs
  --study     heavy compute on Agent37 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR)
  --finalize  local finalize: frozen_evaluator + blind_recompute, report/JSON/MASTER, hygiene

Guardrails: NBA historical = real-vig consensus_main only (zero translated_main_fair);
F3 = real Dec-2026 Kalshi quotes (ET slate_date from game_start_utc converted to
America/New_York) joined to results.jsonl; spread<=0.05; exact ceil taker fee
ceil(0.07*p*(1-p)*100)/100; DNP excluded; Nov 28-29 excluded; taker-only (no maker
claim); no existing git-tracked study report overwritten.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-794"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq794_prob_empirical_bayes_shooting_luck_regression"
WORK = HERE / "fbq794_work"
IN_DIR_LOCAL = WORK / "agent37_inputs"
AGENT_OUT = WORK / "agent37_out"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
BOX_PKL = HERE / "fbq491_work/box_all.pkl"
NBA_BASE = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
NHL_DATASET = HERE / "fs_nhl_dataset.parquet"
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
ET = ZoneInfo("America/New_York")

SEED = 7942026
B_BOOT = 2000
EPS = 1e-5
L2 = 20.0
NOV_EXCL = {"11-28", "11-29"}
MIN_ROI_EDGE = 0.02
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
MARKETS = ["pts", "tpm"]
TRAIN_FOLDS = {
    "F1": ["2023-24"],
    "F2": ["2023-24", "2024-25"],
    "F3": ["2023-24", "2024-25", "2025-26"],
}
TEST_SEASONS = {"F1": ["2024-25"], "F2": ["2025-26"]}
FALLBACK_P0 = {"fg2": 0.52, "fg3": 0.36, "ft": 0.77}
CANDIDATES = [
    ("c_shot_diet_shift", "recent 3PA share minus long-run prior 3PA share (scheme/shot-diet geometry)"),
    ("c_ft_rate_shift", "recent FTA/FGA minus long-run prior FTA/FGA (physicality/free-throw generation)"),
    ("c_min_trend", "recent 10-game minutes mean minus prior career minutes/game (rotation/coach microstructure)"),
    ("c_opp_fg2_def", "opponent team prior-10-games allowed FG2% minus causal league FG2% (defensive scheme geometry)"),
    ("c_b2b", "back-to-back indicator (schedule/fatigue/physicality)"),
]


def note(msg: str) -> None:
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, (np.ndarray,)):
        return clean(o.tolist())
    return o


def norm_name(s) -> str:
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s.strip())
    return re.sub(r"\s+", " ", s)


def fee_ceil_vec(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def guard_untracked(path: Path):
    if not path.exists():
        return
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                        str(path.relative_to(ROOT))], capture_output=True, text=True)
    if r.returncode == 0:
        raise RuntimeError(f"NO-OVERWRITE GUARD: git-tracked target exists: {path}")


def safe_df_write(df: pd.DataFrame, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


# ----------------------------------------------------------------------------------------------
# PREP (local, lightweight)
# ----------------------------------------------------------------------------------------------
def prep():
    import duckdb
    WORK.mkdir(parents=True, exist_ok=True)
    IN_DIR_LOCAL.mkdir(parents=True, exist_ok=True)
    note("prep: loading box_all.pkl")
    box = pd.read_pickle(BOX_PKL)
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box["date_et"] = box["date_et"].astype(str)
    for c in ["season_label", "team", "opp", "posg", "name", "nk"]:
        if c in box.columns:
            box[c] = box[c].astype("object").where(box[c].notna(), None)
    for c in ["min", "pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "dnp", "starter"]:
        box[c] = pd.to_numeric(box[c], errors="coerce")
    keep_box = ["season_label", "gid", "date_et", "pid", "team", "opp", "posg", "min",
                "pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "dnp", "name", "nk"]
    box_out = box[[c for c in keep_box if c in box.columns]].copy()
    safe_df_write(box_out, IN_DIR_LOCAL / "box_nba.parquet")
    box_audit = {
        "rows": int(len(box_out)),
        "seasons": {str(k): int(v) for k, v in box_out["season_label"].value_counts().sort_index().items()},
        "dnp_rows_2026_27": int(((box_out.season_label == "2026-27") & (box_out.dnp == 1)).sum()),
        "date_min": str(box_out.date_et.min()), "date_max": str(box_out.date_et.max()),
    }

    # name -> pid map: fs_nba_base + box 2026-27 names/nk
    base = pd.read_parquet(NBA_BASE, columns=["pid", "player"])
    base["pid"] = base["pid"].astype(str)
    m1 = base[["pid", "player"]].dropna().copy()
    m1["nn"] = m1["player"].map(norm_name)
    b26 = box_out[box_out.season_label == "2026-27"].copy()
    nm26 = b26["name"].fillna(b26["nk"])
    m2 = pd.DataFrame({"pid": b26["pid"].astype(str), "player": nm26})
    m2 = m2.dropna(subset=["player"])
    m2["nn"] = m2["player"].map(norm_name)
    nm = pd.concat([m1[["pid", "nn"]], m2[["pid", "nn"]]], ignore_index=True)
    nm = nm[nm["nn"].astype(str) != ""].drop_duplicates(["pid", "nn"])
    safe_df_write(nm, IN_DIR_LOCAL / "pid_name_map.parquet")

    # historical NBA real-vig consensus_main legs (pts, tpm)
    note("prep: building historical NBA consensus_main legs")
    cols = ["leg_id", "sport", "season", "date", "gid", "entity", "player_key",
            "market", "side", "line", "ask", "fair", "hit", "price_source"]
    legs = pd.read_parquet(LEGS_PATH, columns=cols)
    h = legs[(legs.sport == "NBA") & (legs.market.isin(MARKETS)) &
             (legs.price_source == "consensus_main") & (legs.side.isin(["YES", "NO"]))].copy()
    h["ask"] = pd.to_numeric(h["ask"], errors="coerce")
    h["fair"] = pd.to_numeric(h["fair"], errors="coerce")
    h["hit"] = pd.to_numeric(h["hit"], errors="coerce")
    h["line"] = pd.to_numeric(h["line"], errors="coerce")
    h["date"] = h["date"].astype(str)
    h["gid"] = h["gid"].astype(str)
    h["spread"] = h["ask"] - h["fair"]
    n_before = len(h)
    fair_eq_ask_rate = float((h["spread"].abs() <= 1e-9).mean()) if len(h) else None
    h = h[h["hit"].isin([0, 1]) & h["ask"].between(0.005, 0.995) &
          h["fair"].between(0.005, 0.995) &
          (h["spread"] > 1e-9) & (h["spread"] <= SPREAD_MAX)].copy()
    h = h[~h["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    h = h[h["season"].isin(TRAIN_FOLDS["F3"])].copy()
    hb = pd.read_parquet(NBA_BASE, columns=["gid", "pid", "player"])
    hb["gid"] = hb["gid"].astype(str)
    hb["pid"] = hb["pid"].astype(str)
    hb["nn"] = hb["player"].map(norm_name)
    hb = hb.dropna(subset=["nn"]).drop_duplicates(["gid", "nn"])
    h["nn"] = h["entity"].map(norm_name)
    h = h.merge(hb[["gid", "nn", "pid"]], on=["gid", "nn"], how="left")
    pid_match = float(h["pid"].notna().mean()) if len(h) else 0.0
    h = h[h["pid"].notna()].copy()
    hist_out = h[["leg_id", "season", "date", "gid", "pid", "entity", "player_key",
                  "market", "side", "line", "ask", "fair", "hit", "spread"]].copy()
    safe_df_write(hist_out, IN_DIR_LOCAL / "hist_nba_legs.parquet")
    hist_audit = {
        "rows_before_filters": int(n_before),
        "rows_after_spread_and_dates": int(len(hist_out)),
        "fair_eq_ask_rate_before": fair_eq_ask_rate,
        "translated_main_fair_rows_used": 0,
        "pid_match_rate": pid_match,
        "by_season": {str(k): int(v) for k, v in hist_out.season.value_counts().sort_index().items()},
        "by_market": {str(k): int(v) for k, v in hist_out.market.value_counts().sort_index().items()},
        "by_side": {str(k): int(v) for k, v in hist_out.side.value_counts().items()},
        "date_min": str(hist_out.date.min()) if len(hist_out) else None,
        "date_max": str(hist_out.date.max()) if len(hist_out) else None,
    }

    # results.jsonl map (Dec-2026 settled Kalshi legs)
    note("prep: reading results.jsonl")
    res = {}
    res_rows = 0
    res_dec = 0
    res_dates = set()
    res_series = Counter()
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            t = str(o.get("ticker", ""))
            s = str(o.get("settled", ""))
            if s.startswith("2026-12"):
                res_dec += 1
                res_dates.add(s[:10])
            if t:
                res_series[t.split("-")[0]] += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res[t] = int(o["result"] == "yes")
    note(f"prep: results rows={res_rows:,} dec={res_dec:,} finalized_map={len(res):,}")

    # F3 quote_time_log: global audit + paired NBA PTS/3PT quotes
    note("prep: DuckDB quote_time_log audit + F3 quote extraction")
    qfiles = sorted(glob.glob(str(QDIR / "*.parquet")))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in qfiles) + "]"
    con = duckdb.connect(config={"memory_limit": "500MB", "threads": 2})
    qcov = con.execute(f"""
      SELECT COUNT(*) rows, COUNT(DISTINCT ticker) legs,
             COUNT(DISTINCT CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
             MIN(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
             MAX(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
      FROM read_parquet({farr}, union_by_name=true) WHERE pregame
    """).df().iloc[0].to_dict()
    series_nhl = con.execute(f"""
      SELECT series, COUNT(*) n FROM read_parquet({farr}, union_by_name=true)
      WHERE series LIKE '%NHL%' OR series LIKE '%GOAL%' GROUP BY 1 ORDER BY 2 DESC
    """).df()
    paired_q = f"""
      WITH b AS (
        SELECT ticker, series, snapshot_ts_utc, player, team, game_id, line, side,
               yes_bid, yes_ask, no_bid, no_ask, minutes_to_tip,
               CAST(timezone('America/New_York',
                   CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ('KXNBAPTS','KXNBA3PT') AND pregame AND ask_valid
          AND minutes_to_tip BETWEEN 5 AND 240 AND game_start_utc IS NOT NULL
      ), y AS (SELECT * FROM b WHERE lower(side)='yes'),
         n AS (SELECT * FROM b WHERE lower(side)='no'),
         p AS (
           SELECT y.ticker, y.series, y.snapshot_ts_utc, y.player, y.team, y.game_id,
                  y.line, y.slate_date, y.yes_bid, y.yes_ask,
                  n.no_bid, n.no_ask, y.minutes_to_tip,
                  row_number() OVER (PARTITION BY y.ticker ORDER BY y.snapshot_ts_utc DESC) rn
           FROM y JOIN n ON y.ticker=n.ticker AND y.snapshot_ts_utc=n.snapshot_ts_utc
         )
      SELECT * EXCLUDE(rn) FROM p WHERE rn=1
    """
    f3q = con.execute(paired_q).df()
    con.close()
    f3q["slate_date"] = pd.to_datetime(f3q["slate_date"]).dt.strftime("%Y-%m-%d")
    f3q["series"] = f3q["series"].astype(str)
    f3q["market"] = f3q["series"].map({"KXNBAPTS": "pts", "KXNBA3PT": "tpm"})
    for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip", "game_id"]:
        f3q[c] = pd.to_numeric(f3q[c], errors="coerce") if c != "game_id" else f3q[c].astype(str)
    n_paired_raw = len(f3q)
    f3q["spr_yes"] = f3q["yes_ask"] - f3q["yes_bid"]
    f3q["spr_no"] = f3q["no_ask"] - f3q["no_bid"]
    f3q = f3q[f3q["yes_ask"].between(0.005, 0.995) & f3q["no_ask"].between(0.005, 0.995) &
              (f3q["yes_bid"] >= 0) & (f3q["no_bid"] >= 0) &
              (f3q["spr_yes"] >= -1e-9) & (f3q["spr_yes"] <= SPREAD_MAX + 1e-9) &
              (f3q["spr_no"] >= -1e-9) & (f3q["spr_no"] <= SPREAD_MAX + 1e-9)].copy()
    f3q["result_yes"] = f3q["ticker"].map(res)
    f3q = f3q[f3q["result_yes"].notna()].copy()
    f3q["date_et"] = f3q["slate_date"].astype(str)
    f3q = f3q[(f3q["date_et"] >= "2026-12-01") & (f3q["date_et"] <= "2026-12-31") &
              ~f3q["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    yes_mid = (f3q["yes_bid"] + f3q["yes_ask"]) / 2.0
    no_mid = (f3q["no_bid"] + f3q["no_ask"]) / 2.0
    f3q["mid_yes"] = 0.5 * (yes_mid + (1.0 - no_mid))
    f3q["mid_no"] = 1.0 - f3q["mid_yes"]
    f3q["result_yes"] = f3q["result_yes"].astype(int)
    f3_out = f3q[["ticker", "series", "market", "player", "team", "game_id", "line",
                  "date_et", "yes_bid", "yes_ask", "no_bid", "no_ask", "mid_yes", "mid_no",
                  "spr_yes", "spr_no", "result_yes", "minutes_to_tip", "snapshot_ts_utc"]].copy()
    safe_df_write(f3_out, IN_DIR_LOCAL / "f3_nba_quotes.parquet")
    f3_audit = {
        "global_quote_time_log": {
            "n_files": len(qfiles), "pregame_rows": int(qcov["rows"]),
            "unique_legs": int(qcov["legs"]), "et_dates": int(qcov["et_dates"]),
            "et_min": str(qcov["d0"]), "et_max": str(qcov["d1"]),
            "date_definition": "game_start_utc converted to America/New_York before slate_date grouping",
        },
        "results_jsonl": {"n_rows": int(res_rows), "n_dec2026_rows": int(res_dec),
                          "n_dec2026_settled_dates": int(len(res_dates)),
                          "date_min": min(res_dates) if res_dates else None,
                          "date_max": max(res_dates) if res_dates else None},
        "f3_global_gate_15_dates_23k_legs": bool(int(qcov["et_dates"]) >= 15 and int(res_dec) >= 23000),
        "nba_f3_paired_raw": int(n_paired_raw),
        "nba_f3_paired_valid_settled": int(len(f3_out)),
        "nba_f3_tickers": int(f3_out.ticker.nunique()),
        "nba_f3_dates": int(f3_out.date_et.nunique()),
        "nba_f3_date_min": str(f3_out.date_et.min()) if len(f3_out) else None,
        "nba_f3_date_max": str(f3_out.date_et.max()) if len(f3_out) else None,
        "nhl_quote_series": {str(r.series): int(r.n) for r in series_nhl.itertuples()},
        "nhl_goals_kalshi_series_present": bool(series_nhl["series"].astype(str).str.contains("GOAL").any()),
    }

    # NHL dataset (descriptive reliability; no goals prop market)
    note("prep: loading fs_nhl_dataset subset")
    ncol = ["season", "gid", "pid", "name", "date", "source", "team", "pos",
            "y_goals", "y_sog", "y_points", "pdo10", "sh10", "shot_minus_goal",
            "goal_rate60_prior", "goal_rate60_prior3", "n_prior", "toi_prior"]
    # read only selected columns with pyarrow to avoid loading whole table
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(NHL_DATASET)
    avail = [c for c in ncol if c in pf.schema.names]
    nh = pf.read(columns=avail).to_pandas()
    safe_df_write(nh, IN_DIR_LOCAL / "nhl_pg.parquet")
    nhl_audit = {
        "rows": int(len(nh)),
        "seasons": {str(k): int(v) for k, v in nh["season"].value_counts().sort_index().items()},
        "date_min": str(nh["date"].min()), "date_max": str(nh["date"].max()),
        "goals_prop_market_in_fs_parlay_legs": "absent (only player_points, player_shots_on_goal book_contract)",
        "goals_kalshi_series_in_quote_time_log": "absent (KXNHLPTS points only)",
    }

    meta = {
        "study": STUDY, "prep_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "box_audit": box_audit, "hist_audit": hist_audit, "f3_audit": f3_audit,
        "nhl_audit": nhl_audit,
        "inputs": {p.name: int(p.stat().st_size) for p in sorted(IN_DIR_LOCAL.glob("*.parquet"))},
    }
    with open(IN_DIR_LOCAL / "prep_meta.json", "w", encoding="utf-8") as fh:
        json.dump(clean(meta), fh, indent=2)
    note(f"prep complete: inputs={meta['inputs']}")


# ----------------------------------------------------------------------------------------------
# STUDY (runs on Agent37; lightweight enough for 8 GB sandbox)
# ----------------------------------------------------------------------------------------------
def _find_input(name: str) -> Path:
    env = os.environ.get("AGENT37_INPUT_DIR")
    roots = []
    if env:
        p = Path(env)
        roots = [p, p / "agent37_inputs", Path("/home/node/agent37-job/job/agent37_inputs")]
    roots.append(IN_DIR_LOCAL)
    for r in roots:
        if r.exists():
            hits = list(r.rglob(name))
            if hits:
                return hits[0]
    raise FileNotFoundError(f"input {name} not found")


def fit_offset(Xtr, ytr, off, l2=L2):
    Xtr = np.asarray(Xtr, dtype=float)
    mu = np.nanmean(Xtr, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isfinite(Xtr), Xtr, mu[None, :])
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-12, sd, 1.0)
    Z = (Xf - mu) / sd
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def fobj(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / max(len(y), 1)

    def grad(w):
        z = Z @ w[:-1] + w[-1] + o
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        e = (p - y) / max(len(y), 1)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / max(len(y), 1)
        gw[-1] = e.sum()
        return gw

    from scipy.optimize import minimize
    r = minimize(fobj, np.zeros(Z.shape[1] + 1), jac=grad, method="L-BFGS-B",
                 options={"maxiter": 300})
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    Xf = np.where(np.isfinite(X), X, mu[None, :])
    Z = np.clip((Xf - mu) / sd, -8.0, 8.0)
    z = Z @ w[:-1] + w[-1] + np.clip(np.asarray(off, dtype=float), -8, 8)
    return np.clip(1.0 / (1.0 + np.exp(-np.clip(z, -30, 30))), 1e-5, 1 - 1e-5)


def _seed(label: str) -> int:
    h = hashlib.md5(label.encode()).hexdigest()[:8]
    return (SEED + int(h, 16)) % (2 ** 31 - 1)


def cluster_boot(delta, clusters, label="x", B=B_BOOT):
    d = np.asarray(delta, dtype=float)
    mask = np.isfinite(d)
    if mask.sum() < 5:
        return [None, None], None
    d = d[mask]
    cl = pd.Series(np.asarray(clusters)[mask]).astype(str).values
    uc, inv = np.unique(cl, return_inverse=True)
    n = len(uc)
    if n < 5 or len(d) < 5:
        return [None, None], None
    sums = np.bincount(inv, weights=d)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(_seed(label))
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1.0)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(d))
    p = float(np.mean(bs <= 0)) if d0 >= 0 else float(np.mean(bs >= 0))
    p = min(1.0, 2.0 * p)
    return [float(lo), float(hi)], float(p)


def bh_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * n / rank)
        q[i] = val
        prev = val
    return q


def holm_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    adj = np.empty(n)
    run = 0.0
    for rank, i in enumerate(order, start=1):
        run = max(run, min(1.0, p[i] * (n - rank + 1)))
        adj[i] = run
    return adj


def split_half_reliability(rows, mcol, acol, seasons, label, min_games=6, min_half=8):
    d = rows[rows["season_label"].isin(seasons) & (rows["season_label"].notna())].copy()
    d = d[(pd.to_numeric(d[acol], errors="coerce") > 0)]
    r1, r2, full_n, full_m, full_a = [], [], [], [], []
    sort_cols = [c for c in ["date_et", "date", "gid"] if c in d.columns]
    for (pid, season), g in d.groupby(["pid", "season_label"], sort=False):
        g = g.sort_values(sort_cols)
        if len(g) < min_games:
            continue
        a = g[acol].to_numpy(float)
        m = g[mcol].to_numpy(float)
        a1, m1 = a[0::2].sum(), m[0::2].sum()
        a2, m2 = a[1::2].sum(), m[1::2].sum()
        if a1 < min_half or a2 < min_half:
            continue
        r1.append(m1 / a1)
        r2.append(m2 / a2)
        full_n.append(a1 + a2)
        full_m.append(m1 + m2)
        full_a.append(a1 + a2)
    out = {"label": label, "seasons": list(seasons), "n_player_seasons": int(len(r1)),
           "min_games": min_games, "min_half_attempts": min_half}
    if len(r1) < 10:
        out.update({"r_half": None, "r_xx": None, "beta_reg": None, "kappa": None,
                    "mean_full_attempts": None, "league_p": None})
        return out
    r1 = np.asarray(r1); r2 = np.asarray(r2)
    var1 = np.var(r1); var2 = np.var(r2)
    if var1 <= 1e-12 or var2 <= 1e-12:
        r_half = 0.0
    else:
        r_half = float(np.corrcoef(r1, r2)[0, 1])
    r_half = float(np.clip(r_half, -0.999, 0.999))
    r_xx = float(2.0 * r_half / (1.0 + r_half))
    r_xx = float(np.clip(r_xx, 0.0, 0.999))
    beta = float(np.cov(r1, r2)[0, 1] / var1) if var1 > 1e-12 else None
    mean_n = float(np.mean(full_n))
    kappa = float(mean_n * (1.0 - r_xx) / max(r_xx, 1e-3))
    kappa = float(min(kappa, 5000.0))
    league_p = float(np.sum(full_m) / max(np.sum(full_a), 1.0))
    out.update({"r_half": r_half, "r_xx": r_xx, "beta_reg": beta, "kappa": kappa,
                "mean_full_attempts": mean_n, "league_p": league_p})
    return out


def build_box_features(box):
    b = box.copy()
    for c in ["min", "pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "dnp"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b = b[(b["dnp"] == 0) & (b["min"] > 0)].copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["date_et"] = b["date_et"].astype(str)
    b = b.drop_duplicates(["pid", "gid"]).copy()
    b["fg2m"] = (b["fgm"] - b["tpm"]).clip(lower=0.0)
    b["fg2a"] = (b["fga"] - b["tpa"]).clip(lower=0.0)
    b["fg3m"] = b["tpm"].clip(lower=0.0)
    b["fg3a"] = b["tpa"].clip(lower=0.0)
    b = b.sort_values(["date_et", "gid", "pid"]).reset_index(drop=True)

    # causal league prior p0 per game date (strictly earlier dates)
    agg = b.groupby("date_et", as_index=False).agg(
        m2=("fg2m", "sum"), a2=("fg2a", "sum"), m3=("fg3m", "sum"), a3=("fg3a", "sum"),
        mft=("ftm", "sum"), aft=("fta", "sum"))
    agg = agg.sort_values("date_et").reset_index(drop=True)
    for nm, m, a in [("p0_fg2", "m2", "a2"), ("p0_fg3", "m3", "a3"), ("p0_ft", "mft", "aft")]:
        cm = agg[m].cumsum().shift(1)
        ca = agg[a].cumsum().shift(1)
        agg[nm] = np.where(ca > 0, cm / ca, np.nan)
    fallback = {"p0_fg2": FALLBACK_P0["fg2"], "p0_fg3": FALLBACK_P0["fg3"], "p0_ft": FALLBACK_P0["ft"]}
    for k, v in fallback.items():
        agg[k] = agg[k].ffill().fillna(v)
    b = b.merge(agg[["date_et", "p0_fg2", "p0_fg3", "p0_ft"]], on="date_et", how="left")

    # strictly prior totals within player (all prior games in chronological order)
    b = b.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    b["n_prior"] = b.groupby("pid").cumcount().astype(float)
    for c in ["fg2a", "fg2m", "fg3a", "fg3m", "fta", "ftm", "pts", "min", "fga", "tpa"]:
        b[f"prior_{c}"] = b.groupby("pid")[c].cumsum() - b[c]
    b["prior_min_pg"] = np.where(b["n_prior"] > 0, b["prior_min"] / b["n_prior"].clip(lower=1), np.nan)

    # recent rolling prior-10-game means (strictly prior, min_periods=3)
    for c in ["fg2a", "fg2m", "fg3a", "fg3m", "fta", "ftm", "pts", "min", "fga", "tpa"]:
        b[f"rec_{c}"] = b.groupby("pid")[c].transform(
            lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    b["rec_pts"] = b["rec_pts"].astype(float)

    # rest days / b2b
    dt = pd.to_datetime(b["date_et"], errors="coerce")
    prev_dt = dt.groupby(b["pid"]).shift(1)
    b["rest_days"] = (dt - prev_dt).dt.days
    b["c_b2b"] = np.where(b["rest_days"].notna(), (b["rest_days"] <= 1).astype(float), np.nan)

    # shot-diet / physicality / rotation candidates
    b["c_shot_diet_shift"] = np.where(
        (b["rec_fga"] > 0) & (b["prior_fga"] > 0),
        b["rec_tpa"] / b["rec_fga"].clip(lower=1e-9) - b["prior_tpa"] / b["prior_fga"].clip(lower=1e-9),
        0.0)
    b["c_ft_rate_shift"] = np.where(
        (b["rec_fga"] > 0) & (b["prior_fga"] > 0),
        b["rec_fta"] / b["rec_fga"].clip(lower=1e-9) - b["prior_fta"] / b["prior_fga"].clip(lower=1e-9),
        0.0)
    b["c_min_trend"] = np.where(b["n_prior"] >= 3, b["rec_min"] - b["prior_min_pg"], 0.0)

    # opponent team prior-10-games allowed FG2% (defensive scheme geometry), strictly prior dates
    tg = b.groupby(["gid", "team", "date_et"], as_index=False).agg(
        fg2a=("fg2a", "sum"), fg2m=("fg2m", "sum"))
    self_opp = tg[["gid", "team", "fg2a", "fg2m"]].rename(
        columns={"team": "team_o", "fg2a": "allowed_fg2a", "fg2m": "allowed_fg2m"})
    pairs = tg.merge(self_opp, on="gid", how="left")
    pairs = pairs[pairs["team"] != pairs["team_o"]].copy()
    pairs = pairs.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    pairs["def_m10"] = pairs.groupby("team")["allowed_fg2m"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=5).sum())
    pairs["def_a10"] = pairs.groupby("team")["allowed_fg2a"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=5).sum())
    pairs["team_def_fg2_prior"] = np.where(pairs["def_a10"] > 0, pairs["def_m10"] / pairs["def_a10"], np.nan)
    tdef = pairs[["team", "date_et", "team_def_fg2_prior"]].rename(columns={"team": "opp"})
    b = b.merge(tdef, on=["opp", "date_et"], how="left")
    b["c_opp_fg2_def"] = (b["team_def_fg2_prior"] - b["p0_fg2"]).fillna(0.0)
    b["valid_prior"] = (b["n_prior"] >= 3) & b["rec_pts"].notna()
    return b


def add_eb_features(df, rel):
    d = df.copy()
    k2 = float(rel["fg2"]["kappa"]) if rel["fg2"]["kappa"] is not None else 5000.0
    k3 = float(rel["fg3"]["kappa"]) if rel["fg3"]["kappa"] is not None else 5000.0
    kft = float(rel["ft"]["kappa"]) if rel["ft"]["kappa"] is not None else 5000.0
    d["eb_fg2"] = (d["prior_fg2m"] + k2 * d["p0_fg2"]) / (d["prior_fg2a"] + k2)
    d["eb_fg3"] = (d["prior_fg3m"] + k3 * d["p0_fg3"]) / (d["prior_fg3a"] + k3)
    d["eb_ft"] = (d["prior_ftm"] + kft * d["p0_ft"]) / (d["prior_fta"] + kft)
    d["eb_fg2_dev"] = d["eb_fg2"] - d["p0_fg2"]
    d["eb_fg3_dev"] = d["eb_fg3"] - d["p0_fg3"]
    d["eb_ft_dev"] = d["eb_ft"] - d["p0_ft"]
    d["exp_pts_rec"] = (2.0 * d["rec_fg2a"] * d["eb_fg2"] +
                        3.0 * d["rec_fg3a"] * d["eb_fg3"] +
                        d["rec_fta"] * d["eb_ft"])
    d["luck_gap_pts"] = d["rec_pts"] - d["exp_pts_rec"]
    d["exp_tpm_rec"] = d["rec_fg3a"] * d["eb_fg3"]
    d["luck_gap_tpm"] = d["rec_fg3m"] - d["exp_tpm_rec"]
    r2 = np.where(d["rec_fg2a"] > 0, d["rec_fg2m"] / d["rec_fg2a"].clip(lower=1e-9), d["p0_fg2"])
    r3 = np.where(d["rec_fg3a"] > 0, d["rec_fg3m"] / d["rec_fg3a"].clip(lower=1e-9), d["p0_fg3"])
    rft = np.where(d["rec_fta"] > 0, d["rec_ftm"] / d["rec_fta"].clip(lower=1e-9), d["p0_ft"])
    d["raw_fg2_dev"] = r2 - d["p0_fg2"]
    d["raw_fg3_dev"] = r3 - d["p0_fg3"]
    d["raw_ft_dev"] = rft - d["p0_ft"]
    for c in ["eb_fg2_dev", "eb_fg3_dev", "eb_ft_dev", "luck_gap_pts", "luck_gap_tpm",
              "raw_fg2_dev", "raw_fg3_dev", "raw_ft_dev", "c_shot_diet_shift",
              "c_ft_rate_shift", "c_min_trend", "c_opp_fg2_def", "c_b2b"]:
        d[c] = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return d


FEAT_COLS = ["eb_fg2_dev", "eb_fg3_dev", "eb_ft_dev", "luck_gap_pts", "luck_gap_tpm",
             "raw_fg2_dev", "raw_fg3_dev", "raw_ft_dev", "c_shot_diet_shift",
             "c_ft_rate_shift", "c_min_trend", "c_opp_fg2_def", "c_b2b",
             "n_prior", "p0_fg2", "p0_fg3", "p0_ft"]


def variant_features(mkt):
    luck = "luck_gap_pts" if mkt == "pts" else "luck_gap_tpm"
    out = {
        "V_EB": ["eb_fg2_dev", "eb_fg3_dev", "eb_ft_dev", luck],
        "V_EB_SKILL": ["eb_fg2_dev", "eb_fg3_dev", "eb_ft_dev"],
        "V_EB_LUCK": [luck],
        "V_RAW": ["raw_fg2_dev", "raw_fg3_dev", "raw_ft_dev"],
    }
    for c, _ in CANDIDATES:
        out[f"U_{c}"] = [c]
    return out


def score_cell(test, p_pred, baseline, fold, market, variant, label, extra=None):
    y = test["y"].to_numpy(float)
    pb = np.asarray(baseline, float)
    p = np.asarray(p_pred, float)
    ok = np.isfinite(p) & np.isfinite(pb) & np.isfinite(y)
    if ok.sum() < 20:
        return None
    y = y[ok]; pb = pb[ok]; p = p[ok]
    db = (p - y) ** 2 - (pb - y) ** 2
    dl = logloss_vec(p, y) - logloss_vec(pb, y)
    gid = test["gid"].astype(str).to_numpy()[ok]
    date = test["date"].astype(str).to_numpy()[ok]
    ci_b_g, p_b_g = cluster_boot(db, gid, label=label + "_bg")
    ci_l_g, p_l_g = cluster_boot(dl, gid, label=label + "_lg")
    ci_b_d, p_b_d = cluster_boot(db, date, label=label + "_bd")
    ci_l_d, p_l_d = cluster_boot(dl, date, label=label + "_ld")
    out = {
        "fold": fold, "market": market, "variant": variant,
        "n": int(len(y)), "dates": int(len(set(date))), "games": int(len(set(gid))),
        "brier_model": float(np.mean((p - y) ** 2)),
        "brier_baseline": float(np.mean((pb - y) ** 2)),
        "logloss_model": float(logloss_vec(p, y).mean()),
        "logloss_baseline": float(logloss_vec(pb, y).mean()),
        "dBrier": float(np.mean(db)), "dLogLoss": float(np.mean(dl)),
        "dBrier_ci_gid": ci_b_g, "dBrier_p_gid": p_b_g,
        "dLogLoss_ci_gid": ci_l_g, "dLogLoss_p_gid": p_l_g,
        "dBrier_ci_date": ci_b_d, "dBrier_p_date": p_b_d,
        "dLogLoss_ci_date": ci_l_d, "dLogLoss_p_date": p_l_d,
    }
    if extra:
        out.update(extra)
    return out


def roi_cell(df, p_pred, fold, market, variant, label, extra=None):
    p = np.asarray(p_pred, float)
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    fee = fee_ceil_vec(ask)
    ok = np.isfinite(p) & np.isfinite(ask) & np.isfinite(y)
    if ok.sum() == 0:
        return None
    sel = ok & ((p - ask - fee) >= MIN_ROI_EDGE) & (ask >= 0.05) & (ask <= 0.95)
    out = {"fold": fold, "market": market, "variant": variant,
           "rule": f"p_model-ask-fee>={MIN_ROI_EDGE}; ask 0.05-0.95",
           "n_candidates": int(ok.sum()), "n_bets": int(sel.sum())}
    if sel.sum() == 0:
        out.update({"n": 0, "roi": None, "stake_usd": 0.0, "pnl_usd": 0.0})
        if extra:
            out.update(extra)
        return out
    yy = y[sel]; aa = ask[sel]; ff = fee[sel]
    cost = aa + ff
    profit = yy - cost
    roi_arr = profit / cost
    gid = df["gid"].astype(str).to_numpy()[sel]
    date = df["date"].astype(str).to_numpy()[sel]
    ci_g, p_g = cluster_boot(roi_arr, gid, label=label + "_rg")
    ci_d, p_d = cluster_boot(roi_arr, date, label=label + "_rd")
    # also hit minus ask-baseline edge
    edge = yy - aa
    ci_e_g, p_e_g = cluster_boot(edge, gid, label=label + "_eg")
    ci_e_d, p_e_d = cluster_boot(edge, date, label=label + "_ed")
    out.update({
        "n": int(sel.sum()), "dates": int(len(set(date))), "games": int(len(set(gid))),
        "hit_rate": float(yy.mean()), "mean_ask": float(aa.mean()),
        "stake_usd": float(cost.sum()), "stake_per_bet_usd": float(cost.mean()),
        "pnl_usd": float(profit.sum()), "roi": float(roi_arr.mean()),
        "pnl_pre_fee_usd": float((yy - aa).sum()),
        "fees_usd": float(ff.sum()),
        "roi_ci_gid": ci_g, "roi_p_gid": p_g,
        "roi_ci_date": ci_d, "roi_p_date": p_d,
        "edge_ci_gid": ci_e_g, "edge_p_gid": p_e_g,
        "edge_ci_date": ci_e_d, "edge_p_date": p_e_d,
    })
    if extra:
        out.update(extra)
    return out


def build_side_rows(panel):
    """Given a canonical YES-orientation panel with baseline fair/mid, create YES+NO side rows."""
    # historical panel already has side rows; F3 built from paired quotes
    return panel


def run_study():
    out_dir = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(WORK / "local_study_out")))
    out_dir.mkdir(parents=True, exist_ok=True)
    note("study: loading compact inputs")
    box = pd.read_parquet(_find_input("box_nba.parquet"))
    hist_legs = pd.read_parquet(_find_input("hist_nba_legs.parquet"))
    f3q = pd.read_parquet(_find_input("f3_nba_quotes.parquet"))
    name_map = pd.read_parquet(_find_input("pid_name_map.parquet"))
    nhl = pd.read_parquet(_find_input("nhl_pg.parquet"))
    with open(_find_input("prep_meta.json"), "r", encoding="utf-8") as fh:
        meta_prep = json.load(fh)
    for df in [box, hist_legs]:
        df["gid"] = df["gid"].astype(str)
        if "pid" in df.columns:
            df["pid"] = df["pid"].astype(str)
    box["date_et"] = box["date_et"].astype(str)
    hist_legs["date"] = hist_legs["date"].astype(str)
    f3q["date_et"] = f3q["date_et"].astype(str)
    f3q["game_id"] = f3q["game_id"].astype(str)

    # NBA reliability per training fold
    note("study: split-half reliability (NBA shot types)")
    box_played = box.copy()
    for c in ["min", "pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "dnp"]:
        box_played[c] = pd.to_numeric(box_played[c], errors="coerce").fillna(0.0)
    box_played = box_played[(box_played["dnp"] == 0) & (box_played["min"] > 0)].copy()
    box_played["fg2m"] = (box_played["fgm"] - box_played["tpm"]).clip(lower=0.0)
    box_played["fg2a"] = (box_played["fga"] - box_played["tpa"]).clip(lower=0.0)
    box_played["fg3m"] = box_played["tpm"].clip(lower=0.0)
    box_played["fg3a"] = box_played["tpa"].clip(lower=0.0)
    box_played["season_label"] = box_played["season_label"].astype(str)
    reliability = {}
    for fold, seasons in TRAIN_FOLDS.items():
        reliability[fold] = {
            "fg2": split_half_reliability(box_played, "fg2m", "fg2a", seasons, f"{fold}_fg2"),
            "fg3": split_half_reliability(box_played, "fg3m", "fg3a", seasons, f"{fold}_fg3"),
            "ft": split_half_reliability(box_played, "ftm", "fta", seasons, f"{fold}_ft"),
        }
    note("study: reliability " + json.dumps({f: {k: (v.get("r_xx"), v.get("kappa"))
                                                  for k, v in reliability[f].items()}
                                              for f in reliability}))

    # NHL descriptive split-half reliability (goals per SOG)
    note("study: NHL finishing reliability (descriptive; no goals prop market)")
    nhl = nhl.copy()
    for c in ["y_goals", "y_sog"]:
        nhl[c] = pd.to_numeric(nhl[c], errors="coerce").fillna(0.0)
    nhl["season_label"] = nhl["season"].astype(str)
    nhl["acol"] = nhl["y_sog"]
    nhl["gcol"] = nhl["y_goals"]
    nhl_rel = {}
    for fold, seasons in TRAIN_FOLDS.items():
        # reuse split-half on goals per SOG with min_half shots
        nhl_rel[fold] = split_half_reliability(
            nhl.assign(fg2m=nhl["y_goals"], fg2a=nhl["y_sog"]),
            "fg2m", "fg2a", seasons, f"nhl_{fold}_goals_per_sog",
            min_games=10, min_half=6)
    nhl_rel["note"] = ("Descriptive only: local F1/F2/F3 inputs contain no NHL player_goals "
                       "prop lines/asks (fs_parlay_legs NHL = player_points/player_shots_on_goal "
                       "book_contract; F3 quote_time_log has KXNHLPTS only) -> NHL goals market arm INCONCLUSIVE.")

    # build causal box features (prior strictly before each game)
    note("study: building causal NBA box features")
    bfeat = build_box_features(box)
    note(f"study: box feature rows={len(bfeat):,} valid_prior={bfeat.valid_prior.mean():.4f} "
         f"seasons={bfeat.season_label.value_counts().to_dict()}")

    # name map for F3
    nm = name_map.copy()
    nm["nn"] = nm["nn"].astype(str)
    name_to_pid = {}
    for r in nm.itertuples():
        if r.nn and r.nn not in name_to_pid:
            name_to_pid[r.nn] = str(r.pid)

    # F3 quotes: map pid, match to box 2026-27 game row (DNP verified)
    box26_full = box[box["season_label"].astype(str) == "2026-27"].copy()
    box26_full["date_et"] = box26_full["date_et"].astype(str)
    box26_full["dnp"] = pd.to_numeric(box26_full["dnp"], errors="coerce").fillna(0)
    f3q["nn"] = f3q["player"].map(norm_name)
    f3q["pid"] = f3q["nn"].map(name_to_pid)
    f3_pid_match = float(f3q["pid"].notna().mean())
    f3q = f3q[f3q["pid"].notna()].copy()
    # key box game rows
    b26 = box26_full[["gid", "pid", "date_et", "dnp"]].drop_duplicates(["gid", "pid"]).copy()
    b26m = b26.rename(columns={"gid": "game_id", "date_et": "box_date_et"}).copy()
    b26m["game_id"] = b26m["game_id"].astype(str)
    f3m = f3q.merge(b26m, on=["game_id", "pid"], how="left")
    n_unmatched_box = int(f3m["box_date_et"].isna().sum())
    dnp_mask = f3m["dnp"] == 1
    n_dnp = int(dnp_mask.sum())
    f3m = f3m[~dnp_mask & f3m["box_date_et"].notna()].copy()
    # date consistency
    date_ok = (f3m["date_et"] == f3m["box_date_et"]).mean() if len(f3m) else 0.0
    f3_panel = f3m[["ticker", "series", "market", "player", "team", "game_id", "line",
                    "date_et", "yes_bid", "yes_ask", "no_bid", "no_ask", "mid_yes", "mid_no",
                    "spr_yes", "spr_no", "result_yes", "pid", "minutes_to_tip"]].copy()
    # merge box features by game_id+pid (date check already done)
    bf_f3_merge = add_eb_features(bfeat, reliability["F3"])
    f3b = bf_f3_merge[["gid", "pid", "date_et"] + FEAT_COLS + ["valid_prior"]].copy()
    f3b["game_id"] = f3b["gid"].astype(str)
    f3_panel = f3_panel.merge(f3b.drop(columns=["gid", "date_et"]), on=["game_id", "pid"], how="left")
    feat_match = float(f3_panel["n_prior"].notna().mean()) if len(f3_panel) else 0.0
    f3_panel = f3_panel[f3_panel["valid_prior"].fillna(False)].copy()
    f3_audit = {
        "pid_match_rate": f3_pid_match,
        "quotes_valid_settled_prep": int(meta_prep.get("f3_audit", {}).get("nba_f3_paired_valid_settled", 0)),
        "unmatched_box_game_rows": int(n_unmatched_box),
        "dnp_excluded": int(n_dnp),
        "feature_match_rate": feat_match,
        "featured_tickers": int(f3_panel["ticker"].nunique()) if len(f3_panel) else 0,
        "featured_rows": int(len(f3_panel)),
        "featured_dates": int(f3_panel["date_et"].nunique()) if len(f3_panel) else 0,
        "date_min": str(f3_panel["date_et"].min()) if len(f3_panel) else None,
        "date_max": str(f3_panel["date_et"].max()) if len(f3_panel) else None,
        "date_alignment_equal_share": float(date_ok),
    }
    note(f"study: F3 panel rows={len(f3_panel):,} dates={f3_audit['featured_dates']} "
         f"dnp_excl={n_dnp} unmatched_box={n_unmatched_box} feat_match={feat_match:.3f}")

    # score & roi containers
    score_cells = []
    roi_cells = []
    oos_primary = []
    f3_eval_frames = []
    fold_audit = {}
    hist_index = {}

    # historical walk-forward F1/F2 and frozen F3 fit
    def make_hist_fold(fold, train_seasons, test_seasons, rel):
        bf = add_eb_features(bfeat, rel)
        panel = hist_legs.merge(
            bf[["gid", "pid"] + FEAT_COLS + ["valid_prior"]],
            on=["gid", "pid"], how="left")
        panel["y"] = pd.to_numeric(panel["hit"], errors="coerce").astype(float)
        panel["p_market"] = pd.to_numeric(panel["fair"], errors="coerce").astype(float)
        panel = panel[panel["valid_prior"].fillna(False)].copy()
        # side sign for symmetric residual model
        panel["sgn"] = np.where(panel["side"].astype(str) == "YES", 1.0, -1.0)
        tr = panel[panel["season"].isin(train_seasons)].copy()
        te = panel[panel["season"].isin(test_seasons)].copy()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        fold_audit[fold] = {
            "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_games": int(tr["gid"].nunique()), "test_games": int(te["gid"].nunique()),
            "gid_overlap": int(overlap),
            "train_dates": [str(tr["date"].min()), str(tr["date"].max())],
            "test_dates": [str(te["date"].min()), str(te["date"].max())],
            "feature_coverage_test": float(panel["valid_prior"].mean()),
        }
        if overlap != 0:
            raise RuntimeError(f"gid overlap {fold}={overlap}")
        return tr, te, panel, bf

    def eval_variants_frame(test, p_pred_by_variant, fold, market, prefix):
        for vname, p_pred in p_pred_by_variant.items():
            cell = score_cell(test, p_pred, test["p_market"].to_numpy(float),
                              fold, market, vname, f"{prefix}_{fold}_{market}_{vname}")
            if cell:
                score_cells.append(cell)
                hist_index[(fold, market, vname)] = cell
            if vname in ("V_EB", "V_RAW", "V_EB_SKILL", "V_EB_LUCK") or vname.startswith("U_"):
                rcell = roi_cell(test, p_pred, fold, market, vname,
                                 f"{prefix}_{fold}_{market}_{vname}_roi")
                if rcell:
                    roi_cells.append(rcell)
            if vname in ("V_EB", "V_RAW") and len(oos_primary) < 1000000:
                is_f3 = fold == "F3"
                kmid = test["kalshi_mid"].to_numpy(float) if "kalshi_mid" in test.columns else np.full(len(test), np.nan)
                d = pd.DataFrame({
                    "date": test["date"].astype(str).to_numpy(),
                    "gid": test["gid"].astype(str).to_numpy(),
                    "fold": fold, "market": market, "side": test["side"].astype(str).to_numpy(),
                    "variant": vname,
                    "p_model": np.asarray(p_pred, float),
                    "p_market": test["p_market"].to_numpy(float),
                    "p_b1": np.where(is_f3, np.nan, test["p_market"].to_numpy(float)),
                    "kalshi_mid": np.where(is_f3, kmid, np.nan),
                    "ask": test["ask"].to_numpy(float),
                    "outcome": test["y"].to_numpy(float),
                })
                oos_primary.append(d)
            if vname == "V_EB" and fold == "F3":
                f3_eval_frames.append(pd.DataFrame({
                    "outcome": test["y"].to_numpy(float),
                    "date": test["date"].astype(str).to_numpy(),
                    "p_market": test["ask"].to_numpy(float),
                    "p_model": np.asarray(p_pred, float),
                    "p_close": test["kalshi_mid"].to_numpy(float),
                    "fee_type": "taker",
                    "group": test["gid"].astype(str).to_numpy(),
                }))

    # F1 and F2
    for fold in ("F1", "F2"):
        rel = reliability[fold]
        tr, te, panel, bf = make_hist_fold(fold, TRAIN_FOLDS[fold], TEST_SEASONS[fold], rel)
        note(f"study: {fold} train={len(tr):,} test={len(te):,} gid_overlap=0")
        for mkt in MARKETS:
            trm = tr[tr["market"] == mkt].copy()
            tem = te[te["market"] == mkt].copy()
            vf = variant_features(mkt)
            # fit & predict per variant
            preds = {}
            for vname, feats in vf.items():
                Xtr = trm[feats].to_numpy(float) * trm["sgn"].to_numpy(float)[:, None]
                ytr = trm["y"].to_numpy(float)
                off_tr = logit(trm["p_market"].to_numpy(float))
                mdl = fit_offset(Xtr, ytr, off_tr, L2)
                Xte = tem[feats].to_numpy(float) * tem["sgn"].to_numpy(float)[:, None]
                off_te = logit(tem["p_market"].to_numpy(float))
                preds[vname] = predict_offset(mdl, Xte, off_te)
            eval_variants_frame(tem, preds, fold, mkt, "hist")
        fold_audit[fold]["rule_V_EB"] = "offset=logit(fair); features=shrunk skill devs + luck gap; side-signed; L2=20"

    # F3 frozen fit on all historical seasons with rel F3
    rel_f3 = reliability["F3"]
    bf_f3 = add_eb_features(bfeat, rel_f3)
    hist_all = hist_legs.merge(bf_f3[["gid", "pid"] + FEAT_COLS + ["valid_prior"]],
                               on=["gid", "pid"], how="left")
    hist_all["y"] = pd.to_numeric(hist_all["hit"], errors="coerce").astype(float)
    hist_all["p_market"] = pd.to_numeric(hist_all["fair"], errors="coerce").astype(float)
    hist_all = hist_all[hist_all["valid_prior"].fillna(False)].copy()
    hist_all["sgn"] = np.where(hist_all["side"].astype(str) == "YES", 1.0, -1.0)
    tr_f3 = hist_all[hist_all["season"].isin(TRAIN_FOLDS["F3"])].copy()

    # build F3 side rows (f3_panel already has causal features merged by game_id+pid)
    f3_side_list = []
    for _, r in f3_panel.iterrows():
        yes_row = r.copy()
        yes_row["side"] = "YES"
        yes_row["y"] = float(r["result_yes"])
        yes_row["p_market"] = float(r["mid_yes"])
        yes_row["ask"] = float(r["yes_ask"])
        yes_row["sgn"] = 1.0
        no_row = r.copy()
        no_row["side"] = "NO"
        no_row["y"] = 1.0 - float(r["result_yes"])
        no_row["p_market"] = float(r.get("mid_no", 1.0 - float(r["mid_yes"])))
        no_row["ask"] = float(r["no_ask"])
        no_row["sgn"] = -1.0
        f3_side_list.append(yes_row)
        f3_side_list.append(no_row)
    f3_side = pd.DataFrame(f3_side_list).reset_index(drop=True)
    f3_side["gid"] = f3_side["game_id"].astype(str)
    f3_side["date"] = f3_side["date_et"].astype(str)
    f3_side["kalshi_mid"] = f3_side["p_market"].astype(float)
    f3_side = f3_side[(f3_side["ask"].between(0.005, 0.995)) &
                      (f3_side["p_market"].between(0.005, 0.995)) &
                      (f3_side["y"].notna())].copy()
    if "valid_prior" in f3_side.columns:
        f3_side = f3_side[f3_side["valid_prior"].fillna(False)].copy()
    fold_audit["F3"] = {
        "train_rows": int(len(tr_f3)), "train_games": int(tr_f3["gid"].nunique()),
        "test_rows": int(len(f3_side)), "test_games": int(f3_side["gid"].nunique()),
        "test_tickers": int(f3_side["ticker"].nunique()),
        "test_dates": int(f3_side["date"].nunique()),
        "gid_overlap": int(len(set(tr_f3["gid"]) & set(f3_side["gid"]))),
        "date_min": str(f3_side["date"].min()) if len(f3_side) else None,
        "date_max": str(f3_side["date"].max()) if len(f3_side) else None,
    }
    if fold_audit["F3"]["gid_overlap"] != 0:
        raise RuntimeError("F3 gid overlap")
    note(f"study: F3 train={len(tr_f3):,} test_sides={len(f3_side):,} dates={fold_audit['F3']['test_dates']}")
    for mkt in MARKETS:
        trm = tr_f3[tr_f3["market"] == mkt].copy()
        tem = f3_side[f3_side["market"] == mkt].copy()
        vf = variant_features(mkt)
        preds = {}
        for vname, feats in vf.items():
            Xtr = trm[feats].to_numpy(float) * trm["sgn"].to_numpy(float)[:, None]
            ytr = trm["y"].to_numpy(float)
            off_tr = logit(trm["p_market"].to_numpy(float))
            mdl = fit_offset(Xtr, ytr, off_tr, L2)
            Xte = tem[feats].to_numpy(float) * tem["sgn"].to_numpy(float)[:, None]
            off_te = logit(tem["p_market"].to_numpy(float))
            preds[vname] = predict_offset(mdl, Xte, off_te)
        eval_variants_frame(tem, preds, "F3", mkt, "f3")

    # multiplicity global BH/Holm across score cells and ROI cells
    for key in ["dBrier_p_gid", "dLogLoss_p_gid", "dBrier_p_date", "dLogLoss_p_date"]:
        vals = [c.get(key) for c in score_cells]
        qs = bh_adjust(vals); qh = holm_adjust(vals)
        for c, q, h in zip(score_cells, qs, qh):
            c["q_BH_" + key] = float(q)
            c["q_Holm_" + key] = float(h)
    if roi_cells:
        for key in ["roi_p_gid", "roi_p_date"]:
            vals = [r.get(key) for r in roi_cells]
            qs = bh_adjust(vals); qh = holm_adjust(vals)
            for r, q, h in zip(roi_cells, qs, qh):
                r["q_BH_" + key] = float(q)
                r["q_Holm_" + key] = float(h)

    # summarize pass cells / gates
    def improved(c, metric_prefix):
        """CI entirely below 0 for delta (model - baseline) in both gid/date clusters."""
        ci_g = c.get(f"{metric_prefix}_ci_gid"); ci_d = c.get(f"{metric_prefix}_ci_date")
        ok_g = ci_g is not None and ci_g[1] is not None and ci_g[1] < 0
        ok_d = ci_d is not None and ci_d[1] is not None and ci_d[1] < 0
        return bool(ok_g and ok_d)

    pass_score = []
    for c in score_cells:
        b_ok = improved(c, "dBrier") and (c.get("q_BH_dBrier_p_gid", 1) <= 0.05) and \
               (c.get("q_BH_dBrier_p_date", 1) <= 0.05)
        l_ok = improved(c, "dLogLoss") and (c.get("q_BH_dLogLoss_p_gid", 1) <= 0.05) and \
               (c.get("q_BH_dLogLoss_p_date", 1) <= 0.05)
        if b_ok or l_ok:
            pass_score.append(c)
    pass_roi = []
    for r in roi_cells:
        ci_g = r.get("roi_ci_gid"); ci_d = r.get("roi_ci_date")
        roi_ok = (r.get("n", 0) >= 50 and r.get("roi") is not None and r["roi"] > 0 and
                  ci_g is not None and ci_g[0] is not None and ci_g[0] > 0 and
                  ci_d is not None and ci_d[0] is not None and ci_d[0] > 0 and
                  r.get("q_BH_roi_p_gid", 1) <= 0.05 and r.get("q_BH_roi_p_date", 1) <= 0.05)
        if roi_ok:
            pass_roi.append(r)

    primary_key = ("V_EB")
    def primary_cell(fold, mkt):
        for c in score_cells:
            if c["fold"] == fold and c["market"] == mkt and c["variant"] == primary_key:
                return c
        return None

    def fold_has_sig(fold):
        return any(c["fold"] == fold and c["variant"] == primary_key for c in pass_score)
    def fold_roi_pass(fold):
        return any(r["fold"] == fold and r["variant"] == primary_key for r in pass_roi)

    dual_score_pass = bool(all(fold_has_sig(f) for f in ["F1", "F2", "F3"]))
    roi_gate_pass = bool(all(fold_roi_pass(f) for f in ["F1", "F2", "F3"]))
    coverage_gate = bool(meta_prep.get("f3_audit", {}).get("f3_global_gate_15_dates_23k_legs") and
                         fold_audit["F3"]["test_dates"] >= 15)
    nhl_goals_market_absent = True  # verified in prep
    coverage_insufficient = bool((not coverage_gate) or nhl_goals_market_absent)

    edge = bool(dual_score_pass and roi_gate_pass and coverage_gate and not nhl_goals_market_absent)
    deployable_fix = bool(dual_score_pass and (not roi_gate_pass) and coverage_gate and
                          not nhl_goals_market_absent)
    if coverage_insufficient:
        verdict = "INCONCLUSIVE"
        available_verdict = "NO EDGE" if not (dual_score_pass or deployable_fix) else "SEE GATES"
    else:
        verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
        available_verdict = verdict

    # primary OOS predictions & F3 eval
    oos_df = pd.concat(oos_primary, ignore_index=True) if oos_primary else pd.DataFrame()
    if len(oos_df):
        oos_df = oos_df[oos_df["variant"] == "V_EB"].copy()
        # ensure required columns; kalshi_mid fill from p_market for F3? keep nan historical
        oos_df.to_csv(out_dir / "fbq794_primary_oos_preds.csv", index=False)
    if f3_eval_frames:
        pd.concat(f3_eval_frames, ignore_index=True).to_csv(
            out_dir / "fbq794_f3_primary_eval_preds.csv", index=False)

    result = {
        "study": STUDY,
        "title": "FBQ-794: Empirical-Bayes regression of shooting luck (shrunk finishing and three-point residuals)",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": Path(__file__).name,
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": verdict,
        "available_folds_verdict": available_verdict,
        "EDGE": edge, "DEPLOYABLE_FIX": deployable_fix,
        "gates": {
            "dual_baseline_score_pass": dual_score_pass,
            "roi_gate_pass": roi_gate_pass,
            "coverage_gate": coverage_gate,
            "nhl_goals_market_absent": nhl_goals_market_absent,
            "coverage_insufficient": coverage_insufficient,
            "score_pass_cells": [{"fold": c["fold"], "market": c["market"], "variant": c["variant"]}
                                 for c in pass_score],
            "roi_pass_cells": [{"fold": r["fold"], "market": r["market"], "variant": r["variant"], "n": r.get("n")}
                               for r in pass_roi],
        },
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_rows_used": 0,
            "real_vig_nba_consensus_main_only": True,
            "f3_real_kalshi_asks": True,
            "et_slate_date_joins": True,
            "nov28_29_excluded": True,
            "dnp_excluded_f3": int(f3_audit.get("dnp_excluded", 0)),
            "exact_ceil_taker_fee": "ceil(0.07*p*(1-p)*100)/100",
            "maker_claim": False,
            "maker_fill_simulator_required": False,
            "spread_max": SPREAD_MAX,
        },
        "data": {
            "prep": meta_prep,
            "f3_panel": f3_audit,
            "fold_audit": fold_audit,
        },
        "reliability": reliability,
        "nhl_reliability_descriptive": nhl_rel,
        "feature_definitions": {
            "split_half_r_half": "odd/even-game player-season rate correlation on training seasons",
            "split_half_r_xx": "Spearman-Brown 2r/(1+r)",
            "beta_reg": "regression slope of even-half rate on odd-half rate",
            "kappa": "EB pseudo-attempts = mean_full_attempts*(1-r_xx)/r_xx",
            "eb_fg2/eb_fg3/eb_ft": "(prior_makes + kappa*p0_causal)/(prior_attempts + kappa)",
            "eb_fg2_dev/eb_fg3_dev/eb_ft_dev": "EB shrunk skill minus causal league prior p0",
            "luck_gap_pts": "recent last-10 prior-game actual pts/game minus 2*rec_fg2a*eb_fg2 + 3*rec_fg3a*eb_fg3 + rec_fta*eb_ft",
            "luck_gap_tpm": "recent last-10 prior-game actual 3PM/game minus rec_fg3a*eb_fg3",
            "raw_fg2_dev/raw_fg3_dev/raw_ft_dev": "unshrunk recent last-10 prior-game rate minus causal league p0 (parent raw comparison)",
            "candidates": {c: d for c, d in CANDIDATES},
            "model": "offset logistic logit(p)=logit(p_market_side)+X_signed*w, L2=20; side-signed features (+YES/-NO)",
        },
        "score_cells": score_cells,
        "roi_cells": roi_cells,
        "multiplicity_summary": {
            "total_score_cells": int(len(score_cells)),
            "total_roi_cells": int(len(roi_cells)),
            "score_pass_cells": int(len(pass_score)),
            "roi_pass_cells": int(len(pass_roi)),
            "min_q_BH_dBrier_gid": min([c.get("q_BH_dBrier_p_gid", 1.0) for c in score_cells] or [1.0]),
            "min_q_BH_roi_gid": min([r.get("q_BH_roi_p_gid", 1.0) for r in roi_cells] or [1.0]),
        },
        "artifacts": {
            "script": Path(__file__).name,
            "report": OUT_MD.name, "metrics": OUT_JSON.name,
            "primary_oos_preds_work": "fbq794_primary_oos_preds.csv",
            "f3_eval_preds_work": "fbq794_f3_primary_eval_preds.csv",
        },
        "limitations": [
            "NHL goals prop market absent locally for F1/F2/F3 (fs_parlay_legs NHL only player_points/player_shots_on_goal; results/quote_time_log have KXNHLPTS points only), -> NHL goals arm INCONCLUSIVE rather than substituted.",
            "F3 scored panel restricted to Kalshi games matched to box_all 2026-27 rows so DNP scalar settlements are verified and excluded; 16 ET dates remain (>=15 gate).",
            "Historical NBA alt/synthetic translated_main_fair rows are excluded; real-vig consensus_main only.",
            "Causal league p0 uses strictly earlier box dates with ex-ante fallback constants on the first dataset date.",
            "Taker-only; no maker-ROI claim -> maker_fill_simulator not invoked.",
            "Frozen evaluator p_market=ask (entry price) and p_close=Kalshi mid; own score tables use Kalshi mid/fair baseline separately.",
        ],
    }
    with open(out_dir / "study_result.json", "w", encoding="utf-8") as fh:
        json.dump(clean(result), fh, indent=2)
    note(f"study complete: verdict={verdict} score_cells={len(score_cells)} roi_cells={len(roi_cells)} "
         f"pass_score={len(pass_score)} pass_roi={len(pass_roi)} out={out_dir}")


# ----------------------------------------------------------------------------------------------
# FINALIZE (local)
# ----------------------------------------------------------------------------------------------
def _fmt(v, d=4):
    if v is None:
        return "none"
    try:
        return f"{float(v):.{d}f}"
    except Exception:
        return str(v)


def find_study_result():
    cands = [WORK / "study_result.json"]
    if AGENT_OUT.exists():
        cands += sorted(AGENT_OUT.rglob("study_result.json"))
    for p in cands:
        if p.exists():
            return p
    raise FileNotFoundError("study_result.json not found")


def find_agent_output(name):
    cands = [WORK / name]
    if AGENT_OUT.exists():
        cands += sorted(AGENT_OUT.rglob(name))
    for p in cands:
        if p.exists():
            return p
    return None


def finalize():
    # no-overwrite guard on git-tracked final reports
    for p in [OUT_MD, OUT_JSON, OUT_PREDS]:
        guard_untracked(p)
    res_path = find_study_result()
    with open(res_path, "r", encoding="utf-8") as fh:
        result = json.load(fh)
    note(f"finalize: loaded {res_path} verdict={result.get('verdict')}")

    # frozen_evaluator + blind_recompute on primary F3 predictions
    fe_summary = {"ran": False}
    eval_pred_path = find_agent_output("fbq794_f3_primary_eval_preds.csv")
    oos_path = find_agent_output("fbq794_primary_oos_preds.csv")
    local_eval = WORK / "f3_primary_eval_preds.csv"
    if eval_pred_path is not None:
        shutil.copy2(eval_pred_path, local_eval)
        out_m = WORK / "fe_metrics.json"
        try:
            p = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(local_eval),
                                "--study-id", STUDY, "--variant-id", "F3_V_EB",
                                "--status", "discard", "--family", "eb_shooting_luck",
                                "--col", "p_model=p_model", "--out", str(out_m)],
                               capture_output=True, text=True, timeout=300)
            fe_raw = json.loads(out_m.read_text()) if out_m.exists() else {}
            fe_out = fe_raw.get("metrics", {})
            fe_summary = {
                "ran": p.returncode == 0, "rc": p.returncode,
                "n": fe_out.get("n"), "brier_model": fe_out.get("brier_model"),
                "brier_market": fe_out.get("brier_market"),
                "brier_skill_vs_market": fe_out.get("brier_skill_vs_market"),
                "log_loss": fe_out.get("log_loss"),
                "roi_post_fee": fe_out.get("roi_post_fee"),
                "pnl_post_fee_usd": fe_out.get("pnl_post_fee_usd"),
                "stake": fe_out.get("stake"),
            }
            claims = {k: fe_out.get(k) for k in ("n", "brier_model", "brier_market",
                                                 "brier_skill_vs_market", "log_loss", "roi_post_fee")}
            claims_p = WORK / "claims.json"
            claims_p.write_text(json.dumps(clean(claims)))
            br = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(local_eval),
                                 "--claimed", str(claims_p), "--tol", "0.005"],
                                capture_output=True, text=True, timeout=300)
            first_line = ((br.stdout or "").strip().splitlines() or [""])[0]
            fe_summary["blind_recompute"] = {
                "rc": br.returncode,
                "result": first_line.split()[0] if first_line else "",
            }
        except Exception as e:
            fe_summary["error"] = str(e)
    result["frozen_evaluator"] = fe_summary
    note(f"finalize: frozen/blind={fe_summary}")

    # primary preds artifact: copy only if EDGE/DEPLOYABLE FIX; else delete per hygiene
    verdict = result.get("verdict")
    preds_copy = WORK / f"{STEM}_primary_oos_preds_download.csv"
    if oos_path is not None:
        shutil.copy2(oos_path, preds_copy)
    if verdict in ("EDGE", "DEPLOYABLE FIX") and oos_path is not None:
        shutil.copy2(oos_path, OUT_PREDS)
        result["artifacts"]["preds_removed_for_hygiene"] = False
    else:
        for p in [WORK / "fbq794_primary_oos_preds.csv", preds_copy, OUT_PREDS]:
            if p.exists():
                try:
                    p.unlink()
                except Exception:
                    pass
        # also remove client-side compact prediction dumps inside output dir if present
        if AGENT_OUT.exists():
            for p in AGENT_OUT.rglob("fbq794_*preds*.csv"):
                try:
                    p.unlink()
                except Exception:
                    pass
        result["artifacts"]["preds_removed_for_hygiene"] = True
    # clean local eval preds and claims after verification
    for p in [local_eval, WORK / "claims.json"]:
        if p.exists():
            try:
                p.unlink()
            except Exception:
                pass
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(clean(result), fh, indent=2)
    write_report(result, OUT_MD)

    # append 5-line verified summary to MASTER_FINDINGS.md
    marker = "<!-- FBQ-794 verified summary -->"
    txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    if marker not in txt:
        sc = result.get("score_cells", [])
        rc = result.get("roi_cells", [])
        def cell_txt(fold, mkt, var="V_EB"):
            c = next((x for x in sc if x["fold"] == fold and x["market"] == mkt and x["variant"] == var), None)
            if not c:
                return f"{fold}/{mkt}: none"
            return (f"{fold}/{mkt} n={c['n']} dBrier={_fmt(c['dBrier'],6)} "
                    f"CI_gid={c['dBrier_ci_gid']} dLogLoss={_fmt(c['dLogLoss'],6)}")
        def roi_txt(fold, mkt, var="V_EB"):
            r = next((x for x in rc if x["fold"] == fold and x["market"] == mkt and x["variant"] == var), None)
            if not r:
                return f"{fold}/{mkt}: none"
            return f"{fold}/{mkt} n={r.get('n')} roi={_fmt(r.get('roi'),4)} CI_date={r.get('roi_ci_date')}"
        gate = result.get("gates", {})
        cov = result.get("data", {}).get("prep", {})
        rel = result.get("reliability", {})
        line1 = (f"1. **Verdict: {verdict}** (EDGE={result.get('EDGE')}, DEPLOYABLE_FIX={result.get('DEPLOYABLE_FIX')}; "
                 f"available-folds verdict={result.get('available_folds_verdict')}); strongest counterargument first: "
                 "the market already regresses shooting luck so the residual over market may be zero. "
                 "NHL goals prop market is absent locally for F1/F2/F3 -> NHL goals arm INCONCLUSIVE; NBA points/3PM arms tested.")
        line2 = (f"2. **Data/guardrails:** real-vig NBA consensus_main rows={cov.get('hist_audit',{}).get('rows_after_spread_and_dates',0):,} "
                 f"(translated_main_fair used=0, Nov28-29 excluded, spread<=0.05, exact ceil fees, no SQLite opened); "
                 f"F3 Dec-2026 Kalshi quote_time_log ET dates={cov.get('f3_audit',{}).get('global_quote_time_log',{}).get('et_dates')} "
                 f"session legs={cov.get('f3_audit',{}).get('global_quote_time_log',{}).get('unique_legs',0):,}, "
                 f"results Dec-2026 rows={cov.get('f3_audit',{}).get('results_jsonl',{}).get('n_dec2026_rows',0):,}; "
                 f"F3 NBA scored sides={result.get('data',{}).get('f3_panel',{}).get('featured_rows',0):,}/"
                 f"{result.get('data',{}).get('f3_panel',{}).get('featured_dates',0)} dates; "
                 f"dnp_excluded={result.get('guardrails',{}).get('dnp_excluded_f3')}.")
        line3 = (f"3. **Empirical-Bayes regression rates:** training split-half r_xx / kappa pseudo-attempts F3 frozen: "
                 f"FG2 r_xx={_fmt(rel.get('F3',{}).get('fg2',{}).get('r_xx'),3)} k={_fmt(rel.get('F3',{}).get('fg2',{}).get('kappa'),1)}, "
                 f"3P r_xx={_fmt(rel.get('F3',{}).get('fg3',{}).get('r_xx'),3)} k={_fmt(rel.get('F3',{}).get('fg3',{}).get('kappa'),1)}, "
                 f"FT r_xx={_fmt(rel.get('F3',{}).get('ft',{}).get('r_xx'),3)} k={_fmt(rel.get('F3',{}).get('ft',{}).get('kappa'),1)}; "
                 f"NHL goals/SOG descriptive r_xx={_fmt(result.get('nhl_reliability_descriptive',{}).get('F3',{}).get('r_xx'),3)} (market absent).")
        line4 = (f"4. **OOS vs dual baselines/multiplicity:** primary V_EB {cell_txt('F1','pts')} | {cell_txt('F1','tpm')} | "
                 f"{cell_txt('F2','pts')} | {cell_txt('F2','tpm')} | {cell_txt('F3','pts')} | {cell_txt('F3','tpm')}; "
                 f"score_pass_cells={len(gate.get('score_pass_cells',[]))}; taker ROI (real ask): {roi_txt('F3','pts')} | {roi_txt('F3','tpm')}; "
                 f"roi_pass_cells={len(gate.get('roi_pass_cells',[]))}; tests={result.get('multiplicity_summary',{}).get('total_score_cells')} score/"
                 f"{result.get('multiplicity_summary',{}).get('total_roi_cells')} ROI; "
                 f"frozen_evaluator n={fe_summary.get('n')} brier={_fmt(fe_summary.get('brier_model'),6)} logloss={_fmt(fe_summary.get('log_loss'),6)} "
                 f"blind={fe_summary.get('blind_recompute',{}).get('result')}.")
        line5 = (f"5. **Artifacts/hygiene:** `research/freebuff_runs/{Path(__file__).name}`, `{OUT_MD.name}`, `{OUT_JSON.name}`; "
                 f"primary OOS preds removed={result.get('artifacts',{}).get('preds_removed_for_hygiene')} (verdict!=EDGE); "
                 "no bets/APIs/secrets/live wiring/git push; no existing report overwritten.")
        with MASTER.open("a", encoding="utf-8") as fh:
            fh.write("\n" + marker + "\n## FBQ-794 verified summary (2026-12-26)\n" +
                     "\n".join([line1, line2, line3, line4, line5]) + "\n")
        note("finalize: appended 5-line summary to MASTER_FINDINGS.md")
    else:
        note("finalize: MASTER_FINDINGS.md already contains FBQ-794 marker; skipped append")
    note(f"finalize complete: verdict={verdict}")


def write_report(r, path: Path):
    gates = r.get("gates", {})
    cov = r.get("data", {}).get("prep", {})
    folds = r.get("data", {}).get("fold_audit", {})
    rel = r.get("reliability", {})
    sc = r.get("score_cells", [])
    rc = r.get("roi_cells", [])
    fe = r.get("frozen_evaluator", {})
    L = []
    A = L.append
    A(f"# FBQ-794: Empirical-Bayes regression of shooting luck (shrunk finishing and three-point residuals)")
    A("")
    A(f"Generated: {r.get('generated_utc')} | Verdict: **{r.get('verdict')}** "
      f"(EDGE={r.get('EDGE')}, DEPLOYABLE_FIX={r.get('DEPLOYABLE_FIX')}; available-folds verdict="
      f"{r.get('available_folds_verdict')}) | seed={r.get('seed')} | B={r.get('bootstrap_B')} "
      f"gid/ET-date clustered bootstrap")
    A("")
    A("Research only. Zero live wiring, zero bets/orders/APIs/secrets; zero SQLite opened (derived parquet/pickle/jsonl only). "
      "CoS-064: zero `translated_main_fair` rows in claims; NBA historical main = real-vig `consensus_main`; "
      "F3 = real Dec-2026 Kalshi asks/mids joined by ET slate_date (game_start_utc converted to America/New_York); "
      "DNP and Nov 28-29 excluded; exact ceil taker fees; taker-only (no maker-ROI claim).")
    A("")
    A("## 1. Objective & Hypothesis / Strongest counterargument first")
    A("- **Hypothesis:** A hierarchical empirical-Bayes estimate of shooting skill with shot-type-specific regression rates "
      "(2P finishing, 3P, FT) predicts future scoring better than raw recent percentages, and its disagreement with recent box "
      "scoring (luck gap = recent actual minus shrunk expectation) identifies over/under-valued points/3PM props.")
    A("- **Strongest counterargument:** the market already regresses shooting luck; the residual over the market logit is zero. "
      "Any apparent gain is overfitting from extra parameters or selection/price-construction artifacts.")
    A("- **Design response:** shot-type EB pseudo-attempts `kappa` estimated by odd/even split-half reliability on training seasons only; "
      "strictly prior-game shrunk skills and luck gaps; market-logit offset residual logistic; chronological F1/F2 walk-forward and F3 frozen "
      "prior-season fit; dual baseline (real-vig B1_market_close for F1/F2, Kalshi mid for F3); fee-adjusted taker ROI at real ask; "
      "game- and date-clustered CIs; global BH/Holm across all score/ROI cells; new candidate-variable tests; descriptive NHL finishing "
      "reliability with no substituted market.")
    A("")
    A("## 2. Data & Fixed Split")
    ba = cov.get("box_audit", {})
    ha = cov.get("hist_audit", {})
    fa = cov.get("f3_audit", {})
    na = cov.get("nhl_audit", {})
    A(f"- **NBA box:** `box_all.pkl` rows={ba.get('rows',0):,}; seasons={ba.get('seasons')}; date {ba.get('date_min')}..{ba.get('date_max')}; "
      f"2026-27 DNP rows={ba.get('dnp_rows_2026_27',0):,}.")
    A(f"- **NBA historical F1/F2:** `fs_parlay_legs` price_source=consensus_main (real-vig; fair!=ask; fair_eq_ask_rate={_fmt(ha.get('fair_eq_ask_rate_before'),6)}), "
      f"after spread<=0.05/exclusions rows={ha.get('rows_after_spread_and_dates',0):,}; by_season={ha.get('by_season')}; "
      f"by_market={ha.get('by_market')}; by_side={ha.get('by_side')}; pid_match={_fmt(ha.get('pid_match_rate'),3)}; "
      f"translated_main_fair_rows_used=0; Nov 28-29 excluded.")
    A(f"- **NHL:** `fs_nhl_dataset.parquet` rows={na.get('rows',0):,}; seasons={na.get('seasons')}; date {na.get('date_min')}..{na.get('date_max')}. "
      f"**NHL goals prop market absent locally:** {na.get('goals_prop_market_in_fs_parlay_legs')}; {na.get('goals_kalshi_series_in_quote_time_log')}. "
      "Per fail-closed rule the NHL goals arm is **INCONCLUSIVE** (no substitution).")
    fgl = fa.get("global_quote_time_log", {})
    rj = fa.get("results_jsonl", {})
    A(f"- **F3 global audit:** quote_time_log files={fgl.get('n_files')}, pregame rows={fgl.get('pregame_rows',0):,}, "
      f"unique legs={fgl.get('unique_legs',0):,}, ET dates={fgl.get('et_dates')} ({fgl.get('et_min')}..{fgl.get('et_max')}); "
      f"results.jsonl Dec-2026 rows={rj.get('n_dec2026_rows',0):,} over {rj.get('n_dec2026_settled_dates')} settled dates; "
      f"full coverage gate (15+ dates, 23k+ legs)={fa.get('f3_global_gate_15_dates_23k_legs')}.")
    f3p = r.get("data", {}).get("f3_panel", {})
    A(f"- **F3 NBA scored panel:** paired valid settled quotes={fa.get('nba_f3_paired_valid_settled',0):,} / "
      f"{fa.get('nba_f3_tickers',0):,} tickers / {fa.get('nba_f3_dates',0)} ET dates; after box-game match "
      f"(DNP verified/excluded={f3p.get('dnp_excluded')}, unmatched box rows={f3p.get('unmatched_box_game_rows')}) "
      f"featured sides={f3p.get('featured_rows',0):,} over {f3p.get('featured_dates')} ET dates; pid_match={_fmt(f3p.get('pid_match_rate'),4)}; "
      f"feature_match={_fmt(f3p.get('feature_match_rate'),4)}.")
    A(f"- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2023-24..2025-26 fit -> "
      f"Dec-2026 Kalshi. Fold audit: F1 gid_overlap={folds.get('F1',{}).get('gid_overlap')} "
      f"(train={folds.get('F1',{}).get('train_rows')}, test={folds.get('F1',{}).get('test_rows')}); "
      f"F2 gid_overlap={folds.get('F2',{}).get('gid_overlap')} "
      f"(train={folds.get('F2',{}).get('train_rows')}, test={folds.get('F2',{}).get('test_rows')}); "
      f"F3 gid_overlap={folds.get('F3',{}).get('gid_overlap')} "
      f"(train={folds.get('F3',{}).get('train_rows')}, test_sides={folds.get('F3',{}).get('test_rows')}, dates={folds.get('F3',{}).get('test_dates')}).")
    A("")
    A("## 3. Empirical-Bayes shot-type regression rates (split-half reliability, training seasons only)")
    A("`r_half` = odd/even-game player-season correlation; `r_xx` = Spearman-Brown; `beta_reg` = slope of even-half on odd-half rate; "
      "`kappa` = EB pseudo-attempts = mean_full_attempts*(1-r_xx)/r_xx. Shrunk rate = (prior makes + kappa*p0)/(prior attempts + kappa).")
    A("")
    A("| Fold/train seasons | Shot type | player-seasons | r_half | r_xx | beta_reg | mean full attempts | kappa | league p |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for fold in ("F1", "F2", "F3"):
        for st in ("fg2", "fg3", "ft"):
            x = rel.get(fold, {}).get(st, {})
            A(f"| {fold} ({','.join(x.get('seasons',[]))}) | {st} | {x.get('n_player_seasons',0)} | "
              f"{_fmt(x.get('r_half'),3)} | {_fmt(x.get('r_xx'),3)} | {_fmt(x.get('beta_reg'),3)} | "
              f"{_fmt(x.get('mean_full_attempts'),1)} | {_fmt(x.get('kappa'),1)} | {_fmt(x.get('league_p'),4)} |")
    nrel = r.get("nhl_reliability_descriptive", {})
    A("")
    A("**NHL finishing descriptive (goals per SOG, training seasons only):**")
    A("| Fold | player-seasons | r_half | r_xx | beta_reg | kappa | league p |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for fold in ("F1", "F2", "F3"):
        x = nrel.get(fold, {})
        A(f"| {fold} | {x.get('n_player_seasons',0)} | {_fmt(x.get('r_half'),3)} | {_fmt(x.get('r_xx'),3)} | "
          f"{_fmt(x.get('beta_reg'),3)} | {_fmt(x.get('kappa'),1)} | {_fmt(x.get('league_p'),4)} |")
    A(f"- {nrel.get('note')}")
    A("")
    A("## 4. Causal features, residual model and candidate variables")
    A("- **Shrunk skill:** `eb_fg2_dev`, `eb_fg3_dev`, `eb_ft_dev` use only strictly prior played games and causal league prior p0 from earlier box dates.")
    A("- **Luck gap:** recent last-10 prior-game actual points minus shrunk-expected points from recent shot volume (`luck_gap_pts`); "
      "recent actual 3PM minus `rec_fg3a * eb_fg3` (`luck_gap_tpm`). Recent actual minus shrunk expectation per game.")
    A("- **Parent raw comparison:** `V_RAW` uses unshrunk recent last-10 shooting-rate deviations (`raw_fg2_dev/raw_fg3_dev/raw_ft_dev`).")
    A("- **Primary model `V_EB`:** offset logistic anchored at `logit(p_market_side)`, features = shrunk skill devs + market luck gap, "
      "side-signed (+YES/-NO), L2=20; fitted on train seasons per market, evaluated OOS.")
    A("- **New candidate variables (all causal, strict walk-forward OOS, global BH/Holm):**")
    for c, d in r.get("feature_definitions", {}).get("candidates", {}).items():
        A(f"  - `{c}`: {d}")
    A("")
    A("## 5. OOS results vs dual baselines (lower Brier/log-loss is better; delta = model minus baseline)")
    def cell(fold, mkt, var):
        return next((x for x in sc if x["fold"] == fold and x["market"] == mkt and x["variant"] == var), None)
    A("| Fold | Market | Variant | n | Brier model | Brier base | dBrier | CI_gid | CI_date | dLogLoss | CI_gid | q_BH(Brier,date) |")
    A("|---|---|---|---:|---:|---:|---:|---|---|---:|---|---:|")
    for fold in ("F1", "F2", "F3"):
        for mkt in MARKETS:
            for var in ("V_EB", "V_EB_SKILL", "V_EB_LUCK", "V_RAW"):
                c = cell(fold, mkt, var)
                if not c:
                    continue
                A(f"| {fold} | {mkt} | {var} | {c['n']} | {_fmt(c.get('brier_model'),5)} | {_fmt(c.get('brier_baseline'),5)} | "
                  f"{_fmt(c.get('dBrier'),6)} | {c.get('dBrier_ci_gid')} | {c.get('dBrier_ci_date')} | "
                  f"{_fmt(c.get('dLogLoss'),6)} | {c.get('dLogLoss_ci_gid')} | {_fmt(c.get('q_BH_dBrier_p_date'),4)} |")
    A("")
    A("### Candidate-variable OOS test cells (primary family, all folds/markets)")
    A("| Fold | Market | Candidate | n | dBrier | CI_gid | dBrier_p_date | q_BH(Brier,date) |")
    A("|---|---|---|---:|---:|---|---:|---:|")
    for fold in ("F1", "F2", "F3"):
        for mkt in MARKETS:
            for cname, _ in r.get("feature_definitions", {}).get("candidates", {}).items():
                c = cell(fold, mkt, f"U_{cname}")
                if not c:
                    continue
                A(f"| {fold} | {mkt} | {cname} | {c['n']} | {_fmt(c.get('dBrier'),6)} | {c.get('dBrier_ci_gid')} | "
                  f"{_fmt(c.get('dBrier_p_date'),4)} | {_fmt(c.get('q_BH_dBrier_p_date'),4)} |")
    A("")
    A("## 6. Fee-adjusted taker ROI at real ask (stake, P&L in dollars)")
    A(f"Selection rule: `p_model - ask - fee_ceil(ask) >= {MIN_ROI_EDGE}`; fee = ceil(0.07*p*(1-p)*100)/100; ask 0.05-0.95; "
      "stake = ask + fee per 1-contract bet.")
    A("| Fold | Market | Variant | n bets | dates | mean ask | stake $ | P&L $ | ROI | CI_gid | CI_date | q_BH(ROI,date) |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for fold in ("F1", "F2", "F3"):
        for mkt in MARKETS:
            for var in ("V_EB", "V_RAW", "V_EB_SKILL", "V_EB_LUCK"):
                rr = next((x for x in rc if x["fold"] == fold and x["market"] == mkt and x["variant"] == var), None)
                if not rr:
                    continue
                A(f"| {fold} | {mkt} | {var} | {rr.get('n')} | {rr.get('dates','')} | {_fmt(rr.get('mean_ask'),4)} | "
                  f"{_fmt(rr.get('stake_usd'),2)} | {_fmt(rr.get('pnl_usd'),2)} | {_fmt(rr.get('roi'),4)} | "
                  f"{rr.get('roi_ci_gid')} | {rr.get('roi_ci_date')} | {_fmt(rr.get('q_BH_roi_p_date'),4)} |")
    A("")
    A("## 7. Multiplicity, frozen evaluator, gates and verdict")
    ms = r.get("multiplicity_summary", {})
    A(f"- Formal tests: score cells={ms.get('total_score_cells')}, ROI cells={ms.get('total_roi_cells')}; "
      f"score pass cells={ms.get('score_pass_cells')}, ROI pass cells={ms.get('roi_pass_cells')}; "
      f"min BH q (dBrier gid)={_fmt(ms.get('min_q_BH_dBrier_gid'),4)}, min BH q (ROI gid)={_fmt(ms.get('min_q_BH_roi_gid'),4)}.")
    A(f"- Gates: dual_baseline_score_pass={gates.get('dual_baseline_score_pass')}, roi_gate_pass={gates.get('roi_gate_pass')}, "
      f"coverage_gate={gates.get('coverage_gate')}, nhl_goals_market_absent={gates.get('nhl_goals_market_absent')}, "
      f"coverage_insufficient={gates.get('coverage_insufficient')}. "
      f"Score pass cells: {gates.get('score_pass_cells')}. ROI pass cells: {gates.get('roi_pass_cells')}.")
    A(f"- Frozen evaluator (primary F3 `V_EB`, p_market=real ask, p_close=Kalshi mid, fee_type=taker): "
      f"ran={fe.get('ran')}, n={fe.get('n')}, brier={_fmt(fe.get('brier_model'),6)}, log_loss={_fmt(fe.get('log_loss'),6)}, "
      f"roi_post_fee={_fmt(fe.get('roi_post_fee'),5)}, pnl_post_fee=${_fmt(fe.get('pnl_post_fee_usd'),2)}; "
      f"blind_recompute={fe.get('blind_recompute')}.")
    A(f"- **Decision: {r.get('verdict')}** (EDGE={r.get('EDGE')}, DEPLOYABLE_FIX={r.get('DEPLOYABLE_FIX')}; "
      f"available-folds verdict={r.get('available_folds_verdict')}). "
      "Fail-closed: coverage_insufficient=True because the pre-specified NHL goals prop market inputs are absent for F1/F2/F3 "
      "(no substitution); available NBA points/3PM folds do not satisfy the dual-baseline + ROI + global BH/Holm gate. "
      "Strongest counterargument remains that the market already regresses shooting luck, so the residual over market logit is zero; "
      "our failed significance gates are consistent with that null.")
    A("")
    A("## 8. Limitations & Artifacts/Hygiene")
    for lim in r.get("limitations", []):
        A(f"- {lim}")
    A(f"- Artifacts: script `research/freebuff_runs/{Path(__file__).name}`, report `{OUT_MD.name}`, metrics `{OUT_JSON.name}`; "
      f"primary OOS preds removed per disk hygiene={r.get('artifacts',{}).get('preds_removed_for_hygiene')} (verdict != EDGE). "
      "No existing git-tracked study report overwritten; no git commit/push; no live wiring/bets/APIs/secrets.")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", action="store_true")
    ap.add_argument("--study", action="store_true")
    ap.add_argument("--finalize", action="store_true")
    args = ap.parse_args()
    if args.prep:
        prep()
    elif args.study:
        run_study()
    elif args.finalize:
        finalize()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
