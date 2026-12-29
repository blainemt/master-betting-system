"""CLA-787 W4: walk-forward 16-leg slip simulation on book-close events (wf_events.jsonl from wf_arms.py).

For every test date with wf_ok events, each builder arm picks exactly 16 legs:
  candidates: one fixed rung k (1.25 main run; 1.5 sensitivity), families tt_floor, tt_ceil, fm_floor, fm_ceil;
  NCAAB excluded (live-ticket exclusion);
  at most 2 legs per game; no R4 negative pair (fm_ceil with tt_floor on the favourite);
  no R14 pace pair (both teams' tt legs on the same side) in NBA/NFL;
  rank by the arm's p, take the top 16 (dates with fewer than 16 eligible legs are skipped).
Arms: N, R9P (CLA-750 R9'), WFS (walk-forward selected), SHIFT. Score: realized legs hit of 16, slip win,
and the arm's predicted slip probability (product). Paired per-date differences vs N with a date t.
"""
import json, math, collections
import numpy as np
R = "/workspace/master-betting/research/claude_architect/reports"
OUT = R + "/CLA-787_scripts"
ev = []
with open(OUT + "/wf_events.jsonl") as f:
    for l in f:
        e = json.loads(l)
        if e["wf_ok"] and e["sp"] != "ncaab":
            ev.append(e)
ARMS = ["N", "R9P", "WFS", "SHIFT"]
def build(day, arm, k):
    c = [e for e in day if e["k"] == k]
    c.sort(key=lambda e: -e[arm])
    pick = []; per = collections.Counter()
    for e in c:
        if per[e["g"]] >= 2: continue
        bad = False
        for p in pick:
            if p["g"] != e["g"]: continue
            fams = {p["fam"], e["fam"]}
            # R4: spread NO on favourite (fm_ceil) with favourite team YES floor
            if fams == {"fm_ceil", "tt_floor"}:
                tt = p if p["fam"] == "tt_floor" else e
                if tt["fav"]: bad = True
            # R14 pace pair: both teams' team totals, same side
            if p["fam"] == e["fam"] and p["fam"].startswith("tt") and p["side"] != e["side"] and e["sp"] in ("nba", "nfl"):
                bad = True
            # same team, same family duplicate
            if p["fam"] == e["fam"] and p["side"] == e["side"]: bad = True
        if bad: continue
        pick.append(e); per[e["g"]] += 1
        if len(pick) == 16: break
    return pick if len(pick) == 16 else None
out = {}
for k in (1.25, 1.5):
    byd = collections.defaultdict(list)
    for e in ev: byd[e["d"]].append(e)
    rows = []
    for d, day in sorted(byd.items()):
        rec = {"d": d}
        ok = True
        for a in ARMS:
            s = build(day, a, k)
            if s is None: ok = False; break
            rec[a] = {"hits": sum(e["y"] for e in s), "win": int(all(e["y"] for e in s)), "pred": float(np.prod([e[a] for e in s])), "pN": float(np.prod([e["N"] for e in s])), "mix": dict(collections.Counter(e["sp"] + ":" + e["fam"] for e in s))}
        if ok: rows.append(rec)
    res = {"k": k, "dates": len(rows)}
    for a in ARMS:
        h = np.array([r[a]["hits"] for r in rows]); w = np.array([r[a]["win"] for r in rows]); pr = np.array([r[a]["pred"] for r in rows])
        dh = h - np.array([r["N"]["hits"] for r in rows]); dw = w - np.array([r["N"]["win"] for r in rows])
        t_h = float(dh.mean() / (dh.std(ddof=1) / math.sqrt(len(dh)))) if dh.std(ddof=1) > 0 else None
        t_w = float(dw.mean() / (dw.std(ddof=1) / math.sqrt(len(dw)))) if dw.std(ddof=1) > 0 else None
        mix = collections.Counter()
        for r in rows: mix.update(r[a]["mix"])
        res[a] = {"leg_hit": round(float(h.mean() / 16), 4), "slip_win": round(float(w.mean()), 4), "pred_slip": round(float(pr.mean()), 4),
                  "d_legs_vs_N": round(float(dh.mean()), 3), "t_legs": None if t_h is None else round(t_h, 2), "d_win_vs_N": round(float(dw.mean()), 4), "t_win": None if t_w is None else round(t_w, 2),
                  "mix_top": mix.most_common(6)}
    # by sport-season blocks (chronological)
    blocks = collections.defaultdict(list)
    for r in rows: blocks[r["d"][:4]].append(r)
    res["by_year"] = {y: {a: {"leg_hit": round(float(np.mean([r[a]["hits"] for r in rs]) / 16), 4), "slip_win": round(float(np.mean([r[a]["win"] for r in rs])), 4)} for a in ARMS} | {"dates": len(rs)} for y, rs in sorted(blocks.items())}
    out[str(k)] = res
json.dump(out, open(OUT + "/res_wf_dabble16.json", "w"), indent=1)
print(json.dumps(out, indent=1))
