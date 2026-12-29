
import glob, json
from pathlib import Path
import pyarrow.parquet as pq
import pandas as pd
import numpy as np

out_dir = Path("/workspace/master-betting/research/claude_architect/c5_v3_discovery")
out_dir.mkdir(parents=True, exist_ok=True)

log_dir = Path("/workspace/master-betting/research/model_continuous/quote_time_log/log")
files = sorted(glob.glob(str(log_dir / "snap_*.parquet")))
want = ["snapshot_id","snapshot_ts_utc","sport","series","market_type","event_ticker","game_key","ticker","game_date_pt","start_source","minutes_to_tip","pregame","side","bid","ask","line","strike_type","player","team"]
df = pd.concat([pq.read_table(f, columns=want).to_pandas() for f in files], ignore_index=True)

# Strict filter: NO game_date_pt >= 2026-12-27 EVER exported!
base = df[(df["pregame"] == True) & (df["minutes_to_tip"] > 0) & (df["game_date_pt"] <= "2026-12-26") & (df["sport"].isin(["NBA","NHL","NCAAB"])) & (~df["series"].str.contains("PROT", na=False))].copy()
base["bid_v"] = pd.to_numeric(base["bid"], errors="coerce")
base["ask_v"] = pd.to_numeric(base["ask"], errors="coerce")

def build_window(d0, target, lo, hi, label):
    w = d0[(d0["minutes_to_tip"] >= lo) & (d0["minutes_to_tip"] <= hi)].copy()
    valid = (w["bid_v"] > 0) & (w["ask_v"] < 1) & (w["bid_v"] <= w["ask_v"]) & w["bid_v"].notna() & w["ask_v"].notna()
    dropped_bad_ba = int((~valid).sum())
    w = w[valid].copy()
    sp_ok = (w["ask_v"] - w["bid_v"]) <= 0.10 + 1e-9
    dropped_wide = int((~sp_ok).sum())
    w = w[sp_ok].copy()
    w["_dist"] = (w["minutes_to_tip"] - target).abs()
    w = w.sort_values(["ticker", "side", "_dist", "snapshot_ts_utc"], ascending=[True, True, True, True]).drop_duplicates(["ticker", "side"], keep="first").drop(columns="_dist")
    w["window"] = label
    assert str(w["game_date_pt"].max()) <= "2026-12-26", "DATE LEAK!"
    return w, {"window": label, "target": target, "lo": lo, "hi": hi, "dropped_bad_ba": dropped_bad_ba, "dropped_wide_spread": dropped_wide, "rows": len(w), "tickers": int(w["ticker"].nunique()), "games": int(w["game_key"].nunique()), "dates": int(w["game_date_pt"].nunique())}

w60, s60 = build_window(base, 60.0, 45.0, 75.0, "T60")
w15, s15 = build_window(base, 15.0, 5.0, 25.0, "T15")
w120, s120 = build_window(base, 120.0, 105.0, 135.0, "T120")

all_w = pd.concat([w60, w15, w120], ignore_index=True)
assert str(all_w["game_date_pt"].max()) <= "2026-12-26"
out_pq = out_dir / "discovery_quotes_le_2026_12_26.parquet"
all_w.to_parquet(out_pq, index=False)

uniq_tickers = sorted(all_w["ticker"].unique().tolist())
(out_dir / "discovery_tickers_le_2026_12_26.json").write_text(json.dumps(uniq_tickers))
(out_dir / "window_filter_stats.json").write_text(json.dumps([s60, s15, s120], indent=2))
print("EXPORT_DONE:", out_pq, "SIZE_MB:", round(out_pq.stat().st_size/1e6, 2))
print("MAX_DATE:", str(all_w["game_date_pt"].max()), "MIN_DATE:", str(all_w["game_date_pt"].min()))
print("UNIQUE_TICKERS_ALL_WINDOWS:", len(uniq_tickers))
print("STATS:", json.dumps([s60, s15, s120]))
