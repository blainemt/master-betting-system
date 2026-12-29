#!/usr/bin/env python3
"""Near-tip ("true close") line capture from the free ESPN scoreboard odds feed (DraftKings).

Every run: fetch the scoreboard, keep SCHEDULED games tipping within the next --window minutes
(default 40) and append one JSON line per game to
    data/_guardian_close_capture/<sport>/<PT tip date>.jsonl
Record: fetched_at (UTC), tip_utc/tip_pt, lead_min, book, home spread (+prices), total (+prices),
moneylines, plus open lines.  ESPN labels the current line 'close'; it is only a close if fetched near tip,
which is why fetched_at and lead_min are stored.

Safety: never opens game_lines.db or any shared db; only appends to its own new files.
Idempotent/cheap: 1-2 HTTP GETs per run; a game is skipped if its last record is < --min-gap minutes old
(default 5) or already has identical lines recorded in the same minute; flock prevents overlapping runs.
The Odds API (env ODDS_API_KEY) is used ONLY if --oddsapi is passed AND a game in the window has no ESPN odds
(1 call = 3 credits: h2h+spreads+totals, us region).

Usage: python3 research/data_guardian/nba_close_capture.py [--sport nba] [--window 40] [--dry-run] [--out-dir DIR]
"""
import argparse, fcntl, functools, json, os, sys, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PT = ZoneInfo("America/Los_Angeles")
ESPN = {"nba": "basketball/nba", "nhl": "hockey/nhl", "nfl": "football/nfl",
        "ncaab": "basketball/mens-college-basketball"}
ODDS_API = {"nba": "basketball_nba", "nhl": "icehockey_nhl", "nfl": "americanfootball_nfl",
            "ncaab": "basketball_ncaab"}


def get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "master-betting-data-guardian/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def num(s):
    try:
        return float(str(s).replace("o", "").replace("u", "").replace("+", "")) if s not in (None, "", "OFF") else None
    except ValueError:
        return None


def price(s):
    v = num(s)
    return None if v is None else int(v)


def parse_odds(comp):
    for o in comp.get("odds") or []:
        ps, tot, ml = o.get("pointSpread") or {}, o.get("total") or {}, o.get("moneyline") or {}
        g = lambda d, *p: functools.reduce(lambda a, k: (a or {}).get(k), p, d)
        rec = dict(
            book=(o.get("provider") or {}).get("name"),
            spread_home=num(g(ps, "home", "close", "line")), spread_home_price=price(g(ps, "home", "close", "odds")),
            spread_away_price=price(g(ps, "away", "close", "odds")),
            total=num(g(tot, "over", "close", "line")), over_price=price(g(tot, "over", "close", "odds")),
            under_price=price(g(tot, "under", "close", "odds")),
            ml_home=price(g(ml, "home", "close", "odds")), ml_away=price(g(ml, "away", "close", "odds")),
            open=dict(spread_home=num(g(ps, "home", "open", "line")), total=num(g(tot, "over", "open", "line")),
                      ml_home=price(g(ml, "home", "open", "odds")), ml_away=price(g(ml, "away", "open", "odds"))),
        )
        if rec["spread_home"] is not None or rec["total"] is not None or rec["ml_home"] is not None:
            return rec
    return None


def lines_key(r):
    return tuple(r.get(k) for k in ("book", "spread_home", "spread_home_price", "spread_away_price", "total",
                                    "over_price", "under_price", "ml_home", "ml_away"))


def oddsapi_fallback(sport, missing, now):
    """missing: {event_id: (home, away, tip)}. Returns {event_id: rec}. 3 credits per call."""
    key = os.environ.get("ODDS_API_KEY")
    if not key or sport not in ODDS_API:
        print("oddsapi: no ODDS_API_KEY / sport unsupported; skipped", file=sys.stderr)
        return {}
    url = (f"https://api.the-odds-api.com/v4/sports/{ODDS_API[sport]}/odds?regions=us&markets=h2h,spreads,totals"
           f"&oddsFormat=american&bookmakers=draftkings,fanduel&apiKey={key}")
    out = {}
    for ev in get(url):
        for eid, (home, away, tip) in missing.items():
            if ev["home_team"].lower() == home.lower() and ev["away_team"].lower() == away.lower():
                bk = next((b for b in ev["bookmakers"] if b["key"] == "draftkings"), None) or (ev["bookmakers"] or [None])[0]
                if not bk:
                    continue
                m = {x["key"]: x for x in bk["markets"]}
                rec = dict(book=bk["title"] + " (OddsAPI)")
                if "h2h" in m:
                    d = {o["name"]: o["price"] for o in m["h2h"]["outcomes"]}
                    rec.update(ml_home=d.get(ev["home_team"]), ml_away=d.get(ev["away_team"]))
                if "spreads" in m:
                    d = {o["name"]: o for o in m["spreads"]["outcomes"]}
                    h = d.get(ev["home_team"])
                    if h:
                        rec.update(spread_home=h["point"], spread_home_price=h["price"],
                                   spread_away_price=(d.get(ev["away_team"]) or {}).get("price"))
                if "totals" in m:
                    d = {o["name"]: o for o in m["totals"]["outcomes"]}
                    if "Over" in d:
                        rec.update(total=d["Over"]["point"], over_price=d["Over"]["price"],
                                   under_price=(d.get("Under") or {}).get("price"))
                out[eid] = rec
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", default="nba", choices=sorted(ESPN))
    ap.add_argument("--window", type=float, default=40, help="minutes before tip to capture (default 40)")
    ap.add_argument("--min-gap", type=float, default=5, help="skip a game if its last record is newer than this many minutes")
    ap.add_argument("--out-dir", default=str(ROOT / "data" / "_guardian_close_capture"))
    ap.add_argument("--oddsapi", action="store_true", help="allow The Odds API fallback when ESPN has no odds")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    now = datetime.now(timezone.utc)
    out_dir = Path(a.out_dir) / a.sport
    # ESPN scoreboard 'dates' = US-Eastern-ish calendar day; ask for the UTC day before/today/after.
    days = sorted({(now + timedelta(days=d)).strftime("%Y%m%d") for d in (-1, 0, 1)})
    events = {}
    for d in days:
        url = f"https://site.api.espn.com/apis/site/v2/sports/{ESPN[a.sport]}/scoreboard?dates={d}&limit=300"
        if a.sport == "ncaab":
            url += "&groups=50"
        for e in get(url).get("events", []):
            events[e["id"]] = e
    cand, missing = [], {}
    for eid, e in events.items():
        comp = e["competitions"][0]
        if e["status"]["type"]["name"] != "STATUS_SCHEDULED":
            continue
        tip = datetime.fromisoformat(e["date"].replace("Z", "+00:00"))
        lead = (tip - now).total_seconds() / 60
        if not (0 < lead <= a.window):
            continue
        cmp = {c["homeAway"]: c["team"] for c in comp["competitors"]}
        rec = parse_odds(comp)
        base = dict(sport=a.sport, event_id=eid, tip_utc=tip.strftime("%Y-%m-%dT%H:%MZ"),
                    tip_pt=tip.astimezone(PT).strftime("%Y-%m-%d %H:%M %Z"), lead_min=round(lead, 1),
                    home=cmp["home"]["displayName"], away=cmp["away"]["displayName"], source="espn_scoreboard")
        if rec is None:
            missing[eid] = (base["home"], base["away"], tip)
        cand.append((base, rec, tip))
    print(f"{now:%Y-%m-%d %H:%M:%SZ} {a.sport}: {len(events)} events on scoreboard, {len(cand)} tipping within {a.window:g} min, "
          f"{len(missing)} without ESPN odds")
    if missing and a.oddsapi:
        fb = oddsapi_fallback(a.sport, missing, now)
        cand = [(b, fb.get(b["event_id"], r) if r is None else r, t) for b, r, t in cand]
        for b, r, t in cand:
            if b["event_id"] in fb and r is fb[b["event_id"]]:
                b["source"] = "the_odds_api"
    written = 0
    lockf = None
    if not a.dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        lockf = open(out_dir / ".lock", "w")
        fcntl.flock(lockf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    for base, rec, tip in cand:
        if rec is None:
            print(f"  {base['away']} @ {base['home']} tip {base['tip_pt']}: no odds available (not written)")
            continue
        row = {"fetched_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), **base, **rec}
        path = out_dir / f"{tip.astimezone(PT):%Y-%m-%d}.jsonl"
        last = None
        if path.exists():
            for line in path.read_text().splitlines():
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if r.get("event_id") == base["event_id"]:
                    last = r
        if last:
            age = (now - datetime.fromisoformat(last["fetched_at"].replace("Z", "+00:00"))).total_seconds() / 60
            if age < a.min_gap or (age < 1 and lines_key(last) == lines_key(row)):
                print(f"  {base['away']} @ {base['home']}: last record {age:.1f} min old (< {a.min_gap:g}); skipped")
                continue
        print(f"  {'DRY ' if a.dry_run else ''}{base['away']} @ {base['home']} tip {base['tip_pt']} lead {base['lead_min']} min: "
              f"spread(home) {rec.get('spread_home')} total {rec.get('total')} ML {rec.get('ml_home')}/{rec.get('ml_away')} [{rec.get('book')}]")
        if not a.dry_run:
            with open(path, "a") as f:
                f.write(json.dumps(row) + "\n")
            written += 1
    print(f"rows written: {written}")


if __name__ == "__main__":
    try:
        main()
    except BlockingIOError:
        print("another capture run holds the lock; exiting")
