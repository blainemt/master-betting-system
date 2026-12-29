#!/usr/bin/env python3
"""
Exp 314: NFL Primetime (SNF/MNF) High-Total (>=44) Game-Total & Team-Total Under
Walk-Forward OOS + Kalshi Maker/Taker Execution (Scout #386/#387/#384).
Paper-only, offline, read-only on data/raw/nfl_games.csv and data/snapshots.db.
"""
import hashlib
import json
import math
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path("/workspace/master-betting")
SL = REPO / "research" / "strategy_lab"
SPEC_PATH = SL / "exp314_spec.md"
OUT_JSON = SL / "exp314_nfl_primetime_totals.json"
OUT_MD = SL / "exp314_nfl_primetime_totals.md"

SEED = 314
N_BOOT = 2000


def american_profit_per_dollar(odds: float) -> float:
    """Net profit per $1 risked on a win (American odds)."""
    if pd.isna(odds) or odds == 0:
        odds = -110.0
    if odds > 0:
        return odds / 100.0
    return 100.0 / abs(odds)


def kalshi_fee(p: float, coeff: float) -> float:
    """Kalshi quadratic fee rounded up to centicent ($0.0001) per $1 contract."""
    if coeff <= 0 or p <= 0 or p >= 1:
        return 0.0
    raw = coeff * p * (1.0 - p)
    return math.ceil(raw * 10000.0) / 10000.0


def binary_roi(y: np.ndarray, price: np.ndarray, fee_coeff: float) -> np.ndarray:
    """Per-dollar ROI on a binary $1 contract bought at price + quadratic fee."""
    cost = np.array([min(0.9999, max(0.0001, p) + kalshi_fee(min(0.9999, max(0.0001, p)), fee_coeff)) for p in price])
    return (y - cost) / cost


def load_kalshi_half_spread() -> dict:
    """Measure empirical Kalshi KXNFLTOTAL bid-ask half-spreads from data/snapshots.db."""
    con = sqlite3.connect(str(REPO / "data" / "snapshots.db"))
    rows = con.execute(
        """
        SELECT ticker, line, yes_bid, yes_ask, no_bid, no_ask, fetched_at
        FROM kalshi_ladder_snapshot
        WHERE ticker LIKE 'KXNFLTOTAL%'
          AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
          AND no_bid IS NOT NULL AND no_ask IS NOT NULL
        """
    ).fetchall()
    con.close()
    if not rows:
        return {"n_rows": 0, "no_half_spread_80band": 0.015, "no_half_spread_all": 0.015}
    dfk = pd.DataFrame(rows, columns=["ticker", "line", "yes_bid", "yes_ask", "no_bid", "no_ask", "fetched_at"])
    # Normalize cents vs dollars if needed
    if dfk["yes_ask"].max() > 1.5:
        for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"]:
            dfk[c] = dfk[c] / 100.0
    dfk["no_mid"] = 0.5 * (dfk["no_bid"] + dfk["no_ask"])
    dfk["no_spread"] = dfk["no_ask"] - dfk["no_bid"]
    dfk["yes_mid"] = 0.5 * (dfk["yes_bid"] + dfk["yes_ask"])
    dfk["yes_spread"] = dfk["yes_ask"] - dfk["yes_bid"]
    # Filter active quotes (spread >= 0 and ask < 0.99 and bid > 0.01)
    act = dfk[(dfk["no_spread"] >= 0) & (dfk["no_bid"] > 0.01) & (dfk["no_ask"] < 0.99)]
    band80 = act[(act["no_mid"] >= 0.70) & (act["no_mid"] <= 0.90)]
    band50 = act[(act["no_mid"] >= 0.40) & (act["no_mid"] <= 0.60)]
    return {
        "n_rows": int(len(dfk)),
        "n_active": int(len(act)),
        "n_band80": int(len(band80)),
        "n_band50": int(len(band50)),
        "no_spread_all_mean": float(act["no_spread"].mean()) if len(act) else 0.03,
        "no_half_spread_all": float(0.5 * act["no_spread"].mean()) if len(act) else 0.015,
        "no_spread_80band_mean": float(band80["no_spread"].mean()) if len(band80) else 0.03,
        "no_half_spread_80band": float(0.5 * band80["no_spread"].mean()) if len(band80) else 0.015,
        "no_spread_50band_mean": float(band50["no_spread"].mean()) if len(band50) else 0.03,
        "no_half_spread_50band": float(0.5 * band50["no_spread"].mean()) if len(band50) else 0.015,
    }


def boot_mean_ci_p(vals: np.ndarray, cluster_ids: np.ndarray, rng: np.random.Generator, null: float = 0.0):
    """Cluster-bootstrap mean, 95% CI, and two-sided p-value against null."""
    uniq = np.unique(cluster_ids)
    # Pre-group values by cluster
    groups = [vals[cluster_ids == u] for u in uniq]
    sums = np.array([g.sum() for g in groups], dtype=float)
    cnts = np.array([len(g) for g in groups], dtype=float)
    est = float(sums.sum() / cnts.sum())
    n_c = len(uniq)
    if n_c < 2:
        return est, [est, est], 1.0
    idx = rng.integers(0, n_c, size=(N_BOOT, n_c))
    b_means = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(b_means, [2.5, 97.5])
    # Two-sided bootstrap p-value
    p_le = float(np.mean(b_means <= null))
    p_ge = float(np.mean(b_means >= null))
    p_two = min(1.0, 2.0 * min(p_le, p_ge))
    return est, [float(lo), float(hi)], p_two


def boot_diff_ci_p(vals_a: np.ndarray, cl_a: np.ndarray, vals_b: np.ndarray, cl_b: np.ndarray, rng: np.random.Generator):
    """Independent two-sample cluster-bootstrap difference (mean_a - mean_b), 95% CI, two-sided p."""
    ua = np.unique(cl_a)
    ub = np.unique(cl_b)
    sa = np.array([vals_a[cl_a == u].sum() for u in ua], dtype=float)
    ca = np.array([np.sum(cl_a == u) for u in ua], dtype=float)
    sb = np.array([vals_b[cl_b == u].sum() for u in ub], dtype=float)
    cb = np.array([np.sum(cl_b == u) for u in ub], dtype=float)
    est = float(sa.sum() / ca.sum() - sb.sum() / cb.sum())
    ia = rng.integers(0, len(ua), size=(N_BOOT, len(ua)))
    ib = rng.integers(0, len(ub), size=(N_BOOT, len(ub)))
    b_diff = (sa[ia].sum(axis=1) / ca[ia].sum(axis=1)) - (sb[ib].sum(axis=1) / cb[ib].sum(axis=1))
    lo, hi = np.percentile(b_diff, [2.5, 97.5])
    p_two = min(1.0, 2.0 * min(float(np.mean(b_diff <= 0.0)), float(np.mean(b_diff >= 0.0))))
    return est, [float(lo), float(hi)], p_two


def bh_adjust(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = np.argsort(pvals)
    q = np.empty(m, dtype=float)
    prev = 1.0
    for rank_idx in range(m - 1, -1, -1):
        i = order[rank_idx]
        rank = rank_idx + 1
        val = min(prev, pvals[i] * m / rank)
        q[i] = val
        prev = val
    return [float(min(1.0, x)) for x in q]


def holm_adjust(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m, dtype=float)
    prev = 0.0
    for rank_idx, i in enumerate(order):
        val = max(prev, pvals[i] * (m - rank_idx))
        adj[i] = min(1.0, val)
        prev = adj[i]
    return [float(x) for x in adj]


def main():
    spec_sha = hashlib.sha256(SPEC_PATH.read_bytes()).hexdigest()
    kalshi_cal = load_kalshi_half_spread()
    hspread_total_80 = kalshi_cal["no_half_spread_80band"]
    hspread_total_all = kalshi_cal["no_half_spread_all"]
    hspread_tt = 0.0155  # Scout #383 empirical team-total bid-ask = 3.1c -> half-spread 1.55c

    df = pd.read_csv(REPO / "data" / "raw" / "nfl_games.csv")
    df = df.dropna(subset=["total_line", "spread_line", "home_score", "away_score"]).copy()
    df["total_pts"] = df["home_score"] + df["away_score"]
    df["total_resid"] = df["total_pts"] - df["total_line"]
    df["is_night"] = df["gametime"].fillna("").astype(str) >= "19:30"
    df["is_snf_mnf"] = df["weekday"].isin(["Sunday", "Monday"]) & df["is_night"]
    df["is_tnf"] = (df["weekday"] == "Thursday") & df["is_night"]
    df["is_day"] = ~df["is_night"]
    df["is_outdoor"] = df["roof"].isin(["outdoors", "open"])
    df["is_indoor"] = df["roof"].isin(["dome", "closed"])

    # Implied team totals (verified corr(spread_line, home - away) = +0.4274)
    df["home_imp"] = 0.5 * (df["total_line"] + df["spread_line"])
    df["away_imp"] = 0.5 * (df["total_line"] - df["spread_line"])
    home_fav = df["spread_line"] >= 0
    df["fav_imp"] = np.where(home_fav, df["home_imp"], df["away_imp"])
    df["dog_imp"] = np.where(home_fav, df["away_imp"], df["home_imp"])
    df["fav_score"] = np.where(home_fav, df["home_score"], df["away_score"])
    df["dog_score"] = np.where(home_fav, df["away_score"], df["home_score"])
    df["fav_resid"] = df["fav_score"] - df["fav_imp"]
    df["dog_resid"] = df["dog_score"] - df["dog_imp"]

    # Closing Under ROI (exact under_odds; push = 0 profit)
    u_win_prof = df["under_odds"].apply(american_profit_per_dollar).values
    df["under_roi"] = np.where(
        df["total_pts"] < df["total_line"],
        u_win_prof,
        np.where(df["total_pts"] > df["total_line"], -1.0, 0.0),
    )
    df["under_hit_ex_push"] = np.where(
        df["total_pts"] < df["total_line"],
        1.0,
        np.where(df["total_pts"] > df["total_line"], 0.0, np.nan),
    )

    # Expanding-window walk-forward fair-mid probabilities for 2021..2026 OOS
    # Fit strictly on prior non-primetime Day games in 2016..(S-1) with total_line >= 44
    oos = df[(df["season"] >= 2021) & (df["season"] <= 2026)].copy()
    for col in ["p_au_p75", "p_au_p105", "p_tt_fav_u", "p_tt_dog_u", "p_tt_alt_p65"]:
        oos[col] = np.nan

    wf_train_summary = {}
    for s in range(2021, 2027):
        tr = df[(df["season"] >= 2016) & (df["season"] < s) & (df["is_day"]) & (df["total_line"] >= 44)]
        tr_pt = df[(df["season"] >= 2016) & (df["season"] < s) & (df["is_snf_mnf"]) & (df["total_line"] >= 44)]
        p_au_p75 = float((tr["total_resid"] < 7.5).mean())
        p_au_p105 = float((tr["total_resid"] < 10.5).mean())
        p_tt_fav_u = float((tr["fav_resid"] < 0.0).mean())
        p_tt_dog_u = float((tr["dog_resid"] < 0.0).mean())
        tr_team_resids = np.concatenate([tr["fav_resid"].values, tr["dog_resid"].values])
        p_tt_alt_p65 = float((tr_team_resids < 6.5).mean())
        mask = oos["season"] == s
        oos.loc[mask, "p_au_p75"] = p_au_p75
        oos.loc[mask, "p_au_p105"] = p_au_p105
        oos.loc[mask, "p_tt_fav_u"] = p_tt_fav_u
        oos.loc[mask, "p_tt_dog_u"] = p_tt_dog_u
        oos.loc[mask, "p_tt_alt_p65"] = p_tt_alt_p65
        wf_train_summary[str(s)] = {
            "n_tr_day_ge44": int(len(tr)),
            "n_tr_pt_ge44": int(len(tr_pt)),
            "tr_pt_minus_day_resid": float(tr_pt["total_resid"].mean() - tr["total_resid"].mean()),
            "p_au_p75": round(p_au_p75, 4),
            "p_au_p105": round(p_au_p105, 4),
            "p_tt_fav_u": round(p_tt_fav_u, 4),
            "p_tt_dog_u": round(p_tt_dog_u, 4),
            "p_tt_alt_p65": round(p_tt_alt_p65, 4),
        }

    # Subsets
    pt_all = oos[oos["is_snf_mnf"]]
    pt_ge44 = oos[oos["is_snf_mnf"] & (oos["total_line"] >= 44)]
    pt_lt44 = oos[oos["is_snf_mnf"] & (oos["total_line"] < 44)]
    day_ge44 = oos[oos["is_day"] & (oos["total_line"] >= 44)]
    tnf_ge44 = oos[oos["is_tnf"] & (oos["total_line"] >= 44)]
    pt_ge44_out = pt_ge44[pt_ge44["is_outdoor"]]
    pt_ge44_in = pt_ge44[pt_ge44["is_indoor"]]
    pt_ge44_2026 = pt_ge44[pt_ge44["season"] == 2026]

    pre = df[(df["season"] >= 1999) & (df["season"] <= 2015)]
    pre_pt44 = pre[pre["is_snf_mnf"] & (pre["total_line"] >= 44)]
    pre_day44 = pre[pre["is_day"] & (pre["total_line"] >= 44)]

    rng = np.random.default_rng(SEED)
    cells = []

    def add_single(cid, desc, metric_type, vals, game_ids, season_ids, extra=None):
        est, ci_g, p_g = boot_mean_ci_p(vals, game_ids, rng, null=0.0)
        _, ci_s, p_s = boot_mean_ci_p(vals, season_ids, rng, null=0.0)
        # Positive season count
        uniq_s = sorted(np.unique(season_ids))
        by_season = {}
        pos_seasons = 0
        for s in uniq_s:
            sv = vals[season_ids == s]
            sm = float(np.mean(sv))
            by_season[str(int(s))] = {"n": int(len(sv)), "mean": round(sm, 4)}
            if sm > 0:
                pos_seasons += 1
        row = {
            "id": cid,
            "desc": desc,
            "metric": metric_type,
            "n_obs": int(len(vals)),
            "n_games": int(len(np.unique(game_ids))),
            "n_seasons": int(len(uniq_s)),
            "pos_seasons": int(pos_seasons),
            "est": round(est, 5),
            "ci95_game": [round(ci_g[0], 5), round(ci_g[1], 5)],
            "p_game": round(p_g, 5),
            "ci95_season": [round(ci_s[0], 5), round(ci_s[1], 5)],
            "p_season": round(p_s, 5),
            "by_season": by_season,
        }
        if extra:
            row.update(extra)
        cells.append(row)

    def add_diff(cid, desc, metric_type, va, ga, sa, vb, gb, sb, extra=None):
        est, ci_g, p_g = boot_diff_ci_p(va, ga, vb, gb, rng)
        _, ci_s, p_s = boot_diff_ci_p(va, sa, vb, sb, rng)
        row = {
            "id": cid,
            "desc": desc,
            "metric": metric_type,
            "n_a": int(len(va)),
            "n_b": int(len(vb)),
            "mean_a": round(float(np.mean(va)), 5),
            "mean_b": round(float(np.mean(vb)), 5),
            "est": round(est, 5),
            "ci95_game": [round(ci_g[0], 5), round(ci_g[1], 5)],
            "p_game": round(p_g, 5),
            "ci95_season": [round(ci_s[0], 5), round(ci_s[1], 5)],
            "p_season": round(p_s, 5),
        }
        if extra:
            row.update(extra)
        cells.append(row)

    # C01-C03: Main-line closing Under ROI
    add_single("C01_MAIN_UNDER_SNF_MNF_ALL", "2021-26 OOS SNF/MNF all closing Under ROI", "ROI",
               pt_all["under_roi"].values, pt_all["game_id"].values, pt_all["season"].values,
               {"hit_ex_push": round(float(pt_all["under_hit_ex_push"].mean()), 4), "mean_resid": round(float(pt_all["total_resid"].mean()), 3)})
    add_single("C02_MAIN_UNDER_SNF_MNF_GE44", "2021-26 OOS SNF/MNF >=44 closing Under ROI", "ROI",
               pt_ge44["under_roi"].values, pt_ge44["game_id"].values, pt_ge44["season"].values,
               {"hit_ex_push": round(float(pt_ge44["under_hit_ex_push"].mean()), 4), "mean_resid": round(float(pt_ge44["total_resid"].mean()), 3)})
    add_single("C03_MAIN_UNDER_SNF_MNF_LT44", "2021-26 OOS SNF/MNF <44 closing Under ROI (contrast)", "ROI",
               pt_lt44["under_roi"].values, pt_lt44["game_id"].values, pt_lt44["season"].values,
               {"hit_ex_push": round(float(pt_lt44["under_hit_ex_push"].mean()), 4), "mean_resid": round(float(pt_lt44["total_resid"].mean()), 3)})

    # C04: Residual diff SNF/MNF >=44 vs Day >=44
    add_diff("C04_RESID_DIFF_GE44_VS_DAY", "2021-26 OOS total_resid diff: SNF/MNF>=44 minus Day>=44 (pts)", "pts",
             pt_ge44["total_resid"].values, pt_ge44["game_id"].values, pt_ge44["season"].values,
             day_ge44["total_resid"].values, day_ge44["game_id"].values, day_ge44["season"].values)

    # C05: TNF >=44 negative control
    add_single("C05_MAIN_UNDER_TNF_GE44_CTRL", "2021-26 OOS TNF >=44 closing Under ROI (neg control)", "ROI",
               tnf_ge44["under_roi"].values, tnf_ge44["game_id"].values, tnf_ge44["season"].values,
               {"hit_ex_push": round(float(tnf_ge44["under_hit_ex_push"].mean()), 4), "mean_resid": round(float(tnf_ge44["total_resid"].mean()), 3)})

    # C06-C07: Outdoor vs Indoor
    add_single("C06_MAIN_UNDER_GE44_OUTDOOR", "2021-26 OOS SNF/MNF >=44 outdoor closing Under ROI", "ROI",
               pt_ge44_out["under_roi"].values, pt_ge44_out["game_id"].values, pt_ge44_out["season"].values,
               {"hit_ex_push": round(float(pt_ge44_out["under_hit_ex_push"].mean()), 4), "mean_resid": round(float(pt_ge44_out["total_resid"].mean()), 3)})
    add_single("C07_MAIN_UNDER_GE44_INDOOR", "2021-26 OOS SNF/MNF >=44 indoor closing Under ROI", "ROI",
               pt_ge44_in["under_roi"].values, pt_ge44_in["game_id"].values, pt_ge44_in["season"].values,
               {"hit_ex_push": round(float(pt_ge44_in["under_hit_ex_push"].mean()), 4), "mean_resid": round(float(pt_ge44_in["total_resid"].mean()), 3)})

    # C08-C09: Alt-Over Veto diff
    add_diff("C08_ALT_OVER_M105_VETO_DIFF", "2021-26 OOS Alt-Over (line-10.5) hit-rate diff: SNF/MNF>=44 minus Day>=44", "pp_diff",
             (pt_ge44["total_resid"] > -10.5).astype(float).values, pt_ge44["game_id"].values, pt_ge44["season"].values,
             (day_ge44["total_resid"] > -10.5).astype(float).values, day_ge44["game_id"].values, day_ge44["season"].values)
    add_diff("C09_ALT_OVER_M75_VETO_DIFF", "2021-26 OOS Alt-Over (line-7.5) hit-rate diff: SNF/MNF>=44 minus Day>=44", "pp_diff",
             (pt_ge44["total_resid"] > -7.5).astype(float).values, pt_ge44["game_id"].values, pt_ge44["season"].values,
             (day_ge44["total_resid"] > -7.5).astype(float).values, day_ge44["game_id"].values, day_ge44["season"].values)

    # C10-C13: Kalshi KXNFLTOTAL Alt-Under Maker & Taker
    y_au75 = (pt_ge44["total_resid"] < 7.5).astype(float).values
    y_au105 = (pt_ge44["total_resid"] < 10.5).astype(float).values
    p75 = pt_ge44["p_au_p75"].values
    p105 = pt_ge44["p_au_p105"].values

    add_single("C10_ALT_UNDER_P75_MAKER_ROI", "2021-26 OOS SNF/MNF >=44 Alt-Under (line+7.5) Maker ROI (0.0175 fee)", "ROI",
               binary_roi(y_au75, p75, 0.0175), pt_ge44["game_id"].values, pt_ge44["season"].values,
               {"hit": round(float(y_au75.mean()), 4), "mean_fair_mid": round(float(p75.mean()), 4)})
    add_single("C11_ALT_UNDER_P105_MAKER_ROI", "2021-26 OOS SNF/MNF >=44 Alt-Under (line+10.5) Maker ROI (0.0175 fee)", "ROI",
               binary_roi(y_au105, p105, 0.0175), pt_ge44["game_id"].values, pt_ge44["season"].values,
               {"hit": round(float(y_au105.mean()), 4), "mean_fair_mid": round(float(p105.mean()), 4)})
    add_single("C12_ALT_UNDER_P75_TAKER_ROI", f"2021-26 OOS SNF/MNF >=44 Alt-Under (line+7.5) Taker ROI (+{hspread_total_80*100:.2f}c hs + 0.07 fee)", "ROI",
               binary_roi(y_au75, p75 + hspread_total_80, 0.07), pt_ge44["game_id"].values, pt_ge44["season"].values,
               {"hit": round(float(y_au75.mean()), 4), "mean_ask_proxy": round(float((p75 + hspread_total_80).mean()), 4)})
    add_single("C13_ALT_UNDER_P105_TAKER_ROI", f"2021-26 OOS SNF/MNF >=44 Alt-Under (line+10.5) Taker ROI (+{hspread_total_80*100:.2f}c hs + 0.07 fee)", "ROI",
               binary_roi(y_au105, p105 + hspread_total_80, 0.07), pt_ge44["game_id"].values, pt_ge44["season"].values,
               {"hit": round(float(y_au105.mean()), 4), "mean_ask_proxy": round(float((p105 + hspread_total_80).mean()), 4)})

    # C14-C18: Kalshi KXNFLTEAMTOTAL Zero-Maker-Fee & Taker
    y_fav_u = (pt_ge44["fav_resid"] < 0.0).astype(float).values
    y_dog_u = (pt_ge44["dog_resid"] < 0.0).astype(float).values
    y_both_u = ((pt_ge44["fav_resid"] < 0.0) & (pt_ge44["dog_resid"] < 0.0)).astype(float).values
    p_fav = pt_ge44["p_tt_fav_u"].values
    p_dog = pt_ge44["p_tt_dog_u"].values
    p_both = p_fav * p_dog

    add_single("C14_TT_FAV_UNDER_MAKER_ROI", "2021-26 OOS SNF/MNF >=44 Fav Team-Total Under Maker ROI (0% fee)", "ROI",
               binary_roi(y_fav_u, p_fav, 0.0), pt_ge44["game_id"].values, pt_ge44["season"].values,
               {"hit": round(float(y_fav_u.mean()), 4), "mean_fair_mid": round(float(p_fav.mean()), 4), "mean_fav_resid": round(float(pt_ge44["fav_resid"].mean()), 3)})
    add_single("C15_TT_DOG_UNDER_MAKER_ROI", "2021-26 OOS SNF/MNF >=44 Dog Team-Total Under Maker ROI (0% fee)", "ROI",
               binary_roi(y_dog_u, p_dog, 0.0), pt_ge44["game_id"].values, pt_ge44["season"].values,
               {"hit": round(float(y_dog_u.mean()), 4), "mean_fair_mid": round(float(p_dog.mean()), 4), "mean_dog_resid": round(float(pt_ge44["dog_resid"].mean()), 3)})
    add_single("C16_TT_BOTH_UNDER_PARLAY_MAKER_ROI", "2021-26 OOS SNF/MNF >=44 Both-Teams Under Parlay Maker ROI (0% fee)", "ROI",
               binary_roi(y_both_u, p_both, 0.0), pt_ge44["game_id"].values, pt_ge44["season"].values,
               {"hit": round(float(y_both_u.mean()), 4), "mean_indep_mid": round(float(p_both.mean()), 4), "emp_corr_fav_dog_u": round(float(np.corrcoef(y_fav_u, y_dog_u)[0, 1]), 4)})

    # C17-C18: Both teams pooled at game-cluster level for 80%-band Team-Total Alt-Under (+6.5)
    y_tt_alt = np.concatenate([(pt_ge44["fav_resid"] < 6.5).astype(float).values, (pt_ge44["dog_resid"] < 6.5).astype(float).values])
    p_tt_alt = np.concatenate([pt_ge44["p_tt_alt_p65"].values, pt_ge44["p_tt_alt_p65"].values])
    g_tt_alt = np.concatenate([pt_ge44["game_id"].values, pt_ge44["game_id"].values])
    s_tt_alt = np.concatenate([pt_ge44["season"].values, pt_ge44["season"].values])

    add_single("C17_TT_ALT_UNDER_P65_MAKER_ROI", "2021-26 OOS SNF/MNF >=44 Team-Total Alt-Under (+6.5) Maker ROI (0% fee)", "ROI",
               binary_roi(y_tt_alt, p_tt_alt, 0.0), g_tt_alt, s_tt_alt,
               {"hit": round(float(y_tt_alt.mean()), 4), "mean_fair_mid": round(float(p_tt_alt.mean()), 4)})
    add_single("C18_TT_ALT_UNDER_P65_TAKER_ROI", "2021-26 OOS SNF/MNF >=44 Team-Total Alt-Under (+6.5) Taker ROI (+1.55c hs + 0.07 fee)", "ROI",
               binary_roi(y_tt_alt, p_tt_alt + hspread_tt, 0.07), g_tt_alt, s_tt_alt,
               {"hit": round(float(y_tt_alt.mean()), 4), "mean_ask_proxy": round(float((p_tt_alt + hspread_tt).mean()), 4)})

    # C19: Strictly held-out 2026
    add_single("C19_MAIN_UNDER_2026_HELD_OUT", "2026 strictly held-out SNF/MNF >=44 closing Under ROI", "ROI",
               pt_ge44_2026["under_roi"].values, pt_ge44_2026["game_id"].values, pt_ge44_2026["season"].values,
               {"hit_ex_push": round(float(pt_ge44_2026["under_hit_ex_push"].mean()), 4), "mean_resid": round(float(pt_ge44_2026["total_resid"].mean()), 3)})

    # C20: Pre-era 1999-2015 falsification
    add_diff("C20_PRE_ERA_1999_2015_FALSIFICATION", "1999-2015 Pre-Era total_resid diff: SNF/MNF>=44 minus Day>=44 (pts)", "pts",
             pre_pt44["total_resid"].values, pre_pt44["game_id"].values, pre_pt44["season"].values,
             pre_day44["total_resid"].values, pre_day44["game_id"].values, pre_day44["season"].values)

    # BH & Holm across all 20 cells (using primary game-clustered two-sided p)
    pvals = [c["p_game"] for c in cells]
    bh_q = bh_adjust(pvals)
    holm_p = holm_adjust(pvals)
    for c, q, hp in zip(cells, bh_q, holm_p):
        c["bh_q"] = round(q, 5)
        c["holm_p"] = round(hp, 5)

    # Descriptive IS (2016-2020) summary for comparison
    is_df = df[(df["season"] >= 2016) & (df["season"] <= 2020)]
    is_pt44 = is_df[is_df["is_snf_mnf"] & (is_df["total_line"] >= 44)]
    is_day44 = is_df[is_df["is_day"] & (is_df["total_line"] >= 44)]
    is_summary = {
        "n_pt_ge44": int(len(is_pt44)),
        "pt_ge44_mean_resid": round(float(is_pt44["total_resid"].mean()), 3),
        "day_ge44_mean_resid": round(float(is_day44["total_resid"].mean()), 3),
        "resid_diff_pts": round(float(is_pt44["total_resid"].mean() - is_day44["total_resid"].mean()), 3),
        "pt_ge44_under_hit_ex_push": round(float(is_pt44["under_hit_ex_push"].mean()), 4),
        "pt_ge44_under_roi": round(float(is_pt44["under_roi"].mean()), 4),
    }

    # Evaluate kill/keep rules
    bet_ids = {"C01_MAIN_UNDER_SNF_MNF_ALL", "C02_MAIN_UNDER_SNF_MNF_GE44",
               "C10_ALT_UNDER_P75_MAKER_ROI", "C11_ALT_UNDER_P105_MAKER_ROI",
               "C12_ALT_UNDER_P75_TAKER_ROI", "C13_ALT_UNDER_P105_TAKER_ROI",
               "C14_TT_FAV_UNDER_MAKER_ROI", "C15_TT_DOG_UNDER_MAKER_ROI",
               "C16_TT_BOTH_UNDER_PARLAY_MAKER_ROI", "C17_TT_ALT_UNDER_P65_MAKER_ROI",
               "C18_TT_ALT_UNDER_P65_TAKER_ROI"}
    veto_ids = {"C08_ALT_OVER_M105_VETO_DIFF", "C09_ALT_OVER_M75_VETO_DIFF"}
    bet_winners = [c["id"] for c in cells if c["id"] in bet_ids and c["est"] > 0 and c["ci95_game"][0] > 0 and c["bh_q"] < 0.05 and c.get("pos_seasons", 0) >= 4]
    veto_winners = [c["id"] for c in cells if c["id"] in veto_ids and c["est"] < 0 and c["ci95_game"][1] < 0 and c["bh_q"] < 0.05]

    out = {
        "exp": 314,
        "spec_sha256": spec_sha,
        "seed": SEED,
        "n_boot": N_BOOT,
        "kalshi_snapshots_calibration": kalshi_cal,
        "is_2016_2020_summary": is_summary,
        "walk_forward_train_summary": wf_train_summary,
        "formal_cells": cells,
        "bet_winners": bet_winners,
        "veto_winners": veto_winners,
        "n_formal_cells": len(cells),
    }
    OUT_JSON.write_text(json.dumps(out, indent=2))

    # Print concise table
    print(f"EXP 314 DONE | spec_sha256={spec_sha[:16]}... | n_cells={len(cells)}")
    print("Kalshi snapshots.db cal:", json.dumps(kalshi_cal))
    print("IS 2016-2020:", json.dumps(is_summary))
    print("\nID | n | est | ci95_game | p_game | bh_q | holm_p | pos_s")
    for c in cells:
        n_str = str(c.get("n_obs", f"{c.get('n_a')}/{c.get('n_b')}"))
        ps = str(c.get("pos_seasons", "-"))
        print(f"{c['id']:36s} | {n_str:9s} | {c['est']:+.4f} | [{c['ci95_game'][0]:+.4f}, {c['ci95_game'][1]:+.4f}] | {c['p_game']:.4f} | {c['bh_q']:.4f} | {c['holm_p']:.4f} | {ps}")
    print("\nbet_winners:", bet_winners)
    print("veto_winners:", veto_winners)


if __name__ == "__main__":
    main()
