#!/usr/bin/env python3
"""FBQ-1007 prep: build compact per-panel inputs from verified derived files.
Read-only; lightweight (<300MB DuckDB limit, 1 thread)."""
import json, os
import numpy as np
import pandas as pd
import duckdb
from pathlib import Path

BASE = Path("/workspace/master-betting")
INP = BASE / "research/freebuff_runs/fbq1007_work/inputs"
INP.mkdir(parents=True, exist_ok=True)
FS = BASE / "research/gb200_zero_miss/inputs/fs_parlay_legs.parquet"
K85 = BASE / "research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz"
F3P = BASE / "research/freebuff_runs/fbq945_work/f3_dec2026_legs.parquet"
F3G = BASE / "research/freebuff_runs/fbq984_work/inputs/f3_panel.parquet"
H984 = BASE / "research/freebuff_runs/fbq984_work/inputs/hist_nba.parquet"

def fee_exact(p):
    p = np.asarray(p, float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

con = duckdb.connect()
con.execute("PRAGMA memory_limit='300MB'; PRAGMA threads=1")

meta = {}
# base columns
base_cols = ["sport","season","date","gid","player_key","market","side","line",
             "ask","fair","hit","price_source"]
# choose f_* with coverage >=0.2 per sport, non-constant
desc = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{FS}')").df()
all_f = [c for c in desc["column_name"] if c.startswith("f_")]
sports = ["NBA","NFL","NHL","NCAAB"]
for sport in sports:
    cov = con.execute(
        "SELECT " + ", ".join([f"avg(CASE WHEN {c} IS NOT NULL THEN 1.0 ELSE 0 END) AS {c}" for c in all_f]) +
        f" FROM read_parquet('{FS}') WHERE sport='{sport}' AND price_source<>'translated_main_fair'"
    ).df()
    keep_f = [c for c in all_f if float(cov.loc[0, c]) >= 0.20]
    cols = base_cols + keep_f
    q = f"""
    SELECT {', '.join(cols)}
    FROM read_parquet('{FS}')
    WHERE sport='{sport}' AND price_source<>'translated_main_fair'
      AND ask IS NOT NULL AND fair IS NOT NULL AND hit IS NOT NULL
      AND ask>0 AND ask<1 AND fair>0 AND fair<1
      AND ABS(ask-fair)<=0.05
      AND hit IN (0,1)
    """
    df = con.execute(q).fetchdf()
    df = df.rename(columns={"date":"et_date","gid":"game_id","hit":"y"})
    df["et_date"] = df["et_date"].astype(str)
    df["season"] = df["season"].astype(str)
    df["game_id"] = df["game_id"].astype(str)
    df["y"] = df["y"].astype(int)
    df["ask"] = df["ask"].astype(float)
    df["fair"] = df["fair"].astype(float)
    df["p_market"] = df["fair"]
    df["fee"] = fee_exact(df["ask"].to_numpy())
    df["cost"] = df["ask"] + df["fee"]
    df["side"] = df["side"].astype(str)
    if sport == "NBA":
        h = pd.read_parquet(H984, columns=["season","et_date","game_id","player_key","market","line","side","odds_fair_dispersion","odds_fair_move","odds_vig_late_minus_mean","odds_books_all"])
        h = h.drop_duplicates(["season","et_date","game_id","player_key","market","line","side"])
        df = df.merge(h, on=["season","et_date","game_id","player_key","market","line","side"], how="left")
        meta["nba_odds_match_rate"] = float(df["odds_fair_dispersion"].notna().mean())
    # enforce holdout exclusion
    df = df[~df["et_date"].isin(["2026-11-28","2026-11-29"])].reset_index(drop=True)
    outp = INP / f"{sport.lower()}_hist.parquet"
    df.to_parquet(outp, index=False)
    meta[f"{sport.lower()}_hist"] = {
        "rows": int(len(df)), "seasons": sorted(df["season"].unique().tolist()),
        "n_dates": int(df["et_date"].nunique()), "n_games": int(df["game_id"].nunique()),
        "price_source": df["price_source"].dropna().unique().tolist(),
        "avg_ask_minus_fair": float((df["ask"]-df["fair"]).mean()),
        "n_features": len(keep_f), "features": keep_f,
        "holdout_rows_excluded": int(df["et_date"].isin(["2026-11-28","2026-11-29"]).sum()),
    }
    print(sport, len(df), len(keep_f), meta[f"{sport.lower()}_hist"]["price_source"])

# Kalshi 85-95
k = pd.read_csv(K85)
k = k[k["ask"].notna() & k["bid"].notna() & k["outcome_hit"].notna()].copy()
k = k[(k["ask"] > 0.01) & (k["ask"] < 0.99) & (k["bid"] >= 0) & (k["bid"] < 1)]
k = k[(k["ask"] - k["bid"] <= 0.05) & (k["ask"] >= k["bid"])].copy()
k = k[~k["date"].astype(str).isin(["2026-11-28","2026-11-29"])].copy()
k["sport"] = k["sport"].astype(str).str.upper()
k["et_date"] = k["date"].astype(str)
k["game_id"] = k["game"].astype(str)
k["y"] = k["outcome_hit"].astype(int)
k["ask"] = k["ask"].astype(float)
k["bid"] = k["bid"].astype(float)
k["p_market"] = np.clip((k["ask"] + k["bid"]) / 2.0, 0.01, 0.99)
k["fee"] = fee_exact(k["ask"].to_numpy())
k["cost"] = k["ask"] + k["fee"]
k.to_parquet(INP / "kalshi.parquet", index=False)
meta["kalshi"] = {"rows": int(len(k)), "n_dates": int(k["et_date"].nunique()),
                  "date_min": k["et_date"].min(), "date_max": k["et_date"].max(),
                  "sports": k["sport"].value_counts().to_dict(),
                  "holdout_rows_excluded": int(k["date"].astype(str).isin(["2026-11-28","2026-11-29"]).sum())}

# F3 derived full Dec-2026 quote_time_log+results panel
f3a = pd.read_parquet(F3P, columns=["ticker","side","sport","et_date","hit","ask","bid","mid","model_p","spread"])
f3g = pd.read_parquet(F3G)
keepg = ["ticker","side","et_date","sport_u","game_id","market_cat","line","ask","bid","mid","spread","model_p","y",
         "pbp_q4_starter_share_prior","pbp_three_rate_prior","pbp_ast_per_fgm_prior","pbp_fg_pct_prior",
         "pbp_turnover_rate_prior","pbp_games_last7"]
f3 = f3g[keepg].copy()
f3 = f3[f3["y"].isin([0,1]) & f3["ask"].between(0.01,0.99) & f3["model_p"].between(0.001,0.999)
        & (f3["spread"]<=0.05+1e-9)].copy()
f3 = f3[~f3["et_date"].astype(str).isin(["2026-11-28","2026-11-29"])].copy()
f3["sport"] = f3["sport_u"].astype(str).str.upper()
f3["et_date"] = f3["et_date"].astype(str)
f3["y"] = f3["y"].astype(int)
f3["ask"] = f3["ask"].astype(float)
f3["p_market"] = np.clip(f3["mid"].astype(float), 0.01, 0.99)
f3["fee"] = fee_exact(f3["ask"].to_numpy())
f3["cost"] = f3["ask"] + f3["fee"]
f3["game_id"] = f3["game_id"].astype(str)
f3.to_parquet(INP / "f3.parquet", index=False)
meta["f3"] = {"rows": int(len(f3)), "n_dates": int(f3["et_date"].nunique()),
              "date_min": f3["et_date"].min(), "date_max": f3["et_date"].max(),
              "n_tickers": int(f3["ticker"].nunique()),
              "n_ticker_side": int(f3[["ticker","side"]].drop_duplicates().shape[0]),
              "sports": f3["sport"].value_counts().to_dict(),
              "coverage_gate_15dates_23klegs": bool(f3["et_date"].nunique()>=15 and len(f3)>=23000),
              "source": "research/freebuff_runs/fbq945_work/f3_dec2026_legs.parquet + fbq984 f3_panel (full Dec-2026 quote_time_log joined to forward_tracker/results.jsonl, ET slate dates)"}
con.close()
(INP.parent / "prep_meta.json").write_text(json.dumps(meta, indent=1) + "\n")
print(json.dumps({k:{kk:vv for kk,vv in v.items() if kk!='features'} for k,v in meta.items()}, indent=1, default=str))
