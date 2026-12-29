#!/usr/bin/env python3
"""Exp 129 — Scout 143 on k_legs (Tiwari et al. competence gate, our adaptation).

PAPER ONLY. Exp 125 already scored a paper-trial / ask-band proxy version and is left
untouched. This run uses k_legs, drops the 448 saturated rows (model_p_raw >= 0.999 or
<= 0.001), and regimes = sport (league) × market type (mtype). Volume/OI and minutes
since listing are not on k_legs and are not invented.

Train 2026-11-06..20, test 2026-11-21..27, Nov 28-29 shown apart. No lookahead.
Compare Brier and log loss to price alone, one global affine blend, and the frozen
Exp 83 beta-transformed linear pool. Kill if there is no CI-clear Brier gain (regime
vs global) or if c_r is about 0 in every regime.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta as Beta

PT = timezone(timedelta(hours=-8))
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/strategy_lab"
KLEGS = ROOT / "research/mass_search/data/k_legs.parquet"

TRAIN_LO, TRAIN_HI = "2026-11-06", "2026-11-20"
TEST_LO, TEST_HI = "2026-11-21", "2026-11-27"
BARRED = {"2026-11-28", "2026-11-29"}

# Frozen Exp 83 primary BLP (fit on Nov 6-20 paper-trial; no test lookahead)
EXP83_BLP = dict(w_model=0.06382609443540038, alpha=1.0794591162412501, beta=1.0680422441199706)
CLIP = (0.001, 0.999)
LAMBDA_GRID = [0.0, 0.1, 1.0, 10.0, 100.0, 1000.0]
MIN_REGIME_TRAIN = 200
B_BOOT = 2000
SEED = 129


def r6(x):
    return None if x is None else round(float(x) + 0.0, 6)


def r4(x):
    return None if x is None else round(float(x) + 0.0, 4)


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), CLIP[0], CLIP[1])


def brier(y, p):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2))


def logloss(y, p):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def idea56(df, n_games=None):
    days = sorted(df["day"].unique()) if len(df) else []
    games = int(df["game"].nunique()) if (n_games is None and "game" in df.columns and len(df)) else n_games
    return {
        "date_min": days[0] if days else None,
        "date_max": days[-1] if days else None,
        "n_days": len(days),
        "n_games": games,
        "n": int(len(df)),
        "IDEA-56": "TOO SHORT" if len(days) < 14 else "not too short",
    }


def ols(X, y):
    # X includes intercept column
    theta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return theta


def shrink_fit(X, y, theta_g, lam):
    xtx = X.T @ X
    xty = X.T @ y
    A = xtx + lam * np.eye(X.shape[1])
    b = xty + lam * theta_g
    try:
        return np.linalg.solve(A, b)
    except np.linalg.LinAlgError:
        return theta_g.copy()


def design(price, model):
    return np.column_stack([np.ones(len(price)), price, model])


def pred(theta, price, model):
    return clip_p(theta[0] + theta[1] * price + theta[2] * model)


def blp(price, model, w, a, b):
    mix = clip_p(w * model + (1 - w) * price)
    return clip_p(Beta.cdf(mix, a, b))


def assign_regimes(train_df, all_df, min_n=MIN_REGIME_TRAIN):
    """league × mtype, merge rare cells on TRAIN counts only (to league__other, then other__other)."""
    key = train_df["league"].astype(str) + "×" + train_df["mtype"].astype(str)
    counts = key.value_counts()
    mapping = {}
    league_other_counts = defaultdict(int)
    for k, n in counts.items():
        if n >= min_n:
            mapping[k] = k
        else:
            league = k.split("×", 1)[0]
            mapping[k] = f"{league}×other"
            league_other_counts[mapping[k]] += n
    # second pass: if league×other still < min_n, dump to other×other
    for k, label in list(mapping.items()):
        if label.endswith("×other") and league_other_counts[label] < min_n:
            mapping[k] = "other×other"

    def apply(df):
        k = df["league"].astype(str) + "×" + df["mtype"].astype(str)
        return k.map(lambda x: mapping.get(x, mapping.get(
            x if x in mapping else (
                f"{x.split('×',1)[0]}×other" if f"{x.split('×',1)[0]}×other" in set(mapping.values()) else "other×other"
            )
        )))
    # unseen test cells: map via same rule (league×other or other×other)
    def apply2(df):
        out = []
        for lg, mt in zip(df["league"].astype(str), df["mtype"].astype(str)):
            k = f"{lg}×{mt}"
            if k in mapping:
                out.append(mapping[k])
            else:
                lo = f"{lg}×other"
                # if that label exists in mapping values, use it, else other×other
                if lo in set(mapping.values()) or lo in mapping.values():
                    out.append(lo if lo in set(mapping.values()) else "other×other")
                else:
                    out.append("other×other")
        return np.array(out, dtype=object)
    return apply2, mapping, {str(k): int(v) for k, v in counts.items()}


def fit_pool(train, lam, regime_col="regime"):
    price = train["ask"].to_numpy(float)
    model = train["model_p"].to_numpy(float)
    y = train["y"].to_numpy(float)
    X = design(price, model)
    theta_g = ols(X, y)
    thetas = {"__global__": theta_g}
    for r, g in train.groupby(regime_col, sort=False):
        Xr = design(g["ask"].to_numpy(float), g["model_p"].to_numpy(float))
        yr = g["y"].to_numpy(float)
        thetas[r] = shrink_fit(Xr, yr, theta_g, lam)
    return thetas


def predict_pool(df, thetas, regime_col="regime"):
    p = np.empty(len(df), dtype=float)
    price = df["ask"].to_numpy(float)
    model = df["model_p"].to_numpy(float)
    reg = df[regime_col].to_numpy()
    theta_g = thetas["__global__"]
    # default global
    p[:] = pred(theta_g, price, model)
    for r, theta in thetas.items():
        if r == "__global__":
            continue
        m = reg == r
        if m.any():
            p[m] = pred(theta, price[m], model[m])
    return p


def chrono_cv(train, regimes_assign, days, lam_grid):
    days = list(days)
    if len(days) < 5:
        return 1.0, {"reason": "too few train days for CV; default lambda 1.0", "grid": lam_grid}
    # first 4 days initial, remaining days in up to 3 contiguous blocks
    rest = days[4:]
    nblocks = min(3, len(rest))
    blocks = [rest[i::nblocks] if False else None for i in range(nblocks)]
    # contiguous blocks
    cuts = np.array_split(rest, nblocks)
    scores = {lam: [] for lam in lam_grid}
    val_dates = []
    start = days[:4]
    seen = list(start)
    for block in cuts:
        block = list(block)
        if not block:
            continue
        tr = train[train["day"].isin(seen)].copy()
        va = train[train["day"].isin(block)].copy()
        if len(tr) < 100 or len(va) < 50:
            seen.extend(block)
            continue
        assign, mapping, _ = regimes_assign(tr, tr)
        tr = tr.copy(); va = va.copy()
        tr["regime"] = assign(tr)
        va["regime"] = assign(va)
        for lam in lam_grid:
            thetas = fit_pool(tr, lam)
            p = predict_pool(va, thetas)
            scores[lam].append(logloss(va["y"], p) * len(va))
        val_dates.extend(block)
        seen.extend(block)
    means = {}
    for lam, sc in scores.items():
        if sc:
            means[lam] = float(sum(sc) / max(1, len(sc)))
    if not means:
        return 1.0, {"reason": "empty CV", "grid": lam_grid}
    # smallest lambda on ties
    best = sorted(means, key=lambda L: (means[L], L))[0]
    return best, {"weighted_log_loss": {str(k): v for k, v in means.items()}, "lambda_selected": best, "validation_dates": val_dates, "lambda_grid": lam_grid}


def boot_metric_deltas(y, p_a, p_b, games, n_boot=B_BOOT, seed=SEED):
    """delta = metric(a)-metric(b); also metric values. Cluster by game."""
    rng = np.random.default_rng(seed)
    y = np.asarray(y, float)
    pa, pb = clip_p(p_a), clip_p(p_b)
    games = np.asarray(games)
    uniq, inv = np.unique(games, return_inverse=True)
    G = len(uniq)
    # pre-agg per game sums for brier and logloss numerators
    def game_sums(p):
        e2 = (p - y) ** 2
        ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
        s2 = np.zeros(G); sll = np.zeros(G); n = np.zeros(G)
        np.add.at(s2, inv, e2)
        np.add.at(sll, inv, ll)
        np.add.at(n, inv, 1)
        return s2, sll, n
    a2, all_, an = game_sums(pa)
    b2, bll, bn = game_sums(pb)
    # point on full data
    n_tot = an.sum()
    out = {
        "brier_a": float(a2.sum() / n_tot),
        "brier_b": float(b2.sum() / n_tot),
        "logloss_a": float(all_.sum() / n_tot),
        "logloss_b": float(bll.sum() / n_tot),
    }
    d_brier = np.empty(n_boot)
    d_ll = np.empty(n_boot)
    for i in range(n_boot):
        draw = rng.integers(0, G, size=G)
        na = an[draw].sum()
        d_brier[i] = (a2[draw].sum() - b2[draw].sum()) / na
        d_ll[i] = (all_[draw].sum() - bll[draw].sum()) / na
    out["delta_brier_a_minus_b"] = out["brier_a"] - out["brier_b"]
    out["delta_brier_ci95"] = [float(np.quantile(d_brier, 0.025)), float(np.quantile(d_brier, 0.975))]
    out["delta_logloss_a_minus_b"] = out["logloss_a"] - out["logloss_b"]
    out["delta_logloss_ci95"] = [float(np.quantile(d_ll, 0.025)), float(np.quantile(d_ll, 0.975))]
    return out


def boot_c_coefs(train, lam, n_boot=B_BOOT, seed=SEED + 1):
    rng = np.random.default_rng(seed)
    games = train["game"].to_numpy()
    uniq = np.unique(games)
    G = len(uniq)
    # group indices by game
    idx = {g: np.where(games == g)[0] for g in uniq}
    regs = sorted(train["regime"].unique())
    store = {r: [] for r in regs}
    # use integer positions
    price = train["ask"].to_numpy(float)
    model = train["model_p"].to_numpy(float)
    y = train["y"].to_numpy(float)
    regime = train["regime"].to_numpy()
    # For speed, sample game indices and concatenate
    uniq_list = list(uniq)
    for _ in range(n_boot):
        draw = rng.integers(0, G, size=G)
        parts = [idx[uniq_list[j]] for j in draw]
        ii = np.concatenate(parts)
        tr = pd.DataFrame({
            "ask": price[ii], "model_p": model[ii], "y": y[ii], "regime": regime[ii],
        })
        thetas = fit_pool(tr, lam)
        for r in regs:
            th = thetas.get(r, thetas["__global__"])
            store[r].append(float(th[2]))
    out = {}
    for r, vals in store.items():
        a = np.array(vals)
        out[r] = {"mean": float(a.mean()), "ci95": [float(np.quantile(a, 0.025)), float(np.quantile(a, 0.975))]}
    return out


def main():
    generated = datetime.now(PT).strftime("%Y-%m-%d %I:%M:%S %p PT")
    df = pd.read_parquet(KLEGS)
    n_raw = int(len(df))
    sat = (df["model_p_raw"] >= 0.999) | (df["model_p_raw"] <= 0.001)
    n_sat = int(sat.sum())
    # also drop invalid
    ok = (~sat) & df["ask"].between(0, 1) & df["model_p"].between(0, 1) & df["y"].isin([0, 1]) & df["ask"].notna() & df["model_p"].notna()
    d = df.loc[ok].copy()
    # fields that do not exist
    missing_fields = {
        "volume": "volume" not in df.columns,
        "open_interest": not any(c in df.columns for c in ("open_interest", "oi", "openInterest")),
        "minutes_since_listing": "minutes_since_listing" not in df.columns,
        "note": "quote_age_min is quote age, tts_h is hours to start; neither is minutes since listing and neither is used as a regime.",
    }

    train = d[(d["day"] >= TRAIN_LO) & (d["day"] <= TRAIN_HI)].copy()
    test = d[(d["day"] >= TEST_LO) & (d["day"] <= TEST_HI)].copy()
    barred = d[d["day"].isin(BARRED)].copy()

    assign, mapping, train_cell_counts = assign_regimes(train, d)
    train["regime"] = assign(train)
    test["regime"] = assign(test)
    barred["regime"] = assign(barred)

    days_train = sorted(train["day"].unique())
    lam, cv = chrono_cv(train, assign_regimes, days_train, LAMBDA_GRID)
    thetas = fit_pool(train, lam)
    theta_g = thetas["__global__"]

    def pack_split(split):
        price = split["ask"].to_numpy(float)
        model = split["model_p"].to_numpy(float)
        y = split["y"].to_numpy(float)
        p_price = clip_p(price)
        p_global = pred(theta_g, price, model)
        p_regime = predict_pool(split, thetas)
        p_beta = blp(price, model, EXP83_BLP["w_model"], EXP83_BLP["alpha"], EXP83_BLP["beta"])
        p_model = clip_p(model)
        methods = {
            "price": {"brier": r6(brier(y, p_price)), "log_loss": r6(logloss(y, p_price))},
            "global_blend": {"brier": r6(brier(y, p_global)), "log_loss": r6(logloss(y, p_global))},
            "regime_pool": {"brier": r6(brier(y, p_regime)), "log_loss": r6(logloss(y, p_regime))},
            "exp83_beta_pool": {"brier": r6(brier(y, p_beta)), "log_loss": r6(logloss(y, p_beta))},
            "model": {"brier": r6(brier(y, p_model)), "log_loss": r6(logloss(y, p_model))},
        }
        games = split["game"].to_numpy()
        boot = {
            "regime_vs_global": boot_metric_deltas(y, p_regime, p_global, games, B_BOOT, SEED),
            "regime_vs_price": boot_metric_deltas(y, p_regime, p_price, games, B_BOOT, SEED + 2),
            "regime_vs_beta": boot_metric_deltas(y, p_regime, p_beta, games, B_BOOT, SEED + 3),
            "global_vs_price": boot_metric_deltas(y, p_global, p_price, games, B_BOOT, SEED + 4),
        }
        # tidy CIs
        def tidy(b):
            return {
                "delta_brier": r6(b["delta_brier_a_minus_b"]),
                "delta_brier_ci95": [r6(z) for z in b["delta_brier_ci95"]],
                "delta_logloss": r6(b["delta_logloss_a_minus_b"]),
                "delta_logloss_ci95": [r6(z) for z in b["delta_logloss_ci95"]],
                "brier_a": r6(b["brier_a"]),
                "brier_b": r6(b["brier_b"]),
            }
        return methods, {k: tidy(v) for k, v in boot.items()}

    test_methods, test_boot = pack_split(test)
    barred_methods, barred_boot = pack_split(barred)

    # coefficient CIs from train game bootstrap (no test outcomes)
    print("bootstrapping c_r ...", flush=True)
    c_ci = boot_c_coefs(train, lam, B_BOOT, SEED + 7)

    regimes_out = []
    c_zero_every = True
    for r, g in train.groupby("regime"):
        th = thetas[r]
        ci = c_ci.get(r, {})
        includes0 = True
        if ci.get("ci95"):
            lo, hi = ci["ci95"]
            includes0 = (lo <= 0 <= hi)
            if not includes0:
                c_zero_every = False
        regimes_out.append({
            "regime": r,
            "n_train": int(len(g)),
            "n_test": int((test["regime"] == r).sum()),
            "a": r6(th[0]),
            "b_price": r6(th[1]),
            "c_model": r6(th[2]),
            "c_model_boot_mean": r6(ci.get("mean")),
            "c_model_ci95": [r6(z) for z in ci.get("ci95", [None, None])],
            "c_ci_includes_0": includes0,
        })
    regimes_out.sort(key=lambda x: -x["n_train"])

    # kill rule: CI-clear Brier gain = regime Brier minus global Brier CI entirely < 0
    dbr = test_boot["regime_vs_global"]["delta_brier_ci95"]
    ci_clear_brier_gain = (dbr[1] < 0)
    kill = (not ci_clear_brier_gain) or c_zero_every
    if not len(train) or not len(test):
        verdict = "UNSCOREABLE"
        reason = "Insufficient k_legs rows after exclusions in the requested windows."
        conf = "high"
    else:
        verdict = "KILL" if kill else "ALIVE"
        reason = (
            f"Held-out ΔBrier (regime − global) {test_boot['regime_vs_global']['delta_brier']} "
            f"{test_boot['regime_vs_global']['delta_brier_ci95']}; "
            f"CI-clear Brier gain={ci_clear_brier_gain}. "
            f"c_r CI includes 0 in every regime={c_zero_every}."
        )
        conf = "high" if kill else "moderate"

    out = {
        "exp": 129,
        "scout": "scout-2026-12-02-143",
        "title": "k_legs regime-gated affine pool (league × mtype); Exp 125 ask-band paper-trial run left untouched",
        "paper_only": True,
        "adaptation_note": "Tiwari et al. is about LLM event forecasts; this is our adaptation to model_p vs Kalshi ask on k_legs.",
        "generated_at_pt": generated,
        "source": str(KLEGS.relative_to(ROOT)),
        "n_k_legs_raw": n_raw,
        "n_saturated_excluded": n_sat,
        "saturation_rule": "model_p_raw >= 0.999 or model_p_raw <= 0.001",
        "n_eligible": int(len(d)),
        "missing_fields_not_invented": missing_fields,
        "regimes": "league × mtype; rare train cells (<200) merged to league×other or other×other using train counts only",
        "train_cell_counts_before_merge": train_cell_counts,
        "regime_mapping": mapping,
        "split": {"train": f"{TRAIN_LO}..{TRAIN_HI}", "test": f"{TEST_LO}..{TEST_HI}", "barred": "2026-11-28..29 descriptive only"},
        "idea56": {"all_eligible": idea56(d), "train": idea56(train), "test": idea56(test), "barred": idea56(barred)},
        "lambda_cv": cv,
        "lambda_selected": lam,
        "global_coefficients": {"a": r6(theta_g[0]), "b_price": r6(theta_g[1]), "c_model": r6(theta_g[2])},
        "regimes_fit": regimes_out,
        "exp83_beta_pool_frozen": EXP83_BLP,
        "held_out": {"methods": test_methods, "boot_B": B_BOOT, "boot_seed": SEED, "comparisons": test_boot},
        "barred_descriptive": {"methods": barred_methods, "comparisons": barred_boot, "note": "Descriptive only; not used to pick lambda, regimes, or the verdict."},
        "kill_rule": {
            "ci_clear_brier_gain_regime_vs_global": ci_clear_brier_gain,
            "c_r_about_0_in_every_regime": c_zero_every,
            "outcome": verdict,
        },
        "verdict": verdict,
        "confidence": conf,
        "verdict_reason": reason,
        "exp125_untouched": "research/strategy_lab/exp125_scout143_results.json (paper-trial, ask-band proxies)",
    }
    (OUT / "exp129_scout143_results.json").write_text(json.dumps(out, indent=2) + "\n")

    def fmt_ci(ci):
        return f"[{ci[0]:.6f}, {ci[1]:.6f}]"

    lines = [
        "Exp 129 / scout-2026-12-02-143 — PAPER ONLY; k_legs adaptation (Exp 125 paper-trial/ask-band run untouched).",
        f"Generated {generated}. k_legs n={n_raw}; excluded {n_sat} saturated (target 448); eligible {len(d)}.",
        "No volume/OI and no minutes-since-listing on k_legs; not invented. Regimes = league × mtype.",
        f"IDEA-56 all: {out['idea56']['all_eligible']}",
        f"IDEA-56 train: {out['idea56']['train']}",
        f"IDEA-56 test: {out['idea56']['test']}",
        f"IDEA-56 barred: {out['idea56']['barred']} (shown apart).",
        f"Lambda {lam} by chronological train CV. Global a={r6(theta_g[0])} b={r6(theta_g[1])} c={r6(theta_g[2])}.",
    ]
    for r in regimes_out:
        lines.append(
            f"  {r['regime']} n_train={r['n_train']}: c={r['c_model']} {r['c_model_ci95']} includes0={r['c_ci_includes_0']}"
        )
    hm = test_methods
    lines.append(
        "Held-out Nov 21–27: method | log loss | Brier — "
        + ", ".join(f"{k}: {v['log_loss']} | {v['brier']}" for k, v in hm.items())
    )
    cg = test_boot["regime_vs_global"]
    cp = test_boot["regime_vs_price"]
    lines.append(
        f"ΔBrier regime−global {cg['delta_brier']} {fmt_ci(cg['delta_brier_ci95'])}; "
        f"ΔBrier regime−price {cp['delta_brier']} {fmt_ci(cp['delta_brier_ci95'])}. Game bootstrap B={B_BOOT}."
    )
    lines.append(f"Kill: CI-clear Brier gain vs global={ci_clear_brier_gain}; c_r≈0 every regime={c_zero_every}.")
    lines.append(f"Verdict: {verdict} ({conf}). {reason}")
    lines.append("Nov 28–29 descriptive only in JSON; no selection or training. No trades or live writes.")
    (OUT / "exp129_scout143_SUMMARY.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
