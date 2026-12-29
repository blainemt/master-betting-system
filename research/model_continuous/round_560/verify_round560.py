#!/usr/bin/env python3
"""Round 560 independent verification: counts, fold sizes, factor ranges,
Brier/log-loss arithmetic from saved test predictions, Holm recomputation,
fold-sign consistency, leakage/NaN guards. Writes verification.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
LOOK_COLS = {
    "look1_pull_lead": "p_look1_pull_lead",
    "look2_bench_share": "p_look2_bench_share",
    "look3_both": "p_look3_both",
}
SAMPLE_ID = "nba_coach_rest_rotation_fs_wf_2023_2026"
LEDGER = ROOT.parent / "LOOK_LEDGER.jsonl"


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def main():
    panel = pd.read_csv(ROOT / "nba_coach_rest_panel.csv")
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
    ck("panel_no_nan",
       bool(panel[["line", "p_raw", "y", "t_pull_when_leading", "t_bench_share"]].notna().all().all()))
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
    ck("test_rows_49231", len(preds) == 49231, len(preds))
    ck("test_games_874", preds["gid"].nunique() == 874, preds["gid"].nunique())
    ck("fold1_n_25256", int((preds["fold"] == 1).sum()) == 25256)
    ck("fold2_n_23975", int((preds["fold"] == 2).sum()) == 23975)
    ck("test_seasons", sorted(preds["season"].unique()) == ["2024-25", "2025-26"])
    ck("no_train_season_in_test", "2023-24" not in set(preds["season"].unique()))

    y = preds["y"].to_numpy().astype(float)
    pb = preds["p_base"].to_numpy(float)
    ck("baseline_no_nan", bool(np.isfinite(pb).all() and ((pb > 0) & (pb < 1)).all()))
    ck("baseline_brier_matches", abs(brier(pb, y) - r["baseline_test"]["brier"]) < 1e-12,
       (brier(pb, y), r["baseline_test"]["brier"]))
    ck("baseline_ll_matches", abs(logloss(pb, y) - r["baseline_test"]["logloss"]) < 1e-12)
    ck("baseline_hit_matches", abs(y.mean() - r["baseline_test"]["hit_over"]) < 1e-12)
    ck("baseline_mean_p_matches", abs(pb.mean() - r["baseline_test"]["mean_p"]) < 1e-12)

    for name, col in LOOK_COLS.items():
        p = preds[col].to_numpy(float)
        rr = r["looks"][name]
        ck(f"{name}_no_nan", bool(np.isfinite(p).all() and ((p > 0) & (p < 1)).all()))
        db = float(np.mean((p - y) ** 2) - np.mean((pb - y) ** 2))
        ck(f"{name}_dBrier_arithmetic", abs(db - rr["dBrier"]) < 1e-12, (db, rr["dBrier"]))
        ck(f"{name}_brier_chal", abs(brier(p, y) - rr["brier_chal"]) < 1e-12)
        ck(f"{name}_ll_chal", abs(logloss(p, y) - rr["ll_chal"]) < 1e-12)
        ck(f"{name}_n", rr["n"] == 49231 and rr["games"] == 874)
        for f in (1, 2):
            m = preds["fold"].to_numpy() == f
            dfold = float(np.mean((p[m] - y[m]) ** 2) - np.mean((pb[m] - y[m]) ** 2))
            ck(f"{name}_fold{f}_dBrier", abs(dfold - rr["by_fold"][str(f)]["dBrier"]) < 1e-12,
               (dfold, rr["by_fold"][str(f)]["dBrier"]))
            ck(f"{name}_fold{f}_n", int(m.sum()) == rr["by_fold"][str(f)]["n"])
        ci_excl = rr["dBrier_ci"][0] > 0 or rr["dBrier_ci"][1] < 0
        ci_same_sign = not ci_excl or ((rr["dBrier_ci"][0] > 0 and rr["dBrier_ci"][1] > 0) == (rr["dBrier"] > 0))
        ck(f"{name}_ci_sign_vs_p", ci_same_sign)
        ck(f"{name}_fold_sign_flag",
           bool((rr["by_fold"]["1"]["dBrier"] * rr["by_fold"]["2"]["dBrier"] > 0) == rr["both_folds_same_sign"]))

    names = ["look1_pull_lead", "look2_bench_share", "look3_both"]
    order = sorted(names, key=lambda n: r["looks"][n]["dBrier_raw_p"])
    running = 0.0
    for i, n in enumerate(order):
        adj = min(1.0, (3 - i) * r["looks"][n]["dBrier_raw_p"])
        running = max(running, adj)
        ck(f"holm_{n}", abs(running - r["looks"][n]["dBrier_holm_p"]) < 1e-12,
           (running, r["looks"][n]["dBrier_holm_p"]))
    ck("no_look_meets_shape", all(not r["looks"][n]["meets_shape_criterion"] for n in names))

    ck("fits_ok", r["fits_ok"] is True)
    ck("max_abs_grad_small", r["max_abs_grad"] < 1e-4, r["max_abs_grad"])
    ck("registered_3_looks",
       r["looks_registered"] == 3 and r["sample_id"] == SAMPLE_ID)
    ck("promotion_false", r.get("promotion") is False)
    ck("counts_zero_real_ask",
       r["counts"]["exposed_real_kalshi_comparisons"] == 0
       and r["counts"]["held_out_oos"] == 0 and r["counts"]["promotions"] == 0)

    target_cols = {"actual", "over", "margin_actual", "min_actual", "min",
                   "pts", "reb", "ast", "tpm"}
    ck("no_target_columns", not (set(panel.columns) & target_cols))
    ck("t_pull_corr_y_small", abs(float(panel["t_pull_when_leading"].corr(panel["y"]))) < 0.25,
       float(panel["t_pull_when_leading"].corr(panel["y"])))
    ck("t_bench_corr_y_small", abs(float(panel["t_bench_share"].corr(panel["y"]))) < 0.25,
       float(panel["t_bench_share"].corr(panel["y"])))
    ck("t_pull_terciles_n_sum",
       sum(v["n"] for v in r["descriptive"]["t_pull_when_leading_terciles"].values()) == 49231)
    ck("t_bench_terciles_n_sum",
       sum(v["n"] for v in r["descriptive"]["t_bench_share_terciles"].values()) == 49231)
    ck("panel_factor_ranges",
       abs(float(panel["t_pull_when_leading"].median()) - 11.963615972498701) < 1e-9
       and abs(float(panel["t_bench_share"].median()) - 0.3733548874079262) < 1e-9)
    c1 = r["look_coefs"]["look1_pull_lead"]
    ck("look1_train_coef_recorded", all("z_t_pull_when_leading" in x["coef"] for x in c1))
    c2 = r["look_coefs"]["look2_bench_share"]
    ck("look2_train_coef_recorded", all("z_t_bench_share" in x["coef"] for x in c2))
    c3 = r["look_coefs"]["look3_both"]
    ck("look3_train_coef_recorded",
       all("z_t_pull_when_leading" in x["coef"] and "z_t_bench_share" in x["coef"] for x in c3))

    # Ledger rows for this sample are present (3 rows, exact effect/ci match)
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
    for n, v in [("look1_pull_lead", "look1_pull_lead_dBrier_vs_baseline"),
                 ("look2_bench_share", "look2_bench_share_dBrier_vs_baseline"),
                 ("look3_both", "look3_both_dBrier_vs_baseline")]:
        o = by_var.get(v)
        ck(f"ledger_{n}_effect", o is not None and abs(o["effect"] - r["looks"][n]["dBrier"]) < 1e-12,
           None if o is None else (o["effect"], r["looks"][n]["dBrier"]))
        ck(f"ledger_{n}_ci", o is not None and
           abs(o["ci"][0] - r["looks"][n]["dBrier_ci"][0]) < 1e-12 and
           abs(o["ci"][1] - r["looks"][n]["dBrier_ci"][1]) < 1e-12)
        ck(f"ledger_{n}_n", o is not None and o["n"] == 49231 and o["round"] == "560")

    npass = sum(1 for c in checks if c["pass"])
    out = {"passed": npass, "total": len(checks), "all_pass": npass == len(checks), "checks": checks}
    (ROOT / "verification.json").write_text(json.dumps(out, indent=2))
    print(f"{npass}/{len(checks)} verification checks PASS")
    for c in checks:
        if not c["pass"]:
            print("FAIL", c)
    assert out["all_pass"], "verification failed"


if __name__ == "__main__":
    main()
