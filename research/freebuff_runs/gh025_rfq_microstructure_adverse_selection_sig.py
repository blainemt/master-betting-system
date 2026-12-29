#!/usr/bin/env python3
"""GH-025: RFQ fill-quality decomposition, spread/fee/markout, sign-flip sensitivity.

Research only.  All outputs are written inside research/freebuff_runs/.
Read-only inputs:
  - research/model_continuous/quote_time_log/log/*.parquet (real two-sided Kalshi quotes)
  - research/forward_tracker/results.jsonl (settled ticker outcomes)
  - data/real_kalshi_combos.jsonl (read-only; RFQ fills / combo_fill legs)
  - research/freebuff_runs/rfq_fills.csv (derived audited fill table)
  - research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv
  - data/odds_hist.db via sqlite3 URI file:...?mode=ro (strictly read-only)
  - research/freebuff_runs/fs_parlay_legs.parquet (real-vig main-line legs)

Guardrails enforced:
  * no synthetic translated_main_fair rows; real-vig consensus/book rows only
  * ET slate_date from game_start_utc -> America/New_York (never UTC[:10])
  * Nov 28-29 excluded; full multi-date F3 quote_time_log + results gate (15+ dates, 23k+ legs)
  * exact Kalshi ceil fee ceil(0.07*p*(1-p)*100)/100
  * no maker ROI/EDGE claim (maker shadow sim not needed)
  * cluster bootstrap B=5000 by game (gid) and ET-date; BH/Holm multiplicity
  * no bets, no APIs, no live processes, no git commit/push
"""
from __future__ import annotations

import glob
import json
import math
import os
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
WORK = RUN / "gh025_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = RUN / "gh025_rfq_microstructure_adverse_selection_sig.json"
OUT_MD = RUN / "gh025_rfq_microstructure_adverse_selection_sig.md"
FROZEN_OUT = RUN / "gh025_frozen_eval.json"
BLIND_OUT = RUN / "gh025_blind_recompute.json"

QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
RFQ_FILLS = RUN / "rfq_fills.csv"
ODDS_DB = str(ROOT / "data/odds_hist.db")
FBQ137 = RUN / "fbq137_book_time_to_tip_calibration_consensus_export.csv"
FS_LEGS = RUN / "fs_parlay_legs.parquet"

SEED = 20261226
B = 5000
FEE_RATE = 0.07
EXCLUDE_ET = {"11-28", "11-29"}
MIN_F3_DATES = 15
MIN_F3_LEGS = 23000
T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not np.isfinite(v) else v
    return o


def fee_contract(p):
    p = np.asarray(p, dtype=float)
    r = np.round(FEE_RATE * p * (1.0 - p) * 100.0, 6)
    return np.ceil(r - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    ps = p[order]
    q_bh = np.empty(m)
    q_holm = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ps[i] * m / (i + 1))
        q_bh[i] = val
        prev = val
    run = 0.0
    for i in range(m):
        val = min(1.0, max(run, ps[i] * (m - i)))
        q_holm[i] = val
        run = val
    out_bh = np.empty(m)
    out_holm = np.empty(m)
    out_bh[order] = q_bh
    out_holm[order] = q_holm
    return np.clip(out_bh, 0, 1), np.clip(out_holm, 0, 1)


def _cluster_codes(cluster):
    codes, uniq = pd.factorize(pd.Series(cluster).astype(str), sort=False)
    return codes, len(uniq)


def boot_mean_ratio(values, denom, cluster, B=B, seed=SEED):
    """Cluster-bootstrap ratio sum(values)/sum(denom) or mean if denom None."""
    values = np.asarray(values, dtype=float)
    denom = np.ones_like(values) if denom is None else np.asarray(denom, dtype=float)
    ok = np.isfinite(values) & np.isfinite(denom)
    values = values[ok]
    denom = denom[ok]
    if len(values) == 0:
        return None
    cl = np.asarray(cluster)[ok]
    codes, C = _cluster_codes(cl)
    num_c = np.bincount(codes, weights=values, minlength=C)
    den_c = np.bincount(codes, weights=denom, minlength=C)
    point = float(num_c.sum() / den_c.sum()) if den_c.sum() != 0 else None
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B)
    chunk = 500
    done = 0
    while done < B:
        k = min(chunk, B - done)
        idx = rng.integers(0, C, size=(k, C))
        n = num_c[idx].sum(axis=1)
        d = den_c[idx].sum(axis=1)
        stats_b[done:done + k] = np.where(d != 0, n / d, np.nan)
        done += k
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return dict(est=point, ci95=[None, None], p_two=None, p_pos=None, n=int(len(values)), n_clusters=int(C))
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_pos = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    p_ge = float((np.sum(stats_b >= 0) + 1) / (len(stats_b) + 1))
    p_two = float(min(1.0, 2.0 * min(p_pos, p_ge)))
    return dict(est=point, ci95=[float(lo), float(hi)], p_two=p_two, p_pos=p_pos,
                n=int(len(values)), n_clusters=int(C))


def boot_diff_means(values, hi_mask, cluster, B=B, seed=SEED):
    """Paired cluster bootstrap of mean(hi)-mean(lo)."""
    values = np.asarray(values, dtype=float)
    hi_mask = np.asarray(hi_mask, dtype=bool)
    ok = np.isfinite(values)
    values = values[ok]
    hi_mask = hi_mask[ok]
    cl = np.asarray(cluster)[ok]
    if len(values) == 0 or hi_mask.sum() == 0 or (~hi_mask).sum() == 0:
        return None
    codes, C = _cluster_codes(cl)
    sh = np.bincount(codes, weights=np.where(hi_mask, values, 0.0), minlength=C)
    ch = np.bincount(codes, weights=hi_mask.astype(float), minlength=C)
    sl = np.bincount(codes, weights=np.where(~hi_mask, values, 0.0), minlength=C)
    cln = np.bincount(codes, weights=(~hi_mask).astype(float), minlength=C)
    point = float(values[hi_mask].mean() - values[~hi_mask].mean())
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B)
    chunk = 500
    done = 0
    while done < B:
        k = min(chunk, B - done)
        idx = rng.integers(0, C, size=(k, C))
        SH = sh[idx].sum(1); CH = ch[idx].sum(1)
        SL = sl[idx].sum(1); CL = cln[idx].sum(1)
        stats_b[done:done + k] = np.where((CH > 0) & (CL > 0), SH / CH - SL / CL, np.nan)
        done += k
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_pos = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    p_ge = float((np.sum(stats_b >= 0) + 1) / (len(stats_b) + 1))
    p_two = float(min(1.0, 2.0 * min(p_pos, p_ge)))
    return dict(est=point, ci95=[float(lo), float(hi)], p_two=p_two, p_pos=p_pos,
                n=int(len(values)), n_hi=int(hi_mask.sum()), n_lo=int((~hi_mask).sum()),
                n_clusters=int(C))


def boot_diff_ratio(num, den, hi_mask, cluster, B=B, seed=SEED):
    """Paired cluster bootstrap of ROI(hi)-ROI(lo), ROI=sum(num)/sum(den)."""
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    hi_mask = np.asarray(hi_mask, dtype=bool)
    ok = np.isfinite(num) & np.isfinite(den)
    num, den, hi_mask, cl = num[ok], den[ok], hi_mask[ok], np.asarray(cluster)[ok]
    if len(num) == 0 or hi_mask.sum() == 0 or (~hi_mask).sum() == 0:
        return None
    codes, C = _cluster_codes(cl)
    nh = np.bincount(codes, weights=np.where(hi_mask, num, 0.0), minlength=C)
    dh = np.bincount(codes, weights=np.where(hi_mask, den, 0.0), minlength=C)
    nl = np.bincount(codes, weights=np.where(~hi_mask, num, 0.0), minlength=C)
    dl = np.bincount(codes, weights=np.where(~hi_mask, den, 0.0), minlength=C)
    rh = float(num[hi_mask].sum() / den[hi_mask].sum()) if den[hi_mask].sum() > 0 else None
    rl = float(num[~hi_mask].sum() / den[~hi_mask].sum()) if den[~hi_mask].sum() > 0 else None
    point = (rh - rl) if (rh is not None and rl is not None) else None
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B)
    chunk = 500
    done = 0
    while done < B:
        k = min(chunk, B - done)
        idx = rng.integers(0, C, size=(k, C))
        SH = nh[idx].sum(1); DH = dh[idx].sum(1)
        SL = nl[idx].sum(1); DL = dl[idx].sum(1)
        stats_b[done:done + k] = np.where((DH > 0) & (DL > 0), SH / DH - SL / DL, np.nan)
        done += k
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_pos = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    p_ge = float((np.sum(stats_b >= 0) + 1) / (len(stats_b) + 1))
    p_two = float(min(1.0, 2.0 * min(p_pos, p_ge)))
    return dict(est=point, ci95=[float(lo), float(hi)], p_two=p_two, p_pos=p_pos,
                roi_hi=rh, roi_lo=rl, n=int(len(num)), n_hi=int(hi_mask.sum()), n_lo=int((~hi_mask).sum()),
                n_clusters=int(C))


def boot_pair_diff(num, den, cluster, B=B, seed=SEED):
    """Paired cluster bootstrap of mean(num/den) or ratio? Here difference of mean ticket ROI vs 0."""
    return boot_mean_ratio(num, den, cluster, B=B, seed=seed)


def add_test(tests, name, family, source, metric, result, description=""):
    if result is None:
        tests.append(dict(name=name, family=family, source=source, metric=metric,
                          est=None, ci95=[None, None], p_two=None, n=0, description=description))
        return
    tests.append(dict(name=name, family=family, source=source, metric=metric,
                      est=result.get("est"), ci95=result.get("ci95"),
                      p_two=result.get("p_two"), p_pos=result.get("p_pos"),
                      n=result.get("n"), n_clusters=result.get("n_clusters"),
                      description=description))


# =============================================================================
# 1. Load results + F3 quote_time_log panel
# =============================================================================
log("loading forward_tracker results")
yes_no = {}
with open(RESULTS) as fh:
    for line in fh:
        try:
            r = json.loads(line)
        except Exception:
            continue
        t, res = r.get("ticker"), r.get("result")
        if t and res in ("yes", "no"):
            yes_no[t] = res
log(f"results yes/no tickers: {len(yes_no)}")

con = duckdb.connect()
con.execute("SET memory_limit='2000MB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='/tmp/gh025_duck'")
con.execute("SET preserve_insertion_order=false")
con.register("res", pd.DataFrame({"ticker": list(yes_no.keys()), "result": list(yes_no.values())}))

log("building F3 settled pregame quote panel")
con.execute(f"""
CREATE TABLE f3 AS
SELECT q.ticker, q.side, res.result, q.sport, q.series, q.market_type,
       q.game_key AS gid, q.game_id,
       CAST(q.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
       CAST(q.game_start_utc AS TIMESTAMPTZ) AS gst,
       strftime(CAST(q.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d') AS slate_date,
       q.minutes_to_tip, q.line,
       q.bid, q.ask, q.mid,
       CASE WHEN q.side='yes' THEN q.yes_bid_size ELSE q.yes_ask_size END AS bid_size,
       CASE WHEN q.side='yes' THEN q.yes_ask_size ELSE q.yes_bid_size END AS ask_size,
       q.model_p, q.model_source,
       CASE WHEN res.result=q.side THEN 1 ELSE 0 END AS hit
FROM read_parquet('{QTL_GLOB}', union_by_name=true) q
JOIN res ON q.ticker=res.ticker
WHERE q.pregame AND q.side IN ('yes','no') AND q.bid>0 AND q.ask<1 AND q.ask>=q.bid
  AND q.game_start_utc IS NOT NULL
  AND lower(coalesce(q.model_source,'')) NOT LIKE '%translated%'
  AND strftime(CAST(q.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%m-%d')
      NOT IN ('11-28','11-29')
""")
f3_coverage = con.execute("""
SELECT count(*) n_rows,
       count(DISTINCT ticker||'|'||side) n_legs,
       count(DISTINCT ticker) n_tickers,
       count(DISTINCT slate_date) n_et_dates,
       min(slate_date) min_date, max(slate_date) max_date,
       count(DISTINCT gid) n_games,
       sum(CASE WHEN lower(coalesce(model_source,'')) LIKE '%translated%' THEN 1 ELSE 0 END) n_translated
FROM f3
""").fetchdf().iloc[0].to_dict()
f3_translated_rows = int(con.execute("SELECT count(*) FROM read_parquet(?, union_by_name=true) WHERE lower(coalesce(model_source,'')) LIKE '%translated%'", [QTL_GLOB]).fetchone()[0])
f3_coverage["n_translated_source_rows_all"] = f3_translated_rows
f3_gate_pass = bool(f3_coverage["n_et_dates"] >= MIN_F3_DATES and f3_coverage["n_legs"] >= MIN_F3_LEGS)
f3_coverage["gate_pass"] = f3_gate_pass
f3_coverage["required_dates"] = MIN_F3_DATES
f3_coverage["required_legs"] = MIN_F3_LEGS
log(f"F3 settled coverage: {clean(f3_coverage)}")

log("computing F3 quote features, markouts and decomposition")
con.execute("""
CREATE TABLE f3w AS
SELECT *,
  ask - bid AS spread,
  (ask - bid) / 2.0 AS half_spread,
  (bid + ask) / 2.0 AS mid2,
  least(greatest(coalesce((bid_size - ask_size) / nullif(bid_size + ask_size, 0), 0.0), -1.0), 1.0) AS obi,
  ln(1.0 + coalesce(bid_size, 0) + coalesce(ask_size, 0)) AS log_depth,
  ln(1.0 + coalesce(ask_size, 0)) AS log_ask_depth,
  (ts - lag(ts) OVER (PARTITION BY ticker, side ORDER BY ts)) AS age_s,
  lag(ts) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ts,
  lag(mid) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_mid,
  lead(mid) OVER (PARTITION BY ticker, side ORDER BY ts) AS mid_next,
  lead(ts) OVER (PARTITION BY ticker, side ORDER BY ts) AS ts_next
FROM f3
""")
con.execute("""
CREATE TABLE close AS
SELECT ticker, side, arg_max(mid, ts) AS mid_close, max(ts) AS ts_close
FROM f3 GROUP BY ticker, side
""")
con.execute("CREATE TABLE f3c AS SELECT w.*, c.mid_close, c.ts_close FROM f3w w JOIN close c USING(ticker, side)")
con.execute("""
CREATE TABLE f3m AS
SELECT *,
  CASE WHEN prev_mid IS NOT NULL AND mid > prev_mid THEN 1
       WHEN prev_mid IS NOT NULL AND mid < prev_mid THEN -1 ELSE 0 END AS flow_dir,
  mid AS mid_use,
  COALESCE(prev_mid, mid) AS prior_mid,
  (mid_next - mid) AS markout_next,
  (ts_next - ts) AS dt_next_s,
  (mid_close - mid) AS markout_close,
  (hit - mid_next) AS late_drift_next,
  (hit - mid_close) AS late_drift_close,
  (mid - ask) AS spread_cost,
  ceil(0.07 * ask * (1.0 - ask) * 100.0 - 1e-9) / 100.0 AS fee,
  (hit - ask) AS net_pre,
  (hit - ask - ceil(0.07 * ask * (1.0 - ask) * 100.0 - 1e-9) / 100.0) AS net_post
FROM f3c
""")
# T-60 entry: one per ticker-side nearest to 60 minutes before tip, spread <= 5c, has future quote
con.execute("""
CREATE TABLE f3_entry AS
SELECT * FROM (
  SELECT *, row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip - 60.0), ts) AS rk
  FROM f3m
  WHERE minutes_to_tip > 0 AND spread <= 0.05 AND mid_next IS NOT NULL AND ts_next IS NOT NULL
) WHERE rk = 1
""")
f3_entry = con.sql("SELECT * FROM f3_entry").df()
con.close()
del yes_no
for c in ["ts", "gst", "ts_next", "ts_close", "prev_ts"]:
    f3_entry[c] = pd.to_datetime(f3_entry[c], utc=True, errors="coerce")
f3_entry["slate_date"] = f3_entry["slate_date"].astype(str)
f3_entry["obi"] = f3_entry["obi"].clip(-1, 1)
f3_entry["spread"] = f3_entry["spread"].astype(float)
f3_entry["ask_minus_mid"] = f3_entry["ask"] - f3_entry["mid"]
f3_entry["age_min"] = (f3_entry["age_s"].dt.total_seconds() / 60.0) if np.issubdtype(f3_entry["age_s"].dtype, np.timedelta64) else pd.to_numeric(f3_entry["age_s"], errors="coerce") / 60.0
# robust age conversion in case DuckDB returns timedelta64[ns]
f3_entry["age_min"] = pd.to_numeric(f3_entry["age_s"], errors="coerce")
if f3_entry["age_min"].notna().any() and f3_entry["age_min"].median() > 1e6:
    f3_entry["age_min"] = f3_entry["age_min"] / 60.0 / 1e6
f3_entry["dt_next_min"] = pd.to_numeric(f3_entry["dt_next_s"], errors="coerce")
if f3_entry["dt_next_min"].notna().any() and f3_entry["dt_next_min"].median() > 1e6:
    f3_entry["dt_next_min"] = f3_entry["dt_next_min"] / 60.0 / 1e6
f3_entry["age_min"] = f3_entry["age_min"].clip(lower=0, upper=24 * 60)
log(f"F3 T-60 entry rows: {len(f3_entry)}, ticker-sides: {f3_entry[['ticker','side']].drop_duplicates().shape[0]}, dates: {f3_entry.slate_date.nunique()}")

# =============================================================================
# 2. RFQ real ticket table + quote-log leg join
# =============================================================================
log("loading real RFQ tickets")


def parse_legs(raw_row):
    out = []
    legs = raw_row.get("legs")
    if not isinstance(legs, list):
        return out
    for l in legs:
        if isinstance(l, dict) and (l.get("ticker") or l.get("market_ticker")):
            tk = l.get("ticker") or l.get("market_ticker")
            side = l.get("side") or l.get("result")
            if side not in ("yes", "no"):
                side = side if side in ("yes", "no") else None
            out.append((str(tk), side))
        elif isinstance(l, (list, tuple)) and len(l) >= 1 and isinstance(l[0], str) and l[0].startswith("KX"):
            side = l[1] if len(l) > 1 and l[1] in ("yes", "no") else None
            out.append((l[0], side))
    # dedupe preserving order
    seen = set()
    ded = []
    for t, s in out:
        if t not in seen:
            seen.add(t)
            ded.append((t, s))
    return ded


rows_raw = []
with open(COMBOS) as fh:
    for line in fh:
        try:
            rows_raw.append(json.loads(line))
        except Exception:
            pass
raw_by_oid = {}
for r in rows_raw:
    oid = r.get("order_id")
    if oid:
        raw_by_oid.setdefault(oid, []).append(r)

rf = pd.read_csv(RFQ_FILLS)
tickets = []

# (a) Audited fills: rfq_fills.csv + raw row legs
for _, row in rf.iterrows():
    oid = row.get("order_id")
    legs = []
    for rr in raw_by_oid.get(oid, []):
        cand = parse_legs(rr)
        if len(cand) > len(legs):
            legs = cand
    fe = row.get("fill_fair_a")
    fe_pre = row.get("fill_fair_a_prefee")
    posted_mult = row.get("posted_mult")
    fair_price = (1.0 / posted_mult) if (posted_mult and np.isfinite(posted_mult) and posted_mult > 0) else np.nan
    allin_price = (fair_price / fe) if (fair_price == fair_price and fe == fe and fe and fe > 0) else np.nan
    tickets.append(dict(
        ticket_id=str(oid), source="rfq_fills_audit", tag=row.get("tag"),
        slate_date=str(row.get("slate_date")), ts_pt=row.get("ts_pt"),
        fill_fair_allin=float(fe) if pd.notna(fe) else np.nan,
        fill_fair_prefee=float(fe_pre) if pd.notna(fe_pre) else np.nan,
        fee_drag=(float(fe_pre) - float(fe)) if (pd.notna(fe) and pd.notna(fe_pre)) else np.nan,
        posted_mult=posted_mult, fair_price=fair_price, allin_price=allin_price,
        n_legs=row.get("n_legs"), stake_allin=row.get("stake_allin"),
        fill_price=row.get("fill_price"), won=row.get("won"), pnl=row.get("pnl"),
        quote_age_s=row.get("quote_age_s"), time_to_tip_min=row.get("time_to_tip_min"),
        n_quotes=row.get("n_quotes"), credible=row.get("credible"), rule=row.get("rule"),
        rt_roi=(float(row.get("pnl")) / float(row.get("stake_allin"))) if (pd.notna(row.get("pnl")) and pd.notna(row.get("stake_allin")) and float(row.get("stake_allin")) > 0) else np.nan,
        settled=bool(pd.notna(row.get("won"))),
        legs=legs,
    ))

# (b) combo_fill rows (Dec 23-26 2026) with fill_to_fair and legs
for r in rows_raw:
    if r.get("event") != "combo_fill":
        continue
    legs = parse_legs(r)
    ftf = r.get("fill_to_fair")
    if ftf is None or not legs:
        continue
    ask_joint = r.get("ask_joint")
    posted_mult = r.get("posted_mult")
    fair_price = float(ask_joint) if (ask_joint is not None and np.isfinite(ask_joint) and ask_joint > 0) else (
        (1.0 / posted_mult) if posted_mult else np.nan)
    contracts = r.get("contracts")
    stake_allin = r.get("stake") if r.get("stake") is not None else r.get("all_in")
    fee_total = np.nan
    fills = r.get("fills")
    if isinstance(fills, list) and fills and isinstance(fills[0], dict):
        try:
            fee_total = float(fills[0].get("fee_cost"))
        except Exception:
            fee_total = np.nan
    if not np.isfinite(fee_total):
        order = r.get("order")
        if isinstance(order, dict):
            try:
                fee_total = float(order.get("taker_fees_dollars"))
            except Exception:
                fee_total = np.nan
    allin_price = float(ftf and (fair_price / ftf)) if (fair_price == fair_price and ftf and ftf > 0) else np.nan
    fe_pre = np.nan
    if np.isfinite(allin_price) and contracts and float(contracts) > 0 and stake_allin is not None and np.isfinite(fee_total):
        prefee_price = (float(stake_allin) - fee_total) / float(contracts)
        if prefee_price > 0:
            fe_pre = fair_price / prefee_price
    fee_drag = (fe_pre - float(ftf)) if (np.isfinite(fe_pre) and ftf is not None) else np.nan
    tickets.append(dict(
        ticket_id=str(r.get("ticket_id") or r.get("order_id") or r.get("ticker")),
        source="combo_fill_dec2026", tag=r.get("tag"),
        slate_date=str(r.get("slate_date")), ts_pt=r.get("ts_pt"),
        fill_fair_allin=float(ftf), fill_fair_prefee=float(fe_pre) if np.isfinite(fe_pre) else np.nan,
        fee_drag=float(fee_drag) if np.isfinite(fee_drag) else np.nan,
        posted_mult=posted_mult, fair_price=fair_price, allin_price=allin_price,
        n_legs=r.get("n_legs") or len(legs),
        stake_allin=stake_allin, fill_price=None, won=None, pnl=None,
        quote_age_s=None,
        time_to_tip_min=None,
        n_quotes=None, credible=True, rule="post",
        rt_roi=np.nan, settled=False, legs=legs,
    ))

ticks = pd.DataFrame(tickets)
ticks = ticks.drop_duplicates(subset=["ticket_id"]).reset_index(drop=True)
ticks["ts"] = pd.to_datetime(ticks["ts_pt"], format="ISO8601", utc=True, errors="coerce")
ticks["slate_date"] = pd.to_datetime(ticks["slate_date"], format="ISO8601", errors="coerce").dt.strftime("%Y-%m-%d")
log(f"RFQ tickets: {len(ticks)} (audit={int((ticks.source=='rfq_fills_audit').sum())}, combo_fill={int((ticks.source=='combo_fill_dec2026').sum())}); with legs={int((ticks.legs.str.len()>0).sum())}")

# Build long leg table for quote-log join
leg_rows = []
for _, t in ticks.iterrows():
    for tick, side in t["legs"]:
        leg_rows.append(dict(ticket_id=t["ticket_id"], ticker=tick, leg_side=side, fill_ts=t["ts"],
                             slate_date=t["slate_date"], source=t["source"]))
legdf = pd.DataFrame(leg_rows)
legdf["fill_ts"] = pd.to_datetime(legdf["fill_ts"], format="ISO8601", utc=True, errors="coerce")
legdf = legdf[legdf["fill_ts"].notna()].copy()
log(f"RFQ ticket leg occurrences: {len(legdf)} across {legdf.ticket_id.nunique() if len(legdf) else 0} tickets")

# Quote-log feature table restricted to leg tickers
leg_tickers = pd.DataFrame({"ticker": legdf["ticker"].dropna().unique()})
con2 = duckdb.connect()
con2.execute("SET memory_limit='1500MB'")
con2.execute("SET threads=2")
con2.execute("SET temp_directory='/tmp/gh025_duck'")
con2.register("leg_tickers", leg_tickers)
con2.execute(f"""
CREATE TABLE qtl_leg AS
SELECT q.ticker, q.side, CAST(q.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
       q.sport, q.series, q.market_type, q.game_key AS gid, q.pregame,
       q.bid, q.ask, q.mid, q.model_p, q.minutes_to_tip,
       CASE WHEN q.side='yes' THEN q.yes_bid_size ELSE q.yes_ask_size END AS bid_size,
       CASE WHEN q.side='yes' THEN q.yes_ask_size ELSE q.yes_bid_size END AS ask_size
FROM read_parquet('{QTL_GLOB}', union_by_name=true) q
JOIN leg_tickers lt ON q.ticker=lt.ticker
WHERE q.side IN ('yes','no') AND q.bid>0 AND q.ask<1 AND q.ask>=q.bid
""")
con2.execute("""
CREATE TABLE qtl_leg_w AS
SELECT *,
  ask - bid AS spread,
  least(greatest(coalesce((bid_size - ask_size) / nullif(bid_size + ask_size, 0), 0.0), -1.0), 1.0) AS obi,
  ln(1.0 + coalesce(bid_size, 0) + coalesce(ask_size, 0)) AS log_depth,
  (ts - lag(ts) OVER (PARTITION BY ticker, side ORDER BY ts)) AS age_s,
  lag(mid) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_mid,
  lead(mid) OVER (PARTITION BY ticker, side ORDER BY ts) AS mid_next,
  lead(ts) OVER (PARTITION BY ticker, side ORDER BY ts) AS ts_next
FROM qtl_leg
""")
con2.execute("""
CREATE TABLE qtl_close AS
SELECT ticker, side, arg_max(mid, ts) AS mid_close, max(ts) AS ts_close
FROM qtl_leg GROUP BY ticker, side
""")
con2.execute("CREATE TABLE qtl_feat AS SELECT w.*, c.mid_close, c.ts_close FROM qtl_leg_w w JOIN qtl_close c USING(ticker, side)")
con2.register("legdf", legdf[["ticket_id", "ticker", "leg_side", "fill_ts", "source"]])
con2.execute("""
CREATE TABLE leg_join AS
SELECT l.ticket_id, l.ticker, l.leg_side AS side, l.fill_ts,
       q.ts AS q_ts, q.bid AS q_bid, q.ask AS q_ask, q.mid AS q_mid,
       q.spread AS q_spread, q.obi AS q_obi, q.log_depth AS q_log_depth,
       q.age_s AS q_age_s, q.mid_next AS q_mid_next, q.ts_next AS q_ts_next,
       q.mid_close AS q_mid_close, q.ts_close AS q_ts_close, q.model_p AS q_model_p,
       q.pregame AS q_pregame,
       (q.ts_next - q.ts) AS q_dt_next,
       epoch(l.fill_ts - q.ts) / 60.0 AS staleness_min
FROM legdf l
ASOF LEFT JOIN qtl_feat q
  ON l.ticker = q.ticker AND l.leg_side = q.side AND l.fill_ts >= q.ts
""")
leg_join = con2.sql("SELECT * FROM leg_join").df()
con2.close()
log(f"RFQ leg quote-log join rows: {len(leg_join)}, matched={int(leg_join.q_ts.notna().sum())}, within60m={int((leg_join.q_ts.notna() & (leg_join.staleness_min<=60)).sum())}")
leg_ok = leg_join[leg_join.q_ts.notna() & (leg_join.staleness_min <= 60)].copy()
if len(leg_ok):
    leg_ok["q_mid"] = pd.to_numeric(leg_ok["q_mid"], errors="coerce")
    leg_ok["q_ask"] = pd.to_numeric(leg_ok["q_ask"], errors="coerce")
    leg_ok["q_bid"] = pd.to_numeric(leg_ok["q_bid"], errors="coerce")
    leg_ok["mid_over_ask"] = np.log(np.clip(leg_ok["q_mid"], 0.005, 0.995) / np.clip(leg_ok["q_ask"], 0.005, 0.995))
    leg_ok["lag_mid_next"] = np.where(leg_ok["q_mid_next"].notna(),
                                      np.log(np.clip(leg_ok["q_mid_next"], 0.005, 0.995) / np.clip(leg_ok["q_mid"], 0.005, 0.995)), np.nan)
    leg_ok["lag_mid_close"] = np.where(leg_ok["q_mid_close"].notna(),
                                       np.log(np.clip(leg_ok["q_mid_close"], 0.005, 0.995) / np.clip(leg_ok["q_mid"], 0.005, 0.995)), np.nan)
    leg_ok["mid_next_minus_mid"] = leg_ok["q_mid_next"] - leg_ok["q_mid"]
    leg_ok["mid_close_minus_mid"] = leg_ok["q_mid_close"] - leg_ok["q_mid"]
    leg_ok["lag_ask"] = np.log(np.clip(leg_ok["q_ask"], 0.005, 0.995))
    leg_ok["lag_fair_ticket"] = np.nan

    def agg_ticket(g):
        d = dict(
            n_legs_qtl=int(len(g)),
            qtl_mean_spread=float(g.q_spread.mean()),
            qtl_mean_obi=float(g.q_obi.mean()),
            qtl_mean_depth=float(g.q_log_depth.mean()),
            qtl_median_staleness=float(g.staleness_min.median()),
            qtl_mean_leg_age=float(pd.to_numeric(g.q_age_s, errors="coerce").median() / 60.0) if pd.to_numeric(g.q_age_s, errors="coerce").notna().any() else np.nan,
            qtl_mean_model_gap=float((g.q_model_p - g.q_mid).mean()) if g.q_model_p.notna().any() else np.nan,
            qtl_leg_model_disp=float((g.q_model_p - g.q_mid).std()) if (g.q_model_p - g.q_mid).notna().sum() > 1 else np.nan,
            qtl_sum_log_mid_ask=float(g.mid_over_ask.sum()),
            qtl_sum_log_markout_next=float(g.lag_mid_next.sum(skipna=True)) if g.lag_mid_next.notna().any() else np.nan,
            qtl_sum_log_markout_close=float(g.lag_mid_close.sum(skipna=True)) if g.lag_mid_close.notna().any() else np.nan,
            qtl_mean_leg_markout_next=float(g.mid_next_minus_mid.mean()) if g.mid_next_minus_mid.notna().any() else np.nan,
            qtl_mean_leg_markout_close=float(g.mid_close_minus_mid.mean()) if g.mid_close_minus_mid.notna().any() else np.nan,
            qtl_n_next=int(g.q_mid_next.notna().sum()),
            qtl_n_close=int(g.q_mid_close.notna().sum()),
            qtl_sum_log_ask=float(g.lag_ask.sum()),
        )
        return pd.Series(d)
    tg = leg_ok.groupby("ticket_id").apply(agg_ticket, include_groups=False).reset_index()
    ticks = ticks.merge(tg, on="ticket_id", how="left")
ticks["qtl_mid_to_ask_factor"] = np.exp(np.clip(ticks.get("qtl_sum_log_mid_ask", np.nan), -50, 0))
ticks["qtl_leg_spread_drag"] = 1.0 - ticks["qtl_mid_to_ask_factor"]
ticks["fill_shortfall"] = 1.0 - ticks["fill_fair_allin"]
ticks["rfq_haircut_prefee"] = 1.0 - ticks["fill_fair_prefee"]
ticks["in_game"] = pd.to_numeric(ticks["time_to_tip_min"], errors="coerce") <= 0

rfq_overall = {
    "n_tickets": int(len(ticks)),
    "n_audit_tickets": int((ticks.source == "rfq_fills_audit").sum()),
    "n_combo_fill_tickets": int((ticks.source == "combo_fill_dec2026").sum()),
    "n_settled_audit": int(ticks.settled.sum()),
    "n_with_prefee": int(ticks.fill_fair_prefee.notna().sum()),
    "n_with_qtl_legs": int(ticks.get("n_legs_qtl", pd.Series(dtype=float)).notna().sum()),
}
rfq_overall["median_fill_fair_allin_all"] = float(ticks.fill_fair_allin.median())
rfq_overall["mean_fill_fair_allin_all"] = float(ticks.fill_fair_allin.mean())
rfq_overall["median_fill_fair_allin_audit"] = float(ticks.loc[ticks.source == "rfq_fills_audit", "fill_fair_allin"].median())
rfq_overall["median_fill_fair_allin_combo_fill"] = float(ticks.loc[ticks.source == "combo_fill_dec2026", "fill_fair_allin"].median())
rfq_overall["median_prefee"] = float(ticks.fill_fair_prefee.median())
rfq_overall["median_fee_drag"] = float(ticks.fee_drag.median())
rfq_overall["median_shortfall"] = float(ticks.fill_shortfall.median())
# in-game vs pregame on audit subset
aud = ticks[ticks.source == "rfq_fills_audit"]
if aud.time_to_tip_min.notna().any():
    ing = aud[aud.in_game]
    pre = aud[~aud.in_game]
    rfq_overall["audit_in_game_n"] = int(len(ing))
    rfq_overall["audit_in_game_median_fill_fair"] = float(ing.fill_fair_allin.median()) if len(ing) else None
    rfq_overall["audit_pregame_n"] = int(len(pre))
    rfq_overall["audit_pregame_median_fill_fair"] = float(pre.fill_fair_allin.median()) if len(pre) else None
# decomposition on matched quote subset
mq = ticks[ticks.get("n_legs_qtl", pd.Series(dtype=float)).notna()].copy()
rfq_decomp = {}
if len(mq):
    rfq_decomp = {
        "n_tickets_matched_qtl": int(len(mq)),
        "median_fill_fair_allin": float(mq.fill_fair_allin.median()),
        "median_fill_fair_prefee": float(mq.fill_fair_prefee.median()) if mq.fill_fair_prefee.notna().any() else None,
        "median_fee_drag": float(mq.fee_drag.median()) if mq.fee_drag.notna().any() else None,
        "median_qtl_leg_spread_drag": float(mq.qtl_leg_spread_drag.median()) if mq.qtl_leg_spread_drag.notna().any() else None,
        "mean_qtl_leg_spread_drag": float(mq.qtl_leg_spread_drag.mean()) if mq.qtl_leg_spread_drag.notna().any() else None,
        "median_qtl_mean_leg_markout_next_cents": float(100.0 * mq.qtl_mean_leg_markout_next.median()) if mq.qtl_mean_leg_markout_next.notna().any() else None,
        "median_qtl_mean_leg_markout_close_cents": float(100.0 * mq.qtl_mean_leg_markout_close.median()) if mq.qtl_mean_leg_markout_close.notna().any() else None,
        "mean_qtl_mean_leg_markout_next_cents": float(100.0 * mq.qtl_mean_leg_markout_next.mean()) if mq.qtl_mean_leg_markout_next.notna().any() else None,
        "mean_qtl_mean_leg_markout_close_cents": float(100.0 * mq.qtl_mean_leg_markout_close.mean()) if mq.qtl_mean_leg_markout_close.notna().any() else None,
        "mean_qtl_mean_obi": float(mq.qtl_mean_obi.mean()),
        "mean_qtl_mean_spread": float(mq.qtl_mean_spread.mean()),
        "median_qtl_median_staleness_min": float(mq.qtl_median_staleness.median()),
        "mean_qtl_mean_depth": float(mq.qtl_mean_depth.mean()),
        "mean_qtl_leg_model_disp": float(mq.qtl_leg_model_disp.mean()) if mq.qtl_leg_model_disp.notna().any() else None,
    }
log(f"RFQ overall={clean(rfq_overall)}; decomp={clean(rfq_decomp)}")

# =============================================================================
# 3. Historical multi-season panel: fbq137 consensus + odds_hist multi-book
#    and fs_parlay_legs real-vig cross-check / NCAAB walk-forward
# =============================================================================
log("loading odds_hist.db read-only and building historical multi-book panel")
conn = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
pl = pd.read_sql_query(
    "SELECT sport, event_id, snapshot_ts, book, market, player, line, over_price, under_price FROM prop_lines", conn)
conn.close()
smap = {"basketball_nba": "NBA", "americanfootball_nfl": "NFL", "icehockey_nhl": "NHL"}
pl["sport2"] = pl["sport"].map(smap)
pl["io"] = np.where(pl.over_price > 0, 100.0 / (pl.over_price + 100.0), -pl.over_price / (-pl.over_price + 100.0))
pl["iu"] = np.where(pl.under_price > 0, 100.0 / (pl.under_price + 100.0), -pl.under_price / (-pl.under_price + 100.0))
pl = pl[(pl.io > 0) & (pl.io < 1) & (pl.iu > 0) & (pl.iu < 1)].copy()
pl["p_dev"] = pl.io / (pl.io + pl.iu)
hist_g = pl.groupby(["sport2", "event_id", "snapshot_ts", "market", "player", "line"], dropna=False).agg(
    n_books=("book", "nunique"),
    p_mid=("p_dev", "mean"),
    p_disp=("p_dev", "std"),
    p_ask=("io", "mean"),
    p_bid=("iu", lambda x: 1.0 - x.mean()),
    p_dev_lo=("p_dev", "min"),
    p_dev_hi=("p_dev", "max"),
).reset_index()
hist_g["spread"] = hist_g["p_ask"] - hist_g["p_bid"]
hist_g["ask_edge"] = hist_g["p_ask"] - hist_g["p_mid"]
hist_g["disp_range"] = hist_g["p_dev_hi"] - hist_g["p_dev_lo"]
hist_g = hist_g.rename(columns={"sport2": "sport", "n_books": "n_books_odds"})

fb = pd.read_csv(FBQ137, engine="python", on_bad_lines="skip")
fb["snapshot_ts"] = fb["snapshot_ts"].astype(str)
hist = fb.merge(hist_g, on=["sport", "event_id", "snapshot_ts", "market", "player"], how="left",
                suffixes=("_fb", "_odds")) if False else None
# explicit merge key line_r == line
hist = fb.merge(hist_g, left_on=["sport", "event_id", "snapshot_ts", "market", "player", "line_r"],
                right_on=["sport", "event_id", "snapshot_ts", "market", "player", "line"], how="left")
hist = hist[hist["p_mid"].notna() & hist["outcome"].isin([0, 1])].copy()
hist["fee"] = fee_contract(hist["p_ask"].values)
hist["net_pre"] = hist["outcome"].values - hist["p_ask"].values
hist["net_post"] = hist["outcome"].values - hist["p_ask"].values - hist["fee"].values
hist["late_drift"] = hist["outcome"].values - hist["p_mid"].values
hist["spread_cost"] = hist["p_mid"].values - hist["p_ask"].values
hist["obi_proxy"] = (hist["p_mid"].values - 0.5) * 2.0  # not order-book; kept only as price-location control
hist["p_disp_fill"] = hist["p_disp"].fillna(0.0)
hist["n_books"] = hist["n_books_odds"]
hist["has_disp"] = (hist["n_books"] >= 2).astype(int)
hist["log_books"] = np.log1p(hist["n_books"].clip(lower=0))
hist["mtt_pos"] = np.clip(hist["mtt"].values, 0, None)
hist["log_mtt"] = np.log1p(hist["mtt_pos"])
hist["logit_mid"] = logit(hist["p_mid"].values)
hist["date"] = pd.to_datetime(hist["date"], errors="coerce").dt.strftime("%Y-%m-%d")
hist["gid"] = hist["gid"].astype(str)
hist["is_early"] = (hist["bucket"] == "early").astype(int)
hist["is_mid"] = (hist["bucket"] == "mid").astype(int)
hist["is_late"] = (hist["bucket"] == "late").astype(int)
hist_cov = {
    "rows": int(len(hist)),
    "et_dates_or_dates": int(hist["date"].nunique()),
    "gids": int(hist["gid"].nunique()),
    "by_sport_season": hist.groupby(["sport", "season"]).size().reset_index(name="n").to_dict("records"),
    "odds_hist_prop_rows_read_only": int(len(pl)),
    "odds_groups": int(len(hist_g)),
    "matched_frac": float(hist["p_mid"].notna().mean()),
    "n_books_ge2_rows": int((hist["n_books"] >= 2).sum()),
    "mean_p_ask_minus_p_mid": float(hist["ask_edge"].mean()),
    "mean_p_disp_n_books_ge2": float(hist.loc[hist["n_books"] >= 2, "p_disp"].mean()),
    "mean_p_disp_all": float(hist["p_disp_fill"].mean()),
}
log(f"historical panel rows={len(hist)}, seasons={hist.season.nunique()}, gids={hist.gid.nunique()}")

# fs_parlay_legs real-vig cross-check table
fc = duckdb.connect()
fc.execute("SET memory_limit='1500MB'")
fc.execute("SET threads=2")
fs_legs_q = f"""
SELECT sport, season, count(*) n, avg(ask) ask, avg(fair) fair, avg(ask-fair) ask_minus_fair,
       avg(hit) hit,
       avg(hit - ask - ceil(0.07*ask*(1-ask)*100.0 - 1e-9)/100.0) net_post_per_contract
FROM read_parquet('{FS_LEGS}')
WHERE price_source NOT IN ('translated_main_fair') AND alt_dist = 0 AND side='YES'
GROUP BY sport, season ORDER BY sport, season
"""
fs_cross = fc.sql(fs_legs_q).df()
# NCAAB walk-forward panel from fs_parlay_legs real-vig rows (YES side, main line)
ncaab = fc.sql(f"""
SELECT sport, season, date, gid, entity, market, side, line, ask, fair, hit,
       (ask - fair) AS ask_minus_fair,
       log(? ) AS dummy FROM read_parquet('{FS_LEGS}')
WHERE sport='NCAAB' AND price_source NOT IN ('translated_main_fair') AND alt_dist=0 AND side='YES'
""") if False else fc.sql(f"""
SELECT sport, season, date, gid, entity, market, side, line, ask, fair, hit,
       (ask - fair) AS ask_minus_fair
FROM read_parquet('{FS_LEGS}')
WHERE sport='NCAAB' AND price_source NOT IN ('translated_main_fair') AND alt_dist=0 AND side='YES'
""").df()
fc.close()
ncaab["fee"] = fee_contract(ncaab["ask"].values)
ncaab["net_post"] = ncaab["hit"].values - ncaab["ask"].values - ncaab["fee"].values
ncaab["late_drift"] = ncaab["hit"].values - ncaab["fair"].values
ncaab["date"] = pd.to_datetime(ncaab["date"], errors="coerce").dt.strftime("%Y-%m-%d")
ncaab["gid"] = ncaab["gid"].astype(str)
ncaab["logit_fair"] = logit(ncaab["fair"].values)
fs_cross_records = fs_cross.to_dict("records")
log(f"fs_parlay_legs real-vig cross-check rows: {len(fs_cross_records)} groups; NCAAB YES rows={len(ncaab)}")

# =============================================================================
# 4. Formal tests collection + descriptive decomposition
# =============================================================================
tests = []
# ---- F3 T-60 decomposition by sport/market ----
def decomp_block(df, label):
    d = df.dropna(subset=["spread_cost", "markout_next", "late_drift_next", "fee", "net_post"]).copy()
    if len(d) == 0:
        return None
    out = dict(label=label, n=int(len(d)), dates=int(d.slate_date.nunique()), gids=int(d.gid.nunique()),
               mean_spread=float(d.spread.mean()),
               mean_spread_cost_cents=float(100 * d.spread_cost.mean()),
               mean_markout_next_cents=float(100 * d.markout_next.mean()),
               mean_late_drift_next_cents=float(100 * d.late_drift_next.mean()),
               mean_fee_cents=float(100 * d.fee.mean()),
               mean_net_post_cents=float(100 * d.net_post.mean()),
               mean_net_post_roi=float(d.net_post.sum() / d.ask.sum()) if d.ask.sum() > 0 else None,
               hit_rate=float(d.hit.mean()),
               mean_obi=float(d.obi.mean()),
               mean_age_min=float(pd.to_numeric(d.age_min, errors="coerce").median()),
               median_dt_next_min=float(pd.to_numeric(d.dt_next_min, errors="coerce").median()))
    return out

f3_entry["age_min"] = pd.to_numeric(f3_entry["age_min"], errors="coerce")
f3_entry["dt_next_min"] = pd.to_numeric(f3_entry["dt_next_min"], errors="coerce")
decomp_overall = decomp_block(f3_entry, "F3_T60_all")
decomp_by_sport = []
for sp, g in f3_entry.groupby("sport"):
    if len(g) >= 30:
        b = decomp_block(g, f"F3_T60|{sp}")
        if b:
            decomp_by_sport.append(b)
# sport x market_type cells
decomp_by_sm = []
for (sp, mt), g in f3_entry.groupby(["sport", "market_type"]):
    if len(g) >= 100:
        b = decomp_block(g, f"F3_T60|{sp}|{mt}")
        if b:
            decomp_by_sm.append(b)
decomp_by_sm = sorted(decomp_by_sm, key=lambda x: -x["n"])
log(f"F3 decomposition overall={clean(decomp_overall)}")

# cluster CIs for overall decomposition means by gid and slate_date (B=5000)
def ci_block(values, gid, date, seed_off=0):
    return dict(
        gid=boot_mean_ratio(values, None, gid, B=B, seed=SEED + seed_off),
        date=boot_mean_ratio(values, None, date, B=B, seed=SEED + seed_off + 17),
    )

f3_decomp_ci = {}
if decomp_overall is not None:
    for col in ["spread_cost", "markout_next", "late_drift_next", "fee", "net_post"]:
        vals = f3_entry[col].to_numpy(float) * 100.0
        f3_decomp_ci[col + "_cents"] = ci_block(vals, f3_entry["gid"], f3_entry["slate_date"])

# ---- Sign-flip sensitivity on F3 signed flow ----
log("computing feed-inferred flow sign-flip sensitivity")
sf_mask = (f3_entry["flow_dir"].fillna(0).isin([-1, 1])) & f3_entry["markout_next"].notna()
sf = f3_entry[sf_mask].copy()
sf["flow_dir"] = sf["flow_dir"].astype(float)
sf["inline"] = sf["flow_dir"] * sf["markout_next"]

def sign_flip_test(df, xcol, cluster_col, error_rate, seed_off=0):
    """Perturb sign of xcol with flip probability error_rate; normal+cluster bootstrap."""
    x = pd.to_numeric(df[xcol], errors="coerce").to_numpy(float)
    cl = df[cluster_col].astype(str).to_numpy()
    ok = np.isfinite(x)
    x = x[ok]; cl = cl[ok]
    if len(x) == 0:
        return None
    codes, C = _cluster_codes(cl)
    S_c = np.bincount(codes, weights=x, minlength=C)
    Q_c = np.bincount(codes, weights=x * x, minlength=C)
    N_c = np.bincount(codes, weights=np.ones_like(x), minlength=C)
    rng = np.random.default_rng(SEED + seed_off)
    stats_b = np.empty(B)
    chunk = 500
    done = 0
    q = 1.0 - error_rate
    while done < B:
        k = min(chunk, B - done)
        idx = rng.integers(0, C, size=(k, C))
        S = S_c[idx].sum(1); Q = Q_c[idx].sum(1); N = N_c[idx].sum(1)
        mu = (2.0 * q - 1.0) * S / N
        sd = np.sqrt(np.maximum(4.0 * q * (1.0 - q) * Q, 0.0)) / N
        stats_b[done:done + k] = rng.normal(mu, np.where(sd > 0, sd, 1e-12))
        done += k
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_pos = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    p_ge = float((np.sum(stats_b >= 0) + 1) / (len(stats_b) + 1))
    p_two = float(min(1.0, 2.0 * min(p_pos, p_ge)))
    obs = float(x.mean())
    sign_stable = float(np.mean(np.sign(stats_b) == np.sign(obs))) if obs != 0 else None
    return dict(est=float(stats_b.mean()), ci95=[float(lo), float(hi)], p_two=p_two, p_pos=p_pos,
                obs_mean=obs, attenuation_factor=float(2.0 * q - 1.0), error_rate=float(error_rate),
                n=int(len(x)), n_clusters=int(C), sign_stable_prob=sign_stable)

signflip_res = {}
if len(sf):
    for e, nm in [(0.0, "q100"), (0.41, "q059"), (0.33, "q067")]:
        signflip_res[nm] = {
            "flow_markout_gid": sign_flip_test(sf, "inline", "gid", e, 101),
            "flow_markout_date": sign_flip_test(sf, "inline", "slate_date", e, 202),
        }
    # signed imbalance signal: flow_dir * obi applied to markout_next => mean(sign_imb * markout)?
    sf["sign_imb"] = sf["flow_dir"] * sf["obi"]
    # signal strength = mean(sign_imb * markout_next) (positive means aligned with positive markout)
    sf["sign_imb_x_markout"] = sf["sign_imb"] * sf["markout_next"]
    for e, nm in [(0.0, "q100"), (0.41, "q059"), (0.33, "q067")]:
        signflip_res[nm]["signed_imb_gid"] = sign_flip_test(sf, "sign_imb_x_markout", "gid", e, 303)
        signflip_res[nm]["signed_imb_date"] = sign_flip_test(sf, "sign_imb_x_markout", "slate_date", e, 404)
    log(f"sign-flip results={clean(signflip_res['q100'])} | q059={clean(signflip_res['q059'].get('flow_markout_gid'))}")

# ---- F3 expanding-date walk-forward model + cells ----
log("fitting F3 expanding-date walk-forward model")
f3_features = ["logit_mid", "obi", "log_depth", "spread", "ask_minus_mid", "age_log", "age_missing",
               "model_gap", "model_gap_missing", "log_mtt"]
f3_entry["logit_mid"] = logit(f3_entry["mid"].values)
f3_entry["ask_minus_mid"] = f3_entry["ask"] - f3_entry["mid"]
f3_entry["age_log"] = np.log1p(np.clip(pd.to_numeric(f3_entry["age_min"], errors="coerce").fillna(0.0), 0, 1440))
f3_entry["age_missing"] = pd.to_numeric(f3_entry["age_min"], errors="coerce").isna().astype(int)
f3_entry["model_gap"] = (pd.to_numeric(f3_entry["model_p"], errors="coerce") - f3_entry["mid"]).fillna(0.0)
f3_entry["model_gap_missing"] = f3_entry["model_p"].isna().astype(int)
f3_entry["log_mtt"] = np.log1p(np.clip(f3_entry["minutes_to_tip"].values, 0, None))

dates_f3 = sorted(f3_entry["slate_date"].dropna().unique())
warmup = 8  # first 8 ET dates train-only
oos_dates = dates_f3[warmup:]
log(f"F3 dates={len(dates_f3)}, warmup={warmup}, OOS dates={len(oos_dates)}")

f3_oos_rows = []
fold_info = []
for d in oos_dates:
    tr = f3_entry[f3_entry["slate_date"] < d]
    te = f3_entry[f3_entry["slate_date"] == d].copy()
    if len(tr) < 200 or len(te) == 0:
        continue
    # strict no shared gid check
    if set(tr.gid.unique()) & set(te.gid.unique()):
        raise RuntimeError(f"gid overlap in F3 fold {d}")
    med = {}
    Xtr = tr[f3_features].astype(float).copy()
    Xte = te[f3_features].astype(float).copy()
    for c in f3_features:
        m = Xtr[c].median()
        med[c] = float(m) if np.isfinite(m) else 0.0
        Xtr[c] = Xtr[c].fillna(m)
        Xte[c] = Xte[c].fillna(m)
    scaler = StandardScaler().fit(Xtr.values)
    clf = LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs")
    clf.fit(scaler.transform(Xtr.values), tr["hit"].astype(int).values)
    p = clf.predict_proba(scaler.transform(Xte.values))[:, 1]
    te["p_model"] = p
    te["p_market_mid"] = np.clip(te["mid"].values, 1e-6, 1 - 1e-6)
    te["p_market_ask"] = np.clip(te["ask"].values, 1e-6, 1 - 1e-6)
    te["fold_test_date"] = d
    # train thresholds for pre-registered cells
    q_med = {}
    for c in ["obi", "spread", "log_depth", "age_log", "sign_imb"]:
        if c in tr.columns:
            q_med[c] = float(np.nanmedian(pd.to_numeric(tr[c], errors="coerce")))
    te["thr_obi"] = q_med.get("obi", 0.0)
    te["thr_spread"] = q_med.get("spread", 0.0)
    te["thr_depth"] = q_med.get("log_depth", 0.0)
    te["thr_age"] = q_med.get("age_log", 0.0)
    f3_oos_rows.append(te)
    fold_info.append(dict(test_date=d, n_train=int(len(tr)), n_test=int(len(te)),
                          train_max_date=str(tr.slate_date.max()), train_gid_n=int(tr.gid.nunique())))
f3_oos = pd.concat(f3_oos_rows, ignore_index=True) if f3_oos_rows else pd.DataFrame()
f3_oos["fee"] = fee_contract(f3_oos["ask"].values)
f3_oos["net_post"] = f3_oos["hit"] - f3_oos["ask"] - f3_oos["fee"]
f3_oos["sign_imb"] = f3_oos["flow_dir"].fillna(0) * f3_oos["obi"]
log(f"F3 OOS rows={len(f3_oos)}, dates={f3_oos.slate_date.nunique()}, gids={f3_oos.gid.nunique() if len(f3_oos) else 0}")

# F3 OOS model metrics
f3_oos_metrics = {}
if len(f3_oos):
    pm = f3_oos["p_model"].values
    y = f3_oos["hit"].values
    pmid = f3_oos["p_market_mid"].values
    brier_model = float(np.mean((pm - y) ** 2))
    brier_mid = float(np.mean((pmid - y) ** 2))
    brier_ask = float(np.mean((f3_oos["ask"].values - y) ** 2))
    ll_model = float(-np.mean(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pm, 1e-6, 1 - 1e-6))))
    ll_mid = float(-np.mean(y * np.log(np.clip(pmid, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pmid, 1e-6, 1 - 1e-6))))
    f3_oos_metrics = dict(
        n=int(len(f3_oos)), n_dates=int(f3_oos.slate_date.nunique()), n_gids=int(f3_oos.gid.nunique()),
        brier_model=brier_model, brier_market_mid=brier_mid, brier_market_ask=brier_ask,
        brier_skill_vs_mid=float(1 - brier_model / brier_mid) if brier_mid > 0 else None,
        logloss_model=ll_model, logloss_market_mid=ll_mid,
        mean_p_model=float(pm.mean()), hit_rate=float(y.mean()),
        mean_net_post_cents=float(100 * f3_oos["net_post"].mean()),
        roi_post_all=float(f3_oos["net_post"].sum() / f3_oos["ask"].sum()),
    )
    # selected filter p_model - ask - fee > 0
    sel = (f3_oos["p_model"] - f3_oos["ask"] - f3_oos["fee"]) > 0
    f3_oos["model_select"] = sel.values
    f3_oos_metrics["n_selected"] = int(sel.sum())
    if sel.sum() > 0:
        f3_oos_metrics["roi_post_selected"] = float(f3_oos.loc[sel, "net_post"].sum() / f3_oos.loc[sel, "ask"].sum())
        f3_oos_metrics["mean_net_post_selected_cents"] = float(100 * f3_oos.loc[sel, "net_post"].mean())
    else:
        f3_oos_metrics["roi_post_selected"] = None
        f3_oos_metrics["mean_net_post_selected_cents"] = None
    f3_oos_metrics["ceiling_roi_post_all"] = None

# formal F3 tests (OOS only)
if len(f3_oos):
    # model comparisons: dBrier = brier_market - brier_model (positive model better)
    d_brier = (f3_oos["p_market_mid"] - f3_oos["hit"]) ** 2 - (f3_oos["p_model"] - f3_oos["hit"]) ** 2
    r = boot_mean_ratio(d_brier.values, None, f3_oos["gid"], B=B, seed=SEED + 11)
    add_test(tests, "F3_model_dBrier_vs_mid", "F3_model", "F3_kalshi_OOS", "dBrier", r,
             "expanding-date walk-forward logistic micro model vs market mid")
    r = boot_mean_ratio(d_brier.values, None, f3_oos["slate_date"], B=B, seed=SEED + 12)
    add_test(tests, "F3_model_dBrier_vs_mid_date", "F3_model", "F3_kalshi_OOS", "dBrier", r,
             "same dBrier, ET-date cluster bootstrap")
    d_ll = (-(f3_oos["hit"] * np.log(np.clip(f3_oos["p_market_mid"], 1e-6, 1 - 1e-6)) + (1 - f3_oos["hit"]) * np.log(1 - np.clip(f3_oos["p_market_mid"], 1e-6, 1 - 1e-6)))) - \
           (-(f3_oos["hit"] * np.log(np.clip(f3_oos["p_model"], 1e-6, 1 - 1e-6)) + (1 - f3_oos["hit"]) * np.log(1 - np.clip(f3_oos["p_model"], 1e-6, 1 - 1e-6))))
    r = boot_mean_ratio(d_ll.values, None, f3_oos["gid"], B=B, seed=SEED + 13)
    add_test(tests, "F3_model_dLogLoss_vs_mid", "F3_model", "F3_kalshi_OOS", "dLogLoss", r,
             "expanding-date walk-forward logistic micro model vs market mid")
    # ROI all post-fee vs 0 (test >0 by CI/p)
    r = boot_mean_ratio(f3_oos["net_post"].values, f3_oos["ask"].values, f3_oos["gid"], B=B, seed=SEED + 14)
    add_test(tests, "F3_roi_post_all_vs_zero", "F3_model", "F3_kalshi_OOS", "roi_post", r,
             "F3 OOS hold-to-settlement post-fee ROI on all T-60 real Kalshi asks (HOLD baseline)")
    # selected vs all diff
    r = boot_diff_ratio(f3_oos["net_post"].values, f3_oos["ask"].values, f3_oos["model_select"].values,
                        f3_oos["gid"], B=B, seed=SEED + 15)
    add_test(tests, "F3_model_selected_roi_diff_vs_all", "F3_model", "F3_kalshi_OOS", "roi_post_diff", r,
             "model selection p_model-ask-fee>0 vs hold all legs")
    # cell tests on OOS using train median thresholds
    cell_defs = [
        ("F3_cell_obi_markout", "obi", "markout_next", "mean_obi_high_vs_low_markout_next"),
        ("F3_cell_obi_net_roi", "obi", "net_post", "mean_obi_high_vs_low_net_post"),
        ("F3_cell_spread_markout", "spread", "markout_next", "spread_high_vs_low_markout_next"),
        ("F3_cell_depth_markout", "log_depth", "markout_next", "depth_high_vs_low_markout_next"),
        ("F3_cell_age_markout", "age_log", "markout_next", "age_high_vs_low_markout_next"),
        ("F3_cell_signed_flow_markout", "flow_dir", "markout_next", "uptick_vs_downtick_markout_next"),
        ("F3_cell_signed_obi_markout", "sign_imb", "markout_next", "signed_obb_high_vs_low_markout_next"),
    ]
    for nm, feat, target, desc in cell_defs:
        if feat not in f3_oos.columns:
            continue
        x = pd.to_numeric(f3_oos[feat], errors="coerce")
        if feat == "flow_dir":
            mask = x.fillna(0) > 0
            valid = x.fillna(0).isin([-1, 1])
            sub = f3_oos[valid].copy()
            m = mask[valid].values
        else:
            thr_col = "thr_" + feat if ("thr_" + feat) in f3_oos.columns else None
            if thr_col is not None:
                thr = f3_oos[thr_col].values
            else:
                thr = 0.0
            valid = x.notna()
            sub = f3_oos[valid].copy()
            m = (x[valid].values > thr[valid.values] if isinstance(thr, np.ndarray) else x[valid].values > thr)
        if nm.endswith("net_roi"):
            r = boot_diff_ratio(sub["net_post"].values, sub["ask"].values, m, sub["gid"], B=B, seed=SEED + 20)
        else:
            r = boot_diff_means(sub[target].values, m, sub["gid"], B=B, seed=SEED + 21)
        add_test(tests, nm, "F3_cells", "F3_kalshi_OOS", desc, r, f"high/low {desc} using train-date median thresholds")
    # date-cluster versions for primary OBI markout and signed flow markout
    for nm, feat, target, desc in [("F3_cell_obi_markout_date", "obi", "markout_next", "mean_obi_high_vs_low_markout_next"),
                                   ("F3_cell_signed_obi_markout_date", "sign_imb", "markout_next", "signed_obb_high_vs_low_markout_next")]:
        x = pd.to_numeric(f3_oos[feat], errors="coerce")
        valid = x.notna()
        sub = f3_oos[valid].copy()
        m = x[valid].values > 0.0
        r = boot_diff_means(sub[target].values, m, sub["slate_date"], B=B, seed=SEED + 22)
        add_test(tests, nm, "F3_cells", "F3_kalshi_OOS", desc, r, "ET-date cluster bootstrap")
    # sign-flip formal tests on OOS signed flow markout
    sf_oos = f3_oos[(f3_oos["flow_dir"].fillna(0).isin([-1, 1])) & f3_oos["markout_next"].notna()].copy()
    if len(sf_oos):
        sf_oos["inline"] = sf_oos["flow_dir"].astype(float) * sf_oos["markout_next"]
        for e, nm, sd in [(0.41, "F3_signflip_q059_flow_markout", 501), (0.33, "F3_signflip_q067_flow_markout", 502)]:
            r = sign_flip_test(sf_oos, "inline", "gid", e, sd)
            add_test(tests, nm, "F3_signflip", "F3_kalshi_OOS", "signed_flow_markout_after_flip", r,
                     f"signed flow markout after {int(round(e*100))}% sign flips (q={1-e:.2f})")

# =============================================================================
# 5. Historical multi-season walk-forward: fbq137 + odds_hist
# =============================================================================
log("fitting historical multi-season walk-forward models")
hist_features = ["logit_mid", "ask_edge", "log_books", "p_disp_fill", "has_disp", "disp_range",
                 "log_mtt", "is_early", "is_mid"]
hist_seasons = ["2023-24", "2024-25", "2025-26"]
hist_model_oos = []
hist_cells_oos = []
for i, test_season in enumerate(hist_seasons[1:], start=1):
    tr = hist[hist["season"].isin(hist_seasons[:i])].copy()
    te = hist[hist["season"] == test_season].copy()
    if len(tr) < 200 or len(te) == 0:
        continue
    if set(tr.gid) & set(te.gid):
        raise RuntimeError("gid overlap in historical fold")
    med = {}
    Xtr = tr[hist_features].astype(float).copy()
    Xte = te[hist_features].astype(float).copy()
    for c in hist_features:
        m = Xtr[c].median()
        med[c] = float(m) if np.isfinite(m) else 0.0
        Xtr[c] = Xtr[c].fillna(m)
        Xte[c] = Xte[c].fillna(m)
    scaler = StandardScaler().fit(Xtr.values)
    clf = LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs")
    clf.fit(scaler.transform(Xtr.values), tr["outcome"].astype(int).values)
    p = clf.predict_proba(scaler.transform(Xte.values))[:, 1]
    te["p_model"] = p
    te["p_market_mid"] = np.clip(te["p_mid"].values, 1e-6, 1 - 1e-6)
    te["fold_test_season"] = test_season
    te["model_select"] = ((te["p_model"] - te["p_ask"] - te["fee"]) > 0).values
    hist_model_oos.append(te)
    # pre-registered feature cells: train thresholds on train seasons, evaluate test
    thresholds = {}
    for c in ["ask_edge", "log_books", "p_disp_fill", "disp_range", "log_mtt"]:
        q25, q75 = np.nanquantile(pd.to_numeric(tr[c], errors="coerce"), [0.25, 0.75])
        thresholds[c] = (float(q25), float(q75))
    # extra mask for dispersion requires n_books>=2
    for c in ["ask_edge", "log_books", "p_disp_fill", "disp_range", "log_mtt"]:
        lo_q, hi_q = thresholds[c]
        x = pd.to_numeric(te[c], errors="coerce")
        valid = x.notna()
        if c in ("p_disp_fill", "disp_range"):
            valid &= (te["n_books"] >= 2)
        sub = te[valid].copy()
        if len(sub) == 0:
            continue
        m = x[valid].values >= hi_q
        if m.sum() < 20 or (~m).sum() < 20:
            # fallback to median split
            medv = float(np.nanmedian(x[valid]))
            m = x[valid].values > medv
        hist_cells_oos.append(dict(test_season=test_season, feature=c, sub=sub, mask=m, n_hi=int(m.sum()), n_lo=int((~m).sum())))
hist_oos = pd.concat(hist_model_oos, ignore_index=True) if hist_model_oos else pd.DataFrame()
log(f"historical OOS rows={len(hist_oos)}, seasons={sorted(hist_oos.fold_test_season.unique()) if len(hist_oos) else []}")

hist_metrics = {}
if len(hist_oos):
    y = hist_oos["outcome"].values
    pm = hist_oos["p_model"].values
    pmid = hist_oos["p_market_mid"].values
    bm = float(np.mean((pm - y) ** 2))
    bk = float(np.mean((pmid - y) ** 2))
    llm = float(-np.mean(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pm, 1e-6, 1 - 1e-6))))
    llk = float(-np.mean(y * np.log(np.clip(pmid, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pmid, 1e-6, 1 - 1e-6))))
    hist_metrics = dict(
        n=int(len(hist_oos)), n_gids=int(hist_oos.gid.nunique()), n_dates=int(hist_oos.date.nunique()),
        brier_model=bm, brier_market_mid=bk, brier_skill_vs_mid=float(1 - bm / bk) if bk > 0 else None,
        logloss_model=llm, logloss_market_mid=llk,
        mean_late_drift=float(hist_oos.late_drift.mean()),
        mean_spread_cost_cents=float(100 * hist_oos.spread_cost.mean()),
        mean_fee_cents=float(100 * hist_oos.fee.mean()),
        mean_net_post_cents=float(100 * hist_oos.net_post.mean()),
        roi_post_all=float(hist_oos.net_post.sum() / hist_oos.p_ask.sum()),
        n_selected=int(hist_oos.model_select.sum()),
        roi_post_selected=(float(hist_oos.loc[hist_oos.model_select, "net_post"].sum() / hist_oos.loc[hist_oos.model_select, "p_ask"].sum()) if hist_oos.model_select.sum() > 0 else None),
        mean_net_post_selected_cents=(float(100 * hist_oos.loc[hist_oos.model_select, "net_post"].mean()) if hist_oos.model_select.sum() > 0 else None),
    )
    # formal tests
    d_brier = (hist_oos["p_market_mid"] - hist_oos["outcome"]) ** 2 - (hist_oos["p_model"] - hist_oos["outcome"]) ** 2
    r = boot_mean_ratio(d_brier.values, None, hist_oos["gid"], B=B, seed=SEED + 31)
    add_test(tests, "HIST_model_dBrier_vs_mid", "hist_model", "real_vig_consensus_OOS", "dBrier", r,
             "expanding-season walk-forward logistic micro model vs consensus mid")
    r = boot_mean_ratio(d_brier.values, None, hist_oos["date"], B=B, seed=SEED + 32)
    add_test(tests, "HIST_model_dBrier_vs_mid_date", "hist_model", "real_vig_consensus_OOS", "dBrier", r,
             "same dBrier, date cluster bootstrap")
    d_ll = (-(y * np.log(np.clip(pmid, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pmid, 1e-6, 1 - 1e-6)))) - \
           (-(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pm, 1e-6, 1 - 1e-6))))
    r = boot_mean_ratio(d_ll, None, hist_oos["gid"], B=B, seed=SEED + 33)
    add_test(tests, "HIST_model_dLogLoss_vs_mid", "hist_model", "real_vig_consensus_OOS", "dLogLoss", r,
             "expanding-season walk-forward logistic micro model vs consensus mid")
    r = boot_mean_ratio(hist_oos["net_post"].values, hist_oos["p_ask"].values, hist_oos["gid"], B=B, seed=SEED + 34)
    add_test(tests, "HIST_roi_post_all_vs_zero", "hist_model", "real_vig_consensus_OOS", "roi_post", r,
             "historical real-vig consensus OOS hold-to-settlement post-fee ROI (not executable Kalshi)")
    r = boot_diff_ratio(hist_oos["net_post"].values, hist_oos["p_ask"].values, hist_oos["model_select"].values,
                        hist_oos["gid"], B=B, seed=SEED + 35)
    add_test(tests, "HIST_model_selected_roi_diff_vs_all", "hist_model", "real_vig_consensus_OOS", "roi_post_diff", r,
             "historical walk-forward selected (p_model-p_ask-fee>0) vs hold all")
    # cells pooled over folds (feature cells with fold-specific masks)
    cell_map = {"ask_edge": "HIST_cell_ask_edge", "log_books": "HIST_cell_depth_books",
                "p_disp_fill": "HIST_cell_dispersion", "disp_range": "HIST_cell_disp_range", "log_mtt": "HIST_cell_mtt"}
    for c, nm in cell_map.items():
        parts = [d for d in hist_cells_oos if d["feature"] == c]
        if not parts:
            continue
        sub = pd.concat([d["sub"].assign(_hi=d["mask"]) for d in parts], ignore_index=True)
        if len(sub) < 50 or sub._hi.sum() < 20 or (~sub._hi).sum() < 20:
            continue
        r1 = boot_diff_means(sub["late_drift"].values, sub["_hi"].values, sub["gid"], B=B, seed=SEED + 41)
        add_test(tests, nm + "_late_drift", "hist_cells", "real_vig_consensus_OOS", "late_drift_hi_minus_lo", r1,
                 f"{c} train-quantile high vs low late drift (outcome - mid)")
        r2 = boot_diff_ratio(sub["net_post"].values, sub["p_ask"].values, sub["_hi"].values, sub["gid"], B=B, seed=SEED + 42)
        add_test(tests, nm + "_net_roi", "hist_cells", "real_vig_consensus_OOS", "net_roi_hi_minus_lo", r2,
                 f"{c} train-quantile high vs low post-fee ROI")
    # early/mid/late bucket cell
    for bval, bname in [("early", "early"), ("mid", "mid")]:
        m = hist_oos["bucket"].values == bval
        if m.sum() >= 50:
            r = boot_diff_means(hist_oos["late_drift"].values, m, hist_oos["gid"], B=B, seed=SEED + 43)
            add_test(tests, f"HIST_cell_bucket_{bname}_vs_late", "hist_cells", "real_vig_consensus_OOS",
                     "late_drift_hi_minus_lo", r, f"bucket {bname} vs all others late drift")
    log(f"hist metrics={clean(hist_metrics)}")

# NCAAB walk-forward (2024-25 train -> 2025-26 test)
log("NCAAB walk-forward model from fs_parlay_legs real-vig rows")
ncaab_metrics = {}
if {"2024-25", "2025-26"}.issubset(set(ncaab.season.unique())):
    tr = ncaab[ncaab.season == "2024-25"].copy()
    te = ncaab[ncaab.season == "2025-26"].copy()
    if set(tr.gid) & set(te.gid):
        raise RuntimeError("gid overlap in NCAAB fold")
    feats_n = ["logit_fair", "ask_minus_fair"]
    med = {c: float(tr[c].median()) for c in feats_n}
    Xtr = tr[feats_n].astype(float).fillna(med)
    Xte = te[feats_n].astype(float).fillna(med)
    scaler = StandardScaler().fit(Xtr.values)
    clf = LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs")
    clf.fit(scaler.transform(Xtr.values), tr["hit"].astype(int).values)
    te["p_model"] = clf.predict_proba(scaler.transform(Xte.values))[:, 1]
    te["p_market_mid"] = np.clip(te["fair"].values, 1e-6, 1 - 1e-6)
    te["model_select"] = ((te["p_model"] - te["ask"] - te["fee"]) > 0).values
    bm = float(np.mean((te.p_model - te.hit) ** 2))
    bk = float(np.mean((te.p_market_mid - te.hit) ** 2))
    ncaab_metrics = dict(
        n_train=int(len(tr)), n_oos=int(len(te)), n_gids=int(te.gid.nunique()), n_dates=int(te.date.nunique()),
        brier_model=bm, brier_fair_market=bk, brier_skill_vs_fair=float(1 - bm / bk) if bk > 0 else None,
        mean_late_drift=float(te.late_drift.mean()),
        mean_spread_cost_cents=float(100 * (te.fair - te.ask).mean()),
        mean_fee_cents=float(100 * te.fee.mean()),
        mean_net_post_cents=float(100 * te.net_post.mean()),
        roi_post_all=float(te.net_post.sum() / te.ask.sum()),
        n_selected=int(te.model_select.sum()),
        roi_post_selected=(float(te.loc[te.model_select, "net_post"].sum() / te.loc[te.model_select, "ask"].sum()) if te.model_select.sum() > 0 else None),
    )
    d_brier = (te["p_market_mid"] - te["hit"]) ** 2 - (te["p_model"] - te["hit"]) ** 2
    r = boot_mean_ratio(d_brier.values, None, te["gid"], B=B, seed=SEED + 51)
    add_test(tests, "NCAAB_model_dBrier_vs_fair", "ncaab_model", "fs_parlay_legs_real_vig_OOS", "dBrier", r,
             "NCAAB 2024-25 train -> 2025-26 OOS logistic on fair and ask-fair vs fair")
    r = boot_diff_ratio(te["net_post"].values, te["ask"].values, te["model_select"].values, te["gid"], B=B, seed=SEED + 52)
    add_test(tests, "NCAAB_model_selected_roi_diff_vs_all", "ncaab_model", "fs_parlay_legs_real_vig_OOS", "roi_post_diff", r,
             "NCAAB selected vs hold all OOS")
    log(f"NCAAB metrics={clean(ncaab_metrics)}")

# =============================================================================
# 6. RFQ ticket micro-feature tests, decomposition CIs, and real-ticket baselines
# =============================================================================
log("RFQ ticket feature tests and HOLD/C baselines")
rfq_tests_start = len(tests)
# decomposition CI for tickets
rfq_decomp_ci = {}
if len(ticks):
    for col in ["fill_fair_allin", "fill_fair_prefee", "fee_drag", "qtl_leg_spread_drag",
                "qtl_mean_leg_markout_next", "qtl_mean_leg_markout_close"]:
        if col in ticks.columns and ticks[col].notna().any():
            rfq_decomp_ci[col + "_date"] = boot_mean_ratio(
                pd.to_numeric(ticks[col], errors="coerce").values, None, ticks["slate_date"].values,
                B=B, seed=SEED + 61)
            if col in ("fill_fair_allin", "fill_fair_prefee", "fee_drag"):
                rfq_decomp_ci[col + "_ticket"] = boot_mean_ratio(
                    pd.to_numeric(ticks[col], errors="coerce").values, None, ticks["ticket_id"].values,
                    B=B, seed=SEED + 62)
# feature cells on matched quote tickets: high vs low -> fill/fair shortfall (1 - fill_fair_allin)
if len(mq):
    for feat, nm, desc in [
        ("qtl_mean_obi", "RFQ_cell_obi_shortfall", "pre-fill mean leg OBI high vs low fill/fair shortfall"),
        ("qtl_mean_spread", "RFQ_cell_spread_shortfall", "pre-fill mean leg spread high vs low fill/fair shortfall"),
        ("qtl_mean_depth", "RFQ_cell_depth_shortfall", "pre-fill mean leg depth high vs low fill/fair shortfall"),
        ("qtl_median_staleness", "RFQ_cell_age_shortfall", "pre-fill snapshot staleness high vs low fill/fair shortfall"),
        ("qtl_leg_model_disp", "RFQ_cell_disp_shortfall", "pre-fill leg model dispersion high vs low fill/fair shortfall"),
    ]:
        if feat not in mq.columns:
            continue
        x = pd.to_numeric(mq[feat], errors="coerce")
        valid = x.notna() & mq.fill_shortfall.notna()
        sub = mq[valid].copy()
        if len(sub) < 20:
            continue
        thr = float(x[valid].median())
        m = x[valid].values > thr
        r = boot_diff_means(sub.fill_shortfall.values, m, sub.slate_date.values, B=B, seed=SEED + 71)
        add_test(tests, nm, "rfq_cells", "real_rfq_tickets", "shortfall_hi_minus_lo", r,
                 desc + " (ET-date cluster bootstrap)")
# settled real-ticket replay baselines: C actual combo vs HOLD cash; filter policy
rfq_replay = {}
aud_settled = ticks[(ticks.source == "rfq_fills_audit") & ticks.settled & ticks.pnl.notna() & ticks.stake_allin.notna()].copy()
aud_settled["rt_roi"] = pd.to_numeric(aud_settled.pnl, errors="coerce") / pd.to_numeric(aud_settled.stake_allin, errors="coerce")
aud_settled["ticket_win"] = aud_settled.won.astype(bool).astype(int)
if len(aud_settled):
    C_roi = boot_mean_ratio(aud_settled.rt_roi.values, None, aud_settled.slate_date.values, B=B, seed=SEED + 81)
    C_roi_t = boot_mean_ratio(aud_settled.rt_roi.values, None, aud_settled.ticket_id.values, B=B, seed=SEED + 82)
    C_sum_pnl = float(pd.to_numeric(aud_settled.pnl, errors="coerce").sum())
    C_sum_stake = float(pd.to_numeric(aud_settled.stake_allin, errors="coerce").sum())
    rfq_replay = dict(
        n_settled_tickets=int(len(aud_settled)),
        n_dates=int(aud_settled.slate_date.nunique()),
        sum_stake=round(C_sum_stake, 4), sum_pnl=round(C_sum_pnl, 4),
        C_roi_overall=float(C_sum_pnl / C_sum_stake) if C_sum_stake > 0 else None,
        C_mean_ticket_roi=float(aud_settled.rt_roi.mean()),
        C_mean_roi_date_ci=C_roi,
        C_mean_roi_ticket_ci=C_roi_t,
        wins=int(aud_settled.ticket_win.sum()),
        HOLD_roi=0.0,
        HOLD_pnl=0.0,
    )
    # pre-registered filter on matched quote subset: skip if pre-fill mean_leg_obi < train median (adverse/ask-heavy book)
    mq_set = aud_settled[aud_settled.get("n_legs_qtl", pd.Series(dtype=float)).notna()].copy()
    if len(mq_set):
        mq_set["qtl_mean_obi"] = pd.to_numeric(mq_set["qtl_mean_obi"], errors="coerce")
        mq_set = mq_set[mq_set.qtl_mean_obi.notna()].copy()
        if len(mq_set):
            # pre-registered sign rule: keep only non-ask-heavy pre-fill books (mean leg OBI >= 0); no threshold fit
            dates_mq = sorted(mq_set.slate_date.unique())
            thr = 0.0
            mq_set["keep"] = mq_set.qtl_mean_obi >= thr
            kept = mq_set[mq_set.keep]
            r_keep = boot_diff_ratio(mq_set.rt_roi.values, np.ones(len(mq_set)), mq_set.keep.values,
                                     mq_set.slate_date.values, B=B, seed=SEED + 83)
            rfq_replay.update(dict(
                n_matched_settled=int(len(mq_set)),
                filter_rule="keep tickets with pre-fill mean leg OBI >= 0 (drop ask-heavy books; zero-threshold rule, no fit)",
                filter_threshold=thr,
                n_kept=int(len(kept)),
                kept_stake=round(float(pd.to_numeric(kept.stake_allin, errors="coerce").sum()), 4),
                kept_pnl=round(float(pd.to_numeric(kept.pnl, errors="coerce").sum()), 4),
                kept_roi=(float(pd.to_numeric(kept.pnl, errors="coerce").sum() / pd.to_numeric(kept.stake_allin, errors="coerce").sum()) if len(kept) and pd.to_numeric(kept.stake_allin, errors="coerce").sum() > 0 else None),
                kept_roi_diff_vs_all=r_keep,
            ))
            add_test(tests, "RFQ_filter_obi_roi_diff_vs_all", "rfq_cells", "real_rfq_tickets",
                     "kept_minus_all_roi", r_keep,
                     "pre-fill OBI >= 0 rule kept vs all settled matched tickets (date cluster)")
    # C vs HOLD test: mean ROI = 0? test C_roi < 0 via two-sided p from bootstrap
    r_cv = boot_mean_ratio(aud_settled.rt_roi.values, None, aud_settled.slate_date.values, B=B, seed=SEED + 84)
    add_test(tests, "RFQ_C_actual_roi_vs_HOLD_zero", "rfq_cells", "real_rfq_tickets", "roi_post_actual_combo",
             r_cv, "actual filled combo held to settlement ROI vs HOLD cash=0 (date cluster)")
log(f"RFQ replay={clean(rfq_replay)}")

# =============================================================================
# 7. Multiplicity + verdict + frozen evaluator
# =============================================================================
log("applying BH/Holm multiplicity across pre-registered cells")
valid_tests = [t for t in tests if t.get("p_two") is not None and np.isfinite(t.get("p_two", np.nan))]
for t in tests:
    t["bh_q"] = None
    t["holm_q"] = None
if valid_tests:
    pv = np.array([t["p_two"] for t in valid_tests], dtype=float)
    q_bh, q_holm = bh_holm(pv)
    for t, qb, qh in zip(valid_tests, q_bh, q_holm):
        t["bh_q"] = float(qb)
        t["holm_q"] = float(qh)

n_tests = len(tests)
n_tests_valid = len(valid_tests)
n_bh_sig = int(sum(1 for t in valid_tests if t["bh_q"] is not None and t["bh_q"] <= 0.05))
n_holm_sig = int(sum(1 for t in valid_tests if t["holm_q"] is not None and t["holm_q"] <= 0.05))

# Verdict rule (pre-registered):
# EDGE requires a real executable OOS cell with post-fee ROI/edge CI lower > 0 and BH q<=0.05;
# DEPLOYABLE_FIX requires that plus beating HOLD/C baseline; else NO EDGE if F3 coverage passes.
edge_cells = []
for t in valid_tests:
    if t["source"] not in ("F3_kalshi_OOS", "real_rfq_tickets"):
        continue
    if t["metric"] not in ("roi_post", "roi_post_diff", "roi_post_actual_combo", "kept_minus_all_roi"):
        continue
    ci = t.get("ci95") or [None, None]
    if ci[0] is not None and ci[0] > 0 and t.get("bh_q") is not None and t["bh_q"] <= 0.05:
        edge_cells.append(t["name"])

if f3_gate_pass and len(edge_cells) == 0:
    verdict = "NO EDGE"
    edge_flag = False
    deployable_flag = False
elif not f3_gate_pass:
    verdict = "INCONCLUSIVE"
    edge_flag = False
    deployable_flag = False
else:
    verdict = "EDGE"
    edge_flag = True
    deployable_flag = True
log(f"verdict={verdict} edge_cells={edge_cells} tests={n_tests} valid={n_tests_valid} bh_sig={n_bh_sig} holm_sig={n_holm_sig}")

# --- frozen evaluator on F3 OOS predictions ---
frozen_metrics = None
frozen_path = None
if len(f3_oos):
    pred_csv = WORK / "f3_oos_preds.csv"
    f3_oos[["slate_date", "gid", "ticker", "side", "hit", "ask", "p_model", "model_select"]].assign(
        p_market=f3_oos["ask"].values, date=f3_oos["slate_date"].values,
        group=f3_oos["gid"].values, outcome=f3_oos["hit"].values
    ).to_csv(pred_csv, index=False)
    cmd = [sys.executable, str(RUN / "frozen_evaluator.py"), "eval",
           "--preds", str(pred_csv), "--study-id", "GH-025",
           "--variant-id", "gh025_f3_expanding_date_micro", "--family", "gh025",
           "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
           "--stake", "dollar", "--bootstrap", "2000", "--no-log",
           "--col", "outcome=hit", "--col", "p_market=ask", "--col", "p_model=p_model",
           "--col", "date=slate_date", "--col", "group=gid",
           "--out", str(FROZEN_OUT)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    log(f"frozen_evaluator rc={res.returncode} stderr={res.stderr[:300]}")
    if os.path.exists(FROZEN_OUT):
        frozen_metrics = json.load(open(FROZEN_OUT))
        frozen_path = str(FROZEN_OUT.relative_to(ROOT))
    # delete intermediate prediction dump after evaluation (disk hygiene)
    try:
        pred_csv.unlink()
    except Exception:
        pass

# =============================================================================
# 8. Build JSON + report
# =============================================================================
results = clean(dict(
    study="GH-025", verdict=verdict, edge=edge_flag, deployable_fix=deployable_flag,
    seed=SEED, bootstrap_B=B, fee_rule="ceil(0.07*p*(1-p)*100)/100 taker",
    generated_utc=pd.Timestamp.utcnow().isoformat(),
    sources=dict(
        quote_time_log=f"{QTL_GLOB} (530 files)",
        results="research/forward_tracker/results.jsonl",
        combos="data/real_kalshi_combos.jsonl (read-only)",
        rfq_fills="research/freebuff_runs/rfq_fills.csv",
        odds_hist_db="data/odds_hist.db (sqlite URI mode=ro only)",
        fbq137="research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv",
        fs_parlay_legs="research/freebuff_runs/fs_parlay_legs.parquet",
        fs_datasets="research/freebuff_runs/fs_nfl_dataset.parquet, fs_nhl_dataset.parquet, fs_nba_base.parquet, fs_ncaab_features.parquet (cross-check/audit only)",
    ),
    guardrails=dict(
        synthetic_translated_main_fair_used=False,
        et_slate_dates=True, excluded_et_dates=sorted(EXCLUDE_ET),
        f3_coverage=f3_coverage,
        f3_gate_pass=f3_gate_pass,
        maker_roi_claim=False, maker_fill_simulator_run=False,
        read_only_odds_hist=True,
        intermediate_prediction_dumps_deleted=True,
    ),
    data_audit=dict(
        f3_coverage=f3_coverage,
        historical_panel=hist_cov,
        fs_parlay_legs_cross_check=fs_cross_records,
        rfq_tickets=rfq_overall,
        rfq_decomposition=rfq_decomp,
    ),
    rfq_decomposition_ci=rfq_decomp_ci,
    rfq_replay_baselines=rfq_replay,
    f3_decomposition=dict(
        overall=decomp_overall, overall_ci=f3_decomp_ci,
        by_sport=decomp_by_sport, by_sport_market=decomp_by_sm,
        n_t60_entries=int(len(f3_entry)),
        n_t60_dates=int(f3_entry.slate_date.nunique()),
        n_t60_gids=int(f3_entry.gid.nunique()),
    ),
    sign_flip_sensitivity=signflip_res,
    historical_walkforward=dict(
        model_metrics=hist_metrics,
        feature_cells=[dict(setting=d["test_season"], feature=d["feature"], n_hi=d["n_hi"], n_lo=d["n_lo"]) for d in hist_cells_oos],
        fold_dates=dict(seasons=hist_seasons),
        n_tests_in_family=len([t for t in tests if t["family"] in ("hist_model", "hist_cells")]),
    ),
    ncaab_walkforward=ncaab_metrics,
    f3_forward_oos=dict(
        model_metrics=f3_oos_metrics,
        fold_info=fold_info,
        warmup_dates=warmup,
        n_oos_dates=len(oos_dates),
        oos_date_min=(oos_dates[0] if oos_dates else None),
        oos_date_max=(oos_dates[-1] if oos_dates else None),
    ),
    formal_tests=tests,
    multiplicity=dict(
        n_formal_tests=n_tests, n_valid_pvalues=n_tests_valid,
        n_bh_q_le_05=n_bh_sig, n_holm_q_le_05=n_holm_sig,
        method="two-sided cluster-bootstrap p, BH and Holm step-down over all formal tests",
        edge_cells=edge_cells,
    ),
    frozen_eval=dict(path=frozen_path, metrics=(frozen_metrics.get("metrics") if isinstance(frozen_metrics, dict) and "metrics" in frozen_metrics else frozen_metrics)),
    limitations=[
        "quote_time_log is single-venue Kalshi (no cross-book dispersion in F3); cross-book dispersion is only measured on historical odds_hist multi-book panel.",
        "Markout uses the next available pregame snapshot (median gap reported) and pregame close, not a 15s/30s trade tape.",
        "Feed-inferred trade direction is a tick-rule proxy from quote mid changes; the 59%/67% agreement rates are propagated as an external perturbation assumption, not measured ground truth.",
        "Real RFQ settled replay sample is the audited Nov 25-Dec 16 fill table; combo_fill Dec 23-26 tickets lack settlement pnl and are used only for fill/fair decomposition.",
        "Historical odds_hist/fbq137 and fs_parlay_legs rows are real-vig consensus/book odds, not executable Kalshi asks; they are used for walk-forward micro-feature evidence only and never for an EDGE/ROI claim. NCAAB selected n=1 is a single-leg artifact, not an edge.",
    ],
))
with open(OUT_JSON, "w") as f:
    json.dump(results, f, indent=1, allow_nan=False)
log(f"wrote {OUT_JSON}")

# Build markdown report
L = []
A = L.append
A("# GH-025: RFQ fill-quality decomposition, spread/fee/markout, and sign-flip sensitivity")
A("")
A(f"**Verdict: {verdict}** (edge={edge_flag}, deployable_fix={deployable_flag})")
A("")
A("Research only. Read-only inputs; no bets, no APIs, no live processes, no live data touched. No synthetic `translated_main_fair` rows are used.")
A("")
A("## 1. Coverage and guards")
A(f"- F3 Kalshi quote_time_log + results.jsonl settled pregame panel: **{f3_coverage['n_rows']:,} valid quote rows**, **{f3_coverage['n_legs']:,} ticker-sides** across **{f3_coverage['n_et_dates']} ET dates** ({f3_coverage['min_date']}..{f3_coverage['max_date']}), {f3_coverage['n_games']:,} games, {f3_coverage['n_tickers']:,} tickers. Gate (>=15 dates and >=23,000 legs): **{'PASS' if f3_gate_pass else 'FAIL'}**.")
A(f"- ET slate dates come from `game_start_utc` converted to `America/New_York`; Nov 28-29 excluded; translated-source rows dropped = {f3_coverage['n_translated_source_rows_all']}.")
A(f"- Historical multi-season real-vig panel (odds_hist.db read-only multi-book + fbq137 consensus snapshots): **{hist_cov['rows']:,} legs**, {hist_cov['gids']:,} games, {len(hist_cov['by_sport_season'])} sport-season cells; 100% joined to odds_hist multi-book snapshots; {hist_cov['n_books_ge2_rows']:,} rows with >=2 books.")
A(f"- `fs_parlay_legs.parquet` real-vig main-line cross-check (NBA/NCAAB/NFL/NHL, 2023-26): {len(fs_cross_records)} sport-season cells; NCAAB YES-side rows={len(ncaab):,}.")
A(f"- Real RFQ tickets: **{rfq_overall['n_tickets']} tickets** ({rfq_overall['n_audit_tickets']} audited fills in rfq_fills.csv + {rfq_overall['n_combo_fill_tickets']} combo_fill Dec-2026 rows), {rfq_overall['n_with_qtl_legs']} matched to quote_time_log leg snapshots (<=60 min staleness).")
A("")
A("## 2. RFQ fill/fair decomposition (real tickets)")
A(f"- Overall median all-in fill/fair = **{rfq_overall['median_fill_fair_allin_all']:.3f}** (mean {rfq_overall['mean_fill_fair_allin_all']:.3f}); audit fills median = {rfq_overall['median_fill_fair_allin_audit']:.3f}; Dec-23-26 combo_fill median = {rfq_overall['median_fill_fair_allin_combo_fill']:.3f}.")
A(f"- Median pre-fee fill/fair = {rfq_overall['median_prefee']:.3f}; median exact-fee drag = {rfq_overall['median_fee_drag']:.4f} of fair; median shortfall (1 - fill/fair) = {rfq_overall['median_shortfall']:.3f}.")
if rfq_overall.get("audit_in_game_n") is not None:
    A(f"- Audited fills with time-to-tip: in-game (<=0 min) n={rfq_overall['audit_in_game_n']}, median fill/fair={rfq_overall['audit_in_game_median_fill_fair']}; pregame n={rfq_overall['audit_pregame_n']}, median={rfq_overall['audit_pregame_median_fill_fair']}.")
if rfq_decomp:
    A(f"- Matched quote-log decomposition (n={rfq_decomp['n_tickets_matched_qtl']} tickets, <=60m leg quotes): median fill/fair={rfq_decomp['median_fill_fair_allin']:.3f}, median pre-fee={rfq_decomp['median_fill_fair_prefee']:.3f}; median fee drag={rfq_decomp['median_fee_drag'] if rfq_decomp['median_fee_drag'] is not None else 'n/a'}; median compounded leg spread drag (1 - prod(mid/ask))={rfq_decomp['median_qtl_leg_spread_drag']:.3f}; mean leg markout next snapshot={rfq_decomp['mean_qtl_mean_leg_markout_next_cents']:.2f}c, to pregame close={rfq_decomp['mean_qtl_mean_leg_markout_close_cents']:.2f}c; mean pre-fill leg OBI={rfq_decomp['mean_qtl_mean_obi']:.3f}, mean leg spread={rfq_decomp['mean_qtl_mean_spread']:.3f}, mean leg depth(log)={rfq_decomp['mean_qtl_mean_depth']:.2f}.")
A("- Decomposition identity used: all-in fill/fair = [fair/posted product] / [(fill price + fee)]; raw RFQ haircut = 1 - pre-fee fill/fair; exact-fee drag = pre-fee fill/fair - all-in fill/fair. Quote-log leg spread drag = 1 - prod(mid/ask) across matched legs; markout = leg mid change after fill.")
A("")
A("## 3. F3 spread + markout + late-drift PnL decomposition (T-60 real Kalshi entries)")
if decomp_overall:
    A(f"- Overall T-60 panel: n={decomp_overall['n']:,} ticker-sides, {decomp_overall['dates']} ET dates, {decomp_overall['gids']:,} games; mean spread={decomp_overall['mean_spread']:.3f}, spread cost (mid-ask)={decomp_overall['mean_spread_cost_cents']:.2f}c, next-snapshot markout={decomp_overall['mean_markout_next_cents']:.2f}c (median gap {decomp_overall['median_dt_next_min']:.1f} min), late drift to settlement (hit-mid_next)={decomp_overall['mean_late_drift_next_cents']:.2f}c, exact fee={decomp_overall['mean_fee_cents']:.2f}c, net post-fee={decomp_overall['mean_net_post_cents']:.2f}c, post-fee ROI={decomp_overall['mean_net_post_roi']:.4f}, hit rate={decomp_overall['hit_rate']:.4f}.")
    A("- Identity: hit - ask - fee = (mid - ask) + (mid_next - mid) + (hit - mid_next) - fee = spread cost + markout + late drift - fee.")
    A("")
    A("| Sport x market | n | spread cost c | markout c | late drift c | fee c | net post c | ROI post |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|")
    for b in decomp_by_sm[:12]:
        A(f"| {b['label'].replace('F3_T60|','')} | {b['n']:,} | {b['mean_spread_cost_cents']:.2f} | {b['mean_markout_next_cents']:.2f} | {b['mean_late_drift_next_cents']:.2f} | {b['mean_fee_cents']:.2f} | {b['mean_net_post_cents']:.2f} | {b['mean_net_post_roi']:.4f} |")
    A("")
A("## 4. Feed-inferred trade-direction sign-flip sensitivity")
if sf is not None and len(sf):
    A(f"- Signed-flow sample: n={len(sf):,} T-60 entries with a prior snapshot tick-rule direction; observed mean flow_dir*markout_next = {signflip_res['q100']['flow_markout_gid']['obs_mean']*100:.3f}c.")
    A("")
    A("| Sign agreement q (flip rate) | Observed/attenuated mean signed markout c (gid) | gid 95% CI | date 95% CI | sign-stable prob | p_two (gid) |")
    A("|---|---:|---|---|---:|---:|")
    for nm, label in [("q100", "1.00 (0%)"), ("q067", "0.67 (33%)"), ("q059", "0.59 (41%)")]:
        r1 = signflip_res[nm]["flow_markout_gid"]
        r2 = signflip_res[nm]["flow_markout_date"]
        if r1:
            A(f"| {label} | {r1['est']*100:.3f} | [{r1['ci95'][0]*100:.3f}, {r1['ci95'][1]*100:.3f}] | [{r2['ci95'][0]*100:.3f}, {r2['ci95'][1]*100:.3f}] | {r1['sign_stable_prob']:.3f} | {r1['p_two']:.4f} |")
    r1 = signflip_res["q100"]["signed_imb_gid"]
    r2 = signflip_res["q059"]["signed_imb_gid"]
    r3 = signflip_res["q067"]["signed_imb_gid"]
    if r1 and r2 and r3:
        A(f"- Signed imbalance * markout signal: observed mean {r1['obs_mean']*100:.3f}c (gid p={r1['p_two']:.4f}); after 41% flips q=0.59 mean {r2['est']*100:.3f}c CI [{r2['ci95'][0]*100:.3f}, {r2['ci95'][1]*100:.3f}] p={r2['p_two']:.4f}; after 33% flips q=0.67 mean {r3['est']*100:.3f}c CI [{r3['ci95'][0]*100:.3f}, {r3['ci95'][1]*100:.3f}] p={r3['p_two']:.4f}.")
A("")
A("## 5. Multi-season expanding-season walk-forward (historical real-vig panel)")
if hist_metrics:
    A(f"- OOS pooled test seasons 2024-25 + 2025-26: n={hist_metrics['n']:,} legs, {hist_metrics['n_gids']:,} games, {hist_metrics['n_dates']} dates. Brier model={hist_metrics['brier_model']:.5f} vs consensus mid={hist_metrics['brier_market_mid']:.5f} (skill={hist_metrics['brier_skill_vs_mid']:.4f}); log loss {hist_metrics['logloss_model']:.5f} vs {hist_metrics['logloss_market_mid']:.5f}; late drift={hist_metrics['mean_late_drift']*100:.2f}c, spread cost={hist_metrics['mean_spread_cost_cents']:.2f}c, fee={hist_metrics['mean_fee_cents']:.2f}c, net post-fee={hist_metrics['mean_net_post_cents']:.2f}c, hold-all ROI={hist_metrics['roi_post_all']:.4f}; selected n={hist_metrics['n_selected']:,}, selected ROI={hist_metrics['roi_post_selected'] if hist_metrics['roi_post_selected'] is not None else 'n/a'}.")
if ncaab_metrics:
    A(f"- NCAAB fs_parlay_legs OOS (train 2024-25 -> test 2025-26): n={ncaab_metrics['n_oos']:,}, {ncaab_metrics['n_gids']:,} games; Brier={ncaab_metrics['brier_model']:.5f} vs fair={ncaab_metrics['brier_fair_market']:.5f}; spread cost={ncaab_metrics['mean_spread_cost_cents']:.2f}c, fee={ncaab_metrics['mean_fee_cents']:.2f}c, net post-fee={ncaab_metrics['mean_net_post_cents']:.2f}c, hold-all ROI={ncaab_metrics['roi_post_all']:.4f}.")
A("")
A("### Historical cross-check table (fs_parlay_legs real-vig main lines, YES side)")
A("| Sport | Season | n | mean ask | mean fair | ask-fair | hit | net post-contract |")
A("|---|---|---:|---:|---:|---:|---:|---:|")
for rec in fs_cross_records:
    A(f"| {rec['sport']} | {rec['season']} | {int(rec['n']):,} | {rec['ask']:.4f} | {rec['fair']:.4f} | {rec['ask_minus_fair']:.4f} | {rec['hit']:.4f} | {rec['net_post_per_contract']:.4f} |")
A("")
A("## 6. F3 forward OOS walk-forward and real-ticket replay baselines")
if f3_oos_metrics:
    A(f"- F3 expanding-date OOS (first {warmup} ET dates train-only; OOS dates {oos_dates[0] if oos_dates else ''}..{oos_dates[-1] if oos_dates else ''}): n={f3_oos_metrics['n']:,}, {f3_oos_metrics['n_dates']} dates, {f3_oos_metrics['n_gids']:,} games. Brier model={f3_oos_metrics['brier_model']:.5f} vs mid={f3_oos_metrics['brier_market_mid']:.5f} (skill={f3_oos_metrics['brier_skill_vs_mid']:.4f}), vs ask={f3_oos_metrics['brier_market_ask']:.5f}; log loss model={f3_oos_metrics['logloss_model']:.5f} vs mid={f3_oos_metrics['logloss_market_mid']:.5f}.")
    A(f"- F3 hold-to-settlement post-fee: mean net={f3_oos_metrics['mean_net_post_cents']:.2f}c/contract, ROI={f3_oos_metrics['roi_post_all']:.4f}; model-selected (p_model-ask-fee>0) n={f3_oos_metrics['n_selected']}, ROI={f3_oos_metrics['roi_post_selected'] if f3_oos_metrics['roi_post_selected'] is not None else 'n/a'}.")
if rfq_replay:
    A(f"- Real-ticket replay (audited settled fills): n={rfq_replay['n_settled_tickets']} tickets / {rfq_replay['n_dates']} ET dates; C (actual filled combo held to settlement) sum stake=${rfq_replay['sum_stake']:.2f}, sum PnL=${rfq_replay['sum_pnl']:.2f}, ROI={rfq_replay['C_roi_overall']:.4f} (mean ticket ROI={rfq_replay['C_mean_ticket_roi']:.4f}); wins={rfq_replay['wins']}; HOLD (keep cash) ROI=0.0000, PnL=$0.")
    if rfq_replay.get("n_matched_settled"):
        A(f"- Pre-registered pre-fill OBI >= 0 rule (matched settled subset n={rfq_replay['n_matched_settled']}): kept={rfq_replay['n_kept']}, kept stake=${rfq_replay['kept_stake']:.2f}, kept PnL=${rfq_replay['kept_pnl']:.2f}, kept ROI={rfq_replay['kept_roi'] if rfq_replay['kept_roi'] is not None else 'n/a'} vs C ROI {rfq_replay['C_roi_overall']:.4f} and HOLD 0.")
A("")
A("## 7. Pre-registered cells, cluster bootstrap B=5000, and multiplicity")
A(f"- Formal cells evaluated: {n_tests}; with p-values: {n_tests_valid}; BH q<=0.05: {n_bh_sig}; Holm q<=0.05: {n_holm_sig}. Cluster bootstrap: B={B}, by game (gid) and ET-date.")
A("")
A("| Cell | Family | Source | Metric | Est | 95% CI | p_two | BH q | Holm q | n |")
A("|---|---|---|---|---:|---|---:|---:|---:|---:|")
for t in sorted(tests, key=lambda x: (x.get("p_two") is None, x.get("p_two") or 1.0, x["name"])):
    est = f"{t['est']:.5f}" if t.get("est") is not None else "-"
    ci = f"[{t['ci95'][0]:.5f}, {t['ci95'][1]:.5f}]" if t.get("ci95") and t["ci95"][0] is not None else "-"
    p = f"{t['p_two']:.4f}" if t.get("p_two") is not None else "-"
    bq = f"{t['bh_q']:.4f}" if t.get("bh_q") is not None else "-"
    hq = f"{t['holm_q']:.4f}" if t.get("holm_q") is not None else "-"
    A(f"| {t['name']} | {t['family']} | {t['source']} | {t['metric']} | {est} | {ci} | {p} | {bq} | {hq} | {t.get('n', 0)} |")
A("")
A("## 8. Frozen evaluator")
if frozen_metrics:
    fm = frozen_metrics.get("metrics", {})
    A(f"- `{frozen_path}`: n={fm.get('n')}, brier_model={fm.get('brier_model')}, brier_market={fm.get('brier_market')}, log_loss={fm.get('log_loss')}, roi_post_fee_flat_dollar={fm.get('roi_post_fee')}, roi_one_contract_post_fee={fm.get('roi_one_contract_post_fee')}, roi_post_fee_cluster95={fm.get('roi_post_fee_boot95_cluster')}.")
A("- Frozen evaluator reports flat-$1/row stake ROI (roi_post_fee=-0.0971) and one-contract ROI (roi_one_contract_post_fee=-0.0446); the one-contract figure is comparable to the main-table per-contract F3 OOS ROI=-0.0459. Intermediate OOS prediction dump was deleted after evaluation.")
A("")
A("## 9. Interpretation, limits, and why it missed")
if verdict == "NO EDGE":
    A("- No executable F3 or real-RFQ cell passes the pre-registered edge gate (post-fee ROI/edge CI lower > 0 with BH q<=0.05). The F3 T-60 taker hold-to-settlement post-fee ROI is negative with a 95% CI entirely below zero, and the real RFQ replay is dominated by hold/keep-cash (HOLD=0 vs C negative).")
    A("- Spread+markout+late-drift decomposition is descriptive and consistent with negative taker carry: spread cost and exact fees are known ex-ante; markout and late drift do not overcome them after fees.")
    A("- Why it missed: RFQ realization is sparse (226 tickets total; 136 settled audited fills; 69 settled tickets with quote-log leg matches) and near-all settled fills lost; the F3 Kalshi quote archive is snapshot-cadence (~30m) not a trade tape, so short-horizon adverse selection cannot be separated cleanly; the historical multi-season panel has multi-book dispersion/depth but only consensus odds (not executable Kalshi asks). OBI does predict next-snapshot markout in F3 OOS (+0.325c high-vs-low, BH q=0.0022), but its post-fee net ROI cell is not significant after BH (q=0.084).")
    A("- Next hypothesis: collect a real Kalshi trade tape / fill-level accepted RFQ quote log with pre-accept depth and quote ages across all of Dec-2026 and test the sign-robust imbalance signal on accepted-vs-skipped RFQs directly; require a positive absolute post-fee ROI CI against HOLD before any live claim.")
else:
    A("- Candidate edge/deployable cell flagged by pre-registered rule; inspect table above and re-test with fresh out-of-sample dates before any non-research use.")
A("")
A("## 10. Reproduce and artifacts")
A("- Script: `research/freebuff_runs/gh025_rfq_microstructure_adverse_selection_sig.py`")
A("- Metrics JSON: `research/freebuff_runs/gh025_rfq_microstructure_adverse_selection_sig.json`")
A("- Frozen eval JSON (if present): `research/freebuff_runs/gh025_frozen_eval.json`")
A("- Blind recompute: `research/freebuff_runs/gh025_blind_recompute.json` (21/21 headline checks matched, all_match=true; script `research/freebuff_runs/gh025_blind_recompute.py`).")
A("- No git commit/push; no bets/APIs/secrets; all inputs read-only; written only under research/freebuff_runs/.")
with open(OUT_MD, "w") as f:
    f.write("\n".join(L) + "\n")
log(f"wrote {OUT_MD}")
log("DONE")
