"""CLA-968 s2b: detail passes on wf968_flags.jsonl (written by s2).
 A. confidence-threshold sweep (0.80 / 0.88 / 0.95 / 0.99 / 0.9987) and minimum-history sweep, forward gap of GOOD and BAD
 B. pooled (inverse-variance across panels) forward gaps, all bands and 90c+
 C. persistence slope: forward residual on the cell's prior gap (date-clustered), per panel and pooled
 D. cell-level table of flagged cells (leg-weighted prior gap and forward gap)
 E. placed legs: does BAD add anything inside the existing 'YES floor under 96c' rule?
 F. leg-level vs date-block confidence: disagreement by history length
"""
import json, math, collections
import numpy as np
R = "/workspace/master-betting/research/claude_architect/reports/"
rows = [json.loads(l) for l in open(R + "CLA-968_scripts/wf968_flags.jsonl")]
P = collections.defaultdict(list)
for r in rows: P[r["src"]].append(r)

def cs(g, f=lambda r: r["y"] - r["m"]):
    n = len(g)
    if n == 0: return None
    v = np.array([f(r) for r in g]); mu = float(v.mean())
    by = collections.defaultdict(float)
    for r, x in zip(g, v): by[r["d"]] += x - mu
    D = len(by)
    se = math.sqrt(D / (D - 1) * sum(s * s for s in by.values())) / n if D > 1 else float("nan")
    return dict(n=n, D=D, gap=round(100 * mu, 2), se=round(100 * se, 2), z=round(mu / se, 2) if se == se and se > 0 else None,
                hit=round(float(np.mean([r["y"] for r in g])), 4), mid=round(float(np.mean([r["m"] for r in g])), 4))

def pool(parts):
    parts = [p for p in parts if p and p["se"] == p["se"] and p["se"] > 0]
    if not parts: return None
    w = [1 / (p["se"] ** 2) for p in parts]
    mu = sum(wi * p["gap"] for wi, p in zip(w, parts)) / sum(w); se = 1 / math.sqrt(sum(w))
    return dict(panels=len(parts), n=sum(p["n"] for p in parts), gap=round(mu, 2), se=round(se, 2), z=round(mu / se, 2))

out = {}
s90 = lambda r: int(round(r["m"] * 1000)) >= 900
# A. threshold sweep on block confidence
A = []
for thr in (0.80, 0.88, 0.95, 0.99, 0.9987):
    for minn in (60, 200, 500):
        for lab, sel in (("all", lambda r: True), ("m90", s90)):
            good, bad = [], []
            for src in ("trk", "per", "mlb", "plc"):
                el = [r for r in P[src] if r["cb"] is not None and r["Ntr"] >= minn and sel(r)]
                # conservative confidence = the less extreme of leg-level and block confidence
                g = cs([r for r in el if min(r["cb"], r["cr"]) >= thr]); b = cs([r for r in el if max(r["cb"], r["cr"]) <= 1 - thr])
                pre_g = [r["pre"] for r in el if min(r["cb"], r["cr"]) >= thr]; pre_b = [r["pre"] for r in el if max(r["cb"], r["cr"]) <= 1 - thr]
                if g: g["src"] = src; g["pre"] = round(100 * float(np.mean(pre_g)), 2); good.append(g)
                if b: b["src"] = src; b["pre"] = round(100 * float(np.mean(pre_b)), 2); bad.append(b)
            A.append(dict(thr=thr, minn=minn, band=lab, good=pool(good), bad=pool(bad),
                          good_by={g["src"]: [g["n"], g["pre"], g["gap"], g["se"]] for g in good},
                          bad_by={b["src"]: [b["n"], b["pre"], b["gap"], b["se"]] for b in bad}))
out["A_sweep"] = A
for a in A:
    if a["minn"] == 60 or (a["thr"] == 0.88): print("A", a["thr"], a["minn"], a["band"], "GOOD", a["good"], "BAD", a["bad"])
for a in A:
    if a["minn"] == 60 and a["thr"] in (0.88, 0.99): print("A-by", a["thr"], a["band"], "good", a["good_by"], "bad", a["bad_by"])
# C. persistence slope: fwd resid = b * pre  (no intercept), eligible legs
C = {}
for lab, sel in (("all", lambda r: True), ("m90", s90)):
    parts = []
    for src in ("trk", "per", "mlb", "plc"):
        el = [r for r in P[src] if r["pre"] is not None and sel(r)]
        if not el: continue
        x = np.array([r["pre"] for r in el]); e = np.array([r["y"] - r["m"] for r in el])
        sxx = float((x * x).sum()); b = float((x * e).sum() / sxx)
        by = collections.defaultdict(float)
        for r, xi, ei in zip(el, x, e): by[r["d"]] += xi * (ei - b * xi)
        D = len(by); se = math.sqrt(D / (D - 1) * sum(s * s for s in by.values())) / sxx
        C[lab + "_" + src] = dict(n=len(el), D=D, slope=round(b, 3), se=round(se, 3), z=round(b / se, 2))
        parts.append((b, se))
    w = [1 / s ** 2 for _, s in parts]; mu = sum(wi * b for wi, (b, _) in zip(w, parts)) / sum(w)
    C[lab + "_pooled"] = dict(slope=round(mu, 3), se=round(1 / math.sqrt(sum(w)), 3), z=round(mu * math.sqrt(sum(w)), 2))
out["C_slope"] = C
for k, v in C.items(): print("C", k, v)
# D. flagged cells
Dt = []
for src in ("trk", "per", "mlb", "plc"):
    cells = collections.defaultdict(list)
    for r in P[src]:
        if r["fb"] in ("GOOD", "BAD"): cells[(r["cell"], r["fb"])].append(r)
    for (c, f), g in sorted(cells.items(), key=lambda kv: -len(kv[1])):
        k = cs(g); Dt.append(dict(src=src, cell=c, flag=f, n=k["n"], dates=k["D"], pre=round(100 * float(np.mean([r["pre"] for r in g])), 2),
                                  fwd=k["gap"], se=k["se"], hit=k["hit"], mid=k["mid"]))
out["D_cells"] = Dt
for d in Dt:
    if d["n"] >= 100: print("D", d)
sgn = [(d["pre"] > 0) == (d["fwd"] > 0) for d in Dt if d["n"] >= 30]
print("D sign agreement cells n>=30:", sum(sgn), "of", len(sgn))
out["D_sign"] = [int(sum(sgn)), len(sgn)]
# E. placed YES floors under 96c: BAD vs not BAD
E = {}
fl = [r for r in P["plc"] if r["cat"] in ("FLOOR", "PFLOOR") and s90(r)]
for lab, sel in (("under96_BAD", lambda r: r["m"] < 0.9595 and r["fb"] == "BAD"), ("under96_notBAD_eligible", lambda r: r["m"] < 0.9595 and r["fb"] in ("GOOD", "NEUT")),
                 ("under96_INSUFF", lambda r: r["m"] < 0.9595 and r["fb"] == "INSUFF"), ("96plus_any", lambda r: r["m"] >= 0.9595),
                 ("under96_all", lambda r: r["m"] < 0.9595)):
    for cat in ("FLOOR", "PFLOOR"):
        E[lab + "_" + cat] = cs([r for r in fl if sel(r) and r["cat"] == cat])
out["E_placed_floors"] = E
for k, v in E.items(): print("E", k, v)
# also tracker + mlb floors/ceilings by 96 split for the class table
T = {}
for src in ("trk", "per", "mlb", "plc"):
    for cat in sorted({r["cat"] for r in P[src]}):
        for lab, lo, hi in (("90-93", 900, 930), ("93-95", 930, 950), ("95-97", 950, 970), ("97+", 970, 1001)):
            g = [r for r in P[src] if r["cat"] == cat and lo <= int(round(r["m"] * 1000)) < hi]
            k = cs(g)
            if k:
                k["brier"] = round(float(np.mean([(r["y"] - r["m"]) ** 2 for r in g])), 5); T[src + "|" + cat + "|" + lab] = k
out["T_class_bands"] = T
for k, v in T.items(): print("T", k, v)
# F. leg-level vs block disagreement by number of prior dates
F = collections.Counter()
for r in rows:
    if r["cb"] is None: continue
    hb = "D<10" if r["Dtr"] < 10 else ("D10-29" if r["Dtr"] < 30 else "D30+")
    F[(hb, r["fr"], r["fb"])] += 1
out["F_row_vs_block"] = {"|".join(k): v for k, v in sorted(F.items())}
print("F", out["F_row_vs_block"])
json.dump(out, open(R + "CLA-968_scripts/o2b_gate_detail.json", "w"), indent=1)
