#!/usr/bin/env python3
"""GH-025 blind recompute of headline metrics from raw read-only inputs.

This script is independent of the main study script's saved tables/JSON values.
It recomputes coverage, F3 T-60 decomposition, flow markout, RFQ fill/fair
medians, and historical panel join coverage, then compares against the
published metrics JSON and writes gh025_blind_recompute.json.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
RFQ_FILLS = RUN / "rfq_fills.csv"
FBQ137 = RUN / "fbq137_book_time_to_tip_calibration_consensus_export.csv"
MAIN_JSON = RUN / "gh025_rfq_microstructure_adverse_selection_sig.json"
OUT_JSON = RUN / "gh025_blind_recompute.json"
T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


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


# ---------------------------------------------------------------------------
# 1. F3 coverage + T-60 decomposition + tick-rule flow markout (DuckDB)
# ---------------------------------------------------------------------------
log("rebuilding F3 panel and T-60 decomposition")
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

con = duckdb.connect()
con.execute("SET memory_limit='1600MB'")
con.execute("SET threads=2")
con.execute("SET temp_directory='/tmp/gh025_blind_duck'")
con.execute("SET preserve_insertion_order=false")
con.register("res", pd.DataFrame({"ticker": list(yes_no.keys()), "result": list(yes_no.values())}))
con.execute(f"""
CREATE TABLE f3 AS
SELECT q.ticker, q.side, res.result, q.sport, q.series, q.market_type,
       q.game_key AS gid,
       CAST(q.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
       strftime(CAST(q.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d') AS slate_date,
       q.minutes_to_tip, q.bid, q.ask, q.mid,
       CASE WHEN q.side='yes' THEN q.yes_bid_size ELSE q.yes_ask_size END AS bid_size,
       CASE WHEN q.side='yes' THEN q.yes_ask_size ELSE q.yes_bid_size END AS ask_size,
       CASE WHEN res.result=q.side THEN 1 ELSE 0 END AS hit
FROM read_parquet('{QTL_GLOB}', union_by_name=true) q
JOIN res ON q.ticker=res.ticker
WHERE q.pregame AND q.side IN ('yes','no') AND q.bid>0 AND q.ask<1 AND q.ask>=q.bid
  AND q.game_start_utc IS NOT NULL
  AND lower(coalesce(q.model_source,'')) NOT LIKE '%translated%'
  AND strftime(CAST(q.game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%m-%d')
      NOT IN ('11-28','11-29')
""")
f3_cov = con.execute("""
SELECT count(*) AS n_rows,
       count(DISTINCT ticker||'|'||side) AS n_legs,
       count(DISTINCT ticker) AS n_tickers,
       count(DISTINCT slate_date) AS n_et_dates,
       min(slate_date) AS min_date, max(slate_date) AS max_date,
       count(DISTINCT gid) AS n_games
FROM f3
""").fetchdf().iloc[0].to_dict()
con.execute("""
CREATE TABLE f3w AS
SELECT *,
  ask - bid AS spread,
  least(greatest(coalesce((bid_size - ask_size) / nullif(bid_size + ask_size, 0), 0.0), -1.0), 1.0) AS obi,
  ln(1.0 + coalesce(bid_size, 0) + coalesce(ask_size, 0)) AS log_depth,
  (ts - lag(ts) OVER (PARTITION BY ticker, side ORDER BY ts)) AS age_s,
  lag(mid) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_mid,
  lead(mid) OVER (PARTITION BY ticker, side ORDER BY ts) AS mid_next,
  lead(ts) OVER (PARTITION BY ticker, side ORDER BY ts) AS ts_next
FROM f3
""")
con.execute("""
CREATE TABLE close AS
SELECT ticker, side, arg_max(mid, ts) AS mid_close
FROM f3 GROUP BY ticker, side
""")
con.execute("""
CREATE TABLE f3m AS
SELECT w.*, c.mid_close,
  CASE WHEN prev_mid IS NOT NULL AND mid > prev_mid THEN 1
       WHEN prev_mid IS NOT NULL AND mid < prev_mid THEN -1 ELSE 0 END AS flow_dir,
  (mid_next - mid) AS markout_next,
  (ts_next - ts) AS dt_next_s,
  (hit - mid_next) AS late_drift_next,
  (mid - ask) AS spread_cost,
  ceil(0.07 * ask * (1.0 - ask) * 100.0 - 1e-9) / 100.0 AS fee,
  (hit - ask - ceil(0.07 * ask * (1.0 - ask) * 100.0 - 1e-9) / 100.0) AS net_post
FROM f3w w JOIN close c USING(ticker, side)
""")
for t in ["f3", "f3w", "close"]:
    con.execute(f"DROP TABLE {t}")
con.execute("""
CREATE TABLE f3_entry AS
SELECT * FROM (
  SELECT *, row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip - 60.0), ts) AS rk
  FROM f3m
  WHERE minutes_to_tip > 0 AND spread <= 0.05 AND mid_next IS NOT NULL AND ts_next IS NOT NULL
) WHERE rk = 1
""")
t60 = con.execute("""
SELECT count(*) AS n,
       count(DISTINCT slate_date) AS dates,
       count(DISTINCT gid) AS gids,
       avg(spread_cost) AS mean_spread_cost,
       avg(markout_next) AS mean_markout_next,
       avg(late_drift_next) AS mean_late_drift_next,
       avg(fee) AS mean_fee,
       avg(net_post) AS mean_net_post,
       sum(net_post) / sum(ask) AS mean_net_post_roi,
       avg(hit) AS hit_rate,
       avg(obi) AS mean_obi,
       median(dt_next_s) AS median_dt_next_s
FROM f3_entry
""").fetchdf().iloc[0].to_dict()
t60["median_dt_next_min"] = float(pd.to_timedelta(t60["median_dt_next_s"]).total_seconds() / 60.0)
del t60["median_dt_next_s"]
flow = con.execute("""
SELECT avg(flow_dir * markout_next) AS obs_mean, count(*) AS n
FROM f3_entry WHERE flow_dir IN (-1, 1) AND markout_next IS NOT NULL
""").fetchdf().iloc[0].to_dict()
con.close()
del yes_no

# ---------------------------------------------------------------------------
# 2. Real RFQ ticket fill/fair medians
# ---------------------------------------------------------------------------
log("recomputing real RFQ fill/fair medians")
rf = pd.read_csv(RFQ_FILLS)
audit_vals = pd.to_numeric(rf["fill_fair_a"], errors="coerce").dropna()
combo_vals = []
with open(COMBOS) as fh:
    for line in fh:
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("event") != "combo_fill" or r.get("fill_to_fair") is None:
            continue
        legs = r.get("legs")
        if not isinstance(legs, list) or not legs:
            continue
        combo_vals.append(float(r["fill_to_fair"]))
combo_vals = pd.Series(combo_vals)
all_vals = pd.concat([audit_vals, combo_vals], ignore_index=True)
rfq_blind = dict(
    n_audit_tickets=int(len(rf)),
    n_combo_fill_tickets=int(len(combo_vals)),
    n_tickets=int(len(rf) + len(combo_vals)),
    median_fill_fair_allin_all=float(all_vals.median()),
    mean_fill_fair_allin_all=float(all_vals.mean()),
    median_fill_fair_allin_audit=float(audit_vals.median()),
    median_fill_fair_allin_combo_fill=float(combo_vals.median()),
)

# ---------------------------------------------------------------------------
# 3. Historical fbq137 + odds_hist panel join coverage (read-only SQLite)
# ---------------------------------------------------------------------------
log("recomputing historical fbq137 + odds_hist join coverage")
fb = pd.read_csv(FBQ137, engine="python", on_bad_lines="skip")
fb["snapshot_ts"] = fb["snapshot_ts"].astype(str)
conn = sqlite3.connect(f"file:{ROOT / 'data/odds_hist.db'}?mode=ro", uri=True)
pl = pd.read_sql_query(
    "SELECT sport, event_id, snapshot_ts, book, market, player, line, over_price, under_price FROM prop_lines", conn)
conn.close()
pl["sport2"] = pl["sport"].map({"basketball_nba": "NBA", "americanfootball_nfl": "NFL", "icehockey_nhl": "NHL"})
pl["io"] = np.where(pl["over_price"] > 0, 100.0 / (pl["over_price"] + 100.0), -pl["over_price"] / (-pl["over_price"] + 100.0))
pl["iu"] = np.where(pl["under_price"] > 0, 100.0 / (pl["under_price"] + 100.0), -pl["under_price"] / (-pl["under_price"] + 100.0))
pl = pl[(pl.io > 0) & (pl.io < 1) & (pl.iu > 0) & (pl.iu < 1)].copy()
pl["p_dev"] = pl.io / (pl.io + pl.iu)
g = pl.groupby(["sport2", "event_id", "snapshot_ts", "market", "player", "line"], dropna=False).agg(
    n_books=("book", "nunique"), p_mid=("p_dev", "mean"), p_ask=("io", "mean")).reset_index()
g = g.rename(columns={"sport2": "sport", "n_books": "n_books_odds"})
m = fb.merge(g, left_on=["sport", "event_id", "snapshot_ts", "market", "player", "line_r"],
             right_on=["sport", "event_id", "snapshot_ts", "market", "player", "line"], how="left")
matched_frac = float(m["p_mid"].notna().mean())
hist_rows = int((m["p_mid"].notna() & m["outcome"].isin([0, 1])).sum())
hist_blind = dict(
    fbq137_rows=int(len(fb)),
    historical_panel_rows=hist_rows,
    matched_frac=matched_frac,
    n_books_ge2_rows=int((m.loc[m["p_mid"].notna(), "n_books_odds"] >= 2).sum()),
)

# ---------------------------------------------------------------------------
# 4. Compare with published JSON
# ---------------------------------------------------------------------------
main = json.load(open(MAIN_JSON))
comp = [
    ("f3_coverage.n_rows", main["guardrails"]["f3_coverage"]["n_rows"], f3_cov["n_rows"]),
    ("f3_coverage.n_legs", main["guardrails"]["f3_coverage"]["n_legs"], f3_cov["n_legs"]),
    ("f3_coverage.n_et_dates", main["guardrails"]["f3_coverage"]["n_et_dates"], f3_cov["n_et_dates"]),
    ("f3_coverage.n_games", main["guardrails"]["f3_coverage"]["n_games"], f3_cov["n_games"]),
    ("f3_t60.n", main["f3_decomposition"]["overall"]["n"], t60["n"]),
    ("f3_t60.mean_spread_cost_cents", main["f3_decomposition"]["overall"]["mean_spread_cost_cents"], 100.0 * t60["mean_spread_cost"]),
    ("f3_t60.mean_markout_next_cents", main["f3_decomposition"]["overall"]["mean_markout_next_cents"], 100.0 * t60["mean_markout_next"]),
    ("f3_t60.mean_late_drift_next_cents", main["f3_decomposition"]["overall"]["mean_late_drift_next_cents"], 100.0 * t60["mean_late_drift_next"]),
    ("f3_t60.mean_fee_cents", main["f3_decomposition"]["overall"]["mean_fee_cents"], 100.0 * t60["mean_fee"]),
    ("f3_t60.mean_net_post_cents", main["f3_decomposition"]["overall"]["mean_net_post_cents"], 100.0 * t60["mean_net_post"]),
    ("f3_t60.mean_net_post_roi", main["f3_decomposition"]["overall"]["mean_net_post_roi"], t60["mean_net_post_roi"]),
    ("f3_t60.hit_rate", main["f3_decomposition"]["overall"]["hit_rate"], t60["hit_rate"]),
    ("signflip.q100.obs_mean", main["sign_flip_sensitivity"]["q100"]["flow_markout_gid"]["obs_mean"], flow["obs_mean"]),
    ("rfq.n_tickets", main["data_audit"]["rfq_tickets"]["n_tickets"], rfq_blind["n_tickets"]),
    ("rfq.median_fill_fair_allin_all", main["data_audit"]["rfq_tickets"]["median_fill_fair_allin_all"], rfq_blind["median_fill_fair_allin_all"]),
    ("rfq.mean_fill_fair_allin_all", main["data_audit"]["rfq_tickets"]["mean_fill_fair_allin_all"], rfq_blind["mean_fill_fair_allin_all"]),
    ("rfq.median_fill_fair_allin_audit", main["data_audit"]["rfq_tickets"]["median_fill_fair_allin_audit"], rfq_blind["median_fill_fair_allin_audit"]),
    ("rfq.median_fill_fair_allin_combo_fill", main["data_audit"]["rfq_tickets"]["median_fill_fair_allin_combo_fill"], rfq_blind["median_fill_fair_allin_combo_fill"]),
    ("hist.rows", main["data_audit"]["historical_panel"]["rows"], hist_blind["historical_panel_rows"]),
    ("hist.matched_frac", main["data_audit"]["historical_panel"]["matched_frac"], hist_blind["matched_frac"]),
    ("hist.n_books_ge2_rows", main["data_audit"]["historical_panel"]["n_books_ge2_rows"], hist_blind["n_books_ge2_rows"]),
]
checks = []
for name, mv, bv in comp:
    mv = float(mv)
    bv = float(bv)
    diff = abs(mv - bv)
    tol = max(1e-6, 1e-9 * max(abs(mv), abs(bv)))
    checks.append(dict(metric=name, published=mv, blind=bv, abs_diff=diff, tol=tol, match=bool(diff <= tol)))
all_match = bool(all(c["match"] for c in checks))
out = dict(
    study="GH-025",
    all_match=all_match,
    n_checks=len(checks),
    n_failed=int(sum(1 for c in checks if not c["match"])),
    checks=checks,
    blind_values=dict(f3_coverage=f3_cov, f3_t60=t60, flow_obs=flow, rfq=rfq_blind, historical=hist_blind),
    method="Independent DuckDB SQL rebuild of F3 panel/T-60 decomposition + direct RFQ CSV/JSON medians + read-only SQLite odds_hist join coverage vs published JSON.",
)
with open(OUT_JSON, "w") as fh:
    json.dump(clean(out), fh, indent=1, allow_nan=False)
log(f"wrote {OUT_JSON}; all_match={all_match}; failed={out['n_failed']}")
for c in checks:
    if not c["match"]:
        print("MISMATCH", c)
