#!/usr/bin/env python3
"""Independent verification for round 578 (fresh 2026-27 NBA props sharp tape
microstructure walk-forward). Re-derives counts, folds, panel integrity,
baseline/challenger fits and predictions, Brier/log-loss arithmetic,
game-cluster bootstrap CI/raw-p, Holm adjustment, shape flags, ledger rows and
leakage guards from the saved panel and test predictions."""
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
SAMPLE_ID = "nba_2026_27_sharp_tape_microstructure_singlewf"
SEED = 20261278
B_BOOT = 2000
FOLDS = [
    (1, "2026-12-18", "2026-12-19", "2026-12-22"),
    (2, "2026-12-22", "2026-12-23", "2026-12-26"),
]
LOOKS = [
    ("look1_cross_book_dispersion", "disp"),
    ("look2_book_breadth", "nbooks"),
    ("look3_open_to_close_drift", "prob_drift"),
]
EXPECT = {
    "look1_cross_book_dispersion": dict(factor="disp", n=2723, games=55, fold1=1340, fold2=1383),
    "look2_book_breadth": dict(factor="nbooks", n=2844, games=55, fold1=1407, fold2=1437),
    "look3_open_to_close_drift": dict(factor="prob_drift", n=1760, games=55, fold1=906, fold2=854),
}
checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})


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
    it = 0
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


def design(d):
    mk = d["market"].astype(str).to_numpy()
    L = logit(d["p_raw"].to_numpy(float))
    line = d["line"].to_numpy(float)
    cols = [np.ones(len(d)), L, line]
    for m in ("player_rebounds", "player_assists", "player_threes"):
        cols.append((mk == m).astype(float))
    return np.column_stack(cols)


def main():
    r = json.loads((IN / "result.json").read_text())
    meta = json.loads((IN / "extract_meta.json").read_text())
    panel = pd.read_csv(IN / "nba26_sharp_props_panel.csv")
    preds = pd.read_csv(IN / "test_preds.csv")
    panel["gid"] = panel["gid"].astype(str)
    panel["pt_date"] = panel["pt_date"].astype(str)
    preds["gid"] = preds["gid"].astype(str)
    panel["line"] = panel["point"].astype(float)

    chk("sample_id", r["sample_id"] == SAMPLE_ID)
    chk("looks_registered_3", r["looks_registered"] == 3)
    chk("promotion_false", r["promotion"] is False)
    chk("counts_zero_real_kalshi", r["counts"]["exposed_real_kalshi_comparisons"] == 0)
    chk("counts_zero_prospective", r["counts"]["prospective_legs"] == 0)
    chk("counts_zero_heldout", r["counts"]["held_out_oos"] == 0)
    chk("counts_zero_clock", r["counts"]["clock_snapshots"] == 0)
    chk("counts_zero_promotions", r["counts"]["promotions"] == 0)
    chk("fits_ok", r["fits_ok"] is True)
    chk("max_abs_grad", r["max_abs_grad"] <= 1e-4, r["max_abs_grad"])
    chk("test_rows_total", r["test_rows_total_across_looks"] == 2723 + 2844 + 1760)
    chk("counts_rows_match", r["counts"]["exposed_bookmaker_close_proxy_rows"] == 2723 + 2844 + 1760)

    # panel integrity
    chk("panel_rows", len(panel) == 4394, len(panel))
    chk("panel_games", panel["gid"].nunique() == 85, panel["gid"].nunique())
    chk("panel_markets", panel["market"].value_counts().to_dict() ==
        {"player_points": 1214, "player_rebounds": 1163, "player_threes": 1020, "player_assists": 997})
    chk("panel_unique_keys", int(panel.duplicated(["event_id", "player", "market"]).sum()) == 0)
    chk("panel_gid_single_date", bool((panel.groupby("gid")["pt_date"].nunique() == 1).all()))
    chk("panel_y_binary", set(np.unique(panel["y"].astype(int))) == {0, 1})
    chk("panel_p_range", bool(((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()))
    chk("panel_lines_half", bool(((panel["point"] % 1) == 0.5).all()))
    chk("panel_no_ties", bool(((panel["actual"] - panel["point"]).abs() > 1e-9).all()))
    chk("panel_y_rule", bool(((panel["actual"].to_numpy() > panel["point"].to_numpy()).astype(int) == panel["y"].to_numpy().astype(int)).all()))
    chk("panel_stat_src_box", set(panel["stat_src"].unique()) == {"nba_box"})
    chk("panel_date_counts", panel["pt_date"].value_counts().sort_index().to_dict() ==
        {"2026-12-15": 106, "2026-12-16": 648, "2026-12-17": 158, "2026-12-18": 638,
         "2026-12-19": 210, "2026-12-20": 516, "2026-12-21": 520, "2026-12-22": 161,
         "2026-12-23": 775, "2026-12-25": 262, "2026-12-26": 400})

    # fold counts
    pre = panel[panel["pt_date"] <= "2026-12-18"]
    t1 = panel[(panel["pt_date"] >= "2026-12-19") & (panel["pt_date"] <= "2026-12-22")]
    t2 = panel[panel["pt_date"] >= "2026-12-23"]
    chk("fold_pre", len(pre) == 1550 and pre["gid"].nunique() == 30, (len(pre), pre["gid"].nunique()))
    chk("fold_t1", len(t1) == 1407 and t1["gid"].nunique() == 27, (len(t1), t1["gid"].nunique()))
    chk("fold_t2", len(t2) == 1437 and t2["gid"].nunique() == 28, (len(t2), t2["gid"].nunique()))

    # meta agreement
    chk("meta_rows", meta["rows_after_exclusions"] == 4394)
    chk("meta_games", meta["n_games"] == 85)
    chk("meta_exclusions", meta["rows_by_exclusion"] == {"dnp_or_empty_stats": 11, "player_absent": 1}, meta["rows_by_exclusion"])
    chk("meta_test_rows", meta["test_rows_total"] == 2844)
    chk("meta_disp_n", meta["look_test_counts"]["look1_disp_ge2"]["n"] == 2723)
    chk("meta_breadth_n", meta["look_test_counts"]["look2_breadth_all"]["n"] == 2844)
    chk("meta_drift_n", meta["look_test_counts"]["look3_drift_samepoint"]["n"] == 1760)
    chk("panel_disp_nonnull", int(panel["disp"].notna().sum()) == 4208, int(panel["disp"].notna().sum()))
    chk("panel_drift_nonnull", int(panel["prob_drift"].notna().sum()) == 2522, int(panel["prob_drift"].notna().sum()))

    # leakage guards
    for c in ("disp", "nbooks", "prob_drift", "line_move"):
        cc = float(panel[c].corr(panel["y"]))
        chk(f"corr_y_pooled_guard_{c}", abs(cc) < 0.25, cc)
        chk(f"corr_y_pooled_reported_{c}", abs(cc - r["factor_corr_with_y"][f"pooled:{c}"]) < 1e-12, cc)

    chk("preds_rows_total", len(preds) == 2723 + 2844 + 1760, len(preds))

    test_all = panel[panel["pt_date"] >= "2026-12-19"].reset_index(drop=True)
    for i, (look_name, factor) in enumerate(LOOKS):
        ex = EXPECT[look_name]
        x = r["looks"][look_name]
        chk(f"{look_name}_factor", ex["factor"] == factor and x["factor"] == factor)
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        test_panel = look_panel[look_panel["pt_date"] >= "2026-12-19"].reset_index(drop=True)
        chk(f"{look_name}_n", len(test_panel) == ex["n"] == x["n"], (len(test_panel), x["n"]))
        chk(f"{look_name}_games", test_panel["gid"].nunique() == ex["games"] == x["games"])
        chk(f"{look_name}_panel_rows", x["panel_rows"] == len(look_panel), (x["panel_rows"], len(look_panel)))
        sub = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_pred_rows", len(sub) == ex["n"], len(sub))
        chk(f"{look_name}_fold_counts",
            sub["fold"].value_counts().to_dict() == {1: ex["fold1"], 2: ex["fold2"]},
            sub["fold"].value_counts().to_dict())
        chk(f"{look_name}_y_match", np.array_equal(sub["y"].to_numpy(int), test_panel["y"].to_numpy(int)))
        chk(f"{look_name}_gid_match", np.array_equal(sub["gid"].astype(str).to_numpy(), test_panel["gid"].astype(str).to_numpy()))
        chk(f"{look_name}_p_raw_match",
            np.max(np.abs(sub["p_raw"].to_numpy(float) - test_panel["p_raw"].to_numpy(float))) < 1e-12)
        chk(f"{look_name}_factor_match",
            np.max(np.abs(sub[f"factor_{factor}"].to_numpy(float) - test_panel[factor].to_numpy(float))) < 1e-12)

        # independent refit
        tp = test_panel
        p_base = np.full(ex["n"], np.nan)
        p_chal = np.full(ex["n"], np.nan)
        maxg = 0.0
        for fid, tr_end, te_start, te_end in FOLDS:
            trm = (look_panel["pt_date"] <= tr_end).to_numpy()
            tem = ((tp["pt_date"] >= te_start) & (tp["pt_date"] <= te_end)).to_numpy()
            chk(f"{look_name}_f{fid}_tr_rows", int(trm.sum()) > 0 and int(tem.sum()) == (ex["fold1"] if fid == 1 else ex["fold2"]),
                (int(trm.sum()), int(tem.sum())))
            ytr = look_panel.loc[trm, "y"].to_numpy(float)
            xtr = look_panel.loc[trm, factor].to_numpy(float)
            mu = float(np.nanmean(xtr)); sd = float(np.nanstd(xtr, ddof=0))
            z_all = (look_panel[factor].to_numpy(float) - mu) / sd
            z_tr = z_all[trm]; z_te = z_all[look_panel["pt_date"].to_numpy() >= te_start][:int(tem.sum())] if False else None
            Xtr_b = design(look_panel.loc[trm])
            Xte_b = design(tp.loc[tem])
            b_b, g_b = fit_logistic(Xtr_b, ytr)
            maxg = max(maxg, g_b)
            p_base[tem] = sigmoid(Xte_b @ b_b)
            Xtr = np.column_stack([Xtr_b, z_tr])
            # test z: align by look_panel index
            te_idx = np.where((look_panel["pt_date"] >= te_start).to_numpy() & (look_panel["pt_date"] <= te_end).to_numpy())[0]
            chk(f"{look_name}_f{fid}_te_align", len(te_idx) == int(tem.sum()))
            Xte = np.column_stack([Xte_b, z_all[te_idx]])
            b_c, g_c = fit_logistic(Xtr, ytr)
            maxg = max(maxg, g_c)
            p_chal[tem] = sigmoid(Xte @ b_c)
        chk(f"{look_name}_reported_grad", maxg <= 1e-4, maxg)
        chk(f"{look_name}_base_repro", np.max(np.abs(p_base - sub["p_base"].to_numpy(float))) < 1e-9,
            float(np.max(np.abs(p_base - sub["p_base"].to_numpy(float)))))
        chk(f"{look_name}_chal_repro", np.max(np.abs(p_chal - sub["p_chal"].to_numpy(float))) < 1e-9,
            float(np.max(np.abs(p_chal - sub["p_chal"].to_numpy(float)))))
        yt = sub["y"].to_numpy(float)
        chk(f"{look_name}_brier_base", abs(brier(p_base, yt) - x["brier_base"]) < 1e-12)
        chk(f"{look_name}_brier_chal", abs(brier(p_chal, yt) - x["brier_chal"]) < 1e-12)
        db = (p_chal - yt) ** 2 - (p_base - yt) ** 2
        chk(f"{look_name}_dBrier", abs(float(np.mean(db)) - x["dBrier"]) < 1e-12)
        dl = (-(yt * np.log(np.clip(p_chal, 1e-12, 1 - 1e-12)) + (1 - yt) * np.log(np.clip(1 - p_chal, 1e-12, 1 - 1e-12)))
              + (yt * np.log(np.clip(p_base, 1e-12, 1 - 1e-12)) + (1 - yt) * np.log(np.clip(1 - p_base, 1e-12, 1 - 1e-12))))
        chk(f"{look_name}_dLogLoss", abs(float(np.mean(dl)) - x["dLogLoss"]) < 1e-12)
        rng = np.random.default_rng(SEED + i + 1)
        lo, hi, pv = cluster_boot(db, sub["gid"].astype(str).to_numpy(), rng)
        chk(f"{look_name}_ci_lo", abs(lo - x["dBrier_ci"][0]) < 1e-12, (lo, x["dBrier_ci"][0]))
        chk(f"{look_name}_ci_hi", abs(hi - x["dBrier_ci"][1]) < 1e-12, (hi, x["dBrier_ci"][1]))
        chk(f"{look_name}_raw_p", abs(pv - x["dBrier_raw_p"]) < 1e-12, (pv, x["dBrier_raw_p"]))
        lo2, hi2, pv2 = cluster_boot(dl, sub["gid"].astype(str).to_numpy(), rng)
        chk(f"{look_name}_ll_ci_lo", abs(lo2 - x["dLogLoss_ci"][0]) < 1e-12)
        chk(f"{look_name}_ll_ci_hi", abs(hi2 - x["dLogLoss_ci"][1]) < 1e-12)
        chk(f"{look_name}_ll_raw_p", abs(pv2 - x["dLogLoss_raw_p"]) < 1e-12)
        # folds & markets reported
        for fid in (1, 2):
            m = sub["fold"].to_numpy() == fid
            chk(f"{look_name}_fold{fid}_reported", abs(x["by_fold"][str(fid)]["dBrier"] - float(np.mean(db[m]))) < 1e-12)
            chk(f"{look_name}_fold{fid}_n", x["by_fold"][str(fid)]["n"] == int(m.sum()))
        for mk, v in x["by_market"].items():
            m = sub["market"].to_numpy() == mk
            chk(f"{look_name}_mkt_{mk}_n", v["n"] == int(m.sum()))
            chk(f"{look_name}_mkt_{mk}_dBrier", abs(v["dBrier"] - float(np.mean(db[m]))) < 1e-12)
        chk(f"{look_name}_same_sign_flag",
            x["both_folds_same_sign"] == bool(x["by_fold"]["1"]["dBrier"] * x["by_fold"]["2"]["dBrier"] > 0))
        dt = x["descriptive_terciles"]
        chk(f"{look_name}_terc_n_total", sum(v["n"] for v in dt["terciles"].values()) == ex["n"])

    looks = r["looks"]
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
        exp_shape = bool((x["dBrier_ci"][1] < 0 or x["dBrier_ci"][0] > 0)
                         and holm[n] < 0.05 and x["both_folds_same_sign"] and x["dBrier"] < 0)
        chk(f"shape_{n}", exp_shape == x["meets_shape_criterion"], x["meets_shape_criterion"])
        chk(f"ci_guard_{n}", x["ci_guard_adjusted"] is False)
        chk(f"ci_contains_effect_{n}", x["dBrier_ci"][0] < x["dBrier"] < x["dBrier_ci"][1])
    chk("no_shape_met", any(x["meets_shape_criterion"] for x in looks.values()) is False)
    chk("all_holm_ge_005", all(holm[n] >= 0.05 for n in names))

    # ledger rows
    if CLOUD:
        rows = [json.loads(L) for L in (IN / "ledger_rows_578.json").read_text().splitlines() if L.strip()]
    else:
        sys.path.insert(0, str(ROOT.parent))
        import look_ledger
        rows = [json.loads(L) for L in (ROOT.parent / "LOOK_LEDGER.jsonl").read_text().splitlines()
                if L.strip() and json.loads(L)["sample_id"] == SAMPLE_ID]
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
            chk(f"ledger_n_{look_name}", rw["n"] == x["n"] == EXPECT[look_name]["n"])
            chk(f"ledger_round_{look_name}", rw["round"] == "578")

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
