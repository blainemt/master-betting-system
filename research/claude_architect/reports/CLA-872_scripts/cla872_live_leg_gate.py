#!/usr/bin/env python3
"""CLA-872 prototype: live / sharp-book / news layer on the CLA-810 leg-selection rule card.

RESEARCH PROTOTYPE ONLY. NOT EXECUTED in this pass (python3 needs approval in the
architect runner). Not wired into fast_parlay_placer.py, prewarm_pool.py or any
production path. Standard library only. Reads nothing by itself: the caller passes
already-loaded dicts. It never places orders, sends RFQs, or touches any database.

What it does
------------
For each candidate leg at *submit time* it returns one of:
    PASS      -- leg may be used at p_leg = tight submit mid (CLA-810 I1; never offset)
    REQUOTE   -- re-read the Kalshi quote and/or the news snapshot, then re-run the gate
    HOLD      -- do not use the leg on this wave; switch to a different player/game
    BLOCK     -- standing veto (V1-V6, G-LIVE-ALL)
plus shadow-only flags that NEVER change p_leg or order:
    sh872_tot_steam_top_no   (S872-1)  NBA player NO >= 0.94 and total moved down >= 4
    sh872_tot_up_mid_no      (S872-2)  NBA player NO 0.85-0.94 and total moved up >= 4
    sh869_spread_against     (S869-1)  YES floor, own-team spread moved >= 2 pts against
    sh810_leg_ticket_count   (S810-1)  copies of this ticker:side on the slate so far

Boosts: none. No live boost is allowed by this layer (see report section 8).

Self-test:  python3 cla872_live_leg_gate.py --selftest
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field, asdict
from typing import Optional

HOLDOUT_START = "2026-12-27"   # research replays must stop before this date
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED_SPORTS = {"ncaab"}   # standing order: no CBB legs on live tickets

# Thresholds (frozen in CLA-872 section 9; changing any of them is a new ledger entry)
WIDTH_TIGHT = 0.05           # CLA-810 V5 / I1
WIDTH_DROP = 0.08            # placer drop rule
KALSHI_QUOTE_MAX_AGE_MIN = 2.0   # submit quote must be read within 2 min of order
SHARP_POLL_MAX_AGE_MIN = 20.0    # CLA-871 R8 (boosters); also used for steam features
NEWS_SNAPSHOT_MAX_AGE_MIN = 15.0 # injury snapshot must be newer than this at submit
NEWS_LAG_GUARD_MIN = 20.0        # CLA-114: Kalshi lags ESPN news 10-20 min
PROT_MIN_ASK = 0.96              # CLA-810 I3 / V3
COPY_FLAG_K = 10                 # S810-1
WAVE_CAP = 2                     # C-WAVE; X810-1 = no model-gap exemption

# Per-sport "large total move" thresholds. NBA (4.0) is the only tested value;
# the others are scaled to ~0.3 SD of close-minus-open total moves and are SPEC ONLY.
TOTAL_MOVE_THR = {"nba": 4.0, "ncaab": 4.0, "nfl": 3.0, "ncaaf": 4.0, "nhl": 0.5, "mlb": 1.0}
SPREAD_MOVE_THR = {"nba": 2.0, "ncaab": 2.0, "nfl": 1.5, "ncaaf": 2.5, "nhl": None, "mlb": None}


@dataclass
class Leg:
    ticker: str
    side: str                 # "yes" / "no"
    sport: str
    cls: str                  # prot96, protlo, pyes, pno, team_yes, team_no, tot_no, tot_yes
    game_id: str
    player_key: Optional[str]
    team_side: Optional[str]  # "home" / "away" / None for game markets
    slate_date: str           # YYYY-MM-DD (local)
    ask: float
    bid: float
    quote_age_min: float      # minutes since the Kalshi quote was read
    in_play: bool = False


@dataclass
class GameSharp:
    """Odds API (5M feed) consensus game lines for one event."""
    total_open: Optional[float]       # first consensus total seen for the event
    total_now: Optional[float]        # latest poll at submit
    home_spread_open: Optional[float]  # home line, negative = home favoured
    home_spread_now: Optional[float]
    poll_age_min: Optional[float]     # minutes since the latest poll (poll stamp, not book-move stamp)


@dataclass
class News:
    snapshot_age_min: Optional[float]      # minutes since the injury snapshot was taken
    player_status: Optional[str]           # "Not listed", "Day-To-Day", "Questionable", "Out", ...
    status_changed_since_select: bool = False
    teammate_out_new: bool = False         # a teammate turned Out since selection
    nhl_goalie_confirmed: Optional[bool] = None


@dataclass
class Decision:
    action: str
    reasons: list = field(default_factory=list)
    p_leg: Optional[float] = None
    shadow: dict = field(default_factory=dict)


def mid(leg: Leg) -> Optional[float]:
    if leg.bid is None or leg.bid <= 0:
        return None
    return (leg.ask + leg.bid) / 2.0


def width(leg: Leg) -> float:
    return leg.ask - (leg.bid or 0.0)


def total_move(gs: Optional[GameSharp]) -> Optional[float]:
    if gs is None or gs.total_open is None or gs.total_now is None:
        return None
    return gs.total_now - gs.total_open


def spread_move_against(gs: Optional[GameSharp], team_side: Optional[str]) -> Optional[float]:
    """Positive = the line moved against the player's team (team became a smaller favourite / bigger dog)."""
    if gs is None or team_side not in ("home", "away"):
        return None
    if gs.home_spread_open is None or gs.home_spread_now is None:
        return None
    d_home = gs.home_spread_now - gs.home_spread_open   # + = home less favoured
    return d_home if team_side == "home" else -d_home


def veto(leg: Leg) -> Optional[str]:
    """CLA-810 V1-V6 plus G-LIVE-ALL. Returns a code or None."""
    if leg.sport not in CORE_SPORTS:
        return "SCOPE"
    if leg.sport in LIVE_EXCLUDED_SPORTS:
        return "V1"
    if leg.in_play:
        return "G-LIVE-ALL"
    if leg.cls == "pyes":
        return "V2"
    if leg.cls == "protlo" or (leg.cls == "prot96" and leg.ask < PROT_MIN_ASK):
        return "V3"
    if leg.cls == "pno":
        return "V4"            # Kalshi tickets: no player NO ceilings (Dabble path uses dabble_gate)
    if width(leg) > WIDTH_DROP:
        return "V5"
    return None


def staleness(leg: Leg, gs: Optional[GameSharp], news: Optional[News], needs_sharp: bool) -> list:
    """Return REQUOTE reasons. Staleness never drops a leg (CLA-781/801/868: age is not an accuracy signal)."""
    r = []
    if leg.quote_age_min is None or leg.quote_age_min > KALSHI_QUOTE_MAX_AGE_MIN:
        r.append("R-KQUOTE")
    if needs_sharp and (gs is None or gs.poll_age_min is None or gs.poll_age_min > SHARP_POLL_MAX_AGE_MIN):
        r.append("R-SHARP")
    if news is None or news.snapshot_age_min is None or news.snapshot_age_min > NEWS_SNAPSHOT_MAX_AGE_MIN:
        r.append("R-NEWS")
    return r


def kalshi_gate(leg: Leg, gs: Optional[GameSharp], news: Optional[News], copies_so_far: int) -> Decision:
    """Kalshi parlay leg at submit time."""
    v = veto(leg)
    if v:
        return Decision("BLOCK", [v])
    needs_sharp = leg.cls in ("team_yes", "team_no", "tot_no", "tot_yes")
    rq = staleness(leg, gs, news, needs_sharp)
    if rq:
        return Decision("REQUOTE", rq)
    if news is not None:
        if news.player_status == "Out":
            return Decision("HOLD", ["N-OUT"])
        if news.status_changed_since_select or news.teammate_out_new:
            # CLA-114 lag guard: hold one cycle so the Kalshi book can absorb the news, then re-read.
            return Decision("REQUOTE", ["N-CHANGED"])
        if leg.sport == "nhl" and news.nhl_goalie_confirmed is False and leg.cls in ("tot_no", "team_yes", "team_no"):
            return Decision("REQUOTE", ["N-GOALIE"])
    if copies_so_far >= WAVE_CAP:
        return Decision("HOLD", ["C-WAVE"])       # X810-1: no model-gap exemption
    m = mid(leg)
    p = m if (m is not None and width(leg) <= WIDTH_TIGHT) else leg.ask
    shadow = shadow_flags(leg, gs, p, copies_so_far + 1)
    return Decision("PASS", [], p, shadow)


def dabble_gate(leg: Leg, gs: Optional[GameSharp], news: Optional[News]) -> Decision:
    """Dabble 16 leg (player NO ceilings allowed). Ranking stays by mid; S872 flags are shadow only."""
    if leg.sport not in CORE_SPORTS:
        return Decision("BLOCK", ["SCOPE"])
    if leg.in_play:
        return Decision("BLOCK", ["G-LIVE-ALL"])
    rq = staleness(leg, gs, news, needs_sharp=False)
    if "R-NEWS" in rq:
        return Decision("REQUOTE", ["R-NEWS"])
    if news is not None and news.player_status == "Out":
        return Decision("HOLD", ["N-OUT"])
    if leg.sport == "nhl" and news is not None and news.nhl_goalie_confirmed is False:
        return Decision("REQUOTE", ["N-GOALIE"])     # standing order: wait for ~2:30 PM PT goalie reports
    m = mid(leg)
    p = m if m is not None else leg.ask
    return Decision("PASS", [], p, shadow_flags(leg, gs, p, None))


def shadow_flags(leg: Leg, gs: Optional[GameSharp], p: float, copies: Optional[int]) -> dict:
    dt = total_move(gs)
    sa = spread_move_against(gs, leg.team_side)
    thr_t = TOTAL_MOVE_THR.get(leg.sport)
    thr_s = SPREAD_MOVE_THR.get(leg.sport)
    is_prop_no = leg.side == "no" and leg.player_key is not None
    is_floor_yes = leg.side == "yes" and leg.player_key is not None
    return {
        "sh872_dtot": dt,
        "sh872_spread_against": sa,
        "sh872_tot_steam_top_no": bool(is_prop_no and dt is not None and thr_t and dt <= -thr_t and p >= 0.94),
        "sh872_tot_up_mid_no": bool(is_prop_no and dt is not None and thr_t and dt >= thr_t and 0.85 <= p < 0.94),
        "sh869_spread_against": bool(is_floor_yes and sa is not None and thr_s and sa >= thr_s),
        "sh810_leg_ticket_count": copies,
        "sh810_copy_heavy": bool(copies is not None and copies >= COPY_FLAG_K),
        "sh810_band_9698": bool(is_prop_no and 0.96 <= p < 0.98),
    }


def dabble_expected_hits(legs_p: list, flags: list) -> dict:
    """Shadow expectation only. Order and selection never change.
    S810-2: 96-98c player NO -> mid - 0.01 (CLA-810). S872-1: replaces S810-2 on flagged legs with mid - 0.022
    (the mean walk-forward offset in CLA-872 section 5.3). Calm-game 96-98c NO legs get no haircut (CLA-872 5.1)."""
    e_base = sum(legs_p)
    e_shadow = 0.0
    for p, f in zip(legs_p, flags):
        if f.get("sh872_tot_steam_top_no"):
            e_shadow += max(0.5, p - 0.022)
        else:
            e_shadow += p
    p_all = math.prod(legs_p)
    return {"exp_hits_mid": e_base, "exp_hits_shadow": e_shadow, "p_all16_mid": p_all}


def shadow_row(slate_date: str, label: str, leg: Leg, dec: Decision) -> dict:
    return {
        "schema": "cla872.live_leg_shadow.v1",
        "slate_date": slate_date,
        "ticket_label": label,
        "ticker": leg.ticker,
        "side": leg.side,
        "sport": leg.sport,
        "cls": leg.cls,
        "game_id": leg.game_id,
        "player_key": leg.player_key,
        "ask": leg.ask,
        "bid": leg.bid,
        "width": round(width(leg), 4),
        "quote_age_min": leg.quote_age_min,
        "action": dec.action,
        "reasons": dec.reasons,
        "p_leg": dec.p_leg,
        **dec.shadow,
        "outcome": None,     # filled only after settlement
    }


def _selftest() -> None:
    gs_dn = GameSharp(total_open=232.5, total_now=227.5, home_spread_open=-4.0, home_spread_now=-1.5, poll_age_min=3)
    nw = News(snapshot_age_min=5, player_status="Not listed")
    # 1. *PROT YES at 0.95 is vetoed (V3)
    l1 = Leg("KXNBAPTSPROT-26DEC20AAABBB-AAAX1-20", "yes", "nba", "prot96", "g1", "AAAX1", "away", "2026-12-20", 0.95, 0.94, 0.5)
    assert kalshi_gate(l1, gs_dn, nw, 0).action == "BLOCK"
    # 2. *PROT YES at 0.97, fresh, home spread moved +2.5 against home -> away team helped; leg is away -> sa = -2.5
    l2 = Leg("KXNBAPTSPROT-26DEC20AAABBB-AAAX1-15", "yes", "nba", "prot96", "g1", "AAAX1", "away", "2026-12-20", 0.97, 0.96, 0.5)
    d2 = kalshi_gate(l2, gs_dn, nw, 0)
    assert d2.action == "PASS" and abs(d2.p_leg - 0.965) < 1e-9
    assert d2.shadow["sh872_spread_against"] == -2.5 and d2.shadow["sh869_spread_against"] is False
    # 3. same leg for the home team -> spread against = +2.5 -> S869-1 flag (shadow only, still PASS)
    l3 = Leg(l2.ticker, "yes", "nba", "prot96", "g1", "BBBY1", "home", "2026-12-20", 0.97, 0.96, 0.5)
    d3 = kalshi_gate(l3, gs_dn, nw, 0)
    assert d3.action == "PASS" and d3.shadow["sh869_spread_against"] is True
    # 4. stale Kalshi quote -> REQUOTE, never drop
    l4 = Leg(l2.ticker, "yes", "nba", "prot96", "g1", "AAAX1", "away", "2026-12-20", 0.97, 0.96, 9.0)
    assert kalshi_gate(l4, gs_dn, nw, 0).action == "REQUOTE"
    # 5. third copy on the wave -> HOLD (C-WAVE, no exemption)
    assert kalshi_gate(l2, gs_dn, nw, 2).action == "HOLD"
    # 6. Dabble NO ceiling at 0.96 in a total-down-5 game -> PASS with S872-1 flag
    l6 = Leg("KXNBAREB-26DEC20AAABBB-AAAX2-10", "no", "nba", "pno", "g1", "AAAX2", "away", "2026-12-20", 0.965, 0.955, 0.5)
    d6 = dabble_gate(l6, gs_dn, nw)
    assert d6.action == "PASS" and d6.shadow["sh872_tot_steam_top_no"] is True
    # 7. the same leg on Kalshi is vetoed (V4: no player NO ceilings)
    assert kalshi_gate(l6, gs_dn, nw, 0).action == "BLOCK"
    # 8. NCAAB never live
    l8 = Leg("KXNCAAMBGAME-26DEC20AAABBB-AAA", "yes", "ncaab", "team_yes", "g2", None, None, "2026-12-20", 0.90, 0.89, 0.5)
    assert kalshi_gate(l8, gs_dn, nw, 0).action == "BLOCK"
    # 9. stale sharp poll on a booster -> REQUOTE
    l9 = Leg("KXNBATOTAL-26DEC20AAABBB-255", "no", "nba", "tot_no", "g1", None, None, "2026-12-20", 0.92, 0.91, 0.5)
    gs_old = GameSharp(232.5, 227.5, -4.0, -1.5, poll_age_min=45)
    assert kalshi_gate(l9, gs_old, nw, 0).action == "REQUOTE"
    # 10. teammate newly Out since selection -> REQUOTE (lag guard), not a boost
    nw2 = News(snapshot_age_min=5, player_status="Not listed", teammate_out_new=True)
    assert kalshi_gate(l2, gs_dn, nw2, 0).action == "REQUOTE"
    # 11. Dabble expectation: one flagged leg at 0.96 lowers shadow expectation by 0.022
    e = dabble_expected_hits([0.96, 0.95], [{"sh872_tot_steam_top_no": True}, {}])
    assert abs(e["exp_hits_mid"] - e["exp_hits_shadow"] - 0.022) < 1e-9
    # 12. in-play leg blocked
    l12 = Leg(l2.ticker, "yes", "nba", "prot96", "g1", "AAAX1", "away", "2026-12-20", 0.97, 0.96, 0.5, in_play=True)
    assert kalshi_gate(l12, gs_dn, nw, 0).action == "BLOCK"
    print("selftest ok: 12 checks")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        print(__doc__)
