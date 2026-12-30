#!/usr/bin/env python3
"""Lane 67 standalone synthetic feature-timing availability audit (research only)."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path


CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
BANNED_SPORTS = ("TENNIS", "UFC", "SOCCER")
LAST_SYNTH_DATE = date(2026, 12, 26)
CUTOFF_DATE = date(2026, 12, 27)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)
SYNTHETIC_LABEL = "SYNTHETIC"
OUT_DIR = Path(__file__).resolve().parent
CSV_PATH = OUT_DIR / "timing_cases.csv"
TIMESTAMP_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?$"
)

CSV_FIELDS = (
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
class TimingCase:
    sport: str
    row_id: str
    case_name: str
    synthetic_label: str
    feature_value: float
    feature_timestamp: str | None
    quote_timestamp: str | None


def validate_sport(value: object) -> tuple[str, str | None]:
    if not isinstance(value, str):
        return "", "non_core_sport"
    sport = value.strip().upper()
    if sport in CORE_SPORTS:
        return sport, None
    if sport in BANNED_SPORTS:
        return sport, "non_core_sport"
    return sport, "non_core_sport"


def parse_timestamp(value: object) -> tuple[datetime | None, str | None]:
    if value is None:
        return None, "missing_timestamp"
    if not isinstance(value, str):
        return None, "invalid_timestamp"
    text = value.strip()
    if not text:
        return None, "missing_timestamp"
    if not TIMESTAMP_RE.match(text):
        return None, "invalid_timestamp"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None, "invalid_timestamp"
    return parsed, None


def date_reason(day: date) -> str | None:
    if HOLDOUT_START <= day <= HOLDOUT_END:
        return "holdout_date"
    if day >= CUTOFF_DATE:
        return "date_on_or_after_cutoff"
    return None


def evaluate_case(case: TimingCase) -> dict:
    reasons: list[str] = []
    _, sport_reason = validate_sport(case.sport)
    if sport_reason:
        reasons.append(sport_reason)
    if case.synthetic_label != SYNTHETIC_LABEL:
        reasons.append("non_synthetic_label")

    feature_dt, feature_error = parse_timestamp(case.feature_timestamp)
    quote_dt, quote_error = parse_timestamp(case.quote_timestamp)
    if feature_error is not None:
        reasons.append(f"feature_{feature_error}")
    if quote_error is not None:
        reasons.append(f"quote_{quote_error}")

    if feature_dt is not None:
        reason = date_reason(feature_dt.date())
        if reason is not None:
            reasons.append(f"feature_{reason}")
    if quote_dt is not None:
        reason = date_reason(quote_dt.date())
        if reason is not None:
            reasons.append(f"quote_{reason}")

    if feature_dt is not None and quote_dt is not None:
        if feature_dt > quote_dt:
            reasons.append("feature_after_quote")
        elif feature_dt == quote_dt:
            reasons.append("feature_equals_quote")
        elif (quote_dt - feature_dt) < timedelta(0):
            reasons.append("feature_not_before_quote")

    # Remove duplicates while preserving order.
    unique_reasons = list(dict.fromkeys(reasons))
    usable = len(unique_reasons) == 0
    return {
        "sport": str(case.sport).strip().upper() if isinstance(case.sport, str) else "",
        "row_id": case.row_id,
        "case_name": case.case_name,
        "synthetic_label": case.synthetic_label,
        "feature_value": case.feature_value,
        "feature_timestamp": "" if case.feature_timestamp is None else case.feature_timestamp,
        "quote_timestamp": "" if case.quote_timestamp is None else case.quote_timestamp,
        "status": "usable" if usable else "rejected",
        "reason_codes": ";".join(unique_reasons),
        "synthetic": True,
    }


def _ts(value: datetime) -> str:
    return value.isoformat(timespec="microseconds")


def make_cases() -> list[TimingCase]:
    cases: list[TimingCase] = []
    for index, sport in enumerate(CORE_SPORTS):
        boundary_quote = datetime(2026, 12, 26, 23, 59, 59, 999999)
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-U1",
                case_name="usable_1us_before_quote_on_2026-12-26",
                synthetic_label=SYNTHETIC_LABEL,
                feature_value=round(0.70 + index * 0.01, 4),
                feature_timestamp=_ts(boundary_quote - timedelta(microseconds=1)),
                quote_timestamp=_ts(boundary_quote),
            )
        )
        normal_quote = datetime(2026, 12, 10 + index, 18, 30, 0, 250000)
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-U2",
                case_name="usable_feature_5min_before_quote",
                synthetic_label=SYNTHETIC_LABEL,
                feature_value=round(0.60 + index * 0.01, 4),
                feature_timestamp=_ts(normal_quote - timedelta(minutes=5)),
                quote_timestamp=_ts(normal_quote),
            )
        )
        equal_quote = datetime(2026, 12, 12 + index, 15, 0, 0, 123456)
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-R1",
                case_name="reject_equal_timestamps",
                synthetic_label=SYNTHETIC_LABEL,
                feature_value=0.55,
                feature_timestamp=_ts(equal_quote),
                quote_timestamp=_ts(equal_quote),
            )
        )
        after_quote = datetime(2026, 12, 13 + index, 16, 0, 0, 500000)
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-R2",
                case_name="reject_feature_after_quote",
                synthetic_label=SYNTHETIC_LABEL,
                feature_value=0.55,
                feature_timestamp=_ts(after_quote + timedelta(seconds=1)),
                quote_timestamp=_ts(after_quote),
            )
        )
        valid_quote = datetime(2026, 12, 14 + index, 17, 0, 0, 0)
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-R3",
                case_name="reject_missing_feature_timestamp",
                synthetic_label=SYNTHETIC_LABEL,
                feature_value=0.55,
                feature_timestamp="",
                quote_timestamp=_ts(valid_quote),
            )
        )
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-R4",
                case_name="reject_invalid_feature_timestamp",
                synthetic_label=SYNTHETIC_LABEL,
                feature_value=0.55,
                feature_timestamp="not-a-timestamp",
                quote_timestamp=_ts(valid_quote),
            )
        )
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-R5",
                case_name="reject_invalid_quote_timestamp",
                synthetic_label=SYNTHETIC_LABEL,
                feature_value=0.55,
                feature_timestamp=_ts(valid_quote - timedelta(minutes=1)),
                quote_timestamp="2026-13-40T25:61:00",
            )
        )
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-R6",
                case_name="reject_non_synthetic_label",
                synthetic_label="REAL",
                feature_value=0.55,
                feature_timestamp=_ts(valid_quote - timedelta(minutes=1)),
                quote_timestamp=_ts(valid_quote),
            )
        )
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-R7",
                case_name="reject_quote_date_2026-12-27",
                synthetic_label=SYNTHETIC_LABEL,
                feature_value=0.55,
                feature_timestamp="2026-12-26T23:59:59.999999",
                quote_timestamp="2026-12-27T12:00:00.000000",
            )
        )
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-R8",
                case_name="reject_holdout_start_quote_2026-12-28",
                synthetic_label=SYNTHETIC_LABEL,
                feature_value=0.55,
                feature_timestamp="2026-12-26T23:59:59.999999",
                quote_timestamp="2026-12-28T12:00:00.000000",
            )
        )
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-R9",
                case_name="reject_holdout_end_quote_2027-02-25",
                synthetic_label=SYNTHETIC_LABEL,
                feature_value=0.55,
                feature_timestamp="2026-12-26T23:59:59.999999",
                quote_timestamp="2027-02-25T18:00:00.000000",
            )
        )

    for index, sport in enumerate(BANNED_SPORTS):
        quote = datetime(2026, 12, 20 + index, 15, 0, 0, 0)
        cases.append(
            TimingCase(
                sport=sport,
                row_id=f"{sport}-NC1",
                case_name="reject_non_core_sport_valid_timing",
                synthetic_label=SYNTHETIC_LABEL,
                feature_value=0.50,
                feature_timestamp=_ts(quote - timedelta(minutes=1)),
                quote_timestamp=_ts(quote),
            )
        )
    return cases


def build_case_rows() -> list[dict]:
    return [evaluate_case(case) for case in make_cases()]


def summarize(rows: list[dict]) -> dict:
    overall = {
        "total": len(rows),
        "usable": sum(1 for row in rows if row["status"] == "usable"),
        "rejected": sum(1 for row in rows if row["status"] == "rejected"),
    }
    by_sport: dict[str, dict] = {}
    for sport in list(CORE_SPORTS) + list(BANNED_SPORTS):
        sport_rows = [row for row in rows if row["sport"] == sport]
        by_sport[sport] = {
            "total": len(sport_rows),
            "usable": sum(1 for row in sport_rows if row["status"] == "usable"),
            "rejected": sum(1 for row in sport_rows if row["status"] == "rejected"),
        }
    reason_counts: dict[str, int] = {}
    for row in rows:
        if row["status"] == "rejected":
            for code in row["reason_codes"].split(";"):
                if code:
                    reason_counts[code] = reason_counts.get(code, 0) + 1
    timing_reasons = {
        "feature_equals_quote",
        "feature_after_quote",
        "feature_not_before_quote",
        "feature_missing_timestamp",
        "feature_invalid_timestamp",
        "quote_missing_timestamp",
        "quote_invalid_timestamp",
    }
    timing_rejections_usable = [
        row
        for row in rows
        if row["status"] == "usable"
        and any(
            code in timing_reasons for code in row["reason_codes"].split(";")
        )
    ]
    return {
        "overall": overall,
        "by_sport": by_sport,
        "reason_counts": reason_counts,
        "timing_rejections_marked_usable": len(timing_rejections_usable),
    }


def write_cases(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rows = build_case_rows()
    summary = summarize(rows)
    write_cases(CSV_PATH, rows)
    print("SYNTHETIC Lane 67 feature-timing availability audit (research only)")
    print(f"Wrote {len(rows)} timing rows to {CSV_PATH.name}")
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
    print("All metrics are SYNTHETIC. Nothing is approved for live use.")


if __name__ == "__main__":
    main()
