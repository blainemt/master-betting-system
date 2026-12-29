#!/usr/bin/env python3
"""Round 553 second light inventory: extract valid pre-tip YES rows for
game_date_pt >= 2026-12-18 into a compact CSV and cross-check unscored
tickers against forward_tracker/log.jsonl, chalk_capture settlements, and
all prior-round leg files. Outcome-free."""
import glob, json, collections
from pathlib import Path
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
Q = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")

cols = ["snapshot_ts_utc","game_date_pt","ticker","sport","market_type","game_id",
        "side","ask","bid","ask_valid","pregame","minutes_to_tip","model_p",
        "player","team","line","model_source"]
parts = []
for f in sorted(glob.glob(Q)):
    d = pd.read_parquet(f, columns=cols)
    d = d[d["game_date_pt"].astype(str) >= "2026-12-18"]
    if len(d):
        parts.append(d)
q = pd.concat(parts, ignore_index=True)
for c in ("ask","bid","model_p","minutes_to_tip","line"):
    q[c] = pd.to_numeric(q[c], errors="coerce")
q["side"] = q["side"].astype(str).str.lower()
v = q[(q["pregame"] == True) & (q["ask_valid"] == True) & (q["minutes_to_tip"] > 0)
      & (q["ask"] > 0) & (q["ask"] < 1) & (q["model_p"] > 0) & (q["model_p"] < 1)
      & (q["side"].isin(["yes","no"]))].copy()
v = v.sort_values("snapshot_ts_utc").groupby(["ticker","side"], as_index=False).tail(1)
v["ticker"] = v["ticker"].astype(str)
v["game_date_pt"] = v["game_date_pt"].astype(str)
v.to_csv(ROUND / "qtl_valid_dec18plus.csv", index=False)
print("saved", len(v))

# scored/mapped sets
ft_log = set()
with open(ROOT / "research/forward_tracker/log.jsonl") as fh:
    for line in fh:
        if '"ticker"' in line:
            try: ft_log.add(str(json.loads(line)["ticker"]))
            except Exception: pass
ft_res = set()
with open(ROOT / "research/forward_tracker/results.jsonl") as fh:
    for line in fh:
        if '"ticker"' in line:
            try: ft_res.add(str(json.loads(line)["ticker"]))
            except Exception: pass
chalk = {}
with open(ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl") as fh:
    for line in fh:
        try:
            r = json.loads(line)
            chalk[str(r["ticker"])] = (r.get("result"), r.get("status"))
        except Exception: pass
print("ft_log", len(ft_log), "ft_res", len(ft_res), "chalk", len(chalk))

files = {
 "r534A":"research/model_continuous/round_534/events_testA.csv",
 "r534B":"research/model_continuous/round_534/legs_testB.csv",
 "r539":"research/model_continuous/round_539/legs.csv",
 "r540":"research/model_continuous/round_540/legs_dec24.csv",
 "r544":"research/model_continuous/round_544/legs_residual.csv",
 "r545":"research/model_continuous/round_545/legs_onepoint.csv",
 "r549":"research/model_continuous/round_549/legs_dec26.csv",
 "r550":"research/model_continuous/round_550/legs_dec26_qtl_residual.csv",
 "r551":"research/model_continuous/round_551/legs_dec25_qtl_espn_residual.csv",
}
round_sets = {}
for k, p in files.items():
    d = pd.read_csv(ROOT / p)
    s = set()
    for c in ("ticker","ticker_ml","ticker_sp"):
        if c in d.columns: s |= set(d[c].dropna().astype(str))
    round_sets[k] = s
union = ft_log | ft_res | set(chalk) | set().union(*round_sets.values())
print("union", len(union))

v["in_ft_log"] = v["ticker"].isin(ft_log)
v["in_chalk"] = v["ticker"].isin(chalk)
v["scored_union"] = v["ticker"].isin(union)
yes = v[v["side"] == "yes"].copy()
un = yes[~yes["scored_union"]]
print("unscored YES by date/market:")
print(un.groupby(["game_date_pt","sport","market_type"]).size().to_string())
print("\nunscored tickers with chalk settlement:")
un2 = un[un["ticker"].isin(chalk)]
print(len(un2))
if len(un2):
    print(un2.groupby(["game_date_pt","sport","market_type"]).size().to_string())
    print("chalk result values:", un2["ticker"].map(lambda t: chalk[t][0]).value_counts().to_dict())

# Dec 27 potential: tickers with model_p, game_date_pt 2026-12-27
d27 = yes[yes["game_date_pt"] == "2026-12-27"]
print("\nDec27 valid yes:", len(d27), d27.groupby(["sport","market_type"]).size().to_dict())
print("Dec27 games:", d27["game_id"].nunique())
