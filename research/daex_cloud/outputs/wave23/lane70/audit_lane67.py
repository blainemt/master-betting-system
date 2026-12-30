#!/usr/bin/env python3
"""Lane 70 independent synthetic audit of Lane 67 feature-timing availability."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path


CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
NON_CORE = ("SOCCER", "TENNIS", "UFC")
FIRST_FORBIDDEN_DATE = date(2026, 12, 27)
HOLDOUT_BEGIN = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)
SYNTH = "SYNTHETIC"
BASE = Path(__file__).resolve().parent
OUT_CSV = BASE / "timing_cases.csv"
ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?$")

FIELDS = (
    "sport",
    "row_id",
    "case_name",
    "synthetic_label",
    "feature_value",
    "feature_timestamp",
    "quote_timestamp",
    "status",
    "reason_codes",
    "synthetic",
)


@dataclass(frozen=True)
class FeatureCase:
    sport: str
    row_id: str
    case_name: str
    synthetic_label: str
    feature_value: float
    feature_timestamp: str | None
    quote_timestamp: str | None


def check_sport(value: object) -> tuple[str, str | None]:
    if not isinstance(value, str):
        return "", "non_core_sport"
    sport = value.strip().upper()
    if sport in CORE:
        return sport, None
    if sport in NON_CORE:
        return sport, "non_core_sport"
    return sport, "non_core_sport"


def parse_ts(value: object) -> tuple[datetime | None, str | None]:
    if value is None:
        return None, "missing_timestamp"
    if not isinstance(value, str):
        return None, "invalid_timestamp"
    text = value.strip()
    if not text:
        return None, "missing_timestamp"
    if not ISO_RE.fullmatch(text):
        return None, "invalid_timestamp"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None, "invalid_timestamp"
    return parsed, None


def date_problem(day: date) -> str | None:
    if HOLDOUT_BEGIN <= day <= HOLDOUT_END:
        return "holdout_date"
    if day >= FIRST_FORBIDDEN_DATE:
        return "date_on_or_after_cutoff"
    return None


def evaluate_case(case: FeatureCase) -> dict:
    reasons: list[str] = []
    _, sport_problem = check_sport(case.sport)
    if sport_problem:
        reasons.append(sport_problem)
    if case.synthetic_label != SYNTH:
        reasons.append("non_synthetic_label")

    feature_dt, feature_problem = parse_ts(case.feature_timestamp)
    quote_dt, quote_problem = parse_ts(case.quote_timestamp)
    if feature_problem:
        reasons.append(f"feature_{feature_problem}")
    if quote_problem:
        reasons.append(f"quote_{quote_problem}")

    for prefix, dt in (("feature", feature_dt), ("quote", quote_dt)):
        if dt is not None:
            problem = date_problem(dt.date())
            if problem:
                reasons.append(f"{prefix}_{problem}")

    if feature_dt is not None and quote_dt is not None:
        if feature_dt > quote_dt:
            reasons.append("feature_after_quote")
        elif feature_dt == quote_dt:
            reasons.append("feature_equals_quote")
        elif not feature_dt < quote_dt:
            reasons.append("feature_not_before_quote")

    deduped = list(dict.fromkeys(reasons))
    usable = not deduped
    return {
        "sport": str(case.sport).strip().upper() if isinstance(case.sport, str) else "",
        "row_id": case.row_id,
        "case_name": case.case_name,
        "synthetic_label": case.synthetic_label,
        "feature_value": case.feature_value,
        "feature_timestamp": "" if case.feature_timestamp is None else case.feature_timestamp,
        "quote_timestamp": "" if case.quote_timestamp is None else case.quote_timestamp,
        "status": "usable" if usable else "rejected",
        "reason_codes": ";".join(deduped),
        "synthetic": True,
    }


def fmt(dt: datetime) -> str:
    return dt.isoformat(timespec="microseconds")


def generate_cases() -> list[FeatureCase]:
    out: list[FeatureCase] = []
    for i, sport in enumerate(CORE):
        quote_edge = datetime(2026, 12, 26, 23, 59, 59, 999999)
        out.append(
            FeatureCase(
                sport, f"{sport}-U1", "usable_1us_before_quote_2026-12-26",
                SYNTH, round(0.65 + i * 0.02, 4),
                fmt(quote_edge - timedelta(microseconds=1)), fmt(quote_edge),
            )
        )
        quote_early = datetime(2026, 12, 5 + i, 13, 15, 30, 42)
        out.append(
            FeatureCase(
                sport, f"{sport}-U2", "usable_feature_10min_before_quote",
                SYNTH, round(0.55 + i * 0.02, 4),
                fmt(quote_early - timedelta(minutes=10)), fmt(quote_early),
            )
        )
        equal_dt = datetime(2026, 12, 8 + i, 14, 0, 0, 500000)
        out.append(
            FeatureCase(
                sport, f"{sport}-R1", "reject_equal_timestamps",
                SYNTH, 0.50, fmt(equal_dt), fmt(equal_dt),
            )
        )
        later_quote = datetime(2026, 12, 9 + i, 16, 30, 0, 250000)
        out.append(
            FeatureCase(
                sport, f"{sport}-R2", "reject_feature_after_quote",
                SYNTH, 0.50, fmt(later_quote + timedelta(microseconds=1)),
                fmt(later_quote),
            )
        )
        valid_quote = datetime(2026, 12, 11 + i, 18, 0, 0, 0)
        out.append(
            FeatureCase(
                sport, f"{sport}-R3", "reject_missing_feature_timestamp",
                SYNTH, 0.50, "", fmt(valid_quote),
            )
        )
        out.append(
            FeatureCase(
                sport, f"{sport}-R4", "reject_invalid_feature_timestamp",
                SYNTH, 0.50, "2026-12-99T25:99:99.999999", fmt(valid_quote),
            )
        )
        out.append(
            FeatureCase(
                sport, f"{sport}-R5", "reject_invalid_quote_timestamp",
                SYNTH, 0.50, fmt(valid_quote - timedelta(minutes=2)), "bad-quote-ts",
            )
        )
        out.append(
            FeatureCase(
                sport, f"{sport}-R6", "reject_non_synthetic_label",
                "MARKET", 0.50, fmt(valid_quote - timedelta(minutes=2)),
                fmt(valid_quote),
            )
        )
        out.append(
            FeatureCase(
                sport, f"{sport}-R7", "reject_quote_date_2026-12-27",
                SYNTH, 0.50, "2026-12-26T23:59:59.999999",
                "2026-12-27T12:00:00.000000",
            )
        )
        out.append(
            FeatureCase(
                sport, f"{sport}-R8", "reject_holdout_start_2026-12-28",
                SYNTH, 0.50, "2026-12-26T23:59:59.999999",
                "2026-12-28T12:00:00.000000",
            )
        )
        out.append(
            FeatureCase(
                sport, f"{sport}-R9", "reject_holdout_end_2027-02-25",
                SYNTH, 0.50, "2026-12-26T23:59:59.999999",
                "2027-02-25T18:00:00.000000",
            )
        )
    for j, sport in enumerate(NON_CORE):
        quote = datetime(2026, 12, 18 + j, 15, 0, 0, 0)
        out.append(
            FeatureCase(
                sport, f"{sport}-NC1", "reject_non_core_sport_valid_timing",
                SYNTH, 0.45, fmt(quote - timedelta(minutes=1)), fmt(quote),
            )
        )
    return out


def build_rows() -> list[dict]:
    return [evaluate_case(case) for case in generate_cases()]


def timing_rejection_codes() -> set[str]:
    return {
        "feature_equals_quote",
        "feature_after_quote",
        "feature_not_before_quote",
        "feature_missing_timestamp",
        "feature_invalid_timestamp",
        "quote_missing_timestamp",
        "quote_invalid_timestamp",
    }


def summarize(rows: list[dict]) -> dict:
    overall = {
        "total": len(rows),
        "usable": sum(row["status"] == "usable" for row in rows),
        "rejected": sum(row["status"] == "rejected" for row in rows),
    }
    by_sport = {}
    for sport in list(CORE) + list(NON_CORE):
        subset = [row for row in rows if row["sport"] == sport]
        by_sport[sport] = {
            "total": len(subset),
            "usable": sum(row["status"] == "usable" for row in subset),
            "rejected": sum(row["status"] == "rejected" for row in subset),
        }
    timing_codes = timing_rejection_codes()
    bad_timing_usable = [
        row
        for row in rows
        if row["status"] == "usable"
        and any(code in timing_codes for code in row["reason_codes"].split(";"))
    ]
    counts_match = (
        overall == {"total": 69, "usable": 12, "rejected": 57}
        and all(
            by_sport[s] == {"total": 11, "usable": 2, "rejected": 9}
            for s in CORE
        )
        and all(
            by_sport[s] == {"total": 1, "usable": 0, "rejected": 1}
            for s in NON_CORE
        )
    )
    if bad_timing_usable:
        verdict = "DISPUTED"
    elif counts_match:
        verdict = "REPRODUCED"
    else:
        verdict = "PARTIAL"
    return {
        "overall": overall,
        "by_sport": by_sport,
        "timing_rejections_marked_usable": len(bad_timing_usable),
        "counts_match_lane67": counts_match,
        "verdict": verdict,
    }


def write_cases(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rows = build_rows()
    summary = summarize(rows)
    write_cases(OUT_CSV, rows)
    print("SYNTHETIC Lane 70 audit of Lane 67 feature-timing availability")
    print(f"Wrote {len(rows)} timing rows to {OUT_CSV.name}")
    print(
        f"Overall: total={summary['overall']['total']} "
        f"usable={summary['overall']['usable']} "
        f"rejected={summary['overall']['rejected']}"
    )
    for sport, counts in summary["by_sport"].items():
        print(
            f"{sport}: total={counts['total']} usable={counts['usable']} "
            f"rejected={counts['rejected']}"
        )
    print(
        "Timing rejections marked usable: "
        f"{summary['timing_rejections_marked_usable']}"
    )
    print(f"Counts match Lane 67: {summary['counts_match_lane67']}")
    print(f"Verdict: {summary['verdict']}")
    print("All metrics are SYNTHETIC. Nothing is approved for live use.")


if __name__ == "__main__":
    main()
