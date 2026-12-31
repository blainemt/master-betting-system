#!/usr/bin/env python3
"""Lane 95 independent synthetic paper-only placement guard audit.

No real market data, exchange/order API, database, network, or live path exists.
"""
from __future__ import annotations

import csv
import math
import sys
from datetime import date
from pathlib import Path

CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
NON_CORE_SPORTS = ("SOCCER", "TENNIS", "UFC")
MAX_DATE = date(2026, 12, 26)
HOLDOUT_START = date(2026, 12, 28)
MIN_P = 0.85
DABBLE_LEGS = 16
PROT = "*PROT"
LIVE_PATH_EXISTS = False
CSV_FILE = Path(__file__).resolve().parent / "placement_cases.csv"
CSV_COLUMNS = (
    "case_id", "group", "expected_status", "status", "reasons", "sport",
    "date", "platform", "stake_dollars", "protected_picks", "leg_count",
    "lean", "side", "line", "main_line", "model_prob", "ask", "ticker", "notes",
)


def _finite_number(v):
    return (
        isinstance(v, (int, float))
        and not isinstance(v, bool)
        and math.isfinite(v)
    )


def _as_date(v):
    if type(v) is date:
        return v
    if isinstance(v, str):
        if len(v) != 10:
            return None
        try:
            d = date.fromisoformat(v)
        except ValueError:
            return None
        return d if d.isoformat() == v else None
    return None


def _is_yes_player_prop(leg):
    side = leg.get("side")
    side = side.strip().upper() if isinstance(side, str) else ""
    prop = (
        leg.get("is_player_prop") is True
        or leg.get("leg_type") in ("player_yes", "player_no")
        or bool(leg.get("player"))
    )
    return side == "YES" and prop


def validate_case(case):
    """Return canonical paper guard result: status, sorted reasons, live_placement=False."""
    codes = []
    sport = case.get("sport")
    if not isinstance(sport, str) or sport.strip().upper() not in CORE_SPORTS:
        codes.append("SPORT_NOT_CORE6")
    day = _as_date(case.get("date"))
    if day is None:
        codes.append("DATE_INVALID")
    elif day > MAX_DATE:
        codes.append("DATE_AFTER_2026_12_26")
        if day >= HOLDOUT_START:
            codes.append("HOLDOUT_WINDOW_BLOCKED")
    stake = case.get("stake_dollars")
    if not _finite_number(stake) or stake <= 0:
        codes.append("STAKE_INVALID")
    platform = case.get("platform")
    if platform not in ("kalshi", "dabble"):
        codes.append("PLATFORM_INVALID")
    if platform == "kalshi" and case.get("protected_picks") is not True:
        codes.append("PROTECTED_PICKS_DISABLED")
    legs = case.get("legs")
    if not isinstance(legs, list) or len(legs) == 0:
        codes.append("LEGS_INVALID")
        legs = []
    if platform == "dabble" and len(legs) != DABBLE_LEGS:
        codes.append("DABBLE_NOT_16_LEGS")
    for leg in legs:
        if not isinstance(leg, dict):
            codes.append("LEG_INVALID")
            continue
        ticker = leg.get("ticker")
        if _is_yes_player_prop(leg):
            if not isinstance(ticker, str) or not ticker.endswith(PROT):
                codes.append("YES_PROP_MISSING_EXACT_PROT_TAG")
        p = leg.get("model_prob")
        ask = leg.get("ask")
        ask_ok = _finite_number(ask) and 0 < ask < 1
        p_ok = _finite_number(p) and 0 <= p <= 1
        if not ask_ok:
            codes.append("ASK_INVALID")
        if not p_ok:
            codes.append("MODEL_PROB_INVALID")
        else:
            if p < MIN_P:
                codes.append("MODEL_PROB_BELOW_0_85")
            if ask_ok and p + 1e-12 < ask:
                codes.append("MODEL_PROB_BELOW_ASK")
        lean = leg.get("lean")
        side = leg.get("side")
        lean = lean.strip().upper() if isinstance(lean, str) else ""
        side = side.strip().upper() if isinstance(side, str) else ""
        line = leg.get("line")
        main_line = leg.get("main_line")
        if lean not in ("OVER", "UNDER"):
            codes.append("LEAN_INVALID")
        if side not in ("YES", "NO"):
            codes.append("SIDE_INVALID")
        if not _finite_number(line) or not _finite_number(main_line):
            codes.append("LINE_INVALID")
        elif lean == "OVER":
            if side != "YES":
                codes.append("SIDE_FIRST_OVER_NOT_YES")
            if not line < main_line:
                codes.append("OVER_LINE_NOT_LOWER")
        elif lean == "UNDER":
            if side != "NO":
                codes.append("SIDE_FIRST_UNDER_NOT_NO")
            if not line > main_line:
                codes.append("UNDER_LINE_NOT_HIGHER")
    codes = sorted(set(codes))
    return {
        "case_id": case.get("case_id", ""),
        "status": "PAPER_PASS" if not codes else "PAPER_REJECT",
        "reasons": codes,
        "live_placement": False,
    }


def any_live_placement_path():
    return False


def leg(i=0, *, sport="NBA", side="YES", lean="OVER", line=2.5,
        main_line=3.0, model_prob=0.95, ask=0.90, is_player_prop=True,
        ticker=None, **kw):
    obj = {
        "side": side, "lean": lean, "line": line, "main_line": main_line,
        "model_prob": model_prob, "ask": ask, "is_player_prop": is_player_prop,
    }
    if ticker is None:
        suffix = PROT if is_player_prop and str(side).upper() == "YES" else ""
        ticker = f"KX{sport}-L95-{i:02d}{suffix}"
    obj["ticker"] = ticker
    obj.update(kw)
    return obj


def case(cid, group, *, sport="NBA", day="2026-12-26", platform="kalshi",
         stake_dollars=5.0, protected_picks=True, count=3, legs=None,
         notes="", **leg_kw):
    if legs is None:
        legs = [leg(i, sport=sport, **leg_kw) for i in range(count)]
    return {
        "case_id": cid, "group": group, "sport": sport, "date": day,
        "platform": platform, "stake_dollars": stake_dollars,
        "protected_picks": protected_picks, "legs": legs, "notes": notes,
    }


def build_synthetic_cases():
    out = []
    for sport in CORE_SPORTS:
        out.append(case(f"l95_pass_kalshi_{sport.lower()}", "pass", sport=sport,
                        platform="kalshi", count=3, stake_dollars=5.0,
                        notes="synthetic valid Kalshi combo"))
        out.append(case(f"l95_pass_dabble_{sport.lower()}", "pass", sport=sport,
                        platform="dabble", count=DABBLE_LEGS, stake_dollars=10.0,
                        notes="synthetic valid 16-leg Dabble slip"))
    for sport in NON_CORE_SPORTS:
        out.append(case(f"l95_reject_sport_{sport.lower()}", "sport", sport=sport,
                        notes=f"non-core {sport}"))
    out.append(case("l95_reject_date_1227", "date", sport="NBA", day="2026-12-27",
                    notes="after cutoff"))
    out.append(case("l95_reject_date_1228", "date", sport="NFL", day="2026-12-28",
                    notes="sealed holdout"))
    for idx, bad in enumerate((0, -3, True, "7", float("nan"), float("inf"))):
        out.append(case(f"l95_reject_stake_{idx}", "stake",
                        sport=CORE_SPORTS[idx % 6], stake_dollars=bad,
                        notes=f"invalid stake {bad!r}"))
    out.append(case("l95_reject_protected_false", "protected_picks", sport="NHL",
                    protected_picks=False, notes="Protected Picks false"))
    out.append(case("l95_reject_protected_none", "protected_picks", sport="MLB",
                    protected_picks=None, notes="Protected Picks None"))
    out.append(case("l95_reject_prot_absent", "prot_tag", sport="NBA",
                    legs=[leg(0, sport="NBA", ticker="KXNBA-L95-00"),
                          leg(1, sport="NBA", ticker="KXNBA-L95-01*PROT")],
                    notes="missing PROT on one leg"))
    out.append(case("l95_reject_prot_lower", "prot_tag", sport="NFL",
                    legs=[leg(0, sport="NFL", ticker="KXNFL-L95-00*prot")],
                    notes="lowercase prot"))
    out.append(case("l95_reject_prot_extra", "prot_tag", sport="NHL",
                    legs=[leg(0, sport="NHL", ticker="KXNHL-L95-00*PROT2")],
                    notes="extra suffix"))
    out.append(case("l95_reject_dabble_15", "dabble_legs", sport="NCAAB",
                    platform="dabble", count=15, notes="15 legs"))
    out.append(case("l95_reject_dabble_17", "dabble_legs", sport="NCAAF",
                    platform="dabble", count=17, notes="17 legs"))
    prob_cases = [
        ("missing", lambda x: x.pop("model_prob"), "missing"),
        ("nan", lambda x: x.update(model_prob=float("nan")), "NaN"),
        ("inf", lambda x: x.update(model_prob=float("inf")), "Inf"),
        ("below_floor", lambda x: x.update(model_prob=0.849, ask=0.80), "below .85"),
        ("below_ask", lambda x: x.update(model_prob=0.88, ask=0.91), "below ask"),
        ("string", lambda x: x.update(model_prob="0.95"), "string"),
    ]
    for idx, (name, mut, note) in enumerate(prob_cases):
        x = leg(0, sport=CORE_SPORTS[idx % 6])
        mut(x)
        out.append(case(f"l95_reject_prob_{name}", "model_prob",
                        sport=CORE_SPORTS[idx % 6], legs=[x], notes=note))
    directions = [
        ("over_no", "NBA", {"lean": "OVER", "side": "NO", "line": 2.5, "main_line": 3.0}),
        ("under_yes", "NFL", {"lean": "UNDER", "side": "YES", "line": 3.5, "main_line": 3.0}),
        ("over_equal", "NHL", {"lean": "OVER", "side": "YES", "line": 3.0, "main_line": 3.0}),
        ("over_high", "NCAAB", {"lean": "OVER", "side": "YES", "line": 3.5, "main_line": 3.0}),
        ("under_equal", "NCAAF", {"lean": "UNDER", "side": "NO", "line": 3.0, "main_line": 3.0}),
        ("under_low", "MLB", {"lean": "UNDER", "side": "NO", "line": 2.5, "main_line": 3.0}),
        ("bad_lean", "NBA", {"lean": "SIDE", "side": "YES", "line": 2.5, "main_line": 3.0}),
        ("bad_side", "NFL", {"lean": "OVER", "side": "NOPE", "line": 2.5, "main_line": 3.0}),
    ]
    for name, sport, kw in directions:
        out.append(case(f"l95_reject_dir_{name}", "direction", sport=sport,
                        count=1, notes=f"direction {name}", **kw))
    return out


def write_cases(path=CSV_FILE):
    cases = build_synthetic_cases()
    with Path(path).open("w", encoding="utf-8", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=CSV_COLUMNS, lineterminator="\n")
        wr.writeheader()
        for c in cases:
            res = validate_case(c)
            l0 = c["legs"][0] if c.get("legs") else {}
            wr.writerow({
                "case_id": c["case_id"], "group": c["group"],
                "expected_status": "PAPER_PASS" if c["group"] == "pass" else "PAPER_REJECT",
                "status": res["status"], "reasons": "|".join(res["reasons"]),
                "sport": c["sport"], "date": c["date"], "platform": c["platform"],
                "stake_dollars": c["stake_dollars"],
                "protected_picks": c["protected_picks"],
                "leg_count": len(c["legs"]), "lean": l0.get("lean", ""),
                "side": l0.get("side", ""), "line": l0.get("line", ""),
                "main_line": l0.get("main_line", ""),
                "model_prob": l0.get("model_prob", ""), "ask": l0.get("ask", ""),
                "ticker": l0.get("ticker", ""), "notes": c.get("notes", ""),
            })
    return len(cases)


if __name__ == "__main__":
    if "--write-cases" in sys.argv:
        print(f"wrote {CSV_FILE} rows={write_cases()}")
    else:
        for c in build_synthetic_cases():
            r = validate_case(c)
            print(c["case_id"], r["status"], "|".join(r["reasons"]))
