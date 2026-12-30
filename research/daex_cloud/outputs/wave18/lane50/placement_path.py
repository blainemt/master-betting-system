#!/usr/bin/env python3
"""Paper-only placement-path simulator (Lane 50).

SYNTHETIC / RESEARCH ONLY. This module never submits an order, never calls a
network, and never touches a live database. Every decision is either
PAPER_PASS or PAPER_REJECT with live_placement fixed to False.
"""

from __future__ import annotations

import copy
import csv
import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Iterable

CORE_SIX = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
PRODUCTS = ("KALSHI_COMBO", "DABBLE_SLIP")
REQUIRED_DABBLE_LEGS = 16
FILL_FAIR_FLOOR = 0.60
PROTECTED_YES_SIDE = "YES *PROT"
NO_SIDE = "NO"

MAX_SYNTHETIC_DATE = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)

PAPER_PASS = "PAPER_PASS"
PAPER_REJECT = "PAPER_REJECT"


@dataclass(frozen=True)
class PaperDecision:
    case_id: str
    sport: str
    product: str
    synthetic_date: str
    paper_decision: str
    reason_code: str
    requested_player: str = ""
    placed_player: str = ""
    detail: str = ""
    live_placement: bool = field(default=False, init=False)
    synthetic: bool = field(default=True, init=False)


def validate_sport(sport: Any) -> tuple[bool, str, str]:
    if sport not in CORE_SIX:
        return False, "REJECT_UNSUPPORTED_SPORT", f"sport {sport!r} is outside core six"
    return True, "SPORT_OK", ""


def validate_synthetic_date(value: Any) -> tuple[bool, str, str]:
    if not isinstance(value, str):
        return False, "REJECT_INVALID_DATE", "synthetic_date must be YYYY-MM-DD text"
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return False, "REJECT_INVALID_DATE", f"invalid date {value!r}"
    if HOLDOUT_START <= parsed <= HOLDOUT_END:
        return False, "REJECT_HOLDOUT_DATE", f"{value} is inside the holdout window"
    if parsed > MAX_SYNTHETIC_DATE:
        return (
            False,
            "REJECT_DATE_OUTSIDE_SYNTHETIC_RANGE",
            f"{value} is after {MAX_SYNTHETIC_DATE.isoformat()}",
        )
    return True, "DATE_OK", ""


def validate_stake(stake: Any) -> tuple[bool, str, str]:
    """Stake must be a finite positive plain numeric dollar amount."""
    if isinstance(stake, bool):
        return False, "REJECT_BOOL_STAKE", "bool is not a dollar stake"
    if not isinstance(stake, (int, float)):
        return False, "REJECT_NON_NUMERIC_STAKE", "stake must be numeric dollars"
    if isinstance(stake, float):
        if math.isnan(stake):
            return False, "REJECT_NAN_STAKE", "stake is NaN"
        if math.isinf(stake):
            return False, "REJECT_INF_STAKE", "stake is infinite"
    if stake <= 0:
        return False, "REJECT_NONPOSITIVE_STAKE", "stake must be positive"
    return True, "STAKE_OK", ""


def validate_side(side: Any) -> tuple[bool, str, str]:
    """Exact 'YES *PROT' required for YES player props; near-misses invalid."""
    if not isinstance(side, str):
        return False, "REJECT_INVALID_SIDE", "side is missing or not text"
    if side == PROTECTED_YES_SIDE:
        return True, "PROTECTED_YES_OK", ""
    if side == NO_SIDE:
        return True, "NO_SIDE_OK", ""
    return (
        False,
        "REJECT_INVALID_SIDE",
        f"side {side!r} is not exact {PROTECTED_YES_SIDE!r} or {NO_SIDE!r}",
    )


def validate_fill_fair(fill: Any, fair: Any) -> tuple[bool, str, str]:
    for name, value in (("fill", fill), ("fair", fair)):
        if value is None:
            return False, "REJECT_MISSING_FILL_FAIR", f"{name} is missing"
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False, "REJECT_NON_NUMERIC_FILL_FAIR", f"{name} is not numeric"
        if isinstance(value, float) and math.isnan(value):
            return False, "REJECT_NONFINITE_FILL_FAIR", f"{name} is NaN"
        if isinstance(value, float) and math.isinf(value):
            return False, "REJECT_NONFINITE_FILL_FAIR", f"{name} is infinite"
        if value > 1:
            return False, "REJECT_FILL_FAIR_ABOVE_ONE", f"{name}={value!r} > 1"
        if value < FILL_FAIR_FLOOR:
            return (
                False,
                "REJECT_FILL_FAIR_BELOW_FLOOR",
                f"{name}={value!r} < {FILL_FAIR_FLOOR}",
            )
    return True, "FILL_FAIR_OK", ""


def resolve_capped_player(
    ladder: list[dict[str, Any]], player: str, tier: Any
) -> dict[str, Any]:
    """Resolve a capped safer ceiling rung inside one ladder tier.

    Replacement must be a different player's uncapped safer ceiling rung at the
    same tier. Tighter rungs and other tiers are never eligible.
    """
    ceiling_entries = [
        entry
        for entry in ladder
        if entry.get("tier") == tier and entry.get("is_safer_ceiling") is True
    ]
    current = next(
        (entry for entry in ceiling_entries if entry.get("player") == player), None
    )
    if current is None:
        return {"code": "REJECT_UNKNOWN_LADDER_RUNG", "action": "NO_BET"}

    def at_cap(entry: dict[str, Any]) -> bool:
        return entry["exposure_used"] >= entry["exposure_cap"]

    if not at_cap(current):
        return {
            "code": "KEEP_CURRENT_PLAYER",
            "action": "KEEP_PLAYER",
            "player": player,
        }
    alternative = next(
        (
            entry
            for entry in ceiling_entries
            if entry.get("player") != player and not at_cap(entry)
        ),
        None,
    )
    if alternative is None:
        return {"code": "REJECT_NO_SAME_TIER_ALTERNATIVE", "action": "NO_BET"}
    return {
        "code": "SWITCH_PLAYER_SAME_TIER",
        "action": "SWITCH_PLAYER",
        "player": alternative["player"],
    }


def simulate_placement(case_id: str, candidate: Any) -> PaperDecision:
    """Run one synthetic candidate through the paper-only checklist."""

    def base() -> dict[str, Any]:
        if not isinstance(candidate, dict):
            return {
                "case_id": case_id,
                "sport": "",
                "product": "",
                "synthetic_date": "",
            }
        return {
            "case_id": case_id,
            "sport": str(candidate.get("sport", "")),
            "product": str(candidate.get("product", "")),
            "synthetic_date": str(candidate.get("synthetic_date", "")),
        }

    def reject(
        code: str,
        detail: str = "",
        requested_player: str = "",
        placed_player: str = "",
    ) -> PaperDecision:
        return PaperDecision(
            **base(),
            paper_decision=PAPER_REJECT,
            reason_code=code,
            requested_player=requested_player,
            placed_player=placed_player,
            detail=detail,
        )

    if not isinstance(candidate, dict):
        return reject("REJECT_INVALID_CANDIDATE", "candidate must be a mapping")

    sport_ok, sport_code, sport_detail = validate_sport(candidate.get("sport"))
    if not sport_ok:
        return reject(sport_code, sport_detail)

    date_ok, date_code, date_detail = validate_synthetic_date(
        candidate.get("synthetic_date")
    )
    if not date_ok:
        return reject(date_code, date_detail)

    legs = candidate.get("legs")
    if not isinstance(legs, list) or not legs:
        return reject("REJECT_INVALID_CANDIDATE", "legs must be a non-empty list")

    # Phase 1: all stakes first, before side, fill/fair, leg-count, or ladder checks.
    for index, leg in enumerate(legs):
        if not isinstance(leg, dict):
            return reject("REJECT_INVALID_LEG", f"leg {index} is not a mapping")
        stake_ok, stake_code, stake_detail = validate_stake(leg.get("stake"))
        if not stake_ok:
            return reject(stake_code, f"leg {index}: {stake_detail}")

    # Ticket/product-level constraints after stakes.
    product = candidate.get("product")
    if product not in PRODUCTS:
        return reject("REJECT_UNKNOWN_PRODUCT", f"unknown product {product!r}")
    if product == "DABBLE_SLIP" and len(legs) != REQUIRED_DABBLE_LEGS:
        return reject(
            "REJECT_DABBLE_LEG_COUNT",
            f"Dabble slip has {len(legs)} legs; exactly {REQUIRED_DABBLE_LEGS} required",
        )
    if product == "KALSHI_COMBO":
        dabble_context = candidate.get("dabble_slip_legs")
        if dabble_context == REQUIRED_DABBLE_LEGS and len(legs) > REQUIRED_DABBLE_LEGS:
            return reject(
                "REJECT_KALSHI_ROUTE_OVER_16_IN_DABBLE16",
                f"Kalshi route has {len(legs)} legs in Dabble-16 context",
            )

    # Phase 2: exact side validation for every leg.
    for index, leg in enumerate(legs):
        side_ok, side_code, side_detail = validate_side(leg.get("side"))
        if not side_ok:
            return reject(side_code, f"leg {index}: {side_detail}")

    # Phase 3: fill/fair presence and floor for every leg.
    for index, leg in enumerate(legs):
        ff_ok, ff_code, ff_detail = validate_fill_fair(
            leg.get("fill"), leg.get("fair")
        )
        if not ff_ok:
            return reject(ff_code, f"leg {index}: {ff_detail}")

    # Phase 4: capped-player same-tier safer-ceiling replacement.
    ladder = candidate.get("ladder", [])
    if ladder is None:
        ladder = []
    if not isinstance(ladder, list):
        return reject("REJECT_INVALID_CANDIDATE", "ladder must be a list")

    requested_players: list[str] = []
    placed_players: list[str] = []
    swapped_any = False
    for leg in legs:
        player = leg.get("player")
        tier = leg.get("tier")
        if player is None or tier is None or not ladder:
            continue
        requested_players.append(str(player))
        resolved = resolve_capped_player(ladder, player, tier)
        if resolved["action"] == "NO_BET":
            if resolved["code"] == "REJECT_NO_SAME_TIER_ALTERNATIVE":
                return reject(
                    "REJECT_NO_SAME_TIER_ALTERNATIVE",
                    f"no uncapped same-tier alternative for {player!r} at tier {tier!r}",
                    requested_player=str(player),
                )
            return reject(
                resolved["code"],
                f"unknown ladder rung for {player!r} at tier {tier!r}",
                requested_player=str(player),
            )
        if resolved["action"] == "SWITCH_PLAYER":
            swapped_any = True
            placed_players.append(str(resolved["player"]))
        else:
            placed_players.append(str(player))

    reason_code = "PASS_SAME_TIER_PLAYER_SWAP" if swapped_any else "PASS_OK"
    return PaperDecision(
        **base(),
        paper_decision=PAPER_PASS,
        reason_code=reason_code,
        requested_player=";".join(requested_players),
        placed_player=";".join(placed_players),
        detail="paper only; no order submitted",
    )


# ---------------------------------------------------------------------------
# Synthetic candidate generation (dates on or before 2026-12-26)
# ---------------------------------------------------------------------------

SPORT_DATES = {
    "NBA": "2026-12-01",
    "NFL": "2026-12-05",
    "NHL": "2026-12-10",
    "NCAAB": "2026-12-14",
    "NCAAF": "2026-12-19",
    "MLB": "2026-12-26",
}


def synthetic_leg(sport: str, index: int = 0, **overrides: Any) -> dict[str, Any]:
    leg: dict[str, Any] = {
        "player": f"{sport} Synthetic Player {index + 1:02d}",
        "side": "NO" if index % 3 == 0 else PROTECTED_YES_SIDE,
        "stake": 10.0 + index,
        "fill": 0.60 if index == 0 else 0.72,
        "fair": 0.60 if index == 0 else 0.72,
    }
    leg.update(overrides)
    return leg


def synthetic_candidate(
    sport: str, product: str = "KALSHI_COMBO", leg_count: int = 2
) -> dict[str, Any]:
    return {
        "sport": sport,
        "product": product,
        "synthetic_date": SPORT_DATES[sport],
        "legs": [synthetic_leg(sport, index) for index in range(leg_count)],
    }


def _ladder_with_alternative(sport: str) -> tuple[list[dict[str, Any]], str, str]:
    current = f"{sport} Synth Capped"
    alternative = f"{sport} Synth Alternative"
    ladder = [
        {
            "tier": "L2",
            "player": current,
            "is_safer_ceiling": True,
            "exposure_used": 500,
            "exposure_cap": 500,
        },
        {
            "tier": "L2",
            "player": current,
            "is_safer_ceiling": False,  # uncapped tighter-rung trap
            "exposure_used": 0,
            "exposure_cap": 500,
        },
        {
            "tier": "L2",
            "player": alternative,
            "is_safer_ceiling": True,
            "exposure_used": 120,
            "exposure_cap": 500,
        },
    ]
    return ladder, current, alternative


def _ladder_without_alternative(sport: str) -> tuple[list[dict[str, Any]], str]:
    current = f"{sport} Synth Capped"
    ladder = [
        {
            "tier": "L2",
            "player": current,
            "is_safer_ceiling": True,
            "exposure_used": 400,
            "exposure_cap": 400,
        },
        {
            "tier": "L2",
            "player": current,
            "is_safer_ceiling": False,  # uncapped tighter rung trap
            "exposure_used": 0,
            "exposure_cap": 400,
        },
        {
            "tier": "L2",
            "player": f"{sport} Synth Also Capped",
            "is_safer_ceiling": True,
            "exposure_used": 400,
            "exposure_cap": 400,
        },
        {
            "tier": "L1",  # tighter tier trap
            "player": f"{sport} Synth Tighter Tier",
            "is_safer_ceiling": True,
            "exposure_used": 0,
            "exposure_cap": 400,
        },
    ]
    return ladder, current


STAKE_REJECTS = {
    "NBA": ("NaN stake", float("nan"), "REJECT_NAN_STAKE"),
    "NFL": ("+inf stake", float("inf"), "REJECT_INF_STAKE"),
    "NHL": ("zero stake", 0, "REJECT_NONPOSITIVE_STAKE"),
    "NCAAB": ("negative stake", -5.0, "REJECT_NONPOSITIVE_STAKE"),
    "NCAAF": ("bool True stake", True, "REJECT_BOOL_STAKE"),
    "MLB": ("numeric string stake '25'", "25", "REJECT_NON_NUMERIC_STAKE"),
}

SIDE_REJECTS = {
    "NBA": ("lowercase 'yes *prot'", "yes *prot"),
    "NFL": ("missing side", None),
    "NHL": ("mixed 'Yes *PROT'", "Yes *PROT"),
    "NCAAB": ("trailing whitespace 'YES *PROT '", "YES *PROT "),
    "NCAAF": ("whitespace 'YES '", "YES "),
    "MLB": ("lowercase suffix 'YES *prot'", "YES *prot"),
}

FILL_FAIR_REJECTS = {
    "NBA": ("missing fill", {"fill": None}, "REJECT_MISSING_FILL_FAIR"),
    "NFL": ("missing fair", {"fair": None}, "REJECT_MISSING_FILL_FAIR"),
    "NHL": ("fill .599", {"fill": 0.599}, "REJECT_FILL_FAIR_BELOW_FLOOR"),
    "NCAAB": ("fair .599", {"fair": 0.599}, "REJECT_FILL_FAIR_BELOW_FLOOR"),
    "NCAAF": ("fill .0", {"fill": 0.0}, "REJECT_FILL_FAIR_BELOW_FLOOR"),
    "MLB": ("fair .50", {"fair": 0.50}, "REJECT_FILL_FAIR_BELOW_FLOOR"),
}

DABBLE_BAD_COUNTS = {
    "NBA": 15,
    "NFL": 15,
    "NHL": 15,
    "NCAAB": 17,
    "NCAAF": 17,
    "MLB": 17,
}


def build_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    def add(
        case_id: str,
        description: str,
        candidate: dict[str, Any],
        expected_decision: str,
        expected_reason: str,
        expected_placed_player: str = "",
    ) -> None:
        cases.append(
            {
                "case_id": case_id,
                "description": description,
                "candidate": candidate,
                "expected_decision": expected_decision,
                "expected_reason": expected_reason,
                "expected_placed_player": expected_placed_player,
            }
        )

    for sport in CORE_SIX:
        # Valid Kalshi combo.
        add(
            f"valid_kalshi_{sport}",
            f"Synthetic valid 2-leg Kalshi combo for {sport}",
            synthetic_candidate(sport, "KALSHI_COMBO", 2),
            PAPER_PASS,
            "PASS_OK",
        )

        # Valid 16-leg Dabble slip.
        add(
            f"valid_dabble_{sport}",
            f"Synthetic valid 16-leg Dabble slip for {sport}",
            synthetic_candidate(sport, "DABBLE_SLIP", 16),
            PAPER_PASS,
            "PASS_OK",
        )

        # Invalid stake, one distinct stake trap per sport.
        stake_desc, stake_value, stake_code = STAKE_REJECTS[sport]
        stake_candidate = synthetic_candidate(sport, "KALSHI_COMBO", 2)
        stake_candidate["legs"][1]["stake"] = stake_value
        add(
            f"reject_stake_{sport}",
            f"Synthetic {stake_desc} rejected before later checks in {sport}",
            stake_candidate,
            PAPER_REJECT,
            stake_code,
        )

        # Invalid side, covering lowercase/missing/mixed/whitespace/suffix.
        side_desc, side_value = SIDE_REJECTS[sport]
        side_candidate = synthetic_candidate(sport, "KALSHI_COMBO", 2)
        side_candidate["legs"][1]["side"] = side_value
        add(
            f"reject_side_{sport}",
            f"Synthetic {side_desc} rejected as invalid side in {sport}",
            side_candidate,
            PAPER_REJECT,
            "REJECT_INVALID_SIDE",
        )

        # Invalid fill/fair.
        ff_desc, ff_overrides, ff_code = FILL_FAIR_REJECTS[sport]
        ff_candidate = synthetic_candidate(sport, "KALSHI_COMBO", 2)
        ff_candidate["legs"][1].update(ff_overrides)
        add(
            f"reject_fill_fair_{sport}",
            f"Synthetic {ff_desc} rejected in {sport}",
            ff_candidate,
            PAPER_REJECT,
            ff_code,
        )

        # Wrong Dabble leg count (15 or 17).
        bad_count = DABBLE_BAD_COUNTS[sport]
        add(
            f"reject_dabble_legs_{sport}",
            f"Synthetic Dabble slip with {bad_count} legs rejected in {sport}",
            synthetic_candidate(sport, "DABBLE_SLIP", bad_count),
            PAPER_REJECT,
            "REJECT_DABBLE_LEG_COUNT",
        )

        # Capped safer ceiling player replaced by same-tier different player.
        swap_candidate = synthetic_candidate(sport, "KALSHI_COMBO", 1)
        swap_ladder, current_player, alternative_player = _ladder_with_alternative(sport)
        swap_candidate["legs"][0]["player"] = current_player
        swap_candidate["legs"][0]["tier"] = "L2"
        swap_candidate["ladder"] = swap_ladder
        add(
            f"capped_swap_{sport}",
            f"Auto-capped {sport} player swaps to same-tier different player, never tighter rung",
            swap_candidate,
            PAPER_PASS,
            "PASS_SAME_TIER_PLAYER_SWAP",
            expected_placed_player=alternative_player,
        )

        # Capped safer ceiling with no same-tier alternative: reject, never tighter.
        no_alt_candidate = synthetic_candidate(sport, "KALSHI_COMBO", 1)
        no_alt_ladder, no_alt_current = _ladder_without_alternative(sport)
        no_alt_candidate["legs"][0]["player"] = no_alt_current
        no_alt_candidate["legs"][0]["tier"] = "L2"
        no_alt_candidate["ladder"] = no_alt_ladder
        add(
            f"capped_no_alt_{sport}",
            f"Auto-capped {sport} player with no uncapped same-tier alternative rejects rather than tighter rung",
            no_alt_candidate,
            PAPER_REJECT,
            "REJECT_NO_SAME_TIER_ALTERNATIVE",
        )

        # Kalshi route over 16 legs inside Dabble-16 context.
        over16_candidate = synthetic_candidate(sport, "KALSHI_COMBO", 17)
        over16_candidate["dabble_slip_legs"] = 16
        add(
            f"kalshi_over16_{sport}",
            f"Synthetic 17-leg Kalshi route rejected in Dabble-16 context in {sport}",
            over16_candidate,
            PAPER_REJECT,
            "REJECT_KALSHI_ROUTE_OVER_16_IN_DABBLE16",
        )

    return cases


def run_suite() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for spec in build_cases():
        candidate = copy.deepcopy(spec["candidate"])
        decision = simulate_placement(spec["case_id"], candidate)
        matched = (
            decision.paper_decision == spec["expected_decision"]
            and decision.reason_code == spec["expected_reason"]
            and (not spec["expected_placed_player"]
                 or decision.placed_player == spec["expected_placed_player"])
            and decision.live_placement is False
        )
        legs = candidate.get("legs", [])
        rows.append(
            {
                "case_id": spec["case_id"],
                "sport": decision.sport,
                "product": decision.product,
                "synthetic_date": decision.synthetic_date,
                "leg_count": len(legs) if isinstance(legs, list) else 0,
                "requested_player": decision.requested_player,
                "placed_player": decision.placed_player,
                "expected_decision": spec["expected_decision"],
                "expected_reason": spec["expected_reason"],
                "paper_decision": decision.paper_decision,
                "reason_code": decision.reason_code,
                "live_placement": decision.live_placement,
                "synthetic": decision.synthetic,
                "matched": matched,
                "description": spec["description"],
            }
        )
    return rows


CSV_FIELDS = [
    "case_id",
    "sport",
    "product",
    "synthetic_date",
    "leg_count",
    "requested_player",
    "placed_player",
    "expected_decision",
    "expected_reason",
    "paper_decision",
    "reason_code",
    "live_placement",
    "synthetic",
    "matched",
    "description",
]


def write_cases_csv(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_sport: dict[str, dict[str, int]] = {}
    for sport in CORE_SIX:
        sport_rows = [row for row in rows if row["sport"] == sport]
        by_sport[sport] = {
            "pass": sum(1 for row in sport_rows if row["paper_decision"] == PAPER_PASS),
            "reject": sum(
                1 for row in sport_rows if row["paper_decision"] == PAPER_REJECT
            ),
            "total": len(sport_rows),
        }
    return {
        "label": "SYNTHETIC PAPER-ONLY",
        "by_sport": by_sport,
        "totals": {
            "pass": sum(item["pass"] for item in by_sport.values()),
            "reject": sum(item["reject"] for item in by_sport.values()),
            "total": len(rows),
        },
        "all_matched": all(row["matched"] for row in rows),
        "all_paper_only": all(
            row["live_placement"] is False
            and row["paper_decision"] in (PAPER_PASS, PAPER_REJECT)
            for row in rows
        ),
    }


def main() -> None:
    rows = run_suite()
    output_path = Path(__file__).resolve().with_name("cases.csv")
    write_cases_csv(output_path, rows)
    summary = summarize(rows)
    print("SYNTHETIC PAPER-ONLY placement-path results")
    print("sport  pass  reject  total")
    for sport in CORE_SIX:
        item = summary["by_sport"][sport]
        print(f"{sport:<6} {item['pass']:>4}  {item['reject']:>6}  {item['total']:>5}")
    totals = summary["totals"]
    print(
        f"TOTAL  {totals['pass']:>4}  {totals['reject']:>6}  {totals['total']:>5}"
    )
    print(f"all_matched={summary['all_matched']} all_paper_only={summary['all_paper_only']}")
    print(f"wrote {output_path}")


if __name__ == "__main__":
    main()
