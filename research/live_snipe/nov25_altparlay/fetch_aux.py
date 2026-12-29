#!/usr/bin/env python3
"""Refresh MVE collection and ESPN injury lists. Public GETs only."""
import json, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
now = datetime.now(PT).isoformat()

def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

# MVE collection
mve = get("https://api.elections.kalshi.com/trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R")
mc = mve.get("multivariate_contract") or mve
json.dump(mc, open("mve_collection.json", "w"))
ticks = mc.get("associated_event_tickers") or []
nov = [t for t in ticks if ("25NOV25" in t or "26NOV25" in t)]
print("MVE-R nov25 events", len(nov), "total associated", len(ticks), flush=True)

# ESPN injuries
for sport, path in (("nfl", "football/nfl"),("nba","basketball/nba"),("nhl","hockey/nhl")):
    url = f"https://site.api.espn.com/apis/site/v2/sports/{path}/injuries"
    data = get(url)
    json.dump({"captured_at_pt": now, "url": url, "data": data}, open(f"espn_injuries_{sport}.json", "w"))
    teams = data.get("injuries") or data.get("items") or []
    # ESPN format is typically a list of team groups
    n = 0
    if isinstance(data, dict):
        teams = data.get("injuries") or data.get("items") or data
    if isinstance(teams, list):
        for t in teams:
            n += len(t.get("injuries") or t.get("items") or [])
    print(sport, "injury groups", len(teams) if isinstance(teams, list) else type(teams), "approx rows", n, flush=True)

print("aux done", now, flush=True)
