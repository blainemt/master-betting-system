#!/usr/bin/env python3
"""Market-anchored domain factor tests (PREREG.md committed at e1b70c286).
Paper/research only. Read-only on data/cbb and research/ncaab/capture.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/ncaab/market_anchored_factors"
sys.path.insert(0, str(ROOT / "research/cbb"))
sys.path.insert(0, str(ROOT / "research/cbb_track_2026-11-30"))
sys.path.insert(0, str(ROOT / "research/cbb_alt_coeffs_2026-11-30"))

from model import gt_probability
import test_alt_coeffs as T
from fit_eval import rest_flags

SEED = 20261223
BOOT = 2000
EPS = 1e-6

PRIMARY_TESTS = [
    ("coaching_pace", "total", "KXNCAAMBTOTAL", "+"),
    ("coaching_blowout_rest_total", "total", "KXNCAAMBTOTAL", "expl"),
    ("coaching_foul_tendency", "total", "KXNCAAMBTOTAL", "+"),
    ("matchup_three", "total", "KXNCAAMBTOTAL", "expl"),
    ("form_l3", "total", "KXNCAAMBTOTAL", "expl"),
    ("fatigue_rest", "margin", "KXNCAAMBSPREAD", "sign-check (was - vs off)"),
    ("fatigue_travel", "margin", "KXNCAAMBSPREAD", "-"),
    ("form_l3", "margin", "KXNCAAMBSPREAD", "+"),
    ("coaching_blowout_rest_margin", "margin", "KXNCAAMBSPREAD", "expl"),
]


def brier(p, y):
    return (p - y) ** 2


def ll(p, y):
    p = np.clip(p, EPS, 1.0 - EPS)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def ols_hc3(x: np.ndarray, y: np.ndarray) -> dict:
    """OLS y = a + c*x with HC3 heteroskedasticity-robust SEs."""
    n = len(y)
    X = np.column_stack([np.ones(n), x])
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    # Hat matrix diagonal h_i = row_i(X) @ XtX_inv @ row_i(X).T
    h = np.einsum("ij,jk,ik->i", X, XtX_inv, X)
    denom = np.clip(1.0 - h, 1e-6, None)
    w = (resid / denom) ** 2
    meat = X.T @ (w[:, None] * X)
    cov = XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.diag(cov))
    df = max(n - 2, 1)
    t_c = float(beta[1] / se[1]) if se[1] > 0 else 0.0
    p_c = float(2.0 * stats.t.sf(abs(t_c), df))
    tcrit = float(stats.t.ppf(0.975, df))
    return {
        "n": int(n),
        "a": float(beta[0]),
        "c": float(beta[1]),
        "se_a": float(se[0]),
        "se_c": float(se[1]),
        "ci_c": [float(beta[1] - tcrit * se[1]), float(beta[1] + tcrit * se[1])],
        "t_c": t_c,
        "p_c": p_c,
        "rmse_null": float(np.sqrt(np.mean(y ** 2))),
        "rmse_fit": float(np.sqrt(np.mean(resid ** 2))),
    }


def ols_date_cluster(x: np.ndarray, y: np.ndarray, dates: np.ndarray) -> dict:
    """CR1 date-clustered SE for slope c."""
    n = len(y)
    X = np.column_stack([np.ones(n), x])
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    uniq, inv = np.unique(dates, return_inverse=True)
    G = len(uniq)
    S = np.zeros((G, 2))
    np.add.at(S, inv, X * resid[:, None])
    dof = (G / max(G - 1, 1)) * ((n - 1) / max(n - 2, 1))
    cov = dof * XtX_inv @ (S.T @ S) @ XtX_inv
    se_c = float(np.sqrt(cov[1, 1]))
    t_c = float(beta[1] / se_c) if se_c > 0 else 0.0
    p_c = float(2.0 * stats.t.sf(abs(t_c), max(G - 1, 1)))
    tcrit = float(stats.t.ppf(0.975, max(G - 1, 1)))
    return {
        "clusters": int(G),
        "se_c_cl": se_c,
        "ci_c_cl": [float(beta[1] - tcrit * se_c), float(beta[1] + tcrit * se_c)],
        "t_c_cl": t_c,
        "p_c_cl": p_c,
    }


def bh_fdr(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = np.argsort(pvals)
    q = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        val = min(prev, pvals[idx] * m / (rank + 1))
        q[idx] = val
        prev = val
    return [float(x) for x in q]


def cluster_boot_mean(diff: np.ndarray, game_ids: np.ndarray, seed: int = SEED, B: int = BOOT) -> dict:
    """Fast vectorized game-clustered bootstrap mean."""
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(game_ids, return_inverse=True)
    G = len(uniq)
    g_sum = np.bincount(inv, weights=diff, minlength=G)
    g_cnt = np.bincount(inv, minlength=G).astype(float)
    point = float(diff.mean())
    boots = np.empty(B, dtype=float)
    for b in range(B):
        idx = rng.integers(0, G, size=G)
        boots[b] = g_sum[idx].sum() / g_cnt[idx].sum()
    return {
        "mean": point,
        "lo": float(np.quantile(boots, 0.025)),
        "hi": float(np.quantile(boots, 0.975)),
    }


def main() -> None:
    print("Loading factor frame + rest + calibrated official + closing lines...")
    fr = pd.read_parquet(ROOT / "research/ncaab/coaching_pace_look/factor_frame_form_travel.parquet")
    games = pd.read_parquet(ROOT / "data/cbb/games.parquet")
    rest = rest_flags(
        games[games.season >= 2024][["game_id", "start_utc", "home_id", "away_id"]].assign(
            start_utc=lambda d: pd.to_datetime(d.start_utc, utc=True)
        )
    )
    fr = fr.merge(rest, on="game_id", how="left")
    fr["fatigue_rest"] = np.where(
        fr.home_rest_days.notna() & fr.away_rest_days.notna(),
        fr.home_rest_days.clip(upper=30) - fr.away_rest_days.clip(upper=30),
        np.nan,
    )

    # Verify fatigue_rest exact reproduction vs frozen Nov 30 frame
    frozen = pd.read_parquet(
        ROOT / "research/cbb_alt_coeffs_2026-11-30/factor_frame.parquet",
        columns=["game_id", "fatigue_rest"],
    )
    j = frozen.merge(fr[["game_id", "fatigue_rest"]], on="game_id", suffixes=("_f", "_n"))
    rest_bad = int(
        ((j.fatigue_rest_f.isna() != j.fatigue_rest_n.isna()) | ((j.fatigue_rest_f - j.fatigue_rest_n).abs() > 1e-9)).sum()
    )
    print(f"rest_reproduction_bad = {rest_bad} / {len(j)}")
    assert rest_bad == 0, f"fatigue_rest mismatch: {rest_bad}"

    cal = T.load_calibrated()[["game_id", "mean_margin", "mean_total"]]
    fr = fr.drop(columns=[c for c in ["mean_margin", "mean_total"] if c in fr.columns]).merge(cal, on="game_id", how="left")

    cl = pd.read_parquet(ROOT / "data/cbb/closing_lines.parquet")[
        ["game_id", "home_spread", "total", "home_ml", "away_ml", "book"]
    ].rename(columns={"total": "mkt_total_close", "home_spread": "home_spread_close"})
    fr = fr.merge(cl, on="game_id", how="left")
    fr["mkt_margin_close"] = -fr["home_spread_close"]
    fr["pt_date"] = pd.to_datetime(fr["start_utc"], utc=True).dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")

    # Sanity check closing-line sign convention: corr(actual_margin, mkt_margin_close) must be strongly positive
    fin_cl = fr[fr["final"].astype(bool) & fr["mkt_margin_close"].notna() & fr["margin"].notna()]
    fin_cl_t = fr[fr["final"].astype(bool) & fr["mkt_total_close"].notna() & fr["total_points"].notna()]
    corr_m = float(np.corrcoef(fin_cl["margin"], fin_cl["mkt_margin_close"])[0, 1])
    corr_t = float(np.corrcoef(fin_cl_t["total_points"], fin_cl_t["mkt_total_close"])[0, 1])
    print(f"Close sign check: n={len(fin_cl)}, corr(margin, -home_spread)={corr_m:.4f}, corr(total, close_total)={corr_t:.4f}")
    assert corr_m > 0.6 and corr_t > 0.4, "Unexpected close sign!"

    # Load Kalshi fresh pre-tip contracts & market-implied means
    fc = pd.read_parquet(ROOT / "research/ncaab/ask_gap_diagnosis/fresh_contracts.parquet")
    gmi = pd.read_parquet(ROOT / "research/ncaab/ask_gap_diagnosis/game_market_implied.parquet")[
        ["game_id", "mkt_margin", "mkt_total", "n_sp", "n_to"]
    ]
    # Verify gt_probability convention against fresh_contracts.p_model
    for ser in ["KXNCAAMBSPREAD", "KXNCAAMBTOTAL", "KXNCAAMBGAME"]:
        sub = fc[fc["series"] == ser]
        if ser == "KXNCAAMBSPREAD":
            pchk = gt_probability(sub["side"] * sub["mean_margin"], sub["sd_margin"], sub["strike"], no_ties=False)
        elif ser == "KXNCAAMBTOTAL":
            pchk = gt_probability(sub["mean_total"], sub["sd_total"], sub["strike"], no_ties=False)
        else:
            pchk = gt_probability(sub["side"] * sub["mean_margin"], sub["sd_margin"], 0, no_ties=True)
        md = float(np.max(np.abs(pchk - sub["p_model"])))
        print(f"p_model check {ser}: n={len(sub)}, max_diff={md:.2e}")
        assert md < 1e-12, f"p_model mismatch on {ser}: {md}"

    factor_cols = sorted({t[0] for t in PRIMARY_TESTS})
    fc_f = fc.merge(gmi, on="game_id", how="left").merge(
        fr[["game_id"] + factor_cols], on="game_id", how="left"
    )

    # Part A: Sportsbook close expanding-season folds + 2024-2026 fit vs official comparison
    part_a_rows = []
    coefs_24_26 = {}
    folds = [
        ("F1_25", [2024], 2025),
        ("F2_26", [2024, 2025], 2026),
        ("F3_27", [2024, 2025, 2026], 2027),
    ]

    for fcol, target, series, prior in PRIMARY_TESTS:
        if target == "margin":
            y_act = "margin"
            mkt_col = "mkt_margin_close"
            off_col = "mean_margin"
            base = fr[fr["final"].astype(bool) & (fr["margin"] != 0)].copy()
        else:
            y_act = "total_points"
            mkt_col = "mkt_total_close"
            off_col = "mean_total"
            base = fr[fr["final"].astype(bool)].copy()

        base = base[
            np.isfinite(base[y_act])
            & np.isfinite(base[mkt_col])
            & np.isfinite(base[off_col])
            & np.isfinite(base[fcol])
        ].copy()
        base["e_mkt"] = base[y_act] - base[mkt_col]
        base["e_off"] = base[y_act] - base[off_col]
        base["diff_mkt_off"] = base[off_col] - base[mkt_col]  # = e_mkt - e_off

        tr2426 = base[(base["season"] >= 2024) & (base["season"] <= 2026)]
        fit_mkt = ols_hc3(tr2426[fcol].to_numpy(), tr2426["e_mkt"].to_numpy())
        fit_mkt_cl = ols_date_cluster(tr2426[fcol].to_numpy(), tr2426["e_mkt"].to_numpy(), tr2426["pt_date"].to_numpy())
        fit_off = ols_hc3(tr2426[fcol].to_numpy(), tr2426["e_off"].to_numpy())
        fit_priced = ols_hc3(tr2426[fcol].to_numpy(), tr2426["diff_mkt_off"].to_numpy())
        coefs_24_26[(fcol, target)] = (fit_mkt["a"], fit_mkt["c"])

        fold_res = {}
        oos_e_all = []
        oos_p_all = []
        oos_f_all = []
        same_sign_improve = 0
        for fname, tr_s, te_s in folds:
            tr = base[base["season"].isin(tr_s)]
            te = base[base["season"] == te_s]
            fm = ols_hc3(tr[fcol].to_numpy(), tr["e_mkt"].to_numpy())
            pred = fm["a"] + fm["c"] * te[fcol].to_numpy()
            e_te = te["e_mkt"].to_numpy()
            rmse0 = float(np.sqrt(np.mean(e_te ** 2)))
            rmse1 = float(np.sqrt(np.mean((e_te - pred) ** 2)))
            # Zero-intercept ablation check (pure slope)
            pred_slope = fm["c"] * (te[fcol].to_numpy() - tr[fcol].mean())
            rmse1_c = float(np.sqrt(np.mean((e_te - pred_slope) ** 2)))
            te_slope = ols_hc3(te[fcol].to_numpy(), e_te)
            same_sign = (np.sign(fm["c"]) == np.sign(te_slope["c"])) and (rmse1 < rmse0)
            if same_sign:
                same_sign_improve += 1
            fold_res[fname] = {
                "n_tr": int(len(tr)),
                "n_te": int(len(te)),
                "c_tr": fm["c"],
                "c_te": te_slope["c"],
                "se_c_te": te_slope["se_c"],
                "rmse_null": rmse0,
                "rmse_fit": rmse1,
                "d_rmse": rmse1 - rmse0,
                "d_rmse_centered_slope": rmse1_c - rmse0,
                "same_sign_improve": bool(same_sign),
            }
            oos_e_all.append(e_te)
            oos_p_all.append(pred)
            oos_f_all.append(te[fcol].to_numpy())

        oos_e = np.concatenate(oos_e_all)
        oos_p = np.concatenate(oos_p_all)
        oos_f = np.concatenate(oos_f_all)
        oos_rmse0 = float(np.sqrt(np.mean(oos_e ** 2)))
        oos_rmse1 = float(np.sqrt(np.mean((oos_e - oos_p) ** 2)))
        oos_slope_fit = ols_hc3(oos_f, oos_e)

        # Fraction priced = 1 - c_mkt / c_off (only meaningful when |c_off| appreciable)
        frac_priced = float(1.0 - fit_mkt["c"] / fit_off["c"]) if abs(fit_off["c"]) > 1e-6 else None

        part_a_rows.append({
            "factor": fcol,
            "target": target,
            "series": series,
            "prior": prior,
            "fit_24_26_mkt": fit_mkt,
            "fit_24_26_mkt_date_cl": fit_mkt_cl,
            "fit_24_26_off": fit_off,
            "fit_24_26_off_minus_mkt": fit_priced,
            "frac_priced_point": frac_priced,
            "folds": fold_res,
            "same_sign_improve_folds": int(same_sign_improve),
            "oos_pooled": {
                "n": int(len(oos_e)),
                "rmse_null": oos_rmse0,
                "rmse_fit": oos_rmse1,
                "d_rmse": oos_rmse1 - oos_rmse0,
                "slope": oos_slope_fit["c"],
                "ci_slope": oos_slope_fit["ci_c"],
                "p_slope": oos_slope_fit["p_c"],
            },
        })

    q_vals_tr = bh_fdr([r["fit_24_26_mkt"]["p_c"] for r in part_a_rows])
    q_vals_cl = bh_fdr([r["fit_24_26_mkt_date_cl"]["p_c_cl"] for r in part_a_rows])
    q_vals_oos = bh_fdr([r["oos_pooled"]["p_slope"] for r in part_a_rows])
    for r, qt, qcl, qo in zip(part_a_rows, q_vals_tr, q_vals_cl, q_vals_oos):
        r["fit_24_26_mkt"]["bh_q"] = qt
        r["fit_24_26_mkt_date_cl"]["bh_q_cl"] = qcl
        r["oos_pooled"]["bh_q"] = qo

    # Joint standardized OLS diagnostic on 2024-2026 & 2027 (checking collinearity)
    joint_diag = {}
    for target, cols, y_act, mkt_col in [
        ("total", ["coaching_pace", "coaching_blowout_rest_total", "coaching_foul_tendency", "matchup_three", "form_l3"], "total_points", "mkt_total_close"),
        ("margin", ["fatigue_rest", "fatigue_travel", "form_l3", "coaching_blowout_rest_margin"], "margin", "mkt_margin_close"),
    ]:
        sub = fr[fr["final"].astype(bool) & np.isfinite(fr[y_act]) & np.isfinite(fr[mkt_col])].copy()
        if target == "margin":
            sub = sub[sub["margin"] != 0]
        for c in cols:
            sub = sub[np.isfinite(sub[c])]
        sub["e_mkt"] = sub[y_act] - sub[mkt_col]
        tr = sub[(sub["season"] >= 2024) & (sub["season"] <= 2026)]
        te = sub[sub["season"] == 2027]
        mu = tr[cols].mean()
        sd = tr[cols].std(ddof=0)
        Xtr = np.column_stack([np.ones(len(tr)), ((tr[cols] - mu) / sd).to_numpy()])
        Xte = np.column_stack([np.ones(len(te)), ((te[cols] - mu) / sd).to_numpy()])
        ytr = tr["e_mkt"].to_numpy()
        yte = te["e_mkt"].to_numpy()
        XtX_inv = np.linalg.inv(Xtr.T @ Xtr)
        beta = XtX_inv @ (Xtr.T @ ytr)
        resid = ytr - Xtr @ beta
        h = np.einsum("ij,jk,ik->i", Xtr, XtX_inv, Xtr)
        w = (resid / np.clip(1.0 - h, 1e-6, None)) ** 2
        cov = XtX_inv @ (Xtr.T @ (w[:, None] * Xtr)) @ XtX_inv
        se = np.sqrt(np.diag(cov))
        pred_te = Xte @ beta
        joint_diag[target] = {
            "n_tr": int(len(tr)),
            "n_te": int(len(te)),
            "intercept": float(beta[0]),
            "std_coefs": {c: {"b": float(beta[i + 1]), "se": float(se[i + 1]), "t": float(beta[i + 1] / se[i + 1])} for i, c in enumerate(cols)},
            "r2_tr": float(1.0 - np.var(resid) / np.var(ytr)),
            "rmse_null_2027": float(np.sqrt(np.mean(yte ** 2))),
            "rmse_joint_2027": float(np.sqrt(np.mean((yte - pred_te) ** 2))),
            "d_rmse_2027": float(np.sqrt(np.mean((yte - pred_te) ** 2)) - np.sqrt(np.mean(yte ** 2))),
        }

    # Part B: Real pre-tip Kalshi asks (Dec 1-22, 2026) anchored to Kalshi ladder-implied mean
    part_b_rows = []
    tests_b = list(PRIMARY_TESTS) + [("fatigue_rest", "margin", "KXNCAAMBGAME", "secondary")]
    for fcol, target, series, prior in tests_b:
        a_fit, c_fit = coefs_24_26[(fcol, target)]
        mkt_col = "mkt_margin" if target == "margin" else "mkt_total"
        sub = fc_f[fc_f["series"] == series].copy()
        sub = sub[np.isfinite(sub[mkt_col]) & np.isfinite(sub[fcol])].copy()
        y = sub["outcome"].to_numpy(dtype=float)
        ask = sub["ya"].to_numpy(dtype=float)
        mid = sub["mid"].to_numpy(dtype=float)
        gids = sub["game_id"].to_numpy()
        days = sub["pt_date"].to_numpy()

        f_val = sub[fcol].to_numpy(dtype=float)
        mkt_mean = sub[mkt_col].to_numpy(dtype=float)
        if series == "KXNCAAMBSPREAD":
            side = sub["side"].to_numpy(dtype=float)
            sd = sub["sd_margin"].to_numpy(dtype=float)
            strike = sub["strike"].to_numpy(dtype=float)
            p_mkt = gt_probability(side * mkt_mean, sd, strike, no_ties=False)
            p_cand = gt_probability(side * (mkt_mean + a_fit + c_fit * f_val), sd, strike, no_ties=False)
            p_slope = gt_probability(side * (mkt_mean + c_fit * f_val), sd, strike, no_ties=False)
        elif series == "KXNCAAMBGAME":
            side = sub["side"].to_numpy(dtype=float)
            sd = sub["sd_margin"].to_numpy(dtype=float)
            p_mkt = gt_probability(side * mkt_mean, sd, 0.0, no_ties=True)
            p_cand = gt_probability(side * (mkt_mean + a_fit + c_fit * f_val), sd, 0.0, no_ties=True)
            p_slope = gt_probability(side * (mkt_mean + c_fit * f_val), sd, 0.0, no_ties=True)
        else:
            sd = sub["sd_total"].to_numpy(dtype=float)
            strike = sub["strike"].to_numpy(dtype=float)
            p_mkt = gt_probability(mkt_mean, sd, strike, no_ties=False)
            p_cand = gt_probability(mkt_mean + a_fit + c_fit * f_val, sd, strike, no_ties=False)
            p_slope = gt_probability(mkt_mean + c_fit * f_val, sd, strike, no_ties=False)

        b_cand, b_mkt, b_slope, b_ask, b_mid = brier(p_cand, y), brier(p_mkt, y), brier(p_slope, y), brier(ask, y), brier(mid, y)
        l_cand, l_mkt, l_slope, l_ask = ll(p_cand, y), ll(p_mkt, y), ll(p_slope, y), ll(ask, y)

        fee = 0.07 * ask * (1.0 - ask)
        sel = p_cand >= ask + fee
        if sel.sum() > 0:
            r_sel = (y[sel] - ask[sel] - fee[sel]) * 100.0
            r_boot = cluster_boot_mean(r_sel, gids[sel], seed=SEED + 1)
            r_info = {"n": int(sel.sum()), "games": int(len(np.unique(gids[sel]))), "r_cents": r_boot}
        else:
            r_info = {"n": 0, "games": 0, "r_cents": None}

        # Descriptive NO-side check: NO ask = 1 - yb
        yb = sub["yb"].to_numpy(dtype=float)
        no_ask = 1.0 - yb
        no_fee = 0.07 * no_ask * (1.0 - no_ask)
        sel_no = (1.0 - p_cand) >= no_ask + no_fee
        if sel_no.sum() > 0:
            r_no = ((1.0 - y[sel_no]) - no_ask[sel_no] - no_fee[sel_no]) * 100.0
            r_no_info = {"n": int(sel_no.sum()), "games": int(len(np.unique(gids[sel_no]))), "r_cents": cluster_boot_mean(r_no, gids[sel_no], seed=SEED + 2)}
        else:
            r_no_info = {"n": 0, "games": 0, "r_cents": None}

        # Combined YES/NO descriptive check
        row = {
            "factor": fcol,
            "target": target,
            "series": series,
            "prior": prior,
            "a_24_26": float(a_fit),
            "c_24_26": float(c_fit),
            "n_contracts": int(len(sub)),
            "n_games": int(len(np.unique(gids))),
            "n_days": int(len(np.unique(days))),
            "d_brier_cand_mkt": cluster_boot_mean(b_cand - b_mkt, gids, seed=SEED),
            "d_ll_cand_mkt": cluster_boot_mean(l_cand - l_mkt, gids, seed=SEED),
            "d_brier_slope_mkt": cluster_boot_mean(b_slope - b_mkt, gids, seed=SEED),
            "d_ll_slope_mkt": cluster_boot_mean(l_slope - l_mkt, gids, seed=SEED),
            "d_brier_cand_ask": cluster_boot_mean(b_cand - b_ask, gids, seed=SEED),
            "d_ll_cand_ask": cluster_boot_mean(l_cand - l_ask, gids, seed=SEED),
            "d_brier_mkt_ask": cluster_boot_mean(b_mkt - b_ask, gids, seed=SEED),
            "d_ll_mkt_ask": cluster_boot_mean(l_mkt - l_ask, gids, seed=SEED),
            "d_brier_cand_mid": cluster_boot_mean(b_cand - b_mid, gids, seed=SEED),
            "yes_exec": r_info,
            "no_exec": r_no_info,
        }
        part_b_rows.append(row)

    # Apply prereg nomination rule
    verdicts = []
    for pa, pb in zip(part_a_rows, part_b_rows[: len(part_a_rows)]):
        proxy_pass = (
            pa["fit_24_26_mkt"]["bh_q"] < 0.10
            and pa["same_sign_improve_folds"] >= 2
            and pa["oos_pooled"]["d_rmse"] < 0.0
        )
        kalshi_pass = (
            pb["d_brier_cand_mkt"]["hi"] < 0.0
            and pb["d_ll_cand_mkt"]["hi"] < 0.0
            and pb["d_brier_cand_ask"]["hi"] < 0.0
        )
        verdict = "NOMINATE_FOR_K3" if (proxy_pass or kalshi_pass) else "KILL"
        pb["verdict"] = verdict
        pa["verdict"] = verdict
        verdicts.append({
            "factor": pa["factor"],
            "target": pa["target"],
            "series": pa["series"],
            "proxy_pass": bool(proxy_pass),
            "kalshi_pass": bool(kalshi_pass),
            "verdict": verdict,
        })

    # Secondary game verdict
    part_b_rows[-1]["verdict"] = (
        "NOMINATE_FOR_K3"
        if (
            part_b_rows[-1]["d_brier_cand_mkt"]["hi"] < 0.0
            and part_b_rows[-1]["d_ll_cand_mkt"]["hi"] < 0.0
            and part_b_rows[-1]["d_brier_cand_ask"]["hi"] < 0.0
        )
        else "KILL"
    )

    out = {
        "prereg_commit": "e1b70c286",
        "rest_reproduction_bad": rest_bad,
        "close_sign_check": {"n": int(len(fin_cl)), "corr_margin": corr_m, "corr_total": corr_t},
        "part_a_proxy": part_a_rows,
        "joint_diagnostic": joint_diag,
        "part_b_kalshi": part_b_rows,
        "verdicts": verdicts,
    }
    out_path = HERE / "results.json"
    out_path.write_text(json.dumps(out, indent=2))
    print(f"Wrote {out_path}")

    print("\n=== PART A: 2024-2026 FIT (OFFICIAL vs MARKET CLOSE) + EXPANDING OOS ===")
    print(f"{'factor':28s} {'tgt':6s} {'c_off':>8s} {'c_mkt':>8s} {'p_mkt':>7s} {'q_BH':>6s} {'%pric':>6s} {'F_ok':>4s} {'dRMSE_oos':>10s} {'verdict':>15s}")
    for r in part_a_rows:
        co = r["fit_24_26_off"]["c"]
        cm = r["fit_24_26_mkt"]["c"]
        pm = r["fit_24_26_mkt"]["p_c"]
        qm = r["fit_24_26_mkt"]["bh_q"]
        fp = f"{100*r['frac_priced_point']:5.0f}%" if r["frac_priced_point"] is not None else "   n/a"
        print(f"{r['factor']:28s} {r['target']:6s} {co:+8.4f} {cm:+8.4f} {pm:7.4f} {qm:6.3f} {fp:>6s} {r['same_sign_improve_folds']:>2d}/3 {r['oos_pooled']['d_rmse']:+10.5f} {r['verdict']:>15s}")

    print("\n=== PART A JOINT DIAGNOSTIC (STANDARDIZED, 2024-2026 -> 2027) ===")
    for tgt, jd in joint_diag.items():
        print(f"  {tgt}: n_tr={jd['n_tr']} n_te={jd['n_te']} R2_tr={jd['r2_tr']:.5f} dRMSE_2027={jd['d_rmse_2027']:+.5f}")
        for c, v in jd["std_coefs"].items():
            print(f"    {c:28s}: b_std={v['b']:+.4f} se={v['se']:.4f} t={v['t']:+.2f}")

    print("\n=== PART B: KALSHI ASKS (Dec 1-22, 18 PT dates) — ANCHORED TO KALSHI LADDER MEAN ===")
    print(f"{'factor':28s} {'series':15s} {'n/g':>9s} {'cand-mkt dB':>24s} {'cand-ask dB':>24s} {'mkt-ask dB':>10s}")
    for r in part_b_rows:
        ng = f"{r['n_contracts']}/{r['n_games']}"
        cm = f"{r['d_brier_cand_mkt']['mean']:+.5f} [{r['d_brier_cand_mkt']['lo']:+.5f},{r['d_brier_cand_mkt']['hi']:+.5f}]"
        ca = f"{r['d_brier_cand_ask']['mean']:+.5f} [{r['d_brier_cand_ask']['lo']:+.5f},{r['d_brier_cand_ask']['hi']:+.5f}]"
        ma = f"{r['d_brier_mkt_ask']['mean']:+.5f}"
        print(f"{r['factor']:28s} {r['series']:15s} {ng:>9s} {cm:>24s} {ca:>24s} {ma:>10s}")


if __name__ == "__main__":
    main()
