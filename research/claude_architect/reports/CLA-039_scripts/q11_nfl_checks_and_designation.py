#!/usr/bin/env python3
"""CLA-039 q11: (a) NFL data-quality checks on q10 output (week concentration, game clustering);
(b) 2026 designation analysis from the nflverse injury report CSV + snap counts (proxy outcome, no participation data for 2026)."""
import json
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cla039_stats import table  # noqa: E402

ROOT = "/workspace/master-betting/"
OUT = []
p = pd.read_csv(os.path.join(HERE, "nfl_player_games.csv.gz"))
reg = p[p["prior_share"] >= 0.6].copy()
w = reg.groupby("week")["ev_1h_only"].agg(["sum", "count"])
w["rate%"] = (100 * w["sum"] / w["count"]).round(2)
print("regulars 1H-only by week:\n", w.T.to_string())
ex = reg[reg["ev_1h_only"]]
print("exits per game (games with k regular exits):", ex.groupby("game_id").size().value_counts().sort_index().to_dict())
big = ex.groupby("game_id").size()
print("games with >=4 regular exits:", big[big >= 4].to_dict())
reg["wk"] = np.where(reg["week"] >= 17, "weeks 17-18", "weeks 1-16")
table("NFL regulars", reg, "wk", "ev_1h_only", OUT)
table("NFL regulars weeks 1-16", reg[reg["week"] <= 16], "pos", "ev_1h_only", OUT)
table("NFL regulars weeks 17-18", reg[reg["week"] >= 17], "pos", "ev_1h_only", OUT)
bigset = set(big[big >= 3].index)
table("NFL regulars excl. games with >=3 exits (rest/data-gap filter)", reg[~reg["game_id"].isin(bigset)], "pos", "ev_1h_only", OUT)

# ---------------- 2026 designation ----------------
try:
    def norm(s):
        s = str(s).lower()
        s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", s)
        return re.sub(r"[^a-z]", "", s)

    sc = pd.read_csv(ROOT + "data/raw/nfl_v2/snap_counts_2026.csv")
    sc = sc[(sc["game_type"] == "REG") & sc["position"].isin(["QB", "RB", "WR", "TE"])].copy()
    sc["k"] = sc["player"].map(norm)
    sc = sc.sort_values(["pfr_player_id", "week"])
    sc["prior"] = sc.groupby("pfr_player_id")["offense_pct"].transform(lambda x: x.shift(1).rolling(4, min_periods=2).mean())
    inj = pd.read_csv(ROOT + "research/nfl_specialist/ns5_work/injuries_2026.csv")
    inj = inj[(inj["season_type"] == "REG") & inj["position"].isin(["QB", "RB", "WR", "TE"])].copy()
    inj["k"] = inj["full_name"].map(norm)
    inj["status"] = inj["report_status"].fillna("listed, no game status")
    print("\n2026 snap rows", len(sc), "weeks", sc["week"].min(), sc["week"].max(), "| injury rows", len(inj), inj["status"].value_counts().to_dict())
    print("team code overlap:", len(set(sc["team"]) & set(inj["team"])), "of", sc["team"].nunique(), inj["team"].nunique())
    # baseline as of week: mean offense_pct of last 4 games played before that week
    hist = {k: g[["week", "offense_pct"]].values for k, g in sc.groupby(["k", "team"])}

    def base(k, team, week):
        h = hist.get((k, team))
        if h is None:
            return np.nan
        v = [x[1] for x in h if x[0] < week][-4:]
        return float(np.mean(v)) if len(v) >= 2 else np.nan

    inj["base"] = [base(k, t, w_) for k, t, w_ in zip(inj["k"], inj["team"], inj["week"])]
    played = sc.set_index(["k", "team", "week"])["offense_pct"].to_dict()
    inj["pct"] = [played.get((k, t, w_), np.nan) for k, t, w_ in zip(inj["k"], inj["team"], inj["week"])]
    I = inj[inj["base"] >= 0.6].copy()
    I["ev_inactive"] = I["pct"].isna()
    table("NFL 2026 regulars on the injury report: inactive (no snaps) by game status", I, "status", "ev_inactive", OUT)
    sc2 = sc.merge(inj[["k", "team", "week", "status"]].drop_duplicates(["k", "team", "week"]), on=["k", "team", "week"], how="left")
    sc2["status"] = sc2["status"].fillna("not on report")
    R = sc2[(sc2["prior"] >= 0.6) & (sc2["offense_snaps"] > 0)].copy()
    R["ev_share_lt50pct_base"] = R["offense_pct"] < 0.5 * R["prior"]
    R["ev_share_lt25pct_base"] = R["offense_pct"] < 0.25 * R["prior"]
    table("NFL 2026 regulars who played: snap share <50% of baseline (early-exit proxy)", R, "status", "ev_share_lt50pct_base", OUT)
    table("NFL 2026 regulars who played: snap share <25% of baseline", R, "status", "ev_share_lt25pct_base", OUT)
except Exception:  # noqa
    import traceback
    traceback.print_exc()
json.dump(OUT, open(os.path.join(HERE, "out_nfl_checks.json"), "w"), indent=1, default=str)
