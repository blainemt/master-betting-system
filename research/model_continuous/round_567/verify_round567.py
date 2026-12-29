#!/usr/bin/env python3
"""Round 567 independent verification: counts, fold sizes, factor ranges and
missingness, Brier/log-loss arithmetic from saved test predictions, Holm
recomputation, fold-sign consistency, leakage/NaN guards. Writes verification.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SAMPLE_ID = "nba_homecoming_layoff_blownlead_fs_wf_2023_2026"
LEDGER = ROOT.parent / "LOOK_LEDGER.jsonl"
SPECS = {
    "look1_home_after_trip_len": {
        "factor": "home_after_trip_len",
        "variant": "look1_home_after_trip_len_dBrier_vs_baseline",
    },
    "look2_layoff_log": {
        "factor": "layoff_log",
        "variant": "look2_layoff_log_dBrier_vs_baseline",
    },
    "look3_t_blown_lead": {
        "factor": "t_blown_lead",
        "variant": "look3_t_blown_lead_dBrier_vs_baseline",
    },
}
N = 49231
GAMES = 874
F1 = 25256
F2 = 23975
PL_ROWS = 73943
PL_GAMES = 1297


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def main():
    panel = pd.read_csv(ROOT / "nba_homecoming_layoff_blownlead_panel.csv")
    preds = pd.read_csv(ROOT / "agent37_run/000/output/test_preds.csv")
    r = json.loads((ROOT / "result.json").read_text())
    meta = json.loads((ROOT / "extract_meta.json").read_text())
    checks = []

    def ck(name, cond, detail=""):
        checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})

    ck("panel_rows_73943", len(panel) == PL_ROWS, len(panel))
    ck("panel_games_1297", panel["gid"].nunique() == PL_GAMES, panel["gid"].nunique())
    ck("panel_markets", set(panel["market"].unique()) ==
       {"player_points", "player_rebounds", "player_assists", "player_threes"})
    ck("panel_seasons", sorted(panel["season"].unique()) == ["2023-24", "2024-25", "2025-26"])
    ck("panel_no_nan_core", bool(panel[["line", "p_raw", "y"]].notna().all().all()))
    ck("panel_p_raw_open", bool(((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()))
    ck("panel_y_binary", set(panel["y"].unique()) == {0, 1})
    ck("panel_dupes_zero", int(panel.duplicated(["gid", "pid", "market"]).sum()) == 0)
    ck("source_sha_matches_meta",
       meta["sha256_src"] == "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07")
    ck("pf_sha_matches_meta",
       meta["sha256_pf"] == "d9ee10f73a9ca5bad466bce5736a772fb3855dcb8844ed084068811dcb8f9c53")
    ck("panel_season_counts",
       [int((panel["season"] == s).sum()) for s in ("2023-24", "2024-25", "2025-26")]
       == [24712, 25256, 23975])
    ck("panel_game_counts",
       [int(panel.loc[panel["season"] == s, "gid"].nunique())
        for s in ("2023-24", "2024-25", "2025-26")] == [423, 439, 435])
    ck("meta_rows_73943", meta["rows"] == PL_ROWS, meta["rows"])
    target_cols = {"actual", "over", "margin_actual", "min_actual", "min", "pts", "reb", "ast", "tpm"}
    ck("no_target_columns", not (set(panel.columns) & target_cols))

    ck("fits_ok", r["fits_ok"] is True)
    ck("max_abs_grad_small", r["max_abs_grad"] < 1e-4, r["max_abs_grad"])
    ck("registered_3_looks", r["looks_registered"] == 3 and r["sample_id"] == SAMPLE_ID)
    ck("promotion_false", r.get("promotion") is False)
    ck("counts_zero_real_ask",
       r["counts"]["exposed_real_kalshi_comparisons"] == 0
       and r["counts"]["held_out_oos"] == 0 and r["counts"]["promotions"] == 0)
    ck("counts_exposed_rows_49231",
       r["counts"]["exposed_bookmaker_close_proxy_rows"] == N,
       r["counts"]["exposed_bookmaker_close_proxy_rows"])
    ck("test_rows_total", r["test_rows_total_across_looks"] == 3 * N,
       r["test_rows_total_across_looks"])
    ck("total_test_preds_rows", len(preds) == 3 * N, len(preds))

    for name, sp in SPECS.items():
        p_all = preds[preds["look"] == name].reset_index(drop=True)
        rr = r["looks"][name]
        ck(f"{name}_factor_name", rr["factor"] == sp["factor"])
        ck(f"{name}_rows_n", len(p_all) == N, len(p_all))
        ck(f"{name}_games", rr["games"] == GAMES and p_all["gid"].nunique() == GAMES)
        ck(f"{name}_panel_rows", rr["panel_rows"] == PL_ROWS and rr["panel_games"] == PL_GAMES)
        ck(f"{name}_fold_n", int((p_all["fold"] == 1).sum()) == F1
           and int((p_all["fold"] == 2).sum()) == F2)
        ck(f"{name}_test_seasons",
           sorted(p_all["season"].unique()) == ["2024-25", "2025-26"])
        ck(f"{name}_test_markets",
           set(p_all["market"].unique()) ==
           {"player_points", "player_rebounds", "player_assists", "player_threes"})
        y = p_all["y"].to_numpy(float)
        pb = p_all["p_base"].to_numpy(float)
        pc = p_all["p_chal"].to_numpy(float)
        ck(f"{name}_preds_finite",
           bool(np.isfinite(pb).all() and np.isfinite(pc).all()
                and ((pb > 0) & (pb < 1)).all() and ((pc > 0) & (pc < 1)).all()))
        ck(f"{name}_base_brier", abs(brier(pb, y) - rr["brier_base"]) < 1e-12,
           (brier(pb, y), rr["brier_base"]))
        ck(f"{name}_chal_brier", abs(brier(pc, y) - rr["brier_chal"]) < 1e-12)
        ck(f"{name}_base_ll", abs(logloss(pb, y) - rr["ll_base"]) < 1e-12)
        ck(f"{name}_chal_ll", abs(logloss(pc, y) - rr["ll_chal"]) < 1e-12)
        db = brier(pc, y) - brier(pb, y)
        ck(f"{name}_dBrier", abs(db - rr["dBrier"]) < 1e-12, (db, rr["dBrier"]))
        dl = logloss(pc, y) - logloss(pb, y)
        ck(f"{name}_dLL", abs(dl - rr["dLogLoss"]) < 1e-12, (dl, rr["dLogLoss"]))
        ck(f"{name}_ci_covers_est",
           rr["dBrier_ci"][0] < rr["dBrier"] < rr["dBrier_ci"][1])
        ck(f"{name}_hit_matches", abs(y.mean() - rr["hit_over"]) < 1e-12)
        ck(f"{name}_mean_p_matches", abs(pb.mean() - rr["mean_p_base"]) < 1e-12)
        ck(f"{name}_mean_raw_matches",
           abs(p_all["p_raw"].mean() - rr["mean_p_raw"]) < 1e-12)
        fcol = f"factor_{sp['factor']}"
        ck(f"{name}_factor_col_present", fcol in p_all.columns)
        pm = meta["panels"][f"pooled:{sp['factor']}"]
        ck(f"{name}_factor_corr_y_small", abs(pm["corr_with_y"]) < 0.25, pm["corr_with_y"])
        ck(f"{name}_factor_stats_match",
           abs(pm["stats"]["median"] - float(panel[sp["factor"]].median())) < 1e-12)
        ck(f"{name}_train_coef_recorded",
           all(f"z_{sp['factor']}" in c["coef"] for c in rr["look_coefs"]))
        ck(f"{name}_coef_folds",
           [c["fold"] for c in rr["look_coefs"]] == [1, 2]
           and [c["fold"] for c in rr["baseline_coefs"]] == [1, 2])
        # expected missing counts from the panel itself (train = seasons before test)
        exp_miss = {}
        for fold_id, test_season, train_seasons in (
            (1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])
        ):
            trm = panel["season"].astype(str).isin(train_seasons)
            tem = panel["season"].astype(str) == test_season
            exp_miss[fold_id] = (
                int(panel.loc[trm, sp["factor"]].isna().sum()),
                int(panel.loc[tem, sp["factor"]].isna().sum()),
            )
        for c in rr["look_coefs"]:
            f = c["fold"]
            m = p_all["fold"].to_numpy() == f
            n_miss = int(p_all.loc[m, fcol].isna().sum())
            ck(f"{name}_fold{f}_missing_test_count",
               n_miss == c["n_missing_test_imputed"] == exp_miss[f][1],
               (n_miss, c["n_missing_test_imputed"], exp_miss[f][1]))
            ck(f"{name}_fold{f}_missing_train_count",
               c["n_missing_train_imputed"] == exp_miss[f][0],
               (c["n_missing_train_imputed"], exp_miss[f][0]))
        if sp["factor"] != "layoff_log":
            ck(f"{name}_no_missing", all(
                c["n_missing_train_imputed"] == 0 and c["n_missing_test_imputed"] == 0
                for c in rr["look_coefs"]))
        else:
            ck(f"{name}_missing_imputed_nonzero", all(
                c["n_missing_train_imputed"] > 0 for c in rr["look_coefs"]))
        ck(f"{name}_fold_sign_flag",
           rr["both_folds_same_sign"] == bool(
               rr["by_fold"]["1"]["dBrier"] * rr["by_fold"]["2"]["dBrier"] > 0))
        ck(f"{name}_fold_brier_arithmetic",
           all(abs(brier(pb[p_all["fold"].to_numpy() == f],
                         y[p_all["fold"].to_numpy() == f]) - rr["by_fold"][str(f)]["brier_base"]) < 1e-12
               and abs(brier(pc[p_all["fold"].to_numpy() == f],
                             y[p_all["fold"].to_numpy() == f]) - rr["by_fold"][str(f)]["brier_chal"]) < 1e-12
               for f in (1, 2)))
        ck(f"{name}_hit_not_above_mean_raw",
           float(y.mean()) < rr["mean_p_raw"], (float(y.mean()), rr["mean_p_raw"]))

    names = list(SPECS)
    order = sorted(names, key=lambda n: r["looks"][n]["dBrier_raw_p"])
    running = 0.0
    for i, n in enumerate(order):
        adj = min(1.0, (3 - i) * r["looks"][n]["dBrier_raw_p"])
        running = max(running, adj)
        ck(f"holm_{n}", abs(running - r["looks"][n]["dBrier_holm_p"]) < 1e-12,
           (running, r["looks"][n]["dBrier_holm_p"]))
    ck("no_look_meets_shape", all(not r["looks"][n]["meets_shape_criterion"] for n in names))

    rows = []
    if LEDGER.exists():
        with LEDGER.open() as fh:
            for line in fh:
                if line.strip():
                    try:
                        o = json.loads(line)
                    except Exception:
                        continue
                    if o.get("sample_id") == SAMPLE_ID:
                        rows.append(o)
    ck("ledger_rows_3", len(rows) == 3, len(rows))
    by_var = {o["variant"]: o for o in rows}
    for n in names:
        sp = SPECS[n]
        o = by_var.get(sp["variant"])
        rr = r["looks"][n]
        ck(f"ledger_{n}_effect",
           o is not None and abs(o["effect"] - rr["dBrier"]) < 1e-12,
           None if o is None else (o["effect"], rr["dBrier"]))
        ck(f"ledger_{n}_ci",
           o is not None and abs(o["ci"][0] - rr["dBrier_ci"][0]) < 1e-12
           and abs(o["ci"][1] - rr["dBrier_ci"][1]) < 1e-12)
        ck(f"ledger_{n}_n_round",
           o is not None and o["n"] == N and o["round"] == "567")

    npass = sum(1 for c in checks if c["pass"])
    out = {"passed": npass, "total": len(checks), "all_pass": npass == len(checks),
           "checks": checks}
    (ROOT / "verification.json").write_text(json.dumps(out, indent=2))
    fails = [c for c in checks if not c["pass"]]
    print(f"{npass}/{len(checks)} PASS")
    for c in fails:
        print("FAIL", c)


if __name__ == "__main__":
    main()
