#!/usr/bin/env python3
"""FBQ-242: favored-team positive alt-spread cushions (NHL, NBA, NFL, NCAAB).

Read-only inputs (verified schemas, see report):
  research/nhl_factors/games_analysis.pkl          NHL closing no-vig ML (close_p_ml, home prob), margin (home-away, OT incl.), total, rest/b2b/backup
  data/raw/nfl_games.csv                           NFL closing American moneylines, spread_line (positive = home favored), total_line, rest, scores
  research/freebuff_runs/fs_ncaab_features.parquet NCAAB final scores (ending-year season labels)
  data/cbb/closing_lines.parquet                   NCAAB closing ML + main spread (priority 1 provider preferred)
  research/freebuff_runs/fbq189_games_clean.csv    NBA closing home spread, margin, total (no moneyline in any local derived file)
  research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv
                                                   NHL real Kalshi NO-ask on dog "wins by over 1.5" == fav +1.5 ask (Oct 23 - Dec 22 2026)
  data/odds_hist.db  -> opened ONLY with mode=ro for schema inspection; contains player props only (no game lines).

Outputs (inside research/freebuff_runs/ only):
  fbq242_favored_team_alt_spread_cushions.json
  fbq242_work/games_unified.csv (small derived table)
  fbq242_work/cells.csv

Folds: F1 train 2023-24 -> test 2024-25 ; F2 train 2023-24..2024-25 -> test 2025-26 ; F3 test 2026-27 YTD.
Nov 28-29 excluded. Zero gid overlap asserted. Bootstrap B=1000, seed 242.
"""
import json
import math
import os

import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(HERE, "fbq242_work")
OUT_JSON = os.path.join(HERE, "fbq242_favored_team_alt_spread_cushions.json")
os.makedirs(WORK, exist_ok=True)

B = 1000
RNG = np.random.default_rng(242)
TIERS = [(0.55, 0.60), (0.60, 0.65), (0.65, 0.70), (0.70, 0.80), (0.80, 1.0001)]
CUSHIONS = {
    "NHL": [1.5, 2.5],
    "NFL": [1.5, 2.5, 3.5, 6.5],
    "NBA": [1.5, 2.5, 4.5, 6.5, 8.5],
    "NCAAB": [1.5, 3.5, 5.5, 7.5],
}
FOLDS = {"F1": ("2024-25", ["2023-24"]),
         "F2": ("2025-26", ["2023-24", "2024-25"]),
         "F3": ("2026-27", ["2023-24", "2024-25", "2025-26"])}


def season_label(start_year):
    return f"{int(start_year)}-{str((int(start_year) + 1) % 100).zfill(2)}"


def american_to_prob(ml):
    ml = np.asarray(ml, dtype=float)
    return np.where(ml < 0, -ml / (-ml + 100.0), 100.0 / (ml + 100.0))


# ---------------------------------------------------------------- unified games
def build_nhl():
    h = pd.read_pickle(os.path.join(ROOT, "research/nhl_factors/games_analysis.pkl"))
    assert h["home_h"].all(), "NHL team_h assumed home in every row"
    df = pd.DataFrame({
        "sport": "NHL", "season_label": h["season"].map(season_label), "date": pd.to_datetime(h["date"]),
        "gid": h["gid"].astype(str), "home": h["team_h"], "away": h["opp_h"],
        "margin_home": h["margin"].astype(float), "p_home": h["close_p_ml"].astype(float),
        "spread_home": np.nan, "total": h["close_tot"].astype(float), "neutral": 0,
        "rest_home": h["rest_h"], "rest_away": h["rest_a"],
        "b2b_home": h["b2b_h"], "b2b_away": h["b2b_a"],
        "backup_home": h["backup_h"], "backup_away": h["backup_a"], "p_source": "close_p_ml (vig-free closing ML)",
    })
    return df


def build_nfl():
    n = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_games.csv"))
    n = n[n["home_score"].notna() & n["away_score"].notna()].copy()
    n = n[n["home_moneyline"].notna() & n["away_moneyline"].notna() & n["spread_line"].notna()]
    margin = n["home_score"] - n["away_score"]
    assert np.allclose(margin, n["result"]), "NFL result != home-away"
    ih, ia = american_to_prob(n["home_moneyline"]), american_to_prob(n["away_moneyline"])
    fav_agree = ((n["spread_line"] > 0) == (n["home_moneyline"] < n["away_moneyline"])).mean()
    assert fav_agree > 0.98, f"NFL spread sign check failed {fav_agree}"
    df = pd.DataFrame({
        "sport": "NFL", "season_label": n["season"].map(season_label),
        "date": pd.to_datetime(n["gameday"]), "gid": n["game_id"].astype(str),
        "home": n["home_team"], "away": n["away_team"], "margin_home": margin.astype(float),
        "p_home": (ih / (ih + ia)).astype(float),
        "spread_home": -n["spread_line"].astype(float),  # NBA convention: negative = home favored
        "total": n["total_line"].astype(float), "neutral": (n["location"] == "Neutral").astype(int),
        "rest_home": n["home_rest"], "rest_away": n["away_rest"],
        "b2b_home": np.nan, "b2b_away": np.nan, "backup_home": np.nan, "backup_away": np.nan,
        "p_source": "closing American ML, two-sided normalized (vig-free)",
    })
    return df


def build_ncaab():
    f = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fs_ncaab_features.parquet"))
    f = f[(f["final"] == True) & f["home_score"].notna() & f["away_score"].notna()].copy()  # noqa: E712
    c = pd.read_parquet(os.path.join(ROOT, "data/cbb/closing_lines.parquet"))
    c = c[c["home_ml"].notna() & c["away_ml"].notna() & c["home_ml"].abs().between(100, 5000)
          & c["away_ml"].abs().between(100, 5000)].sort_values(["game_id", "priority"])
    c = c.drop_duplicates("game_id", keep="first")
    m = f.merge(c[["game_id", "home_spread", "home_ml", "away_ml", "total", "book"]],
                on="game_id", how="inner")
    ih, ia = american_to_prob(m["home_ml"]), american_to_prob(m["away_ml"])
    df = pd.DataFrame({
        "sport": "NCAAB", "season_label": (m["season"] - 1).map(season_label),  # fs season = ending year
        "date": pd.to_datetime(m["date"]), "gid": m["game_id"].astype(str),
        "home": m["home_abbr"], "away": m["away_abbr"],
        "margin_home": (m["home_score"] - m["away_score"]).astype(float),
        "p_home": (ih / (ih + ia)).astype(float), "spread_home": m["home_spread"].astype(float),
        "total": m["total"].astype(float), "neutral": m["neutral"].astype(int),
        "rest_home": np.nan, "rest_away": np.nan, "b2b_home": np.nan, "b2b_away": np.nan,
        "backup_home": np.nan, "backup_away": np.nan,
        "p_source": "closing_lines ML (priority provider), two-sided normalized (vig-free)",
    })
    return df, f.shape[0]


def build_nba():
    b = pd.read_csv(os.path.join(ROOT, "research/freebuff_runs/fbq189_games_clean.csv"))
    df = pd.DataFrame({
        "sport": "NBA", "season_label": b["season"].astype(str), "date": pd.to_datetime(b["date"]),
        "gid": b["gid"].astype(str), "home": b["home_team"], "away": b["away_team"],
        "margin_home": b["margin"].astype(float), "p_home": np.nan,  # filled walk-forward below
        "spread_home": b["hs"].astype(float), "total": b["total"].astype(float), "neutral": 0,
        "rest_home": np.nan, "rest_away": np.nan, "b2b_home": np.nan, "b2b_away": np.nan,
        "backup_home": np.nan, "backup_away": np.nan,
        "p_source": "PROXY Phi(-home_spread/sd): no NBA moneyline in local derived files",
    })
    return df


def nba_fill_proxy(df, test_label, train_labels):
    """Walk-forward: sd of (margin + home_spread) fit on TRAIN seasons only."""
    tr = df[df["season_label"].isin(train_labels)]
    sd = float(np.std(tr["margin_home"] + tr["spread_home"], ddof=1))
    p = stats.norm.cdf(-df["spread_home"] / sd)
    return np.where(df["season_label"] == test_label, p, np.nan), sd


def drop_nov28_29(df):
    m = df["date"]
    keep = ~((m.dt.month == 11) & m.dt.day.isin([28, 29]))
    return df[keep].copy(), int((~keep).sum())


# ---------------------------------------------------------------- stats helpers
def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def fee_taker(p):
    return math.ceil(round(0.07 * p * (1 - p) * 100, 9)) / 100.0


def fee_maker(p):
    return math.ceil(round(0.0175 * p * (1 - p) * 100, 9)) / 100.0


def breakeven_ask(hit, fee_fn):
    best = None
    for c in range(1, 100):
        a = c / 100.0
        if hit >= a + fee_fn(a) - 1e-12:
            best = a
    return best


def boot_hit_ci(y, dates):
    """Game-clustered (iid over games) and date-clustered bootstrap CIs for mean(y)."""
    y = np.asarray(y, dtype=float)
    n = len(y)
    if n < 2:
        return {"game": [None, None], "date": [None, None]}
    idx = RNG.integers(0, n, (B, n))
    g = y[idx].mean(axis=1)
    ud, inv = np.unique(dates, return_inverse=True)
    s = np.bincount(inv, weights=y, minlength=len(ud))
    c = np.bincount(inv, minlength=len(ud)).astype(float)
    D = len(ud)
    di = RNG.integers(0, D, (B, D))
    d = s[di].sum(axis=1) / c[di].sum(axis=1)
    return {"game": [float(np.percentile(g, 2.5)), float(np.percentile(g, 97.5))],
            "date": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]}


def cell_stats(sub, cover_col):
    y = sub[cover_col].astype(float).values
    n = len(y)
    k = int(y.sum())
    lo, hi = wilson(k, n)
    ci = boot_hit_ci(y, sub["date"].dt.strftime("%Y-%m-%d").values) if n >= 2 else {"game": [None, None], "date": [None, None]}
    return {"n": n, "n_dates": int(sub["date"].nunique()), "hit": float(k / n) if n else None,
            "wilson95": [float(lo), float(hi)], "boot_game95": ci["game"], "boot_date95": ci["date"],
            "mean_p_fav_vf": float(sub["p_fav"].mean()) if n else None,
            "be_ask_taker": breakeven_ask(k / n, fee_taker) if n else None,
            "be_ask_maker_stress": breakeven_ask(k / n, fee_maker) if n else None}


# ---------------------------------------------------------------- build
def main():
    games = []
    coverage = {}
    nhl = build_nhl()
    games.append(nhl)
    nfl = build_nfl()
    games.append(nfl)
    ncaab, ncaab_final_rows = build_ncaab()
    games.append(ncaab)
    nba = build_nba()
    games.append(nba)
    raw_counts = {s: int(len(g)) for s, g in zip(["NHL", "NFL", "NCAAB", "NBA"], games)}

    df = pd.concat(games, ignore_index=True)
    df, n_nov = drop_nov28_29(df)
    coverage["nov28_29_rows_dropped"] = n_nov
    coverage["raw_rows_by_sport"] = raw_counts
    coverage["ncaab_final_feature_rows"] = int(ncaab_final_rows)

    # NBA walk-forward spread-implied proxy per fold, NBA has no F3 test rows
    nba_sd = {}
    for fname, (test_lab, train_labs) in FOLDS.items():
        p, sd = nba_fill_proxy(df[df["sport"] == "NBA"], test_lab, train_labs)
        nba_sd[fname] = sd
    p_nba = np.full(len(df), np.nan)
    nba_mask = (df["sport"] == "NBA").values
    for fname, (test_lab, train_labs) in FOLDS.items():
        sub = df[nba_mask]
        p, _ = nba_fill_proxy(sub, test_lab, train_labs)
        idx = np.where(nba_mask)[0]
        # only fill test-season rows of that fold (train rows never used for test cells)
        sel = (sub["season_label"] == test_lab).values
        p_nba[idx[sel]] = p[sel]
    df.loc[nba_mask, "p_home"] = p_nba[nba_mask]
    df.loc[nba_mask, "p_source"] = "PROXY (walk-forward sd on train seasons; test rows only)"

    df = df[df["p_home"].notna()].copy()
    df = df[(df["p_home"] > 0) & (df["p_home"] < 1)]
    df["fav_home"] = df["p_home"] >= 0.5
    df["p_fav"] = np.maximum(df["p_home"], 1 - df["p_home"])
    df["fav_margin"] = np.where(df["fav_home"], df["margin_home"], -df["margin_home"])
    df["dog_margin"] = -df["fav_margin"]
    df["fav_ml_win"] = (df["fav_margin"] > 0).astype(int)
    df["dog_ml_win"] = (df["dog_margin"] > 0).astype(int)
    df["fold"] = "TRAIN"
    for fname, (test_lab, _) in FOLDS.items():
        df.loc[df["season_label"] == test_lab, "fold"] = fname

    # zero-gid-overlap assertion for each fold train/test pair
    for fname, (test_lab, train_labs) in FOLDS.items():
        for sport in df["sport"].unique():
            s = df[df["sport"] == sport]
            tr = set(s[s["season_label"].isin(train_labs)]["gid"])
            te = set(s[s["season_label"] == test_lab]["gid"])
            assert not (tr & te), f"gid overlap {sport} {fname}"
    coverage["gid_overlap_asserted_zero"] = True

    for sport in df["sport"].unique():
        g = df[df["sport"] == sport]
        coverage[sport] = {"games_total": int(len(g)),
                           "by_season": {k: int(v) for k, v in g["season_label"].value_counts().sort_index().items()},
                           "date_min": str(g["date"].min().date()), "date_max": str(g["date"].max().date()),
                           "p_source": g["p_source"].iloc[0], "F_test_n": {
                               f: int((g["fold"] == f).sum()) for f in FOLDS},
                           "nba_sd_proxy_by_fold": nba_sd if sport == "NBA" else None}

    df.to_csv(os.path.join(WORK, "games_unified.csv"), index=False)

    # ---------- cells: favored cushion, underdog cushion, moneyline baselines
    rows = []
    for sport, cush in CUSHIONS.items():
        g = df[(df["sport"] == sport) & (df["fold"].isin(list(FOLDS.keys())))].copy()
        for fold in FOLDS:
            gf = g[g["fold"] == fold]
            if len(gf) == 0:
                continue
            for lo, hi in TIERS:
                gt = gf[(gf["p_fav"] >= lo) & (gf["p_fav"] < hi)].copy()
                tier = f"[{lo:.2f},{min(hi, 1.0):.2f})"
                if len(gt) == 0:
                    continue
                gt["date_str"] = gt["date"].dt.strftime("%Y-%m-%d")
                base = {"sport": sport, "fold": fold, "test_season": FOLDS[fold][0], "ml_tier": tier,
                        "n_tier": int(len(gt))}
                # moneyline baselines
                rows.append({**base, "variant": "fav_ML", "cushion": 0.0, **cell_stats(gt.assign(c=gt["fav_ml_win"]), "c")})
                rows.append({**base, "variant": "dog_ML", "cushion": 0.0, **cell_stats(gt.assign(c=gt["dog_ml_win"]), "c")})
                for k in cush:
                    gk = gt.assign(c_fav=(gt["fav_margin"] + k > 0).astype(int),
                                   c_dog=(gt["dog_margin"] + k > 0).astype(int))
                    rows.append({**base, "variant": "fav_plus", "cushion": k, **cell_stats(gk, "c_fav")})
                    rows.append({**base, "variant": "dog_plus", "cushion": k, **cell_stats(gk, "c_dog")})

    cells = pd.DataFrame(rows)
    # hit - moneyline-implied (incremental over vig-free ML; NOT an ask edge)
    cells["hit_minus_p_fav_vf"] = cells["hit"] - cells["mean_p_fav_vf"]
    # for dog variants, p_fav-based implied is not the dog implied: use 1 - p_fav
    m = cells["variant"] == "dog_plus"
    cells.loc[m, "hit_minus_p_fav_vf"] = cells.loc[m, "hit"] - (1 - cells.loc[m, "mean_p_fav_vf"])
    cells.to_csv(os.path.join(WORK, "cells.csv"), index=False)

    # ---------- real Kalshi asks (NHL +1.5, Oct 23 - Dec 22 2026)
    k = pd.read_csv(os.path.join(ROOT, "research/nhl/cos050_cos051_2026-12-22/kalshi_nhl_spread_2026_study.csv"))
    k["date"] = pd.to_datetime(k["date"])
    assert k["fav_plus15_no_ask"].notna().all() and k["gid"].is_unique
    ask = k["fav_plus15_no_ask"].astype(float).values
    hit = k["fav_plus15_hit"].astype(float).values
    fee_t = np.array([fee_taker(a) for a in ask])
    fee_m = np.array([fee_maker(a) for a in ask])
    cost_t = ask + fee_t
    pnl_t = hit * (1 - ask - fee_t) - (1 - hit) * (ask + fee_t)
    pnl_m = hit * (1 - ask - fee_m) - (1 - hit) * (ask + fee_m)
    cost_m = ask + fee_m
    k["pnl_t"] = pnl_t
    k["cost_t"] = cost_t
    k["pnl_m"] = pnl_m
    k["cost_m"] = cost_m
    k["hit"] = hit
    k["ask"] = ask
    k["date_str"] = k["date"].dt.strftime("%Y-%m-%d")
    k["tier"] = pd.cut(k["p_fav_ml_mid"], [0.0, 0.55, 0.60, 0.65, 0.70, 0.80, 1.01], right=False,
                       labels=["<0.55", "[0.55,0.60)", "[0.60,0.65)", "[0.65,0.70)", "[0.70,0.80)", "0.80+"]).astype(str)

    def real_cell(sub, label):
        n = len(sub)
        if n == 0:
            return None
        dates = sub["date_str"].values
        ud, inv = np.unique(dates, return_inverse=True)
        sp = np.bincount(inv, weights=sub["pnl_t"].values, minlength=len(ud))
        sc = np.bincount(inv, weights=sub["cost_t"].values, minlength=len(ud))
        spm = np.bincount(inv, weights=sub["pnl_m"].values, minlength=len(ud))
        scm = np.bincount(inv, weights=sub["cost_m"].values, minlength=len(ud))
        D = len(ud)
        di = RNG.integers(0, D, (B, D))
        roi_b = sp[di].sum(axis=1) / sc[di].sum(axis=1)
        roim_b = spm[di].sum(axis=1) / scm[di].sum(axis=1)
        gi = RNG.integers(0, n, (B, n))
        roig_b = sub["pnl_t"].values[gi].sum(axis=1) / sub["cost_t"].values[gi].sum(axis=1)
        roi = sub["pnl_t"].sum() / sub["cost_t"].sum()
        # bootstrap p-value (two-sided) for ROI > 0 under date clustering
        p_b = 2 * min((roi_b <= 0).mean(), (roi_b >= 0).mean())
        k_hit = int(sub["hit"].sum())
        lo, hi = wilson(k_hit, n)
        # calibration advantage hit - ask (raw) with date-clustered bootstrap CI
        sd_ = np.bincount(inv, weights=(sub["hit"] - sub["ask"]).values, minlength=len(ud))
        dd_ = sd_[di].sum(axis=1) / np.bincount(inv, minlength=len(ud)).astype(float)[di].sum(axis=1)
        gcal = RNG.integers(0, n, (B, n))
        gcal_b = (sub["hit"] - sub["ask"]).values[gcal].mean(axis=1)
        return {"cell": label, "n": n, "n_dates": D, "hit": float(sub["hit"].mean()), "wilson95": [lo, hi],
                "mean_ask": float(sub["ask"].mean()), "mean_fee_taker": float(sub["fee_t"].mean()),
                "hit_minus_ask_raw": float((sub["hit"] - sub["ask"]).mean()),
                "hit_minus_ask_raw_date95": [float(np.percentile(dd_, 2.5)), float(np.percentile(dd_, 97.5))],
                "hit_minus_ask_raw_game95": [float(np.percentile(gcal_b, 2.5)), float(np.percentile(gcal_b, 97.5))],
                "hit_minus_ask_taker": float((sub["hit"] - sub["ask"] - sub["fee_t"]).mean()),
                "roi_taker": float(roi), "roi_taker_date95": [float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))],
                "roi_taker_game95": [float(np.percentile(roig_b, 2.5)), float(np.percentile(roig_b, 97.5))],
                "roi_maker_stress": float(sub["pnl_m"].sum() / sub["cost_m"].sum()),
                "roi_maker_date95": [float(np.percentile(roim_b, 2.5)), float(np.percentile(roim_b, 97.5))],
                "p_boot_roi": float(p_b)}

    k["fee_t"] = fee_t
    k["fee_m"] = fee_m
    real = []
    real.append(real_cell(k, "NHL|fav+1.5|ALL Oct23-Dec22 2026"))
    real.append(real_cell(k[k["date"] >= "2026-12-01"], "NHL|fav+1.5|Dec1-22 2026 (zero-refit check)"))
    for t in sorted(k["tier"].unique()):
        real.append(real_cell(k[k["tier"] == t], f"NHL|fav+1.5|tier {t}"))
    real = [r for r in real if r is not None]
    pvals = np.array([r["p_boot_roi"] for r in real[2:]])
    # BH across the per-tier cells
    order = np.argsort(pvals)
    m_ = len(pvals)
    bh = np.empty(m_)
    running = 1.0
    for rank, idx in reversed(list(enumerate(order, start=1))):
        running = min(running, pvals[idx] * m_ / rank)
        bh[idx] = running
    for r, q in zip(real[2:], bh):
        r["bh_q_tier_cells"] = float(q)
    # Holm
    holm = np.empty(m_)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, (m_ - rank) * pvals[idx])
        holm[idx] = min(run, 1.0)
    for r, hq in zip(real[2:], holm):
        r["holm_p_tier_cells"] = float(hq)

    # ---------- bust-mode diagnostics (descriptive, pooled historical F1+F2+F3)
    busts = {}
    hist = df[df["fold"].isin(list(FOLDS.keys()))].copy()
    for sport, cush in CUSHIONS.items():
        g = hist[hist["sport"] == sport].copy()
        if len(g) == 0:
            continue
        g["fav_is_home"] = g["fav_home"].astype(int)
        g["total_tercile"] = pd.qcut(g["total"].rank(method="first"), 3, labels=["low", "mid", "high"]) if g["total"].notna().sum() > 30 else "NA"
        g["fav_b2b"] = np.where(g["fav_home"], g["b2b_home"], g["b2b_away"])
        g["fav_backup"] = np.where(g["fav_home"], g["backup_home"], g["backup_away"])
        g["fav_rest"] = np.where(g["fav_home"], g["rest_home"], g["rest_away"])
        g["opp_rest"] = np.where(g["fav_home"], g["rest_away"], g["rest_home"])
        g["rest_diff"] = g["fav_rest"] - g["opp_rest"]
        rec = {"base_rates_all_games": {
            "fav_home_share": float(g["fav_home"].mean()),
            "fav_b2b_share": float(g["fav_b2b"].mean()) if g["fav_b2b"].notna().any() else None,
            "fav_backup_goalie_share": float(g["fav_backup"].mean()) if g["fav_backup"].notna().any() else None,
            "mean_fav_rest": float(g["fav_rest"].mean()) if g["fav_rest"].notna().any() else None}}
        for k_ in cush:
            fav_loss_by = np.where(g["fav_margin"] <= -k_, 1, 0)
            g["fav_bust_cushion"] = 1 - (g["fav_margin"] + k_ > 0).astype(int)
            bust = g[g["fav_bust_cushion"] == 1]
            rec[str(k_)] = {"n_fav_busts": int(len(bust)), "n": int(len(g)), "bust_rate": float(len(bust) / len(g)),
                            "bust_share_fav_home": float(bust["fav_is_home"].mean()) if len(bust) else None,
                            "bust_by_total_tercile": {str(t): int(c) for t, c in bust["total_tercile"].value_counts().items()} if isinstance(bust["total_tercile"].dtype, pd.CategoricalDtype) else None,
                            "bust_fav_b2b_share": float(bust["fav_b2b"].mean()) if bust["fav_b2b"].notna().any() else None,
                            "bust_fav_backup_goalie_share": float(bust["fav_backup"].mean()) if bust["fav_backup"].notna().any() else None,
                            "bust_mean_fav_rest": float(bust["fav_rest"].mean()) if bust["fav_rest"].notna().any() else None,
                            "bust_mean_rest_diff": float(bust["rest_diff"].mean()) if bust["rest_diff"].notna().any() else None,
                            "mean_fav_rest_all": float(g["fav_rest"].mean()) if g["fav_rest"].notna().any() else None,
                            "hit_by_home_away": {
                                "fav_home_hit": float((g.loc[g["fav_home"], "fav_margin"] + k_ > 0).mean()) if g["fav_home"].any() else None,
                                "fav_away_hit": float((g.loc[~g["fav_home"], "fav_margin"] + k_ > 0).mean()) if (~g["fav_home"]).any() else None}}
        busts[sport] = rec

    # ---------- pooled F1+F2 favored vs underdog vs moneyline baselines (hit rates, no price)
    pooled = []
    fz = cells[cells["fold"].isin(["F1", "F2"])]
    for (sp, var, kk), grp in fz.groupby(["sport", "variant", "cushion"]):
        nn = grp["n"].sum()
        pooled.append({"sport": sp, "variant": var, "cushion": float(kk), "n_F1_F2": int(nn),
                       "hit_pooled": float((grp["hit"] * grp["n"]).sum() / nn)})

    # ---------- verdict logic
    fold_cells = cells[(cells["variant"] == "fav_plus")]
    lock = []
    for (sp, tier, kk), grp in fold_cells.groupby(["sport", "ml_tier", "cushion"]):
        fo = dict(zip(grp["fold"], grp["hit"]))
        nn = dict(zip(grp["fold"], grp["n"]))
        if all(f in fo and nn[f] >= 30 and fo[f] >= 0.95 for f in ("F1", "F2")):
            lock.append({"sport": sp, "ml_tier": tier, "cushion": float(kk), "F1_hit": fo["F1"], "F2_hit": fo["F2"],
                         "F1_n": int(nn["F1"]), "F2_n": int(nn["F2"])})
    edge_flag = False  # requires historical asks in F1 & F2 (none exist)
    verdict = {
        "EDGE": False,
        "EDGE_reason": "Not evaluable for F1/F2: no historical alt-spread asks exist locally (odds_hist.db contains player props only). Real Kalshi asks exist only for NHL +1.5 Oct 23 - Dec 22 2026 (F3-era).",
        "DEPLOYABLE_FIX_calibration": False,
        "DEPLOYABLE_FIX_reason": "hit - p_mkt not computable for historical F1/F2 (no market price). Real-ask NHL +1.5 calibration only in 2026 and not replicated in F1/F2.",
        "lock_cells_ge_95_F1_and_F2": lock,
        "verdict": "NO EDGE",
    }

    out = {
        "fbq": "FBQ-242", "title": "Favored-team positive alt-spread cushions across NHL, NBA, NFL, NCAAB",
        "limits": "Read-only; no DB writes; no bets/RFQs; outputs in research/freebuff_runs/ only",
        "b_bootstrap": B, "seed": 242,
        "folds": {k_: {"test_season": v[0], "train_seasons": v[1]} for k_, v in FOLDS.items()},
        "coverage": coverage,
        "nba_sd_proxy": nba_sd,
        "tiers": [f"[{lo:.2f},{min(hi,1.0):.2f})" for lo, hi in TIERS],
        "cushions": CUSHIONS,
        "cells_historical_hit_rates": json.loads(cells.to_json(orient="records")),
        "real_kalshi_asks_nhl_plus15": real,
        "busts_descriptive_pooled": busts,
        "pooled_F1_F2_hit_rates_fav_vs_dog_vs_ML": pooled,
        "multiplicity": {"historical_cells": int(len(cells)), "historical_test_applicable": 0,
                         "real_ask_tier_cells": int(len(real) - 2), "method": "BH and Holm on bootstrap two-sided p for ROI, tier cells only"},
        "verdict": verdict,
    }

    def clean(o):
        if isinstance(o, dict):
            return {str(k_): clean(v) for k_, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(x) for x in o]
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating, float)):
            return None if (o != o) else float(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        return o

    with open(OUT_JSON, "w") as f:
        json.dump(clean(out), f, indent=1, default=str)
    print("wrote", OUT_JSON)
    print("cells", len(cells), "real rows", len(k), "lock cells", len(lock))


if __name__ == "__main__":
    main()
