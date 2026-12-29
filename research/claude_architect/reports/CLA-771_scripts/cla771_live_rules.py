"""CLA-771 live/sharp layer over the CLA-730 leg rules. SHADOW ONLY.

Research prototype. It does not import production code, call any API, or place,
quote or cancel anything. Inputs are plain dicts; the caller supplies the book
snapshots. UNEXECUTED: python3 needed approval in the runner that wrote it.
The executed reference is the jq stage in README.md (r771_shadow_replay.jsonl).

All prices are integer cents; mids are integer half-cents (ask_c + bid_c).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

SCHEMA = "cla771.live_rules.v1"

# Thresholds (report section 5). Every one is a shadow default, not a live setting.
TIGHT_W_C = 5            # width <= 5c
MIN_BID_C = 30           # bid >= 30c
SUBMIT_BOOK_MAX_AGE_S = 60     # L1: submit-time orderbook GET age
BUILD_TO_SUBMIT_MOVE_HC = 4    # L2: >= 2c (4 half-cents) against since build -> re-quote
TRACKER_STEAM_HC = 2           # L2 shadow flag: >= 1c in the 60-min tracker window
NEWS_HOLD_MIN = 20             # L3: news public but not in our snapshot
EARLY_LEAD_MIN = 360           # L4: placements earlier than T-6h are deferred
LATE_CUTOFF_MIN = 10           # L4: no new legs inside T-10 min
IN_PLAY_GRACE_S = 60           # R5/L5: tip - 60 s
BOOK_POLL_S = 300              # Odds API 5-minute feed cadence
BOOK_STALE_POLLS = 2           # book line is stale after 2 unchanged-and-unconfirmed polls
BOOK_MOVE_PP = 2.0             # L2b: |devig p move| >= 2 pp against since build (game lines/totals only)
PROT_MIN_C = 96                # R3
OUT_OF_SCOPE = {"soccer", "tennis", "ufc"}
CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}


@dataclass
class Book:
    ask_c: Optional[int]
    bid_c: Optional[int]
    age_s: Optional[float]  # seconds since the GET at evaluation time

    def tight(self) -> bool:
        return (self.ask_c is not None and self.bid_c is not None
                and self.ask_c - self.bid_c <= TIGHT_W_C and self.bid_c >= MIN_BID_C)

    def m2(self) -> Optional[int]:
        if self.ask_c is None or self.bid_c is None:
            return None
        return self.ask_c + self.bid_c


@dataclass
class Leg:
    ticker: str
    side: str                 # "yes" | "no"
    sport: str
    cls: str                  # PROT_FLOOR_YES | STD_PROP_YES | PROP_CEILING_NO | TAIL_TOTAL_NO | ALT_SPREAD_NO | ...
    is_prot_series: bool      # series-name check (CLA-709/712 Protas guard), never a substring test
    build_book: Book          # book at pool build
    submit_book: Book         # fresh GET at submit (L1)
    tip_epoch: Optional[int]  # trusted start: min(ESPN scoreboard, Odds API commence), else None
    now_epoch: int
    tracker_steam_hc: Optional[int] = None   # mnow - m60 in half-cents; None = no window (blind)
    news_in_flight: bool = False             # public injury/lineup news not yet in our snapshot
    news_age_min: Optional[float] = None
    book_devig_move_pp: Optional[float] = None  # Odds API consensus move against our side since build
    book_polls_unchanged: Optional[int] = None  # consecutive polls with no change and no confirm
    actions: list = field(default_factory=list)


def cla730_primary(leg: Leg, floor_c: int) -> str:
    """CLA-730 R0-R5 evaluated on the SUBMIT-time book (CLA-771 change)."""
    s = leg.sport.lower()
    if s in OUT_OF_SCOPE or s not in CORE:
        return "BLOCK_OUT_OF_SCOPE_SPORT"
    if s == "ncaab":
        return "BLOCK_RESEARCH_ONLY_SPORT"
    if leg.cls == "STD_PROP_YES" or (leg.cls.endswith("YES") and "PROP" in leg.cls and not leg.is_prot_series):
        return "BLOCK_YES_PROP_WITHOUT_PROT"
    if leg.cls == "PROP_CEILING_NO":
        return "BLOCK_PLAYER_NO_CEILING"
    b = leg.submit_book
    if leg.is_prot_series and leg.side == "yes" and (b.ask_c is None or b.ask_c < PROT_MIN_C):
        return "BLOCK_PROT_UNDER_96C"
    if leg.tip_epoch is None:
        return "HOLD_START_UNVERIFIED"
    if leg.now_epoch >= leg.tip_epoch - IN_PLAY_GRACE_S:
        return "BLOCK_IN_PLAY"
    if b.age_s is None or b.age_s > SUBMIT_BOOK_MAX_AGE_S:
        return "REQUOTE_SUBMIT_BOOK_STALE"
    if not b.tight():
        return "DROP_BOOK"
    if min(2 * b.ask_c, b.m2()) < 2 * floor_c:
        return "DROP_FLOOR_MID" if b.m2() < 2 * b.ask_c else "DROP_FLOOR_ASK"
    return "PASS"


def live_actions(leg: Leg) -> list:
    acts = []
    lead_min = None if leg.tip_epoch is None else (leg.tip_epoch - leg.now_epoch) / 60.0
    # L2 Kalshi move since build, measured on the submit GET (never the tracker).
    bm, sm = leg.build_book.m2(), leg.submit_book.m2()
    if bm is not None and sm is not None and bm - sm >= BUILD_TO_SUBMIT_MOVE_HC:
        acts.append("L2_REQUOTE_MOVED_AGAINST")   # R4 already re-ran on the submit book; re-rank (R11)
    if leg.tracker_steam_hc is None:
        acts.append("L2_STEAM_BLIND")
    elif leg.tracker_steam_hc <= -TRACKER_STEAM_HC:
        acts.append("L2_FLAG_TRACKER_STEAM_AGAINST")   # telemetry only (REJECTED as gate)
    # L2b sharp book (Odds API), game lines / totals / boosters only.
    if leg.cls in ("TAIL_TOTAL_NO", "ALT_SPREAD_NO", "TOTAL_FLOOR_YES", "SPREAD_YES", "MONEYLINE_YES", "MONEYLINE_NO"):
        if leg.book_polls_unchanged is None:
            acts.append("L2B_BOOK_NOT_EVALUATED")
        elif leg.book_polls_unchanged >= BOOK_STALE_POLLS:
            acts.append("L2B_BOOK_STALE")
        elif leg.book_devig_move_pp is not None and leg.book_devig_move_pp >= BOOK_MOVE_PP:
            acts.append("L2B_HOLD_REQUOTE_BOOK_MOVE")
    # L3 news in flight.
    if leg.news_in_flight and (leg.news_age_min is None or leg.news_age_min < NEWS_HOLD_MIN):
        acts.append("L3_HOLD_NEWS_IN_FLIGHT")
    # L4 timing window.
    if lead_min is not None:
        if lead_min > EARLY_LEAD_MIN:
            acts.append("L4_DEFER_EARLY")
        elif 0 < lead_min <= LATE_CUTOFF_MIN:
            acts.append("L4_LATE_NO_NEW_LEGS")
    return acts


def evaluate_leg(leg: Leg, floor_c: int) -> dict:
    p = cla730_primary(leg, floor_c)
    acts = live_actions(leg)
    if p.startswith("BLOCK"):
        decision = "BLOCK"
    elif p == "PASS" and ("L3_HOLD_NEWS_IN_FLIGHT" in acts or "L2B_HOLD_REQUOTE_BOOK_MOVE" in acts):
        decision = "HOLD"
    elif p == "PASS" and ("L4_DEFER_EARLY" in acts or "L4_LATE_NO_NEW_LEGS" in acts):
        decision = "DEFER"
    elif p == "PASS":
        decision = "PASS"
    elif p.startswith("REQUOTE") or p.startswith("HOLD"):
        decision = "REQUOTE"
    else:
        decision = "DROP"
    b = leg.submit_book
    m2 = b.m2()
    return {
        "schema": SCHEMA, "shadow_only": True, "leg": f"{leg.ticker}:{leg.side}",
        "sport": leg.sport, "cls": leg.cls, "prot": leg.is_prot_series,
        "ask_c": b.ask_c, "bid_c": b.bid_c, "submit_book_age_s": b.age_s, "tight": b.tight(),
        "mid_fresh": None if m2 is None else m2 / 200.0,
        "p_floor": None if m2 is None or b.ask_c is None else min(2 * b.ask_c, m2) / 200.0,
        "p_ask_arm": None if b.ask_c is None else b.ask_c / 100.0,   # R4A counterfactual arm
        "r4a_would_pass": (b.tight() and b.ask_c is not None and b.ask_c >= floor_c),
        "build_to_submit_move_hc": None if (leg.build_book.m2() is None or m2 is None) else m2 - leg.build_book.m2(),
        "tracker_steam_hc": leg.tracker_steam_hc, "book_devig_move_pp": leg.book_devig_move_pp,
        "news_in_flight": leg.news_in_flight,
        "lead_min": None if leg.tip_epoch is None else round((leg.tip_epoch - leg.now_epoch) / 60.0, 1),
        "floor_c": floor_c, "cla730_primary": p, "live_actions": acts, "decision": decision,
    }


if __name__ == "__main__":
    T = 1_800_000_000
    def mk(**kw):
        base = dict(ticker="KXNHLTOTAL-26DEC30AAABBB-10", side="no", sport="nhl", cls="TAIL_TOTAL_NO",
                    is_prot_series=False, build_book=Book(93, 91, 3600), submit_book=Book(93, 91, 5),
                    tip_epoch=T + 7200, now_epoch=T, tracker_steam_hc=None, book_polls_unchanged=0,
                    book_devig_move_pp=0.5)
        base.update(kw)
        return Leg(**base)
    # 1. booster passes R4 at 90 (mid 92c), steam blind is telemetry only
    r = evaluate_leg(mk(), 90); assert r["decision"] == "PASS", r
    # 2. stale submit GET -> re-quote
    r = evaluate_leg(mk(submit_book=Book(93, 91, 400)), 90); assert r["cla730_primary"] == "REQUOTE_SUBMIT_BOOK_STALE", r
    # 3. sharp book moved 2.5 pp against -> HOLD
    r = evaluate_leg(mk(book_devig_move_pp=2.5), 90); assert r["decision"] == "HOLD", r
    # 4. *PROT YES at 95c -> BLOCK (R3), even with fresh book
    r = evaluate_leg(mk(ticker="KXNBAPTSPROT-26DEC30AAABBB-X10", side="yes", sport="nba", cls="PROT_FLOOR_YES",
                        is_prot_series=True, submit_book=Book(95, 94, 5)), 90)
    assert r["cla730_primary"] == "BLOCK_PROT_UNDER_96C", r
    # 5. in play -> BLOCK
    r = evaluate_leg(mk(now_epoch=T + 7200 - 30), 90); assert r["decision"] == "BLOCK", r
    # 6. no trusted start -> REQUOTE (fail closed)
    r = evaluate_leg(mk(tip_epoch=None), 90); assert r["cla730_primary"] == "HOLD_START_UNVERIFIED", r
    # 7. 90/89 book: R4 drops it, R4A arm would pass (logged, not acted on)
    r = evaluate_leg(mk(submit_book=Book(90, 89, 5)), 90)
    assert r["cla730_primary"] == "DROP_FLOOR_MID" and r["r4a_would_pass"], r
    # 8. news in flight on a passing *PROT 97c leg -> HOLD
    r = evaluate_leg(mk(ticker="KXNBAREBPROT-26DEC30AAABBB-Y4", side="yes", sport="nba", cls="PROT_FLOOR_YES",
                        is_prot_series=True, submit_book=Book(97, 96, 5), news_in_flight=True, news_age_min=5), 90)
    assert r["decision"] == "HOLD", r
    # 9. 7 h before start -> DEFER
    r = evaluate_leg(mk(tip_epoch=T + 7 * 3600), 90); assert r["decision"] == "DEFER", r
    print("9/9 self-checks passed")
