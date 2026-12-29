"""CLA-744 main analysis (research only; reads derived JSONL extracts, no databases).

Inputs (all derived files written by earlier briefs):
  CLA-695_scripts/pl695.jsonl : placed ticket-legs Dec 1-26 with v2 gate decision and outcome
  CLA-461_scripts/tl3.jsonl   : graded ticket-legs from leg_grades rows (ticket revenue `rev`)

Outputs (CLA-744_scripts/):
  r1_unique_recheck.json   : CLA-705 section 5 claims recomputed on unique legs, game-clustered SE
  r2_winners_audit.json    : every December ticket that hit all graded legs / was paid, with v3 reasons
  r3_ev_factor_wf.json     : walk-forward test of the per-class EV factor as a ticket-win forecast
  r4_rebuild.json          : fixed-multiplier slate rebuild counterfactual (ALL / V2 / V3 pools)
  r4_rebuild_tickets.jsonl : every rebuilt ticket with legs, expected and realized outcome
"""
import json, math, collections

B = "/workspace/master-betting/research/claude_architect/reports/"
OUT = B + "CLA-744_scripts/"
rows = [json.loads(l) for l in open(B + "CLA-695_scripts/pl695.jsonl")]

V2_KEEP = {"PASS", "U", "C2"}


def v3_gate(r):
    """v3 = v2 plus D12 (player NO ceilings blocked). Returns the v3 class label."""
    if r["dec"] in V2_KEEP:
        return "NO_CEIL" if r["lc"] == "no_ceil" else "PASS"
    return r["dec"]


def fam(r):
    """Family key used for within-ticket caps (CLA-728 dependence: player, line/game, total/game)."""
    mt = r["mt"]
    parts = mt.split("-")
    if r["lc"] in ("prot_yes", "yes_unprot", "no_ceil"):
        return ("P", parts[2] if len(parts) > 2 else mt)
    if r["lc"] == "line":
        return ("L", r["g"])
    if r["lc"] in ("game_tot", "team_tot"):
        return ("T", r["g"])
    return ("O", r["g"])


for r in rows:
    r["v3"] = v3_gate(r)
    r["fam"] = fam(r)


def third(d):
    return "T1" if d <= "2026-12-09" else ("T2" if d <= "2026-12-17" else "T3")


def cl_stats(L):
    """hit - ask with SE clustered by game; Brier vs ask."""
    L = [r for r in L if r["y"] is not None and r["a"] is not None]
    n = len(L)
    if n == 0:
        return {"n": 0}
    e = [r["y"] - r["a"] for r in L]
    m = sum(e) / n
    g = collections.defaultdict(float)
    for r, x in zip(L, e):
        g[r["g"]] += x - m
    se = math.sqrt(sum(v * v for v in g.values())) / n
    return {"n": n, "games": len(g), "hit": round(sum(r["y"] for r in L) / n, 4),
            "ask": round(sum(r["a"] for r in L) / n, 4), "hit_minus_ask_pp": round(100 * m, 2),
            "se_pp": round(100 * se, 2), "t": round(m / se, 2) if se > 0 else None,
            "brier_ask": round(sum((r["y"] - r["a"]) ** 2 for r in L) / n, 4)}


def uniq(L):
    seen, out = set(), []
    for r in L:
        k = (r["mt"], r["sd"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


# ---------------- R1: unique-leg recheck of CLA-705 section 5 ----------------
r1 = {}
for name, f in [("v3_kept", lambda r: r["v3"] == "PASS"),
                ("v3_kept_90", lambda r: r["v3"] == "PASS" and r["a"] is not None and r["a"] >= 0.90),
                ("no_ceil_newly_blocked", lambda r: r["v3"] == "NO_CEIL"),
                ("no_ceil_newly_blocked_90", lambda r: r["v3"] == "NO_CEIL" and r["a"] is not None and r["a"] >= 0.90),
                ("G5", lambda r: r["v3"] == "G5"),
                ("G1", lambda r: r["v3"] == "G1")]:
    L = [r for r in rows if f(r)]
    r1[name] = {"ticket_legs": cl_stats(L), "unique_legs": cl_stats(uniq(L)),
                "unique_by_third": {t: cl_stats(uniq([r for r in L if third(r["d"]) == t])) for t in ("T1", "T2", "T3")}}
# v3 kept at 90+ by leg class (what is it made of?)
L = uniq([r for r in rows if r["v3"] == "PASS" and r["a"] is not None and r["a"] >= 0.90])
r1["v3_kept_90_by_class"] = {lc: cl_stats([r for r in L if r["lc"] == lc]) for lc in sorted({r["lc"] for r in L})}
r1["v3_kept_90_by_sport"] = {sp: cl_stats([r for r in L if r["sp"] == sp]) for sp in sorted({r["sp"] for r in L})}
json.dump(r1, open(OUT + "r1_unique_recheck.json", "w"), indent=1)

# ---------------- R2: winners audit ----------------
tl3 = [json.loads(l) for l in open(B + "CLA-461_scripts/tl3.jsonl")]
rev = {}
for t in tl3:
    if t.get("gd", "") >= "2026-12-01":
        rev[t["tk"]] = max(rev.get(t["tk"], 0) or 0, t.get("rev") or 0)
tk = collections.defaultdict(list)
for r in rows:
    tk[r["tk"]].append(r)
r2 = []
for k, L in tk.items():
    allhit = all(r["y"] != 0 for r in L)
    if allhit or (rev.get(k) or 0) > 0:
        r2.append({"tk": k, "d": L[0]["d"], "tag": L[0]["tag"], "n": len(L), "voids": sum(1 for r in L if r["v"]),
                   "stake": L[0]["stake"], "rev": rev.get(k), "all_graded_hit": allhit,
                   "v2": dict(collections.Counter(r["dec"] for r in L)),
                   "v3": dict(collections.Counter(r["v3"] for r in L)),
                   "classes": dict(collections.Counter(r["lc"] for r in L)),
                   "sports": dict(collections.Counter(r["sp"] for r in L)),
                   "priced_legs": sum(1 for r in L if r["a"] is not None),
                   "v3_ticket": "PASS" if all(r["v3"] == "PASS" for r in L) else "REBUILD"})
r2.sort(key=lambda x: (x["d"], str(x["tag"])))
tickets_total = {"tickets": len(tk), "stake": round(sum(L[0]["stake"] or 0 for L in tk.values()), 2),
                 "v3_PASS_tickets": sum(1 for L in tk.values() if all(r["v3"] == "PASS" for r in L)),
                 "v2_PASS_tickets": sum(1 for L in tk.values() if all(r["dec"] in V2_KEEP for r in L))}
json.dump({"totals": tickets_total, "winners": r2}, open(OUT + "r2_winners_audit.json", "w"), indent=1)

# ---------------- R3: walk-forward EV factor as ticket-win forecast ----------------
dates = sorted({r["d"] for r in rows})
priced_tk = {k: L for k, L in tk.items() if all(r["a"] is not None for r in L)}


def leg_factor(train, cls_key):
    s = collections.defaultdict(lambda: [0.0, 0.0])
    for r in uniq(train):
        if r["y"] is None or r["a"] is None:
            continue
        c = r[cls_key]
        s[c][0] += r["y"]
        s[c][1] += r["a"]
    tot_y = sum(v[0] for v in s.values())
    tot_a = sum(v[1] for v in s.values())
    out = {}
    for c, (y, a) in s.items():
        # shrink toward the pooled ratio with 20 pseudo-legs at the pooled ratio
        pooled = tot_y / tot_a if tot_a else 1.0
        out[c] = (y + 20 * 0.9 * pooled) / (a + 20 * 0.9)
    return out, (tot_y / tot_a if tot_a else 1.0)


def ll(p, y):
    p = min(max(p, 1e-9), 1 - 1e-9)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


r3 = {"by_date": [], "totals": {}}
acc = collections.defaultdict(lambda: collections.defaultdict(float))
for D in dates:
    if D < "2026-12-10":
        continue
    train = [r for r in rows if r["d"] < D]
    f3, pooled = leg_factor(train, "v3")
    for k, L in priced_tk.items():
        if L[0]["d"] != D:
            continue
        g = [r for r in L if not r["v"]]
        if not g:
            continue
        y = 1 if all(r["y"] == 1 for r in g) else 0
        p_ask = math.prod(r["a"] for r in g)
        p_mid = math.prod((r["mid"] if r["mid"] is not None else r["a"]) for r in g)
        p_f = math.prod(min(0.999, r["a"] * f3.get(r["v3"], pooled)) for r in g)
        p_pool = math.prod(min(0.999, r["a"] * pooled) for r in g)
        fold = third(D)
        for nm, p in (("ask", p_ask), ("mid", p_mid), ("class_factor", p_f), ("pooled_factor", p_pool)):
            acc[fold][nm + "_exp"] += p
            acc[fold][nm + "_ll"] += ll(p, y)
            acc["all"][nm + "_exp"] += p
            acc["all"][nm + "_ll"] += ll(p, y)
        acc[fold]["wins"] += y
        acc[fold]["n"] += 1
        acc["all"]["wins"] += y
        acc["all"]["n"] += 1
        r3["by_date"].append({"d": D, "tk": k, "tag": L[0]["tag"], "n_graded": len(g), "y": y,
                              "p_ask": p_ask, "p_class": p_f, "p_pooled": p_pool,
                              "classes": dict(collections.Counter(r["v3"] for r in g))})
r3["totals"] = {k: {kk: round(vv, 4) for kk, vv in v.items()} for k, v in acc.items()}
f_final, pooled_final = leg_factor(rows, "v3")
r3["factors_fit_all_dec"] = {k: round(v, 4) for k, v in f_final.items()}
r3["pooled_all_dec"] = round(pooled_final, 4)
json.dump(r3, open(OUT + "r3_ev_factor_wf.json", "w"), indent=1)

# ---------------- R4: fixed-multiplier slate rebuild ----------------
MARKUP = 0.0845  # CLA-728: log(fair/realized) = 0.0845 * ln(fair)


def pool_for(slate_rows, policy, floor):
    P = []
    for r in uniq(slate_rows):
        if r["a"] is None or r["a"] < floor or r["a"] >= 0.995:
            continue
        if policy == "ALL":
            ok = r["sp"] != "ncaab" or True
        elif policy == "V2":
            ok = r["dec"] in V2_KEEP
        elif policy == "V3":
            ok = r["v3"] == "PASS"
        elif policy == "V3_NOCEIL_OVERRIDE":
            ok = r["v3"] in ("PASS", "NO_CEIL")
        else:
            raise ValueError(policy)
        if ok:
            P.append(r)
    P.sort(key=lambda r: (-(r["mid"] if r["mid"] is not None else r["a"]), -r["a"], r["mt"]))
    return P


def build(P, M):
    used, tickets = set(), []
    target = math.log(M)
    while True:
        t, fams, s = [], collections.Counter(), 0.0
        for r in P:
            k = (r["mt"], r["sd"])
            if k in used:
                continue
            f = r["fam"]
            if fams[f] >= 1:
                continue
            t.append(r)
            fams[f] += 1
            s += math.log(1 / r["a"])
            if s >= target:
                break
        if s < target:
            break
        for r in t:
            used.add((r["mt"], r["sd"]))
        tickets.append(t)
    return tickets


def settle(t):
    g = [r for r in t if not r["v"]]
    if any(r["y"] == 0 for r in g):
        return 0, 0.0
    fair = math.prod(1 / r["a"] for r in g) if g else 1.0
    return 1, fair ** (1 - MARKUP)


r4 = {}
rt = open(OUT + "r4_rebuild_tickets.jsonl", "w")
by_slate = collections.defaultdict(list)
for r in rows:
    by_slate[r["d"]].append(r)
for floor in (0.85, 0.90):
    for policy in ("ALL", "V2", "V3", "V3_NOCEIL_OVERRIDE"):
        for M in (3, 5, 10, 25, 50, 100):
            agg = collections.defaultdict(float)
            agg_f = collections.defaultdict(lambda: collections.defaultdict(float))
            slates_with = 0
            for d, SR in sorted(by_slate.items()):
                T = build(pool_for(SR, policy, floor), M)
                if T:
                    slates_with += 1
                for t in T:
                    w, pay = settle(t)
                    pa = math.prod(r["a"] for r in t if not r["v"])
                    pm = math.prod((r["mid"] if r["mid"] is not None else r["a"]) for r in t if not r["v"])
                    fold = third(d)
                    for A in (agg, agg_f[fold]):
                        A["tickets"] += 1
                        A["wins"] += w
                        A["exp_ask"] += pa
                        A["exp_mid"] += pm
                        A["payout_per_1"] += pay
                        A["legs"] += len(t)
                    rt.write(json.dumps({"floor": floor, "policy": policy, "M": M, "d": d, "n": len(t), "win": w,
                                         "p_ask": round(pa, 5), "payout_per_1": round(pay, 3),
                                         "legs": [[r["mt"], r["sd"], r["a"], r["y"], r["lc"]] for r in t]}) + "\n")
            key = "f%02d_%s_M%d" % (int(floor * 100), policy, M)
            res = {k: round(v, 3) for k, v in agg.items()}
            if agg["tickets"]:
                res["win_rate"] = round(agg["wins"] / agg["tickets"], 4)
                res["exp_rate_ask"] = round(agg["exp_ask"] / agg["tickets"], 4)
                res["return_per_1"] = round(agg["payout_per_1"] / agg["tickets"], 3)
                res["mean_legs"] = round(agg["legs"] / agg["tickets"], 1)
            res["slates_with_ticket"] = slates_with
            res["by_third"] = {f: {k: round(v, 3) for k, v in A.items()} for f, A in sorted(agg_f.items())}
            r4[key] = res
rt.close()
r4["n_slates"] = len(by_slate)
json.dump(r4, open(OUT + "r4_rebuild.json", "w"), indent=1)
print("done")
