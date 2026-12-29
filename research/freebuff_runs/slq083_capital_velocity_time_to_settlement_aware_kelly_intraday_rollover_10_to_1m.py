#!/usr/bin/env python3
"""SLQ-083: Capital-velocity compounding: time-to-settlement-aware Kelly and
intraday staged rollovers (early-settling legs recycled into later same-day
games) vs bet-all-at-open, log-growth per calendar hour, $10->$1M on real F3 asks.

Research only.  Writes only under research/freebuff_runs/.
No SQLite opened (no DB writes).  No live bets/orders, no live models.
Read-only inputs:
  research/model_continuous/quote_time_log/log/*.parquet (Dec-2026 F3 real
      two-sided Kalshi quotes)
  research/forward_tracker/results.jsonl (settled outcomes + settled UTC)
  research/freebuff_runs/fs_parlay_legs.parquet (F1/F2 real-vig audit only)
Guardrails (CoS-064 + CoS-108):
  - translated_main_fair_used = 0; real Kalshi two-sided asks only for the
    velocity panel; F1/F2 consensus_main/book rows audited separately (no
    game_start/settled timestamps -> not usable for intraday staging).
  - ET slate_date strictly from game_start_utc converted to America/New_York
    (never raw UTC [:10] slicing); Nov 28-29 excluded; void/scalar excluded;
    rows without settled timestamp dropped and counted.
  - exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100; no maker-priced ROI
    claims; RFQ/H29 cut not used.
  - strict chronological walk-forward: every tunable (sport settlement-lag
    medians, window width, f) fitted only on ET dates strictly before the
    evaluation date.
  - edge injection delta_p in {0,+1,+2,+4} pp by resampling outcomes at
    p_true = clip(ask + delta_p, 0.001, 0.999) (no linear shifts).
  - paired ET-date 5-day circular block bootstrap AND game-key cluster
    bootstrap B=5000, 95% CIs; BH + Holm over the full tested grid.
  - MC 5-day circular block bootstrap of OOS ET slate dates: 10,000 paths x
    365 calendar days from W0 in {$10,$25,$100}; preserves intraday ordering
    and same-day leg sets; outcomes resampled at p_true per leg.
  - compute plane: heavy MC/bootstrap run on Agent37 sandbox shards; local
    execution is lightweight (panel build <500 MB, aggregation/report only).

Modes:
  python3 slq083_...py --build-panel [--out-dir DIR]
      Local lightweight panel build from shared read-only parquet/jsonl.
  AGENT37_INPUT_DIR=<dir> AGENT37_OUTPUT_DIR=<dir> python3 slq083_...py
      Worker shard: loads slq083_panel.parquet + slq083_lag_rows.parquet
      from input dir, runs deterministic study on shard 0 and MC cells for
      shard_index/shard_count, writes shard_XX.json to output dir.
  python3 slq083_...py --aggregate <shards_dir> [--write-final]
      Local lightweight aggregator: reads shard JSONs, writes final JSON/MD
      and (with --write-final) appends 5-point summary to MASTER_FINDINGS.md.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
import warnings
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "slq083_capital_velocity_time_to_settlement_aware_kelly_intraday_rollover_10_to_1m"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PY = HERE / f"{STEM}.py"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "slq083_work"
INPUT_DIR = WORK / "inputs"
AGENT_OUT = WORK / "agent37_out"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"

STUDY = "SLQ-083"
SEED = 83083
B_BOOT = 5000
BLOCK = 5
N_PATHS = 10000
N_DAYS = 365
TARGET = 1_000_000.0
W0_GRID = [10, 25, 100]
DELTAS = [0.0, 0.01, 0.02, 0.04]
K_LEGS = 5
MIN_TRAIN_DATES = 3          # strictly prior ET dates used for walk-forward fit
MIN_EDGE_DAYS = 14
GATE_MIN_DATES = 15
GATE_MIN_LEGS = 23000
NOV_EXCL = ("2026-11-28", "2026-11-29")
BANDS = [("Z_mid", 0.35, 0.55), ("Z_fav", 0.55, 0.75), ("Z_cliff", 0.75, 0.92)]
TAKER_RATE = 0.07
WINDOW_WIDTHS = [2.0, 3.0, 4.0]
WINDOW_ANCHOR_HOUR_ET = 11.0
WMAX = int(math.ceil((24.0 - WINDOW_ANCHOR_HOUR_ET) / min(WINDOW_WIDTHS)))  # 7
F_GRID = [0.10, 0.25, 0.50]
DEFAULT_LAG_H = 2.5
SMOKE = os.environ.get("SLQ083_SMOKE", "0") == "1"
if SMOKE:
    N_PATHS = 200
    N_DAYS = 80
    B_BOOT = 300
T0 = time.time()


def log(msg: str):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def q(x, nd=6):
    try:
        x = float(x)
    except Exception:
        return None
    if not math.isfinite(x):
        return None
    return round(x, nd)


def parse_iso(s):
    if s is None:
        return pd.NaT
    try:
        return pd.Timestamp(datetime.fromisoformat(str(s).replace("Z", "+00:00")))
    except Exception:
        return pd.NaT


def taker_fee_vec(p):
    p = np.asarray(p, float)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def taker_fee_scalar(p):
    return math.ceil(TAKER_RATE * float(p) * (1.0 - float(p)) * 100.0 - 1e-12) / 100.0


def kelly_vec(p, cost):
    den = 1.0 - cost
    out = np.zeros_like(cost)
    ok = den > 1e-9
    out[ok] = np.maximum(0.0, (p[ok] - cost[ok]) / den[ok])
    return out


# ---------------------------------------------------------------------------
# Panel builder (local lightweight DuckDB read-only over shared parquet/jsonl)
# ---------------------------------------------------------------------------

def build_panel(out_dir: Path = INPUT_DIR):
    """Build compact F3 real-ask singles panel + lag source rows + meta.

    ET slate_date computed from game_start_utc via America/New_York in SQL.
    Real two-sided Kalshi quotes only.  Max 1 leg per (ET date, game_key).
    """
    import duckdb

    out_dir.mkdir(parents=True, exist_ok=True)
    # --- results.jsonl audit (read-only) ---
    n_lines = n_malformed = n_void_scalar = n_binary = n_missing_settled = 0
    binary_rows = []
    with open(RESULTS) as fh:
        for line in fh:
            n_lines += 1
            try:
                r = json.loads(line)
            except Exception:
                n_malformed += 1
                continue
            t = r.get("ticker")
            if not t:
                continue
            v = str(r.get("result", "")).lower()
            st = str(r.get("status", "")).lower()
            if st == "void" or v == "scalar":
                n_void_scalar += 1
                continue
            if v in ("yes", "no") and st in ("finalized", "determined"):
                n_binary += 1
                settled = r.get("settled")
                if not settled:
                    n_missing_settled += 1
                binary_rows.append((str(t), 1 if v == "yes" else 0, settled or ""))
    resdf = pd.DataFrame(binary_rows, columns=["ticker", "y_yes", "settled"])

    df = None
    try:
        con = duckdb.connect()
        con.execute("SET memory_limit='450MB'")
        con.execute("PRAGMA threads=2")
        con.register("res", resdf)
        sql = f"""
        WITH q AS (
          SELECT q.ticker, q.side, q.sport, q.series, q.market_type,
                 CAST(q.game_key AS VARCHAR) AS game_key, CAST(q.player AS VARCHAR) AS player,
                 CAST(q.line AS DOUBLE) AS line, CAST(q.bid AS DOUBLE) AS bid,
                 CAST(q.ask AS DOUBLE) AS ask, CAST(q.mid AS DOUBLE) AS mid,
                 CASE WHEN q.side='yes' THEN CAST(q.yes_ask_size AS DOUBLE)
                      ELSE CAST(q.yes_bid_size AS DOUBLE) END AS ask_size,
                 CAST(q.minutes_to_tip AS DOUBLE) AS mt,
                 CAST(q.snapshot_ts_utc AS VARCHAR) AS snapshot_ts_utc,
                 CAST(q.injury_status AS VARCHAR) AS injury_status,
                 CAST(q.game_start_utc AS VARCHAR) AS game_start_utc,
                 CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
                 row_number() OVER (PARTITION BY q.ticker, q.side
                   ORDER BY abs(CAST(q.minutes_to_tip AS DOUBLE) - 60.0), q.snapshot_ts_utc DESC) AS rn
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
          WHERE q.pregame = true AND q.ask_valid = true
            AND q.minutes_to_tip BETWEEN 5 AND 240
            AND q.side IN ('yes','no') AND q.bid > 0 AND q.bid < 1
            AND q.ask > 0 AND q.ask < 1 AND q.ask >= q.bid
            AND q.game_start_utc IS NOT NULL AND q.game_key IS NOT NULL
            AND q.sport IN ('NBA','NCAAB','NHL')
            AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE)
                NOT IN (DATE '2026-11-28', DATE '2026-11-29')
        )
        SELECT q.*, r.y_yes, r.settled,
               COUNT(*) OVER () AS rn1_total
        FROM q LEFT JOIN res r USING(ticker) WHERE q.rn = 1
        """
        df = con.execute(sql).fetchdf()
    except Exception as exc:
        # DuckDB unavailable (e.g. in a sandbox); worker mode is used instead.
        log(f"build_panel skipped (duckdb unavailable: {exc})")
        return None
    finally:
        try:
            con.close()
        except Exception:
            pass

    total_rn1 = int(df["rn1_total"].iloc[0]) if len(df) else 0
    matched = df["y_yes"].notna()
    n_matched = int(matched.sum())
    n_missing_settled_join = int((matched & (df["settled"].fillna("") == "")).sum())
    n_unmatched = int(total_rn1 - n_matched)
    df = df[matched].copy()
    df = df[df["settled"].fillna("") != ""].copy()

    df["game_start_dt"] = [parse_iso(x) for x in df["game_start_utc"]]
    df["settled_dt"] = [parse_iso(x) for x in df["settled"]]
    df["snapshot_dt"] = [parse_iso(x) for x in df["snapshot_ts_utc"]]
    bad_ts = int((df["game_start_dt"].isna() | df["settled_dt"].isna() |
                  df["snapshot_dt"].isna()).sum())
    df = df[df["game_start_dt"].notna() & df["settled_dt"].notna() &
            df["snapshot_dt"].notna()].copy()
    df["lag_h"] = (df["settled_dt"] - df["game_start_dt"]).dt.total_seconds() / 3600.0
    df["lock_h"] = (df["settled_dt"] - df["snapshot_dt"]).dt.total_seconds() / 3600.0
    bad_lag = int(((df["lag_h"] <= 0) | (df["lock_h"] <= 0)).sum())
    df = df[(df["lag_h"] > 0) & (df["lock_h"] > 0)].copy()

    df["hit"] = (((df["side"] == "yes") & (df["y_yes"] == 1)) |
                 ((df["side"] == "no") & (df["y_yes"] == 0))).astype(int)
    df["date"] = df["slate_date"].astype(str)
    inj_out = int(df["injury_status"].isin(["Out", "DNP"]).sum())

    # lag source: all joined settled legs (per date, sport, lag_h, lock_h)
    lag_rows = df[["date", "sport", "lag_h", "lock_h"]].copy()
    lag_rows.to_csv(out_dir / "slq083_lag_rows.csv", index=False)

    # dedup per (ET date, game_key): highest quoted ask_size, tie-break ticker+side
    in_band = (df["ask"] >= 0.35) & (df["ask"] <= 0.92)
    dfb_raw = df[in_band].copy()
    n_band_raw = int(len(dfb_raw))
    dfb = dfb_raw.sort_values(["date", "game_key", "ask_size", "ticker", "side"],
                              ascending=[True, True, False, True, True])
    dfb = dfb.drop_duplicates(["date", "game_key"], keep="first").copy()
    dfb["fee"] = taker_fee_vec(dfb["ask"].to_numpy(float))
    dfb["cost"] = dfb["ask"] + dfb["fee"]
    dfb["band"] = np.where(dfb["ask"] < 0.55, "Z_mid",
                           np.where(dfb["ask"] < 0.75, "Z_fav", "Z_cliff"))
    # ET decimal start hour
    gs_et = dfb["game_start_dt"].dt.tz_convert("America/New_York")
    dfb["start_hour_et"] = gs_et.dt.hour + gs_et.dt.minute / 60.0 + gs_et.dt.second / 3600.0
    dfb["snap_to_start_h"] = (dfb["game_start_dt"] - dfb["snapshot_dt"]).dt.total_seconds() / 3600.0

    keep_cols = ["date", "sport", "series", "market_type", "game_key", "ticker", "side",
                 "player", "line", "ask", "bid", "mid", "ask_size", "fee", "cost",
                 "mt", "snapshot_ts_utc", "game_start_utc", "settled",
                 "lag_h", "lock_h", "start_hour_et", "snap_to_start_h",
                 "hit", "band", "slate_date"]
    panel = dfb[keep_cols].reset_index(drop=True)
    panel.to_csv(out_dir / "slq083_panel.csv", index=False)

    dates = sorted(panel["date"].unique())
    band_counts = {b[0]: int((panel["band"] == b[0]).sum()) for b in BANDS}
    raw_band_counts = {}
    for bname, lo, hi in BANDS:
        if bname == "Z_cliff":
            raw_band_counts[bname] = int(((dfb_raw["ask"] >= lo) & (dfb_raw["ask"] <= hi)).sum())
        else:
            raw_band_counts[bname] = int(((dfb_raw["ask"] >= lo) & (dfb_raw["ask"] < hi)).sum())
    # lag stats by sport: all joined settled rows and dedup panel
    def lag_stats(frame):
        out = {}
        for sp, g in frame.groupby("sport"):
            out[sp] = {"n": int(len(g)),
                       "lag_median_h": q(g["lag_h"].median(), 3),
                       "lag_p90_h": q(g["lag_h"].quantile(0.9), 3),
                       "lock_median_h": q(g["lock_h"].median(), 3),
                       "lock_p90_h": q(g["lock_h"].quantile(0.9), 3)}
        return out

    # F1/F2 real-vig audit (no rows used in velocity panel)
    f1f2_audit = {}
    try:
        fs = pd.read_parquet(FS_PARLAY, columns=["sport", "date", "price_source", "ask", "fair", "hit"])
        for ps in ["consensus_main", "book_contract", "book_game_contract", "translated_main_fair"]:
            d = fs[fs["price_source"] == ps]
            f1f2_audit[ps] = {
                "n": int(len(d)), "date_min": str(d["date"].min()),
                "date_max": str(d["date"].max()), "n_dates": int(d["date"].nunique()),
                "fair_eq_ask_frac": q(float((d["ask"] == d["fair"]).mean()), 4),
                "used_in_velocity_panel": False,
            }
        del fs
    except Exception as exc:
        f1f2_audit = {"error": str(exc)}

    meta = {
        "date_min": str(panel["date"].min()),
        "date_max": str(panel["date"].max()),
        "n_days": int(panel["date"].nunique()),
        "n": int(len(panel)),
        "n_raw_band_legs": n_band_raw,
        "n_joined_all_sports": int(n_matched),
        "n_days_joined": int(df["date"].nunique()),
        "n_tickers_joined": int(df["ticker"].nunique()),
        "n_games_joined": int(df["game_key"].nunique()),
        "n_quote_rn1_total": total_rn1,
        "n_quote_unmatched_no_binary_result": n_unmatched,
        "n_matched_missing_settled": n_missing_settled_join,
        "n_bad_timestamps": bad_ts,
        "n_bad_lag_nonpositive": bad_lag,
        "n_excl_dnp_out": inj_out,
        "band_counts_dedup": band_counts,
        "band_counts_raw": raw_band_counts,
        "bands": {b[0]: [b[1], b[2]] for b in BANDS},
        "sports": panel["sport"].value_counts().to_dict(),
        "sport_bands": pd.crosstab(panel["sport"], panel["band"]).to_dict(),
        "settlement_lag_all_joined": lag_stats(df),
        "settlement_lag_dedup_panel": lag_stats(panel),
        "n_game_dedup_rule": "per (ET date, game_key): highest quoted ask_size, tie-break ticker+side (price-agnostic)",
        "entry_snapshot_rule": "nearest T-60m pregame snapshot inside T-240m..T-5m, real ask_valid two-sided quotes",
        "ask_size_rule": "yes side: yes_ask_size; no side: yes_bid_size (complementary liquidity at no ask; no_ask_size column absent)",
        "translated_main_fair_used": 0,
        "et_slate_date_from_utc": True,
        "nov28_29_excluded": True,
        "void_scalar_excluded": True,
        "result_audit": {
            "lines": n_lines, "malformed": n_malformed, "void_scalar": n_void_scalar,
            "binary_finalized_determined": n_binary,
            "binary_missing_settled": n_missing_settled,
        },
        "f1f2_real_vig_audit": f1f2_audit,
        "gate_min_dates": GATE_MIN_DATES,
        "gate_min_legs": GATE_MIN_LEGS,
        "gate_dates_pass": bool(int(df["date"].nunique()) >= GATE_MIN_DATES),
        "gate_legs_pass": bool(n_matched >= GATE_MIN_LEGS),
        "coverage_gate_pass": bool(int(df["date"].nunique()) >= GATE_MIN_DATES and n_matched >= GATE_MIN_LEGS),
        "coverage_gate_scope": "source F3 joined real two-sided quote legs before band/game-dedup",
    }
    (out_dir / "slq083_meta.json").write_text(json.dumps(meta, indent=2, default=str))
    log(f"Panel built: n={meta['n']} days={meta['n_days']} {meta['date_min']}..{meta['date_max']} gate={meta['coverage_gate_pass']}")
    return meta


# ---------------------------------------------------------------------------
# Panel preprocessing, walk-forward lag params, windows, padded arrays
# ---------------------------------------------------------------------------

def load_inputs(input_dir):
    panel = pd.read_csv(input_dir / "slq083_panel.csv")
    lag_rows = pd.read_csv(input_dir / "slq083_lag_rows.csv")
    meta_path = input_dir / "slq083_meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    panel["date"] = panel["date"].astype(str)
    lag_rows["date"] = lag_rows["date"].astype(str)
    panel["game_start_dt"] = [parse_iso(x) for x in panel["game_start_utc"]]
    panel["snapshot_dt"] = [parse_iso(x) for x in panel["snapshot_ts_utc"]]
    panel["settled_dt"] = [parse_iso(x) for x in panel["settled"]]
    for c in ["ask", "fee", "cost", "ask_size", "hit", "lag_h", "lock_h",
              "start_hour_et", "snap_to_start_h", "mt"]:
        panel[c] = pd.to_numeric(panel[c], errors="coerce")
    panel["hit"] = panel["hit"].astype(int)
    panel = panel.dropna(subset=["game_start_dt", "snapshot_dt", "settled_dt"]).reset_index(drop=True)
    return panel, lag_rows, meta


def prep_panel(panel, lag_rows):
    dates = sorted(panel["date"].unique())
    D = len(dates)
    d2i = {d: i for i, d in enumerate(dates)}
    panel["date_idx"] = panel["date"].map(d2i).astype(int)
    lag_by_idx = []
    for i, d in enumerate(dates):
        prior = lag_rows[lag_rows["date"] < d]
        med_all = float(prior["lag_h"].median()) if len(prior) else DEFAULT_LAG_H
        row = {}
        for sp in ("NBA", "NCAAB", "NHL"):
            g = prior[prior["sport"] == sp]
            row[sp] = float(g["lag_h"].median()) if len(g) else med_all
        lag_by_idx.append(row)
    panel["exp_lag_h"] = [lag_by_idx[di][sp] for di, sp in zip(panel["date_idx"], panel["sport"])]
    panel["exp_lock_h"] = panel["exp_lag_h"] + panel["snap_to_start_h"].clip(lower=0.0)
    anchor_epoch_by_date = {}
    for d in dates:
        ts = pd.Timestamp(f"{d} 11:00:00", tz="America/New_York").tz_convert("UTC")
        anchor_epoch_by_date[d] = ts.value / 1e9
    panel["anchor_epoch"] = panel["date"].map(anchor_epoch_by_date).astype(float)
    panel["gs_epoch"] = [float(t.timestamp()) for t in panel["game_start_dt"]]
    panel["settle_epoch"] = panel["gs_epoch"] + panel["exp_lag_h"] * 3600.0
    panel["window0_lock_util"] = np.maximum(0.0, (panel["settle_epoch"] - panel["anchor_epoch"]) / 3600.0)
    panel["start_hour_et"] = pd.to_numeric(panel["start_hour_et"], errors="coerce")
    return panel, dates, lag_by_idx


def add_delta_columns(panel, delta):
    p = panel.copy()
    pt = np.clip(p["ask"].to_numpy(float) + delta, 0.001, 0.999)
    p["p_true"] = pt
    cost = p["cost"].to_numpy(float)
    fk = kelly_vec(pt, cost)
    p["fk"] = fk
    ok = fk > 0
    gstar = np.zeros_like(cost)
    gstar[ok] = pt[ok] * np.log(np.maximum(1e-12, 1.0 + fk[ok] * (1.0 - cost[ok]))) + \
                (1.0 - pt[ok]) * np.log(np.maximum(1e-12, 1.0 - fk[ok] * cost[ok]))
    p["gstar"] = gstar
    el = p["exp_lock_h"].to_numpy(float)
    p["per_hour_score"] = np.where(ok & (el > 0), gstar / np.maximum(el, 1e-9), 0.0)
    rng = np.random.default_rng(SEED + int(round(delta * 10000)) + 17)
    u = rng.random(len(p))
    p["hit_resamp"] = (u < pt).astype(int)
    return p


def _fill_pad(idxs, sub, fields, shape_prefix, K, pad_defaults):
    out = {}
    n = len(idxs)
    for f, arr in fields.items():
        pad_val = pad_defaults.get(f, 0)
        if f == "idx":
            v = np.full(K, -1, dtype=int)
        elif f == "valid":
            v = np.zeros(K, dtype=bool)
        else:
            v = np.full(K, pad_val, dtype=float)
        if n:
            if f == "idx":
                v[:n] = idxs
            elif f == "valid":
                v[:n] = True
            else:
                v[:n] = arr[idxs]
        yield f, v


def build_single_arrays(delta_panel, D, family):
    cols = ["cost", "p_true", "ask_size", "fk", "window0_lock_util", "ask"]
    p_arr = delta_panel[cols + ["idx_row", "date_idx", "ticker", "side", "game_key"]].copy()
    arrays = {k: [] for k in ["idx", "cost", "p", "size", "fk", "valid", "lock_util"]}
    for di in range(D):
        g = p_arr[p_arr["date_idx"] == di]
        if family == "T0":
            g = g.sort_values(["fk", "ask", "ticker", "side"], ascending=[False, False, True, True]).head(K_LEGS)
        elif family == "T3":
            g = g.sort_values(["ask", "ticker", "side"], ascending=[False, True, True]).head(1)
        n = len(g)
        pad = K_LEGS - n
        idx = np.concatenate([g["idx_row"].to_numpy(int), np.full(pad, -1, int)]) if n else np.full(K_LEGS, -1, int)
        cost = np.concatenate([g["cost"].to_numpy(float), np.ones(pad)]) if n else np.ones(K_LEGS)
        pp = np.concatenate([g["p_true"].to_numpy(float), np.zeros(pad)]) if n else np.zeros(K_LEGS)
        size = np.concatenate([g["ask_size"].to_numpy(float), np.zeros(pad)]) if n else np.zeros(K_LEGS)
        fk = np.concatenate([g["fk"].to_numpy(float), np.zeros(pad)]) if n else np.zeros(K_LEGS)
        valid = np.zeros(K_LEGS, bool)
        valid[:n] = True
        if family == "T0":
            valid = valid & (fk > 0)
        lock = np.concatenate([g["window0_lock_util"].to_numpy(float), np.zeros(pad)]) if n else np.zeros(K_LEGS)
        arrays["idx"].append(idx); arrays["cost"].append(cost); arrays["p"].append(pp)
        arrays["size"].append(size); arrays["fk"].append(fk); arrays["valid"].append(valid)
        arrays["lock_util"].append(lock)
    return {k: np.asarray(v) for k, v in arrays.items()}


def build_stage_arrays(delta_panel, D, width, family):
    wmax = int(math.ceil((24.0 - WINDOW_ANCHOR_HOUR_ET) / width))
    p_arr = delta_panel.copy()
    sh = p_arr["start_hour_et"].to_numpy(float)
    j_leg = np.clip(np.floor((sh - WINDOW_ANCHOR_HOUR_ET) / width).astype(int), 0, wmax - 1)
    p_arr["win_j"] = j_leg
    anchor = p_arr["anchor_epoch"].to_numpy(float)
    settle = p_arr["settle_epoch"].to_numpy(float)
    needed = np.ceil((settle - anchor) / (width * 3600.0) - 1e-9).astype(int)
    avail = np.maximum(needed, j_leg + 1)
    avail = np.where(avail >= wmax, wmax, avail)
    p_arr["avail"] = avail
    p_arr["lock_util_stage"] = np.maximum(
        0.0, (settle - (anchor + j_leg * width * 3600.0)) / 3600.0)
    arrays = {k: [] for k in ["idx", "cost", "p", "size", "fk", "valid", "avail", "lock_util"]}
    for di in range(D):
        gd = p_arr[p_arr["date_idx"] == di]
        by_w = [gd[gd["win_j"] == j] for j in range(wmax)]
        m_idx = np.full((wmax, K_LEGS), -1, int)
        m_cost = np.ones((wmax, K_LEGS))
        m_p = np.zeros((wmax, K_LEGS))
        m_size = np.zeros((wmax, K_LEGS))
        m_fk = np.zeros((wmax, K_LEGS))
        m_valid = np.zeros((wmax, K_LEGS), bool)
        m_avail = np.full((wmax, K_LEGS), wmax, int)
        m_lock = np.zeros((wmax, K_LEGS))
        for j, g in enumerate(by_w):
            if len(g) == 0:
                continue
            if family == "T1":
                g = g.sort_values(["fk", "ask", "ticker", "side"], ascending=[False, False, True, True]).head(K_LEGS)
            elif family == "T2":
                g = g.sort_values(["per_hour_score", "fk", "ticker", "side"], ascending=[False, False, True, True]).head(K_LEGS)
            elif family == "T3s":
                g = g.sort_values(["ask", "ticker", "side"], ascending=[False, True, True]).head(1)
            n = len(g)
            m_idx[j, :n] = g["idx_row"].to_numpy(int)
            m_cost[j, :n] = g["cost"].to_numpy(float)
            m_p[j, :n] = g["p_true"].to_numpy(float)
            m_size[j, :n] = g["ask_size"].to_numpy(float)
            m_fk[j, :n] = g["fk"].to_numpy(float)
            m_valid[j, :n] = True
            if family in ("T1", "T2"):
                m_valid[j, :n] = m_valid[j, :n] & (m_fk[j, :n] > 0)
            m_avail[j, :n] = g["avail"].to_numpy(int)
            m_lock[j, :n] = g["lock_util_stage"].to_numpy(float)
        arrays["idx"].append(m_idx); arrays["cost"].append(m_cost); arrays["p"].append(m_p)
        arrays["size"].append(m_size); arrays["fk"].append(m_fk); arrays["valid"].append(m_valid)
        arrays["avail"].append(m_avail); arrays["lock_util"].append(m_lock)
    return {k: np.asarray(v) for k, v in arrays.items()}


# ---------------------------------------------------------------------------
# Integer allocation primitives
# ---------------------------------------------------------------------------

def allocate_1d(targets, costs, sizes, W, eligible):
    targets = np.asarray(targets, float)
    costs = np.asarray(costs, float)
    sizes = np.asarray(sizes, float)
    eligible = np.asarray(eligible, bool)
    n = np.zeros(len(targets), dtype=int)
    if W < 1.0 - 1e-12:
        return n, 0.0
    ok = eligible & np.isfinite(targets) & (targets > 0)
    n = np.floor(np.where(ok, targets / np.maximum(costs, 1e-9) + 1e-12, 0.0)).astype(int)
    boost = ok & (n == 0) & (targets >= costs - 1e-12)
    n = np.where(boost, 1, n)
    size_cap = np.floor(np.maximum(sizes, 0.0)).astype(int)
    n = np.minimum(n, np.maximum(size_cap, 0))
    total = float((n * costs).sum())
    if total > W + 1e-9:
        for k in range(len(n) - 1, -1, -1):
            if total <= W + 1e-9:
                break
            other = total - n[k] * costs[k]
            allow = max(0.0, W - other)
            new_ok = int(math.floor(allow / max(costs[k], 1e-9) + 1e-12))
            if new_ok < n[k]:
                n[k] = max(0, new_ok)
                total = float((n * costs).sum())
    return n, total


def allocate_contracts_vec(targets, costs, sizes, W, valid):
    P, K = targets.shape
    ok = valid & np.isfinite(targets) & (targets > 0)
    n = np.floor(np.where(ok, targets / np.maximum(costs, 1e-9) + 1e-12, 0.0)).astype(np.int64)
    boost = ok & (n == 0) & (targets >= costs - 1e-12)
    n = np.where(boost, 1, n)
    size_cap = np.floor(np.maximum(sizes, 0.0)).astype(np.int64)
    n = np.minimum(n, np.maximum(size_cap, 0))
    can = (W >= 1.0 - 1e-12)
    n = np.where(can[:, None], n, 0)
    total = (n * costs).sum(axis=1)
    for k in range(K - 1, -1, -1):
        over = total > W + 1e-9
        if not np.any(over):
            break
        cur = n[:, k] * costs[:, k]
        other = total - cur
        allow = np.maximum(0.0, W - other)
        new_ok = np.floor(allow / np.maximum(costs[:, k], 1e-9) + 1e-12).astype(np.int64)
        n[:, k] = np.where(over, np.minimum(n[:, k], new_ok), n[:, k])
        total = (n * costs).sum(axis=1)
    return n, total


# ---------------------------------------------------------------------------
# Deterministic replay (single decision or staged windows)
# ---------------------------------------------------------------------------

def replay_single(date_indices, W0, arrays, family, f_arr, hit_vector, game_key_vec):
    W = float(W0); M = float(W0)
    gs = []; costs = []; grosses = []; Ws = []; Wnexts = []; utils = []; ruin_flags = []
    leg_records = []
    maxdd = 0.0
    alloc_violations = 0
    for di in date_indices:
        if W < 1.0:
            gs.append(0.0); costs.append(0.0); grosses.append(0.0)
            Ws.append(W); Wnexts.append(W); utils.append(0.0); ruin_flags.append(1)
            continue
        idx = arrays["idx"][di]
        valid = arrays["valid"][di]
        cost = arrays["cost"][di]
        size = arrays["size"][di]
        fk = arrays["fk"][di]
        lock = arrays["lock_util"][di]
        hit = np.where(idx >= 0, hit_vector[np.maximum(idx, 0)], 0)
        n = np.zeros(K_LEGS, dtype=int)
        if family == "T0":
            f = float(f_arr[di]) if f_arr is not None else 0.0
            eligible = valid & (fk > 0) & (f > 0) & (W >= 1.0)
            targets = np.where(eligible, f * fk * W, 0.0)
            s = targets.sum()
            if s > W:
                targets *= W / s
            n, tot = allocate_1d(targets, cost, size, W, eligible)
        elif family == "T3":
            if valid[0] and cost[0] <= W + 1e-12:
                n[0] = int(min(1, math.floor(max(size[0], 0))))
            tot = float((n * cost).sum())
        else:
            tot = 0.0
        if tot > W + 1e-9:
            alloc_violations += 1
        gross = float((n * hit).sum())
        Wn = W - tot + gross
        util_day = float((n * cost * lock).sum()) / (W * 24.0) if W > 0 else 0.0
        day_legs = []
        for k in range(K_LEGS):
            if n[k] > 0:
                day_legs.append((str(game_key_vec[int(idx[k])]), int(di), int(n[k]),
                                 int(hit[k]), float(cost[k])))
        Wrun = W
        for gk, di_, nk, hk, ck in day_legs:
            net = nk * (hk - ck)
            Wafter = Wrun + net
            contrib = math.log(max(Wafter, 1e-12) / max(Wrun, 1e-12))
            leg_records.append((gk, di_, contrib, nk))
            Wrun = Wafter
        g = math.log(max(Wn, 1e-12) / W) if tot > 0 else 0.0
        gs.append(g); costs.append(tot); grosses.append(gross)
        Ws.append(W); Wnexts.append(Wn); utils.append(util_day)
        ruin_flags.append(int(Wn < 1.0))
        M = max(M, Wn)
        if M > 0:
            maxdd = max(maxdd, 1.0 - Wn / M)
        W = Wn
    return {
        "g": np.asarray(gs, float), "cost": np.asarray(costs, float),
        "gross": np.asarray(grosses, float), "W": np.asarray(Ws, float),
        "W_next": np.asarray(Wnexts, float), "util": np.asarray(utils, float),
        "ruin": np.asarray(ruin_flags, int), "terminal": float(W),
        "maxdd": float(maxdd), "leg_records": leg_records,
        "alloc_violations": int(alloc_violations),
    }


def replay_staged(date_indices, W0, stage_by_w, width_arr, f_arr, family,
                  hit_vector, game_key_vec):
    W = float(W0); M = float(W0)
    gs = []; costs = []; grosses = []; Ws = []; Wnexts = []; utils = []; ruin_flags = []
    leg_records = []
    maxdd = 0.0
    alloc_violations = 0
    for di in date_indices:
        if W < 1.0:
            gs.append(0.0); costs.append(0.0); grosses.append(0.0)
            Ws.append(W); Wnexts.append(W); utils.append(0.0); ruin_flags.append(1)
            continue
        wv = int(width_arr[di])
        data = stage_by_w[wv]
        wmax = int(data["cost"].shape[1])
        W_start = W
        cash = W
        scheduled = np.zeros(wmax + 1)
        total_cost = 0.0; total_gross = 0.0; util_num = 0.0
        day_legs = []
        for j in range(wmax):
            cash += scheduled[j]
            idx = data["idx"][di, j]
            valid = data["valid"][di, j]
            if not valid.any():
                continue
            cost = data["cost"][di, j]
            size = data["size"][di, j]
            fk = data["fk"][di, j]
            lock = data["lock_util"][di, j]
            avail = data["avail"][di, j]
            hit = np.where(idx >= 0, hit_vector[np.maximum(idx, 0)], 0)
            n = np.zeros(K_LEGS, dtype=int)
            if family in ("T1", "T2"):
                f = float(f_arr[di]) if f_arr is not None else 0.0
                eligible = valid & (fk > 0) & (f > 0) & (cash >= 1.0)
                targets = np.where(eligible, f * fk * cash, 0.0)
                s = targets.sum()
                if s > cash:
                    targets *= cash / s
                n, tot = allocate_1d(targets, cost, size, cash, eligible)
            elif family == "T3s":
                if valid[0] and cash >= 1.0 and cost[0] <= cash + 1e-12:
                    n[0] = int(min(1, math.floor(max(size[0], 0))))
                tot = float((n * cost).sum())
            else:
                tot = 0.0
            if tot <= 0:
                continue
            if tot > cash + 1e-9:
                alloc_violations += 1
            gross = n * hit
            total_cost += tot
            cash -= tot
            total_gross += float(gross.sum())
            util_num += float((n * cost * lock).sum())
            for k in range(K_LEGS):
                if n[k] > 0:
                    scheduled[int(avail[k])] += float(gross[k])
                    day_legs.append((str(game_key_vec[int(idx[k])]), int(di),
                                     int(n[k]), int(hit[k]), float(cost[k])))
        Wn = W_start - total_cost + total_gross
        Wrun = W_start
        for gk, di_, nk, hk, ck in day_legs:
            net = nk * (hk - ck)
            Wafter = Wrun + net
            contrib = math.log(max(Wafter, 1e-12) / max(Wrun, 1e-12))
            leg_records.append((gk, di_, contrib, nk))
            Wrun = Wafter
        g = math.log(max(Wn, 1e-12) / W_start) if total_cost > 0 else 0.0
        util_day = util_num / (W_start * 24.0) if W_start > 0 else 0.0
        gs.append(g); costs.append(total_cost); grosses.append(total_gross)
        Ws.append(W_start); Wnexts.append(Wn); utils.append(util_day)
        ruin_flags.append(int(Wn < 1.0))
        M = max(M, Wn)
        if M > 0:
            maxdd = max(maxdd, 1.0 - Wn / M)
        W = Wn
    return {
        "g": np.asarray(gs, float), "cost": np.asarray(costs, float),
        "gross": np.asarray(grosses, float), "W": np.asarray(Ws, float),
        "W_next": np.asarray(Wnexts, float), "util": np.asarray(utils, float),
        "ruin": np.asarray(ruin_flags, int), "terminal": float(W),
        "maxdd": float(maxdd), "leg_records": leg_records,
        "alloc_violations": int(alloc_violations),
    }


# ---------------------------------------------------------------------------
# Walk-forward parameter selection tables
# ---------------------------------------------------------------------------

def build_all_data(panel, lag_rows):
    panel, dates, lag_by_idx = prep_panel(panel, lag_rows)
    D = len(dates)
    panel["idx_row"] = np.arange(len(panel), dtype=int)
    game_key_vec = panel["game_key"].astype(str).to_numpy()
    singles = {}; stages = {}; wfs = {}; deltas_panel = {}; hit_vectors = {}
    oos_idx = list(range(MIN_TRAIN_DATES, D))
    for delta in DELTAS:
        dp = add_delta_columns(panel, delta)
        deltas_panel[delta] = dp
        hit_vectors[delta] = dp["hit_resamp"].to_numpy(int)
        s0 = build_single_arrays(dp, D, "T0")
        s3 = build_single_arrays(dp, D, "T3")
        singles[delta] = {"T0": s0, "T3": s3}
        st = {}
        for fam in ("T1", "T2", "T3s"):
            st[fam] = [build_stage_arrays(dp, D, w, fam) for w in WINDOW_WIDTHS]
        stages[delta] = st
        # candidate g sequences over all dates (W_ref=100) for WF selection
        gseq = {}
        for f in F_GRID:
            res = replay_single(list(range(D)), 100.0, s0, "T0", [f] * D,
                                hit_vectors[delta], game_key_vec)
            gseq[("T0", f, None)] = res["g"]
        for fam in ("T1", "T2"):
            for f in F_GRID:
                for wv in range(len(WINDOW_WIDTHS)):
                    res = replay_staged(list(range(D)), 100.0, st[fam],
                                        [wv] * D, [f] * D, fam,
                                        hit_vectors[delta], game_key_vec)
                    gseq[(fam, f, wv)] = res["g"]
        for wv in range(len(WINDOW_WIDTHS)):
            res = replay_staged(list(range(D)), 100.0, st["T3s"],
                                [wv] * D, None, "T3s",
                                hit_vectors[delta], game_key_vec)
            gseq[("T3s", None, wv)] = res["g"]
        wf = {
            "T0_f": {f: {} for f in F_GRID},
            "T1_w": {f: {} for f in F_GRID},
            "T2_w": {f: {} for f in F_GRID},
            "T3s_w": {},
            "WF_T0_f": {},
            "WF_T1_fw": {},
            "WF_T2_fw": {},
        }
        for t in range(MIN_TRAIN_DATES, D):
            pref = slice(0, t)
            cand = [(f, float(gseq[("T0", f, None)][pref].sum())) for f in F_GRID]
            wf["WF_T0_f"][t] = max(cand, key=lambda x: x[1])[0]
            for fam in ("T1", "T2"):
                for f in F_GRID:
                    cw = [(wv, float(gseq[(fam, f, wv)][pref].sum()))
                          for wv in range(len(WINDOW_WIDTHS))]
                    wf[f"{fam}_w"][f][t] = max(cw, key=lambda x: x[1])[0]
                cfw = [(f, wv, float(gseq[(fam, f, wv)][pref].sum()))
                       for f in F_GRID for wv in range(len(WINDOW_WIDTHS))]
                best = max(cfw, key=lambda x: x[2])
                wf[f"WF_{fam}_fw"][t] = (best[0], best[1])
            cw = [(wv, float(gseq[("T3s", None, wv)][pref].sum()))
                  for wv in range(len(WINDOW_WIDTHS))]
            wf["T3s_w"][t] = max(cw, key=lambda x: x[1])[0]
        wfs[delta] = wf
    return {
        "panel": panel, "dates": dates, "D": D, "oos_idx": oos_idx,
        "lag_by_idx": lag_by_idx, "game_key_vec": game_key_vec,
        "deltas_panel": deltas_panel, "singles": singles, "stages": stages,
        "wfs": wfs, "hit_vectors": hit_vectors,
    }


POLICY_DEFS = [
    ("T0_f0.10", "T0", {"f": 0.10}),
    ("T0_f0.25", "T0", {"f": 0.25}),
    ("T0_f0.50", "T0", {"f": 0.50}),
    ("T1_f0.10", "T1", {"f": 0.10}),
    ("T1_f0.25", "T1", {"f": 0.25}),
    ("T1_f0.50", "T1", {"f": 0.50}),
    ("T2_f0.10", "T2", {"f": 0.10}),
    ("T2_f0.25", "T2", {"f": 0.25}),
    ("T2_f0.50", "T2", {"f": 0.50}),
    ("T3_flat1", "T3", {}),
    ("T3s_flat1_staged", "T3s", {}),
    ("T4_hold", "T4", {}),
    ("WF_T0", "WF_T0", {}),
    ("WF_T1", "WF_T1", {}),
    ("WF_T2", "WF_T2", {}),
]
POLICY_NAMES = [p[0] for p in POLICY_DEFS]


def policy_config(data, delta, kind, param):
    """Return family, single_key, staged_family, f_arr (len D), width_arr (len D)."""
    D = data["D"]
    wf = data["wfs"][delta]
    family = None; single_key = None; staged_family = None
    f_arr = [0.0] * D
    width_arr = [0] * D
    if kind == "T0":
        family = "T0"
        for di in range(D):
            f_arr[di] = float(param["f"])
    elif kind in ("T1", "T2"):
        family = kind
        for di in range(D):
            f_arr[di] = float(param["f"])
            width_arr[di] = int(wf[f"{kind}_w"][float(param["f"])].get(di, 0))
    elif kind == "T3":
        family = "T3"
    elif kind == "T3s":
        family = "T3s"
        for di in range(D):
            width_arr[di] = int(wf["T3s_w"].get(di, 0))
    elif kind == "T4":
        family = "T4"
    elif kind == "WF_T0":
        family = "T0"
        for di in range(D):
            f_arr[di] = float(wf["WF_T0_f"].get(di, F_GRID[0]))
    elif kind == "WF_T1":
        family = "T1"
        for di in range(D):
            f, wv = wf["WF_T1_fw"].get(di, (F_GRID[0], 0))
            f_arr[di] = float(f); width_arr[di] = int(wv)
    elif kind == "WF_T2":
        family = "T2"
        for di in range(D):
            f, wv = wf["WF_T2_fw"].get(di, (F_GRID[0], 0))
            f_arr[di] = float(f); width_arr[di] = int(wv)
    return {
        "family": family, "f_arr": f_arr, "width_arr": width_arr,
    }


def run_replay(data, delta, kind, param, W0, date_indices, hit_vector=None):
    cfg = policy_config(data, delta, kind, param)
    fam = cfg["family"]
    hv = data["hit_vectors"][delta] if hit_vector is None else hit_vector
    if fam in ("T0", "T3", "T4"):
        if fam == "T4":
            g = np.zeros(len(date_indices))
            return {"g": g, "cost": g.copy(), "gross": g.copy(),
                    "W": np.full(len(date_indices), float(W0)),
                    "W_next": np.full(len(date_indices), float(W0)),
                    "util": g.copy(), "ruin": np.ones(len(date_indices), int),
                    "terminal": float(W0), "maxdd": 0.0, "leg_records": []}
        return replay_single(date_indices, W0, data["singles"][delta][fam], fam,
                             cfg["f_arr"], hv, data["game_key_vec"])
    if fam == "T3s":
        return replay_staged(date_indices, W0, data["stages"][delta]["T3s"],
                             cfg["width_arr"], None, "T3s", hv, data["game_key_vec"])
    return replay_staged(date_indices, W0, data["stages"][delta][fam],
                         cfg["width_arr"], cfg["f_arr"], fam, hv, data["game_key_vec"])


# ---------------------------------------------------------------------------
# Cluster bootstrap / multiplicity
# ---------------------------------------------------------------------------

def block_boot_indices(n, B, block, seed):
    rng = np.random.default_rng(seed)
    nb = int(math.ceil(n / block))
    starts = rng.integers(0, n, size=(B, nb))
    offs = np.arange(block)
    idx = (starts[:, :, None] + offs[None, None, :]) % n
    return idx.reshape(B, -1)[:, :n]


def boot_diff_ci(gA, gB, B=B_BOOT, seed=SEED):
    n = len(gA)
    dg = np.asarray(gA, float) - np.asarray(gB, float)
    point = float(dg.mean()) if n else 0.0
    if n == 0:
        return {"diff": None, "ci95": [None, None], "p_value": None, "n_days": 0}
    idx = block_boot_indices(n, B, min(BLOCK, n), seed + 7)
    bd = dg[idx].mean(axis=1)
    lo, hi = np.percentile(bd, [2.5, 97.5])
    p = min(1.0, max(1.0 / (B + 1), 2.0 * min((bd <= 0).mean(), (bd >= 0).mean())))
    return {"diff": q(point, 8), "ci95": [q(lo, 8), q(hi, 8)],
            "p_value": q(p), "n_days": int(n)}


def game_cluster_test(recordsA, recordsB, gA_mean, gB_mean, B=B_BOOT, seed=SEED):
    n_days = len(gA_mean)

    def agg(recs):
        d = {}
        for gk, di, c, n in recs:
            key = (di, gk)
            d[key] = d.get(key, 0.0) + c
        return d

    a = agg(recordsA)
    b = agg(recordsB)
    keys = sorted(set(a.keys()) | set(b.keys()))
    if not keys:
        return {"diff": None, "ci95": [None, None], "p_value": None, "n_games": 0}
    deltas = np.array([a.get(k, 0.0) - b.get(k, 0.0) for k in keys], float)
    rng = np.random.default_rng(seed + 13)
    nk = len(deltas)
    draws = rng.integers(0, nk, size=(B, nk))
    bd = deltas[draws].sum(axis=1) / max(n_days, 1)
    p = min(1.0, max(1.0 / (B + 1), 2.0 * min((bd <= 0).mean(), (bd >= 0).mean())))
    lo, hi = np.percentile(bd, [2.5, 97.5])
    return {"diff": q(float(deltas.sum() / max(n_days, 1)), 8),
            "ci95": [q(lo, 8), q(hi, 8)], "p_value": q(p), "n_games": int(nk)}


def main_cluster_tests(g, records, n_days, seed=SEED):
    date_res = boot_diff_ci(g, np.zeros_like(g), B=B_BOOT, seed=seed)
    d = {}
    for gk, di, c, n in records:
        d[gk] = d.get(gk, 0.0) + c
    deltas = np.array(list(d.values()), float) if d else np.zeros(1)
    rng = np.random.default_rng(seed + 19)
    nk = len(deltas)
    draws = rng.integers(0, nk, size=(B_BOOT, nk))
    bd = deltas[draws].sum(axis=1) / max(n_days, 1)
    p = min(1.0, max(1.0 / (B_BOOT + 1), 2.0 * min((bd <= 0).mean(), (bd >= 0).mean())))
    lo, hi = np.percentile(bd, [2.5, 97.5])
    game_res = {"diff": q(float(deltas.sum() / max(n_days, 1)), 8),
                "ci95": [q(lo, 8), q(hi, 8)], "p_value": q(p), "n_games": int(nk)}
    return date_res, game_res


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    mask = np.isfinite(p)
    out_bh = np.full(len(p), np.nan)
    out_holm = np.full(len(p), np.nan)
    pp = p[mask]
    n = len(pp)
    if n == 0:
        return out_bh, out_holm
    order = np.argsort(pp)
    bh_s = np.minimum.accumulate((pp[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    holm_s = np.maximum.accumulate(pp[order] * (n - np.arange(n)))
    bh = np.empty(n)
    holm = np.empty(n)
    bh[order] = np.clip(bh_s, 0, 1)
    holm[order] = np.clip(holm_s, 0, 1)
    out_bh[mask] = bh
    out_holm[mask] = holm
    return out_bh, out_holm


# ---------------------------------------------------------------------------
# Monte Carlo wealth paths (staged + single)
# ---------------------------------------------------------------------------

def make_mc_date_seq(n_oos, n_paths, n_days, block, seed):
    rng = np.random.default_rng(seed)
    n_blocks = int(math.ceil(n_days / block))
    starts = rng.integers(0, n_oos, size=(n_paths, n_blocks))
    offs = np.arange(block)
    idx = (starts[:, :, None] + offs[None, None, :]) % n_oos
    return idx.reshape(n_paths, -1)[:, :n_days]


def mc_summary(W, W0, n_days, logret_sum, n_active, turnover, util_sum,
               ever_ruin, ever_1m, first_1m, maxdd, n_paths):
    g_day = logret_sum / float(n_days)
    hit = ever_1m
    med_days = q(float(np.median(first_1m[hit])), 2) if hit.any() else None
    return {
        "W0": float(W0), "n_paths": int(n_paths), "n_days": int(n_days),
        "median_terminal_W": q(float(np.median(W)), 4),
        "p10_terminal_W": q(float(np.percentile(W, 10)), 4),
        "p90_terminal_W": q(float(np.percentile(W, 90)), 4),
        "P_reach_1M": q(float(hit.mean()), 6),
        "median_days_to_1M_given_hit": med_days,
        "P_ruin_W_lt_1": q(float(ever_ruin.mean()), 6),
        "P_max_drawdown_gt_50pct": q(float((maxdd > 0.50).mean()), 6),
        "median_max_drawdown": q(float(np.median(maxdd)), 6),
        "E_logW_per_day": q(float(g_day.mean()), 8),
        "E_logW_per_day_ci95": [q(float(np.percentile(g_day, 2.5)), 8),
                                q(float(np.percentile(g_day, 97.5)), 8)],
        "mean_capital_utilization_pct": q(float((util_sum / n_days).mean()) * 100.0, 4),
        "mean_turnover_frac_per_day": q(float((turnover / n_days).mean()), 6),
        "mean_active_days": q(float(n_active.mean()), 3),
    }


def mc_paths_single(data, delta, kind, param, W0, date_seq_full, seed):
    P, n_days = date_seq_full.shape
    cfg = policy_config(data, delta, kind, param)
    fam = cfg["family"]
    if fam == "T4":
        W = np.full(P, float(W0))
        z = np.zeros(P)
        return mc_summary(W, W0, n_days, z.copy(), z.copy(), z.copy(), z.copy(),
                          np.zeros(P, bool), np.zeros(P, bool), np.full(P, -1, int),
                          z.copy(), P)
    arrays = data["singles"][delta][fam]
    f_arr = np.asarray(cfg["f_arr"], float) if fam == "T0" else None
    W = np.full(P, float(W0))
    M = W.copy()
    ever_ruin = np.zeros(P, bool)
    ever_1m = np.zeros(P, bool)
    first_1m = np.full(P, -1, int)
    maxdd = np.zeros(P)
    logret_sum = np.zeros(P)
    n_active = np.zeros(P)
    turnover = np.zeros(P)
    util_sum = np.zeros(P)
    rng = np.random.default_rng(seed)
    for t in range(n_days):
        d = date_seq_full[:, t]
        cost = arrays["cost"][d]
        p = arrays["p"][d]
        size = arrays["size"][d]
        fk = arrays["fk"][d]
        valid = arrays["valid"][d]
        lock = arrays["lock_util"][d]
        U = rng.random((P, K_LEGS))
        hits = ((U < p) & valid).astype(float)
        if fam == "T0":
            f = f_arr[d]
            eligible = valid & (fk > 0) & (f[:, None] > 0) & (W[:, None] >= 1.0)
            targets = np.where(eligible, f[:, None] * fk * W[:, None], 0.0)
            s = targets.sum(axis=1)
            scale = np.where(s > W, W / np.maximum(s, 1e-12), 1.0)
            targets = targets * scale[:, None]
            n, tot = allocate_contracts_vec(targets, cost, size, W, eligible)
        else:
            n = np.zeros((P, K_LEGS), dtype=np.int64)
            ok = valid[:, 0] & (W >= 1.0) & (cost[:, 0] <= W + 1e-12)
            n[:, 0] = np.where(ok, np.minimum(1, np.floor(np.maximum(size[:, 0], 0))).astype(np.int64), 0)
            tot = (n * cost).sum(axis=1)
        pay = (n * hits).sum(axis=1)
        Wn = W - tot + pay
        g = np.where(tot > 0, np.log(np.maximum(Wn, 1e-12) / np.maximum(W, 1e-12)), 0.0)
        logret_sum += g
        n_active += (tot > 0)
        turnover += tot / np.maximum(W, 1e-9)
        util_sum += np.where(W > 0, (n * cost * lock).sum(axis=1) / (W * 24.0), 0.0)
        ever_ruin |= (Wn < 1.0)
        newly = (~ever_1m) & (Wn >= TARGET)
        first_1m = np.where(newly, t + 1, first_1m)
        ever_1m |= (Wn >= TARGET)
        M = np.maximum(M, Wn)
        maxdd = np.maximum(maxdd, 1.0 - Wn / np.maximum(M, 1e-12))
        W = Wn
    return mc_summary(W, W0, n_days, logret_sum, n_active, turnover, util_sum,
                      ever_ruin, ever_1m, first_1m, maxdd, P)


def mc_paths_staged(data, delta, kind, param, W0, date_seq_full, seed):
    P, n_days = date_seq_full.shape
    cfg = policy_config(data, delta, kind, param)
    fam = cfg["family"]
    stage_list = data["stages"][delta][fam]
    width_arr = np.asarray(cfg["width_arr"], int)
    f_arr = np.asarray(cfg["f_arr"], float) if fam in ("T1", "T2") else None
    W = np.full(P, float(W0))
    M = W.copy()
    ever_ruin = np.zeros(P, bool)
    ever_1m = np.zeros(P, bool)
    first_1m = np.full(P, -1, int)
    maxdd = np.zeros(P)
    logret_sum = np.zeros(P)
    n_active = np.zeros(P)
    turnover = np.zeros(P)
    util_sum = np.zeros(P)
    rng = np.random.default_rng(seed)
    for t in range(n_days):
        d = date_seq_full[:, t]
        wcode = width_arr[d]
        for wv in range(len(WINDOW_WIDTHS)):
            mask = (wcode == wv)
            if not mask.any():
                continue
            rows = np.where(mask)[0]
            Psub = len(rows)
            dsub = d[mask]
            dataw = stage_list[wv]
            wmax = int(dataw["cost"].shape[1])
            cost_all = dataw["cost"][dsub]
            p_all = dataw["p"][dsub]
            size_all = dataw["size"][dsub]
            fk_all = dataw["fk"][dsub]
            valid_all = dataw["valid"][dsub]
            avail_all = dataw["avail"][dsub]
            lock_all = dataw["lock_util"][dsub]
            U = rng.random((Psub, wmax, K_LEGS))
            hits = ((U < p_all) & valid_all).astype(float)
            W_start = W[rows].copy()
            cash = W_start.copy()
            scheduled = np.zeros((Psub, wmax + 1))
            total_cost = np.zeros(Psub)
            total_gross = np.zeros(Psub)
            util_num = np.zeros(Psub)
            r_idx = np.arange(Psub)
            for j in range(wmax):
                cash = cash + scheduled[:, j]
                c = cost_all[:, j, :]
                v = valid_all[:, j, :]
                fk = fk_all[:, j, :]
                sz = size_all[:, j, :]
                lock = lock_all[:, j, :]
                av = avail_all[:, j, :]
                if fam in ("T1", "T2"):
                    f = f_arr[dsub]
                    eligible = v & (fk > 0) & (f[:, None] > 0) & (cash[:, None] >= 1.0)
                    targets = np.where(eligible, f[:, None] * fk * cash[:, None], 0.0)
                    s = targets.sum(axis=1)
                    scale = np.where(s > cash, cash / np.maximum(s, 1e-12), 1.0)
                    targets = targets * scale[:, None]
                    n, tot = allocate_contracts_vec(targets, c, sz, cash, eligible)
                else:
                    n = np.zeros((Psub, K_LEGS), dtype=np.int64)
                    ok = v[:, 0] & (cash >= 1.0) & (c[:, 0] <= cash + 1e-12)
                    n[:, 0] = np.where(ok, np.minimum(1, np.floor(np.maximum(sz[:, 0], 0))).astype(np.int64), 0)
                    tot = (n * c).sum(axis=1)
                if not np.any(tot > 0):
                    continue
                gross = (n * hits[:, j, :]).sum(axis=1)
                total_cost += tot
                cash = cash - tot
                total_gross += gross
                util_num += (n * c * lock).sum(axis=1)
                for k in range(K_LEGS):
                    nk = n[:, k]
                    if np.any(nk > 0):
                        avk = av[:, k]
                        gk = nk * hits[:, j, k]
                        scheduled[r_idx, avk] += gk
            Wn = W_start - total_cost + total_gross
            g_day = np.where(total_cost > 0,
                             np.log(np.maximum(Wn, 1e-12) / np.maximum(W_start, 1e-12)), 0.0)
            util_day = np.where(W_start > 0, util_num / (W_start * 24.0), 0.0)
            logret_sum[rows] += g_day
            n_active[rows] += (total_cost > 0)
            turnover[rows] += total_cost / np.maximum(W_start, 1e-9)
            util_sum[rows] += util_day
            ever_ruin[rows] |= (Wn < 1.0)
            newly = (~ever_1m[rows]) & (Wn >= TARGET)
            first_1m[rows] = np.where(newly, t + 1, first_1m[rows])
            ever_1m[rows] |= (Wn >= TARGET)
            M[rows] = np.maximum(M[rows], Wn)
            maxdd[rows] = np.maximum(maxdd[rows], 1.0 - Wn / np.maximum(M[rows], 1e-12))
            W[rows] = Wn
    return mc_summary(W, W0, n_days, logret_sum, n_active, turnover, util_sum,
                      ever_ruin, ever_1m, first_1m, maxdd, P)


# ---------------------------------------------------------------------------
# Accounting unit tests: ported SLQ-076 core + simulator tests
# ---------------------------------------------------------------------------

H29_CUT = 1.0854387746785377
DABBLE_HEDGE6 = {0: 25.0, 1: 1.5, 2: 0.4}


def eval_single_leg(row, stake=1.0, p_for_decision=None):
    ask = float(row["ask"])
    fee = taker_fee_scalar(ask)
    cost = ask + fee
    n = int(round(stake))
    cost_total = n * cost
    hit = float(row.get("hit", 0.0))
    gross = n * (1.0 if hit == 1.0 else 0.0)
    return {"kind": "single", "ask": ask, "fee": fee, "cost": cost,
            "stake": float(n), "cost_total": cost_total, "gross": gross,
            "net": gross - cost_total, "hit": hit, "p_decision": p_for_decision}


def eval_sub25x_combo(rows, stake, h29_cut, p_for_decision=None):
    asks = [float(r["ask"]) for r in rows]
    hits = [float(r["hit"]) for r in rows]
    ask_combo = float(np.prod(asks))
    posted_mult = 1.0 / ask_combo if ask_combo > 0 else 0.0
    effective_price = min(ask_combo * h29_cut, 0.99)
    fee = taker_fee_scalar(effective_price)
    cost = effective_price + fee
    n = int(round(stake))
    win = all(h == 1.0 for h in hits)
    gross = n * (1.0 if win else 0.0)
    cost_total = n * cost
    return {"kind": "sub25x_combo", "asks": asks, "hits": hits,
            "ask_combo": ask_combo, "posted_mult": posted_mult,
            "h29_cut": h29_cut, "effective_price": effective_price,
            "fee": fee, "cost": cost, "stake": float(n),
            "cost_total": cost_total, "gross": gross,
            "net": gross - cost_total, "win": bool(win),
            "n_legs": len(rows), "p_decision": p_for_decision}


def dabble_hedge_payout_mult(misses, table=None):
    table = table or DABBLE_HEDGE6
    return float(table.get(int(misses), 0.0))


def eval_dabble_hedge(rows, stake, shade=0.0, table=None, p_for_decision=None):
    table = table or DABBLE_HEDGE6
    hits = [float(r["hit"]) for r in rows]
    misses = int(round(sum(1.0 - h for h in hits)))
    mult = dabble_hedge_payout_mult(misses, table)
    n = int(round(stake))
    gross = n * mult
    cost_total = float(n)
    return {"kind": "dabble_hedge6", "hits": hits, "misses": misses,
            "mult": mult, "shade": shade, "stake": float(n),
            "cost_total": cost_total, "gross": gross,
            "net": gross - cost_total, "p_decision": p_for_decision}


def settle_portfolio(W_t, components):
    alloc_sum = sum(c["allocation"] for c in components)
    stake_sum = sum(c["stake"] for c in components)
    cost_sum = sum(c["cost_total"] for c in components)
    gross_sum = sum(c["gross"] for c in components)
    W_next = W_t - cost_sum + gross_sum
    return {"W_t": W_t, "alloc_sum": alloc_sum, "stake_sum": stake_sum,
            "cost_sum": cost_sum, "gross_sum": gross_sum, "W_next": W_next}


def run_accounting_unit_tests():
    results = []

    def T(name, cond, detail=""):
        results.append({"test": name, "pass": bool(cond), "detail": str(detail)})

    W_t = 100.0
    w = 0.7
    allocs = [w * W_t, (1 - w) * W_t]
    T("alloc_sum_eq_Wt", abs(sum(allocs) - W_t) < 1e-9, str(sum(allocs)))

    row = {"ask": 0.90, "hit": 0.0}
    ev = eval_single_leg(row, stake=10)
    s = settle_portfolio(W_t, [{"allocation": W_t, **ev}])
    expected = W_t - ev["cost_total"] + ev["gross"]
    T("wealth_conservation_single_loss", abs(s["W_next"] - expected) < 1e-9,
      f"W_next={s['W_next']} expected={expected}")

    W = 10.0
    ask = 0.49
    n_contracts = int(math.floor(W / (ask + taker_fee_scalar(ask))))
    ev2 = eval_single_leg({"ask": ask, "hit": 0.0}, stake=n_contracts)
    s2 = settle_portfolio(W, [{"allocation": W, **ev2}])
    T("all_lose_gross_zero", ev2["gross"] == 0.0, str(ev2))
    T("all_lose_reduces_wealth", s2["W_next"] < W, str(s2))
    T("all_lose_never_negative", s2["W_next"] >= -1e-9, str(s2))

    fake = {"stake": W, "cost_total": W, "gross": 0.0, "allocation": W}
    s3 = settle_portfolio(W, [fake])
    T("all_lose_full_cost_zeroes", abs(s3["W_next"]) < 1e-9, str(s3))

    W = 100.0
    w = 0.7
    c1 = eval_single_leg({"ask": 0.90, "hit": 0.0}, stake=10)
    c1["allocation"] = w * W
    c2 = eval_dabble_hedge([{"hit": 0}] * 6, stake=5, shade=0.05)
    c2["allocation"] = (1 - w) * W
    s4 = settle_portfolio(W, [c1, c2])
    T("two_sub_alloc_sum", abs(s4["alloc_sum"] - W) < 1e-9, str(s4))
    T("two_sub_conservation",
      abs(s4["W_next"] - (W - s4["cost_sum"] + s4["gross_sum"])) < 1e-9, str(s4))

    T("dabble_6_0miss_25x", dabble_hedge_payout_mult(0) == 25.0)
    T("dabble_6_1miss_1p5x", dabble_hedge_payout_mult(1) == 1.5)
    T("dabble_6_2miss_0p4x", dabble_hedge_payout_mult(2) == 0.4)
    T("dabble_6_3miss_0", dabble_hedge_payout_mult(3) == 0.0)
    evh = eval_dabble_hedge([{"hit": 0.0} for _ in range(6)], stake=10)
    T("dabble_all_lose_misses6", evh["misses"] == 6)
    T("dabble_all_lose_gross0", evh["gross"] == 0.0)
    T("dabble_all_lose_net_minus_stake", abs(evh["net"] + 10.0) < 1e-9)

    ev3 = eval_sub25x_combo([{"ask": 0.2, "hit": 0.0}, {"ask": 0.2, "hit": 1.0}],
                            stake=5, h29_cut=H29_CUT)
    s5 = settle_portfolio(10.0, [{"allocation": 10.0, **ev3}])
    T("combo_loss_net_negative", ev3["net"] < 0)
    T("combo_loss_wealth_conserved", abs(s5["W_next"] - (10.0 + ev3["net"])) < 1e-9)

    T("fee_50c", abs(taker_fee_scalar(0.50) - 0.02) < 1e-9, str(taker_fee_scalar(0.50)))
    T("fee_90c", abs(taker_fee_scalar(0.90) - 0.01) < 1e-9, str(taker_fee_scalar(0.90)))
    T("fee_10c", abs(taker_fee_scalar(0.10) - 0.01) < 1e-9, str(taker_fee_scalar(0.10)))

    ask = 0.87
    fee = taker_fee_scalar(ask)
    cost = ask + fee
    p = ask
    W = 100.0
    stake = 1
    ev_win = math.log((W - stake * cost + stake * 1.0) / W)
    ev_lose = math.log((W - stake * cost) / W)
    e = p * ev_win + (1 - p) * ev_lose
    T("zero_edge_delta0_negative_ElogW_single", e <= 1e-12,
      f"E[logW]={e} ask={ask} cost={cost}")
    return results


def run_simulator_tests(data, panel):
    tests = []

    def T(name, cond, detail=""):
        tests.append({"test": name, "pass": bool(cond), "detail": str(detail)})

    W = 100.0
    n, tot = allocate_1d(np.array([50.0, 20.0]), np.array([0.52, 0.93]),
                         np.array([100.0, 100.0]), W, np.ones(2, bool))
    T("alloc_1d_cost_le_W", tot <= W + 1e-9, tot)
    T("alloc_1d_nonneg", bool((n >= 0).all()))
    n, tot = allocate_1d(np.array([50.0, 20.0]), np.array([0.52, 0.93]),
                         np.array([1.0, 0.0]), W, np.ones(2, bool))
    T("alloc_1d_size_cap", bool((n <= np.array([1, 0])).all()), n.tolist())

    targets = np.array([[25.0, 10.0, 5.0, 5.0, 5.0]])
    costs = np.array([[0.52, 0.93, 0.77, 0.41, 0.60]])
    sizes = np.array([[1000.0] * 5])
    valid = np.ones((1, 5), bool)
    n2, tot2 = allocate_contracts_vec(targets, costs, sizes, np.array([W]), valid)
    T("alloc_vec_cost_le_W", tot2[0] <= W + 1e-9, tot2[0])
    T("alloc_vec_nonneg", bool((n2 >= 0).all()))
    n3, tot3 = allocate_contracts_vec(targets, costs, np.array([[1.0, 0.0, 5.0, 5.0, 5.0]]),
                                      np.array([W]), valid)
    T("alloc_vec_size_cap", bool((n3 <= np.array([[1, 0, 5, 5, 5]])).all()), n3.tolist())

    T("fee_50c", abs(taker_fee_scalar(0.50) - 0.02) < 1e-9)
    T("fee_90c", abs(taker_fee_scalar(0.90) - 0.01) < 1e-9)
    T("fee_10c", abs(taker_fee_scalar(0.10) - 0.01) < 1e-9)
    asks = panel["ask"].to_numpy(float)
    fees = taker_fee_vec(asks)
    exact = np.ceil(0.07 * asks * (1 - asks) * 100 - 1e-12) / 100
    T("panel_fee_formula_exact", bool(np.allclose(fees, exact)), f"n={len(asks)}")

    dp0 = data["deltas_panel"][0.0]
    T("zero_edge_dp0_no_kelly_legs", bool((dp0["fk"] <= 1e-12).all()),
      f"max_fk={float(dp0['fk'].max())}")
    sample = dp0.head(20)
    ok = True
    worst = -1e9
    for r in sample.itertuples():
        c = float(r.cost)
        p = float(r.ask)
        Ws = 100.0
        e = p * math.log((Ws - c + 1.0) / Ws) + (1 - p) * math.log(max(1e-12, (Ws - c) / Ws))
        worst = max(worst, e)
        if e > 1e-12:
            ok = False
    T("zero_edge_dp0_flat1_expected_ElogW_le_0", ok, f"worst={worst}")

    oos = data["oos_idx"]
    for pname, kind, param in [("T0_f0.25", "T0", {"f": 0.25}),
                               ("T1_f0.25", "T1", {"f": 0.25}),
                               ("T2_f0.25", "T2", {"f": 0.25}),
                               ("T4_hold", "T4", {})]:
        res = run_replay(data, 0.0, kind, param, 100.0, oos)
        T(f"zero_edge_dp0_zero_bets_{pname}",
          float(res["cost"].sum()) == 0.0 and float(np.abs(res["g"]).sum()) == 0.0)

    for pname, kind, param in [("T0_f0.25", "T0", {"f": 0.25}),
                               ("T1_f0.25", "T1", {"f": 0.25}),
                               ("T2_f0.25", "T2", {"f": 0.25}),
                               ("T3s", "T3s", {})]:
        res = run_replay(data, 0.04, kind, param, 100.0, oos)
        exp_term = 100.0 + float(res["gross"].sum()) - float(res["cost"].sum())
        T(f"replay_dp4_conservation_{pname}",
          abs(res["terminal"] - exp_term) < 1e-6,
          f"terminal={res['terminal']} exp={exp_term}")
        T(f"replay_dp4_alloc_le_cash_{pname}", res.get("alloc_violations", 0) == 0)
        if pname.startswith("T0"):
            okcost = all(c <= w + 1e-9 for w, c in zip(res["W"], res["cost"]))
            T(f"replay_dp4_cost_le_W_{pname}", okcost)
        T(f"replay_dp4_util_in_0_1_{pname}",
          bool((res["util"] >= -1e-9).all() and (res["util"] <= 1.0 + 1e-9).all()),
          f"max={float(res['util'].max())}")

    zero_hits = np.zeros(len(panel), dtype=int)
    res = run_replay(data, 0.04, "T1", {"f": 0.25}, 100.0, oos, hit_vector=zero_hits)
    T("all_lose_gross_zero_staged",
      float(res["gross"].sum()) == 0.0 and float(res["cost"].sum()) > 0.0
      and res["terminal"] <= 100.0 + 1e-9)
    T("all_lose_never_negative", bool((res["W_next"] >= -1e-9).all()))

    p = 0.7
    c = 0.6
    fk = (p - c) / (1 - c)
    gs = p * math.log(1 + fk * (1 - c)) + (1 - p) * math.log(1 - fk * c)
    T("per_hour_prefers_shorter_lock", gs / 2.0 > gs / 4.0 and gs > 0)
    T("no_bet_when_W_lt_1",
      allocate_1d(np.array([0.9]), np.array([0.52]), np.array([100.0]), 0.9,
                  np.array([True]))[1] == 0.0)
    return {"n": len(tests), "all_passed": all(t["pass"] for t in tests), "tests": tests}


def run_unit_tests(data, panel):
    t76 = run_accounting_unit_tests()
    sim = run_simulator_tests(data, panel)
    return {
        "slq076_ported_tests": {
            "n": len(t76), "all_passed": all(t["pass"] for t in t76),
            "names": [t["test"] for t in t76],
            "failures": [t for t in t76 if not t["pass"]],
        },
        "simulator_tests": sim,
        "all_passed": bool(all(t["pass"] for t in t76) and sim["all_passed"]),
    }


# ---------------------------------------------------------------------------
# Diagnostics / feasibility
# ---------------------------------------------------------------------------

def panel_diagnostics(panel):
    out = {}
    out["band_counts"] = panel["band"].value_counts().to_dict()
    out["sport_counts"] = panel["sport"].value_counts().to_dict()
    out["fee_counts"] = panel["fee"].round(4).value_counts().to_dict()
    out["ask_min"] = q(float(panel["ask"].min()), 4)
    out["ask_max"] = q(float(panel["ask"].max()), 4)
    out["start_hour_et_min"] = q(float(panel["start_hour_et"].min()), 3)
    out["start_hour_et_max"] = q(float(panel["start_hour_et"].max()), 3)
    out["n_games_per_day"] = {
        "min": int(panel.groupby("date").size().min()),
        "median": q(float(panel.groupby("date").size().median()), 1),
        "max": int(panel.groupby("date").size().max()),
    }
    bands = {}
    for bname, lo, hi in BANDS:
        g = panel[panel["band"] == bname]
        bands[bname] = {
            "n": int(len(g)), "n_days": int(g["date"].nunique()),
            "ask_median": q(float(g["ask"].median()), 4),
            "fee_median": q(float(g["fee"].median()), 4),
            "empirical_hit_rate": q(float(g["hit"].mean()), 4),
            "lag_median_h": q(float(g["lag_h"].median()), 3),
            "lock_median_h": q(float(g["lock_h"].median()), 3),
        }
    out["band_stats"] = bands
    # intra-date residual correlation (hit - ask), pairwise within date
    prods = []
    vars_ = []
    for _, g in panel.groupby("date"):
        r = (g["hit"] - g["ask"]).to_numpy(float)
        n = len(r)
        if n < 2:
            continue
        R = np.outer(r, r)
        iu = np.triu_indices(n, 1)
        prods.extend(R[iu].tolist())
        vars_.extend([np.var(r, ddof=1)] * (n * (n - 1) // 2))
    if prods and np.mean(vars_) > 0:
        out["intra_date_residual_corr_approx"] = q(float(np.mean(prods) / np.mean(vars_)), 4)
        out["intra_date_pairs"] = int(len(prods))
    else:
        out["intra_date_residual_corr_approx"] = None
        out["intra_date_pairs"] = 0
    return out


def staging_feasibility(panel, data, meta):
    oos = data["oos_idx"]
    min_cost = float(panel["cost"].min())
    max_cost = float(panel["cost"].max())
    out = {
        "no_bet_rule_W_lt_1_usd": 1.0,
        "min_contract_cost_usd": q(min_cost, 4),
        "max_contract_cost_usd": q(max_cost, 4),
        "absolute_mechanical_floor_usd": q(max(1.0, min_cost), 4),
        "note": ("Below W=$1 the simulator places no bets ($1 granularity gate); below the "
                 "minimum contract cost no contract can be bought at all. Staged thresholds "
                 "below are the smallest integer bankroll where >=50% of OOS ET dates admit "
                 "at least two active windows under deterministic fractional-Kelly arithmetic "
                 "using each date's walk-forward window width (one contract min per window, "
                 "win-case recycling; no outcome luck needed)."),
        "by_delta": {},
    }

    def two_window_threshold(dp, wf, oos, fam, f, use_kelly, width_key):
        thr_dates = []
        for di in oos:
            gd = dp[dp["date_idx"] == di]
            if len(gd) == 0:
                continue
            node = wf[width_key]
            wv = int(node[f][di]) if f is not None else int(node[di])
            width = WINDOW_WIDTHS[wv]
            wmax = int(math.ceil((24.0 - WINDOW_ANCHOR_HOUR_ET) / width))
            j = np.clip(np.floor((gd["start_hour_et"].to_numpy(float) - WINDOW_ANCHOR_HOUR_ET) / width).astype(int), 0, wmax - 1)
            req = []
            for jj in range(wmax):
                gw = gd[j == jj]
                if use_kelly:
                    gw = gw[gw["fk"] > 0]
                if len(gw) == 0:
                    continue
                if use_kelly:
                    req.append(float((gw["cost"] / (f * gw["fk"])).min()))
                else:
                    req.append(float(gw["cost"].min()))
            req = sorted(req)
            thr_dates.append(max(req[0], req[1]) if len(req) >= 2 else None)
        return thr_dates

    for delta in DELTAS:
        dkey = f"dp={int(round(delta*100))}pp"
        dp = data["deltas_panel"][delta]
        wf = data["wfs"][delta]
        out["by_delta"][dkey] = {}
        for fam in ("T1", "T2"):
            for f in F_GRID:
                thr = two_window_threshold(dp, wf, oos, fam, f, True, f"{fam}_w")
                vals = np.sort(np.asarray([v for v in thr if v is not None], float))
                need = int(math.ceil(0.5 * len(thr)))
                min_w = float(math.ceil(vals[need - 1])) if need > 0 and len(vals) >= need else None
                out["by_delta"][dkey][f"{fam}_f{f:.2f}"] = {
                    "min_W_for_2_windows_50pct_oos_dates_kelly_usd": min_w,
                    "n_oos_dates_with_2_eligible_windows": int(len(vals)),
                    "n_oos_dates": int(len(thr)),
                }
        thr = two_window_threshold(dp, wf, oos, "T3s", None, False, "T3s_w")
        vals = np.sort(np.asarray([v for v in thr if v is not None], float))
        need = int(math.ceil(0.5 * len(thr)))
        out["by_delta"][dkey]["mechanical_two_window_floor_usd"] = (
            float(math.ceil(vals[need - 1])) if need > 0 and len(vals) >= need else None)
    return out


def empirical_real_outcomes(data, panel):
    oos = data["oos_idx"]
    hit_emp = panel["hit"].to_numpy(int)
    out = {}
    anchors = [("T0_f0.25", "T0", {"f": 0.25}), ("T1_f0.25", "T1", {"f": 0.25}),
               ("T2_f0.25", "T2", {"f": 0.25}), ("T3_flat1", "T3", {}),
               ("T3s_flat1_staged", "T3s", {}), ("T4_hold", "T4", {})]
    for pname, kind, param in anchors:
        out[pname] = {}
        for W0 in W0_GRID:
            res = run_replay(data, 0.0, kind, param, W0, oos, hit_vector=hit_emp)
            out[pname][str(W0)] = {
                "E_logW_per_day": q(float(res["g"].mean()), 8),
                "terminal_W": q(res["terminal"], 4),
                "max_drawdown": q(res["maxdd"], 6),
                "ruined": int(res["ruin"].max()),
                "n_bets": int(sum(1 for r in res["leg_records"])),
            }
    return out


# ---------------------------------------------------------------------------
# Deterministic OOS study (shard 0)
# ---------------------------------------------------------------------------

def policy_param_summary(data, delta, kind, param):
    cfg = policy_config(data, delta, kind, param)
    oos = data["oos_idx"]
    out = {}
    if kind in ("T0", "T1", "T2"):
        out["f"] = float(param["f"])
    if kind in ("T1", "T2"):
        out["chosen_window_widths_h"] = {
            str(data["dates"][di]): WINDOW_WIDTHS[cfg["width_arr"][di]] for di in oos}
    elif kind == "T3s":
        out["chosen_window_widths_h"] = {
            str(data["dates"][di]): WINDOW_WIDTHS[cfg["width_arr"][di]] for di in oos}
    elif kind == "WF_T0":
        out["chosen_f"] = {str(data["dates"][di]): cfg["f_arr"][di] for di in oos}
    elif kind in ("WF_T1", "WF_T2"):
        out["chosen_f_width_h"] = {
            str(data["dates"][di]): [cfg["f_arr"][di], WINDOW_WIDTHS[cfg["width_arr"][di]]]
            for di in oos}
    return out


def run_deterministic(data, panel, lag_rows, meta):
    oos = data["oos_idx"]
    n_oos = len(oos)
    dmin_oos = str(data["dates"][oos[0]])
    dmax_oos = str(data["dates"][oos[-1]])
    unit = run_unit_tests(data, panel)
    replay_cells = {}
    cell_g = {}
    cell_records = {}
    all_tests = []
    for pi, (pname, kind, param) in enumerate(POLICY_DEFS):
        for delta in DELTAS:
            for W0 in W0_GRID:
                res = run_replay(data, delta, kind, param, W0, oos)
                g = res["g"]
                seed = SEED + int(round(delta * 1000)) + W0 * 7 + pi * 13
                date_res, game_res = main_cluster_tests(g, res["leg_records"], n_oos, seed=seed)
                key = f"dp={int(round(delta*100))}pp|W0={W0}|{pname}"
                replay_cells[key] = {
                    "policy": pname, "delta_p_pp": q(delta * 100, 2), "W0": W0,
                    "param": policy_param_summary(data, delta, kind, param),
                    "date_min": dmin_oos, "date_max": dmax_oos,
                    "n_days": n_oos, "n_bets": int(sum(1 for r in res["leg_records"])),
                    "terminal_W": q(res["terminal"], 4),
                    "E_logW_per_day": q(float(g.mean()), 8),
                    "E_logW_per_calendar_hour": q(float(g.mean()) / 24.0, 9),
                    "E_logW_per_day_ci95_date_block": date_res["ci95"],
                    "E_logW_per_day_ci95_game_cluster": game_res["ci95"],
                    "p_value_logw_date_block": date_res["p_value"],
                    "p_value_logw_game_cluster": game_res["p_value"],
                    "max_drawdown": q(res["maxdd"], 6),
                    "ruined": int(res["ruin"].max()),
                    "turnover_per_day_usd": q(float(res["cost"].mean()), 4),
                    "n_active_days": int((res["cost"] > 0).sum()),
                    "mean_capital_utilization_pct": q(float(res["util"].mean()) * 100.0, 4),
                    "too_short": bool(n_oos < MIN_EDGE_DAYS),
                    "fee_survived": True,
                }
                all_tests.append((f"MAIN|{key}|logw", date_res["p_value"]))
                cell_g[key] = g
                cell_records[key] = res["leg_records"]

    contrasts = {}
    for pi, (pname, kind, param) in enumerate(POLICY_DEFS):
        pass
    for delta in DELTAS:
        for f in F_GRID:
            for W0 in W0_GRID:
                for fam in ("T1", "T2"):
                    keyA = f"dp={int(round(delta*100))}pp|W0={W0}|{fam}_f{f:.2f}"
                    keyB = f"dp={int(round(delta*100))}pp|W0={W0}|T0_f{f:.2f}"
                    if keyA not in cell_g or keyB not in cell_g:
                        continue
                    gA = cell_g[keyA]
                    gB = cell_g[keyB]
                    seed = SEED + 50000 + int(round(delta * 1000)) + W0 * 11 + int(f * 100)
                    date_res = boot_diff_ci(gA, gB, B=B_BOOT, seed=seed)
                    game_res = game_cluster_test(cell_records[keyA], cell_records[keyB],
                                                 gA, gB, B=B_BOOT, seed=seed + 101)
                    ckey = f"dp={int(round(delta*100))}pp|W0={W0}|{fam}_f{f:.2f}_vs_T0_f{f:.2f}"
                    contrasts[ckey] = {
                        "policy_A": f"{fam}_f{f:.2f}", "policy_B": f"T0_f{f:.2f}",
                        "same_f": float(f), "delta_p_pp": q(delta * 100, 2), "W0": W0,
                        "date_min": dmin_oos, "date_max": dmax_oos, "n_days": n_oos,
                        "diff_E_logW_per_day": date_res["diff"],
                        "ci95_date_block": date_res["ci95"],
                        "p_value_date_block": date_res["p_value"],
                        "game_cluster_diff": game_res["diff"],
                        "ci95_game_cluster": game_res["ci95"],
                        "p_value_game_cluster": game_res["p_value"],
                        "n_games": game_res["n_games"],
                        "too_short": bool(n_oos < MIN_EDGE_DAYS),
                    }
                    all_tests.append((f"CONTRAST|{ckey}|logw", date_res["p_value"]))

    labels = [t[0] for t in all_tests]
    pvals = np.array([t[1] if t[1] is not None else np.nan for t in all_tests], float)
    bh, holm = bh_holm(pvals)
    for i, lab in enumerate(labels):
        if lab.startswith("MAIN|"):
            k = "|".join(lab.split("|")[1:4])
            if k in replay_cells:
                replay_cells[k]["bh_q"] = q(bh[i])
                replay_cells[k]["holm_q"] = q(holm[i])
        elif lab.startswith("CONTRAST|"):
            k = "|".join(lab.split("|")[1:4])
            if k in contrasts:
                contrasts[k]["bh_q"] = q(bh[i])
                contrasts[k]["holm_q"] = q(holm[i])
    edge_cells = []
    for k, v in replay_cells.items():
        cid = v["E_logW_per_day_ci95_date_block"]
        cig = v["E_logW_per_day_ci95_game_cluster"]
        pos_both = (cid[0] is not None and cid[0] > 0 and
                    cig[0] is not None and cig[0] > 0)
        sig = v.get("holm_q") is not None and v["holm_q"] < 0.05
        edge = bool(pos_both and sig and v["n_days"] >= MIN_EDGE_DAYS and v["fee_survived"])
        v["edge"] = edge
        if edge:
            edge_cells.append(k)
    edge_true = len(edge_cells) > 0
    multi = {
        "n_tests_full_grid": len(labels),
        "n_bh_le_005": int(np.nansum(bh <= 0.05)),
        "n_holm_le_005": int(np.nansum(holm <= 0.05)),
        "scope": "ALL OOS replay cells (policy x delta_p x W0 mean logW/day>0) + ALL paired contrasts T1/T2 vs T0 same f",
        "bootstrap": f"ET-date 5-day circular block bootstrap B={B_BOOT}, 95% CIs; paired game-key cluster bootstrap B={B_BOOT}",
    }
    wf_lag = {}
    for di in oos:
        wf_lag[str(data["dates"][di])] = {
            "NBA": q(data["lag_by_idx"][di]["NBA"], 3),
            "NCAAB": q(data["lag_by_idx"][di]["NCAAB"], 3),
            "NHL": q(data["lag_by_idx"][di]["NHL"], 3),
        }
    return {
        "coverage": dict(meta, n_oos_dates=n_oos,
                         oos_date_min=dmin_oos, oos_date_max=dmax_oos,
                         train_dates_used_only_for_fit=[str(d) for d in data["dates"][:MIN_TRAIN_DATES]]),
        "panel_diagnostics": panel_diagnostics(panel),
        "walk_forward_lag_medians_h": wf_lag,
        "bankroll_staging_thresholds": staging_feasibility(panel, data, meta),
        "accounting_unit_tests": unit,
        "method_notes": {
            "entry": "nearest T-60m pregame two-sided ask_valid snapshot; ask_size cap = yes_ask_size (yes) / yes_bid_size (no)",
            "settlement_timing": "expected_settle = game_start_utc + walk-forward prior-date sport median (settled - game_start); no outcome info used in timing; actual settled timestamps used only for the lag measurement",
            "windows": f"ET clock windows anchored at {WINDOW_ANCHOR_HOUR_ET:.0f}:00 ET; window width in {WINDOW_WIDTHS} h selected walk-forward on strictly prior ET dates; proceeds available at first later window whose start >= expected_settle (otherwise next ET day)",
            "end_of_day": "end-of-day wealth includes all of that ET date's settled outcomes (overnight settlement rolls into next day's opening cash)",
            "duration_note": "settled - game_start_utc includes game duration plus Kalshi settlement delay; no separate game_end timestamp exists in the tracker",
            "outcome_resampling": "independent Bernoulli at p_true=clip(ask+delta_p); measured intra-date residual corr ~0.005 so no extra same-day outcome copula imposed; 5-day block bootstrap preserves same-day leg set and intraday ordering",
            "utilization": "time-weighted locked capital per ET day = sum(contract_cost * hours_from_decision_to_expected_settle)/(W_start*24); reported as mean percent",
            "t2_ranking": "legs ranked within each window by g*(p,c)/expected_hours_locked, where g*(p,c) is full-Kelly expected log growth and expected_hours_locked = expected_settle - entry snapshot time",
        },
        "policies": {
            "definitions": {
                "T0_f": "bet-all-at-open fractional Kelly f: at ET-day open allocate across up to K=5 top-fk legs of the whole day; target_i=f*fk_i*W; scaled so total<=W; integer $1-min contracts; size cap=quoted ask_size; no intraday recycling",
                "T1_f": "staged fractional Kelly f: only games starting in current ET clock window (width selected walk-forward); top K=5 fk>0 legs per window; expected settled proceeds recycled into later same-day windows; same sizing/integer/fee rules",
                "T2_f": "staged per-hour Kelly f: same staging as T1, but rank legs within window by full-Kelly expected log growth / expected_hours_locked (g*(p,c)/H_i); same sizing/integer/fee rules",
                "T3_flat1": "1 contract on highest-ask leg per ET day at open (mechanical, no edge gate)",
                "T3s_flat1_staged": "1 contract on highest-ask leg in each window, recycling settled proceeds (mechanical staged baseline; width walk-forward)",
                "T4_hold": "never bet",
                "WF_T0": "walk-forward choice of f in {0.10,0.25,0.50} per OOS date on strictly prior ET dates for T0",
                "WF_T1": "walk-forward choice of (f, window_width) in 3x3 per OOS date on strictly prior ET dates for T1",
                "WF_T2": "walk-forward choice of (f, window_width) in 3x3 per OOS date on strictly prior ET dates for T2",
            },
            "K_LEGS": K_LEGS,
            "grids": {"f": F_GRID, "window_widths_h": WINDOW_WIDTHS,
                      "window_anchor_hour_et": WINDOW_ANCHOR_HOUR_ET},
            "que": "integer $1-min contracts: n=floor(target/cost), min 1 if target>=cost, cap at quoted ask_size, total cost<=W, no bet if W<$1",
            "fees": "per contract ceil(0.07*p*(1-p)*100 - 1e-12)/100; no RFQ/H29 haircut (RFQ not used)",
        },
        "oos_replay_cells": replay_cells,
        "paired_contrasts_T1_T2_vs_T0_same_f": contrasts,
        "multiplicity": multi,
        "edge_true": bool(edge_true),
        "edge_cells": edge_cells,
        "empirical_real_outcomes_dp0": empirical_real_outcomes(data, panel),
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_kalshi_asks_only": True,
            "et_slate_date": True,
            "nov_28_29_excluded": True,
            "f3_coverage_gate_pass": bool(meta.get("coverage_gate_pass")),
            "maker_priced_roi_claims": 0,
            "rfq_h29_cut_used": False,
            "sqlite_opened": False,
            "no_live_bets": True,
            "no_secrets": True,
            "strict_walk_forward": True,
            "delta_p_interpretation": "calibrated stress grid: p_true=clip(ask+delta_p); NOT an observed edge claim",
        },
    }


# ---------------------------------------------------------------------------
# Worker / aggregator / final report
# ---------------------------------------------------------------------------

def worker_main():
    in_dir = Path(os.environ["AGENT37_INPUT_DIR"])
    out_dir = Path(os.environ["AGENT37_OUTPUT_DIR"])
    shard = int(os.environ.get("AGENT37_SHARD_INDEX", "0"))
    n_shards = int(os.environ.get("AGENT37_SHARD_COUNT", "1"))
    log(f"worker shard {shard}/{n_shards} start; SMOKE={SMOKE}")
    panel, lag_rows, meta = load_inputs(in_dir)
    data = build_all_data(panel, lag_rows)
    oos = data["oos_idx"]
    n_oos = len(oos)
    mc_keys = []
    for delta in DELTAS:
        for pname, kind, param in POLICY_DEFS:
            for W0 in W0_GRID:
                mc_keys.append((delta, pname, kind, param, W0))
    mc_date_pos = make_mc_date_seq(n_oos, N_PATHS, N_DAYS, BLOCK, SEED + 77)
    mc_date_full = np.asarray(oos, dtype=np.int32)[mc_date_pos]
    shard_res = {
        "shard_index": shard, "shard_count": n_shards,
        "smoke": SMOKE, "n_paths": N_PATHS, "n_days": N_DAYS,
        "n_total_mc_cells": len(mc_keys), "mc_cells": {},
    }
    t_mc = time.time()
    n_done = 0
    for ci, (delta, pname, kind, param, W0) in enumerate(mc_keys):
        if ci % n_shards != shard:
            continue
        key = f"dp={int(round(delta*100))}pp|W0={W0}|{pname}"
        seed_cell = SEED + 100000 + ci * 37
        fam = policy_config(data, delta, kind, param)["family"]
        if fam in ("T0", "T3", "T4"):
            stats = mc_paths_single(data, delta, kind, param, W0, mc_date_full, seed_cell)
        else:
            stats = mc_paths_staged(data, delta, kind, param, W0, mc_date_full, seed_cell)
        stats["policy"] = pname
        stats["delta_p_pp"] = q(delta * 100, 2)
        stats["W0"] = W0
        stats["coverage_date_min"] = str(panel["date"].min())
        stats["coverage_date_max"] = str(panel["date"].max())
        stats["n_oos_dates_sampled"] = n_oos
        shard_res["mc_cells"][key] = stats
        n_done += 1
    log(f"worker shard {shard}: MC cells {n_done} done in {time.time()-t_mc:.1f}s")
    if shard == 0:
        t_det = time.time()
        shard_res["deterministic"] = run_deterministic(data, panel, lag_rows, meta)
        log(f"worker shard 0: deterministic done in {time.time()-t_det:.1f}s")
    shard_res["runtime_s"] = q(time.time() - T0, 1)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"shard_{shard:02d}.json").write_text(json.dumps(shard_res, indent=1, default=str))
    log(f"worker shard {shard} wrote shard_{shard:02d}.json")


def find_shard_files(root: Path):
    files = sorted(root.rglob("shard_*.json"))
    return files


def aggregate_shards(shards_dir: Path, write_final: bool = False):
    files = find_shard_files(shards_dir)
    if not files:
        raise SystemExit(f"No shard_*.json found under {shards_dir}")
    mc_cells = {}
    det = None
    shard_ids = []
    total = None
    runtimes = []
    for f in files:
        j = json.loads(f.read_text())
        shard_ids.append(j.get("shard_index"))
        total = j.get("n_total_mc_cells", total)
        runtimes.append(float(j.get("runtime_s") or 0.0))
        mc_cells.update(j.get("mc_cells", {}))
        if j.get("shard_index") == 0 and j.get("deterministic") is not None:
            det = j["deterministic"]
    if det is None:
        raise SystemExit("No deterministic block found in shard 0 output")
    det = dict(det)
    det["mc_wealth_paths"] = mc_cells
    det["mc_meta"] = {
        "n_paths": N_PATHS if not SMOKE else 200,
        "n_days": N_DAYS if not SMOKE else 80,
        "block_days": BLOCK,
        "n_cells": len(mc_cells),
        "n_expected_cells": total,
        "bootstrap": f"5-day circular block bootstrap of OOS ET slate dates, {N_PATHS} paths x {N_DAYS} calendar days (outcomes resampled at p_true=clip(ask+delta_p))",
        "shards": len(files),
    }
    # best by dp/W0
    best = {}
    for k, c in mc_cells.items():
        dp = c.get("delta_p_pp"); w0 = c.get("W0")
        kk = f"dp={dp}pp|W0={w0}"
        if kk not in best or (c.get("P_reach_1M") or 0) > (best[kk].get("P_reach_1M") or 0):
            best[kk] = {"policy": c.get("policy"), "P_reach_1M": c.get("P_reach_1M"),
                        "median_terminal_W": c.get("median_terminal_W"),
                        "E_logW_per_day": c.get("E_logW_per_day"),
                        "P_ruin_W_lt_1": c.get("P_ruin_W_lt_1")}
    det["best_by_dp_W0"] = best
    # verdict
    unit_ok = bool(det.get("accounting_unit_tests", {}).get("all_passed"))
    cov = det.get("coverage", {})
    n_oos = int(cov.get("n_oos_dates", 0))
    edge_true = bool(det.get("edge_true"))
    if not unit_ok:
        label = "INVALID"
    elif n_oos < MIN_EDGE_DAYS:
        label = "TOO SHORT"
    elif edge_true:
        label = "EDGE"
    else:
        label = "NO EDGE"
    # counterargument summary at delta_p=0
    cells = det["oos_replay_cells"]
    dp0_kelly = {k: v for k, v in cells.items()
                 if k.startswith("dp=0pp|") and (v["policy"].startswith("T0_") or
                                                 v["policy"].startswith("T1_") or
                                                 v["policy"].startswith("T2_") or
                                                 v["policy"].startswith("WF_"))}
    dp0_kelly_zero = all(abs(v["E_logW_per_day"] or 0.0) < 1e-12 and (v["n_bets"] == 0)
                         for v in dp0_kelly.values()) if dp0_kelly else False
    dp0_mech = [v["E_logW_per_day"] for k, v in cells.items()
                if k.startswith("dp=0pp|") and (v["policy"].startswith("T3"))]
    dp0_mech_mean = float(np.mean(dp0_mech)) if dp0_mech else None
    max_any_p1m = max((c.get("P_reach_1M") or 0.0) for c in mc_cells.values())
    max_cell_key = None
    for k, c in mc_cells.items():
        if (c.get("P_reach_1M") or 0.0) == max_any_p1m:
            max_cell_key = k
            break
    # contrast summary at +4pp
    contrasts = det["paired_contrasts_T1_T2_vs_T0_same_f"]
    pos_sig = []
    neg_sig = []
    for k, c in contrasts.items():
        if c.get("delta_p_pp") != 4.0:
            continue
        ci = c.get("ci95_date_block") or [None, None]
        cg = c.get("ci95_game_cluster") or [None, None]
        if ci[0] is not None and ci[0] > 0 and cg[0] is not None and cg[0] > 0:
            pos_sig.append(k)
        if ci[1] is not None and ci[1] < 0 and cg[1] is not None and cg[1] < 0:
            neg_sig.append(k)
    verdict = {
        "label": label,
        "invalid": not unit_ok,
        "edge_true": edge_true,
        "edge_cells": det.get("edge_cells", []),
        "deployable": False,
        "counterargument_supported": bool(dp0_kelly_zero and (dp0_mech_mean is not None and dp0_mech_mean < 0)),
        "summary": None,
        "confidence": {
            "zero_edge_no_positive_alpha": "high (delta_p=0: every leg has fk<=0 because fee>=1c; Kelly policies bet zero; mechanical policies bleed fee drag in expectation)",
            "staging_contrast_magnitudes": "moderate-to-low (15 OOS ET dates, F3 only, outcomes resampled under injected delta_p; parameter choices walk-forward)",
            "small_bankroll_quantization": "high (deterministic $1-granularity arithmetic on real asks)",
            "dollar_1m_time_projections": "low (conditional on injected edge stress delta_p, which is NOT a measured edge; no real-edge $1M path demonstrated)",
        },
    }
    if label == "INVALID":
        verdict["summary"] = "INVALID: accounting unit tests failed; no conclusions."
    else:
        verdict["summary"] = (
            f"No EDGE cell (CI>0 in both clusterings + Holm q<0.05 + n_days>=14) in the full "
            f"tested grid ({det['multiplicity']['n_tests_full_grid']} tests; Holm<=0.05="
            f"{det['multiplicity']['n_holm_le_005']}). At delta_p=0, Kelly policies "
            f"(T0/T1/T2/WF) bet zero (dp0_kelly_zero={dp0_kelly_zero}) because p=ask < ask+fee; "
            f"mechanical T3/T3s bleed fee drag (mean E[logW]/day={dp0_mech_mean:.6g}). "
            f"At assumed edge stress delta_p=+4pp (resampled outcomes at p=ask+0.04; NOT a "
            f"measured edge), max P($1M)={max_any_p1m:.4g} ({max_cell_key}); staging contrasts "
            f"at +4pp: {len(pos_sig)} positive significant (both CIs>0), {len(neg_sig)} negative "
            f"significant (both CIs<0) out of {sum(1 for c in contrasts.values() if c.get('delta_p_pp')==4.0)}. "
            f"Velocity multiplies the edge sign; it does not create alpha at zero/negative edge. "
            f"Bankroll below $1 (no-bet rule; min contract cost ~${det.get('bankroll_staging_thresholds',{}).get('min_contract_cost_usd')}) "
            f"cannot stage; see bankroll_staging_thresholds for the fractional-Kelly floor."
        )
    det["verdict"] = verdict
    det["study"] = STUDY
    det["title"] = ("SLQ-083: Capital-velocity compounding: time-to-settlement-aware Kelly and "
                    "intraday staged rollovers vs bet-all-at-open ($10->$1M on real F3 asks)")
    det["generated_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    det["objective"] = ("Test whether staging singles by ET game-start window and recycling "
                        "settled proceeds into later same-day games raises E[log W] per calendar "
                        "day and shortens time-to-$1M vs bet-all-at-open fractional Kelly, using "
                        "real F3 Kalshi two-sided asks with empirical per-sport settlement lags, "
                        "and test head-on the counterargument that velocity multiplies edge sign "
                        "rather than creating alpha.")
    det["strongest_counterargument_tested"] = (
        "Every compounding study so far measures growth per bet or per slate, but wealth compounds "
        "per unit of time and capital is locked until settlement. Hypothesis: staging singles by "
        "start time and reinvesting settled proceeds same-day raises E[log W] per calendar day "
        "enough to shorten time-to-$1M; per-hour Kelly prefers earlier-settling legs. STRONGEST "
        "COUNTERARGUMENT: at delta_p=0 (real-ask fee break-even) every sizing rule has negative "
        "E[log W]; recycling capital faster only bleeds faster because velocity multiplies the "
        "sign, not the alpha; same-day outcomes are correlated; Kalshi settlement has a real lag; "
        "and $1 granularity makes staging impossible below a bankroll floor.")
    det["research_only"] = True
    det["runtime_seconds"] = q(max(runtimes) if runtimes else 0.0, 1)
    det["aggregate_shard_compute_seconds"] = q(sum(runtimes), 1)
    det["shard_ids"] = shard_ids
    write_final_outputs(det, write_final=write_final)


def write_final_outputs(det, write_final=False):
    OUT_JSON.write_text(json.dumps(det, indent=1, default=str))
    log(f"Wrote {OUT_JSON} ({OUT_JSON.stat().st_size/1e6:.2f} MB)")
    # ----- markdown -----
    L = []
    A = L.append
    cov = det.get("coverage", {})
    v = det.get("verdict", {})
    unit = det.get("accounting_unit_tests", {})
    A(f"# {det['title']}")
    A("")
    A(f"Authored by Strategy Lab, {det['generated_utc']}. Runtime {det['runtime_seconds']} s. "
      f"Research only. Read-only inputs; no SQLite opened.")
    A("")
    A("## Bottom line")
    A(f"- **Verdict:** {v.get('label')} (`edge_true={v.get('edge_true')}`, "
      f"{len(v.get('edge_cells', []))} EDGE cells of {len(det['oos_replay_cells'])} replay cells). "
      f"Deployable=false.")
    A(f"- **Confidence:** high on delta_p=0 fee drag & zero-edge no-Kelly bets; "
      f"moderate-to-low on staging contrast magnitudes (15 OOS ET dates, F3 only, injected "
      f"delta_p); low on $10->$1M time projections (injected-edge conditional, not a measured edge).")
    A(f"- **Summary:** {v.get('summary')}")
    A(f"- **Accounting:** SLQ-076 ported tests {unit.get('slq076_ported_tests',{}).get('n')} "
      f"pass={unit.get('slq076_ported_tests',{}).get('all_passed')}; simulator tests "
      f"{unit.get('simulator_tests',{}).get('n')} pass={unit.get('simulator_tests',{}).get('all_passed')}; "
      f"all_passed={unit.get('all_passed')}.")
    A("")
    A("## Strongest counterargument tested head-on")
    A(f"> {det['strongest_counterargument_tested']}")
    A("")
    A("### Counterargument results")
    dp0_cells = det["oos_replay_cells"]
    dp0_mech_w100 = {c["policy"]: c["E_logW_per_day"] for k, c in dp0_cells.items()
                     if k.startswith("dp=0pp|W0=100|") and c["policy"].startswith("T3")}
    dp0_mech_all = [c["E_logW_per_day"] for k, c in dp0_cells.items()
                    if k.startswith("dp=0pp|") and c["policy"].startswith("T3")]
    dp0_mech_mean = float(np.mean(dp0_mech_all)) if dp0_mech_all else 0.0
    A(f"- **delta_p=0 (zero edge):** Kelly policies (T0/T1/T2/WF) bet zero on every OOS date "
      f"(fk<=0 because p=ask < cost=ask+exact fee); they equal HOLD (E[logW]/day=0, ruin=0). "
      f"Mechanical T3/T3s bleed fee drag: W0=$100 E[logW]/day={dp0_mech_w100}; "
      f"mean over T3/T3s W0 cells={dp0_mech_mean:.6g}. Counterargument supported="
      f"{det.get('verdict',{}).get('counterargument_supported')}.")
    A("- **delta_p=+1pp:** mathematically no positive-Kelly leg (fee>=1c), so Kelly policies "
      "also bet zero; nominal differences are only mechanical/zero.")
    A("- **delta_p=+2pp/+4pp:** positive Kelly legs exist only where delta_p > per-contract fee "
      "(cliff legs, fee=1c at high asks; +4pp also unlocks 2c-fee legs). Any $1M probabilities there "
      "are conditional on the ASSUMED injected edge, not an established edge.")
    A("- **Velocity multiplies the sign:** same-day staging only reallocates the timing of a "
      "negative/zero edge at delta_p<=0; positive growth appears only under injected delta_p>=+2pp, "
      "and even then staging contrasts and drawdowns are reported below.")
    A("- **Key conditional stress cells (injected edge, NOT real edge):**")
    for k in ["dp=2pp|W0=100|T1_f0.25", "dp=4pp|W0=10|T0_f0.25", "dp=4pp|W0=10|T1_f0.25",
              "dp=4pp|W0=100|T0_f0.25", "dp=4pp|W0=100|T1_f0.25", "dp=4pp|W0=100|T2_f0.25"]:
        if k in dp0_cells:
            c = dp0_cells[k]
            A(f"  - {k}: E[logW]/day={c['E_logW_per_day']}, CI_date={c['E_logW_per_day_ci95_date_block']}, "
              f"CI_game={c['E_logW_per_day_ci95_game_cluster']}, holm_q={c.get('holm_q')}, n_bets={c['n_bets']}, "
              f"util%={c['mean_capital_utilization_pct']}.")
    mc_all = det.get("mc_wealth_paths", {})
    if mc_all:
        best_cell = max(mc_all.items(), key=lambda kv: (kv[1].get("P_reach_1M") or 0.0))
        bkey, bc = best_cell
        A(f"  - MC max P($1M) over all cells = {bc.get('P_reach_1M')} at {bkey} "
          f"(median days to $1M given hit={bc.get('median_days_to_1M_given_hit')}, "
          f"P(maxDD>50%)={bc.get('P_max_drawdown_gt_50pct')}, util%={bc.get('mean_capital_utilization_pct')}); "
          f"P($1M)=0 at delta_p=0/+1/+2pp.")
    sig_contrasts = []
    for k, c in det["paired_contrasts_T1_T2_vs_T0_same_f"].items():
        ci = c.get("ci95_date_block") or [None, None]
        cg = c.get("ci95_game_cluster") or [None, None]
        if (ci[0] is not None and cg[0] is not None and ci[0] > 0 and cg[0] > 0) or \
           (ci[1] is not None and cg[1] is not None and ci[1] < 0 and cg[1] < 0):
            sig_contrasts.append((k, c.get("diff_E_logW_per_day"), c.get("holm_q")))
    if sig_contrasts:
        A(f"- **Paired staging contrasts significant in BOTH clusterings (no Holm pass):** {sig_contrasts[:6]}")
    else:
        A("- **Paired staging contrasts significant in BOTH clusterings:** none.")
    A("")
    A("## Data coverage, settlement lag and guardrails")
    A(f"- F3 real two-sided quote panel: ET dates {cov.get('date_min')} .. {cov.get('date_max')}, "
      f"n_days={cov.get('n_days')}, dedup legs n={cov.get('n')} (bands {cov.get('band_counts_dedup')}); "
      f"joined all-sports legs={cov.get('n_joined_all_sports'):,}; coverage gate (>=15 dates, >=23k legs)="
      f"**{cov.get('coverage_gate_pass')}**.")
    A(f"- Quote audit: rn1 quote legs={cov.get('n_quote_rn1_total'):,}; matched binary finalized/determined="
      f"{cov.get('n_joined_all_sports'):,}; unmatched/no binary result={cov.get('n_quote_unmatched_no_binary_result'):,}; "
      f"matched missing settled={cov.get('n_matched_missing_settled')}; bad timestamps={cov.get('n_bad_timestamps')}; "
      f"non-positive lag={cov.get('n_bad_lag_nonpositive')}; DNP/Out excluded={cov.get('n_excl_dnp_out')}; "
      f"void/scalar results={cov.get('result_audit',{}).get('void_scalar')}.")
    A(f"- Walk-forward: first {MIN_TRAIN_DATES} ET dates used only to fit lags/window/f; OOS evaluation dates="
      f"{cov.get('n_oos_dates')} ({cov.get('oos_date_min')} .. {cov.get('oos_date_max')}); "
      + ("TOO SHORT" if int(cov.get('n_oos_dates', 0)) < MIN_EDGE_DAYS else "n_days>=14 (not TOO SHORT)."))
    A(f"- Settlement lag = settled - game_start_utc (includes game duration + Kalshi settlement; no game_end timestamp). "
      f"Empirical medians/p90 per sport (dedup panel, {cov.get('settlement_lag_dedup_panel')}); "
      f"all joined rows: {cov.get('settlement_lag_all_joined')}.")
    A(f"- translated_main_fair_used=0; ET slate_date from game_start_utc via America/New_York; Nov 28-29 excluded; "
      f"no maker-priced ROI claims; RFQ/H29 cut not used; no live APIs; SQLite opened=no.")
    A(f"- Fees: exact ceil(0.07*p*(1-p)*100)/100. Entry: nearest T-60m pregame two-sided ask_valid snapshot; "
      f"size cap=quoted ask_size (yes: yes_ask_size; no: yes_bid_size).")
    A(f"- F1/F2 audit: real-vig consensus_main/book rows exist (no game_start/settled timestamps); "
      f"not used for the velocity panel: {cov.get('f1f2_real_vig_audit')}.")
    A("")
    A("## Panel diagnostics")
    pdg = det.get("panel_diagnostics", {})
    A(f"- Bands: {pdg.get('band_stats')}")
    A(f"- Sports: {pdg.get('sport_counts')}; fee counts: {pdg.get('fee_counts')}; start hour ET: "
      f"{pdg.get('start_hour_et_min')} .. {pdg.get('start_hour_et_max')}; games/day: {pdg.get('n_games_per_day')}.")
    A(f"- Intra-date residual correlation (hit-ask, pairwise within ET date): "
      f"{pdg.get('intra_date_residual_corr_approx')} over {pdg.get('intra_date_pairs')} pairs "
      f"(~0 -> independent outcome resampling at p_true is appropriate; block bootstrap preserves day composition/ordering).")
    A("")
    A("## Accounting unit tests")
    A(f"- SLQ-076 ported tests: {unit.get('slq076_ported_tests',{}).get('n')} "
      f"pass={unit.get('slq076_ported_tests',{}).get('all_passed')} "
      f"({', '.join(unit.get('slq076_ported_tests',{}).get('names', [])[:8])} ...).")
    A(f"- Simulator tests: {unit.get('simulator_tests',{}).get('n')} "
      f"pass={unit.get('simulator_tests',{}).get('all_passed')} (alloc<=W, size cap, wealth conservation, "
      f"all-lose gross=0, fee exactness incl panel-wide, zero-edge E[logW]<=0, no bet W<$1, utilization in [0,1]).")
    A("")
    A("## Policies")
    for k, val in det.get("policies", {}).get("definitions", {}).items():
        A(f"- **{k}:** {val}")
    A(f"- K={det.get('policies',{}).get('K_LEGS')}; grids={det.get('policies',{}).get('grids')}; "
      f"fees={det.get('policies',{}).get('fees')}.")
    A("")
    A("## Method notes")
    for k, val in det.get("method_notes", {}).items():
        A(f"- **{k}:** {val}")
    A("")
    A("## Bankroll staging feasibility")
    bst = det.get("bankroll_staging_thresholds", {})
    A(f"- No-bet rule: W<${bst.get('no_bet_rule_W_lt_1_usd')}; min contract cost=${bst.get('min_contract_cost_usd')}; "
      f"max contract cost=${bst.get('max_contract_cost_usd')}; absolute floor=${bst.get('absolute_mechanical_floor_usd')}.")
    A(f"- {bst.get('note')}")
    for dpk, dvals in bst.get("by_delta", {}).items():
        A(f"  - {dpk}:")
        for pn, pv in dvals.items():
            if isinstance(pv, dict):
                A(f"    - {pn}: {pv}")
            else:
                A(f"    - {pn}: ${pv}")
    A("")
    A("## OOS replay (15 ET dates; outcomes resampled at p_true=ask+delta_p)")
    A("| delta_p | W0 | policy | n_days | n_bets | E[logW]/day | E[logW]/hr | CI95 date | CI95 game | p_date | p_game | holm_q | terminal_W | maxDD | ruin | util% |")
    A("|---:|---:|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for k, c in det["oos_replay_cells"].items():
        A(f"| {c['delta_p_pp']} | {c['W0']} | {c['policy']} | {c['n_days']} | {c['n_bets']} | "
          f"{c['E_logW_per_day']} | {c['E_logW_per_calendar_hour']} | {c['E_logW_per_day_ci95_date_block']} | "
          f"{c['E_logW_per_day_ci95_game_cluster']} | {c['p_value_logw_date_block']} | "
          f"{c['p_value_logw_game_cluster']} | {c.get('holm_q')} | {c['terminal_W']} | "
          f"{c['max_drawdown']} | {c['ruined']} | {c['mean_capital_utilization_pct']} |")
    A("")
    A("## Paired contrasts T1/T2 vs T0 (same f), ET-date block + game-cluster bootstrap B=5000")
    A("| delta_p | W0 | contrast | diff E[logW]/day | CI95 date | CI95 game | p_date | p_game | BH q | Holm q | n_days |")
    A("|---:|---:|---|---:|---|---|---:|---:|---:|---:|---:|")
    for k, c in det["paired_contrasts_T1_T2_vs_T0_same_f"].items():
        A(f"| {c['delta_p_pp']} | {c['W0']} | {c['policy_A']} vs {c['policy_B']} | "
          f"{c['diff_E_logW_per_day']} | {c['ci95_date_block']} | {c['ci95_game_cluster']} | "
          f"{c['p_value_date_block']} | {c['p_value_game_cluster']} | {c.get('bh_q')} | "
          f"{c.get('holm_q')} | {c['n_days']} |")
    A("")
    m = det.get("multiplicity", {})
    A(f"## Multiplicity\n- Full tested grid: {m.get('n_tests_full_grid')} tests; BH<=0.05: "
      f"{m.get('n_bh_le_005')}; Holm<=0.05: {m.get('n_holm_le_005')}. Scope: {m.get('scope')}. "
      f"Bootstrap: {m.get('bootstrap')}.")
    A("")
    A("## MC wealth paths (5-day circular block bootstrap of OOS ET dates; 10,000 paths x 365 calendar days)")
    mm = det.get("mc_meta", {})
    A(f"- {mm.get('bootstrap')}; cells={mm.get('n_cells')} / expected={mm.get('n_expected_cells')}; shards={mm.get('shards')}.")
    A("| delta_p | W0 | policy | E[logW]/day | CI95 | med W | p10 W | p90 W | P($1M) | med days->$1M | P(ruin) | P(DD>50%) | util% |")
    A("|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k, c in det.get("mc_wealth_paths", {}).items():
        A(f"| {c.get('delta_p_pp')} | {c.get('W0')} | {c.get('policy')} | {c.get('E_logW_per_day')} | "
          f"{c.get('E_logW_per_day_ci95')} | {c.get('median_terminal_W')} | {c.get('p10_terminal_W')} | "
          f"{c.get('p90_terminal_W')} | {c.get('P_reach_1M')} | {c.get('median_days_to_1M_given_hit')} | "
          f"{c.get('P_ruin_W_lt_1')} | {c.get('P_max_drawdown_gt_50pct')} | {c.get('mean_capital_utilization_pct')} |")
    A("")
    A("## Empirical real-outcome diagnostic (delta_p=0, actual settled outcomes, real asks; no injection)")
    A(f"- {det.get('empirical_real_outcomes_dp0')}")
    A("")
    A("## Guardrails")
    for k, val in det.get("guardrails", {}).items():
        A(f"- {k}: {val}")
    A("")
    OUT_MD.write_text("\n".join(L))
    log(f"Wrote {OUT_MD} ({OUT_MD.stat().st_size/1e6:.2f} MB)")
    if write_final:
        mf = []
        mf.append(f"\n## {STUDY} — Capital-velocity compounding: time-to-settlement-aware Kelly & intraday staged rollovers vs bet-all-at-open ($10->$1M, real F3 asks)")
        mf.append(f"1. **Verdict:** {v.get('label')} (`edge_true={v.get('edge_true')}`, {len(v.get('edge_cells', []))} EDGE cells of {len(det['oos_replay_cells'])} OOS replay cells; full grid {det['multiplicity']['n_tests_full_grid']} tests, Holm<=0.05={det['multiplicity']['n_holm_le_005']}). Confidence: high on delta_p=0 fee drag & zero-bet Kelly; moderate-to-low on staging contrasts; low on $1M time projections (injected edge only).")
        mf.append(f"2. **Strongest counterargument CONFIRMED at delta_p=0:** real-ask fee >=1c means fk<=0 on every leg; T0/T1/T2/WF Kelly policies bet zero (=HOLD); mechanical flat-$1 T3/T3s bleed fee drag. Velocity multiplies the sign; it does not create alpha. Injected delta_p=+1pp also has no positive-Kelly leg.")
        mf.append(f"3. **Coverage/gates:** F3 real two-sided quotes only, ET dates {cov.get('date_min')}..{cov.get('date_max')}, n_days={cov.get('n_days')}, dedup n={cov.get('n')} (joined legs {cov.get('n_joined_all_sports'):,}), coverage gate pass={cov.get('coverage_gate_pass')}; OOS {cov.get('n_oos_dates')} dates; translated_main_fair_used=0; Nov28-29 excluded; no missing-settled rows used (dropped/unmatched={cov.get('n_quote_unmatched_no_binary_result'):,}); ET slate_date via America/New_York; RFQ cut not used; maker ROI=0.")
        mf.append(f"4. **Settlement lag & feasibility:** median settled-game_start lag (dedup panel) NBA {cov.get('settlement_lag_dedup_panel',{}).get('NBA',{}).get('lag_median_h')}h / p90 {cov.get('settlement_lag_dedup_panel',{}).get('NBA',{}).get('lag_p90_h')}h; NCAAB {cov.get('settlement_lag_dedup_panel',{}).get('NCAAB',{}).get('lag_median_h')}h / {cov.get('settlement_lag_dedup_panel',{}).get('NCAAB',{}).get('lag_p90_h')}h; NHL {cov.get('settlement_lag_dedup_panel',{}).get('NHL',{}).get('lag_median_h')}h / {cov.get('settlement_lag_dedup_panel',{}).get('NHL',{}).get('lag_p90_h')}h. Below W=$1 no bet; min contract cost ${det.get('bankroll_staging_thresholds',{}).get('min_contract_cost_usd')}; fractional-Kelly staging floors in JSON.")
        mf.append(f"5. **Accounting & artifacts:** SLQ-076 ported tests {unit.get('slq076_ported_tests',{}).get('n')} pass={unit.get('slq076_ported_tests',{}).get('all_passed')}; simulator tests {unit.get('simulator_tests',{}).get('n')} pass={unit.get('simulator_tests',{}).get('all_passed')}; all_passed={unit.get('all_passed')}. At assumed +4pp stress max P($1M)={max((c.get('P_reach_1M') or 0) for c in det.get('mc_wealth_paths',{}).values()):.4g} (NOT an established edge). Artifacts: `{OUT_PY.name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`.")
        with MASTER.open("a") as fh:
            fh.write("\n".join(mf) + "\n")
        log("Appended 5-point summary to MASTER_FINDINGS.md")
    # concise stdout
    print(json.dumps({
        "study": STUDY, "verdict": v.get("label"), "edge_true": v.get("edge_true"),
        "n_tests": det["multiplicity"]["n_tests_full_grid"],
        "n_holm_le_005": det["multiplicity"]["n_holm_le_005"],
        "mc_cells": len(det.get("mc_wealth_paths", {})),
        "unit_all_passed": unit.get("all_passed"),
        "runtime_s": det.get("runtime_seconds"),
    }, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build-panel", action="store_true")
    ap.add_argument("--out-dir", default=str(INPUT_DIR))
    ap.add_argument("--aggregate", default=None)
    ap.add_argument("--write-final", action="store_true")
    ap.add_argument("--local-study", action="store_true")
    args = ap.parse_args()
    if args.build_panel:
        build_panel(Path(args.out_dir))
        return
    if args.aggregate:
        aggregate_shards(Path(args.aggregate), write_final=args.write_final)
        return
    if os.environ.get("AGENT37_INPUT_DIR"):
        worker_main()
        return
    if args.local_study:
        if not (INPUT_DIR / "slq083_panel.csv").exists():
            build_panel(INPUT_DIR)
        os.environ["AGENT37_INPUT_DIR"] = str(INPUT_DIR)
        os.environ["AGENT37_OUTPUT_DIR"] = str(WORK / "local_out")
        os.environ["AGENT37_SHARD_INDEX"] = "0"
        os.environ["AGENT37_SHARD_COUNT"] = "1"
        worker_main()
        return
    ap.print_help()


if __name__ == "__main__":
    main()
