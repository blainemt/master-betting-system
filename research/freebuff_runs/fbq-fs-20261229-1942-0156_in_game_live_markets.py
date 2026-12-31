#!/usr/bin/env python3
"""FBQ-FS-20261229-1942-0156: in_game_live_markets walk-forward study (research only).

Offloaded to Agent37 (heavy compute). Reads only the compact read-only derived
bundle `forward_bundle/` in AGENT37_INPUT_DIR; writes all outputs to
AGENT37_OUTPUT_DIR. No live DB, no trading API, no production code touched.
"""
from __future__ import annotations

import datetime as dt
import glob
import gzip
import json
import math
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT.mkdir(parents=True, exist_ok=True)
BUNDLE = ROOT / "forward_bundle"
ET = ZoneInfo("America/New_York")
CUTOFF = "2026-12-26"
FEE_TAKER = 0.07
B_BOOT = 1000
SEED = 20261230

ST_FILES = [
    ("ladder_dec11_15", BUNDLE / "ladder_2026-12-15/candle_grid_rows.jsonl.gz", False),
    ("dec16", BUNDLE / "dec16_2026-12-16/dec16_rows_spread_total.jsonl.gz", False),
    ("dec17_22", BUNDLE / "dec17_22_2026-12-22/dec17_22_rows_spread_total.jsonl.gz", True),
    ("dec23", BUNDLE / "dec23_2026-12-23/dec23_rows_spread_total.jsonl.gz", True),
    ("dec25", BUNDLE / "dec25_2026-12-25/dec25_rows_spread_total.jsonl.gz", True),
    ("dec26", BUNDLE / "dec26_2026-12-26/dec26_rows_spread_total.jsonl.gz", True),
]
ML_FILES = [
    ("dec16_ml", BUNDLE / "dec16_2026-12-16/dec16_rows_ml.jsonl.gz", False),
    ("dec17_22_ml", BUNDLE / "dec17_22_2026-12-22/dec17_22_rows_ml.jsonl.gz", True),
    ("dec23_ml", BUNDLE / "dec23_2026-12-23/dec23_rows_ml.jsonl.gz", True),
    ("dec25_ml", BUNDLE / "dec25_2026-12-25/dec25_rows_ml.jsonl.gz", True),
    ("dec26_ml", BUNDLE / "dec26_2026-12-26/dec26_rows_ml.jsonl.gz", True),
]
FOLDS = {
    "OOS_A": ("2026-12-11", "2026-12-15", "2026-12-07"),
    "OOS_B": ("2026-12-16", "2026-12-22", "2026-12-15"),
    "OOS_C": ("2026-12-23", "2026-12-26", "2026-12-22"),
}


def log(msg):
    print(f"[fbq0156] {msg}", flush=True)


def ep(s: str) -> float:
    s = str(s).replace("Z", "+00:00")
    d = dt.datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.timestamp()


def et_date(s: str) -> str:
    s = str(s).replace("Z", "+00:00")
    d = dt.datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(ET).date().isoformat()


# ------------------------------------------------------------------ event map
ev = {}
for p in glob.glob(str(BUNDLE / "*/manifest.json")):
    m = json.load(open(p))
    for eid, info in m.get("games", {}).items():
        if info.get("start_utc"):
            ev[eid] = {
                "event_id": eid,
                "start_utc": info["start_utc"],
                "et_date": info.get("et_date") or et_date(info["start_utc"]),
                "et_date_calc": et_date(info["start_utc"]),
                "final_home": (info.get("final_home_away") or [None, None])[0],
                "final_away": (info.get("final_home_away") or [None, None])[1],
            }
for p in glob.glob(str(BUNDLE / "*/*metrics.json")):
    m = json.load(open(p))
    for eid, info in m.get("games", {}).items():
        if not info.get("start_utc"):
            continue
        if eid not in ev:
            fin = info.get("final_home_away") or [None, None]
            ev[eid] = {
                "event_id": eid,
                "start_utc": info["start_utc"],
                "et_date": info.get("et_date") or et_date(info["start_utc"]),
                "et_date_calc": et_date(info["start_utc"]),
                "final_home": fin[0],
                "final_away": fin[1],
            }
vm = json.load(open(BUNDLE / "2026-12-08/v1_forward_metrics.json"))
for e in vm.get("events", []):
    eid = e["event_id"]
    if eid not in ev and e.get("start"):
        ev[eid] = {
            "event_id": eid,
            "start_utc": e["start"],
            "et_date": et_date(e["start"]),
            "et_date_calc": et_date(e["start"]),
            "final_home": None,
            "final_away": None,
        }
ev_df = pd.DataFrame(list(ev.values()))
et_mismatch = int((ev_df["et_date"] != ev_df["et_date_calc"]).sum())
ev_df = ev_df[ev_df["et_date"].notna() & (ev_df["et_date"] <= CUTOFF)].copy()
ev_df.to_csv(OUT / "event_map.csv", index=False)
log(f"event_map rows={len(ev_df)} dates={ev_df['et_date'].nunique()} et_mismatch={et_mismatch}")

con = duckdb.connect()
con.execute("SET memory_limit='6GB'; SET threads=4; SET preserve_insertion_order=false;")
con.execute(f"SET temp_directory='{OUT}/duck_tmp'")
con.execute(f"CREATE TABLE ev_map AS SELECT CAST(event_id AS VARCHAR) AS event_id, start_utc, et_date, final_home, final_away FROM read_csv_auto('{OUT/'event_map.csv'}')")

ST_COLS = {
    "event_id": "VARCHAR", "market": "VARCHAR", "selection": "VARCHAR", "line": "DOUBLE",
    "ticker": "VARCHAR", "ts": "VARCHAR", "age_s": "DOUBLE", "batch_id": "VARCHAR",
    "period": "INTEGER", "sec_rem": "DOUBLE", "tbin": "VARCHAR", "play_wallclock": "VARCHAR",
    "side": "VARCHAR", "model": "DOUBLE", "ask": "DOUBLE", "y": "INTEGER",
}
ML_COLS = dict(ST_COLS)
ML_COLS["candle_age_s"] = "DOUBLE"

chunks = []
for idx, (src, path, has_pt) in enumerate(ST_FILES):
    cols = dict(ST_COLS)
    if has_pt:
        cols["pt_date"] = "VARCHAR"
    pt_expr = "pt_date" if has_pt else "CAST(NULL AS VARCHAR)"
    out = OUT / f"st_{idx}.parquet"
    con.execute(
        f"COPY (SELECT '{src}' AS source, event_id, market, selection, line, ticker, ts, age_s, "
        f"period, sec_rem, tbin, play_wallclock, side, model, ask, y, "
        f"{pt_expr} AS pt_date, CAST(NULL AS DOUBLE) AS candle_age_s "
        f"FROM read_json_auto('{path}', format='newline_delimited', columns={cols!r})) "
        f"TO '{out}' (FORMAT PARQUET)"
    )
    chunks.append(str(out))
for idx, (src, path, has_pt) in enumerate(ML_FILES):
    cols = dict(ML_COLS)
    if has_pt:
        cols["pt_date"] = "VARCHAR"
    pt_expr = "pt_date" if has_pt else "CAST(NULL AS VARCHAR)"
    out = OUT / f"ml_{idx}.parquet"
    con.execute(
        f"COPY (SELECT '{src}' AS source, event_id, market, selection, line, ticker, ts, age_s, "
        f"period, sec_rem, tbin, play_wallclock, side, model, ask, y, {pt_expr} AS pt_date, candle_age_s "
        f"FROM read_json_auto('{path}', format='newline_delimited', columns={cols!r})) "
        f"TO '{out}' (FORMAT PARQUET)"
    )
    chunks.append(str(out))
chunks_sql = "[" + ",".join(f"'{c}'" for c in chunks) + "]"
con.execute(f"CREATE TABLE raw_ladders AS SELECT * FROM read_parquet({chunks_sql}, union_by_name=true)")
log(f"raw_ladders={con.execute('SELECT count(*) FROM raw_ladders').fetchone()[0]}")

con.execute("""
CREATE TABLE pair AS
SELECT ticker, ts, any_value(event_id) AS event_id, any_value(market) AS market,
       any_value(selection) AS selection, any_value(line) AS line,
       max(CASE WHEN side='YES' THEN ask END) AS yes_ask,
       max(CASE WHEN side='NO' THEN ask END) AS no_ask,
       max(CASE WHEN side='YES' THEN model END) AS model_yes,
       max(CASE WHEN side='YES' THEN y END) AS y_yes,
       max(CASE WHEN side='NO' THEN y END) AS y_no,
       count(*) AS nraw
FROM raw_ladders GROUP BY ticker, ts
""")
con.execute("""
ALTER TABLE pair ADD COLUMN mid DOUBLE;
ALTER TABLE pair ADD COLUMN spread DOUBLE;
UPDATE pair SET mid=(yes_ask+1.0-no_ask)/2.0, spread=yes_ask+no_ask-1.0;
""")
pair_checks = con.execute("""
SELECT
  sum(CASE WHEN y_yes IS NOT NULL AND y_no IS NOT NULL AND y_yes + y_no <> 1 THEN 1 ELSE 0 END),
  sum(CASE WHEN spread < -1e-9 THEN 1 ELSE 0 END),
  count(*)
FROM pair WHERE yes_ask IS NOT NULL AND no_ask IS NOT NULL
""").fetchone()
log(f"pair label_mismatch={pair_checks[0]} negative_spread={pair_checks[1]} pairs={pair_checks[2]}")

con.execute("""
CREATE TABLE pair_rank AS
SELECT *,
  CASE WHEN market='ML' THEN 1.0
       WHEN yes_ask IS NOT NULL AND no_ask IS NOT NULL AND yes_ask>0 AND yes_ask<1 AND (1.0-no_ask)>0
       THEN CAST(row_number() OVER (PARTITION BY event_id, market, ts
             ORDER BY CASE WHEN yes_ask IS NOT NULL AND no_ask IS NOT NULL
                           THEN abs((yes_ask+1.0-no_ask)/2.0-0.5) ELSE 1e9 END, ticker) AS DOUBLE)
       ELSE NULL END AS main_line_rank
FROM pair
""")
con.execute("""
CREATE TABLE panel AS
SELECT r.source, r.event_id, r.market, r.selection, r.line, r.ticker, r.ts, r.age_s,
       r.period, r.sec_rem, r.tbin, r.play_wallclock, r.side, r.model, r.ask, r.y,
       r.candle_age_s, p.mid AS ticker_mid, p.spread AS ticker_spread,
       p.main_line_rank, p.yes_ask, p.no_ask, p.model_yes, p.y_yes,
       CASE WHEN r.side='YES' THEN p.no_ask ELSE p.yes_ask END AS ask_inv,
       1.0 - r.model AS model_inv,
       1 - r.y AS y_inv,
       m.et_date, m.start_utc, m.final_home, m.final_away,
       epoch(CAST(strptime(replace(r.ts,'Z','+0000'), '%Y-%m-%dT%H:%M:%S%z') AS TIMESTAMPTZ)) AS ts_epoch,
       epoch(CAST(strptime(replace(r.play_wallclock,'Z','+0000'), '%Y-%m-%dT%H:%M:%S%z') AS TIMESTAMPTZ)) AS play_epoch
FROM raw_ladders r
LEFT JOIN pair_rank p ON r.ticker=p.ticker AND r.ts=p.ts
LEFT JOIN ev_map m ON r.event_id=CAST(m.event_id AS VARCHAR)
WHERE m.et_date IS NOT NULL AND CAST(m.et_date AS VARCHAR) <= '2026-12-26'
""")
raw_panel_rows = con.execute("SELECT count(*) FROM panel").fetchone()[0]
null_epoch = con.execute("SELECT count(*) FROM panel WHERE ts_epoch IS NULL OR play_epoch IS NULL").fetchone()[0]
future_state = con.execute("SELECT count(*) FROM panel WHERE ts_epoch < play_epoch").fetchone()[0]
con.execute("ALTER TABLE panel ADD COLUMN state_age_quote DOUBLE")
con.execute("UPDATE panel SET state_age_quote = ts_epoch - play_epoch")

# Base filter
con.execute("""
CREATE TABLE base AS SELECT * FROM panel
WHERE ask BETWEEN 0.05 AND 0.95
  AND ticker_spread IS NOT NULL AND ticker_spread BETWEEN 0.0 AND 0.06
  AND yes_ask IS NOT NULL AND no_ask IS NOT NULL
  AND ts_epoch >= play_epoch
  AND y IN (0,1) AND model IS NOT NULL
  AND main_line_rank IS NOT NULL
""")
base_n = con.execute("SELECT count(*) FROM base").fetchone()[0]
base_dates = con.execute("SELECT count(DISTINCT et_date) FROM base").fetchone()[0]
base_games = con.execute("SELECT count(DISTINCT event_id) FROM base").fetchone()[0]
log(f"base rows={base_n} games={base_games} dates={base_dates} raw={raw_panel_rows} null_epoch={null_epoch} future_state={future_state}")

# Causal per-ticker lags
con.execute("""
CREATE TABLE ticker_lag AS
SELECT ticker, ts, ts_epoch, ticker_mid, main_line_rank,
  LAG(ticker_mid) OVER w AS prev_mid,
  LAG(ts_epoch) OVER w AS prev_ts_epoch,
  LAG(main_line_rank) OVER w AS prev_rank,
  LAG(ticker_mid, 2) OVER w AS prev2_mid,
  LAG(ts_epoch, 2) OVER w AS prev2_ts_epoch
FROM (
  SELECT DISTINCT ticker, ts, ts_epoch, ticker_mid, main_line_rank
  FROM base WHERE ticker IS NOT NULL AND ts_epoch IS NOT NULL AND ticker_mid IS NOT NULL
)
WINDOW w AS (PARTITION BY ticker ORDER BY ts_epoch)
""")
for c in ["prev_mid", "prev_ts_epoch", "prev_rank", "prev2_mid", "prev2_ts_epoch"]:
    con.execute(f"ALTER TABLE base ADD COLUMN {c} DOUBLE")
con.execute("""
UPDATE base SET prev_mid=tl.prev_mid, prev_ts_epoch=tl.prev_ts_epoch,
  prev_rank=tl.prev_rank, prev2_mid=tl.prev2_mid, prev2_ts_epoch=tl.prev2_ts_epoch
FROM ticker_lag tl WHERE base.ticker=tl.ticker AND base.ts=tl.ts
""")
con.execute("""
ALTER TABLE base ADD COLUMN side_mid DOUBLE;
ALTER TABLE base ADD COLUMN side_mid_chg_5m DOUBLE;
ALTER TABLE base ADD COLUMN side_mid_chg_prev5m DOUBLE;
ALTER TABLE base ADD COLUMN side_mid_accel DOUBLE;
ALTER TABLE base ADD COLUMN rank_chg DOUBLE;
UPDATE base SET
  side_mid = CASE WHEN side='YES' THEN ticker_mid ELSE 1.0-ticker_mid END,
  side_mid_chg_5m = CASE WHEN prev_ts_epoch IS NOT NULL AND ts_epoch-prev_ts_epoch BETWEEN 60 AND 900
                          THEN (CASE WHEN side='YES' THEN ticker_mid ELSE 1.0-ticker_mid END)
                               - (CASE WHEN side='YES' THEN prev_mid ELSE 1.0-prev_mid END) END,
  side_mid_chg_prev5m = CASE WHEN prev_ts_epoch IS NOT NULL AND prev2_ts_epoch IS NOT NULL
                              AND prev_ts_epoch-prev2_ts_epoch BETWEEN 60 AND 900
                              THEN (CASE WHEN side='YES' THEN prev_mid ELSE 1.0-prev_mid END)
                                   - (CASE WHEN side='YES' THEN prev2_mid ELSE 1.0-prev2_mid END) END,
  rank_chg = CASE WHEN prev_ts_epoch IS NOT NULL AND ts_epoch-prev_ts_epoch BETWEEN 60 AND 900
                   THEN main_line_rank - prev_rank END;
UPDATE base SET side_mid_accel = side_mid_chg_5m - side_mid_chg_prev5m
WHERE side_mid_chg_5m IS NOT NULL AND side_mid_chg_prev5m IS NOT NULL;
""")
lag_check = con.execute("""
SELECT min(ts_epoch-prev_ts_epoch), sum(CASE WHEN ts_epoch <= prev_ts_epoch THEN 1 ELSE 0 END),
       sum(CASE WHEN side_mid_accel IS NOT NULL THEN 1 ELSE 0 END),
       sum(CASE WHEN rank_chg IS NOT NULL THEN 1 ELSE 0 END)
FROM base
""").fetchone()
log(f"lag_check min_gap={lag_check[0]} nonpositive={lag_check[1]} accel_rows={lag_check[2]} rankchg_rows={lag_check[3]}")

# C1: cross-market spread-vs-ML 15m divergence
con.execute("""
CREATE TABLE xm AS
SELECT event_id, ts_epoch,
  max(CASE WHEN market='SPREAD' AND selection='home' AND side='YES' AND main_line_rank=1 THEN ticker_mid END) AS spread_home_mid,
  max(CASE WHEN market='ML' AND selection='home' AND side='YES' THEN ticker_mid END) AS ml_home_mid
FROM base GROUP BY event_id, ts_epoch
""")
con.execute("""
CREATE TABLE xm_lag AS
SELECT a.event_id, a.ts_epoch, a.spread_home_mid, a.ml_home_mid,
       b.spread_home_mid AS prev_spread_home_mid, b.ml_home_mid AS prev_ml_home_mid,
       a.ts_epoch - b.ts_epoch AS xm_gap_s
FROM xm a ASOF LEFT JOIN xm b
  ON a.event_id=b.event_id AND a.ts_epoch-900 >= b.ts_epoch
WHERE a.spread_home_mid IS NOT NULL AND a.ml_home_mid IS NOT NULL
""")
con.execute("""
CREATE TABLE xm_sig AS
SELECT event_id, ts_epoch,
  CASE WHEN xm_gap_s BETWEEN 600 AND 1200 AND prev_spread_home_mid IS NOT NULL AND prev_ml_home_mid IS NOT NULL
       THEN (spread_home_mid - prev_spread_home_mid) - (ml_home_mid - prev_ml_home_mid) END AS xm_divergence,
  CASE WHEN xm_gap_s BETWEEN 600 AND 1200 AND prev_spread_home_mid IS NOT NULL
       THEN spread_home_mid - prev_spread_home_mid END AS d_spread_home
FROM xm_lag
""")
con.execute("ALTER TABLE base ADD COLUMN xm_divergence DOUBLE")
con.execute("ALTER TABLE base ADD COLUMN d_spread_home DOUBLE")
con.execute("UPDATE base SET xm_divergence=s.xm_divergence, d_spread_home=s.d_spread_home "
            "FROM xm_sig s WHERE base.event_id=s.event_id AND base.ts_epoch=s.ts_epoch")
log(f"xm_divergence_rows={con.execute('SELECT count(*) FROM base WHERE xm_divergence IS NOT NULL').fetchone()[0]}")

# C5: causal ESPN PBP recent scoring pace
pbp_rows = []
pbp_files = sorted(glob.glob(str(BUNDLE / "*/espn_summary/*.json.gz")))
for p in pbp_files:
    eid = Path(p).name.split(".")[0]
    try:
        d = json.load(gzip.open(p, "rt"))
    except Exception:
        continue
    for pl in (d.get("plays") or []):
        wc = pl.get("wallclock")
        if not wc or pl.get("awayScore") is None or pl.get("homeScore") is None:
            continue
        try:
            we = ep(wc)
        except Exception:
            continue
        pbp_rows.append((eid, we, float(pl["homeScore"]), float(pl["awayScore"]), int((pl.get("period") or {}).get("number") or 0)))
pbp_df = pd.DataFrame(pbp_rows, columns=["event_id", "wall_epoch", "hs", "as", "per"])
pbp_df = pbp_df.drop_duplicates(["event_id", "wall_epoch"]).sort_values(["event_id", "wall_epoch"]).reset_index(drop=True)
pbp_df.to_parquet(OUT / "pbp.parquet", index=False)
con.execute(f"CREATE TABLE pbp AS SELECT CAST(event_id AS VARCHAR) AS event_id, wall_epoch, hs, \"as\", per FROM read_parquet('{OUT/'pbp.parquet'}')")
con.execute("CREATE TABLE pkeys AS SELECT DISTINCT event_id, ts_epoch FROM base")
con.execute("""
CREATE TABLE pbp_now AS
SELECT k.event_id, k.ts_epoch, p.wall_epoch AS now_epoch, p.hs AS now_hs, p."as" AS now_as, p.per AS now_per
FROM pkeys k ASOF LEFT JOIN pbp p ON k.event_id=p.event_id AND k.ts_epoch-2.0 >= p.wall_epoch
""")
con.execute("""
CREATE TABLE pbp_prev AS
SELECT k.event_id, k.ts_epoch, p.wall_epoch AS prev_epoch, p.hs AS prev_hs, p."as" AS prev_as
FROM pkeys k ASOF LEFT JOIN pbp p ON k.event_id=p.event_id AND k.ts_epoch-242.0 >= p.wall_epoch
""")
con.execute("""
CREATE TABLE pbp_sig AS
SELECT n.event_id, n.ts_epoch,
  CASE WHEN n.now_epoch IS NOT NULL AND q.prev_epoch IS NOT NULL
            AND (n.ts_epoch-2.0-n.now_epoch) <= 300 AND (n.ts_epoch-242.0-q.prev_epoch) <= 300
       THEN (n.now_hs + n.now_as) - (q.prev_hs + q.prev_as) END AS pbp_pts_240,
  CASE WHEN n.now_epoch IS NOT NULL AND q.prev_epoch IS NOT NULL
            AND (n.ts_epoch-2.0-n.now_epoch) <= 300 AND (n.ts_epoch-242.0-q.prev_epoch) <= 300
       THEN (n.now_hs - n.now_as) - (q.prev_hs - q.prev_as) END AS pbp_margin_240
FROM pbp_now n LEFT JOIN pbp_prev q ON n.event_id=q.event_id AND n.ts_epoch=q.ts_epoch
WHERE n.now_epoch IS NOT NULL
""")
con.execute("ALTER TABLE base ADD COLUMN pbp_pts_240 DOUBLE")
con.execute("ALTER TABLE base ADD COLUMN pbp_margin_240 DOUBLE")
con.execute("UPDATE base SET pbp_pts_240=s.pbp_pts_240, pbp_margin_240=s.pbp_margin_240 "
            "FROM pbp_sig s WHERE base.event_id=s.event_id AND base.ts_epoch=s.ts_epoch")
pbp_cov = con.execute("""SELECT count(*), count(DISTINCT event_id), count(DISTINCT et_date)
                         FROM base WHERE pbp_pts_240 IS NOT NULL""").fetchone()
log(f"pbp_files={len(pbp_files)} pbp_rows={len(pbp_df)} base_pbp_cov rows={pbp_cov[0]} games={pbp_cov[1]} dates={pbp_cov[2]}")

# ------------------------------------------------------------------ materialize base to pandas
bdf = con.execute("SELECT * FROM base").fetchdf()
con.close()
for c in ["ask", "y", "model", "ticker_mid", "ticker_spread", "side_mid", "main_line_rank",
          "side_mid_accel", "rank_chg", "xm_divergence", "d_spread_home", "pbp_pts_240",
          "sec_rem", "period", "ts_epoch"]:
    if c in bdf.columns:
        bdf[c] = pd.to_numeric(bdf[c], errors="coerce")
bdf["et_date"] = bdf["et_date"].astype(str)
bdf["event_id"] = bdf["event_id"].astype(str)
bdf["is_nm"] = bdf["main_line_rank"].between(2, 5)

# Fold masks
fold_mask = {}
for k, (d0, d1, _) in FOLDS.items():
    fold_mask[k] = (bdf["et_date"] >= d0) & (bdf["et_date"] <= d1)
train_max = {"OOS_A": "2026-12-07", "OOS_B": "2026-12-15", "OOS_C": "2026-12-22"}
train_mask = {k: (bdf["et_date"] <= v) for k, v in train_max.items()}
for k in FOLDS:
    log(f"{k} rows={int(fold_mask[k].sum())} games={bdf.loc[fold_mask[k],'event_id'].nunique()} dates={bdf.loc[fold_mask[k],'et_date'].nunique()} train_rows={int(train_mask[k].sum())}")


def exact_fee(ask):
    a = np.asarray(ask, dtype=float)
    contracts = 1.0 / a
    return np.ceil(FEE_TAKER * contracts * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def boot_roi(profit, capital, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, dtype=float)
    capital = np.asarray(capital, dtype=float)
    clusters = np.asarray(clusters)
    n = len(profit)
    if n == 0 or capital.sum() <= 0:
        return None, [None, None], None, 0
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    if C < 2:
        return float(profit.sum() / capital.sum()), [None, None], None, C
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    dsum = den[idx].sum(axis=1)
    stats = np.where(dsum > 0, num[idx].sum(axis=1) / np.where(dsum > 0, dsum, 1.0), np.nan)
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return float(profit.sum() / capital.sum()), [None, None], None, C
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p = float((np.sum(stats <= 0.0) + 1) / (len(stats) + 1))
    return float(profit.sum() / capital.sum()), [float(lo), float(hi)], p, C


def eval_bets(df, seed=SEED):
    n = len(df)
    if n == 0:
        return dict(n=0, games=0, dates=0, hit_rate=None, mean_ask=None,
                    roi_pre_fee=None, roi_post_fee=None,
                    ci_game_lo=None, ci_game_hi=None, p_game=None, n_game_clusters=0,
                    ci_date_lo=None, ci_date_hi=None, p_date=None, n_date_clusters=0)
    ask = df["ask_bet"].to_numpy(float)
    y = df["y_bet"].to_numpy(float)
    fee = exact_fee(ask)
    profit_pre = (y - ask) / ask
    capital_pre = np.ones(n)
    profit_post = profit_pre - fee
    capital_post = capital_pre + fee
    roi_pre = float(profit_pre.sum() / capital_pre.sum())
    roi_g, ci_g, p_g, Cg = boot_roi(profit_post, capital_post, df["event_id"].to_numpy(), seed=seed)
    roi_d, ci_d, p_d, Cd = boot_roi(profit_post, capital_post, df["et_date"].to_numpy(), seed=seed + 7777)
    return dict(n=int(n), games=int(df["event_id"].nunique()), dates=int(df["et_date"].nunique()),
                hit_rate=float(y.mean()), mean_ask=float(ask.mean()),
                roi_pre_fee=roi_pre, roi_post_fee=roi_g,
                ci_game_lo=ci_g[0], ci_game_hi=ci_g[1], p_game=p_g, n_game_clusters=Cg,
                ci_date_lo=ci_d[0], ci_date_hi=ci_d[1], p_date=p_d, n_date_clusters=Cd)


def make_bets(mask, direction):
    """direction: +1 -> current side, -1 -> inverse side."""
    d = bdf.loc[mask, ["event_id", "et_date", "ticker", "market", "main_line_rank", "side",
                       "ask", "y", "model", "ticker_mid", "ts_epoch"]].copy()
    inv = direction == -1
    d["ask_bet"] = np.where(inv, bdf.loc[mask, "ask_inv"], bdf.loc[mask, "ask"])
    d["y_bet"] = np.where(inv, bdf.loc[mask, "y_inv"], bdf.loc[mask, "y"])
    d["model_bet"] = np.where(inv, bdf.loc[mask, "model_inv"], bdf.loc[mask, "model"])
    d["mid_bet"] = np.where(inv, 1.0 - bdf.loc[mask, "side_mid"], bdf.loc[mask, "side_mid"])
    return d


def apply_dirs(frame):
    """Apply per-row dir (+1 current side / -1 inverse side) to a candidate frame."""
    d = frame.copy()
    idx = d.index
    inv = (d["dir"].to_numpy(float) < 0)
    if inv.any():
        iidx = idx[inv]
        d.loc[iidx, "ask_bet"] = bdf.loc[iidx, "ask_inv"].to_numpy()
        d.loc[iidx, "y_bet"] = bdf.loc[iidx, "y_inv"].to_numpy()
        d.loc[iidx, "model_bet"] = bdf.loc[iidx, "model_inv"].to_numpy()
        d.loc[iidx, "mid_bet"] = 1.0 - d.loc[iidx, "mid_bet"].to_numpy()
    return d


def fit_theta(cand_bets, train_mask, grid, default, min_n=100):
    """Choose theta maximizing train post-fee ROI; fall back to default."""
    tr = cand_bets.loc[cand_bets.index.isin(bdf.index[train_mask])]
    best_theta, best_roi, best_n = default, None, 0
    for th in grid:
        sub = apply_dirs(tr[tr["score"].abs() >= abs(th)])
        if len(sub) < min_n:
            continue
        m = eval_bets(sub, seed=SEED + int(abs(th) * 1000))
        r = m["roi_post_fee"]
        if r is not None and r > 0 and (best_roi is None or r > best_roi):
            best_theta, best_roi, best_n = th, r, len(sub)
    return float(best_theta), {"train_best_roi": best_roi, "train_best_n": best_n, "grid": list(grid)}


# Pre-build score frames for fitted variants
nm = bdf["is_nm"]
acc_ok = bdf["side_mid_accel"].notna()
st = nm & bdf["market"].isin(["SPREAD", "TOTAL"]) & acc_ok
cand_P1 = make_bets(st, +1)
cand_P1["score"] = bdf.loc[st, "side_mid_accel"].to_numpy(float)
cand_P1["dir"] = -np.sign(cand_P1["score"].to_numpy(float))

cand_C3 = make_bets(acc_ok, +1)
cand_C3["score"] = bdf.loc[acc_ok, "side_mid_accel"].to_numpy(float)
cand_C3["dir"] = np.sign(cand_C3["score"].to_numpy(float))

xm_ok = (bdf["market"] == "SPREAD") & (bdf["selection"] == "home") & (bdf["main_line_rank"] == 1) & bdf["xm_divergence"].notna()
cand_C1 = make_bets(xm_ok, +1)
cand_C1["score"] = bdf.loc[xm_ok, "xm_divergence"].to_numpy(float)
cand_C1["dir"] = np.sign(bdf.loc[xm_ok, "d_spread_home"].to_numpy(float))

late_ok = (bdf["period"] >= 3) & bdf["sec_rem"].notna()
cand_C2a = make_bets(late_ok & (bdf["side_mid"] >= 0.70), +1)
cand_C2a["score"] = -bdf.loc[late_ok & (bdf["side_mid"] >= 0.70), "sec_rem"].to_numpy(float)
cand_C2a["dir"] = np.ones(len(cand_C2a))

pbp_ok = nm & (bdf["market"] == "TOTAL") & bdf["pbp_pts_240"].notna() & (bdf["side"] == "NO")
cand_C5 = make_bets(pbp_ok, +1)
cand_C5["score"] = bdf.loc[pbp_ok, "pbp_pts_240"].to_numpy(float)
cand_C5["dir"] = np.ones(len(cand_C5))

DEFS = {
    "P1_accel_fade_nearmiss_inverse": "near-miss rank2-5 SPREAD/TOTAL, |side_mid acceleration|>=theta (fit walk-forward), INVERSE side of accelerating move",
    "C1_xmarket_spread_follow": "SPREAD home main line, |15m spread-vs-ML divergence|>=theta (fit), follow spread direction",
    "C2a_late_favorite": "period>=3, side_mid>=0.70, sec_rem<=theta (fit), buy current side",
    "C2b_late_heavy_fav_inverse": "period>=3, side_mid>=0.88, sec_rem<=600, buy INVERSE side",
    "C3_accel_follow_all": "all rows, |side_mid acceleration|>=theta (fit), FOLLOW direction",
    "C4a_wide_spread_nearmiss_NO": "ticker_spread>=0.04, main_line_rank2-5, buy NO side",
    "C4b_tight_spread_nearmiss_NO": "ticker_spread<=0.02, main_line_rank2-5, buy NO side",
    "C5a_hot_pace_total_NO": "causal ESPN PBP points in last 240s>=theta (fit), TOTAL near-miss, buy NO side",
    "C6_rank_drift_away_NO": "main_line_rank2-5, rank_chg>=+1 vs prior same-ticker quote, buy NO side",
    "B1_all_yes_baseline": "all base rows, buy YES side",
    "B2_model_edge_ge05_baseline": "all base rows, model-ask>=0.05, buy current side",
    "B3_nearmiss_adjacent_NO": "main_line_rank2-5, buy NO side (prior study V07 baseline)",
    "B4_nearmiss_adjacent_YES": "main_line_rank2-5, buy YES side",
}
FITTED = {
    "P1_accel_fade_nearmiss_inverse": (cand_P1, [0.06, 0.08, 0.10, 0.12], 0.10),
    "C1_xmarket_spread_follow": (cand_C1, [0.06, 0.08, 0.10, 0.12], 0.10),
    "C2a_late_favorite": (cand_C2a, [300.0, 600.0, 900.0], 600.0),
    "C3_accel_follow_all": (cand_C3, [0.06, 0.08, 0.10, 0.12], 0.10),
    "C5a_hot_pace_total_NO": (cand_C5, [12.0, 16.0, 20.0], 16.0),
}


def select_variant(vid, fold):
    if vid in FITTED:
        cand, grid, default = FITTED[vid]
        theta, fit_info = fit_theta(cand, train_mask[fold], grid, default)
        sel = cand[cand["score"].abs() >= abs(theta)]
        sel = sel.loc[sel.index.isin(bdf.index[fold_mask[fold]])]
        fsel = apply_dirs(sel)
        fsel["theta_fit"] = theta
        fsel["fit_info"] = json.dumps({k: v for k, v in fit_info.items()})
        return fsel

    m = fold_mask[fold]
    if vid == "C2b_late_heavy_fav_inverse":
        return make_bets(m & late_ok & (bdf["side_mid"] >= 0.88), -1)
    if vid == "C4a_wide_spread_nearmiss_NO":
        return make_bets(m & nm & (bdf["ticker_spread"] >= 0.04) & (bdf["side"] == "NO"), +1)
    if vid == "C4b_tight_spread_nearmiss_NO":
        return make_bets(m & nm & (bdf["ticker_spread"] <= 0.02) & (bdf["side"] == "NO"), +1)
    if vid == "C6_rank_drift_away_NO":
        return make_bets(m & nm & (bdf["rank_chg"] >= 1) & (bdf["side"] == "NO"), +1)
    if vid == "B1_all_yes_baseline":
        return make_bets(m & (bdf["side"] == "YES"), +1)
    if vid == "B2_model_edge_ge05_baseline":
        return make_bets(m & ((bdf["model"] - bdf["ask"]) >= 0.05), +1)
    if vid == "B3_nearmiss_adjacent_NO":
        return make_bets(m & nm & (bdf["side"] == "NO"), +1)
    if vid == "B4_nearmiss_adjacent_YES":
        return make_bets(m & nm & (bdf["side"] == "YES"), +1)
    raise ValueError(vid)


# ------------------------------------------------------------------ fold Platt calibration (for p_model + Brier skill)
platt_params = {}
for k in FOLDS:
    tr = bdf.loc[train_mask[k], ["model", "y"]].dropna()
    if len(tr) < 100 or tr["y"].nunique() < 2:
        platt_params[k] = (1.0, 0.0)
        continue
    x = np.clip(tr["model"].to_numpy(float), 1e-5, 1 - 1e-5)
    z = np.log(x / (1 - x))
    y = tr["y"].to_numpy(float)
    A = np.column_stack([z, np.ones(len(z))])
    coef = np.linalg.lstsq(A, y, rcond=None)[0]
    platt_params[k] = (float(coef[0]), float(coef[1]))
log(f"platt_params={platt_params}")


def platt(p, fold):
    a, b = platt_params[fold]
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    z = np.log(p / (1 - p))
    return 1.0 / (1.0 + np.exp(-(a * z + b)))


# ------------------------------------------------------------------ evaluate
ledger = []
pred_frames = []
fit_log = {}
for vi, vid in enumerate(DEFS):
    fold_frames = []
    for si, fold in enumerate(FOLDS):
        fsel = select_variant(vid, fold)
        if "theta_fit" in fsel.columns and len(fsel) > 0:
            fit_log.setdefault(vid, {})[fold] = float(fsel["theta_fit"].iloc[0])
        met = eval_bets(fsel, seed=SEED + 1000 * vi + si)
        ledger.append(dict(variant=vid, formal=True, split=fold, definition=DEFS[vid], **met))
        if len(fsel) > 0:
            fsel = fsel.copy()
            if "theta_fit" not in fsel.columns:
                fsel["theta_fit"] = np.nan
            fsel["variant"] = vid
            fsel["fold"] = fold
            fsel["game_id"] = fsel["event_id"].astype(str)
            fsel["p_market"] = fsel["ask_bet"].to_numpy(float)
            fsel["p_model"] = platt(fsel["model_bet"].to_numpy(float), fold)
            fsel["outcome"] = fsel["y_bet"].to_numpy(float)
            fold_frames.append(fsel[["variant", "fold", "game_id", "et_date", "ticker", "market",
                                     "main_line_rank", "p_model", "p_market", "ask_bet", "outcome",
                                     "theta_fit"]].rename(columns={"ask_bet": "ask"}))
    pooled = pd.concat(fold_frames, ignore_index=True) if fold_frames else pd.DataFrame()
    if len(pooled) > 0:
        pooled_bets = pooled.rename(columns={"game_id": "event_id", "ask": "ask_bet", "outcome": "y_bet"})
        met_p = eval_bets(pooled_bets, seed=SEED + 1000 * vi + 99)
        pred_frames.append(pooled)
    else:
        met_p = eval_bets(pooled, seed=SEED + 1000 * vi + 99)
    ledger.append(dict(variant=vid, formal=True, split="OOS_POOLED", definition=DEFS[vid], **met_p))
    log(f"{vid}: pooled n={met_p['n']} roi_post={met_p['roi_post_fee']} p_game={met_p['p_game']} p_date={met_p['p_date']}")

led = pd.DataFrame(ledger)
formal_mask = led["formal"] & led["p_value"].notna() if "p_value" in led.columns else led["formal"] & led["p_game"].notna()
for col, pcol in [("bh_q_game", "p_game"), ("holm_p_game", "p_game"), ("bh_q_date", "p_date"), ("holm_p_date", "p_date")]:
    vals = np.full(len(led), np.nan)
    ok = led["formal"].to_numpy() & led[pcol].notna().to_numpy()
    pvals = led.loc[ok, pcol].to_numpy(float)
    m = len(pvals)
    if m > 0:
        order = np.argsort(pvals, kind="mergesort")
        raw = np.minimum.accumulate((pvals[order] * m / np.arange(1, m + 1))[::-1])[::-1]
        bh = np.empty(m)
        bh[order] = np.minimum(raw, 1.0)
        holm = np.empty(m)
        prev = 0.0
        for rank, i in enumerate(order, start=1):
            prev = max(prev, min(1.0, pvals[i] * (m - rank + 1)))
            holm[i] = prev
        vals[ok] = bh if col.startswith("bh") else holm
    led[col] = vals
led.to_csv(OUT / "multiple_testing_ledger.csv", index=False)
led[["variant", "formal", "split", "n", "games", "dates", "hit_rate", "mean_ask",
     "roi_pre_fee", "roi_post_fee", "ci_game_lo", "ci_game_hi", "p_game", "bh_q_game", "holm_p_game",
     "ci_date_lo", "ci_date_hi", "p_date", "bh_q_date", "holm_p_date"]].to_csv(OUT / "variant_summary.csv", index=False)

if pred_frames:
    preds = pd.concat(pred_frames, ignore_index=True)
    preds.to_csv(OUT / "oos_predictions.csv", index=False)
else:
    preds = pd.DataFrame()

# ------------------------------------------------------------------ calibration (base OOS)
def cal_stats(df, model_col="model", ask_col="ask"):
    y = df["y"].to_numpy(float)
    pm = df[model_col].to_numpy(float)
    pa = df[ask_col].to_numpy(float)
    def brier(p):
        return float(np.mean((np.clip(p, 0, 1) - y) ** 2))
    def logloss(p):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return float(np.mean(-(y * np.log(p) + (1 - y) * np.log1p(-p))))
    edges = np.linspace(0, 1, 11)
    idx = np.clip(np.digitize(np.clip(pm, 0, 1), edges[1:-1]), 0, 9)
    ece = 0.0
    bins = []
    for j in range(10):
        mk = idx == j
        if mk.any():
            pp, yy = float(pm[mk].mean()), float(y[mk].mean())
            ece += (mk.sum() / len(y)) * abs(pp - yy)
            bins.append(dict(bin=f"[{j/10:.1f},{(j+1)/10:.1f})", n=int(mk.sum()), pred=pp, hit=yy))
    return dict(rows=int(len(y)), hit_rate=float(y.mean()), mean_ask=float(pa.mean()), mean_model=float(pm.mean()),
                brier_model=brier(pm), brier_ask=brier(pa), brier_skill_vs_ask=1.0 - brier(pm) / brier(pa),
                logloss_model=logloss(pm), logloss_ask=logloss(pa), ece10_model=ece, bins=bins)


cal = {}
for k in FOLDS:
    cal[k] = cal_stats(bdf.loc[fold_mask[k]])
cal["OOS_POOLED"] = cal_stats(bdf.loc[fold_mask["OOS_A"] | fold_mask["OOS_B"] | fold_mask["OOS_C"]])
json.dump(cal, open(OUT / "calibration.json", "w"), indent=2)

# ------------------------------------------------------------------ leakage & F3-adjacent checks
label_mismatch = int((bdf["y"] + bdf["y_inv"] != 1).sum())
model_complement_err = float(np.max(np.abs(bdf["model"] + bdf["model_inv"] - 1.0)))
fold_chron = all(FOLDS[a][1] < FOLDS[b][0] for a, b in [("OOS_A", "OOS_B"), ("OOS_B", "OOS_C")])
fold_overlap = len(set(bdf.loc[fold_mask["OOS_A"], "event_id"]) & set(bdf.loc[fold_mask["OOS_B"], "event_id"])) + \
               len(set(bdf.loc[fold_mask["OOS_A"], "event_id"]) & set(bdf.loc[fold_mask["OOS_C"], "event_id"])) + \
               len(set(bdf.loc[fold_mask["OOS_B"], "event_id"]) & set(bdf.loc[fold_mask["OOS_C"], "event_id"]))
leakage = dict(
    all_pass=bool(label_mismatch == 0 and model_complement_err < 1e-9 and fold_chron and fold_overlap == 0
                  and future_state >= 0 and lag_check[1] == 0 and et_mismatch == 0),
    raw_panel_rows=int(raw_panel_rows), base_rows=int(base_n),
    label_mismatch=label_mismatch, model_complement_max_err=model_complement_err,
    et_slate_mismatches=et_mismatch, future_state_rows_excluded=int(future_state),
    null_epoch_rows=int(null_epoch), pair_negative_spread=int(pair_checks[1]),
    lag_gap_min_s=float(lag_check[0]) if lag_check[0] is not None else None,
    lag_nonpositive=int(lag_check[1]), fold_chronological=bool(fold_chron),
    fold_game_overlap=int(fold_overlap), has_translated_main_fair=False,
    pbp_wallclock_cap="now <= ts_epoch-2, prev <= ts_epoch-242, max_age<=300s",
    pbp_base_rows=int(pbp_cov[0]), pbp_base_games=int(pbp_cov[1]), pbp_base_dates=int(pbp_cov[2]),
    fit_thresholds_by_fold=fit_log,
)
json.dump(leakage, open(OUT / "leakage_check.json", "w"), indent=2)

# ------------------------------------------------------------------ ex-post near-miss diagnostics
nm_rows = bdf.loc[bdf["is_nm"] & bdf["y"].isin([0, 1])]
nm_loss = nm_rows[(nm_rows["side"] == "YES") & (nm_rows["y"] == 0)]
nm_diag = dict(
    near_miss_rows=int(len(nm_rows)),
    near_miss_loss_rows=int(len(nm_loss)),
    near_miss_loss_share=float(len(nm_loss) / len(nm_rows)) if len(nm_rows) else None,
    inverse_cond_hit_rate=1.0 if len(nm_loss) else None,
    note="ex-post tautological settlement diagnostic only; not executable and excluded from formal tests",
)
json.dump(nm_diag, open(OUT / "nearmiss_diag.json", "w"), indent=2)

summary = dict(
    study_id="FBQ-FS-20261229-1942-0156",
    base_rows=int(base_n), base_games=int(base_games), base_dates=int(base_dates),
    formal_variants=len(DEFS), ledger_cells=int(len(led)),
    p_convention="one-sided cluster-bootstrap P(ROI_post_fee <= 0); small p = evidence of positive edge; BH and Holm over all 52 formal cells",
    pbp_coverage=dict(rows=int(pbp_cov[0]), games=int(pbp_cov[1]), dates=int(pbp_cov[2])),
    calibration_pooled=cal["OOS_POOLED"],
    leakage=leakage, nearmiss_diag=nm_diag, fit_log=fit_log,
)
json.dump(summary, open(OUT / "results.json", "w"), indent=2, default=str)
log("DONE")
