#!/usr/bin/env python3
"""Lane 107 — independent synthetic audit of the Lane 103 side-first role gate.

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
CAP = "2026-12-26"
HOLDOUT = "2026-12-28"
PREFIX = {
    "NBA": "KXNBAPTS",
    "NFL": "KXNFLPASSYDS",
    "NHL": "KXNHLPTS",
    "NCAAB": "KXNCAAMBSPREAD",
    "NCAAF": "KXNCAAFGAME",
    "MLB": "KXMLBGAME",
}
SPORT_TOKEN = {
    "NBA": "NBA",
    "NFL": "NFL",
    "NHL": "NHL",
    "NCAAB": "NCAAM",
    "NCAAF": "NCAAF",
    "MLB": "MLB",
}
BAD_STATUS = {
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


def finite(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def ticker_ok(sport: str, ticker: Any) -> bool:
    if not isinstance(ticker, str) or "-" not in ticker:
        return False
    token = SPORT_TOKEN.get(sport)
    return token is not None and token in ticker.split("-", 1)[0].upper()


def role_bad(case: dict[str, Any]) -> list[str]:
    bad: list[str] = []
    minutes = case.get("projected_minutes")
    if minutes is None or not finite(minutes):
        bad.append("S_NO_MINUTES")
    else:
        starter_ok = (
            case.get("starter_equivalent") is True
            and case.get("minutes_restriction") is False
        )
        if minutes < 25.0 and not starter_ok:
            bad.append("S_INSECURE_ROLE")
    blowout = case.get("blowout_bench_risk")
    if not (
        blowout is False
        or (isinstance(blowout, str) and blowout.strip().lower() == "low")
    ):
        bad.append("S_BLOWOUT_RISK")
    status = case.get("injury_status")
    if isinstance(status, str) and status.strip().lower() in BAD_STATUS:
        bad.append("S_INJURY_STATUS")
    if case.get("just_traded") is True:
        bad.append("S_JUST_TRADED")
    return bad


def lean_bad(case: dict[str, Any]) -> list[str]:
    bad: list[str] = []
    side, lean = case.get("side"), case.get("lean")
    base, alt = case.get("baseline_line"), case.get("alt_line")
    if side not in ("YES", "NO"):
        bad.append("S_INVALID_SIDE")
    if lean not in ("OVER", "UNDER"):
        bad.append("S_INVALID_LEAN")
    if not finite(base) or not finite(alt):
        bad.append("S_INVALID_LINE")
    if bad:
        return bad
    if lean == "OVER":
        ok = side == "YES" and alt < base
    else:
        ok = side == "NO" and alt > base
    if not ok:
        bad.append("S_AGAINST_LEAN")
    return bad


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    bad: list[str] = []
    sport = case.get("sport")
    if sport not in CORE:
        bad.append("S_NON_CORE_SPORT")
    elif not ticker_ok(sport, case.get("kalshi_ticker")):
        bad.append("S_TICKER_SPORT_MISMATCH")
    date = case.get("date")
    if not isinstance(date, str) or len(date) != 10:
        bad.append("S_INVALID_DATE")
    elif date > CAP:
        bad.append("S_DATE_AFTER_2026_12_26")
    if case.get("market_type") != "player_prop":
        bad.append("S_NON_PLAYER_MARKET")
    side = case.get("side")
    if side == "YES" and case.get("prot_tag") != "*PROT":
        bad.append("S_PROT_INVALID")
    stake = case.get("stake_dollars")
    if not finite(stake) or stake <= 0:
        bad.append("S_INVALID_STAKE")
    bad.extend(role_bad(case))
    bad.extend(lean_bad(case))
    mp, ask = case.get("model_p"), case.get("ask")
    if mp is None or not finite(mp):
        bad.append("S_MODEL_P_MISSING")
    else:
        if mp < 0.85:
            bad.append("S_MODEL_P_LOW")
        if not finite(ask) or ask <= 0 or ask > 1:
            bad.append("S_INVALID_ASK")
        elif mp < ask:
            bad.append("S_MODEL_P_BELOW_ASK")
    if side not in ("YES", "NO") and "S_INVALID_SIDE" not in bad:
        bad.append("S_INVALID_SIDE")
    unique: list[str] = []
    for item in bad:
        if item not in unique:
            unique.append(item)
    return {
        "case_id": case["case_id"],
        "status": "PAPER_PASS" if not unique else "PAPER_REJECT",
        "issues": unique,
    }


def has_live_path() -> bool:
    return LIVE_PATH or bool(LIVE_FUNCS)


def make_case(cid: str, category: str, sport: str, idx: int) -> dict[str, Any]:
    if idx % 2 == 0:
        lean, side, prot, base, alt = "OVER", "YES", "*PROT", 20.5, 19.5
        minutes, starter, mp, ask = 29.0, True, 0.91, 0.87
    else:
        lean, side, prot, base, alt = "UNDER", "NO", None, 20.5, 21.5
        minutes, starter, mp, ask = 31.0, False, 0.90, 0.86
    if idx % 3:
        date = f"2026-11-{(idx % 25) + 1:02d}"
    else:
        date = f"2026-12-{(idx % 20) + 1:02d}"
    return {
        "case_id": cid, "category": category, "sport": sport, "date": date,
        "market_type": "player_prop", "lean": lean, "side": side, "prot_tag": prot,
        "projected_minutes": minutes, "starter_equivalent": starter,
        "minutes_restriction": False, "blowout_bench_risk": "low",
        "injury_status": "Available", "just_traded": False,
        "model_p": mp, "ask": ask, "baseline_line": base, "alt_line": alt,
        "stake_dollars": 5.0,
        "kalshi_ticker": f"{PREFIX[sport]}-26NOV{idx:03d}G-P{idx}",
    }


def build_corpus() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    k = 0
    for sport in CORE:
        for _ in range(2):
            k += 1
            cases.append(make_case(f"N{k:03d}_PASS", "pass", sport, k))
    for sport in CORE:
        for v in range(9):
            k += 1
            c = make_case(f"N{k:03d}_ROLE", "insecure_role", sport, k)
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
        k += 1
        c = make_case(f"N{k:03d}_LEAN", "against_lean", sport, k)
        c.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(c)
        k += 1
        c = make_case(f"N{k:03d}_LEAN", "against_lean", sport, k)
        c.update(lean="UNDER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(c)
    for sport in CORE:
        for mp in (None, float("nan")):
            k += 1
            c = make_case(f"N{k:03d}_MPMISS", "model_p_missing", sport, k)
            c["model_p"] = mp
            cases.append(c)
    for sport in CORE:
        for mp in (0.849, 0.70):
            k += 1
            c = make_case(f"N{k:03d}_MPLOW", "model_p_low", sport, k)
            c["model_p"], c["ask"] = mp, 0.80
            cases.append(c)
    for sport in CORE:
        for mp, ask in ((0.88, 0.93), (0.90, 0.91)):
            k += 1
            c = make_case(f"N{k:03d}_MPASK", "model_p_below_ask", sport, k)
            c["model_p"], c["ask"] = mp, ask
            cases.append(c)
    for sport in CORE:
        for tag in (None, "*prot"):
            k += 1
            c = make_case(f"N{k:03d}_PROT", "prot_invalid", sport, k)
            c.update(lean="OVER", side="YES", prot_tag=tag, alt_line=19.5)
            cases.append(c)
    bad_stakes = [
        0, -5, float("nan"), float("inf"), True, "5", None,
        -0.01, float("-inf"), False, "10.00", 0.0,
    ]
    for j, val in enumerate(bad_stakes):
        k += 1
        c = make_case(f"N{k:03d}_STAKE", "stake_invalid", CORE[j % 6], k)
        c["stake_dollars"] = val
        cases.append(c)
    for bad_sport in ("Soccer", "Tennis", "UFC"):
        k += 1
        c = make_case(f"N{k:03d}_NONCORE", "non_core_sport", "NBA", k)
        c["sport"] = bad_sport
        c["kalshi_ticker"] = f"KX{bad_sport.upper()}G-26NOV01-P"
        cases.append(c)
    for sport in CORE:
        k += 1
        c = make_case(f"N{k:03d}_DATE", "after_cutoff", sport, k)
        c["date"] = "2026-12-27"
        cases.append(c)
    for sport in CORE:
        k += 1
        c = make_case(f"N{k:03d}_MKT", "non_player_market", sport, k)
        c["market_type"] = "game_total"
        cases.append(c)
    for sport in CORE:
        k += 1
        c = make_case(f"N{k:03d}_TICK", "ticker_sport_mismatch", sport, k)
        other = CORE[(CORE.index(sport) + 1) % 6]
        c["kalshi_ticker"] = f"{PREFIX[other]}-26NOV01G-OTHER"
        cases.append(c)
    for sport in CORE:
        k += 1
        c = make_case(f"N{k:03d}_SIDE", "side_invalid", sport, k)
        c["side"] = "MAYBE"
        cases.append(c)
    for sport in CORE:
        k += 1
        c = make_case(f"N{k:03d}_NOMIN", "no_minutes", sport, k)
        c["projected_minutes"] = None
        cases.append(c)
    for sport in CORE:
        k += 1
        c = make_case(f"N{k:03d}_NOLEAN", "no_lean", sport, k)
        c["lean"] = None
        cases.append(c)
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
    n_pass = n_reject = 0
    ins_n = ins_rej = lean_n = lean_rej = 0
    cats: dict[str, int] = {}
    issues_count: dict[str, int] = {}
    for c in build_corpus():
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
            issues_count[issue] = issues_count.get(issue, 0) + 1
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
        "issue_counts": issues_count,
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
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {field: ("" if row.get(field) is None else row.get(field)) for field in CSV_FIELDS}
            )


def main() -> None:
    rows, summary = run_audit()
    here = Path(__file__).resolve().parent
    write_csv(here / "role_gate_cases.csv", rows)
    summary["verdict"] = verdict(summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
