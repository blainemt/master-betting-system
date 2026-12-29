#!/usr/bin/env python3
"""ESPN schedules for 2026-11-29 plus NHL roster map. Props-only; no game-model forecasts."""
import json, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, "/workspace/master-betting")
from spec_helpers import canon, kalshi, dt, key

PT = ZoneInfo("America/Los_Angeles")
DATE = "20261129"
sched = {}
for sport, path in (("nfl", "football/nfl"), ("nba", "basketball/nba"), ("nhl", "hockey/nhl")):
    url = f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={DATE}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    p = json.load(urllib.request.urlopen(req, timeout=30))
    cap = datetime.now(timezone.utc).isoformat()
    json.dump(p, open(f"espn_{sport}_{DATE}.json", "w"))
    for e in p.get("events") or []:
        c = e["competitions"][0]
        t = {x["homeAway"]: x["team"]["abbreviation"] for x in c["competitors"]}
        h, a = canon(sport, t["home"]), canon(sport, t["away"])
        day = dt(e["date"]).astimezone(PT).date().isoformat()
        g = dict(
            sport=sport, event_id=e["id"], home=h, away=a, game=f"{a} @ {h}",
            date=day, start_utc=e["date"], start_pt=dt(e["date"]).astimezone(PT).isoformat(),
            state=e["status"]["type"]["state"], short=e["status"]["type"].get("shortDetail"),
            schedule_url=url, captured_at=cap,
        )
        sched[sport + "|" + kalshi(sport, a) + kalshi(sport, h)] = g

json.dump(sched, open("schedules.json", "w"), indent=1)
json.dump({}, open("game_forecasts.json", "w"))
now = datetime.now(PT)
print("NOW", now.isoformat())
for k, g in sorted(sched.items(), key=lambda kv: kv[1]["start_pt"]):
    start = dt(g["start_utc"]).astimezone(PT)
    mins = (start - now).total_seconds() / 60
    print(k, g["start_pt"], g["state"], f"mins={mins:.1f}", g.get("short"))

# NHL rosters from api-web for today's game IDs / club rosters
rosters = {}
try:
    sked = json.load(urllib.request.urlopen(
        urllib.request.Request("https://api-web.nhle.com/v1/schedule/2026-11-29",
                               headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
    gids = []
    for day in sked.get("gameWeek") or sked.get("gameWeek") or []:
        for g in day.get("games") or []:
            gids.append(g.get("id"))
    if not gids:
        # fallback structure
        for day in (sked.get("gameWeek") or []):
            for g in day.get("games") or []:
                gids.append(g["id"])
    # also try score endpoint
    if not gids:
        sc = json.load(urllib.request.urlopen(
            urllib.request.Request("https://api-web.nhle.com/v1/score/2026-11-29",
                                   headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
        gids = [g["id"] for g in sc.get("games") or []]
    print("nhl gids", len(gids), gids[:5])
    for gid in gids:
        try:
            box = json.load(urllib.request.urlopen(
                urllib.request.Request(f"https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore",
                                       headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
        except Exception:
            continue
        for side in ("homeTeam", "awayTeam"):
            club = (box.get(side) or {}).get("abbrev")
            # roster may be in playerByGameStats
        pbg = box.get("playerByGameStats") or {}
        for side in ("homeTeam", "awayTeam"):
            club = ((pbg.get(side) or {}).get("abbrev")
                    or (box.get(side) or {}).get("abbrev"))
            team = pbg.get(side) or {}
            for grp in ("forwards", "defense", "goalies"):
                for pl in team.get(grp) or []:
                    name = pl.get("name", {})
                    if isinstance(name, dict):
                        nm = name.get("default") or ""
                    else:
                        nm = str(name or "")
                    if not nm:
                        continue
                    rosters.setdefault(key(nm), set()).add(canon("nhl", club or ""))
        # landing roster fallback
        if not pbg:
            try:
                land = json.load(urllib.request.urlopen(
                    urllib.request.Request(f"https://api-web.nhle.com/v1/gamecenter/{gid}/landing",
                                           headers={"User-Agent": "Mozilla/5.0"}), timeout=20))
                for side in ("homeTeam", "awayTeam"):
                    club = (land.get(side) or {}).get("abbrev")
            except Exception:
                pass
except Exception as e:
    print("nhl roster fetch error", type(e), e)

# Also pull club rosters for teams playing today
clubs = set()
for g in sched.values():
    if g["sport"] == "nhl":
        clubs.add(g["home"])
        clubs.add(g["away"])
# map canon back to NHL abbrev for API
INV = {"LAK": "LAK", "SJS": "SJS", "NJD": "NJD", "TBL": "TBL"}
for club in sorted(clubs):
    api = {"LAK": "LAK", "SJS": "SJS", "NJD": "NJD", "TBL": "TBL"}.get(club, club)
    # NHL uses LA, SJ, NJ, TB in some endpoints; try both
    for abbr in (api, {"LAK": "LA", "SJS": "SJ", "NJD": "NJ", "TBL": "TB"}.get(club, club)):
        try:
            d = json.load(urllib.request.urlopen(
                urllib.request.Request(f"https://api-web.nhle.com/v1/roster/{abbr}/current",
                                       headers={"User-Agent": "Mozilla/5.0"}), timeout=20))
        except Exception:
            continue
        for grp in ("forwards", "defensemen", "defense", "goalies"):
            for pl in d.get(grp) or []:
                fn = (pl.get("firstName") or {})
                ln = (pl.get("lastName") or {})
                fn = fn.get("default") if isinstance(fn, dict) else (fn or "")
                ln = ln.get("default") if isinstance(ln, dict) else (ln or "")
                nm = (fn + " " + ln).strip()
                if nm:
                    rosters.setdefault(key(nm), set()).add(club)
        break

# serialize sets
rosters_out = {k: sorted(v) for k, v in rosters.items()}
json.dump(rosters_out, open("nhl_rosters.json", "w"), indent=1)
print("nhl roster names", len(rosters_out))
