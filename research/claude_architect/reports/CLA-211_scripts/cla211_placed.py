#!/usr/bin/env python3
"""CLA-211 follow-through on CLA-178: placed-ticket analyses.

Read-only. Inputs are JSONL extracts written by earlier briefs (no database).
Writes only into this folder (shadow backfill + printed tables).
Run:  python3 -I CLA-211_scripts/cla211_placed.py   (from research/claude_architect/reports)
"""
import json, math, sys, collections, importlib.util, os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/"
OUT = R + "CLA-211_scripts/"

spec = importlib.util.spec_from_file_location("proto", R + "CLA-178_scripts/cla178_rule_audit.py")
proto = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proto)

CORE = {"nba", "nhl", "nfl", "cbb", "cfb", "mlb"}
FOLDS = [("F0", "0000-00-00", "2026-10-31"), ("F1", "2026-11-01", "2026-11-15"), ("F2", "2026-11-16", "2026-11-30"),
         ("F3", "2026-12-01", "2026-12-10"), ("F4", "2026-12-11", "2026-12-20"), ("F5", "2026-12-21", "2026-12-31")]


def fold(d):
    for f, lo, hi in FOLDS:
        if lo <= d <= hi:
            return f
    return "F?"


def cse(rows, val, key="d"):
    """mean of val(row) with cluster-robust SE (clusters = row[key])."""
    n = len(rows)
    if n == 0:
        return None
    tot = collections.defaultdict(float)
    cnt = collections.Counter()
    for r in rows:
        tot[r[key]] += val(r)
        cnt[r[key]] += 1
    e = sum(tot.values()) / n
    D = len(tot)
    se = None
    if D > 1:
        se = math.sqrt(D / (D - 1) * sum((tot[c] - e * cnt[c]) ** 2 for c in tot)) / n
    return e, se, n, D


def line(label, rows, key="d"):
    if not rows:
        return f"{label:42s} n=0"
    e, se, n, D = cse(rows, lambda r: r["y"] - r["a"], key)
    ask = sum(r["a"] for r in rows) / n
    hit = sum(r["y"] for r in rows) / n
    br = sum((r["y"] - r["a"]) ** 2 for r in rows) / n
    return (f"{label:42s} n={n:5d} D={D:2d} ask={ask*100:5.1f} hit={hit*100:5.1f} "
            f"diff={e*100:+5.1f} se={(se*100 if se is not None else float('nan')):4.1f} brier={br:.4f}")


tl = [json.loads(l) for l in open(R + "CLA-175_scripts/tl.jsonl")]
noncore_tk = {r["tk"] for r in tl if r["sp"] not in CORE}
tl = [r for r in tl if r["tk"] not in noncore_tk]
by_tk = collections.defaultdict(list)
ndup = 0
_seen = set()
for r in tl:                      # the CLA-175 table repeats every leg of 4 tickets; keep one row per (ticket, market, side)
    k = (r["tk"], r["m"], r["s"])
    if k in _seen:
        ndup += 1
        continue
    _seen.add(k)
    by_tk[r["tk"]].append(r)
print("duplicate ticket-leg rows removed", ndup, "tickets dropped for a non-core leg", len(noncore_tk))
priced = {tk: L for tk, L in by_tk.items() if all(x["a"] is not None for x in L)}
print("== P1 replication of CLA-178 golden values")
print("core tickets", len(by_tk), "fully priced", len(priced), "slates", len({L[0]["ld"] for L in priced.values()}))

# ---- prototype run over every fully priced ticket (first real execution)
audits = {}
mism = collections.Counter()
for tk, L in priced.items():
    t = {"ticket_id": tk, "protected_picks": True, "asof_pt": L[0].get("ts"),
         "legs": [{"market_ticker": x["m"], "side": x["s"], "ask": x["a"]} for x in L]}
    a = proto.audit_ticket(t)
    for x, al in zip(L, a["legs"]):
        al["y"] = x["y"]
        al["d"] = x["d"]
        al["sp"] = x["sp"]
        if al["cls"] != x["cls"]:
            mism[(x["cls"], al["cls"], x["ser"])] += 1
        if al["k_game"] != x["k"]:
            mism[("k_game", x["k"], al["k_game"])] += 1
    a["settled"] = True
    a["n_miss"] = sum(1 - x["y"] for x in L)
    a["ticket_hit"] = int(a["n_miss"] == 0)
    a["slate"] = L[0]["ld"]
    audits[tk] = a
print("prototype class / k_game mismatches vs CLA-175 table:", dict(mism) if mism else "none")
with open(OUT + "combo_rule_audit_backfill.jsonl", "w") as fh:
    for a in audits.values():
        fh.write(json.dumps(a, separators=(",", ":")) + "\n")
print("backfill rows", len(audits), "ticket hits", sum(a["ticket_hit"] for a in audits.values()))
zc = collections.Counter(a["zone"] for a in audits.values())
print("zones", dict(zc))
fc = collections.Counter()
for a in audits.values():
    for l in a["legs"]:
        for f in l["flags"]:
            fc[f] += 1
print("ticket-leg flag counts", dict(fc))

# ---- unique legs, first appearance per (m, s); R178 status
allrows = []
for tk, a in audits.items():
    for l in a["legs"]:
        fl = set(l["flags"]) - {"NO_BID"}
        r = {"tk": tk, "m": l["market_ticker"], "s": l["side"], "a": l["ask"], "y": l["y"], "d": l["d"], "sp": l["sp"],
             "cls": l["cls"], "g": l["game"], "u": l["unit"], "kg": l["k_game"], "ku": l["k_unit"], "fl": fl,
             "slate": a["slate"]}
        allrows.append(r)


def r178(r):
    """first match wins"""
    if r["a"] < 0.85:
        return "R1_BELOW_BAND"
    if r["a"] >= 0.975:
        return "R2_PAD_HIGH"
    if r["cls"] == "PROT_YES" and r["a"] < 0.95:
        return "R8_PROT_SOFT"
    if r["ku"] >= 2:
        return "R3_SAME_PLAYER"
    return "ADMIT"


for r in allrows:
    r["st"] = r178(r)
    r["f"] = fold(r["d"])
seen = {}
for r in allrows:      # first appearance by (m, s, status)
    k = (r["m"], r["s"], r["st"])
    if k not in seen:
        seen[k] = r
U = list(seen.values())
seen2 = {}
for r in allrows:
    k = (r["m"], r["s"])
    if k not in seen2:
        seen2[k] = r
U2 = list(seen2.values())
print("unique (m,s,status) legs", len(U), "unique (m,s)", len(U2))
T = [r for r in U if r["d"] >= "2026-11-01"]

print("\n== P3 legs by R178 status, test dates (Nov 1+)")
for st in ["ADMIT", "R3_SAME_PLAYER", "R8_PROT_SOFT", "R2_PAD_HIGH", "R1_BELOW_BAND"]:
    print(line(st, [r for r in T if r["st"] == st]))
print("-- by fold: ADMIT vs flagged-in-band (R3/R8) vs R2 vs R1")
for f in ["F1", "F2", "F3", "F4", "F5"]:
    for st in ["ADMIT", "R3_SAME_PLAYER", "R8_PROT_SOFT", "R2_PAD_HIGH", "R1_BELOW_BAND"]:
        print(line(f + " " + st, [r for r in T if r["st"] == st and r["f"] == f]))

print("\n== P4 brief groups x R178 status (test dates)")
groups = {
    "ALL 90-99c": lambda r: 0.895 <= r["a"] <= 0.995,
    "PROT_YES 85-99c": lambda r: r["cls"] == "PROT_YES" and 0.845 <= r["a"] <= 0.995,
    "NO_CEIL 85-99c": lambda r: r["cls"] == "NO_CEIL" and 0.845 <= r["a"] <= 0.995,
    "TAIL 85-99c": lambda r: r["cls"] == "TAIL" and 0.845 <= r["a"] <= 0.995,
    "YES_PROP 85-99c": lambda r: r["cls"] == "YES_PROP" and 0.845 <= r["a"] <= 0.995,
}
for gname, gf in groups.items():
    G = [r for r in T if gf(r)]
    print(line(gname, G))
    for st in ["ADMIT", "R3_SAME_PLAYER", "R8_PROT_SOFT", "R2_PAD_HIGH"]:
        S = [r for r in G if r["st"] == st]
        if S:
            print(line("   " + st, S))
    for sp in ["nba", "nhl", "nfl", "cbb", "cfb", "mlb"]:
        S = [r for r in G if r["sp"] == sp]
        if S:
            print(line("   sport " + sp + " admit", [r for r in S if r["st"] == "ADMIT"]))
            print(line("   sport " + sp + " flagged", [r for r in S if r["st"] != "ADMIT"]))

# ---- walk-forward offsets by R178 status and class x status (earlier dates only)
print("\n== P4b walk-forward Brier: ask vs ask+offset(status) vs ask+offset(cls x status)")


def clip(p):
    return min(0.995, max(0.5, p))


cells = collections.defaultdict(lambda: [0.0, 0])
bydate = collections.defaultdict(list)
for r in U:
    bydate[r["d"]].append(r)
for d in sorted(bydate):
    for r in bydate[d]:
        c1 = cells[r["st"]]
        c2 = cells[r["cls"] + "|" + r["st"]]
        r["p1"] = clip(r["a"] + c1[0] / (c1[1] + 200))
        r["p2"] = clip(r["a"] + c2[0] / (c2[1] + 200))
    for r in bydate[d]:
        for k in (r["st"], r["cls"] + "|" + r["st"]):
            cells[k][0] += r["y"] - r["a"]
            cells[k][1] += 1


def wf(label, rows):
    if len(rows) < 30:
        return
    n = len(rows)
    b0 = sum((r["y"] - r["a"]) ** 2 for r in rows) / n
    out = [f"{label:28s} n={n:5d} D={len({r['d'] for r in rows}):2d} ask={b0:.4f}"]
    for p in ("p1", "p2"):
        e, se, _, _ = cse(rows, lambda r: (r["y"] - r[p]) ** 2 - (r["y"] - r["a"]) ** 2)
        out.append(f"{p}={b0+e:.4f} d={e:+.5f} se={se if se is None else round(se,5)}")
    hr = sum(r["y"] for r in rows) / n
    out.append(f"const={sum((r['y']-hr)**2 for r in rows)/n:.4f}")
    print("  ".join(out))


T = [r for r in U if r["d"] >= "2026-11-01"]
wf("all priced", T)
wf("in band 85-99", [r for r in T if 0.845 <= r["a"] <= 0.995])
for gname, gf in groups.items():
    wf(gname, [r for r in T if gf(r)])
for st in ["ADMIT", "R3_SAME_PLAYER", "R8_PROT_SOFT", "R2_PAD_HIGH", "R1_BELOW_BAND"]:
    wf(st, [r for r in T if r["st"] == st])
print("final offsets (pp):", {k: (round(100 * v[0] / (v[1] + 200), 2), v[1]) for k, v in sorted(cells.items()) if "|" not in k})

# ---- P5 ticket replay under R178
print("\n== P5 ticket replay (unique stripped leg sets, 2+ legs; SE clustered by slate)")


def best_per(L, keyf):
    best = {}
    for x in L:
        k = keyf(x)
        if k not in best or x["a"] > best[k]["a"]:
            best[k] = x
    return list(best.values())


def best_per_last(L, keyf):
    best = {}
    for x in L:
        k = keyf(x)
        if k not in best or x["a"] >= best[k]["a"]:
            best[k] = x
    return list(best.values())


def p_struct(K):
    """joint probability at asks with exact nesting for legs on one player and one stat"""
    groups = collections.defaultdict(list)
    p = 1.0
    for x in K:
        parts = x["m"].split("-")
        thr = None
        if len(parts) >= 4:
            try:
                thr = float(parts[3])
            except ValueError:
                thr = None
        if thr is None:
            p *= x["a"]
        else:
            groups[(parts[1], parts[2], parts[0].replace("PROT", ""))].append(x)
    for legs in groups.values():
        ys = [l["a"] for l in legs if l["s"] == "yes"]
        ns = [l["a"] for l in legs if l["s"] == "no"]
        if ys and ns:
            p *= max(0.0, min(ys) + min(ns) - 1.0)
        else:
            p *= min(ys or ns)
    return p


def unit_key(x):
    p = x["m"].split("-")
    return (p[1], p[2]) if len(p) >= 4 else ("solo", x["m"])


def game_key(x):
    return x["m"].split("-")[1]


def inband(L, hi=0.995):
    return [x for x in L if 0.845 <= x["a"] < hi]


VAR = {
    "V0 as placed": lambda L: L,
    "V2 band 85-99, all kept": lambda L: inband(L),
    "V3 band 85-99, best per game (GB-145)": lambda L: best_per(inband(L), game_key),
    "V3L same, ties to last listed": lambda L: best_per_last(inband(L), game_key),
    "W1 R1+R2 band 85-97": lambda L: inband(L, 0.975),
    "W2 W1 + R3 best per player": lambda L: best_per(inband(L, 0.975), unit_key),
    "W2b W1 + R8 drop soft PROT": lambda L: [x for x in inband(L, 0.975) if not (x["cls"] == "PROT_YES" and x["a"] < 0.95)],
    "W3 W2 + R8 (full R178)": lambda L: [x for x in best_per(inband(L, 0.975), unit_key) if not (x["cls"] == "PROT_YES" and x["a"] < 0.95)],
    "W4 W3 + best per game": lambda L: best_per([x for x in best_per(inband(L, 0.975), unit_key) if not (x["cls"] == "PROT_YES" and x["a"] < 0.95)], game_key),
    "W5 W3 without unprotected YES": lambda L: [x for x in best_per(inband(L, 0.975), unit_key) if not (x["cls"] == "PROT_YES" and x["a"] < 0.95) and x["cls"] != "YES_PROP"],
}
replay_rows = {}
for name, fn in VAR.items():
    uniq = {}
    for tk, L in priced.items():
        K = fn(L)
        if len(K) < 2:
            continue
        key = ",".join(sorted(x["m"] + "|" + x["s"] for x in K))
        if key in uniq:
            continue
        pa = 1.0
        for x in K:
            pa *= x["a"]
        uniq[key] = {"slate": L[0]["ld"], "n": len(K), "pa": pa, "y": int(all(x["y"] == 1 for x in K)),
                     "ps": p_struct(K), "miss": sum(1 - x["y"] for x in K), "emiss": sum(1 - x["a"] for x in K), "f": fold(L[0]["ld"])}
    rows = list(uniq.values())
    replay_rows[name] = rows

    def rep(label, rows):
        if not rows:
            return
        e, se, n, D = cse(rows, lambda r: r["y"] - r["pa"], "slate")
        w = sum(r["y"] for r in rows)
        ex = sum(r["pa"] for r in rows)
        br = sum((r["y"] - r["pa"]) ** 2 for r in rows) / n
        gm = math.exp(sum(-math.log(r["pa"]) for r in rows) / n)
        em, sem, _, _ = cse(rows, lambda r: r["miss"] - r["emiss"], "slate")
        print(f"{label:40s} n={n:3d} sl={D:2d} legs={sum(r['n'] for r in rows)/n:5.1f} win={w:3d} exp={ex:6.1f} "
              f"ratio={(w/ex if ex else float('nan')):.2f} diff={e*100:+5.1f} se={(se*100 if se else float('nan')):4.1f} "
              f"brier={br:.4f} gm_mult={gm:8.2f} xmiss={em:+.2f}({sem if sem is None else round(sem,2)}) "
              f"| struct exp={sum(r['ps'] for r in rows):6.1f} brier={sum((r['y']-r['ps'])**2 for r in rows)/n:.4f}")
    rep(name, rows)
    rep("   test folds only", [r for r in rows if r["f"] != "F0"])
    if name.startswith("W3") or name.startswith("V3") or name.startswith("W4"):
        for f in ["F1", "F2", "F3", "F4", "F5"]:
            rep("   " + f, [r for r in rows if r["f"] == f])

# legs R3 removes vs keeps (within in-band 85-97)
print("\n== P5b legs kept vs dropped by R3 (in band 85-97c, players with 2+ legs on a ticket), unique (m,s,role)")
role = {}
for tk, L in priced.items():
    K = inband(L, 0.975)
    grp = collections.defaultdict(list)
    for x in K:
        grp[unit_key(x)].append(x)
    for k, G in grp.items():
        if k[0] == "solo" or len(G) < 2:
            continue
        b = max(G, key=lambda x: x["a"])
        for x in G:
            rl = "kept" if x is b else "dropped"
            role.setdefault((x["m"], x["s"], rl), {"a": x["a"], "y": x["y"], "d": x["d"], "cls": x["cls"]})
for rl in ("kept", "dropped"):
    print(line("R3 " + rl, [v for k, v in role.items() if k[2] == rl and v["d"] >= "2026-11-01"]))

# ---- P6 same-player pair structure on placed legs
print("\n== P6 same-player pairs on placed in-band legs (unique m,s; residual y - ask; test dates)")
IB = [r for r in U2 if 0.845 <= r["a"] <= 0.995 and r["d"] >= "2026-11-01" and r["u"] != "T"]


def stat_of(m):
    s = m.split("-")[0].replace("PROT", "")
    return s


byu = collections.defaultdict(list)
for r in IB:
    byu[(r["g"], r["u"])].append(r)
pairs = collections.defaultdict(list)
for k, G in byu.items():
    for i in range(len(G)):
        for j in range(i + 1, len(G)):
            a, b = G[i], G[j]
            same_stat = stat_of(a["m"]) == stat_of(b["m"])
            same_side = a["s"] == b["s"]
            typ = ("same stat" if same_stat else "diff stat") + ", " + (("both " + a["s"]) if same_side else "yes+no")
            pairs[typ].append({"d": a["d"], "rr": (a["y"] - a["a"]) * (b["y"] - b["a"]), "both": a["y"] * b["y"],
                               "pp": a["a"] * b["a"], "v": ((a["y"] - a["a"]) ** 2 + (b["y"] - b["a"]) ** 2) / 2})
for typ, P in sorted(pairs.items()):
    n = len(P)
    cov, se, _, D = cse(P, lambda r: r["rr"])
    v = sum(r["v"] for r in P) / n
    jb, jse, _, _ = cse(P, lambda r: r["both"] - r["pp"])
    print(f"{typ:26s} pairs={n:5d} D={D:2d} corr={cov/v:+.3f} se={(se/v if se else float('nan')):.3f} "
          f"joint={sum(r['both'] for r in P)/n*100:5.1f} prod_asks={sum(r['pp'] for r in P)/n*100:5.1f} "
          f"diff={jb*100:+5.1f} se={(jse*100 if jse else float('nan')):4.1f}")

# ---- P7 R8 with the standard-series twin quote taken as of placement
print("\n== P7 protected YES floors vs standard twin quote at placement")
need = {}
for tk, L in priced.items():
    for x in L:
        if x["cls"] == "PROT_YES" and x["a"] < 1.0:
            k = x["m"]
            if k not in need:
                need[k] = x          # first appearance
twin = {m.replace("PROT", ""): m for m in need}


def ep(ts):
    from datetime import datetime
    try:
        return datetime.fromisoformat(ts).timestamp()
    except Exception:
        return None


qs = collections.defaultdict(list)
with open(R + "CLA-182_scripts/q.jsonl") as fh:
    for ln in fh:
        if '"KXNBA' not in ln and '"KXNFL' not in ln:
            continue
        q = json.loads(ln)
        if q["tk"] in twin and q["sd"] == "yes":
            qs[q["tk"]].append(q)
J = []
for std, pm in twin.items():
    x = need[pm]
    pt = ep(x["ts"]) if x.get("ts") else None
    Q = sorted(qs.get(std, []), key=lambda q: q["t"])
    if not Q:
        continue
    pre = [q for q in Q if q["t"] <= q["tip"]]
    asof = [q for q in pre if pt is not None and q["t"] <= pt]
    last = pre[-1] if pre else None
    q0 = asof[-1] if asof else None

    def mid(q):
        if q is None or q["a"] is None:
            return None
        return (q["a"] + q["b"]) / 2 if q.get("b") else q["a"]
    J.append({"m": pm, "d": x["d"], "a": x["a"], "y": x["y"], "sp": x["sp"], "tm_asof": mid(q0), "tm_last": mid(last),
              "age_min": ((pt - q0["t"]) / 60 if q0 else None), "after_tip": (pt is not None and last is not None and pt > last["tip"])})
print("protected YES unique legs", len(need), "with twin quotes", len(J), "with as-of-placement quote", sum(1 for r in J if r["tm_asof"] is not None),
      "placed after tip", sum(1 for r in J if r["after_tip"]))
print("dates", sorted(collections.Counter(r["d"] for r in J).items()))
A = [r for r in J if r["tm_asof"] is not None and not r["after_tip"]]
if A:
    n = len(A)
    prem = sum(r["a"] - r["tm_asof"] for r in A) / n
    ages = sorted(r["age_min"] for r in A)
    print(f"as-of set n={n} mean PROT ask={sum(r['a'] for r in A)/n:.4f} twin mid={sum(r['tm_asof'] for r in A)/n:.4f} premium={prem:.4f} "
          f"hit={sum(r['y'] for r in A)/n:.4f} median quote age min={ages[n//2]:.0f} p90={ages[int(n*0.9)]:.0f}")
    for lo, hi in [(0, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]:
        S = [r for r in A if lo <= r["a"] < hi]
        if S:
            print(line(f"  PROT ask {lo:.2f}-{hi:.2f}", S), f" twin_mid={sum(r['tm_asof'] for r in S)/len(S)*100:.1f}")
    for lo, hi in [(0, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]:
        S = [r for r in A if lo <= r["tm_asof"] < hi]
        if S:
            e, se, _, D = cse(S, lambda r: r["y"] - r["tm_asof"])
            print(f"  twin mid {lo:.2f}-{hi:.2f} n={len(S):4d} D={D} ask={sum(r['a'] for r in S)/len(S)*100:5.1f} twin={sum(r['tm_asof'] for r in S)/len(S)*100:5.1f} "
                  f"hit={sum(r['y'] for r in S)/len(S)*100:5.1f} hit-twin={e*100:+5.1f} se={(se*100 if se else float('nan')):.1f}")
    # 2x2: R8 (ask>=0.95) vs R8' (twin mid >= 0.90), fit Dec 21-23 / test Dec 24-26
    for lab, sel in [("fit Dec21-23", lambda r: "2026-12-21" <= r["d"] <= "2026-12-23"), ("test Dec24-26", lambda r: r["d"] >= "2026-12-24"), ("all", lambda r: True)]:
        S = [r for r in A if sel(r)]
        for name, f in [("ask>=.95", lambda r: r["a"] >= 0.95), ("ask<.95", lambda r: r["a"] < 0.95),
                        ("twin>=.90", lambda r: r["tm_asof"] >= 0.90), ("twin<.90", lambda r: r["tm_asof"] < 0.90),
                        ("ask<.95 & twin>=.90", lambda r: r["a"] < 0.95 and r["tm_asof"] >= 0.90),
                        ("ask<.95 & twin<.90", lambda r: r["a"] < 0.95 and r["tm_asof"] < 0.90),
                        ("ask>=.93", lambda r: r["a"] >= 0.93), ("ask<.93", lambda r: r["a"] < 0.93)]:
            X = [r for r in S if f(r)]
            if X:
                print(f"  {lab:14s} {name:22s} n={len(X):4d} ask={sum(r['a'] for r in X)/len(X)*100:5.1f} twin={sum(r['tm_asof'] for r in X)/len(X)*100:5.1f} hit={sum(r['y'] for r in X)/len(X)*100:5.1f}")
    # walk-forward Brier: PROT ask, twin mid, ask - premium(earlier dates), min(ask, twin)
    dates = sorted({r["d"] for r in A})
    acc = [0.0, 0]
    for d in dates:
        for r in [r for r in A if r["d"] == d]:
            r["p_wf"] = clip(r["a"] - (acc[0] / (acc[1] + 50)))
        for r in [r for r in A if r["d"] == d]:
            acc[0] += r["a"] - r["y"]
            acc[1] += 1
    for lab, S in [("all as-of", A), ("Dec 23+", [r for r in A if r["d"] >= "2026-12-23"])]:
        n = len(S)
        b_ask = sum((r["y"] - r["a"]) ** 2 for r in S) / n
        out = [f"  Brier {lab} n={n} D={len({r['d'] for r in S})} ask={b_ask:.4f}"]
        for nm, pf in [("twin_mid", lambda r: r["tm_asof"]), ("min(ask,twin)", lambda r: min(r["a"], r["tm_asof"])), ("ask-wf_shift", lambda r: r["p_wf"])]:
            e, se, _, _ = cse(S, lambda r: (r["y"] - pf(r)) ** 2 - (r["y"] - r["a"]) ** 2)
            out.append(f"{nm}={b_ask+e:.4f} d={e:+.5f} se={se if se is None else round(se,5)}")
        print("  ".join(out))
with open(OUT + "prot_twin_asof.jsonl", "w") as fh:
    for r in J:
        fh.write(json.dumps(r) + "\n")
