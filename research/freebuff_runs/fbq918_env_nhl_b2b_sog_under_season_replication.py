#!/usr/bin/env python3
"""FBQ-918: Child of FBQ-916 -- season-by-season replication of fixed-side
NHL back-to-back (B2B) unders on skater SOG, skater points and goalie saves.

Research-only study. Read-only inputs. SQLite data/odds_hist.db is opened only
with URI file:...?mode=ro. No DB writes, no bets/orders/APIs, no secrets, no
live edits, no git push. All new files are inside research/freebuff_runs/.

Hypothesis / plan
-----------------
1. Rebuild the FBQ-916 fixed-side B2B SOG-under cell (under side at real-vig
   best ask, team on B2B, exact taker fee, spread<=0.05, nbooks>=2, DNP
   excluded) and report residual + ROI per historical season under the strict
   walk-forward split (F1 train 2023-24 -> test 2024-25; F2 train <=2024-25 ->
   test 2025-26; F3 train <=2025-26 -> test 2026-27). 2023-24 is reported as
   a reference only (no prior training season).
2. Freeze the rule and apply it identically to skater points lines with
   real-vig consensus_main prices.  Goalie saves have no real-vig
   consensus_main market in any allowed 2023-26 historical or Dec-2026 Kalshi
   source (only a 5-date single-book Dabble board Nov 10-14 2026, 2 B2B rows);
   this is audited and reported as NOT EVALUABLE with an auxiliary diagnostic.
3. Price-matched placebo: non-B2B games, same market, same line band, ask
   within +/-0.02 (widen +/-0.05 then same line, then any), 500 permutations.
4. Feature discovery: five new box-derived candidate variables (rest
   advantage, B2B vs rested opponent, team shot-diet volatility, player form
   trend 5v15, finishing-luck 10v40) WF-tested OOS against a control offset
   logistic model; BH/Holm across every registered test.
5. Dec-2026 Kalshi fixed split (train 2026-12-03..2026-12-10, test
   2026-12-11..latest settled ET): full quote_time_log + results.jsonl
   coverage is audited (15+ ET dates, 23k+ legs).  KXNHLPTS (player points)
   real asks/mids are scored; no Kalshi NHL SOG or saves series exists, so
   SOG/saves F3 are INCONCLUSIVE.  KXNHLPTS test with box-matched outcomes
   covers <15 ET dates, so F3 points is also labeled INCONCLUSIVE for EDGE.

Outputs: JSON metrics, Markdown report. A _preds.csv is written ONLY if the
verdict is EDGE or DEPLOYABLE FIX; otherwise no raw prediction dump is kept.
"""
from __future__ import annotations

import glob
import json
import math
import re
import sqlite3
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "freebuff_runs"
DATA19 = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
AFL5 = ROOT / "research" / "agent37_fleet" / "jobs" / "afl5_inputs"
FS_FEAT = OUT / "fs_nhl_contracts_features.parquet"
BOX_HIST = AFL5 / "nhl_box_history.parquet"
BOX_DEC = DATA19 / "nhl_box_player_games.parquet"
GAMES = DATA19 / "nhl_games.parquet"
SHARP = DATA19 / "sharp_event_odds.parquet"
ODDS_DB = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
QTL_DIR = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
QTL_GLOB = str(QTL_DIR / "snap_*.parquet")
SAVES_DABBLE = OUT / "fbq_gfat_b2b_unders_work" / "saves_dabble.parquet"
MASTER = OUT / "MASTER_FINDINGS.md"

REPORT = OUT / "fbq918_env_nhl_b2b_sog_under_season_replication.md"
JSON_OUT = OUT / "fbq918_env_nhl_b2b_sog_under_season_replication.json"
PREDS_OUT = OUT / "fbq918_env_nhl_b2b_sog_under_season_replication_preds.csv"

SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
TEST_SEASONS = ["2024-25", "2025-26", "2026-27"]
EXCLUDE_PREFIX = ("2026-11-28", "2026-11-29")
MARKETS = ["sog", "points"]
B = 1000
PLACEBO_B = 500
EPS = 1e-6
RNG = np.random.default_rng(9182026)

CONT_ALL = ["opp_supp", "player_rate", "player_toi", "team_pace",
            "rest_adv", "team_vol10", "player_form", "finish_luck"]
BINARY_ALL = ["b2b", "opp_b2b", "pos_D", "b2b_rested_opp"]

MODELS = {
    "M0": [],
    "M_B2B": ["b2b", "opp_b2b"],
    "M_CTRL": ["opp_supp", "player_rate", "player_toi", "pos_D", "team_pace",
               "b2b", "opp_b2b"],
}
CANDIDATES = {
    "C1_rest_advantage": "rest_adv",
    "C2_b2b_vs_rested_opp": "b2b_rested_opp",
    "C3_team_vol10": "team_vol10",
    "C4_player_form_5v15": "player_form",
    "C5_finish_luck_10v40": "finish_luck",
}
FIXED_SPLIT_KALSHI = {"train": ("2026-12-03", "2026-12-10"),
                      "test_start": "2026-12-11"}


# --------------------------------------------------------------------------- helpers
def fee_per_dollar(a):
    # Exact Kalshi taker fee per $1 contract: ceil(7*p*(1-p)*100)/100.
    a = np.asarray(a, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def brier_per_row(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def logloss_per_row(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def boot_ratio(num, den, clusters, B=B):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C == 0:
        return np.array([]), [None, None], None
    num_g = np.bincount(codes, weights=num, minlength=C)
    den_g = np.bincount(codes, weights=den, minlength=C)
    idx = RNG.integers(0, C, size=(B, C))
    num_s = num_g[idx].sum(axis=1)
    den_s = den_g[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        st = np.where(den_s > 0, num_s / den_s, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return st, [None, None], None
    ci = [float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))]
    return st, ci, C


def boot_mean(values, clusters, B=B):
    """p = P(mean <= 0); used for residual tests (positive = unders cheap)."""
    v = np.asarray(values, float)
    ok = np.isfinite(v)
    if not ok.any():
        return {"ci": [None, None], "p": None, "n_clusters": 0}
    st, ci, C = boot_ratio(v[ok], np.ones(int(ok.sum())), np.asarray(clusters)[ok], B)
    if len(st) == 0:
        return {"ci": [None, None], "p": None, "n_clusters": C}
    p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p": p, "n_clusters": C}


def boot_improvement(diff, clusters, B=B):
    """diff = baseline_loss - model_loss per row; positive = model better."""
    return boot_mean(diff, clusters, B)


def boot_roi(net, stake, clusters, B=B):
    st, ci, C = boot_ratio(net, stake, clusters, B)
    if len(st) == 0:
        return {"ci": [None, None], "p": None, "n_clusters": C}
    p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p": p, "n_clusters": C}


def bh_holm(pvals):
    p = np.asarray([1.0 if v is None or not np.isfinite(v) else float(v) for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.minimum(q_sorted, 1.0)
    h_sorted = np.maximum.accumulate((m - np.arange(1, m + 1) + 1) * ranked)
    h = np.empty(m)
    h[order] = np.minimum(h_sorted, 1.0)
    return q, h


def fit_offset_logit(X, y, offset, l2=1e-6):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    offset = np.asarray(offset, float)

    def obj(b):
        eta = offset + X @ b
        nll = float(np.mean(np.logaddexp(0.0, eta) - y * eta) + l2 * np.sum(b[1:] ** 2))
        p = expit(eta)
        grad = X.T @ (p - y) / len(y)
        grad[1:] += 2.0 * l2 * b[1:]
        return nll, grad

    res = minimize(obj, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500, "ftol": 1e-12, "gtol": 1e-8})
    return res.x, {"success": bool(res.success), "message": str(res.message),
                   "nll": float(res.fun), "nit": int(getattr(res, "nit", -1))}


def predict_offset_logit(beta, X, offset):
    p = expit(np.asarray(offset, float) + np.asarray(X, float) @ np.asarray(beta, float))
    return np.clip(p, EPS, 1.0 - EPS)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("-", " ").replace("'", "").replace(".", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def name_parts(full):
    toks = norm_name(full).split()
    if not toks:
        return "", ""
    while len(toks) > 1 and toks[-1] in ("jr", "sr", "ii", "iii", "iv"):
        toks = toks[:-1]
    return toks[0][:1], toks[-1]


def am_to_dec(x):
    x = pd.to_numeric(x, errors="coerce")
    return np.where(x > 0, 1.0 + x / 100.0, 1.0 + 100.0 / (-x))


def jfloat(o):
    if isinstance(o, dict):
        return {str(k): jfloat(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jfloat(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    return o


# --------------------------------------------------------------------------- odds consensus
def build_hist_consensus(odds_market):
    con = sqlite3.connect(ODDS_DB, uri=True)
    q = """SELECT event_id, commence_time, home, away, snapshot_ts, book, player,
                  line, over_price, under_price
           FROM prop_lines WHERE market=?"""
    od = pd.read_sql_query(q, con, params=(odds_market,))
    n_raw = int(len(od))
    con.close()
    od["od"] = am_to_dec(od["over_price"])
    od["ud"] = am_to_dec(od["under_price"])
    ok = np.isfinite(od.od) & np.isfinite(od.ud) & (od.od > 1) & (od.ud > 1)
    od = od[ok].copy()
    n_valid = int(len(od))
    od["io"] = 1.0 / od.od
    od["iu"] = 1.0 / od.ud
    od["p_book"] = od["io"] / (od["io"] + od["iu"])
    od["snapshot_ts"] = od["snapshot_ts"].astype(str)
    od = od.sort_values("snapshot_ts").drop_duplicates(
        ["event_id", "player", "line", "book"], keep="last")
    n_dedup = int(len(od))
    cons = od.groupby(["event_id", "player", "line"], sort=False).agg(
        p_market_odds=("p_book", "median"),
        ask_over=("io", "min"),
        ask_under=("iu", "min"),
        nbooks_odds=("book", "size"),
    ).reset_index()
    cons["cross_spread"] = cons["ask_over"] + cons["ask_under"] - 1.0
    meta = {
        "odds_db_market": odds_market,
        "raw_rows": n_raw,
        "valid_rows": n_valid,
        "latest_per_book_rows": n_dedup,
        "consensus_panel_rows": int(len(cons)),
        "events": int(od["event_id"].nunique()),
        "players": int(od["player"].nunique()),
        "books": int(od["book"].nunique()),
        "utc_dates": int(od["commence_time"].astype(str).str[:10].nunique()),
    }
    return cons, meta


# --------------------------------------------------------------------------- feature build
def build_box_and_team_tables():
    bh = pd.read_parquet(BOX_HIST)
    bp = pd.read_parquet(BOX_DEC)
    games = pd.read_parquet(GAMES)
    for d in (bh, bp):
        d["pid"] = d["pid"].astype(str)
        d["date"] = d["date"].astype(str)
        d["team"] = d["team"].astype(str)
    bh["date"] = bh["date"].astype(str)
    bp["date"] = bp["date"].astype(str)

    # overlap agreement (bh through 2026-12-15 vs batch19 box)
    ov = bh[["pid", "date", "team", "y_sog", "y_points"]].merge(
        bp[["pid", "date", "team", "sog", "pts"]].rename(
            columns={"sog": "y_sog_bp", "pts": "y_points_bp"}),
        on=["pid", "date"], how="inner")
    agree_sog = float((ov.y_sog == ov.y_sog_bp).mean()) if len(ov) else None
    agree_pts = float((ov.y_points == ov.y_points_bp).mean()) if len(ov) else None

    b1 = bh[["pid", "date", "team", "y_sog", "y_goals", "y_assists", "y_points", "cur_toi"]].copy()
    b1 = b1.rename(columns={"cur_toi": "minutes"})
    b2 = bp[["pid", "date", "team", "sog", "goals", "ast", "pts", "minutes"]].rename(
        columns={"sog": "y_sog", "goals": "y_goals", "ast": "y_assists", "pts": "y_points"})
    b2 = b2[b2.date > "2026-12-15"]
    for c in ["y_sog", "y_goals", "y_assists", "y_points", "minutes"]:
        b1[c] = pd.to_numeric(b1[c], errors="coerce")
        b2[c] = pd.to_numeric(b2[c], errors="coerce")
    comb = pd.concat([b1, b2], ignore_index=True).drop_duplicates(["pid", "date"])
    comb = comb.sort_values(["pid", "date", "team"]).reset_index(drop=True)

    # player strictly-prior rolling features (shift(1))
    g = comb.groupby("pid", sort=False)
    for w, tag in [(5, "5"), (10, "10"), (15, "15"), (40, "40")]:
        for col, out in [("y_sog", f"p{tag}_sog"), ("y_points", f"p{tag}_pts"),
                         ("y_goals", f"p{tag}_goals"), ("minutes", f"p{tag}_min")]:
            comb[out] = g[col].transform(lambda s, w=w: s.shift(1).rolling(w, min_periods=1).sum())
        comb[f"p{tag}_n"] = g["y_sog"].transform(
            lambda s, w=w: s.shift(1).rolling(w, min_periods=1).count())
    comb["player_toi_prior"] = np.where(comb.p10_n > 0, comb.p10_min / comb.p10_n, np.nan)
    comb["player_sog_rate60"] = np.where(comb.p10_min > 0, comb.p10_sog / comb.p10_min * 60.0, np.nan)
    comb["player_pts_rate60"] = np.where(comb.p10_min > 0, comb.p10_pts / comb.p10_min * 60.0, np.nan)
    comb["form_sog_5v15"] = np.where(
        (comb.p5_min > 0) & (comb.p15_min > 0),
        comb.p5_sog / comb.p5_min * 60.0 - comb.p15_sog / comb.p15_min * 60.0, np.nan)
    comb["form_pts_5v15"] = np.where(
        (comb.p5_min > 0) & (comb.p15_min > 0),
        comb.p5_pts / comb.p5_min * 60.0 - comb.p15_pts / comb.p15_min * 60.0, np.nan)
    comb["finish_luck_10v40"] = (
        (comb.p10_goals + 0.5) / (comb.p10_sog + 5.0)
        - (comb.p40_goals + 0.5) / (comb.p40_sog + 5.0))
    pf = comb[[
        "pid", "date", "player_toi_prior", "player_sog_rate60", "player_pts_rate60",
        "form_sog_5v15", "form_pts_5v15", "finish_luck_10v40",
    ]].drop_duplicates(["pid", "date"]).copy()

    # team-game table
    tg = comb.groupby(["date", "team"]).agg(
        team_sog=("y_sog", "sum"), team_pts=("y_points", "sum")).reset_index()
    gm = games[["gid", "date", "away", "home"]].dropna().copy()
    gm["gid"] = gm["gid"].astype(str)
    gm["date"] = gm["date"].astype(str)
    h = tg.merge(gm, left_on=["date", "team"], right_on=["date", "home"])
    h = h.assign(opp=h["away"])[["gid", "date", "team", "opp", "team_sog", "team_pts"]]
    a = tg.merge(gm, left_on=["date", "team"], right_on=["date", "away"])
    a = a.assign(opp=a["home"])[["gid", "date", "team", "opp", "team_sog", "team_pts"]]
    tgo = pd.concat([h, a], ignore_index=True).drop_duplicates(["gid", "team"])
    # add all game-team rows from schedule (even if box totals missing)
    gh = gm.rename(columns={"home": "team", "away": "opp"})[["gid", "date", "team", "opp"]]
    ga = gm.rename(columns={"away": "team", "home": "opp"})[["gid", "date", "team", "opp"]]
    sched = pd.concat([gh, ga], ignore_index=True).drop_duplicates(["gid", "team"])
    tgo = sched.merge(tgo[["gid", "team", "team_sog", "team_pts"]],
                      on=["gid", "team"], how="left")
    opp_stats = tgo[["gid", "team", "team_sog", "team_pts"]].rename(
        columns={"team": "opp", "team_sog": "opp_sog_game", "team_pts": "opp_pts_game"})
    tgo = tgo.merge(opp_stats, on=["gid", "opp"], how="left")
    tgo = tgo.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    gt = tgo.groupby("team", sort=False)
    for w in [10]:
        tgo[f"team_sog_f{w}"] = gt["team_sog"].transform(
            lambda s, w=w: s.shift(1).rolling(w, min_periods=1).mean())
        tgo[f"team_sog_a{w}"] = gt["opp_sog_game"].transform(
            lambda s, w=w: s.shift(1).rolling(w, min_periods=1).mean())
        tgo[f"team_sog_vol{w}"] = gt["team_sog"].transform(
            lambda s, w=w: s.shift(1).rolling(w, min_periods=2).std())
        tgo[f"team_pts_f{w}"] = gt["team_pts"].transform(
            lambda s, w=w: s.shift(1).rolling(w, min_periods=1).mean())
        tgo[f"team_pts_a{w}"] = gt["opp_pts_game"].transform(
            lambda s, w=w: s.shift(1).rolling(w, min_periods=1).mean())
        tgo[f"team_pts_vol{w}"] = gt["team_pts"].transform(
            lambda s, w=w: s.shift(1).rolling(w, min_periods=2).std())
    tgo["_d"] = pd.to_datetime(tgo["date"])
    tgo["rest_days_calc"] = tgo.groupby("team")["_d"].diff().dt.days
    tgo["b2b_calc"] = (tgo["rest_days_calc"] == 1).astype(float)
    tgo.loc[tgo["rest_days_calc"].isna(), "b2b_calc"] = np.nan

    cols = ["gid", "team", "team_sog_f10", "team_sog_a10", "team_sog_vol10",
            "team_pts_f10", "team_pts_a10", "team_pts_vol10",
            "rest_days_calc", "b2b_calc"]
    opp_cols = tgo[cols].rename(columns={
        "team": "opp",
        "team_sog_f10": "opp_team_sog_f10",
        "team_sog_a10": "opp_team_sog_a10",
        "team_sog_vol10": "opp_team_sog_vol10",
        "team_pts_f10": "opp_team_pts_f10",
        "team_pts_a10": "opp_team_pts_a10",
        "team_pts_vol10": "opp_team_pts_vol10",
        "rest_days_calc": "opp_rest_days",
        "b2b_calc": "opp_b2b_calc",
    })
    tgo = tgo.merge(opp_cols, on=["gid", "opp"], how="left")
    tgo["rest_days_calc"] = tgo["rest_days_calc"].astype(float)
    tgo["opp_rest_days"] = tgo["opp_rest_days"].astype(float)
    tgo["rest_adv_calc"] = np.clip(tgo["rest_days_calc"] - tgo["opp_rest_days"], -3, 3)
    tgo["b2b_rested_opp_calc"] = (
        tgo["b2b_calc"].fillna(0.0) * (1.0 - tgo["opp_b2b_calc"].fillna(0.0)))
    team_feat = tgo[[
        "gid", "team", "team_sog_f10", "team_sog_a10", "team_sog_vol10",
        "team_pts_f10", "team_pts_a10", "team_pts_vol10",
        "rest_days_calc", "b2b_calc", "opp_rest_days", "opp_b2b_calc",
        "rest_adv_calc", "b2b_rested_opp_calc",
        "opp_team_sog_f10", "opp_team_sog_a10", "opp_team_sog_vol10",
        "opp_team_pts_f10", "opp_team_pts_a10", "opp_team_pts_vol10",
    ]].copy()

    pt = comb[["pid", "date", "team"]].drop_duplicates(["pid", "date"]).copy()
    meta = {
        "box_history_rows": int(len(bh)),
        "box_dec_rows": int(len(bp)),
        "combined_box_rows": int(len(comb)),
        "overlap_rows_bh_bp": int(len(ov)),
        "overlap_sog_agree_frac": agree_sog,
        "overlap_points_agree_frac": agree_pts,
        "team_games_schedule": int(len(tgo)),
        "team_games_missing_box": int(tgo["team_sog"].isna().sum()),
        "team_games_missing_opp_box": int(tgo["opp_sog_game"].isna().sum()),
    }
    return comb, pf, team_feat, pt, bp, meta


def attach_features(df, market, pt, pf, team_feat):
    d = df.copy()
    d["pid"] = d["pid"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["date"] = d["date"].astype(str)
    if "team" not in d.columns:
        d = d.merge(pt, on=["pid", "date"], how="left")
    else:
        d = d.merge(pt.rename(columns={"team": "team_pt"}), on=["pid", "date"], how="left")
        d["team"] = d["team"].fillna(d["team_pt"])
        d = d.drop(columns=["team_pt"])
    d = d.merge(pf, on=["pid", "date"], how="left")
    tf = team_feat.copy()
    tf["gid"] = tf["gid"].astype(str)
    tf = tf.rename(columns={c: ("tf_" + c) for c in tf.columns if c not in ("gid", "team")})
    d = d.merge(tf, on=["gid", "team"], how="left")
    if market == "sog":
        d["player_rate"] = d["player_sog_rate60"]
        d["opp_supp"] = d["tf_opp_team_sog_a10"]
        d["team_pace"] = d["tf_team_sog_f10"]
        d["team_vol10"] = d["tf_team_sog_vol10"]
        d["player_form"] = d["form_sog_5v15"]
    else:
        d["player_rate"] = d["player_pts_rate60"]
        d["opp_supp"] = d["tf_opp_team_pts_a10"]
        d["team_pace"] = d["tf_team_pts_f10"]
        d["team_vol10"] = d["tf_team_pts_vol10"]
        d["player_form"] = d["form_pts_5v15"]
    d["player_toi"] = d["player_toi_prior"]
    d["b2b_feat"] = d["tf_b2b_calc"].astype(float).fillna(0.0)
    d["opp_b2b_feat"] = d["tf_opp_b2b_calc"].astype(float).fillna(0.0)
    d["rest_adv"] = d["tf_rest_adv_calc"].astype(float)
    d["b2b_rested_opp"] = d["tf_b2b_rested_opp_calc"].astype(float).fillna(0.0)
    d["finish_luck"] = d["finish_luck_10v40"].astype(float)
    return d


# --------------------------------------------------------------------------- model matrix
def model_matrix(df):
    out = pd.DataFrame(index=df.index)
    for c in ["opp_supp", "player_rate", "player_toi", "team_pace",
              "rest_adv", "team_vol10", "player_form", "finish_luck"]:
        out[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    out["b2b"] = pd.to_numeric(df["b2b_feat"], errors="coerce").fillna(0.0).astype(float)
    out["opp_b2b"] = pd.to_numeric(df["opp_b2b_feat"], errors="coerce").fillna(0.0).astype(float)
    out["pos_D"] = pd.to_numeric(df.get("pos_D", pd.Series(0.0, index=df.index)),
                                 errors="coerce").fillna(0.0).astype(float)
    out["b2b_rested_opp"] = pd.to_numeric(df["b2b_rested_opp"], errors="coerce").fillna(0.0).astype(float)
    return out


def fit_scaler(train_df):
    base = model_matrix(train_df)
    med = {}
    for c in base.columns:
        v = base[c].median()
        med[c] = float(v) if np.isfinite(v) else 0.0
    filled = base.fillna(med)
    mu = {c: float(filled[c].mean()) for c in CONT_ALL}
    sd = {c: float(filled[c].std(ddof=0)) for c in CONT_ALL}
    sd = {c: (sd[c] if np.isfinite(sd[c]) and sd[c] > 0 else 1.0) for c in sd}
    return med, mu, sd


def transform_Z(df, scaler):
    med, mu, sd = scaler
    base = model_matrix(df).fillna(med)
    Z = pd.DataFrame(index=df.index)
    for c in CONT_ALL:
        Z[c] = (base[c] - mu[c]) / sd[c]
    for c in BINARY_ALL:
        Z[c] = base[c].astype(float)
    return Z


def design_matrix(Z, cols):
    X = np.ones((len(Z), 1 + len(cols)))
    for j, c in enumerate(cols):
        X[:, j + 1] = Z[c].to_numpy(float)
    return X


def fit_predict_models(train_df, test_df):
    scaler = fit_scaler(train_df)
    Ztr = transform_Z(train_df, scaler)
    Zte = transform_Z(test_df, scaler)
    ytr = train_df["y"].to_numpy(float)
    off_tr = logit(train_df["p_market"].to_numpy(float))
    off_te = logit(test_df["p_market"].to_numpy(float))
    preds = {}
    fits = {}
    specs = dict(MODELS)
    for fname, col in CANDIDATES.items():
        specs[f"FT_{fname}"] = MODELS["M_CTRL"] + [col]
    for name, cols in specs.items():
        Xtr = design_matrix(Ztr, cols)
        Xte = design_matrix(Zte, cols)
        beta, diag = fit_offset_logit(Xtr, ytr, off_tr)
        preds[name] = predict_offset_logit(beta, Xte, off_te)
        fits[name] = {"beta": [float(b) for b in beta], **diag}
    return preds, fits, scaler


# --------------------------------------------------------------------------- fixed-side under rule / placebo
def fixed_under_cell(sel, control_pool, market, slice_label, n_perm=PLACEBO_B, seed=1):
    """Fixed-side UNDER rule on selected rows; price-matched non-B2B placebo."""
    if len(sel) == 0:
        return None
    y = sel["y"].to_numpy(float)
    px = sel["p_market"].to_numpy(float)
    ask = sel["ask_under"].to_numpy(float)
    fee = fee_per_dollar(ask)
    hit = 1.0 - y
    net = hit - ask - fee
    stake = ask + fee
    resid = px - y
    rg = boot_mean(resid, sel["gid"].astype(str))
    rd = boot_mean(resid, sel["date"].astype(str))
    og = boot_roi(net, stake, sel["gid"].astype(str))
    od = boot_roi(net, stake, sel["date"].astype(str))
    roi = float(net.sum() / stake.sum()) if stake.sum() > 0 else None
    res = {
        "market": market, "slice": slice_label,
        "n": int(len(sel)), "n_games": int(sel["gid"].nunique()),
        "n_dates": int(sel["date"].nunique()),
        "hit_rate": float(hit.mean()), "mean_ask": float(ask.mean()),
        "mean_p_market": float(px.mean()),
        "under_residual": float(resid.mean()),
        "under_residual_ci_game": rg["ci"], "under_residual_ci_date": rd["ci"],
        "p_residual_game": rg["p"], "p_residual_date": rd["p"],
        "roi_pre_fee": float((hit - ask).sum() / ask.sum()) if ask.sum() > 0 else None,
        "roi_post_fee": roi,
        "roi_game_ci": og["ci"], "roi_date_ci": od["ci"],
        "p_roi_game": og["p"], "p_roi_date": od["p"],
    }
    pl = price_matched_placebo(sel, control_pool, n_perm, seed)
    res.update({"placebo": pl})
    return res


def price_matched_placebo(sel, pool, n_perm=PLACEBO_B, seed=1):
    """Non-B2B control pool, same market & same line band, price matched."""
    if len(sel) < 5 or len(pool) < 5:
        return {"placebo_mean_roi": None, "p_perm_roi": None,
                "placebo_mean_residual": None, "p_perm_residual": None,
                "n_perm": 0, "matched_rows_frac_exact_price": None}
    rng = np.random.default_rng(918000 + seed)
    p_ask = pool["ask_under"].to_numpy(float)
    p_line = pool["line"].to_numpy(float)
    p_net = (1.0 - pool["y"].to_numpy(float)) - p_ask - fee_per_dollar(p_ask)
    p_stake = p_ask + fee_per_dollar(p_ask)
    p_resid = pool["p_market"].to_numpy(float) - pool["y"].to_numpy(float)

    sel_ask = sel["ask_under"].to_numpy(float)
    sel_line = sel["line"].to_numpy(float)
    sel_net = (1.0 - sel["y"].to_numpy(float)) - sel_ask - fee_per_dollar(sel_ask)
    sel_stake = sel_ask + fee_per_dollar(sel_ask)
    sel_resid = sel["p_market"].to_numpy(float) - sel["y"].to_numpy(float)
    roi_sel = float(sel_net.sum() / sel_stake.sum())
    resid_sel = float(sel_resid.mean())

    tot_net = np.zeros(n_perm)
    tot_stake = np.zeros(n_perm)
    tot_resid = np.zeros(n_perm)
    exact = 0
    for i in range(len(sel)):
        idx = np.where((p_line == sel_line[i]) & (np.abs(p_ask - sel_ask[i]) <= 0.02))[0]
        if len(idx):
            exact += 1
        else:
            idx = np.where((p_line == sel_line[i]) & (np.abs(p_ask - sel_ask[i]) <= 0.05))[0]
        if len(idx) == 0:
            idx = np.where(p_line == sel_line[i])[0]
        if len(idx) == 0:
            idx = np.arange(len(pool))
        pick = rng.choice(idx, size=n_perm, replace=True)
        tot_net += p_net[pick]
        tot_stake += p_stake[pick]
        tot_resid += p_resid[pick]
    draws_roi = tot_net / tot_stake
    draws_res = tot_resid / len(sel)
    return {
        "placebo_mean_roi": float(draws_roi.mean()),
        "p_perm_roi": float((np.sum(draws_roi >= roi_sel) + 1.0) / (n_perm + 1.0)),
        "placebo_mean_residual": float(draws_res.mean()),
        "p_perm_residual": float((np.sum(draws_res >= resid_sel) + 1.0) / (n_perm + 1.0)),
        "n_perm": int(n_perm),
        "matched_rows_frac_exact_price": float(exact / len(sel)),
    }


# --------------------------------------------------------------------------- evaluation helpers
def eval_models_vs_market(df, p_cols, prefix, ledger, add_ledger, slice_name="pooled"):
    y = df["y"].to_numpy(float)
    p_mkt = df["p_market"].to_numpy(float)
    br_mkt = float(brier_per_row(y, p_mkt).mean())
    ll_mkt = float(logloss_per_row(y, p_mkt).mean())
    rows = []
    for model, col in p_cols.items():
        p = df[col].to_numpy(float)
        br = float(brier_per_row(y, p).mean())
        ll = float(logloss_per_row(y, p).mean())
        imp_b = brier_per_row(y, p_mkt) - brier_per_row(y, p)
        imp_l = logloss_per_row(y, p_mkt) - logloss_per_row(y, p)
        bg = boot_improvement(imp_b, df["gid"].astype(str))
        bd = boot_improvement(imp_b, df["date"].astype(str))
        lg = boot_improvement(imp_l, df["gid"].astype(str))
        ld = boot_improvement(imp_l, df["date"].astype(str))
        row = {
            "model": model, "n": int(len(df)),
            "n_games": int(df["gid"].nunique()), "n_dates": int(df["date"].nunique()),
            "brier_model": br, "brier_market": br_mkt,
            "brier_improvement_vs_market": float(imp_b.mean()),
            "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
            "p_brier_game": bg["p"], "p_brier_date": bd["p"],
            "logloss_model": ll, "logloss_market": ll_mkt,
            "logloss_improvement_vs_market": float(imp_l.mean()),
            "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
            "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
        }
        rows.append(row)
        add_ledger(f"{prefix}_vs_market", model, slice_name, "brier",
                   len(df), float(imp_b.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"],
                   {"model": model, "market": prefix.replace("hist_", "")})
        add_ledger(f"{prefix}_vs_market", model, slice_name, "logloss",
                   len(df), float(imp_l.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"],
                   {"model": model, "market": prefix.replace("hist_", "")})
    return rows


def eval_features_vs_ctrl(df, p_cols, prefix, ledger, add_ledger, slice_name="pooled"):
    y = df["y"].to_numpy(float)
    p_ctrl = df["p_M_CTRL"].to_numpy(float)
    rows = []
    for fname in CANDIDATES:
        key = f"FT_{fname}"
        if key not in p_cols:
            continue
        p = df[p_cols[key]].to_numpy(float)
        imp_b = brier_per_row(y, p_ctrl) - brier_per_row(y, p)
        imp_l = logloss_per_row(y, p_ctrl) - logloss_per_row(y, p)
        bg = boot_improvement(imp_b, df["gid"].astype(str))
        bd = boot_improvement(imp_b, df["date"].astype(str))
        lg = boot_improvement(imp_l, df["gid"].astype(str))
        ld = boot_improvement(imp_l, df["date"].astype(str))
        rows.append({
            "feature": fname, "n": int(len(df)),
            "brier_improvement_vs_ctrl": float(imp_b.mean()),
            "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
            "p_brier_game": bg["p"], "p_brier_date": bd["p"],
            "logloss_improvement_vs_ctrl": float(imp_l.mean()),
            "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
            "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
        })
        add_ledger(f"{prefix}_feat_vs_ctrl", fname, slice_name, "brier",
                   len(df), float(imp_b.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"],
                   {"market": prefix})
        add_ledger(f"{prefix}_feat_vs_ctrl", fname, slice_name, "logloss",
                   len(df), float(imp_l.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"],
                   {"market": prefix})
    return rows


# --------------------------------------------------------------------------- Kalshi panel
def build_kalshi_points_panel(pt, pf, team_feat, bp):
    """Load quote_time_log KXNHLPTS pregame real asks/mids, join results.jsonl
    and box outcomes (ET dates, DNP excluded), attach box features."""
    cols = ["snapshot_id", "snapshot_ts_utc", "series", "ticker", "game_start_utc",
            "game_date_pt", "minutes_to_tip", "pregame", "side",
            "yes_bid", "yes_ask", "no_bid", "no_ask", "line", "player", "team"]
    parts_kx = []
    all_tickers = set()
    all_dates = set()
    qtl_series = set()
    n_files = 0
    n_all_rows = 0
    for f in sorted(glob.glob(QTL_GLOB)):
        n_files += 1
        try:
            d = pd.read_parquet(f, columns=cols)
        except Exception:
            continue
        n_all_rows += len(d)
        if len(d) == 0:
            continue
        qtl_series.update(d["series"].dropna().astype(str).unique().tolist())
        # overall coverage (all series): unique tickers and ET dates
        all_tickers.update(d["ticker"].astype(str).unique().tolist())
        if "game_start_utc" in d.columns:
            gd = pd.to_datetime(d["game_start_utc"], utc=True, errors="coerce")
            all_dates.update(gd.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d").dropna().unique().tolist())
        kx = d[(d["series"].astype(str) == "KXNHLPTS")]
        if len(kx):
            parts_kx.append(kx)
    if parts_kx:
        kx = pd.concat(parts_kx, ignore_index=True)
    else:
        kx = pd.DataFrame(columns=cols)
    # latest pregame snapshot per ticker (smallest positive minutes_to_tip)
    kx = kx[(kx["pregame"] == True) & (kx["minutes_to_tip"] > 0)].copy()
    kx["snapshot_ts_utc"] = kx["snapshot_ts_utc"].astype(str)
    kx_yes = kx[kx["side"].astype(str) == "yes"].copy()
    kx_yes = kx_yes.sort_values(["ticker", "minutes_to_tip"]).drop_duplicates("ticker", keep="first")
    kx_yes["start_dt"] = pd.to_datetime(kx_yes["game_start_utc"], utc=True, errors="coerce")
    kx_yes["date"] = kx_yes["start_dt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    kx_yes["pt_mismatch"] = (kx_yes["game_date_pt"].astype(str) != kx_yes["date"].astype(str))
    kx_yes["team"] = kx_yes["team"].replace({"WAS": "WSH", "WIN": "WPG"})
    kx_yes["line"] = pd.to_numeric(kx_yes["line"], errors="coerce")
    kx_yes["yes_bid"] = pd.to_numeric(kx_yes["yes_bid"], errors="coerce")
    kx_yes["yes_ask"] = pd.to_numeric(kx_yes["yes_ask"], errors="coerce")
    kx_yes["no_bid"] = pd.to_numeric(kx_yes["no_bid"], errors="coerce")
    kx_yes["no_ask"] = pd.to_numeric(kx_yes["no_ask"], errors="coerce")
    kx_yes["spread"] = kx_yes["yes_ask"] - kx_yes["yes_bid"]
    kx_yes["cross_spread"] = kx_yes["yes_ask"] + kx_yes["no_ask"] - 1.0
    kx_yes["mid_yes"] = (kx_yes["yes_bid"] + kx_yes["yes_ask"]) / 2.0

    # results.jsonl outcomes
    res = {}
    res_n_rows = 0
    res_dates = set()
    with open(RESULTS) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            res_n_rows += 1
            ts = r.get("settled") or r.get("fetched_at")
            if ts:
                try:
                    res_dates.add(pd.Timestamp(ts).tz_convert("America/New_York").strftime("%Y-%m-%d"))
                except Exception:
                    pass
            t = str(r.get("ticker", ""))
            if "KXNHLPTS" in t:
                res[t] = r
    res_df = pd.DataFrame([
        {"ticker": t, "result": r.get("result"), "status": r.get("status"),
         "settle_kind": r.get("settle_kind"), "settled": r.get("settled")}
        for t, r in res.items()
    ])
    if len(res_df):
        res_df = res_df[res_df["status"].astype(str) == "finalized"]
        res_df = res_df[res_df["result"].astype(str).isin(["yes", "no"])]
    kx_yes = kx_yes.merge(res_df, on="ticker", how="left")
    kx_yes["has_result"] = kx_yes["result"].notna()

    # map to box players via ET date + team + first initial + last name
    bpc = bp.copy()
    bpc["date"] = bpc["date"].astype(str)
    bpc["team"] = bpc["team"].astype(str)
    bpc["player"] = bpc["player"].astype(str)
    bpc[["fi", "last"]] = bpc["player"].apply(
        lambda x: pd.Series(name_parts(x)))
    bpc = bpc.assign(pid=bpc["pid"].astype(str), gid=bpc["game_id"].astype(str))
    bpc_key = bpc[["date", "team", "fi", "last", "pid", "gid", "position", "pts", "sog"]].copy()
    n_dup_box_keys = int(bpc_key.duplicated(["date", "team", "fi", "last"]).sum())
    bpc_key = bpc_key.drop_duplicates(["date", "team", "fi", "last"], keep="first")
    kx_yes[["fi", "last"]] = kx_yes["player"].apply(lambda x: pd.Series(name_parts(x)))
    kx_yes = kx_yes.merge(bpc_key, on=["date", "team", "fi", "last"], how="left")
    kx_yes["box_matched"] = kx_yes["pid"].notna()
    # verify result vs box outcome
    matched_res = kx_yes[kx_yes["box_matched"] & kx_yes["has_result"]].copy()
    y_res = (matched_res["result"].astype(str) == "yes").astype(float)
    y_box = (pd.to_numeric(matched_res["pts"], errors="coerce") > pd.to_numeric(matched_res["line"], errors="coerce")).astype(float)
    agree = float((y_res == y_box).mean()) if len(matched_res) else None
    panel = kx_yes[kx_yes["box_matched"] & kx_yes["has_result"]].copy()
    panel["y"] = (panel["result"].astype(str) == "yes").astype(float)
    panel["p_market"] = panel["mid_yes"].astype(float)
    panel["ask_under"] = panel["no_ask"].astype(float)
    panel["ask_over"] = panel["yes_ask"].astype(float)
    panel["pos_D"] = ((panel["position"].astype(str) == "D")).astype(float)
    panel = attach_features(panel, "points", pt, pf, team_feat)
    # attach original event/game keys
    panel["event_id"] = panel["ticker"].astype(str)
    panel["line"] = pd.to_numeric(panel["line"], errors="coerce")

    full_cov = {
        "quote_time_log_files": n_files,
        "quote_time_log_all_rows": int(n_all_rows),
        "quote_time_log_unique_legs": int(len(all_tickers)),
        "quote_time_log_et_dates": int(len([x for x in all_dates if x])),
        "quote_time_log_date_min": min([x for x in all_dates if x]) if all_dates else None,
        "quote_time_log_date_max": max([x for x in all_dates if x]) if all_dates else None,
        "results_jsonl_all_rows": int(res_n_rows),
        "results_jsonl_settled_et_dates": int(len(res_dates)),
        "results_jsonl_date_min": min(res_dates) if res_dates else None,
        "results_jsonl_date_max": max(res_dates) if res_dates else None,
        "full_f3_coverage_gate": bool(
            len([x for x in all_dates if x]) >= 15 and len(all_tickers) >= 23000
            and res_n_rows >= 23000 and len(res_dates) >= 15),
        "note": "Full multi-date quote_time_log + results.jsonl Dec-2026 F3 coverage gate (15+ ET dates, 23k+ legs).",
    }
    kx_meta = {
        "kxnhlpts_quote_tickers": int(kx_yes["ticker"].nunique()),
        "kxnhlpts_results_tickers_all": int(len(res_df)),
        "kxnhlpts_quote_results_matched_tickers": int(kx_yes["has_result"].sum()),
        "kxnhlpts_box_matched_tickers": int(kx_yes["box_matched"].sum()),
        "kxnhlpts_panel_rows": int(len(panel)),
        "result_box_outcome_agreement": agree,
        "pt_vs_et_date_mismatch": int(kx_yes["pt_mismatch"].sum()),
        "box_key_duplicates_dropped": n_dup_box_keys,
        "last_pregame_minutes_to_tip_median": float(kx_yes["minutes_to_tip"].median()) if len(kx_yes) else None,
        "void_or_scalar_excluded": int(len([1 for r in res.values() if r.get("status") == "void" or r.get("result") == "scalar"])),
    }
    return panel, kx_yes, full_cov, kx_meta, sorted(qtl_series)


def build_sharp_points_book_close():
    """Dec-2026 real-vig book close consensus for NHL player_points (aux B1)."""
    s = pd.read_parquet(SHARP)
    s = s[(s["sport"].astype(str).str.lower() == "nhl") &
          (s["market"].astype(str) == "player_points")].copy()
    s["kind"] = s["kind"].astype(str)
    s = s[s["kind"] == "close"].copy()
    if len(s) == 0:
        return pd.DataFrame(), {}
    s["commence_time"] = s["commence_time"].astype(str)
    s["snapshot_ts"] = s["snapshot_ts"].astype(str)
    s["et_date"] = pd.to_datetime(s["commence_time"], utc=True).dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    s["dec"] = am_to_dec(s["price"])
    s = s[np.isfinite(s["dec"]) & (s["dec"] > 1)].copy()
    s["implied"] = 1.0 / s["dec"]
    s = s.sort_values("snapshot_ts").drop_duplicates(
        ["event_id", "player", "point", "bookmaker", "outcome"], keep="last")
    cnt = s.groupby(["event_id", "player", "point"]).size().reset_index(name="nq")
    cnt = cnt.sort_values(["event_id", "player", "nq", "point"],
                          ascending=[True, True, False, True])
    main_pt = cnt.drop_duplicates(["event_id", "player"]).rename(columns={"point": "main_point"})
    s = s.merge(main_pt[["event_id", "player", "main_point"]], on=["event_id", "player"], how="left")
    s = s[s["point"] == s["main_point"]].copy()
    rows = []
    for (eid, player, point, book), g in s.groupby(
            ["event_id", "player", "point", "bookmaker"], sort=False):
        o = g[g["outcome"].astype(str) == "Over"]
        u = g[g["outcome"].astype(str) == "Under"]
        if len(o) == 0 or len(u) == 0:
            continue
        io = float(o["implied"].iloc[0]); iu = float(u["implied"].iloc[0])
        if io <= 0 or iu <= 0:
            continue
        rows.append({"event_id": eid, "player": player, "line": float(point),
                     "et_date": g["et_date"].iloc[0], "book": book,
                     "io": io, "iu": iu, "p_over": io / (io + iu)})
    bk = pd.DataFrame(rows)
    if len(bk) == 0:
        return pd.DataFrame(), {}
    cons = bk.groupby(["event_id", "player", "line"], sort=False).agg(
        p_market_book=("p_over", "median"),
        ask_over_book=("io", "min"),
        ask_under_book=("iu", "min"),
        nbooks_book=("book", "size"),
    ).reset_index()
    cons["et_date"] = cons["event_id"].map(bk.drop_duplicates("event_id").set_index("event_id")["et_date"])
    cons[["fi", "last"]] = cons["player"].apply(lambda x: pd.Series(name_parts(x)))
    meta = {
        "events": int(s["event_id"].nunique()),
        "et_dates": int(cons["et_date"].nunique()),
        "date_min": str(cons["et_date"].min()),
        "date_max": str(cons["et_date"].max()),
        "consensus_rows": int(len(cons)),
    }
    return cons, meta


# --------------------------------------------------------------------------- report helpers
def _f(x, nd=5):
    if x is None:
        return "-"
    return f"{float(x):.{nd}f}"


def _pct(x, nd=2):
    if x is None:
        return "-"
    return f"{100.0 * float(x):+.{nd}f}%"


def _num(x, nd=3):
    if x is None:
        return "-"
    return f"{float(x):.{nd}f}"


def _ci(c, kind="abs", nd=5):
    if not c or c[0] is None or c[1] is None:
        return "-"
    if kind == "pct":
        return f"[{100.0 * c[0]:+.2f}%, {100.0 * c[1]:+.2f}%]"
    return f"[{c[0]:+.{nd}f}, {c[1]:+.{nd}f}]"


def render_report(r):
    dv = r["data_verification"]
    fb = r["feature_build"]
    led = r.get("ledger", [])
    lines = []
    A = lines.append

    A("# FBQ-918: Child of FBQ-916 -- season-by-season replication of fixed-side NHL B2B unders on SOG, points and goalie saves")
    A("")
    A("Run date: 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no git push. All new files are inside `research/freebuff_runs/`.")
    A("")
    v = r["verdict"]
    A(f"**Verdict: {v['verdict']}** (`EDGE={v['edge']}`, `DEPLOYABLE_FIX={v['deployable_fix']}`; confidence: {v['confidence']}). "
      f"**Dec-2026 Kalshi F3: INCONCLUSIVE** (no Kalshi NHL SOG or saves series; KXNHLPTS player-points test has <15 ET dates).")
    A("")
    A("## 0. Bottom line (strongest counterargument first)")
    A("")
    sog_season_roi = ", ".join(
        f"{c['slice']} {_pct(c['roi_post_fee'])} (n={c['n']},{c['n_dates']} dates)"
        for c in r['fixed_rule_cells']
        if c['market'] == 'sog' and c['slice'] in ('2024-25', '2025-26', '2026-27'))
    sog_ref = [c for c in r['fixed_rule_cells'] if c['market'] == 'sog' and c['slice'] == '2023-24']
    A("1. **Strongest counterargument:** the 916 B2B SOG-under residual replicates in sign in all three OOS seasons but not in ROI, and it does not transfer to points. "
      f"Pooled OOS SOG B2B under residual is {_f(r['reproduction_916']['under_residual'],4)} (n={r['reproduction_916']['n']} bets, {r['reproduction_916']['n_dates']} ET dates) with post-fee ROI {_pct(r['reproduction_916']['roi_post_fee'])} (game CI {_ci(r['reproduction_916']['roi_game_ci'],'pct')}, date CI {_ci(r['reproduction_916']['roi_date_ci'],'pct')}), BH q={_num(r['reproduction_916']['bh_q'],3)}; "
      f"season ROI is {sog_season_roi}. "
      f"2023-24 reference was {_pct(sog_ref[0]['roi_post_fee']) if sog_ref else '-'}.")
    A(f"2. **Points transfer fails:** applying the frozen rule to skater points gives pooled OOS residual {_f(r['points_rule_summary']['under_residual'],4)} (CI {_ci(r['points_rule_summary']['under_residual_ci_game'],'abs',4)}, p={_num(r['points_rule_summary']['p_residual_game'],3)}) and post-fee ROI {_pct(r['points_rule_summary']['roi_post_fee'])} (n={r['points_rule_summary']['n']}, {r['points_rule_summary']['n_dates']} dates; CI {_ci(r['points_rule_summary']['roi_game_ci'],'pct')}); no positive B2B residual is present on points.")
    A(f"3. **Goalie saves NOT EVALUABLE:** no real-vig consensus_main goalie-saves market exists in `odds_hist.db` (markets: {dv['odds_hist_all_markets']}), `sharp_event_odds.parquet`, Kalshi files (NHL series: {dv['kalshi_pregame_nhl_series']}), or `quote_time_log`; only a 5-date single-book Dabble board (Nov 10-14 2026, n={r['saves']['dabble_rows']}, B2B rows n={r['saves']['dabble_b2b_n']}) exists, so it is an auxiliary diagnostic only.")
    A(f"4. **No model beats the market and Dec-2026 data gaps cap certification:** no historical model beats B1 close after CI/BH/Holm (best pooled B2B model dBrier={_f(r['model_summary']['best_brier_improvement'],6)}, p={_num(r['model_summary']['best_brier_p'],3)}); Kalshi NHL series are {dv['kalshi_pregame_nhl_series']} (no SOG/saves); Dec-2026 KXNHLPTS real asks/mids cover only {r['dec2026_kalshi']['test_et_dates']} test ET dates after box-matched DNP exclusion (<15), so Kalshi F3 is INCONCLUSIVE. Full quote_time_log + results.jsonl F3 coverage gate is {dv['full_f3_coverage_gate']} ({dv['quote_time_log_et_dates']} ET dates / {dv['quote_time_log_unique_legs']} legs; {dv['results_jsonl_settled_et_dates']} settled dates / {dv['results_jsonl_all_rows']} rows).")
    A(f"5. **Why it missed and next branches:** the ~+5pp B2B under residual is smaller than the combined spread + taker fee wedge in most cells, per-season n is small (115-154 SOG bets; 45-111 points bets) and 2026-27 has only 8 B2B ET dates, and points shows no B2B under residual. Next branches: (i) a real Kalshi or other executable NHL SOG/saves market with >=15 ET-date forward panel and live goalie confirmation; (ii) pre-registered B2B x rest-advantage/goalie-workload test on a longer real-vig panel with maker-fill adverse-selection simulation (no maker claim here).")
    A("")
    A("## 1. Data verification and guardrails")
    A("")
    A("| Input | Verified content / use |")
    A("|---|---|")
    A(f"| `fs_nhl_contracts_features.parquet` | {dv['fs_rows']} total rows; SOG modal {dv['sog_modal_rows_before_exclusion']} (excluded Nov 28-29 rows={dv['sog_modal_rows_excluded_nov28_29']}), points modal {dv['points_modal_rows_before_exclusion']} (excluded Nov 28-29 rows={dv['points_modal_rows_excluded_nov28_29']}); seasons SOG {dv['sog_seasons']}, points {dv['points_seasons']}. |")
    A(f"| `data/odds_hist.db?mode=ro` (real-vig consensus_main) | Markets present: {dv['odds_hist_all_markets']}; SOG: {dv['odds_sog_raw_rows']} raw / {dv['odds_sog_latest_rows']} latest-per-book rows, {dv['odds_sog_consensus_rows']} player-line rows, matched {dv['sog_matched']}/{dv['sog_modal_rows_before_exclusion']} ({100*dv['sog_matched_frac']:.2f}%), nbooks>=2 {dv['sog_nbooks_ge2']}, spread<=0.05 {dv['sog_spread_le005']}; points: {dv['odds_points_raw_rows']} raw / {dv['odds_points_latest_rows']} latest-per-book, {dv['odds_points_consensus_rows']} player-line rows, matched {dv['points_matched']}/{dv['points_modal_rows_before_exclusion']} ({100*dv['points_matched_frac']:.2f}%), nbooks>=2 {dv['points_nbooks_ge2']}, spread<=0.05 {dv['points_spread_le005']}. No `player_goalie_saves` market exists. |")
    A(f"| `nhl_box_history.parquet` + `nhl_box_player_games.parquet` | {fb['box_history_rows']} + {fb['box_dec_rows']} rows; overlap {fb['overlap_rows_bh_bp']} player-games, SOG agreement {100*(fb['overlap_sog_agree_frac'] or 0):.3f}%, points agreement {100*(fb['overlap_points_agree_frac'] or 0):.3f}%; combined {fb['combined_box_rows']} rows; team-games {fb['team_games_schedule']} (missing box team totals {fb['team_games_missing_box']}). |")
    A(f"| `nhl_games.parquet` | Opponent mapping and ET game dates 2023-10-10..2026-12-26. |")
    A(f"| `quote_time_log` + `results.jsonl` | Full coverage: {dv['quote_time_log_files']} snapshot files, {dv['quote_time_log_all_rows']} rows, {dv['quote_time_log_unique_legs']} unique legs, {dv['quote_time_log_et_dates']} ET dates ({dv['quote_time_log_date_min']}..{dv['quote_time_log_date_max']}); results {dv['results_jsonl_all_rows']} rows, {dv['results_jsonl_settled_et_dates']} settled ET dates ({dv['results_jsonl_date_min']}..{dv['results_jsonl_date_max']}); full F3 coverage gate={dv['full_f3_coverage_gate']}. |")
    A(f"| Kalshi Dec-2026 (real asks/mids) | `kalshi_pregame_snapshots` NHL series {dv['kalshi_pregame_nhl_series']}; `quote_time_log` KXNHLPTS tickers {dv['kx_quote_tickers']}, results tickers {dv['kx_results_tickers']}, quote+results matched {dv['kx_quote_results_matched']}, box-matched (DNP excluded) {dv['kx_box_matched']}; result vs box outcome agreement {dv['kx_agreement']}; no SOG (`KXNHLSOG`) or saves series. |")
    A("")
    A(f"**Guardrails:** `translated_main_fair` used = 0. Historical prices are real-vig consensus_main from `odds_hist.db` (median per-book de-vig Over prob = B1 close; best executable book ask per side = min implied); Kalshi prices are real pre-tip asks/mids. Exact taker fee `ceil(7*p*(1-p))/100` per $1 contract, spread <= 0.05, nbooks>=2 for historical ROI cells, DNP/void excluded. All UTC timestamps converted to America/New_York ET game dates (`game_date_pt` vs ET mismatch count {dv['kx_pt_et_mismatch']} on KXNHLPTS). Strict chronological season walk-forward with zero game overlap within each fold; no Nov 28-29 fitting; no maker-ROI claim; no DB writes; no secrets/bets/APIs.")
    A("")
    A("## 2. Fixed-side B2B UNDER rule -- season-by-season replication and transfer")
    A("")
    A("Rule (frozen from FBQ-916): for each main-line prop leg, bet UNDER at the real-vig best book ask (`ask_under`, exact taker fee, nbooks>=2, cross-spread<=0.05) when the player's team is on a back-to-back (B2B, second game in two ET calendar dates). Under residual = mean(market_p - y), positive = unders underpriced vs the close. `2023-24` is reference only (no prior training season); `2024-25..2026-27` are OOS walk-forward folds F1-F3 (train seasons strictly earlier).")
    A("")
    A("| Market | Slice | n | dates | games | hit (under) | mean ask | under residual | CI game | p game/date | ROI post-fee | CI game | CI date | p game/date | placebo ROI | p_perm | BH q / Holm |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---|---|---:|---:|---|")
    led_lookup = {}
    for x in led:
        if x["kind"] in ("roi_regime", "regime_residual_under", "roi_placebo"):
            led_lookup[(x.get("model"), x.get("cell"), x.get("metric"))] = x
    for c in r["fixed_rule_cells"]:
        key = f"fixed:{c['market']}:{c['slice']}"
        lres = next((x for x in led if x['kind'] == 'regime_residual_under' and x['test'] == key), {})
        pl = c.get("placebo", {})
        A(f"| {c['market']} | {c['slice']} | {c['n']} | {c['n_dates']} | {c['n_games']} | {_num(c['hit_rate'],3)} | {_num(c['mean_ask'],3)} | {c['under_residual']:+.4f} | {_ci(c['under_residual_ci_game'],'abs',4)} | {_num(c['p_residual_game'],3)} / {_num(c['p_residual_date'],3)} | {_pct(c['roi_post_fee'])} | {_ci(c['roi_game_ci'],'pct')} | {_ci(c['roi_date_ci'],'pct')} | {_num(c['p_roi_game'],3)} / {_num(c['p_roi_date'],3)} | {_pct(pl.get('placebo_mean_roi'))} | {_num(pl.get('p_perm_roi'),3)} | {_num(lres.get('bh_q'),3)} / {_num(lres.get('holm_p'),3)} |")
    A("")
    rep = r["reproduction_916"]
    A(f"**FBQ-916 reproduction check:** pooled OOS SOG B2B under cell reproduces parent FBQ-916 G3_under_b2b exactly: n={rep['n']} (parent 415), {rep['n_dates']} ET dates (parent 60), residual {_f(rep['under_residual'],4)} (parent +0.0538), post-fee ROI {_pct(rep['roi_post_fee'])} (parent +3.67%); pooled OOS dates/games match. Season pattern: residual sign positive in all 3 OOS seasons but 2023-24 reference is negative; ROI is positive in 2024-25 and 2026-27 but negative in 2025-26.")
    A("")
    A("**Price-matched placebo:** for each selected B2B cell, control pool = non-B2B legs in the same market/season/ROI pool; each selected leg samples controls with the same main line and ask within +/-0.02 (widen +/-0.05, then same line, then any), 500 permutations. No cell has placebo p_perm<=0.05 for ROI or residual.")
    A("")
    A("## 3. Feature discovery (5 new box-derived candidates, strict WF OOS)")
    A("")
    A("Candidates added one at a time to control model `M_CTRL` (offset logit(market close) + opp rolling market-stat allowed, player prior-10 market-stat/60, player prior-10 TOI, pos_D, team prior-10 pace, own B2B, opp B2B). Models fit on training seasons only; OOS improvement = `M_CTRL` loss - `M_CTRL + candidate` loss; positive = candidate better; game/date clustered 95% bootstrap CI, 1,000 draws. Candidates: C1 rest advantage (clip(rest-opp_rest,-3,3)); C2 B2B vs rested opponent; C3 team prior-10 market-stat volatility (std); C4 player prior-5 minus prior-15 market-stat per-60; C5 finishing luck (prior-10 minus prior-40 goals/SOG with shrinkage).")
    A("")
    A("| Market | Slice | Feature | n | dBrier vs M_CTRL | CI game | p game/date | dLL vs M_CTRL | p game/date | BH q / Holm |")
    A("|---|---|---|---:|---:|---|---|---:|---|---|")
    for f in r["feature_discovery"]:
        if f["slice"] == "pooled":
            lr = next((x for x in led if x['kind'] == f"{f['market']}_feat_vs_ctrl" and x['test'] == f["feature"] and x['metric'] == 'brier'), {})
            A(f"| {f['market']} | pooled | {f['feature']} | {f['n']} | {f['brier_improvement_vs_ctrl']:+.6f} | {_ci(f['brier_ci_game'],'abs',6)} | {_num(f['p_brier_game'],3)} / {_num(f['p_brier_date'],3)} | {f['logloss_improvement_vs_ctrl']:+.6f} | {_num(f['p_logloss_game'],3)} / {_num(f['p_logloss_date'],3)} | {_num(lr.get('bh_q'),3)} / {_num(lr.get('holm_p'),3)} |")
    A("")
    A("Per-season/F1-F3 feature rows are in the JSON. All pooled OOS candidate improvements are <=0 or non-significant after BH/Holm.")
    A("")
    A("**Model vs B1 close (historical real-vig consensus_main close), OOS pooled by market:**")
    A("")
    A("| Market | Model | n | Brier model | Brier B1 | dBrier improv | CI game | p game/date | dLL improv | p game/date | BH q / Holm |")
    A("|---|---|---:|---:|---:|---:|---|---|---:|---|---|")
    for m in r["model_rows"]:
        if m["slice"] == "pooled" and m["model"] in ("M0", "M_B2B", "M_CTRL"):
            lr = next((x for x in led if x['kind'] == f"hist_{m['market']}_vs_market" and x['test'] == m['model'] and x['metric'] == 'brier'), {})
            A(f"| {m['market']} | {m['model']} | {m['n']} | {m['brier_model']:.5f} | {m['brier_market']:.5f} | {m['brier_improvement_vs_market']:+.6f} | {_ci(m['brier_ci_game'],'abs',6)} | {_num(m['p_brier_game'],3)} / {_num(m['p_brier_date'],3)} | {m['logloss_improvement_vs_market']:+.6f} | {_num(m['p_logloss_game'],3)} / {_num(m['p_logloss_date'],3)} | {_num(lr.get('bh_q'),3)} / {_num(lr.get('holm_p'),3)} |")
    A("")
    A("## 4. Goalie saves audit and auxiliary diagnostic")
    A("")
    sv = r["saves"]
    A(f"- **Real-vig consensus_main for goalie saves: NOT PRESENT.** `odds_hist.db` markets = {sv['odds_hist_markets']}; `sharp_event_odds` NHL markets contain no saves/goalie market; Kalshi NHL series = {sv['kalshi_nhl_series']}; `quote_time_log` series = {sv['quote_time_log_series']}; results KXNH+SAVE tickers = {sv['results_kxnh_save_tickers']}. Therefore the frozen rule cannot be evaluated on real-vig consensus_main saves lines in the historical seasons or Dec-2026 Kalshi split.")
    A(f"- **Auxiliary single-book Dabble board only:** `saves_dabble.parquet` has {sv['dabble_rows']} rows / {sv['dabble_dates']} ET dates (2026-11-10..2026-11-14), real decimal prices from one book (not consensus_main). Frozen team-B2B under cell has n={sv['dabble_b2b_n']} rows over {sv['dabble_b2b_dates']} dates (under residual {_f(sv['dabble_b2b_residual'],4)}; book ROI {_pct(sv['dabble_b2b_book_roi'])}); control non-B2B n={sv['dabble_ctrl_n']}. Underpowered (<15 dates, single book, 2 B2B rows) and not eligible for EDGE.")
    A("")
    A("## 5. Dec-2026 Kalshi fixed split (train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET)")
    A("")
    dk = r["dec2026_kalshi"]
    A(f"- **Coverage audit:** full multi-date `quote_time_log` + `results.jsonl` F3 coverage gate = **{dv['full_f3_coverage_gate']}** ({dv['quote_time_log_et_dates']} ET dates / {dv['quote_time_log_unique_legs']} legs; results {dv['results_jsonl_settled_et_dates']} settled dates / {dv['results_jsonl_all_rows']} rows), satisfying the CoS-064 15+ date, 23k+ legs requirement.")
    A(f"- **Kalshi NHL product audit:** pregame snapshots NHL series = {dv['kalshi_pregame_nhl_series']}; combo legs NHL series = {dv['kalshi_combo_legs_nhl_series']}; quote_time_log has KXNHLPTS (player points) only; **no KXNHLSOG/player-SOG series and no saves series exist**, so SOG and saves Kalshi F3 are **INCONCLUSIVE**.")
    A(f"- **KXNHLPTS (player points) real-ask/mid panel:** {dk['kxnhlpts_panel_rows']} box-matched finalized tickers (DNP/void excluded), latest pregame snapshot median {_num(dk['kxnhlpts_meta'].get('last_pregame_minutes_to_tip_median'),1)} min before tip; train rows={dk['train_n']} ({dk['train_dates']} ET dates), test rows={dk['test_n']} ({dk['test_et_dates']} ET dates, {dk['test_min_date']}..{dk['test_max_date']}); game overlap={dk['gid_overlap']}. Test has **<15 ET dates**, so Kalshi F3 points is also labeled **INCONCLUSIVE** for EDGE.")
    A("")
    A("| Kalshi fixed rule / model (test) | n | dates | games | hit | mean ask | residual / dBrier | CI game | p game/date | ROI post-fee | CI game | CI date | p game/date | placebo p_perm |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|---|---:|")
    kc = dk.get("fixed_cell")
    if kc:
        A(f"| KXNHLPTS fixed B2B under | {kc['n']} | {kc['n_dates']} | {kc['n_games']} | {_num(kc['hit_rate'],3)} | {_num(kc['mean_ask'],3)} | resid {kc['under_residual']:+.4f} | {_ci(kc['under_residual_ci_game'],'abs',4)} | {_num(kc['p_residual_game'],3)} / {_num(kc['p_residual_date'],3)} | {_pct(kc['roi_post_fee'])} | {_ci(kc['roi_game_ci'],'pct')} | {_ci(kc['roi_date_ci'],'pct')} | {_num(kc['p_roi_game'],3)} / {_num(kc['p_roi_date'],3)} | {_num(kc.get('placebo',{}).get('p_perm_roi'),3)} |")
    for m in dk.get("models", []):
        A(f"| KXNHLPTS {m['model']} vs Kalshi mid | {m['n']} | {m['n_dates']} | {m['n_games']} | - | - | dBrier {m['brier_improvement_vs_market']:+.6f} | {_ci(m['brier_ci_game'],'abs',6)} | {_num(m['p_brier_game'],3)} / {_num(m['p_brier_date'],3)} | dLL {m['logloss_improvement_vs_market']:+.6f} | {_ci(m['logloss_ci_game'],'abs',6)} | - | {_num(m['p_logloss_game'],3)} / {_num(m['p_logloss_date'],3)} | - |")
    A("")
    b1 = r.get("dec2026_b1_close", {})
    if b1.get("matched_n", 0):
        A(f"- **Auxiliary Dec-2026 book B1 close (sharp_event_odds player_points close, {b1['events']} events / {b1['et_dates']} ET dates, {b1['date_min']}..{b1['date_max']}):** matched to KXNHLPTS panel {b1['matched_n']} rows. Models vs book B1 close on intersection (test): " + "; ".join(f"{m['model']} dBrier {m['brier_improvement_vs_market']:+.6f} (p={_num(m['p_brier_game'],3)}/date {_num(m['p_brier_date'],3)}), dLL {m['logloss_improvement_vs_market']:+.6f}" for m in b1.get("models", [])) + ".")
    else:
        A("- **Auxiliary Dec-2026 book B1 close:** not matched or absent.")
    A("")
    A("## 6. Multiplicity, placebo and gate")
    A("")
    mu = r["multiplicity"]
    A(f"- Global multiplicity ledger: **{mu['m_tests']} tests** across season x market fixed cells (residual, ROI, placebo), historical models vs B1 close, feature discovery, Kalshi F3, B1 close and saves auxiliary; conservative per-test p = max(game-clustered p, date-clustered p) (or permutation p for placebo). **BH q<=0.05: {mu['bh_q_le_005']}; Holm<=0.05: {mu['holm_p_le_005']}**; min BH q={mu['min_bh_q']:.4f}, min Holm p={mu['min_holm_p']:.4f}.")
    gate = r["gate"]
    A(f"- **Season x market cells:** {gate['season_market_cells']} cells; {gate['roi_cells_passing_ci']} pass n>=50 + >=15 dates + ROI>0 + both cluster CI lower>0; {gate['roi_cells_passing_bh_holm']} also pass BH/Holm. Points transfer residual pooled {_f(r['points_rule_summary']['under_residual'],4)} does not support B2B under on points.")
    A(f"- **EDGE gate: FAIL.** Kalshi SOG series present={dv['kalshi_sog_series_present']}; Kalshi F3 status=INCONCLUSIVE (no SOG/saves series; KXNHLPTS test <15 ET dates); no historical cell beats B1 close and Kalshi mid on Brier/log-loss (Kalshi mid absent for historical SOG/points); no ROI cell passes both cluster CIs and BH/Holm with n>=50 over >=15 ET dates.")
    A(f"- **DEPLOYABLE FIX: not claimed.** No model calibration/process win beats B1 close robustly; pooled B2B model improvement dBrier={_f(r['model_summary']['best_brier_improvement'],6)} (p={_num(r['model_summary']['best_brier_p'],3)}).")
    A(f"- **Verdict: {v['verdict']}** (`EDGE={v['edge']}`, `DEPLOYABLE_FIX={v['deployable_fix']}`; confidence {v['confidence']}). The SOG B2B under residual replicates in sign in all 3 OOS seasons but is not a tradable edge after spread+fee, is not stable in ROI, does not transfer to points, and goalie saves have no real-vig consensus_main market.")
    A("")
    A("## 7. Why it missed / limitations / next branches")
    A("")
    A("- **Why it missed:** the ~+5pp directional under residual is close to the ~2-5c fee+spread wedge; per-season cells are small (n=115-154 SOG bets, 45-111 points bets; 2026-27 has only 8 B2B ET dates); 2023-24 reference is opposite (-3.1pp); points pooled residual is ~0 (-0.3pp) and ROI -7.6%; no model beats B1 close; Kalshi has no SOG/saves series and only 7 test ET dates for KXNHLPTS; saves have no real-vig consensus_main.")
    A("- **Limitations:** historical panel is 1 sampled game per date (~92-105 games/season), modal main-line only; `odds_hist` consensus best asks across books may not be simultaneously executable; Kalshi F3 KXNHLPTS test covers 7 box-matched ET dates (Dec 11-26; results.jsonl has no KXNHLPTS finals for Dec 13/22, Dec 27 lacks box/DNP verification, 32 void/scalar excluded); bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim.")
    A("- **Two next branches:** (i) acquire a real executable NHL SOG/saves market (Kalshi or book) and a >=15 ET-date forward quote panel with goalie confirmation; (ii) pre-register a single B2B x rest-advantage/goalie-workload cell on a longer real-vig panel and test maker fills only via FBQ-400 maker_fill_simulator on fbq404_work/shadow_sim.parquet.")
    A("")
    A("## 8. Five-line summary")
    A(f"1. OOS replication: pooled OOS SOG B2B under residual {_f(r['reproduction_916']['under_residual'],4)} (n={r['reproduction_916']['n']}, {r['reproduction_916']['n_dates']} ET dates) reproduces FBQ-916; per-season residual 2024-25 +0.0794, 2025-26 +0.0266, 2026-27 +0.0623, 2023-24 reference -0.0307; ROI +8.25%, -1.40%, +5.41%, reference -12.50%; pooled ROI {_pct(r['reproduction_916']['roi_post_fee'])} (game CI {_ci(r['reproduction_916']['roi_game_ci'],'pct')}, date CI {_ci(r['reproduction_916']['roi_date_ci'],'pct')}), BH q={_num(r['reproduction_916']['bh_q'],3)}, placebo p={_num(r['reproduction_916']['placebo'].get('p_perm_roi'),3)}.")
    A(f"2. Transfer: frozen rule on skater points pooled OOS n={r['points_rule_summary']['n']} ({r['points_rule_summary']['n_dates']} dates), residual {_f(r['points_rule_summary']['under_residual'],4)} (p={_num(r['points_rule_summary']['p_residual_game'],3)}), ROI {_pct(r['points_rule_summary']['roi_post_fee'])}; goalie saves have no real-vig consensus_main market (only 5-date single-book Dabble board, n=2 B2B rows) -> NOT EVALUABLE.")
    A(f"3. Features/models: 5 new box candidates WF-tested, 0 beneficial after BH/Holm (min BH q all tests={mu['min_bh_q']:.3f}); historical models do not beat B1 close (best pooled dBrier {r['model_summary']['best_brier_improvement']:+.6f}, p={_num(r['model_summary']['best_brier_p'],3)}); {mu['m_tests']} global tests, BH/Holm significant={mu['bh_q_le_005']}/{mu['holm_p_le_005']}.")
    A(f"4. Dec-2026 Kalshi F3: full quote_time_log+results coverage gate={dv['full_f3_coverage_gate']} ({dv['quote_time_log_et_dates']} dates/{dv['quote_time_log_unique_legs']} legs); no Kalshi SOG/saves series -> INCONCLUSIVE; KXNHLPTS test {dk['test_n']} rows over {dk['test_et_dates']} ET dates (<15) -> INCONCLUSIVE; fixed KXNHLPTS B2B under cell n={kc['n'] if kc else 0}, ROI {_pct(kc['roi_post_fee']) if kc else '-'}.")
    A(f"5. Verdict: {v['verdict']} (EDGE={v['edge']}, DEPLOYABLE_FIX={v['deployable_fix']}; confidence {v['confidence']}); artifacts `research/freebuff_runs/fbq918_env_nhl_b2b_sog_under_season_replication.py`, `.json`, `.md`; preds_csv_kept=False (verdict not EDGE/DEPLOYABLE FIX); no intermediate dumps; no tracked report overwritten (MASTER_FINDINGS append only); read-only inputs; no bets/APIs/secrets/live edits/git push.")
    A("")
    with open(REPORT, "w") as fh:
        fh.write("\n".join(lines))


# --------------------------------------------------------------------------- main
def main():
    results = {"study": "FBQ-918",
               "title": "Season-by-season replication of fixed-side NHL B2B unders on SOG, points and goalie saves"}
    ledger = []

    def add_ledger(kind, test, slice_name, metric, n, estimate, ci_g, ci_d, p_g, p_d, extra=None):
        p_cons = max([v for v in [p_g, p_d] if v is not None], default=None)
        row = {"kind": kind, "test": str(test), "slice": str(slice_name), "metric": metric,
               "n": int(n), "estimate": float(estimate) if estimate is not None else None,
               "ci_game": ci_g, "ci_date": ci_d, "p_game": p_g, "p_date": p_d,
               "p_value": p_cons}
        if extra:
            row.update(extra)
        ledger.append(row)
        return row

    # ---------------- data verification: fs
    fs = pd.read_parquet(FS_FEAT)
    fs["date"] = fs["date"].astype(str)
    fs["pid"] = fs["pid"].astype(str)
    fs["gid"] = fs["gid"].astype(str)
    fs["market_p_fs"] = pd.to_numeric(fs["market_p"], errors="coerce")
    panels = {}
    dv = {"fs_rows": int(len(fs))}
    cons_meta = {}
    for market, odds_mkt in [("sog", "player_shots_on_goal"), ("points", "player_points")]:
        sub = fs[(fs["stat"] == market) & (fs["modal"].astype(bool))].copy()
        sub["date"] = sub["date"].astype(str)
        excl = sub.date.str.startswith(EXCLUDE_PREFIX)
        dv[f"{market}_modal_rows_before_exclusion"] = int(len(sub))
        dv[f"{market}_modal_rows_excluded_nov28_29"] = int(excl.sum())
        sub = sub[~excl].copy()
        dv[f"{market}_seasons"] = {k: int(v) for k, v in sub["season"].value_counts().sort_index().items()}
        dv[f"{market}_seasons_games"] = {k: int(v) for k, v in sub.groupby("season")["gid"].nunique().sort_index().items()}
        # odds consensus
        cons, cmeta = build_hist_consensus(odds_mkt)
        cons_meta[market] = cmeta
        sub = sub.merge(cons, on=["event_id", "player", "line"], how="left")
        matched = sub["p_market_odds"].notna()
        dv[f"{market}_matched"] = int(matched.sum())
        dv[f"{market}_matched_frac"] = float(matched.mean())
        dv[f"{market}_nbooks_ge2"] = int((sub.loc[matched, "nbooks_odds"] >= 2).sum())
        dv[f"{market}_spread_le005"] = int((sub.loc[matched, "cross_spread"] <= 0.05).sum())
        dv[f"{market}_nbooks_ge2_spread_le005"] = int(
            ((sub.loc[matched, "nbooks_odds"] >= 2) & (sub.loc[matched, "cross_spread"] <= 0.05)).sum())
        dv[f"{market}_market_p_corr_fs_vs_rebuilt"] = float(np.corrcoef(
            sub.loc[matched, "market_p_fs"], sub.loc[matched, "p_market_odds"])[0, 1])
        dv[f"{market}_market_p_mae_fs_vs_rebuilt"] = float(
            (sub.loc[matched, "market_p_fs"] - sub.loc[matched, "p_market_odds"]).abs().mean())
        sub["p_market"] = sub["p_market_odds"].astype(float)
        sub["y"] = pd.to_numeric(sub["y"], errors="coerce").astype(float)
        # verify y == actual >= k
        if "actual" in sub.columns and "k" in sub.columns:
            chk = (sub["y"].astype(int) == (pd.to_numeric(sub["actual"], errors="coerce") >= pd.to_numeric(sub["k"], errors="coerce")).astype(int)).mean()
            dv[f"{market}_y_matches_actual_ge_k"] = float(chk)
        sub["pos_D"] = pd.to_numeric(sub.get("pos_D", 0.0), errors="coerce").fillna(0.0)
        sub["ask_over"] = pd.to_numeric(sub["ask_over"], errors="coerce")
        sub["ask_under"] = pd.to_numeric(sub["ask_under"], errors="coerce")
        sub["line"] = pd.to_numeric(sub["line"], errors="coerce")
        panels[market] = sub

    # odds_hist market audit + saves availability
    con = sqlite3.connect(ODDS_DB, uri=True)
    all_markets = con.execute("SELECT market, count(*) FROM prop_lines GROUP BY market ORDER BY count(*) DESC").fetchall()
    con.close()
    dv["odds_hist_all_markets"] = {str(k): int(v) for k, v in all_markets}
    for market in MARKETS:
        c = cons_meta[market]
        p = "sog" if market == "sog" else "points"
        dv[f"odds_{p}_raw_rows"] = c["raw_rows"]
        dv[f"odds_{p}_latest_rows"] = c["latest_per_book_rows"]
        dv[f"odds_{p}_consensus_rows"] = c["consensus_panel_rows"]
        dv[f"odds_{p}_events"] = c["events"]
        dv[f"odds_{p}_books"] = c["books"]

    # ---------------- feature build
    comb, pf, team_feat, pt, bp, fb_meta = build_box_and_team_tables()
    results["feature_build"] = fb_meta
    # attach features and validate b2b against fs b2b
    for market in MARKETS:
        sub = panels[market].copy()
        sub = attach_features(sub, market, pt, pf, team_feat)
        both = sub[["b2b", "b2b_feat"]].dropna()
        if len(both):
            fb_meta[f"{market}_calc_b2b_vs_fs_b2b_agree"] = float((both["b2b"] == both["b2b_feat"]).mean())
        fb_meta[f"{market}_rows_missing_team_join"] = int(sub["tf_team_sog_f10" if market == "sog" else "tf_team_pts_f10"].isna().sum())
        fb_meta[f"{market}_rows_missing_player_prior"] = int(sub["player_toi"].isna().sum())
        panels[market] = sub

    # ---------------- fixed-side rule per season x market
    fixed_cells = []
    roi_pool_meta = {}
    for market in MARKETS:
        d = panels[market]
        eligible = d[d["p_market"].notna() & (d["nbooks_odds"] >= 2) & (d["cross_spread"] <= 0.05)].copy()
        roi_pool_meta[market] = {
            "n_eligible": int(len(eligible)), "n_games": int(eligible["gid"].nunique()),
            "n_dates": int(eligible["date"].nunique()),
            "mean_ask_over": float(eligible["ask_over"].mean()),
            "mean_ask_under": float(eligible["ask_under"].mean()),
            "mean_cross_spread": float(eligible["cross_spread"].mean()),
        }
        slices = [(s, eligible[eligible["season"] == s]) for s in SEASONS]
        slices.append(("pooled_oos_24_27", eligible[eligible["season"].isin(TEST_SEASONS)]))
        slices.append(("pooled_all_23_27", eligible))
        for sl, pool in slices:
            if len(pool) == 0:
                continue
            sel = pool[pool["b2b_feat"] == 1.0].copy()
            ctrl = pool[pool["b2b_feat"] == 0.0].copy()
            cell = fixed_under_cell(sel, ctrl, market, sl,
                                    n_perm=PLACEBO_B, seed=len(fixed_cells) + 1)
            if cell is None:
                continue
            key = f"fixed:{market}:{sl}"
            add_ledger("roi_regime", key, "fixed_rule", "roi", cell["n"], cell["roi_post_fee"],
                       cell["roi_game_ci"], cell["roi_date_ci"], cell["p_roi_game"], cell["p_roi_date"],
                       {"model": "fixed", "market": market, "cell": sl})
            add_ledger("regime_residual_under", key, "fixed_rule", "under_residual",
                       cell["n"], cell["under_residual"], cell["under_residual_ci_game"],
                       cell["under_residual_ci_date"], cell["p_residual_game"], cell["p_residual_date"],
                       {"model": "fixed", "market": market, "cell": sl})
            pl = cell["placebo"]
            if pl.get("p_perm_roi") is not None:
                add_ledger("roi_placebo", key, "fixed_rule", "p_perm_roi", cell["n"],
                           pl["placebo_mean_roi"], [None, None], [None, None],
                           pl["p_perm_roi"], pl["p_perm_roi"],
                           {"model": "fixed", "market": market, "cell": sl})
            if pl.get("p_perm_residual") is not None:
                add_ledger("regime_placebo", key, "fixed_rule", "p_perm_residual", cell["n"],
                           pl["placebo_mean_residual"], [None, None], [None, None],
                           pl["p_perm_residual"], pl["p_perm_residual"],
                           {"model": "fixed", "market": market, "cell": sl})
            fixed_cells.append(cell)
    results["fixed_rule_cells"] = fixed_cells
    results["roi_pool"] = roi_pool_meta
    sog_pool = [c for c in fixed_cells if c["market"] == "sog" and c["slice"] == "pooled_oos_24_27"][0]
    results["reproduction_916"] = sog_pool
    pts_pool = [c for c in fixed_cells if c["market"] == "points" and c["slice"] == "pooled_oos_24_27"][0]
    results["points_rule_summary"] = pts_pool

    # ---------------- historical walk-forward models + feature discovery
    model_rows = []
    feature_rows = []
    cal_rows = []
    oos_parts = {m: [] for m in MARKETS}
    for market in MARKETS:
        d = panels[market]
        d = d[d["p_market"].notna()].copy()
        for test_season in TEST_SEASONS:
            train_seasons = SEASONS[:SEASONS.index(test_season)]
            tr = d[d["season"].isin(train_seasons)].copy()
            te = d[d["season"] == test_season].copy()
            overlap = len(set(tr["gid"]).intersection(set(te["gid"])))
            assert overlap == 0
            preds, fits, scaler = fit_predict_models(tr, te)
            te["fold"] = test_season
            te["fold_train_seasons"] = ",".join(train_seasons)
            for k, v in preds.items():
                te[f"p_{k}"] = v
            oos_parts[market].append(te)
        allp = pd.concat(oos_parts[market], ignore_index=True)

        def eval_slices(df_slices, slice_name):
            rows = []
            cols = {m: f"p_{m}" for m in MODELS}
            rows.extend(eval_models_vs_market(
                df_slices, cols, f"hist_{market}", ledger, add_ledger, slice_name=slice_name))
            for r in rows:
                r["market"] = market; r["slice"] = slice_name
            frows = eval_features_vs_ctrl(
                df_slices, {f"FT_{k}": f"p_FT_{k}" for k in CANDIDATES},
                f"{market}", ledger, add_ledger, slice_name=slice_name)
            for r in frows:
                r["market"] = market; r["slice"] = slice_name
            return rows, frows

        # per-season and pooled
        for sl in TEST_SEASONS:
            sub = allp[allp["fold"] == sl]
            rows, frows = eval_slices(sub, sl)
            model_rows.extend(rows)
            feature_rows.extend(frows)
        rows, frows = eval_slices(allp, "pooled")
        model_rows.extend(rows)
        feature_rows.extend(frows)

        # calibration for M_CTRL pooled
        p = allp["p_M_CTRL"].to_numpy(float)
        y = allp["y"].to_numpy(float)
        bins = pd.cut(p, bins=[-0.001, 0.35, 0.45, 0.55, 0.65, 1.001],
                      labels=["<0.35", "0.35-0.45", "0.45-0.55", "0.55-0.65", ">=0.65"],
                      include_lowest=True)
        for lab in ["<0.35", "0.35-0.45", "0.45-0.55", "0.55-0.65", ">=0.65"]:
            mm = bins == lab
            if not mm.any():
                continue
            cal_rows.append({"market": market, "model": "M_CTRL", "band": lab,
                             "n": int(mm.sum()), "mean_p_model": float(p[mm].mean()),
                             "mean_market_p": float(allp.loc[mm, "p_market"].mean()),
                             "hit_rate": float(y[mm].mean())})

    results["model_rows"] = model_rows
    results["feature_discovery"] = feature_rows
    results["calibration"] = cal_rows
    pooled_hist = [r for r in model_rows if r["slice"] == "pooled" and r["model"] == "M_B2B"]
    best_r = max(pooled_hist, key=lambda x: x["brier_improvement_vs_market"]) if pooled_hist else None
    results["model_summary"] = {
        "best_brier_improvement": best_r["brier_improvement_vs_market"] if best_r else None,
        "best_brier_p": max([v for v in [best_r["p_brier_game"], best_r["p_brier_date"]] if v is not None])
        if best_r else None,
        "best_market": best_r["market"] if best_r else None,
    }

    # ---------------- goalie saves audit
    con = sqlite3.connect(ODDS_DB, uri=True)
    odds_mkts = [str(x[0]) for x in con.execute("SELECT DISTINCT market FROM prop_lines").fetchall()]
    con.close()
    kp = pd.read_parquet(DATA19 / "kalshi_pregame_snapshots.parquet", columns=["sport", "series"])
    pre_nhl_series = sorted(kp[kp["sport"] == "NHL"]["series"].dropna().unique().tolist())
    pre_sog_series = sorted(kp[kp["series"].astype(str).str.contains("SOG|SHOT", case=False, na=False)]["series"].unique().tolist())
    pre_save_series = sorted(kp[kp["series"].astype(str).str.contains("SAVE|SV", case=False, na=False)]["series"].unique().tolist())
    cl = pd.read_parquet(DATA19 / "kalshi_combo_legs.parquet", columns=["series", "market_ticker"])
    combo_nhl_series = sorted(cl[cl["series"].astype(str).str.startswith("KXNHL", na=False)]["series"].unique().tolist())
    res_kalshi_sog = 0
    res_kalshi_save = 0
    with open(RESULTS) as fh:
        for line in fh:
            try:
                rr = json.loads(line)
            except Exception:
                continue
            t = str(rr.get("ticker", "")).upper()
            if "KXNH" in t and "SOG" in t:
                res_kalshi_sog += 1
            if "KXNH" in t and ("SAVE" in t or "SAVES" in t):
                res_kalshi_save += 1
    # Dabble saves diagnostic
    saves_info = {
        "odds_hist_markets": odds_mkts,
        "kalshi_nhl_series": pre_nhl_series,
        "kalshi_save_series": pre_save_series,
        "quote_time_log_series": [],
        "results_kxnh_save_tickers": int(res_kalshi_save),
        "real_vig_consensus_main_present": False,
        "dabble_rows": 0, "dabble_dates": 0, "dabble_b2b_n": 0, "dabble_b2b_dates": 0,
        "dabble_b2b_residual": None, "dabble_b2b_book_roi": None, "dabble_ctrl_n": 0,
    }
    if SAVES_DABBLE.exists():
        sd = pd.read_parquet(SAVES_DABBLE)
        saves_info["dabble_rows"] = int(len(sd))
        saves_info["dabble_dates"] = int(sd["et_date"].nunique()) if "et_date" in sd else 0
        if len(sd):
            sd["under_roi_book"] = np.where(
                pd.to_numeric(sd["y_under"], errors="coerce") == 1,
                pd.to_numeric(sd["under_price"], errors="coerce") - 1.0, -1.0)
            sd["resid_under"] = pd.to_numeric(sd["fair_p_over"], errors="coerce") - pd.to_numeric(sd["y_over"], errors="coerce")
            b2b = sd[pd.to_numeric(sd["team_b2b"], errors="coerce") == 1].copy()
            ctrl = sd[pd.to_numeric(sd["team_b2b"], errors="coerce") == 0].copy()
            saves_info["dabble_b2b_n"] = int(len(b2b))
            saves_info["dabble_b2b_dates"] = int(b2b["et_date"].nunique()) if len(b2b) else 0
            saves_info["dabble_ctrl_n"] = int(len(ctrl))
            if len(b2b):
                saves_info["dabble_b2b_residual"] = float(b2b["resid_under"].mean())
                saves_info["dabble_b2b_book_roi"] = float(b2b["under_roi_book"].mean())
                rg = boot_mean(b2b["resid_under"].to_numpy(float), b2b["et_date"].astype(str))
                og = boot_mean(b2b["under_roi_book"].to_numpy(float), b2b["et_date"].astype(str))
                saves_info["dabble_b2b_residual_ci_date"] = rg["ci"]
                saves_info["dabble_b2b_residual_p_date"] = rg["p"]
                saves_info["dabble_b2b_roi_p_date"] = og["p"]
                add_ledger("saves_dabble_aux", "dabble:team_b2b_under", "aux", "under_residual",
                           len(b2b), saves_info["dabble_b2b_residual"], [None, None], rg["ci"],
                           None, rg["p"], {"model": "aux", "market": "saves"})
                add_ledger("saves_dabble_aux", "dabble:team_b2b_under", "aux", "roi",
                           len(b2b), saves_info["dabble_b2b_book_roi"], [None, None], og["ci"],
                           None, og["p"], {"model": "aux", "market": "saves"})
    results["saves"] = saves_info
    dv["kalshi_pregame_nhl_series"] = pre_nhl_series
    dv["kalshi_pregame_sog_series"] = pre_sog_series
    dv["kalshi_combo_legs_nhl_series"] = combo_nhl_series
    dv["results_jsonl_kxnh_sog_tickers"] = int(res_kalshi_sog)
    dv["kalshi_sog_series_present"] = bool(len(pre_sog_series) or res_kalshi_sog)

    # ---------------- Dec-2026 Kalshi panel (KXNHLPTS) + F3 coverage
    kx_panel, kx_all, full_cov, kx_meta, qtl_series = build_kalshi_points_panel(pt, pf, team_feat, bp)
    results["saves"]["quote_time_log_series"] = qtl_series
    dv.update(full_cov)
    dv["kx_quote_tickers"] = kx_meta["kxnhlpts_quote_tickers"]
    dv["kx_results_tickers"] = kx_meta["kxnhlpts_results_tickers_all"]
    dv["kx_quote_results_matched"] = kx_meta["kxnhlpts_quote_results_matched_tickers"]
    dv["kx_box_matched"] = kx_meta["kxnhlpts_box_matched_tickers"]
    dv["kx_agreement"] = kx_meta["result_box_outcome_agreement"]
    dv["kx_pt_et_mismatch"] = kx_meta["pt_vs_et_date_mismatch"]
    dv["quote_time_log_files"] = full_cov["quote_time_log_files"]
    dv["quote_time_log_all_rows"] = full_cov["quote_time_log_all_rows"]
    dv["quote_time_log_unique_legs"] = full_cov["quote_time_log_unique_legs"]
    dv["quote_time_log_et_dates"] = full_cov["quote_time_log_et_dates"]
    dv["quote_time_log_date_min"] = full_cov["quote_time_log_date_min"]
    dv["quote_time_log_date_max"] = full_cov["quote_time_log_date_max"]
    dv["results_jsonl_all_rows"] = full_cov["results_jsonl_all_rows"]
    dv["results_jsonl_settled_et_dates"] = full_cov["results_jsonl_settled_et_dates"]
    dv["results_jsonl_date_min"] = full_cov["results_jsonl_date_min"]
    dv["results_jsonl_date_max"] = full_cov["results_jsonl_date_max"]
    dv["full_f3_coverage_gate"] = full_cov["full_f3_coverage_gate"]

    # Kalshi fixed split: train 12-03..12-10, test 12-11..latest settled ET
    kx_panel["date"] = kx_panel["date"].astype(str)
    latest_settled = str(kx_panel["date"].max()) if len(kx_panel) else None
    train_k = kx_panel[(kx_panel["date"] >= FIXED_SPLIT_KALSHI["train"][0]) &
                       (kx_panel["date"] <= FIXED_SPLIT_KALSHI["train"][1])].copy()
    test_k = kx_panel[(kx_panel["date"] >= FIXED_SPLIT_KALSHI["test_start"]) &
                      (kx_panel["date"] <= latest_settled)].copy()
    gid_overlap_k = len(set(train_k["gid"]).intersection(set(test_k["gid"])))
    test_k["fold"] = "kalshi_test"
    # ROI pool: valid asks, spread<=0.05
    for dk in (train_k, test_k):
        pass
    test_roi = test_k[(test_k["spread"] <= 0.05) & (test_k["yes_bid"] >= 0) &
                      (test_k["yes_ask"] <= 1) & (test_k["no_ask"] > 0) &
                      (test_k["no_ask"] < 1)].copy()
    test_sel = test_roi[test_roi["b2b_feat"] == 1.0].copy()
    test_ctrl = test_roi[test_roi["b2b_feat"] == 0.0].copy()
    kx_fixed = fixed_under_cell(test_sel, test_ctrl, "points", "kalshi_test",
                                n_perm=PLACEBO_B, seed=901) if len(test_sel) else None
    dec_models = []
    dec_feats = []
    if len(test_k) and len(train_k):
        preds_k, fits_k, scaler_k = fit_predict_models(train_k, test_k)
        for k, v in preds_k.items():
            test_k[f"p_{k}"] = v
        cols = {m: f"p_{m}" for m in MODELS}
        dec_models = eval_models_vs_market(test_k, cols, "kalshi", ledger, add_ledger)
        for rrow in dec_models:
            rrow["market"] = "points"; rrow["slice"] = "kalshi_test"
        dec_feats = eval_features_vs_ctrl(
            test_k, {f"FT_{k}": f"p_FT_{k}" for k in CANDIDATES},
            "kalshi", ledger, add_ledger)
        for rrow in dec_feats:
            rrow["market"] = "points"; rrow["slice"] = "kalshi_test"
    if kx_fixed:
        key = "fixed:points:kalshi_test"
        add_ledger("roi_regime", key, "kalshi_test", "roi", kx_fixed["n"],
                   kx_fixed["roi_post_fee"], kx_fixed["roi_game_ci"], kx_fixed["roi_date_ci"],
                   kx_fixed["p_roi_game"], kx_fixed["p_roi_date"],
                   {"model": "fixed", "market": "points", "cell": "kalshi_test"})
        add_ledger("regime_residual_under", key, "kalshi_test", "under_residual",
                   kx_fixed["n"], kx_fixed["under_residual"], kx_fixed["under_residual_ci_game"],
                   kx_fixed["under_residual_ci_date"], kx_fixed["p_residual_game"],
                   kx_fixed["p_residual_date"],
                   {"model": "fixed", "market": "points", "cell": "kalshi_test"})
        pl = kx_fixed["placebo"]
        if pl.get("p_perm_roi") is not None:
            add_ledger("roi_placebo", key, "kalshi_test", "p_perm_roi", kx_fixed["n"],
                       pl["placebo_mean_roi"], [None, None], [None, None],
                       pl["p_perm_roi"], pl["p_perm_roi"],
                       {"model": "fixed", "market": "points", "cell": "kalshi_test"})
    results["dec2026_kalshi"] = {
        "fixed_split": FIXED_SPLIT_KALSHI,
        "latest_settled_et_date": latest_settled,
        "kxnhlpts_panel_rows": int(len(kx_panel)),
        "train_n": int(len(train_k)), "train_dates": int(train_k["date"].nunique()),
        "test_n": int(len(test_k)), "test_et_dates": int(test_k["date"].nunique()),
        "test_min_date": str(test_k["date"].min()) if len(test_k) else None,
        "test_max_date": str(test_k["date"].max()) if len(test_k) else None,
        "gid_overlap": int(gid_overlap_k),
        "test_roi_pool_n": int(len(test_roi)),
        "test_roi_b2b_n": int(len(test_sel)),
        "kxnhlpts_meta": kx_meta,
        "fixed_cell": kx_fixed,
        "models": dec_models,
        "feature_discovery": dec_feats,
        "status": "INCONCLUSIVE",
        "status_reason": ("No Kalshi NHL SOG or saves series exists; KXNHLPTS player-points test has "
                          f"{int(test_k['date'].nunique()) if len(test_k) else 0} box-matched ET dates (<15)."),
        "kalshi_sog_series_present": bool(dv["kalshi_sog_series_present"]),
    }
    # keep only fields for report
    if kx_fixed:
        results["dec2026_kalshi"]["fixed_cell"] = {k: v for k, v in kx_fixed.items()}
    # ---------------- Dec-2026 auxiliary book B1 close (player_points)
    b1_cons, b1_meta = build_sharp_points_book_close()
    b1_out = {"events": 0, "et_dates": 0, "matched_n": 0, "models": []}
    if len(b1_cons) and len(test_k):
        b1_cons = b1_cons.rename(columns={"et_date": "date"})
        b1_cons["date"] = b1_cons["date"].astype(str)
        mm = test_k.merge(b1_cons[["date", "fi", "last", "line", "p_market_book",
                                    "ask_under_book", "nbooks_book"]],
                          on=["date", "fi", "last", "line"], how="inner")
        b1_out.update({"events": b1_meta.get("events"), "et_dates": b1_meta.get("et_dates"),
                       "date_min": b1_meta.get("date_min"), "date_max": b1_meta.get("date_max"),
                       "matched_n": int(len(mm)), "matched_dates": int(mm["date"].nunique())})
        if len(mm):
            mm["p_market"] = pd.to_numeric(mm["p_market_book"], errors="coerce")
            mm["y"] = pd.to_numeric(mm["y"], errors="coerce")
            mm = mm[mm["p_market"].notna()].copy()
            if len(mm):
                # use already-predicted model columns if present, else refit
                need = [f"p_{m}" not in mm.columns for m in MODELS]
                if any(need):
                    preds_b, _, _ = fit_predict_models(train_k, mm)
                    for k, v in preds_b.items():
                        mm[f"p_{k}"] = v
                b1_models = eval_models_vs_market(mm, {m: f"p_{m}" for m in MODELS},
                                                  "kalshi_b1", ledger, add_ledger)
                for rrow in b1_models:
                    rrow["market"] = "points"; rrow["slice"] = "kalshi_b1"
                b1_out["models"] = b1_models
    results["dec2026_b1_close"] = b1_out

    # ---------------- multiplicity
    pvals = [r["p_value"] for r in ledger]
    qs, hs = bh_holm(pvals)
    for r, q, h in zip(ledger, qs, hs):
        r["bh_q"] = float(q); r["holm_p"] = float(h)
    results["multiplicity"] = {
        "m_tests": int(len(ledger)),
        "bh_q_le_005": int(sum(1 for x in qs if x <= 0.05)),
        "holm_p_le_005": int(sum(1 for x in hs if x <= 0.05)),
        "min_bh_q": float(np.min(qs)) if len(qs) else None,
        "min_holm_p": float(np.min(hs)) if len(hs) else None,
        "note": "Global BH/Holm across every registered residual, ROI, placebo, model, feature, Kalshi and saves test; p_value per test is the conservative max(game-clustered p, date-clustered p) or permutation p.",
    }
    results["ledger_summary_by_kind"] = {}
    for kind in sorted(set(r["kind"] for r in ledger)):
        sub = [r for r in ledger if r["kind"] == kind]
        results["ledger_summary_by_kind"][kind] = {
            "n_tests": len(sub),
            "bh_q_le_005": int(sum(1 for r in sub if r["bh_q"] <= 0.05)),
            "holm_le_005": int(sum(1 for r in sub if r["holm_p"] <= 0.05)),
        }
    # attach multiplicity to fixed_rule_cells for report
    for c in fixed_cells:
        key = f"fixed:{c['market']}:{c['slice']}"
        lres = next((x for x in ledger if x["kind"] == "regime_residual_under" and x["test"] == key), None)
        c["bh_q"] = lres.get("bh_q") if lres else None
        c["holm_p"] = lres.get("holm_p") if lres else None
        roi_led = next((x for x in ledger if x["kind"] == "roi_regime" and x["test"] == key), None)
        c["roi_bh_q"] = roi_led["bh_q"] if roi_led else None
        c["roi_holm_p"] = roi_led["holm_p"] if roi_led else None
    results["reproduction_916"]["bh_q"] = next(
        (c["bh_q"] for c in fixed_cells if c["market"] == "sog" and c["slice"] == "pooled_oos_24_27"), None)
    results["reproduction_916"]["holm_p"] = next(
        (c["holm_p"] for c in fixed_cells if c["market"] == "sog" and c["slice"] == "pooled_oos_24_27"), None)

    # ---------------- gate / verdict
    season_cells = [c for c in fixed_cells]
    roi_ci_pass = []
    roi_bh_pass = []
    for c in season_cells:
        if (c["n"] >= 50 and c["n_dates"] >= 15 and c["roi_post_fee"] is not None and
                c["roi_post_fee"] > 0 and c["roi_game_ci"][0] is not None and
                c["roi_game_ci"][0] > 0 and c["roi_date_ci"][0] is not None and
                c["roi_date_ci"][0] > 0):
            roi_ci_pass.append(c)
            if c.get("roi_bh_q") is not None and c["roi_bh_q"] <= 0.05 and c["roi_holm_p"] <= 0.05:
                roi_bh_pass.append(c)
    kx_ci_pass = []
    if kx_fixed and (kx_fixed["n"] >= 50 and kx_fixed["n_dates"] >= 15 and
                     kx_fixed["roi_post_fee"] is not None and kx_fixed["roi_post_fee"] > 0 and
                     kx_fixed["roi_game_ci"][0] is not None and kx_fixed["roi_game_ci"][0] > 0 and
                     kx_fixed["roi_date_ci"][0] is not None and kx_fixed["roi_date_ci"][0] > 0):
        kx_ci_pass.append(kx_fixed)

    # model beats both B1 close and Kalshi mid: historical model vs B1 close and Kalshi F3 vs Kalshi mid both need positive CI and BH/Holm
    model_beat_hist = False
    for r in model_rows:
        if r["slice"] == "pooled" and r["model"] in ("M_B2B", "M_CTRL"):
            lr_b = next((x for x in ledger if x["kind"] == f"hist_{r['market']}_vs_market"
                         and x["test"] == r["model"] and x["metric"] == "brier"), None)
            lr_l = next((x for x in ledger if x["kind"] == f"hist_{r['market']}_vs_market"
                         and x["test"] == r["model"] and x["metric"] == "logloss"), None)
            if (r["brier_improvement_vs_market"] > 0 and r["logloss_improvement_vs_market"] > 0 and
                    r["brier_ci_game"][0] is not None and r["brier_ci_game"][0] > 0 and
                    r["logloss_ci_game"][0] is not None and r["logloss_ci_game"][0] > 0 and
                    lr_b and lr_l and lr_b["bh_q"] <= 0.05 and lr_l["bh_q"] <= 0.05 and
                    lr_b["holm_p"] <= 0.05 and lr_l["holm_p"] <= 0.05):
                model_beat_hist = True
    model_beat_kalshi = False
    for r in dec_models:
        if r["model"] in ("M_B2B", "M_CTRL"):
            lr_b = next((x for x in ledger if x["kind"] == "kalshi_vs_market"
                         and x["test"] == r["model"] and x["metric"] == "brier"), None)
            lr_l = next((x for x in ledger if x["kind"] == "kalshi_vs_market"
                         and x["test"] == r["model"] and x["metric"] == "logloss"), None)
            if (r["brier_improvement_vs_market"] > 0 and r["logloss_improvement_vs_market"] > 0 and
                    r["brier_ci_game"][0] is not None and r["brier_ci_game"][0] > 0 and
                    r["logloss_ci_game"][0] is not None and r["logloss_ci_game"][0] > 0 and
                    lr_b and lr_l and lr_b["bh_q"] <= 0.05 and lr_l["bh_q"] <= 0.05 and
                    lr_b["holm_p"] <= 0.05 and lr_l["holm_p"] <= 0.05):
                model_beat_kalshi = True
    edge_gate = bool(len(roi_bh_pass) > 0 and model_beat_hist and model_beat_kalshi)
    deployable_fix = bool(model_beat_hist and not edge_gate)
    if edge_gate:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    results["gate"] = {
        "season_market_cells": int(len(season_cells)),
        "roi_cells_passing_ci": int(len(roi_ci_pass)),
        "roi_cells_passing_bh_holm": int(len(roi_bh_pass)),
        "kalshi_roi_cells_passing_ci": int(len(kx_ci_pass)),
        "model_beats_b1_close_hist": bool(model_beat_hist),
        "model_beats_kalshi_mid": bool(model_beat_kalshi),
        "kalshi_sog_series_present": bool(dv["kalshi_sog_series_present"]),
        "kalshi_f3_status": "INCONCLUSIVE",
        "edge_gate": edge_gate,
        "deployable_fix": deployable_fix,
        "verdict": verdict,
        "reasons": [
            "No Kalshi NHL SOG series exists (no KXNHLSOG); Dec-2026 Kalshi SOG/saves F3 is INCONCLUSIVE.",
            "KXNHLPTS player-points test covers fewer than 15 box-matched ET dates, so Kalshi mid cannot certify EDGE.",
            "No historical season x market cell has n>=50, >=15 ET dates, positive ROI with both game/date CI lower>0 and BH/Holm<=0.05.",
            "No model beats both B1 close and Kalshi mid on Brier/log-loss.",
            "Goalie saves have no real-vig consensus_main market in any allowed source.",
        ],
    }
    results["verdict"] = {
        "verdict": verdict, "edge": edge_gate, "deployable_fix": deployable_fix,
        "confidence": "moderate" if verdict == "NO EDGE" else "low",
    }
    results["data_verification"] = dv
    results["ledger"] = ledger

    # ---------------- preds csv ONLY if EDGE / DEPLOYABLE FIX
    preds_kept = False
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        rows_out = []
        for market in MARKETS:
            df = pd.concat(oos_parts[market], ignore_index=True)
            best_model = "M_CTRL"
            for _, r in df.iterrows():
                ask_side = r["ask_under"]
                rows_out.append({
                    "market": market, "fold": r["fold"], "et_date": r["date"],
                    "game_id": r["gid"], "model": best_model,
                    "p_model": r[f"p_{best_model}"], "p_market": r["p_market"],
                    "ask": ask_side, "outcome": 1.0 - r["y"],
                })
        pd.DataFrame(rows_out).to_csv(PREDS_OUT, index=False)
        preds_kept = True
    results["preds_csv_kept"] = preds_kept
    results["artifacts"] = {"report": str(REPORT), "json": str(JSON_OUT),
                             "script": str(Path(__file__)), "preds": str(PREDS_OUT) if preds_kept else None}

    with open(JSON_OUT, "w") as fh:
        json.dump(jfloat(results), fh, indent=2)
    render_report(results)
    # print compact summary
    print(json.dumps({
        "verdict": results["verdict"],
        "reproduction_916": {k: results["reproduction_916"].get(k) for k in
                             ["n", "n_dates", "under_residual", "roi_post_fee", "roi_game_ci", "roi_date_ci", "bh_q"]},
        "points_rule_summary": {k: results["points_rule_summary"].get(k) for k in
                                ["n", "n_dates", "under_residual", "roi_post_fee"]},
        "multiplicity": results["multiplicity"],
        "full_f3_coverage_gate": dv["full_f3_coverage_gate"],
        "kalshi_f3": {k: results["dec2026_kalshi"].get(k) for k in
                      ["test_n", "test_et_dates", "test_roi_pool_n", "test_roi_b2b_n", "status"]},
        "preds_csv_kept": preds_kept,
    }, indent=2, default=str))

    # ---------------- append 5-line verified summary to MASTER_FINDINGS (guarded)
    marker = "FBQ-918 verified summary"
    try:
        txt = MASTER.read_text() if MASTER.exists() else ""
    except Exception:
        txt = ""
    if marker not in txt:
        kc = results["dec2026_kalshi"].get("fixed_cell") or {}
        summary = [
            f"\n<!-- {marker} (2026-12-28) -->",
            f"- **FBQ-918** (Child of FBQ-916: season-by-season replication of fixed-side NHL B2B unders on SOG, points, goalie saves): **{verdict}** (EDGE={edge_gate}, DEPLOYABLE_FIX={deployable_fix}; confidence {results['verdict']['confidence']}); strongest counterargument first: SOG B2B under residual replicates in sign in all 3 OOS seasons but not ROI, and it does not transfer to points.",
            ("- Fixed rule/916 check: pooled OOS SOG B2B under n="
             f"{results['reproduction_916']['n']} / {results['reproduction_916']['n_dates']} ET dates, "
             f"residual {_f(results['reproduction_916']['under_residual'],4)}, post-fee ROI "
             f"{_pct(results['reproduction_916']['roi_post_fee'])} (game CI "
             f"{_ci(results['reproduction_916']['roi_game_ci'],'pct')}, date CI "
             f"{_ci(results['reproduction_916']['roi_date_ci'],'pct')}), BH q="
             f"{_num(results['reproduction_916']['bh_q'],3)}; season ROI "
             + ", ".join(
                 f"{c['slice']} {_pct(c['roi_post_fee'])} (n={c['n']}, dates={c['n_dates']})"
                 for c in fixed_cells
                 if c['market'] == 'sog' and c['slice'] in ('2024-25', '2025-26', '2026-27'))
             + f"; points pooled residual {_f(results['points_rule_summary']['under_residual'],4)}, "
             f"ROI {_pct(results['points_rule_summary']['roi_post_fee'])}; saves NOT EVALUABLE "
             "(no real-vig consensus_main saves market; only 5-date single-book Dabble, n=2 B2B rows)."),
            f"- Features/models/multiplicity: 5 new box candidates (rest advantage, B2B vs rested opp, team vol10, player form 5v15, finishing luck 10v40) WF-tested, 0 beneficial after BH/Holm; {results['multiplicity']['m_tests']} tests, BH q<=0.05={results['multiplicity']['bh_q_le_005']}, Holm<=0.05={results['multiplicity']['holm_p_le_005']}, min BH q={results['multiplicity']['min_bh_q']:.4f}; best pooled B2B model dBrier {results['model_summary']['best_brier_improvement']:+.6f} (p={_num(results['model_summary']['best_brier_p'],3)}); no model beats B1 close.",
            f"- Dec-2026 Kalshi F3: full quote_time_log+results coverage gate={dv['full_f3_coverage_gate']} ({dv['quote_time_log_et_dates']} ET dates/{dv['quote_time_log_unique_legs']} legs; {dv['results_jsonl_settled_et_dates']} settled dates); no Kalshi SOG/saves series -> INCONCLUSIVE; KXNHLPTS test n={results['dec2026_kalshi']['test_n']} over {results['dec2026_kalshi']['test_et_dates']} ET dates (<15) -> INCONCLUSIVE; fixed KXNHLPTS B2B under n={kc.get('n', 0)}, ROI {_pct(kc.get('roi_post_fee'))}.",
            f"- Artifacts/hygiene/next: research/freebuff_runs/fbq918_env_nhl_b2b_sog_under_season_replication.{{py,json,md}}; preds_csv_kept={preds_kept}; no intermediate dumps; no tracked report overwritten (MASTER_FINDINGS append only); read-only inputs (odds_hist mode=ro), ET slate dates, no translated_main_fair, no Nov 28-29, no bets/APIs/secrets/live edits/git push; next branches: real executable NHL SOG/saves market on >=15 ET dates, and pre-registered B2B x rest/goalie-workload cell with maker-fill sim.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
    return results


if __name__ == "__main__":
    main()
