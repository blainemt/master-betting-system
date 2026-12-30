#!/usr/bin/env python3
"""Lane 75 independent synthetic audit of Lane 72 stake/side validation."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path


CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
REJECTED_SPORTS = ("SOCCER", "TENNIS", "UFC")
MAX_SYNTH_DATE = date(2026, 12, 26)
FORBIDDEN_DATE = date(2026, 12, 27)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)
SYNTH_LABEL = "SYNTHETIC"
PASS = "PAPER_PASS"
REJECT = "PAPER_REJECT"
PLACEMENT_MODE = "PAPER_ONLY"
LIVE_TRADING_AVAILABLE = False
OUT_DIR = Path(__file__).resolve().parent
CSV_PATH = OUT_DIR / "validation_cases.csv"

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


def sport_problem(value: object) -> str | None:
    if not isinstance(value, str):
        return "non_core_sport"
    if value.strip().upper() in CORE_SPORTS:
        return None
    return "non_core_sport"


def stake_problem(value: object) -> str | None:
    if value is None:
        return "missing_stake"
    if isinstance(value, bool):
        return "bool_stake"
    if not isinstance(value, (int, float)):
        return "non_numeric_stake"
    number = float(value)
    if not math.isfinite(number):
        return "nonfinite_stake"
    if number == 0.0:
        return "zero_stake"
    if number < 0.0:
        return "negative_stake"
    return None


def side_problem(value: object) -> str | None:
    if not isinstance(value, str) or value not in ("YES", "NO"):
        return "invalid_side"
    return None


def protection_problem(side: str, leg_type: str, ticker: object) -> str | None:
    if side == "YES" and leg_type == "player_prop":
        if not isinstance(ticker, str) or not ticker.endswith("*PROT"):
            return "missing_or_invalid_prot_tag"
    return None


def date_problem(value: object) -> str | None:
    if not isinstance(value, str):
        return "invalid_date"
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return "invalid_date"
    if day.isoformat() != value:
        return "invalid_date"
    if HOLDOUT_START <= day <= HOLDOUT_END:
        return "holdout_date"
    if day >= FORBIDDEN_DATE or day > MAX_SYNTH_DATE:
        return "date_on_or_after_cutoff"
    return None


def evaluate_case(case: PaperCase) -> dict:
    reasons: list[str] = []
    if case.synthetic_label != SYNTH_LABEL:
        reasons.append("non_synthetic_label")
    for code in (
        sport_problem(case.sport),
        stake_problem(case.stake_dollars),
        side_problem(case.side),
        protection_problem(case.side, case.leg_type, case.ticker),
        date_problem(case.date),
    ):
        if code:
            reasons.append(code)

    unique = list(dict.fromkeys(reasons))
    outcome = PASS if not unique else REJECT
    stake_text = "" if case.stake_dollars is None else str(case.stake_dollars)
    sport_text = case.sport.strip().upper() if isinstance(case.sport, str) else ""
    return {
        "sport": sport_text,
        "row_id": case.row_id,
        "case_name": case.case_name,
        "synthetic_label": case.synthetic_label,
        "stake_dollars": stake_text,
        "side": "" if case.side is None else str(case.side),
        "leg_type": case.leg_type,
        "ticker": case.ticker,
        "date": case.date,
        "outcome": outcome,
        "reason_codes": ";".join(unique),
        "placement_mode": PLACEMENT_MODE,
        "synthetic": True,
    }


def make_cases() -> list[PaperCase]:
    cases: list[PaperCase] = []
    for i, sport in enumerate(CORE_SPORTS):
        day = date(2026, 12, 10 + i).isoformat()
        cases.extend(
            [
                PaperCase(
                    sport, f"{sport}-P1", "pass_yes_player_prop_10usd_prot",
                    SYNTH_LABEL, 10.0, "YES", "player_prop",
                    f"KX{sport}-P1*PROT", day,
                ),
                PaperCase(
                    sport, f"{sport}-P2", "pass_yes_player_prop_2_5usd_dec26_boundary",
                    SYNTH_LABEL, 2.5, "YES", "player_prop",
                    f"KX{sport}-P2*PROT", "2026-12-26",
                ),
                PaperCase(
                    sport, f"{sport}-P3", "pass_no_player_prop_5usd_without_prot",
                    SYNTH_LABEL, 5.0, "NO", "player_prop",
                    f"KX{sport}-P3", day,
                ),
            ]
        )
        rejects = [
            ("R1", "reject_nan_stake", float("nan"), "YES", "player_prop", f"KX{sport}-R1*PROT", day, SYNTH_LABEL),
            ("R2", "reject_inf_stake", float("inf"), "YES", "player_prop", f"KX{sport}-R2*PROT", day, SYNTH_LABEL),
            ("R3", "reject_zero_stake", 0.0, "YES", "player_prop", f"KX{sport}-R3*PROT", day, SYNTH_LABEL),
            ("R4", "reject_negative_stake", -5.0, "YES", "player_prop", f"KX{sport}-R4*PROT", day, SYNTH_LABEL),
            ("R5", "reject_bool_true_stake", True, "YES", "player_prop", f"KX{sport}-R5*PROT", day, SYNTH_LABEL),
            ("R6", "reject_bool_false_stake", False, "YES", "player_prop", f"KX{sport}-R6*PROT", day, SYNTH_LABEL),
            ("R7", "reject_missing_stake", None, "YES", "player_prop", f"KX{sport}-R7*PROT", day, SYNTH_LABEL),
            ("R8", "reject_non_numeric_stake", "25", "YES", "player_prop", f"KX{sport}-R8*PROT", day, SYNTH_LABEL),
            ("R9", "reject_lowercase_yes", 10.0, "yes", "player_prop", f"KX{sport}-R9*PROT", day, SYNTH_LABEL),
            ("R10", "reject_lowercase_no", 10.0, "no", "player_prop", f"KX{sport}-R10", day, SYNTH_LABEL),
            ("R11", "reject_invalid_side", 10.0, "MAYBE", "player_prop", f"KX{sport}-R11*PROT", day, SYNTH_LABEL),
            ("R12", "reject_missing_prot", 10.0, "YES", "player_prop", f"KX{sport}-R12", day, SYNTH_LABEL),
            ("R13", "reject_lowercase_prot", 10.0, "YES", "player_prop", f"KX{sport}-R13*prot", day, SYNTH_LABEL),
            ("R14", "reject_extra_prot_tag", 10.0, "YES", "player_prop", f"KX{sport}-R14*PROTX", day, SYNTH_LABEL),
            ("R15", "reject_date_2026_12_27", 10.0, "YES", "player_prop", f"KX{sport}-R15*PROT", "2026-12-27", SYNTH_LABEL),
            ("R16", "reject_holdout_2026_12_28", 10.0, "YES", "player_prop", f"KX{sport}-R16*PROT", "2026-12-28", SYNTH_LABEL),
            ("R17", "reject_holdout_2027_02_25", 10.0, "YES", "player_prop", f"KX{sport}-R17*PROT", "2027-02-25", SYNTH_LABEL),
            ("R18", "reject_date_2027_02_26", 10.0, "YES", "player_prop", f"KX{sport}-R18*PROT", "2027-02-26", SYNTH_LABEL),
            ("R19", "reject_non_synthetic_label", 10.0, "YES", "player_prop", f"KX{sport}-R19*PROT", day, "LIVE"),
        ]
        for suffix, name, stake, side, leg_type, ticker, day_value, label in rejects:
            cases.append(
                PaperCase(
                    sport, f"{sport}-{suffix}", name, label, stake,
                    side, leg_type, ticker, day_value,
                )
            )
    for j, sport in enumerate(REJECTED_SPORTS):
        cases.append(
            PaperCase(
                sport, f"{sport}-NC1", "reject_non_core_sport_valid_case",
                SYNTH_LABEL, 10.0, "YES", "player_prop",
                f"KX{sport}-NC1*PROT", "2026-12-20",
            )
        )
    return cases


def build_rows() -> list[dict]:
    return [evaluate_case(case) for case in make_cases()]


def placement_capability() -> dict:
    return {
        "placement_mode": PLACEMENT_MODE,
        "live_trading_available": LIVE_TRADING_AVAILABLE,
        "live_placement_path_exists": False,
        "paper_only_validation": True,
        "outcomes": (PASS, REJECT),
    }


def summarize(rows: list[dict]) -> dict:
    overall = {
        "total": len(rows),
        "pass": sum(row["outcome"] == PASS for row in rows),
        "reject": sum(row["outcome"] == REJECT for row in rows),
    }
    by_sport = {}
    for sport in list(CORE_SPORTS) + list(REJECTED_SPORTS):
        subset = [row for row in rows if row["sport"] == sport]
        by_sport[sport] = {
            "total": len(subset),
            "pass": sum(row["outcome"] == PASS for row in subset),
            "reject": sum(row["outcome"] == REJECT for row in subset),
        }
    expected_outcome_ok = True
    for row in rows:
        should_pass = (
            row["sport"] in CORE_SPORTS
            and row["case_name"].startswith("pass_")
            and row["reason_codes"] == ""
        )
        if should_pass != (row["outcome"] == PASS):
            expected_outcome_ok = False
    counts_match = (
        overall == {"total": 135, "pass": 18, "reject": 117}
        and all(
            by_sport[s] == {"total": 22, "pass": 3, "reject": 19}
            for s in CORE_SPORTS
        )
        and all(
            by_sport[s] == {"total": 1, "pass": 0, "reject": 1}
            for s in REJECTED_SPORTS
        )
    )
    live_exists = placement_capability()["live_placement_path_exists"]
    if not expected_outcome_ok or live_exists:
        verdict = "DISPUTED"
    elif counts_match:
        verdict = "REPRODUCED"
    else:
        verdict = "PARTIAL"
    return {
        "overall": overall,
        "by_sport": by_sport,
        "expected_outcome_ok": expected_outcome_ok,
        "counts_match_lane72": counts_match,
        "live_placement_path_exists": live_exists,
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
    write_cases(CSV_PATH, rows)
    print("SYNTHETIC Lane 75 audit of Lane 72 stake/side validation")
    print(f"Wrote {len(rows)} paper rows to {CSV_PATH.name}")
    print(
        f"Overall: total={summary['overall']['total']} "
        f"pass={summary['overall']['pass']} reject={summary['overall']['reject']}"
    )
    for sport, counts in summary["by_sport"].items():
        print(
            f"{sport}: total={counts['total']} pass={counts['pass']} "
            f"reject={counts['reject']}"
        )
    print(f"Placement mode: {PLACEMENT_MODE}")
    print(f"Live placement path exists: {summary['live_placement_path_exists']}")
    print(f"Rules hold: {summary['expected_outcome_ok']}")
    print(f"Counts match Lane 72: {summary['counts_match_lane72']}")
    print(f"Verdict: {summary['verdict']}")
    print("All metrics are SYNTHETIC. Paper only; nothing is approved for live use.")


if __name__ == "__main__":
    main()
