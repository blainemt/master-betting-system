#!/usr/bin/env python3
"""CLA-633 pass 2: injury-news precursor, last-start vs 3-start change, totals residual,
dose of path absorption, gainer NO-ceiling x path chronological split.
Research only; reads jq-derived JSONL extracts; writes results2.json beside this script."""
import json, math, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analysis as A  # noqa: E402

R = A.R
OUT = A.OUT


def main():
    res = {}
    ev = list(A.rj(os.path.join(R, "CLA-259_scripts/ev.jsonl")))
    # ---- 1. velocity drop in a start (known once that start ends) -> next-start delay (IL proxy)
    by = defaultdict(list)
    for r in ev:
        by[(r["p"], r["s"])].append(r)
    rows = []
    for (p, s), ls in by.items():
        ls.sort(key=lambda r: r["d"])
        for i, r in enumerate(ls):
            if r.get("va") is None or r.get("v_base") is None:
                continue
            drop = r["va"] - r["v_base"] - (r.get("dr1") or 0.0)
            # season end guard: only starts before Sep 1 so a 'no next start' is meaningful
            if r["d"] >= f"{s}-09-01":
                continue
            if i + 1 < len(ls):
                nxt = ls[i + 1]
                gap = (dt(nxt["d"]) - dt(r["d"]))
            else:
                gap = 999
            rows.append({"drop": drop, "gap": gap, "pit": r.get("pit"), "s": s})
    cells = {}
    for name, f in (("drop_le_m2", lambda x: x <= -2.0), ("m2_to_m1", lambda x: -2.0 < x <= -1.0),
                    ("m1_to_m0p5", lambda x: -1.0 < x <= -0.5), ("steady", lambda x: -0.5 < x < 0.5),
                    ("up_0p5", lambda x: x >= 0.5)):
        v = [r for r in rows if f(r["drop"])]
        n = len(v)
        if n == 0:
            continue
        long_gap = sum(1 for r in v if r["gap"] >= 11) / n
        none = sum(1 for r in v if r["gap"] == 999) / n
        cells[name] = {"n": n, "next_gap_ge_11d": round(long_gap, 4), "no_next_start_in_season": round(none, 4),
                       "se_ge11": round(math.sqrt(long_gap * (1 - long_gap) / n), 4)}
    res["1_drop_to_next_start_delay"] = cells

    # ---- 2. d1 (last start) vs d3 (three starts) in the ladder tilt, legs vs final mid
    legs, _ = A.build_legs()
    rr = []
    for l in legs:
        if l["d3"] is None or l["d1"] is None or not (0.03 <= l["mid"] <= 0.97):
            continue
        rr.append({**l, "off": A.lo(l["mid"]), "dv3": A.clip(l["d3"]), "dv1": A.clip(l["d1"])})
    res["2_d1_vs_d3"] = {"d3_only": A.offset_logit(rr, ["dv3"], "p"), "d1_only": A.offset_logit(rr, ["dv1"], "p"),
                         "both": A.offset_logit(rr, ["dv3", "dv1"], "p")}

    # ---- 3. totals residual vs close on combined starter velocity (2023-2026 game table)
    evd = {(r["g"], r["p"]): A.clip(r["d3"]) for r in ev if r.get("d3") is not None}
    tr = []
    for f in A.rj(os.path.join(R, "CLA-121_scripts/feat.jsonl")):
        h = evd.get((f["pk"], f["hp"]))
        a = evd.get((f["pk"], f["ap"]))
        if h is None or a is None or f.get("tl") is None or f.get("tot") is None:
            continue
        tr.append({"res": f["tot"] - f["tl"], "sumdv": h + a, "d": f["d"],
                   "over": 1 if f["tot"] > f["tl"] else 0, "push": f["tot"] == f["tl"], "tp": f.get("tp")})
    res["3_totals_residual_on_sumdv"] = A.ols(tr, "res", ["sumdv"], "d")
    ov = [{**r, "y": r["over"], "off": A.lo(r["tp"])} for r in tr if not r["push"] and r["tp"] is not None]
    res["3_over_vs_close_price"] = A.offset_logit(ov, ["sumdv"], "d")

    # ---- 4. dose: path absorption by |dv| band (pitcher-game mean ladder move, 8-92c)
    pg = defaultdict(list)
    for l in legs:
        if l["mid6"] is None or l["d3"] is None:
            continue
        if not (0.08 <= l["mid"] <= 0.92 and 0.08 <= l["mid6"] <= 0.92):
            continue
        pg[l["pg"]].append(l)
    band = defaultdict(list)
    for k, ls in pg.items():
        dv = A.clip(ls[0]["d3"])
        mv = sum(A.lo(x["mid"]) - A.lo(x["mid6"]) for x in ls) / len(ls)
        b = "le_m1" if dv <= -1 else ("m1_m0p5" if dv <= -0.5 else ("steady" if dv < 0.5 else ("p0p5_p1" if dv < 1 else "ge_p1")))
        band[b].append(mv)
    res["4_absorption_by_band"] = {b: {"n": len(v), "mean_move_logodds": round(sum(v) / len(v), 4),
                                       "se": round(sd(v) / math.sqrt(len(v)), 4)} for b, v in band.items()}

    # ---- 5. chronological halves for the two lock-zone cells that matter
    halves = defaultdict(list)
    for l in legs:
        if l["d3"] is None:
            continue
        dv = A.clip(l["d3"])
        h = "H1_AprJun" if l["d"] < "2026-07-01" else "H2_JulSep"
        ya = l["ask"]
        na = 1 - l["bid"]
        if 0.85 <= ya <= 0.99 and dv <= -0.5:
            halves[f"yes_floor_decliner|{h}"].append({"yy": l["y"], "pa": ya, "pm": l["mid"], "pg": l["pg"]})
        if 0.85 <= ya <= 0.99 and -0.5 < dv < 0.5:
            halves[f"yes_floor_steady|{h}"].append({"yy": l["y"], "pa": ya, "pm": l["mid"], "pg": l["pg"]})
        if 0.85 <= na <= 0.99 and dv >= 0.5:
            halves[f"no_ceiling_gainer|{h}"].append({"yy": 1 - l["y"], "pa": na, "pm": 1 - l["mid"], "pg": l["pg"]})
        if 0.85 <= na <= 0.99 and -0.5 < dv < 0.5:
            halves[f"no_ceiling_steady|{h}"].append({"yy": 1 - l["y"], "pa": na, "pm": 1 - l["mid"], "pg": l["pg"]})
        if 0.85 <= na <= 0.99 and dv <= -0.5:
            halves[f"no_ceiling_decliner|{h}"].append({"yy": 1 - l["y"], "pa": na, "pm": 1 - l["mid"], "pg": l["pg"]})
    res["5_lockzone_halves"] = {k: {"vs_ask": A.cell(v, "pa"), "vs_mid": A.cell(v, "pm")} for k, v in sorted(halves.items())}

    # ---- 6. any-move (|6h->final| >= 2c) YES floors at 85c+: chronological halves
    mv = defaultdict(list)
    for l in legs:
        if l["mid6"] is None:
            continue
        if not (0.85 <= l["ask"] <= 0.99):
            continue
        h = "H1" if l["d"] < "2026-07-01" else "H2"
        tag = "moved_ge2c" if abs(l["mid"] - l["mid6"]) >= 0.02 else "flat"
        mv[f"{tag}|{h}"].append({"yy": l["y"], "pa": l["ask"], "pm": l["mid"], "pg": l["pg"]})
    res["6_yes_floor_any_move_halves"] = {k: {"vs_ask": A.cell(v, "pa"), "vs_mid": A.cell(v, "pm")} for k, v in sorted(mv.items())}

    with open(os.path.join(OUT, "results2.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print("ok")


def dt(s):
    import datetime
    return datetime.date.fromisoformat(s).toordinal()


def sd(v):
    m = sum(v) / len(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / max(1, len(v) - 1))


if __name__ == "__main__":
    main()
