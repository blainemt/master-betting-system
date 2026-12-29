"""CLA-411 p13: per-game check for a few mobile QBs: weekly carries/yards vs pbp scramble rows and designed rows (read-only)."""
import csv, gzip, collections
B = "/workspace/master-betting/data/_guardian_backfill/2026-12-26/nfl/"
WANT = ("Lamar Jackson", "Jalen Hurts", "Josh Allen", "Jayden Daniels", "Justin Fields", "Jared Goff")
wk = {}
for r in csv.DictReader(open(B + "nfl_week_2026.csv")):
    if r["player_display_name"] in WANT:
        wk[(r["game_id"], r["player_id"])] = (r["player_display_name"], r["carries"], r["rushing_yards"], r["attempts"])
pids = set(k[1] for k in wk)
c = collections.defaultdict(collections.Counter)
scr_fields = collections.Counter()
with gzip.open(B + "play_by_play_2026.csv.gz", "rt") as f:
    for p in csv.DictReader(f):
        if p["qb_scramble"] == "1":
            scr_fields[(p["play_type"], bool(p["rusher_id"]), bool(p["passer_id"]), bool(p["rusher_player_id"]))] += 1
        ids = set([p["rusher_id"], p["passer_id"], p["rusher_player_id"], p["passer_player_id"]]) & pids
        if not ids:
            continue
        pid = ids.pop()
        key = (p["game_id"], pid)
        if p["qb_scramble"] == "1":
            c[key]["scr"] += 1
            c[key]["scr_yds"] += float(p["rushing_yards"] or 0)
        elif p["play_type"] == "run" and (p["rusher_id"] == pid or p["rusher_player_id"] == pid):
            c[key]["run"] += 1
            c[key]["run_yds"] += float(p["rushing_yards"] or 0)
print("scramble row fields (play_type, rusher_id, passer_id, rusher_player_id):", scr_fields)
for key, v in sorted(wk.items(), key=lambda kv: (kv[1][0], kv[0][0]))[:60]:
    print(v[0], key[0], "weekly car/yds/att", v[1], v[2], v[3], "pbp", dict(c.get(key, {})))
