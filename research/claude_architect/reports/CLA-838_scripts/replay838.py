"""CLA-838 constructive counterfactual: gate-only tickets built from each date's placed pregame legs.

For each date, take unique pregame legs of a tier set, keep at most `gcap` legs per game (highest est
first, ties by ask), sort by est desc, and form one ticket of k legs (k in KS) when supply allows.
Outcome = all legs hit (realized y). Multiplier = 1 / prod(ask). Variants are two-sided: the same
construction on blocked legs at matched counts shows what the blocked pool would have done.
Also: sensitivity of the CF1 upper bound to the pass-tier realized/priced ratio R.
Dates Dec 1-26 only; sealed games filtered by ticker token.
"""
import json, collections, math, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
PASS = {"A", "B", "F"}
SEALED = re.compile(r"26DEC(2[7-9]|3[01])")
rows = [json.loads(l) for l in open(os.path.join(HERE, "tl838.jsonl"))]
rows = [r for r in rows if not SEALED.search(r["leg"])]
U = {}
for r in rows:
    U.setdefault(r["leg"], r)
U = [r for r in U.values() if not r["live"]]
KS = (4, 6, 8, 10, 12, 15)


def est(r):
    return r["e2"] if r["e2"] is not None else r["a"] - 0.01


VARIANTS = {
    "v2_pass": lambda r: r["t2"] in PASS,
    "v2_pass_no_spreadNO": lambda r: r["t2"] in PASS and r["cls"] != "SPR_no",
    "v2_pass_A_F_only": lambda r: r["t2"] in ("A", "F"),
    "prot96plus_and_totalNO": lambda r: r["t2"] in PASS and (r["cls"] == "PROT_YES" or r["cls"] in ("TT_no", "GT_no")),
    "blocked_PROT_LT96": lambda r: r["t2"] == "X_PROT96",
    "blocked_UNPROT_YES": lambda r: r["t2"] == "X_UNPROT",
    "blocked_NO_CEIL": lambda r: r["t2"] == "X_CEIL",
}


def build(sel, gcap):
    res = []
    by_d = collections.defaultdict(list)
    for r in U:
        if sel(r):
            by_d[r["d"]].append(r)
    for d, L in sorted(by_d.items()):
        L = sorted(L, key=lambda r: (-est(r), -r["a"]))
        cnt = collections.Counter()
        picked = []
        for r in L:
            if cnt[r["g"]] < gcap:
                picked.append(r)
                cnt[r["g"]] += 1
        for k in KS:
            if len(picked) >= k:
                T = picked[:k]
                res.append({"d": d, "k": k, "win": int(all(x["y"] == 1 for x in T)),
                            "mult": 1 / math.prod(x["a"] for x in T),
                            "misses": sum(1 - x["y"] for x in T),
                            "exp_miss_ask": sum(1 - x["a"] for x in T)})
    return res


out = {}
for gcap in (1, 2):
    for name, sel in VARIANTS.items():
        R = build(sel, gcap)
        agg = {}
        for k in KS:
            S = [x for x in R if x["k"] == k]
            if not S:
                continue
            agg[k] = {"tickets": len(S), "wins": sum(x["win"] for x in S),
                      "mean_mult": round(sum(x["mult"] for x in S) / len(S), 2),
                      "units_back_per_1": round(sum(x["win"] * x["mult"] for x in S) / len(S), 3),
                      "misses": sum(x["misses"] for x in S),
                      "exp_miss_ask": round(sum(x["exp_miss_ask"] for x in S), 2),
                      "dates": [x["d"][5:] for x in S]}
        out[f"gcap{gcap}|{name}"] = agg

# CF1 sensitivity: blocked legs replaced at ask * R, passing legs keep realized y
cf = [json.loads(l) for l in open(os.path.join(HERE, "cf_tickets.jsonl"))]
tick = collections.defaultdict(list)
for r in rows:
    tick[r["c"][-10:]].append(r)
sens = {}
for Rv in (0.98, 0.99, 1.00, 1.01, 1.02):
    e = 0.0
    for c in cf:
        L = tick[c["c"]]
        if not c["pass_ok"]:
            continue
        e += math.prod(min(0.995, x["a"] * Rv) for x in L if x["t2"] not in PASS)
    sens[str(Rv)] = round(e, 3)
out["cf1_sensitivity_E_wins_111_tickets"] = sens

# false-pass anatomy: pass-tier pregame legs by class and ask band
fp = collections.defaultdict(lambda: [0, 0, 0.0])
for r in U:
    if r["t2"] in PASS:
        band = "98+" if r["a"] >= 0.98 else ("92-97" if r["a"] >= 0.92 else "85-91")
        k = r["cls"] + "|" + band
        fp[k][0] += 1
        fp[k][1] += r["y"]
        fp[k][2] += r["a"]
out["pass_pre_by_cls_band"] = {k: {"n": v[0], "hit": round(v[1] / v[0], 3), "ask": round(v[2] / v[0], 3)}
                               for k, v in sorted(fp.items())}
# wave duplicate exposure: legs appearing on >=3 tickets, their tier and the tickets they sank
cnt = collections.defaultdict(set)
for r in rows:
    cnt[r["leg"]].add(r["c"])
multi = [(l, len(cs)) for l, cs in cnt.items() if len(cs) >= 3]
yv = {r["leg"]: r for r in rows}
dup = collections.defaultdict(lambda: [0, 0, 0])
for l, n in multi:
    t = yv[l]["t2"] if yv[l]["t2"] in PASS else "BLOCK:" + yv[l]["t2"]
    dup[t][0] += 1
    dup[t][1] += 1 - yv[l]["y"]
    dup[t][2] += (1 - yv[l]["y"]) * n
out["dup_legs_ge3_tickets"] = {k: {"legs": v[0], "missed": v[1], "ticket_hits_from_misses": v[2]} for k, v in dup.items()}
out["dup_total"] = {"legs_ge3": len(multi), "ticket_legs_on_them": sum(n for _, n in multi),
                    "missed_legs": sum(1 - yv[l]["y"] for l, _ in multi),
                    "tickets_sunk_count": sum((1 - yv[l]["y"]) * n for l, n in multi)}
json.dump(out, open(os.path.join(HERE, "r838_replay.json"), "w"), indent=1)
