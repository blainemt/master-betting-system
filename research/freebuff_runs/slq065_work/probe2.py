#!/usr/bin/env python3
"""SLQ-065 probe 2: settlement coverage structure for F3 ladders (read-only)."""
from __future__ import annotations
import glob, json, time
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
ROOT = Path("/workspace/master-betting")
SNAP_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SERIES = ("KXNBA3PT", "KXNHLPTS", "KXNBAAST")


def log(m):
    print(f"[probe2 {time.time()-T0:6.1f}s] {m}", flush=True)


con = duckdb.connect()
df = con.execute(f"""
  SELECT ticker, series, game_key, line, player, yes_bid, yes_ask, no_bid, no_ask, side,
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
df["spread"] = df["yes_ask"] - df["yes_bid"]
df = df[(df.yes_bid > 0) & (df.yes_ask > 0) & (df.yes_ask < 1) & (df.no_ask > 0) &
        (df.no_ask < 1) & (df.spread >= -1e-9) & (df.spread <= 0.05 + 1e-9)]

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
df["yes"] = df["ticker"].map(res)

# unique ticker level
u = df.drop_duplicates("ticker")
log(f"unique tickers in window: {len(u):,}; settled: {int(u.yes.notna().sum()):,} "
    f"({u.yes.notna().mean():.1%})")
ct = u.groupby("k").agg(n=("yes", "size"), s=("yes", lambda s: int(s.notna().sum())))
ct["rate"] = (ct.s / ct.n).round(3)
print("settlement rate by rung k:\n", ct.to_string())
print("\nsettlement rate by series:\n",
      u.groupby("series").agg(n=("yes", "size"), s=("yes", lambda s: int(s.notna().sum())),
                              rate=("yes", lambda s: round(float(s.notna().mean()), 3))).to_string())
print("\nsettlement rate by date:\n",
      u.groupby("sd").agg(n=("yes", "size"), s=("yes", lambda x: int(x.notna().sum())),
                          rate=("yes", lambda x: round(float(x.notna().mean()), 3))).to_string())

# is settlement independent of price/line?
u2 = u[u.yes.notna()].copy()
u3 = u[u.yes.isna()].copy()
log(f"settled mean yes_ask={u2.yes_ask.mean():.4f} vs unsettled={u3.yes_ask.mean():.4f}")
log(f"settled mean mtt={u2.minutes_to_tip.mean():.1f} vs unsettled={u3.minutes_to_tip.mean():.1f}")

# how many players have partial settlement (some rungs settled, some not)
g = df.groupby(["game_key", "player"])
part = g["yes"].agg(n="size", s=lambda s: int(s.notna().sum()))
log(f"player-ladders: {len(part):,}; fully settled={int((part.s==part.n).sum()):,}; "
    f"partially={int(((part.s>0)&(part.s<part.n)).sum()):,}; none={int((part.s==0).sum()):,}")

# reconstruct count where >=2 rungs settled: check consistency (monotone)
uu = u[u.yes.notna()].sort_values(["game_key", "player", "k"])
log(f"settled rungs per player-ladder dist: "
    f"{uu.groupby(['game_key','player']).size().value_counts().sort_index().to_dict()}")
# monotonicity: yes(k) should be >= yes(k+1)
uu["next_yes"] = uu.groupby(["game_key", "player"])["yes"].shift(-1)
uu["next_k"] = uu.groupby(["game_key", "player"])["k"].shift(-1)
adj = uu[(uu.next_k == uu.k + 1) & uu.next_yes.notna()]
viol = (adj.yes < adj.next_yes).sum()
log(f"adjacent settled rung pairs: {len(adj):,}; monotonicity violations (yes_k < yes_k1): {viol}")
