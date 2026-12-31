#!/usr/bin/env python3
"""Lane 100 — independent synthetic audit of the Lane 96 side-first role gate.

Research/paper only. Standard library only. No real market data, database,
network, secrets, bets, orders, RFQs, or live placement path. No import or
dependency on prior-lane files; the gate and synthetic corpus are rebuilt
from the stated rules. Every metric is synthetic.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
CUTOFF = "2026-12-26"
HOLDOUT = "2026-12-28"

PREFIX = {
    "NBA": "KXNBAPTS",
    "NFL": "KXNFLPASSYDS",
    "NHL": "KXNHLPTS",
    "NCAAB": "KXNCAAMBSPREAD",
    "NCAAF": "KXNCAAFGAME",
    "MLB": "KXMLBGAME",
}
TOKEN = {
    "NBA": "NBA",
    "NFL": "NFL",
    "NHL": "NHL",
    "NCAAB": "NCAAM",
    "NCAAF": "NCAAF",
    "MLB": "MLB",
}
BLOCKED = {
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
LIVE_PATH = False
LIVE_FUNCS: tuple[str, ...] = ()


def finite(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def ticker_ok(sport: str, ticker: Any) -> bool:
    if not isinstance(ticker, str) or "-" not in ticker:
        return False
    token = TOKEN.get(sport)
    return token is not None and token in ticker.split("-", 1)[0].upper()


def role_bad(case: dict[str, Any]) -> list[str]:
    bad: list[str] = []
    minutes = case.get("projected_minutes")
    if minutes is None or not finite(minutes):
        bad.append("Q_NO_MINUTES")
    else:
        starter_ok = (
            case.get("starter_equivalent") is True
            and case.get("minutes_restriction") is False
        )
        if minutes < 25.0 and not starter_ok:
            bad.append("Q_INSECURE_ROLE")

    blowout = case.get("blowout_bench_risk")
    low = blowout is False or (
        isinstance(blowout, str) and blowout.strip().lower() == "low"
    )
    if not low:
        bad.append("Q_BLOWOUT_RISK")

    status = case.get("injury_status")
    if isinstance(status, str) and status.strip().lower() in BLOCKED:
        bad.append("Q_INJURY_STATUS")

    if case.get("just_traded") is True:
        bad.append("Q_JUST_TRADED")
    return bad


def lean_bad(case: dict[str, Any]) -> list[str]:
    bad: list[str] = []
    side = case.get("side")
    lean = case.get("lean")
    base = case.get("baseline_line")
    alt = case.get("alt_line")

    if side not in ("YES", "NO"):
        bad.append("Q_INVALID_SIDE")
    if lean not in ("OVER", "UNDER"):
        bad.append("Q_INVALID_LEAN")
    if not finite(base) or not finite(alt):
        bad.append("Q_INVALID_LINE")
    if bad:
        return bad

    if lean == "OVER":
        ok = side == "YES" and alt < base
    else:
        ok = side == "NO" and alt > base
    if not ok:
        bad.append("Q_AGAINST_LEAN")
    return bad


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    bad: list[str] = []

    sport = case.get("sport")
    if sport not in CORE:
        bad.append("Q_NON_CORE_SPORT")
    elif not ticker_ok(sport, case.get("kalshi_ticker")):
        bad.append("Q_TICKER_SPORT_MISMATCH")

    date = case.get("date")
    if not isinstance(date, str) or len(date) != 10:
        bad.append("Q_INVALID_DATE")
    elif date > CUTOFF:
        bad.append("Q_DATE_AFTER_2026_12_26")

    if case.get("market_type") != "player_prop":
        bad.append("Q_NON_PLAYER_MARKET")

    side = case.get("side")
    if side == "YES" and case.get("prot_tag") != "*PROT":
        bad.append("Q_PROT_INVALID")

    stake = case.get("stake_dollars")
    if not finite(stake) or stake <= 0:
        bad.append("Q_INVALID_STAKE")

    bad.extend(role_bad(case))
    bad.extend(lean_bad(case))

    model_p = case.get("model_p")
    ask = case.get("ask")
    if model_p is None or not finite(model_p):
        bad.append("Q_MODEL_P_MISSING")
    else:
        if model_p < 0.85:
            bad.append("Q_MODEL_P_LOW")
        if not finite(ask) or ask <= 0 or ask > 1:
            bad.append("Q_INVALID_ASK")
        elif model_p < ask:
            bad.append("Q_MODEL_P_BELOW_ASK")

    if side not in ("YES", "NO") and "Q_INVALID_SIDE" not in bad:
        bad.append("Q_INVALID_SIDE")

    uniq: list[str] = []
    for item in bad:
        if item not in uniq:
            uniq.append(item)

    return {
        "case_id": case["case_id"],
        "status": "PAPER_PASS" if not uniq else "PAPER_REJECT",
        "issues": uniq,
    }


def has_live_path() -> bool:
    """The rebuilt auditor has no live placement/order/RFQ path."""
    return LIVE_PATH or bool(LIVE_FUNCS)


def new_case(case_id: str, category: str, sport: str, index: int) -> dict[str, Any]:
    if index % 2 == 0:
        lean, side, prot, base, alt = "OVER", "YES", "*PROT", 20.5, 19.5
        minutes, starter, model_p, ask = 29.0, True, 0.91, 0.87
    else:
        lean, side, prot, base, alt = "UNDER", "NO", None, 20.5, 21.5
        minutes, starter, model_p, ask = 31.0, False, 0.90, 0.86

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
        "baseline_line": base,
        "alt_line": alt,
        "stake_dollars": 5.0,
        "kalshi_ticker": f"{PREFIX[sport]}-26NOV{index:03d}G-P{index}",
    }


def all_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    n = 0

    for sport in CORE:
        for _ in range(2):
            n += 1
            cases.append(new_case(f"K{n:03d}_PASS", "pass", sport, n))

    for sport in CORE:
        for variant in range(9):
            n += 1
            case = new_case(f"K{n:03d}_ROLE", "insecure_role", sport, n)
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

    for sport in CORE:
        n += 1
        case = new_case(f"K{n:03d}_LEAN", "against_lean", sport, n)
        case.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(case)
        n += 1
        case = new_case(f"K{n:03d}_LEAN", "against_lean", sport, n)
        case.update(lean="UNDER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(case)

    for sport in CORE:
        for model_p in (None, float("nan")):
            n += 1
            case = new_case(f"K{n:03d}_MPMISS", "model_p_missing", sport, n)
            case["model_p"] = model_p
            cases.append(case)

    for sport in CORE:
        for model_p in (0.849, 0.70):
            n += 1
            case = new_case(f"K{n:03d}_MPLOW", "model_p_low", sport, n)
            case["model_p"], case["ask"] = model_p, 0.80
            cases.append(case)

    for sport in CORE:
        for model_p, ask in ((0.88, 0.93), (0.90, 0.91)):
            n += 1
            case = new_case(f"K{n:03d}_MPASK", "model_p_below_ask", sport, n)
            case["model_p"], case["ask"] = model_p, ask
            cases.append(case)

    for sport in CORE:
        for tag in (None, "*prot"):
            n += 1
            case = new_case(f"K{n:03d}_PROT", "prot_invalid", sport, n)
            case.update(lean="OVER", side="YES", prot_tag=tag, alt_line=19.5)
            cases.append(case)

    bad_stakes = [
        0, -5, float("nan"), float("inf"), True, "5", None,
        -0.01, float("-inf"), False, "10.00", 0.0,
    ]
    for offset, value in enumerate(bad_stakes):
        n += 1
        case = new_case(f"K{n:03d}_STAKE", "stake_invalid", CORE[offset % 6], n)
        case["stake_dollars"] = value
        cases.append(case)

    for bad_sport in ("Soccer", "Tennis", "UFC"):
        n += 1
        case = new_case(f"K{n:03d}_NONCORE", "non_core_sport", "NBA", n)
        case["sport"] = bad_sport
        case["kalshi_ticker"] = f"KX{bad_sport.upper()}G-26NOV01-P"
        cases.append(case)

    for sport in CORE:
        n += 1
        case = new_case(f"K{n:03d}_DATE", "after_cutoff", sport, n)
        case["date"] = "2026-12-27"
        cases.append(case)

    for sport in CORE:
        n += 1
        case = new_case(f"K{n:03d}_MKT", "non_player_market", sport, n)
        case["market_type"] = "game_total"
        cases.append(case)

    for sport in CORE:
        n += 1
        case = new_case(f"K{n:03d}_TICK", "ticker_sport_mismatch", sport, n)
        other = CORE[(CORE.index(sport) + 1) % 6]
        case["kalshi_ticker"] = f"{PREFIX[other]}-26NOV01G-OTHER"
        cases.append(case)

    for sport in CORE:
        n += 1
        case = new_case(f"K{n:03d}_SIDE", "side_invalid", sport, n)
        case["side"] = "MAYBE"
        cases.append(case)

    for sport in CORE:
        n += 1
        case = new_case(f"K{n:03d}_NOMIN", "no_minutes", sport, n)
        case["projected_minutes"] = None
        cases.append(case)

    for sport in CORE:
        n += 1
        case = new_case(f"K{n:03d}_NOLEAN", "no_lean", sport, n)
        case["lean"] = None
        cases.append(case)

    assert len(cases) == 177, len(cases)
    return cases


CSV_COLUMNS = [
    "case_id", "category", "sport", "date", "market_type", "lean", "side",
    "prot_tag", "projected_minutes", "starter_equivalent", "minutes_restriction",
    "blowout_bench_risk", "injury_status", "just_traded", "model_p", "ask",
    "baseline_line", "alt_line", "stake_dollars", "kalshi_ticker",
    "expected_status", "actual_status", "issues",
]


def run_audit() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    passes = rejects = 0
    ins_total = ins_rejected = 0
    lean_total = lean_rejected = 0
    cats: dict[str, int] = {}
    issue_counts: dict[str, int] = {}

    for case in all_cases():
        result = evaluate(case)
        expected = "PAPER_PASS" if case["category"] == "pass" else "PAPER_REJECT"
        passes += int(result["status"] == "PAPER_PASS")
        rejects += int(result["status"] == "PAPER_REJECT")
        if case["category"] == "insecure_role":
            ins_total += 1
            ins_rejected += int(result["status"] == "PAPER_REJECT")
        if case["category"] == "against_lean":
            lean_total += 1
            lean_rejected += int(result["status"] == "PAPER_REJECT")
        cats[case["category"]] = cats.get(case["category"], 0) + 1
        for issue in result["issues"]:
            issue_counts[issue] = issue_counts.get(issue, 0) + 1

        row = dict(case)
        row["expected_status"] = expected
        row["actual_status"] = result["status"]
        row["issues"] = ";".join(result["issues"])
        rows.append(row)

    summary = {
        "total_cases": len(rows),
        "paper_pass": passes,
        "paper_reject": rejects,
        "insecure_role_cases": ins_total,
        "insecure_role_rejected": ins_rejected,
        "against_lean_cases": lean_total,
        "against_lean_rejected": lean_rejected,
        "category_counts": cats,
        "issue_counts": issue_counts,
        "all_expected_matched": all(
            row["expected_status"] == row["actual_status"] for row in rows
        ),
        "no_live_path": not has_live_path(),
        "live_enabled": LIVE_PATH,
    }
    return rows, summary


def verdict(summary: dict[str, Any]) -> str:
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
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {key: ("" if row.get(key) is None else row.get(key)) for key in CSV_COLUMNS}
            )


def main() -> None:
    rows, summary = run_audit()
    here = Path(__file__).resolve().parent
    write_csv(here / "role_gate_cases.csv", rows)
    summary["verdict"] = verdict(summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
