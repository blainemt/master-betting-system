#!/usr/bin/env python3
"""XRES-040 panel builder (research only, read-only inputs).

Inputs (read-only):
  research/model_continuous/quote_time_log/log/*.parquet  (real Kalshi quotes + top-of-book sizes)
  research/forward_tracker/results.jsonl                   (yes/no settlements)

Outputs (new files only, inside research/freebuff_runs/xres040_work/):
  panel_entries.parquet   : one entry per (ticker, side) for Pregame T-180 and Late Pregame T-15
  panel_settled.parquet   : settled rows with causal microstructure features (for markouts)
  build_summary.json      : compact counts

Guardrails:
  * real Kalshi yes/no quotes only; translated source rows dropped;
  * ET slate_date = America/New_York date of game_start_utc;
  * Nov 28-29 ET slates excluded; void/scalar settlements excluded.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "xres040_work"
GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RES = ROOT / "research/forward_tracker/results.jsonl"

TAKER_RATE = 0.07
MAKER_RATE = 0.0175
SIZES = [5, 25, 100, 250]
LAMBDA_WINDOW = 4       # prior snapshot transitions (~2h at 30m cadence)
DEPTH_DECAY = 1.0       # flat size per +1c beyond top-of-book (primary L2 proxy)
DEPTH_DECAY_CONS = 0.5  # conservative geometric decay sensitivity


def log(msg):
    print(f"[XRES-040 build] {msg}", flush=True)


def fee_ceil(price, rate):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def vwap_proxy(ask, ask_size, target_usd, decay=DEPTH_DECAY):
    """Top-of-book-exact, beyond-top extrapolated VWAP proxy for a buy order.

    Level 0 is the real best ask with real displayed ask_size. Deeper levels
    (unobserved in the archive) are modeled at +1c steps with geometric size
    decay `decay` per level. Returns (vwap, contracts, top_fill_frac, levels_used).
    """
    ask = float(ask)
    ask_size = float(ask_size) if ask_size is not None and np.isfinite(ask_size) else 0.0
    if not np.isfinite(ask) or ask <= 0 or ask >= 1 or target_usd <= 0:
        return (np.nan, np.nan, np.nan, np.nan)
    target_contracts = target_usd / ask
    if ask_size <= 0:
        ask_size = 1.0
    remaining = target_contracts
    cost = 0.0
    filled = 0.0
    levels = 0
    top_fill = 0.0
    for k in range(0, 60):
        px = ask + 0.01 * k
        if px > 0.995:
            px = 0.995
        sz = ask_size * (decay ** k) if k > 0 else ask_size
        if sz <= 0:
            break
        take = min(remaining, sz)
        if k == 0:
            top_fill = take / target_contracts if target_contracts > 0 else 0.0
        cost += take * px
        filled += take
        remaining -= take
        levels = k + 1
        if remaining <= 1e-9:
            break
    if remaining > 1e-6:
        # Unfillable remainder priced at the worst level (0.995).
        cost += remaining * 0.995
        filled += remaining
    vwap = cost / filled if filled > 0 else np.nan
    return (vwap, filled, top_fill, levels)


def load_results():
    yes_no, excluded = {}, {}
    with open(RES) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            t, res = r.get("ticker"), r.get("result")
            if not t:
                continue
            if res in ("yes", "no"):
                yes_no[t] = res
            else:
                excluded[t] = res
    return yes_no, excluded


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    yes_no, excluded = load_results()
    res_df = pd.DataFrame({"ticker": list(yes_no.keys()), "result": list(yes_no.values())})
    con = duckdb.connect()
    con.register("res", res_df)
    con.execute("SET memory_limit='2500MB'")
    con.execute("SET threads=4")
    con.execute("SET preserve_insertion_order=false")

    # ------------------------------------------------------------------ raw + settled
    log("building settled base table ...")
    con.execute(f"""
        CREATE TABLE base AS
        SELECT CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
               ticker, side, game_key AS gid, sport, series, market_type, line,
               player, team, model_p, model_source, model_status,
               bid, ask, yes_bid, yes_ask, no_bid, no_ask,
               yes_bid_size, yes_ask_size, volume, open_interest,
               minutes_to_tip, pregame, ask_valid,
               CAST(game_start_utc AS TIMESTAMPTZ) AS gst,
               strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York',
                        '%Y-%m-%d') AS slate_et,
               lower(coalesce(model_source,'')) AS src_l
        FROM read_parquet('{GLOB}', union_by_name=True)
        WHERE side IN ('yes','no') AND pregame
    """)
    n_raw = con.execute("SELECT count(*) FROM base").fetchone()[0]
    n_translated = con.execute(
        "SELECT count(*) FROM base WHERE src_l LIKE '%translated%'").fetchone()[0]
    con.execute(f"""
        CREATE TABLE settled AS
        SELECT b.*,
               r.result,
               CAST(r.result = b.side AS INTEGER) AS hit,
               (b.ask - b.bid) AS spread,
               (b.bid + b.ask) / 2.0 AS mid,
               CASE WHEN b.side='yes' THEN b.yes_bid_size ELSE b.yes_ask_size END AS bid_size,
               CASE WHEN b.side='yes' THEN b.yes_ask_size ELSE b.yes_bid_size END AS ask_size
        FROM base b JOIN res r USING(ticker)
        WHERE b.ask_valid AND b.bid > 0 AND b.ask > 0 AND b.ask < 1 AND b.ask >= b.bid
          AND b.minutes_to_tip > 0 AND b.gst IS NOT NULL
          AND b.src_l NOT LIKE '%translated%'
          AND strftime(b.gst AT TIME ZONE 'America/New_York', '%m-%d') NOT IN ('11-28','11-29')
          AND b.slate_et >= '2026-12-03' AND b.slate_et <= '2026-12-25'
    """)
    con.execute("DROP TABLE base")
    n_settled = con.execute("SELECT count(*) FROM settled").fetchone()[0]
    cov = con.execute(
        "SELECT min(slate_et), max(slate_et), count(DISTINCT slate_et), count(DISTINCT gid) FROM settled"
    ).fetchone()
    log(f"settled rows={n_settled:,} raw={n_raw:,} translated_dropped={n_translated} "
        f"dates={cov[2]} range={cov[0]}..{cov[1]}")

    # ------------------------------------------------------------------ causal features
    log("computing causal microstructure features ...")
    # microprice + skew, depth, prior snapshot transitions, rolling lambda/R2, depth pull, burst
    con.execute(f"""
        CREATE TABLE feat AS
        SELECT *,
               CASE WHEN (bid_size + ask_size) > 0
                    THEN (bid * ask_size + ask * bid_size) / (bid_size + ask_size)
                    ELSE mid END AS p_micro,
               CASE WHEN (bid_size + ask_size) > 0
                    THEN (bid * ask_size + ask * bid_size) / (bid_size + ask_size) - mid
                    ELSE 0.0 END AS micro_skew,
               (bid_size + ask_size) AS total_depth,
               CASE WHEN (bid_size + ask_size) > 0
                    THEN (bid_size - ask_size) / (bid_size + ask_size) ELSE 0.0 END AS obi
        FROM settled
    """)
    con.execute("DROP TABLE settled")
    con.execute("ALTER TABLE feat RENAME TO settled")

    # prior snapshot fields + future min ask
    con.execute("""
        CREATE TABLE f2 AS
        SELECT *,
          lag(ts) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ts,
          lag(bid) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_bid,
          lag(ask) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ask,
          lag(mid) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_mid,
          lag(bid_size) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_bid_size,
          lag(ask_size) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ask_size,
          lag(total_depth) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_depth,
          lag(volume) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_volume,
          min(ask) OVER (PARTITION BY ticker, side ORDER BY ts
                         ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask,
          count(*) OVER (PARTITION BY ticker, side ORDER BY ts
                         ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS n_future
        FROM settled
    """)
    con.execute("DROP TABLE settled")
    con.execute("ALTER TABLE f2 RENAME TO settled")

    con.execute(f"""
        CREATE TABLE f3 AS
        SELECT *,
          (epoch(ts) - epoch(prev_ts)) / 60.0 AS gap_min,
          CASE WHEN gap_min > 0 AND gap_min <= 180
               THEN (mid - prev_mid) ELSE NULL END AS dmid,
          CASE WHEN gap_min > 0 AND gap_min <= 180
               THEN greatest(coalesce(volume,0) - coalesce(prev_volume,0), 0.0)
               ELSE NULL END AS dvol
        FROM settled
    """)
    con.execute("DROP TABLE settled")
    con.execute("ALTER TABLE f3 RENAME TO settled")

    con.execute("""
        CREATE TABLE f4 AS
        SELECT *,
          CASE WHEN dmid IS NOT NULL AND dvol IS NOT NULL
               THEN sign(dmid) * dvol / 1000.0 ELSE NULL END AS q_flow,
          CASE WHEN dmid IS NOT NULL AND dvol IS NOT NULL
               THEN q_flow * dmid ELSE NULL END AS qdmid,
          CASE WHEN dmid IS NOT NULL THEN q_flow * q_flow ELSE NULL END AS q2,
          CASE WHEN dmid IS NOT NULL THEN dmid * dmid ELSE NULL END AS dmid2
        FROM settled
    """)
    con.execute("DROP TABLE settled")
    con.execute("ALTER TABLE f4 RENAME TO settled")

    W = LAMBDA_WINDOW
    con.execute(f"""
        CREATE TABLE f5 AS
        SELECT *,
          sum(qdmid) OVER (PARTITION BY ticker, side ORDER BY ts
                           ROWS BETWEEN {W} PRECEDING AND CURRENT ROW) AS s_xy,
          sum(q2) OVER (PARTITION BY ticker, side ORDER BY ts
                        ROWS BETWEEN {W} PRECEDING AND CURRENT ROW) AS s_xx,
          sum(dmid2) OVER (PARTITION BY ticker, side ORDER BY ts
                           ROWS BETWEEN {W} PRECEDING AND CURRENT ROW) AS s_yy,
          count(dmid) OVER (PARTITION BY ticker, side ORDER BY ts
                            ROWS BETWEEN {W} PRECEDING AND CURRENT ROW) AS n_pairs,
          avg(dvol) OVER (PARTITION BY ticker, side ORDER BY ts
                          ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) AS dvol_prior_mean,
          stddev_pop(dvol) OVER (PARTITION BY ticker, side ORDER BY ts
                                 ROWS BETWEEN 4 PRECEDING AND 1 PRECEDING) AS dvol_prior_sd
        FROM settled
    """)
    con.execute("DROP TABLE settled")
    con.execute("ALTER TABLE f5 RENAME TO settled")

    con.execute("""
        CREATE TABLE f6 AS
        SELECT *,
          CASE WHEN s_xx > 1e-18 AND n_pairs >= 2 THEN s_xy / s_xx ELSE NULL END AS kyle_lambda,
          CASE WHEN s_xx > 1e-18 AND s_yy > 1e-18 AND n_pairs >= 2
               THEN (s_xy * s_xy) / (s_xx * s_yy) ELSE NULL END AS kyle_r2,
          CASE WHEN prev_depth > 0 THEN greatest(1.0 - total_depth / prev_depth, 0.0) ELSE NULL END AS depth_drop,
          CASE WHEN prev_ask_size > 0 THEN greatest(1.0 - ask_size / prev_ask_size, 0.0) ELSE NULL END AS ask_drop,
          CASE WHEN prev_ask_size > 0 THEN greatest(prev_ask_size - ask_size, 0.0) ELSE 0.0 END AS ask_pulled,
          CASE WHEN prev_depth > 0 THEN greatest(prev_depth - total_depth, 0.0) ELSE 0.0 END AS depth_pulled,
          CASE WHEN dvol IS NOT NULL THEN greatest(coalesce(volume,0) - coalesce(prev_volume,0), 0.0) ELSE NULL END AS vol_chg,
          CASE WHEN dvol_prior_mean > 0 AND dvol IS NOT NULL
               THEN dvol / dvol_prior_mean ELSE NULL END AS burst_ratio,
          CASE WHEN dvol_prior_mean > 0 AND dvol_prior_sd IS NOT NULL AND dvol IS NOT NULL
               THEN CASE WHEN (dvol_prior_sd * dvol_prior_sd) / dvol_prior_mean > 1
                         THEN 1.0 - 1.0 / ((dvol_prior_sd * dvol_prior_sd) / dvol_prior_mean)
                         ELSE 0.0 END
               ELSE NULL END AS hawkes_proxy
        FROM settled
    """)
    con.execute("DROP TABLE settled")
    con.execute("ALTER TABLE f6 RENAME TO settled")

    con.execute("""
        CREATE TABLE f7 AS
        SELECT *,
          CASE WHEN depth_drop > 0.40 AND vol_chg IS NOT NULL
                    AND vol_chg < 0.10 * depth_pulled THEN 1 ELSE 0 END AS depth_pull,
          CASE WHEN ask_drop > 0.40 AND vol_chg IS NOT NULL
                    AND vol_chg < 0.10 * ask_pulled THEN 1 ELSE 0 END AS ask_pull,
          CASE WHEN coalesce(burst_ratio, 0) > 2.0
                    OR coalesce(hawkes_proxy, 0) > 0.8 THEN 1 ELSE 0 END AS burst_flag
        FROM settled
    """)
    con.execute("DROP TABLE settled")
    con.execute("ALTER TABLE f7 RENAME TO settled")

    # ------------------------------------------------------------------ entries
    log("selecting T-180 and T-15 entries ...")
    con.execute("""
        CREATE TABLE close AS
        SELECT ticker, side, arg_max(ask, ts) AS ask_close, arg_max(bid, ts) AS bid_close,
               arg_max(mid, ts) AS mid_close, max(ts) AS ts_close
        FROM settled GROUP BY ticker, side
    """)

    parts = []
    # Pregame >30m: nearest snapshot to 180m in (135, 270]
    parts.append("""
        SELECT * FROM (
          SELECT s.*, 180 AS horizon_min, 'pregame_gt30' AS regime,
                 row_number() OVER (PARTITION BY s.ticker, s.side
                                    ORDER BY abs(s.minutes_to_tip - 180.0), s.ts) AS rk
          FROM settled s
          WHERE s.minutes_to_tip > 135.0 AND s.minutes_to_tip <= 270.0
            AND s.spread <= 0.0500001 AND s.n_future >= 1 AND s.future_min_ask IS NOT NULL
        ) WHERE rk = 1
    """)
    # Late pregame 0-30m: nearest snapshot to 15m in (0, 30]
    parts.append("""
        SELECT * FROM (
          SELECT s.*, 15 AS horizon_min, 'late_pregame_0_30' AS regime,
                 row_number() OVER (PARTITION BY s.ticker, s.side
                                    ORDER BY abs(s.minutes_to_tip - 15.0), s.ts) AS rk
          FROM settled s
          WHERE s.minutes_to_tip > 0.0 AND s.minutes_to_tip <= 30.0
            AND s.spread <= 0.0500001
        ) WHERE rk = 1
    """)
    con.execute("CREATE TABLE entries0 AS " + " UNION ALL ".join(parts))
    n_entries0 = con.execute("SELECT count(*) FROM entries0").fetchone()[0]

    con.execute("""
        CREATE TABLE entries AS
        SELECT e.*,
          e.ts + INTERVAL 30 MINUTE AS t30,
          e.ts + INTERVAL 60 MINUTE AS t60,
          c.ask_close, c.bid_close, c.mid_close, c.ts_close,
          m30.mid AS mid_30m, m30.ts AS ts_30m,
          m60.mid AS mid_60m, m60.ts AS ts_60m
        FROM entries0 e
        LEFT JOIN close c ON c.ticker=e.ticker AND c.side=e.side
        ASOF LEFT JOIN settled m30 ON m30.ticker=e.ticker AND m30.side=e.side AND m30.ts >= e.ts + INTERVAL 30 MINUTE
        ASOF LEFT JOIN settled m60 ON m60.ticker=e.ticker AND m60.side=e.side AND m60.ts >= e.ts + INTERVAL 60 MINUTE
    """)
    con.execute("DROP TABLE entries0")
    log("extracting entries to pandas ...")
    ent = con.execute("SELECT * FROM entries").fetchdf()
    con.execute("DROP TABLE entries")
    ent["ts"] = pd.to_datetime(ent["ts"], utc=True)
    ent["prev_ts"] = pd.to_datetime(ent["prev_ts"], utc=True)
    ent["t30"] = pd.to_datetime(ent["t30"], utc=True)
    ent["t60"] = pd.to_datetime(ent["t60"], utc=True)
    ent["ts_30m"] = pd.to_datetime(ent["ts_30m"], utc=True)
    ent["ts_60m"] = pd.to_datetime(ent["ts_60m"], utc=True)
    ent["ts_close"] = pd.to_datetime(ent["ts_close"], utc=True)

    # numeric cleaning
    for c in ["model_p", "bid", "ask", "mid", "spread", "bid_size", "ask_size",
              "p_micro", "micro_skew", "total_depth", "obi", "volume", "open_interest",
              "minutes_to_tip", "kyle_lambda", "kyle_r2", "depth_drop", "ask_drop",
              "burst_ratio", "hawkes_proxy", "fut_min_ask" if "fut_min_ask" in ent.columns else "future_min_ask",
              "mid_30m", "mid_60m", "mid_close", "ask_close"]:
        if c in ent.columns:
            ent[c] = pd.to_numeric(ent[c], errors="coerce")
    ent["p_model_side"] = ent["model_p"].clip(0.0, 1.0)

    # VWAP proxies for target dollar sizes
    ask = ent["ask"].to_numpy(float)
    ask_size = ent["ask_size"].to_numpy(float)
    for S in SIZES:
        vw = np.empty(len(ent)); ct = np.empty(len(ent)); tf = np.empty(len(ent))
        vw1 = np.empty(len(ent))
        for i in range(len(ent)):
            v, c_, t_, _ = vwap_proxy(ask[i], ask_size[i], S, DEPTH_DECAY)
            vw[i], ct[i], tf[i] = v, c_, t_
            v2, _, _, _ = vwap_proxy(ask[i], ask_size[i], S, DEPTH_DECAY_CONS)
            vw1[i] = v2
        ent[f"vwap_{S}"] = vw
        ent[f"vwap_{S}_cons"] = vw1
        ent[f"contracts_{S}"] = ct
        ent[f"top_fill_frac_{S}"] = tf
    # net-of-fee all-in cost per contract at ask/vwap (taker and maker fee)
    for S in SIZES:
        v = ent[f"vwap_{S}"].to_numpy(float)
        ent[f"vwap_{S}_taker_fee"] = fee_ceil(v, TAKER_RATE)
        ent[f"vwap_{S}_allin"] = v + fee_ceil(v, TAKER_RATE)
        ent[f"vwap_{S}_maker_fee"] = fee_ceil(v, MAKER_RATE)
    ent["ask_taker_fee"] = fee_ceil(ask, TAKER_RATE)
    ent["ask_allin"] = ask + fee_ceil(ask, TAKER_RATE)
    ent["bid_maker_fee"] = fee_ceil(ent["bid"].to_numpy(float), MAKER_RATE)
    ent["L_bid"] = ent["bid"]
    ent["fill_bid"] = (ent["future_min_ask"].to_numpy(float) <= ent["L_bid"].to_numpy(float) + 1e-9).astype(int)

    # markouts in cents vs entry mid and vs passive limit L_bid
    mid = ent["mid"].to_numpy(float)
    ent["markout_30m_mid_c"] = (ent["mid_30m"].to_numpy(float) - mid) * 100.0
    ent["markout_60m_mid_c"] = (ent["mid_60m"].to_numpy(float) - mid) * 100.0
    ent["markout_close_mid_c"] = (ent["mid_close"].to_numpy(float) - mid) * 100.0
    ent["mid_marks"] = ent["mid_close"].notna().astype(int)

    # gates
    ent["model_pos_mid"] = (ent["p_model_side"] > mid).astype(int)
    ent["model_pos_ask_fee"] = (ent["p_model_side"] > ent["ask_allin"]).astype(int)
    ent["micro_edge_c"] = (ent["p_model_side"] - ent["p_micro"]) * 100.0
    ent["g_v1"] = ((ent["micro_edge_c"] > 0) & (ent["micro_skew"] > 0)).astype(int)
    for S in SIZES:
        ent[f"g_v2_{S}"] = (ent["p_model_side"] > ent[f"vwap_{S}_allin"]).astype(int)
    ent["g_v2"] = ent["g_v2_25"]

    # persist settled subset for markout lookups (features only; not huge dump)
    con.execute(f"COPY (SELECT ticker, side, ts, mid, ask, bid, p_micro, micro_skew, future_min_ask, "
                f"kyle_lambda, kyle_r2, depth_pull, burst_flag, slate_et FROM settled) "
                f"TO '{WORK / 'panel_settled.parquet'}' (FORMAT PARQUET)")
    ent.to_parquet(WORK / "panel_entries.parquet", index=False)

    summary = {
        "n_raw_quote_rows": int(n_raw),
        "n_translated_rows_dropped": int(n_translated),
        "n_settled_rows": int(n_settled),
        "settled_et_dates": int(cov[2]),
        "settled_et_min": str(cov[0]),
        "settled_et_max": str(cov[1]),
        "n_entries_selected": int(n_entries0),
        "n_entries_by_regime": ent["regime"].value_counts().to_dict(),
        "n_entries_by_sport_market": {
            f"{k[0]}|{k[1]}": int(v)
            for k, v in ent.groupby(["sport", "market_type"]).size().items()
        },
        "model_p_coverage": float(ent["p_model_side"].notna().mean()),
        "model_pos_mid_share": float(ent["model_pos_mid"].mean()),
        "fill_bid_rate": float(ent["fill_bid"].mean()),
        "kyle_lambda_nonnull": float(ent["kyle_lambda"].notna().mean()),
        "kyle_r2_nonnull": float(ent["kyle_r2"].notna().mean()),
        "depth_pull_rate": float(ent["depth_pull"].mean()),
        "burst_flag_rate": float(ent["burst_flag"].mean()),
        "micro_skew_mean_c": float(np.nanmean(ent["micro_skew"]) * 100.0),
        "micro_skew_p50_c": float(np.nanpercentile(ent["micro_skew"] * 100.0, 50)),
        "vwap25_minus_ask_mean_c": float(np.nanmean(ent["vwap_25"] - ent["ask"]) * 100.0),
        "vwap25_minus_ask_p90_c": float(np.nanpercentile((ent["vwap_25"] - ent["ask"]) * 100.0, 90)),
        "top_fill_frac_25_mean": float(ent["top_fill_frac_25"].mean()),
        "fail_future_missing_entries": int(ent["future_min_ask"].isna().sum()),
        "lambda_window": W,
        "depth_decay_primary": DEPTH_DECAY,
        "depth_decay_conservative": DEPTH_DECAY_CONS,
    }
    def _clean(o):
        if isinstance(o, dict):
            return {str(k): _clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [_clean(v) for v in o]
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating, float)):
            v = float(o)
            return None if (math.isnan(v) or math.isinf(v)) else v
        if isinstance(o, (np.bool_, bool)):
            return bool(o)
        return o
    with open(WORK / "build_summary.json", "w") as fh:
        json.dump(_clean(summary), fh, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
