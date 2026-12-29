#!/usr/bin/env python3
"""CLA-132 prototype: QB scramble rate vs man coverage (research / shadow only).

STATUS: NOT EXECUTED. The CLA-132 runner refused Python and DuckDB, so this file
has never been run. Every number in the CLA-132 report came from the jq programs
in README.md, not from this file. Treat column names as "per the nflverse data
dictionary cited in research/discovery/niche_micro_stats_catalog.md (NFL-06)"
and assert them on first run.

Two builders:
  build_exact()  true man/zone split. Needs play-by-play + participation labels.
                 Participation is published after the season (2026 returned 404),
                 so man tendencies are PRIOR-SEASON only and rows carry
                 vintage_safe = False for any same-season label.
  build_twin()   label-free twin used in the CLA-132 walk-forward:
                 scrambles = team qb_dropback - pass attempts - sacks.

Nothing here opens a SQLite database, places a bet, or writes outside the
directory passed as --out.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

LEAGUE_SCR = 0.05        # league scrambles per dropback, fixed prior
K_QB = 100               # prior dropbacks for the QB rate
K_DEF = 10               # prior expected scrambles for the defence index
WINDOW = 8               # games
MIN_GAMES = 4
ZS_MEAN, ZS_SD = 0.0507, 0.0214
ZO_MEAN, ZO_SD = 1.0, 0.1765

# All-data ladder coefficients from CLA-132 (fold S=2027 in wf2.jsonl).
# Order: 1, lr, lr^2, lm, c8, lk, lr*lk
B0 = [-0.698, -0.707, -0.054, -0.472, 1.344, -0.959, -0.422]


def ladder_p(k: float, ry8: float, rymd: float, car8: float) -> float:
    """Base P(QB rushing yards >= k). No scramble or coverage term: CLA-132 rejected them."""
    lr = math.log((k + 3) / (max(ry8, 0.0) + 3))
    lm = math.log((k + 3) / (max(rymd, 0.0) + 3))
    lk = math.log(k / 25)
    c8 = math.log(1 + car8) - 1.45
    v = [1.0, lr, lr * lr, lm, c8, lk, lr * lk]
    z = sum(b * x for b, x in zip(B0, v))
    return 1.0 / (1.0 + math.exp(-z))


def build_exact(pbp_glob: str, part_glob: str):
    """Exact NFL-06 feature. Returns a DuckDB relation, one row per QB-game.

    qb_scr_man_prev / qb_scr_zone_prev : QB scrambles per dropback vs man / zone, PRIOR season
    def_man_rate_prev                  : defence man share of labelled dropbacks, PRIOR season
    lg_ratio_prev                      : league (scramble rate vs man) / (scramble rate vs zone), PRIOR season
    """
    import duckdb  # imported here so the twin builder works without it

    con = duckdb.connect(":memory:")  # in-memory only; never a file database
    con.execute(f"""
        create view pbp as
        select game_id, play_id, season, week, season_type, posteam, defteam,
               coalesce(passer_id, passer_player_id, rusher_player_id) as qb_id,
               cast(qb_dropback as int) as db, cast(qb_scramble as int) as scr
        from read_csv_auto('{pbp_glob}', union_by_name=true)
        where qb_dropback = 1
    """)
    con.execute(f"""
        create view part as
        select nflverse_game_id as game_id, play_id, defense_man_zone_type as mz
        from read_parquet('{part_glob}', union_by_name=true)
    """)
    con.execute("""
        create view lab as
        select p.*, case when mz like 'MAN%' then 1 when mz like 'ZONE%' then 0 end as man
        from pbp p left join part using (game_id, play_id)
    """)
    return con.sql("""
        with qb as (
            select season, qb_id,
                   sum(scr) filter (where man = 1) * 1.0 / nullif(sum(db) filter (where man = 1), 0) as scr_man,
                   sum(scr) filter (where man = 0) * 1.0 / nullif(sum(db) filter (where man = 0), 0) as scr_zone,
                   sum(db) filter (where man = 1) as db_man, sum(db) filter (where man = 0) as db_zone
            from lab group by 1, 2),
        df as (
            select season, defteam,
                   avg(man) as man_rate, count(man) as n_lab
            from lab group by 1, 2),
        lg as (
            select season,
                   (sum(scr) filter (where man = 1) * 1.0 / sum(db) filter (where man = 1)) /
                   (sum(scr) filter (where man = 0) * 1.0 / sum(db) filter (where man = 0)) as ratio,
                   avg(man) as man_rate
            from lab group by 1),
        g as (select distinct season, week, game_id, posteam, defteam, qb_id from pbp)
        select g.*, qb.scr_man as qb_scr_man_prev, qb.scr_zone as qb_scr_zone_prev,
               qb.db_man as qb_db_man_prev, qb.db_zone as qb_db_zone_prev,
               df.man_rate as def_man_rate_prev, df.n_lab as def_n_lab_prev,
               lg.ratio as lg_ratio_prev, lg.man_rate as lg_man_rate_prev,
               false as vintage_safe_same_season
        from g
        left join qb on qb.season = g.season - 1 and qb.qb_id = g.qb_id
        left join df on df.season = g.season - 1 and df.defteam = g.defteam
        left join lg on lg.season = g.season - 1
    """)


def man_multiplier(def_man_prev, lg_man_prev, lg_ratio_prev):
    """Expected scramble-rate multiplier from the opponent's prior-season man share.

    rate ~ zone_rate * (1 - m + m * ratio); divide by the same expression at the league man share.
    Returns 1.0 when any input is missing (keep missing as missing upstream).
    """
    if None in (def_man_prev, lg_man_prev, lg_ratio_prev):
        return 1.0
    num = 1 - def_man_prev + def_man_prev * lg_ratio_prev
    den = 1 - lg_man_prev + lg_man_prev * lg_ratio_prev
    return num / den if den > 0 else 1.0


def build_twin(week_csvs: list[str], pbp_teams_csv: str):
    """Label-free twin. Returns a pandas frame, one row per QB start, strictly prior features."""
    import pandas as pd

    wk = pd.concat([pd.read_csv(p, low_memory=False) for p in week_csvs], ignore_index=True)
    wk = wk[["player_id", "player_display_name", "position", "season", "week", "game_id", "team",
             "opponent_team", "attempts", "sacks_suffered", "passing_yards", "carries", "rushing_yards"]].fillna(0)
    pt = pd.read_csv(pbp_teams_csv)[["game_id", "posteam", "qb_dropback"]]
    tg = wk.groupby(["game_id", "team"], as_index=False)[["attempts", "sacks_suffered"]].sum()
    tg = tg.merge(pt, left_on=["game_id", "team"], right_on=["game_id", "posteam"], how="inner")
    tg["raw"] = tg["qb_dropback"] - tg["attempts"] - tg["sacks_suffered"]
    tg["scr_t"] = tg["raw"].clip(lower=0)
    qb = wk[wk["position"] == "QB"].merge(
        tg[["game_id", "team", "attempts", "sacks_suffered", "scr_t", "qb_dropback"]],
        on=["game_id", "team"], suffixes=("", "_tm"))
    den = (qb["attempts_tm"] + qb["sacks_suffered_tm"]).replace(0, 1)
    qb["sh"] = (qb["attempts"] + qb["sacks_suffered"]) / den
    qb["scr"] = qb["scr_t"] * qb["sh"]
    qb["db"] = qb["attempts"] + qb["sacks_suffered"] + qb["scr"]
    qb["t"] = qb["season"] * 100 + qb["week"]
    qb = qb.sort_values("t")

    rows = []
    hist = qb[qb["attempts"] + qb["sacks_suffered"] >= 10]
    for r in qb[(qb["attempts"] >= 10) & (qb["sh"] >= 0.75)].itertuples():
        h = hist[(hist["player_id"] == r.player_id) & (hist["t"] < r.t) & (hist["season"] >= r.season - 1)].tail(WINDOW)
        if len(h) < MIN_GAMES:
            continue
        sr8 = (h["scr"].sum() + K_QB * LEAGUE_SCR) / (h["db"].sum() + K_QB)
        rows.append({"player_id": r.player_id, "game_id": r.game_id, "season": r.season, "week": r.week,
                     "team": r.team, "opp": r.opponent_team, "t": r.t, "sr8": sr8,
                     "db8": h["db"].mean(), "ry8": h["rushing_yards"].mean(),
                     "rymd": h["rushing_yards"].median(), "car8": h["carries"].mean(),
                     "ry": r.rushing_yards, "tm_db": r.qb_dropback, "tm_scr": r.scr_t})
    f = pd.DataFrame(rows)
    # opponent-adjusted defence index: scrambles allowed / expected from the opposing starter's own as-of rate
    f["ex"] = f["tm_db"] * f["sr8"]
    out = []
    for r in f.itertuples():
        d = f[(f["opp"] == r.opp) & (f["t"] < r.t) & (f["season"] >= r.season - 1)].tail(WINDOW)
        oadj = (d["tm_scr"].sum() + K_DEF) / (d["ex"].sum() + K_DEF) if len(d) >= MIN_GAMES else None
        out.append(oadj)
    f["oadj8"] = out
    f["zs"] = (f["sr8"] - ZS_MEAN) / ZS_SD
    f["zo"] = (f["oadj8"].fillna(1.0) - ZO_MEAN) / ZO_SD
    return f


def shadow_row(feat: dict, rung: int, side: str, ask: float | None, asof_utc: str) -> dict:
    """One shadow line per candidate QB rushing leg. Display and audit only; never changes a probability."""
    p_yes = ladder_p(rung, feat["ry8"], feat["rymd"], feat["car8"])
    return {
        "schema": "cla132_qb_scramble_shadow_v1",
        "asof_utc": asof_utc,
        "game_id": feat["game_id"], "player_id": feat["player_id"], "team": feat["team"], "opp": feat["opp"],
        "market": "qb_rush_yds", "rung": rung, "side": side,
        "p_base": p_yes if side == "yes" else 1 - p_yes,
        "ask": ask,
        "sr8": feat["sr8"], "zs": feat["zs"], "oadj8": feat.get("oadj8"), "zo": feat["zo"],
        "def_man_rate_prev": feat.get("def_man_rate_prev"),      # null until labels are loaded
        "man_multiplier": feat.get("man_multiplier"),            # null until labels are loaded
        "scramble_source": "twin_dropback_identity",
        "vintage_safe": True,
        "flag_high_scrambler": bool(feat["sr8"] >= 0.0574),
        "flag_low_rung_no_ceiling": bool(side == "no" and rung < 50),
        "p_adjustment": 0.0,                                     # frozen at zero by the CLA-132 verdict
        "outcome": None, "graded_utc": None,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--week-csv", nargs="+", required=True)
    ap.add_argument("--pbp-teams", required=True)
    ap.add_argument("--out", required=True, help="JSONL path under research/claude_architect/reports/")
    ap.add_argument("--asof-utc", required=True)
    a = ap.parse_args()
    f = build_twin(a.week_csv, a.pbp_teams)
    latest = f[f["t"] == f["t"].max()]
    with Path(a.out).open("w") as fh:
        for feat in latest.to_dict("records"):
            for rung in (10, 15, 20, 25, 30, 40, 50, 60):
                for side in ("yes", "no"):
                    fh.write(json.dumps(shadow_row(feat, rung, side, None, a.asof_utc)) + "\n")


if __name__ == "__main__":
    main()
