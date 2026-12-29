#!/usr/bin/env python3
"""Round 553 light inventory (outcome-free): count valid pre-tip quote-time-log
YES tickers per PT date, overlap with tickers already scored by prior rounds'
leg files / forward-tracker results, and check ESPN grading final availability.
Writes only research/model_continuous/round_553/inventory.json.
"""
import glob, json, os, collections
from pathlib import Path
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
Q = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")

scored = {}
def add_tickers(name, path, cols=("ticker",)):
    p = ROOT / path
    if not p.exists():
        scored[name] = set(); return
    try:
        d = pd.read_csv(p)
        s = set()
        for c in cols:
            if c in d.columns:
                s |= set(d[c].dropna().astype(str))
        scored[name] = s
    except Exception as e:
        scored[name] = set(); print("ERR", name, e)

add_tickers("r534A", "research/model_continuous/round_534/events_testA.csv")
add_tickers("r534B", "research/model_continuous/round_534/legs_testB.csv")
add_tickers("r539", "research/model_continuous/round_539/legs.csv")
add_tickers("r540", "research/model_continuous/round_540/legs_dec24.csv")
add_tickers("r544", "research/model_continuous/round_544/legs_residual.csv")
add_tickers("r545", "research/model_continuous/round_545/legs_onepoint.csv", ("ticker_ml","ticker_sp","ticker"))
add_tickers("r549", "research/model_continuous/round_549/legs_dec26.csv")
add_tickers("r550", "research/model_continuous/round_550/legs_dec26_qtl_residual.csv")
add_tickers("r551", "research/model_continuous/round_551/legs_dec25_qtl_espn_residual.csv")
ft = set()
with open(ROOT / "research/forward_tracker/results.jsonl") as fh:
    for line in fh:
        if '"ticker"' in line:
            try: ft.add(str(json.loads(line)["ticker"]))
            except Exception: pass
scored["forward_results"] = ft
union = set().union(*scored.values())
print({k: len(v) for k, v in scored.items()}, "union", len(union))

cols = ["snapshot_ts_utc","game_date_pt","ticker","sport","market_type","game_id",
        "side","ask","ask_valid","pregame","minutes_to_tip","model_p","model_source"]
parts = []
for f in sorted(glob.glob(Q)):
    d = pd.read_parquet(f, columns=cols)
    if len(d):
        parts.append(d)
q = pd.concat(parts, ignore_index=True)
print("total rows", len(q), "dates", q["game_date_pt"].astype(str).nunique())

for c in ("ask","model_p","minutes_to_tip"):
    q[c] = pd.to_numeric(q[c], errors="coerce")
q["side"] = q["side"].astype(str).str.lower()
v = q[(q["pregame"] == True) & (q["ask_valid"] == True) & (q["minutes_to_tip"] > 0)
      & (q["ask"] > 0) & (q["ask"] < 1) & (q["model_p"] > 0) & (q["model_p"] < 1)
      & (q["side"].isin(["yes","no"]))].copy()
v = v.sort_values("snapshot_ts_utc").groupby(["ticker","side"], as_index=False).tail(1)
v["ticker"] = v["ticker"].astype(str)
v["game_date_pt"] = v["game_date_pt"].astype(str)

# grading availability
import re
grad_dates = collections.defaultdict(set)
grad_dir = ROOT / "data/raw/grading"
gfiles = glob.glob(str(grad_dir / "espn_*_*.json"))
for gf in gfiles:
    m = re.search(r"espn_([a-z]+)_(\w+)\.json$", gf)
    if m:
        grad_dates[m.group(1)].add(m.group(2))

out = {}
for date, g in v[v["side"] == "yes"].groupby("game_date_pt"):
    tick = set(g["ticker"])
    scored_n = len(tick & union)
    unscored = g[~g["ticker"].isin(union)]
    gids = sorted(set(unscored["game_id"].dropna().astype(str)))
    # ESPN availability per sport
    avail = {}
    for sp in sorted(set(unscored["sport"].astype(str).str.lower())):
        ids = set(unscored[unscored["sport"].str.lower() == sp]["game_id"].dropna().astype(str))
        a = len(ids & grad_dates.get(sp, set()))
        avail[sp] = [len(ids), a]
    out[date] = {
        "valid_yes_tickers": len(tick),
        "already_scored": scored_n,
        "unscored_yes": len(unscored),
        "unscored_by_sport_market": {f"{k[0]}|{k[1]}": int(n) for k, n in
            unscored.assign(sp=unscored["sport"].astype(str).str.lower()).groupby(["sp","market_type"]).size().items()},
        "unscored_games": len(gids),
        "espn_finals": avail,
        "unscored_model_sources": {str(k): int(n) for k, n in
            unscored["model_source"].fillna("NULL").astype(str).value_counts().head(8).items()},
    }
(ROUND / "inventory.json").write_text(json.dumps(out, indent=2))
for date in sorted(out):
    o = out[date]
    print(date, "valid_yes", o["valid_yes_tickers"], "scored", o["already_scored"],
          "unscored", o["unscored_yes"], "games", o["unscored_games"], "espn", o["espn_finals"])
