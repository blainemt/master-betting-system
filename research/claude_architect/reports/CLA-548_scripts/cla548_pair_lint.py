"""CLA-548 prototype: same-game pair lint and Protected Picks survival with pair dependence.

Research/shadow only. NEVER EXECUTED in the CLA-548 runner (python3 needed approval);
the numbers in the report come from the inline jq programs in README.md. A port is
correct when `selftest()` reproduces the golden values listed there.

No network, no SQLite, no orders, no RFQs. Reads a pool/ticket JSON, writes shadow JSONL.

Usage (shadow):
    python3 -I cla548_pair_lint.py --ticket ticket.json --out shadow_cla548.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import re
from itertools import combinations

SCHEMA = "cla548.pair_lint.v1"

# Fixed phi table (train-half estimates, report section 4.5). Key: (sport, pair_class).
# Positive = misses cluster; negative = misses exclude each other.
PHI = {
    ("MLB", "TAILxMARGIN"): 0.137,    # mean of DN+TN 0.096 and FA+TN 0.177 (train half)
    ("NHL", "TAILxMARGIN"): 0.053,    # mean of AN+TA 0.043 and HN+TA 0.063
    ("NFL", "TAILxMARGIN"): 0.0,      # FN+TN 0.014 / DN+TN -0.018: treat as 0
    ("NBA", "TAILxMARGIN"): 0.0,      # unstable (train 0.241 vs test 0.027 on DN+TN)
    ("NCAAB", "TAILxMARGIN"): 0.0,
    ("NCAAF", "TAILxMARGIN"): 0.0,
    ("*", "BRACKET"): None,           # structural: P(both miss) = 0
    ("*", "SAME_PLAYER"): 0.109,      # CLA-104 pairs2, NBA same player, 85c+ both legs
    ("*", "LADDER"): 0.19,
    ("*", "DIFF_PLAYER"): 0.0,        # NBA tm 0.004 / opp -0.002; NFL 0.009 / 0.010; NHL 0.029 / 0.025
    ("*", "OTHER"): 0.0,
}

SPREAD_RE = re.compile(r"SPREAD|WINMARGIN")


def leg_kind(leg: dict) -> str:
    """Return TOTAL_NO_OVER, TOTAL_YES_OVER, MARGIN_NO, PLAYER, or OTHER."""
    series = leg["ticker"].split("-")[0]
    side = leg.get("side", "yes").lower()
    if "TEAMTOTAL" in series:
        return "OTHER"
    if "TOTAL" in series and "1H" not in series and "1Q" not in series and "1P" not in series:
        return "TOTAL_NO_OVER" if side == "no" else "TOTAL_YES_OVER"
    if SPREAD_RE.search(series) and side == "no":
        return "MARGIN_NO"
    if leg.get("player"):
        return "PLAYER"
    return "OTHER"


def strike(leg: dict) -> float | None:
    v = leg.get("strike")
    return float(v) if v is not None else None


def pair_class(a: dict, b: dict) -> str:
    ka, kb = leg_kind(a), leg_kind(b)
    kinds = {ka, kb}
    if kinds == {"TOTAL_NO_OVER", "TOTAL_YES_OVER"}:
        hi = a if ka == "TOTAL_NO_OVER" else b
        lo = b if hi is a else a
        if strike(hi) is not None and strike(lo) is not None and strike(lo) < strike(hi):
            return "BRACKET"  # game total cannot be both >= hi and <= lo
    if ka == kb == "MARGIN_NO" and a.get("team") and b.get("team") and a["team"] != b["team"]:
        return "BRACKET"      # both teams cannot win by 1.5+ (each strike >= 1.5)
    if kinds == {"TOTAL_NO_OVER", "MARGIN_NO"}:
        return "TAILxMARGIN"
    if ka == kb == "PLAYER":
        if a.get("player") == b.get("player"):
            if a.get("stat") == b.get("stat"):
                return "LADDER"
            return "SAME_PLAYER"
        return "DIFF_PLAYER"
    return "OTHER"


def phi_for(sport: str, cls: str):
    if (sport, cls) in PHI:
        return PHI[(sport, cls)]
    return PHI.get(("*", cls), 0.0)


def pair_double_miss(p1: float, p2: float, sport: str, cls: str) -> float:
    """P(both legs miss) under the fixed phi table."""
    if cls == "BRACKET":
        return 0.0
    phi = phi_for(sport, cls) or 0.0
    q1, q2 = 1 - p1, 1 - p2
    v = math.sqrt(p1 * q1 * p2 * q2)
    return min(max(q1 * q2 + phi * v, 0.0), min(q1, q2))


def survival_le1(legs: list[dict]) -> tuple[float, float]:
    """P(<= 1 miss) for a Protected Picks ticket: independent vs pair-adjusted.

    Games are independent (cross-game rho ~ 0 in all six sports, report 4.2).
    Inside a game, legs are combined pairwise: exact for games with <= 2 legs,
    first-order (pairwise inclusion) for games with 3+ legs.
    """
    by_game: dict[str, list[dict]] = {}
    for leg in legs:
        by_game.setdefault(leg["game"], []).append(leg)

    def game_dist(gl: list[dict], adjust: bool) -> tuple[float, float]:
        # returns (P0, P1) for the game; P(>=2) is the remainder
        ps = [lg["p"] for lg in gl]
        p0 = math.prod(ps)
        p1 = sum((1 - ps[i]) * math.prod(ps[:i] + ps[i + 1:]) for i in range(len(ps)))
        if not adjust or len(gl) < 2:
            return p0, p1
        for i, j in combinations(range(len(gl)), 2):
            cls = pair_class(gl[i], gl[j])
            sp = gl[i]["sport"]
            dm = pair_double_miss(ps[i], ps[j], sp, cls)
            ex = dm - (1 - ps[i]) * (1 - ps[j])      # excess double-miss mass
            rest = math.prod(ps[k] for k in range(len(ps)) if k not in (i, j))
            # moving ex into "both miss" takes ex from P0 and 2*ex... first order:
            p0 += ex * rest
            p1 -= 2 * ex * rest
        return p0, p1

    out = []
    for adjust in (False, True):
        P0, P1 = 1.0, 0.0
        for gl in by_game.values():
            g0, g1 = game_dist(gl, adjust)
            P0, P1 = P0 * g0, P0 * g1 + P1 * g0
        out.append(P0 + P1)
    return out[0], out[1]


def lint(ticket: dict) -> list[dict]:
    legs = ticket["legs"]
    rows = []
    by_game: dict[str, list[dict]] = {}
    for leg in legs:
        by_game.setdefault(leg["game"], []).append(leg)
    for g, gl in by_game.items():
        for a, b in combinations(gl, 2):
            cls = pair_class(a, b)
            sp = a["sport"]
            dm = pair_double_miss(a["p"], b["p"], sp, cls)
            ind = (1 - a["p"]) * (1 - b["p"])
            flag = None
            if cls == "TAILxMARGIN" and sp in ("MLB", "NHL"):
                flag = "W548_TM"         # misses cluster ~2-2.5x; avoid on Protected tickets
            elif cls in ("SAME_PLAYER", "LADDER"):
                flag = "W548_SP"
            elif cls == "BRACKET":
                flag = "L548_BR"         # shadow lead only; combo eligibility untested
            rows.append({
                "schema": SCHEMA, "ticket_id": ticket.get("id"), "game": g, "sport": sp,
                "leg_a": a["ticker"] + ":" + a.get("side", "yes"),
                "leg_b": b["ticker"] + ":" + b.get("side", "yes"),
                "pair_class": cls, "phi_used": phi_for(sp, cls),
                "p_a": a["p"], "p_b": b["p"],
                "dbl_miss_indep": round(ind, 6), "dbl_miss_adj": round(dm, 6),
                "dbl_miss_excess": round(dm - ind, 6), "flag": flag,
            })
    s0, s1 = survival_le1(legs)
    rows.append({
        "schema": SCHEMA, "ticket_id": ticket.get("id"), "row": "ticket",
        "n_legs": len(legs), "n_games": len(by_game),
        "same_game_extra_legs": len(legs) - len(by_game),
        "p_le1_indep": round(s0, 6), "p_le1_adj": round(s1, 6),
        "delta_pp": round((s1 - s0) * 100, 3),
        "expected_fill_markup_ln": round(0.0202 * (len(legs) - len(by_game)), 4),
        "flags": sorted({r["flag"] for r in rows if r.get("flag")}),
        "live_effect": "none (shadow only)",
    })
    return rows


def selftest() -> None:
    # Golden values from report section 5.1 (hand-derived, six legs at 0.92).
    base = [{"ticker": f"X{i}-G{i}", "game": f"G{i}", "sport": "NBA", "p": 0.92} for i in range(6)]
    s0, _ = survival_le1(base)
    assert abs(s0 - 0.92271) < 1e-4, s0
    bracket = base[:4] + [
        {"ticker": "KXMLBTOTAL-G9-T11", "game": "G9", "sport": "MLB", "p": 0.92, "side": "no", "strike": 11.5},
        {"ticker": "KXMLBTOTAL-G9-T4", "game": "G9", "sport": "MLB", "p": 0.92, "side": "yes", "strike": 4.5},
    ]
    _, s1 = survival_le1(bracket)
    assert abs(s1 - 0.92570) < 2e-4, s1
    print("selftest ok", round(s0, 5), round(s1, 5))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticket")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    else:
        t = json.load(open(a.ticket))
        with open(a.out, "a") as fh:
            for r in lint(t):
                fh.write(json.dumps(r) + "\n")
