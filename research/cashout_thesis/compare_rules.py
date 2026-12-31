#!/usr/bin/env python3
"""GB-218: score the preregistered candidate rules on backfilled actual cash-outs."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rules  # noqa
from decision import decide  # noqa

d = json.loads((HERE / "backfill_sold.json").read_text())
rows = d["sold_tickets"]
prov = json.loads((HERE / "provisional_holds.json").read_text()) if (HERE / "provisional_holds.json").exists() else {}
for r in rows:
    ph = prov.get(r["ticket"])
    if r.get("hold_paid") is None and ph and ph.get("hold_paid") is not None:
        r["hold_paid"] = ph["hold_paid"]
        r["hold_outcome"] = ph["outcome"]
        r["hold_source"] = ph.get("source")
graded = [r for r in rows if r.get("hold_paid") is not None and r.get("our_ticket_p") is not None]
pending = [r for r in rows if r.get("hold_paid") is None]


def context(r):
    legs = [l for l in r["legs"] if l["state"] not in ("won", "lost")]
    return len(legs), None


out = {"n_sold": len(rows), "n_graded": len(graded), "n_pending_settlement": len(pending), "rules": {}}
for name in rules.RULES:
    deltas = []
    fired = []
    for r in graded:
        lr, ml = context(r)
        dead = any(l.get("p") is not None and l["p"] <= 0.35 and l["state"] == "open" for l in r["legs"])
        co = rules.rule(name, r["our_ticket_p"], r["cashout_net"], r["contracts"], r["stake"], lr, ml, dead)
        if co:
            dl = r["cashout_net"] - r["hold_paid"]
            deltas.append(dl)
            fired.append((r["ticket"], round(dl, 2), r["hold_outcome"]))
    total = sum(deltas)
    mean = total / len(deltas) if deltas else 0.0
    # one-sided bootstrap p for mean > 0
    p = None
    if len(deltas) >= 2:
        rng = random.Random(218)
        cnt = 0
        B = 10000
        for _ in range(B):
            s = [deltas[rng.randrange(len(deltas))] for _ in deltas]
            if sum(s) / len(s) <= 0:
                cnt += 1
        p = cnt / B
    out["rules"][name] = {"n_cashout": len(deltas), "total_delta": round(total, 2), "mean_delta": round(mean, 2),
                          "boot_p": p, "fired": fired,
                          "cashed_winners": sum(1 for f in fired if f[2] == "won")}

# New shadow default H9 (PREREG_ADDENDUM_2.md)
deltas = []
fired = []
for r in graded:
    dflt = decide({"stake": r["stake"], "payout": r["contracts"]}, r["legs"],
                  {"bid": r.get("sell_price"), "net": r["cashout_net"], "source": "actual_cashout_fill"})
    if dflt["decision"] == "CASH_OUT":
        dl = r["cashout_net"] - r["hold_paid"]
        deltas.append(dl)
        fired.append((r["ticket"], round(dl, 2), r["hold_outcome"], dflt["reason_code"]))
total = sum(deltas)
p = None
if len(deltas) >= 2:
    rng = random.Random(218)
    cnt = 0
    for _ in range(10000):
        if sum(deltas[rng.randrange(len(deltas))] for _ in deltas) <= 0:
            cnt += 1
    p = cnt / 10000
out["default_rule"] = "H9"
out["rules"]["SHADOW_DEFAULT"] = {"n_cashout": len(deltas), "total_delta": round(total, 2),
    "mean_delta": round(total / len(deltas), 2) if deltas else 0.0, "boot_p": p, "fired": fired,
    "cashed_winners": sum(1 for f in fired if f[2] in ("won", "scalar"))}

# agreement with Blaine on near-max cash-outs (ratio >= 0.80), including unsettled ones
near = [r for r in rows if (r.get("cashout_ratio_of_max") or 0) >= 0.80 and r.get("our_ticket_p") is not None]
agree = {}
for name in rules.RULES:
    a = 0
    for r in near:
        lr, ml = context(r)
        dead = any(l.get("p") is not None and l["p"] <= 0.35 and l["state"] == "open" for l in r["legs"])
        a += bool(rules.rule(name, r["our_ticket_p"], r["cashout_net"], r["contracts"], r["stake"], lr, ml, dead))
    agree[name] = f"{a}/{len(near)}"
out["near_max_agreement_with_blaine"] = agree
out["near_max_examples"] = [{"ticket": r["ticket"], "ratio": r["cashout_ratio_of_max"], "our_p": r["our_ticket_p"],
                             "cashout_net": r["cashout_net"], "hold_paid": r["hold_paid"], "outcome": r["hold_outcome"]} for r in near]
(HERE / "rule_comparison.json").write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != "near_max_examples"}, indent=1))
for e in out["near_max_examples"]:
    print(e)
