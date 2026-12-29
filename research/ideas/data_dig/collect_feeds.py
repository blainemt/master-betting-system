#!/usr/bin/env python3
"""Collect leak-free sports data into research/ideas/data_dig/.

Public endpoints only. Polite rate limit. No Kalshi. No writes outside data_dig.
Each record stores source_url and fetched_at_utc for as-of / leak-free use.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import ssl
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"
CLEAN = ROOT / "clean"
LOGS = ROOT / "logs"
UA = "Mozilla/5.0 (research; educational data inventory) AppleWebKit/537.36"
CTX = ssl.create_default_context()
SLEEP = 0.45
MAX_RETRIES = 4

LEAGUES = {
    "nba": "basketball/nba",
    "ncaab": "basketball/mens-college-basketball",
    "nfl": "football/nfl",
    "nhl": "hockey/nhl",
}

FOUL_TYPE_WORDS = ("foul",)


def utcnow() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(rec: dict) -> None:
    LOGS.mkdir(parents=True, exist_ok=True)
    with (LOGS / "collection.jsonl").open("a") as f:
        f.write(json.dumps(rec, default=str) + "\n")
    flag = "OK" if rec.get("ok") else "FAIL"
    print(f"{flag} {rec.get('kind','')} {rec.get('url','')[:110]} {rec.get('n','')} {rec.get('error','')}", flush=True)


def http_get(url: str, headers: dict | None = None, timeout: int = 40) -> tuple[int, bytes]:
    h = {"User-Agent": UA, "Accept": "application/json"}
    if headers:
        h.update(headers)
    last_err = None
    for attempt in range(MAX_RETRIES):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                body = r.read()
                time.sleep(SLEEP)
                return r.status, body
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code == 429:
                wait = 60 * (attempt + 1)
                log({"ok": False, "kind": "rate_limit", "url": url, "error": f"429 sleep {wait}s"})
                time.sleep(wait)
                continue
            if e.code in (500, 502, 503, 504) and attempt < MAX_RETRIES - 1:
                time.sleep(3 * (attempt + 1))
                continue
            raise
        except Exception as e:
            last_err = e
            if attempt < MAX_RETRIES - 1:
                time.sleep(2 * (attempt + 1))
                continue
            raise
    raise last_err  # type: ignore


def save_bytes(path: Path, body: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)


def daterange(start: str, end: str):
    s = dt.date.fromisoformat(start)
    e = dt.date.fromisoformat(end)
    d = s
    while d <= e:
        yield d
        d += dt.timedelta(days=1)


def parse_clock_secs(clock) -> float | None:
    if clock is None:
        return None
    val = clock.get("displayValue") if isinstance(clock, dict) else str(clock)
    if not val or ":" not in str(val):
        # maybe already seconds
        try:
            return float(val)
        except Exception:
            return None
    try:
        mm, ss = str(val).split(":")[:2]
        return int(mm) * 60 + float(ss)
    except Exception:
        return None


def extract_games_from_scoreboard(blob: dict, league: str, board_date: str, fetched_at: str, url: str) -> list[dict]:
    rows = []
    for ev in blob.get("events") or []:
        comp = (ev.get("competitions") or [{}])[0]
        status = (comp.get("status") or {}).get("type") or {}
        teams = {}
        for c in comp.get("competitors") or []:
            team = c.get("team") or {}
            side = c.get("homeAway") or ""
            teams[side] = {
                "id": team.get("id") or c.get("id"),
                "abbr": team.get("abbreviation"),
                "name": team.get("displayName") or team.get("name"),
                "score": c.get("score"),
                "winner": c.get("winner"),
            }
        rows.append({
            "league": league,
            "game_id": str(ev.get("id")),
            "date_utc": ev.get("date") or comp.get("date"),
            "board_date": board_date,
            "name": ev.get("name"),
            "short_name": ev.get("shortName"),
            "status": status.get("name"),
            "status_state": status.get("state"),
            "completed": bool(status.get("completed")),
            "home_id": (teams.get("home") or {}).get("id"),
            "home_abbr": (teams.get("home") or {}).get("abbr"),
            "home_name": (teams.get("home") or {}).get("name"),
            "home_score": (teams.get("home") or {}).get("score"),
            "away_id": (teams.get("away") or {}).get("id"),
            "away_abbr": (teams.get("away") or {}).get("abbr"),
            "away_name": (teams.get("away") or {}).get("name"),
            "away_score": (teams.get("away") or {}).get("score"),
            "neutral": bool(comp.get("neutralSite") or ev.get("neutralSite") or False),
            "venue": ((comp.get("venue") or {}).get("fullName")),
            "pbp_available": ev.get("competitions") is not None,
            "source_url": url,
            "fetched_at_utc": fetched_at,
        })
    return rows


def extract_pbp(summary: dict, league: str, game_id: str, fetched_at: str, url: str) -> list[dict]:
    plays = summary.get("plays") or []
    if isinstance(plays, dict):
        plays = plays.get("items") or plays.get("plays") or []
    header = summary.get("header") or {}
    date_utc = None
    comps = header.get("competitions") or []
    if comps:
        date_utc = comps[0].get("date")
    rows = []
    for i, pl in enumerate(plays):
        typ = pl.get("type") or {}
        if not isinstance(typ, dict):
            typ = {"text": str(typ)}
        type_text = typ.get("text") or typ.get("type") or ""
        clock = pl.get("clock")
        period = pl.get("period") or {}
        team = pl.get("team") if isinstance(pl.get("team"), dict) else {}
        is_foul = "foul" in str(type_text).lower() or "foul" in str(pl.get("text") or "").lower()
        rows.append({
            "league": league,
            "game_id": str(game_id),
            "date_utc": date_utc,
            "play_seq": i,
            "play_id": pl.get("id") or pl.get("sequenceNumber"),
            "period": period.get("number") if isinstance(period, dict) else period,
            "period_label": period.get("displayValue") if isinstance(period, dict) else None,
            "clock": (clock or {}).get("displayValue") if isinstance(clock, dict) else clock,
            "clock_secs": parse_clock_secs(clock),
            "away_score": pl.get("awayScore"),
            "home_score": pl.get("homeScore"),
            "type_id": typ.get("id"),
            "type_text": type_text,
            "text": pl.get("text") or pl.get("shortDescription"),
            "scoring_play": bool(pl.get("scoringPlay")),
            "score_value": pl.get("scoreValue"),
            "shooting_play": bool(pl.get("shootingPlay")),
            "team_id": team.get("id"),
            "team_abbr": team.get("abbreviation"),
            "is_foul": bool(is_foul),
            "wallclock": pl.get("wallclock"),
            "source_url": url,
            "fetched_at_utc": fetched_at,
        })
    return rows


def extract_player_box(summary: dict, league: str, game_id: str, fetched_at: str, url: str) -> list[dict]:
    bs = summary.get("boxscore") or {}
    header = summary.get("header") or {}
    date_utc = None
    comps = header.get("competitions") or []
    if comps:
        date_utc = comps[0].get("date")
        completed = bool(((comps[0].get("status") or {}).get("type") or {}).get("completed"))
    else:
        completed = None
    rows = []
    for group in bs.get("players") or []:
        team = group.get("team") or {}
        stats_groups = group.get("statistics") or []
        if not stats_groups:
            continue
        st = stats_groups[0]
        labels = st.get("names") or st.get("labels") or st.get("keys") or []
        labels = [str(x) for x in labels]
        for ath in st.get("athletes") or []:
            a = ath.get("athlete") or {}
            vals = ath.get("stats") or []
            rec = {lab.lower(): (vals[j] if j < len(vals) else None) for j, lab in enumerate(labels)}
            # normalize minutes
            minutes = rec.get("min") or rec.get("minutes")
            rows.append({
                "league": league,
                "game_id": str(game_id),
                "date_utc": date_utc,
                "completed": completed,
                "team_id": team.get("id"),
                "team_abbr": team.get("abbreviation"),
                "team_name": team.get("displayName") or team.get("name"),
                "athlete_id": a.get("id"),
                "athlete_name": a.get("displayName") or a.get("shortName"),
                "position": (a.get("position") or {}).get("abbreviation") if isinstance(a.get("position"), dict) else a.get("position"),
                "starter": bool(ath.get("starter")),
                "did_not_play": bool(ath.get("didNotPlay")),
                "ejected": bool(ath.get("ejected")),
                "reason": ath.get("reason"),
                "minutes": minutes,
                "pts": rec.get("pts") or rec.get("points"),
                "reb": rec.get("reb") or rec.get("rebounds"),
                "ast": rec.get("ast") or rec.get("assists"),
                "tov": rec.get("to") or rec.get("tov") or rec.get("turnovers"),
                "stl": rec.get("stl") or rec.get("steals"),
                "blk": rec.get("blk") or rec.get("blocks"),
                "pf": rec.get("pf") or rec.get("fouls"),
                "fg": rec.get("fg"),
                "fg3": rec.get("3pt") or rec.get("3ptm") or rec.get("fg3"),
                "ft": rec.get("ft"),
                "plus_minus": rec.get("+/-") or rec.get("plusminus") or rec.get("+/-".lower()),
                "source_url": url,
                "fetched_at_utc": fetched_at,
            })
    return rows


def collect_scoreboards(league: str, start: str, end: str) -> pd.DataFrame:
    path_part = LEAGUES[league]
    all_rows = []
    for d in daterange(start, end):
        ds = d.strftime("%Y%m%d")
        iso = d.isoformat()
        if league == "ncaab":
            url = f"https://site.api.espn.com/apis/site/v2/sports/{path_part}/scoreboard?dates={ds}&groups=50&limit=400"
        else:
            url = f"https://site.api.espn.com/apis/site/v2/sports/{path_part}/scoreboard?dates={ds}&limit=200"
        fetched = utcnow()
        try:
            status, body = http_get(url)
            dest = RAW / "espn" / league / "scoreboard" / f"{iso}.json"
            save_bytes(dest, body)
            blob = json.loads(body)
            rows = extract_games_from_scoreboard(blob, league, iso, fetched, url)
            all_rows.extend(rows)
            log({"ok": True, "kind": "scoreboard", "league": league, "date": iso, "url": url, "n": len(rows), "bytes": len(body)})
        except Exception as e:
            log({"ok": False, "kind": "scoreboard", "league": league, "date": iso, "url": url, "error": f"{type(e).__name__}: {e}"})
    df = pd.DataFrame(all_rows)
    if len(df):
        df = df.drop_duplicates(subset=["game_id"], keep="last")
    return df


def collect_summaries(league: str, games: pd.DataFrame, only_completed: bool = True) -> tuple[pd.DataFrame, pd.DataFrame]:
    path_part = LEAGUES[league]
    g = games
    if only_completed and "completed" in g.columns:
        g = g[g["completed"] == True].copy()  # noqa: E712
    pbp_rows = []
    box_rows = []
    for i, row in g.iterrows():
        gid = row["game_id"]
        url = f"https://site.api.espn.com/apis/site/v2/sports/{path_part}/summary?event={gid}"
        fetched = utcnow()
        try:
            status, body = http_get(url)
            blob = json.loads(body)
            pbp_rows.extend(extract_pbp(blob, league, gid, fetched, url))
            box_rows.extend(extract_player_box(blob, league, gid, fetched, url))
            if (len(pbp_rows) + len(box_rows)) % 5000 < 50:
                pass
            log({"ok": True, "kind": "summary", "league": league, "game_id": gid, "url": url, "bytes": len(body),
                 "n_plays": len(blob.get("plays") or []), "date": row.get("date_utc")})
        except Exception as e:
            log({"ok": False, "kind": "summary", "league": league, "game_id": gid, "url": url, "error": f"{type(e).__name__}: {e}"})
    return pd.DataFrame(pbp_rows), pd.DataFrame(box_rows)


def collect_injuries() -> None:
    dest_dir = RAW / "injuries"
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    clean_rows = []
    for league, path_part in LEAGUES.items():
        url = f"https://site.api.espn.com/apis/site/v2/sports/{path_part}/injuries"
        fetched = utcnow()
        try:
            status, body = http_get(url, timeout=60)
            save_bytes(dest_dir / f"{league}_{stamp}.json", body)
            blob = json.loads(body)
            groups = blob.get("injuries") or []
            n_players = 0
            for g in groups:
                team = (g.get("team") or {})
                for item in g.get("injuries") or g.get("athletes") or []:
                    # ESPN structure varies: sometimes item has athlete + status
                    ath = item.get("athlete") or item
                    n_players += 1
                    clean_rows.append({
                        "league": league,
                        "snapshot_utc": fetched,
                        "espn_payload_timestamp": blob.get("timestamp"),
                        "team_id": team.get("id") or (item.get("team") or {}).get("id"),
                        "team_abbr": team.get("abbreviation") or (item.get("team") or {}).get("abbreviation"),
                        "team_name": team.get("displayName") or team.get("name"),
                        "athlete_id": ath.get("id"),
                        "athlete_name": ath.get("displayName") or ath.get("fullName") or ath.get("name"),
                        "position": (ath.get("position") or {}).get("abbreviation") if isinstance(ath.get("position"), dict) else item.get("position"),
                        "status": item.get("status") or item.get("type") or (item.get("details") or {}).get("status") if isinstance(item.get("details"), dict) else item.get("status"),
                        "detail": (item.get("details") or {}).get("detail") if isinstance(item.get("details"), dict) else item.get("longComment") or item.get("shortComment"),
                        "comment": item.get("shortComment") or item.get("longComment") or (item.get("details") or {}).get("comment") if isinstance(item.get("details"), dict) else None,
                        "return_date": (item.get("details") or {}).get("returnDate") if isinstance(item.get("details"), dict) else item.get("returnDate"),
                        "injury_type": (item.get("details") or {}).get("type") if isinstance(item.get("details"), dict) else item.get("injury"),
                        "source_url": url,
                        "fetched_at_utc": fetched,
                    })
            log({"ok": True, "kind": "injuries", "league": league, "url": url, "n_groups": len(groups), "bytes": len(body), "n_players": n_players})
        except Exception as e:
            log({"ok": False, "kind": "injuries", "league": league, "url": url, "error": f"{type(e).__name__}: {e}"})
    if clean_rows:
        df = pd.DataFrame(clean_rows)
        out = CLEAN / f"injuries_espn_snapshot_{stamp}.parquet"
        df.to_parquet(out, index=False)
        log({"ok": True, "kind": "injuries_clean", "path": str(out), "n": len(df)})


def collect_nhl(start: str, end: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    games = []
    pbp_rows = []
    box_rows = []
    seen = set()
    d = dt.date.fromisoformat(start)
    end_d = dt.date.fromisoformat(end)
    # NHL schedule endpoint returns a week; step 7 days
    while d <= end_d:
        url = f"https://api-web.nhle.com/v1/schedule/{d.isoformat()}"
        fetched = utcnow()
        try:
            status, body = http_get(url)
            save_bytes(RAW / "nhl" / "schedule" / f"{d.isoformat()}.json", body)
            blob = json.loads(body)
            week = blob.get("gameWeek") or []
            n = 0
            last_date = d
            for day in week:
                day_date = day.get("date")
                if day_date:
                    try:
                        last_date = dt.date.fromisoformat(day_date)
                    except Exception:
                        pass
                for g in day.get("games") or []:
                    gid = g.get("id")
                    if gid in seen:
                        continue
                    seen.add(gid)
                    n += 1
                    games.append({
                        "league": "nhl",
                        "game_id": gid,
                        "game_date": g.get("startTimeUTC") or day.get("date"),
                        "game_date_local": g.get("gameDate") or day.get("date"),
                        "state": g.get("gameState"),
                        "home_id": (g.get("homeTeam") or {}).get("id"),
                        "home_abbr": (g.get("homeTeam") or {}).get("abbrev"),
                        "home_score": (g.get("homeTeam") or {}).get("score"),
                        "away_id": (g.get("awayTeam") or {}).get("id"),
                        "away_abbr": (g.get("awayTeam") or {}).get("abbrev"),
                        "away_score": (g.get("awayTeam") or {}).get("score"),
                        "source_url": url,
                        "fetched_at_utc": fetched,
                    })
            log({"ok": True, "kind": "nhl_schedule", "date": d.isoformat(), "url": url, "n": n})
            # jump to next week
            nxt = blob.get("nextStartDate")
            if nxt:
                nd = dt.date.fromisoformat(nxt)
                if nd <= d:
                    d = d + dt.timedelta(days=7)
                else:
                    d = nd
            else:
                d = last_date + dt.timedelta(days=1)
        except Exception as e:
            log({"ok": False, "kind": "nhl_schedule", "date": d.isoformat(), "url": url, "error": f"{type(e).__name__}: {e}"})
            d = d + dt.timedelta(days=7)

    gdf = pd.DataFrame(games)
    for _, row in gdf.iterrows():
        # only finished games typically have full pbp; still try OFF / FINAL
        state = str(row.get("state") or "")
        if state not in {"OFF", "FINAL", "OFFICIAL"} and state not in {"OFF", "FINAL"}:
            # still fetch if not future
            if state in {"FUT", "PRE", "SCHED"}:
                continue
        gid = row["game_id"]
        url = f"https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play"
        fetched = utcnow()
        try:
            status, body = http_get(url)
            blob = json.loads(body)
            for i, pl in enumerate(blob.get("plays") or []):
                typ = pl.get("typeDescKey") or pl.get("typeCode")
                ttxt = str(typ or "")
                details = pl.get("details") or {}
                pbp_rows.append({
                    "league": "nhl",
                    "game_id": gid,
                    "game_date": blob.get("gameDate") or row.get("game_date_local"),
                    "play_seq": i,
                    "event_id": pl.get("eventId"),
                    "period": (pl.get("periodDescriptor") or {}).get("number"),
                    "period_type": (pl.get("periodDescriptor") or {}).get("periodType"),
                    "time_in_period": pl.get("timeInPeriod"),
                    "time_remaining": pl.get("timeRemaining"),
                    "type": typ,
                    "type_code": pl.get("typeCode"),
                    "situation": pl.get("situationCode"),
                    "is_penalty": "penalty" in ttxt.lower() or pl.get("typeCode") in (8, "8"),
                    "x": details.get("xCoord"),
                    "y": details.get("yCoord"),
                    "reason": details.get("descKey") or details.get("reason"),
                    "shot_type": details.get("shotType"),
                    "away_score": None,
                    "home_score": None,
                    "source_url": url,
                    "fetched_at_utc": fetched,
                })
            # player minutes / toi from boxscore
            burl = f"https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore"
            st2, body2 = http_get(burl)
            box = json.loads(body2)
            pgs = box.get("playerByGameStats") or {}
            for side, key in (("away", "awayTeam"), ("home", "homeTeam")):
                team = pgs.get(key) or {}
                team_abbr = (box.get(key) or {}).get("abbrev")
                for bucket in ("forwards", "defense", "goalies"):
                    for plr in team.get(bucket) or []:
                        box_rows.append({
                            "league": "nhl",
                            "game_id": gid,
                            "game_date": box.get("gameDate"),
                            "team_abbr": team_abbr,
                            "side": side,
                            "player_id": plr.get("playerId"),
                            "sweater": plr.get("sweaterNumber"),
                            "position": plr.get("position"),
                            "toi": plr.get("toi"),
                            "goals": plr.get("goals"),
                            "assists": plr.get("assists"),
                            "points": plr.get("points"),
                            "pim": plr.get("pim") or plr.get("penaltyMinutes"),
                            "shots": plr.get("sog") or plr.get("shots"),
                            "source_url": burl,
                            "fetched_at_utc": fetched,
                        })
            log({"ok": True, "kind": "nhl_pbp", "game_id": gid, "url": url, "n_plays": len(blob.get("plays") or [])})
        except Exception as e:
            log({"ok": False, "kind": "nhl_pbp", "game_id": gid, "url": url, "error": f"{type(e).__name__}: {e}"})
    return gdf, pd.DataFrame(pbp_rows), pd.DataFrame(box_rows)


NBA_STATS_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://www.nba.com/",
    "Origin": "https://www.nba.com",
    "Accept": "application/json, text/plain, */*",
    "x-nba-stats-origin": "stats",
    "x-nba-stats-token": "true",
}


def collect_nba_stats_pbp(start: str, end: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Official NBA.com stats PBP + traditional box, compact."""
    games = []
    plays = []
    boxes = []
    for d in daterange(start, end):
        url = f"https://stats.nba.com/stats/scoreboardv3?GameDate={d.isoformat()}&LeagueID=00"
        fetched = utcnow()
        try:
            status, body = http_get(url, headers=NBA_STATS_HEADERS)
            save_bytes(RAW / "nba_stats" / "scoreboard" / f"{d.isoformat()}.json", body)
            blob = json.loads(body)
            sb = blob.get("scoreboard") or {}
            glist = sb.get("games") or []
            for g in glist:
                games.append({
                    "league": "nba",
                    "nba_game_id": g.get("gameId"),
                    "game_date": d.isoformat(),
                    "game_status": g.get("gameStatus") or g.get("gameStatusText"),
                    "home_abbr": ((g.get("homeTeam") or {}).get("teamTricode")),
                    "away_abbr": ((g.get("awayTeam") or {}).get("teamTricode")),
                    "home_score": (g.get("homeTeam") or {}).get("score"),
                    "away_score": (g.get("awayTeam") or {}).get("score"),
                    "source_url": url,
                    "fetched_at_utc": fetched,
                })
            log({"ok": True, "kind": "nba_stats_scoreboard", "date": d.isoformat(), "n": len(glist), "url": url})
        except Exception as e:
            log({"ok": False, "kind": "nba_stats_scoreboard", "date": d.isoformat(), "url": url, "error": f"{type(e).__name__}: {e}"})
            continue
        for g in glist:
            # skip not started
            gst = str(g.get("gameStatusText") or "")
            if int(g.get("gameStatus") or 0) == 1:
                continue
            gid = g.get("gameId")
            purl = f"https://stats.nba.com/stats/playbyplayv3?GameID={gid}&StartPeriod=0&EndPeriod=14"
            fetched = utcnow()
            try:
                st, body = http_get(purl, headers=NBA_STATS_HEADERS)
                blob = json.loads(body)
                actions = ((blob.get("game") or {}).get("actions") or [])
                for i, a in enumerate(actions):
                    desc = " ".join(str(x) for x in (a.get("description"), a.get("actionType"), a.get("subType")) if x)
                    plays.append({
                        "league": "nba",
                        "nba_game_id": gid,
                        "game_date": d.isoformat(),
                        "play_seq": i,
                        "action_number": a.get("actionNumber"),
                        "period": a.get("period"),
                        "clock": a.get("clock"),
                        "time_actual": a.get("timeActual"),
                        "home_score": a.get("scoreHome") or a.get("homeScore"),
                        "away_score": a.get("scoreAway") or a.get("awayScore"),
                        "action_type": a.get("actionType"),
                        "sub_type": a.get("subType"),
                        "descriptor": a.get("descriptor"),
                        "qualifiers": json.dumps(a.get("qualifiers")) if a.get("qualifiers") is not None else None,
                        "team_tricode": a.get("teamTricode"),
                        "player_id": a.get("personId") or a.get("playerId"),
                        "is_foul": "foul" in desc.lower() or str(a.get("actionType") or "").lower() == "foul",
                        "description": a.get("description"),
                        "source_url": purl,
                        "fetched_at_utc": fetched,
                    })
                burl = f"https://stats.nba.com/stats/boxscoretraditionalv3?GameID={gid}&StartPeriod=0&EndPeriod=14&StartRange=0&EndRange=0&RangeType=0"
                st2, body2 = http_get(burl, headers=NBA_STATS_HEADERS)
                box = json.loads(body2).get("boxScoreTraditional") or {}
                for side in ("homeTeam", "awayTeam"):
                    team = box.get(side) or {}
                    for plr in team.get("players") or []:
                        boxes.append({
                            "league": "nba",
                            "nba_game_id": gid,
                            "game_date": d.isoformat(),
                            "team_tricode": team.get("teamTricode"),
                            "player_id": plr.get("personId"),
                            "player_name": plr.get("name"),
                            "starter": plr.get("starter") or (str(plr.get("position") or "") != ""),
                            "position": plr.get("position"),
                            "minutes": (plr.get("statistics") or {}).get("minutes") if isinstance(plr.get("statistics"), dict) else plr.get("minutes"),
                            "pts": (plr.get("statistics") or {}).get("points") if isinstance(plr.get("statistics"), dict) else plr.get("points"),
                            "reb": (plr.get("statistics") or {}).get("reboundsTotal") if isinstance(plr.get("statistics"), dict) else plr.get("rebounds"),
                            "min_status": plr.get("comment") or plr.get("notPlayingReason"),
                            "source_url": burl,
                            "fetched_at_utc": fetched,
                        })
                log({"ok": True, "kind": "nba_stats_pbp", "game_id": gid, "n_plays": len(actions), "url": purl})
            except Exception as e:
                log({"ok": False, "kind": "nba_stats_pbp", "game_id": gid, "url": purl, "error": f"{type(e).__name__}: {e}"})
    return pd.DataFrame(games), pd.DataFrame(plays), pd.DataFrame(boxes)


def download(url: str, dest: Path) -> None:
    fetched = utcnow()
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        status, body = http_get(url, timeout=120)
        dest.write_bytes(body)
        log({"ok": True, "kind": "download", "url": url, "path": str(dest), "bytes": len(body), "fetched_at_utc": fetched})
    except Exception as e:
        log({"ok": False, "kind": "download", "url": url, "path": str(dest), "error": f"{type(e).__name__}: {e}"})


def write_df(df: pd.DataFrame, name: str) -> None:
    CLEAN.mkdir(parents=True, exist_ok=True)
    if df is None or len(df) == 0:
        log({"ok": True, "kind": "write_empty", "name": name, "n": 0})
        return
    path = CLEAN / name
    df.to_parquet(path, index=False)
    # coverage
    rec = {"ok": True, "kind": "write", "name": name, "n": int(len(df)), "path": str(path), "cols": list(df.columns)[:40]}
    for c in df.columns:
        if c in ("date_utc", "game_date", "board_date", "game_date_local") or c.endswith("_date"):
            try:
                rec[f"{c}_min"] = str(df[c].min())
                rec[f"{c}_max"] = str(df[c].max())
                rec[f"{c}_nunique"] = int(df[c].nunique())
            except Exception:
                pass
    if "game_id" in df.columns:
        rec["n_games"] = int(df["game_id"].nunique())
    if "nba_game_id" in df.columns:
        rec["n_nba_games"] = int(df["nba_game_id"].nunique())
    log(rec)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all",
                    choices=["all", "injuries", "scoreboards", "nba_pbp", "ncaab_pbp", "nfl_espn", "nhl", "nba_stats", "nflverse"])
    args = ap.parse_args()
    LOGS.mkdir(parents=True, exist_ok=True)
    RAW.mkdir(parents=True, exist_ok=True)
    CLEAN.mkdir(parents=True, exist_ok=True)
    log({"ok": True, "kind": "start", "stage": args.stage, "fetched_at_utc": utcnow()})

    if args.stage in ("all", "injuries"):
        collect_injuries()

    if args.stage in ("all", "nflverse"):
        base = "https://github.com/nflverse/nflverse-data/releases/download"
        for url, name in [
            (f"{base}/pbp/play_by_play_2026.parquet", "nflverse/play_by_play_2026.parquet"),
            (f"{base}/injuries/injuries_2026.parquet", "nflverse/injuries_2026.parquet"),
            (f"{base}/snap_counts/snap_counts_2026.parquet", "nflverse/snap_counts_2026.parquet"),
            (f"{base}/pbp/play_by_play_2025.parquet", "nflverse/play_by_play_2025.parquet"),
            ("https://github.com/nflverse/nflverse-pbp/blob/master/LICENSE.md?raw=1", "nflverse/LICENSE.md"),
            ("https://raw.githubusercontent.com/nflverse/nflverse-data/main/README.md", "nflverse/README.md"),
        ]:
            download(url, RAW / name)
        # copy/clean verify counts
        for fname in ("play_by_play_2026.parquet", "injuries_2026.parquet", "snap_counts_2026.parquet", "play_by_play_2025.parquet"):
            src = RAW / "nflverse" / fname
            if src.exists() and src.stat().st_size > 1000:
                try:
                    df = pd.read_parquet(src)
                    write_df(df, f"nfl_{fname}")
                except Exception as e:
                    log({"ok": False, "kind": "nflverse_read", "path": str(src), "error": f"{type(e).__name__}: {e}"})

    if args.stage in ("all", "scoreboards", "nba_pbp"):
        nba_g = collect_scoreboards("nba", "2026-10-21", "2026-11-30")
        write_df(nba_g, "nba_espn_games_2026-10-21_2026-11-30.parquet")
        if args.stage in ("all", "nba_pbp") and len(nba_g):
            pbp, box = collect_summaries("nba", nba_g, only_completed=True)
            write_df(pbp, "nba_espn_pbp_2026-10-21_2026-11-30.parquet")
            write_df(box, "nba_espn_player_box_2026-10-21_2026-11-30.parquet")

    if args.stage in ("all", "scoreboards", "ncaab_pbp"):
        cbb_g = collect_scoreboards("ncaab", "2026-11-01", "2026-11-28")
        write_df(cbb_g, "ncaab_espn_games_2026-11-01_2026-11-28.parquet")
        if args.stage in ("all", "ncaab_pbp") and len(cbb_g):
            pbp, box = collect_summaries("ncaab", cbb_g, only_completed=True)
            write_df(pbp, "ncaab_espn_pbp_2026-11-01_2026-11-28.parquet")
            write_df(box, "ncaab_espn_player_box_2026-11-01_2026-11-28.parquet")

    if args.stage in ("all", "scoreboards", "nfl_espn"):
        # 2026 NFL regular season roughly Sep 3 - Nov 30 (collection window)
        nfl_g = collect_scoreboards("nfl", "2026-09-03", "2026-11-30")
        write_df(nfl_g, "nfl_espn_games_2026-09-03_2026-11-30.parquet")

    if args.stage in ("all", "nhl"):
        g, pbp, box = collect_nhl("2026-10-07", "2026-11-30")
        write_df(g, "nhl_games_2026-10-07_2026-11-30.parquet")
        write_df(pbp, "nhl_pbp_2026-10-07_2026-11-30.parquet")
        write_df(box, "nhl_player_box_2026-10-07_2026-11-30.parquet")

    if args.stage in ("all", "nba_stats"):
        g, pbp, box = collect_nba_stats_pbp("2026-10-21", "2026-11-30")
        write_df(g, "nba_stats_games_2026-10-21_2026-11-30.parquet")
        write_df(pbp, "nba_stats_pbp_2026-10-21_2026-11-30.parquet")
        write_df(box, "nba_stats_player_box_2026-10-21_2026-11-30.parquet")

    log({"ok": True, "kind": "done", "stage": args.stage, "fetched_at_utc": utcnow()})


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log({"ok": False, "kind": "crash", "error": traceback.format_exc()})
        raise
