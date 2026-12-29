"""CLA-772 prototype: live/sharp placement gate for CLA-740's leg classes plus a
fill-efficiency (multiplier) check. RESEARCH / SHADOW ONLY.

NOT EXECUTED in the parallel runner (python3 is refused there). Stdlib only.
It never places orders, never sends or accepts RFQs, never opens a database.
It reads JSON dicts that a caller has already built from the pool, the Kalshi
GET book, the Odds API sharp-book poll and the injury feed, and it returns
shadow rows (schema cla772.live_fill_gate.v1).

Coefficients are the Dec 1-22 train fit in CLA-772 (report section 3).
Refit them only on tickets whose games settled before the slate being scored.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

SCHEMA = "cla772.live_fill_gate.v1"

# Fill model, Dec 1-22 train (n=172): log r = A + B*log(posted) + C*log(n_legs)
FILL_A, FILL_B, FILL_C = 0.839, -0.398, 0.184

# Thresholds (report section 6.2)
PROT_FLOOR = 0.96          # R1: *PROT YES under this -> SWAP (other player / 96c+), never a tighter rung
QUOTE_AGE_MAX_MIN = 30     # P1: every leg ask in the posted product re-read within 30 min
INJ_FEED_MAX_MIN = 10      # L1 (CLA-765): injury feed age
TEAMMATE_OUT_HOLD_MIN = 20 # L2 (CLA-765): hold after a teammate Out first seen
LIVE_BLOCK_MIN = 20        # L3 (CLA-765): first 20 live minutes, *PROT YES and alt-spread NO
STEAM_CENTS = 3            # sharp-book / Kalshi mid move that forces a reprice
SHARED_NO_SHARE = 0.20     # S1: NO leg (<95c) on >20% of the slate's tickets -> swap (shadow)
WIDE_CENTS = 5             # R7: spread >= 5c -> remove
POST_K_MAX = 1.0           # F2': posted multiple <= 1.0 x target (CLA-740 used 2.0)
FILL_RATIO_FLOOR = 0.50    # R4: fill/posted floor
RFQ_MIN_QUOTES = 6         # depth check (shadow)
RFQ_BEST_SECOND_MAX = 1.15 # best/second payout ratio (shadow)
JACCARD_MAX = 0.50         # R5 wave overlap


@dataclass
class Leg:
    ticker: str
    side: str                      # "yes" / "no"
    series: str                    # e.g. "KXNBAPTSPROT"
    sport: str                     # nba nfl nhl ncaab ncaaf mlb
    cls: str                       # PROT_FLOOR_YES, PROP_CEILING_NO, TAIL_TOTAL_NO, ALT_SPREAD_NO, GAME_LINE ...
    player_game: Optional[str]
    ask_c: int                     # integer cents (CLA-718 float trap)
    bid_c: Optional[int]
    quote_ts: float                # epoch s of the Kalshi book read used for ask_c
    first_wave_mid_c: Optional[int]
    sharp_move_c: Optional[float]  # Odds API de-vigged sharp move toward OUR side, cents, last 60 min (None = no feed)
    start_ts: Optional[float]      # Odds API / ESPN start, never the Kalshi fallback (CLA-649)
    game_state: str                # "pre", "in", "post" from the scoreboard
    inj_feed_ts: Optional[float]
    teammate_out_first_seen_ts: Optional[float]
    slate_share: float = 0.0       # tickets in slate carrying this contract / tickets in slate, incl. candidate


@dataclass
class Ticket:
    tag: str
    wave: str
    target_mult: float
    legs: list
    session_live_request: bool = False
    rfq_quotes: list = field(default_factory=list)  # yes prices of every maker quote, if any


def is_prot_yes(leg: Leg) -> bool:
    # test the series suffix, not a substring ("Protas" trap, CLA-712)
    return leg.side == "yes" and leg.series.upper().endswith("PROT")


def mid_c(leg: Leg) -> float:
    return leg.ask_c if leg.bid_c is None else (leg.ask_c + leg.bid_c) / 2.0


def leg_checks(leg: Leg, now: float) -> dict:
    act, lab = [], []
    if leg.sport == "ncaab":
        act.append("R2_NCAAB_OFF")
    started = leg.game_state != "pre" or (leg.start_ts is not None and leg.start_ts <= now)
    live_min = (now - leg.start_ts) / 60.0 if (started and leg.start_ts) else None
    if (now - leg.quote_ts) / 60.0 > QUOTE_AGE_MAX_MIN:
        act.append("P1_REREAD_BOOK")
    if leg.inj_feed_ts is None or (now - leg.inj_feed_ts) / 60.0 > INJ_FEED_MAX_MIN:
        act.append("L1_REQUOTE_INJ")
    if leg.teammate_out_first_seen_ts and (now - leg.teammate_out_first_seen_ts) / 60.0 < TEAMMATE_OUT_HOLD_MIN:
        act.append("L2_HOLD")
    if started:
        act.append("F4_STARTED_BLOCK")  # waived only when Blaine asked for a live ticket this session
        if live_min is not None and live_min < LIVE_BLOCK_MIN and (is_prot_yes(leg) or leg.cls == "ALT_SPREAD_NO"):
            act.append("L3_LIVE020_BLOCK")
    # price memory (CLA-765 L4) then sharp reprice: p can only go down
    p_c = mid_c(leg)
    if leg.first_wave_mid_c is not None:
        p_c = min(p_c, leg.first_wave_mid_c)
    if leg.sharp_move_c is not None and leg.sharp_move_c <= -STEAM_CENTS:
        p_c = min(p_c, mid_c(leg) + leg.sharp_move_c)
        lab.append("STEAM_AGAINST")
    if leg.sharp_move_c is None:
        lab.append("NO_SHARP_INPUT")  # every *PROT leg today (CLA-765)
    if is_prot_yes(leg) and p_c < PROT_FLOOR * 100:
        act.append("R1_SWAP_PROT96")
    if leg.bid_c is not None and leg.ask_c - leg.bid_c >= WIDE_CENTS:
        act.append("R7_WIDE")
    if leg.side == "no" and leg.ask_c < 95 and leg.slate_share > SHARED_NO_SHARE:
        lab.append("S1_SHARED_NO_SWAP_SHADOW")
    return {"leg": f"{leg.ticker}:{leg.side}", "p_leg_c": p_c, "actions": act, "labels": lab,
            "live_min": live_min}


def predicted_fill_ratio(posted: float, n_legs: int) -> float:
    return math.exp(FILL_A + FILL_B * math.log(posted) + FILL_C * math.log(max(n_legs, 1)))


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if (a or b) else 0.0


def ticket_checks(t: Ticket, wave: list, now: float, swap_gap_pp: float = 0.0) -> dict:
    rows = [leg_checks(l, now) for l in t.legs]
    ask_prod = math.prod(l.ask_c / 100.0 for l in t.legs)
    posted = 1.0 / ask_prod
    r_hat = predicted_fill_ratio(posted, len(t.legs))
    acts = []
    if posted > POST_K_MAX * t.target_mult:
        acts.append("F2_TRIM_TO_TARGET")
    if r_hat < FILL_RATIO_FLOOR:
        acts.append("R4_EXPECT_SHORT_FILL")
    ids = {r["leg"] for r in rows}
    jm = max((jaccard(ids, {f"{l.ticker}:{l.side}" for l in w.legs}) for w in wave), default=0.0)
    if jm > JACCARD_MAX:
        acts.append("R5_WAVE_OVERLAP")
    pg = [l.player_game for l in t.legs if l.side == "yes" and l.player_game]
    if len(pg) != len(set(pg)):
        acts.append("W3_UNSTACK")  # CLA-765: one YES series per player-game
    depth = None
    if t.rfq_quotes:
        q = sorted(p for p in t.rfq_quotes if p > 0)
        depth = {"n_quotes": len(q), "best_x": 1 / q[0],
                 "best_over_second": (q[1] / q[0]) if len(q) > 1 else None}
        if len(q) < RFQ_MIN_QUOTES or (len(q) > 1 and q[1] / q[0] > RFQ_BEST_SECOND_MAX):
            acts.append("RFQ_THIN_SHADOW")
    p_ticket = math.prod(min(r["p_leg_c"] / 100.0, 0.999) for r in rows)
    blocked = any(a in ("F4_STARTED_BLOCK", "L3_LIVE020_BLOCK") for r in rows for a in r["actions"])
    if t.session_live_request:
        blocked = any("L3_LIVE020_BLOCK" in r["actions"] for r in rows)
    return {"schema": SCHEMA, "ticket": t.tag, "wave": t.wave, "ts_eval": now,
            "posted_mult": posted, "target_mult": t.target_mult, "r_hat": r_hat,
            "fill_hat": r_hat * posted, "p_ticket_mid_mem": p_ticket,
            "jaccard_max": jm, "rfq_depth": depth, "ticket_actions": acts,
            "verdict": "BLOCK" if blocked else ("REBUILD" if any(
                a for r in rows for a in r["actions"] if a.startswith(("R1", "R2", "R7", "L1", "L2", "P1")))
                or acts else "OK"),
            "rows": rows, "outcome": None, "graded_at": None}


if __name__ == "__main__":
    # Two written checks; never run in the parallel runner.
    assert abs(predicted_fill_ratio(1000, 66) - 0.32) < 0.02
    assert abs(predicted_fill_ratio(100, 44) - 0.74) < 0.02
