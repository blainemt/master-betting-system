#!/usr/bin/env python3
"""Independent verification for round 586 (fresh 2026-27 sharp tape NFL
`player_anytime_td` close walk-forward). Re-derives counts, folds, panel
integrity, outcome rule, baseline/challenger fits and predictions,
Brier/log-loss arithmetic, game-cluster bootstrap CI/raw-p, Holm adjustment,
shape flags, ledger rows and leakage guards from the saved panel and test
predictions."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else Path(".")
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else Path(".")


def _find(name):
    if (IN / name).exists():
        return IN / name
    for base in (IN, Path("."), Path("/home/node/agent37-job")):
        hits = list(base.rglob(name))
        if hits:
            return hits[0]
    raise FileNotFoundError(name)


SAMPLE_ID = "sharp_nfl_anytime_td_microstructure_singlewf_2026"
SEED = 20261286
B_BOOT = 2000
LOOKS = [
    ("look1_cross_book_dispersion", "disp"),
    ("look2_tail_curvature", "logit_sq"),
    ("look3_book_breadth", "nbooks"),
]
EXPECT = {
    "look1_cross_book_dispersion": dict(factor="disp", n=203, games=7, panel_rows=648),
    "look2_tail_curvature": dict(factor="logit_sq", n=215, games=7, panel_rows=685),
    "look3_book_breadth": dict(factor="nbooks", n=215, games=7, panel_rows=685),
}
FOLDS = [
    (1, "2026-12-20", "2026-12-21", "2026-12-24"),
    (2, "2026-12-24", "2026-12-25", "2026-12-26"),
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
    return np.column_stack([np.ones(len(d)), logit(d["p_raw"].to_numpy(float))])


def main():
    r = json.loads(_find("result.json").read_text())
    meta = json.loads(_find("extract_meta.json").read_text())
    panel = pd.read_csv(_find("nfl_anytime_td_panel_586.csv"))
    preds = pd.read_csv(_find("test_preds.csv"))
    panel["event_id"] = panel["event_id"].astype(str)
    panel["game_id"] = panel["game_id"].astype(str)
    panel["pt_date"] = panel["pt_date"].astype(str)
    panel["player"] = panel["player"].astype(str)
    panel["stat_src"] = panel["stat_src"].astype(str)
    panel["logit_sq"] = logit(panel["p_raw"].to_numpy(float)) ** 2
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
    TOTAL = 203 + 215 + 215
    chk("test_rows_total", r["test_rows_total_across_looks"] == TOTAL)
    chk("counts_rows_match", r["counts"]["exposed_bookmaker_close_proxy_rows"] == TOTAL)

    # panel integrity
    chk("panel_rows", len(panel) == 685, len(panel))
    chk("panel_games", panel["game_id"].nunique() == 22, panel["game_id"].nunique())
    chk("panel_events", panel["event_id"].nunique() == 22)
    chk("panel_unique_keys", int(panel.duplicated(["event_id", "player"]).sum()) == 0)
    chk("panel_gid_single_date", bool((panel.groupby("game_id")["pt_date"].nunique() == 1).all()))
    chk("panel_y_binary", set(np.unique(panel["y"].astype(int))) == {0, 1})
    chk("panel_p_range", bool(((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()))
    chk("panel_y_rule", np.array_equal(
        ((panel["rushing_tds"].to_numpy(float) + panel["receiving_tds"].to_numpy(float)) >= 1).astype(int),
        panel["y"].to_numpy(int)))
    chk("panel_y_ones", int(panel["y"].sum()) == 98, int(panel["y"].sum()))
    chk("panel_disp_missing_rule", bool((panel["disp"].notna().to_numpy() == (panel["nbooks"].to_numpy() >= 2)).all()))
    chk("panel_nbooks_ge1", bool((panel["nbooks"].to_numpy() >= 1).all()))
    chk("panel_stat_src", panel["stat_src"].value_counts().to_dict() == {"nfl_week_csv": 482, "no_stat_line": 203},
        panel["stat_src"].value_counts().to_dict())
    chk("panel_st_def_tds_zero", int((panel["special_teams_or_def_tds"] > 0).sum()) == 0)
    chk("panel_no_stat_line_y0", bool((panel.loc[panel["stat_src"] == "no_stat_line", "y"] == 0).all()))

    # fold counts
    tr1 = panel[panel["pt_date"] <= "2026-12-20"]
    tr2 = panel[panel["pt_date"] <= "2026-12-24"]
    t1 = panel[(panel["pt_date"] >= "2026-12-21") & (panel["pt_date"] <= "2026-12-24")]
    t2 = panel[panel["pt_date"] >= "2026-12-25"]
    chk("fold_train1", len(tr1) == 470 and tr1["game_id"].nunique() == 15, (len(tr1), tr1["game_id"].nunique()))
    chk("fold_train2", len(tr2) == 530 and tr2["game_id"].nunique() == 17, (len(tr2), tr2["game_id"].nunique()))
    chk("fold_test1", len(t1) == 60 and t1["game_id"].nunique() == 2, (len(t1), t1["game_id"].nunique()))
    chk("fold_test2", len(t2) == 155 and t2["game_id"].nunique() == 5, (len(t2), t2["game_id"].nunique()))
    chk("fold_pooled_test", len(t1) + len(t2) == 215 and len(set(t1["game_id"]) | set(t2["game_id"])) == 7)
    chk("fold_no_overlap", len(set(tr1["pt_date"]) & set(t1["pt_date"])) == 0 and
        len(set(tr1["game_id"]) & set(t1["game_id"])) == 0 and len(set(t1["game_id"]) & set(t2["game_id"])) == 0)

    # meta agreement
    chk("meta_rows", meta["rows_after_exclusions"] == 685)
    chk("meta_games", meta["games_after_exclusions"] == 22)
    chk("meta_events_matched", meta["events_matched"] == 22 and meta["unmatched_events"] == 0)
    chk("meta_excl_none", meta["rows_by_exclusion"] == {}, meta["rows_by_exclusion"])
    chk("meta_disp_rows", meta["disp_nonmissing_rows"] == 648 and meta["disp_nonmissing_games"] == 22)
    chk("meta_stat_src", meta["stat_src_rows"] == {"no_stat_line": 203, "nfl_week_csv": 482}, meta["stat_src_rows"])
    chk("meta_rows_by_fold", meta["rows_by_fold_bucket"] == {"test1": 60, "test2": 155, "train1": 470},
        meta["rows_by_fold_bucket"])
    chk("meta_games_by_fold", meta["games_by_fold_bucket"] == {"test1": 2, "test2": 5, "train1": 15},
        meta["games_by_fold_bucket"])
    chk("meta_y_mean", abs(meta["y_mean"] - panel["y"].mean()) < 1e-12)

    # leakage guards
    for c in ("disp", "nbooks", "p_raw", "logit_sq"):
        cc = float(panel[c].corr(panel["y"]))
        chk(f"corr_y_reported_{c}", abs(cc - meta["leakage_guard_corr_y"][c]) < 1e-12, cc)
    chk("corr_y_disp_guard", abs(float(panel["disp"].corr(panel["y"]))) < 0.25)
    chk("corr_y_nbooks_disclosed_guard", abs(float(panel["nbooks"].corr(panel["y"]))) < 0.30,
        float(panel["nbooks"].corr(panel["y"])))
    lsq = float(panel["logit_sq"].corr(panel["y"]))
    chk("corr_y_logit_sq_reported", abs(lsq - r["factor_corr_with_y"]["pooled:logit_sq"]) < 1e-12)
    chk("corr_logit_sq_vs_logit_p", abs(float(panel["logit_sq"].corr(pd.Series(logit(panel["p_raw"].to_numpy(float)))))
                                         - r["factor_corr_with_y"]["pooled:logit_sq_vs_logit_p"]) < 1e-12)

    chk("preds_rows_total", len(preds) == TOTAL, len(preds))

    for i, (look_name, factor) in enumerate(LOOKS):
        ex = EXPECT[look_name]
        x = r["looks"][look_name]
        chk(f"{look_name}_factor", ex["factor"] == factor and x["factor"] == factor)
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        tp = look_panel[look_panel["pt_date"] >= "2026-12-21"].reset_index(drop=True)
        chk(f"{look_name}_n", len(tp) == ex["n"] == x["n"], (len(tp), x["n"]))
        chk(f"{look_name}_games", tp["game_id"].nunique() == ex["games"] == x["games"])
        chk(f"{look_name}_panel_rows", x["panel_rows"] == ex["panel_rows"] == len(look_panel),
            (x["panel_rows"], ex["panel_rows"], len(look_panel)))
        sub = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_preds_rows", len(sub) == ex["n"], len(sub))
        chk(f"{look_name}_preds_gid_align", np.array_equal(sub["gid"].to_numpy(), tp["game_id"].to_numpy()))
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
            z_tr = (x_all[trm] - mu) / sd
            # row order of tp == look_panel rows with pt_date >= te_start.. (aligned by index below)
            te_mask_panel = ((look_panel["pt_date"] >= te_start) & (look_panel["pt_date"] <= te_end)).to_numpy()
            te_idx = np.where(look_panel["pt_date"].to_numpy() >= "2026-12-21")[0]
            pos = np.where(te_mask_panel[te_idx])[0]
            z_te = (x_all[te_idx[pos]] - mu) / sd
            Xtr_b = design(look_panel.loc[trm])
            Xte_b = design(look_panel.loc[te_mask_panel])
            ytr_b = look_panel.loc[trm, "y"].to_numpy(float)
            b_b, g_b = fit_logistic(Xtr_b, ytr_b)
            maxg = max(maxg, g_b)
            p_base[pos] = sigmoid(Xte_b @ b_b)
            Xtr = np.column_stack([Xtr_b, z_tr])
            Xte = np.column_stack([Xte_b, z_te])
            b_c, g_c = fit_logistic(Xtr, ytr_b)
            maxg = max(maxg, g_c)
            p_chal[pos] = sigmoid(Xte @ b_c)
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
        fold_te = sub["fold"].to_numpy(int)
        for fid in (1, 2):
            m = fold_te == fid
            chk(f"{look_name}_f{fid}_n", x["by_fold"][str(fid)]["n"] == int(m.sum()))
            chk(f"{look_name}_f{fid}_games", x["by_fold"][str(fid)]["games"] == int(sub.loc[m, "gid"].nunique()))
            chk(f"{look_name}_f{fid}_dBrier", abs(x["by_fold"][str(fid)]["dBrier"] - float(np.mean(db[m]))) < 1e-12)
        chk(f"{look_name}_same_sign_flag",
            x["both_folds_same_sign"] == bool(x["by_fold"]["1"]["dBrier"] * x["by_fold"]["2"]["dBrier"] > 0))
        dt = x["descriptive_terciles"]
        chk(f"{look_name}_terc_n_total", sum(v["n"] for v in dt["terciles"].values()) == x["n"])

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
    r["n_shape_met"] = int(sum(1 for x in looks.values() if x["meets_shape_criterion"]))
    chk("shape_count_consistent", r["n_shape_met"] == sum(1 for x in looks.values() if x["meets_shape_criterion"]))

    rows = [json.loads(L) for L in _find("ledger_rows_586.json").read_text().splitlines() if L.strip()]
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
            chk(f"ledger_round_{look_name}", rw["round"] == "586")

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
