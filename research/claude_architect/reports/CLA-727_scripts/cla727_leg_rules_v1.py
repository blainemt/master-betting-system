"""CLA-727 leg-selection rules v1 -- SHADOW PROTOTYPE, NOT EXECUTED.

Research/spec only. Stdlib only. No network, no order path, no RFQ path, no DB access.
Reads a pool dict already loaded by the caller (shape of data/prewarm_pool/latest_pool.json)
and returns shadow rows. It never changes a leg probability: p = mid (CLA-697 G11).

Nothing here may be wired into fast_parlay_placer.py, prewarm_pool.py or any live path
without Blaine's explicit sign-off (Dec 27 research-only hold).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

RULESET = "cla727.leg_rules.v1"

# --- thresholds (Section 6 of the report) ---------------------------------------
PROT_MIN_MID = 0.96          # K2: *PROT YES floor
PROT_MAX_WIDTH = 0.05
CEIL_MIN_MID = 0.85          # K3: NO ceiling, pregame (below 85c = "trap" per standing order)
CEIL_MIN_MID_LIVE = 0.90     # K10: in play, 80-90 band banned (CLA-697 T3, CLA-641)
BOOST_MIN_MID = 0.90         # K4: tail-total / team-total / alt-spread booster
BOOST_MAX_WIDTH = 0.03
BOOST_MAX_SHARP_GAP = 0.03   # |sharp_p - mid|
MAX_LEGS_PER_PLAYER = 1      # K5
MAX_BOOSTERS_PER_GAME = 1    # K4
MAX_GAME_SHARE = 0.25        # K7 (exposure only)
MAX_CONTRACT_RUNGS = 3       # K6 (exposure only, per ladder)
DABBLE_LEGS = 16             # D1
DABBLE_MIN_Q = 0.85          # D2 hard floor on Dabble no-vig
DABBLE_TARGET_MEAN_Q = 0.92  # D2 target

PROP_TYPES = {"prot_yes_floor", "prop_ceiling_no", "std_prop_yes"}
BOOST_TYPES = {"tail_total_no", "team_total_no", "team_total_yes", "spread_no", "total_no"}
EXCLUDED_SPORTS = {"NCAAB"}  # standing order: no CBB legs on live tickets


def mid(leg):
    b, a = leg.get("side_bid"), leg.get("side_ask")
    if b is None or a is None:
        return None
    return (b + a) / 2.0


def width(leg):
    b, a = leg.get("side_bid"), leg.get("side_ask")
    if b is None or a is None:
        return None
    return a - b


def leg_vetoes(leg, slate_date_token, phase="pregame"):
    """Return (veto_codes, tags). Probability is never touched."""
    v, tags = [], []
    m, w = mid(leg), width(leg)
    lt = leg.get("leg_type")
    sport = (leg.get("sport") or "").upper()
    if sport in EXCLUDED_SPORTS:
        v.append("K8_ncaab_excluded")
    if m is None:
        v.append("K0_no_two_sided_quote")
        return v, tags
    if slate_date_token and slate_date_token not in (leg.get("ticker") or ""):
        v.append("K0_wrong_slate_date")
    if lt in PROP_TYPES and leg.get("side") == "yes" and not leg.get("protected"):
        v.append("K1_yes_prop_without_PROT")
    if lt == "prot_yes_floor":
        if m < PROT_MIN_MID:
            v.append("K2_prot_mid_below_96")
        if w is not None and w > PROT_MAX_WIDTH + 1e-9:
            v.append("K2_prot_width_over_5c")
        if leg.get("injury_status") is None:
            v.append("K2_injury_not_checked")   # switch players (CLA-697 A3)
    if lt == "prop_ceiling_no":
        if m < CEIL_MIN_MID:
            v.append("K3_ceiling_mid_below_85")
    if lt in BOOST_TYPES:
        sp = leg.get("best_p")
        if m < BOOST_MIN_MID:
            v.append("K4_booster_mid_below_90")
        if w is not None and w > BOOST_MAX_WIDTH + 1e-9:
            v.append("K4_booster_width_over_3c")
        if sp is None:
            v.append("K4_no_sharp_evidence")     # CLA-697 A1: sharp_p is the evidence
        elif abs(sp - m) > BOOST_MAX_SHARP_GAP:
            v.append("K4_sharp_mid_gap_over_3pp")
        if sport == "NHL":
            tags.append("G6_wait_for_goalies")
    if phase == "live" and lt == "prop_ceiling_no" and m < CEIL_MIN_MID_LIVE:
        v.append("K10_live_ceiling_below_90")
    return v, tags


def assemble_ticket(legs, n_target, used_rungs=None):
    """Greedy by mid, enforcing K5 (one leg per player), K4 (one booster per game),
    K6 (contract reuse across rungs) and K7 (game share). Ceiling rule: when a player's
    safest rung is blocked by a cap, the next candidate is a DIFFERENT player; we never
    fall back to a tighter rung on the same player."""
    used_rungs = used_rungs if used_rungs is not None else Counter()
    out, players, boost_games, games = [], set(), Counter(), Counter()
    blocked_players = set()
    for leg in sorted(legs, key=lambda x: -(mid(x) or 0)):
        if len(out) >= n_target:
            break
        tk = leg["ticker"] + "|" + leg.get("side", "yes")
        pl = leg.get("player")
        g = leg.get("game_key")
        if pl and (pl in players or pl in blocked_players):
            continue                                   # K5 + ceiling rule
        if used_rungs[tk] >= MAX_CONTRACT_RUNGS:
            if pl:
                blocked_players.add(pl)                # safer rung capped -> switch player
            continue
        if leg.get("leg_type") in BOOST_TYPES and boost_games[g] >= MAX_BOOSTERS_PER_GAME:
            continue
        if (games[g] + 1) > max(2, math.floor(MAX_GAME_SHARE * n_target)):
            continue
        out.append(leg)
        if pl:
            players.add(pl)
        if leg.get("leg_type") in BOOST_TYPES:
            boost_games[g] += 1
        games[g] += 1
    for leg in out:
        used_rungs[leg["ticker"] + "|" + leg.get("side", "yes")] += 1
    return out


def fair_multiplier(legs):
    prod = 1.0
    for leg in legs:
        prod *= mid(leg)
    return 1.0 / prod if prod > 0 else float("inf")


def shadow_rows(pool, slate_date_token, rung_targets):
    """rung_targets: {rung_label: n_legs}. Returns shadow rows; places nothing."""
    legs = pool.get("legs", [])
    eligible, rows = [], []
    for leg in legs:
        v, tags = leg_vetoes(leg, slate_date_token)
        rows.append({"ruleset": RULESET, "kind": "leg", "ticker": leg.get("ticker"),
                     "side": leg.get("side"), "leg_type": leg.get("leg_type"),
                     "sport": leg.get("sport"), "player": leg.get("player"),
                     "game_key": leg.get("game_key"), "mid": mid(leg), "width": width(leg),
                     "sharp_p": leg.get("best_p"), "model_p": leg.get("model_p"),
                     "vetoes": v, "tags": tags, "eligible": not v, "p_used": mid(leg)})
        if not v:
            eligible.append(leg)
    used = Counter()
    for rung, n in sorted(rung_targets.items(), key=lambda kv: kv[1]):
        t = assemble_ticket(eligible, n, used)
        rows.append({"ruleset": RULESET, "kind": "ticket", "rung": rung, "n_target": n,
                     "n_legs": len(t), "filled": len(t) == n,
                     "fair_multiplier": fair_multiplier(t) if t else None,
                     "p_all_hit_at_mid": (1.0 / fair_multiplier(t)) if t else None,
                     "max_game_share": (max(Counter(l.get("game_key") for l in t).values()) / len(t)) if t else None,
                     "legs": [l["ticker"] + "|" + l.get("side", "yes") for l in t],
                     "protected_picks": True})
    return rows


def dabble_check(slip_legs):
    """slip_legs: list of {player, event, q}. Returns audit dict; Blaine places Dabble himself."""
    qs = [l["q"] for l in slip_legs if l.get("q") is not None]
    per_player = Counter(l.get("player") for l in slip_legs)
    per_event = Counter(l.get("event") for l in slip_legs)
    p16 = math.prod(qs) if len(qs) == len(slip_legs) else None
    return {"ruleset": RULESET, "kind": "dabble",
            "n_legs": len(slip_legs), "is_16": len(slip_legs) == DABBLE_LEGS,
            "min_q": min(qs) if qs else None, "mean_q": (sum(qs) / len(qs)) if qs else None,
            "p16_at_q": p16,
            "vetoes": (["D1_not_16"] if len(slip_legs) != DABBLE_LEGS else [])
                      + (["D2_leg_below_85"] if qs and min(qs) < DABBLE_MIN_Q else [])
                      + (["D3_player_twice"] if per_player and max(per_player.values()) > 1 else [])
                      + (["D3_event_over_3"] if per_event and max(per_event.values()) > 3 else []),
            "target_mean_met": bool(qs) and (sum(qs) / len(qs)) >= DABBLE_TARGET_MEAN_Q}


if __name__ == "__main__":
    # Synthetic self-checks only (not run in the research runner).
    pool = {"legs": [
        {"ticker": "KXNBAASTPROT-26DEC28AAA-P1-4", "side": "yes", "leg_type": "prot_yes_floor", "protected": True,
         "sport": "NBA", "player": "P1", "game_key": "G1", "side_bid": 0.95, "side_ask": 0.99,
         "injury_status": "Not listed", "model_p": 0.94},
        {"ticker": "KXNBAREBPROT-26DEC28AAA-P1-6", "side": "yes", "leg_type": "prot_yes_floor", "protected": True,
         "sport": "NBA", "player": "P1", "game_key": "G1", "side_bid": 0.96, "side_ask": 0.98,
         "injury_status": "Not listed", "model_p": 0.95},
        {"ticker": "KXNBAPTSPROT-26DEC28AAA-P2-10", "side": "yes", "leg_type": "prot_yes_floor", "protected": True,
         "sport": "NBA", "player": "P2", "game_key": "G1", "side_bid": 0.86, "side_ask": 0.90,
         "injury_status": "Not listed", "model_p": 0.90},
        {"ticker": "KXNBASPREAD-26DEC28AAA-X17", "side": "no", "leg_type": "spread_no", "protected": False,
         "sport": "NBA", "game_key": "G1", "side_bid": 0.97, "side_ask": 0.98, "best_p": 0.983},
        {"ticker": "KXNCAAMBSPREAD-26DEC28BBB-Y20", "side": "no", "leg_type": "spread_no", "protected": False,
         "sport": "NCAAB", "game_key": "G2", "side_bid": 0.97, "side_ask": 0.98, "best_p": 0.98},
    ]}
    rows = shadow_rows(pool, "26DEC28", {"r1": 3})
    by_t = {r["ticker"]: r for r in rows if r["kind"] == "leg"}
    assert by_t["KXNBAPTSPROT-26DEC28AAA-P2-10"]["vetoes"] == ["K2_prot_mid_below_96"]
    assert "K8_ncaab_excluded" in by_t["KXNCAAMBSPREAD-26DEC28BBB-Y20"]["vetoes"]
    tix = [r for r in rows if r["kind"] == "ticket"][0]
    assert tix["n_legs"] == 2 and not tix["filled"]          # P1 once (K5), booster once
    d = dabble_check([{"player": f"p{i}", "event": f"e{i // 3}", "q": 0.93} for i in range(16)])
    assert d["is_16"] and not d["vetoes"] and d["target_mean_met"]
    print("self-checks passed")
