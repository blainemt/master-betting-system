#!/usr/bin/env python3
"""CLA-171 prototype: Kalshi combo eligibility lint + *PROT twin anchor (shadow only).

NOT EXECUTED in the authoring run (the runner refuses python3). First test:
    python3 cla171_combo_eligibility.py --selftest      # must print "selftest ok"

Research prototype. It reads nothing from a database, places nothing, sends no RFQ.
Inputs are plain dicts; the caller supplies quotes it already holds.

Leg dict (minimum):  {"ticker": str, "side": "yes"|"no", "ask": float, "bid": float|None}
Twin quote (optional, same second as the leg quote): {"ask": float, "bid": float, "age_s": float}
"""
from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Mapping, Optional

CORE_PREFIX = (("KXNCAAMB", "ncaab"), ("KXNCAAWB", "wcbb"), ("KXNCAAF", "ncaaf"), ("KXNBA", "nba"),
               ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb"))
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# GB-145 series table, Dec 26 2026 5:00 PM PT (series_table.json, yes_only != "").
YES_ONLY_SERIES = {"KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE", "KXNCAAWBGAME", "KXNCAAMB1H",
                   "KXNCAAF", "KXNCAAFFINALIST", "KXNCAAFSF"}
# Sports with a listed *PROT family on that date. NHL, NCAAF, NCAAB: none.
PROT_SPORTS = {"nba", "nfl"}

PROT_ASK_DEEP = 0.96       # PROT ask at or above this counted as 90%+ without a twin quote
ANCHOR_FLOOR = 0.90        # floor applied to the anchor probability
PROT_FALLBACK_PREMIUM = 0.03   # used only when no twin quote exists (shadow label, never a pass)
TWIN_MAX_AGE_S = 120.0
TWIN_MAX_WIDTH = 0.05      # CLA-125: asks on wide quotes overstate hits


def series_of(ticker: str) -> str:
    return ticker.split("-")[0].upper()


def sport_of(series: str) -> str:
    for prefix, sport in CORE_PREFIX:
        if series.startswith(prefix):
            return sport
    return "other"


def family_of(series: str) -> str:
    s = series[2:] if series.startswith("KX") else series
    for prefix in ("NCAAMB", "NCAAWB", "NCAAF", "NBA", "NFL", "NHL", "MLB"):
        if s.startswith(prefix):
            s = s[len(prefix):]
            break
    return s.replace("PROT", "")


def kind_of(family: str) -> str:
    if "TOTAL" in family:
        return "total"
    if "SPREAD" in family or "WINMARGIN" in family:
        return "spread"
    if family in ("GAME", "1H", "1Q", "1P"):
        return "ml"
    return "prop"


def elig_class(ticker: str, side: str) -> str:
    """A_PROT_YES, B_STD_YES, C_NO_CEIL, D_TOT_YES, E_TOT_NO, F_SPR_YES, G_SPR_NO, H_ML_YES, I_ML_NO."""
    series = series_of(ticker)
    prot = series.endswith("PROT")
    kind = kind_of(family_of(series))
    yes = side.lower() == "yes"
    if kind == "prop":
        if yes:
            return "A_PROT_YES" if prot else "B_STD_YES"
        return "C_NO_CEIL"
    if kind == "total":
        return "D_TOT_YES" if yes else "E_TOT_NO"
    if kind == "spread":
        return "F_SPR_YES" if yes else "G_SPR_NO"
    return "H_ML_YES" if yes else "I_ML_NO"


def struct_check(ticker: str, side: str, *, open_series: Optional[set] = None,
                 ncaab_allowed_on_kalshi: bool = False) -> Dict[str, Any]:
    """Structural lint. BLOCK = cannot or must not go into the combo. WARN = allowed but dominated."""
    series = series_of(ticker)
    sport = sport_of(series)
    cls = elig_class(ticker, side)
    prot = series.endswith("PROT")
    reasons: List[str] = []
    status = "PASS"

    def block(r: str) -> None:
        nonlocal status
        status = "BLOCK"
        reasons.append(r)

    if sport not in CORE_SPORTS:
        block("non_core_sport")
    if sport == "ncaab" and not ncaab_allowed_on_kalshi:
        block("ncaab_on_kalshi")            # prebet_audit.zero_ncaab_on_kalshi (CoS-037)
    if open_series is not None and series not in open_series:
        block("series_not_in_collection")   # e.g. every MLB series in the off-season
    if side.lower() == "no" and series in YES_ONLY_SERIES:
        block("no_side_on_yes_only_event")
    if cls == "B_STD_YES":
        if sport in PROT_SPORTS:
            block("yes_prop_not_prot:route_to_twin")
        else:
            block("yes_prop_no_prot_series:" + sport)   # NHL: use the NO side or another leg
    if prot and side.lower() == "no":
        if status == "PASS":
            status = "WARN"
        reasons.append("no_side_on_prot_series:use_standard_series")
    return {"status": status, "reasons": reasons, "series": series, "sport": sport,
            "elig_class": cls, "is_prot": prot}


def twin_ticker(ticker: str) -> Optional[str]:
    """Standard twin of a *PROT ticker (KXNBAREBPROT-... -> KXNBAREB-...)."""
    parts = ticker.split("-")
    if not parts[0].upper().endswith("PROT"):
        return None
    parts[0] = parts[0][:-4]
    return "-".join(parts)


def prot_anchor(leg: Mapping[str, Any], twin: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """Probability anchor for a leg. For *PROT YES the anchor is the standard twin's mid."""
    ask = float(leg["ask"])
    bid = leg.get("bid")
    cls = elig_class(leg["ticker"], leg["side"])
    out: Dict[str, Any] = {"floor90_ask": ask >= ANCHOR_FLOOR, "prot_premium": None}
    if cls != "A_PROT_YES":
        mid = (ask + float(bid)) / 2.0 if bid is not None else None
        out.update(p_anchor=mid if mid is not None else ask - 0.01,
                   p_anchor_source="own_mid" if mid is not None else "own_ask_minus_1c")
        out["floor90_anchor"] = out["p_anchor"] >= ANCHOR_FLOOR
        return out
    ok_twin = (twin is not None and twin.get("ask") is not None and twin.get("bid") is not None
               and float(twin["ask"]) - float(twin["bid"]) <= TWIN_MAX_WIDTH + 1e-9
               and float(twin.get("age_s", 0.0)) <= TWIN_MAX_AGE_S)
    if ok_twin:
        tmid = (float(twin["ask"]) + float(twin["bid"])) / 2.0
        out.update(p_anchor=tmid, p_anchor_source="twin_mid", prot_premium=round(ask - tmid, 4))
        out["floor90_anchor"] = (tmid >= ANCHOR_FLOOR) or (ask >= PROT_ASK_DEEP)
    else:
        out.update(p_anchor=ask - PROT_FALLBACK_PREMIUM, p_anchor_source="prot_ask_minus_3c")
        out["floor90_anchor"] = ask >= PROT_ASK_DEEP     # no twin: only the deep band passes
    return out


def shadow_row(leg: Mapping[str, Any], twin: Optional[Mapping[str, Any]], *, ts_utc: str,
               slate_date: str, ticket_tag: str, leg_index: int,
               open_series: Optional[set] = None) -> Dict[str, Any]:
    sc = struct_check(leg["ticker"], leg["side"], open_series=open_series)
    an = prot_anchor(leg, twin)
    return {
        "v": 1, "ts_utc": ts_utc, "slate_date": slate_date, "ticket_tag": ticket_tag,
        "leg_index": leg_index, "ticker": leg["ticker"], "side": leg["side"],
        "series": sc["series"], "sport": sc["sport"], "elig_class": sc["elig_class"],
        "is_prot": sc["is_prot"], "struct_status": sc["status"], "struct_reasons": sc["reasons"],
        "ask": leg["ask"], "bid": leg.get("bid"),
        "twin_ticker": twin_ticker(leg["ticker"]),
        "twin_ask": (twin or {}).get("ask"), "twin_bid": (twin or {}).get("bid"),
        "twin_age_s": (twin or {}).get("age_s"),
        "prot_premium": an["prot_premium"], "p_anchor": round(an["p_anchor"], 4),
        "p_anchor_source": an["p_anchor_source"],
        "floor90_ask": an["floor90_ask"], "floor90_anchor": an["floor90_anchor"],
        "would_drop_from_90_set": bool(an["floor90_ask"] and not an["floor90_anchor"]),
        "outcome": None, "graded_at": None,
    }


def _selftest() -> None:
    assert elig_class("KXNBAREBPROT-26DEC26DETCHI-DETATHOMPSON9-4", "yes") == "A_PROT_YES"
    assert elig_class("KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4", "yes") == "B_STD_YES"
    assert elig_class("KXNHLGOAL-26DEC26PITCAR-PITX-1", "no") == "C_NO_CEIL"
    assert elig_class("KXNHLTOTAL-26DEC26PITCAR-9", "no") == "E_TOT_NO"
    assert elig_class("KXNCAAFSPREAD-26DEC26MINNUCF-MINN17", "no") == "G_SPR_NO"
    assert elig_class("KXNBA1H-26DEC26DETCHI-DET", "yes") == "H_ML_YES"
    assert struct_check("KXNBAGAME-26DEC26DETCHI-DET", "no")["status"] == "BLOCK"
    assert struct_check("KXNHLPTS-26DEC26PITCAR-PITX-1", "yes")["reasons"] == ["yes_prop_no_prot_series:nhl"]
    assert struct_check("KXNBAPTS-26DEC26DETCHI-DETX-10", "yes")["reasons"] == ["yes_prop_not_prot:route_to_twin"]
    assert struct_check("KXNBAREBPROT-26DEC26DETCHI-DETX-8", "no")["status"] == "WARN"
    assert struct_check("KXNCAAMBTOTAL-26DEC26AAABBB-140", "no")["status"] == "BLOCK"
    assert struct_check("KXEPLTOTAL-26DEC27CRYARS-5", "no")["status"] == "BLOCK"
    assert twin_ticker("KXNBAREBPROT-26DEC26DETCHI-DETX-4") == "KXNBAREB-26DEC26DETCHI-DETX-4"
    weak = prot_anchor({"ticker": "KXNBAPTSPROT-26DEC26DETCHI-DETX-10", "side": "yes", "ask": 0.92, "bid": 0.90},
                       {"ask": 0.89, "bid": 0.87, "age_s": 5})
    assert weak["floor90_ask"] and not weak["floor90_anchor"] and abs(weak["prot_premium"] - 0.04) < 1e-9
    deep = prot_anchor({"ticker": "KXNBAREBPROT-26DEC26DETCHI-DETX-2", "side": "yes", "ask": 0.97, "bid": 0.95}, None)
    assert deep["floor90_anchor"] and deep["p_anchor_source"] == "prot_ask_minus_3c"
    row = shadow_row({"ticker": "KXNBAPTSPROT-26DEC26DETCHI-DETX-10", "side": "yes", "ask": 0.92, "bid": 0.90},
                     {"ask": 0.89, "bid": 0.87, "age_s": 5}, ts_utc="2026-12-27T00:00:00Z",
                     slate_date="2026-12-26", ticket_tag="T", leg_index=0)
    assert row["would_drop_from_90_set"] is True
    json.dumps(row)
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        print(__doc__)
