#!/usr/bin/env python3
"""Exp 319: NBA Post-OT & Won-OT Fatigue — Walk-Forward OOS Alt-Spread Ladder,
80%-Band Veto, Close-Win Control & Kalshi KXNBASPREAD Calibration (Scout #397).

Paper-only offline backtest. Read-only inputs.
Spec SHA-256: d1839848619e79b7ccf66248f17e2b56a61fa2d445cdb31df7f3dbcd11819459
"""
import datetime as dt
import glob
import json
import math
import os
import sqlite3
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
SL = os.path.join(BASE, "research/strategy_lab")
WS = os.path.join(BASE, "research/web_scout")
SPEC_SHA = "d1839848619e79b7ccf66248f17e2b56a61fa2d445cdb31df7f3dbcd11819459"


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def pick_spread(items):
    for prov in ("DraftKings", "ESPN BET"):
        for it in items:
            if it.get("provider") == prov and it.get("home_close_spread") not in (None, "", "OFF"):
                try:
                    return float(str(it["home_close_spread"]).replace("+", "")), prov
                except Exception:
                    pass
    return None, None


def load_hist() -> pd.DataFrame:
    tg = pd.read_pickle(os.path.join(BASE, "data/nba_factors/team_games.pkl"))
    tg = tg[tg.season.isin([2023, 2024, 2025])].copy()
    odds = json.load(open(os.path.join(WS, "scout396_espn_nba_hist_odds.json")))
    hs = {}
    for gid in tg.gid.unique():
        sp, _ = pick_spread(odds.get(str(gid), []))
        if sp is not None:
            hs[str(gid)] = sp
    tg["gid"] = tg.gid.astype(str)
    tg["home_spread"] = tg.gid.map(hs)
    tg["team_spread"] = np.where(tg.home == 1, tg.home_spread, -tg.home_spread)
    tg["ats_resid"] = tg.margin + tg.team_spread
    tg["date_d"] = pd.to_datetime(tg.date)
    tg = tg.sort_values(["team", "date_d"]).reset_index(drop=True)
    tg["prev_margin"] = tg.groupby("team")["margin"].shift(1)
    tg["prev_gid"] = tg.groupby("team")["gid"].shift(1)
    tg["prev_periods"] = tg.groupby("team")["periods"].shift(1)
    tg["prev_ot_calc"] = (tg["prev_periods"] > 4).astype(int)
    H = tg.dropna(subset=["home_spread", "prev_gid"]).copy()
    H["rest"] = H["rest_days"].astype(float)
    opp_prev = H.set_index(["gid", "team"])["prev_ot_calc"].to_dict()
    H["opp_prev_ot"] = [opp_prev.get((g, o), 0) for g, o in zip(H["gid"], H["opp"])]
    H["season_label"] = H["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    return H[["gid", "season", "season_label", "date_d", "team", "opp", "home",
              "margin", "team_spread", "ats_resid", "rest", "prev_ot_calc",
              "opp_prev_ot", "prev_margin"]].rename(columns={"prev_ot_calc": "prev_ot"})


def load_2026() -> pd.DataFrame:
    rows = []
    for f in sorted(glob.glob(os.path.join(BASE, "data/raw/nba_v2/summary/*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        comp = d["header"]["competitions"][0]
        if not comp.get("status", {}).get("type", {}).get("completed"):
            continue
        cs = {c["homeAway"]: c for c in comp["competitors"]}
        pc = (d.get("pickcenter") or [{}])[0]
        if pc.get("spread") is None:
            continue
        per = max(len(cs["home"].get("linescores") or []), comp.get("status", {}).get("period") or 4)
        t = dt.datetime.fromisoformat(comp["date"].replace("Z", "+00:00")) - dt.timedelta(hours=6)
        # Filter to Oct 20 - Dec 22, 2026 regular season
        if t.date() < dt.date(2026, 10, 20) or t.date() > dt.date(2026, 12, 22):
            continue
        hp, ap = float(cs["home"]["score"]), float(cs["away"]["score"])
        ht, at = cs["home"]["team"]["abbreviation"], cs["away"]["team"]["abbreviation"]
        hs = float(pc["spread"])
        gid = str(comp["id"])
        for is_h, tm, op, mg, sp in ((1, ht, at, hp - ap, hs), (0, at, ht, ap - hp, -hs)):
            rows.append({
                "gid": gid, "season": 2026, "season_label": "2026-27",
                "date_d": pd.Timestamp(t.date()), "team": tm, "opp": op, "home": is_h,
                "margin": mg, "team_spread": sp, "ats_resid": mg + sp, "periods": per,
            })
    df = pd.DataFrame(rows).sort_values(["team", "date_d", "gid"]).reset_index(drop=True)
    df["prev_margin"] = df.groupby("team")["margin"].shift(1)
    df["prev_gid"] = df.groupby("team")["gid"].shift(1)
    df["prev_periods"] = df.groupby("team")["periods"].shift(1)
    df["prev_date"] = df.groupby("team")["date_d"].shift(1)
    df["rest"] = (df["date_d"] - df["prev_date"]).dt.days - 1
    df["prev_ot"] = (df["prev_periods"] > 4).astype(int)
    df = df.dropna(subset=["prev_gid"]).copy()
    opp_prev = df.set_index(["gid", "team"])["prev_ot"].to_dict()
    df["opp_prev_ot"] = [opp_prev.get((g, o), 0) for g, o in zip(df["gid"], df["opp"])]
    return df[["gid", "season", "season_label", "date_d", "team", "opp", "home",
               "margin", "team_spread", "ats_resid", "rest", "prev_ot",
               "opp_prev_ot", "prev_margin"]]


def load_kalshi_half_spreads() -> dict:
    conn = sqlite3.connect(f"file:{os.path.join(BASE, 'data/snapshots.db')}?mode=ro", uri=True)
    cur = conn.cursor()
    bands = {
        "band_80": (0.72, 0.90),
        "band_50": (0.40, 0.60),
        "band_39": (0.25, 0.45),
        "all": (0.01, 0.99),
    }
    out = {}
    for k, (lo, hi) in bands.items():
        cur.execute(
            "SELECT COUNT(*), AVG(yes_ask - yes_bid) FROM kalshi_ladder_snapshot "
            "WHERE series='KXNBASPREAD' AND yes_ask >= ? AND yes_ask <= ? "
            "AND yes_bid > 0 AND yes_ask > yes_bid",
            (lo, hi),
        )
        cnt, avg_sp = cur.fetchone()
        out[k] = {"n": int(cnt or 0), "mean_spread": float(avg_sp or 0.02), "half_spread": float((avg_sp or 0.02) / 2.0)}
    conn.close()
    return out


def kalshi_taker_roi(hit: np.ndarray, p_mid: np.ndarray, half_spread: float) -> np.ndarray:
    p_ask = np.clip(p_mid + half_spread, 0.01, 0.99)
    fee = 0.07 * p_ask * (1.0 - p_ask)
    cost = p_ask + fee
    return (hit - cost) / cost


def kalshi_maker_roi(hit: np.ndarray, p_mid: np.ndarray) -> np.ndarray:
    cost = np.clip(p_mid, 0.01, 0.99)
    return (hit - cost) / cost


def ats_110_roi(opp_ats_resid: np.ndarray) -> np.ndarray:
    # Fade team => bet opponent ATS at -110 (win +100/110, loss -1, push 0)
    win = (opp_ats_resid > 0).astype(float)
    loss = (opp_ats_resid < 0).astype(float)
    return win * (100.0 / 110.0) - loss


def cluster_boot_mean(vals: np.ndarray, clusters: np.ndarray, B: int = 2000, seed: int = 319):
    rng = np.random.default_rng(seed)
    uniq = np.unique(clusters)
    # Map cluster -> indices
    idx_map = [np.where(clusters == u)[0] for u in uniq]
    n_c = len(uniq)
    point = float(np.mean(vals)) if len(vals) else float("nan")
    if n_c < 2:
        return point, float("nan"), float("nan"), float("nan")
    boots = np.empty(B, dtype=float)
    for b in range(B):
        draw = rng.integers(0, n_c, size=n_c)
        idxs = np.concatenate([idx_map[i] for i in draw])
        boots[b] = float(np.mean(vals[idxs]))
    lo, hi = float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))
    # Two-sided bootstrap p-value against 0
    p_two = 2.0 * min(float(np.mean(boots <= 0.0)), float(np.mean(boots >= 0.0)))
    return point, lo, hi, min(1.0, p_two)


def cluster_boot_diff(vals_a: np.ndarray, cl_a: np.ndarray, vals_b: np.ndarray, cl_b: np.ndarray, B: int = 2000, seed: int = 319):
    rng = np.random.default_rng(seed)
    # Cluster by union of games so paired/shared games resample together
    all_cl = np.unique(np.concatenate([cl_a, cl_b]))
    map_a = {u: np.where(cl_a == u)[0] for u in np.unique(cl_a)}
    map_b = {u: np.where(cl_b == u)[0] for u in np.unique(cl_b)}
    point = float(np.mean(vals_a) - np.mean(vals_b))
    n_c = len(all_cl)
    boots = np.empty(B, dtype=float)
    # Precompute per-cluster sums and counts for fast vector resampling
    sum_a = np.array([vals_a[map_a[u]].sum() if u in map_a else 0.0 for u in all_cl])
    cnt_a = np.array([len(map_a[u]) if u in map_a else 0 for u in all_cl], dtype=float)
    sum_b = np.array([vals_b[map_b[u]].sum() if u in map_b else 0.0 for u in all_cl])
    cnt_b = np.array([len(map_b[u]) if u in map_b else 0 for u in all_cl], dtype=float)
    for b in range(B):
        draw = rng.integers(0, n_c, size=n_c)
        ca = cnt_a[draw].sum()
        cb = cnt_b[draw].sum()
        if ca == 0 or cb == 0:
            boots[b] = point
        else:
            boots[b] = (sum_a[draw].sum() / ca) - (sum_b[draw].sum() / cb)
    lo, hi = float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))
    p_two = 2.0 * min(float(np.mean(boots <= 0.0)), float(np.mean(boots >= 0.0)))
    return point, lo, hi, min(1.0, p_two)


def bh_and_holm(pvals: list[float]):
    m = len(pvals)
    order = np.argsort(pvals)
    # BH
    bh = np.empty(m, dtype=float)
    running = 1.0
    for rank_rev in range(m - 1, -1, -1):
        idx = order[rank_rev]
        rank = rank_rev + 1
        val = min(running, pvals[idx] * m / rank)
        running = val
        bh[idx] = min(1.0, val)
    # Holm
    holm = np.empty(m, dtype=float)
    running_h = 0.0
    for rank0, idx in enumerate(order):
        val = max(running_h, pvals[idx] * (m - rank0))
        running_h = val
        holm[idx] = min(1.0, val)
    return bh.tolist(), holm.tolist()


def main():
    hist = load_hist()
    cur26 = load_2026()
    df = pd.concat([hist, cur26], ignore_index=True)

    # Flags
    df["single_prev_ot"] = (df["prev_ot"] == 1) & (df["opp_prev_ot"] == 0)
    df["won_prev_ot"] = df["single_prev_ot"] & (df["prev_margin"] > 0)
    df["lost_prev_ot"] = df["single_prev_ot"] & (df["prev_margin"] < 0)
    df["non_ot_base"] = (df["prev_ot"] == 0) & (df["opp_prev_ot"] == 0)
    df["won_non_ot_close"] = df["non_ot_base"] & (df["prev_margin"] >= 1) & (df["prev_margin"] <= 5)
    df["opp_ats_resid"] = -df["ats_resid"]

    # Expanding-window sigma_{<S} fit strictly on non_ot_base in prior seasons
    sigmas = {}
    for s in (2024, 2025, 2026):
        prior = df[(df["season"] < s) & df["non_ot_base"]]
        sigmas[s] = float(prior["ats_resid"].std(ddof=1))

    hs_map = load_kalshi_half_spreads()

    # Walk-forward OOS slice: seasons 2024, 2025, 2026
    oos = df[df["season"].isin([2024, 2025, 2026])].copy()
    oos["sigma_prior"] = oos["season"].map(sigmas)

    # Fair-mid probabilities from expanding-window prior-season normal CDF
    oos["p_mid_opp_80"] = [norm_cdf(10.5 / s) for s in oos["sigma_prior"]]
    oos["p_mid_opp_50"] = 0.50
    oos["p_mid_opp_39"] = [norm_cdf(-3.5 / s) for s in oos["sigma_prior"]]

    # Outcomes (YES/NO never pooled)
    oos["team_hit_80"] = (oos["ats_resid"] > -10.5).astype(float)
    oos["team_hit_70"] = (oos["ats_resid"] > -6.5).astype(float)
    oos["opp_hit_80"] = (oos["opp_ats_resid"] > -10.5).astype(float)
    oos["opp_hit_50"] = (oos["opp_ats_resid"] > 0.0).astype(float)
    oos["opp_hit_39"] = (oos["opp_ats_resid"] > 3.5).astype(float)

    base_oos = oos[oos["non_ot_base"]]
    any_ot_oos = oos[oos["single_prev_ot"]]
    won_ot_oos = oos[oos["won_prev_ot"]]
    lost_ot_oos = oos[oos["lost_prev_ot"]]
    close_win_oos = oos[oos["won_non_ot_close"]]

    s26 = oos[oos["season"] == 2026]
    won_ot_26 = s26[s26["won_prev_ot"]]
    base_26 = s26[s26["non_ot_base"]]

    cells = []

    def add_diff_cell(cid, desc, unit, a_df, col, b_df, seed_off, scale=1.0):
        pt, lo, hi, p = cluster_boot_diff(
            a_df[col].to_numpy() * scale, a_df["gid"].to_numpy(),
            b_df[col].to_numpy() * scale, b_df["gid"].to_numpy(),
            B=2000, seed=319 + seed_off,
        )
        # Per-season point estimates
        per_s = {}
        for sl in ("2023-24", "2024-25", "2025-26", "2026-27"):
            sub_a = df[df["season_label"] == sl]
            # recompute column on df if needed
            per_s[sl] = None
        cells.append({
            "id": cid, "desc": desc, "unit": unit,
            "n_a": int(len(a_df)), "n_b": int(len(b_df)),
            "mean_a": float(a_df[col].mean() * scale), "mean_b": float(b_df[col].mean() * scale),
            "point": pt, "ci_lo": lo, "ci_hi": hi, "p_raw": p,
        })

    def add_roi_cell(cid, desc, sub_df, roi_arr, seed_off):
        pt, lo, hi, p = cluster_boot_mean(roi_arr * 100.0, sub_df["gid"].to_numpy(), B=2000, seed=319 + seed_off)
        by_s = {}
        for sl in ("2024-25", "2025-26", "2026-27"):
            m = (sub_df["season_label"] == sl).to_numpy()
            by_s[sl] = {"n": int(m.sum()), "roi_pct": float(roi_arr[m].mean() * 100.0) if m.sum() else None}
        cells.append({
            "id": cid, "desc": desc, "unit": "ROI %",
            "n_a": int(len(sub_df)), "n_b": 0,
            "point": pt, "ci_lo": lo, "ci_hi": hi, "p_raw": p,
            "by_season": by_s,
        })

    # C01..C04: ATS residual diffs
    add_diff_cell("C01", "OOS any_prev_ot vs non_ot ATS resid", "pts", any_ot_oos, "ats_resid", base_oos, 1)
    add_diff_cell("C02", "OOS won_prev_ot vs non_ot ATS resid", "pts", won_ot_oos, "ats_resid", base_oos, 2)
    add_diff_cell("C03", "OOS lost_prev_ot vs non_ot ATS resid [control]", "pts", lost_ot_oos, "ats_resid", base_oos, 3)
    add_diff_cell("C04", "OOS won_prev_ot vs won_non_ot_close(1-5) ATS resid [falsification]", "pts", won_ot_oos, "ats_resid", close_win_oos, 4)

    # C05..C06: -110 main-line ATS fade
    add_roi_cell("C05", "OOS Fade won_prev_ot at -110 main-line ATS", won_ot_oos, ats_110_roi(won_ot_oos["opp_ats_resid"].to_numpy()), 5)
    add_roi_cell("C06", "OOS Fade any_prev_ot at -110 main-line ATS", any_ot_oos, ats_110_roi(any_ot_oos["opp_ats_resid"].to_numpy()), 6)

    # C07..C08: VETO 80%-band and 70%-band alt-spread YES on won_prev_ot
    add_diff_cell("C07", "VETO OOS won_prev_ot 80%-band YES (ats>-10.5) vs non_ot", "pp", won_ot_oos, "team_hit_80", base_oos, 7, scale=100.0)
    add_diff_cell("C08", "VETO OOS won_prev_ot 70%-band YES (ats>-6.5) vs non_ot", "pp", won_ot_oos, "team_hit_70", base_oos, 8, scale=100.0)

    # C09..C14: Kalshi alt-spread ladder maker vs taker on opponent YES
    add_roi_cell("C09", "OOS Fade won_prev_ot opp 80%-band YES (synth 0% maker)", won_ot_oos,
                 kalshi_maker_roi(won_ot_oos["opp_hit_80"].to_numpy(), won_ot_oos["p_mid_opp_80"].to_numpy()), 9)
    add_roi_cell("C10", "OOS Fade won_prev_ot opp 80%-band YES (Kalshi taker)", won_ot_oos,
                 kalshi_taker_roi(won_ot_oos["opp_hit_80"].to_numpy(), won_ot_oos["p_mid_opp_80"].to_numpy(), hs_map["band_80"]["half_spread"]), 10)
    add_roi_cell("C11", "OOS Fade won_prev_ot opp main-line YES (synth 0% maker)", won_ot_oos,
                 kalshi_maker_roi(won_ot_oos["opp_hit_50"].to_numpy(), won_ot_oos["p_mid_opp_50"].to_numpy()), 11)
    add_roi_cell("C12", "OOS Fade won_prev_ot opp main-line YES (Kalshi taker)", won_ot_oos,
                 kalshi_taker_roi(won_ot_oos["opp_hit_50"].to_numpy(), won_ot_oos["p_mid_opp_50"].to_numpy(), hs_map["band_50"]["half_spread"]), 12)
    add_roi_cell("C13", "OOS Fade won_prev_ot opp +3.5 aggr YES (synth 0% maker)", won_ot_oos,
                 kalshi_maker_roi(won_ot_oos["opp_hit_39"].to_numpy(), won_ot_oos["p_mid_opp_39"].to_numpy()), 13)
    add_roi_cell("C14", "OOS Fade won_prev_ot opp +3.5 aggr YES (Kalshi taker)", won_ot_oos,
                 kalshi_taker_roi(won_ot_oos["opp_hit_39"].to_numpy(), won_ot_oos["p_mid_opp_39"].to_numpy(), hs_map["band_39"]["half_spread"]), 14)

    # C15..C16: Conditioning splits (rest <= 1, favorite)
    won_r1 = won_ot_oos[won_ot_oos["rest"] <= 1]
    won_fav = won_ot_oos[won_ot_oos["team_spread"] < 0]
    add_roi_cell("C15", "OOS Fade won_prev_ot (rest<=1) opp main-line YES (Kalshi taker)", won_r1,
                 kalshi_taker_roi(won_r1["opp_hit_50"].to_numpy(), won_r1["p_mid_opp_50"].to_numpy(), hs_map["band_50"]["half_spread"]), 15)
    add_roi_cell("C16", "OOS Fade won_prev_ot (favorite) opp main-line YES (Kalshi taker)", won_fav,
                 kalshi_taker_roi(won_fav["opp_hit_50"].to_numpy(), won_fav["p_mid_opp_50"].to_numpy(), hs_map["band_50"]["half_spread"]), 16)

    # C17..C18: 2026-27 slice checks
    add_diff_cell("C17", "2026-27 slice won_prev_ot vs non_ot ATS resid", "pts", won_ot_26, "ats_resid", base_26, 17)
    add_diff_cell("C18", "2026-27 slice won_prev_ot 80%-band YES (ats>-10.5) vs non_ot", "pp", won_ot_26, "team_hit_80", base_26, 18, scale=100.0)

    pvals = [c["p_raw"] for c in cells]
    bh_q, holm_p = bh_and_holm(pvals)
    for c, q, h in zip(cells, bh_q, holm_p):
        c["bh_q"] = q
        c["holm_p"] = h

    # Per-season stability diagnostics across all 4 seasons
    df["team_hit_80"] = (df["ats_resid"] > -10.5).astype(float)
    df["team_hit_70"] = (df["ats_resid"] > -6.5).astype(float)
    season_diag = {}
    for sl in ("2023-24", "2024-25", "2025-26", "2026-27"):
        sub = df[df["season_label"] == sl]
        b = sub[sub["non_ot_base"]]
        w = sub[sub["won_prev_ot"]]
        l = sub[sub["lost_prev_ot"]]
        cw = sub[sub["won_non_ot_close"]]
        season_diag[sl] = {
            "n_base": int(len(b)),
            "n_won_ot": int(len(w)),
            "won_ot_ats_mean": float(w["ats_resid"].mean()) if len(w) else None,
            "lost_ot_ats_mean": float(l["ats_resid"].mean()) if len(l) else None,
            "close_win_ats_mean": float(cw["ats_resid"].mean()) if len(cw) else None,
            "won_ot_hit80_pp": float(w["team_hit_80"].mean() * 100.0) if len(w) else None,
            "base_hit80_pp": float(b["team_hit_80"].mean() * 100.0) if len(b) else None,
            "diff_hit80_pp": float((w["team_hit_80"].mean() - b["team_hit_80"].mean()) * 100.0) if len(w) else None,
            "won_ot_fade_110_roi_pct": float(ats_110_roi(-w["ats_resid"].to_numpy()).mean() * 100.0) if len(w) else None,
        }

    out = {
        "exp": 319,
        "spec_sha256": SPEC_SHA,
        "n_total_team_games": int(len(df)),
        "n_hist": int(len(hist)),
        "n_2026": int(len(cur26)),
        "expanding_sigmas": sigmas,
        "kalshi_half_spreads": hs_map,
        "season_diagnostics": season_diag,
        "cells": cells,
    }
    json_path = os.path.join(SL, "exp319_nba_post_ot_ladder.json")
    with open(json_path, "w") as f:
        json.dump(out, f, indent=2)

    # Print concise summary table
    print(f"Exp 319 complete: hist={len(hist)}, 2026-27={len(cur26)}, sigmas={sigmas}")
    print("Kalshi KXNBASPREAD half-spreads:", {k: round(v['half_spread']*100, 3) for k, v in hs_map.items()})
    print("\n--- PER-SEASON DIAGNOSTICS (won_prev_ot vs controls) ---")
    for sl, d in season_diag.items():
        print(f"  {sl}: n_won_ot={d['n_won_ot']:2d} | won_ot_ats={d['won_ot_ats_mean']:+6.2f} | lost_ot={d['lost_ot_ats_mean']:+6.2f} | close_win={d['close_win_ats_mean']:+5.2f} | hit80_diff={d['diff_hit80_pp']:+6.2f}pp | fade_-110={d['won_ot_fade_110_roi_pct']:+6.2f}%")
    print("\n--- 18 FORMAL CELLS (Walk-Forward OOS 2024-25..2026-27 + 2026-27 slice) ---")
    for c in cells:
        print(f"  {c['id']} (n={c['n_a']:3d}): {c['point']:+7.2f} {c['unit']:5s} [{c['ci_lo']:+7.2f}, {c['ci_hi']:+7.2f}] p={c['p_raw']:.3f} q={c['bh_q']:.3f} holm={c['holm_p']:.3f} | {c['desc']}")


if __name__ == "__main__":
    main()
