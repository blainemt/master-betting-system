#!/usr/bin/env python3
"""Round 591 independent verification (off-box on Agent37).

Re-checks from the saved cohort CSV + extraction meta + result.json + ledger rows:
panel counts, exclusions, settlement validation totals, model/ask ranges,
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
SAMPLE_ID = "shadow_fixes_post_dec28_qtl_ncaab_tracker_yes_2026"
SEED = 20261301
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
    raw = pd.read_csv(IN_DIR / "legs_dec28_qtl_ncaab_tracker.csv")
    meta = json.load(open(IN_DIR / "extract_591_meta.json"))
    res = json.load(open(IN_DIR / "result.json"))
    ledger = json.load(open(IN_DIR / "ledger_rows_591.json"))

    # --- cohort checks ---
    chk("raw_candidates_309", len(raw) == 309, len(raw))
    df = raw[raw["matched"] == 1].copy()
    chk("matched_legs_309", len(df) == 309, len(df))
    chk("excluded_legs_0", int((raw["matched"] == 0).sum()) == 0, int((raw["matched"] == 0).sum()))
    er = raw[raw["matched"] == 0]["exclude_reason"].value_counts().to_dict()
    chk("excluded_reasons_empty", er == {}, er)
    for c in ("ask", "model_p", "y", "line", "stat_value", "cal_p"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    chk("no_nan_in_matched_core", df[["ask", "model_p", "y", "cal_p"]].notna().all().all())
    chk("unique_tickers_309", df["ticker"].nunique() == 309, df["ticker"].nunique())
    chk("games_19", df["game_id"].nunique() == 19, df["game_id"].nunique())
    chk("date_single_dec28", sorted(df["date"].astype(str).unique()) == ["2026-12-28"],
        sorted(df["date"].astype(str).unique()))
    smc = df.groupby(["sport", "market"]).size().to_dict()
    chk("market_counts_moneyline_5", smc.get(("ncaab", "moneyline")) == 5, smc.get(("ncaab", "moneyline")))
    chk("market_counts_spread_142", smc.get(("ncaab", "spread")) == 142, smc.get(("ncaab", "spread")))
    chk("market_counts_total_162", smc.get(("ncaab", "total")) == 162, smc.get(("ncaab", "total")))
    chk("sport_all_ncaab", (df["sport"].astype(str).str.lower() == "ncaab").all())
    chk("side_all_yes", (df["side"].astype(str).str.lower() == "yes").all())
    chk("y_ones_189", int(df["y"].sum()) == 189, int(df["y"].sum()))
    chk("y_mean_0.61165", abs(float(df["y"].mean()) - 0.61165) < 1e-6, float(df["y"].mean()))
    chk("ask_min_0.02", abs(df["ask"].min() - 0.02) < 1e-9, df["ask"].min())
    chk("ask_max_0.99", abs(df["ask"].max() - 0.99) < 1e-9, df["ask"].max())
    chk("model_p_min_0.01", abs(df["model_p"].min() - 0.01) < 1e-9, df["model_p"].min())
    chk("model_p_max_0.99", abs(df["model_p"].max() - 0.99) < 1e-9, df["model_p"].max())
    chk("ask_in_0_1", bool(((df["ask"] > 0) & (df["ask"] < 1)).all()))
    chk("model_p_in_0_1", bool(((df["model_p"] > 0) & (df["model_p"] < 1)).all()))
    chk("ticker_series_ok", bool(df["ticker"].str.match(r"^KXNCAAM(BGAME|BSPREAD|BTOTAL)-26DEC28").all()))
    chk("model_source_single", sorted(df["model_source"].astype(str).unique()) ==
        ["ncaab_shadow:cbb_track_travel_v1_2026-11-30"])
    chk("spread_lines_142", int(df[df["market"] == "spread"]["line"].notna().sum()) == 142)
    chk("total_lines_162", int(df[df["market"] == "total"]["line"].notna().sum()) == 162)
    chk("moneyline_no_line_5", int(df[df["market"] == "moneyline"]["line"].isna().sum()) == 5)
    chk("meta_overlap_0", meta["overlap_with_scored_union"] == 0, meta["overlap_with_scored_union"])
    chk("meta_union_80876", meta["exclusion_set_union_size"] == 80876, meta["exclusion_set_union_size"])
    chk("meta_snapshots_600", meta["quote_snapshots_scanned"] == 600, meta["quote_snapshots_scanned"])
    chk("meta_valid_yes_523", meta["valid_yes_rows_dec28_ncaab"] == 523, meta["valid_yes_rows_dec28_ncaab"])
    sv = meta["settlement_validation"]
    tot_rows = sum(v["rows"] for v in sv.values())
    tot_match = sum(v["matches_y"] for v in sv.values())
    chk("validation_total_rows_1466", tot_rows == 1466, tot_rows)
    chk("validation_total_matches_1466", tot_match == 1466, tot_match)
    chk("validation_no_mismatch", all(v["details"].get("mismatch", 0) == 0 for v in sv.values()))
    chk("validation_r555_1131", sum(v["rows"] for k, v in sv.items() if k.startswith("r555")) == 1131,
        sum(v["rows"] for k, v in sv.items() if k.startswith("r555")))
    chk("validation_r544_153", sum(v["rows"] for k, v in sv.items() if k.startswith("r544")) == 153,
        sum(v["rows"] for k, v in sv.items() if k.startswith("r544")))
    chk("validation_r589_182", sum(v["rows"] for k, v in sv.items() if k.startswith("r589")) == 182,
        sum(v["rows"] for k, v in sv.items() if k.startswith("r589")))
    chk("meta_y_ones_189", meta["y_ones"] == 189)
    chk("meta_games_19", meta["games_settled"] == 19)
    chk("data_meta_dedup_309", res["data_meta"]["dedup_legs"] == 309)
    chk("data_meta_settled_309", res["data_meta"]["settled_binary_legs"] == 309)
    chk("data_meta_games_19", res["data_meta"]["games"] == 19)
    chk("data_meta_y_ones_189", res["data_meta"]["y_ones"] == 189)
    chk("exposed_n_309", res["exposed_n"] == 309)
    chk("prospective_n_0", res["prospective_n"] == 0)
    chk("held_out_oos_0", res["held_out_oos"] == 0)
    chk("promotions_0", res["promotions"] == 0)
    chk("sample_id_exact", res["sample_id"] == SAMPLE_ID, res["sample_id"])
    chk("seed_20261301", res["bootstrap_seed"] == SEED)
    chk("draws_2000", res["bootstrap_draws"] == DRAWS)

    df = df.sort_values("ticker").reset_index(drop=True)
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    pm = df["model_p"].to_numpy(float)
    gid = df["game_id"].astype(str).tolist()
    mkts = df["market"].astype(str).str.lower().tolist()

    # --- Look 1: GH-010 NCAAB zero-refit shadow (re-implemented from frozen params) ---
    params = {"moneyline": (0.72, -0.04), "spread": (0.74, -0.05), "total": (0.70, -0.06),
              "default": (0.72, -0.05)}
    p1 = np.empty(len(df))
    for i, mk in enumerate(mkts):
        sl, ic = params.get(mk, params["default"])
        p1[i] = float(sigmoid(0.75 * (sl * logit(pm[i]) + ic) + 0.25 * logit(ask[i])))
    p1 = np.clip(p1, 1e-6, 1 - 1e-6)
    p1_sf = np.array([float(sf.gh010_ncaab_zero_refit_shadow(pm[i], market=mkts[i], ask=ask[i]))
                      for i in range(len(df))])
    chk("gh010_matches_sf_fn", float(np.max(np.abs(p1 - p1_sf))) < 1e-12)
    g = res["gh010_ncaab_real_ask"]["all"]
    chk("gh010_n_309", g["n"] == 309 and len(df) == 309, g["n"])
    chk("gh010_mean_shadow_0.614545", abs(float(np.mean(p1)) - 0.614545) < 1e-5, float(np.mean(p1)))
    chk("gh010_brier_shadow_0.134594", abs(brier(y, p1) - 0.134594) < 1e-6, brier(y, p1))
    chk("gh010_brier_model_0.142162", abs(brier(y, pm) - 0.142162) < 1e-6, brier(y, pm))
    chk("gh010_brier_ask_0.130210", abs(brier(y, ask) - 0.13021) < 1e-6, brier(y, ask))
    db1 = (y - p1) ** 2 - (y - pm) ** 2
    chk("gh010_dBrier_-0.007568", abs(float(np.mean(db1)) - (-0.007568)) < 1e-6, float(np.mean(db1)))
    chk("gh010_dBrier_matches_result", abs(float(np.mean(db1)) - g["dBrier_vs_model"]) < 1e-6)
    chk("gh010_ll_model", abs(ll(y, pm) - g["ll_model"]) < 1e-6)
    chk("gh010_ll_shadow", abs(ll(y, p1) - g["ll_shadow"]) < 1e-6)
    chk("gh010_ll_ask", abs(ll(y, ask) - g["ll_ask"]) < 1e-6)
    ci1 = boot_ci(db1, gid)
    chk("gh010_ci_matches_recomputed", ci1 == g["dBrier_game_ci"], f"{ci1} vs {g['dBrier_game_ci']}")
    chk("gh010_ci_crosses_0", ci1[0] < 0 < ci1[1], ci1)
    pv1 = boot_p(db1, gid)
    chk("gh010_raw_p_matches", abs(pv1 - g["_dBrier_p"]) < 1e-9, f"{pv1} vs {g['_dBrier_p']}")
    pc1 = np.clip(p1, 1e-6, 1 - 1e-6)
    pc0 = np.clip(pm, 1e-6, 1 - 1e-6)
    dll1 = -(y * np.log(pc1) + (1 - y) * np.log(1 - pc1)) + (y * np.log(pc0) + (1 - y) * np.log(1 - pc0))
    chk("gh010_dLL_matches", abs(float(np.mean(dll1)) - g["dLL_vs_model"]) < 1e-6)
    chk("gh010_dLL_ci_matches", boot_ci(dll1, gid) == g["dLL_game_ci"])
    for mk, exp_n in (("moneyline", 5), ("spread", 142), ("total", 162)):
        m = res["gh010_ncaab_real_ask"][mk]
        chk(f"gh010_{mk}_n_{exp_n}", m["n"] == exp_n, m["n"])
        sel = np.array([x == mk for x in mkts])
        chk(f"gh010_{mk}_dBrier_recomputed",
            abs(float(np.mean(db1[sel])) - m["dBrier_vs_model"]) < 1e-6, float(np.mean(db1[sel])))
    chk("gh010_band_p_le_050_n_95", res["gh010_ncaab_real_ask"]["p<=0.50"]["n"] == 95)
    chk("gh010_band_p_le_050_db",
        abs(res["gh010_ncaab_real_ask"]["p<=0.50"]["dBrier_vs_model"] - (-0.008736)) < 1e-6)
    chk("gh010_band_p_ge_080_n_157", res["gh010_ncaab_real_ask"]["p>=0.80"]["n"] == 157)
    chk("gh010_band_p_ge_090_n_91", res["gh010_ncaab_real_ask"]["p>=0.90"]["n"] == 91)
    chk("gh010_look_effect", res["registered_looks"][0]["effect"] == g["dBrier_vs_model"])
    chk("gh010_look_name", res["registered_looks"][0]["look"] == "gh010_ncaab_all_dBrier_vs_model")
    chk("gh010_look_n_309", res["registered_looks"][0]["n"] == 309)

    # --- Look 2: FBQ-029 NCAAB static Platt slope 0.72 / intercept 0.00 ---
    p2 = sigmoid(0.72 * logit(pm) + 0.00)
    p2 = np.clip(p2, 1e-6, 1 - 1e-6)
    g2 = res["fbq029_real_ask"]["ncaab"]
    chk("fbq029_mean_shadow_0.621114", abs(float(np.mean(p2)) - 0.621114) < 1e-5, float(np.mean(p2)))
    chk("fbq029_brier_shadow_0.139884", abs(brier(y, p2) - 0.139884) < 1e-6, brier(y, p2))
    db2 = (y - p2) ** 2 - (y - pm) ** 2
    chk("fbq029_dBrier_-0.002278", abs(float(np.mean(db2)) - (-0.002278)) < 1e-6, float(np.mean(db2)))
    chk("fbq029_dBrier_matches_result", abs(float(np.mean(db2)) - g2["dBrier_vs_model"]) < 1e-6)
    ci2 = boot_ci(db2, gid)
    chk("fbq029_ci_matches", ci2 == g2["dBrier_game_ci"], f"{ci2} vs {g2['dBrier_game_ci']}")
    chk("fbq029_ci_crosses_0", ci2[0] < 0 < ci2[1], ci2)
    pv2 = boot_p(db2, gid)
    chk("fbq029_raw_p_matches", abs(pv2 - g2["_dBrier_p"]) < 1e-9)
    chk("fbq029_look_name", res["registered_looks"][1]["look"] == "fbq029_ncaab_all_dBrier_vs_model")
    chk("fbq029_look_n_309", res["registered_looks"][1]["n"] == 309)
    chk("fbq029_matches_sf_fn", float(np.max(np.abs(
        p2 - sf.fbq029_shadow_calibrate(pm, sport="ncaab", mode="joint")))) < 1e-12)

    # --- Look 3: FBQ-188/202 prior-fit transfer 80-99% band (ncaab params 0.72,-0.05,0.79) ---
    sel3 = (pm >= 0.80) & (pm <= 0.99)
    p3 = np.empty(int(sel3.sum()))
    j = 0
    for i in np.where(sel3)[0]:
        z = 0.72 * logit(pm[i]) - 0.05
        z = 0.80 * z + 0.20 * logit(ask[i])
        p_pf = min(max(float(sigmoid(z)), 1e-6), 1 - 1e-6)
        p3[j] = min(max(0.79 * p_pf + 0.21 * pm[i], 1e-6), 1 - 1e-6)
        j += 1
    g3 = res["fbq188_fbq202_real_ask"]["pooled"]
    chk("fbq188_n_157", int(sel3.sum()) == 157 and g3["n"] == 157, int(sel3.sum()))
    chk("fbq188_games_19", g3["games"] == 19, g3["games"])
    chk("fbq188_mean_shadow_0.860775", abs(float(np.mean(p3)) - 0.860775) < 1e-5, float(np.mean(p3)))
    chk("fbq188_brier_shadow_0.129725", abs(brier(y[sel3], p3) - 0.129725) < 1e-6, brier(y[sel3], p3))
    chk("fbq188_dBrier_-0.006191",
        abs(float(np.mean((y[sel3] - p3) ** 2 - (y[sel3] - pm[sel3]) ** 2)) - (-0.006191)) < 1e-6)
    db3 = (y[sel3] - p3) ** 2 - (y[sel3] - pm[sel3]) ** 2
    ci3 = boot_ci(db3, [gid[i] for i in np.where(sel3)[0]])
    chk("fbq188_ci_matches", ci3 == g3["dBrier_game_ci"], f"{ci3} vs {g3['dBrier_game_ci']}")
    chk("fbq188_ci_crosses_0", ci3 is not None and ci3[0] < 0 < ci3[1], ci3)
    chk("fbq188_look_name", res["registered_looks"][2]["look"] == "fbq188_pooled_p080_099_dBrier_vs_model")
    chk("fbq188_look_n_157", res["registered_looks"][2]["n"] == 157)

    # --- Holm across 3 looks ---
    raw_ps = [res["registered_looks"][i]["raw_p"] for i in range(3)]
    adj = holm(raw_ps)
    for i in range(3):
        chk(f"holm_look{i+1}_matches", abs(adj[i] - res["registered_looks"][i]["holm_p"]) < 1e-6,
            f"{adj[i]} vs {res['registered_looks'][i]['holm_p']}")
    chk("no_confirmed_winner", all(not x["confirmed_shadow_fix_winner"] for x in res["registered_looks"]))

    # --- Descriptive overall + by market ---
    ov = res["overall"]["ncaab"]
    chk("overall_n_309", ov["n"] == 309 and ov["games"] == 19)
    chk("overall_hit_0.61165", abs(ov["hit"] - 0.61165) < 1e-6, ov["hit"])
    chk("overall_mean_ask_0.611683", abs(ov["mean_ask"] - 0.611683) < 1e-6, ov["mean_ask"])
    chk("overall_mean_model_0.644567", abs(ov["mean_p_model"] - 0.644567) < 1e-6, ov["mean_p_model"])
    chk("overall_brier_model_0.142162", abs(ov["brier_model"] - 0.142162) < 1e-6, ov["brier_model"])
    chk("overall_brier_ask_0.13021", abs(ov["brier_ask"] - 0.13021) < 1e-6, ov["brier_ask"])
    chk("overall_dBrier_model_minus_ask",
        abs(ov["dBrier_model_minus_ask"] - (brier(y, pm) - brier(y, ask))) < 1e-6)
    chk("overall_dBrier_model_minus_ask_0.011952",
        abs(ov["dBrier_model_minus_ask"] - 0.011952) < 1e-6, ov["dBrier_model_minus_ask"])
    chk("overall_roi_ceil_-0.023559", abs(ov["roi_kalshi_ceil"] - (-0.023559)) < 1e-5, ov["roi_kalshi_ceil"])
    chk("overall_roi_cont_-0.015417", abs(ov["roi_continuous"] - (-0.015417)) < 1e-5, ov["roi_continuous"])
    fee = sf.kalshi_taker_fee_ceil(ask)
    roi_re = float(np.sum(y - ask - fee) / np.sum(ask + fee))
    chk("overall_roi_recomputed", abs(roi_re - ov["roi_kalshi_ceil"]) < 1e-5, roi_re)
    bm = res["by_sport_market"]
    chk("market_moneyline_hit_1.0", abs(bm["ncaab|moneyline"]["hit"] - 1.0) < 1e-6)
    chk("market_spread_hit_0.478873", abs(bm["ncaab|spread"]["hit"] - 0.478873) < 1e-6)
    chk("market_total_hit_0.716049", abs(bm["ncaab|total"]["hit"] - 0.716049) < 1e-6)
    band_n = sum(res["by_model_p_band"][k]["n"] for k in res["by_model_p_band"])
    chk("bands_sum_309", band_n == 309, band_n)
    chk("band_p_le_050_n_95", res["by_model_p_band"]["p<=0.50"]["n"] == 95)
    chk("band_050_080_n_57", res["by_model_p_band"]["0.50<p<=0.80"]["n"] == 57)
    chk("band_080_090_n_66", res["by_model_p_band"]["0.80<p<=0.90"]["n"] == 66)
    chk("band_p_gt_090_n_91", res["by_model_p_band"]["p>0.90"]["n"] == 91)

    # --- FBQ-191 descriptive ---
    f191 = res["fbq191_adverse_selection_veto"]
    chk("fbq191_total_309", f191["n_total"] == 309)
    chk("fbq191_kept_plus_vetoed_309", f191["n_kept"] + f191["n_vetoed"] == 309,
        (f191["n_kept"], f191["n_vetoed"]))
    chk("fbq191_kept_hit_0.548193", abs(f191["kept"]["hit"] - 0.548193) < 1e-6)
    chk("fbq191_vetoed_hit_0.685315", abs(f191["vetoed"]["hit"] - 0.685315) < 1e-6)

    # --- Ledger rows ---
    chk("ledger_rows_3", len(ledger) == 3, len(ledger))
    chk("ledger_sample_id_all", all(r["sample_id"] == SAMPLE_ID for r in ledger))
    chk("ledger_round_all_591", all(str(r["round"]) == "591" for r in ledger))
    want = ["gh010_ncaab_all_dBrier_vs_model", "fbq029_ncaab_all_dBrier_vs_model",
            "fbq188_pooled_p080_099_dBrier_vs_model"]
    chk("ledger_variant_names", [r["variant"] for r in ledger] == want, [r["variant"] for r in ledger])
    chk("ledger_effects_match",
        abs(ledger[0]["effect"] - (-0.007568)) < 1e-6 and abs(ledger[1]["effect"] - (-0.002278)) < 1e-6
        and abs(ledger[2]["effect"] - (-0.006191)) < 1e-6)
    chk("ledger_cis_match",
        ledger[0]["ci"] == [-0.025273, 0.007644] and ledger[1]["ci"] == [-0.01449, 0.007823]
        and ledger[2]["ci"] == [-0.023787, 0.008228])
    chk("ledger_ns", [r["n"] for r in ledger] == [309, 309, 157], [r["n"] for r in ledger])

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
