"""P5: drill-downs for CLA-454 (Dec 26 and earlier; holdout filter inherited from p1).

1. Poisson-binomial tails: P(wins <= observed) by posted region under ask and walk-forward p.
2. Removed-set calibration for each rule in a4_tickets (hits vs expected at ask).
3. Target-based trim (TGT): requested target T from the ledger fill row; M* = g_wf^-1(min(T, plateau));
   trim (waste order) to M*; payout = g_wf(M*). Plateau-capped targets flagged DOMINATED.
4. Near-certain misses list (ask >= 0.97) and independent TAIL boosters by series/line.
5. Leg reuse: share of missed ticket-legs whose leg sits on 2+ tickets of the same slate.
"""
import json, math, os, re, collections, statistics as st, importlib.util
D = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("p4", os.path.join(D, "p4_counterfactuals.py"))
# reuse helpers without re-running p4: copy minimal helpers instead
T = [json.loads(l) for l in open(os.path.join(D, "tickets454.jsonl"))]
L = [json.loads(l) for l in open(os.path.join(D, "legs454.jsonl"))]
A4 = [json.loads(l) for l in open(os.path.join(D, "a4_tickets.jsonl"))]
FC = json.load(open(os.path.join(D, "a3_fills_curves.json")))
curves = FC["curves"]
KN = [math.log(20), math.log(300), math.log(3000)]
byT = collections.defaultdict(list)
for l in L:
    byT[l["tk"]].append(l)
Tk = {t["tk"]: t for t in T}
OUT = {}


def feats(M):
    u = math.log(M)
    return [1.0, u] + [max(0.0, u - k) for k in KN]


def graw(beta, M):
    return math.exp(sum(b * x for b, x in zip(beta, feats(M))))


def g(beta, M):
    best = 0.0; m = 1.0
    while m < M:
        best = max(best, graw(beta, m)); m *= 1.15
    return max(best, graw(beta, M))


def plateau(beta):
    return g(beta, 1e5)


def g_inv(beta, F):
    m = 1.0
    while m < 1e6:
        if g(beta, m) >= F:
            return m
        m *= 1.03
    return None


def curve_for(d):
    ks = [k for k in curves if k < d]
    return curves[max(ks)] if ks else None


def stage(l):
    return "IND" if l["k"] == 1 else ("SG_first" if l["rg"] == 1 else "SG_added")


def band(a):
    return "<85" if a < 0.85 else "85-90" if a < 0.90 else "90-94" if a < 0.94 else "94-97" if a < 0.97 else "97+"


# walk-forward offsets (same as p4)
U = {}
for l in L:
    if l["y"] is None or l["a"] is None or not (0.5 <= l["a"] < 0.995):
        continue
    k = (l["m"], l["s"], stage(l))
    U.setdefault(k, l)
U = sorted(U.values(), key=lambda r: r["d"])
OFF = {}
for d in sorted(set(t["ld"] for t in T)):
    c = collections.defaultdict(lambda: [0.0, 0])
    for r in U:
        if r["d"] >= d:
            break
        cc = c[(r["cls"], stage(r), band(r["a"]))]
        cc[0] += r["y"] - r["a"]; cc[1] += 1
    OFF[d] = c


def q_wf(l, d):
    c = OFF[d].get((l["cls"], stage(l), band(l["a"])), [0.0, 0])
    return min(0.995, max(0.3, l["a"] + c[0] / (c[1] + 200)))


def waste(l, d):
    a = l["a"]
    if a >= 0.995:
        return 9.0
    return math.log(a / q_wf(l, d)) / math.log(1 / a)


def pb_cdf(ps, k):
    """P(sum Bernoulli(ps) <= k)."""
    dist = [1.0]
    for p in ps:
        nd = [0.0] * (len(dist) + 1)
        for i, v in enumerate(dist):
            nd[i] += v * (1 - p); nd[i + 1] += v * p
        dist = nd
    return sum(dist[: k + 1])


# 1. tails
reg = collections.defaultdict(lambda: {"ask": [], "wf": [], "w": 0})
for t in T:
    if not t["A"] or t["cashed"]:
        continue
    legs = byT[t["tk"]]
    if any(l["a"] is None for l in legs):
        continue
    M = 1 / t["A"]
    b = "<20" if M < 20 else "20+"
    reg[b]["ask"].append(t["A"])
    reg[b]["wf"].append(math.prod(q_wf(l, t["ld"]) for l in legs))
    reg[b]["w"] += int(t["won_legs"])
OUT["tails"] = {b: {"n": len(v["ask"]), "wins": v["w"], "E_ask": round(sum(v["ask"]), 2), "E_wf": round(sum(v["wf"]), 2),
                    "P_le_obs_ask": round(pb_cdf(v["ask"], v["w"]), 4), "P_le_obs_wf": round(pb_cdf(v["wf"], v["w"]), 4)}
                for b, v in reg.items()}

# 2. removed-set calibration per rule (recompute removed legs from kept counts is not stored; redo cheaply)
# store from a4 rows: we only kept n_keep; recompute removal for vetoes directly
rules_v = {"V_SGPROT": lambda l: l["cls"] == "PROT_YES" and stage(l) == "SG_added",
           "V_NC": lambda l: l["a"] >= 0.97 and l["cls"] in ("YES_PROP", "NO_CEIL", "PROT_YES"),
           "V_INDTAIL": lambda l: l["cls"] == "TAIL" and stage(l) == "IND" and l["a"] < 0.90,
           "V_PROT96": lambda l: l["cls"] == "PROT_YES" and l["a"] < 0.96}
elig = {r["tk"] for r in A4}
rc = {}
for name, pred in rules_v.items():
    rows = [l for tk in elig for l in byT[tk] if pred(l)]
    uniq = {}
    for l in rows:
        uniq.setdefault((l["m"], l["s"]), l)
    u = list(uniq.values())
    rc[name] = {"ticket_legs": len(rows), "unique": len(u), "hit": round(100 * sum(l["y"] for l in u) / len(u), 1) if u else None,
                "ask": round(100 * sum(l["a"] for l in u) / len(u), 1) if u else None,
                "excess_misses_unique": round(sum(l["a"] - l["y"] for l in u), 1)}
OUT["removed_set_calibration"] = rc

# 3. target-based trim
target = {}
for line in open("/workspace/master-betting/data/real_kalshi_combos.jsonl"):
    r = json.loads(line)
    tk = r.get("ticker") or r.get("market_ticker")
    if isinstance(tk, dict):
        tk = tk.get("market_ticker")
    if tk in Tk and r.get("target_multiple") not in (None, ""):
        try:
            target[tk] = float(r["target_multiple"])
        except Exception:
            pass
res = collections.defaultdict(lambda: collections.Counter())
rows_out = []
for a in A4:
    t = Tk[a["tk"]]
    d = t["ld"]
    beta = curve_for(d)
    legs = byT[t["tk"]]
    Tg = target.get(t["tk"])
    if Tg is None or beta is None:
        continue
    M0 = 1 / t["A"]
    pl = plateau(beta)
    dominated = Tg > pl
    Fgoal = min(Tg, pl * 0.98)
    Mstar = g_inv(beta, Fgoal) or M0
    keep = list(legs)
    M = M0
    for l in sorted(legs, key=lambda l: (-waste(l, d), l["a"])):
        if M <= Mstar * 1.0001 or len(keep) <= 1:
            break
        keep.remove(l); M /= 1 / l["a"]
    win = all(l["y"] == 1 for l in keep)
    pw0 = math.prod(q_wf(l, d) for l in legs)
    pw1 = math.prod(q_wf(l, d) for l in keep)
    F0 = t["contracts"] / t["stake"]
    F1 = g(beta, M) if M < M0 else F0
    b = "dominated" if dominated else ("over_built" if M < M0 else "on_target")
    for key in (b, "ALL"):
        R = res[key]
        R["n"] += 1; R["won0"] += int(t["won_legs"]); R["won1"] += int(win)
        R["stake"] += t["stake"]; R["e0"] += t["stake"] * F0 * pw0; R["e1"] += t["stake"] * F1 * pw1
        R["ew0"] += pw0; R["ew1"] += pw1; R["legs0"] += len(legs); R["legs1"] += len(keep)
        R["F0"] += F0; R["F1"] += F1; R["T"] += Tg
    rows_out.append({"tk": t["tk"], "ld": d, "tag": t["tag"], "T": Tg, "M0": round(M0, 1), "Mstar": round(Mstar, 1),
                     "F0": round(F0, 1), "F1": round(F1, 1), "n0": len(legs), "n1": len(keep), "dominated": dominated,
                     "won0": t["won_legs"], "won1": win, "pw0": pw0, "pw1": pw1})
OUT["target_trim"] = {k: {kk: round(vv, 3) for kk, vv in v.items()} for k, v in res.items()}
for k, v in OUT["target_trim"].items():
    v["e_per_$0"] = round(v["e0"] / v["stake"], 3); v["e_per_$1"] = round(v["e1"] / v["stake"], 3)
    v["meanF0"] = round(v["F0"] / v["n"], 1); v["meanF1"] = round(v["F1"] / v["n"], 1); v["meanT"] = round(v["T"] / v["n"], 1)
with open(os.path.join(D, "a5_target_trim.jsonl"), "w") as fh:
    for r in rows_out:
        fh.write(json.dumps(r) + "\n")
OUT["target_cover"] = {"tickets_in_a4": len(A4), "with_target": len(rows_out)}

# 4. near-certain misses and tail boosters
nc = []
seen = set()
for l in L:
    if l["y"] == 0 and l["a"] is not None and l["a"] >= 0.97 and (l["m"], l["s"]) not in seen:
        seen.add((l["m"], l["s"]))
        nc.append({"d": l["d"], "m": l["m"], "s": l["s"], "a": l["a"], "cls": l["cls"], "tag": l["tag"]})
OUT["near_certain_misses"] = sorted(nc, key=lambda r: r["d"])
tail = collections.defaultdict(list)
uq = {}
for l in L:
    if l["cls"] == "TAIL" and l["y"] is not None and l["a"] is not None:
        uq.setdefault((l["m"], l["s"]), l)
for l in uq.values():
    line = l["m"].split("-")[-1]
    num = re.sub(r"[^0-9]", "", line)
    kind = "TOTAL" if "TOTAL" in l["ser"] else "SPREAD" if "SPREAD" in l["ser"] else "OTHER"
    key = "%s|%s|%s|%s" % (l["sp"], kind, l["s"], "a90+" if l["a"] >= 0.90 else "a<90")
    if l["sp"] == "nhl" and kind == "TOTAL":
        key += "|line%s" % num
    tail[key].append(l)
OUT["tail_unique"] = {k: {"n": len(v), "ask": round(100 * sum(x["a"] for x in v) / len(v), 1),
                          "hit": round(100 * sum(x["y"] for x in v) / len(v), 1)} for k, v in sorted(tail.items()) if len(v) >= 8}

# 5. leg reuse
cnt = collections.Counter((l["ld"], l["m"], l["s"]) for l in L)
miss_rows = [l for l in L if l["y"] == 0]
OUT["leg_reuse"] = {"missed_ticket_legs": len(miss_rows),
                    "on_2plus_tickets": sum(1 for l in miss_rows if cnt[(l["ld"], l["m"], l["s"])] >= 2),
                    "unique_missed_legs": len(set((l["ld"], l["m"], l["s"]) for l in miss_rows))}
json.dump(OUT, open(os.path.join(D, "a5_out.json"), "w"), indent=1)
print(json.dumps({k: v for k, v in OUT.items() if k != "near_certain_misses"}, indent=1))
print("near-certain misses", len(nc))
for r in OUT["near_certain_misses"]:
    print(" ", r)
