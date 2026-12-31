#!/usr/bin/env python3
"""Lane 96 — independent synthetic audit of the Lane 93 side-first role gate.

Research/paper only. Standard library only. No real market data, database,
network, secrets, bets, orders, RFQs, or live placement path. No import or
dependency on prior-lane files; the gate and synthetic corpus are rebuilt
from the stated rules. Every metric here is synthetic.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

CORE_SIX = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
MAX_SYNTHETIC_DATE = "2026-12-26"
HOLDOUT_FIRST_DATE = "2026-12-28"

TICKER_PREFIX = {
    "NBA": "KXNBAPTS",
    "NFL": "KXNFLPASSYDS",
    "NHL": "KXNHLPTS",
    "NCAAB": "KXNCAAMBSPREAD",
    "NCAAF": "KXNCAAFGAME",
    "MLB": "KXMLBGAME",
}
TICKER_TOKEN = {
    "NBA": "NBA",
    "NFL": "NFL",
    "NHL": "NHL",
    "NCAAB": "NCAAM",
    "NCAAF": "NCAAF",
    "MLB": "MLB",
}
STOP_STATUSES = {
    "out",
    "doubtful",
    "questionable",
    "gtd",
    "dtd",
    "game-time decision",
    "game time decision",
    "day-to-day",
    "day to day",
}
LIVE_MODE = False
LIVE_ACTIONS: tuple[str, ...] = ()


def numeric(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def ticker_matches(sport: str, ticker: Any) -> bool:
    if not isinstance(ticker, str) or "-" not in ticker:
        return False
    token = TICKER_TOKEN.get(sport)
    return token is not None and token in ticker.split("-", 1)[0].upper()


def role_flags(case: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    minutes = case.get("projected_minutes")
    if minutes is None or not numeric(minutes):
        flags.append("W_NO_MINUTES")
    else:
        unrestricted_starter = (
            case.get("starter_equivalent") is True
            and case.get("minutes_restriction") is False
        )
        if minutes < 25.0 and not unrestricted_starter:
            flags.append("W_INSECURE_ROLE")

    blowout = case.get("blowout_bench_risk")
    low_blowout = blowout is False or (
        isinstance(blowout, str) and blowout.strip().lower() == "low"
    )
    if not low_blowout:
        flags.append("W_BLOWOUT_RISK")

    status = case.get("injury_status")
    if isinstance(status, str) and status.strip().lower() in STOP_STATUSES:
        flags.append("W_INJURY_STATUS")

    if case.get("just_traded") is True:
        flags.append("W_JUST_TRADED")

    return flags


def lean_flags(case: dict[str, Any]) -> list[str]:
    flags: list[str] = []
    side = case.get("side")
    lean = case.get("lean")
    baseline = case.get("baseline_line")
    alternate = case.get("alt_line")

    if side not in ("YES", "NO"):
        flags.append("W_INVALID_SIDE")
    if lean not in ("OVER", "UNDER"):
        flags.append("W_INVALID_LEAN")
    if not numeric(baseline) or not numeric(alternate):
        flags.append("W_INVALID_LINE")
    if flags:
        return flags

    if lean == "OVER":
        aligned = side == "YES" and alternate < baseline
    else:
        aligned = side == "NO" and alternate > baseline
    if not aligned:
        flags.append("W_AGAINST_LEAN")
    return flags


def audit_case(case: dict[str, Any]) -> dict[str, Any]:
    flags: list[str] = []

    sport = case.get("sport")
    if sport not in CORE_SIX:
        flags.append("W_NON_CORE_SPORT")
    elif not ticker_matches(sport, case.get("kalshi_ticker")):
        flags.append("W_TICKER_SPORT_MISMATCH")

    date = case.get("date")
    if not isinstance(date, str) or len(date) != 10:
        flags.append("W_INVALID_DATE")
    elif date > MAX_SYNTHETIC_DATE:
        flags.append("W_DATE_AFTER_2026_12_26")

    if case.get("market_type") != "player_prop":
        flags.append("W_NON_PLAYER_MARKET")

    side = case.get("side")
    if side == "YES" and case.get("prot_tag") != "*PROT":
        flags.append("W_PROT_INVALID")

    stake = case.get("stake_dollars")
    if not numeric(stake) or stake <= 0:
        flags.append("W_INVALID_STAKE")

    flags.extend(role_flags(case))
    flags.extend(lean_flags(case))

    model_p = case.get("model_p")
    ask = case.get("ask")
    if model_p is None or not numeric(model_p):
        flags.append("W_MODEL_P_MISSING")
    else:
        if model_p < 0.85:
            flags.append("W_MODEL_P_LOW")
        if not numeric(ask) or ask <= 0 or ask > 1:
            flags.append("W_INVALID_ASK")
        elif model_p < ask:
            flags.append("W_MODEL_P_BELOW_ASK")

    if side not in ("YES", "NO") and "W_INVALID_SIDE" not in flags:
        flags.append("W_INVALID_SIDE")

    ordered: list[str] = []
    for flag in flags:
        if flag not in ordered:
            ordered.append(flag)

    return {
        "case_id": case["case_id"],
        "status": "PAPER_PASS" if not ordered else "PAPER_REJECT",
        "issues": ordered,
    }


def live_path_exists() -> bool:
    """The rebuilt auditor has no order, placement, bet, or RFQ path."""
    return LIVE_MODE or bool(LIVE_ACTIONS)


def build_case(case_id: str, category: str, sport: str, index: int) -> dict[str, Any]:
    over = index % 2 == 0
    if over:
        lean, side, prot, baseline, alternate = "OVER", "YES", "*PROT", 20.5, 19.5
        minutes, starter = 29.0, True
        model_p, ask = 0.91, 0.87
    else:
        lean, side, prot, baseline, alternate = "UNDER", "NO", None, 20.5, 21.5
        minutes, starter = 31.0, False
        model_p, ask = 0.90, 0.86

    if index % 3:
        date = f"2026-11-{(index % 25) + 1:02d}"
    else:
        date = f"2026-12-{(index % 20) + 1:02d}"

    return {
        "case_id": case_id,
        "category": category,
        "sport": sport,
        "date": date,
        "market_type": "player_prop",
        "lean": lean,
        "side": side,
        "prot_tag": prot,
        "projected_minutes": minutes,
        "starter_equivalent": starter,
        "minutes_restriction": False,
        "blowout_bench_risk": "low",
        "injury_status": "Available",
        "just_traded": False,
        "model_p": model_p,
        "ask": ask,
        "baseline_line": baseline,
        "alt_line": alternate,
        "stake_dollars": 5.0,
        "kalshi_ticker": f"{TICKER_PREFIX[sport]}-26NOV{index:03d}G-P{index}",
    }


def build_corpus() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    index = 0

    for sport in CORE_SIX:
        for _ in range(2):
            index += 1
            cases.append(build_case(f"H{index:03d}_PASS", "pass", sport, index))

    for sport in CORE_SIX:
        for variant in range(9):
            index += 1
            case = build_case(f"H{index:03d}_ROLE", "insecure_role", sport, index)
            if variant == 0:
                case["projected_minutes"] = 24.99
                case["starter_equivalent"] = False
            elif variant == 1:
                case["projected_minutes"] = 21.0
                case["starter_equivalent"] = True
                case["minutes_restriction"] = True
            elif variant == 2:
                case["blowout_bench_risk"] = "high"
            elif variant in (3, 4, 5, 6, 7):
                case["injury_status"] = (
                    "Out", "Doubtful", "Questionable", "GTD", "DTD"
                )[variant - 3]
            else:
                case["just_traded"] = True
            cases.append(case)

    for sport in CORE_SIX:
        index += 1
        case = build_case(f"H{index:03d}_LEAN", "against_lean", sport, index)
        case.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(case)
        index += 1
        case = build_case(f"H{index:03d}_LEAN", "against_lean", sport, index)
        case.update(lean="UNDER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(case)

    for sport in CORE_SIX:
        for model_p in (None, float("nan")):
            index += 1
            case = build_case(f"H{index:03d}_MPMISS", "model_p_missing", sport, index)
            case["model_p"] = model_p
            cases.append(case)

    for sport in CORE_SIX:
        for model_p in (0.849, 0.70):
            index += 1
            case = build_case(f"H{index:03d}_MPLOW", "model_p_low", sport, index)
            case["model_p"], case["ask"] = model_p, 0.80
            cases.append(case)

    for sport in CORE_SIX:
        for model_p, ask in ((0.88, 0.93), (0.90, 0.91)):
            index += 1
            case = build_case(f"H{index:03d}_MPASK", "model_p_below_ask", sport, index)
            case["model_p"], case["ask"] = model_p, ask
            cases.append(case)

    for sport in CORE_SIX:
        for tag in (None, "*prot"):
            index += 1
            case = build_case(f"H{index:03d}_PROT", "prot_invalid", sport, index)
            case.update(lean="OVER", side="YES", prot_tag=tag, alt_line=19.5)
            cases.append(case)

    bad_stakes = [
        0, -5, float("nan"), float("inf"), True, "5", None,
        -0.01, float("-inf"), False, "10.00", 0.0,
    ]
    for offset, value in enumerate(bad_stakes):
        index += 1
        case = build_case(
            f"H{index:03d}_STAKE", "stake_invalid", CORE_SIX[offset % 6], index
        )
        case["stake_dollars"] = value
        cases.append(case)

    for bad_sport in ("Soccer", "Tennis", "UFC"):
        index += 1
        case = build_case(f"H{index:03d}_NONCORE", "non_core_sport", "NBA", index)
        case["sport"] = bad_sport
        case["kalshi_ticker"] = f"KX{bad_sport.upper()}G-26NOV01-P"
        cases.append(case)

    for sport in CORE_SIX:
        index += 1
        case = build_case(f"H{index:03d}_DATE", "after_cutoff", sport, index)
        case["date"] = "2026-12-27"
        cases.append(case)

    for sport in CORE_SIX:
        index += 1
        case = build_case(f"H{index:03d}_MKT", "non_player_market", sport, index)
        case["market_type"] = "game_total"
        cases.append(case)

    for sport in CORE_SIX:
        index += 1
        case = build_case(f"H{index:03d}_TICK", "ticker_sport_mismatch", sport, index)
        other = CORE_SIX[(CORE_SIX.index(sport) + 1) % 6]
        case["kalshi_ticker"] = f"{TICKER_PREFIX[other]}-26NOV01G-OTHER"
        cases.append(case)

    for sport in CORE_SIX:
        index += 1
        case = build_case(f"H{index:03d}_SIDE", "side_invalid", sport, index)
        case["side"] = "MAYBE"
        cases.append(case)

    for sport in CORE_SIX:
        index += 1
        case = build_case(f"H{index:03d}_NOMIN", "no_minutes", sport, index)
        case["projected_minutes"] = None
        cases.append(case)

    for sport in CORE_SIX:
        index += 1
        case = build_case(f"H{index:03d}_NOLEAN", "no_lean", sport, index)
        case["lean"] = None
        cases.append(case)

    assert len(cases) == 177, len(cases)
    return cases


CSV_FIELDS = [
    "case_id", "category", "sport", "date", "market_type", "lean", "side",
    "prot_tag", "projected_minutes", "starter_equivalent", "minutes_restriction",
    "blowout_bench_risk", "injury_status", "just_traded", "model_p", "ask",
    "baseline_line", "alt_line", "stake_dollars", "kalshi_ticker",
    "expected_status", "actual_status", "issues",
]


def run_audit() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    pass_count = reject_count = 0
    insecure_total = insecure_rejected = 0
    lean_total = lean_rejected = 0
    categories: dict[str, int] = {}
    issue_counts: dict[str, int] = {}

    for case in build_corpus():
        result = audit_case(case)
        expected = "PAPER_PASS" if case["category"] == "pass" else "PAPER_REJECT"
        pass_count += int(result["status"] == "PAPER_PASS")
        reject_count += int(result["status"] == "PAPER_REJECT")
        if case["category"] == "insecure_role":
            insecure_total += 1
            insecure_rejected += int(result["status"] == "PAPER_REJECT")
        if case["category"] == "against_lean":
            lean_total += 1
            lean_rejected += int(result["status"] == "PAPER_REJECT")
        categories[case["category"]] = categories.get(case["category"], 0) + 1
        for issue in result["issues"]:
            issue_counts[issue] = issue_counts.get(issue, 0) + 1

        row = dict(case)
        row["expected_status"] = expected
        row["actual_status"] = result["status"]
        row["issues"] = ";".join(result["issues"])
        rows.append(row)

    summary = {
        "total_cases": len(rows),
        "paper_pass": pass_count,
        "paper_reject": reject_count,
        "insecure_role_cases": insecure_total,
        "insecure_role_rejected": insecure_rejected,
        "against_lean_cases": lean_total,
        "against_lean_rejected": lean_rejected,
        "category_counts": categories,
        "issue_counts": issue_counts,
        "all_expected_matched": all(
            row["expected_status"] == row["actual_status"] for row in rows
        ),
        "no_live_path": not live_path_exists(),
        "live_enabled": LIVE_MODE,
    }
    return rows, summary


def verdict_from(summary: dict[str, Any]) -> str:
    rules_hold = (
        summary["all_expected_matched"]
        and summary["no_live_path"]
        and summary["insecure_role_rejected"] == summary["insecure_role_cases"]
        and summary["against_lean_rejected"] == summary["against_lean_cases"]
    )
    if not rules_hold:
        return "DISPUTED"
    if (
        summary["total_cases"] == 177
        and summary["paper_pass"] == 12
        and summary["paper_reject"] == 165
    ):
        return "REPRODUCED"
    return "PARTIAL"


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {field: ("" if row.get(field) is None else row.get(field)) for field in CSV_FIELDS}
            )


def main() -> None:
    rows, summary = run_audit()
    output_dir = Path(__file__).resolve().parent
    write_csv(output_dir / "role_gate_cases.csv", rows)
    summary["verdict"] = verdict_from(summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
