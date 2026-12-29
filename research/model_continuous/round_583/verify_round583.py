#!/usr/bin/env python3
"""Independent verification for round 583 (fresh 2026-27 sharp tape OPEN
alternate game-line ladder walk-forward: NBA + NFL + NHL alternate_spreads /
alternate_totals, kind=open). Re-derives counts, folds, panel integrity,
outcome rule, baseline/challenger fits and predictions, Brier/log-loss
arithmetic, event-cluster bootstrap CI/raw-p, Holm adjustment, shape flags,
ledger rows and leakage guards from the saved panel and test predictions."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else ROOT
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else ROOT
SAMPLE_ID = "sharp_open_game_ladders_microstructure_singlewf_2026"
SEED = 20261283
B_BOOT = 2000
SM_CATS = ["nba_spread", "nba_total", "nfl_spread", "nfl_total", "nhl_spread", "nhl_total"]
SM_DUMMIES = ["nba_total", "nfl_spread", "nfl_total", "nhl_spread", "nhl_total"]
LOOKS = [
    ("look1_tail_curvature", "logit_sq"),
    ("look2_cross_book_dispersion", "disp"),
    ("look3_open_to_close_drift", "prob_drift"),
]
EXPECT = {
    "look1_tail_curvature": dict(factor="logit_sq", n=11472, games=106, fold1=6415, fold2=5057, panel_rows=17441),
    "look2_cross_book_dispersion": dict(factor="disp", n=6979, games=106, fold1=4112, fold2=2867, panel_rows=10339),
    "look3_open_to_close_drift": dict(factor="prob_drift", n=10943, games=106, fold1=6131, fold2=4812, panel_rows=16422),
}
FOLDS = [
    (1, "2026-12-19", "2026-12-20", "2026-12-22"),
    (2, "2026-12-22", "2026-12-23", "2026-12-26"),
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


def sm_label(d):
    m = d["market"].astype(str).to_numpy()
    s = d["sport"].astype(str).to_numpy()
    out = np.where(m == "alternate_totals", "total", "spread")
    return np.char.add(np.char.add(s, "_"), out)


def design(d, sm=None):
    if sm is None:
        sm = sm_label(d)
    L = logit(d["p_raw"].to_numpy(float))
    rung = d["rung"].to_numpy(float)
    cols = [np.ones(len(d)), L, rung]
    for c in SM_DUMMIES:
        cols.append((sm == c).astype(float))
    return np.column_stack(cols)


def main():
    r = json.loads((IN / "result.json").read_text())
    meta = json.loads((IN / "extract_meta.json").read_text())
    panel = pd.read_csv(IN / "open_game_ladder_panel_583.csv")
    preds = pd.read_csv(IN / "test_preds.csv")
    panel["sport"] = panel["sport"].astype(str)
    panel["market"] = panel["market"].astype(str)
    panel["event_id"] = panel["event_id"].astype(str)
    panel["pt_date"] = panel["pt_date"].astype(str)
    panel["gid"] = panel["sport"] + ":" + panel["event_id"]
    panel["logit_sq"] = logit(panel["p_raw"].to_numpy(float)) ** 2
    preds["gid"] = preds["gid"].astype(str)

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
    chk("test_rows_total", r["test_rows_total_across_looks"] == 11472 + 6979 + 10943)
    chk("counts_rows_match", r["counts"]["exposed_bookmaker_open_proxy_rows"] == 11472 + 6979 + 10943)

    # panel integrity
    chk("panel_rows", len(panel) == 17441, len(panel))
    chk("panel_events", panel["gid"].nunique() == 182, panel["gid"].nunique())
    chk("panel_sport_market_counts", panel.groupby(["sport", "market"]).size().to_dict() ==
        {("nba", "alternate_spreads"): 5374, ("nba", "alternate_totals"): 6964,
         ("nfl", "alternate_spreads"): 1898, ("nfl", "alternate_totals"): 2011,
         ("nhl", "alternate_spreads"): 466, ("nhl", "alternate_totals"): 728},
        panel.groupby(["sport", "market"]).size().to_dict())
    chk("panel_sport_events", panel.groupby("sport")["gid"].nunique().to_dict() == {"nba": 85, "nfl": 22, "nhl": 75})
    chk("panel_unique_keys", int(panel.duplicated(["sport", "event_id", "market", "rung"]).sum()) == 0)
    chk("panel_gid_single_date", bool((panel.groupby("gid")["pt_date"].nunique() == 1).all()))
    chk("panel_gid_single_score", bool((panel.groupby("gid")["hs"].nunique() == 1).all()
                                       and (panel.groupby("gid")["as_"].nunique() == 1).all()))
    chk("panel_y_binary", set(np.unique(panel["y"].astype(int))) == {0, 1})
    chk("panel_p_range", bool(((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()))
    chk("panel_push_zero", bool((panel["push"].astype(int) == 0).all()))
    tot = panel["hs"].to_numpy(float) + panel["as_"].to_numpy(float)
    mar = panel["hs"].to_numpy(float) - panel["as_"].to_numpy(float)
    is_tot = (panel["market"] == "alternate_totals").to_numpy()
    y_rule = np.where(is_tot, (tot > panel["rung"].to_numpy(float)).astype(int),
                      ((mar + panel["rung"].to_numpy(float)) > 0).astype(int))
    chk("panel_y_rule", np.array_equal(y_rule, panel["y"].to_numpy(int)))
    chk("panel_no_ties", bool((np.where(is_tot, tot == panel["rung"], (mar + panel["rung"]) == 0) == False).all()))
    chk("panel_integer_rule", np.array_equal((panel["rung"].to_numpy() % 1 == 0).astype(int),
                                             panel["integer_rung"].to_numpy(int)))
    chk("panel_disp_missing_rule", bool((panel["disp"].notna().to_numpy() == (panel["nbooks"].to_numpy() >= 2)).all()))
    chk("panel_drift_rule", bool(np.allclose(panel["prob_drift"].dropna().to_numpy(),
                                             (panel["p_close"] - panel["p_raw"]).dropna().to_numpy(),
                                             atol=1e-12)))
    chk("panel_drift_missing_rule", bool((panel["prob_drift"].notna().to_numpy() == panel["p_close"].notna().to_numpy()).all()))
    chk("pt_date_range", panel["pt_date"].min() == "2026-12-15" and panel["pt_date"].max() == "2026-12-26",
        (panel["pt_date"].min(), panel["pt_date"].max()))

    # fold counts
    tr1 = panel[panel["pt_date"] <= "2026-12-19"]
    t1 = panel[(panel["pt_date"] >= "2026-12-20") & (panel["pt_date"] <= "2026-12-22")]
    t2 = panel[panel["pt_date"] >= "2026-12-23"]
    tr2 = panel[panel["pt_date"] <= "2026-12-22"]
    chk("fold_train1", len(tr1) == 5969 and tr1["gid"].nunique() == 76, (len(tr1), tr1["gid"].nunique()))
    chk("fold_test1", len(t1) == 6415 and t1["gid"].nunique() == 61, (len(t1), t1["gid"].nunique()))
    chk("fold_test2", len(t2) == 5057 and t2["gid"].nunique() == 45, (len(t2), t2["gid"].nunique()))
    chk("fold_train2", len(tr2) == 12384 and tr2["gid"].nunique() == 137, (len(tr2), tr2["gid"].nunique()))
    chk("fold_pooled_test", len(t1) + len(t2) == 11472 and len(set(t1["gid"]) | set(t2["gid"])) == 106)

    # meta agreement
    chk("meta_rows", meta["panel_rows"] == 17441)
    chk("meta_events", meta["panel_events"] == 182)
    chk("meta_push_total", meta["push_rows_total"] == 116)
    chk("meta_consensus_rungs", meta["open_consensus_rungs"] == 17557)
    chk("meta_disp_rows", meta["disp_stats"]["count"] == 10339)
    chk("meta_close_matched", meta["close_matched_rows"] == 16422 and meta["close_matched_events"] == 182)
    chk("meta_disp_test_rows", meta["disp_nonmissing_test_rows"] == 6979)
    chk("meta_drift_test_rows", meta["drift_matched_test_rows"] == 10943)
    chk("meta_rows_sum_ptdate", sum(meta["rows_by_sport_ptdate"].values()) == 17441)
    chk("meta_events_sum_ptdate", sum(meta["events_by_sport_ptdate"].values()) == 182)
    chk("meta_nbooks_single", meta["nbooks_stats"]["single_book_rows"] == 7102
        and abs(meta["nbooks_stats"]["single_book_share"] - 7102 / 17441) < 1e-12)
    chk("meta_integer_rung", meta["integer_rung_rows"] == 3723)
    chk("meta_outcome_events", meta["events_with_outcome"] == 182 and meta["pt_date_mismatch_events"] == 0)

    # leakage guards
    for c in ("logit_sq", "disp", "prob_drift", "nbooks", "integer_rung"):
        cc = float(panel[c].corr(panel["y"]))
        chk(f"corr_y_pooled_guard_{c}", abs(cc) < 0.25, cc)
        chk(f"corr_y_pooled_reported_{c}", abs(cc - r["factor_corr_with_y"][f"pooled:{c}"]) < 1e-12, cc)
    chk("corr_y_p_raw", abs(float(panel["p_raw"].corr(panel["y"])) - 0.6614087575812753) < 1e-9)

    chk("preds_rows_total", len(preds) == 11472 + 6979 + 10943, len(preds))

    for i, (look_name, factor) in enumerate(LOOKS):
        ex = EXPECT[look_name]
        x = r["looks"][look_name]
        chk(f"{look_name}_factor", ex["factor"] == factor and x["factor"] == factor)
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        tp = look_panel[look_panel["pt_date"] >= "2026-12-20"].reset_index(drop=True)
        chk(f"{look_name}_n", len(tp) == ex["n"] == x["n"], (len(tp), x["n"]))
        chk(f"{look_name}_games", tp["gid"].nunique() == ex["games"] == x["games"])
        chk(f"{look_name}_panel_rows", x["panel_rows"] == ex["panel_rows"] == len(look_panel),
            (x["panel_rows"], ex["panel_rows"], len(look_panel)))
        sub = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_pred_rows", len(sub) == ex["n"], len(sub))
        chk(f"{look_name}_fold_counts",
            sub["fold"].value_counts().to_dict() == {1: ex["fold1"], 2: ex["fold2"]},
            sub["fold"].value_counts().to_dict())
        chk(f"{look_name}_y_match", np.array_equal(sub["y"].to_numpy(int), tp["y"].to_numpy(int)))
        chk(f"{look_name}_gid_match", np.array_equal(sub["gid"].astype(str).to_numpy(), tp["gid"].astype(str).to_numpy()))
        chk(f"{look_name}_p_raw_match",
            np.max(np.abs(sub["p_raw"].to_numpy(float) - tp["p_raw"].to_numpy(float))) < 1e-12)
        chk(f"{look_name}_factor_match",
            np.max(np.abs(sub[f"factor_{factor}"].to_numpy(float) - tp[factor].to_numpy(float))) < 1e-12)
        chk(f"{look_name}_sport_market_match",
            np.array_equal(sub["sport_market"].astype(str).to_numpy(), sm_label(tp)))

        # independent refit
        p_base = np.full(ex["n"], np.nan)
        p_chal = np.full(ex["n"], np.nan)
        maxg = 0.0
        sm_all = sm_label(look_panel)
        for fid, tr_end, te_start, te_end in FOLDS:
            trm = (look_panel["pt_date"] <= tr_end).to_numpy()
            tem = ((tp["pt_date"] >= te_start) & (tp["pt_date"] <= te_end)).to_numpy()
            chk(f"{look_name}_f{fid}_tr_rows", int(trm.sum()) > 0 and int(tem.sum()) == (ex["fold1"] if fid == 1 else ex["fold2"]),
                (int(trm.sum()), int(tem.sum())))
            ytr = look_panel.loc[trm, "y"].to_numpy(float)
            xtr = look_panel.loc[trm, factor].to_numpy(float)
            mu = float(np.nanmean(xtr)); sd = float(np.nanstd(xtr, ddof=0))
            z_all = (look_panel[factor].to_numpy(float) - mu) / sd
            Xtr_b = design(look_panel.loc[trm], sm_all[trm])
            Xte_b = design(tp.loc[tem], sm_label(tp.loc[tem]))
            b_b, g_b = fit_logistic(Xtr_b, ytr)
            maxg = max(maxg, g_b)
            p_base[tem] = sigmoid(Xte_b @ b_b)
            te_idx = np.where((look_panel["pt_date"] >= te_start).to_numpy() & (look_panel["pt_date"] <= te_end).to_numpy())[0]
            chk(f"{look_name}_f{fid}_te_align", len(te_idx) == int(tem.sum()))
            Xtr = np.column_stack([Xtr_b, z_all[trm]])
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
        for fid in (1, 2):
            m = sub["fold"].to_numpy() == fid
            chk(f"{look_name}_fold{fid}_reported", abs(x["by_fold"][str(fid)]["dBrier"] - float(np.mean(db[m]))) < 1e-12)
            chk(f"{look_name}_fold{fid}_n", x["by_fold"][str(fid)]["n"] == int(m.sum()))
        for cat, v in x["by_sport_market"].items():
            m = sub["sport_market"].astype(str).to_numpy() == cat
            chk(f"{look_name}_sm_{cat}_n", v["n"] == int(m.sum()))
            chk(f"{look_name}_sm_{cat}_dBrier", abs(v["dBrier"] - float(np.mean(db[m]))) < 1e-12)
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
    chk("all_ci_cross_zero", all(x["dBrier_ci"][0] < 0 < x["dBrier_ci"][1] for x in looks.values()))

    rows = [json.loads(L) for L in (IN / "ledger_rows_583.json").read_text().splitlines() if L.strip()]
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
            chk(f"ledger_round_{look_name}", rw["round"] == "583")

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
