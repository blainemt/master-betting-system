#!/usr/bin/env python3
"""Round 577 verification: independently recheck the residual Dec 27 PT cohort
counts, settlement arithmetic, registered look values (effects, game-cluster
CIs, Holm) and ledger rows from the saved legs_dec27_qtl_residual.csv,
meta JSON and result.json. Runs off-box on Agent37 (CoS-108)."""
from __future__ import annotations

import collections
import json
import math
import os
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
IN = pathlib.Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else HERE
OUT = pathlib.Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else HERE
CLOUD = bool(os.environ.get("AGENT37_INPUT_DIR"))

sys.path.insert(0, str(HERE))
try:
    import shadow_fixes as sf  # noqa: E402
except ImportError:
    from engine import shadow_fixes as sf  # noqa: E402

LEGS = IN / "legs_dec27_qtl_residual.csv"
META = IN / "legs_dec27_qtl_residual_meta.json"
RES = IN / "result.json"
LEDGER = HERE.parent / "LOOK_LEDGER.jsonl"
SAMPLE_ID = "shadow_fixes_post_dec27_qtl_residual_yes_2026"
BOOT_DRAWS = 2000
SEED = 20261222
checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    if not cond:
        print("FAIL", name, detail)


def holm(ps):
    ps = [1.0 if p is None else float(p) for p in ps]
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    adj = [1.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * ps[i]))
        adj[i] = running
    return adj


def cluster_boot(values_num, clusters, seed=SEED):
    n = len(values_num)
    cl_map = collections.defaultdict(list)
    for idx, c in enumerate(clusters):
        cl_map[str(c)].append(idx)
    keys = list(cl_map.keys())
    k = len(keys)
    c_num = np.array([float(np.sum(values_num[cl_map[g]])) for g in keys], dtype=float)
    c_den = np.array([float(len(cl_map[g])) for g in keys], dtype=float)
    rng = np.random.default_rng(seed)
    idx_mat = rng.integers(0, k, size=(BOOT_DRAWS, k))
    stats = c_num[idx_mat].sum(axis=1) / c_den[idx_mat].sum(axis=1)
    lo, hi = np.quantile(stats, [0.025, 0.975])
    effect = float(np.mean(values_num))
    sd = float(np.std(stats, ddof=1))
    p = 0.0 if sd == 0.0 and effect != 0.0 else (1.0 if sd == 0.0 else float(math.erfc(abs(effect) / sd / math.sqrt(2.0))))
    return [round(float(lo), 6), round(float(hi), 6)], p


def main():
    raw = pd.read_csv(LEGS)
    res = json.load(open(RES))
    meta = res["data_meta"]
    emeta = json.load(open(META))
    df = raw[raw["matched"] == 1].copy()
    for c in ("ask", "model_p", "y", "threshold", "stat_value", "cal_p", "line"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "model_p", "y", "cal_p"]).copy()

    # --- cohort checks ---
    chk("raw_rows_1308", len(raw) == 1308, len(raw))
    chk("matched_legs_1123", len(df) == 1123, len(df))
    chk("excluded_legs_185", int((raw["matched"] == 0).sum()) == 185, int((raw["matched"] == 0).sum()))
    chk("unique_tickers_1308", raw["ticker"].nunique() == 1308, raw["ticker"].nunique())
    chk("unique_tickers_matched_1123", df["ticker"].nunique() == 1123, df["ticker"].nunique())
    chk("single_date_dec27", set(raw["date"].astype(str)) == {"2026-12-27"}, raw["date"].unique())
    chk("all_tickers_26DEC27", all("26DEC27" in str(t) for t in raw["ticker"]), "")
    chk("all_yes_side", set(raw["side"].astype(str).str.lower()) == {"yes"}, raw["side"].unique())
    chk("games_23", df["game_id"].nunique() == 23, df["game_id"].nunique())
    chk("games_nba_12", df[df["sport"] == "nba"]["game_id"].nunique() == 12)
    chk("games_nfl_8", df[df["sport"] == "nfl"]["game_id"].nunique() == 8)
    chk("games_nhl_3", df[df["sport"] == "nhl"]["game_id"].nunique() == 3)
    chk("sport_counts", df["sport"].value_counts().to_dict() == {"nba": 686, "nfl": 367, "nhl": 70},
        df["sport"].value_counts().to_dict())
    sm = {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "market"]).size().items()}
    chk("sport_market_counts", sm == {
        "nba|player_assists": 155, "nba|player_points": 164, "nba|player_rebounds": 175,
        "nba|player_threes": 192, "nfl|moneyline": 16, "nfl|spread": 199,
        "nfl|total": 152, "nhl|player_points": 70}, sm)
    chk("y_binary", set(df["y"].unique()) <= {0, 1}, df["y"].unique())
    chk("settled_yes_binary", set(df["settled_yes"].astype(int).unique()) <= {0, 1},
        df["settled_yes"].unique())
    chk("y_equals_settled_yes", bool(np.all(df["y"].astype(int) == df["settled_yes"].astype(int))), "")
    chk("ask_bounds", float(df["ask"].min()) >= 0.02 - 1e-9 and float(df["ask"].max()) <= 0.99 + 1e-9,
        (df["ask"].min(), df["ask"].max()))
    chk("model_bounds", float(df["model_p"].min()) >= 0.01 - 1e-9 and float(df["model_p"].max()) <= 0.99 + 1e-9,
        (df["model_p"].min(), df["model_p"].max()))
    chk("model_p_band_080_099_settled_64", int(((df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)).sum()) == 64,
        int(((df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)).sum()))
    chk("model_p_band_080_099_raw_69", int(((raw["model_p"] >= 0.80) & (raw["model_p"] <= 0.99)).sum()) == 69,
        int(((raw["model_p"] >= 0.80) & (raw["model_p"] <= 0.99)).sum()))
    chk("model_p_ge_090_settled_47", int((df["model_p"] >= 0.90).sum()) == 47,
        int((df["model_p"] >= 0.90).sum()))
    chk("model_p_ge_095_settled_31", int((df["model_p"] >= 0.95).sum()) == 31,
        int((df["model_p"] >= 0.95).sum()))
    # settlement arithmetic: prop/spread/total YES iff stat_value > line
    sub = df[df["market"].isin(["player_points", "player_rebounds", "player_assists",
                                "player_threes", "spread", "total"])]
    chk("settle_gt_line_rule", bool(np.all((sub["stat_value"].astype(float) > sub["line"].astype(float)).astype(int)
                                           == sub["settled_yes"].astype(int))), len(sub))

    # --- extraction meta / settlement validation ---
    chk("meta_counts", emeta["yes_side_candidates"] == 1308 and emeta["settled_binary_legs"] == 1123
        and emeta["excluded_legs"] == 185 and emeta["games"] == 23
        and emeta["dec27_unique_tickers"] == 3854 and emeta["quote_files_scanned"] == 572, emeta)
    chk("meta_excluded_reasons", emeta["excluded_reasons"] == {
        "no_final_boxscore:no_grading_file": 101, "missing_score": 46,
        "player_absent_from_boxscore_nonbinary_DNP_scalar": 36,
        "ambiguous_or_dnp_flag_or_empty_stats": 2}, emeta["excluded_reasons"])
    chk("meta_exclusion_no_overlap", emeta["exclusion_dec27_tickers"] == 1578
        and emeta["r576_tickers"] == 1578, (emeta["exclusion_dec27_tickers"], emeta["r576_tickers"]))
    chk("meta_validation_r576", emeta["validation_r576_nba_props"]["matches"] == 1349
        and emeta["validation_r576_nba_props"]["mismatches"] == 0, emeta["validation_r576_nba_props"])
    chk("meta_validation_r555", emeta["validation_r555_nfl"]["matches"] == 124
        and emeta["validation_r555_nfl"]["mismatches"] == 0, emeta["validation_r555_nfl"])

    # --- arithmetic from legs vs result.json ---
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    mp = df["model_p"].to_numpy(float)
    ov = res["overall"]["pooled"]
    chk("meta_counts_match", meta["dedup_yes_candidates"] == 1308 and meta["settled_binary_legs"] == 1123
        and meta["games"] == 23 and meta["dates"] == ["2026-12-27"], meta)
    chk("overall_n", ov["n"] == 1123)
    chk("overall_hit", abs(ov["hit"] - float(y.mean())) < 1e-6, (ov["hit"], y.mean()))
    chk("overall_mean_ask", abs(ov["mean_ask"] - float(ask.mean())) < 1e-6, (ov["mean_ask"], ask.mean()))
    chk("overall_mean_model", abs(ov["mean_p_model"] - float(mp.mean())) < 1e-6,
        (ov["mean_p_model"], mp.mean()))
    chk("overall_brier_model", abs(ov["brier_model"] - float(np.mean((mp - y) ** 2))) < 1e-6,
        (ov["brier_model"], float(np.mean((mp - y) ** 2))))
    ll = float(-np.mean(y * np.log(np.clip(mp, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(mp, 1e-6, 1 - 1e-6))))
    chk("overall_ll_model", abs(ov["ll_model"] - ll) < 1e-6, (ov["ll_model"], ll))
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_roi_ceil", abs(ov["roi_kalshi_ceil"] - roi) < 1e-6, (ov["roi_kalshi_ceil"], roi))
    for sp in ("nba", "nfl", "nhl"):
        hit_sp = df[df["sport"] == sp]["y"].astype(float).mean()
        chk(f"{sp}_hit", abs(res["overall"][sp]["hit"] - hit_sp) < 1e-6,
            (res["overall"][sp]["hit"], hit_sp))
    chk("by_sport_market_sum", sum(v["n"] for v in res["by_sport_market"].values()) == 1123)
    chk("band_sum", sum(v["n"] for v in res["by_model_p_band"].values()) == 1123)

    # --- registered looks recomputed from legs CSV ---
    looks = {x["look"]: x for x in res["registered_looks"]}
    band = df[(df["model_p"] >= 0.80) & (df["model_p"] <= 0.99)]
    p_pf = np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(pm, sport=sp, ask=ak)
                     for pm, sp, ak in zip(band["model_p"], band["sport"], band["ask"])], float)
    d188 = (band["y"].to_numpy() - p_pf) ** 2 - (band["y"].to_numpy() - band["model_p"].to_numpy()) ** 2
    ci1, p1 = cluster_boot(d188, band["game_id"].tolist())
    l1 = looks["fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("look1_n_64", len(band) == 64 == l1["n"], len(band))
    chk("look1_effect", abs(l1["effect"] - float(d188.mean())) < 1e-6, (l1["effect"], float(d188.mean())))
    chk("look1_ci", l1["ci"] == ci1, (l1["ci"], ci1))
    chk("look1_ci_crosses_zero", l1["ci"][0] < 0 < l1["ci"][1], l1["ci"])
    chk("look1_raw_p", abs(l1["raw_p"] - p1) < 1e-6, (l1["raw_p"], p1))

    nba = df[df["sport"] == "nba"]
    p029_nba = sf.fbq029_shadow_calibrate(nba["model_p"].to_numpy(float), sport="nba", mode="joint")
    d029_nba = (nba["y"].to_numpy() - p029_nba) ** 2 - (nba["y"].to_numpy() - nba["model_p"].to_numpy()) ** 2
    ci2, p2 = cluster_boot(d029_nba, nba["game_id"].tolist())
    l2 = looks["fbq029_nba_all_dBrier_vs_model"]
    chk("look2_n_686", len(nba) == 686 == l2["n"], len(nba))
    chk("look2_effect", abs(l2["effect"] - float(d029_nba.mean())) < 1e-6,
        (l2["effect"], float(d029_nba.mean())))
    chk("look2_ci", l2["ci"] == ci2, (l2["ci"], ci2))
    chk("look2_ci_above_zero_worse", l2["ci"][0] > 0 and l2["effect"] > 0, (l2["ci"], l2["effect"]))
    chk("look2_raw_p", abs(l2["raw_p"] - p2) < 1e-6, (l2["raw_p"], p2))

    nhl = df[df["sport"] == "nhl"]
    p029_nhl = sf.fbq029_shadow_calibrate(nhl["model_p"].to_numpy(float), sport="nhl", mode="joint")
    d029_nhl = (nhl["y"].to_numpy() - p029_nhl) ** 2 - (nhl["y"].to_numpy() - nhl["model_p"].to_numpy()) ** 2
    l3 = looks["fbq029_nhl_all_dBrier_vs_model"]
    chk("look3_n_70", len(nhl) == 70 == l3["n"], len(nhl))
    chk("look3_effect", abs(l3["effect"] - float(d029_nhl.mean())) < 1e-6,
        (l3["effect"], float(d029_nhl.mean())))
    chk("look3_ci_undefined_3_clusters", nhl["game_id"].nunique() == 3 and l3["ci"] is None and l3["raw_p"] is None,
        (nhl["game_id"].nunique(), l3["ci"]))
    adj = holm([l1["raw_p"], l2["raw_p"], l3["raw_p"]])
    chk("holm_matches", all(abs(a - looks[k]["holm_p"]) < 1e-6 for a, k in zip(
        adj, ["fbq188_pooled_p080_099_dBrier_vs_model", "fbq029_nba_all_dBrier_vs_model",
              "fbq029_nhl_all_dBrier_vs_model"])), adj)
    chk("holm_look2_significant_harm", looks["fbq029_nba_all_dBrier_vs_model"]["holm_p"] < 0.05
        and looks["fbq029_nba_all_dBrier_vs_model"]["effect"] > 0,
        looks["fbq029_nba_all_dBrier_vs_model"]["holm_p"])
    chk("look1_holm_null", looks["fbq188_pooled_p080_099_dBrier_vs_model"]["holm_p"] > 0.05,
        looks["fbq188_pooled_p080_099_dBrier_vs_model"]["holm_p"])
    chk("look3_holm_null", looks["fbq029_nhl_all_dBrier_vs_model"]["holm_p"] == 1.0)

    # --- descriptive blocks ---
    chk("gh010_ncaab_zero_rows", res["gh010_dec2026_ncaab_real_ask"] == {})
    gh = res["gh008_dec2026_real_ask"]["ast_reb_pooled"]
    chk("gh008_p095_all_24", gh["p_0.95_1.00"]["all"]["n"] == 24, gh["p_0.95_1.00"]["all"]["n"])
    chk("gh008_gated_ceil_2_cont_3",
        gh["p_0.95_1.00"]["gated_ceil"]["n"] == 2 and gh["p_0.95_1.00"]["gated_cont"]["n"] == 3,
        gh["p_0.95_1.00"])
    chk("gh008_p090_095_all_3", gh["p_0.90_0.95"]["all"]["n"] == 3, gh["p_0.90_0.95"]["all"]["n"])
    chk("gh008_gated_equals_model", all(
        v["gated_ceil"].get("dBrier_vs_model", 0.0) == 0.0
        and v["gated_cont"].get("dBrier_vs_model", 0.0) == 0.0
        for v in res["gh008_dec2026_real_ask"]["ast_reb_pooled"].values()), "")
    chk("fbq048_pseudo", res["fbq048_dec2026_copula"]["K=5"]["n_pseudo_tickets"] == 40
        and res["fbq048_dec2026_copula"]["K=10"]["n_pseudo_tickets"] == 40)
    chk("fbq190_pairs_99", res["fbq190_dec2026_nba_cores"]["nba_pts_tpm_OO"]["n_pairs"] == 99,
        res["fbq190_dec2026_nba_cores"]["nba_pts_tpm_OO"]["n_pairs"])
    chk("fbq197_kept_29_abstained_0",
        res["fbq197_dec2026_va_width_gate"]["kept"]["n"] == 29
        and res["fbq197_dec2026_va_width_gate"]["abstained"]["n"] == 0)
    v = res["fbq191_dec2026_adverse_selection_veto"]
    chk("fbq191_counts", v["pooled"]["n_kept"] == 849 and v["pooled"]["n_vetoed"] == 274
        and v["nba"]["n_kept"] == 636 and v["nba"]["n_vetoed"] == 50
        and v["nhl"]["n_kept"] == 69 and v["nhl"]["n_vetoed"] == 1
        and v["nfl"]["n_kept"] == 144 and v["nfl"]["n_vetoed"] == 223,
        {k: (v[k]["n_kept"], v[k]["n_vetoed"]) for k in ("pooled", "nba", "nhl", "nfl")})
    # descriptive NFL served-model table (not a registered look)
    nfl_total = df[(df["sport"] == "nfl") & (df["market"] == "total")]
    chk("nfl_total_desc_n_152_hit", len(nfl_total) == 152
        and abs(res["by_sport_market"]["nfl|total"]["hit"] - float(nfl_total["y"].mean())) < 1e-6)
    chk("nfl_spread_desc_n_199", res["by_sport_market"]["nfl|spread"]["n"] == 199)
    # descriptive FBQ-029 NFL block
    p029_nfl = sf.fbq029_shadow_calibrate(df[df["sport"] == "nfl"]["model_p"].to_numpy(float),
                                          sport="nfl", mode="joint")
    nfl = df[df["sport"] == "nfl"]
    d029_nfl = (nfl["y"].to_numpy() - p029_nfl) ** 2 - (nfl["y"].to_numpy() - nfl["model_p"].to_numpy()) ** 2
    chk("fbq029_nfl_desc_effect", abs(res["fbq029_dec2026_real_ask"]["nfl"]["dBrier_vs_model"] - float(d029_nfl.mean())) < 1e-6,
        (res["fbq029_dec2026_real_ask"]["nfl"]["dBrier_vs_model"], float(d029_nfl.mean())))
    chk("gh008_zero_refit_flag", res["zero_refit_on_dec2026"] is True)
    chk("gh008_train_rows", res["gh008_fit_meta"]["train_rows_total"] == 223073,
        res["gh008_fit_meta"]["train_rows_total"])
    chk("exposed_prospective_heldout_promotions",
        res["exposed_n"] == 1123 and res["prospective_n"] == 0
        and res["held_out_oos"] == 0 and res["clock_snapshots"] == 0 and res["promotions"] == 0,
        (res["exposed_n"], res["prospective_n"], res["held_out_oos"], res["promotions"]))

    # --- ledger rows ---
    if CLOUD:
        snap = (IN / "ledger_rows_577.json").read_text().splitlines()
        new_rows = [json.loads(L) for L in snap if L.strip()]
    else:
        rows = [json.loads(L) for L in open(LEDGER) if L.strip()]
        new_rows = [r for r in rows if r["sample_id"] == SAMPLE_ID]
    chk("ledger_new_3", len(new_rows) == 3, len(new_rows))
    chk("ledger_round_577", all(r["round"] == "577" for r in new_rows),
        [r["round"] for r in new_rows])
    chk("ledger_variants", sorted(r["variant"] for r in new_rows) == sorted(looks.keys()),
        [r["variant"] for r in new_rows])
    chk("ledger_values_match", all(
        ((r["effect"] is None and looks[r["variant"]]["ci"] is None)
         or (abs(r["effect"] - looks[r["variant"]]["effect"]) < 1e-12
             and abs(r["ci"][0] - looks[r["variant"]]["ci"][0]) < 1e-12
             and abs(r["ci"][1] - looks[r["variant"]]["ci"][1]) < 1e-12))
        and r["n"] == looks[r["variant"]]["n"] for r in new_rows), "")

    n_pass = sum(c["pass"] for c in checks)
    summary = {
        "checks_total": len(checks),
        "checks_pass": int(n_pass),
        "checks_fail": int(len(checks) - n_pass),
        "failed": [c for c in checks if not c["pass"]],
    }
    (OUT / "verification.json").write_text(json.dumps({"summary": summary, "checks": checks}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    assert n_pass == len(checks), "verification failed"
    print(f"ALL {len(checks)} VERIFICATION CHECKS PASS")


if __name__ == "__main__":
    main()
