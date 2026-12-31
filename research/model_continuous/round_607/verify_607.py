#!/usr/bin/env python3
"""Round 607 independent verification (off-box on Agent37).

Re-checks from the saved cohort CSV + extraction meta + result.json + ledger
rows: panel counts, exclusions, settlement validation totals, model/ask ranges,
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
IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(HERE)))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE)))
sys.path.insert(0, str(IN_DIR))
sys.path.insert(0, str(HERE))
import shadow_fixes as sf  # noqa: E402

SAMPLE_ID = "shadow_fixes_post_dec29_qtl_residual_games_yes_2026"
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
    raw = pd.read_csv(IN_DIR / "legs_dec29_qtl_residual_games_yes.csv")
    meta = json.load(open(IN_DIR / "extract_607_meta.json"))
    res = json.load(open(IN_DIR / "result.json"))
    ledger = json.load(open(IN_DIR / "ledger_rows_607.json"))

    # --- cohort checks ---
    chk("raw_candidates_261", len(raw) == 261, len(raw))
    df = raw[raw["y"].notna()].copy()
    chk("settled_legs_248", len(df) == 248, len(df))
    chk("excluded_legs_13", int(raw["y"].isna().sum()) == 13, int(raw["y"].isna().sum()))
    er = raw[raw["y"].isna()]["final_exclude_reason"].value_counts().to_dict()
    chk("excluded_reasons_dnp_13", er == {"dnp_or_empty_stats": 13}, er)
    for c in ("ask", "model_p", "y", "line", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    chk("no_nan_core", df[["ask", "model_p", "y", "cal_p"]].notna().all().all())
    chk("unique_tickers_248", df["ticker"].nunique() == 248, df["ticker"].nunique())
    chk("games_3", df["game_id"].nunique() == 3, df["game_id"].nunique())
    chk("date_single_dec29", sorted(df["date"].astype(str).unique()) == ["2026-12-29"],
        sorted(df["date"].astype(str).unique()))
    chk("sport_counts", df["sport"].value_counts().to_dict() == {"NBA": 173, "NCAAB": 75},
        df["sport"].value_counts().to_dict())
    smc = df.groupby(["sport", "market"]).size().to_dict()
    for key, exp in (("NBA", "player_assists"), ("NBA", "player_points"), ("NBA", "player_rebounds"),
                     ("NBA", "player_threes"), ("NCAAB", "moneyline"), ("NCAAB", "spread"), ("NCAAB", "total")):
        exp_n = {"player_assists": 35, "player_points": 42, "player_rebounds": 44, "player_threes": 52,
                 "moneyline": 4, "spread": 33, "total": 38}[exp]
        chk(f"sm_{key}_{exp}_{exp_n}", smc.get((key, exp)) == exp_n, smc.get((key, exp)))
    chk("side_all_yes", (df["side"].astype(str).str.lower() == "yes").all())
    chk("y_ones_115", int(df["y"].sum()) == 115, int(df["y"].sum()))
    chk("y_mean_0.46371", abs(float(df["y"].mean()) - 0.46371) < 1e-6, float(df["y"].mean()))
    chk("ask_min_0.02", abs(df["ask"].min() - 0.02) < 1e-9, df["ask"].min())
    chk("ask_max_0.99", abs(df["ask"].max() - 0.99) < 1e-9, df["ask"].max())
    chk("model_p_min_0.01", abs(df["model_p"].min() - 0.01) < 1e-9, df["model_p"].min())
    chk("model_p_max", abs(df["model_p"].max() - 0.9862776938956026) < 1e-9, df["model_p"].max())
    chk("ask_in_0_1", bool(((df["ask"] > 0) & (df["ask"] < 1)).all()))
    chk("model_p_in_0_1", bool(((df["model_p"] > 0) & (df["model_p"] < 1)).all()))
    non_ml = df["market"].astype(str).str.lower() != "moneyline"
    chk("lines_half_integer", bool((np.abs(2 * df.loc[non_ml, "line"] - np.round(2 * df.loc[non_ml, "line"])) < 1e-9).all()))
    chk("moneyline_lines_nan", bool(df.loc[~non_ml, "line"].isna().all()))
    chk("tickers_26dec29_all", bool(df["ticker"].str.contains("-26DEC29").all()))
    src = df["model_source"].astype(str).value_counts().to_dict()
    chk("source_total_248", sum(src.values()) == 248, src)
    chk("source_keys_allowed", set(src).issubset({
        "nba-p0-cv-selected|v3_glm", "nba-p0-cv-selected|v3_glm_empirical",
        "ncaab_shadow:cbb_track_travel_v1_2026-11-30"}), src)
    trk = df["in_tracker"].astype(str).str.lower().isin(["true", "1"])
    chk("in_tracker_158", int(trk.sum()) == 158, int(trk.sum()))
    chk("not_tracker_90", int((~trk).sum()) == 90, int((~trk).sum()))
    chk("cal_p_eq_model_p", bool((np.abs(df["cal_p"] - df["model_p"]) < 1e-12).all()))
    chk("y_binary", bool(df["y"].isin([0, 1]).all()))
    chk("settled_yes_eq_y", bool((pd.to_numeric(df["settled_yes"], errors="coerce") == df["y"]).all()))
    chk("game_ids", sorted(df["game_id"].astype(str).unique()) == ["401910219", "401911344", "401926140"],
        sorted(df["game_id"].astype(str).unique()))

    # --- meta checks ---
    chk("meta_candidates_261", meta["candidate_tickers"] == 261, meta["candidate_tickers"])
    chk("meta_candidate_nba_186", meta["candidate_nba"] == 186, meta["candidate_nba"])
    chk("meta_candidate_ncaab_75", meta["candidate_ncaab"] == 75, meta["candidate_ncaab"])
    chk("meta_settled_248", meta["settled_binary_legs"] == 248, meta["settled_binary_legs"])
    chk("meta_settled_tickers_248", meta["settled_tickers"] == 248, meta["settled_tickers"])
    chk("meta_settled_games_3", meta["settled_games"] == 3, meta["settled_games"])
    chk("meta_settled_by_sport", meta["settled_by_sport"] == {"NBA": 173, "NCAAB": 75}, meta["settled_by_sport"])
    chk("meta_y_ones_115", meta["y_ones"] == 115, meta["y_ones"])
    chk("meta_y_mean", abs(meta["y_mean"] - 0.46371) < 1e-6, meta["y_mean"])
    chk("meta_band_30", meta["band_080_099"] == 30, meta["band_080_099"])
    chk("meta_exclusion_reasons", meta["exclusion_reasons"] == {"dnp_or_empty_stats": 13},
        meta["exclusion_reasons"])
    chk("meta_conflicts_empty", meta["cross_check_conflicts"] == [], meta["cross_check_conflicts"])
    chk("meta_cross_check_248", meta["cross_check_binary_agreement"] == 248,
        meta["cross_check_binary_agreement"])
    chk("meta_scalar_void_0", meta["contract_scalar_or_void_excluded"] == 0,
        meta["contract_scalar_or_void_excluded"])
    sv = meta["settlement_validation_nba_mapper_r604_settled"]
    chk("val_nba_1322", sv.get("rows_input") == 1322 and sv.get("mapped") == 1322
        and sv.get("agree") == 1322 and sv.get("mismatches") == 0, sv)
    sv2 = meta["settlement_validation_ncaab_mapper_r603_settled"]
    chk("val_ncaab_1707", sv2.get("rows_input") == 1707 and sv2.get("mapped") == 1707
        and sv2.get("agree") == 1707 and sv2.get("mismatches") == 0, sv2)

    # --- result data_meta / counters ---
    dm = res["data_meta"]
    chk("dm_dedup_261", dm["dedup_candidates"] == 261, dm["dedup_candidates"])
    chk("dm_settled_248", dm["settled_binary_legs"] == 248)
    chk("dm_games_3", dm["games"] == 3)
    chk("dm_dates", dm["dates"] == ["2026-12-29"], dm["dates"])
    chk("dm_sport_counts", dm["sport_counts"] == {"nba": 173, "ncaab": 75}, dm["sport_counts"])
    chk("dm_sm_counts", dm["sport_market_counts"] == {
        "nba|player_assists": 35, "nba|player_points": 42, "nba|player_rebounds": 44,
        "nba|player_threes": 52, "ncaab|moneyline": 4, "ncaab|spread": 33, "ncaab|total": 38},
        dm["sport_market_counts"])
    chk("dm_side_yes", dm["side_counts"] == {"yes": 248}, dm["side_counts"])
    chk("dm_y_ones_115", dm["y_ones"] == 115)
    chk("dm_y_mean", abs(dm["y_mean"] - 0.46371) < 1e-6, dm["y_mean"])
    chk("dm_in_tracker_158", dm["in_tracker"] == 158)
    chk("dm_not_tracker_90", dm["not_tracker"] == 90)
    chk("exposed_n_248", res["exposed_n"] == 248)
    chk("prospective_n_0", res["prospective_n"] == 0)
    chk("held_out_oos_0", res["held_out_oos"] == 0)
    chk("clock_snapshots_0", res["clock_snapshots"] == 0)
    chk("promotions_0", res["promotions"] == 0)
    chk("sample_id_exact", res["sample_id"] == SAMPLE_ID, res["sample_id"])
    chk("seed_20261308", res["bootstrap_seed"] == SEED)
    chk("draws_2000", res["bootstrap_draws"] == DRAWS)
    chk("zero_refit_true", res["zero_refit_on_dec2026"] is True)

    df = df.sort_values("ticker").reset_index(drop=True)
    trk = df["in_tracker"].astype(str).str.lower().isin(["true", "1"])
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    pm = df["model_p"].to_numpy(float)
    gid = df["game_id"].astype(str).tolist()
    sp = df["sport"].astype(str).str.lower().to_numpy()
    mkts = df["market"].astype(str).str.lower().to_numpy()

    # --- Look 1: GH-010 NCAAB independent recompute ---
    sel1 = sp == "ncaab"
    gh_params = {"moneyline": (0.72, -0.04), "spread": (0.74, -0.05),
                 "total": (0.70, -0.06), "default": (0.72, -0.05)}
    p1 = np.empty(int(sel1.sum()))
    j = 0
    for i in np.where(sel1)[0]:
        sl, ic = gh_params.get(mkts[i], gh_params["default"])
        z = sl * logit(pm[i]) + ic
        z = 0.75 * z + 0.25 * logit(ask[i])
        p1[j] = min(max(float(sigmoid(z)), 1e-6), 1 - 1e-6)
        j += 1
    p1_sf = np.array([float(sf.gh010_ncaab_zero_refit_shadow(pm[i], market=mkts[i], ask=ask[i]))
                      for i in np.where(sel1)[0]])
    chk("gh010_matches_sf_fn", float(np.max(np.abs(p1 - p1_sf))) < 1e-12)
    g1 = res["gh010_ncaab_real_ask"]["all"]
    chk("gh010_n_75", g1["n"] == 75 and int(sel1.sum()) == 75, g1["n"])
    chk("gh010_games_2", g1["games"] == 2, g1["games"])
    chk("gh010_mean_shadow", abs(float(np.mean(p1)) - g1["mean_p_shadow"]) < 1e-6)
    chk("gh010_brier_shadow", abs(brier(y[sel1], p1) - g1["brier_shadow"]) < 1e-6)
    chk("gh010_brier_model", abs(brier(y[sel1], pm[sel1]) - g1["brier_model"]) < 1e-6)
    chk("gh010_brier_ask", abs(brier(y[sel1], ask[sel1]) - g1["brier_ask"]) < 1e-6)
    chk("gh010_ll_shadow", abs(ll(y[sel1], p1) - g1["ll_shadow"]) < 1e-6)
    db1 = (y[sel1] - p1) ** 2 - (y[sel1] - pm[sel1]) ** 2
    chk("gh010_dBrier", abs(float(np.mean(db1)) - g1["dBrier_vs_model"]) < 1e-6,
        (float(np.mean(db1)), g1["dBrier_vs_model"]))
    chk("gh010_dBrier_-0.006533", abs(g1["dBrier_vs_model"] - (-0.006533)) < 1e-6)
    chk("gh010_ci_none_lt5clusters", g1["dBrier_game_ci"] is None, g1["dBrier_game_ci"])
    chk("gh010_raw_p_none", g1["_dBrier_p"] is None, g1["_dBrier_p"])
    chk("gh010_look_name", res["registered_looks"][0]["look"] == "gh010_ncaab_all_dBrier_vs_model")
    chk("gh010_look_n_75", res["registered_looks"][0]["n"] == 75)
    chk("gh010_look_effect", res["registered_looks"][0]["effect"] == g1["dBrier_vs_model"])
    chk("gh010_look_ci_none", res["registered_looks"][0]["ci"] is None)
    chk("gh010_look_not_winner", res["registered_looks"][0]["confirmed_shadow_fix_winner"] is False)

    # --- Look 2: FBQ-029 NBA independent recompute ---
    sel_nba = sp == "nba"
    p2 = sigmoid(0.91 * logit(pm[sel_nba]) - 0.06)
    p2 = np.clip(p2, 1e-6, 1 - 1e-6)
    g2 = res["fbq029_dec2026_real_ask"]["nba"]
    chk("fbq029_nba_n_173", g2["n"] == 173 and int(sel_nba.sum()) == 173, g2["n"])
    chk("fbq029_nba_games_1", g2["games"] == 1, g2["games"])
    chk("fbq029_nba_mean_shadow", abs(float(np.mean(p2)) - g2["mean_p_shadow"]) < 1e-6)
    chk("fbq029_nba_brier_shadow", abs(brier(y[sel_nba], p2) - g2["brier_shadow"]) < 1e-6)
    chk("fbq029_nba_brier_model", abs(brier(y[sel_nba], pm[sel_nba]) - g2["brier_model"]) < 1e-6)
    chk("fbq029_nba_brier_ask", abs(brier(y[sel_nba], ask[sel_nba]) - g2["brier_ask"]) < 1e-6)
    chk("fbq029_nba_ll_shadow", abs(ll(y[sel_nba], p2) - g2["ll_shadow"]) < 1e-6)
    db2 = (y[sel_nba] - p2) ** 2 - (y[sel_nba] - pm[sel_nba]) ** 2
    chk("fbq029_nba_dBrier", abs(float(np.mean(db2)) - g2["dBrier_vs_model"]) < 1e-6,
        (float(np.mean(db2)), g2["dBrier_vs_model"]))
    chk("fbq029_nba_dBrier_0.001015", abs(g2["dBrier_vs_model"] - 0.001015) < 1e-6)
    chk("fbq029_nba_ci_none", g2["dBrier_game_ci"] is None)
    chk("fbq029_nba_raw_p_none", g2["_dBrier_p"] is None)
    chk("fbq029_nba_matches_sf_fn",
        float(np.max(np.abs(p2 - sf.fbq029_shadow_calibrate(pm[sel_nba], sport="nba", mode="joint")))) < 1e-12)
    chk("fbq029_nba_look_name", res["registered_looks"][1]["look"] == "fbq029_nba_all_dBrier_vs_model")
    chk("fbq029_nba_look_n_173", res["registered_looks"][1]["n"] == 173)
    chk("fbq029_nba_look_effect", res["registered_looks"][1]["effect"] == g2["dBrier_vs_model"])
    chk("fbq029_nba_look_not_winner", res["registered_looks"][1]["confirmed_shadow_fix_winner"] is False)

    # --- Look 3: FBQ-188/202 pooled 80-99% band independent recompute ---
    band = (pm >= 0.80) & (pm <= 0.99)
    pf_params = {"nba": (0.86, -0.08, 0.79), "ncaab": (0.72, -0.05, 0.79),
                 "default": (0.86, -0.07, 0.79)}
    p3 = np.empty(int(band.sum()))
    j = 0
    for i in np.where(band)[0]:
        sl, ic, w = pf_params.get(sp[i], pf_params["default"])
        z = 0.80 * (sl * logit(pm[i]) + ic) + 0.20 * logit(ask[i])
        p_pf = min(max(float(sigmoid(z)), 1e-6), 1 - 1e-6)
        p3[j] = min(max(w * p_pf + (1 - w) * pm[i], 1e-6), 1 - 1e-6)
        j += 1
    p3_sf = np.array([float(sf.fbq188_fbq202_priorfit_transfer_shadow(pm[i], sport=sp[i], ask=ask[i]))
                      for i in np.where(band)[0]])
    chk("fbq188_matches_sf_fn", float(np.max(np.abs(p3 - p3_sf))) < 1e-12)
    g3 = res["fbq188_fbq202_dec2026_real_ask"]["pooled"]
    chk("fbq188_n_30", g3["n"] == 30 and int(band.sum()) == 30, (g3["n"], int(band.sum())))
    chk("fbq188_games_3", g3["games"] == 3, g3["games"])
    chk("fbq188_mean_shadow", abs(float(np.mean(p3)) - g3["mean_p_shadow"]) < 1e-6)
    chk("fbq188_brier_shadow", abs(brier(y[band], p3) - g3["brier_shadow"]) < 1e-6)
    chk("fbq188_brier_model", abs(brier(y[band], pm[band]) - g3["brier_model"]) < 1e-6)
    chk("fbq188_brier_ask", abs(brier(y[band], ask[band]) - g3["brier_ask"]) < 1e-6)
    chk("fbq188_ll_shadow", abs(ll(y[band], p3) - g3["ll_shadow"]) < 1e-6)
    db3 = (y[band] - p3) ** 2 - (y[band] - pm[band]) ** 2
    chk("fbq188_dBrier", abs(float(np.mean(db3)) - g3["dBrier_vs_model"]) < 1e-6,
        (float(np.mean(db3)), g3["dBrier_vs_model"]))
    chk("fbq188_dBrier_0.005464", abs(g3["dBrier_vs_model"] - 0.005464) < 1e-6)
    chk("fbq188_ci_none", g3["dBrier_game_ci"] is None)
    chk("fbq188_raw_p_none", g3["_dBrier_p"] is None)
    chk("fbq188_look_name", res["registered_looks"][2]["look"] == "fbq188_pooled_p080_099_dBrier_vs_model")
    chk("fbq188_look_n_30", res["registered_looks"][2]["n"] == 30)
    chk("fbq188_look_effect", res["registered_looks"][2]["effect"] == g3["dBrier_vs_model"])
    chk("fbq188_look_not_winner", res["registered_looks"][2]["confirmed_shadow_fix_winner"] is False)

    # --- Holm across 3 looks ---
    raw_ps = [res["registered_looks"][i]["raw_p"] for i in range(3)]
    chk("all_raw_p_none", all(p is None for p in raw_ps), raw_ps)
    adj = holm(raw_ps)
    for i in range(3):
        chk(f"holm_look{i+1}_1.0", abs(adj[i] - 1.0) < 1e-9 and abs(res["registered_looks"][i]["holm_p"] - 1.0) < 1e-9,
            (adj[i], res["registered_looks"][i]["holm_p"]))
        chk(f"look{i+1}_not_winner", res["registered_looks"][i]["confirmed_shadow_fix_winner"] is False)

    # --- Descriptive overall ---
    ov = res["overall"]
    chk("overall_ncaab_n_75", ov["ncaab"]["n"] == 75 and ov["ncaab"]["games"] == 2)
    chk("overall_nba_n_173", ov["nba"]["n"] == 173 and ov["nba"]["games"] == 1)
    chk("overall_pooled_n_248", ov["pooled"]["n"] == 248 and ov["pooled"]["games"] == 3)
    for key, mask in (("ncaab", sel1), ("nba", sel_nba), ("pooled", np.ones(len(df), bool))):
        o = ov[key]
        chk(f"overall_{key}_hit", abs(o["hit"] - float(np.mean(y[mask]))) < 1e-6)
        chk(f"overall_{key}_mean_ask", abs(o["mean_ask"] - float(np.mean(ask[mask]))) < 1e-6)
        chk(f"overall_{key}_mean_model", abs(o["mean_p_model"] - float(np.mean(pm[mask]))) < 1e-6)
        chk(f"overall_{key}_brier_model", abs(o["brier_model"] - brier(y[mask], pm[mask])) < 1e-6)
        chk(f"overall_{key}_brier_ask", abs(o["brier_ask"] - brier(y[mask], ask[mask])) < 1e-6)
        chk(f"overall_{key}_ll_model", abs(o["ll_model"] - ll(y[mask], pm[mask])) < 1e-6)
        chk(f"overall_{key}_ll_ask", abs(o["ll_ask"] - ll(y[mask], ask[mask])) < 1e-6)
        chk(f"overall_{key}_dBrier_m_minus_a",
            abs(o["dBrier_model_minus_ask"] - (brier(y[mask], pm[mask]) - brier(y[mask], ask[mask]))) < 1e-6)
        chk(f"overall_{key}_roi_ci_none", o["roi_kalshi_ceil_game_ci"] is None)
    chk("overall_pooled_hit_0.46371", abs(ov["pooled"]["hit"] - 0.46371) < 1e-6)
    chk("overall_pooled_mean_ask_0.407863", abs(ov["pooled"]["mean_ask"] - 0.407863) < 1e-6)
    chk("overall_pooled_mean_model_0.407363", abs(ov["pooled"]["mean_p_model"] - 0.407363) < 1e-6)
    chk("overall_pooled_brier_model_0.179263", abs(ov["pooled"]["brier_model"] - 0.179263) < 1e-6)
    chk("overall_pooled_brier_ask_0.179783", abs(ov["pooled"]["brier_ask"] - 0.179783) < 1e-6)
    chk("overall_pooled_dBrier_-0.00052", abs(ov["pooled"]["dBrier_model_minus_ask"] - (-0.00052)) < 1e-6)
    chk("overall_pooled_roi_0.095551", abs(ov["pooled"]["roi_kalshi_ceil"] - 0.095551) < 1e-6)
    chk("overall_pooled_roi_cont_0.107999", abs(ov["pooled"]["roi_continuous"] - 0.107999) < 1e-6)
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi_re = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_pooled_roi_recomputed", abs(roi_re - ov["pooled"]["roi_kalshi_ceil"]) < 1e-5, roi_re)
    fee_c = sf.kalshi_taker_fee_continuous(ask)
    roi_c = float(np.sum(y - ask - fee_c) / np.sum(ask + fee_c))
    chk("overall_pooled_roi_cont_recomputed", abs(roi_c - ov["pooled"]["roi_continuous"]) < 1e-5, roi_c)
    chk("overall_ncaab_roi_0.199495", abs(ov["ncaab"]["roi_kalshi_ceil"] - 0.199495) < 1e-6)
    chk("overall_nba_roi_0.050621", abs(ov["nba"]["roi_kalshi_ceil"] - 0.050621) < 1e-6)

    # --- Bands ---
    band_n = sum(res["by_model_p_band"][k]["n"] for k in res["by_model_p_band"])
    chk("bands_sum_248", band_n == 248, band_n)
    chk("band_p_le_050_n_154", res["by_model_p_band"]["p<=0.50"]["n"] == 154)
    chk("band_050_080_n_64", res["by_model_p_band"]["0.50<p<=0.80"]["n"] == 64)
    chk("band_080_090_n_17", res["by_model_p_band"]["0.80<p<=0.90"]["n"] == 17)
    chk("band_p_gt_090_n_13", res["by_model_p_band"]["p>0.90"]["n"] == 13)
    for label, lo, hi in (("p<=0.50", 0.0, 0.50), ("0.50<p<=0.80", 0.50, 0.80),
                          ("0.80<p<=0.90", 0.80, 0.90), ("p>0.90", 0.90, 1.01)):
        sub = (pm > lo) & (pm <= hi)
        b = res["by_model_p_band"][label]
        chk(f"band_{label}_hit", abs(b["hit"] - float(np.mean(y[sub]))) < 1e-6)
        chk(f"band_{label}_mean_ask", abs(b["mean_ask"] - float(np.mean(ask[sub]))) < 1e-6)
        chk(f"band_{label}_brier_model", abs(b["brier_model"] - brier(y[sub], pm[sub])) < 1e-6)

    # --- By sport x market ---
    bsm = res["by_sport_market"]
    for label, exp_n, exp_games in (("nba|player_assists", 35, 1), ("nba|player_points", 42, 1),
                                    ("nba|player_rebounds", 44, 1), ("nba|player_threes", 52, 1),
                                    ("ncaab|moneyline", 4, 2), ("ncaab|spread", 33, 2),
                                    ("ncaab|total", 38, 2)):
        spn, mkn = label.split("|")
        sub = (sp == spn) & (mkts == mkn)
        m = bsm[label]
        chk(f"sm_{label}_n_{exp_n}", m["n"] == exp_n and int(sub.sum()) == exp_n, m["n"])
        chk(f"sm_{label}_games_{exp_games}", m["games"] == exp_games, m["games"])
        chk(f"sm_{label}_hit", abs(m["hit"] - float(np.mean(y[sub]))) < 1e-6)
        chk(f"sm_{label}_mean_ask", abs(m["mean_ask"] - float(np.mean(ask[sub]))) < 1e-6)
        chk(f"sm_{label}_brier_model", abs(m["brier_model"] - brier(y[sub], pm[sub])) < 1e-6)
        chk(f"sm_{label}_brier_ask", abs(m["brier_ask"] - brier(y[sub], ask[sub])) < 1e-6)

    # --- By tracker ---
    bt = res["by_tracker"]
    chk("tracker_in_n_158", bt["in_tracker"]["n"] == 158 and bt["in_tracker"]["games"] == 3)
    chk("tracker_not_n_90", bt["not_tracker"]["n"] == 90 and bt["not_tracker"]["games"] == 3)
    chk("tracker_in_hit_recomputed", abs(bt["in_tracker"]["hit"] - float(np.mean(y[trk.to_numpy()]))) < 1e-6)
    chk("tracker_not_hit_recomputed", abs(bt["not_tracker"]["hit"] - float(np.mean(y[~trk.to_numpy()]))) < 1e-6)
    chk("tracker_in_hit_0.443038", abs(bt["in_tracker"]["hit"] - 0.443038) < 1e-6)
    chk("tracker_not_hit_0.5", abs(bt["not_tracker"]["hit"] - 0.5) < 1e-6)

    # --- FBQ-191 descriptive ---
    f191 = res["fbq191_dec2026_adverse_selection_veto"]
    veto = (pm - ask) > 0.05
    chk("fbq191_total_248", f191["pooled"]["n_total"] == 248)
    chk("fbq191_kept_194", f191["pooled"]["n_kept"] == int((~veto).sum()), (f191["pooled"]["n_kept"], int((~veto).sum())))
    chk("fbq191_vetoed_54", f191["pooled"]["n_vetoed"] == int(veto.sum()), (f191["pooled"]["n_vetoed"], int(veto.sum())))
    chk("fbq191_kept_plus_vetoed_248", f191["pooled"]["n_kept"] + f191["pooled"]["n_vetoed"] == 248)
    chk("fbq191_kept_hit", abs(f191["pooled"]["kept"]["hit"] - float(np.mean(y[~veto]))) < 1e-6)
    chk("fbq191_vetoed_hit", abs(f191["pooled"]["vetoed"]["hit"] - float(np.mean(y[veto]))) < 1e-6)
    chk("fbq191_veto_rate", abs(f191["pooled"]["veto_rate"] - round(float(veto.mean()), 4)) < 1e-9)
    chk("fbq191_kept_hit_0.453608", abs(f191["pooled"]["kept"]["hit"] - 0.453608) < 1e-6)
    chk("fbq191_vetoed_hit_0.5", abs(f191["pooled"]["vetoed"]["hit"] - 0.5) < 1e-6)

    # --- FBQ-048 descriptive ---
    f048 = res["fbq048_dec2026_copula"]
    tail = df[df["model_p"] >= 0.90].copy()
    tail_games = tail["game_id"].nunique()
    chk("fbq048_tail_games_lt5", tail_games < 5, tail_games)
    for K in (5, 10):
        chk(f"fbq048_k{K}_0", f048[f"K={K}"]["n_pseudo_tickets"] == 0, f048[f"K={K}"])

    # --- FBQ-190 descriptive ---
    f190 = res["fbq190_dec2026_nba_cores"]
    nba = df[(df["sport"] == "NBA") & (df["market"].isin(["player_points", "player_threes"]))
             & (df["player"].fillna("") != "")].copy()
    pairs = []
    for (g, pl, sd), grp in nba.groupby(["game_id", "player", "side"]):
        pts = grp[grp["market"] == "player_points"]
        tpm = grp[grp["market"] == "player_threes"]
        if len(pts) == 0 or len(tpm) == 0:
            continue
        r_pts = pts.iloc[(pts["ask"] - 0.5).abs().argmin()]
        r_tpm = tpm.iloc[(tpm["ask"] - 0.5).abs().argmin()]
        pairs.append((1.0 if (r_pts["y"] == 1.0 and r_tpm["y"] == 1.0) else 0.0,
                      float(r_pts["ask"] * r_tpm["ask"]), str(g)))
    key = "nba_pts_tpm_OO"
    chk("fbq190_key_present", key in f190, f190)
    if key in f190:
        chk("fbq190_n_pairs_11", f190[key]["n_pairs"] == len(pairs) == 11, (f190[key]["n_pairs"], len(pairs)))
        pj = np.array([p[0] for p in pairs]); pi = np.array([p[1] for p in pairs])
        chk("fbq190_emp_hit", abs(f190[key]["empirical_joint_hit"] - float(pj.mean())) < 1e-6)
        chk("fbq190_ind", abs(f190[key]["mean_ind_ask_prod"] - float(pi.mean())) < 1e-6)
        chk("fbq190_brier_ind", abs(f190[key]["brier_ind"] - brier(pj, pi)) < 1e-6)

    # --- Ledger rows ---
    chk("ledger_rows_3", len(ledger) == 3, len(ledger))
    chk("ledger_sample_id_all", all(r["sample_id"] == SAMPLE_ID for r in ledger))
    chk("ledger_round_all_607", all(str(r["round"]) == "607" for r in ledger))
    want = ["gh010_ncaab_all_dBrier_vs_model", "fbq029_nba_all_dBrier_vs_model",
            "fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("ledger_variant_names", [r["variant"] for r in ledger] == want, [r["variant"] for r in ledger])
    chk("ledger_ns", [r["n"] for r in ledger] == [75, 173, 30], [r["n"] for r in ledger])
    chk("ledger_effects_none_for_undefined_ci",
        all(r["effect"] is None for r in ledger)
        and all(x["ci"] is None for x in res["registered_looks"]))
    chk("ledger_cis_all_none",
        all(r["ci"] is None for r in ledger)
        and all(x["ci"] is None for x in res["registered_looks"]))

    n_pass = sum(1 for c in checks if c["pass"])
    summary = {"checks_total": len(checks), "checks_passed": n_pass,
               "all_passed": n_pass == len(checks), "checks": checks}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "verification.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"checks {n_pass}/{len(checks)} passed")
    if n_pass != len(checks):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
