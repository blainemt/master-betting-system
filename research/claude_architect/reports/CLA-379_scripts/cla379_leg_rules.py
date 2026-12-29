"""CLA-379 leg-selection rules for pricing, devigging and execution (shadow prototype).

Research/spec only. No network, no orders, no RFQs, no databases. Reads quote dicts that callers
already hold; writes shadow rows. Nothing here is wired into the placer, gate or prewarm pool.

Rule ids match the CLA-379 report (section 3):
  P1 leg probability = tight Kalshi mid (two-sided additive devig == Shin == mid)
  P2 width veto (>5c) and wide-quote budget (4-5c)
  P3 *PROT YES admission (96c+ ask only)
  P4 sportsbook devig = power (Dabble / no Kalshi quote)
  P5 tail-total / spread booster probability = min(normal, line-relative table); MLB ceilings never normal
  P6 multiplier efficiency kappa_est = ln(ask)/ln(p_leg) >= KAPPA_MIN (anchors exempt, counted)
  P7 98c+ veto (except *PROT YES anchors)
  X1 one leg per player per ticket; X2 <= 3 legs per game; X3 booster/game-script independence
  X4 copy cap per exact leg; X5 dollar exposure cap per leg; X6 capped rung -> switch player
  E1 RFQ rung map (posted target -> needed fair at ask); E2 worst-acceptable RFQ quote
  D1 Dabble exactly 16 legs, one per player, <= 2 per game, rank by p_leg
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

SCHEMA = "cla379.leg_rule.v1"

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED_SPORTS = {"ncaab"}          # standing order: no NCAAB legs on live tickets
TIGHT_MAX_C = 3                           # P1: mid used as-is at width <= 3c
WIDE_MAX_C = 5                            # P2: veto above 5c
WIDE_BUDGET_PER_TICKET = 2                # P2: at most two 4-5c legs per ticket, none of them *PROT
PROT_YES_MIN_ASK = 0.96                   # P3
VETO_ASK_AT_OR_ABOVE = 0.98               # P7
KAPPA_MIN = 0.90                          # P6 (fillers); anchors exempt
DEFAULT_P_FLOOR = 0.85                    # Blaine's floor overrides per request
MAX_LEGS_PER_GAME = 3                     # X2
COPY_CAP_PER_WAVE = 1                     # X4
COPY_CAP_PER_SLATE = 2                    # X4
LEG_EXPOSURE_SHARE = 0.20                 # X5: share of the slate's total dollar stake
MAX_ANCHORS_SHARE = 0.25                  # P6: anchors at most a quarter of a ticket's legs

# E1: walk-forward RFQ posted/fair-at-ask medians (fit to Dec 16, CLA-181 fills; test Dec 17-26 in report)
RFQ_RATIO = [  # (fair_at_ask_lo, fair_at_ask_hi, median posted/fair fit window, test window)
    (0, 25, 1.00, 1.02),
    (25, 100, 0.71, 0.84),
    (100, 400, 0.69, 0.78),
    (400, 1000, 0.625, 0.625),
    (1000, 2000, 0.55, 0.455),
    (2000, 1e12, 0.135, 0.18),
]
MAX_POSTED_SEEN = 1429.0                  # CLA-369: largest posted multiple in about 200 fills


# ----------------------------------------------------------------------------- P1/P2/P4: probabilities
def width_c(ask, bid):
    if ask is None or bid is None:
        return None
    return int(round((ask - bid) * 100))


def kalshi_leg_probability(ask, bid):
    """P1/P2: two-sided additive devig of a Kalshi own-side quote equals the mid (also equals Shin).

    Returns (p_leg, source, flags). Missing bid fails closed.
    """
    flags = []
    if ask is None or bid is None:
        return None, "no_bid", ["V_NO_BID"]
    if not (0 < bid <= ask < 1):
        return None, "bad_quote", ["V_BAD_QUOTE"]
    w = width_c(ask, bid)
    mid = (ask + bid) / 2
    if w > WIDE_MAX_C:
        return mid, "kalshi_mid_wide", ["V_WIDTH_GT5"]
    if w > TIGHT_MAX_C:
        flags.append("WIDE_4_5C")
        return mid, "kalshi_mid_4_5c", flags
    return mid, "kalshi_mid_tight", flags


def power_devig_two_way(p_side_raw, p_other_raw):
    """P4: power devig for a two-way book price pair (implied probabilities with vig)."""
    a, o = p_side_raw, p_other_raw
    if a <= 0 or o <= 0:
        raise ValueError("implied probabilities must be positive")
    if a + o <= 1:
        return a / (a + o)
    lo, hi = 1.0, 50.0
    for _ in range(100):
        k = (lo + hi) / 2
        if a ** k + o ** k > 1:
            lo = k
        else:
            hi = k
    return a ** ((lo + hi) / 2)


def american_to_implied(odds):
    odds = float(odds)
    return 100.0 / (odds + 100.0) if odds > 0 else -odds / (-odds + 100.0)


def booster_probability(sport, fam, p_normal, p_table, n_table):
    """P5: tail-total / alt-spread probability.

    fam: T_CEIL (NO over), T_FLOOR (YES over), S_FAVCAP, S_DOGCAP.
    MLB ceilings: the line-centred normal overstates by about 2.5 pp; use the table only.
    NHL ceilings: both arms overstated (hit 87.2% on 94 games at Over 9.5); apply -2.5 pp and flag.
    Table needs >= 40 earlier games, else return None (no booster).
    """
    flags = []
    if p_table is None or n_table is None or n_table < 40:
        return None, ["V_TABLE_THIN"]
    if sport == "mlb" and fam == "T_CEIL":
        p = p_table
    elif p_normal is None:
        p = p_table
    else:
        p = min(p_normal, p_table)
    if sport == "nhl" and fam == "T_CEIL":
        p = p - 0.025
        flags.append("NHL_CEIL_HAIRCUT")
    return p, flags


# ----------------------------------------------------------------------------- per-leg admission
def kappa_est(ask, p_leg):
    if ask is None or p_leg is None or not (0 < p_leg < 1) or not (0 < ask < 1):
        return None
    return math.log(ask) / math.log(p_leg)


def admit_leg(leg, p_floor=DEFAULT_P_FLOOR, live=True):
    """Return a shadow row with p_leg, role, kappa and vetoes for one candidate leg.

    leg keys: leg_id, sport, series, side, kind ('prop'|'game'|'tail'), player (opt), game,
              ask, bid, is_prot (bool), p_booster (opt, for kind == 'tail').
    """
    v, flags = [], []
    sport = (leg.get("sport") or "").lower()
    side = (leg.get("side") or "yes").lower()
    kind = leg.get("kind") or "prop"
    is_prot = bool(leg.get("is_prot")) or "PROT" in (leg.get("series") or "")
    ask, bid = leg.get("ask"), leg.get("bid")

    if sport not in CORE_SPORTS:
        v.append("V_NOT_CORE_SPORT")
    if live and sport in LIVE_EXCLUDED_SPORTS:
        v.append("V_NCAAB_LIVE")

    p_leg, src, f = kalshi_leg_probability(ask, bid)
    for x in f:
        (v if x.startswith("V_") else flags).append(x)

    # standing order: every YES player prop must be *PROT
    if kind == "prop" and side == "yes" and not is_prot:
        v.append("V_STD_YES_PROP")
    # P3: *PROT YES under 96c hits about ask squared
    role = "filler"
    if kind == "prop" and side == "yes" and is_prot:
        if ask is None or ask < PROT_YES_MIN_ASK:
            v.append("V_PROT_YES_LT96")
        else:
            role = "anchor"
        if "WIDE_4_5C" in flags:
            v.append("V_PROT_WIDE")
    # P5: boosters take the lower of the Kalshi mid and the model tail probability
    if kind == "tail":
        role = "booster"
        pb = leg.get("p_booster")
        if pb is None:
            v.append("V_BOOSTER_UNPRICED")
        elif p_leg is not None:
            if pb < p_leg:
                flags.append("BOOSTER_MODEL_BELOW_MID")
            p_leg = min(p_leg, pb)
    # P7
    if ask is not None and ask >= VETO_ASK_AT_OR_ABOVE and role != "anchor":
        v.append("V_98C")
    # floor on the leg probability (Blaine's per-request floor)
    if p_leg is not None and p_leg < p_floor:
        v.append("V_BELOW_FLOOR")
    # P6
    k = kappa_est(ask, p_leg)
    if role != "anchor" and k is not None and k < KAPPA_MIN:
        v.append("V_KAPPA")
    return {
        "schema": SCHEMA, "shadow_only": True,
        "leg_id": leg.get("leg_id"), "sport": sport, "series": leg.get("series"), "side": side,
        "kind": kind, "role": role, "is_prot": is_prot, "player": leg.get("player"), "game": leg.get("game"),
        "ask": ask, "bid": bid, "width_c": width_c(ask, bid), "p_leg": None if p_leg is None else round(p_leg, 4),
        "p_src": src, "kappa_est": None if k is None else round(k, 3),
        "log_mult": None if ask is None else round(-math.log(ask), 4),
        "vetoes": v, "flags": flags, "admit": not v,
    }


# ----------------------------------------------------------------------------- E1/E2: execution
def rfq_ratio(fair_at_ask, window="test"):
    for lo, hi, fit, test in RFQ_RATIO:
        if lo <= fair_at_ask < hi:
            return test if window == "test" else fit
    return RFQ_RATIO[-1][3]


def fair_needed_for_posted(target, window="test"):
    """E1: smallest fair-at-ask multiple whose median RFQ quote reaches the posted target.

    Returns (fair_needed, reachable). Unreachable when no fair multiple maps to the target.
    """
    best = None
    for lo, hi, fit, test in RFQ_RATIO:
        r = test if window == "test" else fit
        f = target / r
        if lo <= f < hi:
            best = f if best is None else min(best, f)
    reachable = best is not None and target <= MAX_POSTED_SEEN
    return best, reachable


def worst_acceptable_posted(fair_at_ask, window="test", tolerance=0.85):
    """E2: reject an RFQ quote that posts below tolerance x the bucket median ratio."""
    return fair_at_ask * rfq_ratio(fair_at_ask, window) * tolerance


def ticket_math(rows, posted=None):
    legs = [r for r in rows if r.get("p_leg") is not None and r.get("ask") is not None]
    fair_ask = math.prod(1 / r["ask"] for r in legs) if legs else None
    fair_mid = math.prod(1 / r["p_leg"] for r in legs) if legs else None
    p_win = math.prod(r["p_leg"] for r in legs) if legs else None
    if posted is None and fair_ask is not None:
        posted = fair_ask * rfq_ratio(fair_ask)
    return {
        "n_legs": len(legs), "fair_at_ask": None if fair_ask is None else round(fair_ask, 1),
        "fair_at_mid": None if fair_mid is None else round(fair_mid, 1),
        "posted_est": None if posted is None else round(posted, 1),
        "p_win": None if p_win is None else round(p_win, 6),
        "ev_per_dollar": None if (posted is None or p_win is None) else round(posted * p_win, 3),
        "exp_misses": round(sum(1 - r["p_leg"] for r in legs), 2),
    }


# ----------------------------------------------------------------------------- ticket lint / builder
def lint_ticket(rows, partial=False):
    """X1-X3 + P2 budget + P6 anchor share. Returns list of ticket-level violations.

    partial=True skips the anchor-share check (used while a ticket is still being filled).
    """
    v = []
    pl = Counter(r["player"] for r in rows if r.get("player"))
    if any(c > 1 for c in pl.values()):
        v.append("X1_SAME_PLAYER")
    gm = Counter(r["game"] for r in rows if r.get("game"))
    if any(c > MAX_LEGS_PER_GAME for c in gm.values()):
        v.append("X2_GAME_CAP")
    wide = sum(1 for r in rows if "WIDE_4_5C" in r.get("flags", []))
    if wide > WIDE_BUDGET_PER_TICKET:
        v.append("P2_WIDE_BUDGET")
    anchors = sum(1 for r in rows if r.get("role") == "anchor")
    if not partial and rows and anchors > max(1, int(MAX_ANCHORS_SHARE * len(rows))):
        v.append("P6_ANCHOR_SHARE")
    # X3: a NO-over / underdog-cap booster may not share a game with a YES player leg (script conflict)
    yes_games = {r["game"] for r in rows if r.get("kind") == "prop" and r.get("side") == "yes"}
    for r in rows:
        if r.get("role") == "booster" and r.get("game") in yes_games:
            v.append("X3_BOOSTER_SCRIPT_CONFLICT")
            break
    if any(not r.get("admit") for r in rows):
        v.append("LEG_VETO_PRESENT")
    return v


def build_ticket(candidates, target_posted, used_copies=None, exposure_usd=None,
                 slate_stake_usd=None, stake_usd=None, wave_used=None):
    """Greedy builder: rank admitted legs by kappa_est (anchors first, capped), respect X1-X6.

    candidates: admitted shadow rows. used_copies: Counter of leg_id -> tickets so far this slate.
    exposure_usd: dict leg_id -> dollars already staked on tickets holding the leg.
    Returns (rows, math, notes). X6: when a leg is at its cap the builder skips to another player;
    it never substitutes a tighter rung of the same player.
    """
    used_copies = used_copies or Counter()
    wave_used = wave_used or Counter()
    exposure_usd = exposure_usd or defaultdict(float)
    fair_need, reachable = fair_needed_for_posted(target_posted)
    notes = []
    if not reachable:
        notes.append("E1_TARGET_ABOVE_RFQ_RANGE")
    pool = [r for r in candidates if r.get("admit")]
    anchors = sorted([r for r in pool if r["role"] == "anchor"], key=lambda r: -r["p_leg"])
    fillers = sorted([r for r in pool if r["role"] != "anchor"],
                     key=lambda r: (-(r["kappa_est"] or 0), -r["p_leg"], r["leg_id"]))
    chosen, players, games = [], set(), Counter()
    cap_usd = None if slate_stake_usd is None else LEG_EXPOSURE_SHARE * slate_stake_usd

    def at_cap(r):
        if used_copies[r["leg_id"]] >= COPY_CAP_PER_SLATE or wave_used[r["leg_id"]] >= COPY_CAP_PER_WAVE:
            return True
        if cap_usd is not None and stake_usd is not None and exposure_usd[r["leg_id"]] + stake_usd > cap_usd:
            return True
        return False

    # X6: if any rung of a player is at its cap, every rung of that player is blocked on this ticket,
    # so the builder moves to a different player instead of a tighter rung of the same player.
    capped_players = {r["player"] for r in pool if r.get("player") and at_cap(r)}
    if capped_players:
        notes.append("X6_SWITCHED_PLAYERS:%d" % len(capped_players))

    def ok(r):
        if r.get("player") and (r["player"] in players or r["player"] in capped_players):
            return False
        if at_cap(r):
            return False
        if r.get("game") and games[r["game"]] >= MAX_LEGS_PER_GAME:
            return False
        if lint_ticket(chosen + [r], partial=True):
            return False
        return True

    fair = 1.0
    n_anchor = 0
    for r in anchors + fillers:
        if fair_need is not None and fair >= fair_need:
            break
        if r["role"] == "anchor" and n_anchor >= 6:
            continue
        if ok(r):
            chosen.append(r)
            if r.get("player"):
                players.add(r["player"])
            if r.get("game"):
                games[r["game"]] += 1
            fair *= 1 / r["ask"]
            n_anchor += r["role"] == "anchor"
    m = ticket_math(chosen)
    if fair_need is not None and fair < fair_need:
        notes.append("E1_POOL_SHORT")
    final = lint_ticket(chosen)
    if final:
        notes.extend("FINAL_" + x for x in final)
    return chosen, m, notes


# ----------------------------------------------------------------------------- D1: Dabble
def dabble_select(cands, n=16, per_game=2):
    """Exactly 16 legs; one per player; <= 2 per game; rank by p_leg (tight Kalshi mid else power devig)."""
    ranked = sorted([c for c in cands if c.get("p_leg") is not None and (c.get("sport") or "") in CORE_SPORTS],
                    key=lambda c: (-c["p_leg"], c["leg_id"]))
    pick, pl, gm = [], set(), Counter()
    for c in ranked:
        if c.get("player") in pl or gm[c.get("game")] >= per_game:
            continue
        pick.append(c)
        pl.add(c.get("player"))
        gm[c.get("game")] += 1
        if len(pick) == n:
            break
    p16 = math.prod(c["p_leg"] for c in pick) if len(pick) == n else None
    status = "OK" if len(pick) == n else "SHORT_POOL_DO_NOT_SUBMIT"
    flags = []
    if p16 is not None and p16 < 0.05:
        flags.append("LOW_P16")
    return {"legs": pick, "n": len(pick), "status": status, "p_16_of_16": None if p16 is None else round(p16, 4),
            "exp_hits": round(sum(c["p_leg"] for c in pick), 2), "flags": flags}
