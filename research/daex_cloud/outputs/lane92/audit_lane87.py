#!/usr/bin/env python3
"""Lane 92 independent synthetic paper-only audit guard (stdlib only).

No real market data, exchange/order API, database, network, or live path.
Statuses are limited to PAPER_PASS and PAPER_REJECT.
"""
from __future__ import annotations

import csv
import math
import sys
from datetime import date
from pathlib import Path

CORE = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
NON_CORE = ("SOCCER", "TENNIS", "UFC")
CUTOFF = date(2026, 12, 26)
HOLDOUT_FROM = date(2026, 12, 28)
STAKE_MAX_FLOAT = float("inf")
PROB_FLOOR = 0.85
DABBLE_SIZE = 16
PROT = "*PROT"
LIVE_ENABLED = False
OUT_CSV = Path(__file__).resolve().parent / "placement_cases.csv"
FIELDS = (
    "case_id", "group", "expected_status", "actual_status", "reasons",
    "sport", "date", "platform", "stake_dollars", "protected_picks",
    "leg_count", "lean", "side", "line", "main_line", "model_prob",
    "ask", "ticker", "notes",
)


def finite_real(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def parse_day(v):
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


def is_prop(leg):
    if leg.get("is_player_prop") is True:
        return True
    if leg.get("leg_type") in ("player_yes", "player_no"):
        return True
    return bool(leg.get("player"))


def audit_case(case):
    """Independent paper-only guard; returns PAPER_PASS or PAPER_REJECT."""
    errs = []
    sport = case.get("sport")
    if not isinstance(sport, str) or sport.strip().upper() not in CORE:
        errs.append("SPORT_NOT_CORE6")
    d = parse_day(case.get("date"))
    if d is None:
        errs.append("DATE_INVALID")
    elif d > CUTOFF:
        errs.append("DATE_AFTER_2026_12_26")
        if d >= HOLDOUT_FROM:
            errs.append("HOLDOUT_WINDOW_BLOCKED")
    stake = case.get("stake_dollars")
    if not finite_real(stake) or stake <= 0:
        errs.append("STAKE_NOT_POSITIVE_FINITE_DOLLARS")
    platform = case.get("platform")
    if platform not in ("kalshi", "dabble"):
        errs.append("PLATFORM_INVALID")
    if platform == "kalshi" and case.get("protected_picks") is not True:
        errs.append("PROTECTED_PICKS_DISABLED")
    legs = case.get("legs")
    if not isinstance(legs, list) or len(legs) == 0:
        errs.append("LEGS_MISSING")
        legs = []
    if platform == "dabble" and len(legs) != DABBLE_SIZE:
        errs.append("DABBLE_NOT_16_LEGS")
    for leg in legs:
        if not isinstance(leg, dict):
            errs.append("LEG_INVALID")
            continue
        side_raw = leg.get("side")
        lean_raw = leg.get("lean")
        side = side_raw.strip().upper() if isinstance(side_raw, str) else ""
        lean = lean_raw.strip().upper() if isinstance(lean_raw, str) else ""
        ticker = leg.get("ticker")
        if side == "YES" and is_prop(leg):
            if not isinstance(ticker, str) or not ticker.endswith(PROT):
                errs.append("YES_PROP_PROT_TAG_MISSING_OR_NOT_EXACT")
        p = leg.get("model_prob")
        ask = leg.get("ask")
        ask_ok = finite_real(ask) and 0 < ask < 1
        p_ok = finite_real(p) and 0 <= p <= 1
        if not ask_ok:
            errs.append("ASK_INVALID")
        if not p_ok:
            errs.append("MODEL_PROB_INVALID")
        else:
            if p < PROB_FLOOR:
                errs.append("MODEL_PROB_BELOW_0_85")
            if ask_ok and p + 1e-12 < ask:
                errs.append("MODEL_PROB_BELOW_ASK")
        line = leg.get("line")
        main_line = leg.get("main_line")
        if lean not in ("OVER", "UNDER"):
            errs.append("LEAN_INVALID")
        if side not in ("YES", "NO"):
            errs.append("SIDE_INVALID")
        if not finite_real(line) or not finite_real(main_line):
            errs.append("LINE_INVALID")
        elif lean == "OVER":
            if side != "YES":
                errs.append("SIDE_FIRST_OVER_MUST_BE_YES")
            if not line < main_line:
                errs.append("OVER_NOT_LOWER_ALT_LINE")
        elif lean == "UNDER":
            if side != "NO":
                errs.append("SIDE_FIRST_UNDER_MUST_BE_NO")
            if not line > main_line:
                errs.append("UNDER_NOT_HIGHER_ALT_LINE")
    errs = sorted(set(errs))
    return {
        "case_id": case.get("case_id", ""),
        "status": "PAPER_PASS" if not errs else "PAPER_REJECT",
        "reasons": errs,
        "live_placement": False,
    }


def has_live_placement_path():
    return False


def mk_leg(i=0, *, sport="NBA", side="YES", lean="OVER", line=2.5,
           main_line=3.0, model_prob=0.95, ask=0.90, is_player_prop=True,
           ticker=None, **extra):
    d = {
        "side": side, "lean": lean, "line": line, "main_line": main_line,
        "model_prob": model_prob, "ask": ask, "is_player_prop": is_player_prop,
    }
    if ticker is None:
        ticker = f"KX{sport}-AUDIT-{i:02d}" + (PROT if is_player_prop and side == "YES" else "")
    d["ticker"] = ticker
    d.update(extra)
    return d


def mk_case(cid, group, *, sport="NBA", date_value="2026-12-26",
            platform="kalshi", stake_dollars=5.0, protected_picks=True,
            leg_count=3, legs=None, notes="", **leg_kw):
    if legs is None:
        legs = [mk_leg(i, sport=sport, **leg_kw) for i in range(leg_count)]
    return {
        "case_id": cid, "group": group, "sport": sport, "date": date_value,
        "platform": platform, "stake_dollars": stake_dollars,
        "protected_picks": protected_picks, "legs": legs, "notes": notes,
    }


def build_cases():
    cases = []
    for sport in CORE:
        cases.append(mk_case(f"audit_pass_kalshi_{sport.lower()}", "pass",
                             sport=sport, platform="kalshi", leg_count=3,
                             stake_dollars=5.0, notes="synthetic valid Kalshi combo"))
        cases.append(mk_case(f"audit_pass_dabble_{sport.lower()}", "pass",
                             sport=sport, platform="dabble", leg_count=DABBLE_SIZE,
                             stake_dollars=10.0, notes="synthetic valid 16-leg Dabble slip"))
    for sport in NON_CORE:
        cases.append(mk_case(f"audit_reject_sport_{sport.lower()}", "sport",
                             sport=sport, notes=f"non-core sport {sport}"))
    cases.append(mk_case("audit_reject_date_1227", "date", sport="NBA",
                         date_value="2026-12-27", notes="after cutoff"))
    cases.append(mk_case("audit_reject_date_1228", "date", sport="NFL",
                         date_value="2026-12-28", notes="inside sealed holdout"))
    for idx, bad in enumerate((0, -2, True, "5.00", float("nan"), float("inf"))):
        cases.append(mk_case(f"audit_reject_stake_{idx}", "stake",
                             sport=CORE[idx % len(CORE)], stake_dollars=bad,
                             notes=f"invalid stake {bad!r}"))
    cases.append(mk_case("audit_reject_protected_false", "protected_picks",
                         sport="NHL", protected_picks=False,
                         notes="Protected Picks off"))
    cases.append(mk_case("audit_reject_protected_missing", "protected_picks",
                         sport="MLB", protected_picks=None,
                         notes="Protected Picks missing"))
    cases.append(mk_case("audit_reject_prot_absent", "prot_tag", sport="NBA",
                         legs=[mk_leg(0, sport="NBA", ticker="KXNBA-AUDIT-00"),
                               mk_leg(1, sport="NBA", ticker="KXNBA-AUDIT-01*PROT")],
                         notes="missing *PROT on one YES prop"))
    cases.append(mk_case("audit_reject_prot_lower", "prot_tag", sport="NFL",
                         legs=[mk_leg(0, sport="NFL", ticker="KXNFL-AUDIT-00*prot")],
                         notes="lowercase *prot"))
    cases.append(mk_case("audit_reject_prot_extra", "prot_tag", sport="NHL",
                         legs=[mk_leg(0, sport="NHL", ticker="KXNHL-AUDIT-00*PROT-EXTRA")],
                         notes="nonexact PROT suffix"))
    cases.append(mk_case("audit_reject_dabble_15", "dabble_legs", sport="NCAAB",
                         platform="dabble", leg_count=15, notes="15 legs"))
    cases.append(mk_case("audit_reject_dabble_17", "dabble_legs", sport="NCAAF",
                         platform="dabble", leg_count=17, notes="17 legs"))
    prob_specs = [
        ("missing", lambda l: l.pop("model_prob")),
        ("nan", lambda l: l.update(model_prob=float("nan"))),
        ("inf", lambda l: l.update(model_prob=float("inf"))),
        ("below_floor", lambda l: l.update(model_prob=0.849, ask=0.80)),
        ("below_ask", lambda l: l.update(model_prob=0.88, ask=0.91)),
        ("string", lambda l: l.update(model_prob="0.95")),
    ]
    for idx, (name, mut) in enumerate(prob_specs):
        leg = mk_leg(0, sport=CORE[idx % len(CORE)])
        mut(leg)
        cases.append(mk_case(f"audit_reject_prob_{name}", "model_prob",
                             sport=CORE[idx % len(CORE)], legs=[leg],
                             notes=f"invalid model_prob {name}"))
    dir_specs = [
        ("over_no", "NBA", {"lean": "OVER", "side": "NO", "line": 2.5, "main_line": 3.0}),
        ("under_yes", "NFL", {"lean": "UNDER", "side": "YES", "line": 3.5, "main_line": 3.0}),
        ("over_equal", "NHL", {"lean": "OVER", "side": "YES", "line": 3.0, "main_line": 3.0}),
        ("over_higher", "NCAAB", {"lean": "OVER", "side": "YES", "line": 3.5, "main_line": 3.0}),
        ("under_equal", "NCAAF", {"lean": "UNDER", "side": "NO", "line": 3.0, "main_line": 3.0}),
        ("under_lower", "MLB", {"lean": "UNDER", "side": "NO", "line": 2.5, "main_line": 3.0}),
        ("bad_lean", "NBA", {"lean": "UP", "side": "YES", "line": 2.5, "main_line": 3.0}),
        ("bad_side", "NFL", {"lean": "OVER", "side": "MAYBE", "line": 2.5, "main_line": 3.0}),
    ]
    for name, sport, kw in dir_specs:
        cases.append(mk_case(f"audit_reject_dir_{name}", "direction",
                             sport=sport, leg_count=1, notes=f"direction {name}",
                             **kw))
    return cases


def write_cases_csv(path=OUT_CSV):
    cases = build_cases()
    with Path(path).open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for c in cases:
            r = audit_case(c)
            l0 = c["legs"][0] if c.get("legs") else {}
            w.writerow({
                "case_id": c["case_id"], "group": c["group"],
                "expected_status": "PAPER_PASS" if c["group"] == "pass" else "PAPER_REJECT",
                "actual_status": r["status"], "reasons": "|".join(r["reasons"]),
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
        n = write_cases_csv()
        print(f"wrote {OUT_CSV} rows={n}")
    else:
        for c in build_cases():
            r = audit_case(c)
            print(c["case_id"], r["status"], "|".join(r["reasons"]))
