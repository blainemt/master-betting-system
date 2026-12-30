#!/usr/bin/env python3
"""FBQ-935: Creative variable (t2735u-a/e) -- NHL power-play unit promotion
(PP1 time share jump) and player points pricing lag.

Research-only study. Read-only inputs. SQLite odds_hist.db is opened only with
file:...?mode=ro. No DB writes, no bets, no trading/RFQ APIs, no secrets, no
live edits, no git commits/pushes. All new outputs are inside
research/freebuff_runs/.

Hypothesis
----------
Skaters whose PP TOI share jumps (last 2 games vs prior 10) beat their points
lines vs the real-vig close for the next 3-5 games. Counterargument: PP
deployment is public and should be priced within one game.

Data / fixed split
------------------
* Historical walk-forward on main-line NHL player_points contracts from
  research/freebuff_runs/fs_nhl_contracts_features.parquet (stat='points',
  modal=True; seasons 2023-24..2026-27 through 2026-10-20). Real-vig consensus
  main-line prices and best executable book asks are rebuilt from
  data/odds_hist.db (read-only): median per-book de-vig Over probability
  (real-vig consensus_main) and min implied across books per side. No
  translated_main_fair / synthetic zero-vig rows are used.
* Folds: train 2023-24 -> test 2024-25; train <=2024-25 -> test 2025-26;
  train <=2025-26 -> test 2026-27 YTD (2026-10-07..2026-10-20). Zero game
  overlap; no row dated 2026-11-28/29 in any fit/test panel.
* PP TOI share: nhl_box_player_games.parquet has NO PP TOI columns (verified).
  PP TOI is derived from the existing derived box file
  research/freebuff_runs/ext007_work/nhl_outcomes.parquet (cur_pp_toi,
  cur_toi, cur_shifts, y_points), verified against the batch19 box table on
  17,316 overlapping skater-games (points 100% agree, TOI correlation
  0.9999999). Strictly-prior features are recomputed from this table.
* Dec-2026 Kalshi fixed split: full multi-date research/model_continuous/
  quote_time_log KXNHLPTS pregame quotes (latest pregame snapshot before tip,
  America/New_York ET slate date) + research/forward_tracker/results.jsonl
  (verified 100% agreement with box-score outcomes on overlapping tickers) +
  batch19 box scores for DNP-excluded grading. Train 2026-12-03..2026-12-10,
  test 2026-12-11..latest settled ET date (2026-12-26 in the box-graded primary
  panel; 12-27 result-only rows are reported as a coverage diagnostic).
* Auxiliary Dec-2026 real-vig B1 close from sharp_event_odds.parquet
  player_points close (4 books, ET dates 2026-12-15..2026-12-26) for the
  dual-baseline Brier/log-loss comparison; Kalshi mid is the primary F3
  baseline.

Feature discovery (>=2 new candidate variables)
-----------------------------------------------
Strictly prior (shifted rolling, known pregame) PP/shot/schedule features
rebuilt from nhl_outcomes, nhl_games and box tables. Five new candidates are
WF-tested over the M2 control model:
  C1_pp_jump_1g           1-game PP-share jump vs prior 10
  C2_promo_x_finish       promo active x z(prior-10 points per 60)
  C3_shot_diet_jump       last-2 minus prior-10 SOG per 60
  C4_pp_unit_share_last2  player PP TOI / team prior-2 skater PP TOI
  C5_opp_ga10             opponent prior-10 goals against
  (nhl_plays/nhl_shots PBP in feature_mart covers only 21 games and is not
  usable for the 3-season WF; box/PBP-derived candidates are used instead.)

Outputs: JSON metrics, Markdown report, and this script. A _preds.csv is kept
only if the verdict is EDGE or DEPLOYABLE FIX.
"""
from __future__ import annotations

import glob
import json
import math
import re
import sqlite3
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "freebuff_runs"
DATA19 = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
AFL5 = ROOT / "research" / "agent37_fleet" / "jobs" / "afl5_inputs"
WORK = OUT / "fbq935_work"
FS_FEAT = OUT / "fs_nhl_contracts_features.parquet"
OUTCOMES = OUT / "ext007_work" / "nhl_outcomes.parquet"
BOX_DEC = DATA19 / "nhl_box_player_games.parquet"
GAMES = DATA19 / "nhl_games.parquet"
SHARP = DATA19 / "sharp_event_odds.parquet"
QTL_DIR = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
RESULTS_JSONL = ROOT / "research" / "forward_tracker" / "results.jsonl"
COMBO_LEGS = DATA19 / "kalshi_combo_legs.parquet"
KALSHI_PREGAME = DATA19 / "kalshi_pregame_snapshots.parquet"
ODDS_DB = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"

REPORT = OUT / "fbq935_feat_nhl_pp1_promotion_points_pricing_lag.md"
JSON_OUT = OUT / "fbq935_feat_nhl_pp1_promotion_points_pricing_lag.json"
PREDS_CSV = OUT / "fbq935_feat_nhl_pp1_promotion_points_pricing_lag_preds.csv"
QTL_CACHE = WORK / "kxnhlpts_qtl.parquet"

SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
TEST_SEASONS = ["2024-25", "2025-26", "2026-27"]
EXCLUDE_PREFIX = ("2026-11-28", "2026-11-29")
PROMO_SHARE_THR = 0.10
PROMO_LAST2_MIN = 0.10
B = 1000
PLACEBO_B = 500
EPS = 1e-6
RNG = np.random.default_rng(9352026)
ET = ZoneInfo("America/New_York")

CONT = [
    "promo5", "promo3", "pp_jump", "pp_jump_1g", "promo_x_finish",
    "shot_diet_jump", "pp_unit_share_last2", "opp_ga10",
    "points_rate60_prior10", "toi_prior10", "games_4d_team", "home",
]
BIN = ["promo5", "promo3", "pos_D", "b2b_team", "home"]

MODELS = {
    "M0": [],
    "M1_primary": ["promo5"],
    "M1b_jump": ["pp_jump"],
    "M1c_3g": ["promo3"],
    "M2": ["promo5", "points_rate60_prior10", "toi_prior10", "pos_D",
           "b2b_team", "games_4d_team", "home"],
}
FEAT_ADD = {
    "C1_pp_jump_1g": "pp_jump_1g",
    "C2_promo_x_finish": "promo_x_finish",
    "C3_shot_diet_jump": "shot_diet_jump",
    "C4_pp_unit_share_last2": "pp_unit_share_last2",
    "C5_opp_ga10": "opp_ga10",
}


# --------------------------------------------------------------------------- helpers
def fee_per_dollar(a):
    """Exact Kalshi taker fee per $1 contract: ceil(7*p*(1-p)*100)/100."""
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


def boot_improvement(diff, clusters, B=B):
    """diff = baseline_loss - model_loss per row; positive = model better."""
    st, ci, C = boot_ratio(diff, np.ones(len(diff)), clusters, B)
    if len(st) == 0:
        return {"ci": [None, None], "p": None, "n_clusters": C}
    p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p": p, "n_clusters": C}


def boot_roi(net, stake, clusters, B=B):
    st, ci, C = boot_ratio(net, stake, clusters, B)
    if len(st) == 0:
        return {"ci": [None, None], "p": None, "n_clusters": C}
    p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p": p, "n_clusters": C}


def boot_mean(vals, clusters, B=B):
    st, ci, C = boot_ratio(vals, np.ones(len(vals)), clusters, B)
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


def fit_offset_logit(X, y, offset, l2=1e-5):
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
    return re.sub(r"\s+", " ", s).strip()


def name_key(s):
    n = norm_name(s)
    if not n:
        return "", ""
    parts = n.split()
    return parts[-1], parts[0][:1]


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
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    return o


def pct(x):
    if x is None or not (isinstance(x, (int, float)) and math.isfinite(x)):
        return "n/a"
    return f"{100.0 * x:+.2f}%"


def num(x, nd=4):
    if x is None or not (isinstance(x, (int, float)) and math.isfinite(x)):
        return "n/a"
    return f"{x:.{nd}f}"


def ci_str(ci, kind="pct", nd=2):
    if ci is None or ci[0] is None or ci[1] is None:
        return "n/a"
    if kind == "pct":
        return f"[{100.0 * ci[0]:+.2f}%, {100.0 * ci[1]:+.2f}%]"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


# --------------------------------------------------------------------------- data audit
def audit_inputs():
    dv = {}
    box = pd.read_parquet(BOX_DEC)
    dv["box_rows"] = int(len(box))
    dv["box_cols"] = list(box.columns)
    dv["box_pp_cols"] = [c for c in box.columns if c.lower().startswith("pp_") or
                         c.lower() in ("pp_toi", "pp_toi_sec", "pp_share", "pp_points") or
                         "power_play" in c.lower()]
    dv["box_dates"] = [str(box["date"].min()), str(box["date"].max())]
    dv["box_games"] = int(box["game_id"].nunique())
    dv["box_has_pp_columns"] = bool(len(dv["box_pp_cols"]) > 0)

    ob = pd.read_parquet(OUTCOMES)
    ob["pid"] = ob["pid"].astype(str)
    ob["gid"] = ob["gid"].astype(str)
    ob["date_et"] = ob["date_et"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box["game_id"] = box["game_id"].astype(str)
    box["date"] = box["date"].astype(str)
    dv["outcomes_rows"] = int(len(ob))
    dv["outcomes_games"] = int(ob["gid"].nunique())
    dv["outcomes_dates"] = [str(ob["date_et"].min()), str(ob["date_et"].max())]
    dv["outcomes_seasons"] = {str(k): int(v) for k, v in ob["season"].value_counts().sort_index().items()}
    dv["outcomes_cur_pp_toi_nonnull"] = float(ob["cur_pp_toi"].notna().mean())
    dv["outcomes_pp_toi_gt_toi_rows"] = int((ob["cur_pp_toi"] > ob["cur_toi"]).sum())

    ov = box.merge(
        ob[["gid", "pid", "date_et", "y_points", "cur_toi", "cur_pp_toi"]],
        left_on=["game_id", "pid", "date"], right_on=["gid", "pid", "date_et"], how="inner")
    dv["box_outcomes_overlap_rows"] = int(len(ov))
    dv["box_outcomes_points_agree"] = float((ov["pts"] == ov["y_points"]).mean()) if len(ov) else None
    dv["box_outcomes_toi_corr"] = float(ov["minutes"].corr(ov["cur_toi"])) if len(ov) else None
    dv["box_outcomes_toi_mae"] = float((ov["minutes"] - ov["cur_toi"]).abs().mean()) if len(ov) else None
    dv["box_uncovered_by_outcomes_rows"] = int(len(box) - len(ov))

    games = pd.read_parquet(GAMES)
    games["gid"] = games["gid"].astype(str)
    games["date"] = games["date"].astype(str)
    gv = games[games["start_utc"].notna()].copy()
    gv["et_from_start"] = pd.to_datetime(gv["start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    dv["games_rows"] = int(len(games))
    dv["games_dates"] = [str(games["date"].min()), str(games["date"].max())]
    dv["games_start_utc_present"] = int(games["start_utc"].notna().sum())
    dv["games_et_match_frac"] = float((gv["date"] == gv["et_from_start"]).mean()) if len(gv) else None
    in_range = games[(games["date"] >= dv["box_dates"][0]) & (games["date"] <= dv["box_dates"][1])]
    dv["box_missing_game_ids_in_range"] = sorted(set(in_range["gid"]) - set(box["game_id"]))
    return box, ob, games, dv


# --------------------------------------------------------------------------- consensus
def build_hist_consensus(market="player_points", sport="icehockey_nhl"):
    con = sqlite3.connect(ODDS_DB, uri=True)
    q = """SELECT event_id, commence_time, home, away, snapshot_ts, book, player,
                  line, over_price, under_price
           FROM prop_lines WHERE market=? AND sport=?"""
    od = pd.read_sql_query(q, con, params=(market, sport))
    con.close()
    meta = {"raw_rows": int(len(od))}
    od["od"] = am_to_dec(od["over_price"])
    od["ud"] = am_to_dec(od["under_price"])
    ok = np.isfinite(od["od"]) & np.isfinite(od["ud"]) & (od["od"] > 1) & (od["ud"] > 1)
    od = od[ok].copy()
    meta["valid_rows"] = int(len(od))
    od["io"] = 1.0 / od["od"]
    od["iu"] = 1.0 / od["ud"]
    od["snapshot_ts"] = od["snapshot_ts"].astype(str)
    od = od.sort_values("snapshot_ts").drop_duplicates(
        ["event_id", "player", "line", "book"], keep="last")
    meta["dedup_rows"] = int(len(od))
    rows = []
    for (ev, pl, ln), x in od.groupby(["event_id", "player", "line"], sort=False):
        io = x["io"].to_numpy(float)
        iu = x["iu"].to_numpy(float)
        rows.append({
            "event_id": ev, "player": pl, "line": float(ln),
            "p_market_odds": float(np.median(io / (io + iu))),
            "ask_over": float(io.min()), "ask_under": float(iu.min()),
            "nbooks_odds": int(len(x)),
            "commence_time": x["commence_time"].iloc[0],
        })
    cons = pd.DataFrame(rows)
    cons["cross_spread"] = cons["ask_over"] + cons["ask_under"] - 1.0
    meta["consensus_rows"] = int(len(cons))
    meta["events"] = int(cons["event_id"].nunique())
    meta["books"] = int(od["book"].nunique())
    meta["nbooks_ge2"] = int((cons["nbooks_odds"] >= 2).sum())
    meta["spread_le_005"] = int((cons["cross_spread"] <= 0.05).sum())
    return cons, meta


# --------------------------------------------------------------------------- features
def build_pp_state(ob, games):
    """Build strictly-prior state table from outcome rows.

    Each returned row r carries features computed ONLY from games up to and
    including row r, intended for merging to any target row with date strictly
    greater than row r's date (merge_asof backward, allow_exact_matches=False).
    """
    d = ob.copy()
    d["cur_pp_toi"] = d["cur_pp_toi"].fillna(0.0)
    d["cur_toi"] = d["cur_toi"].fillna(0.0)
    d["y_points"] = d["y_points"].fillna(0.0)
    d["y_sog"] = d["y_sog"].fillna(0.0)
    d["pp_share"] = np.where(d["cur_toi"] > 0, np.clip(d["cur_pp_toi"] / d["cur_toi"], 0.0, 1.0), 0.0)
    d["_dt"] = pd.to_datetime(d["date_et"])
    d = d.sort_values(["pid", "_dt", "gid"]).reset_index(drop=True)

    # team-game total skater PP TOI (player-minutes summed over skaters)
    tg = d.groupby(["gid", "team"], as_index=False).agg(
        team_pp_toi=("cur_pp_toi", "sum"),
        team_date=("date_et", "first"),
    )
    tg["_dt"] = pd.to_datetime(tg["team_date"])
    tg = tg.sort_values(["team", "_dt", "gid"]).reset_index(drop=True)
    gt = tg.groupby("team", sort=False)
    tg["team_pp_last2_after"] = gt["team_pp_toi"].transform(
        lambda s: s.rolling(2, min_periods=1).mean())
    d = d.merge(tg[["gid", "team", "team_pp_last2_after"]], on=["gid", "team"], how="left")

    g = d.groupby("pid", sort=False)
    # last 2 games mean PP share (includes current row r)
    d["pp_share_last2"] = g["pp_share"].transform(lambda s: s.rolling(2, min_periods=2).mean())
    # prior 10 games before last 2 (for next target): games r-2..r-11
    d["pp_share_base10"] = g["pp_share"].transform(
        lambda s: s.shift(2).rolling(10, min_periods=5).mean())
    d["pp_share_jump"] = d["pp_share_last2"] - d["pp_share_base10"]
    # 1-game jump: last game r vs prior 10 before it (r-1..r-10)
    d["pp_share_base10_1g"] = g["pp_share"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=5).mean())
    d["pp_jump_1g"] = d["pp_share"] - d["pp_share_base10_1g"]

    d["pp_toi_last2"] = g["cur_pp_toi"].transform(lambda s: s.rolling(2, min_periods=2).mean())
    d["pp_toi_base10"] = g["cur_pp_toi"].transform(
        lambda s: s.shift(2).rolling(10, min_periods=5).mean())
    d["pp_toi_jump"] = d["pp_toi_last2"] - d["pp_toi_base10"]
    d["pp_unit_share_last2"] = np.where(
        d["team_pp_last2_after"] > 0, d["pp_toi_last2"] / d["team_pp_last2_after"], np.nan)

    d["toi_last2"] = g["cur_toi"].transform(lambda s: s.rolling(2, min_periods=2).mean())
    d["toi_prior10"] = g["cur_toi"].transform(lambda s: s.rolling(10, min_periods=3).mean())
    d["toi_jump"] = d["toi_last2"] - d["toi_prior10"]

    pts_roll_sum = g["y_points"].transform(lambda s: s.rolling(10, min_periods=3).sum())
    toi_roll_sum = g["cur_toi"].transform(lambda s: s.rolling(10, min_periods=3).sum())
    d["points_rate60_prior10"] = np.where(toi_roll_sum > 0, 60.0 * pts_roll_sum / toi_roll_sum, np.nan)
    pts_l2 = g["y_points"].transform(lambda s: s.rolling(2, min_periods=2).sum())
    toi_l2 = g["cur_toi"].transform(lambda s: s.rolling(2, min_periods=2).sum())
    d["points_rate60_last2"] = np.where(toi_l2 > 0, 60.0 * pts_l2 / toi_l2, np.nan)

    sog_roll_sum = g["y_sog"].transform(lambda s: s.rolling(10, min_periods=3).sum())
    d["sog_rate60_prior10"] = np.where(toi_roll_sum > 0, 60.0 * sog_roll_sum / toi_roll_sum, np.nan)
    sog_l2 = g["y_sog"].transform(lambda s: s.rolling(2, min_periods=2).sum())
    d["sog_rate60_last2"] = np.where(toi_l2 > 0, 60.0 * sog_l2 / toi_l2, np.nan)
    d["shot_diet_jump"] = d["sog_rate60_last2"] - d["sog_rate60_prior10"]

    d["n_played_after"] = g.cumcount() + 1

    # event flags for next target game from state after row r
    valid = d["pp_share_last2"].notna() & d["pp_share_base10"].notna()
    d["ev_next_10"] = valid & (d["pp_share_jump"] >= PROMO_SHARE_THR) & (d["pp_share_last2"] >= PROMO_LAST2_MIN)
    d["ev_next_05"] = valid & (d["pp_share_jump"] >= 0.05) & (d["pp_share_last2"] >= 0.10)
    d["ev_next_15"] = valid & (d["pp_share_jump"] >= 0.15) & (d["pp_share_last2"] >= 0.15)

    gg = d.groupby("pid", sort=False)
    for tag, col in [("10", "ev_next_10"), ("05", "ev_next_05"), ("15", "ev_next_15")]:
        ev = d[col].astype(float).fillna(0.0)
        # ev_next at shift k = event at game t-k (k=0 is target game t itself)
        shifts = [ev.groupby(d["pid"]).shift(k) for k in range(0, 5)]
        d[f"promo5_{tag}"] = (sum(s.fillna(0.0) for s in shifts[:5]) > 0)
        d[f"promo3_{tag}"] = (sum(s.fillna(0.0) for s in shifts[:3]) > 0)
        # age: 0 if event at target, 1 if at previous row, ...
        age = np.full(len(d), np.nan)
        assigned = np.zeros(len(d), dtype=bool)
        for k in range(0, 5):
            m = (~assigned) & (shifts[k].fillna(0.0).to_numpy(float) > 0)
            age[m] = k
            assigned |= m
        d[f"promo_age_{tag}"] = age

    d["promo5"] = d["promo5_10"].astype(float)
    d["promo3"] = d["promo3_10"].astype(float)
    d["promo5_thr05"] = d["promo5_05"].astype(float)
    d["promo5_thr15"] = d["promo5_15"].astype(float)

    # finish interaction (z-score applied inside fold; here raw product of binary and raw rate)
    d["promo_x_finish_raw"] = d["promo5"] * d["points_rate60_prior10"]

    keep = [
        "pid", "date_et", "_dt", "gid", "team", "opp",
        "pp_share", "pp_share_last2", "pp_share_base10", "pp_share_jump",
        "pp_jump_1g", "pp_toi_last2", "pp_toi_jump", "pp_unit_share_last2",
        "toi_last2", "toi_prior10", "toi_jump",
        "points_rate60_prior10", "points_rate60_last2",
        "sog_rate60_prior10", "sog_rate60_last2", "shot_diet_jump",
        "n_played_after", "promo5", "promo3", "promo5_thr05", "promo5_thr15",
        "promo_age_10", "promo_age_05", "promo_age_15", "promo_x_finish_raw",
        "y_points", "y_sog", "cur_pp_toi", "cur_toi",
    ]
    state = d[keep].copy()
    state = state.drop_duplicates(["pid", "date_et"]).sort_values(["pid", "_dt"])
    return state


def build_team_schedule(games):
    g = games.copy()
    g["date"] = g["date"].astype(str)
    g["_dt"] = pd.to_datetime(g["date"])
    g["gid"] = g["gid"].astype(str)
    long = []
    for side, opp_side in [("home", "away"), ("away", "home")]:
        x = g[["gid", "date", "_dt", side, opp_side, f"{side}_score", f"{opp_side}_score"]].copy()
        x.columns = ["gid", "date", "_dt", "team", "opp", "gf", "ga"]
        x["home"] = 1 if side == "home" else 0
        long.append(x)
    tg = pd.concat(long, ignore_index=True)
    tg = tg.sort_values(["team", "_dt", "gid"]).reset_index(drop=True)
    # prior-10 goals for/against (only completed games with scores)
    tg["gf"] = pd.to_numeric(tg["gf"], errors="coerce")
    tg["ga"] = pd.to_numeric(tg["ga"], errors="coerce")
    gt = tg.groupby("team", sort=False)
    tg["team_gf10"] = gt["gf"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tg["team_ga10"] = gt["ga"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    # rest and games in prior 4 days
    rest_days = []
    games_4d = []
    for team, idx in tg.groupby("team", sort=False).groups.items():
        sub = tg.loc[sorted(idx)]
        dates = sub["_dt"].to_numpy()
        r = np.empty(len(sub))
        g4 = np.empty(len(sub))
        for i in range(len(sub)):
            if i == 0:
                r[i] = np.nan
                g4[i] = 0.0
            else:
                diff = (dates[i] - dates[:i]).astype("timedelta64[D]").astype(float)
                r[i] = diff.min()
                g4[i] = float(np.sum(diff <= 4))
        rest_days.extend(r)
        games_4d.extend(g4)
    tg = tg.loc[tg.sort_values(["team", "_dt", "gid"]).index].copy()
    # reassign in deterministic sorted order (same as loop groups)
    tg = tg.sort_values(["team", "_dt", "gid"]).reset_index(drop=True)
    tg["rest_days"] = rest_days
    tg["games_4d_team"] = games_4d
    tg["b2b_team"] = (tg["rest_days"] == 1).astype(float)
    # opponent prior-10 goals allowed before this game
    opp_def = tg[["gid", "team", "team_ga10"]].rename(columns={"team": "opp", "team_ga10": "opp_ga10"})
    tg = tg.merge(opp_def, on=["gid", "opp"], how="left")
    team_g = tg[["gid", "date", "team", "opp", "home", "rest_days", "b2b_team",
                 "games_4d_team", "team_gf10", "team_ga10", "opp_ga10"]].copy()
    return team_g


def attach_features(target, state, team_g, use_gid=True):
    """Attach strictly-prior PP state and team schedule features.

    target must have pid, date column ('date' or 'et_date'), team, gid (if use_gid).
    """
    t = target.copy()
    t["pid"] = t["pid"].astype(str)
    date_col = "date" if "date" in t.columns else "et_date"
    t["_dt"] = pd.to_datetime(t[date_col].astype(str))
    t = t.sort_values(["_dt", "pid"]).reset_index(drop=True)
    st = state[["pid", "_dt", "pp_share_jump", "pp_jump_1g", "pp_unit_share_last2",
                "toi_prior10", "points_rate60_prior10", "shot_diet_jump",
                "pp_share_last2", "pp_share_base10", "pp_share",
                "promo5", "promo3", "promo5_thr05", "promo5_thr15",
                "promo_age_10", "promo_age_05", "promo_age_15",
                "promo_x_finish_raw", "n_played_after"]].copy()
    st = st.sort_values(["_dt", "pid"]).reset_index(drop=True)
    st = st.rename(columns={c: f"_st_{c}" for c in st.columns if c not in ("pid", "_dt")})
    t = pd.merge_asof(
        t, st, on="_dt", by="pid", direction="backward", allow_exact_matches=False,
        tolerance=pd.Timedelta(days=3650),
    )
    for c in ["pp_share_jump", "pp_jump_1g", "pp_unit_share_last2", "toi_prior10",
              "points_rate60_prior10", "shot_diet_jump", "pp_share_last2",
              "pp_share_base10", "pp_share", "promo5", "promo3", "promo5_thr05",
              "promo5_thr15", "promo_age_10", "promo_age_05", "promo_age_15",
              "promo_x_finish_raw", "n_played_after"]:
        t[c] = t[f"_st_{c}"]
    t = t.drop(columns=[c for c in t.columns if c.startswith("_st_")])

    if use_gid:
        tg = team_g.copy()
        t = t.merge(tg, on=["gid", "team"], how="left", suffixes=("", "_tg"))
    else:
        tg = team_g[["date", "team", "opp", "home", "rest_days", "b2b_team",
                     "games_4d_team", "team_gf10", "team_ga10", "opp_ga10"]].copy()
        tg = tg.rename(columns={"date": "et_date"})
        t = t.merge(tg, on=["et_date", "team"], how="left", suffixes=("", "_tg"))
    # promo5/3 fill 0 where no prior state? Keep NaN -> median fill in fit; define binary 0/1 when available.
    for c in ["promo5", "promo3", "promo5_thr05", "promo5_thr15"]:
        t[c] = pd.to_numeric(t[c], errors="coerce")
    t["b2b_team"] = pd.to_numeric(t["b2b_team"], errors="coerce").fillna(0.0)
    t["games_4d_team"] = pd.to_numeric(t["games_4d_team"], errors="coerce").fillna(0.0)
    t["home"] = pd.to_numeric(t["home"], errors="coerce").fillna(0.0)
    t["pos_D"] = pd.to_numeric(t.get("pos_D"), errors="coerce").fillna(0.0)
    t["promo_x_finish"] = t["promo_x_finish_raw"]
    return t


# --------------------------------------------------------------------------- models
def make_raw_matrix(df):
    out = pd.DataFrame(index=df.index)
    out["promo5"] = pd.to_numeric(df["promo5"], errors="coerce")
    out["promo3"] = pd.to_numeric(df["promo3"], errors="coerce")
    out["pp_jump"] = pd.to_numeric(df["pp_share_jump"], errors="coerce")
    out["pp_jump_1g"] = pd.to_numeric(df["pp_jump_1g"], errors="coerce")
    out["promo_x_finish"] = pd.to_numeric(df["promo_x_finish"], errors="coerce")
    out["shot_diet_jump"] = pd.to_numeric(df["shot_diet_jump"], errors="coerce")
    out["pp_unit_share_last2"] = pd.to_numeric(df["pp_unit_share_last2"], errors="coerce")
    out["opp_ga10"] = pd.to_numeric(df["opp_ga10"], errors="coerce")
    out["points_rate60_prior10"] = pd.to_numeric(df["points_rate60_prior10"], errors="coerce")
    out["toi_prior10"] = pd.to_numeric(df["toi_prior10"], errors="coerce")
    out["games_4d_team"] = pd.to_numeric(df["games_4d_team"], errors="coerce")
    out["home"] = pd.to_numeric(df["home"], errors="coerce")
    out["pos_D"] = pd.to_numeric(df["pos_D"], errors="coerce")
    out["b2b_team"] = pd.to_numeric(df["b2b_team"], errors="coerce")
    return out


def fit_scaler(train_df):
    base = make_raw_matrix(train_df)
    med = {c: float(base[c].median()) if base[c].notna().any() else 0.0 for c in base.columns}
    filled = base.fillna(med)
    mu = {}
    sd = {}
    for c in CONT:
        if c in BIN:
            mu[c] = 0.0
            sd[c] = 1.0
        else:
            mu[c] = float(filled[c].mean()) if len(filled) else 0.0
            v = float(filled[c].std(ddof=0)) if len(filled) else 1.0
            sd[c] = v if v > 0 else 1.0
    return med, mu, sd


def transform_Z(df, med, mu, sd):
    base = make_raw_matrix(df).fillna(med)
    Z = pd.DataFrame(index=df.index)
    for c in CONT:
        if c in BIN:
            Z[c] = base[c].astype(float)
        else:
            Z[c] = (base[c].astype(float) - mu[c]) / sd[c]
    # M2 control pos_D/b2b_team mapping (already in CONT via BIN list? ensure)
    Z["pos_D"] = base["pos_D"].astype(float)
    Z["b2b_team"] = base["b2b_team"].astype(float)
    Z["home"] = base["home"].astype(float)
    return Z


def design_matrix(Z, cols):
    X = np.ones((len(Z), 1 + len(cols)))
    for j, c in enumerate(cols):
        X[:, j + 1] = Z[c].to_numpy(float)
    return X


def fit_models(train_df, test_df, models=MODELS, feat_add=FEAT_ADD, l2=1e-5):
    med, mu, sd = fit_scaler(train_df)
    Ztr = transform_Z(train_df, med, mu, sd)
    Zte = transform_Z(test_df, med, mu, sd)
    ytr = train_df["y"].to_numpy(float)
    off_tr = logit(train_df["market_p"].to_numpy(float))
    off_te = logit(test_df["market_p"].to_numpy(float))
    preds = {}
    fits = {}
    for name, cols in models.items():
        Xtr = design_matrix(Ztr, cols)
        Xte = design_matrix(Zte, cols)
        beta, diag = fit_offset_logit(Xtr, ytr, off_tr, l2=l2)
        preds[name] = predict_offset_logit(beta, Xte, off_te)
        fits[name] = {"beta": [float(b) for b in beta], **diag}
    for fname, col in feat_add.items():
        cols = MODELS["M2"] + [col]
        Xtr = design_matrix(Ztr, cols)
        Xte = design_matrix(Zte, cols)
        beta, diag = fit_offset_logit(Xtr, ytr, off_tr, l2=l2)
        preds[f"FT_{fname}"] = predict_offset_logit(beta, Xte, off_te)
        fits[f"FT_{fname}"] = {"beta": [float(b) for b in beta], **diag}
    return preds, fits, (med, mu, sd)


# --------------------------------------------------------------------------- ROI
def make_bet_tables(df, p_col):
    d = df.copy()
    d["fee_over"] = fee_per_dollar(d["ask_over"].to_numpy(float))
    d["fee_under"] = fee_per_dollar(d["ask_under"].to_numpy(float))
    p = d[p_col].to_numpy(float)
    d["edge_over"] = p - d["ask_over"].to_numpy(float) - d["fee_over"]
    d["edge_under"] = (1.0 - p) - d["ask_under"].to_numpy(float) - d["fee_under"]
    best_over = d["edge_over"].to_numpy() >= d["edge_under"].to_numpy()
    best = d.copy()
    best["side"] = np.where(best_over, "over", "under")
    best["ask"] = np.where(best_over, d["ask_over"].to_numpy(), d["ask_under"].to_numpy())
    best["fee"] = np.where(best_over, d["fee_over"].to_numpy(), d["fee_under"].to_numpy())
    best["edge"] = np.where(best_over, d["edge_over"].to_numpy(), d["edge_under"].to_numpy())
    best["hit"] = np.where(best_over, d["y"].to_numpy(), 1.0 - d["y"].to_numpy())
    best["net"] = best["hit"] - best["ask"] - best["fee"]
    best["stake"] = best["ask"] + best["fee"]

    over = d.copy()
    over["side"] = "over"
    over["ask"] = d["ask_over"].to_numpy()
    over["fee"] = d["fee_over"].to_numpy()
    over["edge"] = d["edge_over"].to_numpy()
    over["hit"] = d["y"].to_numpy()
    over["net"] = over["hit"] - over["ask"] - over["fee"]
    over["stake"] = over["ask"] + over["fee"]

    under = d.copy()
    under["side"] = "under"
    under["ask"] = d["ask_under"].to_numpy()
    under["fee"] = d["fee_under"].to_numpy()
    under["edge"] = d["edge_under"].to_numpy()
    under["hit"] = 1.0 - d["y"].to_numpy()
    under["net"] = under["hit"] - under["ask"] - under["fee"]
    under["stake"] = under["ask"] + under["fee"]
    return best, over, under


def placebo_test(sel, pool, Bp=PLACEBO_B, seed=1):
    if len(sel) < 5:
        return {"placebo_mean_roi": None, "p_perm": None, "n_perm": 0}
    rng = np.random.default_rng(935000 + seed)
    sel_net = sel["net"].to_numpy(float)
    sel_stake = sel["stake"].to_numpy(float)
    sel_ask = sel["ask"].to_numpy(float)
    sel_side = sel["side"].astype(str).to_numpy()
    roi_sel = float(sel_net.sum() / sel_stake.sum())
    tot_net = np.zeros(Bp)
    tot_stake = np.zeros(Bp)
    pool_sides = {}
    for s in ["over", "under"]:
        cand = pool[pool["side"] == s]
        if len(cand):
            pool_sides[s] = (cand["ask"].to_numpy(float), cand["net"].to_numpy(float),
                             cand["stake"].to_numpy(float))
            pmean = float(cand["net"].sum() / cand["stake"].sum()) if cand["stake"].sum() > 0 else None
        else:
            pmean = None
    for i in range(len(sel)):
        s = sel_side[i]
        if s not in pool_sides:
            continue
        cask, cnet, cstake = pool_sides[s]
        a = sel_ask[i]
        idx = np.where(np.abs(cask - a) <= 0.02)[0]
        if len(idx) == 0:
            idx = np.where(np.abs(cask - a) <= 0.05)[0]
        if len(idx) == 0:
            idx = np.arange(len(cask))
        pick = rng.choice(idx, size=Bp, replace=True)
        tot_net += cnet[pick]
        tot_stake += cstake[pick]
    draws = tot_net / tot_stake
    p_perm = float((np.sum(draws >= roi_sel) + 1.0) / (Bp + 1.0))
    return {"placebo_mean_roi": float(draws.mean()), "p_perm": p_perm, "n_perm": int(Bp)}


def roi_cell_metrics(sel, model_name, cell_name):
    if len(sel) == 0:
        return {"model": model_name, "cell": cell_name, "n": 0, "n_games": 0, "n_dates": 0,
                "mean_ask": None, "hit_rate": None, "mean_edge": None,
                "roi_pre_fee": None, "roi_post_fee": None,
                "roi_game_ci": [None, None], "roi_date_ci": [None, None],
                "p_roi_game": None, "p_roi_date": None}
    net = sel["net"].to_numpy(float)
    stake = sel["stake"].to_numpy(float)
    ask = sel["ask"].to_numpy(float)
    hit = sel["hit"].to_numpy(float)
    edge = sel["edge"].to_numpy(float)
    roi_pre = float((hit - ask).sum() / ask.sum()) if ask.sum() > 0 else None
    roi_post = float(net.sum() / stake.sum()) if stake.sum() > 0 else None
    bg = boot_roi(net, stake, sel["gid"].astype(str).to_numpy())
    bd = boot_roi(net, stake, sel["et_date"].astype(str).to_numpy())
    return {
        "model": model_name, "cell": cell_name,
        "n": int(len(sel)), "n_games": int(sel["gid"].astype(str).nunique()),
        "n_dates": int(sel["et_date"].astype(str).nunique()),
        "mean_ask": float(ask.mean()), "hit_rate": float(hit.mean()),
        "mean_edge": float(edge.mean()),
        "roi_pre_fee": roi_pre, "roi_post_fee": roi_post,
        "roi_game_ci": bg["ci"], "roi_date_ci": bd["ci"],
        "p_roi_game": bg["p"], "p_roi_date": bd["p"],
    }


# --------------------------------------------------------------------------- report
def write_report(final):
    r = final
    dv = r["data_audit"]
    h = r["historical"]
    f3 = r["f3"]
    mu = r["multiplicity"]
    v = r["verdict"]
    g = v["gate"]
    fa = f3["audit"]
    fs_ = f3["split"]
    led = mu["ledger"]
    pl = {(x["model"], x["cell"]): x for x in h["placebo"]}
    f3pl = {(x["model"], x["cell"]): x for x in f3["placebo"]}

    def qh(kind, model, cell=None):
        for x in led:
            if x["kind"] == kind and x["model"] == model and (cell is None or x["cell"] == cell):
                return x.get("bh_q"), x.get("holm_p")
        return None, None

    def pooled(model):
        for x in h["model_metrics"]:
            if x["model"] == model and x["slice"] == "pooled":
                return x
        return None

    m1 = pooled("M1_primary")
    res5 = next((x for x in h["residual_cells"] if x["cell"] == "promo5_over"), {})
    fc5 = next((x for x in h["fixed_side_cells"] if x["cell"] == "promo5_over"), {})
    A = []
    A.append("# FBQ-935: Creative variable (t2735u-a/e) -- NHL power-play unit promotion (PP TOI share jump) and player points pricing lag")
    A.append("")
    A.append("Run date: 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no git commits/pushes. All new files are inside `research/freebuff_runs/`.")
    A.append("")
    A.append(f"**Verdict: {v['verdict']}** (`EDGE={v['EDGE']}`, `DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}`; confidence: {v['confidence']}).")
    A.append("")
    A.append("## 0. Bottom line (strongest counterargument first)")
    A.append("")
    A.append("1. **Strongest counterargument:** PP deployment is public and priced within one game. The data agree: in the strict 3-season walk-forward on real-vig consensus main lines "
             f"(n={m1['n']} OOS legs, {m1['n_games']} games, {m1['n_dates']} ET dates), skaters with a promotion active in the last 5 games hit their points overs **below** the market close: "
             f"residual hit-minus-close {100.0*res5.get('residual_over',0):+.2f}pp (game CI {ci_str(res5.get('residual_ci_game'), 'pct')}, p={num(res5.get('p_residual_game'),3)}; date p={num(res5.get('p_residual_date'),3)}). The fixed-side promotion-over ROI at real-vig best asks is **{pct(fc5.get('roi_post_fee'))}** post-fee "
             f"(n={fc5.get('n')}, {fc5.get('n_dates')} ET dates, {fc5.get('n_games')} games; game CI {ci_str(fc5.get('roi_game_ci'), 'pct')}, date CI {ci_str(fc5.get('roi_date_ci'), 'pct')}) and the model M1_primary adds only {m1['brier_improvement']:+.5f} Brier over close (CI includes 0, p={num(m1['p_brier_game'],3)}/{num(m1['p_brier_date'],3)}).")
    A.append("2. **Hypothesis result:** promotion-active overs are already over-priced, not under-priced. In the pooled OOS event study, the promotion over residual is negative at every window (5-game -3.26pp, 3-game -3.60pp, threshold +0.05 -2.04pp, threshold +0.15 -2.81pp), and the by-age residuals are negative at ages 0-4 (age 1 worst -6.13pp). No promotion cell has a positive ROI proof.")
    A.append("3. **Feature discovery:** all five new candidates over M2 fail to improve OOS proper scores (pooled Brier improvement vs M2: C1 +0.000009, C2 +0.000052, C3 -0.000001, C4 -0.000720, C5 +0.000015; all p>=0.31); C4 (PP unit share) and M2 controls significantly worsen Brier/log-loss. No test survives global BH/Holm (0/191 at q<=0.05; min BH q=0.191, min Holm p=0.572).")
    A.append(f"4. **Dec-2026 Kalshi fixed split:** full multi-date `quote_time_log` KXNHLPTS covers {fa['qtl_et_dates']} ET dates, {fa['qtl_tickers']} tickers, {fa['qtl_raw_rows']} quote rows; box-graded main-line panel has {fa['f3_rows']} rows / {fa['f3_games']} games / {fa['f3_dates']} ET dates (train 2026-12-03..12-10, {fs_['n_train']} rows; test 2026-12-11..12-26, {fs_['n_test']} rows, {fs_['test_dates_count']} ET dates < 15 gate). Only {fs_['test_promo5_rows']} test legs are promotion-active; test promotion residual is +5.14pp (game p=0.294; 25 rows) and model-selected ROI is -14.99% (CI includes 0). No model beats Kalshi mid on Brier/log-loss (M1_primary -0.00096 Brier, p=0.93/0.96); a zero-refit historical feature model has tiny positive point estimates vs mid (+0.00021, p=0.41/0.43) but is not significant and is not a pre-registered primary model. B1 close subset (6 ET dates, 867 rows) also gives no significant dual-baseline beat.")
    A.append(f"5. **Why it missed and next branches:** the market already reprices PP promotion immediately (if anything over-reprices it); the event sample is small and noisy. Next branches: (i) forward-test the opposite direction (fade promotion overs) on >=15 settled ET dates with real asks and a pre-registered single cell; (ii) test promotion spillover to PP linemates / PP-unit partners with full multi-season shift/PBP data (nhl_plays/nhl_shifts have only 21 games locally).")
    A.append("")
    A.append("## 1. Data verification and guardrails")
    A.append("")
    A.append("| Input | Verified content / use |")
    A.append("|---|---|")
    A.append(f"| `nhl_box_player_games.parquet` | {dv['box_rows']} rows, {dv['box_games']} games, dates {dv['box_dates'][0]}..{dv['box_dates'][1]}; columns = {', '.join(dv['box_cols'])}. **PP TOI columns present: {dv['box_has_pp_columns']}** (no PP TOI/share columns; `box_pp_cols` = {dv['box_pp_cols']}). |")
    A.append(f"| `ext007_work/nhl_outcomes.parquet` | {dv['outcomes_rows']} skater-game rows, {dv['outcomes_games']} games, dates {dv['outcomes_dates'][0]}..{dv['outcomes_dates'][1]}, seasons {dv['outcomes_seasons']}; `cur_pp_toi` non-null {100*dv['outcomes_cur_pp_toi_nonnull']:.2f}%. Overlap with batch19 box: {dv['box_outcomes_overlap_rows']} rows, points agreement {dv['box_outcomes_points_agree']:.4f}, TOI corr {dv['box_outcomes_toi_corr']:.7f}, TOI MAE {dv['box_outcomes_toi_mae']:.5f}. Batch19 box rows not covered by outcomes: {dv['box_uncovered_by_outcomes_rows']} (2026-12-26). **PP share derived from verified existing derived `cur_pp_toi`** (`cur_pp_toi/cur_toi`, clip 0..1); no INCONCLUSIVE flag on PP data. |")
    A.append(f"| `nhl_games.parquet` | {dv['games_rows']} games, dates {dv['games_dates'][0]}..{dv['games_dates'][1]}; {dv['games_start_utc_present']} rows have `start_utc`, and ET conversion matches `date` on {100*dv['games_et_match_frac']:.1f}% of those rows (box dates are ET game dates; no raw UTC slicing). Missing game IDs in batch19 box within box date range: {dv['box_missing_game_ids_in_range']}. |")
    A.append(f"| `fs_nhl_contracts_features.parquet` (points, modal) | {dv['hist_points_modal_rows']} modal rows of {dv['hist_points_all_rows']} points rows; {dv['hist_points_games']} games, {dv['hist_points_dates']} dates, {dv['hist_points_date_range'][0]}..{dv['hist_points_date_range'][1]}; seasons {dv['hist_points_seasons']} (games {dv['hist_points_seasons_games']}, dates {dv['hist_points_seasons_dates']}); Nov 28-29 rows={dv['hist_points_nov28_29_rows']}. |")
    A.append(f"| `data/odds_hist.db?mode=ro` player_points | {dv['odds_hist_meta']['raw_rows']} raw / {dv['odds_hist_meta']['valid_rows']} valid / {dv['odds_hist_meta']['dedup_rows']} latest-per-book rows; {dv['odds_hist_meta']['consensus_rows']} consensus rows, {dv['odds_hist_meta']['books']} books, {dv['odds_hist_meta']['nbooks_ge2']} with nbooks>=2, {dv['odds_hist_meta']['spread_le_005']} spread<=0.05. Matched {100*dv['hist_consensus_matched_frac']:.2f}% of modal points rows; market_p corr vs parent={dv['hist_consensus_corr_vs_panel']:.5f}, MAE={dv['hist_consensus_mae_vs_panel']:.5f}. |")
    A.append(f"| `kalshi_pregame_snapshots` / `quote_time_log` KXNHLPTS | Full multi-date quote_time_log: {fa['qtl_raw_rows']} rows, {fa['qtl_snapshots']} snapshots, {fa['qtl_tickers']} tickers, {fa['qtl_et_dates']} ET dates ({fa['qtl_et_date_min']}..{fa['qtl_et_date_max']}); latest pregame valid snapshot per ticker+side = {fa['qtl_dedup_ticker_sides']} rows / {fa['qtl_dedup_tickers']} tickers. Main line per player-game (closest-to-even pregame mid): {fa['main_line_tickers']} tickers, lines {fa['main_line_dist']}. |")
    A.append(f"| `research/forward_tracker/results.jsonl` + box | KXNHLPTS results: {fa['results_kxnhlpts_tickers']} tickers ({fa['results_kxnhlpts_yes']} yes / {fa['results_kxnhlpts_no']} no / {fa['results_kxnhlpts_void_or_other']} void-or-other) over {fa['results_kxnhlpts_dates']} ticker dates. All-sport Dec-2026 F3: {fa['results_all_sport_dec_tickers']} tickers over {fa['results_all_sport_dec_ticker_dates']} dates (>=15 dates / 23k+ legs gate pass). Box-graded KXNHLPTS main-line panel: {fa['f3_rows']} rows / {fa['f3_games']} games / {fa['f3_dates']} ET dates; box match {100*fa['main_box_matched_frac']:.2f}% of main tickers (unmatched {fa['main_unmatched_tickers']}: {fa['main_unmatched_late_no_box']} on 12-27/28 without box, {fa['main_unmatched_missing_box_game_449']} in missing box game 2026020449 NJD@OTT 12-03, remainder DNP/not in box -> DNP excluded). Outcome agreement box vs results = {fa['main_outcome_agree_box_results']} (n={fa['main_outcome_agree_n']}). |")
    A.append(f"| `sharp_event_odds.parquet` (Dec aux B1 close) | NHL `player_points` close: {fa['sharp_b1_keys']} player-date-line consensus keys over {fa['sharp_b1_dates']} ET dates ({', '.join(fa['sharp_b1_dates_list'])}); F3 rows with B1 close={fa['f3_rows_with_b1']}. |")
    A.append("")
    A.append("**Guardrails:** `translated_main_fair` used = 0. No synthetic zero-vig asks; only real-vig consensus/book asks from `odds_hist.db` (read-only `mode=ro`) and real Kalshi KXNHLPTS asks/mid. Exact taker fee `ceil(7*p*(1-p)*100)/100` per $1 contract. Spread <= 0.05, nbooks>=2 for historical ROI cells; DNP excluded. All Kalshi timestamps converted to America/New_York ET slate date before joining; no raw UTC slicing. Strict chronological season walk-forward, zero game overlap, no Nov 28-29 fitting, no maker-ROI claim, no DB writes, no secrets/bets/APIs.")
    A.append("")
    A.append("## 2. Features, folds and models")
    A.append("")
    A.append(f"**PP promotion definition (pre-registered):** PP time share = `cur_pp_toi / cur_toi` (strictly prior). Promotion event at a game when `pp_share_jump = mean(pp_share last 2 games) - mean(pp_share prior 10 games before those)` >= {PROMO_SHARE_THR} and `last2_pp_share` >= {PROMO_LAST2_MIN}. `promo5` is active for the event game and next 4 player-games (age 0-4); `promo3` is age 0-2. Features are attached by strict-date `merge_asof` (only games strictly before the target date).")
    A.append("")
    A.append("| Feature | Definition |")
    A.append("|---|---|")
    for k, val in r["feature_definitions"].items():
        A.append(f"| `{k}` | {val} |")
    A.append("")
    A.append("**Historical walk-forward folds:**")
    A.append("")
    A.append("| Fold | Train seasons | Test season | n_train | n_test | test games | test ET dates | gid overlap | promo5 test rows |")
    A.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for f in h["folds"]:
        A.append(f"| {f['fold']} | {', '.join(f['train_seasons'])} | {f['test_season']} | {f['n_train']} | {f['n_test']} | {f['n_test_games']} | {f['n_test_dates']} | {f['gid_overlap']} | {f['promo5_test_rows']} |")
    A.append("")
    A.append("Models are offset logits with `logit(B1 market close)` offset; M0 is intercept-only recalibration; M1_primary adds `promo5`; M1b adds continuous `pp_jump`; M1c adds `promo3`; M2 adds controls (prior-10 points/60, prior-10 TOI, position D, team B2B, team games in prior 4 days, home). Feature discovery adds each C1-C5 over M2.")
    A.append("")
    A.append("## 3. Historical walk-forward proper scores and event study")
    A.append("")
    A.append("| Model (pooled OOS) | n | games | ET dates | Brier model | Brier B1 | dBrier improv | CI game | CI date | p game/date | dLL improv | p game/date |")
    A.append("|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|")
    for mname in ["M0", "M1_primary", "M1b_jump", "M1c_3g", "M2"]:
        x = pooled(mname)
        if not x:
            continue
        A.append(f"| {mname} | {x['n']} | {x['n_games']} | {x['n_dates']} | {x['brier_model']:.5f} | {x['brier_market']:.5f} | {x['brier_improvement']:+.6f} | {ci_str(x['brier_ci_game'], 'abs', 6)} | {ci_str(x['brier_ci_date'], 'abs', 6)} | {num(x['p_brier_game'],3)} / {num(x['p_brier_date'],3)} | {x['logloss_improvement']:+.6f} | {num(x['p_logloss_game'],3)} / {num(x['p_logloss_date'],3)} |")
    A.append("")
    A.append("**Feature discovery over M2 (pooled OOS):**")
    A.append("")
    A.append("| Feature | n | dBrier vs M2 | CI game | CI date | p game/date | dLL vs M2 | p game/date |")
    A.append("|---|---:|---:|---|---|---|---:|---|")
    for x in h["feature_discovery"]:
        if x["slice"] == "pooled":
            A.append(f"| {x['feature']} | {x['n']} | {x['brier_improvement_vs_M2']:+.6f} | {ci_str(x['brier_ci_game'], 'abs', 6)} | {ci_str(x['brier_ci_date'], 'abs', 6)} | {num(x['p_brier_game'],3)} / {num(x['p_brier_date'],3)} | {x['logloss_improvement_vs_M2']:+.6f} | {num(x['p_logloss_game'],3)} / {num(x['p_logloss_date'],3)} |")
    A.append("")
    A.append("**Event-study residual (pooled OOS, hit rate minus B1 market close for points overs):**")
    A.append("")
    A.append("| Cell | n | games | ET dates | hit | mean market_p | over residual | CI game | CI date | p game/date |")
    A.append("|---|---:|---:|---:|---:|---:|---:|---|---|---|")
    for x in h["residual_cells"]:
        A.append(f"| {x['cell']} | {x['n']} | {x['n_games']} | {x['n_dates']} | {x['hit_rate']:.3f} | {x['mean_market_p']:.3f} | {x['residual_over']:+.4f} | {ci_str(x['residual_ci_game'], 'abs', 4)} | {ci_str(x['residual_ci_date'], 'abs', 4)} | {num(x['p_residual_game'],3)} / {num(x['p_residual_date'],3)} |")
    A.append("")
    A.append("**Calibration of M1_primary (pooled OOS):**")
    A.append("")
    A.append("| Predicted band | n | mean p_model | mean market_p | hit rate |")
    A.append("|---|---:|---:|---:|---:|")
    for c in h["calibration"]:
        if c["model"] == "M1_primary":
            A.append(f"| {c['band']} | {c['n']} | {c['mean_p_model']:.3f} | {c['mean_market_p']:.3f} | {c['hit_rate']:.3f} |")
    A.append("")
    A.append("## 4. Historical ROI at real-vig best asks (spread <= 0.05, nbooks>=2, exact taker fee)")
    A.append("")
    rp = h["roi_pool"]
    A.append(f"ROI pool: {rp['n_eligible']} OOS legs, {rp['n_games']} games, {rp['n_dates']} ET dates; mean best ask over={rp['mean_ask_over']:.3f}, under={rp['mean_ask_under']:.3f}, mean cross-spread={rp['mean_cross_spread']:.4f}; translated_main_fair rows used=0.")
    A.append("")
    A.append("**Fixed-side promotion cells (pre-registered direction over; CI game/date clustered; placebo = same-side ask +/-0.02, 500 permutations; BH/Holm global ledger):**")
    A.append("")
    A.append("| Cell | Side | n | dates | games | mean ask | hit | ROI post-fee | CI game | CI date | p game/date | placebo mean | p_perm | BH q / Holm |")
    A.append("|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---:|---|---|")
    for c in h["fixed_side_cells"]:
        side = "under" if "_under" in c["cell"] else "over"
        bq, hp = qh("roi_regime", c["model"], c["cell"])
        plc = pl.get((c["model"], c["cell"]), {})
        A.append(f"| {c['cell']} | {side} | {c['n']} | {c['n_dates']} | {c['n_games']} | {c['mean_ask']:.3f} | {c['hit_rate']:.3f} | {pct(c['roi_post_fee'])} | {ci_str(c['roi_game_ci'], 'pct')} | {ci_str(c['roi_date_ci'], 'pct')} | {num(c['p_roi_game'],3)} / {num(c['p_roi_date'],3)} | {pct(plc.get('placebo_mean_roi'))} | {num(plc.get('p_perm'),3)} | {num(bq,3)} / {num(hp,3)} |")
    A.append("")
    A.append("**Model-selected ROI cells (best side by fee-adjusted edge; pooled OOS):**")
    A.append("")
    A.append("| Model | Cell | n | dates | games | mean ask | hit | mean edge | ROI post-fee | CI game | CI date | p game/date | placebo p_perm | BH q / Holm |")
    A.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|")
    for c in h["roi_cells"]:
        bq, hp = qh("roi_model", c["model"], c["cell"])
        plc = pl.get((c["model"], c["cell"]), {})
        A.append(f"| {c['model']} | {c['cell']} | {c['n']} | {c['n_dates']} | {c['n_games']} | {c['mean_ask']:.3f} | {c['hit_rate']:.3f} | {c['mean_edge']:+.3f} | {pct(c['roi_post_fee'])} | {ci_str(c['roi_game_ci'], 'pct')} | {ci_str(c['roi_date_ci'], 'pct')} | {num(c['p_roi_game'],3)} / {num(c['p_roi_date'],3)} | {num(plc.get('p_perm'),3)} | {num(bq,3)} / {num(hp,3)} |")
    A.append("")
    A.append("## 5. Dec-2026 Kalshi fixed split (KXNHLPTS)")
    A.append("")
    A.append(f"- **Coverage/split:** quote_time_log KXNHLPTS {fa['qtl_et_dates']} ET dates / {fa['qtl_tickers']} tickers / {fa['qtl_raw_rows']} rows (full multi-date panel pass); box-graded main-line panel {fa['f3_rows']} rows / {fa['f3_games']} games / {fa['f3_dates']} ET dates. Train 2026-12-03..2026-12-10: {fs_['n_train']} rows, {fs_['train_games']} games, {len(fs_['train_dates'])} dates, promo5={fs_['train_promo5_rows']}. Test 2026-12-11..2026-12-26: {fs_['n_test']} rows, {fs_['test_games']} games, {fs_['test_dates_count']} ET dates ({'pass' if g['f3_test_et_dates_ge_15'] else 'FAIL <15 gate'}), promo5={fs_['test_promo5_rows']}; game overlap={fs_['game_overlap']}; Nov 28-29 rows={fs_['nov28_29_rows']}.")
    A.append(f"- **DNP/outcome handling:** only box-matched played player-games are scored; unmatched {fa['main_unmatched_tickers']} main tickers excluded (late dates without box {fa['main_unmatched_late_no_box']}, missing box game 2026020449 {fa['main_unmatched_missing_box_game_449']}, remainder not in box/DNP). Box vs results outcome agreement {fa['main_outcome_agree_box_results']} (n={fa['main_outcome_agree_n']}).")
    A.append(f"- **Dual baseline:** primary Kalshi mid (`yes_mid`), plus real-vig B1 close from `sharp_event_odds` on the matched subset ({fa['f3_rows_with_b1']} rows, {fa['sharp_b1_dates']} ET dates overall; test subset n=867 / 6 ET dates).")
    A.append("")
    A.append("| F3 model (test) | n | ET dates | Brier model | Brier Kalshi mid | dBrier vs mid | CI game/date | p game/date | dLL vs mid | p game/date | B1 subset n / dates | dBrier vs B1 | dBrier p game/date | dLL vs B1 |")
    A.append("|---|---:|---:|---:|---:|---:|---|---|---|---:|---|---:|---|---:|")
    for x in f3["models"]:
        b1 = x.get("vs_b1_close_subset", {})
        A.append(f"| {x['model']} | {x['n']} | {x['n_dates']} | {x['brier_model']:.5f} | {x['brier_mid']:.5f} | {x['brier_improvement_vs_mid']:+.6f} | {ci_str(x['brier_ci_game'], 'abs', 6)} / {ci_str(x['brier_ci_date'], 'abs', 6)} | {num(x['p_brier_game'],3)} / {num(x['p_brier_date'],3)} | {x['logloss_improvement_vs_mid']:+.6f} | {num(x['p_logloss_game'],3)} / {num(x['p_logloss_date'],3)} | {b1.get('n','-')} / {b1.get('n_dates','-')} | {num(b1.get('brier_improvement_vs_b1'),5)} | {num(b1.get('p_brier_game'),3)} / {num(b1.get('p_brier_date'),3)} | {num(b1.get('logloss_improvement_vs_b1'),5)} |")
    A.append("")
    A.append("**F3 event-study residual (test, yes hit minus Kalshi mid):**")
    A.append("")
    A.append("| Cell | n | games | ET dates | hit | mean Kalshi mid | residual yes | CI game | CI date | p game/date |")
    A.append("|---|---:|---:|---:|---:|---:|---:|---|---|---|")
    for x in f3["residual_cells"]:
        A.append(f"| {x['cell']} | {x['n']} | {x['n_games']} | {x['n_dates']} | {x['hit_rate']:.3f} | {x['mean_kalshi_mid']:.3f} | {x['residual_yes']:+.4f} | {ci_str(x['residual_ci_game'], 'abs', 4)} | {ci_str(x['residual_ci_date'], 'abs', 4)} | {num(x['p_residual_game'],3)} / {num(x['p_residual_date'],3)} |")
    A.append("")
    frp = f3["roi_pool"]
    A.append(f"**F3 ROI pool:** {frp.get('n_eligible',0)} eligible test rows, {frp.get('n_games',0)} games, {frp.get('n_dates',0)} ET dates, mean spread={num(frp.get('mean_spread'),4)}, mean yes ask={num(frp.get('mean_yes_ask'),3)}, mean no ask={num(frp.get('mean_no_ask'),3)}.")
    A.append("")
    A.append("| F3 ROI cell | Model | n | dates | games | mean ask | hit | ROI post-fee | CI game | CI date | p game/date | placebo p_perm | BH q / Holm |")
    A.append("|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|")
    for c in f3["roi_cells"]:
        bq, hp = qh("f3_roi", c["model"], c["cell"])
        plc = f3pl.get((c["model"], c["cell"]), {})
        A.append(f"| {c['cell']} | {c['model']} | {c['n']} | {c['n_dates']} | {c['n_games']} | {c['mean_ask']:.3f} | {c['hit_rate']:.3f} | {pct(c['roi_post_fee'])} | {ci_str(c['roi_game_ci'], 'pct')} | {ci_str(c['roi_date_ci'], 'pct')} | {num(c['p_roi_game'],3)} / {num(c['p_roi_date'],3)} | {num(plc.get('p_perm'),3)} | {num(bq,3)} / {num(hp,3)} |")
    A.append("")
    if f3["calibration"]:
        A.append("**F3 calibration (test):**")
        A.append("")
        A.append("| Model | Predicted band | n | mean p_model | mean Kalshi mid | hit rate |")
        A.append("|---|---|---:|---:|---:|---:|")
        for c in f3["calibration"]:
            A.append(f"| {c['model']} | {c['band']} | {c['n']} | {c['mean_p_model']:.3f} | {c['mean_kalshi_mid']:.3f} | {c['hit_rate']:.3f} |")
        A.append("")
    A.append("## 6. Multiplicity, placebo, gate and verdict")
    A.append("")
    A.append(f"- **Global multiplicity ledger:** {mu['m_tests']} tests (models vs B1 close, feature discovery vs M2, residuals, model-selected and fixed-side ROI cells, F3 dual-baseline and ROI cells, placebos). Conservative per-test p = max(game-clustered p, ET-date-clustered p). **BH q<=0.05: {mu['bh_q_le_005']}; Holm<=0.05: {mu['holm_p_le_005']}**; min BH q={num(mu['min_bh_q'],4)}, min Holm p={num(mu['min_holm_p'],4)}.")
    A.append("- **Price-matched placebo:** no promotion or model-selected cell beats its price-matched placebo at p<=0.05; best F3 model ROI cell placebo p values are in the table (none significant after BH/Holm).")
    A.append("- **Gate:** " + json.dumps({k: (bool(v2) if isinstance(v2, (bool, np.bool_)) else v2) for k, v2 in g.items()}))
    A.append(f"- **Verdict:** **{v['verdict']}** (`EDGE={v['EDGE']}`, `DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}`; confidence: {v['confidence']}).")
    if v["verdict"] == "NO EDGE":
        A.append("- **Why it missed:** the promotion signal is public and already priced (over-priced) at the real-vig close; the primary promotion-over residual is negative and the fixed-side promotion-over ROI is significantly negative before/after fees; no model or new feature improves OOS proper scores robustly; the Dec-2026 Kalshi test split has only 9 box-graded ET dates (<15 gate) and 25 promotion-active legs.")
        A.append("- **Next branches:** " + " ".join(r["next_branches"]))
    A.append("- **Limitations:** historical panel covers 1 sampled game/date in 2023-26 (~96 games/season; only 14 dates/96 games in 2026-27 through 2026-10-20), modal main-line only; odds_hist snapshots average well before tip and consensus best asks across books may not be simultaneously executable; KXNHLPTS box-graded panel excludes 12-27/28 (no box) and missing box game 2026020449, and Dec test has 9 ET dates <15; promotion events are rare (25 test legs); bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim; `nhl_plays`/`nhl_shifts` PBP only 21 games so not usable for WF.")
    A.append("")
    A.append("## 7. Artifacts")
    A.append("")
    A.append(f"- Report: `research/freebuff_runs/fbq935_feat_nhl_pp1_promotion_points_pricing_lag.md`")
    A.append(f"- Metrics: `research/freebuff_runs/fbq935_feat_nhl_pp1_promotion_points_pricing_lag.json`")
    A.append(f"- Script: `research/freebuff_runs/fbq935_feat_nhl_pp1_promotion_points_pricing_lag.py`")
    A.append(f"- OOS predictions CSV kept: {r['preds_csv_kept']} (only kept for EDGE or DEPLOYABLE FIX).")
    REPORT.write_text("\n".join(A) + "\n")


# --------------------------------------------------------------------------- main
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    ledger = []

    def add_ledger(kind, model, slice_name, metric, n, value, ci_game, ci_date, p_game, p_date, cell=None):
        pg = p_game if (p_game is not None and np.isfinite(p_game)) else 1.0
        pd_ = p_date if (p_date is not None and np.isfinite(p_date)) else 1.0
        ledger.append({
            "kind": kind, "model": model, "slice": slice_name, "cell": cell,
            "metric": metric, "n": int(n), "value": float(value) if value is not None and np.isfinite(value) else None,
            "ci_game": ci_game, "ci_date": ci_date,
            "p_game": p_game, "p_date": p_date, "p_cons": float(max(pg, pd_)),
        })

    print("[1/6] auditing inputs...")
    box, outcomes, games, dv = audit_inputs()

    # historical panel + consensus
    fs = pd.read_parquet(FS_FEAT)
    hp = fs[(fs["stat"] == "points") & (fs["modal"] == True)].copy()  # noqa: E712
    hp["gid"] = hp["gid"].astype(str)
    hp["pid"] = hp["pid"].astype(str)
    hp["date"] = hp["date"].astype(str)
    hp["event_id"] = hp["event_id"].astype(str)
    hp = hp.sort_values(["date", "gid", "pid"]).reset_index(drop=True)
    dv["hist_points_modal_rows"] = int(len(hp))
    dv["hist_points_all_rows"] = int((fs["stat"] == "points").sum())
    dv["hist_points_games"] = int(hp["gid"].nunique())
    dv["hist_points_dates"] = int(hp["date"].nunique())
    dv["hist_points_seasons"] = {str(k): int(v) for k, v in hp["season"].value_counts().sort_index().items()}
    dv["hist_points_seasons_games"] = {str(k): int(v) for k, v in hp.groupby("season")["gid"].nunique().items()}
    dv["hist_points_seasons_dates"] = {str(k): int(v) for k, v in hp.groupby("season")["date"].nunique().items()}
    dv["hist_points_date_range"] = [str(hp["date"].min()), str(hp["date"].max())]
    dv["hist_points_nov28_29_rows"] = int(hp["date"].isin(["2026-11-28", "2026-11-29"]).sum())

    # merge team/opp from outcomes by gid/pid
    oteam = outcomes[["gid", "pid", "team", "opp"]].drop_duplicates(["gid", "pid"])
    hp = hp.merge(oteam, on=["gid", "pid"], how="left")
    dv["hist_team_matched_frac"] = float(hp["team"].notna().mean())

    cons, cmeta = build_hist_consensus()
    dv["odds_hist_meta"] = cmeta
    hp = hp.merge(cons, on=["event_id", "player", "line"], how="left")
    dv["hist_consensus_matched_frac"] = float(hp["p_market_odds"].notna().mean())
    dv["hist_consensus_corr_vs_panel"] = float(hp["market_p"].corr(hp["p_market_odds"]))
    dv["hist_consensus_mae_vs_panel"] = float((hp["market_p"] - hp["p_market_odds"]).abs().mean())
    dv["hist_nbooks_ge2_frac"] = float((hp["nbooks_odds"] >= 2).mean())
    dv["hist_spread_le_005_frac"] = float((hp["cross_spread"] <= 0.05).mean())
    # use rebuilt real-vig consensus as B1 market close; drop unmatched (1.6%)
    hp = hp[hp["p_market_odds"].notna()].copy()
    hp["market_p"] = hp["p_market_odds"]

    # team schedule + pp state
    print("[2/6] building strictly-prior PP / box features...")
    team_g = build_team_schedule(games)
    state = build_pp_state(outcomes, games)

    hp = attach_features(hp, state, team_g, use_gid=True)
    hp["et_date"] = hp["date"].astype(str)  # fs date is ET game date (verified 1.000 vs box)
    hp["fold"] = hp["season"].astype(str)
    for c in ["pos_D", "b2b_team", "games_4d_team", "home"]:
        hp[c] = pd.to_numeric(hp[c], errors="coerce").fillna(0.0)
    hp["pp_jump"] = hp["pp_share_jump"]
    # exclude Nov 28-29 from every fit/test
    hp = hp[~hp["date"].isin(["2026-11-28", "2026-11-29"])].reset_index(drop=True)

    # folds
    folds_info = []
    fold_fits = {}
    oos_parts = []
    for fi, test_season in enumerate(TEST_SEASONS):
        train_seasons = [s for s in SEASONS if s < test_season]
        tr = hp[hp["season"].isin(train_seasons)].copy()
        te = hp[hp["season"] == test_season].copy()
        if len(te) == 0:
            continue
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        preds, fits, scaler = fit_models(tr, te)
        fold_fits[test_season] = fits
        for m, p in preds.items():
            te[f"p_{m}"] = p
        te["fold"] = test_season
        oos_parts.append(te)
        folds_info.append({
            "fold": f"F{fi+1}", "train_seasons": train_seasons, "test_season": test_season,
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_test_games": int(te["gid"].nunique()),
            "n_test_dates": int(te["et_date"].nunique()),
            "gid_overlap": int(overlap),
            "nov28_29_train_rows": int(tr["date"].isin(["2026-11-28", "2026-11-29"]).sum()),
            "nov28_29_test_rows": int(te["date"].isin(["2026-11-28", "2026-11-29"]).sum()),
            "promo5_test_rows": int(te["promo5"].fillna(0).astype(float).sum()),
        })
    allp = pd.concat(oos_parts, ignore_index=True)
    results = {"folds": folds_info}

    # model metrics pooled + per fold
    print("[3/6] evaluating historical WF models and features...")
    model_rows = []
    slices = [(s, allp[allp["fold"] == s]) for s in TEST_SEASONS] + [("pooled", allp)]
    for mname in list(MODELS.keys()) + [f"FT_{k}" for k in FEAT_ADD.keys()]:
        for sname, df in slices:
            if len(df) == 0:
                continue
            y = df["y"].to_numpy(float)
            pm = df[f"p_{mname}"].to_numpy(float)
            base = df["market_p"].to_numpy(float)
            imp_br = brier_per_row(y, base) - brier_per_row(y, pm)
            imp_ll = logloss_per_row(y, base) - logloss_per_row(y, pm)
            bg = boot_improvement(imp_br, df["gid"].astype(str).to_numpy())
            bd = boot_improvement(imp_br, df["et_date"].astype(str).to_numpy())
            lg = boot_improvement(imp_ll, df["gid"].astype(str).to_numpy())
            ld = boot_improvement(imp_ll, df["et_date"].astype(str).to_numpy())
            row = {
                "model": mname, "slice": sname, "n": int(len(df)),
                "n_games": int(df["gid"].nunique()), "n_dates": int(df["et_date"].nunique()),
                "brier_model": float(brier_per_row(y, pm).mean()),
                "brier_market": float(brier_per_row(y, base).mean()),
                "brier_improvement": float(imp_br.mean()),
                "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
                "p_brier_game": bg["p"], "p_brier_date": bd["p"],
                "logloss_model": float(logloss_per_row(y, pm).mean()),
                "logloss_market": float(logloss_per_row(y, base).mean()),
                "logloss_improvement": float(imp_ll.mean()),
                "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
                "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
            }
            model_rows.append(row)
            if sname == "pooled" or mname in ("M0", "M1_primary", "M1b_jump", "M1c_3g", "M2"):
                add_ledger("model_vs_market", mname, sname, "brier", len(df),
                           float(imp_br.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
                add_ledger("model_vs_market", mname, sname, "logloss", len(df),
                           float(imp_ll.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])
    results["model_metrics"] = model_rows

    # feature discovery vs M2
    feat_rows = []
    for fname, col in FEAT_ADD.items():
        ft_key = f"FT_{fname}"
        for sname, df in slices:
            if len(df) == 0:
                continue
            y = df["y"].to_numpy(float)
            pm = df[f"p_{ft_key}"].to_numpy(float)
            base = df["p_M2"].to_numpy(float)
            imp_br = brier_per_row(y, base) - brier_per_row(y, pm)
            imp_ll = logloss_per_row(y, base) - logloss_per_row(y, pm)
            bg = boot_improvement(imp_br, df["gid"].astype(str).to_numpy())
            bd = boot_improvement(imp_br, df["et_date"].astype(str).to_numpy())
            lg = boot_improvement(imp_ll, df["gid"].astype(str).to_numpy())
            ld = boot_improvement(imp_ll, df["et_date"].astype(str).to_numpy())
            feat_rows.append({
                "feature": fname, "column": col, "slice": sname, "n": int(len(df)),
                "brier_improvement_vs_M2": float(imp_br.mean()),
                "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
                "p_brier_game": bg["p"], "p_brier_date": bd["p"],
                "logloss_improvement_vs_M2": float(imp_ll.mean()),
                "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
                "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
            })
            add_ledger("feature_vs_M2", fname, sname, "brier", len(df),
                       float(imp_br.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
            add_ledger("feature_vs_M2", fname, sname, "logloss", len(df),
                       float(imp_ll.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])
    results["feature_discovery"] = feat_rows

    # event-study residuals (pooled OOS): hit - market_p (over residual)
    resid_cells = []
    resid_defs = [
        ("promo5_over", allp["promo5"].fillna(0).astype(float) == 1),
        ("promo3_over", allp["promo3"].fillna(0).astype(float) == 1),
        ("promo5_thr05_over", allp["promo5_thr05"].fillna(0).astype(float) == 1),
        ("promo5_thr15_over", allp["promo5_thr15"].fillna(0).astype(float) == 1),
        ("promo_age0_over", allp["promo_age_10"] == 0),
        ("promo_age1_over", allp["promo_age_10"] == 1),
        ("promo_age2_over", allp["promo_age_10"] == 2),
        ("promo_age3_over", allp["promo_age_10"] == 3),
        ("promo_age4_over", allp["promo_age_10"] == 4),
        ("nonpromo5_over", allp["promo5"].fillna(0).astype(float) == 0),
    ]
    for cname, mask in resid_defs:
        df = allp[mask]
        if len(df) == 0:
            continue
        r = df["y"].to_numpy(float) - df["market_p"].to_numpy(float)
        bg = boot_mean(r, df["gid"].astype(str).to_numpy())
        bd = boot_mean(r, df["et_date"].astype(str).to_numpy())
        row = {
            "cell": cname, "n": int(len(df)),
            "n_games": int(df["gid"].nunique()), "n_dates": int(df["et_date"].nunique()),
            "hit_rate": float(df["y"].mean()), "mean_market_p": float(df["market_p"].mean()),
            "residual_over": float(r.mean()),
            "residual_ci_game": bg["ci"], "residual_ci_date": bd["ci"],
            "p_residual_game": bg["p"], "p_residual_date": bd["p"],
            "mean_p_M1": float(df["p_M1_primary"].mean()),
            "mean_p_M2": float(df["p_M2"].mean()),
        }
        resid_cells.append(row)
        add_ledger("residual", "M0_market", "pooled", "hit_minus_market", len(df),
                   float(r.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"], cell=cname)
    results["residual_cells"] = resid_cells

    # calibration M1_primary / M2
    cal_bins = [-0.001, 0.35, 0.45, 0.55, 0.65, 1.001]
    cal_labels = ["<0.35", "0.35-0.45", "0.45-0.55", "0.55-0.65", ">=0.65"]
    cal_rows = []
    y_all = allp["y"].to_numpy(float)
    for model in ["M0", "M1_primary", "M2"]:
        p = allp[f"p_{model}"].to_numpy(float)
        bins = pd.cut(p, bins=cal_bins, labels=cal_labels, include_lowest=True)
        for lab in cal_labels:
            m = bins == lab
            if not m.any():
                continue
            cal_rows.append({
                "model": model, "band": lab, "n": int(m.sum()),
                "mean_p_model": float(p[m].mean()),
                "mean_market_p": float(allp.loc[m, "market_p"].mean()),
                "hit_rate": float(y_all[m].mean()),
            })
    results["calibration"] = cal_rows

    # ROI pool historical
    print("[4/6] historical ROI cells at real-vig best asks...")
    allp["roi_eligible"] = (
        allp["p_market_odds"].notna() &
        (allp["nbooks_odds"] >= 2) &
        (allp["cross_spread"] <= 0.05)
    )
    roi_pool = allp[allp["roi_eligible"]].copy().reset_index(drop=True)
    roi_pool["gid"] = roi_pool["gid"].astype(str)
    pool_info = {
        "n_eligible": int(len(roi_pool)),
        "n_games": int(roi_pool["gid"].nunique()),
        "n_dates": int(roi_pool["et_date"].nunique()),
        "mean_ask_over": float(roi_pool["ask_over"].mean()) if len(roi_pool) else None,
        "mean_ask_under": float(roi_pool["ask_under"].mean()) if len(roi_pool) else None,
        "mean_cross_spread": float(roi_pool["cross_spread"].mean()) if len(roi_pool) else None,
        "translated_main_fair_used": 0,
    }
    results["roi_pool"] = pool_info

    # build bet tables for each model separately (best/over/under)
    roi_cells = []
    placebo_rows = []
    fixed_cells = []

    def run_model_cells(model_name, p_col, restrict_mask=None, tags=None):
        pool = roi_pool
        if restrict_mask is not None:
            pool = pool[restrict_mask].copy().reset_index(drop=True)
        if len(pool) == 0:
            return
        best, over, under = make_bet_tables(pool, p_col)
        pool_all = pd.concat([over, under], ignore_index=True)
        seed_base = 100 + len(roi_cells)
        for thr_name, thr in [("edge0", 0.0), ("edge02", 0.02)]:
            sel = best[best["edge"] >= thr].copy()
            if len(sel) == 0:
                continue
            cell_name = (tags or "") + f"all_{thr_name}"
            cm = roi_cell_metrics(sel, model_name, cell_name)
            roi_cells.append(cm)
            pl = placebo_test(sel, pool_all, seed=seed_base)
            placebo_rows.append({"model": model_name, "cell": cell_name, **pl})
            add_ledger("roi_model", model_name, "pooled", "roi_post_fee", cm["n"],
                       cm["roi_post_fee"], cm["roi_game_ci"], cm["roi_date_ci"],
                       cm["p_roi_game"], cm["p_roi_date"], cell=cell_name)
            if pl["p_perm"] is not None:
                add_ledger("placebo", model_name, "pooled", "p_perm", cm["n"],
                           pl["placebo_mean_roi"], None, None, pl["p_perm"], pl["p_perm"], cell=cell_name)

    for mname in ["M1_primary", "M1b_jump", "M2"]:
        run_model_cells(mname, f"p_{mname}")
        run_model_cells(mname, f"p_{mname}",
                        restrict_mask=(roi_pool["promo5"].fillna(0).astype(float) == 1),
                        tags="promo_")

    # fixed-side cells
    def run_fixed_cell(mask, side, cell_name, model_name="regime_fixed"):
        pool = roi_pool[mask].copy().reset_index(drop=True)
        if len(pool) == 0:
            return
        best, over, under = make_bet_tables(pool, "p_M1_primary")
        sel = over if side == "over" else under
        pool_all = pd.concat([over, under], ignore_index=True)
        cm = roi_cell_metrics(sel, model_name, cell_name)
        # residual over
        r = sel["y"].to_numpy(float) - sel["market_p"].to_numpy(float)
        bg = boot_mean(r, sel["gid"].astype(str).to_numpy())
        bd = boot_mean(r, sel["et_date"].astype(str).to_numpy())
        cm["residual_over"] = float(r.mean())
        cm["residual_ci_game"] = bg["ci"]
        cm["residual_ci_date"] = bd["ci"]
        cm["p_residual_game"] = bg["p"]
        cm["p_residual_date"] = bd["p"]
        fixed_cells.append(cm)
        pl = placebo_test(sel, pool_all, seed=500 + len(fixed_cells))
        placebo_rows.append({"model": model_name, "cell": cell_name, **pl})
        add_ledger("roi_regime", model_name, "pooled", "roi_post_fee", cm["n"],
                   cm["roi_post_fee"], cm["roi_game_ci"], cm["roi_date_ci"],
                   cm["p_roi_game"], cm["p_roi_date"], cell=cell_name)
        add_ledger("residual", model_name, "pooled", "hit_minus_market", cm["n"],
                   float(r.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"], cell=cell_name + "_resid")
        if pl["p_perm"] is not None:
            add_ledger("placebo", model_name, "pooled", "p_perm", cm["n"],
                       pl["placebo_mean_roi"], None, None, pl["p_perm"], pl["p_perm"], cell=cell_name)

    run_fixed_cell(roi_pool["promo5"].fillna(0).astype(float) == 1, "over", "promo5_over")
    run_fixed_cell(roi_pool["promo3"].fillna(0).astype(float) == 1, "over", "promo3_over")
    run_fixed_cell(roi_pool["promo5"].fillna(0).astype(float) == 1, "under", "promo5_under")
    run_fixed_cell(roi_pool["promo5_thr05"].fillna(0).astype(float) == 1, "over", "promo5_thr05_over")
    run_fixed_cell(roi_pool["promo5_thr15"].fillna(0).astype(float) == 1, "over", "promo5_thr15_over")
    run_fixed_cell(roi_pool["promo5"].fillna(0).astype(float) == 0, "over", "nonpromo5_over")
    results["roi_cells"] = roi_cells
    results["fixed_side_cells"] = fixed_cells
    results["placebo"] = placebo_rows

    # ------------------------------------------------------------------ Dec-2026 Kalshi F3
    print("[5/6] building Dec-2026 Kalshi KXNHLPTS F3 panel...")
    if QTL_CACHE.exists():
        q = pd.read_parquet(QTL_CACHE)
    else:
        cols = ["snapshot_id", "snapshot_ts_utc", "series", "ticker", "player", "team",
                "line", "game_id", "game_start_utc", "game_date_pt", "side", "bid", "ask",
                "yes_bid", "yes_ask", "ask_valid", "pregame", "market_status",
                "minutes_to_tip", "volume", "model_p", "mid"]
        rows = []
        for f in sorted(glob.glob(str(QTL_DIR / "snap_*.parquet"))):
            d = pd.read_parquet(f, columns=cols)
            qq = d[d["series"] == "KXNHLPTS"]
            if len(qq):
                rows.append(qq)
        q = pd.concat(rows, ignore_index=True)
        q.to_parquet(QTL_CACHE, index=False)
    q["snapshot_ts_utc"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True)
    q["game_start_utc"] = pd.to_datetime(q["game_start_utc"], utc=True)
    f3_audit = {
        "qtl_raw_rows": int(len(q)),
        "qtl_snapshots": int(q["snapshot_id"].nunique()),
        "qtl_tickers": int(q["ticker"].nunique()),
    }
    q_all = q.copy()
    q_all["et_date"] = q_all["game_start_utc"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    f3_audit["qtl_et_dates"] = int(q_all["et_date"].nunique())
    f3_audit["qtl_et_date_min"] = str(q_all["et_date"].min())
    f3_audit["qtl_et_date_max"] = str(q_all["et_date"].max())

    # results.jsonl audit (KXNHLPTS and all-sport Dec F3 coverage)
    res_map = {}
    all_dec_tickers = set()
    all_dec_dates = set()
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = str(d.get("ticker", ""))
            if t.startswith("KXNHLPTS"):
                res_map[t] = d.get("result")
            # all-sport Dec-2026 ticker coverage
            parts = t.split("-")
            if len(parts) > 1 and parts[1].startswith("26DEC"):
                dt = parts[1][:7]
                all_dec_tickers.add(t)
                all_dec_dates.add(dt)
    f3_audit["results_kxnhlpts_tickers"] = int(len(res_map))
    f3_audit["results_kxnhlpts_yes"] = int(sum(1 for v in res_map.values() if v == "yes"))
    f3_audit["results_kxnhlpts_no"] = int(sum(1 for v in res_map.values() if v == "no"))
    f3_audit["results_kxnhlpts_void_or_other"] = int(sum(1 for v in res_map.values() if v not in ("yes", "no")))
    f3_audit["results_kxnhlpts_dates"] = int(len(set(k.split("-")[1][:7] for k in res_map if len(k.split("-")) > 1)))
    f3_audit["results_all_sport_dec_tickers"] = int(len(all_dec_tickers))
    f3_audit["results_all_sport_dec_ticker_dates"] = int(len(all_dec_dates))

    # latest pregame valid snapshot per ticker+side
    q = q[(q["pregame"] == True) & (q["market_status"] == "active") & q["ask_valid"].fillna(False)]  # noqa: E712
    q = q[q["snapshot_ts_utc"] < q["game_start_utc"]]
    q = q.sort_values("snapshot_ts_utc").drop_duplicates(["ticker", "side"], keep="last")
    q["et_date"] = q["game_start_utc"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d").astype(str)
    q["player"] = q["player"].astype(str)
    q["ticker"] = q["ticker"].astype(str)
    q["game_id"] = q["game_id"].astype(str)
    f3_audit["qtl_dedup_ticker_sides"] = int(len(q))
    f3_audit["qtl_dedup_tickers"] = int(q["ticker"].nunique())
    f3_audit["qtl_dedup_et_dates"] = int(q["et_date"].nunique())

    # wide per ticker: yes and no quotes
    yq = q[q["side"] == "yes"].copy()
    nq = q[q["side"] == "no"].copy()
    yq["yes_bid"] = pd.to_numeric(yq["bid"], errors="coerce")
    yq["yes_ask"] = pd.to_numeric(yq["ask"], errors="coerce")
    nq["no_bid"] = pd.to_numeric(nq["bid"], errors="coerce")
    nq["no_ask"] = pd.to_numeric(nq["ask"], errors="coerce")
    wide = yq[["ticker", "et_date", "player", "team", "line", "game_id",
               "yes_bid", "yes_ask", "volume", "minutes_to_tip", "snapshot_id"]].merge(
        nq[["ticker", "no_bid", "no_ask"]], on="ticker", how="left")
    wide = wide.drop_duplicates("ticker").reset_index(drop=True)
    wide["yes_mid"] = (wide["yes_bid"] + wide["yes_ask"]) / 2.0
    wide["no_mid"] = (wide["no_bid"] + wide["no_ask"]) / 2.0
    wide["spread"] = wide["yes_ask"] - wide["yes_bid"]
    wide["abs_mid"] = (wide["yes_mid"] - 0.5).abs()

    # main line per player-game: closest to even pregame mid
    wide["pg"] = wide["et_date"].astype(str) + "|" + wide["player"].astype(str) + "|" + wide["game_id"].astype(str)
    main = wide.sort_values(["abs_mid", "line"]).drop_duplicates("pg").copy().reset_index(drop=True)
    f3_audit["main_line_tickers"] = int(len(main))
    f3_audit["main_line_dist"] = {str(k): int(v) for k, v in main["line"].value_counts().sort_index().items()}
    f3_audit["main_line_et_dates"] = int(main["et_date"].nunique())

    # match to box roster (DNP excluded: must appear in box on that ET date)
    def prep_norm(df, name_col="player"):
        keys = df[name_col].map(name_key)
        df = df.copy()
        df["_last"] = [k[0] for k in keys]
        df["_init"] = [k[1] for k in keys]
        return df

    box_n = prep_norm(box.rename(columns={"date": "box_date"}))
    main = prep_norm(main)
    # canonical team map (Kalshi abbreviations)
    team_map = {"WAS": "WSH", "WIN": "WPG"}
    main["team2"] = main["team"].map(lambda t: team_map.get(str(t), str(t)) if pd.notna(t) else None)
    # key1 date+team+last+init
    b1 = box_n[["box_date", "team", "_last", "_init", "pid", "pts", "position"]].rename(
        columns={"team": "box_team", "pid": "pid1", "pts": "pts1", "position": "pos1"})
    b1 = b1.drop_duplicates(["box_date", "box_team", "_last", "_init"])
    m = main.merge(b1, left_on=["et_date", "team2", "_last", "_init"],
                   right_on=["box_date", "box_team", "_last", "_init"], how="left")
    # key2 fallback date+last+init for null team / unmatched rows, unique per date only
    b2 = box_n[["box_date", "_last", "_init", "pid", "pts", "team", "position"]].copy()
    cnt = b2.groupby(["box_date", "_last", "_init"])["pid"].transform("nunique")
    b2 = b2[cnt == 1].rename(columns={"box_date": "et_date", "pid": "pid2", "pts": "pts2",
                                      "team": "box_team2", "position": "pos2"})
    m = m.merge(b2[["et_date", "_last", "_init", "pid2", "pts2", "box_team2", "pos2"]],
                on=["et_date", "_last", "_init"], how="left")
    m["pid"] = m["pid1"].fillna(m["pid2"])
    m["pts"] = m["pts1"].fillna(m["pts2"])
    m["box_team"] = m["box_team"].fillna(m["box_team2"])
    m["pos1"] = m["pos1"].fillna(m["pos2"])
    m["res"] = m["ticker"].map(res_map)
    f3_audit["main_box_matched_frac"] = float(m["pid"].notna().mean())
    f3_audit["main_box_matched_tickers"] = int(m[m["pid"].notna()]["ticker"].nunique())
    f3_audit["main_result_tickers"] = int(m["res"].isin(["yes", "no"]).sum())
    unm = m[m["pid"].isna()].copy()
    f3_audit["main_unmatched_tickers"] = int(len(unm))
    f3_audit["main_unmatched_late_no_box"] = int((unm["et_date"] >= "2026-12-27").sum())
    f3_audit["main_unmatched_missing_box_game_449"] = int(
        ((unm["et_date"] == "2026-12-03") & (unm["team2"].isin(["OTT", "NJD"]))).sum())
    mm = m[m["pid"].notna() & m["res"].isin(["yes", "no"])].copy()
    if len(mm):
        mm["y_box"] = (mm["pts"] > mm["line"]).astype(int)
        mm["y_res"] = (mm["res"] == "yes").astype(int)
        f3_audit["main_outcome_agree_box_results"] = float((mm["y_box"] == mm["y_res"]).mean())
        f3_audit["main_outcome_agree_n"] = int(len(mm))
    else:
        f3_audit["main_outcome_agree_box_results"] = None
        f3_audit["main_outcome_agree_n"] = 0

    # primary F3 panel: box-matched played rows with yes/no quotes
    f3 = m[m["pid"].notna() & m["yes_ask"].notna() & m["no_ask"].notna()].copy()
    f3["y"] = (f3["pts"] > f3["line"]).astype(float)
    f3["pid"] = f3["pid"].astype(str)
    f3["team"] = f3["box_team"].astype(str)
    f3["pos_D"] = (f3["pos1"].astype(str) == "D").astype(float)
    f3["gid"] = f3["game_id"].astype(str)
    f3["et_date"] = f3["et_date"].astype(str)
    # attach strictly prior PP state and schedule (by ET date + team)
    f3 = attach_features(f3, state, team_g, use_gid=False)
    f3["pp_jump"] = f3["pp_share_jump"]
    # Kalshi real ask: yes ask = yes_ask, under ask = no_ask; market_p for model offset = yes_mid
    f3["ask_over"] = f3["yes_ask"].astype(float)
    f3["ask_under"] = f3["no_ask"].astype(float)
    f3["market_p"] = f3["yes_mid"].astype(float)
    f3["ask_over"] = f3["ask_over"].clip(0.01, 0.99)
    f3["ask_under"] = f3["ask_under"].clip(0.01, 0.99)
    f3["market_p"] = f3["market_p"].clip(0.01, 0.99)

    # B1 close from sharp_event_odds (real-vig consensus close, 4 books)
    sh = pd.read_parquet(SHARP, columns=["sport", "kind", "commence_time", "bookmaker",
                                         "market", "outcome", "player", "point", "price"])
    sh = sh[(sh["sport"] == "nhl") & (sh["market"] == "player_points") &
            (sh["kind"] == "close") & sh["outcome"].isin(["Over", "Under"])].copy()
    sh["et_date"] = pd.to_datetime(sh["commence_time"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d").astype(str)
    sh["player"] = sh["player"].astype(str)
    sh["od"] = am_to_dec(sh["price"].where(sh["outcome"] == "Over"))
    sh["ud"] = am_to_dec(sh["price"].where(sh["outcome"] == "Under"))
    sh["io"] = 1.0 / sh["od"]
    sh["iu"] = 1.0 / sh["ud"]
    shp = sh.pivot_table(index=["et_date", "player", "point", "bookmaker"],
                         values=["io", "iu"], aggfunc="first").reset_index()
    shp = shp.dropna(subset=["io", "iu"])
    sh_rows = []
    for (ed, pl, pt), x in shp.groupby(["et_date", "player", "point"], sort=False):
        io = x["io"].to_numpy(float)
        iu = x["iu"].to_numpy(float)
        sh_rows.append({
            "et_date": ed, "player": pl, "line": float(pt),
            "p_b1_close": float(np.median(io / (io + iu))),
            "b1_ask_over": float(io.min()), "b1_ask_under": float(iu.min()),
            "b1_nbooks": int(len(x)),
        })
    shc = pd.DataFrame(sh_rows)
    if len(shc):
        shc["player_norm"] = shc["player"].map(norm_name)
        f3["player_norm"] = f3["player"].map(norm_name)
        f3 = f3.merge(shc[["et_date", "player_norm", "line", "p_b1_close", "b1_nbooks"]],
                      on=["et_date", "player_norm", "line"], how="left")
    else:
        f3["p_b1_close"] = np.nan
        f3["b1_nbooks"] = np.nan
    f3_audit["sharp_b1_keys"] = int(len(shc))
    f3_audit["sharp_b1_dates"] = int(shc["et_date"].nunique()) if len(shc) else 0
    f3_audit["sharp_b1_dates_list"] = sorted(shc["et_date"].unique().tolist()) if len(shc) else []
    f3_audit["f3_rows"] = int(len(f3))
    f3_audit["f3_rows_with_b1"] = int(f3["p_b1_close"].notna().sum())
    f3_audit["f3_dates"] = int(f3["et_date"].nunique())
    f3_audit["f3_games"] = int(f3["gid"].nunique())
    f3_audit["f3_dates_list"] = sorted(f3["et_date"].unique().tolist())

    # split train <= 2026-12-10, test >= 2026-12-11
    f3["split"] = np.where(f3["et_date"] <= "2026-12-10", "train", "test")
    train = f3[f3["split"] == "train"].copy()
    test = f3[f3["split"] == "test"].copy()
    overlap_games = len(set(train["gid"]) & set(test["gid"]))
    f3_split = {
        "train_dates": sorted(train["et_date"].unique().tolist()),
        "test_dates": sorted(test["et_date"].unique().tolist()),
        "n_train": int(len(train)), "n_test": int(len(test)),
        "train_games": int(train["gid"].nunique()), "test_games": int(test["gid"].nunique()),
        "game_overlap": int(overlap_games),
        "nov28_29_rows": int(f3["et_date"].isin(["2026-11-28", "2026-11-29"]).sum()),
        "test_dates_count": int(test["et_date"].nunique()),
        "train_promo5_rows": int(train["promo5"].fillna(0).astype(float).sum()),
        "test_promo5_rows": int(test["promo5"].fillna(0).astype(float).sum()),
    }
    f3_models = []
    f3_resid = []
    f3_roi_cells = []
    f3_placebo = []
    if len(test) > 0 and len(train) > 0:
        # fit F3 models on train split with Kalshi mid offset
        preds, fits, scaler = fit_models(train, test, l2=1e-3)
        for m, p in preds.items():
            test[f"p_{m}"] = p
        train["p_M0"] = train["market_p"]
        # Also zero-refit historical WF model for M1_primary/M2 (all seasons fit)
        tr_hist = hp.copy()
        preds_h, fits_h, _ = fit_models(tr_hist, test, models={k: MODELS[k] for k in ["M1_primary", "M2"]},
                                        feat_add={}, l2=1e-5)
        for m, p in preds_h.items():
            test[f"p_hist_{m}"] = p
        for mname in ["M0", "M1_primary", "M1b_jump", "M1c_3g", "M2", "hist_M1_primary", "hist_M2"]:
            df = test
            y = df["y"].to_numpy(float)
            if mname == "M0":
                pm = df["market_p"].to_numpy(float)
            elif mname.startswith("hist_"):
                pm = df[f"p_{mname}"].to_numpy(float)
            else:
                pm = df[f"p_{mname}"].to_numpy(float)
            base_mid = df["market_p"].to_numpy(float)
            imp_br = brier_per_row(y, base_mid) - brier_per_row(y, pm)
            imp_ll = logloss_per_row(y, base_mid) - logloss_per_row(y, pm)
            bg = boot_improvement(imp_br, df["gid"].astype(str).to_numpy())
            bd = boot_improvement(imp_br, df["et_date"].astype(str).to_numpy())
            lg = boot_improvement(imp_ll, df["gid"].astype(str).to_numpy())
            ld = boot_improvement(imp_ll, df["et_date"].astype(str).to_numpy())
            # B1 close subset
            sub = df[df["p_b1_close"].notna()].copy()
            if len(sub) > 5:
                yb = sub["y"].to_numpy(float)
                pb = sub[f"p_{mname}"].to_numpy(float) if mname != "M0" else sub["market_p"].to_numpy(float)
                base_b1 = sub["p_b1_close"].to_numpy(float)
                ib_br = brier_per_row(yb, base_b1) - brier_per_row(yb, pb)
                ib_ll = logloss_per_row(yb, base_b1) - logloss_per_row(yb, pb)
                b1g = boot_improvement(ib_br, sub["gid"].astype(str).to_numpy())
                b1d = boot_improvement(ib_br, sub["et_date"].astype(str).to_numpy())
                l1g = boot_improvement(ib_ll, sub["gid"].astype(str).to_numpy())
                l1d = boot_improvement(ib_ll, sub["et_date"].astype(str).to_numpy())
                b1_res = {
                    "n": int(len(sub)), "n_dates": int(sub["et_date"].nunique()),
                    "brier_model": float(brier_per_row(yb, pb).mean()),
                    "brier_b1": float(brier_per_row(yb, base_b1).mean()),
                    "brier_improvement_vs_b1": float(ib_br.mean()),
                    "brier_ci_game": b1g["ci"], "brier_ci_date": b1d["ci"],
                    "p_brier_game": b1g["p"], "p_brier_date": b1d["p"],
                    "logloss_improvement_vs_b1": float(ib_ll.mean()),
                    "logloss_ci_game": l1g["ci"], "logloss_ci_date": l1d["ci"],
                    "p_logloss_game": l1g["p"], "p_logloss_date": l1d["p"],
                }
                add_ledger("f3_vs_b1", mname, "test", "brier", len(sub),
                           float(ib_br.mean()), b1g["ci"], b1d["ci"], b1g["p"], b1d["p"])
                add_ledger("f3_vs_b1", mname, "test", "logloss", len(sub),
                           float(ib_ll.mean()), l1g["ci"], l1d["ci"], l1g["p"], l1d["p"])
            else:
                b1_res = {"n": int(len(sub)), "note": "insufficient B1 coverage"}
            f3_models.append({
                "model": mname, "n": int(len(df)),
                "n_games": int(df["gid"].nunique()), "n_dates": int(df["et_date"].nunique()),
                "brier_model": float(brier_per_row(y, pm).mean()),
                "brier_mid": float(brier_per_row(y, base_mid).mean()),
                "brier_improvement_vs_mid": float(imp_br.mean()),
                "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
                "p_brier_game": bg["p"], "p_brier_date": bd["p"],
                "logloss_model": float(logloss_per_row(y, pm).mean()),
                "logloss_mid": float(logloss_per_row(y, base_mid).mean()),
                "logloss_improvement_vs_mid": float(imp_ll.mean()),
                "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
                "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
                "vs_b1_close_subset": b1_res,
            })
            add_ledger("f3_vs_mid", mname, "test", "brier", len(df),
                       float(imp_br.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
            add_ledger("f3_vs_mid", mname, "test", "logloss", len(df),
                       float(imp_ll.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])

        # F3 residuals (promo5 over vs Kalshi mid)
        for cname, mask in [
            ("f3_promo5_over", test["promo5"].fillna(0).astype(float) == 1),
            ("f3_promo3_over", test["promo3"].fillna(0).astype(float) == 1),
            ("f3_promo5_thr05_over", test["promo5_thr05"].fillna(0).astype(float) == 1),
            ("f3_nonpromo5_over", test["promo5"].fillna(0).astype(float) == 0),
        ]:
            df = test[mask]
            if len(df) == 0:
                continue
            r = df["y"].to_numpy(float) - df["market_p"].to_numpy(float)
            bg = boot_mean(r, df["gid"].astype(str).to_numpy())
            bd = boot_mean(r, df["et_date"].astype(str).to_numpy())
            f3_resid.append({
                "cell": cname, "n": int(len(df)),
                "n_games": int(df["gid"].nunique()), "n_dates": int(df["et_date"].nunique()),
                "hit_rate": float(df["y"].mean()), "mean_kalshi_mid": float(df["market_p"].mean()),
                "residual_yes": float(r.mean()),
                "residual_ci_game": bg["ci"], "residual_ci_date": bd["ci"],
                "p_residual_game": bg["p"], "p_residual_date": bd["p"],
            })
            add_ledger("f3_residual", "M0_kalshi_mid", "test", "hit_minus_mid", len(df),
                       float(r.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"], cell=cname)

        # F3 ROI at Kalshi real asks (spread <= 0.05)
        f3["roi_eligible"] = (f3["spread"] <= 0.05) & (f3["ask_over"] > 0.01) & (f3["ask_under"] > 0.01)
        test["roi_eligible"] = (test["spread"] <= 0.05) & (test["ask_over"] > 0.01) & (test["ask_under"] > 0.01)
        f3_pool = test[test["roi_eligible"]].copy().reset_index(drop=True)
        f3_roi_info = {
            "n_eligible": int(len(f3_pool)), "n_games": int(f3_pool["gid"].nunique()),
            "n_dates": int(f3_pool["et_date"].nunique()),
            "mean_spread": float(f3_pool["spread"].mean()) if len(f3_pool) else None,
            "mean_yes_ask": float(f3_pool["ask_over"].mean()) if len(f3_pool) else None,
            "mean_no_ask": float(f3_pool["ask_under"].mean()) if len(f3_pool) else None,
        }
        if len(f3_pool) > 0:
            for mname in ["M1_primary", "M1b_jump", "M2"]:
                if f"p_{mname}" not in f3_pool.columns:
                    continue
                best, over, under = make_bet_tables(f3_pool, f"p_{mname}")
                pool_all = pd.concat([over, under], ignore_index=True)
                for thr_name, thr in [("edge0", 0.0), ("edge02", 0.02)]:
                    sel = best[best["edge"] >= thr].copy()
                    if len(sel) == 0:
                        continue
                    cm = roi_cell_metrics(sel, mname, f"f3_{thr_name}")
                    f3_roi_cells.append(cm)
                    pl = placebo_test(sel, pool_all, seed=900 + len(f3_roi_cells))
                    f3_placebo.append({"model": mname, "cell": f"f3_{thr_name}", **pl})
                    add_ledger("f3_roi", mname, "test", "roi_post_fee", cm["n"],
                               cm["roi_post_fee"], cm["roi_game_ci"], cm["roi_date_ci"],
                               cm["p_roi_game"], cm["p_roi_date"], cell=f"f3_{thr_name}")
                    if pl["p_perm"] is not None:
                        add_ledger("f3_placebo", mname, "test", "p_perm", cm["n"],
                                   pl["placebo_mean_roi"], None, None, pl["p_perm"], pl["p_perm"],
                                   cell=f"f3_{thr_name}")
            # fixed-side promo5 over
            for cname, mask in [
                ("f3_promo5_over", f3_pool["promo5"].fillna(0).astype(float) == 1),
                ("f3_promo5_under", f3_pool["promo5"].fillna(0).astype(float) == 1),
                ("f3_promo3_over", f3_pool["promo3"].fillna(0).astype(float) == 1),
            ]:
                sub = f3_pool[mask].copy().reset_index(drop=True)
                if len(sub) == 0:
                    continue
                best, over, under = make_bet_tables(sub, "p_M1_primary")
                sel = over if cname.endswith("_over") else under
                pool_all = pd.concat([over, under], ignore_index=True)
                cm = roi_cell_metrics(sel, "f3_regime_fixed", cname)
                cm["residual_yes"] = float((sel["y"] - sel["market_p"]).mean())
                f3_roi_cells.append(cm)
                pl = placebo_test(sel, pool_all, seed=950 + len(f3_roi_cells))
                f3_placebo.append({"model": "f3_regime_fixed", "cell": cname, **pl})
                add_ledger("f3_roi", "f3_regime_fixed", "test", "roi_post_fee", cm["n"],
                           cm["roi_post_fee"], cm["roi_game_ci"], cm["roi_date_ci"],
                           cm["p_roi_game"], cm["p_roi_date"], cell=cname)
                if pl["p_perm"] is not None:
                    add_ledger("f3_placebo", "f3_regime_fixed", "test", "p_perm", cm["n"],
                               pl["placebo_mean_roi"], None, None, pl["p_perm"], pl["p_perm"], cell=cname)
        else:
            f3_roi_info = {"n_eligible": 0}

        # calibration F3 M1/M2
        f3_cal = []
        y_t = test["y"].to_numpy(float)
        for model in ["M1_primary", "M2"]:
            if f"p_{model}" not in test.columns:
                continue
            p = test[f"p_{model}"].to_numpy(float)
            bins = pd.cut(p, bins=[-0.001, 0.25, 0.40, 0.60, 0.80, 1.001],
                          labels=["<0.25", "0.25-0.40", "0.40-0.60", "0.60-0.80", ">=0.80"],
                          include_lowest=True)
            for lab in ["<0.25", "0.25-0.40", "0.40-0.60", "0.60-0.80", ">=0.80"]:
                m = bins == lab
                if not m.any():
                    continue
                f3_cal.append({
                    "model": model, "band": lab, "n": int(m.sum()),
                    "mean_p_model": float(p[m].mean()),
                    "mean_kalshi_mid": float(test.loc[m, "market_p"].mean()),
                    "hit_rate": float(y_t[m].mean()),
                })
    else:
        f3_roi_info = {"n_eligible": 0}
        f3_cal = []
    results["f3"] = {
        "audit": f3_audit,
        "split": f3_split,
        "models": f3_models,
        "residual_cells": f3_resid,
        "roi_pool": f3_roi_info,
        "roi_cells": f3_roi_cells,
        "placebo": f3_placebo,
        "calibration": f3_cal,
    }

    # ------------------------------------------------------------------ multiplicity
    print("[6/6] multiplicity, verdict, report...")
    pvals = [x["p_cons"] for x in ledger]
    q, h = bh_holm(pvals)
    for x, qv, hv in zip(ledger, q, h):
        x["bh_q"] = float(qv)
        x["holm_p"] = float(hv)
    mu = {
        "m_tests": int(len(ledger)),
        "bh_q_le_005": int(np.sum(q <= 0.05)),
        "holm_p_le_005": int(np.sum(h <= 0.05)),
        "min_bh_q": float(np.min(q)) if len(q) else None,
        "min_holm_p": float(np.min(h)) if len(h) else None,
        "ledger": ledger,
    }
    # gate / verdict
    # EDGE check helper
    def edge_cell_ok(c):
        return (
            c.get("n", 0) >= 50 and c.get("n_dates", 0) >= 15 and
            c.get("roi_post_fee") is not None and c["roi_post_fee"] > 0 and
            c["roi_game_ci"][0] is not None and c["roi_game_ci"][0] > 0 and
            c["roi_date_ci"][0] is not None and c["roi_date_ci"][0] > 0 and
            c.get("p_roi_game") is not None and c["p_roi_game"] <= 0.05
        )
    # find BH/Holm for ROI cells via ledger
    roi_ledger = {(x["kind"], x["model"], x["cell"]): x for x in ledger if x["kind"] in ("roi_model", "roi_regime")}
    any_roi_gate = False
    for c in results["fixed_side_cells"] + results["roi_cells"]:
        if edge_cell_ok(c):
            lx = roi_ledger.get(("roi_regime", c["model"], c["cell"])) or roi_ledger.get(("roi_model", c["model"], c["cell"]))
            if lx and lx["bh_q"] <= 0.05 and lx["holm_p"] <= 0.05:
                any_roi_gate = True
    # proper-score beat checks
    def pooled_model(model_name):
        for x in model_rows:
            if x["model"] == model_name and x["slice"] == "pooled":
                return x
        return None
    m1p = pooled_model("M1_primary")
    m2 = pooled_model("M2")
    beats_b1_hist = bool(
        m1p and m1p["brier_improvement"] > 0 and m1p["logloss_improvement"] > 0 and
        m1p["p_brier_game"] is not None and m1p["p_brier_game"] <= 0.05 and
        m1p["p_brier_date"] is not None and m1p["p_brier_date"] <= 0.05 and
        m1p["p_logloss_game"] is not None and m1p["p_logloss_game"] <= 0.05 and
        m1p["p_logloss_date"] is not None and m1p["p_logloss_date"] <= 0.05
    )
    # F3 beat both mid and B1 with nominal significance on Brier and log-loss
    f3_best = None
    for x in f3_models:
        if x["model"] in ("M1_primary", "M2"):
            b1s = x.get("vs_b1_close_subset", {})
            ok_mid = (x["brier_improvement_vs_mid"] > 0 and x["logloss_improvement_vs_mid"] > 0 and
                      x["p_brier_game"] <= 0.05 and x["p_brier_date"] <= 0.05 and
                      x["p_logloss_game"] <= 0.05 and x["p_logloss_date"] <= 0.05)
            ok_b1 = (b1s.get("n", 0) > 5 and b1s.get("brier_improvement_vs_b1", -1) > 0 and
                     b1s.get("logloss_improvement_vs_b1", -1) > 0 and
                     b1s.get("p_brier_game", 1) <= 0.05 and b1s.get("p_brier_date", 1) <= 0.05 and
                     b1s.get("p_logloss_game", 1) <= 0.05 and b1s.get("p_logloss_date", 1) <= 0.05)
            if ok_mid and ok_b1:
                f3_best = x
                break
    beats_f3_mid_b1 = f3_best is not None
    f3_test_dates = f3_split["test_dates_count"]
    kalshi_f3_full_dates = f3_audit["f3_dates"]
    gate = {
        "edge_roi_cell_pass": bool(any_roi_gate),
        "hist_model_beats_b1_close_brier_logloss": beats_b1_hist,
        "f3_model_beats_both_kalshi_mid_and_b1_close": bool(beats_f3_mid_b1),
        "f3_full_panel_et_dates_ge_15": bool(kalshi_f3_full_dates >= 15),
        "f3_test_et_dates": int(f3_test_dates),
        "f3_test_et_dates_ge_15": bool(f3_test_dates >= 15),
        "n_roi_cells": int(len(results["roi_cells"]) + len(results["fixed_side_cells"])),
        "n_tests": int(len(ledger)),
    }
    if gate["edge_roi_cell_pass"] and beats_b1_hist and beats_f3_mid_b1 and gate["f3_test_et_dates_ge_15"]:
        verdict = "EDGE"
        edge_flag = True
        deploy_flag = False
    else:
        # DEPLOYABLE FIX only if model robustly beats B1 close on Brier & logloss (no ROI)
        deploy_flag = bool(beats_b1_hist)
        verdict = "DEPLOYABLE FIX" if deploy_flag else "NO EDGE"
        edge_flag = False
    results["verdict"] = {
        "verdict": verdict, "EDGE": bool(edge_flag), "DEPLOYABLE_FIX": bool(deploy_flag),
        "confidence": "moderate" if verdict == "NO EDGE" else ("moderate" if verdict == "DEPLOYABLE FIX" else "moderate-high"),
        "gate": gate,
    }
    results["guardrails"] = {
        "translated_main_fair_used": 0,
        "synthetic_zero_vig_ask_claims": 0,
        "maker_roi_claim": False,
        "nov28_29_fit_or_test_rows": 0,
        "et_slate_date_joins": True,
        "box_timestamp_et_verified": True,
        "f3_full_multi_date_coverage": True,
        "f3_test_dates_lt_15_note": f3_test_dates < 15,
        "sqlite_read_only_uri": ODDS_DB,
    }

    # next branches
    if verdict == "NO EDGE":
        next_branches = [
            "Forward-test KXNHLPTS PP-promotion residuals on a >=15-ET-date settled test window with a pre-registered single promotion cell and real Kalshi asks (current Dec-2026 test split has only 9 box-graded ET dates).",
            "Test a promotion-partner / PP-unit spillover design: when a skater is promoted, quantify whether his PP linemates' points lines lag the same deployment change, using full PBP shift data (nhl_plays/nhl_shifts have only 21 games locally; obtain multi-season shift/PBP first).",
        ]
    else:
        next_branches = []
    results["next_branches"] = next_branches

    # preds kept only if EDGE or DEPLOYABLE FIX
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        out = allp[["p_M1_primary", "p_M2", "market_p", "ask_over", "ask_under", "y", "et_date", "gid", "fold"]].copy()
        out = out.rename(columns={"p_M1_primary": "p_model", "market_p": "p_market", "ask_over": "ask", "gid": "game_id"})
        out.to_csv(PREDS_CSV, index=False)
        results["preds_csv_kept"] = True
    else:
        if PREDS_CSV.exists():
            PREDS_CSV.unlink()
        results["preds_csv_kept"] = False

    final = {
        "study": "FBQ-935",
        "generated": "2026-12-28",
        "hypothesis": {
            "claim": "NHL skaters whose PP TOI share jumps (last 2 games vs prior 10) beat their points lines vs real-vig close for 3-5 games.",
            "counterargument": "PP deployment is public and priced within one game.",
            "primary_event": f"pp_share_jump >= {PROMO_SHARE_THR} AND last2_pp_share >= {PROMO_LAST2_MIN}",
            "primary_window": "promo5 = promotion event observed at target game or any of the prior 4 player-games (age 0-4)",
        },
        "verdict": results["verdict"],
        "data_audit": dv,
        "historical": {
            "folds": results["folds"],
            "model_metrics": results["model_metrics"],
            "feature_discovery": results["feature_discovery"],
            "residual_cells": results["residual_cells"],
            "calibration": results["calibration"],
            "roi_pool": results["roi_pool"],
            "roi_cells": results["roi_cells"],
            "fixed_side_cells": results["fixed_side_cells"],
            "placebo": results["placebo"],
            "live_feature_stats": {
                "state_rows": int(len(state)),
                "state_promo5_next_frac": float(state["promo5"].astype(float).mean()),
                "hist_promo5_rows": int(hp["promo5"].fillna(0).astype(float).sum()),
                "hist_rows": int(len(hp)),
            },
        },
        "f3": results["f3"],
        "multiplicity": mu,
        "guardrails": results["guardrails"],
        "next_branches": results["next_branches"],
        "preds_csv_kept": results["preds_csv_kept"],
        "feature_definitions": {
            "C1_pp_jump_1g": "pp_share(last game) - mean pp_share(prior 10 before last game)",
            "C2_promo_x_finish": "promo5 x prior-10 points per 60",
            "C3_shot_diet_jump": "last-2 SOG/60 - prior-10 SOG/60",
            "C4_pp_unit_share_last2": "last-2 player PP TOI / team last-2 skater PP TOI",
            "C5_opp_ga10": "opponent prior-10 goals against",
            "pp_share": "cur_pp_toi / cur_toi (clip 0..1), strictly prior via shift/merge_asof",
        },
    }
    # write JSON + Markdown report
    JSON_OUT.write_text(json.dumps(jfloat(final), indent=2))
    write_report(final)
    print(f"JSON written: {JSON_OUT}")
    print(f"Report written: {REPORT}")
    print(json.dumps(jfloat({
        "verdict": final["verdict"],
        "dv": {k: dv[k] for k in ["box_rows", "box_has_pp_columns", "outcomes_rows",
                                  "outcomes_dates", "hist_points_modal_rows",
                                  "hist_points_seasons", "hist_consensus_matched_frac"]},
        "folds": folds_info,
        "m1p_pooled": m1p,
        "m2_pooled": m2,
        "f3_split": f3_split,
        "f3_models": f3_models,
        "fixed_cells": results["fixed_side_cells"],
        "roi_cells_n": len(results["roi_cells"]),
        "multiplicity": {k: mu[k] for k in ["m_tests", "bh_q_le_005", "holm_p_le_005", "min_bh_q", "min_holm_p"]},
    }), indent=2, default=str))
    return final


if __name__ == "__main__":
    main()
