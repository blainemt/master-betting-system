"""CLA-376 leg-selection rules prototype (shadow only).

NOT EXECUTED: python3 was refused in the runner that wrote this. The jq
programs in README.md produced every number in the report; this file is a
port for a later session to test against those check values.

Research only. This module never places orders, never sends RFQs, never
reads credentials and never opens a database. It reads candidate legs as
dicts and returns shadow rows with stake_usd = None.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_KALSHI_EXCLUDED = {"ncaab"}          # standing order: no CBB legs on live tickets

# Thresholds (section 5.2 of the report). Fixed before any shadow data.
MID_MIN_CORE = 0.85
MID_MIN_ANCHOR = 0.90
WIDTH_ANCHOR_MAX = 0.02
WIDTH_CORE_MAX = 0.05                     # 6c or wider is a veto
PROT_ASK_MIN = 0.96
NHL_TAIL_NO_MIN = 0.93                    # NHL NO-Over ceiling counts as 90%+ only from here
MAX_LEGS_PER_ENTITY = 1
NHL_MAX_ENTITIES_PER_GAME = 3             # shadow lead (D 1.36), not a promoted rule
WAVE_LEG_SHARE_MAX = 0.5                  # one leg on at most half of a wave's tickets

# Posted rung -> fair multiple needed (CLA-369 RFQ rung map, 223 fills).
RUNG_TO_FAIR = {100: 140.0, 250: 400.0, 500: 1000.0, 1000: 3000.0}

BANNED_CLASSES = {
    "PLAYER_YES_STD": "VETO_YES_PROP_NOT_PROT",   # *PROT mandatory on YES props
    "PLAYER_NO_CEIL": "VETO_PLAYER_NO_CEILING",   # standing order: no player NO ceiling traps
}


@dataclass
class Leg:
    ticker: str
    side: str
    sport: str
    game: str
    cls: str                  # PROT_YES, TEAM_YES, TEAM_NO, TAIL_NO, TOTAL_YES, SPREAD_NO, ...
    ask: float | None
    bid: float | None
    rung_order: int = 0       # 0 = safest rung of the player's ladder
    model_p: float | None = None
    injury_ok: bool = True
    goalie_confirmed: bool | None = None   # NHL only
    book_pairs: list[tuple[float, float]] = field(default_factory=list)  # decimal odds (this side, other side)


def entity_key(leg: Leg) -> str:
    """Game + team/player code with trailing digits stripped.

    KXNBA3PT-26DEC22DALGSW-DALCFLAGG32-4 -> 26DEC22DALGSW|DALCFLAGG
    KXNBASPREAD-26DEC28NOPTOR-TOR31      -> 26DEC28NOPTOR|TOR
    KXNFLTOTAL-26DEC28NYGDET-71          -> 26DEC28NYGDET|   (game-total entity)
    """
    parts = leg.ticker.split(":")[0].split("-")
    code = parts[2] if len(parts) > 2 else ""
    return f"{leg.game}|{re.sub(r'[0-9]+$', '', code)}"


def power_devig(p_this: float, p_other: float) -> float:
    """Power devig: find k with p_this**k + p_other**k = 1; return p_this**k."""
    lo, hi = 0.5, 3.0
    for _ in range(60):
        k = (lo + hi) / 2
        s = p_this ** k + p_other ** k
        if s > 1:
            lo = k
        else:
            hi = k
    return p_this ** ((lo + hi) / 2)


def leg_probability(leg: Leg) -> tuple[float | None, str]:
    """R1: mid on a tight two-sided quote; power devig median across books if no quote."""
    if leg.ask is not None and leg.bid is not None and leg.bid > 0:
        p = (leg.ask + leg.bid) / 2
        if leg.cls == "PROT_YES" and leg.ask < PROT_ASK_MIN:
            p = min(p, leg.ask - 0.06)    # CLA-278 haircut, kept only for logging
        return p, "mid"
    if leg.book_pairs:
        vals = sorted(power_devig(1 / a, 1 / b) for a, b in leg.book_pairs)
        n = len(vals)
        med = vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2
        return med, "power_median"
    return None, "unpriced"


def admit(leg: Leg, venue: str = "kalshi") -> dict:
    """Return a shadow row with verdict. venue in {'kalshi', 'dabble'}."""
    p, src = leg_probability(leg)
    width = None if leg.ask is None or leg.bid is None else round(leg.ask - leg.bid, 4)
    row = {
        "schema": "cla376.leg_rule.v1", "shadow_only": True, "stake_usd": None,
        "venue": venue, "ticker": leg.ticker, "side": leg.side, "sport": leg.sport,
        "game": leg.game, "entity": entity_key(leg), "cls": leg.cls,
        "ask": leg.ask, "bid": leg.bid, "width": width,
        "p_leg": p, "p_src": src, "model_p_logged": leg.model_p,
        "kappa_proxy": None if (p is None or not leg.ask) else round(p / leg.ask, 4),
        # drag ratio r = ln(kappa) / ln(ask): share of the leg's log-multiple returned as lost win prob
        "r": None if (p is None or not leg.ask or leg.ask >= 1 or p <= 0)
             else math.log(p / leg.ask) / math.log(leg.ask),
        "tier": None, "verdict": None,
    }

    def out(v):
        row["verdict"] = v
        return row

    if leg.sport not in CORE_SPORTS:
        return out("VETO_SPORT")
    if venue == "kalshi" and leg.sport in LIVE_KALSHI_EXCLUDED:
        return out("VETO_NCAAB_LIVE")
    if leg.cls in BANNED_CLASSES:
        return out(BANNED_CLASSES[leg.cls])
    if not leg.injury_ok:
        return out("VETO_INJURY")
    if leg.sport == "nhl" and leg.goalie_confirmed is False:
        return out("HOLD_GOALIE")
    if p is None:
        return out("VETO_UNPRICED")
    if venue == "kalshi":
        if width is None or width > WIDTH_CORE_MAX + 1e-9:
            return out("VETO_WIDTH")
        if leg.cls == "PROT_YES" and leg.ask < PROT_ASK_MIN:
            return out("VETO_PROT_LT96")     # switch player; never drop to a tighter rung
        # B3: an NHL NO-Over leg below 0.93 may still be a CORE leg but never counts as a 90%+ booster
        row["booster_ok"] = not (leg.cls == "TAIL_NO" and leg.sport == "nhl" and p < NHL_TAIL_NO_MIN)
        if leg.cls == "TOTAL_YES":
            return out("VETO_TOTAL_YES_BOOSTER")     # B2: game-total YES is not a booster
        if p < MID_MIN_CORE:
            return out("VETO_MID_LT85")
        row["tier"] = "ANCHOR" if (width <= WIDTH_ANCHOR_MAX and p >= MID_MIN_ANCHOR) else "CORE"
    return out("ADMIT")


def build_ticket(rows: list[dict], rung: int, wave_counts: dict[str, int] | None = None,
                 wave_size: int = 1) -> dict:
    """Greedy fill by ascending drag ratio r (rule E1), then highest p_leg, one leg per entity.

    Switch-player rule: if an entity's safest admitted rung is capped (wave share),
    the entity is skipped entirely; a tighter rung of the same entity is never taken.
    """
    fair_needed = RUNG_TO_FAIR[rung]
    target_log = math.log(fair_needed)
    wave_counts = wave_counts or {}
    admitted = [r for r in rows if r["verdict"] == "ADMIT" and r["venue"] == "kalshi"]
    admitted = [r for r in admitted if r["r"] is not None]
    admitted.sort(key=lambda r: (r["r"], -r["p_leg"]))
    used_entities, per_game, picked, log_sum, skipped = set(), {}, [], 0.0, []
    for r in admitted:
        e, g = r["entity"], r["game"]
        if e in used_entities:
            continue                                  # I1: one leg per entity
        if wave_counts.get(r["ticker"], 0) + 1 > WAVE_LEG_SHARE_MAX * max(wave_size, 1):
            used_entities.add(e)                      # capped: switch player, not rung
            skipped.append({"ticker": r["ticker"], "reason": "WAVE_CAP_SWITCH_PLAYER"})
            continue
        if r["sport"] == "nhl" and per_game.get(g, 0) >= NHL_MAX_ENTITIES_PER_GAME:
            skipped.append({"ticker": r["ticker"], "reason": "NHL_GAME_CAP_SHADOW"})
            continue
        picked.append(r)
        used_entities.add(e)
        per_game[g] = per_game.get(g, 0) + 1
        log_sum += -math.log(r["ask"])
        if log_sum >= target_log:
            break
    feasible = log_sum >= target_log
    p_win = math.exp(sum(math.log(r["p_leg"]) for r in picked)) if picked else None
    w = [-math.log(r["ask"]) for r in picked]
    r_bar = (sum(wi * r["r"] for wi, r in zip(w, picked)) / sum(w)) if picked else None
    return {
        "schema": "cla376.ticket_plan.v1", "shadow_only": True, "stake_usd": None,
        "rung": rung, "fair_needed": fair_needed,
        "fair_built": round(math.exp(log_sum), 1), "feasible": feasible,
        "verdict": "BUILD" if feasible else "CAPACITY_SHORT_DO_NOT_BUILD",
        "n_legs": len(picked), "exp_miss_mid": round(sum(1 - r["p_leg"] for r in picked), 2),
        "p_win_mid": p_win, "r_bar": r_bar, "legs": [r["ticker"] for r in picked], "skipped": skipped,
    }


def build_dabble16(rows: list[dict]) -> dict:
    """Exactly 16 legs, ranked by p_leg (no-vig), one per entity. Refuses otherwise."""
    pool = sorted((r for r in rows if r["verdict"] == "ADMIT" and r["venue"] == "dabble"),
                  key=lambda r: -r["p_leg"])
    picked, used = [], set()
    for r in pool:
        if r["entity"] in used:
            continue
        picked.append(r)
        used.add(r["entity"])
        if len(picked) == 16:
            break
    if len(picked) != 16:
        return {"schema": "cla376.dabble16.v1", "verdict": "REFUSE_NOT_16", "n": len(picked)}
    ps = [r["p_leg"] for r in picked]
    p_all = math.prod(ps)
    return {
        "schema": "cla376.dabble16.v1", "shadow_only": True, "stake_usd": None,
        "verdict": "SLIP_READY", "n": 16, "exp_hits": round(sum(ps), 2),
        "p_16_of_16": p_all, "weakest": sorted(picked, key=lambda r: r["p_leg"])[:3],
        "legs": [r["ticker"] or r.get("leg") for r in picked],
    }


def lint_ticket(legs: list[dict]) -> list[str]:
    """Pre-bet audit lint over a built ticket (rows from admit())."""
    issues = []
    ents = {}
    for r in legs:
        ents[r["entity"]] = ents.get(r["entity"], 0) + 1
        if r["verdict"] != "ADMIT":
            issues.append(f"{r['ticker']}: {r['verdict']}")
    issues += [f"{e}: {n} legs on one entity" for e, n in ents.items() if n > MAX_LEGS_PER_ENTITY]
    return issues
