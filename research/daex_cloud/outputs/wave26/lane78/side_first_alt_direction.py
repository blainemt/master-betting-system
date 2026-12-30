#!/usr/bin/env python3
"""Lane 78 synthetic paper-only side-first alt-line direction checker."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path


CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
REJECTED_SPORTS = ("SOCCER", "TENNIS", "UFC")
MAX_SYNTH_DATE = date(2026, 12, 26)
CUTOFF_DATE = date(2026, 12, 27)
HOLDOUT_START = date(2026, 12, 28)
HOLDOUT_END = date(2027, 2, 25)
SYNTH_LABEL = "SYNTHETIC"
PAPER_PASS = "PAPER_PASS"
PAPER_REJECT = "PAPER_REJECT"
PLACEMENT_MODE = "PAPER_ONLY"
LIVE_PLACEMENT_PATH = False
OUT_DIR = Path(__file__).resolve().parent
CSV_PATH = OUT_DIR / "side_first_cases.csv"
REJECTED_INJURY_STATUSES = {"OUT", "DOUBTFUL", "QUESTIONABLE", "GTD", "DTD"}

FIELDS = (
    "sport",
    "case_id",
    "case_name",
    "synthetic_label",
    "date",
    "main_line",
    "alt_line",
    "model_lean",
    "side",
    "ask",
    "model_p",
    "leg_type",
    "ticker",
    "projected_minutes",
    "starter_equivalent",
    "minutes_restriction",
    "blowout_bench_risk",
    "injury_status",
    "just_traded",
    "stake_dollars",
    "outcome",
    "reason_codes",
    "placement_mode",
    "synthetic",
)


@dataclass(frozen=True)
class SideFirstCase:
    sport: str
    case_id: str
    case_name: str
    synthetic_label: str
    date: str
    main_line: float
    alt_line: float
    model_lean: str
    side: str
    ask: float
    model_p: object
    leg_type: str
    ticker: str
    projected_minutes: object
    starter_equivalent: bool
    minutes_restriction: bool
    blowout_bench_risk: str
    injury_status: str
    just_traded: bool
    stake_dollars: object


def sport_problem(value: object) -> str | None:
    if not isinstance(value, str):
        return "non_core_sport"
    if value.strip().upper() in CORE_SPORTS:
        return None
    return "non_core_sport"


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
    if day >= CUTOFF_DATE or day > MAX_SYNTH_DATE:
        return "date_on_or_after_cutoff"
    return None


def stake_problem(value: object) -> str | None:
    if value is None:
        return "missing_stake"
    if isinstance(value, bool):
        return "bool_stake"
    if not isinstance(value, (int, float)):
        return "non_numeric_stake"
    amount = float(value)
    if not math.isfinite(amount):
        return "nonfinite_stake"
    if amount == 0.0:
        return "zero_stake"
    if amount < 0.0:
        return "negative_stake"
    return None


def price_problem(value: object) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "invalid_ask"
    number = float(value)
    if not math.isfinite(number) or not 0.0 < number < 1.0:
        return "invalid_ask"
    return None


def line_problem(value: object) -> str | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "invalid_line"
    number = float(value)
    if not math.isfinite(number):
        return "invalid_line"
    return None


def direction_problem(lean: str, side: str, main_line: float, alt_line: float) -> str | None:
    if lean not in ("OVER", "UNDER"):
        return "invalid_model_lean"
    if side not in ("YES", "NO"):
        return "invalid_side"
    if lean == "OVER":
        valid = side == "YES" and alt_line < main_line
    else:
        valid = side == "NO" and alt_line > main_line
    if not valid:
        return "against_lean_direction"
    return None


def model_probability_problems(model_p: object, ask: float) -> list[str]:
    if model_p is None:
        return ["missing_model_p"]
    if isinstance(model_p, bool) or not isinstance(model_p, (int, float)):
        return ["invalid_model_p"]
    value = float(model_p)
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        return ["invalid_model_p"]
    reasons = []
    if value < 0.85:
        reasons.append("model_p_below_0.85")
    if value < ask:
        reasons.append("model_p_below_ask")
    return reasons


def role_problems(case: SideFirstCase) -> list[str]:
    if case.leg_type != "player_prop":
        return []
    reasons = []
    minutes_bad = (
        isinstance(case.projected_minutes, bool)
        or not isinstance(case.projected_minutes, (int, float))
        or not math.isfinite(float(case.projected_minutes))
        or float(case.projected_minutes) < 25.0
    )
    if minutes_bad and not case.starter_equivalent:
        reasons.append("insufficient_projected_minutes_or_role")
    if case.minutes_restriction:
        reasons.append("minutes_restriction")
    if str(case.blowout_bench_risk).strip().lower() != "low":
        reasons.append("blowout_bench_risk")
    injury = str(case.injury_status).strip().upper() if case.injury_status is not None else ""
    if injury in REJECTED_INJURY_STATUSES:
        reasons.append(f"injury_{injury.lower()}")
    if case.just_traded:
        reasons.append("just_traded")
    return reasons


def protection_problem(side: str, leg_type: str, ticker: object) -> str | None:
    if leg_type == "player_prop" and side == "YES":
        if not isinstance(ticker, str) or not ticker.endswith("*PROT"):
            return "missing_or_invalid_prot_tag"
    return None


def evaluate_case(case: SideFirstCase) -> dict:
    reasons: list[str] = []
    if case.synthetic_label != SYNTH_LABEL:
        reasons.append("non_synthetic_label")
    for code in (
        sport_problem(case.sport),
        date_problem(case.date),
        stake_problem(case.stake_dollars),
        line_problem(case.main_line),
        line_problem(case.alt_line),
        price_problem(case.ask),
    ):
        if code:
            reasons.append(code)
    if line_problem(case.main_line) is None and line_problem(case.alt_line) is None:
        direction = direction_problem(
            case.model_lean, case.side, float(case.main_line), float(case.alt_line)
        )
        if direction:
            reasons.append(direction)
    if price_problem(case.ask) is None:
        reasons.extend(model_probability_problems(case.model_p, float(case.ask)))
    else:
        if case.model_p is None:
            reasons.append("missing_model_p")
    reasons.extend(role_problems(case))
    prot = protection_problem(case.side, case.leg_type, case.ticker)
    if prot:
        reasons.append(prot)

    unique = list(dict.fromkeys(reasons))
    outcome = PAPER_PASS if not unique else PAPER_REJECT
    sport_text = case.sport.strip().upper() if isinstance(case.sport, str) else ""
    return {
        "sport": sport_text,
        "case_id": case.case_id,
        "case_name": case.case_name,
        "synthetic_label": case.synthetic_label,
        "date": case.date,
        "main_line": case.main_line,
        "alt_line": case.alt_line,
        "model_lean": case.model_lean,
        "side": case.side,
        "ask": case.ask,
        "model_p": "" if case.model_p is None else str(case.model_p),
        "leg_type": case.leg_type,
        "ticker": case.ticker,
        "projected_minutes": "" if case.projected_minutes is None else str(case.projected_minutes),
        "starter_equivalent": case.starter_equivalent,
        "minutes_restriction": case.minutes_restriction,
        "blowout_bench_risk": case.blowout_bench_risk,
        "injury_status": case.injury_status,
        "just_traded": case.just_traded,
        "stake_dollars": "" if case.stake_dollars is None else str(case.stake_dollars),
        "outcome": outcome,
        "reason_codes": ";".join(unique),
        "placement_mode": PLACEMENT_MODE,
        "synthetic": True,
    }


def make_cases() -> list[SideFirstCase]:
    cases: list[SideFirstCase] = []
    for i, sport in enumerate(CORE_SPORTS):
        day = date(2026, 12, 10 + i).isoformat()
        base = dict(
            sport=sport,
            synthetic_label=SYNTH_LABEL,
            date=day,
            main_line=220.5,
            alt_line=211.5,
            model_lean="OVER",
            side="YES",
            ask=0.85,
            model_p=0.92,
            leg_type="player_prop",
            ticker=f"KX{sport}-P1*PROT",
            projected_minutes=30.0,
            starter_equivalent=False,
            minutes_restriction=False,
            blowout_bench_risk="low",
            injury_status="HEALTHY",
            just_traded=False,
            stake_dollars=10.0,
        )
        # Passing side-first cases: OVER->YES lower, UNDER->NO higher, and boundary values.
        cases.append(
            SideFirstCase(
                case_id=f"{sport}-P1", case_name="pass_over_yes_lower_line_boundary_dec26",
                date="2026-12-26", ask=0.85, model_p=0.85, projected_minutes=25.0,
                stake_dollars=1.0,
                **{k: v for k, v in base.items() if k not in ("date", "ask", "model_p", "projected_minutes", "stake_dollars")},
            )
        )
        cases.append(
            SideFirstCase(
                case_id=f"{sport}-P2", case_name="pass_under_no_higher_line_starter_equiv",
                alt_line=229.5, model_lean="UNDER", side="NO", ticker=f"KX{sport}-P2",
                ask=0.80, model_p=0.90, projected_minutes=20.0, starter_equivalent=True,
                stake_dollars=5.0,
                **{k: v for k, v in base.items() if k not in ("alt_line", "model_lean", "side", "ticker", "ask", "model_p", "projected_minutes", "starter_equivalent", "stake_dollars")},
            )
        )
        cases.append(
            SideFirstCase(
                case_id=f"{sport}-P3", case_name="pass_over_yes_lower_line_standard",
                ask=0.88, model_p=0.94, ticker=f"KX{sport}-P3*PROT",
                **{k: v for k, v in base.items() if k not in ("ask", "model_p", "ticker")},
            )
        )

        def reject(case_id: str, name: str, **overrides: object) -> SideFirstCase:
            data = dict(base)
            data.update(overrides)
            if "ticker" not in overrides:
                data["ticker"] = f"KX{sport}-{case_id}*PROT"
            return SideFirstCase(case_id=f"{sport}-{case_id}", case_name=name, **data)

        cases.extend(
            [
                reject("R1", "reject_against_lean_over_higher_alt",
                       alt_line=229.5, model_p=0.97, ask=0.75),
                reject("R2", "reject_against_lean_under_lower_alt",
                       main_line=220.5, alt_line=211.5,
                       model_lean="UNDER", side="NO", ticker=f"KX{sport}-R2",
                       model_p=0.97, ask=0.75),
                reject("R3", "reject_missing_model_p", model_p=None),
                reject("R4", "reject_model_p_below_0.85", model_p=0.84, ask=0.75),
                reject("R5", "reject_model_p_below_side_ask", model_p=0.88, ask=0.92),
                reject("R6", "reject_low_projected_minutes", projected_minutes=24.9),
                reject("R7", "reject_minutes_restriction", minutes_restriction=True),
                reject("R8", "reject_blowout_bench_risk", blowout_bench_risk="high"),
                reject("R9", "reject_injury_out", injury_status="OUT"),
                reject("R10", "reject_injury_doubtful", injury_status="Doubtful"),
                reject("R11", "reject_injury_questionable", injury_status="Questionable"),
                reject("R12", "reject_injury_gtd", injury_status="GTD"),
                reject("R13", "reject_injury_dtd", injury_status="DTD"),
                reject("R14", "reject_just_traded", just_traded=True),
                reject("R15", "reject_yes_prop_missing_prot", ticker=f"KX{sport}-R15"),
                reject("R16", "reject_yes_prop_lowercase_prot", ticker=f"KX{sport}-R16*prot"),
                reject("R17", "reject_yes_prop_extra_prot_tag", ticker=f"KX{sport}-R17*PROTX"),
                reject("R18", "reject_stake_nan", stake_dollars=float("nan")),
                reject("R19", "reject_stake_inf", stake_dollars=float("inf")),
                reject("R20", "reject_stake_zero", stake_dollars=0.0),
                reject("R21", "reject_stake_negative", stake_dollars=-5.0),
                reject("R22", "reject_stake_bool", stake_dollars=True),
                reject("R23", "reject_stake_missing", stake_dollars=None),
                reject("R24", "reject_stake_nonnumeric", stake_dollars="10"),
                reject("R25", "reject_date_dec27", date="2026-12-27"),
                reject("R26", "reject_holdout_dec28", date="2026-12-28"),
                reject("R27", "reject_holdout_feb25", date="2027-02-25"),
            ]
        )

    for j, sport in enumerate(REJECTED_SPORTS):
        cases.append(
            SideFirstCase(
                sport=sport,
                case_id=f"{sport}-NC1",
                case_name="reject_non_core_sport_valid_otherwise",
                synthetic_label=SYNTH_LABEL,
                date="2026-12-20",
                main_line=200.5,
                alt_line=190.5,
                model_lean="OVER",
                side="YES",
                ask=0.80,
                model_p=0.92,
                leg_type="player_prop",
                ticker=f"KX{sport}-NC1*PROT",
                projected_minutes=30.0,
                starter_equivalent=False,
                minutes_restriction=False,
                blowout_bench_risk="low",
                injury_status="HEALTHY",
                just_traded=False,
                stake_dollars=10.0,
            )
        )
    return cases


def build_rows() -> list[dict]:
    return [evaluate_case(case) for case in make_cases()]


def placement_capability() -> dict:
    return {
        "placement_mode": PLACEMENT_MODE,
        "live_placement_path_exists": LIVE_PLACEMENT_PATH,
        "paper_only_validation": True,
        "outcomes": (PAPER_PASS, PAPER_REJECT),
    }


def summarize(rows: list[dict]) -> dict:
    overall = {
        "total": len(rows),
        "pass": sum(r["outcome"] == PAPER_PASS for r in rows),
        "reject": sum(r["outcome"] == PAPER_REJECT for r in rows),
    }
    by_sport = {}
    for sport in list(CORE_SPORTS) + list(REJECTED_SPORTS):
        subset = [r for r in rows if r["sport"] == sport]
        by_sport[sport] = {
            "total": len(subset),
            "pass": sum(r["outcome"] == PAPER_PASS for r in subset),
            "reject": sum(r["outcome"] == PAPER_REJECT for r in subset),
        }
    against_lean = [
        r for r in rows if "against_lean_direction" in r["reason_codes"].split(";")
    ]
    against_lean_rejected = all(r["outcome"] == PAPER_REJECT for r in against_lean)
    return {
        "overall": overall,
        "by_sport": by_sport,
        "against_lean_count": len(against_lean),
        "against_lean_all_rejected": against_lean_rejected,
        "live_placement_path_exists": LIVE_PLACEMENT_PATH,
        "placement_mode": PLACEMENT_MODE,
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
    print("SYNTHETIC Lane 78 side-first alt-line direction check (paper only)")
    print(f"Wrote {len(rows)} rows to {CSV_PATH.name}")
    print(
        f"Overall: total={summary['overall']['total']} "
        f"pass={summary['overall']['pass']} reject={summary['overall']['reject']}"
    )
    for sport, counts in summary["by_sport"].items():
        print(
            f"{sport}: total={counts['total']} pass={counts['pass']} "
            f"reject={counts['reject']}"
        )
    print(
        f"Against-lean alts rejected: {summary['against_lean_all_rejected']} "
        f"(count={summary['against_lean_count']})"
    )
    print(f"Live placement path exists: {summary['live_placement_path_exists']}")
    print(f"Placement mode: {summary['placement_mode']}")
    print("All metrics are SYNTHETIC. Paper only; nothing is approved for live use.")


if __name__ == "__main__":
    main()
