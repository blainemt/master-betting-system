#!/usr/bin/env python3
"""Round 609 independent off-box verifier.

Re-derives the join counts, y/total rules, the three strictly-prior rest/
schedule factors, folds, all fits/predictions, every Brier/log-loss value,
bootstrap CIs/p-values, Holm p, shape flags, leakage guards and ledger rows.
Reads panel_609_scored.csv.gz, test_preds_609.csv, result.json, meta_609.json,
ledger_rows_609.json, nhl_games.parquet and nhl_prior_panel_598.csv from
AGENT37_INPUT_DIR.
"""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else Path(".")
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR")) if os.environ.get("AGENT37_OUTPUT_DIR") else Path(".")
SAMPLE_ID = "oa_hist_nhl_gamesnap_totals_rest_wf_2025_2027"
SEED = 20261329
B_BOOT = 2000
LOOKS = [
    ("look1_min_rest", "min_rest"),
    ("look2_rest_diff", "rest_diff"),
    ("look3_density_4d", "density_4d"),
]
EXPECT_N = {
    "look1_min_rest": 1829,
    "look2_rest_diff": 1829,
    "look3_density_4d": 1829,
}
EXPECT_PANEL = 3057
EXPECT_SEASONS = {"2024": 1228, "2025": 1236, "2026": 593}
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


def season_from_dates(dates):
    dt = pd.to_datetime(pd.Series(dates))
    return np.where(dt.dt.month >= 8, dt.dt.year, dt.dt.year - 1).astype(int)


def load_dedup_games():
    g = pd.read_parquet(_find("nhl_games.parquet"))
    g["hs"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["as_"] = pd.to_numeric(g["away_score"], errors="coerce")
    g["gd"] = g["date"].astype(str).str[:10]
    g = g[g["gd"].notna() & (g["gd"] != "None") & g["hs"].notna() & g["as_"].notna()].copy()
    g["gid_s"] = g["gid"].astype(str)
    g["home_s"] = g["home"].astype(str)
    g["away_s"] = g["away"].astype(str)
    agg = g.groupby("gid_s").agg(hs_n=("hs", "nunique"), as_n=("as_", "nunique"))
    conflict = sorted(agg[(agg.hs_n > 1) | (agg.as_n > 1)].index.astype(str).tolist())
    g = g[~g["gid_s"].isin(set(conflict))].copy()
    g = g.sort_values(["gid_s", "gd", "home_s", "away_s"]).drop_duplicates("gid_s", keep="first")
    return g, conflict


def recompute_rest(panel, all_g):
    team_dates = {}
    for r in all_g.itertuples(index=False):
        for tm in (str(r.home_s), str(r.away_s)):
            team_dates.setdefault(tm, []).append((r.gd, str(r.gid_s)))
    for k in team_dates:
        team_dates[k] = sorted(set(team_dates[k]))
    min_rest, rest_diff, density = [], [], []
    for r in panel.itertuples(index=False):
        D_str = str(r.match_date)
        D = date.fromisoformat(D_str)
        cur = str(r.gid)

        def rest(tm):
            prior = [gd for gd, gid in team_dates.get(str(tm), [])
                     if gid != cur and gd < D_str]
            if not prior:
                return None
            return min((D - date.fromisoformat(max(prior))).days, 7)

        rh = rest(r.hk)
        ra = rest(r.ak)
        if rh is None or ra is None:
            min_rest.append(np.nan)
            rest_diff.append(np.nan)
        else:
            min_rest.append(float(min(rh, ra)))
            rest_diff.append(float(rh - ra))

        def cnt4(tm):
            n = 0
            for gd, gid in team_dates.get(str(tm), []):
                if gid != cur:
                    dd = (D - date.fromisoformat(gd)).days
                    if 0 < dd <= 4:
                        n += 1
            return n

        density.append(float(cnt4(r.hk) + cnt4(r.ak)))
    return np.array(min_rest), np.array(rest_diff), np.array(density)


def main():
    r = json.loads(_find("result.json").read_text())
    meta = json.loads(_find("meta_609.json").read_text())
    panel = pd.read_csv(_find("panel_609_scored.csv.gz"),
                        dtype={"event_id": str, "gid": str, "pt_date": str,
                               "utc_date": str, "match_date": str, "hk": str, "ak": str})
    preds = pd.read_csv(_find("test_preds_609.csv"), dtype={"gid": str, "look": str})
    panel["season"] = panel["season"].astype(int)
    all_g, conflict = load_dedup_games()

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
    chk("panel_no_pushes", bool((panel["total_margin"].abs() >= 1e-9).all()))
    chk("panel_total_points_rule", float(np.max(np.abs(
        panel["hs"] + panel["as_"] - panel["total_points"]))) < 1e-9)
    chk("panel_total_margin_rule", float(np.max(np.abs(
        panel["total_points"] - panel["line_total_close"] - panel["total_margin"]))) < 1e-9)
    chk("panel_y_rule", np.array_equal(
        (panel["total_margin"] > 0).astype(int), panel["y"].to_numpy(int)))
    chk("panel_y_ones", int(panel["y"].sum()) == 1496, int(panel["y"].sum()))
    chk("panel_seasons", {str(k): int(v) for k, v in panel["season"].value_counts().sort_index().items()}
        == EXPECT_SEASONS, panel["season"].value_counts().to_dict())
    chk("panel_date_range", str(panel["pt_date"].min()) == "2024-10-04" and
        str(panel["pt_date"].max()) == "2026-12-26",
        (panel["pt_date"].min(), panel["pt_date"].max()))
    chk("panel_season_rule", np.array_equal(
        season_from_dates(panel["pt_date"]), panel["season"].to_numpy(int)))
    chk("panel_nbooks_modal_ge3", bool((panel["nbooks_modal_close"] >= 3).all()))
    chk("panel_whole_line_rule", np.array_equal(
        (np.abs(panel["line_total_close"] - np.round(panel["line_total_close"])) < 1e-6).astype(int),
        panel["line_is_whole_close"].to_numpy(int)))
    chk("panel_whole_line_binary", set(np.unique(panel["line_is_whole_close"].astype(int))) <= {0, 1})
    chk("panel_quote_age_nonneg", bool((panel["quote_age_h"] >= 0).all()))
    chk("panel_preds_total_rows", len(preds) == TOTAL, len(preds))
    chk("preds_look_rows", preds["look"].value_counts().to_dict() == EXPECT_N,
        preds["look"].value_counts().to_dict())

    # outcome source agreement and independent factor re-derivation
    gm = all_g[["gid_s", "hs", "as_"]].copy()
    gm["gid"] = gm["gid_s"].astype(str)
    gm = gm.drop_duplicates("gid").set_index("gid")
    joined = panel[["gid", "hs", "as_"]].merge(
        gm[["hs", "as_"]].rename(columns={"hs": "o_hs", "as_": "o_as"}),
        left_on="gid", right_index=True, how="left")
    chk("outcome_scores_covered", bool(joined["o_hs"].notna().all()),
        int(joined["o_hs"].notna().sum()))
    chk("outcome_scores_match",
        bool(np.allclose(joined["hs"].to_numpy(float), joined["o_hs"].to_numpy(float)) and
             np.allclose(joined["as_"].to_numpy(float), joined["o_as"].to_numpy(float))))

    ind_mr, ind_rd, ind_d4 = recompute_rest(panel, all_g)
    for col, ind in (("min_rest", ind_mr), ("rest_diff", ind_rd), ("density_4d", ind_d4)):
        got = panel[col].to_numpy(float)
        chk(f"factor_mask_{col}", np.array_equal(np.isnan(got), np.isnan(ind)),
            (int(np.isnan(got).sum()), int(np.isnan(ind).sum())))
        m = ~np.isnan(ind)
        chk(f"factor_values_{col}", float(np.max(np.abs(got[m] - ind[m]))) < 1e-10,
            float(np.max(np.abs(got[m] - ind[m]))) if m.sum() else None)

    # meta agreement (join report and settlement validation)
    jr = meta["join_report"]
    chk("meta_conflicts", jr["score_conflict_gids"] == [] and conflict == [])
    chk("meta_events_pre_join", jr["events_in_panel_pre_join"] == 3416, jr["events_in_panel_pre_join"])
    chk("meta_matched_pre_dedupe", jr["matched_events_pre_dedupe"] == 3235, jr["matched_events_pre_dedupe"])
    chk("meta_dup_dropped", jr["duplicate_match_gid_events_dropped"] == 0, jr["duplicate_match_gid_events_dropped"])
    chk("meta_dup_removed_n", len(jr["duplicate_match_gid_removed"]) == 0)
    chk("meta_pushes_dropped", jr["push_events_dropped"] == 178, jr["push_events_dropped"])
    chk("meta_panel_events", jr["panel_events"] == EXPECT_PANEL, jr["panel_events"])
    chk("meta_unmatched", jr["unmatched_events"] == 181, jr["unmatched_events"])
    chk("meta_ambiguous", jr["ambiguous_events"] == 0, jr["ambiguous_events"])
    chk("meta_unmapped", jr["unmapped_team_events"] == 0, jr["unmapped_team_events"])
    chk("meta_multi_windows", jr["n_multi_game_windows"] == 12, jr["n_multi_game_windows"])
    chk("meta_matched_events", jr["matched_events"] == 3235, jr["matched_events"])
    chk("meta_conservation", jr["panel_events"] + jr["push_events_dropped"] +
        jr["unmatched_events"] == 3416)
    chk("meta_matched_conservation", jr["panel_events"] + jr["push_events_dropped"] +
        jr["duplicate_match_gid_events_dropped"] == jr["matched_events_pre_dedupe"])
    chk("meta_y_ones", jr["y_ones"] == 1496, jr["y_ones"])
    chk("meta_by_season", {str(int(float(k))): int(v) for k, v in jr["matched_by_season"].items()}
        == EXPECT_SEASONS, jr["matched_by_season"])
    chk("meta_factor_coverage", jr["factor_coverage"] == {
        "min_rest": int((~np.isnan(ind_mr)).sum()),
        "rest_diff": int((~np.isnan(ind_rd)).sum()),
        "density_4d": int((~np.isnan(ind_d4)).sum()),
        "panel_rows": EXPECT_PANEL}, jr["factor_coverage"])
    val = meta["settlement_validation"]
    chk("val_available", val.get("available") is True)
    chk("val_rows", val["rows"] == 3029, val["rows"])
    chk("val_covered", val["covered"] == 3029, val["covered"])
    chk("val_agree", val["agree"] == 3029, val["agree"])
    chk("val_mismatches0", val["mismatches"] == 0, val["mismatches"])
    chk("val_unmatched0", val["unmatched_game"] == 0, val["unmatched_game"])
    chk("meta_panel_rows", meta["panel_rows"] == EXPECT_PANEL, meta["panel_rows"])
    chk("meta_date_range", meta["date_range_pt"] == ["2024-10-04", "2026-12-26"], meta["date_range_pt"])
    chk("meta_seasons", meta["seasons"] == EXPECT_SEASONS, meta["seasons"])

    # folds from panel
    tr1 = panel[panel["season"] == 2024]
    t1 = panel[panel["season"] == 2025]
    tr2 = panel[panel["season"].isin([2024, 2025])]
    t2 = panel[panel["season"] == 2026]
    chk("fold_train1_n", len(tr1) == 1228, len(tr1))
    chk("fold_test1_n", len(t1) == 1236, len(t1))
    chk("fold_train2_n", len(tr2) == 2464, len(tr2))
    chk("fold_test2_n", len(t2) == 593, len(t2))
    chk("fold_no_overlap", len(t1) + len(t2) == 1829, len(t1) + len(t2))

    # leakage guards
    for c in ("min_rest", "rest_diff", "density_4d"):
        s = panel[panel[c].notna()]
        cc = float(s[c].corr(s["y"]))
        chk(f"leakage_{c}_corr", abs(cc) < 0.25, cc)
        chk(f"result_corr_{c}", abs(r["factor_corr_with_y"][f"pooled:{c}"] - cc) < 1e-12)

    looks = r["looks"]
    for i, (look_name, factor) in enumerate(LOOKS):
        x = looks[look_name]
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        chk(f"{look_name}_factor", x["factor"] == factor)
        chk(f"{look_name}_panel_rows", x["panel_rows"] == len(look_panel),
            (x["panel_rows"], len(look_panel)))
        chk(f"{look_name}_panel_games", x["panel_games"] == int(look_panel["gid"].nunique()))
        tp = look_panel[look_panel["season"].isin([2025, 2026])].reset_index(drop=True)
        pr = preds[preds["look"] == look_name].sort_values("gid").reset_index(drop=True)
        tp = tp.sort_values("gid").reset_index(drop=True)
        chk(f"{look_name}_preds_gid_match", tp["gid"].tolist() == pr["gid"].tolist())
        xv = look_panel[factor].to_numpy(float)
        y_all = look_panel["y"].to_numpy(float)
        L = logit(look_panel["p_close"].to_numpy(float))
        season = look_panel["season"].to_numpy(int)
        gid = look_panel["gid"].astype(str).to_numpy()
        p_base = np.full(len(look_panel), np.nan)
        p_chal = np.full(len(look_panel), np.nan)
        my_fold = np.zeros(len(look_panel), dtype=int)
        for fold_id, trm, tem in [
                (1, season == 2024, season == 2025),
                (2, np.isin(season, [2024, 2025]), season == 2026)]:
            trm = np.asarray(trm); tem = np.asarray(tem)
            mu = float(np.mean(xv[trm])); sd = float(np.std(xv[trm], ddof=0))
            z = (xv - mu) / sd
            my_fold[tem] = fold_id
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
                bc_rep["n_train"] == int(trm.sum()) and lc_rep["n_train"] == int(trm.sum()))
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
        dft = dfp[dfp["season"].isin([2025, 2026])].sort_values(["gid", "season"]).reset_index(drop=True)
        pb = dft["p_base_ind"].to_numpy(float)
        pc = dft["p_chal_ind"].to_numpy(float)
        y_te = dft["y"].to_numpy(float)
        g_te = dft["gid"].to_numpy()
        p_cl_te = dft["p_close"].to_numpy(float)
        chk(f"{look_name}_fold_assign",
            dft["fold_ind"].astype(int).tolist() == pr["fold"].astype(int).tolist())
        chk(f"{look_name}_pred_base_match",
            float(np.max(np.abs(pb - pr["p_base"].to_numpy(float)))) < 1e-10)
        chk(f"{look_name}_pred_chal_match",
            float(np.max(np.abs(pc - pr["p_chal"].to_numpy(float)))) < 1e-10)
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
        chk(f"{look_name}_same_sign_flag",
            x["both_folds_same_sign"] == bool(
                x["by_fold"]["1"]["dBrier"] * x["by_fold"]["2"]["dBrier"] > 0))
        dt = x["descriptive_terciles"]
        chk(f"{look_name}_terc_n_total",
            sum(v["n"] for v in dt["terciles"].values()) == x["n"])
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

    rows = [json.loads(L) for L in _find("ledger_rows_609.json").read_text().splitlines() if L.strip()]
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
            chk(f"ledger_round_{look_name}", rw["round"] == "609")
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
