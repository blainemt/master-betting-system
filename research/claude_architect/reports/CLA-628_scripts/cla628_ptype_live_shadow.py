"""CLA-628 prototype: possession-type x live / sharp-market shadow tagger.

RESEARCH ONLY. NOT EXECUTED in the worker session (python3 was refused);
the executed reference is the inline jq stage in README.md (shadow stage S1),
whose output on the Dec 25 slate is shadow_cla628_example_2026-12-25.jsonl.
Run `python3 cla628_ptype_live_shadow.py --selftest` before trusting it.

It never changes a leg probability (action is always "none", delta_p 0).
It writes tags, gates and the halftime tail-total reference price only.
No database, no network, no order path.
"""
from __future__ import annotations

import json
import math
import sys
from typing import Any, Dict, Iterable, List, Optional

SCHEMA = "cla628.ptype_live.v1"

# Flag cuts on CLA-254 centred as-of features (x.*), unchanged from CLA-254/349.
TR_DEP_HI = 0.05        # x.trp: player transition-points share minus league
TR_TIER = 0.021         # x.tr: team transition share minus league (+/-)
OPP_TR = 0.014          # x.trd: opponent transition allowed minus league (+/-)
LATE_CLOCK_HI = 0.045   # x.hl
LATE_SCORER = 0.055     # x.lcp

# Generic quote gates (not possession-specific; cross-checked with CLA-607).
MAX_WIDTH = 0.05
MAX_QUOTE_AGE_MIN = 120

# Halftime tail-total base model, pooled fit (report section 5.1):
# H2 - close/2 = b0 + b1*(H1 - close/2) + b2*(H1 poss - mean_poss); N(0, s).
# The H1 transition-share term is deliberately absent: it was null in both sports.
HALF_MODEL = {
    "nba": {"b": (0.560, -0.074, 0.244), "mean_poss": 99.47, "s": 13.47},
    "ncaab": {"b": (5.064, 0.063, 0.082), "mean_poss": 67.53, "s": 12.49},
}


def _phi(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def flags(x: Dict[str, float]) -> List[str]:
    out: List[str] = []
    if x.get("trp", 0.0) >= TR_DEP_HI:
        out.append("TR_DEP_HI")
    tr = x.get("tr", 0.0)
    if tr >= TR_TIER:
        out.append("TR_TIER_HI")
    elif tr <= -TR_TIER:
        out.append("TR_TIER_LO")
    trd = x.get("trd", 0.0)
    if trd >= OPP_TR:
        out.append("OPP_TR_ALLOW_HI")
    elif trd <= -OPP_TR:
        out.append("OPP_TR_DENY")
    if x.get("hl", 0.0) >= LATE_CLOCK_HI:
        out.append("LATE_CLOCK_HI")
    if x.get("lcp", 0.0) >= LATE_SCORER:
        out.append("LATE_SCORER")
    return out


def _r(v: Optional[float], nd: int) -> Optional[float]:
    return None if v is None else round(v, nd)


def shadow_row(leg: Dict[str, Any]) -> Dict[str, Any]:
    """Mirror of jq stage S1. `leg` uses the j628.jsonl field names."""
    x = leg["x"]
    ml, al, wl, me = leg["ml"], leg["al"], leg["wl"], leg.get("me")
    late = leg["nout"] - leg["tm_pre_q"]
    return {
        "schema": SCHEMA,
        "sport": "nba",
        "slate": leg["sd"],
        "game_id": leg["g"],
        "ticker": leg["tk"],
        "side": leg["side"],
        "market": leg["mk"],
        "player": leg["nm"],
        "player_id": leg["id"],
        "threshold": leg["k"],
        "ptype": {
            "trp": _r(x["trp"], 3), "tr": _r(x["tr"], 3), "trd": _r(x["trd"], 3),
            "hl": _r(x["hl"], 3), "lcp": _r(x["lcp"], 3), "flags": flags(x),
        },
        "quote": {
            "mid_last": ml, "ask_last": al, "width": _r(wl, 2), "age_min": leg["tl"],
            "mid_6h": me, "move_c": None if me is None else round((ml - me) * 100),
        },
        "news": {
            "tm_out": leg["nout"], "tm_out_after_last_quote": late,
            "vacated_ppg": _r(leg["vpts"], 1), "opp_out": leg["nopp"],
        },
        "gates": {
            "g0_width": "pass" if wl <= MAX_WIDTH else "fail",
            "g1_quote_age": "pass" if leg["tl"] <= MAX_QUOTE_AGE_MIN else "requote",
            "g2_news_after_quote": "requote" if late > 0 else "pass",
        },
        "leads": {
            "l1_no_trdep_85": leg["side"] == "no" and leg["mk"] == "player_points"
            and x["trp"] >= TR_DEP_HI and al >= 0.85,
            "l2_yes_opp_allow": leg["side"] == "yes" and leg["mk"] == "player_points"
            and x["trd"] >= OPP_TR,
        },
        "action": "none",
        "p_leg": ml,
        "delta_p": 0,
    }


def halftime_no_over(sport: str, close_total: float, line: float,
                     h1_points: float, h1_poss: float) -> float:
    """P(final total < line) at halftime. Reference price for live NO Over
    tail boosters; no possession-type term (null, report section 5)."""
    m = HALF_MODEL[sport]
    b0, b1, b2 = m["b"]
    mu_h2 = close_total / 2 + b0 + b1 * (h1_points - close_total / 2) + b2 * (h1_poss - m["mean_poss"])
    return _phi((line - h1_points - mu_h2) / m["s"])


def run(lines: Iterable[str]) -> Iterable[Dict[str, Any]]:
    for ln in lines:
        ln = ln.strip()
        if ln:
            yield shadow_row(json.loads(ln))


def _selftest() -> None:
    leg = {"tk": "T", "sd": "2026-12-25", "g": "1", "id": "9", "nm": "P", "mk": "player_points",
           "side": "no", "k": 20, "ml": 0.9, "al": 0.91, "wl": 0.02, "tl": 150, "me": 0.88,
           "nout": 2, "tm_pre_q": 1, "vpts": 18.04, "nopp": 0,
           "x": {"trp": 0.06, "tr": -0.03, "trd": 0.02, "hl": 0.0, "lcp": 0.0}}
    r = shadow_row(leg)
    assert r["ptype"]["flags"] == ["TR_DEP_HI", "TR_TIER_LO", "OPP_TR_ALLOW_HI"], r["ptype"]
    assert r["gates"] == {"g0_width": "pass", "g1_quote_age": "requote", "g2_news_after_quote": "requote"}
    assert r["leads"]["l1_no_trdep_85"] is True and r["leads"]["l2_yes_opp_allow"] is False
    assert r["quote"]["move_c"] == 2 and r["delta_p"] == 0 and r["action"] == "none"
    p = halftime_no_over("nba", 230.0, 250.0, 115.0, 99.47)
    assert 0.85 < p < 0.95, p
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        for row in run(sys.stdin):
            print(json.dumps(row, separators=(",", ":")))
