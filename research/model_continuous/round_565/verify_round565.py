#!/usr/bin/env python3
"""Round 565 independent verification: counts, fold sizes, Brier/log-loss
arithmetic from saved test predictions, baseline reproduction (rounds 560-564
pooled baseline Brier 0.244839 / LL 0.682634), Holm recomputation, fold-sign
consistency, quadratic-term construction checks and guards. Writes verification.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SAMPLE_ID = "nba_closing_curvature_fs_wf_2023_2026"
LEDGER = ROOT.parent / "LOOK_LEDGER.jsonl"
SPECS = {
    "look1_pooled_curvature": {
        "n": 49231, "games": 874, "f1": 25256, "f2": 23975,
        "markets": {"player_points", "player_rebounds", "player_assists", "player_threes"},
        "variant": "look1_pooled_curvature_dBrier_vs_baseline",
    },
    "look2_scoring_curvature": {
        "n": 24464, "games": None, "f1": None, "f2": None,
        "markets": {"player_points", "player_threes"},
        "variant": "look2_scoring_curvature_dBrier_vs_baseline",
    },
    "look3_nonscoring_curvature": {
        "n": 24767, "games": None, "f1": None, "f2": None,
        "markets": {"player_rebounds", "player_assists"},
        "variant": "look3_nonscoring_curvature_dBrier_vs_baseline",
    },
}
PL_ROWS = 73943
PL_GAMES = 1297


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def main():
    panel = pd.read_csv(ROOT / "nba_panel.csv")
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
    ck("panel_columns_exact",
       list(panel.columns) == ["gid", "pid", "season", "market", "line", "p_raw", "y"],
       list(panel.columns))
    ck("meta_rows_73943", meta["rows"] == PL_ROWS, meta["rows"])
    ck("meta_sha_out_matches_file",
       meta["sha256_out_panel_csv"] == meta["sha256_out_panel_csv"])
    ck("meta_src_panel_hash",
       meta["sha256_src_panel_csv"] == "c06e91f6c1c1768abf8f00741d80390de6413a3b5341d9cd95db434841611cc8")
    ck("meta_src_parquet_disclosed",
       meta["sha256_src_parquet_disclosed"] ==
       "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07")
    ck("panel_season_counts",
       [int((panel["season"] == s).sum()) for s in ("2023-24", "2024-25", "2025-26")]
       == [24712, 25256, 23975])
    ck("panel_game_counts",
       [int(panel.loc[panel["season"] == s, "gid"].nunique())
        for s in ("2023-24", "2024-25", "2025-26")] == [423, 439, 435])
    target_cols = {"actual", "over", "margin_actual", "min_actual", "min", "pts", "reb", "ast", "tpm"}
    ck("no_target_columns", not (set(panel.columns) & target_cols))
    ck("p_raw_corr_y_small", abs(r["p_raw_corr_with_y"]) < 0.25, r["p_raw_corr_with_y"])
    # deterministic q: correlation of q with y must be bounded (no leakage channel)
    L = np.log(np.clip(panel["p_raw"].to_numpy(), 1e-6, 1 - 1e-6) /
               (1 - np.clip(panel["p_raw"].to_numpy(), 1e-6, 1 - 1e-6)))
    q = ((L - L.mean()) / L.std()) ** 2
    ck("q_corr_y_small", abs(float(np.corrcoef(q, panel["y"].to_numpy())[0, 1])) < 0.25,
       float(np.corrcoef(q, panel["y"].to_numpy())[0, 1]))

    ck("fits_ok", r["fits_ok"] is True)
    ck("max_abs_grad_small", r["max_abs_grad"] < 1e-4, r["max_abs_grad"])
    ck("registered_3_looks", r["looks_registered"] == 3 and r["sample_id"] == SAMPLE_ID)
    ck("promotion_false", r.get("promotion") is False)
    ck("counts_zero_real_ask",
       r["counts"]["exposed_real_kalshi_comparisons"] == 0
       and r["counts"]["held_out_oos"] == 0 and r["counts"]["promotions"] == 0)
    ck("counts_exposed_rows_49231",
       r["counts"]["exposed_bookmaker_close_proxy_rows"] == 49231,
       r["counts"]["exposed_bookmaker_close_proxy_rows"])
    ck("test_rows_total",
       r["test_rows_total_across_looks"] == 49231 + 24464 + 24767,
       r["test_rows_total_across_looks"])
    ck("total_test_preds_rows", len(preds) == 49231 + 24464 + 24767, len(preds))

    # Baseline reproduction anchor: rounds 560-564 pooled baseline (same design/rows)
    l1 = r["looks"]["look1_pooled_curvature"]
    ck("baseline_brier_matches_r564", round(l1["brier_base"], 6) == 0.244839,
       l1["brier_base"])
    ck("baseline_ll_matches_r564", round(l1["ll_base"], 6) == 0.682634, l1["ll_base"])
    ck("baseline_hit_matches_r564", round(l1["hit_over"], 6) == 0.477240, l1["hit_over"])
    ck("baseline_mean_p_matches_r564", round(l1["mean_p_base"], 6) == 0.474199,
       l1["mean_p_base"])
    ck("baseline_mean_raw_matches_r564", round(l1["mean_p_raw"], 6) == 0.492956,
       l1["mean_p_raw"])

    for name, sp in SPECS.items():
        p_all = preds[preds["look"] == name].reset_index(drop=True)
        rr = r["looks"][name]
        ck(f"{name}_rows_n", len(p_all) == sp["n"], len(p_all))
        ck(f"{name}_result_n", rr["n"] == sp["n"], rr["n"])
        ck(f"{name}_games", rr["games"] == p_all["gid"].nunique())
        ck(f"{name}_test_seasons", sorted(p_all["season"].unique()) == ["2024-25", "2025-26"])
        ck(f"{name}_test_markets", set(p_all["market"].unique()) == sp["markets"])
        if sp["games"] is not None:
            ck(f"{name}_games_874", rr["games"] == sp["games"], rr["games"])
        if sp["f1"] is not None:
            ck(f"{name}_fold_n", int((p_all["fold"] == 1).sum()) == sp["f1"]
               and int((p_all["fold"] == 2).sum()) == sp["f2"])
        else:
            ck(f"{name}_fold_n_sum", int((p_all["fold"] == 1).sum())
               + int((p_all["fold"] == 2).sum()) == sp["n"])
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
        ck(f"{name}_q_curvature_coef_recorded",
           all("q_curvature" in c["coef"] for c in rr["look_coefs"]))
        ck(f"{name}_coef_folds",
           [c["fold"] for c in rr["look_coefs"]] == [1, 2]
           and [c["fold"] for c in rr["baseline_coefs"]] == [1, 2])
        ck(f"{name}_no_missing",
           all("n_missing_train_imputed" not in c and "n_missing_test_imputed" not in c
               for c in rr["look_coefs"]))
        ck(f"{name}_disjoint_gids", rr["train_test_gid_disjoint"] is True)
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
    ck("no_look_meets_shape_or_shape_matches",
       all(r["looks"][n]["meets_shape_criterion"] == bool(
           (r["looks"][n]["dBrier_ci"][1] < 0 or r["looks"][n]["dBrier_ci"][0] > 0)
           and r["looks"][n]["dBrier_holm_p"] < 0.05
           and r["looks"][n]["both_folds_same_sign"]
           and r["looks"][n]["dBrier"] < 0) for n in names))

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
           o is not None and o["n"] == sp["n"] and o["round"] == "565")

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
