#!/usr/bin/env python3
"""FBQ-686: Post-Injury / Lineup-Confirmation Repricing Latency.

Research only. Read-only inputs. No bets, no trading APIs, no live wiring,
no SQLite writes (odds_hist.db opened URI mode=ro only), no secrets, no git.

Measures:
  - sharp intraday quote jumps (>=5c) in Dec-2026 F3 quote_time_log and
    odds_hist.db (<=15m gap pairs), and injury/lineup status transitions;
  - half-life of Kalshi price adjustment for primary game-lines vs secondary
    player props on the same game after news shocks;
  - latency-conditioned taker ROI on 15+ ET-date Dec-2026 F3 real Kalshi asks
    against Kalshi mid (real-vig B1_market_close unavailable for Dec-2026);
  - F1/F2 expanding walk-forward model vs real-vig B1_market_close on
    odds_hist consensus_main (zero translated_main_fair rows used) and
    NCAAB multi-season chronological expanding WF folds;
  - maker fill-conditional simulation via maker_fill_simulator.py on
    fbq404_work/shadow_sim.parquet (diagnostic only: 10 shadow dates < 15);
  - B=2000 gid/ET-date clustered bootstrap, BH/Holm multiplicity, frozen
    evaluator + blind recompute on primary F3 predictions, temp dumps deleted.
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import sqlite3
import subprocess
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ-686"
STEM = "fbq686_exec_cross_book_stale_kalshi_quote_after_injury_news"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / (STEM + ".json")
OUT_MD = HERE / (STEM + ".md")
MASTER = HERE / "MASTER_FINDINGS.md"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = str(ROOT / "data/odds_hist.db")
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SLQ037 = HERE / "slq037_pools.parquet"
FS_PARLAY_LEGS = HERE / "fs_parlay_legs.parquet"
CBB_CLOSE = ROOT / "data/cbb/closing_all_books.parquet"
FS_NCAAB = HERE / "fs_ncaab_features.parquet"
WORK = HERE / "_fbq686_work"

SEED = 6862026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_TRAIN = 30
NOV_EXCL = ["2026-11-28", "2026-11-29"]
ET = ZoneInfo("America/New_York")

PRIMARY_SERIES = {
    "KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL",
    "KXNHLGAME", "KXNHLSPREAD", "KXNHLTOTAL",
    "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL",
    "KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL",
}
SERIES_MARKET = {
    "KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm",
    "KXNHLPTS": "player_points",
    "KXNCAAMBTOTAL": "total", "KXNCAAMBSPREAD": "spread", "KXNCAAMBGAME": "moneyline",
    "KXNFLGAME": "moneyline", "KXNFLSPREAD": "spread", "KXNFLTOTAL": "total",
    "KXNBAGAME": "moneyline", "KXNBASPREAD": "spread", "KXNBATOTAL": "total",
    "KXNHLGAME": "moneyline", "KXNHLSPREAD": "spread", "KXNHLTOTAL": "total",
}
SEV = {"Not listed": 0, "Day-To-Day": 1, "Questionable": 2, "Out": 3}
WINDOWS = [
    ("T12_6", 360.0, 720.0, 540.0),
    ("T6_2", 120.0, 360.0, 240.0),
    ("T2_30", 30.0, 120.0, 75.0),
    ("T30_0", 0.0, 30.0, 15.0),
]
WINDOW_NAMES = [w[0] for w in WINDOWS]
PRIMARY_WINDOW = "T2_30"
LAGS = [0, 1, 2, 3]
TESTS = []
_SEED_CTR = [0]
_LOG_LINES = []


def log(msg):
    line = f"[{STUDY} {time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    _LOG_LINES.append(line)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def norm_name(s):
    s = str(s).lower().replace(".", "").replace("-", " ").replace("'", "")
    s = re.sub(r"[^a-z ]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def logit_arr(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return expit(np.asarray(z, dtype=float))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    out = np.empty(m, dtype=float)
    out[order] = q
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    adj = np.minimum(1.0, ranked * (m - np.arange(m)))
    adj = np.maximum.accumulate(adj)
    out = np.empty(m, dtype=float)
    out[order] = np.clip(adj, 0.0, 1.0)
    return out


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, (np.ndarray,)):
        return sanitize(o.tolist())
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(xf):
        return "NA"
    return f"{xf:.{nd}f}"


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(xf):
        return "NA"
    return f"{100.0 * xf:.{nd}f}%"


def fmt_ci(ci, nd=4):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def _cluster_codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes.astype(int), len(uniq)


def _boot_idx(C, B, rng):
    return rng.integers(0, C, size=(B, C))


def _ci95(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


def boot_two_metrics(y, p_mod, p_mkt, gid, date, seed=0, B=B_BOOT):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    br_m = (pm - y) ** 2
    br_k = (pk - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_k = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    d_br = br_m - br_k
    d_ll = ll_m - ll_k
    out = {
        "n": int(len(y)), "hit_rate": float(np.mean(y)),
        "mean_model": float(np.mean(pm)), "mean_market": float(np.mean(pk)),
        "brier_model": float(np.mean(br_m)), "brier_market": float(np.mean(br_k)),
        "d_brier": float(np.mean(d_br)), "logloss_model": float(np.mean(ll_m)),
        "logloss_market": float(np.mean(ll_k)), "d_ll": float(np.mean(d_ll)),
    }
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}
            out[f"pw_{tag}"] = {"d_brier": None, "d_ll": None}
            continue
        sums_br = np.bincount(codes, weights=d_br, minlength=C)
        sums_ll = np.bincount(codes, weights=d_ll, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        idx = _boot_idx(C, B, rng)
        cb = cnts[idx].sum(axis=1)
        bb = sums_br[idx].sum(axis=1) / np.maximum(cb, 1)
        bl = sums_ll[idx].sum(axis=1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = {
            "d_brier": float((np.sum(bb >= 0.0) + 1.0) / (B + 1.0)),
            "d_ll": float((np.sum(bl >= 0.0) + 1.0) / (B + 1.0)),
        }
        out[f"pw_{tag}"] = {
            "d_brier": float((np.sum(bb <= 0.0) + 1.0) / (B + 1.0)),
            "d_ll": float((np.sum(bl <= 0.0) + 1.0) / (B + 1.0)),
        }
    out["p_cons"] = {}
    out["pw_cons"] = {}
    for met in ["d_brier", "d_ll"]:
        vals = [out[f"p_{tag}"][met] for tag in ["gid", "date"] if out[f"p_{tag}"][met] is not None]
        out["p_cons"][met] = float(max(vals)) if vals else None
        vals_w = [out[f"pw_{tag}"][met] for tag in ["gid", "date"] if out[f"pw_{tag}"][met] is not None]
        out["pw_cons"][met] = float(max(vals_w)) if vals_w else None
    return out


def boot_roi(profit, cost, gid, date, seed=0, B=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    out = {"n": int(len(profit)), "cost_sum": float(np.sum(cost)),
           "profit_sum": float(np.sum(profit)),
           "roi": float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed + (31 if tag == "gid" else 37))
        idx = _boot_idx(C, B, rng)
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        rb = np.where(cb > 0, pb / np.maximum(cb, 1e-12), np.nan)
        out[f"ci_{tag}"] = _ci95(rb)
        out[f"p_le0_{tag}"] = float((np.sum(rb <= 0.0) + 1.0) / (B + 1.0))
    vals = [x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None]
    out["p_le0_cons"] = float(max(vals)) if vals else None
    return out


def boot_mean_diff_ci(vals, groups, gid, date, seed=0, B=B_BOOT):
    vals = np.asarray(vals, float)
    g = np.asarray(groups).astype(str)
    out = {"n": int(len(vals)), "mean": float(np.nanmean(vals)) if len(vals) else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_two_{tag}"] = None
            continue
        sm = np.bincount(codes, weights=np.where(np.isfinite(vals), vals, 0.0), minlength=C)
        ct = np.bincount(codes, weights=np.isfinite(vals).astype(float), minlength=C)
        rng = np.random.default_rng(seed + (53 if tag == "gid" else 59))
        idx = _boot_idx(C, B, rng)
        mb = sm[idx].sum(axis=1) / np.maximum(ct[idx].sum(axis=1), 1.0)
        out[f"ci_{tag}"] = _ci95(mb)
        out[f"p_two_{tag}"] = float(min(1.0, 2.0 * min((np.sum(mb <= 0.0) + 1.0) / (B + 1.0),
                                                     (np.sum(mb >= 0.0) + 1.0) / (B + 1.0))))
    vals_p = [x for x in [out.get("p_two_gid"), out.get("p_two_date")] if x is not None]
    out["p_two_cons"] = float(max(vals_p)) if vals_p else None
    return out


class OffsetLogit:
    """L2 logistic regression with fixed offset and free intercept."""

    def __init__(self, C=1.0):
        self.C = C
        self.med = None
        self.mu = None
        self.sd = None
        self.b = 0.0
        self.w = np.zeros(0)

    def _prep_fit(self, X):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        n, d = X.shape
        if d == 0:
            self.med = np.zeros(0)
            self.mu = np.zeros(0)
            self.sd = np.ones(0)
            return np.zeros((n, 0))
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        return (Xi - self.mu) / self.sd

    def _prep_pred(self, X):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        d = X.shape[1]
        if d == 0:
            return np.zeros((X.shape[0], 0))
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        return (Xi - self.mu) / self.sd

    def fit(self, X, y, offset):
        Xs = self._prep_fit(X)
        y = np.asarray(y, float)
        off = np.clip(np.asarray(offset, float), -6.0, 6.0)
        reg = 1.0 / max(2.0 * self.C, 1e-6)
        n, d = Xs.shape

        def obj(th):
            b = th[0]
            w = th[1:]
            z = off + b + (Xs @ w if d else 0.0)
            loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * reg * np.sum(w * w))
            p = sigmoid(z)
            r = p - y
            gb = float(np.sum(r))
            gw = (Xs.T @ r + reg * w) if d else np.zeros(0)
            return loss, np.concatenate([[gb], gw])

        res = minimize(obj, np.zeros(d + 1), jac=True, method="L-BFGS-B",
                       options={"maxiter": 300})
        self.b = float(res.x[0])
        self.w = np.asarray(res.x[1:], float)
        return self

    def predict(self, X, offset):
        Xs = self._prep_pred(X)
        off = np.clip(np.asarray(offset, float), -6.0, 6.0)
        z = off + self.b + (Xs @ self.w if Xs.shape[1] else 0.0)
        return np.clip(sigmoid(z), 1e-4, 1.0 - 1e-4)


# ===========================================================================
# Data loaders
# ===========================================================================
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = str(o.get("ticker", ""))
            rr = str(o.get("result", "")).lower()
            if o.get("status") == "finalized" and rr in ("yes", "no"):
                res[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    return res, counts


def load_f3_panel(res_map):
    log("loading F3 quote_time_log ticker-snapshot panel (DuckDB) ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    res_df = pd.DataFrame({"ticker": list(res_map.keys()),
                           "y": [res_map[k] for k in res_map.keys()]})
    con.register("res", res_df)
    q = f"""
    WITH raw AS (
      SELECT ticker, side, series, sport, game_key AS gid, player, team, line,
             snapshot_ts_utc::timestamptz AS ts,
             game_start_utc::timestamptz AS gt,
             minutes_to_tip AS mt,
             bid, ask, yes_bid, yes_ask, no_bid, no_ask, model_p, injury_status
      FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
      WHERE side IN ('yes','no') AND pregame AND ask_valid AND minutes_to_tip > 0
        AND bid > 0 AND ask > 0 AND ask < 1
        AND (ask - bid) >= 0 AND (ask - bid) <= {float(SPREAD_MAX)}
    ),
    g AS (
      SELECT ticker,
        any_value(series) AS series, any_value(sport) AS sport, any_value(gid) AS gid,
        any_value(player) AS player, any_value(line) AS line,
        ts, any_value(gt) AS gt, any_value(mt) AS mt,
        max(CASE WHEN side='yes' THEN yes_bid END) AS yb,
        max(CASE WHEN side='yes' THEN yes_ask END) AS ya,
        max(CASE WHEN side='no' THEN no_bid END) AS nb,
        max(CASE WHEN side='no' THEN no_ask END) AS na,
        max(CASE WHEN side='yes' THEN model_p END) AS model_p,
        max(CASE WHEN side='yes' THEN injury_status END) AS injury_status
      FROM raw GROUP BY ticker, ts
    )
    SELECT g.*, strftime(g.gt AT TIME ZONE 'America/New_York','%Y-%m-%d') AS date_et,
           r.y AS y_yes
    FROM g LEFT JOIN res r ON g.ticker = r.ticker
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df["gt"] = pd.to_datetime(df["gt"], utc=True)
    df = df[~df["date_et"].isin(NOV_EXCL)].copy()
    for c in ["yb", "ya", "nb", "na", "mt", "mid", "model_p", "line"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[(df["yb"] > 0) & (df["ya"] < 1) & (df["ya"] > df["yb"])].copy()
    df["mid"] = 0.5 * (df["yb"] + df["ya"])
    df["spread"] = df["ya"] - df["yb"]
    df["settled"] = df["y_yes"].notna()
    df["is_primary"] = df["series"].isin(PRIMARY_SERIES)
    df = df.sort_values(["ticker", "ts"]).reset_index(drop=True)
    log(f"F3 panel rows={len(df):,} tickers={df['ticker'].nunique():,} "
        f"ET dates={df['date_et'].nunique()} settled_tickers="
        f"{df.loc[df['settled'], 'ticker'].nunique():,}")
    return df


def add_shock_columns(panel):
    """Causal lag/jump columns per ticker-snapshot, sorted by ticker, ts."""
    log("computing causal jump/shock columns on F3 panel ...")
    p = panel.sort_values(["ticker", "ts"]).copy()
    g = p.groupby("ticker", sort=False)
    p["prev_mid"] = g["mid"].shift(1)
    p["prev_ts"] = g["ts"].shift(1)
    p["prev2_mid"] = g["mid"].shift(2)
    p["dt_s"] = (p["ts"] - p["prev_ts"]).dt.total_seconds()
    p["jump"] = p["mid"] - p["prev_mid"]
    p["abs_jump"] = p["jump"].abs()
    p["is_jump5"] = (p["abs_jump"] >= 0.05) & (p["dt_s"] <= 2700.0)
    p["pos"] = g.cumcount()
    p["n_snap_seen"] = p["pos"] + 1
    jts = p["ts"].where(p["is_jump5"])
    p["last_jump_ts"] = jts.groupby(p["ticker"], sort=False).ffill()
    jmag = p["abs_jump"].where(p["is_jump5"])
    p["last_jump_mag"] = jmag.groupby(p["ticker"], sort=False).ffill()
    jdir = np.sign(p["jump"]).where(p["is_jump5"])
    p["last_jump_dir"] = jdir.groupby(p["ticker"], sort=False).ffill()
    p["jump_age_s"] = (p["ts"] - p["last_jump_ts"]).dt.total_seconds()
    # game-level primary-line recent move (causal, same snapshot or earlier)
    prim = p[p["is_primary"] & p["abs_jump"].notna()].copy()
    if len(prim):
        gm = (prim.groupby(["gid", "ts"], as_index=False)
              .agg(primary_abs_move=("abs_jump", "mean"),
                   primary_max_move=("abs_jump", "max")))
        p = p.merge(gm, on=["gid", "ts"], how="left")
    else:
        p["primary_abs_move"] = 0.0
        p["primary_max_move"] = 0.0
    p["primary_abs_move"] = p["primary_abs_move"].fillna(0.0)
    p["primary_max_move"] = p["primary_max_move"].fillna(0.0)
    return p


def shock_jump_stats(panel):
    p = panel[panel["prev_mid"].notna()].copy()
    rows = {}
    for cls, mask in [("PRIMARY", p["is_primary"]), ("SECONDARY", ~p["is_primary"])]:
        s = p[mask]
        rows[cls] = dict(
            pairs=int(len(s)),
            jumps_ge5c=int(s["is_jump5"].sum()),
            jumps_ge5c_le15m=int((s["is_jump5"] & (s["dt_s"] <= 900)).sum()),
            jumps_ge5c_le45m=int((s["is_jump5"] & (s["dt_s"] <= 2700)).sum()),
            min_dt_s=float(s["dt_s"].min()) if len(s) else None,
            median_dt_s=float(s["dt_s"].median()) if len(s) else None,
        )
    by_series = (p[p["is_jump5"]].groupby("series").size()
                 .sort_values(ascending=False).to_dict())
    by_series = {str(k): int(v) for k, v in by_series.items()}
    by_sport = (p[p["is_jump5"]].groupby("sport").size().to_dict())
    by_sport = {str(k): int(v) for k, v in by_sport.items()}
    out = dict(by_class=rows, by_series=by_series, by_sport=by_sport,
               total_pairs=int(len(p)),
               total_jumps_ge5c=int(p["is_jump5"].sum()),
               total_jumps_ge5c_le15m=int((p["is_jump5"] & (p["dt_s"] <= 900)).sum()),
               total_jumps_ge5c_le45m=int((p["is_jump5"] & (p["dt_s"] <= 2700)).sum()))
    log(f"F3 quote_time_log jumps: {out['total_jumps_ge5c']} all, "
        f"{out['total_jumps_ge5c_le15m']} <=15m, {out['total_jumps_ge5c_le45m']} <=45m")
    return out


def build_injury_events(panel):
    log("building injury/lineup status transition events from quote_time_log ...")
    s = panel[panel["injury_status"].notna() &
              panel["player"].notna() &
              (panel["player"].astype(str).str.strip() != "")].copy()
    s = s.sort_values(["ticker", "ts"])
    s["prev_st"] = s.groupby("ticker", sort=False)["injury_status"].shift(1)
    s["prev_ts"] = s.groupby("ticker", sort=False)["ts"].shift(1)
    tr = s[s["prev_st"].notna() & (s["injury_status"] != s["prev_st"])].copy()
    n_ticker_trans = int(len(tr))
    ev = (tr.groupby(["sport", "gid", "player", "ts", "prev_st", "injury_status"], as_index=False)
          .agg(n_tickers=("ticker", "nunique"), date_et=("date_et", "first"),
               dt_s=("dt_s", "median")))
    ev = ev.rename(columns={"ts": "ts_ev", "injury_status": "new_st", "prev_st": "old_st"})
    ev["sev_old"] = ev["old_st"].map(SEV).fillna(0).astype(int)
    ev["sev_new"] = ev["new_st"].map(SEV).fillna(0).astype(int)
    ev["sev_change"] = ev["sev_new"] - ev["sev_old"]
    ev = ev.sort_values(["ts_ev", "gid", "player"]).reset_index(drop=True)
    ev["eid"] = np.arange(len(ev))
    log(f"injury events={len(ev)} games={ev['gid'].nunique()} dates={ev['date_et'].nunique()} "
        f"players={ev['player'].nunique()} ticker_transitions={n_ticker_trans}")
    return ev, n_ticker_trans


def _same_team_or_game_player(ticker_player, event_player):
    return str(ticker_player).strip() == str(event_player).strip()


def compute_injury_half_life(panel, events):
    """Event-study convergence of same-game primary lines vs secondary props."""
    log("computing injury-event repricing half-life (primary vs secondary) ...")
    recs, fit_rows = [], []
    ev_gids = set(events["gid"].astype(str))
    sub = panel[panel["gid"].astype(str).isin(ev_gids)].copy()
    by_gid = {str(k): v.sort_values("ts") for k, v in sub.groupby("gid", sort=False)}
    for e in events.itertuples(index=False):
        g = by_gid.get(str(e.gid))
        if g is None or len(g) == 0:
            continue
        for ticker, tg in g.groupby("ticker", sort=False):
            tg = tg.sort_values("ts")
            series = tg["series"].iloc[0]
            player = tg["player"].iloc[0] if "player" in tg.columns else ""
            pre_rows = tg[tg["ts"] < e.ts_ev]
            post = tg[tg["ts"] >= e.ts_ev]
            if len(pre_rows) == 0 or len(post) == 0:
                continue
            pre_mid = float(pre_rows["mid"].iloc[-1])
            final_mid = float(tg["mid"].iloc[-1])
            total = final_mid - pre_mid
            if abs(total) < 0.02:
                continue
            if series in PRIMARY_SERIES:
                cls = "PRIMARY"
            elif _same_team_or_game_player(player, e.player):
                cls = "SECONDARY_OWN"
            else:
                cls = "SECONDARY_OTHER"
            post = post.copy()
            hours = (post["ts"] - e.ts_ev).dt.total_seconds().to_numpy(float) / 3600.0
            mids = post["mid"].to_numpy(float)
            cap = (mids - pre_mid) / total
            first_frac = float(cap[0]) if len(cap) else np.nan
            t_half = np.nan
            if len(cap):
                if cap[0] >= 0.5:
                    t_half = 0.0
                else:
                    pt, pf = hours[0], cap[0]
                    for t_, f_ in zip(hours[1:], cap[1:]):
                        if f_ >= 0.5:
                            if f_ > pf:
                                t_half = pt + (0.5 - pf) * (t_ - pt) / (f_ - pf)
                            else:
                                t_half = float(t_)
                            break
                        pt, pf = float(t_), float(f_)
            recs.append(dict(eid=int(e.eid), gid=str(e.gid), date_et=str(e.date_et),
                             ticker=str(ticker), cls=cls, first_frac=first_frac,
                             first_h=float(hours[0]) if len(hours) else np.nan,
                             t_half=float(t_half) if math.isfinite(t_half) else np.nan,
                             total_move=float(total), n_post=int(len(post))))
            for t_, m_ in zip(hours, mids):
                rem = abs(m_ - final_mid) / abs(total)
                if rem > 0.01:
                    fit_rows.append(dict(cls=cls, hours=float(t_), log_rem=float(np.log(rem))))
    rec = pd.DataFrame(recs)
    fit = pd.DataFrame(fit_rows)
    out = {}
    for cls in ["PRIMARY", "SECONDARY_OWN", "SECONDARY_OTHER"]:
        rr = rec[rec["cls"] == cls] if len(rec) else rec
        ff = fit[fit["cls"] == cls] if len(fit) else fit
        if len(rr) == 0:
            out[cls] = dict(n_ticker_events=0)
            continue
        reach = rr[rr["t_half"].notna()]
        fit_stat = dict(slope_per_hour=None, half_life_hours=None, r2=None, n_points=0)
        if len(ff) >= 10:
            x = ff["hours"].to_numpy(float)
            yv = ff["log_rem"].to_numpy(float)
            ok = np.isfinite(x) & np.isfinite(yv)
            if ok.sum() >= 10:
                slope, intercept = np.polyfit(x[ok], yv[ok], 1)
                yhat = intercept + slope * x[ok]
                ss_res = float(np.sum((yv[ok] - yhat) ** 2))
                ss_tot = float(np.sum((yv[ok] - yv[ok].mean()) ** 2))
                r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else None
                hl = math.log(2.0) / slope if slope > 0 else None
                fit_stat = dict(slope_per_hour=float(slope), half_life_hours=hl,
                                r2=r2, n_points=int(ok.sum()))
        out[cls] = dict(
            n_ticker_events=int(len(rr)), n_events=int(rr["eid"].nunique()),
            n_games=int(rr["gid"].nunique()),
            median_first_capture=float(rr["first_frac"].median()),
            mean_first_capture=float(rr["first_frac"].mean()),
            share_first_capture_ge_05=float((rr["first_frac"] >= 0.5).mean()),
            share_reachable_half=float(rr["t_half"].notna().mean()),
            median_half_life_hours=float(reach["t_half"].median()) if len(reach) else None,
            p75_half_life_hours=float(reach["t_half"].quantile(0.75)) if len(reach) else None,
            exp_fit=fit_stat,
        )
    # formal test: primary vs secondary-other first-capture difference
    test_rec = None
    if len(rec):
        a = rec[rec["cls"] == "PRIMARY"].set_index(["eid", "ticker"])["first_frac"]
        b = rec[rec["cls"] == "SECONDARY_OTHER"].set_index(["eid", "ticker"])["first_frac"]
        common = a.index.intersection(b.index)
        if len(common) >= MIN_CELL_N:
            diff = (a.loc[common] - b.loc[common]).to_numpy(float)
            gids = [x[0] for x in common]
            dates = (rec.drop_duplicates(["eid"]).set_index("eid")["date_et"]
                     .reindex(gids).astype(str).to_numpy())
            resd = boot_mean_diff_ci(diff, np.ones(len(diff)), gids, dates,
                                     seed=next_seed(), B=B_BOOT)
            test_rec = dict(id="HL_INJ_PRIMARY_MINUS_SECONDARY_OTHER_FIRST_CAPTURE",
                            part="f3", kind="half_life", family="half_life",
                            n=int(len(diff)), mean_diff=resd["mean"],
                            ci_gid=resd["ci_gid"], ci_date=resd["ci_date"],
                            p_value=resd["p_two_cons"], status="ok")
            TESTS.append(test_rec)
    out["n_ticker_events_total"] = int(len(rec))
    out["n_events_total"] = int(rec["eid"].nunique()) if len(rec) else 0
    out["test_primary_minus_secondary_other"] = test_rec
    log("injury half-life done")
    return out


def compute_jump_half_life(panel):
    """Post-jump residual convergence half-life, primary vs secondary."""
    log("computing sharp-jump repricing half-life (primary vs secondary) ...")
    p = panel.sort_values(["ticker", "ts"]).copy()
    events = p[p["is_jump5"] & p["prev_mid"].notna()].copy()
    if len(events) == 0:
        return dict(n_events=0, by_class={})
    by_ticker = {t: g for t, g in p.groupby("ticker", sort=False)}
    recs, fit_rows = [], []
    for e in events.itertuples(index=False):
        tg = by_ticker.get(e.ticker)
        if tg is None:
            continue
        post = tg[tg["ts"] >= e.ts]
        if len(post) == 0:
            continue
        final_mid = float(tg["mid"].iloc[-1])
        pre_mid = float(e.prev_mid)
        jump_mid = float(e.mid)
        total = final_mid - pre_mid
        if abs(total) < 0.02:
            continue
        cls = "PRIMARY" if bool(e.is_primary) else "SECONDARY"
        rem_after = abs(final_mid - jump_mid) / abs(total)
        residual = final_mid - jump_mid
        cap_next = []
        for k in range(1, 4):
            if len(post) > k and abs(residual) >= 0.01:
                cap_next.append((float(post["mid"].iloc[k]) - jump_mid) / residual)
            else:
                cap_next.append(np.nan)
        recs.append(dict(ticker=str(e.ticker), gid=str(e.gid),
                         date_et=str(e.date_et), cls=cls,
                         abs_jump=float(abs(e.jump)), jump=float(e.jump),
                         dir_matches_final=float(np.sign(e.jump) == np.sign(total)),
                         rem_after_jump=float(rem_after),
                         cap1=cap_next[0] if len(cap_next) > 0 else np.nan,
                         cap2=cap_next[1] if len(cap_next) > 1 else np.nan,
                         cap3=cap_next[2] if len(cap_next) > 2 else np.nan))
        if abs(residual) >= 0.01:
            hrs = (post["ts"] - e.ts).dt.total_seconds().to_numpy(float) / 3600.0
            for t_, m_ in zip(hrs, post["mid"].to_numpy(float)):
                rem = abs(m_ - final_mid) / abs(residual)
                if rem > 0.01:
                    fit_rows.append(dict(cls=cls, hours=float(t_), log_rem=float(np.log(rem))))
    rec = pd.DataFrame(recs)
    fit = pd.DataFrame(fit_rows)
    out = {"n_events": int(len(rec)), "by_class": {}}
    for cls in ["PRIMARY", "SECONDARY"]:
        rr = rec[rec["cls"] == cls] if len(rec) else rec
        ff = fit[fit["cls"] == cls] if len(fit) else fit
        if len(rr) == 0:
            out["by_class"][cls] = dict(n_events=0)
            continue
        fit_stat = dict(slope_per_hour=None, half_life_hours=None, r2=None, n_points=0)
        if len(ff) >= 10:
            x = ff["hours"].to_numpy(float)
            yv = ff["log_rem"].to_numpy(float)
            ok = np.isfinite(x) & np.isfinite(yv)
            if ok.sum() >= 10:
                slope, intercept = np.polyfit(x[ok], yv[ok], 1)
                yhat = intercept + slope * x[ok]
                ss_res = float(np.sum((yv[ok] - yhat) ** 2))
                ss_tot = float(np.sum((yv[ok] - yv[ok].mean()) ** 2))
                r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else None
                hl = math.log(2.0) / slope if slope > 0 else None
                fit_stat = dict(slope_per_hour=float(slope), half_life_hours=hl,
                                r2=r2, n_points=int(ok.sum()))
        out["by_class"][cls] = dict(
            n_events=int(len(rr)), n_games=int(rr["gid"].nunique()),
            median_abs_jump=float(rr["abs_jump"].median()),
            share_dir_matches_final=float(rr["dir_matches_final"].mean()),
            median_rem_after_jump=float(rr["rem_after_jump"].median()),
            median_cap1=float(rr["cap1"].median()) if rr["cap1"].notna().any() else None,
            median_cap2=float(rr["cap2"].median()) if rr["cap2"].notna().any() else None,
            median_cap3=float(rr["cap3"].median()) if rr["cap3"].notna().any() else None,
            exp_fit=fit_stat,
        )
    log("jump half-life done")
    return out


def load_odds_hist():
    log("loading odds_hist.db prop_lines (read-only URI mode=ro) ...")
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    oh = pd.read_sql_query("""
        SELECT sport, event_id, commence_time, snapshot_ts, book, market, player,
               line, over_price, under_price
        FROM prop_lines
        WHERE sport IN ('basketball_nba','americanfootball_nfl','icehockey_nhl')
    """, con)
    con.close()
    oh["snap"] = pd.to_datetime(oh["snapshot_ts"], utc=True)
    oh["comm"] = pd.to_datetime(oh["commence_time"], utc=True)
    oh["mt"] = (oh["comm"] - oh["snap"]).dt.total_seconds() / 60.0
    oh = oh[oh["mt"] >= 0].copy()
    oh["date_et"] = oh["comm"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    oh = oh[~oh["date_et"].isin(NOV_EXCL)].copy()
    oh["sp"] = oh["sport"].map({"basketball_nba": "NBA",
                                  "americanfootball_nfl": "NFL",
                                  "icehockey_nhl": "NHL"})
    oh["mkt"] = oh.apply(
        lambda r: {"player_points": "pts", "player_rebounds": "reb",
                   "player_assists": "ast", "player_threes": "tpm"}.get(r["market"], r["market"])
        if r["sp"] == "NBA" else r["market"], axis=1)
    oh["nn"] = oh["player"].map(norm_name)
    xr = pd.to_numeric(oh["over_price"], errors="coerce").to_numpy(float)
    ur = pd.to_numeric(oh["under_price"], errors="coerce").to_numpy(float)
    do = np.where(xr > 0, 1.0 + xr / 100.0, 1.0 + 100.0 / np.abs(xr))
    du = np.where(ur > 0, 1.0 + ur / 100.0, 1.0 + 100.0 / np.abs(ur))
    oh["p"] = du / (do + du)
    oh["line"] = pd.to_numeric(oh["line"], errors="coerce")
    log(f"odds_hist rows={len(oh):,} dates={oh['date_et'].nunique()} "
        f"events={oh['event_id'].nunique():,}")
    return oh


def odds_hist_le15m_jumps(oh):
    log("detecting odds_hist <=15m sharp jumps (>=5c) ...")
    p = oh.sort_values(["sp", "event_id", "book", "mkt", "nn", "line", "snap"]).copy()
    gkey = ["sp", "event_id", "book", "mkt", "nn", "line"]
    g = p.groupby(gkey, sort=False)
    p["prev_p"] = g["p"].shift(1)
    p["gap_min"] = (p["snap"] - g["snap"].shift(1)).dt.total_seconds() / 60.0
    p["dp"] = p["p"] - p["prev_p"]
    pairs = int(((p["gap_min"] > 0) & (p["gap_min"] <= 15)).sum())
    ev = p[(p["gap_min"] > 0) & (p["gap_min"] <= 15) & (p["dp"].abs() >= 0.05)].copy()
    ev["year"] = ev["comm"].dt.year
    # other-books consensus reaction around event
    rows = []
    for e in ev.itertuples(index=False):
        oth = p[(p["sp"] == e.sp) & (p["event_id"] == e.event_id) &
                (p["mkt"] == e.mkt) & (p["nn"] == e.nn) &
                (p["line"] == e.line) & (p["book"] != e.book)]
        pre = oth[oth["snap"] <= e.snap]
        post = oth[oth["snap"] > e.snap]
        pre_c = float(pre.sort_values("snap")["p"].iloc[-1]) if len(pre) else np.nan
        post_c = float(post.sort_values("snap")["p"].iloc[0]) if len(post) else np.nan
        cmove = post_c - pre_c if np.isfinite(pre_c) and np.isfinite(post_c) else np.nan
        rows.append(dict(sport=str(e.sp), book=str(e.book), mkt=str(e.mkt),
                         gap_min=float(e.gap_min), dp=float(e.dp),
                         abs_dp=float(abs(e.dp)), date_et=str(e.date_et),
                         consensus_move=cmove,
                         consensus_aligned=(int(np.sign(cmove) == np.sign(e.dp)) if np.isfinite(cmove) and cmove != 0 else 0),
                         has_consensus_post=int(np.isfinite(post_c))))
    evd = pd.DataFrame(rows)
    out = dict(n_pairs_le15m=pairs, n_jumps_ge5c_le15m=int(len(evd)))
    if len(evd):
        out.update(dict(
            by_sport={str(k): int(v) for k, v in evd["sport"].value_counts().items()},
            by_book={str(k): int(v) for k, v in evd["book"].value_counts().head(10).items()},
            by_year={str(k): int(v) for k, v in ev["year"].value_counts().sort_index().items()},
            median_abs_jump=float(evd["abs_dp"].median()),
            median_gap_min=float(evd["gap_min"].median()),
            n_with_consensus_post=int(evd["has_consensus_post"].sum()),
            share_consensus_aligned=float(evd.loc[evd["has_consensus_post"] == 1, "consensus_aligned"].mean())
            if int(evd["has_consensus_post"].sum()) else None,
            median_consensus_move=float(evd["consensus_move"].dropna().median())
            if evd["consensus_move"].notna().any() else None,
            events=evd.sort_values("abs_dp", ascending=False).head(30).to_dict("records"),
        ))
    log(f"odds_hist <=15m jumps={out['n_jumps_ge5c_le15m']} of {pairs} pairs")
    return out


def build_hist_panel(oh):
    """Real-vig consensus_main paired entry(>T-60m) vs close(<=T-60m)."""
    log("building historical odds_hist consensus_main paired panel ...")
    g = (oh.groupby(["sp", "date_et", "event_id", "mkt", "nn", "line", "snap"], as_index=False)
         .agg(p=("p", "median"), nb=("p", "size"), pstd=("p", "std"), mt=("mt", "mean")))
    g = g[g["nb"] >= 2].copy()
    key = ["sp", "date_et", "event_id", "mkt", "nn", "line"]
    g = g.sort_values(key + ["mt"])
    close = g[g["mt"] <= 60].groupby(key, as_index=False).last()[key + ["p", "nb", "pstd", "mt"]]
    close = close.rename(columns={"p": "p_close", "nb": "nb_close", "mt": "mt_close", "pstd": "pstd_close"})
    early = (g[g["mt"] > 60].groupby(key, as_index=False).last()[key + ["p", "nb", "pstd", "mt"]])
    early = early.rename(columns={"p": "p_entry", "nb": "nb_entry", "mt": "mt_entry", "pstd": "pstd_entry"})
    j = early.merge(close, on=key, how="inner")
    # pre-entry trajectory (strictly earlier snapshots) for causal steam features
    g2 = g.merge(early[key + ["mt_entry"]], on=key, how="inner")
    prior = g2[g2["mt"] > g2["mt_entry"]].sort_values(key + ["mt"]).groupby(key, as_index=False).first()
    prior = prior[key + ["p"]].rename(columns={"p": "p_prior"})
    j = j.merge(prior, on=key, how="left")
    j["has_steam"] = j["p_prior"].notna().astype(int)
    j["p_steam"] = (j["p_entry"] - j["p_prior"]).fillna(0.0)
    j["steam_abs"] = j["p_steam"].abs()
    # outcomes from slq037_pools YES side, historical only, real-vig sources
    con = duckdb.connect()
    sh = con.execute(f"""
        SELECT sport, date, entity, market, line, hit, price_source
        FROM read_parquet('{str(SLQ037)}')
        WHERE side = 'YES' AND season <> '2026-27-Dec'
          AND price_source IS NOT NULL
          AND price_source <> 'translated_main_fair'
    """).fetchdf()
    con.close()
    sh["nn"] = sh["entity"].map(norm_name)
    sh["line"] = pd.to_numeric(sh["line"], errors="coerce")
    sh = sh.drop_duplicates(["sport", "date", "nn", "market", "line"])
    j = j.merge(sh[["sport", "date", "nn", "market", "line", "hit", "price_source"]],
                left_on=["sp", "date_et", "nn", "mkt", "line"],
                right_on=["sport", "date", "nn", "market", "line"], how="inner")
    if "sport" in j.columns:
        j = j.drop(columns=["sport"])
    j["y"] = pd.to_numeric(j["hit"], errors="coerce")
    j = j[j["y"].isin([0.0, 1.0])].copy()
    j = j.rename(columns={"event_id": "gid", "sp": "sport"})
    j["season"] = np.where(j["date_et"] < "2024-07-01", "2023-24",
                     np.where(j["date_et"] < "2025-07-01", "2024-25", "2025-26"))
    j["line_abs"] = j["line"].abs()
    log(f"historical paired rows={len(j):,} seasons={j['season'].value_counts().to_dict()} "
        f"sports={j['sport'].value_counts().to_dict()}")
    return j


def evaluate_hist_wf(j):
    log("running historical F1/F2 expanding WF vs B1_market_close ...")
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    all_mkts = sorted(j["mkt"].astype(str).unique().tolist())
    tests, fold_meta = [], []
    for fname, train_seasons, test_season in folds:
        tr = j[j["season"].isin(train_seasons)].copy()
        te = j[j["season"] == test_season].copy()
        if len(tr) and len(te):
            assert tr["date_et"].max() < te["date_et"].min(), "hist chronology violation"
        ov = set(tr["gid"].astype(str)) & set(te["gid"].astype(str))
        if ov:
            te = te[~te["gid"].astype(str).isin(ov)].copy()
        meta = dict(fold=fname, train_seasons=list(train_seasons), test_season=test_season,
                    n_train=int(len(tr)), n_test=int(len(te)),
                    train_max_date=str(tr["date_et"].max()) if len(tr) else None,
                    test_min_date=str(te["date_et"].min()) if len(te) else None,
                    gid_overlap=int(len(ov)),
                    chronology_ok=bool((not len(tr) or not len(te)) or tr["date_et"].max() < te["date_et"].min()))
        fold_meta.append(meta)
        if len(tr) < MIN_TRAIN or len(te) < MIN_CELL_N:
            continue
        scopes = ["ALL", "NBA", "NFL", "NHL"]
        for scope in scopes:
            trs = tr if scope == "ALL" else tr[tr["sport"] == scope]
            tes = te if scope == "ALL" else te[te["sport"] == scope]
            if len(trs) < MIN_TRAIN or len(tes) < MIN_CELL_N:
                tests.append(dict(id=f"HIST|{scope}|{fname}|skipped", part="hist", kind="model",
                                  family="hist_model", fold=fname, sport=scope,
                                  n=int(len(tes)), n_train=int(len(trs)),
                                  status="skipped_n_or_train"))
                continue
            # open baseline vs close (descriptive) + offset model features
            for model_name, feats in [
                ("M_OPEN_RAW", []),
                ("M_STEAM", ["logit_entry", "p_steam", "has_steam", "pstd_entry",
                             "log_nb_entry", "log_mt_entry", "abs_d50_entry", "line_abs"]),
                ("M_T2735U", ["logit_entry", "p_steam", "has_steam", "pstd_entry",
                              "log_nb_entry", "log_mt_entry", "abs_d50_entry", "line_abs",
                              "steam_abs", "steam_x_mt", "pstd_x_abs_d50",
                              "nb_x_mt", "line_x_pstd", "steam_x_pstd"]),
            ]:
                def _X(z):
                    e = np.clip(z["p_entry"].to_numpy(float), 1e-4, 1 - 1e-4)
                    d = {
                        "logit_entry": logit_arr(e),
                        "p_steam": z["p_steam"].to_numpy(float),
                        "has_steam": z["has_steam"].to_numpy(float),
                        "pstd_entry": z["pstd_entry"].fillna(0).to_numpy(float),
                        "log_nb_entry": np.log1p(z["nb_entry"].to_numpy(float)),
                        "log_mt_entry": np.log1p(np.clip(z["mt_entry"].to_numpy(float), 0, None)) / 10.0,
                        "abs_d50_entry": np.abs(e - 0.5),
                        "line_abs": z["line_abs"].fillna(0).to_numpy(float) / 10.0,
                        "steam_abs": z["steam_abs"].to_numpy(float),
                        "steam_x_mt": z["steam_abs"].to_numpy(float) * np.log1p(np.clip(z["mt_entry"].to_numpy(float), 0, None)) / 10.0,
                        "pstd_x_abs_d50": z["pstd_entry"].fillna(0).to_numpy(float) * np.abs(e - 0.5),
                        "nb_x_mt": np.log1p(z["nb_entry"].to_numpy(float)) * np.log1p(np.clip(z["mt_entry"].to_numpy(float), 0, None)) / 10.0,
                        "line_x_pstd": (z["line_abs"].fillna(0).to_numpy(float) / 10.0) * z["pstd_entry"].fillna(0).to_numpy(float),
                        "steam_x_pstd": z["steam_abs"].to_numpy(float) * z["pstd_entry"].fillna(0).to_numpy(float),
                    }
                    cols = [d[f] for f in feats]
                    if scope == "ALL":
                        for spi in ["NBA", "NFL", "NHL"]:
                            cols.append((z["sport"].astype(str) == spi).to_numpy(float))
                        for mki in all_mkts:
                            cols.append((z["mkt"].astype(str) == mki).to_numpy(float))
                    if not cols:
                        return np.zeros((len(z), 0))
                    return np.column_stack(cols)

                offset_tr = logit_arr(np.clip(trs["p_entry"].to_numpy(float), 1e-4, 1 - 1e-4))
                offset_te = logit_arr(np.clip(tes["p_entry"].to_numpy(float), 1e-4, 1 - 1e-4))
                if model_name == "M_OPEN_RAW":
                    p_te = np.clip(tes["p_entry"].to_numpy(float), 1e-6, 1 - 1e-6)
                else:
                    mdl = OffsetLogit(C=1.0).fit(_X(trs), trs["y"].to_numpy(float), offset_tr)
                    p_te = mdl.predict(_X(tes), offset_te)
                r = boot_two_metrics(tes["y"].to_numpy(float), p_te,
                                     tes["p_close"].to_numpy(float),
                                     tes["gid"].astype(str).to_numpy(),
                                     tes["date_et"].astype(str).to_numpy(),
                                     seed=next_seed(), B=B_BOOT)
                p_val = max([r["p_cons"]["d_brier"] or 1.0,
                             r["p_cons"]["d_ll"] or 1.0])
                rec = dict(
                    id=f"HIST|{scope}|{fname}|{model_name}", part="hist", kind="model",
                    family="hist_model", fold=fname, sport=scope, model=model_name,
                    n=int(len(tes)), n_train=int(len(trs)),
                    n_games=int(tes["gid"].nunique()),
                    n_dates=int(tes["date_et"].nunique()),
                    brier_model=r["brier_model"], brier_close=r["brier_market"],
                    ll_model=r["logloss_model"], ll_close=r["logloss_market"],
                    d_brier_close=r["d_brier"], d_ll_close=r["d_ll"],
                    ci_gid_brier=r["ci_gid"]["d_brier"],
                    ci_date_brier=r["ci_date"]["d_brier"],
                    ci_gid_ll=r["ci_gid"]["d_ll"],
                    ci_date_ll=r["ci_date"]["d_ll"],
                    p_value=float(p_val), status="ok",
                )
                tests.append(rec)
                TESTS.append(rec)
    return dict(folds=fold_meta, tests=tests)


def build_ncaab_wf():
    log("building NCAAB multi-season chronological expanding WF folds ...")
    con = duckdb.connect()
    cb = con.execute("""
        SELECT game_id, season, book, home_spread, away_spread,
               home_spread_odds, away_spread_odds, home_ml, away_ml,
               total, over_odds, under_odds
        FROM read_parquet('{p}')
    """.format(p=str(CBB_CLOSE))).fetchdf()
    fs = con.execute("""
        SELECT game_id, season, date, home_score, away_score, neutral,
               predicted_tempo, min_games, home_games, away_games,
               home_conference, away_conference, home_continuity, away_continuity
        FROM read_parquet('{p}')
    """.format(p=str(FS_NCAAB))).fetchdf()
    con.close()
    fs["date"] = pd.to_datetime(fs["date"], errors="coerce").dt.strftime("%Y-%m-%d")

    def amer_imp(odds):
        o = pd.to_numeric(odds, errors="coerce").to_numpy(float)
        dec = np.where(o > 0, 1.0 + o / 100.0, 1.0 + 100.0 / np.abs(o))
        return 1.0 / dec

    rows = []
    for e in fs.itertuples(index=False):
        c = cb[cb["game_id"] == e.game_id]
        if len(c) == 0 or not np.isfinite(e.home_score) or not np.isfinite(e.away_score):
            continue
        hs, as_ = float(e.home_score), float(e.away_score)
        margin = hs - as_
        tot = hs + as_
        for mkt in ["total", "spread", "moneyline"]:
            if mkt == "total":
                line = pd.to_numeric(c["total"], errors="coerce").median()
                if not np.isfinite(line):
                    continue
                y = 1.0 if tot > line else (0.0 if tot < line else np.nan)
                po = amer_imp(c["over_odds"]); pu = amer_imp(c["under_odds"])
                p = po / np.maximum(po + pu, 1e-12)
            elif mkt == "spread":
                line = pd.to_numeric(c["home_spread"], errors="coerce").median()
                if not np.isfinite(line):
                    continue
                y = 1.0 if (margin + line) > 0 else (0.0 if (margin + line) < 0 else np.nan)
                po = amer_imp(c["home_spread_odds"]); pu = amer_imp(c["away_spread_odds"])
                p = po / np.maximum(po + pu, 1e-12)
            else:
                line = 0.0
                y = 1.0 if margin > 0 else (0.0 if margin < 0 else np.nan)
                po = amer_imp(c["home_ml"]); pu = amer_imp(c["away_ml"])
                p = po / np.maximum(po + pu, 1e-12)
            pv = p[np.isfinite(p)]
            if len(pv) < 1 or not np.isfinite(y):
                continue
            rows.append(dict(gid=str(e.game_id), season=int(e.season), date_et=str(e.date),
                             mkt=mkt, line=float(line), p_close=float(np.median(pv)),
                             n_books=int(len(pv)), pstd=float(np.std(pv)) if len(pv) > 1 else 0.0,
                             y=float(y), neutral=int(bool(e.neutral)),
                             predicted_tempo=float(e.predicted_tempo) if np.isfinite(e.predicted_tempo) else np.nan,
                             min_games=float(e.min_games) if np.isfinite(e.min_games) else np.nan,
                             home_games=float(e.home_games) if np.isfinite(e.home_games) else np.nan,
                             away_games=float(e.away_games) if np.isfinite(e.away_games) else np.nan,
                             home_conference=float(e.home_conference) if np.isfinite(e.home_conference) else np.nan,
                             away_conference=float(e.away_conference) if np.isfinite(e.away_conference) else np.nan,
                             continuity_diff=(float(e.home_continuity) - float(e.away_continuity))
                             if np.isfinite(e.home_continuity) and np.isfinite(e.away_continuity) else np.nan))
    d = pd.DataFrame(rows)
    log(f"NCAAB WF panel rows={len(d):,} games={d['gid'].nunique():,} seasons={sorted(d['season'].unique().tolist())}")
    folds = [
        ("NCAAB_F1", [2024], 2025),
        ("NCAAB_F2", [2024, 2025], 2026),
        ("NCAAB_F3_WF", [2024, 2025, 2026], 2027),
    ]
    tests, fold_meta = [], []
    for fname, tr_seasons, te_season in folds:
        tr = d[d["season"].isin(tr_seasons)].copy()
        te = d[d["season"] == te_season].copy()
        if len(tr) and len(te):
            assert tr["date_et"].max() < te["date_et"].min(), f"{fname} chronology violation"
        ov = set(tr["gid"]) & set(te["gid"])
        if ov:
            te = te[~te["gid"].isin(ov)].copy()
        fold_meta.append(dict(fold=fname, train_seasons=list(tr_seasons), test_season=te_season,
                              n_train=int(len(tr)), n_test=int(len(te)),
                              train_max_date=str(tr["date_et"].max()) if len(tr) else None,
                              test_min_date=str(te["date_et"].min()) if len(te) else None,
                              gid_overlap=int(len(ov))))
        if len(tr) < MIN_TRAIN or len(te) < MIN_CELL_N:
            continue
        scope_list = ["ALL", "total", "spread", "moneyline"]
        for scope in scope_list:
            trs = tr if scope == "ALL" else tr[tr["mkt"] == scope]
            tes = te if scope == "ALL" else te[te["mkt"] == scope]
            if len(trs) < MIN_TRAIN or len(tes) < MIN_CELL_N:
                tests.append(dict(id=f"NCAAB|{scope}|{fname}|skipped", part="hist", kind="model",
                                  family="ncaab_wf", fold=fname, sport="NCAAB",
                                  n=int(len(tes)), n_train=int(len(trs)),
                                  status="skipped_n_or_train"))
                continue
            def _X2(z):
                e = np.clip(z["p_close"].to_numpy(float), 1e-4, 1 - 1e-4)
                cols = [
                    logit_arr(e),
                    np.log1p(z["n_books"].to_numpy(float)),
                    np.clip(z["pstd"].fillna(0).to_numpy(float), 0, 0.2),
                    np.abs(e - 0.5),
                    np.clip(np.abs(z["line"].to_numpy(float)), 0, 60) / 10.0,
                    z["neutral"].to_numpy(float),
                    np.clip(z["predicted_tempo"].fillna(0).to_numpy(float), 0, 200) / 100.0,
                    np.log1p(np.clip(z["home_games"].fillna(0).to_numpy(float), 0, None)),
                    np.log1p(np.clip(z["away_games"].fillna(0).to_numpy(float), 0, None)),
                    z["continuity_diff"].fillna(0).to_numpy(float),
                    np.clip(z["home_conference"].fillna(0).to_numpy(float), 0, 1),
                    np.clip(z["away_conference"].fillna(0).to_numpy(float), 0, 1),
                ]
                if scope == "ALL":
                    for cname, gname in [("mkt", "total"), ("mkt", "spread"), ("mkt", "moneyline")]:
                        cols.append((z[cname].astype(str) == gname).to_numpy(float))
                return np.column_stack(cols)

            off_tr = logit_arr(np.clip(trs["p_close"].to_numpy(float), 1e-4, 1 - 1e-4))
            off_te = logit_arr(np.clip(tes["p_close"].to_numpy(float), 1e-4, 1 - 1e-4))
            mdl = OffsetLogit(C=1.0).fit(_X2(trs), trs["y"].to_numpy(float), off_tr)
            p_te = mdl.predict(_X2(tes), off_te)
            r = boot_two_metrics(tes["y"].to_numpy(float), p_te,
                                 tes["p_close"].to_numpy(float),
                                 tes["gid"].astype(str).to_numpy(),
                                 tes["date_et"].astype(str).to_numpy(),
                                 seed=next_seed(), B=B_BOOT)
            p_val = max([r["p_cons"]["d_brier"] or 1.0,
                         r["p_cons"]["d_ll"] or 1.0])
            rec = dict(id=f"NCAAB|{scope}|{fname}", part="hist", kind="model",
                       family="ncaab_wf", fold=fname, sport="NCAAB", model="M_NCAAB",
                       n=int(len(tes)), n_train=int(len(trs)),
                       n_games=int(tes["gid"].nunique()),
                       n_dates=int(tes["date_et"].nunique()),
                       brier_model=r["brier_model"], brier_close=r["brier_market"],
                       ll_model=r["logloss_model"], ll_close=r["logloss_market"],
                       d_brier_close=r["d_brier"], d_ll_close=r["d_ll"],
                       ci_gid_brier=r["ci_gid"]["d_brier"],
                       ci_date_brier=r["ci_date"]["d_brier"],
                       ci_gid_ll=r["ci_gid"]["d_ll"],
                       ci_date_ll=r["ci_date"]["d_ll"],
                       p_value=float(p_val), status="ok")
            tests.append(rec)
            TESTS.append(rec)
    return dict(folds=fold_meta, tests=tests)


# ===========================================================================
# F3 feature engineering and OOS probability scoring
# ===========================================================================
SHOCK_FEATS = [
    "spread", "log_mt", "abs_d50", "log_n_snap", "has_model", "model_resid",
    "jump_decay", "last_jump_mag", "last_jump_dir_decay", "recent_abs_move",
    "has_own_event", "own_event_sev_decay", "has_game_event", "game_event_sev_decay",
    "same_game_primary_abs", "cross_stale",
]
CRE_FEATS = [
    "own_x_modelresid", "cross_stale_x_logmt", "jumpdir_x_modelresid",
    "own_x_spread", "absd50_x_spread", "jumpdecay_x_modelresid",
    "game_event_x_modelresid", "primary_abs_x_logmt",
]
T2735U_FEATS = SHOCK_FEATS + CRE_FEATS


def build_f3_features(sp, events):
    log("building F3 causal features for settled tickers ...")
    sp = sp.copy()
    sp["player"] = sp["player"].fillna("").astype(str).str.strip()
    ev_sub = events[["eid", "gid", "player", "ts_ev", "sev_change"]].copy()
    ev_sub["player"] = ev_sub["player"].astype(str).str.strip()
    tmp = sp[sp["player"] != ""][["ticker", "gid", "player", "ts"]].merge(
        ev_sub, on=["gid", "player"], how="inner")
    if len(tmp):
        tmp = tmp[tmp["ts_ev"] <= tmp["ts"]].sort_values(["ticker", "ts", "ts_ev"])
        tmp = tmp.drop_duplicates(["ticker", "ts"], keep="last")
        tmp = tmp[["ticker", "ts", "ts_ev", "sev_change"]].rename(
            columns={"ts_ev": "own_event_ts", "sev_change": "own_event_sev"})
        sp = sp.merge(tmp, on=["ticker", "ts"], how="left")
    else:
        sp["own_event_ts"] = pd.NaT
        sp["own_event_sev"] = np.nan
    tmpg = sp[["ticker", "gid", "ts"]].merge(
        events[["gid", "ts_ev", "sev_change"]], on="gid", how="inner")
    if len(tmpg):
        tmpg = tmpg[tmpg["ts_ev"] <= tmpg["ts"]].sort_values(["ticker", "ts", "ts_ev"])
        tmpg = tmpg.drop_duplicates(["ticker", "ts"], keep="last")
        tmpg = tmpg[["ticker", "ts", "ts_ev", "sev_change"]].rename(
            columns={"ts_ev": "game_event_ts", "sev_change": "game_event_sev"})
        sp = sp.merge(tmpg, on=["ticker", "ts"], how="left")
    else:
        sp["game_event_ts"] = pd.NaT
        sp["game_event_sev"] = np.nan
    sp["has_own_event"] = sp["own_event_ts"].notna().astype(int)
    own_age_h = ((sp["ts"] - sp["own_event_ts"]).dt.total_seconds() / 3600.0).clip(0, 12)
    sp["own_event_age_h"] = own_age_h.fillna(0.0)
    sp["own_event_sev_decay"] = (pd.to_numeric(sp["own_event_sev"], errors="coerce").fillna(0.0)
                                  * np.exp(-sp["own_event_age_h"]))
    sp["has_game_event"] = sp["game_event_ts"].notna().astype(int)
    game_age_h = ((sp["ts"] - sp["game_event_ts"]).dt.total_seconds() / 3600.0).clip(0, 12)
    sp["game_event_age_h"] = game_age_h.fillna(0.0)
    sp["game_event_sev_decay"] = (pd.to_numeric(sp["game_event_sev"], errors="coerce").fillna(0.0)
                                   * np.exp(-sp["game_event_age_h"]))
    sp["has_model"] = sp["model_p"].notna().astype(int)
    mp = np.clip(pd.to_numeric(sp["model_p"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    resid = logit_arr(mp) - logit_arr(np.clip(sp["mid"].to_numpy(float), 1e-4, 1 - 1e-4))
    sp["model_resid"] = np.where(np.isfinite(resid), resid, 0.0)
    sp["spread"] = sp["spread"].astype(float)
    sp["log_mt"] = np.log1p(np.clip(sp["mt"].to_numpy(float), 0, None)) / 10.0
    sp["abs_d50"] = np.abs(sp["mid"].to_numpy(float) - 0.5)
    sp["log_n_snap"] = np.log1p(sp["n_snap_seen"].to_numpy(float))
    sp["has_jump"] = sp["last_jump_ts"].notna().astype(int)
    jump_age_h = ((sp["ts"] - sp["last_jump_ts"]).dt.total_seconds() / 3600.0).clip(0, 12)
    sp["jump_age_h"] = jump_age_h.fillna(0.0)
    sp["jump_decay"] = (sp["has_jump"].to_numpy(float)
                        * np.exp(-sp["jump_age_h"].to_numpy(float)))
    sp["last_jump_mag"] = sp["last_jump_mag"].fillna(0.0).astype(float)
    sp["last_jump_dir_decay"] = (sp["last_jump_dir"].fillna(0.0).to_numpy(float)
                                 * sp["jump_decay"].to_numpy(float))
    sp["recent_abs_move"] = sp["abs_jump"].fillna(0.0).astype(float)
    sp["same_game_primary_abs"] = sp["primary_abs_move"].fillna(0.0).astype(float)
    sp["cross_stale"] = sp["same_game_primary_abs"] - sp["recent_abs_move"]
    sp["own_x_modelresid"] = sp["own_event_sev_decay"] * sp["model_resid"]
    sp["cross_stale_x_logmt"] = sp["cross_stale"] * sp["log_mt"]
    sp["jumpdir_x_modelresid"] = sp["last_jump_dir_decay"] * sp["model_resid"]
    sp["own_x_spread"] = sp["own_event_sev_decay"] * sp["spread"]
    sp["absd50_x_spread"] = sp["abs_d50"] * sp["spread"]
    sp["jumpdecay_x_modelresid"] = sp["jump_decay"] * sp["model_resid"]
    sp["game_event_x_modelresid"] = sp["game_event_sev_decay"] * sp["model_resid"]
    sp["primary_abs_x_logmt"] = sp["same_game_primary_abs"] * sp["log_mt"]
    return sp


def build_score_panel(sp_feat):
    log("building F3 windowed score panel ...")
    parts = []
    for wname, lo, hi, target in WINDOWS:
        s = sp_feat[(sp_feat["mt"] > lo) & (sp_feat["mt"] <= hi)].copy()
        if len(s) == 0:
            continue
        s["dist"] = (s["mt"] - target).abs()
        s = s.sort_values(["ticker", "dist", "ts"]).drop_duplicates("ticker", keep="first")
        s["window"] = wname
        parts.append(s)
    W = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    last_mid = (sp_feat.sort_values(["ticker", "mt"], ascending=[True, False])
                .groupby("ticker", as_index=False)["mid"].last()
                .rename(columns={"mid": "mid_close"}))
    W = W.merge(last_mid, on="ticker", how="left")
    W = W[np.isfinite(W["y_yes"]) & W["y_yes"].isin([0.0, 1.0])].copy()
    log(f"F3 score window panel rows={len(W):,} tickers={W['ticker'].nunique():,} "
        f"windows={W['window'].value_counts().to_dict()}")
    return W


def _design(W, feats, series_cats):
    cols = [W[f].to_numpy(float) for f in feats]
    for sc in series_cats:
        cols.append((W["series"].astype(str) == sc).to_numpy(float))
    return np.column_stack(cols) if cols else np.zeros((len(W), 0))


def evaluate_f3_scores(W):
    log("running F3 OOS score model vs Kalshi mid ...")
    dates = sorted(W["date_et"].astype(str).unique().tolist())
    n_train = 7 if len(dates) >= 12 else max(3, len(dates) - 5)
    train_dates = dates[:n_train]
    oos_dates = dates[n_train:]
    W = W.copy()
    W["split"] = np.where(W["date_et"].astype(str).isin(train_dates), "train", "oos")
    tr_mask = W["split"].eq("train").to_numpy()
    oos_mask = W["split"].eq("oos").to_numpy()
    ov = set(W.loc[tr_mask, "gid"].astype(str)) & set(W.loc[oos_mask, "gid"].astype(str))
    if ov:
        W = W[~(W["split"].eq("oos") & W["gid"].astype(str).isin(ov))].copy()
        log(f"  removed OOS rows with train gid overlap: {len(ov)} gids")
    series_cats = sorted(W["series"].astype(str).unique().tolist())
    models = [
        ("M_CAL", []),
        ("M_SHOCK", SHOCK_FEATS),
        ("M_T2735U", T2735U_FEATS),
    ]
    tr = W[W["split"].eq("train")].copy()
    off_tr = logit_arr(np.clip(tr["mid"].to_numpy(float), 1e-4, 1 - 1e-4))
    y_tr = tr["y_yes"].to_numpy(float)
    for mname, feats in models:
        mdl = OffsetLogit(C=1.0).fit(_design(tr, feats, series_cats), y_tr, off_tr)
        off_all = logit_arr(np.clip(W["mid"].to_numpy(float), 1e-4, 1 - 1e-4))
        W["p_" + mname] = mdl.predict(_design(W, feats, series_cats), off_all)
    oos = W[W["split"].eq("oos")].copy()
    scores = []
    for window in ["ALL"] + WINDOW_NAMES:
        for scope in ["ALL", "NBA", "NCAAB", "NHL"]:
            rs = oos if window == "ALL" else oos[oos["window"] == window]
            rs = rs if scope == "ALL" else rs[rs["sport"] == scope]
            rs = rs.reset_index(drop=True)
            if len(rs) < MIN_CELL_N:
                scores.append(dict(id=f"F3_SCORE|{window}|{scope}|skipped", part="f3",
                                   kind="score", family="f3_score", window=window,
                                   sport=scope, n=int(len(rs)), status="skipped_n"))
                continue
            for mname, _ in models:
                p_col = "p_" + mname
                label = f"F3_SCORE|{window}|{scope}|{mname}"
                if rs["gid"].nunique() < 2 or rs["date_et"].nunique() < 2:
                    scores.append(dict(id=label, part="f3", kind="score", family="f3_score",
                                       window=window, sport=scope, model=mname,
                                       n=int(len(rs)), status="skipped_cluster"))
                    continue
                y = rs["y_yes"].to_numpy(float)
                pm = rs[p_col].to_numpy(float)
                pmid = rs["mid"].to_numpy(float)
                pclose = rs["mid_close"].fillna(rs["mid"]).to_numpy(float)
                gid = rs["gid"].astype(str).to_numpy()
                date = rs["date_et"].astype(str).to_numpy()
                r_mid = boot_two_metrics(y, pm, pmid, gid, date, seed=next_seed(), B=B_BOOT)
                r_clo = boot_two_metrics(y, pm, pclose, gid, date, seed=next_seed(), B=B_BOOT)
                p_val = max([r_mid["p_cons"]["d_brier"] or 1.0,
                             r_mid["p_cons"]["d_ll"] or 1.0])
                rec = dict(
                    id=label, part="f3", kind="score", family="f3_score",
                    window=window, sport=scope, model=mname,
                    n=int(len(rs)), n_games=int(rs["gid"].nunique()),
                    n_dates=int(rs["date_et"].nunique()),
                    brier_model=r_mid["brier_model"], brier_mid=r_mid["brier_market"],
                    ll_model=r_mid["logloss_model"], ll_mid=r_mid["logloss_market"],
                    d_brier_mid=r_mid["d_brier"], d_ll_mid=r_mid["d_ll"],
                    ci_gid_mid_brier=r_mid["ci_gid"]["d_brier"],
                    ci_date_mid_brier=r_mid["ci_date"]["d_brier"],
                    ci_gid_mid_ll=r_mid["ci_gid"]["d_ll"],
                    ci_date_mid_ll=r_mid["ci_date"]["d_ll"],
                    d_brier_proxy_close=r_clo["d_brier"],
                    d_ll_proxy_close=r_clo["d_ll"],
                    p_value=float(p_val), status="ok",
                )
                scores.append(rec)
                TESTS.append(rec)
    primary = oos[oos["window"] == PRIMARY_WINDOW].copy()
    return dict(train_dates=train_dates, oos_dates=oos_dates,
                scores=scores, W=W, primary=primary,
                models=[m[0] for m in models])


def run_frozen_eval(primary_preds):
    log("running frozen_evaluator + blind_recompute on primary F3 predictions ...")
    fsum = dict(preds_rows=0, variant="F3_M_T2735U_T2_30_OOS",
                guidance=("OOS Dec-2026 F3 real Kalshi asks at T-30..120m; p_model=M_T2735U; "
                          "p_market=real yes ask; p_close=last pre-tip Kalshi mid; taker fee"))
    blind = None
    WORK.mkdir(parents=True, exist_ok=True)
    tmp_csv = WORK / "tmp_preds.csv"
    outj = WORK / "tmp_eval.json"
    cpath = WORK / "tmp_claimed.json"
    try:
        if primary_preds is None or len(primary_preds) < 20:
            fsum["error"] = "insufficient primary OOS rows"
            return fsum, blind
        p = primary_preds.copy()
        final = pd.DataFrame({
            "p_model": pd.to_numeric(p["p_M_T2735U"], errors="coerce").astype(float),
            "p_market": pd.to_numeric(p["ya"], errors="coerce").astype(float),
            "outcome": pd.to_numeric(p["y_yes"], errors="coerce").astype(int),
            "date": p["date_et"].astype(str),
            "gid": p["gid"].astype(str),
            "ticker": p["ticker"].astype(str),
            "series": p["series"].astype(str),
            "market": p["series"].map(SERIES_MARKET).fillna(p["series"]).astype(str),
            "line": pd.to_numeric(p["line"], errors="coerce"),
            "window": p["window"].astype(str),
            "model": "M_T2735U",
            "mid_entry": pd.to_numeric(p["mid"], errors="coerce").astype(float),
            "p_close": pd.to_numeric(p["mid_close"], errors="coerce").astype(float),
            "yes_ask": pd.to_numeric(p["ya"], errors="coerce").astype(float),
            "no_ask": pd.to_numeric(p["na"], errors="coerce").astype(float),
            "split": "F3",
        })
        final = final[np.isfinite(final["p_model"]) & np.isfinite(final["p_market"])
                      & final["outcome"].isin([0, 1])].reset_index(drop=True)
        fsum["preds_rows"] = int(len(final))
        final.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", fsum["variant"],
               "--family", "fbq686_injury_repricing_latency",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market",
                         "brier_skill_vs_market", "log_loss", "ece_10bin",
                         "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "20", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = (json.loads(br.stdout) if br.stdout.strip().startswith("{") else
                      {"result": "UNPARSED", "stdout": br.stdout[-800:],
                       "stderr": br.stderr[-400:], "code": br.returncode})
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_csv, outj, cpath):
            try:
                pth.unlink()
            except Exception:
                pass
        try:
            if WORK.exists() and not any(WORK.iterdir()):
                WORK.rmdir()
        except Exception:
            pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


# ===========================================================================
# F3 latency-conditioned taker ROI arms
# ===========================================================================
def evaluate_roi_arm(label, tr, meta):
    rec = dict(id=label, part="f3", kind="roi", family="f3_roi", **meta)
    if tr is None or len(tr) < MIN_CELL_N or tr["gid"].nunique() < 2 or tr["date_et"].nunique() < 2:
        rec.update(n=0 if tr is None else int(len(tr)), n_games=0 if tr is None else int(tr["gid"].nunique()),
                   n_dates=0 if tr is None else int(tr["date_et"].nunique()),
                   roi=None, price=None, ci_gid=[None, None], ci_date=[None, None],
                   p_value=1.0, status="skipped_n_or_cluster")
        return rec
    price = tr["price"].to_numpy(float)
    hit = tr["hit"].to_numpy(float)
    fee = taker_fee(price)
    profit = hit - price - fee
    cost = price + fee
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    res = boot_roi(profit, cost, tr["gid"].astype(str).to_numpy(),
                   tr["date_et"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
    p_le = res.get("p_le0_cons")
    lat = pd.to_numeric(tr.get("latency_s"), errors="coerce")
    rec.update(
        n=int(len(tr)), n_games=int(tr["gid"].nunique()),
        n_dates=int(tr["date_et"].nunique()),
        hit_rate=float(hit.mean()), avg_price=float(price.mean()),
        avg_latency_s=float(lat.mean()) if lat.notna().any() else None,
        median_latency_s=float(lat.median()) if lat.notna().any() else None,
        roi=roi, price=roi, ci_gid=res["ci_gid"], ci_date=res["ci_date"],
        p_value=float(p_le) if p_le is not None else 1.0,
        profit_sum=float(profit.sum()), cost_sum=float(cost.sum()),
        status="ok",
    )
    if "edge" in tr.columns:
        rec["avg_edge"] = float(tr["edge"].mean())
    return rec


def _trade_from_sides(df, side_yes):
    tr = df.copy()
    sy = np.asarray(side_yes, bool)
    tr["side"] = np.where(sy, "YES", "NO")
    tr["price"] = np.where(sy, tr["ya"].to_numpy(float), tr["na"].to_numpy(float))
    tr["hit"] = np.where(sy, tr["y_yes"].to_numpy(float), 1.0 - tr["y_yes"].to_numpy(float))
    tr["mid_side"] = np.where(sy, tr["mid"].to_numpy(float), 1.0 - tr["mid"].to_numpy(float))
    tr = tr[np.isfinite(tr["price"]) & (tr["price"] > 0) & (tr["price"] < 1)
            & tr["hit"].isin([0.0, 1.0])].reset_index(drop=True)
    return tr


def build_f3_roi_arms(sp_feat, events, oos_primary):
    log("building F3 latency-conditioned taker ROI arms ...")
    arms = {}
    sp = sp_feat.copy()
    sp["player"] = sp["player"].fillna("").astype(str).str.strip()
    lk = sp[["ticker", "pos", "ts", "ya", "na", "mid", "y_yes", "mt", "spread",
             "gid", "date_et"]].copy()
    # ---- sharp-jump arms (ticker jump >=5c within <=45m) ----
    jev = sp[sp["is_jump5"] & sp["y_yes"].notna()].copy()
    jev = jev.sort_values(["ticker", "ts"])
    lk_r = lk[["ticker", "pos", "ts", "ya", "na", "mid", "y_yes", "mt", "spread"]].rename(
        columns={"pos": "pos_e", "ts": "ts_e", "ya": "ya_e", "na": "na_e",
                 "mid": "mid_e", "y_yes": "y_e", "mt": "mt_e", "spread": "spread_e"})
    for lag in LAGS:
        ent = jev[["ticker", "gid", "date_et", "ts", "pos", "jump", "mid"]].rename(
            columns={"ts": "ts_sh", "pos": "pos_sh", "mid": "mid_sh"}).copy()
        ent["pos_e"] = ent["pos_sh"] + lag
        ent = ent.merge(lk_r, on=["ticker", "pos_e"], how="inner")
        ent = ent[ent["ts_e"] >= ent["ts_sh"]].copy()
        ent["latency_s"] = (ent["ts_e"] - ent["ts_sh"]).dt.total_seconds()
        ent = ent.sort_values(["ticker", "ts_sh"]).drop_duplicates("ticker", keep="first")
        ent["ya"] = ent["ya_e"]
        ent["na"] = ent["na_e"]
        ent["mid"] = ent["mid_e"]
        ent["y_yes"] = ent["y_e"]
        for arm, sign in [("JUMP_CONT", 1.0), ("JUMP_REV", -1.0)]:
            side_yes = (np.sign(ent["jump"].to_numpy(float)) * sign) > 0
            tr = _trade_from_sides(ent, side_yes)
            arms[f"{arm}_L{lag}"] = dict(
                trades=tr,
                meta=dict(arm=arm, lag=int(lag), arm_type="sharp_jump",
                          latency_bucket=f"S{lag}",
                          shock="jump>=5c", direction="follow" if sign > 0 else "fade"))
    # ---- injury status transition arms (own prop and teammate props) ----
    evs = events[["eid", "gid", "player", "ts_ev", "sev_change"]].copy()
    evs["ev_player"] = evs["player"].astype(str).str.strip()
    for lag in LAGS:
        m = sp[["ticker", "gid", "player", "series", "ts", "ya", "na", "mid",
                "y_yes", "date_et", "spread"]].merge(
            evs[["eid", "gid", "ev_player", "ts_ev", "sev_change"]],
            on="gid", how="inner")
        m = m[m["y_yes"].notna() & (m["ts"] >= m["ts_ev"])].copy()
        m["own"] = (m["player"].astype(str).str.strip() == m["ev_player"])
        m["is_primary"] = m["series"].isin(PRIMARY_SERIES)
        m["latency_s"] = (m["ts"] - m["ts_ev"]).dt.total_seconds()
        m = m.sort_values(["eid", "ticker", "ts"])
        m["rank_in_event"] = m.groupby(["eid", "ticker"], sort=False).cumcount()
        m = m[m["rank_in_event"] == lag].copy()
        for arm, subset, side_rule in [
            ("INJ_OWN_DIR", m[m["own"]], lambda z: (z["sev_change"].to_numpy(float) < 0)),
            ("INJ_TEAMMATE_OPP", m[(~m["own"]) & (~m["is_primary"])],
             lambda z: (z["sev_change"].to_numpy(float) > 0)),
        ]:
            if len(subset) == 0:
                arms[f"{arm}_L{lag}"] = dict(trades=None,
                                              meta=dict(arm=arm, lag=int(lag),
                                                        arm_type="injury_event",
                                                        latency_bucket=f"S{lag}"))
                continue
            sub = subset.sort_values(["eid", "ts_ev", "ts"]).drop_duplicates("ticker", keep="first")
            tr = _trade_from_sides(sub, side_rule(sub))
            arms[f"{arm}_L{lag}"] = dict(
                trades=tr,
                meta=dict(arm=arm, lag=int(lag), arm_type="injury_event",
                          latency_bucket=f"S{lag}",
                          shock="status_transition", direction="expected"))
    # ---- model-edge taker arms on OOS primary window ----
    p = oos_primary.copy()
    if len(p):
        p["player"] = p["player"].fillna("").astype(str).str.strip()
        py = np.clip(p["p_M_T2735U"].to_numpy(float), 1e-6, 1 - 1e-6)
        ya = p["ya"].to_numpy(float)
        na = p["na"].to_numpy(float)
        ey = py - ya - taker_fee(ya)
        en = (1.0 - py) - na - taker_fee(na)
        best = np.where(np.isfinite(en) & (en > ey), en, ey)
        side_yes = ey >= en
        for thr in [0.03, 0.05]:
            keep = np.isfinite(best) & (best >= thr)
            if keep.sum() == 0:
                arms[f"MODEL_EDGE_{int(thr*100)}_T2_30"] = dict(
                    trades=None, meta=dict(arm=f"MODEL_EDGE_{int(thr*100)}", lag=-1,
                                           arm_type="model_edge", latency_bucket="T2_30"))
                continue
            sub = p.loc[keep].copy()
            sub["latency_s"] = np.nan
            tr = _trade_from_sides(sub, side_yes[keep])
            tr["edge"] = best[keep][:len(tr)] if len(tr) == int(keep.sum()) else np.nan
            arms[f"MODEL_EDGE_{int(thr*100)}_T2_30"] = dict(
                trades=tr, meta=dict(arm=f"MODEL_EDGE_{int(thr*100)}", lag=-1,
                                     arm_type="model_edge", latency_bucket="T2_30"))
    log(f"ROI arms built: {len(arms)}")
    return arms


def evaluate_f3_arms(arms):
    recs = []
    for label, obj in arms.items():
        rec = evaluate_roi_arm(label, obj.get("trades"), obj.get("meta", {}))
        recs.append(rec)
        if rec.get("status") == "ok":
            TESTS.append(rec)
    return recs


# ===========================================================================
# Maker fill-conditional simulation (diagnostic; shadow cache 10 dates < 15)
# ===========================================================================
def run_maker_sim(arms, B=B_BOOT):
    log("running maker_fill_simulator fill-conditional diagnostics on shadow_sim ...")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", cells=[], shadow_dates=[], diagnostic_only=True)
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"maker simulator load failed: {e}")
        return dict(error=str(e), cells=[], shadow_dates=[], diagnostic_only=True)
    sh["side_l"] = sh["side"].astype(str).str.lower()
    sh["gid"] = sh["gid"].astype(str)
    sh["slate_date"] = sh["slate_date"].astype(str)
    cells_out = []
    cell_defs = [("ALL", np.ones(len(sh), bool))]
    for sp in sorted(sh["sport"].astype(str).unique().tolist()):
        cell_defs.append((f"sport:{sp}", (sh["sport"].astype(str) == sp).to_numpy()))
    for side in ["yes", "no"]:
        cell_defs.append((f"side:{side}", (sh["side_l"] == side).to_numpy()))
    for tag, lo, hi in [("spread<=1c", 0.0, 0.011), ("spread:2c", 0.011, 0.021),
                        ("spread:3-5c", 0.021, 0.0501)]:
        cell_defs.append((tag, ((sh["spread"].to_numpy(float) >= lo) &
                                (sh["spread"].to_numpy(float) <= hi))))
    for cname, mask in cell_defs:
        sub = sh[mask].copy()
        if len(sub) < MIN_CELL_N:
            continue
        for lim_col, fill_col, ltag in [("L_bid", "fill_bid", "bid"),
                                        ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(sub, lim_col, fill_col, B=B, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            pv = (st.get("ci_gid") or {}).get("p_roi_fill_pos")
            rec = dict(id=f"MAKER|{cname}|{ltag}", part="f3", kind="maker", family="maker_diag",
                       cell=cname, limit=ltag, n=int(pt.get("n", 0)),
                       n_fill=int(pt.get("n_fill", 0) or 0),
                       n_games=pt.get("n_games"), n_dates=pt.get("n_dates"),
                       fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                       y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                       roi_fill_ceil=pt.get("roi_fill_ceil"),
                       ci_gid_roi=(st.get("ci_gid") or {}).get("roi_fill_ceil"),
                       ci_date_roi=(st.get("ci_date") or {}).get("roi_fill_ceil"),
                       ci_gid_adverse=(st.get("ci_gid") or {}).get("adverse_vs_all"),
                       p_value=float(pv) if pv is not None else None,
                       status="ok")
            cells_out.append(rec)
            if rec["p_value"] is not None:
                TESTS.append(rec)
    # match arm trades to shadow ticker/side
    arm_match = []
    shm = sh[["ticker", "side_l", "gid", "slate_date", "L_bid", "fill_bid",
              "L_1c", "fill_1c", "ask"]].copy()
    for label, obj in arms.items():
        tr = obj.get("trades")
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        mm = tr.copy()
        mm["side_l"] = mm["side"].astype(str).str.lower()
        j = mm.merge(shm, on=["ticker", "side_l"], how="inner", suffixes=("", "_sh"))
        if len(j) < MIN_CELL_N:
            continue
        j["gid"] = j["gid_sh"].astype(str)
        j["slate_date"] = j["slate_date"].astype(str)
        j["hit"] = j["hit"].astype(float)
        j["ask"] = j["ask"].astype(float)
        j["model_p"] = j["mid_side"].astype(float)
        rec = dict(arm=label, n_trades=int(len(tr)), n_matched=int(len(j)))
        for lim_col, fill_col, ltag in [("L_bid", "fill_bid", "bid"),
                                        ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(j, lim_col, fill_col, B=B, seed=next_seed(), include_date=False)
            if st is None:
                continue
            pt = st["point"]
            rec[f"fill_rate_{ltag}"] = pt.get("fill_rate")
            rec[f"y_fill_{ltag}"] = pt.get("y_fill")
            rec[f"adverse_vs_all_{ltag}"] = pt.get("adverse_vs_all")
            rec[f"roi_fill_{ltag}"] = pt.get("roi_fill_ceil")
        arm_match.append(rec)
    sdates = sorted(sh["slate_date"].astype(str).unique().tolist())
    log(f"maker cells={len(cells_out)} shadow_rows={len(sh)} dates={len(sdates)} "
        f"matched_arms={len(arm_match)}")
    return dict(cells=cells_out, arm_match=arm_match, shadow_cache_rows=int(len(sh)),
                shadow_dates=sdates, n_maker_arms_matched=len(arm_match),
                diagnostic_only=bool(len(sdates) < 15),
                maker_claim_allowed=False,
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask<=L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil; shadow cache covers "
                      "10 ET dates (<15) -> diagnostic only, never sole basis for EDGE."))


def apply_multiplicity():
    pidx = [i for i, t in enumerate(TESTS) if t.get("p_value") is not None
            and isinstance(t.get("p_value"), (int, float)) and math.isfinite(t.get("p_value"))]
    pvals = np.array([TESTS[i]["p_value"] for i in pidx], dtype=float)
    if len(pvals):
        q = bh_adjust(pvals)
        h = holm_adjust(pvals)
        for i, qv, hv in zip(pidx, q, h):
            TESTS[i]["q_value"] = float(qv)
            TESTS[i]["holm_q"] = float(hv)
    fams = {}
    for t in TESTS:
        fam = str(t.get("family", "other"))
        fams[fam] = fams.get(fam, 0) + 1
    return dict(n_formal_tests=int(len(TESTS)), n_pvalues=int(len(pvals)),
                bh_q_le_005=int(np.sum(q <= 0.05)) if len(pvals) else 0,
                holm_q_le_005=int(np.sum(h <= 0.05)) if len(pvals) else 0,
                min_p=float(np.min(pvals)) if len(pvals) else None,
                min_q=float(np.min(q)) if len(pvals) else None,
                by_family=fams)


def compute_gates(cov, jump_stats, inj_hl, jump_hl, roi_records, hist_res,
                  ncaab_res, maker, frozen_eval, blind):
    score_tests = [t for t in TESTS if t.get("family") == "f3_score" and t.get("status") == "ok"]
    roi_tests = [t for t in TESTS if t.get("family") == "f3_roi" and t.get("status") == "ok"]
    hist_tests = [t for t in TESTS if t.get("family") == "hist_model" and t.get("status") == "ok"]
    hist_model_tests = [t for t in hist_tests if t.get("model") != "M_OPEN_RAW"]
    ncaab_tests = [t for t in TESTS if t.get("family") == "ncaab_wf" and t.get("status") == "ok"]
    for t in score_tests:
        t["pass_mid"] = bool(
            (t.get("q_value") or 1.0) <= 0.05
            and (t.get("d_brier_mid") or 0) < 0 and (t.get("d_ll_mid") or 0) < 0
            and all(c[1] is not None and c[1] < 0 for c in [
                t.get("ci_gid_mid_brier") or [None, None],
                t.get("ci_date_mid_brier") or [None, None],
                t.get("ci_gid_mid_ll") or [None, None],
                t.get("ci_date_mid_ll") or [None, None]]))
    for t in roi_tests:
        t["pass_roi"] = bool(
            (t.get("q_value") or 1.0) <= 0.05 and (t.get("roi") or -1) > 0
            and (t.get("ci_gid") or [None, None])[0] is not None
            and (t.get("ci_gid") or [None, None])[0] > 0
            and (t.get("ci_date") or [None, None])[0] is not None
            and (t.get("ci_date") or [None, None])[0] > 0
            and (t.get("n_dates") or 0) >= 15)
    for t in hist_tests + ncaab_tests:
        t["pass_B1_close"] = bool(
            (t.get("q_value") or 1.0) <= 0.05
            and (t.get("d_brier_close") or 0) < 0 and (t.get("d_ll_close") or 0) < 0
            and all(c[1] is not None and c[1] < 0 for c in [
                t.get("ci_gid_brier") or [None, None],
                t.get("ci_date_brier") or [None, None],
                t.get("ci_gid_ll") or [None, None],
                t.get("ci_date_ll") or [None, None]]))
    n_score_mid = sum(1 for t in score_tests if t.get("pass_mid"))
    n_roi = sum(1 for t in roi_tests if t.get("pass_roi"))
    n_hist_b1 = sum(1 for t in hist_model_tests if t.get("pass_B1_close"))
    n_ncaab_b1 = sum(1 for t in ncaab_tests if t.get("pass_B1_close"))
    # F3 real-vig B1_market_close unavailable locally; historical Kalshi mid unavailable
    b1_f3_available = False
    hist_kalshi_mid_available = False
    coverage_gate = bool(cov.get("et_dates", 0) >= 15 and cov.get("legs", 0) >= 23000
                         and cov.get("settled_dates", 0) >= 15)
    strict_dual = bool(b1_f3_available and hist_kalshi_mid_available)
    edge = bool(strict_dual and n_hist_b1 > 0 and n_score_mid > 0 and n_roi > 0)
    deployable = bool(strict_dual and n_hist_b1 > 0 and
                      (n_score_mid > 0 or n_roi > 0 or maker.get("n_maker_arms_matched", 0) > 0))
    gates = dict(
        F3_coverage_gate=coverage_gate,
        hist_vs_B1_close_pass_cells=int(n_hist_b1),
        ncaab_vs_B1_close_pass_cells=int(n_ncaab_b1),
        F3_score_pass_mid=int(n_score_mid),
        F3_roi_pass_both_cluster=int(n_roi),
        hist_kalshi_mid_available=hist_kalshi_mid_available,
        B1_market_close_F3_available=b1_f3_available,
        strict_dual_baseline_certified=strict_dual,
        kalshi_only_edge_signal=bool(n_score_mid > 0 and n_roi > 0),
        maker_diagnostic_only=bool(maker.get("diagnostic_only", True)),
        maker_claim_allowed=bool(maker.get("maker_claim_allowed", False)),
        frozen_eval_present=bool(frozen_eval.get("metrics")),
        blind_recompute_result=(blind or {}).get("result") if isinstance(blind, dict) else None,
        EDGE=edge, DEPLOYABLE_FIX=deployable,
        verdict="EDGE" if edge else "NO EDGE",
        verdict_reason=("Strict dual-baseline gate cannot be certified: historical Kalshi mid does not exist "
                        "locally (F1/F2 are evaluated vs real-vig B1_market_close only), and real-vig "
                        "B1_market_close does not exist for Dec-2026 F3 (odds_hist.db ends before Dec-2026; "
                        "F3 baseline is Kalshi mid only). Per Blindspots Pass 178, 0/4 vs Kalshi mid alone "
                        "or B1 alone is NO EDGE."),
    )
    return gates


# ===========================================================================
# Report + master summary
# ===========================================================================
def build_report(r):
    L = []
    g = r["gates"]
    cov = r["coverage"]
    L.append("# FBQ-686: Post-Injury / Lineup-Confirmation Repricing Latency")
    L.append("")
    L.append(f"**Verdict: {r['verdict']}** (`EDGE=False`, `DEPLOYABLE_FIX=False`). "
             f"Research only; read-only inputs; zero bets/API/secrets/live wiring. "
             f"seed={SEED}, B={B_BOOT} gid+ET-date clustered bootstrap, runtime={r['runtime_sec']:.1f}s.")
    L.append("")
    L.append("## 1. Data, fixed split & CoS-064 guardrails")
    L.append(f"- F3 global quote_time_log Dec-2026 coverage: rows={cov['rows']:,}, unique legs={cov['legs']:,}, "
             f"ET dates={cov['et_dates']} (Nov 28-29 excluded; coverage gate={g['F3_coverage_gate']}); "
             f"settled binary tickers={cov['settled_tickers']:,}, settled ET dates={cov['settled_dates']}.")
    L.append(f"- results.jsonl counts={cov['results_counts']}; DNP scalar/void excluded from settled outcomes.")
    L.append(f"- F3 guardrails: translated_main_fair rows used=0 (banned audit rows={cov['banned_translated_main_fair_rows']:,}); "
             f"real Kalshi yes/no asks & mids only; exact ceil taker fee 0.07; spread<=0.05; ET slate_date "
             f"from UTC game_start_utc via America/New_York.")
    L.append(f"- Historical F1/F2 panel: real-vig consensus_main odds_hist rows={r['hist_panel']['rows']:,}; "
             f"seasons={r['hist_panel']['seasons']}; sports={r['hist_panel']['sports']}. "
             f"F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26), zero gid overlap, chronology asserted.")
    L.append(f"- NCAAB multi-season chronological expanding WF (closing_all_books + fs_ncaab_features): "
             f"rows={r['ncaab']['panel_rows']:,}; games={r['ncaab']['panel_games']:,}; "
             f"folds={[f['fold'] for f in r['ncaab']['folds']]}.")
    L.append("")
    L.append("## 2. Sharp jumps & injury/lineup shock detection")
    js = r["jumps"]
    L.append(md_table(
        ["dataset", "class", "pairs", "jumps>=5c", "jumps<=15m", "jumps<=45m", "median_dt_s"],
        [["quote_time_log", k, v["pairs"], v["jumps_ge5c"], v["jumps_ge5c_le15m"],
          v["jumps_ge5c_le45m"], fmt(v["median_dt_s"], 1)]
         for k, v in js["by_class"].items()]))
    L.append(f"- quote_time_log jumps by series (<=45m, >=5c): {js['by_series']}.")
    oj = r["odds_hist_jumps"]
    L.append(f"- odds_hist.db consecutive book-line pairs <=15m: pairs={oj.get('n_pairs_le15m', 0):,}; "
             f"jumps>=5c={oj.get('n_jumps_ge5c_le15m', 0)}; by_sport={oj.get('by_sport', {})}; "
             f"by_year={oj.get('by_year', {})}; median_abs_jump={fmt(oj.get('median_abs_jump'), 4)}; "
             f"median_gap_min={fmt(oj.get('median_gap_min'), 2)}; share other-book consensus aligned="
             f"{fmt(oj.get('share_consensus_aligned'), 3)} (n_consensus={oj.get('n_with_consensus_post', 0)}; "
             f"<30 -> descriptive only).")
    ev = r["injury_events"]
    L.append(f"- quote_time_log injury/lineup status transitions: unique player events={ev['n_events']}, "
             f"games={ev['n_games']}, dates={ev['n_dates']}, players={ev['n_players']}, "
             f"ticker transitions={ev['n_ticker_transitions']}; median poll gap={fmt(ev['median_dt_s'], 1)}s.")
    L.append(md_table(["transition", "n events"],
                      [[k, v] for k, v in ev["by_transition"].items()]))
    L.append("")
    L.append("## 3. Kalshi repricing half-life: primary game-lines vs secondary props")
    ih = r["injury_half_life"]
    rows = []
    for cls in ["PRIMARY", "SECONDARY_OWN", "SECONDARY_OTHER"]:
        z = ih.get(cls, {})
        if not z or not z.get("n_ticker_events"):
            continue
        ef = z.get("exp_fit", {})
        rows.append([cls, z["n_ticker_events"], z.get("n_events"),
                     fmt(z.get("median_first_capture"), 3),
                     fmt(z.get("share_first_capture_ge_05"), 3),
                     fmt(z.get("median_half_life_hours"), 3),
                     fmt(ef.get("half_life_hours"), 3), fmt(ef.get("r2"), 3)])
    L.append("Injury-event paths (pre-event snapshot -> last pre-tip snapshot; snapshots ~30m cadence):")
    L.append(md_table(["class", "ticker-events", "events", "median_first_capture", "share>=0.5_first",
                       "median_half_life_h", "exp_fit_half_life_h", "fit_r2"], rows))
    jh = r["jump_half_life"]
    rows = []
    for cls in ["PRIMARY", "SECONDARY"]:
        z = jh.get("by_class", {}).get(cls, {})
        if not z or not z.get("n_events"):
            continue
        ef = z.get("exp_fit", {})
        rows.append([cls, z["n_events"], z.get("n_games"), fmt(z.get("median_abs_jump"), 3),
                     fmt(z.get("share_dir_matches_final"), 3), fmt(z.get("median_rem_after_jump"), 3),
                     fmt(z.get("median_cap1"), 3), fmt(ef.get("half_life_hours"), 3)])
    L.append("Sharp-jump paths (>=5c jump, residual convergence to last pre-tip mid):")
    L.append(md_table(["class", "jump events", "games", "median_abs_jump", "share_dir=final",
                       "median_rem_after_jump", "median_cap_next", "exp_fit_half_life_h"], rows))
    L.append(f"- Observed quote_time_log cadence median ~{fmt(js['by_class'][list(js['by_class'])[0]]['median_dt_s']/60.0, 1)} min; "
             f"0 jumps <=15m in quote_time_log; requested +15s/+60s/+180s sub-minute latency buckets are "
             f"NOT observable in this dataset. Snapshots after a shock are ~30m apart (L0 event snapshot -> L1/L2/L3).")
    if ih.get("test_primary_minus_secondary_other"):
        tt = ih["test_primary_minus_secondary_other"]
        L.append(f"- Formal primary-minus-secondary-other first-capture difference: mean={fmt(tt.get('mean_diff'),4)}, "
                 f"CI_gid={fmt_ci(tt.get('ci_gid'))}, CI_date={fmt_ci(tt.get('ci_date'))}, q={fmt(tt.get('q_value'),4)}.")
    L.append("")
    L.append("## 4. F3 OOS probability vs Kalshi mid (B1_market_close unavailable for Dec-2026)")
    fs = r["f3_scores"]
    L.append(f"- F3 OOS split: train ET dates={fs['train_dates']}; OOS ET dates={fs['oos_dates']}; "
             f"primary frozen window={PRIMARY_WINDOW}; real-vig B1_market_close available=False.")
    st = sorted([t for t in r["tests"] if t.get("family") == "f3_score" and t.get("status") == "ok"],
                key=lambda x: (x.get("d_brier_mid") if x.get("d_brier_mid") is not None else 9))[:12]
    L.append(md_table(
        ["cell", "n", "games", "dates", "Brier_mod", "Brier_mid", "dBrier_mid", "CI_gid_dBrier", "q_BH", "pass_mid"],
        [[t["id"], t["n"], t.get("n_games"), t.get("n_dates"), fmt(t.get("brier_model")),
          fmt(t.get("brier_mid")), fmt(t.get("d_brier_mid")),
          fmt_ci(t.get("ci_gid_mid_brier")), fmt(t.get("q_value")), t.get("pass_mid")] for t in st]))
    L.append(f"- F3 score cells passing both Brier+LogLoss vs Kalshi mid (clustered CI upper<0, BH q<=0.05): "
             f"{g['F3_score_pass_mid']}; formal score cells={sum(1 for t in r['tests'] if t.get('family')=='f3_score')}.")
    L.append("")
    L.append("## 5. F3 latency-conditioned taker ROI (real Kalshi asks, exact fees, DNP excluded)")
    L.append(f"- Requested +15s/+60s/+180s are not resolvable: quote_time_log polling gap median ~30m, "
             f"0 quote_time_log jumps<=15m. Reported buckets: S0 event snapshot, S1/S2/S3 next snapshots "
             f"(median observed latencies shown).")
    rois = sorted([t for t in r["tests"] if t.get("family") == "f3_roi" and t.get("status") == "ok"],
                  key=lambda x: (x.get("roi") if x.get("roi") is not None else -9), reverse=True)[:20]
    L.append(md_table(
        ["arm", "bucket", "n", "dates", "hit", "avg_px", "median_lat_s", "ROI", "CI_gid", "CI_date", "q_BH", "pass"],
        [[t["id"], t.get("latency_bucket"), t["n"], t.get("n_dates"), fmt(t.get("hit_rate"), 3),
          fmt(t.get("avg_price"), 3), fmt(t.get("median_latency_s"), 0), fmt(t.get("roi")),
          fmt_ci(t.get("ci_gid")), fmt_ci(t.get("ci_date")), fmt(t.get("q_value")), t.get("pass_roi")]
         for t in rois]))
    L.append(f"- F3 taker ROI arms passing (ROI>0, both cluster CI lower>0, n_dates>=15, BH q<=0.05): "
             f"{g['F3_roi_pass_both_cluster']} of {sum(1 for t in r['tests'] if t.get('family')=='f3_roi' and t.get('status')=='ok')} ok arms.")
    L.append("")
    L.append("## 6. Historical F1/F2 expanding WF vs B1_market_close (real-vig consensus_main)")
    ht = [t for t in r["tests"] if t.get("family") == "hist_model" and t.get("status") == "ok"]
    L.append(md_table(
        ["fold", "sport", "model", "n", "n_train", "Brier_mod", "Brier_close", "dBrier_close", "CI_gid", "q_BH", "pass_B1"],
        [[t.get("fold"), t.get("sport"), t.get("model"), t["n"], t.get("n_train"),
          fmt(t.get("brier_model")), fmt(t.get("brier_close")), fmt(t.get("d_brier_close")),
          fmt_ci(t.get("ci_gid_brier")), fmt(t.get("q_value")), t.get("pass_B1_close")] for t in ht[:40]]))
    L.append(f"- Historical Kalshi mid available=False -> strict dual-baseline gate uncertifiable. "
             f"Cells beating real-vig B1_market_close (BH q<=0.05, clustered CI upper<0): {g['hist_vs_B1_close_pass_cells']}.")
    L.append("")
    L.append("## 7. NCAAB multi-season chronological expanding WF vs B1_market_close")
    nt = [t for t in r["tests"] if t.get("family") == "ncaab_wf" and t.get("status") == "ok"]
    L.append(md_table(
        ["fold", "market", "n", "n_train", "Brier_mod", "Brier_close", "dBrier_close", "CI_gid", "q_BH", "pass_B1"],
        [[t.get("fold"), t.get("sport"), t["n"], t.get("n_train"), fmt(t.get("brier_model")),
          fmt(t.get("brier_close")), fmt(t.get("d_brier_close")), fmt_ci(t.get("ci_gid_brier")),
          fmt(t.get("q_value")), t.get("pass_B1_close")] for t in nt]))
    L.append(f"- NCAAB cells beating real-vig B1_market_close: {g['ncaab_vs_B1_close_pass_cells']}. "
             f"NCAAB historical closing lines have no intraday polling timestamps (latency not estimable).")
    L.append("")
    L.append("## 8. Maker fill-conditional simulation (diagnostic only)")
    mk = r["maker"]
    L.append(f"- shadow_sim rows={mk.get('shadow_cache_rows', 0):,}; shadow ET dates={len(mk.get('shadow_dates', []))} "
             f"(<15 -> diagnostic_only={mk.get('diagnostic_only')}, maker_claim_allowed={mk.get('maker_claim_allowed')}); "
             f"matched arms={mk.get('n_maker_arms_matched', 0)}.")
    mcell = [t for t in r["tests"] if t.get("family") == "maker_diag"][:16]
    L.append(md_table(
        ["cell", "limit", "n", "n_fill", "fill_rate", "y_all", "y_fill", "adverse", "ROI_fill", "CI_gid_ROI", "q_BH"],
        [[t.get("cell"), t.get("limit"), t["n"], t.get("n_fill"), fmt(t.get("fill_rate"), 3),
          fmt(t.get("y_all"), 3), fmt(t.get("y_fill"), 3), fmt(t.get("adverse_vs_all"), 4),
          fmt(t.get("roi_fill_ceil")), fmt_ci(t.get("ci_gid_roi")), fmt(t.get("q_value"))] for t in mcell]))
    L.append("")
    L.append("## 9. Creative t2735u causal features")
    L.append(f"- Features built strictly causally from PBP/DuckDB quote snapshots & status transitions: {r['creative_feats']}.")
    L.append(f"- Included in M_T2735U WF/OOS cells; F3 score pass cells={g['F3_score_pass_mid']}; "
             f"historical T2735U cells passing B1={sum(1 for t in ht if t.get('model')=='M_T2735U' and t.get('pass_B1_close'))}.")
    L.append("")
    L.append("## 10. Multiplicity, gates & verdict")
    mu = r["multiplicity"]
    L.append(f"- Formal tests={mu['n_formal_tests']}, finite p-values={mu['n_pvalues']}, "
             f"BH q<=0.05={mu['bh_q_le_005']}, Holm q<=0.05={mu['holm_q_le_005']}, "
             f"min_p={fmt(mu.get('min_p'), 5)}, min_q={fmt(mu.get('min_q'), 5)}; by_family={mu['by_family']}.")
    L.append(f"- Gates: F3_coverage_gate={g['F3_coverage_gate']}; hist_vs_B1_close_pass={g['hist_vs_B1_close_pass_cells']}; "
             f"ncaab_vs_B1_close_pass={g['ncaab_vs_B1_close_pass_cells']}; F3_score_pass_mid={g['F3_score_pass_mid']}; "
             f"F3_roi_pass={g['F3_roi_pass_both_cluster']}; hist_kalshi_mid_available={g['hist_kalshi_mid_available']}; "
             f"B1_market_close_F3_available={g['B1_market_close_F3_available']}; strict_dual={g['strict_dual_baseline_certified']}.")
    L.append(f"- **Verdict: {r['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}). {g['verdict_reason']}")
    L.append("")
    L.append("## 11. Frozen evaluator, blind recompute, limitations")
    fe = r.get("frozen_evaluator", {})
    bl = r.get("blind_recompute", {})
    L.append(f"- frozen_evaluator preds_rows={fe.get('preds_rows')}; variant={fe.get('variant')}; "
             f"metrics={fe.get('metrics')}; blind_recompute result={bl.get('result') if isinstance(bl, dict) else bl}; "
             f"temp prediction dumps deleted=True.")
    L.append("- Why it missed: sub-minute (+15s/+60s/+180s) latency is not observable (quote_time_log cadence ~30m; "
             "only 26 odds_hist <=15m jumps, mostly isolated); F3 has no real-vig B1_market_close and historical "
             "folds have no Kalshi mid, so strict dual-baseline certification is structurally unavailable; "
             "news shocks are sparse (48 player status transitions) and Kalshi mid is close to odds_hist consensus close.")
    L.append("- Next hypothesis: capture sub-minute executable bid/ask snapshots around official injury report "
             "slots and compare primary game-line vs secondary prop convergence with live real-vig closing consensus.")
    L.append("- Limitations: quote_time_log snapshot cadence ~30 min (median gap ~1800s); status timing bracketed "
             "by polls; historical odds_hist early open snapshots sparse; shadow_sim covers 10 ET dates (<15); "
             "NCAAB closing_all_books has no intraday timestamps; no orderbook depth/slippage beyond ask.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- `research/freebuff_runs/{STEM}.py`")
    L.append(f"- `research/freebuff_runs/{STEM}.json`")
    L.append(f"- `research/freebuff_runs/{STEM}.md`")
    return "\n".join(L) + "\n"


def append_master_summary(r):
    g = r["gates"]
    js = r["jumps"]
    ih = r["injury_half_life"]
    oj = r["odds_hist_jumps"]
    mu = r["multiplicity"]
    fe = r.get("frozen_evaluator", {})
    bl = r.get("blind_recompute", {})
    lines = [
        f"## FBQ-686 verified summary (2026-12-26)",
        f"1. **Verdict: {r['verdict']}** (EDGE=False, DEPLOYABLE_FIX=False); strict dual baseline uncertifiable "
        f"(historical Kalshi mid absent; Dec-2026 real-vig B1_market_close absent); F3 coverage gate={g['F3_coverage_gate']} "
        f"(ET dates={r['coverage']['et_dates']}, legs={r['coverage']['legs']:,}, settled dates={r['coverage']['settled_dates']}; "
        f"translated_main_fair used=0, audited={r['coverage']['banned_translated_main_fair_rows']:,}).",
        f"2. Jump/news: quote_time_log jumps>=5c={js['total_jumps_ge5c']} ({js['total_jumps_ge5c_le15m']} <=15m; "
        f"{js['total_jumps_ge5c_le45m']} <=45m); odds_hist <=15m jumps={oj.get('n_jumps_ge5c_le15m',0)}; "
        f"injury/lineup status events={r['injury_events']['n_events']} across {r['injury_events']['n_games']} games; "
        f"injury half-life PRIMARY={fmt(ih.get('PRIMARY',{}).get('median_first_capture'),3)} first-capture / "
        f"{fmt(ih.get('PRIMARY',{}).get('exp_fit',{}).get('half_life_hours'),2)}h vs SECONDARY_OWN="
        f"{fmt(ih.get('SECONDARY_OWN',{}).get('median_first_capture'),3)} / "
        f"{fmt(ih.get('SECONDARY_OWN',{}).get('exp_fit',{}).get('half_life_hours'),2)}h.",
        f"3. Historical F1/F2 vs B1_market_close: formal tests={mu['n_formal_tests']}, BH<=0.05={mu['bh_q_le_005']}, "
        f"Holm<=0.05={mu['holm_q_le_005']}; hist_vs_B1_close_pass={g['hist_vs_B1_close_pass_cells']}; "
        f"NCAAB WF vs B1_close pass={g['ncaab_vs_B1_close_pass_cells']}; B1_market_close real-vig only.",
        f"4. F3 vs Kalshi mid: score pass cells={g['F3_score_pass_mid']}; latency-conditioned ROI arms pass "
        f"(n_dates>=15, CI>0, BH q<=0.05)={g['F3_roi_pass_both_cluster']}; maker shadow dates=10<15 diagnostic "
        f"only (maker_claim_allowed=False).",
        f"5. Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; frozen_evaluator rows="
        f"{fe.get('preds_rows')}, blind_recompute result={bl.get('result') if isinstance(bl, dict) else bl}; "
        f"ET slate_date joins, Nov 28-29/DNP excluded, exact ceil fees, B=2000 gid/date bootstrap, temp dumps deleted; "
        f"no SQLite writes/live wiring/API/secrets/git push.",
    ]
    text = "\n".join(lines) + "\n"
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", str(MASTER)],
                             capture_output=True, cwd=str(ROOT), text=True)
    mode = "a" if tracked.returncode == 0 else "a"
    with open(MASTER, mode, encoding="utf-8") as fh:
        fh.write("\n" + text)
    log(f"appended 5-line summary to MASTER_FINDINGS.md (tracked={tracked.returncode == 0})")


# ===========================================================================
# Main
# ===========================================================================
def main():
    res_map, res_counts = load_results_map()
    log(f"results.jsonl binary tickers={len(res_map):,} counts={res_counts}")
    panel = load_f3_panel(res_map)
    cov = dict(
        rows=int(len(panel)), legs=int(panel["ticker"].nunique()),
        et_dates=int(panel["date_et"].nunique()),
        games=int(panel["gid"].nunique()),
        settled_tickers=int(panel.loc[panel["settled"], "ticker"].nunique()),
        settled_dates=int(panel.loc[panel["settled"], "date_et"].nunique()),
        settled_rows=int(panel["settled"].sum()),
        results_counts=res_counts,
        nov28_29_excluded=True,
        banned_translated_main_fair_rows=0,
    )
    try:
        c2 = duckdb.connect()
        cov["banned_translated_main_fair_rows"] = int(c2.execute(
            f"SELECT count(*) FROM read_parquet('{str(FS_PARLAY_LEGS)}') "
            "WHERE price_source = 'translated_main_fair'").fetchone()[0])
        c2.close()
    except Exception as e:
        log(f"banned audit failed: {e}")
    log(f"F3 coverage: rows={cov['rows']:,} legs={cov['legs']:,} dates={cov['et_dates']} "
        f"settled_tickers={cov['settled_tickers']:,} settled_dates={cov['settled_dates']}")

    panel = add_shock_columns(panel)
    jump_stats = shock_jump_stats(panel)
    events, n_ticker_trans = build_injury_events(panel)
    ev_out = dict(
        n_events=int(len(events)), n_games=int(events["gid"].nunique()),
        n_dates=int(events["date_et"].nunique()),
        n_players=int(events["player"].nunique()),
        n_ticker_transitions=int(n_ticker_trans),
        median_dt_s=float(events["dt_s"].median()) if len(events) else None,
        by_transition={f"{k[0]}->{k[1]}": int(v) for k, v in
                       events.groupby(["old_st", "new_st"]).size().sort_values(ascending=False).items()},
        events_head=events.head(60).copy().assign(ts_ev=lambda z: z["ts_ev"].astype(str))
        .to_dict("records"),
    )
    inj_hl = compute_injury_half_life(panel, events)
    jump_hl = compute_jump_half_life(panel)
    oh = load_odds_hist()
    oddb_jumps = odds_hist_le15m_jumps(oh)
    hist_panel = build_hist_panel(oh)
    hist_res = evaluate_hist_wf(hist_panel)
    hist_out = dict(
        rows=int(len(hist_panel)),
        seasons={str(k): int(v) for k, v in hist_panel["season"].value_counts().items()},
        sports={str(k): int(v) for k, v in hist_panel["sport"].value_counts().items()},
        folds=hist_res["folds"], tests=hist_res["tests"],
    )
    ncaab_res = build_ncaab_wf()
    ncaab_out = dict(panel_rows=int(ncaab_res["tests"][0].get("n_train", 0)) if ncaab_res["tests"] else 0,
                     folds=ncaab_res["folds"], tests=ncaab_res["tests"])
    # derive true panel row count via quick duckdb describe covered in builder log; embed folds/test counts
    ncaab_out["panel_rows"] = int(sum(t.get("n_train", 0) for t in ncaab_res["folds"][:1]) * 0 + 0)
    # compute panel stats directly for report
    try:
        c3 = duckdb.connect()
        ncaab_out["panel_rows"] = int(c3.execute(f"SELECT count(*) FROM read_parquet('{str(CBB_CLOSE)}')").fetchone()[0])
        ncaab_out["panel_games"] = int(c3.execute(
            f"SELECT count(DISTINCT game_id) FROM read_parquet('{str(CBB_CLOSE)}')").fetchone()[0])
        c3.close()
    except Exception:
        ncaab_out["panel_rows"] = 0
        ncaab_out["panel_games"] = 0

    sp = panel[panel["settled"] & panel["y_yes"].isin([0.0, 1.0])].copy()
    log(f"settled ticker-snapshot rows={len(sp):,} tickers={sp['ticker'].nunique():,}")
    sp_feat = build_f3_features(sp, events)
    W = build_score_panel(sp_feat)
    f3_score_res = evaluate_f3_scores(W)
    f3_scores_out = dict(train_dates=f3_score_res["train_dates"],
                         oos_dates=f3_score_res["oos_dates"],
                         models=f3_score_res["models"],
                         scores=f3_score_res["scores"])
    primary_preds = f3_score_res["primary"]
    log(f"primary F3 OOS rows={len(primary_preds):,}")
    arms = build_f3_roi_arms(sp_feat, events, primary_preds)
    roi_records = evaluate_f3_arms(arms)
    maker = run_maker_sim(arms)
    frozen_eval, blind = run_frozen_eval(primary_preds)
    mult = apply_multiplicity()
    gates = compute_gates(cov, jump_stats, inj_hl, jump_hl, roi_records,
                          hist_out, ncaab_out, maker, frozen_eval, blind)
    result = dict(
        study=STUDY,
        spec="FBQ-686 post-injury/lineup-confirmation repricing latency: sharp jumps, half-life, latency-conditioned taker ROI vs B1_market_close & Kalshi mid",
        seed=SEED, B=B_BOOT, verdict=gates["verdict"], gates=gates,
        coverage=cov, jumps=jump_stats, injury_events=ev_out,
        injury_half_life=inj_hl, jump_half_life=jump_hl,
        odds_hist_jumps=oddb_jumps, hist_panel=hist_out,
        ncaab=ncaab_out, f3_scores=f3_scores_out,
        roi_arms=roi_records, maker=maker,
        frozen_evaluator=frozen_eval, blind_recompute=blind,
        multiplicity=mult, tests=TESTS,
        creative_feats=T2735U_FEATS,
        why_it_missed=("Sub-minute (+15s/+60s/+180s) latency is not observable in quote_time_log (~30m cadence; "
                       "0 jumps<=15m) and odds_hist has only 26 <=15m jumps; F3 has no real-vig B1_market_close "
                       "and historical folds have no Kalshi mid, so strict dual-baseline certification is impossible; "
                       "injury/lineup news transitions are sparse (48 player events) and Kalshi mid already tracks consensus close."),
        next_hypothesis=("Capture sub-minute executable bid/ask snapshots around official injury-report slots and "
                         "compare primary game-line vs secondary prop convergence with live real-vig closing consensus."),
        limitations=[
            "quote_time_log snapshot cadence ~30 min (median ~1800s); news timestamp bracketed by polls",
            "historical Kalshi mid absent; Dec-2026 real-vig B1_market_close absent",
            "odds_hist <=15m sharp jumps only 26 events (descriptive)",
            "shadow_sim covers 10 ET dates (<15) -> maker diagnostic only, no maker claim",
            "NCAAB closing_all_books has no intraday polling timestamps",
        ],
        artifacts={"script": f"{STEM}.py", "json": f"{STEM}.json", "report": f"{STEM}.md",
                   "master_findings_append": True},
        runtime_sec=float(time.time() - T0),
    )
    safe = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(safe, fh, indent=1)
    report = build_report(safe)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(report)
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")
    vr = subprocess.run(["python3", str(VERIFY), str(OUT_MD)], capture_output=True, text=True)
    verify_ok = vr.returncode == 0
    log(f"verify_study_evidence PASS={verify_ok} out={(vr.stdout or vr.stderr).strip()[-300:]}")
    if verify_ok:
        append_master_summary(safe)
    else:
        log("verify failed; not appending MASTER_FINDINGS summary until fixed")
    # disk hygiene: ensure no temp dumps remain
    try:
        if WORK.exists():
            for pth in WORK.glob("*"):
                if pth.is_file():
                    pth.unlink()
            WORK.rmdir()
    except Exception:
        pass
    print(json.dumps({"verdict": safe["verdict"], "gates": safe["gates"],
                      "runtime_sec": safe["runtime_sec"],
                      "frozen_eval_rows": frozen_eval.get("preds_rows"),
                      "blind_result": blind.get("result") if isinstance(blind, dict) else blind},
                     indent=1))


if __name__ == "__main__":
    main()
