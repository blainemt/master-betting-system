#!/usr/bin/env python3
"""Lane 87 synthetic paper-only placement-path guard (stdlib only).

No exchange, order API, network, database, or live placement path exists here.
Every case is synthetic; status is only PAPER_PASS or PAPER_REJECT.
"""
from __future__ import annotations

import csv
import math
import sys
from datetime import date
from pathlib import Path

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
REJECTED_SPORTS = ("SOCCER", "TENNIS", "UFC")
MAX_SYNTHETIC_DATE = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 28)
MIN_MODEL_PROB = 0.85
DABBLE_LEGS = 16
PROT_TAG = "*PROT"
STATUSES = ("PAPER_PASS", "PAPER_REJECT")
LIVE_PLACEMENT_ENABLED = False
CSV_PATH = Path(__file__).resolve().parent / "placement_cases.csv"
CSV_FIELDS = (
    "case_id", "group", "expected_status", "status", "reasons",
    "sport", "date", "platform", "stake_dollars", "protected_picks",
    "leg_count", "lean", "side", "line", "main_line", "model_prob",
    "ask", "ticker", "notes",
)


def _valid_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _parse_date(value):
    if type(value) is date:
        return value
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return None
        if parsed.isoformat() != value:
            return None
        return parsed
    return None


def _is_player_prop(leg: dict) -> bool:
    if leg.get("is_player_prop") is True:
        return True
    if leg.get("leg_type") in ("player_yes", "player_no"):
        return True
    return bool(leg.get("player"))


def evaluate_case(case: dict) -> dict:
    """Paper-only guard. Returns status PAPER_PASS/PAPER_REJECT + sorted reasons."""
    reasons: list[str] = []
    sport = case.get("sport")
    if not isinstance(sport, str) or sport.strip().upper() not in CORE_SPORTS:
        reasons.append("sport_not_core6")
    day = _parse_date(case.get("date"))
    if day is None:
        reasons.append("date_invalid")
    elif day > MAX_SYNTHETIC_DATE:
        reasons.append("date_after_2026-12-26")
        if day >= HOLDOUT_START:
            reasons.append("holdout_window_blocked")
    stake = case.get("stake_dollars")
    if not _valid_number(stake) or stake <= 0:
        reasons.append("stake_invalid")
    platform = case.get("platform")
    if platform not in ("kalshi", "dabble"):
        reasons.append("platform_invalid")
    if platform == "kalshi" and case.get("protected_picks") is not True:
        reasons.append("protected_picks_disabled")
    legs = case.get("legs")
    if not isinstance(legs, list) or not legs:
        reasons.append("legs_invalid")
        legs = []
    if platform == "dabble" and len(legs) != DABBLE_LEGS:
        reasons.append("dabble_legs_not_16")
    for leg in legs:
        if not isinstance(leg, dict):
            reasons.append("leg_invalid")
            continue
        side = leg.get("side")
        lean = leg.get("lean")
        side_norm = side.strip().upper() if isinstance(side, str) else None
        lean_norm = lean.strip().upper() if isinstance(lean, str) else None
        ticker = leg.get("ticker")
        if side_norm == "YES" and _is_player_prop(leg):
            if not isinstance(ticker, str) or not ticker.endswith(PROT_TAG):
                reasons.append("yes_prop_missing_prot")
        p = leg.get("model_prob")
        ask = leg.get("ask")
        ask_valid = _valid_number(ask) and 0 < ask < 1
        p_valid = _valid_number(p) and 0 <= p <= 1
        if not ask_valid:
            reasons.append("ask_invalid")
        if not p_valid:
            reasons.append("model_prob_invalid")
        else:
            if p < MIN_MODEL_PROB:
                reasons.append("model_prob_below_0.85")
            if ask_valid and p + 1e-12 < ask:
                reasons.append("model_prob_below_ask")
        line = leg.get("line")
        main_line = leg.get("main_line")
        if lean_norm not in ("OVER", "UNDER"):
            reasons.append("lean_invalid")
        if side_norm not in ("YES", "NO"):
            reasons.append("side_invalid")
        if not _valid_number(line) or not _valid_number(main_line):
            reasons.append("line_invalid")
        elif lean_norm == "OVER":
            if side_norm != "YES":
                reasons.append("direction_side_mismatch")
            if not line < main_line:
                reasons.append("over_line_not_lower_alt")
        elif lean_norm == "UNDER":
            if side_norm != "NO":
                reasons.append("direction_side_mismatch")
            if not line > main_line:
                reasons.append("under_line_not_higher_alt")
    reasons = sorted(set(reasons))
    status = "PAPER_PASS" if not reasons else "PAPER_REJECT"
    if status not in STATUSES:
        raise AssertionError("invalid status")
    return {
        "case_id": case.get("case_id", ""),
        "status": status,
        "reasons": reasons,
        "live_placement": False,
    }


def live_placement_path_exists() -> bool:
    """Always False: this module is a paper-only guard by construction."""
    return False


def make_leg(i=0, *, sport="NBA", side="YES", lean="OVER", line=2.5,
             main_line=3.0, model_prob=0.95, ask=0.90, is_player_prop=True,
             ticker=None, **extra):
    leg = {
        "side": side, "lean": lean, "line": line, "main_line": main_line,
        "model_prob": model_prob, "ask": ask, "is_player_prop": is_player_prop,
    }
    if ticker is None:
        base = f"KX{sport}-SYN-{i:02d}"
        if is_player_prop and side == "YES":
            base += PROT_TAG
        ticker = base
    leg["ticker"] = ticker
    leg.update(extra)
    return leg


def make_case(case_id, group, *, sport="NBA", date_value="2026-12-26",
              platform="kalshi", stake_dollars=5.0, protected_picks=True,
              leg_count=3, legs=None, notes="", **leg_kw):
    if legs is None:
        legs = [make_leg(i, sport=sport, **leg_kw) for i in range(leg_count)]
    return {
        "case_id": case_id, "group": group, "sport": sport,
        "date": date_value, "platform": platform,
        "stake_dollars": stake_dollars, "protected_picks": protected_picks,
        "legs": legs, "notes": notes,
    }


def build_cases():
    """Synthetic cases: 12 pass (6 sports x 2 platforms) + 32 guard rejects."""
    cases = []
    for sport in CORE_SPORTS:
        cases.append(make_case(
            f"pass_kalshi_{sport.lower()}", "pass", sport=sport,
            platform="kalshi", stake_dollars=5.0, leg_count=3,
            notes="valid Kalshi synthetic combo",
        ))
        cases.append(make_case(
            f"pass_dabble_{sport.lower()}", "pass", sport=sport,
            platform="dabble", stake_dollars=10.0, protected_picks=True,
            leg_count=DABBLE_LEGS, notes="valid 16-leg Dabble synthetic slip",
        ))
    # Sport guard rejects.
    for sport in REJECTED_SPORTS:
        cases.append(make_case(
            f"reject_sport_{sport.lower()}", "sport", sport=sport,
            notes=f"non-core sport {sport}",
        ))
    # Date guard rejects (max cutoff and holdout start).
    cases.append(make_case("reject_date_dec27", "date", sport="NBA",
                           date_value="2026-12-27", notes="after 2026-12-26 cutoff"))
    cases.append(make_case("reject_date_dec28_holdout", "date", sport="NFL",
                           date_value="2026-12-28", notes="inside Dec 28-Feb 25 holdout"))
    # Stake guard rejects.
    invalid_stakes = [0, -5, True, "10", float("nan"), float("inf")]
    for idx, bad in enumerate(invalid_stakes):
        cases.append(make_case(
            f"reject_stake_{idx}", "stake", sport=CORE_SPORTS[idx % 6],
            stake_dollars=bad, notes=f"invalid stake {bad!r}",
        ))
    # Kalshi Protected Picks guard rejects.
    cases.append(make_case("reject_protected_false", "protected_picks",
                           sport="NBA", platform="kalshi", protected_picks=False,
                           notes="Protected Picks disabled"))
    cases.append(make_case("reject_protected_missing", "protected_picks",
                           sport="NFL", platform="kalshi", protected_picks=None,
                           notes="Protected Picks missing"))
    # *PROT exact suffix guard rejects.
    missing = [make_leg(0, sport="NBA", ticker="KXNBA-SYN-00"),
               make_leg(1, sport="NBA", ticker="KXNBA-SYN-01" + PROT_TAG)]
    cases.append(make_case("reject_prot_missing", "prot_tag", sport="NBA",
                           legs=missing, notes="YES player props missing *PROT"))
    wrong = [make_leg(0, sport="NHL", ticker="KXNHL-SYN-00*prot")]
    cases.append(make_case("reject_prot_wrong_case", "prot_tag", sport="NHL",
                           legs=wrong, notes="*PROT must be exact uppercase"))
    mixed = [make_leg(0, sport="MLB", ticker="KXMLB-SYN-00" + PROT_TAG),
             make_leg(1, sport="MLB", ticker="KXMLB-SYN-01")]
    cases.append(make_case("reject_prot_mixed_ticket", "prot_tag", sport="MLB",
                           legs=mixed, notes="every YES player prop must carry *PROT"))
    # Dabble exact 16 legs guard rejects.
    cases.append(make_case("reject_dabble_15", "dabble_legs", sport="NCAAB",
                           platform="dabble", leg_count=15,
                           notes="Dabble 15 legs"))
    cases.append(make_case("reject_dabble_17", "dabble_legs", sport="NCAAF",
                           platform="dabble", leg_count=17,
                           notes="Dabble 17 legs"))
    # Model probability guard rejects.
    def one_leg_case(case_id, group, sport, mutate, note):
        leg = make_leg(0, sport=sport)
        mutate(leg)
        return make_case(case_id, group, sport=sport, legs=[leg], notes=note)

    cases.append(one_leg_case("reject_prob_missing", "model_prob", "NBA",
                              lambda l: l.pop("model_prob"), "model_prob missing"))
    cases.append(one_leg_case("reject_prob_nan", "model_prob", "NFL",
                              lambda l: l.update(model_prob=float("nan")), "model_prob NaN"))
    cases.append(one_leg_case("reject_prob_inf", "model_prob", "NHL",
                              lambda l: l.update(model_prob=float("inf")), "model_prob Inf"))
    cases.append(one_leg_case("reject_prob_below_085", "model_prob", "NCAAB",
                              lambda l: l.update(model_prob=0.84, ask=0.80),
                              "model_prob below 0.85"))
    cases.append(one_leg_case("reject_prob_below_ask", "model_prob", "NCAAF",
                              lambda l: l.update(model_prob=0.88, ask=0.92),
                              "model_prob below side ask"))
    cases.append(one_leg_case("reject_prob_string", "model_prob", "MLB",
                              lambda l: l.update(model_prob="0.95"),
                              "string model_prob"))
    # Side-first direction guard rejects.
    direction_specs = [
        ("reject_dir_over_no", "NBA", {"lean": "OVER", "side": "NO", "line": 2.5, "main_line": 3.0}),
        ("reject_dir_under_yes", "NFL", {"lean": "UNDER", "side": "YES", "line": 3.5, "main_line": 3.0}),
        ("reject_dir_over_equal", "NHL", {"lean": "OVER", "side": "YES", "line": 3.0, "main_line": 3.0}),
        ("reject_dir_over_higher", "NCAAB", {"lean": "OVER", "side": "YES", "line": 3.5, "main_line": 3.0}),
        ("reject_dir_under_equal", "NCAAF", {"lean": "UNDER", "side": "NO", "line": 3.0, "main_line": 3.0}),
        ("reject_dir_under_lower", "MLB", {"lean": "UNDER", "side": "NO", "line": 2.5, "main_line": 3.0}),
        ("reject_dir_bad_lean", "NBA", {"lean": "SIDEWAYS", "side": "YES", "line": 2.5, "main_line": 3.0}),
        ("reject_dir_bad_side", "NFL", {"lean": "OVER", "side": "MAYBE", "line": 2.5, "main_line": 3.0}),
    ]
    for case_id, sport, kw in direction_specs:
        ticker = None
        if kw.get("lean") == "UNDER" or kw.get("side") == "NO":
            ticker = f"KX{sport}-SYN-DIR"
            if kw.get("side") == "YES":
                ticker += PROT_TAG
        cases.append(make_case(
            case_id, "direction", sport=sport, leg_count=1,
            notes=f"side-first direction case {kw}", ticker=ticker, **kw,
        ))
    return cases


def write_cases_csv(path=CSV_PATH):
    cases = build_cases()
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for case in cases:
            result = evaluate_case(case)
            first = case["legs"][0] if case.get("legs") else {}
            writer.writerow({
                "case_id": case["case_id"],
                "group": case["group"],
                "expected_status": "PAPER_PASS" if case["group"] == "pass" else "PAPER_REJECT",
                "status": result["status"],
                "reasons": "|".join(result["reasons"]),
                "sport": case["sport"],
                "date": case["date"],
                "platform": case["platform"],
                "stake_dollars": case["stake_dollars"],
                "protected_picks": case["protected_picks"],
                "leg_count": len(case["legs"]),
                "lean": first.get("lean", ""),
                "side": first.get("side", ""),
                "line": first.get("line", ""),
                "main_line": first.get("main_line", ""),
                "model_prob": first.get("model_prob", ""),
                "ask": first.get("ask", ""),
                "ticker": first.get("ticker", ""),
                "notes": case.get("notes", ""),
            })
    return len(cases)


if __name__ == "__main__":
    if "--write-cases" in sys.argv:
        n = write_cases_csv()
        print(f"wrote {CSV_PATH} rows={n}")
    else:
        for c in build_cases():
            r = evaluate_case(c)
            print(c["case_id"], r["status"], "|".join(r["reasons"]))
