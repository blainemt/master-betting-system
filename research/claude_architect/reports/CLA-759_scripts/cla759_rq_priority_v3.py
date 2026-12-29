"""CLA-759 cross-sport re-quote priority v3 (shadow only).

Port of stage_rq759_v3.jq. NOT EXECUTED in the authoring session (python3 needed
approval); test_cla759_rq_priority_v3.py asserts parity with fixtures759_expected.jsonl.

Research/shadow only: never imported by the placer, prewarm or any live path.
Prices are compared in cents. Mids may be half-cents (e.g. 95.5), so the *PROT
mid rule uses >= 95.9 to keep an exact 96 and reject 95.5 without float traps.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Mapping, Optional

SCHEMA = "cla759.rq_priority.v3"
CORE_SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")
PROT_MID_MIN_C = 95.9      # *PROT YES: mid >= 96c
PROT_WIDTH_MAX_C = 4       # *PROT YES: width <= 4c (also the class-relative WIDE cap)
STD_WIDTH_MAX_C = 3        # every other class: WIDE when width > 3c (CLA-712)
EARLY_H = 12.0             # EARLY_SCREEN when lead at screen >= 12 h (not NCAAF)
PROT_LATE_H = 3.0          # PROT_LATE_WINDOW when *PROT YES lead < 3 h


def series_of(ticker: str) -> str:
    return ticker.split("-")[0]


def is_prot_series(ticker: str) -> bool:
    """*PROT is decided by the series suffix only (CLA-712 Protas finding)."""
    return series_of(ticker).endswith("PROT")


def leg_class(kind: str, side: str, is_prot: bool) -> str:
    if kind in ("prot_prop", "player_prop"):
        if side == "yes":
            return "prot_yes" if is_prot else "prop_yes_std"
        return "prop_no"
    if "total" in kind:
        return "total_" + side
    return "line_" + side


def scope_block(sport: str, cls: str) -> Optional[str]:
    if sport not in CORE_SPORTS:
        return "G8_SCOPE"
    if sport == "NCAAB":
        return "G8_NCAAB"
    if cls == "prop_yes_std":
        return "G9_YES_NOT_PROT"
    if cls == "prop_no":
        return "G10_NO_CEILING"
    return None


def rq_priority_v3(row: Mapping[str, Any]) -> Dict[str, Any]:
    """row fields: k ("TICKER:side"), sp, kind, m0 (mid cents), w0 (width cents),
    lead0_h (hours from screen to verified start); optional case, vanish, dmid, w1, m1."""
    ticker, side = str(row["k"]).split(":")[0], str(row["k"]).split(":")[1]
    ser = series_of(ticker)
    isp = ser.endswith("PROT")
    cls = leg_class(str(row["kind"]), side, isp)
    wcap = PROT_WIDTH_MAX_C if cls == "prot_yes" else STD_WIDTH_MAX_C
    sport = str(row["sp"]).upper()
    m0, w0, lead = float(row["m0"]), float(row["w0"]), float(row["lead0_h"])
    scope = scope_block(sport, cls)
    prot_ok = (m0 >= PROT_MID_MIN_C and wcap >= w0) if cls == "prot_yes" else True
    flags: List[str] = []
    if w0 > wcap:
        flags.append("WIDE_CLASS")
    if lead >= EARLY_H and sport != "NCAAF":
        flags.append("EARLY_SCREEN")
    if cls == "prot_yes" and PROT_LATE_H > lead:
        flags.append("PROT_LATE_WINDOW")
    if scope is not None:
        hint = "BLOCK_SCOPE"
    elif (not prot_ok) and w0 > wcap and lead >= PROT_LATE_H:
        hint = "WAIT_TIGHTEN"
    elif not prot_ok:
        hint = "DROP_PROT_RULE"
    elif flags:
        hint = "REQUOTE_FIRST"
    else:
        hint = "OK"
    return {
        "schema": SCHEMA,
        "case": row.get("case"),
        "leg": row["k"],
        "sport": sport,
        "series": ser,
        "is_prot": isp,
        "leg_class": cls,
        "mid_c": row["m0"],
        "width_c": row["w0"],
        "lead_h": round(lead * 100) / 100,
        "scope_block": scope,
        "prot_rule_ok": prot_ok,
        "flags": flags,
        "rq_priority": len(flags),
        "hint": hint,
        "x_vanish": row.get("vanish"),
        "x_dmid": row.get("dmid"),
        "x_w1": row.get("w1"),
        "x_m1": row.get("m1"),
    }


def run_file(path_in: str, path_out: str) -> int:
    n = 0
    with open(path_in) as fi, open(path_out, "w") as fo:
        for line in fi:
            if line.strip():
                fo.write(json.dumps(rq_priority_v3(json.loads(line))) + "\n")
                n += 1
    return n
