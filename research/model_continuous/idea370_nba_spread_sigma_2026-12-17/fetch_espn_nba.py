#!/usr/bin/env python3
"""Fetch historical NBA regular-season scores and closing odds from ESPN APIs (2023-24, 2024-25, 2025-26)."""
import csv
import datetime as dt
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_raw")
os.makedirs(OUT_DIR, exist_ok=True)

SEASONS = [
    ("2023-24", dt.date(2023, 10, 24), dt.date(2024, 4, 15)),
    ("2024-25", dt.date(2024, 10, 22), dt.date(2025, 4, 14)),
    ("2025-26", dt.date(2025, 10, 21), dt.date(2026, 4, 13)),
]

# Standard 30 NBA team abbreviations on ESPN (handles minor ESPN variants like GS, NO, NY, SA, UTAH, WSH)
PROVIDER_PRIORITY = [
    "DraftKings",
    "ESPN BET",
    "Caesars Sportsbook (New Jersey)",
    "Caesars Sportsbook (Colorado)",
    "Caesars Sportsbook (Tennessee)",
    "MGM",
    "BetMGM",
    "FanDuel",
    "BetfairSportsbook",
    "SugarHouse",
    "Unibet",
    "PointsBet",
    "consensus",
]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"})
ADAPTER = requests.adapters.HTTPAdapter(pool_connections=32, pool_maxsize=32, max_retries=3)
SESSION.mount("https://", ADAPTER)


def get_json(url, timeout=15):
    for attempt in range(4):
        try:
            r = SESSION.get(url, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(0.5 * (attempt + 1))
                continue
            return None
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return None


def fetch_scoreboard_date(season_label, d):
    ymd = d.strftime("%Y%m%d")
    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={ymd}"
    data = get_json(url)
    if not data:
        return []
    out = []
    for ev in data.get("events", []):
        if ev.get("season", {}).get("type") != 2:
            continue
        comp = (ev.get("competitions") or [{}])[0]
        status = comp.get("status", {}).get("type", {})
        if not status.get("completed"):
            continue
        # Exclude All-Star or non-standard games (check team ids <= 30)
        competitors = comp.get("competitors", [])
        if len(competitors) != 2:
            continue
        home = next((c for c in competitors if c.get("homeAway") == "home"), None)
        away = next((c for c in competitors if c.get("homeAway") == "away"), None)
        if not home or not away:
            continue
        try:
            hid = int(home["team"]["id"])
            aid = int(away["team"]["id"])
            if hid > 30 or aid > 30:
                continue
            hscore = int(home["score"])
            ascore = int(away["score"])
        except Exception:
            continue
        # Check if NBA Cup championship / non-regular note
        notes = " | ".join(n.get("headline", "") for n in comp.get("notes", []))
        out.append({
            "season": season_label,
            "event_id": str(ev["id"]),
            "game_date": d.isoformat(),
            "start_utc": ev.get("date", ""),
            "home_team": home["team"].get("abbreviation", ""),
            "away_team": away["team"].get("abbreviation", ""),
            "home_id": hid,
            "away_id": aid,
            "home_score": hscore,
            "away_score": ascore,
            "neutral_site": int(bool(comp.get("neutralSite", False))),
            "notes": notes,
        })
    return out


def pick_pregame_odds(items):
    candidates = []
    for it in items:
        prov = (it.get("provider") or {}).get("name", "") or ""
        pl = prov.lower()
        if "live" in pl or "accuscore" in pl or "numberfire" in pl:
            continue
        spr = it.get("spread")
        ou = it.get("overUnder")
        if spr is None or ou is None:
            continue
        try:
            spr_f = float(spr)
            ou_f = float(ou)
        except Exception:
            continue
        if ou_f < 150 or ou_f > 300 or abs(spr_f) > 40:
            continue
        try:
            rank = PROVIDER_PRIORITY.index(prov)
        except ValueError:
            rank = len(PROVIDER_PRIORITY)
        candidates.append((rank, prov, spr_f, ou_f, it.get("details", ""), it))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0])
    _, prov, spr_f, ou_f, details, it = candidates[0]
    # Also check open/close subfields if present
    ps_open = (it.get("pointSpread") or {}).get("home", {}).get("open", {}).get("line")
    ps_close = (it.get("pointSpread") or {}).get("home", {}).get("close", {}).get("line")
    return {
        "provider": prov,
        "home_spread": spr_f,
        "total": ou_f,
        "details": details,
        "n_pregame_providers": len(candidates),
        "ps_open": ps_open or "",
        "ps_close": ps_close or "",
    }


def fetch_event_odds(row):
    eid = row["event_id"]
    url = f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{eid}/competitions/{eid}/odds"
    data = get_json(url)
    if not data:
        return {**row, "provider": "", "home_spread": "", "total": "", "details": "", "n_pregame_providers": 0, "ps_open": "", "ps_close": ""}
    picked = pick_pregame_odds(data.get("items", []))
    if not picked:
        return {**row, "provider": "", "home_spread": "", "total": "", "details": "", "n_pregame_providers": 0, "ps_open": "", "ps_close": ""}
    return {**row, **picked}


def main():
    t0 = time.time()
    all_dates = []
    for sl, d0, d1 in SEASONS:
        cur = d0
        while cur <= d1:
            all_dates.append((sl, cur))
            cur += dt.timedelta(days=1)

    events_by_id = {}
    with ThreadPoolExecutor(max_workers=20) as ex:
        futs = [ex.submit(fetch_scoreboard_date, sl, d) for sl, d in all_dates]
        for fut in as_completed(futs):
            for ev in fut.result():
                events_by_id[ev["event_id"]] = ev

    events = sorted(events_by_id.values(), key=lambda r: (r["season"], r["game_date"], r["event_id"]))
    print(f"Fetched {len(events)} completed regular-season events in {time.time()-t0:.1f}s")

    t1 = time.time()
    enriched = []
    with ThreadPoolExecutor(max_workers=24) as ex:
        futs = [ex.submit(fetch_event_odds, ev) for ev in events]
        for fut in as_completed(futs):
            enriched.append(fut.result())

    enriched.sort(key=lambda r: (r["season"], r["game_date"], r["event_id"]))
    print(f"Fetched odds for {len(enriched)} events in {time.time()-t1:.1f}s")

    out_csv = os.path.join(OUT_DIR, "nba_espn_2023_2026.csv")
    fields = [
        "season", "event_id", "game_date", "start_utc", "home_team", "away_team",
        "home_id", "away_id", "home_score", "away_score", "neutral_site", "notes",
        "provider", "home_spread", "total", "details", "n_pregame_providers", "ps_open", "ps_close"
    ]
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(enriched)

    summary = {"fetched_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "seasons": {}}
    for sl, _, _ in SEASONS:
        sub = [r for r in enriched if r["season"] == sl]
        with_odds = [r for r in sub if r["home_spread"] != "" and r["total"] != ""]
        provs = {}
        for r in with_odds:
            provs[r["provider"]] = provs.get(r["provider"], 0) + 1
        summary["seasons"][sl] = {
            "total_games": len(sub),
            "with_odds": len(with_odds),
            "missing_odds": len(sub) - len(with_odds),
            "providers": provs,
            "min_date": sub[0]["game_date"] if sub else None,
            "max_date": sub[-1]["game_date"] if sub else None,
        }
    with open(os.path.join(OUT_DIR, "fetch_summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
