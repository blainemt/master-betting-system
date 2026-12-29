#!/usr/bin/env python3
"""CLA-211 shadow rule audit v2 for Kalshi combo tickets (prototype, executed: see --selftest).

Extends CLA-178_scripts/cla178_rule_audit.py (imported, not edited). Read-only and offline:
takes a ticket as JSON and returns a `combo_rule_audit.v2` record. It never places, quotes,
blocks or edits anything and imports no production code.

Changes against v1 (reasons in the CLA-211 report, section 8):
  * legs are de-duplicated by (market_ticker, side) before counting (flag DUPLICATE_LEG);
  * SAME_PLAYER is replaced by pair types: LADDER_REDUNDANT, CORRIDOR, CROSS_STAT_SAME_SIDE,
    CROSS_STAT_OPPOSITE (only the first two change the survival estimate);
  * p_survive_struct_*: exact joint for legs on one player and one stat
    (ladder = tightest leg alone, corridor = p_yes + p_no - 1), product elsewhere;
  * leg probability p_leg = min(ask, mid, twin_mid) when those quotes exist, else ask;
  * PAD_HIGH is a fallback used only when the leg has no bid (KAPPA_HIGH covers the rest);
  * PROT_FLOOR_SOFT also fires on a wide book or a low standard-series twin mid.

Usage:
    python3 -I cla211_rule_audit_v2.py --selftest
    python3 -I cla211_rule_audit_v2.py ticket.json        # one ticket or a list
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections import defaultdict
from typing import Any, Dict, List, Optional

_HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "cla178_rule_audit", os.path.join(os.path.dirname(_HERE), "CLA-178_scripts", "cla178_rule_audit.py"))
v1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v1)

SCHEMA = "combo_rule_audit.v2"
PROT_FLOOR_ASK = 0.95       # unchanged from v1
PROT_TWIN_MID_MIN = 0.92    # 95c protected asks sat on a 94.1c twin mid; below 92c the leg is not a 90%+ floor
MAX_WIDTH = 0.04


def _stat(series: str) -> str:
    return series.upper().replace("PROT", "")


def _thr(market_ticker: str) -> Optional[float]:
    parts = market_ticker.split("-")
    if len(parts) < 4:
        return None
    try:
        return float(parts[3])
    except ValueError:
        return None


def joint_struct(legs: List[Dict[str, Any]], key: str) -> float:
    """Joint survival with exact nesting inside one player and one stat, product elsewhere."""
    groups: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)
    p = 1.0
    for l in legs:
        if l["unit"] == "T" or l["thr"] is None:
            p *= l[key]
        else:
            groups[(l["game"], l["unit"], l["stat"])].append(l)
    for g in groups.values():
        ys = [l[key] for l in g if l["side"] == "yes"]
        ns = [l[key] for l in g if l["side"] == "no"]
        if ys and ns:
            p *= max(0.0, min(ys) + min(ns) - 1.0)
        else:
            p *= min(ys or ns)
    return p


def audit_ticket(ticket: Dict[str, Any]) -> Dict[str, Any]:
    seen, legs_in, n_dup = set(), [], 0
    for l in ticket["legs"]:
        k = (l["market_ticker"], l["side"])
        if k in seen:
            n_dup += 1
            continue
        seen.add(k)
        legs_in.append(l)
    a = v1.audit_ticket(dict(ticket, legs=legs_in))
    a["schema"] = SCHEMA
    legs = a["legs"]
    for src, l in zip(legs_in, legs):
        series = l["market_ticker"].split("-")[0]
        l["stat"] = _stat(series)
        l["thr"] = _thr(l["market_ticker"])
        twin = src.get("twin_mid")
        l["twin_mid"] = float(twin) if twin is not None else None
        l["prot_premium"] = (l["ask"] - l["twin_mid"]) if l["twin_mid"] is not None else None
        cands = [l["ask"]] + [x for x in (l["mid"], l["twin_mid"]) if x is not None]
        l["p_leg"] = min(cands)
        fl = [f for f in l["flags"] if f not in ("SAME_PLAYER", "PROT_FLOOR_SOFT")]
        if "PAD_HIGH" in fl and l["bid"] is not None:
            fl.remove("PAD_HIGH")                      # KAPPA_HIGH decides when a bid exists
        if l["cls"] == "PROT_YES":
            wide = l["bid"] is not None and (l["ask"] - l["bid"]) > MAX_WIDTH + 1e-9
            low_twin = l["twin_mid"] is not None and l["twin_mid"] < PROT_TWIN_MID_MIN
            if l["ask"] < PROT_FLOOR_ASK or wide or low_twin:
                fl.append("PROT_FLOOR_SOFT")
        l["flags"] = fl
        l["pair_types"] = []
    by_unit: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)
    for l in legs:
        if l["unit"] != "T":
            by_unit[(l["game"], l["unit"])].append(l)
    counts = {"LADDER_REDUNDANT": 0, "CORRIDOR": 0, "CROSS_STAT_SAME_SIDE": 0, "CROSS_STAT_OPPOSITE": 0}
    for g in by_unit.values():
        for i in range(len(g)):
            for j in range(i + 1, len(g)):
                x, y = g[i], g[j]
                same_stat = x["stat"] == y["stat"] and x["thr"] is not None and y["thr"] is not None
                same_side = x["side"] == y["side"]
                t = ("LADDER_REDUNDANT" if same_side else "CORRIDOR") if same_stat else \
                    ("CROSS_STAT_SAME_SIDE" if same_side else "CROSS_STAT_OPPOSITE")
                counts[t] += 1
                for l in (x, y):
                    if t not in l["pair_types"]:
                        l["pair_types"].append(t)
    for l in legs:
        for t in ("LADDER_REDUNDANT", "CORRIDOR"):
            if t in l["pair_types"]:
                l["flags"].append(t)
    a["n_duplicate_legs"] = n_dup
    a["n_same_player"] = sum(1 for l in legs if l["pair_types"])
    a["pair_counts"] = counts
    a["n_prot_floor_soft"] = sum(1 for l in legs if "PROT_FLOOR_SOFT" in l["flags"])
    a["n_pad_high"] = sum(1 for l in legs if "PAD_HIGH" in l["flags"])
    a["n_kappa_high"] = sum(1 for l in legs if "KAPPA_HIGH" in l["flags"])
    a["p_survive_leg"] = 1.0
    for l in legs:
        a["p_survive_leg"] *= l["p_leg"]
    a["p_survive_struct_ask"] = joint_struct(legs, "ask")
    a["p_survive_struct_leg"] = joint_struct(legs, "p_leg")
    a["n_90_set"] = sum(1 for l in legs if l["p_leg"] >= 0.90 and "PROT_FLOOR_SOFT" not in l["flags"])
    if n_dup:
        a["flags"].append("DUPLICATE_LEG")
    if counts["CORRIDOR"]:
        a["flags"].append("CORRIDOR_PAIR")
    if counts["LADDER_REDUNDANT"]:
        a["flags"].append("LADDER_REDUNDANT_PAIR")
    return a


def _selftest() -> int:
    t = {
        "ticket_id": "selftest-v2", "protected_picks": True,
        "legs": [
            {"market_ticker": "KXNBAPTSPROT-26DEC28DETCHI-CHINPOWELL24-10", "side": "yes", "ask": 0.96, "bid": 0.94, "twin_mid": 0.93},
            {"market_ticker": "KXNBAPTS-26DEC28DETCHI-CHINPOWELL24-30", "side": "no", "ask": 0.93, "bid": 0.91},
            {"market_ticker": "KXNBAREB-26DEC28DETCHI-DETATHOMPSON9-8", "side": "no", "ask": 0.90, "bid": 0.88},
            {"market_ticker": "KXNBAREB-26DEC28DETCHI-DETATHOMPSON9-10", "side": "no", "ask": 0.95, "bid": 0.94},
            {"market_ticker": "KXNBAREB-26DEC28DETCHI-DETATHOMPSON9-10", "side": "no", "ask": 0.95, "bid": 0.94},
            {"market_ticker": "KXNBAASTPROT-26DEC28PHXDAL-DALCFLAGG32-2", "side": "yes", "ask": 0.96, "bid": 0.90},
            {"market_ticker": "KXNHLTOTAL-26DEC28PITCAR-10", "side": "no", "ask": 0.99, "bid": 0.98},
            {"market_ticker": "KXNBA3PT-26DEC28PHXDAL-DALCFLAGG32-4", "side": "no", "ask": 0.98},
        ],
    }
    a = audit_ticket(t)
    L = {(l["market_ticker"], l["side"]): l for l in a["legs"]}
    ok = True
    ok &= a["n_legs"] == 7 and a["n_duplicate_legs"] == 1 and "DUPLICATE_LEG" in a["flags"]
    ok &= a["pair_counts"] == {"LADDER_REDUNDANT": 1, "CORRIDOR": 1, "CROSS_STAT_SAME_SIDE": 0, "CROSS_STAT_OPPOSITE": 1}
    # exact joint at asks: corridor 0.96 + 0.93 - 1, ladder min(0.90, 0.95), product for the rest
    want = (0.96 + 0.93 - 1.0) * 0.90 * 0.96 * 0.99 * 0.98
    ok &= abs(a["p_survive_struct_ask"] - want) < 1e-12
    ok &= abs(a["p_survive_ask"] - 0.96 * 0.93 * 0.90 * 0.95 * 0.96 * 0.99 * 0.98) < 1e-12
    pw = L[("KXNBAPTSPROT-26DEC28DETCHI-CHINPOWELL24-10", "yes")]
    ok &= abs(pw["p_leg"] - 0.93) < 1e-12 and abs(pw["prot_premium"] - 0.03) < 1e-12
    ok &= "PROT_FLOOR_SOFT" not in pw["flags"] and "CORRIDOR" in pw["flags"]
    fl = L[("KXNBAASTPROT-26DEC28PHXDAL-DALCFLAGG32-2", "yes")]
    ok &= "PROT_FLOOR_SOFT" in fl["flags"] and "WIDE_QUOTE" in fl["flags"] and "KAPPA_HIGH" in fl["flags"]
    nhl = L[("KXNHLTOTAL-26DEC28PITCAR-10", "no")]
    ok &= "PAD_HIGH" not in nhl["flags"] and "KAPPA_HIGH" in nhl["flags"]   # ln(.985)/ln(.99) = 1.50
    nb = L[("KXNBA3PT-26DEC28PHXDAL-DALCFLAGG32-4", "no")]
    ok &= "PAD_HIGH" in nb["flags"] and "NO_BID" in nb["flags"]
    ok &= "LADDER_REDUNDANT" in L[("KXNBAREB-26DEC28DETCHI-DETATHOMPSON9-8", "no")]["flags"]
    ok &= a["n_90_set"] == 5      # p_leg: .93, .92, .89, .945, .93 (soft, excluded), .985, .98
    print("PASS" if ok else "FAIL")
    print("selftest values:", "n_games", a["n_games"], "n_kappa_high", a["n_kappa_high"], "n_pad_high", a["n_pad_high"],
          "n_prot_floor_soft", a["n_prot_floor_soft"], "n_90_set", a["n_90_set"],
          "p_survive_ask %.4f struct_ask %.4f p_survive_leg %.4f struct_leg %.4f" % (
              a["p_survive_ask"], a["p_survive_struct_ask"], a["p_survive_leg"], a["p_survive_struct_leg"]))
    if not ok:
        print(json.dumps(a, indent=1))
    return 0 if ok else 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        return _selftest()
    if len(argv) < 2:
        print(__doc__)
        return 2
    with open(argv[1], "r", encoding="utf-8") as fh:
        data = json.load(fh)
    for t in (data if isinstance(data, list) else [data]):
        print(json.dumps(audit_ticket(t), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
