"""CLA-722 leg-selection rules prototype (shadow / lint only).

Desk-checked, NOT executed (python3 is refused in the parallel runner). Standard library only.
Never places orders, never sends RFQs, never edits the pool. Every output row has action == "log_only".

Inputs are plain dicts. Leg fields used:
  leg_id, sport, series, market_type ('player_prop'|'moneyline'|'team_total'|'game_total'|'spread'),
  side ('yes'|'no'), is_prot (bool), prot_designated (bool), ask, bid, quote_ts (epoch s), tip_ts,
  player_id (props), team, game_id, model_p (optional), tail_vetted (bool, game_total NO), line.
"""
from __future__ import annotations

import math
from collections import Counter

SCHEMA_LEG = "cla722.leg_rules.leg.v1"
SCHEMA_TICKET = "cla722.leg_rules.ticket.v1"
SCHEMA_DABBLE = "cla722.leg_rules.dabble16.v1"

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}            # standing order: no NCAAB legs on live tickets
MAX_WIDTH = 0.05                     # K3: tight two-sided quote
MAX_MID = 0.98                       # K3
MAX_ASK = 0.98                       # K3 / placer 98c veto
PROT_FLOOR = 0.96                    # K5: *PROT YES floor on the mid (CLA-296/359/360/648)
REREAD_MAX_S = 600                   # K2: quote re-read no older than 10 min at order time
SHARED_LEG_CAP = 2                   # K8: tickets per leg per wave, no model-edge exemption
GAME_SHARE_CAP = 0.5                 # K9 exposure policy: a game on at most half the wave's tickets
TAIL_MIN_LINE = {"nhl": 9.5, "nba": 255.5, "nfl": 58.5}   # BP-88 vetted extreme tails (game-total NO)


def mid_width(leg):
    a, b = leg.get("ask"), leg.get("bid")
    if a is None or b is None or b <= 0 or a <= 0 or a < b:
        return None, None
    return (a + b) / 2.0, a - b


def admit_kalshi_leg(leg, floor, now_ts):
    """Return (decision, p_leg, reasons). decision in {'ADMIT','VETO','REREAD'}."""
    reasons = []
    sport = leg.get("sport")
    if sport not in CORE6:
        return "VETO", None, ["K1_non_core_sport"]
    if sport in LIVE_EXCLUDED:
        reasons.append("K1_ncaab_live_excluded")
    mt, side = leg.get("market_type"), leg.get("side", "yes")
    if mt == "player_prop":
        if side == "no":
            reasons.append("K5_player_no_ceiling_banned")
        elif not (leg.get("is_prot") and leg.get("prot_designated")):
            reasons.append("K5_yes_prop_not_prot")
    if mt in ("game_total", "spread") and side == "yes":
        reasons.append("K5_yes_on_total_or_spread_unsupported")
    if mt == "game_total" and side == "no":
        need = TAIL_MIN_LINE.get(sport)
        line = leg.get("line")
        if need is None or line is None or line < need or leg.get("tail_vetted") is False:
            reasons.append("B1_tail_not_vetted_extreme")
    qts = leg.get("quote_ts")
    if qts is None or now_ts - qts > REREAD_MAX_S:
        return "REREAD", None, reasons + ["K2_quote_stale_or_missing"]
    m, w = mid_width(leg)
    if m is None:
        return "VETO", None, reasons + ["K3_one_sided_quote"]
    if w > MAX_WIDTH + 1e-9:
        reasons.append("K3_width_gt_5c")
    if leg["ask"] >= MAX_ASK - 1e-9 or m > MAX_MID + 1e-9:
        reasons.append("K3_98c_veto")
    eff_floor = max(floor, PROT_FLOOR) if (mt == "player_prop" and side == "yes") else floor
    if m < eff_floor - 1e-9:
        reasons.append("K4_mid_below_floor_%.2f" % eff_floor)
    if reasons:
        return "VETO", None, reasons
    return "ADMIT", round(m, 4), []


def ticket_lint(legs, wave_usage, wave_game_tickets, wave_n_tickets):
    """Lint one candidate ticket of ADMITTED legs (each carries p_leg). Returns (status, findings, summary).

    wave_usage: Counter leg_id -> tickets already using it in this wave.
    wave_game_tickets: Counter game_id -> tickets already touching that game in this wave.
    """
    out = []
    players = Counter(l["player_id"] for l in legs if l.get("market_type") == "player_prop")
    for pid, n in players.items():
        if n > 1:
            out.append(("BLOCK", "K6_one_leg_per_player", pid))
    per_game_total = Counter(l["game_id"] for l in legs if l.get("market_type") in ("game_total", "team_total") and l.get("side") == "no")
    for g, n in per_game_total.items():
        if n > 1:
            out.append(("BLOCK", "K9_max_one_total_no_per_game", g))
    per_team_spread = Counter((l["game_id"], l.get("team")) for l in legs if l.get("market_type") == "spread" and l.get("side") == "no")
    for k, n in per_team_spread.items():
        if n > 1:
            out.append(("BLOCK", "K9_max_one_spread_no_per_team_game", k))
    for l in legs:
        if wave_usage.get(l["leg_id"], 0) >= SHARED_LEG_CAP:
            out.append(("BLOCK", "K8_shared_leg_cap_2_no_exemption", l["leg_id"]))
    n_after = wave_n_tickets + 1
    if n_after >= 4:                                         # exposure policy only bites on waves of 4+ tickets
        cap = math.ceil(GAME_SHARE_CAP * n_after)
        for g in {l["game_id"] for l in legs}:
            if wave_game_tickets.get(g, 0) + 1 > cap:
                out.append(("WARN", "K9_game_on_more_than_half_of_wave", g))
    p_mid = math.prod(l["p_leg"] for l in legs)
    p_ask = math.prod(l["ask"] for l in legs)
    summary = {"n_legs": len(legs), "p_ticket_mid": p_mid, "p_ticket_ask": p_ask,
               "ask_over_mid": (p_ask / p_mid) if p_mid > 0 else None,
               "fair_multiple_mid": (1.0 / p_mid) if p_mid > 0 else None}
    status = "BLOCK" if any(s == "BLOCK" for s, _, _ in out) else ("WARN" if out else "PASS")
    return status, out, summary


def build_dabble16(pool, floor=0.90):
    """Greedy exactly-16 slip ranked on the tight Kalshi mid (D1-D4). pool legs need p_ref (tight mid),
    player_id, game_id. Returns (legs or None, info). Never returns fewer than 16 legs."""
    elig = [l for l in pool if l.get("p_ref") is not None and floor <= l["p_ref"] <= MAX_MID]
    games = {l["game_id"] for l in elig}
    if not games:
        return None, {"reason": "D0_empty_pool"}
    gcap = max(3, math.ceil(16 / len(games)))              # D3 adaptive game cap
    elig.sort(key=lambda l: (-l["p_ref"], l["leg_id"]))
    pick, pc, gc = [], Counter(), Counter()
    for l in elig:
        if len(pick) == 16:
            break
        if pc[l["player_id"]] >= 1 or gc[l["game_id"]] >= gcap:
            continue
        pick.append(l)
        pc[l["player_id"]] += 1
        gc[l["game_id"]] += 1
    info = {"games": len(games), "game_cap": gcap, "thin_slate": len(games) <= 5,
            "min_p": min((l["p_ref"] for l in pick), default=None),
            "p_all16_indep": math.prod(l["p_ref"] for l in pick) if pick else None,
            "exp_hits": sum(l["p_ref"] for l in pick)}
    if len(pick) != 16:
        return None, dict(info, reason="D1_cannot_fill_16_at_floor")
    return pick, info


def shadow_leg_row(leg, floor, now_ts, slate):
    decision, p_leg, reasons = admit_kalshi_leg(leg, floor, now_ts)
    m, w = mid_width(leg)
    mp = leg.get("model_p")
    return {"schema": SCHEMA_LEG, "leg_id": leg.get("leg_id"), "slate": slate, "sport": leg.get("sport"),
            "market_type": leg.get("market_type"), "side": leg.get("side"), "is_prot": bool(leg.get("is_prot")),
            "ask": leg.get("ask"), "bid": leg.get("bid"), "mid": m, "width": w, "quote_age_s": None if leg.get("quote_ts") is None else now_ts - leg["quote_ts"],
            "floor_requested": floor, "decision": decision, "p_leg": p_leg, "reasons": reasons,
            "placer_ask_admit": (leg.get("ask") is not None and floor <= leg["ask"] < MAX_ASK and (w is not None and w <= 0.08)),
            "model_edge_vs_ask": None if (mp is None or leg.get("ask") is None) else round(mp - leg["ask"], 4),
            "legacy_shared_exempt": (mp is not None and leg.get("ask") is not None and mp - leg["ask"] >= 0.05),
            "action": "log_only", "y": None, "graded_at": None}
