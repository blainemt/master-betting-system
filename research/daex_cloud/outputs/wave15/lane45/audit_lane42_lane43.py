#!/usr/bin/env python3
"""Lane 45 — Independent audit of Lane 42 guard wrapper and Lane 43 fill/fair/leg-cap conflict.

Research only. Synthetic data only. Never places bets. No network, databases, secrets,
git switch/checkout/add/commit/push, or PRs. Only reads outputs/lane42, outputs/lane43,
outputs/lane31, and outputs/lane33 (plus hashes files read); writes only under
outputs/lane45/ when invoked with --write-results. No daex247 files are read.
"""

from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
import math
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Mapping, Sequence

sys.dont_write_bytecode = True

AUDIT_SCHEMA_VERSION = "lane45.audit_results.v1"
AUDIT_RULESET_VERSION = "lane45-independent-audit-lane42-lane43-v1"

CORE_6_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
LADDERS = (100, 250, 500, 1000)
FEE = 0.07
MARKUP = 0.01
PER_GAME = 3
FILL_FLOOR = 0.60
HAIRCUT = 0.405
MAX_LEGS = 16
JOINT_FLOORS = {100: 0.008, 250: 0.004, 500: 0.002, 1000: 0.001}
SYNTHETIC_DATE_LIMIT = "2026-12-26"
HOLDOUT_START = "2026-12-28"
HOLDOUT_END = "2027-02-25"

RESEARCH_NOTE = (
    "Research-only independent audit; all metrics synthetic; no real out-of-sample "
    "edge claimed; no proposition to go live."
)

LANE42_CLAIM_IDS = (
    "l42_nan_bypass_21_of_21",
    "l42_lowercase_side_without_prot_accepted",
    "l42_missing_side_without_prot_accepted",
    "l42_wrapper_rejects_malformed_stakes",
    "l42_wrapper_rejects_side_prot_bypasses",
    "l42_wrapper_valid_parity_21_baseline_21_cap",
)
LANE43_CLAIM_IDS = (
    "l43_fill_fair_below_floor_penalised_11_of_21",
    "l43_fill_fair_below_floor_independent_0_of_21",
    "l43_fill_fair_below_floor_net_basis_13_of_21",
    "l43_20_leg_0405_ev_and_floor_context",
    "l43_all_21_routes_over_16_legs",
    "l43_all_21_routes_vetoed_cla304_leg_cap_only",
    "l43_joint_floors_in_cla305_not_evaluate_gb145",
    "l43_lane31_fill_fair_leg_gate_and_no_evaluate_gb145_check",
    "l43_lane33_report_omitted_fill_floor_context",
)


# ---------------------------------------------------------------------------
# Read-only loading / hashing
# ---------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_source_module(path: Path, module_name: str) -> ModuleType:
    source = path.read_text(encoding="utf-8")
    module = ModuleType(module_name)
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


def lane45_root() -> Path:
    return Path(__file__).resolve().parent


def outputs_root() -> Path:
    return lane45_root().parent


def source_directory_status(root: Path | None = None) -> dict[str, Any]:
    # root is the outputs/ directory (parent of lane45).
    root = outputs_root() if root is None else root
    present = []
    missing = []
    for name in ("lane42", "lane43", "lane31", "lane33"):
        path = root / name
        (present if path.is_dir() else missing).append(f"outputs/{name}")
    daex247_dirs = sorted(
        p.name for p in root.glob("daex247_*") if p.is_dir()
    )
    return {
        "sources_present": present,
        "sources_missing": missing,
        "daex247_dirs_present_not_read": daex247_dirs,
        "note": "Audit read only lane42/lane43/lane31/lane33 files; no network or daex247 content read.",
    }


def files_read_for_audit(root: Path | None = None) -> dict[str, Any]:
    # root is the outputs/ directory (parent of lane45).
    root = outputs_root() if root is None else root
    relative_files = (
        "outputs/lane42/REPORT.md",
        "outputs/lane42/guard_holes.py",
        "outputs/lane42/guard_results.json",
        "outputs/lane42/test_guard_holes.py",
        "outputs/lane43/REPORT.md",
        "outputs/lane43/conflict_results.json",
        "outputs/lane43/fill_fair_gb145.py",
        "outputs/lane43/test_fill_fair_gb145.py",
        "outputs/lane31/combo_and_mlb_hook.py",
        "outputs/lane31/REPORT.md",
        "outputs/lane33/gb145_multiplier_audit.py",
        "outputs/lane33/results_summary.json",
        "outputs/lane33/REPORT.md",
    )
    fingerprints: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for rel in relative_files:
        disk_rel = rel[len("outputs/"):] if rel.startswith("outputs/") else rel
        path = root / disk_rel
        if not path.is_file():
            missing.append(rel)
            continue
        data = path.read_bytes()
        fingerprints[rel] = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
        }
    return {"files": fingerprints, "missing": missing}


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Lane 42 audit: reproduce Lane 33 guard holes and audit wrapper claims
# ---------------------------------------------------------------------------
def _lane33_nan_matrix(lane33: ModuleType) -> dict[str, Any]:
    cells: list[dict[str, Any]] = []
    for sport in lane33.SPORTS:
        pool = lane33.make_pool(sport)
        for ladder in lane33.LADDERS:
            baseline = lane33.route(pool, ladder=ladder)
            if baseline is None:
                continue
            top = baseline["legs"][0]["player"]
            ledger = {top: lane33.CAP_USD}
            normal = lane33.route(pool, ladder=ladder, ledger=ledger)
            nan_route = lane33.route(
                pool, ladder=ladder, ledger=ledger, stake=float("nan")
            )
            normal_top_in = bool(
                normal is not None
                and any(leg["player"] == top for leg in normal["legs"])
            )
            normal_top_skipped = bool(
                normal is not None and top in normal["skipped_capped"]
            )
            nan_top_in = bool(
                nan_route is not None
                and any(leg["player"] == top for leg in nan_route["legs"])
            )
            cells.append(
                {
                    "sport": sport,
                    "ladder": ladder,
                    "capped_top_player": top,
                    "normal_cap_top_in_slip": normal_top_in,
                    "normal_cap_top_skipped": normal_top_skipped,
                    "nan_stake_route_returned": nan_route is not None,
                    "nan_stake_top_in_slip": nan_top_in,
                    "nan_stake_skipped_capped": (
                        list(nan_route["skipped_capped"]) if nan_route else None
                    ),
                    "nan_stake_leg_count": (
                        len(nan_route["legs"]) if nan_route else None
                    ),
                }
            )
    by_sport: dict[str, int] = {}
    for cell in cells:
        by_sport[cell["sport"]] = by_sport.get(cell["sport"], 0) + 1
    return {
        "feasible_cells_tested": len(cells),
        "normal_cap_skips_top_cells": sum(
            1 for c in cells if c["normal_cap_top_skipped"]
        ),
        "normal_cap_top_in_slip_cells": sum(
            1 for c in cells if c["normal_cap_top_in_slip"]
        ),
        "nan_stake_puts_capped_top_player_on_slip_cells": sum(
            1 for c in cells if c["nan_stake_top_in_slip"]
        ),
        "nan_stake_route_returned_cells": sum(
            1 for c in cells if c["nan_stake_route_returned"]
        ),
        "nan_stake_all_skipped_capped_empty": all(
            c["nan_stake_skipped_capped"] == [] for c in cells
        ),
        "by_sport": {k: by_sport[k] for k in sorted(by_sport)},
        "nan_stake_bypass_rate": round(
            sum(1 for c in cells if c["nan_stake_top_in_slip"]) / len(cells), 6
        )
        if cells
        else 0.0,
        "cells": cells,
    }


def _lane33_side_probes(lane33: ModuleType) -> dict[str, Any]:
    pool = lane33.make_pool("NFL")
    top_leg = pool[0]
    top_player = top_leg["player"]

    def accepted(leg: Mapping[str, Any]) -> bool:
        try:
            lane33.check_leg(dict(leg))
            return True
        except lane33.AuditError:
            return False

    bare = dict(top_leg, market="SYN-no-marker")
    check_cases = [
        ("uppercase_yes_with_prot", dict(top_leg, side="YES"), True),
        ("uppercase_yes_without_prot", dict(bare, side="YES"), False),
        ("lowercase_yes_with_prot", dict(top_leg, side="yes"), True),
        ("lowercase_yes_without_prot", dict(bare, side="yes"), True),
        ("mixed_case_yes_without_prot", dict(bare, side="Yes"), True),
        ("whitespace_yes_without_prot", dict(bare, side="YES "), True),
        ("missing_side_with_prot", {k: v for k, v in top_leg.items() if k != "side"}, True),
        ("missing_side_without_prot", {k: v for k, v in bare.items() if k != "side"}, True),
        ("none_side_without_prot", dict(bare, side=None), True),
    ]
    check_leg_results = {}
    for case_id, leg, expected in check_cases:
        actual = accepted(leg)
        check_leg_results[case_id] = {
            "expected_accept": expected,
            "actual_accept": actual,
            "matches": actual == expected,
        }

    def route_probe(mutation: str) -> dict[str, Any]:
        test_pool = [copy.deepcopy(x) for x in pool]
        modified = test_pool[0]
        modified_id = modified["player"]
        if mutation == "lowercase_yes_without_prot":
            modified["side"] = "yes"
            modified["market"] = "SYN-no-marker"
        elif mutation == "missing_side_without_prot":
            modified.pop("side", None)
            modified["market"] = "SYN-no-marker"
        elif mutation == "uppercase_yes_without_prot":
            modified["side"] = "YES"
            modified["market"] = "SYN-no-marker"
        elif mutation == "uppercase_yes_with_prot":
            modified["side"] = "YES"
            modified["market"] = "SYN-valid-YES*PROT"
        else:
            raise ValueError(mutation)
        try:
            routed = lane33.route(test_pool, ladder=100)
        except lane33.AuditError as exc:
            return {
                "route_accepts": False,
                "modified_leg_in_slip": False,
                "error": str(exc),
            }
        return {
            "route_accepts": routed is not None,
            "modified_leg_in_slip": bool(
                routed is not None
                and any(leg["player"] == modified_id for leg in routed["legs"])
            ),
            "error": None,
        }

    route_results = {
        mutation: route_probe(mutation)
        for mutation in (
            "lowercase_yes_without_prot",
            "missing_side_without_prot",
            "uppercase_yes_without_prot",
            "uppercase_yes_with_prot",
        )
    }

    direct_pool = lane33.make_pool("NFL")
    direct_base = lane33.route(direct_pool, ladder=100)
    direct_top = direct_base["legs"][0]["player"]
    direct_ledger = {direct_top: lane33.CAP_USD}
    direct_normal = lane33.route(direct_pool, ladder=100, ledger=direct_ledger)
    direct_nan = lane33.route(
        direct_pool, ladder=100, ledger=direct_ledger, stake=float("nan")
    )
    direct_nan_no_ledger = lane33.route(direct_pool, ladder=100, stake=float("nan"))
    return {
        "check_leg": check_leg_results,
        "route_level": route_results,
        "nan_direct": {
            "normal_cap_excludes_top": bool(
                direct_normal is not None
                and all(x["player"] != direct_top for x in direct_normal["legs"])
            ),
            "normal_cap_skipped_contains_top": bool(
                direct_normal is not None and direct_top in direct_normal["skipped_capped"]
            ),
            "nan_stake_route_returned": direct_nan is not None,
            "nan_stake_top_in_slip": bool(
                direct_nan is not None
                and any(x["player"] == direct_top for x in direct_nan["legs"])
            ),
            "nan_stake_no_ledger_route_returned": direct_nan_no_ledger is not None,
            "nan_stake_skipped_capped_empty": bool(
                direct_nan is not None and direct_nan["skipped_capped"] == []
            ),
        },
    }


def _guard_call(lane42: ModuleType, lane33: ModuleType, pool, **kwargs) -> dict[str, Any]:
    try:
        result = lane42.guarded_route(lane33, pool, **kwargs)
    except lane42.GuardError as exc:
        return {"rejected": True, "exception": "GuardError", "message": str(exc)}
    except Exception as exc:  # pragma: no cover - unexpected wrapper exception
        return {
            "rejected": False,
            "exception": type(exc).__name__,
            "message": str(exc),
        }
    return {
        "rejected": False,
        "exception": None,
        "message": None,
        "returned": result is not None,
        "leg_count": len(result["legs"]) if result else 0,
        "top_in_slip": bool(
            result is not None
            and any(leg["player"] == pool[0]["player"] for leg in result["legs"])
        ),
        "result": result,
    }


def _audit_lane42_wrapper(lane42: ModuleType, lane33: ModuleType) -> dict[str, Any]:
    pool = lane33.make_pool("NFL")
    base_route = lane33.route(pool, ladder=100)
    top = base_route["legs"][0]["player"]
    ledger = {top: lane33.CAP_USD}

    malformed_stakes = [
        ("nan", float("nan")),
        ("positive_inf", float("inf")),
        ("negative_inf", float("-inf")),
        ("zero", 0.0),
        ("negative", -5.0),
        ("bool_true", True),
        ("bool_false", False),
        ("numeric_string", "5"),
        ("none", None),
    ]
    malformed_stake_probes = []
    for label, value in malformed_stakes:
        outcome = _guard_call(
            lane42, lane33, pool, ladder=100, ledger=ledger, stake=value
        )
        malformed_stake_probes.append(
            {
                "case": label,
                "expected": "rejected_with_GuardError",
                "actual": outcome["exception"],
                "rejected": outcome["rejected"] and outcome["exception"] == "GuardError",
                "message": outcome["message"],
            }
        )

    invalid_cap_probes = []
    for label, value in (
        ("nan", float("nan")),
        ("positive_inf", float("inf")),
        ("zero", 0.0),
        ("negative", -1.0),
        ("bool_true", True),
        ("numeric_string", "25"),
    ):
        outcome = _guard_call(
            lane42, lane33, pool, ladder=100, ledger=ledger, stake=5.0, cap=value
        )
        invalid_cap_probes.append(
            {
                "case": label,
                "rejected": outcome["rejected"] and outcome["exception"] == "GuardError",
                "message": outcome["message"],
            }
        )

    invalid_ledger_cases = [
        ("nan_exposure", {top: float("nan")}),
        ("positive_inf_exposure", {top: float("inf")}),
        ("negative_exposure", {top: -1.0}),
        ("bool_exposure", {top: True}),
        ("non_mapping_ledger", ["not-a-mapping"]),
        ("empty_player_key", {"": 5.0}),
    ]
    invalid_ledger_probes = []
    for label, bad_ledger in invalid_ledger_cases:
        outcome = _guard_call(
            lane42, lane33, pool, ladder=100, ledger=bad_ledger, stake=5.0
        )
        invalid_ledger_probes.append(
            {
                "case": label,
                "rejected": outcome["rejected"] and outcome["exception"] == "GuardError",
                "message": outcome["message"],
            }
        )

    side_mutations = (
        "lowercase_yes_without_prot",
        "missing_side_without_prot",
        "mixed_case_yes_without_prot",
        "whitespace_yes_without_prot",
        "none_side_without_prot",
        "lowercase_yes_with_prot",
        "uppercase_yes_without_prot",
    )
    side_probes = []
    for mutation in side_mutations:
        test_pool = [copy.deepcopy(x) for x in pool]
        leg = test_pool[0]
        if mutation == "lowercase_yes_without_prot":
            leg["side"] = "yes"
            leg["market"] = "SYN-no-marker"
        elif mutation == "missing_side_without_prot":
            leg.pop("side", None)
            leg["market"] = "SYN-no-marker"
        elif mutation == "mixed_case_yes_without_prot":
            leg["side"] = "Yes"
            leg["market"] = "SYN-no-marker"
        elif mutation == "whitespace_yes_without_prot":
            leg["side"] = "YES "
            leg["market"] = "SYN-no-marker"
        elif mutation == "none_side_without_prot":
            leg["side"] = None
            leg["market"] = "SYN-no-marker"
        elif mutation == "lowercase_yes_with_prot":
            leg["side"] = "yes"
            leg["market"] = "SYN-valid-YES*PROT"
        elif mutation == "uppercase_yes_without_prot":
            leg["side"] = "YES"
            leg["market"] = "SYN-no-marker"
        outcome = _guard_call(lane42, lane33, test_pool, ladder=100, stake=5.0)
        side_probes.append(
            {
                "case": mutation,
                "expected": "rejected_with_GuardError",
                "actual": outcome["exception"],
                "rejected": outcome["rejected"] and outcome["exception"] == "GuardError",
                "message": outcome["message"],
            }
        )

    # Valid uppercase YES + *PROT leg should pass wrapper.
    valid_mutated = [copy.deepcopy(x) for x in pool]
    valid_mutated[0]["side"] = "YES"
    valid_mutated[0]["market"] = "SYN-valid-YES*PROT"
    valid_side_outcome = _guard_call(
        lane42, lane33, valid_mutated, ladder=100, stake=5.0
    )

    # Valid-input parity against Lane 33 on all feasible cells.
    parity_cells = 0
    baseline_matches = 0
    normal_cap_matches = 0
    normal_cap_top_skipped_cells = 0
    nan_stake_rejected_cells = 0
    parity_mismatches: list[str] = []
    for sport in lane33.SPORTS:
        sport_pool = lane33.make_pool(sport)
        for ladder in lane33.LADDERS:
            direct_baseline = lane33.route(sport_pool, ladder=ladder)
            if direct_baseline is None:
                continue
            parity_cells += 1
            guarded_baseline = _guard_call(
                lane42, lane33, sport_pool, ladder=ladder, stake=5.0, cap=25.0
            )
            if guarded_baseline.get("result") == direct_baseline:
                baseline_matches += 1
            else:
                parity_mismatches.append(f"baseline:{sport}_{ladder}x")
            capped_player = direct_baseline["legs"][0]["player"]
            cap_ledger = {capped_player: lane33.CAP_USD}
            direct_normal = lane33.route(
                sport_pool, ladder=ladder, ledger=cap_ledger
            )
            guarded_capped = _guard_call(
                lane42,
                lane33,
                sport_pool,
                ladder=ladder,
                ledger=cap_ledger,
                stake=5.0,
                cap=25.0,
            )
            if guarded_capped.get("result") == direct_normal:
                normal_cap_matches += 1
            else:
                parity_mismatches.append(f"normal_cap:{sport}_{ladder}x")
            if (
                direct_normal is not None
                and capped_player not in [x["player"] for x in direct_normal["legs"]]
                and capped_player in direct_normal["skipped_capped"]
            ):
                normal_cap_top_skipped_cells += 1
            guarded_nan = _guard_call(
                lane42,
                lane33,
                sport_pool,
                ladder=ladder,
                ledger=cap_ledger,
                stake=float("nan"),
            )
            if guarded_nan["rejected"] and guarded_nan["exception"] == "GuardError":
                nan_stake_rejected_cells += 1

    return {
        "malformed_stake_probes": malformed_stake_probes,
        "malformed_stakes_all_rejected": all(
            probe["rejected"] for probe in malformed_stake_probes
        ),
        "invalid_cap_probes": invalid_cap_probes,
        "invalid_caps_all_rejected": all(
            probe["rejected"] for probe in invalid_cap_probes
        ),
        "invalid_ledger_probes": invalid_ledger_probes,
        "invalid_ledgers_all_rejected": all(
            probe["rejected"] for probe in invalid_ledger_probes
        ),
        "side_probes": side_probes,
        "side_bypasses_all_rejected": all(
            probe["rejected"] for probe in side_probes
        ),
        "valid_uppercase_yes_prot_outcome": {
            "rejected": valid_side_outcome["rejected"],
            "returned": valid_side_outcome.get("returned"),
            "message": valid_side_outcome["message"],
        },
        "valid_parity": {
            "feasible_cells_checked": parity_cells,
            "baseline_matches": baseline_matches,
            "normal_cap_matches": normal_cap_matches,
            "normal_cap_top_skipped_cells": normal_cap_top_skipped_cells,
            "nan_stake_rejected_cells": nan_stake_rejected_cells,
            "mismatches": parity_mismatches,
            "all_baseline_and_cap_routes_match": parity_cells > 0
            and baseline_matches == parity_cells
            and normal_cap_matches == parity_cells
            and not parity_mismatches,
        },
    }


def audit_lane42(
    lane33: ModuleType,
    lane42: ModuleType,
    lane42_results: Mapping[str, Any],
) -> dict[str, Any]:
    nan_matrix = _lane33_nan_matrix(lane33)
    side = _lane33_side_probes(lane33)
    wrapper = _audit_lane42_wrapper(lane42, lane33)

    claimed_summary = lane42_results.get("summary", {})
    claimed_matrix = lane42_results.get("reproduction", {}).get(
        "nan_stake_matrix", {}
    )
    claimed_side = lane42_results.get("reproduction", {}).get(
        "lane37_reported_guard_probes_reproduced", {}
    )
    claimed_parity = lane42_results.get("research_only_fix", {}).get(
        "valid_behavior_parity", {}
    )

    claims = [
        {
            "id": "l42_nan_bypass_21_of_21",
            "description": "stake=float('nan') bypasses Lane 33 exposure cap in 21/21 feasible cells",
            "recomputed": {
                "feasible_cells": nan_matrix["feasible_cells_tested"],
                "bypass_cells": nan_matrix[
                    "nan_stake_puts_capped_top_player_on_slip_cells"
                ],
                "bypass_rate": nan_matrix["nan_stake_bypass_rate"],
                "normal_cap_skip_cells": nan_matrix["normal_cap_skips_top_cells"],
            },
            "lane42_reported": {
                "feasible_cells": claimed_summary.get("feasible_cells_tested"),
                "bypass_cells": claimed_summary.get("nan_stake_bypass_cells"),
                "bypass_rate": claimed_summary.get("nan_stake_bypass_rate"),
            },
            "status": "reproduced"
            if nan_matrix["feasible_cells_tested"] == 21
            and nan_matrix["nan_stake_puts_capped_top_player_on_slip_cells"] == 21
            and nan_matrix["normal_cap_skips_top_cells"] == 21
            and claimed_matrix.get("feasible_cells_tested") == 21
            and claimed_matrix.get(
                "nan_stake_puts_capped_top_player_on_slip_cells"
            )
            == 21
            else "disputed",
        },
        {
            "id": "l42_lowercase_side_without_prot_accepted",
            "description": "Lane 33 check_leg and route accept side='yes' without *PROT",
            "recomputed": {
                "check_leg_accepts": side["check_leg"][
                    "lowercase_yes_without_prot"
                ]["actual_accept"],
                "route_accepts": side["route_level"]["lowercase_yes_without_prot"][
                    "route_accepts"
                ],
                "leg_in_slip": side["route_level"]["lowercase_yes_without_prot"][
                    "modified_leg_in_slip"
                ],
            },
            "lane42_reported": claimed_side.get(
                "lowercase_yes_without_PROT_accepted"
            ),
            "status": "reproduced"
            if side["check_leg"]["lowercase_yes_without_prot"]["actual_accept"]
            and side["route_level"]["lowercase_yes_without_prot"]["route_accepts"]
            and side["route_level"]["lowercase_yes_without_prot"][
                "modified_leg_in_slip"
            ]
            and claimed_side.get("lowercase_yes_without_PROT_accepted") is True
            else "disputed",
        },
        {
            "id": "l42_missing_side_without_prot_accepted",
            "description": "Lane 33 check_leg and route accept missing side without *PROT",
            "recomputed": {
                "check_leg_accepts": side["check_leg"][
                    "missing_side_without_prot"
                ]["actual_accept"],
                "route_accepts": side["route_level"]["missing_side_without_prot"][
                    "route_accepts"
                ],
                "leg_in_slip": side["route_level"]["missing_side_without_prot"][
                    "modified_leg_in_slip"
                ],
            },
            "lane42_reported": claimed_side.get("missing_side_without_PROT_accepted"),
            "status": "reproduced"
            if side["check_leg"]["missing_side_without_prot"]["actual_accept"]
            and side["route_level"]["missing_side_without_prot"]["route_accepts"]
            and side["route_level"]["missing_side_without_prot"][
                "modified_leg_in_slip"
            ]
            and claimed_side.get("missing_side_without_PROT_accepted") is True
            else "disputed",
        },
        {
            "id": "l42_wrapper_rejects_malformed_stakes",
            "description": "Lane 42 guarded wrapper rejects NaN/inf/non-positive/non-numeric/bool stakes",
            "recomputed": {
                "probes": len(wrapper["malformed_stake_probes"]),
                "rejected": sum(
                    1 for p in wrapper["malformed_stake_probes"] if p["rejected"]
                ),
                "all_rejected": wrapper["malformed_stakes_all_rejected"],
            },
            "lane42_reported": {
                "fix_probes_total": claimed_summary.get("fix_probes_total"),
                "fix_probes_passed": claimed_summary.get("fix_probes_passed"),
                "all_fix_probes_passed": claimed_summary.get(
                    "all_fix_probes_passed"
                ),
            },
            "status": "reproduced"
            if wrapper["malformed_stakes_all_rejected"]
            and claimed_summary.get("all_fix_probes_passed") is True
            else "disputed",
        },
        {
            "id": "l42_wrapper_rejects_side_prot_bypasses",
            "description": "Lane 42 guarded wrapper rejects side casing/missing side/*PROT bypasses",
            "recomputed": {
                "side_probes": len(wrapper["side_probes"]),
                "side_probes_rejected": sum(
                    1 for p in wrapper["side_probes"] if p["rejected"]
                ),
                "all_side_bypasses_rejected": wrapper[
                    "side_bypasses_all_rejected"
                ],
                "valid_uppercase_yes_prot_rejected": wrapper[
                    "valid_uppercase_yes_prot_outcome"
                ]["rejected"],
            },
            "lane42_reported": {
                "all_fix_probes_passed": claimed_summary.get(
                    "all_fix_probes_passed"
                ),
                "fix_probes_passed": claimed_summary.get("fix_probes_passed"),
            },
            "status": "reproduced"
            if wrapper["side_bypasses_all_rejected"]
            and wrapper["valid_uppercase_yes_prot_outcome"]["rejected"] is False
            and claimed_summary.get("all_fix_probes_passed") is True
            else "disputed",
        },
        {
            "id": "l42_wrapper_valid_parity_21_baseline_21_cap",
            "description": "Lane 42 wrapper preserves valid Lane 33 routes: 21/21 baseline and 21/21 normal-cap",
            "recomputed": {
                "feasible_cells_checked": wrapper["valid_parity"][
                    "feasible_cells_checked"
                ],
                "baseline_matches": wrapper["valid_parity"]["baseline_matches"],
                "normal_cap_matches": wrapper["valid_parity"][
                    "normal_cap_matches"
                ],
                "normal_cap_top_skipped_cells": wrapper["valid_parity"][
                    "normal_cap_top_skipped_cells"
                ],
                "nan_stake_rejected_cells": wrapper["valid_parity"][
                    "nan_stake_rejected_cells"
                ],
                "mismatches": wrapper["valid_parity"]["mismatches"],
            },
            "lane42_reported": {
                "feasible_cells_checked": claimed_parity.get(
                    "feasible_cells_checked"
                ),
                "baseline_routes_matching_lane33": claimed_parity.get(
                    "baseline_routes_matching_lane33"
                ),
                "normal_cap_routes_checked": claimed_parity.get(
                    "normal_cap_routes_checked"
                ),
                "normal_cap_routes_matching_lane33": claimed_parity.get(
                    "normal_cap_routes_matching_lane33"
                ),
                "all_baseline_and_cap_routes_match": claimed_parity.get(
                    "all_baseline_and_cap_routes_match"
                ),
            },
            "status": "reproduced"
            if wrapper["valid_parity"]["all_baseline_and_cap_routes_match"]
            and claimed_parity.get("baseline_routes_matching_lane33") == 21
            and claimed_parity.get("normal_cap_routes_matching_lane33") == 21
            else "disputed",
        },
    ]
    disputed = [c["id"] for c in claims if c["status"] == "disputed"]
    return {
        "reproduction_lane33_router": {
            "nan_stake_matrix": nan_matrix,
            "side_and_nan_direct": side,
            "matches_lane42_reported_side_probes": bool(
                side["route_level"]["lowercase_yes_without_prot"]["route_accepts"]
                and side["route_level"]["missing_side_without_prot"]["route_accepts"]
                and not side["route_level"]["uppercase_yes_without_prot"][
                    "route_accepts"
                ]
            ),
        },
        "wrapper_audit": wrapper,
        "claims": claims,
        "disputed_claims": disputed,
        "all_claims_reproduced": len(disputed) == 0,
    }


# ---------------------------------------------------------------------------
# Lane 43 audit: independent fill/fair and GB-145 leg-cap/floor-location check
# ---------------------------------------------------------------------------
def _independent_pool(profile: Mapping[str, Any]) -> list[dict[str, Any]]:
    games = int(profile["games"])
    total = games * 4
    step = (float(profile["p_high"]) - float(profile["p_low"])) / (total - 1)
    pool = []
    for index in range(total):
        p = round(float(profile["p_high"]) - step * index, 6)
        pool.append(
            {
                "sport": None,
                "player": f"SYN-P{index:03d}",
                "game": index % games,
                "p": p,
                "q": round(p + MARKUP, 6),
            }
        )
    return pool


def _independent_route(
    pool: Sequence[Mapping[str, Any]], ladder: int
) -> list[dict[str, Any]] | None:
    ordered = sorted(pool, key=lambda x: (-float(x["p"]), str(x["player"])))
    per_game: dict[int, int] = {}
    legs: list[dict[str, Any]] = []
    gross = 1.0
    for leg in ordered:
        game = int(leg["game"])
        if per_game.get(game, 0) >= PER_GAME:
            continue
        legs.append(dict(leg))
        per_game[game] = per_game.get(game, 0) + 1
        gross *= 1.0 / float(leg["q"])
        if gross >= ladder:
            return legs
    return None


def _pairs(legs: Sequence[Mapping[str, Any]]) -> int:
    counts: dict[int, int] = {}
    for leg in legs:
        game = int(leg["game"])
        counts[game] = counts.get(game, 0) + 1
    return sum(n * (n - 1) // 2 for n in counts.values())


def _independent_route_metrics(
    legs: Sequence[Mapping[str, Any]], penalty: float
) -> dict[str, Any]:
    gross = math.prod(1.0 / float(x["q"]) for x in legs)
    p_ind = math.prod(float(x["p"]) for x in legs)
    p_pen = p_ind * (1.0 - penalty) ** _pairs(legs)
    return {
        "n_legs": len(legs),
        "gross": gross,
        "joint_independent": p_ind,
        "joint_penalised": p_pen,
        "fill_fair_independent": gross * p_ind,
        "fill_fair_penalised": gross * p_pen,
        "fill_fair_penalised_net_basis": (gross - FEE * (gross - 1.0)) * p_pen,
    }


def _independent_routes(
    lane33_saved: Mapping[str, Any]
) -> tuple[dict[str, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    routes: dict[str, dict[str, Any]] = {}
    route_legs: dict[str, list[dict[str, Any]]] = {}
    for sport in CORE_6_SPORTS:
        profile = lane33_saved["sports"][sport]["profile"]
        pool = _independent_pool(profile)
        for leg in pool:
            leg["sport"] = sport
        penalty = float(profile["penalty"])
        for ladder in LADDERS:
            legs = _independent_route(pool, ladder)
            if legs is None:
                continue
            name = f"{sport}_{ladder}x"
            routes[name] = _independent_route_metrics(legs, penalty)
            route_legs[name] = legs
    return routes, route_legs


def _gb145_combo(legs: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    return {
        "protected_picks": True,
        "stake_usd": 5.0,
        "cash_before_usd": 100.0,
        "legs": [
            {
                "leg_id": leg["player"],
                "sport": leg["sport"],
                "side": "YES",
                "prop_type": "player_prop",
                "market_ticker": f"SYN-{leg['player']}*PROT",
                "event_id": f"{leg['sport']}-G{int(leg['game']):02d}",
                "player_id": leg["player"],
                "stat": "synthetic",
                "model_hit_prob": leg["p"],
                "best_quote": leg["q"],
            }
            for leg in legs
        ],
    }


def _gb145_result_summary(result: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "decision": result["decision"],
        "failed_checks": sorted(
            check["id"]
            for check in result["checks"]
            if check["decision"] != "pass"
        ),
        "check_ids": [check["id"] for check in result["checks"]],
    }


def _function_source_segments(source: str) -> dict[str, str]:
    lines = source.splitlines()
    tree = ast.parse(source)
    segments: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            start = node.lineno - 1
            end = node.end_lineno if node.end_lineno is not None else node.lineno
            segments[node.name] = "\n".join(lines[start:end])
    return segments


def _tiny_joint_combo(n_legs: int, p: float = 0.01, quote: float = 0.77) -> dict[str, Any]:
    legs = []
    for index in range(n_legs):
        legs.append(
            {
                "leg_id": f"T{index:02d}",
                "sport": "NBA",
                "side": "YES",
                "prop_type": "player_prop",
                "market_ticker": f"SYN-T{index:02d}-YES*PROT",
                "event_id": f"EV{index:02d}",
                "player_id": f"P{index:02d}",
                "stat": "synthetic",
                "model_hit_prob": p,
                "best_quote": quote,
            }
        )
    return {
        "protected_picks": True,
        "stake_usd": 5.0,
        "cash_before_usd": 100.0,
        "legs": legs,
    }


def audit_lane43(
    lane31: ModuleType,
    lane43_results: Mapping[str, Any],
    lane33_saved: Mapping[str, Any],
    lane33_report_text: str,
    lane31_source: str,
) -> dict[str, Any]:
    routes, route_legs = _independent_routes(lane33_saved)
    saved_routes = lane43_results.get("routes", {})

    # Compare independent routes and metrics to Lane 43 saved values.
    route_keys_match = set(routes) == set(saved_routes)
    route_value_mismatches: list[str] = []
    max_abs_diff = 0.0
    compare_fields = (
        "n_legs",
        "gross",
        "joint_independent",
        "joint_penalised",
        "fill_fair_independent",
        "fill_fair_penalised",
        "fill_fair_penalised_net_basis",
    )
    for name, row in routes.items():
        saved = saved_routes.get(name)
        if saved is None:
            route_value_mismatches.append(f"missing:{name}")
            continue
        for field in compare_fields:
            diff = abs(float(row[field]) - float(saved[field]))
            max_abs_diff = max(max_abs_diff, diff)
            tolerance = 0.0 if field == "n_legs" else 1e-6
            if diff > tolerance:
                route_value_mismatches.append(f"{name}:{field}:{diff}")

    # Also compare route reconstruction to Lane 33 saved summary rows.
    lane33_route_mismatches: list[str] = []
    for name, row in routes.items():
        sport, ladder_part = name.split("_", 1)
        saved = lane33_saved["sports"][sport]["kalshi"].get(ladder_part)
        if saved is None:
            lane33_route_mismatches.append(f"missing_lane33:{name}")
            continue
        if not saved.get("feasible"):
            lane33_route_mismatches.append(f"lane33_infeasible:{name}")
            continue
        if int(row["n_legs"]) != int(saved["n_legs"]):
            lane33_route_mismatches.append(f"n_legs:{name}")
        if abs(float(row["gross"]) - float(saved["gross_multiplier"])) > 1e-3:
            lane33_route_mismatches.append(f"gross:{name}")

    below_pen = sorted(
        name for name, row in routes.items() if row["fill_fair_penalised"] < FILL_FLOOR
    )
    below_ind = sorted(
        name
        for name, row in routes.items()
        if row["fill_fair_independent"] < FILL_FLOOR
    )
    below_net = sorted(
        name
        for name, row in routes.items()
        if row["fill_fair_penalised_net_basis"] < FILL_FLOOR
    )
    expected_pen_report_list = sorted(
        [
            "NBA_100x",
            "NBA_250x",
            "NFL_100x",
            "NFL_250x",
            "NFL_500x",
            "NFL_1000x",
            "NHL_100x",
            "NHL_250x",
            "NHL_500x",
            "MLB_500x",
            "MLB_1000x",
        ]
    )

    worked_p = 0.77 ** 20

    def ev(p_joint: float, gross: float) -> float:
        return p_joint * (gross - FEE * (gross - 1.0)) - 1.0

    ev_0405 = ev(worked_p, HAIRCUT / worked_p)
    ev_floor = ev(worked_p, FILL_FLOOR / worked_p)
    breakeven = (1.0 - FEE * worked_p) / (1.0 - FEE)

    # Lane 31 CLA-304 leg-cap behavior on all routes.
    gb145_rows: dict[str, dict[str, Any]] = {}
    cut_rows: dict[str, dict[str, Any]] = {}
    for name, legs in route_legs.items():
        gb = lane31.evaluate_gb145(_gb145_combo(legs))
        gb145_rows[name] = _gb145_result_summary(gb)
        cut_gb = lane31.evaluate_gb145(_gb145_combo(legs[:MAX_LEGS]))
        cut_rows[name] = _gb145_result_summary(cut_gb)
    vetoed = sum(
        1 for row in gb145_rows.values() if row["decision"] in ("veto", "reject")
    )
    vetoed_only_leg_cap = sum(
        1
        for row in gb145_rows.values()
        if row["decision"] in ("veto", "reject")
        and row["failed_checks"] == ["dabble_leg_cap"]
    )
    cut16_pass = sum(
        1 for row in cut_rows.values() if row["decision"] == "pass"
    )

    # Compare saved Lane 43 gb145 route results.
    saved_gb145_mismatches = []
    for name, row in gb145_rows.items():
        saved = saved_routes.get(name, {}).get("gb145")
        if saved is None:
            saved_gb145_mismatches.append(f"missing:{name}")
            continue
        if saved.get("decision") != row["decision"] or sorted(
            saved.get("failed", [])
        ) != row["failed_checks"]:
            saved_gb145_mismatches.append(name)

    # Lane 31 joint floors and code location.
    ladder_floor_values = {
        f"{key}": float(value["min_joint_hit"])
        for key, value in lane31.LADDERS.items()
    }
    floors_match = all(
        abs(ladder_floor_values[f"{ladder}x"] - JOINT_FLOORS[ladder]) <= 1e-12
        for ladder in LADDERS
    )
    joint_floor_times_ladder = {
        f"{ladder}x": round(lane31.LADDERS[f"{ladder}x"]["min_joint_hit"] * ladder, 6)
        for ladder in LADDERS
    }
    segments = _function_source_segments(lane31_source)
    evaluate_segment = segments.get("evaluate_gb145", "")
    booster_segment = segments.get("booster_sensitivity", "")
    marginal_segment = segments.get("marginal_leg_effect", "")
    liquidity_segment = segments.get("liquidity_gate", "")
    source_location = {
        "evaluate_gb145_mentions_joint_floor": any(
            token in evaluate_segment
            for token in ("min_joint_hit", "joint_floor", "below_joint_floor")
        ),
        "booster_sensitivity_mentions_min_joint_hit": "min_joint_hit" in booster_segment,
        "booster_sensitivity_mentions_below_joint_floor": "below_joint_floor"
        in booster_segment,
        "marginal_leg_effect_mentions_min_joint_hit": "min_joint_hit"
        in marginal_segment,
        "marginal_leg_effect_mentions_joint_hit_below_floor": "joint_hit_below_floor"
        in marginal_segment,
        "evaluate_gb145_mentions_fill_fair": "fill_fair" in evaluate_segment,
        "liquidity_gate_mentions_fill_fair": "fill_fair" in liquidity_segment,
    }

    tiny_16 = lane31.evaluate_gb145(_tiny_joint_combo(16, p=0.01))
    tiny_17 = lane31.evaluate_gb145(_tiny_joint_combo(17, p=0.01))
    tiny_16_summary = _gb145_result_summary(tiny_16)
    tiny_17_summary = _gb145_result_summary(tiny_17)
    marginal_tiny = lane31.marginal_leg_effect(
        [], {"model_hit_prob": 0.0001, "best_quote": 0.0001}, fee_on_profit=0.0
    )
    booster_probe = lane31.booster_sensitivity(
        [{"leg_id": "CORE", "sport": "NBA", "model_hit_prob": 0.004, "best_quote": 0.60}],
        {"leg_id": "BOOST", "sport": "NBA", "model_hit_prob": 0.70, "best_quote": 0.60},
        "100x",
    )
    liquidity_probes = {}
    clean_quote_base = {
        "sport": "NFL",
        "bid": 0.77,
        "ask": 0.78,
        "depth_usd": 900.0,
        "quote_age_s": 5.0,
        "best_contracts": 100,
    }
    for label, fill_value in (
        ("0.599", 0.599),
        ("0.600", 0.600),
        ("0.601", 0.601),
        ("0.405", 0.405),
        ("missing", None),
    ):
        quote = dict(clean_quote_base)
        if fill_value is not None:
            quote["fill_fair"] = fill_value
        result = lane31.liquidity_gate(quote)
        liquidity_probes[label] = {
            "decision": result["decision"],
            "reasons": list(result["reasons"]),
        }

    lane43_fill_saved = lane43_results.get("fill_fair", {})
    lane43_gb_saved = lane43_results.get("gb145", {})

    joint_location_reproduced = bool(
        not source_location["evaluate_gb145_mentions_joint_floor"]
        and source_location["booster_sensitivity_mentions_min_joint_hit"]
        and source_location["booster_sensitivity_mentions_below_joint_floor"]
        and source_location["marginal_leg_effect_mentions_min_joint_hit"]
        and source_location["marginal_leg_effect_mentions_joint_hit_below_floor"]
        and tiny_16_summary["decision"] == "pass"
        and tiny_16_summary["failed_checks"] == []
        and tiny_17_summary["decision"] == "veto"
        and tiny_17_summary["failed_checks"] == ["dabble_leg_cap"]
        and marginal_tiny["stop"] is True
        and marginal_tiny["stop_reasons"] == ["joint_hit_below_floor"]
        and abs(booster_probe["min_joint_hit"] - 0.008) <= 1e-12
        and any(row["below_joint_floor"] for row in booster_probe["sensitivity"])
        and floors_match
    )

    claims = [
        {
            "id": "l43_fill_fair_below_floor_penalised_11_of_21",
            "description": "11 of 21 routed cells below .60 fill/fair under penalised model",
            "recomputed": {"count": len(below_pen), "cells": below_pen},
            "lane43_reported": {
                "count": lane43_fill_saved.get("below_floor_penalised"),
                "report_list_matches": below_pen == expected_pen_report_list,
            },
            "status": "reproduced"
            if len(below_pen) == 11
            and below_pen == expected_pen_report_list
            and lane43_fill_saved.get("below_floor_penalised") == 11
            else "disputed",
        },
        {
            "id": "l43_fill_fair_below_floor_independent_0_of_21",
            "description": "0 of 21 routed cells below .60 fill/fair under independence",
            "recomputed": {"count": len(below_ind), "cells": below_ind},
            "lane43_reported": lane43_fill_saved.get("below_floor_independent"),
            "status": "reproduced"
            if len(below_ind) == 0
            and lane43_fill_saved.get("below_floor_independent") == 0
            else "disputed",
        },
        {
            "id": "l43_fill_fair_below_floor_net_basis_13_of_21",
            "description": "13 of 21 below .60 when fill/fair uses payout net of fee",
            "recomputed": {"count": len(below_net), "cells": below_net},
            "lane43_reported": lane43_fill_saved.get(
                "below_floor_penalised_net_basis"
            ),
            "status": "reproduced"
            if len(below_net) == 13
            and lane43_fill_saved.get("below_floor_penalised_net_basis") == 13
            else "disputed",
        },
        {
            "id": "l43_20_leg_0405_ev_and_floor_context",
            "description": "20-leg .405 fill/fair EV -.623; .60 EV -.442; breakeven 1.074865",
            "recomputed": {
                "ev_0405": ev_0405,
                "ev_floor": ev_floor,
                "breakeven": breakeven,
            },
            "lane43_reported": {
                "ev_0405": lane43_fill_saved.get("ev_20_legs_at_0405"),
                "ev_floor": lane43_fill_saved.get("ev_20_legs_at_floor"),
                "breakeven": lane43_fill_saved.get(
                    "breakeven_fill_fair_20_legs"
                ),
            },
            "status": "reproduced"
            if abs(ev_0405 - float(lane43_fill_saved.get("ev_20_legs_at_0405", 99)))
            <= 1e-9
            and abs(ev_floor - float(lane43_fill_saved.get("ev_20_legs_at_floor", 99)))
            <= 1e-9
            and abs(
                breakeven
                - float(lane43_fill_saved.get("breakeven_fill_fair_20_legs", 99))
            )
            <= 1e-9
            and round(ev_0405, 3) == -0.623
            else "disputed",
        },
        {
            "id": "l43_all_21_routes_over_16_legs",
            "description": "All 21 Lane 33 routes exceed 16 legs (min 19, max 35)",
            "recomputed": {
                "routed_cells": len(routes),
                "routes_over_16": sum(
                    1 for row in routes.values() if row["n_legs"] > MAX_LEGS
                ),
                "min_legs": min(row["n_legs"] for row in routes.values()),
                "max_legs": max(row["n_legs"] for row in routes.values()),
            },
            "lane43_reported": {
                "routed_cells": lane43_gb_saved.get("routed_cells"),
                "routes_over_16_legs": lane43_gb_saved.get("routes_over_16_legs"),
                "min_legs": lane43_gb_saved.get("min_legs"),
                "max_legs": lane43_gb_saved.get("max_legs"),
            },
            "status": "reproduced"
            if len(routes) == 21
            and sum(1 for row in routes.values() if row["n_legs"] > MAX_LEGS) == 21
            and min(row["n_legs"] for row in routes.values()) == 19
            and max(row["n_legs"] for row in routes.values()) == 35
            and lane43_gb_saved.get("routes_over_16_legs") == 21
            and lane43_gb_saved.get("min_legs") == 19
            and lane43_gb_saved.get("max_legs") == 35
            else "disputed",
        },
        {
            "id": "l43_all_21_routes_vetoed_cla304_leg_cap_only",
            "description": "Lane 31 CLA-304 vetoes all 21 routes for dabble_leg_cap alone",
            "recomputed": {
                "vetoed": vetoed,
                "vetoed_only_for_leg_cap": vetoed_only_leg_cap,
                "cut_to_16_passes": cut16_pass,
                "saved_route_gb145_mismatches": saved_gb145_mismatches,
            },
            "lane43_reported": {
                "vetoed": lane43_gb_saved.get("vetoed"),
                "vetoed_only_for_leg_cap": lane43_gb_saved.get(
                    "vetoed_only_for_leg_cap"
                ),
            },
            "status": "reproduced"
            if vetoed == 21
            and vetoed_only_leg_cap == 21
            and not saved_gb145_mismatches
            and lane43_gb_saved.get("vetoed") == 21
            and lane43_gb_saved.get("vetoed_only_for_leg_cap") == 21
            else "disputed",
        },
        {
            "id": "l43_joint_floors_in_cla305_not_evaluate_gb145",
            "description": "Joint floors live in Lane 31 CLA-305 booster table, not evaluate_gb145; 16-leg near-zero joint passes CLA-304",
            "recomputed": {
                "source_location": source_location,
                "lane31_ladders_min_joint_hit": ladder_floor_values,
                "joint_floor_times_ladder": joint_floor_times_ladder,
                "tiny_16_joint_decision": tiny_16_summary,
                "tiny_17_joint_decision": tiny_17_summary,
                "marginal_tiny_stop": {
                    "stop": marginal_tiny["stop"],
                    "stop_reasons": marginal_tiny["stop_reasons"],
                },
                "booster_probe": {
                    "ladder": booster_probe["ladder"],
                    "min_joint_hit": booster_probe["min_joint_hit"],
                    "effective_cap_boosters": booster_probe[
                        "effective_cap_boosters"
                    ],
                    "any_row_below_joint_floor": any(
                        row["below_joint_floor"]
                        for row in booster_probe["sensitivity"]
                    ),
                },
            },
            "lane43_reported": {
                "disputed_location": "evaluate_gb145 does not check joint floor; floors in CLA-305 booster table; marginal_leg_effect has separate .001 stop",
                "joint_floor_times_ladder": lane43_gb_saved.get(
                    "joint_floor_times_ladder"
                ),
            },
            "status": "reproduced" if joint_location_reproduced else "disputed",
        },
        {
            "id": "l43_lane31_fill_fair_leg_gate_and_no_evaluate_gb145_check",
            "description": "Lane 31 liquidity_gate vetoes .599, passes .600, passes missing fill_fair; evaluate_gb145 does not check fill/fair",
            "recomputed": {
                "liquidity_probes": liquidity_probes,
                "evaluate_gb145_mentions_fill_fair": source_location[
                    "evaluate_gb145_mentions_fill_fair"
                ],
                "liquidity_gate_mentions_fill_fair": source_location[
                    "liquidity_gate_mentions_fill_fair"
                ],
            },
            "lane43_reported": {
                "lane31_leg_gate_fill_fair_0405": lane43_fill_saved.get(
                    "lane31_leg_gate_fill_fair_0405"
                ),
                "lane31_leg_gate_missing_fill_fair": lane43_fill_saved.get(
                    "lane31_leg_gate_missing_fill_fair"
                ),
            },
            "status": "reproduced"
            if liquidity_probes["0.599"]["decision"] == "veto"
            and "fill_fair_below_absolute_floor"
            in liquidity_probes["0.599"]["reasons"]
            and liquidity_probes["0.600"]["decision"] == "pass"
            and liquidity_probes["missing"]["decision"] == "pass"
            and liquidity_probes["0.405"]["decision"] == "veto"
            and not source_location["evaluate_gb145_mentions_fill_fair"]
            and source_location["liquidity_gate_mentions_fill_fair"]
            and lane43_fill_saved.get("lane31_leg_gate_fill_fair_0405") == "veto"
            and lane43_fill_saved.get("lane31_leg_gate_missing_fill_fair") == "pass"
            else "disputed",
        },
        {
            "id": "l43_lane33_report_omitted_fill_floor_context",
            "description": "Lane 33 report does not mention .405 and says fill/fair floor is not modelled",
            "recomputed": {
                "lane33_report_mentions_0405": "0.405" in lane33_report_text
                or ".405" in lane33_report_text,
                "lane33_report_mentions_not_modelled": "not modelled"
                in lane33_report_text.lower(),
                "lane33_report_mentions_fill_fair": "fill/fair"
                in lane33_report_text.lower(),
            },
            "lane43_reported": {
                "omitted_floor_with_context": True,
            },
            "status": "reproduced"
            if "0.405" not in lane33_report_text
            and ".405" not in lane33_report_text
            and "not modelled" in lane33_report_text.lower()
            and "fill/fair" in lane33_report_text.lower()
            else "disputed",
        },
    ]
    disputed = [claim["id"] for claim in claims if claim["status"] == "disputed"]
    return {
        "route_reconstruction": {
            "independent_routes": len(routes),
            "lane43_saved_routes": len(saved_routes),
            "route_keys_match": route_keys_match,
            "route_value_mismatches": route_value_mismatches,
            "max_abs_route_metric_diff": round(max_abs_diff, 12),
            "lane33_route_mismatches": lane33_route_mismatches,
            "lane43_saved_lane33_route_mismatches": lane43_results.get(
                "lane33_route_mismatches"
            ),
        },
        "fill_fair": {
            "routed_cells": len(routes),
            "below_floor_penalised": len(below_pen),
            "below_floor_penalised_cells": below_pen,
            "below_floor_independent": len(below_ind),
            "below_floor_independent_cells": below_ind,
            "below_floor_penalised_net_basis": len(below_net),
            "below_floor_penalised_net_basis_cells": below_net,
            "ev_20_legs_0405": ev_0405,
            "ev_20_legs_floor": ev_floor,
            "breakeven_fill_fair_20_legs": breakeven,
            "reported_report_penalised_list_match": below_pen
            == expected_pen_report_list,
        },
        "gb145": {
            "routes_over_16_legs": sum(
                1 for row in routes.values() if row["n_legs"] > MAX_LEGS
            ),
            "min_legs": min(row["n_legs"] for row in routes.values()),
            "max_legs": max(row["n_legs"] for row in routes.values()),
            "n_legs_by_cell": {
                name: row["n_legs"] for name, row in sorted(routes.items())
            },
            "vetoed": vetoed,
            "vetoed_only_for_leg_cap": vetoed_only_leg_cap,
            "cut_to_16_passes": cut16_pass,
            "per_route_failed_checks": {
                name: row["failed_checks"] for name, row in sorted(gb145_rows.items())
            },
            "saved_route_gb145_mismatches": saved_gb145_mismatches,
        },
        "joint_floor_location": {
            "source_location": source_location,
            "lane31_ladders_min_joint_hit": ladder_floor_values,
            "joint_floor_times_ladder": joint_floor_times_ladder,
            "tiny_16_joint_probability": 0.01 ** 16,
            "tiny_16_decision": tiny_16_summary,
            "tiny_17_decision": tiny_17_summary,
            "marginal_tiny_stop": {
                "stop": marginal_tiny["stop"],
                "stop_reasons": marginal_tiny["stop_reasons"],
            },
            "booster_probe": {
                "ladder": booster_probe["ladder"],
                "min_joint_hit": booster_probe["min_joint_hit"],
                "effective_cap_boosters": booster_probe["effective_cap_boosters"],
                "sensitivity_rows": [
                    {
                        "n_boosters": row["n_boosters"],
                        "below_joint_floor": row["below_joint_floor"],
                    }
                    for row in booster_probe["sensitivity"]
                ],
            },
        },
        "lane31_fill_fair_context": {
            "liquidity_probes": liquidity_probes,
            "evaluate_gb145_mentions_fill_fair": source_location[
                "evaluate_gb145_mentions_fill_fair"
            ],
            "liquidity_gate_mentions_fill_fair": source_location[
                "liquidity_gate_mentions_fill_fair"
            ],
        },
        "lane33_report_context": {
            "mentions_0405": "0.405" in lane33_report_text
            or ".405" in lane33_report_text,
            "mentions_not_modelled": "not modelled"
            in lane33_report_text.lower(),
            "mentions_fill_fair": "fill/fair" in lane33_report_text.lower(),
        },
        "claims": claims,
        "disputed_claims": disputed,
        "all_claims_reproduced": len(disputed) == 0,
    }


# ---------------------------------------------------------------------------
# Main result builder
# ---------------------------------------------------------------------------
def build_audit_results(root: Path | None = None) -> dict[str, Any]:
    root = outputs_root() if root is None else root
    before = files_read_for_audit(root)
    source_status = source_directory_status(root)
    missing = before["missing"]
    if missing:
        # Audit only what is present; for missing required lane42/lane43 files,
        # fail clearly rather than fabricating results.
        required_missing = [
            path
            for path in missing
            if path.startswith(("outputs/lane42/", "outputs/lane43/"))
        ]
        if required_missing:
            raise FileNotFoundError(f"required Lane42/43 files missing: {required_missing}")

    lane33 = load_source_module(
        root / "lane33/gb145_multiplier_audit.py", "lane33_readonly_lane45"
    )
    lane42 = load_source_module(
        root / "lane42/guard_holes.py", "lane42_readonly_lane45"
    )
    lane31 = load_source_module(
        root / "lane31/combo_and_mlb_hook.py", "lane31_readonly_lane45"
    )
    lane42_results = _read_json(root / "lane42/guard_results.json")
    lane43_results = _read_json(root / "lane43/conflict_results.json")
    lane33_saved = _read_json(root / "lane33/results_summary.json")
    lane33_report_text = (root / "lane33/REPORT.md").read_text(encoding="utf-8")
    lane31_source = (root / "lane31/combo_and_mlb_hook.py").read_text(
        encoding="utf-8"
    )

    lane42_audit = audit_lane42(lane33, lane42, lane42_results)
    lane43_audit = audit_lane43(
        lane31, lane43_results, lane33_saved, lane33_report_text, lane31_source
    )
    after = files_read_for_audit(root)

    all_claim_ids = [claim["id"] for claim in lane42_audit["claims"]] + [
        claim["id"] for claim in lane43_audit["claims"]
    ]
    disputed_ids = lane42_audit["disputed_claims"] + lane43_audit["disputed_claims"]
    reproduced_count = sum(
        1
        for claim in lane42_audit["claims"] + lane43_audit["claims"]
        if claim["status"] == "reproduced"
    )
    all_reproduced = len(disputed_ids) == 0 and reproduced_count == len(all_claim_ids)

    return {
        "schema_version": AUDIT_SCHEMA_VERSION,
        "ruleset_version": AUDIT_RULESET_VERSION,
        "auditor": "lane45-independent-audit",
        "synthetic_only": True,
        "research_only": True,
        "real_oos_edge_claimed": False,
        "no_go_live_proposed": True,
        "holdout_window": {"start": HOLDOUT_START, "end": HOLDOUT_END},
        "synthetic_date_limit_used": SYNTHETIC_DATE_LIMIT,
        "sources": source_status,
        "files_read_sha256": before["files"],
        "files_missing": before["missing"],
        "summary": {
            "overall_status": "ALL_REPRODUCED" if all_reproduced else "DISPUTED",
            "claims_total": len(all_claim_ids),
            "claims_reproduced": reproduced_count,
            "claims_disputed": len(disputed_ids),
            "disputed_claims": disputed_ids,
            "lane42_claims_total": len(lane42_audit["claims"]),
            "lane42_claims_reproduced": sum(
                1
                for claim in lane42_audit["claims"]
                if claim["status"] == "reproduced"
            ),
            "lane43_claims_total": len(lane43_audit["claims"]),
            "lane43_claims_reproduced": sum(
                1
                for claim in lane43_audit["claims"]
                if claim["status"] == "reproduced"
            ),
            "source_files_unchanged_during_audit": before == after,
            "sources_missing": source_status["sources_missing"],
            "no_daex247_files_read": True,
        },
        "lane42_audit": lane42_audit,
        "lane43_audit": lane43_audit,
        "claim_index": {
            claim["id"]: {
                "status": claim["status"],
                "description": claim["description"],
            }
            for claim in lane42_audit["claims"] + lane43_audit["claims"]
        },
        "epistemic_notes": {
            "verified": "Deterministic recomputation on synthetic inputs against files on disk.",
            "hypothesized": [
                "Lane 31/33/42/43 profiles, probabilities, quotes, fees, markups, penalties, caps, floors and penalties are synthetic policy assumptions.",
                "No real venue behavior, fill quality, profitability or out-of-sample edge is validated.",
                "No proposition to go live; research-only audit.",
            ],
        },
    }


def _main() -> None:  # pragma: no cover - CLI helper
    parser = argparse.ArgumentParser(description="Lane 45 independent audit")
    parser.add_argument(
        "--write-results",
        action="store_true",
        help="write audit_results.json next to this module",
    )
    args = parser.parse_args()
    results = build_audit_results()
    if args.write_results:
        out_path = Path(__file__).with_name("audit_results.json")
        text = json.dumps(results, indent=2, sort_keys=False, allow_nan=False) + "\n"
        out_path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out_path} ({len(text.encode('utf-8'))} bytes)")
    else:
        print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":  # pragma: no cover
    _main()
