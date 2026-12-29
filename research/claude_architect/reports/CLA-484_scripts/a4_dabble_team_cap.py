#!/usr/bin/env python3
"""CLA-484 pass 4: Dabble 16-leg slips (CLA-112 regrade, Oct 21 - Dec 26): teammate dependence
against the Dabble mid pm, team-concentration cells, and a P9 swap counterfactual (3rd+ leg of
one team swapped for a same-date leg from another slip, pm within 0.03; slip stays 16 legs)
with random-swap controls. Core sports only (nba, nfl, nhl, ncaab, ncaaf/cfb, mlb)."""
import json, math, random, collections, statistics, hashlib
SRC = "/workspace/master-betting/research/claude_architect/reports/CLA-112_scripts/regrade.jsonl"
D = "/workspace/master-betting/research/claude_architect/reports/CLA-484_scripts/"
CORE = {"nba", "nfl", "nhl", "ncaab", "cfb", "ncaaf", "mlb"}
rows = [json.loads(l) for l in open(SRC)]
g = [r for r in rows if r["my"] in ("win", "loss") and r["pm"] is not None and r["lg"] in CORE and r["date"]]
for r in g:
    r["y"] = 1 if r["my"] == "win" else 0
    r["side"] = (r["side"] or "").lower()
    r["key"] = (r["date"], r["player"], r["stat"], r["line"], r["side"])
slips = collections.defaultdict(list)
for r in g:
    slips[r["slip"]].append(r)
allslips = collections.defaultdict(list)
for r in rows:
    allslips[r["slip"]].append(r)
out = {"graded_legs": len(g), "slips_with_graded": len(slips),
       "slips_total": len(allslips),
       "slip_size_dist_all": dict(collections.Counter(len(v) for v in allslips.values()).most_common()),
       "slips_exactly16_all": sum(len(v) == 16 for v in allslips.values())}

def clustered(cells):
    allv = [v for vs in cells.values() for v in vs]
    n = len(allv)
    if not n:
        return None, None, 0
    m = sum(allv) / n
    u = [sum(v - m for v in vs) for vs in cells.values()]
    Dn = len(cells)
    return m, (math.sqrt(Dn / (Dn - 1) * sum(x * x for x in u)) / n if Dn > 1 else None), n

# leg calibration vs pm (unique legs)
uniq = {}
for r in g:
    uniq.setdefault(r["key"], r)
cal = collections.defaultdict(list)
for r in uniq.values():
    cal[r["date"]].append(r["y"] - r["pm"])
m, se, n = clustered(cal)
out["leg_hit_minus_pm"] = {"mean": m, "se_date": se, "n": n, "hit": statistics.mean(r["y"] for r in uniq.values()),
                           "pm": statistics.mean(r["pm"] for r in uniq.values()), "dates": len(cal)}
# pairs (unique by key pair)
pairs = {}
for s, ls in slips.items():
    for i in range(len(ls)):
        for j in range(i + 1, len(ls)):
            a, b = ls[i], ls[j]
            if a["key"] == b["key"]:
                continue
            if a["ev"] and a["ev"] == b["ev"]:
                kind = "same_team" if (a["team"] and a["team"] == b["team"]) else ("opp_team" if a["team"] and b["team"] else "same_event_unknown")
            else:
                kind = "diff_event"
            k = tuple(sorted([a["key"], b["key"]]))
            pairs.setdefault(k, (kind, a, b))
pk = collections.defaultdict(lambda: collections.defaultdict(list))
jm = collections.Counter(); je = collections.Counter(); cnt = collections.Counter()
for k, (kind, a, b) in pairs.items():
    if not (0.03 < a["pm"] < 0.97 and 0.03 < b["pm"] < 0.97):
        continue
    z = (a["y"] - a["pm"]) * (b["y"] - b["pm"]) / math.sqrt(a["pm"] * (1 - a["pm"]) * b["pm"] * (1 - b["pm"]))
    pk[kind][a["date"]].append(z)
    cnt[kind] += 1
    jm[kind] += (a["y"] == 0 and b["y"] == 0)
    je[kind] += (1 - a["pm"]) * (1 - b["pm"])
out["pairs"] = {kind: {"pairs": cnt[kind], "rho": clustered(pk[kind])[0], "se_date": clustered(pk[kind])[1],
                       "dates": len(pk[kind]), "joint_miss": jm[kind], "joint_miss_exp_pm": round(je[kind], 1)} for kind in cnt}
# fold split for same_team
for f, lo, hi in (("A_to_Nov30", "0000", "2026-11-30"), ("B_Dec", "2026-12-01", "9999")):
    sub = {d: v for d, v in pk["same_team"].items() if lo <= d <= hi}
    m, se, n = clustered(sub)
    out["pairs"]["same_team"]["fold_" + f] = {"rho": m, "se_date": se, "pairs": n}
# team concentration cells (slips with 12+ graded legs)
cells = collections.defaultdict(lambda: [0, 0, 0.0])
for s, ls in slips.items():
    if len(ls) < 12:
        continue
    tc = collections.Counter(r["team"] for r in ls if r["team"])
    mx = max(tc.values()) if tc else 0
    b = "1" if mx <= 1 else ("2" if mx == 2 else ("3" if mx == 3 else "4+"))
    c = cells[b]
    c[0] += 1; c[1] += sum(1 - r["y"] for r in ls); c[2] += sum(1 - r["pm"] for r in ls)
out["team_conc"] = {k: {"slips": v[0], "misses": v[1], "exp_pm": round(v[2], 1)} for k, v in sorted(cells.items())}

# P9 swap counterfactual
def hk(*a):
    return int(hashlib.md5("|".join(map(str, a)).encode()).hexdigest()[:12], 16)
pool = collections.defaultdict(dict)
for r in g:
    pool[r["date"]].setdefault(r["key"], r)
def cf(seed=None):
    res = {"slips": 0, "swapped": 0, "unfilled": 0, "old_miss": 0, "new_miss": 0, "old_em": 0.0, "new_em": 0.0,
           "slip_miss_before": 0, "slip_miss_after": 0, "clean_before": 0, "clean_after": 0, "le1_before": 0, "le1_after": 0}
    for s, ls in slips.items():
        if len(ls) < 12:
            continue
        res["slips"] += 1
        tc = collections.Counter()
        order = sorted(range(len(ls)), key=lambda i: -ls[i]["pm"])
        over = []
        for i in order:
            t = ls[i]["team"]
            if t:
                tc[t] += 1
                if tc[t] > 2:
                    over.append(i)
        idx = set(over)
        if seed is not None:
            others = [i for i in range(len(ls)) if i not in idx]
            rnd = random.Random(hk(seed, s))
            idx = set(rnd.sample(others, min(len(idx), len(others))))
        keep = [ls[i] for i in range(len(ls)) if i not in idx]
        keys = {r["key"] for r in ls}
        teamc = collections.Counter(r["team"] for r in keep if r["team"])
        players = {r["player"] for r in keep}
        new = list(keep)
        for i in sorted(idx):
            o = ls[i]
            cands = [c for c in pool[o["date"]].values() if c["key"] not in keys and c["player"] not in players
                     and (not c["team"] or teamc[c["team"]] < 2) and abs(c["pm"] - o["pm"]) <= 0.03]
            if not cands:
                res["unfilled"] += 1; new.append(o); continue
            cands.sort(key=lambda c: (abs(c["pm"] - o["pm"]), hk(seed, s, c["key"])))
            c = cands[0]
            new.append(c); keys.add(c["key"]); players.add(c["player"])
            if c["team"]:
                teamc[c["team"]] += 1
            res["swapped"] += 1
            res["old_miss"] += 1 - o["y"]; res["new_miss"] += 1 - c["y"]
            res["old_em"] += 1 - o["pm"]; res["new_em"] += 1 - c["pm"]
        m0 = sum(1 - r["y"] for r in ls); m1 = sum(1 - r["y"] for r in new)
        res["slip_miss_before"] += m0; res["slip_miss_after"] += m1
        res["clean_before"] += m0 == 0; res["clean_after"] += m1 == 0
        res["le1_before"] += m0 <= 1; res["le1_after"] += m1 <= 1
    res["old_em"] = round(res["old_em"], 1); res["new_em"] = round(res["new_em"], 1)
    return res
out["p9_cf"] = cf()
ctr = [cf(s) for s in range(1, 21)]
out["p9_control_mean"] = {k: round(statistics.mean(c[k] for c in ctr), 2) for k in ctr[0]}
json.dump(out, open(D + "a4_dabble.json", "w"), indent=1)
print(json.dumps(out, indent=1))
