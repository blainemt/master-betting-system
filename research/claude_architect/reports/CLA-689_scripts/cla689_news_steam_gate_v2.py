"""CLA-689 shadow gate v2: news-attributed steam flags for NBA legs (research only).

Status: NOT EXECUTED. This runner refuses python3; every number in the CLA-689
report comes from the inline jq programs in README.md. This file is a port of
those programs' logic, standard library only.

Changes against CLA-653's cla653_gap_live_gate.py:
  * news events come from the ESPN injury snapshots (data/raw/nba_v2/injuries)
    and are qualified by forecast or tracker projected minutes >= 20, both read
    before the event (no realised box score);
  * two event clocks: "stamp" (ESPN item date, CLA-653 definition) and "seen"
    (snapshot capture time <= placement quote, the only one a live gate knows);
  * coverage bit = at least one injury snapshot in the 4 hours before placement;
  * S653-1/S653-2 stay log-only; S653-2 is marked FAILED_FIRST_FORWARD;
  * new log-only flag S689_1_UPSTEAM90 (screen mid >= 0.90, mid rose >= 2c);
  * p_leg is always the placement mid. Nothing here raises or lowers a price.

Standing rules carried: Protected Picks on every Kalshi parlay; *PROT on every YES
player prop and *PROT YES needs a 96c+ placement ask; no NCAAB legs on live
tickets; Dabble slips are exactly 16 legs (a flagged leg is replaced, never
dropped); if a safer rung is capped, switch player, never step to a tighter rung;
stakes in dollars, shadow_stake_usd is always 0.0.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from typing import Iterable, Optional

SCHEMA = "cla689.news_steam.v2"
ESPN_TO_KALSHI = {"UTAH": "UTA", "GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "WSH": "WAS"}

STEAM_PTS = 0.02          # 2c mid move between screen and placement
MIN_QUAL = 20.0           # projected minutes for a qualifying Out event
COVER_WINDOW_S = 4 * 3600 # injury snapshot needed in the 4 h before placement
CLEAN_WIDTH = 0.0501
CLEAN_BID = 0.30
SCREEN_MID = 0.85
UPSTEAM_SCREEN_MID = 0.90


@dataclass
class OutEvent:
    athlete_id: str
    team: str           # Kalshi code
    game_id: str
    stamp: int          # ESPN item date, epoch seconds UTC
    seen: int           # snapshot capture time, epoch seconds UTC
    proj_min: float     # max(forecast projected minutes, tracker proj_min) in the 7 days before


@dataclass
class Leg:
    leg: str            # ticker:side
    game_id: str
    team: str           # player team, Kalshi code (ticker segment 3, first 3 chars)
    side: str
    t_screen: int       # epoch seconds UTC
    t_place: int
    a0: float
    b0: float
    a1: float
    b1: float
    is_prot_yes: bool = False
    sport: str = "nba"
    flags: list = field(default_factory=list)


def mid(a: float, b: float) -> float:
    return (a + b) / 2.0


def clean(a: Optional[float], b: Optional[float]) -> bool:
    return a is not None and b is not None and (a - b) <= CLEAN_WIDTH and b >= CLEAN_BID


def out_events_from_snapshots(rows: Iterable[dict]) -> list[dict]:
    """rows: {ts, tm, id, nm, st, d} from st689.jsonl. Returns raw Out transitions.

    An event is a row with status Out whose player was absent or not Out in the
    immediately preceding snapshot (global snapshot order). The first snapshot
    yields no events.
    """
    rows = [r for r in rows if r.get("id")]
    snaps = sorted({r["ts"] for r in rows})
    prev_of = {t: snaps[i - 1] for i, t in enumerate(snaps) if i > 0}
    by_player: dict[str, dict[int, dict]] = {}
    for r in rows:
        by_player.setdefault(r["id"], {})[r["ts"]] = r
    out = []
    for pid, series in by_player.items():
        for ts in sorted(series):
            if ts not in prev_of:
                continue
            cur = series[ts]
            prev = series.get(prev_of[ts])
            fr = prev["st"] if prev else "NL"
            if cur["st"] == "Out" and fr != "Out":
                out.append({"id": pid, "nm": cur["nm"], "t": cur["tm"], "fr": fr,
                            "d": cur.get("d"), "tprev": prev_of[ts], "tseen": ts})
    return out


def news_class(leg: Leg, events: list[OutEvent], clock: str) -> str:
    """clock = 'stamp' (CLA-653 definition) or 'seen' (live-knowable)."""
    ev = []
    for e in events:
        if e.game_id != leg.game_id or e.proj_min < MIN_QUAL:
            continue
        if not (leg.t_screen < e.stamp <= leg.t_place):
            continue
        if clock == "seen" and e.seen > leg.t_place:
            continue
        ev.append(e)
    if any(e.team == leg.team for e in ev):
        return "same_team"
    return "opp_team" if ev else "no_news"


def covered(leg: Leg, snapshot_times: list[int]) -> bool:
    return any(leg.t_place - COVER_WINDOW_S <= t <= leg.t_place for t in snapshot_times)


def evaluate(leg: Leg, events: list[OutEvent], snapshot_times: list[int]) -> dict:
    m0, m1 = mid(leg.a0, leg.b0), mid(leg.a1, leg.b1)
    drift = m1 - m0
    steam = "against" if drift <= -STEAM_PTS else ("with" if drift >= STEAM_PTS else "flat")
    cov = covered(leg, snapshot_times)
    nc_stamp = news_class(leg, events, "stamp") if cov else "unknown"
    nc_seen = news_class(leg, events, "seen") if cov else "unknown"
    flags = []
    screened = clean(leg.a0, leg.b0) and clean(leg.a1, leg.b1) and m0 >= SCREEN_MID and leg.a0 <= 0.99
    if screened and steam == "against":
        flags.append({"no_news": "S653_1_NONEWS_AGAINST", "unknown": "S653_NEWS_UNKNOWN_AGAINST"}
                     .get(nc_seen, "S653_2_NEWS_AGAINST"))
        if m1 < 0.90:
            flags.append("F_BELOW_90_AFTER_DRIFT")
    if screened and steam == "with" and m0 >= UPSTEAM_SCREEN_MID:
        flags.append("S689_1_UPSTEAM90")
    if leg.is_prot_yes and leg.a1 < 0.96:
        flags.append("R5_PROT_UNDER_96")  # inherited CLA-645 R5, blocks the leg
    return {
        "schema": SCHEMA, "leg": leg.leg, "sport": leg.sport, "side": leg.side,
        "is_prot_yes": leg.is_prot_yes, "t_screen": leg.t_screen, "t_place": leg.t_place,
        "mid_screen": round(m0, 4), "mid_place": round(m1, 4), "drift": round(drift, 4),
        "steam": steam, "news_covered": cov, "news_class_stamp": nc_stamp,
        "news_class_seen": nc_seen, "flags": flags, "p_leg": round(m1, 4),
        "action": "log_only", "shadow_stake_usd": 0.0, "y": None,
    }


def replace_preference(flagged: dict, pool: list[dict]) -> Optional[dict]:
    """Shadow-only replace suggestion: another game's flat-steam no-news leg with
    a placement mid at least as high. Never a tighter rung on the same player."""
    same_player = flagged["leg"].split(":")[0].rsplit("-", 1)[0]
    cands = [c for c in pool
             if c["steam"] == "flat" and c["news_class_seen"] == "no_news"
             and c["mid_place"] >= flagged["mid_place"]
             and c["leg"].split(":")[0].rsplit("-", 1)[0] != same_player
             and c["leg"].split("-")[1] != flagged["leg"].split("-")[1]]
    return max(cands, key=lambda c: c["mid_place"]) if cands else None


def brier(rows: list[dict], key: str = "p_leg") -> Optional[float]:
    rs = [r for r in rows if r.get("y") is not None]
    if not rs:
        return None
    return sum((r[key] - r["y"]) ** 2 for r in rs) / len(rs)


def game_clustered_se(rows: list[dict]) -> Optional[float]:
    rs = [r for r in rows if r.get("y") is not None]
    n = len(rs)
    if n == 0:
        return None
    mu = sum(r["y"] - r["p_leg"] for r in rs) / n
    groups: dict[str, float] = {}
    counts: dict[str, int] = {}
    for r in rs:
        g = r["leg"].split("-")[1]
        groups[g] = groups.get(g, 0.0) + (r["y"] - r["p_leg"])
        counts[g] = counts.get(g, 0) + 1
    s = [groups[g] - counts[g] * mu for g in groups]
    G = len(s)
    if G < 2:
        return None
    return math.sqrt(sum(x * x for x in s) * G / (G - 1)) / n


if __name__ == "__main__":
    import sys
    for line in sys.stdin:
        print(json.dumps(json.loads(line)))
