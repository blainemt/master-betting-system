#!/usr/bin/env python3
"""FBQ-285 step 1: build causal time-to-tip snapshot windows from odds_hist.db.

Read-only URI mode=ro. Writes compact derived panel under research/freebuff_runs/fbq285_work/.
"""
import os
import time
import sqlite3

import numpy as np
import pandas as pd

T0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "fbq285_work")
os.makedirs(WORK, exist_ok=True)
DB = "/workspace/master-betting/data/odds_hist.db"
BAD_MD = {"11-28", "11-29"}
SHARP = {"betonlineag", "bovada"}
RETAIL = {"draftkings", "fanduel", "betmgm"}


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def am_to_prob(x):
    x = pd.to_numeric(x, errors="coerce").to_numpy(float)
    return np.where(x > 0, 100.0 / (x + 100.0), -x / (-x + 100.0))


log("loading odds_hist prop_lines read-only")
con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
try:
    pl = pd.read_sql_query(
        "SELECT sport, event_id, commence_time, snapshot_ts, book, market, player, "
        "line, over_price, under_price FROM prop_lines "
        "WHERE sport IN ('basketball_nba','icehockey_nhl','americanfootball_nfl')", con)
finally:
    con.close()
log("raw rows", len(pl))

pl["po"] = am_to_prob(pl["over_price"])
pl["pu"] = am_to_prob(pl["under_price"])
ok = (np.isfinite(pl["po"]) & np.isfinite(pl["pu"]) & (pl["po"] > 0) & (pl["pu"] > 0))
pl = pl[ok].copy()
pl["nv"] = pl["po"] / (pl["po"] + pl["pu"])
pl["ct"] = pd.to_datetime(pl["commence_time"], utc=True)
pl["st"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
pl["h"] = (pl["ct"] - pl["st"]).dt.total_seconds() / 3600.0
pl = pl[pl["h"] > 0].copy()
dt = pl["ct"].dt.tz_convert("America/New_York")
pl["date_et"] = dt.dt.strftime("%Y-%m-%d")
pl = pl[~pl["date_et"].str[5:].isin(BAD_MD)].copy()
dt = pl["ct"].dt.tz_convert("America/New_York")
pl["season"] = np.where(
    dt.dt.month >= 9,
    dt.dt.year.astype(str) + "-" + (dt.dt.year + 1).astype(str).str[-2:],
    (dt.dt.year - 1).astype(str) + "-" + dt.dt.year.astype(str).str[-2:])
pl["win"] = np.where(pl["h"] > 12, ">12h",
            np.where(pl["h"] >= 4, "4-12h",
            np.where(pl["h"] >= 1, "1-4h", "<1h")))
pl["player_l"] = pl["player"].astype(str).str.lower().str.strip()
pl["line_r"] = pl["line"].astype(float).round(3)
pl["sport_s"] = pl["sport"].map({"basketball_nba": "NBA",
                                 "icehockey_nhl": "NHL",
                                 "americanfootball_nfl": "NFL"})
pl["is_sharp"] = pl["book"].isin(SHARP).astype(float)
pl["is_retail"] = pl["book"].isin(RETAIL).astype(float)
pl["sh_nv"] = pl["nv"] * pl["is_sharp"]
pl["rt_nv"] = pl["nv"] * pl["is_retail"]
log("valid rows", len(pl), "by season", pl["season"].value_counts().sort_index().to_dict())

SNAPKEY = ["sport_s", "event_id", "market", "player_l", "line_r", "snapshot_ts"]
g = pl.groupby(SNAPKEY, as_index=False).agg(
    nv=("nv", "mean"),
    nv_std=("nv", lambda x: float(np.std(x, ddof=1)) if len(x) > 1 else 0.0),
    nv_min=("nv", "min"),
    nv_max=("nv", "max"),
    n_books=("book", "nunique"),
    sh_n=("is_sharp", "sum"),
    sh_sum=("sh_nv", "sum"),
    rt_n=("is_retail", "sum"),
    rt_sum=("rt_nv", "sum"),
    h=("h", "first"),
    st=("st", "first"),
    ct=("ct", "first"),
    date_et=("date_et", "first"),
    season=("season", "first"),
    win=("win", "first"),
)
g["sharp_nv"] = np.where(g["sh_n"] > 0, g["sh_sum"] / g["sh_n"], np.nan)
g["retail_nv"] = np.where(g["rt_n"] > 0, g["rt_sum"] / g["rt_n"], np.nan)
g["sharp_soft_gap_c"] = (g["sharp_nv"] - g["retail_nv"]) * 100.0
g["dispersion_c"] = g["nv_std"] * 100.0
g["spread_c"] = (g["nv_max"] - g["nv_min"]) * 100.0
log("snapshot consensus keys", len(g))

# causal entry quote per (key, window): snapshot closest to tip inside window
g = g.sort_values("h", ascending=True).drop_duplicates(
    ["sport_s", "event_id", "market", "player_l", "line_r", "win"], keep="first")
# final <1h consensus per key (closing line) for CLV
final = g[g["win"] == "<1h"].copy()
final = final.rename(columns={"nv": "p_final_over", "h": "h_final"})
final = final[["sport_s", "event_id", "market", "player_l", "line_r",
               "p_final_over", "h_final"]]

# stack over/under sides with side-specific quote and final
parts = []
for side in ["YES", "NO"]:
    x = g.copy()
    x["side"] = side
    x["p_entry"] = x["nv"] if side == "YES" else 1.0 - x["nv"]
    parts.append(x)
ws = pd.concat(parts, ignore_index=True)
ws = ws.merge(final, on=["sport_s", "event_id", "market", "player_l", "line_r"], how="left")
ws["p_final"] = np.where(ws["side"] == "YES", ws["p_final_over"], 1.0 - ws["p_final_over"])
ws["clv_c"] = (ws["p_final"] - ws["p_entry"]) * 100.0
ws = ws.rename(columns={"sport_s": "sport"})
ws.to_parquet(os.path.join(WORK, "window_panel.parquet"), index=False)
log("wrote window_panel rows", len(ws))
log("window counts", ws["win"].value_counts().to_dict())
print(pd.crosstab(ws["season"], ws["win"]))
print("keys with final snapshot per season/window:")
print(ws.assign(has_final=ws["p_final"].notna()).groupby(["season", "win"])["has_final"].agg(["size", "mean"]))
