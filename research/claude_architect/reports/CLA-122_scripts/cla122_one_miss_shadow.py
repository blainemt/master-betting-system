#!/usr/bin/env python3
"""CLA-122 prototype: miss-allowance survival, fair multiples and a shadow row for a Kalshi combo.

NOT EXECUTED in the research runner (Python is refused there). Standard library only.
No network, no database, no order or RFQ calls. Input and output are plain JSON.

Usage:
    python3 cla122_one_miss_shadow.py --selftest
    python3 cla122_one_miss_shadow.py ticket.json offsets.json > shadow_row.json

ticket.json:  {"ticket_tag": str, "collection_placed": str,
               "legs": [{"ticker", "side", "ask", "bid", "cal_p", "game", "player", "sport", "prot"}],
               "quotes": {"standard_multiple": float|null, "one_miss_multiple": float|null,
                          "two_miss_multiple": float|null}}
offsets.json: {"asof": "YYYY-MM-DD", "n_legs": int, "off": {"yes": [5 floats], "no": [5 floats]}}
              off[side][band] = sum(y - ask) / (n + 200) over unique settled legs of EARLIER slates only.
"""
from __future__ import annotations

import json
import math
import sys
from typing import Any, Dict, List, Optional, Sequence

SIZE_MIN = 3          # Dec 9 2026 record for KXMVECROSSCATEGORY-1MISS-R; re-read before use
SIZE_MAX = 8
MAX_SPREAD = 0.03     # rule L2
CAL_P_GAP = 0.03      # rule L3
MAX_LEGS_PER_GAME = 2  # rule L6


def band(ask: float) -> int:
    if ask < 0.85:
        return 0
    if ask < 0.90:
        return 1
    if ask < 0.93:
        return 2
    if ask < 0.96:
        return 3
    return 4


def clip(x: float, lo: float = 0.50, hi: float = 0.995) -> float:
    return max(lo, min(hi, x))


def miss_pmf(p: Sequence[float], kmax: int = 2) -> List[float]:
    """P(exactly j misses) for j = 0..kmax, independent legs (truncated Poisson-binomial)."""
    pmf = [1.0] + [0.0] * kmax
    for pi in p:
        qi = 1.0 - pi
        for j in range(kmax, 0, -1):
            pmf[j] = pmf[j] * pi + pmf[j - 1] * qi
        pmf[0] *= pi
    return pmf


def survive(p: Sequence[float], k: int) -> float:
    """P(at most k misses)."""
    return sum(miss_pmf(p, k)[: k + 1])


def pair_adjusted_w1(p: Sequence[float], i: int, j: int, lift: float) -> float:
    """One-miss survival when legs i and j miss together `lift` times as often as independence."""
    rest = [x for n, x in enumerate(p) if n not in (i, j)]
    pmf = miss_pmf(rest, 1)
    r0, r1x = pmf[0], pmf[1]
    qi, qj = 1.0 - p[i], 1.0 - p[j]
    return survive(p, 1) + (lift - 1.0) * qi * qj * (r1x - r0)


def summarise(p_hat: Sequence[float], asks: Sequence[float]) -> Dict[str, Any]:
    r = [(1.0 - x) / x for x in p_hat]
    s = sum(r)
    ra = [(1.0 - x) / x for x in asks]
    s_ask = sum(ra)
    p0_hat, p0_ask = math.prod(p_hat), math.prod(asks)
    w1_hat, w1_ask = survive(p_hat, 1), survive(asks, 1)
    w2_hat, w2_ask = survive(p_hat, 2), survive(asks, 2)
    s_rest = s - max(r) if r else 0.0
    return {
        "n_legs": len(p_hat),
        "P0_hat": p0_hat, "P0_ask": p0_ask, "ev_std": p0_hat / p0_ask,
        "S_hat": s, "S_ask": s_ask,
        "W1_hat": w1_hat, "W1_ask": w1_ask, "ev_1": w1_hat / w1_ask,
        "W2_hat": w2_hat, "W2_ask": w2_ask, "ev_2": w2_hat / w2_ask,
        "fair_ratio_1": 1.0 / (1.0 + s), "fair_ratio_2": p0_hat / w2_hat,
        "fair_multiple_std": 1.0 / p0_hat, "fair_multiple_1": 1.0 / w1_hat, "fair_multiple_2": 1.0 / w2_hat,
        "iv_1": p0_hat * s, "iv_share": s / (1.0 + s),
        "s_regime": "spread" if s_rest < 1.0 else "clump",
    }


def leg_flags(leg: Dict[str, Any]) -> List[str]:
    flags = []
    bid = leg.get("bid")
    if bid is not None and (leg["ask"] - bid) > MAX_SPREAD:
        flags.append("wide_spread")
    cp = leg.get("cal_p")
    if cp is not None and cp < leg["ask"] - CAL_P_GAP:
        flags.append("cal_p_below_ask_3")
    return flags


def pick_twin(legs: List[Dict[str, Any]], size_max: int = SIZE_MAX) -> List[Dict[str, Any]]:
    """Rules L2-L6: tight books, one leg per player, <= 2 per game, one NHL NO skater leg per game."""
    pool = [l for l in legs if not l["flags"]]
    pool.sort(key=lambda l: (-l["p_hat"], l["ticker"]))
    out: List[Dict[str, Any]] = []
    players, per_game, nhl_no_games = set(), {}, set()
    for l in pool:
        pk = (l.get("game"), l.get("player"))
        if l.get("player") and pk in players:
            continue
        g = l.get("game")
        if per_game.get(g, 0) >= MAX_LEGS_PER_GAME:
            continue
        if l.get("sport") == "nhl" and l["side"] == "no" and l.get("player"):
            if g in nhl_no_games:
                continue
            nhl_no_games.add(g)
        players.add(pk)
        per_game[g] = per_game.get(g, 0) + 1
        out.append(l)
        if len(out) == size_max:
            break
    return out


def build_row(ticket: Dict[str, Any], offsets: Dict[str, Any],
              size_min: int = SIZE_MIN, size_max: int = SIZE_MAX) -> Dict[str, Any]:
    legs = []
    for raw in ticket["legs"]:
        l = dict(raw)
        l["p_hat"] = clip(l["ask"] + offsets["off"][l["side"]][band(l["ask"])])
        l["flags"] = leg_flags(l)
        legs.append(l)
    full = summarise([l["p_hat"] for l in legs], [l["ask"] for l in legs])
    twin_legs = pick_twin(legs, size_max)
    twin: Optional[Dict[str, Any]] = None
    if len(twin_legs) >= size_min:
        twin = summarise([l["p_hat"] for l in twin_legs], [l["ask"] for l in twin_legs])
        twin["legs"] = [l["ticker"] + ":" + l["side"] for l in twin_legs]
    q = ticket.get("quotes") or {}
    rho = None
    edge = None
    if q.get("one_miss_multiple") and q.get("standard_multiple"):
        rho = q["one_miss_multiple"] / q["standard_multiple"]
        edge = rho * (1.0 + full["S_hat"]) - 1.0
    if full["n_legs"] > size_max or full["n_legs"] < size_min:
        decision, reason = "standard", "n_legs outside one-miss size range"
    elif rho is None:
        decision, reason = "shadow", "no one-miss quote"
    elif edge < 0.0:
        decision, reason = "standard", "allowance priced above calibrated value"
    elif full["ev_1"] < 0.97:
        decision, reason = "standard", "leg pool too far under ask"
    else:
        decision, reason = "one_miss_candidate", "passes price and calibration screens"
    return {
        "schema": "one_miss_shadow.v1",
        "ticket_tag": ticket.get("ticket_tag"),
        "collection_placed": ticket.get("collection_placed"),
        "offsets_asof": offsets.get("asof"), "offsets_n_legs": offsets.get("n_legs"),
        "n_legs": full["n_legs"],
        "n_yes_prot": sum(1 for l in legs if l["side"] == "yes" and l.get("prot")),
        "n_no": sum(1 for l in legs if l["side"] == "no"),
        "full": full, "twin": twin,
        "leg_flags": {l["ticker"]: l["flags"] for l in legs if l["flags"]},
        "quotes": {"one_miss_multiple": q.get("one_miss_multiple"),
                   "two_miss_multiple": q.get("two_miss_multiple"),
                   "standard_multiple": q.get("standard_multiple"),
                   "rho_quote": rho, "structure_edge_1": edge},
        "decision": decision, "decision_reason": reason,
        "grade": {"n_miss": None, "survived_std": None, "survived_1": None, "survived_2": None,
                  "twin_n_miss": None, "killing_leg": None, "killing_leg_ask_rank": None},
    }


def selftest() -> None:
    """Golden values from the inline jq passes of 2026-12-26 (CLA-122 README)."""
    p = [0.90] * 8
    assert abs(survive(p, 0) - 0.43046721) < 1e-9
    assert abs(survive(p, 1) - 0.81310473) < 1e-9
    assert abs(survive(p, 2) - 0.96190821) < 1e-9
    s = summarise(p, p)
    assert abs(s["fair_ratio_1"] - 0.5294) < 1e-3 and abs(s["ev_1"] - 1.0) < 1e-12
    # sensitivity: asks 0.92, true 0.90, 8 legs -> 0.839 standard, 0.934 one-miss
    s2 = summarise([0.90] * 8, [0.92] * 8)
    assert abs(s2["ev_std"] - 0.839) < 1e-3 and abs(s2["ev_1"] - 0.934) < 1e-3
    # dependence: 8 legs at 0.92, one pair at lift 2.5 -> 0.8675; lift 0.49 -> 0.8712
    q = [0.92] * 8
    assert abs(survive(q, 1) - 0.8702) < 1e-4
    assert abs(pair_adjusted_w1(q, 0, 1, 2.5) - 0.8675) < 1e-4
    assert abs(pair_adjusted_w1(q, 0, 1, 0.49) - 0.8712) < 1e-4
    assert band(0.849) == 0 and band(0.85) == 1 and band(0.96) == 4
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        selftest()
    elif len(sys.argv) == 3:
        with open(sys.argv[1]) as f:
            t = json.load(f)
        with open(sys.argv[2]) as f:
            o = json.load(f)
        json.dump(build_row(t, o), sys.stdout, indent=1)
    else:
        sys.stderr.write(__doc__ or "")
        sys.exit(2)
