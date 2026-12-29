#!/usr/bin/env python3
"""CLA-375 leg-selection lint (Verdict rules L1-L10, D1-D6). RESEARCH PROTOTYPE.

NOT EXECUTED: python3 was refused in the Claude Architect parallel runner on
Dec 27, 2026. The logic mirrors Pass G in README.md (which ran in jq). Golden
values on data/prewarm_pool/latest_pool.json (8:29 PM PT Dec 27) with
now=2026-12-28T04:42:00Z and the W1 veto off: 46 legs, 29 pass V vetoes,
22 after one-per-entity, multiple at ask 3.1, prod(mid)=0.2275, drag 0.707.
With W1 on: 19 legs, 3.02x, 0.2505, 0.756.

Read-only. GET-free: it works on a pool file only. It never places orders,
never sends RFQs and never touches any database.

Usage:
  python3 cla375_verdict_lint.py POOL.json --now 2026-12-28T04:42:00Z \
      --rung 100 --n-dabble 16 [--no-w1] [--out shadow.jsonl]
"""
from __future__ import annotations

import argparse
import json
import math
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

WIDTH_MAX = 0.0501          # L3
MID_MIN = 0.85              # L2 / L5
CORE_MAX = 0.95             # L2 core band upper edge
PROT_ASK_MIN = 0.96         # L2 standing floor
HAIRCUT_12H = 0.015         # L4 (shadow)
HAIRCUT_BAND = (0.90, 0.95) # L4 band
W1_HOURS = 3.0              # L6
MAX_PER_GAME = 3            # L8
MAX_FILLERS = 2             # L2
DABBLE_MIN_P = 0.92         # D3
# credit(M) = exp(-(B0 + BU ln M + BN ln n)), Pass D OLS on 339 tickets
B0, BU, BN = -0.781, 0.244, 0.026
UNRELIABLE = "unreliable"


def _ts(s: str) -> float:
    return datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def load_pool(path: str) -> List[Dict[str, Any]]:
    with open(path) as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("legs", [])
    out = []
    for x in data:
        if isinstance(x, str):
            x = {"ticker": x, "side": "yes"}
        out.append(x)
    return out


def entity(leg: Dict[str, Any]) -> str:
    parts = leg.get("ticker", "").split("-")
    seg = parts[2] if len(parts) > 2 else ""
    return f"{leg.get('game_key', '')}|{re.sub(r'[0-9.]+$', '', seg)}"


def lint_leg(leg: Dict[str, Any], now_ts: float, use_w1: bool = True) -> Dict[str, Any]:
    ask = leg.get("side_ask")
    bid = leg.get("side_bid")
    ask_f = 1.0 if ask is None else float(ask)
    bid_f = 0.0 if bid is None else float(bid)
    mid = ((ask or 0.0) + (bid or 0.0)) / 2.0  # matches jq: missing side -> 0
    w = ask_f - bid_f
    prot = leg.get("protected") is True
    veto: List[str] = []
    if leg.get("sport") == "NCAAB":
        veto.append("V1_ncaab")
    if leg.get("side") == "yes" and "prop" in str(leg.get("kind", "")) and not prot:
        veto.append("V2_unprot_yes_prop")
    if prot and ask is not None and ask_f < PROT_ASK_MIN:
        veto.append("V3_prot_lt96")
    if w > WIDTH_MAX:
        veto.append("V4_width_gt5c")
    if mid < MID_MIN:
        veto.append("V5_mid_lt85")
    if leg.get("phase") != "pregame":
        veto.append("V6_not_pregame")
    hrs: Optional[float] = None
    if leg.get("start_utc"):
        hrs = (_ts(leg["start_utc"]) - now_ts) / 3600.0
        if hrs < 0 and "V6_not_pregame" not in veto:
            veto.append("V6_not_pregame")
    unverified = UNRELIABLE in str(leg.get("start_source", ""))
    if use_w1 and unverified and (hrs is None or hrs < W1_HOURS):
        veto.append("W1_start_unverified")
    p_sel = leg.get("p_sel", mid)
    cands = [mid, p_sel]
    if leg.get("model_p") is not None:
        cands.append(float(leg["model_p"]))
    p_leg = min(cands)                                   # L1 + L5
    haircut = 0.0
    if hrs is not None and hrs >= 12 and HAIRCUT_BAND[0] <= mid < HAIRCUT_BAND[1]:
        haircut = HAIRCUT_12H                            # L4 (shadow)
    pr = 0 if prot else (1 if mid < CORE_MAX else 2)
    return {
        "schema": "cla375.leg.v1", "ticker": leg.get("ticker"), "side": leg.get("side"),
        "sport": leg.get("sport"), "entity": entity(leg), "game_key": leg.get("game_key"),
        "bid": bid, "ask": ask, "mid": round(mid, 4), "w": round(w, 4),
        "p_sel": p_sel, "p_late": mid, "model_p": leg.get("model_p"),
        "p_leg": round(p_leg, 4), "haircut_12h": haircut,
        "p_leg_adj": round(p_leg - haircut, 4),
        "start_utc": leg.get("start_utc"), "start_source": leg.get("start_source"),
        "start_verified": not unverified, "hrs_to_start": None if hrs is None else round(hrs, 2),
        "prot": prot, "pr": pr, "filler": (not prot and mid >= CORE_MAX),
        "veto": veto, "admitted": not veto,
    }


def one_per_entity(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    best: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        k = r["entity"]
        if k not in best or (r["pr"], -r["mid"]) < (best[k]["pr"], -best[k]["mid"]):
            best[k] = r
    return sorted(best.values(), key=lambda r: (r["pr"], -r["mid"]))


def credit(mult: float, n: int) -> float:
    return math.exp(-(B0 + BU * math.log(mult) + BN * math.log(max(n, 1))))


def build_ticket(rows: List[Dict[str, Any]], rung: float) -> Dict[str, Any]:
    """Greedy L9 capacity build: PROT 96c+, core band, then <=2 fillers; cap 3 per game."""
    per_game: Dict[str, int] = {}
    fillers = 0
    picked: List[Dict[str, Any]] = []
    ln_a = 0.0
    for r in rows:
        if ln_a >= math.log(rung):
            break
        g = r["game_key"] or ""
        if per_game.get(g, 0) >= MAX_PER_GAME:
            continue
        if r["filler"]:
            if fillers >= MAX_FILLERS:
                continue
            fillers += 1
        per_game[g] = per_game.get(g, 0) + 1
        picked.append(r)
        ln_a += -math.log(r["ask"])
    n = len(picked)
    mult = math.exp(ln_a)
    p_ticket = math.prod(r["p_leg"] for r in picked) if picked else 0.0
    p_adj = math.prod(r["p_leg_adj"] for r in picked) if picked else 0.0
    drag = math.prod(r["p_leg"] / r["ask"] for r in picked) if picked else 0.0
    cap_ok = ln_a >= math.log(rung)
    cr = credit(rung if cap_ok else max(mult, 1.0001), n)
    s_star = -math.log(cr) / n if n else None
    mean_surplus = (math.log(drag) / n) if n and drag > 0 else None
    verdict = "CAPACITY_SHORT" if not cap_ok else (
        "LOTTERY_PRICED" if (mean_surplus is not None and s_star is not None and mean_surplus < s_star) else "OK")
    return {
        "schema": "cla375.ticket.v1", "rung": rung, "n": n,
        "games": len(per_game), "max_per_game": max(per_game.values()) if per_game else 0,
        "ln_mult_ask": round(ln_a, 4), "mult_ask": round(mult, 2),
        "shortfall_nats": round(max(math.log(rung) - ln_a, 0.0), 3),
        "p_ticket": round(p_ticket, 4), "p_ticket_adj": round(p_adj, 4), "drag": round(drag, 3),
        "credit": round(cr, 3), "ev_per_dollar": round(cr * drag, 3),
        "s_star": None if s_star is None else round(s_star, 5),
        "mean_surplus": None if mean_surplus is None else round(mean_surplus, 5),
        "capacity": "OK" if cap_ok else "SHORT", "verdict": verdict,
        "legs": [r["ticker"] for r in picked],
    }


def build_dabble(rows: List[Dict[str, Any]], n_legs: int = 16) -> Dict[str, Any]:
    """D1-D3: exactly n_legs, rank by p_leg, one per entity (already), <=3 per game."""
    per_game: Dict[str, int] = {}
    picked: List[Dict[str, Any]] = []
    for r in sorted(rows, key=lambda r: -r["p_leg"]):
        if len(picked) == n_legs:
            break
        g = r["game_key"] or ""
        if per_game.get(g, 0) >= MAX_PER_GAME:
            continue
        per_game[g] = per_game.get(g, 0) + 1
        picked.append(r)
    short = [r["ticker"] for r in picked if r["p_leg"] < DABBLE_MIN_P]
    return {
        "schema": "cla375.dabble.v1", "n": len(picked), "complete": len(picked) == n_legs,
        "p_all": round(math.prod(r["p_leg"] for r in picked), 4) if picked else 0.0,
        "p_all_adj": round(math.prod(r["p_leg_adj"] for r in picked), 4) if picked else 0.0,
        "exp_misses": round(sum(1 - r["p_leg"] for r in picked), 2),
        "min_p": min((r["p_leg"] for r in picked), default=None),
        "below_floor": short, "d3_ok": not short and len(picked) == n_legs,
        "games": len(per_game),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pool")
    ap.add_argument("--now", required=True, help="UTC ISO time of the build")
    ap.add_argument("--rung", type=float, default=100.0)
    ap.add_argument("--n-dabble", type=int, default=16)
    ap.add_argument("--no-w1", action="store_true", help="reproduce Pass G (W1 off)")
    ap.add_argument("--out")
    a = ap.parse_args()
    now_ts = _ts(a.now)
    legs = load_pool(a.pool)
    rows = [lint_leg(x, now_ts, use_w1=not a.no_w1) for x in legs]
    admitted = [r for r in rows if r["admitted"]]
    ent = one_per_entity(admitted)
    flags: Dict[str, int] = {}
    for r in rows:
        for f in r["veto"]:
            flags[f] = flags.get(f, 0) + 1
    # Set-level products over the whole one-per-entity set (golden values in the
    # docstring refer to these, not to the greedy ticket, which caps fillers at 2).
    entity_set = {
        "mult_ask": round(math.exp(sum(-math.log(r["ask"]) for r in ent)), 2) if ent else 0.0,
        "p_mid": round(math.prod(r["mid"] for r in ent), 4) if ent else 0.0,
        "drag": round(math.prod(r["mid"] / r["ask"] for r in ent), 3) if ent else 0.0,
    }
    summary = {
        "pool_legs": len(rows), "admitted": len(admitted), "one_per_entity": len(ent),
        "entity_set": entity_set,
        "flags": flags, "ticket": build_ticket(ent, a.rung), "dabble": build_dabble(ent, a.n_dabble),
    }
    print(json.dumps(summary, indent=1))
    if a.out:
        with open(a.out, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
