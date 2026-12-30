#!/usr/bin/env python3
"""Stage 1: Strictly walk-forward pre-holdout baseline scoreboard across all 6 sports x main markets."""
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

DATA_DIR = Path("/workspace/master-betting/research/main_line_75/datasets")
OUT_DIR = Path("/workspace/master-betting/research/main_line_75")
LEDGER = OUT_DIR / "multiple_testing_ledger_gb209.jsonl"
COVERAGES = [1.00, 0.50, 0.35, 0.20, 0.10, 0.05]

SPORTS = {
    "nba": "nba_games_pit.parquet",
    "nfl": "nfl_games_pit.parquet",
    "nhl": "nhl_games_pit.parquet",
    "ncaab": "ncaab_games_pit.parquet",
    "ncaaf": "ncaaf_games_pit.parquet",
    "mlb": "mlb_games_pit.parquet",
}

MARKETS = [
    ("spread", "y_spread_home", "p_mkt_spread_home"),
    ("total", "y_total_over", "p_mkt_total_over"),
    ("moneyline", "y_ml_home", "p_mkt_ml_home"),
]

DROP_PREFIXES = ("y_", "actual_", "home_score", "away_score", "game_id", "game_date", "home_team", "away_team", "home_qb_id", "away_qb_id", "referee")


def wilson_ci(k, n, z=1.959963984540054):
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def eval_coverage(y_true, p_pred, seasons, cov):
    y = np.asarray(y_true, dtype=np.float64)
    p = np.asarray(p_pred, dtype=np.float64)
    s = np.asarray(seasons)
    conf = np.abs(p - 0.5)
    pred = (p >= 0.5).astype(np.float64)
    hit = (pred == y).astype(np.float64)

    n = len(y)
    k_sel = max(1, int(round(n * cov)))
    idx = np.argsort(-conf, kind="mergesort")[:k_sel]
    sel_hit = hit[idx]
    acc = float(sel_hit.mean())
    ci_lo, ci_hi = wilson_ci(int(sel_hit.sum()), len(sel_hit))

    # Season-by-season at same coverage
    per_season = {}
    for sv in sorted(np.unique(s).tolist()):
        m = s == sv
        ns = int(m.sum())
        if ns < 20:
            continue
        ks = max(1, int(round(ns * cov)))
        s_idx = np.argsort(-conf[m], kind="mergesort")[:ks]
        per_season[str(int(sv))] = {
            "n": ks,
            "acc": round(float(hit[m][s_idx].mean()), 4),
        }
    s_accs = [v["acc"] for v in per_season.values()]
    return {
        "cov": cov,
        "n": int(len(sel_hit)),
        "acc": round(acc, 4),
        "ci_lo": round(ci_lo, 4),
        "ci_hi": round(ci_hi, 4),
        "season_min": round(min(s_accs), 4) if s_accs else None,
        "season_max": round(max(s_accs), 4) if s_accs else None,
        "n_seasons": len(s_accs),
        "per_season": per_season,
    }


def get_feature_cols(df, market):
    cols = []
    for c in df.columns:
        if any(c.startswith(p) for p in DROP_PREFIXES) or c in ("season", "home_team_id", "away_team_id", "home_win"):
            continue
        if not pd.api.types.is_numeric_dtype(df[c]):
            continue
        if df[c].notna().mean() < 0.20:
            continue
        cols.append(c)
    return cols


def run_walk_forward_logit(df, y_col, p_mkt_col, fcols):
    sub = df[df[y_col].notna()].copy()
    seasons = sorted(sub["season"].dropna().unique().tolist())
    if len(seasons) < 2:
        return None
    # Use last min(4, len-1) seasons as walk-forward OOS test seasons (strictly prior seasons for training)
    test_seasons = seasons[1:] if len(seasons) <= 5 else seasons[-4:]
    oos_y, oos_p_mkt, oos_p_lr, oos_s = [], [], [], []

    for ts in test_seasons:
        tr = sub[sub["season"] < ts]
        te = sub[sub["season"] == ts]
        if len(tr) < 100 or len(te) < 30:
            continue
        X_tr = tr[fcols].to_numpy(dtype=np.float64)
        y_tr = tr[y_col].to_numpy(dtype=np.float64)
        X_te = te[fcols].to_numpy(dtype=np.float64)
        y_te = te[y_col].to_numpy(dtype=np.float64)

        pipe = Pipeline([
            ("imp", SimpleImputer(strategy="median")),
            ("sc", StandardScaler()),
            ("lr", LogisticRegression(C=0.2, max_iter=500)),
        ])
        pipe.fit(X_tr, y_tr)
        p_lr = pipe.predict_proba(X_te)[:, 1]
        p_mk = te[p_mkt_col].to_numpy(dtype=np.float64) if p_mkt_col in te.columns else np.full(len(te), np.nan)
        # Fallback if p_mkt is NaN: 0.5
        p_mk_fill = np.where(np.isfinite(p_mk), p_mk, 0.5)

        oos_y.append(y_te)
        oos_p_mkt.append(p_mk_fill)
        oos_p_lr.append(p_lr)
        oos_s.append(np.full(len(te), ts))

    if not oos_y:
        return None
    return (
        np.concatenate(oos_y),
        np.concatenate(oos_p_mkt),
        np.concatenate(oos_p_lr),
        np.concatenate(oos_s),
    )


def main():
    results = []
    ledger_rows = []
    now_iso = datetime.now(timezone.utc).isoformat()

    for sport, fname in SPORTS.items():
        df = pd.read_parquet(DATA_DIR / fname)
        assert str(df["game_date"].max())[:10] < "2026-12-28", f"Holdout leak in {sport}"
        for market, y_col, p_mkt_col in MARKETS:
            if y_col not in df.columns or df[y_col].notna().sum() < 150:
                continue
            fcols = get_feature_cols(df, market)
            wf = run_walk_forward_logit(df, y_col, p_mkt_col, fcols)
            if wf is None:
                continue
            y, p_mkt, p_lr, seasons = wf
            has_mkt = float(np.mean(np.abs(p_mkt - 0.5) > 1e-4)) > 0.2

            row = {
                "sport": sport,
                "market": market,
                "n_oos": int(len(y)),
                "test_seasons": sorted(np.unique(seasons).astype(int).tolist()),
                "has_mkt_prob": has_mkt,
                "market_fav": {},
                "baseline_logit": {},
            }
            for cov in COVERAGES:
                ck = f"{int(round(cov*100))}%"
                if has_mkt:
                    row["market_fav"][ck] = eval_coverage(y, p_mkt, seasons, cov)
                row["baseline_logit"][ck] = eval_coverage(y, p_lr, seasons, cov)
                ledger_rows.append({
                    "ts_utc": now_iso,
                    "task": "GB-209",
                    "stage": "baseline",
                    "sport": sport,
                    "market": market,
                    "model": "baseline_logit",
                    "coverage": ck,
                    "n": row["baseline_logit"][ck]["n"],
                    "acc": row["baseline_logit"][ck]["acc"],
                    "mkt_acc": row["market_fav"][ck]["acc"] if has_mkt else None,
                    "n_seasons": row["baseline_logit"][ck]["n_seasons"],
                    "season_min": row["baseline_logit"][ck]["season_min"],
                    "season_max": row["baseline_logit"][ck]["season_max"],
                })
            results.append(row)

            # Compact print
            b = row["baseline_logit"]
            m = row["market_fav"]
            def fmt(d):
                return " | ".join(f"{k}:{d[k]['acc']*100:5.1f}%" for k in ["100%","50%","35%","20%","10%","5%"])
            print(f"{sport.upper():5s} {market:9s} (n={row['n_oos']:5d}, seasons={row['test_seasons']}):")
            if has_mkt:
                print(f"  MKT : {fmt(m)}")
            print(f"  LOG : {fmt(b)}")

    (OUT_DIR / "baseline_results.json").write_text(json.dumps(results, indent=2))
    with open(LEDGER, "a") as f:
        for r in ledger_rows:
            f.write(json.dumps(r) + "\n")
    print(f"\nSaved baseline_results.json ({len(results)} sport x market pairs) and appended {len(ledger_rows)} ledger rows.")


if __name__ == "__main__":
    main()
