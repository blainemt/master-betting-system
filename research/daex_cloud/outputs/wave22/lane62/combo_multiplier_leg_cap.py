#!/usr/bin/env python3
"""Standalone synthetic combo-multiplier study under the 16-leg Dabble cap.

SYNTHETIC ONLY. No orders, no network, no database access, no earlier lane imports.
"""

from __future__ import annotations

import copy
import csv
import math
from datetime import date
from pathlib import Path
from typing import Any, Iterable

CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
LEG_COUNTS = (2, 5, 8, 16)
OVERCAP_COUNTS = (17, 20)
FEE_RATE = 0.07
PROTECTED_TAG = "YES *PROT"
NO_TAG = "NO"
DABBLE_REQUIRED_LEGS = 16
DATE_CAP = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)

VALID = "VALID"
REJECTED = "REJECTED"

SPORT_DATES = {
    "NBA": "2026-10-15",
    "NFL": "2026-10-28",
    "NHL": "2026-11-06",
    "NCAAB": "2026-11-20",
    "NCAAF": "2026-12-04",
    "MLB": "2026-12-19",
}
BASE_PRICE = {
    "NBA": 0.58,
    "NFL": 0.62,
    "NHL": 0.60,
    "NCAAB": 0.56,
    "NCAAF": 0.64,
    "MLB": 0.54,
}
HIGH_RHO = {
    "NBA": 0.10,
    "NFL": 0.12,
    "NHL": 0.08,
    "NCAAB": 0.14,
    "NCAAF": 0.11,
    "MLB": 0.09,
}

METRICS = (
    "gross_ind_multiplier",
    "gross_corr_multiplier",
    "net_ind_single",
    "net_ind_legsum",
)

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
    "protected_picks_enabled",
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
    "rank_gross_ind",
    "rank_gross_corr",
    "rank_net_ind_single",
    "rank_net_ind_legsum",
    "hypothetical_uncapped_gross_ind",
    "hypothetical_uncapped_gross_corr",
    "hypothetical_uncapped_net_ind_single",
    "hypothetical_uncapped_net_ind_legsum",
    "over_16_cap_rejected",
    "live_placement",
    "synthetic",
    "description",
]


def display_number(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
    return value


def taker_fee(price_dollars: float) -> float:
    """0.07*P*(1-P) dollars per $1-notional contract; P is in dollars."""
    return FEE_RATE * price_dollars * (1.0 - price_dollars)


def validate_stake(value: Any) -> tuple[bool, str]:
    if isinstance(value, bool):
        return False, "REJECT_BOOL_STAKE"
    if not isinstance(value, (int, float)):
        return False, "REJECT_NON_NUMERIC_STAKE"
    if isinstance(value, float) and math.isnan(value):
        return False, "REJECT_NAN_STAKE"
    if isinstance(value, float) and math.isinf(value):
        return False, "REJECT_INF_STAKE"
    if value <= 0:
        return False, "REJECT_NONPOSITIVE_STAKE"
    return True, "STAKE_OK"


def validate_price(value: Any) -> tuple[bool, str]:
    if isinstance(value, bool):
        return False, "REJECT_BOOL_PRICE"
    if not isinstance(value, (int, float)):
        return False, "REJECT_NON_NUMERIC_PRICE"
    if isinstance(value, float) and math.isnan(value):
        return False, "REJECT_NAN_PRICE"
    if isinstance(value, float) and math.isinf(value):
        return False, "REJECT_INF_PRICE"
    if value <= 0:
        return False, "REJECT_NONPOSITIVE_PRICE"
    if value > 1:
        return False, "REJECT_PRICE_ABOVE_ONE"
    return True, "PRICE_OK"


def validate_side(value: Any) -> tuple[bool, str]:
    if not isinstance(value, str):
        return False, "REJECT_INVALID_SIDE"
    if value in (PROTECTED_TAG, NO_TAG):
        return True, "SIDE_OK"
    return False, "REJECT_INVALID_SIDE"


def validate_sport(value: Any) -> tuple[bool, str]:
    if value not in CORE:
        return False, "REJECT_UNSUPPORTED_SPORT"
    return True, "SPORT_OK"


def validate_date(value: Any) -> tuple[bool, str]:
    if not isinstance(value, str):
        return False, "REJECT_INVALID_DATE"
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return False, "REJECT_INVALID_DATE"
    if parsed > DATE_CAP:
        return False, "REJECT_DATE_ON_OR_AFTER_2026_12_27"
    return True, "DATE_OK"


def validate_rho(value: Any) -> tuple[bool, str, float]:
    if value is None:
        return True, "RHO_OK", 0.0
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False, "REJECT_INVALID_RHO", 0.0
    if not math.isfinite(float(value)) or value < 0 or value >= 1:
        return False, "REJECT_INVALID_RHO", 0.0
    return True, "RHO_OK", float(value)


def resolve_capped_rung(
    ladder: list[dict[str, Any]], player: str, tier: Any
) -> dict[str, Any]:
    """Capped safer ceiling -> different player at same tier; never tighter rung."""
    safe = [
        row
        for row in ladder
        if row.get("tier") == tier and row.get("kind") == "safer_ceiling"
    ]
    current = next((row for row in safe if row.get("player") == player), None)
    if current is None:
        return {"result": "UNKNOWN"}

    def at_cap(row: dict[str, Any]) -> bool:
        return row["exposure"] >= row["cap"]

    if not at_cap(current):
        return {"result": "KEEP", "player": player}
    alt = next(
        (
            row
            for row in safe
            if row.get("player") != player and not at_cap(row)
        ),
        None,
    )
    if alt is None:
        return {"result": "NO_ALT"}
    return {"result": "SWAP", "player": alt["player"]}


def raw_metrics(prices: list[float], rho: float, stake: float) -> dict[str, float]:
    """Multiplier and fee math for an otherwise-valid synthetic ticket."""
    n = len(prices)
    p_ind = 1.0
    for price in prices:
        p_ind *= price
    corr_factor = 1.0 + rho * (n - 1)
    p_corr = p_ind * corr_factor
    if not (0.0 < p_corr < 1.0):
        raise ValueError("correlation-adjusted probability out of range")
    m_ind = 1.0 / p_ind
    m_corr = 1.0 / p_corr
    fee_single_ind = taker_fee(p_ind)
    fee_single_corr = taker_fee(p_corr)
    fee_leg_sum = sum(taker_fee(price) for price in prices)
    return {
        "independence_prob": p_ind,
        "correlation_factor": corr_factor,
        "correlation_prob": p_corr,
        "gross_ind_multiplier": m_ind,
        "gross_corr_multiplier": m_corr,
        "fee_single_ind_per_contract": fee_single_ind,
        "fee_single_corr_per_contract": fee_single_corr,
        "fee_leg_sum_per_contract": fee_leg_sum,
        "fee_total_single_ind_for_stake": stake * m_ind * fee_single_ind,
        "fee_total_legsum_ind_for_stake": stake * m_ind * fee_leg_sum,
        "net_ind_single": m_ind * (1.0 - fee_single_ind),
        "net_corr_single": m_corr * (1.0 - fee_single_corr),
        "net_ind_legsum": m_ind * (1.0 - fee_leg_sum),
        "net_corr_legsum": m_corr * (1.0 - fee_leg_sum),
    }


def _base_row(
    case_id: str, ticket: Any, in_ranking: bool, profile: str, description: str
) -> dict[str, Any]:
    row: dict[str, Any] = {field: None for field in CSV_COLUMNS}
    if isinstance(ticket, dict):
        legs = ticket.get("legs")
        row.update(
            {
                "sport": str(ticket.get("sport", "")),
                "product": str(ticket.get("product", "")),
                "synthetic_date": str(ticket.get("synthetic_date", "")),
                "leg_count": len(legs) if isinstance(legs, list) else 0,
                "stake_dollars": display_number(ticket.get("stake")),
                "rho": display_number(ticket.get("rho", 0.0)),
                "protected_picks_enabled": bool(
                    ticket.get("protected_picks_enabled", False)
                ),
            }
        )
    else:
        row.update(
            {
                "sport": "",
                "product": "",
                "synthetic_date": "",
                "leg_count": 0,
                "stake_dollars": "",
                "rho": "",
                "protected_picks_enabled": False,
            }
        )
    row.update(
        {
            "case_id": case_id,
            "profile": profile,
            "in_ranking": bool(in_ranking),
            "status": REJECTED,
            "reason_code": "",
            "requested_player": "",
            "placed_player": "",
            "over_16_cap_rejected": False,
            "live_placement": False,
            "synthetic": True,
            "description": description,
        }
    )
    return row


def evaluate_ticket(
    case_id: str,
    ticket: Any,
    *,
    in_ranking: bool = False,
    profile: str = "",
    description: str = "",
) -> dict[str, Any]:
    """Apply synthetic guards; compute metrics only after validation passes."""
    row = _base_row(case_id, ticket, in_ranking, profile, description)

    def reject(code: str, requested: str = "", placed: str = "") -> dict[str, Any]:
        row["status"] = REJECTED
        row["reason_code"] = code
        row["requested_player"] = requested
        row["placed_player"] = placed
        return row

    if not isinstance(ticket, dict):
        return reject("REJECT_INVALID_CANDIDATE")
    legs = ticket.get("legs")
    if not isinstance(legs, list) or not legs:
        return reject("REJECT_INVALID_CANDIDATE")

    # Stakes and leg prices validated before any multiplier math.
    ok, code = validate_stake(ticket.get("stake"))
    if not ok:
        return reject(code)
    for leg in legs:
        if not isinstance(leg, dict):
            return reject("REJECT_INVALID_CANDIDATE")
        ok, code = validate_price(leg.get("price"))
        if not ok:
            return reject(code)

    ok, code = validate_sport(ticket.get("sport"))
    if not ok:
        return reject(code)
    ok, code = validate_date(ticket.get("synthetic_date"))
    if not ok:
        return reject(code)

    product = ticket.get("product")
    if product not in ("KALSHI_COMBO", "DABBLE_SLIP"):
        return reject("REJECT_UNKNOWN_PRODUCT")

    for leg in legs:
        ok, code = validate_side(leg.get("side"))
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

    asked: list[str] = []
    placed: list[str] = []
    swapped = False
    for leg in legs:
        player = leg.get("player")
        tier = leg.get("tier")
        if player is None or tier is None or not ladder:
            continue
        asked.append(str(player))
        outcome = resolve_capped_rung(ladder, str(player), tier)
        if outcome["result"] == "NO_ALT":
            return reject("REJECT_NO_SAME_TIER_ALTERNATIVE", requested=str(player))
        if outcome["result"] == "UNKNOWN":
            return reject("REJECT_UNKNOWN_LADDER_RUNG", requested=str(player))
        if outcome["result"] == "SWAP":
            swapped = True
            placed.append(str(outcome["player"]))
        else:
            placed.append(str(player))

    # Product-specific rules after stake/price/date/side/ladder checks.
    if product == "KALSHI_COMBO" and ticket.get("protected_picks_enabled") is not True:
        return reject("REJECT_KALSHI_PROTECTED_PICKS_REQUIRED")
    if len(legs) > DABBLE_REQUIRED_LEGS:
        # Otherwise-legal over-cap route: record hypothetical uncapped values
        # solely for the synthetic 16-leg cap comparison, never as a pass.
        prices = [float(leg["price"]) for leg in legs]
        try:
            hypo = raw_metrics(prices, rho, float(ticket["stake"]))
        except ValueError:
            return reject("REJECT_CORR_PROB_OUT_OF_RANGE")
        row["hypothetical_uncapped_gross_ind"] = hypo["gross_ind_multiplier"]
        row["hypothetical_uncapped_gross_corr"] = hypo["gross_corr_multiplier"]
        row["hypothetical_uncapped_net_ind_single"] = hypo["net_ind_single"]
        row["hypothetical_uncapped_net_ind_legsum"] = hypo["net_ind_legsum"]
        row["over_16_cap_rejected"] = True
        return reject("REJECT_OVER_16_LEG_CAP")
    if product == "DABBLE_SLIP" and len(legs) != DABBLE_REQUIRED_LEGS:
        return reject("REJECT_DABBLE_LEG_COUNT")

    prices = [float(leg["price"]) for leg in legs]
    try:
        metrics = raw_metrics(prices, rho, float(ticket["stake"]))
    except ValueError:
        return reject("REJECT_CORR_PROB_OUT_OF_RANGE")

    row.update(metrics)
    row["status"] = VALID
    row["reason_code"] = "OK_SAME_TIER_SWAP" if swapped else "OK"
    row["requested_player"] = ";".join(asked)
    row["placed_player"] = ";".join(placed)
    row["stake_dollars"] = float(ticket["stake"])
    row["rho"] = rho
    return row


def profile_prices(sport: str, n: int, profile: str) -> tuple[list[float], float]:
    b = BASE_PRICE[sport]
    if profile == "calm_balanced":
        return [b] * n, 0.0
    if profile == "corr_loaded":
        rho_hi = HIGH_RHO[sport]
        factor = 1.0 + rho_hi * (n - 1)
        ratio = 1.0 + 0.40 * (factor - 1.0)
        price = b / (ratio ** (1.0 / n))
        return [price] * n, rho_hi
    if profile == "balanced_fee_heavy":
        price = b * (0.89 ** (1.0 / n))
        return [price] * n, 0.0
    if profile == "skew_fee_light":
        q_bal = 0.89 * (b ** n)
        q_skew = 1.004 * q_bal
        p_low = max(0.58 * b, q_skew / 0.93)
        p_high = (q_skew / p_low) ** (1.0 / (n - 1))
        return [p_low] + [p_high] * (n - 1), 0.0
    raise ValueError(f"unknown profile {profile}")


def make_legs(sport: str, prices: list[float]) -> list[dict[str, Any]]:
    return [
        {
            "player": f"Synthetic {sport} Leg {idx + 1:02d}",
            "side": NO_TAG if idx % 4 == 0 else PROTECTED_TAG,
            "price": price,
        }
        for idx, price in enumerate(prices)
    ]


def ladder_with_alt(sport: str) -> tuple[list[dict[str, Any]], str, str]:
    asked = f"Synthetic {sport} Capped"
    alt = f"Synthetic {sport} Alt"
    ladder = [
        {
            "tier": "L4",
            "player": asked,
            "kind": "safer_ceiling",
            "exposure": 250,
            "cap": 250,
        },
        {
            "tier": "L4",
            "player": asked,
            "kind": "tighter_rung",
            "exposure": 0,
            "cap": 250,
        },
        {
            "tier": "L4",
            "player": alt,
            "kind": "safer_ceiling",
            "exposure": 60,
            "cap": 250,
        },
    ]
    return ladder, asked, alt


def ladder_without_alt(sport: str) -> tuple[list[dict[str, Any]], str]:
    asked = f"Synthetic {sport} Capped"
    ladder = [
        {
            "tier": "L4",
            "player": asked,
            "kind": "safer_ceiling",
            "exposure": 250,
            "cap": 250,
        },
        {
            "tier": "L4",
            "player": asked,
            "kind": "tighter_rung",
            "exposure": 0,
            "cap": 250,
        },
        {
            "tier": "L4",
            "player": f"Synthetic {sport} Other Capped",
            "kind": "safer_ceiling",
            "exposure": 250,
            "cap": 250,
        },
        {
            "tier": "L3",
            "player": f"Synthetic {sport} Tighter Tier",
            "kind": "safer_ceiling",
            "exposure": 0,
            "cap": 250,
        },
    ]
    return ladder, asked


STAKE_TRAPS = {
    "NBA": ("NaN stake", float("nan")),
    "NFL": ("infinite stake", float("inf")),
    "NHL": ("zero stake", 0),
    "NCAAB": ("negative stake", -9.0),
    "NCAAF": ("bool stake", True),
    "MLB": ("numeric string stake", "25"),
}
PRICE_TRAPS = {
    "NBA": ("NaN price", float("nan")),
    "NFL": ("negative-infinite price", float("-inf")),
    "NHL": ("zero price", 0),
    "NCAAB": ("negative price", -0.15),
    "NCAAF": ("bool price", False),
    "MLB": ("numeric string price", "0.60"),
}
SIDE_TRAPS = {
    "NBA": ("lowercase side", "yes *prot"),
    "NFL": ("missing side", None),
    "NHL": ("mixed-case side", "Yes *PROT"),
    "NCAAB": ("trailing-space side", "YES *PROT "),
    "NCAAF": ("bare YES with space", "YES "),
    "MLB": ("lowercase *prot suffix", "YES *prot"),
}


def build_specs() -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    profiles = (
        "calm_balanced",
        "corr_loaded",
        "skew_fee_light",
        "balanced_fee_heavy",
    )

    for sport in CORE:
        for n in LEG_COUNTS:
            for profile in profiles:
                prices, rho = profile_prices(sport, n, profile)
                product = "DABBLE_SLIP" if n == DABBLE_REQUIRED_LEGS else "KALSHI_COMBO"
                ticket = {
                    "sport": sport,
                    "product": product,
                    "synthetic_date": SPORT_DATES[sport],
                    "stake": 100.0,
                    "rho": rho,
                    "protected_picks_enabled": True,
                    "legs": make_legs(sport, prices),
                }
                specs.append(
                    {
                        "case_id": f"rank_{sport}_n{n}_{profile}",
                        "ticket": ticket,
                        "in_ranking": True,
                        "profile": profile,
                        "description": (
                            f"Synthetic {sport} {n}-leg {product} profile {profile} "
                            f"(rho={rho:.4f})"
                        ),
                    }
                )

        # Otherwise-legal over-cap routes rejected only by the 16-leg cap.
        for over_n in OVERCAP_COUNTS:
            prices, rho = profile_prices(sport, over_n, "calm_balanced")
            ticket = {
                "sport": sport,
                "product": "DABBLE_SLIP",
                "synthetic_date": SPORT_DATES[sport],
                "stake": 100.0,
                "rho": rho,
                "protected_picks_enabled": True,
                "legs": make_legs(sport, prices),
            }
            specs.append(
                {
                    "case_id": f"overcap_{sport}_n{over_n}_calm_balanced",
                    "ticket": ticket,
                    "in_ranking": False,
                    "profile": "overcap_calm_balanced",
                    "description": (
                        f"Synthetic otherwise-legal {over_n}-leg {sport} route "
                        "rejected by 16-leg cap"
                    ),
                }
            )

    for sport in CORE:
        base = BASE_PRICE[sport]
        date_text = SPORT_DATES[sport]

        def base_ticket(
            product: str = "KALSHI_COMBO",
            count: int = 2,
            protected: bool = True,
        ) -> dict[str, Any]:
            return {
                "sport": sport,
                "product": product,
                "synthetic_date": date_text,
                "stake": 40.0,
                "rho": 0.0,
                "protected_picks_enabled": protected,
                "legs": make_legs(sport, [base] * count),
            }

        desc, value = STAKE_TRAPS[sport]
        t = base_ticket()
        t["stake"] = value
        specs.append(
            {
                "case_id": f"guard_bad_stake_{sport}",
                "ticket": t,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic {desc} rejected before math for {sport}",
            }
        )

        desc, value = PRICE_TRAPS[sport]
        t = base_ticket()
        t["legs"][1]["price"] = value
        specs.append(
            {
                "case_id": f"guard_bad_price_{sport}",
                "ticket": t,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic {desc} rejected before math for {sport}",
            }
        )

        desc, value = SIDE_TRAPS[sport]
        t = base_ticket()
        t["legs"][1]["side"] = value
        specs.append(
            {
                "case_id": f"guard_bad_side_{sport}",
                "ticket": t,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic {desc} rejected as invalid side for {sport}",
            }
        )

        specs.append(
            {
                "case_id": f"guard_kalshi_protected_disabled_{sport}",
                "ticket": base_ticket("KALSHI_COMBO", 2, protected=False),
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic Kalshi route without Protected Picks enabled rejected for {sport}",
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

        ladder, asked, _ = ladder_with_alt(sport)
        t = base_ticket(count=1)
        t["legs"][0].update({"player": asked, "tier": "L4", "side": PROTECTED_TAG})
        t["ladder"] = ladder
        specs.append(
            {
                "case_id": f"guard_capped_swap_{sport}",
                "ticket": t,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic capped {sport} player swaps to same-tier different player, never tighter rung",
            }
        )

        ladder2, asked2 = ladder_without_alt(sport)
        t = base_ticket(count=1)
        t["legs"][0].update({"player": asked2, "tier": "L4", "side": PROTECTED_TAG})
        t["ladder"] = ladder2
        specs.append(
            {
                "case_id": f"guard_capped_no_alt_{sport}",
                "ticket": t,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic capped {sport} player with no same-tier alternative rejects, never tighter rung",
            }
        )

    for sport in ("soccer", "tennis", "UFC"):
        t = {
            "sport": sport,
            "product": "KALSHI_COMBO",
            "synthetic_date": "2026-12-01",
            "stake": 40.0,
            "rho": 0.0,
            "protected_picks_enabled": True,
            "legs": make_legs("NBA", [0.60, 0.60]),
        }
        specs.append(
            {
                "case_id": f"guard_non_core_{sport}",
                "ticket": t,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic non-core sport {sport} rejected",
            }
        )

    return specs


def run_study() -> list[dict[str, Any]]:
    rows = [
        evaluate_ticket(
            spec["case_id"],
            copy.deepcopy(spec["ticket"]),
            in_ranking=spec["in_ranking"],
            profile=spec["profile"],
            description=spec["description"],
        )
        for spec in build_specs()
    ]
    by_id = {row["case_id"]: row for row in rows}
    rank_fields = {
        "gross_ind_multiplier": "rank_gross_ind",
        "gross_corr_multiplier": "rank_gross_corr",
        "net_ind_single": "rank_net_ind_single",
        "net_ind_legsum": "rank_net_ind_legsum",
    }
    for sport in CORE:
        valid_ranking = [
            row
            for row in rows
            if row["sport"] == sport and row["in_ranking"] and row["status"] == VALID
        ]
        for metric in METRICS:
            ordered = sorted(
                valid_ranking, key=lambda row: (-row[metric], row["case_id"])
            )
            rank_key = rank_fields[metric]
            for position, row in enumerate(ordered, start=1):
                by_id[row["case_id"]][rank_key] = position
    return rows


def order_by(rows: list[dict[str, Any]], metric: str, *, uncapped: bool = False) -> list[str]:
    def value(row: dict[str, Any]) -> float:
        if uncapped and row["over_16_cap_rejected"]:
            return row["hypothetical_uncapped_" + metric.replace("_multiplier", "")]
        return row[metric]

    return [
        row["case_id"]
        for row in sorted(rows, key=lambda r: (-value(r), r["case_id"]))
    ]


def inversions(base_order: list[str], other_order: list[str]) -> int:
    positions = {case_id: index for index, case_id in enumerate(other_order)}
    return sum(
        1
        for i in range(len(base_order))
        for j in range(i + 1, len(base_order))
        if positions[base_order[i]] > positions[base_order[j]]
    )


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    per_sport: dict[str, Any] = {}
    for sport in CORE:
        valid_ranking = [
            row
            for row in rows
            if row["sport"] == sport and row["in_ranking"] and row["status"] == VALID
        ]
        overcap = [
            row
            for row in rows
            if row["sport"] == sport
            and row["status"] == REJECTED
            and row["reason_code"] == "REJECT_OVER_16_LEG_CAP"
        ]
        capped_orders = {
            metric: order_by(valid_ranking, metric, uncapped=False) for metric in METRICS
        }
        uncapped_rows = valid_ranking + overcap
        uncapped_orders = {
            metric: order_by(uncapped_rows, metric, uncapped=True) for metric in METRICS
        }
        base = capped_orders["gross_ind_multiplier"]
        selected_capped = {
            metric: capped_orders[metric][0] for metric in METRICS
        }
        selected_uncapped = {
            metric: uncapped_orders[metric][0] for metric in METRICS
        }
        cap_changes = {
            metric: selected_capped[metric] != selected_uncapped[metric]
            for metric in METRICS
        }
        per_sport[sport] = {
            "valid_ranking_count": len(valid_ranking),
            "overcap_rejected_count": len(overcap),
            "orders": {
                metric: capped_orders[metric] for metric in METRICS
            },
            "correlation_reorders": (
                capped_orders["gross_ind_multiplier"]
                != capped_orders["gross_corr_multiplier"]
            ),
            "single_fee_reorders": (
                capped_orders["gross_ind_multiplier"]
                != capped_orders["net_ind_single"]
            ),
            "legsum_reorders": (
                capped_orders["gross_ind_multiplier"]
                != capped_orders["net_ind_legsum"]
            ),
            "correlation_inversions": inversions(
                base, capped_orders["gross_corr_multiplier"]
            ),
            "single_fee_inversions": inversions(
                base, capped_orders["net_ind_single"]
            ),
            "legsum_inversions": inversions(
                base, capped_orders["net_ind_legsum"]
            ),
            "selected_capped": selected_capped,
            "selected_uncapped": selected_uncapped,
            "cap_changes_selected_by_metric": cap_changes,
            "cap_changes_selected_gross_ind": cap_changes["gross_ind_multiplier"],
            "cap_changes_selected_all_metrics": all(cap_changes.values()),
        }
    return {
        "label": "SYNTHETIC ONLY",
        "by_sport": per_sport,
        "over_16_cap_rejected_total": sum(
            item["overcap_rejected_count"] for item in per_sport.values()
        ),
        "all_correlation_reorder": all(
            item["correlation_reorders"] for item in per_sport.values()
        ),
        "no_single_fee_reorders": all(
            not item["single_fee_reorders"] for item in per_sport.values()
        ),
        "all_legsum_reorder": all(
            item["legsum_reorders"] for item in per_sport.values()
        ),
        "all_sports_cap_changes_gross_selection": all(
            item["cap_changes_selected_gross_ind"] for item in per_sport.values()
        ),
        "all_sports_cap_changes_all_metric_selections": all(
            item["cap_changes_selected_all_metrics"] for item in per_sport.values()
        ),
    }


def write_csv(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: ("" if row.get(key) is None else row.get(key)) for key in CSV_COLUMNS})


def main() -> None:
    rows = run_study()
    out_path = Path(__file__).resolve().with_name("ticket_cases.csv")
    write_csv(out_path, rows)
    summary = summarize(rows)
    print("SYNTHETIC combo multiplier study under 16-leg Dabble cap")
    print("sport  corr  single_fee  legsum  corr_inv  single_inv  legsum_inv  cap_changes_selected  overcap_rejected")
    for sport in CORE:
        item = summary["by_sport"][sport]
        print(
            f"{sport:<6} {str(item['correlation_reorders']):>5} "
            f"{str(item['single_fee_reorders']):>10} "
            f"{str(item['legsum_reorders']):>7} "
            f"{item['correlation_inversions']:>9} "
            f"{item['single_fee_inversions']:>10} "
            f"{item['legsum_inversions']:>10} "
            f"{str(item['cap_changes_selected_gross_ind']):>21} "
            f"{item['overcap_rejected_count']:>16}"
        )
    print(f"over_16_cap_rejected_total={summary['over_16_cap_rejected_total']}")
    print(f"wrote {out_path} rows={len(rows)}")


if __name__ == "__main__":
    main()
