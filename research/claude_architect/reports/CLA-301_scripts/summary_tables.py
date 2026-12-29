#!/usr/bin/env python3
"""CLA-301: small derived tables for the report (leg budget under the floor rule,
ladder dominance, dollars at stake, Dabble 16-leg read of the placed-leg shadow file).

    python3 -B -I summary_tables.py
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rfq_shadow_v2 as m  # noqa: E402

SLATE = "2026-12-27"


def main():
    T = m.read_jsonl(os.path.join(HERE, "shadow_rfq_tickets_%s_placed.jsonl" % SLATE))
    L = m.read_jsonl(os.path.join(HERE, "shadow_rfq_legs_%s_placed.jsonl" % SLATE))
    out = {}
    # 1. leg budget under the floor rule
    budget = []
    for target in (50, 100, 250, 500, 1000):
        for f in (0.0007, m.FLOOR_F, 0.0019):
            need = 1 / target - f
            if need <= 0:
                budget.append({"target_gross": target, "f": round(f, 5), "posted_needed": None, "max_gross": round(1 / f)})
                continue
            posted = 1 / need
            legs = math.ceil(math.log(posted) / -math.log(0.90))
            budget.append({"target_gross": target, "f": round(f, 5), "posted_needed": round(posted),
                           "legs_at_90c": legs, "survive_at_mid_89": round(0.89 ** legs, 6),
                           "gross_return_per_usd_at_mid": round(target * 0.89 ** legs, 3),
                           "credit": round(need / (need + f), 3), "max_gross": round(1 / f)})
    out["leg_budget_floor"] = budget
    # 2. dollars
    stake = sum(t["actual"]["stake_usd"] for t in T)
    out["dollars"] = {"tickets": len(T), "staked_usd": round(stake, 2),
                      "max_payout_usd": round(sum(t["actual"]["contracts"] for t in T), 2),
                      "expected_payout_usd_at_ask": round(sum(t["actual"]["contracts"] * t["p_survive_at_ask"] for t in T), 2),
                      "expected_payout_usd_at_mid": round(sum(t["actual"]["contracts"] * t["p_survive_at_mid"] for t in T), 2),
                      "expected_payout_usd_at_p_hit": round(sum(t["actual"]["contracts"] * t["p_survive"] for t in T), 2)}
    by_rung = {}
    for t in T:
        rung = t["ticket_id"].rsplit("_", 1)[1]
        d = by_rung.setdefault(rung, {"n": 0, "stake": 0.0, "at_ask": 0.0, "at_mid": 0.0, "at_p_hit": 0.0})
        d["n"] += 1
        d["stake"] += t["actual"]["stake_usd"]
        d["at_ask"] += t["actual"]["contracts"] * t["p_survive_at_ask"]
        d["at_mid"] += t["actual"]["contracts"] * t["p_survive_at_mid"]
        d["at_p_hit"] += t["actual"]["contracts"] * t["p_survive"]
    out["by_rung"] = {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in by_rung.items()}
    # 3. ladder dominance: same payout, more legs
    dom = []
    for a in T:
        for b in T:
            if a["ticket_id"] < b["ticket_id"] and a["ticket_id"].rsplit("_", 1)[0] == b["ticket_id"].rsplit("_", 1)[0]:
                lo, hi = (a, b) if a["n_legs"] <= b["n_legs"] else (b, a)
                if abs(lo["actual"]["fill_price"] - hi["actual"]["fill_price"]) < 1e-9:
                    dom.append({"shorter": lo["ticket_id"], "longer": hi["ticket_id"],
                                "legs": [lo["n_legs"], hi["n_legs"]], "gross_mult": round(1 / lo["actual"]["fill_price"], 1),
                                "survive_ratio_at_ask": round(hi["p_survive_at_ask"] / lo["p_survive_at_ask"], 3)})
    out["same_price_pairs"] = dom
    # 4. legs with mid under 90% on the tickets built on a 90c floor
    c90 = [t for t in T if "C90" in t["ticket_id"] or "90_" in t["ticket_id"]]
    legkey = {l["leg"]: l for l in L}
    seen = {}
    for t in c90:
        for x in t["legs"]:
            seen[x["leg"]] = legkey[x["leg"]]
    out["ninety_floor_tickets"] = {"tickets": len(c90), "unique_legs": len(seen),
                                   "ask_ge_90": sum(l["ask"] >= 0.90 for l in seen.values()),
                                   "mid_ge_90": sum(l["mid"] >= 0.90 for l in seen.values()),
                                   "p_hit_ge_90": sum(l["p_hit"] >= 0.90 for l in seen.values())}
    # 5. Dabble 16-leg read
    ok = sorted([l for l in L if l["dabble_action"] == "USE_P_HIT_ONLY" and l["label"] == "L2_OK"
                 and "NEAR_CERTAIN_ASK" not in l["flags"]], key=lambda l: (-l["p_hit"], l["leg"]))
    units, games, pick = set(), {}, []
    for l in ok:
        g = l["ticker"].split("-")[1]
        if l["unit"] in units or games.get(g, 0) >= 3:
            continue
        units.add(l["unit"])
        games[g] = games.get(g, 0) + 1
        pick.append(l)
        if len(pick) == 16:
            break
    cls = {}
    for l in pick:
        cls[l["leg_class"]] = cls.get(l["leg_class"], 0) + 1
    out["dabble16"] = {"legs": len(pick), "games": len(games), "classes": cls,
                       "min_p_hit": min(l["p_hit"] for l in pick), "mean_p_hit": round(sum(l["p_hit"] for l in pick) / 16, 4),
                       "p_all_16_at_p_hit": round(math.prod(l["p_hit"] for l in pick), 4),
                       "p_all_16_at_ask": round(math.prod(l["ask"] for l in pick), 4),
                       "exp_misses": round(sum(1 - l["p_hit"] for l in pick), 3)}
    with open(os.path.join(HERE, "res_summary_tables.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
