#!/usr/bin/env python3
"""Lane 85 — independent synthetic audit of the Lane 83 side-first role gate.

Paper/research only. No real market data, no network, no DB, no bets/orders/RFQs,
no live placement path. Standard library only. Rebuilt independently with no
import or dependency on Lane 83 or Lane 81 files. All metrics are synthetic.

Rules audited:
  core 6 only (NBA, NFL, NHL, NCAAB, NCAAF, MLB), ticker prefix matches sport;
  synthetic dates <= 2026-12-26 (never Dec 28 2026-Feb 25 2027 holdout);
  player props only;
  projected_minutes >= 25 OR starter_equivalent with no restriction;
  low blowout-bench risk; reject Out/Doubtful/Questionable/GTD/DTD/just-traded;
  lean OVER -> YES on lower alt; lean UNDER -> NO on higher alt;
  model_p present, finite, >= 0.85 and >= ask;
  exact '*PROT' required on YES player props (not on NO);
  stake positive finite numeric dollars (no bool/str/NaN/Inf);
  status only PAPER_PASS / PAPER_REJECT; no live path.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any

SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
CUTOFF = "2026-12-26"
HOLDOUT_START = "2026-12-28"
PREFIX = {
    "NBA": "KXNBAPTS",
    "NFL": "KXNFLPASSYDS",
    "NHL": "KXNHLPTS",
    "NCAAB": "KXNCAAMBSPREAD",
    "NCAAF": "KXNCAAFGAME",
    "MLB": "KXMLBGAME",
}
TOKEN = {"NBA": "NBA", "NFL": "NFL", "NHL": "NHL", "NCAAB": "NCAAM", "NCAAF": "NCAAF", "MLB": "MLB"}
BAD_INJURY = {"out", "doubtful", "questionable", "gtd", "dtd",
              "game-time decision", "game time decision", "day-to-day", "day to day"}
LIVE_TRADING_ENABLED = False
LIVE_PATH_NAMES: tuple[str, ...] = ()


def num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def ticker_ok(sport: str, ticker: Any) -> bool:
    if not isinstance(ticker, str) or not ticker:
        return False
    tok = TOKEN.get(sport)
    if tok is None:
        return False
    return tok in ticker.split("-", 1)[0].upper()


def check_role(c: dict[str, Any]) -> list[str]:
    out: list[str] = []
    m = c.get("projected_minutes")
    if m is None or not num(m):
        out.append("R_NO_MINUTES")
    else:
        ok_minutes = m >= 25.0
        ok_starter = (c.get("starter_equivalent") is True) and (c.get("minutes_restriction") is False)
        if not (ok_minutes or ok_starter):
            out.append("R_INSECURE_ROLE")
    br = c.get("blowout_bench_risk")
    if not ((br is False) or (isinstance(br, str) and br.strip().lower() == "low")):
        out.append("R_BLOWOUT_RISK")
    st = c.get("injury_status")
    if isinstance(st, str) and st.strip().lower() in BAD_INJURY:
        out.append("R_INJURY_STATUS")
    if c.get("just_traded") is True:
        out.append("R_JUST_TRADED")
    return out


def check_direction(c: dict[str, Any]) -> list[str]:
    out: list[str] = []
    side, lean = c.get("side"), c.get("lean")
    base, alt = c.get("baseline_line"), c.get("alt_line")
    if side not in ("YES", "NO"):
        out.append("R_INVALID_SIDE")
    if lean not in ("OVER", "UNDER"):
        out.append("R_INVALID_LEAN")
    if not num(base) or not num(alt):
        out.append("R_INVALID_LINE")
    if out:
        return out
    good = (side == "YES" and alt < base) if lean == "OVER" else (side == "NO" and alt > base)
    if not good:
        out.append("R_AGAINST_LEAN")
    return out


def evaluate(c: dict[str, Any]) -> dict[str, Any]:
    reasons: list[str] = []
    sport = c.get("sport")
    if sport not in SPORTS:
        reasons.append("R_NON_CORE_SPORT")
    elif not ticker_ok(sport, c.get("kalshi_ticker")):
        reasons.append("R_TICKER_SPORT_MISMATCH")
    d = c.get("date")
    if not isinstance(d, str) or len(d) != 10:
        reasons.append("R_INVALID_DATE")
    elif d > CUTOFF:
        reasons.append("R_DATE_AFTER_2026_12_26")
    if c.get("market_type") != "player_prop":
        reasons.append("R_NON_PLAYER_MARKET")
    side = c.get("side")
    if side == "YES" and c.get("prot_tag") != "*PROT":
        reasons.append("R_PROT_INVALID")
    stake = c.get("stake_dollars")
    if not num(stake) or stake <= 0:
        reasons.append("R_INVALID_STAKE")
    reasons.extend(check_role(c))
    reasons.extend(check_direction(c))
    mp = c.get("model_p")
    ask = c.get("ask")
    if mp is None or not num(mp):
        reasons.append("R_MODEL_P_MISSING")
    else:
        if mp < 0.85:
            reasons.append("R_MODEL_P_LOW")
        if not num(ask) or ask <= 0 or ask > 1:
            reasons.append("R_INVALID_ASK")
        elif mp < ask:
            reasons.append("R_MODEL_P_BELOW_ASK")
    if side not in ("YES", "NO") and "R_INVALID_SIDE" not in reasons:
        reasons.append("R_INVALID_SIDE")
    dedup: list[str] = []
    for r in reasons:
        if r not in dedup:
            dedup.append(r)
    return {"case_id": c["case_id"], "status": "PAPER_PASS" if not dedup else "PAPER_REJECT", "reasons": dedup}


def no_live_path() -> bool:
    """The independent auditor exposes no placement/order/RFQ path."""
    return not LIVE_TRADING_ENABLED and LIVE_PATH_NAMES == ()


def seed_case(cid: str, cat: str, sport: str, n: int) -> dict[str, Any]:
    is_over = (n % 2 == 0)
    if is_over:
        lean, side, prot, base, alt = "OVER", "YES", "*PROT", 20.5, 19.5
    else:
        lean, side, prot, base, alt = "UNDER", "NO", None, 20.5, 21.5
    date = f"2026-11-{(n % 25) + 1:02d}" if n % 3 else f"2026-12-{(n % 20) + 1:02d}"
    return {
        "case_id": cid, "category": cat, "sport": sport, "date": date,
        "market_type": "player_prop", "lean": lean, "side": side, "prot_tag": prot,
        "projected_minutes": 29.0 if is_over else 31.0,
        "starter_equivalent": is_over, "minutes_restriction": False,
        "blowout_bench_risk": "low", "injury_status": "Available", "just_traded": False,
        "model_p": 0.91 if is_over else 0.90, "ask": 0.87 if is_over else 0.86,
        "baseline_line": base, "alt_line": alt, "stake_dollars": 5.0,
        "kalshi_ticker": f"{PREFIX[sport]}-26NOV{n:03d}G-P{n}",
    }


def build_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    n = 0
    for sport in SPORTS:
        for _ in range(2):
            n += 1
            cases.append(seed_case(f"C{n:03d}_PASS", "pass", sport, n))
    for sport in SPORTS:
        for v in range(9):
            n += 1
            c = seed_case(f"C{n:03d}_ROLE", "insecure_role", sport, n)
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
    for sport in SPORTS:
        n += 1
        c = seed_case(f"C{n:03d}_LEAN", "against_lean", sport, n)
        c.update(lean="OVER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(c)
        n += 1
        c = seed_case(f"C{n:03d}_LEAN", "against_lean", sport, n)
        c.update(lean="UNDER", side="NO", prot_tag=None, alt_line=19.5)
        cases.append(c)
    for sport in SPORTS:
        for mp in (None, float("nan")):
            n += 1
            c = seed_case(f"C{n:03d}_MPMISS", "model_p_missing", sport, n)
            c["model_p"] = mp
            cases.append(c)
    for sport in SPORTS:
        for mp in (0.849, 0.70):
            n += 1
            c = seed_case(f"C{n:03d}_MPLOW", "model_p_low", sport, n)
            c["model_p"], c["ask"] = mp, 0.80
            cases.append(c)
    for sport in SPORTS:
        for mp, ask in ((0.88, 0.93), (0.90, 0.91)):
            n += 1
            c = seed_case(f"C{n:03d}_MPASK", "model_p_below_ask", sport, n)
            c["model_p"], c["ask"] = mp, ask
            cases.append(c)
    for sport in SPORTS:
        for tag in (None, "*prot"):
            n += 1
            c = seed_case(f"C{n:03d}_PROT", "prot_invalid", sport, n)
            c.update(lean="OVER", side="YES", prot_tag=tag, alt_line=19.5)
            cases.append(c)
    bad_stakes = [0, -5, float("nan"), float("inf"), True, "5", None,
                  -0.01, float("-inf"), False, "10.00", 0.0]
    for j, val in enumerate(bad_stakes):
        n += 1
        c = seed_case(f"C{n:03d}_STAKE", "stake_invalid", SPORTS[j % 6], n)
        c["stake_dollars"] = val
        cases.append(c)
    for bad_sport in ("Soccer", "Tennis", "UFC"):
        n += 1
        c = seed_case(f"C{n:03d}_NONCORE", "non_core_sport", "NBA", n)
        c["sport"] = bad_sport
        c["kalshi_ticker"] = f"KX{bad_sport.upper()}G-26NOV01-P"
        cases.append(c)
    for sport in SPORTS:
        n += 1
        c = seed_case(f"C{n:03d}_DATE", "after_cutoff", sport, n)
        c["date"] = "2026-12-27"
        cases.append(c)
    for sport in SPORTS:
        n += 1
        c = seed_case(f"C{n:03d}_MKT", "non_player_market", sport, n)
        c["market_type"] = "game_total"
        cases.append(c)
    for sport in SPORTS:
        n += 1
        c = seed_case(f"C{n:03d}_TICK", "ticker_sport_mismatch", sport, n)
        other = SPORTS[(SPORTS.index(sport) + 1) % 6]
        c["kalshi_ticker"] = f"{PREFIX[other]}-26NOV01G-OTHER"
        cases.append(c)
    for sport in SPORTS:
        n += 1
        c = seed_case(f"C{n:03d}_SIDE", "side_invalid", sport, n)
        c["side"] = "MAYBE"
        cases.append(c)
    for sport in SPORTS:
        n += 1
        c = seed_case(f"C{n:03d}_NOMIN", "no_minutes", sport, n)
        c["projected_minutes"] = None
        cases.append(c)
    for sport in SPORTS:
        n += 1
        c = seed_case(f"C{n:03d}_NOLEAN", "no_lean", sport, n)
        c["lean"] = None
        cases.append(c)
    assert len(cases) == 177, len(cases)
    return cases


FIELDS = [
    "case_id", "category", "sport", "date", "market_type", "lean", "side", "prot_tag",
    "projected_minutes", "starter_equivalent", "minutes_restriction", "blowout_bench_risk",
    "injury_status", "just_traded", "model_p", "ask", "baseline_line", "alt_line",
    "stake_dollars", "kalshi_ticker", "expected_status", "actual_status", "reasons",
]


def audit() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cases = build_cases()
    rows: list[dict[str, Any]] = []
    pass_n = reject_n = ins_total = ins_rej = lean_total = lean_rej = 0
    cat_counts: dict[str, int] = {}
    reason_counts: dict[str, int] = {}
    for c in cases:
        r = evaluate(c)
        exp = "PAPER_PASS" if c["category"] == "pass" else "PAPER_REJECT"
        if r["status"] == "PAPER_PASS":
            pass_n += 1
        else:
            reject_n += 1
        if c["category"] == "insecure_role":
            ins_total += 1
            ins_rej += int(r["status"] == "PAPER_REJECT")
        if c["category"] == "against_lean":
            lean_total += 1
            lean_rej += int(r["status"] == "PAPER_REJECT")
        cat_counts[c["category"]] = cat_counts.get(c["category"], 0) + 1
        for x in r["reasons"]:
            reason_counts[x] = reason_counts.get(x, 0) + 1
        row = dict(c)
        row["expected_status"] = exp
        row["actual_status"] = r["status"]
        row["reasons"] = ";".join(r["reasons"])
        rows.append(row)
    summary = {
        "total_cases": len(cases), "paper_pass": pass_n, "paper_reject": reject_n,
        "insecure_role_cases": ins_total, "insecure_role_rejected": ins_rej,
        "against_lean_cases": lean_total, "against_lean_rejected": lean_rej,
        "category_counts": cat_counts, "reason_counts": reason_counts,
        "no_live_path": no_live_path(), "live_trading_enabled": LIVE_TRADING_ENABLED,
        "all_expected_matched": all(r["actual_status"] == r["expected_status"] for r in rows),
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
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in FIELDS})


def main() -> None:
    rows, summary = audit()
    out = Path(__file__).resolve().parent
    write_csv(out / "role_gate_cases.csv", rows)
    summary["verdict"] = verdict(summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
