#!/usr/bin/env python3
"""GH-029 Kalshi Dec-2026 holdout validation."""
import numpy as np
import pandas as pd
from scipy.special import logit
from gh029_lib import (WORK, boot_mean, boot_slope, boot_gate_lift, boot_group_diff,
                       brier, logloss, fee_cent, add_multiplicity)

SPORT_ORDER = ["NBA", "NFL", "NHL"]


def prep_kalshi(K):
    K = K.copy()
    K["snapshot_ts"] = pd.to_datetime(K["snapshot_ts"], utc=True)
    K = K.sort_values(["ticker", "snapshot_ts"]).reset_index(drop=True)
    g = K.groupby("ticker", sort=False)
    prev_ts = g["snapshot_ts"].shift()
    prev_ask = g["yes_ask"].shift()
    prev_bid = g["yes_bid"].shift()
    prev_model = g["model_p"].shift()
    chg = (K["yes_ask"] != prev_ask) | (K["yes_bid"] != prev_bid) | prev_ts.isna()
    K["_chg"] = chg
    K["_gap_min"] = (K["snapshot_ts"] - prev_ts).dt.total_seconds() / 60.0
    last = np.where(chg, K["snapshot_ts"], pd.NaT)
    K["_last_chg"] = pd.Series(last, index=K.index).groupby(K["ticker"]).ffill()
    K["quote_age_min"] = ((K["snapshot_ts"] - K["_last_chg"]).dt.total_seconds() / 60.0).fillna(0.0)
    K["quote_unchanged_prev"] = ~chg
    K["prev_yes_ask"] = prev_ask
    K["prev_model_p"] = prev_model
    K["model_chg_1pp"] = (K["model_p"] - prev_model).abs() >= 0.01
    K["model_chg_05pp"] = (K["model_p"] - prev_model).abs() >= 0.005
    K["stale_model_move_1pp"] = (K["quote_age_min"] > 0) & K["model_chg_1pp"]
    K["stale_model_move_05pp"] = (K["quote_age_min"] > 0) & K["model_chg_05pp"]
    K["mid"] = (K["yes_bid"] + K["yes_ask"]) / 2.0
    K["spread"] = K["yes_ask"] - K["yes_bid"]
    K["y"] = (K["result"] == "yes").astype(float)
    return K


def pick_snaps(K, target, window=None, need_ask_model=False):
    a = K
    if window is not None:
        a = a[(a["minutes_to_tip"] >= float(window[0])) & (a["minutes_to_tip"] <= float(window[1]))]
    if need_ask_model:
        a = a[a["ask_valid"].astype(bool) & a["model_p"].notna()]
    a = a.copy()
    a["_dist"] = (a["minutes_to_tip"] - float(target)).abs()
    a = a.sort_values(["ticker", "_dist", "snapshot_ts"], ascending=[True, True, False])
    s = a.drop_duplicates("ticker", keep="first").copy()
    s["target_err_min"] = s["minutes_to_tip"] - float(target)
    return s


def add_model_cols(df, w_model):
    x = df.copy()
    x["p_blend"] = (1.0 - w_model) * x["mid"] + w_model * x["model_p"]
    x["edge"] = x["model_p"] - x["yes_ask"]
    x["edge_blend"] = x["p_blend"] - x["yes_ask"]
    x["fee"] = fee_cent(x["yes_ask"].to_numpy(float))
    x["roi_raw"] = x["y"] / x["yes_ask"] - 1.0
    x["roi_fee"] = (x["y"] - x["yes_ask"] - x["fee"]) / (x["yes_ask"] + x["fee"])
    x["clv_mid_minus_ask"] = x["mid"] - x["yes_ask"]
    x["fresh"] = x["quote_age_min"] <= 0.0
    x["fresh60"] = x["quote_age_min"] <= 60.0
    x["spread05"] = x["spread"] <= 0.05
    x["spread02"] = x["spread"] <= 0.02
    return x


def calibration_summary(df, label, w_model):
    rows = []
    for mn, pcol in [("model_p", "model_p"), ("mid", "mid"), ("ask", "yes_ask"), ("blend", "p_blend")]:
        y = df["y"].to_numpy(float)
        p = df[pcol].to_numpy(float)
        rows.append({"sample": label, "p": mn, "brier": brier(y, p), "logloss": logloss(y, p),
                     "n": int(len(df))})
    return rows


def paired_cal_tests(df, label, w_model, sport_tag=None):
    recs = []
    y = df["y"].to_numpy(float)
    cl_ev = (df["game_key"].astype(str) + "|" + df["sport"].astype(str)).values
    cl_dt = df["date_et"].astype(str).values
    for metric_name, fn in [
        ("brier", lambda p: (p - y) ** 2),
        ("logloss", lambda p: np.logaddexp(0, logit(np.clip(p, 1e-9, 1 - 1e-9))) -
         y * logit(np.clip(p, 1e-9, 1 - 1e-9))),
    ]:
        pm = df["model_p"].to_numpy(float)
        pmid = df["mid"].to_numpy(float)
        pask = df["yes_ask"].to_numpy(float)
        pbl = df["p_blend"].to_numpy(float)
        for comp_name, comp_p in [("mid", pmid), ("ask", pask)]:
            diff = fn(pm) - fn(comp_p)
            ev = boot_mean(diff, cl_ev)
            dt = boot_mean(diff, cl_dt)
            recs.append({
                "family": "kalshi_calibration", "test": f"{label}|{metric_name}|model_minus_{comp_name}",
                "sample": label, "metric": metric_name, "comparator": comp_name,
                "mean_diff": ev["mean"], "ci_lo": ev["ci_lo"], "ci_hi": ev["ci_hi"],
                "p_event": ev["p"], "ci_lo_date": dt["ci_lo"], "ci_hi_date": dt["ci_hi"],
                "p_date": dt["p"], "n": int(len(df)),
            })
        for comp_name, comp_p in [("mid", pmid), ("ask", pask), ("model", pm)]:
            diff = fn(pbl) - fn(comp_p)
            ev = boot_mean(diff, cl_ev)
            dt = boot_mean(diff, cl_dt)
            recs.append({
                "family": "kalshi_calibration", "test": f"{label}|{metric_name}|blend_minus_{comp_name}",
                "sample": label, "metric": metric_name, "comparator": f"blend_minus_{comp_name}",
                "mean_diff": ev["mean"], "ci_lo": ev["ci_lo"], "ci_hi": ev["ci_hi"],
                "p_event": ev["p"], "ci_lo_date": dt["ci_lo"], "ci_hi_date": dt["ci_hi"],
                "p_date": dt["p"], "n": int(len(df)),
            })
    return recs


def gate_sets(df, threshold):
    base = df["edge"] >= threshold
    return {
        "G0_ungated": base,
        "G1_fresh_quote": base & df["fresh"].to_numpy(bool),
        "G2_fresh60": base & df["fresh60"].to_numpy(bool),
        "G3_haircut": base & (df["edge_blend"] >= threshold).to_numpy(bool),
        "G4_fresh_haircut": base & df["fresh"].to_numpy(bool) & (df["edge_blend"] >= threshold).to_numpy(bool),
        "G5_spread05": base & df["spread05"].to_numpy(bool),
        "G6_fresh_spread05": base & df["fresh"].to_numpy(bool) & df["spread05"].to_numpy(bool),
        "G7_fresh_haircut_spread05": base & df["fresh"].to_numpy(bool) &
            (df["edge_blend"] >= threshold).to_numpy(bool) & df["spread05"].to_numpy(bool),
        "G8_spread02": base & df["spread02"].to_numpy(bool),
        "G9_fresh_spread02": base & df["fresh"].to_numpy(bool) & df["spread02"].to_numpy(bool),
    }


def candidate_summary(df, label, thresholds=(0.0, 0.01, 0.02, 0.03, 0.05)):
    out = {}
    for thr in thresholds:
        d = {"threshold": float(thr), "gates": {}}
        for gname, mask in gate_sets(df, thr).items():
            z = df[mask]
            clv = z["clv_mid_minus_ask"].dropna()
            d["gates"][gname] = {
                "n": int(len(z)),
                "n_games": int(z["game_key"].nunique()),
                "n_dates": int(z["date_et"].nunique()),
                "hit_rate": float(z["y"].mean()) if len(z) else None,
                "mean_ask": float(z["yes_ask"].mean()) if len(z) else None,
                "mean_model_p": float(z["model_p"].mean()) if len(z) else None,
                "mean_mid": float(z["mid"].mean()) if len(z) else None,
                "mean_edge": float(z["edge"].mean()) if len(z) else None,
                "mean_blend_edge": float(z["edge_blend"].mean()) if len(z) else None,
                "roi_raw": float(z["roi_raw"].mean()) if len(z) else None,
                "roi_fee_proxy": float(z["roi_fee"].mean()) if len(z) else None,
                "clv_n": int(len(clv)),
                "clv_mid_minus_ask_mean": float(clv.mean()) if len(clv) else None,
            }
        out[str(thr)] = d
    return out


def gate_lift_tests_k(df, label, threshold, metrics=("roi_raw", "roi_fee", "roi_fee", "clv_mid_minus_ask")):
    recs = []
    masks = gate_sets(df, threshold)
    base = masks["G0_ungated"].to_numpy(bool)
    for metric in ["roi_raw", "roi_fee", "clv_mid_minus_ask"]:
        val = df[metric].to_numpy(float)
        for gname, gmask in masks.items():
            if gname == "G0_ungated":
                continue
            ev = boot_gate_lift(val, gmask.to_numpy(bool), base,
                                (df["game_key"].astype(str) + "|" + df["sport"].astype(str)).values)
            dt = boot_gate_lift(val, gmask.to_numpy(bool), base, df["date_et"].astype(str).values)
            if ev is None:
                continue
            recs.append({
                "family": f"kalshi_gate_lift_thr{threshold}",
                "test": f"{label}|{metric}|{gname}_minus_G0",
                "sample": label, "threshold": float(threshold), "metric": metric, "gate": gname,
                "n_base": ev["n_base"], "n_gate": ev["n_gate"],
                "mean_base": ev["mean_base"], "mean_gate": ev["mean_gate"],
                "lift": ev["lift"], "ci_lo": ev["ci_lo"], "ci_hi": ev["ci_hi"],
                "p_event": ev["p"],
                "ci_lo_date": dt["ci_lo"] if dt else None,
                "ci_hi_date": dt["ci_hi"] if dt else None,
                "p_date": dt["p"] if dt else None,
            })
    return recs


def kalshi_stats(K, scoring, early, target_scoring=30.0, target_early=120.0):
    d = K[K["ask_valid"].astype(bool)].copy()
    qs = [0, 0.01, 0.25, 0.5, 0.75, 0.95, 0.99, 1.0]
    def qs_dict(s):
        s = pd.Series(s).replace([np.inf, -np.inf], np.nan).dropna()
        return {str(q): float(s.quantile(q)) for q in qs} if len(s) else {}
    spread = d["yes_ask"] - d["yes_bid"]
    out = {
        "settled_rows": int(len(K)),
        "settled_tickers": int(K["ticker"].nunique()),
        "settled_rows_ask_valid": int(len(d)),
        "settled_dates_et": int(K["date_et"].nunique()),
        "settled_games": int(K["game_key"].nunique()),
        "date_range_et": [str(K["date_et"].min()), str(K["date_et"].max())],
        "sports": {str(k): int(v) for k, v in K["sport"].value_counts().items()},
        "quote_age_min_quantiles_all": qs_dict(d["quote_age_min"]),
        "quote_age_zero_share_all": float((d["quote_age_min"] <= 0).mean()),
        "quote_unchanged_prev_share_all": float(d["quote_unchanged_prev"].mean()),
        "spread_quantiles_all": {str(q): float(spread.quantile(q)) for q in [0, .5, .9, .99, 1.0]},
        "crossed_spread_rows": int((spread < 0).sum()),
        "wide5_gt5c_all_rows": int((spread > 0.05).sum()),
        "wide5_gt5c_all_share": float((spread > 0.05).mean()),
        "wide10_gt10c_all_rows": int((spread > 0.10).sum()),
        "wide10_gt10c_all_share": float((spread > 0.10).mean()),
        "spread_le5c_all_rows": int((spread <= 0.05).sum()),
        "spread_le5c_all_share": float((spread <= 0.05).mean()),
        "model_change_rates_all_transitions": {
            "ge_1pp": float(K["model_chg_1pp"].mean()),
            "ge_05pp": float(K["model_chg_05pp"].mean()),
            "stale_model_move_1pp_rows": int(K["stale_model_move_1pp"].sum()),
            "stale_model_move_1pp_share": float(K["stale_model_move_1pp"].mean()),
            "stale_model_move_05pp_rows": int(K["stale_model_move_05pp"].sum()),
        },
        "model_age_min_quantiles_all": qs_dict(K["model_age_min"]),
        "scoring_quote_age_quantiles": qs_dict(scoring["quote_age_min"]),
        "scoring_stale_share": float((scoring["quote_age_min"] > 0).mean()) if len(scoring) else None,
        "scoring_stale_model_move_1pp_rows": int(scoring["stale_model_move_1pp"].sum()) if len(scoring) else 0,
        "early_quote_age_quantiles": qs_dict(early["quote_age_min"]),
        "early_stale_share": float((early["quote_age_min"] > 0).mean()) if len(early) else None,
        "early_stale_model_move_1pp_rows": int(early["stale_model_move_1pp"].sum()) if len(early) else 0,
    }
    for sp, g in d.groupby("sport", observed=True):
        out[f"model_age_median_{sp}"] = float(g["model_age_min"].median())
    return out


def early_dev_persistence(early, scoring):
    e = early[["ticker", "sport", "game_key", "date_et", "model_p", "mid", "quote_age_min",
               "minutes_to_tip"]].copy()
    s = scoring[["ticker", "model_p", "mid", "quote_age_min", "minutes_to_tip"]].copy()
    m = e.merge(s, on="ticker", suffixes=("_early", "_late"))
    m["dev_early"] = m["model_p_early"] - m["mid_early"]
    m["dev_late"] = m["model_p_late"] - m["mid_late"]
    out = {"n_matched": int(len(m)), "n_dates": int(m["date_et"].nunique())}
    if len(m) == 0:
        return out
    # major one-label mismatch: model_p vs mid; late minus early is not needed
    cl = (m["game_key"].astype(str) + "|" + m["sport"].astype(str)).values
    out["dev_late_on_dev_early"] = boot_slope(m["dev_early"].values, m["dev_late"].values, cl)
    out["mean_abs_dev_early"] = float(m["dev_early"].abs().mean())
    out["mean_abs_dev_late"] = float(m["dev_late"].abs().mean())
    out["mean_abs_ratio_late_early"] = float(m["dev_late"].abs().mean() / m["dev_early"].abs().mean()) if m["dev_early"].abs().mean() > 0 else None
    z = m[m["dev_early"].abs() >= 0.02]
    out["conditional_ge2pp_n"] = int(len(z))
    if len(z):
        out["conditional_ge2pp_abs_ratio"] = float((z["dev_late"].abs() / z["dev_early"].abs()).mean())
        out["conditional_ge2pp_signed_ratio"] = float((z["dev_late"] / z["dev_early"]).mean())
        out["conditional_ge2pp_mean_early"] = float(z["dev_early"].mean())
        out["conditional_ge2pp_mean_late"] = float(z["dev_late"].mean())
    for name, mask in [("fresh_early", m["quote_age_min_early"].to_numpy() <= 0),
                       ("stale_early", m["quote_age_min_early"].to_numpy() > 0),
                       ("age_ge_60", m["quote_age_min_early"].to_numpy() >= 60)]:
        zz = m[mask]
        if len(zz) >= 10:
            sl = boot_slope(zz["dev_early"].values, zz["dev_late"].values, cl[mask])
            out[f"slope_{name}"] = sl
    return out


def build_kalshi_section(K, w_transfer_by_sport, targets=(30.0, 120.0)):
    sel_scoring_all = pick_snaps(K, 30.0, window=None)
    sel_target30_unwindowed = sel_scoring_all
    sel_early_all = pick_snaps(K, 120.0, window=(60.0, 240.0))
    sat_ok_sc = ~sel_scoring_all["saturated"].fillna(False).astype(bool)
    sat_ok_er = ~sel_early_all["saturated"].fillna(False).astype(bool)
    scoring_core = sel_scoring_all[(sel_scoring_all["ask_valid"].astype(bool)) &
                                   sel_scoring_all["model_p"].notna() & sel_scoring_all["mid"].notna() &
                                   sat_ok_sc].copy()
    early_core = sel_early_all[(sel_early_all["ask_valid"].astype(bool)) &
                               sel_early_all["model_p"].notna() & sel_early_all["mid"].notna() &
                               sat_ok_er].copy()
    w_nba = float(w_transfer_by_sport.get("NBA", np.mean(list(w_transfer_by_sport.values()))))
    w_nhl = float(w_transfer_by_sport.get("NHL", np.mean(list(w_transfer_by_sport.values()))))
    w_default = float(np.mean(list(w_transfer_by_sport.values())))
    scoring_core["w_used"] = scoring_core["sport"].map({"NBA": w_nba, "NHL": w_nhl}).fillna(w_default)
    early_core["w_used"] = early_core["sport"].map({"NBA": w_nba, "NHL": w_nhl}).fillna(w_default)
    # default pooled fixed weight for headline; sport-specific in detail
    sc = add_model_cols(scoring_core, w_default)
    er = add_model_cols(early_core, w_default)

    stats = kalshi_stats(K, sc, er, target_scoring=30.0, target_early=120.0)
    stats["scoring_selected_n_all"] = int(len(sel_scoring_all))
    stats["scoring_core_n"] = int(len(sc))
    stats["scoring_core_dates"] = int(sc["date_et"].nunique())
    stats["scoring_core_games"] = int(sc["game_key"].nunique())
    stats["scoring_spread_quantiles"] = {str(q): float(sc["spread"].quantile(q)) for q in [0, .01, .25, .5, .75, .95, .99, 1.0]}
    stats["scoring_core_wide5_gt5c_rows"] = int((sc["spread"] > 0.05).sum())
    stats["scoring_core_wide5_gt5c_share"] = float((sc["spread"] > 0.05).mean())
    stats["scoring_selected_all_wide5_gt5c_rows"] = int((sel_scoring_all["spread"] > 0.05).sum())
    stats["scoring_selected_all_wide5_gt5c_share"] = float((sel_scoring_all["spread"] > 0.05).mean())
    stats["early_selected_n_all"] = int(len(sel_early_all))
    stats["early_core_n"] = int(len(er))
    stats["early_core_dates"] = int(er["date_et"].nunique())
    stats["early_core_games"] = int(er["game_key"].nunique())
    stats["early_spread_quantiles"] = {str(q): float(er["spread"].quantile(q)) for q in [0, .01, .25, .5, .75, .95, .99, 1.0]}
    stats["early_core_wide5_gt5c_rows"] = int((er["spread"] > 0.05).sum())
    stats["early_core_wide5_gt5c_share"] = float((er["spread"] > 0.05).mean())
    stats["w_transfer_by_sport"] = w_transfer_by_sport
    stats["w_transfer_default_used_headline"] = w_default
    stats["unwindowed_target30_n"] = int(len(sel_target30_unwindowed))

    cal = calibration_summary(sc, "scoring_30m", w_default)
    cal += calibration_summary(er, "early_120m", w_default)
    cal_tests = paired_cal_tests(sc, "scoring_30m", w_default) + paired_cal_tests(er, "early_120m", w_default)

    # weight sensitivity on scoring and early, no fitting to holdout (diagnostic only)
    cal_w = []
    for w in [0.0, 0.10, 0.15, 0.22, 0.25, 0.50, 0.78, 1.0]:
        for lab, z in [("scoring_30m", sc), ("early_120m", er)]:
            for mn, pcol in [("model_p", "model_p"), ("mid", "mid"), ("ask", "yes_ask")]:
                if pcol == "model_p":
                    p = z["model_p"].to_numpy(float)
                elif pcol == "mid":
                    p = z["mid"].to_numpy(float)
                else:
                    p = z["yes_ask"].to_numpy(float)
                cal_w.append({"sample": lab, "weight_model": w, "predictor": mn,
                              "brier": brier(z["y"].to_numpy(float), p),
                              "logloss": logloss(z["y"].to_numpy(float), p), "n": int(len(z))})
            p = (1.0 - w) * z["mid"].to_numpy(float) + w * z["model_p"].to_numpy(float)
            cal_w.append({"sample": lab, "weight_model": w, "predictor": "blend",
                          "brier": brier(z["y"].to_numpy(float), p),
                          "logloss": logloss(z["y"].to_numpy(float), p), "n": int(len(z))})

    cand_scoring = candidate_summary(sc, "scoring_30m")
    cand_early = candidate_summary(er, "early_120m")
    lift = []
    for thr in [0.0, 0.01, 0.02, 0.03, 0.05]:
        lift += gate_lift_tests_k(sc, "scoring_30m", thr)
        lift += gate_lift_tests_k(er, "early_120m", thr)
    level_tests = []
    for lab, z in [("scoring_30m", sc), ("early_120m", er)]:
        for thr in [0.0, 0.01, 0.02, 0.03, 0.05]:
            for gname, gmask in gate_sets(z, thr).items():
                zz = z[gmask]
                if len(zz) == 0:
                    continue
                for metric in ["roi_fee", "roi_raw", "clv_mid_minus_ask"]:
                    ev = boot_mean(zz[metric].to_numpy(float),
                                   (zz["game_key"].astype(str) + "|" + zz["sport"].astype(str)).values)
                    dt = boot_mean(zz[metric].to_numpy(float), zz["date_et"].astype(str).values)
                    if ev is None:
                        continue
                    level_tests.append({
                        "family": f"kalshi_gate_level_thr{thr}",
                        "test": f"{lab}|{metric}|{gname}_vs_0",
                        "sample": lab, "threshold": float(thr), "metric": metric, "gate": gname,
                        "estimate": ev["mean"], "ci_lo": ev["ci_lo"], "ci_hi": ev["ci_hi"],
                        "p_event": ev["p"],
                        "ci_lo_date": dt["ci_lo"] if dt else None,
                        "ci_hi_date": dt["ci_hi"] if dt else None,
                        "p_date": dt["p"] if dt else None, "n": ev["n"],
                    })

    early_match_all = early_dev_persistence(early_core, scoring_core)

    section = {
        "coverage": stats,
        "scoring_calibration": cal,
        "weight_sensitivity": cal_w,
        "scoring_candidates": cand_scoring,
        "early_candidates": cand_early,
        "early_to_late_deviation": early_match_all,
        "calibration_tests": cal_tests,
        "gate_lift_tests": lift,
        "gate_level_tests": level_tests,
        "notes": [
            "Kalshi holdout is model-vs-single-venue mid; it does not observe multi-book consensus.",
            "quote_age_min is minutes since the Kalshi yes bid or ask last changed in quote_time_log snapshots; 0 means changed at this snapshot.",
            "fixed historical transfer weight w on model is applied to Kalshi mid; not fitted on holdout.",
            "fee proxy uses exact Kalshi cent-ceiling fee per contract on ask cost.",
        ],
    }
    return section, sc, er
