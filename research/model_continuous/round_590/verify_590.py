#!/usr/bin/env python3
"""Independent verification for round 590 (fresh multi-season 2024-2025
NBA/NFL/NHL alternate_totals close-ladder walk-forward on the
odds_api_historical source). Re-derives panel counts, factor rules, folds,
baseline/challenger fits and predictions, Brier/log-loss arithmetic,
event-cluster bootstrap CI/raw-p, Holm adjustment, shape flags, ledger rows
and leakage guards from the saved panel + result + predictions.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else Path(".")
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else Path(".")
SAMPLE_ID = "oa_hist_alt_totals_microstructure_multi_season_wf_2024_2026"
SEED = 20261295
B_BOOT = 2000
LOOKS = [
    ("look1_tail_curvature", "logit_sq"),
    ("look2_cross_book_dispersion", "disp"),
    ("look3_ladder_vig_level", "overround_mean"),
]
EXPECT_N = {
    "look1_tail_curvature": 141319,
    "look2_cross_book_dispersion": 100950,
    "look3_ladder_vig_level": 141319,
}
EXPECT_PANEL = {
    "look1_tail_curvature": 277033,
    "look2_cross_book_dispersion": 191175,
    "look3_ladder_vig_level": 277033,
}
checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})


def _find(name):
    if (IN / name).exists():
        return IN / name
    for base in (IN, Path("."), Path("/home/node/agent37-job")):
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


def design(d, z_rung):
    L = logit(d["p_raw"].to_numpy(float))
    nfl = (d["sport"].astype(str).to_numpy() == "nfl").astype(float)
    nhl = (d["sport"].astype(str).to_numpy() == "nhl").astype(float)
    return np.column_stack([np.ones(len(d)), L, z_rung, nfl, nhl])


def main():
    r = json.loads(_find("result.json").read_text())
    meta = json.loads(_find("extract_meta.json").read_text())
    def _find_any(*names):
        for nm in names:
            try:
                return _find(nm)
            except FileNotFoundError:
                continue
        raise FileNotFoundError(names[0])
    panel = pd.read_csv(_find_any("alt_totals_panel_590.csv.gz", "alt_totals_panel_590.csv"))
    preds = pd.read_csv(_find_any("test_preds_590.csv.gz", "test_preds.csv.gz", "test_preds.csv"))
    panel["event_id"] = panel["event_id"].astype(str)
    panel["gid"] = panel["gid"].astype(str)
    panel["pt_date"] = panel["pt_date"].astype(str)
    panel["sport"] = panel["sport"].astype(str)
    panel["cluster"] = panel["sport"] + ":" + panel["gid"]
    preds["gid"] = preds["gid"].astype(str)
    preds["look"] = preds["look"].astype(str)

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
    chk("panel_rows", len(panel) == 277033, len(panel))
    chk("panel_events", panel.groupby(["sport", "event_id"]).ngroups == 5627)
    chk("panel_unique_keys", int(panel.duplicated(["sport", "event_id", "rung"]).sum()) == 0)
    chk("panel_y_binary", set(np.unique(panel["y"].astype(int))) == {0, 1})
    chk("panel_p_range", bool(((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()))
    chk("panel_y_ones", int(panel["y"].sum()) == 137042, int(panel["y"].sum()))
    tot = panel["hs"].to_numpy(float) + panel["as_"].to_numpy(float)
    chk("panel_y_rule", np.array_equal((tot > panel["rung"].to_numpy(float)).astype(int),
                                       panel["y"].to_numpy(int)))
    chk("panel_no_pushes", bool((tot != panel["rung"].to_numpy(float)).all()))
    chk("panel_date_range", str(panel["pt_date"].min()) == "2024-09-05" and
        str(panel["pt_date"].max()) == "2026-04-16", (panel["pt_date"].min(), panel["pt_date"].max()))
    chk("panel_window", bool(((panel["pt_date"] >= "2024-09-01") & (panel["pt_date"] < "2026-09-01")).all()))
    chk("panel_rows_by_sport", panel["sport"].value_counts().to_dict() ==
        {"nba": 192721, "nfl": 51739, "nhl": 32573}, panel["sport"].value_counts().to_dict())
    chk("panel_events_by_sport", panel.groupby("sport")["event_id"].nunique().to_dict() ==
        {"nba": 2433, "nfl": 570, "nhl": 2624})
    chk("panel_logit_sq_rule", np.max(np.abs(
        logit(panel["p_raw"].to_numpy(float)) ** 2 - panel["logit_sq"].to_numpy(float))) < 1e-12)
    chk("panel_disp_missing_rule", bool(((panel["nbooks"] >= 2) == panel["disp"].notna()).all()),
        int(((panel["nbooks"] >= 2) != panel["disp"].notna()).sum()))

    # meta agreement
    chk("meta_pre_rows", meta["pre_rows"] == 299536)
    chk("meta_rows_by_sport", meta["rows_by_sport"] == {"nba": 192721, "nfl": 51739, "nhl": 32573})
    chk("meta_events_by_sport", meta["events_by_sport"] == {"nba": 2433, "nfl": 570, "nhl": 2624})
    chk("meta_push_total", meta["push_rows_total"] == 3403)
    chk("meta_push_sport", meta["push_rows_by_sport"] == {"nba": 1370, "nfl": 481, "nhl": 1552})
    chk("meta_outcome_match", meta["outcome_match"]["nba"]["matched"] == 2433 and
        meta["outcome_match"]["nba"]["unmatched"] == 210 and
        meta["outcome_match"]["nfl"]["matched"] == 570 and meta["outcome_match"]["nfl"]["unmatched"] == 0 and
        meta["outcome_match"]["nhl"]["matched"] == 2624 and meta["outcome_match"]["nhl"]["unmatched"] == 168)
    chk("meta_panel_rows", meta["panel_rows"] == 277033 and meta["panel_events"] == 5627)
    chk("meta_y_ones", meta["y_ones"] == 137042)
    chk("meta_y_mean", abs(meta["y_mean"] - float(panel["y"].mean())) < 1e-12)
    chk("meta_folds", meta["folds"] == {
        "train1": {"rows": 135714, "events": 2818},
        "test1": {"rows": 70049, "events": 1365},
        "train2": {"rows": 205763, "events": 4183},
        "test2": {"rows": 71270, "events": 1444}}, meta["folds"])
    chk("meta_nonmissing", meta["nonmissing"] == {"disp": 191175, "disp_test": 100950,
                                                  "ladder_curv": 255167}, meta["nonmissing"])

    # fold counts directly from panel
    tr1 = panel[panel["pt_date"] < "2025-09-01"]
    t1 = panel[(panel["pt_date"] >= "2025-09-01") & (panel["pt_date"] <= "2025-12-31")]
    tr2 = panel[panel["pt_date"] < "2026-01-01"]
    t2 = panel[(panel["pt_date"] >= "2026-01-01") & (panel["pt_date"] < "2026-09-01")]
    chk("fold_train1", len(tr1) == 135714 and tr1["event_id"].nunique() == 2818,
        (len(tr1), tr1["event_id"].nunique()))
    chk("fold_test1", len(t1) == 70049 and t1["event_id"].nunique() == 1365,
        (len(t1), t1["event_id"].nunique()))
    chk("fold_train2", len(tr2) == 205763 and tr2["event_id"].nunique() == 4183)
    chk("fold_test2", len(t2) == 71270 and t2["event_id"].nunique() == 1444)
    chk("fold_pooled_test", len(t1) + len(t2) == 141319)

    # leakage guards from panel
    for c in ("logit_sq", "disp", "overround_mean"):
        sub = panel[panel[c].notna()]
        cc = float(sub[c].corr(sub["y"]))
        chk(f"corr_y_reported_meta_{c}", abs(cc - meta["leakage_guard_corr_y"][f"pooled:{c}"]) < 1e-9,
            (cc, meta["leakage_guard_corr_y"][f"pooled:{c}"]))
        chk(f"corr_y_guard_{c}", abs(cc) < 0.25, cc)
        chk(f"corr_y_reported_res_{c}", abs(cc - r["factor_corr_with_y"][f"pooled:{c}"]) < 1e-9)
        for sp in ("nba", "nfl", "nhl"):
            s2 = sub[sub["sport"] == sp]
            cc2 = float(s2[c].corr(s2["y"]))
            chk(f"corr_y_guard_{sp}_{c}", abs(cc2) < 0.25, cc2)
            chk(f"corr_y_reported_res_{sp}_{c}", abs(cc2 - r["factor_corr_with_y"][f"{sp}:{c}"]) < 1e-9)

    chk("preds_rows_total", len(preds) == TOTAL, len(preds))

    for i, (look_name, factor) in enumerate(LOOKS):
        x = r["looks"][look_name]
        chk(f"{look_name}_factor", x["factor"] == factor)
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        chk(f"{look_name}_panel_rows", x["panel_rows"] == EXPECT_PANEL[look_name] == len(look_panel),
            (x["panel_rows"], EXPECT_PANEL[look_name], len(look_panel)))
        tp = look_panel[(look_panel["pt_date"] >= "2025-09-01") & (look_panel["pt_date"] < "2026-09-01")].reset_index(drop=True)
        chk(f"{look_name}_n", len(tp) == EXPECT_N[look_name] == x["n"], (len(tp), x["n"]))
        chk(f"{look_name}_games", tp["cluster"].nunique() == x["games"],
            (tp["cluster"].nunique(), x["games"]))
        sub = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_preds_rows", len(sub) == EXPECT_N[look_name], len(sub))
        chk(f"{look_name}_preds_gid_align", np.array_equal(sub["gid"].to_numpy(), tp["cluster"].to_numpy()))
        chk(f"{look_name}_preds_y_align", np.array_equal(sub["y"].to_numpy(int), tp["y"].to_numpy(int)))
        chk(f"{look_name}_preds_factor_align",
            np.max(np.abs(sub[f"factor_{factor}"].to_numpy(float) - tp[factor].to_numpy(float))) < 1e-12)

        p_base = np.full(len(tp), np.nan)
        p_chal = np.full(len(tp), np.nan)
        maxg = 0.0
        folds = [
            (1, "lt1", "t1"),
            (2, "lt2", "t2"),
        ]
        for fid, trk, tek in folds:
            if trk == "lt1":
                trm = (look_panel["pt_date"] < "2025-09-01").to_numpy()
                te_m_tp = ((tp["pt_date"] >= "2025-09-01") & (tp["pt_date"] <= "2025-12-31")).to_numpy()
            else:
                trm = (look_panel["pt_date"] < "2026-01-01").to_numpy()
                te_m_tp = ((tp["pt_date"] >= "2026-01-01") & (tp["pt_date"] < "2026-09-01")).to_numpy()
            x_all = look_panel[factor].to_numpy(float)
            mu = float(np.mean(x_all[trm]))
            sd = float(np.std(x_all[trm], ddof=0))
            assert sd > 0
            z_tr = (x_all[trm] - mu) / sd
            z_te = (tp.loc[te_m_tp, factor].to_numpy(float) - mu) / sd
            rung_tr = look_panel.loc[trm, "rung"].to_numpy(float)
            rmu = float(rung_tr.mean()); rsd = float(rung_tr.std(ddof=0))
            zr_tr = (look_panel.loc[trm, "rung"].to_numpy(float) - rmu) / rsd
            zr_all_tr = (look_panel.loc[trm, "rung"].to_numpy(float) - rmu) / rsd
            # z_rung for test rows uses the same training mu/sd, built on tp
            zr_te = (tp.loc[te_m_tp, "rung"].to_numpy(float) - rmu) / rsd
            Xtr_b = design(look_panel.loc[trm], zr_all_tr)
            Xte_b = design(tp.loc[te_m_tp], zr_te)
            ytr_b = look_panel.loc[trm, "y"].to_numpy(float)
            b_b, g_b = fit_logistic(Xtr_b, ytr_b)
            maxg = max(maxg, g_b)
            p_base[te_m_tp] = sigmoid(Xte_b @ b_b)
            Xtr = np.column_stack([Xtr_b, z_tr])
            Xte = np.column_stack([Xte_b, z_te])
            b_c, g_c = fit_logistic(Xtr, ytr_b)
            maxg = max(maxg, g_c)
            p_chal[te_m_tp] = sigmoid(Xte @ b_c)
            lc = x["look_coefs"][fid - 1]
            bc = x["baseline_coefs"][fid - 1]
            chk(f"{look_name}_f{fid}_train_n", lc["n_train"] == int(trm.sum()),
                (lc["n_train"], int(trm.sum())))
            chk(f"{look_name}_f{fid}_factor_mu", abs(lc["factor_mu_train"] - mu) < 1e-12)
            chk(f"{look_name}_f{fid}_factor_sd", abs(lc["factor_sd_train"] - sd) < 1e-12)
            chk(f"{look_name}_f{fid}_rung_mu", abs(lc["rung_mu_train"] - rmu) < 1e-12)
            chk(f"{look_name}_f{fid}_rung_sd", abs(lc["rung_sd_train"] - rsd) < 1e-12)
            chk(f"{look_name}_f{fid}_base_rung_mu", abs(bc["rung_mu_train"] - rmu) < 1e-12)
            chk(f"{look_name}_f{fid}_coef_const", abs(lc["coef"]["const"] - b_c[0]) < 1e-8)
            chk(f"{look_name}_f{fid}_coef_factor", abs(lc["coef"][f"z_{factor}"] - b_c[5]) < 1e-8)
            chk(f"{look_name}_f{fid}_base_coef_nfl", abs(bc["coef"]["is_nfl"] - b_b[3]) < 1e-8)
            chk(f"{look_name}_f{fid}_base_coef_nhl", abs(bc["coef"]["is_nhl"] - b_b[4]) < 1e-8)
        chk(f"{look_name}_reported_grad", maxg <= 1e-4, maxg)
        chk(f"{look_name}_base_repro", np.max(np.abs(p_base - sub["p_base"].to_numpy(float))) < 1e-9)
        chk(f"{look_name}_chal_repro", np.max(np.abs(p_chal - sub["p_chal"].to_numpy(float))) < 1e-9)
        yt = sub["y"].to_numpy(float)
        chk(f"{look_name}_brier_base", abs(brier(p_base, yt) - x["brier_base"]) < 1e-12)
        chk(f"{look_name}_brier_chal", abs(brier(p_chal, yt) - x["brier_chal"]) < 1e-12)
        chk(f"{look_name}_brier_p_raw", abs(brier(sub["p_raw"].to_numpy(float), yt) - x["brier_p_raw"]) < 1e-12)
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
        fold_te = sub["fold"].to_numpy(int)
        for fid in (1, 2):
            m = fold_te == fid
            chk(f"{look_name}_f{fid}_n", x["by_fold"][str(fid)]["n"] == int(m.sum()))
            chk(f"{look_name}_f{fid}_games", x["by_fold"][str(fid)]["n_games"] == int(sub.loc[m, "gid"].nunique()))
            chk(f"{look_name}_f{fid}_dBrier", abs(x["by_fold"][str(fid)]["dBrier"] - float(np.mean(db[m]))) < 1e-12)
        for sp in ("nba", "nfl", "nhl"):
            m = sub["sport"].astype(str).to_numpy() == sp
            chk(f"{look_name}_sport_{sp}_n", x["by_sport"][sp]["n"] == int(m.sum()))
            chk(f"{look_name}_sport_{sp}_dBrier", abs(x["by_sport"][sp]["dBrier"] - float(np.mean(db[m]))) < 1e-12)
        chk(f"{look_name}_same_sign_flag",
            x["both_folds_same_sign"] == bool(x["by_fold"]["1"]["dBrier"] * x["by_fold"]["2"]["dBrier"] > 0))
        dt = x["descriptive_terciles"]
        chk(f"{look_name}_terc_n_total", sum(v["n"] for v in dt["terciles"].values()) == x["n"])
        chk(f"{look_name}_fits_ok", x["fits_ok"] is True)
        chk(f"{look_name}_grad_reported", x["max_abs_grad"] <= 1e-4, x["max_abs_grad"])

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
        exp_shape = bool(x["dBrier"] < 0 and x["dBrier_ci"][1] < 0 and
                         holm[n] < 0.05 and x["both_folds_same_sign"])
        chk(f"shape_{n}", exp_shape == x["meets_shape_criterion"], x["meets_shape_criterion"])
        chk(f"ci_guard_{n}", x["ci_guard_adjusted"] is False)
        chk(f"ci_contains_effect_{n}", x["dBrier_ci"][0] < x["dBrier"] < x["dBrier_ci"][1])
    chk("shape_count_consistent",
        r["n_shape_met"] == sum(1 for x in looks.values() if x["meets_shape_criterion"]))

    rows = [json.loads(L) for L in (IN / "ledger_rows_590.json").read_text().splitlines() if L.strip()]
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
            chk(f"ledger_round_{look_name}", rw["round"] == "590")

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
