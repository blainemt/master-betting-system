#!/usr/bin/env python3
"""CLA-595 prototype: NFL-05 opponent blitz rate x live sharp-market / injury gate.

STATUS: research prototype, NOT EXECUTED (python script execution was refused in
the parallel runner). Standard library only. Shadow-only: it never changes a leg
probability, never places, never sends an RFQ. It reads pre-built inputs and
writes one JSONL shadow row per candidate NFL leg.

Design (see report section 5):
  * The opponent-blitz twin is a *descriptor*, not a price input. Five briefs
    (CLA-131, 221, 595 and two FTN studies) found no pre-game effect on 90%+
    legs, so `p_used` is always the incoming leg probability (market mid anchor).
  * Sharp steam is an *identity alarm*: an implied-team-total drop of >= 2.5
    points open->now was a starter change 22 of 32 times (CLA-591). The gate
    HOLDs that team's QB and receiving legs until the starter is confirmed.
  * Staleness: every input carries an as-of time; any stale input -> HOLD.
  * In-game state is never a boost. NFL legs bought after kickoff are BLOCKED
    (placed in-game NFL legs: 35 of 51 hit at ~81c asks).

Inputs (all JSON/JSONL, paths passed on the command line):
  --legs     candidate legs: {ticker, side, sport, market, player_id, team, opp,
             game_id, kickoff_utc, p_leg, ask, prot}
  --lines    sharp line snapshots: {game_id, team, ts_utc, book, itt,
             market_last_update_utc}  (open = first snapshot 2-8 days out)
  --blitz    as-of opponent blitz rows: {game_id, team, bz16r, prr, r_ypd,
             asof_utc}
  --starters confirmed starters: {game_id, team, qb_id, source, ts_utc}
  --out      shadow JSONL output
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional

SCHEMA = "cla595.nfl05.live.v1"

# ---- thresholds (all from report section 5.2) ----
OPEN_MIN_DAYS = 2.0           # open snapshot window, days before kickoff
OPEN_MAX_DAYS = 8.0
STEAM_ALARM_PTS = -2.5        # ITT drop that triggers the identity alarm
STEAM_WATCH_PTS = -1.5        # logged only
MAX_LINE_AGE_MIN = 10.0       # our snapshot age at decision time
MAX_BOOK_UPDATE_AGE_MIN = 20.0  # Pinnacle market_last_update age
MAX_BLITZ_ASOF_DAYS = 8.0     # blitz row must be built after the previous game
MAX_STARTER_AGE_MIN = 90.0    # starter confirmation age
KALSHI_NEWS_LAG_MIN = 20.0    # Kalshi lags ESPN news 10-20 min (CLA-114)
PROT_YES_MIN_ASK = 0.96       # standing *PROT YES floor (CLA-276/296)
HI_BLITZ_RANK = 0.6667
LO_BLITZ_RANK = 0.3334
PASSING_GAME_MARKETS = {"KXNFLPASSYDS", "KXNFLRECYDS", "KXNFLREC", "KXNFLPASSTDS",
                        "KXNFLATTD", "KXNFLRUSHYDS"}


def parse_ts(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    s = s.replace("Z", "+00:00")
    dt = datetime.fromisoformat(s)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def minutes(a: datetime, b: datetime) -> float:
    return (a - b).total_seconds() / 60.0


def read_jsonl(path: Optional[str]) -> List[dict]:
    if not path:
        return []
    out = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def tercile(rank: Optional[float]) -> str:
    if rank is None:
        return "na"
    if rank < LO_BLITZ_RANK:
        return "lo"
    if rank < HI_BLITZ_RANK:
        return "mid"
    return "hi"


@dataclass
class LineState:
    itt_open: Optional[float] = None
    itt_now: Optional[float] = None
    ts_open: Optional[str] = None
    ts_now: Optional[str] = None
    book_update_age_min: Optional[float] = None
    snapshot_age_min: Optional[float] = None

    @property
    def move(self) -> Optional[float]:
        if self.itt_open is None or self.itt_now is None:
            return None
        return self.itt_now - self.itt_open


def line_state(rows: Iterable[dict], game_id: str, team: str,
               kickoff: datetime, now: datetime) -> LineState:
    """Open = latest snapshot 2-8 days before kickoff; now = latest at or before `now`."""
    mine = [r for r in rows if r.get("game_id") == game_id and r.get("team") == team
            and r.get("itt") is not None]
    st = LineState()
    opens = []
    nows = []
    for r in mine:
        ts = parse_ts(r["ts_utc"])
        if ts is None or ts > now:
            continue
        days_out = minutes(kickoff, ts) / 1440.0
        if OPEN_MIN_DAYS <= days_out <= OPEN_MAX_DAYS:
            opens.append((ts, r))
        nows.append((ts, r))
    if opens:
        ts, r = max(opens, key=lambda x: x[0])
        st.itt_open, st.ts_open = float(r["itt"]), r["ts_utc"]
    if nows:
        ts, r = max(nows, key=lambda x: x[0])
        st.itt_now, st.ts_now = float(r["itt"]), r["ts_utc"]
        st.snapshot_age_min = round(minutes(now, ts), 1)
        mlu = parse_ts(r.get("market_last_update_utc"))
        if mlu is not None:
            st.book_update_age_min = round(minutes(now, mlu), 1)
    return st


@dataclass
class ShadowRow:
    schema: str
    decided_utc: str
    ticker: str
    side: str
    game_id: str
    team: str
    market: str
    prot: bool
    p_leg: Optional[float]
    p_used: Optional[float]
    ask: Optional[float]
    mins_to_kick: float
    opp_bz16r: Optional[float]
    opp_prr: Optional[float]
    qb_r_ypd: Optional[float]
    blitz_bucket: str
    itt_open: Optional[float]
    itt_now: Optional[float]
    itt_move: Optional[float]
    steam_flag: str
    line_snapshot_age_min: Optional[float]
    book_update_age_min: Optional[float]
    blitz_asof_age_days: Optional[float]
    starter_confirmed: Optional[bool]
    starter_age_min: Optional[float]
    action: str
    reasons: List[str] = field(default_factory=list)


def decide(leg: dict, lines: List[dict], blitz: Dict[str, dict],
           starters: Dict[str, dict], now: datetime) -> ShadowRow:
    kickoff = parse_ts(leg["kickoff_utc"])
    assert kickoff is not None
    gid, team = leg["game_id"], leg["team"]
    mtk = round(minutes(kickoff, now), 1)
    ls = line_state(lines, gid, team, kickoff, now)
    b = blitz.get(f"{gid}|{team}", {})
    st = starters.get(f"{gid}|{team}")
    reasons: List[str] = []
    action = "PASS"

    def worst(new: str) -> None:
        nonlocal action
        order = {"PASS": 0, "WATCH": 1, "HOLD": 2, "BLOCK": 3}
        if order[new] > order[action]:
            action = new

    # 1. in-game: never a boost, always a block for NFL player legs
    if mtk <= 0:
        worst("BLOCK")
        reasons.append("in_game_nfl_leg")

    # 2. standing *PROT YES rule
    if leg.get("side") == "yes" and leg.get("prot") and (leg.get("ask") or 0) < PROT_YES_MIN_ASK:
        worst("BLOCK")
        reasons.append("prot_yes_ask_below_96c")

    # 3. staleness of the sharp line
    if ls.snapshot_age_min is None:
        worst("HOLD")
        reasons.append("no_line_snapshot")
    elif ls.snapshot_age_min > MAX_LINE_AGE_MIN:
        worst("HOLD")
        reasons.append("line_snapshot_stale")
    if ls.book_update_age_min is not None and ls.book_update_age_min > MAX_BOOK_UPDATE_AGE_MIN:
        worst("HOLD")
        reasons.append("book_update_stale")

    # 4. steam = identity alarm (QB/receiving/rushing legs of that team)
    mv = ls.move
    steam = "none"
    if mv is not None and mv <= STEAM_ALARM_PTS:
        steam = "alarm"
    elif mv is not None and mv <= STEAM_WATCH_PTS:
        steam = "watch"
    starter_ok: Optional[bool] = None
    starter_age: Optional[float] = None
    if st is not None:
        ts = parse_ts(st.get("ts_utc"))
        starter_age = round(minutes(now, ts), 1) if ts else None
        starter_ok = starter_age is not None and starter_age <= MAX_STARTER_AGE_MIN
    if leg.get("market") in PASSING_GAME_MARKETS:
        if steam == "alarm" and not starter_ok:
            worst("HOLD")
            reasons.append("steam_alarm_unconfirmed_starter")
        elif steam == "alarm":
            worst("WATCH")
            reasons.append("steam_alarm_starter_confirmed")
        elif steam == "watch":
            worst("WATCH")
            reasons.append("steam_watch")
        # Kalshi lags ESPN news; a fresh starter change inside the lag window
        # means the Kalshi ask may still be pre-news.
        if st is not None and st.get("changed") and starter_age is not None \
                and starter_age < KALSHI_NEWS_LAG_MIN:
            worst("HOLD")
            reasons.append("starter_change_inside_kalshi_lag")

    # 5. blitz twin: descriptor only
    bz_age = None
    asof = parse_ts(b.get("asof_utc"))
    if asof is not None:
        bz_age = round(minutes(kickoff, asof) / 1440.0, 2)
        if bz_age > MAX_BLITZ_ASOF_DAYS:
            reasons.append("blitz_row_stale_logged_only")
    bucket = tercile(b.get("bz16r"))

    return ShadowRow(
        schema=SCHEMA, decided_utc=now.isoformat(), ticker=leg["ticker"],
        side=leg.get("side", "yes"), game_id=gid, team=team,
        market=leg.get("market", ""), prot=bool(leg.get("prot")),
        p_leg=leg.get("p_leg"), p_used=leg.get("p_leg"),  # never shifted
        ask=leg.get("ask"), mins_to_kick=mtk,
        opp_bz16r=b.get("bz16r"), opp_prr=b.get("prr"), qb_r_ypd=b.get("r_ypd"),
        blitz_bucket=bucket, itt_open=ls.itt_open, itt_now=ls.itt_now,
        itt_move=None if mv is None else round(mv, 2), steam_flag=steam,
        line_snapshot_age_min=ls.snapshot_age_min,
        book_update_age_min=ls.book_update_age_min,
        blitz_asof_age_days=bz_age, starter_confirmed=starter_ok,
        starter_age_min=starter_age, action=action, reasons=reasons)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--legs", required=True)
    ap.add_argument("--lines", required=True)
    ap.add_argument("--blitz", required=True)
    ap.add_argument("--starters", default=None)
    ap.add_argument("--now", default=None, help="ISO time; default = current UTC")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    now = parse_ts(a.now) if a.now else datetime.now(timezone.utc)
    legs = [l for l in read_jsonl(a.legs) if l.get("sport", "nfl").lower() == "nfl"]
    lines = read_jsonl(a.lines)
    blitz = {f"{r['game_id']}|{r['team']}": r for r in read_jsonl(a.blitz)}
    starters = {f"{r['game_id']}|{r['team']}": r for r in read_jsonl(a.starters)}
    n = 0
    with open(a.out, "w", encoding="utf-8") as fh:
        for leg in legs:
            row = decide(leg, lines, blitz, starters, now)
            fh.write(json.dumps(asdict(row), sort_keys=True) + "\n")
            n += 1
    print(f"wrote {n} shadow rows to {a.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
