#!/usr/bin/env python3
"""CLA-184 shadow monitor prototype (NOT EXECUTED in the research runner).

Research prototype only. It reads JSONL files, opens no database, calls no API,
places nothing. Run `python3 -I cla184_gap_monitor.py --selftest` first and
expect PASS before trusting any output.

It implements the three things the CLA-184 report specifies:

1. `p_joint(leg)`  : the probability a leg may carry into parlay math.
2. `counts_as_90(leg)`: whether a leg may be called a 90%+ leg.
3. `score_shadow(rows)`: forward scoring of the four shadow flags with
   date-clustered standard errors, so the promotion rules in section 8 of the
   report can be evaluated mechanically.

Input leg schema (one JSON object per line):
  d        slate date, "YYYY-MM-DD" (Pacific)
  sport    nba | nfl | nhl | ncaab | ncaaf | mlb
  cls      PROT_YES | YES_PROP | NO_CEIL | TAIL_NO | TAIL_YES | ML
  ask      own-side ask in dollars (0-1) at the decision time
  bid      own-side bid in dollars, or null
  model_p  model probability for the side, or null
  twin_mid mid of the standard (unprotected) twin market for a *PROT leg, or null
  y        1 hit, 0 miss, null if ungraded
Optional flag inputs:
  l20_max  max of the player's stat over the last 20 played games (NO ceilings)
  l20_n    number of games behind l20_max
  thr      the rung threshold ("N or more")
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict

CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
MAX_WIDTH = 0.05          # quotes wider than 5c are not priced (CLA-125, CLA-174)
NO_BID_HAIRCUT = 0.01     # half-spread assumed at 90c+ when no bid is on file
PROT_SHADOW_HAIRCUT = 0.05  # shadow only: *PROT YES asked under 96c
PROT_FULL_CREDIT_ASK = 0.96


def mid(leg):
    """Own-side mid, or None when the quote is missing or too wide."""
    ask, bid = leg.get("ask"), leg.get("bid")
    if ask is None:
        return None
    if bid is None:
        return max(0.0, ask - NO_BID_HAIRCUT)
    if ask - bid > MAX_WIDTH + 1e-9:
        return None
    return (ask + bid) / 2.0


def p_joint(leg):
    """Probability used in parlay (joint) math.

    Rule R1: never above the price. min(model_p, mid); the mid alone when
    there is no model; None (leg not priced) when there is no usable quote.
    For a *PROT leg the standard twin's mid replaces the protected ask when it
    is on file, because the protected ask carries the insurance premium.
    """
    m = mid(leg)
    if leg.get("cls") == "PROT_YES" and leg.get("twin_mid") is not None:
        m = leg["twin_mid"] if m is None else min(m, leg["twin_mid"])
    if m is None:
        return None
    mp = leg.get("model_p")
    return m if mp is None else min(mp, m)


def p_joint_shadow(leg):
    """Shadow variant: adds the *PROT haircut under 96c. Logged, never gating."""
    p = p_joint(leg)
    if p is None:
        return None
    if leg.get("cls") == "PROT_YES" and leg.get("ask", 1.0) < PROT_FULL_CREDIT_ASK \
            and leg.get("twin_mid") is None:
        p = max(0.0, p - PROT_SHADOW_HAIRCUT)
    return p


def counts_as_90(leg):
    """Rule R2: a leg is a 90%+ leg only if the market also prices it there."""
    p = p_joint(leg)
    return p is not None and leg.get("ask", 0.0) >= 0.90 and p >= 0.89


def zero_reach(leg):
    """Shadow flag F1: NO ceiling whose rung the player has not reached in L20."""
    if leg.get("cls") != "NO_CEIL":
        return None
    n, mx, thr = leg.get("l20_n"), leg.get("l20_max"), leg.get("thr")
    if n is None or mx is None or thr is None or n < 10:
        return None
    return 1 if mx < thr else 0


def clustered(rows, value):
    """Mean of value(row) with a date-clustered standard error."""
    by = defaultdict(lambda: [0, 0.0])
    for r in rows:
        v = value(r)
        if v is None:
            continue
        by[r["d"]][0] += 1
        by[r["d"]][1] += v
    n = sum(c for c, _ in by.values())
    if n == 0:
        return {"n": 0, "dates": 0, "mean": None, "se": None}
    mu = sum(s for _, s in by.values()) / n
    k = len(by)
    if k < 2:
        return {"n": n, "dates": k, "mean": mu, "se": None}
    ss = sum((s - c * mu) ** 2 for c, s in by.values())
    return {"n": n, "dates": k, "mean": mu, "se": math.sqrt(ss * k / (k - 1)) / n}


def contrast_by_date(rows, flag, value):
    """Weighted mean over dates of (mean value | flag=1) - (mean value | flag=0)."""
    by = defaultdict(lambda: {1: [0, 0.0], 0: [0, 0.0]})
    for r in rows:
        f, v = flag(r), value(r)
        if f is None or v is None:
            continue
        by[r["d"]][f][0] += 1
        by[r["d"]][f][1] += v
    cs = []
    for d, g in by.items():
        n1, s1 = g[1]
        n0, s0 = g[0]
        if n1 and n0:
            cs.append((s1 / n1 - s0 / n0, n1 * n0 / (n1 + n0)))
    if len(cs) < 2:
        return {"dates": len(cs), "mean": None, "se": None}
    w = sum(x[1] for x in cs)
    mu = sum(c * wt for c, wt in cs) / w
    ss = sum((wt * (c - mu)) ** 2 for c, wt in cs)
    k = len(cs)
    return {"dates": k, "mean": mu, "se": math.sqrt(ss * k / (k - 1)) / w,
            "positive_dates": sum(1 for c, _ in cs if c > 0)}


def score_shadow(rows):
    """Forward scorecard for the report's promotion rules."""
    g = [r for r in rows if r.get("y") is not None and r.get("sport") in CORE
         and r.get("ask") is not None]
    out = {}
    hi = [r for r in g if r["ask"] >= 0.90]
    out["hit_minus_ask_90"] = clustered(hi, lambda r: r["y"] - r["ask"])
    priced = [r for r in g if p_joint(r) is not None]
    out["brier_p_joint"] = clustered(priced, lambda r: (p_joint(r) - r["y"]) ** 2)
    out["brier_ask"] = clustered(priced, lambda r: (r["ask"] - r["y"]) ** 2)
    with_model = [r for r in priced if r.get("model_p") is not None]
    out["brier_model_minus_p_joint"] = clustered(
        with_model, lambda r: (r["model_p"] - r["y"]) ** 2 - (p_joint(r) - r["y"]) ** 2)
    no90 = [r for r in hi if r.get("cls") == "NO_CEIL"]
    out["F1_zero_reach_contrast"] = contrast_by_date(
        no90, zero_reach, lambda r: r["y"] - r["ask"])
    nhl = [r for r in hi if r.get("cls") == "NO_CEIL" and r["sport"] == "nhl"]
    out["F2_nhl_no_points"] = clustered(nhl, lambda r: r["y"] - r["ask"])
    prot = [r for r in g if r.get("cls") == "PROT_YES" and r["ask"] < PROT_FULL_CREDIT_ASK]
    out["F3_prot_under_96"] = clustered(prot, lambda r: r["y"] - r["ask"])
    return out


def joint_overstatement(rows, key, legs=16):
    """(geometric mean of claimed p / realised hit rate) ** legs."""
    xs = [(key(r), r["y"]) for r in rows if r.get("y") is not None and key(r)]
    if not xs:
        return None
    h = sum(y for _, y in xs) / len(xs)
    if h <= 0:
        return None
    gm = sum(math.log(p) for p, _ in xs) / len(xs)
    return math.exp(legs * (gm - math.log(h)))


def _selftest():
    a = {"cls": "TAIL_NO", "ask": 0.84, "bid": 0.82, "model_p": 0.95}
    assert abs(p_joint(a) - 0.83) < 1e-9 and not counts_as_90(a)
    b = {"cls": "NO_CEIL", "ask": 0.94, "bid": 0.92, "model_p": 0.92}
    assert abs(p_joint(b) - 0.92) < 1e-9 and counts_as_90(b)
    c = {"cls": "NO_CEIL", "ask": 0.94, "bid": 0.80, "model_p": 0.95}
    assert p_joint(c) is None
    d = {"cls": "PROT_YES", "ask": 0.93, "bid": None, "model_p": None, "twin_mid": 0.86}
    assert abs(p_joint(d) - 0.86) < 1e-9 and not counts_as_90(d)
    e = {"cls": "PROT_YES", "ask": 0.93, "bid": None, "model_p": None}
    assert abs(p_joint_shadow(e) - 0.87) < 1e-9
    f = {"cls": "NO_CEIL", "l20_n": 15, "l20_max": 23, "thr": 25}
    assert zero_reach(f) == 1
    rows = [{"d": "x", "y": 1}, {"d": "x", "y": 0}, {"d": "y", "y": 1}, {"d": "y", "y": 1}]
    r = clustered(rows, lambda q: q["y"])
    assert abs(r["mean"] - 0.75) < 1e-9 and r["dates"] == 2
    print("PASS")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        legs = [json.loads(line) for line in sys.stdin if line.strip()]
        print(json.dumps(score_shadow(legs), indent=2))
