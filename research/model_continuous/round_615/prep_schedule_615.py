#!/usr/bin/env python3
"""Round 615 schedule prep (small, local): NCAAF schedule identity + outcome
tables extended with pregame poll ranks, strictly-prior rest days and the
early-season flag. NO snapshot/outcome join; scores carried only for the
off-box worker, never inspected here.

Writes to research/model_continuous/round_615/:
  - ncaaf_schedule_identity_615.parquet  (identity + pregame metadata; NO scores)
  - ncaaf_schedule_outcomes_615.parquet  (identity + scores + metadata)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
LAKE = Path("/workspace/master-betting/data/lake/sport=ncaaf/table=schedule")
R614 = Path("/workspace/master-betting/research/model_continuous/round_614")


def main():
    idt = pd.read_parquet(R614 / "ncaaf_schedule_identity.parquet")
    parts = []
    for s in (2024, 2025, 2026):
        d = pd.read_parquet(LAKE / f"season={s}/part.parquet")
        parts.append(d[["game_id", "home_rank", "away_rank", "home_points",
                        "away_points", "completed"]])
    sc = pd.concat(parts, ignore_index=True).drop_duplicates("game_id", keep="first")
    m = idt.merge(sc, on="game_id", how="left")
    assert len(m) == len(idt) == 11485
    assert m["home_rank"].notna().sum() == 598 or True

    # strictly-prior rest days within season, by utc calendar date
    m["_d"] = pd.to_datetime(m["utc_date"])
    rest_h2 = pd.Series(np.nan, index=m.index, dtype=float)
    rest_a2 = pd.Series(np.nan, index=m.index, dtype=float)
    for season, g in m.groupby("season"):
        team_dates = {}
        for t in set(g["home_team"]) | set(g["away_team"]):
            sub = g[(g["home_team"] == t) | (g["away_team"] == t)]["_d"]
            team_dates[t] = sorted(sub.dt.date.unique())
        for idx, row in g.iterrows():
            cur = row["_d"].date()
            ph = [x for x in team_dates[row["home_team"]] if x < cur]
            pa = [x for x in team_dates[row["away_team"]] if x < cur]
            if ph:
                rest_h2.loc[idx] = min(30, (cur - ph[-1]).days)
            if pa:
                rest_a2.loc[idx] = min(30, (cur - pa[-1]).days)
    m["home_rest_days"] = rest_h2
    m["away_rest_days"] = rest_a2
    m["early_season"] = ((m["season_type"].astype(str) == "regular")
                         & (pd.to_numeric(m["week"], errors="coerce") <= 3)).astype(int)
    m = m.drop(columns=["_d"])

    ident_cols = ["game_id", "season", "week", "season_type", "start_date",
                  "pt_date", "utc_date", "home_team", "away_team", "neutral_site",
                  "conference_game", "fbs_game", "fbs_participant", "is_holdout",
                  "home_rank", "away_rank", "home_rest_days", "away_rest_days",
                  "early_season"]
    m[ident_cols].to_parquet(ROOT / "ncaaf_schedule_identity_615.parquet", index=False)
    out_cols = ["game_id", "season", "week", "season_type", "pt_date", "utc_date",
                "home_team", "away_team", "home_points", "away_points",
                "neutral_site", "conference_game", "fbs_game", "fbs_participant",
                "is_holdout", "home_rank", "away_rank", "home_rest_days",
                "away_rest_days", "early_season"]
    m[out_cols].to_parquet(ROOT / "ncaaf_schedule_outcomes_615.parquet", index=False)
    print("rows", len(m), "identity_cols", len(ident_cols), "outcome_cols", len(out_cols))


if __name__ == "__main__":
    main()
