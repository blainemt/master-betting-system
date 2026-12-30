#!/usr/bin/env python3
"""Independent verification for round 599 (fresh multi-season NBA
`game_snapshots` closing-moneyline walk-forward, consensus-path factors).

Re-derives panel counts, factor rules, seasons/folds, baseline/challenger fits
and predictions, Brier/log-loss arithmetic, game-cluster bootstrap CI/raw-p,
Holm adjustment, shape flags, ledger rows and leakage guards from the saved
panel + result + predictions. Expects result.json, meta_599.json,
panel_599.csv.gz, test_preds_599.csv and ledger_rows_599.json in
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
SAMPLE_ID = "oa_hist_nba_gamesnap_path_wf_2024_2026"
SEED = 20261307
B_BOOT = 2000
LOOKS = [
    ("look1_move_signed", "move_signed"),
    ("look2_nbooks_delta", "nbooks_delta"),
    ("look3_disp_change", "disp_change"),
]
EXPECT_N = {
    "look1_move_signed": 1673,
    "look2_nbooks_delta": 1673,
    "look3_disp_change": 1673,
}
EXPECT_PANEL = 2908
EXPECT_PANEL_FACTOR = {
    "move_signed": 2885,
    "nbooks_delta": 2885,
    "disp_change": 2885,
}
EXPECT_SEASONS = {"2024": 1220, "2025": 1212, "2026": 476}
EXPECT_Y_ONES = 1574
EXPECT_NAN_FACTOR = 23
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
    meta = json.loads(_find("meta_599.json").read_text())
    panel = pd.read_csv(_find("panel_599.csv.gz"),
                        dtype={"event_id": str, "gid": str, "match_gid": str, "pt_date": str,
                               "utc_date": str, "match_date": str, "open_snapshot_ts": str,
                               "close_snapshot_ts": str, "commence_time": str})
    preds = pd.read_csv(_find("test_preds_599.csv"), dtype={"gid": str, "look": str})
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
    chk("seed_base", r["seed_base"] == SEED)
    chk("boot_draws", r["boot_draws"] == B_BOOT)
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
    chk("panel_popen_range", bool(((panel["p_open"] > 0) & (panel["p_open"] < 1)).all()))
    chk("panel_no_ties", bool((panel["hs"].to_numpy(float) != panel["as_"].to_numpy(float)).all()))
    chk("panel_y_rule", np.array_equal(
        (panel["hs"].to_numpy(float) > panel["as_"].to_numpy(float)).astype(int),
        panel["y"].to_numpy(int)))
    chk("panel_y_ones", int(panel["y"].sum()) == EXPECT_Y_ONES, int(panel["y"].sum()))
    chk("panel_seasons", {str(k): int(v) for k, v in panel["season"].value_counts().sort_index().items()}
        == EXPECT_SEASONS, panel["season"].value_counts().to_dict())
    chk("panel_date_range", str(panel["pt_date"].min()) == "2024-10-22" and
        str(panel["pt_date"].max()) == "2026-12-27",
        (panel["pt_date"].min(), panel["pt_date"].max()))
    pt = pd.to_datetime(panel["pt_date"])
    seas_calc = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    chk("panel_season_rule", np.array_equal(seas_calc, panel["season"].to_numpy(int)))
    chk("panel_nbooks_close_ge3", bool((panel["nbooks_close"] >= 3).all()),
        int(panel["nbooks_close"].min()))
    chk("panel_n_snapshots_qual_ge1", bool((panel["n_snapshots_qual"] >= 1).all()))
    nan_fac = panel["move_signed"].isna().to_numpy()
    chk("panel_factor_nan_count", int(nan_fac.sum()) == EXPECT_NAN_FACTOR, int(nan_fac.sum()))
    chk("panel_factor_nan_aligned",
        bool((panel["move_signed"].isna() == panel["nbooks_delta"].isna()).all() and
             (panel["move_signed"].isna() == panel["disp_change"].isna()).all()))
    chk("panel_factor_nan_rule",
        bool((nan_fac == (panel["n_snapshots_qual"].to_numpy(int) < 2)).all()))
    okf = ~nan_fac
    two = (panel["open_snapshot_ts"].astype(str) <
           panel["close_snapshot_ts"].astype(str)).to_numpy()
    chk("panel_has_two_on_factor_rows", bool(two[okf].all()), int(two[okf].sum()))
    chk("panel_single_snapshot_same_ts",
        bool((panel["open_snapshot_ts"].astype(str).to_numpy()[nan_fac] ==
              panel["close_snapshot_ts"].astype(str).to_numpy()[nan_fac]).all()))
    L = logit(panel["p_close"].to_numpy(float))
    L0 = logit(panel["p_open"].to_numpy(float))
    ms = panel["move_signed"].to_numpy(float)
    chk("panel_move_signed_rule", np.max(np.abs(ms[okf] - (L - L0)[okf])) < 1e-5)
    mv = panel["move"].to_numpy(float)
    chk("panel_move_rule", np.max(np.abs(mv[okf] - (L - L0)[okf])) < 1e-5)
    ma = panel["move_abs"].to_numpy(float)
    chk("panel_move_abs_rule", np.max(np.abs(ma[okf] - np.abs(L - L0)[okf])) < 1e-6)
    nd = panel["nbooks_delta"].to_numpy(float)
    nd_exp = (panel["nbooks_close"] - panel["nbooks_open"]).to_numpy(float)
    chk("panel_nbooks_delta_rule", np.max(np.abs(nd[okf] - nd_exp[okf])) < 1e-6)
    dc = panel["disp_change"].to_numpy(float)
    dc_exp = (panel["disp_close"] - panel["disp_open"]).to_numpy(float)
    chk("panel_disp_change_rule", np.max(np.abs(dc[okf] - dc_exp[okf])) < 1e-6)
    chk("panel_disp_close_nonneg", bool((panel["disp_close"] >= 0).all()))
    chk("panel_disp_open_nonneg", bool((panel["disp_open"] >= 0).all()))
    chk("panel_preds_total_rows", len(preds) == TOTAL, len(preds))
    chk("preds_look_rows", preds["look"].value_counts().to_dict() == EXPECT_N,
        preds["look"].value_counts().to_dict())

    # meta agreement
    bm = meta["build_meta"]
    jr = meta["join_report"]
    chk("meta_extract_rows", bm["extract_rows"] == 1499694, bm["extract_rows"])
    chk("meta_book_snapshot_rows", bm["book_snapshot_rows"] == 749285, bm["book_snapshot_rows"])
    chk("meta_events_close_ge3books", bm["events_close_ge3books"] == 3135, bm["events_close_ge3books"])
    chk("meta_events_two_snapshots", bm["events_two_snapshots"] == 3105, bm["events_two_snapshots"])
    chk("meta_events_p_range_nonmissing", bm["events_p_range_nonmissing"] == 3105,
        bm["events_p_range_nonmissing"])
    chk("meta_build_seasons", {str(k): int(v) for k, v in bm["seasons"].items()}
        == {"2024": 1328, "2025": 1329, "2026": 478}, bm["seasons"])
    chk("meta_build_date_range", list(bm["date_range_pt"]) == ["2024-10-22", "2026-12-27"],
        bm["date_range_pt"])
    chk("meta_n_books", bm["n_books"] == 41, bm["n_books"])
    chk("meta_events_pre_join", jr["events_in_panel_pre_join"] == 3135)
    chk("meta_outcome_rows", jr["outcome_rows"] == 4196, jr["outcome_rows"])
    chk("meta_unmapped", jr["unmapped_team_events"] == 0, jr["unmapped_team_events"])
    chk("meta_unmatched", jr["unmatched_events"] == 222, jr["unmatched_events"])
    chk("meta_ambiguous", jr["ambiguous_events"] == 0, jr["ambiguous_events"])
    chk("meta_matched_pre_dedupe", jr["matched_events_pre_dedupe"] == 2913,
        jr["matched_events_pre_dedupe"])
    chk("meta_matched_events", jr["matched_events"] == 2913, jr["matched_events"])
    chk("meta_dup_dropped", jr["duplicate_match_gid_events_dropped"] == 5,
        jr["duplicate_match_gid_events_dropped"])
    chk("meta_dup_list_len", len(jr["duplicate_match_gid_removed"]) == 5)
    chk("meta_ties_dropped", jr["ties_dropped"] == 0, jr["ties_dropped"])
    chk("meta_tie_games_empty", len(jr["tie_games"]) == 0)
    chk("meta_panel_events", jr["panel_events"] == EXPECT_PANEL, jr["panel_events"])
    chk("meta_y_ones", jr["y_ones"] == EXPECT_Y_ONES, jr["y_ones"])
    chk("meta_multi_game_windows", jr["n_multi_game_windows"] == 78, jr["n_multi_game_windows"])
    chk("meta_conflicts", jr["score_conflict_gids"] == [])
    chk("meta_by_season", {str(k): int(v) for k, v in jr["matched_by_season"].items()}
        == EXPECT_SEASONS, jr["matched_by_season"])
    chk("meta_conservation_pre",
        jr["matched_events"] + jr["unmatched_events"] + jr["ambiguous_events"]
        + jr["unmapped_team_events"] == 3135)
    chk("meta_conservation_panel",
        jr["matched_events"] - jr["duplicate_match_gid_events_dropped"] - jr["ties_dropped"]
        == jr["panel_events"])
    chk("meta_seasons_match",
        {str(k): int(v) for k, v in meta["seasons"].items()} == EXPECT_SEASONS)
    chk("meta_date_range", list(meta["date_range_pt"]) == ["2024-10-22", "2026-12-27"],
        meta["date_range_pt"])
    chk("result_seasons_match",
        {str(k): int(v) for k, v in r["seasons"].items()} == EXPECT_SEASONS)
    chk("result_date_range", list(r["date_range_pt"]) == ["2024-10-22", "2026-12-27"],
        r["date_range_pt"])
    chk("result_panel_rows", r["panel_rows"] == EXPECT_PANEL, r["panel_rows"])
    chk("result_panel_events", r["panel_events"] == EXPECT_PANEL, r["panel_events"])
    chk("result_panel_games", r["panel_games"] == EXPECT_PANEL, r["panel_games"])
    chk("result_season_y_ones",
        sum(int(v["ones"]) for v in r["season_y"].values()) == EXPECT_Y_ONES)
    chk("result_outcome_srcs",
        r["outcome_srcs_composition"] == {str(k): int(v) for k, v in
                                          panel["outcome_srcs"].value_counts().items()})

    # folds from panel (season-based, as in worker)
    seas = panel["season"].to_numpy(int)
    tr1 = seas == 2024
    t1 = seas == 2025
    tr2 = np.isin(seas, [2024, 2025])
    t2 = seas == 2026
    chk("fold_train1_n", int(tr1.sum()) == 1220, int(tr1.sum()))
    chk("fold_test1_n", int(t1.sum()) == 1212, int(t1.sum()))
    chk("fold_train2_n", int(tr2.sum()) == 2432, int(tr2.sum()))
    chk("fold_test2_n", int(t2.sum()) == 476, int(t2.sum()))
    chk("fold_train_no_overlap_1", not bool(np.any(tr1 & t1)))
    chk("fold_train_no_overlap_2", not bool(np.any(tr2 & t2)))

    # leakage guards
    for look_name, factor in LOOKS:
        s = panel[panel[factor].notna()]
        chk(f"panel_factor_rows_{factor}", len(s) == EXPECT_PANEL_FACTOR[factor], len(s))
        cc = float(s[factor].corr(s["y"]))
        chk(f"leakage_{factor}_corr", abs(cc) < 0.25, cc)
        chk(f"result_corr_{factor}", abs(r["factor_corr_with_y"][f"pooled:{factor}"] - cc) < 1e-8)

    looks = r["looks"]
    for i, (look_name, factor) in enumerate(LOOKS):
        x = looks[look_name]
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        chk(f"{look_name}_factor", x["factor"] == factor)
        chk(f"{look_name}_panel_rows", x["panel_rows"] == len(look_panel),
            (x["panel_rows"], len(look_panel)))
        chk(f"{look_name}_panel_games", x["panel_games"] == int(look_panel["gid"].nunique()))
        lseas = look_panel["season"].to_numpy(int)
        chk(f"{look_name}_look_fold_counts",
            (int((lseas == 2024).sum()), int((lseas == 2025).sum()),
             int(np.isin(lseas, [2024, 2025]).sum()), int((lseas == 2026).sum()))
            == (1212, 1206, 2418, 467),
            (int((lseas == 2024).sum()), int((lseas == 2025).sum())))
        tp = look_panel[look_panel["season"].isin([2025, 2026])].reset_index(drop=True)
        chk(f"{look_name}_n", len(tp) == EXPECT_N[look_name] == x["n"], (len(tp), x["n"]))
        chk(f"{look_name}_games", tp["gid"].nunique() == x["games"], (tp["gid"].nunique(), x["games"]))
        pr = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_preds_rows", len(pr) == EXPECT_N[look_name], len(pr))
        tp2 = tp.sort_values(["gid"]).reset_index(drop=True)
        pr2 = pr.sort_values(["gid"]).reset_index(drop=True)
        chk(f"{look_name}_preds_keys", np.array_equal(tp2["gid"].to_numpy(), pr2["gid"].to_numpy()))
        chk(f"{look_name}_preds_y_align", np.array_equal(tp2["y"].to_numpy(int), pr2["y"].to_numpy(int)))
        chk(f"{look_name}_preds_factor",
            np.max(np.abs(tp2[factor].to_numpy(float) - pr2[f"factor_{factor}"].to_numpy(float))) < 1e-6)
        chk(f"{look_name}_preds_pclose",
            np.max(np.abs(tp2["p_close"].to_numpy(float) - pr2["p_close"].to_numpy(float))) < 1e-6)

        x_all = look_panel[factor].to_numpy(float)
        y_all = look_panel["y"].to_numpy(float)
        season_all = look_panel["season"].to_numpy(int)
        p_close_all = look_panel["p_close"].to_numpy(float)
        p_base = np.full(len(look_panel), np.nan)
        p_chal = np.full(len(look_panel), np.nan)
        my_fold = np.zeros(len(look_panel), dtype=int)
        folds = [
            (1, season_all == 2024, season_all == 2025),
            (2, np.isin(season_all, [2024, 2025]), season_all == 2026),
        ]
        for fold_id, trm, tem in folds:
            trm = np.asarray(trm, dtype=bool)
            tem = np.asarray(tem, dtype=bool)
            my_fold[tem] = fold_id
            mu = float(np.nanmean(x_all[trm]))
            sd = float(np.nanstd(x_all[trm], ddof=0))
            z = (x_all - mu) / sd
            Lv = logit(p_close_all)
            Xb_tr = np.column_stack([np.ones(int(trm.sum())), Lv[trm]])
            Xb_te = np.column_stack([np.ones(int(tem.sum())), Lv[tem]])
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
                    abs(bb[1] - bc_rep["coef"]["logit_p_close"])) < 1e-5)
            chk(f"{look_name}_f{fold_id}_coef_chal",
                max(abs(bc[0] - lc_rep["coef"]["const"]),
                    abs(bc[1] - lc_rep["coef"]["logit_p_close"]),
                    abs(bc[2] - lc_rep["coef"][f"z_{factor}"])) < 1e-5)
            chk(f"{look_name}_f{fold_id}_factor_mu", abs(lc_rep["factor_mu_train"] - mu) < 1e-5)
            chk(f"{look_name}_f{fold_id}_factor_sd", abs(lc_rep["factor_sd_train"] - sd) < 1e-5)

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
            np.max(np.abs(pb - pr2["p_base"].to_numpy(float))) < 1e-6,
            float(np.max(np.abs(pb - pr2["p_base"].to_numpy(float)))))
        chk(f"{look_name}_pred_chal_match",
            np.max(np.abs(pc - pr2["p_chal"].to_numpy(float))) < 1e-6,
            float(np.max(np.abs(pc - pr2["p_chal"].to_numpy(float)))))
        db = (pc - y_te) ** 2 - (pb - y_te) ** 2
        dl = (-(y_te * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) +
                (1 - y_te) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
              + (y_te * np.log(np.clip(pb, 1e-12, 1 - 1e-12)) +
                 (1 - y_te) * np.log(np.clip(1 - pb, 1e-12, 1 - 1e-12))))
        chk(f"{look_name}_brier_base", abs(x["brier_base"] - brier(pb, y_te)) < 1e-6)
        chk(f"{look_name}_brier_chal", abs(x["brier_chal"] - brier(pc, y_te)) < 1e-6)
        chk(f"{look_name}_brier_pclose", abs(x["brier_p_close"] - brier(p_cl_te, y_te)) < 1e-6)
        chk(f"{look_name}_dBrier", abs(x["dBrier"] - float(np.mean(db))) < 1e-6)
        chk(f"{look_name}_ll_base", abs(x["ll_base"] - logloss(pb, y_te)) < 1e-6)
        chk(f"{look_name}_ll_chal", abs(x["ll_chal"] - logloss(pc, y_te)) < 1e-6)
        chk(f"{look_name}_dLogLoss", abs(x["dLogLoss"] - float(np.mean(dl))) < 1e-6)
        chk(f"{look_name}_hit", abs(x["hit"] - float(np.mean(y_te))) < 1e-12)
        chk(f"{look_name}_mean_pclose", abs(x["mean_p_close"] - float(np.mean(p_cl_te))) < 1e-6)
        chk(f"{look_name}_mean_pbase", abs(x["mean_p_base"] - float(np.mean(pb))) < 1e-6)
        chk(f"{look_name}_mean_pchal", abs(x["mean_p_chal"] - float(np.mean(pc))) < 1e-6)
        rng = np.random.default_rng(SEED + (i + 1))
        lo, hi, pval = cluster_boot(db, g_te, rng)
        lo_ll, hi_ll, p_ll = cluster_boot(dl, g_te, rng)
        chk(f"{look_name}_dBrier_ci", abs(x["dBrier_ci"][0] - lo) < 1e-6 and
            abs(x["dBrier_ci"][1] - hi) < 1e-6, (x["dBrier_ci"], [lo, hi]))
        chk(f"{look_name}_dBrier_raw_p", abs(x["dBrier_raw_p"] - pval) < 1e-12)
        chk(f"{look_name}_dLogLoss_ci", abs(x["dLogLoss_ci"][0] - lo_ll) < 1e-6 and
            abs(x["dLogLoss_ci"][1] - hi_ll) < 1e-6)
        chk(f"{look_name}_dLogLoss_raw_p", abs(x["dLogLoss_raw_p"] - p_ll) < 1e-12)
        for fid in (1, 2):
            m = dft["fold_ind"].to_numpy() == fid
            chk(f"{look_name}_f{fid}_n", x["by_fold"][str(fid)]["n"] == int(m.sum()))
            chk(f"{look_name}_f{fid}_games",
                x["by_fold"][str(fid)]["n_games"] == int(len(np.unique(g_te[m]))))
            chk(f"{look_name}_f{fid}_dBrier",
                abs(x["by_fold"][str(fid)]["dBrier"] - float(np.mean(db[m]))) < 1e-6)
            chk(f"{look_name}_f{fid}_brier_base",
                abs(x["by_fold"][str(fid)]["brier_base"] - brier(pb[m], y_te[m])) < 1e-6)
            chk(f"{look_name}_f{fid}_brier_chal",
                abs(x["by_fold"][str(fid)]["brier_chal"] - brier(pc[m], y_te[m])) < 1e-6)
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
        chk(f"{look_name}_look_grad_reported", x["max_abs_grad"] <= 1e-4, x["max_abs_grad"])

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

    rows = [json.loads(Ln) for Ln in _find("ledger_rows_599.json").read_text().splitlines() if Ln.strip()]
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
            chk(f"ledger_round_{look_name}", rw["round"] == "599")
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
