"""CLA-435 s07: counterfactuals restricted to leg classes that current standing orders still allow on
Kalshi tickets (PROT YES floors, moneyline YES, tail-total NO boosters, alt-spread NO; no NCAAB, no
player NO ceilings, no unprotected YES props), with the within-date placebo from s03.
"""
import json, random, collections

S = "research/claude_architect/reports/CLA-435_scripts/"
T3 = 0.4307
L0 = [json.loads(l) for l in open(S + "legs435.jsonl")]
for r in L0:
    r["g"] = r["game"] or r["tk"]
PERMITTED = ("PROT_FLOOR_YES", "MONEYLINE_YES", "TAIL_TOTAL_NO", "ALT_SPREAD_NO", "TOTAL_FLOOR_YES")
TK = collections.defaultdict(list)
for r in L0:
    TK[r["ticket"]].append(r)
gz = {(r["sport"], r["d"], r["g"]): r["z"] for r in L0 if r["z"] is not None}
groups = collections.defaultdict(list)
for k in gz:
    groups[k[:2]].append(k[2])

RULES = {
    "P1_low_crew_veto_PROT_floor": lambda l, z: l["cls"] == "PROT_FLOOR_YES" and z < -T3,
    "P2_high_crew_veto_PROT_floor": lambda l, z: l["cls"] == "PROT_FLOOR_YES" and z > T3,
    "P3_high_crew_veto_tail_NO_nba_nhl": lambda l, z: l["cls"] == "TAIL_TOTAL_NO" and l["sport"] in ("nba", "nhl") and z > T3,
    "P4_low_crew_veto_total_floor_YES_nba_nhl": lambda l, z: l["cls"] == "TOTAL_FLOOR_YES" and l["sport"] in ("nba", "nhl") and z < -T3,
}


def ev(zm, f):
    resc = vet = mr = wr = 0
    exc = 0.0
    for t, legs in TK.items():
        miss = sum(1 for l in legs if l["y"] == 0)
        v = [l for l in legs if l["sport"] != "ncaab" and l["a"] is not None and l["y"] in (0, 1)
             and zm.get((l["sport"], l["d"], l["g"])) is not None and f(l, zm[(l["sport"], l["d"], l["g"])])]
        if not v:
            continue
        vet += len(v)
        mr += sum(1 for l in v if l["y"] == 0)
        wr += sum(1 for l in v if l["y"] == 1)
        exc += sum(l["a"] - l["y"] for l in v)
        if miss and miss == sum(1 for l in v if l["y"] == 0):
            resc += 1
    return {"vetoed": vet, "miss_removed": mr, "win_removed": wr, "excess": round(exc, 2), "rescued": resc}


random.seed(4357)
out = {}
for nm, f in RULES.items():
    o = ev(gz, f)
    dr = []
    for _ in range(300):
        zm = {}
        for key, gl in groups.items():
            zs = [gz[key + (g,)] for g in gl]
            random.shuffle(zs)
            zm.update({key + (g,): z for g, z in zip(gl, zs)})
        dr.append(ev(zm, f))
    o["placebo_excess_mean"] = round(sum(d["excess"] for d in dr) / len(dr), 2)
    o["p_excess"] = round(sum(1 for d in dr if d["excess"] >= o["excess"]) / len(dr), 3)
    o["placebo_rescued_mean"] = round(sum(d["rescued"] for d in dr) / len(dr), 2)
    o["p_rescued"] = round(sum(1 for d in dr if d["rescued"] >= o["rescued"]) / len(dr), 3)
    out[nm] = o
    print(nm, o)
json.dump(out, open(S + "out_s07.json", "w"), indent=1)
