#!/usr/bin/env python3
"""CLA-039 q10: NFL first-half-only appearance rates from nflverse participation + play-by-play (2023-2025).

Covered event (assumed *PROT template): player is on the field for >=1 play in the first half and for 0 plays
(offense, defense or special teams) in the second half or overtime. Read-only; no SQLite.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cla039_stats import table  # noqa: E402

ROOT = "/workspace/master-betting/"
RAW = ROOT + "research/nfl_specialist/ns9_cos028/raw/"
OUT = []

frames = []
for s in (2023, 2024, 2025):
    part = pd.read_parquet(RAW + "pbp_participation_%d.parquet" % s,
                           columns=["nflverse_game_id", "play_id", "players_on_play", "offense_players"])
    pbp = pd.read_csv(RAW + "play_by_play_%d.csv.gz" % s, low_memory=False,
                      usecols=["play_id", "game_id", "qtr", "season_type", "week", "posteam", "game_date", "play_type"])
    part["play_id"] = part["play_id"].astype("int64")
    pbp["play_id"] = pbp["play_id"].astype("int64")
    m = part.merge(pbp, left_on=["nflverse_game_id", "play_id"], right_on=["game_id", "play_id"], how="inner")
    m = m[m["season_type"] == "REG"].copy()
    m["half"] = np.where(m["qtr"] <= 2, 1, 2)
    m["season"] = s
    print(s, "plays joined", len(m), "games", m["game_id"].nunique(), flush=True)

    # any participation (offense/defense/special teams)
    a = m[["game_id", "half", "players_on_play"]].dropna()
    a = a.assign(pid=a["players_on_play"].str.split(";")).explode("pid")
    a = a[a["pid"].str.len() > 3]
    anyc = a.groupby(["game_id", "pid", "half"]).size().unstack(fill_value=0)
    anyc.columns = ["any%d" % c for c in anyc.columns]

    # offensive snaps (scrimmage plays only)
    o = m[m["play_type"].isin(["pass", "run", "qb_kneel", "qb_spike"])][["game_id", "half", "posteam", "offense_players"]].dropna()
    tsn = o.groupby(["game_id", "posteam", "half"]).size().unstack(fill_value=0)
    tsn.columns = ["team_off%d" % c for c in tsn.columns]
    o = o.assign(pid=o["offense_players"].str.split(";")).explode("pid")
    o = o[o["pid"].str.len() > 3]
    offc = o.groupby(["game_id", "pid", "posteam", "half"]).size().unstack(fill_value=0)
    offc.columns = ["off%d" % c for c in offc.columns]
    offc = offc.reset_index().merge(tsn.reset_index(), on=["game_id", "posteam"])
    offc = offc.merge(anyc.reset_index(), on=["game_id", "pid"], how="left")
    gd = m.groupby("game_id").agg(game_date=("game_date", "first"), week=("week", "first")).reset_index()
    offc = offc.merge(gd, on="game_id")
    offc["season"] = s
    wk = pd.read_csv(ROOT + "data/raw/nfl_week_%d.csv" % s, usecols=["player_id", "position"], low_memory=False)
    pos = wk.dropna().groupby("player_id")["position"].agg(lambda x: x.mode().iloc[0])
    offc["pos"] = offc["pid"].map(pos)
    frames.append(offc)

d = pd.concat(frames, ignore_index=True)
for c in ("off1", "off2", "team_off1", "team_off2", "any1", "any2"):
    if c not in d:
        d[c] = 0
    d[c] = d[c].fillna(0)
d = d[d["pos"].isin(["QB", "RB", "WR", "TE"])].copy()
d["share"] = (d["off1"] + d["off2"]) / (d["team_off1"] + d["team_off2"]).clip(lower=1)
d["share1"] = d["off1"] / d["team_off1"].clip(lower=1)
d["game_date"] = pd.to_datetime(d["game_date"])
d = d.sort_values(["pid", "game_date"]).reset_index(drop=True)
g = d.groupby("pid")
d["prior_share"] = g["share"].transform(lambda x: x.shift(1).rolling(4, min_periods=2).mean())
d["n_prior"] = g.cumcount()
# team rest days
tg = d[["posteam", "game_id", "game_date"]].drop_duplicates().sort_values(["posteam", "game_date"])
tg["rest"] = tg.groupby("posteam")["game_date"].diff().dt.days
d = d.merge(tg[["posteam", "game_id", "rest"]], on=["posteam", "game_id"], how="left")
d["rest_bucket"] = np.where(d["rest"].isna(), "na", np.where(d["rest"] <= 5, "short(<=5d)", np.where(d["rest"] >= 10, "long(>=10d)", "normal(6-9d)")))
# age (from 2026 weekly roster birth dates; survivorship caveat)
try:
    ro = pd.read_csv(ROOT + "data/raw/nfl_v4/roster_weekly_2026.csv", usecols=["gsis_id", "birth_date"], low_memory=False).dropna().drop_duplicates("gsis_id")
    bd = pd.to_datetime(ro.set_index("gsis_id")["birth_date"], errors="coerce")
    d["age"] = (d["game_date"] - d["pid"].map(bd)).dt.days / 365.25
except Exception as e:  # noqa
    print("age err", e)
    d["age"] = np.nan

# population: took >=1 offensive snap in first half (i.e. active and entered in 1H)
p = d[(d["off1"] >= 1)].copy()
p["ev_1h_only"] = (p["any2"] == 0)                      # contract-template covered event (no 2H/OT appearance at all)
p["ev_no_off_2h"] = (p["off2"] == 0)                    # no offensive snap after half (may still play ST)
p["ev_token"] = (p["share"] < 0.25 * p["prior_share"])  # token usage vs own baseline
p["ev_half_share"] = (p["share"] < 0.50 * p["prior_share"])
p["tier"] = pd.cut(p["prior_share"], [-0.01, 0.2, 0.4, 0.6, 0.8, 1.01], labels=["<20%", "20-40%", "40-60%", "60-80%", ">=80%"])
p["tier"] = p["tier"].astype(object).where(p["prior_share"].notna(), "no_prior")
p["regular"] = np.where(p["prior_share"] >= 0.6, "regular(>=60%)", np.where(p["prior_share"].notna(), "rotational(<60%)", "no_prior"))
p["age_b"] = pd.cut(p["age"], [0, 25, 28, 31, 60], labels=["<25", "25-28", "28-31", "31+"]).astype(object).where(p["age"].notna(), "unknown")
# 1H-engaged filter: played a real first-half role (>=50% of own baseline share in 1H) -> isolates true mid-game exits
p["engaged1h"] = p["share1"] >= 0.5 * p["prior_share"]

print("\nplayer-games (QB/RB/WR/TE with >=1 first-half offensive snap):", len(p), "seasons 2023-2025 REG")
TIERS = [">=80%", "60-80%", "40-60%", "20-40%", "<20%", "no_prior"]
for ev in ("ev_1h_only", "ev_no_off_2h"):
    table("NFL all skill", p, "pos", ev, OUT)
    table("NFL all skill", p, "tier", ev, OUT, TIERS)
reg = p[p["regular"] == "regular(>=60%)"]
print("\nregulars n=", len(reg))
for ev in ("ev_1h_only", "ev_no_off_2h", "ev_token", "ev_half_share"):
    table("NFL regulars (prior share>=60%)", reg, "pos", ev, OUT)
table("NFL regulars", reg, "rest_bucket", "ev_1h_only", OUT)
table("NFL regulars", reg, "age_b", "ev_1h_only", OUT)
table("NFL regulars", reg, "season", "ev_1h_only", OUT)
for posn in ("QB", "RB", "WR", "TE"):
    table("NFL %s by prior-share tier" % posn, p[p["pos"] == posn], "tier", "ev_1h_only", OUT, TIERS)
mid = p[(p["prior_share"] >= 0.4) & (p["prior_share"] < 0.6)]
table("NFL mid-tier (40-60%)", mid, "pos", "ev_1h_only", OUT)
# proxy calibration for seasons without participation: P(true 1H-only | share<50% of baseline) and recall
x = reg
tp = int((x["ev_1h_only"] & x["ev_half_share"]).sum())
print("\nproxy calibration (regulars): P(1H-only | share<50%% baseline)=%d/%d ; P(share<50%% | 1H-only)=%d/%d" % (
    tp, int(x["ev_half_share"].sum()), tp, int(x["ev_1h_only"].sum())))
OUT.append({"title": "proxy_calibration_regulars", "tp": tp, "n_proxy": int(x["ev_half_share"].sum()), "n_true": int(x["ev_1h_only"].sum())})
# when in the half do exits happen: first-half share of exiters vs non-exiters
ex = reg[reg["ev_1h_only"]]
print("exiters' 1H offensive snap share: median %.2f mean %.2f ; non-exiters median %.2f" % (
    ex["share1"].median(), ex["share1"].mean(), reg[~reg["ev_1h_only"]]["share1"].median()))
json.dump(OUT, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out_nfl.json"), "w"), indent=1, default=str)
p[["game_id", "pid", "pos", "season", "week", "off1", "off2", "any2", "share", "prior_share", "ev_1h_only"]].to_csv(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "nfl_player_games.csv.gz"), index=False)
