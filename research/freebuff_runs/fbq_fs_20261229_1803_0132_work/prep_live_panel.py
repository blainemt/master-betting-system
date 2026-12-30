#!/usr/bin/env python3
"""Build compact in-game live NBA panel for FBQ-FS-20261229-1455-0084.

Read-only derived inputs:
  research/live_game/forward/dec*/dec*_rows_{spread_total,ml}.jsonl.gz
  research/live_game/forward/ladder_2026-12-15/candle_grid_rows.jsonl.gz
  research/live_game/forward/2026-12-08/v1_forward_rows.jsonl.gz
  research/live_game/forward/*/manifest.json, metrics.json
  research/live_game/capture/2026-12-*.jsonl (NBA game states, dates <= 2026-12-26)

Writes only inside work dir. Keeps local memory light (DuckDB 384MB cap).
"""
import collections
import datetime as dt
import glob
import gzip
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pandas as pd

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/fbq_fs_20261229_1803_0132_work"
INP = WORK / "inputs"
TMP = WORK / "tmp_chunks"
INP.mkdir(parents=True, exist_ok=True)
TMP.mkdir(parents=True, exist_ok=True)
ET = ZoneInfo("America/New_York")
CUTOFF = "2026-12-26"

SPREAD_TOTAL_FILES = [
    ("ladder_dec11_15", ROOT / "research/live_game/forward/ladder_2026-12-15/candle_grid_rows.jsonl.gz", False),
    ("dec16", ROOT / "research/live_game/forward/dec16_2026-12-16/dec16_rows_spread_total.jsonl.gz", False),
    ("dec17_22", ROOT / "research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_spread_total.jsonl.gz", True),
    ("dec23", ROOT / "research/live_game/forward/dec23_2026-12-23/dec23_rows_spread_total.jsonl.gz", True),
    ("dec25", ROOT / "research/live_game/forward/dec25_2026-12-25/dec25_rows_spread_total.jsonl.gz", True),
    ("dec26", ROOT / "research/live_game/forward/dec26_2026-12-26/dec26_rows_spread_total.jsonl.gz", True),
]
ML_FILES = [
    ("dec16", ROOT / "research/live_game/forward/dec16_2026-12-16/dec16_rows_ml.jsonl.gz", False),
    ("dec17_22", ROOT / "research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_ml.jsonl.gz", True),
    ("dec23", ROOT / "research/live_game/forward/dec23_2026-12-23/dec23_rows_ml.jsonl.gz", True),
    ("dec25", ROOT / "research/live_game/forward/dec25_2026-12-25/dec25_rows_ml.jsonl.gz", True),
    ("dec26", ROOT / "research/live_game/forward/dec26_2026-12-26/dec26_rows_ml.jsonl.gz", True),
]


def ep(s: str) -> float:
    s = s.replace("Z", "+00:00")
    d = dt.datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.timestamp()


def et_date(s: str) -> str:
    s = s.replace("Z", "+00:00")
    d = dt.datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(ET).date().isoformat()


# ---------------------------------------------------------------- event map
ev = {}
for p in glob.glob(str(ROOT / "research/live_game/forward/*/manifest.json")):
    m = json.load(open(p))
    for eid, info in m.get("games", {}).items():
        ev[eid] = {
            "event_id": eid,
            "start_utc": info.get("start_utc"),
            "et_date": info.get("et_date") or et_date(info["start_utc"]) if info.get("start_utc") else None,
            "final_home": (info.get("final_home_away") or [None, None])[0],
            "final_away": (info.get("final_home_away") or [None, None])[1],
            "short": None,
        }
for p in [
    ROOT / "research/live_game/forward/dec16_2026-12-16/dec16_metrics.json",
    ROOT / "research/live_game/forward/ladder_2026-12-15/candle_grid_metrics.json",
]:
    m = json.load(open(p))
    for eid, info in m.get("games", {}).items():
        if eid in ev and ev[eid].get("start_utc"):
            continue
        fin = info.get("final_home_away") or [None, None]
        ev[eid] = {
            "event_id": eid,
            "start_utc": info.get("start_utc"),
            "et_date": et_date(info["start_utc"]) if info.get("start_utc") else None,
            "final_home": fin[0],
            "final_away": fin[1],
            "short": info.get("short"),
        }
vm = json.load(open(ROOT / "research/live_game/forward/2026-12-08/v1_forward_metrics.json"))
for e in vm.get("events", []):
    eid = e["event_id"]
    if eid not in ev:
        ev[eid] = {
            "event_id": eid,
            "start_utc": e.get("start"),
            "et_date": et_date(e["start"]) if e.get("start") else None,
            "final_home": None,
            "final_away": None,
            "short": None,
        }
# recompute et_date from start_utc to double-check manifest
for eid, info in ev.items():
    if info.get("start_utc"):
        info["et_date_calc"] = et_date(info["start_utc"])
        if not info.get("et_date"):
            info["et_date"] = info["et_date_calc"]
# Only keep events with slate date <= cutoff
ev_df = pd.DataFrame(list(ev.values()))
ev_df = ev_df[ev_df["et_date"].notna() & (ev_df["et_date"] <= CUTOFF)].copy()
ev_df[["event_id", "start_utc", "et_date", "et_date_calc", "final_home", "final_away"]].to_csv(
    INP / "event_map.csv", index=False
)
print("event map rows", len(ev_df), "et_dates", ev_df["et_date"].nunique())

# ---------------------------------------------------------------- speaker: ladders
con = duckdb.connect()
con.execute("SET memory_limit='384MB'; SET threads=1; SET preserve_insertion_order=false;")
con.execute("SET temp_directory='/tmp/fbq_fs_0132_duck'")
chunks = []
for idx, (src, path, has_pt) in enumerate(SPREAD_TOTAL_FILES):
    cols = {
        "event_id": "VARCHAR", "market": "VARCHAR", "selection": "VARCHAR", "line": "DOUBLE",
        "ticker": "VARCHAR", "ts": "VARCHAR", "age_s": "DOUBLE", "batch_id": "VARCHAR",
        "period": "INTEGER", "sec_rem": "DOUBLE", "tbin": "VARCHAR", "play_wallclock": "VARCHAR",
        "side": "VARCHAR", "model": "DOUBLE", "ask": "DOUBLE", "y": "INTEGER",
    }
    pt_expr = "pt_date" if has_pt else "CAST(NULL AS VARCHAR)"
    if has_pt:
        cols["pt_date"] = "VARCHAR"
    out = TMP / f"st_{idx}.parquet"
    con.execute(
        f"""COPY (
            SELECT '{src}' AS source, event_id, market, selection, line, ticker, ts, age_s,
                   period, sec_rem, tbin, play_wallclock, side, model, ask, y,
                   {pt_expr} AS pt_date, CAST(NULL AS DOUBLE) AS candle_age_s
            FROM read_json_auto('{path}', format='newline_delimited', columns={cols!r})
        ) TO '{out}' (FORMAT PARQUET)"""
    )
    chunks.append(str(out))
for idx, (src, path, has_pt) in enumerate(ML_FILES):
    cols = {
        "event_id": "VARCHAR", "market": "VARCHAR", "selection": "VARCHAR", "line": "DOUBLE",
        "ticker": "VARCHAR", "ts": "VARCHAR", "age_s": "DOUBLE", "batch_id": "VARCHAR",
        "period": "INTEGER", "sec_rem": "DOUBLE", "tbin": "VARCHAR", "play_wallclock": "VARCHAR",
        "side": "VARCHAR", "model": "DOUBLE", "ask": "DOUBLE", "y": "INTEGER",
        "pt_date": "VARCHAR", "candle_age_s": "DOUBLE",
    }
    out = TMP / f"ml_{idx}.parquet"
    con.execute(
        f"""COPY (
            SELECT '{src}_ml' AS source, event_id, market, selection, line, ticker, ts, age_s,
                   period, sec_rem, tbin, play_wallclock, side, model, ask, y,
                   pt_date, candle_age_s
            FROM read_json_auto('{path}', format='newline_delimited', columns={cols!r})
        ) TO '{out}' (FORMAT PARQUET)"""
    )
    chunks.append(str(out))
print("chunks", len(chunks))
chunks_sql = "[" + ",".join(f"'{c}'" for c in chunks) + "]"
con.execute(f"CREATE TABLE raw_ladders AS SELECT * FROM read_parquet({chunks_sql}, union_by_name=true)")
print("raw_ladders", con.execute("SELECT count(*) FROM raw_ladders").fetchone()[0])

# event map table
con.execute(f"CREATE TABLE ev_map AS SELECT * FROM read_csv_auto('{INP/'event_map.csv'}')")

# paired ticker table with split quote, mid, spread; rank within event/market/ts exactly like quote_time_log
con.execute("""
CREATE TABLE pair AS
SELECT ticker, ts, any_value(event_id) AS event_id, any_value(market) AS market,
       any_value(selection) AS selection, any_value(line) AS line,
       max(CASE WHEN side='YES' THEN ask END) AS yes_ask,
       max(CASE WHEN side='NO' THEN ask END) AS no_ask,
       max(CASE WHEN side='YES' THEN model END) AS model_yes,
       max(CASE WHEN side='YES' THEN y END) AS y_yes,
       count(*) AS nraw
FROM raw_ladders
GROUP BY ticker, ts
""")
con.execute("""
ALTER TABLE pair ADD COLUMN mid DOUBLE;
UPDATE pair SET mid = (yes_ask + 1.0 - no_ask) / 2.0;
ALTER TABLE pair ADD COLUMN spread DOUBLE;
UPDATE pair SET spread = yes_ask + no_ask - 1.0;
ALTER TABLE pair ADD COLUMN rank_valid BOOLEAN;
UPDATE pair SET rank_valid = (yes_ask IS NOT NULL AND no_ask IS NOT NULL AND yes_ask > 0 AND yes_ask < 1 AND (1.0 - no_ask) > 0);
""")
con.execute("""
CREATE TABLE pair_rank AS
SELECT *,
       CASE WHEN market='ML' THEN 1.0
            WHEN rank_valid THEN CAST(row_number() OVER (
                PARTITION BY event_id, market, ts
                ORDER BY CASE WHEN rank_valid THEN abs(mid - 0.5) ELSE 1e9 END, ticker
            ) AS DOUBLE)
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
       CASE WHEN r.side='NO' THEN p.yes_ask ELSE p.no_ask END AS ask_listed_yes,
       m.et_date, m.start_utc, m.final_home, m.final_away,
       epoch(CAST(strptime(replace(r.ts,'Z','+0000'), '%Y-%m-%dT%H:%M:%S%z') AS TIMESTAMPTZ)) AS ts_epoch,
       epoch(CAST(strptime(replace(r.play_wallclock,'Z','+0000'), '%Y-%m-%dT%H:%M:%S%z') AS TIMESTAMPTZ)) AS play_epoch
FROM raw_ladders r
LEFT JOIN pair_rank p ON r.ticker = p.ticker AND r.ts = p.ts
LEFT JOIN ev_map m ON r.event_id = CAST(m.event_id AS VARCHAR)
WHERE m.et_date IS NOT NULL AND CAST(m.et_date AS VARCHAR) <= '2026-12-26'
""")
# fix timestamp parse robustly via python later? check null epochs
print("panel", con.execute("SELECT count(*) FROM panel").fetchone()[0])
print("null ts_epoch", con.execute("SELECT count(*) FROM panel WHERE ts_epoch IS NULL").fetchone()[0])

# ---------------------------------------------------------------- capture NBA states
cap_rows = []
bad = 0
for p in sorted(glob.glob(str(ROOT / "research/live_game/capture/2026-12-*.jsonl"))):
    day = os.path.basename(p)[:10]
    if day > CUTOFF:
        continue
    for line in open(p):
        try:
            r = json.loads(line)
        except Exception:
            bad += 1
            continue
        if r.get("league") != "nba":
            continue
        cap_rows.append((
            r.get("event_id"), ep(r["fetched_at"]), r.get("fetched_at"), r.get("margin_home"),
            r.get("total"), r.get("period"), r.get("clock_sec"), r.get("poss_est_total"),
            r.get("home_score"), r.get("away_score"), bool(r.get("is_final")), r.get("status"),
        ))
cap_df = pd.DataFrame(cap_rows, columns=[
    "event_id", "cap_epoch", "fetched_at", "margin_home", "total", "period_cap",
    "clock_sec_cap", "poss_est_total", "home_score", "away_score", "is_final", "status",
])
cap_df = cap_df.sort_values(["event_id", "cap_epoch"]).reset_index(drop=True)
cap_df.to_parquet(INP / "cap_nba.parquet", index=False)
print("capture nba rows", len(cap_df), "bad lines", bad, "events", cap_df["event_id"].nunique())

# unique (event_id, ts, ts_epoch) keys
con.execute("CREATE TABLE keys AS SELECT DISTINCT event_id, ts, ts_epoch FROM panel")
con.execute(f"CREATE TABLE cap AS SELECT * FROM read_parquet('{INP/'cap_nba.parquet'}')")
# as-of join state at <= ts
con.execute("""
CREATE TABLE key_state AS
SELECT k.event_id, k.ts, k.ts_epoch, c.cap_epoch, c.margin_home, c.total,
       c.period_cap, c.clock_sec_cap, c.poss_est_total, c.is_final,
       k.ts_epoch - c.cap_epoch AS cap_age_s
FROM keys k
ASOF LEFT JOIN cap c ON k.event_id = CAST(c.event_id AS VARCHAR) AND k.ts_epoch >= c.cap_epoch
""")
# prior state at <= ts-180 (for recent scoring run, secondary diagnostic)
con.execute("""
CREATE TABLE key_prior AS
SELECT k.event_id, k.ts, k.ts_epoch, c.cap_epoch AS prior_epoch, c.margin_home AS prior_margin,
       c.total AS prior_total
FROM keys k
ASOF LEFT JOIN cap c ON k.event_id = CAST(c.event_id AS VARCHAR) AND (k.ts_epoch - 180.0) >= c.cap_epoch
""")
con.execute("ALTER TABLE panel ADD COLUMN state_margin DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN state_total DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN state_period INTEGER")
con.execute("ALTER TABLE panel ADD COLUMN state_clock DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN state_age_s DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN state_ok BOOLEAN")
con.execute("ALTER TABLE panel ADD COLUMN run_total_180 DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN run_margin_180 DOUBLE")
con.execute("""
UPDATE panel SET
  state_margin = CASE WHEN ks.cap_age_s IS NOT NULL AND ks.cap_age_s >= 0 AND ks.cap_age_s <= 180 THEN ks.margin_home END,
  state_total  = CASE WHEN ks.cap_age_s IS NOT NULL AND ks.cap_age_s >= 0 AND ks.cap_age_s <= 180 THEN ks.total END,
  state_period = CASE WHEN ks.cap_age_s IS NOT NULL AND ks.cap_age_s >= 0 AND ks.cap_age_s <= 180 THEN ks.period_cap END,
  state_clock  = CASE WHEN ks.cap_age_s IS NOT NULL AND ks.cap_age_s >= 0 AND ks.cap_age_s <= 180 THEN ks.clock_sec_cap END,
  state_age_s  = CASE WHEN ks.cap_age_s IS NOT NULL AND ks.cap_age_s >= 0 AND ks.cap_age_s <= 180 THEN ks.cap_age_s END,
  state_ok     = (ks.cap_age_s IS NOT NULL AND ks.cap_age_s >= 0 AND ks.cap_age_s <= 180)
FROM key_state ks
WHERE panel.event_id = ks.event_id AND panel.ts = ks.ts
""")
con.execute("""
UPDATE panel SET
  run_total_180 = CASE WHEN state_ok AND kp.prior_epoch IS NOT NULL AND (panel.ts_epoch - kp.prior_epoch) <= 420
                       THEN state_total - kp.prior_total END,
  run_margin_180 = CASE WHEN state_ok AND kp.prior_epoch IS NOT NULL AND (panel.ts_epoch - kp.prior_epoch) <= 420
                        THEN state_margin - kp.prior_margin END
FROM key_prior kp
WHERE panel.event_id = kp.event_id AND panel.ts = kp.ts
""")
# state_age_quote = quote ts - play_wallclock (leakage sign check)
con.execute("ALTER TABLE panel ADD COLUMN state_age_quote DOUBLE")
con.execute("UPDATE panel SET state_age_quote = ts_epoch - play_epoch")
con.execute("ALTER TABLE panel ADD COLUMN final_total DOUBLE")
con.execute("UPDATE panel SET final_total = final_home + final_away")
con.execute("ALTER TABLE panel ADD COLUMN final_margin DOUBLE")
con.execute("UPDATE panel SET final_margin = final_home - final_away")

# ---------------------------------------------------------------- causal lag / price-momentum features
# Built strictly from earlier quote rows of the same ticker (ts_epoch strictly increasing).
con.execute("""
CREATE TABLE ticker_lag AS
SELECT ticker, ts, ts_epoch, ticker_mid AS mid,
       LAG(ticker_mid) OVER (PARTITION BY ticker ORDER BY ts_epoch) AS prev_mid,
       LAG(ts_epoch) OVER (PARTITION BY ticker ORDER BY ts_epoch) AS prev_ts_epoch,
       LAG(ticker_mid, 2) OVER (PARTITION BY ticker ORDER BY ts_epoch) AS prev2_mid,
       LAG(ts_epoch, 2) OVER (PARTITION BY ticker ORDER BY ts_epoch) AS prev2_ts_epoch
FROM (
    SELECT DISTINCT ticker, ts, ts_epoch, ticker_mid
    FROM panel
    WHERE ticker IS NOT NULL AND ts_epoch IS NOT NULL AND ticker_mid IS NOT NULL
)
""")
con.execute("ALTER TABLE panel ADD COLUMN prev_mid DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN prev_ts_epoch DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN prev2_mid DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN prev2_ts_epoch DOUBLE")
con.execute("""
UPDATE panel SET
  prev_mid = tl.prev_mid,
  prev_ts_epoch = tl.prev_ts_epoch,
  prev2_mid = tl.prev2_mid,
  prev2_ts_epoch = tl.prev2_ts_epoch
FROM ticker_lag tl
WHERE panel.ticker = tl.ticker AND panel.ts = tl.ts
""")
con.execute("ALTER TABLE panel ADD COLUMN lag_gap_s DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN lag2_gap_s DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN side_mid DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN prev_side_mid DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN side_mid_chg_5m DOUBLE")
con.execute("ALTER TABLE panel ADD COLUMN side_mid_chg_10m DOUBLE")
con.execute("""
UPDATE panel SET
  lag_gap_s = ts_epoch - prev_ts_epoch,
  lag2_gap_s = ts_epoch - prev2_ts_epoch,
  side_mid = CASE WHEN side='YES' THEN ticker_mid ELSE 1.0 - ticker_mid END,
  prev_side_mid = CASE WHEN side='YES' THEN prev_mid ELSE 1.0 - prev_mid END
""")
con.execute("""
UPDATE panel SET
  side_mid_chg_5m = CASE WHEN lag_gap_s IS NOT NULL AND lag_gap_s >= 60 AND lag_gap_s <= 900
                         THEN side_mid - prev_side_mid END,
  side_mid_chg_10m = CASE WHEN lag2_gap_s IS NOT NULL AND lag2_gap_s >= 60 AND lag2_gap_s <= 1200
                          THEN side_mid - (CASE WHEN side='YES' THEN prev2_mid ELSE 1.0 - prev2_mid END) END
""")
meta_lag = con.execute("""
SELECT count(*) AS rows,
       sum(CASE WHEN side_mid_chg_5m IS NOT NULL THEN 1 ELSE 0 END) AS rows_with_5m_lag,
       min(lag_gap_s) AS lag_gap_min, max(lag_gap_s) AS lag_gap_max
FROM panel
""").fetchone()
print("lag features:", meta_lag)

# write final live panel
con.execute(f"COPY panel TO '{INP/'panel_live.parquet'}' (FORMAT PARQUET)")

# ---------------------------------------------------------------- v1 rows (train-only early dates)
con.execute("CREATE TABLE raw_v1 AS SELECT * FROM read_json_auto("
            f"'{ROOT/'research/live_game/forward/2026-12-08/v1_forward_rows.jsonl.gz'}', "
            "format='newline_delimited', columns={"
            "'event_id':'VARCHAR','timestamp':'VARCHAR','market':'VARCHAR','selection':'VARCHAR',"
            "'line':'DOUBLE','period':'INTEGER','sec_rem':'DOUBLE','in_ot':'BOOLEAN',"
            "'play_wallclock':'VARCHAR','result':'INTEGER','model':'DOUBLE','pregame':'DOUBLE',"
            "'market_mid':'DOUBLE','ask':'DOUBLE'})")
con.execute("""
CREATE TABLE panel_v1 AS
SELECT 'v1_dec02_08' AS source, r.event_id, r.market, r.selection, r.line,
       CAST(NULL AS VARCHAR) AS ticker, r.timestamp AS ts, CAST(NULL AS DOUBLE) AS age_s,
       r.period, r.sec_rem, CAST(NULL AS VARCHAR) AS tbin, r.play_wallclock,
       'ROW' AS side, r.model, r.ask, r.result AS y,
       CAST(NULL AS DOUBLE) AS candle_age_s, r.market_mid AS ticker_mid,
       CAST(NULL AS DOUBLE) AS ticker_spread, CAST(NULL AS DOUBLE) AS main_line_rank,
       r.pregame, m.et_date, m.start_utc,
       epoch(CAST(r.timestamp AS TIMESTAMPTZ)) AS ts_epoch,
       epoch(CAST(r.play_wallclock AS TIMESTAMPTZ)) AS play_epoch
FROM raw_v1 r
LEFT JOIN ev_map m ON r.event_id = CAST(m.event_id AS VARCHAR)
WHERE m.et_date IS NOT NULL AND CAST(m.et_date AS VARCHAR) <= '2026-12-26'
""")
con.execute("ALTER TABLE panel_v1 ADD COLUMN state_age_quote DOUBLE")
con.execute("UPDATE panel_v1 SET state_age_quote = ts_epoch - play_epoch")
con.execute(f"COPY panel_v1 TO '{INP/'panel_v1.parquet'}' (FORMAT PARQUET)")

# summaries for meta
meta = {}
meta["panel_live_rows"] = int(con.execute("SELECT count(*) FROM panel").fetchone()[0])
meta["panel_live_games"] = int(con.execute("SELECT count(distinct event_id) FROM panel").fetchone()[0])
meta["panel_live_et_dates"] = int(con.execute("SELECT count(distinct et_date) FROM panel").fetchone()[0])
meta["panel_live_date_min"] = str(con.execute("SELECT min(et_date) FROM panel").fetchone()[0])
meta["panel_live_date_max"] = str(con.execute("SELECT max(et_date) FROM panel").fetchone()[0])
meta["rows_by_market"] = {str(a): int(b) for a, b in con.execute("SELECT market, count(*) FROM panel GROUP BY 1 ORDER BY 1").fetchall()}
meta["rows_by_side"] = {str(a): int(b) for a, b in con.execute("SELECT side, count(*) FROM panel GROUP BY 1 ORDER BY 1").fetchall()}
meta["rows_by_source"] = {str(a): int(b) for a, b in con.execute("SELECT source, count(*) FROM panel GROUP BY 1 ORDER BY 1").fetchall()}
meta["state_ok_rows"] = int(con.execute("SELECT count(*) FROM panel WHERE state_ok").fetchone()[0])
meta["state_ok_dates"] = int(con.execute("SELECT count(distinct et_date) FROM panel WHERE state_ok").fetchone()[0])
meta["state_rows_with_final_scores"] = int(con.execute("SELECT count(*) FROM panel WHERE state_ok AND final_home IS NOT NULL").fetchone()[0])
meta["state_age_quote_negative_rows"] = int(con.execute("SELECT count(*) FROM panel WHERE state_age_quote < 0").fetchone()[0])
meta["state_age_quote_negative_by_source"] = {str(a): int(b) for a, b in con.execute("SELECT source, count(*) FROM panel WHERE state_age_quote < 0 GROUP BY 1 ORDER BY 1").fetchall()}
meta["state_age_quote_quantiles"] = [float(x) for x in con.execute("SELECT quantile_cont(state_age_quote, [0.05,0.5,0.95]) FROM panel WHERE state_age_quote IS NOT NULL").fetchone()[0]]
meta["pair_mid_spread_quantiles"] = [float(x) for x in con.execute("SELECT quantile_cont(ticker_spread, [0.05,0.5,0.95]) FROM panel WHERE ticker_spread IS NOT NULL").fetchone()[0]]
meta["main_line_rank_counts"] = {str(a): int(b) for a, b in con.execute(
    "SELECT CASE WHEN main_line_rank IS NULL THEN 'NULL' WHEN main_line_rank=1 THEN '1_main' "
    "WHEN main_line_rank BETWEEN 2 AND 5 THEN '2_5_near' ELSE '6p_far' END AS bucket, count(*) "
    "FROM panel GROUP BY 1 ORDER BY 1").fetchall()}
meta["v1_rows"] = int(con.execute("SELECT count(*) FROM panel_v1").fetchone()[0])
meta["v1_games"] = int(con.execute("SELECT count(distinct event_id) FROM panel_v1").fetchone()[0])
meta["v1_et_dates"] = int(con.execute("SELECT count(distinct et_date) FROM panel_v1").fetchone()[0])
meta["v1_date_min"] = str(con.execute("SELECT min(et_date) FROM panel_v1").fetchone()[0])
meta["v1_date_max"] = str(con.execute("SELECT max(et_date) FROM panel_v1").fetchone()[0])
meta["v1_state_age_quote_negative_rows"] = int(con.execute("SELECT count(*) FROM panel_v1 WHERE state_age_quote < 0").fetchone()[0])
meta["bad_capture_lines"] = bad
meta["rows_with_5m_lag"] = int(con.execute("SELECT count(*) FROM panel WHERE side_mid_chg_5m IS NOT NULL").fetchone()[0])
meta["rows_with_10m_lag"] = int(con.execute("SELECT count(*) FROM panel WHERE side_mid_chg_10m IS NOT NULL").fetchone()[0])
meta["lag_gap_s_quantiles"] = [float(x) for x in con.execute("SELECT quantile_cont(lag_gap_s, [0.05,0.5,0.95]) FROM panel WHERE lag_gap_s IS NOT NULL").fetchone()[0]]
json.dump(meta, open(WORK / "prep_meta.json", "w"), indent=2, default=str)
print(json.dumps(meta, indent=2, default=str))
con.close()
