#!/usr/bin/env python3
"""CLA-135 prototype: as-of 8+ defender box rate features and shadow rows (NFL).

STATUS: NOT RUN. Python was refused in the CLA-135 runner and the raw inputs
sit outside the directory that runner may read, so this file has never been
executed. Treat every line as a spec to be tested, not as tested code.

Research only. Reads CSV / CSV.GZ files, writes one JSONL file. Opens no
database, calls no API, places nothing.

Inputs (locations documented in
research/nfl_specialist/cos050_cos051_nfl_inputs_2026-12-22.md):
  RAW/play_by_play_{season}.csv.gz   nflverse play-by-play
  RAW/ftn_charting_{season}.csv      FTN charting, 2023 onward (n_defense_box)
  RAW/ngs_rushing.csv.gz             Next Gen Stats weekly rushing

Usage:
  python3 cla135_box8_shadow_prototype.py --raw /workspace/nfl_cos050_051/raw \
      --seasons 2023 2024 2025 2026 --legs legs.jsonl --out box8_shadow.jsonl

legs.jsonl: one candidate leg per line with
  leg_id, game_id (nflverse), player_gsis_id, team, opp, market, side,
  rung, ask, p_base, kickoff_utc
"""
import argparse
import json

import numpy as np
import pandas as pd

LEAGUE_PRIOR = 0.20      # stacked share used until as-of league data exists
K_PLAYER = 40.0          # shrinkage, in charted carries
K_DEF = 30.0             # shrinkage, in charted carries faced
WIN_PLAYER = 8           # prior games
WIN_DEF = 6              # prior games
MIN_BOX, MAX_BOX = 4, 11  # outside this range the count is treated as uncharted
HIGH_CUT, LOW_CUT = 0.30, 0.12  # provisional flag cuts, replace after first run


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def expit(x):
    return 1.0 / (1.0 + np.exp(-x))


def load_runs(raw, seasons):
    """Designed runs with a charted box count."""
    pbp_cols = ["game_id", "play_id", "season", "week", "game_date", "posteam",
                "defteam", "rush_attempt", "qb_scramble", "qb_kneel",
                "two_point_attempt", "rusher_player_id", "rushing_yards",
                "down", "ydstogo", "yardline_100", "score_differential"]
    frames = []
    for s in seasons:
        pbp = pd.read_csv(f"{raw}/play_by_play_{s}.csv.gz", usecols=pbp_cols,
                          low_memory=False)
        ftn = pd.read_csv(f"{raw}/ftn_charting_{s}.csv",
                          usecols=["nflverse_game_id", "nflverse_play_id",
                                   "n_defense_box"], low_memory=False)
        ftn = ftn.rename(columns={"nflverse_game_id": "game_id",
                                  "nflverse_play_id": "play_id"})
        frames.append(pbp.merge(ftn, on=["game_id", "play_id"], how="left"))
    df = pd.concat(frames, ignore_index=True)
    df = df[(df["rush_attempt"] == 1) & (df["qb_kneel"] == 0)
            & (df["qb_scramble"] == 0) & (df["two_point_attempt"] == 0)
            & df["rusher_player_id"].notna()].copy()
    box = pd.to_numeric(df["n_defense_box"], errors="coerce")
    df["charted"] = box.between(MIN_BOX, MAX_BOX).astype(float)
    df["box8"] = ((box >= 8) & (df["charted"] == 1)).astype(float)
    df["neutral"] = (df["down"].isin([1, 2]) & (df["ydstogo"] >= 5)
                     & (df["yardline_100"] > 10)
                     & (df["score_differential"].abs() <= 8)).astype(float)
    df["yds"] = pd.to_numeric(df["rushing_yards"], errors="coerce").fillna(0.0)
    df["game_date"] = pd.to_datetime(df["game_date"])
    return df


def prior_sum(frame, key, col, window):
    """Sum of col over the previous `window` rows of the same key.

    frame must hold one row per (key, game) sorted by date. shift(1) keeps the
    current game out of its own feature.
    """
    return (frame.groupby(key, sort=False)[col]
            .transform(lambda s: s.shift(1).rolling(window, min_periods=1).sum())
            .fillna(0.0))


def league_asof(runs):
    """League stacked share from games on earlier dates only."""
    day = (runs.groupby("game_date", as_index=False)
           .agg(ch=("charted", "sum"), b8=("box8", "sum"))
           .sort_values("game_date"))
    day["mu"] = (day["b8"].cumsum().shift(1) / day["ch"].cumsum().shift(1))
    day["mu"] = day["mu"].fillna(LEAGUE_PRIOR)
    return day[["game_date", "mu"]]


def player_features(runs, mu):
    pg = (runs.assign(y8=runs["yds"] * runs["box8"],
                      y7=runs["yds"] * (runs["charted"] - runs["box8"]))
          .groupby(["rusher_player_id", "game_id", "game_date"], as_index=False)
          .agg(ch=("charted", "sum"), b8=("box8", "sum"),
               y8=("y8", "sum"), y7=("y7", "sum"), car=("rush_attempt", "sum"))
          .sort_values(["rusher_player_id", "game_date"]))
    for c in ["ch", "b8", "y8", "y7"]:
        pg[f"{c}_p"] = prior_sum(pg, "rusher_player_id", c, WIN_PLAYER)
    pg = pg.merge(mu, on="game_date", how="left")
    pg["p_box8_rate_asof"] = (pg["b8_p"] + K_PLAYER * pg["mu"]) / (pg["ch_p"] + K_PLAYER)
    pg["p_box8_carries_asof"] = pg["ch_p"]
    seven = (pg["ch_p"] - pg["b8_p"]).clip(lower=0)
    pg["p_ypc_box8_delta_asof"] = np.where(
        (pg["b8_p"] >= 10) & (seven >= 20),
        pg["y8_p"] / pg["b8_p"].clip(lower=1) - pg["y7_p"] / seven.clip(lower=1),
        np.nan)
    return pg[["rusher_player_id", "game_id", "p_box8_rate_asof",
               "p_box8_carries_asof", "p_ypc_box8_delta_asof", "mu"]]


def defence_features(runs, mu):
    runs = runs.assign(ch_n=runs["charted"] * runs["neutral"],
                       b8_n=runs["box8"] * runs["neutral"])
    dg = (runs.groupby(["defteam", "game_id", "game_date"], as_index=False)
          .agg(ch=("charted", "sum"), b8=("box8", "sum"),
               ch_n=("ch_n", "sum"), b8_n=("b8_n", "sum"))
          .sort_values(["defteam", "game_date"]))
    for c in ["ch", "b8", "ch_n", "b8_n"]:
        dg[f"{c}_p"] = prior_sum(dg, "defteam", c, WIN_DEF)
    dg = dg.merge(mu, on="game_date", how="left")
    dg["d_box8_rate_asof"] = (dg["b8_p"] + K_DEF * dg["mu"]) / (dg["ch_p"] + K_DEF)
    # neutral-situation version: first and second down, 5+ to go, outside the
    # 10, score within 8. Strips goal-line, short-yardage and clock-killing snaps.
    # The shrinkage target here is the all-situation league share, which is
    # higher than the neutral-situation share; replace it with an as-of
    # neutral league share once the first run has measured one.
    dg["d_box8_neutral_asof"] = ((dg["b8_n_p"] + K_DEF * dg["mu"])
                                 / (dg["ch_n_p"] + K_DEF))
    return dg[["defteam", "game_id", "d_box8_rate_asof", "d_box8_neutral_asof"]]


def ngs_features(raw):
    """Carry-weighted NGS stacked share over the previous 8 listed weeks.

    week == 0 rows are season totals and must be dropped (they leak the future).
    """
    n = pd.read_csv(f"{raw}/ngs_rushing.csv.gz",
                    usecols=["season", "week", "player_gsis_id", "rush_attempts",
                             "percent_attempts_gte_eight_defenders"])
    n = n[n["week"] > 0].sort_values(["player_gsis_id", "season", "week"]).copy()
    n["w8"] = n["rush_attempts"] * n["percent_attempts_gte_eight_defenders"] / 100.0
    n["att_p"] = prior_sum(n, "player_gsis_id", "rush_attempts", WIN_PLAYER)
    n["w8_p"] = prior_sum(n, "player_gsis_id", "w8", WIN_PLAYER)
    n["p_ngs8_rate_asof"] = np.where(n["att_p"] > 0, n["w8_p"] / n["att_p"], np.nan)
    return n[["season", "week", "player_gsis_id", "p_ngs8_rate_asof"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--seasons", nargs="+", type=int, required=True)
    ap.add_argument("--legs", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    runs = load_runs(a.raw, a.seasons)
    mu = league_asof(runs)
    pf = player_features(runs, mu)
    dfe = defence_features(runs, mu)
    gw = runs[["game_id", "season", "week"]].drop_duplicates("game_id")
    ngs = ngs_features(a.raw)

    legs = pd.read_json(a.legs, lines=True)
    out = (legs.merge(gw, on="game_id", how="left")
           .merge(pf, left_on=["player_gsis_id", "game_id"],
                  right_on=["rusher_player_id", "game_id"], how="left")
           .merge(dfe, left_on=["opp", "game_id"],
                  right_on=["defteam", "game_id"], how="left")
           .merge(ngs, on=["season", "week", "player_gsis_id"], how="left"))
    # NOTE: a leg for a game that is not yet in play-by-play (the live case)
    # finds no (player, game) row above. For live use, append one placeholder
    # row per scheduled game to the player-game and defence-game frames before
    # prior_sum, as CLA-108 does with its Week 16 stub rows.
    mu0 = out["mu"].fillna(LEAGUE_PRIOR)
    out["box8_exp"] = expit(logit(out["p_box8_rate_asof"].fillna(mu0))
                            + logit(out["d_box8_rate_asof"].fillna(mu0))
                            - logit(mu0))
    out["box8_flag"] = np.where(out["p_box8_rate_asof"].isna() | out["d_box8_rate_asof"].isna(),
                                "NO_DATA",
                                np.where(out["box8_exp"] >= HIGH_CUT, "BOX8_HIGH",
                                         np.where(out["box8_exp"] <= LOW_CUT, "BOX8_LOW", "BOX8_MID")))
    out["shadow_only"] = True
    out["feature_version"] = "cla135-v0"
    keep = ["leg_id", "game_id", "season", "week", "kickoff_utc", "player_gsis_id",
            "team", "opp", "market", "side", "rung", "ask", "p_base",
            "p_box8_rate_asof", "p_box8_carries_asof", "p_ngs8_rate_asof",
            "p_ypc_box8_delta_asof", "d_box8_rate_asof", "d_box8_neutral_asof",
            "mu", "box8_exp", "box8_flag", "shadow_only", "feature_version"]
    with open(a.out, "w") as fh:
        for row in out[keep].to_dict(orient="records"):
            fh.write(json.dumps({k: (None if isinstance(v, float) and np.isnan(v) else v)
                                 for k, v in row.items()}, default=str) + "\n")


if __name__ == "__main__":
    main()
