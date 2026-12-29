#!/usr/bin/env python3
"""Round 562 independent verification: counts, fold sizes, factor ranges and
missingness, Brier/log-loss arithmetic from saved test predictions, Holm
recomputation, fold-sign consistency, leakage/NaN guards. Writes verification.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SAMPLE_ID = "nba_size_national_tz_fs_wf_2023_2026"
LEDGER = ROOT.parent / "LOOK_LEDGER.jsonl"
SPECS = {
    "look1_height_delta_pos_rebounds": {
        "market": "player_rebounds", "factor": "height_delta_pos",
        "n": 12719, "games": 872, "f1": 6468, "f2": 6251,
        "panel_rows": 19146, "panel_games": 1295,
        "variant": "look1_height_delta_pos_rebounds_dBrier_vs_baseline",
    },
    "look2_national_points": {
        "market": "player_points", "factor": "national",
        "n": 12957, "games": 874, "f1": 6560, "f2": 6397,
        "panel_rows": 19347, "panel_games": 1297,
        "variant": "look2_national_points_dBrier_vs_baseline",
    },
    "look3_tz_abs_points": {
        "market": "player_points", "factor": "tz_abs",
        "n": 12957, "games": 874, "f1": 6560, "f2": 6397,
        "panel_rows": 19347, "panel_games": 1297,
        "variant": "look3_tz_abs_points_dBrier_vs_baseline",
    },
}


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def main():
    panel = pd.read_csv(ROOT / "nba_size_national_tz_panel.csv")
    preds = pd.read_csv(ROOT / "agent37_run/000/output/test_preds.csv")
    r = json.loads((ROOT / "result.json").read_text())
    meta = json.loads((ROOT / "extract_meta.json").read_text())
    checks = []

    def ck(name, cond, detail=""):
        checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})

    ck("panel_rows_73943", len(panel) == 73943, len(panel))
    ck("panel_games_1297", panel["gid"].nunique() == 1297, panel["gid"].nunique())
    ck("panel_markets", set(panel["market"].unique()) ==
       {"player_points", "player_rebounds", "player_assists", "player_threes"})
    ck("panel_seasons", sorted(panel["season"].unique()) == ["2023-24", "2024-25", "2025-26"])
    ck("panel_no_nan_core",
       bool(panel[["line", "p_raw", "y"]].notna().all().all()))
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
    ck("meta_rows_73943", meta["rows"] == 73943, meta["rows"])
    target_cols = {"actual", "over", "margin_actual", "min_actual", "min",
                   "pts", "reb", "ast", "tpm"}
    ck("no_target_columns", not (set(panel.columns) & target_cols))

    ck("fits_ok", r["fits_ok"] is True)
    ck("max_abs_grad_small", r["max_abs_grad"] < 1e-4, r["max_abs_grad"])
    ck("registered_3_looks", r["looks_registered"] == 3 and r["sample_id"] == SAMPLE_ID)
    ck("promotion_false", r.get("promotion") is False)
    ck("counts_zero_real_ask",
       r["counts"]["exposed_real_kalshi_comparisons"] == 0
       and r["counts"]["held_out_oos"] == 0 and r["counts"]["promotions"] == 0)
    ck("test_rows_total", r["test_rows_total_across_looks"] == 12719 + 12957 + 12957,
       r["test_rows_total_across_looks"])
    ck("total_test_preds_rows", len(preds) == 12719 + 12957 + 12957, len(preds))

    for name, sp in SPECS.items():
        p_all = preds[preds["look"] == name].reset_index(drop=True)
        rr = r["looks"][name]
        ck(f"{name}_market_rows_n", rr["market"] == sp["market"] and len(p_all) == sp["n"],
           (rr["market"], len(p_all)))
        ck(f"{name}_games", rr["games"] == sp["games"] and p_all["gid"].nunique() == sp["games"])
        ck(f"{name}_panel_rows", rr["panel_rows"] == sp["panel_rows"]
           and rr["panel_games"] == sp["panel_games"])
        ck(f"{name}_fold_n", int((p_all["fold"] == 1).sum()) == sp["f1"]
           and int((p_all["fold"] == 2).sum()) == sp["f2"])
        ck(f"{name}_test_seasons",
           sorted(p_all["season"].unique()) == ["2024-25", "2025-26"])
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
        ck(f"{name}_mean_raw_matches", abs(p_all["p_raw"].mean() - rr["mean_p_raw"]) < 1e-12)
        for f in (1, 2):
            m = p_all["fold"].to_numpy() == f
            dfold = brier(pc[m], y[m]) - brier(pb[m], y[m])
            ck(f"{name}_fold{f}_dBrier",
               abs(dfold - rr["by_fold"][str(f)]["dBrier"]) < 1e-12,
               (dfold, rr["by_fold"][str(f)]["dBrier"]))
            ck(f"{name}_fold{f}_n", int(m.sum()) == rr["by_fold"][str(f)]["n"])
            ck(f"{name}_fold{f}_games",
               int(p_all.loc[m, "gid"].nunique()) == rr["by_fold"][str(f)]["n_games"])
        ck(f"{name}_fold_sign_flag",
           bool((rr["by_fold"]["1"]["dBrier"] * rr["by_fold"]["2"]["dBrier"] > 0)
                == rr["both_folds_same_sign"]))
        # factor missingness on panel matches extract meta
        fcol = f"factor_{sp['factor']}"
        ck(f"{name}_factor_col_present", fcol in p_all.columns)
        pm = meta["panels"][f"{sp['market']}:{sp['factor']}"]
        ck(f"{name}_factor_corr_y_small",
           abs(pm["corr_with_y"]) < 0.25, pm["corr_with_y"])
        ck(f"{name}_factor_stats_match",
           abs(pm["stats"]["median"] - float(panel.loc[panel["market"] == sp["market"],
                                                        sp["factor"]].median())) < 1e-12)
        ck(f"{name}_train_coef_recorded",
           all(f"z_{sp['factor']}" in c["coef"] for c in rr["look_coefs"]))
        ck(f"{name}_coef_folds",
           [c["fold"] for c in rr["look_coefs"]] == [1, 2]
           and [c["fold"] for c in rr["baseline_coefs"]] == [1, 2])
        ck(f"{name}_missing_counts_nonneg",
           all(c["n_missing_train_imputed"] >= 0 and c["n_missing_test_imputed"] >= 0
               for c in rr["look_coefs"]))
        # test imputed counts equal count of NaN factor on test rows per fold
        for c in rr["look_coefs"]:
            f = c["fold"]
            m = p_all["fold"].to_numpy() == f
            n_miss = int(p_all.loc[m, fcol].isna().sum())
            ck(f"{name}_fold{f}_missing_test_count",
               n_miss == c["n_missing_test_imputed"], (n_miss, c["n_missing_test_imputed"]))

    names = ["look1_height_delta_pos_rebounds", "look2_national_points", "look3_tz_abs_points"]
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
           o is not None and o["n"] == sp["n"] and o["round"] == "562")

    npass = sum(1 for c in checks if c["pass"])
    out = {"passed": npass, "total": len(checks), "all_pass": npass == len(checks),
           "checks": checks}
    (ROOT / "verification.json").write_text(json.dumps(out, indent=2))
    print(f"{npass}/{len(checks)} verification checks PASS")
    for c in checks:
        if not c["pass"]:
            print("FAIL", c)
    assert out["all_pass"], "verification failed"


if __name__ == "__main__":
    main()
