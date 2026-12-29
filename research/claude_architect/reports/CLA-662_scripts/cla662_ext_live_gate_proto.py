#!/usr/bin/env python3
"""CLA-662 shadow prototype: EXT-001/002/003 x live sharp-book / injury / in-game gate.

RESEARCH ONLY. Never executed in the CLA-662 run (python3 is refused in the
parallel runner); the same logic was replayed with inline jq (README.md, Q1-Q7).
Reads a JSON list of legs (e645 row shape or placer pool shape) and writes one
shadow row per leg in schema `cla662.ext_live_gate.v1`. No network, no SQLite,
no orders, no RFQs. It never changes p_leg away from the current Kalshi mid.

Usage (shadow only):
  python3 cla662_ext_live_gate_proto.py --legs legs.json --ladder ladder.json --out shadow.jsonl
"""
import argparse
import json
import math
import time
from statistics import NormalDist

N = NormalDist()
SCHEMA = "cla662.ext_live_gate.v1"
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# Thresholds (section 5 of the report). All are frozen; changing one is a new
# version in the multiple-testing ledger.
MAX_WIDTH = 0.05            # tight book at placement
MIN_BID = 0.30              # one-sided-book trap (CLA-637)
FLOOR_MID = 0.85            # research floor; Blaine's floor overrides upward
PROT_YES_MIN_MID = 0.96     # *PROT YES floors need 96c+ (CLA-276/296)
DOWN_MOVE_HOLD = -0.03      # mid fell 3c+ since screen with frozen model -> HOLD (shadow)
LADDER_STALE = 0.01         # |ladder lag| >= 1c -> display flag only
QUOTE_MAX_AGE_S = 120       # Kalshi quote must be re-read within 2 min of submit
BOOK_MAX_AGE_S = 300        # Odds API event odds: book last_update within 5 min
BOOK_STEAM_PTS = 0.03       # unabsorbed book move (devig prob) vs Kalshi mid -> HOLD
NEWS_HOLD_S = 900           # injury/goalie news < 15 min old on the leg's game -> HOLD + re-quote


def _f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def clip(p, lo=0.001, hi=0.999):
    return min(hi, max(lo, p))


def ladder_lag(leg, anchor):
    """EXT-001 live check. Location-shift the leg's screen YES-probability by the
    anchor rung's probit move and compare with the leg's current mid.
    leg/anchor need py0, py1 (YES probability at screen and now) and side."""
    if anchor is None:
        return None
    dz = N.inv_cdf(clip(anchor["py1"])) - N.inv_cdf(clip(anchor["py0"]))
    py_pred = N.cdf(N.inv_cdf(clip(leg["py0"])) + dz)
    side_pred = py_pred if leg["side"] == "yes" else 1.0 - py_pred
    return side_pred - leg["m1"]


def gate(leg, now_ts, anchor=None, book=None, news=None):
    """Return the shadow row. book = {p_devig_0, p_devig_1, last_update_ts} for
    the same side; news = {ts, kind} latest injury/goalie item on the game."""
    sport = str(leg.get("sport") or leg.get("s") or "").lower()
    side = str(leg.get("side") or "yes").lower()
    a0, b0, a1, b1 = (_f(leg.get(k)) for k in ("a0", "b0", "a1", "b1"))
    m0 = (a0 + b0) / 2 if a0 is not None and b0 is not None else None
    m1 = (a1 + b1) / 2 if a1 is not None and b1 is not None else None
    reasons, flags = [], []
    action = "KEEP"

    if sport not in CORE6:
        return {"schema": SCHEMA, "leg": leg.get("ticker") or leg.get("l"), "action": "DROP", "reasons": ["non_core_sport"]}
    if sport == "ncaab":
        reasons.append("ncaab_excluded_live")          # standing order
        action = "DROP"
    if m1 is None or (a1 - b1) > MAX_WIDTH + 1e-9 or b1 < MIN_BID:
        reasons.append("book_not_clean_at_place")
        action = "DROP"
    quote_age = now_ts - _f(leg.get("t1"), now_ts)
    if quote_age > QUOTE_MAX_AGE_S:
        reasons.append("requote_required")
        action = "REQUOTE" if action == "KEEP" else action
    if leg.get("is_live") or leg.get("phase") == "live" or (_f(leg.get("tip")) and now_ts >= _f(leg.get("tip"))):
        reasons.append("in_play_leg")                  # CLA-641/644: live legs ~85% whatever the ask
        action = "DROP"
    ticker = str(leg.get("ticker") or leg.get("l") or "")
    is_prop = any(k in ticker for k in ("PTS", "REB", "AST", "3PT", "SOG", "RUSH", "REC", "PASS", "HIT", "KS"))
    if is_prop and side == "yes":
        if "PROT" not in ticker:
            reasons.append("yes_prop_not_prot")
            action = "DROP"
        elif m1 is not None and m1 < PROT_YES_MIN_MID:
            reasons.append("prot_yes_below_96")
            action = "DROP"
    if m1 is not None and m1 < FLOOR_MID:
        reasons.append("below_floor_on_mid")
        action = "DROP"

    drift = (m1 - m0) if (m0 is not None and m1 is not None) else None
    model_move = None
    if leg.get("mp0") is not None and leg.get("mp1") is not None:
        model_move = _f(leg["mp1"]) - _f(leg["mp0"])
    if drift is not None and drift <= DOWN_MOVE_HOLD and (model_move is None or abs(model_move) < 0.01):
        flags.append("S662-1_unexplained_down_move")   # shadow lead, not a live rule
    lag = None
    if anchor is not None and m0 is not None:
        py0 = m0 if side == "yes" else 1 - m0
        lag = ladder_lag({"py0": py0, "m1": m1, "side": side}, anchor)
        if lag is not None and abs(lag) >= LADDER_STALE:
            flags.append("ladder_stale_display_only")   # Q2: WF offset loses to mid
    book_gap = None
    if book:
        bage = now_ts - _f(book.get("last_update_ts"), 0)
        if bage > BOOK_MAX_AGE_S:
            flags.append("book_stale_not_evaluated")     # NOT_EVALUATED, never PASS (CLA-650)
        else:
            bmove = _f(book["p_devig_1"]) - _f(book["p_devig_0"])
            book_gap = bmove - (drift or 0.0)
            if book_gap <= -BOOK_STEAM_PTS:
                reasons.append("unabsorbed_book_steam_against")   # CLA-640 block
                action = "HOLD" if action in ("KEEP", "REQUOTE") else action
    if news and now_ts - _f(news.get("ts"), 0) < NEWS_HOLD_S:
        reasons.append("fresh_news_on_game_requote")
        action = "REQUOTE" if action in ("KEEP",) else action

    return {
        "schema": SCHEMA, "leg": ticker, "sport": sport, "side": side,
        "ts_eval": now_ts, "quote_age_s": quote_age,
        "mid_screen": m0, "mid_place": m1, "ask_place": a1, "width_place": None if m1 is None else round(a1 - b1, 4),
        "drift": drift, "model_move": model_move, "ladder_lag": lag, "book_gap": book_gap,
        "p_leg": m1, "action": action, "reasons": reasons, "shadow_flags": flags,
        "y": leg.get("y"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs", required=True)
    ap.add_argument("--ladder", help="optional {group_key: anchor{py0,py1}} json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--now", type=float, default=None)
    a = ap.parse_args()
    legs = json.load(open(a.legs))
    legs = legs.get("legs", legs) if isinstance(legs, dict) else legs
    anchors = json.load(open(a.ladder)) if a.ladder else {}
    now = a.now or time.time()
    with open(a.out, "w") as fh:
        for leg in legs:
            t = str(leg.get("ticker") or leg.get("l") or "").split(":")[0]
            grp = "-".join(t.split("-")[:-1])
            fh.write(json.dumps(gate(leg, now, anchors.get(grp))) + "\n")


if __name__ == "__main__":
    main()
