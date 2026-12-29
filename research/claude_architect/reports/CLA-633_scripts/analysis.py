#!/usr/bin/env python3
"""CLA-633: MLB-05 velocity/spin decline x sharp-market path x staleness.

Research only. Reads jq-derived JSONL extracts under research/claude_architect/reports/
(no database, no API, no production code). Writes results JSON beside this script.

Inputs
  CLA-259_scripts/legs259.jsonl   28,034 real 2026 Kalshi strikeout YES-over quotes with
                                  as-of velocity change d3 (mph, 3 starts vs 8-start base,
                                  league-drift adjusted), flags, final pre-game bid/ask, outcome y.
  CLA-629_scripts/k_path_2026.jsonl  same rows decoded from CLA-166 parquet: yes_ask_6h,
                                  yes_bid_6h, yes_ask_60m, tip_ts, quote_ts, n_pre_candles.
  CLA-259_scripts/ev.jsonl        19,174 starts 2023-2026 with d3 and outcomes.
  CLA-121_scripts/feat.jsonl      MLB game table 2023-2026 (pk, d, home, hp, ap, tl, tol, mlc).
  CLA-046_scripts/sbr_clean.jsonl retail open/close moneyline 2021-Aug 2025 (d, h, mlo, mlc).
"""
import json, math, os, sys
from collections import defaultdict

R = "/workspace/master-betting/research/claude_architect/reports"
OUT = os.path.join(R, "CLA-633_scripts")
B_FROZEN = 0.16   # CLA-307: fitted on 2023-2025 outcomes only (forward-honest)
B_P1 = 0.25       # CLA-259 P1 ladder tilt
D_CAP = 2.0


def rj(p):
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def lo(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def sig(x):
    return 1 / (1 + math.exp(-x))


def clip(x, c=D_CAP):
    return max(-c, min(c, x))


# ---------------------------------------------------------------- offset logit
def offset_logit(rows, xkeys, cl_key, iters=30):
    """y ~ Bernoulli(sig(off + sum b_k x_k)); Newton; cluster-robust sandwich SE."""
    k = len(xkeys)
    b = [0.0] * k
    for _ in range(iters):
        g = [0.0] * k
        H = [[0.0] * k for _ in range(k)]
        for r in rows:
            x = [r[c] for c in xkeys]
            eta = r["off"] + sum(bi * xi for bi, xi in zip(b, x))
            p = sig(eta)
            w = p * (1 - p)
            for i in range(k):
                g[i] += (r["y"] - p) * x[i]
                for j in range(k):
                    H[i][j] += w * x[i] * x[j]
        step = solve(H, g)
        b = [bi + si for bi, si in zip(b, step)]
        if max(abs(s) for s in step) < 1e-9:
            break
    # sandwich
    Hinv = inv(H)
    S = defaultdict(lambda: [0.0] * k)
    for r in rows:
        x = [r[c] for c in xkeys]
        p = sig(r["off"] + sum(bi * xi for bi, xi in zip(b, x)))
        s = S[r[cl_key]]
        for i in range(k):
            s[i] += (r["y"] - p) * x[i]
    M = [[0.0] * k for _ in range(k)]
    for s in S.values():
        for i in range(k):
            for j in range(k):
                M[i][j] += s[i] * s[j]
    V = mm(mm(Hinv, M), Hinv)
    se = [math.sqrt(max(V[i][i], 0)) for i in range(k)]
    return {"n": len(rows), "clusters": len(S),
            "coef": {c: round(b[i], 4) for i, c in enumerate(xkeys)},
            "se": {c: round(se[i], 4) for i, c in enumerate(xkeys)},
            "z": {c: round(b[i] / se[i], 2) if se[i] > 1e-9 else None for i, c in enumerate(xkeys)}}


def solve(A, y):
    Ai = inv(A)
    return [sum(Ai[i][j] * y[j] for j in range(len(y))) for i in range(len(y))]


def inv(A):
    n = len(A)
    M = [list(map(float, A[i])) + [1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        d = M[c][c]
        if abs(d) < 1e-15:
            raise ValueError("singular")
        M[c] = [v / d for v in M[c]]
        for r in range(n):
            if r != c:
                f = M[r][c]
                M[r] = [a - f * bb for a, bb in zip(M[r], M[c])]
    return [row[n:] for row in M]


def mm(A, B):
    return [[sum(A[i][t] * B[t][j] for t in range(len(B))) for j in range(len(B[0]))] for i in range(len(A))]


def ols(rows, ykey, xkeys, cl_key):
    """OLS with intercept, cluster-robust SE."""
    keys = ["_c"] + xkeys
    k = len(keys)
    XtX = [[0.0] * k for _ in range(k)]
    Xty = [0.0] * k
    for r in rows:
        x = [1.0] + [r[c] for c in xkeys]
        for i in range(k):
            Xty[i] += x[i] * r[ykey]
            for j in range(k):
                XtX[i][j] += x[i] * x[j]
    Ai = inv(XtX)
    b = [sum(Ai[i][j] * Xty[j] for j in range(k)) for i in range(k)]
    S = defaultdict(lambda: [0.0] * k)
    for r in rows:
        x = [1.0] + [r[c] for c in xkeys]
        e = r[ykey] - sum(bi * xi for bi, xi in zip(b, x))
        s = S[r[cl_key]]
        for i in range(k):
            s[i] += x[i] * e
    M = [[0.0] * k for _ in range(k)]
    for s in S.values():
        for i in range(k):
            for j in range(k):
                M[i][j] += s[i] * s[j]
    V = mm(mm(Ai, M), Ai)
    se = [math.sqrt(max(V[i][i], 0)) for i in range(k)]
    return {"n": len(rows), "clusters": len(S),
            "coef": {c: round(b[i], 5) for i, c in enumerate(keys)},
            "se": {c: round(se[i], 5) for i, c in enumerate(keys)},
            "z": {c: round(b[i] / se[i], 2) if se[i] > 1e-12 else None for i, c in enumerate(keys)}}


def brier_delta(rows, pkey_new, pkey_base, cl_key):
    """Mean (Brier_new - Brier_base) with cluster SE; negative = new is better."""
    S = defaultdict(float)
    tot = 0.0
    for r in rows:
        d = (r[pkey_new] - r["y"]) ** 2 - (r[pkey_base] - r["y"]) ** 2
        S[r[cl_key]] += d
        tot += d
    n = len(rows)
    if n == 0:
        return {"n": 0}
    m = tot / n
    var = sum((s - m * cnt) ** 2 for s, cnt in zip(S.values(), cluster_counts(rows, cl_key, S))) / n ** 2
    se = math.sqrt(var)
    return {"n": n, "clusters": len(S), "d_brier": round(m, 6), "se": round(se, 6),
            "z": round(m / se, 2) if se > 1e-12 else None}


def cluster_counts(rows, cl_key, S):
    c = defaultdict(int)
    for r in rows:
        c[r[cl_key]] += 1
    return [c[k] for k in S.keys()]


def cell(rows, pkey="pa"):
    """Hit rate vs price: n, hit, mean price, gap, cluster SE of gap (pitcher-game)."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    hit = sum(r["yy"] for r in rows) / n
    pm = sum(r[pkey] for r in rows) / n
    S = defaultdict(float)
    C = defaultdict(int)
    for r in rows:
        S[r["pg"]] += r["yy"] - r[pkey]
        C[r["pg"]] += 1
    gap = hit - pm
    var = sum((S[k] - gap * C[k]) ** 2 for k in S) / n ** 2
    se = math.sqrt(var)
    br = sum((r[pkey] - r["yy"]) ** 2 for r in rows) / n
    return {"n": n, "pg": len(S), "hit": round(hit, 4), "price": round(pm, 4),
            "gap_pp": round(100 * gap, 2), "se_pp": round(100 * se, 2),
            "z": round(gap / se, 2) if se > 1e-12 else None, "brier": round(br, 5)}


# ---------------------------------------------------------------- build leg panel
def build_legs():
    path = {}
    for r in rj(os.path.join(R, "CLA-629_scripts/k_path_2026.jsonl")):
        path[(r["date"], r["game_pk"], r["pitcher"], r["rung"])] = r
    legs = []
    miss = 0
    for r in rj(os.path.join(R, "CLA-259_scripts/legs259.jsonl")):
        k = (r["d"], r["g"], r["p"], r["rung"])
        q = path.get(k)
        if q is None:
            miss += 1
            continue
        if q["y"] != r["y"] or abs(q["yes_ask_pre"] - r["ask"]) > 1e-9:
            miss += 1
            continue
        mid_f = (r["bid"] + r["ask"]) / 2
        mid6 = None
        if q.get("yes_ask_6h") is not None and q.get("yes_bid_6h") is not None:
            if q["yes_ask_6h"] - q["yes_bid_6h"] <= 0.10:
                mid6 = (q["yes_ask_6h"] + q["yes_bid_6h"]) / 2
        legs.append({
            "d": r["d"], "m": r["d"][5:7], "g": r["g"], "p": r["p"], "rung": r["rung"],
            "pg": f'{r["g"]}_{r["p"]}', "y": r["y"], "bid": r["bid"], "ask": r["ask"],
            "mid": mid_f, "mid6": mid6, "ask60": q.get("yes_ask_60m"),
            "age_min": (q["tip_ts"] - q["quote_ts"]) / 60.0, "ncand": q["n_pre_candles"],
            "flag": r["flag"], "d3": r["d3"], "z3": r["z3"], "d1": r["d1"],
        })
    return legs, miss


def main():
    res = {}
    legs, miss = build_legs()
    res["join"] = {"legs": len(legs), "unmatched_or_mismatch": miss,
                   "with_mid6": sum(1 for l in legs if l["mid6"] is not None),
                   "with_d3": sum(1 for l in legs if l["d3"] is not None)}

    # ---------- A. absorption: does Kalshi move 6h -> final follow velocity?
    pgm = defaultdict(list)
    for l in legs:
        if l["mid6"] is None or l["d3"] is None:
            continue
        if not (0.08 <= l["mid"] <= 0.92 and 0.08 <= l["mid6"] <= 0.92):
            continue
        pgm[l["pg"]].append(l)
    rowsA = []
    for pg, ls in pgm.items():
        mv = sum(lo(x["mid"]) - lo(x["mid6"]) for x in ls) / len(ls)
        rowsA.append({"mv": mv, "dv": clip(ls[0]["d3"]), "pit": ls[0]["p"], "d": ls[0]["d"]})
    res["A_absorption_pitchergame"] = {
        "by_pitcher": ols(rowsA, "mv", ["dv"], "pit"),
        "by_date": ols(rowsA, "mv", ["dv"], "d"),
        "note": "mv = mean over rungs (mid 8-92c at both times) of logit(final mid) - logit(6h mid); dv = clip(d3, +-2) mph"}
    # share of pitcher-games whose ladder moved >= 0.10 log-odds
    big = [r for r in rowsA if abs(r["mv"]) >= 0.10]
    res["A_absorption_pitchergame"]["share_moved_ge_0p10"] = round(len(big) / max(1, len(rowsA)), 3)
    res["A_absorption_pitchergame"]["mean_abs_move"] = round(sum(abs(r["mv"]) for r in rowsA) / max(1, len(rowsA)), 4)

    # ---------- B. tilt vs 6h mid and vs final mid on the same legs
    rowsB = []
    for l in legs:
        if l["mid6"] is None or l["d3"] is None:
            continue
        if not (0.03 <= l["mid"] <= 0.97 and 0.03 <= l["mid6"] <= 0.97):
            continue
        rowsB.append({**l, "dv": clip(l["d3"]), "mvl": lo(l["mid"]) - lo(l["mid6"])})
    out = {}
    for name, offk in (("vs_6h_mid", "mid6"), ("vs_final_mid", "mid")):
        rr = [{**r, "off": lo(r[offk])} for r in rowsB]
        out[name] = {"by_pitcher": offset_logit(rr, ["dv"], "p"), "by_date": offset_logit(rr, ["dv"], "d")}
    rr = [{**r, "off": lo(r["mid6"])} for r in rowsB]
    out["vs_6h_mid_plus_move"] = offset_logit(rr, ["dv", "mvl"], "p")
    rr = [{**r, "off": lo(r["mid"])} for r in rowsB]
    out["vs_final_mid_plus_move"] = offset_logit(rr, ["dv", "mvl"], "p")
    res["B_tilt_6h_vs_final"] = out

    # ---------- C. frozen 0.16 forward score vs final mid, by steam bucket, month, age
    def adj(r, b):
        return sig(lo(r["mid"]) + b * clip(r["d3"]))
    rowsC = []
    for l in legs:
        if l["d3"] is None or not (0.03 <= l["mid"] <= 0.97):
            continue
        r = {**l, "dv": clip(l["d3"])}
        r["p16"] = adj(r, B_FROZEN)
        r["p25"] = adj(r, B_P1)
        if l["mid6"] is not None:
            dm = l["mid"] - l["mid6"]
            if abs(dm) < 0.02 or abs(r["dv"]) < 0.25:
                r["steam"] = "flat_or_no_signal"
            elif (dm > 0) == (r["dv"] > 0):
                r["steam"] = "aligned"
            else:
                r["steam"] = "against"
        else:
            r["steam"] = "no_6h_quote"
        a = l["age_min"]
        r["age"] = "le10" if a <= 10 else ("10to30" if a <= 30 else "gt30")
        rowsC.append(r)
    C = {"all_p16": brier_delta(rowsC, "p16", "mid", "p"), "all_p25": brier_delta(rowsC, "p25", "mid", "p")}
    for key in ("steam", "age", "m"):
        grp = defaultdict(list)
        for r in rowsC:
            grp[r[key]].append(r)
        C["by_" + key] = {g: {"p16": brier_delta(v, "p16", "mid", "p"),
                              "slope": offset_logit([{**x, "off": lo(x["mid"])} for x in v], ["dv"], "p")
                              if len(v) > 300 else None}
                          for g, v in sorted(grp.items())}
    # zone split for the frozen tilt
    for zname, f in (("yes_ask_85plus", lambda r: r["ask"] >= 0.85),
                     ("no_ask_85plus", lambda r: (1 - r["bid"]) >= 0.85),
                     ("mid_ladder_10_90", lambda r: 0.10 <= r["mid"] <= 0.90)):
        v = [r for r in rowsC if f(r)]
        C["zone_" + zname] = {"p16": brier_delta(v, "p16", "mid", "p"),
                              "slope": offset_logit([{**x, "off": lo(x["mid"])} for x in v], ["dv"], "p")}
    # steam-conditioned slope, chronological: fit Apr-Jun, test Jul-Sep
    res["C_frozen_forward"] = C

    # interaction model in-sample on first half, scored on second half
    first = [r for r in rowsB if r["d"] < "2026-07-01"]
    second = [r for r in rowsB if r["d"] >= "2026-07-01"]
    for r in rowsB:
        r["dv_x_mv"] = r["dv"] * r["mvl"]
    fit1 = offset_logit([{**r, "off": lo(r["mid"])} for r in first], ["dv", "mvl", "dv_x_mv"], "p")
    b = fit1["coef"]
    for r in second:
        r["p_int"] = sig(lo(r["mid"]) + b["dv"] * r["dv"] + b["mvl"] * r["mvl"] + b["dv_x_mv"] * r["dv_x_mv"])
        r["p_dv_only"] = sig(lo(r["mid"]) + B_FROZEN * r["dv"])
    res["C2_walkforward_interaction"] = {
        "fit_first_half": fit1,
        "test_second_half_interaction_vs_mid": brier_delta(second, "p_int", "mid", "p"),
        "test_second_half_frozen016_vs_mid": brier_delta(second, "p_dv_only", "mid", "p"),
        "test_second_half_interaction_vs_frozen016": brier_delta(second, "p_int", "p_dv_only", "p"),
        "n_first": len(first), "n_second": len(second)}

    # ---------- D. 85c+ lock-zone cells: velocity class x path direction (toward/against leg)
    def vclass(dv):
        if dv is None:
            return "missing"
        return "down_0p5" if dv <= -0.5 else ("up_0p5" if dv >= 0.5 else "steady")
    cellsD = defaultdict(list)
    for l in legs:
        for side in ("yes", "no"):
            pa = l["ask"] if side == "yes" else 1 - l["bid"]
            if pa < 0.85 or pa > 0.99:
                continue
            yy = l["y"] if side == "yes" else 1 - l["y"]
            pmid = l["mid"] if side == "yes" else 1 - l["mid"]
            if l["mid6"] is not None:
                m6 = l["mid6"] if side == "yes" else 1 - l["mid6"]
                dm = pmid - m6
                path = "toward_leg" if dm >= 0.02 else ("against_leg" if dm <= -0.02 else "flat")
            else:
                path = "no_6h"
            vc = vclass(None if l["d3"] is None else clip(l["d3"]))
            if side == "no":   # for NO ceilings the risky class is the velocity GAINER
                vc = {"down_0p5": "down_0p5", "up_0p5": "up_0p5"}.get(vc, vc)
            row = {"yy": yy, "pa": pa, "pm": pmid, "pg": l["pg"]}
            for key in (f"{side}|{vc}|{path}", f"{side}|{vc}|ALL", f"{side}|ALL|{path}", f"{side}|ALL|ALL"):
                cellsD[key].append(row)
    res["D_lockzone_cells"] = {k: {"vs_ask": cell(v, "pa"), "vs_mid": cell(v, "pm")} for k, v in sorted(cellsD.items())}

    # ---------- E. staleness: quote age and candle count among lock-zone legs
    cellsE = defaultdict(list)
    for l in legs:
        for side in ("yes", "no"):
            pa = l["ask"] if side == "yes" else 1 - l["bid"]
            if pa < 0.85 or pa > 0.99:
                continue
            yy = l["y"] if side == "yes" else 1 - l["y"]
            a = l["age_min"]
            ab = "le10" if a <= 10 else ("10to30" if a <= 30 else "gt30")
            cb = "c1to2" if l["ncand"] <= 2 else ("c3to6" if l["ncand"] <= 6 else "c7plus")
            pmid = l["mid"] if side == "yes" else 1 - l["mid"]
            row = {"yy": yy, "pa": pa, "pm": pmid, "pg": l["pg"]}
            cellsE[f"{side}|age_{ab}"].append(row)
            cellsE[f"{side}|cand_{cb}"].append(row)
    res["E_staleness_cells"] = {k: {"vs_ask": cell(v, "pa"), "vs_mid": cell(v, "pm")} for k, v in sorted(cellsE.items())}
    ages = sorted(l["age_min"] for l in legs)
    res["E_age_quantiles_min"] = {q: round(ages[int(q * (len(ages) - 1))], 1) for q in (0.1, 0.25, 0.5, 0.75, 0.9)}
    nc = sorted(l["ncand"] for l in legs)
    res["E_candle_quantiles"] = {q: nc[int(q * (len(nc) - 1))] for q in (0.1, 0.25, 0.5, 0.75, 0.9)}

    # ---------- F. missing-velocity (return/call-up/IL proxy) legs in the lock zone by path
    cellsF = defaultdict(list)
    for l in legs:
        if l["flag"] != "MISSING":
            continue
        for side in ("yes", "no"):
            pa = l["ask"] if side == "yes" else 1 - l["bid"]
            if pa < 0.85 or pa > 0.99:
                continue
            yy = l["y"] if side == "yes" else 1 - l["y"]
            row = {"yy": yy, "pa": pa, "pm": l["mid"] if side == "yes" else 1 - l["mid"], "pg": l["pg"]}
            cellsF[side].append(row)
    res["F_missing_velocity_lockzone"] = {k: {"vs_ask": cell(v, "pa"), "vs_mid": cell(v, "pm")} for k, v in cellsF.items()}

    # ---------- G. book moneyline / total absorption (retail open->close), 2023-Aug 2025
    ev = {}
    for r in rj(os.path.join(R, "CLA-259_scripts/ev.jsonl")):
        if r.get("d3") is not None:
            ev[(r["g"], r["p"])] = clip(r["d3"])
    sbr = {}
    dup = set()
    for r in rj(os.path.join(R, "CLA-046_scripts/sbr_clean.jsonl")):
        k = (r["d"], r["h"])
        if k in sbr:
            dup.add(k)
        sbr[k] = r
    rowsG = []
    alias = {"ATH": "OAK", "AZ": "ARI", "CWS": "CHW", "KC": "KCR", "SD": "SDP", "SF": "SFG", "TB": "TBR", "WSH": "WSN"}
    hits = 0
    for f in rj(os.path.join(R, "CLA-121_scripts/feat.jsonl")):
        if f.get("dh") not in (None, "N"):
            continue
        dvh = ev.get((f["pk"], f["hp"]))
        dva = ev.get((f["pk"], f["ap"]))
        k = (f["d"], f["home"])
        s = sbr.get(k)
        if s is None:
            for a, b2 in alias.items():
                if f["home"] == a:
                    s = sbr.get((f["d"], b2))
                elif f["home"] == b2:
                    s = sbr.get((f["d"], a))
                if s:
                    break
        if s is None or k in dup:
            continue
        hits += 1
        if dvh is None or dva is None or s.get("mlo") is None or s.get("mlc") is None:
            continue
        rowsG.append({"d": f["d"], "mlmv": lo(s["mlc"]) - lo(s["mlo"]), "net": dvh - dva,
                      "tmv": (f["tl"] - f["tol"]) if f.get("tl") is not None and f.get("tol") is not None else None,
                      "sumdv": dvh + dva, "y": s["y"], "mlc": s["mlc"], "mlo": s["mlo"]})
    res["G_book_absorption"] = {
        "games_joined": hits, "with_both_velocity": len(rowsG),
        "moneyline_move_on_net_velo": ols(rowsG, "mlmv", ["net"], "d"),
        "total_move_on_sum_velo": ols([r for r in rowsG if r["tmv"] is not None], "tmv", ["sumdv"], "d"),
        "outcome_vs_open": offset_logit([{**r, "off": lo(r["mlo"])} for r in rowsG], ["net"], "d"),
        "outcome_vs_close": offset_logit([{**r, "off": lo(r["mlc"])} for r in rowsG], ["net"], "d"),
        "note": "net = home starter clip(d3) - away starter clip(d3); mlmv = logit(home close) - logit(home open)"}

    with open(os.path.join(OUT, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res["join"]))


if __name__ == "__main__":
    main()
