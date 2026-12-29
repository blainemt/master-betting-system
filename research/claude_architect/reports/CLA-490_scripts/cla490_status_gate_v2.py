#!/usr/bin/env python3
"""CLA-490 status gate v2 (shadow only). NOT EXECUTED: python3 needed approval in the parallel runner.

Revises CLA-459's cla459_status_window_gate.py using the out-of-window evidence in the CLA-490 report:
  * K2 booster band -> tail-total NO only (game total or team total NO), 0.85 <= ask <= 0.99.
    Total-YES floors, spread NO/YES and moneylines are shadow (logged, never placed).
  * V4 (no game-line leg in a game with player legs) is dropped: it was contradicted before Dec 26.
  * V5 (one game-line leg per game) is kept, ranked among band-eligible legs only (fixes defect D5).
  * K5 per-game cap is an exposure flag (E1), not a hit-rate veto: it was price-matched null.
  * Shadow-gated legs are excluded from the posted multiple (fixes D13: status binding means they never go on the ticket).
  * Unknown scheduled start fails closed (fixes D9).
  * The posted multiple uses the ask product, matching the CLA-365 capacity haircuts (fixes D8); p_leg (the mid,
    or the ask when the bid is under 30c) is reported separately for calibration.
  * NCAAB legs are blocked (standing live exclusion).

Run where python3 is allowed:
    python3 -I cla490_status_gate_v2.py --selftest
    python3 -I cla490_status_gate_v2.py --legs legs.jsonl --status rule_status.json \
        --placed-at 2026-12-28T16:00:00-08:00 --rung 100 --out shadow.jsonl

Leg input fields: ticker, side, series, game, sport, ask, bid, start_utc, protected_series (bool), player_key.
"""
import argparse
import json
import math
from datetime import datetime

SCHEMA_LEG = "cla490.status_gate.leg.v2"
SCHEMA_TICKET = "cla490.status_gate.ticket.v2"

PROT_SECURE_ASK = 0.96
TAIL_NO_MIN_ASK = 0.85
TAIL_NO_MAX_ASK = 0.99
MAX_WIDTH_C = 5
EMPTY_BOOK_BID = 0.30
MAX_GAMELINE_PER_GAME = 1
EXPOSURE_CAP_PER_GAME = 6          # E1 flag only
WAVE_GAME_SHARE_FLAG = 0.25        # E2 flag only (computed by the wave wrapper)
CAPACITY_HAIRCUT = {100: 1.40, 250: 1.45, 500: 1.61, 1000: 1.53}
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}


def parse_t(s):
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def leg_class(leg):
    se = leg["series"].upper()
    side = leg["side"]
    if leg.get("protected_series"):
        return "prot_yes" if side == "yes" else "prot_no"
    if "SPREAD" in se or "WINMARGIN" in se:
        return "gl_spread_" + side
    if "TOTAL" in se:
        return "gl_total_" + side
    if se.endswith("GAME"):
        return "gl_ml_" + side
    return "prop_no" if side == "no" else "std_yes"


def is_gameline(cls):
    return cls.startswith("gl_")


def rule_for(cls):
    if cls == "prot_yes":
        return "G06_prot_secure_ask"
    if cls == "gl_total_no":
        return "K2b_tail_total_no"
    if is_gameline(cls):
        return "SHADOW_gameline_non_tail_no"
    return "STANDING_prop_rules"


def p_leg(ask, bid):
    """Leg probability: mid when the bid backs the book, else the ask (CLA-470 empty-book trap)."""
    if ask is None:
        return None
    if bid is None or bid < EMPTY_BOOK_BID:
        return ask
    return (ask + bid) / 2.0


def width_c(ask, bid):
    if ask is None or bid is None:
        return None
    return round((ask - bid) * 100)


def tail_no_eligible(leg, cls):
    a, b = leg.get("ask"), leg.get("bid")
    w = width_c(a, b)
    return (cls == "gl_total_no" and a is not None and TAIL_NO_MIN_ASK <= a <= TAIL_NO_MAX_ASK
            and w is not None and w <= MAX_WIDTH_C)


def gate_leg(leg, placed_at, status, gl_rank, game_count):
    cls = leg_class(leg)
    rid = rule_for(cls)
    st = status.get(rid, {"status": "untested", "verdict_t": None})
    vt = parse_t(st.get("verdict_t"))
    status_at = st["status"] if (vt is not None and vt <= placed_at) else "untested"
    a, b = leg.get("ask"), leg.get("bid")
    start = parse_t(leg.get("start_utc"))
    flags = []
    sport = (leg.get("sport") or "").lower()
    if sport not in CORE6:
        flags.append("V0_out_of_scope_sport")
    if sport in LIVE_EXCLUDED:
        flags.append("V0_ncaab_live_excluded")
    if cls == "std_yes":
        flags.append("V0_yes_prop_without_prot")
    if cls in ("prop_no", "prot_no"):
        flags.append("V0_player_no_ceiling_banned")
    if cls == "prot_yes" and (a is None or a < PROT_SECURE_ASK):
        flags.append("V1_prot_below_96c_or_unpriced")
    if is_gameline(cls):
        if cls != "gl_total_no":
            flags.append("S2_gameline_class_shadow_only")
        elif not tail_no_eligible(leg, cls):
            flags.append("V2_tail_no_outside_85_99c_or_wide_or_unpriced")
        elif gl_rank > MAX_GAMELINE_PER_GAME:
            flags.append("V5_second_tail_no_same_game")
    if start is None:
        flags.append("V6_start_unknown_fail_closed")
    elif placed_at >= start:
        flags.append("V6_in_game_leg")
    if status_at in ("untested", "rejected"):
        flags.append("S1_rule_status_" + status_at)
    if game_count > EXPOSURE_CAP_PER_GAME:
        flags.append("E1_game_over_exposure_cap")
    if any(f.startswith("V") for f in flags):
        gate = "block"
    elif any(f.startswith("S") for f in flags):
        gate = "shadow"
    else:
        gate = "allow"
    return {"schema": SCHEMA_LEG, "ticker": leg["ticker"], "side": leg["side"], "game": leg["game"],
            "sport": sport, "cls": cls, "ask": a, "bid": b, "width_c": width_c(a, b), "p_leg": p_leg(a, b),
            "rule_id": rid, "rule_status_at_placement": status_at,
            "in_game": bool(start is not None and placed_at >= start), "start_known": start is not None,
            "gl_rank": gl_rank, "game_leg_count": game_count, "flags": flags, "gate": gate}


def gate_ticket(legs, placed_at, status, rung):
    classes = [leg_class(l) for l in legs]
    # V5 rank among band-eligible tail NO legs only (defect D5 in CLA-459's gate)
    rank = {}
    by_game = {}
    for i, (l, c) in enumerate(zip(legs, classes)):
        if tail_no_eligible(l, c):
            by_game.setdefault(l["game"], []).append((-l["ask"], l["ticker"], i))
    for lst in by_game.values():
        for r, (_, _, i) in enumerate(sorted(lst), start=1):
            rank[i] = r
    counts = {}
    for l in legs:
        counts[l["game"]] = counts.get(l["game"], 0) + 1
    rows = [gate_leg(l, placed_at, status, rank.get(i, 0), counts[l["game"]]) for i, l in enumerate(legs)]
    allowed = [r for r in rows if r["gate"] == "allow"]
    ask_prod = math.prod(r["ask"] for r in allowed) if allowed else 0.0
    p_prod = math.prod(r["p_leg"] for r in allowed) if allowed else 0.0
    posted = (1.0 / ask_prod) if ask_prod > 0 else None
    need = rung * CAPACITY_HAIRCUT.get(rung, 1.5)
    decision = "PLACEABLE" if posted is not None and posted >= need else "SKIP_AND_REPORT"
    return rows, {"schema": SCHEMA_TICKET, "placed_at": placed_at.isoformat(), "rung": rung,
                  "n_in": len(legs), "n_allow": len(allowed),
                  "n_shadow": sum(r["gate"] == "shadow" for r in rows),
                  "n_block": sum(r["gate"] == "block" for r in rows),
                  "posted_mult_allow_ask": posted, "posted_needed": need,
                  "p_clean_allow": p_prod, "exp_misses_allow": sum(1 - r["p_leg"] for r in allowed),
                  "max_game_legs": max(counts.values()) if counts else 0,
                  "decision": decision, "never_relax_vetoes_to_fill": True}


def wave_flags(tickets_legs):
    """E2: game share of a wave's unique legs (tickets_legs = list of leg lists)."""
    uniq = {}
    for legs in tickets_legs:
        for l in legs:
            uniq[(l["ticker"], l["side"])] = l["game"]
    n = len(uniq) or 1
    share = {}
    for g in uniq.values():
        share[g] = share.get(g, 0) + 1 / n
    return {g: {"share": round(s, 4), "E2_wave_game_share_over_25pct": s > WAVE_GAME_SHARE_FLAG}
            for g, s in share.items()}


def selftest():
    t = parse_t("2026-12-28T16:00:00-08:00")
    s0 = "2026-12-29T03:30:00+00:00"   # 7:30 PM PT, pregame
    legs = [
        {"ticker": "KXNBAPTSPROT-G1-A-10", "side": "yes", "series": "KXNBAPTSPROT", "game": "G1", "sport": "nba",
         "ask": 0.97, "bid": 0.96, "start_utc": s0, "protected_series": True, "player_key": "A"},
        {"ticker": "KXNBAPTSPROT-G1-B-5", "side": "yes", "series": "KXNBAPTSPROT", "game": "G1", "sport": "nba",
         "ask": 0.90, "bid": 0.88, "start_utc": s0, "protected_series": True, "player_key": "B"},
        {"ticker": "KXNBATOTAL-G1-251", "side": "no", "series": "KXNBATOTAL", "game": "G1", "sport": "nba",
         "ask": 0.87, "bid": 0.85, "start_utc": s0, "protected_series": False, "player_key": None},
        {"ticker": "KXNBATOTAL-G1-255", "side": "no", "series": "KXNBATOTAL", "game": "G1", "sport": "nba",
         "ask": 0.995, "bid": 0.99, "start_utc": s0, "protected_series": False, "player_key": None},
        {"ticker": "KXNBATOTAL-G1-246", "side": "no", "series": "KXNBATOTAL", "game": "G1", "sport": "nba",
         "ask": 0.86, "bid": 0.84, "start_utc": s0, "protected_series": False, "player_key": None},
        {"ticker": "KXNBATOTAL-G2-200", "side": "yes", "series": "KXNBATOTAL", "game": "G2", "sport": "nba",
         "ask": 0.93, "bid": 0.92, "start_utc": s0, "protected_series": False, "player_key": None},
        {"ticker": "KXNHLSPREAD-G3-LA3", "side": "no", "series": "KXNHLSPREAD", "game": "G3", "sport": "nhl",
         "ask": 0.92, "bid": 0.91, "start_utc": None, "protected_series": False, "player_key": None},
        {"ticker": "KXNCAAMBTOTAL-G4-170", "side": "no", "series": "KXNCAAMBTOTAL", "game": "G4", "sport": "ncaab",
         "ask": 0.92, "bid": 0.91, "start_utc": s0, "protected_series": False, "player_key": None},
    ]
    status = {"G06_prot_secure_ask": {"status": "verdict_supported", "verdict_t": "2026-12-27T01:35:00-08:00"},
              "K2b_tail_total_no": {"status": "verdict_conditional", "verdict_t": "2026-12-28T00:00:00-08:00"}}
    rows, tk = gate_ticket(legs, t, status, 100)
    g = {r["ticker"]: r for r in rows}
    assert g["KXNBAPTSPROT-G1-A-10"]["gate"] == "allow", g["KXNBAPTSPROT-G1-A-10"]
    assert g["KXNBAPTSPROT-G1-B-5"]["gate"] == "block"
    # 0.995 is out of band; the 0.87 leg must rank 1 among eligible legs, not 2 (D5 fix)
    assert g["KXNBATOTAL-G1-255"]["gate"] == "block"
    assert g["KXNBATOTAL-G1-251"]["gl_rank"] == 1 and g["KXNBATOTAL-G1-251"]["gate"] == "allow"
    assert "V5_second_tail_no_same_game" in g["KXNBATOTAL-G1-246"]["flags"]
    # tail NO in a game with player legs is allowed (V4 dropped)
    assert not any(f.startswith("V4") for f in g["KXNBATOTAL-G1-251"]["flags"])
    assert g["KXNBATOTAL-G2-200"]["gate"] == "shadow"   # total YES floor is shadow only
    assert "V6_start_unknown_fail_closed" in g["KXNHLSPREAD-G3-LA3"]["flags"]
    assert "V0_ncaab_live_excluded" in g["KXNCAAMBTOTAL-G4-170"]["flags"]
    assert tk["n_allow"] == 2 and tk["decision"] == "SKIP_AND_REPORT"
    assert abs(tk["posted_mult_allow_ask"] - 1 / (0.97 * 0.87)) < 1e-9
    w = wave_flags([legs, legs[:3]])
    assert w["G1"]["E2_wave_game_share_over_25pct"] is True
    print("selftest ok", json.dumps(tk))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs")
    ap.add_argument("--status")
    ap.add_argument("--placed-at")
    ap.add_argument("--rung", type=int, default=100)
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    with open(a.legs) as f:
        legs = [json.loads(x) for x in f if x.strip()]
    with open(a.status) as f:
        status = json.load(f)
    rows, tk = gate_ticket(legs, parse_t(a.placed_at), status, a.rung)
    with open(a.out, "w") as f:
        for r in rows + [tk]:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
