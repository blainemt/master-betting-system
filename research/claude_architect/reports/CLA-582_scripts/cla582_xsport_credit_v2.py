"""cla582_xsport_credit_v2.py - shadow tagger, research only. NOT EXECUTED (python3 refused in this runner).

Replaces cla546.xsport_credit.v1. Never sends RFQs or orders, never alters live construction.

Changes from v1 (CLA-582 report section 6):
  D1  Fill-markup model: drop the retired NHL term (S546-1 failed walk-forward) and add the 300x knee.
      Frozen coefficients come from the Dec 1-16 fit, validated on Dec 17-26 (MAE 0.286 against 0.354 for the v1 curve).
  D2  p_ticket is None when any leg lacks an anchor. v1 silently dropped those legs and overstated the ticket probability.
  D3  The width test uses a 1e-9 tolerance. In v1, a 94/99 quote (0.99 - 0.94 = 0.050000000000000044) fell to the ask.
  D4  Kappa is None unless credit/ask > 1 (v1 divided by zero at credit == ask and went negative below it).
      With p = ask and credit = 1, kappa is exactly 1, so v1 ranked one-sided legs at random; v2 flags it.
  D5  Sport labels are normalised (cbb -> ncaab, cfb -> ncaaf, cwbb -> ncaab_w). v1 missed NCAAB legs labelled cbb.
  D6  The near-certain maker-risk flag is set at an ask of 99c or more (v1: 99.5c). GB-145 claim (c) observed 99-100c.
  D7  New leg flags PROT_YES_UNDER_96 and WIDE_QUOTE_KAPPA_GE_1_3. Both encode existing rules and only describe the leg.
"""
from __future__ import annotations

import math
from typing import Optional

SCHEMA = "cla582.xsport_credit.v2"

# Frozen on Dec 1-16 fills (n 130, 10 dates): ln(P/A) = c + b1*lnF + b2*max(0, lnF - ln 300)
KNEE = {"c": 0.090, "lnF": 0.034, "knee": 0.501}
LN300 = math.log(300.0)
# Legacy v1 curve kept only so both predictions can be logged side by side
CURVE_V1 = {"a": -0.541, "b": 0.203}

WIDTH_MAX = 0.05
EPS = 1e-9
NEAR_CERTAIN_ASK = 0.99
PROT_MIN_ASK = 0.96
KAPPA_WIDE = 1.3

SPORT_NORMALISE = {"cbb": "ncaab", "ncaab": "ncaab", "cfb": "ncaaf", "ncaaf": "ncaaf",
                   "nba": "nba", "nfl": "nfl", "nhl": "nhl", "mlb": "mlb", "cwbb": "ncaab_w"}
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}


def norm_sport(s: str) -> str:
    return SPORT_NORMALISE.get((s or "").lower(), (s or "").lower())


def anchor(leg: dict) -> Optional[float]:
    """Leg probability: two-sided mid when the quote is 5c or tighter, else the ask (CLA-265, CLA-489)."""
    a, b = leg.get("ask"), leg.get("bid")
    if a is None or a <= 0:
        return None
    if b is not None and b > 0 and (a - b) <= WIDTH_MAX + EPS:
        return (a + b) / 2.0
    return a


def leg_kappa(leg: dict, credit: float = 1.0) -> Optional[float]:
    """Miss risk per log unit of payout, -ln p / ln(credit/ask). Lower is better. None when undefined."""
    p, a = anchor(leg), leg.get("ask")
    if p is None or a is None or p <= 0 or p >= 1:
        return None
    gain = math.log(credit / a)
    if gain <= EPS:
        return None
    return -math.log(p) / gain


def leg_flags(leg: dict) -> list[str]:
    f = []
    a = leg.get("ask")
    if a is not None and a >= NEAR_CERTAIN_ASK:
        f.append("NEAR_CERTAIN_LEG_MAKER_RISK")
    if leg.get("cls") == "PROT_YES" and a is not None and a < PROT_MIN_ASK:
        f.append("PROT_YES_UNDER_96")
    b = leg.get("bid")
    if b is None or b <= 0:
        f.append("ONE_SIDED_KAPPA_IS_1")
    else:
        k = leg_kappa(leg)
        if k is not None and k >= KAPPA_WIDE:
            f.append("WIDE_QUOTE_KAPPA_GE_1_3")
    if norm_sport(leg.get("sport", "")) not in CORE6:
        f.append("NON_CORE_SPORT")
    return f


def predict_lm(lnF: float) -> dict:
    knee = max(0.0, lnF - LN300)
    return {
        "lm_knee": KNEE["c"] + KNEE["lnF"] * lnF + KNEE["knee"] * knee,
        "lm_curve_v1": CURVE_V1["a"] + CURVE_V1["b"] * lnF,
        "knee_excess": knee,
    }


def ticket_row(t: dict) -> dict:
    legs = t["legs"]
    for l in legs:
        l["sport"] = norm_sport(l.get("sport", ""))
    sports = sorted({l["sport"] for l in legs})
    games = {l["game"] for l in legs}
    asks = [l.get("ask") for l in legs]
    if any(a is None or a <= 0 for a in asks):
        A = None
    else:
        A = math.prod(asks)
    F = (1.0 / A) if A else None
    lnF = math.log(F) if F else None
    pred = predict_lm(lnF) if lnF is not None else {"lm_knee": None, "lm_curve_v1": None, "knee_excess": None}
    p = [anchor(l) for l in legs]
    p_ticket = math.prod(p) if all(q is not None for q in p) else None
    per_game = {}
    for l in legs:
        per_game[l["game"]] = per_game.get(l["game"], 0) + 1
    flags = []
    if "ncaab" in sports:
        flags.append("NCAAB_LEG_LIVE_EXCLUDED")
    if any(v > 1 for v in per_game.values()):
        flags.append("SAME_GAME_STACK")
    if pred["knee_excess"]:
        flags.append("ABOVE_300X_KNEE")
    leg_out = []
    for l, q in zip(legs, p):
        leg_out.append({"ticker": l.get("ticker"), "side": l.get("side", "yes"), "sport": l["sport"],
                        "ask": l.get("ask"), "anchor": q, "kappa": leg_kappa(l), "flags": leg_flags(l)})
    if any("PROT_YES_UNDER_96" in x["flags"] for x in leg_out):
        flags.append("HAS_PROT_YES_UNDER_96")
    return {
        "schema": SCHEMA,
        "slate_date": t.get("slate_date"), "label": t.get("label"), "built_ts": t.get("built_ts"),
        "posted_F": F, "n_legs": len(legs), "n_games": len(games), "sports": sports,
        "lpg": len(legs) / max(1, len(games)), "max_legs_one_game": max(per_game.values()) if per_game else 0,
        "lm_knee": pred["lm_knee"], "lm_curve_v1": pred["lm_curve_v1"],
        "expected_net_mult_knee": (F * math.exp(-pred["lm_knee"])) if F else None,
        "p_ticket_anchor": p_ticket,
        "legs": leg_out,
        "flags": flags,
        "fill_P": None, "resid_knee": None, "has_nhl": int("nhl" in sports),
        "action": "SHADOW_ONLY",
    }


def post_fill(row: dict, fill_P: float) -> dict:
    """Join after placement: residual against the frozen knee model."""
    if row.get("posted_F") and fill_P and fill_P > 0:
        A = 1.0 / row["posted_F"]
        row["fill_P"] = fill_P
        row["resid_knee"] = math.log(fill_P / A) - row["lm_knee"]
    return row
