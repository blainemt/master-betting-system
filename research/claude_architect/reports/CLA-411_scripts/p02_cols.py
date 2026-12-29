"""CLA-411 p02: column check for 2026 NFL files (read-only)."""
import csv, gzip, collections
B = "/workspace/master-betting/data/_guardian_backfill/2026-12-26/nfl/"
with gzip.open(B + "play_by_play_2026.csv.gz", "rt") as f:
    r = csv.reader(f)
    h = next(r)
    print(len(h))
    want = [c for c in h if any(k in c for k in ("scramble", "man_zone", "coverage", "dropback", "week", "game_id", "passer", "rusher", "posteam", "defteam", "season_type", "pass_attempt", "sack", "rushing_yards", "game_date"))]
    print(want)
    wk = collections.Counter()
    for row in r:
        d = dict(zip(h, row))
        wk[(d.get("week"), d.get("season_type"))] += 1
    print(sorted(wk.items(), key=lambda x: int(x[0][0] or 0)))
for fn in ("nfl_games.csv", "roster_weekly_2026.csv", "nfl_week_2026.csv"):
    with open(B + fn) as f:
        h = next(csv.reader(f))
        print(fn, h[:70])
