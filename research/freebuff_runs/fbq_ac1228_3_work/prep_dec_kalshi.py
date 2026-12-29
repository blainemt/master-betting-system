"""FBQ-AC1228-3 light prep for the Dec-2026 real-ask window (F3).
- Latest pre-tip YES/NO asks per ticker for KXNBAPTS (player points ladder), KXNBATOTAL, KXNBASPREAD.
- Settled results (yes/no) + player title + ESPN gid from settled round quote files (read-only).
- Dec box scores (batch18 nba_box_player_games) for actual pts / minutes / dnp (scratch detection).
Only reads derived parquet/jsonl; never touches protected DBs."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs/fbq_ac1228_3_work/inputs"
OUT.mkdir(parents=True, exist_ok=True)

snap = pd.read_parquet(ROOT / "research/runpod_gpu/batch18_build/data/kalshi_pregame_snapshots.parquet")
snap = snap[snap["series"].isin(["KXNBAPTS", "KXNBATOTAL", "KXNBASPREAD"])].copy()
# latest pre-tip snapshot per ticker/side = smallest minutes_to_tip still > 0 (quote just before tip)
snap = snap[snap["minutes_to_tip"] > 0].sort_values("minutes_to_tip")
latest = snap.groupby(["series", "ticker", "side"], as_index=False).first()
latest = latest[["series", "ticker", "side", "ask", "bid", "minutes_to_tip", "snapshot_id", "game_start_utc"]]
latest.to_parquet(OUT / "dec_kalshi_latest_asks.parquet", index=False)

rows = []
for f in ["research/model_continuous/grok_rounds/round_060/quotes_KXNBAPTS.jsonl",
          "research/model_continuous/grok_rounds/round_017/quotes_KXNBAPTS.jsonl"]:
    for line in open(ROOT / f):
        try:
            r = json.loads(line)
        except Exception:
            continue
        rows.append({k: r.get(k) for k in ["ticker", "event", "gid", "tip", "k", "result", "player", "title"]})
res = pd.DataFrame(rows).drop_duplicates("ticker", keep="last")
res.to_parquet(OUT / "kalshi_pts_settled.parquet", index=False)

box = pd.read_parquet(ROOT / "research/runpod_gpu/batch18_build/data/nba_box_player_games.parquet")
box.to_parquet(OUT / "dec_box_players.parquet", index=False)

print(json.dumps({
    "latest_asks_rows": {s: int((latest.series == s).sum()) for s in latest.series.unique()},
    "pts_latest_tickers": int(latest[latest.series == "KXNBAPTS"].ticker.nunique()),
    "settled_tickers": int(len(res)),
    "settled_result_counts": res["result"].value_counts(dropna=False).to_dict(),
    "settled_gid_nonnull": int(res["gid"].notna().sum()),
    "box_dates": [str(box["date"].min()), str(box["date"].max())],
    "box_rows": int(len(box)),
}, default=str, indent=1))
