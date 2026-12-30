#!/usr/bin/env python3
"""Independent verification for round 594 (fresh NCAAB alternate_totals
close-ladder walk-forward on odds_api_historical, Nov-Dec 2024 window).
Re-derives panel counts, factor rules, folds, baseline/challenger fits and
predictions, Brier/log-loss arithmetic, event-cluster bootstrap CI/raw-p, Holm
adjustment, shape flags, ledger rows and leakage guards from the saved panel +
result + predictions.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else Path(".")
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else Path(".")
SAMPLE_ID = "oa_hist_ncaab_alt_totals_microstructure_wf_novdec2024"
SEED = 20261304
B_BOOT = 2000
LOOKS = [
    ("look1_tail_curvature", "logit_sq"),
    ("look2_cross_book_dispersion", "disp"),
    ("look3_ladder_vig_level", "overround_mean"),
]
EXPECT_N = {
    "look1_tail_curvature": 36359,
    "look2_cross_book_dispersion": 12258,
    "look3_ladder_vig_level": 36359,
}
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


def main():
    r = json.loads(_find("result.json").read_text())
    meta = json.loads(_find("extract_594_meta.json").read_text())
    panel = pd.read_csv(_find("panel_594.csv.gz"),
                        dtype={"event_id": str, "gid": str, "pt_date": str})
    preds = pd.read_csv(_find("test_preds_594.csv.gz"),
                        dtype={"gid": str, "look": str, "pt_date": str})
    panel["logit_sq"] = logit(panel["p_raw"].to_numpy(float)) ** 2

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
    chk("panel_rows", len(panel) == 99246, len(panel))
    chk("panel_events", panel["event_id"].nunique() == 2027, panel["event_id"].nunique())
    chk("panel_games", panel["gid"].nunique() == 2026, panel["gid"].nunique())
    chk("panel_unique_keys", int(panel.duplicated(["event_id", "rung"]).sum()) == 0)
    chk("panel_y_binary", set(np.unique(panel["y"].astype(int))) == {0, 1})
    chk("panel_p_range", bool(((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()))
    chk("panel_y_ones", int(panel["y"].sum()) == 48542, int(panel["y"].sum()))
    tot = panel["hs"].to_numpy(float) + panel["as_"].to_numpy(float)
    chk("panel_y_rule", np.array_equal((tot > panel["rung"].to_numpy(float)).astype(int),
                                       panel["y"].to_numpy(int)))
    chk("panel_no_pushes", bool((tot != panel["rung"].to_numpy(float)).all()))
    chk("panel_date_range", str(panel["pt_date"].min()) == "2024-11-04" and
        str(panel["pt_date"].max()) == "2024-12-28",
        (panel["pt_date"].min(), panel["pt_date"].max()))
    chk("panel_window", bool(((panel["pt_date"] >= "2024-09-01") &
                              (panel["pt_date"] < "2026-09-01")).all()))
    chk("panel_logit_sq_rule", np.max(np.abs(
        logit(panel["p_raw"].to_numpy(float)) ** 2 - panel["logit_sq"].to_numpy(float))) < 1e-12)
    chk("panel_disp_missing_rule", bool(((panel["nbooks"] >= 2) == panel["disp"].notna()).all()),
        int(((panel["nbooks"] >= 2) != panel["disp"].notna()).sum()))
    chk("preds_total_rows", len(preds) == TOTAL, len(preds))
    chk("preds_look_rows", preds["look"].value_counts().to_dict() == EXPECT_N,
        preds["look"].value_counts().to_dict())

    # meta agreement
    chk("meta_pre_rows", meta["pre_rows"] == 99832, meta["pre_rows"])
    chk("meta_push_total", meta["push_rows_total"] == 554, meta["push_rows_total"])
    chk("meta_panel_rows", meta["panel_rows"] == 99246)
    chk("meta_panel_events", meta["panel_events"] == 2027)
    chk("meta_matched_events", meta["matched_events"] == 2027)
    chk("meta_unmatched_events", meta["unmatched_events"] == 2)
    chk("meta_ambiguous_events", meta["ambiguous_events"] == 0)
    chk("meta_y_ones", meta["y_ones"] == 48542)
    chk("meta_y_mean", abs(meta["y_mean"] - float(panel["y"].mean())) < 1e-12)
    chk("meta_folds", meta["folds"] == {
        "train1": {"rows": 62887, "events": 1228},
        "test1": {"rows": 24023, "events": 498},
        "train2": {"rows": 86910, "events": 1726},
        "test2": {"rows": 12336, "events": 301}}, meta["folds"])
    chk("meta_nonmissing", meta["nonmissing"] == {"disp": 39075, "disp_test": 12258},
        meta["nonmissing"])
    sv = meta["settlement_validation"]
    chk("meta_settlement_mismatches_zero",
        sum(v["mismatches"] for v in sv.values()) == 0,
        {k: v["mismatches"] for k, v in sv.items()})
    chk("meta_settlement_agree",
        sum(v["agree_y"] for v in sv.values()) == 1482 and
        sum(v["agree_stat_value"] for v in sv.values()) == 1482,
        {k: (v["agree_y"], v["agree_stat_value"]) for k, v in sv.items()})

    # fold counts directly from panel
    tr1 = panel[panel["pt_date"] < "2024-12-01"]
    t1 = panel[(panel["pt_date"] >= "2024-12-01") & (panel["pt_date"] <= "2024-12-15")]
    tr2 = panel[panel["pt_date"] < "2024-12-16"]
    t2 = panel[(panel["pt_date"] >= "2024-12-16") & (panel["pt_date"] <= "2024-12-31")]
    chk("panel_fold_train1", len(tr1) == 62887 and tr1["event_id"].nunique() == 1228)
    chk("panel_fold_test1", len(t1) == 24023 and t1["event_id"].nunique() == 498)
    chk("panel_fold_train2", len(tr2) == 86910 and tr2["event_id"].nunique() == 1726)
    chk("panel_fold_test2", len(t2) == 12336 and t2["event_id"].nunique() == 301)
    chk("panel_fold_no_leak", len(t1) + len(t2) == 36359)

    # leakage guard
    for c in ("logit_sq", "disp", "overround_mean"):
        s = panel[panel[c].notna()]
        cc = float(s[c].corr(s["y"]))
        chk(f"leakage_{c}_corr", abs(cc) < 0.25, cc)
        chk(f"result_corr_{c}", abs(r["factor_corr_with_y"][f"pooled:{c}"] - cc) < 1e-12)

    # per-look checks
    looks = r["looks"]
    for i, (look_name, factor) in enumerate(LOOKS):
        x = looks[look_name]
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        chk(f"{look_name}_factor", x["factor"] == factor)
        chk(f"{look_name}_panel_rows", x["panel_rows"] == len(look_panel),
            (x["panel_rows"], len(look_panel)))
        chk(f"{look_name}_panel_games",
            x["panel_games"] == int(look_panel["gid"].nunique()),
            (x["panel_games"], int(look_panel["gid"].nunique())))
        tp = look_panel[(look_panel["pt_date"] >= "2024-12-01") &
                        (look_panel["pt_date"] <= "2024-12-31")].reset_index(drop=True)
        chk(f"{look_name}_n", len(tp) == EXPECT_N[look_name] == x["n"], (len(tp), x["n"]))
        chk(f"{look_name}_games", tp["gid"].nunique() == x["games"],
            (tp["gid"].nunique(), x["games"]))
        pr = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_preds_rows", len(pr) == EXPECT_N[look_name], len(pr))
        tp2 = tp.sort_values(["gid", "pt_date", "rung"]).reset_index(drop=True)
        pr2 = pr.sort_values(["gid", "pt_date", "rung"]).reset_index(drop=True)
        keys_ok = bool((tp2["gid"].to_numpy() == pr2["gid"].to_numpy()).all() and
                       (tp2["pt_date"].to_numpy() == pr2["pt_date"].to_numpy()).all() and
                       np.array_equal(tp2["rung"].to_numpy(float), pr2["rung"].to_numpy(float)))
        chk(f"{look_name}_preds_aligned", keys_ok)
        if not keys_ok:
            continue
        chk(f"{look_name}_preds_y_align",
            np.array_equal(tp2["y"].to_numpy(int), pr2["y"].to_numpy(int)))
        chk(f"{look_name}_preds_factor",
            np.max(np.abs(tp2[factor].to_numpy(float) - pr2[f"factor_{factor}"].to_numpy(float))) < 1e-12)

        x_all = look_panel[factor].to_numpy(float)
        y_all = look_panel["y"].to_numpy(float)
        pt_all = look_panel["pt_date"].to_numpy()
        p_raw_all = look_panel["p_raw"].to_numpy(float)
        p_base = np.full(len(look_panel), np.nan)
        p_chal = np.full(len(look_panel), np.nan)
        my_fold = np.zeros(len(look_panel), dtype=int)
        folds = [
            (1, pt_all < "2024-12-01",
             (pt_all >= "2024-12-01") & (pt_all <= "2024-12-15")),
            (2, pt_all < "2024-12-16",
             (pt_all >= "2024-12-16") & (pt_all <= "2024-12-31")),
        ]
        for fold_id, trm, tem in folds:
            trm = np.asarray(trm, dtype=bool)
            tem = np.asarray(tem, dtype=bool)
            my_fold[tem] = fold_id
            mu = float(np.nanmean(x_all[trm]))
            sd = float(np.nanstd(x_all[trm], ddof=0))
            z = (x_all - mu) / sd
            rung_tr = look_panel.loc[trm, "rung"].to_numpy(float)
            rmu = float(rung_tr.mean())
            rsd = float(rung_tr.std(ddof=0))
            zr = (look_panel["rung"].to_numpy(float) - rmu) / rsd
            Xb_tr = np.column_stack([np.ones(int(trm.sum())), logit(p_raw_all[trm]), zr[trm]])
            Xb_te = np.column_stack([np.ones(int(tem.sum())), logit(p_raw_all[tem]), zr[tem]])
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
            chk(f"{look_name}_f{fold_id}_coef_base",
                max(abs(bb[0] - bc_rep["coef"]["const"]),
                    abs(bb[1] - bc_rep["coef"]["logit_p"]),
                    abs(bb[2] - bc_rep["coef"]["z_rung"])) < 1e-8)
            chk(f"{look_name}_f{fold_id}_coef_chal",
                max(abs(bc[0] - lc_rep["coef"]["const"]),
                    abs(bc[1] - lc_rep["coef"]["logit_p"]),
                    abs(bc[2] - lc_rep["coef"]["z_rung"]),
                    abs(bc[3] - lc_rep["coef"][f"z_{factor}"])) < 1e-8)
            chk(f"{look_name}_f{fold_id}_factor_mu", abs(lc_rep["factor_mu_train"] - mu) < 1e-12)
            chk(f"{look_name}_f{fold_id}_factor_sd", abs(lc_rep["factor_sd_train"] - sd) < 1e-12)
            chk(f"{look_name}_f{fold_id}_rung_mu", abs(lc_rep["rung_mu_train"] - rmu) < 1e-12)
            chk(f"{look_name}_f{fold_id}_rung_sd", abs(lc_rep["rung_sd_train"] - rsd) < 1e-12)

        dfp = look_panel.copy()
        dfp["p_base_ind"] = p_base
        dfp["p_chal_ind"] = p_chal
        dfp["fold_ind"] = my_fold
        dft = dfp[(dfp["pt_date"] >= "2024-12-01") &
                  (dfp["pt_date"] <= "2024-12-31")].sort_values(
            ["gid", "pt_date", "rung"]).reset_index(drop=True)
        pb = dft["p_base_ind"].to_numpy(float)
        pc = dft["p_chal_ind"].to_numpy(float)
        y_te = dft["y"].to_numpy(float)
        g_te = dft["gid"].to_numpy()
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
        chk(f"{look_name}_brier_praw",
            abs(x["brier_p_raw"] - brier(dft["p_raw"].to_numpy(float), y_te)) < 1e-12)
        chk(f"{look_name}_dBrier", abs(x["dBrier"] - float(np.mean(db))) < 1e-15)
        chk(f"{look_name}_ll_base", abs(x["ll_base"] - logloss(pb, y_te)) < 1e-12)
        chk(f"{look_name}_ll_chal", abs(x["ll_chal"] - logloss(pc, y_te)) < 1e-12)
        chk(f"{look_name}_dLogLoss", abs(x["dLogLoss"] - float(np.mean(dl))) < 1e-15)
        chk(f"{look_name}_hit", abs(x["hit_over"] - float(np.mean(y_te))) < 1e-12)
        chk(f"{look_name}_mean_praw",
            abs(x["mean_p_raw"] - float(np.mean(dft["p_raw"].to_numpy(float)))) < 1e-12)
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

    # Holm and shape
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

    rows = [json.loads(L) for L in _find("ledger_rows_594.json").read_text().splitlines()
            if L.strip()]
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
            chk(f"ledger_round_{look_name}", rw["round"] == "594")
            chk(f"ledger_ci_{look_name}", rw["ci"][0] < rw["effect"] < rw["ci"][1])

    n_pass = sum(c["pass"] for c in checks)
    summary = {"checks_total": len(checks), "checks_pass": int(n_pass),
               "checks_fail": int(len(checks) - n_pass),
               "failed": [c for c in checks if not c["pass"]]}
    (OUT / "verification.json").write_text(
        json.dumps({"summary": summary, "checks": checks}, indent=2))
    print(json.dumps(summary, indent=2))
    assert n_pass == len(checks), "verification failed"
    print(f"ALL {len(checks)} VERIFICATION CHECKS PASS")


if __name__ == "__main__":
    main()
