#!/usr/bin/env python3
"""CLA-889 shadow leg gate (schema cla889.gate_leg.v1).

STATUS: UNEXECUTED.  Python needed approval in the runner that produced this
file, so this module has never been imported, run or tested.  Every number in
the CLA-889 report comes from the jq programs in README.md, not from this file.
Run `python3 cla889_live_gate.py --selftest` before trusting any line of it.

Scope: research / shadow only.  This module scores ONE candidate Kalshi leg at
submit time and returns a verdict row.  It has no network code, writes no file,
and contains no order, RFQ or placement code.  It must not be imported by the
live placer until Blaine has seen the forward shadow results and said yes.

Standing rules encoded (not changed here):
  * six core sports only; NCAAB legs stay off live tickets;
  * every YES player prop must be a *PROT market (suffix test on the SERIES
    token, never a substring test on the ticker: the player name "Protas"
    contains "PROT");
  * a *PROT YES floor needs a 96c+ ask;
  * when a leg fails, switch to a different player, never to a tighter rung.

Input leg (dict).  Prices are decimals in [0, 1]; timestamps are Unix seconds.
  sport              "NBA" | "NFL" | "NHL" | "NCAAB" | "NCAAF" | "MLB"
  ticker             Kalshi ticker; series = ticker.split("-")[0] unless "series" given
  series             optional series token
  side               "yes" | "no"            (default "yes", as in the placer)
  is_player_prop     bool                    (missing -> True, fail closed for the *PROT rule)
  ask, bid           own-book quote at submit
  quote_ts           when that quote was read
  std_ask, std_bid   standard-twin quote for a *PROT leg (telemetry only)
  std_quote_ts       when the twin quote was read
  now_ts             scoring time
  start_ts           scheduled start;  start_verified must be True
  elapsed_live_min   minutes of play elapsed (only needed in play)
  ticket_mode        "pregame" | "live"      (default "pregame")
  floor              requested probability floor (default 0.90)
  book_mv            team-signed DraftKings spread move, now - open, in points;
                     positive = the line moved AGAINST the player's team.
                     Or give book_spread_open and book_spread_now (team-signed).
  book_fetched_ts    when the sportsbook line was fetched (Odds API 5-minute feed)
  news_inflight      True when teammate-out news is public but not yet in our snapshot
  injury_fetched_ts  when the injury report was last fetched
  requotes_used      re-quotes already spent on this leg (default 0)
  slate              "YYYY-MM-DD"

Verdicts: PASS, HOLD (refresh inputs and re-run), REQUOTE (read the quote again,
at most once for a mid failure), BLOCK.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "cla889.gate_leg.v1"
CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")

DEFAULT_FLOOR = 0.90
ANCHOR_ASK_C = 96          # *PROT YES anchor rule, whole cents
ONE_SIDED_BID_C = 30       # a bid under 30c is a one-sided book
QUOTE_MAX_AGE_S = 60       # own quote must be from the submit moment
BOOK_MAX_AGE_S = 600       # two polls of the 5-minute sportsbook feed
INJURY_MAX_AGE_S = 900     # injury fetch must be at most 15 minutes old
EARLY_LIVE_MIN = 20        # first 20 minutes of play are blocked outright
RECHECK_LEAD_MIN = 180     # a PASS more than 3 h before start is re-checked near T-60
MAX_REQUOTES = 1           # one bounded re-read, then switch player


def _num(x: Any) -> Optional[float]:
    """Return x as a float when it is a real number (bool is rejected), else None."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    return float(x)


def _cents(p: Optional[float]) -> Optional[int]:
    """Price in whole cents."""
    if p is None:
        return None
    return int(round(p * 100))


def _half_cents(bid: Optional[float], ask: Optional[float]) -> Optional[int]:
    """Mid in half-cents: (bid + ask) / 2 * 200 == (bid + ask) * 100, as an integer.

    Integer half-cents avoid the float trap (0.91 + 0.89) / 2 == 0.8999999999999999.
    """
    if bid is None or ask is None:
        return None
    return int(round((bid + ask) * 100))


def _mid(bid: Optional[float], ask: Optional[float]) -> Optional[float]:
    hc = _half_cents(bid, ask)
    if hc is None:
        return None
    return hc / 200.0


def _width_c(bid: Optional[float], ask: Optional[float]) -> Optional[int]:
    if bid is None or ask is None:
        return None
    return _cents(ask) - _cents(bid)


def _age(now_ts: Optional[float], ts: Optional[float]) -> Optional[float]:
    """Age in seconds.  A timestamp from the future is a clock conflict -> unknown."""
    if now_ts is None or ts is None:
        return None
    age = now_ts - ts
    if age < 0:
        return None
    return age


def _series(leg: Dict[str, Any]) -> str:
    s = leg.get("series")
    if not s:
        s = str(leg.get("ticker") or "").split("-")[0]
    return str(s).upper()


def _classify(side: str, is_prop: bool, prot: bool) -> str:
    if is_prop:
        if side == "yes":
            return "PROT_YES" if prot else "PLAYER_YES_UNPROT"
        return "PLAYER_NO"
    return "GAMELINE_YES" if side == "yes" else "GAMELINE_NO"


def _book_state(leg: Dict[str, Any], now_ts: Optional[float]) -> Tuple[str, Optional[float], Optional[float]]:
    """(state, mv, age_s).  A missing or stale line is NOT_EVALUATED, never FLAT."""
    mv = _num(leg.get("book_mv"))
    if mv is None:
        o = _num(leg.get("book_spread_open"))
        c = _num(leg.get("book_spread_now"))
        if o is not None and c is not None:
            mv = c - o
    age = _age(now_ts, _num(leg.get("book_fetched_ts")))
    if mv is None or age is None or age > BOOK_MAX_AGE_S:
        return "NOT_EVALUATED", mv, age
    if mv >= 1:
        return "AGAINST", mv, age
    if mv <= -1:
        return "TOWARD", mv, age
    return "FLAT", mv, age


def _news_state(leg: Dict[str, Any], now_ts: Optional[float]) -> Tuple[str, Optional[float]]:
    """(state, injury_age_s)."""
    age = _age(now_ts, _num(leg.get("injury_fetched_ts")))
    if leg.get("news_inflight") is True:
        return "INFLIGHT", age
    if age is None or age > INJURY_MAX_AGE_S:
        return "NOT_EVALUATED", age
    return "CLEAR", age


def gate_leg(leg: Dict[str, Any]) -> Dict[str, Any]:
    """Score one candidate leg.  Returns one cla889.gate_leg.v1 row (a dict)."""
    sport = str(leg.get("sport") or "").upper()
    side = str(leg.get("side") or "yes").lower()
    series = _series(leg)
    prot = series.endswith("PROT")          # suffix test on the series token only
    ip = leg.get("is_player_prop")
    is_prop = True if ip is None else bool(ip)
    cls = _classify(side, is_prop, prot)

    floor = _num(leg.get("floor"))
    if floor is None:
        floor = DEFAULT_FLOOR
    floor_hc = int(round(floor * 200))      # floor in half-cents

    ask = _num(leg.get("ask"))
    bid = _num(leg.get("bid"))
    std_ask = _num(leg.get("std_ask"))
    std_bid = _num(leg.get("std_bid"))
    mid = _mid(bid, ask)
    std_mid = _mid(std_bid, std_ask)

    now_ts = _num(leg.get("now_ts"))
    start_ts = _num(leg.get("start_ts"))
    start_ok = leg.get("start_verified") is True and start_ts is not None and now_ts is not None
    elapsed = _num(leg.get("elapsed_live_min"))

    if not start_ok:
        phase = "UNKNOWN"
        lead_min = None
    else:
        lead_min = round((start_ts - now_ts) / 60.0, 1)
        phase = "PRE" if now_ts < start_ts else "LIVE"

    quote_age_s = _age(now_ts, _num(leg.get("quote_ts")))
    std_quote_age_s = _age(now_ts, _num(leg.get("std_quote_ts")))
    book_state, book_mv, book_age_s = _book_state(leg, now_ts)
    news_state, injury_age_s = _news_state(leg, now_ts)

    asof = None
    if now_ts is not None:
        asof = datetime.fromtimestamp(now_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    labels: List[str] = []

    def row(verdict: str, reasons: List[str], p_ref: Optional[float] = None) -> Dict[str, Any]:
        return {
            "schema": SCHEMA,
            "asof_utc": asof,
            "slate": leg.get("slate"),
            "sport": sport,
            "ticker": leg.get("ticker"),
            "side": side,
            "cls": cls,
            "floor": floor,
            "ask": ask,
            "bid": bid,
            "mid": mid,
            "width_c": _width_c(bid, ask),
            "std_mid": std_mid,
            "std_width_c": _width_c(std_bid, std_ask),
            "p_ref": p_ref,
            "phase": phase,
            "lead_min": lead_min,
            "elapsed_live_min": elapsed,
            "quote_age_s": quote_age_s,
            "std_quote_age_s": std_quote_age_s,
            "book_state": book_state,
            "book_mv": book_mv,
            "book_age_s": book_age_s,
            "news_state": news_state,
            "injury_age_s": injury_age_s,
            "verdict": verdict,
            "reasons": list(reasons),
            "labels": list(labels),
            "prot_required": bool(side == "yes" and is_prop),
            "ncaab_excluded": bool(sport == "NCAAB"),
            "y": None,          # filled after grading; stays None while the holdout is sealed
        }

    def passed(reasons: List[str], p_ref: Optional[float]) -> Dict[str, Any]:
        if lead_min is not None and lead_min > RECHECK_LEAD_MIN:
            labels.append("RECHECK_AT_T60")
        return row("PASS", reasons, p_ref)

    # ---- hard rules, in order -------------------------------------------------
    # H0: six core sports only.
    if sport not in CORE_SPORTS:
        return row("BLOCK", ["SPORT_OUT_OF_SCOPE"])
    # H1: standing NCAAB exclusion on live tickets.
    if sport == "NCAAB":
        return row("BLOCK", ["NCAAB_EXCLUDED"])
    # H2: fail closed on an unknown or unverified start (and on a missing clock,
    #     because the phase cannot be computed without one).
    if not start_ok:
        return row("BLOCK", ["START_UNVERIFIED"])
    # H3: in-play.
    if now_ts >= start_ts:
        if elapsed is None or elapsed < EARLY_LIVE_MIN:
            return row("BLOCK", ["INPLAY_EARLY"])
        if str(leg.get("ticket_mode") or "pregame").lower() != "live":
            return row("BLOCK", ["INPLAY_ON_PREGAME_TICKET"])
        labels.append("LIVE")
    # H4: every YES player prop must be a *PROT market.
    if side == "yes" and is_prop and not prot:
        return row("BLOCK", ["YES_PROP_NOT_PROT"])
    # H5: no ask.
    if ask is None:
        return row("BLOCK", ["NO_ASK"])
    # H6: the own quote must be from the submit moment (unknown age counts as stale).
    if quote_age_s is None or quote_age_s > QUOTE_MAX_AGE_S:
        return row("REQUOTE", ["QUOTE_STALE"])

    ask_hc = 2 * _cents(ask)
    against = book_state == "AGAINST"

    # ---- (a) *PROT YES --------------------------------------------------------
    if cls == "PROT_YES":
        if _cents(ask) >= ANCHOR_ASK_C:
            # Anchors keep the ask as their reference.  A bad line state or an
            # unrefreshed injury report holds the leg for a refresh and a re-quote;
            # it does not block it.  A NOT_EVALUATED book state does not hold
            # (the sportsbook input is missing on most *PROT rows).
            if against or news_state in ("INFLIGHT", "NOT_EVALUATED"):
                return row("HOLD", ["ANCHOR_REFRESH"], ask)
            return passed(["ANCHOR_96"], ask)
        std_hc = _half_cents(std_bid, std_ask)
        if ask_hc >= floor_hc and std_hc is not None and std_hc < floor_hc:
            labels.append("ASK_PASSES_MID_FAILS")      # telemetry only
        if against:
            labels.append("S889_AGAINST")              # log only
        p_ref = ask if std_mid is None else min(ask, std_mid)   # post-mortem reference
        return row("BLOCK", ["PROT_LT96"], p_ref)

    # ---- (b) NHL player NO: ask anchor, no mid floor --------------------------
    if sport == "NHL" and cls == "PLAYER_NO":
        if ask_hc >= floor_hc:
            return passed(["NHL_NO_ASK_ANCHOR"], ask)
        return row("BLOCK", ["ASK_BELOW_FLOOR"], ask)

    # ---- (c) every other leg: floor on the own-book two-sided mid -------------
    if bid is None or _cents(bid) < ONE_SIDED_BID_C:
        return row("BLOCK", ["ONE_SIDED"])
    if side == "yes" and against:
        labels.append("S889_AGAINST")                  # log only
    mid_hc = _half_cents(bid, ask)
    if mid_hc < floor_hc:
        used = int(_num(leg.get("requotes_used")) or 0)
        if used < MAX_REQUOTES:
            return row("REQUOTE", ["MID_BELOW_FLOOR"], mid)
        return row("BLOCK", ["MID_BELOW_FLOOR_SWITCH_PLAYER"], mid)
    # TOWARD never upgrades a verdict: there is no boost branch.
    return passed(["MID_FLOOR"], mid)


# ------------------------------------------------------------------------------
# Self-test (never run; see STATUS at the top).  Fixtures use made-up January
# 2027 tickers so that no graded or sealed game is referenced.
# ------------------------------------------------------------------------------
_NOW = 1800000000.0


def _leg(**kw: Any) -> Dict[str, Any]:
    leg: Dict[str, Any] = {
        "sport": "NBA",
        "ticker": "KXNBAPTS-27JAN05BOSNYK-BOSJTATUM0-35",
        "side": "no",
        "is_player_prop": True,
        "ask": 0.93,
        "bid": 0.91,
        "now_ts": _NOW,
        "quote_ts": _NOW - 5,
        "start_ts": _NOW + 3600,
        "start_verified": True,
        "ticket_mode": "pregame",
        "book_spread_open": -4.5,
        "book_spread_now": -4.5,
        "book_fetched_ts": _NOW - 120,
        "news_inflight": False,
        "injury_fetched_ts": _NOW - 300,
        "requotes_used": 0,
        "slate": "2027-01-05",
    }
    leg.update(kw)
    return leg


_PROT_TK = "KXNBAPTSPROT-27JAN05BOSNYK-BOSJTATUM0-20"


def _selftest() -> int:
    n = 0

    # 1. plain pass on the own-book mid
    r = gate_leg(_leg())
    assert r["verdict"] == "PASS" and r["reasons"] == ["MID_FLOOR"], r
    assert r["mid"] == 0.92 and r["width_c"] == 2 and r["p_ref"] == 0.92, r
    assert r["phase"] == "PRE" and r["book_state"] == "FLAT" and r["news_state"] == "CLEAR", r
    assert r["schema"] == SCHEMA and r["y"] is None and r["labels"] == [], r
    n += 4

    # 2. mid below the floor: one re-quote, then switch player
    r = gate_leg(_leg(ask=0.91, bid=0.87))
    assert r["verdict"] == "REQUOTE" and r["reasons"] == ["MID_BELOW_FLOOR"], r
    r = gate_leg(_leg(ask=0.91, bid=0.87, requotes_used=1))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["MID_BELOW_FLOOR_SWITCH_PLAYER"], r
    n += 2

    # 3. float boundary: (0.91 + 0.89) / 2 must count as exactly 0.90
    r = gate_leg(_leg(ask=0.91, bid=0.89))
    assert r["verdict"] == "PASS" and r["mid"] == 0.90, r
    n += 1

    # 4. unprotected YES prop, and the Protas substring trap
    r = gate_leg(_leg(side="yes"))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["YES_PROP_NOT_PROT"] and r["prot_required"], r
    tk = "KXNHLPTS-27JAN05WSHNYR-WSHAPROTAS21-1"
    assert "PROT" in tk
    r = gate_leg(_leg(sport="NHL", ticker=tk, side="yes"))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["YES_PROP_NOT_PROT"], r
    n += 3

    # 5. *PROT YES anchor
    r = gate_leg(_leg(ticker=_PROT_TK, side="yes", ask=0.97, bid=0.93))
    assert r["cls"] == "PROT_YES" and r["verdict"] == "PASS" and r["reasons"] == ["ANCHOR_96"], r
    assert r["p_ref"] == 0.97, r
    n += 2

    # 6. anchor held on a line move against, on stale injuries, on news in flight
    r = gate_leg(_leg(ticker=_PROT_TK, side="yes", ask=0.97, bid=0.93, book_spread_now=-3.0))
    assert r["book_state"] == "AGAINST" and r["book_mv"] == 1.5, r
    assert r["verdict"] == "HOLD" and r["reasons"] == ["ANCHOR_REFRESH"], r
    r = gate_leg(_leg(ticker=_PROT_TK, side="yes", ask=0.97, bid=0.93, injury_fetched_ts=_NOW - 1200))
    assert r["news_state"] == "NOT_EVALUATED" and r["verdict"] == "HOLD", r
    r = gate_leg(_leg(ticker=_PROT_TK, side="yes", ask=0.97, bid=0.93, news_inflight=True))
    assert r["news_state"] == "INFLIGHT" and r["verdict"] == "HOLD", r
    n += 4

    # 7. *PROT YES under 96c: blocked, twin mid is telemetry, TOWARD is not a boost
    r = gate_leg(_leg(ticker=_PROT_TK, side="yes", ask=0.93, bid=0.89, std_ask=0.89, std_bid=0.87))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["PROT_LT96"], r
    assert "ASK_PASSES_MID_FAILS" in r["labels"] and r["std_mid"] == 0.88 and r["p_ref"] == 0.88, r
    r = gate_leg(_leg(ticker=_PROT_TK, side="yes", ask=0.93, bid=0.89, book_spread_now=-6.0))
    assert r["book_state"] == "TOWARD" and r["verdict"] == "BLOCK" and r["reasons"] == ["PROT_LT96"], r
    n += 3

    # 8. NHL player NO: ask anchor, no mid floor
    nhl = "KXNHLPTS-27JAN05WSHNYR-NYRAPANARIN10-2"
    r = gate_leg(_leg(sport="NHL", ticker=nhl, side="no", ask=0.91, bid=0.80))
    assert r["verdict"] == "PASS" and r["reasons"] == ["NHL_NO_ASK_ANCHOR"] and r["p_ref"] == 0.91, r
    r = gate_leg(_leg(sport="NHL", ticker=nhl, side="no", ask=0.89, bid=0.87))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["ASK_BELOW_FLOOR"], r
    n += 2

    # 9. scope, NCAAB, start
    r = gate_leg(_leg(sport="SOCCER"))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["SPORT_OUT_OF_SCOPE"], r
    r = gate_leg(_leg(sport="NCAAB"))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["NCAAB_EXCLUDED"] and r["ncaab_excluded"], r
    r = gate_leg(_leg(start_verified=False))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["START_UNVERIFIED"] and r["phase"] == "UNKNOWN", r
    r = gate_leg(_leg(start_ts=None))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["START_UNVERIFIED"], r
    n += 4

    # 10. in-play
    r = gate_leg(_leg(start_ts=_NOW - 600, elapsed_live_min=10))
    assert r["phase"] == "LIVE" and r["verdict"] == "BLOCK" and r["reasons"] == ["INPLAY_EARLY"], r
    r = gate_leg(_leg(start_ts=_NOW - 600))
    assert r["reasons"] == ["INPLAY_EARLY"], r
    r = gate_leg(_leg(start_ts=_NOW - 1800, elapsed_live_min=30))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["INPLAY_ON_PREGAME_TICKET"], r
    r = gate_leg(_leg(start_ts=_NOW - 1800, elapsed_live_min=30, ticket_mode="live"))
    assert r["verdict"] == "PASS" and r["labels"] == ["LIVE"], r
    n += 4

    # 11. quotes
    r = gate_leg(_leg(ask=None))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["NO_ASK"], r
    r = gate_leg(_leg(quote_ts=_NOW - 120))
    assert r["verdict"] == "REQUOTE" and r["reasons"] == ["QUOTE_STALE"], r
    r = gate_leg(_leg(bid=0.20))
    assert r["verdict"] == "BLOCK" and r["reasons"] == ["ONE_SIDED"], r
    n += 3

    # 12. a stale sportsbook line is NOT_EVALUATED, never FLAT; a NO leg still passes
    r = gate_leg(_leg(book_fetched_ts=_NOW - 1200))
    assert r["book_state"] == "NOT_EVALUATED" and r["verdict"] == "PASS", r
    n += 1

    # 13. early pass is flagged for a re-check near the start
    r = gate_leg(_leg(start_ts=_NOW + 4 * 3600))
    assert r["verdict"] == "PASS" and "RECHECK_AT_T60" in r["labels"] and r["lead_min"] == 240.0, r
    n += 1

    # 14. game-line YES in an AGAINST state: passes on its mid, logged only
    r = gate_leg(_leg(ticker="KXNBATOTAL-27JAN05BOSNYK-B205", side="yes", is_player_prop=False,
                      book_spread_now=-3.0))
    assert r["cls"] == "GAMELINE_YES" and r["verdict"] == "PASS" and "S889_AGAINST" in r["labels"], r
    n += 1

    return n


def main(argv: List[str]) -> int:
    if "--selftest" in argv:
        n = _selftest()
        print("cla889_live_gate selftest ok (%d asserts)" % n)
        return 0
    print("cla889_live_gate.py: shadow gate, schema %s. Use --selftest. Import gate_leg(leg) for shadow scoring." % SCHEMA)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
