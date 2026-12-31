#!/usr/bin/env python3
"""Lane 88 — independent synthetic audit of the Lane 85 side-first role gate.

Paper/research only. No real market data, no network, no database, no bets,
orders, RFQs, or live placement path. Standard library only. Independent
rebuild: no import or dependency on Lane 85, Lane 83, or Lane 81 files.
All metrics are synthetic.

Rechecked rules:
  core 6 only (NBA, NFL, NHL, NCAAB, NCAAF, MLB), ticker prefix matches sport;
  synthetic dates <= 2026-12-26; never Dec 28 2026-Feb 25 2027 holdout;
  player props only;
  projected_minutes >= 25 OR starter_equivalent with no minutes restriction;
  low blowout-bench risk; reject Out/Doubtful/Questionable/GTD/DTD/just-traded;
  lean OVER -> YES on lower alt; lean UNDER -> NO on higher alt;
  model_p present, finite, >= 0.85 and >= ask;
  exact '*PROT' required on YES player props; NO exempt;
  stake positive finite numeric dollars; only PAPER_PASS/PAPER_REJECT.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

CORE6 = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
MAX_DATE = "2026-12-26"
HOLDOUT_START = "2026-12-28"
TICKER_STEM = {
    "NBA": "KXNBAPTS",
    "NFL": "KXNFLPASSYDS",
    "NHL": "KXNHLPTS",
    "NCAAB": "KXNCAAMBSPREAD",
    "NCAAF": "KXNCAAFGAME",
    "MLB": "KXMLBGAME",
}
SPORT_TOKEN = {"NBA": "NBA", "NFL": "NFL", "NHL": "NHL", "NCAAB": "NCAAM", "NCAAF": "NCAAF", "MLB": "MLB"}
INJURY_VETO = {
    "out", "doubtful", "questionable", "gtd", "dtd",
    "game-time decision", "game time decision", "day-to-day", "day to day",
}
LIVE_ROUTE = False
LIVE_CALLABLES: tuple[str, ...] = ()


def valid_number(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def matches_ticker(sport: str, ticker: Any) -> bool:
    if not isinstance(ticker, str) or "-" not in ticker:
        return False
    tok = SPORT_TOKEN.get(sport)
    if tok is None:
        return False
    return tok in ticker.split("-", 1)[0].upper()


def role_failures(c: dict[str, Any]) -> list[str]:
    fails: list[str] = []
    mins = c.get("projected_minutes")
    if mins is None or not valid_number(mins):
        fails.append("F_NO_MINUTES")
    else:
        minute_ok = mins >= 25.0
        starter_ok = c.get("starter_equivalent") is True and c.get("minutes_restriction") is False
        if not (minute_ok or starter_ok):
            fails.append("F_INSECURE_ROLE")
    blow = c.get("blowout_bench_risk")
    if not (blow is False or (isinstance(blow, str) and blow.strip().lower() == "low")):
        fails.append("F_BLOWOUT_RISK")
    status = c.get("injury_status")
    if isinstance(status, str) and status.strip().lower() in INJURY_VETO:
        fails.append("F_INJURY_STATUS")
    if c.get("just_traded") is True:
        fails.append("F_JUST_TRADED")
    return fails


def side_first_failures(c: dict[str, Any]) -> list[str]:
    fails: list[str] = []
    side, lean = c.get("side"), c.get("lean")
    base, alt = c.get("baseline_line"), c.get("alt_line")
    if side not in ("YES", "NO"):
        fails.append("F_INVALID_SIDE")
    if lean not in ("OVER", "UNDER"):
        fails.append("F_INVALID_LEAN")
    if not valid_number(base) or not valid_number(alt):
        fails.append("F_INVALID_LINE")
    if fails:
        return fails
    good = (side == "YES" and alt < base) if lean == "OVER" else (side == "NO" and alt > base)
    if not good:
        fails.append("F_AGAINST_LEAN")
    return fails


def evaluate_case(c: dict[str, Any]) -> dict[str, Any]:
    fails: list[str] = []
    sport = c.get("sport")
    if sport not in CORE6:
        fails.append("F_NON_CORE_SPORT")
    elif not matches_ticker(sport, c.get("kalshi_ticker")):
        fails.append("F_TICKER_SPORT_MISMATCH")
    date = c.get("date")
    if not isinstance(date, str) or len(date) != 10:
        fails.append("F_INVALID_DATE")
    elif date > MAX_DATE:
        fails.append("F_DATE_AFTER_2026_12_26")
    if c.get("market_type") != "player_prop":
        fails.append("F_NON_PLAYER_MARKET")
    side = c.get("side")
    if side == "YES" and c.get("prot_tag") != "*PROT":
        fails.append("F_PROT_INVALID")
    stake = c.get("stake_dollars")
    if not valid_number(stake) or stake <= 0:
        fails.append("F_INVALID_STAKE")
    fails.extend(role_failures(c))
    fails.extend(side_first_failures(c))
    mp, ask = c.get("model_p"), c.get("ask")
    if mp is None or not valid_number(mp):
        fails.append("F_MODEL_P_MISSING")
    else:
        if mp < 0.85:
            fails.append("F_MODEL_P_LOW")
        if not valid_number(ask) or ask <= 0 or ask > 1:
            fails.append("F_INVALID_ASK")
        elif mp < ask:
            fails.append("F_MODEL_P_BELOW_ASK")
    if side not in ("YES", "NO") and "F_INVALID_SIDE" not in fails:
        fails.append("F_INVALID_SIDE")
    uniq: list[str] = []
    for f in fails:
        if f not in uniq:
            uniq.append(f)
    return {"case_id": c["case_id"], "status": "PAPER_PASS" if not uniq else "PAPER_REJECT", "reasons": uniq}


def no_live_route() -> bool:
    """Auditor exposes no order/bet/RFQ route; returns True."""
    return (not LIVE_ROUTE) and len(LIVE_CALLABLES) == 0


def make_case(cid: str, category: str, sport: str, idx: int) -> dict[str, Any]:
    over = (idx % 2 == 0)
    if over:
        lean, side, prot, base, alt = "OVER", "YES", "*PROT", 20.5, 19.5
    else:
        lean, side, prot, base, alt = "UNDER", "NO", None, 20.5, 21.5
    date = f"2026-11-{(idx % 25) + 1:02d}" if idx % 3 else f"2026-12-{(idx % 20) + 1:02d}"
    return {
        "case_id": cid, "category": category, "sport": sport, "date": date,
        "market_type": "player_prop", "lean": lean, "side": side, "prot_tag": prot,
        "projected_minutes": 29.0 if over else 31.0,
        "starter_equivalent": over, "minutes_restriction": False,
        "blowout_bench_risk": "low", "injury_status": "Available", "just_traded": False,
        "model_p": 0.91 if over else 0.90, "ask": 0.87 if over else 0.86,
        "baseline_line": base, "alt_line": alt, "stake_dollars": 5.0,
        "kalshi_ticker": f"{TICKER_STEM[sport]}-26NOV{idx:03d}G-P{idx}",
    }


def all_cases() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    i = 0
    # 12 pass
    for sport in CORE6:
        for _ in range(2):
            i += 1
            out.append(make_case(f"D{i:03d}_PASS", "pass", sport, i))
    # 54 insecure role
    for sport in CORE6:
        for v in range(9):
            i += 1
            c = make_case(f"D{i:03d}_ROLE", "insecure_role", sport, i)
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
    # 12 against lean
    for sport in CORE6:
        i += 1
        c = make_case(f"D{i:03d}_LEAN", "against_lean", sport, i)
        c.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        out.append(c)
        i += 1
        c = make_case(f"D{i:03d}_LEAN", "against_lean", sport, i)
        c.update(lean="UNDER", side="NO", prot_tag=None, alt_line=19.5)
        out.append(c)
    # 99 other rejects
    for sport in CORE6:
        for mp in (None, float("nan")):
            i += 1
            c = make_case(f"D{i:03d}_MPMISS", "model_p_missing", sport, i)
            c["model_p"] = mp
            out.append(c)
    for sport in CORE6:
        for mp in (0.849, 0.70):
            i += 1
            c = make_case(f"D{i:03d}_MPLOW", "model_p_low", sport, i)
            c["model_p"], c["ask"] = mp, 0.80
            out.append(c)
    for sport in CORE6:
        for mp, ask in ((0.88, 0.93), (0.90, 0.91)):
            i += 1
            c = make_case(f"D{i:03d}_MPASK", "model_p_below_ask", sport, i)
            c["model_p"], c["ask"] = mp, ask
            out.append(c)
    for sport in CORE6:
        for tag in (None, "*prot"):
            i += 1
            c = make_case(f"D{i:03d}_PROT", "prot_invalid", sport, i)
            c.update(lean="OVER", side="YES", prot_tag=tag, alt_line=19.5)
            out.append(c)
    bad_stakes = [0, -5, float("nan"), float("inf"), True, "5", None,
                  -0.01, float("-inf"), False, "10.00", 0.0]
    for j, val in enumerate(bad_stakes):
        i += 1
        c = make_case(f"D{i:03d}_STAKE", "stake_invalid", CORE6[j % 6], i)
        c["stake_dollars"] = val
        out.append(c)
    for bad_sport in ("Soccer", "Tennis", "UFC"):
        i += 1
        c = make_case(f"D{i:03d}_NONCORE", "non_core_sport", "NBA", i)
        c["sport"] = bad_sport
        c["kalshi_ticker"] = f"KX{bad_sport.upper()}G-26NOV01-P"
        out.append(c)
    for sport in CORE6:
        i += 1
        c = make_case(f"D{i:03d}_DATE", "after_cutoff", sport, i)
        c["date"] = "2026-12-27"
        out.append(c)
    for sport in CORE6:
        i += 1
        c = make_case(f"D{i:03d}_MKT", "non_player_market", sport, i)
        c["market_type"] = "game_total"
        out.append(c)
    for sport in CORE6:
        i += 1
        c = make_case(f"D{i:03d}_TICK", "ticker_sport_mismatch", sport, i)
        other = CORE6[(CORE6.index(sport) + 1) % 6]
        c["kalshi_ticker"] = f"{TICKER_STEM[other]}-26NOV01G-OTHER"
        out.append(c)
    for sport in CORE6:
        i += 1
        c = make_case(f"D{i:03d}_SIDE", "side_invalid", sport, i)
        c["side"] = "MAYBE"
        out.append(c)
    for sport in CORE6:
        i += 1
        c = make_case(f"D{i:03d}_NOMIN", "no_minutes", sport, i)
        c["projected_minutes"] = None
        out.append(c)
    for sport in CORE6:
        i += 1
        c = make_case(f"D{i:03d}_NOLEAN", "no_lean", sport, i)
        c["lean"] = None
        out.append(c)
    assert len(out) == 177, len(out)
    return out


CSV_COLS = [
    "case_id", "category", "sport", "date", "market_type", "lean", "side", "prot_tag",
    "projected_minutes", "starter_equivalent", "minutes_restriction", "blowout_bench_risk",
    "injury_status", "just_traded", "model_p", "ask", "baseline_line", "alt_line",
    "stake_dollars", "kalshi_ticker", "expected_status", "actual_status", "reasons",
]


def run_audit() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    n_pass = n_rej = ins_n = ins_rej = lean_n = lean_rej = 0
    cats: dict[str, int] = {}
    reasons: dict[str, int] = {}
    for c in all_cases():
        res = evaluate_case(c)
        exp = "PAPER_PASS" if c["category"] == "pass" else "PAPER_REJECT"
        n_pass += int(res["status"] == "PAPER_PASS")
        n_rej += int(res["status"] == "PAPER_REJECT")
        if c["category"] == "insecure_role":
            ins_n += 1
            ins_rej += int(res["status"] == "PAPER_REJECT")
        if c["category"] == "against_lean":
            lean_n += 1
            lean_rej += int(res["status"] == "PAPER_REJECT")
        cats[c["category"]] = cats.get(c["category"], 0) + 1
        for r in res["reasons"]:
            reasons[r] = reasons.get(r, 0) + 1
        row = dict(c)
        row["expected_status"] = exp
        row["actual_status"] = res["status"]
        row["reasons"] = ";".join(res["reasons"])
        rows.append(row)
    summary = {
        "total": len(rows), "pass": n_pass, "reject": n_rej,
        "insecure_role_cases": ins_n, "insecure_role_rejected": ins_rej,
        "against_lean_cases": lean_n, "against_lean_rejected": lean_rej,
        "category_counts": cats, "reason_counts": reasons,
        "all_expected_matched": all(r["expected_status"] == r["actual_status"] for r in rows),
        "no_live_path": no_live_route(), "live_route_enabled": LIVE_ROUTE,
    }
    return rows, summary


def compute_verdict(s: dict[str, Any]) -> str:
    rules_hold = (
        s["all_expected_matched"] and s["no_live_path"]
        and s["insecure_role_rejected"] == s["insecure_role_cases"]
        and s["against_lean_rejected"] == s["against_lean_cases"]
    )
    if not rules_hold:
        return "DISPUTED"
    if s["total"] == 177 and s["pass"] == 12 and s["reject"] == 165:
        return "REPRODUCED"
    return "PARTIAL"


def write_cases(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLS, lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in CSV_COLS})


def main() -> None:
    rows, summary = run_audit()
    here = Path(__file__).resolve().parent
    write_cases(here / "role_gate_cases.csv", rows)
    summary["verdict"] = compute_verdict(summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
