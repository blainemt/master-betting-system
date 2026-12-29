"""CLA-435 s03: robustness of the placed-leg whistle signal.

1. Which ticket-legs lack an ask or grade (dropped in s02).
2. Within-date placebo: permute crew z across games of the same sport and date (keeps slate and
   class mix), recompute pooled signed slope, rule W2/W3 rescues and removed excess. 500 draws.
3. Leave-one-date-out slopes and date-clustered SE.
4. Control for the known placed-leg costs: PROT YES under 96c, and class fixed effects
   (slope of (y-a) residualised on class x sport means).
"""
import json, math, random, collections

S = "research/claude_architect/reports/CLA-435_scripts/"
T3 = 0.4307
DIR = {"PROT_FLOOR_YES": 1, "STD_PROP_YES": 1, "TOTAL_FLOOR_YES": 1, "PROP_CEILING_NO": -1, "TAIL_TOTAL_NO": -1}
SCORING_NO = ("PROP_CEILING_NO", "TAIL_TOTAL_NO")
FLOOR_YES = ("PROT_FLOOR_YES", "STD_PROP_YES", "TOTAL_FLOOR_YES")

L0 = [json.loads(l) for l in open(S + "legs435.jsonl")]
drop = collections.Counter((r["sport"], r["cls"], "a_none" if r["a"] is None else "y=" + str(r["y"])) for r in L0
                           if r["a"] is None or r["y"] not in (0, 1))
print("dropped ticket-legs", sum(drop.values()), drop.most_common(12))
print("dropped by date", collections.Counter(r["d"] for r in L0 if r["a"] is None).most_common(8))

for r in L0:
    r["g"] = r["game"] or r["tk"]
    r["s"] = DIR.get(r["cls"], 0)
L = [r for r in L0 if r["a"] is not None and r["y"] in (0, 1)]


def uniq(rows):
    U = {}
    for r in rows:
        k = r["tk"] + "|" + r["sd"]
        if k not in U:
            U[k] = dict(r, al=[])
        U[k]["al"].append(r["a"])
    for u in U.values():
        u["a"] = sum(u["al"]) / len(u["al"])
    return list(U.values())


def slope(rows, zkey="z", resid=None, cl="g"):
    rows = [r for r in rows if r.get(zkey) is not None and r["s"] != 0]
    xs = [r["s"] * r[zkey] for r in rows]
    es = [(r["y"] - r["a"]) - (resid[(r["sport"], r["cls"])] if resid else 0) for r in rows]
    n = len(rows)
    mx, me = sum(xs) / n, sum(es) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (e - me) for x, e in zip(xs, es)) / sxx
    G = collections.defaultdict(float)
    for r, x, e in zip(rows, xs, es):
        G[r[cl]] += (x - mx) * (e - me - b * (x - mx))
    se = math.sqrt(sum(v * v for v in G.values())) / sxx
    return b * 100, se * 100, n, len(G)


U = uniq(L)
b, se, n, g = slope(U)
print(f"\npooled signed slope (unique legs) {b:.2f} pp/z se {se:.2f} t {b/se:.2f} n {n} games {g}")
b2, se2, _, gd = slope(U, cl="d")
print(f"  date-clustered: se {se2:.2f} t {b2/se2:.2f} dates {gd}")
# class fixed effects
cm = collections.defaultdict(list)
for u in U:
    cm[(u["sport"], u["cls"])].append(u["y"] - u["a"])
cm = {k: sum(v) / len(v) for k, v in cm.items()}
b3, se3, _, _ = slope(U, resid=cm)
print(f"  class-FE residualised: {b3:.2f} se {se3:.2f} t {b3/se3:.2f}")
# exclude PROT YES under 96c
b4, se4, n4, _ = slope([u for u in U if not (u["cls"] == "PROT_FLOOR_YES" and u["a"] < 0.96)])
print(f"  excl PROT<96c: {b4:.2f} se {se4:.2f} t {b4/se4:.2f} n {n4}")
for sp in ("nba", "nhl", "ncaab"):
    for cls in ("PROP_CEILING_NO", "STD_PROP_YES", "PROT_FLOOR_YES"):
        rr = [u for u in U if u["sport"] == sp and u["cls"] == cls]
        if len([r for r in rr if r["z"] is not None]) > 50:
            bb, ss, nn, gg = slope(rr)
            bd, sd_, _, dd = slope(rr, cl="d")
            print(f"  {sp} {cls}: {bb:.2f} se {ss:.2f} (game) / {sd_:.2f} (date, {dd} dates) n {nn} games {gg}")

# leave-one-date-out
print("\nleave-one-date-out pooled signed slope")
dates = sorted(set(u["d"] for u in U))
lodo = {}
for d in dates:
    rr = [u for u in U if u["d"] != d]
    bb, ss, nn, gg = slope(rr)
    lodo[d] = (round(bb, 2), round(bb / ss, 2))
print(lodo)
print("dates with most signed unique legs", collections.Counter(u["d"] for u in U if u["z"] is not None and u["s"] != 0).most_common(5))

# ---- within-date placebo --------------------------------------------------------------------
TK = collections.defaultdict(list)
for r in L0:
    TK[r["ticket"]].append(r)
gz = {}
for r in L0:
    if r["z"] is not None:
        gz[(r["sport"], r["d"], r["g"])] = r["z"]
groups = collections.defaultdict(list)
for (sp, d, g), z in gz.items():
    groups[(sp, d)].append(g)


def rules_eval(zmap):
    res = {}
    for nm, f in (("W1", lambda l, z: l["cls"] in SCORING_NO and z > T3),
                  ("W2", lambda l, z: l["cls"] in FLOOR_YES and z < -T3),
                  ("W3", lambda l, z: (l["cls"] in SCORING_NO and z > T3) or (l["cls"] in FLOOR_YES and z < -T3))):
        resc = 0
        exc = 0.0
        for t, legs in TK.items():
            miss = sum(1 for l in legs if l["y"] == 0)
            v = []
            for l in legs:
                z = zmap.get((l["sport"], l["d"], l["g"]))
                if z is not None and l["a"] is not None and f(l, z):
                    v.append(l)
            if not v:
                continue
            exc += sum(l["a"] - l["y"] for l in v)
            if miss > 0 and miss == sum(1 for l in v if l["y"] == 0):
                resc += 1
        res[nm] = (resc, exc)
    return res


obs = rules_eval(gz)
print("\nobserved rules", obs)
random.seed(435)
draws = collections.defaultdict(list)
sl = []
for it in range(500):
    zm = {}
    for key, gl in groups.items():
        zs = [gz[(key[0], key[1], g)] for g in gl]
        random.shuffle(zs)
        for g, z in zip(gl, zs):
            zm[(key[0], key[1], g)] = z
    re_ = rules_eval(zm) if it < 200 else None
    if re_:
        for k, v in re_.items():
            draws[k].append(v)
    for u in U:
        u["zp"] = zm.get((u["sport"], u["d"], u["g"]))
    bb, ss, _, _ = slope(U, zkey="zp")
    sl.append(bb)
p_slope = sum(1 for x in sl if x >= b) / len(sl)
print(f"placebo slope: mean {sum(sl)/len(sl):.2f} sd {math.sqrt(sum((x-sum(sl)/len(sl))**2 for x in sl)/len(sl)):.2f} "
      f"one-sided p(>= obs {b:.2f}) = {p_slope:.3f} (500 within-date permutations)")
out = {"slope_obs": b, "slope_p": p_slope, "slope_placebo_mean": sum(sl) / len(sl)}
for k, v in draws.items():
    rs = [x[0] for x in v]
    ex = [x[1] for x in v]
    pr = sum(1 for x in rs if x >= obs[k][0]) / len(rs)
    pe = sum(1 for x in ex if x >= obs[k][1]) / len(ex)
    print(f"placebo {k}: rescues mean {sum(rs)/len(rs):.1f} (obs {obs[k][0]}, p {pr:.3f}); "
          f"excess mean {sum(ex)/len(ex):.1f} (obs {obs[k][1]:.1f}, p {pe:.3f})")
    out[k] = {"obs_rescues": obs[k][0], "placebo_rescues_mean": sum(rs) / len(rs), "p_rescues": pr,
              "obs_excess": obs[k][1], "placebo_excess_mean": sum(ex) / len(ex), "p_excess": pe}
json.dump(out, open(S + "out_s03.json", "w"), indent=1)
