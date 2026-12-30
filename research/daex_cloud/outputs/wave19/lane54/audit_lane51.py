#!/usr/bin/env python3
"""Lane 54 independent synthetic audit of the Lane 51 feature-timing check.

Research only. Every generated case and every metric is SYNTHETIC. This module
independently reimplements the strict as-of timing rules, generates its own
per-sport grid through 2026-12-26, and checks whether the timing rules behave
as Lane 51 described. It never touches a live database or places a bet.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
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

STATUS_USABLE = "USABLE"
STATUS_LEAKED = "LEAKED"
STATUS_MISSING = "MISSING_TIMESTAMP"
ROW_STATUSES = (STATUS_USABLE, STATUS_LEAKED, STATUS_MISSING)

LANE51_REPORTED_COUNTS: dict[str, dict[str, int]] = {
    "NBA": {"usable": 9, "leaked": 9, "missing": 6, "total": 24},
    "NFL": {"usable": 6, "leaked": 6, "missing": 4, "total": 16},
    "NHL": {"usable": 6, "leaked": 6, "missing": 4, "total": 16},
    "NCAAB": {"usable": 9, "leaked": 9, "missing": 6, "total": 24},
    "NCAAF": {"usable": 6, "leaked": 6, "missing": 4, "total": 16},
    "MLB": {"usable": 9, "leaked": 9, "missing": 6, "total": 24},
}
LANE51_REPORTED_TEST_COUNT = 23

# Independent synthetic season windows, all within the allowed date ceiling.
SPORT_WINDOWS: dict[str, tuple[str, str]] = {
    "NBA": ("2026-10-20", "2026-12-26"),
    "NFL": ("2026-09-10", "2026-12-26"),
    "NHL": ("2026-10-06", "2026-12-26"),
    "NCAAB": ("2026-11-02", "2026-12-26"),
    "NCAAF": ("2026-08-27", "2026-11-28"),
    "MLB": ("2026-04-01", "2026-10-05"),
}

SPORT_SEEDS = {
    "NBA": 5401,
    "NFL": 5402,
    "NHL": 5403,
    "NCAAB": 5404,
    "NCAAF": 5405,
    "MLB": 5406,
}

SPORT_REPEATS = {
    "NBA": 2,
    "NFL": 2,
    "NHL": 1,
    "NCAAB": 3,
    "NCAAF": 1,
    "MLB": 2,
}

FEATURE_NAMES = (
    "recent_form",
    "injury_feed",
    "starting_lineup",
    "tempo_index",
    "park_factor",
    "rest_days",
    "travel_miles",
    "bullpen_load",
)

SCENARIOS = (
    "usable_1s_before",
    "usable_2h_before",
    "equal_quote",
    "after_1s",
    "after_30m",
    "missing_single",
    "multi_all_before",
    "multi_one_equal",
    "multi_one_missing",
    "multi_leak_and_missing",
)


@dataclass(frozen=True)
class FeatureTime:
    name: str
    timestamp: dt.datetime | None


@dataclass(frozen=True)
class AuditCase:
    case_id: str
    synthetic: str
    sport: str
    date: dt.date
    quote_timestamp: dt.datetime
    features: tuple[FeatureTime, ...]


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


def validate_timestamp(value: dt.datetime, label: str) -> dt.datetime:
    if not isinstance(value, dt.datetime):
        raise ValueError(f"{label} must be a datetime.datetime")
    if value.tzinfo is not None:
        raise ValueError(f"{label} must be a naive synthetic timestamp")
    validate_date(value.date())
    return value


def validate_case(case: AuditCase) -> AuditCase:
    canonical = validate_sport(case.sport)
    if canonical != case.sport:
        raise ValueError("case sport must be canonical uppercase")
    if case.synthetic != SYNTHETIC_LABEL:
        raise ValueError("every case must carry the SYNTHETIC label")
    validate_date(case.date)
    validate_timestamp(case.quote_timestamp, "quote_timestamp")
    if case.quote_timestamp.date() != case.date:
        raise ValueError("case date must match quote_timestamp date")
    if not case.features:
        raise ValueError("each case needs at least one feature timestamp")
    for feature in case.features:
        if not feature.name.strip():
            raise ValueError("feature name must be non-empty")
        if feature.timestamp is not None:
            validate_timestamp(feature.timestamp, f"feature {feature.name!r} timestamp")
    return case


def classify_case(case: AuditCase) -> dict:
    """Independently classify a synthetic case using the strict as-of rules.

    A feature is usable only when present and strictly before quote.
    Any present feature equal to or after quote is leakage.
    A missing feature timestamp is rejected.
    Row precedence: LEAKED if any feature is leaked; else MISSING_TIMESTAMP if
    any feature timestamp is missing; else USABLE.
    """
    validate_case(case)
    quote = case.quote_timestamp
    strictly_before: list[str] = []
    equal_names: list[str] = []
    after_names: list[str] = []
    missing_names: list[str] = []
    for feature in case.features:
        timestamp = feature.timestamp
        if timestamp is None:
            missing_names.append(feature.name)
        elif timestamp < quote:
            strictly_before.append(feature.name)
        elif timestamp == quote:
            equal_names.append(feature.name)
        else:
            after_names.append(feature.name)
    reasons: list[str] = []
    if equal_names:
        reasons.append("equal_to_quote:" + ",".join(equal_names))
    if after_names:
        reasons.append("after_quote:" + ",".join(after_names))
    if missing_names:
        reasons.append("missing_timestamp:" + ",".join(missing_names))
    if equal_names or after_names:
        status = STATUS_LEAKED
    elif missing_names:
        status = STATUS_MISSING
    else:
        status = STATUS_USABLE
    return {
        "case_id": case.case_id,
        "sport": case.sport,
        "synthetic": case.synthetic,
        "date": case.date.isoformat(),
        "quote_timestamp": quote.isoformat(),
        "feature_count": len(case.features),
        "usable_feature_count": len(strictly_before),
        "all_features_strictly_before_quote": (
            status == STATUS_USABLE and len(strictly_before) == len(case.features)
        ),
        "equal_count": len(equal_names),
        "after_count": len(after_names),
        "missing_count": len(missing_names),
        "row_status": status,
        "rejection_reasons": "; ".join(reasons),
    }


def _dates_between(start_text: str, end_text: str) -> tuple[dt.date, ...]:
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


def _make_case(
    *,
    case_id: str,
    sport: str,
    date: dt.date,
    quote: dt.datetime,
    features: Iterable[FeatureTime],
) -> AuditCase:
    return AuditCase(
        case_id=case_id,
        synthetic=SYNTHETIC_LABEL,
        sport=sport,
        date=date,
        quote_timestamp=quote,
        features=tuple(features),
    )


def _generate_sport_cases_impl(
    sport: str,
    *,
    seed: int,
    repeats: int,
    window: tuple[str, str],
) -> tuple[AuditCase, ...]:
    canonical = validate_sport(sport)
    if repeats <= 0:
        raise ValueError("repeats must be positive")
    dates = _dates_between(window[0], window[1])
    rng = random.Random(seed)
    cases: list[AuditCase] = []
    index = 0
    for _ in range(repeats):
        for scenario in SCENARIOS:
            index += 1
            date = validate_date(rng.choice(dates))
            hour = rng.randint(10, 18)
            minute = rng.choice((0, 10, 20, 30, 40, 50))
            quote = dt.datetime(date.year, date.month, date.day, hour, minute, 0)
            first_name = rng.choice(FEATURE_NAMES)
            second_name = rng.choice([name for name in FEATURE_NAMES if name != first_name])
            if scenario == "usable_1s_before":
                features = [
                    FeatureTime(first_name, quote - dt.timedelta(seconds=1)),
                ]
            elif scenario == "usable_2h_before":
                features = [
                    FeatureTime(first_name, quote - dt.timedelta(hours=2)),
                ]
            elif scenario == "equal_quote":
                features = [FeatureTime(first_name, quote)]
            elif scenario == "after_1s":
                features = [
                    FeatureTime(first_name, quote + dt.timedelta(seconds=1)),
                ]
            elif scenario == "after_30m":
                features = [
                    FeatureTime(first_name, quote + dt.timedelta(minutes=30)),
                ]
            elif scenario == "missing_single":
                features = [FeatureTime(first_name, None)]
            elif scenario == "multi_all_before":
                features = [
                    FeatureTime(first_name, quote - dt.timedelta(hours=3)),
                    FeatureTime(second_name, quote - dt.timedelta(minutes=10)),
                ]
            elif scenario == "multi_one_equal":
                features = [
                    FeatureTime(first_name, quote - dt.timedelta(hours=2)),
                    FeatureTime(second_name, quote),
                ]
            elif scenario == "multi_one_missing":
                features = [
                    FeatureTime(first_name, quote - dt.timedelta(minutes=45)),
                    FeatureTime(second_name, None),
                ]
            elif scenario == "multi_leak_and_missing":
                features = [
                    FeatureTime(first_name, quote + dt.timedelta(minutes=5)),
                    FeatureTime(second_name, None),
                ]
            else:
                raise ValueError(f"unknown scenario {scenario!r}")
            cases.append(
                validate_case(
                    _make_case(
                        case_id=f"L54-{canonical}-{index:03d}",
                        sport=canonical,
                        date=date,
                        quote=quote,
                        features=features,
                    )
                )
            )
    return tuple(cases)


@lru_cache(maxsize=None)
def _default_cases(sport: str) -> tuple[AuditCase, ...]:
    canonical = validate_sport(sport)
    return _generate_sport_cases_impl(
        canonical,
        seed=SPORT_SEEDS[canonical],
        repeats=SPORT_REPEATS[canonical],
        window=SPORT_WINDOWS[canonical],
    )


def generate_sport_cases(
    sport: str,
    *,
    seed: int | None = None,
    repeats: int | None = None,
    window: tuple[str, str] | None = None,
) -> tuple[AuditCase, ...]:
    canonical = validate_sport(sport)
    if seed is None and repeats is None and window is None:
        return _default_cases(canonical)
    return _generate_sport_cases_impl(
        canonical,
        seed=SPORT_SEEDS[canonical] if seed is None else seed,
        repeats=SPORT_REPEATS[canonical] if repeats is None else repeats,
        window=SPORT_WINDOWS[canonical] if window is None else window,
    )


def generate_all_cases() -> dict[str, tuple[AuditCase, ...]]:
    return {sport: generate_sport_cases(sport) for sport in CORE_SPORTS}


def _empty_counts(sport: str) -> dict:
    return {
        "sport": sport,
        "synthetic": SYNTHETIC_LABEL,
        "total": 0,
        "usable": 0,
        "leaked": 0,
        "missing": 0,
        "leaked_equal": 0,
        "leaked_after": 0,
        "usable_feature_count": 0,
        "total_feature_count": 0,
    }


def _status_key(status: str) -> str:
    if status == STATUS_USABLE:
        return "usable"
    if status == STATUS_LEAKED:
        return "leaked"
    if status == STATUS_MISSING:
        return "missing"
    raise ValueError(f"unknown status {status!r}")


def audit_sport(sport: str, cases: Iterable[AuditCase]) -> dict:
    canonical = validate_sport(sport)
    selected = [case for case in cases if validate_sport(case.sport) == canonical]
    counts = _empty_counts(canonical)
    for case in selected:
        result = classify_case(case)
        counts["total"] += 1
        counts[_status_key(result["row_status"])] += 1
        counts["leaked_equal"] += result["equal_count"]
        counts["leaked_after"] += result["after_count"]
        counts["usable_feature_count"] += result["usable_feature_count"]
        counts["total_feature_count"] += result["feature_count"]
    return counts


def audit_cases(cases_by_sport: Mapping[str, Sequence[AuditCase]]) -> dict[str, dict]:
    return {
        sport: audit_sport(sport, cases_by_sport.get(sport, ()))
        for sport in CORE_SPORTS
    }


def _probe_case(
    *,
    quote_text: str = "2026-11-15T15:00:00",
    features: tuple[tuple[str, str | None], ...],
    index: int = 1,
) -> AuditCase:
    quote = dt.datetime.fromisoformat(quote_text)
    return AuditCase(
        case_id=f"PROBE-{index:02d}",
        synthetic=SYNTHETIC_LABEL,
        sport="NBA",
        date=quote.date(),
        quote_timestamp=quote,
        features=tuple(
            FeatureTime(
                name=name,
                timestamp=None if text is None else dt.datetime.fromisoformat(text),
            )
            for name, text in features
        ),
    )


def run_rule_checks(cases_by_sport: Mapping[str, Sequence[AuditCase]]) -> list[dict]:
    """Run direct boundary probes plus checks over the independent grid."""
    probes = [
        ("strictly_before_usable", _probe_case(
            features=(("f", "2026-11-15T14:59:59.999999"),), index=1
        ), STATUS_USABLE),
        ("equal_leaked", _probe_case(
            features=(("f", "2026-11-15T15:00:00"),), index=2
        ), STATUS_LEAKED),
        ("after_leaked", _probe_case(
            features=(("f", "2026-11-15T15:00:00.000001"),), index=3
        ), STATUS_LEAKED),
        ("missing_rejected", _probe_case(
            features=(("f", None),), index=4
        ), STATUS_MISSING),
        ("multi_all_before_usable", _probe_case(
            features=(("f1", "2026-11-15T12:00:00"), ("f2", "2026-11-15T14:59:59")),
            index=5,
        ), STATUS_USABLE),
        ("multi_one_leak_rejected", _probe_case(
            features=(("f1", "2026-11-15T14:00:00"), ("f2", "2026-11-15T15:00:00")),
            index=6,
        ), STATUS_LEAKED),
        ("multi_one_missing_rejected", _probe_case(
            features=(("f1", "2026-11-15T14:00:00"), ("f2", None)),
            index=7,
        ), STATUS_MISSING),
    ]
    checks: list[dict] = []
    for name, probe, expected in probes:
        observed = classify_case(probe)["row_status"]
        checks.append({
            "check": name,
            "passed": observed == expected,
            "detail": f"expected {expected}, observed {observed}",
        })

    usable_violations = 0
    leak_violations = 0
    missing_violations = 0
    date_violations = 0
    for sport in CORE_SPORTS:
        for case in cases_by_sport.get(sport, ()):
            result = classify_case(case)
            status = result["row_status"]
            if case.date > LAST_ALLOWED_DATE or HOLDOUT_START <= case.date <= HOLDOUT_END:
                date_violations += 1
            if status == STATUS_USABLE:
                if not all(
                    feature.timestamp is not None
                    and feature.timestamp < case.quote_timestamp
                    for feature in case.features
                ):
                    usable_violations += 1
            elif status == STATUS_LEAKED:
                if not any(
                    feature.timestamp is not None
                    and feature.timestamp >= case.quote_timestamp
                    for feature in case.features
                ):
                    leak_violations += 1
            elif status == STATUS_MISSING:
                if not any(feature.timestamp is None for feature in case.features):
                    missing_violations += 1
    checks.append({
        "check": "grid_usable_only_if_all_strictly_before",
        "passed": usable_violations == 0,
        "detail": f"violations={usable_violations}",
    })
    checks.append({
        "check": "grid_leaked_has_at_or_after_quote_feature",
        "passed": leak_violations == 0,
        "detail": f"violations={leak_violations}",
    })
    checks.append({
        "check": "grid_missing_has_missing_feature",
        "passed": missing_violations == 0,
        "detail": f"violations={missing_violations}",
    })
    checks.append({
        "check": "grid_dates_within_ceiling_and_outside_holdout",
        "passed": date_violations == 0,
        "detail": f"violations={date_violations}",
    })
    # Confirm per-sport counts partition each sport's grid without pooling.
    partition_ok = True
    for sport in CORE_SPORTS:
        cases = cases_by_sport.get(sport, ())
        counts = audit_sport(sport, cases)
        if counts["total"] != len(cases):
            partition_ok = False
        if counts["usable"] + counts["leaked"] + counts["missing"] != counts["total"]:
            partition_ok = False
    checks.append({
        "check": "per_sport_partition_no_pooling",
        "passed": partition_ok,
        "detail": f"violations={0 if partition_ok else 1}",
    })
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


def case_rows(cases: Iterable[AuditCase]) -> list[dict]:
    rows: list[dict] = []
    for case in cases:
        result = classify_case(case)
        first = case.features[0]
        second = case.features[1] if len(case.features) > 1 else None
        rows.append({
            "case_id": result["case_id"],
            "sport": result["sport"],
            "synthetic": result["synthetic"],
            "date": result["date"],
            "quote_timestamp": result["quote_timestamp"],
            "feature_count": result["feature_count"],
            "feature_1_name": first.name,
            "feature_1_timestamp": "" if first.timestamp is None else first.timestamp.isoformat(),
            "feature_2_name": "" if second is None else second.name,
            "feature_2_timestamp": (
                "" if second is None or second.timestamp is None else second.timestamp.isoformat()
            ),
            "all_features_strictly_before_quote": (
                "yes" if result["all_features_strictly_before_quote"] else "no"
            ),
            "usable_feature_count": result["usable_feature_count"],
            "row_status": result["row_status"],
            "rejection_reasons": result["rejection_reasons"],
        })
    return rows


def csv_fields() -> list[str]:
    return [
        "case_id",
        "sport",
        "synthetic",
        "date",
        "quote_timestamp",
        "feature_count",
        "feature_1_name",
        "feature_1_timestamp",
        "feature_2_name",
        "feature_2_timestamp",
        "all_features_strictly_before_quote",
        "usable_feature_count",
        "row_status",
        "rejection_reasons",
    ]


def write_cases_csv(path: Path, cases: Iterable[AuditCase]) -> None:
    rows = case_rows(cases)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _parse_optional_timestamp(text: str | None) -> dt.datetime | None:
    stripped = (text or "").strip()
    if not stripped:
        return None
    return dt.datetime.fromisoformat(stripped)


def recount_row_dicts(rows: Iterable[Mapping[str, str]]) -> dict:
    """Independently reclassify Lane-51-shaped CSV rows from timestamps only."""
    counts = {sport: _empty_counts(sport) for sport in CORE_SPORTS}
    row_count = 0
    mismatches: list[str] = []
    for row in rows:
        row_count += 1
        sport = validate_sport(row["sport"])
        date = validate_date(dt.date.fromisoformat(row["date"]))
        quote = validate_timestamp(
            dt.datetime.fromisoformat(row["quote_timestamp"]), "quote_timestamp"
        )
        feature_count = int(row["feature_count"])
        features: list[FeatureTime] = []
        for index in range(1, feature_count + 1):
            name_key = f"feature_{index}_name"
            timestamp_key = f"feature_{index}_timestamp"
            name = row.get(name_key, "").strip() or f"feature_{index}"
            features.append(FeatureTime(name, _parse_optional_timestamp(row.get(timestamp_key))))
        case = validate_case(
            AuditCase(
                case_id=row.get("case_id", f"row-{row_count}"),
                synthetic=row.get("synthetic", ""),
                sport=sport,
                date=date,
                quote_timestamp=quote,
                features=tuple(features),
            )
        )
        result = classify_case(case)
        bucket = counts[sport]
        bucket["total"] += 1
        bucket[_status_key(result["row_status"])] += 1
        bucket["leaked_equal"] += result["equal_count"]
        bucket["leaked_after"] += result["after_count"]
        bucket["usable_feature_count"] += result["usable_feature_count"]
        bucket["total_feature_count"] += result["feature_count"]
        reported_status = row.get("row_status", "")
        if reported_status and reported_status != result["row_status"]:
            mismatches.append(case.case_id)
    return {
        "available": True,
        "rows": row_count,
        "counts": counts,
        "recomputed_status_mismatches": mismatches,
    }


def recount_lane51_csv(path: Path) -> dict:
    if not path.is_file():
        return {
            "available": False,
            "rows": 0,
            "counts": {sport: _empty_counts(sport) for sport in CORE_SPORTS},
            "recomputed_status_mismatches": [],
            "matches_reported": False,
            "mismatched_sports": list(CORE_SPORTS),
        }
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    result = recount_row_dicts(rows)
    mismatched_sports = []
    for sport in CORE_SPORTS:
        got = result["counts"][sport]
        expected = LANE51_REPORTED_COUNTS[sport]
        if (
            got["usable"] != expected["usable"]
            or got["leaked"] != expected["leaked"]
            or got["missing"] != expected["missing"]
            or got["total"] != expected["total"]
        ):
            mismatched_sports.append(sport)
    result["mismatched_sports"] = mismatched_sports
    result["matches_reported"] = (
        not mismatched_sports and not result["recomputed_status_mismatches"]
    )
    return result


def _pct(part: int, total: int) -> str:
    if total == 0:
        return "n/a"
    return f"{100.0 * part / total:.1f}%"


def build_report(
    grid_audit: Mapping[str, Mapping],
    checks: Sequence[Mapping],
    verdict: str,
    lane51_recount: Mapping,
) -> str:
    lines: list[str] = []
    lines.append("# Lane 54 — Independent synthetic audit of Lane 51 feature-timing check")
    lines.append("")
    lines.append(
        "**All cases and every metric in this report are SYNTHETIC.** Research only. "
        "No bets, no live database access, and no real out-of-sample edge is claimed. "
        "This synthetic audit cannot establish a real out-of-sample edge. Nothing goes "
        "live without Blaine's approval."
    )
    lines.append("")
    lines.append(f"## Verdict on the timing rules: **{verdict}**")
    lines.append("")
    lines.append(
        "The timing rules were independently reimplemented and checked with direct "
        "boundary probes plus an independent per-sport synthetic grid. Lane 51 reported "
        f"usable/leaked/missing counts and {LANE51_REPORTED_TEST_COUNT}/23 tests; the "
        "independent grid here is allowed to differ in row counts. The verdict assesses "
        "the timing rules themselves: a feature is usable only if its timestamp is "
        "strictly before quote; equality or later is leakage; missing timestamps are "
        "rejected; sports are not pooled; synthetic dates stay on/before 2026-12-26 and "
        "outside the 2026-12-28..2027-02-25 holdout window."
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
    lines.append("## Independent Lane 54 grid counts (synthetic)")
    lines.append("")
    lines.append(
        "| Sport | Total rows | Usable | Leaked | Missing timestamp | "
        "Leaked equal | Leaked after | Usable rate |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    totals = {"total": 0, "usable": 0, "leaked": 0, "missing": 0, "leaked_equal": 0, "leaked_after": 0}
    for sport in CORE_SPORTS:
        row = grid_audit[sport]
        for key in totals:
            totals[key] += row[key]
        lines.append(
            f"| {sport} | {row['total']} | {row['usable']} | {row['leaked']} | "
            f"{row['missing']} | {row['leaked_equal']} | {row['leaked_after']} | "
            f"{_pct(row['usable'], row['total'])} |"
        )
    lines.append(
        f"| **All sports (display sum only, not pooled)** | **{totals['total']}** | "
        f"**{totals['usable']}** | **{totals['leaked']}** | **{totals['missing']}** | "
        f"**{totals['leaked_equal']}** | **{totals['leaked_after']}** | "
        f"**{_pct(totals['usable'], totals['total'])}** |"
    )
    lines.append("")
    lines.append("## Lane 51 reported counts vs primary-source recount vs Lane 54 grid")
    lines.append("")
    lines.append(
        "| Sport | Lane 51 reported (U/L/M) | Lane 51 CSV recount (U/L/M) | "
        "Lane 54 independent (U/L/M) | Reported rule check |"
    )
    lines.append("|---|---|---|---|---|")
    recount_available = bool(lane51_recount.get("available"))
    for sport in CORE_SPORTS:
        reported = LANE51_REPORTED_COUNTS[sport]
        reported_text = (
            f"{reported['usable']}/{reported['leaked']}/{reported['missing']} "
            f"(n={reported['total']})"
        )
        if recount_available:
            got = lane51_recount["counts"][sport]
            recount_text = (
                f"{got['usable']}/{got['leaked']}/{got['missing']} (n={got['total']})"
            )
            match = sport not in lane51_recount.get("mismatched_sports", ())
            match_text = "MATCH" if match else "MISMATCH"
        else:
            recount_text = "not available"
            match_text = "not available"
        grid = grid_audit[sport]
        grid_text = f"{grid['usable']}/{grid['leaked']}/{grid['missing']} (n={grid['total']})"
        lines.append(f"| {sport} | {reported_text} | {recount_text} | {grid_text} | {match_text} |")
    lines.append("")
    if recount_available:
        if lane51_recount.get("matches_reported"):
            lines.append(
                "The Lane 51 CSV was independently reclassified from its timestamps. "
                "Its per-sport usable/leaked/missing counts match Lane 51's reported "
                "counts, and no row_status contradicted the independent reclassification."
            )
        else:
            lines.append(
                "The Lane 51 CSV recount did not fully match Lane 51's reported counts "
                f"(mismatched sports: {lane51_recount.get('mismatched_sports')}; "
                f"status mismatches: {len(lane51_recount.get('recomputed_status_mismatches', []))})."
            )
    else:
        lines.append(
            "The Lane 51 CSV was not present beside this output folder, so the recount "
            "was skipped; the verdict relies only on the independent Lane 54 grid and probes."
        )
    lines.append("")
    lines.append("## Method and scope")
    lines.append("")
    lines.append(
        "- Independent deterministic generator and classifier in `audit_lane51.py`; "
        "`audit_cases.csv` contains every Lane 54 synthetic case with timestamps, "
        "row status, and rejection reasons."
    )
    lines.append(
        "- Multi-feature rows are usable only when every feature is present and strictly "
        "before quote. A leaked feature makes the row LEAKED even if another feature is "
        "missing; all rejection details remain recorded."
    )
    lines.append(
        "- All six core sports are audited separately with no pooling. Soccer, tennis, "
        "and UFC are rejected by the sport gate."
    )
    lines.append(
        "- The shelved slow-price idea is skipped. No Kalshi combo tickets or Dabble "
        "slips are constructed; no Protected Picks setting, *PROT marking, 16-leg Dabble "
        "slip, dollar stake, or ceiling-rung exposure logic is exercised by this "
        "timestamp-only audit."
    )
    lines.append(
        "- This is a read-only, synthetic timing-rule audit, not a live model change. "
        "It cannot establish a real out-of-sample edge; any candidate change requires "
        "a separately preregistered forward test."
    )
    lines.append("")
    return "\n".join(lines)


def write_report(
    path: Path,
    grid_audit: Mapping[str, Mapping],
    checks: Sequence[Mapping],
    verdict: str,
    lane51_recount: Mapping,
) -> None:
    path.write_text(
        build_report(grid_audit, checks, verdict, lane51_recount),
        encoding="utf-8",
        newline="\n",
    )


def run(output_dir: Path) -> dict:
    cases_by_sport = generate_all_cases()
    grid_audit = audit_cases(cases_by_sport)
    checks = run_rule_checks(cases_by_sport)
    verdict = verdict_from_checks(checks)
    lane51_csv = Path(__file__).resolve().parent.parent / "lane51" / "feature_cases.csv"
    lane51_recount = recount_lane51_csv(lane51_csv)
    all_cases = [case for sport in CORE_SPORTS for case in cases_by_sport[sport]]
    output_dir.mkdir(parents=True, exist_ok=True)
    write_cases_csv(output_dir / "audit_cases.csv", all_cases)
    write_report(output_dir / "REPORT.md", grid_audit, checks, verdict, lane51_recount)
    return {
        "verdict": verdict,
        "grid_audit": grid_audit,
        "checks": checks,
        "lane51_recount": lane51_recount,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lane 54 independent synthetic audit of Lane 51 feature timing"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="directory for REPORT.md and audit_cases.csv",
    )
    args = parser.parse_args(argv)
    result = run(args.output_dir)
    print(f"Verdict: {result['verdict']} (synthetic timing rules)")
    for sport in CORE_SPORTS:
        row = result["grid_audit"][sport]
        print(
            f"{sport}: usable={row['usable']} leaked={row['leaked']} "
            f"missing={row['missing']} total={row['total']} (synthetic)"
        )
    recount = result["lane51_recount"]
    if recount.get("available"):
        print(
            "Lane51 CSV recount matches reported counts: "
            f"{'yes' if recount.get('matches_reported') else 'no'}"
        )
    else:
        print("Lane51 CSV recount not available")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
