#!/usr/bin/env python3
"""Lane 72 standalone synthetic paper validation of dollar stakes and sides."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path


CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
BANNED = ("SOCCER", "TENNIS", "UFC")
LAST_ALLOWED_DATE = date(2026, 12, 26)
CUTOFF_DATE = date(2026, 12, 27)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)
SYNTHETIC_LABEL = "SYNTHETIC"
PAPER_PASS = "PAPER_PASS"
PAPER_REJECT = "PAPER_REJECT"
PLACEMENT_MODE = "PAPER_ONLY"
LIVE_PLACEMENT_PATH = False
BASE = Path(__file__).resolve().parent
CSV_PATH = BASE / "validation_cases.csv"

FIELDS = (
    "sport",
    "row_id",
    "case_name",
    "synthetic_label",
    "stake_dollars",
    "side",
    "leg_type",
    "ticker",
    "date",
    "outcome",
    "reason_codes",
    "placement_mode",
    "synthetic",
)


@dataclass(frozen=True)
class PaperCase:
    sport: str
    row_id: str
    case_name: str
    synthetic_label: str
    stake_dollars: object
    side: object
    leg_type: str
    ticker: str
    date: str


def check_sport(value: object) -> tuple[str, str | None]:
    if not isinstance(value, str):
        return "", "non_core_sport"
    sport = value.strip().upper()
    if sport in CORE:
        return sport, None
    if sport in BANNED:
        return sport, "non_core_sport"
    return sport, "non_core_sport"


def check_stake(value: object) -> str | None:
    if value is None:
        return "missing_stake"
    if isinstance(value, bool):
        return "invalid_stake_bool"
    if not isinstance(value, (int, float)):
        return "invalid_stake_non_numeric"
    numeric = float(value)
    if not math.isfinite(numeric):
        return "invalid_stake_nonfinite"
    if numeric == 0.0:
        return "invalid_stake_zero"
    if numeric < 0.0:
        return "invalid_stake_negative"
    return None


def check_side(value: object) -> tuple[str, str | None]:
    if value == "YES" or value == "NO":
        return value, None
    if value is None:
        return "", "invalid_side"
    return str(value), "invalid_side"


def check_protection(side: str, leg_type: str, ticker: object) -> str | None:
    if side == "YES" and leg_type == "player_prop":
        if not isinstance(ticker, str) or not ticker.endswith("*PROT"):
            return "missing_or_invalid_prot_tag"
    return None


def check_date_field(value: object) -> tuple[str, str | None]:
    if not isinstance(value, str):
        return "" if value is None else str(value), "invalid_date"
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return value, "invalid_date"
    if day.isoformat() != value:
        return value, "invalid_date"
    if HOLDOUT_START <= day <= HOLDOUT_END:
        return value, "holdout_date"
    if day >= CUTOFF_DATE:
        return value, "date_on_or_after_cutoff"
    if day > LAST_ALLOWED_DATE:
        return value, "date_on_or_after_cutoff"
    return value, None


def evaluate_case(case: PaperCase) -> dict:
    reasons: list[str] = []
    sport_value, sport_problem = check_sport(case.sport)
    if sport_problem:
        reasons.append(sport_problem)
    if case.synthetic_label != SYNTHETIC_LABEL:
        reasons.append("non_synthetic_label")
    stake_problem = check_stake(case.stake_dollars)
    if stake_problem:
        reasons.append(stake_problem)
    side_value, side_problem = check_side(case.side)
    if side_problem:
        reasons.append(side_problem)
    prot_problem = check_protection(side_value, case.leg_type, case.ticker)
    if prot_problem:
        reasons.append(prot_problem)
    date_value, date_problem = check_date_field(case.date)
    if date_problem:
        reasons.append(date_problem)

    unique_reasons = list(dict.fromkeys(reasons))
    outcome = PAPER_PASS if not unique_reasons else PAPER_REJECT
    if case.stake_dollars is None:
        stake_text = ""
    else:
        stake_text = str(case.stake_dollars)
    return {
        "sport": sport_value,
        "row_id": case.row_id,
        "case_name": case.case_name,
        "synthetic_label": case.synthetic_label,
        "stake_dollars": stake_text,
        "side": "" if case.side is None else str(case.side),
        "leg_type": case.leg_type,
        "ticker": case.ticker,
        "date": date_value,
        "outcome": outcome,
        "reason_codes": ";".join(unique_reasons),
        "placement_mode": PLACEMENT_MODE,
        "synthetic": True,
    }


def generate_cases() -> list[PaperCase]:
    cases: list[PaperCase] = []
    for index, sport in enumerate(CORE):
        base_day = date(2026, 12, 10 + index).isoformat()
        ticker_base = f"KX{sport}-P01"
        cases.append(
            PaperCase(
                sport, f"{sport}-P1", "pass_yes_player_prop_10_dollars",
                SYNTHETIC_LABEL, 10.0, "YES", "player_prop",
                ticker_base + "*PROT", base_day,
            )
        )
        cases.append(
            PaperCase(
                sport, f"{sport}-P2", "pass_yes_player_prop_dec26_boundary_2_5_dollars",
                SYNTHETIC_LABEL, 2.5, "YES", "player_prop",
                f"KX{sport}-P02*PROT", "2026-12-26",
            )
        )
        cases.append(
            PaperCase(
                sport, f"{sport}-P3", "pass_no_player_prop_5_dollars_no_prot",
                SYNTHETIC_LABEL, 5.0, "NO", "player_prop",
                f"KX{sport}-P03", base_day,
            )
        )
        rejects = [
            ("R1", "reject_nan_stake", float("nan"), "YES", "player_prop", f"KX{sport}-R1*PROT", base_day, SYNTHETIC_LABEL),
            ("R2", "reject_inf_stake", float("inf"), "YES", "player_prop", f"KX{sport}-R2*PROT", base_day, SYNTHETIC_LABEL),
            ("R3", "reject_zero_stake", 0.0, "YES", "player_prop", f"KX{sport}-R3*PROT", base_day, SYNTHETIC_LABEL),
            ("R4", "reject_negative_stake", -5.0, "YES", "player_prop", f"KX{sport}-R4*PROT", base_day, SYNTHETIC_LABEL),
            ("R5", "reject_bool_stake_true", True, "YES", "player_prop", f"KX{sport}-R5*PROT", base_day, SYNTHETIC_LABEL),
            ("R6", "reject_bool_stake_false", False, "YES", "player_prop", f"KX{sport}-R6*PROT", base_day, SYNTHETIC_LABEL),
            ("R7", "reject_missing_stake", None, "YES", "player_prop", f"KX{sport}-R7*PROT", base_day, SYNTHETIC_LABEL),
            ("R8", "reject_non_numeric_stake", "25", "YES", "player_prop", f"KX{sport}-R8*PROT", base_day, SYNTHETIC_LABEL),
            ("R9", "reject_side_lowercase_yes", 10.0, "yes", "player_prop", f"KX{sport}-R9*PROT", base_day, SYNTHETIC_LABEL),
            ("R10", "reject_side_lowercase_no", 10.0, "no", "player_prop", f"KX{sport}-R10", base_day, SYNTHETIC_LABEL),
            ("R11", "reject_side_invalid", 10.0, "MAYBE", "player_prop", f"KX{sport}-R11*PROT", base_day, SYNTHETIC_LABEL),
            ("R12", "reject_yes_prop_missing_prot", 10.0, "YES", "player_prop", f"KX{sport}-R12", base_day, SYNTHETIC_LABEL),
            ("R13", "reject_yes_prop_lowercase_prot", 10.0, "YES", "player_prop", f"KX{sport}-R13*prot", base_day, SYNTHETIC_LABEL),
            ("R14", "reject_yes_prop_extra_tag", 10.0, "YES", "player_prop", f"KX{sport}-R14*PROTX", base_day, SYNTHETIC_LABEL),
            ("R15", "reject_date_2026_12_27", 10.0, "YES", "player_prop", f"KX{sport}-R15*PROT", "2026-12-27", SYNTHETIC_LABEL),
            ("R16", "reject_holdout_2026_12_28", 10.0, "YES", "player_prop", f"KX{sport}-R16*PROT", "2026-12-28", SYNTHETIC_LABEL),
            ("R17", "reject_holdout_2027_02_25", 10.0, "YES", "player_prop", f"KX{sport}-R17*PROT", "2027-02-25", SYNTHETIC_LABEL),
            ("R18", "reject_date_2027_02_26", 10.0, "YES", "player_prop", f"KX{sport}-R18*PROT", "2027-02-26", SYNTHETIC_LABEL),
            ("R19", "reject_non_synthetic_label", 10.0, "YES", "player_prop", f"KX{sport}-R19*PROT", base_day, "LIVE"),
        ]
        for suffix, name, stake, side, leg_type, ticker, day, label in rejects:
            cases.append(
                PaperCase(
                    sport, f"{sport}-{suffix}", name, label, stake,
                    side, leg_type, ticker, day,
                )
            )
    for j, sport in enumerate(BANNED):
        cases.append(
            PaperCase(
                sport, f"{sport}-NC1", "reject_non_core_sport_valid_otherwise",
                SYNTHETIC_LABEL, 10.0, "YES", "player_prop",
                f"KX{sport}-NC1*PROT", "2026-12-20",
            )
        )
    return cases


def build_rows() -> list[dict]:
    return [evaluate_case(case) for case in generate_cases()]


def summarize(rows: list[dict]) -> dict:
    overall = {
        "total": len(rows),
        "pass": sum(row["outcome"] == PAPER_PASS for row in rows),
        "reject": sum(row["outcome"] == PAPER_REJECT for row in rows),
    }
    by_sport = {}
    for sport in list(CORE) + list(BANNED):
        subset = [row for row in rows if row["sport"] == sport]
        by_sport[sport] = {
            "total": len(subset),
            "pass": sum(row["outcome"] == PAPER_PASS for row in subset),
            "reject": sum(row["outcome"] == PAPER_REJECT for row in subset),
        }
    return {
        "overall": overall,
        "by_sport": by_sport,
        "live_placement_path": LIVE_PLACEMENT_PATH,
        "placement_mode": PLACEMENT_MODE,
    }


def placement_capability() -> dict:
    return {
        "placement_mode": PLACEMENT_MODE,
        "live_placement_path": LIVE_PLACEMENT_PATH,
        "paper_only_validation": True,
        "outcomes": (PAPER_PASS, PAPER_REJECT),
    }


def write_cases(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rows = build_rows()
    summary = summarize(rows)
    write_cases(CSV_PATH, rows)
    print("SYNTHETIC Lane 72 paper stake/side validation (research only)")
    print(f"Wrote {len(rows)} validation rows to {CSV_PATH.name}")
    print(
        f"Overall: total={summary['overall']['total']} "
        f"pass={summary['overall']['pass']} reject={summary['overall']['reject']}"
    )
    for sport, counts in summary["by_sport"].items():
        print(
            f"{sport}: total={counts['total']} pass={counts['pass']} "
            f"reject={counts['reject']}"
        )
    print(f"Placement mode: {summary['placement_mode']}")
    print(f"Live placement path exists: {summary['live_placement_path']}")
    print("All metrics are SYNTHETIC. Paper only; nothing is approved for live use.")


if __name__ == "__main__":
    main()
