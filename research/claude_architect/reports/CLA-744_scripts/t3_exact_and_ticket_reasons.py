"""CLA-744: exact Poisson-binomial tests for CLA-705 cells, and per-ticket v3 block-reason sets (Dec 1-26).
Output: r6_exact_tests.json, r7_ticket_reason_sets.json
"""
import json, math, collections

B = "/workspace/master-betting/research/claude_architect/reports/"
rows = [json.loads(l) for l in open(B + "CLA-695_scripts/pl695.jsonl")]
V2 = {"PASS", "U", "C2"}
for r in rows:
    r["v3"] = ("NO_CEIL" if r["lc"] == "no_ceil" else "PASS") if r["dec"] in V2 else r["dec"]


def uniq(L):
    s, o = set(), []
    for r in L:
        k = (r["mt"], r["sd"])
        if k not in s:
            s.add(k)
            o.append(r)
    return o


def pb_pmf_misses(ps):
    """pmf of number of misses when leg i hits with prob ps[i]."""
    f = [1.0]
    for p in ps:
        q = 1 - p
        g = [0.0] * (len(f) + 1)
        for k, v in enumerate(f):
            g[k] += v * p
            g[k + 1] += v * q
        f = g
    return f


def exact(L, label):
    L = [r for r in uniq(L) if r["y"] is not None and r["a"] is not None]
    ps = [r["a"] for r in L]
    miss = sum(1 for r in L if r["y"] == 0)
    f = pb_pmf_misses(ps)
    p_le = sum(f[: miss + 1])  # P(misses <= observed) -> small means legs beat ask
    p_ge = sum(f[miss:])       # P(misses >= observed) -> small means legs under ask
    return {"cell": label, "unique_legs": len(L), "misses": miss, "exp_misses_at_ask": round(sum(1 - p for p in ps), 2),
            "games": len({r["g"] for r in L}), "p_misses_le_obs": round(p_le, 4), "p_misses_ge_obs": round(p_ge, 4)}


A = lambda r: r["a"] is not None
cells = [
    ("v3_kept_all", [r for r in rows if r["v3"] == "PASS"]),
    ("v3_kept_ask90", [r for r in rows if r["v3"] == "PASS" and A(r) and r["a"] >= 0.90]),
    ("v3_kept_prot96", [r for r in rows if r["v3"] == "PASS" and r["lc"] == "prot_yes" and A(r) and r["a"] >= 0.96]),
    ("v3_kept_ask90_nonprot", [r for r in rows if r["v3"] == "PASS" and r["lc"] != "prot_yes" and A(r) and r["a"] >= 0.90]),
    ("v3_kept_ask85_90", [r for r in rows if r["v3"] == "PASS" and A(r) and 0.85 <= r["a"] < 0.90]),
    ("G5_prot_under96", [r for r in rows if r["v3"] == "G5"]),
    ("G5_prot_90_95", [r for r in rows if r["v3"] == "G5" and A(r) and r["a"] >= 0.90]),
    ("G1_started", [r for r in rows if r["v3"] == "G1"]),
    ("NO_CEIL_all", [r for r in rows if r["v3"] == "NO_CEIL"]),
    ("NO_CEIL_ask90", [r for r in rows if r["v3"] == "NO_CEIL" and A(r) and r["a"] >= 0.90]),
    ("G0_unprot_yes", [r for r in rows if r["v3"] == "G0" and r["lc"] == "yes_unprot"]),
    ("G0_ncaab_lines_totals", [r for r in rows if r["v3"] == "G0" and r["lc"] != "yes_unprot"]),
]
r6 = [exact(L, nm) for nm, L in cells]
# G5 by date (it exists only Dec 18-26)
for d in sorted({r["d"] for r in rows if r["v3"] == "G5"}):
    r6.append(exact([r for r in rows if r["v3"] == "G5" and r["d"] == d], "G5_" + d))
json.dump(r6, open(B + "CLA-744_scripts/r6_exact_tests.json", "w"), indent=1)

# per-ticket reason sets
tl3 = [json.loads(l) for l in open(B + "CLA-461_scripts/tl3.jsonl")]
rev = {}
for t in tl3:
    rev[t["tk"]] = max(rev.get(t["tk"], 0) or 0, t.get("rev") or 0)
tk = collections.defaultdict(list)
for r in rows:
    tk[r["tk"]].append(r)
agg = collections.defaultdict(lambda: collections.defaultdict(float))
for k, L in tk.items():
    s = tuple(sorted({r["v3"] for r in L} - {"PASS"})) or ("ALL_PASS",)
    key = "+".join(s)
    g = [r for r in L if not r["v"]]
    win = 1 if all(r["y"] == 1 for r in g) else 0
    priced = all(r["a"] is not None for r in g)
    a = agg[key]
    a["tickets"] += 1
    a["stake"] += L[0]["stake"] or 0
    a["revenue"] += rev.get(k) or 0
    a["all_hit"] += win
    a["legs"] += len(L)
    a["misses"] += sum(1 for r in g if r["y"] == 0)
    a["misses_on_v3_pass_legs"] += sum(1 for r in g if r["y"] == 0 and r["v3"] == "PASS")
    if priced:
        a["priced_tickets"] += 1
        a["exp_allhit_at_ask_priced"] += math.prod(r["a"] for r in g)
        a["allhit_priced"] += win
out = {k: {kk: round(vv, 3) for kk, vv in v.items()} for k, v in sorted(agg.items(), key=lambda x: -x[1]["stake"])}
json.dump(out, open(B + "CLA-744_scripts/r7_ticket_reason_sets.json", "w"), indent=1)
for x in r6:
    print(json.dumps(x))
