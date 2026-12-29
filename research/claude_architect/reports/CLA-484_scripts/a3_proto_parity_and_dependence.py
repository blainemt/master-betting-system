#!/usr/bin/env python3
"""CLA-484 pass 3: (a) run the CLA-457 prototype on the 277 placed tickets and compare its
flag counts with the CLA-457 jq stage; (b) P5 threshold consistency; (c) same-player
dependence by within-date permutation; (d) per-date stability of the P3 leg gap; (e) live
placer standing-rule replay for standard YES props."""
import sys, json, math, random, collections, statistics
D = "/workspace/master-betting/research/claude_architect/reports/CLA-484_scripts/"
sys.path.insert(0, D)
import proto457 as P

legs = [json.loads(l) for l in open(D + "legs484.jsonl")]
T457 = [json.loads(l) for l in open("/workspace/master-betting/research/claude_architect/reports/CLA-457_scripts/tk457.jsonl")]
by_t = collections.defaultdict(list)
for l in legs:
    by_t[l["ticket"]].append(l)
meta = {t["ticket"]: t for t in T457}
out = {}

# (a) prototype parity
rows = []
for tid, ls in by_t.items():
    t = meta[tid]
    tk = {"ticket": tid, "label": t["tag"], "slate_date": t["d"], "protected_picks": (t["pp"] is True),
          "legs": [{"ticker": l["tk"], "side": l["sd"], "cls": l["cls"], "unit": l["pk"], "game": l["game"],
                    "ask": l["a"], "bid": l["b"]} for l in ls]}
    rows.append((t, ls, P.audit_ticket(tk)))
jq = collections.Counter(f for l in legs for f in l["f"])
proto = {
    "STD_YES_PROT_TWIN_legs": sum(r["n_std_yes_prot_twin"] for _, _, r in rows),
    "PROT_LT96_legs": sum(r["n_prot_lt96"] for _, _, r in rows),
    "PLAYER_DUP_legs": sum(r["n_player_dup_legs"] for _, _, r in rows),
    "PAD985_legs": sum(r["n_pad985"] for _, _, r in rows),
}
out["parity"] = {"jq_457": {k: jq[k] for k in ("STDYES_TWIN", "PROT_LT96", "PLAYER_DUP", "UNIT_DUP", "PAD985")},
                 "python_proto": proto,
                 "verdicts": dict(collections.Counter(r["verdict"] for _, _, r in rows)),
                 "reason_heads": dict(collections.Counter(x.split(":")[0] for _, _, r in rows for x in r["reasons"]))}
# mismatch anatomy
std_pre20 = sum(1 for l in legs if l["cls"] == "STD_PROP_YES" and l["d"] < "2026-12-20" and l["tk"].split("-")[0] in P.PROT_TWIN_FAMILIES)
dup_units_team = collections.Counter()
for _, ls, r in rows:
    u = collections.Counter(l["pk"] for l in ls)
    for k, n in u.items():
        if n > 1 and P.is_player_unit(k) and ls[0] is not None:
            if not any(l["pl"] for l in ls if l["pk"] == k):
                dup_units_team[k.split("|")[1]] += n - 1
out["parity"]["anatomy"] = {
    "std_yes_twin_family_legs_before_dec20_flagged_by_proto": std_pre20,
    "proto_player_dup_from_team_units": dict(dup_units_team),
    "tickets_block_only_because_pp_flag": sum(1 for _, _, r in rows if r["verdict"] == "BLOCK" and all(
        x.startswith("BLOCK_PROTECTED") or not x.startswith("BLOCK") for x in r["reasons"])),
}
# (b) P5 thresholds
pc = [r["p_clean_mid"] for _, _, r in rows if r["p_clean_mid"] is not None]
fm = [r["fair_mult_ask"] for _, _, r in rows if r["fair_mult_ask"] is not None]
out["p5"] = {"tickets_with_mid_product": len(pc), "p_clean_mid_ge_035": sum(p >= 0.35 for p in pc),
             "p_clean_mid_ge_010": sum(p >= 0.10 for p in pc), "p_clean_mid_ge_002": sum(p >= 0.02 for p in pc),
             "median_p_clean_mid": statistics.median(pc) if pc else None,
             "fair_mult_le_100": sum(f <= 100 for f in fm), "fair_mult_n": len(fm),
             "implied_max_fair_at_035": 1 / 0.35,
             "note": "p_clean_mid >= 0.35 with mid <= ask implies fair multiple <= 2.86x, so the 100x cap never binds"}

# (c) same-player dependence: within-date permutation of residual signs among legs of the same class and ask bucket
uniq = {}
for l in legs:
    if l["a"] is not None and 0.03 <= l["a"] <= 0.995:
        uniq.setdefault((l["d"], l["tk"]), l)
pairs = set()
for tid, ls in by_t.items():
    pl = collections.defaultdict(list)
    for l in ls:
        if l["pl"] and l["a"] is not None and 0.03 <= l["a"] <= 0.995:
            pl[l["pk"]].append(l["tk"])
    for k, tks in pl.items():
        tks = sorted(set(tks))
        for i in range(len(tks)):
            for j in range(i + 1, len(tks)):
                a, b = uniq[(meta[tid]["d"], tks[i])], uniq[(meta[tid]["d"], tks[j])]
                if a["stat"] != b["stat"]:
                    pairs.add((meta[tid]["d"], tks[i], tks[j]))
pairs = sorted(pairs)
def joint_miss(yof):
    return sum(1 for d, x, z in pairs if yof[(d, x)] == 0 and yof[(d, z)] == 0)
yof = {k: v["y"] for k, v in uniq.items()}
obs = joint_miss(yof)
exp = sum((1 - uniq[(d, x)]["a"]) * (1 - uniq[(d, z)]["a"]) for d, x, z in pairs)
strata = collections.defaultdict(list)
for k, v in uniq.items():
    strata[(v["d"], v["cls"], round(v["a"] * 50) / 50)].append(k)
rnd = random.Random(484)
null = []
for it in range(2000):
    y2 = {}
    for s, ks in strata.items():
        ys = [yof[k] for k in ks]
        rnd.shuffle(ys)
        for k, y in zip(ks, ys):
            y2[k] = y
    null.append(joint_miss(y2))
null.sort()
out["same_player_perm"] = {"pairs": len(pairs), "joint_miss_obs": obs, "joint_miss_exp_ask": round(exp, 1),
                           "perm_mean": statistics.mean(null), "perm_p95": null[int(0.95 * len(null))],
                           "perm_p999": null[int(0.999 * len(null))], "perm_max": null[-1],
                           "p_value": (1 + sum(n >= obs for n in null)) / (1 + len(null)),
                           "by_fold": {f: sum(1 for d, x, z in pairs if (d <= "2026-12-17") == (f == "A")) for f in ("A", "B")},
                           "obs_by_fold": {f: sum(1 for d, x, z in pairs if (d <= "2026-12-17") == (f == "A") and yof[(d, x)] == 0 and yof[(d, z)] == 0) for f in ("A", "B")}}
# (d) P3 per date (unique legs)
pd = collections.defaultdict(lambda: [0, 0.0, 0])
for k, v in uniq.items():
    if v["cls"] == "PROT_FLOOR_YES":
        cell = "lt96" if v["a"] < 0.96 else "ge96"
        c = pd[(v["d"], cell)]
        c[0] += 1; c[1] += v["y"] - v["a"]; c[2] += v["y"]
out["p3_by_date"] = {f"{d}|{c}": {"n": x[0], "hit_minus_ask_pp": round(100 * x[1] / x[0], 1), "hit": round(100 * x[2] / x[0], 1)}
                     for (d, c), x in sorted(pd.items())}
# (e) live placer standing rule (fast_parlay_placer.py:359-367): YES on a non-PROT player prop is dropped
std = [l for l in legs if l["cls"] == "STD_PROP_YES"]
out["live_rule_replay"] = {"std_prop_yes_ticket_legs": len(std),
                           "by_date": dict(sorted(collections.Counter(l["d"] for l in std).items())),
                           "tickets_with_any": len({l["ticket"] for l in std}),
                           "pp_true_tickets_with_std_yes": len({l["ticket"] for l in std if meta[l["ticket"]]["pp"] is True}),
                           "pp_true_tickets_clean_of_std_yes": sum(1 for t in T457 if t["pp"] is True and not any(
                               l["cls"] == "STD_PROP_YES" for l in by_t[t["ticket"]]))}
json.dump(out, open(D + "a3_parity_dependence.json", "w"), indent=1)
print(json.dumps(out, indent=1)[:6000])
