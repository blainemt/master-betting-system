#!/usr/bin/env python3
"""Round 596 independent verification (off-box on Agent37).

Re-checks from the saved cohort CSV + extraction meta + result.json + ledger
rows: cohort counts, settlement validation totals, model/ask ranges,
registered look effects/CIs/raw p/Holm, rule arithmetic re-implemented
independently (not via shadow_fixes for the shadow formulas), descriptive
metrics, and ledger rows.
"""
from __future__ import annotations

import collections
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shadow_fixes as sf  # noqa: E402

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(HERE)))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE)))
SAMPLE_ID = "shadow_fixes_post_dec28_tracker_qtl_ncaab_residual_nonchalk_yes_2026"
SEED = 20261306
DRAWS = 2000
checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    if not cond:
        print("FAIL", name, detail)


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def ll(y, p):
    pc = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def cluster_map(games):
    m = collections.defaultdict(list)
    for i, g in enumerate(games):
        m[str(g)].append(i)
    return m


def boot_ci(vals, games, draws=DRAWS, seed=SEED):
    n = len(vals)
    km = cluster_map(games)
    keys = list(km.keys())
    k = len(keys)
    if n < 5 or k < 5:
        return None
    c_sum = np.array([float(np.sum(np.asarray(vals)[km[g]])) for g in keys])
    c_n = np.array([float(len(km[g])) for g in keys])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(draws, k))
    stats = c_sum[idx].sum(axis=1) / c_n[idx].sum(axis=1)
    lo, hi = np.quantile(stats, [0.025, 0.975])
    return [round(float(lo), 6), round(float(hi), 6)]


def boot_p(vals, games, draws=DRAWS, seed=SEED):
    n = len(vals)
    km = cluster_map(games)
    keys = list(km.keys())
    k = len(keys)
    if n < 5 or k < 5:
        return None
    c_sum = np.array([float(np.sum(np.asarray(vals)[km[g]])) for g in keys])
    c_n = np.array([float(len(km[g])) for g in keys])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(draws, k))
    boot = c_sum[idx].sum(axis=1) / c_n[idx].sum(axis=1)
    eff = float(np.mean(vals))
    sd = float(np.std(boot, ddof=1))
    if sd == 0:
        return 0.0 if eff != 0 else 1.0
    return float(math.erfc(abs(eff) / sd / math.sqrt(2.0)))


def boot_roi_ci(pnl, cost, games, draws=DRAWS, seed=SEED):
    n = len(pnl)
    km = cluster_map(games)
    keys = list(km.keys())
    k = len(keys)
    if n < 5 or k < 5:
        return None
    c_num = np.array([float(np.sum(np.asarray(pnl)[km[g]])) for g in keys])
    c_den = np.array([float(np.sum(np.asarray(cost)[km[g]])) for g in keys])
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(draws, k))
    bn = c_num[idx].sum(axis=1)
    bd = c_den[idx].sum(axis=1)
    stats = bn / bd
    lo, hi = np.quantile(stats, [0.025, 0.975])
    return [round(float(lo), 6), round(float(hi), 6)]


def holm(ps):
    ps = [1.0 if p is None else float(p) for p in ps]
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    adj = [1.0] * m
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * ps[i]))
        adj[i] = run
    return adj


def main():
    raw = pd.read_csv(IN_DIR / "legs_dec28_ncaab_residual_nonchalk_yes.csv")
    meta = json.load(open(IN_DIR / "extract_596_meta.json"))
    res = json.load(open(IN_DIR / "result.json"))
    ledger = json.load(open(IN_DIR / "ledger_rows_596.json"))

    # --- cohort checks ---
    chk("raw_rows_27", len(raw) == 27, len(raw))
    chk("raw_matched_all", int(raw["matched"].sum()) == 27)
    chk("raw_y_notnull", raw["y"].notna().all())
    chk("source_counts",
        raw["source"].value_counts().to_dict() == {"ft_results_residual": 17,
                                                   "r589_qtl_excluded_now_final": 10},
        raw["source"].value_counts().to_dict())
    chk("market_counts",
        raw["market"].value_counts().to_dict() == {"total": 20, "spread": 6, "moneyline": 1},
        raw["market"].value_counts().to_dict())
    chk("side_counts", raw["side"].value_counts().to_dict() == {"yes": 23, "no": 4})
    chk("games_5", raw["game_id"].astype(str).nunique() == 5)
    chk("date_one", raw["date"].astype(str).unique().tolist() == ["2026-12-28"])
    chk("y_ones_12", int(raw["y"].sum()) == 12, int(raw["y"].sum()))
    chk("y_mean_0.444444", abs(float(raw["y"].mean()) - 0.444444) < 1e-6)
    chk("ask_min_0.01", abs(float(raw["ask"].min()) - 0.01) < 1e-9)
    chk("ask_max_0.85", abs(float(raw["ask"].max()) - 0.85) < 1e-9)
    chk("model_p_min_0.01", abs(float(raw["model_p"].min()) - 0.01) < 1e-9)
    chk("model_p_max_0.9476", abs(float(raw["model_p"].max()) - 0.9476) < 1e-6)
    chk("qtl_side_all_yes",
        list(raw.loc[raw["source"] == "r589_qtl_excluded_now_final", "side"].unique()) == ["yes"])

    # --- meta checks ---
    chk("meta_qtl_yes_523", meta["qtl_eligible_yes_tickers_dec28_ncaab"] == 523, meta["qtl_eligible_yes_tickers_dec28_ncaab"])
    chk("meta_union_12374", meta["prior_scored_union_tickers"] == 12374, meta["prior_scored_union_tickers"])
    chk("meta_snapshots_609", meta["qtl_snapshots_scanned"] == 609, meta["qtl_snapshots_scanned"])
    chk("meta_ft_results_1109", meta["ft_results_dec28_tickers"] == 1109)
    chk("meta_source_a_10", meta["source_a_candidates_nonchalk"] == 10)
    chk("meta_source_b_17", meta["source_b_finalized_nonchalk_ncaab"] == 17)
    chk("meta_settled_27", meta["settled_binary_legs"] == 27)
    chk("meta_excluded_0", meta["excluded_rows"] == 0)
    vq = meta["settlement_validation_qtl_mapper"]
    chk("val_r589_182_0_mismatch", vq["r589_qtl_2026-12-28"]["settleable"] == 182
        and vq["r589_qtl_2026-12-28"]["mismatches"] == 0)
    chk("val_r591_309_0_mismatch", vq["r591_qtl_2026-12-28"]["settleable"] == 309
        and vq["r591_qtl_2026-12-28"]["mismatches"] == 0)
    vo = meta["settlement_validation_official_results"]
    chk("val_off_r591_309_0_mismatch", vo["r591_ncaab_2026-12-28"]["in_official_results"] == 309
        and vo["r591_ncaab_2026-12-28"]["mismatches"] == 0)
    chk("val_off_r592_709_0_mismatch", vo["r592_nba_nhl_2026-12-28"]["in_official_results"] == 709
        and vo["r592_nba_nhl_2026-12-28"]["mismatches"] == 0)
    chk("r589_settled_in_official_0", meta["r589_settled_tickers_in_official_results"] == 0)

    # --- data meta in result ---
    dm = res["data_meta"]
    chk("res_n_27", dm["settled_binary_legs"] == 27)
    chk("res_games_5", dm["games"] == 5)
    chk("res_seed_20261306", res["bootstrap_seed"] == 20261306)
    chk("res_sample_id", res["sample_id"] == SAMPLE_ID)
    chk("res_exposed_n_27", res["exposed_n"] == 27)
    chk("res_prospective_0", res["prospective_n"] == 0)
    chk("res_heldout_0", res["held_out_oos"] == 0)
    chk("res_promotions_0", res["promotions"] == 0)

    # --- arrays ---
    y = raw["y"].to_numpy(float)
    ask = raw["ask"].to_numpy(float)
    pm = raw["model_p"].to_numpy(float)
    gid = raw["game_id"].astype(str).tolist()
    mk = raw["market"].astype(str).str.lower().tolist()

    # --- Look 1: GH-010 NCAAB zero-refit shadow (per-market prior-fit + 0.25 ask blend) ---
    params = {"moneyline": (0.72, -0.04), "spread": (0.74, -0.05), "total": (0.70, -0.06)}
    p1 = np.empty(len(pm))
    for i in range(len(pm)):
        a, b = params[mk[i]]
        z = a * float(logit(pm[i])) + b
        z = 0.75 * z + 0.25 * float(logit(ask[i]))
        p1[i] = min(max(float(sigmoid(z)), 1e-6), 1 - 1e-6)
    g1 = res["gh010_ncaab_real_ask"]["all"]
    chk("gh010_mean_shadow_0.610255", abs(float(np.mean(p1)) - 0.610255) < 1e-5, float(np.mean(p1)))
    chk("gh010_brier_shadow_0.253943", abs(brier(y, p1) - 0.253943) < 1e-6, brier(y, p1))
    chk("gh010_brier_model_0.30614", abs(brier(y, pm) - 0.30614) < 1e-6, brier(y, pm))
    db1 = (y - p1) ** 2 - (y - pm) ** 2
    chk("gh010_dBrier_-0.052197", abs(float(np.mean(db1)) - (-0.052197)) < 1e-6, float(np.mean(db1)))
    chk("gh010_dBrier_matches", abs(float(np.mean(db1)) - g1["dBrier_vs_model"]) < 1e-6)
    ci1 = boot_ci(db1, gid)
    chk("gh010_ci_matches", ci1 == g1["dBrier_game_ci"], f"{ci1} vs {g1['dBrier_game_ci']}")
    chk("gh010_ci_crosses_0", ci1[0] < 0 < ci1[1], ci1)
    pv1 = boot_p(db1, gid)
    chk("gh010_raw_p_matches", abs(pv1 - g1["_dBrier_p"]) < 1e-9)
    chk("gh010_matches_sf_fn", float(np.max(np.abs(
        p1 - np.array([sf.gh010_ncaab_zero_refit_shadow(p, market=m, ask=a)
                       for p, m, a in zip(pm, mk, ask)])))) < 1e-12)
    chk("gh010_look_name", res["registered_looks"][0]["look"] == "gh010_ncaab_all_dBrier_vs_model")
    chk("gh010_look_n_27", res["registered_looks"][0]["n"] == 27)
    chk("gh010_look_effect", res["registered_looks"][0]["effect"] == g1["dBrier_vs_model"])
    chk("gh010_band_p_ge_080_n_11", res["gh010_ncaab_real_ask"]["p>=0.80"]["n"] == 11)
    chk("gh010_band_p_ge_090_n_3", res["gh010_ncaab_real_ask"]["p>=0.90"]["n"] == 3)
    chk("gh010_band_p_le_050_n_4", res["gh010_ncaab_real_ask"]["p<=0.50"]["n"] == 4)

    # --- Look 2: FBQ-029 NCAAB Platt slope 0.72 / intercept 0.00 ---
    p2 = np.clip(sigmoid(0.72 * logit(pm) + 0.00), 1e-6, 1 - 1e-6)
    g2 = res["fbq029_real_ask"]["ncaab"]
    chk("fbq029_mean_shadow_0.656231", abs(float(np.mean(p2)) - 0.656231) < 1e-5, float(np.mean(p2)))
    chk("fbq029_brier_shadow_0.281896", abs(brier(y, p2) - 0.281896) < 1e-6, brier(y, p2))
    db2 = (y - p2) ** 2 - (y - pm) ** 2
    chk("fbq029_dBrier_-0.024244", abs(float(np.mean(db2)) - (-0.024244)) < 1e-6, float(np.mean(db2)))
    chk("fbq029_dBrier_matches", abs(float(np.mean(db2)) - g2["dBrier_vs_model"]) < 1e-6)
    ci2 = boot_ci(db2, gid)
    chk("fbq029_ci_matches", ci2 == g2["dBrier_game_ci"], f"{ci2} vs {g2['dBrier_game_ci']}")
    chk("fbq029_ci_crosses_0", ci2[0] < 0 < ci2[1], ci2)
    pv2 = boot_p(db2, gid)
    chk("fbq029_raw_p_matches", abs(pv2 - g2["_dBrier_p"]) < 1e-9)
    chk("fbq029_look_name", res["registered_looks"][1]["look"] == "fbq029_ncaab_all_dBrier_vs_model")
    chk("fbq029_look_n_27", res["registered_looks"][1]["n"] == 27)
    chk("fbq029_matches_sf_fn", float(np.max(np.abs(
        p2 - sf.fbq029_shadow_calibrate(pm, sport="ncaab", mode="joint")))) < 1e-12)

    # --- Look 3: FBQ-188/202 prior-fit transfer 80-99% band (ncaab 0.72,-0.05,0.79) ---
    sel3 = (pm >= 0.80) & (pm <= 0.99)
    p3 = np.empty(int(sel3.sum()))
    j = 0
    for i in np.where(sel3)[0]:
        z = 0.72 * float(logit(pm[i])) - 0.05
        z = 0.80 * z + 0.20 * float(logit(ask[i]))
        p_pf = min(max(float(sigmoid(z)), 1e-6), 1 - 1e-6)
        p3[j] = min(max(0.79 * p_pf + 0.21 * pm[i], 1e-6), 1 - 1e-6)
        j += 1
    g3 = res["fbq188_fbq202_real_ask"]["pooled"]
    chk("fbq188_n_11", int(sel3.sum()) == 11 and g3["n"] == 11, int(sel3.sum()))
    chk("fbq188_games_2", g3["games"] == 2, g3["games"])
    chk("fbq188_mean_shadow_0.780694", abs(float(np.mean(p3)) - 0.780694) < 1e-5, float(np.mean(p3)))
    chk("fbq188_brier_shadow_0.320212", abs(brier(y[sel3], p3) - 0.320212) < 1e-6, brier(y[sel3], p3))
    chk("fbq188_brier_model_0.367858", abs(brier(y[sel3], pm[sel3]) - 0.367858) < 1e-6)
    db3 = (y[sel3] - p3) ** 2 - (y[sel3] - pm[sel3]) ** 2
    chk("fbq188_dBrier_-0.047647", abs(float(np.mean(db3)) - (-0.047647)) < 1e-6, float(np.mean(db3)))
    chk("fbq188_dBrier_matches", abs(float(np.mean(db3)) - g3["dBrier_vs_model"]) < 1e-6)
    chk("fbq188_ci_undefined", g3["dBrier_game_ci"] is None and boot_ci(db3, [gid[i] for i in np.where(sel3)[0]]) is None)
    chk("fbq188_look_name", res["registered_looks"][2]["look"] == "fbq188_pooled_p080_099_dBrier_vs_model")
    chk("fbq188_look_n_11", res["registered_looks"][2]["n"] == 11)

    # --- Holm / winner ---
    raw_ps = [x["raw_p"] for x in res["registered_looks"]]
    adj = holm(raw_ps)
    for x, a in zip(res["registered_looks"], adj):
        chk(f"holm_matches_{x['look']}", abs((a if a is not None else 1.0) - x["holm_p"]) < 1e-5,
            (a, x["holm_p"]))
    chk("holm_p_0.759118", abs(res["registered_looks"][0]["holm_p"] - 0.759118) < 1e-6)
    chk("holm_p2_0.759118", abs(res["registered_looks"][1]["holm_p"] - 0.759118) < 1e-6)
    chk("holm_p3_1.0", res["registered_looks"][2]["holm_p"] == 1.0)
    chk("no_confirmed_winner", all(not x["confirmed_shadow_fix_winner"] for x in res["registered_looks"]))

    # --- overall descriptive ---
    ov = res["overall"]["ncaab"]
    chk("overall_n_27", ov["n"] == 27 and ov["games"] == 5 and ov["dates"] == 1)
    chk("overall_hit_0.444444", abs(ov["hit"] - 0.444444) < 1e-6)
    chk("overall_mean_ask_0.498519", abs(ov["mean_ask"] - 0.498519) < 1e-6)
    chk("overall_mean_model_0.70086", abs(ov["mean_p_model"] - 0.70086) < 1e-5)
    chk("overall_brier_model_0.30614", abs(ov["brier_model"] - 0.30614) < 1e-6)
    chk("overall_brier_ask_0.225133", abs(ov["brier_ask"] - 0.225133) < 1e-6)
    chk("overall_ll_model_0.872651", abs(ov["ll_model"] - 0.872651) < 1e-6)
    chk("overall_ll_ask_0.637038", abs(ov["ll_ask"] - 0.637038) < 1e-6)
    chk("overall_dBrier_model_minus_ask_0.081006",
        abs(ov["dBrier_model_minus_ask"] - 0.081006) < 1e-6, ov["dBrier_model_minus_ask"])
    chk("overall_dBrier_recomputed",
        abs((brier(y, pm) - brier(y, ask)) - ov["dBrier_model_minus_ask"]) < 1e-6)
    chk("overall_roi_ceil_-0.141631", abs(ov["roi_kalshi_ceil"] - (-0.141631)) < 1e-5, ov["roi_kalshi_ceil"])
    chk("overall_roi_cont_-0.134929", abs(ov["roi_continuous"] - (-0.134929)) < 1e-5, ov["roi_continuous"])
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi_re = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_roi_recomputed", abs(roi_re - ov["roi_kalshi_ceil"]) < 1e-5, roi_re)
    roi_ci = boot_roi_ci(y - ask - fee, ask + fee, gid)
    chk("overall_roi_ci_matches", roi_ci == ov["roi_kalshi_ceil_game_ci"], f"{roi_ci} vs {ov['roi_kalshi_ceil_game_ci']}")
    pv_o = boot_p((y - pm) ** 2 - (y - ask) ** 2, gid)
    chk("overall_dBrier_vs_ask_raw_p", abs(pv_o - ov["dBrier_model_minus_ask_raw_p"]) < 1e-9)

    # --- by source / market / bands ---
    bs = res["by_source"]
    chk("by_source_ns", bs["ft_results_residual"]["n"] == 17 and bs["r589_qtl_excluded_now_final"]["n"] == 10)
    chk("by_source_games", bs["ft_results_residual"]["games"] == 2 and bs["r589_qtl_excluded_now_final"]["games"] == 3)
    chk("by_source_hits", abs(bs["ft_results_residual"]["hit"] - 0.588235) < 1e-6
        and abs(bs["r589_qtl_excluded_now_final"]["hit"] - 0.2) < 1e-6)
    chk("by_source_dBrier_positive_both",
        bs["ft_results_residual"]["dBrier_model_minus_ask"] > 0
        and bs["r589_qtl_excluded_now_final"]["dBrier_model_minus_ask"] > 0)
    bm = res["by_sport_market"]
    chk("market_moneyline_hit_0.0", abs(bm["ncaab|moneyline"]["hit"] - 0.0) < 1e-6)
    chk("market_spread_hit_1.0", abs(bm["ncaab|spread"]["hit"] - 1.0) < 1e-6)
    chk("market_total_hit_0.3", abs(bm["ncaab|total"]["hit"] - 0.3) < 1e-6)
    chk("market_total_dBrier_0.112", abs(bm["ncaab|total"]["dBrier_model_minus_ask"] - 0.112) < 1e-6)
    chk("market_spread_dBrier_-0.008806",
        abs(bm["ncaab|spread"]["dBrier_model_minus_ask"] - (-0.008806)) < 1e-6)
    band_n = sum(res["by_model_p_band"][k]["n"] for k in res["by_model_p_band"])
    chk("bands_sum_27", band_n == 27, band_n)
    chk("band_p_le_050_n_4", res["by_model_p_band"]["p<=0.50"]["n"] == 4)
    chk("band_050_080_n_12", res["by_model_p_band"]["0.50<p<=0.80"]["n"] == 12)
    chk("band_080_090_n_8", res["by_model_p_band"]["0.80<p<=0.90"]["n"] == 8)
    chk("band_p_gt_090_n_3", res["by_model_p_band"]["p>0.90"]["n"] == 3)

    # --- FBQ-191 descriptive ---
    f191 = res["fbq191_adverse_selection_veto"]
    chk("fbq191_total_27", f191["n_total"] == 27)
    chk("fbq191_kept_plus_vetoed_27", f191["n_kept"] + f191["n_vetoed"] == 27,
        (f191["n_kept"], f191["n_vetoed"]))
    chk("fbq191_kept_6_vetoed_21", f191["n_kept"] == 6 and f191["n_vetoed"] == 21)
    chk("fbq191_kept_hit_0.333333", abs(f191["kept"]["hit"] - 0.333333) < 1e-6)
    chk("fbq191_vetoed_hit_0.47619", abs(f191["vetoed"]["hit"] - 0.47619) < 1e-6)

    # --- ledger rows ---
    chk("ledger_rows_3", len(ledger) == 3, len(ledger))
    chk("ledger_sample_id_all", all(r["sample_id"] == SAMPLE_ID for r in ledger))
    chk("ledger_round_all_596", all(str(r["round"]) == "596" for r in ledger))
    want = ["gh010_ncaab_all_dBrier_vs_model", "fbq029_ncaab_all_dBrier_vs_model",
            "fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("ledger_variant_names", [r["variant"] for r in ledger] == want, [r["variant"] for r in ledger])
    chk("ledger_effects_match",
        abs(ledger[0]["effect"] - (-0.052197)) < 1e-6 and abs(ledger[1]["effect"] - (-0.024244)) < 1e-6
        and ledger[2]["effect"] is None)
    chk("ledger_cis_match",
        ledger[0]["ci"] == [-0.131787, 0.035127] and ledger[1]["ci"] == [-0.063572, 0.017836]
        and ledger[2]["ci"] is None)
    chk("ledger_ns", [r["n"] for r in ledger] == [27, 27, 11], [r["n"] for r in ledger])

    n_pass = sum(1 for c in checks if c["pass"])
    summary = {"checks_total": len(checks), "checks_passed": n_pass,
               "all_passed": n_pass == len(checks), "checks": checks}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "verification.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"{n_pass}/{len(checks)} checks PASS")
    if n_pass != len(checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
