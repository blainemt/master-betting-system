"""CLA-968 s4:
 A. placed legs, 16 highest asks per date: all / existing rule (no YES floor under 96c) / not-BAD / both
 B. summary of harvest path of the 42 new entrants
 C. main-line accuracy vs coverage from closing prices (CLA-573 clv_book_rows: sp, d, g, po open, pc close, y),
    benchmark for the '77% accuracy' claim (thread 10ewy7l) and the 75% main-line target
"""
import json, math, collections
import numpy as np
R = "/workspace/master-betting/research/claude_architect/reports/"
rows = [json.loads(l) for l in open(R + "CLA-968_scripts/wf968_flags.jsonl")]
plc = [r for r in rows if r["src"] == "plc" and int(round(r["m"] * 1000)) >= 900]
by = collections.defaultdict(list)
for r in plc: by[r["d"]].append(r)
def top(g, N=16):
    s = sorted(g, key=lambda r: -r["m"])
    if len(s) < N: return None
    v = s[N - 1]["m"]; ab = [r for r in s if r["m"] > v]; ti = [r for r in s if r["m"] == v]
    hits = sum(r["y"] for r in ab) + (N - len(ab)) * np.mean([r["y"] for r in ti])
    exp = sum(r["m"] for r in ab) + (N - len(ab)) * v
    return hits, exp
isfloor = lambda r: r["cat"] in ("FLOOR", "PFLOOR")
arms = dict(all=lambda r: True,
            rule96=lambda r: not (isfloor(r) and r["m"] < 0.9595),
            notbad=lambda r: r["fb"] != "BAD",
            rule96_notbad=lambda r: (not (isfloor(r) and r["m"] < 0.9595)) and r["fb"] != "BAD",
            floors_only=lambda r: isfloor(r),
            floors_rule96=lambda r: isfloor(r) and r["m"] >= 0.9595)
res = collections.defaultdict(list)
for d, g in sorted(by.items()):
    base = top(g)
    if not base: continue
    for a, f in arms.items():
        t = top([r for r in g if f(r)])
        if t: res[a].append((d, t[0], t[1], base[0]))
A = {}
for a, v in res.items():
    h = np.array([x[1] for x in v]); e = np.array([x[2] for x in v]); b = np.array([x[3] for x in v]); dlt = h - b
    A[a] = dict(dates=len(v), hits=round(float(h.mean()), 3), expected_by_ask=round(float(e.mean()), 3), base_same_dates=round(float(b.mean()), 3),
                diff=round(float(dlt.mean()), 3), diff_se=(round(float(dlt.std(ddof=1) / math.sqrt(len(v))), 3) if len(v) > 1 else None))
    print("A", a, A[a])
# B
o3 = json.load(open(R + "CLA-968_scripts/o3_agreement_edge.json"))
C = o3["C_new_entrants"]
src = collections.Counter("+".join(sorted(c["sources"] or [])) for c in C)
Bsum = dict(n=len(C), by_source=dict(src), no_created=sum(1 for c in C if not c["created"]), zero_captured_comments=sum(1 for c in C if c["captured_comments"] == 0),
            zero_upvotes=sum(1 for c in C if not c["ups"]), sport_field=dict(collections.Counter(c["sport"] for c in C)),
            subs=dict(collections.Counter(c["sub"] for c in C)))
print("B", Bsum)
# C
cl = [json.loads(l) for l in open(R + "CLA-573_scripts/clv_book_rows.jsonl")]
print("clv rows", len(cl), dict(collections.Counter(r["sp"] for r in cl)))
Cc = {}
for sp in sorted({r["sp"] for r in cl}):
    g = [r for r in cl if r["sp"] == sp and r["pc"] is not None and r["d"] < "2026-12-27"]
    ds = sorted(r["d"] for r in g); cut = ds[len(ds) // 2]
    for lab, gg in (("all", g), ("early", [r for r in g if r["d"] < cut]), ("late", [r for r in g if r["d"] >= cut])):
        t = []
        for thr in (0.5, 0.6, 0.65, 0.7, 0.75, 0.8, 0.9):
            s = [(max(r["pc"], 1 - r["pc"]), r["y"] if r["pc"] >= 0.5 else 1 - r["y"]) for r in gg if max(r["pc"], 1 - r["pc"]) >= thr and r["pc"] != 0.5]
            if len(s) >= 20:
                t.append(dict(fav_p_min=thr, n=len(s), coverage=round(len(s) / len(gg), 3), accuracy=round(float(np.mean([x[1] for x in s])), 4), mean_p=round(float(np.mean([x[0] for x in s])), 4)))
        Cc[sp + "_" + lab] = dict(n=len(gg), first=min(r["d"] for r in gg), last=max(r["d"] for r in gg), table=t)
        if lab == "all" or sp in ("nba", "nfl", "ncaab"):
            print("C", sp, lab, len(gg), Cc[sp + "_" + lab]["first"], Cc[sp + "_" + lab]["last"], [(x["fav_p_min"], x["n"], x["coverage"], x["accuracy"], x["mean_p"]) for x in t])
json.dump(dict(A_placed_top16=A, B_new_entrant_path=Bsum, C_mainline=Cc), open(R + "CLA-968_scripts/o4_extras.json", "w"), indent=1)
