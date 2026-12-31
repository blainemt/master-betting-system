#!/usr/bin/env python3
"""Round 606 independent verification (off-box on Agent37).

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
SAMPLE_ID = "shadow_fixes_post_dec29_trackeronly_ncaab_gamelines_yes_2026"
SEED = 20261308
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
    raw = pd.read_csv(IN_DIR / "legs_dec29_trackeronly_ncaab_gamelines.csv")
    meta = json.load(open(IN_DIR / "extract_606_meta.json"))
    res = json.load(open(IN_DIR / "result.json"))
    ledger = json.load(open(IN_DIR / "ledger_rows_606.json"))

    rawm = raw[raw["matched"] == 1].copy()

    # --- cohort checks ---
    chk("raw_rows_122", len(raw) == 122, len(raw))
    chk("raw_matched_122", int(raw["matched"].sum()) == 122, int(raw["matched"].sum()))
    chk("raw_matched_all_y", rawm["y"].notna().all())
    chk("excluded_0", len(raw) - len(rawm) == 0, len(raw) - len(rawm))
    chk("source_counts", rawm["source"].value_counts().to_dict() == {"tracker_log_only": 122},
        rawm["source"].value_counts().to_dict())
    chk("market_counts", rawm["market"].value_counts().to_dict() ==
        {"total": 78, "spread": 41, "moneyline": 3}, rawm["market"].value_counts().to_dict())
    chk("side_counts", rawm["side"].value_counts().to_dict() == {"yes": 80, "no": 42},
        rawm["side"].value_counts().to_dict())
    chk("side_market_counts",
        {f"{k[0]}|{k[1]}": int(v) for k, v in rawm.groupby(["market", "side"]).size().items()} ==
        {"moneyline|yes": 3, "spread|no": 24, "spread|yes": 17, "total|no": 18, "total|yes": 60})
    chk("games_16", rawm["game_id"].astype(str).nunique() == 16)
    chk("date_one", rawm["date"].astype(str).unique().tolist() == ["2026-12-29"])
    chk("y_ones_107", int(rawm["y"].sum()) == 107, int(rawm["y"].sum()))
    chk("y_mean_0.877049", abs(float(rawm["y"].mean()) - 0.877049) < 1e-6)
    chk("ask_min_0.38", abs(float(rawm["ask"].min()) - 0.38) < 1e-9)
    chk("ask_max_0.99", abs(float(rawm["ask"].max()) - 0.99) < 1e-9)
    chk("model_p_min_0.701", abs(float(rawm["model_p"].min()) - 0.701) < 1e-9)
    chk("model_p_max_0.9993", abs(float(rawm["model_p"].max()) - 0.9993) < 1e-9)
    chk("model_sources",
        rawm["model_source"].astype(str).unique().tolist() == ["ncaab_shadow:cbb_track_travel_v1_2026-11-30"])
    chk("model_versions",
        rawm["model_version"].astype(str).unique().tolist() == ["cbb_track_travel_v1_2026-11-30@b7605f8c"])
    chk("all_logged_before_tip",
        (pd.to_datetime(rawm["logged_at"], utc=True) < pd.to_datetime(rawm["tip"], utc=True)).all())
    chk("all_model_generated_before_tip",
        (pd.to_datetime(rawm["model_generated"], utc=True) < pd.to_datetime(rawm["tip"], utc=True)).all())

    # --- meta checks ---
    chk("meta_frozen_122", meta["frozen_cohort_n"] == 122)
    chk("meta_settled_122", meta["settled_binary_legs"] == 122)
    chk("meta_excluded_0", meta["excluded_legs"] == 0)
    chk("meta_games_16", meta["games_settled"] == 16)
    chk("meta_validation_failed_false", meta["validation_failed"] is False)
    chk("meta_validation_total_3341_0",
        meta["settlement_validation_total_matches"] == 3341
        and meta["settlement_validation_total_mismatches"] == 0,
        (meta["settlement_validation_total_matches"], meta["settlement_validation_total_mismatches"]))
    ft = meta["ft_results_cross_check"]
    chk("meta_ft_cross_122_0", ft["checked"] == 122 and ft["agree"] == 122 and ft["mismatch"] == 0, ft)
    sv = meta["settlement_validation"]
    chk("val_r555_250", sv["r555_ncaab_20261218"]["matches_y"] == 250 and sv["r555_ncaab_20261218"]["mismatches"] == 0)
    chk("val_r555_75", sv["r555_ncaab_20261219"]["matches_y"] == 75 and sv["r555_ncaab_20261219"]["mismatches"] == 0)
    chk("val_r555_278", sv["r555_ncaab_20261221"]["matches_y"] == 278 and sv["r555_ncaab_20261221"]["mismatches"] == 0)
    chk("val_r555_488", sv["r555_ncaab_20261222"]["matches_y"] == 488 and sv["r555_ncaab_20261222"]["mismatches"] == 0)
    chk("val_r555_40", sv["r555_ncaab_20261223"]["matches_y"] == 40 and sv["r555_ncaab_20261223"]["mismatches"] == 0)
    chk("val_r589_173", sv["round589 NCAAB 2026-12-28"]["settleable"] == 173
        and sv["round589 NCAAB 2026-12-28"]["mismatches"] == 0)
    chk("val_r591_304", sv["round591 NCAAB 2026-12-28"]["settleable"] == 304
        and sv["round591 NCAAB 2026-12-28"]["mismatches"] == 0)
    chk("val_r596_26", sv["round596 NCAAB 2026-12-28"]["settleable"] == 26
        and sv["round596 NCAAB 2026-12-28"]["mismatches"] == 0)
    chk("val_r603_1707", sv["round603 NCAAB 2026-12-29"]["matches_y"] == 1707
        and sv["round603 NCAAB 2026-12-29"]["mismatches"] == 0)

    # --- data meta in result ---
    dm = res["data_meta"]
    chk("res_n_122", dm["settled_binary_legs"] == 122)
    chk("res_games_16", dm["games"] == 16)
    chk("res_seed_20261308", res["bootstrap_seed"] == 20261308)
    chk("res_sample_id", res["sample_id"] == SAMPLE_ID)
    chk("res_exposed_n_122", res["exposed_n"] == 122)
    chk("res_prospective_0", res["prospective_n"] == 0)
    chk("res_heldout_0", res["held_out_oos"] == 0)
    chk("res_clock_0", res["clock_snapshots"] == 0)
    chk("res_promotions_0", res["promotions"] == 0)
    chk("res_sources", dm["source_counts"] == {"tracker_log_only": 122})
    chk("res_side_counts", dm["side_counts"] == {"no": 42, "yes": 80})
    chk("res_market_counts", dm["sport_market_counts"] ==
        {"ncaab|moneyline": 3, "ncaab|spread": 41, "ncaab|total": 78})
    chk("res_y_ones_107_mean", dm["y_ones"] == 107 and abs(dm["y_mean"] - 0.877049) < 1e-6)
    chk("res_ask_range", dm["ask_min"] == 0.38 and dm["ask_max"] == 0.99)
    chk("res_model_p_range", dm["model_p_min"] == 0.701 and dm["model_p_max"] == 0.9993)

    # --- arrays ---
    rawm = rawm.sort_values("ticker").reset_index(drop=True)
    y = rawm["y"].to_numpy(float)
    ask = rawm["ask"].to_numpy(float)
    pm = rawm["model_p"].to_numpy(float)
    gid = rawm["game_id"].astype(str).tolist()
    mk = rawm["market"].astype(str).str.lower().tolist()

    # --- Look 1: GH-010 NCAAB zero-refit shadow (per-market prior-fit + 0.25 ask blend) ---
    params = {"moneyline": (0.72, -0.04), "spread": (0.74, -0.05), "total": (0.70, -0.06)}
    p1 = np.empty(len(pm))
    for i in range(len(pm)):
        a, b = params[mk[i]]
        z = a * float(logit(pm[i])) + b
        z = 0.75 * z + 0.25 * float(logit(ask[i]))
        p1[i] = min(max(float(sigmoid(z)), 1e-6), 1 - 1e-6)
    g1 = res["gh010_ncaab_real_ask"]["all"]
    chk("gh010_mean_shadow_0.809152", abs(float(np.mean(p1)) - 0.809152) < 1e-5, float(np.mean(p1)))
    chk("gh010_brier_shadow_0.110776", abs(brier(y, p1) - 0.110776) < 1e-6, brier(y, p1))
    chk("gh010_brier_model_0.108736", abs(brier(y, pm) - 0.108736) < 1e-6, brier(y, pm))
    chk("gh010_brier_ask_0.108191", abs(brier(y, ask) - 0.108191) < 1e-6, brier(y, ask))
    db1 = (y - p1) ** 2 - (y - pm) ** 2
    chk("gh010_dBrier_0.00204", abs(float(np.mean(db1)) - 0.00204) < 1e-6, float(np.mean(db1)))
    chk("gh010_dBrier_matches", abs(float(np.mean(db1)) - g1["dBrier_vs_model"]) < 1e-6)
    ci1 = boot_ci(db1, gid)
    chk("gh010_ci_matches", ci1 == g1["dBrier_game_ci"], f"{ci1} vs {g1['dBrier_game_ci']}")
    chk("gh010_ci_upper_above_0", ci1[1] > 0, ci1)
    pv1 = boot_p(db1, gid)
    chk("gh010_raw_p_matches", abs(pv1 - g1["_dBrier_p"]) < 1e-9)
    chk("gh010_matches_sf_fn", float(np.max(np.abs(
        p1 - np.array([sf.gh010_ncaab_zero_refit_shadow(p, market=m, ask=a)
                       for p, m, a in zip(pm, mk, ask)])))) < 1e-12)
    chk("gh010_look_name", res["registered_looks"][0]["look"] == "gh010_ncaab_all_dBrier_vs_model")
    chk("gh010_look_n_122", res["registered_looks"][0]["n"] == 122)
    chk("gh010_look_effect", res["registered_looks"][0]["effect"] == g1["dBrier_vs_model"])
    chk("gh010_dLL_-0.026886", abs(g1["dLL_vs_model"] - (-0.026886)) < 1e-6, g1["dLL_vs_model"])
    chk("gh010_band_p_ge_080_n_90", res["gh010_ncaab_real_ask"]["p>=0.80"]["n"] == 90)
    chk("gh010_band_p_ge_090_n_49", res["gh010_ncaab_real_ask"]["p>=0.90"]["n"] == 49)
    chk("gh010_market_total_dBrier_-0.00372",
        abs(res["gh010_ncaab_real_ask"]["total"]["dBrier_vs_model"] - (-0.00372)) < 1e-6)
    chk("gh010_market_spread_dBrier_0.011393",
        abs(res["gh010_ncaab_real_ask"]["spread"]["dBrier_vs_model"] - 0.011393) < 1e-6)
    chk("gh010_loses_to_ask_brier", g1["brier_shadow"] > g1["brier_ask"], (g1["brier_shadow"], g1["brier_ask"]))

    # --- Look 2: FBQ-029 NCAAB Platt slope 0.72 / intercept 0.00 ---
    p2 = np.clip(sigmoid(0.72 * logit(pm) + 0.00), 1e-6, 1 - 1e-6)
    g2 = res["fbq029_real_ask"]["ncaab"]
    chk("fbq029_mean_shadow_0.813487", abs(float(np.mean(p2)) - 0.813487) < 1e-5, float(np.mean(p2)))
    chk("fbq029_brier_shadow_0.115391", abs(brier(y, p2) - 0.115391) < 1e-6, brier(y, p2))
    db2 = (y - p2) ** 2 - (y - pm) ** 2
    chk("fbq029_dBrier_0.006656", abs(float(np.mean(db2)) - 0.006656) < 1e-6, float(np.mean(db2)))
    chk("fbq029_dBrier_matches", abs(float(np.mean(db2)) - g2["dBrier_vs_model"]) < 1e-6)
    ci2 = boot_ci(db2, gid)
    chk("fbq029_ci_matches", ci2 == g2["dBrier_game_ci"], f"{ci2} vs {g2['dBrier_game_ci']}")
    chk("fbq029_ci_crosses_0", ci2[0] < 0 < ci2[1], ci2)
    pv2 = boot_p(db2, gid)
    chk("fbq029_raw_p_matches", abs(pv2 - g2["_dBrier_p"]) < 1e-9)
    chk("fbq029_look_name", res["registered_looks"][1]["look"] == "fbq029_ncaab_all_dBrier_vs_model")
    chk("fbq029_look_n_122", res["registered_looks"][1]["n"] == 122)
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
    chk("fbq188_n_80", int(sel3.sum()) == 80 and g3["n"] == 80, int(sel3.sum()))
    chk("fbq188_games_14", g3["games"] == 14, g3["games"])
    chk("fbq188_mean_shadow_0.852217", abs(float(np.mean(p3)) - 0.852217) < 1e-5, float(np.mean(p3)))
    chk("fbq188_brier_shadow_0.075727", abs(brier(y[sel3], p3) - 0.075727) < 1e-6, brier(y[sel3], p3))
    chk("fbq188_brier_model_0.071491", abs(brier(y[sel3], pm[sel3]) - 0.071491) < 1e-6)
    db3 = (y[sel3] - p3) ** 2 - (y[sel3] - pm[sel3]) ** 2
    chk("fbq188_dBrier_0.004235", abs(float(np.mean(db3)) - 0.004235) < 1e-6, float(np.mean(db3)))
    chk("fbq188_dBrier_matches", abs(float(np.mean(db3)) - g3["dBrier_vs_model"]) < 1e-6)
    ci3 = boot_ci(db3, [gid[i] for i in np.where(sel3)[0]])
    chk("fbq188_ci_matches", ci3 == g3["dBrier_game_ci"], f"{ci3} vs {g3['dBrier_game_ci']}")
    pv3 = boot_p(db3, [gid[i] for i in np.where(sel3)[0]])
    chk("fbq188_raw_p_matches", abs(pv3 - g3["_dBrier_p"]) < 1e-9)
    chk("fbq188_look_name", res["registered_looks"][2]["look"] == "fbq188_pooled_p080_099_dBrier_vs_model")
    chk("fbq188_look_n_80", res["registered_looks"][2]["n"] == 80)
    chk("fbq188_matches_sf_fn", float(np.max(np.abs(
        p3 - np.array([sf.fbq188_fbq202_priorfit_transfer_shadow(p, sport="ncaab", ask=a)
                       for p, a in zip(pm[sel3], ask[sel3])])))) < 1e-12)

    # --- Holm / winner ---
    raw_ps = [x["raw_p"] for x in res["registered_looks"]]
    adj = holm(raw_ps)
    for x, a in zip(res["registered_looks"], adj):
        chk(f"holm_matches_{x['look']}", abs((a if a is not None else 1.0) - x["holm_p"]) < 1e-5,
            (a, x["holm_p"]))
    chk("holm_p1_0.849887", abs(res["registered_looks"][0]["holm_p"] - 0.849887) < 1e-6)
    chk("holm_p2_0.726077", abs(res["registered_looks"][1]["holm_p"] - 0.726077) < 1e-6)
    chk("holm_p3_0.849887", abs(res["registered_looks"][2]["holm_p"] - 0.849887) < 1e-6)
    chk("winner_all_false", all(x["confirmed_shadow_fix_winner"] is False for x in res["registered_looks"]))
    for i, x in enumerate(res["registered_looks"]):
        chk(f"winner_rule_{i}", x["confirmed_shadow_fix_winner"] is bool(
            x["effect"] is not None and x["ci"] is not None and x["effect"] < 0
            and x["ci"][1] < 0 and x["holm_p"] < 0.05))

    # --- overall descriptive ---
    ov = res["overall"]["pooled"]
    chk("overall_n_122", ov["n"] == 122 and ov["games"] == 16 and ov["dates"] == 1)
    chk("overall_hit_0.877049", abs(ov["hit"] - 0.877049) < 1e-6)
    chk("overall_mean_ask_0.801885", abs(ov["mean_ask"] - 0.801885) < 1e-6)
    chk("overall_mean_model_0.87062", abs(ov["mean_p_model"] - 0.87062) < 1e-6)
    chk("overall_brier_model_0.108736", abs(ov["brier_model"] - 0.108736) < 1e-6)
    chk("overall_brier_ask_0.108191", abs(ov["brier_ask"] - 0.108191) < 1e-6)
    chk("overall_ll_model_0.42555", abs(ov["ll_model"] - 0.42555) < 1e-6)
    chk("overall_ll_ask_0.378148", abs(ov["ll_ask"] - 0.378148) < 1e-6)
    chk("overall_dBrier_model_minus_ask_0.000545",
        abs(ov["dBrier_model_minus_ask"] - 0.000545) < 1e-6, ov["dBrier_model_minus_ask"])
    chk("overall_dBrier_recomputed",
        abs((brier(y, pm) - brier(y, ask)) - ov["dBrier_model_minus_ask"]) < 1e-6)
    chk("overall_roi_ceil_0.07365", abs(ov["roi_kalshi_ceil"] - 0.07365) < 1e-5, ov["roi_kalshi_ceil"])
    chk("overall_roi_cont_0.081254", abs(ov["roi_continuous"] - 0.081254) < 1e-5, ov["roi_continuous"])
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi_re = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_roi_recomputed", abs(roi_re - ov["roi_kalshi_ceil"]) < 1e-5, roi_re)
    roi_ci = boot_roi_ci(y - ask - fee, ask + fee, gid)
    chk("overall_roi_ci_matches", roi_ci == ov["roi_kalshi_ceil_game_ci"],
        f"{roi_ci} vs {ov['roi_kalshi_ceil_game_ci']}")
    pv_o = boot_p((y - pm) ** 2 - (y - ask) ** 2, gid)
    chk("overall_dBrier_vs_ask_raw_p", abs(pv_o - ov["dBrier_model_minus_ask_raw_p"]) < 1e-9)

    # --- by source / market / bands ---
    bs = res["by_source"]
    chk("by_source_only", list(bs.keys()) == ["tracker_log_only"])
    chk("by_source_ns", bs["tracker_log_only"]["n"] == 122 and bs["tracker_log_only"]["games"] == 16)
    chk("by_source_hit", abs(bs["tracker_log_only"]["hit"] - 0.877049) < 1e-6)
    bm = res["by_sport_market"]
    chk("market_moneyline_n_3_hit", bm["ncaab|moneyline"]["n"] == 3
        and abs(bm["ncaab|moneyline"]["hit"] - 1.0) < 1e-6)
    chk("market_spread_n_41_hit", bm["ncaab|spread"]["n"] == 41
        and abs(bm["ncaab|spread"]["hit"] - 0.926829) < 1e-6)
    chk("market_total_n_78_hit", bm["ncaab|total"]["n"] == 78
        and abs(bm["ncaab|total"]["hit"] - 0.846154) < 1e-6)
    chk("market_dBrier_values",
        abs(bm["ncaab|moneyline"]["dBrier_model_minus_ask"] - (-0.013175)) < 1e-6
        and abs(bm["ncaab|spread"]["dBrier_model_minus_ask"] - (-0.025348)) < 1e-6
        and abs(bm["ncaab|total"]["dBrier_model_minus_ask"] - 0.014683) < 1e-6)
    band_n = sum(res["by_model_p_band"][k]["n"] for k in res["by_model_p_band"])
    chk("bands_sum_122", band_n == 122, band_n)
    chk("band_p_le_050_n_0", res["by_model_p_band"]["p<=0.50"]["n"] == 0)
    chk("band_050_080_n_32", res["by_model_p_band"]["0.50<p<=0.80"]["n"] == 32)
    chk("band_080_090_n_41", res["by_model_p_band"]["0.80<p<=0.90"]["n"] == 41)
    chk("band_p_gt_090_n_49", res["by_model_p_band"]["p>0.90"]["n"] == 49)

    # --- FBQ-191 descriptive ---
    f191 = res["fbq191_adverse_selection_veto"]
    chk("fbq191_total_122", f191["n_total"] == 122)
    chk("fbq191_kept_plus_vetoed", f191["n_kept"] + f191["n_vetoed"] == 122,
        (f191["n_kept"], f191["n_vetoed"]))
    chk("fbq191_kept_63_vetoed_59", f191["n_kept"] == 63 and f191["n_vetoed"] == 59)
    chk("fbq191_kept_hit_0.920635", abs(f191["kept"]["hit"] - 0.920635) < 1e-6)
    chk("fbq191_vetoed_hit_0.830508", abs(f191["vetoed"]["hit"] - 0.830508) < 1e-6)

    # --- ledger rows ---
    chk("ledger_rows_3", len(ledger) == 3, len(ledger))
    chk("ledger_sample_id_all", all(r["sample_id"] == SAMPLE_ID for r in ledger))
    chk("ledger_round_all_606", all(str(r["round"]) == "606" for r in ledger))
    want = ["gh010_ncaab_all_dBrier_vs_model", "fbq029_ncaab_all_dBrier_vs_model",
            "fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("ledger_variant_names", [r["variant"] for r in ledger] == want, [r["variant"] for r in ledger])
    chk("ledger_effects_match",
        abs(ledger[0]["effect"] - 0.00204) < 1e-6
        and abs(ledger[1]["effect"] - 0.006656) < 1e-6
        and abs(ledger[2]["effect"] - 0.004235) < 1e-6)
    chk("ledger_cis_match",
        ledger[0]["ci"] == [-0.019094, 0.018388]
        and ledger[1]["ci"] == [-0.004769, 0.016582]
        and ledger[2]["ci"] == [-0.008009, 0.011851])
    chk("ledger_ns", [r["n"] for r in ledger] == [122, 122, 80], [r["n"] for r in ledger])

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
