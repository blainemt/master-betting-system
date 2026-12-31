#!/usr/bin/env python3
"""Independent verification for round 608 (fresh multi-season NBA
`game_snapshots` closing-total walk-forward with strictly-prior team
scoring-form context factors).

Re-derives panel counts, y/total rules, strictly-prior form factors from the
outcome table, outcome-source score agreement, seasons/folds,
baseline/challenger fits and predictions, Brier/log-loss arithmetic,
game-cluster bootstrap CI/raw-p, Holm adjustment, shape flags, leakage guards
and ledger rows from the saved panel + result + predictions + outcomes.
Expects result.json, meta_608.json, panel_608_scored.csv.gz,
test_preds_608.csv, ledger_rows_608.json and nba_outcomes_599.parquet in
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
SAMPLE_ID = "oa_hist_nba_gamesnap_totals_form_wf_2024_2026"
SEED = 20261329
B_BOOT = 2000
LOOKS = [
    ("look1_total_vs_form10", "total_vs_form10"),
    ("look2_form_momentum", "form_momentum"),
    ("look3_h2h_total_gap", "h2h_total_gap"),
]
EXPECT_N = {
    "look1_total_vs_form10": 1585,
    "look2_form_momentum": 1434,
    "look3_h2h_total_gap": 1680,
}
EXPECT_PANEL = 2894
EXPECT_SEASONS = {"2024": 1214, "2025": 1205, "2026": 475}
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


def recompute_factors(panel, oc):
    """Independent re-derivation of the three strictly-prior factors from the
    outcome table. Uses only rows with match_date strictly before pt_date."""
    oc = oc.copy()
    oc["gid"] = oc["gid"].astype(str)
    oc["md"] = oc["date"].astype(str).str[:10]
    # same conflict-gid rule
    cc = oc.groupby("gid").agg(nh=("hs", "nunique"), na=("as_", "nunique"), nd=("md", "nunique"))
    bad = set(cc[(cc.nh > 1) | (cc.na > 1) | (cc.nd > 1)].index)
    oc = oc[~oc["gid"].isin(bad)].sort_values(["md", "gid"]).drop_duplicates("gid")
    oc["sn"] = season_from_dates(oc["md"])
    oc["tot"] = (oc["hs"] + oc["as_"]).astype(float)
    # per team-season histories sorted by date
    hist = {}
    for r in oc.itertuples(index=False):
        for tm in (str(r.home), str(r.away)):
            hist.setdefault((tm, int(r.sn)), []).append((r.md, float(r.tot)))
    for k in hist:
        hist[k].sort(key=lambda x: x[0])
    pair_hist = {}
    for r in oc.itertuples(index=False):
        key = "|".join(sorted((str(r.home), str(r.away))))
        pair_hist.setdefault(key, []).append((r.md, float(r.tot)))
    for k in pair_hist:
        pair_hist[k].sort(key=lambda x: x[0])

    f10, mom, h2h = [], [], []
    for r in panel.itertuples(index=False):
        d = str(r.pt_date)
        sn = int(r.season)
        line = float(r.line_total_close)
        h, a = str(r.hk), str(r.ak)

        def prev(team):
            return [v for md, v in hist.get((team, sn), []) if md < d]

        vh, va = prev(h), prev(a)
        if len(vh) >= 5 and len(va) >= 5:
            f10.append(line - 0.5 * (float(np.mean(vh[-10:])) + float(np.mean(va[-10:]))))
        else:
            f10.append(np.nan)
        if len(vh) >= 10 and len(va) >= 10:
            def m(v):
                return float(np.mean(v[-5:])) - float(np.mean(v[-15:-5]))
            mom.append(0.5 * (m(vh) + m(va)))
        else:
            mom.append(np.nan)
        key = "|".join(sorted((h, a)))
        hh = [v for md, v in pair_hist.get(key, []) if md < d]
        if len(hh) >= 2:
            h2h.append(line - float(np.mean(hh)))
        else:
            h2h.append(np.nan)
    return np.array(f10), np.array(mom), np.array(h2h)


def main():
    r = json.loads(_find("result.json").read_text())
    meta = json.loads(_find("meta_608.json").read_text())
    panel = pd.read_csv(_find("panel_608_scored.csv.gz"),
                        dtype={"event_id": str, "gid": str, "pt_date": str,
                               "utc_date": str, "match_date": str, "hk": str, "ak": str})
    preds = pd.read_csv(_find("test_preds_608.csv"),
                        dtype={"gid": str, "look": str})
    oc = pd.read_parquet(_find("nba_outcomes_599.parquet"))
    oc["gid"] = oc["gid"].astype(str)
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
    chk("panel_no_pushes", bool((panel["total_margin"].abs() >= 1e-9).all()))
    chk("panel_total_points_rule", float(np.max(np.abs(
        panel["hs"] + panel["as_"] - panel["total_points"]))) < 1e-9)
    chk("panel_total_margin_rule", float(np.max(np.abs(
        panel["total_points"] - panel["line_total_close"] - panel["total_margin"]))) < 1e-9)
    chk("panel_y_rule", np.array_equal(
        (panel["total_margin"] > 0).astype(int), panel["y"].to_numpy(int)))
    chk("panel_y_ones", int(panel["y"].sum()) == 1466, int(panel["y"].sum()))
    chk("panel_seasons", {str(k): int(v) for k, v in panel["season"].value_counts().sort_index().items()}
        == EXPECT_SEASONS, panel["season"].value_counts().to_dict())
    chk("panel_date_range", str(panel["pt_date"].min()) == "2024-10-22" and
        str(panel["pt_date"].max()) == "2026-12-27",
        (panel["pt_date"].min(), panel["pt_date"].max()))
    chk("panel_season_rule", np.array_equal(
        season_from_dates(panel["pt_date"]), panel["season"].to_numpy(int)))
    chk("panel_nbooks_modal_ge3", bool((panel["nbooks_modal_close"] >= 3).all()))
    chk("panel_whole_line_rule", np.array_equal(
        (np.abs(panel["line_total_close"] - np.round(panel["line_total_close"])) < 1e-6).astype(int),
        panel["line_is_whole_close"].to_numpy(int)))
    chk("panel_whole_line_binary", set(np.unique(panel["line_is_whole_close"].astype(int))) <= {0, 1})
    chk("panel_line_disp_nonneg", bool((panel["line_disp_close"] >= 0).all()))
    chk("panel_line_disp_all_nonmissing", bool(panel["line_disp_close"].notna().all()))
    chk("panel_quote_age_nonneg", bool((panel["quote_age_h"] >= 0).all()))
    chk("panel_preds_total_rows", len(preds) == TOTAL, len(preds))
    chk("preds_look_rows", preds["look"].value_counts().to_dict() == EXPECT_N,
        preds["look"].value_counts().to_dict())

    # outcome source agreement and independent factor re-derivation
    oc2 = oc.drop_duplicates("gid").set_index("gid")
    joined = panel[["gid", "hs", "as_"]].merge(
        oc2[["hs", "as_"]].rename(columns={"hs": "o_hs", "as_": "o_as"}),
        left_on="gid", right_index=True, how="left")
    chk("outcome_scores_covered", bool(joined["o_hs"].notna().all()),
        int(joined["o_hs"].notna().sum()))
    chk("outcome_scores_match",
        bool(np.allclose(joined["hs"].to_numpy(float), joined["o_hs"].to_numpy(float)) and
             np.allclose(joined["as_"].to_numpy(float), joined["o_as"].to_numpy(float))))

    ind_f10, ind_mom, ind_h2h = recompute_factors(panel, oc)
    for col, ind in (("total_vs_form10", ind_f10), ("form_momentum", ind_mom),
                     ("h2h_total_gap", ind_h2h)):
        got = panel[col].to_numpy(float)
        chk(f"factor_mask_{col}", np.array_equal(np.isnan(got), np.isnan(ind)),
            (int(np.isnan(got).sum()), int(np.isnan(ind).sum())))
        m = ~np.isnan(ind)
        chk(f"factor_values_{col}", float(np.max(np.abs(got[m] - ind[m]))) < 1e-10,
            float(np.max(np.abs(got[m] - ind[m]))) if m.sum() else None)

    # meta agreement (join report and settlement validation)
    jr = meta["join_report"]
    chk("meta_events_pre_join", jr["events_in_panel_pre_join"] == 3134, jr["events_in_panel_pre_join"])
    chk("meta_matched_pre_dedupe", jr["matched_events_pre_dedupe"] == 2913, jr["matched_events_pre_dedupe"])
    chk("meta_dup_dropped", jr["duplicate_match_gid_events_dropped"] == 5, jr["duplicate_match_gid_events_dropped"])
    chk("meta_dup_removed_n", len(jr["duplicate_match_gid_removed"]) == 5)
    chk("meta_pushes_dropped", jr["push_events_dropped"] == 14, jr["push_events_dropped"])
    chk("meta_panel_events", jr["panel_events"] == EXPECT_PANEL, jr["panel_events"])
    chk("meta_unmatched", jr["unmatched_events"] == 226, jr["unmatched_events"])
    chk("meta_conflicts", jr["outcome_conflict_gids"] == [])
    chk("meta_multi_windows", jr["n_multi_game_windows"] == 77, jr["n_multi_game_windows"])
    chk("meta_matched_events", jr["matched_events"] == 2908, jr["matched_events"])
    chk("meta_conservation", jr["panel_events"] + jr["push_events_dropped"] +
        jr["unmatched_events"] == 3134)
    chk("meta_matched_conservation", jr["panel_events"] + jr["push_events_dropped"] +
        jr["duplicate_match_gid_events_dropped"] == jr["matched_events_pre_dedupe"])
    chk("meta_y_ones", jr["y_ones"] == 1466, jr["y_ones"])
    chk("meta_by_season", {str(int(float(k))): int(v) for k, v in jr["matched_by_season_panel"].items()}
        == EXPECT_SEASONS, jr["matched_by_season_panel"])
    chk("meta_factor_coverage", jr["factor_coverage"] == {
        "f10": int((~np.isnan(ind_f10)).sum()),
        "mom": int((~np.isnan(ind_mom)).sum()),
        "h2h": int((~np.isnan(ind_h2h)).sum())}, jr["factor_coverage"])
    val = meta["settlement_validation"]
    chk("val_available", val.get("available") is True)
    chk("val_rows", val["rows"] == 2640, val["rows"])
    chk("val_covered", val["covered"] == 2143, val["covered"])
    chk("val_agree", val["agree_y"] == 2143, val["agree_y"])
    chk("val_mismatches0", val["mismatches"] == 0, val["mismatches"])
    chk("val_unparsed", val["unparsed"] == 497, val["unparsed"])
    chk("val_unmatched0", val["unmatched_game"] == 0, val["unmatched_game"])
    chk("val_push0", val["push"] == 0, val["push"])
    chk("meta_panel_rows", meta["panel_rows"] == EXPECT_PANEL, meta["panel_rows"])
    chk("meta_date_range", meta["date_range_pt"] == ["2024-10-22", "2026-12-27"], meta["date_range_pt"])
    chk("meta_seasons", meta["seasons"] == EXPECT_SEASONS, meta["seasons"])

    # folds from panel
    tr1 = panel[panel["season"] == 2024]
    t1 = panel[panel["season"] == 2025]
    tr2 = panel[panel["season"].isin([2024, 2025])]
    t2 = panel[panel["season"] == 2026]
    chk("fold_train1_n", len(tr1) == 1214, len(tr1))
    chk("fold_test1_n", len(t1) == 1205, len(t1))
    chk("fold_train2_n", len(tr2) == 2419, len(tr2))
    chk("fold_test2_n", len(t2) == 475, len(t2))
    chk("fold_no_overlap", len(t1) + len(t2) == 1680, len(t1) + len(t2))

    # leakage guards
    for c in ("total_vs_form10", "form_momentum", "h2h_total_gap"):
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
        chk(f"{look_name}_n", len(tp) == EXPECT_N[look_name] == x["n"], (len(tp), x["n"]))
        chk(f"{look_name}_games", tp["gid"].nunique() == x["games"], (tp["gid"].nunique(), x["games"]))
        pr = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_preds_rows", len(pr) == EXPECT_N[look_name], len(pr))
        tp2 = tp.sort_values(["gid", "season"]).reset_index(drop=True)
        pr2 = pr.sort_values(["gid", "season"]).reset_index(drop=True)
        keys_ok = bool((tp2["gid"].to_numpy() == pr2["gid"].to_numpy()).all() and
                       np.array_equal(tp2["season"].to_numpy(int), pr2["season"].to_numpy(int)))
        chk(f"{look_name}_preds_aligned", keys_ok)
        if not keys_ok:
            continue
        chk(f"{look_name}_preds_y_align", np.array_equal(tp2["y"].to_numpy(int), pr2["y"].to_numpy(int)))
        chk(f"{look_name}_preds_factor",
            float(np.max(np.abs(tp2[factor].to_numpy(float) - pr2["factor"].to_numpy(float)))) < 1e-12)
        chk(f"{look_name}_preds_pclose",
            float(np.max(np.abs(tp2["p_close"].to_numpy(float) - pr2["p_close"].to_numpy(float)))) < 1e-12)

        x_all = look_panel[factor].to_numpy(float)
        y_all = look_panel["y"].to_numpy(float)
        seas_all = look_panel["season"].to_numpy(int)
        p_close_all = look_panel["p_close"].to_numpy(float)
        p_base = np.full(len(look_panel), np.nan)
        p_chal = np.full(len(look_panel), np.nan)
        my_fold = np.zeros(len(look_panel), dtype=int)
        folds = [
            (1, seas_all == 2024, seas_all == 2025),
            (2, np.isin(seas_all, [2024, 2025]), seas_all == 2026),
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
            dft["fold_ind"].astype(int).tolist() == pr2["fold"].astype(int).tolist())
        chk(f"{look_name}_pred_base_match",
            float(np.max(np.abs(pb - pr2["p_base"].to_numpy(float)))) < 1e-10)
        chk(f"{look_name}_pred_chal_match",
            float(np.max(np.abs(pc - pr2["p_chal"].to_numpy(float)))) < 1e-10)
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

    rows = [json.loads(L) for L in _find("ledger_rows_608.json").read_text().splitlines() if L.strip()]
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
            chk(f"ledger_round_{look_name}", rw["round"] == "608")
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
