#!/usr/bin/env python3
"""CLA-694 covered-stack gate v2 (shadow only). UNEXECUTED PORT.

python3 needed approval in the CLA-694 runner, so this file was never run.
The numbers in the report come from the inline jq programs in README.md.
Before use: run `--self-test`, then run on a pool file and compare the
verdict counts with the jq shadow pass in README.md (W6).

Changes from CLA-652 v1 (cla652.covered_stack.v1):
  * B_ONE_SIDED_BID_LT30 removed. Under the placer's own 8c width cap it can
    never fire at ask >= 0.85 (W2: 0 legs), so it is redundant.
  * B_WIDE_GT5C demoted to flag F_WIDE_5_8C. A 5-8c leg whose mid clears the
    floor hits its floor (W2 X2); width is a price problem, not an accuracy one.
  * B_MID_BELOW_FLOOR demoted to flag F_ASK_ONLY_ADMIT plus p_leg = mid.
    It did not reach |t| >= 3 on live sports walk-forward (W1 X: z -2.25,
    -0.23, -1.81). It stays in the forward test as the primary endpoint.
  * Kept as BLOCK: in-game, *PROT YES under 96c or wider than 4c, width > 8c
    (the placer's existing cap, restated so the shadow file mirrors it).
  * HOLD_REQUOTE: NHL until both goalies are confirmed; injury label listed.
    These checks live in audit pillar P3 (prebet_audit.py:1172-1270), which the
    fast placer does not enforce by default, so the shadow verdict records them.

Research only: reads a pool JSON, writes JSON lines. No network, no orders.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

SCHEMA = "cla694.covered_stack.v2"
EPS = 1e-4


def _f(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def gate_leg(leg: dict, floor: float = 0.90, now_utc: datetime | None = None,
             goalies_confirmed: set | None = None) -> dict:
    ask = _f(leg.get("side_ask"))
    bid = _f(leg.get("side_bid"))
    mid = (ask + bid) / 2.0
    width = ask - bid
    kind = leg.get("kind")
    side = (leg.get("side") or "yes").lower()
    sport = leg.get("sport")
    phase = leg.get("phase")

    started = False
    st = leg.get("start_utc")
    if now_utc is not None and st:
        try:
            started = now_utc >= datetime.fromisoformat(str(st).replace("Z", "+00:00"))
        except ValueError:
            started = False

    block, flag = [], []
    if phase != "pregame" or started:
        block.append("B_INGAME")
    if width > 0.08 + EPS:
        block.append("B_WIDE_GT8C_PLACER_CAP")
    if kind == "prot_prop" and side == "yes" and (ask < 0.96 - EPS or width > 0.04 + EPS):
        block.append("B_PROT_YES_LT96_OR_GT4C")
    if ask < floor - EPS:
        block.append("B_ASK_BELOW_FLOOR")

    if mid < floor - EPS and ask >= floor - EPS:
        flag.append("F_ASK_ONLY_ADMIT")
    if 0.05 + EPS < width <= 0.08 + EPS:
        flag.append("F_WIDE_5_8C")
    if "book_last_update" not in leg:
        flag.append("F_NO_BOOK_STAMP")
    if leg.get("sharp_age_min") is not None:
        flag.append("F_SHARP_AGE_IS_CACHE_AGE")

    hold = []
    if sport == "NHL" and not (goalies_confirmed and leg.get("game_key") in goalies_confirmed):
        hold.append("H_NHL_GOALIES_UNCONFIRMED")
    if (leg.get("injury_status") or "Not listed") != "Not listed":
        hold.append("H_INJURY_LISTED")

    verdict = "BLOCK" if block else ("HOLD_REQUOTE" if hold else "ELIGIBLE")
    placer_admits = (floor - EPS <= ask <= 0.99 + EPS) and width <= 0.08 + EPS
    return {
        "schema": SCHEMA,
        "ticker": leg.get("ticker"), "side": side, "kind": kind, "sport": sport,
        "game_key": leg.get("game_key"), "phase": phase, "start_utc": st,
        "ask": round(ask, 4), "bid": round(bid, 4), "mid": round(mid, 4),
        "width": round(width, 4), "floor": floor,
        "p_leg": round(mid, 4),            # always the mid; never the ask
        "floor_basis": "mid",
        "ask_only_admit": "F_ASK_ONLY_ADMIT" in flag,
        "placer_would_admit": placer_admits,
        "block": block, "hold": hold, "flag": flag, "verdict": verdict,
    }


def run_pool(pool: dict, floor: float, now_utc=None) -> list:
    gen = pool.get("generated_pt")
    out = []
    for leg in pool.get("legs", []):
        row = gate_leg(leg, floor=floor, now_utc=now_utc)
        row["pool_generated_pt"] = gen
        out.append(row)
    return out


def _self_test() -> int:
    base = {"ticker": "T", "side": "yes", "kind": "team_total", "sport": "NBA",
            "game_key": "G", "phase": "pregame", "side_ask": 0.93, "side_bid": 0.91}
    cases = [
        (dict(base), "ELIGIBLE", []),
        (dict(base, phase="live"), "BLOCK", ["B_INGAME"]),
        (dict(base, side_ask=0.95, side_bid=0.86), "BLOCK", ["B_WIDE_GT8C_PLACER_CAP"]),
        (dict(base, kind="prot_prop", side_ask=0.95, side_bid=0.94), "BLOCK", ["B_PROT_YES_LT96_OR_GT4C"]),
        (dict(base, kind="prot_prop", side_ask=0.97, side_bid=0.96), "ELIGIBLE", []),
        (dict(base, sport="NHL"), "HOLD_REQUOTE", []),
        (dict(base, side_ask=0.91, side_bid=0.85), "ELIGIBLE", []),  # ask-only admit, flagged only
        (dict(base, side_ask=0.89, side_bid=0.88), "BLOCK", ["B_ASK_BELOW_FLOOR"]),
    ]
    bad = 0
    for i, (leg, want_v, want_b) in enumerate(cases):
        r = gate_leg(leg, floor=0.90)
        ok = r["verdict"] == want_v and all(b in r["block"] for b in want_b)
        if i == 6:
            ok = ok and r["ask_only_admit"] and "F_WIDE_5_8C" in r["flag"]
        if not ok:
            bad += 1
            print("FAIL case", i, r, file=sys.stderr)
    print("self-test:", len(cases) - bad, "of", len(cases), "passed")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool")
    ap.add_argument("--floor", type=float, default=0.90)
    ap.add_argument("--out")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return _self_test()
    with open(a.pool) as fh:
        pool = json.load(fh)
    rows = run_pool(pool, a.floor, now_utc=datetime.now(timezone.utc))
    sink = open(a.out, "w") if a.out else sys.stdout
    for r in rows:
        sink.write(json.dumps(r, sort_keys=True) + "\n")
    if a.out:
        sink.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
