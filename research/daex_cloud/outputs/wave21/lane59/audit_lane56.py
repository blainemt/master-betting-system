#!/usr/bin/env python3
"""Independent synthetic audit of Lane 56 combo-multiplier / fee-drag findings.

SYNTHETIC ONLY. Research-only. No orders, no network, no database access.
Lane 56 files are neither imported nor required.
"""

from __future__ import annotations

import copy
import csv
import math
from datetime import date
from pathlib import Path
from typing import Any, Iterable

CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
LEG_COUNTS = (2, 3, 5, 8)
FEE_RATE = 0.07
YES_PROT = "YES *PROT"
NO_SIDE = "NO"
DABBLE_LEGS = 16
DATE_LIMIT = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)

VALID = "VALID"
REJECTED = "REJECTED"

AUDIT_DATES = {
    "NBA": "2026-10-29",
    "NFL": "2026-11-08",
    "NHL": "2026-11-19",
    "NCAAB": "2026-12-02",
    "NCAAF": "2026-12-11",
    "MLB": "2026-12-21",
}
BASE_PRICES = {
    "NBA": 0.57,
    "NFL": 0.61,
    "NHL": 0.63,
    "NCAAB": 0.59,
    "NCAAF": 0.65,
    "MLB": 0.55,
}
HIGH_RHOS = {
    "NBA": 0.11,
    "NFL": 0.13,
    "NHL": 0.09,
    "NCAAB": 0.15,
    "NCAAF": 0.12,
    "MLB": 0.10,
}

RANK_KEYS = {
    "gross_ind": "gross_ind_multiplier",
    "gross_corr": "gross_corr_multiplier",
    "net_ind_single": "net_ind_single",
    "net_corr_single": "net_corr_single",
    "net_ind_legsum": "net_ind_legsum",
    "net_corr_legsum": "net_corr_legsum",
}

CSV_FIELDS = [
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


def show(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
    return value


def fee_dollars(price: float) -> float:
    """0.07*P*(1-P) dollars per $1-notional contract, P in dollars."""
    return FEE_RATE * price * (1.0 - price)


def check_stake(value: Any) -> tuple[bool, str]:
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


def check_price(value: Any) -> tuple[bool, str]:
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


def check_side(value: Any) -> tuple[bool, str]:
    if not isinstance(value, str):
        return False, "REJECT_INVALID_SIDE"
    if value in (YES_PROT, NO_SIDE):
        return True, "SIDE_OK"
    return False, "REJECT_INVALID_SIDE"


def check_sport(value: Any) -> tuple[bool, str]:
    if value not in CORE:
        return False, "REJECT_UNSUPPORTED_SPORT"
    return True, "SPORT_OK"


def check_date(value: Any) -> tuple[bool, str]:
    if not isinstance(value, str):
        return False, "REJECT_INVALID_DATE"
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return False, "REJECT_INVALID_DATE"
    if HOLDOUT_START <= parsed <= HOLDOUT_END:
        return False, "REJECT_HOLDOUT_DATE"
    if parsed > DATE_LIMIT:
        return False, "REJECT_DATE_AFTER_CAP"
    return True, "DATE_OK"


def check_rho(value: Any) -> tuple[bool, str, float]:
    if value is None:
        return True, "RHO_OK", 0.0
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False, "REJECT_INVALID_RHO", 0.0
    if not math.isfinite(float(value)) or value < 0 or value >= 1:
        return False, "REJECT_INVALID_RHO", 0.0
    return True, "RHO_OK", float(value)


def same_tier_swap(
    ladder: list[dict[str, Any]], player: str, tier: Any
) -> dict[str, Any]:
    """Capped safer-ceiling player -> different player same tier; never tighter."""
    safe_rows = [
        row
        for row in ladder
        if row.get("tier") == tier and row.get("kind") == "safer_ceiling"
    ]
    current = next((row for row in safe_rows if row.get("player") == player), None)
    if current is None:
        return {"result": "UNKNOWN"}

    def at_cap(row: dict[str, Any]) -> bool:
        return row["used"] >= row["cap"]

    if not at_cap(current):
        return {"result": "KEEP", "player": player}
    candidate = next(
        (
            row
            for row in safe_rows
            if row.get("player") != player and not at_cap(row)
        ),
        None,
    )
    if candidate is None:
        return {"result": "NO_ALT"}
    return {"result": "SWAP", "player": candidate["player"]}


def blank_row(
    case_id: str, ticket: Any, in_ranking: bool, profile: str, description: str
) -> dict[str, Any]:
    if isinstance(ticket, dict):
        sport = ticket.get("sport", "")
        product = ticket.get("product", "")
        synth_date = ticket.get("synthetic_date", "")
        legs = ticket.get("legs")
        leg_count = len(legs) if isinstance(legs, list) else 0
        stake_val = show(ticket.get("stake"))
        rho_val = show(ticket.get("rho", 0.0))
    else:
        sport = product = synth_date = ""
        leg_count = 0
        stake_val = ""
        rho_val = ""
    row: dict[str, Any] = {field: None for field in CSV_FIELDS}
    row.update(
        {
            "case_id": case_id,
            "sport": str(sport),
            "product": str(product),
            "synthetic_date": str(synth_date),
            "leg_count": leg_count,
            "profile": profile,
            "in_ranking": bool(in_ranking),
            "stake_dollars": stake_val,
            "rho": rho_val,
            "status": REJECTED,
            "reason_code": "",
            "requested_player": "",
            "placed_player": "",
            "live_placement": False,
            "synthetic": True,
            "description": description,
        }
    )
    return row


def audit_ticket(
    case_id: str,
    ticket: Any,
    *,
    in_ranking: bool = False,
    profile: str = "",
    description: str = "",
) -> dict[str, Any]:
    row = blank_row(case_id, ticket, in_ranking, profile, description)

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

    # Stakes and prices before any multiplier/fee math.
    ok, code = check_stake(ticket.get("stake"))
    if not ok:
        return reject(code)
    for leg in legs:
        if not isinstance(leg, dict):
            return reject("REJECT_INVALID_CANDIDATE")
        ok, code = check_price(leg.get("price"))
        if not ok:
            return reject(code)

    ok, code = check_sport(ticket.get("sport"))
    if not ok:
        return reject(code)
    ok, code = check_date(ticket.get("synthetic_date"))
    if not ok:
        return reject(code)

    product = ticket.get("product")
    if product not in ("KALSHI_COMBO", "DABBLE_SLIP"):
        return reject("REJECT_UNKNOWN_PRODUCT")
    if product == "DABBLE_SLIP" and len(legs) != DABBLE_LEGS:
        return reject("REJECT_DABBLE_LEG_COUNT")
    if product == "KALSHI_COMBO" and len(legs) > 16:
        return reject("REJECT_KALSHI_OVER_16")

    for leg in legs:
        ok, code = check_side(leg.get("side"))
        if not ok:
            return reject(code)

    ok, code, rho = check_rho(ticket.get("rho", 0.0))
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
        outcome = same_tier_swap(ladder, str(player), tier)
        if outcome["result"] == "NO_ALT":
            return reject("REJECT_NO_SAME_TIER_ALT", requested=str(player))
        if outcome["result"] == "UNKNOWN":
            return reject("REJECT_UNKNOWN_LADDER_RUNG", requested=str(player))
        if outcome["result"] == "SWAP":
            swapped = True
            placed.append(str(outcome["player"]))
        else:
            placed.append(str(player))

    prices = [float(leg["price"]) for leg in legs]
    n = len(prices)
    p_ind = 1.0
    for price in prices:
        p_ind *= price
    corr_factor = 1.0 + rho * (n - 1)
    p_corr = p_ind * corr_factor
    if not (0.0 < p_corr < 1.0):
        return reject("REJECT_CORR_PROB_OUT_OF_RANGE")

    m_ind = 1.0 / p_ind
    m_corr = 1.0 / p_corr
    fee_single_ind = fee_dollars(p_ind)
    fee_single_corr = fee_dollars(p_corr)
    fee_leg_sum = sum(fee_dollars(price) for price in prices)
    stake = float(ticket["stake"])

    row.update(
        {
            "status": VALID,
            "reason_code": "OK_SAME_TIER_SWAP" if swapped else "OK",
            "requested_player": ";".join(asked),
            "placed_player": ";".join(placed),
            "stake_dollars": stake,
            "rho": rho,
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
    )
    return row


def profile_prices(sport: str, n: int, profile: str) -> tuple[list[float], float]:
    b = BASE_PRICES[sport]
    if profile == "anchor_balanced":
        return [b] * n, 0.0
    if profile == "corr_loaded":
        rho_hi = HIGH_RHOS[sport]
        factor = 1.0 + rho_hi * (n - 1)
        ratio = 1.0 + 0.45 * (factor - 1.0)
        price = b / (ratio ** (1.0 / n))
        return [price] * n, rho_hi
    if profile == "balanced_fee_loaded":
        price = b * (0.88 ** (1.0 / n))
        return [price] * n, 0.0
    if profile == "skew_low_fee":
        q_bal = 0.88 * (b ** n)
        q_skew = 1.004 * q_bal
        p_low = max(0.55 * b, q_skew / 0.94)
        p_high = (q_skew / p_low) ** (1.0 / (n - 1))
        return [p_low] + [p_high] * (n - 1), 0.0
    raise ValueError(profile)


def legs_for(sport: str, prices: list[float]) -> list[dict[str, Any]]:
    return [
        {
            "player": f"Audit {sport} Leg {idx + 1:02d}",
            "side": NO_SIDE if idx % 5 == 0 else YES_PROT,
            "price": price,
        }
        for idx, price in enumerate(prices)
    ]


def ladder_with_alt(sport: str) -> tuple[list[dict[str, Any]], str, str]:
    asked = f"Audit {sport} Capped"
    alt = f"Audit {sport} Alt"
    ladder = [
        {
            "tier": "T3",
            "player": asked,
            "kind": "safer_ceiling",
            "used": 200,
            "cap": 200,
        },
        {
            "tier": "T3",
            "player": asked,
            "kind": "tighter_rung",
            "used": 0,
            "cap": 200,
        },
        {
            "tier": "T3",
            "player": alt,
            "kind": "safer_ceiling",
            "used": 30,
            "cap": 200,
        },
    ]
    return ladder, asked, alt


def ladder_without_alt(sport: str) -> tuple[list[dict[str, Any]], str]:
    asked = f"Audit {sport} Capped"
    ladder = [
        {
            "tier": "T3",
            "player": asked,
            "kind": "safer_ceiling",
            "used": 200,
            "cap": 200,
        },
        {
            "tier": "T3",
            "player": asked,
            "kind": "tighter_rung",
            "used": 0,
            "cap": 200,
        },
        {
            "tier": "T3",
            "player": f"Audit {sport} Also Capped",
            "kind": "safer_ceiling",
            "used": 200,
            "cap": 200,
        },
        {
            "tier": "T2",
            "player": f"Audit {sport} Tighter Tier",
            "kind": "safer_ceiling",
            "used": 0,
            "cap": 200,
        },
    ]
    return ladder, asked


STAKE_TRAPS = {
    "NBA": ("NaN stake", float("nan")),
    "NFL": ("infinite stake", float("inf")),
    "NHL": ("zero stake", 0),
    "NCAAB": ("negative stake", -7.5),
    "NCAAF": ("bool stake", True),
    "MLB": ("numeric string stake", "25"),
}
PRICE_TRAPS = {
    "NBA": ("NaN price", float("nan")),
    "NFL": ("-infinite price", float("-inf")),
    "NHL": ("zero price", 0),
    "NCAAB": ("negative price", -0.2),
    "NCAAF": ("bool price", False),
    "MLB": ("numeric string price", "0.60"),
}
SIDE_TRAPS = {
    "NBA": ("lowercase side", "yes *prot"),
    "NFL": ("missing side", None),
    "NHL": ("mixed side", "Yes *PROT"),
    "NCAAB": ("trailing-space side", "YES *PROT "),
    "NCAAF": ("bare YES with space", "YES "),
    "MLB": ("lowercase suffix", "YES *prot"),
}


def build_specs() -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    profiles = (
        "anchor_balanced",
        "corr_loaded",
        "skew_low_fee",
        "balanced_fee_loaded",
    )
    for sport in CORE:
        for n in LEG_COUNTS:
            for profile in profiles:
                prices, rho = profile_prices(sport, n, profile)
                ticket = {
                    "sport": sport,
                    "product": "KALSHI_COMBO",
                    "synthetic_date": AUDIT_DATES[sport],
                    "stake": 100.0,
                    "rho": rho,
                    "legs": legs_for(sport, prices),
                }
                specs.append(
                    {
                        "case_id": f"rank_{sport}_n{n}_{profile}",
                        "ticket": ticket,
                        "in_ranking": True,
                        "profile": profile,
                        "description": (
                            f"Synthetic {sport} {n}-leg combo profile {profile} "
                            f"(rho={rho:.4f})"
                        ),
                    }
                )

    for sport in CORE:
        base = BASE_PRICES[sport]
        synth_date = AUDIT_DATES[sport]

        def ticket(product: str = "KALSHI_COMBO", count: int = 2) -> dict[str, Any]:
            return {
                "sport": sport,
                "product": product,
                "synthetic_date": synth_date,
                "stake": 40.0,
                "rho": 0.0,
                "legs": legs_for(sport, [base] * count),
            }

        specs.append(
            {
                "case_id": f"guard_dabble16_{sport}",
                "ticket": ticket("DABBLE_SLIP", 16),
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic valid 16-leg Dabble slip for {sport}",
            }
        )
        bad_count = 15 if sport in ("NBA", "NFL", "NHL") else 17
        specs.append(
            {
                "case_id": f"guard_dabble{bad_count}_{sport}",
                "ticket": ticket("DABBLE_SLIP", bad_count),
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic {bad_count}-leg Dabble slip rejected for {sport}",
            }
        )

        desc, val = STAKE_TRAPS[sport]
        t = ticket()
        t["stake"] = val
        specs.append(
            {
                "case_id": f"guard_bad_stake_{sport}",
                "ticket": t,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic {desc} rejected before math for {sport}",
            }
        )

        desc, val = PRICE_TRAPS[sport]
        t = ticket()
        t["legs"][1]["price"] = val
        specs.append(
            {
                "case_id": f"guard_bad_price_{sport}",
                "ticket": t,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic {desc} rejected before math for {sport}",
            }
        )

        desc, val = SIDE_TRAPS[sport]
        t = ticket()
        t["legs"][1]["side"] = val
        specs.append(
            {
                "case_id": f"guard_bad_side_{sport}",
                "ticket": t,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic {desc} rejected as invalid side for {sport}",
            }
        )

        ladder, asked, _ = ladder_with_alt(sport)
        t = ticket(count=1)
        t["legs"][0].update({"player": asked, "tier": "T3", "side": YES_PROT})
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
        t = ticket(count=1)
        t["legs"][0].update({"player": asked2, "tier": "T3", "side": YES_PROT})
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
            "legs": legs_for("NBA", [0.60, 0.60]),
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


def run_audit() -> list[dict[str, Any]]:
    rows = [
        audit_ticket(
            spec["case_id"],
            copy.deepcopy(spec["ticket"]),
            in_ranking=spec["in_ranking"],
            profile=spec["profile"],
            description=spec["description"],
        )
        for spec in build_specs()
    ]
    by_id = {row["case_id"]: row for row in rows}
    for sport in CORE:
        ranking = [
            row
            for row in rows
            if row["sport"] == sport and row["in_ranking"] and row["status"] == VALID
        ]
        for variant, metric_key in RANK_KEYS.items():
            ordered = sorted(ranking, key=lambda row: (-row[metric_key], row["case_id"]))
            for position, row in enumerate(ordered, start=1):
                by_id[row["case_id"]][f"rank_{variant}"] = position
    return rows


def order_for(rows: list[dict[str, Any]], variant: str) -> list[str]:
    return [row["case_id"] for row in sorted(rows, key=lambda r: (r[f"rank_{variant}"], r["case_id"]))]


def inversions(base_order: list[str], other_order: list[str]) -> int:
    pos = {case_id: i for i, case_id in enumerate(other_order)}
    return sum(
        1
        for i in range(len(base_order))
        for j in range(i + 1, len(base_order))
        if pos[base_order[i]] > pos[base_order[j]]
    )


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    per_sport: dict[str, Any] = {}
    for sport in CORE:
        ranking = [
            row
            for row in rows
            if row["sport"] == sport and row["in_ranking"] and row["status"] == VALID
        ]
        orders = {variant: order_for(ranking, variant) for variant in RANK_KEYS}
        base = orders["gross_ind"]
        per_sport[sport] = {
            "ticket_count": len(ranking),
            "corr_reorders": orders["gross_ind"] != orders["gross_corr"],
            "corr_reorders_net_single": orders["net_ind_single"] != orders["net_corr_single"],
            "single_fee_reorders_ind": orders["gross_ind"] != orders["net_ind_single"],
            "single_fee_reorders_corr": orders["gross_corr"] != orders["net_corr_single"],
            "legsum_reorders_ind": orders["gross_ind"] != orders["net_ind_legsum"],
            "legsum_reorders_corr": orders["gross_corr"] != orders["net_corr_legsum"],
            "corr_inversions": inversions(base, orders["gross_corr"]),
            "single_fee_inversions": inversions(base, orders["net_ind_single"]),
            "legsum_inversions": inversions(base, orders["net_ind_legsum"]),
            "orders": orders,
        }
    return {
        "label": "SYNTHETIC AUDIT ONLY",
        "by_sport": per_sport,
        "all_corr_reorder": all(x["corr_reorders"] for x in per_sport.values()),
        "any_single_fee_reorder": any(
            x["single_fee_reorders_ind"] or x["single_fee_reorders_corr"]
            for x in per_sport.values()
        ),
        "all_legsum_reorder": all(x["legsum_reorders_ind"] for x in per_sport.values()),
    }


def write_csv(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: ("" if row.get(key) is None else row.get(key)) for key in CSV_FIELDS})


def main() -> None:
    rows = run_audit()
    out_path = Path(__file__).resolve().with_name("ticket_cases.csv")
    write_csv(out_path, rows)
    summary = summarize(rows)
    print("SYNTHETIC audit of Lane 56")
    print("sport  corr  single_fee  legsum  corr_inv  single_inv  legsum_inv")
    for sport in CORE:
        item = summary["by_sport"][sport]
        print(
            f"{sport:<6} {str(item['corr_reorders']):>5} "
            f"{str(item['single_fee_reorders_ind']):>10} "
            f"{str(item['legsum_reorders_ind']):>7} "
            f"{item['corr_inversions']:>9} "
            f"{item['single_fee_inversions']:>10} "
            f"{item['legsum_inversions']:>10}"
        )
    print(f"wrote {out_path} rows={len(rows)}")


if __name__ == "__main__":
    main()
