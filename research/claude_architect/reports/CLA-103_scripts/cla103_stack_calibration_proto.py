#!/usr/bin/env python3
"""CLA-103 prototype: price-anchored stack probability for 90%+ legs.

NOT EXECUTED in the authoring run (the runner refuses python3). Pure standard
library. Reads JSONL only; never opens a database, never places anything.

Input leg (one JSON object per line), minimum fields:
  sport, ticker, side, ask, bid (may be null), p_cal (may be null),
  is_player_prop (bool), is_prot (bool), player (may be null), rung (may be null),
  date (YYYY-MM-DD, slate date), y (0/1, only for training / evaluation rows)

Usage:
  python3 cla103_stack_calibration_proto.py --selftest
  python3 cla103_stack_calibration_proto.py score  train.jsonl today.jsonl > shadow.jsonl
  python3 cla103_stack_calibration_proto.py walkfwd panel.jsonl
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from typing import Dict, Iterable, List, Optional

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
FLOOR = 0.90
DISAGREE_MAX = 0.05          # report A3
DELTA_POOLED = -0.154        # report A2: logit(0.9329) - logit(0.9419)
DELTA_START = {"nba": -0.17, "ncaab": -0.23}   # others start at the pooled value
DELTA_BOUNDS = (-0.35, 0.0)
SHRINK_K = 200
MIN_TRAIN = 100
WIDE_SPREAD = 0.05           # from CLA-097; not re-measured in CLA-103
NBA_NEAR_CERTAIN_ASK = 0.98  # report A5
NBA_NEAR_CERTAIN_CAP = 0.95
PROT_YES_WATCH_SHIFT = -0.40  # report A6: logged only, no production effect
DABBLE_LEGS = 16


def logit(p: float) -> float:
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1.0 - p))


def sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def fit_prior_shift(rows: Iterable[dict], sport: str) -> dict:
    """Intercept-only logistic fit with slope fixed at 1 (base-rate shift).

    rows: tracked candidate legs of this sport with ask >= 0.90, dates strictly
    before the scoring date. Do not pass placed legs (report section 4.3).
    """
    xs = [(logit(r["ask"]), int(r["y"])) for r in rows
          if r.get("sport") == sport and r.get("ask") is not None
          and 0.90 <= r["ask"] < 1.0 and r.get("y") in (0, 1)]
    n = len(xs)
    start = DELTA_START.get(sport, DELTA_POOLED)
    if n < MIN_TRAIN:
        return {"delta": start, "n": n, "raw": None, "clamped": False}
    sy = sum(y for _, y in xs)
    d = 0.0
    for _ in range(8):
        ps = [sigmoid(lx + d) for lx, _ in xs]
        hess = sum(p * (1.0 - p) for p in ps) + 1e-6
        d += (sy - sum(ps)) / hess
    shrunk = (n * d + SHRINK_K * DELTA_POOLED) / (n + SHRINK_K)
    lo, hi = DELTA_BOUNDS
    out = min(max(shrunk, lo), hi)
    return {"delta": out, "n": n, "raw": d, "clamped": out != shrunk}


def score_leg(leg: dict, delta: float, floor: float = FLOOR) -> Optional[dict]:
    """Return a shadow row (report section 8) or None for a non-core sport."""
    sport = leg.get("sport")
    if sport not in CORE6:
        return None
    ask = leg["ask"]
    bid = leg.get("bid")
    p_cal = leg.get("p_cal")
    prop = bool(leg.get("is_player_prop"))
    prot = bool(leg.get("is_prot"))
    yes_prop = prop and leg.get("side") == "yes"

    bid_ok = bid is not None and 0.0 < bid <= ask
    if bid_ok:
        anchor, kind = (ask + bid) / 2.0, "mid"
    else:
        anchor, kind = sigmoid(logit(ask) + delta), "shifted_ask"
    watch: List[str] = []
    if sport == "nba" and prop and ask >= NBA_NEAR_CERTAIN_ASK:
        watch.append("nba_ask_98")
        if anchor > NBA_NEAR_CERTAIN_CAP:
            anchor, kind = NBA_NEAR_CERTAIN_CAP, "capped"
    if yes_prop and prot:
        watch.append("prot_yes")
    if sport == "nba" and yes_prop and leg.get("leg_type") in ("assists", "points"):
        watch.append("nba_yes_ast_pts")

    p_stack = anchor if p_cal is None else min(p_cal, anchor)
    disagree = None if p_cal is None else p_cal - anchor

    reasons: List[str] = []
    if disagree is not None and disagree > DISAGREE_MAX:
        reasons.append("DISAGREE")
    if p_stack < floor:
        reasons.append("BELOW_FLOOR")
    if yes_prop and not prot:
        reasons.append("PROT_REQUIRED")      # standing rule: never substitute the standard contract
    if bid_ok and (ask - bid) >= WIDE_SPREAD:
        reasons.append("WIDE_SPREAD")

    return {
        "schema": "cla103_stack_cal_v1",
        "sport": sport, "ticker": leg.get("ticker"), "side": leg.get("side"),
        "leg_type": leg.get("leg_type"), "player": leg.get("player"), "rung": leg.get("rung"),
        "is_player_prop": prop, "is_prot": prot, "date": leg.get("date"),
        "ask": ask, "bid": bid, "mid": (ask + bid) / 2.0 if bid_ok else None,
        "spread": (ask - bid) if bid_ok else None,
        "p_cal": p_cal, "has_model": p_cal is not None,
        "delta_sport": delta, "anchor": anchor, "anchor_kind": kind,
        "p_stack": p_stack, "disagree": disagree,
        "p_prot_watch": sigmoid(logit(ask) + PROT_YES_WATCH_SHIFT) if "prot_yes" in watch else None,
        "floor": floor, "eligible_shadow": not reasons, "reasons": reasons, "watch_flags": watch,
        "result": None,
    }


def select_stack(rows: List[dict], n_legs: int, at_cap=lambda player, rung: False) -> Optional[List[dict]]:
    """Highest p_stack first, one leg per player.

    If a leg is at its exposure cap the player is blocked for this ticket: the
    selector switches to a different player and never takes a tighter rung on
    the same player. Returns None when fewer than n_legs qualify (a Dabble slip
    is always exactly 16 legs, so no short slip is produced).
    """
    pool = sorted((r for r in rows if r["eligible_shadow"]),
                  key=lambda r: (-r["p_stack"], r["spread"] if r["spread"] is not None else 1.0))
    used, blocked, ticket = set(), set(), []
    for r in pool:
        who = r.get("player") or r.get("ticker")
        if who in used or who in blocked:
            continue
        if r.get("player") and at_cap(r["player"], r.get("rung")):
            blocked.add(who)
            continue
        ticket.append(r)
        used.add(who)
        if len(ticket) == n_legs:
            return ticket
    return None


def clustered_gap(rows: List[dict], key: str) -> dict:
    """Mean of y - p with a date-clustered standard error."""
    rows = [r for r in rows if r.get(key) is not None and r.get("y") in (0, 1)]
    n = len(rows)
    if n == 0:
        return {"n": 0}
    gap = sum(r["y"] - r[key] for r in rows) / n
    by: Dict[str, float] = defaultdict(float)
    for r in rows:
        by[r["date"]] += r["y"] - r[key] - gap
    d = len(by)
    se = math.sqrt(d / (d - 1) * sum(v * v for v in by.values())) / n if d > 1 else None
    brier = sum((r["y"] - r[key]) ** 2 for r in rows) / n
    return {"n": n, "dates": d, "hit": sum(r["y"] for r in rows) / n,
            "mean_p": sum(r[key] for r in rows) / n, "gap": gap, "se": se, "brier": brier}


def walk_forward(panel: List[dict], burn_in_dates: int = 5) -> List[dict]:
    """Chronological walk-forward: fit delta on earlier dates, score each date."""
    dates = sorted({r["date"] for r in panel})
    out: List[dict] = []
    for d in dates[burn_in_dates:]:
        train = [r for r in panel if r["date"] < d]
        deltas = {s: fit_prior_shift(train, s)["delta"] for s in CORE6}
        for leg in (r for r in panel if r["date"] == d):
            row = score_leg(leg, deltas.get(leg.get("sport"), DELTA_POOLED))
            if row is not None:
                row["y"] = leg.get("y")
                out.append(row)
    return out


def _read(path: str) -> List[dict]:
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _selftest() -> None:
    assert abs(sigmoid(logit(0.93)) - 0.93) < 1e-9
    assert abs(sigmoid(logit(0.93) - 0.15) - 0.9196) < 5e-4
    base = {"sport": "ncaab", "ticker": "T", "side": "no", "ask": 0.95, "bid": 0.93,
            "p_cal": 0.97, "is_player_prop": False, "is_prot": False, "date": "2026-12-20"}
    r = score_leg(base, -0.23)
    assert r["anchor_kind"] == "mid" and abs(r["p_stack"] - 0.94) < 1e-9 and r["eligible_shadow"]
    r = score_leg(dict(base, ask=0.90, bid=0.88, p_cal=0.97), -0.23)
    assert "DISAGREE" in r["reasons"] and "BELOW_FLOOR" in r["reasons"]
    r = score_leg(dict(base, sport="nba", is_player_prop=True, side="yes"), -0.17)
    assert "PROT_REQUIRED" in r["reasons"]
    r = score_leg(dict(base, sport="nba", is_player_prop=True, side="no", ask=0.99, bid=0.97, p_cal=0.99), -0.17)
    assert r["anchor_kind"] == "capped" and abs(r["p_stack"] - 0.95) < 1e-9
    assert score_leg(dict(base, sport="soccer"), 0.0) is None
    legs = [dict(base, ticker="T%d" % i, player="P%d" % i, ask=0.96, bid=0.94, p_cal=0.96) for i in range(20)]
    rows = [score_leg(x, -0.23) for x in legs]
    assert len(select_stack(rows, DABBLE_LEGS)) == 16
    assert select_stack(rows[:10], DABBLE_LEGS) is None
    capped = select_stack(rows, 16, at_cap=lambda p, k: p == "P0")
    assert all(x["player"] != "P0" for x in capped)
    train = [{"sport": "nba", "ask": 0.93, "y": 1 if i % 100 < 92 else 0} for i in range(1000)]
    fit = fit_prior_shift(train, "nba")
    assert -0.35 <= fit["delta"] <= 0.0 and fit["n"] == 1000
    print("selftest ok")


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        _selftest()
        return 0
    if len(argv) == 4 and argv[1] == "score":
        train, today = _read(argv[2]), _read(argv[3])
        deltas = {s: fit_prior_shift(train, s)["delta"] for s in CORE6}
        for leg in today:
            row = score_leg(leg, deltas.get(leg.get("sport"), DELTA_POOLED))
            if row is not None:
                sys.stdout.write(json.dumps(row) + "\n")
        return 0
    if len(argv) == 3 and argv[1] == "walkfwd":
        rows = walk_forward(_read(argv[2]))
        for sport in sorted(CORE6):
            sel = [r for r in rows if r["sport"] == sport and r["eligible_shadow"]]
            print(sport, json.dumps(clustered_gap(sel, "p_stack")))
        return 0
    sys.stderr.write(__doc__ or "")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
