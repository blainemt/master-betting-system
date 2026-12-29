#!/usr/bin/env python3
"""
Exp 308 (CoS-058): Hidden Lock Selection & Execution Strategies in 0.35-0.65 and 0.35-0.70 Ask Bands.

Strict read-only research script (paper only; no orders; SQLite ?mode=ro on data/odds_hist.db only).
"""
from __future__ import annotations

import glob
import json
import math
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT_JSON = ROOT / "research/strategy_lab/exp308_hidden_lock_35_70.json"
OUT_MD = ROOT / "research/strategy_lab/exp308_hidden_lock_35_70.md"

SEED = 20261223
N_BOOT = 2000
BANDS = [(0.35, 0.65, "35-65"), (0.35, 0.70, "35-70")]


def fee_taker_ceil(p: np.ndarray) -> np.ndarray:
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_taker_exact(p: np.ndarray) -> np.ndarray:
    return 0.07 * p * (1.0 - p)


def fee_maker_ceil(p: np.ndarray) -> np.ndarray:
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker_exact(p: np.ndarray) -> np.ndarray:
    return 0.0175 * p * (1.0 - p)


def clustered_bootstrap_roi(
    hit: np.ndarray,
    cost: np.ndarray,
    cluster_ids: np.ndarray,
    rng: np.random.Generator,
    n_boot: int = N_BOOT,
) -> Tuple[Optional[List[float]], float]:
    n = len(hit)
    if n == 0:
        return None, 1.0
    codes, uniques = pd.factorize(cluster_ids, sort=False)
    n_cl = len(uniques)
    if n_cl < 2:
        return None, 1.0
    pnl_cl = np.bincount(codes, weights=(hit - cost), minlength=n_cl)
    cost_cl = np.bincount(codes, weights=cost, minlength=n_cl)
    idx = rng.integers(0, n_cl, size=(n_boot, n_cl))
    tot_pnl = pnl_cl[idx].sum(axis=1)
    tot_cost = cost_cl[idx].sum(axis=1)
    valid = tot_cost > 0
    if not np.any(valid):
        return None, 1.0
    rois = tot_pnl[valid] / tot_cost[valid]
    lo, hi = np.percentile(rois, [2.5, 97.5])
    p_one = float((np.sum(rois <= 0.0) + 1) / (len(rois) + 1))
    return [round(float(lo), 6), round(float(hi), 6)], round(p_one, 6)


def eval_slice(
    df: pd.DataFrame,
    test_id: str,
    module: str,
    band_label: str,
    description: str,
    rng: np.random.Generator,
    date_col: str = "date",
    game_col: str = "gid",
    ask_col: str = "ask",
    hit_col: str = "hit",
    model_col: Optional[str] = "model_p",
) -> Dict[str, Any]:
    n = len(df)
    if n == 0:
        return {
            "test_id": test_id, "module": module, "band": band_label, "description": description,
            "n": 0, "n_days": 0, "n_games": 0, "date_min": None, "date_max": None, "too_short": True,
            "hit_rate": None, "mean_ask": None, "mean_model_p": None, "hit_minus_ask": None,
            "roi_taker_ceil": None, "roi_taker_exact": None, "roi_maker_ceil": None, "roi_maker_exact": None,
            "date_ci95": None, "game_ci95": None, "p_date": 1.0, "p_game": 1.0, "p_conservative": 1.0,
        }
    hit = df[hit_col].to_numpy(dtype=np.float64)
    ask = df[ask_col].to_numpy(dtype=np.float64)
    dates = df[date_col].astype(str).to_numpy()
    games = df[game_col].astype(str).to_numpy()

    c_tc = ask + fee_taker_ceil(ask)
    c_te = ask + fee_taker_exact(ask)
    c_mc = ask + fee_maker_ceil(ask)
    c_me = ask + fee_maker_exact(ask)

    roi_tc = float(np.sum(hit - c_tc) / np.sum(c_tc))
    roi_te = float(np.sum(hit - c_te) / np.sum(c_te))
    roi_mc = float(np.sum(hit - c_mc) / np.sum(c_mc))
    roi_me = float(np.sum(hit - c_me) / np.sum(c_me))

    date_ci, p_date = clustered_bootstrap_roi(hit, c_tc, dates, rng)
    game_ci, p_game = clustered_bootstrap_roi(hit, c_tc, games, rng)

    n_days = int(pd.Series(dates).nunique())
    n_games = int(pd.Series(games).nunique())
    d_min = str(np.min(dates))
    d_max = str(np.max(dates))

    mean_mp = None
    if model_col and model_col in df.columns and df[model_col].notna().any():
        mean_mp = round(float(df[model_col].dropna().mean()), 5)

    hr = float(np.mean(hit))
    ma = float(np.mean(ask))
    return {
        "test_id": test_id, "module": module, "band": band_label, "description": description,
        "n": int(n), "n_days": n_days, "n_games": n_games, "date_min": d_min, "date_max": d_max,
        "too_short": bool(n_days < 14),
        "hit_rate": round(hr, 5), "mean_ask": round(ma, 5), "mean_model_p": mean_mp,
        "hit_minus_ask": round(hr - ma, 5),
        "roi_taker_ceil": round(roi_tc, 5), "roi_taker_exact": round(roi_te, 5),
        "roi_maker_ceil": round(roi_mc, 5), "roi_maker_exact": round(roi_me, 5),
        "date_ci95": date_ci, "game_ci95": game_ci,
        "p_date": p_date, "p_game": p_game, "p_conservative": round(max(p_date, p_game), 6),
    }


def apply_bh_holm(results: List[Dict[str, Any]]) -> None:
    valid_idx = [i for i, r in enumerate(results) if r["n"] > 0]
    m = len(valid_idx)
    if m == 0:
        return
    pvals = np.array([results[i]["p_conservative"] for i in valid_idx], dtype=np.float64)
    order = np.argsort(pvals)
    bh = np.empty(m, dtype=np.float64)
    prev = 1.0
    for rank_rev in range(m - 1, -1, -1):
        idx = order[rank_rev]
        val = min(prev, pvals[idx] * m / (rank_rev + 1))
        bh[idx] = val
        prev = val
    holm = np.empty(m, dtype=np.float64)
    prev = 0.0
    for rank in range(m):
        idx = order[rank]
        val = max(prev, min(1.0, pvals[idx] * (m - rank)))
        holm[idx] = val
        prev = val
    for pos, i in enumerate(valid_idx):
        results[i]["bh_q"] = round(float(bh[pos]), 6)
        results[i]["holm_q"] = round(float(holm[pos]), 6)
    for r in results:
        if r["n"] == 0:
            r["bh_q"] = 1.0
            r["holm_q"] = 1.0


def load_results_map() -> Dict[str, int]:
    res_map: Dict[str, int] = {}
    with open(ROOT / "research/forward_tracker/results.jsonl") as f:
        for line in f:
            if not line.strip():
                continue
            d = json.loads(line)
            t = d.get("ticker")
            r = str(d.get("result", "")).lower()
            if t and r in ("yes", "no"):
                res_map[t] = 1 if r == "yes" else 0
    return res_map


def load_quote_time_log(res_map: Dict[str, int]) -> pd.DataFrame:
    snaps = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = [
        "snapshot_id", "snapshot_ts_utc", "sport", "series", "market_type",
        "event_ticker", "game_id", "game_date_pt", "ticker", "line", "strike_type",
        "minutes_to_tip", "pregame", "player", "team", "proj_minutes", "injury_status",
        "side", "bid", "ask", "ask_valid", "mid", "model_p_raw", "model_p", "main_line_rank",
    ]
    dfs = []
    for f in snaps:
        try:
            df = pd.read_parquet(f, columns=cols)
            m = df["ticker"].isin(res_map) & df["ask_valid"].fillna(False) & df["pregame"].fillna(False)
            if m.any():
                dfs.append(df.loc[m])
        except Exception:
            continue
    qtl = pd.concat(dfs, ignore_index=True)
    qtl["y_yes"] = qtl["ticker"].map(res_map).astype(np.int8)
    side_lower = qtl["side"].astype(str).str.lower()
    qtl["side"] = side_lower
    qtl["hit"] = np.where(side_lower == "yes", qtl["y_yes"], 1 - qtl["y_yes"]).astype(np.int8)
    qtl["date"] = qtl["game_date_pt"].astype(str)
    qtl["gid"] = qtl["game_id"].fillna(qtl["event_ticker"]).astype(str)
    qtl["ts_utc"] = pd.to_datetime(qtl["snapshot_ts_utc"], format="ISO8601", utc=True, errors="coerce")
    qtl = qtl.sort_values(["ticker", "side", "ts_utc"]).reset_index(drop=True)
    return qtl


def american_to_prob(odds: np.ndarray) -> np.ndarray:
    return np.where(odds > 0, 100.0 / (odds + 100.0), (-odds) / (-odds + 100.0))


def load_odds_hist_steam() -> pd.DataFrame:
    con = sqlite3.connect(f"file:{ROOT / 'data/odds_hist.db'}?mode=ro", uri=True)
    q = """
    SELECT sport, event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price
    FROM prop_lines
    WHERE sport IN ('basketball_nba', 'americanfootball_nfl')
      AND over_price IS NOT NULL AND under_price IS NOT NULL
      AND over_price != 0 AND under_price != 0
    """
    df = pd.read_sql_query(q, con)
    con.close()
    df["commence_dt"] = pd.to_datetime(df["commence_time"], format="ISO8601", utc=True, errors="coerce")
    df["snap_dt"] = pd.to_datetime(df["snapshot_ts"], format="ISO8601", utc=True, errors="coerce")
    df["hours_to_tip"] = (df["commence_dt"] - df["snap_dt"]).dt.total_seconds() / 3600.0
    df = df[df["hours_to_tip"] > 0].copy()
    po = american_to_prob(df["over_price"].to_numpy(dtype=np.float64))
    pu = american_to_prob(df["under_price"].to_numpy(dtype=np.float64))
    tot = po + pu
    df["nv_over"] = np.where(tot > 0, po / tot, np.nan)
    df["nv_under"] = np.where(tot > 0, pu / tot, np.nan)
    df["ask_over"] = po
    df["ask_under"] = pu
    df["date_et"] = (df["commence_dt"] - pd.Timedelta(hours=5)).dt.strftime("%Y-%m-%d")
    df["sport_short"] = np.where(df["sport"] == "basketball_nba", "NBA", "NFL")
    df["player_norm"] = df["player"].astype(str).str.lower().str.replace(r"[^a-z0-9]+", "", regex=True)
    return df


def main() -> None:
    rng = np.random.default_rng(SEED)
    results: List[Dict[str, Any]] = []
    meta: Dict[str, Any] = {
        "experiment": "Exp 308",
        "cos_tag": "CoS-058",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "n_boot": N_BOOT,
        "data_gaps": [],
        "reconciliations": {},
    }

    print("[1/5] Loading results.jsonl & quote_time_log (real Dec 2026 Kalshi quotes)...")
    res_map = load_results_map()
    qtl = load_quote_time_log(res_map)
    meta["qtl_inventory"] = {
        "total_graded_rows": int(len(qtl)),
        "unique_tickers": int(qtl["ticker"].nunique()),
        "date_min": str(qtl["date"].min()),
        "date_max": str(qtl["date"].max()),
        "n_days": int(qtl["date"].nunique()),
        "sports": {k: int(v) for k, v in qtl["sport"].value_counts().items()},
    }
    print("  QTL loaded:", meta["qtl_inventory"])

    qtl_close = qtl.drop_duplicates(subset=["ticker", "side"], keep="last").copy()

    # MODULE 1: RAW MODEL OVERCONFIDENCE AUDIT
    print("[2/5] Running Module 1: Raw Model Overconfidence Audit...")
    qtl_mod = qtl_close[qtl_close["model_p"].notna()].copy()
    qtl_mod["edge_gap"] = qtl_mod["model_p"] - qtl_mod["ask"]

    for lo, hi, blab in BANDS:
        sub = qtl_mod[qtl_mod["ask"].between(lo, hi)]
        results.append(eval_slice(sub, f"M1A_qtl_all_{blab}", "M1_overconfidence", blab,
                                  f"QTL Dec2026 all modeled legs ask in [{lo},{hi}]", rng))
        for thr in [0.75, 0.80, 0.85, 0.90, 0.95]:
            s = sub[sub["model_p"] >= thr]
            results.append(eval_slice(s, f"M1A_qtl_pcal_ge{int(thr*100)}_{blab}", "M1_overconfidence", blab,
                                      f"QTL Dec2026 model_p >= {thr:.2f} (ask in [{lo},{hi}])", rng))
        for thr in [0.85, 0.90, 0.95]:
            s = sub[sub["model_p_raw"] >= thr]
            results.append(eval_slice(s, f"M1A_qtl_praw_ge{int(thr*100)}_{blab}", "M1_overconfidence", blab,
                                      f"QTL Dec2026 model_p_raw >= {thr:.2f} (ask in [{lo},{hi}])", rng, model_col="model_p_raw"))
        for gap in [0.10, 0.15, 0.20, 0.30]:
            s = sub[sub["edge_gap"] >= gap]
            results.append(eval_slice(s, f"M1A_qtl_gap_ge{int(gap*100)}_{blab}", "M1_overconfidence", blab,
                                      f"QTL Dec2026 (model_p - ask) >= +{gap:.2f} (ask in [{lo},{hi}])", rng))
        for sp in ["NBA", "NCAAB", "NHL"]:
            s = sub[(sub["sport"] == sp) & (sub["edge_gap"] >= 0.15)]
            results.append(eval_slice(s, f"M1A_qtl_{sp}_gap15_{blab}", "M1_overconfidence", blab,
                                      f"QTL Dec2026 {sp} (model_p - ask) >= +0.15 (ask in [{lo},{hi}])", rng))

    fwd = pd.read_parquet(ROOT / "research/freebuff_runs/fs_parlay_forward_legs.parquet")
    fwd["date"] = fwd["date"].astype(str)
    fwd["gid"] = fwd["gid"].astype(str)
    fwd["model_p"] = fwd["f_p_model"]
    fwd["edge_gap"] = fwd["model_p"] - fwd["ask"]
    for lo, hi, blab in BANDS:
        sub = fwd[fwd["ask"].between(lo, hi) & fwd["model_p"].notna()]
        results.append(eval_slice(sub, f"M1B_fwd_all_{blab}", "M1_overconfidence", blab,
                                  f"Fwd Oct-Dec2026 Kalshi all modeled legs ask in [{lo},{hi}]", rng))
        for thr in [0.75, 0.80, 0.85, 0.90]:
            s = sub[sub["model_p"] >= thr]
            results.append(eval_slice(s, f"M1B_fwd_p_ge{int(thr*100)}_{blab}", "M1_overconfidence", blab,
                                      f"Fwd Oct-Dec2026 f_p_model >= {thr:.2f} (ask in [{lo},{hi}])", rng))
        for gap in [0.10, 0.15, 0.20, 0.30]:
            s = sub[sub["edge_gap"] >= gap]
            results.append(eval_slice(s, f"M1B_fwd_gap_ge{int(gap*100)}_{blab}", "M1_overconfidence", blab,
                                      f"Fwd Oct-Dec2026 (f_p_model - ask) >= +{gap:.2f} (ask in [{lo},{hi}])", rng))

    # MODULE 2: MECHANISM A / CoS-058(b) — STALE KALSHI ASKS & <1h REPRICING LAG
    print("[3/5] Running Module 2: Mechanism A (Stale Asks, Sharp-Book Steam, <1h Repricing Lag)...")
    qtl_first = qtl.drop_duplicates(subset=["ticker", "side"], keep="first")[["ticker", "side", "mid", "ask", "minutes_to_tip"]].rename(
        columns={"mid": "mid_first", "ask": "ask_first", "minutes_to_tip": "mtt_first"}
    )
    qtl_steam = qtl_close.merge(qtl_first, on=["ticker", "side"], how="left")
    qtl_steam["mid_drift"] = qtl_steam["mid"] - qtl_steam["mid_first"]

    for lo, hi, blab in BANDS:
        sub = qtl_steam[qtl_steam["ask"].between(lo, hi) & (qtl_steam["minutes_to_tip"] <= 60) & (qtl_steam["mtt_first"] >= 120)]
        for dthr in [0.03, 0.05, 0.08]:
            s = sub[sub["mid_drift"] >= dthr]
            results.append(eval_slice(s, f"M2B_qtl_steam_1h_ge{int(dthr*100)}c_{blab}", "M2_stale_steam", blab,
                                      f"QTL Dec2026 <1h pre-tip Kalshi steam (mid_close - mid_early >= +{int(dthr*100)}c)", rng))

    qtl["prev_ask"] = qtl.groupby(["ticker", "side"])["ask"].shift(1)
    qtl["prev_mp"] = qtl.groupby(["ticker", "side"])["model_p"].shift(1)
    qtl["d_ask"] = qtl["ask"] - qtl["prev_ask"]
    qtl["d_mp"] = qtl["model_p"] - qtl["prev_mp"]

    for lo, hi, blab in BANDS:
        for dmp in [0.05, 0.10]:
            trig = qtl[
                qtl["ask"].between(lo, hi) & (qtl["d_mp"] >= dmp) & (qtl["d_ask"].abs() <= 0.01) & (qtl["minutes_to_tip"] <= 240)
            ].drop_duplicates(subset=["ticker", "side"], keep="first")
            results.append(eval_slice(trig, f"M2B_qtl_mpjump{int(dmp*100)}c_staleask_4h_{blab}", "M2_stale_steam", blab,
                                      f"QTL Dec2026 <4h model_p jump >= +{int(dmp*100)}c while Kalshi |d_ask| <= 1c", rng))
            trig1h = qtl[
                qtl["ask"].between(lo, hi) & (qtl["d_mp"] >= dmp) & (qtl["d_ask"].abs() <= 0.01) & (qtl["minutes_to_tip"] <= 60)
            ].drop_duplicates(subset=["ticker", "side"], keep="first")
            results.append(eval_slice(trig1h, f"M2B_qtl_mpjump{int(dmp*100)}c_staleask_1h_{blab}", "M2_stale_steam", blab,
                                      f"QTL Dec2026 <1h model_p jump >= +{int(dmp*100)}c while Kalshi |d_ask| <= 1c", rng))

    print("  Loading odds_hist.db?mode=ro & fs_parlay_legs.parquet for multi-season WF OOS...")
    oh = load_odds_hist_steam()
    oh_1h = oh[oh["hours_to_tip"] <= 1.0].sort_values("snap_dt").drop_duplicates(
        subset=["sport_short", "date_et", "market", "player_norm", "line", "book"], keep="last"
    )
    oh_early = oh[oh["hours_to_tip"].between(2.0, 12.0)].sort_values("snap_dt").drop_duplicates(
        subset=["sport_short", "date_et", "market", "player_norm", "line", "book"], keep="first"
    )
    gcols = ["sport_short", "date_et", "market", "player_norm", "line"]
    agg_1h = oh_1h.groupby(gcols, as_index=False).agg(
        nv_over_1h=("nv_over", "mean"), nv_under_1h=("nv_under", "mean"),
        max_nv_over_1h=("nv_over", "max"), min_nv_over_1h=("nv_over", "min"),
        min_ask_over_1h=("ask_over", "min"), min_ask_under_1h=("ask_under", "min"),
        n_books_1h=("book", "nunique"),
    )
    agg_early = oh_early.groupby(gcols, as_index=False).agg(
        nv_over_early=("nv_over", "mean"), nv_under_early=("nv_under", "mean"),
    )
    oh_panel = agg_1h.merge(agg_early, on=gcols, how="left")
    oh_panel["steam_over"] = oh_panel["nv_over_1h"] - oh_panel["nv_over_early"]
    oh_panel["steam_under"] = oh_panel["nv_under_1h"] - oh_panel["nv_under_early"]

    legs_cols = [
        "sport", "season", "date", "gid", "player_key", "market", "side", "line",
        "alt_dist", "ask", "fair", "hit", "price_source", "f_mean", "f_sd",
        "f_p_model", "f_backup", "f_target_share", "f_snap", "f_ewm5_usage", "f_b2b",
    ]
    legs = pd.read_parquet(ROOT / "research/freebuff_runs/fs_parlay_legs.parquet", columns=legs_cols)
    legs["date"] = legs["date"].astype(str)
    legs["gid"] = legs["gid"].astype(str)
    mmdd = legs["date"].str.slice(5, 10)
    legs = legs[~mmdd.isin(["11-28", "11-29"])].copy()
    legs["player_norm"] = legs["player_key"].astype(str).str.lower().str.replace(r"[^a-z0-9]+", "", regex=True)

    mkt_map = {
        "player_points": "player_points", "player_rebounds": "player_rebounds",
        "player_assists": "player_assists", "player_threes": "player_threes",
        "player_pass_yds": "player_pass_yds", "player_rush_yds": "player_rush_yds",
        "player_reception_yds": "player_reception_yds", "player_receptions": "player_receptions",
        "pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
        "threes": "player_threes", "fg3m": "player_threes",
    }
    legs["oh_market"] = legs["market"].map(lambda x: mkt_map.get(str(x), str(x)))

    real_legs = legs[legs["price_source"].isin(["book_contract", "consensus_main"]) & legs["sport"].isin(["NBA", "NFL"])].copy()
    matched = real_legs.merge(
        oh_panel,
        left_on=["sport", "date", "oh_market", "player_norm", "line"],
        right_on=["sport_short", "date_et", "market", "player_norm", "line"],
        how="inner",
    )
    is_yes = matched["side"].astype(str).str.upper() == "YES"
    matched["steam_side"] = np.where(is_yes, matched["steam_over"], matched["steam_under"])
    matched["nv_1h_side"] = np.where(is_yes, matched["nv_over_1h"], matched["nv_under_1h"])
    matched["best_stale_ask"] = np.where(is_yes, matched["min_ask_over_1h"], matched["min_ask_under_1h"])
    matched["stale_lag_gap"] = matched["nv_1h_side"] - matched["best_stale_ask"]
    meta["odds_hist_matched"] = {
        "n_rows": int(len(matched)),
        "sports": {k: int(v) for k, v in matched["sport"].value_counts().items()},
        "seasons": {k: int(v) for k, v in matched["season"].value_counts().items()},
    }
    print("  odds_hist matched:", meta["odds_hist_matched"])

    for fold_name, test_season in [("F1_2425", "2024-25"), ("F2_2526", "2025-26")]:
        mf = matched[matched["season"] == test_season]
        for lo, hi, blab in BANDS:
            s_steam = mf[mf["ask"].between(lo, hi) & (mf["steam_side"] >= 0.04) & (mf["n_books_1h"] >= 3)]
            results.append(eval_slice(s_steam, f"M2A_wf_{fold_name}_steam4c_{blab}", "M2_stale_steam", blab,
                                      f"WF {fold_name} NBA/NFL <1h steam >= +4c at consensus/book ask", rng, model_col="nv_1h_side"))
            s_lag = mf[mf["best_stale_ask"].between(lo, hi) & (mf["stale_lag_gap"] >= 0.03) & (mf["n_books_1h"] >= 4)]
            results.append(eval_slice(s_lag, f"M2A_wf_{fold_name}_stalelag3c_{blab}", "M2_stale_steam", blab,
                                      f"WF {fold_name} NBA/NFL <1h stale-book lag (nv_1h - min_ask >= +3c, >=4 books)",
                                      rng, ask_col="best_stale_ask", model_col="nv_1h_side"))

    # MODULE 3: MECHANISM B / CoS-058(a) — INJURY / LINEUP / GOALIE SHOCKS
    print("[4/5] Running Module 3: Mechanism B (Injury / Lineup / Goalie Shocks)...")
    qtl_nba = qtl[qtl["sport"] == "NBA"].copy()
    qtl_nba["prev_pm"] = qtl_nba.groupby(["ticker", "side"])["proj_minutes"].shift(1)
    qtl_nba["d_pm"] = qtl_nba["proj_minutes"] - qtl_nba["prev_pm"]

    for lo, hi, blab in BANDS:
        for dpm in [3.0, 5.0]:
            s_all = qtl_nba[(qtl_nba["side"] == "yes") & qtl_nba["ask"].between(lo, hi) & (qtl_nba["d_pm"] >= dpm)].drop_duplicates(subset=["ticker", "side"], keep="first")
            results.append(eval_slice(s_all, f"M3A_qtl_nba_dpm{int(dpm)}_all_{blab}", "M3_injury_shock", blab,
                                      f"QTL Dec2026 NBA YES proj_minutes jump >= +{int(dpm)}m (all)", rng))
            s_stale = qtl_nba[(qtl_nba["side"] == "yes") & qtl_nba["ask"].between(lo, hi) & (qtl_nba["d_pm"] >= dpm) & (qtl_nba["d_ask"].abs() <= 0.01)].drop_duplicates(subset=["ticker", "side"], keep="first")
            results.append(eval_slice(s_stale, f"M3A_qtl_nba_dpm{int(dpm)}_staleask_{blab}", "M3_injury_shock", blab,
                                      f"QTL Dec2026 NBA YES proj_minutes jump >= +{int(dpm)}m while |d_ask| <= 1c", rng))
        s_drop = qtl_nba[(qtl_nba["side"] == "no") & qtl_nba["ask"].between(lo, hi) & (qtl_nba["d_pm"] <= -3.0) & (qtl_nba["d_ask"].abs() <= 0.01)].drop_duplicates(subset=["ticker", "side"], keep="first")
        results.append(eval_slice(s_drop, f"M3A_qtl_nba_dpmdrop3_no_stale_{blab}", "M3_injury_shock", blab,
                                  "QTL Dec2026 NBA NO proj_minutes drop <= -3m while |d_ask| <= 1c", rng))

    p_inj = qtl_nba[["gid", "team", "player", "ts_utc", "injury_status"]].drop_duplicates().sort_values(["gid", "team", "player", "ts_utc"])
    p_inj["prev_inj"] = p_inj.groupby(["gid", "team", "player"])["injury_status"].shift(1)
    out_flips = p_inj[(p_inj["injury_status"] == "Out") & (p_inj["prev_inj"].notna()) & (p_inj["prev_inj"] != "Out")]
    out_events = out_flips.groupby(["gid", "team"], as_index=False)["ts_utc"].min().rename(columns={"ts_utc": "out_flip_ts"})
    if len(out_events) > 0:
        qtl_tm = qtl_nba.merge(out_events, on=["gid", "team"], how="inner")
        dt_min = (qtl_tm["ts_utc"] - qtl_tm["out_flip_ts"]).dt.total_seconds() / 60.0
        tm_trig = qtl_tm[(qtl_tm["side"] == "yes") & (qtl_tm["injury_status"] != "Out") & dt_min.between(0, 90) & (qtl_tm["d_ask"].abs() <= 0.01)].drop_duplicates(subset=["ticker", "side"], keep="first")
        for lo, hi, blab in BANDS:
            results.append(eval_slice(tm_trig[tm_trig["ask"].between(lo, hi)], f"M3A_qtl_nba_teammate_out_stale_{blab}", "M3_injury_shock", blab,
                                      "QTL Dec2026 NBA YES active teammate <=90m post-OUT flip & |d_ask| <= 1c", rng))
    else:
        meta["data_gaps"].append("quote_time_log had 0 intra-day player injury_status transitions to Out in graded NBA games.")

    for fold_name, test_season in [("F1_2425", "2024-25"), ("F2_2526", "2025-26")]:
        nhl_f = legs[(legs["sport"] == "NHL") & (legs["season"] == test_season) & (legs["price_source"] == "book_contract")]
        for lo, hi, blab in BANDS:
            s_bk = nhl_f[nhl_f["ask"].between(lo, hi) & (nhl_f["f_backup"] == 1) & (nhl_f["side"].str.upper() == "YES")]
            results.append(eval_slice(s_bk, f"M3B_wf_{fold_name}_nhl_backup_yes_{blab}", "M3_injury_shock", blab,
                                      f"WF {fold_name} NHL book_contract YES vs backup goalie (f_backup==1)", rng, model_col="f_p_model"))

    meta["data_gaps"].append(
        "No Dec 2026 real Kalshi pre-reprice goalie-confirmation snapshots for NHL game/SOG/saves (quote_time_log graded NHL has KXNHLPTS only) "
        "and 0 graded NFL tickers in forward_tracker/results.jsonl for quote_time_log (NFL pregame quotes exist but lacked settlement rows)."
    )

    # MODULE 4: MECHANISM C / CoS-058(a)+(c) — BROKEN LADDERS, STALE ALT-LINES & NON-LINEAR TAILS
    print("[5/5] Running Module 4: Mechanism C (Broken Ladders, Stale Alt-Lines, Non-Linear Tails)...")
    qtl_c = qtl_close.copy()
    qtl_c["ladder_key"] = qtl_c["event_ticker"].astype(str) + "|" + qtl_c["series"].astype(str) + "|" + qtl_c["player"].fillna("").astype(str)
    lad_yes = qtl_c[(qtl_c["side"] == "yes") & qtl_c["line"].notna()].sort_values(["ladder_key", "line"]).copy()
    lad_no = qtl_c[(qtl_c["side"] == "no") & qtl_c["line"].notna()].sort_values(["ladder_key", "line"]).copy()

    lad_yes["next_ask"] = lad_yes.groupby("ladder_key")["ask"].shift(-1)
    lad_yes["prev_line"] = lad_yes.groupby("ladder_key")["line"].shift(1)
    lad_yes["next_line"] = lad_yes.groupby("ladder_key")["line"].shift(-1)
    lad_yes["prev_mid"] = lad_yes.groupby("ladder_key")["mid"].shift(1)
    lad_yes["next_mid"] = lad_yes.groupby("ladder_key")["mid"].shift(-1)
    denom = lad_yes["next_line"] - lad_yes["prev_line"]
    w = np.where(denom > 0, (lad_yes["line"] - lad_yes["prev_line"]) / denom, np.nan)
    lad_yes["interp_mid"] = lad_yes["prev_mid"] + w * (lad_yes["next_mid"] - lad_yes["prev_mid"])
    lad_yes["kink_edge"] = lad_yes["interp_mid"] - lad_yes["ask"]
    lad_yes["mono_viol"] = lad_yes["next_ask"].notna() & (lad_yes["ask"] <= lad_yes["next_ask"])

    lad_no["prev_ask"] = lad_no.groupby("ladder_key")["ask"].shift(1)
    lad_no["prev_line"] = lad_no.groupby("ladder_key")["line"].shift(1)
    lad_no["next_line"] = lad_no.groupby("ladder_key")["line"].shift(-1)
    lad_no["prev_mid"] = lad_no.groupby("ladder_key")["mid"].shift(1)
    lad_no["next_mid"] = lad_no.groupby("ladder_key")["mid"].shift(-1)
    denom_n = lad_no["next_line"] - lad_no["prev_line"]
    w_n = np.where(denom_n > 0, (lad_no["line"] - lad_no["prev_line"]) / denom_n, np.nan)
    lad_no["interp_mid"] = lad_no["prev_mid"] + w_n * (lad_no["next_mid"] - lad_no["prev_mid"])
    lad_no["kink_edge"] = lad_no["interp_mid"] - lad_no["ask"]
    lad_no["mono_viol"] = lad_no["prev_ask"].notna() & (lad_no["ask"] <= lad_no["prev_ask"])

    lad_all = pd.concat([lad_yes, lad_no], ignore_index=True)

    for lo, hi, blab in BANDS:
        s_mono = lad_all[lad_all["ask"].between(lo, hi) & lad_all["mono_viol"]]
        results.append(eval_slice(s_mono, f"M4A_qtl_broken_mono_{blab}", "M4_ladders_tails", blab,
                                  "QTL Dec2026 broken ladder monotonicity (strictly dominated neighbor ask)", rng, model_col="interp_mid"))
        for kthr in [0.03, 0.05]:
            s_kink = lad_all[lad_all["ask"].between(lo, hi) & (lad_all["kink_edge"] >= kthr)]
            results.append(eval_slice(s_kink, f"M4A_qtl_kink_ge{int(kthr*100)}c_{blab}", "M4_ladders_tails", blab,
                                      f"QTL Dec2026 off-curve rung (neighbor interp_mid - ask >= +{int(kthr*100)}c)", rng, model_col="interp_mid"))

    qtl["ladder_key"] = qtl["event_ticker"].astype(str) + "|" + qtl["series"].astype(str) + "|" + qtl["player"].fillna("").astype(str)
    main_rows = qtl[qtl["main_line_rank"] == 1][["snapshot_id", "ladder_key", "side", "mid", "ts_utc"]].drop_duplicates(
        subset=["snapshot_id", "ladder_key", "side"]
    ).sort_values(["ladder_key", "side", "ts_utc"])
    main_rows["prev_main_mid"] = main_rows.groupby(["ladder_key", "side"])["mid"].shift(1)
    main_rows["d_main_mid"] = main_rows["mid"] - main_rows["prev_main_mid"]
    main_moves = main_rows[main_rows["d_main_mid"] >= 0.03][["snapshot_id", "ladder_key", "side", "d_main_mid"]]

    alt_rows = qtl[qtl["main_line_rank"].notna() & (qtl["main_line_rank"] >= 2)].merge(
        main_moves, on=["snapshot_id", "ladder_key", "side"], how="inner"
    )
    for lo, hi, blab in BANDS:
        for mthr in [0.03, 0.05]:
            s_stale_alt = alt_rows[alt_rows["ask"].between(lo, hi) & (alt_rows["d_main_mid"] >= mthr) & (alt_rows["d_ask"].abs() <= 0.01)].drop_duplicates(subset=["ticker", "side"], keep="first")
            results.append(eval_slice(s_stale_alt, f"M4A_qtl_stale_alt_mainmove{int(mthr*100)}c_{blab}", "M4_ladders_tails", blab,
                                      f"QTL Dec2026 stale alt rung (|d_ask|<=1c) after main rung moved >= +{int(mthr*100)}c", rng))

    for lo, hi, blab in BANDS:
        nba_alt = qtl_close[(qtl_close["sport"] == "NBA") & (qtl_close["main_line_rank"] >= 2) & qtl_close["ask"].between(lo, hi)]
        results.append(eval_slice(nba_alt[nba_alt["side"] == "no"], f"M4B_qtl_nba_alt_no_{blab}", "M4_ladders_tails", blab,
                                  "QTL Dec2026 NBA alt-line props NO side (skewed/discrete tail test)", rng))
        results.append(eval_slice(nba_alt[nba_alt["side"] == "yes"], f"M4B_qtl_nba_alt_yes_{blab}", "M4_ladders_tails", blab,
                                  "QTL Dec2026 NBA alt-line props YES side (skewed/discrete tail test)", rng))
        cbb_alt = qtl_close[qtl_close["series"].isin(["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]) & (qtl_close["main_line_rank"] >= 2) & qtl_close["ask"].between(lo, hi)]
        results.append(eval_slice(cbb_alt, f"M4B_qtl_ncaab_alt_sp_tot_{blab}", "M4_ladders_tails", blab,
                                  "QTL Dec2026 NCAAB alt spreads & totals (fat-tail check)", rng))

    alt_legs = legs[legs["price_source"].isin(["book_contract", "book_game_contract"]) & (legs["alt_dist"].abs() > 0) & legs["f_mean"].notna() & (legs["f_sd"] > 0)].copy()
    if len(alt_legs) > 0:
        z = (alt_legs["line"].to_numpy() - alt_legs["f_mean"].to_numpy()) / alt_legs["f_sd"].to_numpy()
        p_norm_over = np.array([0.5 * math.erfc(val / math.sqrt(2.0)) for val in z])
        is_y = alt_legs["side"].astype(str).str.upper().to_numpy() == "YES"
        alt_legs["p_gauss"] = np.where(is_y, p_norm_over, 1.0 - p_norm_over)
        alt_legs["gauss_gap"] = alt_legs["p_gauss"] - alt_legs["ask"]
        for fold_name, test_season in [("F1_2425", "2024-25"), ("F2_2526", "2025-26")]:
            af = alt_legs[alt_legs["season"] == test_season]
            for lo, hi, blab in BANDS:
                s_g = af[af["ask"].between(lo, hi) & (af["gauss_gap"] >= 0.05)]
                results.append(eval_slice(s_g, f"M4B_wf_{fold_name}_alt_gauss_gap5c_{blab}", "M4_ladders_tails", blab,
                                          f"WF {fold_name} alt-line book_contract where Gaussian p - ask >= +5c", rng, model_col="p_gauss"))
    else:
        meta["data_gaps"].append("No alt_dist != 0 rows with book_contract/book_game_contract & f_mean/f_sd in fs_parlay_legs.")

    apply_bh_holm(results)

    meta["reconciliations"] = {
        "FBQ-296": "NFL <1h pre-kickoff conformal abstain (ask in [0.45, 0.80]): F1 n=811 ROI +10.79% [+2.25%, +19.39%] q=0.011; F2 n=838 ROI +15.30% q=0.004 (uses ask_proxy = window consensus nv + recorded markup; 0 Dec 2026 real NFL Kalshi ask rows).",
        "FBQ-311": "NFL <90m post-inactives forensics inside FBQ-296: WR & NO legs drive edge, ask-gap cushion 20-44c (historical ask_proxy, no Dec 2026 real NFL Kalshi settlement sample).",
        "Sweep4_H4_H8": "NCAAB Dec 1-14 real Kalshi (n=526 games): H8 exact-line DK vs Kalshi >=2c gap near tip DEAD (0/9 hits, <0.4% trigger rate); H4 steam-chasing at close NO EDGE (-3.51% YES / -3.68% NO); even clairvoyant early entry Ex still -1.59% / -1.16% after fees.",
        "NFL_Specialist_ce64566d0": "Only 2 RB1-out cases with backup Kalshi quotes in NFL history (KC wk10 Emmett Johnson 20+ rush yds moved 0.66->0.93 >25h pre-kickoff, ~20-60m window; HOU wk11 no stale ask). RB2 10+ rush yds hits 87.5% (n=56) on RB1-out, RB2 1+ rec 73.2%, wind unders 55%. Recommends Dec 24-28 2m shadow logger.",
        "NBA_Specialist_cad54f6e3": "1-min Kalshi candlestick lag audit (924 team tickers, 9 team-games Dec 17-22): star scratches (WSH A. Davis OUT, MIL Herro+LeVert OUT Dec 18) have 0-2 min stale window (closed before median 7.0m PDF detection), post-shock asks topped at 0.56-0.78 (never 85%+). Role-player scratches: 0 to +1c median teammate move. Thin alt strikes have phantom asks (require spread <=5-6c); scratched player YES settles scalar at fair price on DNP.",
        "NHL_Specialist_d2f7f1f78": "Scratched NHL players are NOT a NO lock (NHLPLAYERSTAT settles scalar at last fair price on DNP; 19/1000 KXNHLPTS & 17/1000 KXNHLAST settled scalar, 10/10 checked were DNPs). No pregame NHL shock turns 0.35-0.70 into 85-95% lock (goalie shocks ~2-3pp; KXNHLSOG 404).",
    }
    meta["n_tests_total"] = len(results)
    meta["n_tests_nonempty"] = sum(1 for r in results if r["n"] > 0)

    payload = {"meta": meta, "results": results}
    OUT_JSON.write_text(json.dumps(payload, indent=2))

    lines = [
        "# Exp 308 (CoS-058): Hidden Lock Selection & Execution Strategies (0.35-0.65 & 0.35-0.70 Ask Bands)",
        "",
        f"- **Generated (UTC):** {meta['generated_utc']}",
        f"- **Tests run:** {meta['n_tests_total']} total ({meta['n_tests_nonempty']} non-empty; BH & Holm applied across full family of {meta['n_tests_nonempty']} tests; B={N_BOOT} date- & game-clustered bootstraps, seed={SEED}).",
        f"- **Real Dec 2026 Kalshi Inventory (quote_time_log + results.jsonl):** {meta['qtl_inventory']['total_graded_rows']:,} graded pregame rows, {meta['qtl_inventory']['unique_tickers']:,} unique tickers, {meta['qtl_inventory']['date_min']}..{meta['qtl_inventory']['date_max']} (n_days={meta['qtl_inventory']['n_days']}).",
        "",
        "## Summary Table (All Non-Empty Tests)",
        "",
        "| Test ID | Band | Dates | Days | n | Games | Hit % | Ask % | Model % | Hit-Ask | ROI (Taker Ceil) | ROI (Taker Exact) | ROI (Maker Ceil) | Date 95% CI | Game 95% CI | BH q | Holm q | Flag |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|",
    ]
    for r in results:
        if r["n"] == 0:
            continue
        mp = f"{r['mean_model_p']*100:.1f}%" if r["mean_model_p"] is not None else "—"
        dci = f"[{r['date_ci95'][0]*100:+.2f}%, {r['date_ci95'][1]*100:+.2f}%]" if r["date_ci95"] else "—"
        gci = f"[{r['game_ci95'][0]*100:+.2f}%, {r['game_ci95'][1]*100:+.2f}%]" if r["game_ci95"] else "—"
        flag = "TOO SHORT" if r["too_short"] else ""
        lines.append(
            f"| {r['test_id']} | {r['band']} | {r['date_min']}..{r['date_max']} | {r['n_days']} | {r['n']} | {r['n_games']} "
            f"| {r['hit_rate']*100:.2f}% | {r['mean_ask']*100:.2f}% | {mp} | {r['hit_minus_ask']*100:+.2f}pp "
            f"| {r['roi_taker_ceil']*100:+.2f}% | {r['roi_taker_exact']*100:+.2f}% | {r['roi_maker_ceil']*100:+.2f}% "
            f"| {dci} | {gci} | {r['bh_q']:.4f} | {r['holm_q']:.4f} | {flag} |"
        )
    lines += ["", "## Data Gaps", ""]
    for g in meta["data_gaps"]:
        lines.append(f"- {g}")
    OUT_MD.write_text("\n".join(lines) + "\n")
    print(f"DONE! Wrote {OUT_JSON} and {OUT_MD} ({meta['n_tests_nonempty']} non-empty tests).")


if __name__ == "__main__":
    main()
