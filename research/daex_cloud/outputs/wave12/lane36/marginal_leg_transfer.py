"""Lane 36: synthetic cross-sport marginal-leg decision comparison (CLA-581).

Pure Python 3 stdlib. Core six sports only. Synthetic deterministic books only;
no database, no network, no secrets, no real-betting edge claims, and all
synthetic dates stay on or before 2026-12-26 (away from the holdout window).
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import random
import re
from datetime import date

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
REJECTED_SPORTS = ("SOCCER", "TENNIS", "UFC", "MMA", "BOXING", "GOLF", "F1")

SYNTHETIC_START = date(2025, 11, 1)
MAX_SYNTHETIC_DATE = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)

MASTER_SEED = 360581
N_BOOKS_DEFAULT = 1000
KALSHI_BASE_LEGS = 4
DABBLE_BASE_LEGS = 15
DABBLE_EXACT_LEGS = 16
STAKE_DOLLARS = 10.0

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Synthetic, deliberately varied p and quote-shade bands. Quote shade is
# (book implied probability) / (calibrated model probability): lower is a
# better payout for the bettor; shade = 1.0 is fair on the add leg alone.
SPORT_CONFIGS = {
    "NBA": {
        "p_band": (0.58, 0.72),
        "quote_band": (0.90, 0.98),
        "base_legs": KALSHI_BASE_LEGS,
    },
    "NFL": {
        "p_band": (0.54, 0.68),
        "quote_band": (0.96, 1.06),
        "base_legs": KALSHI_BASE_LEGS,
    },
    "NHL": {
        "p_band": (0.50, 0.66),
        "quote_band": (0.94, 1.12),
        "base_legs": KALSHI_BASE_LEGS,
    },
    "NCAAB": {
        "p_band": (0.56, 0.70),
        "quote_band": (0.98, 1.08),
        "base_legs": KALSHI_BASE_LEGS,
    },
    "NCAAF": {
        "p_band": (0.52, 0.67),
        "quote_band": (1.00, 1.10),
        "base_legs": KALSHI_BASE_LEGS,
    },
    "MLB": {
        "p_band": (0.55, 0.69),
        "quote_band": (1.04, 1.16),
        "base_legs": KALSHI_BASE_LEGS,
    },
}


class Lane36Error(ValueError):
    """Base error for Lane 36 validation failures."""


class NonCoreSportError(Lane36Error):
    """Raised for sports outside the core six."""


class HoldoutError(Lane36Error):
    """Raised for dates outside the allowed synthetic window."""


class ComboRuleError(Lane36Error):
    """Raised when a Kalshi combo guard is breached."""


class DabbleRuleError(Lane36Error):
    """Raised when a Dabble exact-16 guard is breached."""


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------


def _is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _require_prob(name, value):
    if not _is_number(value) or value <= 0.0 or value > 1.0:
        raise Lane36Error(f"{name} must be a finite probability in (0, 1]")
    return float(value)


def _require_positive(name, value):
    if not _is_number(value) or value <= 0.0:
        raise Lane36Error(f"{name} must be a finite positive number")
    return float(value)


def parse_iso_date(value):
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or not _ISO_DATE_RE.match(value):
        raise Lane36Error(f"invalid ISO date: {value!r}")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise Lane36Error(f"invalid ISO date: {value!r}") from exc


def validate_synthetic_date(value):
    """Allow synthetic dates only through 2026-12-26; reject holdout dates."""
    d = parse_iso_date(value)
    if HOLDOUT_START <= d <= HOLDOUT_END:
        raise HoldoutError(
            f"date {d.isoformat()} is inside the forbidden holdout window "
            f"{HOLDOUT_START.isoformat()}..{HOLDOUT_END.isoformat()}"
        )
    if d > MAX_SYNTHETIC_DATE:
        raise HoldoutError(
            f"date {d.isoformat()} exceeds synthetic max {MAX_SYNTHETIC_DATE.isoformat()}"
        )
    if d < SYNTHETIC_START:
        raise HoldoutError(
            f"date {d.isoformat()} precedes synthetic start {SYNTHETIC_START.isoformat()}"
        )
    return d


def validate_sport(sport):
    if not isinstance(sport, str):
        raise NonCoreSportError("sport must be a string")
    normalized = sport.strip().upper()
    if normalized not in CORE_SPORTS:
        raise NonCoreSportError(
            f"sport {sport!r} is not a core-six sport (allowed: {', '.join(CORE_SPORTS)})"
        )
    return normalized


def get_sport_config(sport):
    """Return a defensive copy of one core-six synthetic sport configuration."""
    key = validate_sport(sport)
    cfg = SPORT_CONFIGS[key]
    return {
        "sport": key,
        "p_band": tuple(cfg["p_band"]),
        "quote_band": tuple(cfg["quote_band"]),
        "base_legs": int(cfg["base_legs"]),
    }


# ---------------------------------------------------------------------------
# Kalshi and Dabble guards (synthetic combinations only)
# ---------------------------------------------------------------------------


def validate_kalshi_stake(stake):
    """Dollar-only stakes: numeric positive dollars or USD mapping."""
    allowed_units = {"usd", "dollar", "dollars", "$"}
    rejected_units = {
        "contract",
        "contracts",
        "share",
        "shares",
        "unit",
        "units",
        "percent",
        "pct",
        "%",
    }
    if isinstance(stake, bool):
        raise ComboRuleError("stake must be dollar-denominated, not bool")
    if _is_number(stake):
        if stake <= 0:
            raise ComboRuleError("stake dollars must be positive")
        return {"amount": float(stake), "currency": "USD"}
    if not isinstance(stake, dict):
        raise ComboRuleError("stake must be positive dollars or a USD mapping")
    for forbidden in ("contracts", "shares", "units", "percent"):
        if forbidden in stake:
            raise ComboRuleError(f"non-dollar stake field {forbidden!r} is forbidden")
    amount = stake.get("amount")
    if not _is_number(amount) or amount <= 0:
        raise ComboRuleError("stake amount must be finite and positive dollars")
    unit = stake.get("currency", stake.get("unit", stake.get("stake_unit")))
    if not isinstance(unit, str):
        raise ComboRuleError("stake currency/unit must be explicitly dollar-denominated")
    unit_norm = unit.strip().lower()
    if unit_norm in rejected_units or unit_norm not in allowed_units:
        raise ComboRuleError(f"dollar-only stake required; got unit {unit!r}")
    return {"amount": float(amount), "currency": "USD"}


def validate_kalshi_combo(legs, protected_picks_enabled, stake):
    """Protected Picks enabled, *PROT on YES player props, dollar-only stake."""
    if not protected_picks_enabled:
        raise ComboRuleError("Protected Picks must be enabled for Kalshi combos")
    if not isinstance(legs, (list, tuple)) or not legs:
        raise ComboRuleError("combo must contain at least one leg")
    normalized_stake = validate_kalshi_stake(stake)
    checked = []
    for idx, leg in enumerate(legs):
        if not isinstance(leg, dict):
            raise ComboRuleError("each leg must be a dict")
        side = str(leg.get("side", "")).strip().upper()
        if side not in ("YES", "NO"):
            raise ComboRuleError(f"leg {idx} side must be YES or NO")
        market_type = str(
            leg.get("market_type", "player_prop" if leg.get("is_player_prop") else "team")
        ).strip().lower()
        is_player_prop = market_type in (
            "player_prop",
            "player",
            "player_props",
            "yes_player_prop",
        ) or bool(leg.get("is_player_prop"))
        ticker = str(leg.get("ticker", ""))
        prot_marked = "*PROT" in ticker.upper() or bool(leg.get("prot"))
        if is_player_prop and side == "YES" and not prot_marked:
            raise ComboRuleError(
                f"leg {idx} YES player prop requires *PROT marker"
            )
        checked.append(
            {
                "index": idx,
                "side": side,
                "is_player_prop": is_player_prop,
                "prot_required": is_player_prop and side == "YES",
                "prot_marked": prot_marked,
            }
        )
    return {
        "valid": True,
        "venue": "kalshi_combo",
        "n_legs": len(checked),
        "protected_picks_enabled": True,
        "stake": normalized_stake,
        "stake_dollar_only": True,
        "legs": checked,
    }


def validate_dabble_slip(legs):
    """Dabble slips are exactly 16 legs with explicit true independence flags."""
    if not isinstance(legs, (list, tuple)):
        raise DabbleRuleError("Dabble slip legs must be a sequence")
    if len(legs) != DABBLE_EXACT_LEGS:
        raise DabbleRuleError(
            f"Dabble slips must have exactly {DABBLE_EXACT_LEGS} legs; got {len(legs)}"
        )
    seen_events = set()
    flags = []
    for idx, leg in enumerate(legs):
        if not isinstance(leg, dict):
            raise DabbleRuleError("each Dabble leg must be a dict")
        event_id = leg.get("event_id")
        if event_id is None:
            raise DabbleRuleError(f"leg {idx} missing event_id")
        if event_id in seen_events:
            raise DabbleRuleError(f"duplicate Dabble event_id {event_id!r} at leg {idx}")
        seen_events.add(event_id)
        flag = leg.get("independence_flag")
        if not isinstance(flag, bool) or flag is not True:
            raise DabbleRuleError(
                f"leg {idx} must carry explicit independence_flag=true for 16-leg slip"
            )
        flags.append({"index": idx, "event_id": event_id, "independence_flag": True})
    return {
        "valid": True,
        "venue": "dabble_16_leg",
        "n_legs": len(flags),
        "exact_16": True,
        "all_independent": True,
        "flags": flags,
    }


# ---------------------------------------------------------------------------
# Pricing / marginal-leg math
# ---------------------------------------------------------------------------


def leg_multiplier(prob, quote_shade):
    """Gross decimal return multiplier for one leg."""
    p = _require_prob("prob", prob)
    shade = _require_positive("quote_shade", quote_shade)
    return 1.0 / (p * shade)


def combo_multiplier(probabilities, quote_shades):
    """Product of gross decimal leg multipliers (independence assumed)."""
    if len(probabilities) != len(quote_shades):
        raise Lane36Error("probabilities and quote_shades length mismatch")
    if not probabilities:
        return 1.0
    prod = 1.0
    for p, shade in zip(probabilities, quote_shades):
        prod *= leg_multiplier(p, shade)
    return prod


def joint_hit_probability(
    probabilities, protected_flags=None, allowed_protected_misses=0
):
    """Joint hit probability under independent legs.

    With allowed_protected_misses=0 this is the plain product of probabilities.
    The optional protected-miss extension supports at most that many misses
    among protected legs (used only for guard/robustness tests; the primary
    Lane 36 comparison uses all-legs-must-hit independent product math).
    """
    probs = [_require_prob("probability", p) for p in probabilities]
    if not probs:
        return 1.0
    if not isinstance(allowed_protected_misses, int) or allowed_protected_misses < 0:
        raise Lane36Error("allowed_protected_misses must be a non-negative int")
    if protected_flags is None:
        protected_flags = [False] * len(probs)
    if len(protected_flags) != len(probs):
        raise Lane36Error("protected_flags length mismatch")
    if allowed_protected_misses == 0 or not any(protected_flags):
        return math.prod(probs)
    dp = [0.0] * (allowed_protected_misses + 1)
    dp[0] = 1.0
    unprotected_hit = 1.0
    for p, protected in zip(probs, protected_flags):
        if not protected:
            unprotected_hit *= p
            continue
        nxt = [0.0] * len(dp)
        for misses in range(len(dp)):
            nxt[misses] += dp[misses] * p
            if misses + 1 < len(dp):
                nxt[misses + 1] += dp[misses] * (1.0 - p)
        dp = nxt
    return unprotected_hit * sum(dp)


def marginal_leg_effect(
    base_probs,
    base_shades,
    add_prob,
    add_shade,
    stake_dollars=1.0,
    protected_flags=None,
    add_protected=False,
    allowed_protected_misses=0,
):
    """Compute exact marginal multiplier, joint-hit, EV and break-even effects."""
    if len(base_probs) != len(base_shades):
        raise Lane36Error("base_probs and base_shades length mismatch")
    if not base_probs:
        raise Lane36Error("base combo must have at least one leg")
    stake = _require_positive("stake_dollars", stake_dollars)
    base_probs = [_require_prob("base_prob", p) for p in base_probs]
    base_shades = [_require_positive("base_shade", s) for s in base_shades]
    add_p = _require_prob("add_prob", add_prob)
    add_s = _require_positive("add_shade", add_shade)
    if protected_flags is None:
        flags = [False] * len(base_probs)
    else:
        if len(protected_flags) != len(base_probs):
            raise Lane36Error("protected_flags length mismatch")
        flags = [bool(f) for f in protected_flags]

    base_hit = joint_hit_probability(
        base_probs, flags, allowed_protected_misses
    )
    combo_hit = joint_hit_probability(
        base_probs + [add_p],
        flags + [bool(add_protected)],
        allowed_protected_misses,
    )
    base_mult = combo_multiplier(base_probs, base_shades)
    add_mult = leg_multiplier(add_p, add_s)
    combo_mult = base_mult * add_mult
    delta_multiplier = combo_mult - base_mult
    delta_joint_hit = combo_hit - base_hit

    base_ev = base_hit * base_mult - 1.0
    combo_ev = combo_hit * combo_mult - 1.0
    delta_ev = combo_ev - base_ev

    base_break_even = 1.0 / base_mult
    combo_break_even = 1.0 / combo_mult
    add_break_even = 1.0 / add_mult
    return {
        "base_calibrated_hit_prob": base_hit,
        "combo_calibrated_hit_prob": combo_hit,
        "delta_joint_hit_prob": delta_joint_hit,
        "add_leg_calibrated_hit_prob": add_p,
        "base_multiplier": base_mult,
        "add_leg_multiplier": add_mult,
        "combo_multiplier": combo_mult,
        "delta_multiplier": delta_multiplier,
        "base_ev_per_dollar": base_ev,
        "combo_ev_per_dollar": combo_ev,
        "delta_ev_per_dollar": delta_ev,
        "delta_ev_dollars": delta_ev * stake,
        "base_break_even_prob": base_break_even,
        "combo_break_even_prob": combo_break_even,
        "add_leg_break_even_prob": add_break_even,
        "base_calibration_edge": base_hit - base_break_even,
        "combo_calibration_edge": combo_hit - combo_break_even,
        "add_leg_calibration_edge": add_p - add_break_even,
        "stake_dollars": stake,
        "add_decision": bool(delta_ev > 1e-12),
        "combo_positive_ev": bool(combo_ev > 1e-12),
    }


def quote_band_decisions(
    base_probs,
    base_shades,
    add_prob,
    quote_band,
    stake_dollars=1.0,
):
    """Evaluate the same base/add leg at the low, mid and high quote shade."""
    if not isinstance(quote_band, (list, tuple)) or len(quote_band) != 2:
        raise Lane36Error("quote_band must be a (low, high) pair")
    low, high = float(quote_band[0]), float(quote_band[1])
    if low <= 0 or high < low:
        raise Lane36Error("quote_band must satisfy 0 < low <= high")
    mid = 0.5 * (low + high)
    out = {}
    for label, shade in (("low", low), ("mid", mid), ("high", high)):
        effect = marginal_leg_effect(
            base_probs, base_shades, add_prob, shade, stake_dollars=stake_dollars
        )
        out[f"add_decision_at_{label}_shade"] = effect["add_decision"]
        out[f"delta_ev_at_{label}_shade"] = effect["delta_ev_per_dollar"]
    out["mid_shade"] = mid
    out["decision_flips_within_band"] = (
        out["add_decision_at_low_shade"] != out["add_decision_at_high_shade"]
    )
    return out


# ---------------------------------------------------------------------------
# Synthetic leg and book builders
# ---------------------------------------------------------------------------


def make_kalshi_leg(sport, leg_index, prob, quote_shade):
    sport_key = validate_sport(sport)
    p = _require_prob("prob", prob)
    s = _require_positive("quote_shade", quote_shade)
    return {
        "sport": sport_key,
        "market_type": "player_prop",
        "side": "YES",
        "ticker": f"SYN-{sport_key}-P{int(leg_index)}*PROT",
        "prot": True,
        "calibrated_prob": p,
        "quote_shade": s,
        "decimal_multiplier": leg_multiplier(p, s),
    }


def make_dabble_leg(sport, leg_index, prob, quote_shade):
    sport_key = validate_sport(sport)
    p = _require_prob("prob", prob)
    s = _require_positive("quote_shade", quote_shade)
    idx = int(leg_index)
    return {
        "sport": sport_key,
        "market_type": "player_prop",
        "side": "YES",
        "event_id": f"SYN-{sport_key}-EVENT-{idx:03d}",
        "independence_flag": True,
        "calibrated_prob": p,
        "quote_shade": s,
        "decimal_multiplier": leg_multiplier(p, s),
    }


def _sport_seed(sport, seed):
    return int(seed) + (CORE_SPORTS.index(validate_sport(sport)) + 1) * 100003


def generate_sport_books(
    sport,
    n_books=N_BOOKS_DEFAULT,
    seed=MASTER_SEED,
    base_legs=None,
    quote_band=None,
    p_band=None,
):
    """Generate deterministic synthetic base+add-leg books for one sport."""
    cfg = get_sport_config(sport)
    if not isinstance(n_books, int) or n_books <= 0:
        raise Lane36Error("n_books must be a positive integer")
    n_base = int(base_legs if base_legs is not None else cfg["base_legs"])
    if n_base <= 0:
        raise Lane36Error("base_legs must be positive")
    qband = tuple(quote_band) if quote_band is not None else cfg["quote_band"]
    pband = tuple(p_band) if p_band is not None else cfg["p_band"]
    if len(qband) != 2 or qband[0] <= 0 or qband[1] < qband[0]:
        raise Lane36Error("quote_band must satisfy 0 < low <= high")
    if len(pband) != 2 or pband[0] <= 0 or pband[1] > 1 or pband[1] < pband[0]:
        raise Lane36Error("p_band must satisfy 0 < low <= high <= 1")
    rng = random.Random(_sport_seed(cfg["sport"], seed))
    books = []
    for idx in range(n_books):
        base_probs = [rng.uniform(*pband) for _ in range(n_base)]
        base_shades = [rng.uniform(*qband) for _ in range(n_base)]
        add_prob = rng.uniform(*pband)
        add_shade = rng.uniform(*qband)
        books.append(
            {
                "sport": cfg["sport"],
                "book_id": f"{cfg['sport']}-BOOK-{idx:05d}",
                "base_probs": base_probs,
                "base_shades": base_shades,
                "add_prob": add_prob,
                "add_shade": add_shade,
                "quote_band": qband,
                "p_band": pband,
            }
        )
    return books


# ---------------------------------------------------------------------------
# Aggregated evaluation and CSV writer
# ---------------------------------------------------------------------------


def _mean(values):
    return sum(values) / len(values) if values else 0.0


def evaluate_sport(
    sport,
    n_books=N_BOOKS_DEFAULT,
    seed=MASTER_SEED,
    base_legs=None,
    quote_band=None,
    stake_dollars=STAKE_DOLLARS,
):
    """Evaluate Kalshi-style marginal leg effects for one synthetic sport."""
    cfg = get_sport_config(sport)
    n_base = int(base_legs if base_legs is not None else cfg["base_legs"])
    qband = tuple(quote_band) if quote_band is not None else cfg["quote_band"]
    books = generate_sport_books(
        cfg["sport"],
        n_books=n_books,
        seed=seed,
        base_legs=n_base,
        quote_band=qband,
    )
    effects = []
    valid_guard = 0
    for book in books:
        effect = marginal_leg_effect(
            book["base_probs"],
            book["base_shades"],
            book["add_prob"],
            book["add_shade"],
            stake_dollars=stake_dollars,
        )
        band = quote_band_decisions(
            book["base_probs"],
            book["base_shades"],
            book["add_prob"],
            qband,
            stake_dollars=stake_dollars,
        )
        effect.update(band)
        effects.append(effect)
        legs = [
            make_kalshi_leg(cfg["sport"], j, p, s)
            for j, (p, s) in enumerate(zip(book["base_probs"], book["base_shades"]))
        ]
        legs.append(
            make_kalshi_leg(cfg["sport"], n_base, book["add_prob"], book["add_shade"])
        )
        validate_kalshi_combo(legs, protected_picks_enabled=True, stake=stake_dollars)
        valid_guard += 1

    def mean_field(name):
        return _mean([e[name] for e in effects])

    add_rate_actual = _mean([1.0 if e["add_decision"] else 0.0 for e in effects])
    add_rate_low = _mean(
        [1.0 if e["add_decision_at_low_shade"] else 0.0 for e in effects]
    )
    add_rate_mid = _mean(
        [1.0 if e["add_decision_at_mid_shade"] else 0.0 for e in effects]
    )
    add_rate_high = _mean(
        [1.0 if e["add_decision_at_high_shade"] else 0.0 for e in effects]
    )
    flip_rate = _mean([1.0 if e["decision_flips_within_band"] else 0.0 for e in effects])
    summary = {
        "sport": cfg["sport"],
        "synthetic_only": True,
        "venue": "kalshi_protected_base4_to5",
        "n_books": len(books),
        "base_legs": n_base,
        "combo_legs": n_base + 1,
        "p_band_lo": cfg["p_band"][0],
        "p_band_hi": cfg["p_band"][1],
        "quote_band_lo": qband[0],
        "quote_band_hi": qband[1],
        "stake_dollars": float(stake_dollars),
        "mean_base_calibrated_hit_prob": mean_field("base_calibrated_hit_prob"),
        "mean_combo_calibrated_hit_prob": mean_field("combo_calibrated_hit_prob"),
        "mean_delta_joint_hit_prob": mean_field("delta_joint_hit_prob"),
        "mean_base_multiplier": mean_field("base_multiplier"),
        "mean_add_leg_multiplier": mean_field("add_leg_multiplier"),
        "mean_combo_multiplier": mean_field("combo_multiplier"),
        "mean_delta_multiplier": mean_field("delta_multiplier"),
        "mean_base_ev_per_dollar": mean_field("base_ev_per_dollar"),
        "mean_combo_ev_per_dollar": mean_field("combo_ev_per_dollar"),
        "mean_delta_ev_per_dollar": mean_field("delta_ev_per_dollar"),
        "mean_delta_ev_dollars": mean_field("delta_ev_dollars"),
        "mean_base_break_even_prob": mean_field("base_break_even_prob"),
        "mean_combo_break_even_prob": mean_field("combo_break_even_prob"),
        "mean_combo_calibration_edge": mean_field("combo_calibration_edge"),
        "mean_base_calibration_edge": mean_field("base_calibration_edge"),
        "mean_delta_ev_at_band_low": mean_field("delta_ev_at_low_shade"),
        "mean_delta_ev_at_band_mid": mean_field("delta_ev_at_mid_shade"),
        "mean_delta_ev_at_band_high": mean_field("delta_ev_at_high_shade"),
        "add_rate_actual_quote": add_rate_actual,
        "add_rate_at_band_low": add_rate_low,
        "add_rate_at_band_mid": add_rate_mid,
        "add_rate_at_band_high": add_rate_high,
        "decision_flip_rate_within_band": flip_rate,
        "decision_changes_with_quote_band": add_rate_low != add_rate_high,
        "kalshi_guard_valid_rate": valid_guard / len(books) if books else 0.0,
    }
    return summary


def evaluate_sport_dabble16(
    sport,
    n_books=N_BOOKS_DEFAULT,
    seed=MASTER_SEED,
    quote_band=None,
    stake_dollars=STAKE_DOLLARS,
):
    """Dabble exact-16 sensitivity: base 15 legs plus one add leg = 16 legs."""
    cfg = get_sport_config(sport)
    qband = tuple(quote_band) if quote_band is not None else cfg["quote_band"]
    books = generate_sport_books(
        cfg["sport"],
        n_books=n_books,
        seed=int(seed) + 500009,
        base_legs=DABBLE_BASE_LEGS,
        quote_band=qband,
    )
    effects = []
    valid_guard = 0
    for book in books:
        effect = marginal_leg_effect(
            book["base_probs"],
            book["base_shades"],
            book["add_prob"],
            book["add_shade"],
            stake_dollars=stake_dollars,
        )
        band = quote_band_decisions(
            book["base_probs"],
            book["base_shades"],
            book["add_prob"],
            qband,
            stake_dollars=stake_dollars,
        )
        effect.update(band)
        effects.append(effect)
        legs = [
            make_dabble_leg(cfg["sport"], j, p, s)
            for j, (p, s) in enumerate(zip(book["base_probs"], book["base_shades"]))
        ]
        legs.append(
            make_dabble_leg(cfg["sport"], DABBLE_BASE_LEGS, book["add_prob"], book["add_shade"])
        )
        validate_dabble_slip(legs)
        valid_guard += 1

    def mean_field(name):
        return _mean([e[name] for e in effects])

    add_rate_actual = _mean([1.0 if e["add_decision"] else 0.0 for e in effects])
    add_rate_low = _mean(
        [1.0 if e["add_decision_at_low_shade"] else 0.0 for e in effects]
    )
    add_rate_high = _mean(
        [1.0 if e["add_decision_at_high_shade"] else 0.0 for e in effects]
    )
    flip_rate = _mean([1.0 if e["decision_flips_within_band"] else 0.0 for e in effects])
    return {
        "sport": cfg["sport"],
        "synthetic_only": True,
        "venue": "dabble_exact16_15_to_16",
        "n_books": len(books),
        "base_legs": DABBLE_BASE_LEGS,
        "combo_legs": DABBLE_EXACT_LEGS,
        "quote_band_lo": qband[0],
        "quote_band_hi": qband[1],
        "mean_base_calibrated_hit_prob": mean_field("base_calibrated_hit_prob"),
        "mean_combo_calibrated_hit_prob": mean_field("combo_calibrated_hit_prob"),
        "mean_delta_joint_hit_prob": mean_field("delta_joint_hit_prob"),
        "mean_base_multiplier": mean_field("base_multiplier"),
        "mean_add_leg_multiplier": mean_field("add_leg_multiplier"),
        "mean_combo_multiplier": mean_field("combo_multiplier"),
        "mean_delta_multiplier": mean_field("delta_multiplier"),
        "mean_base_ev_per_dollar": mean_field("base_ev_per_dollar"),
        "mean_combo_ev_per_dollar": mean_field("combo_ev_per_dollar"),
        "mean_delta_ev_per_dollar": mean_field("delta_ev_per_dollar"),
        "mean_delta_ev_dollars": mean_field("delta_ev_dollars"),
        "mean_base_break_even_prob": mean_field("base_break_even_prob"),
        "mean_combo_break_even_prob": mean_field("combo_break_even_prob"),
        "mean_combo_calibration_edge": mean_field("combo_calibration_edge"),
        "add_rate_actual_quote": add_rate_actual,
        "add_rate_at_band_low": add_rate_low,
        "add_rate_at_band_high": add_rate_high,
        "decision_flip_rate_within_band": flip_rate,
        "decision_changes_with_quote_band": add_rate_low != add_rate_high,
        "dabble_guard_valid_rate": valid_guard / len(books) if books else 0.0,
    }


CSV_FIELDS = [
    "sport",
    "synthetic_only",
    "n_books",
    "stake_dollars",
    "p_band_lo",
    "p_band_hi",
    "quote_band_lo",
    "quote_band_hi",
    "kalshi_base_legs",
    "kalshi_combo_legs",
    "kalshi_mean_base_calibrated_hit_prob",
    "kalshi_mean_combo_calibrated_hit_prob",
    "kalshi_mean_delta_joint_hit_prob",
    "kalshi_mean_base_multiplier",
    "kalshi_mean_add_leg_multiplier",
    "kalshi_mean_combo_multiplier",
    "kalshi_mean_delta_multiplier",
    "kalshi_mean_base_ev_per_dollar",
    "kalshi_mean_combo_ev_per_dollar",
    "kalshi_mean_delta_ev_per_dollar",
    "kalshi_mean_delta_ev_dollars",
    "kalshi_mean_base_break_even_prob",
    "kalshi_mean_combo_break_even_prob",
    "kalshi_mean_base_calibration_edge",
    "kalshi_mean_combo_calibration_edge",
    "kalshi_mean_delta_ev_at_band_low",
    "kalshi_mean_delta_ev_at_band_mid",
    "kalshi_mean_delta_ev_at_band_high",
    "kalshi_add_rate_actual_quote",
    "kalshi_add_rate_at_band_low",
    "kalshi_add_rate_at_band_mid",
    "kalshi_add_rate_at_band_high",
    "kalshi_decision_flip_rate_within_band",
    "kalshi_decision_changes_with_quote_band",
    "kalshi_guard_valid_rate",
    "dabble_base_legs",
    "dabble_combo_legs",
    "dabble_mean_base_calibrated_hit_prob",
    "dabble_mean_combo_calibrated_hit_prob",
    "dabble_mean_delta_joint_hit_prob",
    "dabble_mean_base_multiplier",
    "dabble_mean_add_leg_multiplier",
    "dabble_mean_combo_multiplier",
    "dabble_mean_delta_multiplier",
    "dabble_mean_base_ev_per_dollar",
    "dabble_mean_combo_ev_per_dollar",
    "dabble_mean_delta_ev_per_dollar",
    "dabble_mean_delta_ev_dollars",
    "dabble_mean_base_break_even_prob",
    "dabble_mean_combo_break_even_prob",
    "dabble_mean_combo_calibration_edge",
    "dabble_add_rate_actual_quote",
    "dabble_add_rate_at_band_low",
    "dabble_add_rate_at_band_high",
    "dabble_decision_flip_rate_within_band",
    "dabble_decision_changes_with_quote_band",
    "dabble_guard_valid_rate",
]


def compare_sports(n_books=N_BOOKS_DEFAULT, seed=MASTER_SEED):
    """Return one combined comparison row per core-six sport."""
    rows = []
    for sport in CORE_SPORTS:
        k = evaluate_sport(sport, n_books=n_books, seed=seed)
        d = evaluate_sport_dabble16(sport, n_books=n_books, seed=seed)
        row = {
            "sport": sport,
            "synthetic_only": True,
            "n_books": n_books,
            "stake_dollars": STAKE_DOLLARS,
            "p_band_lo": k["p_band_lo"],
            "p_band_hi": k["p_band_hi"],
            "quote_band_lo": k["quote_band_lo"],
            "quote_band_hi": k["quote_band_hi"],
            "kalshi_base_legs": k["base_legs"],
            "kalshi_combo_legs": k["combo_legs"],
            "kalshi_mean_base_calibrated_hit_prob": k["mean_base_calibrated_hit_prob"],
            "kalshi_mean_combo_calibrated_hit_prob": k["mean_combo_calibrated_hit_prob"],
            "kalshi_mean_delta_joint_hit_prob": k["mean_delta_joint_hit_prob"],
            "kalshi_mean_base_multiplier": k["mean_base_multiplier"],
            "kalshi_mean_add_leg_multiplier": k["mean_add_leg_multiplier"],
            "kalshi_mean_combo_multiplier": k["mean_combo_multiplier"],
            "kalshi_mean_delta_multiplier": k["mean_delta_multiplier"],
            "kalshi_mean_base_ev_per_dollar": k["mean_base_ev_per_dollar"],
            "kalshi_mean_combo_ev_per_dollar": k["mean_combo_ev_per_dollar"],
            "kalshi_mean_delta_ev_per_dollar": k["mean_delta_ev_per_dollar"],
            "kalshi_mean_delta_ev_dollars": k["mean_delta_ev_dollars"],
            "kalshi_mean_base_break_even_prob": k["mean_base_break_even_prob"],
            "kalshi_mean_combo_break_even_prob": k["mean_combo_break_even_prob"],
            "kalshi_mean_base_calibration_edge": k["mean_base_calibration_edge"],
            "kalshi_mean_combo_calibration_edge": k["mean_combo_calibration_edge"],
            "kalshi_mean_delta_ev_at_band_low": k["mean_delta_ev_at_band_low"],
            "kalshi_mean_delta_ev_at_band_mid": k["mean_delta_ev_at_band_mid"],
            "kalshi_mean_delta_ev_at_band_high": k["mean_delta_ev_at_band_high"],
            "kalshi_add_rate_actual_quote": k["add_rate_actual_quote"],
            "kalshi_add_rate_at_band_low": k["add_rate_at_band_low"],
            "kalshi_add_rate_at_band_mid": k["add_rate_at_band_mid"],
            "kalshi_add_rate_at_band_high": k["add_rate_at_band_high"],
            "kalshi_decision_flip_rate_within_band": k["decision_flip_rate_within_band"],
            "kalshi_decision_changes_with_quote_band": k[
                "decision_changes_with_quote_band"
            ],
            "kalshi_guard_valid_rate": k["kalshi_guard_valid_rate"],
            "dabble_base_legs": d["base_legs"],
            "dabble_combo_legs": d["combo_legs"],
            "dabble_mean_base_calibrated_hit_prob": d["mean_base_calibrated_hit_prob"],
            "dabble_mean_combo_calibrated_hit_prob": d["mean_combo_calibrated_hit_prob"],
            "dabble_mean_delta_joint_hit_prob": d["mean_delta_joint_hit_prob"],
            "dabble_mean_base_multiplier": d["mean_base_multiplier"],
            "dabble_mean_add_leg_multiplier": d["mean_add_leg_multiplier"],
            "dabble_mean_combo_multiplier": d["mean_combo_multiplier"],
            "dabble_mean_delta_multiplier": d["mean_delta_multiplier"],
            "dabble_mean_base_ev_per_dollar": d["mean_base_ev_per_dollar"],
            "dabble_mean_combo_ev_per_dollar": d["mean_combo_ev_per_dollar"],
            "dabble_mean_delta_ev_per_dollar": d["mean_delta_ev_per_dollar"],
            "dabble_mean_delta_ev_dollars": d["mean_delta_ev_dollars"],
            "dabble_mean_base_break_even_prob": d["mean_base_break_even_prob"],
            "dabble_mean_combo_break_even_prob": d["mean_combo_break_even_prob"],
            "dabble_mean_combo_calibration_edge": d["mean_combo_calibration_edge"],
            "dabble_add_rate_actual_quote": d["add_rate_actual_quote"],
            "dabble_add_rate_at_band_low": d["add_rate_at_band_low"],
            "dabble_add_rate_at_band_high": d["add_rate_at_band_high"],
            "dabble_decision_flip_rate_within_band": d[
                "decision_flip_rate_within_band"
            ],
            "dabble_decision_changes_with_quote_band": d[
                "decision_changes_with_quote_band"
            ],
            "dabble_guard_valid_rate": d["dabble_guard_valid_rate"],
        }
        rows.append(row)
    return rows


def _csv_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.6f}"
    return value


def write_sport_comparison_csv(rows, output_path):
    """Write LF-only sport_comparison.csv with stable header order."""
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w", encoding="utf-8", newline="\n") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(CSV_FIELDS)
        for row in rows:
            missing = [f for f in CSV_FIELDS if f not in row]
            if missing:
                raise Lane36Error(f"row missing CSV fields: {missing}")
            writer.writerow([_csv_value(row[f]) for f in CSV_FIELDS])
    return output_path


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Lane 36 synthetic cross-sport marginal leg comparison"
    )
    parser.add_argument("--n-books", type=int, default=N_BOOKS_DEFAULT)
    parser.add_argument("--seed", type=int, default=MASTER_SEED)
    parser.add_argument(
        "--output",
        default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "sport_comparison.csv"),
    )
    args = parser.parse_args(argv)
    rows = compare_sports(n_books=args.n_books, seed=args.seed)
    out = write_sport_comparison_csv(rows, args.output)
    print(f"wrote {out} ({len(rows)} synthetic sport rows, n_books={args.n_books})")
    for row in rows:
        print(
            f"{row['sport']}: delta_mult={row['kalshi_mean_delta_multiplier']:.4f} "
            f"delta_hit={row['kalshi_mean_delta_joint_hit_prob']:.4f} "
            f"delta_ev=${row['kalshi_mean_delta_ev_dollars']:.4f} "
            f"add_rate={row['kalshi_add_rate_actual_quote']:.3f}"
        )


if __name__ == "__main__":
    main()
