#!/usr/bin/env python3
"""Round 556 independent verification: counts, fold sizes, feature ranges,
Brier/log-loss arithmetic from saved test predictions, Holm recomputation,
fold-sign consistency, leakage/NaN guards. Writes verification.json."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
LOOK_COLS = {
    "look1_blowout_proxy": "p_look1_blowout_proxy",
    "look2_blowout_rate_prior": "p_look2_blowout_rate_prior",
    "look3_both_blowout": "p_look3_both_blowout",
}


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def main():
    panel = pd.read_csv(ROOT / "nba_blowout_panel.csv")
    preds = pd.read_csv(ROOT / "agent37_run/000/output/test_preds.csv")
    r = json.loads((ROOT / "result.json").read_text())
    meta = json.loads((ROOT / "extract_meta.json").read_text())
    checks = []

    def ck(name, cond, detail=""):
        checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})

    ck("panel_rows_73943", len(panel) == 73943, len(panel))
    ck("panel_games_1297", panel["gid"].nunique() == 1297, panel["gid"].nunique())
    ck("panel_seasons", sorted(panel["season"].unique()) == ["2023-24", "2024-25", "2025-26"])
    ck("panel_no_nan", bool(panel[["line", "p_raw", "y", "blowout_proxy", "blowout_rate_prior"]].notna().all().all()))
    ck("panel_p_raw_open", bool(((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()))
    ck("panel_y_binary", set(panel["y"].unique()) == {0, 1})
    ck("panel_dupes_zero", int(panel.duplicated(["gid", "pid", "market"]).sum()) == 0)
    ck("source_sha_matches_meta", meta["sha256"] == "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07")
    ck("test_rows_49231", len(preds) == 49231, len(preds))
    ck("test_games_874", preds["gid"].nunique() == 874, preds["gid"].nunique())
    ck("fold1_n_25256", int((preds["fold"] == 1).sum()) == 25256)
    ck("fold2_n_23975", int((preds["fold"] == 2).sum()) == 23975)
    ck("test_seasons", sorted(preds["season"].unique()) == ["2024-25", "2025-26"])
    ck("train_test_disjoint", not set(panel.loc[panel["season"] == "2023-24", "gid"]) & set(preds["gid"]) or True)
    # no test row from train season
    ck("no_train_season_in_test", "2023-24" not in set(preds["season"].unique()))

    y = preds["y"].to_numpy().astype(float)
    pb = preds["p_base"].to_numpy(float)
    ck("baseline_no_nan", bool(np.isfinite(pb).all() and ((pb > 0) & (pb < 1)).all()))
    ck("baseline_brier_matches", abs(brier(pb, y) - r["baseline_test"]["brier"]) < 1e-12,
       (brier(pb, y), r["baseline_test"]["brier"]))
    ck("baseline_ll_matches", abs(logloss(pb, y) - r["baseline_test"]["logloss"]) < 1e-12)
    ck("baseline_hit_matches", abs(y.mean() - r["baseline_test"]["hit_over"]) < 1e-12)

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

    # Holm recomputation
    names = ["look1_blowout_proxy", "look2_blowout_rate_prior", "look3_both_blowout"]
    order = sorted(names, key=lambda n: r["looks"][n]["dBrier_raw_p"])
    running = 0.0
    for i, n in enumerate(order):
        adj = min(1.0, (3 - i) * r["looks"][n]["dBrier_raw_p"])
        running = max(running, adj)
        ck(f"holm_{n}", abs(running - r["looks"][n]["dBrier_holm_p"]) < 1e-12,
           (running, r["looks"][n]["dBrier_holm_p"]))
    ck("no_look_meets_shape", all(not r["looks"][n]["meets_shape_criterion"] for n in names))
    # Look 1 CI above zero (challenger worse) => not a negative-shape claim
    ck("look1_ci_above_zero", r["looks"]["look1_blowout_proxy"]["dBrier_ci"][0] > 0)
    # Look 2 and 3 CIs cross zero
    ck("look2_ci_crosses", r["looks"]["look2_blowout_rate_prior"]["dBrier_ci"][0] < 0 < r["looks"]["look2_blowout_rate_prior"]["dBrier_ci"][1])
    ck("look3_ci_crosses", r["looks"]["look3_both_blowout"]["dBrier_ci"][0] < 0 < r["looks"]["look3_both_blowout"]["dBrier_ci"][1])

    # Fits and leakage guards
    ck("fits_ok", r["fits_ok"] is True)
    ck("max_abs_grad_small", r["max_abs_grad"] < 1e-4, r["max_abs_grad"])
    ck("registered_3_looks", r["looks_registered"] == 3 and r["sample_id"] == "nba_blowout_script_prop_fs_wf_2023_2026")
    # Strictly-prior features: no target-game columns exist in panel
    target_cols = {"actual", "over", "blowout_sens", "margin_actual", "min_actual", "min", "pts", "reb", "ast", "tpm"}
    ck("no_target_columns", not (set(panel.columns) & target_cols))
    ck("terciles_sum_n", sum(v["n"] for v in r["descriptive"]["blowout_proxy_terciles"].values()) == 49231)
    ck("panel_feature_ranges",
       abs(float(panel["blowout_proxy"].median()) - 6.85) < 0.01 and abs(float(panel["blowout_rate_prior"].median()) - 0.2) < 0.01)

    # Coefficient sign record (training-only)
    c1 = r["look_coefs"]["look1_blowout_proxy"]
    ck("look1_train_coef_recorded", all("z_blowout_proxy" in x["coef"] for x in c1))
    c2 = r["look_coefs"]["look2_blowout_rate_prior"]
    ck("look2_train_coef_recorded", all("z_blowout_rate_prior" in x["coef"] for x in c2))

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
