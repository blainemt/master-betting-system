#!/usr/bin/env python3
"""CLA-264 series tight-liquidity prototype, Python port v1.1 (CLA-303 desk-check copy).

NOT EXECUTED. The research runner refuses python3, so this file was corrected by reading it
against the executed jq reference (CLA-264_scripts/cla264_stages.jq and its README). Each
change against CLA-264_scripts/cla264_series_tight.py carries a "fix D<n>" comment; the
defect table is in port_deskcheck.md beside this file. Rule version is unchanged (cla264-v1):
no threshold or rule was altered.

Read-only by design: reads JSON/JSONL files and writes JSON/JSONL shadow files. It never
opens a database, never calls an exchange, never creates an order or an RFQ.

Usage (one command per call, from the repository root):
    python3 cla264_series_tight_v1_1.py --selftest
    python3 cla264_series_tight_v1_1.py build --quotes stage_a_quotes_2026-12-27.jsonl \
        --monitor series_monitor_asof_2026-12-27.json --asof 2026-12-27T08:15:00 \
        --out shadow_series_tight_2026-12-27.jsonl
    python3 cla264_series_tight_v1_1.py monitor --panel panel_cls.jsonl --slate 2026-12-27 --out m.json
    python3 cla264_series_tight_v1_1.py table --shadow shadow_series_tight_2026-12-27.jsonl --out t.json
    python3 cla264_series_tight_v1_1.py picks --shadow shadow_series_tight_2026-12-27.jsonl --out p.json
"""
from __future__ import annotations

import argparse
import calendar
import json
import math
import os
import re
import sys
import time
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Mapping, Optional

RULE_VERSION = "cla264-v1"
SCHEMA = "cla264.series_tight.v1"
MONITOR_SCHEMA = "cla264.series_monitor.v1"
PICKS_SCHEMA = "cla264.picks_shadow.v1"

# fix D5: the comparison constants are the jq literals themselves, not 0.80 - 1e-4 and so on.
# The v1 expressions can differ from the literals in the last bit; whole-cent prices never
# land there, so this is cosmetic, but it makes the comparisons identical by construction.
BAND_LO_CMP, BAND_HI_CMP = 0.7999, 0.9801   # ask band 80c to 98c
EMPTY_BID_CMP = 0.2999                      # bid below 30c is an empty book
PROT_90_CMP = 0.8999                        # Protected YES asked under 90c
PROT_FLOOR_CMP = 0.9599                     # Protected YES asked under 96c
T85_CMP, T90_CMP, T95_CMP = 0.8499, 0.8999, 0.9499   # table floors
MIN_SIZE = 5                        # contracts displayed at the ask
WIDE_BACKED_C, WIDE_C = 8, 5        # width classes, cents
AT_START_MIN = 5.0                  # minutes to the start
PROT_OFF_90_95, PROT_OFF_80_89 = 0.068, 0.046
MON_MIN_LEGS, MON_MIN_DATES, MON_Z, MON_GAP = 300, 5, 2.0, 0.03

PROT_STATS = (
    "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBAPRA", "KXNBASTL", "KXNBABLK",
    "KXNBASTOCK", "KXNBA2D", "KXNBA3D", "KXNFLPASSYDS", "KXNFLPASSTDS", "KXNFLPASSINT",
    "KXNFLREC", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLRRYDS", "KXNFLTD",
)
YES_ONLY = ("KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE")
_PERIOD = re.compile(r"(1H|1Q|1P)(SPREAD|TOTAL)")
PICK_LEG_FIELDS = ("ticker", "side", "player", "market", "threshold", "ask", "bid", "p_use",
                   "cal_p", "model_p", "game_key", "start_ts", "injury")


def jq_round(x: float) -> float:
    """jq rounds half away from zero (C round); Python's round() does not."""
    # fix D6: floor(abs(x) + 0.5) is wrong for 0.49999999999999994 (the addition rounds up to 1.0)
    # and for odd integers above 2**52. Taking the fraction first is exact.
    a = abs(x)
    r = math.floor(a)
    if a - r >= 0.5:
        r += 1
    return math.copysign(float(r), x)


def r4(x: float) -> float:
    return jq_round(x * 10000) / 10000


def _add(values: Iterable[float]) -> float:
    """Left-to-right float addition, the way jq `add` does it."""
    # fix D7: built-in sum() uses compensated summation on Python 3.12 and later, so it can differ
    # from jq in the last bits; a mean that sits on a rounding boundary then rounds the other way.
    acc = 0.0
    for v in values:
        acc = acc + v
    return acc


def _order(keys: Iterable[Any]) -> List[Any]:
    """Cluster keys in jq group_by order for the usual cases (null first, then strings)."""
    return sorted(keys, key=lambda k: (k is not None, str(k)))


def sport_of(series: str) -> str:
    for prefix, sport in (("KXNBA", "nba"), ("KXNHL", "nhl"), ("KXNFL", "nfl"), ("KXNCAAF", "ncaaf"),
                          ("KXNCAAMB", "ncaab"), ("KXNCAAB", "ncaab"), ("KXMLB", "mlb")):
        if series.startswith(prefix):
            return sport
    return "other"


def family_of(series: str) -> str:
    if series.endswith("PROT"):
        return "PROT_PROP"
    if "TEAMTOTAL" in series:
        return "TEAM_TOTAL"
    if _PERIOD.search(series):
        return "PERIOD_LINE"
    if "TOTAL" in series:
        return "TOTAL"
    if "SPREAD" in series or "WINMARGIN" in series:
        return "SPREAD"
    if series.endswith(("GAME", "1H", "1Q", "1P", "RACE")):
        return "MONEYLINE"
    if "FIRSTGOAL" in series or "FIRSTTD" in series or "FIRSTBASKET" in series:
        return "FIRST_SCORER"
    return "PLAYER_PROP"


def classify(row: Mapping[str, Any]) -> Dict[str, Any]:
    """One market side in, one shadow row out. ask/bid are for the selected side, in dollars."""
    ticker, side = row["ticker"], row.get("side")
    tk = ticker.split("-")
    se = tk[0]
    # fix D4: jq gives game_key null for a ticker with no second part; v1 gave "".
    game = tk[1] if len(tk) > 1 else None
    third = tk[2] if len(tk) > 2 else ""
    sp, fam = sport_of(se), family_of(se)
    isprop = fam in ("PLAYER_PROP", "PROT_PROP", "FIRST_SCORER")
    ask, bid = row.get("ask"), row.get("bid")
    size, lead, state = row.get("ask_size"), row.get("lead_min"), row.get("game_state")
    model_p = row.get("model_p")
    two = ask is not None and bid is not None and bid > 0
    w = int(jq_round((ask - bid) * 100)) if two else None
    mid = r4((ask + bid) / 2) if two else None

    if sp == "other":
        qc = "NOT_CORE_SPORT"
    elif ask is None:
        qc = "NO_ASK"
    elif not two:
        qc = "NO_BID"
    elif state in ("live", "final") or (lead is not None and lead < AT_START_MIN):
        qc = "IN_PLAY_OR_AT_START"
    elif ask < BAND_LO_CMP or ask > BAND_HI_CMP:
        qc = "OUT_OF_BAND"
    elif size is not None and size < MIN_SIZE:
        qc = "THIN"
    elif bid < EMPTY_BID_CMP:
        qc = "EMPTY_BOOK"
    elif w >= WIDE_BACKED_C:
        qc = "WIDE_BID_BACKED"
    elif w >= WIDE_C:
        qc = "WIDE_5_7C"
    else:
        qc = "TIGHT"

    if qc in ("NOT_CORE_SPORT", "NO_ASK", "NO_BID"):
        p0 = None
    elif qc == "EMPTY_BOOK" and model_p is not None:
        p0 = min(mid, model_p)
    else:
        p0 = mid
    prot_yes = fam == "PROT_PROP" and side == "yes"
    if p0 is None:
        p = None
    elif prot_yes and ask < PROT_90_CMP:
        p = min(p0, r4(ask - PROT_OFF_80_89))
    elif prot_yes and ask < PROT_FLOOR_CMP:
        p = min(p0, r4(ask - PROT_OFF_90_95))
    else:
        p = p0
    src = None if p is None else ("prot_band_offset" if p != p0 else ("min_mid_model" if p != mid else "mid"))

    blocks: List[str] = []
    if qc != "TIGHT":
        blocks.append("quote_" + qc.lower())
    if sp == "ncaab":
        blocks.append("ncaab_excluded_from_kalshi_parlays")
    if side == "no" and se in YES_ONLY:
        blocks.append("yes_only_event")
    if side == "yes" and fam in ("PLAYER_PROP", "FIRST_SCORER"):
        blocks.append("yes_prop_use_prot_twin" if se in PROT_STATS else "yes_prop_no_prot_series")
    shadow = ["prot_yes_below_96c"] if (prot_yes and ask is not None and ask < PROT_FLOOR_CMP) else []

    if qc == "TIGHT":
        audit = "PASS"
    elif qc in ("WIDE_5_7C", "WIDE_BID_BACKED", "THIN", "OUT_OF_BAND"):
        audit = "WARN"
    else:
        audit = "FAIL"

    return {
        "schema": SCHEMA, "rule_version": RULE_VERSION, "ticker": ticker, "side": side,
        "series": se, "sport": sp, "family": fam, "game_key": game,
        "entity_key": (game or "") + "|" + (third if isprop else fam),
        # fix D4: jq string + null leaves the string; v1 wrote the text "None" for a missing side.
        "ladder_key": "-".join(tk[0:3] if isprop else tk[0:2]) + ":" + (side or ""),
        "ask": ask, "bid": bid, "ask_size": size, "width_c": w, "mid": mid,
        "model_p": model_p, "cal_p": row.get("cal_p"), "lead_min": lead,
        "quote_class": qc, "p_use": p, "p_source": src, "audit": audit,
        "kalshi_parlay_ok": not blocks,
        "kalshi_parlay_ok_shadow": (not blocks) and (not shadow),
        "dabble_ref_ok": qc == "TIGHT" and fam == "PLAYER_PROP",
        "blocks": blocks, "shadow_flags": shadow,
        "prot_twin_ticker": (se + "PROT" + ticker[len(se):])
        if (side == "yes" and fam == "PLAYER_PROP" and se in PROT_STATS) else None,
        "std_twin_ticker": (se[:-4] + ticker[len(se):]) if fam == "PROT_PROP" else None,
    }


def classify_panel_row(r: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """fix D10: port of the README Stage B panel pass (writes panel_cls.jsonl). Input is a graded
    tracker leg {l, se, sd, sp, d, g, a, b, c, y, lead?}; rows with no ask are dropped (None).
    The panel cannot trigger the sport, size or start checks, so the class rule is the short one."""
    a, b = r.get("a"), r.get("b")
    if a is None:
        return None
    tk = r["l"].split(":")[0].split("-")
    two = b is not None and b > 0
    w = int(jq_round((a - b) * 100)) if two else None
    mid = r4((a + b) / 2) if two else None
    if not two:
        qc = "NO_BID"
    elif a < BAND_LO_CMP or a > BAND_HI_CMP:
        qc = "OUT_OF_BAND"
    elif b < EMPTY_BID_CMP:
        qc = "EMPTY_BOOK"
    elif w >= WIDE_BACKED_C:
        qc = "WIDE_BID_BACKED"
    elif w >= WIDE_C:
        qc = "WIDE_5_7C"
    else:
        qc = "TIGHT"
    game = tk[1] if len(tk) > 1 else ""
    third = tk[2] if len(tk) > 2 else ""
    return {"l": r["l"], "se": r.get("se"), "sd": r.get("sd"), "sp": r.get("sp"), "d": r.get("d"),
            "g": r.get("g"), "a": a, "b": b, "c": r.get("c"), "y": r.get("y"), "qc": qc, "w": w,
            "mid": mid, "p": mid, "ent": game + "|" + third, "lead": r.get("lead")}


def kalshi_market_to_sides(m: Mapping[str, Any], lead_min: Optional[float] = None) -> List[Dict[str, Any]]:
    """Raw Kalshi market JSON to a YES row and a NO row. The NO ask is filled by the YES bid size.
    No jq definition of this adapter was saved; it follows the README prose for pass V8."""
    def f(key: str) -> Optional[float]:
        v = m.get(key)
        return None if v in (None, "") else float(v)
    # fix D9 (hardening, no jq reference): "open" is treated like "active". The Dec 26 snapshot
    # holds only "active" (2,115) and "finalized" (1); any other status still fails closed.
    state = None if m.get("status", "active") in ("active", "open") else "final"
    base = {"ticker": m["ticker"], "lead_min": lead_min, "game_state": state}
    return [
        dict(base, side="yes", ask=f("yes_ask_dollars"), bid=f("yes_bid_dollars"), ask_size=f("yes_ask_size_fp")),
        dict(base, side="no", ask=f("no_ask_dollars"), bid=f("no_bid_dollars"), ask_size=f("yes_bid_size_fp")),
    ]


def stage_a_asof(log_rows: Iterable[Mapping[str, Any]], slate_date: str, asof: str) -> List[Dict[str, Any]]:
    """Last tracker quote per leg at or before `asof` and before the start. Times are Pacific
    wall-clock strings 'YYYY-MM-DDTHH:MM:SS'; a later row wins a tie on the timestamp."""
    best: Dict[str, Dict[str, Any]] = {}
    count: Dict[str, int] = defaultdict(int)
    first: Dict[str, str] = {}
    keep = ("leg", "ticker", "side", "sport", "market", "player", "team", "threshold", "event",
            "game_id", "teams", "ask", "bid", "model_p", "cal_p", "injury")
    for r in log_rows:
        if r.get("leg") is None or r.get("ask") is None or not r.get("tip") or not r.get("logged_at"):
            continue
        tip, t = r["tip"][:19], r["logged_at"][:19]
        if tip[:10] != slate_date or not (t <= asof and t < tip):
            continue
        leg = r["leg"]
        count[leg] += 1
        first[leg] = min(first.get(leg, t), t)
        if leg not in best or t >= best[leg]["t"]:
            best[leg] = dict({k: r.get(k) for k in keep}, tip=tip, t=t)
    return [dict(best[k], nq=count[k], first_t=first[k]) for k in sorted(best)]


def monitor_cells(rows: Iterable[Mapping[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """rows: graded TIGHT legs from strictly earlier dates, with d, se, sd, mid, y."""
    cells: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        cells[r["se"] + "|" + r["sd"]].append(r)
    out: Dict[str, Dict[str, Any]] = {}
    for cell in sorted(cells):
        rs = cells[cell]
        n = len(rs)
        gap = _add(r["y"] - r["mid"] for r in rs) / n          # fix D7
        by_date: Dict[str, float] = defaultdict(float)
        for r in rs:
            by_date[r["d"]] += r["y"] - r["mid"] - gap
        dates = len(by_date)
        # fix D7: squares are added in date order, as jq group_by(.d) does.
        ssq = _add(by_date[d] * by_date[d] for d in _order(by_date))
        se = math.sqrt((dates / (dates - 1)) * ssq) / n if dates > 1 else None
        if n < MON_MIN_LEGS or dates < MON_MIN_DATES or not se:
            status = "INSUFFICIENT"
        elif gap / se <= -MON_Z and gap <= -MON_GAP:
            status = "WATCH_LOW"
        elif gap / se >= MON_Z and gap >= MON_GAP:
            status = "WATCH_HIGH"
        else:
            status = "OK"
        out[cell] = {"n": n, "dates": dates, "hit": r4(_add(r["y"] for r in rs) / n),
                     "mid": r4(_add(r["mid"] for r in rs) / n), "gap": r4(gap),
                     "se": None if se is None else r4(se),
                     "z": None if not se else jq_round(gap / se * 100) / 100, "status": status}
    return out


def monitor_file(panel_rows: Iterable[Mapping[str, Any]], asof_slate: str) -> Dict[str, Any]:
    """fix D10: the series_monitor_asof_<slate>.json object (README Stage C). panel_rows are
    panel_cls.jsonl rows; only TIGHT legs dated before the slate are used."""
    rs = [r for r in panel_rows if r.get("qc") == "TIGHT" and r["d"] < asof_slate]
    return {"schema": MONITOR_SCHEMA, "asof_slate": asof_slate,
            "train_first": min(r["d"] for r in rs) if rs else None,
            "train_last": max(r["d"] for r in rs) if rs else None,
            "rule": {"min_legs": MON_MIN_LEGS, "min_dates": MON_MIN_DATES, "z": 2, "gap": MON_GAP},
            "cells": monitor_cells(rs)}


def pick(rows: Iterable[Mapping[str, Any]], k: int, max_per_game: int, exact: bool) -> Dict[str, Any]:
    """Top-k by p_use, one leg per entity. A leg at its exposure cap blocks its whole entity:
    switch player (or game), never drop to a tighter rung. exact=True returns a slip only when
    exactly k legs were found (Dabble: k=16)."""
    cands = sorted((r for r in rows if r.get("eligible") is True), key=lambda r: (-r["p_use"], r["ticker"]))
    used, blocked = set(), set()
    per_game: Dict[str, int] = defaultdict(int)
    out: List[Mapping[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for x in cands:
        if len(out) >= k:
            break
        ent, game = x["entity_key"], x["game_key"]
        why = None
        if ent in blocked:
            why = "cap_switch_entity"
        elif ent in used:
            why = "entity_already_used"
        elif x.get("at_cap") is True:
            blocked.add(ent)
            why = "exposure_cap"
        elif per_game[game] >= max_per_game:
            why = "game_cap"
        if why:
            skipped.append({"ticker": x["ticker"], "side": x.get("side"), "why": why})
            continue
        used.add(ent)
        per_game[game] += 1
        out.append(x)
    if exact and len(out) != k:
        return {"status": "NO_SLIP", "reason": "eligible_legs_short", "n": len(out), "legs": [], "skipped": skipped}
    return {"status": "OK", "n": len(out), "legs": out, "skipped": skipped}


def _product(values: Iterable[float]) -> Optional[float]:
    vals = list(values)
    if not vals:
        return None
    p = 1.0
    for v in vals:
        p = p * v
    return p


def picks_shadow(rows: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    """fix D10: the picks_shadow_<slate>.json object (README Stage D). Shadow only, no orders.
    The 16-leg list takes rows with dabble_ref_ok, four per game, exactly 16 or NO_SLIP; the
    booster list takes rows with kalshi_parlay_ok, one per game, up to 8. A product is None when
    the list is empty (the jq run never produced an empty list, so its value there is unknown)."""
    rs = list(rows)
    d16 = pick((dict(r, eligible=r.get("dabble_ref_ok")) for r in rs), 16, 4, True)
    k8 = pick((dict(r, eligible=r.get("kalshi_parlay_ok")) for r in rs), 8, 1, False)

    def slim(leg: Mapping[str, Any]) -> Dict[str, Any]:
        return {f: leg.get(f) for f in PICK_LEG_FIELDS}

    return {
        "schema": PICKS_SCHEMA,
        "slate_date": rs[0].get("slate_date") if rs else None,
        "asof_ts": rs[0].get("asof_ts") if rs else None,
        "note": "shadow only, no orders",
        "dabble16_reference": {
            "status": d16["status"], "n": d16["n"],
            "product_p_use": _product(x["p_use"] for x in d16["legs"]),
            "skipped_n": len(d16["skipped"]), "legs": [slim(x) for x in d16["legs"]]},
        "kalshi_no_one_per_game": {
            "status": k8["status"], "n": k8["n"],
            "product_ask": _product(x["ask"] for x in k8["legs"]),
            "product_p_use": _product(x["p_use"] for x in k8["legs"]),
            "skipped_n": len(k8["skipped"]), "legs": [slim(x) for x in k8["legs"]]},
    }


def _epoch(ts: str) -> float:
    # fix D1: jq appends "Z" and does plain UTC arithmetic on the wall-clock strings. v1 used
    # datetime.timestamp(), which reads the string in the machine's local zone; on a box that
    # observes daylight saving, lead_min and quote_age_min move by 60 minutes when the quote and
    # the start straddle a clock change (next: March 14, 2027). timegm matches the jq.
    return float(calendar.timegm(time.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S")))


def build_shadow_rows(quotes: Iterable[Mapping[str, Any]], monitor: Mapping[str, Any], asof: str) -> List[Dict[str, Any]]:
    """Stage B + C: classify stage A quotes and attach timing, tracker context and the monitor cell."""
    now = _epoch(asof)
    cells = monitor.get("cells", {})
    rows = []
    for q in quotes:
        lead = jq_round((_epoch(q["tip"]) - now) / 60 * 10) / 10
        age = jq_round((now - _epoch(q["t"])) / 60 * 10) / 10
        c = classify({"ticker": q["ticker"], "side": q["side"], "ask": q.get("ask"), "bid": q.get("bid"),
                      "model_p": q.get("model_p"), "cal_p": q.get("cal_p"), "lead_min": lead})
        c.update({"slate_date": q["tip"][:10], "asof_ts": asof + "-08:00", "quote_ts": q["t"] + "-08:00",
                  "start_ts": q["tip"] + "-08:00", "quote_age_min": age})
        for key in ("player", "team", "market", "threshold", "event", "game_id", "injury"):
            c[key] = q.get(key)
        c["series_monitor"] = cells.get(c["series"] + "|" + (c["side"] or ""), {"status": "INSUFFICIENT", "n": 0})
        rows.append(c)
    return rows


def _median(values: Iterable[float]) -> Optional[float]:
    xs = sorted(v for v in values if v is not None)
    if not xs:
        return None
    h = len(xs) // 2
    return xs[h] if len(xs) % 2 == 1 else (xs[h - 1] + xs[h]) / 2


def series_table(rows: Iterable[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    by: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        by[r["series"]].append(r)
    out = []
    for se in sorted(by):
        rs = by[se]
        tight = [r for r in rs if r["quote_class"] == "TIGHT"]
        n_cls = lambda c: sum(1 for r in rs if r["quote_class"] == c)  # noqa: E731

        def mon(side: str) -> Optional[str]:
            for r in rs:
                if r.get("side") == side:
                    return (r.get("series_monitor") or {}).get("status")
            return None

        out.append({
            "series": se, "sport": rs[0]["sport"],
            "asof_ts": rs[0].get("asof_ts"),                                       # fix D3
            "legs": len(rs),
            "games": len({r["game_key"] for r in rs}),
            "in_band": sum(1 for r in rs if r["ask"] is not None and BAND_LO_CMP <= r["ask"] <= BAND_HI_CMP),
            "tight80": len(tight),
            "tight85": sum(1 for r in tight if r["ask"] >= T85_CMP),
            "tight90": sum(1 for r in tight if r["ask"] >= T90_CMP),
            "tight95": sum(1 for r in tight if r["ask"] >= T95_CMP),
            "tight_yes": sum(1 for r in tight if r["side"] == "yes"),
            "tight_no": sum(1 for r in tight if r["side"] == "no"),
            "wide_5_7c": n_cls("WIDE_5_7C"), "wide_bid_backed": n_cls("WIDE_BID_BACKED"),
            "empty_book": n_cls("EMPTY_BOOK"), "no_bid": n_cls("NO_BID"), "at_start": n_cls("IN_PLAY_OR_AT_START"),
            "kalshi_parlay_ok": sum(1 for r in rs if r["kalshi_parlay_ok"]),
            "dabble_ref_ok": sum(1 for r in rs if r["dabble_ref_ok"]),
            # fix D3: five fields of the jq table that v1 left out. The README trap applies:
            # the twin count is taken on TIGHT rows only.
            "yes_needing_prot_twin": sum(1 for r in tight if "yes_prop_use_prot_twin" in (r.get("blocks") or [])),
            "mean_p_use_tight": r4(_add(r["p_use"] for r in tight) / len(tight)) if tight else None,   # fix D7
            "median_quote_age_min": _median(r.get("quote_age_min") for r in rs),
            "monitor_no": mon("no"), "monitor_yes": mon("yes"),
        })
    return out


def postmortem(rows: Iterable[Mapping[str, Any]], price: str = "p_use", cluster: str = "slate_date") -> Dict[str, Any]:
    """jq st(f): hit rate, gap to `price`, clustered SE and Brier for graded rows (each needs y)."""
    rs = [r for r in rows if r.get("y") is not None and r.get(price) is not None]
    n = len(rs)
    if n == 0:
        return {"n": 0}
    gap = _add(r["y"] - r[price] for r in rs) / n                                  # fix D7
    by: Dict[Any, float] = defaultdict(float)
    for r in rs:
        by[r.get(cluster)] += r["y"] - r[price] - gap
    d = len(by)
    se = math.sqrt((d / (d - 1)) * _add(by[k] * by[k] for k in _order(by))) / n if d > 1 else None
    return {"n": n, "D": d, "clusters": d,                                         # fix D8: jq names it D
            "hit": r4(_add(r["y"] for r in rs) / n), "p": r4(_add(r[price] for r in rs) / n),
            "gap": r4(gap), "se": None if se is None else r4(se),
            "brier": r4(_add((r["y"] - r[price]) * (r["y"] - r[price]) for r in rs) / n)}


def cdiff(rows: Iterable[Mapping[str, Any]], f: str, g: str, cluster: str = "d") -> Dict[str, Any]:
    """fix D2: jq cdiff(f; g), absent from v1. Paired Brier difference, price field f minus price
    field g, with a standard error clustered on `cluster`. Values are not rounded (as in jq)."""
    n_by: Dict[Any, int] = defaultdict(int)
    s_by: Dict[Any, float] = defaultdict(float)
    for r in rows:
        y = r["y"]
        k = r.get(cluster)
        n_by[k] += 1
        s_by[k] += ((r[f] - y) * (r[f] - y)) - ((r[g] - y) * (r[g] - y))
    keys = _order(n_by)
    big_n = sum(n_by[k] for k in keys)
    if big_n == 0:
        return {"diff": None, "se": None, "D": 0}
    m = _add(s_by[k] for k in keys) / big_n
    d = len(keys)
    se = (math.sqrt((d / (d - 1)) * _add((s_by[k] - m * n_by[k]) * (s_by[k] - m * n_by[k]) for k in keys)) / big_n
          if d > 1 else None)
    return {"diff": m, "se": se, "D": d}


def _read_jsonl(path: str) -> List[Dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _vectors_path() -> str:
    # fix D11: this copy lives in CLA-303_scripts; the vectors stay in CLA-264_scripts.
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (os.path.join(here, "tests", "vectors.json"),
                 os.path.join(here, "..", "CLA-264_scripts", "tests", "vectors.json")):
        if os.path.exists(cand):
            return cand
    raise FileNotFoundError("tests/vectors.json not found beside this file or in ../CLA-264_scripts")


def selftest() -> int:
    with open(_vectors_path(), encoding="utf-8") as fh:
        vectors = json.load(fh)
    bad = []
    for v in vectors:
        got = classify(v["in"])
        bad += [(v["id"], k, want, got.get(k)) for k, want in v["exp"].items() if got.get(k) != want]
    for item in bad:
        print("FAIL", item)
    print("selftest ok (%d vectors)" % len(vectors) if not bad else "selftest failed: %d" % len(bad))
    return 0 if not bad else 1


def _write_json(path: str, obj: Any) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, separators=(",", ":")) + "\n")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    b = sub.add_parser("build", help="classify stage A quotes into a shadow file")
    b.add_argument("--quotes", required=True)
    b.add_argument("--monitor", required=True)
    b.add_argument("--asof", required=True, help="Pacific wall clock, YYYY-MM-DDTHH:MM:SS")
    b.add_argument("--out", required=True)
    # fix D10: v1 could write only one of the four shadow artefacts from the command line.
    mo = sub.add_parser("monitor", help="series monitor cells from a classified graded panel")
    mo.add_argument("--panel", required=True)
    mo.add_argument("--slate", required=True, help="slate date YYYY-MM-DD; only earlier dates are used")
    mo.add_argument("--out", required=True)
    ta = sub.add_parser("table", help="by-series table from a shadow file")
    ta.add_argument("--shadow", required=True)
    ta.add_argument("--out", required=True)
    pi = sub.add_parser("picks", help="shadow picker output from a shadow file (no orders)")
    pi.add_argument("--shadow", required=True)
    pi.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.cmd == "build":
        if len(args.asof) != 19:
            ap.error("--asof must be YYYY-MM-DDTHH:MM:SS (times are compared as strings)")
        with open(args.monitor, encoding="utf-8") as fh:
            monitor = json.load(fh)
        rows = build_shadow_rows(_read_jsonl(args.quotes), monitor, args.asof)
        with open(args.out, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        print("wrote %d rows to %s" % (len(rows), args.out))
        return 0
    if args.cmd == "monitor":
        obj = monitor_file(_read_jsonl(args.panel), args.slate)
        _write_json(args.out, obj)
        print("wrote %d cells to %s" % (len(obj["cells"]), args.out))
        return 0
    if args.cmd == "table":
        tab = series_table(_read_jsonl(args.shadow))
        _write_json(args.out, tab)
        print("wrote %d series to %s" % (len(tab), args.out))
        return 0
    if args.cmd == "picks":
        obj = picks_shadow(_read_jsonl(args.shadow))
        _write_json(args.out, obj)
        print("wrote picks (%s, %s) to %s" % (obj["dabble16_reference"]["status"],
                                              obj["kalshi_no_one_per_game"]["status"], args.out))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
