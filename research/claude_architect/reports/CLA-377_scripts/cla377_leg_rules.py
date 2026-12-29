"""CLA-377 leg-selection rules from the external-models gap list: shadow prototype.

NOT EXECUTED in the CLA-377 session (python3 is refused in the parallel runner).
Standard library only. Research and shadow only: it never places, sizes or
re-ranks a live ticket. Every output row carries action="log_only" and
shadow_stake_usd=0. The jq programs in README.md are the reference where
numbers are quoted.

Input leg (dict): ticker, side, sport, leg_type, protected (bool), game_key,
player (or None), side_ask, side_bid, mid (optional), quote_age_min (optional),
n_prior (optional), l10 (optional, share of last 10 at this rung),
sharp_p (optional), p_n1_start_opp (optional, NHL), model_p (optional).
"""
from __future__ import annotations

import math
from collections import defaultdict

CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
KALSHI_TICKET_EXCLUDED = {"NCAAB"}          # standing order: no CBB legs on live tickets
RUNG_FAIR = {100: 140.0, 250: 400.0, 500: 1000.0, 1000: 3000.0}  # CLA-369 RFQ rung map
CAPACITY_MARGIN_LN = 0.5                    # design parameter, untested
MAX_LEGS_PER_GAME = 3                       # CLA-363 capacity table
MAX_TICKETS_PER_ENTITY_PER_WAVE = 2         # design parameter, untested
PROT_YES_MIN_ASK = 0.96                     # CLA-369 / CLA-363 / this brief section 4.1
MAX_ASK = 0.98                              # CLA-363 98c+ veto (standard legs)
MIN_ASK = 0.85
MAX_WIDTH = 0.05                            # worst_ask = bid + 5c
MAX_QUOTE_AGE_MIN = 10.0                    # design parameter (gap 8: last quote is right)


def entity(leg: dict) -> str:
    """One leg per entity: game + player for props, game + market family + team for game legs."""
    if leg.get("player"):
        return f"{leg['game_key']}|{leg['player']}"
    series = (leg.get("leg_type") or "").replace("_yes", "").replace("_no", "")
    return f"{leg['game_key']}|{series}|{leg.get('team') or ''}"


def width(leg: dict) -> float | None:
    if leg.get("side_bid") is None or leg.get("side_ask") is None:
        return None
    return round(leg["side_ask"] - leg["side_bid"], 4)


def fair_price(leg: dict) -> float | None:
    if leg.get("mid") is not None:
        return leg["mid"]
    if leg.get("side_bid") is None or leg.get("side_ask") is None:
        return None
    return (leg["side_ask"] + leg["side_bid"]) / 2.0


def leg_rules(leg: dict) -> dict:
    """Return the CLA-377 rule verdicts for one Kalshi leg (cla377.leg_rule.v1)."""
    vetoes, shadow = [], []
    ask = leg.get("side_ask")
    sport = (leg.get("sport") or "").upper()
    is_player_yes = bool(leg.get("player")) and leg.get("side") == "yes"
    w = width(leg)

    # Standing rules (hard)
    if sport not in CORE_SPORTS:
        vetoes.append("S1_OUT_OF_SCOPE_SPORT")
    if sport in KALSHI_TICKET_EXCLUDED:
        vetoes.append("S2_NCAAB_ON_KALSHI")
    if is_player_yes and not leg.get("protected"):
        vetoes.append("S3_YES_PROP_NOT_PROT")
    # Price and quote vetoes (existing rules restated)
    if ask is None:
        vetoes.append("V0_NO_QUOTE")
    else:
        if ask < MIN_ASK:
            vetoes.append("V1_BELOW_85C")
        if leg.get("protected") and leg.get("side") == "yes" and ask < PROT_YES_MIN_ASK:
            vetoes.append("V2_PROT_YES_UNDER_96C")
        if ask >= MAX_ASK:  # all legs, as in README P7 (adds < 0.02 ln each)
            vetoes.append("V3_98C_PLUS")
    if w is None or w > MAX_WIDTH + 1e-9:
        vetoes.append("V4_WIDE_OR_ONE_SIDED_QUOTE")
    if (leg.get("quote_age_min") or 0.0) > MAX_QUOTE_AGE_MIN:
        vetoes.append("V5_STALE_QUOTE_REQUOTE")

    # Shadow flags from the gap list (log only)
    n_prior = leg.get("n_prior")
    if leg.get("protected") and n_prior is not None and n_prior < 10:
        shadow.append("G11_PROT_SHORT_HISTORY")
    l10 = leg.get("l10")
    if l10 is not None and not leg.get("protected") and (fair_price(leg) or 0) >= 0.90 and l10 <= 0.8:
        shadow.append("G11_RED_LIGHT_SWAP")
    sp = leg.get("sharp_p")
    if sp is not None and ask is not None:
        if sp - ask >= 0.03:
            shadow.append("GS_SHARP_DISCOUNT_3C")
        elif sp - ask <= -0.03:
            shadow.append("GS_SHARP_PREMIUM_3C")
    if sport == "NHL" and leg.get("leg_type") == "team_total_no":
        p1 = leg.get("p_n1_start_opp")
        if p1 is not None and p1 < 0.30:
            shadow.append("G2_NHL_BACKUP_LIKELY_TEAM_TAIL")

    fp = fair_price(leg)
    return {
        "schema": "cla377.leg_rule.v1",
        "ticker": leg.get("ticker"),
        "side": leg.get("side"),
        "sport": sport,
        "entity": entity(leg),
        "ask": ask,
        "bid": leg.get("side_bid"),
        "width": w,
        "fair_price": fp,
        "worst_ask": None if leg.get("side_bid") is None else round(leg["side_bid"] + MAX_WIDTH, 4),
        "c_ask": None if not ask else -math.log(ask),
        "admit": not vetoes,
        "vetoes": vetoes,
        "shadow_flags": shadow,
        "action": "log_only",
        "shadow_stake_usd": 0,
    }


def capacity(rows: list[tuple[dict, dict]], per_game: int = MAX_LEGS_PER_GAME) -> dict:
    """ln-multiplier capacity of admitted legs: one leg per entity (largest c), top `per_game` per game.

    rows: list of (leg_rules(leg), leg) pairs. Mirrors README P5/P7 (the jq reference).
    """
    best = {}
    for r, leg in rows:
        if not r["admit"]:
            continue
        e = r["entity"]
        if e not in best or r["c_ask"] > best[e][0]["c_ask"]:
            best[e] = (r, leg)
    by_game = defaultdict(list)
    for r, leg in best.values():
        by_game[leg["game_key"]].append(r["c_ask"])
    cap = sum(sum(sorted(v, reverse=True)[:per_game]) for v in by_game.values())
    return {"games": len(by_game), "entities": len(best), "ln_capacity": cap, "fair_mult": math.exp(cap)}


def feasible_rungs(ln_capacity: float) -> dict:
    """Rung is buildable from compliant legs only if ln(fair) + margin <= capacity."""
    return {r: (math.log(f) + CAPACITY_MARGIN_LN) <= ln_capacity for r, f in RUNG_FAIR.items()}


def ticket_audit(ticket: dict, wave_entity_counts: dict | None = None) -> dict:
    """cla377.ticket_rule.v1: standing-rule checks + independence + drag for one ticket."""
    legs = ticket["legs"]
    rows = [leg_rules(l) for l in legs]
    flags = []
    if not ticket.get("protected_picks", True):
        flags.append("S4_PROTECTED_PICKS_OFF")
    ents = defaultdict(int)
    games = defaultdict(int)
    for r, l in zip(rows, legs):
        ents[r["entity"]] += 1
        games[l["game_key"]] += 1
    if any(v > 1 for v in ents.values()):
        flags.append("I1_SAME_ENTITY_TWICE")
    if any(v > MAX_LEGS_PER_GAME for v in games.values()):
        flags.append("I2_OVER_3_LEGS_PER_GAME")
    if wave_entity_counts:
        if any(wave_entity_counts.get(e, 0) >= MAX_TICKETS_PER_ENTITY_PER_WAVE for e in ents):
            flags.append("X1_ENTITY_WAVE_CAP_SWITCH_PLAYER")
    vetoed = [r["ticker"] for r in rows if not r["admit"]]
    if vetoed:
        flags.append("V_LEG_VETOED")
    asks = [r["ask"] for r in rows if r["ask"]]
    fairs = [r["fair_price"] for r in rows if r["fair_price"]]
    ln_ask = sum(-math.log(a) for a in asks)
    exp_miss_fair = sum(1.0 - p for p in fairs)
    return {
        "schema": "cla377.ticket_rule.v1",
        "ticket_id": ticket.get("ticket_id"),
        "rung": ticket.get("rung"),
        "stake_usd": ticket.get("stake_usd"),
        "n_legs": len(legs),
        "ln_mult_at_ask": ln_ask,
        "fair_mult_at_ask": math.exp(ln_ask),
        "exp_miss_at_mid": exp_miss_fair,
        "p_win_at_mid": math.prod(fairs) if fairs else None,
        "vetoed_legs": vetoed,
        "flags": flags,
        "action": "log_only",
        "shadow_stake_usd": 0,
    }


def dabble_slip_rules(cands: list[dict]) -> dict:
    """16-leg Dabble slip: rank by no-vig probability, one leg per player, keep exactly 16.

    cand: {leg_id, player, game_key, sport, p_novig, l10 (optional), model_p (optional)}
    """
    pool = [c for c in cands if (c.get("sport") or "").upper() in CORE_SPORTS]
    pool.sort(key=lambda c: (-c["p_novig"], -(min(c.get("model_p") or c["p_novig"], c["p_novig"]))))
    slip, seen_players = [], set()
    for c in pool:
        if c["player"] in seen_players:
            continue
        slip.append(c)
        seen_players.add(c["player"])
        if len(slip) == 16:
            break
    shadow = [c["leg_id"] for c in slip if c.get("l10") is not None and c["l10"] <= 0.4]
    return {
        "schema": "cla377.dabble_slip.v1",
        "n_legs": len(slip),
        "ok_16": len(slip) == 16,
        "legs": [c["leg_id"] for c in slip],
        "exp_hits": sum(c["p_novig"] for c in slip),
        "shadow_red_light_swaps": shadow,
        "action": "log_only",
        "shadow_stake_usd": 0,
    }
