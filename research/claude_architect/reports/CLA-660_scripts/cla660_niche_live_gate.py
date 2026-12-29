"""CLA-660 shadow gate: niche open-model / repo recipes x live and sharp-market state.

UNEXECUTED PROTOTYPE. python3 needed approval in the runner that wrote it, so the
logic was run as inline jq (see README.md P13). Research only: it reads leg dicts
and returns shadow rows. It never places orders, sends RFQs, opens databases, or
changes a leg's probability or rank. selection_effect is always "none_shadow_only"
except for the existing hard process holds, which are reported as HOLD/REQUOTE
recommendations, not executed.

Schema: cla660.niche_live.v1 (see the report, section 7).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

SCHEMA = "cla660.niche_live.v1"
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}

# Thresholds (report section 5). All in probability units unless noted.
MAX_WIDTH_C = 5              # CLA-125 quote-width trap
STEAM_C = 0.02               # adverse / supportive Kalshi steam
STEAM_MIN_WINDOW_MIN = 60    # steam needs a 60-min mid path
EV_GAP = 0.02                # "repo EV" = model >= mid + 2c (informational)
MODEL_STALE_MIN = 720        # model snapshot older than 12 h
REQUOTE_LAST_QUOTE_MIN = 90  # CLA-629: quote older than 90 min means re-quote
NEWS_HOLD_MIN = 20           # CLA-114/CLA-651: Kalshi lags ESPN 10-20 min
BOOK_STALE_MIN = 10          # Odds API last_update max seen 6.9 min (CLA-651)
PROT_YES_FLOOR = 0.96        # *PROT YES floor (CLA-196/286/567/635)
INPLAY_P_CAP = 0.85          # CLA-644 shadow in-play price


@dataclass
class LegState:
    leg: str
    sport: str
    market: str
    side: str                       # "yes" / "no"
    is_player_prop: bool
    is_prot: bool
    now_epoch: float                # submission time (UTC epoch s)
    tip_epoch: Optional[float]
    ask: Optional[float]
    bid: Optional[float]
    quote_epoch: Optional[float]    # time of the current quote
    mid_60: Optional[float] = None  # mid at least 60 min before quote_epoch
    mid_60_epoch: Optional[float] = None
    model_p: Optional[float] = None
    model_epoch: Optional[float] = None
    injury_at_model: Optional[str] = None
    injury_now: Optional[str] = None
    injury_change_epoch: Optional[float] = None
    book_last_update_epoch: Optional[float] = None  # real Odds API stamp, never cache mtime
    book_move_against: Optional[bool] = None


def _mid(ask: Optional[float], bid: Optional[float]) -> Optional[float]:
    if ask is None or bid is None or bid <= 0:
        return None
    return (ask + bid) / 2.0


def evaluate(s: LegState) -> Dict[str, Any]:
    flags: Dict[str, Any] = {}
    holds: List[str] = []
    sport = (s.sport or "").lower()

    flags["NON_CORE_SPORT"] = sport not in CORE_SPORTS
    flags["LIVE_EXCLUDED_SPORT"] = sport in LIVE_EXCLUDED
    flags["YES_PROP_WITHOUT_PROT"] = s.is_player_prop and s.side == "yes" and not s.is_prot
    if flags["NON_CORE_SPORT"]:
        holds.append("BLOCK_NON_CORE_SPORT")
    if flags["YES_PROP_WITHOUT_PROT"]:
        holds.append("BLOCK_YES_PROP_WITHOUT_PROT")

    mid = _mid(s.ask, s.bid)
    width_c = None if (s.ask is None or s.bid is None or s.bid <= 0) else round((s.ask - s.bid) * 100)
    flags["NO_TWO_SIDED_QUOTE"] = mid is None
    flags["WIDE_QUOTE"] = width_c is not None and width_c > MAX_WIDTH_C
    if mid is None:
        holds.append("HOLD_NO_QUOTE")

    # Phase is recomputed at submission (CLA-650/651), never read from the pool.
    in_play = s.tip_epoch is not None and s.now_epoch >= s.tip_epoch
    flags["IN_PLAY_AT_SUBMIT"] = in_play
    if in_play:
        holds.append("BLOCK_IN_PLAY_ON_PREGAME_TICKET")

    quote_age = None if s.quote_epoch is None else (s.now_epoch - s.quote_epoch) / 60.0
    flags["REQUOTE_STALE_QUOTE"] = quote_age is None or quote_age > REQUOTE_LAST_QUOTE_MIN
    if flags["REQUOTE_STALE_QUOTE"]:
        holds.append("REQUOTE")

    # Kalshi steam: only with a real 60-min path; otherwise NOT_EVALUATED (never PASS).
    steam = None
    if mid is not None and s.mid_60 is not None and s.mid_60_epoch is not None and s.quote_epoch is not None:
        if (s.quote_epoch - s.mid_60_epoch) / 60.0 >= STEAM_MIN_WINDOW_MIN:
            steam = mid - s.mid_60
    flags["STEAM"] = "NOT_EVALUATED" if steam is None else ("DOWN" if steam <= -STEAM_C else ("UP" if steam >= STEAM_C else "FLAT"))

    # Model fields (repo recipes): informational only.
    model_age = None if s.model_epoch is None else (s.now_epoch - s.model_epoch) / 60.0
    gap = None if (s.model_p is None or mid is None) else s.model_p - mid
    news_after_model = (
        s.injury_change_epoch is not None and s.model_epoch is not None and s.injury_change_epoch > s.model_epoch
    ) or (s.injury_at_model is not None and s.injury_now is not None and s.injury_at_model != s.injury_now)
    flags["MODEL_STALE"] = model_age is not None and model_age >= MODEL_STALE_MIN
    flags["MODEL_PRE_NEWS"] = bool(news_after_model)
    flags["REPO_EV_INFO"] = gap is not None and gap >= EV_GAP
    model_usable = gap is not None and not flags["MODEL_STALE"] and not flags["MODEL_PRE_NEWS"]

    # Injury news hold: within NEWS_HOLD_MIN of a label change, hold and re-quote.
    if s.injury_change_epoch is not None and (s.now_epoch - s.injury_change_epoch) / 60.0 < NEWS_HOLD_MIN:
        holds.append("HOLD_NEWS_20MIN")
    if s.is_player_prop and s.injury_now is None:
        flags["INJURY_NOT_FOUND"] = True  # CLA-650: block only if the check cannot run
        holds.append("HOLD_INJURY_NOT_EVALUATED")

    # Book freshness: use the Odds API last_update stamp only.
    if s.book_last_update_epoch is None:
        flags["BOOK"] = "NOT_EVALUATED"
    else:
        age = (s.now_epoch - s.book_last_update_epoch) / 60.0
        flags["BOOK"] = "STALE" if age > BOOK_STALE_MIN else "FRESH"
    flags["BOOK_MOVE_AGAINST"] = s.book_move_against

    # Shadow lead S660-1 (NBA, 80-90c, Kalshi down-steam, model does not confirm the old price).
    flags["S660_1_VETO_SHADOW"] = (
        sport == "nba" and mid is not None and 0.80 <= mid < 0.90 and steam is not None and steam <= -STEAM_C
        and model_usable and gap < EV_GAP and not flags["WIDE_QUOTE"]
    )

    # *PROT YES floor and in-play shadow price.
    if s.is_prot and s.side == "yes" and s.ask is not None and s.ask < PROT_YES_FLOOR:
        holds.append("BLOCK_PROT_YES_UNDER_96C")
    p_leg = mid
    if p_leg is not None and in_play:
        p_leg = min(p_leg, INPLAY_P_CAP)

    overclaim = None
    if s.model_p and mid:
        overclaim = round(math.log(s.model_p / mid), 4)

    return {
        "schema": SCHEMA,
        "leg": s.leg,
        "sport": sport,
        "market": s.market,
        "side": s.side,
        "ask": s.ask,
        "bid": s.bid,
        "width_c": width_c,
        "mid": mid,
        "p_leg": p_leg,                      # price anchor: current mid; model never used
        "steam_c": None if steam is None else round(steam * 100, 1),
        "quote_age_min": None if quote_age is None else round(quote_age, 1),
        "model_p": s.model_p,
        "model_gap_c": None if gap is None else round(gap * 100, 1),
        "model_age_min": None if model_age is None else round(model_age),
        "overclaim_log": overclaim,
        "flags": flags,
        "holds": sorted(set(holds)),
        "selection_effect": "none_shadow_only",
    }


def ticket_audit(rows: List[Dict[str, Any]], stake_usd: float) -> Dict[str, Any]:
    """Pre-bet ticket line: mid-based win chance vs model-claimed win chance."""
    p_mid = 1.0
    log_oc = 0.0
    n_oc = 0
    for r in rows:
        if r.get("p_leg") is not None:
            p_mid *= r["p_leg"]
        if r.get("overclaim_log") is not None:
            log_oc += r["overclaim_log"]
            n_oc += 1
    return {
        "schema": SCHEMA + ".ticket",
        "n_legs": len(rows),
        "stake_usd": round(stake_usd, 2),
        "p_ticket_mid": round(p_mid, 5),
        "model_overclaim_x": round(math.exp(log_oc), 3) if n_oc else None,
        "legs_with_holds": sum(1 for r in rows if r["holds"]),
        "s660_1_count": sum(1 for r in rows if r["flags"].get("S660_1_VETO_SHADOW")),
        "dabble_16_ok": None,  # set by the Dabble builder: must be exactly 16
    }
