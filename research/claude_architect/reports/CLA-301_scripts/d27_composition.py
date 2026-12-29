#!/usr/bin/env python3
"""CLA-301 exploratory pass: composition and price of each placed ticket.

Placement-time fields only (receipts_placement.jsonl). Prints one line per
ticket for a slate: posted product, fill price, additive gap, composition.

    python3 -B -I d27_composition.py <receipts_placement.jsonl> <slate>
"""
import json
import math
import sys
from collections import Counter
from datetime import datetime


def epoch(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def main(path, slate):
    for line in open(path):
        t = json.loads(line)
        if t.get("slate_date") != slate and not t["file"].startswith(slate):
            continue
        legs = t["legs"]
        if any(l["side_ask"] is None for l in legs) or not t.get("fill_price"):
            continue
        A = math.prod(l["side_ask"] for l in legs)
        P = t["fill_price"]
        games = Counter(l["game_key"] or l["ticker"].split("-")[1] for l in legs)
        types = Counter((l.get("leg_type") or l.get("kind") or "?") + ":" + l["side"] for l in legs)
        sports = Counter(l["sport"] for l in legs)
        t0 = epoch(t["ts_pt"])
        starts = [epoch(l["start_utc"]) for l in legs if l.get("start_utc")]
        bids = [l["side_bid"] for l in legs if l.get("side_bid") is not None]
        mids = [(l["side_ask"] + l["side_bid"]) / 2 for l in legs if l.get("side_bid") is not None]
        out = {
            "f": t["file"][11:-5], "ts": t["ts_pt"][11:19], "n": len(legs), "games": len(games),
            "max_pg": max(games.values()), "n_yes": sum(l["side"] == "yes" for l in legs),
            "n_prot": sum(bool(l.get("protected")) for l in legs),
            "posted": round(1 / A, 1), "P": P, "gross": round(1 / P, 1),
            "ftf": round(A / P, 3), "ln_rho": round(math.log(P / A), 3), "gap": round(P - A, 5),
            "mean_ask": round(sum(l["side_ask"] for l in legs) / len(legs), 4),
            "min_ask": min(l["side_ask"] for l in legs),
            "n99": sum(l["side_ask"] >= 0.99 for l in legs),
            "mean_w": round(sum(l["side_ask"] - l["side_bid"] for l in legs if l.get("side_bid") is not None) / max(len(bids), 1), 4),
            "mid_prod_mult": round(1 / math.prod(mids), 1) if len(mids) == len(legs) else None,
            "mins_to_first_start": round((min(starts) - t0) / 60) if starts else None,
            "sports": dict(sports), "types": dict(types),
        }
        print(json.dumps(out))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
