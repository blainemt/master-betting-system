#!/usr/bin/env python3
"""Round 611 independent verification (off-box on Agent37/Runpod).

Re-checks from the saved cohort CSV + extraction meta + preflight + result.json
+ ledger rows: panel counts, exclusions, settlement validation totals, model/ask
ranges, registered look effects (independently re-implemented rule arithmetic,
not via shadow_fixes for the shadow formulas), undefined CI/p behavior with
<5 game clusters, descriptive metrics, and ledger rows.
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

SAMPLE_ID = "shadow_fixes_post_dec27_qtl_residual_late_games_yes_2026"
SEED = 20261309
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
    raw = pd.read_csv(IN_DIR / "legs_dec27_qtl_late_games_yes.csv")
    meta = json.load(open(IN_DIR / "extract_611_meta.json"))
    pre = json.load(open(IN_DIR / "preflight_611.json"))
    res = json.load(open(IN_DIR / "result.json"))
    ledger = json.load(open(IN_DIR / "ledger_rows_611.json"))

    # --- cohort checks ---
    chk("raw_candidates_147", len(raw) == 147, len(raw))
    df = raw[raw["y"].notna()].copy()
    chk("settled_legs_146", len(df) == 146, len(df))
    chk("excluded_legs_1", int(raw["y"].isna().sum()) == 1, int(raw["y"].isna().sum()))
    er = raw[raw["y"].isna()]["exclude_reason"].value_counts().to_dict()
    chk("excluded_reasons_dnp_1", er == {"player_absent_from_boxscore_nonbinary_DNP_scalar": 1}, er)
    for c in ("ask", "model_p", "y", "line", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    chk("no_nan_in_matched_core", df[["ask", "model_p", "y", "cal_p"]].notna().all().all())
    chk("unique_tickers_146", df["ticker"].nunique() == 146, df["ticker"].nunique())
    chk("games_5", df["game_id"].nunique() == 5, df["game_id"].nunique())
    chk("date_single_dec27", sorted(df["date"].astype(str).unique()) == ["2026-12-27"],
        sorted(df["date"].astype(str).unique()))
    smc = df.groupby(["sport", "market"]).size().to_dict()
    chk("nhl_points_100", smc.get(("nhl", "player_points")) == 100, smc.get(("nhl", "player_points")))
    chk("nfl_spread_25", smc.get(("nfl", "spread")) == 25, smc.get(("nfl", "spread")))
    chk("nfl_total_19", smc.get(("nfl", "total")) == 19, smc.get(("nfl", "total")))
    chk("nfl_moneyline_2", smc.get(("nfl", "moneyline")) == 2, smc.get(("nfl", "moneyline")))
    chk("sport_counts_nfl_46", int((df["sport"] == "nfl").sum()) == 46, int((df["sport"] == "nfl").sum()))
    chk("sport_counts_nhl_100", int((df["sport"] == "nhl").sum()) == 100, int((df["sport"] == "nhl").sum()))
    chk("side_all_yes", (df["side"].astype(str).str.lower() == "yes").all())
    chk("y_ones_41", int(df["y"].sum()) == 41, int(df["y"].sum()))
    chk("y_mean_0.280822", abs(float(df["y"].mean()) - 0.280822) < 1e-6, float(df["y"].mean()))
    chk("ask_min_0.05", abs(df["ask"].min() - 0.05) < 1e-9, df["ask"].min())
    chk("ask_max_0.97", abs(df["ask"].max() - 0.97) < 1e-9, df["ask"].max())
    chk("model_p_min_0.0107", abs(round(float(df["model_p"].min()), 4) - 0.0107) < 1e-9, df["model_p"].min())
    chk("model_p_max_0.9351", abs(round(float(df["model_p"].max()), 4) - 0.9351) < 1e-9, df["model_p"].max())
    chk("ask_in_0_1", bool(((df["ask"] > 0) & (df["ask"] < 1)).all()))
    chk("model_p_in_0_1", bool(((df["model_p"] > 0) & (df["model_p"] < 1)).all()))
    pref = df["ticker"].str.extract(r"^(KX[A-Z0-9]+)-")[0].value_counts().to_dict()
    chk("tickers_nhlpts_100", pref.get("KXNHLPTS") == 100, pref.get("KXNHLPTS"))
    chk("tickers_nflspread_25", pref.get("KXNFLSPREAD") == 25, pref.get("KXNFLSPREAD"))
    chk("tickers_nfltotal_19", pref.get("KXNFLTOTAL") == 19, pref.get("KXNFLTOTAL"))
    chk("tickers_nflgame_2", pref.get("KXNFLGAME") == 2, pref.get("KXNFLGAME"))
    chk("tickers_26dec27_all", bool(df["ticker"].str.contains("-26DEC27").all()))
    src = df["model_source"].astype(str).value_counts().to_dict()
    chk("source_total_146", sum(src.values()) == 146, src)
    chk("source_counts", src == {
        "nhl-p0-cv-selected|v3_glm": 100,
        "game_model:v2-games-frozen:nfl:spreads:elo": 25,
        "game_model:prior-scoring-total+alt_dist-v1 (spread R0 residual-empirical, total Normal)": 19,
        "game_model:v2-games-frozen:nfl:h2h:glm": 2}, src)
    trk = df["in_tracker"].astype(str).str.lower().isin(["true", "1"])
    chk("in_tracker_0", int(trk.sum()) == 0, int(trk.sum()))
    chk("not_tracker_146", int((~trk).sum()) == 146, int((~trk).sum()))
    chk("settled_yes_eq_y", bool((pd.to_numeric(df["settled_yes"], errors="coerce") == df["y"]).all()))
    chk("cal_p_eq_model_p", bool((np.abs(df["cal_p"] - df["model_p"]) < 1e-12).all()))
    chk("game_ids", sorted(df["game_id"].astype(str).unique()) ==
        ["401873154", "401893008", "401893009", "401893010", "401893011"],
        sorted(df["game_id"].astype(str).unique()))
    chk("game_ids_by_sport", df.groupby("sport")["game_id"].nunique().to_dict() == {"nfl": 1, "nhl": 4})

    # --- meta / preflight checks ---
    chk("meta_candidates_147", meta["candidate_tickers"] == 147, meta["candidate_tickers"])
    chk("meta_settled_146", meta["settled_binary_legs"] == 146, meta["settled_binary_legs"])
    chk("meta_excluded_1", meta["excluded_legs"] == 1, meta["excluded_legs"])
    chk("meta_exclusion_reasons", meta["excluded_reasons"] ==
        {"player_absent_from_boxscore_nonbinary_DNP_scalar": 1}, meta["excluded_reasons"])
    chk("meta_y_ones_41", meta["y_ones"] == 41, meta["y_ones"])
    chk("meta_y_mean", abs(meta["y_mean"] - 0.280822) < 1e-6, meta["y_mean"])
    chk("meta_band_3", meta["band_080_099"] == 3, meta["band_080_099"])
    chk("meta_games_by_sport", meta["games_by_sport"] == {"nfl": 1, "nhl": 4}, meta["games_by_sport"])
    cc = meta["contract_cross_check"]
    chk("meta_conflicts_0", cc["conflicts"] == 0, cc["conflicts"])
    chk("meta_ch_agreement_53", cc["agreement"] == 53 and cc["rows_with_ch"] == 53 and cc["rows_with_ft"] == 0, cc)
    val = meta["mapper_validation"]
    chk("val_nhl_r577_70", val["nhl_r577_settled"]["matched"] == 70 and val["nhl_r577_settled"]["mismatches"] == 0, val["nhl_r577_settled"])
    chk("val_nhl_r610_208", val["nhl_r610_settled"]["matched"] == 208 and val["nhl_r610_settled"]["mismatches"] == 0, val["nhl_r610_settled"])
    chk("val_nfl_r577_367", val["nfl_r577_settled"]["matched"] == 367 and val["nfl_r577_settled"]["mismatches"] == 0, val["nfl_r577_settled"])
    chk("val_nfl_r593_13", val["nfl_r593_settled"]["matched"] == 13 and val["nfl_r593_settled"]["mismatches"] == 0, val["nfl_r593_settled"])
    chk("preflight_candidates_147", pre["candidates"] == 147, pre["candidates"])
    chk("preflight_unique_147", pre["unique_tickers"] == 147, pre["unique_tickers"])
    chk("preflight_overlap_0", pre["overlap_with_prior_scored_union"] == 0, pre["overlap_with_prior_scored_union"])
    chk("preflight_by_sport", pre["by_sport"] == {"nhl": 101, "nfl": 46}, pre["by_sport"])
    chk("preflight_band_3", pre["model_p_band_080_099"] == 3, pre["model_p_band_080_099"])
    chk("preflight_in_tracker_0", pre["in_tracker_log_26DEC27"] == 0, pre["in_tracker_log_26DEC27"])
    chk("preflight_look_ledger_0", pre["look_ledger_existing_for_sample"] == 0)
    chk("preflight_grading_completed",
        all(v["exists"] and v["completed"] for v in pre["nhl_grading_files"].values()))
    chk("preflight_nfl_score_present", pre["nfl_score_status"]["score_present"] is True)

    # --- result data_meta / counters ---
    dm = res["data_meta"]
    chk("dm_dedup_147", dm["dedup_candidates"] == 147, dm["dedup_candidates"])
    chk("dm_settled_146", dm["settled_binary_legs"] == 146)
    chk("dm_games_5", dm["games"] == 5)
    chk("dm_dates", dm["dates"] == ["2026-12-27"], dm["dates"])
    chk("dm_sport_counts", dm["sport_counts"] == {"nhl": 100, "nfl": 46}, dm["sport_counts"])
    chk("dm_sm_counts", dm["sport_market_counts"] == {
        "nfl|moneyline": 2, "nfl|spread": 25, "nfl|total": 19, "nhl|player_points": 100},
        dm["sport_market_counts"])
    chk("dm_side_yes", dm["side_counts"] == {"yes": 146}, dm["side_counts"])
    chk("dm_y_ones_41", dm["y_ones"] == 41)
    chk("dm_y_mean", abs(dm["y_mean"] - 0.280822) < 1e-6, dm["y_mean"])
    chk("dm_in_tracker_0", dm["in_tracker"] == 0)
    chk("dm_not_tracker_146", dm["not_tracker"] == 146)
    chk("exposed_n_146", res["exposed_n"] == 146)
    chk("prospective_n_0", res["prospective_n"] == 0)
    chk("held_out_oos_0", res["held_out_oos"] == 0)
    chk("clock_snapshots_0", res["clock_snapshots"] == 0)
    chk("promotions_0", res["promotions"] == 0)
    chk("sample_id_exact", res["sample_id"] == SAMPLE_ID, res["sample_id"])
    chk("seed_20261309", res["bootstrap_seed"] == SEED)
    chk("draws_2000", res["bootstrap_draws"] == DRAWS)
    chk("zero_refit_true", res["zero_refit_on_dec2026"] is True)

    df = df.sort_values("ticker").reset_index(drop=True)
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    pm = df["model_p"].to_numpy(float)
    gid = df["game_id"].astype(str).tolist()
    sp = df["sport"].astype(str).str.lower().to_numpy()

    # --- Look 1: FBQ-188/202 prior-fit 80-99% band ---
    sel1 = (pm >= 0.80) & (pm <= 0.99)
    params188 = {"nba": (0.86, -0.08, 0.79), "nhl": (0.89, -0.05, 0.79), "nfl": (0.85, -0.09, 0.79)}
    g1 = res["fbq188_fbq202_dec2026_real_ask"]["pooled"]
    p1 = np.empty(int(sel1.sum()))
    j = 0
    for i in np.where(sel1)[0]:
        sl, ic, w = params188[sp[i]]
        z = sl * logit(pm[i]) + ic
        z = 0.80 * z + 0.20 * logit(ask[i])
        p_pf = min(max(float(sigmoid(z)), 1e-6), 1 - 1e-6)
        p1[j] = min(max(w * p_pf + (1 - w) * pm[i], 1e-6), 1 - 1e-6)
        j += 1
    p1_sf = np.array([float(sf.fbq188_fbq202_priorfit_transfer_shadow(pm[i], sport=sp[i], ask=ask[i]))
                      for i in np.where(sel1)[0]])
    chk("fbq188_matches_sf_fn", float(np.max(np.abs(p1 - p1_sf))) < 1e-12)
    chk("fbq188_n_3", int(sel1.sum()) == 3 and g1["n"] == 3, int(sel1.sum()))
    chk("fbq188_games_1", g1["games"] == 1, g1["games"])
    chk("fbq188_band_all_nfl", bool((sp[sel1] == "nfl").all()), set(sp[sel1].tolist()))
    chk("fbq188_mean_shadow", abs(float(np.mean(p1)) - g1["mean_p_shadow"]) < 1e-6)
    chk("fbq188_brier_shadow", abs(brier(y[sel1], p1) - g1["brier_shadow"]) < 1e-6)
    chk("fbq188_brier_model", abs(brier(y[sel1], pm[sel1]) - g1["brier_model"]) < 1e-6)
    chk("fbq188_ll_shadow", abs(ll(y[sel1], p1) - g1["ll_shadow"]) < 1e-6)
    db1 = float(np.mean((y[sel1] - p1) ** 2 - (y[sel1] - pm[sel1]) ** 2))
    chk("fbq188_effect_recomputed", abs(db1 - g1["dBrier_vs_model"]) < 1e-6, db1)
    chk("fbq188_effect_0.003195", abs(db1 - 0.003195) < 1e-6, db1)
    chk("fbq188_ci_undefined_k1", g1["dBrier_game_ci"] is None and g1["_dBrier_p"] is None)
    chk("fbq188_ci_helper_none", boot_ci((y[sel1] - p1) ** 2 - (y[sel1] - pm[sel1]) ** 2, np.array(gid)[sel1]) is None)

    # --- Look 2: FBQ-029 NHL all ---
    params029 = {"nhl": (0.93, -0.04), "nfl": (0.90, -0.05)}
    g2 = res["fbq029_dec2026_real_ask"]["nhl"]
    sel2 = sp == "nhl"
    p2 = sigmoid(params029["nhl"][0] * logit(pm[sel2]) + params029["nhl"][1])
    p2_sf = sf.fbq029_shadow_calibrate(pm[sel2], sport="nhl", mode="joint")
    chk("fbq029_nhl_matches_sf_fn", float(np.max(np.abs(p2 - p2_sf))) < 1e-12)
    chk("fbq029_nhl_n_100", int(sel2.sum()) == 100 and g2["n"] == 100, int(sel2.sum()))
    chk("fbq029_nhl_games_4", g2["games"] == 4, g2["games"])
    chk("fbq029_nhl_brier_model", abs(brier(y[sel2], pm[sel2]) - g2["brier_model"]) < 1e-6)
    chk("fbq029_nhl_brier_shadow", abs(brier(y[sel2], p2) - g2["brier_shadow"]) < 1e-6)
    chk("fbq029_nhl_mean_shadow", abs(float(np.mean(p2)) - g2["mean_p_shadow"]) < 1e-6)
    db2 = float(np.mean((y[sel2] - p2) ** 2 - (y[sel2] - pm[sel2]) ** 2))
    chk("fbq029_nhl_effect_recomputed", abs(db2 - g2["dBrier_vs_model"]) < 1e-6, db2)
    chk("fbq029_nhl_effect_-0.000481", abs(db2 - (-0.000481)) < 1e-6, db2)
    dll2 = -(y[sel2] * np.log(np.clip(p2, 1e-6, 1 - 1e-6)) + (1 - y[sel2]) * np.log(1 - np.clip(p2, 1e-6, 1 - 1e-6))) + \
           (y[sel2] * np.log(np.clip(pm[sel2], 1e-6, 1 - 1e-6)) + (1 - y[sel2]) * np.log(1 - np.clip(pm[sel2], 1e-6, 1 - 1e-6)))
    chk("fbq029_nhl_dll_recomputed", abs(float(np.mean(dll2)) - g2["dLL_vs_model"]) < 1e-6, float(np.mean(dll2)))
    chk("fbq029_nhl_ci_undefined_k4", g2["dBrier_game_ci"] is None and g2["_dBrier_p"] is None)
    chk("fbq029_nhl_ci_helper_none", boot_ci((y[sel2] - p2) ** 2 - (y[sel2] - pm[sel2]) ** 2, np.array(gid)[sel2]) is None)

    # --- Look 3: FBQ-029 NFL all ---
    g3 = res["fbq029_dec2026_real_ask"]["nfl"]
    sel3 = sp == "nfl"
    p3 = sigmoid(params029["nfl"][0] * logit(pm[sel3]) + params029["nfl"][1])
    p3_sf = sf.fbq029_shadow_calibrate(pm[sel3], sport="nfl", mode="joint")
    chk("fbq029_nfl_matches_sf_fn", float(np.max(np.abs(p3 - p3_sf))) < 1e-12)
    chk("fbq029_nfl_n_46", int(sel3.sum()) == 46 and g3["n"] == 46, int(sel3.sum()))
    chk("fbq029_nfl_games_1", g3["games"] == 1, g3["games"])
    chk("fbq029_nfl_brier_model", abs(brier(y[sel3], pm[sel3]) - g3["brier_model"]) < 1e-6)
    chk("fbq029_nfl_brier_shadow", abs(brier(y[sel3], p3) - g3["brier_shadow"]) < 1e-6)
    chk("fbq029_nfl_mean_shadow", abs(float(np.mean(p3)) - g3["mean_p_shadow"]) < 1e-6)
    db3 = float(np.mean((y[sel3] - p3) ** 2 - (y[sel3] - pm[sel3]) ** 2))
    chk("fbq029_nfl_effect_recomputed", abs(db3 - g3["dBrier_vs_model"]) < 1e-6, db3)
    chk("fbq029_nfl_effect_0.001818", abs(db3 - 0.001818) < 1e-6, db3)
    chk("fbq029_nfl_ci_undefined_k1", g3["dBrier_game_ci"] is None and g3["_dBrier_p"] is None)
    chk("fbq029_nfl_ci_helper_none", boot_ci((y[sel3] - p3) ** 2 - (y[sel3] - pm[sel3]) ** 2, np.array(gid)[sel3]) is None)

    # --- Registered looks, Holm, winner flags, ledger ---
    lk = res["registered_looks"]
    chk("looks_count_3", len(lk) == 3, len(lk))
    chk("look_names",
        [x["look"] for x in lk] == ["fbq188_pooled_p080_099_dBrier_vs_model",
                                    "fbq029_nhl_all_dBrier_vs_model",
                                    "fbq029_nfl_all_dBrier_vs_model"],
        [x["look"] for x in lk])
    chk("look_ns_3_100_46", [x["n"] for x in lk] == [3, 100, 46], [x["n"] for x in lk])
    chk("look_effects", [round(x["effect"], 6) for x in lk] == [0.003195, -0.000481, 0.001818],
        [x["effect"] for x in lk])
    chk("look_ci_all_none", all(x["ci"] is None for x in lk))
    chk("look_raw_p_all_none", all(x["raw_p"] is None for x in lk))
    chk("look_holm_all_1", all(abs(x["holm_p"] - 1.0) < 1e-12 for x in lk))
    chk("look_winners_all_false", all(x["confirmed_shadow_fix_winner"] is False for x in lk))
    chk("look_holm_recomputed", holm([x["raw_p"] for x in lk]) == [1.0, 1.0, 1.0])
    chk("ledger_len_3", len(ledger) == 3, len(ledger))
    chk("ledger_sample_ids", all(r["sample_id"] == SAMPLE_ID for r in ledger))
    chk("ledger_round_611", all(str(r["round"]) == "611" for r in ledger))
    chk("ledger_variants", [r["variant"] for r in ledger] == [x["look"] for x in lk])
    chk("ledger_effects_none_when_ci_undefined", all(r["effect"] is None for r in ledger))
    chk("ledger_ci_null", all(r["ci"] is None for r in ledger))
    chk("ledger_n", [r["n"] for r in ledger] == [3, 100, 46])

    # --- Descriptive overall ---
    ov = res["overall"]
    chk("overall_pooled_n_146", ov["pooled"]["n"] == 146, ov["pooled"]["n"])
    chk("overall_pooled_hit", abs(ov["pooled"]["hit"] - float(np.mean(y))) < 1e-6)
    chk("overall_pooled_hit_0.280822", abs(ov["pooled"]["hit"] - 0.280822) < 1e-6)
    chk("overall_pooled_mean_ask", abs(ov["pooled"]["mean_ask"] - float(np.mean(ask))) < 1e-6)
    chk("overall_pooled_mean_ask_0.354589", abs(ov["pooled"]["mean_ask"] - 0.354589) < 1e-6)
    chk("overall_pooled_mean_model", abs(ov["pooled"]["mean_p_model"] - float(np.mean(pm))) < 1e-6)
    chk("overall_pooled_brier_model", abs(ov["pooled"]["brier_model"] - brier(y, pm)) < 1e-6)
    chk("overall_pooled_brier_ask", abs(ov["pooled"]["brier_ask"] - brier(y, ask)) < 1e-6)
    chk("overall_pooled_dbrier", abs(ov["pooled"]["dBrier_model_minus_ask"] - (brier(y, pm) - brier(y, ask))) < 1e-6)
    chk("overall_pooled_dbrier_0.017833", abs(ov["pooled"]["dBrier_model_minus_ask"] - 0.017833) < 1e-6)
    chk("overall_pooled_ll_model", abs(ov["pooled"]["ll_model"] - ll(y, pm)) < 1e-6)
    chk("overall_pooled_ll_ask", abs(ov["pooled"]["ll_ask"] - ll(y, ask)) < 1e-6)
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi_re = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_pooled_roi_recomputed", abs(roi_re - ov["pooled"]["roi_kalshi_ceil"]) < 1e-5, roi_re)
    chk("overall_pooled_roi_-0.243263", abs(ov["pooled"]["roi_kalshi_ceil"] - (-0.243263)) < 1e-6)
    fee_c = sf.kalshi_taker_fee_continuous(ask)
    roi_c = float(np.sum(y - ask - fee_c) / np.sum(ask + fee_c))
    chk("overall_pooled_roi_cont_recomputed", abs(roi_c - ov["pooled"]["roi_continuous"]) < 1e-5, roi_c)
    km = cluster_map(gid)
    keys = list(km.keys())
    c_num = np.array([float(np.sum((y - ask - fee)[km[g]])) for g in keys])
    c_den = np.array([float(np.sum((ask + fee)[km[g]])) for g in keys])
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(keys), size=(DRAWS, len(keys)))
    st = c_num[idx].sum(axis=1) / c_den[idx].sum(axis=1)
    ci_roi = [round(float(np.quantile(st, 0.025)), 6), round(float(np.quantile(st, 0.975)), 6)]
    chk("overall_pooled_roi_ci_matches", ci_roi == ov["pooled"]["roi_kalshi_ceil_game_ci"],
        f"{ci_roi} vs {ov['pooled']['roi_kalshi_ceil_game_ci']}")
    chk("overall_pooled_roi_ci_negative", ov["pooled"]["roi_kalshi_ceil_game_ci"][1] < 0,
        ov["pooled"]["roi_kalshi_ceil_game_ci"])
    chk("overall_nfl_hit_0.347826", abs(ov["nfl"]["hit"] - 0.347826) < 1e-6)
    chk("overall_nfl_dbrier_0.064323", abs(ov["nfl"]["dBrier_model_minus_ask"] - 0.064323) < 1e-6)
    chk("overall_nfl_roi_-0.188641", abs(ov["nfl"]["roi_kalshi_ceil"] - (-0.188641)) < 1e-6)
    chk("overall_nhl_hit_0.25", abs(ov["nhl"]["hit"] - 0.25) < 1e-6)
    chk("overall_nhl_dbrier_-0.003553", abs(ov["nhl"]["dBrier_model_minus_ask"] - (-0.003553)) < 1e-6)
    chk("overall_nhl_roi_-0.274521", abs(ov["nhl"]["roi_kalshi_ceil"] - (-0.274521)) < 1e-6)
    chk("overall_nhl_ci_undefined_k4", ov["nhl"]["roi_kalshi_ceil_game_ci"] is None)
    chk("overall_nfl_ci_undefined_k1", ov["nfl"]["roi_kalshi_ceil_game_ci"] is None)

    # --- Bands ---
    band_n = sum(res["by_model_p_band"][k]["n"] for k in res["by_model_p_band"])
    chk("bands_sum_146", band_n == 146, band_n)
    chk("band_p_le_050_n_113", res["by_model_p_band"]["p<=0.50"]["n"] == 113)
    chk("band_050_080_n_30", res["by_model_p_band"]["0.50<p<=0.80"]["n"] == 30)
    chk("band_080_090_n_1", res["by_model_p_band"]["0.80<p<=0.90"]["n"] == 1)
    chk("band_p_gt_090_n_2", res["by_model_p_band"]["p>0.90"]["n"] == 2)
    for label, lo, hi in (("p<=0.50", 0.0, 0.50), ("0.50<p<=0.80", 0.50, 0.80),
                          ("0.80<p<=0.90", 0.80, 0.90), ("p>0.90", 0.90, 1.01)):
        sub = (pm > lo) & (pm <= hi)
        b = res["by_model_p_band"][label]
        chk(f"band_{label}_hit", abs(b["hit"] - float(np.mean(y[sub]))) < 1e-6)
        chk(f"band_{label}_mean_ask", abs(b["mean_ask"] - float(np.mean(ask[sub]))) < 1e-6)
        chk(f"band_{label}_brier_model", abs(b["brier_model"] - brier(y[sub], pm[sub])) < 1e-6)
    chk("band_p_le_050_hit_0.141593", abs(res["by_model_p_band"]["p<=0.50"]["hit"] - 0.141593) < 1e-6)
    chk("band_050_080_roi_0.168969", abs(res["by_model_p_band"]["0.50<p<=0.80"]["roi_kalshi_ceil"] - 0.168969) < 1e-6)

    # --- By sport x market ---
    bsm = res["by_sport_market"]
    for label, exp_n, exp_games, exp_hit, exp_roi in (
            ("nfl|moneyline", 2, 1, 0.5, -0.047619),
            ("nfl|spread", 25, 1, 0.2, -0.317872),
            ("nfl|total", 19, 1, 0.526316, -0.118166),
            ("nhl|player_points", 100, 4, 0.25, -0.274521)):
        spn, mkn = label.split("|")
        sub = (sp == spn) & (df["market"].astype(str).str.lower().to_numpy() == mkn)
        b = bsm[label]
        chk(f"bsm_{label}_n", b["n"] == exp_n and int(sub.sum()) == exp_n, (b["n"], int(sub.sum())))
        chk(f"bsm_{label}_games", b["games"] == exp_games, b["games"])
        chk(f"bsm_{label}_hit", abs(b["hit"] - float(np.mean(y[sub]))) < 1e-6 and abs(b["hit"] - exp_hit) < 1e-6)
        chk(f"bsm_{label}_brier_model", abs(b["brier_model"] - brier(y[sub], pm[sub])) < 1e-6)
        chk(f"bsm_{label}_roi", abs(b["roi_kalshi_ceil"] - exp_roi) < 1e-6, b["roi_kalshi_ceil"])

    # --- FBQ-191 veto ---
    f191 = res["fbq191_dec2026_adverse_selection_veto"]["pooled"]
    vetoed = (pm - ask) > 0.05
    chk("fbq191_n_total_146", f191["n_total"] == 146)
    chk("fbq191_n_vetoed_23", f191["n_vetoed"] == 23 and int(vetoed.sum()) == 23, (f191["n_vetoed"], int(vetoed.sum())))
    chk("fbq191_n_kept_123", f191["n_kept"] == 123 and int((~vetoed).sum()) == 123)
    chk("fbq191_veto_rate", abs(f191["veto_rate"] - 0.1575) < 1e-4, f191["veto_rate"])
    chk("fbq191_kept_hit", abs(f191["kept"]["hit"] - float(np.mean(y[~vetoed]))) < 1e-6)
    chk("fbq191_kept_hit_0.317073", abs(f191["kept"]["hit"] - 0.317073) < 1e-6)
    chk("fbq191_kept_roi", abs(f191["kept"]["roi_kalshi_ceil"] - (-0.187838)) < 1e-6)
    chk("fbq191_vetoed_hit", abs(f191["vetoed"]["hit"] - float(np.mean(y[vetoed]))) < 1e-6)
    chk("fbq191_vetoed_hit_0.086957", abs(f191["vetoed"]["hit"] - 0.086957) < 1e-6)
    chk("fbq191_vetoed_roi", abs(f191["vetoed"]["roi_kalshi_ceil"] - (-0.675325)) < 1e-6)

    # --- FBQ-048 / FBQ-190 / GH-010 ---
    chk("fbq048_zero_tickets", res["fbq048_dec2026_copula"]["K=5"]["n_pseudo_tickets"] == 0
        and res["fbq048_dec2026_copula"]["K=10"]["n_pseudo_tickets"] == 0)
    chk("fbq190_zero_pairs", res["fbq190_dec2026_nba_cores"]["n_pairs"] == 0)
    chk("gh010_zero_ncaab", res["gh010_dec2026_ncaab_real_ask"]["n"] == 0)

    n_pass = sum(1 for c in checks if c["pass"])
    out = {"checks_total": len(checks), "checks_passed": n_pass,
           "all_pass": n_pass == len(checks), "checks": checks}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "verification.json").write_text(json.dumps(out, indent=2) + "\n")
    print(f"VERIFICATION {n_pass}/{len(checks)} PASS")
    if n_pass != len(checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
