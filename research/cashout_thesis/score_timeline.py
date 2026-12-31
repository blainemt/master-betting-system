#!/usr/bin/env python3
"""GB-218: score candidate rules on the timeline backfill (first CASH_OUT per ticket vs holding)."""
from __future__ import annotations

import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULES = ["SHADOW_DEFAULT", "H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8"]


def boot_p(deltas, B=10000, seed=218):
    if len(deltas) < 2:
        return None
    rng = random.Random(seed)
    c = 0
    for _ in range(B):
        s = [deltas[rng.randrange(len(deltas))] for _ in deltas]
        if sum(s) / len(s) <= 0:
            c += 1
    return c / B


def bh(pvals, q=0.10):
    items = sorted([(p, k) for k, p in pvals.items() if p is not None])
    m = len(items)
    passed = set()
    kmax = 0
    for i, (p, k) in enumerate(items, 1):
        if p <= q * i / m:
            kmax = i
    for i, (p, k) in enumerate(items, 1):
        if i <= kmax:
            passed.add(k)
    return passed


def main():
    d = json.loads((HERE / "timeline_backfill.json").read_text())
    tickets = [t for t in d["tickets"] if t["n_points"]]
    graded = [t for t in tickets if t["hold_paid"] is not None]
    res = {"default_rule": "H9", "n_tickets_with_quotes": len(tickets), "n_graded": len(graded),
           "pending": [t["ticket"] for t in tickets if t["hold_paid"] is None], "rules": {}}
    pv = {}
    for rn in RULES:
        rows = []
        for t in graded:
            first = next((p for p in t["points"] if p["rules"].get(rn)), None)
            if first is None:
                rows.append({"ticket": t["ticket"], "fired": False, "delta": 0.0, "hold_outcome": t["hold_outcome"]})
                continue
            dl = first["net"] - t["hold_paid"]
            rows.append({"ticket": t["ticket"], "fired": True, "ts_pt": first["ts_pt"], "net": first["net"],
                         "ratio": first["ratio"], "our_p": first["our_ticket_p"], "reason": first["reason_code"],
                         "hold_paid": round(t["hold_paid"], 4), "hold_outcome": t["hold_outcome"],
                         "delta": round(dl, 4), "blaine_sale_point": bool(first.get("blaine_sale")),
                         "thesis": first["thesis"]})
        fired = [r for r in rows if r["fired"]]
        deltas = [r["delta"] for r in fired]
        p = boot_p(deltas)
        pv[rn] = p
        res["rules"][rn] = {
            "n_fired": len(fired),
            "total_delta": round(sum(deltas), 2),
            "mean_delta": round(sum(deltas) / len(deltas), 2) if deltas else 0.0,
            "boot_p": p,
            "fired_on_winners": sum(1 for r in fired if str(r["hold_outcome"]).startswith(("won", "scalar"))),
            "fired_on_losers": sum(1 for r in fired if r["hold_outcome"] == "lost"),
            "rows": rows,
        }
    family = bh({**{k: v for k, v in pv.items() if k != "SHADOW_DEFAULT"}, "H9": pv.get("SHADOW_DEFAULT")})
    passed = set(family)
    if "H9" in family:
        passed.add("SHADOW_DEFAULT")
    for rn in RULES:
        res["rules"][rn]["bh_pass_q10"] = rn in passed
    # Blaine's actual cash-outs vs holding, for reference
    bl = []
    for t in graded:
        if t["sold_by_blaine"] and t.get("blaine_sale"):
            sp = next((p for p in t["points"] if p.get("blaine_sale")), None)
            net = sp["net"] if sp else t["blaine_sale"]["net"] * t["contracts"] / (t["blaine_sale"].get("contracts") or t["contracts"])
            bl.append({"ticket": t["ticket"], "net": round(net, 4), "hold_paid": round(t["hold_paid"], 4),
                       "delta": round(net - t["hold_paid"], 4), "outcome": t["hold_outcome"]})
    res["blaine_actual_cashouts"] = {"n": len(bl), "total_delta": round(sum(x["delta"] for x in bl), 2), "rows": bl}
    (HERE / "timeline_scores.json").write_text(json.dumps(res, indent=1))
    print("tickets with quotes", len(tickets), "graded", len(graded), "pending", res["pending"])
    for rn in RULES:
        r = res["rules"][rn]
        print(f"{rn:15s} fired {r['n_fired']:2d} total {r['total_delta']:8.2f} mean {r['mean_delta']:7.2f} p {r['boot_p']} "
              f"winners {r['fired_on_winners']} losers {r['fired_on_losers']} BH {r['bh_pass_q10']}")
        for x in r["rows"]:
            if x["fired"]:
                print(f"      {x['ticket']:26s} {x['ts_pt'][11:19]} net {x['net']:7.2f} ratio {x['ratio']} ourp {x['our_p']} "
                      f"hold {x['hold_paid']:7.2f} {x['hold_outcome']:10s} delta {x['delta']:8.2f} {x['reason']} {'(at Blaine sale)' if x['blaine_sale_point'] else ''}")
    print("Blaine actual:", res["blaine_actual_cashouts"]["n"], "total delta", res["blaine_actual_cashouts"]["total_delta"])
    for x in bl:
        print("   ", x)


if __name__ == "__main__":
    main()
