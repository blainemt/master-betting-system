#!/usr/bin/env python3
"""CLA-728 leg-selection rules prototype (SHADOW / RESEARCH ONLY).

UNEXECUTED: python3 needs approval in the architect worker shell, so every
number in the CLA-728 report comes from inline jq. This is a stdlib port of the
rules for a later, approved shadow run. It never places orders, sends RFQs,
reads databases or reads credentials. It reads a pool JSON (list of legs) and
writes shadow rows.

Rules implemented (see report section 5):
  K-G0..K-G6  per-leg vetoes (compliance, phase, one-sided book, width, PROT 96c floor)
  K-F1..K-F4  family caps (one leg per player; one line per game; one total per game)
  K-X1..K-X3  wave exposure caps (tickets per leg, dollars per leg / game)
  K-R1..K-R4  rung builder that targets the REALIZED multiplier through the
              CLA-728 RFQ markup model, and stops (the top rung no longer takes every leg)
  D-1..D-7    Dabble 16-leg slip rules

Usage (shadow):
  python3 cla728_leg_rules.py --pool placer_compat_pool.json --stake 2.50 \
      --ladder 100,250 --out /tmp/cla728_shadow.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

SCHEMA_LEG = "cla728.leg_rules.v1"
SCHEMA_TICKET = "cla728.ticket_plan.v1"

# ---- thresholds (report section 5) --------------------------------------------------------
PRICE_FLOOR = 0.80          # placer --min-price default; kept legs calibrated at every band
PRICE_CEIL = 0.99
PROT_FLOOR = 0.96           # G5: *PROT YES floor (CLA-276/296/695/715); never lower without Blaine
ONE_SIDED_BID = 0.30        # G3: bid < 0.30 (or missing) = one-sided book -> BLOCK
MAX_WIDTH = 0.08            # G4: ask - bid > 8c -> BLOCK (price integrity)
START_BUFFER_MIN = 5        # G1: commence <= now + 5 min -> started
EXCLUDED_SPORTS = {"NCAAB"}  # live tickets: no CBB legs (standing order)
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAF", "MLB", "NCAAB"}

# ---- RFQ markup model (CLA-728 section 4.1) -----------------------------------------------
# log(fair_at_ask / realized) = B0 + BN * n_legs + BL * ln(fair_at_ask), fitted on 189 Kalshi
# combo fills Nov 1 - Dec 26 with fair 10x-1000x. Date-clustered SE: B0 0.171, BN 0.003, BL 0.033.
B0, BN, BL = -0.1088, 0.0039, 0.0757
# One-parameter walk-forward version (fit Nov, scored Dec): markup = 0.0845 * ln(fair).
BL_ONLY = 0.0845
FIT_MAX_LN_FAIR = math.log(1000.0)   # outside this the model is an extrapolation
FIT_MAX_LEGS = 60
PAYOUT_SATURATION_X = 1000.0         # realized multipliers flatten above ~1000x fair (section 4.2)

# Posted-target guide: fair multiplier (product of asks) needed per realized rung, by leg price.
# From the section 4.1 table; the builder computes it exactly instead of using this dict.
FAIR_NEEDED_GUIDE = {100: (154, 175), 250: (409, 462), 500: (921, 1047)}

# ---- Dabble ---------------------------------------------------------------------------------
DABBLE_LEGS = 16
DABBLE_MIN_Q = 0.75          # per-leg no-vig floor
DABBLE_TARGET_MEAN_Q = 0.85  # P(all 16) = 0.85**16 = 7.4% if independent
DABBLE_MAX_PER_GAME = 2


def _f(x: Any, default: float = float("nan")) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def series_of(ticker: str) -> str:
    return str(ticker or "").split("-")[0]


def game_of(ticker: str) -> str:
    parts = str(ticker or "").split("-")
    return parts[1] if len(parts) > 1 else ""


def leg_kind(leg: Mapping[str, Any]) -> str:
    s = series_of(leg.get("ticker") or leg.get("t"))
    if "PROT" in s:
        return "prot_prop"
    if "TEAMTOTAL" in s:
        return "team_total"
    if s.endswith("TOTAL"):
        return "game_total"
    if "SPREAD" in s:
        return "spread"
    if s.endswith("GAME"):
        return "moneyline"
    return "player_prop"


def family(leg: Mapping[str, Any]) -> str:
    """K-F1..K-F3: one leg per family per ticket.

    P:<game>:<player>  every player-prop leg of one player (rho 0.14-0.46 within player)
    L:<game>           spread or moneyline (line-line rho 0.21-0.30)
    T:<game>           any game or team total, either side (nested totals rho 0.43)
    Different-player props, line + total and prop + non-prop pairs are near zero
    (|rho| <= 0.03 pooled; every fold within 2 SE of zero) and may share a game.
    """
    t = str(leg.get("ticker") or leg.get("t") or "")
    g = game_of(t)
    k = leg_kind(leg)
    if k in ("prot_prop", "player_prop"):
        pl = leg.get("player") or leg.get("pl")
        if not pl:
            parts = t.split("-")
            pl = parts[2].rstrip("0123456789") if len(parts) > 2 else t
        return "P:%s:%s" % (g, pl)
    if k in ("spread", "moneyline"):
        return "L:%s" % g
    return "T:%s" % g


def leg_checks(leg: Mapping[str, Any], *, path: str = "placer", owner_override: bool = False) -> List[str]:
    """Per-leg vetoes, in order. Returns reason codes; empty list = PASS."""
    why: List[str] = []
    sport = str(leg.get("sport") or leg.get("sp") or "").upper()
    side = str(leg.get("side") or "yes").lower()
    k = leg_kind(leg)
    ask = _f(leg.get("side_ask", leg.get("ask")))
    bid = _f(leg.get("side_bid", leg.get("bid")))
    phase = str(leg.get("phase") or leg.get("ph") or "unknown")
    if sport not in CORE_SPORTS:
        why.append("K-G0_SPORT")
    if path != "dabble" and sport in EXCLUDED_SPORTS:
        why.append("K-G0_NCAAB")
    if path != "dabble" and side == "yes" and k == "player_prop":
        why.append("K-G0_UNPROT_YES")
    if path != "dabble" and side == "no" and k in ("prot_prop", "player_prop") and not owner_override:
        why.append("K-G0_PLAYER_NO_CEIL")
    if phase != "pregame":
        why.append("K-G1_STARTED" if phase in ("live", "tipping") else "K-G1_PHASE_UNKNOWN")
    if math.isnan(ask):
        why.append("K-G2_NO_ASK")
        return why
    if math.isnan(bid) or bid < ONE_SIDED_BID:
        why.append("K-G3_ONE_SIDED")
    elif ask - bid > MAX_WIDTH + 1e-9:
        why.append("K-G4_WIDE")
    if path != "dabble" and k == "prot_prop" and side == "yes" and ask < PROT_FLOOR - 1e-9:
        why.append("K-G5_PROT_UNDER_96")
    if not (PRICE_FLOOR - 1e-9 <= ask <= PRICE_CEIL + 1e-9):
        why.append("K-G6_PRICE_BAND")
    tier = str(leg.get("injury_tier") or leg.get("inj") or "").upper()
    if tier in ("OUT", "DOUBTFUL"):
        why.append("K-G6_AVAILABILITY")
    return why


def mid_anchor(leg: Mapping[str, Any]) -> Optional[float]:
    """Leg probability for PASS legs: (ask + bid)/2. None for one-sided books (never the ask)."""
    ask = _f(leg.get("side_ask", leg.get("ask")))
    bid = _f(leg.get("side_bid", leg.get("bid")))
    if math.isnan(ask) or math.isnan(bid) or bid < ONE_SIDED_BID:
        return None
    return (ask + bid) / 2.0


def predicted_realized(ln_fair: float, n_legs: int) -> Tuple[float, float, bool]:
    """(realized multiplier, payout / fair ratio, inside fit range)."""
    markup = B0 + BN * n_legs + BL * ln_fair
    inside = ln_fair <= FIT_MAX_LN_FAIR and n_legs <= FIT_MAX_LEGS
    return math.exp(ln_fair - markup), math.exp(-markup), inside


def build_rung(legs: List[dict], target_realized: float, usage: Dict[Tuple[str, str], int],
               shared_cap: int = 2) -> dict:
    """K-R1..K-R4. Safest-first inside each family (switch family, never a tighter rung of the
    same player); add families safest-first until the predicted REALIZED multiplier reaches the
    target; stop. Return the plan with its predicted EV ratio."""
    best: Dict[str, dict] = {}
    for l in legs:
        key = (str(l.get("ticker")), str(l.get("side") or "yes"))
        if usage.get(key, 0) >= shared_cap:            # K-X1 (no model-edge exemption)
            continue
        fam = family(l)
        if fam not in best or _f(l.get("side_ask", l.get("ask"))) > _f(best[fam].get("side_ask", best[fam].get("ask"))):
            best[fam] = l
    ordered = sorted(best.values(), key=lambda l: -_f(l.get("side_ask", l.get("ask"))))
    chosen: List[dict] = []
    ln_fair = 0.0
    realized, ev, inside = 1.0, 1.0, True
    for l in ordered:
        chosen.append(l)
        ln_fair += -math.log(_f(l.get("side_ask", l.get("ask"))))
        realized, ev, inside = predicted_realized(ln_fair, len(chosen))
        if realized >= target_realized:
            break
    reached = realized >= target_realized
    for l in chosen if reached else []:
        key = (str(l.get("ticker")), str(l.get("side") or "yes"))
        usage[key] = usage.get(key, 0) + 1
    return {"target_realized_x": target_realized, "reached": reached, "legs": chosen,
            "n_legs": len(chosen), "fair_x": math.exp(ln_fair), "pred_realized_x": realized,
            "pred_payout_over_fair": ev, "inside_fit": inside,
            "p_win_if_calibrated": math.exp(-ln_fair),
            "decision": "BUILD" if reached else "SKIP_RUNG_NO_SUPPLY"}


def exposure_check(tickets: List[dict], *, leg_dollar_share: float = 0.40,
                   game_dollar_share: float = 0.60) -> List[str]:
    """K-X2/K-X3: dollars riding on one leg / one game across a wave."""
    total = sum(_f(t.get("stake"), 0.0) for t in tickets) or 1.0
    by_leg: Dict[str, float] = defaultdict(float)
    by_game: Dict[str, float] = defaultdict(float)
    for t in tickets:
        st = _f(t.get("stake"), 0.0)
        for tk in {str(l.get("ticker")) for l in t.get("legs", [])}:
            by_leg[tk] += st
        for g in {game_of(l.get("ticker")) for l in t.get("legs", [])}:
            by_game[g] += st
    out = ["K-X2_LEG %s %.0f%%" % (k, 100 * v / total) for k, v in by_leg.items() if v / total > leg_dollar_share]
    if len(tickets) > 1:
        out += ["K-X3_GAME %s %.0f%%" % (k, 100 * v / total) for k, v in by_game.items() if v / total > game_dollar_share]
    return out


def dabble_slip(cands: List[dict]) -> dict:
    """D-1..D-7. Each candidate: player, game/ev, side (less/more), q (Dabble no-vig), phase, tier."""
    ok = [c for c in cands if _f(c.get("q")) >= DABBLE_MIN_Q and str(c.get("phase", "pregame")) == "pregame"
          and str(c.get("tier", "")).upper() not in ("OUT", "DOUBTFUL")]
    ok.sort(key=lambda c: -_f(c.get("q")))
    chosen: List[dict] = []
    players, per_game, game_side = set(), defaultdict(int), {}
    for c in ok:
        g, pl, sd = str(c.get("game") or c.get("ev")), str(c.get("player")), str(c.get("side"))
        if pl in players or per_game[g] >= DABBLE_MAX_PER_GAME:
            continue
        if g in game_side and game_side[g] != sd:      # D-5 no Less/More mix in one game
            continue
        chosen.append(c)
        players.add(pl)
        per_game[g] += 1
        game_side.setdefault(g, sd)
        if len(chosen) == DABBLE_LEGS:
            break
    mean_q = sum(_f(c.get("q")) for c in chosen) / len(chosen) if chosen else 0.0
    p_all = math.exp(sum(math.log(_f(c.get("q"))) for c in chosen)) if chosen else 0.0
    status = "READY" if len(chosen) == DABBLE_LEGS and mean_q >= DABBLE_TARGET_MEAN_Q else (
        "BELOW_TARGET_MEAN_Q" if len(chosen) == DABBLE_LEGS else "SHORT_OF_16")
    return {"legs": chosen, "n": len(chosen), "mean_q": mean_q, "p_all16_indep": p_all, "status": status}


def shadow_leg_row(leg: Mapping[str, Any], reasons: List[str], as_of: str, path: str) -> dict:
    ask = _f(leg.get("side_ask", leg.get("ask")))
    bid = _f(leg.get("side_bid", leg.get("bid")))
    return {"schema": SCHEMA_LEG, "as_of_utc": as_of, "path": path, "ticker": leg.get("ticker"),
            "side": leg.get("side", "yes"), "sport": leg.get("sport") or leg.get("sp"),
            "kind": leg_kind(leg), "family": family(leg), "ask": ask,
            "bid": None if math.isnan(bid) else bid, "mid_anchor": mid_anchor(leg),
            "decision": "PASS" if not reasons else "BLOCK", "reasons": reasons,
            "p_leg": mid_anchor(leg) if not reasons else None, "outcome": None}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pool", required=True)
    ap.add_argument("--ladder", default="100,250")
    ap.add_argument("--stake", type=float, required=True, help="dollars per ticket")
    ap.add_argument("--as-of", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    with open(a.pool) as fh:
        pool = json.load(fh)
    legs = pool.get("legs", pool) if isinstance(pool, dict) else pool
    rows, passed = [], []
    for l in legs:
        r = leg_checks(l)
        rows.append(shadow_leg_row(l, r, a.as_of, "placer"))
        if not r:
            passed.append(l)
    usage: Dict[Tuple[str, str], int] = {}
    tickets = []
    for rung in sorted(float(x) for x in a.ladder.split(",")):
        plan = build_rung(passed, rung, usage)
        plan_row = {"schema": SCHEMA_TICKET, "as_of_utc": a.as_of, "rung": rung, "stake": a.stake,
                    **{k: v for k, v in plan.items() if k != "legs"},
                    "legs": [l.get("ticker") for l in plan["legs"]],
                    "families": sorted({family(l) for l in plan["legs"]}),
                    "ev_dollars_if_calibrated": a.stake * plan["pred_payout_over_fair"] if plan["reached"] else None}
        rows.append(plan_row)
        if plan["reached"]:
            tickets.append({"stake": a.stake, "legs": plan["legs"]})
    rows.append({"schema": SCHEMA_TICKET, "as_of_utc": a.as_of, "wave_exposure": exposure_check(tickets)})
    with open(a.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print("wrote %d rows to %s" % (len(rows), a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
