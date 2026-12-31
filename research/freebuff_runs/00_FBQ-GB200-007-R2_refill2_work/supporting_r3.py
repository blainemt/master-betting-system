#!/usr/bin/env python3
"""GB200-007-R2 refill2 supporting / replication (NBA only, read-only inputs).

1) Kalshi 85-95 quote universe: NEW rest/density variants (independent universe,
   no holdout rows Oct 21 - Dec 26 2026).
2) fs_parlay_legs NBA 0.80-0.95 translated_main_fair = SYNTHETIC ZERO-VIG
   (fair==ask): descriptive structural hit-rate comparisons ONLY; NO ROI/edge
   claims (CoS-064 guardrail).
3) real-vig consensus_main baseline reported separately (band rows only; tiny n).
"""
import json

import numpy as np
import pandas as pd

import common_r3 as C
from variants_r3 import build_kalshi_variants, build_fs_descriptive

FS = f"{C.INPUTS}/fs_parlay_legs.parquet"
OUT = C.WORK


def cluster_var_mean(r, clusters):
    r = np.asarray(r, dtype=float)
    n = len(r)
    if n < 3:
        return np.nan
    mu = r.mean()
    grp = pd.Series(r).groupby(pd.Series(np.asarray(clusters)).values)
    sums = grp.sum().values
    sizes = grp.size().values
    G = len(sums)
    if G < 2:
        return np.nan
    cs = sums - sizes * mu
    return (G / (G - 1.0)) * np.sum(cs ** 2) / (n ** 2)


def two_group_diff(hit, mask, clusters):
    m = np.asarray(mask, dtype=bool)
    h = np.asarray(hit, dtype=float)
    c = np.asarray(clusters)
    h1, c1 = h[m], c[m]
    h0, c0 = h[~m], c[~m]
    if len(h1) < 2 or len(h0) < 2:
        return None, None
    d = h1.mean() - h0.mean()
    v1 = cluster_var_mean(h1, c1)
    v0 = cluster_var_mean(h0, c0)
    if pd.isna(v1) or pd.isna(v0) or (v1 + v0) <= 0:
        return float(d), None
    z = d / np.sqrt(v1 + v0)
    return float(d), float(2 * C.stats.norm.sf(abs(z)))


def fs_analysis():
    cols = ["season", "price_source", "fair", "ask", "hit", "gid", "date", "market", "side",
            "f_rest_days", "f_b2b", "f_three_in_four", "f_opp_b2b", "f_blowout_rate",
            "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20", "f_n_prior", "f_travel",
            "f_tz", "f_abs_spread"]
    fs = pd.read_parquet(FS, columns=cols, filters=[("sport", "==", "NBA")])
    tr = fs[(fs["price_source"] == "translated_main_fair") &
            (fs["ask"] >= C.BAND_LO) & (fs["ask"] < C.BAND_HI)].copy()
    cm = fs[(fs["price_source"] == "consensus_main") &
            (fs["ask"] >= C.BAND_LO) & (fs["ask"] < C.BAND_HI)].copy()

    seasons = sorted(tr["season"].unique())
    rows = []
    for v in build_fs_descriptive(tr):
        sel = pd.Series(v["mask"], index=tr.index)
        sub = tr[sel]
        if len(sub) == 0:
            continue
        hit = float(sub["hit"].mean())
        diff, p_diff = two_group_diff(tr["hit"].values, sel, tr["gid"].values)
        annual = []
        for s in seasons:
            ts = tr[tr["season"] == s]
            ssel = sel[ts.index]
            a, b = ts[ssel], ts[~ssel]
            if len(a) >= 20 and len(b) >= 20:
                annual.append(float(a["hit"].mean() - b["hit"].mean()))
        rows.append({
            "source": "fs_parlay_legs.translated_main_fair",
            "synthetic_zero_vig": True, "eligible_for_edge_claim": False,
            "sport": "nba", "rule": v["rule"], "family": v["family"],
            "n": int(len(sub)), "hit": hit, "synthetic_fair": float(sub["ask"].mean()),
            "comp_hit": float(tr.loc[~sel, "hit"].mean()),
            "hit_diff_vs_comp": diff, "p_game_cluster_diff": p_diff,
            "season_same_sign": int(sum(1 for d in annual if np.sign(d) == np.sign(diff))),
            "season_valid": len(annual), "season_diffs": annual,
        })
    qv, bhp = C.bh_pass([r["p_game_cluster_diff"] for r in rows], q=0.10)
    for r, q, b in zip(rows, qv, bhp):
        r["bh_q_descriptive"] = float(q)
        r["bh_pass_descriptive"] = bool(b)

    rv = []
    if len(cm):
        rv.append({"source": "fs_parlay_legs.consensus_main", "real_vig": True,
                   "eligible_for_edge_claim": True, "sport": "nba", "rule": "baseline band 0.80-0.95",
                   "n": int(len(cm)), "games": int(cm["gid"].nunique()),
                   "hit": float(cm["hit"].mean()), "ask": float(cm["ask"].mean()),
                   "hit_minus_ask": float(cm["hit"].mean() - cm["ask"].mean())})
    return rows, rv, {"n": len(tr), "hit": float(tr["hit"].mean()),
                      "ask": float(tr["ask"].mean()) if len(tr) else None,
                      "n_consensus_band": len(cm)}


def kalshi_analysis():
    kal, tg, glev = C.load_kalshi()
    base_all = C.summarize(kal, pd.Series(True, index=kal.index), price_col="ask")
    base_all_mid = C.summarize(kal, pd.Series(True, index=kal.index), price_col="mid")
    team_known = kal["rest_s"].notna()
    base_team = C.summarize(kal, team_known, price_col="ask")

    seen, rows = set(), []
    for v in build_kalshi_variants(kal):
        mk = np.packbits(np.asarray(v["mask"], dtype=np.uint8)).tobytes()
        if mk in seen:
            continue
        seen.add(mk)
        s = C.summarize(kal, pd.Series(v["mask"], index=kal.index), price_col="ask")
        sm = C.summarize(kal, pd.Series(v["mask"], index=kal.index), price_col="mid")
        if s["n"] == 0:
            continue
        rows.append({
            "variant_id": f"K3R{len(rows)+1:03d}", "sport": "nba",
            "rule": v["rule"], "family": v["family"],
            **{k: s[k] for k in ("n", "games", "dates", "hits", "hit", "price", "edge",
                                 "wilson_lo", "p_game", "p_date", "p_binom", "p_cons",
                                 "fold_n_valid", "fold_same_sign", "fold_min_edge", "fold_stable")},
            "edge_mid": sm["edge"], "price_mid": sm["price"], "p_cons_mid": sm["p_cons"],
            "fold_stable_mid": sm["fold_stable"],
            "fold1_n": s["folds"][1]["n"], "fold1_edge": s["folds"][1]["edge"],
            "fold2_n": s["folds"][2]["n"], "fold2_edge": s["folds"][2]["edge"],
            "fold3_n": s["folds"][3]["n"], "fold3_edge": s["folds"][3]["edge"],
        })
    led = pd.DataFrame(rows)
    if len(led):
        m = len(led)
        qv, bh = C.bh_pass(led["p_cons"].values, q=0.10)
        led["bh_q"] = qv
        led["bh_pass_q10"] = bh
        led["bonferroni_pass"] = led["p_cons"].values <= (0.05 / m)
        led["bonferroni_alpha"] = 0.05 / m
    meta = {
        "baseline_all": base_all, "baseline_all_mid": base_all_mid,
        "baseline_team_known": base_team,
        "variants_tested": int(len(led)),
        "bh_pass_count": int(led["bh_pass_q10"].sum()) if len(led) else 0,
        "fold_stable_count": int(led["fold_stable"].sum()) if len(led) else 0,
        "n_rows": int(len(kal)), "n_games": int(kal["game_key"].nunique()),
        "date_min": str(kal["date"].min()), "date_max": str(kal["date"].max()),
    }
    return kal, meta, led


def main():
    fs_rows, rv_rows, fs_meta = fs_analysis()
    kal, kal_meta, kal_led = kalshi_analysis()

    kal_led.to_csv(f"{OUT}/kalshi_replication_ledger.csv", index=False)
    with open(f"{OUT}/fs_descriptive_ledger.jsonl", "w") as f:
        for r in fs_rows:
            f.write(json.dumps(C.clean_json(r)) + "\n")
    with open(f"{OUT}/real_vig_band_ledger.jsonl", "w") as f:
        for r in rv_rows:
            f.write(json.dumps(C.clean_json(r)) + "\n")
    with open(f"{OUT}/multiple_testing_ledger_007r2_refill2.jsonl", "a") as f:
        for r in fs_rows:
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R2-refill2",
                                             "group": "fs_descriptive_synthetic_no_edge", **r})) + "\n")
        for r in rv_rows:
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R2-refill2",
                                             "group": "real_vig_baseline", **r})) + "\n")
        for r in kal_led.to_dict("records"):
            f.write(json.dumps(C.clean_json({"lane": "GB200-007-R2-refill2",
                                             "group": "kalshi_replication", **r})) + "\n")

    summary = {
        "fs_parlay_legs": {
            "warning": "translated_main_fair has fair==ask (zero-vig synthetic); descriptive "
                       "hit-rate only; banned for ROI/EDGE claims (CoS-064).",
            "band_rows": fs_meta, "n_variants_descriptive": len(fs_rows),
            "bh_pass_descriptive_count": int(sum(1 for r in fs_rows if r["bh_pass_descriptive"])),
            "rows": fs_rows,
        },
        "real_vig_band": {"rows": rv_rows},
        "kalshi_universe": {**kal_meta,
                            "top_by_p_cons": kal_led.sort_values("p_cons").head(12)[
                                ["variant_id", "rule", "n", "games", "hit", "price", "edge",
                                 "edge_mid", "p_cons", "bh_q", "fold_stable"]].to_dict("records")
                            if len(kal_led) else []},
    }
    with open(f"{OUT}/supporting_summary.json", "w") as f:
        json.dump(C.clean_json(summary), f, indent=1)

    print("FS descriptive n=", fs_meta["n"], "hit=", round(fs_meta["hit"], 4),
          "ask=", round(fs_meta["ask"], 4))
    print("FS descriptive BH passes:", summary["fs_parlay_legs"]["bh_pass_descriptive_count"],
          "of", len(fs_rows))
    for r in sorted(fs_rows, key=lambda x: -(abs(x["hit_diff_vs_comp"] or 0)))[:8]:
        print("  ", r["rule"], "n=", r["n"], "diff=", round(r["hit_diff_vs_comp"], 4),
              "p=", r["p_game_cluster_diff"], "seasons=", f"{r['season_same_sign']}/{r['season_valid']}")
    print("Real-vig band rows:", len(rv_rows))
    for r in rv_rows:
        print("  ", r["rule"], r["n"], round(r["hit"], 4), round(r["ask"], 4), round(r["hit_minus_ask"], 4))
    print("Kalshi baseline: n=", kal_meta["baseline_all"]["n"],
          "hit=", round(kal_meta["baseline_all"]["hit"], 4),
          "ask=", round(kal_meta["baseline_all"]["price"], 4),
          "edge=", round(kal_meta["baseline_all"]["edge"] * 100, 2),
          "mid edge=", round(kal_meta["baseline_all_mid"]["edge"] * 100, 2))
    print("Kalshi team-known edge ask=", round(kal_meta["baseline_team_known"]["edge"] * 100, 2))
    print("Kalshi new variants:", kal_meta["variants_tested"],
          "BH pass:", kal_meta["bh_pass_count"], "fold stable:", kal_meta["fold_stable_count"])
    if len(kal_led):
        print(kal_led.sort_values("p_cons").head(12)[
            ["variant_id", "rule", "n", "games", "hit", "price", "edge", "edge_mid",
             "p_cons", "bh_q", "fold_stable"]].to_string(index=False))


if __name__ == "__main__":
    main()
