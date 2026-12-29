#!/usr/bin/env python3
"""CLA-484 pass 1: join CLA-457 ticket panel to CLA-453 placement quotes, then run
constant-multiple substitution counterfactuals (switch player / switch leg) with
random-substitution controls. Read-only on repo extracts; writes only beside this file.
Holdout: panel ends Dec 26, 2026 (built by CLA-457/CLA-453); no Dec 27+ rows are read."""
import json, math, random, hashlib, collections, statistics, sys
R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-484_scripts/"

TWIN_FAM = {"KXNBA3PT", "KXNBAAST", "KXNBAPRA", "KXNBAPTS", "KXNBAREB",
            "KXNFLPASSYDS", "KXNFLPASSTDS", "KXNFLREC", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLTD"}

def load(p):
    return [json.loads(l) for l in open(p)]

T = load(R + "CLA-457_scripts/tk457.jsonl")
L453 = {(r["ticket"], r["tk"]): r for r in load(R + "CLA-453_scripts/legs453.jsonl")}
L457 = {(r["ticket"], r["tk"]): r for r in load(R + "CLA-457_scripts/legs457.jsonl")}

miss_join = 0
for t in T:
    for l in t["legs"]:
        q = L453.get((t["ticket"], l["tk"]))
        s = L457.get((t["ticket"], l["tk"]))
        l["sd"] = (s or {}).get("sd") or (q or {}).get("sd")
        if q is None:
            miss_join += 1
            l["b"] = None; l["mid"] = None; l["w"] = None; l["qc"] = None
        else:
            l["b"] = q.get("b"); l["mid"] = q.get("mid"); l["w"] = q.get("w"); l["qc"] = q.get("qc")
        l["ser"] = l["tk"].split("-")[0]
        l["prot_lt96"] = l["cls"] == "PROT_FLOOR_YES" and l["a"] is not None and l["a"] < 0.96
        l["stdtwin"] = l["cls"] == "STD_PROP_YES" and l["d"] >= "2026-12-20" and l["ser"] in TWIN_FAM
        l["std_yes_any"] = l["cls"] == "STD_PROP_YES"
        l["ncaab"] = l["sport"] == "ncaab"
        l["dup"] = "PLAYER_DUP" in l["f"]

json.dump({"tickets": len(T), "legs": sum(len(t["legs"]) for t in T), "legs_without_quote_join": miss_join},
          open(OUT + "a1_join.json", "w"), indent=1)

def fold(d):
    return "A" if d <= "2026-12-17" else "B"

# ---------------------------------------------------------------- same-day pool
pool = collections.defaultdict(dict)
for t in T:
    for l in t["legs"]:
        pool[t["d"]].setdefault(l["tk"], l)

INTRINSIC = {
    "P3_prot_lt96": lambda l: l["prot_lt96"],
    "P2_stdtwin": lambda l: l["stdtwin"],
    "NCAAB": lambda l: l["ncaab"],
}

def veto_fn(variant):
    parts = variant.split("+")
    def f(l):
        for p in parts:
            if p == "P1_dup" and l["dup"]:
                return True
            if p in INTRINSIC and INTRINSIC[p](l):
                return True
        return False
    return f

def intrinsic_bad(variant):
    parts = [p for p in variant.split("+") if p in INTRINSIC]
    return lambda l: any(INTRINSIC[p](l) for p in parts) or l["prot_lt96"] or l["stdtwin"] or l["ncaab"]

def hkey(*a):
    return int(hashlib.md5("|".join(map(str, a)).encode()).hexdigest()[:12], 16)

def substitute(ticket, legs, replace_idx, bad, seed):
    """Replace legs at replace_idx with same-day pool legs: not on ticket, unit not on
    ticket (one leg per player/unit), not intrinsically vetoed, ask within 0.02 (then 0.05).
    Returns new leg list and per-replacement records."""
    keep = [l for i, l in enumerate(legs) if i not in replace_idx]
    tks = {l["tk"] for l in legs}
    units = {l["pk"] for l in keep}
    recs = []
    new = list(keep)
    for i in sorted(replace_idx):
        old = legs[i]
        target = old["a"] if old["a"] is not None else 0.92
        cands = [c for c in pool[ticket["d"]].values()
                 if c["tk"] not in tks and c["pk"] not in units and c["a"] is not None and not bad(c)
                 and not (c["dup"] and False)]
        pick = None
        for tol in (0.02, 0.05):
            cc = [c for c in cands if abs(c["a"] - target) <= tol + 1e-9]
            if cc:
                cc.sort(key=lambda c: (abs(c["a"] - target), hkey(seed, ticket["ticket"], c["tk"])))
                pick = cc[0]
                break
        recs.append({"old": old, "new": pick})
        if pick is not None:
            new.append(pick); tks.add(pick["tk"]); units.add(pick["pk"])
    return new, recs

def tstats(legs):
    miss = sum(1 for l in legs if l["y"] == 0)
    lpa = sum(-math.log(l["a"]) for l in legs if l["a"] is not None)
    priced = all(l["a"] is not None for l in legs)
    return miss, lpa, priced

def pb_clean_le1(ps):
    dp = [1.0, 0.0]
    for p in ps:
        q = 1 - p
        dp = [dp[0] * p, dp[1] * p + dp[0] * q]
    return dp[0], dp[0] + dp[1]

def run_variant(variant, control_seed=None):
    vf = veto_fn(variant)
    bad = intrinsic_bad(variant)
    out = {"variant": variant, "control_seed": control_seed, "tickets": 0, "clean_before": 0, "clean_after": 0,
           "le1_before": 0, "le1_after": 0, "rescued": 0, "broken": 0, "replaced": 0, "unfilled": 0,
           "old_hits": 0, "old_miss": 0, "new_hits": 0, "new_miss": 0, "old_ask_sum": 0.0, "new_ask_sum": 0.0,
           "d_lpa": [], "exp_clean_after_ask": 0.0, "by_fold": {"A": [0, 0, 0], "B": [0, 0, 0]},
           "rescued_tickets": []}
    for t in T:
        legs = t["legs"]
        idx = {i for i, l in enumerate(legs) if vf(l)}
        if control_seed is not None:
            k = len(idx)
            others = [i for i, l in enumerate(legs) if not vf(l) and not bad(l)]
            rnd = random.Random(hkey(control_seed, t["ticket"]))
            idx = set(rnd.sample(others, min(k, len(others))))
        m0, lpa0, _ = tstats(legs)
        new, recs = substitute(t, legs, idx, bad, control_seed if control_seed is not None else 0)
        m1, lpa1, pr1 = tstats(new)
        out["tickets"] += 1
        out["clean_before"] += m0 == 0; out["clean_after"] += m1 == 0
        out["le1_before"] += m0 <= 1; out["le1_after"] += m1 <= 1
        if m0 > 0 and m1 == 0:
            out["rescued"] += 1; out["rescued_tickets"].append(t["ticket"])
        if m0 == 0 and m1 > 0:
            out["broken"] += 1
        fo = out["by_fold"][fold(t["d"])]
        fo[0] += 1; fo[1] += (m0 > 0 and m1 == 0); fo[2] += (m1 <= 1)
        for r in recs:
            out["replaced"] += 1
            o, n = r["old"], r["new"]
            out["old_hits"] += o["y"] == 1; out["old_miss"] += o["y"] == 0
            if n is None:
                out["unfilled"] += 1
            else:
                out["new_hits"] += n["y"] == 1; out["new_miss"] += n["y"] == 0
                if o["a"] is not None:
                    out["old_ask_sum"] += o["a"]; out["new_ask_sum"] += n["a"]
        out["d_lpa"].append(lpa1 - lpa0)
        if pr1:
            out["exp_clean_after_ask"] += math.exp(-lpa1)
    out["mean_d_lpa"] = statistics.mean(out["d_lpa"]); del out["d_lpa"]
    return out

variants = ["P1_dup", "P3_prot_lt96", "P2_stdtwin", "NCAAB", "P1_dup+P3_prot_lt96+P2_stdtwin+NCAAB"]
res = []
for v in (variants if __name__ == "__main__" else []):
    r = run_variant(v)
    ctr = [run_variant(v, control_seed=s) for s in range(1, 11)]
    r["control_rescued"] = [c["rescued"] for c in ctr]
    r["control_rescued_mean"] = statistics.mean(r["control_rescued"])
    r["control_le1_after_mean"] = statistics.mean(c["le1_after"] for c in ctr)
    r["control_new_miss_mean"] = statistics.mean(c["new_miss"] for c in ctr)
    r["control_old_miss_mean"] = statistics.mean(c["old_miss"] for c in ctr)
    r["control_broken_mean"] = statistics.mean(c["broken"] for c in ctr)
    res.append(r)
    print(v, {k: r[k] for k in ("replaced", "unfilled", "old_miss", "new_miss", "rescued", "broken", "control_rescued_mean",
                                 "clean_after", "le1_before", "le1_after", "control_le1_after_mean", "mean_d_lpa", "by_fold")})
if __name__ == "__main__":
    json.dump(res, open(OUT + "a1_substitution_cf.json", "w"), indent=1)

# save joined legs for later passes
with open(OUT + "legs484.jsonl", "w") as f:
    for t in T:
        for l in t["legs"]:
            f.write(json.dumps({"ticket": t["ticket"], "d": t["d"], "tag": t["tag"], **{k: l[k] for k in (
                "tk", "sd", "a", "b", "mid", "w", "qc", "y", "cls", "sport", "game", "pk", "pl", "stat", "rp", "rgm", "st",
                "f", "prot_lt96", "stdtwin", "ncaab", "dup")}}) + "\n")
