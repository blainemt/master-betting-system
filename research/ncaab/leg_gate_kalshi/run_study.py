#!/usr/bin/env python3
"""
NCAAB Leg Gate (scout-2026-12-02-161 Rules A-D) vs Real Pre-Tip Kalshi Asks & Fees.
Preregistered in research/ncaab/leg_gate_kalshi/PREREG.md (commit 49b97d9bf).
Paper only. Read-only on data/cbb/, cbb_game_lines.sqlite3, and research/ncaab/capture/.
"""
from __future__ import annotations

import json
import math
import os
import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import norm

ROOT = Path("/workspace/master-betting")
OUT_DIR = ROOT / "research/ncaab/leg_gate_kalshi"

# Frozen parameters from scout-2026-12-02-161 (2024-2026 regular only, 0 tuning)
SD_CLOSE = 11.130222
SD_BLEND = 11.141520
W_MODEL = 0.15
W_MKT = 0.85
THRESH = 0.80
BOOT_B = 4000
BOOT_SEED = 20261223


def fee_exact(a: np.ndarray) -> np.ndarray:
    return 0.07 * a * (1.0 - a)


def fee_ceil(a: np.ndarray) -> np.ndarray:
    return np.ceil(100.0 * 0.07 * a * (1.0 - a) - 1e-12) / 100.0


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2)) if len(y) else float("nan")


def logloss(p: np.ndarray, y: np.ndarray) -> float:
    if len(y) == 0:
        return float("nan")
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))


def norm_team(name: str) -> str:
    if not isinstance(name, str):
        return ""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def fit_mu_kalshi(sides: np.ndarray, strikes: np.ndarray, mids: np.ndarray, sd: float = SD_CLOSE) -> float:
    """Fit home-minus-away mean margin by minimizing squared prob error on valid strikes."""
    def obj(mu: float) -> float:
        p = norm.cdf((sides * mu - strikes) / sd)
        diff = p - mids
        return float(np.dot(diff, diff))

    res = minimize_scalar(obj, bounds=(-80.0, 80.0), method="bounded", options={"xatol": 1e-4})
    return float(res.x)


def load_forecasts_pretip(target_df: pd.DataFrame) -> pd.DataFrame:
    """Match each (game_id, obs_utc) to the latest frozen forecast with created_at <= obs_utc."""
    fdir = ROOT / "research/ncaab/capture/forecasts"
    files = sorted(f for f in os.listdir(fdir) if f.startswith("forecast_") and f.endswith(".parquet"))
    # Parse creation timestamp from filename first to avoid reading irrelevant files
    meta = []
    for f in files:
        # forecast_20261201T215407Z.parquet
        ts_str = f.replace("forecast_", "").replace(".parquet", "")
        ts = pd.to_datetime(ts_str, format="%Y%m%dT%H%M%SZ", utc=True)
        meta.append((ts, fdir / f))
    min_obs = target_df["obs"].min()
    max_obs = target_df["obs"].max()
    # Keep files up to max_obs (plus earliest one before min_obs if any)
    meta_keep = [(ts, p) for ts, p in meta if ts <= max_obs]
    # Read compact columns only (RAM lean)
    cols = [
        "game_id", "forecast_created_at", "mean_margin", "sd_margin",
        "p_home_win", "min_games", "home_games", "away_games", "raw_margin"
    ]
    needed_gids = set(target_df["game_id"].unique().tolist())
    # Map each unique (game_id, obs) backwards across sorted files descending (fast, early stop)
    unique_go = target_df[["game_id", "obs"]].drop_duplicates().copy()
    unique_go["matched"] = False
    records = {}
    remaining = {(int(r.game_id), r.obs) for r in unique_go.itertuples(index=False)}
    for ts, p in reversed(meta_keep):
        if not remaining:
            break
        # Quick check: can this file match any remaining obs?
        if not any(obs >= ts for _, obs in remaining):
            continue
        df = pd.read_parquet(p, columns=cols)
        df = df[df["game_id"].isin(needed_gids)]
        if df.empty:
            continue
        fc_map = {}
        for row in df.itertuples(index=False):
            fc_ts = pd.to_datetime(row.forecast_created_at, utc=True)
            fc_map[int(row.game_id)] = (
                fc_ts, float(row.mean_margin), float(row.sd_margin),
                float(row.p_home_win), float(row.min_games),
                float(row.home_games), float(row.away_games), float(row.raw_margin),
                p.name
            )
        newly_done = []
        for gid, obs in remaining:
            rec = fc_map.get(gid)
            if rec is not None and rec[0] <= obs:
                records[(gid, obs)] = rec
                newly_done.append((gid, obs))
        for k in newly_done:
            remaining.remove(k)
    out = []
    for (gid, obs), rec in records.items():
        out.append({
            "game_id": gid,
            "obs": obs,
            "fc_created_at": rec[0],
            "mu_model": rec[1],
            "sd_model": rec[2],
            "p_home_win_fc": rec[3],
            "min_games": rec[4],
            "home_games": rec[5],
            "away_games": rec[6],
            "raw_margin": rec[7],
            "fc_file": rec[8],
        })
    return pd.DataFrame(out)


def load_dk_opens(games_meta: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Read DraftKings is_open=1 spread rows from cbb_game_lines.sqlite3 read-only."""
    db_path = ROOT / "data/raw/gap_capture/cbb_game_lines.sqlite3"
    stats = {"db_exists": db_path.exists(), "rows_scanned": 0, "matched_games": 0, "strict_pretip_games": 0}
    if not db_path.exists():
        return pd.DataFrame(columns=["game_id", "mu_dk_open", "dk_open_fetched_at", "dk_open_pretip"]), stats

    # Build lookup by (game_date, norm_home, norm_away) -> (game_id, start_utc)
    # Note: cbb_game_lines game_date is usually ET/UTC/PT date; allow +/-1 day matching on team pair
    pair_lookup: dict[tuple[str, str], list[tuple[int, str, pd.Timestamp]]] = {}
    for r in games_meta.itertuples(index=False):
        key = (norm_team(r.home_display), norm_team(r.away_display))
        pair_lookup.setdefault(key, []).append((int(r.game_id), r.pt_date, r.start))
        # Also try short display / name if different
        if hasattr(r, "home_name") and hasattr(r, "away_name"):
            k2 = (norm_team(r.home_name), norm_team(r.away_name))
            if k2 != key:
                pair_lookup.setdefault(k2, []).append((int(r.game_id), r.pt_date, r.start))

    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    cur = con.cursor()
    q = """
        SELECT game_date, home, away, book_or_source, line, home_price, away_price, fetched_at
        FROM game_lines
        WHERE market = 'spread' AND is_open = 1 AND book_or_source = 'DraftKings'
          AND game_date BETWEEN '2026-11-30' AND '2026-12-23'
    """
    rows = cur.execute(q).fetchall()
    con.close()
    stats["rows_scanned"] = len(rows)

    # For each matched game, keep earliest fetched_at (or home_price negative -> favorite sign check!)
    # Check spread sign convention in cbb_game_lines.sqlite3!
    # In sample above: illinois@missouri home=Missouri Tigers, line=19.5 -> Missouri +19.5 (dog), away Illinois -19.5.
    # Let's verify sign against closing_lines.parquet after loading!
    best: dict[int, tuple[pd.Timestamp, float, bool]] = {}
    for gdate, home, away, book, line, hp, ap, fetched in rows:
        if line is None:
            continue
        cands = pair_lookup.get((norm_team(home), norm_team(away)))
        if not cands:
            continue
        gd = pd.Timestamp(gdate)
        for gid, ptd, start in cands:
            if abs((gd - pd.Timestamp(ptd)).days) <= 1:
                ft = pd.to_datetime(fetched, utc=True)
                pretip = bool(ft < start)
                mu_open = -float(line)  # provisional; verified below vs closing_lines!
                prev = best.get(gid)
                if prev is None or ft < prev[0]:
                    best[gid] = (ft, mu_open, pretip)

    out_rows = [
        {"game_id": gid, "dk_open_fetched_at": v[0], "mu_dk_open": v[1], "dk_open_pretip": v[2]}
        for gid, v in best.items()
    ]
    out = pd.DataFrame(out_rows)
    stats["matched_games"] = len(out)
    stats["strict_pretip_games"] = int(out["dk_open_pretip"].sum()) if len(out) else 0
    return out, stats


def summarize_rule(df: pd.DataFrame, p_col: str, label: str, n_dates_total: int) -> dict:
    n = len(df)
    if n == 0:
        return {"label": label, "n": 0}
    y = df["y"].to_numpy(dtype=float)
    p = df[p_col].to_numpy(dtype=float)
    a = df["ask"].to_numpy(dtype=float)
    f = fee_exact(a)
    fc = fee_ceil(a)
    cost = a + f
    cost_c = a + fc
    pnl = y - cost
    pnl_c = y - cost_c
    k = int(y.sum())
    wlo, whi = wilson_ci(k, n)
    hit = float(y.mean())
    mean_p = float(p.mean())
    mean_a = float(a.mean())
    mean_f = float(f.mean())
    sum_cost = float(cost.sum())
    roi = float(pnl.sum() / sum_cost) if sum_cost > 0 else float("nan")
    roi_c = float(pnl_c.sum() / float(cost_c.sum())) if float(cost_c.sum()) > 0 else float("nan")
    # Date-cluster bootstrap CI for ROI and hit rate
    dates = df["pt_date"].to_numpy()
    uniq = np.unique(dates)
    d_idx = {d: np.where(dates == d)[0] for d in uniq}
    d_pnl = np.array([pnl[d_idx[d]].sum() for d in uniq])
    d_cost = np.array([cost[d_idx[d]].sum() for d in uniq])
    d_y = np.array([y[d_idx[d]].sum() for d in uniq])
    d_n = np.array([len(d_idx[d]) for d in uniq], dtype=float)
    rng = np.random.default_rng(BOOT_SEED)
    draws = rng.integers(0, len(uniq), size=(BOOT_B, len(uniq)))
    b_roi = d_pnl[draws].sum(axis=1) / np.maximum(d_cost[draws].sum(axis=1), 1e-12)
    b_hit = d_y[draws].sum(axis=1) / np.maximum(d_n[draws].sum(axis=1), 1e-12)
    roi_lo, roi_hi = np.quantile(b_roi, [0.025, 0.975])
    hit_lo, hit_hi = np.quantile(b_hit, [0.025, 0.975])

    # Positive-edge sub-slice checks (p_rule >= ask + fee + margin)
    edge_slices = {}
    for m in [0.0, 0.02, 0.04]:
        sub = (p - cost) >= m
        sn = int(sub.sum())
        if sn > 0:
            edge_slices[f"ge_{m:.2f}"] = {
                "n": sn,
                "hit": round(float(y[sub].mean()), 4),
                "mean_ask": round(float(a[sub].mean()), 4),
                "roi": round(float(pnl[sub].sum() / cost[sub].sum()), 4),
            }
        else:
            edge_slices[f"ge_{m:.2f}"] = {"n": 0}

    return {
        "label": label,
        "n": n,
        "n_dates": int(len(uniq)),
        "legs_per_day": round(n / max(n_dates_total, 1), 2),
        "hit": round(hit, 4),
        "wilson_95": [round(wlo, 4), round(whi, 4)],
        "hit_cluster_95": [round(float(hit_lo), 4), round(float(hit_hi), 4)],
        "mean_pred": round(mean_p, 4),
        "obs_minus_pred_pp": round((hit - mean_p) * 100.0, 2),
        "miss_per_20_exp": round((1.0 - mean_p) * 20.0, 2),
        "miss_per_20_obs": round((1.0 - hit) * 20.0, 2),
        "mean_ask": round(mean_a, 4),
        "mean_fee": round(mean_f, 4),
        "mean_cost": round(mean_a + mean_f, 4),
        "hit_minus_ask_pp": round((hit - mean_a) * 100.0, 2),
        "hit_minus_cost_pp": round((hit - (mean_a + mean_f)) * 100.0, 2),
        "roi_pct": round(roi * 100.0, 2),
        "roi_cluster_95_pct": [round(float(roi_lo * 100.0), 2), round(float(roi_hi * 100.0), 2)],
        "roi_ceil_pct": round(roi_c * 100.0, 2),
        "brier": round(brier(p, y), 5),
        "logloss": round(logloss(p, y), 5),
        "brier_ask": round(brier(a, y), 5),
        "d_brier_vs_ask": round(brier(p, y) - brier(a, y), 5),
        "frac_p_ge_cost": round(float(np.mean(p >= cost)), 4),
        "edge_slices": edge_slices,
    }


def paired_diff_bootstrap(df: pd.DataFrame, mask_c: np.ndarray, mask_a: np.ndarray) -> dict:
    """Paired date-cluster bootstrap for hit(C) - hit(A)."""
    dates = df["pt_date"].to_numpy()
    y = df["y"].to_numpy(dtype=float)
    uniq = np.unique(dates)
    dc_y = np.array([y[(dates == d) & mask_c].sum() for d in uniq])
    dc_n = np.array([((dates == d) & mask_c).sum() for d in uniq], dtype=float)
    da_y = np.array([y[(dates == d) & mask_a].sum() for d in uniq])
    da_n = np.array([((dates == d) & mask_a).sum() for d in uniq], dtype=float)
    obs = (dc_y.sum() / max(dc_n.sum(), 1)) - (da_y.sum() / max(da_n.sum(), 1))
    rng = np.random.default_rng(BOOT_SEED)
    draws = rng.integers(0, len(uniq), size=(BOOT_B, len(uniq)))
    bc = dc_y[draws].sum(axis=1) / np.maximum(dc_n[draws].sum(axis=1), 1e-12)
    ba = da_y[draws].sum(axis=1) / np.maximum(da_n[draws].sum(axis=1), 1e-12)
    diff = bc - ba
    lo, hi = np.quantile(diff, [0.025, 0.975])
    return {
        "diff_pp": round(float(obs * 100.0), 2),
        "ci_95_pp": [round(float(lo * 100.0), 2), round(float(hi * 100.0), 2)],
        "p_ge_2pp": round(float(np.mean(diff >= 0.02)), 4),
    }


def evaluate_cohort(df: pd.DataFrame, mkt_mu_col: str, cohort_name: str, is_game: bool = True) -> dict:
    """Evaluate Rules A, B, C, D, A_only, B_only on df where favored side is already selected."""
    sub = df[df[mkt_mu_col].notna() & df["mu_model"].notna()].copy()
    if sub.empty:
        return {"cohort": cohort_name, "n_games_or_rows": 0}
    n_dates = int(sub["pt_date"].nunique())

    if is_game:
        # One row per game! Decide favored side consistently by each rule's probability of home win.
        p_home_m = sub["p_home_win_fc"].to_numpy(dtype=float)
        mu_m = sub["mu_model"].to_numpy(dtype=float)
        mu_k = sub[mkt_mu_col].to_numpy(dtype=float)
        p_home_k = norm.cdf(mu_k / SD_CLOSE)
        p_home_b = norm.cdf((W_MODEL * mu_m + W_MKT * mu_k) / SD_BLEND)

        # Evaluate each rule on the side IT favors (home if p_home >= 0.5 else away)
        # Note: for C = both >= 0.80, they must agree on the SAME side!
        def side_frame(p_h: np.ndarray, ask_home_col: str = "ya_home", ask_away_col: str = "ya_away",
                       mir_home_col: str = "na_away", mir_away_col: str = "na_home") -> pd.DataFrame:
            fav_home = p_h >= 0.5
            p_fav = np.where(fav_home, p_h, 1.0 - p_h)
            y_fav = np.where(fav_home, sub["home_win"].to_numpy(dtype=float), 1.0 - sub["home_win"].to_numpy(dtype=float))
            a_fav = np.where(fav_home, sub[ask_home_col].to_numpy(dtype=float), sub[ask_away_col].to_numpy(dtype=float))
            a_mir = np.where(
                fav_home,
                np.minimum(sub[ask_home_col].to_numpy(dtype=float), sub[mir_home_col].to_numpy(dtype=float)),
                np.minimum(sub[ask_away_col].to_numpy(dtype=float), sub[mir_away_col].to_numpy(dtype=float)),
            )
            return pd.DataFrame({
                "game_id": sub["game_id"].to_numpy(),
                "pt_date": sub["pt_date"].to_numpy(),
                "p": p_fav,
                "y": y_fav,
                "ask": a_fav,
                "ask_best_mirror": a_mir,
                "valid_ask": (a_fav > 0.0) & (a_fav < 1.0),
                "fav_home": fav_home,
            })

        fA = side_frame(p_home_m)
        fB = side_frame(p_home_k)
        fD = side_frame(p_home_b)
        mask_A = (fA["p"].to_numpy() >= THRESH) & fA["valid_ask"].to_numpy()
        mask_B = (fB["p"].to_numpy() >= THRESH) & fB["valid_ask"].to_numpy()
        same_side = (fA["fav_home"].to_numpy() == fB["fav_home"].to_numpy())
        mask_C = mask_A & mask_B & same_side
        mask_D = (fD["p"].to_numpy() >= THRESH) & fD["valid_ask"].to_numpy()
        mask_Aonly = mask_A & ~mask_C
        mask_Bonly = mask_B & ~mask_A

        # Base frame for paired C-A comparison (use A's side/y)
        df_base = fA.copy()
        res_A = summarize_rule(fA[mask_A].rename(columns={"p": "pr"}), "pr", "A_model_ge_0.80", n_dates)
        res_B = summarize_rule(fB[mask_B].rename(columns={"p": "pr"}), "pr", "B_mkt_ge_0.80", n_dates)
        res_C_mkt = summarize_rule(fB[mask_C].rename(columns={"p": "pr"}), "pr", "C_both_ge_0.80_vs_mkt_p", n_dates)
        res_C_mod = summarize_rule(fA[mask_C].rename(columns={"p": "pr"}), "pr", "C_both_ge_0.80_vs_mod_p", n_dates)
        res_D = summarize_rule(fD[mask_D].rename(columns={"p": "pr"}), "pr", "D_blend_ge_0.80", n_dates)
        res_Ao = summarize_rule(fA[mask_Aonly].rename(columns={"p": "pr"}), "pr", "A_only_dropped_by_C", n_dates)
        res_Bo = summarize_rule(fB[mask_Bonly].rename(columns={"p": "pr"}), "pr", "B_only_missed_by_A", n_dates)

        # Best mirrored execution sensitivity for C
        fC_mir = fB[mask_C].copy()
        fC_mir["ask"] = fC_mir["ask_best_mirror"]
        res_C_mir = summarize_rule(fC_mir.rename(columns={"p": "pr"}), "pr", "C_best_mirror_exec", n_dates)

        diff_CA = paired_diff_bootstrap(df_base, mask_C, mask_A)
        diff_BA = paired_diff_bootstrap(fB.assign(y=fB["y"]), mask_B, mask_A)
        # Note: for B-A, compare hit rates across date clusters using B's outcomes for B and A's for A
        dates = sub["pt_date"].to_numpy()
        uniq = np.unique(dates)
        rng = np.random.default_rng(BOOT_SEED)
        draws = rng.integers(0, len(uniq), size=(BOOT_B, len(uniq)))
        yB, yA = fB["y"].to_numpy(), fA["y"].to_numpy()
        b_by = np.array([yB[(dates == d) & mask_B].sum() for d in uniq])
        b_bn = np.array([((dates == d) & mask_B).sum() for d in uniq], dtype=float)
        a_ay = np.array([yA[(dates == d) & mask_A].sum() for d in uniq])
        a_an = np.array([((dates == d) & mask_A).sum() for d in uniq], dtype=float)
        d_by = np.array([fD["y"].to_numpy()[(dates == d) & mask_D].sum() for d in uniq])
        d_dn = np.array([((dates == d) & mask_D).sum() for d in uniq], dtype=float)
        b_diff_BA = (b_by[draws].sum(axis=1) / np.maximum(b_bn[draws].sum(axis=1), 1e-12)) - (a_ay[draws].sum(axis=1) / np.maximum(a_an[draws].sum(axis=1), 1e-12))
        b_diff_DA = (d_by[draws].sum(axis=1) / np.maximum(d_dn[draws].sum(axis=1), 1e-12)) - (a_ay[draws].sum(axis=1) / np.maximum(a_an[draws].sum(axis=1), 1e-12))
        diff_BA = {
            "diff_pp": round(float(((b_by.sum() / max(b_bn.sum(), 1)) - (a_ay.sum() / max(a_an.sum(), 1))) * 100.0), 2),
            "ci_95_pp": [round(float(x * 100.0), 2) for x in np.quantile(b_diff_BA, [0.025, 0.975])],
        }
        diff_DA = {
            "diff_pp": round(float(((d_by.sum() / max(d_dn.sum(), 1)) - (a_ay.sum() / max(a_an.sum(), 1))) * 100.0), 2),
            "ci_95_pp": [round(float(x * 100.0), 2) for x in np.quantile(b_diff_DA, [0.025, 0.975])],
        }

        # Overall game-level calibration (all valid favorite asks, un-thresholded)
        valid_all = (fA["valid_ask"].to_numpy() & fB["valid_ask"].to_numpy())
        # Score on home-win probability vs home ask
        y_all = sub["home_win"].to_numpy(dtype=float)[valid_all]
        a_all = sub["ya_home"].to_numpy(dtype=float)[valid_all]
        overall = {
            "n_games": int(valid_all.sum()),
            "brier_model": round(brier(p_home_m[valid_all], y_all), 5),
            "brier_mkt": round(brier(p_home_k[valid_all], y_all), 5),
            "brier_blend": round(brier(p_home_b[valid_all], y_all), 5),
            "brier_ask": round(brier(a_all, y_all), 5),
            "ll_model": round(logloss(p_home_m[valid_all], y_all), 5),
            "ll_mkt": round(logloss(p_home_k[valid_all], y_all), 5),
            "ll_blend": round(logloss(p_home_b[valid_all], y_all), 5),
            "ll_ask": round(logloss(a_all, y_all), 5),
        }

        vol_pct = round((int(mask_C.sum()) / max(int(mask_A.sum()), 1)) * 100.0, 1)
        pass_cal = bool(diff_CA["diff_pp"] >= 2.0 and diff_CA["ci_95_pp"][0] > 0.0 and vol_pct >= 20.0)
        pass_edge = any(
            r.get("n", 0) >= 100 and r.get("n_dates", 0) >= 14 and r["roi_cluster_95_pct"][0] > 0.0
            for r in [res_B, res_C_mkt, res_D]
        )
        return {
            "cohort": cohort_name,
            "anchor": mkt_mu_col,
            "n_games": int(len(sub)),
            "n_dates": n_dates,
            "overall": overall,
            "rules": {
                "A": res_A, "B": res_B, "C_vs_mkt": res_C_mkt, "C_vs_mod": res_C_mod,
                "D": res_D, "A_only": res_Ao, "B_only": res_Bo, "C_best_mirror": res_C_mir,
            },
            "c_vol_pct_of_a": vol_pct,
            "paired_diff": {"C_minus_A": diff_CA, "B_minus_A": diff_BA, "D_minus_A": diff_DA},
            "verdicts": {"PASS_CAL": pass_cal, "PASS_EDGE": pass_edge},
        }
    else:
        # Alt spreads: each ticker is (side, strike) with YES outcome y_yes and YES ask ya, NO ask na
        sides = sub["side"].to_numpy(dtype=float)
        strikes = sub["strike"].to_numpy(dtype=float)
        mu_m = sub["mu_model"].to_numpy(dtype=float)
        sd_m = sub["sd_model"].to_numpy(dtype=float)
        mu_k = sub[mkt_mu_col].to_numpy(dtype=float)

        p_yes_m = norm.cdf((sides * mu_m - strikes) / sd_m)
        p_yes_k = norm.cdf((sides * mu_k - strikes) / SD_CLOSE)
        p_yes_b = norm.cdf((sides * (W_MODEL * mu_m + W_MKT * mu_k) - strikes) / SD_BLEND)

        def strike_side_frame(p_y: np.ndarray) -> pd.DataFrame:
            fav_yes = p_y >= 0.5
            p_fav = np.where(fav_yes, p_y, 1.0 - p_y)
            y_fav = np.where(fav_yes, sub["outcome"].to_numpy(dtype=float), 1.0 - sub["outcome"].to_numpy(dtype=float))
            a_fav = np.where(fav_yes, sub["ya"].to_numpy(dtype=float), sub["na"].to_numpy(dtype=float))
            return pd.DataFrame({
                "pt_date": sub["pt_date"].to_numpy(),
                "p": p_fav, "y": y_fav, "ask": a_fav,
                "valid_ask": (a_fav > 0.0) & (a_fav < 1.0),
                "fav_yes": fav_yes,
            })

        fA = strike_side_frame(p_yes_m)
        fB = strike_side_frame(p_yes_k)
        fD = strike_side_frame(p_yes_b)
        mask_A = (fA["p"].to_numpy() >= THRESH) & fA["valid_ask"].to_numpy()
        mask_B = (fB["p"].to_numpy() >= THRESH) & fB["valid_ask"].to_numpy()
        same_side = (fA["fav_yes"].to_numpy() == fB["fav_yes"].to_numpy())
        mask_C = mask_A & mask_B & same_side
        mask_D = (fD["p"].to_numpy() >= THRESH) & fD["valid_ask"].to_numpy()
        mask_Ao = mask_A & ~mask_C
        mask_Bo = mask_B & ~mask_A

        res_A = summarize_rule(fA[mask_A].rename(columns={"p": "pr"}), "pr", "A_model_ge_0.80", n_dates)
        res_B = summarize_rule(fB[mask_B].rename(columns={"p": "pr"}), "pr", "B_mkt_ge_0.80", n_dates)
        res_C_mkt = summarize_rule(fB[mask_C].rename(columns={"p": "pr"}), "pr", "C_both_ge_0.80_vs_mkt_p", n_dates)
        res_D = summarize_rule(fD[mask_D].rename(columns={"p": "pr"}), "pr", "D_blend_ge_0.80", n_dates)
        res_Ao = summarize_rule(fA[mask_Ao].rename(columns={"p": "pr"}), "pr", "A_only_dropped_by_C", n_dates)
        res_Bo = summarize_rule(fB[mask_Bo].rename(columns={"p": "pr"}), "pr", "B_only_missed_by_A", n_dates)

        diff_CA = paired_diff_bootstrap(fA, mask_C, mask_A)
        vol_pct = round((int(mask_C.sum()) / max(int(mask_A.sum()), 1)) * 100.0, 1)
        pass_cal = bool(diff_CA["diff_pp"] >= 2.0 and diff_CA["ci_95_pp"][0] > 0.0 and vol_pct >= 20.0)
        pass_edge = any(
            r.get("n", 0) >= 100 and r.get("n_dates", 0) >= 14 and r["roi_cluster_95_pct"][0] > 0.0
            for r in [res_B, res_C_mkt, res_D]
        )
        return {
            "cohort": cohort_name,
            "anchor": mkt_mu_col,
            "n_strikes": int(len(sub)),
            "n_games": int(sub["game_id"].nunique()),
            "n_dates": n_dates,
            "rules": {"A": res_A, "B": res_B, "C_vs_mkt": res_C_mkt, "D": res_D, "A_only": res_Ao, "B_only": res_Bo},
            "c_vol_pct_of_a": vol_pct,
            "paired_diff": {"C_minus_A": diff_CA},
            "verdicts": {"PASS_CAL": pass_cal, "PASS_EDGE": pass_edge},
        }


def main() -> None:
    print("Loading settled_last_pretip.parquet (KXNCAAMBGAME + KXNCAAMBSPREAD ONLY)...")
    s = pd.read_parquet(ROOT / "research/ncaab/capture/settled_last_pretip.parquet")
    s = s[s["series"].isin(["KXNCAAMBGAME", "KXNCAAMBSPREAD"])].copy()
    s["na"] = pd.to_numeric(s["na"], errors="coerce")
    s["nb"] = pd.to_numeric(s["nb"], errors="coerce")
    s["ya"] = pd.to_numeric(s["ya"], errors="coerce")
    s["yb"] = pd.to_numeric(s["yb"], errors="coerce")
    s["obs"] = pd.to_datetime(s["observed_at"], utc=True)

    g = pd.read_parquet(ROOT / "data/cbb/games.parquet")[[
        "game_id", "start_utc", "home_display", "away_display", "home_name", "away_name",
        "home_score", "away_score", "state"
    ]]
    g["start"] = pd.to_datetime(g["start_utc"], utc=True)
    g["pt_date"] = g["start"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    g["home_win"] = (g["home_score"] > g["away_score"]).astype(float)

    s = s.merge(g, on="game_id", how="inner")
    pre_drop = len(s)
    # Strict pre-tip & two-sided filter
    s = s[(s["obs"] < s["start"]) & (s["yb"] > 0.0) & (s["ya"] < 1.0) & (s["yb"] < s["ya"])].copy()
    s["mid"] = 0.5 * (s["ya"] + s["yb"])
    print(f"Kept {len(s)} / {pre_drop} strict pre-tip two-sided rows (GAME={int((s['series']=='KXNCAAMBGAME').sum())}, SPREAD={int((s['series']=='KXNCAAMBSPREAD').sum())})")

    # Fit mu_kalshi (and leave-one-out mu_kalshi_loo for SPREAD!)
    sp = s[s["series"] == "KXNCAAMBSPREAD"].copy()
    mu_kalshi_map: dict[int, float] = {}
    mu_kalshi_nstrikes: dict[int, int] = {}
    sp_loo_map: dict[tuple[int, str], float] = {}
    for gid, grp in sp.groupby("game_id"):
        val = grp[(grp["mid"] > 0.03) & (grp["mid"] < 0.97)]
        if len(val) >= 3:
            sides = val["side"].to_numpy(dtype=float)
            strikes = val["strike"].to_numpy(dtype=float)
            mids = val["mid"].to_numpy(dtype=float)
            mu_kalshi_map[int(gid)] = fit_mu_kalshi(sides, strikes, mids)
            mu_kalshi_nstrikes[int(gid)] = len(val)
            # LOO for strikes inside val (and full game mu for extreme strikes outside val)
            if len(val) >= 4:
                tickers = val["ticker"].to_numpy()
                for i in range(len(val)):
                    keep = np.ones(len(val), dtype=bool)
                    keep[i] = False
                    sp_loo_map[(int(gid), str(tickers[i]))] = fit_mu_kalshi(sides[keep], strikes[keep], mids[keep])
            for row in grp.itertuples(index=False):
                if (int(gid), str(row.ticker)) not in sp_loo_map and not (0.03 < row.mid < 0.97):
                    sp_loo_map[(int(gid), str(row.ticker))] = mu_kalshi_map[int(gid)]

    print(f"Fitted mu_kalshi for {len(mu_kalshi_map)} games (>=3 valid mid strikes in (0.03, 0.97)).")

    # Match frozen pre-tip forecasts strictly created_at <= observed_at
    print("Matching frozen pre-tip forecasts (strict created_at <= obs)...")
    fc = load_forecasts_pretip(s[["game_id", "obs"]])
    print(f"Matched {len(fc)} (game_id, obs) forecast pairs.")

    # Load DK closes
    cl = pd.read_parquet(ROOT / "data/cbb/closing_lines.parquet")[["game_id", "book", "home_spread"]]
    cl["mu_dk_close"] = -pd.to_numeric(cl["home_spread"], errors="coerce")
    # Deduplicate on game_id (DraftKings already prioritized in closing_lines)
    cl = cl.dropna(subset=["mu_dk_close"]).drop_duplicates(subset=["game_id"], keep="first")

    # Build KXNCAAMBGAME one-row-per-game table
    gm = s[s["series"] == "KXNCAAMBGAME"].copy()
    gm_home = gm[gm["side"] == 1.0][["game_id", "obs", "ya", "yb", "na", "nb"]].rename(
        columns={"ya": "ya_home", "yb": "yb_home", "na": "na_home", "nb": "nb_home"}
    )
    gm_away = gm[gm["side"] == -1.0][["game_id", "ya", "yb", "na", "nb"]].rename(
        columns={"ya": "ya_away", "yb": "yb_away", "na": "na_away", "nb": "nb_away"}
    )
    games_tbl = gm_home.merge(gm_away, on="game_id", how="inner")
    games_tbl = games_tbl.merge(
        g[["game_id", "pt_date", "start", "home_display", "away_display", "home_name", "away_name", "home_win", "home_score", "away_score"]],
        on="game_id", how="inner"
    )
    games_tbl = games_tbl.merge(fc, on=["game_id", "obs"], how="left")
    games_tbl = games_tbl.merge(cl[["game_id", "mu_dk_close"]], on="game_id", how="left")
    games_tbl["mu_kalshi"] = games_tbl["game_id"].map(mu_kalshi_map)

    # Load DK opens and check sign correlation vs DK close!
    print("Reading DraftKings is_open=1 rows from cbb_game_lines.sqlite3 (read-only)...")
    dk_open, dk_open_stats = load_dk_opens(games_tbl[["game_id", "pt_date", "start", "home_display", "away_display", "home_name", "away_name"]])
    games_tbl = games_tbl.merge(dk_open, on="game_id", how="left")
    sign_chk = games_tbl.dropna(subset=["mu_dk_open", "mu_dk_close"])
    if len(sign_chk) >= 10:
        corr = float(np.corrcoef(sign_chk["mu_dk_open"], sign_chk["mu_dk_close"])[0, 1])
        dk_open_stats["corr_vs_dk_close"] = round(corr, 4)
        if corr < -0.5:
            games_tbl["mu_dk_open"] = -games_tbl["mu_dk_open"]
            dk_open_stats["sign_flipped"] = True
    print("DK open stats:", dk_open_stats)

    # Sanity check p_home_win_fc vs Phi(mu_model / sd_model)
    valid_fc = games_tbl.dropna(subset=["p_home_win_fc", "mu_model", "sd_model"])
    p_diff = np.abs(valid_fc["p_home_win_fc"] - norm.cdf(valid_fc["mu_model"] / valid_fc["sd_model"]))
    print(f"p_home_win vs Phi(mu/sd) max_diff={p_diff.max():.6f}, median={p_diff.median():.6f}")

    # Run GAME evaluations
    reg = games_tbl[games_tbl["min_games"] >= 5].copy()
    early = games_tbl[games_tbl["min_games"] < 5].copy()
    reg_post_dec2 = reg[reg["pt_date"] >= "2026-12-03"].copy()

    results = {
        "meta": {
            "study": "research/ncaab/leg_gate_kalshi",
            "prereg_commit": "49b97d9bf",
            "sd_close": SD_CLOSE,
            "sd_blend": SD_BLEND,
            "w_model": W_MODEL,
            "thresh": THRESH,
            "boot_b": BOOT_B,
            "boot_seed": BOOT_SEED,
            "n_games_both_sides_pretip": int(len(games_tbl)),
            "n_games_matched_fc": int(games_tbl["mu_model"].notna().sum()),
            "n_games_reg_min5": int(len(reg)),
            "n_games_early_lt5": int(len(early)),
            "n_games_reg_with_mu_kalshi": int(reg["mu_kalshi"].notna().sum()),
            "n_games_reg_with_dk_close": int(reg["mu_dk_close"].notna().sum()),
            "n_games_reg_with_dk_open": int(reg["mu_dk_open"].notna().sum()),
            "pt_date_range": [str(games_tbl["pt_date"].min()), str(games_tbl["pt_date"].max())],
            "n_pt_dates": int(games_tbl["pt_date"].nunique()),
            "dk_open_stats": dk_open_stats,
        },
        "game_primary_reg_kalshi": evaluate_cohort(reg, "mu_kalshi", "GAME_reg_mu_kalshi", is_game=True),
        "game_post_dec2_reg_kalshi": evaluate_cohort(reg_post_dec2, "mu_kalshi", "GAME_post_dec2_reg_mu_kalshi", is_game=True),
        "game_all_min_games_kalshi": evaluate_cohort(games_tbl, "mu_kalshi", "GAME_all_mu_kalshi", is_game=True),
        "game_early_lt5_kalshi": evaluate_cohort(early, "mu_kalshi", "GAME_early_lt5_mu_kalshi", is_game=True),
        "game_reg_dk_close_parity": evaluate_cohort(reg, "mu_dk_close", "GAME_reg_mu_dk_close_parity", is_game=True),
        "game_reg_dk_open_diag": evaluate_cohort(reg, "mu_dk_open", "GAME_reg_mu_dk_open_diag", is_game=True),
    }

    # Build KXNCAAMBSPREAD evaluations
    sp = sp.merge(fc, on=["game_id", "obs"], how="left")
    sp = sp.merge(cl[["game_id", "mu_dk_close"]], on="game_id", how="left")
    sp["mu_kalshi_loo"] = [sp_loo_map.get((int(r.game_id), str(r.ticker)), np.nan) for r in sp.itertuples(index=False)]
    sp_reg = sp[sp["min_games"] >= 5].copy()
    results["spread_reg_kalshi_loo"] = evaluate_cohort(sp_reg, "mu_kalshi_loo", "SPREAD_reg_mu_kalshi_loo", is_game=False)
    results["spread_reg_dk_close"] = evaluate_cohort(sp_reg, "mu_dk_close", "SPREAD_reg_mu_dk_close", is_game=False)

    # Check GAME vs SPREAD anchor discrepancy on floor-test legs (model >= 0.80 vs kalshi >= 0.80)
    with open(OUT_DIR / "results.json", "w") as f:
        json.dump(results, f, indent=2)

    print("=== KEY RESULTS ===")
    for k in [
        "game_primary_reg_kalshi", "game_post_dec2_reg_kalshi", "game_all_min_games_kalshi",
        "game_reg_dk_close_parity", "game_reg_dk_open_diag",
        "spread_reg_kalshi_loo", "spread_reg_dk_close"
    ]:
        blk = results[k]
        print(f"\n--- {k} (n={blk.get('n_games', blk.get('n_strikes', 0))}, dates={blk.get('n_dates', 0)}) ---")
        if "verdicts" in blk:
            print("Verdicts:", blk["verdicts"], "C vol%:", blk.get("c_vol_pct_of_a"), "C-A:", blk["paired_diff"]["C_minus_A"])
            for rk, rv in blk["rules"].items():
                if rv.get("n", 0) > 0:
                    print(f"  {rk:12s} n={rv['n']:4d} hit={rv['hit']:.4f} pred={rv['mean_pred']:.4f} gap={rv['obs_minus_pred_pp']:+6.2f}pp ask={rv['mean_ask']:.4f} fee={rv['mean_fee']:.4f} hit-cost={rv['hit_minus_cost_pp']:+6.2f}pp ROI={rv['roi_pct']:+6.2f}% {rv['roi_cluster_95_pct']} ceil={rv['roi_ceil_pct']:+6.2f}%")


if __name__ == "__main__":
    main()
