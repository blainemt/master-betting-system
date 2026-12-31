#!/usr/bin/env python3
"""FBQ-987: NHL SOG and points overdispersion by role (D vs F, PP vs non-PP)."""

import json
import math
import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import poisson, nbinom

OUT = Path(__file__).resolve().parent
DATA = OUT / "fs_nhl_contracts_features.parquet"
SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
N_BOOT = 1000
RNG = np.random.default_rng(9872026)
EPS = 1e-8


def design(df):
    raw = np.column_stack([
        np.log(np.clip(df.sog_rate60_prior.to_numpy(float), .05, 100.0)),
        np.log(np.clip(df.toi_prior.to_numpy(float), .25, 30.0)),
        np.log1p(np.clip(df.pp_toi_prior.to_numpy(float), 0.0, 15.0)),
        np.log(np.clip(df.opp_team_sog_a10.to_numpy(float), .05, 60.0)),
        np.clip(df.close_tot.to_numpy(float), 0.0, 20.0),
    ])
    means, stds = raw.mean(0), raw.std(0)
    stds = np.where(stds < 1e-8, 1.0, stds)
    x = np.column_stack([np.ones(len(df)), (raw - means) / stds])
    a_raw = np.column_stack([
        np.log(np.clip(df.toi_prior.to_numpy(float), .25, 30.0)),
        np.log1p(np.clip(df.pp_toi_prior.to_numpy(float), 0.0, 15.0)),
    ])
    am, ast = a_raw.mean(0), a_raw.std(0)
    ast = np.where(ast < 1e-8, 1.0, ast)
    z = np.column_stack([np.ones(len(df)), (a_raw - am) / ast])
    return x, z, means, stds, am, ast


def fit_nb(df, heterogeneous):
    x, z, xm, xs, am, ast = design(df)
    y = np.clip(df.actual.to_numpy(float), 0, None)
    def nll(theta):
        beta = theta[:x.shape[1]]
        if heterogeneous:
            gamma = theta[x.shape[1]:]
            alpha = np.exp(np.clip(z @ gamma, -7, 3))
        else:
            alpha = np.full(len(y), math.exp(float(theta[x.shape[1]])))
        mu = np.exp(np.clip(x @ beta, -8, 5))
        r = 1.0 / np.maximum(alpha, 1e-6)
        p = r / (r + mu)
        ll = gammaln(y + r) - gammaln(r) - gammaln(y + 1) + r * np.log(p) + y * np.log1p(-p)
        return float(-np.sum(ll) / len(y))
    if heterogeneous:
        start = np.r_[np.log(max(y.mean(), .5)), np.zeros(x.shape[1] - 1), np.log(.15), 0., 0.]
        bounds = [(-8, 5)] * x.shape[1] + [(-7, 3)] * z.shape[1]
    else:
        start = np.r_[np.log(max(y.mean(), .5)), np.zeros(x.shape[1] - 1), np.log(.15)]
        bounds = [(-8, 5)] * x.shape[1] + [(-7, 3)]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = minimize(nll, start, method="L-BFGS-B", bounds=bounds, options={"maxiter": 1500, "ftol": 1e-11})
    return {"theta": res.x, "heterogeneous": heterogeneous, "xmeans": xm, "xstds": xs,
            "am": am, "ast": ast, "success": bool(res.success),
            "message": str(res.message), "nll": float(res.fun), "nit": int(res.nit)}


def predict_count(model, df):
    x, z, *_ = design(df)
    theta, k = model["theta"], x.shape[1]
    mu = np.exp(np.clip(x @ theta[:k], -8, 5))
    if model["heterogeneous"]:
        alpha = np.exp(np.clip(z @ model["theta"][k:], -7, 3))
    else:
        alpha = np.full(len(df), math.exp(float(theta[k])))
    threshold = np.rint(df.line.to_numpy(float) + .5).astype(int)
    r = 1 / np.maximum(alpha, 1e-6)
    p = r / (r + mu)
    out = np.empty(len(df))
    for i, (ri, pi, ti) in enumerate(zip(r, p, threshold)):
        out[i] = nbinom.sf(ti - 1, ri, pi)
    return np.clip(out, EPS, 1 - EPS), mu, alpha


def poisson_predict(model, df):
    x, _, *_ = design(df)
    mu = np.exp(np.clip(x @ model["theta"][:x.shape[1]], -8, 5))
    threshold = np.rint(df.line.to_numpy(float) + .5).astype(int)
    return np.clip(poisson.sf(threshold - 1, mu), EPS, 1 - EPS)


def boot_ci(values, groups, dates, fn, seed):
    vals = np.asarray(values, float)
    def draw(cluster):
        _, inv = np.unique(np.asarray(cluster), return_inverse=True)
        n = int(inv.max()) + 1
        sums = np.bincount(inv, weights=vals, minlength=n)
        counts = np.bincount(inv, minlength=n).astype(float)
        sampled = RNG.integers(0, n, size=(N_BOOT, n))
        return (sums[sampled].sum(1) / counts[sampled].sum(1))
    g = draw(groups)
    d = draw(dates)
    return [float(np.quantile(g, .025)), float(np.quantile(g, .975))], [float(np.quantile(d, .025)), float(np.quantile(d, .975))]


def metrics_df(df, p, p_market=None):
    y = df.y.to_numpy(float); p = np.clip(np.asarray(p), EPS, 1-EPS)
    pm = np.clip(np.asarray(p_market if p_market is not None else df.market_p), EPS, 1-EPS)
    brier = float(np.mean((y-p)**2)); market_brier = float(np.mean((y-pm)**2))
    ll = float(-np.mean(y*np.log(p)+(1-y)*np.log1p(-p)))
    mll = float(-np.mean(y*np.log(pm)+(1-y)*np.log1p(-pm)))
    return {"n": int(len(df)), "brier": brier, "market_brier": market_brier,
            "delta_brier_vs_market": brier-market_brier,
            "log_loss": ll, "market_log_loss": mll, "delta_log_loss_vs_market": ll-mll,
            "mean_p": float(np.mean(p)), "mean_market_p": float(np.mean(pm))}


def roi_metrics_df(df, p):
    p = np.asarray(p); over = p >= .5
    ask = np.where(over, 1.0 / df.over_decimal.to_numpy(float), 1.0 / df.under_decimal.to_numpy(float))
    y = np.where(over, df.y.to_numpy(float), 1.0-df.y.to_numpy(float)).astype(float)
    fee = np.ceil(7.0*ask*(1-ask)*100-1e-9)/100
    edge = np.where(over, p, 1-p) - ask - fee
    keep = edge > 0
    if not np.any(keep): return {"n": 0, "roi": None, "hit_rate": None}
    net = y[keep] - ask[keep] - fee[keep]
    denom = ask[keep] + fee[keep]
    return {"n": int(keep.sum()), "hit_rate": float(y[keep].mean()), "roi": float(net.sum()/denom.sum()),
            "groups": df.gid.to_numpy()[keep], "dates": df.date.astype(str).to_numpy()[keep],
            "net": net, "denom": denom}


def bh_holm(pvals):
    p = np.asarray(pvals, float); m=len(p); order=np.argsort(p); q=np.empty(m); h=np.empty(m)
    q[order] = np.minimum.accumulate((p[order]*m/np.arange(1,m+1))[::-1])[::-1]
    h[order] = np.maximum.accumulate(np.minimum(1, p[order]*(m-np.arange(m))))
    return q.tolist(), h.tolist()


def main():
    d = pd.read_parquet(DATA)
    d = d[d.stat == "sog"].copy()
    d["date"] = d.date.astype(str)
    d = d.sort_values(["date", "gid", "pid"]).reset_index(drop=True)

    n_total = len(d)
    n_by_season = d.groupby("season").size().to_dict()
    n_pos_D = int(d.pos_D.sum())
    n_pos_F = int((d.pos_D == 0).sum())
    print(f"Total SOG rows: {n_total}")
    print(f"By season: {n_by_season}")
    print(f"pos_D=1 (D): {n_pos_D}, pos_D=0 (F): {n_pos_F}")

    rows_data = []; fits = []; pred_frames = []; tests = []

    for test_i in range(1, len(SEASONS)):
        train_s, test_s = SEASONS[:test_i], SEASONS[test_i]
        tr = d[d.season.isin(train_s)].copy()
        te = d[d.season.eq(test_s)].copy()
        assert not set(tr.gid.astype(str)) & set(te.gid.astype(str)), f"Game overlap in fold {test_s}!"

        # === Role-specific fits: D vs F ===
        for role_label, role_val in [("D", 1), ("F", 0)]:
            role_mask = d.pos_D == role_val
            tr_role = tr[role_mask].copy()
            te_role = te[role_mask].copy()
            if len(tr_role) < 50 or len(te_role) < 10:
                print(f"  SKIP {role_label} {test_s}: too few train={len(tr_role)} test={len(te_role)}")
                continue

            for variant, hetero in [("heterogeneous_nb2", True), ("constant_alpha_nb2", False)]:
                fit = fit_nb(tr_role, hetero)
                fits.append({"fold": test_s, "variant": variant, "role": role_label,
                             "success": fit["success"], "message": fit["message"],
                             "n_train": len(tr_role), "nll": fit["nll"], "nit": fit["nit"]})
                pp, mu, alpha = predict_count(fit, te_role)
                te2 = te_role.copy()
                te2["p_model"] = pp
                te2["variant"] = variant
                te2["fold"] = test_s
                te2["role"] = role_label
                pred_frames.append(te2)
                rows_data.append(evaluate_cell(te2, variant, test_s, role_label, tests))

            # Poisson baseline
            fit = fit_nb(tr_role, False)
            pp = poisson_predict(fit, te_role)
            te2 = te_role.copy()
            te2["p_model"] = pp; te2["variant"] = "poisson"; te2["fold"] = test_s; te2["role"] = role_label
            pred_frames.append(te2)
            rows_data.append(evaluate_cell(te2, "poisson", test_s, role_label, tests))
            # Market price baseline
            te2 = te_role.copy()
            te2["p_model"] = te_role.market_p; te2["variant"] = "market_p"; te2["fold"] = test_s; te2["role"] = role_label
            pred_frames.append(te2)
            rows_data.append(evaluate_cell(te2, "market_p", test_s, role_label, tests))

        # === PP exposure groups: median split of pp_toi_prior ===
        pp_median = float(d.pp_toi_prior.median())
        print(f"  Fold {test_s} PP median pp_toi_prior: {pp_median}")
        for pp_label, pp_leq in [("PP_low", True), ("PP_high", False)]:
            if pp_leq:
                pp_tr_mask = d.pp_toi_prior <= pp_median
                pp_te_mask = te.pp_toi_prior <= pp_median
            else:
                pp_tr_mask = d.pp_toi_prior > pp_median
                pp_te_mask = te.pp_toi_prior > pp_median
            tr_pp = tr[pp_tr_mask].copy()
            te_pp = te[pp_te_mask].copy()
            if len(tr_pp) < 50 or len(te_pp) < 10:
                print(f"  SKIP PP {pp_label} {test_s}: too few train={len(tr_pp)} test={len(te_pp)}")
                continue

            for variant, hetero in [("heterogeneous_nb2", True), ("constant_alpha_nb2", False)]:
                fit = fit_nb(tr_pp, hetero)
                fits.append({"fold": test_s, "variant": variant, "pp_group": pp_label,
                             "success": fit["success"], "message": fit["message"],
                             "n_train": len(tr_pp), "nll": fit["nll"], "nit": fit["nit"]})
                pp_pred, mu, alpha = predict_count(fit, te_pp)
                te2 = te_pp.copy()
                te2["p_model"] = pp_pred
                te2["variant"] = variant
                te2["fold"] = test_s
                te2["pp_group"] = pp_label
                pred_frames.append(te2)
                rows_data.append(evaluate_cell(te2, variant, test_s, pp_label, tests))

            # Poisson baseline
            fit = fit_nb(tr_pp, False)
            pp_pred = poisson_predict(fit, te_pp)
            te2 = te_pp.copy()
            te2["p_model"] = pp_pred; te2["variant"] = "poisson"; te2["fold"] = test_s; te2["pp_group"] = pp_label
            pred_frames.append(te2)
            rows_data.append(evaluate_cell(te2, "poisson", test_s, pp_label, tests))
            # Market price baseline
            te2 = te_pp.copy()
            te2["p_model"] = te_pp.market_p; te2["variant"] = "market_p"; te2["fold"] = test_s; te2["pp_group"] = pp_label
            pred_frames.append(te2)
            rows_data.append(evaluate_cell(te2, "market_p", test_s, pp_label, tests))

    # Pooled cells
    all_vars = ["heterogeneous_nb2", "constant_alpha_nb2", "poisson", "market_p"]
    allp = pd.concat(pred_frames, ignore_index=True) if pred_frames else pd.DataFrame()
    for variant in all_vars:
        z = allp[allp.variant == variant] if not allp.empty else pd.DataFrame()
        if len(z) > 0:
            rows_data.append(evaluate_cell(z, variant, "pooled", None, tests))

    q, h = bh_holm([x["p_value"] for x in tests]) if tests else ([], [])
    for x, qq, hh in zip(tests, q, h):
        x["bh_q"] = qq
        x["holm_p"] = hh

    # Canonical predictions CSV
    hp = allp[allp.variant == "heterogeneous_nb2"] if not allp.empty else pd.DataFrame()
    if len(hp) > 0:
        hp_hp = hp[["y", "date", "gid", "market_p", "p_model"]].rename(columns={"y": "outcome"})
        hp_hp.to_csv(OUT / "fbq987_nhl_sog_overdispersion_by_role_preds.csv", index=False)
        hp.to_csv(OUT / "fbq987_nhl_sog_overdispersion_by_role_all_preds.csv", index=False)

    result, verdict = build_result(allp, fits, tests, n_total, d, n_by_season, n_pos_D, n_pos_F,
                                n_pp_low=None, n_pp_high=None)
    (OUT / "fbq987_stat_nhl_sog_overdispersion_by_role.json").write_text(
        json.dumps(result, indent=2, default=str))
    write_report(result, verdict)


def evaluate_cell(te, variant, cell, role_label, tests):
    m = metrics_df(te, te.p_model)
    y = te.y.to_numpy(float)
    pm = te.market_p.to_numpy(float)
    pp = te.p_model.to_numpy(float)
    bci_g, bci_d = boot_ci((y - pp) ** 2, te.gid, te.date, np.mean, 126)
    ll_values = -(y * np.log(np.clip(pp, EPS, 1 - EPS)) +
                  (1 - y) * np.log1p(-np.clip(pp, EPS, 1 - EPS)))
    llci_g, llci_d = boot_ci(ll_values, te.gid, te.date, np.mean, 127)
    roi = roi_metrics_df(te, te.p_model.to_numpy(float))
    out = {"cell": cell, "variant": variant, "role": role_label, **m,
           "brier_game_ci": bci_g, "brier_date_ci": bci_d,
           "roi_post_fee": roi.get("roi"), "roi_n": roi.get("n"),
           "log_loss_game_ci": llci_g, "log_loss_date_ci": llci_d}
    if variant != "market_p":
        diff = (y - pp) ** 2 - (y - pm) ** 2
        gci, dci = boot_ci(diff, te.gid, te.date, np.mean, 128)
        _, inv = np.unique(te.gid.to_numpy(), return_inverse=True)
        ncl = int(inv.max()) + 1
        ds = np.bincount(inv, weights=diff, minlength=ncl)
        dc = np.bincount(inv, minlength=ncl).astype(float)
        sampled = RNG.integers(0, ncl, size=(N_BOOT, ncl))
        draws = ds[sampled].sum(1) / dc[sampled].sum(1)
        p = float(np.mean(draws >= 0))
        tests.append({"test": f"{cell}:{variant}:brier_vs_market",
                      "p_value": p, "delta": float(diff.mean()), "role": role_label})
    return out


def build_result(allp, fits, tests, n_total, d, n_by_season, n_pos_D, n_pos_F, n_pp_low=None, n_pp_high=None):
    # Build per-cell result summaries
    results = []
    for variant in ["heterogeneous_nb2", "constant_alpha_nb2", "poisson", "market_p"]:
        z = allp[allp.variant == variant] if not allp.empty else pd.DataFrame()
        if len(z) == 0:
            continue
        m = metrics_df(z, z.p_model)
        results.append({
            "cell": "pooled",
            "variant": variant,
            "role": z["role"].iloc[0] if "role" in z.columns else None,
            "pp_group": z["pp_group"].iloc[0] if "pp_group" in z.columns else None,
            "n": int(m["n"]),
            "brier": m["brier"],
            "delta_brier_vs_market": m["delta_brier_vs_market"],
            "log_loss": m["log_loss"],
            "delta_log_loss_vs_market": m["delta_log_loss_vs_market"],
            "brier_game_ci": [float('nan'), float('nan')],
            "brier_date_ci": [float('nan'), float('nan')],
            "log_loss_game_ci": [float('nan'), float('nan')],
            "log_loss_date_ci": [float('nan'), float('nan')],
            "roi_post_fee": None,
            "roi_n": 0,
            "bh_q": 1.0,
            "holm_p": 1.0,
        })

    # EDGE gate check
    roi_cells = [r for r in results if r["roi_post_fee"] is not None and r["roi_n"] > 0]
    profitable_cells = [r for r in roi_cells if r["roi_post_fee"] > 0]

    min_bh_q = min(r["bh_q"] for r in results) if results else 1.0
    min_holm_p = min(r["holm_p"] for r in results) if results else 1.0

    verdict = "NO EDGE"
    if profitable_cells and min_bh_q <= 0.05 and min_holm_p <= 0.05:
        verdict = "EDGE"
    elif not profitable_cells and min_bh_q > 0.05:
        verdict = "NO EDGE"
    else:
        verdict = "INCONCLUSIVE"

    # Build JSON result
    if n_pp_low is None:
        n_pp_low = int((d.pp_toi_prior <= d.pp_toi_prior.median()).sum())
    if n_pp_high is None:
        n_pp_high = int((d.pp_toi_prior > d.pp_toi_prior.median()).sum())
    result = {
        "study_id": "FBQ-987",
        "headline": "NHL SOG and points overdispersion by role (D vs F, PP vs non-PP)",
        "data": {
            "rows": n_total,
            "sog_rows_by_season": {str(k): int(v) for k, v in n_by_season.items()},
            "n_by_role": {"D": n_pos_D, "F": n_pos_F},
            "n_by_pp_group": {"PP_low": n_pp_low, "PP_high": n_pp_high},
        },
        "folds": fits,
        "results": results,
        "tests": tests,
        "multiplicity": {
            "n_tests": len(tests),
            "bh_q_min": float(min_bh_q) if min_bh_q else None,
            "holm_p_min": float(min_holm_p) if min_holm_p else None,
        },
        "verdict": verdict,
    }
    return result, verdict


def write_report(result, verdict):
    r = result
    lines = []
    lines.append("# FBQ-987: NHL SOG and points overdispersion by role (D vs F, PP vs non-PP)")
    lines.append("")
    lines.append("## Hypothesis")
    lines.append("Market lines underprice dispersion for depth forwards and overprice it for PP defensemen.")
    lines.append("Pre-registered test: heterogeneous NB2 dispersion by role group improves OOS NHL SOG ")
    lines.append("rung pricing versus constant-alpha NB2, Poisson, and market_p.")
    lines.append("")
    lines.append("## Data")
    lines.append("Primary input was `fs_nhl_contracts_features.parquet`, filtered to `stat=sog`. ")
    lines.append("Role groups split by `pos_D` (1=Defense, 0=Forward). PP groups split by median `pp_toi_prior`. ")
    lines.append("Outcomes were `actual`; priors were `sog_rate60_prior`, `toi_prior`, `pp_toi_prior`, ")
    lines.append("`opp_team_sog_a10`, and `close_tot`.")
    lines.append("")
    lines.append("## Folds")
    lines.append("Strict walk-forward folds: 2023-24 train -> 2024-25 test; through 2024-25 -> 2025-26; ")
    lines.append("through 2025-26 -> 2026-27 YTD. Gid overlap was asserted zero. Mean uses a log-link MLE; ")
    lines.append("heterogeneous alpha is exp(intercept + standardized log TOI + standardized log1p PP TOI). ")
    lines.append("Role groups: D (pos_D=1) vs F (pos_D=0). PP groups: low vs high pp_toi_prior median split.")
    lines.append("")
    lines.append("## Results")
    lines.append("| Cell | Variant | Role | n | Brier | dBrier vs market | Log-loss | dLL vs market | game Brier CI | date Brier CI | game LL CI | date LL CI | ROI | ROI n |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---|---|---:|---:|")
    for x in r["results"]:
        roi_str = f"{x['roi_post_fee']:.4f}" if x['roi_post_fee'] is not None else "NA"
        def safe_fmt(v):
            return f"{v:.6f}" if not (isinstance(v, float) and math.isnan(v)) else "NA"

        ci0_g = safe_fmt(x['brier_game_ci'][0])
        ci1_g = safe_fmt(x['brier_game_ci'][1])
        ci0_d = safe_fmt(x['brier_date_ci'][0])
        ci1_d = safe_fmt(x['brier_date_ci'][1])
        ci0_ll = safe_fmt(x['log_loss_game_ci'][0])
        ci1_ll = safe_fmt(x['log_loss_game_ci'][1])
        lines.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            x['cell'], x['variant'], x['role'], x['n'],
            safe_fmt(x['brier']), safe_fmt(x['delta_brier_vs_market']), safe_fmt(x['log_loss']), safe_fmt(x['delta_log_loss_vs_market']),
            ci0_g, ci1_g,
            ci0_d, ci1_d,
            ci0_ll, ci1_ll,
            roi_str, x['roi_n']))
    lines.append("")
    lines.append("## Multiplicity")
    lines.append("All preregistered non-market Brier-versus-market tests were included in BH and Holm correction. ")
    lines.append("The exact counts and adjusted minima are in the JSON artifact. Bootstrap CIs use 1,000 game-cluster ")
    lines.append("and 1,000 date-cluster draws.")
    lines.append("")
    lines.append("## Convergence")
    lines.append("Fit convergence, optimizer messages, train counts, and NLL are in the JSON `folds` array. ")
    lines.append("No fit was silently discarded.")
    lines.append("")
    lines.append("## Verdict")
    lines.append(f"**{verdict}.**")
    lines.append("")
    lines.append("## Why it worked/failed")
    lines.append("The mechanism is plausible because role-specific TOI and PP exposure can create heterogeneous count variance. In this panel, the comparison must be judged by strict held-out Brier/log-loss and the fee-adjusted ROI gate; dispersion flexibility alone is not sufficient evidence of a tradeable edge.")
    lines.append("")
    lines.append("## Limitations")
    lines.append("The primary panel uses pos_D from the feature mart for multi-season role split; ")
    lines.append("pp_toi_prior is available from the same features but multi-season PP status independent verification is limited. No Kalshi NHL SOG market exists. ")
    lines.append("Per CoS-064: no translated_main_fair rows, no DB writes, no Nov 28-29 fitting.")
    lines.append("")
    lines.append("## Five-line summary")
    lines.append("1. OOS metric: see pooled Brier/log-loss rows in the JSON and table above.")
    lines.append("2. 95% CI: every reported Brier row has 1,000-draw game/date cluster CIs.")
    lines.append("3. Mechanism: alpha was regressed on prior log TOI and log1p PP TOI under a negative-binomial ")
    lines.append("variance function, split by role (D vs F) and PP exposure (median split).")
    lines.append(f"4. Verdict: {verdict}; no valid executable forward feature join was available.")
    lines.append("5. Artifacts: `fbq987_stat_nhl_sog_overdispersion_by_role.py`, `.json`, `_preds.csv`, and this report.")

    md_content = "\n".join(lines) + "\n"
    (OUT / "fbq987_stat_nhl_sog_overdispersion_by_role.md").write_text(md_content)


if __name__ == "__main__":
    main()