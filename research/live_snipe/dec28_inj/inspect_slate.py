#!/usr/bin/env python3
import json, re, sys
from pathlib import Path

D = Path("/workspace/master-betting/research/live_snipe/dec28_inj")
pool = json.load(open(D / "prewarm/latest_pool.json"))
legs = pool["legs"] if isinstance(pool, dict) else pool
print("POOL TOTAL:", len(legs))
by_sport, by_phase, games = {}, {}, {}
for l in legs:
    by_sport[l["sport"]] = by_sport.get(l["sport"], 0) + 1
    by_phase[l.get("phase")] = by_phase.get(l.get("phase"), 0) + 1
    g = f"{l['sport']}:{l['game_key']}:{l.get('phase')}"
    games[g] = games.get(g, 0) + 1
print("BY_SPORT:", by_sport)
print("BY_PHASE:", by_phase)
print("GAMES:")
for k in sorted(games):
    print(" ", k, games[k])

# DailyFaceoff
html = open(D / "df_goalies.html").read()
m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.S)
print("\n=== DAILYFACEOFF GOALIES ===")
if m:
    nd = json.loads(m.group(1))
    data = nd.get("props", {}).get("pageProps", {}).get("data", [])
    for g in data:
        print(f"  {g.get('awayTeamSlug')}@{g.get('homeTeamSlug')} ({g.get('dateGmt')}): AWAY={g.get('awayGoalieName')} [{g.get('awayNewsStrengthName')}] | HOME={g.get('homeGoalieName')} [{g.get('homeNewsStrengthName')}]")
else:
    print("  No __NEXT_DATA__")

# NBA 6:15 PM ET PDF
txt = open(D / "nba_615pm.txt").read()
print("\n=== NBA 6:15 PM ET PDF (all non-G-League / today games) ===")
for line in txt.splitlines():
    if line.strip():
        print(line)
