#!/usr/bin/env python3
"""IDEA-370 (NBA spread-dependent sigma) & V-370b (NBA total-dependent sigma) walk-forward scorer."""
import csv
import json
import math
import os
import sqlite3
import numpy as np
from scipy.optimize import minimize
from scipy.special import ndtr

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "..", ".."))
HIST_CSV = os.path.join(BASE_DIR, "data_raw", "nba_espn_2023_2026.csv")
GAME_LINES_DB = os.path.join(REPO_DIR, "data", "game_lines.db")

SEED = 20261217
B_BOOT = 2000
SPREAD_RUNGS = [8.5, 9.5, 10.5, 11.5, 12.5, 13.5, 14.5]
TOTAL_RUNGS = [10.5, 12.5, 14.5, 16.5, 18.5, 20.5, 22.5, 24.5]


def load_data():
    rows = []
    with open(HIST_CSV) as f:
        for r in csv.DictReader(f):
            if r["home_spread"] == "" or r["total"] == "":
                continue
            hspr = float(r["home_spread"])
            tot = float(r["total"])
            hscore = float(r["home_score"])
            ascore = float(r["away_score"])
            fav_margin = (hscore - ascore) if hspr <= 0 else (ascore - hscore)
            abs_spr = abs(hspr)
            rows.append({
                "season": r["season"],
                "event_id": str(r["event_id"]),
                "game_date": r["game_date"],
                "abs_spread": abs_spr,
                "total": tot,
                "fav_margin": fav_margin,
                "spread_resid": fav_margin - abs_spr,
                "actual_total": hscore + ascore,
                "total_resid": (hscore + ascore) - tot,
                "provider": r["provider"],
            })

    con = sqlite3.connect(f"file:{GAME_LINES_DB}?mode=ro", uri=True)
    cur = con.cursor()
    q = """
    SELECT e.source_event_id, e.game_date, r.home_score, r.away_score,
      (SELECT line FROM game_lines gl WHERE gl.event_key=e.event_key AND gl.market='spread' ORDER BY gl.is_close DESC, gl.fetched_at DESC LIMIT 1) as spr,
      (SELECT line FROM game_lines gl WHERE gl.event_key=e.event_key AND gl.market='total' ORDER BY gl.is_close DESC, gl.fetched_at DESC LIMIT 1) as tot
    FROM game_events e
    JOIN game_results r ON e.event_key=r.event_key
    WHERE e.sport='NBA' AND e.season=2026 AND r.home_score IS NOT NULL AND r.away_score IS NOT NULL
    """
    for eid, gdate, hscore, ascore, spr, tot in cur.execute(q).fetchall():
        if spr is None or tot is None:
            continue
        hspr = float(spr)
        tot_f = float(tot)
        h_f, a_f = float(hscore), float(ascore)
        fav_margin = (h_f - a_f) if hspr <= 0 else (a_f - h_f)
        abs_spr = abs(hspr)
        rows.append({
            "season": "2026-27",
            "event_id": str(eid),
            "game_date": gdate,
            "abs_spread": abs_spr,
            "total": tot_f,
            "fav_margin": fav_margin,
            "spread_resid": fav_margin - abs_spr,
            "actual_total": h_f + a_f,
            "total_resid": (h_f + a_f) - tot_f,
            "provider": "DraftKings_db",
        })
    con.close()
    return rows


def fit_const_gaussian(r, fit_mean=False):
    mu = float(np.mean(r)) if fit_mean else 0.0
    e = r - mu
    sigma = float(np.sqrt(np.mean(e ** 2)))
    return mu, sigma


def fit_hetero_gaussian(r, abs_spr, tot, fit_mean=False):
    mu = float(np.mean(r)) if fit_mean else 0.0
    e2 = (r - mu) ** 2
    n = len(r)
    # Standardize covariates internally for numerical conditioning, then transform back
    s_mean, s_std = float(np.mean(abs_spr)), float(np.std(abs_spr))
    t_mean, t_std = float(np.mean(tot)), float(np.std(tot))
    X_std = np.column_stack([np.ones(n), (abs_spr - s_mean) / s_std, (tot - t_mean) / t_std])
    X_raw = np.column_stack([np.ones(n), abs_spr, tot])

    def nll_val(theta):
        eta = X_std @ theta
        w = e2 * np.exp(-2.0 * eta)
        return float(0.5 * n * math.log(2.0 * math.pi) + np.sum(eta) + 0.5 * np.sum(w))

    th = np.array([math.log(math.sqrt(float(np.mean(e2)))), 0.0, 0.0], dtype=float)
    for _ in range(100):
        eta = X_std @ th
        w = e2 * np.exp(-2.0 * eta)
        grad = X_std.T @ (1.0 - w)
        if float(np.linalg.norm(grad)) < 1e-10:
            break
        H_std = (X_std.T * (2.0 * w)) @ X_std
        step = np.linalg.solve(H_std, grad)
        f0 = nll_val(th)
        alpha = 1.0
        while alpha > 1e-12:
            th_new = th - alpha * step
            if nll_val(th_new) <= f0 + 1e-10:
                th = th_new
                break
            alpha *= 0.5
    assert float(np.linalg.norm(X_std.T @ (1.0 - e2 * np.exp(-2.0 * (X_std @ th))))) < 1e-8, "Newton MLE did not converge"
    b1 = th[1] / s_std
    b2 = th[2] / t_std
    b0 = th[0] - b1 * s_mean - b2 * t_mean
    beta = np.array([b0, b1, b2])

    # Exact observed Fisher information (Hessian of NLL) on raw scale
    eta = X_raw @ beta
    w = e2 * np.exp(-2.0 * eta)
    H = (X_raw.T * (2.0 * w)) @ X_raw
    cov_fisher = np.linalg.inv(H)
    se_fisher = np.sqrt(np.diag(cov_fisher))

    # Sandwich (Huber-White) SE robust to non-Gaussian kurtosis
    scores = X_raw * (1.0 - w)[:, None]
    meat = scores.T @ scores
    cov_robust = cov_fisher @ meat @ cov_fisher
    se_robust = np.sqrt(np.diag(cov_robust))

    return {
        "mu": mu,
        "beta": beta.tolist(),
        "se_fisher": se_fisher.tolist(),
        "t_fisher": (beta / se_fisher).tolist(),
        "se_robust": se_robust.tolist(),
        "t_robust": (beta / se_robust).tolist(),
        "grad_norm": float(np.linalg.norm(X_raw.T @ (1.0 - w))),
        "train_kurtosis": float(np.mean(((r - mu) / np.exp(eta)) ** 4)),
    }


def boot_ci(per_game_diff, rng, B=B_BOOT):
    n = len(per_game_diff)
    idx = rng.integers(0, n, size=(B, n))
    draws = per_game_diff[idx].mean(axis=1)
    return float(np.mean(per_game_diff)), float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))


def eval_experiment(rows, resid_key, rungs, label, fit_mean=False):
    folds = [
        ("H1", ["2023-24"], "2024-25"),
        ("H2", ["2023-24", "2024-25"], "2025-26"),
        ("Secondary_2026-27", ["2023-24", "2024-25", "2025-26"], "2026-27"),
    ]
    out = {"experiment": label, "fit_mean": fit_mean, "folds": {}}

    for fname, tr_seasons, te_season in folds:
        tr = [x for x in rows if x["season"] in tr_seasons]
        te = [x for x in rows if x["season"] == te_season]
        tr_ids = {x["event_id"] for x in tr}
        te_ids = {x["event_id"] for x in te}
        assert len(tr_ids & te_ids) == 0, f"Overlap in {fname}!"

        r_tr = np.array([x[resid_key] for x in tr])
        s_tr = np.array([x["abs_spread"] for x in tr])
        t_tr = np.array([x["total"] for x in tr])

        r_te = np.array([x[resid_key] for x in te])
        s_te = np.array([x["abs_spread"] for x in te])
        t_te = np.array([x["total"] for x in te])

        mu_c, sig_c = fit_const_gaussian(r_tr, fit_mean=fit_mean)
        het = fit_hetero_gaussian(r_tr, s_tr, t_tr, fit_mean=fit_mean)
        b0, b1, b2 = het["beta"]
        mu_h = het["mu"]
        sig_h_te = np.exp(b0 + b1 * s_te + b2 * t_te)

        # Gaussian log-likelihood per test game
        ll_c = -0.5 * math.log(2.0 * math.pi) - math.log(sig_c) - 0.5 * ((r_te - mu_c) / sig_c) ** 2
        ll_h = -0.5 * math.log(2.0 * math.pi) - np.log(sig_h_te) - 0.5 * ((r_te - mu_h) / sig_h_te) ** 2
        rng_ll = np.random.default_rng(SEED)
        dll_mean, dll_lo, dll_hi = boot_ci(ll_h - ll_c, rng_ll)

        # Rung-level Brier scoring
        # Side 1 ("pos_side"): fav cover r > -k (or Over r > -k) => P(r > -k) = Phi((k + mu)/sigma)
        # Side 2 ("neg_side"): dog cover r < k (or Under r < k) => P(r < k) = Phi((k - mu)/sigma)
        rung_results = {}
        p80_rungs = []
        per_game_diff_p80_all = []
        per_game_diff_p80_s1 = []
        per_game_diff_p80_s2 = []
        brier_c_p80_list, brier_h_p80_list = [], []

        # Collect all predictions for calibration bands (across all rungs)
        cal_p_c, cal_p_h, cal_y = [], [], []

        for k in rungs:
            p0_s1 = float(ndtr((k + mu_c) / sig_c))
            p0_s2 = float(ndtr((k - mu_c) / sig_c))
            p0_avg = 0.5 * (p0_s1 + p0_s2)

            y_s1 = (r_te > -k).astype(float)
            y_s2 = (r_te < k).astype(float)

            pc_s1 = np.full(len(r_te), p0_s1)
            pc_s2 = np.full(len(r_te), p0_s2)
            ph_s1 = ndtr((k + mu_h) / sig_h_te)
            ph_s2 = ndtr((k - mu_h) / sig_h_te)

            bc_s1 = (pc_s1 - y_s1) ** 2
            bh_s1 = (ph_s1 - y_s1) ** 2
            bc_s2 = (pc_s2 - y_s2) ** 2
            bh_s2 = (ph_s2 - y_s2) ** 2

            diff_both = 0.5 * ((bh_s1 - bc_s1) + (bh_s2 - bc_s2))
            rng_k = np.random.default_rng(SEED)
            dk_m, dk_lo, dk_hi = boot_ci(diff_both, rng_k)

            rung_results[str(k)] = {
                "baseline_p": round(p0_avg, 5),
                "in_p80": bool(p0_avg >= 0.80),
                "brier_const": float(0.5 * (bc_s1.mean() + bc_s2.mean())),
                "brier_hetero": float(0.5 * (bh_s1.mean() + bh_s2.mean())),
                "delta_brier": dk_m,
                "ci95": [dk_lo, dk_hi],
                "delta_s1": float((bh_s1 - bc_s1).mean()),
                "delta_s2": float((bh_s2 - bc_s2).mean()),
                "hit_s1": float(y_s1.mean()),
                "hit_s2": float(y_s2.mean()),
            }

            cal_p_c.extend([pc_s1, pc_s2])
            cal_p_h.extend([ph_s1, ph_s2])
            cal_y.extend([y_s1, y_s2])

            if p0_avg >= 0.80:
                p80_rungs.append(k)
                per_game_diff_p80_all.append(diff_both)
                per_game_diff_p80_s1.append(bh_s1 - bc_s1)
                per_game_diff_p80_s2.append(bh_s2 - bc_s2)
                brier_c_p80_list.append(0.5 * (bc_s1 + bc_s2))
                brier_h_p80_list.append(0.5 * (bh_s1 + bh_s2))

        pg_all = np.mean(per_game_diff_p80_all, axis=0)
        pg_s1 = np.mean(per_game_diff_p80_s1, axis=0)
        pg_s2 = np.mean(per_game_diff_p80_s2, axis=0)

        rng_p = np.random.default_rng(SEED)
        d_all, lo_all, hi_all = boot_ci(pg_all, rng_p)
        rng_1 = np.random.default_rng(SEED)
        d_s1, lo_s1, hi_s1 = boot_ci(pg_s1, rng_1)
        rng_2 = np.random.default_rng(SEED)
        d_s2, lo_s2, hi_s2 = boot_ci(pg_s2, rng_2)

        # Calibration by predicted p band
        all_pc = np.concatenate(cal_p_c)
        all_ph = np.concatenate(cal_p_h)
        all_y = np.concatenate(cal_y)
        bands = [(0.70, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.0001)]
        calib = {"const": [], "hetero": []}
        for mname, arr in [("const", all_pc), ("hetero", all_ph)]:
            for lo_b, hi_b in bands:
                mask = (arr >= lo_b) & (arr < hi_b)
                n_b = int(mask.sum())
                if n_b > 0:
                    calib[mname].append({
                        "band": f"[{lo_b:.2f}, {min(hi_b,1.0):.2f})",
                        "n_legs": n_b,
                        "mean_p": float(arr[mask].mean()),
                        "hit_rate": float(all_y[mask].mean()),
                        "gap": float(all_y[mask].mean() - arr[mask].mean()),
                    })

        out["folds"][fname] = {
            "train_n": len(tr),
            "test_n": len(te),
            "sigma_const": sig_c,
            "sigma_hetero_te_range": [float(sig_h_te.min()), float(sig_h_te.max())],
            "hetero_fit": het,
            "ll_total_const": float(ll_c.sum()),
            "ll_total_hetero": float(ll_h.sum()),
            "ll_total_gain": float((ll_h - ll_c).sum()),
            "ll_per_game_gain": dll_mean,
            "ll_per_game_ci95": [dll_lo, dll_hi],
            "p80_rungs": p80_rungs,
            "p80_pooled": {
                "brier_const": float(np.mean(brier_c_p80_list)),
                "brier_hetero": float(np.mean(brier_h_p80_list)),
                "delta_brier": d_all,
                "ci95": [lo_all, hi_all],
                "fav_or_over_delta": d_s1,
                "fav_or_over_ci95": [lo_s1, hi_s1],
                "dog_or_under_delta": d_s2,
                "dog_or_under_ci95": [lo_s2, hi_s2],
            },
            "rungs": rung_results,
            "calibration": calib,
        }
    return out


def season_descriptives(rows):
    desc = {}
    for s in ["2023-24", "2024-25", "2025-26", "2026-27"]:
        sub = [x for x in rows if x["season"] == s]
        r = np.array([x["spread_resid"] for x in sub])
        sp = np.array([x["abs_spread"] for x in sub])
        u = np.array([x["total_resid"] for x in sub])
        buckets = {}
        for bname, mask in [("<=4.5", sp <= 4.5), ("5-8.5", (sp >= 5.0) & (sp <= 8.5)), (">=9", sp >= 9.0)]:
            buckets[bname] = {
                "n": int(mask.sum()),
                "spread_sd": float(np.std(r[mask], ddof=1)) if mask.sum() > 1 else None,
                "spread_rmse": float(np.sqrt(np.mean(r[mask] ** 2))) if mask.sum() > 0 else None,
                "total_sd": float(np.std(u[mask], ddof=1)) if mask.sum() > 1 else None,
            }
        desc[s] = {
            "n": len(sub),
            "spread_mean": float(np.mean(r)),
            "spread_sd": float(np.std(r, ddof=1)),
            "total_mean": float(np.mean(u)),
            "total_sd": float(np.std(u, ddof=1)),
            "by_abs_spread": buckets,
        }
    return desc


def main():
    rows = load_data()
    desc = season_descriptives(rows)
    res_spread = eval_experiment(rows, "spread_resid", SPREAD_RUNGS, "IDEA-370_spread_sigma", fit_mean=False)
    res_spread_mu = eval_experiment(rows, "spread_resid", SPREAD_RUNGS, "IDEA-370_spread_sigma_fitted_mean", fit_mean=True)
    res_total = eval_experiment(rows, "total_resid", TOTAL_RUNGS, "V-370b_total_sigma", fit_mean=False)

    # Evaluate preregistered PASS/KILL gate for IDEA-370
    h1 = res_spread["folds"]["H1"]
    h2 = res_spread["folds"]["H2"]
    h1_brier_pass = h1["p80_pooled"]["ci95"][1] < 0.0
    h2_brier_pass = h2["p80_pooled"]["ci95"][1] < 0.0
    h1_b1_pass = (h1["hetero_fit"]["beta"][1] < 0.0) and (abs(h1["hetero_fit"]["t_fisher"][1]) > 2.0)
    h2_b1_pass = (h2["hetero_fit"]["beta"][1] < 0.0) and (abs(h2["hetero_fit"]["t_fisher"][1]) > 2.0)
    verdict = "PASS" if (h1_brier_pass and h2_brier_pass and h1_b1_pass and h2_b1_pass) else "KILL"

    payload = {
        "verdict_IDEA_370": verdict,
        "gate_checks": {
            "H1_brier_ci_excl_0": h1_brier_pass,
            "H2_brier_ci_excl_0": h2_brier_pass,
            "H1_b1_neg_t_gt_2": h1_b1_pass,
            "H2_b1_neg_t_gt_2": h2_b1_pass,
        },
        "descriptives": desc,
        "IDEA_370": res_spread,
        "IDEA_370_fitted_mean_sensitivity": res_spread_mu,
        "V_370b": res_total,
    }
    with open(os.path.join(BASE_DIR, "results.json"), "w") as f:
        json.dump(payload, f, indent=2)

    print("=== VERDICT IDEA-370:", verdict, "===")
    print("Gate checks:", payload["gate_checks"])
    print("\n=== SEASON DESCRIPTIVES (spread SD by |spread|) ===")
    for s, d in desc.items():
        b = d["by_abs_spread"]
        print(f"  {s} (n={d['n']}): overall_sd={d['spread_sd']:.2f} | <=4.5: {b['<=4.5']['spread_sd']:.2f} (n={b['<=4.5']['n']}) | 5-8.5: {b['5-8.5']['spread_sd']:.2f} (n={b['5-8.5']['n']}) | >=9: {b['>=9']['spread_sd']:.2f} (n={b['>=9']['n']})")

    print("\n=== IDEA-370 (SPREAD SIGMA, mu=0) ===")
    for fn, fd in res_spread["folds"].items():
        hf = fd["hetero_fit"]
        p80 = fd["p80_pooled"]
        print(f"  {fn} (tr={fd['train_n']}, te={fd['test_n']}): sig0={fd['sigma_const']:.3f}, b1={hf['beta'][1]:+.5f} (se_F={hf['se_fisher'][1]:.5f}, t_F={hf['t_fisher'][1]:+.2f}, t_R={hf['t_robust'][1]:+.2f}), b2={hf['beta'][2]:+.5f} (t_F={hf['t_fisher'][2]:+.2f})")
        print(f"    p>=0.80 rungs {fd['p80_rungs']}: Brier_c={p80['brier_const']:.6f}, Brier_h={p80['brier_hetero']:.6f}, delta={p80['delta_brier']:+.6f} CI95=[{p80['ci95'][0]:+.6f}, {p80['ci95'][1]:+.6f}]")
        print(f"    fav delta={p80['fav_or_over_delta']:+.6f} [{p80['fav_or_over_ci95'][0]:+.6f}, {p80['fav_or_over_ci95'][1]:+.6f}] | dog delta={p80['dog_or_under_delta']:+.6f} [{p80['dog_or_under_ci95'][0]:+.6f}, {p80['dog_or_under_ci95'][1]:+.6f}]")
        print(f"    LL gain: total={fd['ll_total_gain']:+.2f}, per_game={fd['ll_per_game_gain']:+.5f} CI95=[{fd['ll_per_game_ci95'][0]:+.5f}, {fd['ll_per_game_ci95'][1]:+.5f}]")

    print("\n=== V-370b (TOTAL SIGMA, mu=0) ===")
    for fn, fd in res_total["folds"].items():
        hf = fd["hetero_fit"]
        p80 = fd["p80_pooled"]
        print(f"  {fn} (tr={fd['train_n']}, te={fd['test_n']}): sig0={fd['sigma_const']:.3f}, c1={hf['beta'][1]:+.5f} (se_F={hf['se_fisher'][1]:.5f}, t_F={hf['t_fisher'][1]:+.2f}), c2={hf['beta'][2]:+.5f} (se_F={hf['se_fisher'][2]:.5f}, t_F={hf['t_fisher'][2]:+.2f})")
        print(f"    p>=0.80 rungs {fd['p80_rungs']}: Brier_c={p80['brier_const']:.6f}, Brier_h={p80['brier_hetero']:.6f}, delta={p80['delta_brier']:+.6f} CI95=[{p80['ci95'][0]:+.6f}, {p80['ci95'][1]:+.6f}]")
        print(f"    LL gain: total={fd['ll_total_gain']:+.2f}, per_game={fd['ll_per_game_gain']:+.5f} CI95=[{fd['ll_per_game_ci95'][0]:+.5f}, {fd['ll_per_game_ci95'][1]:+.5f}]")


if __name__ == "__main__":
    main()
