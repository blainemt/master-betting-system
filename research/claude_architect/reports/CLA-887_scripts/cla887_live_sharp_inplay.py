"""CLA-887 shadow stage: live/sharp flags for in-play NBA game-line quotes.

*** NOT EXECUTED. ***  python3 was refused in the runner that produced CLA-887,
so this file is a desk-written port of the jq stage ``s1_shadow.jq`` (which DID
run and wrote ``shadow_cla887_dec11_26.jsonl``).  Treat every line as untested
until ``test_cla887.py`` has been run and passes.

Research / shadow only.  Pure functions, standard library only: no network, no
database, no order placement.  Nothing here may be imported by production code
without Blaine's sign-off.

Replay mode (``live=False``) reproduces the jq stage field for field.
Live mode (``live=True``) adds the freshness checks from the report; they fail
closed, so a missing age is treated as stale:

* sharp line age (seconds since OUR fetch of the Odds API 5M feed, never the
  feed's ``last_update``, which is a poll stamp) must be <= 600, otherwise
  ``steam_align`` is ``NOT_EVALUATED`` (never ``FL``, never a pass by default);
* injury snapshot age must be <= 1,800 s, otherwise ``news_flag`` is ``None``
  and a pregame leg gets ``HOLD_NEWS_STALE``;
* in play, the Kalshi quote age must be <= 90 s, otherwise
  ``REQUOTE_STALE_QUOTE``;
* two-sided width above 5c is ``BLOCK_WIDTH`` (CLA-781), ahead of everything.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

SCHEMA = "cla887.live_sharp_inplay.v1"

# Kalshi team code -> ESPN team code (the other 24 NBA codes are identical).
TEAM_MAP = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}

SPREAD_TH = 1.0          # points of spread move that count as steam
TOTAL_TH = 2.0           # points of total move that count as steam
WIDTH_BLOCK = 0.0501     # YES ask + NO ask - 1 strictly above 5c
STALE_SCORE_PTS = 5.0    # cushion lost over the last 5-minute grid step
STALE_QUOTE_FALL = 0.01  # the mid must have fallen at least this much to count as repriced
NEWS_MIN = 20.0          # forecast minutes of players newly Out, seen in the final 6 h
EARLY_MIN = 60           # steam flags are only raised in the first 60 minutes

SHARP_MAX_AGE_S = 600
INJ_MAX_AGE_S = 1800
QUOTE_MAX_AGE_S = 90


def jq_round(x: float) -> int:
    """jq ``round``: half away from zero (Python's round() is half-to-even)."""
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def r3(x: float) -> float:
    """jq ``x*1000|round/1000``."""
    return jq_round(x * 1000) / 1000


def window(minutes_in_play: float) -> str:
    if minutes_in_play < 20:
        return "a0_20"
    if minutes_in_play < 60:
        return "b20_60"
    return "c60p"


def spread_team(ticker: str) -> str:
    """Letters of the third ticker segment, e.g. ``...-SAS20`` -> ``SAS``."""
    return "".join(ch for ch in ticker.split("-")[2] if not ch.isdigit())


def team_is_home(ticker: str, home_code: Optional[str]) -> bool:
    tm = spread_team(ticker)
    return TEAM_MAP.get(tm, tm) == home_code


def steam_pts(mkt: str, side: str, team_is_home_: bool,
              dsp: Optional[float], dtot: Optional[float]) -> Optional[float]:
    """Signed pregame book move in the contract's favour, in points.

    dsp  = close minus open of the HOME spread (negative = home more favoured).
    dtot = close minus open of the total.
    Spread YES on team T ("T wins by more than k") gains when the line moves
    toward T; NO is the mirror.  Total YES is the Over.
    """
    if dsp is None:
        return None
    sgn = 1 if side == "YES" else -1
    if mkt == "SPREAD":
        return (0 - dsp) * (1 if team_is_home_ else -1) * sgn
    if dtot is None:      # the jq stage would raise here; no such game in the Dec 11-26 data
        return None
    return dtot * sgn


def steam_align(mkt: str, side: str, team_is_home_: bool,
                dsp: Optional[float], dtot: Optional[float],
                sharp_age_s: Optional[float] = None, live: bool = False) -> str:
    """``AG`` (against), ``FL`` (flat), ``WI`` (with), ``NA`` or ``NOT_EVALUATED``."""
    if live and (sharp_age_s is None or sharp_age_s > SHARP_MAX_AGE_S):
        return "NOT_EVALUATED"
    al = steam_pts(mkt, side, team_is_home_, dsp, dtot)
    if al is None:
        return "NA"
    th = SPREAD_TH if mkt == "SPREAD" else TOTAL_TH
    if al <= -th:
        return "AG"
    if al >= th:
        return "WI"
    return "FL"


def stale_vs_score(mkt: str, has_prev: bool, cush: Optional[float], pcush: Optional[float],
                   mid: float, pmid: Optional[float]) -> bool:
    """Spread only: the score moved 5+ points against the contract over the last
    5-minute step and the mid did not fall by a full cent.  Needs the previous
    grid point; without it the check cannot fire (it is blind, not clean)."""
    if mkt != "SPREAD" or not has_prev or cush is None or pcush is None or pmid is None:
        return False
    return (cush - pcush) <= -STALE_SCORE_PTS and (mid - pmid) > -STALE_QUOTE_FALL


def gate_row(quote: Dict[str, Any], game: Dict[str, Any], live: bool = False) -> Dict[str, Any]:
    """Build one ``cla887.live_sharp_inplay.v1`` row.

    quote: an ``f887.jsonl`` row (d, e, gk, tk, side, mkt, cls, m, win, ask, mid,
           wq, y, cush, H, tipmid, hasp, pmid, pcush); live extras ``quote_age_s``
           and ``phase`` ("pregame" or "in_play").
    game:  ``g887.jsonl`` fields dsp, dtot, n6, f6; live extras ``sharp_age_s``
           and ``inj_age_s``.
    """
    mkt, side, m = quote["mkt"], quote["side"], quote["m"]
    home = team_is_home(quote["tk"], quote.get("H")) if mkt == "SPREAD" else False
    dsp, dtot = game.get("dsp"), game.get("dtot")

    sb = steam_align(mkt, side, home, dsp, dtot, game.get("sharp_age_s"), live)
    al = None if sb == "NOT_EVALUATED" else steam_pts(mkt, side, home, dsp, dtot)

    hasp = bool(quote.get("hasp"))
    mid, pmid, tipmid = quote["mid"], quote.get("pmid"), quote.get("tipmid")
    stale = stale_vs_score(mkt, hasp, quote.get("cush"), quote.get("pcush"), mid, pmid)

    n6, f6 = game.get("n6"), game.get("f6")
    news_flag: Optional[bool] = (f6 or 0) >= NEWS_MIN

    in_play = quote.get("phase", "in_play" if m > 0 else "pregame") == "in_play"
    inj_age, q_age = game.get("inj_age_s"), quote.get("quote_age_s")
    inj_stale = live and (inj_age is None or inj_age > INJ_MAX_AGE_S)
    quote_stale = live and in_play and (q_age is None or q_age > QUOTE_MAX_AGE_S)
    if inj_stale:
        news_flag = None

    if quote["wq"] > WIDTH_BLOCK:
        action = "BLOCK_WIDTH"
    elif quote_stale:
        action = "REQUOTE_STALE_QUOTE"
    elif stale:
        action = "REQUOTE_STALE_SCORE"
    elif inj_stale and not in_play:
        action = "HOLD_NEWS_STALE"
    else:
        action = "PASS"

    flags: List[str] = []
    if sb == "AG" and m < EARLY_MIN:
        flags.append("STEAM_AGAINST")
    if sb == "WI" and m < EARLY_MIN:
        flags.append("STEAM_WITH")
    if news_flag:
        flags.append("NEWS_OUT6")

    y = quote.get("y")
    return {
        "schema": SCHEMA,
        "slate": quote.get("d"),
        "game": quote.get("gk"),
        "e": quote.get("e"),
        "ticker": quote["tk"],
        "side": side,
        "cls": quote.get("cls"),
        "minutes_in_play": m,
        "window": quote.get("win") or window(m),
        "ask": quote["ask"],
        "mid": mid,
        "w_quote": quote["wq"],
        "steam_pts": al,
        "steam_align": sb,
        "news_out6_n": n6,
        "news_out6_min": f6,
        "news_flag": news_flag,
        "mom5": r3(mid - pmid) if (hasp and pmid is not None) else None,
        "tip_move": None if tipmid is None else r3(mid - tipmid),
        "stale_vs_score": stale,
        "action": action,
        "shadow_flags": flags,
        "outcome": y,
        "res": None if y is None else r3(y - quote["ask"]),
    }


def gate_rows(quotes: List[Dict[str, Any]], games_by_event: Dict[str, Dict[str, Any]],
              live: bool = False) -> List[Dict[str, Any]]:
    """First observation per (ticker, side, window), as the jq stage does.

    Known weakness (README, defect D1): later stale rows inside a window are
    not emitted, so a live caller should call ``gate_row`` on the quote it is
    about to act on instead of relying on this replay helper.
    """
    first: Dict[tuple, Dict[str, Any]] = {}
    for q in quotes:
        key = (q["tk"], q["side"], q.get("win") or window(q["m"]))
        if key not in first or q["m"] < first[key]["m"]:
            first[key] = q
    return [gate_row(q, games_by_event.get(q.get("e"), {}), live) for q in first.values()]
