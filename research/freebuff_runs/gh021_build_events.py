#!/usr/bin/env python3
"""GH-021: build first-seen NBA injury/roster event table from gh011 official-report snapshots.

Read-only inputs:
  research/freebuff_runs/gh011_work/gh011_injury_snapshots.parquet (NBA official injury-report
  editions, report_utc = PDF publication time; game_date already = America/New_York ET date,
  verified: tip_utc -> ET date == game_date for 100% of 2,368 game rows).

Outputs (research/freebuff_runs/gh021_work/):
  events.parquet         one row per first-seen status event (player x game)
  events_summary.json    counts by season/transition

Event definition (pre-registered):
  For each (player_norm, game ET date) sort report editions by report_utc.
  prev = status of the previous observed edition (None if the player-game is not in the
  previous edition). Emit an event when new_status != prev_status.
  transition classes:
    first_seen_listing   prev is None (player-game first appears in the report)
    to_out               prev != 'Out' and new == 'Out'
    to_doubtful          new == 'Doubtful' and prev != 'Doubtful'
    to_questionable      new == 'Questionable' and prev not in ('Questionable',)
    to_probable          new == 'Probable' and prev != 'Probable'
    to_available         new == 'Available' and prev != 'Available'
    other                any other change
  Leakage rule: event_utc = report_utc of the edition where the status is first observed;
  every pre-event price anchor must be strictly < event_utc.
"""
import json
import os
import re
import datetime as dt
from zoneinfo import ZoneInfo

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "gh011_work", "gh011_injury_snapshots.parquet")
OUTDIR = os.path.join(HERE, "gh021_work")
ET = ZoneInfo("America/New_York")

SUFFIX = re.compile(r"\b(jr|sr|ii|iii|iv|v)\b\.?", re.I)


def norm_player(s: str) -> str:
    """'Porter Jr., Michael' / 'Michael Porter Jr.' -> 'michaelporterjr' key."""
    if not isinstance(s, str):
        return ""
    t = s.strip()
    if "," in t:
        last, first = t.split(",", 1)
        t = f"{first.strip()} {last.strip()}"
    t = SUFFIX.sub("", t)
    t = re.sub(r"[^A-Za-z]", "", t).lower()
    return t


def season_of(d: str) -> str:
    y, m, _ = d.split("-")
    y, m = int(y), int(m)
    return f"{y}-{str(y + 1)[2:]}" if m >= 8 else f"{y - 1}-{str(y)[2:]}"


def main() -> None:
    os.makedirs(OUTDIR, exist_ok=True)
    df = pd.read_parquet(SRC)
    df["player_norm"] = df["player"].map(norm_player)
    df["event_utc"] = pd.to_datetime(df["report_utc"], utc=True)
    df = df.sort_values(["player_norm", "game_date", "event_utc"], kind="mergesort")
    df = df.drop_duplicates(["player_norm", "game_date", "event_utc", "status"])

    prev_status = df.groupby(["player_norm", "game_date"], sort=False)["status"].shift(1)
    prev_seen = df.groupby(["player_norm", "game_date"], sort=False)["event_utc"].shift(1)
    prior_n = df.groupby(["player_norm", "game_date"], sort=False).cumcount()
    changed = (df["status"] != prev_status)

    ev = df[changed].copy()
    ev["prev_status"] = prev_status[changed].values
    ev["prev_seen_utc"] = prev_seen[changed].values
    ev["prior_editions"] = prior_n[changed].values

    def cls(row):
        p, n = row["prev_status"], row["status"]
        if pd.isna(p):
            return "first_seen_listing"
        if n == "Out" and p != "Out":
            return "to_out"
        if n == "Doubtful" and p != "Doubtful":
            return "to_doubtful"
        if n == "Questionable" and p != "Questionable":
            return "to_questionable"
        if n == "Probable" and p != "Probable":
            return "to_probable"
        if n == "Material" and p != "Material":
            return "to_material"
        if n == "Available" and p != "Available":
            return "to_available"
        return "other"

    ev["transition"] = ev.apply(cls, axis=1)
    ev["tip_utc"] = pd.to_datetime(ev["tip_utc"], utc=True)
    ev["minutes_to_tip"] = (ev["tip_utc"] - ev["event_utc"]).dt.total_seconds() / 60.0
    # exclude events at/after tip (post-start) and events with no pre-tip room
    ev = ev[ev["minutes_to_tip"] > 0].copy()
    ev["season"] = ev["game_date"].map(season_of)
    ev["et_date"] = ev["game_date"]  # already America/New_York slate date (verified)
    ev["event_id"] = (
        "ev_" + ev["player_norm"] + "_" + ev["game_date"] + "_" +
        ev["event_utc"].dt.strftime("%Y%m%dT%H%M%SZ")
    )
    keep = [
        "event_id", "player_norm", "player", "team", "matchup", "game_date", "et_date",
        "tip_utc", "event_utc", "prev_status", "prev_seen_utc", "status", "transition",
        "season", "minutes_to_tip", "slot", "fetch_date",
    ]
    ev = ev[keep].reset_index(drop=True)
    ev.to_parquet(os.path.join(OUTDIR, "events.parquet"), index=False)

    summ = {
        "n_events": int(len(ev)),
        "n_players": int(ev["player_norm"].nunique()),
        "n_games": int(ev["game_date"].nunique()),
        "date_min": str(ev["game_date"].min()),
        "date_max": str(ev["game_date"].max()),
        "by_season": ev.groupby("season").size().to_dict(),
        "by_transition": ev.groupby("transition").size().to_dict(),
        "by_season_transition": ev.groupby(["season", "transition"]).size().unstack(0).fillna(0).astype(int).to_dict(),
        "minutes_to_tip": {
            "p10": float(ev["minutes_to_tip"].quantile(0.10)),
            "p50": float(ev["minutes_to_tip"].quantile(0.50)),
            "p90": float(ev["minutes_to_tip"].quantile(0.90)),
        },
    }
    with open(os.path.join(OUTDIR, "events_summary.json"), "w") as fh:
        json.dump(summ, fh, indent=2, default=str)
    print(json.dumps(summ, indent=2, default=str))


if __name__ == "__main__":
    main()
