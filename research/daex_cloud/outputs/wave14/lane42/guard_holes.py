#!/usr/bin/env python3
"""Lane 42 — Guard holes: NaN stake and YES-side *PROT casing (research only).

Independently reproduces the Lane 37 guard findings against the Lane 33 router
(read-only from source in memory; no writes to outputs/lane33/), checks whether
Lane 34 / Lane 38 eligibility gates already reject the same cases, and demonstrates
a research-only guarded wrapper that closes the holes without modifying live code.

Synthetic only. Never places bets. No databases, network, secrets, git operations,
or real out-of-sample edge claims. All dates in synthetic fixtures are <= 2026-12-26.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from datetime import date
from pathlib import Path
from types import ModuleType
from typing import Any, Mapping, Sequence

sys.dont_write_bytecode = True

SCHEMA_VERSION = "lane42.guard_results.v1"
RULESET_VERSION = "lane42-guard-hole-audit-v1"

CORE_6_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
SYNTHETIC_DATE_LIMIT = "2026-12-26"
SYNTHETIC_LAST_DATE = date(2026, 12, 26)
HOLDOUT_START = "2026-12-28"
HOLDOUT_END = "2027-02-25"
PROT_SUFFIX = "*PROT"

RESEARCH_ONLY_NOTE = (
    "Research-only checker and wrapper. No files under lane33/lane34/lane37/lane38 "
    "and no live placement code were modified."
)


class GuardError(ValueError):
    """Raised by the research-only guarded wrapper for unsafe inputs."""


# ---------------------------------------------------------------------------
# Read-only loading and hashing
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_source_module(path: Path, module_name: str) -> ModuleType:
    """Load a Python source file directly via exec, avoiding import bytecode caches."""
    source = path.read_text(encoding="utf-8")
    module = ModuleType(module_name)
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


def lane_dirs(root: Path | None = None) -> dict[str, Path]:
    if root is None:
        root = Path(__file__).resolve().parent.parent
    return {
        "lane33": root / "lane33",
        "lane34": root / "lane34",
        "lane37": root / "lane37",
        "lane38": root / "lane38",
    }


def audit_file_fingerprints(root: Path | None = None) -> dict[str, dict[str, Any]]:
    dirs = lane_dirs(root)
    pinned: dict[str, dict[str, Any]] = {}
    for lane in ("lane33", "lane34", "lane37", "lane38"):
        directory = dirs[lane]
        if not directory.exists():
            continue
        for path in sorted(directory.iterdir()):
            if path.is_file():
                rel = f"outputs/{lane}/{path.name}"
                data = path.read_bytes()
                pinned[rel] = {
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "bytes": len(data),
                }
    return pinned


def load_subjects(root: Path | None = None) -> tuple[ModuleType, ModuleType, ModuleType]:
    dirs = lane_dirs(root)
    lane33 = load_source_module(
        dirs["lane33"] / "gb145_multiplier_audit.py", "lane33_subject_readonly"
    )
    lane34 = load_source_module(
        dirs["lane34"] / "combo_eligibility.py", "lane34_subject_readonly"
    )
    lane38 = load_source_module(
        dirs["lane38"] / "audit_lane34.py", "lane38_subject_readonly"
    )
    return lane33, lane34, lane38


# ---------------------------------------------------------------------------
# Reproduction probes against Lane 33
# ---------------------------------------------------------------------------
def _accepted_by_check_leg(lane33: ModuleType, leg: Mapping[str, Any]) -> bool:
    try:
        lane33.check_leg(dict(leg))
        return True
    except lane33.AuditError:
        return False


def _route_accepts_and_contains_top(
    lane33: ModuleType, leg_mutation: str
) -> dict[str, Any]:
    """Mutate pool[0] (highest-p safe leg) and see whether route accepts it."""
    pool = [copy.deepcopy(item) for item in lane33.make_pool("NFL")]
    modified = pool[0]
    modified_id = modified["player"]
    if leg_mutation == "lowercase_yes_without_prot":
        modified["side"] = "yes"
        modified["market"] = "SYN-no-marker"
    elif leg_mutation == "missing_side_without_prot":
        modified.pop("side", None)
        modified["market"] = "SYN-no-marker"
    elif leg_mutation == "uppercase_yes_without_prot":
        modified["side"] = "YES"
        modified["market"] = "SYN-no-marker"
    elif leg_mutation == "uppercase_yes_with_prot":
        modified["side"] = "YES"
        modified["market"] = "SYN-valid-YES*PROT"
    else:
        raise ValueError(f"unknown mutation: {leg_mutation}")
    try:
        routed = lane33.route(pool, ladder=100)
    except lane33.AuditError as exc:
        return {
            "route_accepts": False,
            "capped_leg_in_slip": False,
            "error": str(exc),
        }
    return {
        "route_accepts": routed is not None,
        "capped_leg_in_slip": bool(
            routed is not None
            and any(item["player"] == modified_id for item in routed["legs"])
        ),
        "error": None,
    }


def reproduce_lane33_probes(lane33: ModuleType) -> dict[str, Any]:
    # Reported Lane 37 probes.
    pool = lane33.make_pool("NFL")
    base = lane33.route(pool, ladder=100)
    top = base["legs"][0]["player"]
    ledger = {top: lane33.CAP_USD}
    normal_route = lane33.route(pool, ladder=100, ledger=ledger)
    nan_route = lane33.route(pool, ladder=100, ledger=ledger, stake=float("nan"))
    nan_no_ledger = lane33.route(pool, ladder=100, stake=float("nan"))

    nan_puts_capped = bool(
        nan_route is not None
        and any(item["player"] == top for item in nan_route["legs"])
    )
    normal_excludes_capped = bool(
        normal_route is not None
        and all(item["player"] != top for item in normal_route["legs"])
        and top in normal_route["skipped_capped"]
    )

    bare = dict(pool[0], market="SYN-no-marker")
    lowercase = dict(bare, side="yes")
    missing = {k: v for k, v in bare.items() if k != "side"}
    uppercase = dict(bare, side="YES")

    probes = {
        "nan_stake_puts_capped_player_on_slip": nan_puts_capped,
        "lowercase_yes_without_PROT_accepted": _accepted_by_check_leg(lane33, lowercase),
        "missing_side_without_PROT_accepted": _accepted_by_check_leg(lane33, missing),
        "uppercase_yes_without_PROT_accepted": _accepted_by_check_leg(lane33, uppercase),
    }

    # Additional guard-edge observations (still synthetic).
    side_variants: list[dict[str, Any]] = []

    def add_side_case(
        case_id: str, side_value: Any, include_side: bool, market: str
    ) -> None:
        leg = dict(pool[0], market=market)
        if include_side:
            leg["side"] = side_value
        else:
            leg.pop("side", None)
        side_variants.append(
            {
                "case_id": case_id,
                "side_present": include_side,
                "side": side_value,
                "market_has_PROT": str(market).endswith(PROT_SUFFIX),
                "check_leg_accepts": _accepted_by_check_leg(lane33, leg),
            }
        )

    add_side_case("uppercase_yes_with_prot", "YES", True, "SYN-valid-YES*PROT")
    add_side_case("uppercase_yes_without_prot", "YES", True, "SYN-no-marker")
    add_side_case("lowercase_yes_with_prot", "yes", True, "SYN-valid-YES*PROT")
    add_side_case("lowercase_yes_without_prot", "yes", True, "SYN-no-marker")
    add_side_case("mixed_case_yes_without_prot", "Yes", True, "SYN-no-marker")
    add_side_case("whitespace_yes_without_prot", "YES ", True, "SYN-no-marker")
    add_side_case("missing_side_with_prot", None, False, "SYN-valid-YES*PROT")
    add_side_case("missing_side_without_prot", None, False, "SYN-no-marker")
    add_side_case("none_side_without_prot", None, True, "SYN-no-marker")

    route_side_probes = {
        mutation: _route_accepts_and_contains_top(lane33, mutation)
        for mutation in (
            "lowercase_yes_without_prot",
            "missing_side_without_prot",
            "uppercase_yes_without_prot",
            "uppercase_yes_with_prot",
        )
    }

    # NaN stake bypass matrix across every feasible sport/ladder cell.
    cells: list[dict[str, Any]] = []
    for sport in lane33.SPORTS:
        sport_pool = lane33.make_pool(sport)
        for ladder in lane33.LADDERS:
            baseline = lane33.route(sport_pool, ladder=ladder)
            if baseline is None:
                continue
            capped_player = baseline["legs"][0]["player"]
            cap_ledger = {capped_player: lane33.CAP_USD}
            normal = lane33.route(sport_pool, ladder=ladder, ledger=cap_ledger)
            nan = lane33.route(
                sport_pool, ladder=ladder, ledger=cap_ledger, stake=float("nan")
            )
            normal_top_in = bool(
                normal is not None
                and any(item["player"] == capped_player for item in normal["legs"])
            )
            normal_top_skipped = bool(
                normal is not None and capped_player in normal["skipped_capped"]
            )
            nan_top_in = bool(
                nan is not None
                and any(item["player"] == capped_player for item in nan["legs"])
            )
            cells.append(
                {
                    "sport": sport,
                    "ladder": ladder,
                    "baseline_feasible": True,
                    "capped_top_player": capped_player,
                    "normal_cap_top_in_slip": normal_top_in,
                    "normal_cap_top_skipped": normal_top_skipped,
                    "normal_cap_leg_count": len(normal["legs"]) if normal else None,
                    "nan_stake_route_returned": nan is not None,
                    "nan_stake_top_in_slip": nan_top_in,
                    "nan_stake_skipped_capped": list(nan["skipped_capped"]) if nan else None,
                    "nan_stake_leg_count": len(nan["legs"]) if nan else None,
                    "nan_stake_gross_multiplier": (
                        round(
                            lane33.gross_multiplier([x["quote"] for x in nan["legs"]]),
                            4,
                        )
                        if nan
                        else None
                    ),
                }
            )

    nan_bypass_cells = sum(1 for cell in cells if cell["nan_stake_top_in_slip"])
    normal_skip_cells = sum(1 for cell in cells if cell["normal_cap_top_skipped"])
    return {
        "lane37_reported_guard_probes_reproduced": probes,
        "nan_stake_direct": {
            "route_accepts_nan_without_exception": nan_no_ledger is not None,
            "normal_cap_excludes_top_player": normal_excludes_capped,
            "normal_cap_skipped_contains_top": bool(
                normal_route is not None and top in normal_route["skipped_capped"]
            ),
            "nan_stake_route_returned": nan_route is not None,
            "nan_stake_capped_top_player": top,
            "nan_stake_top_in_slip": nan_puts_capped,
            "nan_stake_skipped_capped": list(nan_route["skipped_capped"])
            if nan_route
            else None,
        },
        "side_casing_check_leg_variants": side_variants,
        "side_casing_route_probes": route_side_probes,
        "nan_stake_matrix": {
            "feasible_cells_tested": len(cells),
            "normal_cap_skips_top_player_cells": normal_skip_cells,
            "nan_stake_puts_capped_top_player_on_slip_cells": nan_bypass_cells,
            "nan_stake_bypass_rate": round(nan_bypass_cells / len(cells), 6)
            if cells
            else 0.0,
            "cells": cells,
        },
    }


# ---------------------------------------------------------------------------
# Lane 34 / Lane 38 eligibility-gate comparison
# ---------------------------------------------------------------------------
def make_lane34_base_leg(
    leg_id: str = "G-BASE", event_id: str = "SYN-NBA-20261226-G1"
) -> dict[str, Any]:
    """Synthetic Lane 34 leg that is ELIGIBLE by default (date 2026-12-26)."""
    return {
        "leg_id": leg_id,
        "sport": "NBA",
        "event_id": event_id,
        "market_key": f"KXNBA-{leg_id}",
        "market_type": "player_prop",
        "market_family": "player_primary_stat",
        "subject_id": f"NBA-SUBJ-{leg_id}",
        "line": 25.5,
        "side": "YES",
        "product_code": f"KXNBA-{leg_id}-YES*PROT",
        "protected_picks_enabled": True,
        "stake": {"amount": 25.0, "currency": "USD"},
        "as_of_ts": "2026-12-26T17:00:00Z",
        "quote_ts": "2026-12-26T16:59:30Z",
        "event_start_ts": "2026-12-26T19:00:00Z",
        "bid_cents": 49,
        "ask_cents": 50,
        "top_depth_usd": 800.0,
        "volume_24h_usd": 9000.0,
        "open_interest_usd": 3000.0,
    }


def _lane_decision(result: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "eligible": bool(result.get("eligible")),
        "decision": result.get("decision"),
        "reason_codes": list(result.get("reason_codes", [])),
    }


def compare_lane34_lane38(
    lane34: ModuleType, lane38: ModuleType
) -> dict[str, Any]:
    cases: list[dict[str, Any]] = []

    def add_case(
        case_id: str,
        description: str,
        builder,
        reported_lane37_hole: bool = False,
    ) -> None:
        leg = builder()
        r34 = lane34.evaluate_leg(leg)
        r38 = lane38.independent_evaluate_leg(leg)
        d34 = _lane_decision(r34)
        d38 = _lane_decision(r38)
        cases.append(
            {
                "case_id": case_id,
                "description": description,
                "reported_lane37_hole": reported_lane37_hole,
                "lane34": d34,
                "lane38": d38,
                "lane34_rejects": not d34["eligible"],
                "lane38_rejects": not d38["eligible"],
                "both_reject": (not d34["eligible"]) and (not d38["eligible"]),
                "reason_sets_match": set(d34["reason_codes"]) == set(d38["reason_codes"]),
            }
        )

    add_case(
        "baseline_eligible",
        "Synthetic valid Lane 34 YES player prop with *PROT, USD stake, 2026-12-26.",
        lambda: make_lane34_base_leg("G-BASE", "SYN-NBA-20261226-G1"),
    )
    add_case(
        "nan_stake",
        "Lane 33 hole: stake amount NaN with currency USD.",
        lambda: {
            **make_lane34_base_leg("G-NAN", "SYN-NBA-20261226-G2"),
            "stake": {"amount": float("nan"), "currency": "USD"},
        },
        reported_lane37_hole=True,
    )
    add_case(
        "positive_inf_stake_extra",
        "Extended non-finite stake probe: +inf amount.",
        lambda: {
            **make_lane34_base_leg("G-INF", "SYN-NBA-20261226-G2B"),
            "stake": {"amount": float("inf"), "currency": "USD"},
        },
    )
    add_case(
        "lowercase_yes_without_prot",
        "Lane 33 hole: side='yes' player prop without *PROT.",
        lambda: {
            **make_lane34_base_leg("G-LOW", "SYN-NBA-20261226-G3"),
            "side": "yes",
            "product_code": "KXNBA-G-LOW-YES",
        },
        reported_lane37_hole=True,
    )
    add_case(
        "lowercase_yes_with_prot_extra",
        "Extended casing probe: side='yes' with *PROT (side still invalid).",
        lambda: {
            **make_lane34_base_leg("G-LOWP", "SYN-NBA-20261226-G3B"),
            "side": "yes",
            "product_code": "KXNBA-G-LOWP-YES*PROT",
        },
    )
    add_case(
        "missing_side_without_prot",
        "Lane 33 hole: side key missing and no *PROT.",
        lambda: {
            k: v
            for k, v in make_lane34_base_leg("G-MISS", "SYN-NBA-20261226-G4").items()
            if k != "side"
        },
        reported_lane37_hole=True,
    )
    add_case(
        "none_side_without_prot_extra",
        "Extended missing-side probe: side=None and no *PROT.",
        lambda: {
            **make_lane34_base_leg("G-NONE", "SYN-NBA-20261226-G4B"),
            "side": None,
            "product_code": "KXNBA-G-NONE-YES",
        },
    )
    add_case(
        "mixed_case_yes_without_prot_extra",
        "Extended casing probe: side='Yes' without *PROT.",
        lambda: {
            **make_lane34_base_leg("G-MIX", "SYN-NBA-20261226-G4C"),
            "side": "Yes",
            "product_code": "KXNBA-G-MIX-YES",
        },
    )
    add_case(
        "whitespace_yes_without_prot_extra",
        "Extended casing probe: side='YES ' without *PROT.",
        lambda: {
            **make_lane34_base_leg("G-WS", "SYN-NBA-20261226-G4D"),
            "side": "YES ",
            "product_code": "KXNBA-G-WS-YES",
        },
    )
    add_case(
        "uppercase_yes_without_prot",
        "Control: uppercase YES player prop without *PROT must use *PROT gate.",
        lambda: {
            **make_lane34_base_leg("G-UP", "SYN-NBA-20261226-G5"),
            "side": "YES",
            "product_code": "KXNBA-G-UP-YES",
        },
    )
    add_case(
        "no_side_prop_without_prot_control",
        "Control: NO-side player prop is allowed without *PROT by Lane 34/38 spec.",
        lambda: {
            **make_lane34_base_leg("G-NO", "SYN-NBA-20261226-G6"),
            "side": "NO",
            "product_code": "KXNBA-G-NO-NO",
        },
    )
    case_by_id = {case["case_id"]: case for case in cases}

    # NaN stake inside a two-leg combo (Lane 34 check_combo / Lane 38 independent).
    valid_leg = make_lane34_base_leg("C-VALID", "SYN-NBA-20261226-C1")
    nan_leg = {
        **make_lane34_base_leg("C-NAN", "SYN-NBA-20261226-C2"),
        "stake": {"amount": float("nan"), "currency": "USD"},
    }
    combo_legs = [valid_leg, nan_leg]
    combo34 = lane34.check_combo(combo_legs)
    combo38 = lane38.independent_check_combo(combo_legs, lane38.EXPECTED_PROFILES)
    combo_compare = {
        "combo_leg_ids": ["C-VALID", "C-NAN"],
        "lane34": {
            "eligible": bool(combo34.get("eligible")),
            "decision": combo34.get("decision"),
            "reason_codes": list(combo34.get("reason_codes", [])),
            "leg_decisions": [
                {
                    "leg_id": result["leg_id"],
                    "decision": result["decision"],
                    "reason_codes": list(result["reason_codes"]),
                }
                for result in combo34.get("leg_results", [])
            ],
        },
        "lane38": {
            "eligible": bool(combo38.get("eligible")),
            "decision": combo38.get("decision"),
            "reason_codes": list(combo38.get("reason_codes", [])),
        },
        "both_reject_combo": (not combo34.get("eligible"))
        and (not combo38.get("eligible")),
    }

    hole_case_ids = [
        "nan_stake",
        "lowercase_yes_without_prot",
        "missing_side_without_prot",
    ]
    variant_case_ids = [
        "positive_inf_stake_extra",
        "lowercase_yes_with_prot_extra",
        "none_side_without_prot_extra",
        "mixed_case_yes_without_prot_extra",
        "whitespace_yes_without_prot_extra",
    ]
    controls = [
        "baseline_eligible",
        "uppercase_yes_without_prot",
        "no_side_prop_without_prot_control",
    ]
    return {
        "cases": cases,
        "combo_nan_stake": combo_compare,
        "summary": {
            "reported_lane37_hole_cases": hole_case_ids,
            "reported_hole_cases_rejected_by_lane34": sum(
                1 for case in cases if case["case_id"] in hole_case_ids and case["lane34_rejects"]
            ),
            "reported_hole_cases_rejected_by_lane38": sum(
                1 for case in cases if case["case_id"] in hole_case_ids and case["lane38_rejects"]
            ),
            "reported_hole_cases_total": len(hole_case_ids),
            "all_reported_hole_cases_rejected_by_both": all(
                case_by_id[case_id]["both_reject"] for case_id in hole_case_ids
            ),
            "variant_hole_cases_rejected_by_both": sum(
                1 for case in cases if case["case_id"] in variant_case_ids and case["both_reject"]
            ),
            "variant_hole_cases_total": len(variant_case_ids),
            "control_cases": {
                control: {
                    "lane34_eligible": case_by_id[control]["lane34"]["eligible"],
                    "lane38_eligible": case_by_id[control]["lane38"]["eligible"],
                    "lane34_reasons": case_by_id[control]["lane34"]["reason_codes"],
                    "lane38_reasons": case_by_id[control]["lane38"]["reason_codes"],
                }
                for control in controls
            },
            "combo_with_nan_stake_rejected_by_both": combo_compare["both_reject_combo"],
        },
    }


# ---------------------------------------------------------------------------
# Research-only fix: strict guards + guarded wrapper (no edits to live code)
# ---------------------------------------------------------------------------
def strict_stake_amount(stake: Any) -> float:
    if (
        isinstance(stake, bool)
        or not isinstance(stake, (int, float))
        or not math.isfinite(float(stake))
        or float(stake) <= 0
    ):
        raise GuardError("stake must be a finite positive dollar amount")
    return float(stake)


def strict_cap(cap: Any) -> float:
    if (
        isinstance(cap, bool)
        or not isinstance(cap, (int, float))
        or not math.isfinite(float(cap))
        or float(cap) <= 0
    ):
        raise GuardError("exposure cap must be a finite positive dollar amount")
    return float(cap)


def strict_ledger(ledger: Any) -> dict[str, float]:
    if ledger is None:
        return {}
    if not isinstance(ledger, Mapping):
        raise GuardError("ledger must be a mapping of player to USD exposure")
    out: dict[str, float] = {}
    for player, value in ledger.items():
        if not isinstance(player, str) or not player:
            raise GuardError("ledger player keys must be non-empty strings")
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            or float(value) < 0
        ):
            raise GuardError("ledger exposure values must be finite non-negative numbers")
        out[player] = float(value)
    return out


def strict_validate_leg(leg: Mapping[str, Any], platform: str = "kalshi") -> None:
    if not isinstance(leg, Mapping):
        raise GuardError("leg must be a mapping")
    if leg.get("sport") not in CORE_6_SPORTS:
        raise GuardError("sport must be in Core 6")
    try:
        day = date.fromisoformat(leg.get("date"))
    except (TypeError, ValueError):
        raise GuardError("leg date must be ISO YYYY-MM-DD")
    if day > SYNTHETIC_LAST_DATE:
        raise GuardError("leg date must be on or before synthetic cutoff 2026-12-26")
    for key in ("p", "quote"):
        value = leg.get(key)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            or not (0.0 < float(value) < 1.0)
        ):
            raise GuardError(f"leg {key} must be finite in (0, 1)")
    side = leg.get("side")
    if side not in ("YES", "NO"):
        raise GuardError("side must be explicitly present as uppercase 'YES' or 'NO'")
    if platform == "kalshi" and side == "YES":
        market = leg.get("market")
        if not isinstance(market, str) or not market.endswith(PROT_SUFFIX):
            raise GuardError("YES player prop market must end with exact '*PROT'")


def guarded_route(
    subject_lane33: ModuleType,
    pool: Sequence[Mapping[str, Any]],
    *,
    ladder: int | None = None,
    n_legs: int | None = None,
    ledger: Mapping[str, Any] | None = None,
    stake: Any = 5.0,
    cap: Any = 25.0,
    platform: str = "kalshi",
    protected_picks: bool = True,
) -> dict[str, Any] | None:
    """Research-only fixed entry point: strict pre-validation then original route."""
    checked_stake = strict_stake_amount(stake)
    checked_cap = strict_cap(cap)
    checked_ledger = strict_ledger(ledger)
    if isinstance(pool, (str, bytes)) or not isinstance(pool, Sequence):
        raise GuardError("pool must be a sequence of leg mappings")
    for leg in pool:
        strict_validate_leg(leg, platform)
    return subject_lane33.route(
        pool,
        ladder=ladder,
        n_legs=n_legs,
        ledger=checked_ledger,
        stake=checked_stake,
        cap=checked_cap,
        platform=platform,
        protected_picks=protected_picks,
    )


def run_fix_validation(lane33: ModuleType) -> dict[str, Any]:
    base_pool = lane33.make_pool("NFL")
    base_route = lane33.route(base_pool, ladder=100)
    top = base_route["legs"][0]["player"]
    ledger = {top: lane33.CAP_USD}

    probes: list[dict[str, Any]] = []

    def expect_error(probe_id: str, func) -> None:
        try:
            func()
        except GuardError as exc:
            probes.append(
                {
                    "probe_id": probe_id,
                    "outcome": "rejected_with_GuardError",
                    "passed": True,
                    "error": str(exc),
                }
            )
            return
        except Exception as exc:  # pragma: no cover - defensive
            probes.append(
                {
                    "probe_id": probe_id,
                    "outcome": f"wrong_exception:{type(exc).__name__}",
                    "passed": False,
                    "error": str(exc),
                }
            )
            return
        probes.append(
            {
                "probe_id": probe_id,
                "outcome": "accepted",
                "passed": False,
                "error": None,
            }
        )

    expect_error(
        "nan_stake_with_capped_ledger",
        lambda: guarded_route(lane33, base_pool, ladder=100, ledger=ledger, stake=float("nan")),
    )
    expect_error(
        "positive_inf_stake",
        lambda: guarded_route(lane33, base_pool, ladder=100, ledger=ledger, stake=float("inf")),
    )
    expect_error(
        "negative_inf_stake",
        lambda: guarded_route(lane33, base_pool, ladder=100, ledger=ledger, stake=float("-inf")),
    )
    expect_error(
        "zero_stake",
        lambda: guarded_route(lane33, base_pool, ladder=100, ledger=ledger, stake=0.0),
    )
    expect_error(
        "negative_stake",
        lambda: guarded_route(lane33, base_pool, ladder=100, ledger=ledger, stake=-5.0),
    )
    expect_error(
        "bool_stake",
        lambda: guarded_route(lane33, base_pool, ladder=100, ledger=ledger, stake=True),
    )
    expect_error(
        "string_stake",
        lambda: guarded_route(lane33, base_pool, ladder=100, ledger=ledger, stake="5"),
    )
    expect_error(
        "nan_ledger_exposure",
        lambda: guarded_route(
            lane33, base_pool, ladder=100, ledger={top: float("nan")}, stake=5.0
        ),
    )
    expect_error(
        "negative_ledger_exposure",
        lambda: guarded_route(
            lane33, base_pool, ladder=100, ledger={top: -1.0}, stake=5.0
        ),
    )

    def mutated_pool(side_marker: str) -> list[dict[str, Any]]:
        pool = [copy.deepcopy(item) for item in lane33.make_pool("NFL")]
        if side_marker == "lowercase_yes_without_prot":
            pool[0]["side"] = "yes"
            pool[0]["market"] = "SYN-no-marker"
        elif side_marker == "missing_side_without_prot":
            pool[0].pop("side", None)
            pool[0]["market"] = "SYN-no-marker"
        elif side_marker == "uppercase_yes_without_prot":
            pool[0]["side"] = "YES"
            pool[0]["market"] = "SYN-no-marker"
        elif side_marker == "mixed_case_yes_without_prot":
            pool[0]["side"] = "Yes"
            pool[0]["market"] = "SYN-no-marker"
        return pool

    for marker in (
        "lowercase_yes_without_prot",
        "missing_side_without_prot",
        "uppercase_yes_without_prot",
        "mixed_case_yes_without_prot",
    ):
        expect_error(
            f"leg_{marker}",
            lambda marker=marker: guarded_route(
                lane33, mutated_pool(marker), ladder=100, ledger=ledger, stake=5.0
            ),
        )

    # Valid behavior parity with Lane 33 on all feasible sport/ladder baseline and
    # normal-cap routes.
    parity_cells = 0
    parity_matches = 0
    normal_cap_cells = 0
    normal_cap_matches = 0
    for sport in lane33.SPORTS:
        pool = lane33.make_pool(sport)
        for ladder in lane33.LADDERS:
            baseline = lane33.route(pool, ladder=ladder)
            if baseline is None:
                continue
            parity_cells += 1
            guarded = guarded_route(lane33, pool, ladder=ladder, stake=5.0, cap=25.0)
            if guarded == baseline:
                parity_matches += 1
            capped_player = baseline["legs"][0]["player"]
            cap_ledger = {capped_player: lane33.CAP_USD}
            normal = lane33.route(pool, ladder=ladder, ledger=cap_ledger)
            guarded_cap = guarded_route(
                lane33, pool, ladder=ladder, ledger=cap_ledger, stake=5.0, cap=25.0
            )
            normal_cap_cells += 1
            if guarded_cap == normal:
                normal_cap_matches += 1

    return {
        "note": RESEARCH_ONLY_NOTE,
        "functions": [
            "strict_stake_amount",
            "strict_cap",
            "strict_ledger",
            "strict_validate_leg",
            "guarded_route",
        ],
        "probes": probes,
        "all_fix_probes_passed": all(probe["passed"] for probe in probes),
        "valid_behavior_parity": {
            "feasible_cells_checked": parity_cells,
            "baseline_routes_matching_lane33": parity_matches,
            "normal_cap_routes_checked": normal_cap_cells,
            "normal_cap_routes_matching_lane33": normal_cap_matches,
            "all_baseline_and_cap_routes_match": parity_cells == parity_matches
            and parity_cells > 0
            and normal_cap_cells == normal_cap_matches
            and normal_cap_cells > 0,
        },
    }


# ---------------------------------------------------------------------------
# Result builder
# ---------------------------------------------------------------------------
def build_guard_results(root: Path | None = None) -> dict[str, Any]:
    dirs = lane_dirs(root)
    hashes_before = audit_file_fingerprints(root)
    lane33, lane34, lane38 = load_subjects(root)
    lane37_results = json.loads(
        (dirs["lane37"] / "audit_results.json").read_text(encoding="utf-8")
    )
    lane33_results = json.loads(
        (dirs["lane33"] / "results_summary.json").read_text(encoding="utf-8")
    )

    lane33_probes = reproduce_lane33_probes(lane33)
    reported = lane37_results.get("guard_probes", {})
    reproduced = lane33_probes["lane37_reported_guard_probes_reproduced"]
    matches_lane37 = all(reproduced.get(key) == value for key, value in reported.items())

    lane34_lane38 = compare_lane34_lane38(lane34, lane38)
    fix = run_fix_validation(lane33)
    hashes_after = audit_file_fingerprints(root)
    untouched = hashes_before == hashes_after

    matrix = lane33_probes["nan_stake_matrix"]
    summary = {
        "lane37_guard_probes_total": len(reported),
        "lane37_guard_probes_reproduced": sum(
            1 for key, value in reported.items() if reproduced.get(key) == value
        ),
        "lane37_guard_probes_match_lane37_results": matches_lane37,
        "lane37_nan_cap_bypass_reproduced": bool(
            reproduced.get("nan_stake_puts_capped_player_on_slip")
        ),
        "lane37_lowercase_yes_no_prot_reproduced": bool(
            reproduced.get("lowercase_yes_without_PROT_accepted")
        ),
        "lane37_missing_side_no_prot_reproduced": bool(
            reproduced.get("missing_side_without_PROT_accepted")
        ),
        "lane37_uppercase_yes_no_prot_rejected_reproduced": not bool(
            reproduced.get("uppercase_yes_without_PROT_accepted")
        ),
        "nan_stake_bypass_cells": matrix[
            "nan_stake_puts_capped_top_player_on_slip_cells"
        ],
        "feasible_cells_tested": matrix["feasible_cells_tested"],
        "nan_stake_bypass_rate": matrix["nan_stake_bypass_rate"],
        "lane34_reported_hole_cases_rejected": lane34_lane38["summary"][
            "reported_hole_cases_rejected_by_lane34"
        ],
        "lane38_reported_hole_cases_rejected": lane34_lane38["summary"][
            "reported_hole_cases_rejected_by_lane38"
        ],
        "reported_hole_cases_total": lane34_lane38["summary"][
            "reported_hole_cases_total"
        ],
        "all_reported_hole_cases_rejected_by_lane34_and_lane38": lane34_lane38[
            "summary"
        ]["all_reported_hole_cases_rejected_by_both"],
        "fix_probes_total": len(fix["probes"]),
        "fix_probes_passed": sum(1 for probe in fix["probes"] if probe["passed"]),
        "all_fix_probes_passed": fix["all_fix_probes_passed"],
        "fix_valid_behavior_parity": fix["valid_behavior_parity"],
        "source_files_unchanged_during_audit": untouched,
        "disputed_guard_findings": [],
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "ruleset_version": RULESET_VERSION,
        "synthetic_only": True,
        "research_only": True,
        "real_oos_edge_claimed": False,
        "holdout_start": HOLDOUT_START,
        "holdout_end": HOLDOUT_END,
        "synthetic_date_limit": SYNTHETIC_DATE_LIMIT,
        "audited_files_sha256": hashes_before,
        "lane37_guard_probes_from_file": reported,
        "lane33_reported_label": lane33_results.get("label"),
        "reproduction": lane33_probes,
        "lane34_lane38_comparison": lane34_lane38,
        "research_only_fix": fix,
        "summary": summary,
        "reproduced_vs_disputed": {
            "reproduced_lane37_guard_findings": [
                "stake=float('nan') passes Lane 33 stake check",
                "NaN stake disables Lane 33 exposure cap so capped player enters slip",
                "side='yes' YES prop without *PROT is accepted by Lane 33 check_leg/route",
                "missing side prop without *PROT is accepted by Lane 33 check_leg/route",
                "uppercase side='YES' without *PROT is rejected by Lane 33 check_leg",
            ],
            "disputed_lane37_guard_findings": [],
            "lane34_lane38_status": {
                "nan_stake": "already rejected REJECT_INVALID_STAKE_AMOUNT; combo rejected as ineligible leg",
                "lowercase_yes_without_prot": "already rejected REJECT_INVALID_SIDE",
                "missing_side_without_prot": "already rejected REJECT_MISSING_FIELD",
                "note": (
                    "Lane 34/38 reject these malformed inputs, though side casing/missing "
                    "side are rejected as invalid/missing side rather than via *PROT suffix; "
                    "uppercase YES without *PROT is rejected with REJECT_MISSING_PROT_SUFFIX."
                ),
            },
            "hypothesized_notes": [
                "Lane 33 profiles, probabilities, quotes, penalties, cap/stake values are synthetic.",
                "Lane 34/38 thresholds are hypothesized synthetic policy values.",
                "No real-world edge, venue behavior or live placement safety is claimed.",
            ],
        },
    }


def _main() -> None:  # pragma: no cover - CLI helper
    parser = argparse.ArgumentParser(description="Lane 42 research-only guard checker")
    parser.add_argument(
        "--write-results",
        action="store_true",
        help="write guard_results.json next to this module",
    )
    args = parser.parse_args()
    results = build_guard_results()
    if args.write_results:
        out_path = Path(__file__).with_name("guard_results.json")
        text = json.dumps(results, indent=2, sort_keys=False, allow_nan=False) + "\n"
        out_path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out_path} ({len(text.encode('utf-8'))} bytes)")
    else:
        print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":  # pragma: no cover
    _main()
