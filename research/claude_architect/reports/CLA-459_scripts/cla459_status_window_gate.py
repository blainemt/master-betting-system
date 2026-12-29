#!/usr/bin/env python3
"""CLA-459 status-window gate (shadow only). NOT EXECUTED in the parallel runner.

Reads a candidate ticket (list of legs) plus a rule-status table and writes one
shadow row per leg and one per ticket. It never places, quotes or edits anything.

Run (on a machine where python3 is allowed):
    python3 -I cla459_status_window_gate.py --legs legs.jsonl --status rule_status.json \
        --placed-at 2026-12-26T18:50:00-08:00 --rung 500 --out shadow.jsonl
    python3 -I cla459_status_window_gate.py --selftest

Leg input fields: ticker, side, series, game, sport, ask (float or null), mid (float or null),
                  start_utc (ISO string or null), protected_series (bool), player_key (str or null).
Rule-status input: {"rule_id": {"status": "verdict_supported|verdict_conditional|untested|rejected",
                                 "verdict_t": ISO or null}}
"""
import argparse
import json
import math
from datetime import datetime

GAME_LINE_TOKENS = ("GAME", "SPREAD", "TOTAL", "WINMARGIN")
PROT_SECURE_ASK = 0.96          # standing evidence rule (CLA-296/359/452)
BOOSTER_MIN_ASK = 0.90          # this report, section 4 (85c-90c failed on Dec 26 post window)
BOOSTER_MAX_ASK = 0.99
MAX_GAMELINE_PER_GAME = 1       # GB-145 practical rule, section 3
CAPACITY_HAIRCUT = {100: 1.40, 250: 1.45, 500: 1.61, 1000: 1.53}  # CLA-365 posted/target ratios


def leg_class(leg):
    se = leg["series"]
    if leg.get("protected_series") and leg["side"] == "yes":
        return "prot_yes"
    if any(t in se for t in GAME_LINE_TOKENS):
        if "GAME" in se and "SPREAD" not in se and "TOTAL" not in se:
            return "gl_ml"
        return "gl_tail_" + leg["side"]
    return "prop_no" if leg["side"] == "no" else "std_yes"


def rule_for(cls):
    return {"prot_yes": "G06_prot_secure_ask",
            "gl_tail_no": "G13_booster_independent_tail",
            "gl_tail_yes": "G13_booster_independent_tail",
            "gl_ml": "G13_booster_independent_tail",
            "prop_no": "STANDING_no_player_no_ceiling",
            "std_yes": "STANDING_prot_on_yes_props"}[cls]


def parse_t(s):
    return datetime.fromisoformat(s) if s else None


def gate_leg(leg, placed_at, status, prot_games, gl_rank):
    cls = leg_class(leg)
    rid = rule_for(cls)
    st = status.get(rid, {"status": "untested", "verdict_t": None})
    vt = parse_t(st.get("verdict_t"))
    status_at_placement = st["status"] if (vt is not None and vt <= placed_at) else "untested"
    a = leg.get("ask")
    start = parse_t(leg.get("start_utc"))
    in_game = bool(start and placed_at >= start)
    flags = []
    if cls == "prot_yes" and (a is None or a < PROT_SECURE_ASK):
        flags.append("V1_prot_below_96c_or_unpriced")
    if cls == "std_yes":
        flags.append("V0_yes_prop_without_prot")
    if cls == "prop_no":
        flags.append("V0_player_no_ceiling_banned")
    if cls.startswith("gl"):
        if cls == "gl_ml":
            flags.append("V2_moneyline_not_a_tail")
        if a is None:
            flags.append("V3_unpriced_gameline")
        elif not (BOOSTER_MIN_ASK <= a <= BOOSTER_MAX_ASK):
            flags.append("V2_gameline_outside_90_99c")
        if leg["game"] in prot_games:
            flags.append("V4_gameline_same_game_as_player_leg")
        if gl_rank > MAX_GAMELINE_PER_GAME:
            flags.append("V5_second_gameline_same_game")
    if in_game:
        flags.append("V6_in_game_leg_unvalidated")
    if status_at_placement in ("untested", "rejected"):
        flags.append("S1_rule_status_" + status_at_placement)
    gate = "block" if any(f.startswith("V") for f in flags) else ("shadow" if flags else "allow")
    return {"schema": "cla459.status_window.leg.v1", "ticker": leg["ticker"], "side": leg["side"],
            "game": leg["game"], "cls": cls, "ask": a, "p_leg": (min(a, leg["mid"]) if a is not None and leg.get("mid") is not None else a),
            "rule_id": rid, "rule_status_at_placement": status_at_placement, "in_game": in_game,
            "flags": flags, "gate": gate}


def gate_ticket(legs, placed_at, status, rung):
    prot_games = {l["game"] for l in legs if l.get("player_key")}  # games carrying any player leg
    # rank game-line legs within each game by ask, highest first
    rank = {}
    by_game = {}
    for i, l in enumerate(legs):
        if leg_class(l).startswith("gl"):
            by_game.setdefault(l["game"], []).append((-(l.get("ask") or 0.0), i))
    for g, lst in by_game.items():
        for r, (_, i) in enumerate(sorted(lst), start=1):
            rank[i] = r
    rows = [gate_leg(l, placed_at, status, prot_games, rank.get(i, 0)) for i, l in enumerate(legs)]
    kept = [r for r in rows if r["gate"] != "block"]
    p_clean = math.prod(r["p_leg"] for r in kept if r["p_leg"] is not None) if kept else 0.0
    posted = (1.0 / p_clean) if p_clean > 0 else None
    need = rung * CAPACITY_HAIRCUT.get(rung, 1.5)
    decision = "PLACEABLE" if posted is not None and posted >= need else "SKIP_AND_REPORT"
    return rows, {"schema": "cla459.status_window.ticket.v1", "placed_at": placed_at.isoformat(),
                  "rung": rung, "n_in": len(legs), "n_kept": len(kept),
                  "n_block": len(rows) - len(kept), "posted_mult_kept": posted,
                  "posted_needed": need, "p_clean_kept": p_clean, "decision": decision,
                  "never_relax_vetoes_to_fill": True}


def selftest():
    t = parse_t("2026-12-26T18:50:00-08:00")
    legs = [
        {"ticker": "KXNBAPTSPROT-X-A-10", "side": "yes", "series": "KXNBAPTSPROT", "game": "G1", "sport": "nba",
         "ask": 0.84, "mid": 0.83, "start_utc": "2026-12-27T03:30:00+00:00", "protected_series": True, "player_key": "A"},
        {"ticker": "KXNBAPTSPROT-X-B-5", "side": "yes", "series": "KXNBAPTSPROT", "game": "G1", "sport": "nba",
         "ask": 0.97, "mid": 0.965, "start_utc": "2026-12-27T03:30:00+00:00", "protected_series": True, "player_key": "B"},
        {"ticker": "KXNHLTOTAL-G2-10", "side": "no", "series": "KXNHLTOTAL", "game": "G2", "sport": "nhl",
         "ask": 0.92, "mid": 0.915, "start_utc": "2026-12-27T03:00:00+00:00", "protected_series": False, "player_key": None},
        {"ticker": "KXNHLTOTAL-G2-6", "side": "no", "series": "KXNHLTOTAL", "game": "G2", "sport": "nhl",
         "ask": 0.81, "mid": 0.80, "start_utc": "2026-12-27T03:00:00+00:00", "protected_series": False, "player_key": None},
        {"ticker": "KXNHLGAME-G3-VGK", "side": "yes", "series": "KXNHLGAME", "game": "G3", "sport": "nhl",
         "ask": 0.76, "mid": 0.75, "start_utc": "2026-12-27T00:00:00+00:00", "protected_series": False, "player_key": None},
    ]
    status = {"G06_prot_secure_ask": {"status": "verdict_conditional", "verdict_t": "2026-12-27T01:35:00-08:00"},
              "G13_booster_independent_tail": {"status": "verdict_conditional", "verdict_t": "2026-12-26T17:49:00-08:00"}}
    rows, tk = gate_ticket(legs, t, status, 100)
    g = {r["ticker"]: r for r in rows}
    assert g["KXNBAPTSPROT-X-A-10"]["gate"] == "block"
    assert "S1_rule_status_untested" in g["KXNBAPTSPROT-X-B-5"]["flags"]
    assert g["KXNBAPTSPROT-X-B-5"]["gate"] == "shadow"
    assert g["KXNHLTOTAL-G2-10"]["gate"] == "allow"
    assert "V2_gameline_outside_90_99c" in g["KXNHLTOTAL-G2-6"]["flags"]
    assert "V5_second_gameline_same_game" in g["KXNHLTOTAL-G2-6"]["flags"]
    assert "V6_in_game_leg_unvalidated" in g["KXNHLGAME-G3-VGK"]["flags"]
    assert tk["decision"] == "SKIP_AND_REPORT"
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
    legs = [json.loads(x) for x in open(a.legs) if x.strip()]
    status = json.load(open(a.status))
    rows, tk = gate_ticket(legs, parse_t(a.placed_at), status, a.rung)
    with open(a.out, "w") as f:
        for r in rows + [tk]:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
