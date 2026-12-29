#!/usr/bin/env python3
"""CLA-729 leg-selection v3 (shadow prototype; UNEXECUTED in the research runner).

Line-for-line port of the jq gate in README.md (which *was* run: 12/12 fixtures,
two pool snapshots). Research only: reads a pool JSON, writes shadow JSONL. It never
places orders, sends RFQs, touches SQLite or imports the live placer.

Usage:
  python3 cla729_leg_select_v3.py --self-test
  python3 cla729_leg_select_v3.py --pool data/prewarm_pool/latest_pool.json --floor 0.90 \
      --out research/claude_architect/reports/CLA-729_scripts/shadow_v3_latest.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

SCHEMA = "cla729.leg_select.v3"
CORE_LIVE = {"NBA", "NFL", "NHL", "MLB", "NCAAF"}  # NCAAB stays excluded on live tickets
PROP_KINDS = {"prot_prop", "player_prop"}
EPS = 1e-4


def gate_leg(leg: dict, floor: float = 0.90) -> dict:
    ask = float(leg.get("side_ask") or 0.0)
    bid = float(leg.get("side_bid") or 0.0)
    mid = (ask + bid) / 2.0
    wid = ask - bid
    kind = leg.get("kind")
    side = leg.get("side")
    is_prop = kind in PROP_KINDS
    pk = str(leg.get("ticker", "")).split("-")[2] if is_prop and str(leg.get("ticker", "")).count("-") >= 2 else None
    block = []
    if leg.get("phase") != "pregame":
        block.append("B_INGAME")
    if (leg.get("sport") or "") not in CORE_LIVE:
        block.append("B_NONCORE_OR_NCAAB")
    if wid > 0.08 + EPS:
        block.append("B_WIDE_GT8C")
    if ask > 0.99 + EPS:
        block.append("B_ASK_GT99")
    if ask < floor - EPS:
        block.append("B_ASK_BELOW_FLOOR")
    if kind == "prot_prop" and side == "yes" and (ask < 0.96 - EPS or wid > 0.04 + EPS):
        block.append("B_PROT_YES_LT96_OR_GT4C")
    if is_prop and side == "no":
        block.append("B_PLAYER_NO_CEILING")
    if kind == "player_prop" and side == "yes":
        block.append("B_YES_PROP_NOT_PROT")
    hold = []
    if leg.get("sport") == "NHL":
        hold.append("H_NHL_GOALIES_UNCONFIRMED")
    if (leg.get("injury_status") or "Not listed") != "Not listed":
        hold.append("H_INJURY_LISTED")
    flag = []
    if mid < floor - EPS:
        flag.append("F_ASK_ONLY_ADMIT")
    if 0.05 + EPS < wid <= 0.08 + EPS:
        flag.append("F_WIDE_5_8C")
    if block:
        verdict = "BLOCK"
    elif hold:
        verdict = "HOLD_REQUOTE"
    elif "F_ASK_ONLY_ADMIT" in flag:
        verdict = "DEMOTE"
    else:
        verdict = "ELIGIBLE"
    return {
        "schema": SCHEMA, "ticker": leg.get("ticker"), "side": side, "kind": kind,
        "sport": leg.get("sport"), "game_key": leg.get("game_key"), "player_key": pk,
        "phase": leg.get("phase"), "start_utc": leg.get("start_utc"),
        "ask": ask, "bid": bid, "mid": round(mid, 3), "width": round(wid, 3), "floor": floor,
        "p_leg": round(mid, 3), "floor_basis": "mid", "width_tax": round(math.log(ask / mid), 5) if mid > 0 else None,
        "block": block, "hold": hold, "flag": flag, "verdict": verdict,
    }


def build_ticket(gated: list, k: int, nhl_game_cap: int = 2, other_game_cap: int = 2,
                 include_demoted: bool = False) -> list:
    """Rank ELIGIBLE (then DEMOTE if allowed) by mid desc, width asc; 1 prop leg per player;
    <= 2 legs per game (NHL: evidence-backed; other sports: exposure default, may be 3).
    A capped player is skipped (switch player, never a tighter rung)."""
    ok = [g for g in gated if g["verdict"] == "ELIGIBLE"]
    if include_demoted:
        ok += [g for g in gated if g["verdict"] == "DEMOTE"]
    ok.sort(key=lambda g: (g["verdict"] != "ELIGIBLE", -g["mid"], g["width"], str(g["ticker"])))
    out, players, games = [], set(), {}
    for g in ok:
        if len(out) >= k:
            break
        if g["player_key"] and g["player_key"] in players:
            continue
        cap = nhl_game_cap if g["sport"] == "NHL" else other_game_cap
        if games.get(g["game_key"], 0) >= cap:
            continue
        out.append(g)
        if g["player_key"]:
            players.add(g["player_key"])
        games[g["game_key"]] = games.get(g["game_key"], 0) + 1
    return out


def ticket_summary(legs: list) -> dict:
    pa = math.prod(l["ask"] for l in legs) if legs else None
    pm = math.prod(l["mid"] for l in legs) if legs else None
    return {"n": len(legs), "prod_ask": pa, "prod_mid": pm,
            "posted_x": (1 / pa) if pa else None, "fair_x_mid": (1 / pm) if pm else None,
            "efficiency": (pm / pa) if pa else None,
            "width_tax": sum(math.log(l["ask"] / l["mid"]) for l in legs) if legs else None}


def rung_feasible(gated: list, posted_target: float) -> dict:
    """RUNG_INFEASIBLE when every non-blocked leg together cannot reach the posted target."""
    nb = [g for g in gated if g["verdict"] != "BLOCK"]
    pa = math.prod(g["ask"] for g in nb) if nb else 1.0
    return {"posted_max": 1 / pa, "target": posted_target, "feasible": (1 / pa) >= posted_target}


def _self_test(fixture_path: Path) -> int:
    doc = json.loads(fixture_path.read_text())
    fails = 0
    for leg in doc["legs"]:
        got = gate_leg(leg, 0.90)["verdict"]
        if got != leg["expect"]:
            fails += 1
            print("FAIL", leg["case"], "want", leg["expect"], "got", got)
    print("cases", len(doc["legs"]), "failures", fails)
    return 1 if fails else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool")
    ap.add_argument("--floor", type=float, default=0.90)
    ap.add_argument("--out")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    here = Path(__file__).resolve().parent
    if a.self_test:
        return _self_test(here / "fixtures_pool.json")
    doc = json.loads(Path(a.pool).read_text())
    legs = doc.get("legs", doc) if isinstance(doc, dict) else doc
    gated = [dict(gate_leg(l, a.floor), pool_generated_pt=doc.get("generated_pt") if isinstance(doc, dict) else None)
             for l in legs]
    if a.out:
        with open(a.out, "w") as fh:
            for g in gated:
                fh.write(json.dumps(g) + "\n")
    print(json.dumps({"n": len(gated), "dabble16_reference": ticket_summary(build_ticket(gated, 16)),
                      "rung100": rung_feasible(gated, 220.0)}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
