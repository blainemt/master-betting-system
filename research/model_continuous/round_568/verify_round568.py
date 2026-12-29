#!/usr/bin/env python3
"""Round 568 independent verification (streaming CSV, numpy only):
counts, fold sizes, preflight consistency, Brier/log-loss arithmetic from saved
test predictions, bootstrap CI/p recomputation, Holm recomputation, ledger
registration and leakage guards. Writes verification.json.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SAMPLE_ID = "nba_player_random_intercept_calib_fs_wf_2023_2026"
LEDGER = ROOT.parent / "LOOK_LEDGER.jsonl"
LOOK_NAMES = ["look1_pooled_all_markets_dBrier",
              "look2_scoring_markets_dBrier",
              "look3_non_scoring_markets_dBrier"]
VARIANT = {
    "look1_pooled_all_markets_dBrier": "look1_pooled_all_markets_dBrier_vs_baseline",
    "look2_scoring_markets_dBrier": "look2_scoring_markets_dBrier_vs_baseline",
    "look3_non_scoring_markets_dBrier": "look3_non_scoring_markets_dBrier_vs_baseline",
}
N = 49231
GAMES = 874
F1 = 25256
F2 = 23975
PL_ROWS = 73943
PL_GAMES = 1297
SEED = 20261268
B_BOOT = 2000
LAM_GRID = [10.0, 25.0, 50.0, 100.0, 200.0, 400.0, 800.0]
MARKET_TEST_ROWS = {"player_points": 12957, "player_rebounds": 12719,
                    "player_assists": 12048, "player_threes": 11507}
# looks 2 and 3 partition look 1 (scoring vs non-scoring markets)
EXPECTED_PRED_ROWS = N + 24464 + 24767
LOOK_FOLD_N = {
    "look1_pooled_all_markets_dBrier": (25256, 23975),
    "look2_scoring_markets_dBrier": (12486, 11978),
    "look3_non_scoring_markets_dBrier": (12770, 11997),
}
# per-market fold test rows from the preflight
MARKET_FOLD1 = {"player_points": 6560, "player_rebounds": 6468,
                "player_assists": 6302, "player_threes": 5926}
MARKET_FOLD2 = {"player_points": 6397, "player_rebounds": 6251,
                "player_assists": 5746, "player_threes": 5581}
LOOK_MARKETS = {
    "look1_pooled_all_markets_dBrier": {"player_points", "player_rebounds",
                                        "player_assists", "player_threes"},
    "look2_scoring_markets_dBrier": {"player_points", "player_threes"},
    "look3_non_scoring_markets_dBrier": {"player_rebounds", "player_assists"},
}


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def cluster_boot(d, gids, rng, B=B_BOOT):
    dg = {}
    for g, v in zip(gids, d):
        a = dg.get(g)
        if a is None:
            dg[g] = [float(v), 1]
        else:
            a[0] += float(v)
            a[1] += 1
    keys = sorted(dg)
    sums = np.array([dg[k][0] for k in keys], dtype=float)
    cnts = np.array([dg[k][1] for k in keys], dtype=float)
    m = len(sums)
    idx = rng.integers(0, m, size=(B, m))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge = (1 + np.sum(bs >= 0.0)) / (B + 1)
    p_le = (1 + np.sum(bs <= 0.0)) / (B + 1)
    return float(lo), float(hi), float(min(1.0, 2.0 * min(p_ge, p_le)))


def main():
    r = json.loads((ROOT / "result.json").read_text())
    pf = json.loads((ROOT / "preflight_568.json").read_text())
    checks = []

    def ck(name, cond, detail=""):
        checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})

    # ---------------- preflight
    ck("pf_rows_73943", pf["rows"] == PL_ROWS, pf["rows"])
    ck("pf_games_1297", pf["games"] == PL_GAMES, pf["games"])
    ck("pf_seasons", pf["seasons"] == {"2023-24": 24712, "2024-25": 25256, "2025-26": 23975},
       pf["seasons"])
    ck("pf_games_by_season", pf["games_by_season"] == {"2023-24": 423, "2024-25": 439, "2025-26": 435},
       pf["games_by_season"])
    ck("pf_markets", pf["markets"] == {"player_assists": 18195, "player_points": 19347,
                                       "player_rebounds": 19146, "player_threes": 17255},
       pf["markets"])
    ck("pf_n_players_positive", pf["n_players"] > 0 and pf["n_player_market_groups"] > 0,
       (pf["n_players"], pf["n_player_market_groups"]))
    ck("pf_sha", pf["sha256_src"] == "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07")
    ck("pf_fold_counts",
       [(f["n_train"], f["n_test"], f["games_train"], f["games_test"]) for f in pf["folds"]]
       == [(24712, 25256, 423, 439), (49968, 23975, 862, 435)])

    # ---------------- streaming test_preds.csv
    cols = ["look", "gid", "pid", "market", "season", "fold", "y", "p_raw",
            "p_base", "p_chal", "p_chal_player_only", "b_group"]
    data = {n: {c: [] for c in cols} for n in LOOK_NAMES}
    total_rows = 0
    with open(ROOT / "agent37_run/000/output/test_preds.csv", newline="") as fh:
        rd = csv.DictReader(fh)
        ck("preds_header", rd.fieldnames == cols, rd.fieldnames)
        for row in rd:
            total_rows += 1
            d = data[row["look"]]
            for c in cols:
                d[c].append(row[c])
    ck("total_preds_rows", total_rows == EXPECTED_PRED_ROWS, total_rows)

    # ---------------- top-level
    ck("sample_id", r["sample_id"] == SAMPLE_ID, r["sample_id"])
    ck("registered_3_looks", r["looks_registered"] == 3)
    ck("promotion_false", r.get("promotion") is False)
    ck("counts_zero",
       r["counts"]["exposed_real_kalshi_comparisons"] == 0
       and r["counts"]["prospective_legs"] == 0
       and r["counts"]["held_out_oos"] == 0
       and r["counts"]["clock_snapshots"] == 0
       and r["counts"]["promotions"] == 0)
    ck("counts_exposed_rows", r["counts"]["exposed_bookmaker_close_proxy_rows"] == N,
       r["counts"]["exposed_bookmaker_close_proxy_rows"])
    ck("test_rows_total", r["test_rows_total_across_looks"] == EXPECTED_PRED_ROWS,
       r["test_rows_total_across_looks"])
    ck("panel_rows", r["panel_rows"] == PL_ROWS and r["panel_games"] == PL_GAMES,
       (r["panel_rows"], r["panel_games"]))
    ck("fits_ok", r["fits_ok"] is True)
    ck("max_abs_grad_small", r["max_abs_grad"] < 1e-4, r["max_abs_grad"])
    ck("src_sha", r["sha256_src"] == "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07")

    # ---------------- fold fits
    for fold_id, test_season, train_seasons in ((1, "2024-25", ["2023-24"]),
                                                (2, "2025-26", ["2023-24", "2024-25"])):
        fi = r["fold_info"][str(fold_id)]
        pff = [f for f in pf["folds"] if f["fold"] == fold_id][0]
        ck(f"fold{fold_id}_train_seasons", fi["train_seasons"] == train_seasons)
        ck(f"fold{fold_id}_n_train", fi["n_train"] == pff["n_train"],
           (fi["n_train"], pff["n_train"]))
        ck(f"fold{fold_id}_n_test", fi["n_test"] == pff["n_test"],
           (fi["n_test"], pff["n_test"]))
        ck(f"fold{fold_id}_games_test", fi["games_test"] == pff["games_test"])
        b = fi["baseline_coef"]
        ck(f"fold{fold_id}_baseline_coef_finite",
           all(np.isfinite(b[k]) for k in ("const", "logit_p", "line")))
        ck(f"fold{fold_id}_baseline_grad", fi["baseline_max_abs_grad"] < 1e-4,
           fi["baseline_max_abs_grad"])
        ch = fi["challenger"]
        ck(f"fold{fold_id}_lam_in_grid", float(ch["lam_selected"]) in LAM_GRID,
           ch["lam_selected"])
        ck(f"fold{fold_id}_lml_curve_keys", set(ch["lml_by_lam"]) == {str(x) for x in LAM_GRID})
        best = max(LAM_GRID, key=lambda l: ch["lml_by_lam"][str(l)])
        ck(f"fold{fold_id}_lam_is_argmax", float(ch["lam_selected"]) == float(best),
           (ch["lam_selected"], best))
        ck(f"fold{fold_id}_ch_grad", ch["max_abs_grad"] < 1e-4, ch["max_abs_grad"])
        ck(f"fold{fold_id}_ch_n_groups",
           ch["n_groups_train"] == pff["train_player_market_groups"],
           (ch["n_groups_train"], pff["train_player_market_groups"]))
        ck(f"fold{fold_id}_ch_b_stats",
           ch["b_sd"] >= 0 and ch["b_max_abs"] >= ch["b_mean_abs"] >= 0
           and 0 <= ch["b_frac_abs_lt_1e6"] <= 1)
        ck(f"fold{fold_id}_ch_beta_finite",
           all(np.isfinite(ch["beta"][k]) for k in ("const", "logit_p", "line")))
        ck(f"fold{fold_id}_unseen_matches_pf",
           fi["n_test_rows_unseen_player_market_group"]
           == pff["test_rows_unseen_player_market_group"],
           (fi["n_test_rows_unseen_player_market_group"],
            pff["test_rows_unseen_player_market_group"]))
        ck(f"fold{fold_id}_seen_groups_matches_pf",
           fi["n_test_groups"] == pff["test_player_market_groups_seen_in_train"],
           (fi["n_test_groups"], pff["test_player_market_groups_seen_in_train"]))
        po = fi["player_only_descriptive"]
        ck(f"fold{fold_id}_po_n_groups",
           po["n_groups_train"] == pff["train_players"],
           (po["n_groups_train"], pff["train_players"]))
        ck(f"fold{fold_id}_po_lam_in_grid",
           float(po["lam_selected"]) in LAM_GRID, po["lam_selected"])
        ck(f"fold{fold_id}_po_grad", po["max_abs_grad"] < 1e-4, po["max_abs_grad"])

    # ---------------- per look
    for name in LOOK_NAMES:
        d = data[name]
        rr = r["looks"][name]
        y = np.array([float(x) for x in d["y"]])
        pb = np.array([float(x) for x in d["p_base"]])
        pc = np.array([float(x) for x in d["p_chal"]])
        po = np.array([float(x) for x in d["p_chal_player_only"]])
        praw = np.array([float(x) for x in d["p_raw"]])
        bg = np.array([float(x) for x in d["b_group"]])
        fold = np.array([int(x) for x in d["fold"]])
        gid = np.array(d["gid"], dtype=object)
        mkt = np.array(d["market"], dtype=object)
        season = np.array(d["season"], dtype=object)
        pid = np.array(d["pid"], dtype=object)

        exp_n = N if name == LOOK_NAMES[0] else (
            MARKET_TEST_ROWS["player_points"] + MARKET_TEST_ROWS["player_threes"]
            if name == LOOK_NAMES[1] else
            MARKET_TEST_ROWS["player_rebounds"] + MARKET_TEST_ROWS["player_assists"])
        ck(f"{name}_n", len(y) == rr["n"] == exp_n, (len(y), rr["n"], exp_n))
        ck(f"{name}_games", len(set(gid)) == rr["games"])
        if name == LOOK_NAMES[0]:
            ck(f"{name}_games_874", rr["games"] == GAMES, rr["games"])
        exp_fold = LOOK_FOLD_N[name]
        ck(f"{name}_fold_n", int((fold == 1).sum()) == exp_fold[0]
           and int((fold == 2).sum()) == exp_fold[1],
           (int((fold == 1).sum()), int((fold == 2).sum()), exp_fold))
        ck(f"{name}_test_seasons",
           set(season) == {"2024-25", "2025-26"}, sorted(set(season)))
        ck(f"{name}_markets", set(mkt) == LOOK_MARKETS[name], sorted(set(mkt)))
        ck(f"{name}_market_counts",
           {m: int((mkt == m).sum()) for m in set(mkt)}
           == {m: MARKET_TEST_ROWS[m] for m in LOOK_MARKETS[name]})
        ck(f"{name}_market_fold_counts", all(
            int(((mkt == m) & (fold == 1)).sum()) == MARKET_FOLD1[m]
            and int(((mkt == m) & (fold == 2)).sum()) == MARKET_FOLD2[m]
            for m in LOOK_MARKETS[name]))
        triples = list(zip(gid, pid, mkt))
        ck(f"{name}_unique_rows", len(set(triples)) == len(triples), len(triples))
        ck(f"{name}_y_binary", set(y.astype(int)) == {0, 1})
        ck(f"{name}_preds_open",
           bool(np.isfinite(pb).all() and np.isfinite(pc).all() and np.isfinite(po).all()
                and ((pb > 0) & (pb < 1)).all() and ((pc > 0) & (pc < 1)).all()
                and ((po > 0) & (po < 1)).all()))
        ck(f"{name}_p_raw_open", bool(((praw > 0) & (praw < 1)).all()))
        ck(f"{name}_b_group_finite", bool(np.isfinite(bg).all()))
        ck(f"{name}_base_brier", abs(brier(pb, y) - rr["brier_base"]) < 1e-12,
           (brier(pb, y), rr["brier_base"]))
        ck(f"{name}_chal_brier", abs(brier(pc, y) - rr["brier_chal"]) < 1e-12)
        ck(f"{name}_base_ll", abs(logloss(pb, y) - rr["ll_base"]) < 1e-12)
        ck(f"{name}_chal_ll", abs(logloss(pc, y) - rr["ll_chal"]) < 1e-12)
        db = brier(pc, y) - brier(pb, y)
        ck(f"{name}_dBrier", abs(db - rr["dBrier"]) < 1e-12, (db, rr["dBrier"]))
        dl = logloss(pc, y) - logloss(pb, y)
        ck(f"{name}_dLL", abs(dl - rr["dLogLoss"]) < 1e-12, (dl, rr["dLogLoss"]))
        # bootstrap reproduction
        dvec = (pc - y) ** 2 - (pb - y) ** 2
        lvec = (-(y * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) + (1 - y) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
                + (y * np.log(np.clip(pb, 1e-12, 1 - 1e-12)) + (1 - y) * np.log(np.clip(1 - pb, 1e-12, 1 - 1e-12))))
        rng = np.random.default_rng(SEED)
        lo, hi, pval = cluster_boot(dvec, gid, rng)
        lo_ll, hi_ll, p_ll = cluster_boot(lvec, gid, rng)
        ck(f"{name}_ci_recompute",
           abs(lo - rr["dBrier_ci"][0]) < 1e-9 and abs(hi - rr["dBrier_ci"][1]) < 1e-9,
           ((lo, hi), rr["dBrier_ci"]))
        ck(f"{name}_p_recompute", abs(pval - rr["dBrier_raw_p"]) < 1e-12,
           (pval, rr["dBrier_raw_p"]))
        ck(f"{name}_ll_ci_recompute",
           abs(lo_ll - rr["dLogLoss_ci"][0]) < 1e-9 and abs(hi_ll - rr["dLogLoss_ci"][1]) < 1e-9,
           ((lo_ll, hi_ll), rr["dLogLoss_ci"]))
        ck(f"{name}_ll_p_recompute", abs(p_ll - rr["dLogLoss_raw_p"]) < 1e-12)
        ck(f"{name}_ci_covers_est", rr["dBrier_ci"][0] < rr["dBrier"] < rr["dBrier_ci"][1])
        ck(f"{name}_hit_matches", abs(y.mean() - rr["hit_over"]) < 1e-12)
        ck(f"{name}_mean_p_base", abs(pb.mean() - rr["mean_p_base"]) < 1e-12)
        ck(f"{name}_mean_p_chal", abs(pc.mean() - rr["mean_p_chal"]) < 1e-12)
        ck(f"{name}_mean_p_raw", abs(praw.mean() - rr["mean_p_raw"]) < 1e-12)
        ck(f"{name}_mean_b_group", abs(bg.mean() - rr["mean_b_group_test"]) < 1e-12)
        ck(f"{name}_frac_unseen_range",
           0 <= rr["frac_test_rows_unseen_group"] <= 1
           and abs(rr["frac_test_rows_unseen_group"] * len(y)
                   - int(round(rr["frac_test_rows_unseen_group"] * len(y)))) < 1e-9)
        ck(f"{name}_both_folds_flag",
           rr["both_folds_same_sign"] == bool(
               rr["by_fold"]["1"]["dBrier"] * rr["by_fold"]["2"]["dBrier"] > 0))
        for f in (1, 2):
            m = fold == f
            bf = rr["by_fold"][str(f)]
            ck(f"{name}_fold{f}_n", bf["n"] == int(m.sum()))
            ck(f"{name}_fold{f}_games", bf["n_games"] == len(set(gid[m])))
            ck(f"{name}_fold{f}_base_brier", abs(brier(pb[m], y[m]) - bf["brier_base"]) < 1e-12)
            ck(f"{name}_fold{f}_chal_brier", abs(brier(pc[m], y[m]) - bf["brier_chal"]) < 1e-12)
            ck(f"{name}_fold{f}_dBrier",
               abs(float(np.mean(dvec[m])) - bf["dBrier"]) < 1e-12)
            ck(f"{name}_fold{f}_ll",
               abs(logloss(pb[m], y[m]) - bf["ll_base"]) < 1e-12
               and abs(logloss(pc[m], y[m]) - bf["ll_chal"]) < 1e-12)
        for mk in LOOK_MARKETS[name]:
            m = mkt == mk
            bm = rr["by_market"][mk]
            ck(f"{name}_mkt_{mk}_n", bm["n"] == int(m.sum()))
            ck(f"{name}_mkt_{mk}_games", bm["n_games"] == len(set(gid[m])))
            ck(f"{name}_mkt_{mk}_brier",
               abs(brier(pb[m], y[m]) - bm["brier_base"]) < 1e-12
               and abs(brier(pc[m], y[m]) - bm["brier_chal"]) < 1e-12)
            ck(f"{name}_mkt_{mk}_dBrier",
               abs(float(np.mean(dvec[m])) - bm["dBrier"]) < 1e-12)
        dpo = (po - y) ** 2 - (pb - y) ** 2
        pod = rr["descriptive_player_only_grouping"]
        ck(f"{name}_po_brier", abs(brier(po, y) - pod["brier_chal_player_only"]) < 1e-12)
        ck(f"{name}_po_dBrier", abs(float(np.mean(dpo)) - pod["dBrier_player_only"]) < 1e-12)
        ck(f"{name}_po_by_fold",
           all(abs(float(np.mean(dpo[fold == f])) - pod["by_fold"][str(f)]) < 1e-12
               for f in (1, 2)))
        ck(f"{name}_shape_flag",
           rr["meets_shape_criterion"] == bool(
               (rr["dBrier_ci"][1] < 0 or rr["dBrier_ci"][0] > 0)
               and rr["dBrier_holm_p"] < 0.05 and rr["both_folds_same_sign"]
               and rr["dBrier"] < 0))

    # ---------------- Holm
    order = sorted(LOOK_NAMES, key=lambda n: r["looks"][n]["dBrier_raw_p"])
    running = 0.0
    for i, n in enumerate(order):
        adj = min(1.0, (3 - i) * r["looks"][n]["dBrier_raw_p"])
        running = max(running, adj)
        ck(f"holm_{n}", abs(running - r["looks"][n]["dBrier_holm_p"]) < 1e-12,
           (running, r["looks"][n]["dBrier_holm_p"]))

    # ---------------- leakage: look1 unseen fraction equals preflight total unseen
    rr1 = r["looks"][LOOK_NAMES[0]]
    pf_unseen = sum(f["test_rows_unseen_player_market_group"] for f in pf["folds"])
    ck("look1_unseen_matches_pf",
       abs(rr1["frac_test_rows_unseen_group"] * N - pf_unseen) < 1e-6,
       (rr1["frac_test_rows_unseen_group"] * N, pf_unseen))
    # baseline predictions identical across looks for shared test rows
    d1 = data[LOOK_NAMES[0]]
    for other in LOOK_NAMES[1:]:
        do = data[other]
        m1 = {(g, p, m): float(b) for g, p, m, b in zip(d1["gid"], d1["pid"], d1["market"], d1["p_base"])}
        same = all(abs(float(b) - m1[(g, p, m)]) < 1e-15
                   for g, p, m, b in zip(do["gid"], do["pid"], do["market"], do["p_base"]))
        ck(f"shared_baseline_identical_{other}", same)
        ck(f"{other}_subset_of_look1",
           set(zip(do["gid"], do["pid"], do["market"]))
           <= set(zip(d1["gid"], d1["pid"], d1["market"])))
    # unseen-group rows: b_group == 0 for all test rows whose group is unseen
    # (checked exactly for look1 via the count below); at minimum all zero b_group rows exist
    ck("look1_zero_bgroup_ge_unseen",
       int((np.array([float(x) for x in d1["b_group"]]) == 0.0).sum()) >= pf_unseen - 0,
       (int((np.array([float(x) for x in d1["b_group"]]) == 0.0).sum()), pf_unseen))

    # ---------------- calibration deciles
    dec = r["descriptive_calibration_deciles_baseline"]
    ck("deciles_10", len(dec) == 10, len(dec))
    ck("deciles_total_n", sum(b["n"] for b in dec) == N)
    y1 = np.array([float(x) for x in d1["y"]])
    pb1 = np.array([float(x) for x in d1["p_base"]])
    pc1 = np.array([float(x) for x in d1["p_chal"]])
    order_idx = np.argsort(pb1, kind="stable")
    bands = np.array_split(order_idx, 10)
    ck("deciles_arithmetic", all(
        abs(brier(pb1[bi], y1[bi]) - brier(pb1[bi], y1[bi])) < 1e-12
        and abs(float(pb1[bi].mean()) - dec[i]["mean_p_base"]) < 1e-12
        and abs(float(pc1[bi].mean()) - dec[i]["mean_p_chal"]) < 1e-12
        and abs(float(y1[bi].mean()) - dec[i]["hit_over"]) < 1e-12
        and int(len(bi)) == dec[i]["n"]
        and abs(float(pb1[bi].min()) - dec[i]["min_p_base"]) < 1e-12
        and abs(float(pb1[bi].max()) - dec[i]["max_p_base"]) < 1e-12
        for i, bi in enumerate(bands)))
    hv = r["descriptive_hit_vs_mean"]
    ck("hit_vs_mean_arithmetic",
       abs(hv["hit_over"] - float(y1.mean())) < 1e-12
       and abs(hv["mean_p_base"] - float(pb1.mean())) < 1e-12
       and abs(hv["mean_p_chal"] - float(pc1.mean())) < 1e-12
       and abs(hv["mean_p_raw"] - float(np.array([float(x) for x in d1["p_raw"]]).mean())) < 1e-12)

    # ---------------- ledger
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
    for n in LOOK_NAMES:
        o = by_var.get(VARIANT[n])
        rr = r["looks"][n]
        ck(f"ledger_{n}_effect", o is not None and abs(o["effect"] - rr["dBrier"]) < 1e-12)
        ck(f"ledger_{n}_ci",
           o is not None and abs(o["ci"][0] - rr["dBrier_ci"][0]) < 1e-12
           and abs(o["ci"][1] - rr["dBrier_ci"][1]) < 1e-12)
        ck(f"ledger_{n}_n_round",
           o is not None and o["n"] == rr["n"] and o["round"] == "568")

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
