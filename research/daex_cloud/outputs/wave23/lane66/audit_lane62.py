#!/usr/bin/env python3
"""Independent synthetic audit of Lane 62 combo-multiplier leg-cap findings.

SYNTHETIC ONLY. No orders, no network, no database access, no Lane 62 imports.
"""

from __future__ import annotations

import copy
import csv
import math
from datetime import date
from pathlib import Path
from typing import Any, Iterable

CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
LEG_COUNTS = (2, 16)
OVERCAP_COUNTS = (17, 20)
FEE_RATE = 0.07
YES_PROT = "YES *PROT"
NO_SIDE = "NO"
DATE_LIMIT = date(2026, 12, 26)

VALID = "VALID"
REJECTED = "REJECTED"

DATES = {
    "NBA": "2026-09-18",
    "NFL": "2026-10-07",
    "NHL": "2026-10-21",
    "NCAAB": "2026-11-04",
    "NCAAF": "2026-11-18",
    "MLB": "2026-12-08",
}
BASE = {
    "NBA": 0.59,
    "NFL": 0.63,
    "NHL": 0.61,
    "NCAAB": 0.57,
    "NCAAF": 0.60,
    "MLB": 0.55,
}
RHO_HIGH = {
    "NBA": 0.11,
    "NFL": 0.13,
    "NHL": 0.09,
    "NCAAB": 0.15,
    "NCAAF": 0.12,
    "MLB": 0.10,
}

METRIC_FIELDS = {
    "gross_ind": "gross_ind_multiplier",
    "gross_corr": "gross_corr_multiplier",
    "net_single": "net_ind_single",
    "net_legsum": "net_ind_legsum",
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
    "fee_single_per_contract",
    "fee_leg_sum_per_contract",
    "fee_total_single_for_stake",
    "fee_total_legsum_for_stake",
    "net_ind_single",
    "net_ind_legsum",
    "rank_gross_ind",
    "rank_gross_corr",
    "rank_net_single",
    "rank_net_legsum",
    "hypothetical_uncapped_gross_ind",
    "hypothetical_uncapped_gross_corr",
    "hypothetical_uncapped_net_single",
    "hypothetical_uncapped_net_legsum",
    "over_16_rejected",
    "live_placement",
    "synthetic",
    "description",
]


def shown(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
    return value


def taker_fee(price: float) -> float:
    """0.07*P*(1-P) dollars per $1-notional contract, P in dollars."""
    return FEE_RATE * price * (1.0 - price)


def stake_error(value: Any) -> str | None:
    if isinstance(value, bool):
        return "REJECT_BOOL_STAKE"
    if not isinstance(value, (int, float)):
        return "REJECT_NON_NUMERIC_STAKE"
    if isinstance(value, float) and math.isnan(value):
        return "REJECT_NAN_STAKE"
    if isinstance(value, float) and math.isinf(value):
        return "REJECT_INF_STAKE"
    if value <= 0:
        return "REJECT_NONPOSITIVE_STAKE"
    return None


def price_error(value: Any) -> str | None:
    if isinstance(value, bool):
        return "REJECT_BOOL_PRICE"
    if not isinstance(value, (int, float)):
        return "REJECT_NON_NUMERIC_PRICE"
    if isinstance(value, float) and math.isnan(value):
        return "REJECT_NAN_PRICE"
    if isinstance(value, float) and math.isinf(value):
        return "REJECT_INF_PRICE"
    if value <= 0:
        return "REJECT_NONPOSITIVE_PRICE"
    if value > 1:
        return "REJECT_PRICE_ABOVE_ONE"
    return None


def side_error(value: Any) -> str | None:
    if not isinstance(value, str) or value not in (YES_PROT, NO_SIDE):
        return "REJECT_INVALID_SIDE"
    return None


def sport_error(value: Any) -> str | None:
    if value not in CORE:
        return "REJECT_UNSUPPORTED_SPORT"
    return None


def date_error(value: Any) -> str | None:
    if not isinstance(value, str):
        return "REJECT_INVALID_DATE"
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return "REJECT_INVALID_DATE"
    if parsed > DATE_LIMIT:
        return "REJECT_DATE_ON_OR_AFTER_2026_12_27"
    return None


def rho_value(value: Any) -> tuple[str | None, float]:
    if value is None:
        return None, 0.0
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "REJECT_INVALID_RHO", 0.0
    if not math.isfinite(float(value)) or value < 0 or value >= 1:
        return "REJECT_INVALID_RHO", 0.0
    return None, float(value)


def cap_swap(
    ladder: list[dict[str, Any]], player: str, tier: Any
) -> dict[str, Any]:
    safe = [
        r
        for r in ladder
        if r.get("tier") == tier and r.get("slot") == "safer_ceiling"
    ]
    cur = next((r for r in safe if r.get("player") == player), None)
    if cur is None:
        return {"kind": "UNKNOWN"}

    def full(r: dict[str, Any]) -> bool:
        return r["exposure_used"] >= r["exposure_cap"]

    if not full(cur):
        return {"kind": "KEEP", "player": player}
    alt = next(
        (r for r in safe if r.get("player") != player and not full(r)), None
    )
    if alt is None:
        return {"kind": "NO_ALT"}
    return {"kind": "SWAP", "player": alt["player"]}


def math_metrics(prices: list[float], rho: float, stake: float) -> dict[str, float]:
    n = len(prices)
    p_ind = 1.0
    for p in prices:
        p_ind *= p
    corr_factor = 1.0 + rho * (n - 1)
    p_corr = p_ind * corr_factor
    if not (0.0 < p_corr < 1.0):
        raise ValueError("correlation probability out of range")
    m_ind = 1.0 / p_ind
    m_corr = 1.0 / p_corr
    fee_single = taker_fee(p_ind)
    fee_legsum = sum(taker_fee(p) for p in prices)
    return {
        "independence_prob": p_ind,
        "correlation_factor": corr_factor,
        "correlation_prob": p_corr,
        "gross_ind_multiplier": m_ind,
        "gross_corr_multiplier": m_corr,
        "fee_single_per_contract": fee_single,
        "fee_leg_sum_per_contract": fee_legsum,
        "fee_total_single_for_stake": stake * m_ind * fee_single,
        "fee_total_legsum_for_stake": stake * m_ind * fee_legsum,
        "net_ind_single": m_ind * (1.0 - fee_single),
        "net_ind_legsum": m_ind * (1.0 - fee_legsum),
    }


def blank_row(
    case_id: str, ticket: Any, in_ranking: bool, profile: str, description: str
) -> dict[str, Any]:
    row: dict[str, Any] = {field: None for field in CSV_FIELDS}
    if isinstance(ticket, dict):
        legs = ticket.get("legs")
        row.update(
            {
                "sport": str(ticket.get("sport", "")),
                "product": str(ticket.get("product", "")),
                "synthetic_date": str(ticket.get("synthetic_date", "")),
                "leg_count": len(legs) if isinstance(legs, list) else 0,
                "stake_dollars": shown(ticket.get("stake")),
                "rho": shown(ticket.get("rho", 0.0)),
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
            "over_16_rejected": False,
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
    row = blank_row(case_id, ticket, in_ranking, profile, description)

    def reject(code: str, asked: str = "", placed: str = "") -> dict[str, Any]:
        row["status"] = REJECTED
        row["reason_code"] = code
        row["requested_player"] = asked
        row["placed_player"] = placed
        return row

    if not isinstance(ticket, dict):
        return reject("REJECT_INVALID_CANDIDATE")
    legs = ticket.get("legs")
    if not isinstance(legs, list) or not legs:
        return reject("REJECT_INVALID_CANDIDATE")

    # Stakes and prices before any multiplier math.
    err = stake_error(ticket.get("stake"))
    if err:
        return reject(err)
    for leg in legs:
        if not isinstance(leg, dict):
            return reject("REJECT_INVALID_CANDIDATE")
        err = price_error(leg.get("price"))
        if err:
            return reject(err)

    err = sport_error(ticket.get("sport"))
    if err:
        return reject(err)
    err = date_error(ticket.get("synthetic_date"))
    if err:
        return reject(err)

    product = ticket.get("product")
    if product not in ("KALSHI_COMBO", "DABBLE_SLIP"):
        return reject("REJECT_UNKNOWN_PRODUCT")

    for leg in legs:
        err = side_error(leg.get("side"))
        if err:
            return reject(err)

    err, rho = rho_value(ticket.get("rho", 0.0))
    if err:
        return reject(err)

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
        outcome = cap_swap(ladder, str(player), tier)
        if outcome["kind"] == "NO_ALT":
            return reject("REJECT_NO_SAME_TIER_ALT", asked=str(player))
        if outcome["kind"] == "UNKNOWN":
            return reject("REJECT_UNKNOWN_LADDER_RUNG", asked=str(player))
        if outcome["kind"] == "SWAP":
            swapped = True
            placed.append(str(outcome["player"]))
        else:
            placed.append(str(player))

    if product == "KALSHI_COMBO" and ticket.get("protected_picks_enabled") is not True:
        return reject("REJECT_KALSHI_PROTECTED_PICKS_REQUIRED")
    if len(legs) > 16:
        prices = [float(leg["price"]) for leg in legs]
        try:
            hypo = math_metrics(prices, rho, float(ticket["stake"]))
        except ValueError:
            return reject("REJECT_CORR_PROB_OUT_OF_RANGE")
        row["hypothetical_uncapped_gross_ind"] = hypo["gross_ind_multiplier"]
        row["hypothetical_uncapped_gross_corr"] = hypo["gross_corr_multiplier"]
        row["hypothetical_uncapped_net_single"] = hypo["net_ind_single"]
        row["hypothetical_uncapped_net_legsum"] = hypo["net_ind_legsum"]
        row["over_16_rejected"] = True
        return reject("REJECT_OVER_16_LEG_CAP")
    if product == "DABBLE_SLIP" and len(legs) != 16:
        return reject("REJECT_DABBLE_LEG_COUNT")

    prices = [float(leg["price"]) for leg in legs]
    try:
        metrics = math_metrics(prices, rho, float(ticket["stake"]))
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


def prices_for(sport: str, n: int, profile: str) -> tuple[list[float], float]:
    b = BASE[sport]
    if profile == "calm_anchor":
        return [b] * n, 0.0
    if profile == "corr_jump":
        rho_hi = RHO_HIGH[sport]
        factor = 1.0 + rho_hi * (n - 1)
        ratio = 1.0 + 0.45 * (factor - 1.0)
        p = b / (ratio ** (1.0 / n))
        return [p] * n, rho_hi
    if profile == "fee_heavy_balanced":
        p = b * (0.90 ** (1.0 / n))
        return [p] * n, 0.0
    if profile == "fee_light_skew":
        q_bal = 0.90 * (b ** n)
        q_skew = 1.003 * q_bal
        p_low = max(0.56 * b, q_skew / 0.93)
        p_high = (q_skew / p_low) ** (1.0 / (n - 1))
        return [p_low] + [p_high] * (n - 1), 0.0
    raise ValueError(profile)


def legs(sport: str, prices: list[float]) -> list[dict[str, Any]]:
    return [
        {
            "player": f"Audit {sport} Leg {i + 1:02d}",
            "side": NO_SIDE if i % 5 == 0 else YES_PROT,
            "price": p,
        }
        for i, p in enumerate(prices)
    ]


def ladder_alt(sport: str) -> tuple[list[dict[str, Any]], str, str]:
    asked = f"Audit {sport} Capped"
    alt = f"Audit {sport} Alternative"
    rows = [
        {
            "tier": "T5",
            "player": asked,
            "slot": "safer_ceiling",
            "exposure_used": 180,
            "exposure_cap": 180,
        },
        {
            "tier": "T5",
            "player": asked,
            "slot": "tighter_rung",
            "exposure_used": 0,
            "exposure_cap": 180,
        },
        {
            "tier": "T5",
            "player": alt,
            "slot": "safer_ceiling",
            "exposure_used": 20,
            "exposure_cap": 180,
        },
    ]
    return rows, asked, alt


def ladder_no_alt(sport: str) -> tuple[list[dict[str, Any]], str]:
    asked = f"Audit {sport} Capped"
    rows = [
        {
            "tier": "T5",
            "player": asked,
            "slot": "safer_ceiling",
            "exposure_used": 180,
            "exposure_cap": 180,
        },
        {
            "tier": "T5",
            "player": asked,
            "slot": "tighter_rung",
            "exposure_used": 0,
            "exposure_cap": 180,
        },
        {
            "tier": "T5",
            "player": f"Audit {sport} Other Capped",
            "slot": "safer_ceiling",
            "exposure_used": 180,
            "exposure_cap": 180,
        },
        {
            "tier": "T4",
            "player": f"Audit {sport} Tighter Tier",
            "slot": "safer_ceiling",
            "exposure_used": 0,
            "exposure_cap": 180,
        },
    ]
    return rows, asked


def base_ticket(
    sport: str,
    product: str = "KALSHI_COMBO",
    count: int = 2,
    protected: bool = True,
    date_text: str | None = None,
) -> dict[str, Any]:
    return {
        "sport": sport,
        "product": product,
        "synthetic_date": date_text or DATES[sport],
        "stake": 40.0,
        "rho": 0.0,
        "protected_picks_enabled": protected,
        "legs": legs(sport, [BASE[sport]] * count),
    }


def build_specs() -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    profiles = (
        "calm_anchor",
        "corr_jump",
        "fee_light_skew",
        "fee_heavy_balanced",
    )
    for sport in CORE:
        for n in LEG_COUNTS:
            for profile in profiles:
                prices, rho = prices_for(sport, n, profile)
                product = "DABBLE_SLIP" if n == 16 else "KALSHI_COMBO"
                ticket = {
                    "sport": sport,
                    "product": product,
                    "synthetic_date": DATES[sport],
                    "stake": 100.0,
                    "rho": rho,
                    "protected_picks_enabled": True,
                    "legs": legs(sport, prices),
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
        for over_n in OVERCAP_COUNTS:
            prices, rho = prices_for(sport, over_n, "calm_anchor")
            ticket = {
                "sport": sport,
                "product": "DABBLE_SLIP",
                "synthetic_date": DATES[sport],
                "stake": 100.0,
                "rho": rho,
                "protected_picks_enabled": True,
                "legs": legs(sport, prices),
            }
            specs.append(
                {
                    "case_id": f"overcap_{sport}_n{over_n}_calm_anchor",
                    "ticket": ticket,
                    "in_ranking": False,
                    "profile": "overcap_calm_anchor",
                    "description": (
                        f"Synthetic otherwise-legal {over_n}-leg {sport} route "
                        "rejected by 16-leg cap"
                    ),
                }
            )

    # Compact representative guard rows; unit tests cover all invalid types.
    t = base_ticket("NBA")
    t["stake"] = float("nan")
    specs.append(
        {
            "case_id": "guard_bad_stake_NBA",
            "ticket": t,
            "in_ranking": False,
            "profile": "",
            "description": "Synthetic NaN stake rejected before math for NBA",
        }
    )
    t = base_ticket("NFL")
    t["legs"][1]["price"] = float("inf")
    specs.append(
        {
            "case_id": "guard_bad_price_NFL",
            "ticket": t,
            "in_ranking": False,
            "profile": "",
            "description": "Synthetic infinite leg price rejected before math for NFL",
        }
    )
    t = base_ticket("NHL")
    t["legs"][1]["side"] = "YES "
    specs.append(
        {
            "case_id": "guard_bad_side_NHL",
            "ticket": t,
            "in_ranking": False,
            "profile": "",
            "description": "Synthetic whitespace side rejected as invalid side for NHL",
        }
    )
    specs.append(
        {
            "case_id": "guard_kalshi_protected_disabled_NCAAB",
            "ticket": base_ticket("NCAAB", protected=False),
            "in_ranking": False,
            "profile": "",
            "description": "Synthetic Kalshi route without Protected Picks enabled rejected for NCAAB",
        }
    )
    specs.append(
        {
            "case_id": "guard_dabble_15_NCAAF",
            "ticket": base_ticket("NCAAF", "DABBLE_SLIP", 15),
            "in_ranking": False,
            "profile": "",
            "description": "Synthetic 15-leg Dabble slip rejected for NCAAF",
        }
    )
    ladder, asked, _ = ladder_alt("MLB")
    t = base_ticket("MLB", count=1)
    t["legs"][0].update({"player": asked, "tier": "T5", "side": YES_PROT})
    t["ladder"] = ladder
    specs.append(
        {
            "case_id": "guard_capped_swap_MLB",
            "ticket": t,
            "in_ranking": False,
            "profile": "",
            "description": "Synthetic capped MLB player swaps to different same-tier player, never tighter rung",
        }
    )
    ladder2, asked2 = ladder_no_alt("NBA")
    t = base_ticket("NBA", count=1)
    t["legs"][0].update({"player": asked2, "tier": "T5", "side": YES_PROT})
    t["ladder"] = ladder2
    specs.append(
        {
            "case_id": "guard_capped_no_alt_NBA",
            "ticket": t,
            "in_ranking": False,
            "profile": "",
            "description": "Synthetic capped NBA player with no same-tier alternative rejects, never tighter rung",
        }
    )
    for non_core in ("soccer", "tennis", "UFC"):
        t = base_ticket("NBA")
        t["sport"] = non_core
        specs.append(
            {
                "case_id": f"guard_non_core_{non_core}",
                "ticket": t,
                "in_ranking": False,
                "profile": "",
                "description": f"Synthetic non-core sport {non_core} rejected",
            }
        )
    return specs


def run_audit() -> list[dict[str, Any]]:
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
        "net_ind_single": "rank_net_single",
        "net_ind_legsum": "rank_net_legsum",
    }
    for sport in CORE:
        valid_ranking = [
            r
            for r in rows
            if r["sport"] == sport and r["in_ranking"] and r["status"] == VALID
        ]
        for metric, rank_key in rank_fields.items():
            ordered = sorted(valid_ranking, key=lambda r: (-r[metric], r["case_id"]))
            for pos, row in enumerate(ordered, start=1):
                by_id[row["case_id"]][rank_key] = pos
    return rows


def order_names(rows: list[dict[str, Any]], metric: str, uncapped: bool = False) -> list[str]:
    def val(row: dict[str, Any]) -> float:
        if uncapped and row["over_16_rejected"]:
            key_map = {
                "gross_ind_multiplier": "hypothetical_uncapped_gross_ind",
                "gross_corr_multiplier": "hypothetical_uncapped_gross_corr",
                "net_ind_single": "hypothetical_uncapped_net_single",
                "net_ind_legsum": "hypothetical_uncapped_net_legsum",
            }
            return row[key_map[metric]]
        return row[metric]

    return [r["case_id"] for r in sorted(rows, key=lambda r: (-val(r), r["case_id"]))]


def inv_count(base_order: list[str], other_order: list[str]) -> int:
    pos = {cid: i for i, cid in enumerate(other_order)}
    return sum(
        1
        for i in range(len(base_order))
        for j in range(i + 1, len(base_order))
        if pos[base_order[i]] > pos[base_order[j]]
    )


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_sport: dict[str, Any] = {}
    for sport in CORE:
        valid = [
            r
            for r in rows
            if r["sport"] == sport and r["in_ranking"] and r["status"] == VALID
        ]
        over = [
            r
            for r in rows
            if r["sport"] == sport
            and r["status"] == REJECTED
            and r["reason_code"] == "REJECT_OVER_16_LEG_CAP"
        ]
        orders = {
            key: order_names(valid, metric, uncapped=False)
            for key, metric in METRIC_FIELDS.items()
        }
        base = orders["gross_ind"]
        uncapped_orders = {
            key: order_names(valid + over, metric, uncapped=True)
            for key, metric in METRIC_FIELDS.items()
        }
        selected_capped = {key: orders[key][0] for key in METRIC_FIELDS}
        selected_uncapped = {key: uncapped_orders[key][0] for key in METRIC_FIELDS}
        changes = {
            key: selected_capped[key] != selected_uncapped[key]
            for key in METRIC_FIELDS
        }
        by_sport[sport] = {
            "valid_ranking_count": len(valid),
            "overcap_rejected_count": len(over),
            "correlation_reorders": orders["gross_ind"] != orders["gross_corr"],
            "single_fee_reorders": orders["gross_ind"] != orders["net_single"],
            "legsum_reorders": orders["gross_ind"] != orders["net_legsum"],
            "correlation_inversions": inv_count(base, orders["gross_corr"]),
            "single_fee_inversions": inv_count(base, orders["net_single"]),
            "legsum_inversions": inv_count(base, orders["net_legsum"]),
            "selected_capped": selected_capped,
            "selected_uncapped": selected_uncapped,
            "cap_changes_selected_by_metric": changes,
            "cap_changes_selected_gross_ind": changes["gross_ind"],
            "cap_changes_selected_all_metrics": all(changes.values()),
        }
    return {
        "label": "SYNTHETIC ONLY",
        "by_sport": by_sport,
        "over_16_rejected_total": sum(
            x["overcap_rejected_count"] for x in by_sport.values()
        ),
        "all_correlation_reorder": all(
            x["correlation_reorders"] for x in by_sport.values()
        ),
        "no_single_fee_reorder": all(
            not x["single_fee_reorders"] for x in by_sport.values()
        ),
        "all_legsum_reorder": all(x["legsum_reorders"] for x in by_sport.values()),
        "all_cap_changes_gross": all(
            x["cap_changes_selected_gross_ind"] for x in by_sport.values()
        ),
        "all_cap_changes_all_metrics": all(
            x["cap_changes_selected_all_metrics"] for x in by_sport.values()
        ),
    }


def write_csv(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in CSV_FIELDS})


def main() -> None:
    rows = run_audit()
    out_path = Path(__file__).resolve().with_name("ticket_cases.csv")
    write_csv(out_path, rows)
    summary = summarize(rows)
    print("SYNTHETIC audit of Lane 62")
    print("sport  corr  single_fee  legsum  corr_inv  single_inv  legsum_inv  cap_changes_all  overcap_rejected")
    for sport in CORE:
        item = summary["by_sport"][sport]
        print(
            f"{sport:<6} {str(item['correlation_reorders']):>5} "
            f"{str(item['single_fee_reorders']):>10} "
            f"{str(item['legsum_reorders']):>7} "
            f"{item['correlation_inversions']:>9} "
            f"{item['single_fee_inversions']:>10} "
            f"{item['legsum_inversions']:>10} "
            f"{str(item['cap_changes_selected_all_metrics']):>15} "
            f"{item['overcap_rejected_count']:>16}"
        )
    print(f"over_16_rejected_total={summary['over_16_rejected_total']}")
    print(f"wrote {out_path} rows={len(rows)}")


if __name__ == "__main__":
    main()
