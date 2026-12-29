#!/usr/bin/env python3
"""CLA-484 pass 5: combined four-rule swap (P1 dup, P3 PROT<96, P2 std-YES twin, NCAAB) -
leg-level hit, ask, Brier for replaced vs substitute legs (and random-swap controls), per-date
stability, and hindsight dollars at the logged multiple scaled by the change in fair multiple."""
import sys, json, math, random, statistics, collections
D = "/workspace/master-betting/research/claude_architect/reports/CLA-484_scripts/"
sys.path.insert(0, D)
import a1_panel_and_counterfactuals as A

V = sys.argv[1] if len(sys.argv) > 1 else "P1_dup+P3_prot_lt96+P2_stdtwin+NCAAB"
TAG = sys.argv[2] if len(sys.argv) > 2 else "a5_combined_swap"
FILL_SLOPE = 0.33  # CLA-457 m4: log filled/fair falls 0.33 per nat above 100x fair

def fill_eff(fair):
    return math.exp(-FILL_SLOPE * max(0.0, math.log(fair / 100.0)))

def logged_mult(t):
    if t.get("yp"):
        return 1.0 / t["yp"], "fill_price"
    if t.get("fm"):
        return t["fm"], "filled_mult"
    if t.get("pm"):
        return t["pm"], "posted_mult"
    return None, None

def go(seed=None):
    vf = A.veto_fn(V); bad = A.intrinsic_bad(V)
    old, new = [], []
    per_date = collections.defaultdict(lambda: [0, 0, 0])  # tickets, le1 after, misses removed net
    dollars = {"stake": 0.0, "back_as_placed": 0.0, "back_after": 0.0, "back_after_fair_haircut": 0.0,
               "clean_after": 0, "clean_before": 0, "mult_source": collections.Counter()}
    for t in A.T:
        legs = t["legs"]
        idx = {i for i, l in enumerate(legs) if vf(l)}
        if seed is not None:
            others = [i for i, l in enumerate(legs) if not vf(l) and not bad(l)]
            rnd = random.Random(A.hkey(seed, t["ticket"], "a5"))
            idx = set(rnd.sample(others, min(len(idx), len(others))))
        nl, recs = A.substitute(t, legs, idx, bad, seed if seed is not None else 0)
        nl = nl + [r["old"] for r in recs if r["new"] is None]
        for r in recs:
            if r["new"] is not None and r["old"]["a"] is not None:
                old.append(r["old"]); new.append(r["new"])
        m0 = sum(l["y"] == 0 for l in legs); m1 = sum(l["y"] == 0 for l in nl)
        pdc = per_date[t["d"]]
        pdc[0] += 1; pdc[1] += m1 <= 1; pdc[2] += m0 - m1
        lpa0 = sum(-math.log(l["a"]) for l in legs if l["a"] is not None)
        lpa1 = sum(-math.log(l["a"]) for l in nl if l["a"] is not None)
        M, src = logged_mult(t)
        dollars["stake"] += t["stake"]
        dollars["mult_source"][src] += 1
        if M is None:
            M = math.exp(lpa0) * fill_eff(math.exp(lpa0))
        if m0 == 0:
            dollars["back_as_placed"] += t["stake"] * M; dollars["clean_before"] += 1
        if m1 == 0:
            dollars["clean_after"] += 1
            dollars.setdefault("clean_after_tickets", []).append(
                {"ticket": t["ticket"], "d": t["d"], "tag": t["tag"], "stake": t["stake"], "m0": m0, "n": len(nl),
                 "fair_after": round(math.exp(lpa1), 1), "back": round(t["stake"] * M * math.exp(lpa1 - lpa0), 2)})
            dollars["back_after"] += t["stake"] * M * math.exp(lpa1 - lpa0)
            f1 = math.exp(lpa1)
            dollars["back_after_fair_haircut"] += t["stake"] * f1 * fill_eff(f1)
    def legstats(xs):
        return {"n": len(xs), "hit": round(statistics.mean(l["y"] for l in xs), 4),
                "ask": round(statistics.mean(l["a"] for l in xs), 4),
                "brier_ask": round(statistics.mean((l["y"] - l["a"]) ** 2 for l in xs), 5),
                "hit_minus_ask_pp": round(100 * statistics.mean(l["y"] - l["a"] for l in xs), 2)}
    dollars["mult_source"] = dict(dollars["mult_source"])
    for k in ("stake", "back_as_placed", "back_after", "back_after_fair_haircut"):
        dollars[k] = round(dollars[k], 2)
    return {"replaced": legstats(old), "substitutes": legstats(new),
            "per_date": {d: {"tickets": v[0], "le1_after": v[1], "net_misses_removed": v[2]} for d, v in sorted(per_date.items())},
            "dollars": dollars}

main = go()
ctr = [go(s) for s in range(1, 11)]
summary = {"variant": V, "main": main,
           "control_mean": {
               "replaced_hit_minus_ask_pp": statistics.mean(c["replaced"]["hit_minus_ask_pp"] for c in ctr),
               "substitutes_hit_minus_ask_pp": statistics.mean(c["substitutes"]["hit_minus_ask_pp"] for c in ctr),
               "replaced_brier": statistics.mean(c["replaced"]["brier_ask"] for c in ctr),
               "substitutes_brier": statistics.mean(c["substitutes"]["brier_ask"] for c in ctr),
               "clean_after": statistics.mean(c["dollars"]["clean_after"] for c in ctr),
               "back_after": statistics.mean(c["dollars"]["back_after"] for c in ctr),
               "back_after_fair_haircut": statistics.mean(c["dollars"]["back_after_fair_haircut"] for c in ctr),
               "net_misses_removed_by_date": {d: statistics.mean(c["per_date"][d]["net_misses_removed"] for c in ctr) for d in main["per_date"]},
           }}
json.dump(summary, open(D + TAG + ".json", "w"), indent=1)
print(json.dumps(summary, indent=1))
