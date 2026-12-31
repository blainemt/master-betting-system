"""CLA-968 s3:
 A. Agreement gate (thread 1r21vru, row 1) with a second estimator that is not the leg's own price:
    leave-one-out ladder probability from the other rungs (CLA-957 extracts).
    Period markets: lf957.jsonl (own mid p, ladder arms p2/p4/pg/pc).  Tracker prop/line ladders: lk957.jsonl (p, q2/qs/qa).
    Fixed rule: AGREE = own mid >= 0.90 and ladder arm >= 0.90 ; DISAGREE = own mid >= 0.90 and arm < 0.90.
    Also the no-fit conservative arm min(mid, ladder) scored by Brier against the mid.
 B. 'Bigger claimed edges underperform smaller ones' (thread 1tn8ydm, new entrant rank 105):
    claimed edge = production calibrated p (cp1) - tight mid, tracker universe g781.jsonl, fixed buckets.
 C. harvest path of the 42 new entrants (posts.jsonl: discovered_by, comment count, text length).
"""
import json, math, collections
import numpy as np
B = "/workspace/master-betting/"
R = B + "research/claude_architect/reports/"

def cs(g, f):
    n = len(g)
    if n == 0: return None
    v = np.array([f(r) for r in g]); mu = float(v.mean())
    by = collections.defaultdict(float)
    for r, x in zip(g, v): by[r["d"]] += x - mu
    D = len(by)
    se = math.sqrt(D / (D - 1) * sum(s * s for s in by.values())) / n if D > 1 else float("nan")
    return dict(n=n, D=D, mu=mu, se=se)

def row(g, pk="p"):
    k = cs(g, lambda r: r["y"] - r[pk])
    if not k: return None
    return dict(n=k["n"], dates=k["D"], hit=round(float(np.mean([r["y"] for r in g])), 4), mid=round(float(np.mean([r[pk] for r in g])), 4),
                gap_pp=round(100 * k["mu"], 2), se_pp=round(100 * k["se"], 2), z=round(k["mu"] / k["se"], 2) if k["se"] == k["se"] and k["se"] > 0 else None,
                brier=round(float(np.mean([(r["y"] - r[pk]) ** 2 for r in g])), 5))

out = {}
# ---------- A. agreement gate
lf = [json.loads(l) for l in open(R + "CLA-957_scripts/lf957.jsonl")]
lk = [json.loads(l) for l in open(R + "CLA-957_scripts/lk957.jsonl")]
for r in lf: r["d"] = "2026-" + r["d"]
A = {}
def gate(rows, arm, lab, extra=lambda r: True, tight=None):
    g = [r for r in rows if r.get(arm) is not None and r["p"] >= 0.8995 and r["d"] < "2026-12-27" and extra(r) and (tight is None or r["w"] <= tight)]
    ag = [r for r in g if r[arm] >= 0.8995]; dis = [r for r in g if r[arm] < 0.8995]
    res = dict(all=row(g), agree=row(ag), disagree=row(dis))
    if dis:
        res["disagree_mean_arm"] = round(float(np.mean([r[arm] for r in dis])), 4)
        res["disagree_arm_gap_pp"] = round(100 * float(np.mean([r["y"] - r[arm] for r in dis])), 2)
    # paired Brier: min(mid, arm) vs mid, date-clustered
    k = cs(g, lambda r: (r["y"] - min(r["p"], r[arm])) ** 2 - (r["y"] - r["p"]) ** 2)
    if k: res["dbrier_min_vs_mid_e4"] = [round(1e4 * k["mu"], 2), round(1e4 * k["se"], 2)]
    # mid-matched: disagree legs vs agree legs in the same 1c mid bin
    bins = collections.defaultdict(lambda: [[], []])
    for r in ag: bins[int(round(r["p"] * 100))][0].append(r["y"])
    for r in dis: bins[int(round(r["p"] * 100))][1].append(r["y"])
    num = 0.0; wsum = 0
    for b, (a_, d_) in bins.items():
        if a_ and d_:
            num += len(d_) * (np.mean(d_) - np.mean(a_)); wsum += len(d_)
    res["matched_disagree_minus_agree_pp"] = round(100 * num / wsum, 2) if wsum else None
    res["matched_n_disagree"] = wsum
    A[lab] = res
    print("A", lab, json.dumps(res))
for arm in ("p2", "p4", "pg", "pc"):
    gate(lf, arm, "period_" + arm)
gate(lf, "p4", "period_p4_tight3", tight=3)
gate(lf, "p4", "period_p4_NBA", extra=lambda r: r["sp"] == "NBA")
gate(lf, "p4", "period_p4_NHL", extra=lambda r: r["sp"] == "NHL")
for arm in ("q2", "qs", "qa"):
    gate(lk, arm, "tracker_" + arm)
gate(lk, "q2", "tracker_q2_yes_floor", extra=lambda r: r["side"] == "yes" and r["mk"].startswith("player"))
gate(lk, "q2", "tracker_q2_no_ceiling", extra=lambda r: r["side"] == "no" and r["mk"].startswith("player"))
gate(lk, "q2", "tracker_q2_lines", extra=lambda r: not r["mk"].startswith("player"))
# chronological halves for the main arms
for lab, rows_, arm in (("period_p4", lf, "p4"), ("tracker_q2", lk, "q2")):
    ds = sorted({r["d"] for r in rows_ if r["d"] < "2026-12-27"}); cut = ds[len(ds) // 2]
    gate([r for r in rows_ if r["d"] < cut], arm, lab + "_first_half")
    gate([r for r in rows_ if r["d"] >= cut], arm, lab + "_second_half")
out["A_agreement"] = A
# ---------- B. claimed edge buckets on tracker universe
g7 = [json.loads(l) for l in open(R + "CLA-781_scripts/g781.jsonl")]
g7 = [r for r in g7 if r.get("cp1") is not None and r.get("m") is not None and r["d"] < "2026-12-27" and r.get("w") is not None and r["w"] <= 5 and r["m"] >= 0.5]
print("g781 usable", len(g7), "dates", len({r["d"] for r in g7}))
Bk = {}
EB = [(-1, -0.10, "<=-10"), (-0.10, -0.05, "-10..-5"), (-0.05, -0.02, "-5..-2"), (-0.02, 0.02, "-2..+2"), (0.02, 0.05, "+2..+5"), (0.05, 0.10, "+5..+10"), (0.10, 1, ">+10")]
def edge_tab(rows_, lab):
    t = []
    for lo, hi, nm in EB:
        g = [r for r in rows_ if lo < r["cp1"] - r["m"] <= hi]
        if not g: continue
        km = cs(g, lambda r: r["y"] - r["m"]); kc = cs(g, lambda r: r["y"] - r["cp1"])
        t.append(dict(edge=nm, n=km["n"], dates=km["D"], claimed_pp=round(100 * float(np.mean([r["cp1"] - r["m"] for r in g])), 2),
                      hit=round(float(np.mean([r["y"] for r in g])), 4), mid=round(float(np.mean([r["m"] for r in g])), 4),
                      realized_vs_mid_pp=round(100 * km["mu"], 2), se_pp=round(100 * km["se"], 2),
                      realized_vs_model_pp=round(100 * kc["mu"], 2),
                      brier_mid=round(float(np.mean([(r["y"] - r["m"]) ** 2 for r in g])), 5), brier_model=round(float(np.mean([(r["y"] - r["cp1"]) ** 2 for r in g])), 5)))
    Bk[lab] = t
    for x in t: print("B", lab, x)
edge_tab(g7, "all_mid50+")
edge_tab([r for r in g7 if r["m"] >= 0.8995], "mid90+")
edge_tab([r for r in g7 if r["m"] >= 0.8995 and r["cls"] == "yes_floor"], "mid90+_yes_floor")
edge_tab([r for r in g7 if r["m"] >= 0.8995 and r["cls"] == "no_ceiling"], "mid90+_no_ceiling")
edge_tab([r for r in g7 if r["m"] >= 0.8995 and r["cls"] not in ("yes_floor", "no_ceiling", "ml")], "mid90+_tails")
for s in sorted({r["s"] for r in g7}):
    edge_tab([r for r in g7 if r["s"] == s], "sport_" + s)
# slope of realized on claimed (share of the claimed edge that shows up), date-clustered, plus halves
def slope(rows_):
    x = np.array([r["cp1"] - r["m"] for r in rows_]); e = np.array([r["y"] - r["m"] for r in rows_])
    sxx = float((x * x).sum()); b = float((x * e).sum() / sxx)
    by = collections.defaultdict(float)
    for r, xi, ei in zip(rows_, x, e): by[r["d"]] += xi * (ei - b * xi)
    D = len(by); se = math.sqrt(D / (D - 1) * sum(s * s for s in by.values())) / sxx
    return dict(n=len(rows_), slope=round(b, 3), se=round(se, 3))
ds = sorted({r["d"] for r in g7}); cut = ds[len(ds) // 2]
Bk["slope_all"] = slope(g7); Bk["slope_90"] = slope([r for r in g7 if r["m"] >= 0.8995])
Bk["slope_first_half"] = slope([r for r in g7 if r["d"] < cut]); Bk["slope_second_half"] = slope([r for r in g7 if r["d"] >= cut])
print("B slopes", {k: v for k, v in Bk.items() if k.startswith("slope")})
out["B_claimed_edge"] = Bk
# ---------- C. harvest path of the new entrants
drift = json.load(open(R + "CLA-968_scripts/o1_catalog_drift.json"))
ids = {r["id"]: r for r in drift["new"]}
C = []
for ln in open(B + "research/discovery/reddit_alpha/posts.jsonl"):
    try: p = json.loads(ln)
    except Exception: continue
    if p.get("id") in ids:
        C.append(dict(rank=ids[p["id"]]["rank"], id=p["id"], sub=p.get("subreddit"), created=p.get("created_date"), by=p.get("discovered_by"),
                      sources=p.get("sources"), sport=p.get("sport"), ncom=p.get("num_comments"), ups=p.get("score"),
                      textlen=len(p.get("selftext") or ""), captured_comments=len(p.get("top_comments") or [])))
C.sort(key=lambda r: r["rank"])
out["C_new_entrants"] = C
cnt = collections.Counter(str(c["by"]) for c in C)
print("C discovered_by", dict(cnt), "no created date", sum(1 for c in C if not c["created"]), "no captured comments", sum(1 for c in C if c["captured_comments"] == 0),
      "empty text", sum(1 for c in C if c["textlen"] == 0))
for c in C[:8]: print("C", c)
json.dump(out, open(R + "CLA-968_scripts/o3_agreement_edge.json", "w"), indent=1)
