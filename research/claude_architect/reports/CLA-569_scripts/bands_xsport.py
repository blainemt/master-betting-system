#!/usr/bin/env python3
"""CLA-569 T1: EXT-003 price-band / side / maker-NO transfer, per sport.

Reads only JSONL extracts saved by earlier briefs (no database):
  CLA-182_scripts/panel.jsonl        graded tracker legs Dec 3-25 (NBA, NCAAB, NHL)
  CLA-174_scripts/panel_dec26.jsonl  Dec 26 legs (NBA, NHL) - holdout date
  CLA-057_scripts/dataset_a_dedup.jsonl  placed contracts, all sports (ask may be null)
Writes bands_xsport.json beside this script.
"""
import json, math, os, collections

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.dirname(HERE)
BANDS = [(0.0, 0.30), (0.30, 0.50), (0.50, 0.70), (0.70, 0.80), (0.80, 0.90), (0.90, 0.95), (0.95, 1.01)]


def band(p):
    for lo, hi in BANDS:
        if lo <= p < hi:
            return f"{int(lo*100)}-{int(min(hi,1)*100)}"
    return None


def load(path):
    out = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return out


def clustered(rows, f):
    """mean of f(row) with date-clustered SE. rows carry 'd'."""
    by = collections.defaultdict(list)
    for r in rows:
        by[r["d"]].append(f(r))
    n = sum(len(v) for v in by.values())
    if n == 0:
        return None, None, 0, 0
    mu = sum(sum(v) for v in by.values()) / n
    G = len(by)
    if G < 2:
        return mu, None, n, G
    s = sum((sum(v) - mu * len(v)) ** 2 for v in by.values())
    se = math.sqrt(G / (G - 1) * s) / n
    return mu, se, n, G


def summarise(rows):
    hit, _, n, G = clustered(rows, lambda r: r["y"])
    if n == 0:
        return None
    dm, sem, _, _ = clustered(rows, lambda r: r["y"] - r["mid"])
    da, sea, _, _ = clustered(rows, lambda r: r["y"] - r["a"])
    return {
        "n": n, "dates": G, "games": len({r["g"] for r in rows}),
        "hit": round(hit, 4),
        "mid": round(sum(r["mid"] for r in rows) / n, 4),
        "ask": round(sum(r["a"] for r in rows) / n, 4),
        "hit_minus_mid_pp": round(100 * dm, 2), "se_mid_pp": None if sem is None else round(100 * sem, 2),
        "hit_minus_ask_pp": round(100 * da, 2), "se_ask_pp": None if sea is None else round(100 * sea, 2),
    }


def main():
    res = {}
    panel = []
    for r in load(os.path.join(R, "CLA-182_scripts/panel.jsonl")):
        if r.get("a") is None or r.get("b") is None or r.get("y") is None:
            continue
        if r["b"] <= 0 or r["a"] - r["b"] > 0.05:
            continue
        panel.append({"s": r["s"], "sd": r["sd"], "d": r["d"], "g": r["g"], "y": r["y"], "a": r["a"],
                      "b": r["b"], "mid": (r["a"] + r["b"]) / 2, "cls": r.get("cls")})
    dec26 = []
    for r in load(os.path.join(R, "CLA-174_scripts/panel_dec26.jsonl")):
        if r.get("a") is None or r.get("b") is None or r.get("y") is None:
            continue
        if r["b"] <= 0 or r["a"] - r["b"] > 0.05:
            continue
        dec26.append({"s": r["sp"], "sd": r["sd"], "d": r["d"], "g": r["g"], "y": r["y"], "a": r["a"],
                      "b": r["b"], "mid": (r["a"] + r["b"]) / 2})
    res["n_panel_tight"] = len(panel)
    res["n_dec26_tight"] = len(dec26)

    # 1. sport x band
    t = {}
    for s in sorted({r["s"] for r in panel}):
        t[s] = {}
        for lo, hi in BANDS:
            b = band(lo)
            rows = [r for r in panel if r["s"] == s and band(r["mid"]) == b]
            sm = summarise(rows)
            if sm:
                t[s][b] = sm
    res["band_by_sport"] = t

    # 2. side split at 80c+ (maker-NO tail claim: NO side underpriced vs YES-biased flow)
    side = {}
    for s in sorted({r["s"] for r in panel}):
        for sd in ("yes", "no"):
            rows = [r for r in panel if r["s"] == s and r["sd"] == sd and r["mid"] >= 0.80]
            sm = summarise(rows)
            if sm:
                side[f"{s}:{sd}"] = sm
    res["side_80plus"] = side

    # 3. class (floor YES / ceiling NO / other) at 85c+ : EXT-001 market check
    cl = {}
    for s in sorted({r["s"] for r in panel}):
        for c in sorted({str(r["cls"]) for r in panel if r["s"] == s}):
            rows = [r for r in panel if r["s"] == s and str(r["cls"]) == c and r["mid"] >= 0.85]
            sm = summarise(rows)
            if sm and sm["n"] >= 30:
                cl[f"{s}:{c}"] = sm
    res["class_85plus"] = cl

    # 4. walk-forward sport x band x side offset (shrunk) vs mid
    wf = {}
    K = 200.0
    for s in sorted({r["s"] for r in panel}):
        rows = sorted([r for r in panel if r["s"] == s], key=lambda r: r["d"])
        dates = sorted({r["d"] for r in rows})
        acc = collections.defaultdict(lambda: [0.0, 0])
        diffs = []
        for D in dates:
            today = [r for r in rows if r["d"] == D]
            for r in today:
                key = (band(r["mid"]), r["sd"])
                sm_, n_ = acc[key]
                off = sm_ / (n_ + K) if n_ else 0.0
                p = min(0.995, max(0.005, r["mid"] + off))
                diffs.append({"d": D, "all": (p - r["y"]) ** 2 - (r["mid"] - r["y"]) ** 2, "hi": r["mid"] >= 0.85})
            for r in today:
                key = (band(r["mid"]), r["sd"])
                acc[key][0] += r["y"] - r["mid"]
                acc[key][1] += 1
        scored = [x for x in diffs if x["d"] != dates[0]]
        mu, se, n, G = clustered(scored, lambda x: x["all"])
        hi = [x for x in scored if x["hi"]]
        mu2, se2, n2, G2 = clustered(hi, lambda x: x["all"])
        wf[s] = {"brier_diff_all": mu, "se_all": se, "n_all": n, "dates": G,
                 "brier_diff_85plus": mu2, "se_85plus": se2, "n_85plus": n2}
    res["wf_band_side_offset_vs_mid"] = wf

    # 5. Dec 26 holdout, sport x coarse band
    h = {}
    for s in sorted({r["s"] for r in dec26}):
        for lo, hi in [(0.5, 0.7), (0.7, 0.85), (0.85, 0.95), (0.95, 1.01)]:
            rows = [r for r in dec26 if r["s"] == s and lo <= r["mid"] < hi]
            if not rows:
                continue
            n = len(rows)
            hit = sum(r["y"] for r in rows) / n
            mid = sum(r["mid"] for r in rows) / n
            ask = sum(r["a"] for r in rows) / n
            h[f"{s}:{int(lo*100)}-{int(min(hi,1)*100)}"] = {
                "n": n, "games": len({r["g"] for r in rows}), "hit": round(hit, 4), "mid": round(mid, 4),
                "ask": round(ask, 4), "binom_se_pp": round(100 * math.sqrt(max(mid * (1 - mid), 1e-9) / n), 2)}
    res["dec26_holdout"] = h

    # 6. placed contracts by sport x ask band (Dataset A)
    pl = collections.defaultdict(lambda: [0, 0, 0.0])
    nulls = collections.Counter()
    for r in load(os.path.join(R, "CLA-057_scripts/dataset_a_dedup.jsonl")):
        if r.get("y") is None:
            continue
        if r.get("ask") is None:
            nulls[r["sport"]] += 1
            continue
        b = band(r["ask"])
        k = f"{r['sport']}:{r['side']}:{b}"
        pl[k][0] += 1
        pl[k][1] += r["y"]
        pl[k][2] += r["ask"]
    res["placed_by_sport_side_band"] = {k: {"n": v[0], "hit": round(v[1] / v[0], 4), "ask": round(v[2] / v[0], 4)}
                                        for k, v in sorted(pl.items()) if v[0] >= 5}
    res["placed_null_ask_by_sport"] = dict(nulls)

    with open(os.path.join(HERE, "bands_xsport.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1)[:200])


if __name__ == "__main__":
    main()
