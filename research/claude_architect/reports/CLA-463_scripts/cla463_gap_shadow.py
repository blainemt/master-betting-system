#!/usr/bin/env python3
"""CLA-463 shadow writer for the current-gaps rules (GAP-R1..R4, GAP-F1/F2).

RESEARCH ONLY. Never places orders, never sends RFQs, never opens SQLite.
Reads a pool JSON file given as an argument and writes one shadow JSONL file
under research/claude_architect/reports/CLA-463_scripts/shadow/.

NOT EXECUTED in the parallel runner (python3 is refused there). Before relying
on it, run it once in an interactive session and inspect the output.

Usage:
  python3 cla463_gap_shadow.py --pool data/prewarm_pool/placer_compat_pool.json \
      --slate 2026-12-29 --targets 50,100,250,500,1000
"""
import argparse
import datetime as dt
import json
import math
import os

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shadow")
MAX_POSTED_MULT = 500.0     # GAP-R3
TWO_SIDED_MIN_BID = 0.30    # GAP-R1 mid quality
TWO_SIDED_MAX_WIDTH = 7     # cents
Q90_MID = 0.90              # GAP-R2
Q90_MAX_WIDTH = 4           # cents
WIDE_YES_VETO = 8           # cents, GAP-R4
MODEL_OVER_FLAG = 0.05      # GAP-F1


def _f(x):
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def side_quote(leg):
    """Return (bid, ask) for the leg's own side, in dollars."""
    side = (leg.get("side") or "yes").lower()
    ask = _f(leg.get("side_ask") or leg.get("ask") or leg.get(f"{side}_ask"))
    bid = _f(leg.get("side_bid") or leg.get("bid") or leg.get(f"{side}_bid"))
    for v in ("ask", "bid"):
        val = ask if v == "ask" else bid
        if val is not None and val > 1.0:  # cents -> dollars
            if v == "ask":
                ask = val / 100.0
            else:
                bid = val / 100.0
    return bid, ask


def enrich(leg):
    side = (leg.get("side") or "yes").lower()
    bid, ask = side_quote(leg)
    width_c = None if (bid is None or ask is None) else round(100 * (ask - bid))
    two_sided = (bid is not None and ask is not None and bid >= TWO_SIDED_MIN_BID
                 and ask <= 0.99 and width_c is not None and width_c <= TWO_SIDED_MAX_WIDTH)
    mid = (ask + bid) / 2.0 if two_sided else None
    p_engine = _f(leg.get("p_engine") or leg.get("model_p"))
    cp = _f(leg.get("cal_p") or leg.get("p_cal"))
    if mid is not None:
        p_leg, p_src = mid, "mid"
    elif ask is not None:
        p_leg = min(ask, p_engine) if p_engine is not None else ask
        p_src = "UNPRICED_MID"
    else:
        p_leg, p_src = None, "NO_QUOTE"
    return {
        "ticker": leg.get("ticker"), "side": side, "bid": bid, "ask": ask,
        "width_c": width_c, "mid": mid, "p_leg": p_leg, "p_src": p_src,
        "p_engine": p_engine, "cp": cp,
        "q90": bool(mid is not None and mid >= Q90_MID and width_c <= Q90_MAX_WIDTH),
        "veto_wide_yes": bool(side == "yes" and width_c is not None and width_c >= WIDE_YES_VETO),
        "flag_model_over": bool(cp is not None and mid is not None and cp - mid >= MODEL_OVER_FLAG),
        "model90_not_q90": bool(cp is not None and cp >= 0.90 and not (mid is not None and mid >= Q90_MID)),
        "class": leg.get("class") or leg.get("cls"),
        "game": leg.get("game") or (str(leg.get("ticker", "")).split("-")[1] if "-" in str(leg.get("ticker", "")) else None),
        "entity": leg.get("entity") or leg.get("player"),
    }


def build(legs, target, caps):
    """Fewest-legs build: highest p_leg first, respecting per-game/entity caps.

    caps: dict with 'per_game' and 'per_entity'. Existing production vetoes
    (PROT 96c, NCAAB exclusion, reuse caps) must be applied to the pool
    BEFORE calling this; this function only adds GAP-R4.
    """
    usable = [l for l in legs if l["p_leg"] is not None and l["ask"] and not l["veto_wide_yes"]]
    usable.sort(key=lambda l: -l["p_leg"])
    chosen, mult, per_game, per_ent = [], 1.0, {}, {}
    for l in usable:
        if mult >= target:
            break
        g, e = l["game"], l["entity"]
        if g is not None and per_game.get(g, 0) >= caps["per_game"]:
            continue
        if e is not None and per_ent.get(e, 0) >= caps["per_entity"]:
            continue  # switch player; never a tighter rung on the same player
        chosen.append(l)
        mult *= 1.0 / l["ask"]
        per_game[g] = per_game.get(g, 0) + 1
        per_ent[e] = per_ent.get(e, 0) + 1
    return chosen, mult


def row(slate, target, chosen, mult, n_pool_legs):
    p_mid = math.prod(l["p_leg"] for l in chosen) if chosen else None
    p_ask = math.prod(l["ask"] for l in chosen) if chosen else None
    return {
        "slate_date": slate,
        "built_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "rung_target": target,
        "legs": chosen,
        "n_legs": len(chosen),
        "k_min": len(chosen),
        "excess_legs": 0,
        "reached_target": mult >= target,
        "P_mid": p_mid,
        "P_ask": p_ask,
        "ratio_ask_mid": (p_ask / p_mid) if (p_mid and p_ask) else None,
        "posted_mult_est": mult,
        "over_500x": mult > MAX_POSTED_MULT,
        "warn_low_pmid": bool(p_mid is not None and p_mid < 0.10),
        "warn_ask_mid_ratio": bool(p_mid and p_ask and p_ask / p_mid > 1.5),
        "n_q90": sum(1 for l in chosen if l["q90"]),
        "n_not_q90_model90": sum(1 for l in chosen if l["model90_not_q90"]),
        "n_flag_model_over": sum(1 for l in chosen if l["flag_model_over"]),
        "n_pool_legs": n_pool_legs,
        "would_place_live": False,
        "graded_at": None, "y_legs": None, "n_missed": None, "clean": None,
        "fill_price": None, "revenue": None,
    }


def load_pool(path):
    with open(path) as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("legs", [])
    out = []
    for x in data:
        out.append({"ticker": x, "side": "yes"} if isinstance(x, str) else x)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--slate", required=True)
    ap.add_argument("--targets", default="50,100,250,500")
    ap.add_argument("--per-game", type=int, default=3)
    ap.add_argument("--per-entity", type=int, default=1)
    a = ap.parse_args()
    legs = [enrich(l) for l in load_pool(a.pool)]
    caps = {"per_game": a.per_game, "per_entity": a.per_entity}
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, f"gap_shadow_{a.slate}.jsonl")
    with open(out, "a") as fh:
        for t in [float(x) for x in a.targets.split(",") if x]:
            if t > MAX_POSTED_MULT:
                fh.write(json.dumps({"slate_date": a.slate, "rung_target": t,
                                     "skipped": "GAP-R3 over 500x", "would_place_live": False}) + "\n")
                continue
            chosen, mult = build(legs, t, caps)
            fh.write(json.dumps(row(a.slate, t, chosen, mult, len(legs))) + "\n")
    print(out)


if __name__ == "__main__":
    main()
