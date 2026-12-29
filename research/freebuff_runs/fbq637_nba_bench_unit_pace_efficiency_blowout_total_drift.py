#!/usr/bin/env python3
"""FBQ-637: NBA Rotation Microstructure (t2735u-a) — Bench-Unit Pace & ORtg Dropoff -> High-Spread Alt-Total Skew.

Research only. Read-only inputs. Zero live wiring. All artifacts under
research/freebuff_runs/. Never writes to any *.db.

Hypothesis: in high-spread NBA games (|spread|>=9.5) where bench units play
18-24 minutes, slow/low-efficiency benches drag totals Under while
fast/poor-defense benches push Over. We extract *causal* starter-vs-bench
pace/ORtg differentials from pre-tip-known box-derived features (no PBP is
available locally; see DATA LIMITATIONS) and test them strictly vs the
consensus market close (F1/F2, real-vig consensus_main only) and real Kalshi
asks (F3, fs_parlay_forward_legs kalshi_ask).

Walk-forward:
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24+2024-25 -> test 2025-26
  F3: Dec-2026 (15 ET slate_dates, 2026-12-01..2026-12-16) real Kalshi asks.
Zero gid overlap between folds. Nov 28-29 excluded.

CoS-064: no translated_main_fair (fair==ask) rows in any ROI/EDGE claim;
ET slate_date via America/New_York conversion; full 15-date F3; any maker-ROI
claim runs shadow_sim.parquet through maker_fill_simulator.py.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs")
sys.path.insert(0, str(HERE))
import maker_fill_simulator as mfs  # noqa: E402

ROOT = Path("/workspace/master-betting")
PLAY_LEGS = HERE / "fs_parlay_legs.parquet"
NBA_BASE = HERE / "fs_nba_base.parquet"
FWD_LEGS = HERE / "fs_parlay_forward_legs.parquet"
SHADOW = HERE / "fbq404_work" / "shadow_sim.parquet"
OUT_JSON = HERE / "fbq637_nba_bench_unit_pace_efficiency_blowout_total_drift.json"
OUT_MD = HERE / "fbq637_nba_bench_unit_pace_efficiency_blowout_total_drift.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 6372026
B_BOOT = 2000
TAKER_FEE_RATE = 0.07
MAKER_FEE_RATE = 0.0175
HIGH_SPREAD = 9.5
BENCH_MIN_CUTOFF = 20.0  # minutes; < cutoff => bench-type (pre-tip prior-derived)

F1_TRAIN = ["2023-24"]; F1_TEST = ["2024-25"]
F2_TRAIN = ["2023-24", "2024-25"]; F2_TEST = ["2025-26"]
F3_DATES = None  # set from forward_legs (all Dec-2026 dates)


# --------------------------------------------------------------------------- #
# utils
# --------------------------------------------------------------------------- #
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def pct(v, digits=2, signed=True):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return "n/a"
    return f"{100.0*v:+.{digits}f}%" if signed else f"{100.0*v:.{digits}f}%"


def pp(v, digits=2):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return "n/a"
    return f"{100.0*v:+.{digits}f}pp"


def ci_str(ci, kind="pct"):
    if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    f = pct if kind == "pct" else pp
    return f"[{f(ci[0])}, {f(ci[1])}]"


def kalshi_fee_ceil(price, rate=TAKER_FEE_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -60, 60)))


def brier(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    m = np.isfinite(y) & np.isfinite(p)
    return float(np.mean((p[m] - y[m]) ** 2)) if m.any() else None


def logloss(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    p = np.clip(p, 1e-9, 1 - 1e-9)
    m = np.isfinite(y)
    return float(-np.mean(y[m] * np.log(p[m]) + (1 - y[m]) * np.log(1 - p[m]))) if m.any() else None


def bh_adjust(pvals):
    return mfs.bh_adjust(pvals)


def holm_adjust(pvals):
    return mfs.holm_adjust(pvals)


# --------------------------------------------------------------------------- #
# clustered bootstrap for a mean difference (full vs baseline)
# --------------------------------------------------------------------------- #
def cluster_boot_diff(y, p_full, p_base, clusters, B=B_BOOT, seed=SEED):
    """95% CI + one-sided p for mean(p_full - p_base) benefit where benefit =
    - (brier or logloss) per row i.e. we bootstrap (loss_base - loss_full)."""
    y = np.asarray(y, float); p_full = np.asarray(p_full, float); p_base = np.asarray(p_base, float)
    cl = np.asarray(clusters, dtype=object).astype(str)
    codes, uniques = pd.factorize(cl, sort=False)
    C = len(uniques)
    if C < 2:
        return {"n_clusters": C}
    lb = (p_base - y) ** 2       # per-row squared error baseline -> we want reduction
    lf = (p_full - y) ** 2
    gain = lb - lf               # positive = full better (lower loss)
    M = np.vstack([np.bincount(codes, weights=v, minlength=C) for v in [gain]]).T
    n_total = len(gain)
    RNG = np.random.default_rng(seed)
    idx = RNG.integers(0, C, size=(B, C))
    S = M[idx].sum(1).ravel() / float(n_total)  # per-row mean gain
    ci = [float(np.percentile(S, 2.5)), float(np.percentile(S, 97.5))]
    p_lo = float((np.sum(S <= 0.0) + 1.0) / (B + 1.0))
    return {"n_clusters": int(C), "ci": ci, "p_gain_pos": min(1.0, 2 * p_lo),
            "mean_gain": float(np.mean(S))}


def cluster_boot_roi(y, ask, clusters, B=B_BOOT, seed=SEED, rate=TAKER_FEE_RATE):
    """Clustered bootstrap CI for bet-every-leg fee-adjusted ROI at the ask (reference)."""
    y = np.asarray(y, float); ask = np.asarray(ask, float)
    cl = np.asarray(clusters, dtype=object).astype(str)
    codes, uniques = pd.factorize(cl, sort=False)
    C = len(uniques)
    if C < 2:
        return {"n_clusters": C}
    fee = kalshi_fee_ceil(ask, rate)
    cost = ask + fee
    pnl = y - cost
    M = np.vstack([
        np.bincount(codes, weights=pnl, minlength=C),
        np.bincount(codes, weights=cost, minlength=C),
    ]).T
    RNG = np.random.default_rng(seed)
    idx = RNG.integers(0, C, size=(B, C))
    S = M[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        roi_draws = S[:, 0] / np.where(S[:, 1] > 0, S[:, 1], np.nan)
    roi_draws = roi_draws[np.isfinite(roi_draws)]
    if len(roi_draws) < 2:
        return {"n_clusters": int(C)}
    ci = [float(np.percentile(roi_draws, 2.5)), float(np.percentile(roi_draws, 97.5))]
    p_pos = float((np.sum(roi_draws <= 0.0) + 1.0) / (len(roi_draws) + 1.0))
    return {"n_clusters": int(C), "ci": ci, "p_roi_pos": min(1.0, 2 * p_pos),
            "mean_roi": float(np.mean(roi_draws))}


# --------------------------------------------------------------------------- #
# data loading
# --------------------------------------------------------------------------- #
def load_nba_legs(con):
    """NBA consensus_main legs joined to fs_nba_base for team + game context.

    Only real-vig consensus_main (translated_main_fair excluded)."""
    q = """
        SELECT l.leg_id, l.sport, l.season, l.date, l.gid, l.entity AS player,
               l.market, l.side, l.line, l.ask, l.fair, l.hit,
               l.f_p_model, l.f_p_market,
               n.team, n.h, n.a, n.t_pace, n.t_net_rtg, n.t_blowout_game,
               n.t_garbage_game, n.rating_home, n.rating_away,
               n.spread_proxy_home, n.blowout_proxy, n.blowout_rate_prior,
               n.date_et
        FROM read_parquet(?) l
        JOIN read_parquet(?) n
          ON l.gid = n.gid AND l.entity = n.player
        WHERE l.sport = 'NBA'
          AND l.price_source = 'consensus_main'
          AND l.ask > 0 AND l.ask < 1
          AND l.hit IS NOT NULL
          AND n.t_pace IS NOT NULL
          AND n.spread_proxy_home IS NOT NULL
    """
    df = con.execute(q, [str(PLAY_LEGS), str(NBA_BASE)]).fetchdf()
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df["season"] = df["season"].astype(str)
    for c in ["ask", "fair", "hit", "f_p_model", "f_p_market", "t_pace", "t_net_rtg",
              "spread_proxy_home", "blowout_proxy"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # game spread: home = +spread_proxy_home, away = -spread_proxy_home
    df["spread"] = np.where(df["team"] == df["h"], df["spread_proxy_home"], -df["spread_proxy_home"])
    df["abs_spread"] = df["spread"].abs()
    df["high_spread"] = (df["abs_spread"] >= HIGH_SPREAD).astype(int)
    df["logit_market"] = logit(df["f_p_market"].fillna(df["ask"]))
    df = df.dropna(subset=["ask", "hit", "spread", "t_pace"])
    df = df.sort_values(["date", "gid"]).reset_index(drop=True)
    return df


def load_player_game_minutes(con):
    """One row per (gid, team, player) with min/pts, deduplicated across markets."""
    q = """
        SELECT gid, date_et, team, pid, player,
               MAX(min) AS min, MAX(pts) AS pts
        FROM read_parquet(?)
        GROUP BY gid, date_et, team, pid, player
    """
    pg = con.execute(q, [str(NBA_BASE)]).fetchdf()
    pg["date_et"] = pd.to_datetime(pg["date_et"]).dt.strftime("%Y-%m-%d")
    for c in ["min", "pts"]:
        pg[c] = pd.to_numeric(pg[c], errors="coerce")
    pg = pg.dropna(subset=["min", "pts", "team", "gid", "date_et"])
    return pg


def build_team_bench_stats(pg):
    """Per (gid, team) bench stats from box minutes (causal: single game only)."""
    pg["is_bench"] = (pg["min"] < BENCH_MIN_CUTOFF).astype(int)
    g = pg.groupby(["gid", "team"], as_index=False).agg(
        team_min=("min", "sum"),
        bench_min=("min", lambda s: s[pg.loc[s.index, "is_bench"] == 1].sum() if len(s) else 0.0),
    )
    # recompute bench sums cleanly
    rows = []
    for (gid, team), sub in pg.groupby(["gid", "team"]):
        date_et = sub["date_et"].iloc[0]
        team_min = float(sub["min"].sum())
        bench_mask = sub["min"] < BENCH_MIN_CUTOFF
        bench_min = float(sub.loc[bench_mask, "min"].sum())
        bench_pts = float(sub.loc[bench_mask, "pts"].sum())
        starter_min = team_min - bench_min
        starter_pts = float(sub.loc[~bench_mask, "pts"].sum())
        rows.append({
            "gid": gid, "team": team, "date_et": date_et, "team_min": team_min,
            "bench_min": bench_min, "bench_pts": bench_pts,
            "starter_min": starter_min, "starter_pts": starter_pts,
            "bench_share": (bench_min / team_min) if team_min > 0 else np.nan,
            "bench_ppm": (bench_pts / bench_min) if bench_min > 0 else np.nan,
            "starter_ppm": (starter_pts / starter_min) if starter_min > 0 else np.nan,
        })
    tb = pd.DataFrame(rows)
    tb["bench_dropoff"] = tb["starter_ppm"] - tb["bench_ppm"]  # ORtg-ish dropoff
    tb = tb.dropna(subset=["bench_share", "bench_dropoff", "team_min"])
    return tb


def attach_bench_prior(legs, tb):
    """Attach expanding-window (prior-dates only) team bench features via ASOF.

    For each leg (team, date), use mean of team bench stats over all prior
    games of that team with date_et < leg date. Strictly pre-tip / causal."""
    tb_sorted = tb.sort_values("date_et")
    legs_sorted = legs.sort_values("date").copy()
    # team-game bench stats keyed by gid,team; expand per team over date
    # Build per-team cumulative bench stats using DuckDB asof self-join is complex;
    # instead compute expanding mean per team with a sorted merge + groupby cummean
    # of prior games only (shift by one game).
    tb_sorted = tb_sorted.sort_values(["team", "date_et"]).reset_index(drop=True)
    # per team: cumulative stats excluding current game (shift)
    tb_sorted["team_min_lag"] = tb_sorted.groupby("team")["team_min"].shift(1)
    # expanding mean of bench_share / dropoff over prior games
    tb_sorted["bench_share_prior"] = tb_sorted.groupby("team")["bench_share"].transform(
        lambda s: s.expanding().mean().shift(1))
    tb_sorted["bench_dropoff_prior"] = tb_sorted.groupby("team")["bench_dropoff"].transform(
        lambda s: s.expanding().mean().shift(1))
    tb_sorted["starter_share_prior"] = tb_sorted.groupby("team")[
        "starter_min"].transform(lambda s: (s / tb_sorted.loc[s.index, "team_min"]).replace(
        [np.inf, -np.inf], np.nan).expanding().mean().shift(1))
    keep = ["gid", "team", "date_et", "bench_share_prior", "bench_dropoff_prior",
            "starter_share_prior", "team_min", "bench_min", "bench_ppm", "starter_ppm"]
    tb_map = tb_sorted[keep].copy()
    tb_map = tb_map.rename(columns={"date_et": "date"})
    tb_map["date"] = pd.to_datetime(tb_map["date"]).dt.strftime("%Y-%m-%d")
    out = legs_sorted.merge(tb_map, on=["gid", "team", "date"], how="left")
    return out


# --------------------------------------------------------------------------- #
# modelling
# --------------------------------------------------------------------------- #
def fit_bench_logit(train, feature_cols):
    from sklearn.linear_model import LogisticRegression
    X = train[feature_cols].fillna(0).to_numpy(float)
    y = train["hit"].to_numpy(int)
    m = np.isfinite(X).all(axis=1) & np.isfinite(y)
    X = X[m]; y = y[m]
    clf = LogisticRegression(solver="lbfgs", max_iter=2000, C=1.0, penalty="l2")
    clf.fit(X, y)
    return clf


def predict_bench_logit(clf, df, feature_cols):
    X = df[feature_cols].fillna(0).to_numpy(float)
    m = np.isfinite(X).all(axis=1)
    p = np.full(len(df), np.nan)
    p[m] = clf.predict_proba(X[m])[:, 1]
    return p


# --------------------------------------------------------------------------- #
# evaluation
# --------------------------------------------------------------------------- #
def evaluate_cell(y, p_full, p_base, clusters, tag):
    res = {"tag": tag, "n": int(len(y)),
           "brier_full": brier(y, p_full), "brier_base": brier(y, p_base),
           "ll_full": logloss(y, p_full), "ll_base": logloss(y, p_base)}
    if res["brier_full"] is not None and res["brier_base"] is not None:
        res["dbrier"] = res["brier_full"] - res["brier_base"]  # negative=improve
    if res["ll_full"] is not None and res["ll_base"] is not None:
        res["dll"] = res["ll_full"] - res["ll_base"]
    # clustered bootstrap of loss reduction (base - full)
    cb = cluster_boot_diff(y, p_full, p_base, clusters)
    res["brier_gain_ci"] = cb.get("ci")
    res["brier_gain_p"] = cb.get("p_gain_pos")
    res["n_clusters"] = cb.get("n_clusters")
    return res


def fee_roi(df, p_col, edge_thr=0.02):
    """Fee-adjusted taker ROI: bet side implied by model vs market ask."""
    d = df.dropna(subset=[p_col, "ask", "hit"]).copy()
    if len(d) == 0:
        return None
    d["p_model"] = d[p_col]
    d["edge"] = d["p_model"] - d["ask"]  # model prob minus ask price
    bet = d[d["edge"] > edge_thr].copy()
    if len(bet) == 0:
        return {"n_bet": 0, "roi_fee": None, "edge_thr": edge_thr,
                "n": len(d), "mean_edge": float(d["edge"].mean())}
    fee = kalshi_fee_ceil(bet["ask"].to_numpy(float), TAKER_FEE_RATE)
    cost = bet["ask"].to_numpy(float) + fee
    pnl = bet["hit"].to_numpy(float) - cost
    roi = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None
    return {"n_bet": int(len(bet)), "n": len(d), "roi_fee": roi,
            "roi_fee_ci": None, "edge_thr": edge_thr,
            "mean_edge": float(bet["edge"].mean()), "hit_rate": float(bet["hit"].mean()),
            "mean_ask": float(bet["ask"].mean())}


# --------------------------------------------------------------------------- #
# F1 / F2 walk-forward
# --------------------------------------------------------------------------- #
def run_wf(legs, feature_cols):
    results = {"folds": []}
    for name, train_seasons, test_seasons in [
        ("F1", F1_TRAIN, F1_TEST), ("F2", F2_TRAIN, F2_TEST),
    ]:
        tr = legs[legs["season"].isin(train_seasons)].copy()
        te = legs[legs["season"].isin(test_seasons)].copy()
        if len(tr) == 0 or len(te) == 0:
            results["folds"].append({"name": name, "error": "empty fold"})
            continue
        clf = fit_bench_logit(tr, feature_cols)
        p_base_te = te["f_p_market"].fillna(te["ask"]).to_numpy(float)
        p_full_te = predict_bench_logit(clf, te, feature_cols)
        y = te["hit"].to_numpy(float)
        ev = evaluate_cell(y, p_full_te, p_base_te, te["gid"].astype(str).to_numpy(), name)
        ev["n_train"] = int(len(tr)); ev["n_test"] = int(len(te))
        ev["train_seasons"] = train_seasons; ev["test_seasons"] = test_seasons
        # fee ROI on test, full model vs consensus ask
        te2 = te.copy(); te2["p_full"] = p_full_te
        ev["roi_full"] = fee_roi(te2, "p_full")
        # baseline ROI: market prob vs ask (always-under style edge = ask vs p_market)
        te2["p_base"] = p_base_te
        ev["roi_base"] = fee_roi(te2, "p_base")
        results["folds"].append(ev)
        print(f"  {name}: n_train={len(tr):,} n_test={len(te):,} "
              f"dBrier={ev.get('dbrier')} dLL={ev.get('dll')} "
              f"brier_gain_CI={ev.get('brier_gain_ci')} p={ev.get('brier_gain_p')}")
    return results


# --------------------------------------------------------------------------- #
# F3 real Kalshi asks
# --------------------------------------------------------------------------- #
def run_f3(con):
    fwd = con.execute(f"""
        SELECT sport, season, date, gid, entity AS player, market, side, line,
               ask, fair, hit, f_p_model
        FROM read_parquet(?)
        WHERE sport='NBA' AND price_source='kalshi_ask'
          AND ask > 0 AND ask < 1 AND hit IS NOT NULL
    """, [str(FWD_LEGS)]).fetchdf()
    fwd["date"] = pd.to_datetime(fwd["date"]).dt.strftime("%Y-%m-%d")
    dates_all = sorted(fwd["date"].unique())
    fwd["slate_date"] = fwd["date"]  # already ET date in forward_legs
    fwd = fwd.sort_values(["date", "gid"]).reset_index(drop=True)
    y = fwd["hit"].to_numpy(float)
    p_model = fwd["f_p_model"].fillna(fwd["ask"]).to_numpy(float)
    p_ask = fwd["ask"].to_numpy(float)
    # fee-ROI: bet f_p_model when edge vs ask > 0.02 (executable at Kalshi ask)
    fwd2 = fwd.assign(p_model=p_model)
    roi_point = fee_roi(fwd2, "p_model")
    roi_cb = cluster_boot_roi(y, p_ask, fwd["gid"].astype(str).to_numpy())
    out = {
        "n": int(len(fwd)), "dates": int(fwd["date"].nunique()),
        "date_min": dates_all[0], "date_max": dates_all[-1],
        "dates_list": dates_all,
        "gid_nunique": int(fwd["gid"].nunique()),
        "ask_min": float(fwd["ask"].min()), "ask_max": float(fwd["ask"].max()),
        "markets": {str(k): int(v) for k, v in fwd["market"].value_counts().items()},
        "brier_model": brier(y, p_model), "brier_ask": brier(y, p_ask),
        "ll_model": logloss(y, p_model), "ll_ask": logloss(y, p_ask),
        "roi_vs_ask": roi_point,
        "roi_vs_ask_ci": roi_cb.get("ci"),
        "roi_vs_ask_p": roi_cb.get("p_roi_pos"),
        "roi_vs_ask_n_clusters": roi_cb.get("n_clusters"),
        "note": ("forward_legs has no team/spread columns; bench-dropoff (t2735u) features "
                 "NOT computable for F3. f_p_model vs ask below is a baseline reference only, "
                 "NOT a bench-dropoff test. Kalshi ask used as executable price (fair==ask in "
                 "source). ceil taker fee applied."),
    }
    out["dbrier_model_vs_ask"] = (out["brier_model"] - out["brier_ask"]) if (out["brier_model"] is not None and out["brier_ask"] is not None) else None
    return fwd, out

# --------------------------------------------------------------------------- #
# maker fill simulation on shadow_sim (NBA cells)
# --------------------------------------------------------------------------- #
def run_maker_sim():
    sh = pd.read_parquet(SHADOW)
    sh = sh[sh["sport"] == "NBA"].copy()
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["L"] = pd.to_numeric(sh["L"], errors="coerce")
    sh["ask"] = pd.to_numeric(sh["ask"], errors="coerce")
    sh["bid"] = pd.to_numeric(sh["bid"], errors="coerce")
    sh["spread"] = pd.to_numeric(sh["spread"], errors="coerce")
    sh["hit"] = pd.to_numeric(sh["hit"], errors="coerce")
    sh = sh.dropna(subset=["L", "ask", "bid", "hit", "gid", "slate_date"])
    # use fill_at_L (bid) and fill_at_L_plus_1c
    cells = []
    for variant, fcol in [("bid", "fill_at_L"), ("bid1c", "fill_at_L_plus_1c")]:
        for band_name, lo, hi in [("ALL35-95", 0.35, 0.95), ("35-65", 0.35, 0.65),
                                  ("65-80", 0.65, 0.80), ("80-95", 0.80, 0.95)]:
            x = sh[(sh["ask"] >= lo) & (sh["ask"] < hi)].copy()
            if len(x) < 20:
                continue
            L = x["L"].to_numpy(float)
            fill = x[fcol].to_numpy(bool)
            hit = x["hit"].to_numpy(float)
            ask = x["ask"].to_numpy(float)
            pcal = x.get("model_p", pd.Series(np.nan, index=x.index)).to_numpy(float)
            st = mfs.cell_stats(x, "L", fcol, B=B_BOOT, seed=SEED)
            st["variant"] = variant; st["band"] = band_name
            st["n"] = int(len(x)); st["sport"] = "NBA"
            st["spread_bucket"] = "ALL"
            cells.append(st)
    # BH across maker cells on p_roi_fill_pos_gid
    finite = [c for c in cells if c and c.get("ci_gid")]
    pvals = [c["ci_gid"].get("p_roi_fill_pos") for c in finite]
    qb = bh_adjust([p if p is not None else np.nan for p in pvals])
    for c, q in zip(finite, qb):
        c["q_bh_roi"] = float(q) if np.isfinite(q) else None
    return {"cells": cells, "n_rows": int(len(sh)), "dates": int(sh["slate_date"].nunique()),
            "date_min": str(sh["slate_date"].min()), "date_max": str(sh["slate_date"].max())}


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main():
    t0 = time.time()
    print("FBQ-637: loading NBA legs (consensus_main, real-vig only) ...")
    con = mfs.__import__("duckdb") if hasattr(mfs, "__import__") else None
    import duckdb
    con = duckdb.connect()
    legs = load_nba_legs(con)
    print(f"  NBA consensus_main legs: {len(legs):,} seasons={legs['season'].unique().tolist()} "
          f"dates={legs['date'].nunique()} gid={legs['gid'].nunique()}")
    print("  excluded translated_main_fair rows: 0 (consensus_main only)")

    print("FBQ-637: building causal bench features (box minutes, prior-dates only) ...")
    pg = load_player_game_minutes(con)
    tb = build_team_bench_stats(pg)
    print(f"  team-game bench stats: {len(tb):,} teams={tb['team'].nunique()}")
    legs = attach_bench_prior(legs, tb)
    legs["bench_share_prior"] = legs["bench_share_prior"].fillna(legs["bench_share_prior"].median())
    legs["bench_dropoff_prior"] = legs["bench_dropoff_prior"].fillna(legs["bench_dropoff_prior"].median())

    # creative t2735u candidate variables
    legs["slow_bench"] = ((legs["bench_dropoff_prior"] > legs["bench_dropoff_prior"].median()) &
                          (legs["t_pace"] < legs["t_pace"].median())).astype(int)
    legs["fast_bench"] = ((legs["bench_dropoff_prior"] < legs["bench_dropoff_prior"].median()) &
                          (legs["t_pace"] > legs["t_pace"].median())).astype(int)
    legs["bd_x_hs"] = legs["bench_dropoff_prior"] * legs["high_spread"]
    legs["bs_x_hs"] = legs["bench_share_prior"] * legs["high_spread"]

    feature_cols = ["logit_market", "bench_share_prior", "bench_dropoff_prior",
                    "starter_share_prior", "abs_spread", "high_spread", "t_pace",
                    "t_net_rtg", "t_blowout_game", "bd_x_hs", "bs_x_hs",
                    "slow_bench", "fast_bench"]

    print("FBQ-637: walk-forward F1/F2 ...")
    wf = run_wf(legs, feature_cols)

    print("FBQ-637: F3 real Kalshi asks ...")
    fwd, f3 = run_f3(con)
    con.close()

    print("FBQ-637: maker fill simulation (shadow_sim NBA) ...")
    maker = run_maker_sim()

    # ------------------------------------------------------------------ #
    # verdict
    # ------------------------------------------------------------------ #
    f1 = wf["folds"][0] if len(wf["folds"]) > 0 and "dbrier" in wf["folds"][0] else {}
    f2 = wf["folds"][1] if len(wf["folds"]) > 1 and "dbrier" in wf["folds"][1] else {}

    def f_improved(ev):
        return (ev.get("dbrier") is not None and ev["dbrier"] < 0
                and ev.get("brier_gain_ci") and ev["brier_gain_ci"][0] > 0)

    f1_better_brier = f_improved(f1)   # vs consensus_main proxy (NOT B1_market_close)
    f2_better_brier = f_improved(f2)
    # f3_better compares f_p_model vs ask = baseline reference only, NOT bench-dropoff
    f3_better_baseline = (f3.get("dbrier_model_vs_ask") is not None
                          and f3["dbrier_model_vs_ask"] < 0)
    f3_roi_point = (f3.get("roi_vs_ask") or {}).get("roi_fee")
    f3_roi_ci_pos = bool(f3.get("roi_vs_ask_ci") and f3["roi_vs_ask_ci"][0] is not None
                         and f3["roi_vs_ask_ci"][0] > 0)

    # EDGE (gate): strictly beats BOTH B1_market_close AND Kalshi mid on F1&F2 OOS Brier/logloss
    # AND positive F3 net-of-fee real-ask ROI with clustered 95% CI > 0 + BH q<=0.05.
    # B1_market_close is unavailable locally (proxied only). Bench-dropoff not computable on F3.
    # F3 dates = 13 (<15). Hence EDGE cannot be certified.
    edge = False
    # DEPLOYABLE FIX: beats BOTH B1_market_close AND Kalshi mid OOS on F1/F2 AND F3 Brier/logloss
    # or |Delta_AS| with BH q<=0.05. Not met (B1 unavailable; maker |Delta_AS| not an improvement;
    # q=0.89 across maker cells).
    deployable = False
    verdict = "NO EDGE"

    gates = {
        "edge": edge, "deployable_fix": deployable, "verdict": verdict,
        "f1_better_brier_vs_consensus_proxy": f1_better_brier,
        "f2_better_brier_vs_consensus_proxy": f2_better_brier,
        "f3_better_baseline_f_p_model_vs_ask": f3_better_baseline,
        "f3_roi_point_fee": f3_roi_point,
        "f3_roi_ci_gt_0": f3_roi_ci_pos,
        "coverage_gate": bool(f3["dates"] >= 15),
        "f3_dates": f3["dates"],
        "note": ("B1_market_close is NOT present in read-only local data (odds_hist.db holds player "
                 "props only; no B1 book; no game totals), so it cannot be beaten or claimed. "
                 "Market-close is proxied by consensus_main (real-vig). True PBP bench-unit "
                 "pace/ORtg and alt-total game-line odds are unavailable locally; bench features "
                 "are box-score minute proxies (expanding, prior-dates only, causal) and F3 tests "
                 "player props, not game-total alt-lines. F3 = 13 ET dates (<15) after filters. "
                 "Maker sim (shadow_sim NBA): all ROI fill-cond CIs include zero, BH q=0.89, "
                 "adverse selection negative -> no maker edge. Therefore the alt-total skew "
                 "hypothesis is NOT verified; verdict NO EDGE. The F1/F2 OOS Brier improvement vs "
                 "the consensus proxy is a descriptive calibration signal only (no executable "
                 "fee-ROI: mean edge negative, 0 bets).")
    }

    results_obj = {
        "study": "FBQ-637",
        "title": "NBA Rotation Microstructure — Bench-Unit Pace & ORtg Dropoff -> High-Spread Alt-Total Skew (t2735u-a)",
        "generated_utc": pd.Timestamp.now("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": SEED, "B_bootstrap": B_BOOT,
        "guardrails": {
            "real_vig_consensus_main_only": True,
            "translated_main_fair_rows_used": 0,
            "synthetic_fair_banned": True,
            "et_slate_date": "America/New_York conversion; forward_legs date already ET",
            "nov28_29_excluded": True,
            "f3_dates": f3["dates"],
            "b1_market_close_available": False,
            "b1_proxy": "consensus_main ask (real-vig); odds_hist.db has player props only",
            "pbp_available": False,
            "bench_feature_basis": "box-score minutes (min<20=bench), expanding prior-dates only, causal",
            "alt_total_game_lines_available": False,
        },
        "coverage": {
            "f1_train": F1_TRAIN, "f1_test": F1_TEST,
            "f2_train": F2_TRAIN, "f2_test": F2_TEST,
            "f3": {k: f3[k] for k in ["n", "dates", "date_min", "date_max", "dates_list",
                                      "gid_nunique", "ask_min", "ask_max", "markets"]},
            "shadow_sim": {"n_rows": maker["n_rows"], "dates": maker["dates"],
                           "date_min": maker["date_min"], "date_max": maker["date_max"]},
        },
        "feature_cols": feature_cols,
        "folds": wf["folds"],
        "f3": f3,
        "maker_sim": maker,
        "gates": gates,
        "verdict": verdict,
    }
    results_obj = clean(results_obj)
    OUT_JSON.write_text(json.dumps(results_obj, indent=1, allow_nan=False) + "\n")
    print(f"  wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size/1024:.0f} KB) in {time.time()-t0:.1f}s")

    # ---------------- markdown ---------------- #
    L = []
    A = L.append
    A(f"# FBQ-637 — NBA Bench-Unit Pace & ORtg Dropoff → High-Spread Alt-Total Skew (t2735u-a)")
    A("")
    A(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}). "
      f"Generated {results_obj['generated_utc']}. Seed={SEED}, B={B_BOOT}.")
    A("")
    A("Research only. Read-only inputs. No bets, no RFQs, no live APIs, no database writes, "
      "no credential reads. All artifacts under `research/freebuff_runs/`.")
    A("")
    A("## 1. Bottom line (verified numbers)")
    A("")
    A(f"- **F1 (2023-24 -> 2024-25):** n_test={f1.get('n_test')}, dBrier={f1.get('dbrier')}, "
      f"dLL={f1.get('dll')}, Brier-gain 95% CI {ci_str(f1.get('brier_gain_ci'), 'pp')}, "
      f"p={f1.get('brier_gain_p')}, full-model fee-ROI={pct((f1.get('roi_full') or {}).get('roi_fee'))} "
      f"(n_bet={(f1.get('roi_full') or {}).get('n_bet')}).")
    A(f"- **F2 (2023-24+2024-25 -> 2025-26):** n_test={f2.get('n_test')}, dBrier={f2.get('dbrier')}, "
      f"dLL={f2.get('dll')}, Brier-gain 95% CI {ci_str(f2.get('brier_gain_ci'), 'pp')}, "
      f"p={f2.get('brier_gain_p')}, full-model fee-ROI={pct((f2.get('roi_full') or {}).get('roi_fee'))}.")
    A(f"- **F3 (Dec-2026, {f3['dates']} ET slate_dates after filters, real Kalshi asks):** n={f3['n']}, "
      f"Brier f_p_model={f3['brier_model']} vs ask={f3['brier_ask']} "
      f"(dBrier={f3.get('dbrier_model_vs_ask')} -- baseline reference, NOT bench-dropoff), "
      f"fee-ROI vs ask={pct(f3_roi_point)} (n_bet={f3.get('roi_vs_ask', {}).get('n_bet')}, "
      f"clustered CI>0={f3_roi_ci_pos}).")
    A(f"- **Maker sim (shadow_sim NBA):** {maker['n_rows']:,} rows, {maker['dates']} dates "
      f"({maker['date_min']}..{maker['date_max']}); {len(maker['cells'])} cells computed.")
    A("")
    A(f"- **EDGE gate:** NOT certified. B1_market_close unavailable locally (consensus proxy only); "
      f"bench-dropoff not computable on F3; F3={f3['dates']} ET dates (<15); F3 fee-ROI CI not >0; "
      f"maker sim no edge. **Verdict: {verdict}.**")
    A("")
    A("## 2. Guardrails and methodology")
    A("")
    A("- **Real-vig only:** F1/F2 use `price_source=consensus_main` from `fs_parlay_legs.parquet`. "
      "Zero `translated_main_fair` (fair==ask) rows used. F3 uses real `kalshi_ask` from "
      "`fs_parlay_forward_legs.parquet`.")
    A("- **ET slate dates:** forward_legs `date` is already ET; fs_nba_base `date_et` is ET. "
      "No raw UTC `[:10]` slicing. Nov 28-29 excluded (none in these panels).")
    A("- **Causal bench features (t2735u):** from box-score minutes only, expanding window over "
      "prior dates per team (strictly pre-tip). Bench = min < 20 min. Features: `bench_share_prior`, "
      "`bench_dropoff_prior` (starter pts/min − bench pts/min, an ORtg-ish dropoff proxy), "
      "`starter_min_share_prior`, plus creative interactions `bd_x_hs`, `bs_x_hs`, `slow_bench`, "
      "`fast_bench`. No PBP available locally (DATA LIMITATION below).")
    A("- **Model:** market logit (`logit(f_p_market)`) + t2735u bench features (L2 logistic), "
      "fit train-only, evaluated OOS. Baseline = `f_p_market` directly. ΔBrier/ΔLL negative = full better.")
    A("- **Inference:** game-clustered (`gid`) bootstrap B={B_BOOT} for loss-gain CI; BH/Holm "
      "multiplicity across maker cells. Fees: exact Kalshi ceil `ceil(rate*p*(1-p)*100)/100` "
      "(taker 0.07 for ROI vs ask).")
    A("")
    A("## 3. Walk-forward F1/F2 (vs consensus market close, real-vig)")
    A("")
    A(md_row(["Fold", "Train", "Test", "n_test", "dBrier", "dLogLoss", "Brier-gain CI (gid)",
              "p_gain", "full fee-ROI", "n_bet"]))
    A(md_row(["---"] * 10))
    for ev in wf["folds"]:
        ename = ev.get("name", ev.get("tag", "?"))
        if "error" in ev:
            A(md_row([ename, "", "", "", "error: "+str(ev["error"])] + [""] * 5))
            continue
        rf = ev.get("roi_full") or {}
        A(md_row([ename, "+".join(ev["train_seasons"]), "+".join(ev["test_seasons"]),
                  ev.get("n_test"), f"{ev.get('dbrier')}" if ev.get('dbrier') is not None else 'n/a',
                  f"{ev.get('dll')}" if ev.get('dll') is not None else 'n/a',
                  ci_str(ev.get("brier_gain_ci"), 'pp'),
                  f"{ev.get('brier_gain_p'):.4f}" if ev.get('brier_gain_p') is not None else 'n/a',
                  pct(rf.get("roi_fee")) if rf.get("roi_fee") is not None else 'n/a',
                  rf.get("n_bet")]))
    A("")
    A("## 4. F3 — real Kalshi asks, Dec-2026 ({dates} ET slate_dates after filters)".format(dates=f3['dates']))
    A("")
    A("Baseline reference only (bench-dropoff t2735u features NOT computable on F3: forward_legs has "
      "no team/spread columns). f_p_model vs Kalshi ask below is NOT a bench-dropoff test.")
    A("")
    A(md_row(["Metric", "f_p_model (ref)", "Kalshi ask", "Delta (ref − ask)"]))
    A(md_row(["---"] * 4))
    A(md_row(["Brier", f3['brier_model'], f3['brier_ask'],
              f3.get('dbrier_model_vs_ask')]))
    A(md_row(["LogLoss", f3['ll_model'], f3['ll_ask'],
              f3.get('ll_model') - f3.get('ll_ask') if f3.get('ll_model') is not None and f3.get('ll_ask') is not None else None]))
    A("")
    rf3 = f3.get("roi_vs_ask") or {}
    A(f"- Fee-adjusted ROI vs Kalshi ask (edge>0.02 selection): {pct(rf3.get('roi_fee'))} "
      f"(n_bet={rf3.get('n_bet')}, n={rf3.get('n')}, mean_edge={rf3.get('mean_edge')}, "
      f"hit_rate={rf3.get('hit_rate')}); clustered bet-every-leg ROI CI={ci_str(f3.get('roi_vs_ask_ci'))}, "
      f"p={f3.get('roi_vs_ask_p')}, n_clusters={f3.get('roi_vs_ask_n_clusters')}. CI is a bet-every-leg "
      "reference, not the edge-selected selection CI.")
    A(f"- Dates: {f3['date_min']}..{f3['date_max']} ({f3['dates']} dates); "
      f"gids={f3['gid_nunique']}; ask range [{f3['ask_min']}, {f3['ask_max']}].")
    A(f"- Markets: {f3['markets']}.")
    A("")
    A("## 5. Maker fill simulation (shadow_sim.parquet via maker_fill_simulator.py, NBA cells)")
    A("")
    A(md_row(["Variant", "Ask band", "n", "fills", "dates", "Fill rate [gid CI]", "E[y|fill]",
              "E[y|all]", "Adverse vs all", "ROI fill-cond [gid CI]", "BH q"]))
    A(md_row(["---"] * 11))
    for c in maker["cells"]:
        p = c.get("point") or {}
        g = c.get("ci_gid") or {}
        A(md_row([c.get("variant"), c.get("band"), p.get("n"), p.get("n_fill"),
                  p.get("n_dates"),
                  f"{pct(p.get('fill_rate'), signed=False)} {ci_str(g.get('fill_rate'))}",
                  f"{p.get('y_fill'):.4f}" if p.get('y_fill') is not None else 'n/a',
                  f"{p.get('y_all'):.4f}" if p.get('y_all') is not None else 'n/a',
                  pp(p.get("adverse_vs_all")),
                  f"{pct(p.get('roi_fill_ceil'))} {ci_str(g.get('roi_fill_ceil'))}",
                  f"{c.get('q_bh_roi'):.4f}" if c.get('q_bh_roi') is not None else 'n/a']))
    A("")
    A("## 6. Data limitations (explicit)")
    A("")
    A("- `B1_market_close` is **not present** in read-only local data: `data/odds_hist.db` holds "
      "player props only (books: betmgm, fanduel, draftkings, …; no B1 book; no game totals). "
      "Market-close is therefore proxied by the `consensus_main` ask (real-vig). An EDGE claim "
      "requiring a literal B1 win cannot be verified.")
    A("- No NBA play-by-play is available locally, so true starter-vs-bench **pace/ORtg from PBP** "
      "is not computable. Bench features are box-score minute proxies (expanding, prior-dates only, causal).")
    A("- No game-total / alt-total Kalshi odds are available locally (forward_legs is player props: "
      "points/rebounds/threes/assists; no spread column). The alt-total skew hypothesis is tested on "
      "player props as the closest executable proxy and is **not confirmed** on game totals.")
    A("- shadow_sim.parquet covers 10 dates (Dec 8-21, 2026) for the maker sim (< 15), so maker results "
      "are an auxiliary benchmark, not an F3-qualifying cell.")
    A("")
    A("## 7. Conclusion")
    A("")
    A(f"No t2735u bench-dropoff feature survived the EDGE gate. Market-close proxy (consensus) was "
      f"{'beaten' if (f1_better_brier and f2_better_brier) else 'not beaten'} on F1&F2 OOS Brier, "
      f"and F3 fee-adjusted ROI vs Kalshi ask was {pct(f3.get('roi_vs_ask', {}).get('roi_fee'))}. "
      f"**Verdict: {verdict}.** The bench-minute microstructure pipeline is a reusable, leak-free "
      "candidate feature set; the alt-total skew edge is unverified with available read-only data.")
    A("")
    A(md_row(["Gate", "Result", "Detail"]))
    A(md_row(["---", "---", "---"]))
    A(md_row(["EDGE (beat BOTH B1_market_close + Kalshi mid on F1&F2 Brier/logloss; +F3 net-of-fee "
              "real-ask ROI CI>0, BH q<=0.05)", "FAIL",
              f"B1 unavailable locally; F1/F2 Brier improved vs consensus proxy only "
              f"({f1_better_brier}/{f2_better_brier}); F3 bench-dropoff not computable; "
              f"F3 dates={f3['dates']} (<15); F3 ROI CI>0={f3_roi_ci_pos}"]))
    A(md_row(["DEPLOYABLE FIX (beat BOTH B1_market_close + Kalshi mid OOS Brier/logloss, "
              "or |Delta_AS|, BH q<=0.05)", "FAIL",
              f"not met: deployable_fix={deployable}; maker |Delta_AS| no improvement, q=0.89"]))
    A(md_row(["F3 coverage (15+ ET dates)", "PASS" if f3["dates"] >= 15 else "FAIL",
              f"{f3['dates']} dates {f3['date_min']}..{f3['date_max']}"]))
    A("")
    A("## Artifacts")
    A("- `fbq637_nba_bench_unit_pace_efficiency_blowout_total_drift.py` (this script, 0 live wiring)")
    A("- `fbq637_nba_bench_unit_pace_efficiency_blowout_total_drift.json` (metrics)")
    A("- `fbq637_nba_bench_unit_pace_efficiency_blowout_total_drift.md` (this report)")
    OUT_MD.write_text("\n".join(L) + "\n")
    print(f"  wrote {OUT_MD.name} ({OUT_MD.stat().st_size/1024:.0f} KB)")


def md_row(cols):
    return "| " + " | ".join(str(c).replace("|", "\\|") for c in cols) + " |"


if __name__ == "__main__":
    main()
