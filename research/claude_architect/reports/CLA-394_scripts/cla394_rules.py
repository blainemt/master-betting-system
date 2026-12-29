"""CLA-394 follow-through on CLA-358: prototype rule additions (UNEXECUTED; python was refused in the runner).

Research/spec only. Never places orders, never sends RFQs, never opens any SQLite database.
It extends CLA-358_scripts/by_sport_rules.py with:
  1. yes_floor_regime_gate(): walk-forward trailing calibration gate for YES player floors (replaces the static
     "*PROT YES ask >= 0.96" block).
  2. Tick- and fee-aware ticket economics: fair_ticks(), fill_value_at_mid(), posted_cap_ok().
  3. trim_to_price(): drop lowest-mid legs after a quote whose price sits far above fair (shadow only).
  4. Game-line pair rules by sport (pair_allowed()).
  5. Two parity fixes for by_sport_rules.py: explicit tie order, and missing bid -> BLOCK instead of a crash.

Parity targets: CLA-394_scripts/README.md (P5 regime gate, P7 trim and tick decomposition, P8 pair table).
"""
from __future__ import annotations

import math
from collections import defaultdict

SCHEMA = "cla394.leg_rules_followthrough.v1"
TICK = 0.0001            # Kalshi combo price grid ($ per contract), seen on every Dec 27 fill and 257/269 older receipts
FEE_RATE = 0.07          # all-in price = P * (1 + 0.07 * (1 - P)); fits all 23 Dec 27 fills
EPS = 1e-9

# ---- 1. YES-floor regime gate ---------------------------------------------------------------
GATE_K_SLATES = 3        # trailing slates with graded YES floors, strictly before the build date
GATE_MIN_N = 60          # minimum graded legs in the window
GATE_GAP_ON = -0.025     # trailing hit - ask on 85-96c YES floors at or below this -> gate ON
GATE_BAND = (0.85, 0.96)
ASK_FLOOR_ON = 0.96      # YES floors need ask >= 0.96 while ON (the CLA-358 B6 rule)
HOLDOUT_START = "2026-12-27"  # results from this date on stay sealed until Blaine releases them


def yes_floor_regime_gate(graded_legs: list[dict], build_date: str) -> dict:
    """graded_legs: rows with d (slate date), sp, sd, cls, a (ask at placement), y (1 hit, 0 miss).
    Uses only slates strictly before build_date and before the holdout start."""
    lo, hi = GATE_BAND
    by_date: dict[str, list[float]] = defaultdict(list)
    for r in graded_legs:
        if r["d"] >= build_date or r["d"] >= HOLDOUT_START:
            continue
        if r["sp"] != "nba" or r["sd"] != "yes" or r["cls"] not in ("prot_floor_yes", "std_prop_yes"):
            continue
        if r.get("a") is None or not (lo - EPS <= r["a"] < hi - EPS):
            continue
        by_date[r["d"]].append(r["y"] - r["a"])
    window = sorted(by_date)[-GATE_K_SLATES:]
    res = [x for d in window for x in by_date[d]]
    n = len(res)
    gap = sum(res) / n if n else None
    on = n >= GATE_MIN_N and gap is not None and gap <= GATE_GAP_ON + EPS
    return {"gate": "ON" if on else "OFF", "window": window, "n": n,
            "gap_pp": None if gap is None else round(100 * gap, 1),
            "yes_floor_ask_min": ASK_FLOOR_ON if on else None}


def yes_floor_verdict(leg: dict, gate: dict) -> list[str]:
    """Extra reasons for a YES player floor (always *PROT under the standing order)."""
    r = []
    if leg["class"] == "std_prop_yes":
        r.append("B3_yes_prop_not_prot")  # standing order, unchanged
    if leg["class"] == "prot_floor_yes" and gate["gate"] == "ON" and leg["ask"] < ASK_FLOOR_ON - EPS:
        r.append("G1_yes_floor_below_096_regime_on")
    return r


# ---- 2. Tick- and fee-aware economics -------------------------------------------------------
def all_in_price(p: float) -> float:
    return p * (1.0 + FEE_RATE * (1.0 - p))


def posted_product(legs: list[dict]) -> float:
    return math.exp(-sum(math.log(l["ask"]) for l in legs))


def fair_ticks(legs: list[dict]) -> float:
    """Fair combo price at the asks, in $0.0001 ticks. Below 1 the ticket cannot be quoted at fair."""
    return 1.0 / posted_product(legs) / TICK


def multiplier_from_ticks(k: int) -> float:
    p = k * TICK
    return 1.0 / all_in_price(p)


def fill_value_at_mid(legs: list[dict], filled_mult: float) -> float:
    """Expected return per $1 if mids are true probabilities. filled_mult is payout / all-in cost."""
    return math.exp(sum(math.log((l["ask"] + l["bid"]) / 2.0) for l in legs)) * filled_mult


POSTED_OVER_TARGET_MAX = 1.25  # legs past this add miss risk without payout
MIN_FAIR_TICKS = 5             # posted <= 2,000x; below this one tick is >= 20% of the price


def posted_cap_ok(legs: list[dict], ladder: float) -> tuple[bool, list[str]]:
    r = []
    post = posted_product(legs)
    if post > POSTED_OVER_TARGET_MAX * ladder + EPS:
        r.append(f"T1_posted_{post:.0f}x_over_{POSTED_OVER_TARGET_MAX}x_target")
    if fair_ticks(legs) < MIN_FAIR_TICKS - EPS:
        r.append("T2_fair_price_under_5_ticks")
    return (not r), r


# ---- 3. Trim after a quote (shadow; needs an owner-authorized re-quote to test) -------------
TRIM_EXPECTED_FILL_RATIO = 0.80  # observed fill / posted at 50-100x on Dec 27
TRIM_TRIGGER = 1.25              # quoted ticks / fair ticks above this -> propose trim


def trim_to_price(legs: list[dict], quoted_filled_mult: float) -> dict:
    """Drop lowest-mid legs while the posted product stays >= quote * (1 + fee) / 0.80.
    Returns the kept legs and the P(win) gain at mids, assuming the maker keeps its price."""
    fx = quoted_filled_mult * (1.0 + FEE_RATE)
    goal = math.log(fx / TRIM_EXPECTED_FILL_RATIO)
    order = sorted(legs, key=lambda l: ((l["ask"] + l["bid"]) / 2.0, l["ask"], l["ticker"]))
    s = -sum(math.log(l["ask"]) for l in legs)
    drop = []
    for l in order:
        c = -math.log(l["ask"])
        if s - c >= goal:
            drop.append(l)
            s -= c
    kept = [l for l in legs if l not in drop]
    gain = math.exp(-sum(math.log((l["ask"] + l["bid"]) / 2.0) for l in drop)) if drop else 1.0
    q_ticks = 1.0 / fx / TICK
    trigger = q_ticks / fair_ticks(legs) > TRIM_TRIGGER
    return {"trigger": trigger, "dropped": [l["ticker"] for l in drop], "kept": kept,
            "posted_after": math.exp(s), "pwin_gain_x": gain}


# ---- 4. Game-line pair rules ----------------------------------------------------------------
# Residual correlation by pair type (README P8). One rung per total ladder everywhere.
# NBA: every main pair type is +0.10 to +0.24 -> keep 1 game line per game.
# NHL: spread + total is negative (-0.14, 49 pairs) -> 2 per game, but not spread + team total of one team.
GL_CAP = {"nba": 1, "nfl": 1, "nhl": 2, "ncaaf": 1, "mlb": 1}


def gl_type(series: str) -> str:
    for t in ("TEAMTOTAL", "1HSPREAD", "1HTOTAL", "SPREAD", "TOTAL", "GAME"):
        if series.endswith(t):
            return t
    return "OTHER"


def pair_allowed(a: dict, b: dict) -> bool:
    """Both legs are game lines in the same game."""
    ta, tb = gl_type(a["ticker"].split("-")[0]), gl_type(b["ticker"].split("-")[0])
    if ta == tb and ta in ("TOTAL", "TEAMTOTAL", "1HTOTAL"):
        return False  # nested rungs of one ladder: rho 0.49 (NBA), 0.96 (NCAAB)
    if a["sport"] != "nhl":
        return False  # cap 1 elsewhere
    return {ta, tb} == {"SPREAD", "TOTAL"}


# ---- 5. Parity fixes for by_sport_rules.py ---------------------------------------------------
def candidate_sort_key(c: dict) -> tuple:
    """Explicit tie order: higher mid, then narrower half-spread, then ticker. jq max_by keeps the LAST of
    equal mids while the python prototype kept the FIRST; this key removes the ambiguity in both."""
    return (-c["mid"], c["ask"] - c["mid"], c["ticker"])


def safe_enrich_bid(leg: dict) -> tuple[float | None, list[str]]:
    """Missing bid: BLOCK with W_no_bid (python crashed on float(None); jq silently set mid = ask/2)."""
    if leg.get("bid") is None:
        return None, ["W_no_bid"]
    return float(leg["bid"]), []


def ticket_shadow_row(slate: str, label: str, ladder: int, legs: list[dict], gate: dict,
                      quoted_filled_mult: float | None = None) -> dict:
    ok, tr = posted_cap_ok(legs, ladder)
    row = {"schema": SCHEMA, "row": "ticket", "slate": slate, "label": label, "ladder": ladder,
           "legs": len(legs), "posted_mult": round(posted_product(legs), 1),
           "fair_ticks": round(fair_ticks(legs), 2), "posted_cap_ok": ok, "posted_reasons": tr,
           "yes_floor_gate": gate["gate"], "gate_window": gate["window"], "gate_gap_pp": gate["gap_pp"],
           "quoted_filled_mult": quoted_filled_mult, "quoted_ticks": None, "trim": None}
    if quoted_filled_mult:
        row["quoted_ticks"] = round(1.0 / (quoted_filled_mult * (1 + FEE_RATE)) / TICK, 2)
        t = trim_to_price(legs, quoted_filled_mult)
        row["trim"] = {"trigger": t["trigger"], "n_drop": len(t["dropped"]),
                       "posted_after": round(t["posted_after"], 1), "pwin_gain_x": round(t["pwin_gain_x"], 2)}
    return row
