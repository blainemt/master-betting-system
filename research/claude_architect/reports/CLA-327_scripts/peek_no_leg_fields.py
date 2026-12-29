#!/usr/bin/env python3
"""Print the pre-bet field names (not values of any settlement field) of one NO threes leg
on a Dec 27 NO90 ticket, to see how the placer labelled it."""
import json

d = json.load(open("/workspace/master-betting/data/real_bets/2026-12-27_D27_NBA_NO90_250X.json", encoding="utf-8"))
top = {k: d.get(k) for k in ("tag", "ts_pt", "protected_picks", "prot_legs", "n_legs", "target_multiple",
                             "requested_stake", "all_in", "prebet_audit_verdict", "decision")}
print(top)
for l in d["legs"]:
    if l.get("series") == "KXNBA3PTPROT" and l.get("side") == "no":
        keep = {k: v for k, v in l.items() if k in ("ticker", "side", "title", "kind", "leg_type", "protected",
                                                    "side_ask", "side_bid", "model_p", "rung", "phase", "start_utc",
                                                    "injury_status") or "owner" in k or "request" in k}
        print(sorted(l.keys()))
        print(keep)
        break
kinds = {}
for l in d["legs"]:
    k = (l.get("series"), l.get("side"), l.get("kind"), l.get("leg_type"))
    kinds[k] = kinds.get(k, 0) + 1
for k, v in sorted(kinds.items(), key=lambda x: -x[1]):
    print(v, k)
