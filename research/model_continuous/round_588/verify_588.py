#!/usr/bin/env python3
"""Independent verification for round 588 (powered multi-season NFL key-number
3/7 alternate-spread ladder walk-forward on the fresh odds_api_historical
close_alts source; SCH-P06 follow-up). Re-derives panel counts, key-number
factor rules, folds, baseline/challenger fits and predictions, Brier/log-loss
arithmetic, event-cluster bootstrap CI/raw-p, Holm adjustment, shape flags,
ledger rows and leakage guards from the saved panel and test predictions."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else Path(".")
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else Path(".")
KEYS = (3.0, -3.0, 7.0, -7.0)


def _find(name):
    if (IN / name).exists():
        return IN / name
    for base in (IN, Path("."), Path("/home/node/agent37-job")):
        hits = list(base.rglob(name))
        if hits:
            return hits[0]
    raise FileNotFoundError(name)


SAMPLE_ID = "oa_hist_nfl_keynum_altspreads_multi_season_wf_2024_2025"
SEED = 20261288
B_BOOT = 2000
LOOKS = [
    ("look1_keynum_inclusion_signed", "key_inclusion"),
    ("look2_keynum_exact_rung", "key_exact_rung"),
    ("look3_keynum_implied_mass_signed", "key_implied_mass_signed"),
]
EXPECT = {
    "look1_keynum_inclusion_signed": dict(factor="key_inclusion", n=2279, games=285, panel_rows=4556),
    "look2_keynum_exact_rung": dict(factor="key_exact_rung", n=25326, games=285, panel_rows=48784),
    "look3_keynum_implied_mass_signed": dict(factor="key_implied_mass_signed", n=2278, games=285, panel_rows=4554),
}
FOLDS = [
    (1, "2025-02-28", "2025-09-01", "2025-11-15"),
    (2, "2025-11-15", "2025-11-16", "2026-02-09"),
]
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
    return np.column_stack([np.ones(len(d)), logit(d["p_raw"].to_numpy(float)),
                            d["rung"].to_numpy(float)])


def expected_key_sign(rung):
    s = np.zeros(len(rung), dtype=int)
    kv = np.full(len(rung), np.nan)
    for m in KEYS:
        rp = -m + 0.5
        rm = -m - 0.5
        a = np.isclose(rung, rp, atol=1e-9)
        b = np.isclose(rung, rm, atol=1e-9)
        s[a] = 1
        kv[a] = m
        s[b] = -1
        kv[b] = m
    return s, kv


def main():
    r = json.loads(_find("result.json").read_text())
    meta = json.loads(_find("extract_meta.json").read_text())
    panel = pd.read_csv(_find("nfl_keynum_altspread_panel_588.csv"))
    preds = pd.read_csv(_find("test_preds.csv"))
    panel["event_id"] = panel["event_id"].astype(str)
    panel["gid"] = panel["gid"].astype(str)
    panel["pt_date"] = panel["pt_date"].astype(str)
    preds["gid"] = preds["gid"].astype(str)
    preds["look"] = preds["look"].astype(str)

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
    TOTAL = 2279 + 25326 + 2278
    chk("test_rows_total", r["test_rows_total_across_looks"] == TOTAL, r["test_rows_total_across_looks"])
    chk("counts_rows_match", r["counts"]["exposed_bookmaker_close_proxy_rows"] == TOTAL)

    # panel integrity
    chk("panel_rows", len(panel) == 48784, len(panel))
    chk("panel_events", panel["event_id"].nunique() == 570, panel["event_id"].nunique())
    chk("panel_gids", panel["gid"].nunique() == 570)
    chk("panel_unique_keys", int(panel.duplicated(["event_id", "rung"]).sum()) == 0)
    chk("panel_gid_single_date", bool((panel.groupby("gid")["pt_date"].nunique() == 1).all()))
    chk("panel_y_binary", set(np.unique(panel["y"].astype(int))) == {0, 1})
    chk("panel_p_range", bool(((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()))
    chk("panel_y_ones", int(panel["y"].sum()) == 24905, int(panel["y"].sum()))
    chk("panel_y_rule", np.array_equal(
        ((panel["margin"].to_numpy(float) + panel["rung"].to_numpy(float)) > 0).astype(int),
        panel["y"].to_numpy(int)))
    chk("panel_no_pushes", bool(((panel["margin"].to_numpy(float) + panel["rung"].to_numpy(float)) != 0).all()))
    chk("panel_seasons_fresh_only", set(panel["season"].astype(int).unique()) == {2024, 2025},
        sorted(set(panel["season"].astype(int).unique())))
    chk("panel_date_range", str(panel["pt_date"].min()) == "2024-09-05" and
        str(panel["pt_date"].max()) == "2026-02-08", (panel["pt_date"].min(), panel["pt_date"].max()))

    # key-number factor rules
    rung = panel["rung"].to_numpy(float)
    exp_sign, exp_keyv = expected_key_sign(rung)
    chk("key_inclusion_values", set(np.unique(panel["key_inclusion"].astype(int))).issubset({-1, 0, 1}))
    chk("key_inclusion_matches_rule", np.array_equal(exp_sign, panel["key_inclusion"].to_numpy(int)))
    chk("key_plus_count", int((panel["key_inclusion"] == 1).sum()) == 2278)
    chk("key_minus_count", int((panel["key_inclusion"] == -1).sum()) == 2278)
    chk("key_boundary_rows", int((panel["key_inclusion"] != 0).sum()) == 4556)
    chk("key_val_rule", bool(np.allclose(exp_keyv[exp_sign != 0],
                                         panel["key_val"].to_numpy(float)[exp_sign != 0], equal_nan=True)))
    chk("key_exact_rule", np.array_equal(
        panel["rung"].isin([-7.0, -3.0, 3.0, 7.0]).astype(int).to_numpy(),
        panel["key_exact_rung"].to_numpy(int)))
    chk("key_exact_rows", int(panel["key_exact_rung"].sum()) == 2027, int(panel["key_exact_rung"].sum()))

    # implied key-number mass recomputation from the panel itself
    mass_exp = np.full(len(panel), np.nan)
    pmap = {(e, float(rg)): float(pv) for e, rg, pv in
            zip(panel["event_id"].to_numpy(), panel["rung"].to_numpy(float), panel["p_raw"].to_numpy(float))}
    for i in range(len(panel)):
        s = int(panel["key_inclusion"].iloc[i])
        if s == 0:
            continue
        m = float(exp_keyv[i])
        rp = -m + 0.5
        rm = -m - 0.5
        e = panel["event_id"].iloc[i]
        prp = pmap.get((e, rp))
        prm = pmap.get((e, rm))
        if prp is not None and prm is not None:
            mass_exp[i] = s * (prp - prm)
    mass_obs = panel["key_implied_mass_signed"].to_numpy(float)
    chk("mass_nonmissing_rule", bool(np.array_equal(np.isfinite(mass_exp), np.isfinite(mass_obs))))
    chk("mass_values_rule", bool(np.allclose(mass_exp[np.isfinite(mass_exp)],
                                             mass_obs[np.isfinite(mass_obs)], atol=1e-12)))
    chk("mass_nonmissing_rows", int(np.isfinite(mass_obs).sum()) == 4554,
        int(np.isfinite(mass_obs).sum()))

    # fold counts
    tr1 = panel[panel["pt_date"] <= "2025-02-28"]
    tr2 = panel[panel["pt_date"] <= "2025-11-15"]
    t1 = panel[(panel["pt_date"] >= "2025-09-01") & (panel["pt_date"] <= "2025-11-15")]
    t2 = panel[panel["pt_date"] >= "2025-11-16"]
    chk("fold_train1", len(tr1) == 23458 and tr1["gid"].nunique() == 285, (len(tr1), tr1["gid"].nunique()))
    chk("fold_train2", len(tr2) == 36587 and tr2["gid"].nunique() == 435, (len(tr2), tr2["gid"].nunique()))
    chk("fold_test1", len(t1) == 13129 and t1["gid"].nunique() == 150, (len(t1), t1["gid"].nunique()))
    chk("fold_test2", len(t2) == 12197 and t2["gid"].nunique() == 135, (len(t2), t2["gid"].nunique()))
    chk("fold_pooled_test", len(t1) + len(t2) == 25326 and
        len(set(t1["gid"]) | set(t2["gid"])) == 285)
    chk("fold_no_overlap", len(set(t1["gid"]) & set(t2["gid"])) == 0 and
        len(set(tr1["pt_date"]) & set(t1["pt_date"])) == 0)
    # look subset sizes
    b = panel[panel["key_inclusion"] != 0]
    bt1 = b[(b["pt_date"] >= "2025-09-01") & (b["pt_date"] <= "2025-11-15")]
    bt2 = b[b["pt_date"] >= "2025-11-16"]
    chk("boundary_test_counts", len(b) == 4556 and len(bt1) == 1200 and len(bt2) == 1079 and
        len(bt1) + len(bt2) == 2279, (len(b), len(bt1), len(bt2)))
    ex = panel[panel["key_exact_rung"] == 1]
    ex1 = ex[(ex["pt_date"] >= "2025-09-01") & (ex["pt_date"] <= "2025-11-15")]
    ex2 = ex[ex["pt_date"] >= "2025-11-16"]
    chk("exact_test_counts", len(ex) == 2027 and len(ex1) == 545 and len(ex2) == 482,
        (len(ex), len(ex1), len(ex2)))
    m3 = panel[panel["key_implied_mass_signed"].notna()]
    m3t1 = m3[(m3["pt_date"] >= "2025-09-01") & (m3["pt_date"] <= "2025-11-15")]
    m3t2 = m3[m3["pt_date"] >= "2025-11-16"]
    chk("mass_test_counts", len(m3) == 4554 and len(m3t1) == 1200 and len(m3t2) == 1078,
        (len(m3), len(m3t1), len(m3t2)))

    # meta agreement
    chk("meta_tape_rows", meta["tape_rows_total"] == 882944)
    chk("meta_rungs_before", meta["consensus_rung_rows_before_outcome"] == 49250)
    chk("meta_events_matched", meta["events_matched"] == 570 and
        meta["outcome_match"]["matched"] == 570 and meta["outcome_match"]["unmatched"] == [])
    chk("meta_pushes", meta["push_rows_total"] == 466)
    chk("meta_panel_rows", meta["panel_rows"] == 48784 and meta["panel_events"] == 570)
    chk("meta_rows_by_fold", meta["rows_by_fold_bucket"] ==
        {"test1_2025_early": 13129, "test2_2025_late": 12197, "train1_2024": 23458},
        meta["rows_by_fold_bucket"])
    chk("meta_events_by_fold", meta["events_by_fold_bucket"] ==
        {"test1_2025_early": 150, "test2_2025_late": 135, "train1_2024": 285},
        meta["events_by_fold_bucket"])
    chk("meta_key_inclusion", meta["key_inclusion_rows"] == 4556 and
        meta["key_inclusion_plus"] == 2278 and meta["key_inclusion_minus"] == 2278)
    chk("meta_key_exact", meta["key_exact_rows"] == 2027)
    chk("meta_key_mass_rows", meta["key_implied_mass_nonmissing_rows"] == 4554 and
        meta["key_implied_mass_nonmissing_events"] == 570)
    chk("meta_y_mean", abs(meta["y_mean"] - panel["y"].mean()) < 1e-12)

    # leakage guards
    for c in ("p_raw", "key_inclusion", "key_exact_rung", "key_implied_mass_signed"):
        sub = panel[panel[c].notna()]
        cc = float(sub[c].corr(sub["y"]))
        chk(f"corr_y_reported_{c}", abs(cc - meta["leakage_guard_corr_y"][c]) < 1e-12, cc)
    for c in ("key_inclusion", "key_exact_rung", "key_implied_mass_signed"):
        sub = panel[panel[c].notna()]
        cc = float(sub[c].corr(sub["y"]))
        chk(f"corr_y_guard_{c}", abs(cc) < 0.25, cc)
    chk("corr_inclusion_rung", abs(float(panel["key_inclusion"].corr(panel["rung"])) -
                                   meta["key_inclusion_vs_rung_corr"]) < 1e-12)

    chk("preds_rows_total", len(preds) == TOTAL, len(preds))

    for i, (look_name, factor) in enumerate(LOOKS):
        exm = EXPECT[look_name]
        x = r["looks"][look_name]
        chk(f"{look_name}_factor", exm["factor"] == factor and x["factor"] == factor)
        if factor == "key_inclusion":
            look_panel = panel[panel["key_inclusion"] != 0].reset_index(drop=True)
        elif factor == "key_exact_rung":
            look_panel = panel.reset_index(drop=True)
        else:
            look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        tp = look_panel[look_panel["pt_date"] >= "2025-09-01"].reset_index(drop=True)
        chk(f"{look_name}_n", len(tp) == exm["n"] == x["n"], (len(tp), x["n"]))
        chk(f"{look_name}_games", tp["gid"].nunique() == exm["games"] == x["games"])
        chk(f"{look_name}_panel_rows", x["panel_rows"] == exm["panel_rows"] == len(look_panel),
            (x["panel_rows"], exm["panel_rows"], len(look_panel)))
        sub = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_preds_rows", len(sub) == exm["n"], len(sub))
        chk(f"{look_name}_preds_gid_align", np.array_equal(sub["gid"].to_numpy(), tp["gid"].to_numpy()))
        chk(f"{look_name}_preds_y_align", np.array_equal(sub["y"].to_numpy(int), tp["y"].to_numpy(int)))
        chk(f"{look_name}_preds_factor_align",
            np.max(np.abs(sub[f"factor_{factor}"].to_numpy(float) - tp[factor].to_numpy(float))) < 1e-12)

        p_base = np.full(len(tp), np.nan)
        p_chal = np.full(len(tp), np.nan)
        maxg = 0.0
        for fid, tr_end, te_start, te_end in FOLDS:
            trm = (look_panel["pt_date"] <= tr_end).to_numpy()
            x_all = look_panel[factor].to_numpy(float)
            mu = float(np.mean(x_all[trm]))
            sd = float(np.std(x_all[trm], ddof=0))
            assert sd > 0
            z_tr = (x_all[trm] - mu) / sd
            te_m_tp = ((tp["pt_date"] >= te_start) & (tp["pt_date"] <= te_end)).to_numpy()
            z_te = (tp.loc[te_m_tp, factor].to_numpy(float) - mu) / sd
            Xtr_b = design(look_panel.loc[trm])
            Xte_b = design(tp.loc[te_m_tp])
            ytr_b = look_panel.loc[trm, "y"].to_numpy(float)
            b_b, g_b = fit_logistic(Xtr_b, ytr_b)
            maxg = max(maxg, g_b)
            p_base[te_m_tp] = sigmoid(Xte_b @ b_b)
            Xtr = np.column_stack([Xtr_b, z_tr])
            Xte = np.column_stack([Xte_b, z_te])
            b_c, g_c = fit_logistic(Xtr, ytr_b)
            maxg = max(maxg, g_c)
            p_chal[te_m_tp] = sigmoid(Xte @ b_c)
            chk(f"{look_name}_f{fid}_train_n", x["look_coefs"][fid - 1]["n_train"] == int(trm.sum()),
                (x["look_coefs"][fid - 1]["n_train"], int(trm.sum())))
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
        fold_te = sub["fold"].to_numpy(int)
        for fid in (1, 2):
            m = fold_te == fid
            chk(f"{look_name}_f{fid}_n", x["by_fold"][str(fid)]["n"] == int(m.sum()))
            chk(f"{look_name}_f{fid}_games", x["by_fold"][str(fid)]["n_games"] == int(sub.loc[m, "gid"].nunique()))
            chk(f"{look_name}_f{fid}_dBrier", abs(x["by_fold"][str(fid)]["dBrier"] - float(np.mean(db[m]))) < 1e-12)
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

    rows = [json.loads(L) for L in _find("ledger_rows_588.json").read_text().splitlines() if L.strip()]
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
            chk(f"ledger_round_{look_name}", rw["round"] == "588")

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
