#!/usr/bin/env python3
"""CLA-134 prototype: participation-based red-zone snap share (catalog NFL-08).

UNTESTED. The CLA-134 session could not execute Python or read parquet/gzip,
so this file has never been run. Treat it as an executable specification:
check the column names on the first run (see the asserts) before trusting
any output.

Read-only on inputs. Writes one JSONL beside this file. Run from the repo root:

    python3 research/claude_architect/reports/CLA-134_scripts/rz_snap_share_prototype.py

Inputs (2023-2025; nflverse has not published 2026 participation):
    research/nfl_specialist/ns9_cos028/raw/play_by_play_{season}.csv.gz
    research/nfl_specialist/ns9_cos028/raw/pbp_participation_{season}.parquet

Output rows are as-of: every share for game G uses only that team's earlier
games of the same season. Nothing from game G itself enters the row.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

RAW = Path("research/nfl_specialist/ns9_cos028/raw")
OUT = Path("research/claude_architect/reports/CLA-134_scripts/rz_snap_shadow.jsonl")
SEASONS = [2023, 2024, 2025]
WINDOW = 6          # team games in the look-back window
MIN_GAMES = 2       # minimum prior team games before a row is emitted
ZONES = {"rz": 20, "i10": 10, "i5": 5}       # yardline_100 upper bounds
SHRINK = {"rz": 15.0, "i10": 8.0, "i5": 5.0}  # prior weight, in zone plays

PBP_COLS = [
    "game_id", "play_id", "season", "week", "season_type", "posteam",
    "yardline_100", "play_type", "qb_kneel", "qb_spike", "two_point_attempt",
    "rusher_player_id", "receiver_player_id",
]


def load_season(season: int) -> pd.DataFrame:
    """One row per offensive scrimmage play with the on-field offence attached."""
    pbp = pd.read_csv(RAW / f"play_by_play_{season}.csv.gz", usecols=PBP_COLS, low_memory=False)
    keep = (
        pbp.play_type.isin(["run", "pass"])      # sacks and scrambles are "pass"/"run" here
        & (pbp.qb_kneel != 1)
        & (pbp.qb_spike != 1)
        & (pbp.two_point_attempt != 1)
        & pbp.posteam.notna()
        & pbp.yardline_100.notna()
    )
    pbp = pbp[keep].copy()

    part = pd.read_parquet(RAW / f"pbp_participation_{season}.parquet")
    gid = "nflverse_game_id" if "nflverse_game_id" in part.columns else "game_id"
    assert "offense_players" in part.columns, f"offense_players missing: {list(part.columns)[:20]}"
    part = part.rename(columns={gid: "game_id"})[["game_id", "play_id", "offense_players"]]
    part = part.drop_duplicates(["game_id", "play_id"])

    df = pbp.merge(part, on=["game_id", "play_id"], how="left")
    cover = df.offense_players.notna().mean()
    print(f"{season}: {len(df)} plays, participation coverage {cover:.3f}")
    return df


def per_game_counts(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Player and team counts per game: snaps and opportunities, overall and by zone."""
    df = df.copy()
    for z, ymax in ZONES.items():
        df[f"in_{z}"] = (df.yardline_100 <= ymax).astype(int)
    df["all"] = 1

    # Snaps: one row per (play, player on the field). Plays with no participation
    # record are dropped from numerator AND denominator.
    snaps = df[df.offense_players.notna()].copy()
    snaps["gsis_id"] = snaps.offense_players.str.split(";")
    snaps = snaps.explode("gsis_id")
    snaps["gsis_id"] = snaps.gsis_id.str.strip()
    snaps = snaps[snaps.gsis_id.str.len() > 0]
    zone_cols = ["all"] + [f"in_{z}" for z in ZONES]
    key = ["season", "week", "game_id", "posteam"]
    p_snaps = snaps.groupby(key + ["gsis_id"])[zone_cols].sum().add_prefix("snap_").reset_index()
    t_snaps = (
        df[df.offense_players.notna()].groupby(key)[zone_cols].sum().add_prefix("tsnap_").reset_index()
    )

    # Opportunities: carries plus targets (the 2026 stand-in, measured in CLA-134).
    opp = pd.concat([
        df[df.rusher_player_id.notna()].assign(gsis_id=lambda d: d.rusher_player_id),
        df[df.receiver_player_id.notna()].assign(gsis_id=lambda d: d.receiver_player_id),
    ])
    p_opp = opp.groupby(key + ["gsis_id"])[zone_cols].sum().add_prefix("opp_").reset_index()
    t_opp = opp.groupby(key)[zone_cols].sum().add_prefix("topp_").reset_index()

    player = p_snaps.merge(p_opp, on=key + ["gsis_id"], how="outer").fillna(0)
    team = t_snaps.merge(t_opp, on=key, how="outer").fillna(0)
    return player, team


def asof_rows(player: pd.DataFrame, team: pd.DataFrame) -> list[dict]:
    """Strictly-prior window features for every team-game with enough history."""
    rows: list[dict] = []
    for (season, tm), tg in team.groupby(["season", "posteam"]):
        tg = tg.sort_values("week").reset_index(drop=True)
        pl = player[(player.season == season) & (player.posteam == tm)]
        for i in range(MIN_GAMES, len(tg)):
            target = tg.iloc[i]
            hist = tg.iloc[max(0, i - WINDOW):i]
            assert (hist.week < target.week).all()          # point-in-time guard
            tsum = hist.drop(columns=["season", "week", "game_id", "posteam"]).sum()
            psum = (
                pl[pl.game_id.isin(hist.game_id)]
                .drop(columns=["season", "week", "game_id", "posteam"])
                .groupby("gsis_id").sum()
            )
            for gsis_id, p in psum.iterrows():
                game_snap_share = p.snap_all / tsum.tsnap_all if tsum.tsnap_all else None
                overall_opp_share = p.opp_all / tsum.topp_all if tsum.topp_all else None
                row = {
                    "src": "participation",
                    "season": int(season), "week": int(target.week),
                    "game_id": target.game_id, "team": tm, "gsis_id": gsis_id,
                    "window_games": int(len(hist)),
                    "game_snap_share": game_snap_share,
                    "overall_opp_share": overall_opp_share,
                }
                for z in ZONES:
                    tz_snap, tz_opp = tsum[f"tsnap_in_{z}"], tsum[f"topp_in_{z}"]
                    k = SHRINK[z]
                    row[f"{z}_team_snaps"] = float(tz_snap)
                    row[f"{z}_snaps"] = float(p[f"snap_in_{z}"])
                    if game_snap_share is not None:
                        share = (p[f"snap_in_{z}"] + k * game_snap_share) / (tz_snap + k)
                        row[f"{z}_snap_share"] = share
                        row[f"{z}_snap_tilt"] = share - game_snap_share
                    if overall_opp_share is not None:
                        oshare = (p[f"opp_in_{z}"] + k * overall_opp_share) / (tz_opp + k)
                        row[f"{z}_opp_share"] = oshare
                        row[f"{z}_opp_tilt"] = oshare - overall_opp_share
                rows.append(row)
    return rows


def main() -> None:
    players, teams = [], []
    for season in SEASONS:
        p, t = per_game_counts(load_season(season))
        players.append(p)
        teams.append(t)
    rows = asof_rows(pd.concat(players), pd.concat(teams))
    with OUT.open("w") as fh:
        for r in rows:
            fh.write(json.dumps(r, default=float) + "\n")
    print(f"wrote {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main()
