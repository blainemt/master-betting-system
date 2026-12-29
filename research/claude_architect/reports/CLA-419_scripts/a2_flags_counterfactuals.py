"""CLA-419 analysis 2: pre-bet flags on placed assists legs, leg-level two-sided contrasts and ticket counterfactuals.

All flags use only fields known before the bet (as-of box window, ask, series, rung, ticket composition).
Realised fields (r_*, actual, minutes) are used only to grade.

Flags (on assists legs):
  NO_CEIL     side == no (standing order already bans player NO ceilings)
  STD_YES     YES on the standard series (standing order: YES props must be *PROT)
  PROT_U96    *PROT YES with ask < 0.96 (CLA-276/296/394)
  WEAK_CUSH   YES floor in CLA-325 class BARE or UNVERIFIED
  PA_THIN     YES floor where the potential-assist twin per game x 0.5 < rung + 0.5
              (i.e. fewer than about 2 potential assists per rung unit; fixed in advance, no tuning)
  LOW_A2P     YES floor with box assist-to-pass a2p_box < 0.15 (secondary passer)
  LOST_TGT    YES floor with CLA-230 prev.tos >= 0.20 (only where CLA-230 rows exist)
  WIN_RATE    YES floor whose last-20 window cleared the rung in < 85% of games (n20 >= 8)
  OVEREXP     slot beyond the 25% day cap: the same leg on more than 25% of that day's assists tickets
              (keeps the first ceil(0.25 x day tickets) slots by ticket order, flags the rest)
"""
import json, os, collections, math
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
ROOT = "/workspace/master-betting/"
L = [json.loads(l) for l in open(OUT + "ast_legs_feat.jsonl")]
T = {json.loads(l)["combo"]: json.loads(l) for l in open(OUT + "tickets.jsonl")}

fills = {}
for line in open(ROOT + "data/real_kalshi_combos.jsonl"):
    if '"combo_fill"' not in line:
        continue
    d = json.loads(line)
    if d.get("event") == "combo_fill":
        fills[d["ticker"]] = {"mult": d.get("filled_mult"), "stake": d.get("stake"), "pp": d.get("protected_picks")}


def cls(r):
    if r["s"] == "no":
        return "NO_CEILING"
    m, n, k = r.get("f_m20"), r.get("f_n20") or 0, r["rung"]
    if m is None or n < 8 or k is None:
        return "UNVERIFIED"
    if (k == 2 and m >= 5.0) or (k == 4 and m >= 7.5):
        return "CORE"
    if (k == 2 and 4.0 <= m < 5.0) or (k == 4 and 6.0 <= m < 7.5) or (k == 6 and m >= 9.0):
        return "THIN"
    return "BARE"


# day caps
day_tk = collections.defaultdict(set)
for r in L:
    day_tk[r["gdate"]].add(r["combo"])
seen = collections.Counter()
for r in sorted(L, key=lambda r: (r["gdate"], r["combo"])):
    k = r["t"] + "|" + r["s"]
    seen[k] += 1
    cap = math.ceil(0.25 * len(day_tk[r["gdate"]]))
    r["overexp"] = seen[k] > cap and len(day_tk[r["gdate"]]) >= 4

for r in L:
    r["cls"] = cls(r)
    y = r["s"] == "yes"
    w = r.get("f_w_ast") or []
    r["fl"] = {
        "NO_CEIL": r["s"] == "no",
        "STD_YES": y and not r["prot"],
        "PROT_U96": y and r["prot"] and r["ask"] is not None and r["ask"] < 0.96,
        "WEAK_CUSH": y and r["cls"] in ("BARE", "UNVERIFIED"),
        "PA_THIN": y and r.get("f_pa20") is not None and r["rung"] is not None and 0.5 * r["f_pa20"] < r["rung"] + 0.5,
        "LOW_A2P": y and r.get("f_a2p_box") is not None and r["f_a2p_box"] < 0.15,
        "LOST_TGT": y and r.get("t_tos") is not None and r["t_tos"] >= 0.20,
        "WIN_RATE": y and len(w) >= 8 and r["rung"] is not None and sum(a >= r["rung"] for a in w) / len(w) < 0.85,
        "OVEREXP": r["overexp"],
    }
FL = list(L[0]["fl"].keys())


def gap(rows, key=lambda r: r["gdate"]):
    g = [r for r in rows if r["o"] in ("hit", "miss") and r["ask"] is not None]
    n = len(g)
    if n == 0:
        return (0, None, None, None, None)
    e = [(r["o"] == "hit") - r["ask"] for r in g]
    m = sum(e) / n
    cl = collections.defaultdict(float)
    for r, x in zip(g, e):
        cl[key(r)] += x - m
    G = len(cl)
    se = math.sqrt(sum(v * v for v in cl.values()) * G / max(G - 1, 1)) / n
    return n, sum(r["o"] == "hit" for r in g) / n, sum(r["ask"] for r in g) / n, 100 * m, 100 * se


def contrast(a, b, key=lambda r: r["gdate"]):
    """difference in (hit - ask) between flagged a and unflagged b, cluster bootstrap-free: combine SEs."""
    ga, gb = gap(a, key), gap(b, key)
    if not ga[0] or not gb[0]:
        return None
    return ga[3] - gb[3], math.sqrt(ga[4] ** 2 + gb[4] ** 2)


uniq = {}
for r in L:
    uniq.setdefault(r["t"] + "|" + r["s"], r)
U = list(uniq.values())
print("== leg level (unique legs; OVEREXP is slot level). gap = hit - ask, SE clustered by date")
print("flag        | flagged n hit ask gap±se | unflagged(same side) n hit ask gap±se | contrast")
for f in FL:
    base = L if f == "OVEREXP" else U
    side = (lambda r: True) if f in ("OVEREXP",) else ((lambda r: r["s"] == "no") if f == "NO_CEIL" else (lambda r: r["s"] == "yes"))
    if f == "NO_CEIL":
        a = [r for r in base if r["s"] == "no"]; b = [r for r in base if r["s"] == "yes"]
    else:
        a = [r for r in base if side(r) and r["fl"][f]]; b = [r for r in base if side(r) and not r["fl"][f]]
    ga, gb, c = gap(a), gap(b), contrast(a, b)
    fmt = lambda g: f"{g[0]:4d} {g[1]:.3f} {g[2]:.3f} {g[3]:+5.1f}±{g[4]:.1f}" if g[0] else "   0"
    print(f"{f:11s} | {fmt(ga)} | {fmt(gb)} | " + (f"{c[0]:+.1f}±{c[1]:.1f}" if c else "-"))

print("== cushion class on unique YES legs")
for c in ("CORE", "THIN", "BARE", "UNVERIFIED"):
    g = gap([r for r in U if r["s"] == "yes" and r["cls"] == c])
    if g[0]:
        print(f"{c:10s} n={g[0]:3d} hit={g[1]:.3f} ask={g[2]:.3f} gap={g[3]:+.1f}±{g[4]:.1f}")
    g = gap([r for r in U if r["s"] == "yes" and r["prot"] and r["cls"] == c])
    if g[0]:
        print(f"  PROT only n={g[0]:3d} hit={g[1]:.3f} ask={g[2]:.3f} gap={g[3]:+.1f}±{g[4]:.1f}")

# ---------- ticket counterfactuals ----------
byc = collections.defaultdict(list)
for r in L:
    byc[r["combo"]].append(r)
RULES = {f: (lambda r, f=f: r["fl"][f]) for f in FL}
RULES["STANDING(NO_CEIL|STD_YES)"] = lambda r: r["fl"]["NO_CEIL"] or r["fl"]["STD_YES"]
RULES["STANDING+PROT_U96"] = lambda r: r["fl"]["NO_CEIL"] or r["fl"]["STD_YES"] or r["fl"]["PROT_U96"]
RULES["TOPIC(PA_THIN|LOW_A2P|LOST_TGT)"] = lambda r: r["fl"]["PA_THIN"] or r["fl"]["LOW_A2P"] or r["fl"]["LOST_TGT"]
RULES["ALL_ASSISTS_LEGS"] = lambda r: True
print("== ticket counterfactuals (297 graded tickets with an assists leg; drop flagged assists legs, no replacement)")
print("rule | tickets touched | legs removed | misses removed | hits removed (passed winners) | tickets saved | 1-miss tickets after | median mult kept")
for nm, f in RULES.items():
    touched = rm = rmm = rmh = saved = one = 0
    keep = []
    for c, legs in byc.items():
        t = T[c]
        rmv = [r for r in legs if f(r)]
        if not rmv:
            continue
        touched += 1; rm += len(rmv)
        mm = sum(r["o"] == "miss" for r in rmv); hh = sum(r["o"] == "hit" for r in rmv)
        rmm += mm; rmh += hh
        left = t["nmiss"] - mm
        if t["nmiss"] > 0 and left == 0:
            saved += 1
        if left == 1:
            one += 1
        p = 1.0
        for r in rmv:
            if r["ask"]:
                p *= r["ask"]
        keep.append(p)
    keep.sort()
    mk = keep[len(keep) // 2] if keep else None
    print(f"{nm:32s} {touched:4d} {rm:5d} {rmm:4d} {rmh:5d} {saved:3d} {one:3d} {mk if mk is None else round(mk, 3)}")

# baseline miss distribution for tickets with an assists leg
dist = collections.Counter()
for c in byc:
    dist[min(T[c]["nmiss"], 6)] += 1
print("miss count distribution (6 = 6+)", sorted(dist.items()))
am = collections.Counter()
for c, legs in byc.items():
    t = T[c]
    a = sum(r["o"] == "miss" for r in legs)
    am[(min(t["nmiss"], 4), min(a, 4))] += 1
print("(ticket misses, assists misses)", sorted(am.items()))
with open(OUT + "ast_legs_flagged.jsonl", "w") as fo:
    for r in L:
        fo.write(json.dumps(r) + "\n")
json.dump(fills, open(OUT + "fills_slim.json", "w"))
