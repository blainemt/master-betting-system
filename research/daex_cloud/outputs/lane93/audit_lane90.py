#!/usr/bin/env python3
"""Lane 93 — independent synthetic audit of the Lane 90 side-first role gate.

Paper/research only. Stdlib only. No real market data, DB, network, secrets,
bets, orders, RFQs, or live placement path. No import or dependency on Lane
90/88/85/83/81 files; independent rebuild. All metrics are synthetic.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
CAP_DATE = "2026-12-26"
HOLDOUT_START = "2026-12-28"
TICKER_ROOT = {
    "NBA": "KXNBAPTS",
    "NFL": "KXNFLPASSYDS",
    "NHL": "KXNHLPTS",
    "NCAAB": "KXNCAAMBSPREAD",
    "NCAAF": "KXNCAAFGAME",
    "MLB": "KXMLBGAME",
}
SPORT_TOK = {"NBA": "NBA", "NFL": "NFL", "NHL": "NHL", "NCAAB": "NCAAM", "NCAAF": "NCAAF", "MLB": "MLB"}
BAD_INJURY = {
    "out", "doubtful", "questionable", "gtd", "dtd",
    "game-time decision", "game time decision", "day-to-day", "day to day",
}
LIVE_ENABLED = False
LIVE_HANDLERS: tuple[str, ...] = ()


def is_num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def ticker_sport_ok(sport: str, ticker: Any) -> bool:
    if not isinstance(ticker, str) or "-" not in ticker:
        return False
    tok = SPORT_TOK.get(sport)
    return tok is not None and tok in ticker.split("-", 1)[0].upper()


def check_role(c: dict[str, Any]) -> list[str]:
    bad: list[str] = []
    mins = c.get("projected_minutes")
    if mins is None or not is_num(mins):
        bad.append("X_NO_MINUTES")
    elif mins < 25.0 and not (c.get("starter_equivalent") is True and c.get("minutes_restriction") is False):
        bad.append("X_INSECURE_ROLE")
    blow = c.get("blowout_bench_risk")
    if not (blow is False or (isinstance(blow, str) and blow.strip().lower() == "low")):
        bad.append("X_BLOWOUT_RISK")
    status = c.get("injury_status")
    if isinstance(status, str) and status.strip().lower() in BAD_INJURY:
        bad.append("X_INJURY_STATUS")
    if c.get("just_traded") is True:
        bad.append("X_JUST_TRADED")
    return bad


def check_lean(c: dict[str, Any]) -> list[str]:
    bad: list[str] = []
    side, lean = c.get("side"), c.get("lean")
    base, alt = c.get("baseline_line"), c.get("alt_line")
    if side not in ("YES", "NO"):
        bad.append("X_INVALID_SIDE")
    if lean not in ("OVER", "UNDER"):
        bad.append("X_INVALID_LEAN")
    if not is_num(base) or not is_num(alt):
        bad.append("X_INVALID_LINE")
    if bad:
        return bad
    if lean == "OVER":
        ok = side == "YES" and alt < base
    else:
        ok = side == "NO" and alt > base
    if not ok:
        bad.append("X_AGAINST_LEAN")
    return bad


def check_case(c: dict[str, Any]) -> dict[str, Any]:
    bad: list[str] = []
    sport = c.get("sport")
    if sport not in CORE:
        bad.append("X_NON_CORE_SPORT")
    elif not ticker_sport_ok(sport, c.get("kalshi_ticker")):
        bad.append("X_TICKER_SPORT_MISMATCH")
    d = c.get("date")
    if not isinstance(d, str) or len(d) != 10:
        bad.append("X_INVALID_DATE")
    elif d > CAP_DATE:
        bad.append("X_DATE_AFTER_2026_12_26")
    if c.get("market_type") != "player_prop":
        bad.append("X_NON_PLAYER_MARKET")
    side = c.get("side")
    if side == "YES" and c.get("prot_tag") != "*PROT":
        bad.append("X_PROT_INVALID")
    stake = c.get("stake_dollars")
    if not is_num(stake) or stake <= 0:
        bad.append("X_INVALID_STAKE")
    bad.extend(check_role(c))
    bad.extend(check_lean(c))
    mp, ask = c.get("model_p"), c.get("ask")
    if mp is None or not is_num(mp):
        bad.append("X_MODEL_P_MISSING")
    else:
        if mp < 0.85:
            bad.append("X_MODEL_P_LOW")
        if not is_num(ask) or ask <= 0 or ask > 1:
            bad.append("X_INVALID_ASK")
        elif mp < ask:
            bad.append("X_MODEL_P_BELOW_ASK")
    if side not in ("YES", "NO") and "X_INVALID_SIDE" not in bad:
        bad.append("X_INVALID_SIDE")
    ordered: list[str] = []
    for x in bad:
        if x not in ordered:
            ordered.append(x)
    return {"case_id": c["case_id"], "status": "PAPER_PASS" if not ordered else "PAPER_REJECT", "issues": ordered}


def any_live_path() -> bool:
    """The rebuilt auditor has no live order/placement/RFQ path."""
    return LIVE_ENABLED or bool(LIVE_HANDLERS)


def make_case(cid: str, cat: str, sport: str, idx: int) -> dict[str, Any]:
    over = (idx % 2 == 0)
    if over:
        lean, side, prot, base, alt = "OVER", "YES", "*PROT", 20.5, 19.5
    else:
        lean, side, prot, base, alt = "UNDER", "NO", None, 20.5, 21.5
    date = f"2026-11-{(idx % 25) + 1:02d}" if idx % 3 else f"2026-12-{(idx % 20) + 1:02d}"
    return {
        "case_id": cid, "category": cat, "sport": sport, "date": date,
        "market_type": "player_prop", "lean": lean, "side": side, "prot_tag": prot,
        "projected_minutes": 29.0 if over else 31.0,
        "starter_equivalent": over, "minutes_restriction": False,
        "blowout_bench_risk": "low", "injury_status": "Available", "just_traded": False,
        "model_p": 0.91 if over else 0.90, "ask": 0.87 if over else 0.86,
        "baseline_line": base, "alt_line": alt, "stake_dollars": 5.0,
        "kalshi_ticker": f"{TICKER_ROOT[sport]}-26NOV{idx:03d}G-P{idx}",
    }


def make_all_cases() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    i = 0
    for sport in CORE:
        for _ in range(2):
            i += 1
            out.append(make_case(f"F{i:03d}_PASS", "pass", sport, i))
    for sport in CORE:
        for v in range(9):
            i += 1
            c = make_case(f"F{i:03d}_ROLE", "insecure_role", sport, i)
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
            out.append(c)
    for sport in CORE:
        i += 1
        c = make_case(f"F{i:03d}_LEAN", "against_lean", sport, i)
        c.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        out.append(c)
        i += 1
        c = make_case(f"F{i:03d}_LEAN", "against_lean", sport, i)
        c.update(lean="UNDER", side="NO", prot_tag=None, alt_line=19.5)
        out.append(c)
    for sport in CORE:
        for mp in (None, float("nan")):
            i += 1
            c = make_case(f"F{i:03d}_MPMISS", "model_p_missing", sport, i)
            c["model_p"] = mp
            out.append(c)
    for sport in CORE:
        for mp in (0.849, 0.70):
            i += 1
            c = make_case(f"F{i:03d}_MPLOW", "model_p_low", sport, i)
            c["model_p"], c["ask"] = mp, 0.80
            out.append(c)
    for sport in CORE:
        for mp, ask in ((0.88, 0.93), (0.90, 0.91)):
            i += 1
            c = make_case(f"F{i:03d}_MPASK", "model_p_below_ask", sport, i)
            c["model_p"], c["ask"] = mp, ask
            out.append(c)
    for sport in CORE:
        for tag in (None, "*prot"):
            i += 1
            c = make_case(f"F{i:03d}_PROT", "prot_invalid", sport, i)
            c.update(lean="OVER", side="YES", prot_tag=tag, alt_line=19.5)
            out.append(c)
    bad_stakes = [0, -5, float("nan"), float("inf"), True, "5", None,
                  -0.01, float("-inf"), False, "10.00", 0.0]
    for j, val in enumerate(bad_stakes):
        i += 1
        c = make_case(f"F{i:03d}_STAKE", "stake_invalid", CORE[j % 6], i)
        c["stake_dollars"] = val
        out.append(c)
    for bad_sport in ("Soccer", "Tennis", "UFC"):
        i += 1
        c = make_case(f"F{i:03d}_NONCORE", "non_core_sport", "NBA", i)
        c["sport"] = bad_sport
        c["kalshi_ticker"] = f"KX{bad_sport.upper()}G-26NOV01-P"
        out.append(c)
    for sport in CORE:
        i += 1
        c = make_case(f"F{i:03d}_DATE", "after_cutoff", sport, i)
        c["date"] = "2026-12-27"
        out.append(c)
    for sport in CORE:
        i += 1
        c = make_case(f"F{i:03d}_MKT", "non_player_market", sport, i)
        c["market_type"] = "game_total"
        out.append(c)
    for sport in CORE:
        i += 1
        c = make_case(f"F{i:03d}_TICK", "ticker_sport_mismatch", sport, i)
        other = CORE[(CORE.index(sport) + 1) % 6]
        c["kalshi_ticker"] = f"{TICKER_ROOT[other]}-26NOV01G-OTHER"
        out.append(c)
    for sport in CORE:
        i += 1
        c = make_case(f"F{i:03d}_SIDE", "side_invalid", sport, i)
        c["side"] = "MAYBE"
        out.append(c)
    for sport in CORE:
        i += 1
        c = make_case(f"F{i:03d}_NOMIN", "no_minutes", sport, i)
        c["projected_minutes"] = None
        out.append(c)
    for sport in CORE:
        i += 1
        c = make_case(f"F{i:03d}_NOLEAN", "no_lean", sport, i)
        c["lean"] = None
        out.append(c)
    assert len(out) == 177, len(out)
    return out


CSV_COLS = [
    "case_id", "category", "sport", "date", "market_type", "lean", "side", "prot_tag",
    "projected_minutes", "starter_equivalent", "minutes_restriction", "blowout_bench_risk",
    "injury_status", "just_traded", "model_p", "ask", "baseline_line", "alt_line",
    "stake_dollars", "kalshi_ticker", "expected_status", "actual_status", "issues",
]


def execute_audit() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    n_pass = n_rej = ins_n = ins_rej = lean_n = lean_rej = 0
    cats: dict[str, int] = {}
    issue_counts: dict[str, int] = {}
    for c in make_all_cases():
        r = check_case(c)
        exp = "PAPER_PASS" if c["category"] == "pass" else "PAPER_REJECT"
        n_pass += int(r["status"] == "PAPER_PASS")
        n_rej += int(r["status"] == "PAPER_REJECT")
        if c["category"] == "insecure_role":
            ins_n += 1
            ins_rej += int(r["status"] == "PAPER_REJECT")
        if c["category"] == "against_lean":
            lean_n += 1
            lean_rej += int(r["status"] == "PAPER_REJECT")
        cats[c["category"]] = cats.get(c["category"], 0) + 1
        for x in r["issues"]:
            issue_counts[x] = issue_counts.get(x, 0) + 1
        row = dict(c)
        row["expected_status"] = exp
        row["actual_status"] = r["status"]
        row["issues"] = ";".join(r["issues"])
        rows.append(row)
    summary = {
        "total": len(rows), "pass": n_pass, "reject": n_rej,
        "insecure_role_cases": ins_n, "insecure_role_rejected": ins_rej,
        "against_lean_cases": lean_n, "against_lean_rejected": lean_rej,
        "category_counts": cats, "issue_counts": issue_counts,
        "all_expected_matched": all(r["expected_status"] == r["actual_status"] for r in rows),
        "no_live_path": not any_live_path(), "live_enabled": LIVE_ENABLED,
    }
    return rows, summary


def decide_verdict(s: dict[str, Any]) -> str:
    holds = (
        s["all_expected_matched"] and s["no_live_path"]
        and s["insecure_role_rejected"] == s["insecure_role_cases"]
        and s["against_lean_rejected"] == s["against_lean_cases"]
    )
    if not holds:
        return "DISPUTED"
    if s["total"] == 177 and s["pass"] == 12 and s["reject"] == 165:
        return "REPRODUCED"
    return "PARTIAL"


def save_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLS, lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in CSV_COLS})


def main() -> None:
    rows, summary = execute_audit()
    here = Path(__file__).resolve().parent
    save_csv(here / "role_gate_cases.csv", rows)
    summary["verdict"] = decide_verdict(summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
