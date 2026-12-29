#!/usr/bin/env python3
"""Run lsr812 on one prewarm pool build (prices only) and report rung feasibility.

Usage: python3 run_pool_shadow.py <pool.json> <out.jsonl>
Boosters in the pool carry sharp_p from the Odds API line model, so p_use =
min(mid, sharp_p); no sigma history is needed (line_now is not in the pool).
"""
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("lsr812", os.path.join(HERE, "lsr812_shadow.py"))
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()


def adapt(l, gen):
    kind = l.get("kind")
    fam = {"team_total": "total", "spread": "margin"}.get(kind) if l.get("side") == "no" else None
    return {"ticker": l["ticker"], "side": l.get("side", "yes"), "sport": l.get("sport"),
            "leg_type": "player_prop" if kind == "prot_prop" else l.get("leg_type"),
            "family": fam, "protected": bool(l.get("protected")), "player": l.get("player"),
            "game_key": l.get("game_key"), "ask_now": l["side_ask"], "bid_now": l["side_bid"],
            "best_p_now": l.get("best_p") if l.get("prob_source") in ("model", "sharp") else None,
            "lead_min": (ts(l["start_utc"]) - gen) / 60 if l.get("start_utc") else None,
            "strike": l.get("line"), "line_now": None, "upper_tail": True}


def main(pool_path, out_path):
    q = json.load(open(pool_path))
    gen = ts(q["generated_pt"])
    legs = [adapt(l, gen) for l in q["legs"] if l.get("side_ask") is not None and l.get("side_bid") is not None]
    sig = L.WalkForwardSigma()
    rows = L.apply_caps([L.score_leg(x, sig) for x in legs], legs)
    with open(out_path, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    from collections import Counter
    print("generated", q["generated_pt"], "legs", len(rows))
    print("verdicts", dict(Counter(r["verdict"] for r in rows)))
    tags = Counter(t for r in rows for t in r["tags"])
    print("tags", dict(tags.most_common()))
    passed = [r for r in rows if r["verdict"] == "PASS"]
    print("PASS by sport/type", dict(Counter((r["sport"], r["leg_type"]) for r in passed)))
    for t in (100, 250, 500, 1000):
        print(json.dumps(L.rung_feasibility(rows, t)))
    hold_ok = [r for r in rows if r["verdict"] == "HOLD" and not any(x.startswith("BLOCK") for x in r["tags"])]
    print("HOLD (lead > 12 h, otherwise clean):", len(hold_ok))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
