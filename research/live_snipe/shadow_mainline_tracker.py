#!/usr/bin/env python3
"""GB-209 Round 4: Live Board Shadow Tracker for NHL Totals (KXNHLTOTAL) & NCAAB Spreads (KXNCAAMBSPREAD).
Trains strictly pre-holdout (< 2026-12-28) compact shadow models from R3 PIT datasets if missing,
then scores tonight's live board legs and logs shadow predictions to research/main_line_75/shadow_log_r4.jsonl.
Zero bets placed; zero DB writes; game_model.py & picks.py untouched.
"""
from __future__ import annotations

import json, pickle, re
from datetime import datetime, timezone
from pathlib import Path
import numpy as np, pandas as pd
import xgboost as xgb

REPO = Path("/workspace/master-betting")
R3_DIR = REPO / "research/main_line_75/datasets_r3"
ART_DIR = REPO / "research/main_line_75/artifacts"
ART_DIR.mkdir(parents=True, exist_ok=True)
SHADOW_LOG = REPO / "research/main_line_75/shadow_log_r4.jsonl"
POOL_PATHS = [
    REPO / "data/prewarm_pool/latest_pool.json",
    REPO / "data/prewarm_pool/ncaab_team_legs_separate.json",
]


def clip_p(p): return np.clip(np.asarray(p, dtype=np.float64), 1e-4, 1.0 - 1e-4)
def logit(p): p = clip_p(p); return np.log(p / (1.0 - p))


def ensure_shadow_artifacts():
    # 1. NHL Total shadow artifact (strictly < 2026-12-28)
    nhl_art = ART_DIR / "nhl_total_r3_v1.pkl"
    if not nhl_art.exists():
        df = pd.read_parquet(R3_DIR / "nhl_r3_pit.parquet")
        df = df[df["y_total_over"].notna() & (df["game_date"] < "2026-12-28")].copy()
        feats = [c for c in ["total_line", "p_mkt_total_over", "mp_exp_total", "mp_total_gap", "g_gaa_sum_l10", "h_g_sv_l25", "a_g_sv_l25", "g_any_backup"] if c in df.columns]
        X = df[feats].to_numpy(np.float32)
        y = df["y_total_over"].to_numpy(np.float32)
        bl = logit(df["p_mkt_total_over"].fillna(0.5).to_numpy())
        m = xgb.XGBClassifier(n_estimators=180, max_depth=3, learning_rate=0.025, subsample=0.75, reg_lambda=8.0, min_child_weight=25, tree_method="hist", n_jobs=2, random_state=42)
        m.fit(X, y, base_margin=bl, verbose=False)
        # Store latest per-team PIT stats (< 2026-12-28) for fast live shadow scoring
        latest = {}
        for side, col_t, pref in [("h", "home_team", "h_"), ("a", "away_team", "a_")]:
            for r in df.sort_values("game_date").itertuples(index=False):
                tm = getattr(r, col_t)
                latest[tm] = {
                    "mp_xgf": float(getattr(r, f"{pref}mp_xgf_l10", 3.0) or 3.0),
                    "mp_xga": float(getattr(r, f"{pref}mp_xga_l10", 3.0) or 3.0),
                    "g_sv_l25": float(getattr(r, f"{pref}g_sv_l25", 0.905) or 0.905),
                    "g_gaa_l10": float(getattr(r, f"{pref}g_gaa_l10", 2.8) or 2.8),
                }
        pickle.dump({"model": m, "features": feats, "team_stats": latest, "trained_max_date": str(df["game_date"].max())[:10]}, nhl_art.open("wb"))

    # 2. NCAAB Spread shadow artifact (strictly < 2026-12-28)
    cb_art = ART_DIR / "ncaab_spread_r3_v1.pkl"
    if not cb_art.exists():
        df = pd.read_parquet(R3_DIR / "ncaab_r3_pit.parquet")
        df = df[df["y_spread_home"].notna() & (df["game_date"] < "2026-12-28")].copy()
        feats = [c for c in ["home_spread", "p_mkt_spread_home", "adj_em_diff", "efg_diff_l10", "st_min_diff", "st_pts_diff", "oa_spread_move", "sharp_spread_diff"] if c in df.columns]
        X = df[feats].to_numpy(np.float32)
        y = df["y_spread_home"].to_numpy(np.float32)
        bl = logit(df["p_mkt_spread_home"].fillna(0.5).to_numpy())
        m = xgb.XGBClassifier(n_estimators=200, max_depth=3, learning_rate=0.025, subsample=0.75, reg_lambda=8.0, min_child_weight=30, tree_method="hist", n_jobs=2, random_state=42)
        m.fit(X, y, base_margin=bl, verbose=False)
        pickle.dump({"model": m, "features": feats, "trained_max_date": str(df["game_date"].max())[:10]}, cb_art.open("wb"))

    return nhl_art, cb_art


def score_live_shadow_board() -> dict:
    nhl_art, cb_art = ensure_shadow_artifacts()
    nhl_pkg = pickle.load(nhl_art.open("rb"))
    cb_pkg = pickle.load(cb_art.open("rb"))

    legs = []
    seen = set()
    for p in POOL_PATHS:
        if not p.exists(): continue
        obj = json.loads(p.read_text())
        arr = obj.get("legs", obj) if isinstance(obj, dict) else obj
        if isinstance(arr, list):
            for leg in arr:
                tk = leg.get("ticker")
                if tk and tk not in seen:
                    seen.add(tk); legs.append(leg)

    ts = datetime.now(timezone.utc).isoformat()
    logged = []
    if not any(str(l.get('ticker', '')).startswith('KXNHLTOTAL') for l in legs):
        import sqlite3
        scon = sqlite3.connect(f"file:{REPO / 'data/edge_watch/news_watch.db'}?mode=ro", uri=True)
        qrows = scon.execute("SELECT ticker, yes_ask, subtitle FROM quote WHERE series = 'KXNHLTOTAL' AND fetched_at >= '2026-12-29' AND yes_ask BETWEEN 0.05 AND 0.95 GROUP BY ticker HAVING MAX(fetched_at) LIMIT 60").fetchall()
        scon.close()
        for tk, ya, sub in qrows:
            m_l = re.search(r'([0-9]+\.?[0-9]*)', str(sub or ''))
            legs.append({'ticker': tk, 'side': 'yes', 'ask': float(ya), 'model_p': float(ya), 'line': float(m_l.group(1)) if m_l else 5.5})
    for leg in legs:
        tk = str(leg.get("ticker") or "")
        ask = float(leg.get("ask") or leg.get("yes_ask") or 0.5)
        base_p = float(leg.get("model_p") or ask)
        base_p = float(np.clip(base_p, 0.02, 0.98))
        if tk.startswith("KXNHLTOTAL"):
            # Extract teams from event ticker e.g. KXNHLTOTAL-26DEC30PHISEA-5
            m = re.search(r"-2[0-9][A-Z]{3}[0-9]{2}([A-Z]{3})([A-Z]{3})", tk)
            away_t, home_t = (m.group(1), m.group(2)) if m else ("", "")
            hs = nhl_pkg["team_stats"].get(home_t, {})
            as_ = nhl_pkg["team_stats"].get(away_t, {})
            mp_exp = 0.5 * (hs.get("mp_xgf", 3.0) + as_.get("mp_xga", 3.0) + as_.get("mp_xgf", 3.0) + hs.get("mp_xga", 3.0))
            line = float(leg.get("line") or 5.5)
            row_map = {
                "total_line": line, "p_mkt_total_over": base_p, "mp_exp_total": mp_exp,
                "mp_total_gap": mp_exp - line,
                "g_gaa_sum_l10": hs.get("g_gaa_l10", 2.8) + as_.get("g_gaa_l10", 2.8),
                "h_g_sv_l25": hs.get("g_sv_l25", 0.905), "a_g_sv_l25": as_.get("g_sv_l25", 0.905),
                "g_any_backup": 0.0,
            }
            X = np.array([[row_map.get(f, np.nan) for f in nhl_pkg["features"]]], dtype=np.float32)
            sh_p = float(nhl_pkg["model"].predict_proba(X, base_margin=logit([base_p]))[0, 1])
            logged.append({"ts_utc": ts, "shadow_model": "nhl_total_r3_v1", "ticker": tk, "side": leg.get("side"), "ask": round(ask, 4), "base_p": round(base_p, 4), "shadow_p": round(sh_p, 4), "delta_p": round(sh_p - base_p, 4)})
        elif tk.startswith("KXNCAAMBSPREAD"):
            line = float(leg.get("line") or 0.0)
            row_map = {"home_spread": line, "p_mkt_spread_home": base_p}
            X = np.array([[row_map.get(f, np.nan) for f in cb_pkg["features"]]], dtype=np.float32)
            sh_p = float(cb_pkg["model"].predict_proba(X, base_margin=logit([base_p]))[0, 1])
            logged.append({"ts_utc": ts, "shadow_model": "ncaab_spread_r3_v1", "ticker": tk, "side": leg.get("side"), "ask": round(ask, 4), "base_p": round(base_p, 4), "shadow_p": round(sh_p, 4), "delta_p": round(sh_p - base_p, 4)})

    with SHADOW_LOG.open("a") as f:
        for r in logged:
            f.write(json.dumps(r) + "\n")

    return {
        "nhl_total_logged": sum(1 for r in logged if r["shadow_model"] == "nhl_total_r3_v1"),
        "ncaab_spread_logged": sum(1 for r in logged if r["shadow_model"] == "ncaab_spread_r3_v1"),
        "total_logged": len(logged),
        "shadow_log_path": str(SHADOW_LOG),
        "sample": logged[:5],
    }


if __name__ == "__main__":
    print(json.dumps(score_live_shadow_board(), indent=2))
