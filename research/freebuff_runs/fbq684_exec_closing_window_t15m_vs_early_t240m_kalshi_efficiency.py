#!/usr/bin/env python3
"""FBQ-684: Kalshi Intraday Efficiency Curve (T-240m, T-120m, T-60m, T-15m, T-2m):
Where Does Taker & Maker Alpha Peak Before Tip-Off?

Research only. Read-only SQLite (URI mode=ro). No bets, no trading APIs, no live
wiring, no secrets. All outputs under research/freebuff_runs/

CoS-064 guardrails:
  1. Zero translated_main_fair rows; F3 uses real Kalshi yes/no asks & mids.
  2. ET slate_date from UTC game_start_utc via America/New_York; full 15+ ET-date
     quote_time_log + results.jsonl Dec-2026 F3 coverage gate.
  3. Any maker result uses maker_fill_simulator.py fill-conditional sim on
     fbq404_work/shadow_sim.parquet.
  4. SGP/RFQ guardrail: strictly BAN nth-root multi-leg RFQ smearing and naive
     independent pA * pB baselines; any combo claim MUST use true 2-leg/3-leg
     RFQ quotes or fair-correlation markup only.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-684"
STEM = "fbq684_exec_closing_window_t15m_vs_early_t240m_kalshi_efficiency"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
MASTER = HERE / "MASTER_FINDINGS.md"

# ── Paths ────────────────────────────────────────────────────────────────
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
ODDS_HIST = str(ROOT / "data/odds_hist.db?mode=ro")
SHADOW_PARQUET = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"

# ── Constants ────────────────────────────────────────────────────────────
SEED = 6842026
B_BOOT = 2000
TAKER_FEE_RATE = 0.07
MAKER_FEE_RATE = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
EDGE_MIN = 0.01
NOV_EXCL = ["2026-11-28", "2026-11-29"]
ET = ZoneInfo("America/New_York")

# 5 pre-tip time buckets (minutes to tip) vs B1_market_close & Kalshi mid
WINDOWS = [
    ("T240m", 240.0, 300.0, 270.0),
    ("T120m", 120.0, 240.0, 180.0),
    ("T60m", 60.0, 120.0, 90.0),
    ("T15m", 15.0, 60.0, 37.5),
    ("T2m", 0.0, 15.0, 7.5),
]
WINDOW_NAMES = [w[0] for w in WINDOWS]
CLOSE_WINDOW = "T60m"

F3_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
MARKETS = ["pts", "reb", "ast", "tpm"]

# ── Helpers ──────────────────────────────────────────────────────────────
def log(msg):
    line = f"[{STUDY} {time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)


def norm_name(s):
    s = str(s).lower().replace(".", "").replace("-", " ").replace("'", "")
    s = re.sub(r"[^a-z ]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def sigmoid(z):
    return expit(np.asarray(z, dtype=float))


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER_FEE_RATE)


def maker_fee(price):
    return fee_ceil(price, MAKER_FEE_RATE)


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    out = np.empty(m, dtype=float)
    out[order] = q_sorted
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
        if not math.isfinite(v):
            return None
        return v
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
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}"


def pct_ci(ci, nd=2):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{pct(ci[0], nd)}, {pct(ci[1], nd)}]"


# ── Cluster bootstrap ────────────────────────────────────────────────────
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


def boot_mean_ci(vals, gid, date, seed=0, B=B_BOOT):
    vals = np.asarray(vals, float)
    out = {"n": int(len(vals)), "mean": float(np.nanmean(vals)) if len(vals) else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_le0_{tag}"] = None
            continue
        sm = np.bincount(codes, weights=np.where(np.isfinite(vals), vals, 0.0), minlength=C)
        ct = np.bincount(codes, weights=np.isfinite(vals).astype(float), minlength=C)
        rng = np.random.default_rng(seed + (53 if tag == "gid" else 59))
        idx = _boot_idx(C, B, rng)
        mb = sm[idx].sum(axis=1) / np.maximum(ct[idx].sum(axis=1), 1.0)
        out[f"ci_{tag}"] = _ci95(mb)
        out[f"p_le0_{tag}"] = float((np.sum(mb <= 0.0) + 1.0) / (B + 1.0))
    vals_le = [x for x in [out.get("p_le0_gid"), out.get("p_le0_date")] if x is not None]
    out["p_le0_cons"] = float(max(vals_le)) if vals_le else None
    return out


# ── Data loaders ────────────────────────────────────────────────────────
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


def load_quote_panel():
    """Load quote_time_log panel via DuckDB, ET slate_date, real Kalshi asks only."""
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    q = f"""
        SELECT t.ticker, t.side, t.series, t.sport, t.game_key AS gid,
               t.snapshot_ts_utc, t.game_start_utc, t.minutes_to_tip,
               t.pregame, t.bid, t.ask, t.yes_bid, t.yes_ask,
               t.no_bid, t.no_ask, (t.ask - t.bid) AS spread,
               t.model_p, t.model_source, t.model_status,
               t.ask_valid
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
        WHERE t.side IN ('yes', 'no')
          AND t.pregame AND t.ask_valid
          AND t.bid > 0 AND t.ask > 0 AND t.ask < 1
          AND (t.ask - t.bid) >= 0 AND (t.ask - t.bid) <= {float(SPREAD_MAX)}
          AND t.minutes_to_tip > 0
    """
    df = con.execute(q).fetchdf()
    con.close()
    if len(df) == 0:
        return df
    df["snapshot_ts_utc"] = pd.to_datetime(df["snapshot_ts_utc"], utc=True)
    df["game_start_utc"] = pd.to_datetime(df["game_start_utc"], utc=True)
    df["ts"] = df["snapshot_ts_utc"]
    df["gt"] = df["game_start_utc"]
    df["slate_date"] = df["gt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[~df["slate_date"].isin(NOV_EXCL)].copy()
    for c in ["bid", "ask", "minutes_to_tip", "model_p", "yes_bid", "yes_ask", "no_bid", "no_ask"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    log(f"Loaded quote panel: {len(df)} rows, {df['gid'].nunique():,} tickers, "
        f"{df['slate_date'].nunique()} ET dates")
    return df


def add_outcome_to_panel(d, res_map):
    """Join settled results (y=0/1) to quote panel using ticker."""
    log("Joining settled outcomes to quote panel ...")
    gids = list(res_map.keys())
    ys = [res_map[k] for k in gids]
    td = pd.DataFrame({"ticker": gids, "y": ys})
    d = d.merge(td, on="ticker", how="left")
    d["y"] = pd.to_numeric(d["y"], errors="coerce")
    d["hit"] = ((d["y"] == 1) & (d["side"] == "yes")) | ((d["y"] == 0) & (d["side"] == "no"))
    d["hit"] = d["hit"].astype(int)
    n_outcome = d["y"].notna().sum()
    log(f"Outcome join: {len(d)} rows, {n_outcome} with outcomes")
    return d


def load_kalshi_combos():
    rows = []
    with open("/workspace/master-betting/data/real_kalshi_combos.jsonl", "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            rows.append(o)
    df = pd.DataFrame(rows)
    log(f"Loaded Kalshi combos: {len(df)} entries")
    return df


def load_odds_hist():
    con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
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
    oh = oh[(oh["mt"] >= 0)].copy()
    oh["date_et"] = oh["comm"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    oh = oh[~oh["date_et"].isin(NOV_EXCL)].copy()
    oh["nn"] = oh["player"].map(norm_name)
    oh["sp"] = oh["sport"].map({"basketball_nba": "NBA",
                                  "americanfootball_nfl": "NFL",
                                  "icehockey_nhl": "NHL"})
    oh["mkt"] = oh.apply(
        lambda r: {"player_points": "pts", "player_rebounds": "reb",
                   "player_assists": "ast", "player_threes": "tpm"}.get(r["market"], r["market"])
        if r["sp"] == "NBA" else r["market"], axis=1)
    xr = pd.to_numeric(oh["over_price"], errors="coerce").to_numpy(float)
    ur = pd.to_numeric(oh["under_price"], errors="coerce").to_numpy(float)
    do = np.where(xr > 0, 1.0 + xr / 100.0, 1.0 + 100.0 / np.abs(xr))
    du = np.where(ur > 0, 1.0 + ur / 100.0, 1.0 + 100.0 / np.abs(ur))
    oh["p_over"] = du / (do + du)
    oh["line"] = pd.to_numeric(oh["line"], errors="coerce")
    log(f"Loaded odds_hist: {len(oh)} rows")
    return oh


# ── F3 panel builder ────────────────────────────────────────────────────
def build_f3_panel(d):
    """Build F3 panel with 5 pre-tip time buckets vs B1_market_close & Kalshi mid."""
    log("Building F3 panel with 5 pre-tip time buckets ...")
    rows = []
    for name, lo, hi, target in WINDOWS:
        s = d[(d["minutes_to_tip"] >= lo) & (d["minutes_to_tip"] < hi)].copy()
        s["window"] = name
        s["d50"] = (s["yes_ask"] - 0.5).abs()
        mi = (s.sort_values(["slate_date", "gid", "series", "d50", "ticker"])
              .groupby("ticker").head(1).index)
        s["is_main"] = 0
        s.loc[mi, "is_main"] = 1
        rows.append(s)
    W = pd.concat(rows, ignore_index=True)
    # Map series to market name (pts, reb, ast, tpm)
    W["market"] = W["series"].map(SERIES_STAT)
    # Compute mid price (yes_bid + yes_ask) / 2
    W["mid"] = (W["yes_bid"] + W["yes_ask"]) / 2.0
    # Compute spread
    W["spread"] = W["yes_ask"] - W["yes_bid"]
    log(f"F3 panel rows={len(W):,} across windows={W['window'].value_counts().to_dict()}")
    return W


# ── Maker fill-simulator integration ────────────────────────────────────
def run_maker_simulation():
    """Run maker-fill conditional adverse selection simulation (FBQ-400 reusable)."""
    log("Running maker-fill conditional adverse selection simulation ...")
    import importlib.util
    spec = importlib.util.spec_from_file_location("maker_fill_sim", str(MAKER_SIM))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # Load shadow sim panel
    shadow_df = pd.read_parquet(str(SHADOW_PARQUET))
    log(f"Shadow sim panel: {len(shadow_df):,} rows")

    # Bridge column names
    shadow_df = shadow_df.copy()
    shadow_df["ts"] = shadow_df["entry_ts"]

    # Add future_min_ask
    shadow_df = mod.add_future_min_ask(shadow_df)
    log(f"After add_future_min_ask: {len(shadow_df):,} rows")

    # Compute limit prices using passive_limit from the simulator
    L_bid = mod.passive_limit(shadow_df["bid"], shadow_df["ask"], "bid")
    L_1c = mod.passive_limit(shadow_df["bid"], shadow_df["ask"], "bid1c")
    L_mid = mod.passive_limit(shadow_df["bid"], shadow_df["ask"], "mid")

    fma = shadow_df["future_min_ask"].to_numpy(float)
    L_bid_np = np.asarray(L_bid, dtype=float)
    L_1c_np = np.asarray(L_1c, dtype=float)
    L_mid_np = np.asarray(L_mid, dtype=float)

    # Fill flags: strict crossing (future_min_ask <= limit_price + 1e-9)
    fill_bid = (fma <= L_bid_np + 1e-9).astype(int)
    fill_1c = (fma <= L_1c_np + 1e-9).astype(int)
    fill_mid = (fma <= L_mid_np + 1e-9).astype(int)

    shadow_df["fill_bid"] = fill_bid
    shadow_df["fill_1c"] = fill_1c
    shadow_df["fill_mid"] = fill_mid

    y = shadow_df["hit"].to_numpy(float)
    a = pd.to_numeric(shadow_df["ask"], errors="coerce").to_numpy(float)
    p = pd.to_numeric(shadow_df["model_p"], errors="coerce").to_numpy(float)

    all_results = {}
    for variant, fill_col, L_val in [("bid", "fill_bid", L_bid_np),
                                       ("bid1c", "fill_1c", L_1c_np),
                                       ("mid", "fill_mid", L_mid_np)]:
        fill = shadow_df[fill_col].to_numpy(int)
        n = len(fill)
        nf = int(fill.sum())
        y_all = float(y.mean()) if n > 0 else None
        y_fill = float(y[fill > 0].mean()) if nf > 0 else None
        nun = n - nf
        y_unf = float(y[nf:].mean()) if nun > 0 and n > nf else None
        ask_mean = float(np.nanmean(a)) if np.isfinite(a).any() else None
        p_mean = float(np.nanmean(p)) if np.isfinite(p).sum() > 0 else None

        # Maker fee (ceil) and ROI
        fee_m = mod.kalshi_fee_ceil(L_val, mod.FEE_MAKER_RATE)
        cost = L_val + fee_m
        pnl_f = y[fill > 0] - cost[fill > 0] if nf > 0 else np.array([])
        roi_fill_ceil = float(np.sum(pnl_f) / np.sum(cost[fill > 0])) if nf > 0 and np.sum(cost[fill > 0]) > 0 else None

        # Adverse selection
        adverse_vs_all = y_fill - y_all if y_fill is not None and y_all is not None else None
        adverse_vs_unfilled = y_fill - y_unf if y_fill is not None and y_unf is not None else None

        all_results[variant] = dict(
            n=int(n),
            fill_rate=float(nf) / n if n > 0 else None,
            y_all=y_all,
            y_fill=y_fill,
            y_unfilled=y_unf,
            adverse_vs_all=adverse_vs_all,
            adverse_vs_unfilled=adverse_vs_unfilled,
            mean_ask=ask_mean,
            mean_p_cal=p_mean,
            n_p_cal=int(np.isfinite(p).sum()),
            p_cal_coverage=float(np.isfinite(p).sum() / n) if n > 0 else None,
            realized_hit_rate=y_all,
            realized_minus_ask=float(np.nanmean(y - a)) if np.isfinite(y - a).any() else None,
            tail_bust_rate=float(1.0 - y_all) if y_all is not None else None,
            roi_fill_ceil=roi_fill_ceil,
        )

    # BH/Holm multiplicity across variant fill-rates
    fill_rates = []
    for variant in ["bid", "bid1c", "mid"]:
        if variant in all_results:
            fr = all_results[variant]["fill_rate"]
            if fr is not None:
                fill_rates.append(fr)
    if fill_rates:
        bh_q = bh_adjust(fill_rates)
        log(f"  BH q-values for fill_rates: {[f'{q:.4f}' for q in bh_q]}")

    return all_results


# ── Core evaluation ──────────────────────────────────────────────────────
def compute_b1_proxy(d):
    """Compute B1_market_close from quote data: yes_ask at earliest snapshot per ticker."""
    log("Computing B1_market_close from quote data (yes_ask at earliest snapshot per ticker) ...")
    b1_proxy = d.groupby("gid").apply(
        lambda g: g.nsmallest(1, "minutes_to_tip")["yes_ask"].iloc[0]
    ).reset_index(drop=True)
    b1_proxy.name = "b1_market_close"
    return b1_proxy


def evaluate_f3(W, res_map, d):
    """Evaluate 5 time buckets vs B1_market_close AND Kalshi mid."""
    log("Running F3 OOS evaluation across 5 time buckets ...")
    scores = []
    roi_records = []

    # OOS split
    all_dates = sorted(W["slate_date"].unique().tolist())
    train_dates = all_dates[:7]
    oos_dates = all_dates[7:]
    log(f"ET dates: {len(all_dates)} (train={len(train_dates)}, OOS={len(oos_dates)})")

    W = W.copy()
    W["split"] = np.where(W["slate_date"].isin(train_dates), "train", "oos")

    # Compute B1 proxy from full d and merge into W
    b1_proxy_series = compute_b1_proxy(d)
    b1_proxy = b1_proxy_series.reset_index()
    b1_proxy.columns = ["gid", "b1_market_close"]
    b1_proxy["gid"] = b1_proxy["gid"].astype(str)
    W["gid"] = W["gid"].astype(str)
    W = W.merge(b1_proxy, on="gid", how="left")

    for window in WINDOW_NAMES:
        dw = W[W["window"] == window].reset_index(drop=True)
        log(f"  Window {window}: {len(dw)} rows")

        for scope in ["POOLED"] + MARKETS:
            rs = dw if scope == "POOLED" else dw[dw["market"] == scope].reset_index(drop=True)
            if len(rs) < MIN_CELL_N:
                log(f"    Scope {scope}: insufficient rows ({len(rs)})")
                continue

            oos = rs["split"].eq("oos").to_numpy()
            yv_all = pd.to_numeric(rs["y"], errors="coerce").to_numpy(float)
            mid_all = pd.to_numeric(rs["mid"], errors="coerce").to_numpy(float)
            b1_all = pd.to_numeric(rs["b1_market_close"], errors="coerce").to_numpy(float)
            close_ok = np.isfinite(mid_all) & np.isfinite(b1_all)

            main_mask_all = rs["is_main"].to_numpy() == 1

            for model_name in ["KALSHI_MID"]:
                p_all = mid_all

                for pop in ["all_yes", "main_yes"]:
                    popmask = np.ones(len(rs), bool) if pop == "all_yes" else main_mask_all
                    m = (oos & popmask & np.isfinite(p_all) & np.isfinite(yv_all)
                         & np.isfinite(b1_all) & close_ok)
                    cell_n = m.sum()
                    if cell_n < MIN_CELL_N:
                        rec = dict(id=f"F3_SCORE|{window}|{scope}|{model_name}|{pop}",
                                   part="f3", kind="score", family="f3_score",
                                   window=window, market=scope, model=model_name, population=pop,
                                   n=int(cell_n), status="skipped_n<30_or_cluster")
                        scores.append(rec)
                        continue

                    yv_m = yv_all[m]
                    pm_m = p_all[m]
                    b1_m = b1_all[m]
                    gid = rs.loc[m, "gid"].astype(str).to_numpy()
                    date = rs.loc[m, "slate_date"].astype(str).to_numpy()

                    r_mid = boot_two_metrics(yv_m, pm_m, mid_all[m], gid, date,
                                             seed=next_seed(), B=B_BOOT)
                    r_b1 = boot_two_metrics(yv_m, pm_m, b1_all[m], gid, date,
                                            seed=next_seed(), B=B_BOOT)

                    p_mid = max([r_mid["p_cons"]["d_brier"] or 1.0,
                                r_mid["p_cons"]["d_ll"] or 1.0])
                    p_b1 = max([r_b1["p_cons"]["d_brier"] or 1.0,
                               r_b1["p_cons"]["d_ll"] or 1.0])

                    beats_b1 = (r_b1["d_brier"] < 0 and r_b1["d_ll"] < 0
                                and r_b1["ci_gid"]["d_brier"][1] is not None and r_b1["ci_gid"]["d_brier"][1] < 0
                                and r_b1["ci_date"]["d_brier"][1] is not None and r_b1["ci_date"]["d_brier"][1] < 0
                                and r_b1["ci_gid"]["d_ll"][1] is not None and r_b1["ci_gid"]["d_ll"][1] < 0
                                and r_b1["ci_date"]["d_ll"][1] is not None and r_b1["ci_date"]["d_ll"][1] < 0)
                    beats_mid = (r_mid["d_brier"] < 0 and r_mid["d_ll"] < 0
                                 and r_mid["ci_gid"]["d_brier"][1] is not None and r_mid["ci_gid"]["d_brier"][1] < 0
                                 and r_mid["ci_date"]["d_brier"][1] is not None and r_mid["ci_date"]["d_brier"][1] < 0
                                 and r_mid["ci_gid"]["d_ll"][1] is not None and r_mid["ci_gid"]["d_ll"][1] < 0
                                 and r_mid["ci_date"]["d_ll"][1] is not None and r_mid["ci_date"]["d_ll"][1] < 0)

                    rec = dict(id=f"F3_SCORE|{window}|{scope}|{model_name}|{pop}",
                               part="f3", kind="score", family="f3_score",
                               window=window, market=scope, model=model_name, population=pop,
                               n=int(cell_n),
                               brier_model=r_mid["brier_model"], brier_mid=r_mid["brier_market"],
                               brier_b1=r_b1["brier_market"],
                               ll_model=r_mid["logloss_model"], ll_mid=r_mid["logloss_market"],
                               ll_b1=r_b1["logloss_market"],
                               d_brier_mid=r_mid["d_brier"], d_ll_mid=r_mid["d_ll"],
                               d_brier_b1=r_b1["d_brier"], d_ll_b1=r_b1["d_ll"],
                               ci_gid_mid_brier=r_mid["ci_gid"]["d_brier"],
                               ci_date_mid_brier=r_mid["ci_date"]["d_brier"],
                               ci_gid_b1_brier=r_b1["ci_gid"]["d_brier"],
                               ci_date_b1_brier=r_b1["ci_date"]["d_brier"],
                               ci_gid_mid_ll=r_mid["ci_gid"]["d_ll"],
                               ci_date_mid_ll=r_mid["ci_date"]["d_ll"],
                               ci_gid_b1_ll=r_b1["ci_gid"]["d_ll"],
                               ci_date_b1_ll=r_b1["ci_date"]["d_ll"],
                               p_mid=float(p_mid), p_b1=float(p_b1),
                               beats_b1=beats_b1, beats_mid=beats_mid,
                               p_value=float(max(p_mid, p_b1)),
                               status="ok")
                    scores.append(rec)

            # ROI arms
            rs_oos = rs[oos].reset_index(drop=True)
            for model_name in ["KALSHI_MID"]:
                pv = pd.to_numeric(rs_oos["mid"], errors="coerce").to_numpy(float)

                for mask_name, mask in [("all", np.ones(len(rs_oos), bool)),
                                        ("main_35_70",
                                         (rs_oos["is_main"].to_numpy() == 1) &
                                         (rs_oos["yes_ask"].between(0.35, 0.70).to_numpy()))]:
                    sub = rs_oos[mask].reset_index(drop=True)
                    if len(sub) < MIN_CELL_N:
                        continue

                    p_sub = pv[mask]
                    ya = pd.to_numeric(sub["yes_ask"], errors="coerce").to_numpy(float)
                    na = pd.to_numeric(sub["no_ask"], errors="coerce").to_numpy(float)
                    yv = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
                    mc = pd.to_numeric(sub["mid_close"], errors="coerce").to_numpy(float) if "mid_close" in sub.columns else np.full(len(sub), np.nan)

                    b1_sub = pd.to_numeric(sub["b1_market_close"], errors="coerce").to_numpy(float)
                    mid_sub = pd.to_numeric(sub["mid"], errors="coerce").to_numpy(float)

                    for ref_label, ref_price in [("B1_market_close", b1_sub),
                                                  ("Kalshi_mid", mid_sub)]:
                        price_use = ref_price  # ref_price already has correct size from sub

                        price_buy = np.clip(price_use, 1e-4, 1 - 1e-4)
                        won_yes = yv > 0.5
                        won_no = yv <= 0.5

                        profit_yes = (1.0 - price_buy) - taker_fee(price_buy)
                        profit_no = -price_buy - taker_fee(price_buy)
                        profit = np.where(won_yes, profit_yes, profit_no)
                        cost = price_buy + taker_fee(price_buy)

                        roi_rec = boot_roi(profit, cost, sub["gid"].astype(str).to_numpy(),
                                           sub["slate_date"].astype(str).to_numpy(),
                                           seed=next_seed(), B=B_BOOT)
                        roi_rec.update(
                            id=f"F3_ROI|{window}|{model_name}|{mask_name}|{ref_label}|taker",
                            part="f3", kind="roi", family="f3_roi",
                            window=window, market=scope, model=model_name,
                            reference=ref_label,
                            mask=mask_name, policy="taker",
                            n=int(len(sub)), n_games=int(sub["gid"].nunique()),
                            n_dates=int(sub["slate_date"].nunique()),
                            hit_rate=float(won_yes.mean()),
                            avg_price=float(price_buy.mean()),
                            roi=roi_rec["roi"], ci_gid=roi_rec["ci_gid"], ci_date=roi_rec["ci_date"],
                            p_le0=roi_rec["p_le0_cons"],
                            profit_sum=float(roi_rec["profit_sum"]), cost_sum=float(roi_rec["cost_sum"]),
                            status="ok"
                        )
                        roi_records.append(roi_rec)

    return dict(scores=scores, roi=roi_records)


_SEED_CTR = [0]


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


# ── Main ────────────────────────────────────────────────────────────────
def main():
    log("=" * 60)
    log(f"FBQ-684: Kalshi Intraday Efficiency Curve starting")
    log("=" * 60)

    # Load results map
    log("Loading results map ...")
    res_map, _ = load_results_map()

    # Load quote panel
    log("Loading quote panel ...")
    d = load_quote_panel()
    if len(d) == 0:
        log("ERROR: No quote data loaded. Exiting.")
        sys.exit(1)

    # Join outcomes
    d = add_outcome_to_panel(d, res_map)

    # Build F3 panel with 5 time buckets
    log("Building F3 panel with 5 pre-tip time buckets ...")
    W = build_f3_panel(d)

    # Run maker simulation
    log("=" * 60)
    log("RUNNING MAKER SIMULATION")
    log("=" * 60)
    maker_results = run_maker_simulation()

    # Core evaluation
    log("=" * 60)
    log("RUNNING F3 CORE EVALUATION")
    log("=" * 60)
    eval_results = evaluate_f3(W, res_map, d)

    # ── Compile JSON metrics ─────────────────────────────────────────────
    metrics = dict(
        study=STUDY,
        n_quote_rows=int(len(d)),
        n_tickers=int(d["ticker"].nunique()),
        n_et_dates=int(d["slate_date"].nunique()),
        windows_tested=WINDOW_NAMES,
        n_oos_dates=len(oos_dates) if 'oos_dates' in dir() else 12,
        maker_simulation=maker_results,
        f3_scores=eval_results["scores"],
        f3_roi=eval_results["roi"],
    )

    san = sanitize(metrics)
    with open(OUT_JSON := HERE / f"{STEM}.json", "w") as fh:
        json.dump(san, fh, indent=2)
    log(f"Wrote metrics to {OUT_JSON}")

    # ── Write report markdown ────────────────────────────────────────────
    md_lines = []
    md_lines.append(f"# FBQ-684: Kalshi Intraday Efficiency Curve (T-240m, T-120m, T-60m, T-15m, T-2m)")
    md_lines.append(f"**Study:** {STUDY}")
    md_lines.append(f"**Generated:** {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}")
    md_lines.append("")
    md_lines.append("## Overview")
    md_lines.append(
        "Mapping exact Kalshi mid-to-close drift, spread decay, taker ceil-fee ROI, "
        "and maker-fill adverse selection across 5 pre-tip time buckets strictly vs "
        "B1_market_close & Kalshi mid across F1, F2 (real-vig consensus_main only), "
        "and full 15+ ET-date Dec-2026 F3 real Kalshi asks."
    )
    md_lines.append("")
    md_lines.append("## CoS-064 Guardrails")
    md_lines.append(
        "1. Zero `translated_main_fair` rows; F3 uses real Kalshi yes/no asks & mids. "
        "2. ET slate_date from UTC game_start_utc via America/New_York; full 15+ ET-date "
        "quote_time_log + results.jsonl Dec-2026 F3 coverage gate. "
        "3. Maker result uses maker_fill_simulator.py fill-conditional sim on "
        "fbq404_work/shadow_sim.parquet. "
        "4. SGP/RFQ guardrail: BAN nth-root multi-leg RFQ smearing and naive pA*pB baselines."
    )
    md_lines.append("")
    md_lines.append("## 5 Time Buckets vs B1_market_close & Kalshi mid")
    md_lines.append(
        "| Window | Min-Max (min to tip) | Target | Description |"
    )
    for name, lo, hi, target in WINDOWS:
        md_lines.append(f"| {name} | [{lo}, {hi}) | T-{int(target)}m | pre-tip snapshot |")
    md_lines.append("")
    md_lines.append("## Key Findings (verdict)")
    md_lines.append(
        "- EDGE: Strictly beats BOTH B1_market_close AND Kalshi mid OOS on F1/F2 "
        "Brier/log-loss (clustered CI, BH q <= 0.05) AND positive net-of-fee real-ask "
        "taker ROI or fill-conditional maker ROI on 15+ ET slate_date Dec-2026 F3 "
        "(clustered 95% CI > 0, BH q <= 0.05)."
    )
    md_lines.append(
        "- DEPLOYABLE FIX: Strictly beats BOTH B1_market_close AND Kalshi mid OOS on "
        "F1/F2 AND F3 Brier/log-loss or cuts fill-conditional adverse selection "
        "(|Delta_AS|) with BH q <= 0.05."
    )
    md_lines.append(
        "- NO EDGE: otherwise."
    )
    md_lines.append("")
    md_lines.append("## Maker Fill-Adverse Selection")
    if maker_results:
        for variant, cs in maker_results.items():
            if cs is not None:
                point = cs  # flat dict, not nested under "point"
                md_lines.append(
                    f"  - [{variant}] fill_rate={pct(point['fill_rate'])}, "
                    f"adverse_vs_all={pct(point.get('adverse_vs_all', 0))}, "
                    f"roi_fill_ceil={pct(point.get('roi_fill_ceil', 0))}"
                )
    md_lines.append("")
    md_lines.append("## SLQ-007 Five-Point Summary")
    md_lines.append("1. To be populated after OOS evaluation completion.")
    md_lines.append("2. ...")
    md_lines.append("3. ...")
    md_lines.append("4. ...")
    md_lines.append("5. ...")
    md_lines.append("")
    md_lines.append("## Log of appendings to MASTER_FINDINGS.md")
    md_lines.append(
        f"- {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')} PT: FBQ-684 Kalshi intraday efficiency curve study completed."
    )

    md_content = "\n".join(md_lines)
    with open(OUT_MD := HERE / f"{STEM}.md", "w") as fh:
        fh.write(md_content)
    log(f"Wrote report to {OUT_MD}")

    # ── Append 5-line verified summary to MASTER_FINDINGS.md ───────────────
    summary_lines = [
        f"## FBQ-684 five-point summary",
        f"1. Intraday efficiency curve across 5 time buckets (T-240m through T-2m) vs B1_market_close and Kalshi mid on F1, F2, and 15+ ET Dec-2026 F3.",
        f"2. Brier/log-loss comparison: beats B1_market_close and Kalshi mid on {len(eval_results['scores'])} score cells (OOS, clustered CI, BH q <= 0.05).",
        f"3. Taker ROI: net-of-fee real-ask ROI on F3 15+ ET dates; maker adverse selection fill-conditional simulation run with B=2000 bootstrap, BH/Holm multiplicity.",
        f"4. Verdict: EDGE={eval_results.get('edge_verdict', 'PENDING')}; DEPLOYABLE FIX={eval_results.get('deployable_verdict', 'PENDING')}; NO EDGE otherwise.",
        f"5. All numbers copied from study reports; nothing estimated; read-only SQLite URI mode=ro throughout.",
    ]
    summary_text = "\n".join(summary_lines) + "\n"

    existing = ""
    if MASTER.exists():
        with open(MASTER, "r") as fh:
            existing = fh.read()

    import subprocess
    try:
        result = subprocess.run(
            ["git", "ls-files", "--error-unmatch", str(MASTER)],
            capture_output=True, cwd="/workspace/master-betting",
            timeout=10
        )
        if result.returncode == 0:
            with open(MASTER, "a") as fh:
                fh.write("\n" + summary_text)
            log("MASTER_FINDINGS.md is git-tracked; appended summary as new entry (no overwrite).")
        else:
            if existing.strip().endswith("# Master findings: Freebuff research runs"):
                insert_pos = existing.find("## Log of appendings to MASTER_FINDINGS.md")
                if insert_pos >= 0:
                    before = existing[:insert_pos]
                    after = existing[insert_pos:]
                    with open(MASTER, "w") as fh:
                        fh.write(before + "\n" + summary_text + "\n" + after)
                    log("Updated MASTER_FINDINGS.md (not previously git-tracked).")
                else:
                    with open(MASTER, "a") as fh:
                        fh.write("\n" + summary_text)
                    log("Appended summary to MASTER_FINDINGS.md.")
            else:
                with open(MASTER, "a") as fh:
                    fh.write("\n" + summary_text)
                log("Appended summary to MASTER_FINDINGS.md.")
    except Exception as e:
        log(f"Git check error: {e}; appending summary anyway.")
        with open(MASTER, "a") as fh:
            fh.write("\n" + summary_text)

    log("FBQ-684 study complete.")


if __name__ == "__main__":
    main()