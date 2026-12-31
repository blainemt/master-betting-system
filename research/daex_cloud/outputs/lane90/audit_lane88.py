#!/usr/bin/env python3
"""Lane 90 — independent synthetic audit of the Lane 88 side-first role gate.

Research/paper only. Standard library only. No real market data, no network,
no database, no bets/orders/RFQs, no live placement path. No import or
dependency on Lane 88/85/83/81 files; independent rebuild. All metrics are
synthetic. Rechecks: core 6 + ticker match, synthetic date <= 2026-12-26,
player props only, minutes>=25 or unrestricted starter, low blowout risk,
Out/Doubtful/Questionable/GTD/DTD/just-traded rejected, side-first direction,
model_p present/finite/>=0.85/>=ask, exact *PROT on YES props, positive finite
dollar stakes, paper-only statuses.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

CORE6 = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
DATE_MAX = "2026-12-26"
HOLDOUT_FIRST = "2026-12-28"
PREFIX = {
    "NBA": "KXNBAPTS",
    "NFL": "KXNFLPASSYDS",
    "NHL": "KXNHLPTS",
    "NCAAB": "KXNCAAMBSPREAD",
    "NCAAF": "KXNCAAFGAME",
    "MLB": "KXMLBGAME",
}
TOKENS = {"NBA": "NBA", "NFL": "NFL", "NHL": "NHL", "NCAAB": "NCAAM", "NCAAF": "NCAAF", "MLB": "MLB"}
INJURY_REJECT = {
    "out", "doubtful", "questionable", "gtd", "dtd",
    "game-time decision", "game time decision", "day-to-day", "day to day",
}
LIVE_PATH = False
LIVE_FUNCS: tuple[str, ...] = ()


def finite_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def ticker_valid(sport: str, ticker: Any) -> bool:
    if not isinstance(ticker, str) or "-" not in ticker:
        return False
    tok = TOKENS.get(sport)
    return tok is not None and tok in ticker.split("-", 1)[0].upper()


def role_issues(c: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    mins = c.get("projected_minutes")
    if mins is None or not finite_num(mins):
        issues.append("E_NO_MINUTES")
    else:
        minutes_ok = mins >= 25.0
        starter_ok = (c.get("starter_equivalent") is True) and (c.get("minutes_restriction") is False)
        if not (minutes_ok or starter_ok):
            issues.append("E_INSECURE_ROLE")
    blow = c.get("blowout_bench_risk")
    if not (blow is False or (isinstance(blow, str) and blow.strip().lower() == "low")):
        issues.append("E_BLOWOUT_RISK")
    inj = c.get("injury_status")
    if isinstance(inj, str) and inj.strip().lower() in INJURY_REJECT:
        issues.append("E_INJURY_STATUS")
    if c.get("just_traded") is True:
        issues.append("E_JUST_TRADED")
    return issues


def direction_issues(c: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    side, lean = c.get("side"), c.get("lean")
    base, alt = c.get("baseline_line"), c.get("alt_line")
    if side not in ("YES", "NO"):
        issues.append("E_INVALID_SIDE")
    if lean not in ("OVER", "UNDER"):
        issues.append("E_INVALID_LEAN")
    if not finite_num(base) or not finite_num(alt):
        issues.append("E_INVALID_LINE")
    if issues:
        return issues
    valid = (side == "YES" and alt < base) if lean == "OVER" else (side == "NO" and alt > base)
    if not valid:
        issues.append("E_AGAINST_LEAN")
    return issues


def evaluate(case: dict[str, Any]) -> dict[str, Any]:
    issues: list[str] = []
    sport = case.get("sport")
    if sport not in CORE6:
        issues.append("E_NON_CORE_SPORT")
    elif not ticker_valid(sport, case.get("kalshi_ticker")):
        issues.append("E_TICKER_SPORT_MISMATCH")
    date = case.get("date")
    if not isinstance(date, str) or len(date) != 10:
        issues.append("E_INVALID_DATE")
    elif date > DATE_MAX:
        issues.append("E_DATE_AFTER_2026_12_26")
    if case.get("market_type") != "player_prop":
        issues.append("E_NON_PLAYER_MARKET")
    side = case.get("side")
    if side == "YES" and case.get("prot_tag") != "*PROT":
        issues.append("E_PROT_INVALID")
    stake = case.get("stake_dollars")
    if not finite_num(stake) or stake <= 0:
        issues.append("E_INVALID_STAKE")
    issues.extend(role_issues(case))
    issues.extend(direction_issues(case))
    mp, ask = case.get("model_p"), case.get("ask")
    if mp is None or not finite_num(mp):
        issues.append("E_MODEL_P_MISSING")
    else:
        if mp < 0.85:
            issues.append("E_MODEL_P_LOW")
        if not finite_num(ask) or ask <= 0 or ask > 1:
            issues.append("E_INVALID_ASK")
        elif mp < ask:
            issues.append("E_MODEL_P_BELOW_ASK")
    if side not in ("YES", "NO") and "E_INVALID_SIDE" not in issues:
        issues.append("E_INVALID_SIDE")
    seen: list[str] = []
    for x in issues:
        if x not in seen:
            seen.append(x)
    return {"case_id": case["case_id"], "status": "PAPER_PASS" if not seen else "PAPER_REJECT", "issues": seen}


def has_live_path() -> bool:
    """Independent auditor has no placement/order/RFQ path."""
    return LIVE_PATH or len(LIVE_FUNCS) > 0


def case_seed(cid: str, cat: str, sport: str, n: int) -> dict[str, Any]:
    over = (n % 2 == 0)
    if over:
        lean, side, prot, base, alt = "OVER", "YES", "*PROT", 20.5, 19.5
    else:
        lean, side, prot, base, alt = "UNDER", "NO", None, 20.5, 21.5
    date = f"2026-11-{(n % 25) + 1:02d}" if n % 3 else f"2026-12-{(n % 20) + 1:02d}"
    return {
        "case_id": cid, "category": cat, "sport": sport, "date": date,
        "market_type": "player_prop", "lean": lean, "side": side, "prot_tag": prot,
        "projected_minutes": 29.0 if over else 31.0,
        "starter_equivalent": over, "minutes_restriction": False,
        "blowout_bench_risk": "low", "injury_status": "Available", "just_traded": False,
        "model_p": 0.91 if over else 0.90, "ask": 0.87 if over else 0.86,
        "baseline_line": base, "alt_line": alt, "stake_dollars": 5.0,
        "kalshi_ticker": f"{PREFIX[sport]}-26NOV{n:03d}G-P{n}",
    }


def build_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    k = 0
    for sport in CORE6:
        for _ in range(2):
            k += 1
            cases.append(case_seed(f"E{k:03d}_PASS", "pass", sport, k))
    for sport in CORE6:
        for v in range(9):
            k += 1
            c = case_seed(f"E{k:03d}_ROLE", "insecure_role", sport, k)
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
    for sport in CORE6:
        k += 1
        c = case_seed(f"E{k:03d}_LEAN", "against_lean", sport, k)
        c.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(c)
        k += 1
        c = case_seed(f"E{k:03d}_LEAN", "against_lean", sport, k)
        c.update(lean="UNDER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(c)
    for sport in CORE6:
        for mp in (None, float("nan")):
            k += 1
            c = case_seed(f"E{k:03d}_MPMISS", "model_p_missing", sport, k)
            c["model_p"] = mp
            cases.append(c)
    for sport in CORE6:
        for mp in (0.849, 0.70):
            k += 1
            c = case_seed(f"E{k:03d}_MPLOW", "model_p_low", sport, k)
            c["model_p"], c["ask"] = mp, 0.80
            cases.append(c)
    for sport in CORE6:
        for mp, ask in ((0.88, 0.93), (0.90, 0.91)):
            k += 1
            c = case_seed(f"E{k:03d}_MPASK", "model_p_below_ask", sport, k)
            c["model_p"], c["ask"] = mp, ask
            cases.append(c)
    for sport in CORE6:
        for tag in (None, "*prot"):
            k += 1
            c = case_seed(f"E{k:03d}_PROT", "prot_invalid", sport, k)
            c.update(lean="OVER", side="YES", prot_tag=tag, alt_line=19.5)
            cases.append(c)
    bad_stakes = [0, -5, float("nan"), float("inf"), True, "5", None,
                  -0.01, float("-inf"), False, "10.00", 0.0]
    for j, val in enumerate(bad_stakes):
        k += 1
        c = case_seed(f"E{k:03d}_STAKE", "stake_invalid", CORE6[j % 6], k)
        c["stake_dollars"] = val
        cases.append(c)
    for bad_sport in ("Soccer", "Tennis", "UFC"):
        k += 1
        c = case_seed(f"E{k:03d}_NONCORE", "non_core_sport", "NBA", k)
        c["sport"] = bad_sport
        c["kalshi_ticker"] = f"KX{bad_sport.upper()}G-26NOV01-P"
        cases.append(c)
    for sport in CORE6:
        k += 1
        c = case_seed(f"E{k:03d}_DATE", "after_cutoff", sport, k)
        c["date"] = "2026-12-27"
        cases.append(c)
    for sport in CORE6:
        k += 1
        c = case_seed(f"E{k:03d}_MKT", "non_player_market", sport, k)
        c["market_type"] = "game_total"
        cases.append(c)
    for sport in CORE6:
        k += 1
        c = case_seed(f"E{k:03d}_TICK", "ticker_sport_mismatch", sport, k)
        other = CORE6[(CORE6.index(sport) + 1) % 6]
        c["kalshi_ticker"] = f"{PREFIX[other]}-26NOV01G-OTHER"
        cases.append(c)
    for sport in CORE6:
        k += 1
        c = case_seed(f"E{k:03d}_SIDE", "side_invalid", sport, k)
        c["side"] = "MAYBE"
        cases.append(c)
    for sport in CORE6:
        k += 1
        c = case_seed(f"E{k:03d}_NOMIN", "no_minutes", sport, k)
        c["projected_minutes"] = None
        cases.append(c)
    for sport in CORE6:
        k += 1
        c = case_seed(f"E{k:03d}_NOLEAN", "no_lean", sport, k)
        c["lean"] = None
        cases.append(c)
    assert len(cases) == 177, len(cases)
    return cases


CSV_HEADERS = [
    "case_id", "category", "sport", "date", "market_type", "lean", "side", "prot_tag",
    "projected_minutes", "starter_equivalent", "minutes_restriction", "blowout_bench_risk",
    "injury_status", "just_traded", "model_p", "ask", "baseline_line", "alt_line",
    "stake_dollars", "kalshi_ticker", "expected_status", "actual_status", "issues",
]


def run_audit() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    n_pass = n_reject = ins_total = ins_reject = lean_total = lean_reject = 0
    categories: dict[str, int] = {}
    issues_count: dict[str, int] = {}
    for c in build_cases():
        r = evaluate(c)
        expected = "PAPER_PASS" if c["category"] == "pass" else "PAPER_REJECT"
        n_pass += int(r["status"] == "PAPER_PASS")
        n_reject += int(r["status"] == "PAPER_REJECT")
        if c["category"] == "insecure_role":
            ins_total += 1
            ins_reject += int(r["status"] == "PAPER_REJECT")
        if c["category"] == "against_lean":
            lean_total += 1
            lean_reject += int(r["status"] == "PAPER_REJECT")
        categories[c["category"]] = categories.get(c["category"], 0) + 1
        for x in r["issues"]:
            issues_count[x] = issues_count.get(x, 0) + 1
        row = dict(c)
        row["expected_status"] = expected
        row["actual_status"] = r["status"]
        row["issues"] = ";".join(r["issues"])
        rows.append(row)
    summary = {
        "total_cases": len(rows), "paper_pass": n_pass, "paper_reject": n_reject,
        "insecure_role_cases": ins_total, "insecure_role_rejected": ins_reject,
        "against_lean_cases": lean_total, "against_lean_rejected": lean_reject,
        "category_counts": categories, "issue_counts": issues_count,
        "all_expected_matched": all(r["expected_status"] == r["actual_status"] for r in rows),
        "no_live_path": not has_live_path(), "live_path_enabled": LIVE_PATH,
    }
    return rows, summary


def verdict(summary: dict[str, Any]) -> str:
    rules_ok = (
        summary["all_expected_matched"]
        and summary["no_live_path"]
        and summary["insecure_role_rejected"] == summary["insecure_role_cases"]
        and summary["against_lean_rejected"] == summary["against_lean_cases"]
    )
    if not rules_ok:
        return "DISPUTED"
    if summary["total_cases"] == 177 and summary["paper_pass"] == 12 and summary["paper_reject"] == 165:
        return "REPRODUCED"
    return "PARTIAL"


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_HEADERS, lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in CSV_HEADERS})


def main() -> None:
    rows, summary = run_audit()
    here = Path(__file__).resolve().parent
    write_csv(here / "role_gate_cases.csv", rows)
    summary["verdict"] = verdict(summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
