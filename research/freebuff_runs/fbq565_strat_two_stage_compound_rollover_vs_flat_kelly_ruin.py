#!/usr/bin/env python3
"""FBQ-565: Compounding Architecture: 2-Stage & 3-Stage Asymmetric Rollover
(Profit-Skim Ratchet) vs Fractional-Kelly Under Exact Kalshi Ceil Fees.

Research only. Read-only derived inputs (parquet/csv/json/jsonl/pkl), zero SQLite
opened, zero live wiring, zero bets/APIs/secrets. Local Python + NumPy + DuckDB
compute; compact printed/JSON/Markdown summaries only.

CoS-064 guardrails:
  (1) zero translated_main_fair (fair == ask) rows used; real-vig consensus_main
      historical close probabilities (fs_nba_base nv_over / fs_nhl & fs_nfl
      contracts_features market_p) and real Kalshi asks only.
  (2) ET slate_date from UTC timestamps (America/New_York), Nov 28-29 excluded,
      full 15+ ET-date / 23k+ leg Dec-2026 F3 quote_time_log + results.jsonl gate.
  (3) maker ROI uses maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
      with strict min ask <= L fill rule and maker adverse selection priced.

Expanding WF: F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26),
F3 Dec-2026 real Kalshi asks expanding date-by-date WF across 15+ ET dates;
NFL full multi-season chronological expanding WF 2020/2021-2025 (descriptive).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

T0 = time.time()
STUDY = "FBQ-565"
ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
SMOKE = "--smoke" in sys.argv
STEM = "fbq565_strat_two_stage_compound_rollover_vs_flat_kelly_ruin"
if SMOKE:
    STEM = STEM + "_smoke"
SCRIPT = os.path.join(HERE, "fbq565_strat_two_stage_compound_rollover_vs_flat_kelly_ruin.py")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
MASTER_MD = os.path.join(HERE, "MASTER_FINDINGS.md")
QTL_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")
VERIFY = os.path.join(HERE, "verify_study_evidence.py")
FBQ137_CSV = os.path.join(HERE, "fbq137_book_time_to_tip_calibration_consensus_export.csv")
FS_NBA = os.path.join(HERE, "fs_nba_base.parquet")
FS_NHL = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
FS_NFL = os.path.join(HERE, "fs_nfl_contracts_features.parquet")
FS_NFL_DS = os.path.join(HERE, "fs_nfl_dataset.parquet")
FS_NHL_DS = os.path.join(HERE, "fs_nhl_dataset.parquet")
FS_PARLAY_LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
PPA_FEAT = os.path.join(HERE, "ppa001_cache", "ppa001_features.parquet")
NFL_PBP_DIR = os.path.join(ROOT, "research", "nfl_specialist", "ns9_cos028", "raw")
TMP_PREDS = os.path.join(HERE, "_fbq565_tmp_preds.csv")
TMP_EVAL = os.path.join(HERE, "_fbq565_tmp_eval.json")
TMP_CLAIM = os.path.join(HERE, "_fbq565_tmp_claim.json")

ET = ZoneInfo("America/New_York")
SEED = 565
B = 40 if SMOKE else 2000
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_ET_DATES = 15
MIN_LEGS = 23000
BAD_MMDD = ("11-28", "11-29")
MIN_FORMAL_N = 20

TARGET_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME",
                 "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS"]
NBA_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
NCAAB_SERIES = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME"]
NHL_SERIES = ["KXNHLPTS"]

HIST_GROUPS = ["ALL", "NBA", "NHL", "NFL"]
HIST_ARMS = ["ALL", "BAND_35_65", "BAND_80_89"]
HIST_MODELS = ["M_CLOSE", "M_CORE", "M_T2735U", "M_T2735U_GBDT"]
BASE_COMMON = ["logit_pmkt", "f_lock", "f_shock", "f_usage", "f_prior_sd",
               "f_steam", "f_move", "f_span", "has_steam"]
PBP_CAND = ["f_pbp_rim10", "f_pbp_c310", "f_pbp_pps10", "f_pbp_ast10", "f_pbp_od10",
            "f_pbp_goals10", "f_pbp_sog10", "f_pbp_icf10", "f_pbp_iff10",
            "f_pbp_ppshare10", "f_pbp_cf10",
            "f_pbp_passrate5", "f_pbp_rztd5", "f_pbp_glrush5", "f_pbp_4thgo5",
            "f_pbp_epa5", "f_pbp_opp_epa5"]
HIST_INTER = ["logit_x_shock", "logit_x_usage", "usage_x_pps", "logit_x_steam",
              "logit_x_c310", "logit_x_icf", "logit_x_passrate"]
HIST_FEATS = {
    "M_CLOSE": ["logit_pmkt"],
    "M_CORE": BASE_COMMON,
    "M_T2735U": BASE_COMMON + PBP_CAND + HIST_INTER,
    "M_T2735U_GBDT": BASE_COMMON + PBP_CAND + HIST_INTER,
}
FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]

F3_GROUPS = ["ALL", "NBA", "NCAAB", "NHL"]
F3_ARMS = ["ALL", "BAND_35_65", "BAND_80_89", "MODEL_EDGE_3", "MODEL_EDGE_5",
           "MODEL_EDGE_8", "REGIME_2_6", "CAL_REGIME_2_6",
           "BAND_35_65_EDGE3", "BAND_80_89_EDGE3"]
F3_FEATS = ["logit_mid", "logit_ask", "logit_model", "edge_model", "spread",
            "mtt", "log_vol", "log_oi", "line_f", "side_yes", "inj_flag", "has_model"]

SIM_BANDS = [("35-65", 0.35, 0.65), ("80-89", 0.80, 0.89)]
SIM_B = 40 if SMOKE else 2000
MAX_SIM_LEGS = 60 if SMOKE else 400
MECH_DATES = 6 if SMOKE else 24
MECH_LPD = 3 if SMOKE else 8
STRATS = [
    ("FLAT_KELLY_25", ("FLAT", 0.25)),
    ("FLAT_KELLY_50", ("FLAT", 0.50)),
    ("ROLL2_SKIM25", ("ROLL", 2, 0.25, 0.25)),
    ("ROLL2_SKIM35", ("ROLL", 2, 0.35, 0.25)),
    ("ROLL2_SKIM50", ("ROLL", 2, 0.50, 0.25)),
    ("ROLL3_SKIM25", ("ROLL", 3, 0.25, 0.25)),
    ("ROLL3_SKIM35", ("ROLL", 3, 0.35, 0.25)),
    ("ROLL3_SKIM50", ("ROLL", 3, 0.50, 0.25)),
]


def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def safe(x, nd=6):
    try:
        v = float(x)
    except Exception:
        return None
    if not math.isfinite(v):
        return None
    return round(v, nd)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, np.ndarray):
        return [sanitize(v) for v in o.tolist()]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return safe(o, 8)
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if o is pd.NA:
        return None
    return o


def fmt(x, nd=4):
    v = safe(x, nd)
    return "n/a" if v is None else f"{v:.{nd}f}"


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def logit(p, eps=1e-4):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def norm_name(s):
    s = str(s).lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def to_et_date(series):
    ts = pd.to_datetime(series, utc=True, errors="coerce")
    return ts.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def taker_fee(price, rate=FEE_TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(price):
    return taker_fee(price, FEE_MAKER)


# ---------------------------------------------------------------------------
# clustered bootstrap + multiplicity
# ---------------------------------------------------------------------------
def _ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _p_two(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return 1.0
    lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))


def boot_mean(vals, cl, B=B, seed=SEED):
    v = np.asarray(vals, dtype=float)
    c = np.asarray(cl, dtype=object)
    ok = np.isfinite(v)
    v, c = v[ok], c[ok]
    if len(v) == 0:
        return dict(mean=None, ci95=[None, None], p=1.0, n=0, n_clusters=0)
    codes, uniq = pd.factorize(c.astype(str))
    C = len(uniq)
    if C < 2:
        return dict(mean=float(v.mean()), ci95=[None, None], p=1.0,
                    n=int(len(v)), n_clusters=int(C))
    sums = np.bincount(codes, weights=v, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    step = max(1, min(B, int(4_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        draws[s:s + m] = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return dict(mean=float(v.mean()), ci95=_ci(draws), p=_p_two(draws),
                n=int(len(v)), n_clusters=int(C))


def boot_ratio(profit, cost, cl, B=B, seed=SEED):
    p = np.asarray(profit, dtype=float)
    c = np.asarray(cost, dtype=float)
    cla = np.asarray(cl, dtype=object)
    ok = np.isfinite(p) & np.isfinite(c) & (c > 0)
    p, c, cla = p[ok], c[ok], cla[ok]
    if len(p) == 0 or c.sum() <= 0:
        return dict(roi=None, ci95=[None, None], p_le0=1.0, n=0, n_clusters=0)
    codes, uniq = pd.factorize(cla.astype(str))
    C = len(uniq)
    if C < 2:
        return dict(roi=float(p.sum() / c.sum()), ci95=[None, None], p_le0=1.0,
                    n=int(len(p)), n_clusters=int(C))
    sp = np.bincount(codes, weights=p, minlength=C)
    sc = np.bincount(codes, weights=c, minlength=C)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    step = max(1, min(B, int(4_000_000 / max(C, 1))))
    for s in range(0, B, step):
        m = min(step, B - s)
        idx = rng.integers(0, C, size=(m, C))
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            draws[s:s + m] = np.where(cb > 0, pb / cb, np.nan)
    d = draws[np.isfinite(draws)]
    p_le0 = float((np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)) if len(d) else 1.0
    return dict(roi=float(p.sum() / c.sum()), ci95=_ci(draws), p_le0=p_le0,
                n=int(len(p)), n_clusters=int(C))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    out = np.ones(n)
    if n == 0:
        return out
    order = np.argsort(p)
    ranked = p[order]
    q = ranked * n / (np.arange(n) + 1.0)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out[order] = np.clip(q, 0.0, 1.0)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    out = np.ones(n)
    if n == 0:
        return out
    order = np.argsort(p)
    ranked = p[order] * (n - np.arange(n))
    ranked = np.minimum.accumulate(np.maximum(ranked, 0.0))
    out[order] = np.clip(ranked, 0.0, 1.0)
    return out


TESTS = []


def add_formal(tid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date, n,
               n_clusters, extra=None):
    TESTS.append({
        "id": tid, "family": family, "fold": fold, "metric": metric,
        "est": safe(est, 8),
        "ci_gid": [safe(ci_gid[0], 8), safe(ci_gid[1], 8)],
        "ci_date": [safe(ci_date[0], 8), safe(ci_date[1], 8)],
        "p_gid": safe(p_gid, 8), "p_date": safe(p_date, 8),
        "n": int(n), "n_clusters": int(n_clusters), "extra": extra or {},
    })


def apply_multiplicity():
    if not TESTS:
        return
    pg = np.array([t["p_gid"] if t["p_gid"] is not None else 1.0 for t in TESTS], float)
    pdt = np.array([t["p_date"] if t["p_date"] is not None else 1.0 for t in TESTS], float)
    qg, qd = bh_adjust(pg), bh_adjust(pdt)
    hg, hd = holm_adjust(pg), holm_adjust(pdt)
    for i, t in enumerate(TESTS):
        t["q_gid"] = safe(qg[i], 8)
        t["q_date"] = safe(qd[i], 8)
        t["holm_gid"] = safe(hg[i], 8)
        t["holm_date"] = safe(hd[i], 8)


def metric_arrays(y, p_mkt, p_mod, metric):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mkt, float), 1e-6, 1.0 - 1e-6)
    pd_ = np.clip(np.asarray(p_mod, float), 1e-6, 1.0 - 1e-6)
    if metric == "dBrier":
        return (pm - y) ** 2 - (pd_ - y) ** 2
    ll_m = -(y * np.log(pm) + (1.0 - y) * np.log(1.0 - pm))
    ll_d = -(y * np.log(pd_) + (1.0 - y) * np.log(1.0 - pd_))
    return ll_m - ll_d


# ---------------------------------------------------------------------------
# guards / audits
# ---------------------------------------------------------------------------
def guard_no_overwrite():
    out = {"targets": {}, "ok": True}
    for p in (SCRIPT, OUT_JSON, OUT_MD):
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel],
                           cwd=ROOT, capture_output=True, text=True)
        tracked = (r.returncode == 0)
        out["targets"][rel] = {"git_tracked": tracked,
                               "exists": os.path.exists(p)}
        if tracked:
            out["ok"] = False
    return out


def audit_banned_sources():
    out = {"translated_main_fair_used": 0}
    try:
        con = duckdb.connect()
        con.execute("SET threads=2")
        q = con.execute(
            "SELECT price_source, count(*) AS n FROM read_parquet('"
            + FS_PARLAY_LEGS + "') GROUP BY 1").fetchdf()
        out["fs_parlay_legs_price_source_counts"] = {
            str(r["price_source"]): int(r["n"]) for _, r in q.iterrows()}
        out["translated_main_fair_rows_available_banned"] = int(
            out["fs_parlay_legs_price_source_counts"].get("translated_main_fair", 0))
        con.close()
    except Exception as e:
        out["error"] = str(e)
    return out


def load_results_df():
    rows = []
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            v = str(o.get("result", "")).lower()
            y = 1.0 if v == "yes" else (0.0 if v == "no" else np.nan)
            rows.append((t, y, o.get("settled") or o.get("fetched_at")))
    df = pd.DataFrame(rows, columns=["ticker", "y_yes", "ts"])
    df = df.dropna(subset=["ticker"]).drop_duplicates("ticker", keep="last")
    dates = pd.to_datetime(df["ts"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df["res_date_et"] = dates
    return df[["ticker", "y_yes", "res_date_et"]], len(rows), int(df["y_yes"].notna().sum())


def audit_f3_coverage(results_df, res_rows, res_settled):
    con = duckdb.connect()
    con.execute("SET threads=4")
    ph = ",".join("'" + s + "'" for s in TARGET_SERIES)
    q = f"""
    WITH f AS (
      SELECT ticker, series, game_key,
             strftime(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE series IN ({ph}) AND pregame AND ask_valid
        AND side IN ('yes','no')
        AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
        AND no_bid IS NOT NULL AND no_ask IS NOT NULL
        AND yes_bid > 0 AND yes_ask < 1 AND no_bid > 0 AND no_ask < 1
        AND yes_ask > yes_bid AND no_ask > no_bid
        AND (yes_ask - yes_bid) <= 0.050001 AND (no_ask - no_bid) <= 0.050001
        AND game_start_utc IS NOT NULL
    )
    SELECT ticker, series, game_key, slate_date
    FROM f
    WHERE slate_date >= '2026-12-01' AND slate_date < '2027-01-01'
      AND slate_date NOT IN ('2026-11-28', '2026-11-29')
    """
    qdf = con.execute(q).fetchdf()
    con.close()
    tick = qdf.drop_duplicates("ticker")
    tick = tick.merge(results_df[["ticker", "y_yes"]], on="ticker", how="left")
    settled = tick[tick["y_yes"].notna()]
    res_dates = sorted(d for d in results_df["res_date_et"].dropna().unique()
                       if str(d).startswith("2026-12"))
    out = {
        "quote_time_log_valids_tickers": int(tick["ticker"].nunique()),
        "quote_time_log_et_dates": int(tick["slate_date"].nunique()),
        "quote_time_log_date_min": str(tick["slate_date"].min()),
        "quote_time_log_date_max": str(tick["slate_date"].max()),
        "settled_tickers": int(settled["ticker"].nunique()),
        "settled_et_dates": int(settled["slate_date"].nunique()),
        "settled_series_rows": {str(k): int(v) for k, v in
                                settled.groupby("series")["ticker"].nunique().items()},
        "results_rows": int(res_rows),
        "results_settled": int(res_settled),
        "results_dec_et_dates": int(len(res_dates)),
        "min_dates_required": MIN_ET_DATES,
        "min_legs_required": MIN_LEGS,
        "nov28_29_excluded": True,
        "gate_pass": bool(int(settled["slate_date"].nunique()) >= MIN_ET_DATES and
                          int(tick["ticker"].nunique()) >= MIN_LEGS and
                          int(settled["ticker"].nunique()) >= MIN_LEGS),
    }
    log(f"F3 audit: valids={out['quote_time_log_valids_tickers']:,} "
        f"dates={out['quote_time_log_et_dates']} settled={out['settled_tickers']:,} "
        f"settled_dates={out['settled_et_dates']} gate={out['gate_pass']}")
    return out


# ---------------------------------------------------------------------------
# DNP exclusion (box scores, UTC -> ET slate_date)
# ---------------------------------------------------------------------------
def parse_nba_dnp():
    files = sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/box/*.json"))) + \
        sorted(glob.glob(os.path.join(ROOT, "data/raw/nba_box/*.json")))
    dnp = set()
    seen = set()
    for p in files:
        try:
            j = json.load(open(p))
        except Exception:
            continue
        gid = str(j.get("id"))
        if gid in seen:
            continue
        seen.add(gid)
        ts = pd.to_datetime(j.get("date"), utc=True, errors="coerce")
        if pd.isna(ts):
            continue
        d = ts.tz_convert(ET).strftime("%Y-%m-%d")
        for team in j.get("players", []):
            for st in team.get("statistics", []):
                names = st.get("names", [])
                idx = {n: i for i, n in enumerate(names)}
                for a in st.get("athletes", []):
                    nm = a.get("athlete", {}).get("displayName", "")
                    if not nm:
                        continue
                    key = norm_name(nm)
                    stats = a.get("stats") or []
                    dnp_flag = bool(a.get("didNotPlay"))
                    mi = None
                    try:
                        ii = idx.get("MIN", 0)
                        if len(stats) > ii and stats[ii] not in (None, ""):
                            mi = float(str(stats[ii]).split(":")[0])
                    except Exception:
                        mi = None
                    if dnp_flag or mi is None or mi <= 0:
                        dnp.add((key, d))
    return dnp


def parse_nhl_dnp():
    files = sorted(glob.glob(os.path.join(ROOT, "data/raw/nhl_box/*.json")))
    dnp = set()
    for p in files:
        try:
            j = json.load(open(p))
        except Exception:
            continue
        ts = pd.to_datetime(j.get("startTimeUTC") or j.get("gameDate"), utc=True, errors="coerce")
        if pd.isna(ts):
            continue
        d = ts.tz_convert(ET).strftime("%Y-%m-%d")
        pgs = j.get("playerByGameStats", {})
        for side in ("awayTeam", "homeTeam"):
            t = pgs.get(side, {})
            for pos in ("forwards", "defense", "goalies"):
                for pl in t.get(pos, []):
                    nm = (pl.get("name") or {}).get("default", "")
                    if not nm:
                        continue
                    key = norm_name(nm)
                    toi = str(pl.get("toi", "00:00"))
                    try:
                        mins = int(toi.split(":")[0]) + int(toi.split(":")[1]) / 60.0
                    except Exception:
                        mins = 0.0
                    if mins <= 0:
                        dnp.add((key, d))
    return dnp


# ---------------------------------------------------------------------------
# F3 panel: nearest T-45 snapshot + latest pre-tip close quote
# ---------------------------------------------------------------------------
def fetch_f3_panel():
    con = duckdb.connect()
    con.execute("SET threads=4")
    ph = ",".join("'" + s + "'" for s in TARGET_SERIES)
    base = f"""
      SELECT ticker, side, series, game_key AS gid, game_start_utc,
             snapshot_id, snapshot_ts_utc AS ts, minutes_to_tip AS mtt,
             player, line, bid, ask, mid, volume, open_interest, model_p,
             injury_status,
             strftime(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame AND ask_valid AND side IN ('yes','no') AND series IN ({ph})
        AND bid IS NOT NULL AND ask IS NOT NULL AND bid > 0 AND ask > 0 AND ask < 1
        AND (ask - bid) >= 0 AND (ask - bid) <= 0.050001
        AND minutes_to_tip BETWEEN 5 AND 180 AND game_start_utc IS NOT NULL
        AND strftime(timezone('America/New_York',
              CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') >= '2026-12-01'
        AND strftime(timezone('America/New_York',
              CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') < '2027-01-01'
        AND strftime(timezone('America/New_York',
              CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') NOT IN ('2026-11-28','2026-11-29')
    """
    qn = f"""
    WITH b AS ({base}), r AS (
      SELECT *, row_number() OVER (
          PARTITION BY ticker, side
          ORDER BY abs(mtt - 45.0), mtt) AS rn
      FROM b)
    SELECT * EXCLUDE (rn) FROM r WHERE rn = 1
    """
    qc = f"""
    WITH b AS ({base}), r AS (
      SELECT *, row_number() OVER (
          PARTITION BY ticker, side ORDER BY mtt ASC) AS rn
      FROM b)
    SELECT ticker, side, mid AS mid_close, ask AS ask_close, bid AS bid_close,
           mtt AS mtt_close, ts AS ts_close
    FROM r WHERE rn = 1
    """
    near = con.execute(qn).fetchdf()
    close = con.execute(qc).fetchdf().drop_duplicates(["ticker", "side"])
    con.close()
    for c in ["bid", "ask", "mid", "mtt", "line", "volume", "open_interest", "model_p"]:
        near[c] = pd.to_numeric(near[c], errors="coerce")
    for c in ["mid_close", "ask_close", "bid_close", "mtt_close"]:
        close[c] = pd.to_numeric(close[c], errors="coerce")
    near = near[np.isfinite(near["bid"]) & np.isfinite(near["ask"]) &
                np.isfinite(near["mtt"])].copy()
    near["spread"] = near["ask"] - near["bid"]
    near["ts"] = pd.to_datetime(near["ts"], utc=True, errors="coerce")
    near = near.merge(close, on=["ticker", "side"], how="left")
    near["slate_date"] = near["slate_date"].astype(str)
    log(f"F3 T-45 panel rows={len(near):,} tickers={near['ticker'].nunique():,} "
        f"dates={near['slate_date'].nunique()}")
    return near


def build_f3_features(panel, results_df):
    dnp_nba, dnp_nhl = parse_nba_dnp(), parse_nhl_dnp()
    log(f"DNP exclusion sets: nba={len(dnp_nba)} nhl={len(dnp_nhl)}")
    d = panel.merge(results_df[["ticker", "y_yes"]], on="ticker", how="left")
    d["y"] = np.where(d["side"].astype(str) == "yes", d["y_yes"], 1.0 - d["y_yes"])
    d["pk"] = d["player"].map(norm_name)
    is_nba_prop = d["series"].isin(NBA_SERIES)
    is_nhl_prop = d["series"].isin(NHL_SERIES)
    keys = list(zip(d["pk"], d["slate_date"]))
    d["is_dnp"] = ((is_nba_prop & np.asarray([k in dnp_nba for k in keys])) |
                   (is_nhl_prop & np.asarray([k in dnp_nhl for k in keys])))
    d["is_dnp"] = d["is_dnp"].fillna(False)
    dnp_excluded = int(d["is_dnp"].sum())
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["mid"] = pd.to_numeric(d["mid"], errors="coerce")
    d["fee"] = taker_fee(d["ask"].to_numpy(float))
    d["cost"] = d["ask"] + d["fee"]
    mp = pd.to_numeric(d["model_p"], errors="coerce")
    d["model_p_fill"] = mp.fillna(d["mid"])
    d["logit_mid"] = logit(d["mid"])
    d["logit_ask"] = logit(d["ask"])
    d["logit_model"] = logit(d["model_p_fill"])
    d["logit_mid_close"] = logit(d["mid_close"])
    d["edge_model"] = d["model_p_fill"] - d["ask"]
    d["log_vol"] = np.log1p(pd.to_numeric(d["volume"], errors="coerce").fillna(0.0).clip(lower=0))
    d["log_oi"] = np.log1p(pd.to_numeric(d["open_interest"], errors="coerce").fillna(0.0).clip(lower=0))
    d["line_f"] = pd.to_numeric(d["line"], errors="coerce")
    d["side_yes"] = (d["side"].astype(str) == "yes").astype(float)
    inj = d["injury_status"].astype(str).str.lower()
    d["inj_flag"] = ((~inj.isin(["none", "nan", "", "not listed", "not_listed"])) &
                     d["injury_status"].notna()).astype(float)
    d["has_model"] = mp.notna().astype(float)
    d = d[np.isfinite(d["y"]) & np.isfinite(d["ask"]) & (d["ask"] > 0) & (d["ask"] < 1)].copy()
    d = d[~d["is_dnp"]].copy()
    d["ev_model_raw"] = np.where(d["cost"] > 0,
                                 (d["model_p_fill"] - d["cost"]) / d["cost"], np.nan)
    d = d.reset_index(drop=True)
    cov = {
        "panel_rows": int(len(d)),
        "panel_tickers": int(d["ticker"].nunique()),
        "panel_dates": int(d["slate_date"].nunique()),
        "panel_date_min": str(d["slate_date"].min()) if len(d) else None,
        "panel_date_max": str(d["slate_date"].max()) if len(d) else None,
        "dnp_excluded_rows": dnp_excluded,
        "dnp_nba_pairs": int(len(dnp_nba)),
        "dnp_nhl_pairs": int(len(dnp_nhl)),
        "model_p_present_rate": safe(d["has_model"].mean()),
        "date_counts": {str(k): int(v) for k, v in
                        d.groupby("slate_date")["ticker"].nunique().items()},
        "series_rows": {str(k): int(v) for k, v in d.groupby("series").size().items()},
    }
    log(f"F3 panel: rows={cov['panel_rows']:,} dates={cov['panel_dates']} "
        f"dnp_excluded={cov['dnp_excluded_rows']:,}")
    return d, cov


def fit_predict_logit(tr, te, feats):
    med = {}
    for c in feats:
        s = pd.to_numeric(tr[c], errors="coerce") if c in tr.columns else pd.Series(dtype=float)
        m = float(s.median()) if s.notna().any() else 0.0
        med[c] = m
    def _mat(frame):
        cols = []
        for c in feats:
            if c in frame.columns:
                s = pd.to_numeric(frame[c], errors="coerce").fillna(med[c])
            else:
                s = pd.Series(med[c], index=frame.index)
            cols.append(s.to_numpy(float))
        return np.column_stack(cols)
    Xtr = _mat(tr)
    Xte = _mat(te)
    ytr = tr["y"].to_numpy(float)
    if len(np.unique(ytr)) < 2 or len(tr) < 50:
        return None
    sc = StandardScaler()
    Xtr_s = sc.fit_transform(Xtr)
    Xte_s = sc.transform(Xte)
    clf = LogisticRegression(C=0.1, max_iter=2000, solver="lbfgs")
    clf.fit(Xtr_s, ytr.astype(int))
    return np.clip(clf.predict_proba(Xte_s)[:, 1], 1e-6, 1.0 - 1e-6)


def fit_predict_gbdt(tr, te, feats):
    med = {}
    for c in feats:
        s = pd.to_numeric(tr[c], errors="coerce") if c in tr.columns else pd.Series(dtype=float)
        med[c] = float(s.median()) if s.notna().any() else 0.0
    def _mat(frame):
        cols = []
        for c in feats:
            if c in frame.columns:
                s = pd.to_numeric(frame[c], errors="coerce").fillna(med[c])
            else:
                s = pd.Series(med[c], index=frame.index)
            cols.append(s.to_numpy(float))
        return np.column_stack(cols)
    Xtr, Xte = _mat(tr), _mat(te)
    ytr = tr["y"].to_numpy(float)
    if len(np.unique(ytr)) < 2 or len(tr) < 50:
        return None
    clf = HistGradientBoostingClassifier(max_iter=100, max_leaf_nodes=15,
                                         learning_rate=0.06, l2_regularization=1.0,
                                         random_state=SEED)
    clf.fit(Xtr, ytr.astype(int))
    return np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1.0 - 1e-6)


def run_f3_expanding_wf(d, feats):
    dates = sorted(d["slate_date"].dropna().unique())
    out = np.full(len(d), np.nan)
    fits = []
    for i in range(2, len(dates)):
        cur = dates[i]
        tr = d[d["slate_date"] < cur]
        te_mask = (d["slate_date"] == cur).to_numpy()
        if te_mask.sum() < 20 or len(tr) < 100 or tr["y"].nunique() < 2:
            continue
        p = fit_predict_logit(tr, d[te_mask], feats)
        if p is None:
            continue
        out[te_mask] = p
        fits.append({"date": str(cur), "n_train": int(len(tr)), "n_test": int(te_mask.sum())})
    d["p_mod_oos"] = out
    d["logit_pmod"] = logit(np.where(np.isfinite(out), out, 0.5))
    d["ev_cal"] = np.where(d["cost"] > 0,
                           (d["p_mod_oos"] - d["cost"]) / d["cost"], np.nan)
    return d, {"n_fit_dates": len(fits), "fit_dates": fits}


# ---------------------------------------------------------------------------
# historical F1/F2 panel (real-vig consensus close B1_market_close)
# ---------------------------------------------------------------------------
def load_steam137():
    try:
        d = pd.read_csv(FBQ137_CSV, usecols=[
            "sport", "season", "event_id", "pkey", "market", "line_r", "bucket",
            "p", "n_books", "date", "gid", "outcome"])
    except Exception as e:
        log(f"fbq137 load error: {e}")
        return pd.DataFrame(columns=["sport", "season", "event_id", "pkey", "market",
                                     "line_r", "steam137", "has_steam"])
    d = d[d["bucket"].isin(["early", "late"])].copy()
    d["line_r"] = pd.to_numeric(d["line_r"], errors="coerce").round(3)
    d["p"] = pd.to_numeric(d["p"], errors="coerce")
    e = d[d["bucket"] == "early"].drop_duplicates(
        ["sport", "season", "event_id", "pkey", "market", "line_r"], keep="last")
    l = d[d["bucket"] == "late"].drop_duplicates(
        ["sport", "season", "event_id", "pkey", "market", "line_r"], keep="last")
    m = e[["sport", "season", "event_id", "pkey", "market", "line_r", "p"]].rename(
        columns={"p": "p_early137"}).merge(
        l[["sport", "season", "event_id", "pkey", "market", "line_r", "p"]].rename(
            columns={"p": "p_late137"}),
        on=["sport", "season", "event_id", "pkey", "market", "line_r"], how="inner")
    m["steam137"] = m["p_late137"] - m["p_early137"]
    m["has_steam"] = 1.0
    return m[["sport", "season", "event_id", "pkey", "market", "line_r", "steam137", "has_steam"]]


def _rolling_prior(frame, group_col, order_cols, cols, window, prefix):
    d = frame.sort_values(order_cols).reset_index(drop=True)
    for c in cols:
        v = pd.to_numeric(d[c], errors="coerce")
        grp = d[group_col].astype(str)
        d[prefix + c] = v.groupby(grp, sort=False).transform(
            lambda s: s.rolling(window, min_periods=2).mean().shift(1))
    return d


def _load_nba_pbp_prior():
    cols = ["gid", "pid", "date", "pz_rim_share", "pz_c3_share", "pp_pps",
            "pp_ast_shot_share", "od_pps"]
    p = pd.read_parquet(PPA_FEAT, columns=cols)
    p["gid"] = p["gid"].astype(str)
    p["pid"] = p["pid"].astype(str)
    p["date"] = pd.to_datetime(p["date"], errors="coerce")
    p = p.dropna(subset=["gid", "pid"]).drop_duplicates(["gid", "pid"], keep="first")
    p = _rolling_prior(p, "pid", ["pid", "date", "gid"],
                       ["pz_rim_share", "pz_c3_share", "pp_pps", "pp_ast_shot_share", "od_pps"],
                       10, "r10_")
    ren = {"r10_pz_rim_share": "f_pbp_rim10", "r10_pz_c3_share": "f_pbp_c310",
           "r10_pp_pps": "f_pbp_pps10", "r10_pp_ast_shot_share": "f_pbp_ast10",
           "r10_od_pps": "f_pbp_od10"}
    p = p.rename(columns=ren)
    return p[["gid", "pid", "f_pbp_rim10", "f_pbp_c310", "f_pbp_pps10",
              "f_pbp_ast10", "f_pbp_od10"]]


def _load_nhl_pbp_prior():
    cols = ["gid", "pid", "date", "y_goals", "y_sog", "icf", "iff", "on_cf", "on_ca", "pp_share"]
    p = pd.read_parquet(FS_NHL_DS, columns=cols)
    p["gid"] = p["gid"].astype(str)
    p["pid"] = p["pid"].astype(str)
    p["date"] = pd.to_datetime(p["date"], errors="coerce")
    p = p.dropna(subset=["gid", "pid"]).drop_duplicates(["gid", "pid"], keep="first")
    p = _rolling_prior(p, "pid", ["pid", "date", "gid"],
                       ["y_goals", "y_sog", "icf", "iff", "on_cf", "on_ca", "pp_share"],
                       10, "r10_")
    p["f_pbp_cf10"] = p["r10_on_cf"] - p["r10_on_ca"]
    ren = {"r10_y_goals": "f_pbp_goals10", "r10_y_sog": "f_pbp_sog10",
           "r10_icf": "f_pbp_icf10", "r10_iff": "f_pbp_iff10",
           "r10_pp_share": "f_pbp_ppshare10"}
    p = p.rename(columns=ren)
    return p[["gid", "pid", "f_pbp_goals10", "f_pbp_sog10", "f_pbp_icf10",
              "f_pbp_iff10", "f_pbp_ppshare10", "f_pbp_cf10"]]


def _load_nfl_pbp_prior():
    cols = ["game_id", "season_type", "posteam", "defteam", "play_type",
            "pass_attempt", "rush_attempt", "touchdown", "yardline_100", "down",
            "epa", "game_date"]
    parts = []
    for y in (2023, 2024, 2025, 2026):
        pth = os.path.join(NFL_PBP_DIR, f"play_by_play_{y}.csv.gz")
        if not os.path.exists(pth):
            continue
        d = pd.read_csv(pth, usecols=lambda c: c in cols, low_memory=False)
        parts.append(d)
    if not parts:
        empty = pd.DataFrame(columns=["gid", "team", "f_pbp_passrate5", "f_pbp_rztd5",
                                      "f_pbp_glrush5", "f_pbp_4thgo5", "f_pbp_epa5"])
        return empty, pd.DataFrame(columns=["gid", "opp_t", "f_pbp_opp_epa5"])
    p = pd.concat(parts, ignore_index=True)
    p = p[p["season_type"].astype(str) == "REG"].copy()
    p["posteam"] = p["posteam"].astype(str)
    p["defteam"] = p["defteam"].astype(str)
    p["is_pass"] = pd.to_numeric(p["pass_attempt"], errors="coerce").fillna(0)
    p["is_rush"] = pd.to_numeric(p["rush_attempt"], errors="coerce").fillna(0)
    p["yd"] = pd.to_numeric(p["yardline_100"], errors="coerce")
    p["td"] = pd.to_numeric(p["touchdown"], errors="coerce").fillna(0)
    p["epa"] = pd.to_numeric(p["epa"], errors="coerce")
    p["down"] = pd.to_numeric(p["down"], errors="coerce")
    plays = p[(p["is_pass"] > 0) | (p["is_rush"] > 0)].copy()
    plays["in_rz"] = (plays["yd"] <= 20).astype(float)
    plays["rz_td"] = ((plays["yd"] <= 20) & (plays["td"] > 0)).astype(float)
    plays["in_gl"] = (plays["yd"] <= 5).astype(float)
    plays["gl_rush"] = ((plays["yd"] <= 5) & (plays["is_rush"] > 0)).astype(float)
    gd = p.groupby("game_id")["game_date"].first().reset_index()
    off = plays.groupby(["game_id", "posteam"]).agg(
        n_pass=("is_pass", "sum"), n_rush=("is_rush", "sum"),
        rz_plays=("in_rz", "sum"), rz_td=("rz_td", "sum"),
        gl_n=("in_gl", "sum"), gl_rush=("gl_rush", "sum"),
        epa_sum=("epa", "sum"),
    ).reset_index()
    tot_plays = off[["n_pass", "n_rush"]].sum(axis=1).replace(0, np.nan)
    off["pass_rate"] = off["n_pass"] / tot_plays
    off["rz_td_rate"] = off["rz_td"] / off["rz_plays"].replace(0, np.nan)
    off["gl_rush_rate"] = off["gl_rush"] / off["gl_n"].replace(0, np.nan)
    off["epa_play"] = off["epa_sum"] / tot_plays
    p["go4"] = ((p["down"] == 4) & ((p["is_pass"] > 0) | (p["is_rush"] > 0))).astype(float)
    p["down4"] = ((p["down"] == 4) &
                  p["play_type"].astype(str).isin(["pass", "run", "punt", "field_goal"])).astype(float)
    d4 = p.groupby(["game_id", "posteam"]).agg(go4=("go4", "sum"),
                                               down4=("down4", "sum")).reset_index()
    off = off.merge(d4, on=["game_id", "posteam"], how="left")
    off["go4_rate"] = off["go4"] / off["down4"].replace(0, np.nan)
    off = off.merge(gd, on="game_id", how="left")
    off["game_date"] = pd.to_datetime(off["game_date"], errors="coerce")
    off = off.sort_values(["posteam", "game_date", "game_id"]).reset_index(drop=True)
    for c in ["pass_rate", "rz_td_rate", "gl_rush_rate", "go4_rate", "epa_play"]:
        off["r5_" + c] = off.groupby("posteam")[c].transform(
            lambda s: s.rolling(5, min_periods=1).mean().shift(1))
    deff = plays.groupby(["game_id", "defteam"]).agg(
        epa_sum=("epa", "sum"), n_plays=("is_pass", "sum")
    ).reset_index()
    # n_plays must count pass+rush plays
    pl_cnt = plays.groupby(["game_id", "defteam"]).size().rename("n_all").reset_index()
    deff = deff.merge(pl_cnt, on=["game_id", "defteam"], how="left")
    deff["def_epa_play"] = deff["epa_sum"] / deff["n_all"].replace(0, np.nan)
    deff = deff.merge(gd, on="game_id", how="left")
    deff["game_date"] = pd.to_datetime(deff["game_date"], errors="coerce")
    deff = deff.sort_values(["defteam", "game_date", "game_id"]).reset_index(drop=True)
    deff["f_pbp_opp_epa5"] = deff.groupby("defteam")["def_epa_play"].transform(
        lambda s: s.rolling(5, min_periods=1).mean().shift(1))
    out = off[["game_id", "posteam", "r5_pass_rate", "r5_rz_td_rate", "r5_gl_rush_rate",
               "r5_go4_rate", "r5_epa_play"]].rename(columns={
        "game_id": "gid", "posteam": "team", "r5_pass_rate": "f_pbp_passrate5",
        "r5_rz_td_rate": "f_pbp_rztd5", "r5_gl_rush_rate": "f_pbp_glrush5",
        "r5_go4_rate": "f_pbp_4thgo5", "r5_epa_play": "f_pbp_epa5"})
    dfout = deff[["game_id", "defteam", "f_pbp_opp_epa5"]].rename(
        columns={"game_id": "gid", "defteam": "opp_t"})
    return out, dfout


def build_hist_nba(steam137, nba_pbp_prior):
    cols = ["event_id", "gid", "date_et", "season", "market", "player", "pid", "team",
            "opp", "line", "nv_over", "over", "mean_stat", "sd_stat", "min_mean",
            "p_pf36", "starter_pf", "open_med", "max_span", "open_lead", "lead_min",
            "nbooks_all", "p_min_lt24"]
    b = pd.read_parquet(FS_NBA, columns=cols)
    b["p_mkt"] = pd.to_numeric(b["nv_over"], errors="coerce")
    b["y"] = pd.to_numeric(b["over"], errors="coerce")
    b = b[np.isfinite(b["p_mkt"]) & np.isfinite(b["y"])].copy()
    b["sport"] = "NBA"
    b["season"] = b["season"].astype(str)
    b["date"] = pd.to_datetime(b["date_et"], errors="coerce").dt.strftime("%Y-%m-%d")
    b["gid"] = b["gid"].astype(str)
    b["event_id"] = b["event_id"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["pkey"] = b["player"].map(norm_name)
    b["line_r"] = pd.to_numeric(b["line"], errors="coerce").round(3)
    b["sd_stat"] = pd.to_numeric(b["sd_stat"], errors="coerce")
    b["mean_stat"] = pd.to_numeric(b["mean_stat"], errors="coerce")
    b["min_mean"] = pd.to_numeric(b["min_mean"], errors="coerce")
    b["open_med"] = pd.to_numeric(b["open_med"], errors="coerce")
    b["max_span"] = pd.to_numeric(b["max_span"], errors="coerce")
    b["starter_pf"] = pd.to_numeric(b["starter_pf"], errors="coerce")
    b["p_pf36"] = pd.to_numeric(b["p_pf36"], errors="coerce")
    b["_prior_min"] = b["min_mean"].fillna(0.0)
    team_g = b.groupby(["gid", "team"], sort=False)
    b["_exp_rank"] = team_g["_prior_min"].rank(method="first", ascending=False)
    b["_top2"] = (b["_exp_rank"] <= 2).astype(float)
    b["_starter"] = b["starter_pf"].fillna(0.0)
    b["_top2_out"] = ((b["_top2"] > 0) & (b["_starter"] == 0)).astype(float)
    n_top2_out = b.groupby(["gid", "team"], sort=False)["_top2_out"].transform("sum")
    b["teammate_star_out"] = np.maximum(n_top2_out - b["_top2_out"], 0.0)
    b["player_exp_benched"] = ((b["_exp_rank"] <= 5) & (b["_starter"] == 0)).astype(float)
    b["f_lock"] = b["_starter"]
    b["f_shock"] = ((b["teammate_star_out"] > 0) | (b["player_exp_benched"] > 0)).astype(float)
    b["f_usage"] = b["p_pf36"].fillna(0.0)
    b["f_prior_sd"] = b["sd_stat"].fillna(0.0)
    sd = b["sd_stat"].replace(0, np.nan)
    om = b["open_med"].fillna(b["line"])
    p_open_est = 1.0 - norm.cdf((om - b["mean_stat"]) / sd)
    b["f_steam"] = (b["p_mkt"] - p_open_est).fillna(0.0)
    b["f_move"] = (b["open_med"] - pd.to_numeric(b["line"], errors="coerce")).fillna(0.0)
    b["f_span"] = np.log1p(pd.to_numeric(b["max_span"], errors="coerce").fillna(0.0))
    b["has_steam"] = 1.0
    s = steam137[steam137["sport"] == "NBA"]
    if len(s):
        b = b.merge(s[["season", "event_id", "pkey", "market", "line_r", "steam137", "has_steam"]],
                    on=["season", "event_id", "pkey", "market", "line_r"], how="left",
                    suffixes=("", "_137"))
        use137 = b["steam137"].notna()
        b.loc[use137, "f_steam"] = b.loc[use137, "steam137"]
        b.loc[use137, "has_steam"] = b.loc[use137, "has_steam_137"].fillna(0.0)
    b = b.merge(nba_pbp_prior, on=["gid", "pid"], how="left")
    b["logit_pmkt"] = logit(b["p_mkt"])
    keep = ["sport", "season", "date", "gid", "y", "p_mkt", "logit_pmkt", "f_lock",
            "f_shock", "f_usage", "f_prior_sd", "f_steam", "f_move", "f_span",
            "has_steam"] + PBP_CAND
    for c in keep:
        if c not in b.columns:
            b[c] = np.nan
    return b[keep].copy()


def build_hist_nhl(steam137, nhl_pbp_prior):
    n = pd.read_parquet(FS_NHL)
    n["p_mkt"] = pd.to_numeric(n["market_p"], errors="coerce")
    n["y"] = pd.to_numeric(n["y"], errors="coerce")
    n = n[np.isfinite(n["p_mkt"]) & np.isfinite(n["y"])].copy()
    n["sport"] = "NHL"
    n["season"] = n["season"].astype(str)
    n["date"] = pd.to_datetime(n["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    n["gid"] = n["gid"].astype(str)
    n["pid"] = n["pid"].astype(str)
    n["event_id"] = n["event_id"].astype(str)
    n["pkey"] = n["player"].map(norm_name)
    n["line_r"] = pd.to_numeric(n["line"], errors="coerce").round(3)
    toi = pd.to_numeric(n["toi_prior"], errors="coerce")
    backup = pd.to_numeric(n["backup"], errors="coerce").fillna(0.0)
    n["f_lock"] = ((toi.fillna(0) >= 15.0) | (backup >= 0.5)).astype(float)
    n["f_shock"] = ((backup >= 0.5) | (toi.fillna(0) < 10.0)).astype(float)
    n["f_usage"] = pd.to_numeric(n["pp_share_prior"], errors="coerce").fillna(0.0)
    n["f_prior_sd"] = toi.fillna(0.0)
    n["f_steam"] = 0.0
    n["has_steam"] = 0.0
    n["f_move"] = 0.0
    n["f_span"] = 0.0
    s = steam137[steam137["sport"] == "NHL"]
    if len(s):
        n = n.merge(s[["season", "event_id", "pkey", "market", "line_r", "steam137", "has_steam"]],
                    on=["season", "event_id", "pkey", "market", "line_r"], how="left",
                    suffixes=("", "_137"))
        m = n["steam137"].notna()
        n.loc[m, "f_steam"] = n.loc[m, "steam137"]
        n.loc[m, "has_steam"] = n.loc[m, "has_steam_137"].fillna(0.0)
    n = n.merge(nhl_pbp_prior, on=["gid", "pid"], how="left")
    n["logit_pmkt"] = logit(n["p_mkt"])
    keep = ["sport", "season", "date", "gid", "y", "p_mkt", "logit_pmkt", "f_lock",
            "f_shock", "f_usage", "f_prior_sd", "f_steam", "f_move", "f_span",
            "has_steam"] + PBP_CAND
    for c in keep:
        if c not in n.columns:
            n[c] = np.nan
    return n[keep].copy()


def build_hist_nfl(steam137, nfl_off, nfl_def):
    n = pd.read_parquet(FS_NFL)
    n["p_mkt"] = pd.to_numeric(n["market_p"], errors="coerce")
    n["y"] = pd.to_numeric(n["y"], errors="coerce")
    n = n[np.isfinite(n["p_mkt"]) & np.isfinite(n["y"])].copy()
    n["sport"] = "NFL"
    n["season"] = n["season"].astype(int).map(
        lambda x: f"{x}-{(x + 1) % 100:02d}" if x >= 2000 else str(x))
    n["date"] = pd.to_datetime(n["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    n["gid"] = n["gid"].astype(str)
    n["event_id"] = n["event_id"].astype(str)
    n["pkey"] = n["player"].map(norm_name)
    n["line_r"] = pd.to_numeric(n["line"], errors="coerce").round(3)
    snap_ewm = pd.to_numeric(n["snap_pct_ewm5"], errors="coerce")
    snap_last = pd.to_numeric(n["snap_pct_last"], errors="coerce").fillna(0.0)
    gpp = pd.to_numeric(n["games_played_prior"], errors="coerce").fillna(99.0)
    n["f_lock"] = (snap_ewm.fillna(0.0) >= 0.5).astype(float)
    n["f_shock"] = ((snap_last <= 0.05) | (gpp <= 1.0)).astype(float)
    usage = pd.to_numeric(n["target_share_ewm5"], errors="coerce")
    if "wopr_ewm5" in n.columns:
        usage = usage.fillna(pd.to_numeric(n["wopr_ewm5"], errors="coerce"))
    n["f_usage"] = usage.fillna(0.0)
    n["f_prior_sd"] = snap_ewm.fillna(0.0)
    n["f_steam"] = 0.0
    n["has_steam"] = 0.0
    n["f_move"] = 0.0
    n["f_span"] = 0.0
    s = steam137[steam137["sport"] == "NFL"]
    if len(s):
        n = n.merge(s[["season", "event_id", "pkey", "market", "line_r", "steam137", "has_steam"]],
                    on=["season", "event_id", "pkey", "market", "line_r"], how="left",
                    suffixes=("", "_137"))
        m = n["steam137"].notna()
        n.loc[m, "f_steam"] = n.loc[m, "steam137"]
        n.loc[m, "has_steam"] = n.loc[m, "has_steam_137"].fillna(0.0)
    home_flag = pd.to_numeric(n.get("home_flag"), errors="coerce").fillna(0.0)
    n["team_k"] = np.where(home_flag >= 0.5, n["home_team"].astype(str), n["away_team"].astype(str))
    n["opp_t"] = n["opponent"].astype(str)
    if len(nfl_off):
        n = n.merge(nfl_off, left_on=["gid", "team_k"], right_on=["gid", "team"], how="left")
    if len(nfl_def):
        n = n.merge(nfl_def, left_on=["gid", "opp_t"], right_on=["gid", "opp_t"], how="left")
    n["logit_pmkt"] = logit(n["p_mkt"])
    keep = ["sport", "season", "date", "gid", "y", "p_mkt", "logit_pmkt", "f_lock",
            "f_shock", "f_usage", "f_prior_sd", "f_steam", "f_move", "f_span",
            "has_steam"] + PBP_CAND
    for c in keep:
        if c not in n.columns:
            n[c] = np.nan
    return n[keep].copy()


def add_hist_interactions(df):
    d = df.copy()
    d["logit_x_shock"] = d["logit_pmkt"] * d["f_shock"]
    d["logit_x_usage"] = d["logit_pmkt"] * d["f_usage"]
    d["usage_x_pps"] = d["f_usage"] * pd.to_numeric(d["f_pbp_pps10"], errors="coerce").fillna(0.0)
    d["logit_x_steam"] = d["logit_pmkt"] * d["f_steam"]
    d["logit_x_c310"] = d["logit_pmkt"] * pd.to_numeric(d["f_pbp_c310"], errors="coerce").fillna(0.0)
    d["logit_x_icf"] = d["logit_pmkt"] * pd.to_numeric(d["f_pbp_icf10"], errors="coerce").fillna(0.0)
    d["logit_x_passrate"] = d["logit_pmkt"] * pd.to_numeric(d["f_pbp_passrate5"], errors="coerce").fillna(0.0)
    return d


def hist_arm_mask(df, arm):
    if arm == "ALL":
        return np.ones(len(df), bool)
    p = df["p_mkt"].to_numpy(float)
    if arm == "BAND_35_65":
        return (p >= 0.35) & (p <= 0.65)
    if arm == "BAND_80_89":
        return (p >= 0.80) & (p <= 0.89)
    return np.zeros(len(df), bool)


def run_hist_models(hist_df):
    hist_summary = []
    fold_meta = {}
    for group in HIST_GROUPS:
        g = hist_df if group == "ALL" else hist_df[hist_df["sport"] == group].copy()
        if len(g) == 0:
            continue
        for fold, tr_seasons, te_season in FOLDS:
            tr = g[g["season"].isin(tr_seasons)].copy()
            te = g[g["season"] == te_season].copy()
            gid_ov = len(set(tr["gid"]) & set(te["gid"]))
            tmax_tr = tr["date"].max() if len(tr) else None
            tmin_te = te["date"].min() if len(te) else None
            fold_meta[f"{group}|{fold}"] = {
                "train_seasons": tr_seasons, "test_season": te_season,
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "gid_overlap": int(gid_ov), "train_date_max": str(tmax_tr),
                "test_date_min": str(tmin_te),
                "train_before_test": bool(tmax_tr is not None and tmin_te is not None and
                                          str(tmax_tr) < str(tmin_te)),
            }
            if len(tr) < 50 or len(te) < MIN_FORMAL_N or gid_ov != 0:
                continue
            for model, feats in HIST_FEATS.items():
                try:
                    if model.endswith("_GBDT"):
                        p_mod = fit_predict_gbdt(tr, te, feats)
                    else:
                        p_mod = fit_predict_logit(tr, te, feats)
                except Exception as e:
                    log(f"hist fit error {group} {fold} {model}: {e}")
                    p_mod = None
                if p_mod is None:
                    continue
                te2 = te.copy()
                te2["p_mod"] = p_mod
                for arm in HIST_ARMS:
                    mask = hist_arm_mask(te2, arm)
                    sub = te2[mask]
                    if len(sub) < MIN_FORMAL_N or sub["y"].nunique() < 2:
                        continue
                    y = sub["y"].to_numpy(float)
                    pm = sub["p_mkt"].to_numpy(float)
                    pdv = sub["p_mod"].to_numpy(float)
                    rec = {
                        "fold": fold, "group": group, "model": model, "arm": arm,
                        "n": int(len(sub)), "n_games": int(sub["gid"].astype(str).nunique()),
                        "n_dates": int(sub["date"].nunique()), "n_train": int(len(tr)),
                        "hit": safe(y.mean()), "mean_market": safe(pm.mean()),
                        "mean_model": safe(pdv.mean()),
                    }
                    for metric in ("dBrier", "dLogLoss"):
                        vals = metric_arrays(y, pm, pdv, metric)
                        rg = boot_mean(vals, sub["gid"].astype(str).to_numpy(),
                                       seed=SEED + 1000 + len(sub) % 997)
                        rd = boot_mean(vals, sub["date"].astype(str).to_numpy(),
                                       seed=SEED + 2000 + len(sub) % 997)
                        rec[metric] = safe(rg["mean"])
                        rec[f"{metric}_ci_gid"] = [safe(rg["ci95"][0]), safe(rg["ci95"][1])]
                        rec[f"{metric}_ci_date"] = [safe(rd["ci95"][0]), safe(rd["ci95"][1])]
                        tid = f"{model}|{fold}|{group}|{arm}|{metric}"
                        rec[f"id_{metric}"] = tid
                        add_formal(tid, "FBQ565_HIST", fold, metric,
                                   rg["mean"], rg["ci95"], rd["ci95"],
                                   rg["p"], rd["p"], len(sub), rg["n_clusters"],
                                   {"model": model, "group": group, "arm": arm,
                                    "n_dates": rec["n_dates"], "n_games": rec["n_games"]})
                    hist_summary.append(rec)
            log(f"hist {group} {fold}: train={len(tr):,} test={len(te):,} gid_overlap={gid_ov}")
    return hist_summary, fold_meta


def run_nfl_expanding_2020():
    try:
        d = pd.read_parquet(FS_NFL_DS)
    except Exception as e:
        return {"error": str(e)}
    d = d[np.isfinite(pd.to_numeric(d["receiving_yards"], errors="coerce"))].copy()
    d["season"] = pd.to_numeric(d["season"], errors="coerce").astype(int)
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    d["gid"] = d["gid"].astype(str)
    d["y"] = (pd.to_numeric(d["receiving_yards"], errors="coerce") >=
              pd.to_numeric(d["receiving_yards_ewm5"], errors="coerce")).astype(float)
    d["snap_ewm5"] = pd.to_numeric(d["snap_pct_ewm5"], errors="coerce")
    d["snap_last"] = pd.to_numeric(d["snap_pct_last"], errors="coerce")
    d["usage"] = pd.to_numeric(d["target_share_ewm5"], errors="coerce")
    d["f_lock"] = (d["snap_ewm5"].fillna(0.0) >= 0.5).astype(float)
    d["f_shock"] = ((d["snap_last"].fillna(0.0) <= 0.05) |
                    (pd.to_numeric(d["games_played_prior"], errors="coerce").fillna(99) <= 1)).astype(float)
    d["f_usage"] = d["usage"].fillna(0.0)
    d["f_steam"] = 0.0
    d["logit_pmkt"] = 0.0
    d["p_mkt"] = 0.5
    d = d[np.isfinite(d["y"]) & (pd.to_numeric(d["games_played_prior"], errors="coerce") >= 1)]
    rows = []
    for te_season in range(2021, 2026):
        tr = d[(d["season"] >= 2020) & (d["season"] < te_season)]
        te = d[d["season"] == te_season]
        if len(tr) < 200 or len(te) < 200:
            continue
        base_p = float(tr["y"].mean())
        feats = ["snap_ewm5", "usage", "f_lock", "f_shock"]
        tr2 = tr.copy(); tr2["logit_pmkt"] = 0.0
        te2 = te.copy(); te2["logit_pmkt"] = 0.0
        try:
            p_mod = fit_predict_logit(tr2, te2, feats)
        except Exception:
            p_mod = None
        if p_mod is None:
            continue
        y = te2["y"].to_numpy(float)
        brier_base = float(np.mean((base_p - y) ** 2))
        brier_mod = float(np.mean((p_mod - y) ** 2))
        pb = np.clip(np.full(len(y), base_p), 1e-6, 1 - 1e-6)
        pm = np.clip(p_mod, 1e-6, 1 - 1e-6)
        ll_base = float(-np.mean(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
        ll_mod = float(-np.mean(y * np.log(pm) + (1 - y) * np.log(1 - pm)))
        rows.append({"test_season": te_season, "train_seasons": list(range(2020, te_season)),
                     "n_train": int(len(tr)), "n_test": int(len(te)),
                     "brier_baseline": safe(brier_base), "brier_model": safe(brier_mod),
                     "dBrier_vs_train_mean": safe(brier_base - brier_mod),
                     "logloss_baseline": safe(ll_base), "logloss_model": safe(ll_mod),
                     "dLogLoss_vs_train_mean": safe(ll_base - ll_mod)})
    return {"note": "descriptive only: no prop market B1_market_close for 2020-2022; "
                    "outcome is receiving_yards >= prior ewm5 receiving_yards",
            "folds": rows}


# ---------------------------------------------------------------------------
# F3 evaluation
# ---------------------------------------------------------------------------
def f3_group_mask(x, group):
    if group == "ALL":
        return np.ones(len(x), bool)
    if group == "NBA":
        return x["series"].isin(NBA_SERIES).to_numpy()
    if group == "NCAAB":
        return x["series"].isin(NCAAB_SERIES).to_numpy()
    return x["series"].isin(NHL_SERIES).to_numpy()


def f3_arm_mask(x, arm):
    ask = pd.to_numeric(x["ask"], errors="coerce").to_numpy(float)
    cost = pd.to_numeric(x["cost"], errors="coerce").to_numpy(float)
    mp = pd.to_numeric(x["model_p_fill"], errors="coerce").to_numpy(float)
    pm = pd.to_numeric(x["p_mod_oos"], errors="coerce").to_numpy(float)
    if arm == "ALL":
        return np.ones(len(x), bool)
    if arm == "BAND_35_65":
        return (ask >= 0.35) & (ask <= 0.65)
    if arm == "BAND_80_89":
        return (ask >= 0.80) & (ask <= 0.89)
    if arm == "MODEL_EDGE_3":
        return (mp - ask) >= 0.03
    if arm == "MODEL_EDGE_5":
        return (mp - ask) >= 0.05
    if arm == "MODEL_EDGE_8":
        return (mp - ask) >= 0.08
    if arm == "REGIME_2_6":
        ev = np.where(cost > 0, (mp - cost) / cost, np.nan)
        return np.isfinite(ev) & (ev >= 0.02) & (ev <= 0.06)
    if arm == "CAL_REGIME_2_6":
        ev = np.where(cost > 0, (pm - cost) / cost, np.nan)
        return np.isfinite(ev) & (ev >= 0.02) & (ev <= 0.06)
    if arm == "BAND_35_65_EDGE3":
        return (ask >= 0.35) & (ask <= 0.65) & ((mp - ask) >= 0.03)
    if arm == "BAND_80_89_EDGE3":
        return (ask >= 0.80) & (ask <= 0.89) & ((mp - ask) >= 0.03)
    return np.zeros(len(x), bool)


def eval_f3_arms(te):
    out = []
    if len(te) == 0:
        return out
    for arm in F3_ARMS:
        am = f3_arm_mask(te, arm)
        if am.sum() == 0:
            continue
        for group in F3_GROUPS:
            gm = f3_group_mask(te, group)
            sub = te[am & gm].copy()
            if len(sub) < MIN_FORMAL_N or sub["y"].nunique() < 2:
                continue
            y = sub["y"].to_numpy(float)
            ask = sub["ask"].to_numpy(float)
            fee = sub["fee"].to_numpy(float)
            cost = ask + fee
            profit = y - cost
            rg = boot_ratio(profit, cost, sub["gid"].astype(str).to_numpy(),
                            seed=SEED + 3000 + len(sub) % 991)
            rd = boot_ratio(profit, cost, sub["slate_date"].astype(str).to_numpy(),
                            seed=SEED + 3100 + len(sub) % 991)
            rec = {
                "group": group, "arm": arm, "n": int(len(sub)),
                "n_dates": int(sub["slate_date"].nunique()),
                "n_games": int(sub["gid"].astype(str).nunique()),
                "hit": safe(y.mean()), "mean_ask": safe(ask.mean()),
                "roi_taker_ceil": safe(rg["roi"]),
                "roi_ci_gid": [safe(rg["ci95"][0]), safe(rg["ci95"][1])],
                "roi_ci_date": [safe(rd["ci95"][0]), safe(rd["ci95"][1])],
                "roi_p_le0_gid": safe(rg["p_le0"]),
            }
            add_formal(f"F3|{group}|{arm}|taker_roi_ceil", "FBQ565_F3_ROI", "F3",
                       "taker_roi_ceil", rg["roi"], rg["ci95"], rd["ci95"],
                       rg["p_le0"], rd["p_le0"], len(sub), rg["n_clusters"],
                       {"group": group, "arm": arm, "n_dates": rec["n_dates"],
                        "n_games": rec["n_games"]})
            cal = sub[np.isfinite(sub["mid_close"]) & np.isfinite(sub["p_mod_oos"])].copy()
            if len(cal) >= MIN_FORMAL_N and cal["y"].nunique() >= 2:
                for metric in ("dBrier", "dLogLoss"):
                    vals = metric_arrays(cal["y"], cal["mid_close"], cal["p_mod_oos"], metric)
                    bg = boot_mean(vals, cal["gid"].astype(str).to_numpy(),
                                   seed=SEED + 3200 + len(cal) % 991)
                    bd = boot_mean(vals, cal["slate_date"].astype(str).to_numpy(),
                                   seed=SEED + 3300 + len(cal) % 991)
                    rec[metric] = safe(bg["mean"])
                    rec[f"{metric}_ci_gid"] = [safe(bg["ci95"][0]), safe(bg["ci95"][1])]
                    rec[f"{metric}_ci_date"] = [safe(bd["ci95"][0]), safe(bd["ci95"][1])]
                    rec["cal_n"] = int(len(cal))
                    add_formal(f"F3|{group}|{arm}|{metric}", "FBQ565_F3_CAL", "F3",
                               metric, bg["mean"], bg["ci95"], bd["ci95"],
                               bg["p"], bd["p"], len(cal), bg["n_clusters"],
                               {"group": group, "arm": arm,
                                "n_dates": int(cal["slate_date"].nunique())})
            out.append(rec)
    log(f"F3 summary rows={len(out)}")
    return out


# ---------------------------------------------------------------------------
# compounding trajectory simulator (exact discrete-dollar tickets, ceil fees)
# ---------------------------------------------------------------------------
def _prep_legs(rows):
    legs = []
    for ask, cost, y, p in rows[["ask", "cost", "y", "p_model_used"]].itertuples(index=False):
        try:
            ask = float(ask); cost = float(cost); y = 1.0 if float(y) >= 0.5 else 0.0
            p = float(p)
        except Exception:
            continue
        if not (np.isfinite(ask) and np.isfinite(cost) and 0.0 < cost < 1.0 and np.isfinite(p)):
            continue
        f = (p - cost) / (1.0 - cost) if p > cost else 0.0
        legs.append((ask, cost, y, f))
    return legs


def _quantize(target, W):
    if W < 10.0 or target < 10.0:
        return 0.0
    if target < 30.0:
        unit = 10.0
    elif target < 120.0:
        unit = 25.0
    else:
        unit = 100.0
    if W < unit:
        unit = 10.0 if W >= 10.0 else 0.0
    if unit <= 0.0:
        return 0.0
    stake = math.floor(target / unit) * unit
    if stake < 10.0:
        stake = min(10.0, unit) if W >= 10.0 else 0.0
    if stake > W:
        stake = math.floor(W / unit) * unit
    return float(stake) if stake >= 10.0 else 0.0


def run_strategy_seq(seq_legs, strat, W0=2000.0):
    W = W0
    F = 0.0
    peak = W0
    max_dd = 0.0
    bust = False
    kind = strat[0]
    if kind == "FLAT":
        kappa = strat[1]
        for legs in seq_legs:
            for ask, cost, y, f in legs:
                if f <= 0.0:
                    continue
                target = W * f * kappa
                stake = _quantize(target, W)
                if stake <= 0.0:
                    continue
                n = int(stake // cost)
                if n < 1:
                    continue
                W -= n * cost
                if y >= 0.5:
                    W += float(n)
                tot = W + F
                if tot > peak:
                    peak = tot
                elif peak > 0.0:
                    dd = (peak - tot) / peak
                    if dd > max_dd:
                        max_dd = dd
                if W < 10.0:
                    bust = True
                    if W < 0.0:
                        W = 0.0
    else:
        _, stages, skim, kappa = strat
        for legs in seq_legs:
            L = len(legs)
            i = 0
            while i < L:
                ladder = legs[i:i + stages]
                i += stages
                ask0, cost0, y0, f0 = ladder[0]
                if f0 <= 0.0:
                    continue
                target = W * f0 * kappa
                stake = _quantize(target, W)
                if stake <= 0.0:
                    continue
                n = int(stake // cost0)
                if n < 1:
                    continue
                W_start = W
                W -= n * cost0
                if y0 < 0.5:
                    tot = W + F
                    if tot > peak:
                        peak = tot
                    elif peak > 0.0:
                        dd = (peak - tot) / peak
                        if dd > max_dd:
                            max_dd = dd
                    if W < 10.0:
                        bust = True
                        if W < 0.0:
                            W = 0.0
                    continue
                payout = float(n)
                hit = True
                for j in range(1, len(ladder)):
                    askj, costj, yj, fj = ladder[j]
                    n2 = int(payout // costj)
                    if n2 < 1:
                        W += payout
                        payout = 0.0
                        hit = False
                        break
                    cost_total = n2 * costj
                    W += payout - cost_total
                    if yj < 0.5:
                        payout = 0.0
                        hit = False
                        break
                    payout = float(n2)
                if payout > 0.0:
                    W += payout
                if hit:
                    lp = W - W_start
                    if lp > 0.0:
                        sk = skim * lp
                        W -= sk
                        F += sk
                tot = W + F
                if tot > peak:
                    peak = tot
                elif peak > 0.0:
                    dd = (peak - tot) / peak
                    if dd > max_dd:
                        max_dd = dd
                if W < 10.0:
                    bust = True
                    if W < 0.0:
                        W = 0.0
    return W, F, W + F, max_dd, bust


def run_sim_cell(legs_by_date, B=SIM_B, seed=SEED, W0=2000.0):
    dates = sorted(legs_by_date.keys())
    seq0 = [legs_by_date[d] for d in dates]
    D = len(dates)
    n_legs = sum(len(v) for v in seq0)
    point = {}
    for name, spec in STRATS:
        W, F, tot, dd, bust = run_strategy_seq(seq0, spec, W0)
        point[name] = {"terminal_working": safe(W), "terminal_floor": safe(F),
                       "terminal_total": safe(tot), "max_drawdown": safe(dd),
                       "bust": bool(bust)}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    draws = {name: {k: np.empty(B) for k in ("total", "dd", "bust", "skim")}
             for name, _ in STRATS}
    for b in range(B):
        seq = [seq0[j] for j in idx[b]]
        for name, spec in STRATS:
            W, F, tot, dd, bust = run_strategy_seq(seq, spec, W0)
            dr = draws[name]
            dr["total"][b] = tot
            dr["dd"][b] = dd
            dr["bust"][b] = 1.0 if bust else 0.0
            dr["skim"][b] = F
    summary = {}
    for name, _ in STRATS:
        dr = draws[name]
        summary[name] = {
            **point[name],
            "terminal_total_med": safe(np.median(dr["total"])),
            "terminal_total_ci95": [safe(np.percentile(dr["total"], 2.5)),
                                    safe(np.percentile(dr["total"], 97.5))],
            "terminal_total_p05": safe(np.percentile(dr["total"], 5)),
            "max_drawdown_med": safe(np.median(dr["dd"])),
            "max_drawdown_p95": safe(np.percentile(dr["dd"], 95)),
            "bust_rate": safe(np.mean(dr["bust"])),
            "floor_med": safe(np.median(dr["skim"])),
        }
    base = draws["FLAT_KELLY_25"]["total"]
    deltas = {}
    for name, _ in STRATS:
        if name == "FLAT_KELLY_25":
            continue
        dlt = draws[name]["total"] - base
        pt = (point[name]["terminal_total"] or 0.0) - (point["FLAT_KELLY_25"]["terminal_total"] or 0.0)
        deltas[name] = {
            "delta_point": safe(pt),
            "delta_med": safe(np.median(dlt)),
            "delta_ci95": [safe(np.percentile(dlt, 2.5)), safe(np.percentile(dlt, 97.5))],
            "p_two": safe(_p_two(dlt)),
        }
    return {"n_dates": int(D), "n_legs": int(n_legs), "dates": dates,
            "summary": summary, "deltas": deltas}


def run_compounding_sim(te):
    real_cells = []
    mech_cells = []
    for bi, (band_label, lo, hi) in enumerate(SIM_BANDS):
        for ri, (reg_name, pcol) in enumerate([("MODEL_P_EV_2_6", "model_p_fill"),
                                               ("CAL_EV_2_6", "p_mod_oos")]):
            cell = f"{band_label}|{reg_name}"
            x = te.copy()
            x["p_model_used"] = pd.to_numeric(x[pcol], errors="coerce")
            ev = np.where(x["cost"] > 0,
                          (x["p_model_used"] - x["cost"]) / x["cost"], np.nan)
            sub = x[(x["ask"] >= lo) & (x["ask"] <= hi) &
                    np.isfinite(ev) & (ev >= 0.02) & (ev <= 0.06)].copy()
            if len(sub) < MIN_FORMAL_N:
                real_cells.append({"cell": cell, "band": band_label, "regime": reg_name,
                                   "n_rows": int(len(sub)), "skipped": True,
                                   "reason": "fewer than 20 legs in regime cell"})
                continue
            sub = sub.sort_values(["slate_date", "ts", "ticker", "side"]).reset_index(drop=True)
            n_raw = int(len(sub))
            if len(sub) > MAX_SIM_LEGS:
                take = np.linspace(0, len(sub) - 1, MAX_SIM_LEGS).astype(int)
                sub = sub.iloc[take].reset_index(drop=True)
            legs_by_date = {}
            for d, grp in sub.groupby("slate_date", sort=True):
                legs = _prep_legs(grp)
                if legs:
                    legs_by_date[str(d)] = legs
            n_dates = len(legs_by_date)
            n_legs = sum(len(v) for v in legs_by_date.values())
            if n_legs < MIN_FORMAL_N or n_dates < 4:
                real_cells.append({"cell": cell, "band": band_label, "regime": reg_name,
                                   "n_rows": n_raw, "n_legs": n_legs, "n_dates": n_dates,
                                   "skipped": True, "reason": "insufficient legs/dates"})
                continue
            res = run_sim_cell(legs_by_date, B=SIM_B,
                               seed=SEED + 500 + bi * 50 + ri * 10)
            cell_rec = {
                "cell": cell, "band": band_label, "regime": reg_name,
                "n_rows_raw": n_raw, "n_legs": int(n_legs), "n_dates": int(n_dates),
                "skipped": False,
                "hit_rate": safe(sub["y"].mean()),
                "mean_ask": safe(sub["ask"].mean()),
                "mean_p_model": safe(sub["p_model_used"].mean()),
                "roi_legs_ceil": safe((sub["y"] - sub["cost"]).sum() / sub["cost"].sum()),
                "summary": res["summary"], "deltas": res["deltas"],
            }
            real_cells.append(cell_rec)
            for strat_name in ("ROLL2_SKIM35", "ROLL3_SKIM35"):
                dlt = res["deltas"][strat_name]
                add_formal(
                    f"SIM_REAL|{cell}|{strat_name}_vs_FLAT25",
                    "FBQ565_SIM_REAL", "F3", "terminal_wealth_delta",
                    dlt["delta_point"], dlt["delta_ci95"], dlt["delta_ci95"],
                    dlt["p_two"], dlt["p_two"], n_legs, n_dates,
                    {"cell": cell, "band": band_label, "regime": reg_name,
                     "strategy": strat_name, "counterfactual": False,
                     "cluster": "ET-date"})
        # counterfactual mechanism simulation (clearly labelled, NOT a market claim)
        pool = te.loc[(te["ask"] >= lo) & (te["ask"] <= hi), "ask"].to_numpy(float)
        pool = pool[np.isfinite(pool)]
        if len(pool) < 20:
            pool = np.array([0.5 if hi <= 0.7 else 0.845])
        for ev in (0.02, 0.04, 0.06):
            cell = f"{band_label}|EV_{int(ev*100)}pct"
            rng = np.random.default_rng(SEED + 7000 + bi * 500 + int(ev * 1000))
            N_DATES = MECH_DATES
            N = N_DATES * MECH_LPD
            asks = rng.choice(pool, size=N, replace=True)
            fee = taker_fee(asks)
            cost = asks + fee
            p_true = np.clip(cost * (1.0 + ev), 1e-4, 1.0 - 1e-4)
            y = (rng.random(N) < p_true).astype(float)
            df = pd.DataFrame({"ask": asks, "cost": cost, "y": y, "p_model_used": p_true})
            legs_by_date = {}
            for di in range(N_DATES):
                grp = df.iloc[di * MECH_LPD:(di + 1) * MECH_LPD]
                legs_by_date[f"M{di+1:02d}"] = _prep_legs(grp)
            res = run_sim_cell(legs_by_date, B=SIM_B,
                               seed=SEED + 9000 + bi * 500 + int(ev * 1000))
            mech_cells.append({
                "cell": cell, "band": band_label, "ev": ev, "counterfactual": True,
                "note": "counterfactual mechanism simulation with exact ceil fees; "
                        "not a market ROI/EDGE claim",
                "n_legs": int(N), "n_dates": int(N_DATES),
                "mean_ask": safe(asks.mean()), "mean_p_true": safe(p_true.mean()),
                "summary": res["summary"], "deltas": res["deltas"],
            })
            for strat_name in ("ROLL2_SKIM35", "ROLL3_SKIM35"):
                dlt = res["deltas"][strat_name]
                add_formal(
                    f"SIM_MECH|{cell}|{strat_name}_vs_FLAT25",
                    "FBQ565_SIM_MECH_COUNTERFACTUAL", "COUNTERFACTUAL", "terminal_wealth_delta",
                    dlt["delta_point"], dlt["delta_ci95"], dlt["delta_ci95"],
                    dlt["p_two"], dlt["p_two"], N, N_DATES,
                    {"cell": cell, "band": band_label, "ev": ev,
                     "strategy": strat_name, "counterfactual": True,
                     "cluster": "synthetic-ET-date"})
    log(f"compounding sim: real_cells={len(real_cells)} mech_cells={len(mech_cells)}")
    return real_cells, mech_cells


# ---------------------------------------------------------------------------
# maker fill-conditional simulation via maker_fill_simulator.py
# ---------------------------------------------------------------------------
def run_maker_sim(te):
    out = {"available": False,
           "source": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
           "raw_shadow_quotes_db_used": False}
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", SIM_PATH)
        msim = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(msim)
        sdf = msim.standardize_shadow_cache(SHADOW_SIM)
    except Exception as e:
        out["error"] = str(e)
        return out, []
    sdf["slate_date"] = sdf["slate_date"].astype(str)
    sdf = sdf[~sdf["slate_date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    sdf = sdf[sdf["series"].isin(TARGET_SERIES)].copy()
    sdf = sdf[pd.to_numeric(sdf["spread"], errors="coerce") <= SPREAD_MAX + 1e-4].copy()
    flags = {}
    for arm in F3_ARMS:
        am = f3_arm_mask(te, arm)
        s = te.loc[am, ["ticker", "side"]].drop_duplicates()
        s["flag_" + arm] = 1
        flags[arm] = s
    for arm, s in flags.items():
        sdf = sdf.merge(s, on=["ticker", "side"], how="left")
        sdf["flag_" + arm] = sdf["flag_" + arm].fillna(0).astype(int)
    sdf["ask"] = pd.to_numeric(sdf["ask"], errors="coerce")
    sdf["bid"] = pd.to_numeric(sdf["bid"], errors="coerce")
    sdf = sdf[np.isfinite(sdf["ask"]) & np.isfinite(sdf["bid"])].copy()
    for c in ["L_bid", "L_1c", "fill_bid", "fill_1c"]:
        sdf[c] = pd.to_numeric(sdf[c], errors="coerce")
    sdf["fill_bid"] = sdf["fill_bid"].fillna(0).astype(bool)
    sdf["fill_1c"] = sdf["fill_1c"].fillna(0).astype(bool)
    sdf["hit"] = pd.to_numeric(sdf["hit"], errors="coerce").fillna(0).astype(int)
    out.update({
        "available": True, "n_rows": int(len(sdf)),
        "n_tickers": int(sdf["ticker"].nunique()),
        "n_dates": int(sdf["slate_date"].nunique()),
        "dates": sorted(sdf["slate_date"].unique().tolist()),
        "diagnostic_only_lt15_dates": bool(sdf["slate_date"].nunique() < MIN_ET_DATES),
        "arm_overlap": {arm: int((sdf["flag_" + arm] == 1).sum()) for arm in F3_ARMS},
    })
    maker_rows = []
    for arm in F3_ARMS:
        sub_all = sdf[sdf["flag_" + arm] == 1].copy()
        if len(sub_all) == 0:
            continue
        for post, lcol, fcol in [("bid", "L_bid", "fill_bid"),
                                 ("bid1c", "L_1c", "fill_1c")]:
            sub = sub_all.copy()
            filled = sub[sub[fcol]].copy()
            nf = len(filled)
            rec = {
                "arm": arm, "posting": post, "n": int(len(sub)),
                "n_filled": int(nf),
                "n_dates": int(sub["slate_date"].nunique()),
                "n_games": int(sub["gid"].astype(str).nunique()),
                "fill_rate": safe(nf / max(len(sub), 1)),
                "y_all": safe(sub["hit"].mean()),
                "y_fill": safe(filled["hit"].mean()) if nf else None,
                "adverse_vs_all": safe(filled["hit"].mean() - sub["hit"].mean()) if nf else None,
                "ask_crosses_bid_pretip_rate": safe(
                    pd.to_numeric(sub.get("ask_crosses_bid_pretip"), errors="coerce").mean())
                if "ask_crosses_bid_pretip" in sub.columns else None,
            }
            if nf >= MIN_FORMAL_N:
                Lf = filled[lcol].to_numpy(float)
                cost = Lf + maker_fee(Lf)
                profit = filled["hit"].to_numpy(float) - cost
                rec["maker_roi_fill_ceil"] = safe(profit.sum() / cost.sum()) if cost.sum() > 0 else None
                rg = boot_ratio(profit, cost, filled["gid"].astype(str).to_numpy(),
                                seed=SEED + 5000 + nf % 991)
                rd = boot_ratio(profit, cost, filled["slate_date"].astype(str).to_numpy(),
                                seed=SEED + 5100 + nf % 991)
                rec["roi_ci_gid"] = [safe(rg["ci95"][0]), safe(rg["ci95"][1])]
                rec["roi_ci_date"] = [safe(rd["ci95"][0]), safe(rd["ci95"][1])]
                rec["roi_p_le0_gid"] = safe(rg["p_le0"])
                add_formal(f"MAKER|{arm}|{post}|maker_roi_fill_ceil",
                           "FBQ565_F3_MAKER", "F3", "maker_roi_fill_ceil",
                           rg["roi"], rg["ci95"], rd["ci95"], rg["p_le0"], rd["p_le0"],
                           nf, rg["n_clusters"],
                           {"arm": arm, "posting": post, "n_dates": rec["n_dates"]})
            maker_rows.append(rec)
    out["n_maker_cells"] = len(maker_rows)
    return out, maker_rows


# ---------------------------------------------------------------------------
# frozen evaluator + blind recompute (primary F3 OOS variant)
# ---------------------------------------------------------------------------
def run_frozen_eval(te):
    fsum = {"preds_rows": 0, "variant": "FBQ565_PRIMARY_COMPOUND_REGIME"}
    blind = None
    tmp_paths = [TMP_PREDS, TMP_EVAL, TMP_CLAIM]
    try:
        a = te.copy()
        base = a[np.isfinite(a["y"]) & np.isfinite(a["ask"]) &
                 np.isfinite(a["mid_close"]) & np.isfinite(a["p_mod_oos"])]
        primary = base[f3_arm_mask(base, "CAL_REGIME_2_6")].copy()
        variant = "FBQ565_PRIMARY_CAL_EV2_6_BAND"
        if len(primary) < 80:
            primary = base[f3_arm_mask(base, "REGIME_2_6")].copy()
            variant = "FBQ565_PRIMARY_RAW_EV2_6_BAND"
        if len(primary) < 80:
            primary = base[f3_arm_mask(base, "BAND_35_65")].copy()
            variant = "FBQ565_PRIMARY_BAND_35_65"
        if len(primary) < 40:
            primary = base.copy()
            variant = "FBQ565_PRIMARY_ALL_OOS"
        if len(primary) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind
        primary = primary.sort_values(["slate_date", "ts", "ticker", "side"]).reset_index(drop=True)
        pdf = pd.DataFrame({
            "outcome": primary["y"].astype(int).to_numpy(),
            "p_market": np.clip(primary["ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(primary["p_mod_oos"].to_numpy(float), 0.005, 0.995),
            "p_close": np.clip(primary["mid_close"].to_numpy(float), 0.005, 0.995),
            "date": primary["slate_date"].astype(str).to_numpy(),
            "gid": primary["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["variant"] = variant
        fsum["preds_rows"] = int(len(pdf))
        fsum["n_dates"] = int(primary["slate_date"].nunique())
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", TMP_PREDS,
               "--study-id", "FBQ-565", "--variant-id", variant,
               "--family", "fbq565_compound_rollover", "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar", "--no-log", "--out", TMP_EVAL]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: safe(met.get(k)) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "roi_post_fee", "brier_model"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", TMP_PREDS,
                    "--claimed", TMP_CLAIM, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons",
                          "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in tmp_paths:
            try:
                os.remove(pth)
            except Exception:
                pass
        for pth in glob.glob(os.path.join(HERE, "_fbq565_tmp_*")):
            try:
                os.remove(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction dumps deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# gates
# ---------------------------------------------------------------------------
def pass_cell(t):
    if t is None:
        return False
    cg, cd = t["ci_gid"], t["ci_date"]
    if cg[0] is None or cd[0] is None:
        return False
    return bool((t["est"] or 0) > 0 and cg[0] > 0 and cd[0] > 0 and
                (t.get("q_gid") or 1) <= 0.05 and (t.get("q_date") or 1) <= 0.05)


def attach_q_to_summaries(hist_summary, f3_summary, maker_rows, real_cells):
    tmap = {t["id"]: t for t in TESTS}
    for r in hist_summary:
        for metric in ("dBrier", "dLogLoss"):
            tid = r.get(f"id_{metric}")
            t = tmap.get(tid)
            if t:
                r[f"{metric}_q_gid"] = t.get("q_gid")
                r[f"{metric}_q_date"] = t.get("q_date")
                r[f"{metric}_holm_gid"] = t.get("holm_gid")
    for r in f3_summary:
        tid = f"F3|{r['group']}|{r['arm']}|taker_roi_ceil"
        t = tmap.get(tid)
        if t:
            r["roi_q_gid"] = t.get("q_gid")
            r["roi_q_date"] = t.get("q_date")
            r["roi_holm_gid"] = t.get("holm_gid")
        for metric in ("dBrier", "dLogLoss"):
            t2 = tmap.get(f"F3|{r['group']}|{r['arm']}|{metric}")
            if t2:
                r[f"{metric}_q_gid"] = t2.get("q_gid")
                r[f"{metric}_q_date"] = t2.get("q_date")
    for r in maker_rows:
        tid = f"MAKER|{r['arm']}|{r['posting']}|maker_roi_fill_ceil"
        t = tmap.get(tid)
        if t:
            r["roi_q_gid"] = t.get("q_gid")
            r["roi_q_date"] = t.get("q_date")
    for c in real_cells:
        if c.get("skipped"):
            continue
        for strat_name in ("ROLL2_SKIM35", "ROLL3_SKIM35"):
            t = tmap.get(f"SIM_REAL|{c['cell']}|{strat_name}_vs_FLAT25")
            if t and isinstance(c.get("deltas"), dict) and strat_name in c["deltas"]:
                c["deltas"][strat_name]["q_date"] = t.get("q_date")
                c["deltas"][strat_name]["holm_gid"] = t.get("holm_gid")


def compute_gates(f3cov, hist_summary, f3_summary, maker_rows, sim_real, sim_mech):
    tmap = {t["id"]: t for t in TESTS}
    hist_pass = []
    for model in HIST_MODELS:
        for group in HIST_GROUPS:
            for arm in HIST_ARMS:
                ok = True
                cells = {}
                for fold in ("F1", "F2"):
                    for metric in ("dBrier", "dLogLoss"):
                        tid = f"{model}|{fold}|{group}|{arm}|{metric}"
                        t = tmap.get(tid)
                        cells[f"{fold}_{metric}"] = {
                            "n": t["n"] if t else 0,
                            "est": t["est"] if t else None,
                            "ci_gid": t["ci_gid"] if t else None,
                            "q_gid": t.get("q_gid") if t else None,
                        }
                        if not pass_cell(t):
                            ok = False
                if ok:
                    hist_pass.append({"model": model, "group": group, "arm": arm,
                                      "cells": cells})
    f3_taker_pass, f3_maker_pass, f3_cal_pass = [], [], []
    for t in TESTS:
        if t["family"] == "FBQ565_F3_ROI" and pass_cell(t):
            if int(t["extra"].get("n_dates", 0)) >= MIN_ET_DATES and \
                    (t["ci_gid"][0] or 0) > 0 and (t.get("q_gid") or 1) <= 0.05:
                f3_taker_pass.append({
                    "group": t["extra"].get("group"), "arm": t["extra"].get("arm"),
                    "est": t["est"], "q_gid": t.get("q_gid"),
                    "n_dates": t["extra"].get("n_dates"), "n": t["n"]})
        if t["family"] == "FBQ565_F3_CAL" and pass_cell(t):
            f3_cal_pass.append({
                "group": t["extra"].get("group"), "arm": t["extra"].get("arm"),
                "metric": t["metric"], "est": t["est"], "q_gid": t.get("q_gid"),
                "n_dates": t["extra"].get("n_dates"), "n": t["n"]})
        if t["family"] == "FBQ565_F3_MAKER" and pass_cell(t):
            if int(t["extra"].get("n_dates", 0)) >= MIN_ET_DATES:
                f3_maker_pass.append({
                    "arm": t["extra"].get("arm"), "posting": t["extra"].get("posting"),
                    "est": t["est"], "q_gid": t.get("q_gid")})
    sim_pass = []
    for t in TESTS:
        if t["family"] in ("FBQ565_SIM_REAL",) and pass_cell(t):
            sim_pass.append({"id": t["id"], "est": t["est"], "q_gid": t.get("q_gid")})
    edge = bool(hist_pass and (f3_taker_pass or f3_maker_pass) and f3cov.get("gate_pass"))
    deploy = bool(hist_pass)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deploy else "NO EDGE")
    return {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deploy,
        "f3_coverage_gate": bool(f3cov.get("gate_pass")),
        "hist_pass_cells": hist_pass, "f3_taker_pass_cells": f3_taker_pass,
        "f3_cal_pass_cells": f3_cal_pass, "f3_maker_pass_cells": f3_maker_pass,
        "as_reduction_pass_cells": [],
        "sim_mechanism_pass_cells": sim_pass,
        "gate_definitions": {
            "EDGE": "F1 & F2 OOS beat B1_market_close on Brier+log-loss (clustered CI>0, BH q<=0.05) AND positive net-of-fee real-ask taker or 15+ date fill-conditional maker ROI on Dec-2026 F3 (clustered CI>0, BH q<=0.05)",
            "DEPLOYABLE_FIX": "Strictly beats B1_market_close / real Kalshi ask OOS on F1 & F2 Brier+log-loss with BH q<=0.05 (or 15+ date fill-conditional AS reduction)",
            "NO_EDGE": "otherwise",
        },
    }


def append_master_findings(res):
    g = res["gates"]
    cov = res["data_coverage"]
    f3c = cov["f3_coverage"]
    fp = cov["f3_panel"]
    hs = cov["hist_panel_counts"]
    mk = res["maker_sim"]
    simr = res["sim_real"]
    real_ok = [c for c in simr if not c.get("skipped")]
    lines = [
        f"- **FBQ-565** (Compounding Architecture: 2-Stage & 3-Stage Asymmetric Rollover Profit-Skim Ratchet vs Fractional-Kelly under exact Kalshi ceil fees): verdict **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}) — F1/F2 OOS beat B1_market_close cells={len(g['hist_pass_cells'])}; F3 taker ROI pass cells={len(g['f3_taker_pass_cells'])}; F3 coverage gate={g['f3_coverage_gate']}; B={B} gid/ET-date clustered.",
        f"- Data/guardrails: historical real-vig consensus_main rows={cov['hist_panel_rows']:,} (NBA={hs.get('NBA',0):,}, NHL={hs.get('NHL',0):,}, NFL={hs.get('NFL',0):,}; translated_main_fair used=0, banned rows available={cov['banned_sources_audit'].get('translated_main_fair_rows_available_banned',0):,}); F3 Dec-2026 real Kalshi asks: valid tickers={f3c['quote_time_log_valids_tickers']:,}/{f3c['quote_time_log_et_dates']} ET dates, settled legs={f3c['settled_tickers']:,}/{f3c['settled_et_dates']} ET dates, T-45 panel rows={fp['panel_rows']:,}/{fp['panel_dates']} dates, DNP excluded={fp['dnp_excluded_rows']:,}, spread<=0.05, exact ceil taker fee, Nov 28-29 excluded, zero SQLite opened.",
        f"- Creative PBP/DuckDB candidate variables (t2735u): NBA prior-10 player shot profile PBP rolling (rim/corner-3 share, PPS, ast-3PM, opp-defense PPS), NHL prior-10 PBP shot/chance rolling (goals/SOG/ICF/IFF/CF/PP share), NFL prior-5 PBP team pass-rate/RZ-TD/goal-line-rush/4th-down-go/EPA + opp EPA allowed; formal tests={res['formal_summary']['n_tests']}, BH<=0.05 gid={res['formal_summary']['bh_le_05_gid']}, Holm<=0.05 gid={res['formal_summary']['holm_le_05_gid']}.",
        f"- Compounding trajectories (discrete $10/$25/$100 tickets, exact ceil fees, B={SIM_B} ET-date clustered, start $2000): empirical real-F3 regime cells simulated={len(real_ok)}; non-skipped cells and counterfactual mechanism cells show skim-ratchet vs flat fractional-Kelly terminal-wealth and bust/drawdown profiles (report tables; counterfactual cells are mechanism-only, NOT market ROI/EDGE claims); maker sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet rows={mk.get('n_rows')}, dates={mk.get('n_dates')} (<15 diagnostic), maker pass cells={len(g['f3_maker_pass_cells'])}.",
        f"- Primary F3 frozen_evaluator variant={res['frozen_evaluator'].get('variant')} rows={res['frozen_evaluator'].get('preds_rows')} metrics={json.dumps(res['frozen_evaluator'].get('metrics', {}), default=str)} blind_recompute={(res.get('blind_recompute') or {}).get('result')}; temp prediction dumps deleted; report `{os.path.basename(OUT_MD)}` and metrics `{os.path.basename(OUT_JSON)}`; no live wiring/API/secrets/bets/git push.",
    ]
    with open(MASTER_MD, "a", encoding="utf-8") as fh:
        for ln in lines:
            fh.write(ln + "\n")
    return lines


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------
def write_report(res):
    g = res["gates"]
    cov = res["data_coverage"]
    f3c = cov["f3_coverage"]
    fp = cov["f3_panel"]
    L = []
    L.append("# FBQ-565 — Compounding Architecture: 2-Stage & 3-Stage Asymmetric Rollover (Profit-Skim Ratchet) vs Fractional-Kelly Under Exact Kalshi Ceil Fees")
    L.append("")
    L.append(f"- Study: **{STUDY}**; generated: {datetime.now().isoformat(timespec='seconds')}; seed: {SEED}; bootstrap B: {B} (trajectory bootstrap B: {SIM_B}).")
    L.append(f"- Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    L.append("")
    L.append("## 1. Data & coverage")
    L.append("")
    L.append(f"- F3 global audit: **{f3c['quote_time_log_valids_tickers']:,}** unique real-Kalshi tickers over **{f3c['quote_time_log_et_dates']}** ET dates "
             f"({f3c['quote_time_log_date_min']}..{f3c['quote_time_log_date_max']}); settled legs **{f3c['settled_tickers']:,}** over **{f3c['settled_et_dates']}** ET dates; "
             f"15+ date / 23k+ leg gate=**{f3c['gate_pass']}**.")
    L.append(f"- F3 T-45 nearest snapshot panel (both sides, real asks, spread<=0.05, DNP excluded, Nov 28-29 excluded): rows=**{fp['panel_rows']:,}**, "
             f"tickers={fp['panel_tickers']:,}, ET dates=**{fp['panel_dates']}** ({fp['panel_date_min']}..{fp['panel_date_max']}), "
             f"DNP excluded rows={fp['dnp_excluded_rows']:,} (NBA pairs={fp['dnp_nba_pairs']}, NHL pairs={fp['dnp_nhl_pairs']}), model_p present rate={fmt(fp.get('model_p_present_rate'),3)}.")
    L.append(f"- Corporate/guardrail audit: zero `translated_main_fair` rows used (available banned rows={cov['banned_sources_audit'].get('translated_main_fair_rows_available_banned',0):,}); "
             "real-vig consensus_main historical closes and real Kalshi asks only; zero SQLite files opened (all derived parquet/csv/json/jsonl/pkl); "
             "ET `slate_date` UTC->America/New_York everywhere; maker claims use `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (raw shadow_quotes.db not touched).")
    L.append(f"- Historical F1/F2 real-vig consensus close panel rows=**{cov['hist_panel_rows']:,}**: "
             f"NBA={cov['hist_panel_counts'].get('NBA',0):,}, NHL={cov['hist_panel_counts'].get('NHL',0):,}, NFL={cov['hist_panel_counts'].get('NFL',0):,}; "
             f"fold gid overlaps={sorted(set(m['gid_overlap'] for m in cov['hist_fold_meta'].values()))}.")
    L.append("- Creative pre-tip PBP/DuckDB candidate variables (t2735u): NBA prior-10 player shot-profile rolling from `ppa001_features.parquet` "
             "(rim share, corner-3 share, PPS, assisted-3PM share, opponent-defense PPS); NHL prior-10 PBP shot/chance rolling from `fs_nhl_dataset.parquet` "
             "(goals, SOG, ICF, IFF, CF, PP share); NFL prior-5 team PBP rolling from play-by-play (pass rate, red-zone TD rate, goal-line rush share, "
             "4th-down go rate, EPA/play) plus opponent EPA allowed. All are strictly prior-game (shifted) features.")
    L.append("")
    L.append("## 2. Historical F1/F2 OOS vs B1_market_close (real-vig consensus close)")
    L.append("")
    L.append("dBrier/dLogLoss > 0 means model beats B1_market_close. Full formal cells are in the metrics JSON.")
    L.append("")
    L.append("| fold | group | model | arm | n | dBrier | dBrier CI(gid) | dLogLoss | q_gid(Brier) |")
    L.append("|---|---|---|---|---:|---:|---|---:|---:|")
    for r in res["hist_summary"]:
        ci = r.get("dBrier_ci_gid", [None, None])
        L.append(f"| {r['fold']} | {r['group']} | {r['model']} | {r['arm']} | {r['n']} | "
                 f"{fmt(r.get('dBrier'),5)} | [{fmt(ci[0],5)},{fmt(ci[1],5)}] | "
                 f"{fmt(r.get('dLogLoss'),5)} | {fmt(r.get('dBrier_q_gid'),3)} |")
    if not res["hist_summary"]:
        L.append("| - | - | - | - | 0 | n/a | n/a | n/a | n/a |")
    L.append("")
    ne = cov.get("nfl_expanding_2020_2025", {})
    if ne.get("folds"):
        L.append("NFL full multi-season chronological expanding WF folds 2020/2021-2025 (descriptive only; no prop market price exists for 2020-2022):")
        L.append("")
        L.append("| test_season | train_seasons | n_train | n_test | dBrier vs train mean | dLogLoss vs train mean |")
        L.append("|---|---|---:|---:|---:|---:|")
        for r in ne["folds"]:
            L.append(f"| {r['test_season']} | {','.join(str(x) for x in r['train_seasons'])} | "
                     f"{r['n_train']} | {r['n_test']} | {fmt(r.get('dBrier_vs_train_mean'),5)} | "
                     f"{fmt(r.get('dLogLoss_vs_train_mean'),5)} |")
        L.append("")
    L.append("## 3. F3 Dec-2026 OOS real-ask arms (expanding date WF, exact ceil fee, DNP excluded)")
    L.append("")
    wf = cov.get("f3_expanding_wf", {})
    L.append(f"- Expanding date-by-date WF fits={wf.get('n_fit_dates')} (initial 2 ET dates warm-up); OOS rows={cov.get('f3_oos_rows',0):,} over {cov.get('f3_oos_dates',0)} ET dates.")
    L.append("")
    L.append("| group | arm | n | dates | hit | mean ask | taker ROI ceil | ROI CI(gid) | q_gid | dBrier | dLogLoss |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in res["f3_summary"]:
        ci = r.get("roi_ci_gid", [None, None])
        L.append(f"| {r['group']} | {r['arm']} | {r['n']} | {r['n_dates']} | {fmt(r.get('hit'),4)} | "
                 f"{fmt(r.get('mean_ask'),4)} | {fmt(r.get('roi_taker_ceil'),4)} | "
                 f"[{fmt(ci[0],4)},{fmt(ci[1],4)}] | {fmt(r.get('roi_q_gid'),3)} | "
                 f"{fmt(r.get('dBrier'),5)} | {fmt(r.get('dLogLoss'),5)} |")
    if not res["f3_summary"]:
        L.append("| - | - | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
    L.append("")
    L.append("## 4. Compounding architecture trajectories (discrete $10/$25/$100 tickets, exact ceil fees, start $2000)")
    L.append("")
    L.append("Strategies: FLAT_KELLY_25/50 = fractional Kelly per leg with no rollover; ROLL2/ROLL3_SKIMxx = 2-stage or 3-stage full-payout rollover "
             "ladders per ET slate date, banking (skimming) 25%/35%/50% of each winning ladder's net profit into a never-decreased floor account "
             "while the remainder stays in the working bankroll (asymmetric: loss capped at stage-1 stake; only winning ladders skim). "
             "Bootstrap resamples ET slate dates with replacement (B=" + str(SIM_B) + ").")
    L.append("")
    L.append("### 4a. Empirical real-F3 nominal +2%..+6% net-EV regime cells (descriptive; no verified positive edge found)")
    L.append("")
    L.append("| cell | n_legs | dates | hit | mean ask | legs ROI ceil | strategy | median terminal wealth | p05 terminal | bust rate | median max DD | median floor | delta vs FLAT25 CI | q_date |")
    L.append("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|")
    any_real = False
    for c in res["sim_real"]:
        if c.get("skipped"):
            L.append(f"| {c['cell']} | {c.get('n_rows',0)} | n/a | n/a | n/a | n/a | skipped | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
            continue
        any_real = True
        for name, _ in STRATS:
            s = c["summary"][name]
            dci = c["deltas"].get(name, {}).get("delta_ci95", [None, None]) if name != "FLAT_KELLY_25" else [None, None]
            qd = c["deltas"].get(name, {}).get("q_date") if name != "FLAT_KELLY_25" else None
            L.append(f"| {c['cell']} | {c['n_legs']} | {c['n_dates']} | {fmt(c.get('hit_rate'),3)} | "
                     f"{fmt(c.get('mean_ask'),3)} | {fmt(c.get('roi_legs_ceil'),3)} | {name} | "
                     f"{fmt(s.get('terminal_total_med'),1)} | {fmt(s.get('terminal_total_p05'),1)} | "
                     f"{fmt(s.get('bust_rate'),3)} | {fmt(s.get('max_drawdown_med'),3)} | "
                     f"{fmt(s.get('floor_med'),1)} | [{fmt(dci[0],1)},{fmt(dci[1],1)}] | {fmt(qd,3)} |")
    if not any_real:
        L.append("| none | 0 | 0 | n/a | n/a | n/a | - | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
    L.append("")
    L.append("### 4b. Counterfactual mechanism simulation (exact ceil fees; clearly NOT a market ROI/EDGE claim)")
    L.append("")
    L.append("Asks drawn from actual F3 OOS ask distribution per band; p_true = cost*(1+EV) so the simulated leg set has a known +2/+4/+6% net-of-fee EV before outcome noise; "
             "24 synthetic ET dates x 8 legs, B=" + str(SIM_B) + " ET-date bootstrap.")
    L.append("")
    L.append("| cell | n_legs | dates | mean ask | strategy | median terminal wealth | p05 terminal | bust rate | median max DD | median floor | delta vs FLAT25 CI | q_date |")
    L.append("|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|")
    for c in res["sim_mech"]:
        for name, _ in STRATS:
            s = c["summary"][name]
            dci = c["deltas"].get(name, {}).get("delta_ci95", [None, None]) if name != "FLAT_KELLY_25" else [None, None]
            L.append(f"| {c['cell']} | {c['n_legs']} | {c['n_dates']} | {fmt(c.get('mean_ask'),3)} | {name} | "
                     f"{fmt(s.get('terminal_total_med'),1)} | {fmt(s.get('terminal_total_p05'),1)} | "
                     f"{fmt(s.get('bust_rate'),3)} | {fmt(s.get('max_drawdown_med'),3)} | "
                     f"{fmt(s.get('floor_med'),1)} | [{fmt(dci[0],1)},{fmt(dci[1],1)}] | n/a |")
    if not res["sim_mech"]:
        L.append("| none | 0 | 0 | n/a | - | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
    L.append("")
    L.append("## 5. Maker fill-conditional simulation (shadow_sim.parquet; diagnostic)")
    L.append("")
    mk = res["maker_sim"]
    L.append(f"- source={mk.get('source')}; rows={mk.get('n_rows')}; tickers={mk.get('n_tickers')}; dates={mk.get('n_dates')} "
             f"(<15 dates diagnostic only={mk.get('diagnostic_only_lt15_dates')}).")
    L.append("")
    L.append("| arm | posting | n | filled | fill rate | y_all | y_fill | adverse vs all | maker ROI fill | ROI CI(gid) |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in res["maker_summary"]:
        ci = r.get("roi_ci_gid", [None, None])
        L.append(f"| {r['arm']} | {r['posting']} | {r['n']} | {r['n_filled']} | {fmt(r.get('fill_rate'),3)} | "
                 f"{fmt(r.get('y_all'),4)} | {fmt(r.get('y_fill'),4)} | {fmt(r.get('adverse_vs_all'),4)} | "
                 f"{fmt(r.get('maker_roi_fill_ceil'),4)} | [{fmt(ci[0],4)},{fmt(ci[1],4)}] |")
    if not res["maker_summary"]:
        L.append("| - | - | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a |")
    L.append("")
    L.append("## 6. Multiplicity & gates")
    L.append("")
    fs = res["formal_summary"]
    L.append(f"- Formal tests={fs['n_tests']} (hist + F3 ROI/calibration + maker + trajectory mechanism), B={B} game- and ET-date clustered bootstrap; "
             f"BH<=0.05 gid={fs['bh_le_05_gid']}, BH<=0.05 date={fs['bh_le_05_date']}, Holm<=0.05 gid={fs['holm_le_05_gid']}.")
    L.append(f"- **EDGE gate -> {'PASS' if g['EDGE'] else 'FAIL'}**; **DEPLOYABLE FIX gate -> {'PASS' if g['DEPLOYABLE_FIX'] else 'FAIL'}**.")
    L.append("- Verified positive-edge regime audit: F3 taker ROI pass cells (CI>0, 15+ dates, BH q<=0.05)="
             f"{len(g['f3_taker_pass_cells'])}; F1/F2 beat-B1_market_close cells={len(g['hist_pass_cells'])}. "
             "Because no edge survives vs B1_market_close, the compounding-architecture comparison in Section 4 is a mechanism study, not an EDGE claim.")
    L.append("")
    L.append("## 7. Frozen evaluator + blind recompute")
    L.append("")
    fe = res["frozen_evaluator"]
    L.append(f"- Primary F3 variant `{fe.get('variant')}` rows={fe.get('preds_rows')} dates={fe.get('n_dates')}; "
             f"metrics={json.dumps(fe.get('metrics', {}), default=str)}; error={fe.get('error')}.")
    L.append(f"- blind_recompute={json.dumps(sanitize(res.get('blind_recompute')), default=str)}. Temporary prediction dumps were deleted after the run.")
    L.append("")
    L.append("## 8. Limitations & disclosures")
    L.append("")
    for lim in res["limitations"]:
        L.append(f"- {lim}")
    L.append("- Zero SQLite files were opened; zero live wiring/APIs/secrets/bets; no git commit or push.")
    L.append("")
    L.append("## 9. Artifacts")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{os.path.basename(SCRIPT)}`")
    L.append(f"- Report: `research/freebuff_runs/{os.path.basename(OUT_MD)}`")
    L.append(f"- Metrics: `research/freebuff_runs/{os.path.basename(OUT_JSON)}`")
    L.append("- Findings append: `research/freebuff_runs/MASTER_FINDINGS.md`")
    L.append("- Shared read-only inputs: `research/freebuff_runs/maker_fill_simulator.py`, "
             "`research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/fs_nba_base.parquet`, "
             "`research/freebuff_runs/fs_nhl_contracts_features.parquet`, `research/freebuff_runs/fs_nfl_contracts_features.parquet`, "
             "`research/freebuff_runs/fs_nfl_dataset.parquet`, `research/freebuff_runs/fs_nhl_dataset.parquet`, "
             "`research/freebuff_runs/ppa001_cache/ppa001_features.parquet`, "
             "`research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv`, "
             "`research/forward_tracker/results.jsonl`.")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start smoke={SMOKE} B={B} SIM_B={SIM_B}")
    gchk = guard_no_overwrite()
    if not gchk["ok"]:
        raise SystemExit("NO-OVERWRITE GUARD: target report/json/script is git-tracked; aborting.")
    banned_audit = audit_banned_sources()
    results_df, res_rows, res_settled = load_results_df()
    f3_cov = audit_f3_coverage(results_df, res_rows, res_settled)

    # historical F1/F2 panels
    steam137 = load_steam137()
    nba_pbp_prior = _load_nba_pbp_prior()
    log(f"NBA PBP prior features rows={len(nba_pbp_prior):,}")
    nhl_pbp_prior = _load_nhl_pbp_prior()
    log(f"NHL PBP prior features rows={len(nhl_pbp_prior):,}")
    nfl_off, nfl_def = _load_nfl_pbp_prior()
    log(f"NFL PBP prior features off={len(nfl_off):,} def={len(nfl_def):,}")
    hist_nba = add_hist_interactions(build_hist_nba(steam137, nba_pbp_prior))
    hist_nhl = add_hist_interactions(build_hist_nhl(steam137, nhl_pbp_prior))
    hist_nfl = add_hist_interactions(build_hist_nfl(steam137, nfl_off, nfl_def))
    hist_df = pd.concat([hist_nba, hist_nhl, hist_nfl], ignore_index=True)
    hist_counts = {
        "NBA": int(len(hist_nba)), "NHL": int(len(hist_nhl)),
        "NFL": int(len(hist_nfl)), "ALL": int(len(hist_df)),
        "NBA_seasons": hist_nba["season"].value_counts().sort_index().to_dict(),
        "NHL_seasons": hist_nhl["season"].value_counts().sort_index().to_dict(),
        "NFL_seasons": hist_nfl["season"].value_counts().sort_index().to_dict(),
    }
    log(f"historical panel rows={len(hist_df):,} {hist_counts['NBA']}/{hist_counts['NHL']}/{hist_counts['NFL']}")
    hist_summary, fold_meta = run_hist_models(hist_df)
    nfl_exp = run_nfl_expanding_2020()

    # F3 panel & OOS model
    f3_panel_raw = fetch_f3_panel()
    f3_panel, f3_panel_cov = build_f3_features(f3_panel_raw, results_df)
    f3_wf, wf_meta = run_f3_expanding_wf(f3_panel, F3_FEATS)
    te = f3_wf[f3_wf["p_mod_oos"].notna()].copy().reset_index(drop=True)
    log(f"F3 OOS rows={len(te):,} dates={te['slate_date'].nunique()} fits={wf_meta['n_fit_dates']}")
    f3_cov["oos_rows"] = int(len(te))
    f3_cov["oos_dates"] = int(te["slate_date"].nunique()) if len(te) else 0
    f3_summary = eval_f3_arms(te)
    sim_real, sim_mech = run_compounding_sim(te)
    maker_audit, maker_rows = run_maker_sim(te)
    frozen, blind = run_frozen_eval(te)
    apply_multiplicity()
    attach_q_to_summaries(hist_summary, f3_summary, maker_rows, sim_real)
    gates = compute_gates(f3_cov, hist_summary, f3_summary, maker_rows, sim_real, sim_mech)

    limitations = [
        "Compounding strategy architecture changes staking/rollover only, not the probability model: it cannot beat B1_market_close OOS on Brier/log-loss unless the underlying signal does, so the EDGE/DEPLOYABLE gate is decided by the F1/F2 OOS model-vs-market cells and F3 real-ask ROI.",
        "Historical F1/F2 panels use real-vig consensus closing probabilities (fs_nba_base nv_over; fs_nhl/fs_nfl contracts_features market_p); they are consensus closes, not executable Kalshi asks, so historical ROI is not claimed. F3 Dec-2026 uses real Kalshi asks with spread<=0.05, exact ceil taker fee, DNP excluded.",
        "F3 expanding date-by-date WF uses the earliest two settled ET dates as warm-up (expanding train, strict chronological test by ET slate_date); no date appears in both train and test.",
        "F3 DNP exclusion relies on box-score player-name matching (data/raw box score JSONs converted UTC->ET); NCAAB team markets (totals/spreads/games) have no player DNP filter.",
        "Compounding trajectories use discrete dollar tickets drawn from $10/$25/$100 tiers (target = kappa * Kelly fraction of working bankroll quantized to nearest tier multiple), starting bankroll <redacted> exact Kalshi ceil taker fees on each stage, and skim 25%/35%/50% of winning ladder net profit into a never-decreased floor account. Ladders are formed per ET slate date from chronologically sorted selected legs; row counts > 400 per cell are chronologically subsampled to 400 legs for trajectory compute.",
        "Real-F3 empirical +2%..+6% net-EV regime cells are nominal (model prob vs cost) regime selections; because no model beats B1_market_close, they are mechanism inputs, not verified positive-edge regimes. Counterfactual mechanism simulations inject a known EV and are explicitly NOT market ROI/EDGE claims.",
        "Maker fill-conditional simulation uses fbq404_work/shadow_sim.parquet covering 10 ET dates (<15), strict min ask<=L fill rule, maker fee ceil(0.0175*p*(1-p)*100)/100, adverse selection priced; maker cells are diagnostic only and cannot satisfy the 15+ ET-date gate.",
        "NFL full 2020-2025 chronological expanding WF is descriptive only (no prop market price exists for 2020-2022 in allowed inputs).",
        "Local DuckDB/NumPy/SciPy/sklearn compute only; zero translated_main_fair rows; zero SQLite opened; zero live wiring or trading API calls.",
    ]
    output = {
        "study": STUDY, "generated": datetime.now().isoformat(timespec="seconds"),
        "seed": SEED, "bootstrap_B": B, "sim_bootstrap_B": SIM_B,
        "data_coverage": {
            "banned_sources_audit": banned_audit,
            "f3_coverage": f3_cov,
            "f3_panel": f3_panel_cov,
            "f3_expanding_wf": wf_meta,
            "f3_oos_rows": int(len(te)),
            "f3_oos_dates": int(te["slate_date"].nunique()) if len(te) else 0,
            "hist_panel_counts": hist_counts,
            "hist_panel_rows": int(len(hist_df)),
            "hist_fold_meta": fold_meta,
            "nfl_expanding_2020_2025": nfl_exp,
        },
        "feature_groups": {
            "models": {k: v for k, v in HIST_FEATS.items()},
            "hist_arms": HIST_ARMS, "f3_arms": F3_ARMS,
            "creative_pbp_candidate_vars_t2735u": PBP_CAND,
            "B1_market_close": "F1/F2 real-vig consensus close probability (nv_over / market_p); F3 real Kalshi latest pre-tip mid",
            "compounding_strategies": {name: list(map(str, spec)) for name, spec in STRATS},
            "discrete_ticket_tiers_usd": [10, 25, 100],
        },
        "hist_summary": hist_summary,
        "f3_summary": f3_summary,
        "sim_real": sim_real,
        "sim_mech": sim_mech,
        "maker_sim": maker_audit,
        "maker_summary": maker_rows,
        "formal_tests": TESTS,
        "formal_summary": {
            "n_tests": len(TESTS),
            "bh_le_05_gid": int(sum(1 for t in TESTS if (t.get("q_gid") or 1) <= 0.05)),
            "bh_le_05_date": int(sum(1 for t in TESTS if (t.get("q_date") or 1) <= 0.05)),
            "holm_le_05_gid": int(sum(1 for t in TESTS if (t.get("holm_gid") or 1) <= 0.05)),
            "holm_le_05_date": int(sum(1 for t in TESTS if (t.get("holm_date") or 1) <= 0.05)),
        },
        "gates": gates,
        "frozen_evaluator": frozen,
        "blind_recompute": blind,
        "limitations": limitations,
    }
    output = sanitize(output)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(output, fh, separators=(",", ":"), allow_nan=False)
    md = write_report(output)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(md)
    log(f"wrote {OUT_JSON} and {OUT_MD}")
    if SMOKE:
        print(f"FBQ-565 SMOKE DONE verdict={gates['verdict']} formal_tests={len(TESTS)} "
              f"runtime={time.time()-T0:.1f}s", flush=True)
        return
    try:
        vr = subprocess.run(["python3", VERIFY, OUT_MD, "--json"], capture_output=True, text=True)
        verify_res = {"returncode": vr.returncode, "stdout_tail": (vr.stdout or "")[-800:]}
        log(f"verify_study_evidence returncode={vr.returncode}")
    except Exception as e:
        verify_res = {"returncode": -1, "error": str(e)}
    output["verify_study_evidence"] = verify_res
    output = sanitize(output)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(output, fh, separators=(",", ":"), allow_nan=False)
    try:
        existing = open(MASTER_MD, encoding="utf-8").read() if os.path.exists(MASTER_MD) else ""
    except Exception:
        existing = ""
    if "**FBQ-565**" not in existing and verify_res.get("returncode") == 0:
        append_master_findings(output)
        log("appended 5-line summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS append skipped (already present or verifier not PASS)")
    print(f"FBQ-565 DONE verdict={gates['verdict']} EDGE={gates['EDGE']} "
          f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} hist_pass={len(gates['hist_pass_cells'])} "
          f"f3_taker_pass={len(gates['f3_taker_pass_cells'])} formal_tests={len(TESTS)} "
          f"f3_dates={f3_cov['settled_et_dates']} f3_legs={f3_cov['settled_tickers']} "
          f"oos_dates={output['data_coverage']['f3_oos_dates']} runtime={time.time()-T0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
