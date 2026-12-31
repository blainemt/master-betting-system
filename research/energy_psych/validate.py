"""Walk-forward validation, BH-FDR multiple-testing ledger, and model fitting
for the 6-sport Player Energy & Psychology model.

Strict anti-leakage rules:
- Holdout window (2026-12-28 .. 2027-02-25) is NEVER used for selection, tuning,
  feature weights, or threshold choice.
- Every feature is strictly pregame (prior games only).
- Every model evaluation is chronological expanding walk-forward.
- All hypothesis tests are logged to research/energy_psych/multiple_testing_ledger.jsonl
  with Benjamini-Hochberg FDR at alpha=0.05 and game-cluster bootstrap CIs.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import sqlite3
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from .features import (
    HOLDOUT_START,
    _norm_name,
    build_mlb_features,
    build_nba_features,
    build_ncaab_features,
    build_ncaaf_features,
    build_nfl_features,
    build_nhl_features,
)
from .load_response import (
    add_walkforward_player_b2b_beta,
    cluster_bootstrap_diff,
    fit_hierarchical_load_curves,
    load_preholdout_kalshi_legs,
    run_b2b_forensics,
    wilson_ci,
)

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "research" / "energy_psych"
PT = ZoneInfo("America/Los_Angeles")


def _clip_prob(p: np.ndarray) -> np.ndarray:
    return np.clip(p, 1e-5, 1.0 - 1e-5)


def _logit(p: np.ndarray) -> np.ndarray:
    pc = _clip_prob(p)
    return np.log(pc / (1.0 - pc))


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))


def _logloss(y: np.ndarray, p: np.ndarray) -> float:
    pc = _clip_prob(p)
    return float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))


def _brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((y - p) ** 2))


def _nhl_short_key(name: str) -> str:
    n = _norm_name(name)
    parts = n.split()
    if len(parts) >= 2:
        return f"{parts[0][0]} {parts[-1]}"
    return n


def _fit_offset_logistic(X: np.ndarray, offset: np.ndarray, y: np.ndarray, l2: float = 25.0) -> np.ndarray:
    """Fit w minimizing mean log-loss(y, sigmoid(offset + X @ w)) + 0.5 * l2 / n * ||w||^2."""
    n, d = X.shape
    reg = l2 / max(n, 1)

    def obj_and_grad(w):
        z = offset + X @ w
        p = _sigmoid(z)
        ll = -np.mean(y * np.log(_clip_prob(p)) + (1.0 - y) * np.log(_clip_prob(1.0 - p)))
        loss = float(ll + 0.5 * reg * np.dot(w, w))
        grad = (X.T @ (p - y)) / n + reg * w
        return loss, grad

    res = minimize(obj_and_grad, np.zeros(d), jac=True, method="L-BFGS-B")
    return res.x


def apply_bh_fdr(rows: List[Dict], alpha: float = 0.05) -> List[Dict]:
    """Apply Benjamini-Hochberg FDR across all tested hypotheses."""
    m = len(rows)
    if m == 0:
        return rows
    order = sorted(range(m), key=lambda i: rows[i]["p_value"])
    q_vals = [1.0] * m
    prev_q = 1.0
    for rank_rev, idx in enumerate(reversed(order)):
        rank = m - rank_rev
        raw_q = rows[idx]["p_value"] * m / rank
        prev_q = min(prev_q, raw_q, 1.0)
        q_vals[idx] = prev_q
    for i, r in enumerate(rows):
        r["bh_q"] = round(float(q_vals[i]), 6)
        r["bh_pass"] = bool(q_vals[i] <= alpha)
        if r["bh_pass"] and abs(r["lift"]) >= 0.005:
            r["verdict"] = "PROMISING"
        elif r["p_value"] <= 0.05 and abs(r["lift"]) >= 0.005:
            r["verdict"] = "WEAK_UNCORRECTED"
        else:
            r["verdict"] = "NULL_OR_DEAD"
    return rows


SPORTS_CAUSES = {
    "is_b2b": "Second night of back-to-back: neuromuscular fatigue vs survivorship/selection (healthy ironmen play while banged-up players sit) and market over-discounting.",
    "is_3in4": "3 games in 4 nights: cumulative glycogen depletion and shortened rotation legs.",
    "acwr_7_28": "Acute:chronic workload spike (>1.20): recent minutes/load surge relative to 28-day baseline signals either expanding role or acute fatigue.",
    "travel_miles": "Long-haul flight distance (>1000 mi): sleep disruption and travel fatigue.",
    "eastward_travel": "Eastward timezone shift: circadian phase advance impairs morning/evening peak output more than westward travel.",
    "is_altitude_away": "Sea-level visitor at Denver/Utah/Coors (>=4200 ft): lower VO2 max and late-game respiratory fatigue (plus thinner air in MLB).",
    "prev_game_ot": "Overtime in prior game: extra high-leverage minutes increase acute fatigue entering next tip/kickoff.",
    "is_revenge_game": "Facing a former team: heightened motivation, coach feeding former player early touches, extra defensive focus.",
    "hot_hand_eb": "Recent 3-game output surge (EB-shrunk): captures genuine role/usage momentum vs mean-reverting luck.",
    "shooting_luck_z": "Recent 3-game shooting efficiency (eFG%/Sh%) spike above baseline: pure shooting luck regresses sharply toward the mean.",
    "rotation_trust_delta": "L3 minutes/TOI/snaps minus L15 baseline: coach trust / rotation role expansion or contraction directly drives volume.",
    "prev_foul_trouble": "Foul trouble (>=5 PF NBA / >=4 NCAAB / >=6 PIM NHL) last game: suppressed prior minutes create bounce-back volume when fouls normalize.",
    "prev_game_blowout": "Prior game blowout (|margin|>=18): starters rested Q4 -> fresher legs entering next game.",
    "is_national_tv": "National TV / primetime game: stars play heavier minutes, tighter rotations, heightened intensity.",
    "is_rivalry": "Historic rivalry matchup: tighter playoff-style rotations and elevated physicality.",
    "is_tanking_proxy": "Late-season eliminated/tanking team: veterans rested/shut down, younger players get volatile minutes.",
    "is_short_week": "Short week (TNF / <=5 days rest NFL, <=6 days NCAAF): incomplete tissue recovery and compressed game-plan install.",
    "is_harsh_weather": "Cold (<=35F) or windy (>=15 mph) outdoor NFL game: ball-handling friction and depressed passing efficiency.",
    "is_tournament_stretch": "Neutral-site tournament stretch (<=2 days rest NCAAB): short turnaround on unfamiliar rims/travel.",
    "is_day_after_night": "MLB day game after night game: compressed sleep window reduces hitter bat speed and starter sharpness.",
    "sp_short_rest": "MLB starting pitcher on <=4 days rest: elevated arm fatigue and velocity drop.",
    "milestone_prox": "Within 6% of a round-number career/season milestone: mild psychological volume push.",
    "age_veteran_32p": "Veteran age >=32: slower between-game recovery and higher load-management sensitivity.",
}


def test_single_feature_mainline(
    df: pd.DataFrame,
    sport: str,
    stat_label: str,
    feature: str,
    y_col: str,
    game_col: str,
    target_type: str,
    n_boot: int = 500,
) -> Optional[Dict]:
    """Test binary or top-quartile feature split on main-line over/under outcome."""
    if feature not in df.columns:
        return None
    sub = df.dropna(subset=[feature, y_col, game_col])
    if len(sub) < 200:
        return None
    vals = sub[feature]
    if vals.nunique() <= 2:
        hi = vals == 1
        lo = vals == 0
        split_desc = "==1 vs ==0"
    else:
        q75 = float(vals.quantile(0.75))
        q25 = float(vals.quantile(0.25))
        if q75 <= q25:
            return None
        hi = vals >= q75
        lo = vals <= q25
        split_desc = f">=Q75({q75:.2f}) vs <=Q25({q25:.2f})"

    s_hi, s_lo = sub[hi], sub[lo]
    if len(s_hi) < 50 or len(s_lo) < 50:
        return None
    y_hi, g_hi = s_hi[y_col].to_numpy(dtype=np.float64), s_hi[game_col].astype(str).to_numpy()
    y_lo, g_lo = s_lo[y_col].to_numpy(dtype=np.float64), s_lo[game_col].astype(str).to_numpy()
    diff, ci_lo, ci_hi, p_val = cluster_bootstrap_diff(y_hi, g_hi, y_lo, g_lo, n_boot=n_boot)
    return {
        "test_id": f"{sport}_{target_type}_{stat_label}_{feature}",
        "sport": sport,
        "target_type": target_type,
        "stat": stat_label,
        "feature": feature,
        "split": split_desc,
        "n_treated": int(len(s_hi)),
        "n_control": int(len(s_lo)),
        "n_total": int(len(s_hi) + len(s_lo)),
        "n_games_eff": int(s_hi[game_col].nunique() + s_lo[game_col].nunique()),
        "base_rate": round(float(sub[y_col].mean()), 4),
        "treated_rate": round(float(y_hi.mean()), 4),
        "control_rate": round(float(y_lo.mean()), 4),
        "lift": round(diff, 4),
        "ci_lo": round(ci_lo, 4),
        "ci_hi": round(ci_hi, 4),
        "p_value": round(p_val, 6),
        "sports_cause": SPORTS_CAUSES.get(feature, "Pregame energy/load or psychological context factor."),
    }


def walkforward_residual_eval(
    df: pd.DataFrame,
    feature_cols: List[str],
    y_col: str,
    base_p_col: str,
    date_col: str,
    game_col: str,
    min_train_rows: int = 1200,
    n_splits: int = 8,
    C: float = 0.05,
) -> Dict:
    """Expanding chronological walk-forward logistic residual model on top of base_prob.

    logit(p_adj) = alpha + beta_base * logit(base_p) + w^T * z(features)
    strictly refit on past dates only, evaluated out-of-sample on future dates.
    """
    sub = df.dropna(subset=[y_col, base_p_col, date_col]).sort_values(date_col).reset_index(drop=True)
    avail = [c for c in feature_cols if c in sub.columns]
    if len(sub) < min_train_rows + 300 or not avail:
        return {"error": "insufficient rows", "n": len(sub)}

    X_raw = sub[avail].fillna(0.0).to_numpy(dtype=np.float64)
    base_p = _clip_prob(sub[base_p_col].to_numpy(dtype=np.float64))
    base_logit = _logit(base_p)
    y = sub[y_col].to_numpy(dtype=np.int32)
    dates = sub[date_col].to_numpy()
    games = sub[game_col].astype(str).to_numpy()

    unique_dates = np.unique(dates)
    if len(unique_dates) < n_splits + 2:
        n_splits = max(2, len(unique_dates) // 2)

    # Start OOS after at least min_train_rows
    start_idx = int(np.searchsorted(dates, dates[min_train_rows]))
    oos_dates = np.unique(dates[start_idx:])
    if len(oos_dates) < 2:
        return {"error": "too few OOS dates", "n": len(sub)}

    chunks = np.array_split(oos_dates, min(n_splits, len(oos_dates)))
    oos_preds = np.full(len(sub), np.nan)
    oos_mask = np.zeros(len(sub), dtype=bool)
    last_coef = None
    last_scaler_mean = None
    last_scaler_scale = None
    last_intercept = 0.0

    for ch in chunks:
        d_start, d_end = ch[0], ch[-1]
        tr_m = dates < d_start
        te_m = (dates >= d_start) & (dates <= d_end)
        if tr_m.sum() < 200 or te_m.sum() == 0 or len(np.unique(y[tr_m])) < 2:
            continue
        scaler = StandardScaler()
        X_tr = scaler.fit_transform(X_raw[tr_m])
        X_te = scaler.transform(X_raw[te_m])
        # Fixed-offset L2 logistic residual: logit(p_new) = logit(base_p) + X @ w
        # Preserves base model calibration and prevents overfitting on small game counts
        l2_pen = 1.0 / max(C, 1e-4)
        w_fold = _fit_offset_logistic(X_tr, base_logit[tr_m], y[tr_m], l2=l2_pen)
        oos_preds[te_m] = _sigmoid(base_logit[te_m] + X_te @ w_fold)
        oos_mask[te_m] = True
        last_coef = w_fold
        last_intercept = 0.0
        last_scaler_mean = scaler.mean_
        last_scaler_scale = scaler.scale_

    if oos_mask.sum() < 100:
        return {"error": "too few OOS predictions", "n_oos": int(oos_mask.sum())}

    y_o = y[oos_mask]
    pb_o = base_p[oos_mask]
    pn_o = _clip_prob(oos_preds[oos_mask])
    g_o = games[oos_mask]

    base_acc_arr = ((pb_o >= 0.5) == (y_o == 1)).astype(np.float64)
    new_acc_arr = ((pn_o >= 0.5) == (y_o == 1)).astype(np.float64)
    base_acc, b_lo, b_hi = wilson_ci(int(base_acc_arr.sum()), len(y_o))
    new_acc, n_lo, n_hi = wilson_ci(int(new_acc_arr.sum()), len(y_o))
    acc_diff, ad_lo, ad_hi, ad_p = cluster_bootstrap_diff(new_acc_arr, g_o, base_acc_arr, g_o, n_boot=600)

    ll_base = _logloss(y_o, pb_o)
    ll_new = _logloss(y_o, pn_o)
    brier_base = _brier(y_o, pb_o)
    brier_new = _brier(y_o, pn_o)

    # Fit final pre-holdout weights on ALL pre-holdout data for shadow deployment
    scaler_full = StandardScaler()
    X_full = scaler_full.fit_transform(X_raw)
    l2_pen = 1.0 / max(C, 1e-4)
    w_full = _fit_offset_logistic(X_full, base_logit, y, l2=l2_pen)
    weights = {
        feat: round(float(w), 5)
        for feat, w in zip(avail, w_full)
    }

    return {
        "n_oos": int(oos_mask.sum()),
        "n_games_oos": int(len(np.unique(g_o))),
        "oos_date_range": [str(dates[oos_mask].min()), str(dates[oos_mask].max())],
        "base_side_acc": round(base_acc, 4),
        "base_side_ci": [round(b_lo, 4), round(b_hi, 4)],
        "ep_side_acc": round(new_acc, 4),
        "ep_side_ci": [round(n_lo, 4), round(n_hi, 4)],
        "side_acc_lift": round(acc_diff, 4),
        "side_acc_lift_ci": [round(ad_lo, 4), round(ad_hi, 4)],
        "side_acc_p_value": round(ad_p, 4),
        "base_logloss": round(ll_base, 5),
        "ep_logloss": round(ll_new, 5),
        "delta_logloss": round(ll_new - ll_base, 5),
        "base_brier": round(brier_base, 5),
        "ep_brier": round(brier_new, 5),
        "delta_brier": round(brier_new - brier_base, 5),
        "feature_weights": weights,
        "scaler_mean": {f: round(float(m), 5) for f, m in zip(avail, scaler_full.mean_)},
        "scaler_scale": {f: round(float(s), 5) for f, s in zip(avail, scaler_full.scale_)},
        "base_logit_coef": 1.0,
        "intercept": 0.0,
    }


def load_master_forecasts_preholdout() -> pd.DataFrame:
    """Read graded player-prop forecasts from master.db (read-only, strictly < 2026-12-28)."""
    con = sqlite3.connect(f"file:{ROOT / 'data/master.db'}?mode=ro", uri=True)
    q = """
    SELECT league, model, market, player, line, prob, nv_prob, actual, y, start_utc, event_id
    FROM forecasts
    WHERE y IS NOT NULL AND prob IS NOT NULL AND start_utc < ?
    """
    df = pd.read_sql_query(q, con, params=(HOLDOUT_START,))
    con.close()
    df["league"] = df["league"].str.upper()
    df["game_date"] = df["start_utc"].astype(str).str[:10]
    df["player_norm"] = df["player"].map(_norm_name)
    # Dedup by (league, market, player_norm, game_date, line) keeping first locked
    df = df.drop_duplicates(["league", "market", "player_norm", "game_date", "line"]).reset_index(drop=True)
    return df


def run_all_validation() -> Dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    now_pt = dt.datetime.now(PT).isoformat(timespec="seconds")

    print("[1/5] Building 6-sport pregame feature tables...")
    nba = build_nba_features(seasons=(2024, 2025, 2026, 2027))
    nhl = build_nhl_features(seasons=(2024, 2025, 2026, 2027))
    nfl = build_nfl_features(seasons=(2021, 2022, 2023, 2024, 2025, 2026))
    ncaab = build_ncaab_features(seasons=(2025, 2026, 2027))
    mlb = build_mlb_features(seasons=(2022, 2023, 2024, 2025))
    ncaaf = build_ncaaf_features(seasons=(2022, 2023, 2024, 2025, 2026))

    # Strictly pre-holdout slices for ALL selection, curve fitting, and validation!
    nba_pre = nba[nba["game_date"] < HOLDOUT_START].copy()
    nhl_pre = nhl[nhl["game_date"] < HOLDOUT_START].copy()
    nfl_pre = nfl[nfl["game_date"] < HOLDOUT_START].copy()
    ncaab_pre = ncaab[ncaab["game_date"] < HOLDOUT_START].copy()
    mlb_pre = mlb[mlb["game_date"] < HOLDOUT_START].copy()
    ncaaf_pre = ncaaf[ncaaf["game_date"] < HOLDOUT_START].copy()

    # Add strictly walk-forward per-player EB B2B load-response feature on NBA & NHL
    nba_pre["wf_player_b2b_beta"] = add_walkforward_player_b2b_beta(nba_pre, "athlete_id", "points", prior_tau2=4.0)
    nhl_pre["wf_player_b2b_beta"] = add_walkforward_player_b2b_beta(nhl_pre, "player_id", "shots_on_goal", prior_tau2=0.25)

    print("[2/5] Fitting hierarchical EB per-player load-response curves & B2B forensics...")
    nba_b2b_tbl, nba_b2b_sum = fit_hierarchical_load_curves(nba_pre, "athlete_id", "points", "is_b2b")
    nba_acwr_tbl, nba_acwr_sum = fit_hierarchical_load_curves(nba_pre, "athlete_id", "points", "acwr_7_28")
    nhl_b2b_tbl, nhl_b2b_sum = fit_hierarchical_load_curves(nhl_pre, "player_id", "shots_on_goal", "is_b2b")
    nfl_tnf_tbl, nfl_tnf_sum = fit_hierarchical_load_curves(nfl_pre, "player_norm", "scrimmage_yds", "is_short_week")
    ncaab_b2b_tbl, ncaab_b2b_sum = fit_hierarchical_load_curves(ncaab_pre, "athlete_id", "points", "is_b2b")

    b2b_forensics = run_b2b_forensics(nba_pre, nhl_pre)

    # Save compact per-player load curves for shadow_scorer.py
    curves_export = {
        "generated_pt": now_pt,
        "pre_holdout_cutoff": HOLDOUT_START,
        "summaries": {
            "nba_b2b_pts": nba_b2b_sum,
            "nba_acwr_pts": nba_acwr_sum,
            "nhl_b2b_sog": nhl_b2b_sum,
            "nfl_shortweek_scrimmage": nfl_tnf_sum,
            "ncaab_b2b_pts": ncaab_b2b_sum,
        },
        "player_betas": {
            "NBA": {
                _norm_name(r["player_name"]): round(float(r["eb_beta"]), 4)
                for r in nba_b2b_tbl.to_dict("records")
            } if not nba_b2b_tbl.empty else {},
            "NHL": {
                _norm_name(r["player_name"]): round(float(r["eb_beta"]), 4)
                for r in nhl_b2b_tbl.to_dict("records")
            } if not nhl_b2b_tbl.empty else {},
            "NFL": {
                _norm_name(r["player_name"]): round(float(r["eb_beta"]), 4)
                for r in nfl_tnf_tbl.to_dict("records")
            } if not nfl_tnf_tbl.empty else {},
            "NCAAB": {
                _norm_name(r["player_name"]): round(float(r["eb_beta"]), 4)
                for r in ncaab_b2b_tbl.to_dict("records")
            } if not ncaab_b2b_tbl.empty else {},
        },
    }
    (OUT_DIR / "player_load_curves.json").write_text(json.dumps(curves_export, indent=2))

    print("[3/5] Running single-feature hypothesis tests across all 6 sports (main-line ~50/50 proxy)...")
    ledger_rows: List[Dict] = []

    sport_specs = [
        (
            "NBA", nba_pre, "points", "game_id",
            ["is_b2b", "is_3in4", "acwr_7_28", "travel_miles", "eastward_travel", "is_altitude_away",
             "prev_game_ot", "is_revenge_game", "hot_hand_eb", "shooting_luck_z", "rotation_trust_delta",
             "prev_foul_trouble", "prev_game_blowout", "is_national_tv", "is_rivalry", "is_tanking_proxy",
             "milestone_prox", "age_veteran_32p"],
        ),
        (
            "NHL", nhl_pre, "shots_on_goal", "game_id",
            ["is_b2b", "is_3in4", "acwr_7_28", "travel_miles", "eastward_travel", "is_altitude_away",
             "is_revenge_game", "hot_hand_eb", "shooting_luck_z", "rotation_trust_delta",
             "prev_foul_trouble", "prev_game_blowout", "is_rivalry"],
        ),
        (
            "NFL", nfl_pre, "scrimmage_yds", "game_id",
            ["is_short_week", "acwr_7_28", "travel_miles", "eastward_travel", "is_altitude_away",
             "is_harsh_weather", "prev_game_ot", "is_revenge_game", "hot_hand_eb",
             "rotation_trust_delta", "is_primetime", "is_rivalry", "prev_game_blowout"],
        ),
        (
            "NCAAB", ncaab_pre, "points", "game_id",
            ["is_b2b", "is_tournament_stretch", "acwr_7_28", "is_altitude_away", "prev_game_ot",
             "is_revenge_game", "hot_hand_eb", "shooting_luck_z", "rotation_trust_delta",
             "prev_foul_trouble", "prev_game_blowout"],
        ),
        (
            "MLB", mlb_pre, "runs_for", "game_id",
            ["is_day_after_night", "is_doubleheader", "sp_short_rest", "prev_game_ot",
             "travel_miles", "eastward_travel", "is_altitude_away", "hot_hand_eb", "prev_game_blowout"],
        ),
        (
            "NCAAF", ncaaf_pre, "pts", "game_id",
            ["is_short_week", "is_bowl_or_neutral", "is_altitude_away", "is_rivalry",
             "hot_hand_eb", "prev_game_blowout"],
        ),
    ]

    wf_mainline_box = {}
    for sp, df_sp, stat_col, gcol, feats in sport_specs:
        sub = df_sp.dropna(subset=[stat_col, "prior_stat_median"]).copy()
        # Exclude exact ties with prior median to make a clean ~50/50 main-line over/under target
        sub = sub[sub[stat_col] != sub["prior_stat_median"]].copy()
        sub["y_over_med"] = (sub[stat_col] > sub["prior_stat_median"]).astype(np.int32)
        sub["base_p_50"] = 0.50
        for f in feats:
            row = test_single_feature_mainline(sub, sp, stat_col, f, "y_over_med", gcol, "main_line_player_median", n_boot=400)
            if row:
                ledger_rows.append(row)
        wf_mainline_box[sp] = walkforward_residual_eval(
            sub, feats, "y_over_med", "base_p_50", "game_date", gcol,
            min_train_rows=min(2000, max(500, len(sub) // 4)),
            n_splits=8, C=0.05,
        )

    print("[4/5] Running walk-forward validation on master.db main-line forecasts (NBA/NHL/NFL)...")
    fc = load_master_forecasts_preholdout()
    wf_forecasts = {}

    # NBA forecasts joined to nba_pre
    nba_fc_cols = [
        "player_norm", "game_date", "is_b2b", "is_3in4", "acwr_7_28", "travel_miles",
        "eastward_travel", "is_altitude_away", "prev_game_ot", "is_revenge_game",
        "hot_hand_eb", "shooting_luck_z", "rotation_trust_delta", "prev_foul_trouble",
        "prev_game_blowout", "is_national_tv", "is_rivalry", "wf_player_b2b_beta",
    ]
    nba_j = fc[fc["league"] == "NBA"].merge(
        nba_pre[nba_fc_cols].drop_duplicates(["player_norm", "game_date"]),
        on=["player_norm", "game_date"],
        how="inner",
    )
    nba_feats_fc = [c for c in nba_fc_cols if c not in ("player_norm", "game_date")]
    if len(nba_j) >= 500:
        wf_forecasts["NBA_all_props"] = walkforward_residual_eval(
            nba_j, nba_feats_fc, "y", "prob", "game_date", "event_id", min_train_rows=1500, n_splits=8, C=0.03
        )
        for mkt in ("player_points", "player_rebounds", "player_assists", "player_threes"):
            sub_m = nba_j[nba_j["market"] == mkt]
            if len(sub_m) >= 600:
                wf_forecasts[f"NBA_{mkt}"] = walkforward_residual_eval(
                    sub_m, nba_feats_fc, "y", "prob", "game_date", "event_id", min_train_rows=500, n_splits=6, C=0.03
                )
        for f in ("is_b2b", "acwr_7_28", "rotation_trust_delta", "shooting_luck_z", "hot_hand_eb", "is_revenge_game", "prev_foul_trouble", "is_national_tv"):
            row = test_single_feature_mainline(nba_j, "NBA", "all_props", f, "y", "event_id", "main_line_forecast", n_boot=400)
            if row:
                ledger_rows.append(row)

    # NHL forecasts joined to nhl_pre
    nhl_fc_cols = [
        "player_norm", "game_date", "is_b2b", "is_3in4", "acwr_7_28", "travel_miles",
        "eastward_travel", "is_altitude_away", "is_revenge_game", "hot_hand_eb",
        "shooting_luck_z", "rotation_trust_delta", "prev_foul_trouble", "prev_game_blowout",
        "is_rivalry", "wf_player_b2b_beta",
    ]
    fc_nhl = fc[fc["league"] == "NHL"].copy()
    fc_nhl["nhl_key"] = fc_nhl["player"].map(_nhl_short_key)
    nhl_pre_k = nhl_pre[nhl_fc_cols].copy()
    nhl_pre_k["nhl_key"] = nhl_pre_k["player_norm"].map(_nhl_short_key)
    nhl_j = fc_nhl.merge(
        nhl_pre_k.drop(columns=["player_norm"]).drop_duplicates(["nhl_key", "game_date"]),
        on=["nhl_key", "game_date"],
        how="inner",
    )
    nhl_feats_fc = [c for c in nhl_fc_cols if c not in ("player_norm", "game_date")]
    if len(nhl_j) >= 500:
        wf_forecasts["NHL_all_props"] = walkforward_residual_eval(
            nhl_j, nhl_feats_fc, "y", "prob", "game_date", "event_id", min_train_rows=1000, n_splits=8, C=0.03
        )
        for mkt in ("player_shots_on_goal", "player_points"):
            sub_m = nhl_j[nhl_j["market"] == mkt]
            if len(sub_m) >= 500:
                wf_forecasts[f"NHL_{mkt}"] = walkforward_residual_eval(
                    sub_m, nhl_feats_fc, "y", "prob", "game_date", "event_id", min_train_rows=400, n_splits=6, C=0.03
                )
        for f in ("is_b2b", "acwr_7_28", "rotation_trust_delta", "shooting_luck_z", "hot_hand_eb", "is_revenge_game"):
            row = test_single_feature_mainline(nhl_j, "NHL", "all_props", f, "y", "event_id", "main_line_forecast", n_boot=400)
            if row:
                ledger_rows.append(row)

    # NFL forecasts joined to nfl_pre
    nfl_fc_cols = [
        "player_norm", "game_date", "is_short_week", "acwr_7_28", "travel_miles",
        "is_harsh_weather", "is_revenge_game", "hot_hand_eb", "rotation_trust_delta",
        "is_primetime", "is_rivalry",
    ]
    nfl_j = fc[fc["league"] == "NFL"].merge(
        nfl_pre[nfl_fc_cols].drop_duplicates(["player_norm", "game_date"]),
        on=["player_norm", "game_date"],
        how="inner",
    )
    nfl_feats_fc = [c for c in nfl_fc_cols if c not in ("player_norm", "game_date")]
    if len(nfl_j) >= 200:
        wf_forecasts["NFL_all_props"] = walkforward_residual_eval(
            nfl_j, nfl_feats_fc, "y", "prob", "game_date", "event_id", min_train_rows=150, n_splits=5, C=0.03
        )

    print("[5/5] Evaluating 85%+ Kalshi alt-leg calibration & writing BH-FDR ledger...")
    # Also test Kalshi 85%+ alt legs joined to NBA/NHL team B2B/3in4/travel/altitude
    kalshi_legs = load_preholdout_kalshi_legs()
    kalshi_eval = {}
    if not kalshi_legs.empty:
        team_ctx = {}
        for sp_name, df_sp, tcol in [("NBA", nba_pre, "team_abbreviation"), ("NHL", nhl_pre, "team_abbrev")]:
            sub = df_sp[[tcol, "game_date", "is_b2b", "is_3in4", "travel_miles", "is_altitude_away"]].drop_duplicates([tcol, "game_date"])
            for r in sub.itertuples(index=False):
                team_ctx[(sp_name, str(r[0]).upper(), str(r[1]))] = (int(r[2]), int(r[3]), float(r[4]), int(r[5]))

        def _kmatch(row):
            sp, gd, tm = row["sport"], row["game_date"], row["team"]
            if sp not in ("NBA", "NHL"):
                return None
            if tm and (sp, tm, gd) in team_ctx:
                return team_ctx[(sp, tm, gd)]
            gc = row["game_code"].split("_", 1)[-1]
            ms = [team_ctx[(sp, gc[i:i+3], gd)] for i in range(0, len(gc), 3) if (sp, gc[i:i+3], gd) in team_ctx]
            if not ms:
                return None
            return (max(x[0] for x in ms), max(x[1] for x in ms), max(x[2] for x in ms), max(x[3] for x in ms))

        km = kalshi_legs.apply(_kmatch, axis=1)
        kalshi_legs["matched"] = km.notna()
        ksub = kalshi_legs[kalshi_legs["matched"]].copy()
        ksub["is_b2b"] = [x[0] for x in km[kalshi_legs["matched"]]]
        ksub["is_3in4"] = [x[1] for x in km[kalshi_legs["matched"]]]
        ksub["travel_miles"] = [x[2] for x in km[kalshi_legs["matched"]]]
        ksub["is_altitude_away"] = [x[3] for x in km[kalshi_legs["matched"]]]
        k85 = ksub[(ksub["model_p"] >= 0.85) & (ksub["ask"] >= 0.85)].copy()
        for f in ("is_b2b", "is_3in4", "travel_miles", "is_altitude_away"):
            row = test_single_feature_mainline(k85, "NBA_NHL", "kalshi_85p", f, "hit", "game_code", "kalshi_85p_alt", n_boot=500)
            if row:
                ledger_rows.append(row)
        if len(k85) >= 300:
            kalshi_eval["kalshi_85p_nba_nhl"] = walkforward_residual_eval(
                k85, ["is_b2b", "is_3in4", "travel_miles", "is_altitude_away"],
                "hit", "model_p", "game_date", "game_code", min_train_rows=150, n_splits=6, C=0.05
            )

    # Apply Benjamini-Hochberg FDR across ALL tests
    ledger_rows = apply_bh_fdr(ledger_rows, alpha=0.05)

    # Write multiple_testing_ledger.jsonl
    ledger_path = OUT_DIR / "multiple_testing_ledger.jsonl"
    with ledger_path.open("w") as f:
        for r in ledger_rows:
            r_out = dict(r)
            r_out["logged_at_pt"] = now_pt
            r_out["pre_holdout_cutoff"] = HOLDOUT_START
            f.write(json.dumps(r_out) + "\n")

    # Save compact model parameters for shadow_scorer.py (using only pre-holdout weights!)
    model_params = {
        "version": "energy_psych_shadow_v1",
        "generated_pt": now_pt,
        "pre_holdout_cutoff": HOLDOUT_START,
        "shadow_only": True,
        "forecast_models": {
            k: {
                "feature_weights": v.get("feature_weights", {}),
                "scaler_mean": v.get("scaler_mean", {}),
                "scaler_scale": v.get("scaler_scale", {}),
                "base_logit_coef": v.get("base_logit_coef", 1.0),
                "intercept": v.get("intercept", 0.0),
            }
            for k, v in wf_forecasts.items() if isinstance(v, dict) and "feature_weights" in v
        },
        "box_models": {
            k: {
                "feature_weights": v.get("feature_weights", {}),
                "scaler_mean": v.get("scaler_mean", {}),
                "scaler_scale": v.get("scaler_scale", {}),
                "base_logit_coef": v.get("base_logit_coef", 1.0),
                "intercept": v.get("intercept", 0.0),
            }
            for k, v in wf_mainline_box.items() if isinstance(v, dict) and "feature_weights" in v
        },
        "kalshi_85p_models": {
            k: {
                "feature_weights": v.get("feature_weights", {}),
                "scaler_mean": v.get("scaler_mean", {}),
                "scaler_scale": v.get("scaler_scale", {}),
                "base_logit_coef": v.get("base_logit_coef", 1.0),
                "intercept": v.get("intercept", 0.0),
            }
            for k, v in kalshi_eval.items() if isinstance(v, dict) and "feature_weights" in v
        },
    }
    (OUT_DIR / "model_params_v1.json").write_text(json.dumps(model_params, indent=2))

    # Build full validation report JSON
    bh_pass_rows = sorted([r for r in ledger_rows if r["bh_pass"]], key=lambda x: -abs(x["lift"]))
    dead_rows = [r for r in ledger_rows if r["verdict"] == "NULL_OR_DEAD"]
    report = {
        "generated_pt": now_pt,
        "pre_holdout_cutoff": HOLDOUT_START,
        "holdout_untouched": "2026-12-28..2027-02-25",
        "data_sources": {
            "NBA": {"rows_pre": int(len(nba_pre)), "dates": [str(nba_pre["game_date"].min()), str(nba_pre["game_date"].max())]},
            "NHL": {"rows_pre": int(len(nhl_pre)), "dates": [str(nhl_pre["game_date"].min()), str(nhl_pre["game_date"].max())]},
            "NFL": {"rows_pre": int(len(nfl_pre)), "dates": [str(nfl_pre["game_date"].min()), str(nfl_pre["game_date"].max())]},
            "NCAAB": {"rows_pre": int(len(ncaab_pre)), "dates": [str(ncaab_pre["game_date"].min()), str(ncaab_pre["game_date"].max())]},
            "MLB": {"rows_pre": int(len(mlb_pre)), "dates": [str(mlb_pre["game_date"].min()), str(mlb_pre["game_date"].max())]},
            "NCAAF": {"rows_pre": int(len(ncaaf_pre)), "dates": [str(ncaaf_pre["game_date"].min()), str(ncaaf_pre["game_date"].max())]},
        },
        "multiple_testing_summary": {
            "total_tests": len(ledger_rows),
            "bh_fdr_pass_005": len(bh_pass_rows),
            "dead_or_null": len(dead_rows),
            "top_validated_features": bh_pass_rows[:20],
        },
        "walkforward_mainline_forecasts": {
            k: {kk: vv for kk, vv in v.items() if kk not in ("scaler_mean", "scaler_scale")}
            for k, v in wf_forecasts.items()
        },
        "walkforward_mainline_player_median": {
            k: {kk: vv for kk, vv in v.items() if kk not in ("scaler_mean", "scaler_scale")}
            for k, v in wf_mainline_box.items()
        },
        "walkforward_kalshi_85p": {
            k: {kk: vv for kk, vv in v.items() if kk not in ("scaler_mean", "scaler_scale")}
            for k, v in kalshi_eval.items()
        },
        "hierarchical_load_curves": curves_export["summaries"],
        "b2b_forensics": b2b_forensics,
    }
    (OUT_DIR / "validation_report.json").write_text(json.dumps(report, indent=2))
    print(f"DONE! Total tests={len(ledger_rows)}, BH-FDR pass={len(bh_pass_rows)}, dead={len(dead_rows)}")
    return report


if __name__ == "__main__":
    run_all_validation()
