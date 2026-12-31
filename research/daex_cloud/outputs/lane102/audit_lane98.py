#!/usr/bin/env python3
"""Lane 102 independent synthetic paper-only placement guard audit.

Uses only the Python standard library. No real market data, network, database,
exchange/order API, or live placement path exists.
"""
from __future__ import annotations

import csv
import math
import sys
from datetime import date
from pathlib import Path

CORE6 = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
REJECT_SPORTS = ("SOCCER", "TENNIS", "UFC")
DATE_LIMIT = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 28)
PROB_FLOOR = 0.85
DABBLE_LEGS = 16
PROT_TAG = "*PROT"
LIVE_TRADING_PATH = False
OUTPUT_CSV = Path(__file__).resolve().parent / "placement_cases.csv"
CSV_COLUMNS = (
    "case_id", "group", "expected_status", "actual_status", "reasons",
    "sport", "date", "platform", "stake_dollars", "protected_picks",
    "leg_count", "lean", "side", "line", "main_line", "model_prob",
    "ask", "ticker", "notes",
)


def is_finite_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def parse_synthetic_date(value):
    if type(value) is date:
        return value
    if isinstance(value, str) and len(value) == 10:
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return None
        if parsed.isoformat() == value:
            return parsed
    return None


def as_upper(value):
    return value.strip().upper() if isinstance(value, str) else ""


def is_player_prop(leg):
    if leg.get("is_player_prop") is True:
        return True
    if leg.get("leg_type") in ("player_yes", "player_no"):
        return True
    return bool(leg.get("player"))


def screen(case):
    """Evaluate one synthetic ticket and return a paper-only result."""
    reasons = []
    sport = as_upper(case.get("sport"))
    if sport not in CORE6:
        reasons.append("SPORT_NOT_CORE6")
    day = parse_synthetic_date(case.get("date"))
    if day is None:
        reasons.append("DATE_INVALID")
    elif day > DATE_LIMIT:
        reasons.append("DATE_LATE")
        if day >= HOLDOUT_START:
            reasons.append("HOLDOUT_BLOCKED")
    stake = case.get("stake_dollars")
    if not is_finite_number(stake) or stake <= 0:
        reasons.append("STAKE_INVALID")
    platform = case.get("platform")
    if platform not in ("kalshi", "dabble"):
        reasons.append("PLATFORM_INVALID")
    if platform == "kalshi" and case.get("protected_picks") is not True:
        reasons.append("KALSHI_PROTECTED_PICKS_OFF")
    legs = case.get("legs")
    if not isinstance(legs, list) or len(legs) == 0:
        reasons.append("LEGS_INVALID")
        legs = []
    if platform == "dabble" and len(legs) != DABBLE_LEGS:
        reasons.append("DABBLE_LEGS_NOT_16")
    for leg in legs:
        if not isinstance(leg, dict):
            reasons.append("LEG_INVALID")
            continue
        side = as_upper(leg.get("side"))
        lean = as_upper(leg.get("lean"))
        ticker = leg.get("ticker")
        if side == "YES" and is_player_prop(leg):
            if not isinstance(ticker, str) or not ticker.endswith(PROT_TAG):
                reasons.append("PROT_TAG_MISSING")
        prob = leg.get("model_prob")
        ask = leg.get("ask")
        prob_ok = is_finite_number(prob) and 0 <= prob <= 1
        ask_ok = is_finite_number(ask) and 0 < ask < 1
        if not prob_ok:
            reasons.append("PROB_INVALID")
        else:
            if prob < PROB_FLOOR:
                reasons.append("PROB_BELOW_0_85")
            if ask_ok and prob + 1e-12 < ask:
                reasons.append("PROB_BELOW_ASK")
        if not ask_ok:
            reasons.append("ASK_INVALID")
        line = leg.get("line")
        main_line = leg.get("main_line")
        if lean not in ("OVER", "UNDER"):
            reasons.append("LEAN_INVALID")
        if side not in ("YES", "NO"):
            reasons.append("SIDE_INVALID")
        if not is_finite_number(line) or not is_finite_number(main_line):
            reasons.append("LINE_INVALID")
        elif lean == "OVER":
            if side != "YES":
                reasons.append("OVER_SIDE_NOT_YES")
            if not line < main_line:
                reasons.append("OVER_LINE_NOT_LOWER")
        elif lean == "UNDER":
            if side != "NO":
                reasons.append("UNDER_SIDE_NOT_NO")
            if not line > main_line:
                reasons.append("UNDER_LINE_NOT_HIGHER")
    reasons = sorted(set(reasons))
    return {
        "case_id": case.get("case_id", ""),
        "status": "PAPER_PASS" if not reasons else "PAPER_REJECT",
        "reasons": reasons,
        "live_placement": False,
    }


def has_live_placement_path():
    return False


def make_leg(index=0, *, sport="NBA", side="YES", lean="OVER", line=2.5,
             main_line=3.0, model_prob=0.95, ask=0.90, is_player_prop=True,
             ticker=None, **extra):
    leg = {
        "side": side,
        "lean": lean,
        "line": line,
        "main_line": main_line,
        "model_prob": model_prob,
        "ask": ask,
        "is_player_prop": is_player_prop,
    }
    if ticker is None:
        suffix = PROT_TAG if is_player_prop and as_upper(side) == "YES" else ""
        ticker = f"SYN-{sport}-L102-{index:02d}{suffix}"
    leg["ticker"] = ticker
    leg.update(extra)
    return leg


def make_case(case_id, group, *, sport="NBA", date_value="2026-12-26",
              platform="kalshi", stake_dollars=5.0, protected_picks=True,
              leg_count=3, legs=None, notes="", **leg_values):
    if legs is None:
        legs = [make_leg(i, sport=sport, **leg_values)
                for i in range(leg_count)]
    return {
        "case_id": case_id,
        "group": group,
        "sport": sport,
        "date": date_value,
        "platform": platform,
        "stake_dollars": stake_dollars,
        "protected_picks": protected_picks,
        "legs": legs,
        "notes": notes,
    }


def build_cases():
    cases = []
    for sport in CORE6:
        cases.append(make_case(
            f"l102_pass_kalshi_{sport.lower()}", "pass", sport=sport,
            platform="kalshi", leg_count=3, stake_dollars=5.0,
            notes="synthetic valid Kalshi combo",
        ))
        cases.append(make_case(
            f"l102_pass_dabble_{sport.lower()}", "pass", sport=sport,
            platform="dabble", leg_count=DABBLE_LEGS, stake_dollars=10.0,
            notes="synthetic valid 16-leg Dabble slip",
        ))
    for sport in REJECT_SPORTS:
        cases.append(make_case(
            f"l102_reject_sport_{sport.lower()}", "sport", sport=sport,
            notes=f"excluded sport {sport}",
        ))
    cases.append(make_case(
        "l102_reject_date_1227", "date", sport="NBA",
        date_value="2026-12-27", notes="after synthetic cutoff",
    ))
    cases.append(make_case(
        "l102_reject_date_1228", "date", sport="NFL",
        date_value="2026-12-28", notes="inside sealed holdout",
    ))
    for index, bad in enumerate((0, -5, True, "11", float("nan"),
                                 float("inf"))):
        cases.append(make_case(
            f"l102_reject_stake_{index}", "stake",
            sport=CORE6[index % len(CORE6)], stake_dollars=bad,
            notes=f"invalid stake {bad!r}",
        ))
    cases.append(make_case(
        "l102_reject_protected_false", "protected_picks", sport="NHL",
        protected_picks=False, notes="Protected Picks disabled",
    ))
    cases.append(make_case(
        "l102_reject_protected_missing", "protected_picks", sport="MLB",
        protected_picks=None, notes="Protected Picks missing",
    ))
    cases.append(make_case(
        "l102_reject_prot_absent", "prot_tag", sport="NBA",
        legs=[make_leg(0, sport="NBA", ticker="SYN-NBA-L102-00"),
              make_leg(1, sport="NBA", ticker="SYN-NBA-L102-01*PROT")],
        notes="one YES prop missing *PROT",
    ))
    cases.append(make_case(
        "l102_reject_prot_lower", "prot_tag", sport="NFL",
        legs=[make_leg(0, sport="NFL", ticker="SYN-NFL-L102-00*prot")],
        notes="lowercase *prot",
    ))
    cases.append(make_case(
        "l102_reject_prot_extra", "prot_tag", sport="NHL",
        legs=[make_leg(0, sport="NHL", ticker="SYN-NHL-L102-00*PROT-EXTRA")],
        notes="non-exact *PROT suffix",
    ))
    cases.append(make_case(
        "l102_reject_dabble_15", "dabble_legs", sport="NCAAB",
        platform="dabble", leg_count=15, notes="15-leg Dabble slip",
    ))
    cases.append(make_case(
        "l102_reject_dabble_17", "dabble_legs", sport="NCAAF",
        platform="dabble", leg_count=17, notes="17-leg Dabble slip",
    ))
    prob_specs = [
        ("missing", lambda leg: leg.pop("model_prob")),
        ("nan", lambda leg: leg.update(model_prob=float("nan"))),
        ("inf", lambda leg: leg.update(model_prob=float("inf"))),
        ("below_floor", lambda leg: leg.update(model_prob=0.849, ask=0.80)),
        ("below_ask", lambda leg: leg.update(model_prob=0.88, ask=0.91)),
        ("string", lambda leg: leg.update(model_prob="0.95")),
    ]
    for index, (name, mutate) in enumerate(prob_specs):
        sport = CORE6[index % len(CORE6)]
        leg = make_leg(0, sport=sport)
        mutate(leg)
        cases.append(make_case(
            f"l102_reject_prob_{name}", "model_prob", sport=sport,
            legs=[leg], notes=f"invalid model probability {name}",
        ))
    directions = [
        ("over_no", "NBA", {"lean": "OVER", "side": "NO",
                            "line": 2.5, "main_line": 3.0}),
        ("under_yes", "NFL", {"lean": "UNDER", "side": "YES",
                              "line": 3.5, "main_line": 3.0}),
        ("over_equal", "NHL", {"lean": "OVER", "side": "YES",
                               "line": 3.0, "main_line": 3.0}),
        ("over_high", "NCAAB", {"lean": "OVER", "side": "YES",
                                "line": 3.5, "main_line": 3.0}),
        ("under_equal", "NCAAF", {"lean": "UNDER", "side": "NO",
                                  "line": 3.0, "main_line": 3.0}),
        ("under_low", "MLB", {"lean": "UNDER", "side": "NO",
                               "line": 2.5, "main_line": 3.0}),
        ("bad_lean", "NBA", {"lean": "DOWN", "side": "YES",
                             "line": 2.5, "main_line": 3.0}),
        ("bad_side", "NFL", {"lean": "OVER", "side": "MAYBE",
                             "line": 2.5, "main_line": 3.0}),
    ]
    for name, sport, values in directions:
        cases.append(make_case(
            f"l102_reject_dir_{name}", "direction", sport=sport,
            leg_count=1, notes=f"direction failure {name}", **values,
        ))
    return cases


def write_cases_csv(path=OUTPUT_CSV):
    cases = build_cases()
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS,
                                lineterminator="\n")
        writer.writeheader()
        for case in cases:
            result = screen(case)
            first = case["legs"][0] if case.get("legs") else {}
            writer.writerow({
                "case_id": case["case_id"],
                "group": case["group"],
                "expected_status": ("PAPER_PASS" if case["group"] == "pass"
                                    else "PAPER_REJECT"),
                "actual_status": result["status"],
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
        print(f"wrote {OUTPUT_CSV} rows={write_cases_csv()}")
    else:
        for synthetic_case in build_cases():
            outcome = screen(synthetic_case)
            print(synthetic_case["case_id"], outcome["status"],
                  "|".join(outcome["reasons"]))
