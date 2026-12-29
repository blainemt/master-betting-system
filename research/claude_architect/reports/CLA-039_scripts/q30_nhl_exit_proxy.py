#!/usr/bin/env python3
"""CLA-039 q30: NHL early-exit PROXY rates (no shift-level data is readable; shift charts are archived off-box).

Skaters: research/matchup_features/scratch_nhl_toi.csv.gz (2026-27, per skater-game TOI + shift count).
Goalies: data/raw/nhl_box/*.json (starter flag, TOI, goals against).
Proxy: TOI ratio r = TOI / own prior-10 mean TOI. r<=0.36 ~ gone after about one period; r<=0.55 ~ gone by mid-game.
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cla039_stats import table  # noqa: E402

ROOT = "/workspace/master-betting/"
OUT = []
t = pd.read_csv(ROOT + "research/matchup_features/scratch_nhl_toi.csv.gz")
t["date"] = pd.to_datetime(t["gameDate"])
t = t.sort_values(["playerId", "date"]).reset_index(drop=True)
g = t.groupby("playerId")
t["prior"] = g["timeOnIce"].transform(lambda x: x.shift(1).rolling(10, min_periods=5).mean())
t["prior_sh"] = g["shifts"].transform(lambda x: x.shift(1).rolling(10, min_periods=5).mean())
tg = t[["teamAbbrev", "gameId", "date"]].drop_duplicates(["teamAbbrev", "gameId"]).sort_values(["teamAbbrev", "date"])
tg["b2b"] = tg.groupby("teamAbbrev")["date"].diff().dt.days == 1
t = t.merge(tg[["teamAbbrev", "gameId", "b2b"]], on=["teamAbbrev", "gameId"], how="left")
t["b2b_s"] = np.where(t["b2b"].fillna(False), "B2B (2nd night)", "rest>=1d")
t["pg"] = np.where(t["positionCode"] == "D", "D", "F")
p = t[t["prior"].notna()].copy()
p["r"] = p["timeOnIce"] / p["prior"]
p["rs"] = p["shifts"] / p["prior_sh"]
p["ev_p1_proxy"] = p["r"] <= 0.36
p["ev_p1_strict"] = (p["r"] <= 0.40) & (p["rs"] <= 0.40)
p["ev_mid_proxy"] = p["r"] <= 0.55
p["ev_token_lt5"] = p["timeOnIce"] < 300
pm = p["prior"] / 60.0
p["tier"] = np.where(p["pg"] == "D",
                     np.where(pm >= 22, "D 22+ min", np.where(pm >= 18, "D 18-22", "D <18")),
                     np.where(pm >= 18, "F 18+ min", np.where(pm >= 15, "F 15-18", np.where(pm >= 12, "F 12-15", "F <12"))))
try:
    bd = {}
    for f in glob.glob(ROOT + "data/raw/nhl_v2/rosters/*.json"):
        o = json.load(open(f))
        for grp in ("forwards", "defensemen", "goalies"):
            for pl in (o.get(grp) or []) if isinstance(o, dict) else []:
                if pl.get("id") and pl.get("birthDate"):
                    bd[int(pl["id"])] = pl["birthDate"]
    if not bd:
        print("roster structure:", (list(o.keys())[:12] if isinstance(o, dict) else type(o)))
    dob = pd.to_datetime(p["playerId"].map(bd), errors="coerce")
    p["age"] = (p["date"] - dob).dt.days / 365.25
except Exception as e:  # noqa
    print("age err", e)
    p["age"] = np.nan
p["age_b"] = pd.cut(p["age"], [0, 24, 28, 32, 60], labels=["<24", "24-28", "28-32", "32+"]).astype(object).where(p["age"].notna(), "unknown")
print("skater-games with >=5 prior games:", len(p), "games", p["gameId"].nunique(), p["gameDate"].min(), p["gameDate"].max())
TI = ["F 18+ min", "F 15-18", "F 12-15", "F <12", "D 22+ min", "D 18-22", "D <18"]
for ev in ("ev_p1_proxy", "ev_p1_strict", "ev_mid_proxy", "ev_token_lt5"):
    table("NHL skaters", p, "pg", ev, OUT)
    table("NHL skaters", p, "tier", ev, OUT, TI)
table("NHL skaters", p, "positionCode", "ev_mid_proxy", OUT)
table("NHL skaters", p, "b2b_s", "ev_mid_proxy", OUT)
table("NHL skaters", p, "b2b_s", "ev_p1_strict", OUT)
table("NHL skaters", p, "age_b", "ev_mid_proxy", OUT)
top = p[((p["pg"] == "F") & (pm >= 15)) | ((p["pg"] == "D") & (pm >= 18))]
print("\nprop-relevant skaters (F>=15, D>=18 min) n=", len(top))
for ev in ("ev_p1_proxy", "ev_p1_strict", "ev_mid_proxy"):
    table("NHL prop-relevant skaters", top, "pg", ev, OUT)
print("r distribution quantiles (all):", p["r"].quantile([0.001, 0.005, 0.01, 0.02, 0.05]).round(3).to_dict())

# goalies
rows = []
for f in sorted(glob.glob(ROOT + "data/raw/nhl_box/*.json")):
    try:
        o = json.load(open(f))
    except Exception:
        continue
    if o.get("gameState") not in ("OFF", "FINAL"):
        continue
    for side in ("awayTeam", "homeTeam"):
        team = (o.get(side) or {}).get("abbrev")
        for gl in ((o.get("playerByGameStats") or {}).get(side) or {}).get("goalies") or []:
            toi = str(gl.get("toi") or "0:00").split(":")
            sec = int(toi[0]) * 60 + int(toi[1]) if len(toi) == 2 else 0
            rows.append((o.get("id"), o.get("gameDate"), team, gl.get("playerId"), bool(gl.get("starter")), sec, gl.get("goalsAgainst") or 0, gl.get("shotsAgainst") or 0))
G = pd.DataFrame(rows, columns=["gid", "date", "team", "pid", "starter", "sec", "ga", "sa"])
G["date"] = pd.to_datetime(G["date"])
gt = G[["team", "gid", "date"]].drop_duplicates(["team", "gid"]).sort_values(["team", "date"])
gt["b2b"] = gt.groupby("team")["date"].diff().dt.days == 1
G = G.merge(gt[["team", "gid", "b2b"]], on=["team", "gid"], how="left")
S = G[G["starter"]].copy()
S["all"] = "starting goalies"
S["b2b_s"] = np.where(S["b2b"].fillna(False), "B2B (2nd night)", "rest>=1d")
S["ev_p1_only"] = S["sec"] <= 1200
S["ev_first_half_only"] = S["sec"] <= 1800
S["ev_out_before_p3"] = S["sec"] <= 2400
S["ev_out_before_p3_ga_le2"] = (S["sec"] <= 2400) & (S["ga"] <= 2)
S["ev_any_relief"] = S["sec"] < 3300
print("\ngoalie starts:", len(S), "games", S["gid"].nunique())
for ev in ("ev_p1_only", "ev_first_half_only", "ev_out_before_p3", "ev_out_before_p3_ga_le2", "ev_any_relief"):
    table("NHL starting goalies", S, "all", ev, OUT)
table("NHL starting goalies", S, "b2b_s", "ev_out_before_p3", OUT)
json.dump(OUT, open(os.path.join(HERE, "out_nhl.json"), "w"), indent=1, default=str)
