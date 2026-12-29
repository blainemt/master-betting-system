#!/usr/bin/env python3
"""GH-029 historical multi-book processing."""
import os
import math
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from gh029_lib import (WORK, SPORTS, TRAIN_SEASONS, FOLDS, THRESHOLDS,
                       boot_mean, boot_slope, boot_gate_lift, boot_group_diff,
                       fit_const, fit_eta, fit_age_stale, zprep, brier, logloss,
                       fee_cent, load_panel)


def reversion_block(t, label):
    out = {
        "label": label,
        "n_transitions": int(len(t)),
        "n_events": int(t["event_id"].nunique()),
        "n_dates": int(t["date_et"].nunique()),
    }
    cl_ev = (t["event_id"].astype(str) + "|" + t["sport"].astype(str)).values
    cl_dt = (t["date_et"].astype(str) + "|" + t["sport"].astype(str)).values
    out["slope_event"] = boot_slope(t["prev_dev"].values, t["dev"].values, cl_ev)
    out["slope_date"] = boot_slope(t["prev_dev"].values, t["dev"].values, cl_dt)
    cells = []
    for thr in [0.02, 0.03, 0.05]:
        for sign, sname in [(-1, "neg"), (1, "pos")]:
            z = t[(np.sign(t["prev_dev"]) == sign) & (t["prev_dev"].abs() >= thr)]
            if len(z) == 0:
                continue
            abs_prev = z["prev_dev"].abs().values
            abs_cur = z["dev"].abs().values
            red = abs_prev - abs_cur
            ev = boot_mean(red, (z["event_id"].astype(str) + "|" + z["sport"].astype(str)).values)
            dt = boot_mean(red, (z["date_et"].astype(str) + "|" + z["sport"].astype(str)).values)
            cells.append({
                "threshold": thr, "sign": sname, "n": int(len(z)),
                "mean_prev_dev": float(z["prev_dev"].mean()),
                "mean_cur_dev": float(z["dev"].mean()),
                "mean_signed_ratio": float((z["dev"] / z["prev_dev"]).mean()),
                "mean_keep_abs": float((abs_cur / abs_prev).mean()),
                "same_sign_share": float((np.sign(z["dev"]) == np.sign(z["prev_dev"])).mean()),
                "mean_abs_reduction": float(red.mean()),
                "abs_reduction_ci_lo": ev["ci_lo"] if ev else None,
                "abs_reduction_ci_hi": ev["ci_hi"] if ev else None,
                "p_abs_reduction_event": ev["p"] if ev else None,
                "abs_reduction_ci_date_lo": dt["ci_lo"] if dt else None,
                "abs_reduction_ci_date_hi": dt["ci_hi"] if dt else None,
                "p_abs_reduction_date": dt["p"] if dt else None,
            })
    out["outlier_cells"] = cells
    z = t[t["prev_dev"].abs() >= 0.02].copy()
    mask_same = z["same_all"].astype(bool).values
    mask_chg = ~mask_same
    clze = (z["event_id"].astype(str) + "|" + z["sport"].astype(str)).values
    clzd = (z["date_et"].astype(str) + "|" + z["sport"].astype(str)).values
    out["unchanged_vs_changed"] = {
        "threshold": 0.02,
        "n_unchanged": int(mask_same.sum()), "n_changed": int(mask_chg.sum()),
        "mean_prev_dev_abs_unchanged": float(z["prev_dev"].abs()[mask_same].mean()),
        "mean_cur_dev_abs_unchanged": float(z["dev"].abs()[mask_same].mean()),
        "mean_prev_dev_abs_changed": float(z["prev_dev"].abs()[mask_chg].mean()),
        "mean_cur_dev_abs_changed": float(z["dev"].abs()[mask_chg].mean()),
        "signed_ratio_unchanged": float((z["dev"] / z["prev_dev"])[mask_same].mean()),
        "signed_ratio_changed": float((z["dev"] / z["prev_dev"])[mask_chg].mean()),
        "diff_abs_cur_unchanged_minus_changed_event":
            boot_group_diff(z["dev"].abs().values, mask_same, mask_chg, clze),
        "diff_abs_cur_unchanged_minus_changed_date":
            boot_group_diff(z["dev"].abs().values, mask_same, mask_chg, clzd),
    }
    gmin = t["gap_h"].values * 60.0
    out["unobservable_short_lag_bins_min"] = {
        "0-1m": int(np.sum((gmin >= 0) & (gmin < 1))),
        "1-5m": int(np.sum((gmin >= 1) & (gmin < 5))),
        "5-15m": int(np.sum((gmin >= 5) & (gmin < 15))),
        "15-30m": int(np.sum((gmin >= 15) & (gmin < 30))),
        "30-60m": int(np.sum((gmin >= 30) & (gmin < 60))),
    }
    gb = []
    for lo, hi, name in [(0, 4, "<=4h"), (4, 6.5, "4-6.5h"), (6.5, 12, "6.5-12h"),
                         (12, 20, "12-20h"), (20, 30, "20-30h")]:
        zz = t[(t["gap_h"] >= lo) & (t["gap_h"] < hi) & (t["prev_dev"].abs() >= 0.02)]
        if len(zz) < 10:
            continue
        sl = boot_slope(zz["prev_dev"].values, zz["dev"].values,
                        (zz["event_id"].astype(str) + "|" + zz["sport"].astype(str)).values)
        gb.append({"bucket_h": name, "n": int(len(zz)),
                   "mean_abs_prev": float(zz["prev_dev"].abs().mean()),
                   "mean_abs_cur": float(zz["dev"].abs().mean()),
                   "slope": sl["slope"] if sl else None,
                   "slope_ci_lo": sl["slope_ci_lo"] if sl else None,
                   "slope_ci_hi": sl["slope_ci_hi"] if sl else None})
    out["lag_buckets"] = gb
    out["min_gap_h"] = float(t["gap_h"].min()) if len(t) else None
    out["max_gap_h"] = float(t["gap_h"].max()) if len(t) else None
    zz = t[t["prev_dev"].abs() >= 0.02]
    bk = (zz.groupby("book").agg(n=("dev", "size"),
                                 prev_abs=("prev_dev", lambda s: float(s.abs().mean())),
                                 cur_abs=("dev", lambda s: float(s.abs().mean())),
                                 mean_cur=("dev", "mean"))
          .sort_values("n", ascending=False).head(8).reset_index())
    out["by_book"] = bk.to_dict(orient="records")
    pb = pd.cut(t["prev_pnv"].astype(float), [0, 0.35, 0.65, 1.0])
    bkt = []
    for lab, zz in t[t["prev_dev"].abs() >= 0.02].groupby(pb, observed=True):
        if len(zz) < 10:
            continue
        bkt.append({"prev_pnv_bucket": str(lab), "n": int(len(zz)),
                    "mean_prev_dev": float(zz["prev_dev"].mean()),
                    "mean_cur_dev": float(zz["dev"].mean()),
                    "mean_keep_abs": float((zz["dev"].abs() / zz["prev_dev"].abs()).mean())})
    out["by_price_bucket"] = bkt
    return out


def process_sport(tag):
    d = load_panel(tag)
    m = pd.read_parquet(os.path.join(WORK, f"panel_multi_{tag}.parquet"))
    matched_outcome = d[d["y_over"].notna()].copy()
    matched = matched_outcome[matched_outcome["cons"].notna() & matched_outcome["pnv"].notna()].copy()
    panel = {
        "rows_pretip_after_price_filters": int(len(d)),
        "events": int(d["event_id"].nunique()),
        "dates_et": int(d["date_et"].nunique()),
        "rows_matched_outcome": int(len(matched_outcome)),
        "matched_outcome_share": float(len(matched_outcome) / len(d)),
        "rows_outcome_and_consensus": int(len(matched)),
        "matched_outcome_and_consensus_share": float(len(matched) / len(d)),
        "matched_by_season": {str(k): int(v) for k, v in matched_outcome["season"].value_counts().sort_index().items()},
        "rows_multi_snapshot": int((d["n_snap_ev"] >= 3).sum()),
        "events_multi_snapshot": int(d[d["n_snap_ev"] >= 3]["event_id"].nunique()),
        "matched_rows_multi": int((matched["n_snap_ev"] >= 3).sum()),
        "matched_outcome_and_consensus_by_season": {str(k): int(v) for k, v in matched["season"].value_counts().sort_index().items()},
        "multi_events_by_season": {str(k): int(v) for k, v in
                                   m.drop_duplicates("event_id")["season"].value_counts().sort_index().items()},
        "overround_gt_1_12": int((d["overround"] > 1.12).sum()),
        "overround_gt_1_10": int((d["overround"] > 1.10).sum()),
        "overround_gt_1_15": int((d["overround"] > 1.15).sum()),
        "conflict_flags": {c: int(d[c].sum()) for c in
                           ["conflict_dup", "conflict_hold", "conflict_asym",
                            "conflict_linechg_samep", "stale1", "outlier8", "outlier10"]},
        "conflict_any": int(d["conflict_any"].sum()),
        "single_snapshot_lead_min_quantiles": {str(q): float(np.nanquantile(
            d[d["n_snap_ev"] < 3]["lead_min"], q)) for q in [0, .5, .9, .99, 1]},
    }
    prev = {"by_threshold": [], "by_season_thr2pp": [], "by_snapshot_group_thr2pp": []}
    for thr in [0.01, 0.02, 0.03, 0.05, 0.08]:
        z = matched[matched["edge"] >= thr]
        prev["by_threshold"].append({
            "threshold": thr, "n": int(len(z)),
            "n_events": int(z["event_id"].nunique()), "n_dates": int(z["date_et"].nunique()),
            "hit_rate": float(z["y_side"].mean()) if len(z) else None,
            "mean_raw_p": float(z["raw_p"].mean()) if len(z) else None,
            "mean_fair_p": float(z["fair_p"].mean()) if len(z) else None,
            "mean_edge": float(z["edge"].mean()) if len(z) else None,
            "roi_raw": float(z["roi_raw"].mean()) if len(z) else None,
            "roi_fee_proxy": float(z["roi_fee"].mean()) if len(z) else None,
        })
    z2 = matched[matched["edge"] >= 0.02]
    for sn, z in z2.groupby("season", observed=True):
        prev["by_season_thr2pp"].append({
            "season": str(sn), "n": int(len(z)),
            "hit_rate": float(z["y_side"].mean()),
            "roi_raw": float(z["roi_raw"].mean()),
            "roi_fee_proxy": float(z["roi_fee"].mean()),
            "mean_edge": float(z["edge"].mean())})
    grp = np.where(z2["n_snap_ev"] < 3, "single",
                   np.where(z2["ev_pos"] == 1, "multi_pos1",
                            np.where(z2["ev_pos"] == 2, "multi_pos2", "multi_pos3")))
    for gname in ["single", "multi_pos1", "multi_pos2", "multi_pos3"]:
        z = z2[grp == gname]
        if len(z) == 0:
            continue
        clv = z["clv_future"].dropna()
        prev["by_snapshot_group_thr2pp"].append({
            "group": gname, "n": int(len(z)),
            "hit_rate": float(z["y_side"].mean()),
            "mean_edge": float(z["edge"].mean()),
            "mean_raw_p": float(z["raw_p"].mean()),
            "mean_fair_p": float(z["fair_p"].mean()),
            "roi_raw": float(z["roi_raw"].mean()),
            "roi_fee_proxy": float(z["roi_fee"].mean()),
            "clv_n": int(len(clv)),
            "clv_future_mean": float(clv.mean()) if len(clv) else None})

    t = m[m["has_prev"].fillna(False) & m["prev_cons"].notna() & m["cons"].notna() &
          m["prev_dev"].notna() & m["dev"].notna()].copy()
    t["sport"] = tag
    tcols = ["sport", "season", "date_et", "event_id", "book", "ms", "pn", "ev_pos",
             "gap_h", "prev_dev", "dev", "prev_pnv", "pnv", "prev_cons", "cons",
             "same_all", "one_sided", "line_chg_prices_same", "stale_cons_1pp",
             "quote_age_min", "prev_lead_min", "lead_min", "y_over"]
    t = t[tcols].copy()
    rev = reversion_block(t, tag)

    # walk-forward blend fits + OOS calibration
    s = matched.copy()
    zc, dz = zprep(s)
    s["zc"] = zc
    s["dz"] = dz
    s["xlead"] = np.log1p(s["lead_min"].astype(float) / 60.0)
    s["xage"] = np.log1p(s["quote_age_min"].astype(float) / 60.0)
    s["stale_bin"] = s["quote_age_min"].astype(float) > 0
    fold_summaries = []
    cal_tests = []
    cand_parts = []
    pooled_parts = []
    for fold_name, train_seasons, test_season in FOLDS:
        tr = s[s["season"].isin(train_seasons)].copy()
        te = s[s["season"] == test_season].copy()
        if len(tr) == 0 or len(te) == 0:
            continue
        ytr = tr["y_over"].to_numpy(float)
        fc = fit_const(ytr, tr["zc"].to_numpy(), tr["dz"].to_numpy())
        fl = fit_eta(ytr, tr["zc"].to_numpy(), tr["dz"].to_numpy(), tr["xlead"].to_numpy())
        age_ident = bool((tr["xage"].to_numpy() > 0).sum() >= 20)
        if age_ident:
            fa = fit_eta(ytr, tr["zc"].to_numpy(), tr["dz"].to_numpy(), tr["xage"].to_numpy())
            fa["b_identifiable"] = True
        else:
            fa = {"a": fc["a"], "b": 0.0, "loss": fc["loss"], "converged": False,
                  "w0": fc["w"], "b_identifiable": False}
        fe = None
        if tr["stale_bin"].any():
            fe = fit_age_stale(ytr, tr["zc"].to_numpy(), tr["dz"].to_numpy(),
                               tr["stale_bin"].to_numpy(float))
        yte = te["y_over"].to_numpy(float)
        zct = te["zc"].to_numpy()
        dzt = te["dz"].to_numpy()
        wc = fc["w"]
        wl = expit(fl["a"] + fl["b"] * te["xlead"].to_numpy())
        wa = expit(fa["a"] + fa["b"] * te["xage"].to_numpy())
        pb = expit(zct + dzt)
        pc = expit(zct)
        p_const = expit(zct + wc * dzt)
        p_lead = expit(zct + wl * dzt)
        p_age = expit(zct + wa * dzt)
        te["p_book"] = pb
        te["p_cons"] = pc
        te["p_const"] = p_const
        te["p_lead"] = p_lead
        te["p_age"] = p_age
        te["w_lead"] = wl
        te["w_const"] = wc

        def paired(pred, comp, comp_name, test_base, family="calibration_oos"):
            recs = []
            for metric_name, fn in [
                ("brier", lambda p: (p - yte) ** 2),
                ("logloss", lambda p: np.logaddexp(0, logit(np.clip(p, 1e-9, 1 - 1e-9))) -
                 yte * logit(np.clip(p, 1e-9, 1 - 1e-9))),
            ]:
                diff = fn(pred) - fn(comp)
                ev = boot_mean(diff, (te["event_id"].astype(str) + "|" + tag).values)
                dt = boot_mean(diff, (te["date_et"].astype(str)).values)
                recs.append({
                    "family": family, "test": f"{tag}|{fold_name}|{test_base}|{metric_name}|{comp_name}",
                    "sport": tag, "fold": fold_name, "metric": metric_name,
                    "comparator": comp_name, "mean_diff": ev["mean"] if ev else None,
                    "ci_lo": ev["ci_lo"] if ev else None, "ci_hi": ev["ci_hi"] if ev else None,
                    "p_event": ev["p"] if ev else None,
                    "ci_lo_date": dt["ci_lo"] if dt else None,
                    "ci_hi_date": dt["ci_hi"] if dt else None,
                    "p_date": dt["p"] if dt else None, "n": int(len(te)),
                })
            return recs

        cal_tests.extend(paired(p_lead, pb, "book", "lead_minus_book"))
        cal_tests.extend(paired(p_lead, pc, "cons", "lead_minus_cons"))
        cal_tests.extend(paired(p_lead, p_const, "const", "lead_minus_const", "calibration_extra"))
        cal_tests.extend(paired(p_const, pb, "book", "const_minus_book", "calibration_extra"))
        cal_tests.extend(paired(p_const, pc, "cons", "const_minus_cons", "calibration_extra"))
        cal_tests.extend(paired(p_age, p_const, "const", "age_minus_const", "calibration_extra"))

        stale_oos = None
        if fe is not None and te["stale_bin"].any():
            p_stale = expit(zct + expit(fe["a"] + fe["b"] * te["stale_bin"].to_numpy(float)) * dzt)
            diff_b = (p_stale - yte) ** 2 - (p_const - yte) ** 2
            ev = boot_mean(diff_b, (te["event_id"].astype(str) + "|" + tag).values)
            dt = boot_mean(diff_b, (te["date_et"].astype(str)).values)
            stale_oos = {
                "params": fe,
                "mean_brier_diff_stale_minus_const": float(diff_b.mean()),
                "ci_lo": ev["ci_lo"] if ev else None, "ci_hi": ev["ci_hi"] if ev else None,
                "p_event": ev["p"] if ev else None,
                "ci_lo_date": dt["ci_lo"] if dt else None,
                "ci_hi_date": dt["ci_hi"] if dt else None,
                "p_date": dt["p"] if dt else None,
                "n_stale_test": int(te["stale_bin"].sum()),
            }
        # candidate rows with blend edge and gates
        tec = te.copy()
        p_over_blend = expit(tec["zc"].to_numpy() + tec["w_lead"].to_numpy() * tec["dz"].to_numpy())
        fair_blend_side = np.where(tec["side"].to_numpy() == 0, p_over_blend, 1.0 - p_over_blend)
        tec["blend_edge"] = fair_blend_side - tec["raw_p"].to_numpy()
        fee = fee_cent(tec["raw_p"].to_numpy())
        tec["fee"] = fee
        tec["cand_roi_raw"] = tec["y_side"].to_numpy() / tec["raw_p"].to_numpy() - 1.0
        tec["cand_roi_fee"] = ((tec["y_side"].to_numpy() - tec["raw_p"].to_numpy() - fee) /
                               (tec["raw_p"].to_numpy() + fee))
        tec["cand_clv"] = tec["clv_future"].to_numpy()
        cand_cols = ["sport", "season", "date_et", "event_id", "book", "ms", "pn", "ev_pos",
                     "n_snap_ev", "edge", "blend_edge", "raw_p", "fair_p", "y_side", "side",
                     "cand_roi_raw", "cand_roi_fee", "cand_clv", "conflict_any", "conflict_dup",
                     "conflict_hold", "conflict_asym", "conflict_linechg_samep", "stale1",
                     "stale05", "outlier8", "outlier10", "is_closing", "quote_age_min", "lead_min"]
        tec["sport"] = tag
        cand_parts.append(tec.loc[tec["edge"] >= 0.0, cand_cols].copy())
        pooled_parts.append(tec[["season", "event_id", "date_et", "y_over", "p_book",
                                 "p_cons", "p_const", "p_lead", "p_age"]].copy())

        fold_summaries.append({
            "sport": tag, "fold": fold_name, "train_seasons": train_seasons,
            "test_season": test_season, "n_train": int(len(tr)), "n_test": int(len(te)),
            "fit_const": fc, "fit_lead": fl, "fit_age": fa,
            "age_identifiable": age_ident, "fit_stale_binary": fe, "stale_oos": stale_oos,
            "oos_metrics": {
                "book": {"brier": brier(yte, pb), "logloss": logloss(yte, pb)},
                "cons": {"brier": brier(yte, pc), "logloss": logloss(yte, pc)},
                "const": {"brier": brier(yte, p_const), "logloss": logloss(yte, p_const)},
                "lead": {"brier": brier(yte, p_lead), "logloss": logloss(yte, p_lead)},
                "age": {"brier": brier(yte, p_age), "logloss": logloss(yte, p_age)},
            },
            "w_at_lead_hours": {
                "0.1667": float(expit(fl["a"] + fl["b"] * math.log1p(0.1667))),
                "6": float(expit(fl["a"] + fl["b"] * math.log1p(6.0))),
                "18": float(expit(fl["a"] + fl["b"] * math.log1p(18.0))),
            },
        })

    trf = s[s["season"].isin(TRAIN_SEASONS)].copy()
    yf = trf["y_over"].to_numpy(float)
    fc_f = fit_const(yf, trf["zc"].to_numpy(), trf["dz"].to_numpy())
    fl_f = fit_eta(yf, trf["zc"].to_numpy(), trf["dz"].to_numpy(), trf["xlead"].to_numpy())
    fa_f = fit_eta(yf, trf["zc"].to_numpy(), trf["dz"].to_numpy(), trf["xage"].to_numpy())
    final_weights = {
        "const": fc_f, "lead": fl_f, "age": fa_f,
        "w_at_lead_hours": {
            "0.1667": float(expit(fl_f["a"] + fl_f["b"] * math.log1p(0.1667))),
            "6": float(expit(fl_f["a"] + fl_f["b"] * math.log1p(6.0))),
            "18": float(expit(fl_f["a"] + fl_f["b"] * math.log1p(18.0))),
        },
        "n_train": int(len(trf)),
    }
    summary = {
        "panel": panel, "edge_prevalence": prev, "reversion_by_sport": rev,
        "decay_folds": fold_summaries, "final_weights": final_weights,
    }
    return summary, t, pd.concat(cand_parts, ignore_index=True), cal_tests, pd.concat(pooled_parts, ignore_index=True)


def gate_masks(df, threshold):
    base = df["edge"] >= threshold
    conf_ok = ~df["conflict_any"].astype(bool)
    stale_ok = ~df["stale1"].astype(bool)
    out8_ok = ~df["outlier8"].astype(bool)
    hair_ok = df["blend_edge"] >= threshold
    return {
        "G0_ungated": base,
        "G1_conflict": base & conf_ok,
        "G2_stale": base & conf_ok & stale_ok,
        "G3_haircut": base & conf_ok & stale_ok & hair_ok,
        "G4_haircut_out8": base & conf_ok & stale_ok & hair_ok & out8_ok,
        "Gout8": base & out8_ok,
    }


def eval_gate_metrics(df, threshold):
    gates = gate_masks(df, threshold)
    out = {}
    for name, mask in gates.items():
        z = df[mask]
        clv = z["cand_clv"].dropna()
        out[name] = {
            "n": int(len(z)),
            "n_events": int(z["event_id"].nunique()),
            "n_dates": int(z["date_et"].nunique()),
            "hit_rate": float(z["y_side"].mean()) if len(z) else None,
            "mean_raw_p": float(z["raw_p"].mean()) if len(z) else None,
            "mean_edge": float(z["edge"].mean()) if len(z) else None,
            "mean_blend_edge": float(z["blend_edge"].mean()) if len(z) else None,
            "roi_raw": float(z["cand_roi_raw"].mean()) if len(z) else None,
            "roi_fee_proxy": float(z["cand_roi_fee"].mean()) if len(z) else None,
            "clv_n": int(len(clv)),
            "clv_future_mean": float(clv.mean()) if len(clv) else None,
        }
    return out


def gate_lift_tests(df, group_name, threshold, metrics=("cand_roi_raw", "cand_roi_fee", "cand_clv")):
    recs = []
    base = df["edge"] >= threshold
    gmasks = gate_masks(df, threshold)
    gates = {k: v for k, v in gmasks.items() if k != "G0_ungated"}
    for metric in metrics:
        for gname, gmask in gates.items():
            ev = boot_gate_lift(df[metric].to_numpy(float), gmask.to_numpy(bool), base.to_numpy(bool),
                                (df["event_id"].astype(str) + "|" + df["sport"].astype(str)).values)
            dt = boot_gate_lift(df[metric].to_numpy(float), gmask.to_numpy(bool), base.to_numpy(bool),
                                (df["date_et"].astype(str) + "|" + df["sport"].astype(str)).values)
            if ev is None:
                continue
            recs.append({
                "family": f"gate_lift_thr{threshold}",
                "test": f"{group_name}|{metric}|{gname}_minus_G0",
                "group": group_name, "threshold": threshold, "metric": metric, "gate": gname,
                "n_base": ev["n_base"], "n_gate": ev["n_gate"],
                "mean_base": ev["mean_base"], "mean_gate": ev["mean_gate"],
                "lift": ev["lift"], "ci_lo": ev["ci_lo"], "ci_hi": ev["ci_hi"],
                "p_event": ev["p"],
                "ci_lo_date": dt["ci_lo"] if dt else None,
                "ci_hi_date": dt["ci_hi"] if dt else None,
                "p_date": dt["p"] if dt else None,
            })
    return recs


def hist_gate_level_tests(df, group_name, thresholds=(0.0, 0.02, 0.03, 0.05)):
    recs = []
    for thr in thresholds:
        masks = gate_masks(df, thr)
        for gate in ["G0_ungated", "G2_stale", "G3_haircut", "G4_haircut_out8", "Gout8"]:
            z = df[masks[gate]]
            if len(z) == 0:
                continue
            for metric in ["cand_roi_fee", "cand_roi_raw", "cand_clv"]:
                ev = boot_mean(z[metric].to_numpy(float),
                               (z["event_id"].astype(str) + "|" + z["sport"].astype(str)).values)
                dt = boot_mean(z[metric].to_numpy(float),
                               (z["date_et"].astype(str) + "|" + z["sport"].astype(str)).values)
                if ev is None:
                    continue
                recs.append({
                    "family": f"hist_gate_level_thr{thr}",
                    "test": f"{group_name}|{metric}|{gate}_vs_0",
                    "group": group_name, "threshold": float(thr), "metric": metric, "gate": gate,
                    "estimate": ev["mean"], "ci_lo": ev["ci_lo"], "ci_hi": ev["ci_hi"],
                    "p_event": ev["p"],
                    "ci_lo_date": dt["ci_lo"] if dt else None,
                    "ci_hi_date": dt["ci_hi"] if dt else None,
                    "p_date": dt["p"] if dt else None, "n": ev["n"],
                })
    return recs
