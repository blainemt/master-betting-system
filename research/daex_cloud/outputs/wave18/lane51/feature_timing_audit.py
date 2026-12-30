#!/usr/bin/env python3
"""Lane 51 synthetic feature-timing audit for the core six sports.

Research only. Every row and every metric is SYNTHETIC. This module checks
whether synthetic candidate feature timestamps are strictly before their quote
timestamps. It never touches a live database and never places a bet.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import random
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Sequence

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
LAST_ALLOWED_DATE = dt.date(2026, 12, 26)
HOLDOUT_START = dt.date(2026, 12, 28)
HOLDOUT_END = dt.date(2027, 2, 25)
SYNTHETIC_LABEL = "SYNTHETIC"

STATUS_USABLE = "USABLE"
STATUS_LEAKED = "LEAKED"
STATUS_MISSING = "MISSING_TIMESTAMP"
ROW_STATUSES = (STATUS_USABLE, STATUS_LEAKED, STATUS_MISSING)

# Synthetic season windows, all ending on or before 2026-12-26.
SPORT_WINDOWS: dict[str, tuple[str, str]] = {
    "NBA": ("2026-10-20", "2026-12-26"),
    "NFL": ("2026-09-10", "2026-12-26"),
    "NHL": ("2026-10-06", "2026-12-26"),
    "NCAAB": ("2026-11-02", "2026-12-26"),
    "NCAAF": ("2026-08-27", "2026-11-28"),
    "MLB": ("2026-04-01", "2026-10-05"),
}

SPORT_SEEDS = {
    "NBA": 5101,
    "NFL": 5102,
    "NHL": 5103,
    "NCAAB": 5104,
    "NCAAF": 5105,
    "MLB": 5106,
}

SPORT_REPEATS = {
    "NBA": 3,
    "NFL": 2,
    "NHL": 2,
    "NCAAB": 3,
    "NCAAF": 2,
    "MLB": 3,
}

FEATURE_NAMES = (
    "form_window",
    "injury_report",
    "lineup_confirmed",
    "pace_proxy",
    "weather_proxy",
    "rest_days",
    "travel_spot",
    "bullpen_usage",
)

SCENARIOS = (
    "usable_single",
    "usable_boundary",
    "equal_single",
    "after_single",
    "missing_single",
    "multi_all_before",
    "multi_one_after",
    "multi_one_missing",
)


@dataclass(frozen=True)
class FeatureTimestamp:
    name: str
    timestamp: dt.datetime | None


@dataclass(frozen=True)
class FeatureCase:
    case_id: str
    synthetic: str
    sport: str
    date: dt.date
    quote_timestamp: dt.datetime
    features: tuple[FeatureTimestamp, ...]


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


def validate_timestamp(value: dt.datetime, field: str) -> dt.datetime:
    if not isinstance(value, dt.datetime):
        raise ValueError(f"{field} must be a datetime.datetime")
    if value.tzinfo is not None:
        raise ValueError(f"{field} must be a naive synthetic timestamp")
    validate_date(value.date())
    return value


def validate_case(case: FeatureCase) -> FeatureCase:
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


def classify_case(case: FeatureCase) -> dict:
    """Apply the strict as-of rule to one synthetic case.

    Precedence for row status when multiple features exist:
    1. LEAKED if any present feature timestamp is equal to or after quote;
    2. MISSING_TIMESTAMP if any feature timestamp is missing;
    3. USABLE only when every feature timestamp is strictly before quote.
    All rejection details are retained in rejection_reasons.
    """
    validate_case(case)
    quote = case.quote_timestamp
    usable_names: list[str] = []
    equal_names: list[str] = []
    after_names: list[str] = []
    missing_names: list[str] = []
    for feature in case.features:
        if feature.timestamp is None:
            missing_names.append(feature.name)
        elif feature.timestamp < quote:
            usable_names.append(feature.name)
        elif feature.timestamp == quote:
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
        "usable_feature_count": len(usable_names),
        "usable_feature_names": usable_names,
        "equal_count": len(equal_names),
        "after_count": len(after_names),
        "missing_count": len(missing_names),
        "row_status": status,
        "rejection_reasons": "; ".join(reasons),
    }


def _date_pool(start_text: str, end_text: str) -> tuple[dt.date, ...]:
    start = validate_date(dt.date.fromisoformat(start_text))
    end = validate_date(dt.date.fromisoformat(end_text))
    if end < start:
        raise ValueError("date window end precedes start")
    dates: list[dt.date] = []
    cursor = start
    while cursor <= end:
        dates.append(cursor)
        cursor += dt.timedelta(days=1)
    return tuple(dates)


def _build_case(
    *,
    case_id: str,
    sport: str,
    date: dt.date,
    quote: dt.datetime,
    features: Iterable[FeatureTimestamp],
) -> FeatureCase:
    return FeatureCase(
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
) -> tuple[FeatureCase, ...]:
    canonical = validate_sport(sport)
    if repeats <= 0:
        raise ValueError("repeats must be positive")
    dates = _date_pool(window[0], window[1])
    rng = random.Random(seed)
    cases: list[FeatureCase] = []
    index = 0
    for _ in range(repeats):
        for scenario in SCENARIOS:
            index += 1
            date = validate_date(rng.choice(dates))
            hour = rng.randint(12, 18)
            minute = rng.choice((0, 15, 30, 45))
            quote = dt.datetime(date.year, date.month, date.day, hour, minute, 0)
            first_name = rng.choice(FEATURE_NAMES)
            second_name = rng.choice([name for name in FEATURE_NAMES if name != first_name])
            if scenario == "usable_single":
                features = [
                    FeatureTimestamp(first_name, quote - dt.timedelta(minutes=30)),
                ]
            elif scenario == "usable_boundary":
                features = [
                    FeatureTimestamp(first_name, quote - dt.timedelta(seconds=1)),
                ]
            elif scenario == "equal_single":
                features = [FeatureTimestamp(first_name, quote)]
            elif scenario == "after_single":
                features = [
                    FeatureTimestamp(first_name, quote + dt.timedelta(minutes=5)),
                ]
            elif scenario == "missing_single":
                features = [FeatureTimestamp(first_name, None)]
            elif scenario == "multi_all_before":
                features = [
                    FeatureTimestamp(first_name, quote - dt.timedelta(hours=2)),
                    FeatureTimestamp(second_name, quote - dt.timedelta(minutes=5)),
                ]
            elif scenario == "multi_one_after":
                features = [
                    FeatureTimestamp(first_name, quote - dt.timedelta(hours=1)),
                    FeatureTimestamp(second_name, quote + dt.timedelta(seconds=1)),
                ]
            elif scenario == "multi_one_missing":
                features = [
                    FeatureTimestamp(first_name, quote - dt.timedelta(minutes=30)),
                    FeatureTimestamp(second_name, None),
                ]
            else:
                raise ValueError(f"unknown scenario {scenario!r}")
            case = _build_case(
                case_id=f"SYN-L51-{canonical}-{index:03d}",
                sport=canonical,
                date=date,
                quote=quote,
                features=features,
            )
            cases.append(validate_case(case))
    return tuple(cases)


@lru_cache(maxsize=None)
def _default_sport_cases(sport: str) -> tuple[FeatureCase, ...]:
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
) -> tuple[FeatureCase, ...]:
    canonical = validate_sport(sport)
    if seed is None and repeats is None and window is None:
        return _default_sport_cases(canonical)
    return _generate_sport_cases_impl(
        canonical,
        seed=SPORT_SEEDS[canonical] if seed is None else seed,
        repeats=SPORT_REPEATS[canonical] if repeats is None else repeats,
        window=SPORT_WINDOWS[canonical] if window is None else window,
    )


def generate_all_cases() -> dict[str, tuple[FeatureCase, ...]]:
    return {sport: generate_sport_cases(sport) for sport in CORE_SPORTS}


def audit_sport(sport: str, cases: Iterable[FeatureCase]) -> dict:
    canonical = validate_sport(sport)
    selected = [case for case in cases if validate_sport(case.sport) == canonical]
    counts = {
        "sport": canonical,
        "synthetic": SYNTHETIC_LABEL,
        "total": 0,
        STATUS_USABLE: 0,
        STATUS_LEAKED: 0,
        STATUS_MISSING: 0,
        "leaked_equal": 0,
        "leaked_after": 0,
        "usable_feature_count": 0,
        "total_feature_count": 0,
    }
    for case in selected:
        result = classify_case(case)
        counts["total"] += 1
        counts[result["row_status"]] += 1
        counts["leaked_equal"] += result["equal_count"]
        counts["leaked_after"] += result["after_count"]
        counts["usable_feature_count"] += result["usable_feature_count"]
        counts["total_feature_count"] += result["feature_count"]
    return counts


def audit_cases(cases_by_sport: dict[str, Sequence[FeatureCase]]) -> dict[str, dict]:
    return {
        sport: audit_sport(sport, cases_by_sport.get(sport, ()))
        for sport in CORE_SPORTS
    }


def case_rows(cases: Iterable[FeatureCase]) -> list[dict]:
    rows: list[dict] = []
    for case in cases:
        classified = classify_case(case)
        features = case.features
        first = features[0]
        second = features[1] if len(features) > 1 else None
        rows.append(
            {
                "case_id": classified["case_id"],
                "sport": classified["sport"],
                "synthetic": classified["synthetic"],
                "date": classified["date"],
                "quote_timestamp": classified["quote_timestamp"],
                "feature_count": classified["feature_count"],
                "feature_1_name": first.name,
                "feature_1_timestamp": "" if first.timestamp is None else first.timestamp.isoformat(),
                "feature_2_name": "" if second is None else second.name,
                "feature_2_timestamp": (
                    "" if second is None or second.timestamp is None else second.timestamp.isoformat()
                ),
                "usable_feature_count": classified["usable_feature_count"],
                "row_status": classified["row_status"],
                "rejection_reasons": classified["rejection_reasons"],
            }
        )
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
        "usable_feature_count",
        "row_status",
        "rejection_reasons",
    ]


def write_cases_csv(path: Path, cases: Iterable[FeatureCase]) -> None:
    rows = case_rows(cases)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _pct(numerator: int, denominator: int) -> str:
    if denominator == 0:
        return "n/a"
    return f"{100.0 * numerator / denominator:.1f}%"


def build_report(audit: dict[str, dict]) -> str:
    lines: list[str] = []
    lines.append("# Lane 51 — Synthetic feature-timing audit, core 6 sports")
    lines.append("")
    lines.append(
        "**All cases and every metric in this report are SYNTHETIC.** Research only. "
        "No bets, no live database access, and no real out-of-sample edge is claimed. "
        "This synthetic audit cannot establish a real out-of-sample edge. Nothing goes "
        "live without Blaine's approval."
    )
    lines.append("")
    lines.append("## Rules checked")
    lines.append("")
    lines.append(
        "- Core six sports only, audited separately with no pooling: NBA, NFL, NHL, "
        "NCAAB, NCAAF, MLB. Soccer, tennis, and UFC are rejected."
    )
    lines.append(
        "- Synthetic dates only on/before 2026-12-26. The holdout window "
        "2026-12-28 through 2027-02-25 (Dec 28 2026 through Feb 25 2027) is untouched "
        "and explicitly rejected by the date gate."
    )
    lines.append(
        "- A feature is usable only when its timestamp is strictly before the quote "
        "timestamp (`feature_ts < quote_ts`)."
    )
    lines.append(
        "- A feature timestamp equal to or after the quote timestamp is leakage and is "
        "rejected. Missing feature timestamps are rejected."
    )
    lines.append(
        "- A case may have one or more features. It is USABLE only when every feature "
        "is present and strictly before quote. If any present feature is at/after quote, "
        "the row is LEAKED; otherwise, if any feature is missing, the row is "
        "MISSING_TIMESTAMP. All individual rejection reasons are retained in "
        "`feature_cases.csv`."
    )
    lines.append(
        "- The shelved slow-price idea is skipped. No Kalshi combo tickets or Dabble "
        "slips are constructed; no Protected Picks setting, *PROT marking, 16-leg Dabble "
        "slip, dollar stake, or ceiling-rung exposure logic is exercised by this "
        "timestamp-only audit."
    )
    lines.append("")
    lines.append("## Per-sport row counts (synthetic)")
    lines.append("")
    lines.append(
        "| Sport | Total rows | Usable | Leaked | Missing timestamp | "
        "Leaked equal | Leaked after | Usable rate |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    totals = {
        "total": 0,
        STATUS_USABLE: 0,
        STATUS_LEAKED: 0,
        STATUS_MISSING: 0,
        "leaked_equal": 0,
        "leaked_after": 0,
    }
    for sport in CORE_SPORTS:
        row = audit[sport]
        for key in totals:
            totals[key] += row[key]
        lines.append(
            "| "
            + " | ".join(
                [
                    sport,
                    str(row["total"]),
                    str(row[STATUS_USABLE]),
                    str(row[STATUS_LEAKED]),
                    str(row[STATUS_MISSING]),
                    str(row["leaked_equal"]),
                    str(row["leaked_after"]),
                    _pct(row[STATUS_USABLE], row["total"]),
                ]
            )
            + " |"
        )
    lines.append(
        "| **All sports (counts only, not pooled)** | "
        + " | ".join(
            [
                f"**{totals['total']}**",
                f"**{totals[STATUS_USABLE]}**",
                f"**{totals[STATUS_LEAKED]}**",
                f"**{totals[STATUS_MISSING]}**",
                f"**{totals['leaked_equal']}**",
                f"**{totals['leaked_after']}**",
                f"**{_pct(totals[STATUS_USABLE], totals['total'])}**",
            ]
        )
        + " |"
    )
    lines.append("")
    lines.append(
        "Counts are reported per sport; the final row is a display sum only and is not "
        "used for any pooled inference."
    )
    lines.append("")
    lines.append("## Method and interpretation")
    lines.append("")
    lines.append(
        "`feature_timing_audit.py` deterministically generates synthetic pregame cases "
        "per sport, each with a quote timestamp and one or two feature timestamps. "
        "Statuses are assigned solely by timestamp ordering and missingness, never by "
        "any label or outcome. `feature_cases.csv` records every case with its "
        "timestamps, row status, and rejection reasons. This is a leakage and as-of "
        "logic check only, not a live model change. Historical or synthetic timestamp "
        "checks cannot establish a real out-of-sample edge; any candidate change still "
        "requires a separately preregistered forward test."
    )
    lines.append("")
    return "\n".join(lines)


def write_report(path: Path, audit: dict[str, dict]) -> None:
    path.write_text(build_report(audit), encoding="utf-8", newline="\n")


def run(output_dir: Path) -> dict[str, dict]:
    cases_by_sport = generate_all_cases()
    audit = audit_cases(cases_by_sport)
    all_cases = [case for sport in CORE_SPORTS for case in cases_by_sport[sport]]
    output_dir.mkdir(parents=True, exist_ok=True)
    write_cases_csv(output_dir / "feature_cases.csv", all_cases)
    write_report(output_dir / "REPORT.md", audit)
    return audit


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lane 51 synthetic feature-timing audit, core 6 sports"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="directory for REPORT.md and feature_cases.csv",
    )
    args = parser.parse_args(argv)
    audit = run(args.output_dir)
    for sport in CORE_SPORTS:
        row = audit[sport]
        print(
            f"{sport}: usable={row[STATUS_USABLE]} leaked={row[STATUS_LEAKED]} "
            f"missing={row[STATUS_MISSING]} total={row['total']} (synthetic)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
