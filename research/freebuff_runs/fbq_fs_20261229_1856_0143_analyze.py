#!/usr/bin/env python3
"""FBQ-FS-20261229-1856-0143: matchup_dominant_side (ALL) -- walk-forward variants.

Research only. Read-only derived inputs; no SQLite/DB opened; no bets/orders/APIs;
no live model edits; no git commit/push. All new outputs stay in
research/freebuff_runs/fbq_fs_20261229_1856_0143_work/ and the study-prefixed
files in research/freebuff_runs/.

Design
- Input panel: FBQ-FS-20261229-1735-0119 derived panel (moneyline+spread rows,
  real Kalshi yes/no entry asks, ET slate date sd, y graded; favorite/model flags)
  built from the 0019 entry panel (T-60 snapshot, width <= 5c).
- Walk-forward matchup model: per-sport Ridge margin model refit per slate date on
  strictly prior historical games (<= 2026-12-26), dominant team = predicted
  margin winner. dominant-side YES = dominant team's own moneyline ticker / favorite
  main spread rung (YES if model agrees with market favorite else NO).
- Variants test market-favorite dominance, walk-forward model dominance, simple
  form/rest match-up dominance, prior-game near-miss gap rules, near-miss ladder
  rungs (depth 1-2 and split depth 1 / depth 2) and explicit inverse sides.
- 20 ET dates 2026-12-03..2026-12-26; fit <= 2026-12-12, late OOS >= 2026-12-13.
- ROI: real Kalshi ask; taker fee exact ceil cents per $1 stake
  (fee = ceil(0.07 * (1/p) * p * (1-p) * 100)/100); profit/cost aggregate ROI.
- Inference: ET-date cluster-robust t (df = dates-1); date- and game-cluster
  bootstrap 95% CI (B=1000). Global BH + Holm over every formal p-value.
- Promotion gate (predeclared): positive full ROI AND positive late OOS ROI,
  n>=50, dates>=5, n_late>=20, global BH q<=0.05, Holm<=0.05.
- Calibration: market mid calibration and model p calibration (Brier, logloss,
  ECE, slope/intercept) + formal Brier-skill vs market tests.
- Near-miss outcome diagnostic (post-game selected; not tradable; formal=False).
- No synthetic asks (no translated_main_fair / zero-vig rows). No maker claim.
"""
from __future__ import annotations

import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
IN_WORK = RUN / "fbq_fs_20261229_1735_0119_work"
EP_PATH = RUN / "fbq_fs_20261228_1733_0019_work/entry_panel.parquet"
PANEL_PATH = IN_WORK / "panel.parquet"
GAMES_PATH = IN_WORK / "games.parquet"
NCAAB_MAP_PATH = IN_WORK / "ncaab_map.json"
TG_PATH = RUN / "matchup_rating_work/team_games.parquet"
CBB_PATH = ROOT / "data/cbb/games.parquet"
WORK = RUN / "fbq_fs_20261229_1856_0143_work"

STUDY_ID = "FBQ-FS-20261229-1856-0143"
MAX_DATE = "2026-12-26"
FIT_END = "2026-12-12"
TEST_START = "2026-12-13"
SPORTS = ["ALL", "NBA", "NCAAB", "NFL", "NHL"]
SEED = 20261229
B = 1000

import sys
sys.path.insert(0, str(RUN))
import frozen_evaluator as FE  # noqa: E402

# ---------------------------------------------------------------------------
# LEAGUE / VARIANT BANDS (predeclared)
# ---------------------------------------------------------------------------
ML_BANDS = [("all", 0.0, 1.0), ("50-60", 0.5, 0.6), ("60-70", 0.6, 0.7),
            ("70-80", 0.7, 0.8), ("80-90", 0.8, 0.9), ("90-95", 0.9, 0.95),
            ("95-99", 0.95, 0.99)]
MAIN_BANDS = [("all", 0.0, 1.0), ("30-45", 0.3, 0.45), ("45-55", 0.45, 0.55),
              ("55-65", 0.55, 0.65), ("65-80", 0.65, 0.8)]
NEAR_BANDS = [("all", 0.0, 1.0), ("20-40", 0.2, 0.4), ("40-60", 0.4, 0.6),
              ("60-80", 0.6, 0.8)]
NEAR_SPLIT_BANDS = [("all", 0.0, 1.0), ("40-60", 0.4, 0.6)]
MODEL_ML_BANDS = [("all", 0.0, 1.0), ("30-50", 0.3, 0.5), ("50-70", 0.5, 0.7),
                  ("70-90", 0.7, 0.9)]
MODEL_ML_NO_BANDS = [("all", 0.0, 1.0), ("30-50", 0.3, 0.5), ("50-70", 0.5, 0.7)]
MODEL_SPR_BANDS = [("all", 0.0, 1.0), ("35-65", 0.35, 0.65)]
STRENGTH_BUCKETS = [("close_le3.5", 0.0, 3.51), ("mid_4.5_8.5", 3.51, 8.51),
                    ("big_ge9.5", 8.51, 100.0)]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def brier(p, y):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2)) if len(y) else np.nan


def logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))) if len(y) else np.nan


def ece_bins(p, y, nb=10):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(y) == 0:
        return np.nan
    edges = np.linspace(0.0, 1.0, nb + 1)
    e = 0.0
    for i in range(nb):
        m = (p >= edges[i]) & ((p < edges[i + 1]) if i < nb - 1 else (p <= edges[i + 1]))
        if m.sum() > 0:
            e += abs(float(p[m].mean()) - float(y[m].mean())) * int(m.sum()) / len(p)
    return float(e)


def cluster_t(vals, clusters):
    vals = np.asarray(vals, dtype=float)
    clusters = np.asarray(clusters, dtype=object)
    n = len(vals)
    if n < 2:
        return np.nan, np.nan
    mean = float(vals.mean())
    s = pd.Series(vals - mean).groupby(clusters).sum().to_numpy(dtype=float)
    G = len(s)
    if G < 2:
        return np.nan, np.nan
    var = G / (G - 1.0) * float((s ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 0.0))
    if se <= 0 or not np.isfinite(se):
        return np.nan, np.nan
    t = mean / se
    p = float(2.0 * stats.t.sf(abs(t), G - 1))
    return float(t), p


def cluster_boot_ci(profit, cost, clusters, seed=SEED, B=B):
    profit = np.asarray(profit, dtype=float)
    cost = np.asarray(cost, dtype=float)
    g = pd.DataFrame({"profit": profit, "cost": cost, "cl": pd.Series(clusters).astype(str)}).groupby("cl").sum()
    gp = g["profit"].to_numpy(dtype=float)
    gc = g["cost"].to_numpy(dtype=float)
    G = len(gp)
    if G < 2:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    rp = gp[idx].sum(axis=1)
    rc = gc[idx].sum(axis=1)
    ratios = np.where(rc > 0, rp / np.where(rc > 0, rc, 1.0), np.nan)
    ratios = ratios[np.isfinite(ratios)]
    if len(ratios) == 0:
        return (np.nan, np.nan)
    return (float(np.percentile(ratios, 2.5)), float(np.percentile(ratios, 97.5)))


def side_rows(df, side_or_mask):
    """Build row-level side table with exact taker-fee P&L.

    side_or_mask: 'yes' / 'no' or a boolean Series aligned with df.index.
    Returns a copy filtered to valid graded rows with columns ask, hit, mid_side,
    sel_yes, contracts, fee, profit, cost, roi_row.
    """
    d = df.copy()
    if isinstance(side_or_mask, str):
        is_yes = pd.Series(side_or_mask == "yes", index=d.index)
    else:
        is_yes = pd.Series(side_or_mask, index=d.index)
        if is_yes.isna().any():
            is_yes = is_yes.fillna(False)
        is_yes = is_yes.astype(bool)
    d["sel_yes"] = is_yes
    d["ask"] = np.where(is_yes.to_numpy(), d["yes_ask"].to_numpy(float), d["no_ask"].to_numpy(float))
    d["hit"] = np.where(is_yes.to_numpy(), d["y"].to_numpy(float), 1.0 - d["y"].to_numpy(float))
    d["mid_side"] = np.where(
        is_yes.to_numpy(),
        (d["yes_bid"].to_numpy(float) + d["yes_ask"].to_numpy(float)) / 2.0,
        (d["no_bid"].to_numpy(float) + d["no_ask"].to_numpy(float)) / 2.0,
    )
    d = d[d["y"].notna() & d["ask"].notna() & (d["ask"] > 0) & (d["ask"] <= 1)].copy()
    if len(d) == 0:
        for c in ["contracts", "fee", "profit", "cost", "roi_row"]:
            d[c] = pd.Series(dtype=float)
        return d
    ask = d["ask"].to_numpy(dtype=float)
    hit = d["hit"].to_numpy(dtype=float)
    contracts = 1.0 / ask
    fee = np.asarray(FE.taker_fee(contracts, ask), dtype=float)
    d["contracts"] = contracts
    d["fee"] = fee
    d["profit"] = contracts * (hit - ask) - fee
    d["cost"] = contracts * ask + fee
    d["roi_row"] = d["profit"] / d["cost"]
    return d


def summary_stats(d):
    n = len(d)
    if n == 0:
        return {"n": 0, "n_dates": 0, "n_games": 0, "hit": np.nan, "mean_ask": np.nan,
                "mean_mid": np.nan, "roi": np.nan, "t_date": np.nan, "p": np.nan,
                "t_game": np.nan, "p_game": np.nan, "ci_lo": np.nan, "ci_hi": np.nan,
                "ci_lo_game": np.nan, "ci_hi_game": np.nan}
    profit = d["profit"].to_numpy(dtype=float)
    cost = d["cost"].to_numpy(dtype=float)
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else np.nan
    dates = d["sd"].astype(str).to_numpy()
    gids = d["game_key"].astype(str).to_numpy()
    t_date, p_date = cluster_t(d["roi_row"].to_numpy(dtype=float), dates)
    t_game, p_game = cluster_t(d["roi_row"].to_numpy(dtype=float), gids)
    ci_lo, ci_hi = cluster_boot_ci(profit, cost, dates, seed=SEED + n)
    ci_lo_g, ci_hi_g = cluster_boot_ci(profit, cost, gids, seed=SEED + 7919 + n)
    return {
        "n": int(n), "n_dates": int(pd.Series(dates).nunique()),
        "n_games": int(pd.Series(gids).nunique()),
        "hit": float(d["hit"].mean()), "mean_ask": float(d["ask"].mean()),
        "mean_mid": float(d["mid_side"].mean()),
        "roi": roi, "t_date": t_date, "p": p_date, "t_game": t_game, "p_game": p_game,
        "ci_lo": ci_lo, "ci_hi": ci_hi, "ci_lo_game": ci_lo_g, "ci_hi_game": ci_hi_g,
    }


def split_stats(d):
    out = {}
    for tag, mask in [("fit", d["sd"].astype(str) <= FIT_END), ("late", d["sd"].astype(str) >= TEST_START)]:
        sub = d[mask]
        if len(sub) == 0:
            out[f"roi_{tag}"] = np.nan
            out[f"n_{tag}"] = 0
            out[f"hit_{tag}"] = np.nan
        else:
            out[f"roi_{tag}"] = float(sub["profit"].sum() / sub["cost"].sum())
            out[f"n_{tag}"] = int(len(sub))
            out[f"hit_{tag}"] = float(sub["hit"].mean())
    return out


def calib_stats(p, y, ask=None):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    n = len(y)
    if n == 0:
        return {}
    out = {
        "n": int(n), "hit": float(y.mean()), "mean_p": float(p.mean()),
        "bias_p": float(y.mean() - p.mean()), "brier": brier(p, y),
        "logloss": logloss(p, y), "ece10": ece_bins(p, y),
    }
    if ask is not None:
        ask = np.asarray(ask, dtype=float)[ok]
        out["mean_ask"] = float(np.nanmean(ask))
        out["ask_minus_p"] = float(np.nanmean(ask) - out["mean_p"])
    if len(np.unique(y)) > 1 and np.std(logit(p)) > 0:
        try:
            from sklearn.linear_model import LogisticRegression
            lr = LogisticRegression(C=1e9, solver="lbfgs", max_iter=1000).fit(logit(p).reshape(-1, 1), y)
            out["cal_intercept"] = float(lr.intercept_[0])
            out["cal_slope"] = float(lr.coef_[0, 0])
        except Exception:
            out["cal_intercept"] = np.nan
            out["cal_slope"] = np.nan
    else:
        out["cal_intercept"] = np.nan
        out["cal_slope"] = np.nan
    return out


# ---------------------------------------------------------------------------
# Data preparation / leakage checks
# ---------------------------------------------------------------------------
def load_merged():
    panel = pd.read_parquet(PANEL_PATH)
    games = pd.read_parquet(GAMES_PATH)
    games["model_ok_b"] = games["model_ok"].map(lambda v: bool(v) if v is not None and v == v else False)
    games["dom_is_fav_b"] = games["model_dom_is_fav"].map(lambda v: bool(v) if v is not None and v == v else False)
    games["dom_code"] = np.where(games["model_ok_b"],
                                 np.where(games["dom_is_fav_b"], games["fav_team"], games["dog_team"]), None)
    games["g_sd"] = games["sd"].astype(str)
    games["missing_fav_dog"] = games["fav_team"].isna() | games["dog_team"].isna()
    keep = ["game_key", "g_sd", "missing_fav_dog", "model_ok_b", "dom_is_fav_b", "dom_code",
            "model_p_dom_win", "model_p_dom_cover", "model_p_fav_win", "model_p_fav_cover",
            "model_pred_margin_home", "model_sigma", "model_train_n", "model_train_max_date",
            "prev_margin_fav", "prev_date_fav", "fav_team_hist", "home_team", "away_team", "neutral",
            "h_l10_margin", "a_l10_margin", "h_l5_margin", "a_l5_margin", "h_l10_win", "a_l10_win",
            "h_l10_total", "a_l10_total", "h_rest_days", "a_rest_days", "h_b2b", "a_b2b",
            "h_prev_date", "a_prev_date"]
    games = games[keep].copy()
    p = panel.merge(games, on="game_key", how="left")
    p["model_ok"] = p["model_ok_b"].fillna(False).astype(bool)
    p["dom_is_fav"] = p["dom_is_fav_b"].fillna(False).astype(bool)
    p["dom_code"] = p["dom_code"].where(p["dom_code"].notna(), None)
    return p, games, panel, panel


def _score_lookups():
    tg = pd.read_parquet(TG_PATH)
    tg = tg[(tg["et_date"].astype(str).str[:10] <= MAX_DATE) & (tg["home"] == 1) &
            tg["team_score"].notna() & tg["opp_score"].notna()].copy()
    tg["et_date"] = tg["et_date"].astype(str).str[:10]
    pro_scores = {}
    for r in tg.itertuples(index=False):
        pro_scores[(str(r.sport), r.et_date, frozenset([str(r.team), str(r.opp)]))] = (
            float(r.team_score), float(r.opp_score), str(r.team))

    cbb = pd.read_parquet(CBB_PATH, columns=["start_utc", "home_abbr", "away_abbr", "home_score", "away_score"])
    cbb["et_date"] = pd.to_datetime(cbb["start_utc"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    cbb_raw_max = str(cbb["et_date"].max())
    cbb_use = cbb[(cbb["et_date"] <= MAX_DATE) & cbb["home_score"].notna() & cbb["away_score"].notna()]
    cbb_scores = {}
    for r in cbb_use.itertuples(index=False):
        cbb_scores[(r.et_date, frozenset([str(r.home_abbr), str(r.away_abbr)]))] = (
            float(r.home_score), float(r.away_score), str(r.home_abbr))
    return pro_scores, cbb_scores, cbb_raw_max, cbb_use


def leakage_checks(p, games, panel_raw, entry):
    ep = epl = entry
    et_ts = pd.to_datetime(ep["snapshot_ts_utc"], utc=True)
    et_tip = et_ts + pd.to_timedelta(ep["minutes_to_tip"], unit="m")
    et_re = et_tip.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    et_mismatch = int((et_re != ep["sd"]).sum())

    bad_ask = int(((p["yes_ask"] <= 0) | (p["yes_ask"] > 1) |
                   (p["no_ask"] <= 0) | (p["no_ask"] > 1)).sum())
    bad_bidask = int(((p["yes_bid"] > p["yes_ask"]) | (p["no_bid"] > p["no_ask"])).sum())
    max_spot = float((p["yes_ask"] - p["yes_bid"]).max())

    gmap = games.set_index("game_key")
    pm = p[["game_key", "sd"]].drop_duplicates("game_key").copy()
    pm["g_sd"] = pm["game_key"].map(lambda k: str(gmap.at[k, "g_sd"]) if k in gmap.index else None)
    sd_join_mismatch = int((pm["g_sd"].notna() & (pm["g_sd"] != pm["sd"].astype(str))).sum())

    ok_games = games[games["model_ok_b"]].copy()
    train_viol = int((ok_games["model_train_max_date"].astype(str) >= ok_games["g_sd"].astype(str)).sum())
    prior_viol = 0
    prior_checked = 0
    for c in ["h_prev_date", "a_prev_date", "prev_date_fav"]:
        if c in ok_games.columns:
            v = ok_games[c]
            prior_checked += int(v.notna().sum())
            prior_viol += int((v.notna() & (pd.to_datetime(v).dt.strftime("%Y-%m-%d") >= ok_games["g_sd"].astype(str))).sum())

    # Label agreement vs final scores (main spread rung + all spread + ML)
    pro_scores, cbb_scores, cbb_raw_max, cbb_use = _score_lookups()
    c2a = json.loads(NCAAB_MAP_PATH.read_text())["code_to_abbr"]

    def get_score(r):
        if r.sport == "NCAAB":
            return cbb_scores.get((r.sd, frozenset([str(r.home_team), str(r.away_team)])))
        return pro_scores.get((r.sport, r.sd, frozenset([str(r.home_team), str(r.away_team)])))

    pp = p.merge(games[["game_key", "home_team", "away_team", "fav_team_hist"]], on="game_key", how="left",
                 suffixes=("", "_g")) if "home_team" in p.columns else p.copy()
    # p already carries home_team/away_team/fav_team_hist from load_merged; do not merge duplicates
    pp = p.copy()
    pp["team_hist"] = np.where(pp["sport"] == "NCAAB", pp["team"].map(c2a), pp["team"])

    def margin_for_row(r):
        sc = get_score(r)
        if sc is None:
            return np.nan
        hs, as_, ht = sc
        return (hs - as_) if str(r.team_hist) == ht else (as_ - hs)

    fm = pp[(pp["market_type"] == "spread") & pp["is_fav_main_rung"] & pp["y"].notna() &
            pp["fav_team_hist"].notna()].copy()
    fm["margin"] = [margin_for_row(r) for r in fm.itertuples(index=False)]
    ok = fm.dropna(subset=["margin"])
    fm_pred = np.where(ok["margin"] > ok["line"], 1.0, np.where(ok["margin"] < ok["line"], 0.0, np.nan))
    fm_agree = float((fm_pred == ok["y"].to_numpy()).mean()) if len(ok) else np.nan

    sp = pp[(pp["market_type"] == "spread") & pp["y"].notna() & pp["fav_team_hist"].notna()].copy()
    sp["margin"] = [margin_for_row(r) for r in sp.itertuples(index=False)]
    oks = sp.dropna(subset=["margin"])
    sp_pred = np.where(oks["margin"] > oks["line"], 1.0, np.where(oks["margin"] < oks["line"], 0.0, np.nan))
    sp_agree = float((sp_pred == oks["y"].to_numpy()).mean()) if len(oks) else np.nan

    ml = pp[(pp["market_type"] == "moneyline") & pp["y"].notna() & pp["fav_team_hist"].notna()].copy()
    ml["margin"] = [margin_for_row(r) for r in ml.itertuples(index=False)]
    okm = ml.dropna(subset=["margin"])
    ml_pred = np.where(okm["margin"] > 0, 1.0, np.where(okm["margin"] < 0, 0.0, np.nan))
    ml_agree = float((ml_pred == okm["y"].to_numpy()).mean()) if len(okm) else np.nan

    lev = {
        "study_id": STUDY_ID,
        "max_allowed_fit_date": MAX_DATE,
        "entry_panel_path": str(EP_PATH.relative_to(ROOT)),
        "panel_path": str(PANEL_PATH.relative_to(ROOT)),
        "games_path": str(GAMES_PATH.relative_to(ROOT)),
        "entry_panel_min_date": str(ep["sd"].min()),
        "entry_panel_max_date": str(ep["sd"].max()),
        "entry_rows_after_max_date": int((ep["sd"].astype(str) > MAX_DATE).sum()),
        "panel_min_date": str(p["sd"].min()),
        "panel_max_date": str(p["sd"].max()),
        "panel_rows_after_max_date": int((p["sd"].astype(str) > MAX_DATE).sum()),
        "et_rows_checked": int(len(ep)),
        "et_date_conversion_mismatch_rows": et_mismatch,
        "et_date_conversion_rule": "snapshot_ts_utc (UTC) + minutes_to_tip -> America/New_York date == sd; no raw UTC [:10] slicing",
        "games_vs_panel_sd_join_rows_checked": int(pm["g_sd"].notna().sum()),
        "games_vs_panel_sd_join_mismatches": sd_join_mismatch,
        "bad_ask_rows": bad_ask,
        "bad_bidask_rows": bad_bidask,
        "max_spot_spread": max_spot,
        "synthetic_ask_used": False,
        "translated_main_fair_columns_present": [c for c in p.columns if "translated" in str(c).lower() or "main_fair" in str(c).lower()],
        "sqlite_opened": False,
        "model_train_rows_checked": int(len(ok_games)),
        "model_train_date_violations": train_viol,
        "prior_feature_pairs_checked": prior_checked,
        "prior_feature_date_violations": prior_viol,
        "walk_forward_model": "per-sport Ridge margin model fit for each slate date on games strictly before that date; target home margin; no same-date or future outcomes used",
        "hist_team_games_max_date": str(pd.read_parquet(TG_PATH)["et_date"].astype(str).str[:10].max()),
        "cbb_raw_max_date_after_utc_to_et": cbb_raw_max,
        "cbb_label_check_rows_le_cutoff": int(len(cbb_use)),
        "label_agreement_main_spread_rung": {
            "n_matched": int(len(ok)), "n_missing_score": int(fm["margin"].isna().sum()),
            "n_total_graded_with_favmap": int(len(fm)),
            "agreement": fm_agree,
            "n_disagree": int((fm_pred != ok["y"].to_numpy()).sum()) if len(ok) else 0,
        },
        "label_agreement_all_spread_rows": {
            "n_matched": int(len(oks)), "n_missing_score": int(sp["margin"].isna().sum()),
            "n_total_graded_with_favmap": int(len(sp)), "agreement": sp_agree,
        },
        "label_agreement_moneyline_rows": {
            "n_matched": int(len(okm)), "n_missing_score": int(ml["margin"].isna().sum()),
            "n_total_graded_with_favmap": int(len(ml)), "agreement": ml_agree,
        },
        "excluded_one_team_side_games": int(p["game_key"].nunique() - games["game_key"].nunique()),
        "excluded_model_game_missing_fav_dog": int((games["model_ok_b"] & games["missing_fav_dog"].astype(bool)).sum()),
        "note": "All variant masks use pregame entry quotes/flags and strictly prior rolling/model features; post-game near-miss outcome diagnostic is formal=False and excluded from multiplicity.",
    }
    return lev


# ---------------------------------------------------------------------------
# Build variant cells
# ---------------------------------------------------------------------------
def prepare_frames(p):
    fav_ml = p[(p["market_type"] == "moneyline") & (p["team"] == p["fav_team"]) & p["fav_team"].notna()].copy()
    fav_main = p[(p["market_type"] == "spread") & p["is_fav_main_rung"]].copy()
    near = p[(p["market_type"] == "spread") & p["is_fav_near_rung"]].copy()
    near1 = near[near["depth"] == 1].copy()
    near2 = near[near["depth"] == 2].copy()
    dom_ml = p[(p["market_type"] == "moneyline") & p["model_ok"] &
               p["dom_code"].notna() & (p["team"] == p["dom_code"])].copy()
    fav_main_model = fav_main[fav_main["model_ok"]].copy()

    form_valid_ml = (fav_ml["model_ok"] & fav_ml["home_team"].notna() & fav_ml["fav_team_hist"].notna() &
                     fav_ml["h_l10_margin"].notna() & fav_ml["a_l10_margin"].notna() &
                     (fav_ml["h_l10_margin"] != fav_ml["a_l10_margin"]))
    fav_is_home_ml = fav_ml["fav_team_hist"] == fav_ml["home_team"]
    home_dom_ml = fav_ml["h_l10_margin"] > fav_ml["a_l10_margin"]
    form_fav_ml = fav_ml[form_valid_ml].copy()
    form_fav_ml_is_fav = (home_dom_ml[form_valid_ml] == fav_is_home_ml[form_valid_ml])

    form_valid_sp = (fav_main["model_ok"] & fav_main["home_team"].notna() & fav_main["fav_team_hist"].notna() &
                     fav_main["h_l10_margin"].notna() & fav_main["a_l10_margin"].notna() &
                     (fav_main["h_l10_margin"] != fav_main["a_l10_margin"]))
    fav_is_home_sp = fav_main["fav_team_hist"] == fav_main["home_team"]
    home_dom_sp = fav_main["h_l10_margin"] > fav_main["a_l10_margin"]
    form_fav_sp = fav_main[form_valid_sp].copy()
    form_fav_sp_is_fav = (home_dom_sp[form_valid_sp] == fav_is_home_sp[form_valid_sp])

    rest_valid_ml = (fav_ml["model_ok"] & fav_ml["home_team"].notna() & fav_ml["fav_team_hist"].notna() &
                     fav_ml["h_rest_days"].notna() & fav_ml["a_rest_days"].notna() &
                     (fav_ml["h_rest_days"] != fav_ml["a_rest_days"]))
    home_rest_ml = fav_ml["h_rest_days"] > fav_ml["a_rest_days"]
    rest_fav_ml = fav_ml[rest_valid_ml].copy()
    rest_fav_ml_is_fav = (home_rest_ml[rest_valid_ml] == fav_is_home_ml[rest_valid_ml])

    return {
        "fav_ml": fav_ml, "fav_main": fav_main, "near": near, "near1": near1, "near2": near2,
        "dom_ml": dom_ml, "fav_main_model": fav_main_model,
        "form_fav_ml": form_fav_ml, "form_fav_ml_is_fav": form_fav_ml_is_fav,
        "form_fav_sp": form_fav_sp, "form_fav_sp_is_fav": form_fav_sp_is_fav,
        "rest_fav_ml": rest_fav_ml, "rest_fav_ml_is_fav": rest_fav_ml_is_fav,
    }


def family_cells(family, prefix, d, mtype, bands, side, near_miss, inverse_side,
                 sports=SPORTS, extra_note="", phase="main", formal=True,
                 stat_name="roi_post_fee", period="full"):
    for sport in sports:
        ds = d if sport == "ALL" else d[d["sport"] == sport]
        for bname, lo, hi in bands:
            db = ds if bname == "all" else ds[(ds["ask"] >= lo) & (ds["ask"] < hi)]
            vid = f"{prefix}_{sport}_{bname}".lower().replace(" ", "_")
            yield {
                "family": family, "variant_id": vid, "sport": sport, "band": bname,
                "side": side, "near_miss": bool(near_miss), "inverse_side": bool(inverse_side),
                "d": db, "mtype": mtype, "phase": phase, "formal": bool(formal),
                "stat_name": stat_name, "note": extra_note, "period": period, "override": None,
            }


def iter_cells(p):
    F = prepare_frames(p)
    fav_ml, fav_main, near, near1, near2 = F["fav_ml"], F["fav_main"], F["near"], F["near1"], F["near2"]
    dom_ml, fav_main_model = F["dom_ml"], F["fav_main_model"]

    # 1) Market favorite dominant side
    yield from family_cells("fav_ml", "fav_ml_yes", side_rows(fav_ml, "yes"), "moneyline",
                            ML_BANDS, "yes", False, False,
                            extra_note="market favorite ML (Kalshi ML higher mid); real yes ask; taker fee")
    yield from family_cells("fav_ml", "fav_ml_no_inverse", side_rows(fav_ml, "no"), "moneyline",
                            ML_BANDS, "no", False, True,
                            extra_note="inverse side: NO on favorite ML ticker = underdog ML; real no ask")
    yield from family_cells("fav_spread_main", "fav_spread_main_yes", side_rows(fav_main, "yes"), "spread",
                            MAIN_BANDS, "yes", False, False,
                            extra_note="market favorite main spread rung covers; real yes ask")
    yield from family_cells("fav_spread_main", "fav_spread_main_no_inverse", side_rows(fav_main, "no"), "spread",
                            MAIN_BANDS, "no", False, True,
                            extra_note="inverse side: NO on favorite main spread rung = dog +line; real no ask")

    # 2) Near-miss ladder rungs + inverse sides
    yield from family_cells("fav_spread_near", "fav_spread_near_yes", side_rows(near, "yes"), "spread",
                            NEAR_BANDS, "yes", True, False,
                            extra_note="favorite near-miss ladder rungs depth 1-2 adjacent to main; real yes ask")
    yield from family_cells("fav_spread_near", "fav_spread_near_no_inverse", side_rows(near, "no"), "spread",
                            NEAR_BANDS, "no", True, True,
                            extra_note="inverse side of near-miss rung: NO on favorite near rung; real no ask")
    yield from family_cells("fav_spread_near1", "fav_spread_near1_yes", side_rows(near1, "yes"), "spread",
                            NEAR_SPLIT_BANDS, "yes", True, False,
                            extra_note="near rung depth==1 only (closest adjacent to main); real yes ask")
    yield from family_cells("fav_spread_near1", "fav_spread_near1_no_inverse", side_rows(near1, "no"), "spread",
                            NEAR_SPLIT_BANDS, "no", True, True,
                            extra_note="inverse side of near rung depth==1; real no ask")
    yield from family_cells("fav_spread_near2", "fav_spread_near2_yes", side_rows(near2, "yes"), "spread",
                            NEAR_SPLIT_BANDS, "yes", True, False,
                            extra_note="near rung depth==2; real yes ask")
    yield from family_cells("fav_spread_near2", "fav_spread_near2_no_inverse", side_rows(near2, "no"), "spread",
                            NEAR_SPLIT_BANDS, "no", True, True,
                            extra_note="inverse side of near rung depth==2; real no ask")

    # 3) Strength buckets (market favorite dominance magnitude)
    for tag, base, mtype, side, inv in [
        ("ml", fav_ml, "moneyline", "yes", False),
        ("spread", fav_main, "spread", "yes", False),
        ("spread_no_inverse", fav_main, "spread", "no", True),
    ]:
        d0 = side_rows(base, side)
        for bname, lo, hi in STRENGTH_BUCKETS:
            db = d0[(d0["fav_main_line"] >= lo) & (d0["fav_main_line"] < hi)]
            for sport in SPORTS:
                ds = db if sport == "ALL" else db[db["sport"] == sport]
                yield {
                    "family": "fav_strength", "variant_id": f"fav_strength_{tag}_{sport}_{bname}".lower(),
                    "sport": sport, "band": f"strength:{bname}", "side": side,
                    "near_miss": False, "inverse_side": inv, "d": ds, "mtype": mtype,
                    "phase": "main", "formal": True, "stat_name": "roi_post_fee",
                    "note": f"fav_main_line bucket {bname}; real ask; taker fee", "period": "full", "override": None,
                }

    # 4) Walk-forward model-dominant side
    dom_ml_s = side_rows(dom_ml, "yes")
    dom_ml_s["model_p"] = dom_ml_s["model_p_dom_win"].astype(float)
    yield from family_cells("model_dom_ml", "model_dom_ml_yes", dom_ml_s, "moneyline",
                            MODEL_ML_BANDS, "yes", False, False,
                            extra_note="walk-forward Ridge model-dominant team ML YES; strictly prior training; real ask")
    dom_ml_no = side_rows(dom_ml, "no")
    dom_ml_no["model_p"] = 1.0 - dom_ml_no["model_p_dom_win"].astype(float)
    yield from family_cells("model_dom_ml", "model_dom_ml_no_inverse", dom_ml_no, "moneyline",
                            MODEL_ML_NO_BANDS, "no", False, True,
                            extra_note="inverse side of model-dominant ML: NO on dominant team ticker; real no ask")

    for tau in [0.02, 0.05, 0.08]:
        de = dom_ml_s[(dom_ml_s["model_p"] - dom_ml_s["ask"]) >= tau].copy()
        for sport in SPORTS:
            ds = de if sport == "ALL" else de[de["sport"] == sport]
            yield {
                "family": "model_edge_ml", "variant_id": f"model_edge_ml_{sport}_tau{tau:.2f}".lower(),
                "sport": sport, "band": f"edge>={tau:.2f}", "side": "yes", "near_miss": False,
                "inverse_side": False, "d": ds, "mtype": "moneyline", "phase": "main", "formal": True,
                "stat_name": "roi_post_fee",
                "note": f"model-dominant ML where model_p - ask >= {tau:.2f}; walk-forward", "period": "full",
                "override": None,
            }

    sp_mask = fav_main_model["dom_is_fav"].astype(bool)
    dom_sp = side_rows(fav_main_model, sp_mask)
    dom_sp["model_p"] = dom_sp["model_p_dom_cover"].astype(float)
    yield from family_cells("model_dom_spread", "model_dom_spread", dom_sp, "spread",
                            MODEL_SPR_BANDS, "mixed", False, False,
                            extra_note="model-dominant side on favorite main spread rung (YES if model agrees favorite else NO); real ask")
    dom_sp_inv = side_rows(fav_main_model, ~sp_mask)
    dom_sp_inv["model_p"] = 1.0 - dom_sp_inv["model_p_dom_cover"].astype(float)
    yield from family_cells("model_dom_spread", "model_dom_spread_inverse", dom_sp_inv, "spread",
                            MODEL_SPR_BANDS, "mixed", False, True,
                            extra_note="inverse side of model-dominant main spread (fade model dominant side); real ask")

    mis_ml = dom_ml_s[~dom_ml_s["dom_is_fav"].astype(bool)].copy()
    yield from family_cells("model_mismatch", "model_mismatch_ml_yes", mis_ml, "moneyline",
                            [("all", 0.0, 1.0)], "yes", False, False,
                            extra_note="model-dominant side != market favorite (model picks dog); dog ML YES")
    mis_fav = side_rows(fav_ml[fav_ml["model_ok"] & (~fav_ml["dom_is_fav"].astype(bool))], "yes")
    yield from family_cells("model_mismatch", "model_mismatch_fav_ml_yes", mis_fav, "moneyline",
                            [("all", 0.0, 1.0)], "yes", False, False,
                            extra_note="fade-model: market favorite ML YES when model says dog")
    agree_ml = dom_ml_s[dom_ml_s["dom_is_fav"].astype(bool)].copy()
    yield from family_cells("model_agree", "model_agree_fav_ml_yes", agree_ml, "moneyline",
                            [("all", 0.0, 1.0)], "yes", False, False,
                            extra_note="model agrees with market favorite; favorite ML YES")

    for thr in [0.65, 0.75]:
        dc = dom_ml_s[dom_ml_s["model_p"] >= thr].copy()
        for sport in SPORTS:
            ds = dc if sport == "ALL" else dc[dc["sport"] == sport]
            yield {
                "family": "model_confidence", "variant_id": f"model_conf_ml_{sport}_{thr:.2f}".lower(),
                "sport": sport, "band": f"pdom>={thr:.2f}", "side": "yes", "near_miss": False,
                "inverse_side": False, "d": ds, "mtype": "moneyline", "phase": "main", "formal": True,
                "stat_name": "roi_post_fee", "note": f"model-dominant ML where model_p_dom_win>={thr:.2f}",
                "period": "full", "override": None,
            }
    for thr in [0.55, 0.65]:
        dc = dom_sp[dom_sp["model_p"] >= thr].copy()
        for sport in SPORTS:
            ds = dc if sport == "ALL" else dc[dc["sport"] == sport]
            yield {
                "family": "model_confidence", "variant_id": f"model_conf_spread_{sport}_{thr:.2f}".lower(),
                "sport": sport, "band": f"pdom>={thr:.2f}", "side": "mixed", "near_miss": False,
                "inverse_side": False, "d": ds, "mtype": "spread", "phase": "main", "formal": True,
                "stat_name": "roi_post_fee", "note": f"model-dominant main spread where model_p_dom_cover>={thr:.2f}",
                "period": "full", "override": None,
            }
    for thr in [5.0, 10.0]:
        dc = dom_ml_s[dom_ml_s["model_pred_margin_home"].abs() >= thr].copy()
        for sport in SPORTS:
            ds = dc if sport == "ALL" else dc[dc["sport"] == sport]
            yield {
                "family": "model_big_margin", "variant_id": f"model_bigmargin_ml_{sport}_{int(thr)}".lower(),
                "sport": sport, "band": f"abs_pred_margin>={int(thr)}", "side": "yes", "near_miss": False,
                "inverse_side": False, "d": ds, "mtype": "moneyline", "phase": "main", "formal": True,
                "stat_name": "roi_post_fee", "note": f"model-dominant ML where |model predicted margin|>={int(thr)}",
                "period": "full", "override": None,
            }

    # 5) New simple matchup dominance variants: form and rest (strictly prior features)
    form_ml_yes = F["form_fav_ml_is_fav"]
    yield from family_cells("form_dom_ml", "form_dom_ml", side_rows(F["form_fav_ml"], form_ml_yes),
                            "moneyline", [("all", 0.0, 1.0)], "mixed", False, False,
                            extra_note="dominant side = higher prior l10 margin differential (home vs away); real ask")
    yield from family_cells("form_dom_ml", "form_dom_ml_inverse", side_rows(F["form_fav_ml"], ~form_ml_yes),
                            "moneyline", [("all", 0.0, 1.0)], "mixed", False, True,
                            extra_note="inverse side of prior l10 form-dominant ML; real ask")
    form_sp_yes = F["form_fav_sp_is_fav"]
    yield from family_cells("form_dom_spread", "form_dom_spread", side_rows(F["form_fav_sp"], form_sp_yes),
                            "spread", [("all", 0.0, 1.0)], "mixed", False, False,
                            extra_note="prior l10 form-dominant side on favorite main spread rung; real ask")
    yield from family_cells("form_dom_spread", "form_dom_spread_inverse", side_rows(F["form_fav_sp"], ~form_sp_yes),
                            "spread", [("all", 0.0, 1.0)], "mixed", False, True,
                            extra_note="inverse side of prior l10 form-dominant main spread; real ask")
    rest_yes = F["rest_fav_ml_is_fav"]
    yield from family_cells("rest_dom_ml", "rest_dom_ml", side_rows(F["rest_fav_ml"], rest_yes),
                            "moneyline", [("all", 0.0, 1.0)], "mixed", False, False,
                            extra_note="dominant side = team with more prior rest days (ties excluded); real ask")
    yield from family_cells("rest_dom_ml", "rest_dom_ml_inverse", side_rows(F["rest_fav_ml"], ~rest_yes),
                            "moneyline", [("all", 0.0, 1.0)], "mixed", False, True,
                            extra_note="inverse side of rest-advantage ML; real ask")

    # 6) Prior-game near-miss gap rules (pregame observable, prior games only)
    fm = fav_main.copy()
    fm["L"] = fm["fav_main_line"].astype(float)
    fm["pm"] = pd.to_numeric(fm["prev_margin_fav"], errors="coerce")
    low_mask = np.isfinite(fm["pm"]) & (np.abs(fm["pm"] - (fm["L"] - 0.5)) < 1e-6)
    high_mask = np.isfinite(fm["pm"]) & (np.abs(fm["pm"] - (fm["L"] + 0.5)) < 1e-6)
    r_low_no = side_rows(fm[low_mask], "no")
    r_high_yes = side_rows(fm[high_mask], "yes")
    for sport in SPORTS:
        for label, df, side, inv in [
            ("prior_nearmiss_low_no", r_low_no, "no", True),
            ("prior_nearmiss_high_yes", r_high_yes, "yes", False),
        ]:
            ds = df if sport == "ALL" else df[df["sport"] == sport]
            yield {
                "family": "prior_nearmiss", "variant_id": f"{label}_{sport}".lower(), "sport": sport,
                "band": "all", "side": side, "near_miss": True, "inverse_side": inv, "d": ds,
                "mtype": "spread", "phase": "main", "formal": True, "stat_name": "roi_post_fee",
                "note": "favorite prior-game margin equal to today's main line -/+ 0.5; pregame observable; real ask",
                "period": "full", "override": None,
            }


def iter_brier_cells(p):
    F = prepare_frames(p)
    dom_ml = F["dom_ml"]
    dom_ml_s = side_rows(dom_ml, "yes")
    dom_ml_s["model_p"] = dom_ml_s["model_p_dom_win"].astype(float)
    fav_main_model = F["fav_main_model"]
    dom_sp = side_rows(fav_main_model, fav_main_model["dom_is_fav"].astype(bool))
    dom_sp["model_p"] = dom_sp["model_p_dom_cover"].astype(float)
    for fam, prefix, d, side in [
        ("model_calib", "model_calib_ml", dom_ml_s, "yes"),
        ("model_calib", "model_calib_spread", dom_sp, "mixed"),
    ]:
        for sport in SPORTS:
            sub = d if sport == "ALL" else d[d["sport"] == sport]
            yield {
                "family": fam, "variant_id": f"{prefix}_{sport}".lower(), "sport": sport,
                "band": "all", "side": side, "near_miss": False, "inverse_side": False,
                "d": sub, "mtype": "mixed", "phase": "main", "formal": True,
                "stat_name": "brier_skill_vs_market", "note": "Brier skill vs market mid; walk-forward model",
                "period": "full", "override": None,
            }


def build_menu_cells(p):
    """Menus for fixed-split and expanding walk-forward selectors (ALL-sport cells)."""
    F = prepare_frames(p)
    fav_ml, fav_main, near = F["fav_ml"], F["fav_main"], F["near"]
    menu = {}
    for side in ["yes", "no"]:
        d = side_rows(fav_ml, side)
        for bname, lo, hi in ML_BANDS:
            db = d if bname == "all" else d[(d["ask"] >= lo) & (d["ask"] < hi)]
            menu[f"fav_ml_{side}_{bname}"] = db
        d = side_rows(fav_main, side)
        for bname, lo, hi in MAIN_BANDS:
            db = d if bname == "all" else d[(d["ask"] >= lo) & (d["ask"] < hi)]
            menu[f"fav_spread_{side}_{bname}"] = db
        d = side_rows(near, side)
        for bname, lo, hi in NEAR_BANDS:
            db = d if bname == "all" else d[(d["ask"] >= lo) & (d["ask"] < hi)]
            menu[f"fav_near_{side}_{bname}"] = db
    dom_ml_s = side_rows(F["dom_ml"], "yes")
    dom_ml_s["model_p"] = dom_ml_s["model_p_dom_win"].astype(float)
    for bname, lo, hi in MODEL_ML_BANDS:
        menu[f"model_dom_ml_{bname}"] = dom_ml_s if bname == "all" else dom_ml_s[(dom_ml_s["ask"] >= lo) & (dom_ml_s["ask"] < hi)]
    fav_main_model = F["fav_main_model"]
    sp_mask = fav_main_model["dom_is_fav"].astype(bool)
    dom_sp = side_rows(fav_main_model, sp_mask)
    for bname, lo, hi in MODEL_SPR_BANDS:
        menu[f"model_dom_spread_{bname}"] = dom_sp if bname == "all" else dom_sp[(dom_sp["ask"] >= lo) & (dom_sp["ask"] < hi)]
    dom_sp_inv = side_rows(fav_main_model, ~sp_mask)
    for bname, lo, hi in MODEL_SPR_BANDS:
        menu[f"model_dom_spread_inv_{bname}"] = dom_sp_inv if bname == "all" else dom_sp_inv[(dom_sp_inv["ask"] >= lo) & (dom_sp_inv["ask"] < hi)]
    for tau in [0.02, 0.05, 0.08]:
        menu[f"model_edge_tau{tau:.2f}"] = dom_ml_s[(dom_ml_s["model_p"] - dom_ml_s["ask"]) >= tau]
    return menu


def fixed_selectors(p):
    menu = build_menu_cells(p)
    out = []
    for prefixes, vid in [
        (["fav_ml_yes_", "fav_ml_no_"], "wf_selector_fav_ml"),
        (["fav_spread_yes_", "fav_spread_no_"], "wf_selector_fav_spread"),
    ]:
        cands = []
        for name, d in menu.items():
            if not any(name.startswith(pr) for pr in prefixes):
                continue
            fit_d = d[d["sd"].astype(str) <= FIT_END]
            late_d = d[d["sd"].astype(str) >= TEST_START]
            if len(fit_d) < 25 or fit_d["profit"].sum() <= 0 or len(late_d) < 10:
                continue
            roi_fit = float(fit_d["profit"].sum() / fit_d["cost"].sum())
            cands.append((roi_fit, name, d))
        if not cands:
            out.append({
                "family": "walk_forward_selector", "variant_id": vid, "sport": "ALL", "band": "selected",
                "side": "mixed", "near_miss": False, "inverse_side": False,
                "d": side_rows(p.head(0), "yes"), "mtype": "mixed", "phase": "selector", "formal": True,
                "stat_name": "roi_post_fee",
                "note": "no fit-selected cell passed n>=25 & positive fit ROI", "period": "late", "override": None,
            })
            continue
        cands.sort(key=lambda x: x[0], reverse=True)
        roi_fit, name, d = cands[0]
        late_d = d[d["sd"].astype(str) >= TEST_START].copy()
        fit_d = d[d["sd"].astype(str) <= FIT_END]
        out.append({
            "family": "walk_forward_selector", "variant_id": vid, "sport": "ALL", "band": "selected",
            "side": "mixed", "near_miss": False, "inverse_side": False, "d": late_d,
            "mtype": "mixed", "phase": "selector", "formal": True, "stat_name": "roi_post_fee",
            "note": f"fit-selected cell={name}; fit_n={int(len(fit_d))}; fit_roi={roi_fit:.4f}; tested late>={TEST_START}",
            "period": "late",
            "override": {"roi_fit": roi_fit, "n_fit": int(len(fit_d)),
                         "hit_fit": float(fit_d["hit"].mean()) if len(fit_d) else np.nan},
        })
    return out


def expanding_selectors(p):
    """True date-by-date expanding walk-forward selector (strictly prior dates only)."""
    menu_all = build_menu_cells(p)
    menus = {
        "wf_expanding_market": [k for k in menu_all if k.startswith(("fav_ml_", "fav_spread_", "fav_near_"))],
        "wf_expanding_model": [k for k in menu_all if k.startswith(("model_dom_", "model_edge_"))],
    }
    dates = sorted(p["sd"].astype(str).unique())
    test_dates = dates[5:]  # first 5 ET dates are initial history only
    out = []
    for vid, keys in menus.items():
        chosen = []
        history = []
        for t in test_dates:
            best_name, best_roi = None, None
            for name in keys:
                d = menu_all[name]
                prior = d[d["sd"].astype(str) < t]
                if len(prior) < 25 or prior["sd"].nunique() < 3:
                    continue
                roi = float(prior["profit"].sum() / prior["cost"].sum())
                if not np.isfinite(roi) or roi <= 0:
                    continue
                if best_roi is None or roi > best_roi:
                    best_name, best_roi = name, roi
            if best_name is None:
                history.append([t, None, None, 0])
                continue
            cur = menu_all[best_name]
            cur = cur[cur["sd"].astype(str) == t]
            history.append([t, best_name, round(best_roi, 5), int(len(cur))])
            if len(cur):
                chosen.append(cur)
        if chosen:
            sel = pd.concat(chosen, ignore_index=True)
        else:
            sel = side_rows(p.head(0), "yes")
        out.append({
            "family": "walk_forward_selector", "variant_id": vid, "sport": "ALL", "band": "expanding",
            "side": "mixed", "near_miss": False, "inverse_side": False, "d": sel,
            "mtype": "mixed", "phase": "selector", "formal": True, "stat_name": "roi_post_fee",
            "note": f"date-by-date expanding selector (test dates >= {test_dates[0]}); prior dates only; menu={len(keys)} cells",
            "period": "expanding_oos", "override": None,
            "selection_log": history,
        })
    return out


def near_miss_diagnostic(p):
    """Post-game selected near-miss outcome diagnostic: formal=False, not tradable."""
    F = prepare_frames(p)
    fm = F["fav_main"].copy()
    fm["L"] = fm["fav_main_line"].astype(float)
    pro_scores, cbb_scores, _, _ = _score_lookups()
    c2a = json.loads(NCAAB_MAP_PATH.read_text())["code_to_abbr"]

    def get_score(r):
        if r.sport == "NCAAB":
            return cbb_scores.get((r.sd, frozenset([str(r.home_team), str(r.away_team)])))
        return pro_scores.get((r.sport, r.sd, frozenset([str(r.home_team), str(r.away_team)])))

    def fav_margin(r):
        sc = get_score(r)
        if sc is None:
            return np.nan
        hs, as_, ht = sc
        return (hs - as_) if str(r.fav_team_hist) == ht else (as_ - hs)

    fm["fav_margin"] = [fav_margin(r) for r in fm.itertuples(index=False)]
    fm = fm[fm["fav_margin"].notna()].copy()
    fm["near_miss_outcome"] = np.abs(np.abs(fm["fav_margin"] - fm["L"]) - 0.5) < 1e-6
    fm["miss_by_0.5"] = np.abs(fm["fav_margin"] - (fm["L"] - 0.5)) < 1e-6
    fm["cover_by_0.5"] = np.abs(fm["fav_margin"] - (fm["L"] + 0.5)) < 1e-6
    nm = fm[fm["near_miss_outcome"]].copy()
    miss = fm[fm["miss_by_0.5"]].copy()
    diag = {
        "n_graded_fav_main_with_margin": int(len(fm)),
        "n_near_miss_outcome": int(len(nm)),
        "frac_near_miss_outcome": float(len(nm) / len(fm)) if len(fm) else None,
        "n_miss_by_0.5": int(fm["miss_by_0.5"].sum()),
        "n_cover_by_0.5": int(fm["cover_by_0.5"].sum()),
        "near_miss_by_sport": {
            str(sp): {
                "n": int(len(g)),
                "near_miss": int(g["near_miss_outcome"].sum()),
                "frac": float(g["near_miss_outcome"].mean()) if len(g) else None,
            }
            for sp, g in fm.groupby("sport")
        },
        "note": "Near-miss outcome = final favorite margin lands exactly 0.5 from main spread line. Post-game selected; not tradable; excluded from multiplicity.",
    }
    rows = []
    if len(nm):
        yes_nm = side_rows(nm, "yes")
        no_miss = side_rows(miss, "no")
        diag["near_miss_yes_hit_rate"] = float(yes_nm["hit"].mean()) if len(yes_nm) else None
        diag["miss_by_05_inverse_no_hit_rate"] = float(no_miss["hit"].mean()) if len(no_miss) else None
        diag["miss_by_05_inverse_no_roi_post_fee"] = float(no_miss["profit"].sum() / no_miss["cost"].sum()) if len(no_miss) else None
        for sport in SPORTS:
            sub = miss if sport == "ALL" else miss[miss["sport"] == sport]
            if sport != "ALL" and len(sub) == 0:
                continue
            dn = side_rows(sub, "no")
            rows.append({
                "family": "near_miss_outcome_diagnostic",
                "variant_id": f"diag_nearmiss_inverse_{sport}".lower(),
                "sport": sport, "band": "all", "side": "no", "near_miss": True, "inverse_side": True,
                "d": dn, "mtype": "spread", "phase": "diagnostic", "formal": False,
                "stat_name": "roi_post_fee",
                "note": "POST-GAME SELECTED diagnostic only (fav margin = line - 0.5), not tradable, excluded from multiplicity",
                "period": "full", "override": None,
            })
    return rows, diag


# ---------------------------------------------------------------------------
# Ledger / stats assembly
# ---------------------------------------------------------------------------
def add_cell_row(cell):
    d = cell["d"]
    if cell["stat_name"] == "brier_skill_vs_market":
        if len(d) == 0:
            row = {
                "study_id": STUDY_ID, "phase": cell["phase"], "family": cell["family"],
                "variant_id": cell["variant_id"], "sport": cell["sport"], "period": cell["period"],
                "mtype": cell["mtype"], "band": cell["band"], "side": cell["side"],
                "near_miss": bool(cell["near_miss"]), "inverse_side": bool(cell["inverse_side"]),
                "n": 0, "n_dates": 0, "n_games": 0, "hit": np.nan, "mean_ask": np.nan,
                "mean_mid": np.nan, "roi": np.nan, "roi_fit": np.nan, "n_fit": 0, "hit_fit": np.nan,
                "roi_late": np.nan, "n_late": 0, "hit_late": np.nan, "ci_lo": np.nan, "ci_hi": np.nan,
                "ci_lo_game": np.nan, "ci_hi_game": np.nan, "t_date": np.nan, "p": np.nan,
                "p_game": np.nan, "q_bh": np.nan, "holm": np.nan, "formal": True,
                "certified_mechanical": False, "certified": False,
                "hit_lower_95": np.nan, "mean_breakeven_hit": np.nan, "binomial_guard_ok": False,
                "stat_name": cell["stat_name"], "stat": np.nan, "note": cell["note"],
            }
            return row
        y = d["hit"].to_numpy(float)
        pm = d["mid_side"].to_numpy(float)
        pmod = d["model_p"].to_numpy(float)
        bm = brier(pmod, y)
        bk = brier(pm, y)
        diff = (pm - y) ** 2 - (pmod - y) ** 2
        t, pval = cluster_t(diff, d["sd"].astype(str).to_numpy())
        stat = float(1.0 - bm / bk) if bk > 0 else np.nan
        row = {
            "study_id": STUDY_ID, "phase": cell["phase"], "family": cell["family"],
            "variant_id": cell["variant_id"], "sport": cell["sport"], "period": cell["period"],
            "mtype": cell["mtype"], "band": cell["band"], "side": cell["side"],
            "near_miss": bool(cell["near_miss"]), "inverse_side": bool(cell["inverse_side"]),
            "n": int(len(d)), "n_dates": int(d["sd"].nunique()), "n_games": int(d["game_key"].nunique()),
            "hit": float(y.mean()), "mean_ask": float(d["ask"].mean()), "mean_mid": float(pm.mean()),
            "roi": np.nan, "roi_fit": np.nan, "n_fit": 0, "hit_fit": np.nan,
            "roi_late": np.nan, "n_late": 0, "hit_late": np.nan, "ci_lo": np.nan, "ci_hi": np.nan,
            "ci_lo_game": np.nan, "ci_hi_game": np.nan, "t_date": t, "p": pval, "p_game": np.nan,
            "q_bh": np.nan, "holm": np.nan, "formal": True,
            "certified_mechanical": False, "certified": False,
            "hit_lower_95": np.nan, "mean_breakeven_hit": np.nan, "binomial_guard_ok": False,
            "stat_name": cell["stat_name"], "stat": stat,
            "note": f"Brier_skill={stat:.5f}; brier_model={bm:.5f}; brier_market={bk:.5f}; n={len(d)}",
        }
        return row
    s = summary_stats(d)
    sp = split_stats(d) if len(d) else {"roi_fit": np.nan, "n_fit": 0, "hit_fit": np.nan,
                                       "roi_late": np.nan, "n_late": 0, "hit_late": np.nan}
    if cell.get("override"):
        sp.update({k: v for k, v in cell["override"].items()})
    if len(d):
        hits = int(np.rint(d["hit"].sum()))
        hit_lower = float(stats.beta.ppf(0.05, hits, len(d) - hits + 1)) if hits > 0 else 0.0
        payout = float(d["contracts"].sum())
        breakeven = float(d["cost"].sum() / payout) if payout > 0 else np.nan
        guard_ok = bool(np.isfinite(breakeven) and hit_lower > breakeven)
    else:
        hit_lower = np.nan
        breakeven = np.nan
        guard_ok = False
    row = {
        "study_id": STUDY_ID, "phase": cell["phase"], "family": cell["family"],
        "variant_id": cell["variant_id"], "sport": cell["sport"], "period": cell["period"],
        "mtype": cell["mtype"], "band": cell["band"], "side": cell["side"],
        "near_miss": bool(cell["near_miss"]), "inverse_side": bool(cell["inverse_side"]),
        "n": s["n"], "n_dates": s["n_dates"], "n_games": s["n_games"],
        "hit": s["hit"], "mean_ask": s["mean_ask"], "mean_mid": s["mean_mid"],
        "roi": s["roi"], "roi_fit": sp["roi_fit"], "n_fit": sp["n_fit"], "hit_fit": sp["hit_fit"],
        "roi_late": sp["roi_late"], "n_late": sp["n_late"], "hit_late": sp["hit_late"],
        "ci_lo": s["ci_lo"], "ci_hi": s["ci_hi"],
        "ci_lo_game": s["ci_lo_game"], "ci_hi_game": s["ci_hi_game"],
        "t_date": s["t_date"], "p": s["p"], "p_game": s["p_game"],
        "q_bh": np.nan, "holm": np.nan, "formal": bool(cell["formal"]),
        "certified_mechanical": False, "certified": False,
        "hit_lower_95": hit_lower, "mean_breakeven_hit": breakeven, "binomial_guard_ok": guard_ok,
        "stat_name": cell["stat_name"], "stat": s["roi"], "note": cell["note"],
    }
    return row


def calibrations(p):
    F = prepare_frames(p)
    fav_ml, fav_main, near = F["fav_ml"], F["fav_main"], F["near"]
    dom_ml = F["dom_ml"]
    dom_ml_s = side_rows(dom_ml, "yes")
    dom_ml_s["model_p"] = dom_ml_s["model_p_dom_win"].astype(float)
    fav_main_model = F["fav_main_model"]
    dom_sp = side_rows(fav_main_model, fav_main_model["dom_is_fav"].astype(bool))
    dom_sp["model_p"] = dom_sp["model_p_dom_cover"].astype(float)

    CAL = []

    def add_cal(tag, variant, subset, bands, pcol, sports=SPORTS):
        for sport in sports:
            ds = subset if sport == "ALL" else subset[subset["sport"] == sport]
            for bname, lo, hi in bands:
                db = ds if bname == "all" else ds[(ds["ask"] >= lo) & (ds["ask"] < hi)]
                for period, sub in [("full", db), ("test", db[db["sd"].astype(str) >= TEST_START])]:
                    if len(sub) < 10:
                        continue
                    st = calib_stats(sub[pcol].to_numpy(float), sub["hit"].to_numpy(float),
                                     sub["ask"].to_numpy(float))
                    if not st:
                        continue
                    CAL.append({"study_id": STUDY_ID, "tag": tag, "variant": variant,
                                "sport": sport, "band": bname, "period": period, **st})

    add_cal("market_ml_fav", "fav_ml_yes", side_rows(fav_ml, "yes"), ML_BANDS, "mid_side")
    add_cal("market_spread_fav", "fav_spread_main_yes", side_rows(fav_main, "yes"), MAIN_BANDS, "mid_side")
    add_cal("market_near_fav", "fav_spread_near_yes", side_rows(near, "yes"), NEAR_BANDS, "mid_side")
    add_cal("model_ml", "model_dom_ml_yes", dom_ml_s, MODEL_ML_BANDS, "model_p")
    add_cal("model_spread", "model_dom_spread", dom_sp, MODEL_SPR_BANDS, "model_p")

    # detailed model calibration on ALL and test
    model_cal = {}
    for sport in SPORTS:
        ds = dom_ml_s if sport == "ALL" else dom_ml_s[dom_ml_s["sport"] == sport]
        model_cal[sport] = {}
        for tag, sub in [("full", ds), ("test", ds[ds["sd"].astype(str) >= TEST_START])]:
            if len(sub) == 0:
                continue
            model_cal[sport][tag] = {
                "model": calib_stats(sub["model_p"], sub["hit"]),
                "market_mid": calib_stats(sub["mid_side"], sub["hit"], sub["ask"]),
                "brier_skill": float(1.0 - brier(sub["model_p"], sub["hit"]) / brier(sub["mid_side"], sub["hit"]))
                if brier(sub["mid_side"], sub["hit"]) > 0 else None,
            }
    # model spread calibration detail
    model_cal_spread = {}
    for sport in SPORTS:
        ds = dom_sp if sport == "ALL" else dom_sp[dom_sp["sport"] == sport]
        model_cal_spread[sport] = {}
        for tag, sub in [("full", ds), ("test", ds[ds["sd"].astype(str) >= TEST_START])]:
            if len(sub) == 0:
                continue
            model_cal_spread[sport][tag] = {
                "model": calib_stats(sub["model_p"], sub["hit"]),
                "market_mid": calib_stats(sub["mid_side"], sub["hit"], sub["ask"]),
                "brier_skill": float(1.0 - brier(sub["model_p"], sub["hit"]) / brier(sub["mid_side"], sub["hit"]))
                if brier(sub["mid_side"], sub["hit"]) > 0 else None,
            }
    return pd.DataFrame(CAL), model_cal, model_cal_spread


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    out_q = np.full(n, np.nan)
    out_h = np.full(n, np.nan)
    if n == 0:
        return out_q, out_h
    order = np.argsort(p)
    ranked = p[order]
    q_sorted = ranked * n / np.arange(1, n + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    holm_sorted = np.maximum.accumulate(np.clip((n - np.arange(1, n + 1) + 1) * ranked, 0.0, 1.0))
    out_q[order] = q_sorted
    out_h[order] = holm_sorted
    return out_q, out_h


def main():
    t0 = time.time()
    (WORK / "evals").mkdir(parents=True, exist_ok=True)

    p, games, panel_raw, entry = load_merged()
    entry_panel = pd.read_parquet(EP_PATH)
    lev = leakage_checks(p, games, panel_raw, entry_panel)
    (WORK / "leakage_check.json").write_text(json.dumps(lev, indent=2, default=str) + "\n")

    # Build and evaluate all formal cells + diagnostic
    LEDGER = []
    for cell in iter_cells(p):
        LEDGER.append(add_cell_row(cell))
    for cell in iter_brier_cells(p):
        LEDGER.append(add_cell_row(cell))
    for cell in fixed_selectors(p):
        LEDGER.append(add_cell_row(cell))
    sel_cells = expanding_selectors(p)
    selection_logs = {}
    for cell in sel_cells:
        selection_logs[cell["variant_id"]] = cell.pop("selection_log", None)
        LEDGER.append(add_cell_row(cell))
    diag_rows, diag = near_miss_diagnostic(p)
    for cell in diag_rows:
        LEDGER.append(add_cell_row(cell))

    led = pd.DataFrame(LEDGER)
    # multiple testing: global BH + Holm over formal rows with finite p
    formal_mask = led["formal"].astype(bool) & led["p"].notna()
    pvals = led.loc[formal_mask, "p"].astype(float).to_numpy()
    q_bh, holm = bh_holm(pvals)
    idx = led.index[formal_mask].to_numpy()
    led.loc[idx, "q_bh"] = q_bh
    led.loc[idx, "holm"] = holm

    # certification gate (predeclared mechanical gate + statistical validity guard)
    mech = (
        led["formal"].astype(bool) & (led["stat_name"] == "roi_post_fee") &
        (led["n"] >= 50) & (led["n_dates"] >= 5) & (led["n_late"] >= 20) &
        (led["roi"] > 0) & (led["roi_late"] > 0) &
        (led["q_bh"] <= 0.05) & (led["holm"] <= 0.05)
    ).fillna(False).astype(bool)
    led["certified_mechanical"] = mech
    # Binomial guard: one-sided 95% Clopper-Pearson lower bound on hit rate must beat
    # cost-weighted break-even hit rate; prevents zero-loss tiny samples from certifying
    # on a degenerate date-cluster t statistic.
    guard = led["binomial_guard_ok"].fillna(False).astype(bool)
    led["certified"] = (mech & guard).astype(bool)

    # summary tables
    out_root = RUN
    led.to_csv(out_root / f"{STUDY_ID}_multiple_testing_ledger.csv", index=False)
    fam = (led[led["formal"].astype(bool)].groupby("family")
           .agg(n_cells=("variant_id", "count"), n_nonempty=("n", lambda s: int((s > 0).sum())),
                total_rows=("n", "sum"), best_roi=("roi", "max"), best_p=("p", "min"),
                n_certified=("certified", "sum"), n_certified_mechanical=("certified_mechanical", "sum"),
                min_q=("q_bh", "min")).reset_index())
    fam["best_roi"] = fam["best_roi"].round(5)
    fam["best_p"] = fam["best_p"].round(5)
    fam["min_q"] = fam["min_q"].round(5)
    fam = fam.sort_values("min_q")
    fam.to_csv(out_root / f"{STUDY_ID}_variant_summary.csv", index=False)

    cal_df, model_cal, model_cal_spread = calibrations(p)
    cal_df.to_csv(WORK / "calibration.csv", index=False)

    top = led[led["formal"].astype(bool) & led["roi"].notna()].copy()
    top_pos_full = top[top["roi"] > 0].sort_values("p").head(20)
    top_pos_both = top[(top["roi"] > 0) & (top["roi_late"] > 0)].sort_values("p").head(20)
    fragile = led[led["certified_mechanical"] & (~led["certified"])].copy()

    # key ALL-sport all-band/selection table for report
    key_families = ["fav_ml", "fav_spread_main", "fav_spread_near", "fav_spread_near1",
                    "fav_spread_near2", "model_dom_ml", "model_dom_spread", "model_edge_ml",
                    "model_mismatch", "form_dom_ml", "form_dom_spread", "rest_dom_ml",
                    "prior_nearmiss", "walk_forward_selector"]
    key = led[led["formal"].astype(bool) & (led["sport"] == "ALL") &
              (led["family"].isin(key_families))].copy()
    key["is_primary_cell"] = (
        ((key["band"].astype(str) == "all") | (key["band"].astype(str).str.startswith("edge>=")) |
         (key["band"].astype(str).isin(["selected", "expanding"])) |
         (key["band"].astype(str).str.startswith("pdom>=")) | (key["band"].astype(str).str.startswith("abs_pred_margin")) |
         (key["band"].astype(str).str.startswith("strength:")))
    )
    key_main = key[key["is_primary_cell"]].copy()
    key_main = key_main.sort_values("p")

    # include key per-sport ALL-band rows for sensitivity summary
    sens = led[led["formal"].astype(bool) & (led["band"].astype(str) == "all") &
               (led["sport"] != "ALL") & (led["family"].isin(key_families))].copy()
    sens.to_csv(WORK / "per_sport_summary.csv", index=False)

    primary_vid = "model_dom_ml_yes_all_all"
    primary_rows = led[led["variant_id"] == primary_vid]
    prim = primary_rows.iloc[0].to_dict() if len(primary_rows) else {}

    summary = {
        "study_id": STUDY_ID,
        "family": "matchup_dominant_side",
        "focus_sport": "ALL",
        "generated_utc": pd.Timestamp.now("UTC").isoformat(),
        "verdict": "NO_DEPLOYABLE_EDGE" if int(led["certified"].sum()) == 0 else "CHECK_CERTIFIED",
        "n_certified": int(led["certified"].sum()),
        "n_certified_mechanical": int(led["certified_mechanical"].sum()),
        "n_fragile_candidates_failing_binomial_guard": int(len(fragile)),
        "certification_rule": "mechanical gate: formal ROI cell, n>=50, dates>=5, n_late>=20, roi>0, roi_late>0, global BH q<=0.05, Holm<=0.05; plus binomial guard: one-sided 95% Clopper-Pearson hit-rate lower bound > cost-weighted break-even hit rate",
        "cost_model": "real Kalshi yes/no entry ask; taker fee ceil(0.07*C*P*(1-P)*100)/100; flat-$1 stake; ROI = sum(profit)/sum(cost)",
        "split": {"fit_end": FIT_END, "test_start": TEST_START, "full": "2026-12-03..2026-12-26"},
        "p_value_method": "ET date-cluster robust t on per-row post-fee ROI; CI = date-cluster and game-cluster bootstrap 95% (B=1000); p_game also computed",
        "multiple_testing": {
            "n_formal_cells": int(led["formal"].astype(bool).sum()),
            "n_formal_with_p": int(len(pvals)),
            "n_all_ledger_rows": int(len(led)),
            "n_diagnostic_rows": int((led["phase"] == "diagnostic").sum()),
            "n_certified": int(led["certified"].sum()),
            "n_certified_mechanical": int(led["certified_mechanical"].sum()),
            "n_fragile_candidates": int(len(fragile)),
            "bh_threshold_min_p": float(0.05 / len(pvals)) if len(pvals) else None,
            "n_p_le_0.05_nominal": int((led.loc[led["formal"].astype(bool), "p"] <= 0.05).sum()) if len(pvals) else 0,
            "n_q_bh_le_0.05": int((led.loc[led["formal"].astype(bool), "q_bh"] <= 0.05).sum()) if len(pvals) else 0,
            "n_holm_le_0.05": int((led.loc[led["formal"].astype(bool), "holm"] <= 0.05).sum()) if len(pvals) else 0,
            "min_q_bh": float(np.nanmin(led["q_bh"].astype(float))) if len(pvals) else None,
            "min_holm": float(np.nanmin(led["holm"].astype(float))) if len(pvals) else None,
            "n_distinct_variant_ids": int(led["variant_id"].nunique()),
            "n_distinct_families": int(led["family"].nunique()),
            "promotion_bar": "ROI>0 AND roi_late>0 AND n>=50 AND dates>=5 AND n_late>=20 AND global BH q<=0.05 AND Holm<=0.05 AND binomial hit-rate lower-bound guard",
        },
        "primary": {
            "variant_id": primary_vid,
            "rule": "walk-forward Ridge model-dominant team ML YES (all sports, all asks, real taker ask)",
            **{k: (None if (isinstance(v, float) and not np.isfinite(v)) else v)
               for k, v in prim.items() if k in ["n", "n_dates", "n_games", "hit", "mean_ask", "mean_mid",
                                                 "roi", "roi_fit", "n_fit", "hit_fit", "roi_late", "n_late",
                                                 "hit_late", "ci_lo", "ci_hi", "ci_lo_game", "ci_hi_game",
                                                 "t_date", "p", "p_game", "q_bh", "holm", "side", "family", "note"]}
        },
        "fragile_candidate_cells_failing_binomial_guard": fragile[["variant_id", "family", "sport", "band", "n", "n_dates", "n_late", "hit", "mean_ask", "roi", "roi_late", "hit_lower_95", "mean_breakeven_hit", "p", "q_bh", "holm", "certified_mechanical", "certified", "note"]].to_dict(orient="records"),
        "near_miss_outcome_diagnostic": diag,
        "model_calibration": model_cal,
        "model_calibration_spread": model_cal_spread,
        "walkforward_expanding_selection_log": selection_logs,
        "family_summary": fam.to_dict(orient="records"),
        "key_all_sport_cells": key_main[["variant_id", "family", "side", "band", "n", "n_dates", "n_games",
                                         "hit", "mean_ask", "roi", "roi_fit", "n_fit", "roi_late", "n_late",
                                         "ci_lo", "ci_hi", "t_date", "p", "q_bh", "holm", "near_miss",
                                         "inverse_side", "hit_lower_95", "mean_breakeven_hit",
                                         "binomial_guard_ok", "certified_mechanical", "certified",
                                         "note"]].to_dict(orient="records"),
        "top_positive_full_roi": top_pos_full[["family", "variant_id", "sport", "band", "side", "n", "n_dates",
                                               "hit", "mean_ask", "roi", "roi_fit", "n_fit", "roi_late",
                                               "n_late", "p", "q_bh", "holm", "certified"]].to_dict(orient="records"),
        "top_positive_full_and_late_roi": top_pos_both[["family", "variant_id", "sport", "band", "side", "n",
                                                        "n_dates", "hit", "mean_ask", "roi", "roi_fit", "n_fit",
                                                        "roi_late", "n_late", "p", "q_bh", "holm",
                                                        "certified"]].to_dict(orient="records"),
        "leakage_checks": lev,
        "coverage_audit_path": str((WORK / "coverage_audit.json").relative_to(ROOT)),
        "leakage_check_path": str((WORK / "leakage_check.json").relative_to(ROOT)),
        "calibration_path": str((WORK / "calibration.csv").relative_to(ROOT)),
        "per_sport_summary_path": str((WORK / "per_sport_summary.csv").relative_to(ROOT)),
        "formula": "real ask taker fee; no synthetic asks; no maker claim; no SQLite opened; all dates <= 2026-12-26",
        "elapsed_s": round(time.time() - t0, 1),
    }
    (out_root / f"{STUDY_ID}_results.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    print("analysis done", round(time.time() - t0, 1), "s",
          "formal_cells=", summary["multiple_testing"]["n_formal_cells"],
          "with_p=", summary["multiple_testing"]["n_formal_with_p"],
          "certified_mechanical=", summary["n_certified_mechanical"],
          "certified=", summary["n_certified"],
          "fragile=", summary["n_fragile_candidates_failing_binomial_guard"],
          "verdict=", summary["verdict"])
    print("primary", primary_vid, "n=", prim.get("n"), "hit=", prim.get("hit"), "ask=", prim.get("mean_ask"),
          "roi=", prim.get("roi"), "roi_late=", prim.get("roi_late"), "p=", prim.get("p"), "q=", prim.get("q_bh"))
    print("top key cells (ALL):")
    print(key_main[["variant_id", "side", "n", "hit", "mean_ask", "roi", "roi_late", "p", "q_bh", "holm", "binomial_guard_ok", "certified_mechanical", "certified"]].head(60).to_string(index=False))


if __name__ == "__main__":
    main()
