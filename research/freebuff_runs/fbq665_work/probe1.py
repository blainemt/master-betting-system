#!/usr/bin/env python3
"""FBQ-665 probe: ladder panel, sweeps, adjacent-rung staleness counts."""
import glob, json, time
import numpy as np, pandas as pd, duckdb

T0 = time.time()
ROOT = "/workspace/master-betting"
QL = f"{ROOT}/research/model_continuous/quote_time_log/log"
files = sorted(glob.glob(f"{QL}/*.parquet"))
farr = "['" + "','".join(files) + "']"
print("files", len(files), flush=True)

GAME = ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNBATOTAL", "KXNBASPREAD",
        "KXNHLTOTAL", "KXNHLSPREAD"]
PROP = ["KXNBA3PT", "KXNBAAST", "KXNBAPTS", "KXNBAREB", "KXNHLPTS"]
SER = GAME + PROP
ph = ",".join("'" + s + "'" for s in SER)

con = duckdb.connect()
q = f"""
SELECT ticker, series, max(sport) sport, max(line) line, max(game_key) game_key,
       max(snapshot_id) snapshot_id, max(snapshot_ts_utc) snapshot_ts,
       max(minutes_to_tip) mtt, max(player) player, max(event_ticker) event_ticker,
       max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na,
       max(volume) volume, max(model_p) model_p,
       max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) sd
FROM read_parquet({farr}, union_by_name=True)
WHERE series IN ({ph}) AND pregame AND ask_valid
  AND minutes_to_tip BETWEEN 2 AND 2400
GROUP BY ticker, series, snapshot_id
"""
df = con.execute(q).df()
con.close()
print("raw rows", len(df), "t", round(time.time()-T0, 1), flush=True)

for c in ["line", "yb", "ya", "nb", "na", "mtt", "volume", "model_p"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
df = df[(df["ya"] >= df["yb"]) & (df["na"] >= df["nb"])
        & ((df["ya"] - df["yb"]) <= 0.05 + 1e-9) & ((df["na"] - df["nb"]) <= 0.05 + 1e-9)
        & (df["ya"] > 0) & (df["ya"] < 1) & (df["na"] > 0) & (df["na"] < 1)
        & df["line"].notna()].copy()
df["sd"] = df["sd"].astype(str)
df = df[~df["sd"].str[5:10].isin(["11-28", "11-29"])].copy()
df["q"] = (df["yb"] + df["ya"]) / 2.0
team_code = df["ticker"].str.extract(r"-([A-Za-z]+)\d*$")[0].fillna("")
pref = df["ticker"].str.rsplit("-", n=1).str[0]
lk = np.where(df["series"].str.endswith("SPREAD"), df["event_ticker"].astype(str) + "|" + team_code,
              np.where(df["series"].str.endswith("TOTAL"), df["event_ticker"].astype(str), pref))
df["ladder_key"] = lk
df["ladder_id"] = df["snapshot_id"].astype(str) + "|" + df["series"].astype(str) + "|" + lk
dt = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
df["snap_epoch"] = (dt - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
df = df[df["snap_epoch"].notna()].copy()
df = df.sort_values(["ladder_id", "line", "ticker"]).drop_duplicates(["ladder_id", "line"], keep="first")

# ladder sizes
ls = df.groupby("ladder_id")["line"].nunique()
print("ladders", len(ls), "rungs dist:", ls.value_counts().sort_index().head(15).to_dict(), flush=True)
print("ladders>=3 rungs", int((ls >= 3).sum()), ">=4", int((ls >= 4).sum()), flush=True)

# per ticker snapshot series -> sweeps
df = df.sort_values(["ticker", "snap_epoch"], kind="mergesort").reset_index(drop=True)
g = df.groupby("ticker", sort=False)
df["prev_q"] = g["q"].shift(1)
df["prev_ts"] = g["snap_epoch"].shift(1)
df["dt_min"] = (df["snap_epoch"] - df["prev_ts"]) / 60.0
df["dq"] = df["q"] - df["prev_q"]
df["sweep"] = (df["dq"].abs() >= 0.03) & df["dt_min"].notna()
print("rows", len(df), "sweeps", int(df["sweep"].sum()),
      "dt_min median", round(float(df["dt_min"].median()), 1),
      "p25/p75", round(float(df["dt_min"].quantile(.25)), 1), round(float(df["dt_min"].quantile(.75)), 1), flush=True)

# ladder rank by line within ladder snapshot
df = df.sort_values(["ladder_id", "line"], kind="mergesort").reset_index(drop=True)
df["rung"] = df.groupby("ladder_id").cumcount()
df["n_rungs"] = df.groupby("ladder_id")["line"].transform("size")

# ladder_id contains snapshot; need prev-snapshot ladder to get pre-shock ladder
# build: for each ladder_id, rungs; for each swept row, find previous snapshot's ladder
df["ladder_key2"] = df["series"].astype(str) + "|" + df["ladder_key"].astype(str)
df["prev_ladder_id"] = df.groupby("ticker")["ladder_id"].shift(1)

# count swept rows where ladder has >=3 rungs in the CURRENT snapshot
cur3 = df["n_rungs"] >= 3
sw = df[df["sweep"] & cur3]
print("sweeps in >=3-rung ladders", len(sw), "distinct ladder_ids", sw["ladder_id"].nunique(), flush=True)

# distinct ladders with >=3 rungs across snapshots
l3 = set(df.loc[df["n_rungs"] >= 3, "ladder_id"])
print("total >=3 ladder-snapshots", len(l3), flush=True)

# how many (swept rung, adjacent rung) candidate pairs: adjacent = |rung - swept_rung| <= 2
sw2 = sw[sw["n_rungs"] >= 3]
print("swept rows w/ n>=3:", len(sw2), "n>=4:", int((sw2['n_rungs']>=4).sum()), flush=True)
print("by series sweep counts:", df[df['sweep']]['series'].value_counts().to_dict(), flush=True)
print("by series rows:", df['series'].value_counts().to_dict(), flush=True)
keep = ["ticker", "series", "sport", "line", "game_key", "snapshot_id", "snap_epoch",
        "mtt", "player", "event_ticker", "yb", "ya", "nb", "na", "q", "volume",
        "model_p", "sd", "ladder_key", "ladder_id", "ladder_key2", "rung", "n_rungs",
        "prev_q", "dt_min", "dq", "sweep"]
lean = df[keep].copy()
for c in ["yb", "ya", "nb", "na", "q", "prev_q", "dq", "line", "mtt", "volume", "model_p"]:
    lean[c] = lean[c].astype("float32")
lean["snap_epoch"] = lean["snap_epoch"].astype("int64")
lean.to_parquet("/workspace/master-betting/research/freebuff_runs/fbq665_work/panel.parquet",
                compression="zstd", index=False)
import os
print("lean size MB", round(os.path.getsize("/workspace/master-betting/research/freebuff_runs/fbq665_work/panel.parquet")/1e6, 1),
      round(time.time()-T0,1))
