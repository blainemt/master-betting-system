"""Structural check of calendars and role-lock flags. Prints NO outcome statistics."""
import collections

import cla367_lib as L

rows = L.load()
pl, stats = L.add_flags(rows)
print("parse stats (sport, n teams parsed) -> games:", sorted(stats.items()))
td, sd, od, _ = L.build_calendars(rows)
for s in ["NBA", "NFL", "NHL"]:
    ts = [k for k in td if k[0] == s]
    lens = sorted(len(td[k]) for k in ts)
    print(s, "teams", len(ts), "sport dates", len(sd[s]), "team dates min/med/max",
          lens[0], lens[len(ts) // 2], lens[-1])
    print("  teams:", sorted(k[1] for k in ts))
c = collections.Counter((r["leg_type"], r["sport"], r["split"], r["D1"]) for r in pl)
for k in sorted(c):
    print(k, c[k])
print("cnt_team_any:", sorted(collections.Counter(
    (r["leg_type"], r["sport"], r["cnt_team_any"]) for r in pl).items()))
for D in ["D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8"]:
    print(D, dict((lt, sum(r[D] for r in pl if r["leg_type"] == lt)) for lt in ["player_yes", "player_no"]))
print("full-window eligible (leg_type, sport, n_team_prev>=5, D1):")
for k, v in sorted(collections.Counter(
        (r["leg_type"], r["sport"], r["n_team_prev"] >= 5, r["D1"]) for r in pl).items()):
    print("  ", k, v)
c = collections.Counter((r["sport"], r["player"], r["date"], r["stat_family"], r["leg_type"]) for r in pl)
print("player-date-family-type groups", len(c), "with >1 leg", sum(1 for v in c.values() if v > 1),
      "max", max(c.values()))
print(collections.Counter(r["kalshi_ticker"].split("-")[0] for r in pl))
print("NFL KC dates", td.get(("NFL", "KC")))
print("NBA LAL dates", td.get(("NBA", "LAL")))
print("NFL sport dates", sd["NFL"])
print("NBA sport dates", sd["NBA"])
print("NHL sport dates", sd["NHL"])
