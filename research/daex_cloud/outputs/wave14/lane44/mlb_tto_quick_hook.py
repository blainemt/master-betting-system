"""Lane 44: MLB third-time-through quick-hook leg-selection rules (CLA-353).

Pure Python 3 stdlib. Research only; synthetic data only through 2026-12-26.
No database, network, secrets, or real-betting edge claims.
"""

from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import math
import os
import random
import re
from datetime import date, timedelta

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
REJECTED_SPORTS = ("SOCCER", "TENNIS", "UFC", "MMA", "BOXING", "GOLF", "F1")

SYNTHETIC_START = date(2025, 11, 1)
MAX_SYNTHETIC_DATE = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)

MASTER_SEED = 440353
STAKE_DOLLARS = 10.0
N_SYNTHETIC_LEGS = 1200
LADDER_ORDER = ("100x", "250x", "500x", "1000x")

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

TTO_WEIGHTS = {
    "tto_penalty": 0.35,
    "workload": 0.20,
    "manager_hook": 0.20,
    "bullpen_freshness": 0.15,
    "lineup_quality": 0.10,
}
TTO_SCALES = {
    "tto_penalty_ops_span": 0.200,
    "pitch_baseline": 75.0,
    "pitch_span": 30.0,
    "bullpen_floor": 0.30,
    "bullpen_span": 0.60,
    "lineup_floor_ops": 0.720,
    "lineup_span_ops": 0.180,
}

# Synthetic ladder rules for Kalshi Protected Picks combos. Safer = lower
# target multiplier; tighter = higher target multiplier.
KALSHI_LADDERS = {
    "100x": {
        "target_multiplier": 100.0,
        "min_tto_support": 52.0,
        "min_prob": 0.54,
        "max_quote_shade": 1.03,
        "max_legs": 12,
        "player_cap_usd": 50.0,
        "ladder_cap_usd": 600.0,
    },
    "250x": {
        "target_multiplier": 250.0,
        "min_tto_support": 58.0,
        "min_prob": 0.56,
        "max_quote_shade": 1.01,
        "max_legs": 14,
        "player_cap_usd": 30.0,
        "ladder_cap_usd": 400.0,
    },
    "500x": {
        "target_multiplier": 500.0,
        "min_tto_support": 64.0,
        "min_prob": 0.58,
        "max_quote_shade": 1.00,
        "max_legs": 16,
        "player_cap_usd": 20.0,
        "ladder_cap_usd": 250.0,
    },
    "1000x": {
        "target_multiplier": 1000.0,
        "min_tto_support": 72.0,
        "min_prob": 0.60,
        "max_quote_shade": 0.98,
        "max_legs": 20,
        "player_cap_usd": 10.0,
        "ladder_cap_usd": 150.0,
    },
}

DABBLE_CONFIG = {
    "exact_legs": 16,
    "min_tto_support": 50.0,
    "min_prob": 0.52,
    "max_quote_shade": 1.05,
    "stake_dollars": 10.0,
    "max_exposure_per_player_usd": 10.0,
    "require_independence_flag": True,
    "require_distinct_events": True,
    "require_distinct_games": True,
    "require_distinct_players": True,
}

HARD_SUPPORT_FLOOR = 40.0

VETO_RULES = [
    "non_core_sport",
    "sport_not_mlb",
    "date_out_of_synthetic_span",
    "holdout_window_date",
    "injury_flag",
    "lineup_unconfirmed",
    "support_below_threshold",
    "prob_below_threshold",
    "quote_shade_above_max",
    "not_yes_player_prop",
    "missing_star_prot",
    "independence_flag_false",
    "duplicate_player",
    "duplicate_event",
    "duplicate_game",
    "player_rung_exposure_cap_reached",
    "ladder_exposure_cap_reached",
    "safer_ceiling_rung_capped_switch_player",
    "max_legs_reached",
    "dabble_player_exposure_cap_reached",
    "insufficient_eligible_legs",
]


class Lane44Error(ValueError):
    """Base error for Lane 44 validation failures."""


class NonCoreSportError(Lane44Error):
    """Raised for sports outside the core six."""


class HoldoutError(Lane44Error):
    """Raised for dates outside allowed synthetic span/holdout."""


class ComboRuleError(Lane44Error):
    """Raised when a Kalshi Protected Picks combo guard is breached."""


class DabbleRuleError(Lane44Error):
    """Raised when a Dabble exact-16 guard is breached."""


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _clip01(x):
    return max(0.0, min(1.0, float(x)))


def parse_iso_date(value):
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not _ISO_DATE_RE.match(value):
        raise Lane44Error(f"invalid ISO date: {value!r}")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise Lane44Error(f"invalid ISO date: {value!r}") from exc


def validate_synthetic_date(value):
    """Synthetic dates only 2025-11-01..2026-12-26; holdout rejected."""
    d = parse_iso_date(value)
    if HOLDOUT_START <= d <= HOLDOUT_END:
        raise HoldoutError(
            f"date {d.isoformat()} is inside holdout "
            f"{HOLDOUT_START.isoformat()}..{HOLDOUT_END.isoformat()}"
        )
    if d < SYNTHETIC_START or d > MAX_SYNTHETIC_DATE:
        raise HoldoutError(
            f"date {d.isoformat()} outside synthetic span "
            f"{SYNTHETIC_START.isoformat()}..{MAX_SYNTHETIC_DATE.isoformat()}"
        )
    return d


def validate_sport(sport):
    if not isinstance(sport, str):
        raise NonCoreSportError("sport must be a string")
    s = sport.strip().upper()
    if s not in CORE_SPORTS:
        raise NonCoreSportError(
            f"sport {sport!r} is not core-six ({', '.join(CORE_SPORTS)})"
        )
    return s


def validate_ladder(ladder):
    if ladder not in KALSHI_LADDERS:
        raise Lane44Error(f"unknown ladder rung: {ladder!r}")
    return ladder


# ---------------------------------------------------------------------------
# Manager TTO quick-hook index
# ---------------------------------------------------------------------------


def quick_hook_breakdown(
    tto3_ops,
    first_two_ops,
    projected_pitches,
    manager_hook_rate,
    bullpen_freshness,
    top3_ops,
):
    """Return component scores and synthetic Manager TTO Quick-Hook Index."""
    for name, val in (
        ("tto3_ops", tto3_ops),
        ("first_two_ops", first_two_ops),
        ("projected_pitches", projected_pitches),
        ("manager_hook_rate", manager_hook_rate),
        ("bullpen_freshness", bullpen_freshness),
        ("top3_ops", top3_ops),
    ):
        if not _is_num(val) or val < 0:
            raise Lane44Error(f"{name} must be a finite non-negative number")
    if not (0.0 <= manager_hook_rate <= 1.0):
        raise Lane44Error("manager_hook_rate must be in [0, 1]")
    if not (0.0 <= bullpen_freshness <= 1.0):
        raise Lane44Error("bullpen_freshness must be in [0, 1]")
    penalty_ops = tto3_ops - first_two_ops
    components = {
        "tto_penalty": _clip01(penalty_ops / TTO_SCALES["tto_penalty_ops_span"]),
        "workload": _clip01(
            (projected_pitches - TTO_SCALES["pitch_baseline"])
            / TTO_SCALES["pitch_span"]
        ),
        "manager_hook": _clip01(manager_hook_rate),
        "bullpen_freshness": _clip01(
            (bullpen_freshness - TTO_SCALES["bullpen_floor"])
            / TTO_SCALES["bullpen_span"]
        ),
        "lineup_quality": _clip01(
            (top3_ops - TTO_SCALES["lineup_floor_ops"])
            / TTO_SCALES["lineup_span_ops"]
        ),
    }
    weighted = sum(TTO_WEIGHTS[k] * components[k] for k in TTO_WEIGHTS)
    return {
        "index": 100.0 * weighted,
        "components": components,
        "tto3_minus_first2_ops": penalty_ops,
        "weights": dict(TTO_WEIGHTS),
    }


def quick_hook_index(
    tto3_ops,
    first_two_ops,
    projected_pitches,
    manager_hook_rate,
    bullpen_freshness,
    top3_ops,
):
    """Synthetic 0..100 index; higher = quicker manager hook at TTO3."""
    return quick_hook_breakdown(
        tto3_ops,
        first_two_ops,
        projected_pitches,
        manager_hook_rate,
        bullpen_freshness,
        top3_ops,
    )["index"]


def alignment_score(q_index, prop_side):
    """Map quick-hook index to quick-hook support for the selected prop side.

    UNDER pitcher strikeout/outs props benefit from a quick hook (support=Q).
    OVER props are exposed to the quick hook (support=100-Q).
    """
    if not _is_num(q_index) or not (0.0 <= q_index <= 100.0):
        raise Lane44Error("q_index must be in [0, 100]")
    if prop_side not in ("UNDER", "OVER"):
        raise Lane44Error("prop_side must be UNDER or OVER")
    return float(q_index) if prop_side == "UNDER" else 100.0 - float(q_index)


# ---------------------------------------------------------------------------
# Synthetic legs
# ---------------------------------------------------------------------------


def make_synthetic_leg(
    leg_id,
    game_date,
    player_id,
    game_id,
    event_id,
    prop_side,
    calibrated_prob,
    quote_shade,
    tto_features,
    injury_flag=False,
    lineup_confirmed=True,
    independence_flag=True,
    sport="MLB",
):
    sport_norm = validate_sport(sport)
    validate_synthetic_date(game_date)
    if prop_side not in ("UNDER", "OVER"):
        raise Lane44Error("prop_side must be UNDER or OVER")
    if not _is_num(calibrated_prob) or not (0.0 < calibrated_prob <= 1.0):
        raise Lane44Error("calibrated_prob must be in (0, 1]")
    if not _is_num(quote_shade) or quote_shade <= 0.0:
        raise Lane44Error("quote_shade must be positive")
    breakdown = quick_hook_breakdown(**tto_features)
    q = breakdown["index"]
    support = alignment_score(q, prop_side)
    return {
        "leg_id": str(leg_id),
        "sport": sport_norm,
        "game_date": game_date if isinstance(game_date, str) else game_date.isoformat(),
        "player_id": str(player_id),
        "game_id": str(game_id),
        "event_id": str(event_id),
        "market_type": "player_prop",
        "side": "YES",
        "ticker": f"SYN-{sport_norm}-{prop_side}-{player_id}-{leg_id}*PROT",
        "prop_side": prop_side,
        "calibrated_prob": float(calibrated_prob),
        "quote_shade": float(quote_shade),
        "decimal_multiplier": 1.0 / (float(calibrated_prob) * float(quote_shade)),
        "quick_hook_index": q,
        "tto_support_score": support,
        "tto_breakdown": breakdown,
        "injury_flag": bool(injury_flag),
        "lineup_confirmed": bool(lineup_confirmed),
        "independence_flag": bool(independence_flag),
    }


def generate_synthetic_legs(
    n_legs=N_SYNTHETIC_LEGS, seed=MASTER_SEED, start_date=SYNTHETIC_START, end_date=MAX_SYNTHETIC_DATE
):
    """Generate deterministic synthetic MLB legs; all dates <= 2026-12-26."""
    if not isinstance(n_legs, int) or n_legs <= 0:
        raise Lane44Error("n_legs must be positive int")
    start = parse_iso_date(start_date)
    end = parse_iso_date(end_date)
    validate_synthetic_date(start.isoformat())
    validate_synthetic_date(end.isoformat())
    if end < start:
        raise Lane44Error("end_date must be >= start_date")
    span = (end - start).days
    rng = random.Random(int(seed))
    legs = []
    for i in range(n_legs):
        d = start + timedelta(days=(i * span) // max(1, n_legs - 1))
        player_idx = i % 90
        prop_side = "UNDER" if rng.random() < 0.62 else "OVER"
        p = round(rng.uniform(0.50, 0.73), 4)
        shade = round(rng.uniform(0.94, 1.08), 4)
        first_two = round(rng.uniform(0.58, 0.82), 4)
        tto3 = round(first_two + rng.uniform(0.0, 0.22), 4)
        tto_features = {
            "tto3_ops": tto3,
            "first_two_ops": first_two,
            "projected_pitches": round(rng.uniform(62.0, 110.0), 2),
            "manager_hook_rate": round(rng.uniform(0.25, 0.90), 4),
            "bullpen_freshness": round(rng.uniform(0.25, 0.90), 4),
            "top3_ops": round(rng.uniform(0.68, 0.95), 4),
        }
        leg = make_synthetic_leg(
            leg_id=f"L{i:04d}",
            game_date=d.isoformat(),
            player_id=f"MLBP{player_idx:03d}",
            game_id=f"SYN-MLB-G{i:04d}",
            event_id=f"SYN-MLB-E{i:04d}",
            prop_side=prop_side,
            calibrated_prob=p,
            quote_shade=shade,
            tto_features=tto_features,
            injury_flag=rng.random() < 0.04,
            lineup_confirmed=rng.random() >= 0.06,
            independence_flag=True,
            sport="MLB",
        )
        legs.append(leg)
    return legs


# ---------------------------------------------------------------------------
# Guards: Kalshi Protected Picks/dollar and Dabble exact-16
# ---------------------------------------------------------------------------


def validate_kalshi_stake(stake):
    allowed = {"usd", "dollar", "dollars", "$"}
    rejected = {"contract", "contracts", "share", "shares", "unit", "units", "percent", "pct", "%"}
    if isinstance(stake, bool):
        raise ComboRuleError("stake bool is not dollar-denominated")
    if _is_num(stake):
        if stake <= 0:
            raise ComboRuleError("dollar stake must be positive")
        return {"amount": float(stake), "currency": "USD"}
    if not isinstance(stake, dict):
        raise ComboRuleError("stake must be positive dollars or USD mapping")
    for bad in ("contracts", "shares", "units", "percent"):
        if bad in stake:
            raise ComboRuleError(f"forbidden non-dollar stake field {bad!r}")
    amt = stake.get("amount")
    if not _is_num(amt) or amt <= 0:
        raise ComboRuleError("stake amount must be finite positive dollars")
    unit = stake.get("currency", stake.get("unit", stake.get("stake_unit")))
    if not isinstance(unit, str):
        raise ComboRuleError("stake unit must be explicit dollars")
    un = unit.strip().lower()
    if un in rejected or un not in allowed:
        raise ComboRuleError(f"dollar-only stake required; got {unit!r}")
    return {"amount": float(amt), "currency": "USD"}


def validate_kalshi_combo(legs, protected_picks_enabled, stake):
    if not protected_picks_enabled:
        raise ComboRuleError("Protected Picks must be enabled for Kalshi combos")
    if not isinstance(legs, (list, tuple)) or not legs:
        raise ComboRuleError("combo must have at least one leg")
    stake_norm = validate_kalshi_stake(stake)
    checked = []
    for idx, leg in enumerate(legs):
        if not isinstance(leg, dict):
            raise ComboRuleError("each leg must be dict")
        side = str(leg.get("side", "")).strip().upper()
        if side not in ("YES", "NO"):
            raise ComboRuleError(f"leg {idx} side must be YES/NO")
        mt = str(
            leg.get("market_type", "player_prop" if leg.get("is_player_prop") else "team")
        ).strip().lower()
        is_prop = mt in ("player_prop", "player", "player_props", "yes_player_prop") or bool(
            leg.get("is_player_prop")
        )
        ticker = str(leg.get("ticker", ""))
        prot = "*PROT" in ticker.upper() or bool(leg.get("prot"))
        if is_prop and side == "YES" and not prot:
            raise ComboRuleError(f"leg {idx} YES player prop missing *PROT")
        checked.append(
            {
                "index": idx,
                "side": side,
                "is_player_prop": is_prop,
                "prot_required": is_prop and side == "YES",
                "prot_marked": prot,
            }
        )
    return {
        "valid": True,
        "venue": "kalshi_combo",
        "n_legs": len(checked),
        "protected_picks_enabled": True,
        "stake": stake_norm,
        "stake_dollar_only": True,
        "legs": checked,
    }


def validate_dabble_slip(legs):
    if not isinstance(legs, (list, tuple)):
        raise DabbleRuleError("Dabble legs must be sequence")
    if len(legs) != DABBLE_CONFIG["exact_legs"]:
        raise DabbleRuleError(
            f"Dabble slips must have exactly {DABBLE_CONFIG['exact_legs']} legs; got {len(legs)}"
        )
    seen_events = set()
    seen_players = set()
    seen_games = set()
    flags = []
    for idx, leg in enumerate(legs):
        if not isinstance(leg, dict):
            raise DabbleRuleError("each Dabble leg must be dict")
        eid = leg.get("event_id")
        pid = leg.get("player_id")
        gid = leg.get("game_id")
        if eid is None or pid is None or gid is None:
            raise DabbleRuleError(f"leg {idx} needs event_id, player_id, game_id")
        if eid in seen_events:
            raise DabbleRuleError(f"duplicate event_id {eid!r} at leg {idx}")
        if pid in seen_players:
            raise DabbleRuleError(f"duplicate player_id {pid!r} at leg {idx}")
        if gid in seen_games:
            raise DabbleRuleError(f"duplicate game_id {gid!r} at leg {idx}")
        seen_events.add(eid)
        seen_players.add(pid)
        seen_games.add(gid)
        if leg.get("independence_flag") is not True:
            raise DabbleRuleError(f"leg {idx} missing explicit true independence_flag")
        flags.append({"index": idx, "event_id": eid, "independence_flag": True})
    return {
        "valid": True,
        "venue": "dabble_exact16",
        "n_legs": len(flags),
        "exact_16": True,
        "all_independent": True,
        "flags": flags,
    }


def validate_independence(legs):
    """Generic distinct player/game/event independence check for a combo."""
    errors = []
    seen_players, seen_games, seen_events = set(), set(), set()
    for idx, leg in enumerate(legs):
        pid = leg.get("player_id")
        gid = leg.get("game_id")
        eid = leg.get("event_id")
        if pid in seen_players:
            errors.append(f"duplicate_player_leg_{idx}")
        if gid in seen_games:
            errors.append(f"duplicate_game_leg_{idx}")
        if eid in seen_events:
            errors.append(f"duplicate_event_leg_{idx}")
        seen_players.add(pid)
        seen_games.add(gid)
        seen_events.add(eid)
    return {"valid": not errors, "errors": errors}


# ---------------------------------------------------------------------------
# Leg evaluation / vetoes
# ---------------------------------------------------------------------------


def _config_for_mode(mode, ladder=None):
    if mode == "kalshi":
        ladder = validate_ladder(ladder)
        return KALSHI_LADDERS[ladder]
    if mode == "dabble":
        return DABBLE_CONFIG
    raise Lane44Error("mode must be kalshi or dabble")


def evaluate_leg(leg, mode="kalshi", ladder="100x"):
    """Evaluate inclusion thresholds and vetoes; returns eligible + reasons."""
    cfg = _config_for_mode(mode, ladder)
    reasons = []
    if not isinstance(leg, dict):
        return {"eligible": False, "veto_reasons": ["invalid_leg"], "config": cfg}
    sport_raw = leg.get("sport", "")
    sport = str(sport_raw).strip().upper() if isinstance(sport_raw, str) else ""
    if sport not in CORE_SPORTS:
        reasons.append("non_core_sport")
    elif sport != "MLB":
        reasons.append("sport_not_mlb")
    date_val = leg.get("game_date")
    date_ok = True
    try:
        d = parse_iso_date(date_val)
        if HOLDOUT_START <= d <= HOLDOUT_END:
            reasons.append("holdout_window_date")
            date_ok = False
        elif d < SYNTHETIC_START or d > MAX_SYNTHETIC_DATE:
            reasons.append("date_out_of_synthetic_span")
            date_ok = False
    except Lane44Error:
        reasons.append("date_out_of_synthetic_span")
        date_ok = False
    if leg.get("injury_flag") is True:
        reasons.append("injury_flag")
    if leg.get("lineup_confirmed") is False:
        reasons.append("lineup_unconfirmed")
    if str(leg.get("market_type", "")).lower() not in ("player_prop", "player_props"):
        reasons.append("not_yes_player_prop")
    if str(leg.get("side", "")).upper() != "YES":
        reasons.append("not_yes_player_prop")
    ticker = str(leg.get("ticker", ""))
    if "*PROT" not in ticker.upper() and not bool(leg.get("prot")):
        reasons.append("missing_star_prot")
    if mode == "dabble":
        if leg.get("independence_flag") is not True:
            reasons.append("independence_flag_false")
    support = leg.get("tto_support_score")
    if not _is_num(support):
        reasons.append("support_below_threshold")
    else:
        if support < HARD_SUPPORT_FLOOR:
            reasons.append("support_below_threshold")
        if support < cfg["min_tto_support"] and "support_below_threshold" not in reasons:
            reasons.append("support_below_threshold")
    p = leg.get("calibrated_prob")
    if not _is_num(p) or p < cfg["min_prob"]:
        reasons.append("prob_below_threshold")
    shade = leg.get("quote_shade")
    if not _is_num(shade) or shade > cfg["max_quote_shade"] + 1e-12:
        reasons.append("quote_shade_above_max")
    return {
        "eligible": not reasons,
        "veto_reasons": reasons,
        "config": cfg,
        "date_checked": date_ok,
    }


# ---------------------------------------------------------------------------
# Exposure ledgers and selection engines
# ---------------------------------------------------------------------------


def empty_kalshi_exposure():
    return {"player_rung": {}, "ladder": {}}


def _copy_exposure(exposure):
    return copy.deepcopy(exposure) if exposure is not None else empty_kalshi_exposure()


def _leg_summary(leg):
    return {
        "leg_id": leg.get("leg_id"),
        "ticker": leg.get("ticker"),
        "player_id": leg.get("player_id"),
        "game_id": leg.get("game_id"),
        "event_id": leg.get("event_id"),
        "prop_side": leg.get("prop_side"),
        "calibrated_prob": leg.get("calibrated_prob"),
        "quote_shade": leg.get("quote_shade"),
        "quick_hook_index": leg.get("quick_hook_index"),
        "tto_support_score": leg.get("tto_support_score"),
        "decimal_multiplier": leg.get("decimal_multiplier"),
    }


def _serialize_kalshi_exposure(exp):
    return {
        "player_rung": {
            f"{player}|{rung}": round(float(amount), 6)
            for (player, rung), amount in sorted(exp["player_rung"].items())
        },
        "ladder": {k: round(float(v), 6) for k, v in sorted(exp["ladder"].items())},
    }


def select_kalshi_ladder(
    legs,
    ladder,
    exposure=None,
    stake_dollars=STAKE_DOLLARS,
    protected_picks_enabled=True,
):
    """Select legs for one Kalshi ladder with all thresholds/vetoes/caps."""
    ladder = validate_ladder(ladder)
    cfg = KALSHI_LADDERS[ladder]
    stake_norm = validate_kalshi_stake(stake_dollars)
    stake = stake_norm["amount"]
    exp = _copy_exposure(exposure)
    ranked = sorted(
        [leg for leg in legs if isinstance(leg, dict)],
        key=lambda l: (-(l.get("tto_support_score") or 0.0), str(l.get("leg_id"))),
    )
    selected = []
    vetoed = {}
    selected_ids = set()
    for leg in ranked:
        ev = evaluate_leg(leg, mode="kalshi", ladder=ladder)
        if not ev["eligible"]:
            for reason in ev["veto_reasons"]:
                vetoed[reason] = vetoed.get(reason, 0) + 1
            continue
        if len(selected) >= cfg["max_legs"]:
            vetoed["max_legs_reached"] = vetoed.get("max_legs_reached", 0) + 1
            continue
        pid = leg.get("player_id")
        gid = leg.get("game_id")
        eid = leg.get("event_id")
        # Independence against already-selected legs.
        dup = []
        if any(s.get("player_id") == pid for s in selected):
            dup.append("duplicate_player")
        if any(s.get("game_id") == gid for s in selected):
            dup.append("duplicate_game")
        if any(s.get("event_id") == eid for s in selected):
            dup.append("duplicate_event")
        if dup:
            for reason in dup:
                vetoed[reason] = vetoed.get(reason, 0) + 1
            continue
        # Ladder aggregate dollar cap.
        if exp["ladder"].get(ladder, 0.0) + stake > cfg["ladder_cap_usd"] + 1e-9:
            vetoed["ladder_exposure_cap_reached"] = (
                vetoed.get("ladder_exposure_cap_reached", 0) + 1
            )
            continue
        # Player cap at target rung.
        target_used = exp["player_rung"].get((pid, ladder), 0.0)
        if target_used + stake > cfg["player_cap_usd"] + 1e-9:
            vetoed["player_rung_exposure_cap_reached"] = (
                vetoed.get("player_rung_exposure_cap_reached", 0) + 1
            )
            continue
        # Ceiling-rung rule: if a safer qualified rung for this player is at
        # exposure cap, switch to a different player; never tighten same player.
        qualified_rungs = [
            r
            for r in LADDER_ORDER
            if evaluate_leg(leg, mode="kalshi", ladder=r)["eligible"]
        ]
        safer_blocked = False
        for safer in qualified_rungs:
            if LADDER_ORDER.index(safer) >= LADDER_ORDER.index(ladder):
                continue
            safer_cap = KALSHI_LADDERS[safer]["player_cap_usd"]
            safer_used = exp["player_rung"].get((pid, safer), 0.0)
            if safer_used >= safer_cap - 1e-9 or safer_used + stake > safer_cap + 1e-9:
                vetoed["safer_ceiling_rung_capped_switch_player"] = (
                    vetoed.get("safer_ceiling_rung_capped_switch_player", 0) + 1
                )
                safer_blocked = True
                break
        if safer_blocked:
            continue
        # Select and update dollar exposure ledger.
        selected.append(leg)
        selected_ids.add(leg.get("leg_id"))
        exp["player_rung"][(pid, ladder)] = target_used + stake
        exp["ladder"][ladder] = exp["ladder"].get(ladder, 0.0) + stake
    if selected:
        guards = validate_kalshi_combo(
            selected, protected_picks_enabled=protected_picks_enabled, stake=stake
        )
    else:
        guards = {"valid": False, "n_legs": 0, "error": "no_selected_legs"}
    proof = product_multiplier(selected)
    return {
        "ladder": ladder,
        "synthetic_only": True,
        "stake_dollars": stake,
        "target_multiplier": cfg["target_multiplier"],
        "selected_ids": [leg.get("leg_id") for leg in selected],
        "selected": [_leg_summary(leg) for leg in selected],
        "selected_count": len(selected),
        "vetoed_counts": dict(sorted(vetoed.items())),
        "synthetic_combo_multiplier": proof,
        "synthetic_combo_calibrated_joint_prob": product_probability(selected),
        "guards": guards,
        "independence": validate_independence(selected),
        "exposure_after": _serialize_kalshi_exposure(exp),
    }


def product_multiplier(legs):
    prod = 1.0
    for leg in legs:
        p = leg.get("calibrated_prob")
        s = leg.get("quote_shade")
        if not (_is_num(p) and _is_num(s) and p > 0 and s > 0):
            raise Lane44Error("leg needs positive calibrated_prob and quote_shade")
        prod *= 1.0 / (float(p) * float(s))
    return prod


def product_probability(legs):
    prod = 1.0
    for leg in legs:
        p = leg.get("calibrated_prob")
        if not _is_num(p):
            raise Lane44Error("leg needs numeric calibrated_prob")
        prod *= float(p)
    return prod


def empty_dabble_exposure():
    return {"player": {}, "slip": 0.0}


def select_dabble16(legs, exposure=None, stake_dollars=DABBLE_CONFIG["stake_dollars"]):
    """Select exactly 16 independent synthetic legs for a Dabble slip."""
    cfg = DABBLE_CONFIG
    stake = float(stake_dollars)
    if not _is_num(stake) or stake <= 0:
        raise Lane44Error("stake_dollars must be positive dollars")
    exp = copy.deepcopy(exposure) if exposure is not None else empty_dabble_exposure()
    ranked = sorted(
        [leg for leg in legs if isinstance(leg, dict)],
        key=lambda l: (-(l.get("tto_support_score") or 0.0), str(l.get("leg_id"))),
    )
    selected = []
    vetoed = {}
    for leg in ranked:
        if len(selected) >= cfg["exact_legs"]:
            break
        ev = evaluate_leg(leg, mode="dabble")
        if not ev["eligible"]:
            for reason in ev["veto_reasons"]:
                vetoed[reason] = vetoed.get(reason, 0) + 1
            continue
        pid, gid, eid = leg.get("player_id"), leg.get("game_id"), leg.get("event_id")
        dup = []
        if any(s.get("player_id") == pid for s in selected):
            dup.append("duplicate_player")
        if any(s.get("game_id") == gid for s in selected):
            dup.append("duplicate_game")
        if any(s.get("event_id") == eid for s in selected):
            dup.append("duplicate_event")
        if dup:
            for r in dup:
                vetoed[r] = vetoed.get(r, 0) + 1
            continue
        if exp["player"].get(pid, 0.0) + stake > cfg["max_exposure_per_player_usd"] + 1e-9:
            vetoed["dabble_player_exposure_cap_reached"] = (
                vetoed.get("dabble_player_exposure_cap_reached", 0) + 1
            )
            continue
        selected.append(leg)
        exp["player"][pid] = exp["player"].get(pid, 0.0) + stake
        exp["slip"] = exp.get("slip", 0.0) + stake
    complete = len(selected) == cfg["exact_legs"]
    guards = validate_dabble_slip(selected) if complete else None
    if not complete:
        vetoed["insufficient_eligible_legs"] = 1
    return {
        "venue": "dabble_exact16",
        "synthetic_only": True,
        "exact_legs_required": cfg["exact_legs"],
        "stake_dollars": stake,
        "selected_ids": [leg.get("leg_id") for leg in selected],
        "selected": [_leg_summary(leg) for leg in selected],
        "selected_count": len(selected),
        "complete": complete,
        "vetoed_counts": dict(sorted(vetoed.items())),
        "synthetic_combo_multiplier": product_multiplier(selected) if complete else None,
        "synthetic_combo_calibrated_joint_prob": product_probability(selected) if complete else None,
        "guards": guards,
        "independence": validate_independence(selected),
        "exposure_after": {
            "player": {k: round(float(v), 6) for k, v in sorted(exp["player"].items())},
            "slip": round(float(exp.get("slip", 0.0)), 6),
        },
    }


# ---------------------------------------------------------------------------
# Worked synthetic examples and results JSON
# ---------------------------------------------------------------------------


def _high_q_features():
    return {
        "tto3_ops": 0.98,
        "first_two_ops": 0.78,
        "projected_pitches": 104.0,
        "manager_hook_rate": 0.85,
        "bullpen_freshness": 0.85,
        "top3_ops": 0.90,
    }


def _mid_q_features():
    return {
        "tto3_ops": 0.88,
        "first_two_ops": 0.72,
        "projected_pitches": 88.0,
        "manager_hook_rate": 0.60,
        "bullpen_freshness": 0.60,
        "top3_ops": 0.81,
    }


def _low_q_features():
    return {
        "tto3_ops": 0.70,
        "first_two_ops": 0.65,
        "projected_pitches": 70.0,
        "manager_hook_rate": 0.30,
        "bullpen_freshness": 0.30,
        "top3_ops": 0.72,
    }


def worked_examples():
    """Hand-built synthetic examples covering thresholds, vetoes, caps, 16-leg."""
    high_leg = make_synthetic_leg(
        leg_id="EX-HIGH",
        game_date="2026-05-10",
        player_id="MLBP-HIGH",
        game_id="SYN-MLB-EXG1",
        event_id="SYN-MLB-EXE1",
        prop_side="UNDER",
        calibrated_prob=0.66,
        quote_shade=0.97,
        tto_features=_high_q_features(),
    )
    mid_leg = make_synthetic_leg(
        leg_id="EX-MID",
        game_date="2026-05-11",
        player_id="MLBP-MID",
        game_id="SYN-MLB-EXG2",
        event_id="SYN-MLB-EXE2",
        prop_side="UNDER",
        calibrated_prob=0.58,
        quote_shade=1.02,
        tto_features=_mid_q_features(),
    )
    low_leg = make_synthetic_leg(
        leg_id="EX-LOW",
        game_date="2026-05-12",
        player_id="MLBP-LOW",
        game_id="SYN-MLB-EXG3",
        event_id="SYN-MLB-EXE3",
        prop_side="UNDER",
        calibrated_prob=0.56,
        quote_shade=1.00,
        tto_features=_low_q_features(),
    )
    over_high_q = make_synthetic_leg(
        leg_id="EX-OVER-RISK",
        game_date="2026-05-13",
        player_id="MLBP-OVER",
        game_id="SYN-MLB-EXG4",
        event_id="SYN-MLB-EXE4",
        prop_side="OVER",
        calibrated_prob=0.60,
        quote_shade=0.99,
        tto_features=_high_q_features(),
    )
    injured = make_synthetic_leg(
        leg_id="EX-INJURED",
        game_date="2026-05-14",
        player_id="MLBP-INJ",
        game_id="SYN-MLB-EXG5",
        event_id="SYN-MLB-EXE5",
        prop_side="UNDER",
        calibrated_prob=0.66,
        quote_shade=0.97,
        tto_features=_high_q_features(),
        injury_flag=True,
    )
    unconfirmed = make_synthetic_leg(
        leg_id="EX-UNCONFIRMED",
        game_date="2026-05-15",
        player_id="MLBP-UNCONF",
        game_id="SYN-MLB-EXG6",
        event_id="SYN-MLB-EXE6",
        prop_side="UNDER",
        calibrated_prob=0.66,
        quote_shade=0.97,
        tto_features=_high_q_features(),
        lineup_confirmed=False,
    )
    rich_shade = make_synthetic_leg(
        leg_id="EX-BAD-SHADE",
        game_date="2026-05-16",
        player_id="MLBP-SHADE",
        game_id="SYN-MLB-EXG7",
        event_id="SYN-MLB-EXE7",
        prop_side="UNDER",
        calibrated_prob=0.66,
        quote_shade=1.10,
        tto_features=_high_q_features(),
    )
    low_prob = make_synthetic_leg(
        leg_id="EX-LOW-PROB",
        game_date="2026-05-17",
        player_id="MLBP-PROB",
        game_id="SYN-MLB-EXG8",
        event_id="SYN-MLB-EXE8",
        prop_side="UNDER",
        calibrated_prob=0.50,
        quote_shade=0.99,
        tto_features=_high_q_features(),
    )
    matrix_legs = [high_leg, mid_leg, low_leg, over_high_q, injured, unconfirmed, rich_shade, low_prob]
    threshold_matrix = []
    for leg in matrix_legs:
        row = {"leg_id": leg["leg_id"], "tto_support": leg["tto_support_score"], "prob": leg["calibrated_prob"], "shade": leg["quote_shade"]}
        for ladder in LADDER_ORDER:
            ev = evaluate_leg(leg, "kalshi", ladder)
            row[ladder] = {"eligible": ev["eligible"], "veto_reasons": ev["veto_reasons"]}
        threshold_matrix.append(row)

    # Exposure-cap / safer ceiling-rung switch example:
    # Player A qualifies for both 100x and 250x, but A's safer 100x rung is at
    # its $50 player cap. Requesting 250x must switch to Player B instead of
    # dropping A to the tighter 250x rung.
    cap_a = make_synthetic_leg(
        leg_id="EX-CAP-A",
        game_date="2026-06-01",
        player_id="MLBP-CAP-A",
        game_id="SYN-MLB-CAPG1",
        event_id="SYN-MLB-CAPE1",
        prop_side="UNDER",
        calibrated_prob=0.65,
        quote_shade=0.98,
        tto_features=_high_q_features(),
    )
    cap_b = make_synthetic_leg(
        leg_id="EX-CAP-B",
        game_date="2026-06-01",
        player_id="MLBP-CAP-B",
        game_id="SYN-MLB-CAPG2",
        event_id="SYN-MLB-CAPE2",
        prop_side="UNDER",
        calibrated_prob=0.65,
        quote_shade=0.98,
        tto_features=_high_q_features(),
    )
    cap_exposure = empty_kalshi_exposure()
    cap_exposure["player_rung"][("MLBP-CAP-A", "100x")] = 50.0  # at 100x player cap
    cap_selection = select_kalshi_ladder(
        [cap_a, cap_b], "250x", exposure=cap_exposure, stake_dollars=10.0
    )

    # Dabble exact-16 worked example with 18 independently flagged synthetic legs.
    dabble_pool = []
    for j in range(18):
        d = SYNTHETIC_START + timedelta(days=(j * 7) % 400)
        dabble_pool.append(
            make_synthetic_leg(
                leg_id=f"DB{j:02d}",
                game_date=d.isoformat(),
                player_id=f"MLBP-DB{j:02d}",
                game_id=f"SYN-MLB-DBG{j:02d}",
                event_id=f"SYN-MLB-DBE{j:02d}",
                prop_side="UNDER",
                calibrated_prob=0.62 + 0.002 * j,
                quote_shade=0.98 + 0.001 * j,
                tto_features=_high_q_features(),
                independence_flag=True,
            )
        )
    dabble_example = select_dabble16(dabble_pool, stake_dollars=10.0)

    # Duplicate event/game/player independence veto example.
    duplicate_legs = [dabble_pool[0], dabble_pool[1]]
    duplicate_same_event = copy.deepcopy(dabble_pool[2])
    duplicate_same_event["leg_id"] = "DB-DUP"
    duplicate_same_event["event_id"] = dabble_pool[0]["event_id"]
    dup_result = select_dabble16(
        [dabble_pool[0], dabble_pool[1], duplicate_same_event] + dabble_pool[3:],
        stake_dollars=10.0,
    )

    holdout_leg = make_synthetic_leg(
        leg_id="EX-HOLDOUT",
        game_date="2026-12-26",
        player_id="MLBP-HOLD",
        game_id="SYN-MLB-HOLDG",
        event_id="SYN-MLB-HOLDE",
        prop_side="UNDER",
        calibrated_prob=0.66,
        quote_shade=0.97,
        tto_features=_high_q_features(),
    )
    holdout_leg = dict(holdout_leg)
    holdout_leg["game_date"] = "2026-12-28"  # deliberately inject holdout date for veto demo

    return {
        "synthetic_only": True,
        "threshold_matrix": threshold_matrix,
        "tto_examples": {
            "high": {
                "quick_hook_index": high_leg["quick_hook_index"],
                "support_under": high_leg["tto_support_score"],
                "support_over": alignment_score(high_leg["quick_hook_index"], "OVER"),
            },
            "mid": {
                "quick_hook_index": mid_leg["quick_hook_index"],
                "support_under": mid_leg["tto_support_score"],
            },
            "low": {
                "quick_hook_index": low_leg["quick_hook_index"],
                "support_under": low_leg["tto_support_score"],
            },
            "over_high_q": {
                "quick_hook_index": over_high_q["quick_hook_index"],
                "support_over": over_high_q["tto_support_score"],
            },
        },
        "safer_ceiling_cap_switch": {
            "requested_ladder": "250x",
            "exposure_before_usd": {"MLBP-CAP-A|100x": 50.0},
            "selected_ids": cap_selection["selected_ids"],
            "vetoed_counts": cap_selection["vetoed_counts"],
            "rule": "A safer qualified rung at player cap blocks same player at tighter rung; switch to different player",
        },
        "dabble16_selection": {
            "selected_count": dabble_example["selected_count"],
            "complete": dabble_example["complete"],
            "selected_ids": dabble_example["selected_ids"],
            "guards_valid": bool(dabble_example["guards"] and dabble_example["guards"]["valid"]),
            "synthetic_combo_multiplier": dabble_example["synthetic_combo_multiplier"],
            "independence": dabble_example["independence"],
        },
        "independence_veto_example": {
            "selected_count": dup_result["selected_count"],
            "vetoed_counts": dup_result["vetoed_counts"],
            "duplicate_event_vetoed": "duplicate_event" in dup_result["vetoed_counts"],
        },
        "holdout_rejection_example": {
            "game_date": "2026-12-28",
            "evaluate_100x": evaluate_leg(holdout_leg, "kalshi", "100x"),
        },
    }


def _count_by_reason(legs, mode="kalshi", ladder="100x"):
    """Small summary helper (not part of selection)."""
    counts = {}
    for leg in legs:
        ev = evaluate_leg(leg, mode=mode, ladder=ladder)
        for r in ev["veto_reasons"] or ["eligible"]:
            counts[r] = counts.get(r, 0) + 1
    return counts


def build_results(seed=MASTER_SEED, n_legs=N_SYNTHETIC_LEGS):
    legs = generate_synthetic_legs(n_legs=n_legs, seed=seed)
    # Summary of generated synthetic universe (all dates strictly pre-holdout).
    dates = [leg["game_date"] for leg in legs]
    ladder_summaries = {}
    per_ladder_eligibility = {}
    for ladder in LADDER_ORDER:
        sel = select_kalshi_ladder(legs, ladder, stake_dollars=STAKE_DOLLARS)
        elig = [leg for leg in legs if evaluate_leg(leg, "kalshi", ladder)["eligible"]]
        per_ladder_eligibility[ladder] = len(elig)
        selected_support = [l["tto_support_score"] for l in sel["selected"]]
        selected_prob = [l["calibrated_prob"] for l in sel["selected"]]
        selected_shade = [l["quote_shade"] for l in sel["selected"]]
        ladder_summaries[ladder] = {
            "target_multiplier": sel["target_multiplier"],
            "stake_dollars": sel["stake_dollars"],
            "eligible_count": len(elig),
            "selected_count": sel["selected_count"],
            "vetoed_counts": sel["vetoed_counts"],
            "guards_valid": bool(sel["guards"] and sel["guards"]["valid"]),
            "independence_valid": sel["independence"]["valid"],
            "synthetic_combo_multiplier": sel["synthetic_combo_multiplier"],
            "synthetic_combo_calibrated_joint_prob": sel["synthetic_combo_calibrated_joint_prob"],
            "min_selected_support": min(selected_support) if selected_support else None,
            "min_selected_prob": min(selected_prob) if selected_prob else None,
            "max_selected_shade": max(selected_shade) if selected_shade else None,
            "exposure_used_usd": sel["exposure_after"]["ladder"].get(ladder, 0.0),
            "selected_examples": sel["selected"][:3],
        }
    dabble_sel = select_dabble16(legs, stake_dollars=DABBLE_CONFIG["stake_dollars"])
    results = {
        "lane": "lane44",
        "task": "CLA-353",
        "all_metrics_synthetic": True,
        "subject_lane31": {
            "present": False,
            "path": "outputs/lane31",
            "note": "outputs/lane31 not present in this worktree/computer; no prototype read; no disputes raised. Lane 44 adds explicit TTO quick-hook leg-selection rules for Kalshi Protected Picks ladders and Dabble exact-16 slips.",
        },
        "synthetic_data": {
            "seed": seed,
            "n_legs": len(legs),
            "start_date": min(dates),
            "end_date": max(dates),
            "holdout_rows": sum(
                1
                for d in dates
                if HOLDOUT_START.isoformat() <= d <= HOLDOUT_END.isoformat()
            ),
            "sports": sorted({leg["sport"] for leg in legs}),
        },
        "tto_index": {
            "name": "synthetic Manager TTO Quick-Hook Index",
            "direction": "0 = slow hook / trust starter longer; 100 = quick hook before/during third time through",
            "weights": TTO_WEIGHTS,
            "scales": TTO_SCALES,
            "alignment": {"UNDER": "support = Q (quick hook helps under)", "OVER": "support = 100 - Q"},
        },
        "rules": {
            "kalshi_guards": {
                "protected_picks_enabled": True,
                "star_prot_required_on_yes_player_props": True,
                "dollar_only_stakes": True,
                "synthetic_stake_dollars": STAKE_DOLLARS,
            },
            "kalshi_ladders": KALSHI_LADDERS,
            "dabble_config": DABBLE_CONFIG,
            "hard_support_floor": HARD_SUPPORT_FLOOR,
            "vetoes": VETO_RULES,
            "exposure_cap_rule": "per-player per-rung dollar cap and per-ladder aggregate cap; if a safer qualified ceiling rung is at player exposure cap, switch to a different player rather than tightening the same player.",
            "independence_rule": "distinct player_id, game_id, event_id in a combo; Dabble additionally exact 16 legs with explicit true independence_flag on every leg.",
            "ceiling_rung_rule": "If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung.",
        },
        "worked_examples": worked_examples(),
        "synthetic_selection_summary": {
            "per_ladder_eligibility_counts": per_ladder_eligibility,
            "kalshi_ladders": ladder_summaries,
            "dabble16": {
                "eligible_count": sum(
                    1 for leg in legs if evaluate_leg(leg, "dabble")["eligible"]
                ),
                "selected_count": dabble_sel["selected_count"],
                "complete": dabble_sel["complete"],
                "vetoed_counts": dabble_sel["vetoed_counts"],
                "guards_valid": bool(dabble_sel["guards"] and dabble_sel["guards"]["valid"]),
                "independence_valid": dabble_sel["independence"]["valid"],
                "synthetic_combo_multiplier": dabble_sel["synthetic_combo_multiplier"],
                "synthetic_combo_calibrated_joint_prob": dabble_sel["synthetic_combo_calibrated_joint_prob"],
                "stake_dollars": dabble_sel["stake_dollars"],
                "exposure_used_usd": dabble_sel["exposure_after"]["slip"],
            },
        },
        "verification": {
            "note": "All metrics are synthetic; no real data, no holdout, no real out-of-sample edge claimed.",
            "generated_by": "mlb_tto_quick_hook.py",
        },
    }
    return results


RESULTS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rules_results.json")


def write_results(results, path=RESULTS_PATH):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(results, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Lane 44 MLB TTO quick-hook rules")
    parser.add_argument("--seed", type=int, default=MASTER_SEED)
    parser.add_argument("--n-legs", type=int, default=N_SYNTHETIC_LEGS)
    parser.add_argument("--output", default=RESULTS_PATH)
    args = parser.parse_args(argv)
    results = build_results(seed=args.seed, n_legs=args.n_legs)
    write_results(results, args.output)
    print(f"wrote {args.output}")
    print(
        f"legs={results['synthetic_data']['n_legs']} "
        f"holdout_rows={results['synthetic_data']['holdout_rows']}"
    )
    for ladder in LADDER_ORDER:
        s = results["synthetic_selection_summary"]["kalshi_ladders"][ladder]
        print(
            f"{ladder}: eligible={s['eligible_count']} selected={s['selected_count']} "
            f"guards={s['guards_valid']} mult={s['synthetic_combo_multiplier']:.4f}"
        )
    ds = results["synthetic_selection_summary"]["dabble16"]
    print(
        f"dabble16: eligible={ds['eligible_count']} selected={ds['selected_count']} "
        f"complete={ds['complete']} guards={ds['guards_valid']}"
    )


if __name__ == "__main__":
    main()
