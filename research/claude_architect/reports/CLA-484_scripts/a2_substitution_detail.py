#!/usr/bin/env python3
"""CLA-484 pass 2: substitution counterfactual accounting.
For each variant: replaced legs (filled only) -> old hits/misses, old expected misses at ask
and mid, substitute hits/misses and expected misses; ticket misses before/after; clean and
<=1-miss counts; expected clean at ask after (calibration); same for 10 random-swap controls.
Date-clustered SE on the per-leg (y_new - y_old) - (a_new - a_old) difference."""
import sys, json, math, random, statistics, collections
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-484_scripts")
import a1_panel_and_counterfactuals as A

OUT = A.OUT

def clustered(vals_by_date):
    allv = [v for vs in vals_by_date.values() for v in vs]
    n = len(allv)
    if n == 0:
        return None, None, 0, 0
    m = sum(allv) / n
    D = len(vals_by_date)
    u = [sum(v - m for v in vs) for vs in vals_by_date.values()]
    se = math.sqrt(D / (D - 1) * sum(x * x for x in u)) / n if D > 1 else None
    return m, se, n, D

def run(variant, control_seed=None, restrict=None):
    vf = A.veto_fn(variant)
    bad = A.intrinsic_bad(variant)
    if restrict:
        vf0 = vf
        vf = lambda l: vf0(l) and restrict(l)
    rec = {"variant": variant + ("|restricted" if restrict else ""), "seed": control_seed}
    diffs = collections.defaultdict(list)
    tick = []
    o_h = o_m = n_h = n_m = unf = unf_miss = 0
    o_em_ask = n_em_ask = 0.0
    o_em_mid = n_em_mid = 0.0; nmid = 0
    for t in A.T:
        legs = t["legs"]
        idx = {i for i, l in enumerate(legs) if vf(l)}
        if control_seed is not None:
            others = [i for i, l in enumerate(legs) if not vf(l) and not bad(l)]
            rnd = random.Random(A.hkey(control_seed, t["ticket"], rec["variant"]))
            idx = set(rnd.sample(others, min(len(idx), len(others))))
        new, recs = A.substitute(t, legs, idx, bad, control_seed if control_seed is not None else 0)
        m0 = sum(l["y"] == 0 for l in legs)
        # filled-only ticket: replaced legs that found no substitute are kept (not dropped),
        # so the multiple and leg count stay fixed and an unfilled veto changes nothing.
        filled_new = list(new) + [r["old"] for r in recs if r["new"] is None]
        m1 = sum(l["y"] == 0 for l in filled_new)
        priced = all(l["a"] is not None for l in filled_new)
        p_ask = math.exp(-sum(-math.log(l["a"]) for l in filled_new)) if priced else None
        tick.append({"ticket": t["ticket"], "d": t["d"], "m0": m0, "m1": m1, "p_ask_after": p_ask,
                     "lpa_after": sum(-math.log(l["a"]) for l in filled_new if l["a"] is not None),
                     "lpa_before": sum(-math.log(l["a"]) for l in legs if l["a"] is not None)})
        for r in recs:
            o, n = r["old"], r["new"]
            if n is None:
                unf += 1; unf_miss += o["y"] == 0
                continue
            o_h += o["y"] == 1; o_m += o["y"] == 0
            n_h += n["y"] == 1; n_m += n["y"] == 0
            if o["a"] is not None:
                o_em_ask += 1 - o["a"]; n_em_ask += 1 - n["a"]
                diffs[t["d"]].append((n["y"] - o["y"]) - (n["a"] - o["a"]))
            if o.get("mid") is not None and n.get("mid") is not None:
                o_em_mid += 1 - o["mid"]; n_em_mid += 1 - n["mid"]; nmid += 1
    m, se, nn, D = clustered(diffs)
    rec.update({
        "filled": o_h + o_m, "unfilled": unf, "unfilled_misses_kept": unf_miss,
        "old_hits": o_h, "old_miss": o_m, "old_exp_miss_ask": round(o_em_ask, 1),
        "new_hits": n_h, "new_miss": n_m, "new_exp_miss_ask": round(n_em_ask, 1),
        "mid_pairs": nmid, "old_exp_miss_mid": round(o_em_mid, 1), "new_exp_miss_mid": round(n_em_mid, 1),
        "excess_gain_per_swap": m, "excess_gain_se_date": se, "swap_n_priced": nn, "dates": D,
        "tickets": len(tick),
        "clean_before": sum(x["m0"] == 0 for x in tick), "clean_after": sum(x["m1"] == 0 for x in tick),
        "le1_before": sum(x["m0"] <= 1 for x in tick), "le1_after": sum(x["m1"] <= 1 for x in tick),
        "le2_before": sum(x["m0"] <= 2 for x in tick), "le2_after": sum(x["m1"] <= 2 for x in tick),
        "rescued": sum(x["m0"] > 0 and x["m1"] == 0 for x in tick),
        "misses_before": sum(x["m0"] for x in tick), "misses_after": sum(x["m1"] for x in tick),
        "exp_clean_ask_after_priced": round(sum(x["p_ask_after"] for x in tick if x["p_ask_after"] is not None), 2),
        "priced_tickets_after": sum(x["p_ask_after"] is not None for x in tick),
        "clean_after_priced": sum(x["m1"] == 0 for x in tick if x["p_ask_after"] is not None),
        "mean_d_lpa": round(statistics.mean(x["lpa_after"] - x["lpa_before"] for x in tick), 4),
        "fold_B_le1_after": sum(x["m1"] <= 1 for x in tick if x["d"] > "2026-12-17"),
        "fold_A_le1_after": sum(x["m1"] <= 1 for x in tick if x["d"] <= "2026-12-17"),
    })
    return rec, tick

clean_only = lambda l: not (l["prot_lt96"] or l["stdtwin"] or l["ncaab"])
plan = [("P1_dup", None), ("P1_dup", clean_only), ("P3_prot_lt96", None), ("P2_stdtwin", None), ("NCAAB", None),
        ("P1_dup+P3_prot_lt96+P2_stdtwin+NCAAB", None)]
allres = []
for v, rs in plan:
    r, tick = run(v, restrict=rs)
    ctr = [run(v, control_seed=s, restrict=rs)[0] for s in range(1, 11)]
    keys = ["old_miss", "new_miss", "old_exp_miss_ask", "new_exp_miss_ask", "rescued", "le1_after", "le2_after",
            "misses_after", "clean_after", "excess_gain_per_swap", "fold_A_le1_after", "fold_B_le1_after"]
    r["control_mean"] = {k: round(statistics.mean(c[k] for c in ctr if c[k] is not None), 3) for k in keys}
    r["control_rescued_all"] = [c["rescued"] for c in ctr]
    allres.append(r)
    print(json.dumps({k: r[k] for k in r if k not in ("control_rescued_all",)}))
    if v.startswith("P1_dup+"):
        with open(OUT + "a2_tickets_all4.jsonl", "w") as f:
            for x in tick:
                f.write(json.dumps(x) + "\n")
json.dump(allres, open(OUT + "a2_substitution_detail.json", "w"), indent=1)
