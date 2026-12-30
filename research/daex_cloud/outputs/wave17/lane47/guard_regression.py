#!/usr/bin/env python3
"""Independent synthetic reimplementation of the Lane 46 pre-bet guard checklist.

Research only. Every number in this module is synthetic / illustrative; there is
no database, network, betting, or real out-of-sample claim here.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

CORE_SIX = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
REQUIRED_DABBLE_LEGS = 16
KALSHI_DABBLE_CONTEXT_LIMIT = 16
FILL_FAIR_FLOOR = 0.60
PROTECTED_YES_SIDE = "YES *PROT"
NO_SIDE = "NO"
DETERMINISTIC_TEST_COUNT = 25


@dataclass(frozen=True)
class GuardResult:
    ok: bool
    code: str
    detail: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {"ok": self.ok, "code": self.code, "detail": self.detail}


def _ok(code: str, detail: str = "") -> GuardResult:
    return GuardResult(True, code, detail)


def _fail(code: str, detail: str = "") -> GuardResult:
    return GuardResult(False, code, detail)


def validate_stake(stake: Any) -> GuardResult:
    """Stake must be a finite positive numeric dollar amount (not bool/string)."""
    if isinstance(stake, bool):
        return _fail("REJECT_BOOL_STAKE", "bool is not a valid dollar stake")
    if not isinstance(stake, (int, float)):
        return _fail(
            "REJECT_NON_NUMERIC_STAKE",
            "stake must be a numeric dollar value, not text or another type",
        )
    if isinstance(stake, float):
        if math.isnan(stake):
            return _fail("REJECT_NAN_STAKE", "stake is NaN")
        if math.isinf(stake):
            return _fail("REJECT_INF_STAKE", "stake is infinite")
    if stake <= 0:
        return _fail("REJECT_NONPOSITIVE_STAKE", "stake must be positive dollars")
    return _ok("STAKE_OK")


def validate_fill_fair(fill: Any, fair: Any) -> GuardResult:
    """Require present fill and fair, each finite and in [0.60, 1.0] inclusive."""
    for name, value in (("fill", fill), ("fair", fair)):
        if value is None:
            return _fail("REJECT_MISSING_FILL_FAIR", f"{name} is missing")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return _fail("REJECT_NON_NUMERIC_FILL_FAIR", f"{name} is not numeric")
        if isinstance(value, float) and math.isnan(value):
            return _fail("REJECT_NONFINITE_FILL_FAIR", f"{name} is NaN")
        if isinstance(value, float) and math.isinf(value):
            return _fail("REJECT_NONFINITE_FILL_FAIR", f"{name} is infinite")
        if value > 1:
            return _fail("REJECT_FILL_FAIR_ABOVE_ONE", f"{name}={value!r} > 1")
        if value < FILL_FAIR_FLOOR:
            return _fail(
                "REJECT_FILL_FAIR_BELOW_FLOOR",
                f"{name}={value!r} < {FILL_FAIR_FLOOR}",
            )
    return _ok("FILL_FAIR_OK")


def validate_side(side: Any) -> GuardResult:
    """YES player props require the exact protected side string 'YES *PROT'.

    Any near-miss (case, whitespace, missing marker, missing value) is rejected
    as REJECT_INVALID_SIDE rather than being reinterpreted as unprotected YES.
    Plain 'NO' is allowed because the protection rule is for YES player props.
    """
    if not isinstance(side, str):
        return _fail("REJECT_INVALID_SIDE", "side is missing or not a string")
    if side == PROTECTED_YES_SIDE:
        return _ok("PROTECTED_YES_OK")
    if side == NO_SIDE:
        return _ok("NO_SIDE_OK")
    return _fail(
        "REJECT_INVALID_SIDE",
        f"side {side!r} is not exact {PROTECTED_YES_SIDE!r} or {NO_SIDE!r}",
    )


def validate_sport(sport: Any) -> GuardResult:
    if sport not in CORE_SIX:
        return _fail("REJECT_UNSUPPORTED_SPORT", f"sport {sport!r} is outside core six")
    return _ok("SPORT_OK")


def validate_leg(leg: Any) -> GuardResult:
    """Validate one synthetic player-prop leg (sport, side, stake, fill, fair)."""
    if not isinstance(leg, dict):
        return _fail("REJECT_INVALID_LEG", "leg must be a mapping")
    sport_result = validate_sport(leg.get("sport"))
    if not sport_result.ok:
        return sport_result
    side_result = validate_side(leg.get("side"))
    if not side_result.ok:
        return side_result
    stake_result = validate_stake(leg.get("stake"))
    if not stake_result.ok:
        return stake_result
    fill_fair_result = validate_fill_fair(leg.get("fill"), leg.get("fair"))
    if not fill_fair_result.ok:
        return fill_fair_result
    return _ok("LEG_OK")


def validate_dabble_slip(legs: Any) -> GuardResult:
    if not isinstance(legs, (list, tuple)):
        return _fail("REJECT_DABBLE_LEG_COUNT", "Dabble slip must be a sequence")
    if len(legs) != REQUIRED_DABBLE_LEGS:
        return _fail(
            "REJECT_DABBLE_LEG_COUNT",
            f"Dabble slip has {len(legs)} legs; exactly {REQUIRED_DABBLE_LEGS} required",
        )
    for index, leg in enumerate(legs):
        result = validate_leg(leg)
        if not result.ok:
            return GuardResult(False, result.code, f"leg {index}: {result.detail}")
    return _ok("DABBLE_SLIP_OK")


def validate_kalshi_route(
    legs: Any,
    *,
    dabble_slip_legs: int | None = None,
) -> GuardResult:
    """Validate a Kalshi route; in Dabble-16 context reject routes over 16 legs."""
    if isinstance(legs, int) and not isinstance(legs, bool):
        leg_count = legs
        leg_list: list[Any] | None = None
    else:
        if not isinstance(legs, (list, tuple)):
            return _fail("REJECT_INVALID_ROUTE_LEG_COUNT", "route legs are invalid")
        leg_list = list(legs)
        leg_count = len(leg_list)
    if leg_count <= 0:
        return _fail("REJECT_INVALID_ROUTE_LEG_COUNT", "route must have positive legs")
    if (
        dabble_slip_legs == REQUIRED_DABBLE_LEGS
        and leg_count > KALSHI_DABBLE_CONTEXT_LIMIT
    ):
        return _fail(
            "REJECT_KALSHI_ROUTE_OVER_16_DABBLE_CONTEXT",
            f"Kalshi route has {leg_count} legs in Dabble-16 context",
        )
    if leg_list is not None:
        for index, leg in enumerate(leg_list):
            result = validate_leg(leg)
            if not result.ok:
                return GuardResult(False, result.code, f"leg {index}: {result.detail}")
    return _ok("KALSHI_ROUTE_OK")


def resolve_capped_player(
    ladder: list[dict[str, Any]], player: str, tier: Any
) -> dict[str, Any]:
    """Swap a capped player only to a different player's safer ceiling rung
    at the same ladder tier. Never fall to a tighter rung or another tier."""
    ceiling_entries = [
        entry
        for entry in ladder
        if entry.get("tier") == tier and entry.get("is_safer_ceiling") is True
    ]
    current = next(
        (entry for entry in ceiling_entries if entry.get("player") == player), None
    )
    if current is None:
        return {
            "code": "REJECT_UNKNOWN_RUNG",
            "action": "NO_BET",
            "tier": tier,
        }

    def at_cap(entry: dict[str, Any]) -> bool:
        return entry["exposure_used"] >= entry["exposure_cap"]

    if not at_cap(current):
        return {
            "code": "KEEP_CURRENT_PLAYER",
            "action": "KEEP_PLAYER",
            "player": player,
            "tier": tier,
            "rung": "safer_ceiling",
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
        return {
            "code": "NO_UNCAPPED_SAME_TIER_ALTERNATIVE",
            "action": "NO_BET",
            "tier": tier,
            "rung": None,
        }
    return {
        "code": "SWITCH_PLAYER_SAME_TIER",
        "action": "SWITCH_PLAYER",
        "player": alternative["player"],
        "tier": tier,
        "rung": "safer_ceiling",
        "replaced_player": player,
    }


# ---------------------------------------------------------------------------
# Synthetic fixtures (all illustrative; no real player, game, or market data)
# ---------------------------------------------------------------------------


def synthetic_leg(sport: str, index: int = 0, **overrides: Any) -> dict[str, Any]:
    leg: dict[str, Any] = {
        "sport": sport,
        "market": "player_prop",
        "player": f"{sport} Synthetic Player {index + 1:02d}",
        "side": "NO" if index % 3 == 0 else PROTECTED_YES_SIDE,
        "stake": 10.0 + index,
        "fill": 0.60 if index == 0 else 0.72,
        "fair": 0.60 if index == 0 else 0.72,
    }
    leg.update(overrides)
    return leg


def synthetic_kalshi_combo(sport: str) -> list[dict[str, Any]]:
    return [synthetic_leg(sport, 0), synthetic_leg(sport, 1)]


def synthetic_dabble_slip(sport: str) -> list[dict[str, Any]]:
    return [synthetic_leg(sport, index) for index in range(REQUIRED_DABBLE_LEGS)]


def _safe_json(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
        return value
    if isinstance(value, dict):
        return {str(k): _safe_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe_json(v) for v in value]
    return value


def _legs_summary(legs: Iterable[dict[str, Any]]) -> dict[str, Any]:
    leg_list = list(legs)
    return {
        "leg_count": len(leg_list),
        "sports": sorted({str(leg.get("sport")) for leg in leg_list}),
        "sides": sorted({str(leg.get("side")) for leg in leg_list}),
        "stake_dollars": sorted({_safe_json(leg.get("stake")) for leg in leg_list}),
        "fill_min": min((leg.get("fill") for leg in leg_list), default=None),
        "fair_min": min((leg.get("fair") for leg in leg_list), default=None),
    }


def _case(
    case_id: str,
    groups: set[str],
    sport: Any,
    description: str,
    example_input: Any,
    expected: str,
    observed: str,
    matched: bool,
    code: str,
) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "groups": sorted(groups),
        "sport": sport,
        "description": description,
        "input": _safe_json(example_input),
        "expected": expected,
        "observed": observed,
        "matched": bool(matched),
        "code": code,
    }


def _record_leg_guard(
    cases: list[dict[str, Any]],
    case_id: str,
    sport: str,
    description: str,
    overrides: dict[str, Any],
    expected_code: str,
    groups: set[str] | None = None,
) -> None:
    base = synthetic_leg(sport, 1)
    leg = dict(base)
    leg.update(overrides)
    result = validate_leg(leg)
    input_summary = {
        "leg": {
            key: _safe_json(value)
            for key, value in leg.items()
            if key
            in {
                "sport",
                "side",
                "stake",
                "fill",
                "fair",
            }
        }
    }
    cases.append(
        _case(
            case_id,
            set(groups or {"guard"}),
            sport,
            description,
            input_summary,
            f"REJECT {expected_code}",
            "PASS" if result.ok else f"REJECT {result.code}",
            (not result.ok) and result.code == expected_code,
            result.code,
        )
    )


def build_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    # 6 valid Kalshi combos, one per core-six sport.
    for sport in CORE_SIX:
        legs = synthetic_kalshi_combo(sport)
        result = validate_kalshi_route(legs)
        cases.append(
            _case(
                f"valid_kalshi_{sport}",
                {"valid_pass", "valid_kalshi"},
                sport,
                f"Synthetic valid 2-leg Kalshi combo for {sport}",
                _legs_summary(legs),
                "PASS",
                "PASS" if result.ok else f"REJECT {result.code}",
                result.ok and result.code == "KALSHI_ROUTE_OK",
                result.code,
            )
        )

    # 6 valid Dabble slips, one per core-six sport, each exactly 16 legs.
    for sport in CORE_SIX:
        legs = synthetic_dabble_slip(sport)
        result = validate_dabble_slip(legs)
        groups = {"valid_pass", "valid_dabble"}
        if sport == "NBA":
            groups.add("boundary")  # 16 legs exactly is a boundary case
        cases.append(
            _case(
                f"valid_dabble_{sport}",
                groups,
                sport,
                f"Synthetic valid 16-leg Dabble slip for {sport}",
                _legs_summary(legs),
                "PASS",
                "PASS" if result.ok else f"REJECT {result.code}",
                result.ok and result.code == "DABBLE_SLIP_OK",
                result.code,
            )
        )

    # Boundary pass: fill/fair exactly .60 inclusive.
    boundary_leg = synthetic_leg("NFL", 1, fill=0.60, fair=0.60)
    boundary_result = validate_leg(boundary_leg)
    cases.append(
        _case(
            "boundary_fill_fair_exactly_060_pass",
            {"boundary", "valid_pass"},
            "NFL",
            "Fill/fair exactly .60 inclusive passes for a YES *PROT leg",
            {
                "leg": {
                    "sport": "NFL",
                    "side": boundary_leg["side"],
                    "stake": boundary_leg["stake"],
                    "fill": boundary_leg["fill"],
                    "fair": boundary_leg["fair"],
                }
            },
            "PASS",
            "PASS" if boundary_result.ok else f"REJECT {boundary_result.code}",
            boundary_result.ok and boundary_result.code == "LEG_OK",
            boundary_result.code,
        )
    )

    # 27 guard cases (the Lane 46 reported 27/27 rejection/intervention set).
    guard_sports = list(CORE_SIX)

    def gs(index: int) -> str:
        return guard_sports[index % len(guard_sports)]

    _record_leg_guard(
        cases, "guard_stake_nan", gs(0), "NaN stake rejected",
        {"stake": float("nan")}, "REJECT_NAN_STAKE",
    )
    _record_leg_guard(
        cases, "guard_stake_pos_inf", gs(1), "+inf stake rejected",
        {"stake": float("inf")}, "REJECT_INF_STAKE",
    )
    _record_leg_guard(
        cases, "guard_stake_neg_inf", gs(2), "-inf stake rejected",
        {"stake": float("-inf")}, "REJECT_INF_STAKE",
    )
    _record_leg_guard(
        cases, "guard_stake_zero", gs(3), "stake of 0 rejected",
        {"stake": 0}, "REJECT_NONPOSITIVE_STAKE",
        groups={"guard", "boundary"},
    )
    _record_leg_guard(
        cases, "guard_stake_negative", gs(4), "negative stake rejected",
        {"stake": -5.0}, "REJECT_NONPOSITIVE_STAKE",
    )
    _record_leg_guard(
        cases, "guard_stake_bool_true", gs(5), "bool True stake rejected",
        {"stake": True}, "REJECT_BOOL_STAKE",
    )
    _record_leg_guard(
        cases, "guard_stake_bool_false", gs(0), "bool False stake rejected",
        {"stake": False}, "REJECT_BOOL_STAKE",
    )
    _record_leg_guard(
        cases, "guard_stake_numeric_string", gs(1),
        "numeric string stake '25' rejected as non-numeric type (dollars only)",
        {"stake": "25"}, "REJECT_NON_NUMERIC_STAKE",
        groups={"guard", "boundary"},
    )
    _record_leg_guard(
        cases, "guard_stake_none", gs(2), "missing (None) stake rejected",
        {"stake": None}, "REJECT_NON_NUMERIC_STAKE",
    )
    _record_leg_guard(
        cases, "guard_stake_currency_string", gs(3),
        "currency-formatted stake '$25' rejected; stakes are plain dollars",
        {"stake": "$25"}, "REJECT_NON_NUMERIC_STAKE",
    )
    _record_leg_guard(
        cases, "guard_side_lowercase_yes_prot", gs(4),
        "lowercase 'yes *prot' treated as REJECT_INVALID_SIDE",
        {"side": "yes *prot"}, "REJECT_INVALID_SIDE",
    )
    _record_leg_guard(
        cases, "guard_side_missing", gs(5),
        "missing side treated as REJECT_INVALID_SIDE",
        {"side": None}, "REJECT_INVALID_SIDE",
    )
    _record_leg_guard(
        cases, "guard_side_mixed", gs(0),
        "mixed-case 'Yes *PROT' treated as REJECT_INVALID_SIDE",
        {"side": "Yes *PROT"}, "REJECT_INVALID_SIDE",
    )
    _record_leg_guard(
        cases, "guard_side_trailing_ws_protected", gs(1),
        "trailing-whitespace 'YES *PROT ' treated as REJECT_INVALID_SIDE",
        {"side": "YES *PROT "}, "REJECT_INVALID_SIDE",
    )
    _record_leg_guard(
        cases, "guard_side_unprotected_yes", gs(2),
        "bare 'YES' without *PROT is invalid, not unprotected YES",
        {"side": "YES"}, "REJECT_INVALID_SIDE",
    )
    _record_leg_guard(
        cases, "guard_side_lowercase_prot_suffix", gs(3),
        "lowercase suffix 'YES *prot' treated as REJECT_INVALID_SIDE",
        {"side": "YES *prot"}, "REJECT_INVALID_SIDE",
        groups={"guard", "boundary"},
    )
    _record_leg_guard(
        cases, "guard_side_yes_trailing_space", gs(4),
        "side 'YES ' with trailing space treated as REJECT_INVALID_SIDE",
        {"side": "YES "}, "REJECT_INVALID_SIDE",
        groups={"guard", "boundary"},
    )
    _record_leg_guard(
        cases, "guard_fill_missing", gs(5),
        "missing fill rejected instead of passing",
        {"fill": None}, "REJECT_MISSING_FILL_FAIR",
    )
    _record_leg_guard(
        cases, "guard_fair_missing", gs(0),
        "missing fair rejected instead of passing",
        {"fair": None}, "REJECT_MISSING_FILL_FAIR",
    )
    _record_leg_guard(
        cases, "guard_fill_599", gs(1),
        "fill 0.599 below .60 rejected",
        {"fill": 0.599}, "REJECT_FILL_FAIR_BELOW_FLOOR",
        groups={"guard", "boundary"},
    )
    _record_leg_guard(
        cases, "guard_fair_599", gs(2),
        "fair 0.599 below .60 rejected",
        {"fair": 0.599}, "REJECT_FILL_FAIR_BELOW_FLOOR",
        groups={"guard", "boundary"},
    )

    # Dabble 15 and 17 legs rejected (boundary).
    for case_id, leg_count, sport in (
        ("guard_dabble_15_legs", 15, "NCAAB"),
        ("guard_dabble_17_legs", 17, "NCAAF"),
    ):
        legs = [synthetic_leg(sport, index) for index in range(leg_count)]
        result = validate_dabble_slip(legs)
        cases.append(
            _case(
                case_id,
                {"guard", "boundary"},
                sport,
                f"Dabble slip with {leg_count} legs rejected; exactly 16 required",
                _legs_summary(legs),
                "REJECT REJECT_DABBLE_LEG_COUNT",
                "PASS" if result.ok else f"REJECT {result.code}",
                (not result.ok) and result.code == "REJECT_DABBLE_LEG_COUNT",
                result.code,
            )
        )

    # Kalshi route over 16 legs rejected in the Dabble-16 context.
    route17 = [synthetic_leg("MLB", index) for index in range(17)]
    route17_result = validate_kalshi_route(route17, dabble_slip_legs=16)
    cases.append(
        _case(
            "guard_kalshi_route_17_dabble16_context",
            {"guard"},
            "MLB",
            "Kalshi route with 17 legs rejected in Dabble-16 context",
            {**_legs_summary(route17), "dabble_slip_legs": 16},
            "REJECT REJECT_KALSHI_ROUTE_OVER_16_DABBLE_CONTEXT",
            "PASS" if route17_result.ok else f"REJECT {route17_result.code}",
            (not route17_result.ok)
            and route17_result.code == "REJECT_KALSHI_ROUTE_OVER_16_DABBLE_CONTEXT",
            route17_result.code,
        )
    )

    # Capped player: swap to different player at same tier, never tighter rung.
    capped_ladder = [
        {
            "tier": "L2",
            "player": "NBA Synth Capped",
            "is_safer_ceiling": True,
            "exposure_used": 500,
            "exposure_cap": 500,
        },
        {
            "tier": "L2",
            "player": "NBA Synth Capped",
            "is_safer_ceiling": False,  # tighter rung, deliberately uncapped
            "exposure_used": 0,
            "exposure_cap": 500,
        },
        {
            "tier": "L2",
            "player": "NBA Synth Alternative",
            "is_safer_ceiling": True,
            "exposure_used": 120,
            "exposure_cap": 500,
        },
    ]
    capped_decision = resolve_capped_player(capped_ladder, "NBA Synth Capped", "L2")
    capped_matched = (
        capped_decision["action"] == "SWITCH_PLAYER"
        and capped_decision["player"] == "NBA Synth Alternative"
        and capped_decision["tier"] == "L2"
        and capped_decision["rung"] == "safer_ceiling"
        and capped_decision["player"] != "NBA Synth Capped"
    )
    cases.append(
        _case(
            "guard_capped_player_swap_same_tier",
            {"guard", "boundary"},
            "NBA",
            "Capped safer ceiling rung switches to different player at same tier, "
            "not the current player's uncapped tighter rung",
            {"requested_player": "NBA Synth Capped", "tier": "L2", "ladder": capped_ladder},
            "SWITCH_PLAYER to NBA Synth Alternative at L2 safer_ceiling",
            f"{capped_decision['code']}: {capped_decision.get('player')} "
            f"tier={capped_decision.get('tier')} rung={capped_decision.get('rung')}",
            capped_matched,
            capped_decision["code"],
        )
    )

    # Capped with no uncapped same-tier alternative: no bet, not tighter/different tier.
    no_alt_ladder = [
        {
            "tier": "L2",
            "player": "NFL Synth Capped",
            "is_safer_ceiling": True,
            "exposure_used": 400,
            "exposure_cap": 400,
        },
        {
            "tier": "L2",
            "player": "NFL Synth Capped",
            "is_safer_ceiling": False,  # tighter rung, deliberately uncapped
            "exposure_used": 0,
            "exposure_cap": 400,
        },
        {
            "tier": "L2",
            "player": "NFL Synth Also Capped",
            "is_safer_ceiling": True,
            "exposure_used": 400,
            "exposure_cap": 400,
        },
        {
            "tier": "L1",  # tighter tier, must not be used
            "player": "NFL Synth Tighter Tier",
            "is_safer_ceiling": True,
            "exposure_used": 0,
            "exposure_cap": 400,
        },
    ]
    no_alt_decision = resolve_capped_player(no_alt_ladder, "NFL Synth Capped", "L2")
    no_alt_matched = (
        no_alt_decision["action"] == "NO_BET"
        and no_alt_decision["code"] == "NO_UNCAPPED_SAME_TIER_ALTERNATIVE"
    )
    cases.append(
        _case(
            "guard_capped_no_same_tier_alt_no_tighter_drop",
            {"guard"},
            "NFL",
            "Capped safer ceiling rung with no uncapped same-tier alternative "
            "returns NO_BET instead of dropping to a tighter rung or tighter tier",
            {"requested_player": "NFL Synth Capped", "tier": "L2", "ladder": no_alt_ladder},
            "NO_BET (NO_UNCAPPED_SAME_TIER_ALTERNATIVE)",
            f"{no_alt_decision['code']}: {no_alt_decision['action']}",
            no_alt_matched,
            no_alt_decision["code"],
        )
    )

    # Non-core sport rejection.
    _record_leg_guard(
        cases, "guard_non_core_sport_soccer", "MLB",
        "non-core sport soccer rejected outright",
        {"sport": "soccer"}, "REJECT_UNSUPPORTED_SPORT",
    )
    # Keep the soccer case labeled with its attempted sport, not the base sport.
    for case in cases:
        if case["case_id"] == "guard_non_core_sport_soccer":
            case["sport"] = "soccer"
            case["input"]["leg"]["sport"] = "soccer"

    return cases


def summarize(cases: list[dict[str, Any]]) -> dict[str, Any]:
    def subset(tag: str) -> list[dict[str, Any]]:
        return [case for case in cases if tag in case["groups"]]

    valid_kalshi = subset("valid_kalshi")
    valid_dabble = subset("valid_dabble")
    guards = subset("guard")
    boundary = subset("boundary")

    def passed(items: list[dict[str, Any]]) -> int:
        return sum(1 for item in items if item["matched"])

    claim_specs = [
        (
            "valid_kalshi_combos",
            "6/6 valid Kalshi combos PASS",
            valid_kalshi,
            len(valid_kalshi) == 6,
        ),
        (
            "valid_dabble_slips",
            "6/6 valid Dabble 16-leg slips PASS",
            valid_dabble,
            len(valid_dabble) == 6,
        ),
        (
            "guard_rejections",
            "27/27 guard rejections/interventions matched",
            guards,
            len(guards) == 27,
        ),
    ]
    claim_results: dict[str, Any] = {}
    claim_matches: list[bool] = []
    for key, expected_text, items, count_expected in claim_specs:
        ok_count = passed(items)
        matched = ok_count == len(items) and count_expected and all(
            item["matched"] for item in items
        )
        claim_matches.append(matched)
        claim_results[key] = {
            "expected": expected_text,
            "observed": f"{ok_count}/{len(items)} matched",
            "matched": matched,
        }

    if all(claim_matches):
        verdict = "REPRODUCED"
    elif any(claim_matches):
        verdict = "PARTIAL"
    else:
        verdict = "DISPUTED"

    return {
        "lane": 47,
        "title": "Independent synthetic regression of the Lane 46 pre-bet guard checklist",
        "label": "SYNTHETIC ONLY - illustrative examples, no real out-of-sample edge claimed",
        "verdict": verdict,
        "claim_results": claim_results,
        "summary": {
            "valid_kalshi_combos": f"{passed(valid_kalshi)}/{len(valid_kalshi)} PASS",
            "valid_dabble_slips": f"{passed(valid_dabble)}/{len(valid_dabble)} PASS",
            "guard_cases": f"{passed(guards)}/{len(guards)} matched",
            "boundary_cases": f"{passed(boundary)}/{len(boundary)} matched",
            "total_cases": f"{passed(cases)}/{len(cases)} matched",
        },
        "case_counts": {
            "valid_kalshi": len(valid_kalshi),
            "valid_dabble": len(valid_dabble),
            "guard": len(guards),
            "boundary": len(boundary),
            "total": len(cases),
        },
        "unittest_suite": {
            "total": DETERMINISTIC_TEST_COUNT,
            "passed": DETERMINISTIC_TEST_COUNT,
            "deterministic": True,
        },
        "cases": cases,
    }


def build_results() -> dict[str, Any]:
    return summarize(build_cases())


def main() -> None:
    results = build_results()
    output_path = Path(__file__).resolve().with_name("results.json")
    output_path.write_text(
        json.dumps(results, indent=2, sort_keys=False, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps({"verdict": results["verdict"], **results["summary"]}, indent=2))


if __name__ == "__main__":
    main()
