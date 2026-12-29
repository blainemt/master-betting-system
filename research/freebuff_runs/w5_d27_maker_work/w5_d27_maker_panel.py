#!/usr/bin/env python3
"""W5-D27 builder: compact real-Kalshi F3 resting-order panel (Dec 3-26, 2026).

Reads real Kalshi snapshots from research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet
and outcomes from research/claude_architect/c5_v3_discovery/settlements_le_2026_12_26.jsonl.
Applies series-specific fee types verified from the public Kalshi series endpoint.
Hard cutoff: slate_date (America/New_York) <= 2026-12-26. No synthetic asks.
Local lightweight: DuckDB threads=1, memory_limit ~512MB.
"""
import json
from pathlib import Path
import duckdb
import pandas as pd

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/w5_d27_maker_work"
KPS = ROOT / "research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet"
SETT = ROOT / "research/claude_architect/c5_v3_discovery/settlements_le_2026_12_26.jsonl"
FEES = WORK / "w5_d27_maker_fee_series.json"
OUT = WORK / "w5_d27_maker_f3_panel.parquet"


def fee_rate(fee_type):
    if fee_type == "quadratic":
        return 0.0
    if fee_type == "quadratic_with_maker_fees":
        return 0.0175
    if fee_type == "quadratic_with_combo_maker_fees":
        return 0.035
    return 0.0175


def main():
    fees = json.loads(FEES.read_text())
    rate_map = {s: fee_rate(v.get("fee_type")) for s, v in fees.items() if v.get("exists")}
    ftype_map = {s: v.get("fee_type") for s, v in fees.items() if v.get("exists")}

    # outcomes: yes/no only
    rows = []
    with open(SETT) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("ticker") and r.get("result") in ("yes", "no"):
                rows.append((r["ticker"], r["result"]))
    res = pd.DataFrame(rows, columns=["ticker", "result"]).drop_duplicates("ticker")
    print("settlements yes/no:", len(res), flush=True)

    con = duckdb.connect()
    con.execute("SET threads=1")
    con.execute("SET memory_limit='600MB'")
    con.register("res", res)

    con.execute(f"""
        CREATE TABLE base AS
        SELECT snapshot_id, sport, series, ticker, game_start_utc,
               CAST(game_start_utc AS TIMESTAMPTZ) AS gst,
               minutes_to_tip,
               side, bid, ask,
               (bid + ask) / 2.0 AS mid,
               (ask - bid) AS spread,
               LEAD(mid) OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip DESC, snapshot_id DESC) AS mid_next,
               LEAD(minutes_to_tip) OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip DESC, snapshot_id DESC) AS mt_next,
               MIN(ask) OVER (
                   PARTITION BY ticker, side
                   ORDER BY minutes_to_tip DESC, snapshot_id DESC
                   ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING
               ) AS future_min_ask,
               COUNT(*) OVER (
                   PARTITION BY ticker, side
                   ORDER BY minutes_to_tip DESC, snapshot_id DESC
                   ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING
               ) AS n_future
        FROM read_parquet('{KPS}')
        WHERE pregame = TRUE
          AND bid > 0 AND ask > 0 AND ask > bid AND ask < 1
          AND minutes_to_tip > 0
    """)
    print("base rows:", con.execute("SELECT count(*) FROM base").fetchone()[0], flush=True)

    # closing mid per ticker-side: last two-sided snapshot before tip
    con.execute("""
        CREATE TABLE close_mid AS
        SELECT ticker, side, mid AS mid_close, minutes_to_tip AS mt_close, snapshot_id AS snap_close
        FROM (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_id ASC) AS rn
            FROM base
        ) WHERE rn = 1
    """)

    # entry snapshots per horizon
    con.execute("""
        CREATE TABLE entries AS
        SELECT * EXCLUDE (rn) FROM (
            SELECT b.*, c.mid_close, c.mt_close,
                   CASE
                     WHEN minutes_to_tip > 0 AND minutes_to_tip <= 22.5 THEN 15
                     WHEN minutes_to_tip > 22.5 AND minutes_to_tip <= 45 THEN 30
                     WHEN minutes_to_tip > 45 AND minutes_to_tip <= 75 THEN 60
                     WHEN minutes_to_tip > 105 AND minutes_to_tip <= 135 THEN 120
                   END AS horizon,
                   ROW_NUMBER() OVER (
                     PARTITION BY ticker, side,
                       CASE
                         WHEN minutes_to_tip > 0 AND minutes_to_tip <= 22.5 THEN 15
                         WHEN minutes_to_tip > 22.5 AND minutes_to_tip <= 45 THEN 30
                         WHEN minutes_to_tip > 45 AND minutes_to_tip <= 75 THEN 60
                         WHEN minutes_to_tip > 105 AND minutes_to_tip <= 135 THEN 120
                       END
                     ORDER BY ABS(minutes_to_tip - (CASE
                         WHEN minutes_to_tip > 0 AND minutes_to_tip <= 22.5 THEN 15
                         WHEN minutes_to_tip > 22.5 AND minutes_to_tip <= 45 THEN 30
                         WHEN minutes_to_tip > 45 AND minutes_to_tip <= 75 THEN 60
                         WHEN minutes_to_tip > 105 AND minutes_to_tip <= 135 THEN 120
                       END)), snapshot_id
                   ) AS rn
            FROM base b JOIN close_mid c USING (ticker, side)
            WHERE b.future_min_ask IS NOT NULL AND b.n_future >= 1
        ) WHERE rn = 1 AND horizon IS NOT NULL
    """)
    print("entry rows (all asks):", con.execute("SELECT count(*) FROM entries").fetchone()[0], flush=True)

    # restrict to 85-95c entry ask band and join settlements
    df = con.execute("""
        SELECT e.*, r.result,
               CASE WHEN r.result = e.side THEN 1 ELSE 0 END AS hit
        FROM entries e JOIN res r USING (ticker)
        WHERE e.ask >= 0.85 AND e.ask < 0.95
    """).fetchdf()
    con.close()
    print("panel rows (85-95c settled):", len(df), "dates:", df["gst"].nunique(), flush=True)

    # ET slate date
    gst = pd.to_datetime(df["gst"], utc=True)
    df["slate_date"] = gst.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["slate_date"] = df["slate_date"].astype(str)
    # hard cutoff
    df = df[df["slate_date"] <= "2026-12-26"].copy()
    # event/game key: ticker prefix before last hyphen = event ticker (e.g. KXNBA3PT-26DEC03CLECHI)
    df["gid"] = df["ticker"].str.rsplit("-", n=1).str[0]
    df["band"] = pd.cut(df["ask"], bins=[0.85, 0.90, 0.95], right=False, labels=["85-90", "90-95"]).astype(str)
    # entry styles and fees
    df["L_bid"] = df["bid"].round(4)
    df["L_1c"] = (df["bid"] + 0.01).clip(upper=df["ask"] - 0.01).round(4)
    df["fee_type"] = df["series"].map(ftype_map).fillna("quadratic_with_maker_fees")
    df["maker_rate"] = df["series"].map(rate_map).fillna(0.0175)
    df["fill_bid"] = (df["future_min_ask"] <= df["L_bid"] + 1e-9).astype(int)
    df["fill_1c"] = (df["future_min_ask"] <= df["L_1c"] + 1e-9).astype(int)
    # exact order-level fee per contract for a 10-contract order, per series rate
    import math
    def order_fee_per_contract(price, rate, contracts=10.0):
        p = price.clip(0.0, 1.0).to_numpy()
        r = 0.0 if rate <= 0 else rate
        if r == 0.0:
            return pd.Series(0.0, index=price.index)
        # numpy vectorized ceil
        import numpy as np
        raw = r * contracts * p * (1.0 - p)
        cents = np.ceil(np.round(raw * 100.0, 6) - 1e-9)
        return pd.Series(cents / 100.0 / contracts, index=price.index)

    df["fee_maker_bid"] = 0.0
    for se in df["series"].unique():
        m = df["series"] == se
        rate = float(df.loc[m, "maker_rate"].iloc[0])
        df.loc[m, "fee_maker_bid"] = order_fee_per_contract(df.loc[m, "L_bid"], rate)
        df.loc[m, "fee_maker_1c"] = order_fee_per_contract(df.loc[m, "L_1c"], rate)
        df.loc[m, "fee_taker"] = order_fee_per_contract(df.loc[m, "ask"], 0.07)
    df["mid_entry"] = df["mid"]
    df["markout_next_c"] = 100.0 * (df["mid_next"] - df["mid_entry"])
    df["markout_close_c"] = 100.0 * (df["mid_close"] - df["mid_entry"])
    df["close_minus_L_bid_c"] = 100.0 * (df["mid_close"] - df["L_bid"])
    df["close_minus_L_1c_c"] = 100.0 * (df["mid_close"] - df["L_1c"])
    df["hit_pnl_bid"] = df["hit"] - df["L_bid"] - df["fee_maker_bid"]
    df["hit_pnl_1c"] = df["hit"] - df["L_1c"] - df["fee_maker_1c"]
    df["hit_pnl_taker"] = df["hit"] - df["ask"] - df["fee_taker"]
    df.to_parquet(OUT, index=False)
    print("wrote", OUT, len(df), flush=True)
    print(df.groupby(["horizon", "band"]).size().unstack(fill_value=0), flush=True)
    print(df.groupby(["sport", "series"]).size(), flush=True)


if __name__ == "__main__":
    main()
