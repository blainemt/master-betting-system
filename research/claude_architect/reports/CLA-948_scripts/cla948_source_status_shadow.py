"""CLA-948 source-status shadow layer (pass 4).

UNEXECUTED. python3 needs approval in the worker shell that wrote this file, so
nothing here has been run. The numbers in the report come from the jq programs
in README.md. Run `python3 cla948_source_status_shadow.py --selftest` before any
use and compare `shadow_row` output with shadow_fwd_dec27_29.jsonl.

Research and shadow only. Reads no database. Places no orders. Standard library only.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict

SCHEMA = "cla948.source_status_shadow.v1"
ONE_SIDED_BID = 0.30
STALE_MIN = 90
LOOK_MIN = 90
MODOLD_MIN = 360
RIDGE = 2.0
MIN_TRAIN_DATES = 5


def book_state(ask, bid):
    """ONE / W5 / W34 / TIGHT from the row in force at the decision time."""
    if ask is None or bid is None or bid < ONE_SIDED_BID:
        return "ONE"
    width_c = round((ask - bid) * 100)
    if width_c >= 5:
        return "W5"
    if width_c >= 3:
        return "W34"
    return "TIGHT"


def action(state):
    return {"ONE": "BLOCK", "W5": "REQUOTE"}.get(state, "PASS")


def leg_probability(ask, bid):
    """The mid for any two-sided book. Flags never change it. None for ONE."""
    if book_state(ask, bid) == "ONE":
        return None
    return (ask + bid) / 2.0


def flags(change_age_min, look_age_min, model_age_min, news):
    out = []
    if change_age_min is not None and change_age_min > STALE_MIN:
        out.append("STALE")
    if look_age_min is not None and look_age_min > LOOK_MIN:
        out.append("LOOK")
    if model_age_min is not None and model_age_min > MODOLD_MIN:
        out.append("MODOLD")
    if news:
        out.append("NEWS")
    return out


def shadow_row(leg, registered):
    """leg: dict with l, s, cls, g, d, tip, a, b, m, w, qa, look, mage, news, adg."""
    state = book_state(leg.get("a"), leg.get("b"))
    qa = leg.get("qa")
    mid = leg.get("m")
    floor_ok = leg.get("cls") == "yes_floor" and state != "ONE" and mid is not None and mid >= 0.845
    return {
        "schema": SCHEMA,
        "leg": leg["l"],
        "sport": leg.get("s"),
        "cls": leg.get("cls"),
        "game": leg.get("g"),
        "slate": leg.get("d"),
        "decision_ts_pt_epoch": leg["tip"] - 1800,
        "ask": leg.get("a"),
        "bid": leg.get("b"),
        "mid": mid,
        "width_c": leg.get("w"),
        "book_state": state,
        "change_age_min": qa,
        "look_age_min": leg.get("look"),
        "model_age_min": leg.get("mage"),
        "news": bool(leg.get("news")),
        "recovered": state == "TIGHT" and leg.get("adg") is not None,
        "flags": flags(qa, leg.get("look"), leg.get("mage"), leg.get("news")),
        "action": action(state),
        "p_shadow": None if state == "ONE" else mid,
        "watch_stale_floor": bool(floor_ok and qa is not None and qa > STALE_MIN),
        "watch_fresh_floor": bool(floor_ok and qa is not None and qa <= STALE_MIN),
        "registered": registered,
        "outcome": None,
    }


def prot_budget_probability(prot_ask, prot_bid, twin_ask, twin_bid):
    """Shadow number for a *PROT YES floor: min(protected mid, twin mid) when the
    twin book is two-sided and no wider than 4c. Not a selection rule."""
    own = leg_probability(prot_ask, prot_bid)
    twin_state = book_state(twin_ask, twin_bid)
    if twin_state in ("TIGHT", "W34"):
        twin = (twin_ask + twin_bid) / 2.0
        return twin if own is None else min(own, twin)
    return own


def _lg(p):
    return math.log(p / (1.0 - p))


def _sg(x):
    return 1.0 / (1.0 + math.exp(-x))


def fit_shift(train):
    """train: iterable of (mid, y). One log-odds shift, 8 Newton steps, ridge 2."""
    b = 0.0
    rows = [(_lg(m), y) for m, y in train]
    for _ in range(8):
        grad = sum(y - _sg(x + b) for x, y in rows) - RIDGE * b
        hess = sum(_sg(x + b) * (1.0 - _sg(x + b)) for x, y in rows) + RIDGE
        b += grad / hess
    return b


def walk_forward(legs, flag):
    """legs: dicts with d (date), m (mid), y (0/1); flag: callable(leg) -> bool.
    Expanding window by date. Returns n, dates, dB (Brier vs the mid) and a
    date-clustered t. Negative dB means the flag carries information."""
    sel = [r for r in legs if flag(r)]
    by_date = defaultdict(list)
    for r in sel:
        by_date[r["d"]].append(r)
    dates = sorted(by_date)
    per_date = {}
    n = 0
    for i, day in enumerate(dates):
        if i < MIN_TRAIN_DATES:
            continue
        train = [(r["m"], r["y"]) for d0 in dates[:i] for r in by_date[d0]]
        b = fit_shift(train)
        tot = 0.0
        for r in by_date[day]:
            p = _sg(_lg(r["m"]) + b)
            tot += (r["y"] - p) ** 2 - (r["y"] - r["m"]) ** 2
            n += 1
        per_date[day] = tot
    if n == 0:
        return None
    d_b = sum(per_date.values()) / n
    se = math.sqrt(sum(v * v for v in per_date.values())) / n
    return {"n": n, "dates": len(per_date), "dB": d_b, "t": (d_b / se) if se > 0 else None}


def _selftest():
    assert book_state(0.95, None) == "ONE"
    assert book_state(0.95, 0.10) == "ONE"
    assert book_state(0.95, 0.90) == "W5"
    assert book_state(0.95, 0.92) == "W34"
    assert book_state(0.95, 0.93) == "TIGHT"
    assert action("ONE") == "BLOCK" and action("W5") == "REQUOTE" and action("W34") == "PASS"
    assert leg_probability(0.95, 0.10) is None
    assert abs(leg_probability(0.95, 0.93) - 0.94) < 1e-9
    assert flags(120, 20, 30, False) == ["STALE"]
    assert flags(10, 95, 400, True) == ["LOOK", "MODOLD", "NEWS"]
    assert abs(prot_budget_probability(0.94, 0.90, 0.91, 0.89) - 0.90) < 1e-9
    assert abs(prot_budget_probability(0.94, 0.90, 0.95, 0.60) - 0.92) < 1e-9
    row = shadow_row({"l": "X:yes", "s": "nba", "cls": "yes_floor", "g": "G", "d": "2026-12-27",
                      "tip": 3600, "a": 0.92, "b": 0.90, "m": 0.91, "w": 2, "qa": 120,
                      "look": 20, "mage": 30, "news": False, "adg": None}, "2026-12-30")
    assert row["action"] == "PASS" and row["watch_stale_floor"] and row["p_shadow"] == 0.91
    legs = [{"d": "d%02d" % k, "m": 0.9, "y": 1 if (k + j) % 10 else 0} for k in range(12) for j in range(40)]
    out = walk_forward(legs, lambda r: True)
    assert out is not None and out["dates"] == 12 - MIN_TRAIN_DATES
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        registered = sys.argv[1] if len(sys.argv) > 1 else "unregistered"
        for line in sys.stdin:
            line = line.strip()
            if line:
                print(json.dumps(shadow_row(json.loads(line), registered)))
