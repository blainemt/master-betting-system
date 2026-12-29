#!/usr/bin/env python3
"""CLA-695 walk-forward validator for the CLA-646/672 source-status gate (research only).

NOT EXECUTED in the worker shell (python3 needs approval there). The jq programs in README.md
produced every number in the report; this file ports them for a later shadow monitor.

- decide(row): v2 gate decision from decision-time fields (README mapping), with the v3 G3 anchor fix.
- offset_walkforward(rows, cls): expanding-window offset test (ΔBrier, game-clustered SE, t).
- g5_threshold_walkforward(rows): expanding-window choice of the *PROT YES price floor.
- shadow_row(row): cla695.gate_wf.v1 output row. p_leg is always the in-force mid; nothing is boosted.

Never reads SQLite. Never places orders. Stdlib only.
Usage: python3 cla695_gate_wf.py --placed pl695.jsonl [--selftest]
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from typing import Iterable

PROT_FLOOR = 0.955          # ask < 0.955 is treated as "under 96c" (float-safe)
WIDE = 0.085                # width > 8c (probability units)
CANDIDATE_FLOORS = [0.80, 0.85, 0.88, 0.90, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97, 0.98]
KEEP = {"PASS", "U", "C1", "C2", "C3"}


def mid_anchor(ask, bid):
    """CLA-695 v3: no ask fallback for a one-sided book."""
    if ask is None or bid is None or bid < 0.30:
        return None
    return (ask + bid) / 2.0


def mid_rank(ask, bid):
    if ask is None:
        return None
    return (ask + max(bid or 0.0, 0.0)) / 2.0


def decide(r: dict) -> str:
    """Placed-panel decision. Field names follow pl695.jsonl / tl3.jsonl."""
    pp = r.get("lc") in ("prot_yes", "yes_unprot", "no_ceil")
    yes_prop = pp and r.get("sd") == "yes"
    ask, w = r.get("a"), r.get("w")
    bid = r.get("b")
    if (yes_prop and r.get("lc") != "prot_yes") or r.get("sp") == "ncaab":
        return "G0"
    if r.get("ph") in ("live", "tipping"):
        return "G1"
    if ask is None:
        return "G2"
    if bid is not None and bid < 0.30:
        return "G3"
    if w is not None and w > WIDE:
        return "G4"
    if yes_prop and ask < PROT_FLOOR:
        return "G5"
    tp = r.get("tp")
    if tp in ("OUT", "DOUBTFUL"):
        return "G6"
    if tp == "Q_FRESH":
        return "C1"
    if r.get("sp") == "nba" and pp and tp in ("OLD", "NO_SNAP", None):
        return "C2"
    if r.get("ph") == "unknown":
        return "U"
    return "PASS"


def _clip(p: float) -> float:
    return min(max(p, 0.01), 0.995)


def offset_walkforward(rows: Iterable[dict], cls: str, price: str = "a", min_dates: int = 3):
    cell = [r for r in rows if r.get("dec") == cls and r.get("y") is not None and r.get(price) is not None]
    dates = sorted({r["d"] for r in cell})
    out = []
    for D in dates:
        tr = [r for r in cell if r["d"] < D]
        te = [r for r in cell if r["d"] == D]
        if len({r["d"] for r in tr}) < min_dates or not te:
            continue
        b = sum(r["y"] - r[price] for r in tr) / len(tr)
        for r in te:
            p = _clip(r[price] + b)
            out.append((r["g"], r["y"] - r[price], (r["y"] - p) ** 2 - (r["y"] - r[price]) ** 2))
    if not out:
        return None
    n = len(out)
    by_g = defaultdict(float)
    for g, _, db in out:
        by_g[g] += db
    se = math.sqrt(sum(v * v for v in by_g.values())) / n
    dB = sum(x[2] for x in out) / n
    return {"n": n, "games": len(by_g), "oos_pp": 100 * sum(x[1] for x in out) / n,
            "dBrier": dB, "se": se, "t": (dB / se) if se > 0 else None}


def g5_threshold_walkforward(rows: Iterable[dict], min_n: int = 30):
    P = [r for r in rows if r.get("lc") == "prot_yes" and r.get("dec") != "G1"
         and r.get("y") is not None and r.get("a") is not None]
    dates = sorted({r["d"] for r in P if sum(1 for x in P if x["d"] == r["d"]) >= 10})
    res = []
    for T in dates[1:]:
        tr = [r for r in P if r["d"] < T]
        te = [r for r in P if r["d"] == T]
        ok = []
        for c in CANDIDATE_FLOORS:
            k = [r for r in tr if r["a"] >= c - 1e-4]
            if len(k) >= min_n and sum(r["y"] - r["a"] for r in k) / len(k) >= 0:
                ok.append(c)
        chosen = min(ok) if ok else 0.99
        kept = [r for r in te if r["a"] >= chosen - 1e-4]
        res.append({"test": T, "chosen": chosen, "n_test": len(te), "kept_n": len(kept),
                    "kept_resid_pp": (100 * sum(r["y"] - r["a"] for r in kept) / len(kept)) if kept else None})
    return res


def shadow_row(r: dict, as_of_utc: str, wf: dict | None = None) -> dict:
    dec = decide(r)
    ma = mid_anchor(r.get("a"), r.get("b"))
    return {"schema": "cla695.gate_wf.v1", "as_of_utc": as_of_utc, "path": r.get("path", "placer"),
            "ticket_label": r.get("tag"), "ticker": r.get("mt"), "side": r.get("sd"), "sport": r.get("sp"),
            "lc": r.get("lc"), "ask": r.get("a"), "bid": r.get("b"),
            "width_c": None if r.get("w") is None else round(100 * r["w"]),
            "one_sided": r.get("b") is None or (r.get("b") or 0) < 0.30,
            "mid_anchor": ma, "mid_rank": mid_rank(r.get("a"), r.get("b")), "phase": r.get("ph"),
            "prot_floor_ok": (r.get("lc") == "prot_yes" and (r.get("a") or 0) >= PROT_FLOOR),
            "player_tier": r.get("tp"), "decision": dec, "reasons": [] if dec in KEEP else [dec],
            "p_leg": ma, "wf": wf or {}, "outcome": None, "void": None, "graded_at_utc": None}


def _selftest():
    base = {"lc": "prot_yes", "sd": "yes", "sp": "nba", "ph": "pre", "a": 0.97, "b": 0.95, "w": 0.02, "tp": "NOT_LISTED"}
    assert decide(base) == "PASS"
    assert decide({**base, "a": 0.95}) == "G5"
    assert decide({**base, "lc": "yes_unprot"}) == "G0"
    assert decide({**base, "sp": "ncaab"}) == "G0"
    assert decide({**base, "ph": "live"}) == "G1"
    assert decide({**base, "a": None}) == "G2"
    assert decide({**base, "b": 0.10}) == "G3"
    assert decide({**base, "w": 0.09}) == "G4"
    assert decide({**base, "tp": "OUT"}) == "G6"
    assert decide({**base, "tp": "Q_FRESH"}) == "C1"
    assert decide({**base, "tp": None}) == "C2"
    assert decide({**base, "lc": "no_ceil", "sd": "no", "a": 0.90}) == "PASS"
    assert decide({**base, "lc": "game_tot", "sd": "no", "a": 0.90, "tp": None, "ph": "unknown"}) == "U"
    assert mid_anchor(0.97, 0.10) is None and abs(mid_rank(0.97, 0.10) - 0.535) < 1e-9
    rows = [{"dec": "G5", "d": f"2026-12-{d:02d}", "g": f"g{d}", "y": y, "a": 0.92}
            for d in range(1, 7) for y in (1, 0, 1, 1)]
    res = offset_walkforward(rows, "G5")
    assert res is not None and res["n"] == 12
    sr = shadow_row(base, "2026-12-29T00:00:00Z")
    assert sr["p_leg"] == 0.96 and sr["decision"] == "PASS"
    print("selftest ok (16 assertions)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--placed")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        _selftest()
        return
    rows = [json.loads(x) for x in open(a.placed)]
    out = {c: offset_walkforward(rows, c) for c in ("PASS", "U", "C2", "G0", "G1", "G5")}
    out["g5_threshold"] = g5_threshold_walkforward(rows)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
