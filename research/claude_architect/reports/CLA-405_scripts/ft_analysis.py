#!/usr/bin/env python3
"""CLA-405 follow-through analysis on CLA-356 (research only).

Reads only JSONL/JSON extracts under research/claude_architect/reports/ (no database, no network).
Every graded read is restricted to slates before 2026-12-27 (holdout sealed).
Writes ft_*.jsonl outputs beside this file and prints a compact summary.

Run:  python3 -I research/claude_architect/reports/CLA-405_scripts/ft_analysis.py
"""
import json, math, os, collections

HERE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(HERE)
ASOF = os.path.join(REP, "CLA-356_scripts", "asof_slim.jsonl")
PLACED = os.path.join(REP, "CLA-305_scripts", "ticket_legs_rung.jsonl")
SEAL = "2026-12-27"
DEV_END = "2026-12-19"
OUT = {}


def load(path):
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def fold(d):
    return "dev" if d <= DEV_END else "test"


def cell(rows, pkey="p"):
    """hit, mean p, game-clustered SE of (y - p), Brier."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    hit = sum(r["y"] for r in rows) / n
    p = sum(r[pkey] for r in rows) / n
    g = collections.defaultdict(float)
    for r in rows:
        g[r["g"]] += r["y"] - r[pkey]
    se = math.sqrt(sum(v * v for v in g.values())) / n
    brier = sum((r["y"] - r[pkey]) ** 2 for r in rows) / n
    gap = hit - p
    return {"n": n, "games": len(g), "slates": len({r["d"] for r in rows}), "hit": round(hit, 4),
            "p": round(p, 4), "gap_pp": round(100 * gap, 2), "se_pp": round(100 * se, 2),
            "t": round(gap / se, 2) if se > 0 else None, "brier": round(brier, 5)}


def band(p):
    for lo, hi, lab in ((0.80, 0.85, "80-85"), (0.85, 0.90, "85-90"), (0.90, 0.93, "90-93"),
                        (0.93, 0.96, "93-96"), (0.96, 0.98, "96-98"), (0.98, 1.01, "98+")):
        if lo <= p < hi:
            return lab
    return "<80"


def kappa(ask, p):
    if not (0 < p < 1) or not (0 < ask < 1):
        return 0.0
    return math.log(ask) / math.log(p)


A = [r for r in load(ASOF) if r.get("y") is not None and r["d"] < SEAL]
SLATES = sorted({r["d"] for r in A})
for r in A:
    r["k"] = kappa(r["a"], r["p"])
    r["team"] = r["sub"][:3]

# ---------------------------------------------------------------- FT0 reproduction
ft0 = []
tight = [r for r in A if r["qs"] == "tight"]
for cl in ("C_NO_CEIL", "B_STD_YES"):
    for f in ("dev", "test"):
        rows = [r for r in tight if r["cl"] == cl and fold(r["d"]) == f and r["p"] >= 0.85]
        ft0.append(dict(cell(rows), k=f"{cl}|tight|p>=.85|{f}"))
for b in ("80-85", "85-90", "90-93", "93-96", "96-98", "98+"):
    rows = [r for r in tight if band(r["p"]) == b]
    if rows:
        hs = sum(r["a"] - r["p"] for r in rows) / len(rows)
        ft0.append({"k": f"kappa_band|{b}", "n": len(rows), "half_spread_c": round(100 * hs, 2),
                    "mean_kappa": round(sum(r["k"] for r in rows) / len(rows), 3)})
OUT["ft0_repro"] = ft0

# ---------------------------------------------------------------- FT1 calibration by width / kappa (tight)
ft1 = []
for cl in ("C_NO_CEIL", "B_STD_YES"):
    for wc in (0.01, 0.02, 0.03, 0.04, 0.05):
        rows = [r for r in tight if r["cl"] == cl and abs(r["w"] - wc) < 0.005 and 0.85 <= r["p"] < 0.96]
        ft1.append(dict(cell(rows), k=f"{cl}|width={int(round(wc*100))}c|85-96"))
    for lo, hi in ((0, 0.75), (0.75, 0.85), (0.85, 0.92), (0.92, 1.01)):
        rows = [r for r in tight if r["cl"] == cl and lo <= r["k"] < hi and 0.85 <= r["p"] < 0.96]
        ft1.append(dict(cell(rows), k=f"{cl}|kappa[{lo},{hi})|85-96"))
OUT["ft1_width_kappa"] = ft1

# ---------------------------------------------------------------- FT2 YES-floor regime gate on the as-of pool
# Gate G1 (CLA-394) re-read on unselected, mid-anchored legs: ON if the trailing 3 slates (strictly before)
# of tight 85-96 YES floors show hit - p <= -2.5 pp with n >= 60.
ft2 = []
for cl in ("B_STD_YES", "C_NO_CEIL"):
    rows_cl = [r for r in tight if r["cl"] == cl and 0.85 <= r["p"] < 0.96]
    by_d = collections.defaultdict(list)
    for r in rows_cl:
        by_d[r["d"]].append(r)
    on_rows, off_rows, states = [], [], []
    for d in SLATES:
        prior = [x for x in SLATES if x < d and by_d.get(x)][-3:]
        tr = [r for x in prior for r in by_d[x]]
        if len(tr) >= 60:
            gap = sum(r["y"] - r["p"] for r in tr) / len(tr)
            state = "ON" if gap <= -0.025 else "OFF"
        else:
            gap, state = None, "NA"
        states.append({"d": d, "trail_n": len(tr), "trail_gap_pp": None if gap is None else round(100 * gap, 2),
                       "state": state, "day": cell(by_d.get(d, []))})
        if state == "ON":
            on_rows += by_d.get(d, [])
        elif state == "OFF":
            off_rows += by_d.get(d, [])
    ft2.append({"k": f"{cl}|gate_ON", **cell(on_rows)})
    ft2.append({"k": f"{cl}|gate_OFF", **cell(off_rows)})
    ft2.append({"k": f"{cl}|by_slate", "states": states})
    # also 96+ for the class
    for f in ("dev", "test"):
        ft2.append({"k": f"{cl}|96+|{f}", **cell([r for r in tight if r["cl"] == cl and r["p"] >= 0.96 and fold(r["d"]) == f])})
OUT["ft2_regime"] = ft2

# ---------------------------------------------------------------- FT3 dependence by sport (teammates / same player)
ft3 = []
for sp in ("nba", "nhl"):
    rows = [r for r in tight if r["sp"] == sp and r["p"] >= 0.85]
    by_g = collections.defaultdict(list)
    for r in rows:
        by_g[r["g"]].append(r)
    acc = collections.defaultdict(lambda: [0, 0.0, 0])
    for L in by_g.values():
        for i in range(len(L)):
            for j in range(i + 1, len(L)):
                x, z = L[i], L[j]
                if x["lk"] == z["lk"]:
                    rel = "ladder"
                elif x["sub"] == z["sub"]:
                    rel = "player"
                elif x["team"] == z["team"]:
                    rel = "team"
                else:
                    rel = "opp"
                c = "+".join(sorted([x["cl"], z["cl"]]))
                a = acc[(rel, c)]
                a[0] += (1 - x["y"]) * (1 - z["y"])
                a[1] += (1 - x["p"]) * (1 - z["p"])
                a[2] += 1
    # calibration factor per class (realized miss / predicted miss)
    cf = {}
    for cl in ("C_NO_CEIL", "B_STD_YES"):
        rr = [r for r in rows if r["cl"] == cl]
        if rr:
            cf[cl] = sum(1 - r["y"] for r in rr) / max(1e-9, sum(1 - r["p"] for r in rr))
    for (rel, c), (o, e, npairs) in sorted(acc.items()):
        a_, b_ = c.split("+")
        adj = (o / e) / (cf.get(a_, 1) * cf.get(b_, 1)) if e > 0 else None
        ft3.append({"k": f"{sp}|{rel}|{c}", "pairs": npairs, "both_miss_obs": int(o), "both_miss_exp": round(e, 1),
                    "ratio": round(o / e, 2) if e else None, "adj_ratio": round(adj, 2) if adj else None})
OUT["ft3_dependence"] = ft3

# ---------------------------------------------------------------- FT4 ladder replay v2
# Pool exactly as CLA-356 R2/R3: NO ceilings tight, lint != BLOCK, .85 <= p < .96, plus std YES tight p >= .96
# (twin of *PROT YES at 96c+). One leg per player, <= 3 per game.
def pool_for(d, anchor_bump=0.0, kmin=0.0):
    out = []
    for r in tight:
        if r["d"] != d:
            continue
        if r["cl"] == "C_NO_CEIL" and r["st"] != "BLOCK" and 0.85 <= r["p"] < 0.96 and r["k"] >= kmin:
            out.append(dict(r, cls="core", ask=r["a"]))
        elif r["cl"] == "B_STD_YES" and r["p"] >= 0.96:
            ask = min(0.99, r["a"] + anchor_bump)
            out.append(dict(r, cls="anchor", ask=ask, k=kappa(ask, r["p"])))
    return out


def build(pool, M, policy, team_cap_nhl=None, max_per_game=3, posted_cap=None):
    if policy == "R3":  # safest rung per player, players by kappa
        best = {}
        for r in pool:
            k = r["sub"] + "|" + r["g"]
            if k not in best or (r["p"], -r["ask"]) > (best[k]["p"], -best[k]["ask"]):
                best[k] = r
        cand = sorted(best.values(), key=lambda r: (-r["k"], -r["p"], r["t"]))
    else:  # R2: all rungs by kappa, one per player enforced in fill
        cand = sorted(pool, key=lambda r: (-r["k"], -r["p"], r["t"]))
    legs, lm, pl, gm, tm = [], 0.0, set(), collections.Counter(), collections.Counter()
    target = math.log(M)
    for r in cand:
        if lm >= target:
            break
        pk = r["sub"] + "|" + r["g"]
        if pk in pl or gm[r["g"]] >= max_per_game:
            continue
        if team_cap_nhl and r["sp"] == "nhl" and tm[r["g"] + r["team"]] >= team_cap_nhl:
            continue
        step = -math.log(r["ask"])
        if posted_cap and lm + step > math.log(posted_cap * M) and lm + step >= target:
            continue  # would overshoot T1; try a smaller step
        legs.append(r); lm += step; pl.add(pk); gm[r["g"]] += 1; tm[r["g"] + r["team"]] += 1
    lp = sum(math.log(r["p"]) for r in legs)
    lam = sum(1 - r["p"] for r in legs)
    return {"reached": lm >= target - 1e-12, "n": len(legs), "games": len(gm), "posted": math.exp(lm),
            "p_win": math.exp(lp), "R": math.exp(lp + lm), "lam": lam,
            "miss": sum(1 - r["y"] for r in legs), "legs": legs}


def capacity(pool, max_per_game=3):
    best = {}
    for r in pool:
        k = r["sub"] + "|" + r["g"]
        if k not in best or r["p"] > best[k]["p"]:
            best[k] = r
    by_g = collections.defaultdict(list)
    for r in best.values():
        by_g[r["g"]].append(r)
    lm_cap = lm_nocap = 0.0
    for L in by_g.values():
        L.sort(key=lambda r: -(-math.log(r["ask"])))
        lm_cap += sum(-math.log(r["ask"]) for r in L[:max_per_game])
        lm_nocap += sum(-math.log(r["ask"]) for r in L)
    return math.exp(lm_cap), math.exp(lm_nocap)


ft4_rows, ft4_sum = [], []
variants = {
    "R3": dict(policy="R3"),
    "R2": dict(policy="R2"),
    "R3_k75": dict(policy="R3", kmin=0.75),
    "R3_prot+1.8c": dict(policy="R3", bump=0.018),
    "R3_nhlteam1": dict(policy="R3", team=1),
    "R3_T1cap1.25": dict(policy="R3", pcap=1.25),
    "R2_prot+1.8c": dict(policy="R2", bump=0.018),
}
cap_rows = []
for d in SLATES:
    base = pool_for(d)
    c3, cno = capacity(base)
    cap_rows.append({"d": d, "cap_3pg": round(c3, 2), "cap_nocap": round(cno, 2)})
for name, v in variants.items():
    for M in (100, 250, 500, 1000):
        agg = {"reached": 0, "legs": [], "R": [], "lam": 0.0, "miss": 0, "pwin": 0.0}
        for d in SLATES:
            pool = pool_for(d, anchor_bump=v.get("bump", 0.0), kmin=v.get("kmin", 0.0))
            t = build(pool, M, v["policy"], team_cap_nhl=v.get("team"), posted_cap=v.get("pcap"))
            ft4_rows.append({"variant": name, "M": M, "d": d, "reached": t["reached"], "n": t["n"], "games": t["games"],
                             "posted": round(t["posted"], 1), "p_win": t["p_win"], "R": round(t["R"], 4),
                             "lam": round(t["lam"], 2), "miss": t["miss"]})
            if t["reached"]:
                agg["reached"] += 1; agg["legs"] += t["legs"]; agg["R"].append(t["R"])
                agg["lam"] += t["lam"]; agg["miss"] += t["miss"]; agg["pwin"] += t["p_win"]
        c = cell(agg["legs"]) if agg["legs"] else {"n": 0}
        ft4_sum.append({"variant": name, "M": M, "slates_reached": agg["reached"],
                        "mean_R": round(sum(agg["R"]) / len(agg["R"]), 3) if agg["R"] else None,
                        "sum_pwin": round(agg["pwin"], 4), "sum_lam": round(agg["lam"], 1), "misses": agg["miss"],
                        "chosen_leg_cal": c})
OUT["ft4_capacity"] = cap_rows
OUT["ft4_ladder_summary"] = ft4_sum

# ---------------------------------------------------------------- FT5 Dabble 16 walk-forward variants
def dabble_pool(d):
    return [r for r in tight if r["d"] == d and r["p"] >= 0.90 and r["st"] != "BLOCK"]


def dabble(pool, score, cap=2):
    cand = sorted(pool, key=lambda r: (-score(r), r["t"]))
    for c in (cap, 3):
        legs, pl, gm = [], set(), collections.Counter()
        for r in cand:
            pk = r["sub"] + "|" + r["g"]
            if pk in pl or gm[r["g"]] >= c:
                continue
            legs.append(r); pl.add(pk); gm[r["g"]] += 1
            if len(legs) == 16:
                return legs, c
    return None, None


def shrink_table(before):
    """Walk-forward band adjustment: hit - p by band on all tight legs graded before the slate (>= 80 legs)."""
    rows = [r for r in tight if r["d"] < before and r["p"] >= 0.90]
    t = {}
    for b in ("90-93", "93-96", "96-98", "98+"):
        rr = [r for r in rows if band(r["p"]) == b]
        t[b] = (sum(r["y"] - r["p"] for r in rr) / len(rr)) if len(rr) >= 80 else 0.0
    return t


ft5_rows, ft5_sum = [], collections.defaultdict(lambda: {"slips": 0, "legs": [], "clean": 0, "exp_clean": 0.0, "ge15": 0, "exp_ge15": 0.0})
for d in SLATES:
    pool = dabble_pool(d)
    st = shrink_table(d)
    vs = {
        "D1_rank_p_cap2": (lambda r: r["p"], 2),
        "D1b_rank_p_cap1team_nhl": (lambda r: r["p"], 2),
        "D4_rank_p_capped_965": (lambda r: min(r["p"], 0.965) + 1e-4 * r["p"], 2),
        "D5_rank_wf_shrunk_p": (lambda r: r["p"] + st.get(band(r["p"]), 0.0), 2),
        "D6_no_ceil_only": (lambda r: r["p"] if r["cl"] == "C_NO_CEIL" else -1, 2),
    }
    for name, (sc, cap) in vs.items():
        pl = pool
        if name == "D6_no_ceil_only":
            pl = [r for r in pool if r["cl"] == "C_NO_CEIL"]
        legs, used_cap = dabble(pl, sc, cap)
        if not legs:
            ft5_rows.append({"v": name, "d": d, "filled": False}); continue
        if name == "D1b_rank_p_cap1team_nhl":
            # enforce one NHL leg per team on top of D1
            seen, keep = set(), []
            for r in sorted(pl, key=lambda r: (-r["p"], r["t"])):
                pk = r["sub"] + "|" + r["g"]
                tk = r["g"] + r["team"]
                if any(x["sub"] + "|" + x["g"] == pk for x in keep):
                    continue
                if sum(1 for x in keep if x["g"] == r["g"]) >= 2:
                    continue
                if r["sp"] == "nhl" and tk in seen:
                    continue
                keep.append(r)
                if r["sp"] == "nhl":
                    seen.add(tk)
                if len(keep) == 16:
                    break
            if len(keep) < 16:
                ft5_rows.append({"v": name, "d": d, "filled": False}); continue
            legs = keep
        pr = math.prod(r["p"] for r in legs)
        p15 = pr * (1 + sum((1 - r["p"]) / r["p"] for r in legs))
        hits = sum(r["y"] for r in legs)
        ft5_rows.append({"v": name, "d": d, "filled": True, "cap": used_cap, "hits": hits, "p16": round(pr, 4),
                         "p_ge15": round(p15, 4), "mean_p": round(sum(r["p"] for r in legs) / 16, 4),
                         "n_nhl": sum(1 for r in legs if r["sp"] == "nhl"), "n_yes": sum(1 for r in legs if r["cl"] == "B_STD_YES"),
                         "n_96p": sum(1 for r in legs if r["p"] >= 0.96)})
        s = ft5_sum[name]
        s["slips"] += 1; s["legs"] += legs; s["clean"] += int(hits == 16); s["exp_clean"] += pr
        s["ge15"] += int(hits >= 15); s["exp_ge15"] += p15
OUT["ft5_dabble_rows"] = ft5_rows
OUT["ft5_dabble_summary"] = [{"v": k, "slips": v["slips"], "clean": v["clean"], "exp_clean": round(v["exp_clean"], 2),
                              "ge15": v["ge15"], "exp_ge15": round(v["exp_ge15"], 2), "leg_cal": cell(v["legs"])}
                             for k, v in ft5_sum.items()]

# ---------------------------------------------------------------- FT6 placed legs: booster classes split (ask-anchored)
P = [r for r in load(PLACED) if r.get("y") is not None and r.get("a") is not None and r["ld"] < SEAL]
seen = {}
for r in P:
    key = (r["m"], r["s"])
    if key not in seen:
        seen[key] = dict(r, asks=[r["a"]])
    else:
        seen[key]["asks"].append(r["a"])
U = []
for r in seen.values():
    m = r["m"]; ser = m.split("-")[0]
    g = m.split("-")[1] if "-" in m else m
    if "NCAAMB" in ser or "NCAAB" in ser or "CBB" in ser or "WCBB" in ser:
        cls = "XX_NCAAB"
    elif r.get("prop") and r["s"] == "yes":
        cls = "PROT_YES" if r.get("prot") else "STD_YES_PROP"
    elif r.get("prop"):
        cls = "NO_CEIL"
    elif "TEAMTOTAL" in ser:
        cls = "TEAMTOTAL_" + r["s"].upper()
    elif "TOTAL" in ser:
        cls = "TOTAL_" + r["s"].upper()
    elif "SPREAD" in ser:
        cls = "SPREAD_" + r["s"].upper()
    elif r["s"] == "yes":
        cls = "ML_YES"
    else:
        cls = "OTHER"
    a = sum(r["asks"]) / len(r["asks"])
    U.append({"d": r["ld"], "g": g, "y": r["y"], "p": a, "cls": cls, "sp": r["sp"], "ser": ser})
ft6 = []
for cls in sorted({u["cls"] for u in U}):
    for lo, hi in ((0.85, 0.90), (0.90, 0.96), (0.96, 1.0)):
        for f in ("dev", "test", "all"):
            rows = [u for u in U if u["cls"] == cls and lo <= u["p"] < hi and (f == "all" or fold(u["d"]) == f)]
            if len(rows) >= 10:
                ft6.append({"k": f"{cls}|{lo:.2f}-{hi:.2f}|{f}", **cell(rows)})
# by sport for game-total NO 85-96 (core sports only)
for sp in ("nba", "nhl", "nfl", "ncaaf"):
    rows = [u for u in U if u["cls"] in ("TOTAL_NO", "TEAMTOTAL_NO") and u["sp"] == sp and 0.85 <= u["p"] < 0.96]
    if rows:
        ft6.append({"k": f"TOTALS_NO_any|{sp}|0.85-0.96|all", **cell(rows)})
# leave-one-date-out on total+teamtotal NO 85-96
tn = [u for u in U if u["cls"] in ("TOTAL_NO", "TEAMTOTAL_NO") and 0.85 <= u["p"] < 0.96]
lodo = []
for d in sorted({u["d"] for u in tn}):
    rr = [u for u in tn if u["d"] != d]
    c = cell(rr)
    lodo.append(c["gap_pp"])
ft6.append({"k": "TOTALS_NO_any|85-96|LODO_gap_range", "min": min(lodo) if lodo else None, "max": max(lodo) if lodo else None,
            "dates": len(lodo), **cell(tn)})
OUT["ft6_placed"] = ft6

for k, v in OUT.items():
    with open(os.path.join(HERE, f"{k}.jsonl"), "w") as f:
        for row in v:
            f.write(json.dumps(row, default=float) + "\n")

if __name__ == "__main__":
    for k in ("ft0_repro", "ft1_width_kappa", "ft4_capacity", "ft4_ladder_summary", "ft5_dabble_summary", "ft6_placed"):
        print("==", k)
        for row in OUT[k]:
            print(json.dumps(row))
    print("== ft2_regime")
    for row in OUT["ft2_regime"]:
        if row["k"].endswith("by_slate"):
            print(row["k"], [(s["d"][5:], s["state"], s["trail_gap_pp"], s["day"].get("gap_pp"), s["day"].get("n")) for s in row["states"]])
        else:
            print(json.dumps(row))
    print("== ft3_dependence")
    for row in OUT["ft3_dependence"]:
        print(json.dumps(row))
