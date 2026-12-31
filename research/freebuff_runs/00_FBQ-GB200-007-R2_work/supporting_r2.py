#!/usr/bin/env python3
"""GB200-007-R2 supporting / replication analyses (NBA only, read-only).

1) Kalshi 85-95 quote universe (Oct 21-Dec 26 2026, no holdout rows) with
   schedule-derived rest/density features -> independent replication family.
2) fs_parlay_legs NBA 0.80-0.95 translated_main_fair = SYNTHETIC ZERO-VIG
   (fair==ask): descriptive structural hit-rate comparisons ONLY; no ROI/edge
   claims. Real-vig consensus_main reported separately (band + 0.70-0.80
   extension outside the primary band).
"""
import json
import math
import numpy as np
import pandas as pd
from scipy import stats

import common_r2 as C
from variants_r2 import build_kalshi_variants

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
    z = d / math.sqrt(v1 + v0)
    return float(d), float(2 * stats.norm.sf(abs(z)))


def mask_key(m):
    return np.packbits(m.astype(np.uint8).values).tobytes()


def fs_analysis():
    cols = ["season", "price_source", "fair", "ask", "hit", "gid", "date", "market", "side",
            "f_rest_days", "f_b2b", "f_three_in_four", "f_opp_b2b", "f_blowout_rate",
            "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20", "f_n_prior", "f_travel", "f_tz"]
    fs = pd.read_parquet(FS, columns=cols, filters=[("sport", "==", "NBA")])
    tr = fs[(fs["price_source"] == "translated_main_fair") &
            (fs["ask"] >= C.BAND_LO) & (fs["ask"] < C.BAND_HI)].copy()
    cm_all = fs[fs["price_source"] == "consensus_main"].copy()
    cm = cm_all[(cm_all["ask"] >= C.BAND_LO) & (cm_all["ask"] < C.BAND_HI)].copy()
    cm_ext = cm_all[(cm_all["ask"] >= 0.70) & (cm_all["ask"] < C.BAND_LO)].copy()

    variants = [
        ("f_min_mean in [20,24)", "minutes_role", (tr["f_min_mean"] >= 20) & (tr["f_min_mean"] < 24)),
        ("f_min_mean in [24,27)", "minutes_role", (tr["f_min_mean"] >= 24) & (tr["f_min_mean"] < 27)),
        ("f_min_mean in [27,30)", "minutes_role", (tr["f_min_mean"] >= 27) & (tr["f_min_mean"] < 30)),
        ("f_min_mean in [30,33)", "minutes_role", (tr["f_min_mean"] >= 30) & (tr["f_min_mean"] < 33)),
        ("f_min_mean >= 33", "minutes_role", tr["f_min_mean"] >= 33),
        ("f_min_sd <= 3", "minutes_role", tr["f_min_sd"] <= 3),
        ("f_min_sd >= 8", "minutes_role", tr["f_min_sd"] >= 8),
        ("f_pct_min20 < 0.5", "minutes_role", tr["f_pct_min20"] < 0.5),
        ("f_pct_min20 in (0.5,0.8)", "minutes_role", (tr["f_pct_min20"] > 0.5) & (tr["f_pct_min20"] < 0.8)),
        ("f_pct_min24 in (0.5,0.8)", "minutes_role", (tr["f_pct_min24"] > 0.5) & (tr["f_pct_min24"] < 0.8)),
        ("f_pct_min24 < 0.25", "minutes_role", tr["f_pct_min24"] < 0.25),
        ("f_rest_days==1 & f_min_mean<25", "interaction", (tr["f_rest_days"] == 1) & (tr["f_min_mean"] < 25)),
        ("f_b2b==1 & f_pct_min24<0.5", "interaction", (tr["f_b2b"] == 1) & (tr["f_pct_min24"] < 0.5)),
        ("f_three_in_four==1 & f_pct_min24<0.5", "interaction",
         (tr["f_three_in_four"] == 1) & (tr["f_pct_min24"] < 0.5)),
        ("f_blowout_rate >= 0.4", "blowout_risk", tr["f_blowout_rate"] >= 0.4),
        ("f_blowout_rate <= 0.15", "blowout_risk", tr["f_blowout_rate"] <= 0.15),
        ("f_blowout_rate>=0.3 & f_pct_min24<0.5", "interaction",
         (tr["f_blowout_rate"] >= 0.3) & (tr["f_pct_min24"] < 0.5)),
        ("f_blowout_rate>=0.3 & f_three_in_four==1", "interaction",
         (tr["f_blowout_rate"] >= 0.3) & (tr["f_three_in_four"] == 1)),
        ("f_travel >= 1000", "travel", tr["f_travel"] >= 1000),
        ("f_tz >= 1", "travel", tr["f_tz"] >= 1),
        ("f_tz <= -1", "travel", tr["f_tz"] <= -1),
        ("f_n_prior <= 15", "sample_size", tr["f_n_prior"] <= 15),
        ("f_b2b==1 & f_travel>=500", "interaction", (tr["f_b2b"] == 1) & (tr["f_travel"] >= 500)),
        ("f_rest_days>=3 & f_min_mean<25", "interaction", (tr["f_rest_days"] >= 3) & (tr["f_min_mean"] < 25)),
        ("f_min_sd>=8 & f_min_mean<25", "interaction", (tr["f_min_sd"] >= 8) & (tr["f_min_mean"] < 25)),
    ]
    seasons = sorted(tr["season"].unique())
    rows = []
    for name, fam, mask in variants:
        sel = mask.fillna(False).astype(bool)
        sub = tr[sel]
        if len(sub) == 0:
            continue
        hit = float(sub["hit"].mean())
        fair = float(sub["ask"].mean())
        diff, p_diff = two_group_diff(tr["hit"].values, sel.values, tr["gid"].values)
        annual_diffs = []
        for s in seasons:
            ts = tr[tr["season"] == s]
            ssel = sel.loc[ts.index]
            a, b = ts[ssel], ts[~ssel]
            if len(a) >= 20 and len(b) >= 20:
                annual_diffs.append(float(a["hit"].mean() - b["hit"].mean()))
        rows.append({
            "source": "fs_parlay_legs.translated_main_fair",
            "synthetic_zero_vig": True, "eligible_for_edge_claim": False,
            "sport": "nba", "rule": name, "family": fam,
            "n": int(len(sub)), "hit": hit, "synthetic_fair": fair,
            "descriptive_hit_minus_synthetic_fair": hit - fair,
            "comp_hit": float(tr.loc[~sel, "hit"].mean()),
            "hit_diff_vs_comp": diff, "p_game_cluster_diff": p_diff,
            "season_same_sign": int(sum(1 for d in annual_diffs if np.sign(d) == np.sign(diff))),
            "season_valid": len(annual_diffs),
            "season_diffs": annual_diffs,
        })
    pvals = [r["p_game_cluster_diff"] for r in rows]
    qv, bhp = C.bh_pass(pvals, q=0.10)
    for r, q, b in zip(rows, qv, bhp):
        r["bh_q_descriptive"] = float(q)
        r["bh_pass_descriptive"] = bool(b)

    # real-vig consensus_main (actual real-vig rows, not synthetic)
    def rv_block(df, label):
        out = []
        if len(df) == 0:
            return out
        base = {
            "source": "fs_parlay_legs.consensus_main", "real_vig": True,
            "eligible_for_edge_claim": True, "sport": "nba",
            "segment": label, "rule": "baseline",
            "n": int(len(df)), "games": int(df["gid"].nunique()),
            "hit": float(df["hit"].mean()), "ask": float(df["ask"].mean()),
            "fair": float(df["fair"].mean()),
            "hit_minus_ask": float(df["hit"].mean() - df["ask"].mean()),
        }
        out.append(base)
        cuts = [
            ("b2b", df["f_b2b"] == 1),
            ("three_in_four", df["f_three_in_four"] == 1),
            ("rest_days>=2", df["f_rest_days"] >= 2),
            ("f_min_mean<25", df["f_min_mean"] < 25),
            ("f_min_mean>=30", df["f_min_mean"] >= 30),
            ("f_min_sd<=4", df["f_min_sd"] <= 4),
            ("f_pct_min24<0.5", df["f_pct_min24"] < 0.5),
            ("f_blowout_rate>=0.3", df["f_blowout_rate"] >= 0.3),
            ("f_b2b & f_min_mean<25", (df["f_b2b"] == 1) & (df["f_min_mean"] < 25)),
            ("f_three_in_four & f_min_mean>=30", (df["f_three_in_four"] == 1) & (df["f_min_mean"] >= 30)),
        ]
        for nm, m in cuts:
            s = df[m.fillna(False)]
            if len(s) == 0:
                continue
            r = s["hit"].values - s["ask"].values
            pg = C.cluster_p(r, s["gid"].values) if len(s) >= 3 else np.nan
            out.append({
                "source": "fs_parlay_legs.consensus_main", "real_vig": True,
                "eligible_for_edge_claim": True, "sport": "nba",
                "segment": label, "rule": nm,
                "n": int(len(s)), "games": int(s["gid"].nunique()),
                "hit": float(s["hit"].mean()), "ask": float(s["ask"].mean()),
                "fair": float(s["fair"].mean()),
                "hit_minus_ask": float(s["hit"].mean() - s["ask"].mean()),
                "p_game": None if pd.isna(pg) else float(pg),
            })
        return out

    rv_rows = rv_block(cm, "band_0.80_0.95") + rv_block(cm_ext, "extension_0.70_0.80_outside_primary_band")
    return tr, rows, rv_rows, {"n": len(tr), "hit": float(tr["hit"].mean()),
                               "ask": float(tr["ask"].mean()) if len(tr) else None,
                               "n_consensus_band": len(cm), "n_consensus_ext": len(cm_ext)}


def kalshi_analysis():
    kal, tg, glev = C.load_kalshi()
    # need fold column computed already on kalshi; summarize expects fold present
    base_all = C.summarize(kal, pd.Series(True, index=kal.index), price_col="ask")
    base_all_mid = C.summarize(kal, pd.Series(True, index=kal.index), price_col="mid")
    team_known = kal["rest_s"].notna()
    base_team = C.summarize(kal, team_known, price_col="ask")
    base_team_mid = C.summarize(kal, team_known, price_col="mid")
    props = kal["stat_family"].isin(["PTS", "REB", "AST", "3PM"])
    base_props = C.summarize(kal, props, price_col="ask")
    # NOTE team masking: props rows team nonnull; spread has 1140 with team; totals none.
    variants = build_kalshi_variants(kal)
    seen = {}
    rows = []
    for v in variants:
        mk = mask_key(v["mask"])
        if mk in seen:
            continue
        seen[mk] = v["rule"]
        s = C.summarize(kal, v["mask"], price_col="ask")
        sm = C.summarize(kal, v["mask"], price_col="mid")
        if s["n"] == 0:
            continue
        rows.append({
            "variant_id": f"KD{len(rows)+1:03d}", "sport": "nba",
            "rule": v["rule"], "family": v["family"],
            **{k: s[k] for k in ("n", "games", "dates", "hits", "hit", "price", "edge",
                                 "wilson_lo", "p_game", "p_date", "p_binom", "p_cons",
                                 "fold_n_valid", "fold_same_sign", "fold_min_edge", "fold_stable")},
            "edge_mid": sm["edge"], "price_mid": sm["price"],
            "p_cons_mid": sm["p_cons"],
            "fold_stable_mid": sm["fold_stable"],
            "fold1_n": s["folds"][1]["n"], "fold1_edge": s["folds"][1]["edge"],
            "fold2_n": s["folds"][2]["n"], "fold2_edge": s["folds"][2]["edge"],
            "fold3_n": s["folds"][3]["n"], "fold3_edge": s["folds"][3]["edge"],
        })
    led = pd.DataFrame(rows)
    m = len(led)
    qv, bh = C.bh_pass(led["p_cons"].values, q=0.10)
    led["bh_q"] = qv
    led["bh_pass_q10"] = bh
    led["bonferroni_pass"] = led["p_cons"].values <= (0.05 / m if m else 1.0)
    led["bonferroni_alpha"] = 0.05 / m if m else None
    return kal, {
        "baseline_all": base_all, "baseline_all_mid": base_all_mid,
        "baseline_team_known": base_team, "baseline_team_known_mid": base_team_mid,
        "baseline_props": base_props,
        "variants_defined": len(variants), "variants_tested": m,
        "bh_pass_count": int(led["bh_pass_q10"].sum()),
        "bonferroni_pass_count": int(led["bonferroni_pass"].sum()),
        "bonferroni_alpha": 0.05 / m if m else None,
        "fold_stable_count": int(led["fold_stable"].sum()),
    }, led


def main():
    real, tg, glev = C.load_real()
    band = real[C.in_band(real)]
    # post-game blowout diagnostic refresh on discovery (not a filter)
    disc = band[band["is_holdout"] == 0]
    blow_rows = []
    for seg, m in [("all props", disc["is_prop"] == True),
                   ("prop_pts", disc["mtype"] == "prop_pts"),
                   ("prop_ast", disc["mtype"] == "prop_ast"),
                   ("prop_reb", disc["mtype"] == "prop_reb"),
                   ("prop_3pt", disc["mtype"] == "prop_3pt")]:
        for bo in (True, False):
            s = disc[m.fillna(False) & (disc["blowout20"] == bo)]
            if len(s) == 0:
                continue
            blow_rows.append({
                "source": "real_distinct_legs.postgame_diagnostic",
                "sport": "nba", "segment": seg, "blowout20": bo,
                "n": int(len(s)), "hit": float(s["hit"].mean()),
                "price": float(s["price"].mean()),
                "edge": float(s["hit"].mean() - s["price"].mean()),
                "mean_act_min": float(s["act_min"].mean()) if s["act_min"].notna().any() else None,
            })

    tr, fs_rows, rv_rows, fs_meta = fs_analysis()
    kal, kal_sum, kal_led = kalshi_analysis()

    kal_led.to_csv(f"{OUT}/kalshi_replication_ledger.csv", index=False)
    with open(f"{OUT}/fs_descriptive_ledger.jsonl", "w") as f:
        for r in fs_rows:
            f.write(json.dumps(C.clean_json(r)) + "\n")
    with open(f"{OUT}/real_vig_extension_ledger.jsonl", "w") as f:
        for r in rv_rows:
            f.write(json.dumps(C.clean_json(r)) + "\n")

    top_k = kal_led.sort_values("p_cons").head(15)
    top_fs = sorted(fs_rows, key=lambda r: -abs(r["hit_diff_vs_comp"] or 0))[:12]
    summary = {
        "fs_parlay_legs": {
            "warning": "translated_main_fair has fair==ask (zero-vig synthetic); descriptive hit-rate only; banned for ROI/EDGE claims.",
            "band_rows": fs_meta,
            "n_variants_descriptive": len(fs_rows),
            "bh_pass_descriptive_count": int(sum(1 for r in fs_rows if r["bh_pass_descriptive"])),
            "top_abs_hit_diff": top_fs,
            "full_rows": fs_rows,
        },
        "real_vig_extension": {
            "note": "extension_0.70_0.80 is OUTSIDE the primary 0.80-0.95 band; real-vig consensus_main rows only.",
            "rows": rv_rows,
        },
        "postgame_blowout_discovery": blow_rows,
        "kalshi_universe": {
            **kal_sum,
            "meta": {"n_rows": int(len(kal)), "n_games": int(kal["game_key"].nunique()),
                     "n_dates": int(kal["date"].nunique()),
                     "date_min": str(kal["date"].min()), "date_max": str(kal["date"].max()),
                     "team_feature_join_rows": int(kal["rest_s"].notna().sum()),
                     "team_feature_join_rate": float(kal["rest_s"].notna().mean())},
            "top25_by_p_cons": top_k[["variant_id", "rule", "n", "games", "hit", "price", "edge",
                                      "edge_mid", "p_cons", "p_cons_mid", "bh_q", "fold_stable"]].to_dict("records"),
        },
    }
    with open(f"{OUT}/supporting_summary.json", "w") as f:
        json.dump(C.clean_json(summary), f, indent=1)

    print("FS descriptive n=", fs_meta["n"], "hit=", round(fs_meta["hit"], 4), "ask=", round(fs_meta["ask"], 4))
    print("FS descriptive BH passes:", summary["fs_parlay_legs"]["bh_pass_descriptive_count"], "of", len(fs_rows))
    print("\nTop FS descriptive by |hit diff vs comp|:")
    for r in top_fs[:8]:
        print(" ", r["rule"], r["n"], "hit", round(r["hit"], 4), "diff", round(r["hit_diff_vs_comp"], 4),
              "p", r["p_game_cluster_diff"], "seasons", f"{r['season_same_sign']}/{r['season_valid']}")
    print("\nReal-vig consensus extension rows:", len(rv_rows))
    for r in rv_rows:
        print(" ", r["segment"], r["rule"], r["n"], "hit", round(r["hit"], 4), "ask", round(r["ask"], 4),
              "diff", round(r["hit_minus_ask"], 4))
    print("\nKalshi baseline all: n=", kal_sum["baseline_all"]["n"], "hit=", round(kal_sum["baseline_all"]["hit"], 4),
          "ask=", round(kal_sum["baseline_all"]["price"], 4), "edge=", round(kal_sum["baseline_all"]["edge"] * 100, 2),
          "mid edge=", round(kal_sum["baseline_all_mid"]["edge"] * 100, 2))
    print("Kalshi baseline team-known: n=", kal_sum["baseline_team_known"]["n"], "edge ask=", round(kal_sum["baseline_team_known"]["edge"] * 100, 2),
          "mid=", round(kal_sum["baseline_team_known_mid"]["edge"] * 100, 2))
    print("Kalshi variants tested:", kal_sum["variants_tested"], "BH pass:", kal_sum["bh_pass_count"], "Bonf:", kal_sum["bonferroni_pass_count"], "fold stable:", kal_sum["fold_stable_count"])
    print(top_k.head(15)[["variant_id", "rule", "n", "games", "hit", "price", "edge", "edge_mid", "p_cons", "bh_q", "fold_stable"]].to_string(index=False))


if __name__ == "__main__":
    main()
