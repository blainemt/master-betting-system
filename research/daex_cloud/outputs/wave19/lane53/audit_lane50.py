#!/usr/bin/env python3
"""Independent synthetic audit of the Lane 50 paper-only placement path.

SYNTHETIC RESEARCH ONLY. Never submits an order, never calls a network, and
never touches a live database. Decisions are PAPER_PASS or PAPER_REJECT only.
"""

from __future__ import annotations

import copy
import csv
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Iterable

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
SUPPORTED_PRODUCTS = ("KALSHI_COMBO", "DABBLE_SLIP")
DABBLE_LEG_TARGET = 16
FLOOR = 0.60
PROTECTED_SIDE = "YES *PROT"
NO_SIDE = "NO"
DATE_CAP = date(2026, 12, 26)
HOLDOUT_FIRST = date(2026, 12, 28)
HOLDOUT_LAST = date(2027, 2, 25)

PASS = "PAPER_PASS"
REJECT = "PAPER_REJECT"


@dataclass(frozen=True)
class AuditDecision:
    case_id: str
    sport: str
    product: str
    synthetic_date: str
    paper_decision: str
    reason_code: str
    requested_player: str = ""
    placed_player: str = ""
    detail: str = ""
    synthetic: bool = True

    @property
    def live_placement(self) -> bool:
        return False


def stake_guard(value: Any) -> tuple[bool, str, str]:
    if isinstance(value, bool):
        return False, "REJECT_BOOL_STAKE", "boolean stake rejected"
    if not isinstance(value, (int, float)):
        return False, "REJECT_NON_NUMERIC_STAKE", "stake must be a numeric dollar amount"
    if isinstance(value, float):
        if math.isnan(value):
            return False, "REJECT_NAN_STAKE", "NaN stake rejected"
        if math.isinf(value):
            return False, "REJECT_INF_STAKE", "infinite stake rejected"
    if value <= 0:
        return False, "REJECT_NONPOSITIVE_STAKE", "stake must be positive dollars"
    return True, "STAKE_OK", ""


def side_guard(side: Any) -> tuple[bool, str, str]:
    if not isinstance(side, str):
        return False, "REJECT_INVALID_SIDE", "missing or non-text side"
    if side == PROTECTED_SIDE:
        return True, "PROTECTED_YES_OK", ""
    if side == NO_SIDE:
        return True, "NO_SIDE_OK", ""
    return False, "REJECT_INVALID_SIDE", f"invalid side {side!r}"


def fill_fair_guard(fill: Any, fair: Any) -> tuple[bool, str, str]:
    for label, value in (("fill", fill), ("fair", fair)):
        if value is None:
            return False, "REJECT_MISSING_FILL_FAIR", f"{label} is missing"
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False, "REJECT_NON_NUMERIC_FILL_FAIR", f"{label} is not numeric"
        if isinstance(value, float) and math.isnan(value):
            return False, "REJECT_NONFINITE_FILL_FAIR", f"{label} is NaN"
        if isinstance(value, float) and math.isinf(value):
            return False, "REJECT_NONFINITE_FILL_FAIR", f"{label} is infinite"
        if value > 1:
            return False, "REJECT_FILL_FAIR_ABOVE_ONE", f"{label}>{value!r} above 1"
        if value < FLOOR:
            return (
                False,
                "REJECT_FILL_FAIR_BELOW_FLOOR",
                f"{label}={value!r} below {FLOOR}",
            )
    return True, "FILL_FAIR_OK", ""


def sport_guard(sport: Any) -> tuple[bool, str, str]:
    if sport not in CORE_SPORTS:
        return False, "REJECT_UNSUPPORTED_SPORT", f"{sport!r} not in core six"
    return True, "SPORT_OK", ""


def date_guard(value: Any) -> tuple[bool, str, str]:
    if not isinstance(value, str):
        return False, "REJECT_INVALID_DATE", "date must be YYYY-MM-DD string"
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return False, "REJECT_INVALID_DATE", f"unparseable date {value!r}"
    if HOLDOUT_FIRST <= parsed <= HOLDOUT_LAST:
        return False, "REJECT_HOLDOUT_DATE", f"{value} in holdout window"
    if parsed > DATE_CAP:
        return False, "REJECT_DATE_AFTER_CAP", f"{value} after {DATE_CAP.isoformat()}"
    return True, "DATE_OK", ""


def resolve_cap_swap(
    ladder: list[dict[str, Any]], player: str, tier: Any
) -> dict[str, Any]:
    """Capped safer-ceiling player -> different player same tier, never tighter."""
    safer_entries = [
        row
        for row in ladder
        if row.get("tier") == tier and row.get("rung") == "safer_ceiling"
    ]
    current = next((row for row in safer_entries if row.get("player") == player), None)
    if current is None:
        return {"status": "UNKNOWN_RUNG"}

    def capped(row: dict[str, Any]) -> bool:
        return row["exposure"] >= row["cap"]

    if not capped(current):
        return {"status": "KEEP", "player": player}
    replacement = next(
        (
            row
            for row in safer_entries
            if row.get("player") != player and not capped(row)
        ),
        None,
    )
    if replacement is None:
        return {"status": "NO_SAME_TIER_ALT"}
    return {"status": "SWAP", "player": replacement["player"]}


def audit_ticket(case_id: str, ticket: Any) -> AuditDecision:
    """Run one synthetic ticket through the independent paper-only guard path."""
    if not isinstance(ticket, dict):
        return AuditDecision(
            case_id=case_id,
            sport="",
            product="",
            synthetic_date="",
            paper_decision=REJECT,
            reason_code="REJECT_INVALID_CANDIDATE",
            detail="ticket must be a mapping",
        )

    meta = {
        "case_id": case_id,
        "sport": str(ticket.get("sport", "")),
        "product": str(ticket.get("product", "")),
        "synthetic_date": str(ticket.get("synthetic_date", "")),
    }

    def reject(
        reason: str,
        detail: str = "",
        requested_player: str = "",
        placed_player: str = "",
    ) -> AuditDecision:
        return AuditDecision(
            **meta,
            paper_decision=REJECT,
            reason_code=reason,
            requested_player=requested_player,
            placed_player=placed_player,
            detail=detail,
        )

    legs = ticket.get("legs")
    if not isinstance(legs, list) or not legs:
        return reject("REJECT_INVALID_CANDIDATE", "legs must be non-empty list")

    # Phase 1: stakes across every leg, before all later checks.
    for index, leg in enumerate(legs):
        if not isinstance(leg, dict):
            return reject("REJECT_INVALID_CANDIDATE", f"leg {index} not a mapping")
        ok, code, detail = stake_guard(leg.get("stake"))
        if not ok:
            return reject(code, f"leg {index}: {detail}")

    # Metadata and product checks happen only after stakes.
    ok, code, detail = sport_guard(ticket.get("sport"))
    if not ok:
        return reject(code, detail)
    ok, code, detail = date_guard(ticket.get("synthetic_date"))
    if not ok:
        return reject(code, detail)

    product = ticket.get("product")
    if product not in SUPPORTED_PRODUCTS:
        return reject("REJECT_UNKNOWN_PRODUCT", f"unknown product {product!r}")
    if product == "DABBLE_SLIP" and len(legs) != DABBLE_LEG_TARGET:
        return reject(
            "REJECT_DABBLE_LEG_COUNT",
            f"Dabble slip has {len(legs)} legs; needs exactly {DABBLE_LEG_TARGET}",
        )
    if product == "KALSHI_COMBO":
        if ticket.get("dabble_context_legs") == DABBLE_LEG_TARGET and len(legs) > DABBLE_LEG_TARGET:
            return reject(
                "REJECT_KALSHI_ROUTE_OVER_16_IN_DABBLE16",
                f"Kalshi route has {len(legs)} legs in Dabble-16 context",
            )

    # Phase 2: exact side rules.
    for index, leg in enumerate(legs):
        ok, code, detail = side_guard(leg.get("side"))
        if not ok:
            return reject(code, f"leg {index}: {detail}")

    # Phase 3: fill/fair presence and floor.
    for index, leg in enumerate(legs):
        ok, code, detail = fill_fair_guard(leg.get("fill"), leg.get("fair"))
        if not ok:
            return reject(code, f"leg {index}: {detail}")

    # Phase 4: capped ceiling player replacement on same ladder tier.
    ladder = ticket.get("ladder", [])
    if ladder is None:
        ladder = []
    if not isinstance(ladder, list):
        return reject("REJECT_INVALID_CANDIDATE", "ladder must be a list")

    requested_names: list[str] = []
    placed_names: list[str] = []
    swapped = False
    for leg in legs:
        player = leg.get("player")
        tier = leg.get("tier")
        if player is None or tier is None or not ladder:
            continue
        requested_names.append(str(player))
        outcome = resolve_cap_swap(ladder, str(player), tier)
        if outcome["status"] == "NO_SAME_TIER_ALT":
            return reject(
                "REJECT_NO_SAME_TIER_ALT",
                f"no uncapped same-tier alternative for {player!r}",
                requested_player=str(player),
            )
        if outcome["status"] == "UNKNOWN_RUNG":
            return reject(
                "REJECT_UNKNOWN_LADDER_RUNG",
                f"no safer ceiling entry for {player!r} at tier {tier!r}",
                requested_player=str(player),
            )
        if outcome["status"] == "SWAP":
            swapped = True
            placed_names.append(str(outcome["player"]))
        else:
            placed_names.append(str(player))

    reason = "PASS_SAME_TIER_SWAP" if swapped else "PASS_OK"
    return AuditDecision(
        **meta,
        paper_decision=PASS,
        reason_code=reason,
        requested_player=";".join(requested_names),
        placed_player=";".join(placed_names),
        detail="synthetic paper-only decision",
    )


# ---------------------------------------------------------------------------
# Fresh synthetic audit grid (new dates, names, stakes; dates <= 2026-12-26)
# ---------------------------------------------------------------------------

AUDIT_DATES = {
    "NBA": "2026-11-02",
    "NFL": "2026-11-11",
    "NHL": "2026-11-23",
    "NCAAB": "2026-12-03",
    "NCAAF": "2026-12-12",
    "MLB": "2026-12-24",
}


def make_leg(sport: str, index: int = 0, **overrides: Any) -> dict[str, Any]:
    leg: dict[str, Any] = {
        "player": f"Audit {sport} Player {index + 1:02d}",
        "side": "NO" if index % 4 == 0 else PROTECTED_SIDE,
        "stake": 12.5 + 1.5 * index,
        "fill": 0.60 if index == 0 else 0.70,
        "fair": 0.60 if index == 0 else 0.70,
    }
    leg.update(overrides)
    return leg


def make_ticket(
    sport: str, product: str = "KALSHI_COMBO", leg_count: int = 2
) -> dict[str, Any]:
    return {
        "sport": sport,
        "product": product,
        "synthetic_date": AUDIT_DATES[sport],
        "legs": [make_leg(sport, index) for index in range(leg_count)],
    }


def ladder_with_same_tier_alt(
    sport: str,
) -> tuple[list[dict[str, Any]], str, str]:
    requested = f"Audit {sport} Capped"
    alternative = f"Audit {sport} Alt"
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
            "exposure": 40,
            "cap": 300,
        },
    ]
    return ladder, requested, alternative


def ladder_no_same_tier_alt(sport: str) -> tuple[list[dict[str, Any]], str]:
    requested = f"Audit {sport} Capped"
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
            "player": f"Audit {sport} Other Capped",
            "rung": "safer_ceiling",
            "exposure": 300,
            "cap": 300,
        },
        {
            "tier": "T1",
            "player": f"Audit {sport} Tighter Tier",
            "rung": "safer_ceiling",
            "exposure": 0,
            "cap": 300,
        },
    ]
    return ladder, requested


STAKE_TRAPS = {
    "NBA": ("NaN stake", float("nan"), "REJECT_NAN_STAKE"),
    "NFL": ("negative infinity stake", float("-inf"), "REJECT_INF_STAKE"),
    "NHL": ("zero stake", 0, "REJECT_NONPOSITIVE_STAKE"),
    "NCAAB": ("negative stake", -12.5, "REJECT_NONPOSITIVE_STAKE"),
    "NCAAF": ("bool False stake", False, "REJECT_BOOL_STAKE"),
    "MLB": ("numeric string stake", "12.50", "REJECT_NON_NUMERIC_STAKE"),
}

SIDE_TRAPS = {
    "NBA": ("lowercase side", "yes *prot"),
    "NFL": ("missing side", None),
    "NHL": ("mixed-case side", "Yes *PROT"),
    "NCAAB": ("trailing-space side", "YES *PROT "),
    "NCAAF": ("bare whitespace-padded YES", "YES "),
    "MLB": ("lowercase *prot suffix", "YES *prot"),
}

FILL_FAIR_TRAPS = {
    "NBA": ("missing fill", {"fill": None}, "REJECT_MISSING_FILL_FAIR"),
    "NFL": ("missing fair", {"fair": None}, "REJECT_MISSING_FILL_FAIR"),
    "NHL": ("fill 0.599", {"fill": 0.599}, "REJECT_FILL_FAIR_BELOW_FLOOR"),
    "NCAAB": ("fair 0.599", {"fair": 0.599}, "REJECT_FILL_FAIR_BELOW_FLOOR"),
    "NCAAF": ("fill 0.0", {"fill": 0.0}, "REJECT_FILL_FAIR_BELOW_FLOOR"),
    "MLB": ("fair 0.55", {"fair": 0.55}, "REJECT_FILL_FAIR_BELOW_FLOOR"),
}

BAD_DABBLE_COUNTS = {
    "NBA": 15,
    "NFL": 15,
    "NHL": 15,
    "NCAAB": 17,
    "NCAAF": 17,
    "MLB": 17,
}


def build_audit_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    def add(
        case_id: str,
        sport: str,
        description: str,
        ticket: dict[str, Any],
        expected_decision: str,
        expected_reason: str,
        expected_placed: str = "",
    ) -> None:
        cases.append(
            {
                "case_id": case_id,
                "sport": sport,
                "description": description,
                "ticket": ticket,
                "expected_decision": expected_decision,
                "expected_reason": expected_reason,
                "expected_placed": expected_placed,
            }
        )

    for sport in CORE_SPORTS:
        add(
            f"audit_valid_kalshi_{sport}",
            sport,
            f"Fresh valid synthetic 2-leg Kalshi combo for {sport}",
            make_ticket(sport, "KALSHI_COMBO", 2),
            PASS,
            "PASS_OK",
        )
        add(
            f"audit_valid_dabble_{sport}",
            sport,
            f"Fresh valid synthetic 16-leg Dabble slip for {sport}",
            make_ticket(sport, "DABBLE_SLIP", 16),
            PASS,
            "PASS_OK",
        )

        stake_desc, stake_val, stake_code = STAKE_TRAPS[sport]
        stake_ticket = make_ticket(sport, "KALSHI_COMBO", 2)
        stake_ticket["legs"][1]["stake"] = stake_val
        add(
            f"audit_reject_stake_{sport}",
            sport,
            f"Fresh {stake_desc} rejected before later checks for {sport}",
            stake_ticket,
            REJECT,
            stake_code,
        )

        side_desc, side_val = SIDE_TRAPS[sport]
        side_ticket = make_ticket(sport, "KALSHI_COMBO", 2)
        side_ticket["legs"][1]["side"] = side_val
        add(
            f"audit_reject_side_{sport}",
            sport,
            f"Fresh {side_desc} rejected as invalid side for {sport}",
            side_ticket,
            REJECT,
            "REJECT_INVALID_SIDE",
        )

        ff_desc, ff_changes, ff_code = FILL_FAIR_TRAPS[sport]
        ff_ticket = make_ticket(sport, "KALSHI_COMBO", 2)
        ff_ticket["legs"][1].update(ff_changes)
        add(
            f"audit_reject_fill_fair_{sport}",
            sport,
            f"Fresh {ff_desc} rejected for {sport}",
            ff_ticket,
            REJECT,
            ff_code,
        )

        bad_count = BAD_DABBLE_COUNTS[sport]
        add(
            f"audit_reject_dabble_legs_{sport}",
            sport,
            f"Fresh Dabble slip with {bad_count} legs rejected for {sport}",
            make_ticket(sport, "DABBLE_SLIP", bad_count),
            REJECT,
            "REJECT_DABBLE_LEG_COUNT",
        )

        swap_ticket = make_ticket(sport, "KALSHI_COMBO", 1)
        ladder, current, alternative = ladder_with_same_tier_alt(sport)
        swap_ticket["legs"][0]["player"] = current
        swap_ticket["legs"][0]["tier"] = "T2"
        swap_ticket["ladder"] = ladder
        add(
            f"audit_capped_swap_{sport}",
            sport,
            f"Fresh capped {sport} ceiling player swaps to same-tier different player, never tighter rung",
            swap_ticket,
            PASS,
            "PASS_SAME_TIER_SWAP",
            expected_placed=alternative,
        )

        no_alt_ticket = make_ticket(sport, "KALSHI_COMBO", 1)
        no_alt_ladder, no_alt_current = ladder_no_same_tier_alt(sport)
        no_alt_ticket["legs"][0]["player"] = no_alt_current
        no_alt_ticket["legs"][0]["tier"] = "T2"
        no_alt_ticket["ladder"] = no_alt_ladder
        add(
            f"audit_capped_no_alt_{sport}",
            sport,
            f"Fresh capped {sport} ceiling player with no same-tier alternative rejects, never tighter rung",
            no_alt_ticket,
            REJECT,
            "REJECT_NO_SAME_TIER_ALT",
        )

        over16_ticket = make_ticket(sport, "KALSHI_COMBO", 17)
        over16_ticket["dabble_context_legs"] = 16
        add(
            f"audit_kalshi_over16_{sport}",
            sport,
            f"Fresh 17-leg Kalshi route rejected in Dabble-16 context for {sport}",
            over16_ticket,
            REJECT,
            "REJECT_KALSHI_ROUTE_OVER_16_IN_DABBLE16",
        )

    return cases


def execute_audit() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for spec in build_audit_cases():
        decision = audit_ticket(spec["case_id"], copy.deepcopy(spec["ticket"]))
        matched = (
            decision.paper_decision == spec["expected_decision"]
            and decision.reason_code == spec["expected_reason"]
            and (
                not spec["expected_placed"]
                or decision.placed_player == spec["expected_placed"]
            )
            and decision.live_placement is False
        )
        rows.append(
            {
                "case_id": spec["case_id"],
                "sport": decision.sport,
                "product": decision.product,
                "synthetic_date": decision.synthetic_date,
                "leg_count": len(spec["ticket"].get("legs", [])),
                "requested_player": decision.requested_player,
                "placed_player": decision.placed_player,
                "expected_decision": spec["expected_decision"],
                "paper_decision": decision.paper_decision,
                "reason_code": decision.reason_code,
                "expected_reason": spec["expected_reason"],
                "live_placement": decision.live_placement,
                "synthetic": decision.synthetic,
                "matched": matched,
                "description": spec["description"],
            }
        )
    return rows


AUDIT_CSV_COLUMNS = [
    "case_id",
    "sport",
    "product",
    "synthetic_date",
    "leg_count",
    "requested_player",
    "placed_player",
    "expected_decision",
    "paper_decision",
    "reason_code",
    "expected_reason",
    "live_placement",
    "synthetic",
    "matched",
    "description",
]


def write_audit_csv(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=AUDIT_CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def audit_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_sport: dict[str, dict[str, int]] = {}
    for sport in CORE_SPORTS:
        selected = [row for row in rows if row["sport"] == sport]
        by_sport[sport] = {
            "pass": sum(1 for row in selected if row["paper_decision"] == PASS),
            "reject": sum(1 for row in selected if row["paper_decision"] == REJECT),
            "total": len(selected),
        }
    return {
        "label": "SYNTHETIC PAPER-ONLY AUDIT",
        "by_sport": by_sport,
        "totals": {
            "pass": sum(item["pass"] for item in by_sport.values()),
            "reject": sum(item["reject"] for item in by_sport.values()),
            "total": len(rows),
        },
        "all_matched": all(row["matched"] for row in rows),
        "all_paper_only": all(
            row["live_placement"] is False
            and row["paper_decision"] in (PASS, REJECT)
            for row in rows
        ),
    }


def main() -> None:
    rows = execute_audit()
    out_path = Path(__file__).resolve().with_name("audit_cases.csv")
    write_audit_csv(out_path, rows)
    summary = audit_summary(rows)
    print("SYNTHETIC PAPER-ONLY audit of Lane 50")
    print("sport  pass  reject  total")
    for sport in CORE_SPORTS:
        item = summary["by_sport"][sport]
        print(f"{sport:<6} {item['pass']:>4}  {item['reject']:>6}  {item['total']:>5}")
    totals = summary["totals"]
    print(f"TOTAL  {totals['pass']:>4}  {totals['reject']:>6}  {totals['total']:>5}")
    print(f"all_matched={summary['all_matched']} all_paper_only={summary['all_paper_only']}")
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
