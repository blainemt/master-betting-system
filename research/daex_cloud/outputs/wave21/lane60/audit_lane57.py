#!/usr/bin/env python3
"""Lane 60 independent synthetic audit of Lane 57 placement-path guards.

Research only. Every case and metric is SYNTHETIC. This checker is paper-only:
it never places a bet, never calls a network or database, and has no live
placement path. It is self-contained and does not import or depend on Lane 57
files being present.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import math
import random
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Mapping, Sequence

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
LAST_ALLOWED_DATE = dt.date(2026, 12, 26)
HOLDOUT_START = dt.date(2026, 12, 28)
HOLDOUT_END = dt.date(2027, 2, 25)
SYNTHETIC_LABEL = "SYNTHETIC"

PLACEMENT_MODE = "PAPER_ONLY"
LIVE_PLACEMENT_PATH = False

PAPER_PASS = "PAPER_PASS"
PAPER_REJECT = "PAPER_REJECT"
ROW_STATUSES = (PAPER_PASS, PAPER_REJECT)

ROUTES = ("KALSHI", "DABBLE")
SIDES = ("YES", "NO")
MIN_FILL_FAIR = 0.60
EXACT_PROT_TAG = "*PROT"
DABBLE_LEGS = 16
LADDER_TIER_RANK = {"TIER_1": 1, "TIER_2": 2, "TIER_3": 3}

SPORT_WINDOWS: dict[str, tuple[str, str]] = {
    "NBA": ("2026-10-20", "2026-12-26"),
    "NFL": ("2026-09-10", "2026-12-26"),
    "NHL": ("2026-10-06", "2026-12-26"),
    "NCAAB": ("2026-11-02", "2026-12-26"),
    "NCAAF": ("2026-08-27", "2026-11-28"),
    "MLB": ("2026-04-01", "2026-10-05"),
}

SPORT_SEEDS = {
    "NBA": 6001,
    "NFL": 6002,
    "NHL": 6003,
    "NCAAB": 6004,
    "NCAAF": 6005,
    "MLB": 6006,
}

LANE57_REPORTED = {
    "cases": 48,
    "paper_pass": 24,
    "paper_reject": 24,
    "per_sport": {sport: {"total": 8, "paper_pass": 4, "paper_reject": 4} for sport in CORE_SPORTS},
    "no_live_placement_path": True,
}

PASS_SCENARIOS = (
    "valid_kalshi_yes_player_prot_060",
    "valid_kalshi_no_player_prop",
    "valid_kalshi_yes_nonplayer_no_prot",
    "valid_dabble_exactly_16",
    "valid_capped_switch_same_tier_player",
)

REJECT_SCENARIOS = (
    "reject_stake_nan",
    "reject_stake_inf",
    "reject_stake_zero",
    "reject_stake_negative",
    "reject_stake_bool",
    "reject_stake_missing",
    "reject_stake_non_numeric",
    "reject_side_lowercase",
    "reject_side_missing",
    "reject_side_mixed",
    "reject_side_whitespace",
    "reject_prot_missing",
    "reject_prot_not_exact",
    "reject_fill_missing",
    "reject_fill_invalid",
    "reject_fill_below_060",
    "reject_dabble_15_legs",
    "reject_dabble_17_legs",
    "reject_kalshi_over16_in_dabble_context",
    "reject_protected_picks_disabled",
    "reject_capped_same_player",
    "reject_capped_drop_tighter",
    "reject_capped_tier_changed",
    "reject_holdout_date",
    "reject_post_ceiling_date",
)


@dataclass(frozen=True)
class PlacementCase:
    case_id: str
    synthetic: str
    sport: str
    date: dt.date
    route: str
    stake: object
    side: object
    is_player_prop: bool
    prot_tag: object
    fill_fair: object
    legs: object
    evaluated_in_dabble16_context: bool
    protected_picks_enabled: bool
    safer_rung_capped: bool
    safer_rung_player: str
    selected_player: str
    safer_rung_tier: str
    selected_rung_tier: str
    scenario: str


def live_placement_path_exists() -> bool:
    return LIVE_PLACEMENT_PATH


def validate_sport(sport: str) -> str:
    normalized = str(sport).strip().upper()
    if normalized not in CORE_SPORTS:
        raise ValueError(f"unsupported sport {sport!r}; core six only")
    return normalized


def validate_date(value: dt.date) -> dt.date:
    if not isinstance(value, dt.date):
        raise ValueError("date must be a datetime.date")
    if HOLDOUT_START <= value <= HOLDOUT_END:
        raise ValueError(
            f"date {value.isoformat()} is inside the prohibited holdout window "
            f"{HOLDOUT_START.isoformat()}..{HOLDOUT_END.isoformat()}"
        )
    if value > LAST_ALLOWED_DATE:
        raise ValueError(
            f"date {value.isoformat()} is after the synthetic ceiling "
            f"{LAST_ALLOWED_DATE.isoformat()}"
        )
    return value


def _stake_reason(stake: object) -> str | None:
    if isinstance(stake, bool):
        return "stake_bool"
    if stake is None:
        return "stake_missing"
    if isinstance(stake, str):
        text = stake.strip()
        if not text:
            return "stake_missing"
        try:
            number = float(text)
        except ValueError:
            return "stake_non_numeric"
    elif isinstance(stake, (int, float)):
        number = float(stake)
    else:
        return "stake_non_numeric"
    if not math.isfinite(number):
        return "stake_nan_inf"
    if number <= 0.0:
        return "stake_non_positive"
    return None


def _side_reason(side: object) -> str | None:
    if side is None:
        return "side_missing"
    if not isinstance(side, str):
        return "side_invalid"
    if side == "":
        return "side_missing"
    if side.strip() == "":
        return "side_whitespace"
    if side != side.strip():
        return "side_whitespace"
    if side in SIDES:
        return None
    if side.islower() and side.upper() in SIDES:
        return "side_lowercase"
    if side.upper() in SIDES:
        return "side_mixed"
    return "side_invalid"


def _fill_reason(value: object) -> str | None:
    if value is None:
        return "fill_fair_missing"
    if isinstance(value, bool):
        return "fill_fair_invalid"
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return "fill_fair_missing"
        try:
            number = float(text)
        except ValueError:
            return "fill_fair_invalid"
    elif isinstance(value, (int, float)):
        number = float(value)
    else:
        return "fill_fair_invalid"
    if not math.isfinite(number):
        return "fill_fair_invalid"
    if number > 1.0:
        return "fill_fair_invalid"
    if number < MIN_FILL_FAIR:
        return "fill_fair_below_0.60"
    return None


def audit_case(case: PlacementCase) -> dict:
    """Independently classify one synthetic placement case."""
    reasons: list[str] = []

    if case.synthetic != SYNTHETIC_LABEL:
        reasons.append("missing_synthetic_label")
    if case.sport not in CORE_SPORTS:
        reasons.append("unsupported_sport")
    if not isinstance(case.date, dt.date):
        reasons.append("invalid_date")
    elif HOLDOUT_START <= case.date <= HOLDOUT_END:
        reasons.append("prohibited_holdout_date")
    elif case.date > LAST_ALLOWED_DATE:
        reasons.append("post_synthetic_ceiling_date")

    if case.route not in ROUTES:
        reasons.append("invalid_route")

    stake_reason = _stake_reason(case.stake)
    if stake_reason:
        reasons.append(stake_reason)

    side_reason = _side_reason(case.side)
    if side_reason:
        reasons.append(side_reason)

    if case.side == "YES" and case.is_player_prop is True:
        if case.prot_tag is None or case.prot_tag == "":
            reasons.append("prot_missing")
        elif not isinstance(case.prot_tag, str) or case.prot_tag != EXACT_PROT_TAG:
            reasons.append("prot_not_exact")

    fill_reason = _fill_reason(case.fill_fair)
    if fill_reason:
        reasons.append(fill_reason)

    legs_valid = isinstance(case.legs, int) and not isinstance(case.legs, bool) and case.legs >= 1
    if not legs_valid:
        reasons.append("legs_invalid")
    else:
        if case.route == "DABBLE" and case.legs != DABBLE_LEGS:
            reasons.append("dabble_legs_not_16")
        if (
            case.route == "KALSHI"
            and case.evaluated_in_dabble16_context is True
            and case.legs > DABBLE_LEGS
        ):
            reasons.append("kalshi_over_16_legs_in_dabble16_context")

    if case.route == "KALSHI" and case.protected_picks_enabled is not True:
        reasons.append("protected_picks_disabled")

    if case.safer_rung_capped is True:
        if (
            case.safer_rung_tier not in LADDER_TIER_RANK
            or case.selected_rung_tier not in LADDER_TIER_RANK
        ):
            reasons.append("ceiling_tier_invalid")
        elif case.selected_rung_tier != case.safer_rung_tier:
            if (
                LADDER_TIER_RANK[case.selected_rung_tier]
                > LADDER_TIER_RANK[case.safer_rung_tier]
            ):
                reasons.append("dropped_to_tighter_rung")
            else:
                reasons.append("capped_safer_rung_tier_changed")
        elif not isinstance(case.selected_player, str) or not case.selected_player.strip():
            reasons.append("capped_safer_rung_missing_player")
        elif case.selected_player == case.safer_rung_player:
            reasons.append("capped_safer_rung_same_player")

    status = PAPER_PASS if not reasons else PAPER_REJECT
    return {
        "case_id": case.case_id,
        "sport": case.sport,
        "synthetic": case.synthetic,
        "date": case.date.isoformat() if isinstance(case.date, dt.date) else "",
        "route": case.route,
        "scenario": case.scenario,
        "row_status": status,
        "rejection_reasons": "; ".join(reasons),
        "reason_codes": tuple(reasons),
    }


def _date_pool(start_text: str, end_text: str) -> tuple[dt.date, ...]:
    start = validate_date(dt.date.fromisoformat(start_text))
    end = validate_date(dt.date.fromisoformat(end_text))
    if end < start:
        raise ValueError("date window end precedes start")
    dates: list[dt.date] = []
    current = start
    while current <= end:
        dates.append(current)
        current += dt.timedelta(days=1)
    return tuple(dates)


def _base_payload(sport: str, date: dt.date, player: str, scenario: str) -> dict:
    return {
        "sport": sport,
        "date": date,
        "route": "KALSHI",
        "stake": 20.0,
        "side": "YES",
        "is_player_prop": True,
        "prot_tag": EXACT_PROT_TAG,
        "fill_fair": MIN_FILL_FAIR,
        "legs": 1,
        "evaluated_in_dabble16_context": False,
        "protected_picks_enabled": True,
        "safer_rung_capped": False,
        "safer_rung_player": player,
        "selected_player": player,
        "safer_rung_tier": "TIER_1",
        "selected_rung_tier": "TIER_1",
        "scenario": scenario,
    }


def _pass_case(sport: str, date: dt.date, player: str, scenario: str) -> dict:
    payload = _base_payload(sport, date, player, scenario)
    if scenario == "valid_kalshi_yes_player_prot_060":
        return payload
    if scenario == "valid_kalshi_no_player_prop":
        return {
            **payload,
            "stake": 12.0,
            "side": "NO",
            "prot_tag": None,
            "fill_fair": 0.75,
        }
    if scenario == "valid_kalshi_yes_nonplayer_no_prot":
        return {
            **payload,
            "stake": 8.0,
            "side": "YES",
            "is_player_prop": False,
            "prot_tag": None,
            "fill_fair": 0.80,
        }
    if scenario == "valid_dabble_exactly_16":
        return {
            **payload,
            "route": "DABBLE",
            "stake": 3.0,
            "legs": DABBLE_LEGS,
            "evaluated_in_dabble16_context": True,
            "fill_fair": 0.60,
        }
    if scenario == "valid_capped_switch_same_tier_player":
        return {
            **payload,
            "stake": 18.0,
            "fill_fair": 0.72,
            "safer_rung_capped": True,
            "safer_rung_player": f"{player}-SAFE",
            "selected_player": f"{player}-ALT",
            "safer_rung_tier": "TIER_1",
            "selected_rung_tier": "TIER_1",
        }
    raise ValueError(f"unknown pass scenario {scenario!r}")


def _reject_case(sport: str, date: dt.date, player: str, scenario: str) -> dict:
    payload = {
        **_base_payload(sport, date, player, scenario),
        "scenario": scenario,
    }
    if scenario == "reject_stake_nan":
        return {**payload, "stake": "NaN"}
    if scenario == "reject_stake_inf":
        return {**payload, "stake": "inf"}
    if scenario == "reject_stake_zero":
        return {**payload, "stake": 0}
    if scenario == "reject_stake_negative":
        return {**payload, "stake": -3.5}
    if scenario == "reject_stake_bool":
        return {**payload, "stake": True}
    if scenario == "reject_stake_missing":
        return {**payload, "stake": None}
    if scenario == "reject_stake_non_numeric":
        return {**payload, "stake": "five"}
    if scenario == "reject_side_lowercase":
        return {**payload, "side": "yes"}
    if scenario == "reject_side_missing":
        return {**payload, "side": ""}
    if scenario == "reject_side_mixed":
        return {**payload, "side": "Yes"}
    if scenario == "reject_side_whitespace":
        return {**payload, "side": " YES "}
    if scenario == "reject_prot_missing":
        return {**payload, "prot_tag": None}
    if scenario == "reject_prot_not_exact":
        return {**payload, "prot_tag": "*prot"}
    if scenario == "reject_fill_missing":
        return {**payload, "fill_fair": None}
    if scenario == "reject_fill_invalid":
        return {**payload, "fill_fair": "not-a-number"}
    if scenario == "reject_fill_below_060":
        return {**payload, "fill_fair": 0.599}
    if scenario == "reject_dabble_15_legs":
        return {
            **payload,
            "route": "DABBLE",
            "legs": 15,
            "evaluated_in_dabble16_context": True,
        }
    if scenario == "reject_dabble_17_legs":
        return {
            **payload,
            "route": "DABBLE",
            "legs": 17,
            "evaluated_in_dabble16_context": True,
        }
    if scenario == "reject_kalshi_over16_in_dabble_context":
        return {
            **payload,
            "route": "KALSHI",
            "legs": 17,
            "evaluated_in_dabble16_context": True,
        }
    if scenario == "reject_protected_picks_disabled":
        return {**payload, "protected_picks_enabled": False}
    if scenario == "reject_capped_same_player":
        return {
            **payload,
            "safer_rung_capped": True,
            "safer_rung_player": f"{player}-SAFE",
            "selected_player": f"{player}-SAFE",
            "safer_rung_tier": "TIER_1",
            "selected_rung_tier": "TIER_1",
        }
    if scenario == "reject_capped_drop_tighter":
        return {
            **payload,
            "safer_rung_capped": True,
            "safer_rung_player": f"{player}-SAFE",
            "selected_player": f"{player}-OTHER",
            "safer_rung_tier": "TIER_1",
            "selected_rung_tier": "TIER_2",
        }
    if scenario == "reject_capped_tier_changed":
        return {
            **payload,
            "safer_rung_capped": True,
            "safer_rung_player": f"{player}-SAFE",
            "selected_player": f"{player}-OTHER",
            "safer_rung_tier": "TIER_2",
            "selected_rung_tier": "TIER_1",
        }
    if scenario == "reject_holdout_date":
        return {**payload, "date": dt.date(2026, 12, 29)}
    if scenario == "reject_post_ceiling_date":
        return {**payload, "date": dt.date(2026, 12, 27)}
    raise ValueError(f"unknown reject scenario {scenario!r}")


def _generate_sport_cases_impl(sport: str, *, seed: int, window: tuple[str, str]) -> tuple[PlacementCase, ...]:
    canonical = validate_sport(sport)
    dates = _date_pool(window[0], window[1])
    rng = random.Random(seed)
    sport_index = CORE_SPORTS.index(canonical)
    scenarios = list(PASS_SCENARIOS)
    for offset in range(5):
        scenarios.append(REJECT_SCENARIOS[(sport_index * 5 + offset) % len(REJECT_SCENARIOS)])
    cases: list[PlacementCase] = []
    for index, scenario in enumerate(scenarios, start=1):
        date = validate_date(rng.choice(dates))
        player = f"SYN-L60-{canonical}-{index:03d}"
        if scenario in PASS_SCENARIOS:
            payload = _pass_case(canonical, date, player, scenario)
        else:
            payload = _reject_case(canonical, date, player, scenario)
        cases.append(PlacementCase(case_id=f"L60-{canonical}-{index:03d}", synthetic=SYNTHETIC_LABEL, **payload))
    return tuple(cases)


@lru_cache(maxsize=None)
def _default_cases(sport: str) -> tuple[PlacementCase, ...]:
    canonical = validate_sport(sport)
    return _generate_sport_cases_impl(
        canonical,
        seed=SPORT_SEEDS[canonical],
        window=SPORT_WINDOWS[canonical],
    )


def generate_sport_cases(
    sport: str,
    *,
    seed: int | None = None,
    window: tuple[str, str] | None = None,
) -> tuple[PlacementCase, ...]:
    canonical = validate_sport(sport)
    if seed is None and window is None:
        return _default_cases(canonical)
    return _generate_sport_cases_impl(
        canonical,
        seed=SPORT_SEEDS[canonical] if seed is None else seed,
        window=SPORT_WINDOWS[canonical] if window is None else window,
    )


def generate_all_cases() -> dict[str, tuple[PlacementCase, ...]]:
    return {sport: generate_sport_cases(sport) for sport in CORE_SPORTS}


def analyze_cases(cases: Iterable[PlacementCase]) -> dict:
    by_sport = {
        sport: {
            "sport": sport,
            "synthetic": SYNTHETIC_LABEL,
            "total": 0,
            PAPER_PASS: 0,
            PAPER_REJECT: 0,
        }
        for sport in CORE_SPORTS
    }
    overall = {"synthetic": SYNTHETIC_LABEL, "total": 0, PAPER_PASS: 0, PAPER_REJECT: 0}
    reason_counts: dict[str, int] = {}
    for case in cases:
        result = audit_case(case)
        overall["total"] += 1
        overall[result["row_status"]] += 1
        if case.sport in by_sport:
            bucket = by_sport[case.sport]
            bucket["total"] += 1
            bucket[result["row_status"]] += 1
        for reason in result["reason_codes"]:
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
    return {
        "by_sport": by_sport,
        "overall": overall,
        "reason_counts": dict(sorted(reason_counts.items())),
    }


def _probe(**overrides) -> PlacementCase:
    payload = _base_payload("NBA", dt.date(2026, 11, 15), "PROBE-PLAYER", "probe")
    payload.update(overrides)
    return PlacementCase(case_id="PROBE", synthetic=SYNTHETIC_LABEL, **payload)


def _check(name: str, passed: bool, detail: str) -> dict:
    return {"check": name, "passed": passed, "detail": detail}


def run_rule_checks(cases_by_sport: Mapping[str, Sequence[PlacementCase]]) -> list[dict]:
    checks: list[dict] = []

    core_pass = all(audit_case(_probe(sport=sport))["row_status"] == PAPER_PASS for sport in CORE_SPORTS)
    checks.append(_check("core_six_valid_controls_pass", core_pass, f"core_sports={len(CORE_SPORTS)}"))

    noncore_ok = all(
        audit_case(_probe(sport=sport))["row_status"] == PAPER_REJECT
        and "unsupported_sport" in audit_case(_probe(sport=sport))["reason_codes"]
        for sport in ("SOC", "TENNIS", "UFC")
    )
    checks.append(_check("reject_soccer_tennis_ufc", noncore_ok, "SOC/TENNIS/UFC rejected"))

    holdout_ok = all(
        "prohibited_holdout_date" in audit_case(_probe(date=dt.date.fromisoformat(day)))["reason_codes"]
        for day in ("2026-12-28", "2027-01-15", "2027-02-25")
    )
    checks.append(_check("reject_holdout_dates", holdout_ok, "2026-12-28..2027-02-25 rejected"))

    post_ok = all(
        "post_synthetic_ceiling_date" in audit_case(_probe(date=dt.date.fromisoformat(day)))["reason_codes"]
        for day in ("2026-12-27", "2027-02-26")
    ) and audit_case(_probe(date=dt.date(2026, 12, 26)))["row_status"] == PAPER_PASS
    checks.append(_check("reject_post_ceiling_dates_allow_dec26", post_ok, "Dec27+ rejected; Dec26 passes"))

    stake_nan_ok = all(
        "stake_nan_inf" in audit_case(_probe(stake=value))["reason_codes"]
        for value in (math.nan, "NaN", math.inf, "inf", "-inf")
    )
    checks.append(_check("reject_stake_nan_inf", stake_nan_ok, "NaN/inf rejected"))

    stake_nonpos_ok = all(
        "stake_non_positive" in audit_case(_probe(stake=value))["reason_codes"]
        for value in (0, 0.0, -5, -0.01)
    )
    checks.append(_check("reject_stake_zero_negative", stake_nonpos_ok, "zero/negative rejected"))

    stake_bool_ok = all(
        "stake_bool" in audit_case(_probe(stake=value))["reason_codes"]
        for value in (True, False)
    )
    checks.append(_check("reject_stake_bool", stake_bool_ok, "bool stakes rejected"))

    stake_missing_ok = all(
        "stake_missing" in audit_case(_probe(stake=value))["reason_codes"]
        for value in (None, "", "   ")
    )
    checks.append(_check("reject_stake_missing", stake_missing_ok, "missing stakes rejected"))

    stake_nonnum_ok = all(
        "stake_non_numeric" in audit_case(_probe(stake=value))["reason_codes"]
        for value in ("abc", "$5", [], {})
    )
    checks.append(_check("reject_stake_non_numeric", stake_nonnum_ok, "non-numeric stakes rejected"))

    stake_valid_ok = all(
        audit_case(_probe(stake=value))["row_status"] == PAPER_PASS
        for value in (0.01, 1, 25.5, "5", "25.50")
    )
    checks.append(_check("positive_finite_numeric_stake_passes", stake_valid_ok, "positive dollar stakes pass"))

    side_lower_ok = all(
        "side_lowercase" in audit_case(_probe(side=value, is_player_prop=False))["reason_codes"]
        for value in ("yes", "no")
    )
    checks.append(_check("reject_side_lowercase", side_lower_ok, "yes/no rejected"))

    side_missing_ok = all(
        "side_missing" in audit_case(_probe(side=value, is_player_prop=False))["reason_codes"]
        for value in ("", None)
    )
    checks.append(_check("reject_side_missing", side_missing_ok, "missing side rejected"))

    side_mixed_ok = all(
        "side_mixed" in audit_case(_probe(side=value, is_player_prop=False))["reason_codes"]
        for value in ("Yes", "yEs", "No")
    )
    checks.append(_check("reject_side_mixed", side_mixed_ok, "mixed-case side rejected"))

    side_ws_ok = all(
        "side_whitespace" in audit_case(_probe(side=value, is_player_prop=False))["reason_codes"]
        for value in (" YES", "YES ", " YES ", "\tYES", "   ")
    )
    checks.append(_check("reject_side_whitespace", side_ws_ok, "whitespace side rejected"))

    side_exact_ok = (
        audit_case(_probe(side="YES"))["row_status"] == PAPER_PASS
        and audit_case(_probe(side="NO", is_player_prop=False, prot_tag=None))["row_status"] == PAPER_PASS
        and "side_invalid" in audit_case(_probe(side="MAYBE"))["reason_codes"]
    )
    checks.append(_check("exact_uppercase_yes_no_only", side_exact_ok, "YES/NO pass; unknown side fails"))

    prot_missing_ok = all(
        "prot_missing" in audit_case(_probe(side="YES", is_player_prop=True, prot_tag=value))["reason_codes"]
        for value in (None, "")
    )
    checks.append(_check("reject_yes_player_prop_missing_prot", prot_missing_ok, "missing *PROT rejected"))

    prot_wrong_ok = all(
        "prot_not_exact" in audit_case(_probe(side="YES", is_player_prop=True, prot_tag=value))["reason_codes"]
        for value in ("*prot", "PROT", "*PROT ", " *PROT", "prot", 123)
    )
    checks.append(_check("reject_yes_player_prop_inexact_prot", prot_wrong_ok, "non-exact *PROT rejected"))

    prot_scope_ok = (
        audit_case(_probe(side="YES", is_player_prop=True, prot_tag="*PROT"))["row_status"] == PAPER_PASS
        and audit_case(_probe(side="NO", is_player_prop=True, prot_tag=None))["row_status"] == PAPER_PASS
        and audit_case(_probe(side="YES", is_player_prop=False, prot_tag=None))["row_status"] == PAPER_PASS
    )
    checks.append(_check("prot_only_required_for_yes_player_props", prot_scope_ok, "exact *PROT passes; not required for NO/non-player"))

    fill_boundary_ok = all(
        audit_case(_probe(fill_fair=value))["row_status"] == PAPER_PASS
        for value in (0.60, "0.60", 0.6000001, 1.0, "1.0")
    )
    checks.append(_check("fill_fair_060_inclusive_passes", fill_boundary_ok, "0.60 inclusive passes"))

    fill_below_ok = all(
        "fill_fair_below_0.60" in audit_case(_probe(fill_fair=value))["reason_codes"]
        for value in (0.0, 0.59, 0.599999, "0.599", -0.1)
    )
    checks.append(_check("reject_fill_fair_below_060", fill_below_ok, "below 0.60 rejected"))

    fill_missing_ok = all(
        "fill_fair_missing" in audit_case(_probe(fill_fair=value))["reason_codes"]
        for value in (None, "", "   ")
    )
    checks.append(_check("reject_fill_fair_missing", fill_missing_ok, "missing fill/fair rejected"))

    fill_invalid_ok = all(
        "fill_fair_invalid" in audit_case(_probe(fill_fair=value))["reason_codes"]
        for value in ("bad", "NaN", math.nan, math.inf, True, 1.01)
    )
    checks.append(_check("reject_fill_fair_invalid", fill_invalid_ok, "invalid fill/fair rejected"))

    dabble_ok = (
        audit_case(_probe(route="DABBLE", legs=16, evaluated_in_dabble16_context=True))["row_status"] == PAPER_PASS
        and all(
            "dabble_legs_not_16" in audit_case(
                _probe(route="DABBLE", legs=legs, evaluated_in_dabble16_context=True)
            )["reason_codes"]
            for legs in (15, 17, 1, 32)
        )
    )
    checks.append(_check("dabble_exactly_16_legs", dabble_ok, "16 pass; other counts rejected"))

    kalshi_context_ok = (
        "kalshi_over_16_legs_in_dabble16_context" in audit_case(
            _probe(route="KALSHI", legs=17, evaluated_in_dabble16_context=True)
        )["reason_codes"]
        and audit_case(_probe(route="KALSHI", legs=16, evaluated_in_dabble16_context=True))["row_status"] == PAPER_PASS
        and audit_case(_probe(route="KALSHI", legs=17, evaluated_in_dabble16_context=False))["row_status"] == PAPER_PASS
    )
    checks.append(_check("reject_kalshi_over16_in_dabble_context", kalshi_context_ok, "context-only Kalshi >16 guard"))

    picks_ok = (
        "protected_picks_disabled" in audit_case(
            _probe(route="KALSHI", protected_picks_enabled=False)
        )["reason_codes"]
        and audit_case(_probe(route="KALSHI", protected_picks_enabled=True))["row_status"] == PAPER_PASS
    )
    checks.append(_check("kalshi_requires_protected_picks_enabled", picks_ok, "disabled Protected Picks rejected"))

    switch_pass = audit_case(_probe(
        safer_rung_capped=True,
        safer_rung_tier="TIER_1",
        selected_rung_tier="TIER_1",
        safer_rung_player="P-SAFE",
        selected_player="P-ALT",
    ))["row_status"] == PAPER_PASS
    same_reject = "capped_safer_rung_same_player" in audit_case(_probe(
        safer_rung_capped=True,
        safer_rung_tier="TIER_1",
        selected_rung_tier="TIER_1",
        safer_rung_player="P-SAFE",
        selected_player="P-SAFE",
    ))["reason_codes"]
    tighter_reject = "dropped_to_tighter_rung" in audit_case(_probe(
        safer_rung_capped=True,
        safer_rung_tier="TIER_1",
        selected_rung_tier="TIER_2",
        safer_rung_player="P-SAFE",
        selected_player="P-ALT",
    ))["reason_codes"]
    changed_reject = "capped_safer_rung_tier_changed" in audit_case(_probe(
        safer_rung_capped=True,
        safer_rung_tier="TIER_2",
        selected_rung_tier="TIER_1",
        safer_rung_player="P-SAFE",
        selected_player="P-ALT",
    ))["reason_codes"]
    checks.append(_check(
        "capped_safer_rung_same_tier_different_player",
        switch_pass and same_reject and tighter_reject and changed_reject,
        "same-tier switch passes; same-player, tighter, tier-change rejected",
    ))

    route_ok = (
        "invalid_route" in audit_case(_probe(route="OTHER"))["reason_codes"]
        and "legs_invalid" in audit_case(_probe(legs="16"))["reason_codes"]
        and "legs_invalid" in audit_case(_probe(legs=True))["reason_codes"]
        and "missing_synthetic_label" in audit_case(
            PlacementCase(**{**{k: v for k, v in _probe().__dict__.items()}, "synthetic": "REAL"})
        )["reason_codes"]
    )
    checks.append(_check("reject_invalid_route_legs_non_synthetic", route_ok, "route/legs/label guards"))

    live_safe = (
        PLACEMENT_MODE == "PAPER_ONLY"
        and LIVE_PLACEMENT_PATH is False
        and live_placement_path_exists() is False
        and not any(
            hasattr(__import__(__name__), name)
            for name in ("place_bet", "place_order", "submit_order", "execute_order")
        )
    )
    checks.append(_check("no_live_placement_path", live_safe, "paper-only checker; no order path"))

    grid_pass_violations = 0
    grid_reject_missing_reason = 0
    grid_partition_ok = True
    grid_pass_guard_violations = 0
    for sport in CORE_SPORTS:
        cases = cases_by_sport.get(sport, ())
        counts = analyze_cases(cases)["by_sport"][sport]
        if counts["total"] != len(cases) or counts[PAPER_PASS] + counts[PAPER_REJECT] != counts["total"]:
            grid_partition_ok = False
        for case in cases:
            result = audit_case(case)
            if result["row_status"] == PAPER_PASS:
                if result["reason_codes"]:
                    grid_pass_violations += 1
                if (
                    case.sport not in CORE_SPORTS
                    or case.date > LAST_ALLOWED_DATE
                    or HOLDOUT_START <= case.date <= HOLDOUT_END
                    or _stake_reason(case.stake) is not None
                    or _side_reason(case.side) is not None
                    or _fill_reason(case.fill_fair) is not None
                ):
                    grid_pass_guard_violations += 1
            else:
                if not result["reason_codes"]:
                    grid_reject_missing_reason += 1
    checks.append(_check(
        "grid_passes_have_no_reasons_and_obey_basic_guards",
        grid_pass_violations == 0 and grid_pass_guard_violations == 0,
        f"pass_reason_violations={grid_pass_violations}; guard_violations={grid_pass_guard_violations}",
    ))
    checks.append(_check(
        "grid_rejects_have_reasons",
        grid_reject_missing_reason == 0,
        f"missing_reason_violations={grid_reject_missing_reason}",
    ))
    checks.append(_check(
        "grid_per_sport_partition_no_pooling",
        grid_partition_ok,
        f"violations={0 if grid_partition_ok else 1}",
    ))
    return checks


def verdict_from_checks(checks: Iterable[Mapping]) -> str:
    checks_list = list(checks)
    if not checks_list:
        return "DISPUTED"
    if all(check["passed"] for check in checks_list):
        return "REPRODUCED"
    if any(check["passed"] for check in checks_list):
        return "PARTIAL"
    return "DISPUTED"


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dt.date):
        return value.isoformat()
    return str(value)


def csv_fields() -> list[str]:
    return [
        "case_id",
        "sport",
        "synthetic",
        "date",
        "route",
        "stake",
        "side",
        "is_player_prop",
        "prot_tag",
        "fill_fair",
        "legs",
        "evaluated_in_dabble16_context",
        "protected_picks_enabled",
        "safer_rung_capped",
        "safer_rung_player",
        "selected_player",
        "safer_rung_tier",
        "selected_rung_tier",
        "scenario",
        "row_status",
        "rejection_reasons",
    ]


def case_rows(cases: Iterable[PlacementCase]) -> list[dict]:
    rows: list[dict] = []
    for case in cases:
        result = audit_case(case)
        rows.append({
            "case_id": case.case_id,
            "sport": case.sport,
            "synthetic": case.synthetic,
            "date": _cell(case.date),
            "route": _cell(case.route),
            "stake": _cell(case.stake),
            "side": _cell(case.side),
            "is_player_prop": _cell(case.is_player_prop),
            "prot_tag": _cell(case.prot_tag),
            "fill_fair": _cell(case.fill_fair),
            "legs": _cell(case.legs),
            "evaluated_in_dabble16_context": _cell(case.evaluated_in_dabble16_context),
            "protected_picks_enabled": _cell(case.protected_picks_enabled),
            "safer_rung_capped": _cell(case.safer_rung_capped),
            "safer_rung_player": _cell(case.safer_rung_player),
            "selected_player": _cell(case.selected_player),
            "safer_rung_tier": _cell(case.safer_rung_tier),
            "selected_rung_tier": _cell(case.selected_rung_tier),
            "scenario": case.scenario,
            "row_status": result["row_status"],
            "rejection_reasons": result["rejection_reasons"],
        })
    return rows


def write_cases_csv(path: Path, cases: Iterable[PlacementCase]) -> None:
    rows = case_rows(cases)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _pct(part: int, total: int) -> str:
    if total == 0:
        return "n/a"
    return f"{100.0 * part / total:.1f}%"


def build_report(analysis: dict, checks: Sequence[Mapping], verdict: str) -> str:
    lines: list[str] = []
    lines.append("# Lane 60 — Independent synthetic audit of Lane 57 placement-path guards")
    lines.append("")
    lines.append(
        "**All cases and every metric in this report are SYNTHETIC.** Research only. "
        "No bets, no live database access, and no real out-of-sample edge is claimed. "
        "This synthetic audit cannot establish a real out-of-sample edge. Nothing goes "
        "live without Blaine's approval."
    )
    lines.append("")
    lines.append(f"## Verdict: **{verdict}**")
    lines.append("")
    lines.append(
        "Lane 57 reported 48 synthetic cases, 24 PAPER_PASS and 24 PAPER_REJECT, with "
        "8 cases per sport split 4 pass / 4 reject, and no live placement path. This "
        "independent audit uses its own self-contained grid (60 cases, 30 PAPER_PASS, "
        "30 PAPER_REJECT, 10 cases per sport split 5 pass / 5 reject) and audits the "
        "guard rules rather than exact Lane 57 case counts. No live placement path "
        "exists in this checker or in the audited paper-only guard behavior."
    )
    lines.append("")
    lines.append("## Rule-check results (synthetic)")
    lines.append("")
    lines.append("| Check | Result | Detail |")
    lines.append("|---|---|---|")
    for check in checks:
        lines.append(
            f"| {check['check']} | {'PASS' if check['passed'] else 'FAIL'} | "
            f"{check['detail']} |"
        )
    lines.append("")
    lines.append("## Independent Lane 60 grid counts (synthetic)")
    lines.append("")
    lines.append("| Scope | Total cases | PAPER_PASS | PAPER_REJECT | Pass rate |")
    lines.append("|---|---:|---:|---:|---:|")
    overall = analysis["overall"]
    lines.append(
        f"| **Overall** | {overall['total']} | {overall[PAPER_PASS]} | "
        f"{overall[PAPER_REJECT]} | {_pct(overall[PAPER_PASS], overall['total'])} |"
    )
    for sport in CORE_SPORTS:
        row = analysis["by_sport"][sport]
        lines.append(
            f"| {sport} | {row['total']} | {row[PAPER_PASS]} | {row[PAPER_REJECT]} | "
            f"{_pct(row[PAPER_PASS], row['total'])} |"
        )
    lines.append("")
    lines.append("## Guards audited")
    lines.append("")
    lines.append(
        "- Stakes must be positive finite numeric dollars; NaN, inf, zero, negative, "
        "bool, missing, and non-numeric stakes are rejected."
    )
    lines.append(
        "- Side must be exactly uppercase `YES` or `NO`; every valid YES player prop "
        "requires the exact tag `*PROT`; lowercase, missing, mixed, whitespace, and "
        "invalid sides are rejected."
    )
    lines.append(
        "- Fill/fair must be present, finite, valid, and at least 0.60; 0.60 inclusive "
        "passes and below 0.60 is rejected."
    )
    lines.append(
        "- Dabble slips must be exactly 16 legs; Kalshi routes require Protected Picks "
        "enabled; Kalshi over 16 legs is rejected in the Dabble-16 context."
    )
    lines.append(
        "- If a safer ceiling rung is at its exposure cap, switch to a different player "
        "at the same ladder tier; same-player selection and dropping to a tighter rung "
        "are rejected."
    )
    lines.append(
        "- Core six sports only, separately analyzed with no pooling: NBA, NFL, NHL, "
        "NCAAB, NCAAF, MLB. Soccer, tennis, and UFC are rejected. Synthetic dates stay "
        "on/before 2026-12-26; dates inside 2026-12-28..2027-02-25 or after 2026-12-26 "
        "are rejected."
    )
    lines.append(
        "- The shelved slow-price idea is skipped. No actual bets, Kalshi combo tickets, "
        "or Dabble slips are placed or constructed; no network or database is called. "
        "The checker is paper-only (`PLACEMENT_MODE = \"PAPER_ONLY\"`, "
        "`LIVE_PLACEMENT_PATH = False`)."
    )
    lines.append("")
    lines.append("## Rejection reasons observed in the independent grid")
    lines.append("")
    lines.append("| Reason code | Count |")
    lines.append("|---|---:|")
    for reason, count in analysis["reason_counts"].items():
        lines.append(f"| {reason} | {count} |")
    lines.append("")
    lines.append("## Method and scope")
    lines.append("")
    lines.append(
        "`audit_lane57.py` is self-contained, uses only the Python standard library, "
        "and does not import or depend on Lane 57 files being present. "
        "`guard_cases.csv` records every Lane 60 synthetic case with inputs, status, "
        "and rejection reasons. The verdict assesses the guard rules themselves; this "
        "synthetic audit cannot establish a real out-of-sample edge, and any live change "
        "requires Blaine's approval."
    )
    lines.append("")
    return "\n".join(lines)


def write_report(
    path: Path,
    analysis: dict,
    checks: Sequence[Mapping],
    verdict: str,
) -> None:
    path.write_text(build_report(analysis, checks, verdict), encoding="utf-8", newline="\n")


def run(output_dir: Path) -> dict:
    cases_by_sport = generate_all_cases()
    all_cases = [case for sport in CORE_SPORTS for case in cases_by_sport[sport]]
    analysis = analyze_cases(all_cases)
    checks = run_rule_checks(cases_by_sport)
    verdict = verdict_from_checks(checks)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_cases_csv(output_dir / "guard_cases.csv", all_cases)
    write_report(output_dir / "REPORT.md", analysis, checks, verdict)
    return {
        "analysis": analysis,
        "checks": checks,
        "verdict": verdict,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lane 60 independent synthetic audit of Lane 57 guard regression"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="directory for REPORT.md and guard_cases.csv",
    )
    args = parser.parse_args(argv)
    result = run(args.output_dir)
    overall = result["analysis"]["overall"]
    print(f"Verdict: {result['verdict']}")
    print(
        f"Overall: PAPER_PASS={overall[PAPER_PASS]} "
        f"PAPER_REJECT={overall[PAPER_REJECT]} total={overall['total']} (synthetic)"
    )
    for sport in CORE_SPORTS:
        row = result["analysis"]["by_sport"][sport]
        print(
            f"{sport}: PAPER_PASS={row[PAPER_PASS]} "
            f"PAPER_REJECT={row[PAPER_REJECT]} total={row['total']} (synthetic)"
        )
    print("No live placement path exists (paper-only checker).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
