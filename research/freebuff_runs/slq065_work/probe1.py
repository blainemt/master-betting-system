#!/usr/bin/env python3
"""SLQ-065 probe 1: F3 ladder pair availability + raw corridor economics (read-only)."""
from __future__ import annotations
import glob, json, math, time
from pathlib import Path
from zoneinfo import ZoneInfo
import duckdb
import numpy as np
import pandas as pd

T0 = time.time()
ROOT = Path("/workspace/master-betting")
ET = ZoneInfo("America/New_York")
SNAP_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SERIES = ("KXNBA3PT", "KXNHLPTS", "KXNBAAST")
NOV = "2026-11-28"
NOV2 = "2026-11-29"


def fee(p):
    return np.ceil(0.07 * np.asarray(p, float) * (1.0 - np.asarray(p, float)) * 100 - 1e-9) / 100.0


def log(m):
    print(f"[probe1 {time.time()-T0:6.1f}s] {m}", flush=True)


con = duckdb.connect()
q = f"""
WITH cand AS (
  SELECT ticker, series, sport, market_type, game_key, game_id, line, player, team,
         yes_bid, yes_ask, no_bid, no_ask, bid, ask, side, snapshot_id,
         snapshot_ts_utc, game_start_utc, minutes_to_tip,
         CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
  FROM read_parquet('{SNAP_GLOB}', union_by_name=true)
  WHERE pregame AND ask_valid AND game_start_utc IS NOT NULL
    AND minutes_to_tip > 15 AND minutes_to_tip <= 60
    AND series IN {SERIES}
    AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
        NOT IN (DATE '2026-11-28', DATE '2026-11-29')
)
SELECT * FROM cand WHERE side = 'yes'
"""
df = con.execute(q).fetchdf()
con.close()
log(f"candidate rung rows (T-60..T-15): {len(df):,} tickers={df.ticker.nunique():,} "
    f"dates={df.sd.nunique()} games={df.game_key.nunique()} players={df.groupby(['game_key','player']).ngroups}")

df["sd"] = pd.to_datetime(df["sd"]).dt.strftime("%Y-%m-%d")
for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
df["k"] = np.rint(df["line"].to_numpy(float) + 0.5).astype(int)
df["spread"] = df["yes_ask"] - df["yes_bid"]
ok = (df.yes_bid > 0) & (df.yes_ask > 0) & (df.yes_ask < 1) & (df.no_ask > 0) & (df.no_ask < 1) \
     & (df.no_bid > 0) & (df.spread >= -1e-9) & (df.spread <= 0.05 + 1e-9)
df["valid"] = ok
log(f"valid quote rows: {int(df.valid.sum()):,} ({df.valid.mean():.1%})")

# ladder depth per (game_key, player, snapshot_id)
g = df[df.valid].groupby(["game_key", "player", "snapshot_id"], dropna=False)
ladder = g.agg(n_rungs=("k", "nunique"), date=("sd", "first"),
               game=("game_key", "first"), mtt=("minutes_to_tip", "first"),
               snap=("snapshot_id", "first")).reset_index()
log(f"ladders (game,player,snap): {len(ladder):,}; depth dist: "
    f"{ladder.n_rungs.value_counts().sort_index().to_dict()}")

# pick best snapshot per (game_key, player): max rungs, then |mtt-30|, then earliest snap
ladder["dev"] = np.abs(ladder["mtt"] - 30.0)
ladder = ladder.sort_values(["game_key", "player", "n_rungs", "dev", "snap"],
                            ascending=[True, True, False, True, True])
best = ladder.drop_duplicates(["game_key", "player"])
log(f"best ladders: {len(best):,}; depth dist: {best.n_rungs.value_counts().sort_index().to_dict()}")
log(f"ladders with >=2 rungs: {int((best.n_rungs>=2).sum()):,}, >=3: {int((best.n_rungs>=3).sum()):,}")

m = df.merge(best[["game_key", "player", "snapshot_id", "n_rungs"]],
             on=["game_key", "player", "snapshot_id"], how="inner")
m = m[m.valid]
log(f"rows in chosen ladders: {len(m):,}")

# settlement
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
m["yes"] = m["ticker"].map(res)
log(f"settled: {int(m.yes.notna().sum()):,} / {len(m):,} ({m.yes.notna().mean():.1%})")
cov = m.groupby(["sd", "series"]).agg(n=("yes", "size"), settled=("yes", lambda s: int(s.notna().sum()))).reset_index()
cov["rate"] = (cov.settled / cov.n).round(3)
print(cov.pivot_table(index="sd", columns="series", values="rate", aggfunc="first").to_string())

# adjacent pairs
m = m.sort_values(["game_key", "player", "k"])
key_cols = ["game_key", "player", "snapshot_id", "sd"]
lo = m.copy()
hi = m.copy()
hi["k_join"] = hi["k"] - 1
hi = hi.rename(columns={c: c + "_hi" for c in ["k", "ticker", "yes_ask", "no_ask", "yes_bid", "no_bid",
                                               "yes", "line", "minutes_to_tip"]})
pair = lo.merge(hi, left_on=key_cols + ["k"], right_on=key_cols + ["k_join"], how="inner",
                suffixes=("", "_hi"))
log(f"adjacent pairs (same snapshot): {len(pair):,} "
    f"both settled: {int(pair[['yes','yes_hi']].notna().all(axis=1).sum()):,}")

c1 = pair.yes_ask.to_numpy(float)
c2 = pair.no_ask_hi.to_numpy(float)
fees = fee(c1) + fee(c2)
cost = c1 + c2 + fees
mid_k = (pair.yes_bid + pair.yes_ask) / 2
mid_k1 = (pair.yes_bid_hi + pair.yes_ask_hi) / 2
p_mkt = mid_k - mid_k1
pair["cost"] = cost
pair["p_mkt"] = p_mkt
pair["ask_sum"] = c1 + c2
pair["raw_noarb"] = cost < 1.0
pair["noarb_ask_only"] = (c1 + c2) < 1.0
log(f"raw no-arb (ask+ask+fees<1): {int(pair.raw_noarb.sum()):,} ({pair.raw_noarb.mean():.2%})")
log(f"ask-sum<1 (ignoring fees): {int(pair.noarb_ask_only.sum()):,} ({pair.noarb_ask_only.mean():.2%})")
log(f"ask_sum: mean={pair.ask_sum.mean():.4f} p10={pair.ask_sum.quantile(.1):.4f} "
    f"p50={pair.ask_sum.median():.4f} p90={pair.ask_sum.quantile(.9):.4f}")
log(f"cost: mean={cost.mean():.4f} min={cost.min():.4f} p05={np.quantile(cost,.05):.4f}")
log(f"p_mkt implied: mean={p_mkt.mean():.4f} min={p_mkt.min():.4f} max={p_mkt.max():.4f} "
    f"neg={float((p_mkt<0).mean()):.3%} zero={float((p_mkt==0).mean()):.3%}")

# settlement of pairs
sett = pair[pair[["yes", "yes_hi"]].notna().all(axis=1)].copy()
log(f"settled pairs: {len(sett):,}, dates={sett.sd.nunique()}, games={sett.game_key.nunique()}")
log(f"settlement pattern: both={int(pair[['yes','yes_hi']].notna().all(axis=1).sum()):,} "
    f"left_only={int((pair.yes.notna() & pair.yes_hi.isna()).sum()):,} "
    f"right_only={int((pair.yes.isna() & pair.yes_hi.notna()).sum()):,} "
    f"none={int(pair[['yes','yes_hi']].isna().all(axis=1).sum()):,}")
print("settled-pair count by k:", sett.groupby("k").size().to_dict())
print("all-pair count by k:", pair.groupby("k").size().to_dict())
hit = ((sett.yes == 1) & (sett.yes_hi == 0)).to_numpy(float)
payout = 1.0 + hit
roi = payout - sett.cost.to_numpy(float)
log(f"middle hit rate: {hit.mean():.4f}; gross payout mean={payout.mean():.4f}; "
    f"net ROI mean={roi.mean():+.4f} (n={len(sett)})")
log(f"breakeven cost for ROI>0 given hit: payout mean {payout.mean():.4f}")
# by k
tmp = pd.DataFrame(dict(k=sett.k.to_numpy(), hit=hit, roi=roi, cost=sett.cost.to_numpy(),
                        series=sett.series.to_numpy()))
print(tmp.groupby("k").agg(n=("hit","size"), hit=("hit","mean"), cost=("cost","mean"),
                           roi=("roi","mean")).round(4).to_string())
print(tmp.groupby("series").agg(n=("hit","size"), hit=("hit","mean"), cost=("cost","mean"),
                                roi=("roi","mean")).round(4).to_string())
log("done")
