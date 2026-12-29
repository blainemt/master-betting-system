#!/usr/bin/env python3
"""Round 555 light outcome-free inventory: fresh never-scored settled
quote-time-log ticker-sides on PT dates >= 2026-12-18, after excluding every
ticker covered by forward_tracker log/results, chalk settlements, and prior
round leg/event files. Streaming per-file filter to keep RSS small.
Writes only research/model_continuous/round_555/inventory.json.
"""
import glob, json, os, re, collections
from pathlib import Path
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
Q = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")

cols = ["snapshot_ts_utc","game_date_pt","ticker","sport","market_type","game_id",
        "side","ask","ask_valid","pregame","minutes_to_tip","model_p","model_source"]
part_list = []
n_snaps = 0
for f in sorted(glob.glob(Q)):
    n_snaps += 1
    d = pd.read_parquet(f, columns=cols)
    d = d[d["game_date_pt"].astype(str) >= "2026-12-18"]
    if not len(d):
        continue
    for c in ("ask","model_p","minutes_to_tip"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["side"] = d["side"].astype(str).str.lower()
    d = d[(d["pregame"] == True) & (d["ask_valid"] == True) & (d["minutes_to_tip"] > 0)
          & (d["ask"] > 0) & (d["ask"] < 1) & (d["model_p"] > 0) & (d["model_p"] < 1)
          & (d["side"].isin(["yes","no"]))]
    if len(d):
        d = d.sort_values("snapshot_ts_utc").groupby(["ticker","side"], as_index=False).tail(1)
        part_list.append(d)
v = pd.concat(part_list, ignore_index=True)
part_list = None
v = v.sort_values("snapshot_ts_utc").groupby(["ticker","side"], as_index=False).tail(1)
v["ticker"] = v["ticker"].astype(str)
v["game_date_pt"] = v["game_date_pt"].astype(str)
print("snaps", n_snaps, "valid ticker-sides>=Dec18:", len(v), "YES:", int((v["side"]=="yes").sum()))

scored = {}
ft_log = set(); ft_res = set()
for name, path in [("log","research/forward_tracker/log.jsonl"),("res","research/forward_tracker/results.jsonl")]:
    s=set()
    with open(ROOT / path) as fh:
        for line in fh:
            if '"ticker"' in line:
                try: s.add(str(json.loads(line)["ticker"]))
                except Exception: pass
    scored["ft_"+name]=s
    print(name, len(s))
chalk=set()
above = collections.Counter()
with open(ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl") as fh:
    for line in fh:
        try:
            o=json.loads(line); t=str(o["ticker"])
            chalk.add(t)
            if o.get("status")=="finalized" and o.get("result") in ("yes","no"):
                m=re.search(r"26DEC\d\d",t)
                if m: above[m.group(0)]+=1
        except Exception: pass
scored["chalk"]=chalk
print("chalk", len(chalk), sorted(above.items())[-8:])

leg_files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
leg_files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
for p in leg_files:
    try:
        d = pd.read_csv(p)
    except Exception:
        continue
    s=set()
    for c in ("ticker","ticker_ml","ticker_sp"):
        if c in d.columns:
            s |= set(d[c].dropna().astype(str))
    if s: scored[os.path.relpath(p, ROOT)] = s
union = set().union(*scored.values())
print("leg/event files:", len(leg_files), "union scored tickers:", len(union))

yes = v[v["side"]=="yes"].copy()
yes["scored"] = yes["ticker"].isin(union)
un = yes[~yes["scored"]].copy()
out={}
for date in sorted(yes["game_date_pt"].unique()):
    g = yes[yes["game_date_pt"]==date]
    ug = un[un["game_date_pt"]==date]
    out[date]={
        "valid_yes": int(len(g)),
        "already_scored": int(g["scored"].sum()),
        "unscored_yes": int(len(ug)),
        "unscored_games": int(ug["game_id"].nunique()),
        "by_sport_market": {f"{k[0]}|{k[1]}": int(n) for k,n in
            ug.assign(sp=ug["sport"].astype(str).str.lower()).groupby(["sp","market_type"]).size().items()},
        "unscored_model_sources": {str(k): int(n) for k,n in
            ug["model_source"].fillna("NULL").astype(str).value_counts().head(10).items()},
    }
(ROUND/"inventory.json").write_text(json.dumps(out, indent=2))
for date in sorted(out):
    o=out[date]
    print(date, "valid", o["valid_yes"], "scored", o["already_scored"],
          "unscored", o["unscored_yes"], "games", o["unscored_games"],
          o["by_sport_market"])
