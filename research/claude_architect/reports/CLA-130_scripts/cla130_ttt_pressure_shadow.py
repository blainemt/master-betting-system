#!/usr/bin/env python3
"""CLA-130 shadow features: quarterback hold-time twin and opponent pressure (NFL).

Port of the jq specification in README.md (section "Feature definitions").
NOT EXECUTED in the CLA-130 runner (Python was refused there). Before any use,
run it for past weeks and diff the output against tf.jsonl / legs_df2.jsonl.

Read-only. Inputs: nflverse weekly player CSVs and a slate CSV with columns
  season, week, game_id, team, opp, qb_id        (one row per offence)
Output: one JSONL row per offence with features and shadow tags. It never
changes a probability, a stake or a ticket; `decision_used` is always false.
"""
import argparse
import json

import pandas as pd

PRIOR = 150.0                                   # dropbacks of league-rate shrinkage
LEAGUE = {"sk": 0.0608, "scr": 0.096, "adot": 7.82, "qh": 0.1501}   # 2020-2021
Z = {                                           # mean, SD over 2020-2021 QB starts
    "qsk": (0.05895, 0.01335), "qscr": (0.09325, 0.03903), "adot": (7.885, 0.6032),
    "dqh": (0.15009, 0.01943), "dsk": (0.06024, 0.01111),
    "oqh": (0.14815, 0.02416), "osk": (0.0589, 0.01243),
}
HOLD_MU, HOLD_SD = 0.0000780, 0.72381
W_SCR, W_SK, W_ADOT = 0.5, 0.3, 0.2
WINDOW, MIN_Q_GAMES, MIN_TEAM_GAMES, MIN_ATT = 8, 6, 4, 15

COLS = ["player_id", "position", "season", "week", "game_id", "team", "opponent_team",
        "attempts", "sacks_suffered", "passing_air_yards", "carries",
        "def_sacks", "def_qb_hits"]
NUM = ["attempts", "sacks_suffered", "passing_air_yards", "carries", "def_sacks", "def_qb_hits"]


def z(value, key):
    mean, sd = Z[key]
    return (value - mean) / sd


def load_weekly(paths):
    df = pd.concat([pd.read_csv(p, usecols=COLS, low_memory=False) for p in paths])
    df[NUM] = df[NUM].apply(pd.to_numeric, errors="coerce").fillna(0)
    df["t"] = df["season"] * 100 + df["week"]
    return df


def team_games(df):
    """One row per offence-game with QB hits and sacks taken and made."""
    tg = df.groupby(["game_id", "team", "opponent_team", "season", "t"], as_index=False).agg(
        att=("attempts", "sum"), sk=("sacks_suffered", "sum"),
        dqh=("def_qb_hits", "sum"), dsk=("def_sacks", "sum"))
    made = tg[["game_id", "team", "dqh"]].rename(columns={"team": "opponent_team", "dqh": "qha"})
    return tg.merge(made, on=["game_id", "opponent_team"], how="left").fillna({"qha": 0})


def prior_window(rows, t, season):
    """Strictly earlier games from this and the previous season, last WINDOW of them."""
    rows = rows[(rows["t"] < t) & (rows["season"] >= season - 1)]
    return rows.sort_values("t").tail(WINDOW)


def features(df, tg, season, week, team, opp, qb_id):
    t = season * 100 + week
    q = df[(df["player_id"] == qb_id) & (df["position"] == "QB") & (df["attempts"] >= MIN_ATT)]
    q = prior_window(q, t, season)
    o = prior_window(tg[tg["team"] == team], t, season)            # own offence
    d = prior_window(tg[tg["opponent_team"] == opp], t, season)    # offences that faced opp
    out = {"n_q_games": int(len(q)), "n_off_games": int(len(o)), "n_def_games": int(len(d))}
    if len(d) >= MIN_TEAM_GAMES:
        db = d["att"].sum() + d["sk"].sum()
        out["def_qbhit_z"] = z((d["qha"].sum() + PRIOR * LEAGUE["qh"]) / (db + PRIOR), "dqh")
        out["def_sack_z"] = z((d["sk"].sum() + PRIOR * LEAGUE["sk"]) / (db + PRIOR), "dsk")
    if len(o) >= MIN_TEAM_GAMES:
        db = o["att"].sum() + o["sk"].sum()
        out["ol_qbhit_allowed_z"] = z((o["qha"].sum() + PRIOR * LEAGUE["qh"]) / (db + PRIOR), "oqh")
        out["ol_sack_allowed_z"] = z((o["sk"].sum() + PRIOR * LEAGUE["sk"]) / (db + PRIOR), "osk")
    if len(q) >= MIN_Q_GAMES:
        att, sk, car = q["attempts"].sum(), q["sacks_suffered"].sum(), q["carries"].sum()
        qsk = z((sk + PRIOR * LEAGUE["sk"]) / (att + sk + PRIOR), "qsk")
        qscr = z((car + PRIOR * LEAGUE["scr"]) / (att + sk + car + PRIOR), "qscr")
        adot = z((q["passing_air_yards"].sum() + PRIOR * LEAGUE["adot"]) / (att + PRIOR), "adot")
        hold = (W_SCR * qscr + W_SK * qsk + W_ADOT * adot - HOLD_MU) / HOLD_SD
        out.update(qsk_z=qsk, qscr_z=qscr, adot_z=adot, hold_z=hold)
        if "def_qbhit_z" in out and "ol_qbhit_allowed_z" in out:
            out["hxd"] = hold * out["def_qbhit_z"]
            out["txp"] = out["hxd"] + out["ol_qbhit_allowed_z"]
            out["mis"] = (hold + out["def_qbhit_z"] + out["ol_qbhit_allowed_z"]) / 1.732
    return out


def tags(f):
    """Shadow tags. Thresholds are the fixed cut-offs tested in CLA-130."""
    out = []
    hold, qsk, dpr = f.get("hold_z"), f.get("qsk_z"), f.get("def_qbhit_z")
    if hold is None:
        return ["NO_QB_HISTORY"]
    if qsk >= 1.0 or hold >= 1.0:
        out.append("OPP_QB_SACK_RISK")        # veto candidate for defender sack-under legs
    if qsk <= -0.5 and hold <= -0.5:
        out.append("OPP_QB_QUICK_CLEAN")      # preferred opponent for sack-under legs
    if hold >= 1.0:
        out.append("QB_SLOW_HOLD_CEIL")       # NO-ceiling shadow on this quarterback
    if dpr is not None and hold >= 0.5 and dpr >= 0.5:
        out.append("SLOW_VS_HEAT")            # audit-only on YES floors for QB and receivers
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weekly", nargs="+", required=True, help="nflverse weekly CSV paths")
    ap.add_argument("--slate", required=True, help="CSV: season,week,game_id,team,opp,qb_id")
    ap.add_argument("--out", required=True, help="output JSONL (shadow only)")
    args = ap.parse_args()
    df = load_weekly(args.weekly)
    tg = team_games(df)
    slate = pd.read_csv(args.slate)
    with open(args.out, "w") as fh:
        for r in slate.itertuples(index=False):
            f = features(df, tg, int(r.season), int(r.week), r.team, r.opp, r.qb_id)
            row = {"sport": "NFL", "game_id": r.game_id, "offence": r.team, "defence": r.opp,
                   "starter_qb_id": r.qb_id, "feature_asof_week": int(r.week) - 1,
                   **{k: (round(float(v), 4) if isinstance(v, float) else v) for k, v in f.items()},
                   "tags": tags(f), "decision_used": False}
            fh.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
