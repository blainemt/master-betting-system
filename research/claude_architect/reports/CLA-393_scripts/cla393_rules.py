"""CLA-393 leg-selection rules v2: unexecuted reference port (python3 was refused in this runner).

Research/shadow only. This module never places orders, never sends RFQs and never reads a database.
Input legs are plain dicts built from pre-bet quotes captured at most 10 minutes before build time.

Leg dict keys:
    ticker, side ('yes'|'no'), sport ('nba','nfl','nhl','ncaab','ncaaf','mlb', ...),
    series (Kalshi series ticker), kind ('player'|'team'), cls (e.g. 'PROP_CEILING_NO',
    'PROT_YES', 'TAIL_NO', 'TOTAL_YES', 'TEAM_YES'), a (ask), b (bid), quote_ts, start_ts
    (epoch seconds), game, player_key (None for team legs), ladder_key, rung_rank
    (0 = safest rung of its ladder).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

LIVE_SPORTS = {"nba", "nfl", "nhl", "ncaaf", "mlb"}          # NCAAB is research-only
CORE_SPORTS = LIVE_SPORTS | {"ncaab"}
POSTED_NEED = {"100X": 118.0, "250X": 404.0, "500X": 2105.0}  # 1000X: above the cap
PROT_WEAK_SERIES = ("PTS", "PRA", "AST")                       # CLA-393 lead, shadow flag only


def mid_width(leg):
    return (leg["a"] + leg["b"]) / 2.0, leg["a"] - leg["b"]


def leg_status(leg, floor=0.85, venue="kalshi"):
    """Return (status, reason, flags). Status: BLOCK | VETO | SOFT | ADMIT_ANCHOR | ADMIT | ADMIT_LOW."""
    flags = []
    sport = leg["sport"]
    if sport not in CORE_SPORTS:
        return "BLOCK", "OUT_OF_SCOPE", flags
    if sport == "ncaab":
        return "BLOCK", "NCAAB_LIVE_EXCLUDED", flags
    is_player_yes = leg["kind"] == "player" and leg["side"] == "yes"
    is_prot = leg["series"].endswith("PROT")
    if is_player_yes and not is_prot:
        return "BLOCK", "PROT_REQUIRED", flags
    if leg["quote_ts"] > leg["start_ts"] - 300:
        return "BLOCK", "NOT_PREGAME", flags
    if leg["a"] is None or leg["b"] is None:
        return "VETO", "NO_QUOTE", flags
    mid, width = mid_width(leg)
    if width > 0.05 + 1e-9:
        return "VETO", "WIDE_QUOTE", flags                       # V1, both venues
    if mid < floor - 1e-9:
        return "VETO", "BELOW_FLOOR", flags                      # V3
    if is_player_yes and is_prot and any(s in leg["series"] for s in PROT_WEAK_SERIES):
        flags.append("PROT_PTS_PRA_AST")
    if venue == "dabble":
        if mid < 0.95 - 1e-9:
            return "VETO", "DABBLE_FLOOR", flags
        return "ADMIT", "DABBLE", flags                          # V2/V4/V5 are price rules: not applied
    if leg["a"] >= 0.98 - 1e-9:
        return "VETO", "NEAR_CERTAIN", flags                     # V2
    if is_player_yes and is_prot:
        if leg["a"] < 0.96 - 1e-9:
            return "VETO", "PROT_UNDER_96", flags                # V5
        if width <= 0.02 + 1e-9:
            return "ADMIT_ANCHOR", "PROT_96_97", flags
        return "SOFT", "PROT_SOFT_QUOTE", flags
    if width > 0.03 + 1e-9:
        return "SOFT", "SOFT_QUOTE", flags                       # V4: last filler only
    if leg["a"] <= 0.94 + 1e-9:
        return "ADMIT", "T1", flags
    return "ADMIT_LOW", "T2", flags


def kappa(leg):
    mid, _ = mid_width(leg)
    return math.log(leg["a"]) / math.log(mid)


def build_rung(legs, rung, used_counts, n_tickets, floor=0.85, anchor_cap=3, max_game_cap=3,
               player_share=0.60, leg_share=0.50):
    """Greedy kappa-ranked builder under I1-I6. Returns (ticket_legs, code)."""
    if rung not in POSTED_NEED:
        return None, "RUNG_INFEASIBLE"
    target = math.log(POSTED_NEED[rung])
    graded = [(l, leg_status(l, floor)) for l in legs]
    tier_order = {"ADMIT_ANCHOR": 0, "ADMIT": 1, "ADMIT_LOW": 2, "SOFT": 3}
    pool = [(l, s) for l, s in graded if s[0] in tier_order]
    pool.sort(key=lambda ls: (tier_order[ls[1][0]], -kappa(ls[0])))
    leg_cap = math.ceil(leg_share * n_tickets)
    player_cap = math.ceil(player_share * n_tickets)
    used_player = used_counts.get("_player", {})
    ticket, players, ladders, games = [], set(), set(), Counter()
    anchors = soft = 0
    logm = 0.0
    # I4 build order: (tier, game cap for this step). T2 enters only in new games, after
    # second-leg T1 and before third-leg T1; at most one SOFT filler last.
    steps = [("ADMIT_ANCHOR", 1), ("ADMIT", 1), ("ADMIT", 2), ("ADMIT_LOW", 1),
             ("ADMIT", max_game_cap), ("SOFT", max_game_cap)]
    for step_tier, cap in steps:
        cap = min(cap, max_game_cap)                             # small tickets: max_game_cap=1
        for l, (st, _, _) in pool:
            if logm >= target:
                break
            if st != step_tier:
                continue
            key = l["player_key"] or l["ticker"]
            if l in ticket or key in players or l["ladder_key"] in ladders:
                continue                                         # I1, I2
            if games[l["game"]] >= cap:
                continue                                         # I3
            if used_counts.get(l["ticker"], 0) >= leg_cap:
                continue                                         # I5 leg share; I6: no tighter rung
            if l["player_key"] and used_player.get(l["player_key"], 0) >= player_cap:
                continue                                         # I5 player share
            if l.get("rung_rank", 0) != 0:
                continue                                         # I6: only the safest rung is eligible
            if st == "ADMIT_ANCHOR" and anchors >= anchor_cap:
                continue
            if st == "SOFT" and soft >= 1:
                continue
            ticket.append(l)
            players.add(key)
            ladders.add(l["ladder_key"])
            games[l["game"]] += 1
            anchors += st == "ADMIT_ANCHOR"
            soft += st == "SOFT"
            logm += math.log(1.0 / l["a"])
    if logm < target:
        return None, "CAPACITY_SHORT"
    r_hat = math.prod(mid_width(l)[0] / l["a"] for l in ticket)
    if math.log(r_hat) / target < -0.14:
        return None, "DRAG_BUDGET"
    return ticket, "OK"


def dabble_p(mid):
    """Shadow calibrated probability for Dabble ranking (CLA-393 Table 7 lead, not promoted)."""
    return min(mid, 0.955)


def pick_dabble16(legs, max_per_game=2):
    graded = [l for l in legs if leg_status(l, floor=0.95, venue="dabble")[0] == "ADMIT"]
    graded.sort(key=lambda l: (-dabble_p(mid_width(l)[0]), mid_width(l)[1], -mid_width(l)[0]))
    out, players, games = [], set(), Counter()
    for l in graded:
        key = l["player_key"] or l["ticker"]
        if key in players or games[l["game"]] >= max_per_game:
            continue
        out.append(l)
        players.add(key)
        games[l["game"]] += 1
        if len(out) == 16:
            return out, "OK"
    return None, "DABBLE_NOT_16"


def ticket_audit(ticket_legs, outcomes):
    """Post-mortem row cla393.ticket_audit.v2. outcomes: dict ticker -> 1/0."""
    by_tier = defaultdict(lambda: {"legs": 0, "misses": 0, "sum_1m_mid": 0.0})
    for l in ticket_legs:
        st, reason, _ = leg_status(l)
        tier = reason if st in ("BLOCK", "VETO", "SOFT") else st
        mid, _ = mid_width(l)
        row = by_tier[tier]
        row["legs"] += 1
        row["misses"] += 1 - outcomes[l["ticker"]]
        row["sum_1m_mid"] += 1 - mid
    admitted = {"ADMIT_ANCHOR", "ADMIT", "ADMIT_LOW"}
    misses = sum(r["misses"] for r in by_tier.values())
    adm_misses = sum(r["misses"] for t, r in by_tier.items() if t in admitted)
    return {
        "schema": "cla393.ticket_audit.v2",
        "misses": misses,
        "exp_misses_mid": round(sum(r["sum_1m_mid"] for r in by_tier.values()), 3),
        "misses_by_tier": {t: r["misses"] for t, r in by_tier.items()},
        "all_misses_non_admitted": misses > 0 and adm_misses == 0,
    }
