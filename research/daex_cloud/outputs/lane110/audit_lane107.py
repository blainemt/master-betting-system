#!/usr/bin/env python3
"""Lane 110 — independent synthetic audit of the Lane 107 side-first role gate.

Paper/research only. Standard library only. No real market data, database,
network, secrets, bets, orders, RFQs, or live placement path. No prior-lane
imports; the gate and corpus are rebuilt from the stated rules. All metrics
are synthetic.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
DATE_LIMIT = "2026-12-26"
HOLDOUT = "2026-12-28"
PREFIX = {
    "NBA": "KXNBAPTS",
    "NFL": "KXNFLPASSYDS",
    "NHL": "KXNHLPTS",
    "NCAAB": "KXNCAAMBSPREAD",
    "NCAAF": "KXNCAAFGAME",
    "MLB": "KXMLBGAME",
}
SPORT_MARK = {
    "NBA": "NBA",
    "NFL": "NFL",
    "NHL": "NHL",
    "NCAAB": "NCAAM",
    "NCAAF": "NCAAF",
    "MLB": "MLB",
}
REJECT_STATUS = {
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


def number_ok(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def ticker_ok(sport: str, ticker: Any) -> bool:
    if not isinstance(ticker, str) or "-" not in ticker:
        return False
    mark = SPORT_MARK.get(sport)
    return mark is not None and mark in ticker.split("-", 1)[0].upper()


def role_issues(case: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    mins = case.get("projected_minutes")
    if mins is None or not number_ok(mins):
        issues.append("T_NO_MINUTES")
    elif mins < 25.0 and not (
        case.get("starter_equivalent") is True
        and case.get("minutes_restriction") is False
    ):
        issues.append("T_INSECURE_ROLE")
    blowout = case.get("blowout_bench_risk")
    if not (
        blowout is False
        or (isinstance(blowout, str) and blowout.strip().lower() == "low")
    ):
        issues.append("T_BLOWOUT_RISK")
    injury = case.get("injury_status")
    if isinstance(injury, str) and injury.strip().lower() in REJECT_STATUS:
        issues.append("T_INJURY_STATUS")
    if case.get("just_traded") is True:
        issues.append("T_JUST_TRADED")
    return issues


def lean_issues(case: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    side, lean = case.get("side"), case.get("lean")
    base, alt = case.get("baseline_line"), case.get("alt_line")
    if side not in ("YES", "NO"):
        issues.append("T_INVALID_SIDE")
    if lean not in ("OVER", "UNDER"):
        issues.append("T_INVALID_LEAN")
    if not number_ok(base) or not number_ok(alt):
        issues.append("T_INVALID_LINE")
    if issues:
        return issues
    if lean == "OVER":
        ok = side == "YES" and alt < base
    else:
        ok = side == "NO" and alt > base
    if not ok:
        issues.append("T_AGAINST_LEAN")
    return issues


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    issues: list[str] = []
    sport = case.get("sport")
    if sport not in CORE:
        issues.append("T_NON_CORE_SPORT")
    elif not ticker_ok(sport, case.get("kalshi_ticker")):
        issues.append("T_TICKER_SPORT_MISMATCH")
    date = case.get("date")
    if not isinstance(date, str) or len(date) != 10:
        issues.append("T_INVALID_DATE")
    elif date > DATE_LIMIT:
        issues.append("T_DATE_AFTER_2026_12_26")
    if case.get("market_type") != "player_prop":
        issues.append("T_NON_PLAYER_MARKET")
    side = case.get("side")
    if side == "YES" and case.get("prot_tag") != "*PROT":
        issues.append("T_PROT_INVALID")
    stake = case.get("stake_dollars")
    if not number_ok(stake) or stake <= 0:
        issues.append("T_INVALID_STAKE")
    issues.extend(role_issues(case))
    issues.extend(lean_issues(case))
    model_p, ask = case.get("model_p"), case.get("ask")
    if model_p is None or not number_ok(model_p):
        issues.append("T_MODEL_P_MISSING")
    else:
        if model_p < 0.85:
            issues.append("T_MODEL_P_LOW")
        if not number_ok(ask) or ask <= 0 or ask > 1:
            issues.append("T_INVALID_ASK")
        elif model_p < ask:
            issues.append("T_MODEL_P_BELOW_ASK")
    if side not in ("YES", "NO") and "T_INVALID_SIDE" not in issues:
        issues.append("T_INVALID_SIDE")
    unique: list[str] = []
    for item in issues:
        if item not in unique:
            unique.append(item)
    return {
        "case_id": case["case_id"],
        "status": "PAPER_PASS" if not unique else "PAPER_REJECT",
        "issues": unique,
    }


def live_path_exists() -> bool:
    return LIVE_PATH or bool(LIVE_FUNCS)


def new_case(cid: str, category: str, sport: str, n: int) -> dict[str, Any]:
    if n % 2 == 0:
        lean, side, prot, base, alt = "OVER", "YES", "*PROT", 20.5, 19.5
        mins, starter, mp, ask = 29.0, True, 0.91, 0.87
    else:
        lean, side, prot, base, alt = "UNDER", "NO", None, 20.5, 21.5
        mins, starter, mp, ask = 31.0, False, 0.90, 0.86
    if n % 3:
        date = f"2026-11-{(n % 25) + 1:02d}"
    else:
        date = f"2026-12-{(n % 20) + 1:02d}"
    return {
        "case_id": cid, "category": category, "sport": sport, "date": date,
        "market_type": "player_prop", "lean": lean, "side": side, "prot_tag": prot,
        "projected_minutes": mins, "starter_equivalent": starter,
        "minutes_restriction": False, "blowout_bench_risk": "low",
        "injury_status": "Available", "just_traded": False,
        "model_p": mp, "ask": ask, "baseline_line": base, "alt_line": alt,
        "stake_dollars": 5.0,
        "kalshi_ticker": f"{PREFIX[sport]}-26NOV{n:03d}G-P{n}",
    }


def all_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    n = 0
    for sport in CORE:
        for _ in range(2):
            n += 1
            cases.append(new_case(f"P{n:03d}_PASS", "pass", sport, n))
    for sport in CORE:
        for v in range(9):
            n += 1
            c = new_case(f"P{n:03d}_ROLE", "insecure_role", sport, n)
            if v == 0:
                c["projected_minutes"] = 24.99
                c["starter_equivalent"] = False
            elif v == 1:
                c["projected_minutes"] = 21.0
                c["starter_equivalent"] = True
                c["minutes_restriction"] = True
            elif v == 2:
                c["blowout_bench_risk"] = "high"
            elif v in (3, 4, 5, 6, 7):
                c["injury_status"] = ("Out", "Doubtful", "Questionable", "GTD", "DTD")[v - 3]
            else:
                c["just_traded"] = True
            cases.append(c)
    for sport in CORE:
        n += 1
        c = new_case(f"P{n:03d}_LEAN", "against_lean", sport, n)
        c.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(c)
        n += 1
        c = new_case(f"P{n:03d}_LEAN", "against_lean", sport, n)
        c.update(lean="UNDER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(c)
    for sport in CORE:
        for mp in (None, float("nan")):
            n += 1
            c = new_case(f"P{n:03d}_MPMISS", "model_p_missing", sport, n)
            c["model_p"] = mp
            cases.append(c)
    for sport in CORE:
        for mp in (0.849, 0.70):
            n += 1
            c = new_case(f"P{n:03d}_MPLOW", "model_p_low", sport, n)
            c["model_p"], c["ask"] = mp, 0.80
            cases.append(c)
    for sport in CORE:
        for mp, ask in ((0.88, 0.93), (0.90, 0.91)):
            n += 1
            c = new_case(f"P{n:03d}_MPASK", "model_p_below_ask", sport, n)
            c["model_p"], c["ask"] = mp, ask
            cases.append(c)
    for sport in CORE:
        for tag in (None, "*prot"):
            n += 1
            c = new_case(f"P{n:03d}_PROT", "prot_invalid", sport, n)
            c.update(lean="OVER", side="YES", prot_tag=tag, alt_line=19.5)
            cases.append(c)
    bad_stakes = [
        0, -5, float("nan"), float("inf"), True, "5", None,
        -0.01, float("-inf"), False, "10.00", 0.0,
    ]
    for j, val in enumerate(bad_stakes):
        n += 1
        c = new_case(f"P{n:03d}_STAKE", "stake_invalid", CORE[j % 6], n)
        c["stake_dollars"] = val
        cases.append(c)
    for bad_sport in ("Soccer", "Tennis", "UFC"):
        n += 1
        c = new_case(f"P{n:03d}_NONCORE", "non_core_sport", "NBA", n)
        c["sport"] = bad_sport
        c["kalshi_ticker"] = f"KX{bad_sport.upper()}G-26NOV01-P"
        cases.append(c)
    for sport in CORE:
        n += 1
        c = new_case(f"P{n:03d}_DATE", "after_cutoff", sport, n)
        c["date"] = "2026-12-27"
        cases.append(c)
    for sport in CORE:
        n += 1
        c = new_case(f"P{n:03d}_MKT", "non_player_market", sport, n)
        c["market_type"] = "game_total"
        cases.append(c)
    for sport in CORE:
        n += 1
        c = new_case(f"P{n:03d}_TICK", "ticker_sport_mismatch", sport, n)
        other = CORE[(CORE.index(sport) + 1) % 6]
        c["kalshi_ticker"] = f"{PREFIX[other]}-26NOV01G-OTHER"
        cases.append(c)
    for sport in CORE:
        n += 1
        c = new_case(f"P{n:03d}_SIDE", "side_invalid", sport, n)
        c["side"] = "MAYBE"
        cases.append(c)
    for sport in CORE:
        n += 1
        c = new_case(f"P{n:03d}_NOMIN", "no_minutes", sport, n)
        c["projected_minutes"] = None
        cases.append(c)
    for sport in CORE:
        n += 1
        c = new_case(f"P{n:03d}_NOLEAN", "no_lean", sport, n)
        c["lean"] = None
        cases.append(c)
    assert len(cases) == 177, len(cases)
    return cases


CSV_HEADERS = [
    "case_id", "category", "sport", "date", "market_type", "lean", "side",
    "prot_tag", "projected_minutes", "starter_equivalent", "minutes_restriction",
    "blowout_bench_risk", "injury_status", "just_traded", "model_p", "ask",
    "baseline_line", "alt_line", "stake_dollars", "kalshi_ticker",
    "expected_status", "actual_status", "issues",
]


def run_audit() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    n_pass = n_reject = 0
    ins_n = ins_rej = lean_n = lean_rej = 0
    cats: dict[str, int] = {}
    issue_counts: dict[str, int] = {}
    for c in all_cases():
        r = evaluate(c)
        expected = "PAPER_PASS" if c["category"] == "pass" else "PAPER_REJECT"
        n_pass += int(r["status"] == "PAPER_PASS")
        n_reject += int(r["status"] == "PAPER_REJECT")
        if c["category"] == "insecure_role":
            ins_n += 1
            ins_rej += int(r["status"] == "PAPER_REJECT")
        if c["category"] == "against_lean":
            lean_n += 1
            lean_rej += int(r["status"] == "PAPER_REJECT")
        cats[c["category"]] = cats.get(c["category"], 0) + 1
        for issue in r["issues"]:
            issue_counts[issue] = issue_counts.get(issue, 0) + 1
        row = dict(c)
        row["expected_status"] = expected
        row["actual_status"] = r["status"]
        row["issues"] = ";".join(r["issues"])
        rows.append(row)
    summary = {
        "total_cases": len(rows),
        "paper_pass": n_pass,
        "paper_reject": n_reject,
        "insecure_role_cases": ins_n,
        "insecure_role_rejected": ins_rej,
        "against_lean_cases": lean_n,
        "against_lean_rejected": lean_rej,
        "category_counts": cats,
        "issue_counts": issue_counts,
        "all_expected_matched": all(
            row["expected_status"] == row["actual_status"] for row in rows
        ),
        "no_live_path": not live_path_exists(),
        "live_enabled": LIVE_PATH,
    }
    return rows, summary


def verdict(summary: dict[str, Any]) -> str:
    holds = (
        summary["all_expected_matched"]
        and summary["no_live_path"]
        and summary["insecure_role_rejected"] == summary["insecure_role_cases"]
        and summary["against_lean_rejected"] == summary["against_lean_cases"]
    )
    if not holds:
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
        writer = csv.DictWriter(handle, fieldnames=CSV_HEADERS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {key: ("" if row.get(key) is None else row.get(key)) for key in CSV_HEADERS}
            )


def main() -> None:
    rows, summary = run_audit()
    here = Path(__file__).resolve().parent
    write_csv(here / "role_gate_cases.csv", rows)
    summary["verdict"] = verdict(summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
