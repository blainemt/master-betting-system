"""CLA-680 live and sharp-market gate, rule version cla680-v2. SHADOW ONLY.

NOT EXECUTED. The research runner asks for approval before running python3, so
this file was written against the jq programs in README.md and has not been run.
The jq backtest output it should reproduce is shadow_v2_all.jsonl (backtest
mode: --backtest ../CLA-638_scripts/j638.jsonl).

This module never places orders, never creates or accepts RFQs, never opens a
database and never reads environment variables. Every input is a plain dict or
dataclass supplied by the caller. The output is one shadow row per candidate leg
in schema cla680.live_sharp_gate.v2. The placer must not read these rows.

Changes from cla638-v1 (CLA-638_scripts/cla638_live_gate.py), each tied to a
defect found in CLA-680 section 6:
  D1  in_play is recomputed at evaluation time from a verified start source.
      The caller's `live` flag and the pool phase are never trusted.
  D2  Steam uses integer half-cents. v1 used round((mid - mid_ref) * 100) on
      floats, so 263 of 1,361 legs with a 1.5c move landed in FLAT and 1,098 in
      UP2/DN2 by floating-point noise alone.
  D3  Steam threshold is a true 2c (4 half-cents). v1 counted 1.5c moves as
      UP2/DN2, and those 1,098 legs were noise (hit minus last mid 0.0).
  D4  The steam reference must be two-sided (bid >= 0.30). If it is not, or is
      missing, steam is NOT_EVALUATED, never FLAT or PASS.
  D5  The floor is actually tested: p_leg = min(model_p, mid_now) >= floor.
      v1 raised an L2 flag but had no floor parameter.
  D6  Missing news or book data fails closed (HOLD) instead of passing.
  D7  YES player props must be *PROT; a non-protected YES prop is BLOCKED.
      *PROT YES below 0.96 returns SWITCH_PLAYER (never a tighter rung).
  D8  NCAAB is detected by series prefix and sport label, not one string.
  D9  Blocked legs carry p_use = None.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from typing import Optional

RULE_VERSION = "cla680-v2"
SCHEMA = "cla680.live_sharp_gate.v2"
BAND = ("TIGHT", "WIDE_5_7", "WIDE_BB")
WIDE = ("WIDE_5_7", "WIDE_BB")
BLOCK_CLASSES = ("NO_BID", "EMPTY_BOOK", "OUT_OF_BAND")
NCAAB_PREFIXES = ("KXNCAAMB", "KXNCAAWB", "KXNCAAB")
NCAAB_SPORTS = ("ncaab", "NCAAB", "basketball_ncaab", "cbb", "CBB")

QUOTE_MAX_AGE_S = 120          # L1: order-book read must be this fresh at submission
POOL_MAX_AGE_MIN = 30          # L1p: pool row older than this -> re-read before ranking
STEAM_HALF_C = 4               # L2: 4 half-cents = 2c
BOOK_MAX_AGE_S = 900           # L2b: book last_update must be this fresh (team legs)
BOOK_MOVE_PTS = 1.5            # L2b: total/spread move against the leg since mid_ref
NEWS_HOLD_MIN = 20             # L4: hold after an Out/Doubtful stamp on a 20+ min player
TAPE_MAX_AGE_S = 120           # L5: live tape freshness
NHL_EARLY_ELAPSED_S = 1800     # L5b shadow
NHL_EARLY_MID = 0.95           # L5b shadow
PROT_YES_MIN_MID = 0.96        # L6


def half_cents(x: float) -> int:
    """Price in integer half-cents. Kalshi asks and bids are whole cents, so a
    mid is always an exact multiple of 0.005; rounding x * 200 is exact."""
    return int(round(x * 200))


def classify(ask: Optional[float], bid: Optional[float]) -> tuple[str, Optional[int]]:
    """CLA-264 quote classifier on integer cents."""
    if ask is None:
        return "NO_BID", None
    a = int(round(ask * 100))
    two = bid is not None and bid > 0
    if not two:
        return "NO_BID", None
    b = int(round(bid * 100))
    w = a - b
    if a > 98 or a < 80:
        return "OUT_OF_BAND", w
    if b < 30:
        return "EMPTY_BOOK", w
    if w >= 8:
        return "WIDE_BB", w
    if w >= 5:
        return "WIDE_5_7", w
    return "TIGHT", w


def mid_of(ask: float, bid: Optional[float]) -> float:
    return (ask + bid) / 2 if (bid is not None and bid > 0) else ask


def is_ncaab(series: str, sport: str) -> bool:
    return sport in NCAAB_SPORTS or any(series.upper().startswith(p) for p in NCAAB_PREFIXES)


def steam(mid_now: float, ref_ask: Optional[float], ref_bid: Optional[float]) -> tuple[Optional[int], str]:
    """Return (steam in half-cents, class). Reference must be two-sided, bid >= 0.30."""
    if ref_ask is None or ref_bid is None or ref_bid < 0.2999 or ref_bid <= 0:
        return None, "NOT_EVALUATED"
    s = half_cents(mid_now) - half_cents(mid_of(ref_ask, ref_bid))
    if s >= STEAM_HALF_C:
        return s, "UP2"
    if s <= -STEAM_HALF_C:
        return s, "DN2"
    return s, "FLAT"


@dataclass
class Quote:
    ask: float
    bid: Optional[float]
    read_ts: float                       # epoch seconds of the order-book read


@dataclass
class LegInput:
    leg: str                             # "TICKER:side"
    series: str
    side: str                            # "yes" or "no"
    sport: str
    game: str
    is_player_prop: bool
    is_prot: bool                        # ticker is a *PROT protected market
    quote: Quote                         # order-book read at evaluation
    ref_ask: Optional[float] = None      # pool quote used for ranking (mid_ref)
    ref_bid: Optional[float] = None
    ref_ts: Optional[float] = None
    model_p: Optional[float] = None
    start_ts_verified: Optional[float] = None   # ESPN/league schedule, NOT the Kalshi fallback clock
    start_source: Optional[str] = None
    # sharp book (team legs only; None for props)
    book_last_update_ts: Optional[float] = None
    book_line_ref: Optional[float] = None       # total/spread at ref_ts
    book_line_now: Optional[float] = None
    book_sign: int = 0                   # +1 if line up hurts the leg (NO over), -1 if it helps
    # news
    news_source_ok: bool = False         # injury feed read succeeded for this team
    last_out_stamp_ts: Optional[float] = None   # latest Out/Doubtful on a 20+ min player, leg's team
    # live state (needed only if in play)
    tape_last_play_ts: Optional[float] = None
    tape_score_matches_ladder: Optional[bool] = None
    nhl_elapsed_s: Optional[float] = None
    extra: dict = field(default_factory=dict)


def evaluate(x: LegInput, now: float, floor: float, live_allowed: bool = False) -> dict:
    """One shadow decision. Never shifts a probability; p_use is min(model_p, mid_now)."""
    q = x.quote
    cls, width = classify(q.ask, q.bid)
    mid = mid_of(q.ask, q.bid)
    s_half, s_cls = steam(mid, x.ref_ask, x.ref_bid)
    flags: list[str] = []
    action = "PASS"

    def block(code: str, act: str = "BLOCK") -> None:
        nonlocal action
        flags.append(code)
        if action not in ("BLOCK", "SWITCH_PLAYER"):
            action = act

    # D1: phase from a verified start source only.
    if x.start_ts_verified is None or x.start_source in (None, "kalshi_fallback", "pool"):
        in_play = None
        block("L0_START_UNVERIFIED", "HOLD")
    else:
        in_play = now >= x.start_ts_verified

    # L0: quote class, NCAAB, *PROT rule.
    if cls in BLOCK_CLASSES:
        block("L0_QUOTE_CLASS_" + cls)
    if is_ncaab(x.series, x.sport):
        block("L0_NCAAB_LIVE_EXCLUDED")
    if x.is_player_prop and x.side == "yes" and not x.is_prot:
        block("L0_YES_PROP_NOT_PROT")

    # L1: order-book read freshness.
    if now - q.read_ts > QUOTE_MAX_AGE_S:
        block("L1_REQUOTE_AGE", "REQUOTE")

    # L2: steam; floor re-check on the fresh mid (D4, D5).
    if s_cls == "NOT_EVALUATED":
        flags.append("L2_STEAM_NOT_EVALUATED")
    elif s_cls in ("UP2", "DN2"):
        flags.append("L2_STEAM_" + s_cls)
    p_leg = min(x.model_p, mid) if x.model_p is not None else mid
    if p_leg < floor:
        block("L2_BELOW_FLOOR_ON_MID")
        if x.ref_ask is not None and mid_of(x.ref_ask, x.ref_bid) >= floor:
            flags.append("L2_FLOOR_FLIP_DOWN")

    # L2b: book stamp and book move (team legs only), fail closed (D6).
    if not x.is_player_prop:
        if x.book_last_update_ts is None or now - x.book_last_update_ts > BOOK_MAX_AGE_S:
            block("L2b_BOOK_STAMP_MISSING_OR_STALE", "HOLD")
        elif (x.book_line_ref is not None and x.book_line_now is not None and x.ref_ts is not None
              and x.book_last_update_ts > x.ref_ts):
            against = (x.book_line_now - x.book_line_ref) * x.book_sign
            if against >= BOOK_MOVE_PTS and q.read_ts < x.book_last_update_ts:
                block("L2b_BOOK_MOVED_AFTER_QUOTE", "REQUOTE")

    # L3: wide pre-game quotes are priced at the mid (already p_leg).
    if cls in WIDE and in_play is False:
        flags.append("L3_WIDE_PRICE_AT_MID")

    # L4: news hold, fail closed (D6).
    if not x.news_source_ok:
        block("L4_NEWS_SOURCE_UNAVAILABLE", "HOLD")
    elif x.last_out_stamp_ts is not None and now < x.last_out_stamp_ts + NEWS_HOLD_MIN * 60:
        block("L4_NEWS_HOLD", "HOLD")
    elif x.last_out_stamp_ts is not None and q.read_ts < x.last_out_stamp_ts + NEWS_HOLD_MIN * 60:
        block("L4_QUOTE_PREDATES_NEWS_WINDOW", "REQUOTE")

    # L5: in-play legs.
    if in_play:
        if not live_allowed:
            block("L5_IN_PLAY_NOT_REQUESTED")
        tape_age = None if x.tape_last_play_ts is None else now - x.tape_last_play_ts
        if tape_age is None or tape_age > TAPE_MAX_AGE_S or x.tape_score_matches_ladder is not True:
            block("L5_TAPE_STALE_OR_MISMATCH")
        if (x.sport.lower() == "nhl" and x.nhl_elapsed_s is not None
                and x.nhl_elapsed_s < NHL_EARLY_ELAPSED_S and mid >= NHL_EARLY_MID):
            flags.append("L5b_SHADOW_NHL_EARLY_EXTREME")

    # L6: protected YES floor -> switch player, never a tighter rung (D7).
    if x.is_prot and x.side == "yes" and mid < PROT_YES_MIN_MID:
        flags.append("L6_PROT_YES_BELOW_96")
        action = "SWITCH_PLAYER" if action != "BLOCK" else action

    return {
        "schema": SCHEMA, "rule_version": RULE_VERSION, "eval_ts": now,
        "leg": x.leg, "series": x.series, "side": x.side, "sport": x.sport, "game": x.game,
        "is_prot": x.is_prot, "ask": q.ask, "bid": q.bid, "mid": round(mid, 4), "width_c": width,
        "quote_class": cls, "quote_age_s": round(now - q.read_ts, 1),
        "mid_ref": None if x.ref_ask is None else round(mid_of(x.ref_ask, x.ref_bid), 4),
        "ref_age_min": None if x.ref_ts is None else round((now - x.ref_ts) / 60, 1),
        "steam_halfc": s_half, "steam_class": s_cls,
        "start_source": x.start_source, "in_play": in_play,
        "book_age_s": None if x.book_last_update_ts is None else round(now - x.book_last_update_ts, 1),
        "news_source_ok": x.news_source_ok,
        "tape_age_s": None if x.tape_last_play_ts is None else round(now - x.tape_last_play_ts, 1),
        "floor": floor, "model_p": x.model_p,
        "p_use": None if action in ("BLOCK", "SWITCH_PLAYER") else round(p_leg, 4),
        "flags": flags, "action": action,
    }


def backtest_row(r: dict, floor: float = 0.85) -> dict:
    """Mirror of the jq stage that wrote shadow_v2_all.jsonl from j638.jsonl.
    Tracker rows have no model_p, no start source, no book stamps and no live
    rows, so only L0 (class, NCAAB), L2, L3 and the news-label flag apply."""
    band = lambda c: c in BAND
    mid = r["mid"]
    mid_e = r.get("midE")
    b_e = None if mid_e is None else 2 * mid_e - r["aE"]
    ref_ok = mid_e is not None and (r["aE"] - mid_e) > 0.0001 and b_e >= 0.2999
    s2 = (half_cents(mid) - half_cents(mid_e)) if ref_ok else None
    sc = "NOT_EVALUATED" if s2 is None else ("UP2" if s2 >= 4 else ("DN2" if s2 <= -4 else "FLAT"))
    qc = r["qc"]
    flags = []
    if not band(qc):
        flags.append("L0_QUOTE_CLASS")
    if r["sp"] == "ncaab":
        flags.append("L0_NCAAB_LIVE_EXCLUDED")
    if sc == "NOT_EVALUATED":
        flags.append("L2_STEAM_NOT_EVALUATED")
    if sc in ("UP2", "DN2"):
        flags.append("L2_STEAM_RECHECK_FLOOR")
    if ref_ok and mid_e >= floor > mid:
        flags.append("L2_FLOOR_FLIP_DOWN")
    if qc in WIDE:
        flags.append("L3_WIDE_PRICE_AT_MID")
    if r.get("injF") != r.get("injL"):
        flags.append("L4_NEWS_CHANGED_REQUOTE")
    if not band(qc) or r["sp"] == "ncaab":
        action = "BLOCK"
    elif mid < floor:
        action = "BLOCK_FLOOR"
    elif qc in WIDE:
        action = "PRICE_AT_MID"
    else:
        action = "PASS"
    return {"schema": SCHEMA, "rule_version": "cla680-v2-backtest", "slate_date": r["d"],
            "leg": r["l"], "series": r["se"], "side": r["sd"], "sport": r["sp"], "game": r["g"],
            "ask": r["a"], "bid": r.get("b"), "mid": round(mid, 4), "width_c": r.get("w"),
            "quote_class": qc, "quote_lead_min": r["ld"],
            "mid_ref": None if mid_e is None else round(mid_e, 4), "ref_class": r.get("qcE"),
            "ref_two_sided": ref_ok, "steam_halfc": s2, "steam_class": sc,
            "floor": floor, "flags": flags,
            "p_use": round(mid, 4) if band(qc) else None, "action": action, "y": r.get("y")}


def main() -> None:
    ap = argparse.ArgumentParser(description="cla680-v2 shadow gate, backtest mode")
    ap.add_argument("--backtest", required=True, help="path to CLA-638_scripts/j638.jsonl")
    ap.add_argument("--out", required=True)
    ap.add_argument("--floor", type=float, default=0.85)
    a = ap.parse_args()
    n = 0
    with open(a.backtest) as f, open(a.out, "w") as g:
        for line in f:
            r = json.loads(line)
            if r.get("d", "9999") > "2026-12-26":
                continue  # holdout: Dec 27, 2026+ results are sealed
            g.write(json.dumps(backtest_row(r, a.floor)) + "\n")
            n += 1
    print(f"wrote {n} rows")


if __name__ == "__main__":
    main()
