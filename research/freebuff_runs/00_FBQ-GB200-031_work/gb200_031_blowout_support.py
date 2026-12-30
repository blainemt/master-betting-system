"""GB200-031 supporting: post-game blowout diagnostic on 2026 NFL real 80-95% legs.

Descriptive only (final margin is post-game, NOT a filter).  Joins live_states_preholdout.jsonl
NFL final scores to real_distinct_legs NFL discovery legs (Dec 9-27 2026) by ET game date + teams.
"""
from __future__ import annotations

import json
import os
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
INP = os.path.join(ROOT, "research", "gb200_zero_miss", "inputs")
HERE = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-031_work")

ALIAS = {
    "ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
    "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
    "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
    "JAX": "JAX", "KC": "KC", "LAC": "LAC", "LAR": "LA", "LA": "LA",
    "LV": "LV", "MIA": "MIA", "MIN": "MIN", "NE": "NE", "NO": "NO",
    "NYG": "NYG", "NYJ": "NYJ", "PHI": "PHI", "PIT": "PIT", "SEA": "SEA",
    "SF": "SF", "TB": "TB", "TEN": "TEN", "WAS": "WAS", "WSH": "WAS",
}


def parse_teams(gfull):
    s = gfull[7:]
    for i in range(1, len(s)):
        a, b = s[:i], s[i:]
        if a in ALIAS and b in ALIAS and ALIAS[a] != ALIAS[b]:
            return ALIAS[a], ALIAS[b]
    return None, None


def main():
    # NFL final scores
    finals = {}
    with open(os.path.join(INP, "live_states_preholdout.jsonl")) as f:
        for line in f:
            d = json.loads(line)
            if d.get("league") != "nfl":
                continue
            if not d.get("is_final"):
                continue
            aw = ALIAS.get(str(d.get("away_abbr", "")).upper(), str(d.get("away_abbr", "")).upper())
            hm = ALIAS.get(str(d.get("home_abbr", "")).upper(), str(d.get("home_abbr", "")).upper())
            finals[(d.get("date"), aw, hm)] = {
                "home_score": d.get("home_score"), "away_score": d.get("away_score"),
                "margin_home": d.get("margin_home"),
            }
    # build game table from real legs
    r = pd.read_parquet(os.path.join(INP, "real_distinct_legs.parquet"))
    rn = r[r["sport"].astype(str).str.lower() == "nfl"].copy()
    rn["gfull"] = rn["market_ticker"].str.split("-").str[1]
    rn = rn[(rn["price"] >= 0.80) & (rn["price"] < 0.95) & (rn["is_holdout"] == 0)].copy()
    teams = rn["gfull"].map(parse_teams)
    rn["away"] = [x[0] for x in teams]
    rn["home"] = [x[1] for x in teams]
    rn["gdate"] = pd.to_datetime(rn["gfull"].str[:7], format="%y%b%d").dt.strftime("%Y-%m-%d")
    keys = list(zip(rn["gdate"], rn["away"], rn["home"]))
    # find final by exact key or swapped (safety)
    def get_final(key):
        if key in finals:
            return finals[key]
        swapped = (key[0], key[2], key[1])
        v = finals.get(swapped)
        if v is not None:
            return {"home_score": v["away_score"], "away_score": v["home_score"],
                    "margin_home": -v["margin_home"] if v["margin_home"] is not None else None}
        return None
    fin = [get_final(k) for k in keys]
    rn["margin_abs"] = [abs(v["margin_home"]) if v is not None and v["margin_home"] is not None else np.nan for v in fin]
    rn["matched"] = rn["margin_abs"].notna()
    out = {"matched_legs": int(rn["matched"].sum()), "total_discovery_band_legs": int(len(rn)),
           "matched_games": int(rn[rn["matched"]]["gfull"].nunique()),
           "blowout_bins": {}, "by_market_blowout20": {}}
    sub = rn[rn["matched"]].copy()
    sub["edge"] = sub["hit"] - sub["price"]
    bins = [(0, 7, "margin<=7"), (7, 14, "margin 8-13"), (14, 21, "margin 14-20"), (21, 99, "margin>=21")]

    def agg(d):
        return {"n": int(len(d)), "hit": round(float(d["hit"].mean()), 4) if len(d) else None,
                "price": round(float(d["price"].mean()), 4) if len(d) else None,
                "edge_c": round(float(d["edge"].mean()) * 100, 2) if len(d) else None}

    for lo, hi, label in bins:
        d = sub[(sub["margin_abs"] > lo) & (sub["margin_abs"] <= hi)]
        out["blowout_bins"][label] = agg(d)
    out["blowout_bins"]["blowout20"] = agg(sub[sub["margin_abs"] >= 20])
    out["blowout_bins"]["nonblowout20"] = agg(sub[sub["margin_abs"] < 20])
    out["blowout_bins"]["blowout14"] = agg(sub[sub["margin_abs"] >= 14])
    out["blowout_bins"]["nonblowout14"] = agg(sub[sub["margin_abs"] < 14])
    for mt in ["prop_recyds", "prop_rshyds", "prop_rec", "prop_td", "prop_passyds"]:
        a = sub[(sub["mtype2"] == mt) & (sub["margin_abs"] >= 20)]
        b = sub[(sub["mtype2"] == mt) & (sub["margin_abs"] < 20)]
        out["by_market_blowout20"][mt] = {"blowout20": agg(a), "nonblowout20": agg(b)}
    with open(os.path.join(HERE, "blowout_support.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
