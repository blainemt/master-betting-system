"""CLA-096 re-run: print the structure of one cached NHL box score (read-only) to see which ice-time fields exist."""
import json
import os

D = "research/nhl/cos050_cos051_2026-12-22/phys/box"
fs = sorted(f for f in os.listdir(D) if f.endswith(".json"))
print(len(fs), fs[:2], fs[-1])
j = json.load(open(os.path.join(D, fs[0])))
print(list(j.keys()))
for k in ("id", "gameDate", "gameState", "startTimeUTC"):
    print(k, j.get(k))
pbs = j.get("playerByGameStats") or {}
print(list(pbs.keys()))
for side in pbs:
    for grp in pbs[side]:
        v = pbs[side][grp]
        if v:
            print(side, grp, len(v), v[0])
    break
