#!/usr/bin/env python3
"""Independent local verification for round 570.

Re-derives counts, fold sizes, factor definitions, baseline/challenger fits and
predictions, Brier/log-loss arithmetic, game-cluster bootstrap CI/raw-p, Holm
adjustment, shape flags, ledger rows and leakage guards from the saved panel
and test predictions. Light local work (numpy/pandas only; no heavy fit).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SAMPLE_ID = "nba_vig_structure_calib_fs_wf_2023_2026"
SEED = 20261270
B_BOOT = 2000
FOLDS = [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])]
FACTORS = ["overround", "vig_skew", "nbooks_all"]
LOOKS = [("look1_overround", "overround"),
         ("look2_vig_skew", "vig_skew"),
         ("look3_book_breadth", "nbooks_all")]
EXP_BRIER = 0.244839
EXP_LL = 0.682634
EXP_HIT = 0.477240
EXP_MEANP = 0.474199
EXP_MEAN_RAW = 0.492956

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
    r = json.loads((ROOT / "result.json").read_text())
    src = json.loads((ROOT / "agent37_run/000/output/result.json").read_text())
    panel = pd.read_csv(ROOT / "nba_vig_structure_panel.csv")
    preds = pd.read_csv(ROOT / "agent37_run/000/output/test_preds.csv")
    meta = json.loads((ROOT / "extract_meta.json").read_text())

    chk("sample_id", r["sample_id"] == SAMPLE_ID, r["sample_id"])
    chk("src_sample_id", src.get("panel_rows") == 73943)
    chk("looks_registered_3", r["looks_registered"] == 3)
    chk("look_count_3", r["counts"]["exposed_bookmaker_close_proxy_rows"] == 49231)
    chk("promotion_false", r["promotion"] is False)
    chk("counts_zero_real_kalshi", r["counts"]["exposed_real_kalshi_comparisons"] == 0)
    chk("counts_zero_prospective", r["counts"]["prospective_legs"] == 0)
    chk("counts_zero_heldout", r["counts"]["held_out_oos"] == 0)
    chk("counts_zero_clock", r["counts"]["clock_snapshots"] == 0)
    chk("counts_zero_promotions", r["counts"]["promotions"] == 0)
    chk("test_rows_total", r["counts"]["test_rows_total_across_looks"] == 147693)
    chk("fits_ok", r["fits_ok"] is True)
    chk("max_abs_grad", r["max_abs_grad"] <= 1e-4, r["max_abs_grad"])
    chk("panel_rows", len(panel) == 73943, len(panel))
    chk("panel_games", panel["gid"].nunique() == 1297)
    chk("panel_seasons", sorted(panel["season"].unique()) == ["2023-24", "2024-25", "2025-26"])
    chk("panel_season_counts",
        panel["season"].value_counts().to_dict() == {"2024-25": 25256, "2023-24": 24712, "2025-26": 23975})
    chk("panel_markets", panel["market"].value_counts().to_dict() ==
        {"player_points": 19347, "player_rebounds": 19146, "player_assists": 18195, "player_threes": 17255})

    # factor definitions from raw columns
    po = panel["po"].to_numpy(float)
    pu = panel["pu"].to_numpy(float)
    p = panel["p_raw"].to_numpy(float)
    ov = panel["overround"].to_numpy(float)
    vs = panel["vig_skew"].to_numpy(float)
    nb = panel["nbooks_all"].to_numpy(float)
    chk("overround_definition", np.max(np.abs(ov - (po + pu))) < 1e-12)
    chk("vig_skew_definition", np.max(np.abs(vs - ((po - p) / (ov - 1.0) - p))) < 1e-12)
    chk("nbooks_integer_range", np.all(nb == np.round(nb)) and nb.min() == 1 and nb.max() == 11)
    chk("factor_missing_zero", panel[FACTORS].notna().all().all())
    chk("p_raw_range", (p > 0).all() and (p < 1).all())
    y = panel["y"].to_numpy(float)
    chk("y_binary", set(np.unique(y)) == {0.0, 1.0})
    corrs = {c: float(np.corrcoef(panel[c].to_numpy(float), y)[0, 1]) for c in FACTORS}
    for c in FACTORS:
        chk(f"corr_y_guard_{c}", abs(corrs[c]) < 0.25, corrs[c])
        chk(f"corr_y_reported_{c}", abs(corrs[c] - r["factor_corr_with_y"][f"pooled:{c}"]) < 1e-12)
    chk("meta_rows", meta["rows"] == 73943 and meta["games"] == 1297)
    chk("meta_test_rows", meta["test_rows"] == 49231 and meta["test_games"] == 874)

    # folds and gid disjointness
    for fid, test_season, train_seasons in FOLDS:
        tr = panel[panel["season"].isin(train_seasons)]
        te = panel[panel["season"] == test_season]
        chk(f"fold{fid}_test_n", len(te) == (25256 if fid == 1 else 23975), len(te))
        chk(f"fold{fid}_train_n", len(tr) == (24712 if fid == 1 else 49968), len(tr))
        chk(f"fold{fid}_test_games", te["gid"].nunique() == (439 if fid == 1 else 435))
        chk(f"fold{fid}_gid_disjoint", len(set(tr["gid"]) & set(te["gid"])) == 0)
        chk(f"fold{fid}_train_seasons",
            sorted(tr["season"].unique()) == sorted(train_seasons))

    # test rows order check & independent baseline/challenger fit
    test_panel = panel[panel["season"].isin(["2024-25", "2025-26"])].reset_index(drop=True)
    chk("test_panel_rows", len(test_panel) == 49231)
    chk("preds_rows", len(preds) == 3 * 49231, len(preds))

    seasons_all = panel["season"].astype(str).to_numpy()
    line_all = panel["line"].to_numpy(float)
    L_all = logit(p)

    pooled_base_fits = []
    for look_name, factor in LOOKS:
        sub = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_rows", len(sub) == 49231, len(sub))
        chk(f"{look_name}_n", r["looks"][look_name]["n"] == 49231)
        chk(f"{look_name}_games", r["looks"][look_name]["games"] == 874)
        chk(f"{look_name}_fold_counts",
            sub["fold"].value_counts().to_dict() == {1: 25256, 2: 23975})
        chk(f"{look_name}_y_match", np.array_equal(sub["y"].to_numpy(int),
                                                   test_panel["y"].to_numpy(int)))
        chk(f"{look_name}_p_raw_match",
            np.max(np.abs(sub["p_raw"].to_numpy(float) - test_panel["p_raw"].to_numpy(float))) < 1e-12)
        # factor values match panel test rows in order
        chk(f"{look_name}_factor_match",
            np.max(np.abs(sub[f"factor_{factor}"].to_numpy(float) -
                          test_panel[factor].to_numpy(float))) < 1e-12)
        # independent per-fold refit from panel; row order = test rows in panel order
        p_base = np.full(49231, np.nan)
        p_chal = np.full(49231, np.nan)
        fold_arr = np.where(test_panel["season"].astype(str).to_numpy() == "2024-25", 1, 2)
        tp_seasons = test_panel["season"].astype(str).to_numpy()
        tp_line = test_panel["line"].to_numpy(float)
        tp_L = logit(test_panel["p_raw"].to_numpy(float))
        tp_z = np.empty(49231)
        for fid, test_season, train_seasons in FOLDS:
            trmask = np.isin(seasons_all, train_seasons)
            telocal = tp_seasons == test_season
            mu = float(panel.loc[trmask, factor].mean())
            sd = float(panel.loc[trmask, factor].std(ddof=0))
            z_all = (panel[factor].to_numpy(float) - mu) / sd
            tp_z[telocal] = (test_panel.loc[telocal, factor].to_numpy(float) - mu) / sd
            Xtr_b = np.column_stack([np.ones(trmask.sum()), L_all[trmask], line_all[trmask]])
            Xte_b = np.column_stack([np.ones(telocal.sum()), tp_L[telocal], tp_line[telocal]])
            bb, gb = fit_logistic(Xtr_b, y[trmask])
            Xtr_c = np.column_stack([Xtr_b, z_all[trmask]])
            Xte_c = np.column_stack([Xte_b, tp_z[telocal]])
            bc, gc = fit_logistic(Xtr_c, y[trmask])
            chk(f"{look_name}_fold{fid}_base_grad", gb < 1e-4, gb)
            chk(f"{look_name}_fold{fid}_chal_grad", gc < 1e-4, gc)
            rep_b = r["looks"][look_name]["baseline_coefs"][fid - 1]["coef"]
            rep_c = r["looks"][look_name]["look_coefs"][fid - 1]["coef"]
            chk(f"{look_name}_fold{fid}_base_coefs",
                max(abs(rep_b["const"] - bb[0]), abs(rep_b["logit_p"] - bb[1]),
                    abs(rep_b["line"] - bb[2])) < 1e-7)
            chk(f"{look_name}_fold{fid}_chal_coefs",
                max(abs(rep_c["const"] - bc[0]), abs(rep_c["logit_p"] - bc[1]),
                    abs(rep_c["line"] - bc[2]), abs(rep_c[f"z_{factor}"] - bc[3])) < 1e-7)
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
        chk(f"{look_name}_brier_base", abs(brier(p_base, yv) - x["brier_base"]) < 1e-12, brier(p_base, yv))
        chk(f"{look_name}_brier_chal", abs(brier(p_chal, yv) - x["brier_chal"]) < 1e-12)
        chk(f"{look_name}_dBrier", abs(float(np.mean(db)) - x["dBrier"]) < 1e-12, float(np.mean(db)))
        chk(f"{look_name}_ll_base", abs(logloss(p_base, yv) - x["ll_base"]) < 1e-12)
        chk(f"{look_name}_ll_chal", abs(logloss(p_chal, yv) - x["ll_chal"]) < 1e-12)
        chk(f"{look_name}_dLL", abs(float(np.mean(dl)) - x["dLogLoss"]) < 1e-12)
        chk(f"{look_name}_hit_over", abs(float(yv.mean()) - x["hit_over"]) < 1e-12)
        chk(f"{look_name}_hit_expected", abs(float(yv.mean()) - EXP_HIT) < 1e-6)
        chk(f"{look_name}_mean_p_base", abs(float(p_base.mean()) - x["mean_p_base"]) < 1e-12)
        chk(f"{look_name}_mean_p_raw", abs(float(sub["p_raw"].mean()) - x["mean_p_raw"]) < 1e-12)
        chk(f"{look_name}_baseline_repro_brier", abs(brier(p_base, yv) - EXP_BRIER) < 1e-6, brier(p_base, yv))
        chk(f"{look_name}_baseline_repro_ll", abs(logloss(p_base, yv) - EXP_LL) < 1e-6)
        chk(f"{look_name}_baseline_repro_meanp", abs(float(p_base.mean()) - EXP_MEANP) < 1e-6)
        chk(f"{look_name}_baseline_repro_raw", abs(float(sub["p_raw"].mean()) - EXP_MEAN_RAW) < 1e-6)

        # bootstrap recompute with same seed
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

        # by-fold arithmetic
        for fid, test_season, trs in FOLDS:
            m = sub["fold"].to_numpy(int) == fid
            bf = x["by_fold"][str(fid)]
            chk(f"{look_name}_fold{fid}_n", bf["n"] == int(m.sum()))
            chk(f"{look_name}_fold{fid}_dBrier_arith", abs(float(np.mean(db[m])) - bf["dBrier"]) < 1e-12)
            chk(f"{look_name}_fold{fid}_games", bf["n_games"] == int(sub.loc[m, "gid"].nunique()))
        both = x["by_fold"]["1"]["dBrier"] * x["by_fold"]["2"]["dBrier"] > 0
        chk(f"{look_name}_same_sign_flag", bool(both) == bool(x["both_folds_same_sign"]))
        # by-market arithmetic
        for mk, mv in x["by_market"].items():
            m = sub["market"].to_numpy() == mk
            chk(f"{look_name}_mk_{mk}_n", mv["n"] == int(m.sum()))
            chk(f"{look_name}_mk_{mk}_dBrier", abs(float(np.mean(db[m])) - mv["dBrier"]) < 1e-12)
        chk(f"{look_name}_mk_total", sum(v["n"] for v in x["by_market"].values()) == 49231)

        # descriptive terciles
        dt = x["descriptive_terciles"]
        chk(f"{look_name}_terc_n_total",
            sum(v["n"] for v in dt["terciles"].values()) == 49231)

    # Holm and shape flags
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
    chk("look1_positive_worse", looks["look1_overround"]["dBrier"] > 0)
    chk("look1_holm", abs(looks["look1_overround"]["dBrier_holm_p"] - min(1.0, 3 * looks["look1_overround"]["dBrier_raw_p"])) < 1e-12)
    chk("look3_negative_small", looks["look3_book_breadth"]["dBrier"] < 0)

    # ledger rows
    sys.path.insert(0, str(ROOT.parent))
    import look_ledger
    rows = [json.loads(L) for L in (ROOT.parent / "LOOK_LEDGER.jsonl").read_text().splitlines()
            if L.strip() and json.loads(L)["sample_id"] == SAMPLE_ID]
    chk("ledger_rows_3", len(rows) == 3, len(rows))
    chk("ledger_closed", look_ledger.is_closed(SAMPLE_ID) is True)
    variants = {rw["variant"]: rw for rw in rows}
    for look_name, _ in LOOKS:
        var = look_name + "_dBrier_vs_baseline"
        chk(f"ledger_row_{look_name}", var in variants)
        if var in variants:
            rw = variants[var]
            x = looks[look_name]
            chk(f"ledger_effect_{look_name}", abs(rw["effect"] - x["dBrier"]) < 1e-15)
            chk(f"ledger_n_{look_name}", rw["n"] == x["n"] == 49231)
            chk(f"ledger_round_{look_name}", rw["round"] == "570")

    # descriptive extra terciles
    ex = r["descriptive_extra_terciles"]
    for name in ("lead_min", "best_po_gap", "best_pu_gap", "vig_raw_gap"):
        chk(f"desc_extra_{name}_n", sum(v["n"] for v in ex[name]["terciles"].values()) == 49231)

    n_pass = sum(c["pass"] for c in checks)
    summary = {
        "checks_total": len(checks),
        "checks_pass": int(n_pass),
        "checks_fail": int(len(checks) - n_pass),
        "failed": [c for c in checks if not c["pass"]],
    }
    (ROOT / "verification.json").write_text(json.dumps({"summary": summary, "checks": checks}, indent=2))
    print(json.dumps(summary, indent=2))
    assert n_pass == len(checks), "verification failed"
    print(f"ALL {len(checks)} VERIFICATION CHECKS PASS")


if __name__ == "__main__":
    main()
