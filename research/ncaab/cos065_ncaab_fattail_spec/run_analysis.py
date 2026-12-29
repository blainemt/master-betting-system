#!/usr/bin/env python3
"""CoS-065 Track 1B — NCAAB Fat-Tail Bust Taxonomy & Structural Exclusion Spec.

Paper-only, read-only, zero live wiring.
Strictly respects seals:
- Excludes KXNCAAMBTEAMTOTAL (13 settled PT dates < 14).
- Does NOT read forecasts_frozen.jsonl or daily_forward_forecasts.jsonl.
- Flags and excludes the 4 known neutral=True home/away flipped games from
  side/margin slices (401921688, 401917677, 401911216, 401909692).
- Strictly CoS-064 compliant: real pre-tip Kalshi asks + exact taker fee
  (and ceil-to-cent fee), PT-date cluster-bootstrap CIs, no synthetic fair==ask ROI.
"""
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
OUT.mkdir(parents=True, exist_ok=True)

FLIPPED_NEUTRAL_GAMES = {"401921688", "401917677", "401911216", "401909692"}
SEED = 20261223
N_BOOT = 2000


def _fnum(*vals):
    for v in vals:
        if v is None or v == "":
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def leg_side_ask(leg):
    """CoS-066: bought-side ask at placement, same rule as research/forward_checks/fc_common.ask_of.

    side_ask when present; else for NO legs 1 - bid_at_place (then 1 - yes_bid_at_place),
    then the side-correct ask / live_ask / no_ask; for YES legs ask_at_place, live_ask, ask.
    Never raw ask_at_place on a NO leg: receipts store the YES quote there.
    """
    sa = _fnum(leg.get("side_ask"))
    if sa is not None:
        return sa
    side = str(leg.get("side") or "yes").lower()
    if side == "no":
        bp = _fnum(leg.get("bid_at_place"), leg.get("yes_bid_at_place"))
        if bp is not None:
            return 1.0 - bp
        return _fnum(leg.get("ask"), leg.get("live_ask"), leg.get("no_ask"))
    return _fnum(leg.get("ask_at_place"), leg.get("live_ask"), leg.get("ask"),
                 leg.get("yes_ask"), leg.get("yes_ask_at_place"))


def fee_exact(a):
    return 0.07 * a * (1.0 - a)


def fee_ceil_cent(a):
    return np.ceil(0.07 * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def cluster_boot_mean_ci(vals, dates, n_boot=N_BOOT, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    dates = np.asarray(dates)
    ok = np.isfinite(vals)
    vals = vals[ok]
    dates = dates[ok]
    if len(vals) == 0:
        return [None, None, None]
    uniq = np.unique(dates)
    if len(uniq) < 2:
        m = float(vals.mean())
        return [m, m, m]
    idx_by_d = [np.where(dates == d)[0] for d in uniq]
    sums = np.array([vals[i].sum() for i in idx_by_d])
    cnts = np.array([len(i) for i in idx_by_d], dtype=float)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(uniq), size=(n_boot, len(uniq)))
    b_means = sums[draws].sum(axis=1) / cnts[draws].sum(axis=1)
    return [float(vals.mean()), float(np.quantile(b_means, 0.025)), float(np.quantile(b_means, 0.975))]


def summarize_legs(df, name, p_col="ask"):
    if len(df) == 0:
        return {"name": name, "n": 0, "dates": 0}
    hit = df["hit"].to_numpy(dtype=float)
    ask = df["ask"].to_numpy(dtype=float)
    p = df[p_col].to_numpy(dtype=float)
    dates = df["pt_date"].to_numpy()
    fe = fee_exact(ask)
    fc = fee_ceil_cent(ask)
    cost_e = ask + fe
    cost_c = ask + fc
    pnl_e = hit - cost_e
    pnl_c = hit - cost_c
    # ROI = sum(pnl) / sum(cost)
    tot_cost_e = cost_e.sum()
    tot_cost_c = cost_c.sum()
    roi_e = float(pnl_e.sum() / tot_cost_e) if tot_cost_e > 0 else None
    roi_c = float(pnl_c.sum() / tot_cost_c) if tot_cost_c > 0 else None
    # cluster bootstrap for hit rate, hit - ask, and ceil ROI
    hit_ci = cluster_boot_mean_ci(hit, dates)
    diff_ci = cluster_boot_mean_ci(hit - ask, dates)
    uniq = np.unique(dates)
    if len(uniq) >= 2 and tot_cost_c > 0:
        idx_by_d = [np.where(dates == d)[0] for d in uniq]
        p_sum = np.array([pnl_c[i].sum() for i in idx_by_d])
        c_sum = np.array([cost_c[i].sum() for i in idx_by_d])
        rng = np.random.default_rng(SEED)
        draws = rng.integers(0, len(uniq), size=(N_BOOT, len(uniq)))
        b_roi = p_sum[draws].sum(axis=1) / c_sum[draws].sum(axis=1)
        roi_c_ci = [float(roi_c), float(np.quantile(b_roi, 0.025)), float(np.quantile(b_roi, 0.975))]
    else:
        roi_c_ci = [roi_c, roi_c, roi_c]
    bust_rate = float(1.0 - hit.mean())
    imp_bust = float(1.0 - p.mean())
    return {
        "name": name,
        "n": int(len(df)),
        "games": int(df["game_id"].nunique()),
        "dates": int(len(uniq)),
        "busts": int((1 - hit).sum()),
        "hit_pct": round(100 * float(hit.mean()), 2),
        "hit_ci": [round(100 * x, 2) for x in hit_ci[1:]],
        "bust_pct": round(100 * bust_rate, 2),
        "implied_bust_pct": round(100 * imp_bust, 2),
        "excess_bust_pp": round(100 * (bust_rate - imp_bust), 2),
        "mean_ask": round(float(ask.mean()), 4),
        "mean_fee_ceil": round(float(fc.mean()), 4),
        "mean_p_model": round(float(df["p_mod"].mean()), 4),
        "hit_minus_ask_pp": round(100 * float((hit - ask).mean()), 2),
        "hit_minus_ask_ci": [round(100 * x, 2) for x in diff_ci[1:]],
        "roi_exact_pct": round(100 * roi_e, 2) if roi_e is not None else None,
        "roi_ceil_pct": round(100 * roi_c, 2) if roi_c is not None else None,
        "roi_ceil_ci": [round(100 * x, 2) if x is not None else None for x in roi_c_ci[1:]],
    }


def main():
    # ------------------------------------------------------------
    # 1. Load & prepare games.parquet (multi-season + 2027 lookup)
    # ------------------------------------------------------------
    games = pd.read_parquet(ROOT / "data/cbb/games.parquet")
    games["game_id"] = games["game_id"].astype(str)
    games_final = games[games["final"].astype(bool)].copy()
    games_final["total_pts"] = games_final["home_score"] + games_final["away_score"]
    games_final["margin"] = games_final["home_score"] - games_final["away_score"]
    games_final["abs_margin"] = games_final["margin"].abs()
    games_final["is_ot"] = games_final["periods"].fillna(2) > games_final["regulation_periods"].fillna(2)
    games_final["h1_total"] = games_final["home_h1"] + games_final["away_h1"]
    games_final["h2_total"] = games_final["total_pts"] - games_final["h1_total"]
    games_final["h1_margin"] = games_final["home_h1"] - games_final["away_h1"]
    games_final["h2_margin"] = games_final["margin"] - games_final["h1_margin"]
    games_final["h1_h2_margin_swing"] = (games_final["h2_margin"] - games_final["h1_margin"]).abs()
    games_final["h1_h2_total_swing"] = (games_final["h2_total"] - games_final["h1_total"]).abs()
    games_final["is_blowout20"] = games_final["abs_margin"] >= 20
    games_final["is_blowout15"] = games_final["abs_margin"] >= 15
    games_final["is_close5_reg"] = (~games_final["is_ot"]) & (games_final["abs_margin"] <= 5)
    games_final["is_close3_reg"] = (~games_final["is_ot"]) & (games_final["abs_margin"] <= 3)

    # Closing lines (prefer DraftKings or lowest priority)
    cl = pd.read_parquet(ROOT / "data/cbb/closing_lines.parquet")
    cl["game_id"] = cl["game_id"].astype(str)
    cl = cl.sort_values(["game_id", "priority"]).drop_duplicates("game_id", keep="first")
    cl = cl[["game_id", "book", "home_spread", "total"]].rename(
        columns={"book": "cl_book", "home_spread": "cl_home_spread", "total": "cl_total"}
    )

    # Multi-season structural base rates (2024-2026 finals ONLY — out-of-Dec-2026)
    ms = games_final[games_final["season"].isin([2024, 2025, 2026])].merge(cl, on="game_id", how="left")
    ms_cl = ms[ms["cl_total"].notna() & ms["cl_home_spread"].notna()].copy()
    ms_cl["tot_err"] = ms_cl["total_pts"] - ms_cl["cl_total"]
    ms_cl["mar_err"] = ms_cl["margin"] - (-ms_cl["cl_home_spread"])
    ms_cl["abs_cl_spread"] = ms_cl["cl_home_spread"].abs()

    def tail_stats(arr):
        arr = np.asarray(arr, dtype=float)
        arr = arr[np.isfinite(arr)]
        mu, sd = float(arr.mean()), float(arr.std(ddof=1))
        z = (arr - mu) / sd
        return {
            "n": int(len(arr)),
            "mean": round(mu, 3),
            "sd": round(sd, 3),
            "skew": round(float(np.mean(z**3)), 3),
            "excess_kurtosis": round(float(np.mean(z**4) - 3.0), 3),
            "p_gt_2sd_pct": round(100 * float((z > 2.0).mean()), 2),
            "p_lt_m2sd_pct": round(100 * float((z < -2.0).mean()), 2),
            "p_gt_2_5sd_pct": round(100 * float((z > 2.5).mean()), 2),
            "p_lt_m2_5sd_pct": round(100 * float((z < -2.5).mean()), 2),
            "p_gt_3sd_pct": round(100 * float((z > 3.0).mean()), 2),
            "p_lt_m3sd_pct": round(100 * float((z < -3.0).mean()), 2),
            "gaussian_gt_2sd_pct": 2.28,
            "gaussian_gt_2_5sd_pct": 0.62,
            "gaussian_gt_3sd_pct": 0.13,
        }

    multiseason = {
        "n_finals_2024_2026": int(len(ms)),
        "ot_rate_pct": round(100 * float(ms["is_ot"].mean()), 2),
        "ot_count": int(ms["is_ot"].sum()),
        "blowout20_pct": round(100 * float(ms["is_blowout20"].mean()), 2),
        "close5_reg_pct": round(100 * float(ms["is_close5_reg"].mean()), 2),
        "n_with_close": int(len(ms_cl)),
        "total_err_all": tail_stats(ms_cl["tot_err"]),
        "total_err_reg_only": tail_stats(ms_cl.loc[~ms_cl["is_ot"], "tot_err"]),
        "total_err_ot_only": tail_stats(ms_cl.loc[ms_cl["is_ot"], "tot_err"]),
        "margin_err_all": tail_stats(ms_cl["mar_err"]),
        "ot_by_spread_bucket": {},
        "total_err_by_close_spread": {},
        "total_err_by_close_total": {},
        "ot_extra_pts_mean": round(float(ms_cl.loc[ms_cl["is_ot"], "tot_err"].mean() - ms_cl.loc[~ms_cl["is_ot"], "tot_err"].mean()), 2),
        "ot_by_close5_reg_vs_ot": {
            "reg_close5_tot_err_mean": round(float(ms_cl.loc[ms_cl["is_close5_reg"], "tot_err"].mean()), 2),
            "reg_close5_tot_err_gt15_pct": round(100 * float((ms_cl.loc[ms_cl["is_close5_reg"], "tot_err"] >= 15).mean()), 2),
            "reg_mid_tot_err_mean": round(float(ms_cl.loc[(~ms_cl["is_ot"]) & (ms_cl["abs_margin"] > 5) & (ms_cl["abs_margin"] < 20), "tot_err"].mean()), 2),
            "reg_blowout20_tot_err_mean": round(float(ms_cl.loc[(~ms_cl["is_ot"]) & ms_cl["is_blowout20"], "tot_err"].mean()), 2),
        },
        "total_err_by_tempo_q": {},
        "ot_rate_by_periods": ms["periods"].value_counts().sort_index().to_dict(),
    }
    for label, mask in [
        ("<=3.0", ms_cl["abs_cl_spread"] <= 3.0),
        ("(3,6]", (ms_cl["abs_cl_spread"] > 3.0) & (ms_cl["abs_cl_spread"] <= 6.0)),
        ("(6,10]", (ms_cl["abs_cl_spread"] > 6.0) & (ms_cl["abs_cl_spread"] <= 10.0)),
        ("(10,16]", (ms_cl["abs_cl_spread"] > 10.0) & (ms_cl["abs_cl_spread"] <= 16.0)),
        (">16", ms_cl["abs_cl_spread"] > 16.0),
    ]:
        sub = ms_cl[mask]
        multiseason["ot_by_spread_bucket"][label] = {
            "n": int(len(sub)),
            "ot_pct": round(100 * float(sub["is_ot"].mean()), 2),
            "tot_err_mean": round(float(sub["tot_err"].mean()), 2),
            "tot_err_sd": round(float(sub["tot_err"].std()), 2),
            "tot_err_gt20_pct": round(100 * float((sub["tot_err"] >= 20).mean()), 2),
            "tot_err_gt30_pct": round(100 * float((sub["tot_err"] >= 30).mean()), 2),
            "tot_err_lt_m20_pct": round(100 * float((sub["tot_err"] <= -20).mean()), 2),
        }

    # Check high vs low closing total tail asymmetry (2024-2026)
    for label, mask in [
        ("<132", ms_cl["cl_total"] < 132),
        ("132-145", (ms_cl["cl_total"] >= 132) & (ms_cl["cl_total"] < 145)),
        ("145-158", (ms_cl["cl_total"] >= 145) & (ms_cl["cl_total"] < 158)),
        (">=158", ms_cl["cl_total"] >= 158),
    ]:
        sub = ms_cl[mask]
        multiseason["total_err_by_close_total"][label] = {
            "n": int(len(sub)),
            "ot_pct": round(100 * float(sub["is_ot"].mean()), 2),
            "tot_err_sd": round(float(sub["tot_err"].std()), 2),
            "tot_err_skew": round(float(((sub["tot_err"] - sub["tot_err"].mean()) / sub["tot_err"].std()).pow(3).mean()), 3),
            "tot_err_gt25_pct": round(100 * float((sub["tot_err"] >= 25).mean()), 2),
            "tot_err_lt_m25_pct": round(100 * float((sub["tot_err"] <= -25).mean()), 2),
        }

    # Check margin error SD by |cl_spread| bucket
    multiseason["margin_err_by_spread_bucket"] = {}
    for label, mask in [
        ("<=3.0", ms_cl["abs_cl_spread"] <= 3.0),
        ("(3,6]", (ms_cl["abs_cl_spread"] > 3.0) & (ms_cl["abs_cl_spread"] <= 6.0)),
        ("(6,10]", (ms_cl["abs_cl_spread"] > 6.0) & (ms_cl["abs_cl_spread"] <= 10.0)),
        ("(10,16]", (ms_cl["abs_cl_spread"] > 10.0) & (ms_cl["abs_cl_spread"] <= 16.0)),
        (">16", ms_cl["abs_cl_spread"] > 16.0),
    ]:
        sub = ms_cl[mask]
        z = (sub["mar_err"] - sub["mar_err"].mean()) / sub["mar_err"].std()
        multiseason["margin_err_by_spread_bucket"][label] = {
            "n": int(len(sub)),
            "mar_err_sd": round(float(sub["mar_err"].std()), 2),
            "abs_err_gt20_pct": round(100 * float((sub["mar_err"].abs() >= 20).mean()), 2),
            "kurtosis_ex": round(float(z.pow(4).mean() - 3.0), 3),
        }

    # ------------------------------------------------------------
    # 2. Load fresh_contracts.parquet (excl. TEAMTOTAL & flipped neutral)
    # ------------------------------------------------------------
    fc = pd.read_parquet(ROOT / "research/ncaab/ask_gap_diagnosis/fresh_contracts.parquet")
    fc["game_id"] = fc["game_id"].astype(str)
    n_raw_fc = len(fc)
    fc = fc[fc["series"] != "KXNCAAMBTEAMTOTAL"].copy()
    n_excl_tt = len(fc)
    n_flipped_rows = int(fc["game_id"].isin(FLIPPED_NEUTRAL_GAMES).sum())
    fc = fc[~fc["game_id"].isin(FLIPPED_NEUTRAL_GAMES)].copy()
    n_clean_fc = len(fc)

    # Join game post-hoc facts + closing lines
    g_cols = [
        "game_id", "periods", "total_pts", "margin", "abs_margin", "is_ot",
        "h1_total", "h2_total", "h1_margin", "h2_margin",
        "h1_h2_margin_swing", "h1_h2_total_swing", "is_blowout20", "is_blowout15",
        "is_close5_reg", "is_close3_reg", "possessions", "tempo", "box_valid",
    ]
    fc = fc.merge(games_final[g_cols], on="game_id", how="left")
    fc = fc.merge(cl, on="game_id", how="left")
    fc["spread_width"] = fc["ya"] - fc["yb"]
    fc["abs_cl_spread"] = fc["cl_home_spread"].abs()
    fc["abs_mean_margin"] = fc["mean_margin"].abs()
    fc["cl_spread_vs_model"] = (fc["mean_margin"] - (-fc["cl_home_spread"])).abs()
    fc["cl_total_vs_model"] = (fc["mean_total"] - fc["cl_total"]).abs()
    fc["is_1h"] = fc["series"].isin(["KXNCAAMB1H", "KXNCAAMB1HSPREAD", "KXNCAAMB1HTOTAL"])
    fc["is_total_mkt"] = fc["series"].isin(["KXNCAAMBTOTAL", "KXNCAAMB1HTOTAL"])
    fc["is_spread_mkt"] = fc["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMB1HSPREAD"])
    fc["is_ml_mkt"] = fc["series"].isin(["KXNCAAMBGAME", "KXNCAAMB1H"])
    # For TOTAL/1HTOTAL: side=="no" means UNDER; side=="yes" means OVER.
    # For GAME/SPREAD/1H/1HSPREAD: ticker team is YES; side=="no" fades ticker team.

    # Expand both tradable sides (YES and NO) for every clean pre-tip contract
    yes_df = fc.copy()
    yes_df["leg_side"] = "yes"
    yes_df["ask"] = yes_df["ya"]
    yes_df["bid"] = yes_df["yb"]
    yes_df["hit"] = yes_df["outcome"].astype(int)
    yes_df["p_mod"] = yes_df["p_model"]
    yes_df["mid_side"] = 0.5 * (yes_df["ya"] + yes_df["yb"])

    no_df = fc.copy()
    no_df["leg_side"] = "no"
    no_df["ask"] = no_df["na"]
    no_df["bid"] = no_df["nb"]
    no_df["hit"] = 1 - no_df["outcome"].astype(int)
    no_df["p_mod"] = 1.0 - no_df["p_model"]
    no_df["mid_side"] = 1.0 - 0.5 * (no_df["ya"] + no_df["yb"])

    legs = pd.concat([yes_df, no_df], ignore_index=True)
    legs["p_minus_ask"] = legs["p_mod"] - legs["ask"]
    legs["p_minus_mid"] = legs["p_mod"] - legs["mid_side"]
    legs["abs_p_minus_mid"] = legs["p_minus_mid"].abs()
    legs["is_under_no"] = legs["is_total_mkt"] & (legs["leg_side"] == "no")
    legs["is_over_yes"] = legs["is_total_mkt"] & (legs["leg_side"] == "yes")
    legs["close_game_risk"] = legs["abs_mean_margin"] <= 6.0
    legs["close_game_mkt"] = legs["abs_cl_spread"] <= 6.0
    # Compute distance from model mean to strike (cushion in points)
    # Wait: for TOTAL/1HTOTAL, strike is total pts; for SPREAD/1HSPREAD, strike is margin; for GAME, strike is 0.
    legs["cushion_pts"] = np.nan
    tot_mask = legs["series"] == "KXNCAAMBTOTAL"
    legs.loc[tot_mask & (legs["leg_side"] == "yes"), "cushion_pts"] = legs.loc[tot_mask & (legs["leg_side"] == "yes"), "mean_total"] - legs.loc[tot_mask & (legs["leg_side"] == "yes"), "strike"]
    legs.loc[tot_mask & (legs["leg_side"] == "no"), "cushion_pts"] = legs.loc[tot_mask & (legs["leg_side"] == "no"), "strike"] - legs.loc[tot_mask & (legs["leg_side"] == "no"), "mean_total"]
    htot_mask = legs["series"] == "KXNCAAMB1HTOTAL"
    legs.loc[htot_mask & (legs["leg_side"] == "yes"), "cushion_pts"] = legs.loc[htot_mask & (legs["leg_side"] == "yes"), "mean_h1_total"] - legs.loc[htot_mask & (legs["leg_side"] == "yes"), "strike"]
    legs.loc[htot_mask & (legs["leg_side"] == "no"), "cushion_pts"] = legs.loc[htot_mask & (legs["leg_side"] == "no"), "strike"] - legs.loc[htot_mask & (legs["leg_side"] == "no"), "mean_h1_total"]

    # Market-implied cushion relative to DK close total (for TOTAL)
    legs["mkt_total_cushion"] = np.nan
    legs.loc[tot_mask & (legs["leg_side"] == "yes"), "mkt_total_cushion"] = legs.loc[tot_mask & (legs["leg_side"] == "yes"), "cl_total"] - legs.loc[tot_mask & (legs["leg_side"] == "yes"), "strike"]
    legs.loc[tot_mask & (legs["leg_side"] == "no"), "mkt_total_cushion"] = legs.loc[tot_mask & (legs["leg_side"] == "no"), "strike"] - legs.loc[tot_mask & (legs["leg_side"] == "no"), "cl_total"]

    # Overall ask>=0.80, >=0.90, >=0.95 & p_mod>=0.80, >=0.90, >=0.95
    a80 = legs[legs["ask"] >= 0.80].copy()
    a90 = legs[legs["ask"] >= 0.90].copy()
    a95 = legs[legs["ask"] >= 0.95].copy()
    p80 = legs[legs["p_mod"] >= 0.80].copy()
    p90 = legs[legs["p_mod"] >= 0.90].copy()
    p95 = legs[legs["p_mod"] >= 0.95].copy()

    # Game-level OT rate in Dec 1-22 sample
    dec_games = fc.drop_duplicates("game_id")
    dec_sample_meta = {
        "n_raw_fc": n_raw_fc,
        "n_excl_teamtotal": n_excl_tt,
        "n_flipped_neutral_rows_excluded": n_flipped_rows,
        "n_clean_contracts": n_clean_fc,
        "n_unique_games": int(dec_games["game_id"].nunique()),
        "pt_dates": int(dec_games["pt_date"].nunique()),
        "date_min": str(dec_games["pt_date"].min()),
        "date_max": str(dec_games["pt_date"].max()),
        "ot_games": int(dec_games["is_ot"].sum()),
        "ot_pct": round(100 * float(dec_games["is_ot"].mean()), 2),
        "blowout20_pct": round(100 * float(dec_games["is_blowout20"].mean()), 2),
        "close5_reg_pct": round(100 * float(dec_games["is_close5_reg"].mean()), 2),
    }

    # Breakdowns for ask>=0.80 and p_mod>=0.80
    overview = {
        "ask_ge_80": summarize_legs(a80, "ask>=0.80 (all 6 series)", "ask"),
        "ask_ge_90": summarize_legs(a90, "ask>=0.90 (all 6 series)", "ask"),
        "ask_ge_95": summarize_legs(a95, "ask>=0.95 (all 6 series)", "ask"),
        "p_mod_ge_80": summarize_legs(p80, "p_model>=0.80 (all 6 series)", "p_mod"),
        "p_mod_ge_90": summarize_legs(p90, "p_model>=0.90 (all 6 series)", "p_mod"),
        "p_mod_ge_95": summarize_legs(p95, "p_model>=0.95 (all 6 series)", "p_mod"),
        "both_ge_80": summarize_legs(legs[(legs["ask"] >= 0.80) & (legs["p_mod"] >= 0.80)], "ask>=0.80 & p_model>=0.80", "ask"),
        "both_ge_90": summarize_legs(legs[(legs["ask"] >= 0.90) & (legs["p_mod"] >= 0.90)], "ask>=0.90 & p_model>=0.90", "ask"),
        "p80_but_ask_lt_80": summarize_legs(legs[(legs["p_mod"] >= 0.80) & (legs["ask"] < 0.80)], "p_model>=0.80 & ask<0.80 (disagree trap)", "p_mod"),
        "p80_but_ask_lt_70": summarize_legs(legs[(legs["p_mod"] >= 0.80) & (legs["ask"] < 0.70)], "p_model>=0.80 & ask<0.70 (severe trap)", "p_mod"),
        "p90_but_ask_lt_80": summarize_legs(legs[(legs["p_mod"] >= 0.90) & (legs["ask"] < 0.80)], "p_model>=0.90 & ask<0.80 (severe trap)", "p_mod"),
        "ask90_but_p_lt_80": summarize_legs(legs[(legs["ask"] >= 0.90) & (legs["p_mod"] < 0.80)], "ask>=0.90 & p_model<0.80 (market high, model low)", "ask"),
    }

    by_series_side_a80 = []
    for ser in sorted(legs["series"].unique()):
        for sd in ["yes", "no"]:
            sub = a80[(a80["series"] == ser) & (a80["leg_side"] == sd)]
            by_series_side_a80.append(summarize_legs(sub, f"{ser} {sd}", "ask"))

    by_series_side_a90 = []
    for ser in sorted(legs["series"].unique()):
        for sd in ["yes", "no"]:
            sub = a90[(a90["series"] == ser) & (a90["leg_side"] == sd)]
            by_series_side_a90.append(summarize_legs(sub, f"{ser} {sd}", "ask"))

    by_series_side_p80 = []
    for ser in sorted(legs["series"].unique()):
        for sd in ["yes", "no"]:
            sub = p80[(p80["series"] == ser) & (p80["leg_side"] == sd)]
            by_series_side_p80.append(summarize_legs(sub, f"{ser} {sd}", "p_mod"))

    # Price-bucket calibration on BOTH universes
    ask_buckets = []
    for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.99), (0.99, 1.01)]:
        sub = legs[(legs["ask"] >= lo) & (legs["ask"] < hi)]
        ask_buckets.append(summarize_legs(sub, f"ask [{lo:.2f},{hi:.2f})", "ask"))

    pmod_buckets = []
    for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.99), (0.99, 1.01)]:
        sub = legs[(legs["p_mod"] >= lo) & (legs["p_mod"] < hi)]
        pmod_buckets.append(summarize_legs(sub, f"p_mod [{lo:.2f},{hi:.2f})", "p_mod"))

    # ------------------------------------------------------------
    # 3. Failure-mode dissection (post-hoc mechanism attribution on ask>=0.80 busts)
    # ------------------------------------------------------------
    busts_a80 = a80[a80["hit"] == 0].copy()
    busts_a90 = a90[a90["hit"] == 0].copy()

    def dissect_modes(df, label):
        out = {}
        for scope, mask in [
            ("ALL_ask_ge_80", np.ones(len(df), dtype=bool)),
            ("TOTAL_UNDER_NO", df["is_under_no"]),
            ("TOTAL_OVER_YES", df["is_over_yes"]),
            ("SPREAD_ALL", df["is_spread_mkt"]),
            ("GAME_ML_ALL", df["is_ml_mkt"]),
            ("HALF1_ALL", df["is_1h"]),
        ]:
            sub = df[mask]
            b = sub[sub["hit"] == 0]
            if len(sub) == 0:
                continue
            out[scope] = {
                "n_legs": int(len(sub)),
                "n_busts": int(len(b)),
                "bust_pct": round(100 * len(b) / len(sub), 2),
                "ot_share_of_legs_pct": round(100 * float(sub["is_ot"].mean()), 2),
                "ot_share_of_busts_pct": round(100 * float(b["is_ot"].mean()), 2) if len(b) else 0.0,
                "ot_bust_rate_pct": round(100 * float(1 - sub.loc[sub["is_ot"], "hit"].mean()), 2) if sub["is_ot"].sum() else None,
                "reg_bust_rate_pct": round(100 * float(1 - sub.loc[~sub["is_ot"], "hit"].mean()), 2) if (~sub["is_ot"]).sum() else None,
                "blowout20_share_of_busts_pct": round(100 * float(b["is_blowout20"].mean()), 2) if len(b) else 0.0,
                "blowout20_bust_rate_pct": round(100 * float(1 - sub.loc[sub["is_blowout20"], "hit"].mean()), 2) if sub["is_blowout20"].sum() else None,
                "close5_reg_share_of_busts_pct": round(100 * float(b["is_close5_reg"].mean()), 2) if len(b) else 0.0,
                "close5_reg_bust_rate_pct": round(100 * float(1 - sub.loc[sub["is_close5_reg"], "hit"].mean()), 2) if sub["is_close5_reg"].sum() else None,
                "h1h2_mar_swing18_bust_share_pct": round(100 * float((b["h1_h2_margin_swing"] >= 18).mean()), 2) if len(b) else 0.0,
                "h1h2_tot_swing22_bust_share_pct": round(100 * float((b["h1_h2_total_swing"] >= 22).mean()), 2) if len(b) else 0.0,
            }
        return out

    failure_modes_a80 = dissect_modes(a80, "ask>=0.80")
    failure_modes_a90 = dissect_modes(a90, "ask>=0.90")

    # ------------------------------------------------------------
    # 4. Pre-tip observable risk slice comparison (ask>=0.80)
    # ------------------------------------------------------------
    risk_slices_a80 = {
        "tier": [summarize_legs(a80[a80["tier"] == t], t, "ask") for t in ["major_v_major", "major_v_nonmajor", "nonmajor_v_nonmajor", "missing_conf"]],
        "neutral": [summarize_legs(a80[~a80["neutral"].astype(bool)], "home_away", "ask"), summarize_legs(a80[a80["neutral"].astype(bool)], "neutral", "ask")],
        "min_games": [
            summarize_legs(a80[a80["min_games"] < 5], "min_games<5", "ask"),
            summarize_legs(a80[(a80["min_games"] >= 5) & (a80["min_games"] < 8)], "min_games 5-7", "ask"),
            summarize_legs(a80[(a80["min_games"] >= 8) & (a80["min_games"] < 11)], "min_games 8-10", "ask"),
            summarize_legs(a80[a80["min_games"] >= 11], "min_games>=11", "ask"),
        ],
        "spread_width": [
            summarize_legs(a80[a80["spread_width"] <= 0.02], "width<=2c", "ask"),
            summarize_legs(a80[(a80["spread_width"] > 0.02) & (a80["spread_width"] <= 0.04)], "width 3-4c", "ask"),
            summarize_legs(a80[(a80["spread_width"] > 0.04) & (a80["spread_width"] <= 0.07)], "width 5-7c", "ask"),
            summarize_legs(a80[a80["spread_width"] > 0.07], "width>7c", "ask"),
        ],
        "p_minus_ask_disagree": [
            summarize_legs(a80[a80["p_minus_ask"] < -0.10], "model<-10pp vs ask", "ask"),
            summarize_legs(a80[(a80["p_minus_ask"] >= -0.10) & (a80["p_minus_ask"] < -0.05)], "model -10..-5pp", "ask"),
            summarize_legs(a80[(a80["p_minus_ask"] >= -0.05) & (a80["p_minus_ask"] <= 0.05)], "model within +-5pp", "ask"),
            summarize_legs(a80[a80["p_minus_ask"] > 0.05], "model>+5pp vs ask", "ask"),
        ],
        "close_spread_risk_on_TOTAL_UNDER_NO": [
            summarize_legs(a80[a80["is_under_no"] & (a80["abs_cl_spread"] <= 4.0)], "UNDER NO, |cl_sp|<=4", "ask"),
            summarize_legs(a80[a80["is_under_no"] & (a80["abs_cl_spread"] > 4.0) & (a80["abs_cl_spread"] <= 10.0)], "UNDER NO, |cl_sp| 4-10", "ask"),
            summarize_legs(a80[a80["is_under_no"] & (a80["abs_cl_spread"] > 10.0)], "UNDER NO, |cl_sp|>10", "ask"),
        ],
        "mkt_cushion_on_TOTAL_a80": [
            summarize_legs(a80[(a80["series"] == "KXNCAAMBTOTAL") & (a80["leg_side"] == "no") & (a80["mkt_total_cushion"] < 15)], "UNDER NO, cush<15", "ask"),
            summarize_legs(a80[(a80["series"] == "KXNCAAMBTOTAL") & (a80["leg_side"] == "no") & (a80["mkt_total_cushion"] >= 15) & (a80["mkt_total_cushion"] < 22)], "UNDER NO, cush 15-22", "ask"),
            summarize_legs(a80[(a80["series"] == "KXNCAAMBTOTAL") & (a80["leg_side"] == "no") & (a80["mkt_total_cushion"] >= 22)], "UNDER NO, cush>=22", "ask"),
            summarize_legs(a80[(a80["series"] == "KXNCAAMBTOTAL") & (a80["leg_side"] == "yes") & (a80["mkt_total_cushion"] < 15)], "OVER YES, cush<15", "ask"),
            summarize_legs(a80[(a80["series"] == "KXNCAAMBTOTAL") & (a80["leg_side"] == "yes") & (a80["mkt_total_cushion"] >= 15) & (a80["mkt_total_cushion"] < 22)], "OVER YES, cush 15-22", "ask"),
            summarize_legs(a80[(a80["series"] == "KXNCAAMBTOTAL") & (a80["leg_side"] == "yes") & (a80["mkt_total_cushion"] >= 22)], "OVER YES, cush>=22", "ask"),
        ],
        "lag_min": [
            summarize_legs(a80[a80["lag_min"] <= 10], "lag<=10m pre-tip", "ask"),
            summarize_legs(a80[(a80["lag_min"] > 10) & (a80["lag_min"] <= 25)], "lag 10-25m", "ask"),
            summarize_legs(a80[a80["lag_min"] > 25], "lag>25m", "ask"),
        ],
        "full_vs_1h": [
            summarize_legs(a80[~a80["is_1h"]], "Full Game (GAME/SP/TOT)", "ask"),
            summarize_legs(a80[a80["is_1h"]], "1H (1H/1HSP/1HTOT)", "ask"),
        ],
    }

    # ------------------------------------------------------------
    # 5. Candidate Hard Exclusion Rules (IN-SAMPLE SCREENING ONLY)
    # ------------------------------------------------------------
    def eval_rule(universe, excl_mask, rule_id, desc, p_col="ask"):
        kept = universe[~excl_mask]
        excl = universe[excl_mask]
        base_bust = float(1 - universe["hit"].mean()) if len(universe) else 0
        kept_bust = float(1 - kept["hit"].mean()) if len(kept) else 0
        excl_bust = float(1 - excl["hit"].mean()) if len(excl) else 0
        tot_busts = int((1 - universe["hit"]).sum())
        caught_busts = int((1 - excl["hit"]).sum())
        return {
            "rule_id": rule_id,
            "desc": desc,
            "excl_pct": round(100 * len(excl) / len(universe), 1) if len(universe) else 0,
            "busts_caught_pct": round(100 * caught_busts / tot_busts, 1) if tot_busts else 0,
            "excl_bust_pct": round(100 * excl_bust, 2),
            "kept_bust_pct": round(100 * kept_bust, 2),
            "delta_bust_pp": round(100 * (kept_bust - base_bust), 2),
            "kept": summarize_legs(kept, f"{rule_id}_kept", p_col),
            "excl": summarize_legs(excl, f"{rule_id}_excl", p_col),
        }

    # Rules on p_mod >= 0.80 (model-selected leg pool — directly mirrors parlay floor selector!)
    rules_pmod80 = [
        eval_rule(p80, p80["ask"] < 0.80, "NC-R1", "Model-vs-ask disagreement: exclude p_model>=0.80 when Kalshi ask<0.80", "p_mod"),
        eval_rule(p80, p80["ask"] < 0.75, "NC-R1b", "Model-vs-ask severe gap: exclude p_model>=0.80 when Kalshi ask<0.75", "p_mod"),
        eval_rule(p80, p80["spread_width"] > 0.05, "NC-R2", "Thin/wide book: exclude bid-ask width > 5c", "p_mod"),
        eval_rule(p80, p80["is_under_no"] & (p80["abs_mean_margin"] <= 6.0), "NC-R3", "OT/foul hazard: exclude TOTAL/1HTOTAL UNDER (NO) in close games (|model_margin|<=6)", "p_mod"),
        eval_rule(p80, p80["min_games"] < 5, "NC-R4", "Early-season sample: exclude min_games < 5", "p_mod"),
        eval_rule(p80, p80["tier"] == "major_v_nonmajor", "NC-R5", "Mismatch blowout/garbage-time: exclude major vs nonmajor", "p_mod"),
        eval_rule(p80, p80["is_1h"], "NC-R6", "1H variance: exclude 1H/1HSPREAD/1HTOTAL", "p_mod"),
        eval_rule(p80, p80["neutral"].astype(bool), "NC-R7", "Neutral site venue: exclude neutral=True", "p_mod"),
        eval_rule(p80, (p80["ask"] < 0.80) | (p80["spread_width"] > 0.05) | (p80["is_under_no"] & (p80["abs_mean_margin"] <= 6.0)), "NC-UNION", "Union(NC-R1 | NC-R2 | NC-R3)", "p_mod"),
    ]

    # Rules on ask >= 0.80 (market-priced favorites/safe-legs — tests if ANY rule beats vig+fee!)
    rules_ask80 = [
        eval_rule(a80, a80["p_mod"] < 0.80, "A-R1", "Exclude ask>=0.80 where model says <0.80", "ask"),
        eval_rule(a80, a80["p_minus_ask"] < -0.05, "A-R1b", "Exclude ask>=0.80 where model is >5pp below ask", "ask"),
        eval_rule(a80, a80["spread_width"] > 0.05, "A-R2", "Exclude bid-ask width > 5c", "ask"),
        eval_rule(a80, a80["is_under_no"] & (a80["abs_cl_spread"] <= 6.0), "A-R3", "Exclude TOTAL/1HTOTAL UNDER (NO) when |DK spread|<=6 (OT/foul risk)", "ask"),
        eval_rule(a80, a80["is_under_no"] & (a80["abs_cl_spread"] <= 4.0), "A-R3b", "Exclude TOTAL/1HTOTAL UNDER (NO) when |DK spread|<=4", "ask"),
        eval_rule(a80, a80["ask"] < 0.90, "A-R4", "Floor lift: exclude ask in [0.80, 0.90)", "ask"),
        eval_rule(a80, a80["tier"] == "major_v_nonmajor", "A-R5", "Exclude major vs nonmajor", "ask"),
        eval_rule(a80, a80["is_1h"], "A-R6", "Exclude 1H series", "ask"),
        eval_rule(a80, a80["neutral"].astype(bool), "A-R7", "Exclude neutral=True", "ask"),
        eval_rule(a80, (a80["ask"] < 0.90) | (a80["is_under_no"] & (a80["abs_cl_spread"] <= 6.0)) | (a80["spread_width"] > 0.05), "A-UNION", "Union(A-R4 | A-R3 | A-R2)", "ask"),
    ]

    # Top worst surprise busts (highest ask>=0.92 that busted)
    worst_busts = (
        legs[(legs["ask"] >= 0.92) & (legs["hit"] == 0)]
        .sort_values(["ask", "p_mod"], ascending=[False, False])
        .drop_duplicates(["game_id", "series", "leg_side"])
        .head(20)
    )
    worst_bust_rows = []
    for _, r in worst_busts.iterrows():
        worst_bust_rows.append({
            "pt_date": str(r["pt_date"]),
            "series": str(r["series"]),
            "ticker": str(r["ticker"]),
            "side": str(r["leg_side"]),
            "strike": float(r["strike"]) if pd.notna(r["strike"]) else None,
            "ask": round(float(r["ask"]), 3),
            "p_mod": round(float(r["p_mod"]), 3),
            "is_ot": bool(r["is_ot"]),
            "periods": int(r["periods"]) if pd.notna(r["periods"]) else None,
            "home_score": int(r["home_score"]) if pd.notna(r["home_score"]) else None,
            "away_score": int(r["away_score"]) if pd.notna(r["away_score"]) else None,
            "cl_spread": float(r["cl_home_spread"]) if pd.notna(r["cl_home_spread"]) else None,
            "cl_total": float(r["cl_total"]) if pd.notna(r["cl_total"]) else None,
            "tier": str(r["tier"]),
            "neutral": bool(r["neutral"]),
        })

    # ------------------------------------------------------------
    # 6. Join real_kalshi_combos.jsonl NCAAB legs to settled_last_pretip.parquet
    # ------------------------------------------------------------
    settled = pd.read_parquet(ROOT / "research/ncaab/capture/settled_last_pretip.parquet")
    settled = settled[settled["series"] != "KXNCAAMBTEAMTOTAL"].copy()
    settled["game_id"] = settled["game_id"].astype(str)
    s_map = settled.set_index("ticker")[["outcome", "series", "game_id", "observed_at"]].to_dict("index")

    combo_rows = []
    n_combo_total_ncaab = 0
    n_combo_unsettled_or_tt = 0
    n_combo_flipped = 0
    with open(ROOT / "data/real_kalshi_combos.jsonl") as f:
        for line in f:
            d = json.loads(line)
            for leg in d.get("legs", []):
                if not isinstance(leg, dict):
                    continue
                tk = str(leg.get("ticker") or leg.get("market_ticker") or "")
                if not tk.startswith("KXNCAAMB"):
                    continue
                n_combo_total_ncaab += 1
                if tk.startswith("KXNCAAMBTEAMTOTAL") or tk not in s_map:
                    n_combo_unsettled_or_tt += 1
                    continue
                info = s_map[tk]
                gid = str(info["game_id"])
                if gid in FLIPPED_NEUTRAL_GAMES:
                    n_combo_flipped += 1
                    continue
                side = str(leg.get("side", "")).lower()
                if side not in ("yes", "no"):
                    continue
                # CoS-066: keep the original inclusion rule (a leg counts only if it has
                # ask_at_place or ask), but price the leg with the bought-side ask.
                # ask_at_place is the YES quote even on NO legs (IDEA212, Dec 3).
                raw_ask = leg.get("ask_at_place") if leg.get("ask_at_place") is not None else leg.get("ask")
                if raw_ask is None:
                    continue
                ask = leg_side_ask(leg)
                if ask is None:
                    continue
                ask = float(ask)
                outcome = int(info["outcome"])
                hit = outcome if side == "yes" else (1 - outcome)
                cal_p = leg.get("cal_p")
                model_p = leg.get("model_p")
                obs_pt = pd.Timestamp(info["observed_at"]).tz_convert("America/Los_Angeles").strftime("%Y-%m-%d")
                combo_rows.append({
                    "ticker": tk,
                    "series": info["series"],
                    "game_id": gid,
                    "pt_date": obs_pt,
                    "leg_side": side,
                    "ask": ask,
                    "hit": hit,
                    "p_mod": float(model_p) if model_p is not None else np.nan,
                    "cal_p": float(cal_p) if cal_p is not None else np.nan,
                    "leg_text": str(leg.get("leg", "")),
                    "team": str(leg.get("team", "")),
                })

    cdf = pd.DataFrame(combo_rows)
    real_combos = {
        "n_dict_ncaab_legs_scanned": n_combo_total_ncaab,
        "n_unsettled_or_teamtotal": n_combo_unsettled_or_tt,
        "n_flipped_neutral_excluded": n_combo_flipped,
        "n_graded_occurrences": int(len(cdf)),
    }
    if len(cdf) > 0:
        cdf_g = cdf.merge(games_final[["game_id", "is_ot", "is_blowout20", "is_close5_reg", "home_score", "away_score", "periods"]], on="game_id", how="left")
        cuniq = cdf_g.sort_values("pt_date").drop_duplicates(["ticker", "leg_side"], keep="last")
        real_combos["n_unique_legs"] = int(len(cuniq))
        real_combos["occ_ask_ge_80"] = summarize_legs(cdf_g[cdf_g["ask"] >= 0.80], "placed_occ ask>=0.80", "ask")
        real_combos["occ_ask_ge_90"] = summarize_legs(cdf_g[cdf_g["ask"] >= 0.90], "placed_occ ask>=0.90", "ask")
        real_combos["uniq_ask_ge_80"] = summarize_legs(cuniq[cuniq["ask"] >= 0.80], "placed_uniq ask>=0.80", "ask")
        real_combos["uniq_ask_ge_90"] = summarize_legs(cuniq[cuniq["ask"] >= 0.90], "placed_uniq ask>=0.90", "ask")
        real_combos["uniq_cal_ge_90"] = summarize_legs(cuniq[cuniq["cal_p"].notna() & (cuniq["cal_p"] >= 0.90)], "placed_uniq cal_p>=0.90", "cal_p")
        real_combos["uniq_cal_ge_95"] = summarize_legs(cuniq[cuniq["cal_p"].notna() & (cuniq["cal_p"] >= 0.95)], "placed_uniq cal_p>=0.95", "cal_p")
        by_s = []
        for ser in sorted(cuniq["series"].unique()):
            for sd in ["yes", "no"]:
                sub = cuniq[(cuniq["ask"] >= 0.80) & (cuniq["series"] == ser) & (cuniq["leg_side"] == sd)]
                if len(sub):
                    by_s.append(summarize_legs(sub, f"{ser} {sd}", "ask"))
        real_combos["uniq_ask80_by_series_side"] = by_s
        # Worst placed busted legs (ask>=0.90)
        wb = cuniq[(cuniq["ask"] >= 0.90) & (cuniq["hit"] == 0)].sort_values("ask", ascending=False).head(15)
        real_combos["worst_placed_busts_90"] = [
            {
                "pt_date": r["pt_date"],
                "series": r["series"],
                "team": r["team"],
                "leg": r["leg_text"],
                "side": r["leg_side"],
                "ask": round(float(r["ask"]), 3),
                "cal_p": round(float(r["cal_p"]), 3) if pd.notna(r["cal_p"]) else None,
                "is_ot": bool(r["is_ot"]) if pd.notna(r["is_ot"]) else None,
                "score": f"{int(r['home_score'])}-{int(r['away_score'])}" if pd.notna(r["home_score"]) else None,
                "n_tickets": int(((cdf_g["ticker"] == r["ticker"]) & (cdf_g["leg_side"] == r["leg_side"])).sum()),
            }
            for _, r in wb.iterrows()
        ]

    # Save JSON
    result = {
        "generated_pt": "2026-12-23",
        "seals": {
            "teamtotal_excluded": True,
            "coaching_pace_unsealed": False,
            "frozen_wf_touched": False,
            "flipped_neutral_excluded": sorted(FLIPPED_NEUTRAL_GAMES),
        },
        "multiseason_2024_2026": multiseason,
        "dec_sample_meta": dec_sample_meta,
        "overview": overview,
        "ask_buckets": ask_buckets,
        "pmod_buckets": pmod_buckets,
        "by_series_side_a80": by_series_side_a80,
        "by_series_side_a90": by_series_side_a90,
        "by_series_side_p80": by_series_side_p80,
        "failure_modes_a80": failure_modes_a80,
        "failure_modes_a90": failure_modes_a90,
        "risk_slices_a80": risk_slices_a80,
        "rules_pmod80_screening": rules_pmod80,
        "rules_ask80_screening": rules_ask80,
        "worst_busts_a92": worst_bust_rows,
        "real_combos": real_combos,
    }
    out_path = OUT / "results.json"
    out_path.write_text(json.dumps(result, indent=2))
    print(f"Wrote {out_path}")
    print("=== DEC SAMPLE ===", dec_sample_meta)
    print("=== MULTISEASON OT ===", multiseason["ot_rate_pct"], "% OT,", "extra pts:", multiseason["ot_extra_pts_mean"])
    print("=== OVERVIEW ===")
    for k, v in overview.items():
        if v.get("n", 0) > 0:
            print(f"  {k:22s}: n={v['n']:5d} bust={v['bust_pct']:5.2f}% (imp {v['implied_bust_pct']:5.2f}%, ex {v['excess_bust_pp']:+5.2f}pp) ask={v['mean_ask']:.3f} hit-ask={v['hit_minus_ask_pp']:+5.2f}pp ceilROI={v['roi_ceil_pct']:+6.2f}% {v['roi_ceil_ci']}")
    print("=== REAL COMBOS ===")
    for k in ["occ_ask_ge_80", "occ_ask_ge_90", "uniq_ask_ge_80", "uniq_ask_ge_90", "uniq_cal_ge_90", "uniq_cal_ge_95"]:
        v = real_combos.get(k)
        if v and v.get("n", 0) > 0:
            print(f"  {k:22s}: n={v['n']:4d} bust={v['bust_pct']:5.2f}% (imp {v['implied_bust_pct']:5.2f}%, ex {v['excess_bust_pp']:+5.2f}pp) hit-ask={v['hit_minus_ask_pp']:+5.2f}pp ceilROI={v['roi_ceil_pct']:+6.2f}% {v['roi_ceil_ci']}")
    print("=== PMOD>=0.80 RULES ===")
    for r in rules_pmod80:
        print(f"  {r['rule_id']:9s}: excl={r['excl_pct']:4.1f}% caught={r['busts_caught_pct']:4.1f}% excl_b={r['excl_bust_pct']:5.2f}% kept_b={r['kept_bust_pct']:5.2f}% ({r['delta_bust_pp']:+5.2f}pp) keptROI={r['kept']['roi_ceil_pct']:+6.2f}%")
    print("=== ASK>=0.80 RULES ===")
    for r in rules_ask80:
        print(f"  {r['rule_id']:9s}: excl={r['excl_pct']:4.1f}% caught={r['busts_caught_pct']:4.1f}% excl_b={r['excl_bust_pct']:5.2f}% kept_b={r['kept_bust_pct']:5.2f}% ({r['delta_bust_pp']:+5.2f}pp) keptROI={r['kept']['roi_ceil_pct']:+6.2f}%")


if __name__ == "__main__":
    main()
