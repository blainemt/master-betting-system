#!/usr/bin/env python3
"""Lane 109 independent synthetic paper-only guard audit.

Standard library only. No real market data, network, database, recorder,
exchange, order API, betting, or live placement path exists.
"""
from __future__ import annotations

import csv
import math
import sys
from datetime import date
from pathlib import Path

CORE6 = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
EXCLUDED_SPORTS = ("SOCCER", "TENNIS", "UFC")
LAST_SYNTHETIC_DATE = date(2026, 12, 26)
FIRST_HOLDOUT_DATE = date(2026, 12, 28)
PROB_MINIMUM = 0.85
DABBLE_EXACT_LEGS = 16
PROT_SUFFIX = "*PROT"
LIVE_ENABLED = False
LEDGER_PATH = Path(__file__).resolve().parent / "placement_cases.csv"
LEDGER_HEADERS = (
    "case_id", "group", "expected_status", "actual_status", "reasons",
    "sport", "date", "platform", "stake_dollars", "protected_picks",
    "leg_count", "lean", "side", "line", "main_line", "model_prob",
    "ask", "ticker", "notes",
)


def finite_real(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def parse_day(value):
    if type(value) is date:
        return value
    if isinstance(value, str) and len(value) == 10:
        try:
            result = date.fromisoformat(value)
        except ValueError:
            return None
        if result.isoformat() == value:
            return result
    return None


def norm_text(value):
    return value.strip().upper() if isinstance(value, str) else ""


def player_prop(leg):
    if leg.get("is_player_prop") is True:
        return True
    if leg.get("leg_type") in ("player_yes", "player_no"):
        return True
    return bool(leg.get("player"))


def evaluate(case):
    """Return PAPER_PASS or PAPER_REJECT; live placement is always false."""
    issues = []
    if norm_text(case.get("sport")) not in CORE6:
        issues.append("SPORT_OUTSIDE_CORE6")
    day = parse_day(case.get("date"))
    if day is None:
        issues.append("DATE_MALFORMED")
    elif day > LAST_SYNTHETIC_DATE:
        issues.append("DATE_PAST_LIMIT")
        if day >= FIRST_HOLDOUT_DATE:
            issues.append("HOLDOUT_DATE_BLOCKED")
    stake = case.get("stake_dollars")
    if not finite_real(stake) or stake <= 0:
        issues.append("STAKE_NOT_POSITIVE_FINITE")
    platform = case.get("platform")
    if platform not in ("kalshi", "dabble"):
        issues.append("PLATFORM_UNRECOGNIZED")
    if platform == "kalshi" and case.get("protected_picks") is not True:
        issues.append("KALSHI_PROTECTED_PICKS_NOT_ENABLED")
    legs = case.get("legs")
    if not isinstance(legs, list) or len(legs) == 0:
        issues.append("LEG_LIST_MISSING")
        legs = []
    if platform == "dabble" and len(legs) != DABBLE_EXACT_LEGS:
        issues.append("DABBLE_REQUIRES_16_LEGS")
    for leg in legs:
        if not isinstance(leg, dict):
            issues.append("LEG_NOT_DICT")
            continue
        side = norm_text(leg.get("side"))
        lean = norm_text(leg.get("lean"))
        ticker = leg.get("ticker")
        if side == "YES" and player_prop(leg):
            if not isinstance(ticker, str) or not ticker.endswith(PROT_SUFFIX):
                issues.append("YES_PLAYER_PROP_REQUIRES_PROT")
        prob = leg.get("model_prob")
        ask = leg.get("ask")
        prob_ok = finite_real(prob) and 0 <= prob <= 1
        ask_ok = finite_real(ask) and 0 < ask < 1
        if not prob_ok:
            issues.append("MODEL_PROB_NOT_VALID")
        else:
            if prob < PROB_MINIMUM:
                issues.append("MODEL_PROB_UNDER_0_85")
            if ask_ok and prob + 1e-12 < ask:
                issues.append("MODEL_PROB_UNDER_ASK")
        if not ask_ok:
            issues.append("ASK_NOT_VALID_PROB")
        line = leg.get("line")
        main_line = leg.get("main_line")
        if lean not in ("OVER", "UNDER"):
            issues.append("LEAN_INVALID")
        if side not in ("YES", "NO"):
            issues.append("SIDE_INVALID")
        if not finite_real(line) or not finite_real(main_line):
            issues.append("LINE_NOT_FINITE")
        elif lean == "OVER":
            if side != "YES":
                issues.append("OVER_ONLY_YES")
            if not line < main_line:
                issues.append("OVER_ALT_NOT_BELOW_MAIN")
        elif lean == "UNDER":
            if side != "NO":
                issues.append("UNDER_ONLY_NO")
            if not line > main_line:
                issues.append("UNDER_ALT_NOT_ABOVE_MAIN")
    issues = sorted(set(issues))
    return {
        "case_id": case.get("case_id", ""),
        "status": "PAPER_PASS" if not issues else "PAPER_REJECT",
        "reasons": issues,
        "live_placement": False,
    }


def live_path_exists():
    return False


def leg(index=0, *, sport="NBA", side="YES", lean="OVER", line=2.5,
        main_line=3.0, model_prob=0.95, ask=0.90, is_player_prop=True,
        ticker=None, **extra):
    item = {
        "side": side,
        "lean": lean,
        "line": line,
        "main_line": main_line,
        "model_prob": model_prob,
        "ask": ask,
        "is_player_prop": is_player_prop,
    }
    if ticker is None:
        suffix = PROT_SUFFIX if is_player_prop and norm_text(side) == "YES" else ""
        ticker = f"SYN-{sport}-L109-{index:02d}{suffix}"
    item["ticker"] = ticker
    item.update(extra)
    return item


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


def build_cases():
    cases = []
    for sport in CORE6:
        cases.append(case(
            f"l109_pass_kalshi_{sport.lower()}", "pass", sport=sport,
            platform="kalshi", leg_count=3, stake_dollars=5.0,
            notes="synthetic valid Kalshi combo",
        ))
        cases.append(case(
            f"l109_pass_dabble_{sport.lower()}", "pass", sport=sport,
            platform="dabble", leg_count=DABBLE_EXACT_LEGS,
            stake_dollars=10.0, notes="synthetic valid 16-leg Dabble slip",
        ))
    for sport in EXCLUDED_SPORTS:
        cases.append(case(
            f"l109_reject_sport_{sport.lower()}", "sport", sport=sport,
            notes=f"excluded sport {sport}",
        ))
    cases.append(case(
        "l109_reject_date_1227", "date", sport="NBA", day="2026-12-27",
        notes="after synthetic cutoff",
    ))
    cases.append(case(
        "l109_reject_date_1228", "date", sport="NFL", day="2026-12-28",
        notes="inside sealed holdout",
    ))
    for index, bad in enumerate((0, -7, True, "17", float("nan"),
                                 float("inf"))):
        cases.append(case(
            f"l109_reject_stake_{index}", "stake",
            sport=CORE6[index % len(CORE6)], stake_dollars=bad,
            notes=f"invalid stake {bad!r}",
        ))
    cases.append(case(
        "l109_reject_protected_false", "protected_picks", sport="NHL",
        protected_picks=False, notes="Protected Picks disabled",
    ))
    cases.append(case(
        "l109_reject_protected_missing", "protected_picks", sport="MLB",
        protected_picks=None, notes="Protected Picks missing",
    ))
    cases.append(case(
        "l109_reject_prot_absent", "prot_tag", sport="NBA",
        legs=[leg(0, sport="NBA", ticker="SYN-NBA-L109-00"),
              leg(1, sport="NBA", ticker="SYN-NBA-L109-01*PROT")],
        notes="one YES prop missing *PROT",
    ))
    cases.append(case(
        "l109_reject_prot_lower", "prot_tag", sport="NFL",
        legs=[leg(0, sport="NFL", ticker="SYN-NFL-L109-00*prot")],
        notes="lowercase *prot",
    ))
    cases.append(case(
        "l109_reject_prot_extra", "prot_tag", sport="NHL",
        legs=[leg(0, sport="NHL", ticker="SYN-NHL-L109-00*PROT-EXTRA")],
        notes="non-exact *PROT suffix",
    ))
    cases.append(case(
        "l109_reject_dabble_15", "dabble_legs", sport="NCAAB",
        platform="dabble", leg_count=15, notes="15-leg Dabble slip",
    ))
    cases.append(case(
        "l109_reject_dabble_17", "dabble_legs", sport="NCAAF",
        platform="dabble", leg_count=17, notes="17-leg Dabble slip",
    ))
    prob_specs = [
        ("missing", lambda item: item.pop("model_prob")),
        ("nan", lambda item: item.update(model_prob=float("nan"))),
        ("inf", lambda item: item.update(model_prob=float("inf"))),
        ("below_floor", lambda item: item.update(model_prob=0.849, ask=0.80)),
        ("below_ask", lambda item: item.update(model_prob=0.88, ask=0.91)),
        ("string", lambda item: item.update(model_prob="0.95")),
    ]
    for index, (name, mutate) in enumerate(prob_specs):
        sport = CORE6[index % len(CORE6)]
        entry = leg(0, sport=sport)
        mutate(entry)
        cases.append(case(
            f"l109_reject_prob_{name}", "model_prob", sport=sport,
            legs=[entry], notes=f"invalid model probability {name}",
        ))
    direction_specs = [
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
        ("bad_lean", "NBA", {"lean": "FLAT", "side": "YES",
                             "line": 2.5, "main_line": 3.0}),
        ("bad_side", "NFL", {"lean": "OVER", "side": "MAYBE",
                             "line": 2.5, "main_line": 3.0}),
    ]
    for name, sport, values in direction_specs:
        cases.append(case(
            f"l109_reject_dir_{name}", "direction", sport=sport,
            leg_count=1, notes=f"direction failure {name}", **values,
        ))
    return cases


def write_cases_csv(path=LEDGER_PATH):
    cases = build_cases()
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEDGER_HEADERS,
                                lineterminator="\n")
        writer.writeheader()
        for item in cases:
            result = evaluate(item)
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
        print(f"wrote {LEDGER_PATH} rows={write_cases_csv()}")
    else:
        for synthetic_case in build_cases():
            outcome = evaluate(synthetic_case)
            print(synthetic_case["case_id"], outcome["status"],
                  "|".join(outcome["reasons"]))
