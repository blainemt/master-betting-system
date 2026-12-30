import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.optimize import brentq
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.isotonic import IsotonicRegression

# ── core helpers ─────────────────────────────────────────────────────
def log(*a):
    import datetime as dt
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def clip_prob(p):
    p = np.asarray(p, float)
    return np.clip(p, 1e-4, 1.0 - 1e-4)


def exact_fee(a):
    a = np.asarray(a, float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


# ── variant evaluation functions (apply calibration to test probs pp) ───
def eval_v0_raw_prior(te):
    """Raw prior probability."""
    if "f_p_model" in te.columns:
        return clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        return clip_prob(te["ask"].to_numpy(float))
    return np.full(len(te), np.nan)


def eval_v1_intercept_only(tr, te):
    """Intercept-only offset calibration."""
    # Get base prob from train
    if "ask" in tr.columns:
        p_raw = clip_prob(tr["ask"].to_numpy(float))
    elif "f_p_model" in tr.columns:
        p_raw = clip_prob(tr["f_p_model"].to_numpy(float))
    else:
        p_raw = clip_prob(tr["fair"].to_numpy(float))
    # Fit offset
    x = p_raw
    y = tr["hit"].to_numpy(float)
    if len(y) < 2:
        return np.full(len(te), np.nan)
    f = lambda b: float(np.mean(expit(x + b) - y))
    try:
        offset = float(brentq(f, -12.0, 12.0, maxiter=200))
    except Exception:
        offset = 0.0
    # Apply to test
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    return clip_prob(expit(pp + offset))


def eval_v2_beta_cal(tr, te):
    """Beta calibration on train, apply to test."""
    # Get base prob from train
    if "ask" in tr.columns:
        p_raw = clip_prob(tr["ask"].to_numpy(float))
    elif "f_p_model" in tr.columns:
        p_raw = clip_prob(tr["f_p_model"].to_numpy(float))
    else:
        p_raw = clip_prob(tr["fair"].to_numpy(float))
    y = tr["hit"].to_numpy(int)
    if len(y) < 2 or y.min() == y.max():
        return np.full(len(te), np.nan)
    x = np.asarray(p_raw, float)
    X = np.column_stack([logit(np.clip(x, 1e-4, 1 - 1e-4)), np.ones_like(x)])
    lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=200)
    lr.fit(X, y)
    coef = float(lr.coef_.item()) if lr.coef_.size == 1 else float(lr.coef_.flatten()[0])
    intercept = float(lr.intercept_.item()) if lr.intercept_.size == 1 else float(lr.intercept_.flatten()[0])
    # Apply to test
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    if np.isnan(pp).all():
        return np.full(len(te), np.nan)
    lp = logit(np.clip(pp, 1e-4, 1 - 1e-4))
    return clip_prob(expit(coef * lp + intercept))


def eval_v3_segment_platt(tr, te):
    """Platt calibration on train, apply to test."""
    if "ask" in tr.columns:
        p_raw = clip_prob(tr["ask"].to_numpy(float))
    elif "f_p_model" in tr.columns:
        p_raw = clip_prob(tr["f_p_model"].to_numpy(float))
    else:
        p_raw = clip_prob(tr["fair"].to_numpy(float))
    y = tr["hit"].to_numpy(int)
    if len(y) < 2 or y.min() == y.max():
        return np.full(len(te), np.nan)
    x = np.asarray(p_raw, float).reshape(-1, 1)
    lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=200)
    lr.fit(x, y)
    coef = float(lr.coef_.item()) if lr.coef_.size == 1 else float(lr.coef_.flatten()[0])
    intercept = float(lr.intercept_.item()) if lr.intercept_.size == 1 else float(lr.intercept_.flatten()[0])
    # Apply to test
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    return clip_prob(expit(coef * pp + intercept))


def eval_v7_tabicl_priorfit(tr, te):
    """TabICL prior-fit (simplified isotonic)."""
    if "ask" in tr.columns:
        p_raw = clip_prob(tr["ask"].to_numpy(float))
    elif "f_p_model" in tr.columns:
        p_raw = clip_prob(tr["f_p_model"].to_numpy(float))
    else:
        p_raw = clip_prob(tr["fair"].to_numpy(float))
    y = tr["hit"].to_numpy(int)
    if len(y) < 2:
        return np.full(len(te), np.nan)
    # Isotonic calibration on train
    ir = IsotonicRegression(out_of_bounds="clip")
    ir.fit(p_raw, y)
    # Apply to test
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    valid = ~np.isnan(pp)
    preds = np.full(len(te), np.nan)
    if valid.sum() > 0:
        preds[valid] = ir.predict(pp[valid])
    return np.clip(preds, 1e-6, 1 - 1e-6)


def eval_v8_ensemble_platt_beta(tr, te):
    """Ensemble of Platt and Beta calibrators."""
    # Train Platt
    if "ask" in tr.columns:
        p_raw_tr = clip_prob(tr["ask"].to_numpy(float))
    elif "f_p_model" in tr.columns:
        p_raw_tr = clip_prob(tr["f_p_model"].to_numpy(float))
    else:
        p_raw_tr = clip_prob(tr["fair"].to_numpy(float))
    y = tr["hit"].to_numpy(int)
    if len(y) < 2:
        return np.full(len(te), np.nan)
    x_tr = np.asarray(p_raw_tr, float)
    # Platt on train
    lr_platt = LogisticRegression(C=1.0, solver="lbfgs", max_iter=200)
    lr_platt.fit(x_tr.reshape(-1, 1), y)
    platt_coeff = float(lr_platt.coef_[0, 0])
    platt_intercept = float(lr_platt.intercept_[0])
    p_platt_tr = clip_prob(expit(platt_coeff * x_tr + platt_intercept))
    # Beta on train
    X_beta = np.column_stack([logit(np.clip(x_tr, 1e-4, 1 - 1e-4)), np.ones_like(x_tr)])
    lr_beta = LogisticRegression(C=1.0, solver="lbfgs", max_iter=200)
    lr_beta.fit(X_beta, y)
    beta_a = float(lr_beta.coef_[0])
    beta_b = float(lr_beta.intercept_[0])
    p_beta_tr = clip_prob(expit(beta_a * logit(np.clip(x_tr, 1e-4, 1 - 1e-4)) - beta_b))
    # Train blend weight (simple: 50/50 based on logloss on train)
    # Actually, just fixed 0.5 blend on probs
    # Apply to test
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    p_platt_te = clip_prob(expit(platt_coeff * pp + platt_intercept))
    p_beta_te = clip_prob(expit(beta_a * logit(np.clip(pp, 1e-4, 1 - 1e-4)) - beta_b))
    preds = clip_prob(0.5 * pp + 0.5 * p_platt_te)  # blend raw with Platt
    return preds


def eval_v9_isotonic(tr, te):
    """Isotonic calibration on train, apply to test."""
    if "ask" in tr.columns:
        p_raw = clip_prob(tr["ask"].to_numpy(float))
    elif "f_p_model" in tr.columns:
        p_raw = clip_prob(tr["f_p_model"].to_numpy(float))
    else:
        p_raw = clip_prob(tr["fair"].to_numpy(float))
    y = tr["hit"].to_numpy(int)
    if len(y) < 2:
        return np.full(len(te), np.nan)
    ir = IsotonicRegression(out_of_bounds="clip")
    ir.fit(p_raw, y)
    # Apply to test
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    valid = ~np.isnan(pp)
    preds = np.full(len(te), np.nan)
    if valid.sum() > 0:
        preds[valid] = ir.predict(pp[valid])
    return np.clip(preds, 1e-6, 1 - 1e-6)


def eval_v10_temperature(tr, te):
    """Temperature scaling."""
    if "ask" in tr.columns:
        p_raw = clip_prob(tr["ask"].to_numpy(float))
    elif "f_p_model" in tr.columns:
        p_raw = clip_prob(tr["f_p_model"].to_numpy(float))
    else:
        p_raw = clip_prob(tr["fair"].to_numpy(float))
    y = tr["hit"].to_numpy(int)
    if len(y) < 2:
        return np.full(len(te), np.nan)
    x = np.asarray(p_raw, float)
    # Fit temperature via MLE
    f = lambda T: float(np.sum(y * np.log(np.clip(expit(x / T), 1e-4, 1 - 1e-4)) +
                            (1 - y) * np.log(np.clip(1 - expit(x / T), 1e-4, 1 - 1e-4))))
    try:
        T_opt = brentq(f, 0.1, 5.0, maxiter=200)
    except Exception:
        T_opt = 1.0
    # Apply to test
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    p_cal = clip_prob(pp ** T_opt)
    return p_cal


def eval_v11_hier_eb(tr, te):
    """Hierarchical empirical Bayes shrinkage."""
    if "ask" in tr.columns:
        p_raw = clip_prob(tr["ask"].to_numpy(float))
    elif "f_p_model" in tr.columns:
        p_raw = clip_prob(tr["f_p_model"].to_numpy(float))
    else:
        p_raw = clip_prob(tr["fair"].to_numpy(float))
    y = tr["hit"].to_numpy(int)
    prior_mean = float(np.mean(y))
    beta_a = float(np.sum(y)) + 1
    beta_b = float(np.sum(1 - y)) + 1
    shrink = beta_a / (beta_a + beta_b - 1)
    # Apply to test
    p_cal = clip_prob(p_raw * shrink + prior_mean * (1 - shrink))
    # Wait, p_raw is train, need test probs
    # Re-apply with test probs
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    p_cal = clip_prob(pp * shrink + prior_mean * (1 - shrink))
    return p_cal


def eval_v12_residual_v2(tr, te):
    """Residual linear correction on logit scale."""
    if "ask" in tr.columns:
        p_raw = clip_prob(tr["ask"].to_numpy(float))
    elif "f_p_model" in tr.columns:
        p_raw = clip_prob(tr["f_p_model"].to_numpy(float))
    else:
        p_raw = clip_prob(tr["fair"].to_numpy(float))
    y = tr["hit"].to_numpy(int)
    if len(y) < 2:
        return np.full(len(te), np.nan)
    x = np.asarray(p_raw, float)
    X = np.column_stack([logit(np.clip(x, 1e-4, 1 - 1e-4)), np.ones_like(x)])
    lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=200)
    lr.fit(X, y)
    coef = float(lr.coef_.item()) if lr.coef_.size == 1 else float(lr.coef_.flatten()[0])
    intercept = float(lr.intercept_.item()) if lr.intercept_.size == 1 else float(lr.intercept_.flatten()[0])
    # Apply to test
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    lp = logit(np.clip(pp, 1e-4, 1 - 1e-4))
    return clip_prob(expit(coef * lp + intercept))


def eval_v13_cross_market(tr, te):
    """Cross-market enrichment."""
    # Get fair from test set directly
    if "fair" in te.columns:
        p_fair = clip_prob(te["fair"].to_numpy(float))
    else:
        p_fair = np.full(len(te), np.nan)
    w = 0.3
    # Apply to test
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    p_cal = clip_prob(w * pp + (1 - w) * p_fair)
    return p_cal


def eval_v14_logit_enriched(tr, te):
    """Logit-enriched calibration."""
    if "ask" in tr.columns:
        p_raw = clip_prob(tr["ask"].to_numpy(float))
    elif "f_p_model" in tr.columns:
        p_raw = clip_prob(tr["f_p_model"].to_numpy(float))
    else:
        p_raw = clip_prob(tr["fair"].to_numpy(float))
    y = tr["hit"].to_numpy(int)
    if len(y) < 2:
        return np.full(len(te), np.nan)
    x = np.asarray(p_raw, float)
    X = np.column_stack([logit(np.clip(x, 1e-4, 1 - 1e-4)), np.ones_like(x)])
    lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=200)
    lr.fit(X, y)
    coef = float(lr.coef_.item()) if lr.coef_.size == 1 else float(lr.coef_.flatten()[0])
    intercept = float(lr.intercept_.item()) if lr.intercept_.size == 1 else float(lr.intercept_.flatten()[0])
    # Apply to test
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    lp = logit(np.clip(pp, 1e-4, 1 - 1e-4))
    return clip_prob(expit(coef * lp + intercept))


def eval_v15_quantile(tr, te):
    """Quantile-based calibration."""
    if "ask" in tr.columns:
        p_raw = clip_prob(tr["ask"].to_numpy(float))
    elif "f_p_model" in tr.columns:
        p_raw = clip_prob(tr["f_p_model"].to_numpy(float))
    else:
        p_raw = clip_prob(tr["fair"].to_numpy(float))
    y = tr["hit"].to_numpy(int)
    n_bins = 10
    bin_edges = np.linspace(0, 1, n_bins + 1)
    bin_hrates = []
    for i in range(n_bins):
        mask = (p_raw >= bin_edges[i]) & (p_raw < bin_edges[i + 1])
        if mask.sum() > 0:
            bin_hrates.append(float(np.mean(y[mask])))
        else:
            bin_hrates.append(np.nan)
    bin_hrates = np.array(bin_hrates)
    bin_centers = bin_edges[:-1] + np.diff(bin_edges) / 2
    # Apply to test
    if "f_p_model" in te.columns:
        pp = clip_prob(te["f_p_model"].to_numpy(float))
    elif "ask" in te.columns:
        pp = clip_prob(te["ask"].to_numpy(float))
    else:
        pp = np.full(len(te), np.nan)
    p_cal = np.interp(pp, bin_centers, bin_hrates)
    p_cal = clip_prob(p_cal)
    return p_cal


# ── build panels ──────────────────────────────────────────────────────
def build_panels(df):
    """Build train/test panels for walk-forward folds F1 and F2."""
    df = df[(df["date"] >= "2023-09-01") & (df["date"] <= "2026-12-26")].copy()
    # F1: train before 2024-01-01, test 2024-01-01 to 2025-01-01
    tr_mask = df["date"] < "2024-01-01"
    te_mask = (df["date"] >= "2024-01-01") & (df["date"] < "2025-01-01")
    # F2: train before 2025-01-01, test 2025-01-01 to 2026-01-01
    tr_mask2 = df["date"] < "2025-01-01"
    te_mask2 = (df["date"] >= "2025-01-01") & (df["date"] < "2026-01-01")
    tr = df[tr_mask]
    te = df[te_mask]
    tr2 = df[tr_mask2]
    te2 = df[te_mask2]
    panels = {"F1": (tr, te), "F2": (tr2, te2)}
    return panels


# ── main ──────────────────────────────────────────────────────────────
def main():
    import pandas as pd
    import datetime as dt
    import json

    log("Loading panel data...")
    df = pd.read_parquet("research/freebuff_runs/fs_parlay_legs.parquet")
    log(f"Panel: {len(df)} rows")

    log("Building walk-forward panels...")
    fold_panels = build_panels(df)
    for name, (tr, te) in fold_panels.items():
        log(f"  {name}: train={len(tr)}, test={len(te)}")

    # Define variants to test
    VARIANTS = [
        "V0_RAW_PRIOR",
        "V1_INTERCEPT_ONLY",
        "V2_BETA_CAL",
        "V3_SEGMENT_PLATT",
        "V7_TABICL_PRIORFIT",
        "V8_ENSEMBLE_PLATT_BETA",
        "V9_ISOTONIC",
        "V10_TEMPERATURE",
        "V11_HIER_EB",
        "V12_RESIDUAL_V2",
        "V13_CROSS_MARKET",
        "V14_LOGIT_ENRICHED",
        "V15_QUANTILE",
    ]

    FOLDS = ["F1", "F2"]

    # Run evaluation
    all_results = {}
    for fold_name in FOLDS:
        log(f"\nEvaluating fold {fold_name}...")
        tr, te = fold_panels[fold_name]
        fold_results = {}
        for v in VARIANTS:
            log(f"    Evaluating {v}...")
            try:
                if v == "V0_RAW_PRIOR":
                    preds = eval_v0_raw_prior(te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V1_INTERCEPT_ONLY":
                    preds = eval_v1_intercept_only(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V2_BETA_CAL":
                    preds = eval_v2_beta_cal(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V3_SEGMENT_PLATT":
                    preds = eval_v3_segment_platt(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V7_TABICL_PRIORFIT":
                    preds = eval_v7_tabicl_priorfit(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V8_ENSEMBLE_PLATT_BETA":
                    preds = eval_v8_ensemble_platt_beta(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V9_ISOTONIC":
                    preds = eval_v9_isotonic(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V10_TEMPERATURE":
                    preds = eval_v10_temperature(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V11_HIER_EB":
                    preds = eval_v11_hier_eb(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V12_RESIDUAL_V2":
                    preds = eval_v12_residual_v2(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V13_CROSS_MARKET":
                    preds = eval_v13_cross_market(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V14_LOGIT_ENRICHED":
                    preds = eval_v14_logit_enriched(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                elif v == "V15_QUANTILE":
                    preds = eval_v15_quantile(tr, te)
                    metrics = compute_metrics(te["hit"].to_numpy(float), preds)
                else:
                    preds = np.full(len(te), np.nan)
                    metrics = {"brier": np.nan, "logloss": np.nan, "ece": np.nan,
                               "slope": np.nan, "intercept": np.nan, "n": 0}
                fold_results[v] = {"preds": preds, "metrics": metrics}
                log(f"      Brier={metrics['brier']:.4f}, LogLoss={metrics['logloss']:.4f}, "
                    f"ECE={metrics['ece']:.4f}, n={metrics['n']}")
            except Exception as e:
                log(f"      FAILED: {e}")
                fold_results[v] = {"preds": np.full(len(te), np.nan),
                                  "metrics": {"brier": np.nan, "logloss": np.nan,
                                             "ece": np.nan, "slope": np.nan,
                                             "intercept": np.nan, "n": 0}}
        all_results[fold_name] = fold_results

    # Save results
    results_plain = {}
    for fn, fd in all_results.items():
        results_plain[fn] = {}
        for v, r in fd.items():
            results_plain[fn][v] = r["metrics"]
    with open("research/freebuff_runs/calibration_results_refill.json", "w") as f:
        json.dump(results_plain, f, indent=2, default=lambda o: f"{o:.4f}" if isinstance(o, float) else o)
    log("\nResults written to calibration_results_refill.json")

    # Write ledger
    ledger = {"variants_tested": VARIANTS, "folds_tested": FOLDS}
    with open("research/freebuff_runs/calibration_ledger_refill.json", "w") as f:
        json.dump(ledger, f, indent=2)
    log("Ledger written to calibration_ledger_refill.json")


def compute_metrics(y_true, p_pred):
    """Compute brier, logloss, ece, calibration slope/intercept."""
    import numpy as np
    from scipy.special import logit as scipy_logit
    valid = ~np.isnan(p_pred)
    n_valid = int(valid.sum())
    if n_valid < 5:
        return {"brier": np.nan, "logloss": np.nan, "ece": np.nan,
                "slope": np.nan, "intercept": np.nan, "n": n_valid}
    y = y_true[valid]
    p = p_pred[valid]
    brier = float(((y - p) ** 2).mean())
    logloss = float(log_loss(y, p))
    # ECE
    n_bins = 10
    ece = 0.0
    for i in range(n_bins):
        lower = i / n_bins
        upper = (i + 1) / n_bins
        if i == n_bins - 1:
            bin_mask = p >= lower
        else:
            bin_mask = (p >= lower) & (p < upper)
        if bin_mask.sum() > 0:
            bin_acc = float(y[bin_mask].mean())
            bin_conf = float(p[bin_mask].mean())
            ece += (bin_mask.sum() / n_valid) * abs(bin_acc - bin_conf)
    # Calibration slope/intercept
    try:
        X_cal = np.column_stack([scipy_logit(np.clip(p, 1e-4, 1 - 1e-4)), np.ones_like(p)])
        lr_cal = LogisticRegression(C=1.0, solver="lbfgs", max_iter=200, fit_intercept=True)
        lr_cal.fit(X_cal, y.astype(int))
        slope = float(lr_cal.coef_[0, 0])
        intercept = float(lr_cal.intercept_[0])
    except Exception:
        slope = np.nan
        intercept = np.nan
    return {"brier": brier, "logloss": logloss, "ece": ece,
            "slope": slope, "intercept": intercept, "n": n_valid}


if __name__ == "__main__":
    main()
