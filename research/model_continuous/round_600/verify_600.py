#!/usr/bin/env python3
"""Independent verification for round 600 (fresh NCAAB `game_snapshots`
closing-moneyline walk-forward).

Re-derives panel counts, factor rules, seasons/folds, baseline/challenger fits
and predictions, Brier/log-loss arithmetic, game-cluster bootstrap CI/raw-p,
Holm adjustment, shape flags, ledger rows and leakage guards from the saved
panel + result + predictions. Expects result.json, meta_600.json,
panel_600.csv.gz, test_preds_600.csv and ledger_rows_600.json in
AGENT37_INPUT_DIR.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else Path(".")
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else Path(".")
SAMPLE_ID = "oa_hist_ncaab_gamesnap_moneyline_wf_2025_2027"
SEED = 20261311
B_BOOT = 2000
LOOKS = [
    ("look1_close_overround", "overround_close"),
    ("look2_market_move_abs", "move_abs"),
    ("look3_cross_book_dispersion", "disp_close"),
]
EXPECT_N = {
    "look1_close_overround": 3978,
    "look2_market_move_abs": 3974,
    "look3_cross_book_dispersion": 3978,
}
EXPECT_PANEL = 6045
EXPECT_PANEL_FACTOR = {
    "overround_close": 6045,
    "move_abs": 6022,
    "disp_close": 6045,
}
EXPECT_SEASONS = {"2024": 5663, "2026": 382}
checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})


def _find(name):
    for base in (IN, Path("."), Path("/home/node/agent37-job")):
        if (base / name).exists():
            return base / name
        hits = list(base.rglob(name))
        if hits:
            return hits[0]
    raise FileNotFoundError(name)


def sigmoid(z):
    out = np.empty_like(z, dtype=float)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def logit(p):
    p = np.asarray(p, dtype=float)
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(pc / (1.0 - pc))


def fit_logistic(X, y, maxiter=100, tol=1e-9):
    X = X.astype(float)
    y = y.astype(float)
    n, k = X.shape
    beta = np.zeros(k)
    ridge = np.full(k, 1e-6)
    ridge[0] = 0.0
    for it in range(1, maxiter + 1):
        eta = X @ beta
        p = sigmoid(eta)
        w = p * (1.0 - p)
        g = X.T @ (y - p) - ridge * beta
        H = (X * w[:, None]).T @ X + np.diag(ridge)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        scale = 1.0
        nll0 = float(np.sum(np.logaddexp(0.0, eta) - y * eta))
        while scale > 1e-4:
            bn = beta + scale * step
            en = X @ bn
            nlln = float(np.sum(np.logaddexp(0.0, en) - y * en))
            if nlln <= nll0 + 1e-12:
                break
            scale *= 0.5
        beta = beta + scale * step
        if np.max(np.abs(scale * step)) < 1e-12 and np.max(np.abs(g)) < tol:
            break
    eta = X @ beta
    p = sigmoid(eta)
    g = X.T @ (y - p) - ridge * beta
    return beta, float(np.max(np.abs(g)))


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def cluster_boot(d, gids, rng):
    df = pd.DataFrame({"g": gids, "d": d})
    agg = df.groupby("g", sort=True)["d"].agg(["sum", "count"])
    sums = agg["sum"].to_numpy()
    cnts = agg["count"].to_numpy()
    m = len(sums)
    idx = rng.integers(0, m, size=(B_BOOT, m))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge = (1 + np.sum(bs >= 0.0)) / (B_BOOT + 1)
    p_le = (1 + np.sum(bs <= 0.0)) / (B_BOOT + 1)
    return float(lo), float(hi), float(min(1.0, 2.0 * min(p_ge, p_le)))


def main():
    r = json.loads(_find("result.json").read_text())
    meta = json.loads(_find("meta_600.json").read_text())
    panel = pd.read_csv(_find("panel_600.csv.gz"),
                        dtype={"event_id": str, "gid": str, "match_gid": str, "pt_date": str,
                               "utc_date": str, "match_date": str, "open_snapshot_ts": str,
                               "close_snapshot_ts": str, "commence_time": str})
    preds = pd.read_csv(_find("test_preds_600.csv"), dtype={"gid": str, "look": str})
    panel["season"] = panel["season"].astype(int)

    chk("sample_id", r["sample_id"] == SAMPLE_ID, r.get("sample_id"))
    chk("looks_registered_3", r["looks_registered"] == 3)
    chk("promotion_false", r["promotion"] is False)
    chk("counts_zero_real_kalshi", r["counts"]["exposed_real_kalshi_comparisons"] == 0)
    chk("counts_zero_prospective", r["counts"]["prospective_legs"] == 0)
    chk("counts_zero_heldout", r["counts"]["held_out_oos"] == 0)
    chk("counts_zero_clock", r["counts"]["clock_snapshots"] == 0)
    chk("counts_zero_promotions", r["counts"]["promotions"] == 0)
    chk("fits_ok", r["fits_ok"] is True)
    chk("max_abs_grad", r["max_abs_grad"] <= 1e-4, r["max_abs_grad"])
    TOTAL = int(sum(EXPECT_N.values()))
    chk("test_rows_total", r["test_rows_total_across_looks"] == TOTAL,
        (r["test_rows_total_across_looks"], TOTAL))
    chk("counts_rows_match", r["counts"]["exposed_bookmaker_close_proxy_rows"] == TOTAL)

    # panel integrity
    chk("panel_rows", len(panel) == EXPECT_PANEL, len(panel))
    chk("panel_events_unique", panel["event_id"].is_unique)
    chk("panel_games_unique", panel["gid"].is_unique)
    chk("panel_y_binary", set(np.unique(panel["y"].astype(int))) == {0, 1})
    chk("panel_p_range", bool(((panel["p_close"] > 0) & (panel["p_close"] < 1)).all()))
    mg = panel["hs"].to_numpy(float) - panel["as_"].to_numpy(float)
    chk("panel_margin_rule", np.max(np.abs(mg - panel["margin_home"].to_numpy(float))) < 1e-9)
    chk("panel_no_ties", bool((np.abs(mg) > 1e-9).all()))
    chk("panel_y_rule", np.array_equal((mg > 1e-9).astype(int), panel["y"].to_numpy(int)))
    chk("panel_y_ones", int(panel["y"].sum()) == 3876, int(panel["y"].sum()))
    chk("panel_seasons", {str(k): int(v) for k, v in panel["season"].value_counts().sort_index().items()}
        == EXPECT_SEASONS, panel["season"].value_counts().to_dict())
    chk("panel_date_range", str(panel["pt_date"].min()) == "2024-11-04" and
        str(panel["pt_date"].max()) == "2026-12-23",
        (panel["pt_date"].min(), panel["pt_date"].max()))
    pt = pd.to_datetime(panel["pt_date"])
    seas_calc = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    chk("panel_season_rule", np.array_equal(seas_calc, panel["season"].to_numpy(int)))
    chk("panel_nbooks_close_ge3", bool((panel["nbooks_close"] >= 3).all()))
    two = panel["has_two_snapshots"].astype(bool).to_numpy()
    chk("panel_has_two_rule", np.array_equal(
        two, (panel["open_snapshot_ts"].astype(str) < panel["close_snapshot_ts"].astype(str)).to_numpy()))
    mv = panel["move"].to_numpy(float)
    mv_exp = logit(panel["p_close"].to_numpy(float)) - logit(panel["p_open"].to_numpy(float))
    chk("panel_move_rule", np.max(np.abs(mv[two] - mv_exp[two])) < 1e-12)
    chk("panel_move_missing_rule", bool(np.isnan(mv[~two]).all()), int((~two).sum()))
    ma = panel["move_abs"].to_numpy(float)
    chk("panel_move_abs_rule", np.max(np.abs(ma[two] - np.abs(mv[two]))) < 1e-12)
    chk("panel_move_abs_missing_rule", bool((panel["move_abs"].notna() == panel["move"].notna()).all()),
        int(panel["move_abs"].notna().sum()))
    chk("panel_overround_all_nonmissing", bool(panel["overround_close"].notna().all()))
    chk("panel_disp_all_nonmissing", bool(panel["disp_close"].notna().all()))
    sg = panel["sharp_gap"].to_numpy(float)
    sgm = panel["sharp_gap"].notna().to_numpy()
    sg_exp = logit(panel["p_close"].to_numpy(float)[sgm]) - logit(panel["p_pin_close"].to_numpy(float)[sgm])
    chk("panel_sharp_gap_rule", np.max(np.abs(sg[sgm] - sg_exp)) < 1e-12)
    chk("panel_sharp_missing_rule", bool((panel["p_pin_close"].notna() == panel["sharp_gap"].notna()).all()))
    chk("panel_quote_age_nonneg", bool((panel["quote_age_h"] >= 0).all()))
    chk("panel_preds_total_rows", len(preds) == TOTAL, len(preds))
    chk("preds_look_rows", preds["look"].value_counts().to_dict() == EXPECT_N,
        preds["look"].value_counts().to_dict())

    # meta agreement
    bm = meta["build_meta"]
    jr = meta["join_report"]
    chk("meta_files", bm["files"] == 1, bm["files"])
    chk("meta_rows_total", bm["rows_total"] == 2232730, bm["rows_total"])
    chk("meta_rows_h2h_pregame", bm["rows_h2h_pregame"] == 2232730, bm["rows_h2h_pregame"])
    chk("meta_book_snapshot_rows", bm["book_snapshot_rows"] == 1116313, bm["book_snapshot_rows"])
    chk("meta_events_close_ge3_books", bm["events_close_ge3_books"] == 6063,
        bm["events_close_ge3_books"])
    chk("meta_events_two_qual_snapshots", bm["events_two_qual_snapshots"] == 6040,
        bm["events_two_qual_snapshots"])
    chk("meta_events_pin_present_close", bm["events_pin_present_close"] == 5090,
        bm["events_pin_present_close"])
    chk("meta_events_pre_join", jr["events_in_panel_pre_join"] == 6063)
    chk("meta_matched_events", jr["matched_events"] == 6051, jr["matched_events"])
    chk("meta_reversed_orientation", jr["reversed_orientation_events"] == 162,
        jr["reversed_orientation_events"])
    chk("meta_dup_dropped", jr["duplicate_match_gid_events_dropped"] == 6,
        jr["duplicate_match_gid_events_dropped"])
    chk("meta_dup_list_len", len(jr["duplicate_match_gid_removed"]) == 6)
    chk("meta_tie_dropped", jr["tie_events_dropped"] == 0, jr["tie_events_dropped"])
    chk("meta_panel_events", jr["panel_events"] == EXPECT_PANEL, jr["panel_events"])
    chk("meta_unmatched", jr["unmatched_events"] == 7, jr["unmatched_events"])
    chk("meta_ambiguous", jr["ambiguous_events"] == 5, jr["ambiguous_events"])
    chk("meta_conflicts", jr["score_conflict_gids"] == [])
    chk("meta_matched_by_season_panel",
        {str(k): int(v) for k, v in jr["matched_by_season_panel"].items()} == EXPECT_SEASONS,
        jr["matched_by_season_panel"])
    chk("meta_conservation_pre",
        jr["matched_events"] + jr["unmatched_events"] + jr["ambiguous_events"] == 6063)
    chk("meta_conservation_panel",
        jr["matched_events"] - jr["duplicate_match_gid_events_dropped"] - jr["tie_events_dropped"]
        == jr["panel_events"])
    chk("meta_y_ones", jr["y_ones"] == 3876, jr["y_ones"])
    chk("meta_seasons_match",
        {str(k): int(v) for k, v in meta["seasons"].items()} == EXPECT_SEASONS)
    chk("meta_date_range", list(meta["date_range_pt"]) == ["2024-11-04", "2026-12-23"],
        meta["date_range_pt"])

    # settlement-mapper validation (updated for the round-600 run)
    sv = meta["settlement_validation"]
    exp_sv = {
        "r589_dec28_residual": (182, 165, 165, 0),
        "r591_dec28_tracker": (309, 293, 293, 0),
        "r596_dec28_residual_nonchalk": (27, 22, 9, 13),
        "r555_dec18_23": (1131, 1024, 1024, 0),
    }
    for k, (rows_set, cov, ag_sv, miss) in exp_sv.items():
        e = sv[k]
        chk(f"sv_{k}_rows", e["rows_settled"] == rows_set, e["rows_settled"])
        chk(f"sv_{k}_covered", e["covered"] == cov, e["covered"])
        chk(f"sv_{k}_agree_stat_value", e["agree_stat_value"] == ag_sv, e["agree_stat_value"])
        chk(f"sv_{k}_agree_y", e["agree_y"] == cov, e["agree_y"])
        chk(f"sv_{k}_missing_stored", e["stat_value_missing_stored"] == miss,
            e["stat_value_missing_stored"])
        chk(f"sv_{k}_zero_mismatch", e["mismatches"] == 0, e["mismatches"])

    # folds from panel (pt_date thresholds, as in worker)
    ptv = panel["pt_date"].astype(str).to_numpy()
    tr1 = ptv < "2025-01-01"
    t1 = (ptv >= "2025-01-01") & (ptv < "2025-08-01")
    tr2 = ptv < "2026-08-01"
    t2 = ptv >= "2026-08-01"
    chk("fold_train1_n", int(tr1.sum()) == 2067, int(tr1.sum()))
    chk("fold_test1_n", int(t1.sum()) == 3596, int(t1.sum()))
    chk("fold_train2_n", int(tr2.sum()) == 5663, int(tr2.sum()))
    chk("fold_test2_n", int(t2.sum()) == 382, int(t2.sum()))
    chk("fold_no_overlap", int(t1.sum()) + int(t2.sum()) == 3978, int(t1.sum() + t2.sum()))
    chk("fold_train_no_overlap_1", not bool(np.any(tr1 & t1)))
    chk("fold_train_no_overlap_2", not bool(np.any(tr2 & t2)))

    # leakage guards
    for look_name, factor in LOOKS:
        s = panel[panel[factor].notna()]
        chk(f"panel_factor_rows_{factor}", len(s) == EXPECT_PANEL_FACTOR[factor], len(s))
        cc = float(s[factor].corr(s["y"]))
        chk(f"leakage_{factor}_corr", abs(cc) < 0.25, cc)
        chk(f"result_corr_{factor}", abs(r["factor_corr_with_y"][f"pooled:{factor}"] - cc) < 1e-12)

    looks = r["looks"]
    for i, (look_name, factor) in enumerate(LOOKS):
        x = looks[look_name]
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        chk(f"{look_name}_factor", x["factor"] == factor)
        chk(f"{look_name}_panel_rows", x["panel_rows"] == len(look_panel),
            (x["panel_rows"], len(look_panel)))
        chk(f"{look_name}_panel_games", x["panel_games"] == int(look_panel["gid"].nunique()))
        tp = look_panel[(look_panel["pt_date"] >= "2025-01-01") & (look_panel["pt_date"] < "2025-08-01")]
        tp2s = look_panel[look_panel["pt_date"] >= "2026-08-01"]
        tp = pd.concat([tp, tp2s], ignore_index=True)
        chk(f"{look_name}_n", len(tp) == EXPECT_N[look_name] == x["n"], (len(tp), x["n"]))
        chk(f"{look_name}_games", tp["gid"].nunique() == x["games"], (tp["gid"].nunique(), x["games"]))
        pr = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_preds_rows", len(pr) == EXPECT_N[look_name], len(pr))
        tp2 = tp.sort_values(["gid"]).reset_index(drop=True)
        pr2 = pr.sort_values(["gid"]).reset_index(drop=True)
        keys_ok = bool((tp2["gid"].to_numpy() == pr2["gid"].to_numpy()).all() and
                       np.array_equal(tp2["season"].to_numpy(int), pr2["season"].to_numpy(int)))
        chk(f"{look_name}_preds_aligned", keys_ok)
        if not keys_ok:
            continue
        chk(f"{look_name}_preds_y_align", np.array_equal(tp2["y"].to_numpy(int), pr2["y"].to_numpy(int)))
        chk(f"{look_name}_preds_factor",
            np.max(np.abs(tp2[factor].to_numpy(float) - pr2[f"factor_{factor}"].to_numpy(float))) < 1e-12)
        chk(f"{look_name}_preds_pclose",
            np.max(np.abs(tp2["p_close"].to_numpy(float) - pr2["p_close"].to_numpy(float))) < 1e-12)

        x_all = look_panel[factor].to_numpy(float)
        y_all = look_panel["y"].to_numpy(float)
        pt_all = look_panel["pt_date"].astype(str).to_numpy()
        p_close_all = look_panel["p_close"].to_numpy(float)
        p_base = np.full(len(look_panel), np.nan)
        p_chal = np.full(len(look_panel), np.nan)
        my_fold = np.zeros(len(look_panel), dtype=int)
        folds = [
            (1, pt_all < "2025-01-01", (pt_all >= "2025-01-01") & (pt_all < "2025-08-01")),
            (2, pt_all < "2026-08-01", pt_all >= "2026-08-01"),
        ]
        for fold_id, trm, tem in folds:
            trm = np.asarray(trm, dtype=bool)
            tem = np.asarray(tem, dtype=bool)
            my_fold[tem] = fold_id
            mu = float(np.nanmean(x_all[trm]))
            sd = float(np.nanstd(x_all[trm], ddof=0))
            z = (x_all - mu) / sd
            L = logit(p_close_all)
            Xb_tr = np.column_stack([np.ones(int(trm.sum())), L[trm]])
            Xb_te = np.column_stack([np.ones(int(tem.sum())), L[tem]])
            bb, gb = fit_logistic(Xb_tr, y_all[trm])
            chk(f"{look_name}_f{fold_id}_base_grad", gb <= 1e-4, gb)
            p_base[tem] = sigmoid(Xb_te @ bb)
            Xc_tr = np.column_stack([Xb_tr, z[trm]])
            Xc_te = np.column_stack([Xb_te, z[tem]])
            bc, gc = fit_logistic(Xc_tr, y_all[trm])
            chk(f"{look_name}_f{fold_id}_chal_grad", gc <= 1e-4, gc)
            p_chal[tem] = sigmoid(Xc_te @ bc)
            bc_rep = x["baseline_coefs"][fold_id - 1]
            lc_rep = x["look_coefs"][fold_id - 1]
            chk(f"{look_name}_f{fold_id}_train_n",
                bc_rep["n_train"] == int(trm.sum()) and lc_rep["n_train"] == int(trm.sum()),
                (bc_rep["n_train"], lc_rep["n_train"], int(trm.sum())))
            chk(f"{look_name}_f{fold_id}_test_n",
                bc_rep["n_test"] == int(tem.sum()) and lc_rep["n_test"] == int(tem.sum()))
            chk(f"{look_name}_f{fold_id}_coef_base",
                max(abs(bb[0] - bc_rep["coef"]["const"]),
                    abs(bb[1] - bc_rep["coef"]["logit_p_close"])) < 1e-8)
            chk(f"{look_name}_f{fold_id}_coef_chal",
                max(abs(bc[0] - lc_rep["coef"]["const"]),
                    abs(bc[1] - lc_rep["coef"]["logit_p_close"]),
                    abs(bc[2] - lc_rep["coef"][f"z_{factor}"])) < 1e-8)
            chk(f"{look_name}_f{fold_id}_factor_mu", abs(lc_rep["factor_mu_train"] - mu) < 1e-12)
            chk(f"{look_name}_f{fold_id}_factor_sd", abs(lc_rep["factor_sd_train"] - sd) < 1e-12)

        dfp = look_panel.copy()
        dfp["p_base_ind"] = p_base
        dfp["p_chal_ind"] = p_chal
        dfp["fold_ind"] = my_fold
        dft = dfp[dfp["fold_ind"] > 0].sort_values(["gid"]).reset_index(drop=True)
        pb = dft["p_base_ind"].to_numpy(float)
        pc = dft["p_chal_ind"].to_numpy(float)
        y_te = dft["y"].to_numpy(float)
        g_te = dft["gid"].to_numpy()
        p_cl_te = dft["p_close"].to_numpy(float)
        xt = dft[factor].to_numpy(float)
        chk(f"{look_name}_fold_assign",
            dft["fold_ind"].astype(int).tolist() == pr2["fold"].astype(int).tolist())
        chk(f"{look_name}_pred_base_match",
            np.max(np.abs(pb - pr2["p_base"].to_numpy(float))) < 1e-10,
            float(np.max(np.abs(pb - pr2["p_base"].to_numpy(float)))))
        chk(f"{look_name}_pred_chal_match",
            np.max(np.abs(pc - pr2["p_chal"].to_numpy(float))) < 1e-10,
            float(np.max(np.abs(pc - pr2["p_chal"].to_numpy(float)))))
        db = (pc - y_te) ** 2 - (pb - y_te) ** 2
        dl = (-(y_te * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) +
                (1 - y_te) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
              + (y_te * np.log(np.clip(pb, 1e-12, 1 - 1e-12)) +
                 (1 - y_te) * np.log(np.clip(1 - pb, 1e-12, 1 - 1e-12))))
        chk(f"{look_name}_brier_base", abs(x["brier_base"] - brier(pb, y_te)) < 1e-12)
        chk(f"{look_name}_brier_chal", abs(x["brier_chal"] - brier(pc, y_te)) < 1e-12)
        chk(f"{look_name}_brier_pclose", abs(x["brier_p_close"] - brier(p_cl_te, y_te)) < 1e-12)
        chk(f"{look_name}_dBrier", abs(x["dBrier"] - float(np.mean(db))) < 1e-15)
        chk(f"{look_name}_ll_base", abs(x["ll_base"] - logloss(pb, y_te)) < 1e-12)
        chk(f"{look_name}_ll_chal", abs(x["ll_chal"] - logloss(pc, y_te)) < 1e-12)
        chk(f"{look_name}_dLogLoss", abs(x["dLogLoss"] - float(np.mean(dl))) < 1e-15)
        chk(f"{look_name}_hit", abs(x["hit"] - float(np.mean(y_te))) < 1e-12)
        chk(f"{look_name}_mean_pclose", abs(x["mean_p_close"] - float(np.mean(p_cl_te))) < 1e-12)
        chk(f"{look_name}_mean_pbase", abs(x["mean_p_base"] - float(np.mean(pb))) < 1e-12)
        chk(f"{look_name}_mean_pchal", abs(x["mean_p_chal"] - float(np.mean(pc))) < 1e-12)
        rng = np.random.default_rng(SEED + (i + 1))
        lo, hi, pval = cluster_boot(db, g_te, rng)
        lo_ll, hi_ll, p_ll = cluster_boot(dl, g_te, rng)
        chk(f"{look_name}_dBrier_ci", abs(x["dBrier_ci"][0] - lo) < 1e-12 and
            abs(x["dBrier_ci"][1] - hi) < 1e-12, (x["dBrier_ci"], [lo, hi]))
        chk(f"{look_name}_dBrier_raw_p", abs(x["dBrier_raw_p"] - pval) < 1e-12)
        chk(f"{look_name}_dLogLoss_ci", abs(x["dLogLoss_ci"][0] - lo_ll) < 1e-12 and
            abs(x["dLogLoss_ci"][1] - hi_ll) < 1e-12)
        chk(f"{look_name}_dLogLoss_raw_p", abs(x["dLogLoss_raw_p"] - p_ll) < 1e-12)
        for fid in (1, 2):
            m = dft["fold_ind"].to_numpy() == fid
            chk(f"{look_name}_f{fid}_n", x["by_fold"][str(fid)]["n"] == int(m.sum()))
            chk(f"{look_name}_f{fid}_games",
                x["by_fold"][str(fid)]["n_games"] == int(len(np.unique(g_te[m]))))
            chk(f"{look_name}_f{fid}_dBrier",
                abs(x["by_fold"][str(fid)]["dBrier"] - float(np.mean(db[m]))) < 1e-12)
            chk(f"{look_name}_f{fid}_brier_base",
                abs(x["by_fold"][str(fid)]["brier_base"] - brier(pb[m], y_te[m])) < 1e-12)
            chk(f"{look_name}_f{fid}_brier_chal",
                abs(x["by_fold"][str(fid)]["brier_chal"] - brier(pc[m], y_te[m])) < 1e-12)
        chk(f"{look_name}_same_sign_flag",
            x["both_folds_same_sign"] == bool(
                x["by_fold"]["1"]["dBrier"] * x["by_fold"]["2"]["dBrier"] > 0))
        dt = x["descriptive_terciles"]
        chk(f"{look_name}_terc_n_total",
            sum(v["n"] for v in dt["terciles"].values()) == x["n"])
        chk(f"{look_name}_terc_cuts_finite",
            all(c is not None and np.isfinite(c) for c in dt["cuts"]))
        chk(f"{look_name}_fits_ok", x["fits_ok"] is True)
        chk(f"{look_name}_grad_reported", x["max_abs_grad"] <= 1e-4, x["max_abs_grad"])

    names = sorted(looks, key=lambda n: looks[n]["dBrier_raw_p"])
    m = 3
    running = 0.0
    holm = {}
    for i, n in enumerate(names):
        adj = min(1.0, (m - i) * looks[n]["dBrier_raw_p"])
        running = max(running, adj)
        holm[n] = running
    for n in names:
        x = looks[n]
        chk(f"holm_{n}", abs(holm[n] - x["dBrier_holm_p"]) < 1e-12)
        exp_shape = bool(x["dBrier"] < 0 and x["dBrier_ci"][1] < 0 and
                         holm[n] < 0.05 and x["both_folds_same_sign"])
        chk(f"shape_{n}", exp_shape == x["meets_shape_criterion"], x["meets_shape_criterion"])
        chk(f"ci_guard_{n}", x["ci_guard_adjusted"] is False)
        chk(f"ci_contains_effect_{n}", x["dBrier_ci"][0] < x["dBrier"] < x["dBrier_ci"][1])
    chk("shape_count_consistent",
        r["n_shape_met"] == sum(1 for x in looks.values() if x["meets_shape_criterion"]))
    chk("shape_count_zero", r["n_shape_met"] == 0, r["n_shape_met"])

    rows = [json.loads(L) for L in _find("ledger_rows_600.json").read_text().splitlines() if L.strip()]
    chk("ledger_rows_3", len(rows) == 3, len(rows))
    chk("ledger_all_sample", all(rw["sample_id"] == SAMPLE_ID for rw in rows))
    variants = {rw["variant"]: rw for rw in rows}
    for look_name, _ in LOOKS:
        var = look_name + "_dBrier_vs_baseline"
        chk(f"ledger_row_{look_name}", var in variants)
        if var in variants:
            rw = variants[var]
            x = looks[look_name]
            chk(f"ledger_effect_{look_name}", abs(rw["effect"] - x["dBrier"]) < 1e-15)
            chk(f"ledger_n_{look_name}", rw["n"] == x["n"] == EXPECT_N[look_name])
            chk(f"ledger_round_{look_name}", rw["round"] == "600")
            chk(f"ledger_ci_{look_name}", rw["ci"][0] < rw["effect"] < rw["ci"][1])

    n_pass = sum(c["pass"] for c in checks)
    summary = {"checks_total": len(checks), "checks_pass": int(n_pass),
               "checks_fail": int(len(checks) - n_pass),
               "failed": [c for c in checks if not c["pass"]]}
    (OUT / "verification.json").write_text(json.dumps({"summary": summary, "checks": checks}, indent=2))
    print(json.dumps(summary, indent=2))
    assert n_pass == len(checks), "verification failed"
    print(f"ALL {len(checks)} VERIFICATION CHECKS PASS")


if __name__ == "__main__":
    main()
