#!/usr/bin/env python3
"""Build a slim sportsbook player-prop table from the Odds API event-odds parquet.

Read-only. Opens parquet files only (no database, no network).

Usage:
    python3 build_book_props.py <event_odds_dir> <sport> <out.jsonl>

One output row per (event, kind, market family, player, rung N) where rung N
means "stat >= N" (book "Over N-0.5"):
    ev, kind (open|close), snap (epoch of the snapshot), tip (epoch),
    home, away, fam (points|rebounds|assists|threes|sog|goals),
    player, n (int rung), books: {book: {"o": american_over, "u": american_under or null,
                                         "alt": bool (from an *_alternate market)}}
"""
import glob
import json
import os
import sys
from datetime import datetime, timezone

import pandas as pd

FAM = {
    "player_points": "points", "player_points_alternate": "points",
    "player_rebounds": "rebounds", "player_rebounds_alternate": "rebounds",
    "player_assists": "assists", "player_assists_alternate": "assists",
    "player_threes": "threes", "player_threes_alternate": "threes",
    "player_shots_on_goal": "sog", "player_shots_on_goal_alternate": "sog",
    "player_goals": "goals", "player_goals_alternate": "goals",
}


def ep(s):
    return int(datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp())


def main():
    base, sport, out = sys.argv[1], sys.argv[2], sys.argv[3]
    n_rows = 0
    stats = {"files": 0, "events": set(), "min_tip": None, "max_tip": None}
    with open(out, "w") as fo:
        for kind in ("open", "close"):
            files = sorted(glob.glob(os.path.join(base, "sport=%s" % sport, "kind=%s" % kind, "*.parquet")))
            for f in files:
                df = pd.read_parquet(f)
                df = df[df["market"].isin(list(FAM))]
                if df.empty:
                    continue
                stats["files"] += 1
                # NHL player_points lives in FAM as "points" too (same key).
                df = df.assign(fam=df["market"].map(FAM), alt=df["market"].str.endswith("_alternate"))
                # Odds API convention for props: outcome = Over/Under, player = description.
                # Some harvests store the player in `outcome` and the side elsewhere; guard it.
                side = df["outcome"].astype(str)
                ok = side.isin(["Over", "Under"])
                df = df[ok]
                if df.empty:
                    continue
                r0 = df.iloc[0]
                tip = ep(r0["commence_time"])
                stats["events"].add(r0["event_id"])
                stats["min_tip"] = tip if stats["min_tip"] is None else min(stats["min_tip"], tip)
                stats["max_tip"] = tip if stats["max_tip"] is None else max(stats["max_tip"], tip)
                for (fam, player, point), g in df.groupby(["fam", "player", "point"]):
                    n = point + 0.5
                    if abs(n - round(n)) > 1e-6:
                        continue  # whole-number lines cannot be mapped to an N+ rung
                    books = {}
                    for _, r in g.iterrows():
                        b = books.setdefault(r["bookmaker"], {"o": None, "u": None, "alt": bool(r["alt"]),
                                                               "lu": r["market_last_update"]})
                        # prefer the main (two-way) market when a book lists the same point in both
                        if r["outcome"] == "Over":
                            if b["o"] is None or not r["alt"]:
                                b["o"] = float(r["price"])
                                b["alt"] = bool(r["alt"]) and b["u"] is None
                        else:
                            b["u"] = float(r["price"])
                            b["alt"] = False
                    fo.write(json.dumps({
                        "ev": r0["event_id"], "kind": kind, "snap": ep(r0["snapshot_ts"]), "tip": tip,
                        "home": r0["home_team"], "away": r0["away_team"], "fam": fam,
                        "player": player, "n": int(round(n)), "books": books}) + "\n")
                    n_rows += 1
    print(json.dumps({"rows": n_rows, "files_with_props": stats["files"], "events": len(stats["events"]),
                      "first_tip_utc": datetime.fromtimestamp(stats["min_tip"], timezone.utc).isoformat() if stats["min_tip"] else None,
                      "last_tip_utc": datetime.fromtimestamp(stats["max_tip"], timezone.utc).isoformat() if stats["max_tip"] else None}))


if __name__ == "__main__":
    main()
