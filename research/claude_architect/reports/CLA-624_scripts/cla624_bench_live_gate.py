#!/usr/bin/env python3
"""CLA-624 shadow gate: bench depth and continuity x live, sharp-market and injury news.

RESEARCH ONLY. NOT EXECUTED in the worker session (python3 was refused there).
Run `python3 cla624_bench_live_gate.py --selftest` before using it.

What it does
------------
It reads one JSON object per candidate leg (JSONL on stdin or from --legs) and writes one
shadow row per leg (schema cla624.benchlive.v1) to stdout. It never changes a probability,
never places or cancels anything, and never reads a database. Every flag is a log-only
annotation until Blaine approves a promotion (see the report, section 8).

Input fields per leg (missing fields give UNKNOWN flags, never an exception):
  leg_id, sport, game_id, team, player_id, stat ("pts"|"reb"|"ast"|"3pt"|...),
  side ("yes"|"no"), strike, ask, bid, prot (bool),
  quote_ts (unix s, last book quote used), decision_ts (unix s), tip_ts (unix s),
  team_bshc (as-of competitive bench share), team_ngc (competitive games in window),
  player_mm10 (as-of last-10 minutes mean), player_pn (games in window),
  teammate_outs: [{player_id, prior_min, status_ts}],
  own_status, own_status_ts,
  dk_spread_open, dk_spread_now (team view; negative = favourite),
  live: {period, margin} (optional; only for in-game monitoring)
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any, Dict, Iterable, List, Optional

SCHEMA = "cla624.benchlive.v1"

# Thresholds (fixed from earlier briefs; they are not re-fitted here)
DEEP_BSHC = 0.38          # CLA-160/250: as-of competitive bench share
MIN_TEAM_GAMES = 8        # competitive games needed before bshc is trusted
STAR_MM10_LO = 30.0       # CLA-250 star window
STAR_MM10_HI = 34.0       # the effect sits at 30-34 minutes (CLA-250, CLA-624 P1)
FLOOR_ASK = 0.90
QUOTE_AGE_REQUOTE_S = 2 * 3600   # CLA-607: a quote older than 2 h before tip runs -2 to -3.5 pts
TEAMMATE_MIN_FOR_NEWS = 20.0     # Outs counted only for players with prior minutes >= 20
DK_SPREAD_STEAM = 1.5            # points of spread move counted as steam (CLA-624 P3)
HALF_BLOWOUT = 15                # |margin| at half; stars lose about 2 minutes (P4a)
Q3_BLOWOUT = 20                  # |margin| after Q3; stars lose about 4.4 minutes (P4a)
WIDTH_MAX = 0.05


def _f(x: Any) -> Optional[float]:
    try:
        if x is None:
            return None
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def bench_state(leg: Dict[str, Any]) -> Dict[str, Any]:
    bshc = _f(leg.get("team_bshc"))
    ngc = _f(leg.get("team_ngc")) or 0.0
    mm10 = _f(leg.get("player_mm10"))
    pn = _f(leg.get("player_pn")) or 0.0
    known_team = bshc is not None and ngc >= MIN_TEAM_GAMES
    known_player = mm10 is not None and pn >= 5
    deep = bool(known_team and bshc >= DEEP_BSHC)
    star = bool(known_player and mm10 >= STAR_MM10_LO)
    star_band = bool(star and mm10 < STAR_MM10_HI)
    return {"bshc": bshc, "ngc": ngc, "mm10": mm10, "known_team": known_team,
            "known_player": known_player, "deep": deep, "star": star, "star_band": star_band}


def news_state(leg: Dict[str, Any]) -> Dict[str, Any]:
    q = _f(leg.get("quote_ts"))
    outs = [o for o in (leg.get("teammate_outs") or [])
            if (_f(o.get("prior_min")) or 0.0) >= TEAMMATE_MIN_FOR_NEWS
            and str(o.get("player_id")) != str(leg.get("player_id"))]
    late = [o for o in outs if q is not None and (_f(o.get("status_ts")) or 0.0) > q]
    own_ts = _f(leg.get("own_status_ts"))
    own_late = bool(q is not None and own_ts is not None and own_ts > q)
    return {"n_out": len(outs), "n_out_after_quote": len(late),
            "vac_min": round(sum(_f(o.get("prior_min")) or 0.0 for o in outs), 1),
            "own_status": leg.get("own_status"), "own_status_after_quote": own_late}


def quote_state(leg: Dict[str, Any]) -> Dict[str, Any]:
    q, d, tip = _f(leg.get("quote_ts")), _f(leg.get("decision_ts")), _f(leg.get("tip_ts"))
    ask, bid = _f(leg.get("ask")), _f(leg.get("bid"))
    age = (d - q) if (q is not None and d is not None) else None
    to_tip = (tip - q) if (q is not None and tip is not None) else None
    width = (ask - bid) if (ask is not None and bid is not None) else None
    o, n = _f(leg.get("dk_spread_open")), _f(leg.get("dk_spread_now"))
    move = (n - o) if (o is not None and n is not None) else None
    return {"quote_age_s": age, "quote_to_tip_s": to_tip, "width": width,
            "mid": ((ask + bid) / 2) if width is not None else None,
            "dk_spread_move": move,
            "dk_steam": (None if move is None else
                         ("fav_up" if move <= -DK_SPREAD_STEAM else
                          "fav_dn" if move >= DK_SPREAD_STEAM else "flat"))}


def live_state(leg: Dict[str, Any]) -> Dict[str, Any]:
    lv = leg.get("live") or {}
    per, mar = _f(lv.get("period")), _f(lv.get("margin"))
    if per is None or mar is None:
        return {"live": False, "blowout_flag": None}
    if per >= 3 and abs(mar) >= Q3_BLOWOUT:
        flag = "Q3_BLOWOUT"       # stars lose about 4.4 minutes, deep or not
    elif per >= 2 and abs(mar) >= HALF_BLOWOUT:
        flag = "HALF_BLOWOUT"     # stars lose about 2 minutes, deep or not
    else:
        flag = "NONE"
    return {"live": True, "period": per, "margin": mar, "blowout_flag": flag}


def evaluate(leg: Dict[str, Any]) -> Dict[str, Any]:
    b, n, q, lv = bench_state(leg), news_state(leg), quote_state(leg), live_state(leg)
    sport = str(leg.get("sport", "")).lower()
    stat = str(leg.get("stat", "")).lower()
    side = str(leg.get("side", "yes")).lower()
    ask = _f(leg.get("ask"))
    flags: List[str] = []
    actions: List[str] = []

    # G0/G1: generic live-layer gates (CLA-607, CLA-602, CLA-609); bench-independent.
    if q["quote_to_tip_s"] is not None and q["quote_to_tip_s"] > QUOTE_AGE_REQUOTE_S:
        flags.append("STALE_QUOTE_GT2H")
        actions.append("REQUOTE")
    if n["n_out_after_quote"] > 0 or n["own_status_after_quote"]:
        flags.append("NEWS_AFTER_QUOTE")
        actions.append("REQUOTE")
    if q["width"] is not None and q["width"] > WIDTH_MAX + 1e-9:
        flags.append("WIDE_QUOTE")

    if sport == "nba":
        if not b["known_team"]:
            flags.append("BENCH_UNKNOWN")
        if b["deep"]:
            flags.append("DEEP_BENCH_TEAM")
        is_floor = side == "yes" and stat in ("pts", "reb") and ask is not None and ask >= FLOOR_ASK
        if b["deep"] and b["star"] and is_floor:
            flags.append("DEEP_BENCH_STAR_FLOOR")          # CLA-250 flag A (shadow veto lead)
            if b["star_band"]:
                flags.append("DEEP_BENCH_STAR_BAND_30_34")
            if n["n_out"] > 0:
                flags.append("DEEP_BENCH_STAR_FLOOR_NEWS")  # CLA-624 w2 (shadow)
            if leg.get("prot"):
                flags.append("DEEP_BENCH_STAR_FLOOR_PROT")
            actions.append("SHADOW_LOG_ONLY")
    elif sport == "ncaab":
        flags.append("NCAAB_NOT_LIVE_ELIGIBLE")            # standing order: no NCAAB on live tickets
    if lv["live"] and lv["blowout_flag"] not in (None, "NONE"):
        flags.append("LIVE_" + lv["blowout_flag"])
        actions.append("MONITOR_ONLY")                      # cash-out stays locked OFF

    return {"schema": SCHEMA, "leg_id": leg.get("leg_id"), "sport": sport,
            "game_id": leg.get("game_id"), "team": leg.get("team"),
            "player_id": leg.get("player_id"), "stat": stat, "side": side,
            "strike": leg.get("strike"), "ask": ask, "prot": bool(leg.get("prot")),
            "bench": b, "news": n, "quote": q, "live": lv,
            "flags": sorted(set(flags)), "actions": sorted(set(actions)),
            "p_used": q["mid"],          # the leg probability stays the mid; never shifted
            "p_shift": 0.0}


def run(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [evaluate(r) for r in rows]


def _selftest() -> int:
    base = {"leg_id": "t1", "sport": "nba", "game_id": "g", "team": "BOS", "player_id": "p",
            "stat": "pts", "side": "yes", "strike": 15, "ask": 0.92, "bid": 0.90, "prot": True,
            "quote_ts": 1000, "decision_ts": 1100, "tip_ts": 1000 + 3600,
            "team_bshc": 0.40, "team_ngc": 10, "player_mm10": 31.0, "player_pn": 10,
            "teammate_outs": [], "dk_spread_open": -4.0, "dk_spread_now": -4.5}
    r = evaluate(base)
    assert "DEEP_BENCH_STAR_FLOOR" in r["flags"], r
    assert "DEEP_BENCH_STAR_BAND_30_34" in r["flags"], r
    assert "DEEP_BENCH_STAR_FLOOR_PROT" in r["flags"], r
    assert "STALE_QUOTE_GT2H" not in r["flags"], r
    assert r["p_shift"] == 0.0 and abs(r["p_used"] - 0.91) < 1e-9, r
    assert r["quote"]["dk_steam"] == "flat", r
    r2 = evaluate(dict(base, team_bshc=0.30))
    assert "DEEP_BENCH_STAR_FLOOR" not in r2["flags"], r2
    r3 = evaluate(dict(base, team_ngc=5))
    assert "BENCH_UNKNOWN" in r3["flags"] and "DEEP_BENCH_STAR_FLOOR" not in r3["flags"], r3
    r4 = evaluate(dict(base, tip_ts=1000 + 3 * 3600))
    assert "STALE_QUOTE_GT2H" in r4["flags"] and "REQUOTE" in r4["actions"], r4
    r5 = evaluate(dict(base, teammate_outs=[{"player_id": "q", "prior_min": 28, "status_ts": 1050}]))
    assert "NEWS_AFTER_QUOTE" in r5["flags"] and "DEEP_BENCH_STAR_FLOOR_NEWS" in r5["flags"], r5
    r6 = evaluate(dict(base, teammate_outs=[{"player_id": "q", "prior_min": 12, "status_ts": 1050}]))
    assert r6["news"]["n_out"] == 0, r6
    r7 = evaluate(dict(base, player_mm10=35.0))
    assert "DEEP_BENCH_STAR_FLOOR" in r7["flags"] and "DEEP_BENCH_STAR_BAND_30_34" not in r7["flags"], r7
    r8 = evaluate(dict(base, ask=0.88))
    assert "DEEP_BENCH_STAR_FLOOR" not in r8["flags"], r8
    r9 = evaluate(dict(base, live={"period": 3, "margin": -22}))
    assert "LIVE_Q3_BLOWOUT" in r9["flags"] and "MONITOR_ONLY" in r9["actions"], r9
    r10 = evaluate(dict(base, sport="ncaab"))
    assert "NCAAB_NOT_LIVE_ELIGIBLE" in r10["flags"], r10
    r11 = evaluate({"sport": "nba"})
    assert "BENCH_UNKNOWN" in r11["flags"] and r11["p_used"] is None, r11
    r12 = evaluate(dict(base, dk_spread_now=-6.0))
    assert r12["quote"]["dk_steam"] == "fav_up", r12
    print(json.dumps({"selftest": "pass", "cases": 12}))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--legs", help="JSONL of candidate legs (default stdin)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()
    fh = open(a.legs) if a.legs else sys.stdin
    with fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            sys.stdout.write(json.dumps(evaluate(row), sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
