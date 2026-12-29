#!/usr/bin/env python3
"""CLA-198 shadow sidecar sketch for the three Freebuff EXT items.

LOG-ONLY. Never executed in the CLA-198 session (Python is refused in that
runner). It places nothing, opens no database, and changes no ticket. Every
row it writes carries shadow_stake_usd = 0.0.

Three checks (report section 8):
  1. tail_side_gap   (EXT-001)  side-specific tail frequency vs the symmetric
                                normal formula, for NFL and MLB game totals.
  2. goalie_start_tag (EXT-002) P(opposing No.1 goalie starts), logged beside
                                NHL skater legs. Tag only, no probability change.
  3. price_band_tag  (EXT-003)  price band and quote role (taker or maker) per
                                leg, so maker fills can be scored once they exist.

Usage:
    python3 cla198_ext_shadow_proto.py --selftest
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, asdict
from typing import Iterable, Optional

# Live formula constants copied from research/live_snipe/prewarm_pool.py:863
# (read 2026-12-27 02:17 PST; re-check before use, other agents edit that file).
TOTAL_SD = {"nba": 18.0, "ncaab": 16.0, "nfl": 13.5, "ncaaf": 16.0, "nhl": 2.2, "mlb": 4.3}

# Sports where the walk-forward found a side gap (report 4.2). Others are no-ops.
SIDE_GAP_SPORTS = ("nfl", "mlb")
MIN_TRAIN_GAMES = 1000       # games behind a side-specific frequency
FLAG_GAP = 0.015             # flag when formula and frequency differ by 1.5 points


def phi(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def formula_tail_prob(sport: str, dist: float) -> float:
    """Symmetric normal claim that a tail leg `dist` from a 50% main line hits."""
    return phi(dist / TOTAL_SD[sport])


def side_freq(residuals: Iterable[float], dist: float, leg_class: str) -> tuple[float, int]:
    """Share of prior games in which the leg would have hit.

    residuals: final total minus closing total, games strictly before today.
    leg_class: "ceiling" = NO on over (close + dist); "floor" = YES on over (close - dist).
    """
    r = list(residuals)
    n = len(r)
    if n == 0:
        return float("nan"), 0
    if leg_class == "ceiling":
        hits = sum(1 for x in r if x < dist)
    elif leg_class == "floor":
        hits = sum(1 for x in r if x > -dist)
    else:
        raise ValueError(leg_class)
    return hits / n, n


@dataclass
class TailGapRow:
    sport: str
    leg_class: str
    dist: float
    formula_p: float
    side_freq_p: Optional[float]
    side_freq_n: int
    market_mid: Optional[float]
    gap_formula_minus_freq: Optional[float]
    flag_tail_side_gap: bool
    shadow_stake_usd: float = 0.0


def tail_side_gap(sport: str, leg_class: str, main_line: float, alt_line: float,
                  prior_residuals: Iterable[float], market_mid: Optional[float]) -> TailGapRow:
    dist = abs(alt_line - main_line)
    fp = formula_tail_prob(sport, dist)
    sp, n = (None, 0)
    if sport in SIDE_GAP_SPORTS:
        sp, n = side_freq(prior_residuals, dist, leg_class)
        if n < MIN_TRAIN_GAMES:
            sp = None
    gap = None if sp is None else fp - sp
    return TailGapRow(sport, leg_class, dist, round(fp, 4),
                      None if sp is None else round(sp, 4), n, market_mid,
                      None if gap is None else round(gap, 4),
                      bool(gap is not None and abs(gap) >= FLAG_GAP))


def goalie_start_tag(p_opp_no1_starts: Optional[float]) -> str:
    """Bucket used in report 5.2. A tag for the audit log, not a probability input."""
    if p_opp_no1_starts is None:
        return "unknown"
    if p_opp_no1_starts < 0.35:
        return "backup_likely"
    if p_opp_no1_starts < 0.70:
        return "uncertain"
    return "no1_likely"


def price_band_tag(mid: float) -> str:
    for hi, name in ((0.30, "lt30"), (0.50, "30_50"), (0.70, "50_70"), (0.90, "70_90")):
        if mid < hi:
            return name
    return "90_plus"


def shadow_row(ts_utc: str, slate_date: str, sport: str, ticker: str, side: str,
               ask: float, bid: float, quote_role: str = "taker",
               fill_price: Optional[float] = None, **extra) -> dict:
    mid = (ask + bid) / 2.0 if bid > 0 else ask
    row = {
        "ts_utc": ts_utc, "slate_date": slate_date, "sport": sport, "ticker": ticker,
        "side": side, "ask": ask, "bid": bid, "mid": round(mid, 4),
        "width": round(ask - bid, 4), "price_band": price_band_tag(mid),
        "quote_role": quote_role, "fill_price": fill_price,
        "result": None, "shadow_stake_usd": 0.0,
    }
    row.update(extra)
    return row


def _selftest() -> int:
    ok = True

    def check(name, got, want, tol=6e-4):
        nonlocal ok
        good = abs(got - want) <= tol
        ok = ok and good
        print(("PASS " if good else "FAIL ") + name, got, want)

    # Symmetric formula claims for NFL at the three distances in report 4.5.
    check("nfl 14.25", formula_tail_prob("nfl", 14.25), 0.8544)
    check("nfl 17.25", formula_tail_prob("nfl", 17.25), 0.8993)
    check("nfl 21.25", formula_tail_prob("nfl", 21.25), 0.9423)
    # Side frequency on a toy right-skewed residual set.
    toy = [-20, -10, -5, -1, 0, 2, 6, 12, 18, 25]
    c, n = side_freq(toy, 17.25, "ceiling")
    f, _ = side_freq(toy, 17.25, "floor")
    check("toy ceiling", c, 0.8)
    check("toy floor", f, 0.9)
    check("toy n", n, 10, tol=0)
    # Flag logic: fewer than MIN_TRAIN_GAMES means no frequency and no flag.
    row = tail_side_gap("nfl", "floor", 44.5, 27.5, toy, 0.92)
    ok = ok and row.side_freq_p is None and row.flag_tail_side_gap is False
    print("PASS small-sample guard" if row.side_freq_p is None else "FAIL small-sample guard")
    big = toy * 150
    row = tail_side_gap("nfl", "floor", 44.5, 27.25, big, 0.92)
    check("gap sign (formula below a 0.90 floor frequency)", row.gap_formula_minus_freq, 0.8993 - 0.9)
    row = tail_side_gap("nba", "floor", 220.5, 197.5, big, 0.90)
    ok = ok and row.side_freq_p is None
    print("PASS nba is a no-op" if row.side_freq_p is None else "FAIL nba is a no-op")
    ok = ok and goalie_start_tag(0.2) == "backup_likely" and goalie_start_tag(0.8) == "no1_likely"
    ok = ok and price_band_tag(0.64) == "50_70" and price_band_tag(0.93) == "90_plus"
    r = shadow_row("2026-12-27T10:00:00Z", "2026-12-27", "nfl", "KXNFLTOTAL-X-27", "yes", 0.93, 0.92,
                   ext001=asdict(row))
    ok = ok and r["shadow_stake_usd"] == 0.0 and r["price_band"] == "90_plus"
    print(json.dumps(r)[:200])
    print("SELFTEST", "OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    print(__doc__)
