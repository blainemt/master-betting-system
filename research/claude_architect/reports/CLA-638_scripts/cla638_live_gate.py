"""CLA-638 live and sharp-market gate (rule version cla638-v1). SHADOW ONLY.

NOT EXECUTED: the research runner refused python3, so this port was written
against the inline jq programs in README.md and has not been run or tested.

It never places orders, never sends RFQs and never opens any database.
Inputs are plain dicts (an order-book quote, pool reference values, news and
tape state); output is a shadow row in schema cla638.series_live_sharp.v1.

Backtest mode:
    python3 cla638_live_gate.py --backtest CLA-638_scripts/j638.jsonl \
        --date 2026-12-26 --out CLA-638_scripts/shadow_py_dec26.jsonl
should reproduce shadow_cla638_dec26.jsonl field for field (flags and action
use the backtest age rule: tracker quote older than 30 minutes -> REQUOTE).
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from typing import Optional

RULE_VERSION = "cla638-v1"
SCHEMA = "cla638.series_live_sharp.v1"
BAND = ("TIGHT", "WIDE_5_7", "WIDE_BB")
BLOCK_CLASSES = ("NO_BID", "EMPTY_BOOK", "OUT_OF_BAND")

LIVE_MAX_QUOTE_AGE_S = 120      # L1, live use
BACKTEST_MAX_QUOTE_AGE_MIN = 30  # L1, backtest tracker snapshots
STEAM_C = 2                     # L2
DK_MOVE_PTS = 1.5               # L2b
NEWS_HOLD_MIN = 20              # L4
TAPE_MAX_AGE_S = 120            # L5
NHL_EARLY_ELAPSED_S = 1800      # L5b
NHL_EARLY_MID = 0.95            # L5b
PROT_YES_MIN_MID = 0.96         # L6


def classify(ask: Optional[float], bid: Optional[float]) -> tuple[str, Optional[int]]:
    """CLA-264 quote classifier. Returns (class, width in cents or None)."""
    two = bid is not None and bid > 0
    width = round((ask - bid) * 100) if (two and ask is not None) else None
    if not two or ask is None:
        return "NO_BID", width
    if ask > 0.9801 or ask < 0.7999:
        return "OUT_OF_BAND", width
    if bid < 0.2999:
        return "EMPTY_BOOK", width
    if width >= 8:
        return "WIDE_BB", width
    if width >= 5:
        return "WIDE_5_7", width
    return "TIGHT", width


def mid_of(ask: float, bid: Optional[float]) -> float:
    return (ask + bid) / 2 if (bid is not None and bid > 0) else ask


def steam_class(steam_c: Optional[int]) -> str:
    if steam_c is None:
        return "NO_T3H_QUOTE"
    if steam_c > 1:
        return "UP2"
    if steam_c < -1:
        return "DN2"
    return "FLAT"


def band_entry(mid_t3h: Optional[float]) -> str:
    if mid_t3h is None:
        return "UNKNOWN"
    if mid_t3h < 0.80:
        return "ROSE_IN"
    if mid_t3h > 0.98:
        return "FELL_IN"
    return "WAS_IN"


@dataclass
class LegContext:
    leg: str                      # "TICKER:side"
    series: str
    side: str
    sport: str
    game: str
    ask: float
    bid: Optional[float]
    quote_age_s: float            # seconds since the order-book read (live use)
    mid_t3h: Optional[float] = None
    class_t3h: Optional[str] = None
    model_p: Optional[float] = None
    is_prot_yes: bool = False
    live: bool = False
    dk_move_against: Optional[float] = None
    news_hold_remaining_min: float = 0.0
    tape_age_s: Optional[float] = None
    tape_mismatch: bool = False
    nhl_elapsed_s: Optional[float] = None
    extra: dict = field(default_factory=dict)


def live_sharp_gate(c: LegContext) -> dict:
    """Return a shadow decision. Never shifts a probability beyond the mid."""
    cls, width = classify(c.ask, c.bid)
    mid = mid_of(c.ask, c.bid)
    flags: list[str] = []
    steam = None if c.mid_t3h is None else round((mid - c.mid_t3h) * 100)
    p_leg = min(c.model_p, mid) if c.model_p is not None else mid

    action = "OK"
    if cls in BLOCK_CLASSES or c.sport == "ncaab":
        flags.append("L0_BLOCK")
        action = "BLOCK"
    elif c.news_hold_remaining_min > 0:
        flags.append("L4_NEWS_HOLD")
        action = "HOLD"
    elif c.quote_age_s > LIVE_MAX_QUOTE_AGE_S:
        flags.append("L1_REQUOTE_AGE")
        action = "REQUOTE"

    if steam is not None and abs(steam) >= STEAM_C:
        flags.append("L2_STEAM_RECHECK_FLOOR")
    if c.dk_move_against is not None and abs(c.dk_move_against) >= DK_MOVE_PTS:
        flags.append("L2b_DK_REQUOTE")
        if action == "OK":
            action = "REQUOTE"

    wide = cls in ("WIDE_5_7", "WIDE_BB")
    if wide and not c.live:
        flags.append("L3_WIDE_PRICE_AT_MID")
        if action == "OK":
            action = "PRICE_AT_MID"
        rose = steam is not None and steam >= STEAM_C
        arrived = c.class_t3h is not None and c.class_t3h not in BAND
        if rose or arrived:
            flags.append("L3b_SHADOW_WARN")

    if c.live and action not in ("BLOCK",):
        stale = (c.tape_age_s is None or c.tape_age_s > TAPE_MAX_AGE_S or c.tape_mismatch)
        if stale:
            flags.append("L5_STALE_TAPE")
            action = "BLOCK"
        elif (c.sport == "nhl" and c.nhl_elapsed_s is not None
              and c.nhl_elapsed_s < NHL_EARLY_ELAPSED_S and mid >= NHL_EARLY_MID):
            flags.append("L5b_SHADOW_WARN")

    if c.is_prot_yes and mid < PROT_YES_MIN_MID and action != "BLOCK":
        flags.append("L6_PROT_BELOW_96_SWITCH_PLAYER")
        action = "BLOCK"

    return {
        "schema": SCHEMA, "rule_version": RULE_VERSION, "leg": c.leg,
        "series": c.series, "side": c.side, "sport": c.sport, "game": c.game,
        "ask": c.ask, "bid": c.bid, "mid": round(mid, 4), "width_c": width,
        "quote_class": cls, "quote_age_s": c.quote_age_s,
        "mid_t3h": None if c.mid_t3h is None else round(c.mid_t3h, 4),
        "steam_c": steam, "steam_class": steam_class(steam),
        "band_entry": band_entry(c.mid_t3h), "dk_move_against": c.dk_move_against,
        "tape_age_s": c.tape_age_s, "tape_mismatch": c.tape_mismatch,
        "flags": flags, "p_use": round(p_leg, 4), "action": action,
    }


def backtest_row(r: dict) -> dict:
    """Mirror of the jq shadow stage (README, 'Shadow file and p8')."""
    mid = mid_of(r["a"], r.get("b"))
    mid_e = r.get("midE")
    s = None if mid_e is None else round((mid - mid_e) * 100)
    qc = r["qc"]
    flags = []
    if qc in ("NO_BID", "EMPTY_BOOK"):
        flags.append("F1_NO_TWO_SIDED")
    if qc == "OUT_OF_BAND":
        flags.append("OUT_OF_BAND")
    if qc in ("WIDE_5_7", "WIDE_BB"):
        flags.append("L3_WIDE_PRICE_AT_MID")
    if r["ld"] > BACKTEST_MAX_QUOTE_AGE_MIN:
        flags.append("L1_REQUOTE_AGE")
    if s is not None and (s > 1 or s < -1):
        flags.append("L2_STEAM_RECHECK_FLOOR")
    if r.get("injF") != r.get("injL"):
        flags.append("L4_NEWS_RECHECK")
    if r["sp"] == "ncaab":
        flags.append("NCAAB_RESEARCH_ONLY")
    if qc in BLOCK_CLASSES or r["sp"] == "ncaab":
        action = "BLOCK"
    elif r["ld"] > BACKTEST_MAX_QUOTE_AGE_MIN:
        action = "REQUOTE"
    elif qc in ("WIDE_5_7", "WIDE_BB"):
        action = "PRICE_AT_MID"
    else:
        action = "OK"
    return {
        "schema": SCHEMA, "slate_date": r["d"], "leg": r["l"], "series": r["se"],
        "side": r["sd"], "sport": r["sp"], "game": r["g"], "espn_game": r.get("eg"),
        "ask": r["a"], "bid": r.get("b"), "mid": round(mid, 4), "width_c": r.get("w"),
        "quote_class": qc, "quote_age_min": r["ld"],
        "mid_t3h": None if mid_e is None else round(mid_e, 4),
        "quote_age_t3h_min": r.get("ldE"), "steam_c": s, "steam_class": steam_class(s),
        "band_entry": band_entry(mid_e), "width_flickers": r.get("nfl"),
        "injury_first": r.get("injF"), "injury_last": r.get("injL"),
        "flags": flags, "p_use": round(mid, 4), "action": action, "y": r.get("y"),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--backtest", required=True, help="path to j638.jsonl")
    ap.add_argument("--date", required=True, help="slate date YYYY-MM-DD (must be <= 2026-12-26)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if a.date > "2026-12-26":
        raise SystemExit("holdout: Dec 27, 2026+ results are sealed")
    n = 0
    with open(a.backtest) as f, open(a.out, "w") as g:
        for line in f:
            r = json.loads(line)
            if r.get("d") != a.date:
                continue
            g.write(json.dumps(backtest_row(r)) + "\n")
            n += 1
    print(f"wrote {n} rows")


if __name__ == "__main__":
    main()
