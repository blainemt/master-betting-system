#!/usr/bin/env python3
"""CLA-114 prototype: injury-news timing gate (shadow only) and sharp-book latency replay.

STATUS: UNTESTED. python3 is refused in the research runner that wrote this file, so
nothing below has been executed. Every threshold comes from the jq measurements in
the CLA-114 report; treat the code as an executable specification and run the
self-check at the bottom before wiring anything to it.

This module never places bets, never opens SQLite, never writes outside the path the
caller hands it, and imports no production module.

Inputs it understands
  * ESPN injury snapshots (data/raw/nba_v2/injuries/*.json,
    research/availability/snapshots/<date>/nba_inj_<HHMM>PT.json)
  * The Odds API historical parquet (data/odds_api_historical/game_snapshots/sport=*/)
    for the sharp-book replay only (needs duckdb).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

# --------------------------------------------------------------------------- thresholds
QUIET_MIN = 20.0            # T2: no placement on a game until 20 min after an S1 stamp
MODEL_MAX_AGE_MIN = 45.0    # T3: model snapshot older than this -> FLAG
S1_MIN_BASE_MIN = 20.0      # an S1 event concerns a player averaging >= 20 min (last 10)
SIT_BLOCK = 0.10            # T4: block a YES leg when walk-forward P(sit) >= 10%
LATE_WINDOW_MIN = 90.0      # T6: inside this window ESPN alone cannot clear a player
SECOND_SOURCE_MAX_AGE_MIN = 15.0
OWN_MARKET_QUOTE_MAX_AGE_MIN = 5.0
EARLY_STAKE_CAP_PER_100 = 40.0   # T5 (proposal): dollars of each $100 allowed before T-90

# T1: (minutes-to-tip lower bound, max status age in minutes). First match wins.
STATUS_MAX_AGE_MIN = ((180.0, 30.0), (90.0, 15.0), (0.0, 5.0))

HORIZONS = (360, 180, 90, 60, 30)
# Realised sit rates on the pooled walk-forward test folds (report section 3.7).
# Key: own-status class | g0 (played the previous team game) or g1+ (missed it).
SIT_RATE: Dict[str, Sequence[float]] = {
    "NL|g0":   (0.019, 0.027, 0.021, 0.021, 0.019),
    "NL|g1+":  (0.280, 0.333, 0.329, 0.306, 0.292),
    "DTD|g0":  (0.688, 0.520, 0.435, 0.357, 0.294),
    "DTD|g1+": (0.500, 0.438, 0.500, 0.474, 0.467),
    "OUT|g0":  (1.000, 1.000, 1.000, 1.000, 1.000),
    "OUT|g1+": (0.929, 0.899, 0.912, 0.921, 0.945),
}
ORDER = {"PASS": 0, "UNVERIFIED": 1, "FLAG": 2, "HOLD": 3, "BLOCK": 4}


# --------------------------------------------------------------------------- helpers
def parse_ts(value: Any) -> Optional[float]:
    """ISO string (with Z or offset, minute or second precision) or epoch -> epoch seconds."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace("Z", "+00:00")
    if len(s) == 22 and s[10] == "T":          # 2026-12-19T21:43+00:00 (ESPN item date)
        s = s[:16] + ":00" + s[16:]
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def status_class(status: Optional[str]) -> str:
    s = (status or "").strip().lower()
    if not s or s in ("not listed", "active", "available", "probable"):
        return "NL"
    if s.startswith("out") or s.startswith("susp") or s in ("injured reserve", "ir", "inactive"):
        return "OUT"
    return "DTD"   # day-to-day, questionable, doubtful, game-time decision


def own_key(status: Optional[str], games_missed_before: int) -> str:
    return status_class(status) + ("|g0" if int(games_missed_before or 0) == 0 else "|g1+")


def sit_prob(key: str, min_to_tip: float) -> float:
    """Sit probability from the horizon at or just outside the current time to tip."""
    row = SIT_RATE.get(key, SIT_RATE["NL|g1+"])
    idx = 0
    for i, h in enumerate(HORIZONS):
        if min_to_tip <= h:
            idx = i
    return float(row[idx])


def max_status_age(min_to_tip: float) -> float:
    for lower, age in STATUS_MAX_AGE_MIN:
        if min_to_tip > lower:
            return age
    return STATUS_MAX_AGE_MIN[-1][1]


# --------------------------------------------------------------------------- event differ
def load_espn(path: Path) -> Dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    players: Dict[str, Dict[str, Any]] = {}
    for team in data.get("injuries") or []:
        for inj in team.get("injuries") or []:
            ath = inj.get("athlete") or {}
            href = ((ath.get("links") or [{}])[0] or {}).get("href") or ""
            pid = href.split("/id/")[1].split("/")[0] if "/id/" in href else (ath.get("displayName") or "")
            fantasy = ((inj.get("details") or {}).get("fantasyStatus") or {}).get("abbreviation")
            players[pid] = {
                "name": ath.get("displayName"),
                "team": (ath.get("team") or {}).get("abbreviation"),
                "state": "%s/%s" % (inj.get("status"), fantasy or "-"),
                "status": inj.get("status"),
                "stamp": parse_ts(inj.get("date")),
            }
    return {"ts": parse_ts(data.get("timestamp")), "players": players}


def diff_events(prev: Dict[str, Any], cur: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Status events between two consecutive snapshots (same definitions as ev.jsonl)."""
    out: List[Dict[str, Any]] = []
    pp, cp = prev["players"], cur["players"]
    for pid, c in cp.items():
        p = pp.get(pid)
        if p is None:
            ty, fr = "new", "NL"
        elif p["state"] != c["state"]:
            ty, fr = "chg", p["state"]
        elif p["stamp"] != c["stamp"]:
            ty, fr = "upd", p["state"]
        else:
            continue
        out.append({"ty": ty, "fr": fr, "to": c["state"], "id": pid, "nm": c["name"], "t": c["team"],
                    "d": c["stamp"], "tprev": prev["ts"], "tseen": cur["ts"],
                    "fresh": bool(c["stamp"] and prev["ts"] and c["stamp"] > prev["ts"] - 900)})
    for pid, p in pp.items():
        if pid not in cp:
            out.append({"ty": "clr", "fr": p["state"], "to": "NL", "id": pid, "nm": p["name"], "t": p["team"],
                        "d": None, "tprev": prev["ts"], "tseen": cur["ts"], "fresh": True})
    return out


def is_s1(event: Dict[str, Any], base_minutes: Optional[float]) -> bool:
    """S1 = a rotation player (>= 20 min) newly Out, or the same player coming back."""
    if base_minutes is None or base_minutes < S1_MIN_BASE_MIN or not event.get("fresh"):
        return False
    to_out = status_class(event["to"].split("/")[0]) == "OUT" and status_class(event["fr"].split("/")[0]) != "OUT"
    back = event["ty"] == "clr" or (status_class(event["fr"].split("/")[0]) == "OUT"
                                    and status_class(event["to"].split("/")[0]) != "OUT")
    return to_out or back


# --------------------------------------------------------------------------- the gate
def timing_gate(leg: Dict[str, Any], now: float, ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Shadow decision for one leg.

    leg: sport, kind ('yes_floor' | 'no_ceiling' | 'game_line'), player_id, team, opp, tip,
         t_price, t_model, protected (bool)
    ctx: status_ts, own_status, own_gap, s1_events [{team, stamp, seen}],
         second_source_ts (official edition / inactives / confirmed lineup),
         own_market_quote_ts (last time the player's own Kalshi market had a two-sided quote)
    """
    codes: List[str] = []
    status = "PASS"
    release_at: Optional[float] = None

    def bump(code: str, level: str) -> None:
        nonlocal status
        codes.append(code)
        if ORDER[level] > ORDER[status]:
            status = level

    mtt = (leg["tip"] - now) / 60.0
    # T1 status freshness
    st_ts = ctx.get("status_ts")
    age = None if st_ts is None else (now - st_ts) / 60.0
    if age is None:
        bump("T1_STATUS_MISSING", "UNVERIFIED")
    elif age > max_status_age(mtt):
        bump("T1_STATUS_STALE", "FLAG" if mtt > LATE_WINDOW_MIN else "BLOCK")

    # T2 quiet period and re-quote after an S1 event on either team
    teams = {leg.get("team"), leg.get("opp")} if leg.get("kind") == "game_line" else {leg.get("team")}
    evs = [e for e in ctx.get("s1_events") or [] if e.get("team") in teams or
           (leg.get("kind") == "game_line" and e.get("team") in (leg.get("team"), leg.get("opp")))]
    if evs:
        last = max((e.get("stamp") or e.get("seen") or 0.0) for e in evs)
        last_seen = max((e.get("seen") or e.get("stamp") or 0.0) for e in evs)
        if now - last < QUIET_MIN * 60.0:
            release_at = last + QUIET_MIN * 60.0
            bump("T2_QUIET_PERIOD", "HOLD")
        if leg.get("t_price") is not None and leg["t_price"] < last + QUIET_MIN * 60.0:
            bump("T2_PRICE_PREDATES_NEWS", "BLOCK" if leg.get("kind") == "game_line" else "HOLD")
        # T3b model must postdate the capture of the last S1 event
        if leg.get("t_model") is not None and leg["t_model"] < last_seen:
            bump("T3_MODEL_PREDATES_NEWS", "BLOCK")
        if leg.get("kind") == "no_ceiling":
            bump("CEILING_TEAMMATE_OUT", "FLAG")   # replace with a different player, never a tighter rung

    # T3a model age
    if leg.get("t_model") is None:
        bump("T3_MODEL_TIME_MISSING", "UNVERIFIED")
    elif (now - leg["t_model"]) / 60.0 > MODEL_MAX_AGE_MIN:
        bump("T3_MODEL_STALE", "FLAG")

    # T4 own-player class
    p_sit = None
    if leg.get("player_id"):
        key = own_key(ctx.get("own_status"), ctx.get("own_gap") or 0)
        p_sit = sit_prob(key, max(mtt, 0.0))
        if p_sit >= SIT_BLOCK:
            bump("T4_OWN_" + key.replace("|", "_").replace("+", "PLUS"),
                 "BLOCK" if leg.get("kind") == "yes_floor" else "FLAG")
        if leg.get("kind") == "yes_floor" and not leg.get("protected"):
            bump("PROT_MISSING", "BLOCK")       # standing rule: *PROT on every YES player prop
        # T6 second source inside the late window
        if mtt <= LATE_WINDOW_MIN:
            s2 = ctx.get("second_source_ts")
            q = ctx.get("own_market_quote_ts")
            ok2 = s2 is not None and (now - s2) / 60.0 <= SECOND_SOURCE_MAX_AGE_MIN
            okq = q is not None and (now - q) / 60.0 <= OWN_MARKET_QUOTE_MAX_AGE_MIN
            if not (ok2 or okq):
                bump("T6_NO_SECOND_SOURCE", "FLAG")
            if q is not None and not okq:
                bump("T6_OWN_MARKET_DARK", "BLOCK")

    return {"status": status, "codes": codes, "release_at": release_at, "p_sit": p_sit,
            "min_to_tip": round(mtt, 1), "status_age_min": None if age is None else round(age, 1),
            "model_age_min": None if leg.get("t_model") is None else round((now - leg["t_model"]) / 60.0, 1)}


def shadow_row(leg: Dict[str, Any], now: float, ctx: Dict[str, Any]) -> Dict[str, Any]:
    g = timing_gate(leg, now, ctx)
    return {"schema": "injury_timing_shadow_v1",
            "logged_at_utc": datetime.fromtimestamp(now, tz=timezone.utc).isoformat(),
            "leg": {k: leg.get(k) for k in ("sport", "kind", "ticker", "side", "player_id", "team", "opp", "tip",
                                             "t_price", "t_model", "protected", "mid", "ask", "cal_p")},
            "ctx": {k: ctx.get(k) for k in ("status_ts", "own_status", "own_gap", "second_source_ts",
                                             "own_market_quote_ts")},
            "s1_events": ctx.get("s1_events") or [],
            "gate": g, "enforced": False}


# --------------------------------------------------------------------------- sharp replay
def sharp_latency_replay(events: Iterable[Dict[str, Any]], parquet_glob: str,
                         books: Sequence[str] = ("pinnacle", "circasports", "betonlineag",
                                                 "draftkings", "fanduel", "betmgm"),
                         pre_min: float = 180.0, post_min: float = 180.0) -> List[Dict[str, Any]]:
    """First-move time of each book around each S1 event (featured lines only).

    events: dicts with home_team, away_team (Odds API full names), tip (epoch), d (stamp epoch), id.
    Columns used (read from the parquet footer on 2026-12-26): snapshot_ts, event_id,
    commence_time, home_team, away_team, bookmaker, book_last_update, market, outcome, point, price.
    A move is dated to book_last_update of the first snapshot that shows it, so each latency is
    bracketed by [previous snapshot's book_last_update, this one]; both ends are returned.
    """
    import duckdb  # local import: not available in the research runner

    con = duckdb.connect()
    out: List[Dict[str, Any]] = []
    for ev in events:
        rows = con.execute(
            """
            SELECT bookmaker, market, outcome, point, price,
                   epoch(CAST(snapshot_ts AS TIMESTAMP)) AS snap,
                   epoch(CAST(book_last_update AS TIMESTAMP)) AS upd
            FROM read_parquet(?, union_by_name = true)
            WHERE home_team = ? AND away_team = ?
              AND market IN ('h2h', 'spreads', 'totals')
              AND abs(epoch(CAST(commence_time AS TIMESTAMP)) - ?) < 6 * 3600
              AND epoch(CAST(snapshot_ts AS TIMESTAMP)) BETWEEN ? AND ?
            ORDER BY snap
            """,
            [parquet_glob, ev["home_team"], ev["away_team"], ev["tip"],
             ev["d"] - pre_min * 60, min(ev["tip"], ev["d"] + post_min * 60)],
        ).fetchall()
        series: Dict[tuple, List[tuple]] = {}
        for book, market, outcome, point, price, snap, upd in rows:
            if book not in books:
                continue
            if market == "h2h":
                if outcome != ev["home_team"]:
                    continue
                val = 1.0 / float(price)            # raw implied probability, home side
                thr = 0.02
            elif market == "spreads":
                if outcome != ev["home_team"]:
                    continue
                val, thr = float(point), 0.5
            else:
                if str(outcome).lower() != "over":
                    continue
                val, thr = float(point), 1.0
            series.setdefault((book, market, thr), []).append((snap, upd, val))
        for (book, market, thr), pts in series.items():
            base = [p for p in pts if p[1] is not None and p[1] < ev["d"] - 300]
            if not base:
                continue
            b = base[-1]
            first = None
            prev_upd = b[1]
            for snap, upd, val in pts:
                if snap <= b[0]:
                    continue
                if abs(val - b[2]) >= thr:
                    first = (prev_upd, upd, val)
                    break
                prev_upd = upd
            out.append({"event": ev.get("id"), "book": book, "market": market, "base": b[2],
                        "moved": first is not None,
                        "lat_lo_min": None if first is None else round((first[0] - ev["d"]) / 60.0, 1),
                        "lat_hi_min": None if first is None else round((first[1] - ev["d"]) / 60.0, 1),
                        "new": None if first is None else first[2]})
    return out


# --------------------------------------------------------------------------- self-check
def _self_check() -> None:
    now = 1_000_000.0
    leg = {"sport": "nba", "kind": "yes_floor", "player_id": "1", "team": "AAA", "opp": "BBB",
           "tip": now + 50 * 60, "t_price": now - 60, "t_model": now - 20 * 60, "protected": True}
    ctx = {"status_ts": now - 120, "own_status": None, "own_gap": 0, "s1_events": [],
           "second_source_ts": now - 300, "own_market_quote_ts": now - 30}
    assert timing_gate(leg, now, ctx)["status"] == "PASS"
    ctx2 = dict(ctx, own_status="Day-To-Day")
    assert timing_gate(leg, now, ctx2)["status"] == "BLOCK"
    ctx3 = dict(ctx, s1_events=[{"team": "AAA", "stamp": now - 5 * 60, "seen": now - 60}])
    g = timing_gate(leg, now, ctx3)
    assert g["status"] == "BLOCK" and "T2_QUIET_PERIOD" in g["codes"] and "T3_MODEL_PREDATES_NEWS" in g["codes"]
    ctx4 = dict(ctx, status_ts=now - 20 * 60)
    assert timing_gate(leg, now, ctx4)["status"] == "BLOCK"      # 20-minute-old status inside T-90
    print("self-check ok")


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 3:
        for e in diff_events(load_espn(Path(sys.argv[1])), load_espn(Path(sys.argv[2]))):
            print(json.dumps(e))
    else:
        _self_check()
