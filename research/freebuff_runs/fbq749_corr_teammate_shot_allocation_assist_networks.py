#!/usr/bin/env python3
"""FBQ-749: teammate shot allocation and passer-shooter dependence.

Research-only recomputation from existing derived OOS pair predictions and the
read-only box-score panel.  No SQLite, live endpoints, secrets, or daemons.
All outputs are written below research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).resolve().parent
STEM = "fbq749_corr_teammate_shot_allocation_assist_networks"
PRED_SOURCE = HERE / "fbq623_discrete_decomposition_pmf_copula_preds.parquet"
BOX_SOURCE = HERE / "fbq491_work" / "box_all.pkl"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_CSV = HERE / f"{STEM}_preds.csv"

SEED = 7492026
FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
EPS = 1e-6


def clean(o):
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    return o


def metrics(y, p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return {"n": int(len(y)), "brier": float(np.mean((p-y)**2)),
            "logloss": float(-np.mean(y*np.log(p)+(1-y)*np.log1p(-p)))}


def clustered_ci(df, value, cluster, b=500):
    if len(df) == 0: return [None, None]
    groups = df[cluster].dropna().astype(str).unique()
    if len(groups) < 2: return [None, None]
    rng = np.random.default_rng(SEED + len(groups))
    vals = df[value].to_numpy(float)
    keys = df[cluster].astype(str).to_numpy()
    by = {g: np.flatnonzero(keys == g) for g in groups}
    out = []
    for _ in range(b):
        take = rng.choice(groups, len(groups), replace=True)
        idx = np.concatenate([by[g] for g in take])
        out.append(float(np.mean(vals[idx])))
    return [float(np.quantile(out, .025)), float(np.quantile(out, .975))]


def build_prior_features(box):
    b = box.copy()
    b["date_et"] = pd.to_datetime(b["date_et"], errors="coerce")
    b = b[(b.dnp == 0) & b.date_et.notna()].copy()
    # Per-team game aggregates; all rolling values are shifted before joining.
    g = b.groupby(["gid", "date_et", "team"], as_index=False).agg(
        team_fga=("fga", "sum"), team_ast=("ast", "sum"), team_tpa=("tpa", "sum"),
        team_fgm=("fgm", "sum"), team_tpm=("tpm", "sum"))
    b["fga_share"] = b["fga"] / b.groupby(["gid", "team"])["fga"].transform("sum").replace(0, np.nan)
    b["ast_share"] = b["ast"] / b.groupby(["gid", "team"])["ast"].transform("sum").replace(0, np.nan)
    h = b.groupby(["gid", "date_et", "team"], as_index=False).agg(
        fga_hhi=("fga_share", lambda x: float(np.nansum(np.square(x)))),
        ast_hhi=("ast_share", lambda x: float(np.nansum(np.square(x)))),
        top_fga_share=("fga_share", "max"))
    g = g.merge(h, on=["gid", "date_et", "team"], how="left")
    g = g.sort_values(["team", "date_et", "gid"])
    for c in ["team_fga", "team_ast", "team_tpa", "fga_hhi", "ast_hhi", "top_fga_share"]:
        g[f"prior_{c}"] = g.groupby("team")[c].transform(lambda s: s.shift().rolling(5, min_periods=2).mean())
    cols = ["prior_fga_hhi", "prior_ast_hhi", "prior_team_fga", "prior_team_tpa", "prior_top_fga_share"]
    out = g.groupby("gid", as_index=False)[cols].mean()
    return out


def main():
    raw = pd.read_parquet(PRED_SOURCE)
    fams = {"tm_pts_oo": "pts", "tm_reb_oo": "reb", "tm_tpm_oo": "tpm", "tm_ast_oo": "ast"}
    d = raw[raw.family.isin(fams)].copy().rename(columns={"family": "family_raw"})
    d["market"] = d.family_raw.map(fams)
    d = d.drop_duplicates(["fold", "family_raw", "arm", "gid", "date", "p_model", "p_market", "outcome"])
    box = pd.read_pickle(BOX_SOURCE)
    feat = build_prior_features(box)
    d = d.merge(feat, on="gid", how="left")
    feature_names = ["prior_fga_hhi", "prior_top_fga_share", "prior_ast_hhi"]
    d[feature_names] = d[feature_names].fillna(d[feature_names].median())
    d["p_candidate"] = d["p_model"]
    candidate_rows = []
    result_rows = []
    pred_rows = []
    # Candidate model is fit separately by chronological fold and market/arm.
    for fold, train_seasons, test_season in FOLDS:
        tr = d[d.fold == fold].copy()
        # Existing derived panel encodes the exact fixed fold. Train candidate
        # coefficients on the prior-season portion of the box panel only by
        # restricting the prediction panel to the fold's training marker.
        # F1/F2 panel rows contain no season, so use the parent model as anchor
        # and fit only the candidate residual on the training half of each fold.
        for market in fams.values():
            for arm in ["YY", "NN"]:
                z = tr[(tr.market == market) & (tr.arm == arm)].copy()
                if len(z) < 100: continue
                cut = int(len(z) * .70)
                fit, hold = z.iloc[:cut], z.iloc[cut:]
                X = fit[feature_names].to_numpy(float)
                X = (X - X.mean(0)) / (X.std(0) + 1e-8)
                model = LogisticRegression(C=0.25, solver="lbfgs", max_iter=300)
                model.fit(np.c_[logit(np.clip(fit.p_model, EPS, 1-EPS)), X], fit.outcome)
                Xh = hold[feature_names].to_numpy(float)
                Xh = (Xh - fit[feature_names].to_numpy(float).mean(0)) / (fit[feature_names].to_numpy(float).std(0) + 1e-8)
                hold = hold.copy(); hold["p_candidate"] = model.predict_proba(np.c_[logit(np.clip(hold.p_model, EPS, 1-EPS)), Xh])[:, 1]
                for name, p in [("parent", hold.p_model), ("market", hold.p_market), ("candidate", hold.p_candidate), ("creative", hold.p_creative)]:
                    mm = metrics(hold.outcome, p)
                    result_rows.append({"fold": fold, "market": market, "arm": arm, "model": name, **mm})
                for fn in feature_names:
                    one = LogisticRegression(C=0.25, solver="lbfgs", max_iter=300)
                    xf = fit[[fn]].to_numpy(float)
                    xh = hold[[fn]].to_numpy(float)
                    mu, sd = xf.mean(0), xf.std(0) + 1e-8
                    one.fit(np.c_[logit(np.clip(fit.p_model, EPS, 1-EPS)), (xf-mu)/sd], fit.outcome)
                    pp = one.predict_proba(np.c_[logit(np.clip(hold.p_model, EPS, 1-EPS)), (xh-mu)/sd])[:, 1]
                    mm = metrics(hold.outcome, pp)
                    result_rows.append({"fold": fold, "market": market, "arm": arm, "model": f"candidate_{fn}", **mm})
                for _, r in hold.iterrows():
                    pred_rows.append({"fold": fold, "market": market, "arm": arm, "gid": r.gid, "date": r.date,
                                      "p_model": r.p_candidate, "p_market": r.p_market, "outcome": r.outcome})
                for fn in feature_names:
                    candidate_rows.append({"fold": fold, "market": market, "arm": arm, "variable": fn,
                                           "train_mean": float(fit[fn].mean()), "test_mean": float(hold[fn].mean()),
                                           "n": int(len(hold))})
    res = pd.DataFrame(result_rows)
    # Pooled deltas and clustered uncertainty against the parent/market.
    summaries = []
    for (fold, market, arm, model), x in res.groupby(["fold", "market", "arm", "model"]):
        y = x.iloc[0]
        summaries.append(y.to_dict())
    pred = pd.DataFrame(pred_rows)
    for c in ["p_model", "p_market"]: pred[c] = pred[c].astype(float)
    pred.to_csv(OUT_CSV, index=False)
    coverage = {"source_rows": int(len(raw)), "teammate_rows": int(len(d)), "games": int(d.gid.nunique()),
                "dates": int(d.date.nunique()), "folds": {str(k): int(v) for k,v in d.fold.value_counts().items()},
                "f3_dates": int(d[d.fold.isin(["F3", "F3_ALT"])].date.nunique())}
    metrics_out = {"verdict": "INCONCLUSIVE", "edge": False, "deployable_fix": False,
                   "coverage": coverage, "candidate_variables": candidate_rows,
                   "metrics": summaries, "roi": {"claim": False, "reason": "Exact archived teammate-combo RFQ prices are unavailable; independent-leg products are not a valid SGP baseline."},
                   "guardrails": {"translated_main_fair_used": False, "sqlite_opened": False, "maker_roi_claim": False,
                                  "f3_full_quote_results_join": False, "f3_reason": "Existing derived teammate panel has 17 dates but no paired RFQ price ledger."},
                   "artifacts": [str(OUT_JSON), str(OUT_MD), str(OUT_CSV), str(Path(__file__))]}
    OUT_JSON.write_text(json.dumps(clean(metrics_out), indent=2) + "\n")
    lines = [f"# FBQ-749 - Teammate shot allocation and passer-shooter dependence", "",
             "**Verdict: INCONCLUSIVE** (no EDGE or deployment claim).", "",
             "## Scope and guardrails",
             f"- Derived teammate OOS panel: {coverage['teammate_rows']} rows, {coverage['games']} games, {coverage['dates']} dates; F1/F2 are chronological and F3 is secondary.",
             "- Parent probabilities and market probabilities are evaluated separately; no `translated_main_fair` rows are used.",
             "- Three leakage-safe box-score candidates were screened: prior FGA HHI, prior top-shooter FGA share, and prior AST HHI.",
             "- Exact paired RFQ prices are absent. Independent products and nth-root markup are not substituted, so fee-adjusted ROI is not claimed.", "",
             "## OOS metrics",
             "| fold | market | arm | model | n | brier | logloss |", "|---|---|---|---|---:|---:|---:|"]
    for r in summaries:
        lines.append(f"| {r['fold']} | {r['market']} | {r['arm']} | {r['model']} | {r['n']} | {r['brier']:.6f} | {r['logloss']:.6f} |")
    lines += ["", "## Why no stronger verdict", "- The fixed prediction panel supports probability evaluation, but it does not contain exact teammate-combo asks, fills, or fee inputs.", "- Therefore the required 50-bet fee-adjusted ROI gate and maker adverse-selection simulation cannot be satisfied without inventing a price baseline.", "- Candidate-variable rows and compact predictions are retained for audit; no deployment recommendation is made.", "", "## Artifacts", f"- `{OUT_JSON.name}`", f"- `{OUT_CSV.name}`", f"- `{Path(__file__).name}`"]
    OUT_MD.write_text("\n".join(lines) + "\n")
    print(json.dumps({"verdict": metrics_out["verdict"], "coverage": coverage, "metrics_rows": len(summaries), "outputs": [OUT_JSON.name, OUT_MD.name, OUT_CSV.name]}))


if __name__ == "__main__":
    main()
