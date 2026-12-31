"""CLA-955 shadow prototype. NOT EXECUTED in the research runner (Python is refused there).

Research only: reads a pool JSON passed by path, prints shadow rows. It places no orders,
opens no database, imports nothing from production and writes nothing.

T955_v1: side-specific tail probability for NFL game totals. Constants are the expanding
fit on NFL seasons 1999-2025 (7,276 games), frozen for the rest of the 2026 season.

Desk-check values (from the jq run, t955_nfl_total_tail_table.json):
    nfl_total_tail("no", 61.5, 41.5)  -> p_sym 0.9317, p_shift 0.9248, p_skew 0.9122
    nfl_total_tail("yes", 21.5, 41.5) -> p_sym 0.9317, p_shift 0.9386, p_skew 0.9493
"""
from __future__ import annotations

import json
import math
import sys
from typing import Any, Dict, Iterable, List, Optional

SD_SYM = 13.435      # RMS of (final total - closing total) about the line
MEAN_SHIFT = 0.701   # mean of (final total - closing total)
SD_SHIFT = 13.417    # SD about that mean
SD_HI = 14.766       # RMS of the residual over games that went over
SD_LO = 12.211       # RMS of the residual over games that went under
PROD_SD = 13.5       # SD production uses today (recovered from pool sharp prices)
FLAG_NO_OVER_MIN_GAP = 0.005
FLAG_YES_OVER_MIN_GAP = 0.010


def phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def nfl_total_tail(side: str, line: float, consensus_total: float,
                   z_under: float = 0.0, keep_juice: bool = False) -> Optional[Dict[str, float]]:
    """side 'no' = NO Over `line`; side 'yes' = YES Over `line`. Returns None when the
    leg is not a tail on its own side (line on the wrong side of the consensus)."""
    side = side.lower()
    if side == "no":
        k = line - consensus_total
        if keep_juice:
            k += PROD_SD * z_under
    elif side == "yes":
        k = consensus_total - line
        if keep_juice:
            k -= PROD_SD * z_under
    else:
        return None
    if k <= 0:
        return None
    if side == "no":
        p_shift = phi((k - MEAN_SHIFT) / SD_SHIFT)
        p_skew = phi(k / SD_HI)
    else:
        p_shift = phi((k + MEAN_SHIFT) / SD_SHIFT)
        p_skew = phi(k / SD_LO)
    return {"k": k, "p_sym": phi(k / SD_SYM), "p_shift": p_shift, "p_skew": p_skew}


def shadow_row(leg: Dict[str, Any], ts: str) -> Optional[Dict[str, Any]]:
    """leg needs: ticker, side, line, consensus_total, sharp_p, bid, ask (dollars)."""
    t = nfl_total_tail(str(leg.get("side", "")), float(leg["line"]), float(leg["consensus_total"]),
                       float(leg.get("z_under") or 0.0))
    if t is None:
        return None
    bid, ask = leg.get("bid"), leg.get("ask")
    mid = (bid + ask) / 2.0 if bid is not None and ask is not None and bid > 0 else None
    sharp = leg.get("sharp_p")
    named = t["p_shift"] if str(leg["side"]).lower() == "no" else t["p_skew"]
    p_use = named if mid is None else min(named, mid)
    flags: List[str] = []
    if sharp is not None:
        if str(leg["side"]).lower() == "no" and sharp - t["p_shift"] >= FLAG_NO_OVER_MIN_GAP:
            flags.append("SYM_TAIL_OVERSTATED")
        if str(leg["side"]).lower() == "yes" and t["p_skew"] - sharp >= FLAG_YES_OVER_MIN_GAP:
            flags.append("SYM_TAIL_UNDERSTATED")
    return {"ts": ts, "rule": "T955_v1", "ticker": leg.get("ticker"), "side": leg.get("side"),
            "line": leg["line"], "consensus_total": leg["consensus_total"], "k": round(t["k"], 2),
            "books": leg.get("books"), "sharp_p": sharp, "bid": bid, "ask": ask, "mid": mid,
            "p_sym": round(t["p_sym"], 4), "p_shift": round(t["p_shift"], 4),
            "p_skew": round(t["p_skew"], 4), "p_use": round(p_use, 4), "flags": flags,
            "protected_picks": True, "outcome": None, "shadow_stake_usd": 0.0}


def ew_projection(history: Iterable[Dict[str, float]], stat: str) -> Optional[float]:
    """Gap 1 model-input shadow. `history` is the player's earlier games this season,
    most recent first, each with 'min' and the stat. Half-lives frozen on 2025-26."""
    rate_h = {"pts": 20.0, "reb": 40.0, "ast": 20.0}[stat]
    min_h = {"pts": 3.0, "reb": 3.0, "ast": 2.0}[stat]
    games = [g for g in history if g.get("min", 0) > 0]
    if len(games) < 5:
        return None
    w_stat = w_min_r = w_min_m = w_m = 0.0
    for age, g in enumerate(games):
        wr, wm = 0.5 ** (age / rate_h), 0.5 ** (age / min_h)
        w_stat += wr * g[stat]
        w_min_r += wr * g["min"]
        w_min_m += wm * g["min"]
        w_m += wm
    return (w_stat / w_min_r) * (w_min_m / w_m)


def main(argv: List[str]) -> int:
    if len(argv) != 3:
        print("usage: cla955_t955_shadow.py <pool_legs.json> <iso_timestamp>")
        return 2
    with open(argv[1], "r", encoding="utf-8") as fh:
        legs = json.load(fh)
    legs = legs.get("legs", legs) if isinstance(legs, dict) else legs
    for leg in legs:
        if leg.get("sport") != "NFL" or leg.get("kind") != "game_total":
            continue
        row = shadow_row(leg, argv[2])
        if row is not None:
            print(json.dumps(row, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
