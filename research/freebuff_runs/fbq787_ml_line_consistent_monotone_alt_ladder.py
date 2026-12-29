"""FBQ-787 reproducibility pass for Agent37.

Reads only the already-derived hist_panel.parquet and f3_panel.parquet.  All
fit, prediction, bootstrap, and selection work runs in the Agent37 sandbox.
Outputs are confined to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression

SEED = 787
B = 500
BASE = ["u_mkt", "line_frac", "alt_frac", "range_rel", "n_rungs",
        "ladder_curvature", "curv_usable", "is_alt", "main_u", "u_delta"]
CANDIDATES = {
    "cand_cross_book_disp": "cross-book dispersion (market microstructure)",
    "cand_box_role_shock": "lagged role/opportunity shock (box/PBP microstructure)",
}
MODELS = ["U_GBDT", "M_GBDT", "M_OFFSET", "M_CROSSBOOK", "M_BOXSHOCK"]


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -20, 20)
    return 1 / (1 + np.exp(-x))


def pava(frame, pcol, key="ladder_id"):
    out = np.asarray(frame[pcol], dtype=float).copy()
    for _, idx in frame.groupby(key, sort=False).groups.items():
        idx = np.asarray(list(idx), dtype=int)
        if len(idx) < 2:
            continue
        order = np.argsort(frame.loc[idx, "line"].to_numpy(dtype=float), kind="mergesort")
        ids = idx[order]
        fit = IsotonicRegression(increasing=False, out_of_bounds="clip").fit_transform(
            np.arange(len(ids), dtype=float), out[ids]
        )
        out[ids] = fit
    return np.clip(out, 1e-6, 1 - 1e-6)


def model_features(frame, candidate=None):
    cols = [c for c in BASE if c in frame.columns]
    if candidate and candidate in frame.columns:
        cols.append(candidate)
    x = frame[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    return x, cols


def constraints(cols):
    # Target is over/YES. Probability increases with market probability and
    # decreases with the line rung; the offset model is separately anchored.
    sign = {"u_mkt": 1, "main_u": 1, "line_frac": -1, "alt_frac": -1,
            "u_delta": -1}
    return [sign.get(c, 0) for c in cols]


def fit_predict(train, test, variant):
    candidate = None
    if variant == "M_CROSSBOOK":
        candidate = "cand_cross_book_disp"
    elif variant == "M_BOXSHOCK":
        candidate = "cand_box_role_shock"
    tx, cols = model_features(train, candidate)
    vx, _ = model_features(test, candidate)
    if candidate and (candidate not in cols or candidate not in vx.columns or
                      tx[candidate].notna().sum() < 50):
        return None
    constrained = variant != "U_GBDT"
    model = HistGradientBoostingClassifier(
        max_iter=160, learning_rate=0.06, max_leaf_nodes=15,
        min_samples_leaf=30, l2_regularization=3.0,
        monotonic_cst=constraints(cols) if constrained else None,
        early_stopping=False, random_state=SEED,
    )
    model.fit(tx, train["y"].astype(int).to_numpy())
    p = model.predict_proba(vx)[:, 1]
    if variant == "M_OFFSET":
        p = sigmoid(logit(test["p_market"].to_numpy()) +
                    0.5 * (logit(p) - logit(test["p_market"].to_numpy())))
    if variant != "U_GBDT":
        tmp = test[["ladder_id", "line"]].copy().reset_index(drop=True)
        tmp["p"] = p
        p = pava(tmp, "p")
    return np.clip(p, 1e-6, 1 - 1e-6)


def scores(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p-y)**2)), float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))


def cluster_boot(diff, cluster, seed):
    d = np.asarray(diff, dtype=float)
    c = pd.Series(cluster).fillna("NA").astype(str).to_numpy()
    names, codes = np.unique(c, return_inverse=True)
    sums = np.bincount(codes, weights=d, minlength=len(names))
    sizes = np.bincount(codes, minlength=len(names)).astype(float)
    rng = np.random.default_rng(seed)
    values = np.empty(B, dtype=float)
    for b in range(B):
        draw = rng.integers(0, len(names), size=len(names))
        counts = np.bincount(draw, minlength=len(names))
        den = np.dot(counts, sizes)
        values[b] = np.dot(counts, sums) / den if den else 0.0
    lo, hi = np.quantile(values, [0.025, 0.975])
    p_two = min(1.0, 2 * min((np.sum(values <= 0)+1)/(B+1), (np.sum(values >= 0)+1)/(B+1)))
    return float(lo), float(hi), float(p_two)


def cluster_boot_ratio(pnl, stake, cluster, seed):
    pnl = np.asarray(pnl, dtype=float)
    stake = np.asarray(stake, dtype=float)
    c = pd.Series(cluster).fillna("NA").astype(str).to_numpy()
    names, codes = np.unique(c, return_inverse=True)
    psum = np.bincount(codes, weights=pnl, minlength=len(names))
    ssum = np.bincount(codes, weights=stake, minlength=len(names))
    rng = np.random.default_rng(seed)
    values = np.empty(B, dtype=float)
    for b in range(B):
        draw = rng.integers(0, len(names), size=len(names))
        counts = np.bincount(draw, minlength=len(names))
        den = np.dot(counts, ssum)
        values[b] = np.dot(counts, psum) / den if den else 0.0
    lo, hi = np.quantile(values, [0.025, 0.975])
    p_positive = float((np.sum(values <= 0) + 1) / (B + 1))
    return float(lo), float(hi), p_positive


def bh_holm(rows, pkey, qkey, hkey):
    valid = [i for i, r in enumerate(rows) if r.get(pkey) is not None and np.isfinite(r[pkey])]
    if not valid:
        return
    ps = np.asarray([rows[i][pkey] for i in valid], dtype=float)
    order = np.argsort(ps)
    q = np.empty(len(ps), dtype=float)
    q[order] = np.minimum.accumulate((ps[order] * len(ps) / (np.arange(len(ps))+1))[::-1])[::-1]
    # Holm adjusted p-values, monotone over sorted raw p-values.
    h_sorted = np.maximum.accumulate((len(ps)-np.arange(len(ps))) * ps[order])
    h = np.empty(len(ps), dtype=float)
    h[order] = np.minimum(h_sorted, 1.0)
    for j, i in enumerate(valid):
        rows[i][qkey] = float(min(1.0, q[j]))
        rows[i][hkey] = float(h[j])


def prepare_hist(path):
    d = pd.read_parquet(path)
    d = d[d["n_rungs"].astype(float) >= 2].copy()
    d["p_market"] = pd.to_numeric(d["fair"], errors="coerce")
    d["ask"] = pd.to_numeric(d["raw_over"], errors="coerce")
    d["y"] = pd.to_numeric(d["y"], errors="coerce")
    d["date"] = pd.to_datetime(d["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    d["gid"] = d["gid"].astype(str)
    d = d[d.p_market.between(0.001, 0.999) & d.y.isin([0, 1]) & d.date.notna()]
    return d


def prepare_f3(path):
    d = pd.read_parquet(path)
    d = d[d["n_rungs"].astype(float) >= 2].copy()
    d["p_market"] = pd.to_numeric(d["mid_calc"], errors="coerce")
    d["ask"] = pd.to_numeric(d["ask_real"], errors="coerce")
    d["y"] = pd.to_numeric(d["y"], errors="coerce")
    # Convert the UTC quote timestamp to the ET slate date before date clustering.
    d["slate_date"] = (pd.to_datetime(d["snapshot_ts_utc"], utc=True, errors="coerce")
                       .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d"))
    d["date"] = d["slate_date"]
    d["gid"] = d["event_ticker"].astype(str)
    d["kalshi_mid"] = d["p_market"]
    d = d[d.p_market.between(0.005, 0.995) & d.ask.between(0.005, 0.995) &
          d.y.isin([0, 1]) & d.date.notna()]
    return d


def emit_predictions(d, fold, family, train, models, rows, required_seasons):
    test = d[d.family == family].copy().reset_index(drop=True)
    tr = train[train.family == family].copy()
    observed_seasons = set(tr.season.astype(str).unique()) if "season" in tr.columns else set()
    missing_seasons = sorted(set(required_seasons) - observed_seasons)
    if missing_seasons:
        rows.append({"fold": fold, "family": family, "status": "INCONCLUSIVE",
                     "reason": "required prior season absent", "missing_train_seasons": missing_seasons})
        return
    if fold == "F3" and test.date.nunique() < 15:
        rows.append({"fold": fold, "family": family, "status": "INCONCLUSIVE",
                     "reason": "F3 family coverage below 15 ET dates",
                     "test_rows": int(len(test)), "test_dates_et": int(test.date.nunique())})
        return
    if len(test) == 0 or len(tr) < 100 or tr.y.nunique() < 2:
        rows.append({"fold": fold, "family": family, "status": "INCONCLUSIVE",
                     "reason": "insufficient train/test rows or one-class train"})
        return
    overlap = set(tr.gid.astype(str)) & set(test.gid.astype(str))
    if overlap:
        raise RuntimeError(f"gid overlap in {fold}/{family}: {len(overlap)}")
    for model_name in MODELS:
        p = fit_predict(tr, test, model_name)
        if p is None:
            continue
        part = test.copy()
        part["p_model"] = p
        part["model"] = model_name
        part["fold"] = fold
        part["p_b1"] = part["p_market"] if fold in ("F1", "F2") else np.nan
        part["kalshi_mid"] = part["p_market"] if fold == "F3" else np.nan
        part["ask"] = part["ask"].astype(float)
        part["outcome"] = part["y"].astype(int)
        keep = [c for c in ["p_model", "p_market", "p_b1", "kalshi_mid", "ask", "outcome",
                            "date", "gid", "fold", "model", "family", "ladder_id", "line",
                            "ticker", "sport_name"] if c in part.columns]
        models.append(part[keep])
        y = part.outcome.to_numpy(dtype=float)
        bm, bl = scores(part.p_model, y)
        rm, rl = scores(part.p_market, y)
        for metric, model_score, base_score in (("brier", bm, rm), ("logloss", bl, rl)):
            diff = (part.p_market.to_numpy()-y)**2 - (part.p_model.to_numpy()-y)**2 if metric == "brier" else (
                -(y*np.log(np.clip(part.p_market.to_numpy(),1e-9,1-1e-9))+
                  (1-y)*np.log(np.clip(1-part.p_market.to_numpy(),1e-9,1-1e-9))) +
                y*np.log(np.clip(part.p_model.to_numpy(),1e-9,1-1e-9)) +
                (1-y)*np.log(np.clip(1-part.p_model.to_numpy(),1e-9,1-1e-9)))
            # Improvement is baseline loss minus model loss.
            if metric == "brier":
                diff = (part.p_market.to_numpy()-y)**2 - (part.p_model.to_numpy()-y)**2
            ci_game = cluster_boot(diff, part.gid, SEED + len(rows))
            ci_date = cluster_boot(diff, part.date, SEED + 10000 + len(rows))
            rows.append({"fold": fold, "family": family, "model": model_name, "metric": metric,
                         "n": int(len(part)), "n_gids": int(part.gid.nunique()),
                         "n_dates_et": int(part.date.nunique()),
                         "model_score": model_score, "baseline_score": base_score,
                         "improvement": float(base_score-model_score),
                         "ci_game_low": ci_game[0], "ci_game_high": ci_game[1], "p_game": ci_game[2],
                         "ci_date_low": ci_date[0], "ci_date_high": ci_date[1], "p_date": ci_date[2],
                         "p_formal": max(ci_game[2], ci_date[2])})


def roi_metrics(preds):
    out = []
    if preds.empty or "kalshi_mid" not in preds:
        return out
    f = preds[preds.fold.eq("F3")].copy()
    f = f[f.ask.between(0.35, 0.70) & ((f.ask-f.kalshi_mid) <= 0.05)]
    for (family, model), g in f.groupby(["family", "model"]):
        chosen = g[g.p_model >= g.ask + 0.01].copy()
        if chosen.empty:
            continue
        p = chosen.ask.to_numpy(dtype=float)
        fee = np.ceil(7*p*(1-p))/100.0
        pnl = chosen.outcome.to_numpy(dtype=float) - p - fee
        stake = p
        roi = float(pnl.sum()/stake.sum())
        low_g = cluster_boot_ratio(pnl, stake, chosen.gid, SEED+231)
        low_d = cluster_boot_ratio(pnl, stake, chosen.date, SEED+232)
        out.append({"fold":"F3", "family":family, "model":model, "rule":"p>=ask+0.01; ask 0.35-0.70; spread<=0.05",
                    "n_bets":int(len(chosen)), "hits":int(chosen.outcome.sum()),
                    "stake_usd":float(stake.sum()), "pnl_usd":float(pnl.sum()), "roi":roi,
                    "game_roi_ci_low":low_g[0], "game_roi_ci_high":low_g[1],
                    "date_roi_ci_low":low_d[0], "date_roi_ci_high":low_d[1],
                    "p_game":low_g[2], "p_date":low_d[2]})
    return out


def main():
    src = Path(os.environ["AGENT37_INPUT_DIR"]) / "fbq787_work"
    outdir = Path(os.environ["AGENT37_OUTPUT_DIR"])
    outdir.mkdir(parents=True, exist_ok=True)
    hist = prepare_hist(src / "hist_panel.parquet")
    f3 = prepare_f3(src / "f3_panel.parquet")
    coverage = {
        "hist_rows": int(len(hist)),
        "hist_by_season": {str(k): int(v) for k,v in hist.groupby("season").size().items()},
        "f3_rows": int(len(f3)), "f3_et_dates": int(f3.date.nunique()),
        "f3_gate_15_dates_23k_legs": bool(len(f3)>=23000 and f3.date.nunique()>=15),
        "f3_joined_results": True,
        "utc_to_et_conversion": "snapshot_ts_utc -> America/New_York date before date clustering",
        "hist_families": sorted(hist.family.dropna().unique().tolist()),
        "f3_families": sorted(f3.family.dropna().unique().tolist()),
        "excluded_nov_28_29": "already removed by hist_panel builder; confirmed in its source code",
    }
    pred_parts, metric_rows = [], []
    folds = [("F1", ["2023-24"], "2024-25"),
             ("F2", ["2023-24", "2024-25"], "2025-26")]
    for fold, train_seasons, test_season in folds:
        for family in sorted(hist.family.dropna().unique()):
            tr = hist[hist.season.astype(str).isin(train_seasons)]
            te = hist[(hist.season.astype(str) == test_season) & (hist.family == family)]
            emit_predictions(te, fold, family, tr, pred_parts, metric_rows, train_seasons)
    # Frozen prior-season fit: F3 only for families with an actual 2025-26 train panel.
    tr_f3 = hist[hist.season.astype(str).eq("2025-26")]
    for family in sorted(set(f3.family.dropna()) & set(tr_f3.family.dropna())):
        te = f3[f3.family == family]
        emit_predictions(te, "F3", family, tr_f3, pred_parts, metric_rows, ["2025-26"])

    preds = pd.concat(pred_parts, ignore_index=True) if pred_parts else pd.DataFrame()
    prob_rows = [r for r in metric_rows if r.get("metric") in ("brier", "logloss")]
    bh_holm(prob_rows, "p_formal", "bh_q", "holm_p")
    for r in metric_rows:
        if r.get("metric") in ("brier", "logloss"):
            r["passes_ci_both"] = bool(r["ci_game_low"] > 0 and r["ci_date_low"] > 0)
            r["passes_multiplicity"] = bool(r.get("bh_q", 1) <= 0.05 and r.get("holm_p", 1) <= 0.05)
            r["passes_score_gate"] = r["passes_ci_both"] and r["passes_multiplicity"]
    roi_rows = roi_metrics(preds)
    for r in roi_rows:
        r["p_formal"] = max(r["p_game"], r["p_date"])
    bh_holm(roi_rows, "p_formal", "bh_q", "holm_p")
    for r in roi_rows:
        r["passes_roi_gate"] = bool(r["n_bets"] >= 50 and r["roi"] > 0 and
                                    r["game_roi_ci_low"] > 0 and r["date_roi_ci_low"] > 0 and
                                    r.get("bh_q", 1) <= 0.05 and r.get("holm_p", 1) <= 0.05)
    if not preds.empty:
        preds.to_csv(outdir / "fbq787_rebuilt_oos_predictions.csv", index=False)
    summary = {
        "study": "FBQ-787 Agent37 reproducibility pass",
        "coverage": coverage,
        "models": MODELS,
        "base_features": BASE,
        "candidate_features_walk_forward": CANDIDATES,
        "method": "HistGradientBoosting; monotone constraints and per-ladder decreasing isotonic projection; M_OFFSET uses half-weighted market-logit residual; F3 frozen 2025-26 fit.",
        "bootstrap_replicates": B,
        "formal_tests": int(len(prob_rows)),
        "score_rows": metric_rows,
        "roi_rows": roi_rows,
        "prediction_rows": int(len(preds)),
        "prediction_columns": list(preds.columns) if not preds.empty else [],
        "translated_main_fair_used": False,
        "maker_roi_claim": False,
        "maker_simulator_required": False,
        "verdict": "NO EDGE" if not any(r.get("passes_score_gate") for r in prob_rows) and not any(r.get("passes_roi_gate") for r in roi_rows) else "REQUIRES_DUAL_BASELINE_REVIEW",
        "note": "Score rows use baseline market probability (historical real-vig fair or F3 Kalshi mid). Candidate feature rows are OOS only; statistical pass requires both cluster CIs and BH+Holm. EDGE is not inferred from synthetic fair==ask rows.",
    }
    (outdir / "fbq787_rebuilt_metrics.json").write_text(json.dumps(summary, indent=2, allow_nan=False))
    print(json.dumps({"coverage": coverage, "prediction_rows": int(len(preds)),
                      "formal_tests": int(len(prob_rows)), "roi_cells": len(roi_rows),
                      "score_passes": sum(bool(r.get("passes_score_gate")) for r in prob_rows),
                      "roi_passes": sum(bool(r.get("passes_roi_gate")) for r in roi_rows),
                      "verdict": summary["verdict"]}, separators=(",", ":")))


if __name__ == "__main__":
    main()
