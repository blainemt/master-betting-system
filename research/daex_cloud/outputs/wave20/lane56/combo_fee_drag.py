#!/usr/bin/env python3
"""Synthetic combo-multiplier, correlation, and taker-fee drag check (Lane 56).

Research only. All tickets, prices, dates, and metrics are synthetic.
Never submits orders, never calls a network, never touches a live database.
"""

from __future__ import annotations

import copy
import csv
import math
from datetime import date
from pathlib import Path
from typing import Any, Iterable

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
LEG_COUNTS = (2, 3, 5, 8)
PRODUCTS = ("KALSHI_COMBO", "DABBLE_SLIP")
REQUIRED_DABBLE_LEGS = 16
FEE_RATE = 0.07
PROTECTED_YES = "YES *PROT"
NO_SIDE = "NO"
DATE_CAP = date(2026, 12, 26)
HOLDOUT_FIRST = date(2026, 12, 28)
HOLDOUT_LAST = date(2027, 2, 25)

STATUS_VALID = "VALID"
STATUS_REJECTED = "REJECTED"

SPORT_DATES = {
    "NBA": "2026-11-03",
    "NFL": "2026-11-14",
    "NHL": "2026-11-27",
    "NCAAB": "2026-12-05",
    "NCAAF": "2026-12-15",
    "MLB": "2026-12-22",
}
SPORT_BASE_PRICE = {
    "NBA": 0.56,
    "NFL": 0.60,
    "NHL": 0.64,
    "NCAAB": 0.58,
    "NCAAF": 0.62,
    "MLB": 0.54,
}
SPORT_RHO_HIGH = {
    "NBA": 0.12,
    "NFL": 0.14,
    "NHL": 0.10,
    "NCAAB": 0.16,
    "NCAAF": 0.13,
    "MLB": 0.11,
}

RANK_VARIANTS = {
    "gross_ind": "gross_ind_multiplier",
    "gross_corr": "gross_corr_multiplier",
    "net_ind_single": "net_ind_single",
    "net_corr_single": "net_corr_single",
    "net_ind_legsum": "net_ind_legsum",
    "net_corr_legsum": "net_corr_legsum",
}

CSV_COLUMNS = [
    "case_id",
    "sport",
    "product",
    "synthetic_date",
    "leg_count",
    "profile",
    "in_ranking",
    "stake_dollars",
    "rho",
    "status",
    "reason_code",
    "requested_player",
    "placed_player",
    "independence_prob",
    "correlation_factor",
    "correlation_prob",
    "gross_ind_multiplier",
    "gross_corr_multiplier",
    "fee_single_ind_per_contract",
    "fee_single_corr_per_contract",
    "fee_leg_sum_per_contract",
    "fee_total_single_ind_for_stake",
    "fee_total_legsum_ind_for_stake",
    "net_ind_single",
    "net_corr_single",
    "net_ind_legsum",
    "net_corr_legsum",
    "fee_drag_single_ind_multiplier",
    "fee_drag_legsum_ind_multiplier",
    "rank_gross_ind",
    "rank_gross_corr",
    "rank_net_ind_single",
    "rank_net_corr_single",
    "rank_net_ind_legsum",
    "rank_net_corr_legsum",
    "live_placement",
    "synthetic",
    "description",
]


def display_value(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
    return value


def taker_fee(price_dollars: float) -> float:
    """Taker fee in dollars per contract: 0.07*P*(1-P), P in dollars."""
    return FEE_RATE * price_dollars * (1.0 - price_dollars)


def validate_stake(value: Any) -> tuple[bool, str, str]:
    if isinstance(value, bool):
        return False, "REJECT_BOOL_STAKE", "boolean stake"
    if not isinstance(value, (int, float)):
        return False, "REJECT_NON_NUMERIC_STAKE", "stake must be numeric dollars"
    if isinstance(value, float) and math.isnan(value):
        return False, "REJECT_NAN_STAKE", "NaN stake"
    if isinstance(value, float) and math.isinf(value):
        return False, "REJECT_INF_STAKE", "infinite stake"
    if value <= 0:
        return False, "REJECT_NONPOSITIVE_STAKE", "stake must be positive dollars"
    return True, "STAKE_OK", ""


def validate_leg_price(value: Any) -> tuple[bool, str, str]:
    if isinstance(value, bool):
        return False, "REJECT_BOOL_PRICE", "boolean leg price"
    if not isinstance(value, (int, float)):
        return False, "REJECT_NON_NUMERIC_PRICE", "leg price must be numeric dollars"
    if isinstance(value, float) and math.isnan(value):
        return False, "REJECT_NAN_PRICE", "NaN leg price"
    if isinstance(value, float) and math.isinf(value):
        return False, "REJECT_INF_PRICE", "infinite leg price"
    if value <= 0:
        return False, "REJECT_NONPOSITIVE_PRICE", "leg price must be positive"
    if value > 1:
        return False, "REJECT_PRICE_ABOVE_ONE", "leg price dollars cannot exceed 1"
    return True, "PRICE_OK", ""


def validate_side(value: Any) -> tuple[bool, str, str]:
    if not isinstance(value, str):
        return False, "REJECT_INVALID_SIDE", "side missing or not text"
    if value == PROTECTED_YES:
        return True, "PROTECTED_YES_OK", ""
    if value == NO_SIDE:
        return True, "NO_SIDE_OK", ""
    return False, "REJECT_INVALID_SIDE", f"invalid side {value!r}"


def validate_sport(value: Any) -> tuple[bool, str, str]:
    if value not in CORE_SPORTS:
        return False, "REJECT_UNSUPPORTED_SPORT", f"{value!r} outside core six"
    return True, "SPORT_OK", ""


def validate_date(value: Any) -> tuple[bool, str, str]:
    if not isinstance(value, str):
        return False, "REJECT_INVALID_DATE", "date must be YYYY-MM-DD text"
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return False, "REJECT_INVALID_DATE", f"invalid date {value!r}"
    if HOLDOUT_FIRST <= parsed <= HOLDOUT_LAST:
        return False, "REJECT_HOLDOUT_DATE", f"{value} inside holdout window"
    if parsed > DATE_CAP:
        return False, "REJECT_DATE_AFTER_CAP", f"{value} after {DATE_CAP.isoformat()}"
    return True, "DATE_OK", ""


def validate_rho(value: Any) -> tuple[bool, str, float]:
    if value is None:
        return True, "RHO_OK", 0.0
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False, "REJECT_INVALID_RHO", 0.0
    if not math.isfinite(float(value)):
        return False, "REJECT_INVALID_RHO", 0.0
    if value < 0 or value >= 1:
        return False, "REJECT_INVALID_RHO", 0.0
    return True, "RHO_OK", float(value)


def resolve_capped_replacement(
    ladder: list[dict[str, Any]], player: str, tier: Any
) -> dict[str, Any]:
    safer = [
        row
        for row in ladder
        if row.get("tier") == tier and row.get("rung") == "safer_ceiling"
    ]
    current = next((row for row in safer if row.get("player") == player), None)
    if current is None:
        return {"status": "UNKNOWN_RUNG"}

    def capped(row: dict[str, Any]) -> bool:
        return row["exposure"] >= row["cap"]

    if not capped(current):
        return {"status": "KEEP", "player": player}
    alternative = next(
        (
            row
            for row in safer
            if row.get("player") != player and not capped(row)
        ),
        None,
    )
    if alternative is None:
        return {"status": "NO_SAME_TIER_ALT"}
    return {"status": "SWAP", "player": alternative["player"]}


def _empty_result(
    case_id: str,
    ticket: Any,
    in_ranking: bool,
    profile: str,
    description: str,
) -> dict[str, Any]:
    if isinstance(ticket, dict):
        sport = ticket.get("sport", "")
        product = ticket.get("product", "")
        synth_date = ticket.get("synthetic_date", "")
        legs = ticket.get("legs")
        leg_count = len(legs) if isinstance(legs, list) else 0
        stake_display = display_value(ticket.get("stake"))
        rho_display = display_value(ticket.get("rho", 0.0))
    else:
        sport = product = synth_date = ""
        leg_count = 0
        stake_display = ""
        rho_display = ""
    row: dict[str, Any] = {
        "case_id": case_id,
        "sport": str(sport),
        "product": str(product),
        "synthetic_date": str(synth_date),
        "leg_count": leg_count,
        "profile": profile,
        "in_ranking": bool(in_ranking),
        "stake_dollars": stake_display,
        "rho": rho_display,
        "status": STATUS_REJECTED,
        "reason_code": "",
        "requested_player": "",
        "placed_player": "",
        "independence_prob": None,
        "correlation_factor": None,
        "correlation_prob": None,
        "gross_ind_multiplier": None,
        "gross_corr_multiplier": None,
        "fee_single_ind_per_contract": None,
        "fee_single_corr_per_contract": None,
        "fee_leg_sum_per_contract": None,
        "fee_total_single_ind_for_stake": None,
        "fee_total_legsum_ind_for_stake": None,
        "net_ind_single": None,
        "net_corr_single": None,
        "net_ind_legsum": None,
        "net_corr_legsum": None,
        "fee_drag_single_ind_multiplier": None,
        "fee_drag_legsum_ind_multiplier": None,
        "rank_gross_ind": None,
        "rank_gross_corr": None,
        "rank_net_ind_single": None,
        "rank_net_corr_single": None,
        "rank_net_ind_legsum": None,
        "rank_net_corr_legsum": None,
        "live_placement": False,
        "synthetic": True,
        "description": description,
    }
    return row


def evaluate_ticket(
    case_id: str,
    ticket: Any,
    *,
    in_ranking: bool = False,
    profile: str = "",
    description: str = "",
) -> dict[str, Any]:
    """Validate a synthetic ticket, compute multiplier/fee metrics only if valid."""
    row = _empty_result(case_id, ticket, in_ranking, profile, description)

    def reject(code: str, requested: str = "", placed: str = "") -> dict[str, Any]:
        row["status"] = STATUS_REJECTED
        row["reason_code"] = code
        row["requested_player"] = requested
        row["placed_player"] = placed
        return row

    if not isinstance(ticket, dict):
        return reject("REJECT_INVALID_CANDIDATE")

    legs = ticket.get("legs")
    if not isinstance(legs, list) or not legs:
        return reject("REJECT_INVALID_CANDIDATE")

    # Stakes and all leg prices validated before any multiplier math.
    ok, code, _ = validate_stake(ticket.get("stake"))
    if not ok:
        return reject(code)
    for index, leg in enumerate(legs):
        if not isinstance(leg, dict):
            return reject("REJECT_INVALID_CANDIDATE")
        ok, code, _ = validate_leg_price(leg.get("price"))
        if not ok:
            return reject(code)

    ok, code, _ = validate_sport(ticket.get("sport"))
    if not ok:
        return reject(code)
    ok, code, _ = validate_date(ticket.get("synthetic_date"))
    if not ok:
        return reject(code)

    product = ticket.get("product")
    if product not in PRODUCTS:
        return reject("REJECT_UNKNOWN_PRODUCT")
    if product == "DABBLE_SLIP" and len(legs) != REQUIRED_DABBLE_LEGS:
        return reject("REJECT_DABBLE_LEG_COUNT")
    if product == "KALSHI_COMBO" and len(legs) > 16:
        return reject("REJECT_KALSHI_ROUTE_OVER_16")

    for leg in legs:
        ok, code, _ = validate_side(leg.get("side"))
        if not ok:
            return reject(code)

    ok, code, rho = validate_rho(ticket.get("rho", 0.0))
    if not ok:
        return reject(code)

    ladder = ticket.get("ladder", [])
    if ladder is None:
        ladder = []
    if not isinstance(ladder, list):
        return reject("REJECT_INVALID_CANDIDATE")

    requested_names: list[str] = []
    placed_names: list[str] = []
    swapped = False
    for leg in legs:
        player = leg.get("player")
        tier = leg.get("tier")
        if player is None or tier is None or not ladder:
            continue
        requested_names.append(str(player))
        outcome = resolve_capped_replacement(ladder, str(player), tier)
        if outcome["status"] == "NO_SAME_TIER_ALT":
            return reject("REJECT_NO_SAME_TIER_ALT", requested=str(player))
        if outcome["status"] == "UNKNOWN_RUNG":
            return reject("REJECT_UNKNOWN_LADDER_RUNG", requested=str(player))
        if outcome["status"] == "SWAP":
            swapped = True
            placed_names.append(str(outcome["player"]))
        else:
            placed_names.append(str(player))

    # All validation passed; now multiplier and fee math.
    probabilities = [float(leg["price"]) for leg in legs]
    n = len(probabilities)
    independence_prob = 1.0
    for p in probabilities:
        independence_prob *= p
    correlation_factor = 1.0 + rho * (n - 1)
    correlation_prob = independence_prob * correlation_factor
    if not (0.0 < correlation_prob < 1.0):
        return reject("REJECT_CORRELATION_PROB_OUT_OF_RANGE")

    gross_ind = 1.0 / independence_prob
    gross_corr = 1.0 / correlation_prob

    fee_single_ind = taker_fee(independence_prob)
    fee_single_corr = taker_fee(correlation_prob)
    fee_leg_sum = sum(taker_fee(p) for p in probabilities)

    net_ind_single = gross_ind * (1.0 - fee_single_ind)
    net_corr_single = gross_corr * (1.0 - fee_single_corr)
    net_ind_legsum = gross_ind * (1.0 - fee_leg_sum)
    net_corr_legsum = gross_corr * (1.0 - fee_leg_sum)

    stake = float(ticket["stake"])
    row.update(
        {
            "status": STATUS_VALID,
            "reason_code": "OK_SAME_TIER_SWAP" if swapped else "OK",
            "requested_player": ";".join(requested_names),
            "placed_player": ";".join(placed_names),
            "stake_dollars": stake,
            "rho": rho,
            "independence_prob": independence_prob,
            "correlation_factor": correlation_factor,
            "correlation_prob": correlation_prob,
            "gross_ind_multiplier": gross_ind,
            "gross_corr_multiplier": gross_corr,
            "fee_single_ind_per_contract": fee_single_ind,
            "fee_single_corr_per_contract": fee_single_corr,
            "fee_leg_sum_per_contract": fee_leg_sum,
            "fee_total_single_ind_for_stake": stake * gross_ind * fee_single_ind,
            "fee_total_legsum_ind_for_stake": stake * gross_ind * fee_leg_sum,
            "net_ind_single": net_ind_single,
            "net_corr_single": net_corr_single,
            "net_ind_legsum": net_ind_legsum,
            "net_corr_legsum": net_corr_legsum,
            "fee_drag_single_ind_multiplier": gross_ind * fee_single_ind,
            "fee_drag_legsum_ind_multiplier": gross_ind * fee_leg_sum,
        }
    )
    return row


# ---------------------------------------------------------------------------
# Synthetic ticket generation
# ---------------------------------------------------------------------------


def ranking_prices_and_rho(
    sport: str, leg_count: int, profile: str
) -> tuple[list[float], float]:
    b = SPORT_BASE_PRICE[sport]
    n = leg_count
    if profile == "base_zero_corr":
        return [b] * n, 0.0
    if profile == "lower_price_high_corr":
        rho_hi = SPORT_RHO_HIGH[sport]
        factor = 1.0 + rho_hi * (n - 1)
        ratio = 1.0 + 0.5 * (factor - 1.0)
        p = b / (ratio ** (1.0 / n))
        return [p] * n, rho_hi
    if profile == "balanced_fee_heavy":
        p = b * (0.90 ** (1.0 / n))
        return [p] * n, 0.0
    if profile == "skew_fee_light":
        q4 = 0.90 * (b ** n)
        q3 = 1.003 * q4
        p_low = max(0.58 * b, q3 / 0.92)
        p_rest = (q3 / p_low) ** (1.0 / (n - 1))
        return [p_low] + [p_rest] * (n - 1), 0.0
    raise ValueError(f"unknown profile {profile}")


def make_legs(sport: str, prices: list[float]) -> list[dict[str, Any]]:
    legs: list[dict[str, Any]] = []
    for index, price in enumerate(prices):
        side = NO_SIDE if index % 4 == 0 else PROTECTED_YES
        legs.append(
            {
                "player": f"Synthetic {sport} Leg {index + 1:02d}",
                "side": side,
                "price": price,
            }
        )
    return legs


def make_ranking_ticket(
    sport: str, leg_count: int, profile: str
) -> tuple[str, dict[str, Any], str]:
    case_id = f"rank_{sport}_n{leg_count}_{profile}"
    prices, rho = ranking_prices_and_rho(sport, leg_count, profile)
    ticket = {
        "sport": sport,
        "product": "KALSHI_COMBO",
        "synthetic_date": SPORT_DATES[sport],
        "stake": 100.0,
        "rho": rho,
        "legs": make_legs(sport, prices),
    }
    description = (
        f"Synthetic {sport} {leg_count}-leg combo profile {profile} "
        f"(rho={rho:.4f})"
    )
    return case_id, ticket, description


def make_ladder_with_alt(sport: str) -> tuple[list[dict[str, Any]], str, str]:
    requested = f"Synthetic {sport} Capped"
    alternative = f"Synthetic {sport} Alt"
    ladder = [
        {
            "tier": "T2",
            "player": requested,
            "rung": "safer_ceiling",
            "exposure": 300,
            "cap": 300,
        },
        {
            "tier": "T2",
            "player": requested,
            "rung": "tighter",
            "exposure": 0,
            "cap": 300,
        },
        {
            "tier": "T2",
            "player": alternative,
            "rung": "safer_ceiling",
            "exposure": 50,
            "cap": 300,
        },
    ]
    return ladder, requested, alternative


def make_ladder_without_alt(sport: str) -> tuple[list[dict[str, Any]], str]:
    requested = f"Synthetic {sport} Capped"
    ladder = [
        {
            "tier": "T2",
            "player": requested,
            "rung": "safer_ceiling",
            "exposure": 300,
            "cap": 300,
        },
        {
            "tier": "T2",
            "player": requested,
            "rung": "tighter",
            "exposure": 0,
            "cap": 300,
        },
        {
            "tier": "T2",
            "player": f"Synthetic {sport} Other Capped",
            "rung": "safer_ceiling",
            "exposure": 300,
            "cap": 300,
        },
        {
            "tier": "T1",
            "player": f"Synthetic {sport} Tighter Tier",
            "rung": "safer_ceiling",
            "exposure": 0,
            "cap": 300,
        },
    ]
    return ladder, requested


GUARD_STAKE_TRAPS = {
    "NBA": ("NaN stake", float("nan")),
    "NFL": ("infinite stake", float("inf")),
    "NHL": ("zero stake", 0),
    "NCAAB": ("negative stake", -10.0),
    "NCAAF": ("bool stake", True),
    "MLB": ("numeric string stake", "25"),
}

GUARD_PRICE_TRAPS = {
    "NBA": ("NaN leg price", float("nan")),
    "NFL": ("infinite leg price", float("-inf")),
    "NHL": ("zero leg price", 0),
    "NCAAB": ("negative leg price", -0.10),
    "NCAAF": ("bool leg price", False),
    "MLB": ("numeric string leg price", "0.60"),
}

GUARD_SIDE_TRAPS = {
    "NBA": ("lowercase side", "yes *prot"),
    "NFL": ("missing side", None),
    "NHL": ("mixed-case side", "Yes *PROT"),
    "NCAAB": ("trailing-space side", "YES *PROT "),
    "NCAAF": ("bare whitespace-padded YES", "YES "),
    "MLB": ("lowercase *prot suffix", "YES *prot"),
}


def build_case_specs() -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []

    # Ranking grid: 4 profiles x 4 leg counts x 6 sports = 96 tickets.
    profiles = (
        "base_zero_corr",
        "lower_price_high_corr",
        "skew_fee_light",
        "balanced_fee_heavy",
    )
    for sport in CORE_SPORTS:
        for leg_count in LEG_COUNTS:
            for profile in profiles:
                case_id, ticket, description = make_ranking_ticket(
                    sport, leg_count, profile
                )
                specs.append(
                    {
                        "case_id": case_id,
                        "ticket": ticket,
                        "in_ranking": True,
                        "profile": profile,
                        "description": description,
                    }
                )

    # Ticket-rule guard cases, six core sports.
    for sport in CORE_SPORTS:
        base = SPORT_BASE_PRICE[sport]
        synth_date = SPORT_DATES[sport]

        def base_ticket(product: str = "KALSHI_COMBO", leg_count: int = 2) -> dict[str, Any]:
            return {
                "sport": sport,
                "product": product,
                "synthetic_date": synth_date,
                "stake": 50.0,
                "rho": 0.0,
                "legs": make_legs(sport, [base] * leg_count),
            }

        specs.append(
            {
                "case_id": f"guard_valid_dabble_16_{sport}",
                "ticket": base_ticket("DABBLE_SLIP", 16),
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic valid 16-leg Dabble slip for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"guard_dabble_15_{sport}",
                "ticket": base_ticket("DABBLE_SLIP", 15),
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic 15-leg Dabble slip rejected for {sport}",
            }
        )
        specs.append(
            {
                "case_id": f"guard_dabble_17_{sport}",
                "ticket": base_ticket("DABBLE_SLIP", 17),
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic 17-leg Dabble slip rejected for {sport}",
            }
        )

        stake_desc, stake_val = GUARD_STAKE_TRAPS[sport]
        st_ticket = base_ticket()
        st_ticket["stake"] = stake_val
        specs.append(
            {
                "case_id": f"guard_invalid_stake_{sport}",
                "ticket": st_ticket,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic {stake_desc} rejected before multiplier math for {sport}",
            }
        )

        price_desc, price_val = GUARD_PRICE_TRAPS[sport]
        pr_ticket = base_ticket()
        pr_ticket["legs"][1]["price"] = price_val
        specs.append(
            {
                "case_id": f"guard_invalid_price_{sport}",
                "ticket": pr_ticket,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic {price_desc} rejected before multiplier math for {sport}",
            }
        )

        side_desc, side_val = GUARD_SIDE_TRAPS[sport]
        sd_ticket = base_ticket()
        sd_ticket["legs"][1]["side"] = side_val
        specs.append(
            {
                "case_id": f"guard_invalid_side_{sport}",
                "ticket": sd_ticket,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic {side_desc} rejected as invalid side for {sport}",
            }
        )

        swap_ticket = base_ticket(leg_count=1)
        swap_ladder, requested, _ = make_ladder_with_alt(sport)
        swap_ticket["legs"][0]["player"] = requested
        swap_ticket["legs"][0]["tier"] = "T2"
        swap_ticket["legs"][0]["side"] = PROTECTED_YES
        swap_ticket["ladder"] = swap_ladder
        specs.append(
            {
                "case_id": f"guard_capped_swap_{sport}",
                "ticket": swap_ticket,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic capped {sport} player swaps to same-tier different player, never tighter rung",
            }
        )

        no_alt_ticket = base_ticket(leg_count=1)
        no_alt_ladder, no_alt_requested = make_ladder_without_alt(sport)
        no_alt_ticket["legs"][0]["player"] = no_alt_requested
        no_alt_ticket["legs"][0]["tier"] = "T2"
        no_alt_ticket["legs"][0]["side"] = PROTECTED_YES
        no_alt_ticket["ladder"] = no_alt_ladder
        specs.append(
            {
                "case_id": f"guard_capped_no_alt_{sport}",
                "ticket": no_alt_ticket,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic capped {sport} player with no same-tier alternative rejects, never tighter rung",
            }
        )

    for non_core in ("soccer", "tennis", "UFC"):
        ticket = {
            "sport": non_core,
            "product": "KALSHI_COMBO",
            "synthetic_date": "2026-12-01",
            "stake": 50.0,
            "rho": 0.0,
            "legs": make_legs("NBA", [0.60, 0.60]),
        }
        specs.append(
            {
                "case_id": f"guard_non_core_{non_core}",
                "ticket": ticket,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic non-core sport {non_core} rejected",
            }
        )

    return specs


def evaluate_all() -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for spec in build_case_specs():
        results.append(
            evaluate_ticket(
                spec["case_id"],
                copy.deepcopy(spec["ticket"]),
                in_ranking=spec["in_ranking"],
                profile=spec["profile"],
                description=spec["description"],
            )
        )

    by_id = {row["case_id"]: row for row in results}
    for sport in CORE_SPORTS:
        ranking_rows = [
            row
            for row in results
            if row["sport"] == sport
            and row["in_ranking"]
            and row["status"] == STATUS_VALID
        ]
        for variant, metric_key in RANK_VARIANTS.items():
            ordered = sorted(
                ranking_rows, key=lambda row: (-row[metric_key], row["case_id"])
            )
            for rank, row in enumerate(ordered, start=1):
                by_id[row["case_id"]][f"rank_{variant}"] = rank
    return results


def ordering(rows: list[dict[str, Any]], variant: str) -> list[str]:
    return [
        row["case_id"]
        for row in sorted(rows, key=lambda row: (row[f"rank_{variant}"], row["case_id"]))
    ]


def inversion_count(base_order: list[str], other_order: list[str]) -> int:
    position = {case_id: index for index, case_id in enumerate(other_order)}
    inversions = 0
    for i in range(len(base_order)):
        for j in range(i + 1, len(base_order)):
            if position[base_order[i]] > position[base_order[j]]:
                inversions += 1
    return inversions


def summarize_rankings(results: list[dict[str, Any]]) -> dict[str, Any]:
    by_sport: dict[str, Any] = {}
    for sport in CORE_SPORTS:
        rows = [
            row
            for row in results
            if row["sport"] == sport
            and row["in_ranking"]
            and row["status"] == STATUS_VALID
        ]
        orders = {variant: ordering(rows, variant) for variant in RANK_VARIANTS}
        base = orders["gross_ind"]
        by_sport[sport] = {
            "ticket_count": len(rows),
            "order_gross_ind": orders["gross_ind"],
            "order_gross_corr": orders["gross_corr"],
            "order_net_ind_single": orders["net_ind_single"],
            "order_net_ind_legsum": orders["net_ind_legsum"],
            "correlation_reorders_gross": orders["gross_ind"] != orders["gross_corr"],
            "correlation_reorders_single": orders["net_ind_single"] != orders["net_corr_single"],
            "single_fee_reorders_ind": orders["gross_ind"] != orders["net_ind_single"],
            "single_fee_reorders_corr": orders["gross_corr"] != orders["net_corr_single"],
            "legsum_reorders_ind": orders["gross_ind"] != orders["net_ind_legsum"],
            "legsum_reorders_corr": orders["gross_corr"] != orders["net_corr_legsum"],
            "correlation_inversions": inversion_count(base, orders["gross_corr"]),
            "single_fee_inversions": inversion_count(base, orders["net_ind_single"]),
            "legsum_inversions": inversion_count(base, orders["net_ind_legsum"]),
        }
    return {
        "label": "SYNTHETIC ONLY",
        "by_sport": by_sport,
        "all_sports_correlation_reorders": all(
            item["correlation_reorders_gross"] for item in by_sport.values()
        ),
        "all_sports_single_fee_reorders": all(
            item["single_fee_reorders_ind"] for item in by_sport.values()
        ),
        "all_sports_legsum_reorders": all(
            item["legsum_reorders_ind"] for item in by_sport.values()
        ),
    }


def write_ticket_cases_csv(path: Path, results: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in results:
            writer.writerow({key: ("" if row.get(key) is None else row.get(key)) for key in CSV_COLUMNS})


def main() -> None:
    results = evaluate_all()
    out_path = Path(__file__).resolve().with_name("ticket_cases.csv")
    write_ticket_cases_csv(out_path, results)
    summary = summarize_rankings(results)
    print("SYNTHETIC combo multiplier / fee drag / correlation check")
    print("sport  corr_reorder  single_fee_reorder  legsum_reorder  corr_inv  single_inv  legsum_inv")
    for sport in CORE_SPORTS:
        item = summary["by_sport"][sport]
        print(
            f"{sport:<6} {str(item['correlation_reorders_gross']):>12}  "
            f"{str(item['single_fee_reorders_ind']):>18}  "
            f"{str(item['legsum_reorders_ind']):>13}  "
            f"{item['correlation_inversions']:>8}  "
            f"{item['single_fee_inversions']:>10}  "
            f"{item['legsum_inversions']:>10}"
        )
    print(f"wrote {out_path}")
    print(f"rows={len(results)}")


if __name__ == "__main__":
    main()
