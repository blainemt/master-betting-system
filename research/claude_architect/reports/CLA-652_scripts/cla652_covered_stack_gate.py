#!/usr/bin/env python3
"""CLA-652 shadow stage: the "already covered" live/sharp checks, as one pre-placement gate.

RESEARCH / SHADOW ONLY. Reads a prewarm pool JSON (quotes only), writes shadow rows.
Never places orders, never sends RFQs, never opens SQLite, never reads secrets.

NOT EXECUTED in the CLA-652 runner (python3 needed approval). It is a port of the jq
stage in README.md ("Shadow stage"); before any use, run it on
data/prewarm_pool/latest_pool.json from 2026-12-28 04:31 PT and diff its verdicts
against shadow_cla652_pool_20261228_0431.jsonl (expected: BLOCK 140, ELIGIBLE 23,
HOLD_REQUOTE 8, 14 non-blocked games).

Usage:
  python3 cla652_covered_stack_gate.py --pool data/prewarm_pool/latest_pool.json \
      --floor 0.90 --out /path/to/shadow.jsonl
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Iterable

SCHEMA = "cla652.covered_stack.v1"
EPS = 1e-4

# Thresholds come from earlier briefs; none is fitted in CLA-652.
MAX_WIDTH = 0.05          # A1/A4: wide asks overstate; CLA-125 filter quotes under 5c
MIN_BID = 0.30            # CLA-637 one-sided book trap; A4 bid<0.30 legs hit 0.32-0.36
PROT_MIN_ASK = 0.96       # B1 L2: *PROT YES under 96c hit 0.821 vs ask 0.883
PROT_MAX_WIDTH = 0.04     # preplacement_gate OOS_MAX_SPREAD
HOLD_FLAGS = {"F_INJURY_LISTED", "F_NEEDS_BP85_GOALIE_CONFIRM"}


def _f(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def gate_leg(leg: dict, floor: float, generated_pt: Any = None) -> dict:
    ask = _f(leg.get("side_ask"))
    bid = _f(leg.get("side_bid"), 0.0)
    mid = (ask + bid) / 2.0
    width = ask - bid

    block: list[str] = []
    if leg.get("phase") != "pregame":
        block.append("B_INGAME")                      # CLA-644: live legs hit ~85% whatever the ask
    if width > MAX_WIDTH + EPS:
        block.append("B_WIDE_GT5C")
    if bid < MIN_BID:
        block.append("B_ONE_SIDED_BID_LT30")
    if leg.get("kind") == "prot_prop" and leg.get("side") == "yes" and (
            ask < PROT_MIN_ASK - EPS or width > PROT_MAX_WIDTH + EPS):
        block.append("B_PROT_YES_LT96_OR_GT4C")
    if mid < floor - EPS:
        block.append("B_MID_BELOW_FLOOR")             # A3: probability floor is checked on the mid

    flag: list[str] = []
    if leg.get("sharp_age_min") is not None:
        flag.append("F_SHARP_AGE_IS_CACHE_AGE")       # prewarm_pool.py:597 uses file mtime
    if "book_last_update" not in leg:
        flag.append("F_NO_BOOK_STAMP")
    if leg.get("prob_stale_pregame"):
        flag.append("F_PREGAME_P_STALE")
    if leg.get("sport") == "NHL":
        flag.append("F_NEEDS_BP85_GOALIE_CONFIRM")
    if (leg.get("injury_status") or "Not listed") != "Not listed":
        flag.append("F_INJURY_LISTED")

    price_ok = not ({"B_WIDE_GT5C", "B_ONE_SIDED_BID_LT30"} & set(block))
    if block:
        verdict = "BLOCK"
    elif HOLD_FLAGS & set(flag):
        verdict = "HOLD_REQUOTE"
    else:
        verdict = "ELIGIBLE"

    return {
        "schema": SCHEMA,
        "pool_generated_pt": generated_pt,
        "ticker": leg.get("ticker"),
        "side": leg.get("side"),
        "kind": leg.get("kind"),
        "sport": leg.get("sport"),
        "game_key": leg.get("game_key"),
        "phase": leg.get("phase"),
        "start_utc": leg.get("start_utc"),
        "ask": leg.get("side_ask"),
        "bid": leg.get("side_bid") if leg.get("side_bid") is not None else 0,
        "mid": round(mid, 3),
        "width": round(width, 3),
        "p_leg": round(mid, 3) if price_ok else None,
        "model_p": leg.get("model_p"),
        "sharp_p": leg.get("sharp_p"),
        "rank_p": leg.get("rank_p"),
        "floor": floor,
        "block": block,
        "flag": flag,
        "verdict": verdict,
    }


def gate_pool(pool: dict, floor: float) -> list[dict]:
    gen = pool.get("generated_pt")
    legs: Iterable[dict] = pool.get("legs") if isinstance(pool, dict) else pool
    return [gate_leg(l, floor, gen) for l in legs]


def summarize(rows: list[dict]) -> dict:
    out: dict = {"n": len(rows), "verdict": {}, "blocks": {}, "flags": {}}
    for r in rows:
        out["verdict"][r["verdict"]] = out["verdict"].get(r["verdict"], 0) + 1
        for b in r["block"]:
            out["blocks"][b] = out["blocks"].get(b, 0) + 1
        for f in r["flag"]:
            out["flags"][f] = out["flags"].get(f, 0) + 1
    out["elig_games"] = len({r["game_key"] for r in rows if r["verdict"] != "BLOCK"})
    return out


def _self_test() -> None:
    base = {"phase": "pregame", "kind": "spread", "side": "no", "sport": "NBA",
            "side_ask": 0.97, "side_bid": 0.95, "game_key": "G1", "injury_status": "Not listed"}
    assert gate_leg(base, 0.90)["verdict"] == "ELIGIBLE"
    assert "B_WIDE_GT5C" in gate_leg(dict(base, side_bid=0.90), 0.90)["block"]
    # ask clears the floor, mid does not
    r = gate_leg(dict(base, side_ask=0.91, side_bid=0.88), 0.90)
    assert r["block"] == ["B_MID_BELOW_FLOOR"], r
    prot = dict(base, kind="prot_prop", side="yes", side_ask=0.95, side_bid=0.94)
    assert "B_PROT_YES_LT96_OR_GT4C" in gate_leg(prot, 0.90)["block"]
    assert gate_leg(dict(base, sport="NHL"), 0.90)["verdict"] == "HOLD_REQUOTE"
    assert gate_leg(dict(base, phase="live"), 0.90)["block"] == ["B_INGAME"]
    one_sided = gate_leg(dict(base, side_ask=0.96, side_bid=0.05), 0.40)
    assert "B_ONE_SIDED_BID_LT30" in one_sided["block"] and one_sided["p_leg"] is None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pool", required=False)
    ap.add_argument("--floor", type=float, default=0.90)
    ap.add_argument("--out")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        _self_test()
        print("self-test ok")
        return
    pool = json.loads(Path(a.pool).read_text())
    rows = gate_pool(pool, a.floor)
    if a.out:
        Path(a.out).write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows))
    print(json.dumps(summarize(rows), sort_keys=True))


if __name__ == "__main__":
    main()
