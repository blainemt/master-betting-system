#!/usr/bin/env python3
"""Lane 105 independent synthetic paper-only guard audit.

Standard library only. This file has no network, database, recorder, exchange,
order API, betting, or live placement path.
"""
from __future__ import annotations

import csv
import math
import sys
from datetime import date
from pathlib import Path

CORE6 = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
EXCLUDED_SPORTS = ("SOCCER", "TENNIS", "UFC")
SYNTHETIC_LAST_DAY = date(2026, 12, 26)
HOLDOUT_FIRST_DAY = date(2026, 12, 28)
MIN_MODEL_PROB = 0.85
DABBLE_REQUIRED_LEGS = 16
PROT_MARK = "*PROT"
LIVE_PLACEMENT_ENABLED = False
CASES_PATH = Path(__file__).resolve().parent / "placement_cases.csv"
LEDGER_FIELDS = (
    "case_id", "group", "expected_status", "actual_status", "reasons",
    "sport", "date", "platform", "stake_dollars", "protected_picks",
    "leg_count", "lean", "side", "line", "main_line", "model_prob",
    "ask", "ticker", "notes",
)


def finite_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def iso_date(value):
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


def upper_text(value):
    return value.strip().upper() if isinstance(value, str) else ""


def yes_player_prop(leg):
    if leg.get("is_player_prop") is True:
        return True
    if leg.get("leg_type") in ("player_yes", "player_no"):
        return True
    return bool(leg.get("player"))


def check_case(case):
    """Return paper-only status, sorted reasons, and live_placement=False."""
    errors = []
    if upper_text(case.get("sport")) not in CORE6:
        errors.append("SPORT_NOT_ALLOWED")
    day = iso_date(case.get("date"))
    if day is None:
        errors.append("DATE_UNPARSEABLE")
    elif day > SYNTHETIC_LAST_DAY:
        errors.append("DATE_BEYOND_CUTOFF")
        if day >= HOLDOUT_FIRST_DAY:
            errors.append("DATE_IN_HOLDOUT")
    stake = case.get("stake_dollars")
    if not finite_number(stake) or stake <= 0:
        errors.append("STAKE_NOT_POSITIVE_FINITE")
    platform = case.get("platform")
    if platform not in ("kalshi", "dabble"):
        errors.append("PLATFORM_NOT_SUPPORTED")
    if platform == "kalshi" and case.get("protected_picks") is not True:
        errors.append("KALSHI_REQUIRES_PROTECTED_PICKS")
    legs = case.get("legs")
    if not isinstance(legs, list) or len(legs) == 0:
        errors.append("LEGS_EMPTY_OR_INVALID")
        legs = []
    if platform == "dabble" and len(legs) != DABBLE_REQUIRED_LEGS:
        errors.append("DABBLE_LEG_COUNT_NOT_16")
    for leg in legs:
        if not isinstance(leg, dict):
            errors.append("LEG_ENTRY_INVALID")
            continue
        side = upper_text(leg.get("side"))
        lean = upper_text(leg.get("lean"))
        ticker = leg.get("ticker")
        if side == "YES" and yes_player_prop(leg):
            if not isinstance(ticker, str) or not ticker.endswith(PROT_MARK):
                errors.append("YES_PROP_NEEDS_PROT_SUFFIX")
        prob = leg.get("model_prob")
        ask = leg.get("ask")
        prob_valid = finite_number(prob) and 0 <= prob <= 1
        ask_valid = finite_number(ask) and 0 < ask < 1
        if not prob_valid:
            errors.append("PROBABILITY_INVALID")
        else:
            if prob < MIN_MODEL_PROB:
                errors.append("PROBABILITY_BELOW_0_85")
            if ask_valid and prob + 1e-12 < ask:
                errors.append("PROBABILITY_BELOW_ASK")
        if not ask_valid:
            errors.append("ASK_OUT_OF_RANGE")
        line = leg.get("line")
        main_line = leg.get("main_line")
        if lean not in ("OVER", "UNDER"):
            errors.append("LEAN_NOT_OVER_UNDER")
        if side not in ("YES", "NO"):
            errors.append("SIDE_NOT_YES_NO")
        if not finite_number(line) or not finite_number(main_line):
            errors.append("LINE_NOT_FINITE")
        elif lean == "OVER":
            if side != "YES":
                errors.append("OVER_NEEDS_YES")
            if not line < main_line:
                errors.append("OVER_ALT_NOT_LOWER")
        elif lean == "UNDER":
            if side != "NO":
                errors.append("UNDER_NEEDS_NO")
            if not line > main_line:
                errors.append("UNDER_ALT_NOT_HIGHER")
    errors = sorted(set(errors))
    return {
        "case_id": case.get("case_id", ""),
        "status": "PAPER_PASS" if not errors else "PAPER_REJECT",
        "reasons": errors,
        "live_placement": False,
    }


def live_placement_available():
    return False


def leg(index=0, *, sport="NBA", side="YES", lean="OVER", line=2.5,
        main_line=3.0, model_prob=0.95, ask=0.90, is_player_prop=True,
        ticker=None, **extra):
    entry = {
        "side": side,
        "lean": lean,
        "line": line,
        "main_line": main_line,
        "model_prob": model_prob,
        "ask": ask,
        "is_player_prop": is_player_prop,
    }
    if ticker is None:
        suffix = PROT_MARK if is_player_prop and upper_text(side) == "YES" else ""
        ticker = f"SYN-{sport}-L105-{index:02d}{suffix}"
    entry["ticker"] = ticker
    entry.update(extra)
    return entry


def case(case_id, group, *, sport="NBA", day="2026-12-26", platform="kalshi",
         stake_dollars=5.0, protected_picks=True, leg_count=3, legs=None,
         notes="", **leg_values):
    if legs is None:
        legs = [leg(i, sport=sport, **leg_values) for i in range(leg_count)]
    return {
        "case_id": case_id,
        "group": group,
        "sport": sport,
        "date": day,
        "platform": platform,
        "stake_dollars": stake_dollars,
        "protected_picks": protected_picks,
        "legs": legs,
        "notes": notes,
    }


def synthetic_cases():
    cases = []
    for sport in CORE6:
        cases.append(case(
            f"l105_pass_kalshi_{sport.lower()}", "pass", sport=sport,
            platform="kalshi", leg_count=3, stake_dollars=5.0,
            notes="synthetic valid Kalshi combo",
        ))
        cases.append(case(
            f"l105_pass_dabble_{sport.lower()}", "pass", sport=sport,
            platform="dabble", leg_count=DABBLE_REQUIRED_LEGS,
            stake_dollars=10.0, notes="synthetic valid 16-leg Dabble slip",
        ))
    for sport in EXCLUDED_SPORTS:
        cases.append(case(
            f"l105_reject_sport_{sport.lower()}", "sport", sport=sport,
            notes=f"excluded sport {sport}",
        ))
    cases.append(case(
        "l105_reject_date_1227", "date", sport="NBA", day="2026-12-27",
        notes="after synthetic cutoff",
    ))
    cases.append(case(
        "l105_reject_date_1228", "date", sport="NFL", day="2026-12-28",
        notes="inside sealed holdout",
    ))
    for index, bad in enumerate((0, -6, True, "13", float("nan"),
                                 float("inf"))):
        cases.append(case(
            f"l105_reject_stake_{index}", "stake",
            sport=CORE6[index % len(CORE6)], stake_dollars=bad,
            notes=f"invalid stake {bad!r}",
        ))
    cases.append(case(
        "l105_reject_protected_false", "protected_picks", sport="NHL",
        protected_picks=False, notes="Protected Picks disabled",
    ))
    cases.append(case(
        "l105_reject_protected_missing", "protected_picks", sport="MLB",
        protected_picks=None, notes="Protected Picks missing",
    ))
    cases.append(case(
        "l105_reject_prot_absent", "prot_tag", sport="NBA",
        legs=[leg(0, sport="NBA", ticker="SYN-NBA-L105-00"),
              leg(1, sport="NBA", ticker="SYN-NBA-L105-01*PROT")],
        notes="one YES prop missing *PROT",
    ))
    cases.append(case(
        "l105_reject_prot_lower", "prot_tag", sport="NFL",
        legs=[leg(0, sport="NFL", ticker="SYN-NFL-L105-00*prot")],
        notes="lowercase *prot",
    ))
    cases.append(case(
        "l105_reject_prot_extra", "prot_tag", sport="NHL",
        legs=[leg(0, sport="NHL", ticker="SYN-NHL-L105-00*PROT-EXTRA")],
        notes="non-exact *PROT suffix",
    ))
    cases.append(case(
        "l105_reject_dabble_15", "dabble_legs", sport="NCAAB",
        platform="dabble", leg_count=15, notes="15-leg Dabble slip",
    ))
    cases.append(case(
        "l105_reject_dabble_17", "dabble_legs", sport="NCAAF",
        platform="dabble", leg_count=17, notes="17-leg Dabble slip",
    ))
    prob_cases = [
        ("missing", lambda x: x.pop("model_prob")),
        ("nan", lambda x: x.update(model_prob=float("nan"))),
        ("inf", lambda x: x.update(model_prob=float("inf"))),
        ("below_floor", lambda x: x.update(model_prob=0.849, ask=0.80)),
        ("below_ask", lambda x: x.update(model_prob=0.88, ask=0.91)),
        ("string", lambda x: x.update(model_prob="0.95")),
    ]
    for index, (name, mutate) in enumerate(prob_cases):
        sport = CORE6[index % len(CORE6)]
        entry = leg(0, sport=sport)
        mutate(entry)
        cases.append(case(
            f"l105_reject_prob_{name}", "model_prob", sport=sport,
            legs=[entry], notes=f"invalid model probability {name}",
        ))
    direction_cases = [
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
        ("bad_lean", "NBA", {"lean": "SIDEWAYS", "side": "YES",
                             "line": 2.5, "main_line": 3.0}),
        ("bad_side", "NFL", {"lean": "OVER", "side": "MAYBE",
                             "line": 2.5, "main_line": 3.0}),
    ]
    for name, sport, values in direction_cases:
        cases.append(case(
            f"l105_reject_dir_{name}", "direction", sport=sport,
            leg_count=1, notes=f"direction failure {name}", **values,
        ))
    return cases


def write_ledger_csv(path=CASES_PATH):
    cases = synthetic_cases()
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEDGER_FIELDS,
                                lineterminator="\n")
        writer.writeheader()
        for item in cases:
            result = check_case(item)
            first = item["legs"][0] if item.get("legs") else {}
            writer.writerow({
                "case_id": item["case_id"],
                "group": item["group"],
                "expected_status": ("PAPER_PASS" if item["group"] == "pass"
                                    else "PAPER_REJECT"),
                "actual_status": result["status"],
                "reasons": "|".join(result["reasons"]),
                "sport": item["sport"],
                "date": item["date"],
                "platform": item["platform"],
                "stake_dollars": item["stake_dollars"],
                "protected_picks": item["protected_picks"],
                "leg_count": len(item["legs"]),
                "lean": first.get("lean", ""),
                "side": first.get("side", ""),
                "line": first.get("line", ""),
                "main_line": first.get("main_line", ""),
                "model_prob": first.get("model_prob", ""),
                "ask": first.get("ask", ""),
                "ticker": first.get("ticker", ""),
                "notes": item.get("notes", ""),
            })
    return len(cases)


if __name__ == "__main__":
    if "--write-cases" in sys.argv:
        print(f"wrote {CASES_PATH} rows={write_ledger_csv()}")
    else:
        for synthetic_case in synthetic_cases():
            result = check_case(synthetic_case)
            print(synthetic_case["case_id"], result["status"],
                  "|".join(result["reasons"]))
