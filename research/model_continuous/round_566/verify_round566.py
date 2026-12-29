#!/usr/bin/env python3
"""Round 566 independent local verification from the saved compact test
predictions parquet and result JSON: counts, fold/market/side/cushion
arithmetic, Brier/log-loss re-derivation, game-cluster bootstrap CI/p
recomputation, calibration-band arithmetic, coefficients/guards, Holm p,
shape criterion, ledger rows and zero-comparison counts.

Writes verification.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent
SAMPLE_ID = "nba_alt_rung_highprob_calib_fs_wf_2023_2026"
LEDGER = ROOT.parent / "LOOK_LEDGER.jsonl"
SEED = 20261266
B_BOOT = 2000
MARKET_CODES = {0: "player_points", 1: "player_rebounds", 2: "player_assists", 3: "player_threes"}

SPECS = {
    "look1_all_rungs_platt": {
        "idx": 1, "n": 558876, "games": 874, "f1": 285793, "f2": 273083,
        "train_n": [263429, 549222],
        "variant": "look1_all_rungs_platt_dBrier_vs_raw",
        "fit_kind": "platt",
        "test_markets": {"player_points": 178718, "player_rebounds": 150557,
                         "player_assists": 125155, "player_threes": 104446},
        "sides": {0, 1},
    },
    "look2_yes_band_85_95_shift": {
        "idx": 2, "n": 35473, "games": 874, "f1": 18068, "f2": 17405,
        "train_n": [16906, 34974],
        "variant": "look2_yes_band_85_95_shift_dBrier_vs_raw",
        "fit_kind": "offset",
        "test_markets": None, "sides": {0},
    },
    "look3_no_band_85_95_shift": {
        "idx": 3, "n": 68272, "games": 874, "f1": 34922, "f2": 33350,
        "train_n": [31686, 66608],
        "variant": "look3_no_band_85_95_shift_dBrier_vs_raw",
        "fit_kind": "offset",
        "test_markets": None, "sides": {1},
    },
}


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def boot(d, gids, rng):
    uniq, inv = np.unique(gids, return_inverse=True)
    m = len(uniq)
    sums = np.bincount(inv, weights=d, minlength=m)
    cnts = np.bincount(inv, minlength=m).astype(float)
    idx = rng.integers(0, m, size=(B_BOOT, m))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge = (1 + np.sum(bs >= 0.0)) / (B_BOOT + 1)
    p_le = (1 + np.sum(bs <= 0.0)) / (B_BOOT + 1)
    return float(lo), float(hi), float(min(1.0, 2.0 * min(p_ge, p_le)))


def main():
    r = json.loads((ROOT / "result.json").read_text())
    meta = json.loads((ROOT / "extract_meta.json").read_text())
    tbl = pq.read_table(ROOT / "agent37_run/000/output/test_preds.parquet")
    cols = {c: tbl[c].to_numpy(zero_copy_only=False) for c in tbl.column_names}
    checks = []

    def ck(name, cond, detail=""):
        checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})

    # Extract metadata outcome-free checks
    ck("meta_sha_match", meta["sha_match"] is True)
    ck("meta_sha_expected", meta["sha256_src_parquet"] ==
       "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07")
    ck("meta_rows_73943", meta["main_rows"] == 73943, meta["main_rows"])
    ck("meta_games_1297", meta["main_games"] == 1297, meta["main_games"])
    ck("meta_rungs_822305", meta["complete_rungs"] == 822305, meta["complete_rungs"])
    ck("meta_rungs_games_1297", meta["complete_games"] == 1297, meta["complete_games"])
    ck("meta_side_counts", meta["complete_by_side"] == {"no": 579160, "yes": 243145},
       meta["complete_by_side"])
    ck("meta_season_counts",
       meta["complete_by_season"] == {"2023-24": 263429, "2024-25": 285793, "2025-26": 273083},
       meta["complete_by_season"])
    ck("meta_test_558876", meta["test_n"] == 558876, meta["test_n"])
    ck("meta_test_games_874", meta["test_games"] == 874, meta["test_games"])
    ck("meta_structure_ok", meta["structure_bad_cells"] == 0, meta["structure_bad_cells"])
    ck("meta_hit_ok", meta["hit_mismatch_cells"] == 0, meta["hit_mismatch_cells"])
    ck("meta_dup_keys_0", meta["duplicate_keys_gid_pid_market_side_k"] == 0)
    ck("meta_dup_alt_0", meta["duplicate_alt_line_keys"] == 0)
    ck("meta_bands_outcome_free", meta["outcome_metrics_computed_locally"] is False)

    # Panel block in result
    pn = r["panel"]
    ck("result_panel_rungs", pn["rungs"] == 822305, pn["rungs"])
    ck("result_panel_games", pn["games"] == 1297, pn["games"])
    ck("result_panel_side", pn["by_side"] == {"no": 579160, "yes": 243145}, pn["by_side"])
    ck("result_panel_season",
       pn["by_season"] == {"2023-24": 263429, "2024-25": 285793, "2025-26": 273083},
       pn["by_season"])
    ck("result_panel_test_n", pn["test_n"] == 558876)
    ck("result_panel_test_games", pn["test_games"] == 874)
    ck("rng_seed_base", r["rng_seed_base"] == SEED)
    ck("bootstrap_draws", r["bootstrap_draws"] == B_BOOT)

    ck("registered_3_looks", r["looks_registered"] == 3 and r["sample_id"] == SAMPLE_ID)
    ck("promotion_false", r.get("promotion") is False)
    ck("counts_zero_real_ask",
       r["counts"]["real_kalshi_comparisons"] == 0 and r["counts"]["held_out_oos"] == 0
       and r["counts"]["promotions"] == 0 and r["counts"]["prospective_legs"] == 0
       and r["counts"]["clock_snapshots"] == 0)
    ck("counts_exposed_rungs", r["counts"]["exposed_bookmaker_close_proxy_rungs"] == 558876)
    ck("counts_look_rows_total",
       r["counts"]["exposed_look_rows_total"] == 558876 + 35473 + 68272,
       r["counts"]["exposed_look_rows_total"])

    total_pred_rows = 558876 + 35473 + 68272
    ck("test_preds_total_rows", len(cols["look_id"]) == total_pred_rows, len(cols["look_id"]))

    for name, sp in SPECS.items():
        rr = r["looks"][name]
        m = cols["look_id"] == sp["idx"]
        gid = cols["gid_num"][m].astype(np.int64)
        fold = cols["fold"][m].astype(np.int64)
        side = cols["side_code"][m].astype(np.int64)
        mkt = cols["market_code"][m].astype(np.int64)
        kk = cols["k"][m].astype(np.int64)
        y = cols["y"][m].astype(np.float64)
        pr = cols["p_raw"][m].astype(np.float64)
        pc = cols["p_chal"][m].astype(np.float64)

        ck(f"{name}_rows_n", len(y) == sp["n"] and rr["n"] == sp["n"], (len(y), rr["n"]))
        ck(f"{name}_games", len(np.unique(gid)) == sp["games"] and rr["games"] == sp["games"],
           (len(np.unique(gid)), rr["games"]))
        ck(f"{name}_fold_n", int((fold == 1).sum()) == sp["f1"]
           and int((fold == 2).sum()) == sp["f2"],
           (int((fold == 1).sum()), int((fold == 2).sum())))
        ck(f"{name}_y_binary", set(np.unique(y).tolist()) <= {0.0, 1.0}, np.unique(y).tolist())
        ck(f"{name}_p_finite_range",
           bool(np.isfinite(pr).all() and np.isfinite(pc).all()
                and ((pr > 0) & (pr < 1)).all() and ((pc > 0) & (pc < 1)).all()))
        ck(f"{name}_sides", set(np.unique(side).tolist()) == sp["sides"],
           np.unique(side).tolist())
        if name == "look2_yes_band_85_95_shift":
            ck(f"{name}_band_raw", bool(((pr >= 0.85) & (pr < 0.95)).all()))
        if name == "look3_no_band_85_95_shift":
            ck(f"{name}_band_raw", bool(((pr >= 0.85) & (pr < 0.95)).all()))
        if sp["test_markets"] is not None:
            got = {MARKET_CODES[int(c)]: int((mkt == c).sum()) for c in np.unique(mkt)}
            ck(f"{name}_market_counts", got == sp["test_markets"], got)

        ck(f"{name}_brier_base", abs(brier(pr, y) - rr["brier_base"]) < 1e-12,
           (brier(pr, y), rr["brier_base"]))
        ck(f"{name}_brier_chal", abs(brier(pc, y) - rr["brier_chal"]) < 1e-12,
           (brier(pc, y), rr["brier_chal"]))
        db = (pc - y) ** 2 - (pr - y) ** 2
        dl = (-(y * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) + (1 - y) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
              + (y * np.log(np.clip(pr, 1e-12, 1 - 1e-12)) + (1 - y) * np.log(np.clip(1 - pr, 1e-12, 1 - 1e-12))))
        ck(f"{name}_dBrier", abs(float(np.mean(db)) - rr["dBrier"]) < 1e-12,
           (float(np.mean(db)), rr["dBrier"]))
        ck(f"{name}_ll_base", abs(logloss(pr, y) - rr["ll_base"]) < 1e-12)
        ck(f"{name}_ll_chal", abs(logloss(pc, y) - rr["ll_chal"]) < 1e-12)
        ck(f"{name}_dLogLoss", abs(float(np.mean(dl)) - rr["dLogLoss"]) < 1e-12)
        ck(f"{name}_hit", abs(float(np.mean(y)) - rr["hit"]) < 1e-12)
        ck(f"{name}_mean_p_raw", abs(float(np.mean(pr)) - rr["mean_p_raw"]) < 1e-12)
        ck(f"{name}_mean_p_chal", abs(float(np.mean(pc)) - rr["mean_p_chal"]) < 1e-12)

        rng = np.random.default_rng(SEED + sp["idx"])
        lo, hi, pval = boot(db, gid, rng)
        ck(f"{name}_ci_exact", abs(lo - rr["dBrier_ci"][0]) < 1e-10
           and abs(hi - rr["dBrier_ci"][1]) < 1e-10,
           ((lo, hi), rr["dBrier_ci"]))
        ck(f"{name}_raw_p_exact", abs(pval - rr["dBrier_raw_p"]) < 1e-10,
           (pval, rr["dBrier_raw_p"]))
        lo_ll, hi_ll, p_ll = boot(dl, gid, rng)
        ck(f"{name}_ll_ci_exact", abs(lo_ll - rr["dLogLoss_ci"][0]) < 1e-10
           and abs(hi_ll - rr["dLogLoss_ci"][1]) < 1e-10)
        ck(f"{name}_ll_raw_p_exact", abs(p_ll - rr["dLogLoss_raw_p"]) < 1e-10)
        ck(f"{name}_ci_covers_est",
           rr["dBrier_ci"][0] < rr["dBrier"] < rr["dBrier_ci"][1])

        for f in (1, 2):
            mf = fold == f
            bf = rr["by_fold"][str(f)]
            ck(f"{name}_fold{f}_n", int(mf.sum()) == bf["n"] == (sp["f1"] if f == 1 else sp["f2"]),
               (int(mf.sum()), bf["n"]))
            ck(f"{name}_fold{f}_games", int(len(np.unique(gid[mf]))) == bf["n_games"])
            ck(f"{name}_fold{f}_brier_base", abs(brier(pr[mf], y[mf]) - bf["brier_base"]) < 1e-12)
            ck(f"{name}_fold{f}_brier_chal", abs(brier(pc[mf], y[mf]) - bf["brier_chal"]) < 1e-12)
            ck(f"{name}_fold{f}_dBrier", abs(float(np.mean(db[mf])) - bf["dBrier"]) < 1e-12)
        ck(f"{name}_both_folds_same_sign",
           rr["both_folds_same_sign"] == bool(
               rr["by_fold"]["1"]["dBrier"] * rr["by_fold"]["2"]["dBrier"] > 0))

        for mk_code, mk_name in MARKET_CODES.items():
            mm = mkt == mk_code
            if mm.sum() == 0:
                continue
            bm = rr["by_market"][mk_name]
            ck(f"{name}_market_{mk_name}_n", int(mm.sum()) == bm["n"])
            ck(f"{name}_market_{mk_name}_dBrier",
               abs(float(np.mean(db[mm])) - bm["dBrier"]) < 1e-12)

        for sd_code, sd_name in ((0, "yes"), (1, "no")):
            ms = side == sd_code
            if ms.sum() == 0:
                continue
            bs = rr["by_side"][sd_name]
            ck(f"{name}_side_{sd_name}_n", int(ms.sum()) == bs["n"])
            ck(f"{name}_side_{sd_name}_dBrier",
               abs(float(np.mean(db[ms])) - bs["dBrier"]) < 1e-12)

        ck(f"{name}_by_k_sum", sum(v["n"] for v in rr["by_k"].values()) == sp["n"])
        ck(f"{name}_by_market_sum", sum(v["n"] for v in rr["by_market"].values()) == sp["n"])

        # game-equal sensitivity recomputed
        uniq, inv = np.unique(gid, return_inverse=True)
        gm = np.bincount(inv, weights=db, minlength=len(uniq)) / np.bincount(inv, minlength=len(uniq))
        ck(f"{name}_game_equal_dBrier",
           abs(float(gm.mean()) - rr["game_equal_weight_dBrier"]) < 1e-12,
           (float(gm.mean()), rr["game_equal_weight_dBrier"]))
        ck(f"{name}_row_equal_present",
           isinstance(rr.get("row_equal_weight_dBrier"), float)
           and np.isfinite(rr["row_equal_weight_dBrier"]))
        ck(f"{name}_row_equal_same_sign",
           rr["row_equal_weight_dBrier"] * rr["dBrier"] > 0,
           (rr["row_equal_weight_dBrier"], rr["dBrier"]))

        # calibration bands recompute from raw p
        bands = [0.0, 0.5, 0.70, 0.80, 0.85, 0.90, 0.95, 1.0]
        expected_rows = []
        for i in range(len(bands) - 1):
            lo_b, hi_b = bands[i], bands[i + 1]
            mb = (pr >= lo_b) & ((pr < hi_b) if hi_b < 1.0 else (pr <= 1.0))
            if mb.sum() == 0:
                continue
            expected_rows.append({
                "band": [lo_b, hi_b], "n": int(mb.sum()),
                "mean_p_raw": float(pr[mb].mean()),
                "mean_p_chal": float(pc[mb].mean()),
                "hit": float(y[mb].mean()),
                "raw_minus_hit": float(pr[mb].mean() - y[mb].mean()),
                "chal_minus_hit": float(pc[mb].mean() - y[mb].mean()),
            })
        got_rows = rr["descriptive_calibration_bands"]
        ok_cal = len(got_rows) == len(expected_rows)
        if ok_cal:
            for g_row, e_row in zip(got_rows, expected_rows):
                if g_row["band"] != e_row["band"] or g_row["n"] != e_row["n"]:
                    ok_cal = False
                    break
                for key in ("mean_p_raw", "mean_p_chal", "hit", "raw_minus_hit", "chal_minus_hit"):
                    if abs(g_row[key] - e_row[key]) > 1e-12:
                        ok_cal = False
                        break
                if not ok_cal:
                    break
        ck(f"{name}_calibration_bands_recompute", ok_cal,
           (len(got_rows), len(expected_rows)))
        ck(f"{name}_calibration_band_n_sum",
           sum(v["n"] for v in rr["descriptive_calibration_bands"]) == sp["n"])

        # coefficients and convergence guards
        coefs = rr["coefs"]
        ck(f"{name}_coef_folds", [c["fold"] for c in coefs] == [1, 2])
        ck(f"{name}_coef_train_n", [int(c["n_train"]) for c in coefs] == sp["train_n"],
           [c["n_train"] for c in coefs])
        if sp["fit_kind"] == "platt":
            ck(f"{name}_coef_keys",
               all(set(c["coef"].keys()) == {"const", "logit_p"} for c in coefs))
            ck(f"{name}_coef_grad", all(c["max_abs_grad"] < 1e-4 for c in coefs),
               [c["max_abs_grad"] for c in coefs])
            ck(f"{name}_slope_positive",
               all(c["coef"]["logit_p"] > 0 for c in coefs),
               [c["coef"]["logit_p"] for c in coefs])
        else:
            ck(f"{name}_coef_keys", all(set(c["coef"].keys()) == {"delta"} for c in coefs))
            ck(f"{name}_coef_grad", all(c["max_abs_grad"] < 1e-8 for c in coefs),
               [c["max_abs_grad"] for c in coefs])
            ck(f"{name}_delta_bounded", all(abs(c["coef"]["delta"]) < 5 for c in coefs),
               [c["coef"]["delta"] for c in coefs])
        ck(f"{name}_fits_ok", rr["fits_ok"] is True)
        ck(f"{name}_disjoint", rr["train_test_gid_disjoint"] is True)
        ck(f"{name}_max_grad_small", rr["max_abs_grad"] < 1e-4, rr["max_abs_grad"])

    # Holm and shape criterion recomputation
    names = list(SPECS)
    order = sorted(names, key=lambda n: r["looks"][n]["dBrier_raw_p"])
    running = 0.0
    for i, n in enumerate(order):
        adj = min(1.0, (3 - i) * r["looks"][n]["dBrier_raw_p"])
        running = max(running, adj)
        ck(f"holm_{n}", abs(running - r["looks"][n]["dBrier_holm_p"]) < 1e-12,
           (running, r["looks"][n]["dBrier_holm_p"]))
    ck("shape_flags_match",
       all(r["looks"][n]["meets_shape_criterion"] == bool(
           (r["looks"][n]["dBrier_ci"][1] < 0 or r["looks"][n]["dBrier_ci"][0] > 0)
           and r["looks"][n]["dBrier_holm_p"] < 0.05
           and r["looks"][n]["both_folds_same_sign"]
           and r["looks"][n]["dBrier"] < 0) for n in names))

    # descriptive curvature fields
    dc = r.get("descriptive_curvature_all_rungs") or {}
    ck("curv_present", bool(dc) and dc.get("n") == 558876 and dc.get("games") == 874,
       (dc.get("n"), dc.get("games")))
    ck("curv_ci_covers", bool(dc) and dc["dBrier_ci"][0] < dc["dBrier"] < dc["dBrier_ci"][1])
    ck("curv_fits_ok", bool(dc) and dc.get("fits_ok") is True)
    ck("curv_grad_small", bool(dc) and dc.get("max_abs_grad", 1.0) < 1e-4)

    # Ledger rows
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
           o is not None and o["n"] == sp["n"] and o["round"] == "566")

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
