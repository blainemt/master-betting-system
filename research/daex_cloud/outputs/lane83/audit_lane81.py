#!/usr/bin/env python3
"""Lane 83 — independent synthetic audit of the Lane 81 side-first role gate.

Research/paper only. No real market data, no network, no databases, no bets,
no orders/RFQs, no live placement path. Standard library only. All numbers are
synthetic. Rebuilt independently (no imports from or dependency on Lane 81).

Rules checked for side-first props:
  - core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB), separately
  - synthetic dates <= 2026-12-26 (never the Dec 28 2026-Feb 25 2027 holdout)
  - player props only; ticker prefix must match the labeled sport
  - role: projected_minutes >= 25, OR starter_equivalent with no minutes
    restriction; low blowout-bench risk; reject Out/Doubtful/Questionable/
    GTD/DTD/just-traded
  - side-first direction: lean OVER -> YES on a lower alt line;
    lean UNDER -> NO on a higher alt line; anything else is against-lean
  - model_p present, finite, >= 0.85, and >= the side ask
  - YES player props require exact '*PROT'; NO does not require a tag
  - stake is a positive finite numeric dollar amount (no bool/str/NaN/Inf)
  - paper status only: PAPER_PASS or PAPER_REJECT; no live path.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

CORE6 = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
DATE_CUTOFF = "2026-12-26"
HELDOUT_START = "2026-12-28"
BANNED_STATUSES = {
    "out", "doubtful", "questionable", "gtd", "dtd",
    "game-time decision", "game time decision", "day-to-day", "day to day",
}
TOKEN = {
    "NBA": "KXNBAPTS",
    "NFL": "KXNFLPASSYDS",
    "NHL": "KXNHLPTS",
    "NCAAB": "KXNCAAMBSPREAD",
    "NCAAF": "KXNCAAFGAME",
    "MLB": "KXMLBGAME",
}
TOKEN_CHECK = {
    "NBA": "NBA",
    "NFL": "NFL",
    "NHL": "NHL",
    "NCAAB": "NCAAM",
    "NCAAF": "NCAAF",
    "MLB": "MLB",
}
PLACEMENT_ALLOWED = False
LIVE_PLACEMENT_METHODS: tuple[str, ...] = ()


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def ticker_matches_sport(sport: str, ticker: Any) -> bool:
    if not isinstance(ticker, str) or not ticker:
        return False
    token = TOKEN_CHECK.get(sport)
    if token is None:
        return False
    prefix = ticker.split("-", 1)[0].upper()
    return token in prefix


def role_reasons(case: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    minutes = case.get("projected_minutes")
    starter = case.get("starter_equivalent") is True
    restriction = case.get("minutes_restriction")
    if minutes is None or not is_number(minutes):
        reasons.append("REJECT_NO_PROJECTED_MINUTES")
    else:
        minutes_ok = minutes >= 25.0
        starter_ok = starter and restriction is False
        if not (minutes_ok or starter_ok):
            reasons.append("REJECT_INSECURE_ROLE")
    blowout = case.get("blowout_bench_risk")
    low_blowout = (blowout is False) or (isinstance(blowout, str) and blowout.strip().lower() == "low")
    if not low_blowout:
        reasons.append("REJECT_INSECURE_ROLE_BLOWOUT")
    status = case.get("injury_status")
    if isinstance(status, str) and status.strip().lower() in BANNED_STATUSES:
        reasons.append("REJECT_INJURY_STATUS")
    if case.get("just_traded") is True:
        reasons.append("REJECT_JUST_TRADED")
    return reasons


def direction_reasons(case: dict[str, Any]) -> list[str]:
    reasons: list[str] = []
    side = case.get("side")
    lean = case.get("lean")
    base = case.get("baseline_line")
    alt = case.get("alt_line")
    if side not in ("YES", "NO"):
        reasons.append("REJECT_INVALID_SIDE")
    if lean not in ("OVER", "UNDER"):
        reasons.append("REJECT_INVALID_LEAN")
    if not is_number(base) or not is_number(alt):
        reasons.append("REJECT_INVALID_LINE")
    if reasons:
        return reasons
    if lean == "OVER":
        ok = side == "YES" and alt < base
    else:
        ok = side == "NO" and alt > base
    if not ok:
        reasons.append("REJECT_AGAINST_LEAN")
    return reasons


def evaluate_case(case: dict[str, Any]) -> dict[str, Any]:
    reasons: list[str] = []
    sport = case.get("sport")
    if sport not in CORE6:
        reasons.append("REJECT_NON_CORE_SPORT")
    else:
        if not ticker_matches_sport(sport, case.get("kalshi_ticker")):
            reasons.append("REJECT_TICKER_SPORT_MISMATCH")
    date = case.get("date")
    if not isinstance(date, str) or len(date) != 10:
        reasons.append("REJECT_INVALID_DATE")
    elif date > DATE_CUTOFF:
        reasons.append("REJECT_DATE_AFTER_2026_12_26")
    if case.get("market_type") != "player_prop":
        reasons.append("REJECT_NON_PLAYER_MARKET")
    side = case.get("side")
    if side not in ("YES", "NO"):
        reasons.append("REJECT_INVALID_SIDE")
    elif side == "YES" and case.get("prot_tag") != "*PROT":
        reasons.append("REJECT_MISSING_OR_INVALID_PROT")
    elif side == "NO":
        pass  # NO player props do not require *PROT
    stake = case.get("stake_dollars")
    if not is_number(stake) or stake <= 0:
        reasons.append("REJECT_INVALID_STAKE")
    reasons.extend(role_reasons(case))
    reasons.extend(direction_reasons(case))
    model_p = case.get("model_p")
    ask = case.get("ask")
    if model_p is None or not is_number(model_p):
        reasons.append("REJECT_MODEL_P_MISSING")
    else:
        if model_p < 0.85:
            reasons.append("REJECT_MODEL_P_LOW")
        if not is_number(ask) or ask <= 0 or ask > 1:
            reasons.append("REJECT_INVALID_ASK")
        elif model_p < ask:
            reasons.append("REJECT_MODEL_P_BELOW_ASK")
    # Deduplicate while preserving order.
    seen: set[str] = set()
    unique = []
    for r in reasons:
        if r not in seen:
            seen.add(r)
            unique.append(r)
    status = "PAPER_PASS" if not unique else "PAPER_REJECT"
    return {"case_id": case["case_id"], "status": status, "reasons": unique}


def live_placement_paths() -> list[str]:
    """Independent rebuild exposes no live placement path; returns empty list."""
    return []


def _base_case(case_id: str, category: str, sport: str, index: int) -> dict[str, Any]:
    over = (index % 2 == 0)
    if over:
        lean, side, prot, base, alt = "OVER", "YES", "*PROT", 20.5, 19.5
    else:
        lean, side, prot, base, alt = "UNDER", "NO", None, 20.5, 21.5
    date = f"2026-11-{(index % 25) + 1:02d}" if index % 3 else f"2026-12-{(index % 20) + 1:02d}"
    ticker = f"{TOKEN[sport]}-26NOV{index:02d}GAME-PLAYER{index}"
    return {
        "case_id": case_id,
        "category": category,
        "sport": sport,
        "date": date,
        "player": f"SYNTH_PLAYER_{sport}_{index}",
        "market_type": "player_prop",
        "lean": lean,
        "side": side,
        "prot_tag": prot,
        "projected_minutes": 31.0 if not over else 29.0,
        "starter_equivalent": over,
        "minutes_restriction": False,
        "blowout_bench_risk": "low",
        "injury_status": "Available",
        "just_traded": False,
        "model_p": 0.91 if over else 0.90,
        "ask": 0.87 if over else 0.86,
        "baseline_line": base,
        "alt_line": alt,
        "stake_dollars": 5.0,
        "kalshi_ticker": ticker,
    }


def build_cases() -> list[dict[str, Any]]:
    """Build 177 deterministic synthetic cases matching the audit design."""
    cases: list[dict[str, Any]] = []
    idx = 0
    # 1) 12 passing cases: 2 per core sport (OVER/YES lower alt, UNDER/NO higher alt)
    for sport in CORE6:
        for direction in (0, 1):
            idx += 1
            cases.append(_base_case(f"C{idx:03d}_PASS", "pass", sport, idx))
    # 2) 54 insecure-role cases: 9 per core sport
    for sport in CORE6:
        for variant in range(9):
            idx += 1
            c = _base_case(f"C{idx:03d}_ROLE", "insecure_role", sport, idx)
            if variant == 0:
                c["projected_minutes"] = 24.0
                c["starter_equivalent"] = False
            elif variant == 1:
                c["projected_minutes"] = 22.0
                c["starter_equivalent"] = True
                c["minutes_restriction"] = True
            elif variant == 2:
                c["blowout_bench_risk"] = "high"
            elif variant == 3:
                c["injury_status"] = "Out"
            elif variant == 4:
                c["injury_status"] = "Doubtful"
            elif variant == 5:
                c["injury_status"] = "Questionable"
            elif variant == 6:
                c["injury_status"] = "GTD"
            elif variant == 7:
                c["injury_status"] = "DTD"
            else:
                c["just_traded"] = True
            cases.append(c)
    # 3) 12 against-lean cases: 2 per core sport
    for sport in CORE6:
        idx += 1
        c = _base_case(f"C{idx:03d}_LEAN", "against_lean", sport, idx)
        c["lean"], c["side"], c["prot_tag"] = "OVER", "NO", None
        c["alt_line"] = 19.5  # lower alt but wrong side
        cases.append(c)
        idx += 1
        c = _base_case(f"C{idx:03d}_LEAN", "against_lean", sport, idx)
        c["lean"], c["side"], c["prot_tag"] = "UNDER", "NO", None
        c["alt_line"] = 19.5  # wrong direction (needs higher alt)
        cases.append(c)
    # 4) 99 other rejects in 12 categories
    # 4a) model_p missing/invalid: 12 (2 per sport)
    for sport in CORE6:
        for val in (None, float("nan")):
            idx += 1
            c = _base_case(f"C{idx:03d}_MPMISS", "model_p_missing", sport, idx)
            c["model_p"] = val
            cases.append(c)
    # 4b) model_p low: 12
    for sport in CORE6:
        for val in (0.84, 0.70):
            idx += 1
            c = _base_case(f"C{idx:03d}_MPLOW", "model_p_low", sport, idx)
            c["model_p"] = val
            c["ask"] = 0.80
            cases.append(c)
    # 4c) model_p below ask: 12
    for sport in CORE6:
        for val in (0.88, 0.90):
            idx += 1
            c = _base_case(f"C{idx:03d}_MPASK", "model_p_below_ask", sport, idx)
            c["model_p"] = val
            c["ask"] = 0.93 if val == 0.88 else 0.91
            cases.append(c)
    # 4d) invalid PROT on YES props: 12
    for sport in CORE6:
        for val in (None, "*prot"):
            idx += 1
            c = _base_case(f"C{idx:03d}_PROT", "prot_invalid", sport, idx)
            c["lean"], c["side"], c["prot_tag"] = "OVER", "YES", val
            c["alt_line"] = 19.5
            cases.append(c)
    # 4e) invalid stakes: 12
    bad_stakes = [0, -5, float("nan"), float("inf"), True, "5", None,
                  -0.01, float("-inf"), False, "10.00", 0.0]
    for j, val in enumerate(bad_stakes):
        idx += 1
        sport = CORE6[j % 6]
        c = _base_case(f"C{idx:03d}_STAKE", "stake_invalid", sport, idx)
        c["stake_dollars"] = val
        cases.append(c)
    # 4f) non-core sports: 3
    for j, sport in enumerate(("Soccer", "Tennis", "UFC")):
        idx += 1
        c = _base_case(f"C{idx:03d}_NONCORE", "non_core_sport", "NBA", idx)
        c["sport"] = sport
        c["kalshi_ticker"] = f"KX{sport.upper()}GAME-26NOV01G-P"
        cases.append(c)
    # 4g) after cutoff/date trap: 6
    for sport in CORE6:
        idx += 1
        c = _base_case(f"C{idx:03d}_DATE", "after_cutoff", sport, idx)
        c["date"] = "2026-12-27"
        cases.append(c)
    # 4h) non-player market: 6
    for sport in CORE6:
        idx += 1
        c = _base_case(f"C{idx:03d}_MKT", "non_player_market", sport, idx)
        c["market_type"] = "game_total"
        cases.append(c)
    # 4i) ticker-sport mismatch: 6
    for sport in CORE6:
        idx += 1
        c = _base_case(f"C{idx:03d}_TICK", "ticker_sport_mismatch", sport, idx)
        other = CORE6[(CORE6.index(sport) + 1) % len(CORE6)]
        c["kalshi_ticker"] = f"{TOKEN[other]}-26NOV01GAME-OTHER"
        cases.append(c)
    # 4j) invalid side: 6
    for sport in CORE6:
        idx += 1
        c = _base_case(f"C{idx:03d}_SIDE", "side_invalid", sport, idx)
        c["side"] = "MAYBE"
        cases.append(c)
    # 4k) no projected minutes: 6
    for sport in CORE6:
        idx += 1
        c = _base_case(f"C{idx:03d}_NOMIN", "no_minutes", sport, idx)
        c["projected_minutes"] = None
        cases.append(c)
    # 4l) no lean: 6
    for sport in CORE6:
        idx += 1
        c = _base_case(f"C{idx:03d}_NOLEAN", "no_lean", sport, idx)
        c["lean"] = None
        cases.append(c)
    assert len(cases) == 177, len(cases)
    return cases


CSV_FIELDS = [
    "case_id", "category", "sport", "date", "player", "market_type", "lean", "side",
    "prot_tag", "projected_minutes", "starter_equivalent", "minutes_restriction",
    "blowout_bench_risk", "injury_status", "just_traded", "model_p", "ask",
    "baseline_line", "alt_line", "stake_dollars", "kalshi_ticker",
    "expected_status", "actual_status", "reasons",
]


def run_audit() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cases = build_cases()
    rows: list[dict[str, Any]] = []
    pass_count = reject_count = 0
    insecure_total = insecure_rejected = 0
    against_total = against_rejected = 0
    category_counts: dict[str, int] = {}
    reason_counts: dict[str, int] = {}
    for case in cases:
        result = evaluate_case(case)
        expected = "PAPER_PASS" if case["category"] == "pass" else "PAPER_REJECT"
        if result["status"] == "PAPER_PASS":
            pass_count += 1
        else:
            reject_count += 1
        if case["category"] == "insecure_role":
            insecure_total += 1
            if result["status"] == "PAPER_REJECT":
                insecure_rejected += 1
        if case["category"] == "against_lean":
            against_total += 1
            if result["status"] == "PAPER_REJECT":
                against_rejected += 1
        category_counts[case["category"]] = category_counts.get(case["category"], 0) + 1
        for reason in result["reasons"]:
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
        row = dict(case)
        row["expected_status"] = expected
        row["actual_status"] = result["status"]
        row["reasons"] = ";".join(result["reasons"])
        rows.append(row)
    summary = {
        "total_cases": len(cases),
        "paper_pass": pass_count,
        "paper_reject": reject_count,
        "insecure_role_cases": insecure_total,
        "insecure_role_rejected": insecure_rejected,
        "against_lean_cases": against_total,
        "against_lean_rejected": against_rejected,
        "category_counts": category_counts,
        "reason_counts": reason_counts,
        "live_placement_paths": live_placement_paths(),
        "placement_allowed": PLACEMENT_ALLOWED,
        "all_expected_outcomes_matched": all(
            r["actual_status"] == r["expected_status"] for r in rows
        ),
    }
    return rows, summary


def determine_verdict(summary: dict[str, Any]) -> str:
    rules_hold = (
        summary["all_expected_outcomes_matched"]
        and summary["placement_allowed"] is False
        and summary["live_placement_paths"] == []
        and summary["against_lean_rejected"] == summary["against_lean_cases"]
        and summary["insecure_role_rejected"] == summary["insecure_role_cases"]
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


def write_cases_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in CSV_FIELDS})


def main() -> None:
    out_dir = Path(__file__).resolve().parent
    rows, summary = run_audit()
    write_cases_csv(out_dir / "role_gate_cases.csv", rows)
    summary["verdict"] = determine_verdict(summary)
    summary["csv_path"] = str(out_dir / "role_gate_cases.csv")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
