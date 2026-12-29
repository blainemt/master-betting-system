#!/usr/bin/env python3
"""CLA-659 E1: as-of sportsbook probability for any Kalshi NBA prop rung, from the
OPENING main line only (no look-ahead), by inverting a negative-binomial stat
distribution. Retests the CLA-285 *PROT YES "book agrees" lead without the close.

Research only. Reads JSONL extracts saved by earlier briefs; no DB, no network.
Inputs:
  CLA-285_scripts/book_rows_nba.jsonl   (open + close rows, power devig pw2)
  CLA-285_scripts/legs_book_nba.jsonl   (tracked + placed legs, results)
  CLA-285_scripts/legs_book_nba_p26.jsonl (Dec 26 placed legs, forward)
Outputs (beside this file):
  e1_legs_asof.jsonl   one row per leg with p_open_inv (our side) and flags
  e1_results.json      fit + walk-forward + split tables
"""
import json, math, os, sys, collections
from scipy.stats import nbinom

R = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(R)
BOOK = os.path.join(BASE, "CLA-285_scripts", "book_rows_nba.jsonl")
LEGS = os.path.join(BASE, "CLA-285_scripts", "legs_book_nba.jsonl")
LEGS26 = os.path.join(BASE, "CLA-285_scripts", "legs_book_nba_p26.jsonl")
SEAL = "2026-12-27"  # Dec 27+ results sealed
TRAIN_END = "2026-12-20"  # fit dates <= this; score after (matches CLA-285)
R_GRID = [2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 128, 512]


def p_ge(n, mu, r):
    """P(X >= n) for NB(mean mu, size r)."""
    if n <= 0:
        return 1.0
    p = r / (r + mu)
    return float(nbinom.sf(n - 1, r, p))


def solve_mu(n0, p0, r):
    """mean mu so that P(X >= n0) = p0 (monotone increasing in mu)."""
    lo, hi = 1e-3, 200.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if p_ge(n0, mid, r) < p0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def load_open_index():
    """(d|key|fam) -> list of open main rungs (n, p_over, snap); drop keys shared by 2+ players."""
    idx = collections.defaultdict(list)
    players = collections.defaultdict(set)
    for line in open(BOOK):
        r = json.loads(line)
        if r["kind"] != "open" or r.get("pw2") is None or (r.get("nb2") or 0) < 1:
            continue
        for k in {r["k1"], r["k2"]}:
            players[r["d"] + "|" + k].add(r["pl"])
            idx[r["d"] + "|" + k + "|" + r["fam"]].append((r["n"], r["pw2"], r["snap"], r["nb2"]))
    amb = {k for k, v in players.items() if len(v) > 1}
    return idx, amb


def leg_key_candidates(t):
    code = "".join(ch for ch in t.split("-")[2] if not ch.isdigit()).lower()
    return [code[2:], code[3:], code[4:]]


def attach(legs, idx, amb):
    out = []
    for l in legs:
        if l["d"] >= SEAL:
            continue
        cand = [k for k in leg_key_candidates(l["t"]) if (l["d"] + "|" + k + "|" + l["fam"]) in idx]
        k = cand[0] if cand else None
        row = dict(l)
        row["okey"] = k
        row["oamb"] = bool(k and (l["d"] + "|" + k) in amb)
        if k and not row["oamb"]:
            rungs = idx[l["d"] + "|" + k + "|" + l["fam"]]
            # main line = the rung whose p_over is closest to 0.5, most books
            n0, p0, snap, nb = min(rungs, key=lambda z: (abs(z[1] - 0.5), -z[3]))
            row.update(on0=n0, op0=p0, osnap=snap, onb=nb)
        out.append(row)
    return out


def our_side(p_yes, sd):
    return p_yes if sd == "yes" else 1 - p_yes


def inv_prob(row, r):
    mu = solve_mu(row["on0"], min(max(row["op0"], 0.02), 0.98), r)
    return our_side(p_ge(row["n"], mu, r), row["sd"]), mu


def brier(rows, key):
    return sum((x[key] - x["y"]) ** 2 for x in rows) / len(rows)


def clustered_diff_se(rows, ka, kb):
    """date-clustered SE of mean(Brier_a - Brier_b)."""
    by = collections.defaultdict(list)
    for x in rows:
        by[x["d"]].append((x[ka] - x["y"]) ** 2 - (x[kb] - x["y"]) ** 2)
    tot = [v for vs in by.values() for v in vs]
    m = sum(tot) / len(tot)
    G = len(by)
    s = sum((sum(v) - len(v) * m) ** 2 for v in by.values())
    se = math.sqrt(G / (G - 1) * s) / len(tot) if G > 1 else float("nan")
    return m, se, G


def logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sig(z):
    return 1 / (1 + math.exp(-z))


def fit_shift(rows, key):
    """one-parameter logit intercept shift by Newton (per side)."""
    a = 0.0
    for _ in range(30):
        g = h = 0.0
        for x in rows:
            p = sig(logit(x[key]) + a)
            g += x["y"] - p
            h += p * (1 - p)
        if h == 0:
            break
        a += g / h
    return a


def split(rows, key, label):
    agree = [x for x in rows if x[key] >= x["a"]]
    other = [x for x in rows if x[key] < x["a"]]
    under3 = [x for x in rows if x[key] <= x["a"] - 0.03]

    def s(z):
        if not z:
            return {"n": 0}
        return {"n": len(z), "hits": sum(x["y"] for x in z), "hit": round(sum(x["y"] for x in z) / len(z), 4),
                "ask": round(sum(x["a"] for x in z) / len(z), 4),
                "book": round(sum(x[key] for x in z) / len(z), 4)}
    return {"label": label, "agree": s(agree), "other": s(other), "book_3pp_under": s(under3)}


def main():
    idx, amb = load_open_index()
    legs = [json.loads(l) for l in open(LEGS)] + [json.loads(l) for l in open(LEGS26)]
    legs = [l for l in legs if l.get("y") in (0, 1) and l.get("a") is not None and l.get("n") is not None]
    rows = attach(legs, idx, amb)
    have = [x for x in rows if "on0" in x]
    res = {"legs_graded": len(rows), "legs_with_open_main": len(have),
           "ambiguous_dropped": sum(1 for x in rows if x["oamb"])}
    # as-of: open snapshot before the quote / ticket time where known
    for x in have:
        x["asof"] = (x.get("qt") is None) or (x["osnap"] <= x["qt"])
    res["asof_false"] = sum(1 for x in have if not x["asof"])
    have = [x for x in have if x["asof"]]

    # --- fit dispersion per family on TRAIN tracked tight legs (trk), by Brier
    def tight(x):
        return x["src"] in ("trk", "d26") and x.get("b") is not None and (x["a"] - x["b"]) <= 0.0501
    train = [x for x in have if tight(x) and x["d"] <= TRAIN_END and x["d"] >= "2026-12-15"]
    test = [x for x in have if tight(x) and x["d"] > TRAIN_END]
    fams = sorted({x["fam"] for x in have})
    rfit = {}
    fitlog = {}
    for f in fams:
        tr = [x for x in train if x["fam"] == f]
        best = None
        for r in R_GRID:
            b = sum((inv_prob(x, r)[0] - x["y"]) ** 2 for x in tr) / max(len(tr), 1)
            if best is None or b < best[1]:
                best = (r, b)
        rfit[f] = best[0] if tr else 16
        fitlog[f] = {"n_train": len(tr), "r": rfit[f], "brier_train": round(best[1], 5) if tr else None}
    res["dispersion_fit"] = fitlog

    for x in have:
        x["pinv_raw"], x["mu"] = inv_prob(x, rfit[x["fam"]])
    # per-side logit shift fitted on train
    shifts = {}
    for sd in ("yes", "no"):
        tr = [x for x in train if x["sd"] == sd]
        for x in tr:
            x["pinv_raw"], x["mu"] = inv_prob(x, rfit[x["fam"]])
        shifts[sd] = fit_shift(tr, "pinv_raw") if tr else 0.0
    res["logit_shift_train"] = {k: round(v, 4) for k, v in shifts.items()}
    for x in have:
        x["pinv"] = sig(logit(x["pinv_raw"]) + shifts[x["sd"]])
        x["mid"] = x["m"] if x.get("m") is not None else x["a"]

    # --- walk-forward scoring on tracked tight legs
    wf = {}
    for name, sub in [("all", test), ("ask90", [x for x in test if x["a"] >= 0.90]),
                      ("std_yes", [x for x in test if x["cls"] == "std_yes"]),
                      ("no_ceiling", [x for x in test if x["cls"] == "no_ceiling"])]:
        if len(sub) < 10:
            wf[name] = {"n": len(sub)}
            continue
        m, se, G = clustered_diff_se(sub, "pinv", "mid")
        m2, se2, _ = clustered_diff_se(sub, "pinv_raw", "mid")
        wf[name] = {"n": len(sub), "dates": G, "hit": round(sum(x["y"] for x in sub) / len(sub), 4),
                    "mid": round(sum(x["mid"] for x in sub) / len(sub), 4),
                    "pinv": round(sum(x["pinv"] for x in sub) / len(sub), 4),
                    "brier_mid": round(brier(sub, "mid"), 5), "brier_pinv": round(brier(sub, "pinv"), 5),
                    "dBrier_pinv_minus_mid": round(m, 5), "se": round(se, 5),
                    "dBrier_raw_minus_mid": round(m2, 5), "se_raw": round(se2, 5)}
    res["walk_forward_tracked"] = wf

    # 50/50 blend check (pre-declared single blend weight 0.5; not tuned)
    for x in test:
        x["blend"] = sig(0.5 * logit(x["pinv"]) + 0.5 * logit(x["mid"]))
    if test:
        m, se, G = clustered_diff_se(test, "blend", "mid")
        res["blend50_vs_mid"] = {"n": len(test), "dBrier": round(m, 5), "se": round(se, 5)}

    # --- placed protected YES split (the CLA-285 lead) with the AS-OF open inversion
    def uniq(z):
        seen = {}
        for x in z:
            seen.setdefault((x["t"], x["sd"]), x)
        return list(seen.values())
    prot_in = uniq([x for x in have if x["cls"] == "prot_yes" and x["src"] == "plc"
                    and "2026-12-21" <= x["d"] <= "2026-12-25" and 0.90 <= x["a"]])
    prot_fw = uniq([x for x in have if x["cls"] == "prot_yes" and x["src"] == "p26" and 0.90 <= x["a"]])
    prot_all_dates = uniq([x for x in have if x["cls"] == "prot_yes" and x["src"] in ("plc",) and 0.90 <= x["a"]])
    res["prot_split"] = [split(prot_in, "pinv", "in-sample Dec 21-25 (as-of open inversion)"),
                         split(prot_fw, "pinv", "forward Dec 26 (as-of open inversion)"),
                         split(prot_all_dates, "pinv", "all placed prot_yes dates with an open line")]
    res["prot_split_band_90_96"] = [
        split([x for x in prot_in if x["a"] < 0.96], "pinv", "Dec 21-25, ask 90-96c"),
        split([x for x in prot_fw if x["a"] < 0.96], "pinv", "Dec 26, ask 90-96c")]
    # coverage: how many CLA-285 placed prot legs (with any book) have an open main line
    allprot = uniq([x for x in rows if x["cls"] == "prot_yes" and x["src"] in ("plc", "p26") and x["a"] >= 0.90
                    and "2026-12-21" <= x["d"] <= "2026-12-26"])
    res["prot_coverage_dec21_26"] = {"placed_prot_90plus": len(allprot),
                                     "with_open_main": sum(1 for x in allprot if "on0" in x and not x["oamb"])}

    # --- book-move ("steam") upper bound: open-inverted vs close-implied our-side p for placed prot
    mv = [x for x in prot_in + prot_fw if x.get("pwc") is not None]
    for x in mv:
        x["move"] = x["pwc"] - x["pinv"]
    res["prot_move_upper_bound"] = {
        "n": len(mv),
        "toward_us_ge2pp": split([x for x in mv if x["move"] >= 0.02], "pinv", "book drifted toward us after open"),
        "away_le_m2pp": split([x for x in mv if x["move"] <= -0.02], "pinv", "book drifted away after open"),
        "note": "close is ~3 h after placement: look-ahead, upper bound only"}

    with open(os.path.join(R, "e1_legs_asof.jsonl"), "w") as fo:
        for x in have:
            fo.write(json.dumps({k: x.get(k) for k in ("src", "t", "sd", "d", "fam", "n", "cls", "a", "b", "mid", "y",
                                                         "on0", "op0", "onb", "osnap", "qt", "mu", "pinv_raw", "pinv",
                                                         "pwc")}) + "\n")
    with open(os.path.join(R, "e1_results.json"), "w") as fo:
        json.dump(res, fo, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
