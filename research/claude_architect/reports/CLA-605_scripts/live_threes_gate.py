#!/usr/bin/env python3
"""CLA-605 prototype: live and sharp-market gate for NBA threes legs (catalog NBA-04).

RESEARCH / SHADOW ONLY. Standard library only. Writes shadow rows; never places
bets, never sends RFQs, never touches production code or any SQLite database.

NOT EXECUTED in the CLA-605 session (python3 was refused in the parallel runner).
Run `python3 test_live_threes_gate.py` first; the fixtures come from the jq run
recorded in README.md (programs R4 and R7).

What it implements (report sections in brackets):
  * shot classifier for ESPN three-point plays (set jumper / open twin / pull-up) [3]
  * halftime state model M1: E[H2 makes] = c0 + c1*mu3/2 + c2*a1 + c3*m1, Poisson tail [4.3]
  * staleness checks S1-S5 [5.3], steam rules ST1-ST2 [5.4], news rules N1-N4 [5.5]
  * live gate G-LIVE-3PT-1 [5.6]
  * shadow row writer, schema cla605.nba04.live.v1 [7]

Openness (wide-open share, set-jumper share) is carried in the row for audit
only. It never changes a probability, a rank or a decision.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from typing import Iterable, Optional

SCHEMA = "cla605.nba04.live.v1"

# Halftime model M1, OLS on H2 three-point makes.
# SPLIT_A: fit on 2026-10-22..2026-11-30 player-games (4,235 rows); evaluated in report 4.3/4.4.
# SPLIT_B: fit on 2026-10-22..2026-12-11 (5,351 rows); use for shadow until a refit.
# Order: const, mu3/2, a1 (H1 3PA), m1 (H1 3PM). Rounded to 3 dp as printed by R4.
M1_SPLIT_A = (-0.007, 0.865, 0.044, 0.047)
M1_SPLIT_B = (-0.022, 0.871, 0.044, 0.050)
LAMBDA_FLOOR = 0.02
DISPERSION_NOTE = 1.18  # residual variance / mean on the fit set; Poisson is mildly too thin

# Thresholds (all registered in report section 5; shadow only)
LIVE_NO_MIN_STATE_P = 0.95      # G-LIVE-3PT-1 state model floor for a live NO ceiling
LIVE_NO_MIN_ASK = 0.95          # and the ask must be at least this
MODEL_OVER_MID_FLAG = 0.05      # CLA-075 trap: confident model above the live mid
QUOTE_MAX_AGE_S = 60            # S1
QUOTE_MAX_WIDTH = 0.05          # S1 (CLA-125)
BOOK_MAX_AGE_S = 600            # S3
BOOK_MIN_BOOKS = 2              # S3
MODEL_MAX_AGE_S_LATE = 1800     # S4 inside the last 2 h before tip
LIVE_MAX_PLAY_AGE_S = 90        # S5
STEAM_PP = 0.02                 # ST1 / ST2 and the Kalshi-move rule
NEWS_WAIT_S = 20 * 60           # N4 (CLA-114: Kalshi re-prices 10-20 min after the stamp)
PROT_YES_MIN_ASK = 0.96         # standing research finding (CLA-296); *PROT YES under 96c fails


# ---------------------------------------------------------------- shot classes
SET_TYPES = {"Jump Shot", "Jump Shot Bank"}
PULLUP_RE = re.compile(r"Pullup|Step Back")
SKIP_RE = re.compile(r"Heave|No Shot")


def classify_three(type_text: str, y: float, trans: int, kick: int) -> dict:
    """ESPN three-point attempt -> class flags (CLA-141 definitions).

    set  : type text is exactly 'Jump Shot' or 'Jump Shot Bank'
    open : set and (corner y <= 10, transition within 7 s, or off an offensive rebound within 5 s)
    pu   : pull-up or step-back label
    skip : heaves and 'No Shot' rows are dropped
    """
    t = type_text or ""
    is_set = t in SET_TYPES
    return {
        "skip": bool(SKIP_RE.search(t)),
        "set": is_set,
        "open": is_set and (y <= 10 or trans == 1 or kick == 1),
        "pu": bool(PULLUP_RE.search(t)),
    }


def half_counts(shots: Iterable[list], player_id: str, through_period: int = 2) -> dict:
    """Counts for one player from CLA-141 sh.jsonl rows:
    [shooter_id, team_id, made, type_text, x, y, trans, kick, assisted, period, clock_s, feet].
    Returns a, m, s (set), o (open), p (pull-up) for periods <= through_period."""
    out = {"a": 0, "m": 0, "s": 0, "o": 0, "p": 0}
    for r in shots:
        if str(r[0]) != str(player_id) or r[9] > through_period:
            continue
        c = classify_three(r[3], r[5], r[6], r[7])
        if c["skip"]:
            continue
        out["a"] += 1
        out["m"] += int(r[2])
        out["s"] += int(c["set"])
        out["o"] += int(c["open"])
        out["p"] += int(c["pu"])
    return out


# ---------------------------------------------------------------- state model
def poisson_cdf(k: int, lam: float) -> float:
    if k < 0:
        return 0.0
    term = math.exp(-lam)
    s = term
    for j in range(1, k + 1):
        term *= lam / j
        s += term
    return min(s, 1.0)


def halftime_lambda(mu3: float, a1: int, m1: int, coef=M1_SPLIT_B) -> float:
    c0, c1, c2, c3 = coef
    return max(c0 + c1 * mu3 / 2.0 + c2 * a1 + c3 * m1, LAMBDA_FLOOR)


def leg_state(side: str, rung: int, m1: int) -> str:
    """YES wins at final 3PM >= rung; NO wins at final 3PM <= rung - 1."""
    if m1 >= rung:
        return "WON" if side == "yes" else "LOST"
    return "OPEN"


def p_leg_halftime(side: str, rung: int, m1: int, lam: float) -> float:
    st = leg_state(side, rung, m1)
    if st == "WON":
        return 1.0
    if st == "LOST":
        return 0.0
    if side == "yes":
        return 1.0 - poisson_cdf(rung - m1 - 1, lam)
    return poisson_cdf(rung - 1 - m1, lam)


# ---------------------------------------------------------------- inputs
@dataclass
class Quote:
    ask: Optional[float]
    bid: Optional[float]
    age_s: float
    first_mid: Optional[float] = None  # first Kalshi mid seen for this leg today

    @property
    def mid(self) -> Optional[float]:
        if self.ask is None or self.bid is None:
            return None
        return (self.ask + self.bid) / 2.0

    @property
    def width(self) -> Optional[float]:
        if self.ask is None or self.bid is None:
            return None
        return self.ask - self.bid


@dataclass
class Book:
    fair_now: Optional[float] = None   # devigged side probability at the leg's rung
    fair_ref: Optional[float] = None   # first capture at T-3 h (or open)
    n_books: int = 0
    age_s: Optional[float] = None


@dataclass
class News:
    own_status_changed: bool = False   # player moved to Questionable or worse after the rating
    teammate_out_stamp_age_s: Optional[float] = None
    teammate_out_mid_moved: bool = False
    rating_before_latest_report: bool = False


@dataclass
class Live:
    period: int = 0
    last_play_age_s: Optional[float] = None
    score_mismatch: bool = False
    score_consistent_with_prev_poll: bool = True
    a1: int = 0
    m1: int = 0
    o1: int = 0
    s1: int = 0
    halftime_margin: Optional[int] = None


@dataclass
class Leg:
    ticker: str
    side: str
    rung: int
    player: str
    event_id: str
    phase: str                      # PRE or LIVE
    lead_min: float                 # minutes to tip (negative in play)
    mu3: float                      # pregame mean 3PM (as-of model)
    p_model_pre: Optional[float] = None
    model_age_s: Optional[float] = None
    wo36: Optional[float] = None    # audit only
    wosh: Optional[float] = None    # audit only

    @property
    def is_prot(self) -> bool:
        return "PROT" in self.ticker.split("-")[0]


@dataclass
class Decision:
    decision: str = "ALLOW"
    reasons: list = field(default_factory=list)
    stale_flags: list = field(default_factory=list)
    p_state: Optional[float] = None
    p_use: Optional[float] = None
    steam_state: str = "UNKNOWN"
    kalshi_move_pp: Optional[float] = None
    news_state: str = "OK"

    def block(self, why: str):
        self.decision = "BLOCK"
        self.reasons.append(why)

    def hold(self, why: str):
        if self.decision == "ALLOW":
            self.decision = "HOLD"
        self.reasons.append(why)

    def requote(self, why: str):
        if self.decision == "ALLOW":
            self.decision = "REQUOTE"
        self.reasons.append(why)


# ---------------------------------------------------------------- rules
def staleness(leg: Leg, q: Quote, book: Book, news: News, live: Optional[Live], d: Decision):
    if q.age_s > QUOTE_MAX_AGE_S or q.width is None or q.width > QUOTE_MAX_WIDTH + 1e-9:
        d.stale_flags.append("S1")
    if news.rating_before_latest_report or news.own_status_changed:
        d.stale_flags.append("S2")
    if book.age_s is None or book.age_s > BOOK_MAX_AGE_S or book.n_books < BOOK_MIN_BOOKS:
        d.stale_flags.append("S3")
    if leg.phase == "PRE" and 0 <= leg.lead_min <= 120 and (leg.model_age_s is None or leg.model_age_s > MODEL_MAX_AGE_S_LATE):
        d.stale_flags.append("S4")
    if leg.phase == "LIVE":
        if live is None or live.last_play_age_s is None or live.last_play_age_s > LIVE_MAX_PLAY_AGE_S \
                or live.score_mismatch or not live.score_consistent_with_prev_poll:
            d.stale_flags.append("S5")
    if "S1" in d.stale_flags:
        d.requote("S1_quote_stale_or_wide")
    if "S2" in d.stale_flags:
        d.hold("S2_rating_predates_news")
    if "S4" in d.stale_flags:
        d.hold("S4_model_stale")
    if "S5" in d.stale_flags:
        d.block("S5_live_state_stale")


def steam(q: Quote, book: Book, d: Decision):
    # Book steam (ST1/ST2): needs a fresh 2+ book capture; otherwise UNKNOWN (the archive norm).
    if "S3" not in d.stale_flags and book.fair_now is not None and book.fair_ref is not None:
        mv = book.fair_now - book.fair_ref
        if mv <= -STEAM_PP:
            d.steam_state = "AGAINST"
            kal = None if (q.mid is None or q.first_mid is None) else q.mid - q.first_mid
            if kal is None or kal > mv / 2.0:
                d.block("ST1_against_steam_kalshi_not_moved")
            else:
                d.requote("ST1_against_steam_requote")
        elif mv >= STEAM_PP:
            d.steam_state = "FOR"        # ST2: never boosts probability or rank
        else:
            d.steam_state = "OK"
    # Kalshi's own move: information already in the mid; re-quote at the new mid, no shift.
    if q.mid is not None and q.first_mid is not None:
        d.kalshi_move_pp = round(q.mid - q.first_mid, 4)


def news_rules(leg: Leg, news: News, d: Decision):
    if news.own_status_changed:
        d.news_state = "OWN_STATUS"
        d.block("N1_own_status_change")
    if news.teammate_out_stamp_age_s is not None:
        if news.teammate_out_stamp_age_s < NEWS_WAIT_S and not news.teammate_out_mid_moved:
            d.news_state = "PENDING"
            d.hold("N4_news_pending")
        elif d.news_state == "OK":
            d.news_state = "TEAMMATE_OUT"
            # N3: re-quote at the new mid; never shift a threes probability for usage
            d.requote("N3_teammate_out_requote")


def live_gate(leg: Leg, q: Quote, live: Live, d: Decision, coef=M1_SPLIT_B):
    """G-LIVE-3PT-1."""
    if leg.side == "yes":
        d.block("G1_live_yes_threes")          # open YES floors hit 64% vs 0.853 pregame mid
        return
    st = leg_state(leg.side, leg.rung, live.m1)
    if st == "LOST":
        d.block("G1_already_lost")
        return
    if live.period < 3:
        d.block("G1_pre_halftime_unmodeled")   # model fitted at halftime only
        return
    if live.period > 3:
        d.block("G1_q4_unmodeled")             # no refit past the start of Q3 yet
        return
    lam = halftime_lambda(leg.mu3, live.a1, live.m1, coef)
    d.p_state = p_leg_halftime(leg.side, leg.rung, live.m1, lam)
    if d.p_state < LIVE_NO_MIN_STATE_P:
        d.block("G1_state_below_0.95")
    if q.ask is None or q.ask < LIVE_NO_MIN_ASK:
        d.block("G1_ask_below_0.95")
    if q.mid is not None and d.p_state - q.mid > MODEL_OVER_MID_FLAG:
        d.reasons.append("FLAG_model_over_mid")


def evaluate(leg: Leg, q: Quote, book: Book, news: News, live: Optional[Live] = None,
             coef=M1_SPLIT_B) -> Decision:
    d = Decision()
    staleness(leg, q, book, news, live, d)
    steam(q, book, d)
    news_rules(leg, news, d)
    if leg.is_prot and leg.side == "yes" and (q.ask is None or q.ask < PROT_YES_MIN_ASK):
        d.reasons.append("FLAG_prot_yes_under_96c")   # research flag only (CLA-296)
    if leg.phase == "LIVE":
        if live is None:
            d.block("G1_no_live_state")
        else:
            live_gate(leg, q, live, d, coef)
    p_model = d.p_state if leg.phase == "LIVE" else leg.p_model_pre
    if q.mid is not None:
        d.p_use = q.mid if p_model is None else min(p_model, q.mid)
    return d


def shadow_row(ts_utc: str, leg: Leg, q: Quote, book: Book, news: News, live: Optional[Live],
               d: Decision) -> dict:
    return {
        "schema": SCHEMA,
        "ts_utc": ts_utc,
        "phase": leg.phase,
        "ticker": leg.ticker,
        "side": leg.side,
        "series": leg.ticker.split("-")[0],
        "is_prot": leg.is_prot,
        "event_id": leg.event_id,
        "player": leg.player,
        "market": "player_threes",
        "rung": leg.rung,
        "lead_min": leg.lead_min,
        "mu3": leg.mu3,
        "p_model_pre": leg.p_model_pre,
        "ask": q.ask, "bid": q.bid, "mid": q.mid, "width": q.width, "quote_age_s": q.age_s,
        "first_mid": q.first_mid, "kalshi_move_pp": d.kalshi_move_pp,
        "book_fair": book.fair_now, "book_ref": book.fair_ref, "book_n": book.n_books,
        "book_age_s": book.age_s, "steam_state": d.steam_state,
        "news_state": d.news_state,
        "open_audit": {"wo36": leg.wo36, "wosh": leg.wosh,
                       "o1": None if live is None else live.o1,
                       "s1": None if live is None else live.s1},
        "live": None if live is None else {
            "period": live.period, "a1": live.a1, "m1": live.m1,
            "halftime_margin": live.halftime_margin,
            "last_play_age_s": live.last_play_age_s,
            "leg_state": leg_state(leg.side, leg.rung, live.m1),
            "p_state": d.p_state},
        "stale_flags": d.stale_flags,
        "p_use": d.p_use,
        "decision": d.decision,
        "reasons": d.reasons,
        "promoted": False,
        "stake_delta_usd": 0.0,
        "result": None,
    }


if __name__ == "__main__":
    import sys
    for line in sys.stdin:
        r = json.loads(line)
        lam = halftime_lambda(r["mu3"], r["a1"], r["m1"], M1_SPLIT_A)
        print(json.dumps({"player": r.get("player"), "lam": round(lam, 6),
                          "p1": round(p_leg_halftime(r["side"], r["thr"], r["m1"], lam), 6)}))
