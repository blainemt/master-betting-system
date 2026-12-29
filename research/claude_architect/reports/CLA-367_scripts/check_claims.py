"""Spot checks for statements made in the report narrative. Prints only."""
import collections
import csv
import os

import cla367_lib as L

HERE = os.path.dirname(os.path.abspath(__file__))
rows = L.load()
pl, stats = L.add_flags(rows)
known = L.team_codes(rows)

# 1. unparsed NFL game codes
seen = set()
for r in rows:
    if r["sport"] == "NFL" and r["date"] >= "2026-09-27" and r["game"] not in seen:
        seen.add(r["game"])
        if not L.game_teams(r["game"], known["NFL"]):
            print("unparsed NFL game:", r["game"])
print("NFL known teams:", len(known["NFL"]))

# 2. share of zero-count legs that are warm-up legs (team has fewer than 3 earlier dates)
for pop in ("player_yes", "player_no"):
    z = [r for r in pl if r["leg_type"] == pop and r["split"] != "train" and r["cnt_team_any"] == 0]
    w = [r for r in z if r["n_team_prev"] < 3]
    f = [r for r in z if r["n_team_prev"] == 0]
    print(pop, "count=0 legs", len(z), "warm-up", len(w), "share %.3f" % (len(w) / len(z)),
          "first team date", len(f), "share %.3f" % (len(f) / len(z)))

# 3. number of sport x family x band cells in the D1 ledger
led = list(csv.DictReader(open(os.path.join(HERE, "out", "ledger.csv"))))
for tag in ("yes", "no"):
    ids = set(r["variant"] for r in led if r["variant"].startswith("D1.%s." % tag)
              and r["variant"].count("|") == 2 and "band=" in r["variant"])
    print("D1", tag, "sport x family x band cells:", len(ids))
    big = [(r["variant"], r["split"], r["n_locked"], r["t_profit_locked"]) for r in led
           if r["variant"] in ids and r["t_profit_locked"] not in ("", "nan")
           and abs(float(r["t_profit_locked"])) >= 2 and int(r["n_locked"]) >= 30]
    print("   locked |t|>=2 with n>=30:", big)

# 4. calendar dates absent inside each sport's player-leg range
import datetime
for s in ("NBA", "NHL"):
    ds = sorted(set(r["date"] for r in pl if r["sport"] == s))
    d0 = datetime.date.fromisoformat(ds[0])
    d1 = datetime.date.fromisoformat(ds[-1])
    miss = []
    d = d0
    while d <= d1:
        if d.isoformat() not in ds:
            miss.append(d.isoformat()[5:])
        d += datetime.timedelta(days=1)
    print(s, "dates", len(ds), "absent inside range:", miss)

# 5. player legs before 2026-09-27
print("player legs before 2026-09-27:", sum(1 for r in pl if r["date"] < "2026-09-27"))
print("role-locked legs in train:", sum(r["D1"] for r in pl if r["split"] == "train"))
print("D7 yes", sum(r["D7"] for r in pl if r["leg_type"] == "player_yes"),
      "D1 yes", sum(r["D1"] for r in pl if r["leg_type"] == "player_yes"),
      "both", sum(1 for r in pl if r["leg_type"] == "player_yes" and r["D1"] and r["D7"]))
