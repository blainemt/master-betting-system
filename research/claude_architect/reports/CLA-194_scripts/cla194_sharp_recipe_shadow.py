#!/usr/bin/env python3
"""CLA-194 shadow sidecar: reverse-engineered sharp-account recipes as telemetry.

STATUS: PROTOTYPE, NEVER EXECUTED. Python was refused in the research runner
on 2026-12-27, so nothing below has been run. First test to run:

    python3 cla194_sharp_recipe_shadow.py --selftest      # must print "selftest ok"

What it does
------------
Reads candidate legs (JSONL on stdin or --legs FILE) and writes one shadow row
per leg (JSONL on stdout). It never changes a probability, never blocks a leg,
never talks to an exchange, never opens a database. The probability of record
stays the fresh Kalshi mid (or min(model, mid) where the gate already uses it).

Input row (one JSON object per line); only `leg_id`, `ask`, `bid` are required:
    leg_id        str    ticker + ":" + side
    sport         str    nba | nfl | nhl | ncaab | ncaaf | mlb   (others are skipped)
    side          str    yes | no
    is_prot       bool   Protected Pick series (*PROT)
    ask, bid      float  current Kalshi quote for OUR side, dollars (0-1)
    first_ask, first_bid   float  first quote seen for the leg today (optional)
    min_ask_since_first    float  lowest ask seen since the first quote (optional)
    book_fair     float  devigged sportsbook probability for OUR side (optional)
    book_asof_utc str    time the book line was read (optional)
    quote_asof_utc str   time the Kalshi quote was read (optional)
    dabble_dec    float  Dabble decimal price of the leg (Dabble legs only)
    model_p       float  our model probability (optional)

Output row = schema v1 (see report section 10.3).
"""
import argparse
import json
import math
import sys
from datetime import datetime

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
SCHEMA = "cla194_sharp_recipe_shadow_v1"

# Frozen 2026-12-27. Do not tune without a new pre-registration.
TIGHT_W = 0.0501          # quote counts as tight at 5c or less
BOOK_EDGE = 0.03          # Swisstony-style gap threshold
BOOK_STALE_MIN = 20.0     # book line older than this vs the Kalshi quote = stale
DABBLE_EDGE = 0.03
TICK = 0.01


def band(px):
    """Entry-price band of our side (the 88M recipe keys on this)."""
    if px is None:
        return None
    for hi, name in ((0.30, "00-30"), (0.50, "30-50"), (0.70, "50-70"),
                     (0.90, "70-90"), (0.95, "90-95")):
        if px < hi:
            return name
    return "95+"


def taker_fee(px):
    """Kalshi taker fee per contract before per-order rounding (0.07*p*(1-p))."""
    return 0.07 * px * (1.0 - px)


def maker_fee(px):
    return 0.0175 * px * (1.0 - px)


def rest_price(first_ask, first_bid):
    """Probe-then-rest price: one tick above the first bid, never at the ask."""
    if first_ask is None or first_bid is None or first_bid <= 0:
        return None
    r = first_bid + TICK
    if r > first_ask - TICK + 1e-9:
        r = first_bid
    return round(r, 2)


def minutes_between(a, b):
    try:
        ta = datetime.fromisoformat(a.replace("Z", "+00:00"))
        tb = datetime.fromisoformat(b.replace("Z", "+00:00"))
        return (tb - ta).total_seconds() / 60.0
    except Exception:
        return None


def shadow_row(leg):
    sport = (leg.get("sport") or "").lower()
    if sport and sport not in CORE:
        return None
    ask, bid = leg.get("ask"), leg.get("bid")
    if ask is None:
        return None
    has_bid = bid is not None and bid > 0
    mid = (ask + bid) / 2.0 if has_bid else None
    width = (ask - bid) if has_bid else None
    tight = width is not None and width <= TIGHT_W

    out = {
        "schema": SCHEMA,
        "leg_id": leg.get("leg_id"),
        "sport": sport or None,
        "side": leg.get("side"),
        "is_prot": bool(leg.get("is_prot")),
        "ask": ask, "bid": bid, "mid": mid, "width": width, "tight": tight,
        # The probability of record is NOT changed by this sidecar.
        "p_record": mid if tight else None,
        "entry_band": band(ask),
        "opp_longshot_px": (round(1.0 - bid, 4) if has_bid else None),
        "taker_fee": round(taker_fee(ask), 5),
        "flags": [],
    }

    # --- recipe 1: entry band (telemetry only; band shifts were null) ---
    if ask < 0.30:
        out["flags"].append("ENTRY_BELOW_30C")
    if 0.50 <= ask < 0.70:
        out["flags"].append("ENTRY_50_70C")

    # --- recipe 2: probe-then-rest shadow fill ---
    fa, fb = leg.get("first_ask"), leg.get("first_bid")
    r = rest_price(fa, fb)
    out["first_ask"], out["first_bid"], out["rest_px"] = fa, fb, r
    amin = leg.get("min_ask_since_first")
    if r is not None and amin is not None:
        filled = amin <= r + 1e-9
        out["shadow_fill"] = filled
        out["rest_saving"] = round(fa - r, 4)
        out["maker_fee"] = round(maker_fee(r), 5)
        if filled:
            # Measured: filled 90c+ legs hit 1.84 pp less often (SE 0.76);
            # the latest mid already prices it. Telemetry, not a veto.
            out["flags"].append("ASK_FELL_TO_REST_PX")
    else:
        out["shadow_fill"] = None

    # --- recipe 3: sportsbook fair minus Kalshi ask ---
    bf = leg.get("book_fair")
    out["book_fair"] = bf
    if bf is not None:
        gap = bf - ask
        out["book_gap"] = round(gap, 4)
        age = None
        if leg.get("book_asof_utc") and leg.get("quote_asof_utc"):
            age = minutes_between(leg["book_asof_utc"], leg["quote_asof_utc"])
        out["book_age_min"] = age
        stale = age is None or age > BOOK_STALE_MIN or age < 0
        out["book_stale"] = stale
        if gap > BOOK_EDGE:
            out["flags"].append("BOOK_EDGE_GT3")
        if mid is not None and mid >= 0.90 and bf < 0.90:
            out["flags"].append("BOOK_DISAGREES_90")
        if age is not None and age < 0:
            out["flags"].append("BOOK_AFTER_QUOTE")   # look-ahead; never score
    # --- Dabble: model edge over the Dabble price ---
    dec, mp = leg.get("dabble_dec"), leg.get("model_p")
    if dec is not None and dec > 1.0:
        imp = 1.0 / dec
        out["dabble_implied"] = round(imp, 4)
        if mp is not None:
            out["dabble_model_edge"] = round(mp - imp, 4)
            out["p_rank_dabble"] = round(min(mp, imp), 4)
            if mp - imp > DABBLE_EDGE:
                out["flags"].append("DABBLE_MODEL_EDGE_GT3")
    return out


def stake_concentration(stakes, top_share=0.05):
    """Share of dollars in the largest `top_share` of tickets (88M: 51.5%)."""
    s = sorted((x for x in stakes if x and x > 0), reverse=True)
    if not s:
        return None
    k = max(1, math.ceil(len(s) * top_share))
    return sum(s[:k]) / sum(s)


def selftest():
    assert band(0.25) == "00-30" and band(0.62) == "50-70" and band(0.97) == "95+"
    assert rest_price(0.94, 0.92) == 0.93
    assert rest_price(0.94, 0.93) == 0.93          # 1c wide: join the bid
    assert abs(taker_fee(0.93) - 0.004557) < 1e-6
    row = shadow_row({"leg_id": "X:no", "sport": "nba", "side": "no",
                      "ask": 0.93, "bid": 0.91, "first_ask": 0.95,
                      "first_bid": 0.93, "min_ask_since_first": 0.93,
                      "book_fair": 0.88})
    assert row["shadow_fill"] is True
    assert "ASK_FELL_TO_REST_PX" in row["flags"]
    assert "BOOK_DISAGREES_90" in row["flags"]
    assert "BOOK_EDGE_GT3" not in row["flags"]
    assert abs(row["p_record"] - 0.92) < 1e-9
    assert shadow_row({"leg_id": "T", "sport": "tennis", "ask": 0.6, "bid": 0.58}) is None
    d = shadow_row({"leg_id": "D", "sport": "nhl", "ask": 0.5, "bid": 0.0,
                    "dabble_dec": 1.60, "model_p": 0.70})
    assert "DABBLE_MODEL_EDGE_GT3" in d["flags"] and d["p_rank_dabble"] == 0.625
    assert abs(stake_concentration([10, 1, 1, 1, 1, 1, 1, 1, 1, 1] * 2) - 10 / 38) < 1e-9
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs", help="JSONL of candidate legs (default stdin)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    src = open(a.legs) if a.legs else sys.stdin
    for line in src:
        line = line.strip()
        if not line:
            continue
        row = shadow_row(json.loads(line))
        if row is not None:
            sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
