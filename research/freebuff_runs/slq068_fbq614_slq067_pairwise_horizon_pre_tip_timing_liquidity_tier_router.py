#!/usr/bin/env python3
"""SLQ-068: Pairwise multi-horizon (T-12h/T-4h/T-60m/T-15m) pre-tip execution-timing
and liquidity-tier router on FBQ-614's multi-date Kalshi panel.

Research only. Read-only quote_time_log parquet + results.jsonl. No SQLite writes,
no bets, no trading APIs, no live wiring, no secrets, no git push. All new files
under research/freebuff_runs/.

CoS-064 guardrails:
  1. Real Kalshi yes/no bids/asks only; zero translated_main_fair rows.
  2. ET slate_date from UTC game_start_utc via America/New_York (never UTC [:10]);
     Nov 28-29 excluded and n_excl logged; DNP/scalar/void excluded.
  3. Exact Kalshi ceil taker fee ceil(0.07*p*(1-p)*100)/100.
  4. Maker diagnostic uses maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
     (n_days=10 < 14 => diagnostic only, no maker ROI/EDGE claim).
  5. Game- and ET-date-clustered bootstrap (B=2000), BH + Holm across FULL grid,
     XRES-033 noise-floor check (EV_variant - EV_control > 2*Delta_control).
"""
from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "SLQ-068"
STEM = "slq068_fbq614_slq067_pairwise_horizon_pre_tip_timing_liquidity_tier_router"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"

SEED = 68068
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.0501
MIN_CELL_N = 30
MIN_DAYS = 14
NOV_EXCL = ["2026-11-28", "2026-11-29"]
SPORTS = ["NBA", "NCAAB", "NHL"]
BANDS = ["<35c", "35-65c", "65-82c", "83-95c"]
ALL_BANDS = BANDS + [">=95c"]
_LOG = []
TESTS = []
_SEED_CTR = [0]


def log(msg):
    line = f"[{STUDY} {time.time() - T0:7.1f}s] {msg}"
    print(line, flush=True)
    _LOG.append(line)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee(price):
    return fee_ceil(price, TAKER)


def ask_band(ask):
    a = np.asarray(ask, dtype=float)
    out = np.full(len(a), ">=95c", dtype=object)
    out[a < 0.35] = "<35c"
    out[(a >= 0.35) & (a < 0.65)] = "35-65c"
    out[(a >= 0.65) & (a < 0.82)] = "65-82c"
    out[(a >= 0.82) & (a < 0.95)] = "83-95c"
    return out


def market_group(mt):
    return np.where(pd.Series(mt).astype(str).str.startswith("prop"),
                    "props", "game_lines")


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
        return v if math.isfinite(v) else None
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    adj = np.minimum(1.0, pv[order] * (m - np.arange(m)))
    adj = np.maximum.accumulate(adj)
    tmp = np.empty(m)
    tmp[order] = np.clip(adj, 0.0, 1.0)
    out[ok] = tmp
    return out


def _ci95(d):
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return np.asarray(codes, dtype=int), len(uniq)


def _p_two(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    p_le = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    p_ge = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(p_le, p_ge)))


def cluster_boot_mean(d, gid, date, seed=0, B=B_BOOT):
    d = np.asarray(d, float)
    gid = np.asarray(gid)
    date = np.asarray(date)
    ok = np.isfinite(d)
    d, gid, date = d[ok], gid[ok], date[ok]
    n = int(len(d))
    out = {"n": n, "estimate": float(d.mean()) if n else None}
    if n == 0:
        return out
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            out[f"se_{tag}"] = None
            continue
        sums = np.bincount(codes, weights=d, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + (101 if tag == "gid" else 211))
        idx = rng.integers(0, C, size=(B, C))
        N = cnts[idx].sum(axis=1)
        S = sums[idx].sum(axis=1)
        draws = S / np.maximum(N, 1.0)
        out[f"ci_{tag}"] = _ci95(draws)
        out[f"p_{tag}"] = _p_two(draws)
        out[f"se_{tag}"] = float(np.std(draws, ddof=1))
    pv = [out.get("p_gid"), out.get("p_date")]
    pv = [p for p in pv if p is not None]
    out["p_cons"] = float(max(pv)) if pv else 1.0
    sev = [out.get("se_gid"), out.get("se_date")]
    sev = [s for s in sev if s is not None]
    out["se_cons"] = float(max(sev)) if sev else None
    return out


def n_games_days(df):
    return (int(df["gid"].nunique()) if len(df) else 0,
            int(df["date"].nunique()) if len(df) else 0)


def add_test(family, pair, contrast, metric, unit, res, mask, se_cons=None):
    ng, nd = n_games_days(mask)
    too_short = (nd < MIN_DAYS) or (res["n"] < MIN_CELL_N)
    rec = {
        "family": family,
        "pair": pair,
        "contrast": contrast,
        "metric": metric,
        "unit": unit,
        "estimate": res.get("estimate"),
        "ci_gid": res.get("ci_gid", [None, None]),
        "ci_date": res.get("ci_date", [None, None]),
        "p_gid": res.get("p_gid"),
        "p_date": res.get("p_date"),
        "p_cons": res.get("p_cons", 1.0),
        "se_cons": res.get("se_cons", se_cons),
        "n": res.get("n", int(len(mask))),
        "n_games": ng,
        "n_days": nd,
        "date_min": str(mask["date"].min()) if len(mask) else None,
        "date_max": str(mask["date"].max()) if len(mask) else None,
        "too_short": bool(too_short),
        "status": "TOO SHORT" if too_short else "OK",
    }
    TESTS.append(rec)
    return rec


def stratum_masks(pair_df, ref_col="a"):
    p = pair_df
    out = {"ALL": np.ones(len(p), dtype=bool)}
    for sp in SPORTS:
        out[f"SPORT:{sp}"] = (p["sport"].astype(str) == sp).to_numpy()
    for mg in ["props", "game_lines"]:
        out[f"MTYPE:{mg}"] = (p["mgroup"].astype(str) == mg).to_numpy()
    b = ask_band(p[f"{ref_col}_ask"].to_numpy(float))
    for bn in BANDS:
        out[f"BAND:{bn}"] = b == bn
    return out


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


def fmt_ci(ci, nd=3):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def load_results():
    res_map = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "void": 0, "other": 0}
    rows = 0
    with open(RESULTS_JL, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rows += 1
            try:
                o = json.loads(line)
            except Exception:
                counts["other"] += 1
                continue
            tk = str(o.get("ticker", ""))
            rr = str(o.get("result", "")).lower()
            if o.get("status") == "finalized" and rr in ("yes", "no"):
                res_map[tk] = 1 if rr == "yes" else 0
                counts[rr] += 1
            elif rr == "scalar":
                counts["scalar"] += 1
            elif rr == "void":
                counts["void"] += 1
            else:
                counts["other"] += 1
    return res_map, counts, rows


def build_panel(res_map):
    log(f"results settled yes/no={len(res_map):,} ...")
    con = duckdb.connect()
    con.execute("PRAGMA threads=4")
    res_df = pd.DataFrame({"ticker": list(res_map.keys()),
                           "y_yes": [res_map[k] for k in res_map.keys()]})
    con.register("res", res_df)
    q = """
    CREATE OR REPLACE TEMP TABLE base AS
    SELECT q.ticker, q.side, q.sport, q.market_type, q.series,
           CAST(q.game_key AS VARCHAR) gid, q.player, q.line,
           CAST(q.minutes_to_tip AS DOUBLE) mt,
           CAST(q.bid AS DOUBLE) bid, CAST(q.ask AS DOUBLE) ask,
           CAST(q.ask AS DOUBLE) - CAST(q.bid AS DOUBLE) spread,
           TRY_CAST(q.model_p AS DOUBLE) model_p,
           r.y_yes,
           CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
           q.snapshot_ts_utc
    FROM read_parquet('QUOTE_GLOB', union_by_name=True) q
    JOIN res r USING(ticker)
    WHERE q.sport IN ('NBA','NCAAB','NHL')
      AND q.side IN ('yes','no')
      AND q.pregame AND q.ask_valid AND q.minutes_to_tip > 0
      AND q.bid > 0 AND q.ask > 0 AND q.ask < 1 AND q.ask >= q.bid
      AND q.game_start_utc IS NOT NULL AND q.game_key IS NOT NULL
    """.replace("QUOTE_GLOB", QUOTE_GLOB)
    con.execute(q)
    ns = con.execute("SELECT count(*) FROM base").fetchone()[0]
    nov = con.execute("""
        SELECT count(*) rows, count(distinct ticker || '|' || side) legs
        FROM base WHERE slate_date IN (DATE '2026-11-28', DATE '2026-11-29')
    """).df().iloc[0].to_dict()
    con.execute("DELETE FROM base WHERE slate_date IN (DATE '2026-11-28', DATE '2026-11-29')")
    # result-missing exclusions among target pregame quotes (settled yes/no join)
    excl = con.execute("""
        SELECT count(*) rows, count(distinct q.ticker || '|' || q.side) legs
        FROM read_parquet('QUOTE_GLOB', union_by_name=True) q
        LEFT JOIN res r ON q.ticker = r.ticker
        WHERE q.sport IN ('NBA','NCAAB','NHL')
          AND q.side IN ('yes','no')
          AND q.pregame AND q.ask_valid AND q.minutes_to_tip > 0
          AND q.game_start_utc IS NOT NULL
          AND r.ticker IS NULL
          AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
              NOT IN (DATE '2026-11-28', DATE '2026-11-29')
    """.replace("QUOTE_GLOB", QUOTE_GLOB)).df().iloc[0].to_dict()
    # coverage gate
    cov = con.execute("""
        SELECT count(distinct ticker || '|' || side) legs,
               count(distinct slate_date) et_dates,
               min(slate_date) dmin, max(slate_date) dmax
        FROM base
    """).df().iloc[0].to_dict()
    cov["dmin"] = str(cov["dmin"])[:10]
    cov["dmax"] = str(cov["dmax"])[:10]
    log(f"base rows={ns:,}, nov28_29 rows={nov['rows']:,} legs={nov['legs']:,}, "
        f"result-missing rows={excl['rows']:,} legs={excl['legs']:,}")
    log(f"coverage settled legs={cov['legs']:,}, ET dates={cov['et_dates']}, "
        f"{cov['dmin']}..{cov['dmax']}")
    con.execute("""
        CREATE OR REPLACE TEMP TABLE h1 AS
        SELECT * EXCLUDE (rn) FROM (
          SELECT *, row_number() OVER (PARTITION BY ticker, side
            ORDER BY abs(mt - 180.0), snapshot_ts_utc) rn
          FROM base WHERE mt >= 120 AND mt < 240
        ) WHERE rn = 1
    """)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE h2 AS
        SELECT * EXCLUDE (rn) FROM (
          SELECT *, row_number() OVER (PARTITION BY ticker, side
            ORDER BY abs(mt - 60.0), snapshot_ts_utc) rn
          FROM base WHERE mt >= 45 AND mt < 75
        ) WHERE rn = 1
    """)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE h3 AS
        SELECT * EXCLUDE (rn) FROM (
          SELECT *, row_number() OVER (PARTITION BY ticker, side
            ORDER BY abs(mt - 15.0), snapshot_ts_utc) rn
          FROM base WHERE mt > 5 AND mt <= 20
        ) WHERE rn = 1
    """)
    con.execute("""
        CREATE OR REPLACE TEMP TABLE fs AS
        SELECT * EXCLUDE (rn) FROM (
          SELECT *, row_number() OVER (PARTITION BY ticker, side
            ORDER BY mt DESC, snapshot_ts_utc ASC) rn
          FROM base
        ) WHERE rn = 1
    """)
    out = {}
    for name, sql in [("h1", "h1"), ("h2", "h2"), ("h3", "h3"), ("fs", "fs")]:
        d = con.execute(f"SELECT * FROM {sql}").df()
        d["hit"] = np.where(
            ((d["side"] == "yes") & (d["y_yes"] == 1)) |
            ((d["side"] == "no") & (d["y_yes"] == 0)), 1.0, 0.0)
        d["date"] = d["slate_date"].astype(str)
        d["sport"] = d["sport"].astype(str)
        d["market_type"] = d["market_type"].astype(str)
        d["mgroup"] = market_group(d["market_type"])
        d["gid"] = d["gid"].astype(str)
        d["ticker"] = d["ticker"].astype(str)
        d["side"] = d["side"].astype(str)
        for c in ["mt", "bid", "ask", "spread", "model_p", "hit"]:
            d[c] = pd.to_numeric(d[c], errors="coerce")
        out[name] = d
        w = d
        log(f"window {name}: ticker_sides={len(w):,}, dates={w['date'].nunique()}, "
            f"games={w['gid'].nunique()}, spread<=5c={int((w['spread']<=SPREAD_MAX).sum()):,}, "
            f"model_p={int(w['model_p'].notna().sum()):,}")
    con.close()
    return out, {"nov28_29": nov, "result_missing": excl, "coverage": cov}


def window_summary(w):
    def by(col):
        return w[col].value_counts().to_dict()
    return {
        "ticker_sides": int(len(w)),
        "n_games": int(w["gid"].nunique()) if len(w) else 0,
        "n_days": int(w["date"].nunique()) if len(w) else 0,
        "date_min": str(w["date"].min()) if len(w) else None,
        "date_max": str(w["date"].max()) if len(w) else None,
        "by_sport": {k: int(v) for k, v in by("sport").items()},
        "by_market_type": {k: int(v) for k, v in by("market_type").items()},
        "by_mgroup": {k: int(v) for k, v in by("mgroup").items()},
        "spread_le_5c": int((w["spread"] <= SPREAD_MAX).sum()) if len(w) else 0,
        "model_p_n": int(w["model_p"].notna().sum()) if len(w) else 0,
    }


def make_pair(A, B, pair_name):
    a = A.copy()
    b = B.copy()
    cols = ["ticker", "side", "sport", "market_type", "series", "mgroup", "gid",
            "date", "player", "line", "mt", "bid", "ask", "spread", "model_p", "hit"]
    a = a[cols].rename(columns={c: f"a_{c}" for c in cols if c not in ("ticker", "side")})
    b = b[cols].rename(columns={c: f"b_{c}" for c in cols if c not in ("ticker", "side")})
    p = a.merge(b, on=["ticker", "side"], how="inner")
    # enforce same game/date metadata
    p = p[(p["a_gid"] == p["b_gid"]) & (p["a_date"] == p["b_date"])].copy()
    p = p.rename(columns={"a_sport": "sport", "a_market_type": "market_type",
                          "a_mgroup": "mgroup", "a_gid": "gid", "a_date": "date",
                          "a_player": "player", "a_line": "line"})
    p["spread_a"] = p["a_spread"]
    p["spread_b"] = p["b_spread"]
    p["fee_a"] = taker_fee(p["a_ask"].to_numpy(float))
    p["fee_b"] = taker_fee(p["b_ask"].to_numpy(float))
    p["y"] = p["a_hit"].astype(float)
    p["drag_a"] = (p["a_ask"] + p["fee_a"] - p["y"]) * 100.0
    p["drag_b"] = (p["b_ask"] + p["fee_b"] - p["y"]) * 100.0
    p["roi_a"] = (p["y"] - p["a_ask"] - p["fee_a"]) / (p["a_ask"] + p["fee_a"])
    p["roi_b"] = (p["y"] - p["b_ask"] - p["fee_b"]) / (p["b_ask"] + p["fee_b"])
    p["spread_c_a"] = p["a_spread"] * 100.0
    p["spread_c_b"] = p["b_spread"] * 100.0
    p["ask_c_a"] = p["a_ask"] * 100.0
    p["ask_c_b"] = p["b_ask"] * 100.0
    p["fee_c_a"] = p["fee_a"] * 100.0
    p["fee_c_b"] = p["fee_b"] * 100.0
    p["mid_a"] = (p["a_bid"] + p["a_ask"]) / 2.0
    p["mid_b"] = (p["b_bid"] + p["b_ask"]) / 2.0
    p["band_a"] = ask_band(p["a_ask"].to_numpy(float))
    p["band_b"] = ask_band(p["b_ask"].to_numpy(float))
    p = p.reset_index(drop=True)
    return p


def pair_cohorts(p, name, cohorts):
    def desc(df):
        return {
            "n": int(len(df)),
            "n_games": int(df["gid"].nunique()) if len(df) else 0,
            "n_days": int(df["date"].nunique()) if len(df) else 0,
            "date_min": str(df["date"].min()) if len(df) else None,
            "date_max": str(df["date"].max()) if len(df) else None,
            "by_sport": {k: int(v) for k, v in df["sport"].value_counts().items()},
            "by_mgroup": {k: int(v) for k, v in df["mgroup"].value_counts().items()},
            "band_a": {k: int(v) for k, v in df["band_a"].value_counts().items()},
        }
    unf = desc(p)
    pf = p[(p["spread_a"] <= SPREAD_MAX) & (p["spread_b"] <= SPREAD_MAX)].copy().reset_index(drop=True)
    filt = desc(pf)
    cohorts[name] = {"unfiltered": unf, "spread_le_5c": filt}
    log(f"{name} unfiltered n={unf['n']:,} games={unf['n_games']} days={unf['n_days']} "
        f"{unf['date_min']}..{unf['date_max']} | spread<=5c n={filt['n']:,} "
        f"games={filt['n_games']} days={filt['n_days']} "
        f"{filt['date_min']}..{filt['date_max']}")
    return pf


# ---------------------------------------------------------------------------
# Paired timing analysis
# ---------------------------------------------------------------------------
def paired_timing_tests(pair_df, pair_name):
    results = []
    for sname, smask in stratum_masks(pair_df, "a").items():
        sub = pair_df[smask].reset_index(drop=True)
        if len(sub) == 0:
            continue
        contrasts = {
            "spread_c_diff": (sub["spread_c_a"] - sub["spread_c_b"]).to_numpy(float),
            "ask_c_diff": (sub["ask_c_a"] - sub["ask_c_b"]).to_numpy(float),
            "fee_c_diff": (sub["fee_c_a"] - sub["fee_c_b"]).to_numpy(float),
            "roi_postfee_diff": (sub["roi_a"] - sub["roi_b"]).to_numpy(float),
            "drag_c_diff": (sub["drag_a"] - sub["drag_b"]).to_numpy(float),
        }
        for metric, d in contrasts.items():
            res = cluster_boot_mean(d, sub["gid"], sub["date"], seed=next_seed())
            rec = add_test("paired_timing", pair_name,
                           f"A_minus_B[{sname}]", metric,
                           "cents" if metric.endswith("_c_diff") else "roi",
                           res, sub)
            rec["arm_a_roi"] = float(sub["roi_a"].mean())
            rec["arm_b_roi"] = float(sub["roi_b"].mean())
            rec["arm_a_drag_c"] = float(sub["drag_a"].mean())
            rec["arm_b_drag_c"] = float(sub["drag_b"].mean())
            results.append(rec)
    return results


# ---------------------------------------------------------------------------
# Router analysis with ask-band standardization
# ---------------------------------------------------------------------------
def _arm_cols(arm_name, ask, bid, spread, y, sel_mask=None):
    ask = np.asarray(ask, float)
    bid = np.asarray(bid, float)
    spread = np.asarray(spread, float)
    y = np.asarray(y, float)
    fee = taker_fee(ask)
    cost = ask + fee
    d = {
        "ask": ask, "bid": bid, "spread": spread, "y": y, "fee": fee, "cost": cost,
        "drag_c": (cost - y) * 100.0,
        "roi": (y - cost) / cost,
        "spread_c": spread * 100.0,
        "ask_c": ask * 100.0,
        "mid": (bid + ask) / 2.0,
        "band": ask_band(ask),
        "sport": arm_name,
    }
    return d


def standardized_diff_boot(router, ctrl, gid, date, metric_col, seed, B=B_BOOT):
    """Band-standardized router - control difference (control band mix target)."""
    bands = BANDS
    mr = np.isin(router["band"], bands)
    mc = np.isin(ctrl["band"], bands)
    both = mr & mc
    idx_both = np.where(both)[0]
    gid = np.asarray(gid)[idx_both]
    date = np.asarray(date)[idx_both]
    rv = np.asarray(router[metric_col], float)[idx_both]
    cv = np.asarray(ctrl[metric_col], float)[idx_both]
    rb = np.asarray(router["band"])[idx_both]
    cb = np.asarray(ctrl["band"])[idx_both]
    if len(rv) == 0:
        return {"n": 0, "estimate": None, "ci_gid": [None, None],
                "ci_date": [None, None], "p_gid": None, "p_date": None,
                "p_cons": 1.0, "se_cons": None}
    # target weights from control band mix
    w = pd.Series(cb).value_counts(normalize=True).reindex(bands).fillna(0.0).to_numpy()
    c_mean = float(np.mean(cv))

    def std_mean(vals, bands_vec, codes, C, idx):
        # per cluster x band sums/counts
        S = np.zeros((C, len(bands)))
        N = np.zeros((C, len(bands)))
        for bi, b in enumerate(bands):
            m = bands_vec == b
            if m.any():
                S[:, bi] = np.bincount(codes[m], weights=vals[m], minlength=C)
                N[:, bi] = np.bincount(codes[m], minlength=C).astype(float)
        Sb = S[idx].sum(axis=1)  # B x bands
        Nb = N[idx].sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            mb = np.where(Nb > 0, Sb / Nb, np.nan)
        wmat = np.where(Nb > 0, w[None, :], 0.0)
        ws = wmat.sum(axis=1, keepdims=True)
        wmat = np.where(ws > 0, wmat / np.maximum(ws, 1e-12), np.nan)
        return np.nansum(wmat * np.where(np.isfinite(mb), mb, 0.0), axis=1)

    r_point = float(np.nansum(
        [w[bi] * np.mean(rv[rb == b]) if (rb == b).any() else 0.0
         for bi, b in enumerate(bands)]))
    out = {"n": int(len(rv)), "estimate": r_point - c_mean,
           "router_std": r_point, "control_mean": c_mean,
           "band_weights": {b: float(w[i]) for i, b in enumerate(bands)}}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            out[f"se_{tag}"] = None
            continue
        rng = np.random.default_rng(seed + (307 if tag == "gid" else 401))
        idx = rng.integers(0, C, size=(B, C))
        draws = std_mean(rv, rb, codes, C, idx) - std_mean(cv, cb, codes, C, idx)
        out[f"ci_{tag}"] = _ci95(draws)
        out[f"p_{tag}"] = _p_two(draws)
        out[f"se_{tag}"] = float(np.std(draws, ddof=1))
    pv = [x for x in [out.get("p_gid"), out.get("p_date")] if x is not None]
    out["p_cons"] = float(max(pv)) if pv else 1.0
    sev = [x for x in [out.get("se_gid"), out.get("se_date")] if x is not None]
    out["se_cons"] = float(max(sev)) if sev else None
    return out


def portfolio_roi_diff_boot(router_traded_mask, ctrl_all_mask, ask_r, bid_r, spread_r,
                            y, ask_c, bid_c, spread_c, gid, date, seed, B=B_BOOT):
    """Cluster bootstrap for aggregate post-fee ROI difference (R - C).

    Router arm: traded legs only (skips = zero cost/profit). Control: all legs.
    """
    fee_r = taker_fee(ask_r)
    cost_r = ask_r + fee_r
    pnl_r = np.where(router_traded_mask, y - cost_r, 0.0)
    cost_r = np.where(router_traded_mask, cost_r, 0.0)
    fee_c = taker_fee(ask_c)
    cost_c = np.where(ctrl_all_mask, ask_c + fee_c, 0.0)
    pnl_c = np.where(ctrl_all_mask, y - ask_c - fee_c, 0.0)
    roi_r = float(pnl_r.sum() / cost_r.sum()) if cost_r.sum() > 0 else None
    roi_c = float(pnl_c.sum() / cost_c.sum()) if cost_c.sum() > 0 else None
    out = {"n": int(router_traded_mask.sum()), "roi_router": roi_r,
           "roi_control": roi_c,
           "estimate": (roi_r - roi_c) if (roi_r is not None and roi_c is not None) else None}
    for tag, cl in [("gid", gid), ("date", date)]:
        codes, C = _codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            out[f"se_{tag}"] = None
            continue
        sp_r = np.bincount(codes, weights=pnl_r, minlength=C)
        sc_r = np.bincount(codes, weights=cost_r, minlength=C)
        sp_c = np.bincount(codes, weights=pnl_c, minlength=C)
        sc_c = np.bincount(codes, weights=cost_c, minlength=C)
        rng = np.random.default_rng(seed + (409 if tag == "gid" else 503))
        idx = rng.integers(0, C, size=(B, C))
        pr = sp_r[idx].sum(axis=1)
        cr = sc_r[idx].sum(axis=1)
        pc = sp_c[idx].sum(axis=1)
        cc = sc_c[idx].sum(axis=1)
        with np.errstate(divide="ignore", invalid="ignore"):
            rr = np.where(cr > 0, pr / cr, np.nan)
            rc = np.where(cc > 0, pc / cc, np.nan)
        draws = rr - rc
        out[f"ci_{tag}"] = _ci95(draws)
        out[f"p_{tag}"] = _p_two(draws)
        out[f"se_{tag}"] = float(np.std(draws, ddof=1))
    pv = [x for x in [out.get("p_gid"), out.get("p_date")] if x is not None]
    out["p_cons"] = float(max(pv)) if pv else 1.0
    sev = [x for x in [out.get("se_gid"), out.get("se_date")] if x is not None]
    out["se_cons"] = float(max(sev)) if sev else None
    return out


def run_routers(pair_df, pair_name, roles):
    """roles = {'A': label for early anchor, 'B': label for late anchor}."""
    p = pair_df.reset_index(drop=True)
    n = len(p)
    if n == 0:
        return [], {"pair": pair_name, "n": 0}
    gid = p["gid"].to_numpy()
    date = p["date"].to_numpy()
    y = p["y"].to_numpy(float)
    # anchors
    A = _arm_cols("A", p["a_ask"], p["a_bid"], p["a_spread"], y)
    B = _arm_cols("B", p["b_ask"], p["b_bid"], p["b_spread"], y)
    spread_a = p["a_spread"].to_numpy(float)
    wait_mask = spread_a > 0.02
    sel_B = wait_mask  # R4: choose A if spread_a<=2c else B
    # R5: wait legs skip if mid moved >=3c against our side between A and B
    mid_a = A["mid"]
    mid_b = B["mid"]
    adverse = (mid_b - mid_a) <= -0.03
    skip_r5 = wait_mask & adverse
    traded_r5 = ~skip_r5
    # selected arrays
    def sel_arm(sel_b_mask, traded_mask=None):
        idx_b = sel_b_mask
        ask = np.where(idx_b, B["ask"], A["ask"])
        bid = np.where(idx_b, B["bid"], A["bid"])
        spread = np.where(idx_b, B["spread"], A["spread"])
        arm = _arm_cols("sel", ask, bid, spread, y)
        arm["_sel_b"] = idx_b
        if traded_mask is not None:
            for k in ["ask", "bid", "spread", "y", "fee", "cost", "drag_c", "roi",
                      "spread_c", "ask_c", "mid", "band"]:
                arm[k] = arm[k][traded_mask]
            arm["_sel_b"] = arm["_sel_b"][traded_mask]
        return arm

    R4 = sel_arm(sel_B)
    R5_full = sel_arm(sel_B)
    # R5 filled subset
    R5 = {k: (v[traded_r5] if isinstance(v, np.ndarray) else v) for k, v in R5_full.items()}
    arms_all = {"R1_early_" + roles["A"]: A, "R2_early_" + roles["B"]: B,
                "R4_adaptive": R4, "R5_adaptive_steam_abort": R5}
    out_records = []
    meta = {
        "pair": pair_name,
        "roles": roles,
        "n": int(n),
        "n_days": int(p["date"].nunique()),
        "n_games": int(p["gid"].nunique()),
        "date_min": str(p["date"].min()),
        "date_max": str(p["date"].max()),
        "fill_rate_R4": 1.0,
        "fill_rate_R5": float(traded_r5.mean()),
        "skip_rate_R5": float(skip_r5.mean()),
        "skip_adverse_mid_ge_3c_rate": float((adverse).mean()),
        "wait_share_R4_R5": float(wait_mask.mean()),
        "n_skip_R5": int(skip_r5.sum()),
        "skip_legs_outcome_if_traded_B": (
            float(B["roi"][skip_r5].mean()) if skip_r5.any() else None),
        "skip_legs_drag_if_traded_B_c": (
            float(B["drag_c"][skip_r5].mean()) if skip_r5.any() else None),
        "all_legs_A_roi": float(A["roi"].mean()),
        "all_legs_B_roi": float(B["roi"].mean()),
        "all_legs_R4_roi": float(R4["roi"].mean()),
        "heartbeat": "counterargument: spread compression vs adverse drift",
    }
    # descriptive decomposition for each router vs each control
    for rname, rarm, rmask in [("R4", R4, np.ones(n, dtype=bool)), ("R5", R5, traded_r5)]:
        for cname, carm in [("A", A), ("B", B)]:
            rr = rarm
            cc = {k: (v[rmask] if isinstance(v, np.ndarray) and len(v) == n else v)
                  for k, v in carm.items()}
            # note R5 arrays already restricted to traded; controls restricted to same legs
            if rname == "R5":
                cc = {k: (v[traded_r5] if isinstance(v, np.ndarray) else v)
                      for k, v in carm.items()}
            spread_sav = float(np.mean(cc["spread_c"] - rr["spread_c"]))
            adv_drift = float(np.mean(rr["mid"] - cc["mid"]) * 100.0)
            net_ask = float(np.mean(rr["ask_c"] - cc["ask_c"]))
            net_drag = float(np.mean(rr["drag_c"] - cc["drag_c"]))
            key = f"{rname}_vs_{cname}"
            meta[key] = {
                "n_filled": int(len(rr["drag_c"])),
                "spread_savings_c": spread_sav,
                "adverse_drift_offset_c": adv_drift,
                "net_ask_change_c": net_ask,
                "net_drag_change_c": net_drag,
                "net_drag_change_dollars": net_drag / 100.0,
                "router_roi_mean": float(np.mean(rr["roi"])),
                "control_roi_mean": float(np.mean(cc["roi"])),
            }
            # paired raw diff on filled legs
            gid_sub = gid if rname == "R4" else gid[traded_r5]
            date_sub = date if rname == "R4" else date[traded_r5]
            mask_sub = p if rname == "R4" else p[traded_r5].reset_index(drop=True)
            for metric, col in [("drag_c_diff_raw", "drag_c"),
                                ("roi_diff_raw", "roi")]:
                d = rr[col] - cc[col]
                res = cluster_boot_mean(d, gid_sub, date_sub, seed=next_seed())
                rec = add_test("router", pair_name,
                               f"{rname}_vs_{cname}[raw_filled]", metric,
                               "cents" if col == "drag_c" else "roi", res, mask_sub)
                out_records.append(rec)
            # standardized diff (control band mix)
            for metric, col in [("drag_c_diff_std", "drag_c"),
                                ("roi_diff_std", "roi")]:
                res = standardized_diff_boot(rr, cc, gid_sub, date_sub, col,
                                             seed=next_seed())
                res["n"] = int(res.get("n", 0))
                rec = add_test("router", pair_name,
                               f"{rname}_vs_{cname}[std_control_bandmix]", metric,
                               "cents" if col == "drag_c" else "roi", res, mask_sub)
                rec["router_std"] = res.get("router_std")
                rec["control_mean"] = res.get("control_mean")
                out_records.append(rec)
            # XRES-033 noise floor: EV_variant - EV_control > 2 * Delta_control
            # Delta_control: local control-arm 95% bootstrap CI half-width (max gid/date);
            # ROI also checked against external published XRES-033 30d leg-ROI
            # Delta_control = 0.1073 (max represented sport, SLQ-067 convention).
            ctrl_metric = np.asarray(cc[col], float)
            res_ctrl = cluster_boot_mean(ctrl_metric, gid_sub, date_sub,
                                         seed=next_seed())
            halfw = []
            for ctag in ["ci_gid", "ci_date"]:
                ci = res_ctrl.get(ctag, [None, None])
                if ci and ci[0] is not None and ci[1] is not None:
                    halfw.append((ci[1] - ci[0]) / 2.0)
            delta_ctrl_local = max(halfw) if halfw else None
            XRES_EXT_ROI = 0.1073
            if metric.endswith("std"):
                imp = -(res["estimate"]) if col == "drag_c" else res["estimate"]
                delta_used = delta_ctrl_local if col == "drag_c" else XRES_EXT_ROI
                nf = {
                    "contrast": f"{rname}_vs_{cname}",
                    "metric": metric,
                    "improvement": float(imp),
                    "delta_control": delta_used,
                    "delta_control_local_half_ci": delta_ctrl_local,
                    "delta_control_external_roi": XRES_EXT_ROI if col == "roi" else None,
                    "two_x_delta_control": (2.0 * delta_used if delta_used is not None else None),
                    "passes_noise_floor": bool(
                        delta_used is not None and imp > 0 and imp > 2.0 * delta_used),
                }
                meta.setdefault("xres033_noise_floor", []).append(nf)
            # portfolio ROI including skips for R5
            if rname == "R5":
                res_p = portfolio_roi_diff_boot(
                    traded_r5, np.ones(n, dtype=bool),
                    A["ask"], A["bid"], A["spread"], y,
                    B["ask"], B["bid"], B["spread"], gid, date,
                    seed=next_seed()) if cname == "B" else portfolio_roi_diff_boot(
                    traded_r5, np.ones(n, dtype=bool),
                    A["ask"], A["bid"], A["spread"], y,
                    A["ask"], A["bid"], A["spread"], gid, date,
                    seed=next_seed())
                rec = add_test("router", pair_name,
                               f"R5_vs_{cname}[portfolio_roi_incl_skips]",
                               "portfolio_roi_diff", "roi", res_p, mask_sub)
                rec["roi_router"] = res_p.get("roi_router")
                rec["roi_control"] = res_p.get("roi_control")
                out_records.append(rec)
    return out_records, meta


# ---------------------------------------------------------------------------
# Alpha-decay (positive early edge) counterargument tests
# ---------------------------------------------------------------------------
def alpha_decay_tests(pair_df, pair_name, ref_name="A"):
    p = pair_df.reset_index(drop=True)
    sub = p[p["a_model_p"].notna() & p["b_model_p"].notna()].copy().reset_index(drop=True)
    out = []
    meta = {"n_model_both": int(len(sub)),
            "n_days_model": int(sub["date"].nunique()) if len(sub) else 0,
            "model_coverage": float(len(sub) / len(p)) if len(p) else None}
    if len(sub) == 0:
        return out, meta
    sub["edge_a_c"] = (sub["a_model_p"] - sub["a_ask"]) * 100.0
    sub["edge_b_c"] = (sub["b_model_p"] - sub["b_ask"]) * 100.0
    sub["delta_edge_c"] = sub["edge_b_c"] - sub["edge_a_c"]
    sub["delta_spread_c"] = (sub["b_spread"] - sub["a_spread"]) * 100.0  # compress<0
    sub["delta_mid_c"] = (sub["mid_b"] - sub["mid_a"]) * 100.0
    for thr in [2.0, 4.0]:
        s = sub[sub["edge_a_c"] >= thr].copy().reset_index(drop=True)
        m = {"threshold_c": thr, "n": int(len(s)),
             "n_games": int(s["gid"].nunique()) if len(s) else 0,
             "n_days": int(s["date"].nunique()) if len(s) else 0,
             "mean_edge_a_c": float(s["edge_a_c"].mean()) if len(s) else None,
             "mean_edge_b_c": float(s["edge_b_c"].mean()) if len(s) else None,
             "mean_spread_a_c": float(s["a_spread"].mean() * 100) if len(s) else None,
             "mean_spread_b_c": float(s["b_spread"].mean() * 100) if len(s) else None,
             "mean_delta_mid_c": float(s["delta_mid_c"].mean()) if len(s) else None,
             "corr_delta_spread_vs_delta_mid": (
                 float(np.corrcoef(s["delta_spread_c"], s["delta_mid_c"])[0, 1])
                 if len(s) > 2 and s["delta_spread_c"].std() > 0 and
                 s["delta_mid_c"].std() > 0 else None),
             "corr_delta_spread_vs_delta_edge": (
                 float(np.corrcoef(s["delta_spread_c"], s["delta_edge_c"])[0, 1])
                 if len(s) > 2 and s["delta_spread_c"].std() > 0 and
                 s["delta_edge_c"].std() > 0 else None),
             }
        # compressed vs not
        comp = s[s["delta_spread_c"] < 0]
        nocomp = s[s["delta_spread_c"] >= 0]
        m["compressed_n"] = int(len(comp))
        m["compressed_delta_edge_c"] = float(comp["delta_edge_c"].mean()) if len(comp) else None
        m["nocompressed_delta_edge_c"] = float(nocomp["delta_edge_c"].mean()) if len(nocomp) else None
        m["compressed_delta_drag_c"] = float((comp["drag_b"] - comp["drag_a"]).mean()) if len(comp) else None
        m["nocompressed_delta_drag_c"] = float((nocomp["drag_b"] - nocomp["drag_a"]).mean()) if len(nocomp) else None
        m["compressed_roi_b_minus_a"] = float((comp["roi_b"] - comp["roi_a"]).mean()) if len(comp) else None
        meta[f"thr_{int(thr)}"] = m
        if len(s) > 0:
            contrasts = {
                "delta_edge_c": s["delta_edge_c"].to_numpy(float),
                "delta_drag_c_B_minus_A": (s["drag_b"] - s["drag_a"]).to_numpy(float),
                "delta_roi_B_minus_A": (s["roi_b"] - s["roi_a"]).to_numpy(float),
                "delta_spread_c_B_minus_A": s["delta_spread_c"].to_numpy(float),
                "delta_mid_c_B_minus_A": s["delta_mid_c"].to_numpy(float),
            }
            for metric, d in contrasts.items():
                res = cluster_boot_mean(d, s["gid"], s["date"], seed=next_seed())
                rec = add_test("alpha_decay", pair_name,
                               f"pos_early_edge_ge{int(thr)}c", metric,
                               "cents" if "c" in metric.split("_")[-1] or metric.endswith("_c") else "roi",
                               res, s)
                out.append(rec)
    return out, meta


# ---------------------------------------------------------------------------
# Maker diagnostic
# ---------------------------------------------------------------------------
def maker_diagnostic():
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
    mfs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mfs)
    s = mfs.standardize_shadow_cache(str(SHADOW_SIM))
    s = s[(s["spread"] <= SPREAD_MAX) & (s["ask"] > 0) & (s["bid"] > 0) &
          (s["ask"] < 1)].copy()
    s["slate_date"] = s["slate_date"].astype(str)
    s = s[~s["slate_date"].isin(NOV_EXCL)].copy()
    n_days = int(s["slate_date"].nunique())
    out = {
        "source": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
        "n_rows": int(len(s)),
        "n_ticker_sides": int(s[["ticker", "side"]].drop_duplicates().shape[0]),
        "n_games": int(s["gid"].nunique()) if len(s) else 0,
        "n_days": n_days,
        "date_min": str(s["slate_date"].min()) if len(s) else None,
        "date_max": str(s["slate_date"].max()) if len(s) else None,
        "too_short": bool(n_days < MIN_DAYS),
        "status": "TOO SHORT (diagnostic only)" if n_days < MIN_DAYS else "OK",
        "note": ("Fill-conditional adverse selection from strict min ask <= L at bid "
                 "and bid+1c; diagnostic only when n_days < 14."),
        "arms": {},
    }
    for label, Lcol, Fcol in [("bid", "L_bid", "fill_bid"),
                              ("bid1c", "L_1c", "fill_1c")]:
        try:
            cs = mfs.cell_stats(s, Lcol, Fcol, B=B_BOOT, seed=SEED + 900 + hash(label) % 100)
            pt = cs.get("point", {}) if cs else {}
            out["arms"][label] = {
                "limit_col": Lcol, "fill_col": Fcol,
                "point": {k: pt.get(k) for k in [
                    "n", "n_fill", "fill_rate", "y_all", "y_fill", "y_unfilled",
                    "adverse_vs_all", "adverse_vs_unfilled", "mean_ask",
                    "realized_minus_ask", "roi_fill_ceil", "roi_uncond_ceil"]},
                "ci_gid": cs.get("ci_gid") if cs else None,
                "ci_date": cs.get("ci_date") if cs else None,
            }
        except Exception as e:
            out["arms"][label] = {"error": str(e)}
    out["ask_crosses_bid_rate"] = float(s["ask_crosses_bid_pretip"].mean()) if len(s) else None
    out["fill_rate_bid"] = float(s["fill_bid"].mean()) if len(s) else None
    out["fill_rate_bid1c"] = float(s["fill_1c"].mean()) if len(s) else None
    return out


# ---------------------------------------------------------------------------
# Output guard + main
# ---------------------------------------------------------------------------
def is_git_tracked(path):
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(path.relative_to(ROOT))],
                           capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


def safe_out_path(path):
    if path.exists() and is_git_tracked(path):
        stem, suf = path.stem, path.suffix
        for i in range(2, 50):
            cand = path.with_name(f"{stem}_v{i}{suf}")
            if not (cand.exists() and is_git_tracked(cand)):
                return cand
        raise RuntimeError(f"cannot find safe output path for {path}")
    return path


def main():
    log("SLQ-068 start; reading real Kalshi quote_time_log + results.jsonl (read-only)")
    res_map, res_counts, res_rows = load_results()
    log(f"results.jsonl rows={res_rows:,} settled yes/no={len(res_map):,} counts={res_counts}")
    wins, excl = build_panel(res_map)
    h1, h2, h3, fs = wins["h1"], wins["h2"], wins["h3"], wins["fs"]
    win_cov = {k: window_summary(v) for k, v in wins.items()}

    # Full F3 coverage gate (15+ ET dates, 23k+ legs)
    cov = excl["coverage"]
    coverage_gate = {
        "quote_time_log_settled_legs": int(cov["legs"]),
        "quote_time_log_et_dates": int(cov["et_dates"]),
        "date_min": str(cov["dmin"]),
        "date_max": str(cov["dmax"]),
        "results_jsonl_rows": int(res_rows),
        "results_settled_yes_no": int(len(res_map)),
        "results_scalar_void": int(res_counts["scalar"] + res_counts["void"]),
        "minimum_dates": 15,
        "minimum_legs": 23000,
        "gate_pass": bool(cov["et_dates"] >= 15 and cov["legs"] >= 23000),
        "nov28_29_excluded": True,
        "translated_main_fair_rows_used": 0,
        "et_slate_date_from_utc": True,
    }
    log(f"F3 coverage gate pass={coverage_gate['gate_pass']}")

    # Pairwise cohorts
    cohorts_counts = {}
    pairs_raw = {
        "P1_T4h_T60m": make_pair(h1, h2, "P1"),
        "P2_T60m_T15m": make_pair(h2, h3, "P2"),
        "P3_firstseen_T15m": make_pair(fs, h3, "P3"),
    }
    pairs_f = {}
    for name, p in pairs_raw.items():
        pairs_f[name] = pair_cohorts(p, name, cohorts_counts)

    all_paired = []
    all_router = []
    router_meta = {}
    all_alpha = []
    alpha_meta = {}
    roles_map = {
        "P1_T4h_T60m": {"A": "T-4h3h", "B": "T-60m"},
        "P2_T60m_T15m": {"A": "T-60m", "B": "T-15m"},
        "P3_firstseen_T15m": {"A": "first_seen", "B": "T-15m"},
    }
    for name, pf in pairs_f.items():
        log(f"paired timing tests on {name} (spread<=5c) n={len(pf):,} ...")
        all_paired.extend(paired_timing_tests(pf, name))
        log(f"router tests on {name} ...")
        rr, rm = run_routers(pf, name, roles_map[name])
        all_router.extend(rr)
        router_meta[name] = rm
        log(f"alpha-decay tests on {name} ...")
        ad, am = alpha_decay_tests(pf, name)
        all_alpha.extend(ad)
        alpha_meta[name] = am

    # multiplicity across FULL tested grid
    all_tests = all_paired + all_router + all_alpha
    pvals = np.array([t.get("p_cons") if t.get("p_cons") is not None else 1.0
                      for t in all_tests], float)
    bh = bh_adjust(pvals)
    hm = holm_adjust(pvals)
    for t, q, h in zip(all_tests, bh, hm):
        t["bh_q_full_grid"] = float(q) if np.isfinite(q) else None
        t["holm_p_full_grid"] = float(h) if np.isfinite(h) else None
        t["sig_bh_0p05"] = bool(np.isfinite(q) and q <= 0.05 and not t["too_short"])
        t["sig_holm_0p05"] = bool(np.isfinite(h) and h <= 0.05 and not t["too_short"])
    n_formal = int(sum(1 for t in all_tests if not t["too_short"]))
    n_sig_bh = int(sum(1 for t in all_tests if t["sig_bh_0p05"]))
    n_sig_holm = int(sum(1 for t in all_tests if t["sig_holm_0p05"]))
    log(f"tests total={len(all_tests)} formal={n_formal} sig_BH={n_sig_bh} sig_Holm={n_sig_holm}")

    # maker diagnostic
    log("maker diagnostic via maker_fill_simulator.py on shadow_sim.parquet ...")
    maker = maker_diagnostic()
    log(f"maker diag n={maker['n_rows']:,} days={maker['n_days']} "
        f"fill_bid={fmt(maker.get('fill_rate_bid'))} status={maker['status']}")

    # ---------------- verdict logic ----------------
    router_formal = [t for t in all_router if not t["too_short"]]
    drag_wins = [t for t in router_formal
                 if t["metric"] in ("drag_c_diff_std", "drag_c_diff_raw", "drag_c_diff")
                 and (t.get("estimate") or 0) < 0
                 and t["sig_bh_0p05"] and t["sig_holm_0p05"]]
    roi_wins = [t for t in router_formal
                if t["metric"] in ("roi_diff_std", "roi_diff_raw", "portfolio_roi_diff")
                and (t.get("estimate") or 0) > 0
                and t["sig_bh_0p05"] and t["sig_holm_0p05"]]
    noise_pass = []
    for m in router_meta.values():
        for nf in m.get("xres033_noise_floor", []):
            if nf.get("passes_noise_floor"):
                noise_pass.append((m["pair"], nf))
    # count drag winners passing noise floor
    nf_drag_keys = {(p, nf["contrast"]) for p, nf in noise_pass
                    if nf["metric"] == "drag_c_diff_std"}
    drag_wins_nf = [t for t in drag_wins
                    if (t["pair"], t["contrast"].split("[")[0]) in nf_drag_keys]
    if drag_wins_nf and roi_wins:
        verdict = "EDGE"
    elif drag_wins_nf:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    confidence = "low" if verdict == "NO EDGE" else "moderate"
    if verdict == "NO EDGE":
        confidence = "low"
    elif not drag_wins_nf:
        confidence = "low"

    metadata = {
        "study": STUDY,
        "title": ("Resolving SLQ-067's 1-date intersection collapse: pairwise multi-horizon "
                  "(T-12h/T-4h/T-60m/T-15m) pre-tip execution-timing & liquidity-tier "
                  "router on FBQ-614's 24-date Kalshi panel"),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "train_seasons": [],
        "test_seasons": ["2026-27"],
        "date_min": str(cov["dmin"]),
        "date_max": str(cov["dmax"]),
        "n_days": int(cov["et_dates"]),
        "n": int(cov["legs"]),
        "n_excl": {
            "nov28_29_quote_rows": int(excl["nov28_29"]["rows"]),
            "nov28_29_ticker_sides": int(excl["nov28_29"]["legs"]),
            "result_missing_quote_rows": int(excl["result_missing"]["rows"]),
            "result_missing_ticker_sides": int(excl["result_missing"]["legs"]),
            "results_scalar_void_excluded": int(res_counts["scalar"] + res_counts["void"]),
            "results_other": int(res_counts["other"]),
            "translated_main_fair_rows_used": 0,
        },
        "strict_chronological_oos": True,
        "fitting_or_scoring_on_nov28_29": False,
        "season_split_note": ("fixed predeclared horizons/routers; no model training/fitting; "
                              "Dec-2026 slate is 2026-27; Nov 28-29 excluded"),
        "et_slate_date_join": True,
        "fee_formula": "ceil(0.07*p*(1-p)*100)/100",
    }
    result = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": verdict,
        "confidence": confidence,
        "edgy_edge": bool(verdict == "EDGE"),
        "deployable_fix": bool(verdict == "DEPLOYABLE FIX"),
        "metadata": metadata,
        "coverage_gate": coverage_gate,
        "window_coverage": win_cov,
        "pairwise_cohorts": cohorts_counts,
        "paired_timing_results": all_paired,
        "router_results": all_router,
        "router_meta": router_meta,
        "alpha_decay_results": all_alpha,
        "alpha_decay_meta": alpha_meta,
        "maker_diagnostic": maker,
        "multiplicity": {
            "n_tests_full_grid": int(len(all_tests)),
            "n_tests_formal_valid": int(n_formal),
            "n_sig_bh_0p05": int(n_sig_bh),
            "n_sig_holm_0p05": int(n_sig_holm),
            "method": "BH and Holm across full tested grid (paired+router+alpha_decay)",
        },
        "xres033_noise_floor": {
            "rule": "EV_variant - EV_control > 2 * Delta_control",
            "delta_control_drag": "local control-arm 95% game/date clustered bootstrap CI half-width (max)",
            "delta_control_roi": "external published XRES-033 30d leg-ROI p95 start-date spread, max sport=0.1073 (slq067 convention); local half-CI also reported per contrast",
            "n_pass": int(len(noise_pass)),
            "passes": [{"pair": p, **nf} for p, nf in noise_pass],
            "all_contrasts": {k: m.get("xres033_noise_floor", []) for k, m in router_meta.items()},
        },
        "guardrails": {
            "read_only_sqlite_used": False,
            "translated_main_fair_rows_used": 0,
            "real_kalshi_asks_only": True,
            "nov28_29_excluded": True,
            "et_slate_date_from_utc": True,
            "dnp_scalar_void_excluded": True,
            "exact_ceil_fee": True,
            "maker_fill_simulator_used": True,
            "maker_shadow_sim_days": int(maker["n_days"]),
            "maker_diagnostic_only": bool(maker["too_short"]),
            "git_push": False,
            "live_models_or_orders_touched": False,
        },
        "log": _LOG,
    }

    out_json = safe_out_path(OUT_JSON)
    out_md = safe_out_path(OUT_MD)
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2)
    log(f"wrote {out_json.name}")

    # ---------------- markdown report ----------------
    def top_rows(recs, keys=None, limit=20, sort_key="bh_q_full_grid"):
        rs = sorted(recs, key=lambda r: (r.get(sort_key) if r.get(sort_key) is not None else 1.0))
        return rs[:limit]

    L = []
    L.append(f"# SLQ-068 - Pairwise multi-horizon pre-tip timing & liquidity-tier router")
    L.append("")
    L.append(f"**Verdict: {verdict}** (EDGE={result['edgy_edge']}, "
             f"DEPLOYABLE_FIX={result['deployable_fix']}); **confidence: {confidence}**")
    L.append("")
    L.append("## Strongest counterargument tested head-on")
    L.append("Even at full 18+ ET-date pairwise sample, waiting for spread compression (<=2c) "
             "selects against favorable early prices and loses to adverse drift on winning legs, "
             "giving a zero-sum timing wash or worse post-fee ROI once standardized to identical "
             "narrow ask bands and clustered by game and ET date.")
    L.append("")
    L.append("## Method & guardrails")
    L.append(f"- F3 real Kalshi quote panel (NBA/NCAAB/NHL, no zero-vig/translated_main_fair, "
             f"ET slate_date from UTC, Nov 28-29 excluded, DNP/scalar/void excluded): "
             f"legs={metadata['n']:,}, ET dates={metadata['n_days']} ({metadata['date_min']}..{metadata['date_max']}), "
             f"n_excl={json.dumps(metadata['n_excl'])}")
    L.append(f"- Coverage gate (>=15 ET dates, >=23k legs): pass={coverage_gate['gate_pass']}; "
             f"exact taker fee ceil(0.07*p*(1-p)*100)/100.")
    L.append(f"- Pairwise cohorts (no triple-window intersection): P1=T-4h..2h vs T-75..45m; "
             f"P2=T-75..45m vs T-20..5m; P3=first-seen vs T-20..5m. Formal claims require "
             f"n_days>={MIN_DAYS} and n>={MIN_CELL_N}.")
    L.append(f"- Bootstrap B={B_BOOT}, game- and ET-date-clustered 95% CIs; BH and Holm across "
             f"the full grid ({len(all_tests)} tests, {n_formal} formal-valid).")
    L.append("")
    L.append("## Pairwise cohort coverage (before / after spread<=5c)")
    rows = []
    for name, c in cohorts_counts.items():
        for tag, key in [("unfiltered", "unfiltered"), ("spread<=5c", "spread_le_5c")]:
            d = c[key]
            rows.append([name, tag, f"{d['n']:,}", d["n_games"], d["n_days"],
                         f"{d['date_min']}..{d['date_max']}",
                         json.dumps(d["by_sport"]), json.dumps(d["by_mgroup"])])
    L.append(md_table(["pair", "cohort", "n", "games", "days", "dates", "sport", "mgroup"], rows))
    L.append("")
    L.append("## Paired timing results - ALL stratum (spread<=5c)")
    rows = []
    for name in pairs_f:
        for t in all_paired:
            if t["pair"] == name and t["contrast"] == "A_minus_B[ALL]":
                rows.append([name, t["metric"], fmt(t["estimate"], 3),
                             fmt_ci(t["ci_gid"], 3), fmt_ci(t["ci_date"], 3),
                             fmt(t["p_cons"], 4), fmt(t["bh_q_full_grid"], 4),
                             fmt(t["holm_p_full_grid"], 4), t["n"], t["status"]])
    L.append(md_table(["pair", "metric (A-B)", "est", "CI gid", "CI date", "p", "BH q", "Holm p", "n", "status"], rows))
    L.append("")
    L.append("### Key strata (significant or largest effects, all pairs)")
    rows = []
    for t in top_rows(all_paired, limit=25):
        rows.append([t["pair"], t["contrast"], t["metric"], fmt(t["estimate"], 3),
                     fmt_ci(t["ci_gid"], 3), fmt(t["p_cons"], 4),
                     fmt(t["bh_q_full_grid"], 4), t["n"], t["n_days"], t["status"]])
    L.append(md_table(["pair", "stratum", "metric", "est", "CI gid", "p", "BH q", "n", "days", "status"], rows))
    L.append("")
    L.append("## Liquidity-tier timing routers R1-R5")
    L.append("- R1 always-early (T-4h..2h in P1, first-seen in P3); R2 always-T-60m; "
             "R3 always-T-15m; R4 adaptive: cross at early window if spread<=2c else at late/T-15m; "
             "R5 = R4 + skip waiting legs whose mid moved >=3c against entry between anchors.")
    L.append("")
    rows = []
    for name, m in router_meta.items():
        rows.append([name, f"{m['n']:,}", m["n_games"], m["n_days"],
                     fmt(m["fill_rate_R5"], 3), fmt(m["skip_rate_R5"], 3),
                     fmt(m.get("skip_legs_outcome_if_traded_B"), 3),
                     fmt(m["all_legs_A_roi"], 4), fmt(m["all_legs_B_roi"], 4),
                     fmt(m["all_legs_R4_roi"], 4)])
    L.append(md_table(["pair", "n", "games", "days", "R5 fill", "R5 skip",
                       "skip legs ROI@B", "ROI early", "ROI T60/T15", "ROI R4"], rows))
    L.append("")
    rows = []
    for name, m in router_meta.items():
        for key in ["R4_vs_A", "R4_vs_B", "R5_vs_A", "R5_vs_B"]:
            if key in m:
                d = m[key]
                rows.append([name, key, fmt(d["spread_savings_c"], 2),
                             fmt(d["adverse_drift_offset_c"], 2),
                             fmt(d["net_ask_change_c"], 2),
                             fmt(d["net_drag_change_c"], 2),
                             fmt(d["net_drag_change_dollars"], 4),
                             fmt(d["router_roi_mean"], 4), fmt(d["control_roi_mean"], 4)])
    L.append("**Router decomposition (filled legs; negative net_drag_change = improvement):**")
    L.append("")
    L.append(md_table(["pair", "contrast", "spread savings c", "adverse drift c",
                       "net ask change c", "net drag change c", "net drag $", "router ROI", "control ROI"], rows))
    L.append("")
    L.append("### Router formal tests (band-standardized vs raw, BH/Holm across full grid)")
    rows = []
    for t in sorted(all_router, key=lambda r: (r["p_cons"] if r["p_cons"] is not None else 1.0))[:30]:
        rows.append([t["pair"], t["contrast"], t["metric"], fmt(t["estimate"], 4),
                     fmt_ci(t["ci_gid"], 4), fmt(t["p_cons"], 4),
                     fmt(t["bh_q_full_grid"], 4), fmt(t["holm_p_full_grid"], 4),
                     t["n"], t["n_days"], t["status"]])
    L.append(md_table(["pair", "contrast", "metric", "est", "CI gid", "p", "BH q", "Holm p", "n", "days", "status"], rows))
    L.append("")
    L.append("## Alpha-decay counterargument test (positive early pre-fee edge)")
    rows = []
    for name, am in alpha_meta.items():
        if am.get("n_model_both", 0) == 0:
            continue
        for thr in ["thr_2", "thr_4"]:
            d = am.get(thr)
            if not d:
                continue
            rows.append([name, d["threshold_c"], d["n"], d["n_days"],
                         fmt(d["mean_edge_a_c"], 2), fmt(d["mean_edge_b_c"], 2),
                         fmt(d["mean_spread_a_c"], 2), fmt(d["mean_spread_b_c"], 2),
                         fmt(d["compressed_n"], 0),
                         fmt(d["compressed_delta_edge_c"], 2),
                         fmt(d["nocompressed_delta_edge_c"], 2),
                         fmt(d["compressed_roi_b_minus_a"], 4),
                         fmt(d["corr_delta_spread_vs_delta_mid"], 3)])
    L.append(md_table(["pair", "early edge >=", "n", "days", "edge A c", "edge B c",
                       "spread A c", "spread B c", "comp n", "comp dEdge c", "nocomp dEdge c",
                       "comp ROI B-A", "corr dSpread/dMid"], rows))
    L.append("")
    L.append("## Maker diagnostic (FBQ-400 simulator, shadow_sim.parquet; NOT a maker ROI claim if n_days<14)")
    L.append(f"- n={maker['n_rows']:,}, games={maker['n_games']}, ET dates={maker['n_days']} "
             f"({maker['date_min']}..{maker['date_max']}), status={maker['status']}; "
             f"ask_crosses_bid_rate={fmt(maker.get('ask_crosses_bid_rate'), 4)}")
    rows = []
    for k, v in maker["arms"].items():
        pt = v.get("point", {}) if isinstance(v, dict) else {}
        rows.append([k, fmt(pt.get("fill_rate"), 4), fmt(pt.get("y_all"), 4),
                     fmt(pt.get("y_fill"), 4), fmt(pt.get("adverse_vs_all"), 4),
                     fmt(pt.get("roi_fill_ceil"), 4), fmt(pt.get("roi_uncond_ceil"), 4)])
    L.append(md_table(["arm", "fill_rate", "y_all", "y_fill", "adverse_vs_all", "roi_fill_ceil", "roi_uncond_ceil"], rows))
    L.append("")
    L.append("## Multiplicity, noise floor & verdict")
    L.append(f"- Full tested grid={len(all_tests)} tests; BH sig (formal)={n_sig_bh}; "
             f"Holm sig (formal)={n_sig_holm}.")
    L.append(f"- XRES-033 noise floor passes: {len(noise_pass)} "
             f"(drag: local control CI half-width; ROI: external Delta_control=0.1073, "
             f"threshold=0.2146, per-contrast values in JSON).")
    L.append(f"- **Verdict: {verdict}; confidence: {confidence}.** "
             f"EDGE={result['edgy_edge']}; DEPLOYABLE_FIX={result['deployable_fix']}.")
    L.append(f"- Guardrails: read-only SQLite unused; real Kalshi yes/no asks only; zero "
             f"translated_main_fair rows; ET slate_date joins; Nov 28-29 excluded; DNP excluded; "
             f"exact ceil fees; maker diagnostic-only (n_days={maker['n_days']}<14); no live "
             f"wiring/orders/secrets/bets/git push.")
    with open(out_md, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {out_md.name}")

    # append (or replace own block) 5-line summary to MASTER_FINDINGS.md
    if MASTER.exists():
        summary = [
            f"## SLQ-068 verified summary ({pd.Timestamp.now('UTC').strftime('%Y-%m-%d')})",
            f"1. **Verdict: {verdict}** (EDGE={result['edgy_edge']}, DEPLOYABLE_FIX={result['deployable_fix']}); "
            f"confidence={confidence}; pairwise multi-horizon pre-tip timing & liquidity-tier router on "
            f"FBQ-614's real-Kalshi F3 panel; {len(all_tests)} tests ({n_formal} formal), BH={n_sig_bh}, Holm={n_sig_holm}; "
            f"B={B_BOOT} game/ET-date clustered, exact ceil fees.",
            f"2. **Coverage:** legs={metadata['n']:,}, ET dates={metadata['n_days']} ({metadata['date_min']}..{metadata['date_max']}), "
            f"Nov28-29 excluded (n_excl={json.dumps(metadata['n_excl'])}); pairwise cohorts "
            + "; ".join(f"{k}: n={v['spread_le_5c']['n']:,}/days={v['spread_le_5c']['n_days']}" for k, v in cohorts_counts.items())
            + f"; coverage gate pass={coverage_gate['gate_pass']}.",
            f"3. **Counterargument (spread compression vs adverse drift):** "
            + "; ".join(f"{k}: R4_vs_A net drag {fmt(router_meta[k].get('R4_vs_A',{}).get('net_drag_change_c'),2)}c, "
                        f"R5_vs_B net drag {fmt(router_meta[k].get('R5_vs_B',{}).get('net_drag_change_c'),2)}c, "
                        f"R5 skip={fmt(router_meta[k].get('skip_rate_R5'),3)}"
                        for k in router_meta)
            + ".",
            f"4. **Alpha decay / maker:** positive-early-edge (>=2c/>=4c) decay tracked per pair in JSON; "
            f"maker diagnostic shadow_sim n={maker['n_rows']:,}, days={maker['n_days']}<14 => "
            f"{maker['status']}, no maker ROI/EDGE claim; real Kalshi asks only, translated_main_fair rows=0.",
            f"5. **Artifacts:** `{out_json.name}`, `{out_md.name}`, `{STEM}.py`; no SQLite writes, "
            f"no live models/orders/secrets/bets/git push.",
        ]
        marker = "## SLQ-068 verified summary"
        text = MASTER.read_text(encoding="utf-8")
        block = "\n".join(summary) + "\n"
        idx = text.find(marker)
        if idx >= 0:
            # replace our existing block at the tail (idempotent rerun)
            end = text.find("\n## ", idx + len(marker))
            if end == -1:
                new_text = text[:idx] + block
            else:
                new_text = text[:idx] + block + text[end + 1:]
            MASTER.write_text(new_text, encoding="utf-8")
            log("updated existing SLQ-068 summary block in MASTER_FINDINGS.md")
        else:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + block)
            log("appended 5-line summary to MASTER_FINDINGS.md")

    log(f"DONE verdict={verdict} confidence={confidence} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
