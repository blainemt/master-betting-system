#!/usr/bin/env python3
"""Round 604 independent verification (off-box on Agent37).

Re-checks from the saved cohort CSV + extraction meta + preflight + result.json
+ ledger rows: panel counts, exclusions, settlement validation totals, model/ask
ranges, registered look effects/CIs/raw p/Holm, rule arithmetic re-implemented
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

SAMPLE_ID = "shadow_fixes_post_dec29_qtl_nba_nhl_yes_2026"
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
    raw = pd.read_csv(IN_DIR / "legs_dec29_qtl_nba_nhl_yes.csv")
    meta = json.load(open(IN_DIR / "extract_604_meta.json"))
    pre = json.load(open(IN_DIR / "preflight_604.json"))
    res = json.load(open(IN_DIR / "result.json"))
    ledger = json.load(open(IN_DIR / "ledger_rows_604.json"))

    # --- cohort checks ---
    chk("raw_candidates_2412", len(raw) == 2412, len(raw))
    df = raw[raw["y"].notna()].copy()
    chk("matched_legs_1322", len(df) == 1322, len(df))
    chk("excluded_legs_1090", int(raw["y"].isna().sum()) == 1090, int(raw["y"].isna().sum()))
    er = raw[raw["y"].isna()]["exclude_reason"].value_counts().to_dict()
    chk("excluded_reasons", er == {"missing_grading_file": 1055, "unmatched_player": 35}, er)
    for c in ("ask", "model_p", "y", "line", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    chk("no_nan_in_matched_core", df[["ask", "model_p", "y", "cal_p"]].notna().all().all())
    chk("unique_tickers_1322", df["ticker"].nunique() == 1322, df["ticker"].nunique())
    chk("games_12", df["game_id"].nunique() == 12, df["game_id"].nunique())
    chk("date_single_dec29", sorted(df["date"].astype(str).unique()) == ["2026-12-29"],
        sorted(df["date"].astype(str).unique()))
    smc = df.groupby(["sport", "market"]).size().to_dict()
    chk("nba_assists_222", smc.get(("NBA", "player_assists")) == 222, smc.get(("NBA", "player_assists")))
    chk("nba_points_244", smc.get(("NBA", "player_points")) == 244, smc.get(("NBA", "player_points")))
    chk("nba_rebounds_256", smc.get(("NBA", "player_rebounds")) == 256, smc.get(("NBA", "player_rebounds")))
    chk("nba_threes_294", smc.get(("NBA", "player_threes")) == 294, smc.get(("NBA", "player_threes")))
    chk("nhl_points_306", smc.get(("NHL", "player_points")) == 306, smc.get(("NHL", "player_points")))
    chk("sport_counts_nba_1016", int((df["sport"] == "NBA").sum()) == 1016, int((df["sport"] == "NBA").sum()))
    chk("sport_counts_nhl_306", int((df["sport"] == "NHL").sum()) == 306, int((df["sport"] == "NHL").sum()))
    chk("side_all_yes", (df["side"].astype(str).str.lower() == "yes").all())
    chk("y_ones_477", int(df["y"].sum()) == 477, int(df["y"].sum()))
    chk("y_mean_0.360817", abs(float(df["y"].mean()) - 0.360817) < 1e-6, float(df["y"].mean()))
    chk("ask_min_0.01", abs(df["ask"].min() - 0.01) < 1e-9, df["ask"].min())
    chk("ask_max_0.99", abs(df["ask"].max() - 0.99) < 1e-9, df["ask"].max())
    chk("model_p_min_0.01", abs(df["model_p"].min() - 0.01) < 1e-9, df["model_p"].min())
    chk("model_p_max", abs(df["model_p"].max() - 0.9820797740454323) < 1e-9, df["model_p"].max())
    chk("ask_in_0_1", bool(((df["ask"] > 0) & (df["ask"] < 1)).all()))
    chk("model_p_in_0_1", bool(((df["model_p"] > 0) & (df["model_p"] < 1)).all()))
    chk("line_min_0.5", abs(df["line"].min() - 0.5) < 1e-9, df["line"].min())
    chk("line_max_34.5", abs(df["line"].max() - 34.5) < 1e-9, df["line"].max())
    chk("lines_half_integer", bool((np.abs(2 * df["line"] - np.round(2 * df["line"])) < 1e-9).all()))
    pref = df["ticker"].str.extract(r"^(KX[A-Z0-9]+)-")[0].value_counts().to_dict()
    chk("tickers_nhl_306", pref.get("KXNHLPTS") == 306, pref.get("KXNHLPTS"))
    chk("tickers_reb_256", pref.get("KXNBAREB") == 256, pref.get("KXNBAREB"))
    chk("tickers_3pt_294", pref.get("KXNBA3PT") == 294, pref.get("KXNBA3PT"))
    chk("tickers_pts_244", pref.get("KXNBAPTS") == 244, pref.get("KXNBAPTS"))
    chk("tickers_ast_222", pref.get("KXNBAAST") == 222, pref.get("KXNBAAST"))
    chk("tickers_26dec29_all", bool(df["ticker"].str.contains("-26DEC29").all()))
    src = df["model_source"].astype(str).value_counts().to_dict()
    chk("source_total_1322", sum(src.values()) == 1322, src)
    chk("source_keys_allowed", set(src).issubset({"nba-p0-cv-selected|v3_glm",
                                                   "nba-p0-cv-selected|v3_glm_empirical",
                                                   "nhl-p0-cv-selected|v3_glm"}), src)
    trk = df["in_tracker"].astype(str).str.lower().isin(["true", "1"])
    chk("in_tracker_777", int(trk.sum()) == 777, int(trk.sum()))
    chk("not_tracker_545", int((~trk).sum()) == 545, int((~trk).sum()))
    chk("settled_yes_eq_y", bool((pd.to_numeric(df["settled_yes"], errors="coerce") == df["y"]).all()))
    chk("cal_p_eq_model_p", bool((np.abs(df["cal_p"] - df["model_p"]) < 1e-12).all()))
    chk("minutes_to_tip_positive", bool((pd.to_numeric(df["minutes_to_tip"], errors="coerce") > 0).all()))
    chk("grading_games_12", df["game_id"].nunique() == 12, df["game_id"].nunique())

    # --- meta / preflight checks ---
    chk("meta_snapshots_628", meta["snapshot_files_scanned"] == 628, meta["snapshot_files_scanned"])
    chk("meta_candidates_2412", meta["candidate_unscored_yes_tickers"] == 2412, meta["candidate_unscored_yes_tickers"])
    chk("meta_candidate_games_20", meta["candidate_games"] == 20, meta["candidate_games"])
    chk("meta_candidate_in_tracker_1429", meta["candidate_in_tracker"] == 1429, meta["candidate_in_tracker"])
    chk("meta_candidate_not_tracker_983", meta["candidate_not_tracker"] == 983, meta["candidate_not_tracker"])
    chk("meta_settled_1322", meta["settled_binary_legs"] == 1322, meta["settled_binary_legs"])
    chk("meta_settled_tickers_1322", meta["settled_tickers"] == 1322, meta["settled_tickers"])
    chk("meta_settled_games_12", meta["settled_games"] == 12, meta["settled_games"])
    chk("meta_y_ones_477", meta["y_ones"] == 477, meta["y_ones"])
    chk("meta_y_mean_0.360817", abs(meta["y_mean"] - 0.360817) < 1e-6, meta["y_mean"])
    chk("meta_band_119", meta["band_080_099"] == 119, meta["band_080_099"])
    chk("meta_exclusion_reasons", meta["exclusion_reasons"] ==
        {"missing_grading_file": 1055, "unmatched_player": 35}, meta["exclusion_reasons"])
    chk("meta_grading_files_12", len(meta["grading_files"]) == 12, len(meta["grading_files"]))
    sv = meta["settlement_validation_round550"]
    chk("validation550_available", sv.get("available") is True, sv.get("available"))
    chk("validation550_rows_791", sv.get("rows_input") == 791, sv.get("rows_input"))
    chk("validation550_mapped_791", sv.get("mapped") == 791, sv.get("mapped"))
    chk("validation550_agree_791", sv.get("agree") == 791, sv.get("agree"))
    chk("validation550_mismatches_0", sv.get("mismatches") == 0, sv.get("mismatches"))
    sv2 = meta["settlement_validation_round592"]
    chk("validation592_available", sv2.get("available") is True, sv2.get("available"))
    chk("validation592_rows_1154", sv2.get("rows_input") == 1154, sv2.get("rows_input"))
    chk("validation592_mapped_1154", sv2.get("mapped") == 1154, sv2.get("mapped"))
    chk("validation592_agree_1154", sv2.get("agree") == 1154, sv2.get("agree"))
    chk("validation592_mismatches_0", sv2.get("mismatches") == 0, sv2.get("mismatches"))
    chk("preflight_union_85503", pre["exclusion_union_size"] == 85503, pre["exclusion_union_size"])
    chk("preflight_overlap_0", pre["qtl_yes_in_scored_union"] == 0, pre["qtl_yes_in_scored_union"])
    chk("preflight_yes_2412", pre["eligible_yes_side_tickers"] == 2412, pre["eligible_yes_side_tickers"])
    chk("preflight_both_2412", pre["eligible_tickers_both_sides"] == 2412, pre["eligible_tickers_both_sides"])
    chk("preflight_date_rows_133766", pre["date_rows_scan"] == 133766, pre["date_rows_scan"])
    chk("preflight_pretip_rows_80304", pre["eligible_pregame_pretip_rows_both_sides"] == 80304,
        pre["eligible_pregame_pretip_rows_both_sides"])
    chk("preflight_ft_results_0", pre["ft_results_26dec29_lines"] == 0, pre["ft_results_26dec29_lines"])
    chk("preflight_chalk_0", pre["chalk_settled_26dec29_lines"] == 0, pre["chalk_settled_26dec29_lines"])
    chk("preflight_candidates_2412", pre["candidates_unscored_yes"] == 2412, pre["candidates_unscored_yes"])
    chk("preflight_games_20", pre["candidates_games"] == 20, pre["candidates_games"])
    chk("preflight_in_tracker_1429", pre["candidates_in_tracker"] == 1429, pre["candidates_in_tracker"])
    chk("preflight_not_tracker_983", pre["candidates_not_tracker"] == 983, pre["candidates_not_tracker"])
    chk("preflight_band_216", pre["model_p_bands"]["0.80<=p<=0.99"] == 216,
        pre["model_p_bands"]["0.80<=p<=0.99"])

    # --- result data_meta / counters ---
    dm = res["data_meta"]
    chk("data_meta_dedup_2412", dm["dedup_candidates"] == 2412, dm["dedup_candidates"])
    chk("data_meta_settled_1322", dm["settled_binary_legs"] == 1322)
    chk("data_meta_games_12", dm["games"] == 12)
    chk("data_meta_dates", dm["dates"] == ["2026-12-29"], dm["dates"])
    chk("data_meta_sport_counts", dm["sport_counts"] == {"nba": 1016, "nhl": 306}, dm["sport_counts"])
    chk("data_meta_sport_market_counts",
        dm["sport_market_counts"] == {"nba|player_assists": 222, "nba|player_points": 244,
                                      "nba|player_rebounds": 256, "nba|player_threes": 294,
                                      "nhl|player_points": 306}, dm["sport_market_counts"])
    chk("data_meta_side_yes", dm["side_counts"] == {"yes": 1322}, dm["side_counts"])
    chk("data_meta_y_ones_477", dm["y_ones"] == 477)
    chk("data_meta_y_mean", abs(dm["y_mean"] - 0.360817) < 1e-6, dm["y_mean"])
    chk("data_meta_in_tracker_777", dm["in_tracker"] == 777)
    chk("data_meta_not_tracker_545", dm["not_tracker"] == 545)
    chk("exposed_n_1322", res["exposed_n"] == 1322)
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

    # --- Look 1: FBQ-188/202 prior-fit 80-99% band ---
    sel1 = (pm >= 0.80) & (pm <= 0.99)
    params188 = {"nba": (0.86, -0.08, 0.79), "nhl": (0.89, -0.05, 0.79)}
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
    chk("fbq188_n_119", int(sel1.sum()) == 119 and g1["n"] == 119, int(sel1.sum()))
    chk("fbq188_games_5", g1["games"] == 5, g1["games"])
    chk("fbq188_mean_shadow", abs(float(np.mean(p1)) - g1["mean_p_shadow"]) < 1e-6)
    chk("fbq188_brier_shadow", abs(brier(y[sel1], p1) - g1["brier_shadow"]) < 1e-6)
    chk("fbq188_brier_model", abs(brier(y[sel1], pm[sel1]) - g1["brier_model"]) < 1e-6)
    chk("fbq188_ll_shadow", abs(ll(y[sel1], p1) - g1["ll_shadow"]) < 1e-6)
    db1 = (y[sel1] - p1) ** 2 - (y[sel1] - pm[sel1]) ** 2
    chk("fbq188_dBrier", abs(float(np.mean(db1)) - g1["dBrier_vs_model"]) < 1e-6,
        (float(np.mean(db1)), g1["dBrier_vs_model"]))
    ci1 = boot_ci(db1, [gid[i] for i in np.where(sel1)[0]])
    chk("fbq188_ci_matches", ci1 == g1["dBrier_game_ci"], f"{ci1} vs {g1['dBrier_game_ci']}")
    pv1 = boot_p(db1, [gid[i] for i in np.where(sel1)[0]])
    chk("fbq188_raw_p_matches", abs(pv1 - g1["_dBrier_p"]) < 1e-9, f"{pv1} vs {g1['_dBrier_p']}")
    chk("fbq188_raw_p_0.307498", abs(pv1 - 0.3074983466556562) < 1e-9, pv1)
    chk("fbq188_ci_crosses_0", ci1 is not None and ci1[0] < 0 < ci1[1], ci1)
    chk("fbq188_look_name", res["registered_looks"][0]["look"] == "fbq188_pooled_p080_099_dBrier_vs_model")
    chk("fbq188_look_n_119", res["registered_looks"][0]["n"] == 119)
    chk("fbq188_look_effect", res["registered_looks"][0]["effect"] == g1["dBrier_vs_model"])

    # --- Look 2: FBQ-029 NBA static Platt slope 0.91 / intercept -0.06 ---
    sel_nba = sp == "nba"
    p2 = sigmoid(0.91 * logit(pm[sel_nba]) - 0.06)
    p2 = np.clip(p2, 1e-6, 1 - 1e-6)
    g2 = res["fbq029_dec2026_real_ask"]["nba"]
    chk("fbq029_nba_n_1016", g2["n"] == 1016 and int(sel_nba.sum()) == 1016, g2["n"])
    chk("fbq029_nba_games_5", g2["games"] == 5, g2["games"])
    chk("fbq029_nba_mean_shadow", abs(float(np.mean(p2)) - g2["mean_p_shadow"]) < 1e-6)
    chk("fbq029_nba_brier_shadow", abs(brier(y[sel_nba], p2) - g2["brier_shadow"]) < 1e-6)
    chk("fbq029_nba_brier_model", abs(brier(y[sel_nba], pm[sel_nba]) - g2["brier_model"]) < 1e-6)
    chk("fbq029_nba_ll_shadow", abs(ll(y[sel_nba], p2) - g2["ll_shadow"]) < 1e-6)
    db2 = (y[sel_nba] - p2) ** 2 - (y[sel_nba] - pm[sel_nba]) ** 2
    chk("fbq029_nba_dBrier", abs(float(np.mean(db2)) - g2["dBrier_vs_model"]) < 1e-6,
        (float(np.mean(db2)), g2["dBrier_vs_model"]))
    ci2 = boot_ci(db2, [gid[i] for i in np.where(sel_nba)[0]])
    chk("fbq029_nba_ci_matches", ci2 == g2["dBrier_game_ci"], f"{ci2} vs {g2['dBrier_game_ci']}")
    pv2 = boot_p(db2, [gid[i] for i in np.where(sel_nba)[0]])
    chk("fbq029_nba_raw_p_matches", abs(pv2 - g2["_dBrier_p"]) < 1e-9, f"{pv2} vs {g2['_dBrier_p']}")
    chk("fbq029_nba_raw_p_0.302334", abs(pv2 - 0.30233390730581317) < 1e-9, pv2)
    pc1 = np.clip(p2, 1e-6, 1 - 1e-6)
    pc0 = np.clip(pm[sel_nba], 1e-6, 1 - 1e-6)
    dll2 = -(y[sel_nba] * np.log(pc1) + (1 - y[sel_nba]) * np.log(1 - pc1)) \
        + (y[sel_nba] * np.log(pc0) + (1 - y[sel_nba]) * np.log(1 - pc0))
    chk("fbq029_nba_dLL", abs(float(np.mean(dll2)) - g2["dLL_vs_model"]) < 1e-6)
    chk("fbq029_nba_ci_crosses_0", ci2 is not None and ci2[0] < 0 < ci2[1], ci2)
    chk("fbq029_nba_matches_sf_fn",
        float(np.max(np.abs(p2 - sf.fbq029_shadow_calibrate(pm[sel_nba], sport="nba", mode="joint")))) < 1e-12)
    chk("fbq029_nba_look_name", res["registered_looks"][1]["look"] == "fbq029_nba_all_dBrier_vs_model")
    chk("fbq029_nba_look_n_1016", res["registered_looks"][1]["n"] == 1016)
    chk("fbq029_nba_look_effect", res["registered_looks"][1]["effect"] == g2["dBrier_vs_model"])

    # --- Look 3: FBQ-029 NHL static Platt slope 0.93 / intercept -0.04 ---
    sel_nhl = sp == "nhl"
    p3 = sigmoid(0.93 * logit(pm[sel_nhl]) - 0.04)
    p3 = np.clip(p3, 1e-6, 1 - 1e-6)
    g3 = res["fbq029_dec2026_real_ask"]["nhl"]
    chk("fbq029_nhl_n_306", g3["n"] == 306 and int(sel_nhl.sum()) == 306, g3["n"])
    chk("fbq029_nhl_games_7", g3["games"] == 7, g3["games"])
    chk("fbq029_nhl_mean_shadow", abs(float(np.mean(p3)) - g3["mean_p_shadow"]) < 1e-6)
    chk("fbq029_nhl_brier_shadow", abs(brier(y[sel_nhl], p3) - g3["brier_shadow"]) < 1e-6)
    chk("fbq029_nhl_brier_model", abs(brier(y[sel_nhl], pm[sel_nhl]) - g3["brier_model"]) < 1e-6)
    chk("fbq029_nhl_ll_shadow", abs(ll(y[sel_nhl], p3) - g3["ll_shadow"]) < 1e-6)
    db3 = (y[sel_nhl] - p3) ** 2 - (y[sel_nhl] - pm[sel_nhl]) ** 2
    chk("fbq029_nhl_dBrier", abs(float(np.mean(db3)) - g3["dBrier_vs_model"]) < 1e-6,
        (float(np.mean(db3)), g3["dBrier_vs_model"]))
    ci3 = boot_ci(db3, [gid[i] for i in np.where(sel_nhl)[0]])
    chk("fbq029_nhl_ci_matches", ci3 == g3["dBrier_game_ci"], f"{ci3} vs {g3['dBrier_game_ci']}")
    pv3 = boot_p(db3, [gid[i] for i in np.where(sel_nhl)[0]])
    chk("fbq029_nhl_raw_p_matches", abs(pv3 - g3["_dBrier_p"]) < 1e-9, f"{pv3} vs {g3['_dBrier_p']}")
    chk("fbq029_nhl_raw_p_0.965182", abs(pv3 - 0.9651821470352624) < 1e-9, pv3)
    pc1 = np.clip(p3, 1e-6, 1 - 1e-6)
    pc0 = np.clip(pm[sel_nhl], 1e-6, 1 - 1e-6)
    dll3 = -(y[sel_nhl] * np.log(pc1) + (1 - y[sel_nhl]) * np.log(1 - pc1)) \
        + (y[sel_nhl] * np.log(pc0) + (1 - y[sel_nhl]) * np.log(1 - pc0))
    chk("fbq029_nhl_dLL", abs(float(np.mean(dll3)) - g3["dLL_vs_model"]) < 1e-6)
    chk("fbq029_nhl_ci_crosses_0", ci3 is not None and ci3[0] < 0 < ci3[1], ci3)
    chk("fbq029_nhl_matches_sf_fn",
        float(np.max(np.abs(p3 - sf.fbq029_shadow_calibrate(pm[sel_nhl], sport="nhl", mode="joint")))) < 1e-12)
    chk("fbq029_nhl_look_name", res["registered_looks"][2]["look"] == "fbq029_nhl_all_dBrier_vs_model")
    chk("fbq029_nhl_look_n_306", res["registered_looks"][2]["n"] == 306)
    chk("fbq029_nhl_look_effect", res["registered_looks"][2]["effect"] == g3["dBrier_vs_model"])

    # --- Holm across 3 looks ---
    raw_ps = [res["registered_looks"][i]["raw_p"] for i in range(3)]
    adj = holm(raw_ps)
    for i in range(3):
        chk(f"holm_look{i+1}_matches", abs(adj[i] - res["registered_looks"][i]["holm_p"]) < 1e-6,
            f"{adj[i]} vs {res['registered_looks'][i]['holm_p']}")
    chk("holm_values", abs(adj[0] - 0.907002) < 1e-3 and abs(adj[1] - 0.907002) < 1e-3
        and abs(adj[2] - 0.965182) < 1e-3, adj)
    chk("no_confirmed_winner", all(not x["confirmed_shadow_fix_winner"] for x in res["registered_looks"]))
    chk("look1_neg_ns", res["registered_looks"][0]["effect"] < 0 and res["registered_looks"][0]["ci"][1] > 0)
    chk("look2_pos_ns", res["registered_looks"][1]["effect"] > 0 and res["registered_looks"][1]["ci"][0] < 0)
    chk("look3_pos_ns", res["registered_looks"][2]["effect"] > 0 and res["registered_looks"][2]["ci"][0] < 0)

    # --- Descriptive overall ---
    ov = res["overall"]
    chk("overall_nba_n_1016", ov["nba"]["n"] == 1016 and ov["nba"]["games"] == 5)
    chk("overall_nhl_n_306", ov["nhl"]["n"] == 306 and ov["nhl"]["games"] == 7)
    chk("overall_pooled_n_1322", ov["pooled"]["n"] == 1322 and ov["pooled"]["games"] == 12)
    for key, mask in (("nba", sel_nba), ("nhl", sel_nhl), ("pooled", np.ones(len(df), bool))):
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
    chk("overall_pooled_hit_0.360817", abs(ov["pooled"]["hit"] - 0.360817) < 1e-6)
    chk("overall_pooled_mean_ask_0.374402", abs(ov["pooled"]["mean_ask"] - 0.374402) < 1e-6)
    chk("overall_pooled_mean_model_0.350955", abs(ov["pooled"]["mean_p_model"] - 0.350955) < 1e-6)
    chk("overall_pooled_brier_model_0.155925", abs(ov["pooled"]["brier_model"] - 0.155925) < 1e-6)
    chk("overall_pooled_brier_ask_0.149728", abs(ov["pooled"]["brier_ask"] - 0.149728) < 1e-6)
    chk("overall_pooled_dBrier_0.006197", abs(ov["pooled"]["dBrier_model_minus_ask"] - 0.006197) < 1e-6)
    chk("overall_nba_hit_0.385827", abs(ov["nba"]["hit"] - 0.385827) < 1e-6)
    chk("overall_nhl_hit_0.277778", abs(ov["nhl"]["hit"] - 0.277778) < 1e-6)
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi_re = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_pooled_roi_recomputed", abs(roi_re - ov["pooled"]["roi_kalshi_ceil"]) < 1e-5, roi_re)
    chk("overall_pooled_roi_-0.074667", abs(ov["pooled"]["roi_kalshi_ceil"] - (-0.074667)) < 1e-6)
    chk("overall_pooled_roi_cont_-0.063601", abs(ov["pooled"]["roi_continuous"] - (-0.063601)) < 1e-6)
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
    km_n = cluster_map([g for g, s in zip(gid, sp) if s == "nhl"])
    keys_n = list(km_n.keys())
    yn, asym, feen = y[sel_nhl], ask[sel_nhl], fee[sel_nhl]
    c_num_n = np.array([float(np.sum((yn - asym - feen)[km_n[g]])) for g in keys_n])
    c_den_n = np.array([float(np.sum((asym + feen)[km_n[g]])) for g in keys_n])
    rng_n = np.random.default_rng(SEED)
    idx_n = rng_n.integers(0, len(keys_n), size=(DRAWS, len(keys_n)))
    stn = c_num_n[idx_n].sum(axis=1) / c_den_n[idx_n].sum(axis=1)
    ci_roi_n = [round(float(np.quantile(stn, 0.025)), 6), round(float(np.quantile(stn, 0.975)), 6)]
    chk("overall_nhl_roi_ci_matches", ci_roi_n == ov["nhl"]["roi_kalshi_ceil_game_ci"],
        f"{ci_roi_n} vs {ov['nhl']['roi_kalshi_ceil_game_ci']}")

    # --- Bands ---
    band_n = sum(res["by_model_p_band"][k]["n"] for k in res["by_model_p_band"])
    chk("bands_sum_1322", band_n == 1322, band_n)
    chk("band_p_le_050_n_944", res["by_model_p_band"]["p<=0.50"]["n"] == 944)
    chk("band_050_080_n_259", res["by_model_p_band"]["0.50<p<=0.80"]["n"] == 259)
    chk("band_080_090_n_77", res["by_model_p_band"]["0.80<p<=0.90"]["n"] == 77)
    chk("band_p_gt_090_n_42", res["by_model_p_band"]["p>0.90"]["n"] == 42)
    for label, lo, hi in (("p<=0.50", 0.0, 0.50), ("0.50<p<=0.80", 0.50, 0.80),
                          ("0.80<p<=0.90", 0.80, 0.90), ("p>0.90", 0.90, 1.01)):
        sub = (pm > lo) & (pm <= hi)
        b = res["by_model_p_band"][label]
        chk(f"band_{label}_hit", abs(b["hit"] - float(np.mean(y[sub]))) < 1e-6)
        chk(f"band_{label}_mean_ask", abs(b["mean_ask"] - float(np.mean(ask[sub]))) < 1e-6)
        chk(f"band_{label}_brier_model", abs(b["brier_model"] - brier(y[sub], pm[sub])) < 1e-6)

    # --- By sport x market ---
    bsm = res["by_sport_market"]
    for label, exp_n, exp_games in (("nba|player_assists", 222, 5),
                                    ("nba|player_points", 244, 5),
                                    ("nba|player_rebounds", 256, 5),
                                    ("nba|player_threes", 294, 5),
                                    ("nhl|player_points", 306, 7)):
        spn, mkn = label.split("|")
        sub = (sp == spn) & (mkts == mkn)
        m = bsm[label]
        chk(f"sm_{label}_n_{exp_n}", m["n"] == exp_n and int(sub.sum()) == exp_n, m["n"])
        chk(f"sm_{label}_games_{exp_games}", m["games"] == exp_games, m["games"])
        chk(f"sm_{label}_hit", abs(m["hit"] - float(np.mean(y[sub]))) < 1e-6)
        chk(f"sm_{label}_mean_ask", abs(m["mean_ask"] - float(np.mean(ask[sub]))) < 1e-6)
        chk(f"sm_{label}_brier_model", abs(m["brier_model"] - brier(y[sub], pm[sub])) < 1e-6)

    # --- By tracker ---
    bt = res["by_tracker"]
    chk("tracker_in_n_777", bt["in_tracker"]["n"] == 777 and bt["in_tracker"]["games"] == 12)
    chk("tracker_not_n_545", bt["not_tracker"]["n"] == 545 and bt["not_tracker"]["games"] == 12)
    chk("tracker_in_hit_0.348777", abs(bt["in_tracker"]["hit"] - 0.348777) < 1e-6)
    chk("tracker_not_hit_0.377982", abs(bt["not_tracker"]["hit"] - 0.377982) < 1e-6)
    chk("tracker_in_hit_recomputed", abs(bt["in_tracker"]["hit"] - float(np.mean(y[trk.to_numpy()]))) < 1e-6)
    chk("tracker_not_hit_recomputed", abs(bt["not_tracker"]["hit"] - float(np.mean(y[~trk.to_numpy()]))) < 1e-6)

    # --- FBQ-191 descriptive ---
    f191 = res["fbq191_dec2026_adverse_selection_veto"]
    veto = (pm - ask) > 0.05
    chk("fbq191_total_1322", f191["pooled"]["n_total"] == 1322)
    chk("fbq191_kept", f191["pooled"]["n_kept"] == int((~veto).sum()), (f191["pooled"]["n_kept"], int((~veto).sum())))
    chk("fbq191_vetoed", f191["pooled"]["n_vetoed"] == int(veto.sum()), (f191["pooled"]["n_vetoed"], int(veto.sum())))
    chk("fbq191_kept_plus_vetoed_1322",
        f191["pooled"]["n_kept"] + f191["pooled"]["n_vetoed"] == 1322)
    chk("fbq191_kept_hit", abs(f191["pooled"]["kept"]["hit"] - float(np.mean(y[~veto]))) < 1e-6)
    chk("fbq191_vetoed_hit", abs(f191["pooled"]["vetoed"]["hit"] - float(np.mean(y[veto]))) < 1e-6)
    chk("fbq191_veto_rate", abs(f191["pooled"]["veto_rate"] - round(float(veto.mean()), 4)) < 1e-9)

    # --- FBQ-048 descriptive ---
    f048 = res["fbq048_dec2026_copula"]
    tail = df[df["model_p"] >= 0.90].copy()
    tail_games = tail["game_id"].nunique()
    for K in (5, 10):
        n_pseudo = f048[f"K={K}"]["n_pseudo_tickets"]
        exp = 0 if tail_games < K else None
        if exp == 0:
            chk(f"fbq048_k{K}_0", n_pseudo == 0, f048[f"K={K}"])
        else:
            chk(f"fbq048_k{K}_positive", n_pseudo > 0, f048[f"K={K}"])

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
    if pairs:
        key = "nba_pts_tpm_OO"
        if key in f190:
            chk("fbq190_n_pairs", f190[key]["n_pairs"] == len(pairs), (f190[key]["n_pairs"], len(pairs)))
            pj = np.array([p[0] for p in pairs])
            pi = np.array([p[1] for p in pairs])
            chk("fbq190_emp_hit", abs(f190[key]["empirical_joint_hit"] - float(pj.mean())) < 1e-6)
            chk("fbq190_ind", abs(f190[key]["mean_ind_ask_prod"] - float(pi.mean())) < 1e-6)
            chk("fbq190_brier_ind", abs(f190[key]["brier_ind"] - brier(pj, pi)) < 1e-6)
    else:
        chk("fbq190_no_pairs", f190.get("n_pairs", 0) == 0, f190)

    # --- GH-010 absent ---
    chk("gh010_n_0", res["gh010_dec2026_ncaab_real_ask"]["n"] == 0)

    # --- Ledger rows ---
    chk("ledger_rows_3", len(ledger) == 3, len(ledger))
    chk("ledger_sample_id_all", all(r["sample_id"] == SAMPLE_ID for r in ledger))
    chk("ledger_round_all_604", all(str(r["round"]) == "604" for r in ledger))
    want = ["fbq188_pooled_p080_099_dBrier_vs_model", "fbq029_nba_all_dBrier_vs_model",
            "fbq029_nhl_all_dBrier_vs_model"]
    chk("ledger_variant_names", [r["variant"] for r in ledger] == want, [r["variant"] for r in ledger])
    chk("ledger_ns", [r["n"] for r in ledger] == [119, 1016, 306], [r["n"] for r in ledger])
    chk("ledger_effects_match",
        abs(ledger[0]["effect"] - res["registered_looks"][0]["effect"]) < 1e-12
        and abs(ledger[1]["effect"] - res["registered_looks"][1]["effect"]) < 1e-12
        and abs(ledger[2]["effect"] - res["registered_looks"][2]["effect"]) < 1e-12)
    chk("ledger_cis_match",
        ledger[0]["ci"] == res["registered_looks"][0]["ci"]
        and ledger[1]["ci"] == res["registered_looks"][1]["ci"]
        and ledger[2]["ci"] == res["registered_looks"][2]["ci"])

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
