import sqlite3, json
import pandas as pd
from collections import Counter

# 1. Check gh029_work/kalshi_settled_with_quotes.parquet
for p in [
    "research/freebuff_runs/gh029_work/kalshi_settled_with_quotes.parquet",
    "research/ncaab/capture/settled_last_pretip.parquet",
]:
    try:
        df = pd.read_parquet(p)
        print(f"=== {p} shape={df.shape} ===")
        print("  cols:", list(df.columns))
        for c in ["league", "sport", "series", "market"]:
            if c in df.columns:
                print(f"  {c}:", df[c].value_counts().head(8).to_dict())
        for c in ["observed_at", "game_date", "start_utc", "slate_date", "date", "fetched_at"]:
            if c in df.columns:
                print(f"  {c}: {df[c].min()} .. {df[c].max()}")
    except Exception as e:
        print(f"ERR {p}: {e}")

# 2. Check master.quotes for Kalshi (fast sample / index check)
con = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
idxs = con.execute("SELECT name, sql FROM sqlite_master WHERE type='index' AND tbl_name='quotes'").fetchall()
print("\n=== master.quotes indexes ===")
for n, s in idxs:
    print(" ", n, ":", s)
# Check distinct books in quotes via a fast query if indexed, else skip full scan
con.close()

# 3. Check real_kalshi_combos.jsonl: count placed legs & settled legs by sport/series
placed_legs = {} # ticker -> leg dict
leg_results = {} # ticker -> hit/miss
series_cnt = Counter()
date_cnt = Counter()
ncaaf_rows = 0
with open("data/real_kalshi_combos.jsonl") as f:
    for line in f:
        if not line.strip(): continue
        d = json.loads(line)
        legs = d.get("legs")
        if isinstance(legs, list):
            for lg in legs:
                if isinstance(lg, dict):
                    tk = lg.get("ticker") or lg.get("market_ticker") or ""
                    if tk:
                        placed_legs[tk] = lg
                        ser = tk.split("-")[0]
                        series_cnt[ser] += 1
                        if "NCAAF" in ser or "CFB" in ser:
                            ncaaf_rows += 1
        # check missed_legs_final or leg_grades
        for k in ("missed_legs_final", "new_missed_legs"):
            ml = d.get(k)
            if isinstance(ml, list):
                for item in ml:
                    if isinstance(item, dict) and item.get("ticker"):
                        leg_results[item["ticker"]] = 0
                    elif isinstance(item, str):
                        leg_results[item] = 0
print(f"\n=== real_kalshi_combos.jsonl unique placed leg tickers: {len(placed_legs)}, missed_noted: {len(leg_results)}, ncaaf_refs: {ncaaf_rows} ===")
print("  top series:", series_cnt.most_common(20))

# 4. Check where NCAAF / MLB / NHL / NFL / NBA model accuracy stats live
import glob
for pat in ["research/**/*ncaaf*.parquet", "research/**/*bowl*.parquet", "research/**/*accuracy*.md", "research/creative/*.md"]:
    matches = sorted(glob.glob(pat, recursive=True))
    if matches:
        print(f"  glob {pat}: {matches[:10]}")
