#!/usr/bin/env python3
"""XRES-036: NBA Halftime Live-Total Middle Corridor & Asymmetric 2H Under Weighting (Walk-Forward).

Research-only study. Strictly read-only on all databases (sqlite URI mode=ro).
Writes only inside research/freebuff_runs/.
"""
import glob
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd
from scipy import stats as sstats

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "xres036_nba_halftime_live_total_middle_corridor"
JSON_PATH = os.path.join(RUN, STEM + ".json")
MD_PATH = os.path.join(RUN, STEM + ".md")
EVAL_SUMMARY_PATH = os.path.join(RUN, "xres036_frozen_eval_summary.json")
WORK = os.path.join(RUN, "xres036_work")
PRED_OBS = os.path.join(WORK, "xres036_obs_live_under_preds.csv")
PRED_MOD = os.path.join(WORK, "xres036_modeled_oos_under_preds.csv")
FROZEN_EVAL = os.path.join(RUN, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(RUN, "blind_recompute.py")
VERIFY_SCRIPT = os.path.join(RUN, "verify_study_evidence.py")
MAKER_SIM_PATH = os.path.join(RUN, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(RUN, "fbq404_work", "shadow_sim.parquet")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
HIST_PKL = os.path.join(RUN, "slq059_work", "hist.pkl")
DB = os.path.join(ROOT, "data", "game_lines.db")
QUOTE_LOG_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SLIM_GLOB = os.path.join(ROOT, "data", "nba_factors", "summary_slim", "*.json")
V2_GLOB = os.path.join(ROOT, "data", "raw", "nba_v2", "summary", "*.json")
FWD_NEW_FILES = [
    os.path.join(ROOT, "research", "live_game", "forward", "ladder_2026-12-10", "ladder_rows_A_batch_aligned.jsonl.gz"),
    os.path.join(ROOT, "research", "live_game", "forward", "ladder_2026-12-15", "candle_grid_rows.jsonl.gz"),
    os.path.join(ROOT, "research", "live_game", "forward", "dec16_2026-12-16", "dec16_rows_spread_total.jsonl.gz"),
    os.path.join(ROOT, "research", "live_game", "forward", "dec17_22_2026-12-22", "dec17_22_rows_spread_total.jsonl.gz"),
    os.path.join(ROOT, "research", "live_game", "forward", "dec23_2026-12-23", "dec23_rows_spread_total.jsonl.gz"),
]
FWD_V1_FILE = os.path.join(ROOT, "research", "live_game", "forward", "2026-12-09", "v1_forward_rows.jsonl.gz")

SEED = 2026036
B_BOOT = 2000
THRESHOLDS = [8, 10, 12, 15, 18]
CAPS = [1.03, 1.05, 1.07]
SLIPS = [0, 1, 2, 3]
FEE_TAKER = 0.07
FEE_MAKER_STD = 0.0
FEE_MAKER_FEE = 0.0175
T0 = time.time()


def log(msg):
    print(f"[XRES-036 {time.time() - T0:6.1f}s] {msg}", flush=True)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def fee_amt(p, contracts=1.0, rate=FEE_TAKER):
    """Kalshi order fee in dollars: ceil(rate * C * P * (1-P) * 100) / 100."""
    if p is None or not np.isfinite(p):
        return 0.0
    p = float(min(max(p, 0.0), 1.0))
    return math.ceil(rate * float(contracts) * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def am_to_prob(a):
    a = np.asarray(a, dtype=float)
    out = np.where(a < 0, (-a) / ((-a) + 100.0), 100.0 / (a + 100.0))
    out = np.where(np.isfinite(a), out, np.nan)
    return out


def fmt(x, nd=4, pct=False):
    if x is None:
        return "n/a"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not np.isfinite(v):
        return "n/a"
    if pct:
        return f"{v * 100:.{nd}f}%"
    return f"{v:.{nd}f}"


def clean_val(x):
    if isinstance(x, dict):
        return {str(k): clean_val(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean_val(v) for v in x]
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return v if math.isfinite(v) else None
    if x is pd.NA or x is pd.NaT:
        return None
    return x


def t_fit_residual(resid):
    r = np.asarray(resid, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < 30:
        return 0.0, 12.0, 8.0
    mu = float(np.mean(r))
    sd = float(np.std(r))
    if not np.isfinite(sd) or sd <= 1e-6:
        sd = 1.0
    best = None
    for df in (3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 25.0):
        ll = float(np.sum(sstats.t.logpdf(r, df, loc=mu, scale=sd)))
        if best is None or ll > best[0]:
            best = (ll, df)
    return mu, sd, float(best[1])


def t_cdf(x, mu, sd, df):
    return sstats.t.cdf((np.asarray(x, dtype=float) - mu) / sd, df)


def ols_full(df, ycol, xcols):
    d = df[[ycol] + xcols].dropna().copy()
    n = len(d)
    if n <= len(xcols) + 1:
        return None
    X = np.column_stack([np.ones(n)] + [d[c].to_numpy(float) for c in xcols])
    y = d[ycol].to_numpy(float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = X @ beta
    resid = y - pred
    k = X.shape[1]
    s2 = float((resid ** 2).sum() / max(n - k, 1))
    try:
        se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * s2)
    except Exception:
        se = np.full(k, np.nan)
    sst = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - float((resid ** 2).sum()) / sst if sst > 0 else None
    return {
        "n": int(n),
        "features": ["intercept"] + list(xcols),
        "beta": [float(v) for v in beta],
        "se": [float(v) for v in se],
        "r2": float(r2) if r2 is not None else None,
        "rmse": float(np.sqrt(np.mean(resid ** 2))),
        "mae": float(np.mean(np.abs(resid))),
        "bias_pred_minus_actual": float(np.mean(pred - y)),
        "resid": resid,
        "pred": pred,
    }


def ece_bins(y, p, nbins=10):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    m = np.isfinite(y) & np.isfinite(p)
    y = y[m]
    p = np.clip(p[m], 0.0, 1.0)
    if len(y) == 0:
        return None, []
    edges = np.linspace(0.0, 1.0, nbins + 1)
    bins = np.clip(np.digitize(p, edges[1:-1]), 0, nbins - 1)
    ece = 0.0
    rows = []
    for b in range(nbins):
        mask = bins == b
        n = int(mask.sum())
        if n == 0:
            rows.append({"bin": b, "lo": float(edges[b]), "hi": float(edges[b + 1]), "n": 0,
                         "mean_pred": None, "mean_y": None})
            continue
        mp = float(p[mask].mean())
        my = float(y[mask].mean())
        ece += (n / len(y)) * abs(mp - my)
        rows.append({"bin": b, "lo": float(edges[b]), "hi": float(edges[b + 1]), "n": n,
                     "mean_pred": mp, "mean_y": my})
    return float(ece), rows


def prob_scores(y, p):
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    m = np.isfinite(y) & np.isfinite(p)
    y, p = y[m], p[m]
    if len(y) == 0:
        return None
    ece, bins = ece_bins(y, p)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(np.clip(p, 1e-9, 1 - 1e-9)) + (1 - y) * np.log(np.clip(1 - p, 1e-9, 1 - 1e-9))))
    base = float(np.mean(y))
    brier_base = float(np.mean((base - y) ** 2))
    if np.std(p) > 1e-12:
        X = np.column_stack([np.ones(len(p)), p])
        b = np.linalg.lstsq(X, y, rcond=None)[0]
        cal_int, cal_slope = float(b[0]), float(b[1])
    else:
        cal_int, cal_slope = None, None
    return {
        "n": int(len(y)),
        "brier": brier,
        "brier_base_rate": brier_base,
        "brier_skill_vs_base": float(1.0 - brier / brier_base) if brier_base > 0 else None,
        "log_loss": ll,
        "ece_10bin": ece,
        "mean_pred": float(p.mean()),
        "mean_y": float(y.mean()),
        "calibration_intercept_ols": cal_int,
        "calibration_slope_ols": cal_slope,
        "bins": bins,
    }


def boot_ci(net, cost, clusters, B, seed):
    net = np.asarray(net, dtype=float)
    cost = np.asarray(cost, dtype=float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    K = int(len(uniq))
    if K < 2 or len(net) < 2:
        return None
    ns = np.bincount(codes, weights=net, minlength=K).astype(float)
    cs = np.bincount(codes, weights=cost, minlength=K).astype(float)
    rng = np.random.default_rng(int(seed))
    pick = rng.integers(0, K, size=(int(B), K))
    num = ns[pick].sum(axis=1)
    den = cs[pick].sum(axis=1)
    ok = den > 0
    rois = num[ok] / den[ok]
    if len(rois) < 10:
        return None
    lo, hi = np.percentile(rois, [2.5, 97.5])
    p = float((np.sum(rois <= 0.0) + 1) / (len(rois) + 1))
    return [float(lo), float(hi), p, int(K)]


def bh_qvalues(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    out = np.full(n, np.nan)
    if n == 0:
        return out
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out[order] = np.clip(ranked, 0.0, 1.0)
    return out


# ---------------------------------------------------------------------------
# Data loaders (strictly read-only)
# ---------------------------------------------------------------------------
def audit_coverage():
    files = sorted(glob.glob(QUOTE_LOG_GLOB))
    con = duckdb.connect()
    farr = "[" + ",".join("'" + f + "'" for f in files) + "]"
    q = f"""
    SELECT count(DISTINCT ticker) AS n_legs,
           count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS n_et_dates,
           min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dmin,
           max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS dmax
    FROM read_parquet({farr}, union_by_name=true)
    WHERE game_start_utc >= '2026-12-01' AND game_start_utc < '2027-01-02'
    """
    row = con.sql(q).fetchall()[0]
    con.close()
    n_rows_res = 0
    n_settled = 0
    settled_dates = set()
    for line in open(RESULTS_PATH):
        try:
            d = json.loads(line)
        except Exception:
            continue
        n_rows_res += 1
        t = str(d.get("ticker", ""))
        r = str(d.get("result", "")).lower()
        st = str(d.get("status", "")).lower()
        if r in ("yes", "no") and st in ("finalized", "determined", ""):
            n_settled += 1
            m = re.search(r"-(\d{2}[A-Z]{3}\d{2})", t)
            if m:
                try:
                    settled_dates.add(datetime.strptime(m.group(1), "%y%b%d").strftime("%Y-%m-%d"))
                except Exception:
                    pass
    cov = {
        "quote_time_log": {"n_files": len(files), "unique_legs": int(row[0]),
                           "et_dates": int(row[1]), "date_min": str(row[2]), "date_max": str(row[3])},
        "results_jsonl": {"n_rows": n_rows_res, "n_settled_binary": n_settled,
                          "unique_settled_dates": len(settled_dates)},
        "full_f3_coverage_gate": bool(row[1] >= 15 and row[0] >= 23000 and len(settled_dates) >= 15),
    }
    try:
        legs = pd.read_parquet(LEGS_PATH, columns=["sport", "price_source", "fair", "ask"])
        nba = legs[legs["sport"] == "NBA"]
        cov["fs_parlay_legs_audit"] = {
            "nba_rows": int(len(nba)),
            "price_source_counts": {str(k): int(v) for k, v in nba["price_source"].value_counts().items()},
            "translated_main_fair_used": 0,
        }
        del legs
    except Exception as e:
        cov["fs_parlay_legs_audit"] = {"error": f"{type(e).__name__}: {e}"}
    log(f"coverage gate: quote legs={cov['quote_time_log']['unique_legs']:,}, "
        f"ET dates={cov['quote_time_log']['et_dates']}, gate={cov['full_f3_coverage_gate']}")
    return cov


def _new_half():
    return {ha: {"fga": 0, "tpa": 0, "tpm": 0, "fta": 0, "oreb": 0, "tov": 0} for ha in ("home", "away")}


def _acc_text_half(st, ha, tl, x):
    if "turnover" in tl:
        st[ha]["tov"] += 1
    if "offensive rebound" in tl:
        st[ha]["oreb"] += 1
    if "free throw" in tl:
        st[ha]["fta"] += 1
        return
    if any(w in tl for w in ["rebound", "turnover", "foul", "timeout", "substitution", "jumpball",
                             "violation", "ejection", "delay", "free throw", "challenge", "review"]):
        return
    if (" makes" in x) or (" misses" in x):
        st[ha]["fga"] += 1
        three = ("three point" in x) or ("3pt" in x) or ("3-point" in x)
        if three:
            st[ha]["tpa"] += 1
            if " makes" in x:
                st[ha]["tpm"] += 1


def parse_slim_halves():
    rows = []
    for f in sorted(glob.glob(SLIM_GLOB)):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        plays = o.get("plays") or []
        comps = o.get("competitors") or []
        if not plays or len(comps) != 2:
            continue
        ts = {}
        for c in comps:
            t = c.get("id") or (c.get("team") or {}).get("id")
            ha = c.get("homeAway")
            if t is not None and ha:
                ts[str(t)] = ha
        if len(ts) != 2:
            continue
        st = {"h1": _new_half(), "h2": _new_half()}
        for p in plays:
            try:
                pn = int(p.get("p"))
            except Exception:
                continue
            hh = "h1" if pn in (1, 2) else ("h2" if pn in (3, 4) else None)
            if hh is None:
                continue
            ha = ts.get(str(p.get("tm") if p.get("tm") is not None else ""), "")
            if not ha:
                continue
            _acc_text_half(st[hh], ha, str(p.get("t") or "").lower(), str(p.get("x") or "").lower())
        out = {"gid": str(o.get("id", ""))}
        for hh in ("h1", "h2"):
            tot = {k: sum(st[hh][ha][k] for ha in ("home", "away")) for k in st[hh]["home"]}
            poss = tot["fga"] + 0.44 * tot["fta"] - tot["oreb"] + tot["tov"]
            out[f"{hh}_3p"] = tot["tpm"] / tot["tpa"] if tot["tpa"] > 0 else np.nan
            out[f"{hh}_pace"] = poss
            out[f"{hh}_tpa"] = tot["tpa"]
        rows.append(out)
    return pd.DataFrame(rows)


def parse_v2_halves():
    rows = []
    for f in sorted(glob.glob(V2_GLOB)):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        hdr = o.get("header") or {}
        comp = ((hdr.get("competitions") or [{}])[0])
        comps = comp.get("competitors") or []
        plays = comp.get("plays") or o.get("plays") or []
        if len(comps) != 2 or not plays:
            continue
        ts = {}
        for c in comps:
            t = c.get("id") or (c.get("team") or {}).get("id")
            ha = c.get("homeAway")
            if t is not None and ha:
                ts[str(t)] = ha
        if len(ts) != 2:
            continue
        st = {"h1": _new_half(), "h2": _new_half()}
        for p in plays:
            try:
                pn = int((p.get("period") or {}).get("number"))
            except Exception:
                continue
            hh = "h1" if pn in (1, 2) else ("h2" if pn in (3, 4) else None)
            if hh is None:
                continue
            ha = ts.get(str((p.get("team") or {}).get("id") if p.get("team") else ""), "")
            if not ha:
                continue
            tl = str((p.get("type") or {}).get("text") or "").lower()
            x = str(p.get("text") or "").lower()
            pa = p.get("pointsAttempted")
            try:
                pa = int(pa) if pa is not None else 0
            except Exception:
                pa = 0
            if "turnover" in tl:
                st[hh][ha]["tov"] += 1
            if "offensive rebound" in tl:
                st[hh][ha]["oreb"] += 1
            if "free throw" in tl:
                st[hh][ha]["fta"] += 1
                continue
            if pa in (2, 3):
                st[hh][ha]["fga"] += 1
                if pa == 3:
                    st[hh][ha]["tpa"] += 1
                    if (" makes" in x) or bool(p.get("scoringPlay")):
                        st[hh][ha]["tpm"] += 1
        out = {"gid": str(hdr.get("id", ""))}
        for hh in ("h1", "h2"):
            tot = {k: sum(st[hh][ha][k] for ha in ("home", "away")) for k in st[hh]["home"]}
            poss = tot["fga"] + 0.44 * tot["fta"] - tot["oreb"] + tot["tov"]
            out[f"{hh}_3p"] = tot["tpm"] / tot["tpa"] if tot["tpa"] > 0 else np.nan
            out[f"{hh}_pace"] = poss
            out[f"{hh}_tpa"] = tot["tpa"]
        rows.append(out)
    return pd.DataFrame(rows)


def load_hist_and_oos():
    hist = pd.read_pickle(HIST_PKL)
    hist["gid"] = hist["gid"].astype(str)
    by_season = {}
    for s in ["2023-24", "2024-25", "2025-26"]:
        sub = hist[hist["season_label"] == s]
        by_season[s] = {
            "n_games": int(len(sub)),
            "with_total_line": int(sub["total_line"].notna().sum()),
            "with_1h_scores": int(sub["h1_home"].notna().sum()),
            "with_final_scores": int(sub["home_score"].notna().sum()),
        }
    h25 = hist[(hist["season_label"] == "2025-26") & hist["total_line"].notna() &
               hist["h1_home"].notna() & hist["h1_away"].notna() &
               hist["home_score"].notna() & hist["away_score"].notna()].copy()
    h25["slate_date"] = h25["date"].astype(str)
    h25["L_pre"] = h25["total_line"].astype(float)
    h25["s1h"] = (h25["h1_home"] + h25["h1_away"]).astype(float)
    h25["final_total"] = (h25["home_score"] + h25["away_score"]).astype(float)
    h25["h2"] = h25["final_total"] - h25["s1h"]

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=ON")
    ev = pd.read_sql_query(
        "SELECT event_key, game_date, source_event_id FROM game_events WHERE sport='NBA' AND season=2026", con)
    res = pd.read_sql_query(
        "SELECT event_key, home_score, away_score, h1_home, h1_away FROM game_results WHERE sport='NBA'", con)
    gl = pd.read_sql_query(
        "SELECT event_key, game_date, market, line, over_price, under_price, is_open, is_close, "
        "fetched_at, closing_status FROM game_lines WHERE sport='NBA' AND market='total'", con)
    con.close()
    gl["fetched_at"] = pd.to_datetime(gl["fetched_at"], errors="coerce", utc=True)
    gl["prio"] = gl["closing_status"].map({
        "observed_pregame": 3, "last_observed_pregame_within_15m": 4,
        "retrospective_close_timing_unverified": 2}).fillna(0)
    gl = gl.sort_values(["event_key", "is_close", "prio", "fetched_at"])
    last = gl.groupby("event_key").tail(1)
    ev["gid"] = ev["source_event_id"].astype(str)
    oos = ev.merge(res, on="event_key", how="left").merge(
        last[["event_key", "line", "over_price", "under_price", "closing_status", "is_close"]],
        on="event_key", how="left")
    oos = oos[oos["line"].notna() & oos["h1_home"].notna() & oos["h1_away"].notna() &
              oos["home_score"].notna() & oos["away_score"].notna()].copy()
    oos["slate_date"] = oos["game_date"].astype(str)
    oos["L_pre"] = oos["line"].astype(float)
    oos["s1h"] = (oos["h1_home"] + oos["h1_away"]).astype(float)
    oos["final_total"] = (oos["home_score"] + oos["away_score"]).astype(float)
    oos["h2"] = oos["final_total"] - oos["s1h"]
    meta = {
        "events_total": int(len(ev)),
        "events_with_results": int(ev["event_key"].isin(res["event_key"]).sum()),
        "oos_universe": int(len(oos)),
        "oos_dates": int(oos["slate_date"].nunique()),
        "oos_date_min": str(oos["slate_date"].min()),
        "oos_date_max": str(oos["slate_date"].max()),
        "closing_status_counts_selected": {str(k): int(v) for k, v in last["closing_status"].value_counts().items()},
        "oos_line_source": "game_lines.db DraftKings total (selected last observed pregame row per event)",
    }
    return hist, by_season, h25, oos, meta


def load_pregame_quotes():
    con = duckdb.connect()
    q = """
    WITH snap AS (
      SELECT game_id, MAX(snapshot_ts_utc) AS ts
      FROM read_parquet('""" + QUOTE_LOG_GLOB + """', union_by_name=true)
      WHERE sport='NBA' AND series='KXNBATOTAL' AND pregame=TRUE
      GROUP BY 1
    )
    SELECT q.game_id, q.line AS L_pre, q.yes_ask AS over_ask, q.no_ask AS pre_under_ask,
           q.game_start_utc, q.snapshot_ts_utc,
           CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date
    FROM read_parquet('""" + QUOTE_LOG_GLOB + """', union_by_name=true) q
    JOIN snap s ON q.game_id=s.game_id AND q.snapshot_ts_utc=s.ts
    WHERE q.sport='NBA' AND q.series='KXNBATOTAL' AND q.pregame=TRUE AND q.main_line_rank=1
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["game_id"] = df["game_id"].astype(str)
    df = df.sort_values(["game_id", "snapshot_ts_utc"]).drop_duplicates("game_id", keep="last")
    df["slate_date"] = df["et_date"].astype(str).str[:10]
    return df[["game_id", "L_pre", "over_ask", "pre_under_ask", "game_start_utc", "slate_date"]].copy()


def load_observed_live():
    con = duckdb.connect()
    arr = "[" + ",".join("'" + f + "'" for f in FWD_NEW_FILES) + "]"
    q = f"""
    WITH raw AS (
      SELECT event_id, line, ts, side, ask, period
      FROM read_json_auto({arr}, union_by_name=true)
      WHERE market='TOTAL' AND period=3
    ), first AS (SELECT event_id, MIN(ts) AS t0 FROM raw GROUP BY 1)
    SELECT r.event_id, r.line, r.side, MAX(r.ask) AS ask
    FROM raw r JOIN first f ON r.event_id=f.event_id AND r.ts=f.t0
    GROUP BY 1,2,3
    """
    qn = con.execute(q).fetchdf()
    piv = qn.pivot_table(index=["event_id", "line"], columns="side", values="ask", aggfunc="max").reset_index()
    piv.columns.name = None
    piv = piv.rename(columns={"YES": "ask_over", "NO": "ask_under"})
    piv = piv[piv["ask_over"].notna() & piv["ask_under"].notna() &
              (piv["ask_over"] > 0) & (piv["ask_over"] < 1) &
              (piv["ask_under"] > 0) & (piv["ask_under"] < 1)].copy()
    piv["mid"] = (1.0 - piv["ask_under"] + piv["ask_over"]) / 2.0
    piv["dist"] = (piv["mid"] - 0.5).abs()
    main_new = piv.sort_values(["event_id", "dist"]).groupby("event_id").head(1).copy()
    main_new["schema"] = "new"

    arr1 = "['" + FWD_V1_FILE + "']"
    q1 = f"""
    WITH raw AS (
      SELECT event_id, line, CAST(timestamp AS VARCHAR) AS ts, selection, ask, period
      FROM read_json_auto({arr1}, union_by_name=true)
      WHERE market='TOTAL' AND period=3 AND selection IN ('over','under')
    ), first AS (SELECT event_id, MIN(ts) AS t0 FROM raw GROUP BY 1)
    SELECT r.event_id, r.line, r.selection, MAX(r.ask) AS ask
    FROM raw r JOIN first f ON r.event_id=f.event_id AND r.ts=f.t0
    GROUP BY 1,2,3
    """
    q1d = con.execute(q1).fetchdf()
    p1 = q1d.pivot_table(index=["event_id", "line"], columns="selection", values="ask", aggfunc="max").reset_index()
    p1.columns.name = None
    p1 = p1.rename(columns={"over": "ask_over", "under": "ask_under"})
    p1 = p1[p1["ask_over"].notna() & p1["ask_under"].notna() &
            (p1["ask_over"] > 0) & (p1["ask_over"] < 1) &
            (p1["ask_under"] > 0) & (p1["ask_under"] < 1)].copy()
    p1["mid"] = (1.0 - p1["ask_under"] + p1["ask_over"]) / 2.0
    p1["dist"] = (p1["mid"] - 0.5).abs()
    main_v1 = p1.sort_values(["event_id", "dist"]).groupby("event_id").head(1).copy()
    main_v1["schema"] = "v1"
    con.close()

    main = pd.concat([main_new[["event_id", "line", "ask_over", "ask_under", "mid", "schema"]],
                      main_v1[["event_id", "line", "ask_over", "ask_under", "mid", "schema"]]],
                     ignore_index=True)
    main["event_id"] = main["event_id"].astype(str)
    main = main.drop_duplicates("event_id", keep="first")
    meta = {
        "n_new_schema_main_events": int(main_new["event_id"].nunique()),
        "n_v1_main_events": int(main_v1["event_id"].nunique()),
        "n_live_main_events": int(len(main)),
    }
    return main, meta


# ---------------------------------------------------------------------------
# Bet evaluation primitives
# ---------------------------------------------------------------------------
def eval_bet(sel, slip, rate, w=None, B=None, seed=0,
             p_over_col="p_over_ask", p_under_col="p_under_ask",
             gid_col="gid", date_col="slate_date"):
    n = len(sel)
    if n == 0:
        return {"n": 0, "n_dates": 0, "hit_rate": None, "mean_cost": None,
                "breakeven_hit_rate_equal_sizing": None, "roi": None, "mean_net": None,
                "total_net": None, "total_staked": None, "max_dd": None,
                "max_dd_pct_of_total_staked": None, "sharpe_per_bet": None,
                "worst_trade_net": None}
    if w is None:
        w = np.ones(n, dtype=float)
    else:
        w = np.asarray(w, dtype=float)
    p_o = np.minimum(sel[p_over_col].to_numpy(float) + slip, 0.999)
    p_u = np.minimum(sel[p_under_col].to_numpy(float) + slip, 0.999)
    fo = np.array([fee_amt(x, 1.0, rate) for x in p_o], dtype=float)
    fu = np.array([fee_amt(p, wi, rate) for p, wi in zip(p_u, w)], dtype=float)
    cost = p_o + w * p_u + fo + fu
    y_o = sel["y_over"].to_numpy(float)
    y_u = sel["y_under"].to_numpy(float)
    payout = y_o + w * y_u
    net = payout - cost
    eq_w = bool(np.allclose(w, 1.0))
    total_cost = float(cost.sum())
    out = {
        "n": int(n),
        "n_dates": int(sel[date_col].nunique()),
        "hit_rate": float(sel["middle"].mean()),
        "mean_cost": float(cost.mean()),
        "breakeven_hit_rate_equal_sizing": float(np.mean(cost - 1.0)) if eq_w else None,
        "roi": float(net.sum() / total_cost) if total_cost > 0 else None,
        "mean_net": float(net.mean()),
        "total_net": float(net.sum()),
        "total_staked": total_cost,
    }
    order = np.lexsort((sel[gid_col].astype(str).to_numpy(), sel[date_col].astype(str).to_numpy()))
    gn = net[order]
    gc = cost[order]
    cum = np.cumsum(gn)
    dd = float((np.maximum.accumulate(cum) - cum).max()) if len(cum) else 0.0
    ret = gn / gc
    sd = float(ret.std(ddof=1)) if len(ret) > 1 else 0.0
    out["max_dd"] = dd
    out["max_dd_pct_of_total_staked"] = float(dd / total_cost) if total_cost > 0 else None
    out["sharpe_per_bet"] = float(ret.mean() / sd) if sd > 1e-12 else None
    out["worst_trade_net"] = float(net.min())
    if B:
        b_g = boot_ci(net, cost, sel[gid_col].astype(str).to_numpy(), B, seed + 11)
        b_d = boot_ci(net, cost, sel[date_col].astype(str).to_numpy(), B, seed + 23)
        out["ci_roi_gid"] = [b_g[0], b_g[1]] if b_g else None
        out["p_one_sided_gid"] = b_g[2] if b_g else None
        out["ci_roi_date"] = [b_d[0], b_d[1]] if b_d else None
        out["p_one_sided_date"] = b_d[2] if b_d else None
    return out


def pair_cost_base(df, slip=0.0, rate=FEE_TAKER):
    po = np.minimum(df["p_over_ask"].to_numpy(float) + slip, 0.999)
    pu = np.minimum(df["p_under_ask"].to_numpy(float) + slip, 0.999)
    fo = np.array([fee_amt(x, 1.0, rate) for x in po], dtype=float)
    fu = np.array([fee_amt(x, 1.0, rate) for x in pu], dtype=float)
    return po + pu + fo + fu


def bucket_table(df):
    edges = [(-1e9, 0.0, "< 0"), (0.0, 4.0, "0 to <4"), (4.0, 8.0, "4 to <8"),
             (8.0, 10.0, "8 to <10"), (10.0, 12.0, "10 to <12"),
             (12.0, 15.0, "12 to <15"), (15.0, 18.0, "15 to <18"), (18.0, 1e9, ">= 18")]
    rows = []
    for lo, hi, lab in edges:
        if hi >= 1e8:
            s = df[df["delta_L"] >= lo]
        elif lo <= -1e8:
            s = df[df["delta_L"] < hi]
        else:
            s = df[(df["delta_L"] >= lo) & (df["delta_L"] < hi)]
        rows.append({
            "bucket": lab,
            "n": int(len(s)),
            "share": float(len(s) / len(df)) if len(df) else None,
            "mean_delta_L": float(s["delta_L"].mean()) if len(s) else None,
            "middle_hit_rate": float(s["middle"].mean()) if len(s) else None,
            "mean_C0_taker": float(s["C0"].mean()) if len(s) else None,
        })
    return rows


def build_grid(df, seed, gid_col="gid", date_col="slate_date"):
    rows = []
    for thr in THRESHOLDS:
        for cap in CAPS:
            mask = (df["delta_L"] >= thr) & (df["C0"] <= cap)
            sel = df[mask].copy()
            cell = {
                "delta_threshold": thr,
                "c_max": cap,
                "n": int(len(sel)),
                "n_dates": int(sel[date_col].nunique()) if len(sel) else 0,
                "date_min": str(sel[date_col].min()) if len(sel) else None,
                "date_max": str(sel[date_col].max()) if len(sel) else None,
            }
            if len(sel) == 0:
                cell["hit_rate"] = None
                cell["by_slippage"] = []
                cell["at_2c"] = None
                rows.append(cell)
                continue
            cell["hit_rate"] = float(sel["middle"].mean())
            cell["mean_C0_taker"] = float(sel["C0"].mean())
            cell["breakeven_hit_rate_0c"] = float(np.mean(sel["C0"] - 1.0))
            bys = []
            for sc in SLIPS:
                e_t = eval_bet(sel, sc / 100.0, FEE_TAKER)
                e_ms = eval_bet(sel, sc / 100.0, FEE_MAKER_STD)
                e_mf = eval_bet(sel, sc / 100.0, FEE_MAKER_FEE)
                bys.append({
                    "slippage_cents_per_leg": sc,
                    "roi_taker": e_t["roi"],
                    "roi_maker_std_fee_schedule": e_ms["roi"],
                    "roi_maker_fee_schedule": e_mf["roi"],
                    "breakeven_hit_rate_taker": e_t["breakeven_hit_rate_equal_sizing"],
                    "mean_cost_taker": e_t["mean_cost"],
                })
            cell["by_slippage"] = bys
            import hashlib
            sig = hashlib.md5(",".join(sorted(sel[gid_col].astype(str).tolist())).encode()).hexdigest()[:8]
            cell_seed = seed + (int(sig, 16) % 100000)
            e2 = eval_bet(sel, 0.02, FEE_TAKER, B=B_BOOT, seed=cell_seed)
            cell["at_2c"] = e2
            rows.append(cell)
    # BH q values over cells with >=10 qualifying games and valid p
    pvals = []
    idxs = []
    for i, c in enumerate(rows):
        a = c.get("at_2c")
        if a and a.get("p_one_sided_gid") is not None and a.get("n", 0) >= 10:
            pvals.append(a["p_one_sided_gid"])
            idxs.append(i)
    if idxs:
        qs = bh_qvalues(pvals)
        for i, q in zip(idxs, qs):
            rows[i]["at_2c"]["q_bh_gid"] = float(q)
    return rows


def gate_for_grid(grid):
    cells = []
    for c in grid:
        a = c.get("at_2c")
        if not a or a.get("n", 0) == 0:
            continue
        ci_g = a.get("ci_roi_gid")
        ci_d = a.get("ci_roi_date")
        cells.append({
            "delta_threshold": c["delta_threshold"],
            "c_max": c["c_max"],
            "n": a["n"],
            "n_dates": a["n_dates"],
            "hit_rate": a["hit_rate"],
            "roi_2c": a["roi"],
            "ci_roi_gid": ci_g,
            "ci_roi_date": ci_d,
            "p_one_sided_gid": a.get("p_one_sided_gid"),
            "q_bh_gid": a.get("q_bh_gid"),
            "sharpe_per_bet": a.get("sharpe_per_bet"),
            "max_dd": a.get("max_dd"),
            "max_dd_pct_of_total_staked": a.get("max_dd_pct_of_total_staked"),
            "worst_trade_net": a.get("worst_trade_net"),
        })
    n_ge_100 = [c for c in cells if c["n"] >= 100]
    n_ge_100_pos_roi = [c for c in n_ge_100 if c["roi_2c"] is not None and c["roi_2c"] > 0]
    pass_cells = []
    for c in n_ge_100_pos_roi:
        ci_g = c["ci_roi_gid"]
        ci_d = c["ci_roi_date"]
        ci_g_pos = bool(ci_g and ci_g[0] is not None and ci_g[0] > 0)
        ci_d_pos = bool(ci_d and ci_d[0] is not None and ci_d[0] > 0)
        if ci_g_pos or ci_d_pos:
            pass_cells.append(c)
    sub_cells = []
    for c in cells:
        if c["n"] < 30 or c["n_dates"] < 8:
            continue
        if c["roi_2c"] is None or c["roi_2c"] <= 0:
            continue
        ci_g = c["ci_roi_gid"]
        ci_d = c["ci_roi_date"]
        if not (ci_g and ci_d and ci_g[0] is not None and ci_d[0] is not None and ci_g[0] > 0 and ci_d[0] > 0):
            continue
        if c.get("q_bh_gid") is not None and c["q_bh_gid"] > 0.05:
            continue
        if c.get("sharpe_per_bet") is None or c["sharpe_per_bet"] < 0.30:
            continue
        sub_cells.append(c)
    return {
        "n_cells_evaluated": len(cells),
        "cells_with_n_ge_100": n_ge_100,
        "cells_with_n_ge_100_positive_roi": n_ge_100_pos_roi,
        "cells_passing_n_ge_100_positive_roi_ci": pass_cells,
        "high_sharpe_subregime_cells": sub_cells,
        "pass_n_ge_100_positive_roi_ci": bool(len(pass_cells) > 0),
        "pass_high_sharpe_subregime": bool(len(sub_cells) > 0),
        "pass_any": bool(len(n_ge_100_pos_roi) > 0 and (len(pass_cells) > 0 or len(sub_cells) > 0)),
        "min_q_bh": float(min([c["q_bh_gid"] for c in cells if c.get("q_bh_gid") is not None], default=None))
        if any(c.get("q_bh_gid") is not None for c in cells) else None,
    }


def program_eval(df, thr, cap, slip, seed, rate=FEE_TAKER, B=B_BOOT, gid_col="gid", date_col="slate_date"):
    po = np.minimum(df["p_over_ask"].to_numpy(float) + slip, 0.999)
    pu = np.minimum(df["p_under_ask"].to_numpy(float) + slip, 0.999)
    fo = np.array([fee_amt(x, 1.0, rate) for x in po], dtype=float)
    fu = np.array([fee_amt(x, 1.0, rate) for x in pu], dtype=float)
    over_cost = po + fo
    over_net = df["y_over"].to_numpy(float) - over_cost
    hedge = ((df["delta_L"].to_numpy(float) >= thr) & (df["C0"].to_numpy(float) <= cap))
    u_cost = pu + fu
    u_net = df["y_under"].to_numpy(float) - u_cost
    game_net = over_net.copy()
    game_cost = over_cost.copy()
    game_net[hedge] += u_net[hedge]
    game_cost[hedge] += u_cost[hedge]
    roi = float(game_net.sum() / game_cost.sum()) if game_cost.sum() > 0 else None
    over_roi = float(over_net.sum() / over_cost.sum()) if over_cost.sum() > 0 else None
    under_roi = float(u_net[hedge].sum() / u_cost[hedge].sum()) if hedge.sum() > 0 and u_cost[hedge].sum() > 0 else None
    order = np.lexsort((df[gid_col].astype(str).to_numpy(), df[date_col].astype(str).to_numpy()))
    gn = game_net[order]
    gc = game_cost[order]
    cum = np.cumsum(gn)
    dd = float((np.maximum.accumulate(cum) - cum).max()) if len(cum) else 0.0
    ret = gn / gc
    sd = float(ret.std(ddof=1)) if len(ret) > 1 else 0.0
    out = {
        "delta_threshold": thr,
        "c_max": cap,
        "slippage_cents_per_leg": int(round(slip * 100)),
        "fee_schedule": "taker" if abs(rate - FEE_TAKER) < 1e-9 else str(rate),
        "n_universe": int(len(df)),
        "n_hedged": int(hedge.sum()),
        "roi_program": roi,
        "roi_pregame_over_only": over_roi,
        "roi_live_under_leg_standalone": under_roi,
        "mean_cost_per_game": float(game_cost.mean()),
        "max_dd": dd,
        "max_dd_pct_of_total_staked": float(dd / game_cost.sum()) if game_cost.sum() > 0 else None,
        "sharpe_per_bet": float(ret.mean() / sd) if sd > 1e-12 else None,
        "worst_game_net": float(gn.min()) if len(gn) else None,
    }
    if B:
        bg = boot_ci(game_net, game_cost, df[gid_col].astype(str).to_numpy(), B, seed + 31)
        bd = boot_ci(game_net, game_cost, df[date_col].astype(str).to_numpy(), B, seed + 47)
        out["ci_program_gid"] = [bg[0], bg[1]] if bg else None
        out["p_program_gid"] = bg[2] if bg else None
        out["ci_program_date"] = [bd[0], bd[1]] if bd else None
        out["p_program_date"] = bd[2] if bd else None
    return out


def sizing_eval(df, thr, cap, w_u, mode, slip, seed):
    base = (df["delta_L"] >= thr) & (df["C0"] <= cap)
    sel = df[base].copy()
    if mode == "all":
        w = np.full(len(sel), w_u, dtype=float)
    elif mode == "conditional_mixed":
        w = np.where(sel["cond"].astype(bool).to_numpy(), w_u, 1.0)
    elif mode == "conditional_subset":
        sel = sel[sel["cond"].astype(bool).to_numpy()].copy()
        w = np.full(len(sel), w_u, dtype=float)
    else:
        raise ValueError(mode)
    out = eval_bet(sel, slip, FEE_TAKER, w=w, B=B_BOOT, seed=seed)
    out.update({"delta_threshold": thr, "c_max": cap, "w_u": w_u, "mode": mode,
                "n_conditioned_in_selection": int(sel["cond"].astype(bool).sum()) if len(sel) else 0})
    return out


# ---------------------------------------------------------------------------
# Model + arm assembly
# ---------------------------------------------------------------------------
def add_model_probs(df, b_final, tmu, tsd, tdf, line_col):
    pred_mean = b_final[0] + b_final[1] * df["s1h"].to_numpy(float) + b_final[2] * df["L_pre"].to_numpy(float)
    df["pred_final"] = pred_mean
    df["pred_h2"] = pred_mean - df["s1h"].to_numpy(float)
    L = df[line_col].to_numpy(float) if line_col in df.columns else (np.floor(pred_mean) + 0.5)
    df["L_ht"] = L
    df["p_over_model"] = np.clip(1.0 - t_cdf(df["L_pre"].to_numpy(float), pred_mean + tmu, tsd, tdf), 1e-6, 1 - 1e-6)
    df["p_under_model"] = np.clip(t_cdf(L, pred_mean + tmu, tsd, tdf), 1e-6, 1 - 1e-6)
    df["p_mid_model"] = np.clip(t_cdf(L, pred_mean + tmu, tsd, tdf) -
                                t_cdf(df["L_pre"].to_numpy(float), pred_mean + tmu, tsd, tdf), 0.0, 1.0)
    return df


def add_stats_and_cond(df, stats_df, key_col="gid", q3=None, qp=None, pace_coef=None):
    df = df.merge(stats_df, left_on=key_col, right_on="gid", how="left",
                  suffixes=("", "_stats")) if key_col != "gid" else df.merge(stats_df, on="gid", how="left")
    if "gid_stats" in df.columns:
        df = df.drop(columns=["gid_stats"])
    df["stats_avail"] = df["h1_3p"].notna() & df["h1_pace"].notna()
    if pace_coef is not None:
        df["pace_resid"] = df["h1_pace"] - (pace_coef[0] + pace_coef[1] * df["L_pre"])
    else:
        df["pace_resid"] = np.nan
    if q3 is not None and qp is not None:
        df["extreme_3p"] = (df["h1_3p"] >= q3) & df["stats_avail"]
        df["pace_anom"] = (df["pace_resid"] >= qp) & df["stats_avail"]
        df["cond"] = (df["extreme_3p"] | df["pace_anom"]).fillna(False).astype(bool)
    else:
        df["extreme_3p"] = False
        df["pace_anom"] = False
        df["cond"] = False
    return df


def cond_summary(df, thr=8, cap=1.07):
    base = df[(df["delta_L"] >= thr) & (df["C0"] <= cap)].copy()
    return {
        "selection_rule": f"delta_L >= {thr} and C0_taker <= {cap}",
        "n_selection": int(len(base)),
        "n_stats_available": int(base["stats_avail"].sum()),
        "n_extreme_3p": int(base["extreme_3p"].sum()),
        "n_pace_anomaly": int(base["pace_anom"].sum()),
        "n_conditioned": int(base["cond"].sum()),
        "n_conditioned_with_stats": int((base["cond"] & base["stats_avail"]).sum()),
        "cond_share_among_stats_available": float(base.loc[base["stats_avail"], "cond"].mean())
        if base["stats_avail"].sum() > 0 else None,
        "middle_hit_rate_conditioned": float(base.loc[base["cond"], "middle"].mean())
        if base["cond"].sum() > 0 else None,
        "middle_hit_rate_not_conditioned": float(base.loc[~base["cond"], "middle"].mean())
        if (~base["cond"]).sum() > 0 else None,
    }


def main():
    # No-overwrite guard
    for p in [JSON_PATH, MD_PATH, EVAL_SUMMARY_PATH]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked; refusing to overwrite")
    os.makedirs(WORK, exist_ok=True)
    for p in [PRED_OBS, PRED_MOD]:
        if os.path.exists(p):
            os.remove(p)

    log("starting XRES-036")
    cov = audit_coverage()

    log("parsing 1H/2H play-by-play stats (2025-26 slim, 2026-27 v2) ...")
    slim = parse_slim_halves()
    v2 = parse_v2_halves()
    log(f"stats files parsed: slim={len(slim)}, v2={len(v2)}")

    log("loading historical 2025-26 and 2026-27 OOS data ...")
    hist, by_season, h25, oos, oos_meta = load_hist_and_oos()
    h25 = add_stats_and_cond(h25, slim, key_col="gid")

    # pace baseline and conditioning thresholds fit on 2025-26 TRAIN only
    pace_fit = ols_full(h25, "h1_pace", ["L_pre"])
    pace_coef = [pace_fit["beta"][0], pace_fit["beta"][1]]
    h25["pace_resid"] = h25["h1_pace"] - (pace_coef[0] + pace_coef[1] * h25["L_pre"])
    q3 = float(h25["h1_3p"].quantile(0.80))
    qp = float(h25["pace_resid"].quantile(0.80))
    h25["stats_avail"] = h25["h1_3p"].notna() & h25["h1_pace"].notna()
    h25["extreme_3p"] = (h25["h1_3p"] >= q3) & h25["stats_avail"]
    h25["pace_anom"] = (h25["pace_resid"] >= qp) & h25["stats_avail"]
    h25["cond"] = (h25["extreme_3p"] | h25["pace_anom"]).fillna(False).astype(bool)

    # final-total model fit on 2025-26 train
    fit_final = ols_full(h25, "final_total", ["s1h", "L_pre"])
    b_final = fit_final["beta"]
    tmu, tsd, tdf = t_fit_residual(fit_final["resid"])
    fit_h2 = ols_full(h25, "h2", ["s1h", "L_pre"])
    fit_h2_only = ols_full(h25, "h2", ["L_pre"])

    # OOS stats + model
    oos = add_stats_and_cond(oos, v2, key_col="gid", q3=q3, qp=qp, pace_coef=pace_coef)
    oos = add_model_probs(oos, b_final, tmu, tsd, tdf, "L_ht")
    oos["L_ht"] = np.floor(oos["pred_final"].to_numpy(float)) + 0.5
    oos = add_model_probs(oos, b_final, tmu, tsd, tdf, "L_ht")
    oos["delta_L"] = oos["L_ht"] - oos["L_pre"]
    oos["y_over"] = (oos["final_total"] > oos["L_pre"]).astype(int)
    oos["y_under"] = (oos["final_total"] < oos["L_ht"]).astype(int)
    oos["middle"] = ((oos["final_total"] > oos["L_pre"]) & (oos["final_total"] < oos["L_ht"])).astype(int)
    po_imp = am_to_prob(oos["over_price"])
    pu_imp = am_to_prob(oos["under_price"])
    oos["p_over_imp"] = po_imp
    oos["p_under_imp"] = pu_imp
    oos["overround"] = po_imp + pu_imp
    oos["p_over_novig"] = po_imp / (po_imp + pu_imp)
    oos["p_over_ask"] = oos["p_over_novig"] + 0.005          # real-vig DK no-vig + 0.5c half-spread proxy
    oos["p_under_ask"] = 0.51                                # observed F3 live main-line under ask median
    oos["C0"] = pair_cost_base(oos, slip=0.0, rate=FEE_TAKER)
    log(f"2026-27 OOS n={len(oos)}, dates={oos['slate_date'].nunique()}, v2 stats cov={int(oos['stats_avail'].sum())}")

    # 2026-27 mechanism OOS regressions
    fit_h2_oos_stats = ols_full(oos, "h2", ["s1h", "L_pre"])
    fit_h2_oos_mech = ols_full(oos, "h2", ["h1_3p", "pace_resid", "L_pre"])
    fit_h2p_oos = ols_full(oos, "h2_3p", ["h1_3p", "L_pre"])
    fit_h2pace_oos = ols_full(oos, "h2_pace", ["h1_pace", "L_pre"])
    fit_h2_train_mech = ols_full(h25, "h2", ["h1_3p", "pace_resid", "L_pre"])
    fit_h2p_train = ols_full(h25, "h2_3p", ["h1_3p", "L_pre"])
    fit_h2pace_train = ols_full(h25, "h2_pace", ["h1_pace", "L_pre"])

    # OOS calibration / regression metrics
    oos["h2_pred"] = oos["pred_final"] - oos["s1h"]
    fit_h2_eval = ols_full(oos, "h2", ["s1h", "L_pre"])
    h2_resid_oos = oos["h2"] - oos["h2_pred"]
    h2_oos_metrics = {
        "n": int(len(oos)),
        "rmse": float(np.sqrt(np.mean(h2_resid_oos ** 2))),
        "mae": float(np.mean(np.abs(h2_resid_oos))),
        "bias_pred_minus_actual": float(np.mean(oos["h2_pred"] - oos["h2"])),
        "r2_vs_actual": float(1.0 - np.sum(h2_resid_oos ** 2) / np.sum((oos["h2"] - oos["h2"].mean()) ** 2)),
    }
    h2_oos_metrics["r2_recomputed"] = fit_h2_eval["r2"]
    # deciles of h2 prediction
    oos["h2_dec"] = pd.qcut(oos["h2_pred"], 10, labels=False, duplicates="drop")
    h2_cal = []
    for dec, g in oos.groupby("h2_dec"):
        h2_cal.append({"decile": int(dec) + 1, "n": int(len(g)),
                       "mean_pred_h2": float(g["h2_pred"].mean()),
                       "mean_actual_h2": float(g["h2"].mean()),
                       "bias": float((g["h2_pred"] - g["h2"]).mean())})
    prob_under_oos = prob_scores(oos["y_under"], oos["p_under_model"])
    prob_mid_oos = prob_scores(oos["middle"], oos["p_mid_model"])
    prob_over_oos = prob_scores(oos["y_over"], oos["p_over_model"])

    # ---------------- Arm A: observed-live F3 real Kalshi asks ----------------
    log("building observed-live F3 real-ask panel ...")
    pregame = load_pregame_quotes()
    live_main, live_meta = load_observed_live()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.execute("PRAGMA query_only=ON")
    ev = pd.read_sql_query(
        "SELECT event_key, game_date, source_event_id FROM game_events WHERE sport='NBA' AND season=2026", con)
    res = pd.read_sql_query(
        "SELECT event_key, home_score, away_score, h1_home, h1_away FROM game_results WHERE sport='NBA'", con)
    con.close()
    ev["gid"] = ev["source_event_id"].astype(str)
    ev_res = ev.merge(res, on="event_key", how="left")
    live_main = live_main.rename(columns={"event_id": "gid", "line": "L_ht"})
    obs = live_main.merge(pregame.rename(columns={"game_id": "gid"}), on="gid", how="inner")
    obs = obs.merge(ev_res[["gid", "game_date", "home_score", "away_score", "h1_home", "h1_away"]],
                    on="gid", how="left")
    obs["final_total"] = obs["home_score"] + obs["away_score"]
    obs["s1h"] = obs["h1_home"] + obs["h1_away"]
    obs = obs[obs["final_total"].notna() & obs["s1h"].notna()].copy()
    obs["slate_date"] = obs["slate_date"].astype(str)
    obs["delta_L"] = obs["L_ht"] - obs["L_pre"]
    obs["y_over"] = (obs["final_total"] > obs["L_pre"]).astype(int)
    obs["y_under"] = (obs["final_total"] < obs["L_ht"]).astype(int)
    obs["middle"] = ((obs["final_total"] > obs["L_pre"]) & (obs["final_total"] < obs["L_ht"])).astype(int)
    obs["p_over_ask"] = obs["over_ask"].astype(float)
    obs["p_under_ask"] = obs["ask_under"].astype(float)
    obs["C0"] = pair_cost_base(obs, slip=0.0, rate=FEE_TAKER)
    obs = add_stats_and_cond(obs, v2, key_col="gid", q3=q3, qp=qp, pace_coef=pace_coef)
    obs = add_model_probs(obs, b_final, tmu, tsd, tdf, "L_ht")

    # ET-date audit: quote_time_log ET date vs game_events.game_date
    et_mismatch = int((pregame.rename(columns={"game_id": "gid"})[["gid", "slate_date"]]
                       .merge(ev[["gid", "game_date"]], on="gid", how="inner")
                       .pipe(lambda d: (d["slate_date"].astype(str) != d["game_date"].astype(str))).sum()))
    obs_dates = sorted(obs["slate_date"].unique().tolist())
    obs_meta = {
        "n_live_main_events": live_meta["n_live_main_events"],
        "n_new_schema_main_events": live_meta["n_new_schema_main_events"],
        "n_v1_main_events": live_meta["n_v1_main_events"],
        "n_events_with_pregame_quote": int(len(live_main.merge(pregame.rename(columns={"game_id": "gid"}), on="gid", how="inner"))),
        "n_events_with_pregame_and_outcome": int(len(obs)),
        "n_dates": len(obs_dates),
        "dates": obs_dates,
        "stats_coverage": int(obs["stats_avail"].sum()),
        "stats_coverage_share": float(obs["stats_avail"].mean()),
        "et_date_mismatch_vs_game_events": et_mismatch,
        "pregame_over_ask_mean": float(obs["p_over_ask"].mean()),
        "pregame_over_ask_median": float(obs["p_over_ask"].median()),
        "live_under_ask_mean": float(obs["p_under_ask"].mean()),
        "live_under_ask_median": float(obs["p_under_ask"].median()),
        "C0_taker_mean": float(obs["C0"].mean()),
        "C0_taker_median": float(obs["C0"].median()),
        "C0_taker_min": float(obs["C0"].min()),
        "C0_taker_max": float(obs["C0"].max()),
        "realized_over_rate": float(obs["y_over"].mean()),
        "realized_under_rate": float(obs["y_under"].mean()),
    }

    # live line validation on observed panel
    obs["model_L_ht_nearest_half"] = np.floor(obs["pred_final"].to_numpy(float)) + 0.5
    obs["model_delta_L"] = obs["model_L_ht_nearest_half"] - obs["L_pre"]
    obs_line_val = {
        "n": int(len(obs)),
        "corr_model_L_ht_vs_observed_L_ht": float(np.corrcoef(obs["model_L_ht_nearest_half"], obs["L_ht"])[0, 1]),
        "corr_model_delta_vs_observed_delta": float(np.corrcoef(obs["model_delta_L"], obs["delta_L"])[0, 1]),
        "mae_model_minus_observed_L_ht": float(np.mean(np.abs(obs["model_L_ht_nearest_half"] - obs["L_ht"]))),
        "bias_model_minus_observed_L_ht": float(np.mean(obs["model_L_ht_nearest_half"] - obs["L_ht"])),
        "rmse_model_minus_observed_L_ht": float(np.sqrt(np.mean((obs["model_L_ht_nearest_half"] - obs["L_ht"]) ** 2))),
        "observed_L_ht_minus_L_pre_mean": float(obs["delta_L"].mean()),
        "observed_L_ht_minus_L_pre_sd": float(obs["delta_L"].std(ddof=1)),
        "model_L_ht_minus_L_pre_mean": float(obs["model_delta_L"].mean()),
        "model_L_ht_minus_L_pre_sd": float(obs["model_delta_L"].std(ddof=1)),
    }
    prob_under_obs_model = prob_scores(obs["y_under"], obs["p_under_model"])
    prob_under_obs_market = prob_scores(obs["y_under"], obs["p_under_ask"])
    prob_mid_obs_model = prob_scores(obs["middle"], obs["p_mid_model"])
    obs_prob = {
        "under_leg_model": prob_under_obs_model,
        "under_leg_market_ask": prob_under_obs_market,
        "middle_model": prob_mid_obs_model,
    }

    arm_a_buckets = bucket_table(obs)
    arm_a_grid = build_grid(obs, seed=SEED + 1000)
    arm_a_programs = []
    for thr in THRESHOLDS:
        for cap in CAPS:
            for sc in SLIPS:
                arm_a_programs.append(program_eval(obs, thr, cap, sc / 100.0, seed=SEED + 2000 + thr + int(cap * 100) + sc))
    arm_a_prog_main = [p for p in arm_a_programs if p["delta_threshold"] == 8 and p["c_max"] == 1.07]
    arm_a_sizing = []
    for (thr, cap) in [(8, 1.07), (10, 1.07), (8, 1.05)]:
        for w_u in (1.25, 1.50):
            for mode in ("all", "conditional_mixed", "conditional_subset"):
                arm_a_sizing.append(sizing_eval(obs, thr, cap, w_u, mode, 0.02, seed=SEED + 3000 + thr + int(w_u * 100)))
    arm_a_cond = {
        "train_thresholds": {"h1_3p_q80": q3, "pace_resid_q80": qp},
        "overall_stats_coverage": {"n": int(len(obs)), "n_stats_avail": int(obs["stats_avail"].sum()),
                                   "n_cond": int(obs["cond"].sum())},
        "selection_delta8_cap107": cond_summary(obs, 8, 1.07),
    }

    # ---------------- Arm B: modeled-live walk-forward 2025-26 -> 2026-27 ----------------
    arm_b_buckets = bucket_table(oos)
    arm_b_grid = build_grid(oos, seed=SEED + 4000)
    arm_b_programs = []
    for thr in THRESHOLDS:
        for cap in CAPS:
            for sc in SLIPS:
                arm_b_programs.append(program_eval(oos, thr, cap, sc / 100.0, seed=SEED + 5000 + thr + int(cap * 100) + sc))
    arm_b_prog_main = [p for p in arm_b_programs if p["delta_threshold"] == 8 and p["c_max"] == 1.07]
    arm_b_sizing = []
    for (thr, cap) in [(8, 1.07), (10, 1.07), (8, 1.05)]:
        for w_u in (1.25, 1.50):
            for mode in ("all", "conditional_mixed", "conditional_subset"):
                arm_b_sizing.append(sizing_eval(oos, thr, cap, w_u, mode, 0.02, seed=SEED + 6000 + thr + int(w_u * 100)))
    arm_b_cond = {
        "train_thresholds": {"h1_3p_q80": q3, "pace_resid_q80": qp},
        "overall_stats_coverage": {"n": int(len(oos)), "n_stats_avail": int(oos["stats_avail"].sum()),
                                   "n_cond": int(oos["cond"].sum())},
        "selection_delta8_cap107": cond_summary(oos, 8, 1.07),
    }

    # price sensitivity on Arm B main cell (delta>=8, cap 1.07)
    price_variants = [
        ("base_novig_plus_0.5c__under_0.51", "p_over_ask", "p_under_ask"),
    ]
    price_sens = []
    oos_price = oos.copy()
    variant_defs = {
        "base_novig_plus_0.5c__under_0.51": (oos["p_over_novig"] + 0.005, 0.51),
        "tight_novig__under_0.505": (oos["p_over_novig"], 0.505),
        "wide_novig_plus_1c__under_0.52": (oos["p_over_novig"] + 0.01, 0.52),
        "vig_inclusive_dk__under_0.51": (oos["p_over_imp"], 0.51),
    }
    for name, (po, pu) in variant_defs.items():
        d = oos.copy()
        d["p_over_ask"] = po
        d["p_under_ask"] = pu
        d["C0"] = pair_cost_base(d, slip=0.0, rate=FEE_TAKER)
        row = {"variant": name, "p_over_mean": float(np.mean(po)), "p_under_ask": float(pu),
               "n_delta8": int((d["delta_L"] >= 8).sum())}
        for cap in CAPS:
            sel = d[(d["delta_L"] >= 8) & (d["C0"] <= cap)]
            e2 = eval_bet(sel, 0.02, FEE_TAKER, B=B_BOOT, seed=SEED + 7000 + int(cap * 100))
            row[f"n_cap_{cap}"] = e2["n"]
            row[f"roi_2c_cap_{cap}"] = e2["roi"]
            row[f"ci_roi_gid_2c_cap_{cap}"] = e2.get("ci_roi_gid")
        # full grid gate count at cap 1.07 (n_ge_100 flag)
        g = build_grid(d, seed=SEED + 7100)
        gate = gate_for_grid(g)
        row["gate_pass_any"] = gate["pass_any"]
        row["gate_cells_n_ge_100"] = gate["cells_with_n_ge_100"]
        price_sens.append(row)

    # supplementary chronological folds within 2025-26 (modeled prices)
    supp = []
    h25_sorted = h25.sort_values("slate_date").copy()
    for fold_name, cutoff in [("N1_train_to_Jan31_test_Feb_on", "2026-02-01"),
                              ("N2_train_to_Feb28_test_Mar_on", "2026-03-01")]:
        tr = h25_sorted[h25_sorted["slate_date"] < cutoff].copy()
        te = h25_sorted[h25_sorted["slate_date"] >= cutoff].copy()
        ffit = ols_full(tr, "final_total", ["s1h", "L_pre"])
        if ffit is None or len(te) < 30:
            supp.append({"fold": fold_name, "error": "insufficient data"}); continue
        bf = ffit["beta"]
        mu_s, sd_s, df_s = t_fit_residual(ffit["resid"])
        te = te.merge(slim, on="gid", how="left", suffixes=("", "_stats2"))
        if "h1_3p_stats2" in te.columns:
            te["h1_3p"] = te["h1_3p"].fillna(te["h1_3p_stats2"])
            te["h1_pace"] = te["h1_pace"].fillna(te["h1_pace_stats2"])
            te["h2_3p"] = te["h2_3p"].fillna(te["h2_3p_stats2"])
            te["h2_pace"] = te["h2_pace"].fillna(te["h2_pace_stats2"])
            te = te.drop(columns=[c for c in ["h1_3p_stats2", "h1_pace_stats2", "h2_3p_stats2", "h2_pace_stats2"] if c in te.columns])
        te["pred_final"] = bf[0] + bf[1] * te["s1h"] + bf[2] * te["L_pre"]
        te["L_ht"] = np.floor(te["pred_final"].to_numpy(float)) + 0.5
        te["delta_L"] = te["L_ht"] - te["L_pre"]
        te["y_over"] = (te["final_total"] > te["L_pre"]).astype(int)
        te["y_under"] = (te["final_total"] < te["L_ht"]).astype(int)
        te["middle"] = ((te["final_total"] > te["L_pre"]) & (te["final_total"] < te["L_ht"])).astype(int)
        te["p_over_ask"] = 0.505
        te["p_under_ask"] = 0.51
        te["C0"] = pair_cost_base(te, slip=0.0, rate=FEE_TAKER)
        te["p_over_model"] = np.clip(1.0 - t_cdf(te["L_pre"], te["pred_final"] + mu_s, sd_s, df_s), 1e-6, 1 - 1e-6)
        te["p_under_model"] = np.clip(t_cdf(te["L_ht"], te["pred_final"] + mu_s, sd_s, df_s), 1e-6, 1 - 1e-6)
        te["p_mid_model"] = np.clip(t_cdf(te["L_ht"], te["pred_final"] + mu_s, sd_s, df_s) -
                                    t_cdf(te["L_pre"], te["pred_final"] + mu_s, sd_s, df_s), 0.0, 1.0)
        te["h2_pred"] = te["pred_final"] - te["s1h"]
        hr = te["h2"] - te["h2_pred"]
        g2 = build_grid(te, seed=SEED + 8000 + (1 if fold_name.startswith("N1") else 2))
        main_cell = next((c for c in g2 if c["delta_threshold"] == 8 and c["c_max"] == 1.07), None)
        supp.append({
            "fold": fold_name,
            "cutoff_date": cutoff,
            "n_train": int(len(tr)),
            "train_date_min": str(tr["slate_date"].min()),
            "train_date_max": str(tr["slate_date"].max()),
            "n_test": int(len(te)),
            "test_date_min": str(te["slate_date"].min()),
            "test_date_max": str(te["slate_date"].max()),
            "train_beta": [float(x) for x in bf],
            "train_resid_sd": float(sd_s),
            "train_resid_df": float(df_s),
            "oos_h2_rmse": float(np.sqrt(np.mean(hr ** 2))),
            "oos_h2_mae": float(np.mean(np.abs(hr))),
            "oos_h2_r2": float(1.0 - np.sum(hr ** 2) / np.sum((te["h2"] - te["h2"].mean()) ** 2)),
            "prob_under_model": prob_scores(te["y_under"], te["p_under_model"]),
            "prob_middle_model": prob_scores(te["middle"], te["p_mid_model"]),
            "buckets": bucket_table(te),
            "main_cell_delta8_cap107": main_cell,
            "cells_evaluated": len(g2),
            "min_q_bh": gate_for_grid(g2)["min_q_bh"],
        })

    # ---------------- Guardrail 3: maker_fill_simulator diagnostic ----------------
    log("running maker_fill_simulator diagnostic on shadow_sim.parquet ...")
    maker_out = {"ok": False, "note": "diagnostic only; no maker-priced ROI/EDGE claim; shadow_sim has no KXNBATOTAL rows"}
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", MAKER_SIM_PATH)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(SHADOW_SIM)
        nba = sh[sh["series"].isin(["KXNBAREB", "KXNBA3PT", "KXNBAPTS", "KXNBAAST",
                                    "KXNBATOTAL", "KXNBASPREAD", "KXNBAGAME"])].copy()
        nba["side_l"] = nba["side"].astype(str).str.lower()

        def cell(df, seed):
            if df is None or len(df) == 0:
                return None
            st = ms.cell_stats(df, "L_bid", "fill_bid", B=B_BOOT, seed=seed, rate=FEE_MAKER_FEE, include_date=True)
            st1 = ms.cell_stats(df, "L_1c", "fill_1c", B=B_BOOT, seed=seed + 7, rate=FEE_MAKER_FEE, include_date=True)
            pt = st["point"] if st else {}
            pt1 = st1["point"] if st1 else {}
            return {
                "n": int(len(df)), "n_games": int(df["gid"].nunique()),
                "n_dates": int(df["slate_date"].nunique()),
                "n_fill_bid": pt.get("n_fill"), "fill_rate_bid": pt.get("fill_rate"),
                "y_all": pt.get("y_all"), "y_fill_bid": pt.get("y_fill"),
                "adverse_vs_all_bid": pt.get("adverse_vs_all"),
                "roi_uncond_bid": pt.get("roi_uncond_ceil"),
                "roi_fill_bid": pt.get("roi_fill_ceil"),
                "ci_gid_bid": (st.get("ci_gid") or {}).get("roi_fill_ceil") if st else None,
                "ci_date_bid": (st.get("ci_date") or {}).get("roi_fill_ceil") if st else None,
                "n_fill_1c": pt1.get("n_fill"), "y_fill_1c": pt1.get("y_fill"),
                "adverse_vs_all_1c": pt1.get("adverse_vs_all"),
                "roi_fill_1c": pt1.get("roi_fill_ceil"),
                "ci_gid_1c": (st1.get("ci_gid") or {}).get("roi_fill_ceil") if st1 else None,
                "ci_date_1c": (st1.get("ci_date") or {}).get("roi_fill_ceil") if st1 else None,
            }
        maker_out.update({
            "ok": True,
            "shadow_cache_rows": int(len(sh)),
            "shadow_dates": int(sh["slate_date"].nunique()),
            "nba_rows": int(len(nba)),
            "nba_dates": int(nba["slate_date"].nunique()),
            "nba_series": {str(k): int(v) for k, v in nba["series"].value_counts().items()},
            "has_kxnbatotal": bool((nba["series"] == "KXNBATOTAL").any()),
            "cells": {
                "NBA_ALL": cell(nba, 36001),
                "NBA_35_65_ALL": cell(nba[(nba["ask"] >= 0.35) & (nba["ask"] <= 0.65)], 36011),
                "NBA_80_92_YES": cell(nba[(nba["side_l"] == "yes") & (nba["ask"] >= 0.80) & (nba["ask"] <= 0.92)], 36021),
            },
        })
    except Exception as e:
        maker_out["error"] = f"{type(e).__name__}: {e}"
    log(f"maker sim ok={maker_out.get('ok')} nba_rows={maker_out.get('nba_rows')} dates={maker_out.get('nba_dates')}")

    # ---------------- Frozen evaluator + blind recompute (single-leg live Under) ----------------
    def run_frozen(pred_df, variant_id, pred_path, seed_tag):
        out = {"variant_id": variant_id, "metrics": {}, "blind_result": "not_run"}
        if pred_df is None or len(pred_df) == 0:
            out["error"] = "empty predictions"
            return out
        tmp = pd.DataFrame({
            "date": pred_df["slate_date"].astype(str).to_numpy(),
            "gid": pred_df["gid"].astype(str).to_numpy(),
            "outcome": pred_df["y_under"].astype(int).to_numpy(),
            "p_market": pd.to_numeric(pred_df["p_under_ask"], errors="coerce").to_numpy(float),
            "p_model": np.asarray(pred_df["p_under_model"], dtype=float),
            "fee_type": "taker", "split": "test", "fold": variant_id, "cluster": "gid",
        })
        tmp = tmp[np.isfinite(tmp["p_market"]) & np.isfinite(tmp["p_model"])].reset_index(drop=True)
        tmp.to_csv(pred_path, index=False)
        fe_out = os.path.join(WORK, f"fe_{seed_tag}.json")
        try:
            cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", pred_path,
                   "--study-id", "XRES-036", "--variant-id", variant_id,
                   "--family", "xres036_nba_middle", "--status", "discard",
                   "--liquidity", "taker", "--stake", "contract", "--bootstrap", str(B_BOOT),
                   "--out", fe_out, "--no-log"]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode == 0 and os.path.exists(fe_out):
                fe_json = json.load(open(fe_out))
                met = fe_json.get("metrics", fe_json)
                keys_keep = ["n", "hit_rate", "brier", "brier_model", "brier_market",
                             "brier_skill_vs_market", "log_loss", "log_loss_market", "ece_10bin",
                             "roi_pre_fee", "roi_post_fee", "ci_roi_post_fee",
                             "cluster_col", "n_clusters"]
                out["metrics"] = {k: met.get(k) for k in keys_keep if k in met}
                out["raw_rc"] = 0
            else:
                out["raw_rc"] = r.returncode
                out["raw_err"] = (r.stderr or r.stdout)[-500:]
        except Exception as e:
            out["error"] = f"{type(e).__name__}: {e}"
        claim_path = os.path.join(WORK, f"claims_{seed_tag}.json")
        try:
            json.dump({"frozen_eval_claim": out["metrics"]}, open(claim_path, "w"))
            cmd = [sys.executable, BLIND_RECOMPUTE, "--preds", pred_path,
                   "--claimed", claim_path, "--claims-path", "frozen_eval_claim", "--tol", "0.01",
                   "--min-n", "40", "--stake", "contract", "--liquidity", "taker", "--json"]
            r = subprocess.run(cmd, capture_output=True, text=True)
            out["blind_rc"] = r.returncode
            try:
                bj = json.loads(r.stdout)
                out["blind_result"] = bj.get("result", "UNKNOWN")
            except Exception:
                out["blind_result"] = (r.stdout or r.stderr)[-300:]
        except Exception as e:
            out["blind_result"] = f"error: {type(e).__name__}: {e}"
        log(f"frozen eval {variant_id}: rc={out.get('raw_rc')} n={out['metrics'].get('n')} "
            f"roi={out['metrics'].get('roi_post_fee')} blind={out.get('blind_result')}")
        return out

    frozen_obs = run_frozen(obs, "xres036_f3_observed_live_under", PRED_OBS, "obs")
    frozen_mod = run_frozen(oos, "xres036_modeled_oos_live_under", PRED_MOD, "mod")

    # ---------------- Gates & verdict ----------------
    gate_a = gate_for_grid(arm_a_grid)
    gate_b = gate_for_grid(arm_b_grid)
    prog_gate_a = []
    for p in arm_a_programs:
        if p["slippage_cents_per_leg"] == 2:
            ci_g = p.get("ci_program_gid")
            prog_gate_a.append({
                "delta_threshold": p["delta_threshold"], "c_max": p["c_max"],
                "n_universe": p["n_universe"], "n_hedged": p["n_hedged"],
                "roi_program_2c": p["roi_program"], "ci_program_gid": ci_g,
                "ci_program_date": p.get("ci_program_date"), "p_program_gid": p.get("p_program_gid"),
                "roi_pregame_over_only": p["roi_pregame_over_only"],
                "roi_live_under_leg_standalone": p["roi_live_under_leg_standalone"],
            })
    prog_gate_b = []
    for p in arm_b_programs:
        if p["slippage_cents_per_leg"] == 2:
            ci_g = p.get("ci_program_gid")
            prog_gate_b.append({
                "delta_threshold": p["delta_threshold"], "c_max": p["c_max"],
                "n_universe": p["n_universe"], "n_hedged": p["n_hedged"],
                "roi_program_2c": p["roi_program"], "ci_program_gid": ci_g,
                "ci_program_date": p.get("ci_program_date"), "p_program_gid": p.get("p_program_gid"),
                "roi_pregame_over_only": p["roi_pregame_over_only"],
                "roi_live_under_leg_standalone": p["roi_live_under_leg_standalone"],
            })

    def program_gate_summary(pg, min_universe=100):
        passes = []
        for c in pg:
            if c["n_universe"] < min_universe:
                continue
            if c["roi_program_2c"] is None or c["roi_program_2c"] <= 0:
                continue
            ci = c["ci_program_gid"]
            if ci and ci[0] is not None and ci[0] > 0:
                passes.append(c)
        return {
            "min_universe": min_universe,
            "cells": pg,
            "pass_cells": passes,
            "pass": bool(len(passes) > 0),
        }

    prog_gate_summary_a = program_gate_summary(prog_gate_a, 100)
    prog_gate_summary_b = program_gate_summary(prog_gate_b, 100)
    max_a_qual = int(max([c["n"] for c in arm_a_grid] or [0]))
    main_a = next((c for c in arm_a_grid if c["delta_threshold"] == 8 and c["c_max"] == 1.07), None)
    main_b = next((c for c in arm_b_grid if c["delta_threshold"] == 8 and c["c_max"] == 1.07), None)
    prog_a_main = next((p for p in prog_gate_a if p["delta_threshold"] == 8 and p["c_max"] == 1.07), None)
    prog_b_main = next((p for p in prog_gate_b if p["delta_threshold"] == 8 and p["c_max"] == 1.07), None)

    cond_pass_b = gate_b["pass_any"]
    final_pass = bool(prog_gate_summary_a["pass"] or prog_gate_summary_b["pass"])
    final_verdict = "PASS" if final_pass else "FAIL"
    rationale = [
        "Observed-live real Kalshi ask arm: maximum qualifying sample at delta>=8 and C_max<=1.07 is small (n < 100), so the >=100 qualifying-games gate fails; its ex-ante program ROI is negative at 2c slippage.",
        "Modeled-live walk-forward arm: conditional-on-fast-1H pair ROI at 2c is positive with n>=100 only at delta>=8, C_max=1.07 under the base modeled price proxy; this is a conditional selection on the 1H outcome (pregame Over must be bought in all games) and depends on modeled prices/lines, not real Kalshi asks.",
        "Ex-ante tradable program (pregame Over in all universe games + live Under on triggered cost-capped games) has negative OOS ROI at 2c slippage in both arms; therefore no promotion.",
        "Asymmetric Under overweighting conditioned on extreme 1H 3P% or pace anomaly is not supported: 1H 3P% shows no 2H reversion in train regressions and the live Under leg is not +EV.",
    ]
    promotion = {
        "criteria": "Promote only if OOS ROI > 0 at 2c slippage per leg, >=100 qualifying games, and (bootstrap 95% CI lower bound > 0 or clear high-Sharpe sub-regime).",
        "observed_live_real_ask": {
            "grid_gate": gate_a,
            "program_gate": prog_gate_summary_a,
            "main_cell_delta8_cap107": main_a,
            "main_program_delta8_cap107": prog_a_main,
        },
        "modeled_live_walk_forward": {
            "grid_gate": gate_b,
            "program_gate": prog_gate_summary_b,
            "main_cell_delta8_cap107": main_b,
            "main_program_delta8_cap107": prog_b_main,
        },
        "conditional_pair_numeric_pass_modeled": bool(gate_b["pass_any"]),
        "conditional_pair_numeric_pass_observed": bool(gate_a["pass_any"]),
        "tradable_program_numeric_pass": bool(prog_gate_summary_a["pass"] or prog_gate_summary_b["pass"]),
        "final_verdict": final_verdict,
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "promotion_recommended": False,
        "rationale": rationale,
    }

    # ---------------- Assemble JSON ----------------
    r = {
        "study": "XRES-036",
        "title": "NBA Halftime Live-Total Middle Corridor & Asymmetric 2H Under Weighting (Walk-Forward)",
        "authored_by": "X Alpha Scanner",
        "sources": ["https://x.com/igor_mikerin/status/2135087759710880135",
                    "https://x.com/MSELiveTerminal/status/2136216911771759036"],
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_sources": "DraftKings closing lines in game_lines.db (no-vig fair + spread proxy) for pregame Over; observed-live F3 uses real Kalshi pregame asks (quote_time_log KXNBATOTAL) and real Kalshi live Q3-start asks (forward panels); 2025-26 uses ESPN/DK closing total_line plus modeled prices.",
            "et_slate_date_joins": True,
            "et_date_audit_quote_log_vs_game_events_mismatches": et_mismatch,
            "maker_sim": "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet",
            "maker_roi_claim": False,
            "sqlite_read_only": True,
            "no_overwrite_guard_passed": True,
        },
        "coverage": {
            "global": cov,
            "historical_1h_by_season": by_season,
            "stats_parsing": {
                "slim_files_parsed": int(len(slim)),
                "v2_files_parsed": int(len(v2)),
                "slim_matched_2025_26": int(h25["h1_3p"].notna().sum()),
                "v2_matched_2026_27_oos": int(oos["stats_avail"].sum()),
                "v2_matched_2026_27_oos_share": float(oos["stats_avail"].mean()),
                "v2_matched_f3_observed": int(obs["stats_avail"].sum()),
                "v2_matched_f3_observed_share": float(obs["stats_avail"].mean()),
            },
            "observed_live_panel": obs_meta,
            "modeled_oos_panel": oos_meta,
        },
        "model": {
            "final_total_regression_train_2025_26": {
                "features": fit_final["features"], "beta": fit_final["beta"], "se": fit_final["se"],
                "n": fit_final["n"], "r2": fit_final["r2"], "rmse": fit_final["rmse"], "mae": fit_final["mae"],
                "residual_t": {"mu": tmu, "scale": tsd, "df": tdf},
                "L_ht_rule": "L_ht_model = floor(pred_final) + 0.5 (nearest half-point total line, ties up)",
            },
            "two_h_regression_train_2025_26": {
                "features": fit_h2["features"], "beta": fit_h2["beta"], "se": fit_h2["se"],
                "n": fit_h2["n"], "r2": fit_h2["r2"], "rmse": fit_h2["rmse"], "mae": fit_h2["mae"],
                "h2_on_Lpre_only": {"features": fit_h2_only["features"], "beta": fit_h2_only["beta"],
                                    "se": fit_h2_only["se"], "r2": fit_h2_only["r2"],
                                    "rmse": fit_h2_only["rmse"]},
            },
            "two_h_regression_oos_2026_27": {
                "h2_metrics": h2_oos_metrics,
                "h2_on_s1h_Lpre": {"features": fit_h2_oos_stats["features"], "beta": fit_h2_oos_stats["beta"],
                                   "se": fit_h2_oos_stats["se"], "r2": fit_h2_oos_stats["r2"]},
                "calibration_deciles_pred_vs_actual": h2_cal,
            },
            "probability_calibration_oos_2026_27": {
                "under_leg_model": prob_under_oos,
                "middle_conditional_model": prob_mid_oos,
                "over_leg_model": prob_over_oos,
            },
            "observed_live_line_validation": obs_line_val,
            "observed_live_probability_scores": {
                "under_leg_model": prob_under_obs_model,
                "under_leg_market_ask": prob_under_obs_market,
                "middle_model": prob_mid_obs_model,
            },
            "mechanism_1h_3p_pace": {
                "train_2025_26": {
                    "h2_on_h1_3p_pace_resid_Lpre": {"features": fit_h2_train_mech["features"],
                                                    "beta": fit_h2_train_mech["beta"], "se": fit_h2_train_mech["se"],
                                                    "r2": fit_h2_train_mech["r2"], "n": fit_h2_train_mech["n"]},
                    "h2_3p_on_h1_3p_Lpre": {"features": fit_h2p_train["features"], "beta": fit_h2p_train["beta"],
                                            "se": fit_h2p_train["se"], "r2": fit_h2p_train["r2"], "n": fit_h2p_train["n"]},
                    "h2_pace_on_h1_pace_Lpre": {"features": fit_h2pace_train["features"], "beta": fit_h2pace_train["beta"],
                                                "se": fit_h2pace_train["se"], "r2": fit_h2pace_train["r2"],
                                                "n": fit_h2pace_train["n"]},
                },
                "oos_2026_27": {
                    "h2_on_h1_3p_pace_resid_Lpre": {"features": fit_h2_oos_mech["features"],
                                                    "beta": fit_h2_oos_mech["beta"], "se": fit_h2_oos_mech["se"],
                                                    "r2": fit_h2_oos_mech["r2"], "n": fit_h2_oos_mech["n"]},
                    "h2_3p_on_h1_3p_Lpre": {"features": fit_h2p_oos["features"], "beta": fit_h2p_oos["beta"],
                                            "se": fit_h2p_oos["se"], "r2": fit_h2p_oos["r2"], "n": fit_h2p_oos["n"]},
                    "h2_pace_on_h1_pace_Lpre": {"features": fit_h2pace_oos["features"], "beta": fit_h2pace_oos["beta"],
                                                "se": fit_h2pace_oos["se"], "r2": fit_h2pace_oos["r2"],
                                                "n": fit_h2pace_oos["n"]},
                },
                "conditioning_thresholds_train_2025_26": {
                    "h1_3p_q80": q3, "pace_resid_q80": qp,
                    "pace_regression_on_Lpre_beta": pace_coef,
                    "pace_regression_r2": pace_fit["r2"],
                    "extreme_3p_rate_train": float(h25["extreme_3p"].mean()),
                    "pace_anomaly_rate_train": float(h25["pace_anom"].mean()),
                    "conditioned_rate_train": float(h25["cond"].mean()),
                },
            },
        },
        "arm_a_observed_live_real_asks": {
            "description": "Observed-live: real Kalshi pregame Over ask at the pregame main line + real Kalshi live Q3-start Under ask at the live main line; outcomes from game_results. Earliest period==3 snapshot treated as halftime proxy.",
            "panel": obs_meta,
            "buckets_delta_L": arm_a_buckets,
            "grid": arm_a_grid,
            "program_all_games_plus_triggered_hedge": arm_a_programs,
            "sizing_variants": arm_a_sizing,
            "conditioning": arm_a_cond,
        },
        "arm_b_modeled_live_walk_forward": {
            "description": f"Modeled-live walk-forward: fit final-total OLS + Student-t residual on 2025-26 (n={len(h25)}), apply OOS to 2026-27 partial season (n={len(oos)}, {oos_meta['oos_date_min']}..{oos_meta['oos_date_max']}). Prices: pregame Over = DraftKings no-vig over probability + 0.5c half-spread; live Under ask = 0.51 (median observed F3 live main-line Under ask). Clearly modeled-live/modeled-price, not real Kalshi ask certification.",
            "panel": oos_meta,
            "buckets_delta_L": arm_b_buckets,
            "grid": arm_b_grid,
            "program_all_games_plus_triggered_hedge": arm_b_programs,
            "sizing_variants": arm_b_sizing,
            "conditioning": arm_b_cond,
            "price_sensitivity_main_cell": price_sens,
        },
        "supplementary_2025_26_chronological_splits": supp,
        "promotion": promotion,
        "guardrail_audits": {
            "fs_parlay_legs": cov.get("fs_parlay_legs_audit"),
            "fallback_1h_exclusions": {
                "2023_24": {"games_with_total_line": by_season["2023-24"]["with_total_line"],
                            "games_with_1h_scores": by_season["2023-24"]["with_1h_scores"],
                            "used": False},
                "2024_25": {"games_with_total_line": by_season["2024-25"]["with_total_line"],
                            "games_with_1h_scores": by_season["2024-25"]["with_1h_scores"],
                            "used": False},
            },
            "maker_sim": maker_out,
            "maker_fee_schedule_note": "maker fee schedule columns in grid by_slippage are fee-schedule sensitivities only (hypothetical passive fill at the quoted ask), NOT maker-fill ROI claims. shadow_sim has no KXNBATOTAL series and only 10 dates (<15), so the NBA fill-adverse-selection simulation is diagnostic (NBA prop series) and cannot certify NBA total maker fills.",
        },
        "frozen_eval": {
            "observed_live_under": frozen_obs,
            "modeled_oos_under": frozen_mod,
        },
        "limitations": [
            f"Local 1H team scores exist only for 2025-26 (n={len(h25)}) and 2026-27 partial (n={len(oos)}); 2023-24 (n={by_season['2023-24']['n_games']}) and 2024-25 (n={by_season['2024-25']['n_games']}) have closing totals but zero 1H scores locally, so a 4-season walk-forward is not possible.",
            f"2026-27 is a partial OOS season ({oos_meta['oos_date_min']}..{oos_meta['oos_date_max']}, {len(oos)} games, {oos_meta['oos_dates']} ET dates); the primary OOS split is a single chronological train->test fold (2025-26 -> 2026-27), with supplementary within-2025-26 chronological splits.",
            f"Observed-live real-ask panel is small: {obs_meta['n_events_with_pregame_quote']} games with pregame + live Q3-start quotes, {obs_meta['n_events_with_pregame_and_outcome']} with outcomes on {obs_meta['n_dates']} ET dates; the largest qualifying trigger+cap cell has {max_a_qual} games, below the 100-game gate.",
            "The observed-live panel's live quote is the earliest period==3 snapshot (~Q3 start, median sec_rem ~1345/1440 of Q3), a practical proxy for the halftime line; the true halftime line may differ slightly.",
            "Arm B prices and live lines are model-derived/modeled proxies (DraftKings no-vig + half-spread for pregame Over; fixed 0.51 for live Under; model L_ht), not real historical Kalshi totality asks for 2026-27; results shift with the price sensitivity table.",
            "Pair-conditional ROI on triggered games conditions on a fast 1H that cannot be known pregame: the pregame Over must be carried in all games for the strategy to be ex-ante implementable, so the program ROI (pregame Over all games + live Under on triggers) is the tradable measure and is negative.",
            f"1H 3P%/pace play-by-play coverage is incomplete (slim {int(h25['h1_3p'].notna().sum())}/{len(h25)} in 2025-26; v2 {int(oos['stats_avail'].sum())}/{len(oos)} in 2026-27; {int(obs['stats_avail'].sum())}/{len(obs)} observed F3); missing stats are treated as not-conditioned.",
            "No live Kalshi total order-book history exists for 2026-27 pregame/live quotes; maker fill semantics cannot be certified for KXNBATOTAL (shadow_sim lacks KXNBATOTAL rows).",
        ],
        "artifacts": {
            "script": os.path.relpath(__file__, ROOT),
            "report_md": os.path.relpath(MD_PATH, ROOT),
            "metrics_json": os.path.relpath(JSON_PATH, ROOT),
            "frozen_eval_summary_json": os.path.relpath(EVAL_SUMMARY_PATH, ROOT),
            "frozen_evaluator_py": "research/freebuff_runs/frozen_evaluator.py",
            "blind_recompute_py": "research/freebuff_runs/blind_recompute.py",
            "verify_study_evidence_py": "research/freebuff_runs/verify_study_evidence.py",
            "maker_fill_simulator_py": "research/freebuff_runs/maker_fill_simulator.py",
            "shadow_sim_parquet": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            "hist_pkl": "research/freebuff_runs/slq059_work/hist.pkl",
        },
    }
    r = clean_val(r)
    with open(JSON_PATH, "w") as f:
        json.dump(r, f, indent=1, allow_nan=False)

    # compact frozen eval summary artifact
    eval_summary = {
        "study": "XRES-036",
        "timestamp_utc": r["timestamp_utc"],
        "observed_live_under": frozen_obs,
        "modeled_oos_under": frozen_mod,
        "note": "Compact frozen_evaluator + blind_recompute metrics for the single-leg live Under table; raw prediction CSVs were deleted after eval per disk hygiene.",
    }
    with open(EVAL_SUMMARY_PATH, "w") as f:
        json.dump(clean_val(eval_summary), f, indent=1, allow_nan=False)

    write_md(r)
    log(f"wrote {JSON_PATH} and {MD_PATH}")

    # clean work dir (raw prediction dumps deleted)
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log("cleanup complete; done")


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------
def write_md(r):
    v = r["promotion"]
    cov = r["coverage"]
    md = r["model"]
    g = cov["global"]
    L = []
    L.append("# XRES-036: NBA Halftime Live-Total Middle Corridor & Asymmetric 2H Under Weighting (Walk-Forward)")
    L.append("")
    L.append(f"**Study ID:** XRES-036 | **Authored by:** X Alpha Scanner | **Timestamp:** {r['timestamp_utc']}")
    L.append(f"**Final promotion verdict: {v['final_verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}, promoted={v['promotion_recommended']}). "
             "The strategy is **not promoted**: the ex-ante tradable program (pregame Over in all games + live Under on triggered cost-capped games) has negative OOS ROI at 2c slippage in both arms, "
             "the observed-live real-ask arm never reaches 100 qualifying games, and the positive pair-conditional ROI in the modeled-live arm is a selection on the fast-1H trigger that is unknown pregame.")
    L.append("")
    L.append("Artifacts: `research/freebuff_runs/xres036_nba_halftime_live_total_middle_corridor.py`, "
             "`research/freebuff_runs/xres036_nba_halftime_live_total_middle_corridor.json`, this report, and "
             "`research/freebuff_runs/xres036_frozen_eval_summary.json`.")
    L.append("")
    L.append("## 0. Headline findings")
    m_b = v["modeled_live_walk_forward"]["main_cell_delta8_cap107"]
    m_a = v["observed_live_real_ask"]["main_cell_delta8_cap107"]
    pb = v["modeled_live_walk_forward"]["main_program_delta8_cap107"]
    pa = v["observed_live_real_ask"]["main_program_delta8_cap107"]
    if m_a:
        L.append(f"- **Observed-live real Kalshi asks (Arm A, n={cov['observed_live_panel']['n_events_with_pregame_and_outcome']}, {cov['observed_live_panel']['n_dates']} ET dates):** "
                 f"delta>=8 & C_max<=1.07 has n={m_a['n']} qualifying games, middle hit rate {fmt(m_a['hit_rate'],3,True)} vs 0c break-even {fmt(m_a['breakeven_hit_rate_0c'],3,True)}, "
                 f"pair-conditional ROI at 2c={fmt(m_a['at_2c']['roi'],3,True)} (95% CI gid [{fmt(m_a['at_2c']['ci_roi_gid'][0] if m_a['at_2c']['ci_roi_gid'] else None,3,True)}, "
                 f"{fmt(m_a['at_2c']['ci_roi_gid'][1] if m_a['at_2c']['ci_roi_gid'] else None,3,True)}]). "
                 f"Sample is <100 so the gate fails.")
    if m_b:
        L.append(f"- **Modeled-live walk-forward (Arm B, 2025-26 train n={cov['historical_1h_by_season']['2025-26']['with_1h_scores']} -> 2026-27 OOS n={cov['modeled_oos_panel']['oos_universe']}, {cov['modeled_oos_panel']['oos_dates']} ET dates):** "
                 f"delta>=8 & C_max<=1.07 has n={m_b['n']} qualifying games, middle hit rate {fmt(m_b['hit_rate'],3,True)} vs 0c break-even {fmt(m_b['breakeven_hit_rate_0c'],3,True)}, "
                 f"pair-conditional ROI at 2c={fmt(m_b['at_2c']['roi'],3,True)}; this is the only cell meeting n>=100 and positive conditional-pair ROI with positive CI lower bound under the base modeled price proxy.")
    if pa:
        L.append(f"- **Ex-ante program Arm A (pregame Over in all {pa['n_universe']} games + Under on {pa['n_hedged']} triggered/capped games):** "
                 f"OOS ROI at 2c={fmt(pa['roi_program_2c'],3,True)} (pregame Over alone {fmt(pa['roi_pregame_over_only'],3,True)}; live Under leg alone {fmt(pa['roi_live_under_leg_standalone'],3,True)}).")
    if pb:
        L.append(f"- **Ex-ante program Arm B (pregame Over in all {pb['n_universe']} games + Under on {pb['n_hedged']} triggered/capped games):** "
                 f"OOS ROI at 2c={fmt(pb['roi_program_2c'],3,True)} (pregame Over alone {fmt(pb['roi_pregame_over_only'],3,True)}; live Under leg alone {fmt(pb['roi_live_under_leg_standalone'],3,True)}). "
                 "The positive conditional-pair ROI is offset by the pregame Over carried in untriggered games.")
    L.append(f"- **2H regression & calibration:** 2H total = {fmt(md['two_h_regression_train_2025_26']['beta'][0],3)} + ({fmt(md['two_h_regression_train_2025_26']['beta'][1],3)})*S_1H + {fmt(md['two_h_regression_train_2025_26']['beta'][2],3)}*L_pre (train R2={fmt(md['two_h_regression_train_2025_26']['r2'],3)}); "
             f"OOS 2026-27 2H RMSE={fmt(md['two_h_regression_oos_2026_27']['h2_metrics']['rmse'],2)}, R2={fmt(md['two_h_regression_oos_2026_27']['h2_metrics']['r2_vs_actual'],3)}. "
             f"OOS Brier of model P(Under at L_ht_model)={fmt(md['probability_calibration_oos_2026_27']['under_leg_model']['brier'],4)} (ECE={fmt(md['probability_calibration_oos_2026_27']['under_leg_model']['ece_10bin'],4)}), "
             f"P(middle) Brier={fmt(md['probability_calibration_oos_2026_27']['middle_conditional_model']['brier'],4)}.")
    L.append(f"- **Asymmetric Under overweighting:** no 2H 3P%/pace regression mechanism found in 2025-26 train "
             f"(H2 total on 1H 3P% coef {fmt(md['mechanism_1h_3p_pace']['train_2025_26']['h2_on_h1_3p_pace_resid_Lpre']['beta'][1],2)} pts per 1.0 3P%, SE {fmt(md['mechanism_1h_3p_pace']['train_2025_26']['h2_on_h1_3p_pace_resid_Lpre']['se'][1],2)}; "
             f"H2 3P% on 1H 3P% coef {fmt(md['mechanism_1h_3p_pace']['train_2025_26']['h2_3p_on_h1_3p_Lpre']['beta'][1],3)}, SE {fmt(md['mechanism_1h_3p_pace']['train_2025_26']['h2_3p_on_h1_3p_Lpre']['se'][1],3)}); "
             "overweighting the Under leg does not improve Sharpe or tail drawdown.")
    L.append("")
    L.append("## 1. Data, coverage and guardrails")
    L.append(f"- **F3 coverage gate (CoS-064):** quote_time_log unique legs={g['quote_time_log']['unique_legs']:,}, ET dates={g['quote_time_log']['et_dates']} ({g['quote_time_log']['date_min']}..{g['quote_time_log']['date_max']}); "
             f"results.jsonl rows={g['results_jsonl']['n_rows']:,}, settled binary={g['results_jsonl']['n_settled_binary']:,}, settled ET dates={g['results_jsonl']['unique_settled_dates']}; gate={g['full_f3_coverage_gate']}.")
    L.append(f"- **Guardrail 1 (real-vig):** fs_parlay_legs NBA audit `{g.get('fs_parlay_legs_audit')}`; translated_main_fair rows used=0. Arm A uses real Kalshi asks; Arm B uses DraftKings real-vig no-vig fair + spread proxy and modeled live ask (clearly separated).")
    L.append(f"- **Guardrail 2 (ET joins):** all UTC timestamps converted to America/New_York ET `slate_date`; quote-log ET date vs game_events game_date mismatches = {r['guardrails']['et_date_audit_quote_log_vs_game_events_mismatches']}; no UTC[:10] slicing. Observed-live F3 panel has {cov['observed_live_panel']['n_dates']} ET dates; full quote/results F3 gate passed.")
    L.append(f"- **Historical game/1H coverage by season:** {cov['historical_1h_by_season']}. Local 1H team scores exist only for 2025-26 (n={cov['historical_1h_by_season']['2025-26']['with_1h_scores']}) and 2026-27 partial (n={cov['modeled_oos_panel']['oos_universe']}); "
             f"2023-24 (n={cov['historical_1h_by_season']['2023-24']['n_games']}) and 2024-25 (n={cov['historical_1h_by_season']['2024-25']['n_games']}) have closing totals but no local 1H scores, so they are excluded from the corridor universe and documented.")
    sp = cov["stats_parsing"]
    L.append(f"- **1H 3P%/pace play-by-play coverage:** slim parsed {sp['slim_files_parsed']} files (matched 2025-26 {sp['slim_matched_2025_26']}/{cov['historical_1h_by_season']['2025-26']['with_1h_scores']}); v2 parsed {sp['v2_files_parsed']} files (matched 2026-27 OOS {sp['v2_matched_2026_27_oos']}/{cov['modeled_oos_panel']['oos_universe']} = {fmt(sp['v2_matched_2026_27_oos_share'],3,True)}; observed F3 {sp['v2_matched_f3_observed']}/{cov['observed_live_panel']['n_events_with_pregame_and_outcome']} = {fmt(sp['v2_matched_f3_observed_share'],3,True)}).")
    op = cov["observed_live_panel"]
    L.append(f"- **Observed-live F3 panel:** live main events={op['n_live_main_events']} (new schema {op['n_new_schema_main_events']}, v1 {op['n_v1_main_events']}); with pregame quote={op['n_events_with_pregame_quote']}; with pregame+outcome={op['n_events_with_pregame_and_outcome']}; ET dates={op['n_dates']}. "
             f"Pregame Over ask mean {fmt(op['pregame_over_ask_mean'],3)} (median {fmt(op['pregame_over_ask_median'],3)}); live Under ask mean {fmt(op['live_under_ask_mean'],3)} (median {fmt(op['live_under_ask_median'],3)}); "
             f"C0 taker mean {fmt(op['C0_taker_mean'],3)} (min {fmt(op['C0_taker_min'],3)}, max {fmt(op['C0_taker_max'],3)}).")
    mp = cov["modeled_oos_panel"]
    L.append(f"- **Modeled-live OOS panel:** DraftKings total selected last observed pregame row per event; events={mp['events_total']}, with results={mp['events_with_results']}, OOS universe={mp['oos_universe']} across {mp['oos_dates']} ET dates ({mp['oos_date_min']}..{mp['oos_date_max']}); selected closing statuses `{mp['closing_status_counts_selected']}`.")
    L.append(f"- **Guardrail 3 (maker sim):** `maker_fill_simulator.py` run on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`; shadow rows={r['guardrail_audits']['maker_sim'].get('shadow_cache_rows')}, NBA rows={r['guardrail_audits']['maker_sim'].get('nba_rows')}, NBA dates={r['guardrail_audits']['maker_sim'].get('nba_dates')}, has KXNBATOTAL={r['guardrail_audits']['maker_sim'].get('has_kxnbatotal')}. "
             "No maker-priced ROI or EDGE claim is made; maker fee-schedule columns are fee-sensitivity only, and the NBA prop fill-adverse-selection diagnostic is reported in Section 7.")
    L.append("")
    L.append("## 2. Method")
    L.append("- **Universe:** games with pregame closing total L_pre, 1H score S_1H, and a live halftime total line L_ht (observed-live real Kalshi Q3-start line in Arm A; modeled-live out-of-sample line in Arm B), plus final total F. Middle corridor = L_pre < F < L_ht.")
    L.append("- **Modeled live line (strictly OOS):** OLS final_total ~ 1 + S_1H + L_pre fit on 2025-26; L_ht_model = floor(pred_final) + 0.5 (nearest half-point line, ties up). Student-t residuals (grid df fit on train residuals) give calibrated probabilities P(F>L_pre), P(F<L_ht), P(middle).")
    L.append("- **Triggers:** delta_L = L_ht - L_pre in {+8,+10,+12,+15,+18}, interpreted as delta_L >= threshold (entry when the fast-1H shift reaches the threshold); exact delta_L bucket counts are also reported.")
    L.append("- **Cost cap:** p_over + p_under + Kalshi fees <= C_max, C_max in {1.03,1.05,1.07}, evaluated on decision-time (0c) taker asks+fees.")
    L.append("- **Equal sizing (1.0x Over / 1.0x Under):** cost C_total = p_over + p_under + f(p_over) + f(p_under), f(p)=ceil(0.07*p*(1-p)*100)/100 per contract; middle payout 2.00 -> profit 2.00-C_total; outside payout 1.00 -> loss C_total-1.00; break-even middle hit rate = mean(C_total-1.00).")
    L.append("- **Asymmetric Under overweight:** 1.0x Over / w_u Under, w_u in {1.25,1.50}; evaluated unconditionally on all qualifiers, mixed (overweight only on conditioned games, equal otherwise), and on the conditioned subset. Conditioned = extreme 1H 3P% (>= 80th pct train) OR 1H pace anomaly (pace residual vs L_pre >= 80th pct train).")
    L.append("- **Slippage & fees:** 0c, 1c, 2c, 3c added to each leg's ask; taker rate 0.07; maker fee schedules 0.0 (standard) and 0.0175 (maker_fee) shown as hypothetical fee-schedule sensitivity only (no maker-fill claim).")
    L.append("- **Metrics:** sample counts per season and delta_L bucket, empirical middle hit rate vs break-even hit rate, net ROI% = sum(net)/sum(cost), Brier/ECE/calibration of the 2H regression and probability model, max drawdown of chronological cumulative P&L, Sharpe per bet, game-cluster and date-cluster bootstrap 95% CI on OOS ROI (B=2000), one-sided p (ROI<=0), Benjamini-Hochberg q across grid cells.")
    L.append(f"- **Walk-forward:** fit 2025-26 (n={cov['historical_1h_by_season']['2025-26']['with_1h_scores']}) -> OOS test 2026-27 partial (n={cov['modeled_oos_panel']['oos_universe']}, {cov['modeled_oos_panel']['oos_date_min']}..{cov['modeled_oos_panel']['oos_date_max']}), zero lookahead. Supplementary within-2025-26 chronological folds (N1 cutoff 2026-02-01; N2 cutoff 2026-03-01) are reported separately.")
    L.append("- **Two ROI views (kept separate):** (i) pair-conditional ROI on triggered/cost-capped games, which conditions on a fast 1H; (ii) ex-ante program ROI: buy pregame Over in every universe game, add live Under only on triggered/cost-capped games. Only (ii) is implementable without knowing the 1H trigger pregame.")
    L.append("")
    L.append("## 3. 2H regression, validation and calibration")
    tff = md["final_total_regression_train_2025_26"]
    L.append(f"- **Train 2025-26 final-total regression:** n={tff['n']}, features {tff['features']}, beta {[round(x,4) for x in tff['beta']]}, SE {[round(x,4) for x in tff['se']]}, R2={fmt(tff['r2'],3)}, RMSE={fmt(tff['rmse'],2)}, MAE={fmt(tff['mae'],2)}; Student-t residual mu={fmt(tff['residual_t']['mu'],3)}, scale={fmt(tff['residual_t']['scale'],3)}, df={fmt(tff['residual_t']['df'],0)}.")
    tf2 = md["two_h_regression_train_2025_26"]
    L.append(f"- **Train 2H total regression:** n={tf2['n']}, features {tf2['features']}, beta {[round(x,4) for x in tf2['beta']]}, SE {[round(x,4) for x in tf2['se']]}, R2={fmt(tf2['r2'],3)}, RMSE={fmt(tf2['rmse'],2)}; H2 on L_pre only beta {[round(x,4) for x in tf2['h2_on_Lpre_only']['beta']]}, R2={fmt(tf2['h2_on_Lpre_only']['r2'],3)}.")
    o2 = md["two_h_regression_oos_2026_27"]["h2_metrics"]
    L.append(f"- **OOS 2026-27 2H regression:** n={o2['n']}, RMSE={fmt(o2['rmse'],2)}, MAE={fmt(o2['mae'],2)}, R2={fmt(o2['r2_vs_actual'],3)}, bias(pred-actual)={fmt(o2['bias_pred_minus_actual'],3)}.")
    L.append(f"- **Observed-live line validation (Arm A n={md['observed_live_line_validation']['n']}):** corr(model L_ht, observed L_ht)={fmt(md['observed_live_line_validation']['corr_model_L_ht_vs_observed_L_ht'],3)}, "
             f"MAE={fmt(md['observed_live_line_validation']['mae_model_minus_observed_L_ht'],2)}, bias(model-observed)={fmt(md['observed_live_line_validation']['bias_model_minus_observed_L_ht'],2)}; "
             f"corr(delta model, delta observed)={fmt(md['observed_live_line_validation']['corr_model_delta_vs_observed_delta'],3)}; observed delta mean/sd={fmt(md['observed_live_line_validation']['observed_L_ht_minus_L_pre_mean'],2)}/{fmt(md['observed_live_line_validation']['observed_L_ht_minus_L_pre_sd'],2)}, model delta mean/sd={fmt(md['observed_live_line_validation']['model_L_ht_minus_L_pre_mean'],2)}/{fmt(md['observed_live_line_validation']['model_L_ht_minus_L_pre_sd'],2)}.")
    pc = md["probability_calibration_oos_2026_27"]
    L.append(f"- **OOS 2026-27 probability scores:** Under-leg model Brier={fmt(pc['under_leg_model']['brier'],4)} (base-rate {fmt(pc['under_leg_model']['brier_base_rate'],4)}, skill {fmt(pc['under_leg_model']['brier_skill_vs_base'],3)}, ECE={fmt(pc['under_leg_model']['ece_10bin'],4)}, cal slope={fmt(pc['under_leg_model']['calibration_slope_ols'],3)}); "
             f"Middle model Brier={fmt(pc['middle_conditional_model']['brier'],4)} (ECE={fmt(pc['middle_conditional_model']['ece_10bin'],4)}); Over-leg model Brier={fmt(pc['over_leg_model']['brier'],4)} (ECE={fmt(pc['over_leg_model']['ece_10bin'],4)}).")
    L.append(f"- **Observed-live model vs real Kalshi ask (n={md['observed_live_probability_scores']['under_leg_model']['n']}):** Under-leg model Brier={fmt(md['observed_live_probability_scores']['under_leg_model']['brier'],4)} (ECE={fmt(md['observed_live_probability_scores']['under_leg_model']['ece_10bin'],4)}) vs market ask Brier={fmt(md['observed_live_probability_scores']['under_leg_market_ask']['brier'],4)} (ECE={fmt(md['observed_live_probability_scores']['under_leg_market_ask']['ece_10bin'],4)}); Middle model Brier={fmt(md['observed_live_probability_scores']['middle_model']['brier'],4)}.")
    mech = md["mechanism_1h_3p_pace"]
    L.append(f"- **Mechanism (train 2025-26):** H2 total on 1H 3P%/pace_resid/L_pre beta {[round(x,3) for x in mech['train_2025_26']['h2_on_h1_3p_pace_resid_Lpre']['beta']]} SE {[round(x,3) for x in mech['train_2025_26']['h2_on_h1_3p_pace_resid_Lpre']['se']]} R2={fmt(mech['train_2025_26']['h2_on_h1_3p_pace_resid_Lpre']['r2'],3)}; "
             f"H2 3P% on 1H 3P% beta {[round(x,3) for x in mech['train_2025_26']['h2_3p_on_h1_3p_Lpre']['beta']]} SE {[round(x,3) for x in mech['train_2025_26']['h2_3p_on_h1_3p_Lpre']['se']]}; H2 pace on 1H pace beta {[round(x,3) for x in mech['train_2025_26']['h2_pace_on_h1_pace_Lpre']['beta']]} SE {[round(x,3) for x in mech['train_2025_26']['h2_pace_on_h1_pace_Lpre']['se']]}.")
    L.append(f"- **Conditioning thresholds (train 2025-26 only):** 1H 3P% q80={fmt(mech['conditioning_thresholds_train_2025_26']['h1_3p_q80'],4)}, pace residual q80={fmt(mech['conditioning_thresholds_train_2025_26']['pace_resid_q80'],3)}; conditioned rate train={fmt(mech['conditioning_thresholds_train_2025_26']['conditioned_rate_train'],3,True)}; OOS 2026-27 stats available {arm_b_cond_n(r)}.")
    L.append("")
    L.append("## 4. Arm A — Observed-live real Kalshi asks (F3 Dec-2026)")
    L.append("Real pregame Kalshi Over ask + real Q3-start Kalshi Under ask at the live main line; middle corridor payoff with taker fees. Pair-conditional view conditions on trigger.")
    L.append("")
    L.append("| delta_L bucket | n | share | middle hit | mean delta | mean C0 takers |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for b in r["arm_a_observed_live_real_asks"]["buckets_delta_L"]:
        L.append(f"| {b['bucket']} | {b['n']} | {fmt(b['share'],3,True)} | {fmt(b['middle_hit_rate'],3,True)} | {fmt(b['mean_delta_L'],2)} | {fmt(b['mean_C0_taker'],3)} |")
    L.append("")
    L.append("Grid cells (taker fees, 2c slippage per leg; CI = 95% game-cluster bootstrap):")
    L.append("| delta>= | C_max | n | hit | break-even 0c | ROI 0c | ROI 1c | ROI 2c | ROI 3c | ROI 2c CI (gid) | Sharpe | max DD |")
    L.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for c in r["arm_a_observed_live_real_asks"]["grid"]:
        if c["n"] == 0:
            continue
        by = {b["slippage_cents_per_leg"]: b for b in c["by_slippage"]}
        a = c["at_2c"]
        ci = a.get("ci_roi_gid")
        ci_s = f"[{fmt(ci[0],3,True)}, {fmt(ci[1],3,True)}]" if ci else "n/a"
        L.append(f"| {c['delta_threshold']} | {fmt(c['c_max'],2)} | {c['n']} | {fmt(c['hit_rate'],3,True)} | {fmt(c['breakeven_hit_rate_0c'],3,True)} | "
                 f"{fmt(by[0]['roi_taker'],3,True)} | {fmt(by[1]['roi_taker'],3,True)} | {fmt(by[2]['roi_taker'],3,True)} | {fmt(by[3]['roi_taker'],3,True)} | {ci_s} | {fmt(a.get('sharpe_per_bet'),2)} | {fmt(a.get('max_dd'),3)} |")
    L.append("")
    L.append(f"Ex-ante program (pregame Over in all {cov['observed_live_panel']['n_events_with_pregame_and_outcome']} games + Under only on triggered/capped games), 2c slippage cells:")
    L.append("| delta>= | C_max | n hedged | program ROI 2c | Over-only ROI | Under-leg standalone ROI | program CI (gid) |")
    L.append("|---:|---:|---:|---:|---:|---:|---|")
    for p in v["observed_live_real_ask"]["program_gate"]["cells"]:
        ci = p.get("ci_program_gid")
        ci_s = f"[{fmt(ci[0],3,True)}, {fmt(ci[1],3,True)}]" if ci else "n/a"
        L.append(f"| {p['delta_threshold']} | {fmt(p['c_max'],2)} | {p['n_hedged']} | {fmt(p['roi_program_2c'],3,True)} | {fmt(p['roi_pregame_over_only'],3,True)} | {fmt(p['roi_live_under_leg_standalone'],3,True)} | {ci_s} |")
    L.append("")
    L.append("Asymmetric Under sizing (Arm A, delta>=8, C_max<=1.07, taker 2c; w_u applied to all / mixed conditional / conditional subset):")
    L.append("| w_u | mode | n | hit | ROI 2c | CI (gid) | Sharpe | max DD | worst trade |")
    L.append("|---:|---|---:|---:|---:|---|---:|---:|---:|")
    for s in r["arm_a_observed_live_real_asks"]["sizing_variants"]:
        if s["delta_threshold"] != 8 or abs(s["c_max"] - 1.07) > 1e-9:
            continue
        ci = s.get("ci_roi_gid")
        ci_s = f"[{fmt(ci[0],3,True)}, {fmt(ci[1],3,True)}]" if ci else "n/a"
        L.append(f"| {s['w_u']:.2f} | {s['mode']} | {s['n']} | {fmt(s['hit_rate'],3,True)} | {fmt(s['roi'],3,True)} | {ci_s} | {fmt(s.get('sharpe_per_bet'),2)} | {fmt(s.get('max_dd'),3)} | {fmt(s.get('worst_trade_net'),3)} |")
    L.append("")
    L.append("## 5. Arm B — Modeled-live chronological walk-forward 2025-26 -> 2026-27 OOS")
    L.append("Prices are modeled proxies (DraftKings no-vig over prob + 0.5c half-spread; live Under ask = 0.51) and L_ht is the calibrated OOS model line: modeled-live/modeled-price, NOT real Kalshi asks.")
    L.append("")
    L.append("| delta_L bucket | n | share | middle hit | mean delta | mean C0 takers |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for b in r["arm_b_modeled_live_walk_forward"]["buckets_delta_L"]:
        L.append(f"| {b['bucket']} | {b['n']} | {fmt(b['share'],3,True)} | {fmt(b['middle_hit_rate'],3,True)} | {fmt(b['mean_delta_L'],2)} | {fmt(b['mean_C0_taker'],3)} |")
    L.append("")
    L.append("Grid cells (taker fees, 2c slippage; CI = 95% game-cluster bootstrap; BH q on one-sided gid p):")
    L.append("| delta>= | C_max | n | hit | break-even 0c | ROI 0c | ROI 1c | ROI 2c | ROI 3c | ROI 2c CI (gid) | p one-sided | q BH | Sharpe | max DD |")
    L.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|")
    for c in r["arm_b_modeled_live_walk_forward"]["grid"]:
        if c["n"] == 0:
            continue
        by = {b["slippage_cents_per_leg"]: b for b in c["by_slippage"]}
        a = c["at_2c"]
        ci = a.get("ci_roi_gid")
        ci_s = f"[{fmt(ci[0],3,True)}, {fmt(ci[1],3,True)}]" if ci else "n/a"
        L.append(f"| {c['delta_threshold']} | {fmt(c['c_max'],2)} | {c['n']} | {fmt(c['hit_rate'],3,True)} | {fmt(c['breakeven_hit_rate_0c'],3,True)} | "
                 f"{fmt(by[0]['roi_taker'],3,True)} | {fmt(by[1]['roi_taker'],3,True)} | {fmt(by[2]['roi_taker'],3,True)} | {fmt(by[3]['roi_taker'],3,True)} | {ci_s} | "
                 f"{fmt(a.get('p_one_sided_gid'),3)} | {fmt(a.get('q_bh_gid'),3)} | {fmt(a.get('sharpe_per_bet'),2)} | {fmt(a.get('max_dd'),3)} |")
    L.append("")
    L.append(f"Ex-ante program (pregame Over in all {cov['modeled_oos_panel']['oos_universe']} OOS games + Under only on triggered/capped games), 2c slippage cells:")
    L.append("| delta>= | C_max | n hedged | program ROI 2c | Over-only ROI | Under-leg standalone ROI | program CI (gid) |")
    L.append("|---:|---:|---:|---:|---:|---:|---|")
    for p in v["modeled_live_walk_forward"]["program_gate"]["cells"]:
        ci = p.get("ci_program_gid")
        ci_s = f"[{fmt(ci[0],3,True)}, {fmt(ci[1],3,True)}]" if ci else "n/a"
        L.append(f"| {p['delta_threshold']} | {fmt(p['c_max'],2)} | {p['n_hedged']} | {fmt(p['roi_program_2c'],3,True)} | {fmt(p['roi_pregame_over_only'],3,True)} | {fmt(p['roi_live_under_leg_standalone'],3,True)} | {ci_s} |")
    L.append("")
    L.append("Asymmetric Under sizing (Arm B, delta>=8, C_max<=1.07, taker 2c):")
    L.append("| w_u | mode | n | hit | ROI 2c | CI (gid) | Sharpe | max DD | worst trade |")
    L.append("|---:|---|---:|---:|---:|---|---:|---:|---:|")
    for s in r["arm_b_modeled_live_walk_forward"]["sizing_variants"]:
        if s["delta_threshold"] != 8 or abs(s["c_max"] - 1.07) > 1e-9:
            continue
        ci = s.get("ci_roi_gid")
        ci_s = f"[{fmt(ci[0],3,True)}, {fmt(ci[1],3,True)}]" if ci else "n/a"
        L.append(f"| {s['w_u']:.2f} | {s['mode']} | {s['n']} | {fmt(s['hit_rate'],3,True)} | {fmt(s['roi'],3,True)} | {ci_s} | {fmt(s.get('sharpe_per_bet'),2)} | {fmt(s.get('max_dd'),3)} | {fmt(s.get('worst_trade_net'),3)} |")
    L.append("")
    L.append("Price sensitivity on Arm B main cell (delta>=8, C_max grid):")
    L.append("| price variant | p_over mean | p_under | n cap1.03 | ROI 2c cap1.03 | n cap1.05 | ROI 2c cap1.05 | n cap1.07 | ROI 2c cap1.07 | gate pass |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for ps in r["arm_b_modeled_live_walk_forward"]["price_sensitivity_main_cell"]:
        L.append(f"| {ps['variant']} | {fmt(ps['p_over_mean'],3)} | {fmt(ps['p_under_ask'],3)} | {ps.get('n_cap_1.03')} | {fmt(ps.get('roi_2c_cap_1.03'),3,True)} | "
                 f"{ps.get('n_cap_1.05')} | {fmt(ps.get('roi_2c_cap_1.05'),3,True)} | {ps.get('n_cap_1.07')} | {fmt(ps.get('roi_2c_cap_1.07'),3,True)} | {ps.get('gate_pass_any')} |")
    L.append("")
    L.append("Supplementary within-2025-26 chronological splits (modeled prices, no real 2026 odds):")
    L.append("| fold | n train | n test | test dates | OOS H2 RMSE | OOS H2 R2 | main cell n (delta>=8,cap1.07) | main hit | main ROI 2c taker | main CI gid |")
    L.append("|---|---:|---:|---|---:|---:|---:|---:|---:|---|")
    for sf in r["supplementary_2025_26_chronological_splits"]:
        mc = sf.get("main_cell_delta8_cap107") or {}
        a = (mc.get("at_2c") or {}) if mc else {}
        ci = a.get("ci_roi_gid")
        ci_s = f"[{fmt(ci[0],3,True)}, {fmt(ci[1],3,True)}]" if ci else "n/a"
        L.append(f"| {sf['fold']} | {sf.get('n_train')} | {sf.get('n_test')} | {sf.get('test_date_min')}..{sf.get('test_date_max')} | {fmt(sf.get('oos_h2_rmse'),2)} | {fmt(sf.get('oos_h2_r2'),3)} | "
                 f"{mc.get('n') if mc else 'n/a'} | {fmt(mc.get('hit_rate') if mc else None,3,True)} | "
                 f"{fmt((a.get('roi') if a else None),3,True)} | {ci_s} |")
    L.append("")
    L.append("## 6. Promotion gate & verdict")
    L.append(f"- **Criteria:** {v['criteria']}")
    ga = v["observed_live_real_ask"]["grid_gate"]
    gb = v["modeled_live_walk_forward"]["grid_gate"]
    L.append(f"- **Arm A observed-live gate:** cells with n>=100 = {len(ga['cells_with_n_ge_100'])}; passing cells = {len(ga['cells_passing_n_ge_100_positive_roi_ci'])}; high-Sharpe sub-regime cells = {len(ga['high_sharpe_subregime_cells'])}; pass={ga['pass_any']}.")
    L.append(f"- **Arm B modeled-live gate:** cells with n>=100 = {len(gb['cells_with_n_ge_100'])}; cells with n>=100 and positive ROI = {len(gb['cells_with_n_ge_100_positive_roi'])}; passing cells = {len(gb['cells_passing_n_ge_100_positive_roi_ci'])}; high-Sharpe sub-regime cells = {len(gb['high_sharpe_subregime_cells'])}; pass={gb['pass_any']}; min BH q={fmt(gb['min_q_bh'],3)}.")
    L.append(f"- **Tradable ex-ante program gate (n_universe>=100 and program ROI 2c>0 with CI lower>0):** Arm A pass={v['observed_live_real_ask']['program_gate']['pass']}, Arm B pass={v['modeled_live_walk_forward']['program_gate']['pass']}.")
    L.append(f"- **Conditional-pair numeric gate:** observed={v['conditional_pair_numeric_pass_observed']}, modeled={v['conditional_pair_numeric_pass_modeled']}; **tradable program gate:** {v['tradable_program_numeric_pass']}.")
    L.append(f"- **Final verdict: {v['final_verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}, promoted={v['promotion_recommended']}).")
    for line in v["rationale"]:
        L.append(f"  - {line}")
    L.append("")
    L.append("## 7. Guardrail 3 diagnostic: maker_fill_simulator on shadow_sim.parquet")
    ms = r["guardrail_audits"]["maker_sim"]
    L.append(f"- shadow cache rows={ms.get('shadow_cache_rows')}, dates={ms.get('shadow_dates')}; NBA rows={ms.get('nba_rows')}, NBA dates={ms.get('nba_dates')}, series={ms.get('nba_series')}, has KXNBATOTAL={ms.get('has_kxnbatotal')}.")
    cells = ms.get("cells") or {}
    for k, c in cells.items():
        if not c:
            continue
        L.append(f"- {k}: n={c['n']}, dates={c['n_dates']}, fill_rate_bid={fmt(c['fill_rate_bid'],3)}, y_all={fmt(c['y_all'],3)}, y_fill_bid={fmt(c['y_fill_bid'],3)}, "
                 f"adverse_vs_all_bid={fmt(c['adverse_vs_all_bid'],3)}, roi_fill_bid={fmt(c['roi_fill_bid'],3,True)}; ADVERSE-SELECTION at bid+1c: y_fill_1c={fmt(c['y_fill_1c'],3)}, adverse_vs_all_1c={fmt(c['adverse_vs_all_1c'],3)}.")
    L.append("- No maker-priced ROI or EDGE claim is made (shadow_sim lacks KXNBATOTAL and has only 9-10 dates < 15 coverage gate); maker fee schedule numbers are hypothetical fee-only sensitivities.")
    L.append("")
    L.append("## 8. Frozen evaluator & blind recompute (single-leg live Under)")
    for label, key in [(f"Observed-live real-ask Under leg (n={cov['observed_live_panel']['n_events_with_pregame_and_outcome']}, {cov['observed_live_panel']['n_dates']} dates)", "observed_live_under"),
                       (f"Modeled OOS Under leg (n={cov['modeled_oos_panel']['oos_universe']}, {cov['modeled_oos_panel']['oos_dates']} dates)", "modeled_oos_under")]:
        fo = r["frozen_eval"][key]
        mm = fo.get("metrics") or {}
        L.append(f"- **{label}:** variant `{fo.get('variant_id')}`, raw_rc={fo.get('raw_rc')}, blind={fo.get('blind_result')}; n={mm.get('n')}, hit={fmt(mm.get('hit_rate'),3,True)}, "
                 f"Brier model={fmt(mm.get('brier_model'),4)} vs market={fmt(mm.get('brier_market'),4)} (skill={fmt(mm.get('brier_skill_vs_market'),3)}), ECE={fmt(mm.get('ece_10bin'),4)}, "
                 f"ROI pre-fee={fmt(mm.get('roi_pre_fee'),3,True)}, ROI post-fee={fmt(mm.get('roi_post_fee'),3,True)}; compact details in `research/freebuff_runs/xres036_frozen_eval_summary.json`.")
    L.append("")
    L.append("## 9. Limitations")
    for lim in r["limitations"]:
        L.append(f"- {lim}")
    L.append("")
    L.append("## 10. Reproduce")
    L.append("```bash")
    L.append("python3 research/freebuff_runs/xres036_nba_halftime_live_total_middle_corridor.py")
    L.append("python3 research/freebuff_runs/verify_study_evidence.py research/freebuff_runs/xres036_nba_halftime_live_total_middle_corridor.json --min-n 50")
    L.append("```")
    L.append("")
    txt = "\n".join(L)
    with open(MD_PATH, "w") as f:
        f.write(txt + "\n")


def arm_b_cond_n(r):
    c = r["arm_b_modeled_live_walk_forward"]["conditioning"]["overall_stats_coverage"]
    return f"{c['n_stats_avail']}/{c['n']} ({fmt(c['n_stats_avail'] / max(c['n'], 1), 3, True)})"


if __name__ == "__main__":
    main()
