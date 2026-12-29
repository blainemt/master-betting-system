#!/usr/bin/env python3
"""CLA-625 P8-P12 follow-ups. Research only; reads j625.jsonl, p5_rows.jsonl and CLA-161 / CLA-113 NCAAB extracts."""
import json, math, collections, sys
sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-625_scripts")
from p1_analysis import jl, cse, cell, phi, LOOKS  # noqa: E402

R = "/workspace/master-betting/research/claude_architect/reports"
D = R + "/CLA-625_scripts"


def ols(X, y):
    k = len(X[0])
    A = [[sum(x[i] * x[j] for x in X) for j in range(k)] for i in range(k)]
    b = [sum(x[i] * yy for x, yy in zip(X, y)) for i in range(k)]
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(k):
        p = max(range(c, k), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        for r in range(k):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [a - f * bb for a, bb in zip(M[r], M[c])]
    return [M[i][k] / M[i][i] for i in range(k)]


def main():
    J = jl(D + "/j625.jsonl")
    for r in J:
        r["y"] = r["hit"] if r["src"] == "panel" else (1 if r.get("res") == "hit" else (0 if r.get("res") in ("miss", "lose", "loss") else None))
    P = [r for r in J if r["src"] == "panel" and r.get("b") and (r.get("pn") or 0) >= 5 and r.get("bid") is not None
         and (r["ask"] - r["bid"]) < 0.05 and r.get("y") is not None and r.get("tip") is not None]
    for r in P:
        r["VS"] = (r.get("psr") or 0) >= 0.5 and r.get("pmsd") is not None and r["pmsd"] >= 6.0
        r["ST"] = (r.get("psr") or 0) >= 0.5
        r["mv"] = (r["ml"] - r["me"]) if r.get("me") is not None else None
    out = {}

    # P8 second-half minutes mechanism
    pg = {}
    for r in P:
        if r.get("h1min") is not None and r.get("rmin") and r.get("pmm") and r.get("h1mar") is not None:
            pg[(r["g"], r["id"])] = r
    rows = list(pg.values())
    tr = [r for r in rows if r["sd"] <= "2026-12-14"]
    te = [r for r in rows if r["sd"] > "2026-12-14"]
    def xv(r):
        return [1.0, r["h1min"], r["pmm"], 1.0 if abs(r["h1mar"]) >= 15 else 0.0, (1.0 if abs(r["h1mar"]) >= 15 else 0.0) * (1.0 if r["ST"] else 0.0)]
    beta = ols([xv(r) for r in tr], [r["rmin"] - r["h1min"] for r in tr])
    pred = lambda r: sum(a * b for a, b in zip(beta, xv(r)))
    mae_fit = sum(abs(r["rmin"] - r["h1min"] - pred(r)) for r in te) / len(te)
    mae_half = sum(abs(r["rmin"] - r["h1min"] - r["pmm"] / 2) for r in te) / len(te)
    mae_budget = sum(abs(r["rmin"] - r["h1min"] - max(0, r["pmm"] - r["h1min"])) for r in te) / len(te)
    mae_mirror = sum(abs(r["rmin"] - r["h1min"] - r["h1min"]) for r in te) / len(te)
    out["P8_h2min"] = {"n_train": len(tr), "n_test": len(te), "beta[const,h1min,pmm,blowout15,blowout15xstarter]": [round(b, 3) for b in beta],
                       "test_mae_fit": round(mae_fit, 2), "test_mae_half_of_mean": round(mae_half, 2),
                       "test_mae_budget(pmm-h1)": round(mae_budget, 2), "test_mae_mirror(h1)": round(mae_mirror, 2)}
    LOOKS["P8"] += 4

    # P8b halftime re-price walk-forward: simple vs fitted-minutes (H2 points = ppm x fitted H2 minutes)
    H = {(h["g"], round(h["ps"], 6)): h for h in jl(D + "/p5_rows.jsonl")}
    # rebuild from P to have the fields: reuse the p1 logic for mu/sd via p5 rows is not possible; recompute here
    import datetime as dt
    pqs = jl(R + "/CLA-033_scripts/pq_2026_27.jsonl")
    PH = collections.defaultdict(list)
    for p in pqs:
        PH[p["id"]].append((p["d"], sum(p["pts"])))
    for v in PH.values():
        v.sort()
    def ptd(s):
        return (dt.datetime.strptime(s[:16], "%Y-%m-%dT%H:%M") - dt.timedelta(hours=8)).strftime("%Y-%m-%d")
    hr = []
    for r in P:
        if r["mk"] != "player_points" or r.get("h1pts") is None or r.get("h1min") is None or r.get("h1mar") is None:
            continue
        hist = [x[1] for x in PH.get(r["id"], []) if ptd(x[0]) < r["sd"]][-10:]
        if len(hist) < 5:
            continue
        mu = sum(hist) / len(hist)
        sd = math.sqrt(sum((x - mu) ** 2 for x in hist) / (len(hist) - 1))
        need = r["thr"] - r["h1pts"]
        if need <= 0:
            continue
        s = max(sd, 0.3 * mu, 2) / math.sqrt(2)
        ps = phi((0.5 * mu - need + 0.5) / s)
        m2 = max(0.0, pred(r))
        ppm = mu / max(1.0, r["pmm"])
        s2 = max(sd, 0.3 * mu, 2) * math.sqrt(max(m2, 1.0) / max(r["pmm"], 1.0))
        pf = phi((ppm * m2 - need + 0.5) / s2)
        yes = r["side"] == "yes"
        hr.append({"g": r["g"], "sd": r["sd"], "y": r["y"], "side": r["side"], "VS": r["VS"], "ps": ps if yes else 1 - ps, "pf": pf if yes else 1 - pf})
    res = {}
    for side in ("yes", "no"):
        t = [h for h in hr if h["side"] == side and h["sd"] > "2026-12-14"]
        g = collections.defaultdict(float)
        for h in t:
            g[h["g"]] += (h["y"] - h["ps"]) ** 2 - (h["y"] - h["pf"]) ** 2
        v = list(g.values())
        mg = sum(v) / len(v)
        sdg = math.sqrt(sum((x - mg) ** 2 for x in v) / (len(v) - 1))
        res[side] = {"n_test": len(t), "brier_simple": round(sum((h["y"] - h["ps"]) ** 2 for h in t) / len(t), 5),
                     "brier_fitted": round(sum((h["y"] - h["pf"]) ** 2 for h in t) / len(t), 5), "t_fitted_over_simple": round(mg / (sdg / math.sqrt(len(v))), 2),
                     "simple_90p": cell([h for h in t if h["ps"] >= 0.9], "ps"), "fitted_90p": cell([h for h in t if h["pf"] >= 0.9], "pf"),
                     "VS_simple_80p": cell([h for h in hr if h["side"] == side and h["VS"] and h["ps"] >= 0.8], "ps")}
        LOOKS["P8b"] += 3
    out["P8b_halftime_wf"] = res

    # P9 bench next-man-up YES floors after a teammate Out (pooled, post hoc)
    bn = [r for r in P if not r["ST"] and r["side"] == "yes" and r["ml"] >= 0.80]
    c = {}
    for nm, fn in (("vm0", lambda r: (r.get("vm") or 0) == 0), ("vm20p", lambda r: (r.get("vm") or 0) >= 20),
                   ("vm20p_first_half", lambda r: (r.get("vm") or 0) >= 20 and r["sd"] <= "2026-12-14"),
                   ("vm20p_second_half", lambda r: (r.get("vm") or 0) >= 20 and r["sd"] > "2026-12-14"),
                   ("vm20p_out_known_6h", lambda r: (r.get("vm") or 0) >= 20 and (r.get("out_lag_min") or 0) >= 360),
                   ("vm20p_mid_moved_up2", lambda r: (r.get("vm") or 0) >= 20 and r["mv"] is not None and r["mv"] >= 0.02),
                   ("vm20p_mid_flat", lambda r: (r.get("vm") or 0) >= 20 and r["mv"] is not None and abs(r["mv"]) < 0.02)):
        rows = [r for r in bn if fn(r)]
        c[nm] = cell(rows, "ml", 1, "P9")
        if rows:
            c[nm]["dmin_real_vs_window"] = round(sum((r.get("rmin") or 0) - r["pmm"] for r in rows) / len(rows), 2)
            c[nm]["mid_move_c"] = round(100 * sum(r["mv"] for r in rows if r["mv"] is not None) / max(1, sum(1 for r in rows if r["mv"] is not None)), 1)
    st = [r for r in P if r["ST"] and r["side"] == "yes" and r["ml"] >= 0.80]
    c["starter_vm20p_control"] = cell([r for r in st if (r.get("vm") or 0) >= 20], "ml", 1, "P9")
    c["bench_NO_vm20p_mirror"] = cell([r for r in P if not r["ST"] and r["side"] == "no" and r["ml"] >= 0.80 and (r.get("vm") or 0) >= 20], "ml", 1, "P9")
    by_mk = {}
    for mk in sorted({r["mk"] for r in bn}):
        by_mk[mk] = cell([r for r in bn if r["mk"] == mk and (r.get("vm") or 0) >= 20], "ml")
    c["by_market_vm20p"] = by_mk
    # walk-forward
    tr = [r for r in bn if r["sd"] <= "2026-12-14" and (r.get("vm") or 0) >= 20]
    raw = sum(r["y"] - r["ml"] for r in tr) / len(tr)
    sh = raw * len(tr) / (len(tr) + 100)
    g = collections.defaultdict(float)
    for r in [x for x in bn if x["sd"] > "2026-12-14"]:
        p2 = min(0.995, max(0.005, r["ml"] + sh)) if (r.get("vm") or 0) >= 20 else r["ml"]
        g[r["g"]] += (r["y"] - r["ml"]) ** 2 - (r["y"] - p2) ** 2
    v = list(g.values())
    mg = sum(v) / len(v)
    sdg = math.sqrt(sum((x - mg) ** 2 for x in v) / (len(v) - 1))
    c["wf"] = {"ntr": len(tr), "raw_pp": round(100 * raw, 1), "shift_pp": round(100 * sh, 1), "t": round(mg / (sdg / math.sqrt(len(v))), 2)}
    LOOKS["P9"] += 1
    out["P9_bench_next_man"] = c

    # P10 VS NO forward split and per-date signs
    no80 = [r for r in P if r["side"] == "no" and r["ask"] >= 0.80]
    vs = [r for r in no80 if r["VS"]]
    dates = sorted({r["sd"] for r in vs})
    neg = 0
    for d in dates:
        a = [r for r in vs if r["sd"] == d]
        b = [r for r in no80 if not r["VS"] and r["sd"] == d]
        if a and b and (sum(r["y"] - r["ml"] for r in a) / len(a)) < (sum(r["y"] - r["ml"] for r in b) / len(b)):
            neg += 1
    out["P10_vs_split"] = {"train_Dec3_14": cell([r for r in vs if r["sd"] <= "2026-12-14"], "ml", 1, "P10"),
                           "test_Dec15_25": cell([r for r in vs if r["sd"] > "2026-12-14"], "ml", 1, "P10"),
                           "test_flat_mid_no_out": cell([r for r in vs if r["sd"] > "2026-12-14" and r["mv"] is not None and abs(r["mv"]) < 0.02 and r["nout"] == 0], "ml", 1, "P10"),
                           "dates_flag_worse_than_unflagged": f"{neg} of {len(dates)}"}

    # P11 *PROT legs, clustered by slate+team (no game id on these rows)
    PR = [r for r in J if r["src"] == "prot" and r.get("y") is not None and r.get("b")]
    for r in PR:
        r["g"] = r["sd"] + "|" + (r.get("tm") or "")
        r["ml"] = r["ask"]
        r["VS"] = (r.get("psr") or 0) >= 0.5 and r.get("pmsd") is not None and r["pmsd"] >= 6.0
        r["DR"] = r["b"].get("n10m") is not None and r["b"]["n10m"] >= 9.6
        r["ST"] = (r.get("psr") or 0) >= 0.5
    out["P11_prot"] = {"all": cell(PR, "ml"), "VS": cell([r for r in PR if r["VS"]], "ml", 1, "P11"),
                       "DR": cell([r for r in PR if r["DR"]], "ml", 1, "P11"), "bench": cell([r for r in PR if not r["ST"]], "ml", 1, "P11"),
                       "sides": collections.Counter(r["side"] for r in PR)}

    # P12 NCAAB game lines: DraftKings total/spread move x team bench volatility (research only, no live NCAAB)
    NL = jl(R + "/CLA-161_scripts/ncaab_legs161.jsonl")
    G = {g["g"]: g for g in jl(R + "/CLA-113_scripts/games_ncaab.jsonl")}
    rows = []
    for r in NL:
        g = G.get(r.get("gid"))
        if not g or r.get("hit") is None or r.get("lm") is None or r.get("bsdnb") is None or r["c"] >= "2026-12-27":
            continue
        if g.get("to") is None or g.get("tc") is None:
            continue
        rows.append(dict(r, g=r["gid"], y=r["hit"], tmv=g["tc"] - g["to"]))
    bs = sorted(r["bsdnb"] for r in rows)
    hi = bs[2 * len(bs) // 3]
    p12 = {"n": len(rows), "bsdnb_top_tercile_cut": round(hi, 2)}
    for m in ("total", "spread"):
        for nm, fn in (("move_ge3", lambda r: abs(r["tmv"]) >= 3), ("move_lt3", lambda r: abs(r["tmv"]) < 3)):
            for vol in (True, False):
                sel = [r for r in rows if r["m"] == m and fn(r) and (r["bsdnb"] >= hi) == vol and r["lm"] >= 0.80]
                p12[f"{m}|{nm}|volatile_bench={vol}"] = cell(sel, "lm", 1, "P12")
    out["P12_ncaab"] = p12
    out["LOOKS"] = dict(LOOKS)
    with open(D + "/p8_p12.json", "w") as f:
        json.dump(out, f, indent=1, default=str)
    print(json.dumps(out, default=str))


if __name__ == "__main__":
    main()
