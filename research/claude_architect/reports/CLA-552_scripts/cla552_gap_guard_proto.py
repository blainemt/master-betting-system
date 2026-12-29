#!/usr/bin/env python3
"""CLA-552 gap guard: shadow-only prototype (NOT EXECUTED in the CLA-552 session;
the parallel runner refuses python3). Research/spec only.

Purpose
-------
Cross-sport form of the "gap context" fix (NCAAB min(cal_p, ask)). For every
candidate leg it records how far the model sits above or below the price anchor,
tags the disagreement, and writes p_use = price anchor. It never changes a live
probability, never places or sizes anything, and reads only JSON/JSONL the caller
passes in. No SQLite, no network, no credentials.

Schema: cla552.gap_guard.v1 (one JSON object per leg; see report section 8).

First check after review: `python3 cla552_gap_guard_proto.py --selftest`
must print `selftest ok`.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Iterable

SCHEMA = "cla552.gap_guard.v1"

# Frozen before any forward scoring (report section 8.2). Do not tune on Dec 27+ results.
TIGHT_WIDTH_C = 7          # quotes 1-7c wide: mid is the anchor (CLA-545, CLA-208)
WIDE_FRACTION = 0.37       # 8c+: truth sits ~0.33-0.40 of the width below the ask (CLA-208, post hoc)
GAP_BUCKETS = (0.0, 0.03, 0.08)  # model - anchor: <=0, 0-3 pp, 3-8 pp, 8+ pp
DISAGREE_PP = 0.03         # audit flag threshold
# Sport tiers from CLA-552 data availability (A = leg-level test with prices,
# B = aggregate/research only, C = no model-vs-price data on disk).
SPORT_TIER = {"nba": "A", "ncaab": "A", "nhl": "A", "mlb": "B", "nfl": "C", "ncaaf": "C"}
CORE6 = set(SPORT_TIER)


def price_anchor(bid: float | None, ask: float | None) -> tuple[float | None, str]:
    """Return (anchor, rule). Prices in dollars per contract (0-1)."""
    if ask is None or not (0.0 < ask < 1.0):
        return None, "no_ask"
    if bid is None or bid <= 0.0 or bid >= ask:
        return None, "empty_or_crossed_book"
    width_c = round((ask - bid) * 100)
    if width_c <= TIGHT_WIDTH_C:
        return (bid + ask) / 2.0, "mid"
    return ask - WIDE_FRACTION * (ask - bid), "ask_minus_037w"


def gap_bucket(gap: float) -> str:
    lo, mid, hi = GAP_BUCKETS
    if gap <= lo:
        return "g0_le0"
    if gap <= mid:
        return "g1_0to3"
    if gap <= hi:
        return "g2_3to8"
    return "g3_8plus"


def shadow_row(leg: dict) -> dict | None:
    """leg keys: sport, ticker, side, leg_class, prot, bid, ask, model_p, model_src,
    slate_date, ts_pt. Returns a cla552.gap_guard.v1 row or None if out of scope."""
    sport = str(leg.get("sport", "")).lower()
    if sport not in CORE6:
        return None  # strictly the 6 core sports
    anchor, rule = price_anchor(leg.get("bid"), leg.get("ask"))
    model_p = leg.get("model_p")
    gap = None if (anchor is None or model_p is None) else model_p - anchor
    row = {
        "schema": SCHEMA,
        "ts_pt": leg.get("ts_pt"),
        "slate_date": leg.get("slate_date"),
        "sport": sport,
        "sport_tier": SPORT_TIER[sport],
        "ticker": leg.get("ticker"),
        "side": leg.get("side", "yes"),
        "leg_class": leg.get("leg_class"),
        "prot": bool(leg.get("prot", False)),
        "bid": leg.get("bid"),
        "ask": leg.get("ask"),
        "width_c": None if leg.get("bid") is None or leg.get("ask") is None
        else round((leg["ask"] - leg["bid"]) * 100),
        "anchor_rule": rule,
        "p_anchor": None if anchor is None else round(anchor, 4),
        "model_p": model_p,
        "model_src": leg.get("model_src"),
        "gap_pp": None if gap is None else round(gap * 100, 2),
        "gap_bucket": None if gap is None else gap_bucket(gap),
        "flag_model_above_price": bool(gap is not None and gap > DISAGREE_PP),
        "flag_model_below_price": bool(gap is not None and gap < -DISAGREE_PP),
        # p_use is what a parlay-math or floor-qualification step WOULD use. Shadow only.
        "p_use": None if anchor is None else round(anchor, 4),
        "p_use_rule": "price_anchor",
        # The model is never allowed to lift a leg above the anchor, in any sport.
        "would_lift_blocked": bool(gap is not None and gap > 0),
        "live_effect": "none",
    }
    # *PROT YES floor rule from CLA-276/296 (96c+); recorded for the audit, not enforced here.
    if row["prot"] and row["side"] == "yes" and leg.get("ask") is not None:
        row["prot_yes_96c_ok"] = leg["ask"] >= 0.96
    return row


def slate_monitor(rows: Iterable[dict]) -> dict:
    """Per-sport disagreement mass: share of priced legs with gap > 3 pp.
    Alert levels from report section 8.4."""
    out: dict[str, dict] = {}
    for r in rows:
        if r is None or r.get("gap_pp") is None:
            continue
        s = out.setdefault(r["sport"], {"n": 0, "above3": 0, "below3": 0})
        s["n"] += 1
        s["above3"] += int(r["flag_model_above_price"])
        s["below3"] += int(r["flag_model_below_price"])
    for sport, s in out.items():
        s["mass_above3"] = round(s["above3"] / s["n"], 4) if s["n"] else None
        ref = {"nba": 0.01, "nhl": 0.08, "ncaab": 0.30}.get(sport)
        s["alert"] = bool(ref is not None and s["mass_above3"] is not None
                          and s["n"] >= 200 and s["mass_above3"] > max(0.05, 2 * ref))
    return out


def brier(p: float, y: int) -> float:
    return (p - y) ** 2


def _selftest() -> None:
    a, rule = price_anchor(0.93, 0.95)
    assert rule == "mid" and abs(a - 0.94) < 1e-9
    a, rule = price_anchor(0.85, 0.95)
    assert rule == "ask_minus_037w" and abs(a - (0.95 - 0.037)) < 1e-9
    assert price_anchor(None, 0.95)[1] == "empty_or_crossed_book"
    assert price_anchor(0.5, 1.0)[1] == "no_ask"
    assert gap_bucket(-0.01) == "g0_le0" and gap_bucket(0.02) == "g1_0to3"
    assert gap_bucket(0.05) == "g2_3to8" and gap_bucket(0.12) == "g3_8plus"
    r = shadow_row({"sport": "NCAAB", "ticker": "T", "side": "no", "bid": 0.89, "ask": 0.91,
                    "model_p": 0.99, "leg_class": "spread"})
    assert r["gap_bucket"] == "g3_8plus" and r["flag_model_above_price"] and r["p_use"] == 0.9
    assert shadow_row({"sport": "soccer", "bid": 0.5, "ask": 0.6}) is None
    r2 = shadow_row({"sport": "nba", "prot": True, "side": "yes", "bid": 0.94, "ask": 0.95,
                     "model_p": 0.93})
    assert r2["prot_yes_96c_ok"] is False and r2["flag_model_above_price"] is False
    m = slate_monitor([r] * 250)
    assert m["ncaab"]["alert"] is True
    assert math.isclose(brier(0.9, 1), 0.01)
    print("selftest ok")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs", help="JSONL of candidate legs (read-only)")
    ap.add_argument("--out", help="shadow JSONL to write (research folder only)")
    args = ap.parse_args(argv)
    if args.selftest:
        _selftest()
        return 0
    if not args.legs or not args.out:
        ap.error("--legs and --out are required unless --selftest")
    if "/research/" not in args.out:
        ap.error("--out must be under a research/ folder (shadow output only)")
    rows = []
    with open(args.legs, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                row = shadow_row(json.loads(line))
                if row is not None:
                    rows.append(row)
    with open(args.out, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    print(json.dumps({"rows": len(rows), "monitor": slate_monitor(rows)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
