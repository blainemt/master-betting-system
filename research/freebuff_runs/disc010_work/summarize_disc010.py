#!/usr/bin/env python3
"""DISC-010 summary (local, lightweight). Reads Agent37 outputs, writes summary.json.

Walk-forward: stake cap selected on season 2023-24 (argmax P5 terminal ratio),
evaluated out-of-sample on 2024-25 and 2025-26. Baseline = production-style
0.25x fractional-Kelly singles with the loosest cap (0.25), and the same
architecture with no halt.
Inference: season-clustered bootstrap (3 seasons) for OOS effects; path-level
normal p-values for halt damage tests, BH and Holm across the full halt-damage
family.
"""
import json
import math
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "agent37_out"
SEASONS = ["2023-24", "2024-25", "2025-26"]
OOS = ["2024-25", "2025-26"]
EDGES = ["E0", "E1", "E2", "REAL"]
SUPP_EDGES = ["E4_stress"]
HAIRCUTS = [0.0, 0.01]
HALTS = ["cal_30d", "cal_perm", "sev5_30d", "sev5_perm", "sev25_30d", "sev25_perm"]
ARCHS = ["S025", "S050", "P8", "P10"]
CAPS = [0.005, 0.01, 0.02, 0.05, 0.10, 0.25]
BASE_CAP = 0.25
RNG = np.random.default_rng(20261227)


def load():
    data = {}
    for i, s in enumerate(SEASONS):
        data[s] = json.loads((OUT / f"{i:03d}" / "output" / f"out_{s}.json").read_text())
    dec_path = OUT / "003" / "output" / "out_dec2026_kalshi.json"
    data["dec2026_kalshi"] = json.loads(dec_path.read_text())
    idx = {}
    for s, d in data.items():
        for c in d["configs"]:
            idx[(s, c["haircut"], c["edge"], c["arch"], c["cap"], c["halt"])] = c
    meta = {s: {"n_dates": d["n_dates"], "n_legs": d["n_legs"], "lam_cal_week": d["lam_cal_week"]}
            for s, d in data.items()}
    return idx, meta


def key(s, hc, e, a, cap, h):
    return (s, hc, e, a, cap, h)


def season_clustered_ci(vals, B=2000):
    vals = np.asarray(vals, float)
    n = len(vals)
    boots = np.array([np.mean(vals[RNG.integers(0, n, n)]) for _ in range(B)])
    return [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]


def bh(p):
    p = np.asarray(p, float)
    m = len(p)
    order = np.argsort(p)
    q = p[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(q, 1.0)
    return out


def holm(p):
    p = np.asarray(p, float)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m)
    run = 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (m - r) * p[i]))
        adj[i] = run
    return adj


def main():
    idx, meta = load()
    res = {"meta": meta, "walk_forward": [], "halt_damage_family": [], "verdict_inputs": {}}

    # 1) Halt-damage family: per (season, haircut, edge, arch, cap, halt) paired path test
    fam = []
    for s in SEASONS + ["dec2026_kalshi"]:
        for hc in HAIRCUTS:
            for e in EDGES + SUPP_EDGES:
                for a in ARCHS:
                    for cap in CAPS:
                        for h in HALTS:
                            c = idx.get(key(s, hc, e, a, cap, h))
                            if c is None:
                                continue
                            se = c["halt_damage_se"]
                            z = c["halt_damage_mean_logW"] / se if se > 0 else 0.0
                            p = math.erfc(abs(z) / math.sqrt(2))
                            fam.append({"season": s, "haircut": hc, "edge": e, "arch": a,
                                        "cap": cap, "halt": h,
                                        "damage_logW": c["halt_damage_mean_logW"],
                                        "ci95_path": c["halt_damage_ci95"], "p": p})
    # admissible = season with n_dates >= 14 (dec2026 excluded from verdict family)
    adm = [f for f in fam if f["season"] in SEASONS]
    pvals = np.array([f["p"] for f in adm])
    qb = bh(pvals)
    ph = holm(pvals)
    for f, q, h in zip(adm, qb, ph):
        f["bh_q"] = float(q)
        f["holm_p"] = float(h)
    res["halt_damage_family_summary"] = {
        "n_tests_admissible": len(adm),
        "n_bh_q_le_0.05": int(np.sum(qb <= 0.05)),
        "n_holm_le_0.05": int(np.sum(ph <= 0.05)),
    }
    res["halt_damage_family"] = [f for f in fam]

    # 2) Walk-forward cap selection on 2023-24, OOS on 2024-25 / 2025-26
    for hc in HAIRCUTS:
        for e in EDGES + SUPP_EDGES:
            for a in ARCHS:
                for h in HALTS:
                    sel_vals = {cap: idx[key("2023-24", hc, e, a, cap, h)]["p5_terminal_ratio"]
                                for cap in CAPS}
                    best = max(CAPS, key=lambda cap: (sel_vals[cap], cap))
                    row = {"haircut": hc, "edge": e, "arch": a, "halt": h,
                           "selected_cap_2023_24": best, "p5_selected_2023_24": sel_vals[best]}
                    for s in OOS:
                        row[f"p5_sel_{s}"] = idx[key(s, hc, e, a, best, h)]["p5_terminal_ratio"]
                        row[f"p5_base_{s}"] = idx[key(s, hc, e, a, BASE_CAP, h)]["p5_terminal_ratio"]
                        row[f"mlw_sel_{s}"] = idx[key(s, hc, e, a, best, h)]["mean_log_wealth"]
                        row[f"mlw_base_{s}"] = idx[key(s, hc, e, a, BASE_CAP, h)]["mean_log_wealth"]
                        row[f"ruin_sel_{s}"] = idx[key(s, hc, e, a, best, h)]["p_ruin_lt_0.10"]
                        row[f"ruin_base_{s}"] = idx[key(s, hc, e, a, BASE_CAP, h)]["p_ruin_lt_0.10"]
                    d_p5 = [row[f"p5_sel_{s}"] - row[f"p5_base_{s}"] for s in OOS]
                    row["oos_p5_delta_mean"] = float(np.mean(d_p5))
                    row["oos_p5_delta_ci_season_cluster"] = season_clustered_ci(d_p5)
                    d_mlw = [row[f"mlw_sel_{s}"] - row[f"mlw_base_{s}"] for s in OOS]
                    row["oos_mlw_delta_mean"] = float(np.mean(d_mlw))
                    res["walk_forward"].append(row)

    # 3) Edge-level halt damage (all cap levels pooled over OOS seasons), per arch/halt
    summ = []
    for hc in HAIRCUTS:
        for e in EDGES + SUPP_EDGES:
            for a in ARCHS:
                for h in HALTS:
                    dmgs = []
                    for s in OOS:
                        c = idx[key(s, hc, e, a, BASE_CAP, h)]
                        dmgs.append(c["halt_damage_mean_logW"])
                    summ.append({"haircut": hc, "edge": e, "arch": a, "halt": h,
                                 "base_cap_halt_damage_oos_mean": float(np.mean(dmgs)),
                                 "base_cap_halt_damage_oos_ci_season": season_clustered_ci(dmgs),
                                 "base_cap_halt_damage_by_season": dmgs})
    res["halt_damage_base_cap_summary"] = summ

    # 4) Dec-2026 forward (10 dates -> inadmissible for verdict, descriptive only)
    dec = []
    for hc in HAIRCUTS:
        for e in EDGES:
            for a in ARCHS:
                c = idx[key("dec2026_kalshi", hc, e, a, BASE_CAP, "none")]
                dec.append({"haircut": hc, "edge": e, "arch": a, "n_dates": 10,
                            "mean_log_wealth": c["mean_log_wealth"],
                            "p5": c["p5_terminal_ratio"], "p_ruin": c["p_ruin_lt_0.10"]})
    res["dec2026_forward_inadmissible_n_dates_10"] = dec

    (HERE / "summary.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({"family": res["halt_damage_family_summary"]}, indent=1))


if __name__ == "__main__":
    main()
