#!/usr/bin/env python3
"""CLA-726 leg-selection rules prototype (research only, UNEXECUTED in this runner).

Pure functions, no network, no database, no order placement.

    leg_action(leg)             -> gate action string (CLA-648/673/696/707 order + CLA-726 additions)
    build_kalshi_ticket(legs)   -> compliant ticket + rung verdict (RUNG_OK / RUNG_SHORT)
    build_dabble16(legs)        -> exactly 16 legs or SHORT (never padded)
    ticket_audit(ticket)        -> pre-bet audit record, schema cla726.leg_rules.v1

Input leg dict keys (pool format of data/prewarm_pool/latest_pool.json):
    ticker, game_key, sport, leg_type, side, protected, player (None for game lines),
    side_ask, side_bid, phase, verified_min_to_start (float minutes, CLA-649/673 clock)

Run the self-test with:  python3 -I leg_rules_726.py --selftest   (expect "PASS")
The expected values below were computed by hand and by the inline jq stages in README.md;
this file has not been run.
"""
from __future__ import annotations

import json
import math
import sys

CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAF", "MLB"}  # NCAAB is a core research sport but blocked on live tickets
PROT_FLOOR_ASK = 0.96       # CLA-296/696: keep 96c (LODO picks 0.95, held-out 58/59)
WIDTH_MAX = 0.045           # 4c inclusive, float-safe (CLA-328 trap)
FILLER_ASK = 0.98           # CLA-363/404: non-anchor 98c+ is multiplier waste
CORE_MID = 0.90             # floor on the MID, never the ask (CLA-696 3.1, CLA-726 U4)
BOOSTER_MID_LO = 0.85
MIN_LEAD_MIN = 2.0          # live rule (in-play block)
SHADOW_LEAD_MIN = 15.0      # CLA-726 U3 shadow lint only: 2-15 min legs -1.5 pp (NBA -4.8, 8 games)
PER_GAME_CAP = 3            # existing practice (pricing/variance, not accuracy: CLA-726 T8)

# Realized EV exponent beta = ln(hit/ask) / ln(1/ask), unique pregame non-NCAAB placed legs, Dec 1-25 (CLA-726 U2).
# EV factor of buying log-multiple L from a class is exp(beta * L).  Display/audit only.
BETA_TABLE = {
    ("prot_yes", "96+"): (1.00, 0.24, 44),
    ("prot_yes", "90-95"): (-1.00, 0.48, 201),
    ("prot_yes", "<90"): (-0.41, 0.25, 275),
    ("prop_yes_unprot", "90-94"): (-0.17, 0.26, 217),
    ("prop_yes_unprot", "85-89"): (0.00, 0.22, 172),
    ("prop_yes_unprot", "<85"): (-0.29, 0.32, 119),
    ("prop_no_ceiling", "98+"): (1.00, 0.25, 73),
    ("prop_no_ceiling", "95-97"): (-0.80, 0.67, 97),
    ("prop_no_ceiling", "90-94"): (0.02, 0.14, 834),
    ("prop_no_ceiling", "85-89"): (0.20, 0.10, 668),
    ("prop_no_ceiling", "<85"): (0.01, 0.14, 389),
    ("game_no", "90-94"): (0.66, 0.43, 36),
    ("game_no", "85-89"): (0.02, 0.37, 72),
    ("game_no", "<85"): (0.04, 0.25, 81),
}

OK_ACTIONS = {"ANCHOR_OK", "CORE_OK", "BOOSTER_OK"}


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def leg_class(leg: dict) -> str:
    lt = (leg.get("leg_type") or "").lower()
    side = (leg.get("side") or "yes").lower()
    is_prop = leg.get("player") not in (None, "", "GL") or any(k in lt for k in ("prot", "player", "prop"))
    if leg.get("protected") and side == "yes":
        return "prot_yes"
    if is_prop:
        return "prop_no_ceiling" if side == "no" else "prop_yes_unprot"
    return "game_no" if side == "no" else "game_yes"


def quote(leg: dict):
    a, b = _num(leg.get("side_ask")), _num(leg.get("side_bid"))
    if a is None or b is None:
        return None, None, None
    return a, (a + b) / 2.0, a - b


def leg_action(leg: dict) -> str:
    """First matching rule wins. Order: sport, NCAAB, clock, quote, unprotected YES, PROT floor,
    width, anchor, filler, booster, core, else BOOSTER_ONLY (never on a ticket)."""
    sport = (leg.get("sport") or "").upper()
    if sport == "NCAAB" or sport == "CBB":
        return "BLOCK_NCAAB"
    if sport not in CORE_SPORTS:
        return "BLOCK_SPORT"
    vm = _num(leg.get("verified_min_to_start"))
    if vm is None:
        return "BLOCK_NO_CLOCK"
    if vm < MIN_LEAD_MIN or (leg.get("phase") or "pregame") != "pregame":
        return "BLOCK_INPLAY"
    a, m, w = quote(leg)
    if a is None:
        return "BLOCK_NO_QUOTE"            # CLA-696 D5: checked before any price comparison
    cls = leg_class(leg)
    if cls == "prop_yes_unprot":
        return "BLOCK_UNPROT_YES"
    if cls == "prot_yes" and a < PROT_FLOOR_ASK:
        return "BLOCK_PROT_UNDER_96"
    if w > WIDTH_MAX:
        return "HOLD_WIDE"
    if cls == "prot_yes":
        return "ANCHOR_OK"
    if a >= FILLER_ASK:
        return "FILLER_98"
    if cls in ("game_no",) and BOOSTER_MID_LO <= m < CORE_MID:
        return "BOOSTER_OK"
    if m >= CORE_MID:
        return "CORE_OK"
    return "BOOSTER_ONLY"


def unit_key(leg: dict) -> str:
    """One leg per player (switch player, never a tighter rung) and one game line per game (D6)."""
    pl = leg.get("player")
    return f"{leg.get('game_key')}|{pl if pl not in (None, '', 'GL') else 'GL'}"


def shadow_tags(leg: dict) -> list:
    tags = []
    a, m, _ = quote(leg)
    vm = _num(leg.get("verified_min_to_start"))
    if vm is not None and MIN_LEAD_MIN <= vm < SHADOW_LEAD_MIN:
        tags.append("S726_LATE_2_15")
    if (leg.get("sport") or "").upper() == "NBA" and leg_class(leg) == "prop_no_ceiling" and a is not None and 0.85 <= a < 0.90:
        tags.append("S696_1")
    return tags


def build_kalshi_ticket(legs: list, target_posted_x: float, per_game_cap: int = PER_GAME_CAP) -> dict:
    ok = [l for l in legs if leg_action(l) in OK_ACTIONS]
    best = {}
    for l in ok:                       # per unit keep the lowest ask (largest multiplier) that passed the gate
        k = unit_key(l)
        if k not in best or quote(l)[0] < quote(best[k])[0]:
            best[k] = l
    chosen, per_game = [], {}
    for l in sorted(best.values(), key=lambda x: (-quote(x)[1], x.get("ticker") or "")):   # highest mid first
        g = l.get("game_key")
        if per_game.get(g, 0) >= per_game_cap:
            continue
        per_game[g] = per_game.get(g, 0) + 1
        chosen.append(l)
    ln_ask = sum(math.log(1.0 / quote(l)[0]) for l in chosen)
    ln_mid = sum(math.log(1.0 / quote(l)[1]) for l in chosen)
    posted = math.exp(ln_ask)
    return {
        "legs": chosen,
        "n_legs": len(chosen),
        "n_games": len(per_game),
        "n_anchor": sum(1 for l in chosen if leg_action(l) == "ANCHOR_OK"),
        "posted_x": posted,
        "mid_fair_x": math.exp(ln_mid),
        "p_all_mid": math.exp(-ln_mid),
        "exp_miss_mid": sum(1 - quote(l)[1] for l in chosen),
        "target_posted_x": target_posted_x,
        "rung_verdict": "RUNG_OK" if posted >= target_posted_x and any(leg_action(l) == "ANCHOR_OK" for l in chosen)
        else ("NO_PROTECTED_ANCHOR" if posted >= target_posted_x else "RUNG_SHORT"),
        "ln_gap": max(0.0, math.log(target_posted_x) - ln_ask),
    }


def build_dabble16(legs: list, per_game_cap: int = 2, mid_floor: float = CORE_MID) -> dict:
    """Exactly 16 legs or SHORT. p = Kalshi tight mid as proxy (Dabble board prices are not modelled)."""
    cand = [l for l in legs if leg_action(l) in OK_ACTIONS and quote(l)[1] >= min(mid_floor, BOOSTER_MID_LO if leg_action(l) == "BOOSTER_OK" else mid_floor)]
    seen_unit, per_game, out = set(), {}, []
    for l in sorted(cand, key=lambda x: (-quote(x)[1], x.get("ticker") or "")):
        k, g = unit_key(l), l.get("game_key")
        if k in seen_unit or per_game.get(g, 0) >= per_game_cap:
            continue
        seen_unit.add(k)
        per_game[g] = per_game.get(g, 0) + 1
        out.append(l)
        if len(out) == 16:
            break
    if len(out) < 16:
        return {"verdict": "SHORT", "n_legs": len(out), "legs": out}
    mids = [quote(l)[1] for l in out]
    p16 = math.exp(sum(math.log(p) for p in mids))
    return {"verdict": "OK16", "n_legs": 16, "legs": out, "exp_hits": sum(mids), "p16_mid": p16,
            "p15plus_mid": p16 * (1 + sum((1 - p) / p for p in mids))}


def ticket_audit(ticket: dict, label: str = "", t_submit: str = "") -> dict:
    acts = {}
    for l in ticket["legs"]:
        acts[leg_action(l)] = acts.get(leg_action(l), 0) + 1
    blocked = [l for l in ticket["legs"] if leg_action(l) not in OK_ACTIONS]
    return {
        "schema": "cla726.leg_rules.v1",
        "label": label,
        "t_submit": t_submit,
        "n_legs": ticket["n_legs"],
        "n_games": ticket["n_games"],
        "n_anchor": ticket["n_anchor"],
        "actions": acts,
        "posted_x": round(ticket["posted_x"], 2),
        "mid_fair_x": round(ticket["mid_fair_x"], 2),
        "p_all_mid": round(ticket["p_all_mid"], 4),
        "exp_miss_ok": round(ticket["exp_miss_mid"], 3),
        "exp_miss_blocked_at_ask": round(sum(1 - quote(l)[0] for l in blocked if quote(l)[0] is not None), 3),
        "target_posted_x": ticket["target_posted_x"],
        "rung_verdict": ticket["rung_verdict"],
        "ln_gap": round(ticket["ln_gap"], 3),
        "shadow_tags": sorted({t for l in ticket["legs"] for t in shadow_tags(l)}),
        "max_legs_per_game": max([sum(1 for x in ticket["legs"] if x.get("game_key") == g) for g in {l.get("game_key") for l in ticket["legs"]}] or [0]),
    }


def _leg(t, g, sp, lt, side, prot, pl, a, b, vm=300.0, ph="pregame"):
    return {"ticker": t, "game_key": g, "sport": sp, "leg_type": lt, "side": side, "protected": prot,
            "player": pl, "side_ask": a, "side_bid": b, "verified_min_to_start": vm, "phase": ph}


def _selftest() -> int:
    cases = [
        (_leg("A", "G1", "NBA", "prot_yes_floor", "yes", True, "P1", 0.96, 0.92), "ANCHOR_OK"),
        (_leg("B", "G1", "NBA", "prot_yes_floor", "yes", True, "P2", 0.95, 0.93), "BLOCK_PROT_UNDER_96"),
        (_leg("C", "G1", "NBA", "prot_yes_floor", "yes", True, "P3", 0.97, 0.90), "HOLD_WIDE"),
        (_leg("D", "G1", "NBA", "player_points", "yes", False, "P4", 0.93, 0.92), "BLOCK_UNPROT_YES"),
        (_leg("E", "G2", "NCAAB", "spread_no", "no", False, None, 0.95, 0.94), "BLOCK_NCAAB"),
        (_leg("F", "G3", "NHL", "spread_no", "no", False, None, 0.88, 0.86), "BOOSTER_OK"),
        (_leg("G", "G3", "NHL", "team_total_no", "no", False, None, 0.94, 0.93), "CORE_OK"),
        (_leg("H", "G3", "NHL", "team_total_yes", "yes", False, None, 0.88, 0.86), "BOOSTER_ONLY"),
        (_leg("I", "G4", "NFL", "spread_no", "no", False, None, 0.98, 0.97), "FILLER_98"),
        (_leg("J", "G4", "NFL", "spread_no", "no", False, None, None, 0.97), "BLOCK_NO_QUOTE"),
        (_leg("K", "G4", "NFL", "spread_no", "no", False, None, 0.93, 0.92, vm=1.0), "BLOCK_INPLAY"),
        (_leg("L", "G4", "NFL", "spread_no", "no", False, None, 0.93, 0.92, vm=None), "BLOCK_NO_CLOCK"),
        (_leg("M", "G5", "SOCCER", "spread_no", "no", False, None, 0.93, 0.92), "BLOCK_SPORT"),
        (_leg("N", "G4", "NFL", "spread_no", "no", False, None, 0.90, 0.88), "BOOSTER_OK"),   # ask 90 but mid 89: booster, not core
        (_leg("O", "G1", "NBA", "player_points", "no", False, "P5", 0.90, 0.88), "BOOSTER_ONLY"),  # player NO 85-89 mid: off tickets
    ]
    bad = [(l["ticker"], leg_action(l), want) for l, want in cases if leg_action(l) != want]
    pool = [c[0] for c in cases]
    tk = build_kalshi_ticket(pool, target_posted_x=220.0)
    # OK legs: A (G1|P1), F and G (both G3|GL -> keep the lower ask, F), N (G4|GL) -> units A, F, N = 3 legs.
    checks = [
        tk["n_legs"] == 3,
        tk["rung_verdict"] == "RUNG_SHORT",
        tk["n_anchor"] == 1,
        all(leg_action(l) in OK_ACTIONS for l in tk["legs"]),
        len({unit_key(l) for l in tk["legs"]}) == tk["n_legs"],
        build_dabble16(pool)["verdict"] == "SHORT",
    ]
    if bad or not all(checks):
        print("FAIL", bad, checks)
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        sys.exit(_selftest())
    data = json.load(open(sys.argv[1]))
    legs = data.get("legs", data) if isinstance(data, dict) else data
    tgt = float(sys.argv[2]) if len(sys.argv) > 2 else 220.0
    print(json.dumps(ticket_audit(build_kalshi_ticket(legs, tgt)), indent=1))
