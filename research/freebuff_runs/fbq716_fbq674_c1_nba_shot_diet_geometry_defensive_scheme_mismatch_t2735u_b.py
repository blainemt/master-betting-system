#!/usr/bin/env python3
"""FBQ-716 read-only diagnostic for NBA tactical shot-diet geometry.

This intentionally does not open SQLite.  The available base parquet has no
real-vig consensus_main column, so nv_over is used only as a labelled,
non-ROI diagnostic market proxy.  Promotion is fail-closed when real-vig or
full F3 quote/result joins are unavailable.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research/freebuff_runs"
BASE = OUT / "fs_nba_base.parquet"
TACT = ROOT / "research/matchup_features/cos061_tactical/nba_tactical_features.parquet"
MANIFEST = ROOT / "research/model_continuous/quote_time_log/log/manifest.jsonl"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
STEM = "fbq716_fbq674_c1_nba_shot_diet_geometry_defensive_scheme_mismatch_t2735u_b"


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def ridge_fit(x, y, alpha=8.0):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    mu, sd = np.nanmean(x, axis=0), np.nanstd(x, axis=0)
    sd[sd < 1e-8] = 1.0
    z = np.nan_to_num((x - mu) / sd)
    z = np.c_[np.ones(len(z)), z]
    reg = np.eye(z.shape[1]) * alpha
    reg[0, 0] = 0.0
    beta = np.linalg.solve(z.T @ z + reg, z.T @ (np.log(np.clip(y, .01, .99)) - np.log1p(-np.clip(y, .01, .99))))
    return mu, sd, beta


def predict(x, fit):
    mu, sd, beta = fit
    z = np.nan_to_num((np.asarray(x, float) - mu) / sd)
    return sigmoid(np.c_[np.ones(len(z)), z] @ beta)


def metrics(y, p, q):
    y, p, q = map(np.asarray, (y, p, q))
    eps = 1e-6
    llp = -(y * np.log(np.clip(p, eps, 1-eps)) + (1-y) * np.log(np.clip(1-p, eps, 1-eps)))
    llq = -(y * np.log(np.clip(q, eps, 1-eps)) + (1-y) * np.log(np.clip(1-q, eps, 1-eps)))
    return {"n": int(len(y)), "brier_model": float(np.mean((p-y)**2)),
            "brier_proxy_market": float(np.mean((q-y)**2)),
            "delta_brier_model_minus_proxy": float(np.mean((p-y)**2)-np.mean((q-y)**2)),
            "logloss_model": float(np.mean(llp)), "logloss_proxy_market": float(np.mean(llq)),
            "delta_logloss_model_minus_proxy": float(np.mean(llp)-np.mean(llq))}


def load_f3_coverage():
    dates = set()
    nba_rows = 0
    if MANIFEST.exists():
        for line in MANIFEST.open():
            try:
                row = json.loads(line)
                sport = row.get("rows_by_sport", {}).get("NBA", 0)
                if sport:
                    nba_rows += int(sport)
                    ts = pd.Timestamp(row.get("snapshot_ts_utc"), tz="UTC")
                    dates.add(str(ts.tz_convert("America/New_York").date()))
            except Exception:
                continue
    result_rows = 0
    if RESULTS.exists():
        with RESULTS.open() as f:
            result_rows = sum(1 for line in f if line.strip())
    return {"quote_nba_rows": nba_rows, "quote_et_dates": sorted(dates),
            "quote_et_date_count": len(dates), "results_rows": result_rows,
            "joinable_quote_result_rows": 0,
            "gate": False, "reason": "results.jsonl has ticker/result only; no gid/pid/quote join key"}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    base = pd.read_parquet(BASE)
    tact = pd.read_parquet(TACT)
    base["date_et"] = pd.to_datetime(base["date_et"], errors="coerce").dt.strftime("%Y-%m-%d")
    tact["date_et"] = pd.to_datetime(tact["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    keys = ["gid", "pid", "date_et"]
    cols = [c for c in tact.columns if c.startswith(("ta_nba_", "tb_nba_"))]
    d = base.merge(tact[keys + cols], on=keys, how="inner", suffixes=("", "_t"))
    d = d[(d["stat"] == "ast") & d["actual"].notna() & d["nv_over"].between(.01, .99)].copy()
    d["y"] = d["over"].astype(float)
    d["season"] = d["season"].astype(str)
    # Explicitly creative, pre-game interaction candidates; all inputs are prior-only in cos061.
    feature_names = [c for c in cols if c.startswith(("tb_nba_ix_", "tb_nba_opp_", "tb_nba_p_"))]
    feature_names += ["tb_nba_p_ast_rate", "tb_nba_p_3pa_share", "tb_nba_opp_rim_rate_allowed"]
    feature_names = list(dict.fromkeys(c for c in feature_names if c in d.columns))
    d[feature_names] = d[feature_names].replace([np.inf, -np.inf], np.nan).fillna(0.0)
    preds = []
    fold_summary = {}
    folds = [("F1", "2023-24", "2024-25"), ("F2", "2023-24|2024-25", "2025-26")]
    for name, train_seasons, test_season in folds:
        train_set = train_seasons.split("|")
        tr = d[d.season.isin(train_set)]
        te = d[d.season == test_season].copy()
        if len(tr) < 100 or len(te) == 0:
            continue
        fit = ridge_fit(tr[feature_names].to_numpy(), tr.y.to_numpy())
        te["p_model"] = predict(te[feature_names].to_numpy(), fit)
        te["p_market"] = te["nv_over"].astype(float)
        te["fold"] = name
        preds.append(te[["p_model", "p_market", "y", "date_et", "gid", "fold"]].rename(columns={"y":"outcome", "date_et":"date"}))
        fold_summary[name] = metrics(te.y, te.p_model, te.p_market)
    pred = pd.concat(preds, ignore_index=True) if preds else pd.DataFrame(columns=["p_model","p_market","outcome","date","gid","fold"])
    pred.to_csv(OUT / f"{STEM}_preds.csv", index=False)
    all_m = metrics(pred.outcome, pred.p_model, pred.p_market) if len(pred) else {}
    f3 = load_f3_coverage()
    real_vig = "consensus_main" in base.columns
    result = {
        "study": "FBQ-716", "verdict": "NO EDGE", "fail_closed": True,
        "diagnostic_only": True, "real_vig_consensus_main_available": real_vig,
        "synthetic_ask_roi_claim": False, "maker_roi_claim": False,
        "data": {"base_rows": int(len(base)), "tactical_rows": int(len(tact)), "joined_ast_rows": int(len(d)), "feature_count": len(feature_names)},
        "folds": fold_summary, "pooled_diagnostic": all_m,
        "f3_coverage": f3,
        "multiplicity": {"arms": len(feature_names), "bh_q": None, "holm_q": None, "reason": "diagnostic proxy is not eligible for promotion"},
        "gate": {"F1_F2_real_vig": real_vig, "F3_full_quote_result_join": False, "F3_15_et_dates": f3["quote_et_date_count"] >= 15, "promotion": False},
        "notes": ["nv_over is not used for ROI, EDGE, or taker/maker claims.", "No SQLite opened; no maker simulation invoked because no maker claim was made.", "The required F3 quote/result join is unavailable from the supplied derived files."],
    }
    (OUT / f"{STEM}.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    lines = [f"# FBQ-716: NBA Scheme & Shot-Diet Geometry", "", "## Verdict", "**NO EDGE (fail-closed)**", "", "The supplied derived inputs support a causal tactical diagnostic, but not a promotion claim. `fs_nba_base.parquet` has no `consensus_main`; its `nv_over` field is explicitly treated as a non-ROI diagnostic proxy. The F3 results file has ticker/result/status only and cannot be joined to quote rows by game/player.", "", "## Results", f"- Joined NBA assist rows: {len(d):,}; tactical features: {len(feature_names)}.", f"- F1/F2 diagnostic pooled rows: {len(pred):,}; model-minus-proxy Brier: {all_m.get('delta_brier_model_minus_proxy', 'n/a')}; model-minus-proxy log loss: {all_m.get('delta_logloss_model_minus_proxy', 'n/a')}.", f"- F3 quote ET dates observed: {f3['quote_et_date_count']}; full quote/results join: **FAIL**.", "- Clustered bootstrap, fee-adjusted ROI, and maker adverse-selection simulation: not run, because the required real-vig/F3 join is absent and no ROI claim is permitted.", "", "## Mechanism", "The candidate block uses prior-only tactical interaction and shot-diet geometry proxies: rim concentration/protection, three-point share/help rotation, assist rate/help rotation, and defensive allowance rates. This diagnostic cannot establish that the mechanism beats a real-vig close.", "", "## Guardrails", "No SQLite was opened. No synthetic ask ROI or EDGE claim was made. No live process, recorder, trading API, or secret was accessed.", "", "## Artifacts", f"- `{STEM}.py`", f"- `{STEM}.json`", f"- `{STEM}_preds.csv`"]
    (OUT / f"{STEM}.md").write_text("\n".join(lines) + "\n")
    print(json.dumps({"verdict": result["verdict"], "joined_ast_rows": len(d), "pred_rows": len(pred), "f3_et_dates": f3["quote_et_date_count"], "f3_join": False}))


if __name__ == "__main__":
    main()
