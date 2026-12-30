#!/usr/bin/env python3
"""Lane 63 standalone synthetic placement-path timing and pre-bet guards.

Research only. Every case and metric is SYNTHETIC. This module is paper-only:
it never places a bet, never calls a network or database, and has no live
placement path. It does not import earlier lane files and uses no real market
data.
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
    "NBA": 6301,
    "NFL": 6302,
    "NHL": 6303,
    "NCAAB": 6304,
    "NCAAF": 6305,
    "MLB": 6306,
}

PASS_SCENARIOS = (
    "valid_kalshi_yes_player_prot_before",
    "valid_kalshi_no_player_prop_before",
    "valid_dabble_16_before",
    "valid_capped_switch_same_tier_before",
)

TIMING_REJECT_SCENARIOS = (
    "timing_equal_other_guards_pass",
    "timing_after_other_guards_pass",
    "timing_missing_other_guards_pass",
)

GUARD_REJECT_SCENARIOS = (
    "guard_stake_nan_timing_pass",
    "guard_stake_inf_timing_pass",
    "guard_stake_zero_timing_pass",
    "guard_stake_negative_timing_pass",
    "guard_stake_bool_timing_pass",
    "guard_stake_missing_timing_pass",
    "guard_stake_non_numeric_timing_pass",
    "guard_side_lowercase_timing_pass",
    "guard_side_missing_timing_pass",
    "guard_side_mixed_timing_pass",
    "guard_side_whitespace_timing_pass",
    "guard_prot_missing_timing_pass",
    "guard_prot_not_exact_timing_pass",
    "guard_fill_missing_timing_pass",
    "guard_fill_invalid_timing_pass",
    "guard_fill_below_060_timing_pass",
    "guard_dabble_15_timing_pass",
    "guard_kalshi_over16_context_timing_pass",
    "guard_protected_picks_disabled_timing_pass",
    "guard_capped_same_player_timing_pass",
    "guard_capped_drop_tighter_timing_pass",
    "guard_capped_tier_changed_timing_pass",
    "guard_holdout_date_timing_pass",
    "guard_post_ceiling_date_timing_pass",
)


@dataclass(frozen=True)
class TimingGuardCase:
    case_id: str
    synthetic: str
    sport: str
    date: dt.date
    quote_timestamp: dt.datetime
    feature_timestamp: dt.datetime | None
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


def _append_once(reasons: list[str], reason: str) -> None:
    if reason not in reasons:
        reasons.append(reason)


def _date_reason(value: object) -> str | None:
    if not isinstance(value, dt.date):
        return "invalid_date"
    if HOLDOUT_START <= value <= HOLDOUT_END:
        return "prohibited_holdout_date"
    if value > LAST_ALLOWED_DATE:
        return "post_synthetic_ceiling_date"
    return None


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


def audit_case(case: TimingGuardCase) -> dict:
    """Classify one synthetic case with timing and pre-bet guards."""
    reasons: list[str] = []

    if case.synthetic != SYNTHETIC_LABEL:
        reasons.append("missing_synthetic_label")
    if case.sport not in CORE_SPORTS:
        reasons.append("unsupported_sport")

    date_reason = _date_reason(case.date)
    if date_reason:
        reasons.append(date_reason)

    quote_valid = (
        isinstance(case.quote_timestamp, dt.datetime)
        and case.quote_timestamp.tzinfo is None
    )
    if not quote_valid:
        reasons.append("quote_timestamp_invalid")
    else:
        quote_date_reason = _date_reason(case.quote_timestamp.date())
        if quote_date_reason:
            _append_once(reasons, quote_date_reason)

    feature = case.feature_timestamp
    if feature is None:
        reasons.append("feature_timestamp_missing")
    elif not isinstance(feature, dt.datetime) or feature.tzinfo is not None:
        reasons.append("feature_timestamp_invalid")
    else:
        feature_date_reason = _date_reason(feature.date())
        if feature_date_reason:
            _append_once(reasons, feature_date_reason)
        if quote_valid:
            if feature == case.quote_timestamp:
                reasons.append("feature_equal_to_quote")
            elif feature > case.quote_timestamp:
                reasons.append("feature_after_quote")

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
        "quote_timestamp": (
            case.quote_timestamp.isoformat()
            if isinstance(case.quote_timestamp, dt.datetime)
            else ""
        ),
        "feature_timestamp": (
            case.feature_timestamp.isoformat()
            if isinstance(case.feature_timestamp, dt.datetime)
            else ""
        ),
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


def _base_payload(
    sport: str,
    date: dt.date,
    quote: dt.datetime,
    feature: dt.datetime | None,
    player: str,
    scenario: str,
) -> dict:
    return {
        "sport": sport,
        "date": date,
        "quote_timestamp": quote,
        "feature_timestamp": feature,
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


def _pass_case(
    sport: str,
    date: dt.date,
    quote: dt.datetime,
    feature: dt.datetime | None,
    player: str,
    scenario: str,
) -> dict:
    payload = _base_payload(sport, date, quote, feature, player, scenario)
    if scenario == "valid_kalshi_yes_player_prot_before":
        return payload
    if scenario == "valid_kalshi_no_player_prop_before":
        return {
            **payload,
            "stake": 12.0,
            "side": "NO",
            "prot_tag": None,
            "fill_fair": 0.75,
        }
    if scenario == "valid_dabble_16_before":
        return {
            **payload,
            "route": "DABBLE",
            "stake": 3.0,
            "legs": DABBLE_LEGS,
            "evaluated_in_dabble16_context": True,
            "fill_fair": 0.60,
        }
    if scenario == "valid_capped_switch_same_tier_before":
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


def _timing_reject_case(
    sport: str,
    date: dt.date,
    quote: dt.datetime,
    feature: dt.datetime | None,
    player: str,
    scenario: str,
) -> dict:
    payload = _base_payload(sport, date, quote, feature, player, scenario)
    if scenario == "timing_equal_other_guards_pass":
        return {**payload, "feature_timestamp": quote}
    if scenario == "timing_after_other_guards_pass":
        return {**payload, "feature_timestamp": quote + dt.timedelta(seconds=1)}
    if scenario == "timing_missing_other_guards_pass":
        return {**payload, "feature_timestamp": None}
    raise ValueError(f"unknown timing reject scenario {scenario!r}")


def _guard_reject_case(
    sport: str,
    date: dt.date,
    quote: dt.datetime,
    feature: dt.datetime | None,
    player: str,
    scenario: str,
) -> dict:
    payload = _base_payload(sport, date, quote, feature, player, scenario)
    if scenario == "guard_stake_nan_timing_pass":
        return {**payload, "stake": "NaN"}
    if scenario == "guard_stake_inf_timing_pass":
        return {**payload, "stake": "inf"}
    if scenario == "guard_stake_zero_timing_pass":
        return {**payload, "stake": 0}
    if scenario == "guard_stake_negative_timing_pass":
        return {**payload, "stake": -4.0}
    if scenario == "guard_stake_bool_timing_pass":
        return {**payload, "stake": True}
    if scenario == "guard_stake_missing_timing_pass":
        return {**payload, "stake": None}
    if scenario == "guard_stake_non_numeric_timing_pass":
        return {**payload, "stake": "ten"}
    if scenario == "guard_side_lowercase_timing_pass":
        return {**payload, "side": "yes"}
    if scenario == "guard_side_missing_timing_pass":
        return {**payload, "side": ""}
    if scenario == "guard_side_mixed_timing_pass":
        return {**payload, "side": "Yes"}
    if scenario == "guard_side_whitespace_timing_pass":
        return {**payload, "side": " YES "}
    if scenario == "guard_prot_missing_timing_pass":
        return {**payload, "prot_tag": None}
    if scenario == "guard_prot_not_exact_timing_pass":
        return {**payload, "prot_tag": "*prot"}
    if scenario == "guard_fill_missing_timing_pass":
        return {**payload, "fill_fair": None}
    if scenario == "guard_fill_invalid_timing_pass":
        return {**payload, "fill_fair": "invalid"}
    if scenario == "guard_fill_below_060_timing_pass":
        return {**payload, "fill_fair": 0.599}
    if scenario == "guard_dabble_15_timing_pass":
        return {
            **payload,
            "route": "DABBLE",
            "legs": 15,
            "evaluated_in_dabble16_context": True,
        }
    if scenario == "guard_kalshi_over16_context_timing_pass":
        return {
            **payload,
            "route": "KALSHI",
            "legs": 17,
            "evaluated_in_dabble16_context": True,
        }
    if scenario == "guard_protected_picks_disabled_timing_pass":
        return {**payload, "protected_picks_enabled": False}
    if scenario == "guard_capped_same_player_timing_pass":
        return {
            **payload,
            "safer_rung_capped": True,
            "safer_rung_player": f"{player}-SAFE",
            "selected_player": f"{player}-SAFE",
            "safer_rung_tier": "TIER_1",
            "selected_rung_tier": "TIER_1",
        }
    if scenario == "guard_capped_drop_tighter_timing_pass":
        return {
            **payload,
            "safer_rung_capped": True,
            "safer_rung_player": f"{player}-SAFE",
            "selected_player": f"{player}-OTHER",
            "safer_rung_tier": "TIER_1",
            "selected_rung_tier": "TIER_2",
        }
    if scenario == "guard_capped_tier_changed_timing_pass":
        return {
            **payload,
            "safer_rung_capped": True,
            "safer_rung_player": f"{player}-SAFE",
            "selected_player": f"{player}-OTHER",
            "safer_rung_tier": "TIER_2",
            "selected_rung_tier": "TIER_1",
        }
    if scenario == "guard_holdout_date_timing_pass":
        bad_date = dt.date(2026, 12, 29)
        bad_quote = dt.datetime(2026, 12, 29, 15, 0, 0)
        return {
            **payload,
            "date": bad_date,
            "quote_timestamp": bad_quote,
            "feature_timestamp": bad_quote - dt.timedelta(minutes=30),
        }
    if scenario == "guard_post_ceiling_date_timing_pass":
        bad_date = dt.date(2026, 12, 27)
        bad_quote = dt.datetime(2026, 12, 27, 15, 0, 0)
        return {
            **payload,
            "date": bad_date,
            "quote_timestamp": bad_quote,
            "feature_timestamp": bad_quote - dt.timedelta(minutes=30),
        }
    raise ValueError(f"unknown guard reject scenario {scenario!r}")


def _generate_sport_cases_impl(sport: str, *, seed: int, window: tuple[str, str]) -> tuple[TimingGuardCase, ...]:
    canonical = validate_sport(sport)
    dates = _date_pool(window[0], window[1])
    rng = random.Random(seed)
    sport_index = CORE_SPORTS.index(canonical)
    scenarios = list(PASS_SCENARIOS) + list(TIMING_REJECT_SCENARIOS)
    for offset in range(4):
        scenarios.append(
            GUARD_REJECT_SCENARIOS[(sport_index * 4 + offset) % len(GUARD_REJECT_SCENARIOS)]
        )
    cases: list[TimingGuardCase] = []
    for index, scenario in enumerate(scenarios, start=1):
        date = validate_date(rng.choice(dates))
        hour = rng.randint(12, 18)
        minute = rng.choice((0, 10, 20, 30, 40, 50))
        quote = dt.datetime(date.year, date.month, date.day, hour, minute, 0)
        feature = quote - dt.timedelta(minutes=30)
        player = f"SYN-L63-{canonical}-{index:03d}"
        if scenario in PASS_SCENARIOS:
            payload = _pass_case(canonical, date, quote, feature, player, scenario)
        elif scenario in TIMING_REJECT_SCENARIOS:
            payload = _timing_reject_case(canonical, date, quote, feature, player, scenario)
        else:
            payload = _guard_reject_case(canonical, date, quote, feature, player, scenario)
        cases.append(
            TimingGuardCase(
                case_id=f"L63-{canonical}-{index:03d}",
                synthetic=SYNTHETIC_LABEL,
                **payload,
            )
        )
    return tuple(cases)


@lru_cache(maxsize=None)
def _default_cases(sport: str) -> tuple[TimingGuardCase, ...]:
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
) -> tuple[TimingGuardCase, ...]:
    canonical = validate_sport(sport)
    if seed is None and window is None:
        return _default_cases(canonical)
    return _generate_sport_cases_impl(
        canonical,
        seed=SPORT_SEEDS[canonical] if seed is None else seed,
        window=SPORT_WINDOWS[canonical] if window is None else window,
    )


def generate_all_cases() -> dict[str, tuple[TimingGuardCase, ...]]:
    return {sport: generate_sport_cases(sport) for sport in CORE_SPORTS}


def analyze_cases(cases: Iterable[TimingGuardCase]) -> dict:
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


def _probe(**overrides) -> TimingGuardCase:
    quote = dt.datetime(2026, 11, 15, 15, 0, 0)
    payload = _base_payload(
        "NBA", dt.date(2026, 11, 15), quote, quote - dt.timedelta(minutes=30), "PROBE-P", "probe"
    )
    payload.update(overrides)
    return TimingGuardCase(case_id="PROBE", synthetic=SYNTHETIC_LABEL, **payload)


def _check(name: str, passed: bool, detail: str) -> dict:
    return {"check": name, "passed": passed, "detail": detail}


def run_rule_checks(cases_by_sport: Mapping[str, Sequence[TimingGuardCase]]) -> list[dict]:
    checks: list[dict] = []
    checks.append(_check(
        "core_six_valid_controls_pass",
        all(audit_case(_probe(sport=sport))["row_status"] == PAPER_PASS for sport in CORE_SPORTS),
        f"core_sports={len(CORE_SPORTS)}",
    ))
    checks.append(_check(
        "reject_soccer_tennis_ufc",
        all(
            audit_case(_probe(sport=sport))["row_status"] == PAPER_REJECT
            and "unsupported_sport" in audit_case(_probe(sport=sport))["reason_codes"]
            for sport in ("SOC", "TENNIS", "UFC")
        ),
        "SOC/TENNIS/UFC rejected",
    ))

    holdout_ok = True
    for day in ("2026-12-28", "2027-01-15", "2027-02-25"):
        quote = dt.datetime.fromisoformat(f"{day}T15:00:00")
        result = audit_case(_probe(
            date=quote.date(),
            quote_timestamp=quote,
            feature_timestamp=quote - dt.timedelta(seconds=1),
        ))
        if "prohibited_holdout_date" not in result["reason_codes"]:
            holdout_ok = False
    checks.append(_check("reject_holdout_dates", holdout_ok, "2026-12-28..2027-02-25 rejected"))

    post_ok = True
    for day in ("2026-12-27", "2027-02-26"):
        quote = dt.datetime.fromisoformat(f"{day}T15:00:00")
        result = audit_case(_probe(
            date=quote.date(),
            quote_timestamp=quote,
            feature_timestamp=quote - dt.timedelta(seconds=1),
        ))
        if "post_synthetic_ceiling_date" not in result["reason_codes"]:
            post_ok = False
    dec26_quote = dt.datetime(2026, 12, 26, 15, 0, 0)
    dec26_ok = audit_case(_probe(
        date=dt.date(2026, 12, 26),
        quote_timestamp=dec26_quote,
        feature_timestamp=dec26_quote - dt.timedelta(seconds=1),
    ))["row_status"] == PAPER_PASS
    checks.append(_check(
        "reject_post_ceiling_dates_allow_dec26",
        post_ok and dec26_ok,
        "Dec27+ rejected; Dec26 passes",
    ))

    q = dt.datetime(2026, 11, 15, 15, 0, 0)
    strict_ok = audit_case(_probe(
        quote_timestamp=q,
        feature_timestamp=q - dt.timedelta(microseconds=1),
    ))["row_status"] == PAPER_PASS
    equal_result = audit_case(_probe(quote_timestamp=q, feature_timestamp=q))
    after_result = audit_case(_probe(
        quote_timestamp=q,
        feature_timestamp=q + dt.timedelta(microseconds=1),
    ))
    timing_ok = (
        strict_ok
        and equal_result["row_status"] == PAPER_REJECT
        and equal_result["reason_codes"] == ("feature_equal_to_quote",)
        and after_result["row_status"] == PAPER_REJECT
        and after_result["reason_codes"] == ("feature_after_quote",)
    )
    checks.append(_check(
        "feature_strictly_before_quote_only",
        timing_ok,
        "1us-before passes; equal and later rejected",
    ))

    missing_feature = audit_case(_probe(feature_timestamp=None))
    invalid_feature = audit_case(_probe(feature_timestamp="2026-11-15T14:00:00"))
    checks.append(_check(
        "feature_missing_or_invalid_rejected",
        missing_feature["row_status"] == PAPER_REJECT
        and "feature_timestamp_missing" in missing_feature["reason_codes"]
        and invalid_feature["row_status"] == PAPER_REJECT
        and "feature_timestamp_invalid" in invalid_feature["reason_codes"],
        "missing/invalid feature timestamps rejected",
    ))

    timing_only = audit_case(_probe(quote_timestamp=q, feature_timestamp=q))
    guard_only = audit_case(_probe(stake="NaN", feature_timestamp=q - dt.timedelta(minutes=1)))
    checks.append(_check(
        "cross_cases_timing_only_and_guard_only",
        timing_only["reason_codes"] == ("feature_equal_to_quote",)
        and guard_only["reason_codes"] == ("stake_nan_inf",)
        and guard_only["row_status"] == PAPER_REJECT,
        "timing-fail/all-else-pass and timing-pass/guard-fail both isolated",
    ))

    checks.append(_check(
        "reject_stake_nan_inf",
        all("stake_nan_inf" in audit_case(_probe(stake=v))["reason_codes"]
            for v in (math.nan, "NaN", math.inf, "inf", "-inf")),
        "NaN/inf rejected",
    ))
    checks.append(_check(
        "reject_stake_zero_negative",
        all("stake_non_positive" in audit_case(_probe(stake=v))["reason_codes"]
            for v in (0, 0.0, -4, -0.01)),
        "zero/negative rejected",
    ))
    checks.append(_check(
        "reject_stake_bool",
        all("stake_bool" in audit_case(_probe(stake=v))["reason_codes"] for v in (True, False)),
        "bool stakes rejected",
    ))
    checks.append(_check(
        "reject_stake_missing",
        all("stake_missing" in audit_case(_probe(stake=v))["reason_codes"]
            for v in (None, "", "   ")),
        "missing stakes rejected",
    ))
    checks.append(_check(
        "reject_stake_non_numeric",
        all("stake_non_numeric" in audit_case(_probe(stake=v))["reason_codes"]
            for v in ("abc", "$5", [], {})),
        "non-numeric stakes rejected",
    ))
    checks.append(_check(
        "positive_finite_numeric_stake_passes",
        all(audit_case(_probe(stake=v))["row_status"] == PAPER_PASS
            for v in (0.01, 1, 25.5, "5", "25.50")),
        "positive dollar stakes pass",
    ))

    checks.append(_check(
        "reject_side_lowercase",
        all("side_lowercase" in audit_case(_probe(side=v, is_player_prop=False))["reason_codes"]
            for v in ("yes", "no")),
        "yes/no rejected",
    ))
    checks.append(_check(
        "reject_side_missing",
        all("side_missing" in audit_case(_probe(side=v, is_player_prop=False))["reason_codes"]
            for v in ("", None)),
        "missing side rejected",
    ))
    checks.append(_check(
        "reject_side_mixed",
        all("side_mixed" in audit_case(_probe(side=v, is_player_prop=False))["reason_codes"]
            for v in ("Yes", "yEs", "No")),
        "mixed-case side rejected",
    ))
    checks.append(_check(
        "reject_side_whitespace",
        all("side_whitespace" in audit_case(_probe(side=v, is_player_prop=False))["reason_codes"]
            for v in (" YES", "YES ", " YES ", "\tYES", "   ")),
        "whitespace side rejected",
    ))
    checks.append(_check(
        "exact_uppercase_yes_no_only",
        audit_case(_probe(side="YES"))["row_status"] == PAPER_PASS
        and audit_case(_probe(side="NO", is_player_prop=False, prot_tag=None))["row_status"] == PAPER_PASS
        and "side_invalid" in audit_case(_probe(side="MAYBE"))["reason_codes"],
        "YES/NO pass; unknown side fails",
    ))

    checks.append(_check(
        "reject_yes_player_prop_missing_prot",
        all("prot_missing" in audit_case(_probe(side="YES", is_player_prop=True, prot_tag=v))["reason_codes"]
            for v in (None, "")),
        "missing *PROT rejected",
    ))
    checks.append(_check(
        "reject_yes_player_prop_inexact_prot",
        all("prot_not_exact" in audit_case(_probe(side="YES", is_player_prop=True, prot_tag=v))["reason_codes"]
            for v in ("*prot", "PROT", "*PROT ", " *PROT", "prot", 123)),
        "non-exact *PROT rejected",
    ))
    checks.append(_check(
        "prot_only_required_for_yes_player_props",
        audit_case(_probe(side="YES", is_player_prop=True, prot_tag="*PROT"))["row_status"] == PAPER_PASS
        and audit_case(_probe(side="NO", is_player_prop=True, prot_tag=None))["row_status"] == PAPER_PASS
        and audit_case(_probe(side="YES", is_player_prop=False, prot_tag=None))["row_status"] == PAPER_PASS,
        "exact *PROT passes; not required for NO/non-player",
    ))

    checks.append(_check(
        "fill_fair_060_inclusive_passes",
        all(audit_case(_probe(fill_fair=v))["row_status"] == PAPER_PASS
            for v in (0.60, "0.60", 0.6000001, 1.0, "1.0")),
        "0.60 inclusive passes",
    ))
    checks.append(_check(
        "reject_fill_fair_below_060",
        all("fill_fair_below_0.60" in audit_case(_probe(fill_fair=v))["reason_codes"]
            for v in (0.0, 0.59, 0.599999, "0.599", -0.1)),
        "below 0.60 rejected",
    ))
    checks.append(_check(
        "reject_fill_fair_missing",
        all("fill_fair_missing" in audit_case(_probe(fill_fair=v))["reason_codes"]
            for v in (None, "", "   ")),
        "missing fill/fair rejected",
    ))
    checks.append(_check(
        "reject_fill_fair_invalid",
        all("fill_fair_invalid" in audit_case(_probe(fill_fair=v))["reason_codes"]
            for v in ("bad", "NaN", math.nan, math.inf, True, 1.01)),
        "invalid fill/fair rejected",
    ))

    checks.append(_check(
        "dabble_exactly_16_legs",
        audit_case(_probe(route="DABBLE", legs=16, evaluated_in_dabble16_context=True))["row_status"] == PAPER_PASS
        and all("dabble_legs_not_16" in audit_case(
            _probe(route="DABBLE", legs=legs, evaluated_in_dabble16_context=True)
        )["reason_codes"] for legs in (15, 17, 1, 32)),
        "16 pass; other counts rejected",
    ))
    checks.append(_check(
        "reject_kalshi_over16_in_dabble_context",
        "kalshi_over_16_legs_in_dabble16_context" in audit_case(
            _probe(route="KALSHI", legs=17, evaluated_in_dabble16_context=True)
        )["reason_codes"]
        and audit_case(_probe(route="KALSHI", legs=16, evaluated_in_dabble16_context=True))["row_status"] == PAPER_PASS
        and audit_case(_probe(route="KALSHI", legs=17, evaluated_in_dabble16_context=False))["row_status"] == PAPER_PASS,
        "context-only Kalshi >16 guard",
    ))
    checks.append(_check(
        "kalshi_requires_protected_picks_enabled",
        "protected_picks_disabled" in audit_case(
            _probe(route="KALSHI", protected_picks_enabled=False)
        )["reason_codes"]
        and audit_case(_probe(route="KALSHI", protected_picks_enabled=True))["row_status"] == PAPER_PASS,
        "disabled Protected Picks rejected",
    ))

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
            TimingGuardCase(
                **{**{k: v for k, v in _probe().__dict__.items()}, "synthetic": "REAL"}
            )
        )["reason_codes"]
    )
    checks.append(_check("reject_invalid_route_legs_non_synthetic", route_ok, "route/legs/label guards"))

    checks.append(_check(
        "no_live_placement_path",
        PLACEMENT_MODE == "PAPER_ONLY"
        and LIVE_PLACEMENT_PATH is False
        and live_placement_path_exists() is False
        and not any(
            hasattr(__import__(__name__), name)
            for name in ("place_bet", "place_order", "submit_order", "execute_order")
        ),
        "paper-only checker; no order path",
    ))

    grid_pass_violations = 0
    grid_reject_missing_reason = 0
    grid_partition_ok = True
    grid_pass_guard_violations = 0
    timing_only_seen = False
    guard_only_seen = False
    for sport in CORE_SPORTS:
        cases = cases_by_sport.get(sport, ())
        counts = analyze_cases(cases)["by_sport"][sport]
        if counts["total"] != len(cases) or counts[PAPER_PASS] + counts[PAPER_REJECT] != counts["total"]:
            grid_partition_ok = False
        for case in cases:
            result = audit_case(case)
            codes = result["reason_codes"]
            if result["row_status"] == PAPER_PASS:
                if codes:
                    grid_pass_violations += 1
                if (
                    case.sport not in CORE_SPORTS
                    or case.date > LAST_ALLOWED_DATE
                    or HOLDOUT_START <= case.date <= HOLDOUT_END
                    or _date_reason(case.quote_timestamp.date()) is not None
                    or not isinstance(case.feature_timestamp, dt.datetime)
                    or case.feature_timestamp >= case.quote_timestamp
                    or _stake_reason(case.stake) is not None
                    or _side_reason(case.side) is not None
                    or _fill_reason(case.fill_fair) is not None
                ):
                    grid_pass_guard_violations += 1
            else:
                if not codes:
                    grid_reject_missing_reason += 1
                if codes in (("feature_equal_to_quote",), ("feature_after_quote",), ("feature_timestamp_missing",)):
                    timing_only_seen = True
                if (
                    isinstance(case.feature_timestamp, dt.datetime)
                    and isinstance(case.quote_timestamp, dt.datetime)
                    and case.feature_timestamp < case.quote_timestamp
                    and len(codes) == 1
                    and codes[0] not in (
                        "feature_equal_to_quote",
                        "feature_after_quote",
                        "feature_timestamp_missing",
                        "feature_timestamp_invalid",
                    )
                ):
                    guard_only_seen = True
    checks.append(_check(
        "grid_passes_have_no_reasons_and_obey_timing_guards",
        grid_pass_violations == 0 and grid_pass_guard_violations == 0,
        f"pass_reason_violations={grid_pass_violations}; guard_violations={grid_pass_guard_violations}",
    ))
    checks.append(_check(
        "grid_rejects_have_reasons",
        grid_reject_missing_reason == 0,
        f"missing_reason_violations={grid_reject_missing_reason}",
    ))
    checks.append(_check(
        "grid_has_timing_fail_and_timing_pass_guard_fail_cases",
        timing_only_seen and guard_only_seen,
        f"timing_only={timing_only_seen}; guard_only={guard_only_seen}",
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
        return "PASS"
    if any(check["passed"] for check in checks_list):
        return "PARTIAL"
    return "FAIL"


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dt.datetime):
        return value.isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    return str(value)


def csv_fields() -> list[str]:
    return [
        "case_id",
        "sport",
        "synthetic",
        "date",
        "quote_timestamp",
        "feature_timestamp",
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


def case_rows(cases: Iterable[TimingGuardCase]) -> list[dict]:
    rows: list[dict] = []
    for case in cases:
        result = audit_case(case)
        rows.append({
            "case_id": case.case_id,
            "sport": case.sport,
            "synthetic": case.synthetic,
            "date": _cell(case.date),
            "quote_timestamp": _cell(case.quote_timestamp),
            "feature_timestamp": _cell(case.feature_timestamp),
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


def write_cases_csv(path: Path, cases: Iterable[TimingGuardCase]) -> None:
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
    lines.append("# Lane 63 — Synthetic placement-path tests for timing and pre-bet guards")
    lines.append("")
    lines.append(
        "**All cases and every metric in this report are SYNTHETIC.** Research only. "
        "No real market data is used. No bets, no live database access, and no real "
        "out-of-sample edge is claimed. This synthetic suite cannot establish a real "
        "out-of-sample edge. Nothing goes live without Blaine's approval."
    )
    lines.append("")
    lines.append("## Live placement path check")
    lines.append("")
    lines.append(
        "**No live placement path exists.** `placement_path_timing.py` is paper-only "
        "(`PLACEMENT_MODE = \"PAPER_ONLY\"`, `LIVE_PLACEMENT_PATH = False`), has no "
        "network, database, subprocess, or order-placement calls, and returns only "
        "PAPER_PASS or PAPER_REJECT. It does not import earlier lane files and uses "
        "no real market data."
    )
    lines.append("")
    lines.append(f"## Suite checks: **{verdict}**")
    lines.append("")
    lines.append("| Check | Result | Detail |")
    lines.append("|---|---|---|")
    for check in checks:
        lines.append(
            f"| {check['check']} | {'PASS' if check['passed'] else 'FAIL'} | "
            f"{check['detail']} |"
        )
    lines.append("")
    lines.append("## Timing and pre-bet guards enforced")
    lines.append("")
    lines.append(
        "- Feature timing: usable only when `feature_timestamp < quote_timestamp` "
        "strictly. Equal timestamps, later timestamps, missing timestamps, and invalid "
        "timestamps are rejected."
    )
    lines.append(
        "- Stakes must be positive finite numeric dollars; NaN, inf, zero, negative, "
        "bool, missing, and non-numeric stakes are rejected."
    )
    lines.append(
        "- Side must be exactly uppercase `YES` or `NO`; lowercase, missing, mixed, "
        "whitespace, and invalid sides are rejected. Every valid YES player prop "
        "requires the exact tag `*PROT`."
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
        "or Dabble slips are constructed or submitted; no network or database is called."
    )
    lines.append("")
    lines.append("## Counts overall and by sport (synthetic)")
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
    lines.append(
        "Each sport has 11 synthetic cases: 4 valid controls, 3 timing-fail cases where "
        "all other guards pass, and 4 timing-pass cases where a guard fails. Timing-fail "
        "cases are equal, after, and missing feature timestamps; guard-fail cases cover "
        "the pre-bet guards and date ceilings."
    )
    lines.append("")
    lines.append("## Rejection reasons observed in the synthetic grid")
    lines.append("")
    lines.append("| Reason code | Count |")
    lines.append("|---|---:|")
    for reason, count in analysis["reason_counts"].items():
        lines.append(f"| {reason} | {count} |")
    lines.append("")
    lines.append("## Method and scope")
    lines.append("")
    lines.append(
        "`guard_cases.csv` records every synthetic case with quote/feature timestamps, "
        "all guard inputs, row status, and rejection reasons. `placement_path_timing.py` "
        "never places a bet or calls a network or database. This is a synthetic guard "
        "and timing regression only; it cannot establish a real out-of-sample edge, "
        "and any live change requires Blaine's approval."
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
        description="Lane 63 standalone synthetic placement-path timing and guard tests"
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
    print(f"Suite checks: {result['verdict']}")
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
