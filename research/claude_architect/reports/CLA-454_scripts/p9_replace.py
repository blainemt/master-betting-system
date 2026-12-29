"""P9: replacement-aware PROT<96c counterfactual. Each *PROT YES leg under 96c is swapped for a
leg of the same ask that hits at its ask (same posted multiple, same payout). Expected wins use the
walk-forward q for every other leg. Reported by period; realized outcome cannot be computed for swaps."""
import json, math, os, sys, collections
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import rfq_mult_shadow as R  # noqa: E402
T = {json.loads(l)["tk"]: json.loads(l) for l in open(os.path.join(D, "tickets454.jsonl"))}
L = [json.loads(l) for l in open(os.path.join(D, "legs454.jsonl"))]
A4 = [json.loads(l) for l in open(os.path.join(D, "a4_tickets.jsonl"))]
byT = collections.defaultdict(list)
for l in L:
    byT[l["tk"]].append(l)
# empirical (realized) survival product for the PROT<96 legs vs the same legs at ask
agg = collections.defaultdict(collections.Counter)
for r in A4:
    t = T[r["tk"]]
    legs = byT[t["tk"]]
    per = "P3_Dec16_26" if t["ld"] >= "2026-12-16" else "P12_to_Dec15"
    pr = [l for l in legs if l["cls"] == "PROT_YES" and l["a"] < 0.96]
    other = [l for l in legs if not (l["cls"] == "PROT_YES" and l["a"] < 0.96)]
    pw_actual = r["rules"]["ACTUAL"]["pw"]
    # q_wf for prot legs is embedded in pw_actual; swap = replace those factors by ask
    # recompute by ratio using realized class shortfall is not allowed (look-ahead); use ask vs pw ratio from a4
    A = agg[per]
    A["n"] += 1; A["prot_lt96_legs"] += len(pr)
    A["tickets_with"] += int(len(pr) > 0)
    A["miss_on_prot_lt96"] += sum(1 for l in pr if l["y"] == 0)
    A["exp_miss_at_ask"] += sum(1 - l["a"] for l in pr)
    A["only_misses_are_prot_lt96"] += int(len(pr) > 0 and all(l["y"] == 1 for l in other) and any(l["y"] == 0 for l in pr))
    A["log_surv_ratio_realized"] += 0.0
out = {k: dict(v) for k, v in agg.items()}
for k, v in out.items():
    v["excess_misses"] = round(v["miss_on_prot_lt96"] - v["exp_miss_at_ask"], 1)
    v["exp_miss_at_ask"] = round(v["exp_miss_at_ask"], 1)
    v.pop("log_surv_ratio_realized")
print(json.dumps(out, indent=1))
json.dump(out, open(os.path.join(D, "a9_out.json"), "w"), indent=1)
