#!/usr/bin/env python3
"""Round 592 independent verification (off-box on Agent37).

Re-checks from the saved cohort CSV + extraction meta + preflight + result.json
+ ledger rows: panel counts, exclusions, settlement validation totals,
model/ask ranges, registered look effects/CIs/raw p/Holm, rule arithmetic
re-implemented independently (not via shadow_fixes for the shadow formulas),
descriptive metrics, and ledger rows.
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

SAMPLE_ID = "shadow_fixes_post_dec28_qtl_nba_nhl_yes_2026"
SEED = 20261302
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
    raw = pd.read_csv(IN_DIR / "legs_dec28_qtl_nba_nhl_yes.csv")
    meta = json.load(open(IN_DIR / "extract_592_meta.json"))
    pre = json.load(open(IN_DIR / "preflight_592.json"))
    res = json.load(open(IN_DIR / "result.json"))
    ledger = json.load(open(IN_DIR / "ledger_rows_592.json"))

    # --- cohort checks ---
    chk("raw_candidates_1156", len(raw) == 1156, len(raw))
    df = raw[raw["y"].notna()].copy()
    chk("matched_legs_1154", len(df) == 1154, len(df))
    chk("excluded_legs_2", int(raw["y"].isna().sum()) == 2, int(raw["y"].isna().sum()))
    er = raw[raw["y"].isna()]["exclude_reason"].value_counts().to_dict()
    chk("excluded_reasons_unmatched_2", er == {"unmatched_player": 2}, er)
    for c in ("ask", "model_p", "y", "line", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    chk("no_nan_in_matched_core", df[["ask", "model_p", "y", "cal_p"]].notna().all().all())
    chk("unique_tickers_1154", df["ticker"].nunique() == 1154, df["ticker"].nunique())
    chk("games_11", df["game_id"].nunique() == 11, df["game_id"].nunique())
    chk("date_single_dec28", sorted(df["date"].astype(str).unique()) == ["2026-12-28"],
        sorted(df["date"].astype(str).unique()))
    smc = df.groupby(["sport", "market"]).size().to_dict()
    chk("nba_assists_166", smc.get(("NBA", "player_assists")) == 166, smc.get(("NBA", "player_assists")))
    chk("nba_points_201", smc.get(("NBA", "player_points")) == 201, smc.get(("NBA", "player_points")))
    chk("nba_rebounds_225", smc.get(("NBA", "player_rebounds")) == 225, smc.get(("NBA", "player_rebounds")))
    chk("nba_threes_214", smc.get(("NBA", "player_threes")) == 214, smc.get(("NBA", "player_threes")))
    chk("nhl_points_348", smc.get(("NHL", "player_points")) == 348, smc.get(("NHL", "player_points")))
    chk("sport_counts_nba_806", int((df["sport"] == "NBA").sum()) == 806, int((df["sport"] == "NBA").sum()))
    chk("sport_counts_nhl_348", int((df["sport"] == "NHL").sum()) == 348, int((df["sport"] == "NHL").sum()))
    chk("side_all_yes", (df["side"].astype(str).str.lower() == "yes").all())
    chk("y_ones_424", int(df["y"].sum()) == 424, int(df["y"].sum()))
    chk("y_mean_0.367418", abs(float(df["y"].mean()) - 0.367418) < 1e-6, float(df["y"].mean()))
    chk("ask_min_0.02", abs(df["ask"].min() - 0.02) < 1e-9, df["ask"].min())
    chk("ask_max_0.99", abs(df["ask"].max() - 0.99) < 1e-9, df["ask"].max())
    chk("model_p_min_0.01", abs(df["model_p"].min() - 0.01) < 1e-9, df["model_p"].min())
    chk("model_p_max_0.99", abs(df["model_p"].max() - 0.99) < 1e-9, df["model_p"].max())
    chk("ask_in_0_1", bool(((df["ask"] > 0) & (df["ask"] < 1)).all()))
    chk("model_p_in_0_1", bool(((df["model_p"] > 0) & (df["model_p"] < 1)).all()))
    chk("line_min_0.5", abs(df["line"].min() - 0.5) < 1e-9, df["line"].min())
    chk("line_max_39.5", abs(df["line"].max() - 39.5) < 1e-9, df["line"].max())
    chk("lines_half_integer", bool((np.abs(2 * df["line"] - np.round(2 * df["line"])) < 1e-9).all()))
    pref = df["ticker"].str.extract(r"^(KX[A-Z0-9]+)-")[0].value_counts().to_dict()
    chk("tickers_nhl_348", pref.get("KXNHLPTS") == 348, pref.get("KXNHLPTS"))
    chk("tickers_reb_225", pref.get("KXNBAREB") == 225, pref.get("KXNBAREB"))
    chk("tickers_3pt_214", pref.get("KXNBA3PT") == 214, pref.get("KXNBA3PT"))
    chk("tickers_pts_201", pref.get("KXNBAPTS") == 201, pref.get("KXNBAPTS"))
    chk("tickers_ast_166", pref.get("KXNBAAST") == 166, pref.get("KXNBAAST"))
    chk("tickers_26dec28_all", bool(df["ticker"].str.contains("-26DEC28").all()))
    src = df["model_source"].astype(str).value_counts().to_dict()
    chk("source_nba_glm_380", src.get("nba-p0-cv-selected|v3_glm") == 380, src.get("nba-p0-cv-selected|v3_glm"))
    chk("source_nba_emp_426", src.get("nba-p0-cv-selected|v3_glm_empirical") == 426, src.get("nba-p0-cv-selected|v3_glm_empirical"))
    chk("source_nhl_glm_348", src.get("nhl-p0-cv-selected|v3_glm") == 348, src.get("nhl-p0-cv-selected|v3_glm"))
    trk = df["in_tracker"].astype(str).str.lower().isin(["true", "1"])
    chk("in_tracker_709", int(trk.sum()) == 709, int(trk.sum()))
    chk("not_tracker_445", int((~trk).sum()) == 445, int((~trk).sum()))
    chk("settled_yes_eq_y", bool((pd.to_numeric(df["settled_yes"], errors="coerce") == df["y"]).all()))
    chk("cal_p_eq_model_p", bool((np.abs(df["cal_p"] - df["model_p"]) < 1e-12).all()))
    chk("minutes_to_tip_positive", bool((pd.to_numeric(df["minutes_to_tip"], errors="coerce") > 0).all()))

    # --- meta / preflight checks ---
    chk("meta_snapshots_600", meta["snapshot_files_scanned"] == 600, meta["snapshot_files_scanned"])
    chk("meta_candidates_1156", meta["candidate_unscored_yes_tickers"] == 1156, meta["candidate_unscored_yes_tickers"])
    chk("meta_candidate_games_11", meta["candidate_games"] == 11, meta["candidate_games"])
    chk("meta_candidate_in_tracker_711", meta["candidate_in_tracker"] == 711, meta["candidate_in_tracker"])
    chk("meta_candidate_not_tracker_445", meta["candidate_not_tracker"] == 445, meta["candidate_not_tracker"])
    chk("meta_settled_1154", meta["settled_binary_legs"] == 1154, meta["settled_binary_legs"])
    chk("meta_settled_tickers_1154", meta["settled_tickers"] == 1154, meta["settled_tickers"])
    chk("meta_settled_games_11", meta["settled_games"] == 11, meta["settled_games"])
    chk("meta_y_ones_424", meta["y_ones"] == 424, meta["y_ones"])
    chk("meta_y_mean_0.367418", abs(meta["y_mean"] - 0.367418) < 1e-6, meta["y_mean"])
    chk("meta_band_98", meta["band_080_099"] == 98, meta["band_080_099"])
    chk("meta_exclusion_reasons", meta["exclusion_reasons"] == {"unmatched_player": 2}, meta["exclusion_reasons"])
    chk("meta_grading_files_11", len(meta["grading_files"]) == 11, len(meta["grading_files"]))
    sv = meta["settlement_validation_round550"]
    chk("validation_available", sv.get("available") is True, sv.get("available"))
    chk("validation_rows_791", sv.get("rows_input") == 791, sv.get("rows_input"))
    chk("validation_mapped_791", sv.get("mapped") == 791, sv.get("mapped"))
    chk("validation_agree_791", sv.get("agree") == 791, sv.get("agree"))
    chk("validation_mismatches_0", sv.get("mismatches") == 0, sv.get("mismatches"))
    chk("preflight_union_81185", pre["exclusion_union_size"] == 81185, pre["exclusion_union_size"])
    chk("preflight_overlap_0", pre["qtl_yes_in_scored_union"] == 0, pre["qtl_yes_in_scored_union"])
    chk("preflight_yes_1156", pre["eligible_yes_side_tickers"] == 1156, pre["eligible_yes_side_tickers"])
    chk("preflight_both_1156", pre["eligible_tickers_both_sides"] == 1156, pre["eligible_tickers_both_sides"])
    chk("preflight_dec28_rows_62340", pre["dec28_rows_scan"] == 62340, pre["dec28_rows_scan"])
    chk("preflight_pretip_rows_39292", pre["eligible_pregame_pretip_rows_both_sides"] == 39292,
        pre["eligible_pregame_pretip_rows_both_sides"])
    chk("preflight_ft_results_0", pre["ft_results_26dec28_lines"] == 0, pre["ft_results_26dec28_lines"])
    chk("preflight_candidates_1156", pre["candidates_unscored_yes"] == 1156, pre["candidates_unscored_yes"])
    chk("preflight_games_11", pre["candidates_games"] == 11, pre["candidates_games"])
    chk("preflight_in_tracker_711", pre["candidates_in_tracker"] == 711, pre["candidates_in_tracker"])
    chk("preflight_not_tracker_445", pre["candidates_not_tracker"] == 445, pre["candidates_not_tracker"])
    chk("preflight_band_98", pre["model_p_bands"]["0.80<=p<=0.99"] == 98, pre["model_p_bands"]["0.80<=p<=0.99"])

    # --- result data_meta / counters ---
    dm = res["data_meta"]
    chk("data_meta_dedup_1156", dm["dedup_candidates"] == 1156, dm["dedup_candidates"])
    chk("data_meta_settled_1154", dm["settled_binary_legs"] == 1154)
    chk("data_meta_games_11", dm["games"] == 11)
    chk("data_meta_dates", dm["dates"] == ["2026-12-28"], dm["dates"])
    chk("data_meta_sport_counts", dm["sport_counts"] == {"nba": 806, "nhl": 348}, dm["sport_counts"])
    chk("data_meta_sport_market_counts",
        dm["sport_market_counts"] == {"nba|player_assists": 166, "nba|player_points": 201,
                                      "nba|player_rebounds": 225, "nba|player_threes": 214,
                                      "nhl|player_points": 348}, dm["sport_market_counts"])
    chk("data_meta_side_yes", dm["side_counts"] == {"yes": 1154}, dm["side_counts"])
    chk("data_meta_y_ones_424", dm["y_ones"] == 424)
    chk("data_meta_y_mean", abs(dm["y_mean"] - 0.367418) < 1e-6, dm["y_mean"])
    chk("data_meta_in_tracker_709", dm["in_tracker"] == 709)
    chk("data_meta_not_tracker_445", dm["not_tracker"] == 445)
    chk("exposed_n_1154", res["exposed_n"] == 1154)
    chk("prospective_n_0", res["prospective_n"] == 0)
    chk("held_out_oos_0", res["held_out_oos"] == 0)
    chk("clock_snapshots_0", res["clock_snapshots"] == 0)
    chk("promotions_0", res["promotions"] == 0)
    chk("sample_id_exact", res["sample_id"] == SAMPLE_ID, res["sample_id"])
    chk("seed_20261302", res["bootstrap_seed"] == SEED)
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

    # --- Look 1: FBQ-188/202 prior-fit transfer 80-99% band (nba 0.86,-0.08,0.79; nhl 0.89,-0.05,0.79) ---
    sel1 = (pm >= 0.80) & (pm <= 0.99)
    params188 = {"nba": (0.86, -0.08, 0.79), "nhl": (0.89, -0.05, 0.79)}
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
    g1 = res["fbq188_fbq202_dec2026_real_ask"]["pooled"]
    chk("fbq188_n_98", int(sel1.sum()) == 98 and g1["n"] == 98, int(sel1.sum()))
    chk("fbq188_games_4", g1["games"] == 4, g1["games"])
    chk("fbq188_mean_shadow_0.852724", abs(float(np.mean(p1)) - 0.852724) < 1e-5, float(np.mean(p1)))
    chk("fbq188_brier_shadow_0.075979", abs(brier(y[sel1], p1) - 0.075979) < 1e-6, brier(y[sel1], p1))
    chk("fbq188_brier_model_0.074256", abs(brier(y[sel1], pm[sel1]) - 0.074256) < 1e-6, brier(y[sel1], pm[sel1]))
    db1 = (y[sel1] - p1) ** 2 - (y[sel1] - pm[sel1]) ** 2
    chk("fbq188_dBrier_0.001723", abs(float(np.mean(db1)) - 0.001723) < 1e-6, float(np.mean(db1)))
    chk("fbq188_dBrier_matches_result", abs(float(np.mean(db1)) - g1["dBrier_vs_model"]) < 1e-6)
    ci1 = boot_ci(db1, [gid[i] for i in np.where(sel1)[0]])
    chk("fbq188_ci_none", ci1 is None and g1["dBrier_game_ci"] is None, f"{ci1} vs {g1['dBrier_game_ci']}")
    chk("fbq188_raw_p_none", g1["_dBrier_p"] is None, g1["_dBrier_p"])
    chk("fbq188_look_name", res["registered_looks"][0]["look"] == "fbq188_pooled_p080_099_dBrier_vs_model")
    chk("fbq188_look_n_98", res["registered_looks"][0]["n"] == 98)
    chk("fbq188_look_effect", res["registered_looks"][0]["effect"] == g1["dBrier_vs_model"])

    # --- Look 2: FBQ-029 NBA static Platt slope 0.91 / intercept -0.06 ---
    sel_nba = sp == "nba"
    p2 = sigmoid(0.91 * logit(pm[sel_nba]) - 0.06)
    p2 = np.clip(p2, 1e-6, 1 - 1e-6)
    g2 = res["fbq029_dec2026_real_ask"]["nba"]
    chk("fbq029_nba_n_806", g2["n"] == 806 and int(sel_nba.sum()) == 806, g2["n"])
    chk("fbq029_nba_games_4", g2["games"] == 4, g2["games"])
    chk("fbq029_nba_mean_shadow_0.385944", abs(float(np.mean(p2)) - 0.385944) < 1e-5, float(np.mean(p2)))
    chk("fbq029_nba_brier_shadow_0.159224", abs(brier(y[sel_nba], p2) - 0.159224) < 1e-6, brier(y[sel_nba], p2))
    chk("fbq029_nba_brier_model_0.158503", abs(brier(y[sel_nba], pm[sel_nba]) - 0.158503) < 1e-6)
    chk("fbq029_nba_ll_shadow_0.484764", abs(ll(y[sel_nba], p2) - 0.484764) < 1e-6, ll(y[sel_nba], p2))
    db2 = (y[sel_nba] - p2) ** 2 - (y[sel_nba] - pm[sel_nba]) ** 2
    chk("fbq029_nba_dBrier_0.000721", abs(float(np.mean(db2)) - 0.000721) < 1e-6, float(np.mean(db2)))
    chk("fbq029_nba_dBrier_matches_result", abs(float(np.mean(db2)) - g2["dBrier_vs_model"]) < 1e-6)
    ci2 = boot_ci(db2, [gid[i] for i in np.where(sel_nba)[0]])
    chk("fbq029_nba_ci_none", ci2 is None and g2["dBrier_game_ci"] is None,
        f"{ci2} vs {g2['dBrier_game_ci']}")
    chk("fbq029_nba_raw_p_none", g2["_dBrier_p"] is None)
    pc1 = np.clip(p2, 1e-6, 1 - 1e-6)
    pc0 = np.clip(pm[sel_nba], 1e-6, 1 - 1e-6)
    dll2 = -(y[sel_nba] * np.log(pc1) + (1 - y[sel_nba]) * np.log(1 - pc1)) \
        + (y[sel_nba] * np.log(pc0) + (1 - y[sel_nba]) * np.log(1 - pc0))
    chk("fbq029_nba_dLL_0.002173", abs(float(np.mean(dll2)) - 0.002173) < 1e-6, float(np.mean(dll2)))
    chk("fbq029_nba_dLL_matches_result", abs(float(np.mean(dll2)) - g2["dLL_vs_model"]) < 1e-6)
    chk("fbq029_nba_matches_sf_fn",
        float(np.max(np.abs(p2 - sf.fbq029_shadow_calibrate(pm[sel_nba], sport="nba", mode="joint")))) < 1e-12)
    chk("fbq029_nba_look_name", res["registered_looks"][1]["look"] == "fbq029_nba_all_dBrier_vs_model")
    chk("fbq029_nba_look_n_806", res["registered_looks"][1]["n"] == 806)
    chk("fbq029_nba_look_effect", res["registered_looks"][1]["effect"] == g2["dBrier_vs_model"])

    # --- Look 3: FBQ-029 NHL static Platt slope 0.93 / intercept -0.04 ---
    sel_nhl = sp == "nhl"
    p3 = sigmoid(0.93 * logit(pm[sel_nhl]) - 0.04)
    p3 = np.clip(p3, 1e-6, 1 - 1e-6)
    g3 = res["fbq029_dec2026_real_ask"]["nhl"]
    chk("fbq029_nhl_n_348", g3["n"] == 348 and int(sel_nhl.sum()) == 348, g3["n"])
    chk("fbq029_nhl_games_7", g3["games"] == 7, g3["games"])
    chk("fbq029_nhl_mean_shadow_0.23898", abs(float(np.mean(p3)) - 0.23898) < 1e-5, float(np.mean(p3)))
    chk("fbq029_nhl_brier_shadow_0.142168", abs(brier(y[sel_nhl], p3) - 0.142168) < 1e-6, brier(y[sel_nhl], p3))
    chk("fbq029_nhl_brier_model_0.141388", abs(brier(y[sel_nhl], pm[sel_nhl]) - 0.141388) < 1e-6)
    chk("fbq029_nhl_ll_shadow_0.431261", abs(ll(y[sel_nhl], p3) - 0.431261) < 1e-6, ll(y[sel_nhl], p3))
    db3 = (y[sel_nhl] - p3) ** 2 - (y[sel_nhl] - pm[sel_nhl]) ** 2
    chk("fbq029_nhl_dBrier_0.00078", abs(float(np.mean(db3)) - 0.00078) < 1e-6, float(np.mean(db3)))
    chk("fbq029_nhl_dBrier_matches_result", abs(float(np.mean(db3)) - g3["dBrier_vs_model"]) < 1e-6)
    ci3 = boot_ci(db3, [gid[i] for i in np.where(sel_nhl)[0]])
    chk("fbq029_nhl_ci_matches", ci3 == g3["dBrier_game_ci"], f"{ci3} vs {g3['dBrier_game_ci']}")
    chk("fbq029_nhl_ci_expected", ci3 == [-0.000157, 0.001392], ci3)
    chk("fbq029_nhl_ci_crosses_0", ci3 is not None and ci3[0] < 0 < ci3[1], ci3)
    pv3 = boot_p(db3, [gid[i] for i in np.where(sel_nhl)[0]])
    chk("fbq029_nhl_raw_p_matches", abs(pv3 - g3["_dBrier_p"]) < 1e-9, f"{pv3} vs {g3['_dBrier_p']}")
    chk("fbq029_nhl_raw_p_0.055625", abs(pv3 - 0.05562511195332525) < 1e-9, pv3)
    pc1 = np.clip(p3, 1e-6, 1 - 1e-6)
    pc0 = np.clip(pm[sel_nhl], 1e-6, 1 - 1e-6)
    dll3 = -(y[sel_nhl] * np.log(pc1) + (1 - y[sel_nhl]) * np.log(1 - pc1)) \
        + (y[sel_nhl] * np.log(pc0) + (1 - y[sel_nhl]) * np.log(1 - pc0))
    chk("fbq029_nhl_dLL_0.003126", abs(float(np.mean(dll3)) - 0.003126) < 1e-6, float(np.mean(dll3)))
    chk("fbq029_nhl_dLL_ci_matches",
        boot_ci(dll3, [gid[i] for i in np.where(sel_nhl)[0]]) == g3["dLL_game_ci"])
    chk("fbq029_nhl_matches_sf_fn",
        float(np.max(np.abs(p3 - sf.fbq029_shadow_calibrate(pm[sel_nhl], sport="nhl", mode="joint")))) < 1e-12)
    chk("fbq029_nhl_look_name", res["registered_looks"][2]["look"] == "fbq029_nhl_all_dBrier_vs_model")
    chk("fbq029_nhl_look_n_348", res["registered_looks"][2]["n"] == 348)
    chk("fbq029_nhl_look_effect", res["registered_looks"][2]["effect"] == g3["dBrier_vs_model"])

    # --- Holm across 3 looks ---
    raw_ps = [res["registered_looks"][i]["raw_p"] for i in range(3)]
    adj = holm(raw_ps)
    for i in range(3):
        chk(f"holm_look{i+1}_matches", abs(adj[i] - res["registered_looks"][i]["holm_p"]) < 1e-6,
            f"{adj[i]} vs {res['registered_looks'][i]['holm_p']}")
    chk("holm_values", abs(adj[0] - 1.0) < 1e-9 and abs(adj[1] - 1.0) < 1e-9
        and abs(adj[2] - 0.166875) < 1e-6, adj)
    chk("no_confirmed_winner", all(not x["confirmed_shadow_fix_winner"] for x in res["registered_looks"]))
    chk("no_look_negative_sig", all(not (x["effect"] is not None and x["effect"] < 0)
                                    for x in res["registered_looks"]))

    # --- Descriptive overall ---
    ov = res["overall"]
    chk("overall_nba_n_806", ov["nba"]["n"] == 806 and ov["nba"]["games"] == 4)
    chk("overall_nhl_n_348", ov["nhl"]["n"] == 348 and ov["nhl"]["games"] == 7)
    chk("overall_pooled_n_1154", ov["pooled"]["n"] == 1154 and ov["pooled"]["games"] == 11)
    for key, mask in (("nba", sel_nba), ("nhl", sel_nhl), ("pooled", np.ones(len(df), bool))):
        o = ov[key]
        chk(f"overall_{key}_hit", abs(o["hit"] - float(np.mean(y[mask]))) < 1e-6)
        chk(f"overall_{key}_mean_ask", abs(o["mean_ask"] - float(np.mean(ask[mask]))) < 1e-6)
        chk(f"overall_{key}_mean_model", abs(o["mean_p_model"] - float(np.mean(pm[mask]))) < 1e-6)
        chk(f"overall_{key}_brier_model", abs(o["brier_model"] - brier(y[mask], pm[mask])) < 1e-6)
        chk(f"overall_{key}_brier_ask", abs(o["brier_ask"] - brier(y[mask], ask[mask])) < 1e-6)
        chk(f"overall_{key}_dBrier_m_minus_a",
            abs(o["dBrier_model_minus_ask"] - (brier(y[mask], pm[mask]) - brier(y[mask], ask[mask]))) < 1e-6)
    chk("overall_nba_hit_0.409429", abs(ov["nba"]["hit"] - 0.409429) < 1e-6)
    chk("overall_nhl_hit_0.270115", abs(ov["nhl"]["hit"] - 0.270115) < 1e-6)
    chk("overall_pooled_hit_0.367418", abs(ov["pooled"]["hit"] - 0.367418) < 1e-6)
    chk("overall_pooled_mean_ask_0.370737", abs(ov["pooled"]["mean_ask"] - 0.370737) < 1e-6)
    chk("overall_pooled_mean_model_0.344265", abs(ov["pooled"]["mean_p_model"] - 0.344265) < 1e-6)
    chk("overall_pooled_brier_model_0.153342", abs(ov["pooled"]["brier_model"] - 0.153342) < 1e-6)
    chk("overall_pooled_brier_ask_0.149214", abs(ov["pooled"]["brier_ask"] - 0.149214) < 1e-6)
    chk("overall_nba_brier_model_0.158503", abs(ov["nba"]["brier_model"] - 0.158503) < 1e-6)
    chk("overall_nhl_brier_model_0.141388", abs(ov["nhl"]["brier_model"] - 0.141388) < 1e-6)
    chk("overall_pooled_dBrier_0.004128", abs(ov["pooled"]["dBrier_model_minus_ask"] - 0.004128) < 1e-6)
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi_re = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_pooled_roi_recomputed", abs(roi_re - ov["pooled"]["roi_kalshi_ceil"]) < 1e-5, roi_re)
    chk("overall_pooled_roi_-0.049306", abs(ov["pooled"]["roi_kalshi_ceil"] - (-0.049306)) < 1e-6)
    chk("overall_pooled_roi_cont_-0.037601", abs(ov["pooled"]["roi_continuous"] - (-0.037601)) < 1e-6)
    # game-cluster ROI CI: bootstrap ratio by game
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
    chk("bands_sum_1154", band_n == 1154, band_n)
    chk("band_p_le_050_n_821", res["by_model_p_band"]["p<=0.50"]["n"] == 821)
    chk("band_050_080_n_235", res["by_model_p_band"]["0.50<p<=0.80"]["n"] == 235)
    chk("band_080_090_n_69", res["by_model_p_band"]["0.80<p<=0.90"]["n"] == 69)
    chk("band_p_gt_090_n_29", res["by_model_p_band"]["p>0.90"]["n"] == 29)
    for label, lo, hi in (("p<=0.50", 0.0, 0.50), ("0.50<p<=0.80", 0.50, 0.80),
                          ("0.80<p<=0.90", 0.80, 0.90), ("p>0.90", 0.90, 1.01)):
        sub = (pm > lo) & (pm <= hi)
        b = res["by_model_p_band"][label]
        chk(f"band_{label}_hit", abs(b["hit"] - float(np.mean(y[sub]))) < 1e-6)
        chk(f"band_{label}_mean_ask", abs(b["mean_ask"] - float(np.mean(ask[sub]))) < 1e-6)
        chk(f"band_{label}_brier_model", abs(b["brier_model"] - brier(y[sub], pm[sub])) < 1e-6)
    chk("band_p_le_050_hit_0.211937", abs(res["by_model_p_band"]["p<=0.50"]["hit"] - 0.211937) < 1e-6)
    chk("band_050_080_hit_0.680851", abs(res["by_model_p_band"]["0.50<p<=0.80"]["hit"] - 0.680851) < 1e-6)
    chk("band_080_090_hit_0.884058", abs(res["by_model_p_band"]["0.80<p<=0.90"]["hit"] - 0.884058) < 1e-6)
    chk("band_gt_090_hit_1.0", abs(res["by_model_p_band"]["p>0.90"]["hit"] - 1.0) < 1e-6)

    # --- By sport x market ---
    bsm = res["by_sport_market"]
    for label, exp_n, exp_hit in (("nba|player_assists", 166, 0.439759),
                                  ("nba|player_points", 201, 0.402985),
                                  ("nba|player_rebounds", 225, 0.444444),
                                  ("nba|player_threes", 214, 0.35514),
                                  ("nhl|player_points", 348, 0.270115)):
        spn, mkn = label.split("|")
        sub = (sp == spn) & (mkts == mkn)
        m = bsm[label]
        chk(f"sm_{label}_n_{exp_n}", m["n"] == exp_n and int(sub.sum()) == exp_n, m["n"])
        chk(f"sm_{label}_hit", abs(m["hit"] - exp_hit) < 1e-6 and abs(m["hit"] - float(np.mean(y[sub]))) < 1e-6)
        chk(f"sm_{label}_mean_ask", abs(m["mean_ask"] - float(np.mean(ask[sub]))) < 1e-6)
        chk(f"sm_{label}_brier_model", abs(m["brier_model"] - brier(y[sub], pm[sub])) < 1e-6)
    chk("sm_nba_games_4", all(bsm[f"nba|{k}"]["games"] == 4 for k in
                              ("player_assists", "player_points", "player_rebounds", "player_threes")))
    chk("sm_nhl_games_7", bsm["nhl|player_points"]["games"] == 7)

    # --- By tracker ---
    bt = res["by_tracker"]
    chk("tracker_in_n_709", bt["in_tracker"]["n"] == 709 and bt["in_tracker"]["games"] == 11)
    chk("tracker_not_n_445", bt["not_tracker"]["n"] == 445 and bt["not_tracker"]["games"] == 11)
    chk("tracker_in_hit_0.35543", abs(bt["in_tracker"]["hit"] - 0.35543) < 1e-6)
    chk("tracker_not_hit_0.386517", abs(bt["not_tracker"]["hit"] - 0.386517) < 1e-6)
    chk("tracker_in_hit_recomputed", abs(bt["in_tracker"]["hit"] - float(np.mean(y[trk.to_numpy()]))) < 1e-6)
    chk("tracker_not_hit_recomputed", abs(bt["not_tracker"]["hit"] - float(np.mean(y[~trk.to_numpy()]))) < 1e-6)

    # --- FBQ-191 descriptive ---
    f191 = res["fbq191_dec2026_adverse_selection_veto"]
    veto = (pm - ask) > 0.05
    chk("fbq191_total_1154", f191["pooled"]["n_total"] == 1154)
    chk("fbq191_kept_1077", f191["pooled"]["n_kept"] == 1077 == int((~veto).sum()),
        (f191["pooled"]["n_kept"], int((~veto).sum())))
    chk("fbq191_vetoed_77", f191["pooled"]["n_vetoed"] == 77 == int(veto.sum()),
        (f191["pooled"]["n_vetoed"], int(veto.sum())))
    chk("fbq191_kept_plus_vetoed_1154", f191["pooled"]["n_kept"] + f191["pooled"]["n_vetoed"] == 1154)
    chk("fbq191_kept_hit_0.364903", abs(f191["pooled"]["kept"]["hit"] - 0.364903) < 1e-6)
    chk("fbq191_vetoed_hit_0.402597", abs(f191["pooled"]["vetoed"]["hit"] - 0.402597) < 1e-6)
    chk("fbq191_nba_734_72", f191["nba"]["n_kept"] == 734 and f191["nba"]["n_vetoed"] == 72)
    chk("fbq191_nhl_343_5", f191["nhl"]["n_kept"] == 343 and f191["nhl"]["n_vetoed"] == 5)
    chk("fbq191_veto_rate_0.0667", abs(f191["pooled"]["veto_rate"] - 0.0667) < 1e-9)

    # --- FBQ-048 descriptive (single date; <K games in tail) ---
    f048 = res["fbq048_dec2026_copula"]
    chk("fbq048_k5_0", f048["K=5"]["n_pseudo_tickets"] == 0, f048["K=5"])
    chk("fbq048_k10_0", f048["K=10"]["n_pseudo_tickets"] == 0, f048["K=10"])
    tail_games = df[df["model_p"] >= 0.90]["game_id"].nunique()
    chk("fbq048_tail_games_4", tail_games == 4, tail_games)

    # --- FBQ-190 descriptive ---
    f190 = res["fbq190_dec2026_nba_cores"]["nba_pts_tpm_OO"]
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
    chk("fbq190_n_pairs_44", f190["n_pairs"] == 44 and len(pairs) == 44, (f190["n_pairs"], len(pairs)))
    chk("fbq190_games_4", f190["games"] == 4)
    chk("fbq190_dates_1", f190["dates"] == 1)
    pj = np.array([p[0] for p in pairs])
    pi = np.array([p[1] for p in pairs])
    chk("fbq190_emp_hit_0.318182", abs(f190["empirical_joint_hit"] - float(pj.mean())) < 1e-6
        and abs(f190["empirical_joint_hit"] - 0.318182) < 1e-6)
    chk("fbq190_ind_0.235436", abs(f190["mean_ind_ask_prod"] - float(pi.mean())) < 1e-6
        and abs(f190["mean_ind_ask_prod"] - 0.235436) < 1e-6)
    chk("fbq190_lift_1.3515", abs(f190["empirical_lift_vs_ind"] - 1.3515) < 1e-4)
    chk("fbq190_brier_ind_0.214516", abs(f190["brier_ind"] - brier(pj, pi)) < 1e-6)
    chk("fbq190_brier_fbq_0.20637", abs(f190["brier_fbq190"] - 0.20637) < 1e-6)
    chk("fbq190_p_joint_0.352959", abs(f190["mean_fbq190_p_joint"] - 0.352959) < 1e-5)

    # --- GH-010 absent ---
    chk("gh010_n_0", res["gh010_dec2026_ncaab_real_ask"]["n"] == 0)

    # --- Ledger rows ---
    chk("ledger_rows_3", len(ledger) == 3, len(ledger))
    chk("ledger_sample_id_all", all(r["sample_id"] == SAMPLE_ID for r in ledger))
    chk("ledger_round_all_592", all(str(r["round"]) == "592" for r in ledger))
    want = ["fbq188_pooled_p080_099_dBrier_vs_model", "fbq029_nba_all_dBrier_vs_model",
            "fbq029_nhl_all_dBrier_vs_model"]
    chk("ledger_variant_names", [r["variant"] for r in ledger] == want, [r["variant"] for r in ledger])
    chk("ledger_effects_match",
        ledger[0]["effect"] is None and ledger[1]["effect"] is None
        and abs(ledger[2]["effect"] - 0.00078) < 1e-9)
    chk("ledger_cis_match",
        ledger[0]["ci"] is None and ledger[1]["ci"] is None
        and ledger[2]["ci"] == [-0.000157, 0.001392])
    chk("ledger_ns", [r["n"] for r in ledger] == [98, 806, 348], [r["n"] for r in ledger])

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
