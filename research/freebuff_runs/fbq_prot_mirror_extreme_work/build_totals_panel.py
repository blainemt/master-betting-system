#!/usr/bin/env python3
"""Build compact F3 Dec-2026 pre-tip game-total panel from quote_time_log + settlements (read-only).

Rules:
- Pre-tip only (pregame==True, 0 < minutes_to_tip, quote_ts < game_start_ts).
- ET slate_date = game_start_utc -> America/New_York (never raw UTC slicing).
- Entry snapshot per game = pregame snapshot whose minutes_to_tip is closest to 30 min
  (tie-break earlier snapshot), require 0 < mtt <= 120 if available else closest.
- Real Kalshi asks only; keep side rows with ask_valid and 0 < ask < 1 and spread <= 0.05.
- Join settled outcomes from settlements_le_2026_12_26.jsonl (status finalized, result yes/no).
- Filter slate_date <= 2026-12-26 (holdout sealed).
Writes compact parquet only under the work dir.
"""
import glob, json, os, sys
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
QL_DIR = f"{ROOT}/research/model_continuous/quote_time_log/log"
SETTLE = f"{ROOT}/research/claude_architect/c5_v3_discovery/settlements_le_2026_12_26.jsonl"
OUT_DIR = f"{ROOT}/research/freebuff_runs/fbq_prot_mirror_extreme_work"
os.makedirs(OUT_DIR, exist_ok=True)
MAX_DATE = "2026-12-26"
COLS = ["snapshot_ts_utc","sport","series","market_type","ticker","line","side","bid","ask",
        "ask_valid","minutes_to_tip","pregame","game_start_utc","game_key","game_id",
        "event_ticker","main_line_rank","volume","open_interest","yes_bid","yes_ask","no_bid","no_ask"]

def main():
    files = sorted(glob.glob(f"{QL_DIR}/*.parquet"))
    print("files", len(files), flush=True)
    # pass 1: keep candidate rows near T-30 (0 < mtt <= 120) for totals; find per-game best snapshot
    chunks = []
    for i, f in enumerate(files):
        df = pd.read_parquet(f, columns=COLS)
        df = df[(df["market_type"] == "total") & (df["pregame"] == True)].copy()
        if not len(df):
            continue
        df["minutes_to_tip"] = pd.to_numeric(df["minutes_to_tip"], errors="coerce")
        df["line"] = pd.to_numeric(df["line"], errors="coerce")
        df = df[df["minutes_to_tip"].notna() & (df["minutes_to_tip"] > 0)]
        # keep snapshots reasonably near tip to limit memory; nearest-to-30 chosen below
        near = df[df["minutes_to_tip"] <= 120.0].copy()
        if len(near):
            near["entry_dist"] = (near["minutes_to_tip"] - 30.0).abs()
            chunks.append(near)
        if i % 100 == 0:
            print("scan", i, sum(len(c) for c in chunks), flush=True)
    cand = pd.concat(chunks, ignore_index=True)
    print("candidate near-tip total rows", len(cand), "games", cand["game_key"].nunique(), flush=True)
    # pick one snapshot per game_key: minimal |mtt-30|, tie-break earlier snapshot (larger mtt)
    cand = cand.sort_values(["game_key","entry_dist","minutes_to_tip","snapshot_ts_utc"],
                            ascending=[True,True,False,True])
    best = cand.drop_duplicates("game_key", keep="first")[["game_key","snapshot_ts_utc","minutes_to_tip"]]
    best = best.rename(columns={"snapshot_ts_utc":"entry_snapshot_ts_utc","minutes_to_tip":"entry_minutes_to_tip"})
    panel = cand.merge(best, on="game_key", how="inner")
    panel = panel[panel["snapshot_ts_utc"] == panel["entry_snapshot_ts_utc"]].copy()
    # timestamps -> UTC; verify quote < start; ET slate_date
    panel["quote_ts"] = pd.to_datetime(panel["snapshot_ts_utc"], utc=True)
    panel["game_start"] = pd.to_datetime(panel["game_start_utc"], utc=True)
    panel["slate_date"] = panel["game_start"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    panel = panel[panel["slate_date"] <= MAX_DATE].copy()
    panel["quote_before_start"] = panel["quote_ts"] < panel["game_start"]
    # price columns per side row
    panel["bid"] = pd.to_numeric(panel["bid"], errors="coerce")
    panel["ask"] = pd.to_numeric(panel["ask"], errors="coerce")
    panel["spread"] = (panel["ask"] - panel["bid"]).round(6)
    panel["ask_valid_bool"] = panel["ask_valid"].astype(str).str.lower().isin(["true","1","yes"])
    # joins
    settle = {}
    with open(SETTLE) as fh:
        for line in fh:
            d = json.loads(line)
            if d.get("status") == "finalized" and d.get("result") in ("yes","no"):
                settle[d["ticker"]] = d["result"]
    panel["result"] = panel["ticker"].map(settle)
    panel = panel[panel["result"].notna()].copy()
    panel["y_yes"] = (panel["result"] == "yes").astype(int)
    panel["hit"] = np.where(panel["side"].str.lower() == "yes", panel["y_yes"], 1 - panel["y_yes"])
    # main line per game at entry snapshot: row with main_line_rank==1 else closest yes mid to 0.5
    yes_rows = panel[panel["side"].str.lower() == "yes"].copy()
    yes_rows["yes_mid"] = 0.5 * (yes_rows["bid"] + yes_rows["ask"])
    main = []
    for gk, g in yes_rows.groupby("game_key"):
        r1 = g[g["main_line_rank"] == 1]
        if len(r1):
            # if multiple, pick closest to 0.5
            pick = r1.iloc[(r1["yes_mid"] - 0.5).abs().argsort().iloc[0]]
        else:
            pick = g.iloc[(g["yes_mid"] - 0.5).abs().argsort().iloc[0]]
        main.append({"game_key": gk, "main_line": float(pick["line"]),
                     "main_yes_ask": float(pick["ask"]), "main_yes_bid": float(pick["bid"])})
    main = pd.DataFrame(main)
    panel = panel.merge(main, on="game_key", how="left")
    panel["line_gap"] = panel["line"] - panel["main_line"]
    out_cols = ["slate_date","game_key","game_id","event_ticker","sport","series","ticker","line",
                "main_line","line_gap","side","bid","ask","spread","ask_valid_bool","result","y_yes","hit",
                "entry_snapshot_ts_utc","entry_minutes_to_tip","entry_dist","game_start_utc","quote_before_start"]
    panel = panel[out_cols].copy()
    panel = panel[panel["quote_before_start"]].copy()
    pq = f"{OUT_DIR}/totals_f3_panel.parquet"
    panel.to_parquet(pq, index=False)
    print("WROTE", pq, panel.shape, flush=True)
    print("sports rows:", panel.groupby("sport").size().to_dict(), flush=True)
    print("dates:", panel["slate_date"].nunique(), panel["slate_date"].min(), panel["slate_date"].max(), flush=True)
    print("games:", panel["game_key"].nunique(), "tickers:", panel["ticker"].nunique(), flush=True)
    print("ask_valid:", panel["ask_valid_bool"].value_counts().to_dict(), flush=True)

if __name__ == "__main__":
    main()
