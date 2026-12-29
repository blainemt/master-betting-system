#!/usr/bin/env python3
"""SLQ-065 probe 3: box-derived integer counts join onto F3 ladders (ET slate dates)."""
from __future__ import annotations
import glob, importlib.util, json, time
from pathlib import Path
from zoneinfo import ZoneInfo
import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
ET = ZoneInfo("America/New_York")
SNAP_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SERIES = ("KXNBA3PT", "KXNHLPTS", "KXNBAAST")


def log(m):
    print(f"[probe3 {time.time()-T0:6.1f}s] {m}", flush=True)


spec = importlib.util.spec_from_file_location(
    "fbq568_mod", str(HERE / "fbq568_ml_discrete_count_hurdle_kelly_low_count_props.py"))
fbq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fbq)
log("imported fbq568 module")

nba = fbq._parse_nba_box()
nhl = fbq._parse_nhl_box()
log(f"nba box rows={len(nba):,} cols sample threes={nba['threes'].notna().sum() if len(nba) else 0} "
    f"assists={nba['assists'].notna().sum() if len(nba) else 0}")
log(f"nhl box rows={len(nhl):,}")

# ladder rungs
con = duckdb.connect()
df = con.execute(f"""
  SELECT ticker, series, game_key, game_id, line, player, team, yes_bid, yes_ask, no_bid, no_ask,
         snapshot_id, minutes_to_tip, game_start_utc,
         CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
  FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
  WHERE pregame AND ask_valid AND game_start_utc IS NOT NULL
    AND minutes_to_tip > 15 AND minutes_to_tip <= 60
    AND series IN {SERIES} AND side='yes'
    AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
        NOT IN (DATE '2026-11-28', DATE '2026-11-29')
""").fetchdf()
con.close()
df["sd"] = pd.to_datetime(df["sd"]).dt.strftime("%Y-%m-%d")
for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
df["k"] = np.rint(df["line"].to_numpy(float) + 0.5).astype(int)
df = df[(df.yes_bid > 0) & (df.yes_ask > 0) & (df.yes_ask < 1) & (df.no_ask > 0) &
        (df.no_ask < 1) & ((df.yes_ask - df.yes_bid) <= 0.05 + 1e-9) &
        ((df.yes_ask - df.yes_bid) >= -1e-9)]

# best ladder snapshot
df["dev"] = np.abs(df.minutes_to_tip - 30.0)
g = df.groupby(["game_key", "player", "snapshot_id"]).agg(n_rungs=("k", "nunique")).reset_index()
g["dev"] = g.snapshot_id.map(df.groupby("snapshot_id")["dev"].mean())
# recompute dev per group properly
dev = df.groupby(["game_key", "player", "snapshot_id"])["dev"].first().reset_index()
g = g.merge(dev, on=["game_key", "player", "snapshot_id"], suffixes=("", "_d"))
g = g.sort_values(["game_key", "player", "n_rungs", "dev", "snapshot_id"],
                  ascending=[True, True, False, True, True])
best = g.drop_duplicates(["game_key", "player"])
m = df.merge(best[["game_key", "player", "snapshot_id"]], on=["game_key", "player", "snapshot_id"])
log(f"rungs in best ladders: {len(m):,}")

# join box
nba["gid_s"] = nba["gid"].astype(str)
m["gid_s"] = m["game_id"].astype(str)
m["name_norm"] = m["player"].map(fbq.norm_name)

nba_sub = nba[["gid_s", "name_norm", "threes", "assists", "dnp"]].dropna(subset=["threes"], how="all")
nhl_sub = nhl[["sd", "team", "name_norm", "last", "first_init", "points"]].copy()
nhl_sub = nhl_sub.rename(columns={"first_init": "fi"})

# NBA 3PM + AST
n3 = m[m.series == "KXNBA3PT"].merge(nba_sub[["gid_s", "name_norm", "threes", "dnp"]],
                                     on=["gid_s", "name_norm"], how="left")
log(f"KXNBA3PT rungs={len(n3):,} joined threes={int(n3.threes.notna().sum()):,} "
    f"({n3.threes.notna().mean():.1%}) dnp={int(n3.dnp.fillna(False).astype(bool).sum()):,}")
na = m[m.series == "KXNBAAST"].merge(nba_sub[["gid_s", "name_norm", "assists", "dnp"]],
                                     on=["gid_s", "name_norm"], how="left")
log(f"KXNBAAST rungs={len(na):,} joined assists={int(na.assists.notna().sum()):,} "
    f"({na.assists.notna().mean():.1%})")

# NHL points
nh = m[m.series == "KXNHLPTS"].copy()
nh["team_l"] = nh["team"].astype(str).str.upper()
nh["last"] = nh["player"].map(lambda s: fbq.norm_name(str(s).split()[-1]) if str(s).split() else "")
nh["fi"] = nh["player"].map(lambda s: fbq.norm_name(str(s).split()[0])[:1] if str(s).split() else "")
nhl_sub["team_l"] = nhl_sub["team"].astype(str).str.upper()
j = nh.merge(nhl_sub[["sd", "team_l", "last", "fi", "points"]],
             left_on=["sd", "team_l", "last", "fi"], right_on=["sd", "team_l", "last", "fi"],
             how="left")
log(f"KXNHLPTS rungs={len(nh):,} strict-joined={int(j.points.notna().sum()):,} "
    f"({j.points.notna().mean():.1%})")
# fallback: last name + sd only
nhl2 = nhl_sub.groupby(["sd", "last"])["points"].max().reset_index()
j2 = nh.merge(nhl2, on=["sd", "last"], how="left", suffixes=("", "_g"))
log(f"KXNHLPTS last-name-only join={int(j2.points.notna().sum()):,} ({j2.points.notna().mean():.1%})")

# agreement with results.jsonl on NBA 3PM
res = {}
with open(RESULTS) as fh:
    for line in fh:
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("result") in ("yes", "no"):
            res[str(o["ticker"])] = 1 if o["result"] == "yes" else 0
n3["yes_res"] = n3["ticker"].map(res)
n3["line"] = pd.to_numeric(n3["line"], errors="coerce")
sub = n3[n3.yes_res.notna() & n3.threes.notna()].copy()
sub["y_box"] = np.where(sub.threes > sub.line, 1.0, np.where(sub.threes < sub.line, 0.0, np.nan))
sub = sub[sub.y_box.notna()]
ag = (sub.y_box == sub.yes_res).mean()
log(f"NBA3PM results-vs-box agreement: n={len(sub):,} agree={ag:.4f} "
    f"disagree={int((sub.y_box != sub.yes_res).sum()):,}")
if (sub.y_box != sub.yes_res).any():
    bad = sub[sub.y_box != sub.yes_res][["ticker", "line", "threes", "yes_res"]].head(8)
    print(bad.to_string())
