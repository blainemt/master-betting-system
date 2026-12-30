#!/usr/bin/env python3
"""GB200-007 supporting checks (read-only, NBA only).

1) fs_parlay_legs NBA 0.80-0.95:
   - real-vig consensus_main reported separately (tiny n in band)
   - translated_main_fair (fair == ask, zero-vig synthetic) used ONLY for
     descriptive structural hit-rate comparisons; NO edge/ROI claims.
2) kalshi_legs_85_95.csv.gz NBA baseline (no minutes/rest fields).
3) Post-game blowout20 diagnostic on real_distinct_legs (not a filter).

Writes supporting_variants_ledger.jsonl and supporting_summary.json.
"""
import gzip
import json
import math
import numpy as np
import pandas as pd
from scipy import stats

import common as C

OUT = C.WORK
FS = f"{C.INPUTS}/fs_parlay_legs.parquet"
KAL = f"{C.INPUTS}/kalshi_legs_85_95.csv.gz"


def cluster_var_mean(r, clusters):
    r = np.asarray(r, dtype=float)
    n = len(r)
    if n < 3:
        return np.nan, 0
    mu = r.mean()
    grp = pd.Series(r).groupby(pd.Series(np.asarray(clusters)).values)
    sums = grp.sum().values
    sizes = grp.size().values
    G = len(sums)
    if G < 2:
        return np.nan, G
    cs = sums - sizes * mu
    var = (G / (G - 1.0)) * np.sum(cs ** 2) / (n ** 2)
    return var, G


def two_group_diff(hit, mask, clusters):
    m = np.asarray(mask, dtype=bool)
    h = np.asarray(hit, dtype=float)
    c = np.asarray(clusters)
    h1, c1 = h[m], c[m]
    h0, c0 = h[~m], c[~m]
    if len(h1) < 2 or len(h0) < 2:
        return None, None
    d = h1.mean() - h0.mean()
    v1, _ = cluster_var_mean(h1, c1)
    v0, _ = cluster_var_mean(h0, c0)
    if pd.isna(v1) or pd.isna(v0) or (v1 + v0) <= 0:
        return float(d), None
    z = d / math.sqrt(v1 + v0)
    p = 2 * stats.norm.sf(abs(z))
    return float(d), float(p)


def load_fs():
    cols = ["season", "price_source", "fair", "ask", "hit", "gid", "date", "market", "side",
            "f_rest_days", "f_b2b", "f_three_in_four", "f_opp_b2b", "f_blowout",
            "f_blowout_rate", "f_min_mean", "f_min_sd", "f_pct_min24", "f_pct_min20"]
    fs = pd.read_parquet(FS, columns=cols, filters=[("sport", "==", "NBA")])
    return fs


def main():
    ledger = []
    summary = {}

    # ------------------------------------------------------------------
    # 1) fs_parlay_legs
    # ------------------------------------------------------------------
    fs = load_fs()
    tr = fs[(fs["price_source"] == "translated_main_fair") &
            (fs["fair"] >= C.BAND_LO) & (fs["fair"] < C.BAND_HI)].copy()
    cm = fs[(fs["price_source"] == "consensus_main") &
            (fs["ask"] >= C.BAND_LO) & (fs["ask"] < C.BAND_HI)].copy()

    tr_variants = [
        ("f_b2b==1", "rest", tr["f_b2b"] == 1),
        ("f_three_in_four==1", "rest", tr["f_three_in_four"] == 1),
        ("f_opp_b2b==1", "rest", tr["f_opp_b2b"] == 1),
        ("f_rest_days==0", "rest", tr["f_rest_days"] == 0),
        ("f_rest_days==1", "rest", tr["f_rest_days"] == 1),
        ("f_rest_days==2", "rest", tr["f_rest_days"] == 2),
        ("f_rest_days>=3", "rest", tr["f_rest_days"] >= 3),
        ("f_min_mean>=30", "minutes_role", tr["f_min_mean"] >= 30),
        ("f_min_mean>=32", "minutes_role", tr["f_min_mean"] >= 32),
        ("f_min_mean<25", "minutes_role", tr["f_min_mean"] < 25),
        ("f_min_mean<20", "minutes_role", tr["f_min_mean"] < 20),
        ("f_min_sd<=4 (low minutes vol)", "minutes_role", tr["f_min_sd"] <= 4),
        ("f_min_sd>=7 (high minutes vol)", "minutes_role", tr["f_min_sd"] >= 7),
        ("f_pct_min24>=0.8", "minutes_role", tr["f_pct_min24"] >= 0.8),
        ("f_pct_min24>=0.95", "minutes_role", tr["f_pct_min24"] >= 0.95),
        ("f_pct_min24<0.5", "minutes_role", tr["f_pct_min24"] < 0.5),
        ("f_pct_min20>=0.8", "minutes_role", tr["f_pct_min20"] >= 0.8),
        ("f_pct_min20>=0.95", "minutes_role", tr["f_pct_min20"] >= 0.95),
        ("f_blowout_rate<=0.125", "blowout_risk", tr["f_blowout_rate"] <= 0.125),
        ("f_blowout_rate>=0.3", "blowout_risk", tr["f_blowout_rate"] >= 0.3),
        ("f_b2b==1 & f_min_mean>=30", "interaction", (tr["f_b2b"] == 1) & (tr["f_min_mean"] >= 30)),
        ("f_three_in_four==1 & f_min_mean>=30", "interaction",
         (tr["f_three_in_four"] == 1) & (tr["f_min_mean"] >= 30)),
        ("f_b2b==1 & f_pct_min24>=0.8", "interaction", (tr["f_b2b"] == 1) & (tr["f_pct_min24"] >= 0.8)),
        ("f_min_mean>=30 & f_blowout_rate>=0.3", "interaction",
         (tr["f_min_mean"] >= 30) & (tr["f_blowout_rate"] >= 0.3)),
        ("f_min_mean<25 & f_blowout_rate>=0.3", "interaction",
         (tr["f_min_mean"] < 25) & (tr["f_blowout_rate"] >= 0.3)),
        ("f_pct_min24>=0.8 & f_blowout_rate>=0.3", "interaction",
         (tr["f_pct_min24"] >= 0.8) & (tr["f_blowout_rate"] >= 0.3)),
    ]
    # f_blowout (mixed unit: >1 rows are spread-like)
    tr_variants.append(("f_blowout>=9 (spread-like rows only)", "blowout_risk",
                        tr["f_blowout"] >= 9))
    seasons = sorted(tr["season"].unique())
    fs_rows = []
    for name, fam, mask in tr_variants:
        sel = mask.fillna(False).astype(bool)
        sub = tr[sel]
        n = int(len(sub))
        if n == 0:
            continue
        hits = int(sub["hit"].sum())
        hit = hits / n
        fair = float(sub["fair"].mean())
        diff, p_diff = two_group_diff(tr["hit"].values, sel.values, tr["gid"].values)
        season_stats = {}
        for s in seasons:
            ss = sub[sub["season"] == s]
            season_stats[s] = {"n": int(len(ss)), "hit": float(ss["hit"].mean()) if len(ss) else None,
                               "fair": float(ss["fair"].mean()) if len(ss) else None}
        # annual subgroup-minus-complement hit diff
        annual_diffs = []
        for s in seasons:
            ts = tr[tr["season"] == s]
            sel_s = sel.loc[ts.index]
            sub_s = ts[sel_s]
            comp_s = ts[~sel_s]
            if len(sub_s) >= 20 and len(comp_s) >= 20:
                annual_diffs.append(float(sub_s["hit"].mean() - comp_s["hit"].mean()))
        same_sign = sum(1 for d in annual_diffs if np.sign(d) == np.sign(diff))
        rec = {
            "source": "fs_parlay_legs.translated_main_fair",
            "synthetic_zero_vig": True,
            "eligible_for_edge_claim": False,
            "sport": "nba",
            "rule": name, "family": fam,
            "n": n, "hits": hits, "hit": hit, "fair_synthetic": fair,
            "descriptive_hit_minus_synthetic_fair": hit - fair,
            "comp_n": int((~mask.fillna(False)).sum()),
            "comp_hit": float(tr.loc[~mask.fillna(False), "hit"].mean()),
            "hit_diff_vs_comp": diff,
            "p_game_cluster_diff": p_diff,
            "seasons": season_stats,
            "season_diffs_valid": annual_diffs,
            "season_same_sign": int(same_sign),
            "season_valid": int(len(annual_diffs)),
        }
        fs_rows.append(rec)
        ledger.append(rec)

    # real-vig consensus_main (ask 0.80-0.95, 206 rows all tpm NO)
    cm_rows = []
    if len(cm) > 0:
        base = {
            "source": "fs_parlay_legs.consensus_main",
            "real_vig": True,
            "eligible_for_edge_claim": True,
            "sport": "nba",
            "rule": "consensus_main ask 0.80-0.95 baseline",
            "family": "real_vig_baseline",
            "n": int(len(cm)), "games": int(cm["gid"].nunique()),
            "hit": float(cm["hit"].mean()), "ask": float(cm["ask"].mean()),
            "fair": float(cm["fair"].mean()),
            "hit_minus_ask": float(cm["hit"].mean() - cm["ask"].mean()),
            "markets": cm["market"].value_counts().to_dict(),
            "sides": cm["side"].value_counts().to_dict(),
            "seasons": cm["season"].value_counts().to_dict(),
        }
        cm_rows.append(base)
        ledger.append(base)
        for name, fam, mask in [
            ("consensus_main b2b", "rest", cm["f_b2b"] == 1),
            ("consensus_main three_in_four", "rest", cm["f_three_in_four"] == 1),
            ("consensus_main rest_days>=2", "rest", cm["f_rest_days"] >= 2),
            ("consensus_main f_min_mean>=30", "minutes_role", cm["f_min_mean"] >= 30),
            ("consensus_main f_blowout_rate>=0.3", "blowout_risk", cm["f_blowout_rate"] >= 0.3),
        ]:
            s = cm[mask.fillna(False)]
            if len(s) == 0:
                continue
            rec = {
                "source": "fs_parlay_legs.consensus_main",
                "real_vig": True, "eligible_for_edge_claim": True,
                "sport": "nba", "rule": name, "family": fam,
                "n": int(len(s)), "games": int(s["gid"].nunique()),
                "hit": float(s["hit"].mean()), "ask": float(s["ask"].mean()),
                "hit_minus_ask": float(s["hit"].mean() - s["ask"].mean()),
            }
            cm_rows.append(rec)
            ledger.append(rec)

    summary["fs_parlay_legs"] = {
        "translated_band": {
            "n": int(len(tr)), "games": int(tr["gid"].nunique()),
            "hit": float(tr["hit"].mean()), "fair": float(tr["fair"].mean()),
            "hit_minus_synthetic_fair": float(tr["hit"].mean() - tr["fair"].mean()),
            "seasons": {s: int((tr["season"] == s).sum()) for s in seasons},
            "warning": "translated_main_fair has fair==ask (zero-vig synthetic ask); descriptive hit-rate structure only, banned for taker/maker ROI or EDGE claims.",
        },
        "consensus_band": {
            "n": int(len(cm)), "games": int(cm["gid"].nunique()),
            "hit": float(cm["hit"].mean()) if len(cm) else None,
            "ask": float(cm["ask"].mean()) if len(cm) else None,
            "fair": float(cm["fair"].mean()) if len(cm) else None,
            "note": "real-vig consensus_main NBA rows in ask 0.80-0.95 are all tpm NO (206 rows) - too narrow for rest/role testing.",
        },
        "n_translated_variants": len(fs_rows),
        "n_consensus_variants": len(cm_rows),
        "top_abs_hit_diff": sorted(fs_rows, key=lambda r: -abs(r["hit_diff_vs_comp"] or 0))[:12],
    }

    # ------------------------------------------------------------------
    # 2) kalshi_legs_85_95 NBA baseline (no rest/minutes fields)
    # ------------------------------------------------------------------
    with gzip.open(KAL, "rt") as f:
        kal = pd.read_csv(f)
    kal["sport_u"] = kal["sport"].astype(str).str.upper()
    kn = kal[kal["sport_u"] == "NBA"].copy()
    kbase = {
        "source": "kalshi_legs_85_95.csv.gz",
        "sport": "nba", "rule": "NBA ask 0.85-0.95 baseline (no minutes/rest fields)",
        "n": int(len(kn)), "games": int(kn["game"].nunique()), "dates": int(kn["date"].nunique()),
        "date_min": str(kn["date"].min()), "date_max": str(kn["date"].max()),
        "ask": float(kn["ask"].mean()), "bid": float(kn["bid"].mean()),
        "hit": float(kn["outcome_hit"].mean()),
        "hit_minus_ask": float(kn["outcome_hit"].mean() - kn["ask"].mean()),
        "ask_min": float(kn["ask"].min()), "ask_max": float(kn["ask"].max()),
        "note": "85-95c pregame universe; contains date/game/player/team/stat_family/leg_type/side/bid/ask/quote_minutes/outcome_hit only; no rest/minutes/role fields, cannot test this lane's features.",
    }
    ledger.append(kbase)
    summary["kalshi_85_95_nba"] = kbase

    # ------------------------------------------------------------------
    # 3) Post-game blowout diagnostic on real_distinct_legs (NOT a filter)
    # ------------------------------------------------------------------
    df = C.load_real()
    band = df[C.in_band(df)].copy()
    diag = []
    for split, sub in [("discovery", band[band["is_holdout"] == 0]),
                       ("holdout", band[band["is_holdout"] == 1])]:
        props = sub[sub["is_prop"] & sub["blowout20"].notna()].copy()
        for label, m in [("all props", pd.Series(True, index=props.index)),
                         ("prop_pts", props["mtype"] == "prop_pts"),
                         ("prop_reb", props["mtype"] == "prop_reb"),
                         ("prop_ast", props["mtype"] == "prop_ast"),
                         ("prop_3pt", props["mtype"] == "prop_3pt")]:
            pp = props[m]
            if len(pp) == 0:
                continue
            for bflag in (True, False):
                ss = pp[pp["blowout20"].astype(bool) == bflag]
                if len(ss) == 0:
                    continue
                rec = {
                    "source": "real_distinct_legs",
                    "sport": "nba", "split": split,
                    "rule": f"{label} & blowout20={bflag}",
                    "family": "postgame_blowout_diagnostic",
                    "eligible_for_filter": False,
                    "postgame_outcome_field": True,
                    "n": int(len(ss)), "games": int(ss["game_key"].nunique()),
                    "hit": float(ss["hit"].mean()), "price": float(ss["price"].mean()),
                    "edge": float(ss["hit"].mean() - ss["price"].mean()),
                    "mean_act_min": float(ss["act_min"].mean()) if ss["act_min"].notna().any() else None,
                    "mean_base_l5_min": float(ss["base_l5_min"].mean()) if ss["base_l5_min"].notna().any() else None,
                }
                diag.append(rec)
                ledger.append(rec)
    summary["blowout_postgame_diagnostic"] = diag

    with open(f"{OUT}/supporting_variants_ledger.jsonl", "w") as f:
        for rec in ledger:
            f.write(json.dumps(C.clean_json(rec)) + "\n")
    summary["total_supporting_ledger_rows"] = len(ledger)
    summary["n_translated_variants"] = len(fs_rows)
    summary["n_consensus_variants"] = len(cm_rows)
    summary["n_blowout_diagnostic_rows"] = len(diag)
    summary["n_kalshi_baseline"] = 1
    with open(f"{OUT}/supporting_summary.json", "w") as f:
        json.dump(C.clean_json(summary), f, indent=1)

    print("fs translated band n=%d hit=%.4f fair=%.4f diff=%.4f" %
          (len(tr), tr.hit.mean(), tr.fair.mean(), tr.hit.mean() - tr.fair.mean()))
    print("fs consensus ask80-95 n=%d hit=%s ask=%s" %
          (len(cm), None if len(cm) == 0 else round(cm.hit.mean(), 4),
           None if len(cm) == 0 else round(cm.ask.mean(), 4)))
    print("\nTop fs structural hit-diff vs complement (synthetic descriptive only):")
    for r in summary["fs_parlay_legs"]["top_abs_hit_diff"]:
        print(f"{r['rule'][:48]:48s} n={r['n']:6d} hit={r['hit']:.4f} diff={r['hit_diff_vs_comp']*100:+6.2f}pp "
              f"p={r['p_game_cluster_diff'] if r['p_game_cluster_diff'] is None else round(r['p_game_cluster_diff'],4)} "
              f"seasons_same={r['season_same_sign']}/{r['season_valid']}")
    print("\nKalshi NBA baseline:", {k: kbase[k] for k in ("n", "games", "dates", "hit", "ask", "hit_minus_ask")})
    print("\nBlowout post-game diagnostic (all props, discovery):")
    for r in diag:
        if r["split"] == "discovery" and r["rule"].startswith("all props"):
            print(r["rule"], "n=", r["n"], "hit=", round(r["hit"], 4), "price=", round(r["price"], 4),
                  "edge_c=", round(r["edge"] * 100, 2), "act_min=", None if r["mean_act_min"] is None else round(r["mean_act_min"], 1))
    print("\nSupporting ledger rows:", len(ledger))


if __name__ == "__main__":
    main()
