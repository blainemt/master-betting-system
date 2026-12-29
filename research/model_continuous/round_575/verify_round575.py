#!/usr/bin/env python3
"""Independent local verification for round 575.

Re-derives counts, fold sizes, factor joins, baseline/challenger fits and
predictions, Brier/log-loss arithmetic, game-cluster bootstrap CI/raw-p, Holm
adjustment, shape flags, ledger rows and leakage guards from the saved panel
and test predictions. Light local work (numpy/pandas only; no heavy fit).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else ROOT
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else ROOT
CLOUD = bool(os.environ.get("AGENT37_INPUT_DIR"))
SAMPLE_ID = "nba_player_skill_splits_calib_fs_wf_2023_2026"
SEED = 20261275
B_BOOT = 2000
FOLDS = [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])]
FACTORS = ["p_tpa_share", "p_ft_long", "split_b2b_reb"]
LOOKS = [
    ("look1_p_tpa_share", "player_threes", "p_tpa_share"),
    ("look2_p_ft_long", "player_points", "p_ft_long"),
    ("look3_split_b2b_reb", "player_rebounds", "split_b2b_reb"),
]
EXPECT = {
    "look1_p_tpa_share": dict(market="player_threes", factor="p_tpa_share",
                              panel_rows=17255, panel_games=1296, test_n=11507,
                              test_games=873, fold1_n=5926, fold1_games=438,
                              fold2_n=5581, fold2_games=435, train1=5748, train2=11674),
    "look2_p_ft_long": dict(market="player_points", factor="p_ft_long",
                            panel_rows=19347, panel_games=1297, test_n=12957,
                            test_games=874, fold1_n=6560, fold1_games=439,
                            fold2_n=6397, fold2_games=435, train1=6390, train2=12950),
    "look3_split_b2b_reb": dict(market="player_rebounds", factor="split_b2b_reb",
                                panel_rows=19146, panel_games=1295, test_n=12719,
                                test_games=872, fold1_n=6468, fold1_games=437,
                                fold2_n=6251, fold2_games=435, train1=6427, train2=12895),
}
# Known reproductions from round 574 / round 561 on the same market subsets.
REPRO = {
    "look1_p_tpa_share": dict(brier=0.23855767331887948, ll=0.669540016792862,
                              hit=0.4579820978534805, meanp=0.45921529132139854,
                              mean_raw=0.48152290980222945),
    "look2_p_ft_long": dict(brier=0.249318, ll=0.691801, hit=0.486301,
                            meanp=0.483942, mean_raw=0.499954),
    "look3_split_b2b_reb": dict(brier=0.246614, ll=0.686338, hit=0.481956,
                                meanp=0.468812, mean_raw=0.494287),
}

checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})
    if not cond:
        print("FAIL", name, detail)


def sigmoid(z):
    z = np.asarray(z, dtype=float)
    out = np.empty_like(z)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_logistic(X, y):
    X = X.astype(float)
    y = y.astype(float)
    n, k = X.shape
    beta = np.zeros(k)
    ridge = np.full(k, 1e-6)
    ridge[0] = 0.0
    for it in range(1, 101):
        eta = X @ beta
        p = sigmoid(eta)
        w = p * (1 - p)
        g = X.T @ (y - p) - ridge * beta
        H = (X * w[:, None]).T @ X + np.diag(ridge)
        step = np.linalg.solve(H, g)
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
        if np.max(np.abs(scale * step)) < 1e-12 and np.max(np.abs(g)) < 1e-9:
            break
    eta = X @ beta
    p = sigmoid(eta)
    g = X.T @ (y - p) - ridge * beta
    return beta, float(np.max(np.abs(g)))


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


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def main():
    r = json.loads((IN / "result.json").read_text())
    src = json.loads((IN / ("result.json" if CLOUD else "agent37_run/000/output/result.json")).read_text())
    panel = pd.read_csv(IN / "nba_player_skill_splits_panel.csv")
    preds = pd.read_csv(IN / "test_preds.csv")
    meta = json.loads((IN / "extract_meta.json").read_text())

    chk("sample_id", r["sample_id"] == SAMPLE_ID, r["sample_id"])
    chk("src_panel_rows", src.get("panel_rows") == 73943)
    chk("looks_registered_3", r["looks_registered"] == 3)
    chk("counts_rows_total", r["counts"]["exposed_bookmaker_close_proxy_rows"] == 37183,
        r["counts"]["exposed_bookmaker_close_proxy_rows"])
    chk("counts_rows_total2", r["counts"]["test_rows_total_across_looks"] == 37183)
    chk("promotion_false", r["promotion"] is False)
    chk("counts_zero_real_kalshi", r["counts"]["exposed_real_kalshi_comparisons"] == 0)
    chk("counts_zero_prospective", r["counts"]["prospective_legs"] == 0)
    chk("counts_zero_heldout", r["counts"]["held_out_oos"] == 0)
    chk("counts_zero_clock", r["counts"]["clock_snapshots"] == 0)
    chk("counts_zero_promotions", r["counts"]["promotions"] == 0)
    chk("fits_ok", r["fits_ok"] is True)
    chk("max_abs_grad", r["max_abs_grad"] <= 1e-4, r["max_abs_grad"])
    chk("panel_rows", len(panel) == 73943, len(panel))
    chk("panel_games", panel["gid"].nunique() == 1297)
    chk("panel_seasons", sorted(panel["season"].unique()) == ["2023-24", "2024-25", "2025-26"])
    chk("panel_season_counts",
        panel["season"].value_counts().to_dict() == {"2024-25": 25256, "2023-24": 24712, "2025-26": 23975})
    chk("panel_markets", panel["market"].value_counts().to_dict() ==
        {"player_points": 19347, "player_rebounds": 19146, "player_assists": 18195, "player_threes": 17255})

    p = panel["p_raw"].to_numpy(float)
    y = panel["y"].to_numpy(float)
    chk("p_raw_range", (p > 0).all() and (p < 1).all())
    chk("y_binary", set(np.unique(y)) == {0.0, 1.0})
    for c in FACTORS:
        miss_pct = 100.0 * panel[c].isna().mean()
        chk(f"missing_pct_{c}", abs(miss_pct - meta["factors"][c]["missing_pct"]) < 1e-9,
            (miss_pct, meta["factors"][c]["missing_pct"]))
        chk(f"no_inf_{c}", np.isfinite(panel[c].dropna().to_numpy(float)).all())
        chk(f"nonzero_sd_{c}", float(panel[c].std()) > 0)
        cc_pool = float(panel[c].corr(panel["y"]))
        chk(f"corr_y_pooled_guard_{c}", abs(cc_pool) < 0.25, cc_pool)
        chk(f"corr_y_pooled_reported_{c}",
            abs(cc_pool - r["factor_corr_with_y"][f"pooled:{c}"]) < 1e-12)
    chk("p_tpa_share_unit", bool(((panel["p_tpa_share"].dropna() >= 0) & (panel["p_tpa_share"].dropna() <= 1)).all()))
    chk("p_ft_long_unit", bool(((panel["p_ft_long"] > 0.5) & (panel["p_ft_long"] < 1)).all()))
    chk("split_b2b_reb_range", bool(((panel["split_b2b_reb"].dropna() > -1) & (panel["split_b2b_reb"].dropna() < 1)).all()))
    chk("meta_rows", meta["rows"] == 73943 and meta["games"] == 1297)
    chk("meta_missing_tpa", abs(meta["factors"]["p_tpa_share"]["missing_pct"] - 5.249989857052054) < 1e-9)
    chk("meta_missing_ft", meta["factors"]["p_ft_long"]["missing_pct"] == 0.0)
    chk("meta_missing_split", abs(meta["factors"]["split_b2b_reb"]["missing_pct"] - 0.5382524376884898) < 1e-9)
    chk("preds_rows_total", len(preds) == 37183, len(preds))

    seasons_all_full = panel["season"].astype(str).to_numpy()

    for look_name, market, factor in LOOKS:
        ex = EXPECT[look_name]
        chk(f"{look_name}_market", ex["market"] == market)
        chk(f"{look_name}_factor", ex["factor"] == factor)
        mkt = panel[panel["market"] == market].reset_index(drop=True)
        chk(f"{look_name}_mkt_panel_rows", len(mkt) == ex["panel_rows"], len(mkt))
        chk(f"{look_name}_mkt_panel_games", mkt["gid"].nunique() == ex["panel_games"])
        test_panel = mkt[mkt["season"].isin(["2024-25", "2025-26"])].reset_index(drop=True)
        chk(f"{look_name}_test_rows", len(test_panel) == ex["test_n"], len(test_panel))
        chk(f"{look_name}_test_games", test_panel["gid"].nunique() == ex["test_games"])
        cc = float(mkt[factor].corr(mkt["y"]))
        chk(f"{look_name}_corr_y_guard", abs(cc) < 0.25, cc)
        chk(f"{look_name}_corr_y_reported",
            abs(cc - r["factor_corr_with_y"][f"{market}:{factor}"]) < 1e-12)

        sub = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_pred_rows", len(sub) == ex["test_n"], len(sub))
        chk(f"{look_name}_n", r["looks"][look_name]["n"] == ex["test_n"])
        chk(f"{look_name}_games", r["looks"][look_name]["games"] == ex["test_games"])
        chk(f"{look_name}_fold_counts",
            sub["fold"].value_counts().to_dict() == {1: ex["fold1_n"], 2: ex["fold2_n"]},
            sub["fold"].value_counts().to_dict())
        chk(f"{look_name}_y_match",
            np.array_equal(sub["y"].to_numpy(int), test_panel["y"].to_numpy(int)))
        chk(f"{look_name}_p_raw_match",
            np.max(np.abs(sub["p_raw"].to_numpy(float) - test_panel["p_raw"].to_numpy(float))) < 1e-12)
        vals = test_panel[factor].to_numpy(float)
        rep_f = sub[f"factor_{factor}"].to_numpy(float)
        both_nan = np.isnan(vals) & np.isnan(rep_f)
        chk(f"{look_name}_factor_match",
            np.all(both_nan | (np.abs(rep_f - vals) < 1e-12)))

        seasons_m = mkt["season"].astype(str).to_numpy()
        line_m = mkt["line"].to_numpy(float)
        L_m = logit(mkt["p_raw"].to_numpy(float))
        y_m = mkt["y"].to_numpy(float)
        x_m = mkt[factor].to_numpy(float)
        tp_seasons = test_panel["season"].astype(str).to_numpy()
        tp_line = test_panel["line"].to_numpy(float)
        tp_L = logit(test_panel["p_raw"].to_numpy(float))
        fold_arr = np.where(tp_seasons == "2024-25", 1, 2)

        p_base = np.full(ex["test_n"], np.nan)
        p_chal = np.full(ex["test_n"], np.nan)
        for fid, test_season, train_seasons in FOLDS:
            trmask = np.isin(seasons_m, train_seasons)
            telocal = tp_seasons == test_season
            mu = float(np.nanmean(x_m[trmask]))
            sd = float(np.nanstd(x_m[trmask], ddof=0))
            z_all = np.where(np.isfinite(x_m), (x_m - mu) / sd, 0.0)
            x_te = test_panel.loc[telocal, factor].to_numpy(float)
            z_te = np.where(np.isfinite(x_te), (x_te - mu) / sd, 0.0)
            Xtr_b = np.column_stack([np.ones(trmask.sum()), L_m[trmask], line_m[trmask]])
            Xte_b = np.column_stack([np.ones(telocal.sum()), tp_L[telocal], tp_line[telocal]])
            bb, gb = fit_logistic(Xtr_b, y_m[trmask])
            Xtr_c = np.column_stack([Xtr_b, z_all[trmask]])
            Xte_c = np.column_stack([Xte_b, z_te])
            bc, gc = fit_logistic(Xtr_c, y_m[trmask])
            chk(f"{look_name}_fold{fid}_base_grad", gb < 1e-4, gb)
            chk(f"{look_name}_fold{fid}_chal_grad", gc < 1e-4, gc)
            chk(f"{look_name}_fold{fid}_train_n",
                int(trmask.sum()) == (ex["train1"] if fid == 1 else ex["train2"]), int(trmask.sum()))
            chk(f"{look_name}_fold{fid}_test_n",
                int(telocal.sum()) == (ex["fold1_n"] if fid == 1 else ex["fold2_n"]))
            chk(f"{look_name}_fold{fid}_test_games",
                int(test_panel.loc[telocal, "gid"].nunique()) ==
                (ex["fold1_games"] if fid == 1 else ex["fold2_games"]))
            chk(f"{look_name}_fold{fid}_gid_disjoint",
                len(set(mkt.loc[trmask, "gid"]) & set(test_panel.loc[telocal, "gid"])) == 0)
            rep_b = r["looks"][look_name]["baseline_coefs"][fid - 1]["coef"]
            rep_c = r["looks"][look_name]["look_coefs"][fid - 1]["coef"]
            chk(f"{look_name}_fold{fid}_base_coefs",
                max(abs(rep_b["const"] - bb[0]), abs(rep_b["logit_p"] - bb[1]),
                    abs(rep_b["line"] - bb[2])) < 1e-7)
            chk(f"{look_name}_fold{fid}_chal_coefs",
                max(abs(rep_c["const"] - bc[0]), abs(rep_c["logit_p"] - bc[1]),
                    abs(rep_c["line"] - bc[2]), abs(rep_c[f"z_{factor}"] - bc[3])) < 1e-7)
            rep_lk = r["looks"][look_name]["look_coefs"][fid - 1]
            chk(f"{look_name}_fold{fid}_mu", abs(rep_lk["factor_mu_train"] - mu) < 1e-9)
            chk(f"{look_name}_fold{fid}_sd", abs(rep_lk["factor_sd_train"] - sd) < 1e-9)
            n_miss_tr = int((~np.isfinite(x_m[trmask])).sum())
            n_miss_te = int((~np.isfinite(test_panel.loc[telocal, factor].to_numpy(float))).sum())
            chk(f"{look_name}_fold{fid}_imputed_train",
                rep_lk["n_missing_train_imputed"] == n_miss_tr,
                (rep_lk["n_missing_train_imputed"], n_miss_tr))
            chk(f"{look_name}_fold{fid}_imputed_test",
                rep_lk["n_missing_test_imputed"] == n_miss_te,
                (rep_lk["n_missing_test_imputed"], n_miss_te))
            p_base[telocal] = sigmoid(Xte_b @ bb)
            p_chal[telocal] = sigmoid(Xte_c @ bc)

        chk(f"{look_name}_pred_order", np.array_equal(sub["fold"].to_numpy(int), fold_arr))
        chk(f"{look_name}_p_base_match",
            np.max(np.abs(sub["p_base"].to_numpy(float) - p_base)) < 1e-10)
        chk(f"{look_name}_p_chal_match",
            np.max(np.abs(sub["p_chal"].to_numpy(float) - p_chal)) < 1e-10)
        chk(f"{look_name}_preds_finite",
            np.isfinite(p_base).all() and np.isfinite(p_chal).all()
            and (p_base > 0).all() and (p_base < 1).all()
            and (p_chal > 0).all() and (p_chal < 1).all())

        yv = sub["y"].to_numpy(float)
        gv = sub["gid"].astype(str).to_numpy()
        db = (p_chal - yv) ** 2 - (p_base - yv) ** 2
        dl = (-(yv * np.log(np.clip(p_chal, 1e-12, 1 - 1e-12)) +
                (1 - yv) * np.log(np.clip(1 - p_chal, 1e-12, 1 - 1e-12)))
              + (yv * np.log(np.clip(p_base, 1e-12, 1 - 1e-12)) +
                 (1 - yv) * np.log(np.clip(1 - p_base, 1e-12, 1 - 1e-12))))
        x = r["looks"][look_name]
        chk(f"{look_name}_brier_base", abs(brier(p_base, yv) - x["brier_base"]) < 1e-12)
        chk(f"{look_name}_brier_chal", abs(brier(p_chal, yv) - x["brier_chal"]) < 1e-12)
        chk(f"{look_name}_dBrier", abs(float(np.mean(db)) - x["dBrier"]) < 1e-12)
        chk(f"{look_name}_ll_base", abs(logloss(p_base, yv) - x["ll_base"]) < 1e-12)
        chk(f"{look_name}_ll_chal", abs(logloss(p_chal, yv) - x["ll_chal"]) < 1e-12)
        chk(f"{look_name}_dLL", abs(float(np.mean(dl)) - x["dLogLoss"]) < 1e-12)
        chk(f"{look_name}_hit_over", abs(float(yv.mean()) - x["hit_over"]) < 1e-12)
        chk(f"{look_name}_mean_p_base", abs(float(p_base.mean()) - x["mean_p_base"]) < 1e-12)
        chk(f"{look_name}_mean_p_raw", abs(float(sub["p_raw"].mean()) - x["mean_p_raw"]) < 1e-12)
        rp = REPRO[look_name]
        chk(f"{look_name}_repro_brier", abs(brier(p_base, yv) - rp["brier"]) < 1e-6,
            brier(p_base, yv))
        chk(f"{look_name}_repro_ll", abs(logloss(p_base, yv) - rp["ll"]) < 1e-6)
        chk(f"{look_name}_repro_hit", abs(float(yv.mean()) - rp["hit"]) < 1e-6)
        chk(f"{look_name}_repro_meanp", abs(float(p_base.mean()) - rp["meanp"]) < 1e-6)
        chk(f"{look_name}_repro_raw", abs(float(sub["p_raw"].mean()) - rp["mean_raw"]) < 1e-6)

        li = int(look_name.split("_")[0].replace("look", ""))
        rng = np.random.default_rng(SEED + li)
        lo, hi, pval = cluster_boot(db, gv, rng)
        chk(f"{look_name}_ci_lo", abs(lo - x["dBrier_ci"][0]) < 1e-12, (lo, x["dBrier_ci"][0]))
        chk(f"{look_name}_ci_hi", abs(hi - x["dBrier_ci"][1]) < 1e-12)
        chk(f"{look_name}_raw_p", abs(pval - x["dBrier_raw_p"]) < 1e-12)
        lo_ll, hi_ll, p_ll = cluster_boot(dl, gv, rng)
        chk(f"{look_name}_ll_ci", abs(lo_ll - x["dLogLoss_ci"][0]) < 1e-12 and
            abs(hi_ll - x["dLogLoss_ci"][1]) < 1e-12)
        chk(f"{look_name}_ll_p", abs(p_ll - x["dLogLoss_raw_p"]) < 1e-12)

        for fid, test_season, trs in FOLDS:
            m = sub["fold"].to_numpy(int) == fid
            bf = x["by_fold"][str(fid)]
            chk(f"{look_name}_fold{fid}_n", bf["n"] == int(m.sum()))
            chk(f"{look_name}_fold{fid}_dBrier_arith", abs(float(np.mean(db[m])) - bf["dBrier"]) < 1e-12)
            chk(f"{look_name}_fold{fid}_games", bf["n_games"] == int(sub.loc[m, "gid"].nunique()))
        both = x["by_fold"]["1"]["dBrier"] * x["by_fold"]["2"]["dBrier"] > 0
        chk(f"{look_name}_same_sign_flag", bool(both) == bool(x["both_folds_same_sign"]))
        chk(f"{look_name}_by_market_only", list(x["by_market"].keys()) == [market])
        for mk, mv in x["by_market"].items():
            chk(f"{look_name}_mk_n", mv["n"] == ex["test_n"])
            chk(f"{look_name}_mk_dBrier", abs(float(np.mean(db)) - mv["dBrier"]) < 1e-12)
        chk(f"{look_name}_mk_total", sum(v["n"] for v in x["by_market"].values()) == ex["test_n"])
        dt = x["descriptive_terciles"]
        chk(f"{look_name}_terc_n_total",
            sum(v["n"] for v in dt["terciles"].values()) == ex["test_n"])

    looks = r["looks"]
    names = sorted(looks, key=lambda n: looks[n]["dBrier_raw_p"])
    pvals = [looks[n]["dBrier_raw_p"] for n in names]
    m = 3
    running = 0.0
    holm = {}
    for i, n in enumerate(names):
        adj = min(1.0, (m - i) * pvals[i])
        running = max(running, adj)
        holm[n] = running
    for n in names:
        x = looks[n]
        chk(f"holm_{n}", abs(holm[n] - x["dBrier_holm_p"]) < 1e-12)
        exp_shape = bool((x["dBrier_ci"][1] < 0 or x["dBrier_ci"][0] > 0)
                         and holm[n] < 0.05 and x["both_folds_same_sign"] and x["dBrier"] < 0)
        chk(f"shape_{n}", exp_shape == x["meets_shape_criterion"], x["meets_shape_criterion"])
        chk(f"ci_guard_{n}", x["ci_guard_adjusted"] is False)
        chk(f"ci_contains_effect_{n}",
            x["dBrier_ci"][0] < x["dBrier"] < x["dBrier_ci"][1])
    shape_any = any(x["meets_shape_criterion"] for x in looks.values())
    chk("no_shape_met", shape_any is False)
    chk("all_holm_ge_005", all(holm[n] >= 0.05 for n in names))

    # ledger rows
    if CLOUD:
        snap = (IN / "ledger_rows_575.json").read_text().splitlines()
        rows = [json.loads(L) for L in snap if L.strip()]
        chk("ledger_snapshot_all_sample", all(rw["sample_id"] == SAMPLE_ID for rw in rows))
        closed = len(rows) >= 3
    else:
        sys.path.insert(0, str(ROOT.parent))
        import look_ledger
        rows = [json.loads(L) for L in (ROOT.parent / "LOOK_LEDGER.jsonl").read_text().splitlines()
                if L.strip() and json.loads(L)["sample_id"] == SAMPLE_ID]
        closed = look_ledger.is_closed(SAMPLE_ID)
    chk("ledger_rows_3", len(rows) == 3, len(rows))
    chk("ledger_closed", closed is True)
    variants = {rw["variant"]: rw for rw in rows}
    for look_name, _, _ in LOOKS:
        var = look_name + "_dBrier_vs_baseline"
        chk(f"ledger_row_{look_name}", var in variants)
        if var in variants:
            rw = variants[var]
            x = looks[look_name]
            chk(f"ledger_effect_{look_name}", abs(rw["effect"] - x["dBrier"]) < 1e-15)
            chk(f"ledger_n_{look_name}", rw["n"] == x["n"] == EXPECT[look_name]["test_n"])
            chk(f"ledger_round_{look_name}", rw["round"] == "575")

    n_pass = sum(c["pass"] for c in checks)
    summary = {
        "checks_total": len(checks),
        "checks_pass": int(n_pass),
        "checks_fail": int(len(checks) - n_pass),
        "failed": [c for c in checks if not c["pass"]],
    }
    (OUT / "verification.json").write_text(json.dumps({"summary": summary, "checks": checks}, indent=2))
    print(json.dumps(summary, indent=2))
    assert n_pass == len(checks), "verification failed"
    print(f"ALL {len(checks)} VERIFICATION CHECKS PASS")


if __name__ == "__main__":
    main()
