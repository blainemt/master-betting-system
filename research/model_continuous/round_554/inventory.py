#!/usr/bin/env python3
"""Round 554 light inventory (outcome-free): find fresh never-scored settled
quote-time-log ticker-sides on PT dates >= 2026-12-18, after excluding every
ticker covered by forward_tracker log/results, chalk settlements, and prior
round leg/event files. Also check ESPN finals availability per date.
Writes only research/model_continuous/round_554/inventory.json.
"""
import glob, json, os, re, collections
from pathlib import Path
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
Q = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")

cols = ["snapshot_ts_utc","game_date_pt","ticker","sport","market_type","game_id",
        "side","ask","ask_valid","pregame","minutes_to_tip","model_p","model_source"]
parts = []
for f in sorted(glob.glob(Q)):
    d = pd.read_parquet(f, columns=cols)
    d = d[d["game_date_pt"].astype(str) >= "2026-12-18"]
    if len(d):
        parts.append(d)
q = pd.concat(parts, ignore_index=True)
for c in ("ask","model_p","minutes_to_tip"):
    q[c] = pd.to_numeric(q[c], errors="coerce")
q["side"] = q["side"].astype(str).str.lower()
v = q[(q["pregame"] == True) & (q["ask_valid"] == True) & (q["minutes_to_tip"] > 0)
      & (q["ask"] > 0) & (q["ask"] < 1) & (q["model_p"] > 0) & (q["model_p"] < 1)
      & (q["side"].isin(["yes","no"]))].copy()
v = v.sort_values("snapshot_ts_utc").groupby(["ticker","side"], as_index=False).tail(1)
v["ticker"] = v["ticker"].astype(str)
v["game_date_pt"] = v["game_date_pt"].astype(str)
print("valid ticker-sides>=Dec18:", len(v), "YES:", (v["side"]=="yes").sum())

# scored sets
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
chalk=set()
with open(ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl") as fh:
    for line in fh:
        try: chalk.add(str(json.loads(line)["ticker"]))
        except Exception: pass
scored["chalk"]=chalk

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
print("union scored tickers:", len(union))

# grading availability by sport
grad_dir = ROOT / "data/raw/grading"
grad_ids = collections.defaultdict(set)
for gf in glob.glob(str(grad_dir / "espn_*_*.json")):
    m = re.search(r"espn_([a-z]+)_(\w+)\.json$", gf)
    if m: grad_ids[m.group(1)].add(m.group(2))

yes = v[v["side"]=="yes"].copy()
yes["scored"] = yes["ticker"].isin(union)
un = yes[~yes["scored"]].copy()
out={}
for date in sorted(yes["game_date_pt"].unique()):
    g = yes[yes["game_date_pt"]==date]
    ug = un[un["game_date_pt"]==date]
    avail={}
    for sp in sorted(set(ug["sport"].astype(str).str.lower())):
        ids=set(ug[ug["sport"].astype(str).str.lower()==sp]["game_id"].dropna().astype(str))
        avail[sp]=[len(ids), len(ids & grad_ids.get(sp,set()))]
    out[date]={
        "valid_yes": int(len(g)),
        "already_scored": int(g["scored"].sum()),
        "unscored_yes": int(len(ug)),
        "unscored_games": int(ug["game_id"].nunique()),
        "by_sport_market": {f"{k[0]}|{k[1]}": int(n) for k,n in
            ug.assign(sp=ug["sport"].astype(str).str.lower()).groupby(["sp","market_type"]).size().items()},
        "espn_finals": avail,
        "unscored_model_sources": {str(k): int(n) for k,n in
            ug["model_source"].fillna("NULL").astype(str).value_counts().head(8).items()},
    }
(ROUND/"inventory.json").write_text(json.dumps(out, indent=2))
for date in sorted(out):
    o=out[date]
    print(date, "valid", o["valid_yes"], "scored", o["already_scored"],
          "unscored", o["unscored_yes"], "games", o["unscored_games"],
          "espn", o["espn_finals"], o["by_sport_market"])
