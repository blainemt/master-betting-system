"""P7: replay rfq_mult_shadow.audit_ticket over every eligible graded ticket (Dec 26 and earlier),
walk-forward (curve and offsets from earlier slate dates only). Writes shadow_rfq454_replay.jsonl
(the shadow-output schema in the report) and prints aggregate checks against p4/p5.
Outcomes are attached AFTER the audit, only for scoring the replay."""
import json, math, os, sys, collections
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D)
import rfq_mult_shadow as R  # noqa: E402

T = [json.loads(l) for l in open(os.path.join(D, "tickets454.jsonl"))]
L = [json.loads(l) for l in open(os.path.join(D, "legs454.jsonl"))]
FC = json.load(open(os.path.join(D, "a3_fills_curves.json")))
fills = FC["fills"]
byT = collections.defaultdict(list)
for l in L:
    byT[l["tk"]].append(l)
target = {r["tk"]: r["T"] for r in (json.loads(x) for x in open(os.path.join(D, "a5_target_trim.jsonl")))}
U = {}
for l in L:
    if l["y"] is None or l["a"] is None or not (0.5 <= l["a"] < 0.995):
        continue
    U.setdefault((l["m"], l["s"], R.stage(l)), l)
U = sorted(U.values(), key=lambda r: r["d"])
cache = {}


def state_for(d):
    if d in cache:
        return cache[d]
    tr = [f for f in fills if f["ld"] < d]
    if len(tr) < 40:
        cache[d] = None
        return None
    beta = R.fit_curve(tr)
    off = collections.defaultdict(lambda: [0.0, 0])
    for r in U:
        if r["d"] >= d:
            break
        c = off[(r["cls"], R.stage(r), R.band(r["a"]))]
        c[0] += r["y"] - r["a"]; c[1] += 1
    cache[d] = (beta, dict(off))
    return cache[d]


out = []
agg = collections.Counter()
flagc = collections.Counter()
for t in T:
    legs = byT[t["tk"]]
    if not t["A"] or t["cashed"] or not t["stake"] or not t["contracts"] or any(l["a"] is None or l["y"] is None for l in legs):
        continue
    st_ = state_for(t["ld"])
    if st_ is None:
        continue
    beta, off = st_
    a = R.audit_ticket(legs, target.get(t["tk"]), beta, off, stake=t["stake"])
    row = {"schema": "cla454_rfq_mult_shadow_v1", "ticket": t["tk"], "tag": t["tag"], "slate": t["ld"], **a}
    # scoring only (not visible to the audit)
    keep = set(row["trim"])
    row["outcome"] = {"won_actual": t["won_legs"],
                      "won_after_trim": all(l["y"] == 1 for l in legs if (l["m"] + ":" + l["s"]) not in keep),
                      "actual_fill": round(t["contracts"] / t["stake"], 2)}
    out.append(row)
    agg["n"] += 1
    agg["won0"] += int(t["won_legs"]); agg["won1"] += int(row["outcome"]["won_after_trim"])
    agg["e0"] += a["e_back_per_1_before"] * t["stake"]; agg["e1"] += a["e_back_per_1_after"] * t["stake"]
    agg["stake"] += t["stake"]
    for k, v in a["flags"].items():
        flagc[k] += int(v)
    for lg in a["legs"]:
        for f in lg["flags"]:
            flagc["leg:" + f] += 1
with open(os.path.join(D, "shadow_rfq454_replay.jsonl"), "w") as fh:
    for r in out:
        fh.write(json.dumps(r) + "\n")
print({"tickets": agg["n"], "won_actual": agg["won0"], "won_after_trim": agg["won1"],
       "E_back_per_$_before(curve)": round(agg["e0"] / agg["stake"], 3), "E_back_per_$_after(curve)": round(agg["e1"] / agg["stake"], 3)})
print(dict(flagc))
