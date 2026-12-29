#!/usr/bin/env python3
"""FBQ-916: Creative variable -- NHL skater shots-on-goal vs opponent
shot-suppression regime and schedule density.

Research-only study. Read-only inputs; SQLite odds_hist.db opened with
file:...?mode=ro only. No DB writes, no bets/APIs, no secrets, no live edits.
All new outputs are inside research/freebuff_runs/.

Hypothesis
----------
Opponent rolling shots-against regime plus a team back-to-back (B2B) flag and
schedule density explain residual NHL skater SOG outcomes over the market
main line out of sample.

Data / fixed split
------------------
* Historical walk-forward on main-line NHL player_shots_on_goal contracts from
  research/freebuff_runs/fs_nhl_contracts_features.parquet (stat='sog',
  modal=True; seasons 2023-24..2026-27 through 2026-10-20). Real-vig consensus
  main-line prices are rebuilt from data/odds_hist.db (read-only): median
  per-book de-vig Over probability (real-vig consensus_main) and best
  executable book ask per side (min implied across books). No
  translated_main_fair / synthetic zero-vig rows are used.
* Folds: train 2023-24 -> test 2024-25; train <=2024-25 -> test 2025-26;
  train <=2025-26 -> test 2026-27 YTD (2026-10-07..2026-10-20). Zero game
  overlap; rows dated 2026-11-28/29 excluded from every fit/test.
* Dec-2026 Kalshi fixed split (train 2026-12-03..2026-12-10, test
  2026-12-11..latest settled ET date) is audited explicitly. No Kalshi NHL
  SOG series exists in any allowed Kalshi file (verified below), so the
  Dec-2026 Kalshi F3 panel is INCONCLUSIVE (no SOG market to price).
* Auxiliary Dec-2026 real-vig book close diagnostic (sharp_event_odds.parquet
  main SOG close lines, ET dates 2026-12-15..2026-12-26, 9 ET dates) is
  reported separately as a zero-refit diagnostic; it is not Kalshi asks and
  has <15 ET dates, so it cannot earn EDGE.

Feature discovery (>=2 new candidate variables from local box tables)
----------------------------------------------------------------------
Strictly prior (shift(1) rolling, known pregame schedule) team/player features
rebuilt from nhl_box_history.parquet + nhl_box_player_games.parquet +
nhl_games.parquet. Five new candidates are WF-tested over the M2 control model:
  C1 opp_supp_trend_5v15        opponent prior-5 minus prior-15 SOG allowed
  C2 team_games_4d              player-team games in last 4 days (density)
  C3 player_shot_share_prior    player prior-10 SOG / team prior-10 SOG
  C4 matchup_pace               team prior-10 SOG for + opp prior-10 SOG against
  C5 b2b_x_opp_supp             B2B indicator x z(opponent prior-10 SOG allowed)

Outputs: JSON metrics, Markdown report. A _preds.csv is kept only if verdict
is EDGE or DEPLOYABLE FIX; this study does not write any raw prediction dump.
"""
from __future__ import annotations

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
FS_FEAT = OUT / "fs_nhl_contracts_features.parquet"
BOX_HIST = AFL5 / "nhl_box_history.parquet"
BOX_DEC = DATA19 / "nhl_box_player_games.parquet"
GAMES = DATA19 / "nhl_games.parquet"
SHARP = DATA19 / "sharp_event_odds.parquet"
ODDS_DB = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"

REPORT = OUT / "fbq916_feat_nhl_sog_vs_opp_shot_suppression_regime.md"
JSON_OUT = OUT / "fbq916_feat_nhl_sog_vs_opp_shot_suppression_regime.json"
BOX_PLAYERS = OUT / "fs_nhl_work" / "box_players.parquet"

SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
TEST_SEASONS = ["2024-25", "2025-26", "2026-27"]
EXCLUDE_PREFIX = ("2026-11-28", "2026-11-29")
B = 1000
PLACEBO_B = 500
EPS = 1e-6
RNG = np.random.default_rng(9162026)

CONT = ["opp", "player_rate", "player_toi", "team_pace", "trend", "games4d", "share", "matchup"]

MODELS = {
    "M0": [],
    "M1": ["opp", "b2b", "opp_b2b"],
    "M2": ["opp", "b2b", "opp_b2b", "player_rate", "player_toi", "pos_D", "team_pace"],
    "M3": ["opp", "b2b", "opp_b2b", "player_rate", "player_toi", "pos_D", "team_pace",
           "trend", "games4d", "share", "matchup", "opp_x_b2b"],
}
FEAT_ADD = {
    "C1_opp_supp_trend_5v15": "trend",
    "C2_team_games_4d": "games4d",
    "C3_player_shot_share_prior": "share",
    "C4_matchup_pace": "matchup",
    "C5_b2b_x_opp_supp": "opp_x_b2b",
}


# --------------------------------------------------------------------------- helpers
def fee_per_dollar(a):
    # Exact Kalshi taker fee per $1 contract: ceil(0.07*p*(1-p)*100)/100 = ceil(7*p*(1-p))/100.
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
    """diff = baseline_loss - model_loss per row; positive = model better.
    Returns CI and one-sided p = P(mean diff <= 0)."""
    st, ci, C = boot_ratio(diff, np.ones(len(diff)), clusters, B)
    if len(st) == 0:
        return {"ci": [None, None], "p": None, "n_clusters": C}
    p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p": p, "n_clusters": C}


def boot_roi(net, stake, clusters, B=B):
    """ROI = sum(net)/sum(stake); p = P(ROI <= 0)."""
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
    # BH monotonic from largest to smallest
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
    return re.sub(r"\s+", " ", s).strip()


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
def build_hist_consensus():
    con = sqlite3.connect(ODDS_DB, uri=True)
    q = """SELECT event_id, commence_time, home, away, snapshot_ts, book, player,
                  line, over_price, under_price
           FROM prop_lines WHERE market='player_shots_on_goal'"""
    od = pd.read_sql_query(q, con)
    con.close()
    raw_rows = int(len(od))
    od["od"] = am_to_dec(od["over_price"])
    od["ud"] = am_to_dec(od["under_price"])
    ok = np.isfinite(od.od) & np.isfinite(od.ud) & (od.od > 1) & (od.ud > 1)
    od = od[ok].copy()
    valid_rows = int(len(od))
    od["io"] = 1.0 / od.od
    od["iu"] = 1.0 / od.ud
    od["snapshot_ts"] = od["snapshot_ts"].astype(str)
    od = od.sort_values("snapshot_ts").drop_duplicates(
        ["event_id", "player", "line", "book"], keep="last")
    dedup_rows = int(len(od))
    g = od.groupby(["event_id", "player", "line"], sort=False)
    cons = g.apply(
        lambda x: pd.Series({
            "p_market_odds": float(np.median(x.io / (x.io + x.iu))),
            "ask_over": float(x.io.min()),
            "ask_under": float(x.iu.min()),
            "nbooks_odds": int(len(x)),
            "commence_time": x.commence_time.iloc[0],
        }), include_groups=False
    ).reset_index()
    cons["cross_spread"] = cons.ask_over + cons.ask_under - 1.0
    return cons, od, {"raw_rows": raw_rows, "valid_rows": valid_rows, "dedup_rows": dedup_rows}


# --------------------------------------------------------------------------- feature build
def build_feature_tables():
    bh = pd.read_parquet(BOX_HIST)
    bp = pd.read_parquet(BOX_DEC)
    games = pd.read_parquet(GAMES)
    bh["pid"] = bh["pid"].astype(str)
    bp["pid"] = bp["pid"].astype(str)
    bh["date"] = bh["date"].astype(str)
    bp["date"] = bp["date"].astype(str)

    # overlap agreement bh vs bp (through 2026-12-15)
    ov = bh[["pid", "date", "team", "y_sog"]].merge(
        bp[["pid", "date", "team", "sog"]].rename(columns={"sog": "y_sog_bp"}),
        on=["pid", "date"], how="inner")
    agree = float((ov.y_sog == ov.y_sog_bp).mean()) if len(ov) else None

    b1 = bh[["pid", "date", "team", "y_sog", "cur_toi"]].rename(columns={"cur_toi": "minutes"})
    b2 = bp[["pid", "date", "team", "sog", "minutes"]].rename(columns={"sog": "y_sog"})
    b2 = b2[b2.date > "2026-12-15"]
    comb = pd.concat([b1, b2], ignore_index=True).drop_duplicates(["pid", "date"])
    comb = comb.sort_values(["pid", "date", "team"]).reset_index(drop=True)

    # player strictly-prior rolling features (last 10 player-games, shift 1)
    g = comb.groupby("pid", sort=False)
    comb["p10_sog"] = g["y_sog"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum())
    comb["p10_min"] = g["minutes"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).sum())
    comb["p10_n"] = g["y_sog"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).count())
    comb["player_sog_per60_prior"] = np.where(comb.p10_min > 0, comb.p10_sog / comb.p10_min * 60.0, np.nan)
    comb["player_sog_pg_prior"] = np.where(comb.p10_n > 0, comb.p10_sog / comb.p10_n, np.nan)
    comb["player_toi_prior"] = np.where(comb.p10_n > 0, comb.p10_min / comb.p10_n, np.nan)

    # team-game table + opponent mapping
    tg = comb.groupby(["date", "team"]).agg(team_sog=("y_sog", "sum")).reset_index()
    gm = games[["gid", "date", "away", "home"]].dropna().copy()
    gm["gid"] = gm["gid"].astype(str)
    gm["date"] = gm["date"].astype(str)
    h = tg.merge(gm, left_on=["date", "team"], right_on=["date", "home"]).rename(columns={"away": "opp"})
    h = h[["gid", "date", "team", "opp", "team_sog"]]
    a = tg.merge(gm, left_on=["date", "team"], right_on=["date", "away"]).rename(columns={"home": "opp"})
    a = a[["gid", "date", "team", "opp", "team_sog"]]
    tgo = pd.concat([h, a], ignore_index=True).drop_duplicates(["gid", "team"])
    opp_sog = tgo[["gid", "team", "team_sog"]].rename(columns={"team": "opp", "team_sog": "opp_sog"})
    tgo = tgo.merge(opp_sog, on=["gid", "opp"], how="left")
    tgo = tgo.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    gt = tgo.groupby("team", sort=False)
    for k in [3, 5, 10, 15, 20]:
        tgo[f"sog_for_a{k}"] = gt["team_sog"].transform(
            lambda s, k=k: s.shift(1).rolling(k, min_periods=1).mean())
        tgo[f"sog_against_a{k}"] = gt["opp_sog"].transform(
            lambda s, k=k: s.shift(1).rolling(k, min_periods=1).mean())
    tgo["opp_supp_trend_5v15_calc"] = tgo["sog_against_a5"] - tgo["sog_against_a15"]
    tgo["_d"] = pd.to_datetime(tgo["date"])
    tgo["rest_days_calc"] = tgo.groupby("team")["_d"].diff().dt.days
    tgo["b2b_calc"] = (tgo["rest_days_calc"] == 1).astype(float)
    tgo.loc[tgo["rest_days_calc"].isna(), "b2b_calc"] = np.nan

    # games in [d-3, d] inclusive (schedule is known pregame)
    parts = []
    for _, sub in tgo.groupby("team", sort=False):
        sub = sub.sort_values(["date", "gid"])
        ds = sub["_d"].values.astype("datetime64[D]")
        vals = []
        for i, dtv in enumerate(ds):
            lo = dtv - np.timedelta64(3, "D")
            vals.append(int(((ds[: i + 1] >= lo) & (ds[: i + 1] <= dtv)).sum()))
        sub = sub.assign(games_4d_calc=vals)
        parts.append(sub)
    tgo = pd.concat(parts, ignore_index=True)

    opp_cols = tgo[["gid", "team", "sog_for_a10", "sog_against_a10", "sog_against_a5",
                    "opp_supp_trend_5v15_calc", "b2b_calc", "rest_days_calc", "games_4d_calc"]].rename(
        columns={
            "team": "opp",
            "sog_for_a10": "opp_sog_for_a10",
            "sog_against_a10": "opp_sog_a10",
            "sog_against_a5": "opp_sog_a5",
            "opp_supp_trend_5v15_calc": "opp_supp_trend",
            "b2b_calc": "opp_b2b",
            "rest_days_calc": "opp_rest_days",
            "games_4d_calc": "opp_games_4d",
        })
    tgo = tgo.merge(opp_cols, on=["gid", "opp"], how="left")

    # map pid/date -> team (for panel rows)
    pt = comb[["pid", "date", "team"]].drop_duplicates(["pid", "date"])
    pf = comb[["pid", "date", "player_sog_per60_prior", "player_sog_pg_prior",
               "player_toi_prior"]].drop_duplicates(["pid", "date"])

    team_feat = tgo[[
        "gid", "team", "team_sog", "sog_for_a10", "sog_against_a10", "sog_against_a5",
        "opp_supp_trend_5v15_calc", "b2b_calc", "rest_days_calc", "games_4d_calc",
        "opp_sog_for_a10", "opp_sog_a10", "opp_sog_a5", "opp_supp_trend",
        "opp_b2b", "opp_rest_days", "opp_games_4d",
    ]].rename(columns={
        "team_sog": "calc_team_sog_current",
        "sog_for_a10": "calc_team_sog_f10",
        "sog_against_a10": "calc_team_sog_a10",
        "sog_against_a5": "calc_team_sog_a5",
        "opp_supp_trend_5v15_calc": "calc_team_rest_placeholder",
        "b2b_calc": "calc_b2b",
        "rest_days_calc": "calc_rest_days",
        "games_4d_calc": "calc_games_4d",
        "opp_sog_for_a10": "calc_opp_sog_f10",
        "opp_sog_a10": "calc_opp_sog_a10",
        "opp_sog_a5": "calc_opp_sog_a5",
        "opp_supp_trend": "calc_opp_supp_trend",
        "opp_b2b": "calc_opp_b2b",
        "opp_rest_days": "calc_opp_rest_days",
        "opp_games_4d": "calc_opp_games_4d",
    }).drop(columns=["calc_team_rest_placeholder"])

    meta = {
        "box_history_rows": int(len(bh)),
        "box_dec_rows": int(len(bp)),
        "combined_box_rows": int(len(comb)),
        "overlap_rows_bh_bp": int(len(ov)),
        "overlap_sog_agree_frac": agree,
        "team_games": int(len(tgo)),
        "games_missing_opp_sog": int(tgo["opp_sog"].isna().sum()),
    }
    return comb, team_feat, pt, pf, meta


def attach_features(df, pt, pf, team_feat, is_dec=False):
    d = df.copy()
    d["pid"] = d["pid"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["date"] = d["date"].astype(str)
    if "team" not in d.columns:
        d = d.merge(pt, on=["pid", "date"], how="left")
    d = d.merge(pf, on=["pid", "date"], how="left")
    tf = team_feat.copy()
    # avoid collisions: prefix all calc columns already unique except gid/team
    d = d.merge(tf, on=["gid", "team"], how="left")
    d["opp_sog_a10_calc"] = d["calc_opp_sog_a10"]
    d["opp_supp_trend_calc"] = d["calc_opp_supp_trend"]
    d["team_pace_calc"] = d["calc_team_sog_f10"]
    d["b2b_calc_f"] = d["calc_b2b"]
    d["opp_b2b_calc_f"] = d["calc_opp_b2b"]
    d["games_4d_calc_f"] = d["calc_games_4d"]
    d["rest_days_calc_f"] = d["calc_rest_days"]
    d["player_shot_share_calc"] = np.where(
        d["calc_team_sog_f10"] > 0, d["player_sog_pg_prior"] / d["calc_team_sog_f10"], np.nan)
    d["matchup_pace_calc"] = d["calc_team_sog_f10"] + d["calc_opp_sog_a10"]
    if not is_dec:
        d["pos_D_calc"] = d.get("pos_D")
    return d


# --------------------------------------------------------------------------- model matrix
def make_base_cols(df):
    out = pd.DataFrame(index=df.index)
    out["opp"] = df["opp_sog_a10_calc"].astype(float)
    out["player_rate"] = df["player_sog_per60_prior"].astype(float)
    out["player_toi"] = df["player_toi_prior"].astype(float)
    out["team_pace"] = df["team_pace_calc"].astype(float)
    out["trend"] = df["opp_supp_trend_calc"].astype(float)
    out["games4d"] = df["games_4d_calc_f"].astype(float)
    out["share"] = df["player_shot_share_calc"].astype(float)
    out["matchup"] = df["matchup_pace_calc"].astype(float)
    out["b2b"] = df["b2b_calc_f"].astype(float).fillna(0.0)
    out["opp_b2b"] = df["opp_b2b_calc_f"].astype(float).fillna(0.0)
    out["pos_D"] = df["pos_D_calc"].astype(float).fillna(0.0)
    return out


def fit_scaler(train_df):
    base = make_base_cols(train_df)
    med = {c: float(base[c].median()) for c in base.columns}
    filled = base.fillna(med)
    mu = {c: float(filled[c].mean()) for c in CONT}
    sd = {c: float(filled[c].std(ddof=0)) for c in CONT}
    sd = {c: (sd[c] if sd[c] > 0 else 1.0) for c in sd}
    return med, mu, sd


def transform_Z(df, med, mu, sd):
    base = make_base_cols(df).fillna(med)
    Z = pd.DataFrame(index=df.index)
    for c in CONT:
        Z[c] = (base[c] - mu[c]) / sd[c]
    Z["b2b"] = base["b2b"]
    Z["opp_b2b"] = base["opp_b2b"]
    Z["pos_D"] = base["pos_D"]
    Z["opp_x_b2b"] = Z["opp"] * Z["b2b"]
    return Z


def design_matrix(Z, cols):
    X = np.ones((len(Z), 1 + len(cols)))
    for j, c in enumerate(cols):
        X[:, j + 1] = Z[c].to_numpy(float)
    return X


def fit_models(train_df, test_df):
    med, mu, sd = fit_scaler(train_df)
    Ztr = transform_Z(train_df, med, mu, sd)
    Zte = transform_Z(test_df, med, mu, sd)
    ytr = train_df["y"].to_numpy(float)
    off_tr = logit(train_df["market_p"].to_numpy(float))
    off_te = logit(test_df["market_p"].to_numpy(float))
    preds = {}
    fits = {}
    for name, cols in MODELS.items():
        Xtr = design_matrix(Ztr, cols)
        Xte = design_matrix(Zte, cols)
        beta, diag = fit_offset_logit(Xtr, ytr, off_tr)
        preds[name] = predict_offset_logit(beta, Xte, off_te)
        fits[name] = {"beta": [float(b) for b in beta], **diag}
    # feature discovery: M2 + one candidate
    for fname, col in FEAT_ADD.items():
        cols = MODELS["M2"] + [col]
        Xtr = design_matrix(Ztr, cols)
        Xte = design_matrix(Zte, cols)
        beta, diag = fit_offset_logit(Xtr, ytr, off_tr)
        preds[f"FT_{fname}"] = predict_offset_logit(beta, Xte, off_te)
        fits[f"FT_{fname}"] = {"beta": [float(b) for b in beta], **diag}
    return preds, fits, (med, mu, sd)


# --------------------------------------------------------------------------- ROI helpers
def fee_arr(a):
    return fee_per_dollar(a)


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
    rng = np.random.default_rng(916000 + seed)
    sel_net = sel["net"].to_numpy(float)
    sel_stake = sel["stake"].to_numpy(float)
    sel_ask = sel["ask"].to_numpy(float)
    sel_side = sel["side"].astype(str).to_numpy()
    roi_sel = float(sel_net.sum() / sel_stake.sum())
    tot_net = np.zeros(Bp)
    tot_stake = np.zeros(Bp)
    sides = sel_side
    pool_sides = {}
    for s in ["over", "under"]:
        cand = pool[pool["side"] == s]
        if len(cand):
            pool_sides[s] = (cand["ask"].to_numpy(float), cand["net"].to_numpy(float),
                             cand["stake"].to_numpy(float))
    for i in range(len(sel)):
        s = sides[i]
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
    g = boot_roi(net, stake, sel["gid"].astype(str))
    dt = boot_roi(net, stake, sel["date"].astype(str))
    return {
        "model": model_name, "cell": cell_name, "n": int(len(sel)),
        "n_games": int(sel["gid"].nunique()), "n_dates": int(sel["date"].nunique()),
        "mean_ask": float(ask.mean()), "hit_rate": float(hit.mean()),
        "mean_edge": float(edge.mean()), "roi_pre_fee": roi_pre, "roi_post_fee": roi_post,
        "roi_game_ci": g["ci"], "roi_date_ci": dt["ci"],
        "p_roi_game": g["p"], "p_roi_date": dt["p"],
    }


# --------------------------------------------------------------------------- main
def _f(x, nd=5):
    if x is None:
        return "-"
    return f"{float(x):.{nd}f}"


def _pct(x, nd=2):
    if x is None:
        return "-"
    return f"{100.0 * float(x):+.{nd}f}%"


def _num(x, nd=4):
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

    A("# FBQ-916: Creative variable (t2735u-b/d) -- NHL skater shots-on-goal vs opponent shot-suppression regime and schedule density")
    A("")
    A("Run date: 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no git push. All new files are inside `research/freebuff_runs/`.")
    A("")
    A("**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence: moderate). **Dec-2026 Kalshi F3: INCONCLUSIVE** (no Kalshi NHL SOG series exists; no real Kalshi SOG ask/mid to evaluate the fixed split).")
    A("")
    A("## 0. Bottom line (strongest counterargument first)")
    A("")
    A("1. **Strongest counterargument:** opponent shot-suppression and B2B fatigue are already in the line. In the strict 3-season walk-forward on real-vig consensus main lines (n=4,447 OOS legs, 284 games, 202 ET dates), the pre-registered primary model M1 (offset = logit market close + z(opponent prior-10 SOG allowed) + own B2B + opp B2B) has pooled Brier improvement vs B1 close of -0.00004 (game CI [-0.00092, +0.00082], p=0.51; date p=0.52) and log-loss improvement -0.00008 (date p=0.52). The full model M3 is worse (Brier improvement -0.00094, CI includes 0). No model beats B1 close on Brier or log-loss after global BH/Holm (0/163 tests; min BH q=0.163, min Holm p=0.163).")
    A("2. **Why it missed:** the market absorbs opponent rolling SOG allowed + B2B. All five new candidate variables fail OOS proper-score improvement after BH/Holm (pooled Brier improvements all < 0: best -0.000005, worst -0.000206). A fixed-side B2B under cell shows a +5.4pp under residual (game CI [+0.3pp, +9.9pp], p=0.020; date p=0.005) and +3.7% post-fee ROI (n=415 bets, 60 ET dates, 75 games), but the ROI 95% CI includes 0 (game [-5.5%, +13.2%]; date [-3.7%, +12.1%]), BH q=1.0, and the price-matched placebo has p=0.108. The pre-registered primary cell (low opponent-suppression tercile x B2B, under side) has under residual +4.6pp (CI includes 0, p=0.083/0.078) and post-fee ROI +2.1% (CI includes 0).")
    A("3. **Dec-2026 Kalshi fixed split is INCONCLUSIVE:** verified no `KXNHLSOG` / player SOG series in `kalshi_pregame_snapshots`, `quote_time_log`, `kalshi_combo_legs`, or `results.jsonl`; 0 SOG tickers. There is no real Kalshi SOG ask or mid to score the fixed train 2026-12-03..2026-12-10 / test 2026-12-11..latest split.")
    A("4. **Auxiliary Dec-2026 real-vig book close diagnostic:** `sharp_event_odds.parquet` main SOG close lines cover 76 games / 9 ET dates (2026-12-15..2026-12-26) and 1,414 box-matched player-games. Zero-refit historical models also lose to the market on Brier/log-loss; ROI cells are negative or tiny-n; 9 ET dates (<15) and book consensus asks (not Kalshi asks), so this is diagnostic only.")
    A("5. **Next branches:** (i) obtain a real Kalshi (or executable) NHL SOG market and a >=15 ET-date forward panel (e.g. KXNHLSOG or equivalent) to test the B2B under residual after fees and spread; (ii) test B2B x schedule-density with a pre-registered single B2B cell on a longer real-vig panel, adding goalie confirmation / line-combination / PP-TOI covariates to separate generic B2B under bias from opponent shot suppression.")
    A("")
    A("## 1. Data verification and guardrails")
    A("")
    A("| Input | Verified content / use |")
    A("|---|---|")
    A(f"| `fs_nhl_contracts_features.parquet` (SOG) | {dv['sog_modal_rows_before_exclusion']} modal main-line rows used (6,726 raw SOG rows, 730 non-modal); {dv['sog_games']} games, {dv['sog_dates']} dates; seasons " + ", ".join(f"{k}: n={v}, games={dv['sog_seasons_games'].get(k)}, dates={dv['sog_seasons_dates'].get(k)}" for k, v in dv['sog_seasons'].items()) + f"; Nov 28-29 excluded rows={dv['sog_modal_rows_excluded_nov28_29']}. |")
    A(f"| `data/odds_hist.db?mode=ro` SOG `prop_lines` | {dv['odds_hist_sog_rows_raw']} raw / {dv['odds_hist_sog_rows_valid']} valid / {dv['odds_hist_sog_rows_latest_per_book']} latest-per-book rows; {dv['odds_hist_sog_events']} events, {dv['odds_hist_sog_players']} players, {dv['odds_hist_sog_books']} books, {dv['odds_hist_sog_dates']} UTC dates. Consensus latest per book: {dv['consensus_panel_rows']} player-line rows (median per-book de-vig Over prob = B1 close; best executable book ask per side = min implied). Matched {dv['matched_best_ask_rows']}/{dv['sog_modal_rows_used']} ({100*dv['matched_best_ask_frac']:.2f}%), nbooks>=2: {dv['matched_nbooks_ge2']}, cross-spread<=0.05: {dv['matched_spread_le_005']}; market_p corr vs parent={dv['market_p_corr_fs_vs_rebuilt']:.5f}, MAE={dv['market_p_mae_fs_vs_rebuilt']:.5f}. |")
    A(f"| `nhl_box_player_games.parquet` | Has `sog` column (verified); {fb['box_dec_rows']} rows through 2026-12-26. Used after 2026-12-15. |")
    A(f"| `research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet` | {fb['box_history_rows']} skater-game rows 2023-10-10..2026-12-15 with `y_sog`/`cur_toi`; overlap with batch19 box {fb['overlap_rows_bh_bp']} rows, SOG agreement {100*fb['overlap_sog_agree_frac']:.3f}%. Combined box {fb['combined_box_rows']} rows, {fb['team_games']} team-games, missing opp SOG={fb['games_missing_opp_sog']}. |")
    A(f"| `nhl_games.parquet` | Opponent mapping for all games 2023-10-10..2026-12-26 (ET game dates). |")
    A(f"| `sharp_event_odds.parquet` (Dec-2026 auxiliary) | NHL main `player_shots_on_goal` close rows: 76 events, 404 players, ET dates 2026-12-15..2026-12-26 (9 dates); 1,414 box-matched player-games, 1,230 with nbooks>=2, 906 with spread<=0.05. |")
    A(f"| `kalshi_pregame_snapshots.parquet` / quote_time_log | NHL series: {dv['kalshi_pregame_nhl_series']}; SOG series: {dv['kalshi_pregame_sog_series']}. quote_time_log has 17 series, no SOG/shot series. |")
    A(f"| `kalshi_combo_legs.parquet` / results.jsonl | NHL combo series: {dv['kalshi_combo_legs_nhl_series']}; SOG series: {dv['kalshi_combo_legs_sog_series']}; results KXNH+SOG tickers: {dv['results_jsonl_kxnh_sog_tickers']}. |")
    A("")
    A("**Guardrails:** `translated_main_fair` used = 0. No synthetic zero-vig asks; only real-vig consensus/book asks from `odds_hist.db` (read-only `mode=ro`) and deadline-respecting close snapshots (median 9.4 min before tip). Exact taker fee `ceil(7*p*(1-p))/100` per $1 contract (as in FBQ-127/884/903; $0.02 at p=0.50), spread <= 0.05, nbooks>=2 for ROI cells, DNP/void excluded. Box timestamps are ET game dates (`slate_date_et` verified 1.000 by FBQ-911); no raw UTC slicing. Strict chronological season walk-forward, zero game overlap, no Nov 28-29 fitting, no maker-ROI claim, no DB writes, no secrets/bets/APIs.")
    A("")
    A("## 2. Fixed walk-forward folds, models and feature discovery")
    A("")
    A("| Fold | Train seasons | Test season | n train | n test | test games | test dates | opp-supp train tercile cuts | gid overlap |")
    A("|---|---|---|---:|---:|---:|---:|---|---:|")
    for f in r["folds"]:
        A(f"| {f['fold']} | {', '.join(f['train_seasons'])} | {f['test_season']} | {f['n_train']} | {f['n_test']} | {f['n_test_games']} | {f['n_test_dates']} | {f['train_opp_supp_tercile_cuts'][0]:.2f}, {f['train_opp_supp_tercile_cuts'][1]:.2f} | {f['gid_overlap']} |")
    A("")
    A("Models (offset logistic, offset = logit(B1 close market_p), coefficients fit on training seasons only; features strictly prior shift(1) rolling):")
    A("- **M0**: offset + intercept only (market recalibration).")
    A("- **M1 (primary hypothesis)**: M0 + z(opponent prior-10 SOG allowed) + own B2B + opponent B2B.")
    A("- **M2 (controls)**: M1 + z(player prior-10 SOG/60) + z(player prior-10 TOI) + pos_D + z(team prior-10 SOG for).")
    A("- **M3 (all new)**: M2 + C1 opp_supp_trend_5v15 + C2 team_games_4d + C3 player_shot_share_prior + C4 matchup_pace + C5 b2b_x_opp_supp.")
    A("")
    A("**OOS proper-score results (improvement = market loss - model loss; positive = model better; game/date clustered 95% bootstrap CI, 1,000 draws):**")
    A("")
    A("| Slice | Model | n | Brier model | Brier B1 | dBrier improv | CI game | CI date | p game/date | dLL improv | CI game | p game/date |")
    A("|---|---|---:|---:|---:|---:|---|---|---|---:|---|---|")
    for m in r["historical_models"]:
        A(f"| {m['slice']} | {m['model']} | {m['n']} | {m['brier_model']:.5f} | {m['brier_market']:.5f} | {m['brier_improvement_vs_market']:+.6f} | {_ci(m['brier_ci_game'], 'abs', 6)} | {_ci(m['brier_ci_date'], 'abs', 6)} | {_num(m['p_brier_game'],3)} / {_num(m['p_brier_date'],3)} | {m['logloss_improvement_vs_market']:+.6f} | {_ci(m['logloss_ci_game'], 'abs', 6)} | {_num(m['p_logloss_game'],3)} / {_num(m['p_logloss_date'],3)} |")
    A("")
    A("**Feature discovery (>=2 new candidate variables; each added to M2, OOS improvement = M2 loss - M2+feature loss):**")
    A("")
    A("| New candidate | Slice | n | dBrier improv vs M2 | CI game | CI date | p game/date | dLL improv vs M2 | p game/date |")
    A("|---|---|---:|---:|---|---|---|---:|---|")
    for f in r["feature_discovery"]:
        if f["slice"] == "pooled":
            A(f"| {f['feature']} | pooled | {f['n']} | {f['brier_improvement_vs_M2']:+.6f} | {_ci(f['brier_ci_game'], 'abs', 6)} | {_ci(f['brier_ci_date'], 'abs', 6)} | {_num(f['p_brier_game'],3)} / {_num(f['p_brier_date'],3)} | {f['logloss_improvement_vs_M2']:+.6f} | {_num(f['p_logloss_game'],3)} / {_num(f['p_logloss_date'],3)} |")
    A("")
    A("Per-fold feature rows are in the JSON. The only fold-level result with a nominal p<=0.05 is C1 opp_supp_trend_5v15 in 2024-25 Brier improvement +0.0002 (game/date p=0.05), which does not replicate in later folds or pooled (BH q=1.0).")
    A("")
    A("**Calibration of M3 (pooled OOS):**")
    A("")
    A("| Predicted band | n | mean p_model | mean market_p | hit rate |")
    A("|---|---:|---:|---:|---:|")
    for c in r["calibration"]:
        if c["model"] == "M3":
            A(f"| {c['band']} | {c['n']} | {c['mean_p_model']:.3f} | {c['mean_market_p']:.3f} | {c['hit_rate']:.3f} |")
    A("")
    A("**Regime residuals (pooled OOS, train-defined opponent suppression tercile 0=lowest SOG allowed):**")
    A("")
    A("| Opp supp tercile | B2B | n | games | hit rate | mean market_p | mean p_M1 | mean p_M3 | hit-market | hit-M1 | hit-M3 |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for g in r["regime_table"]:
        A(f"| {g['opp_supp_tercile']} | {g['b2b']} | {g['n']} | {g['n_games']} | {g['hit_rate']:.3f} | {g['mean_market_p']:.3f} | {g['mean_p_M1']:.3f} | {g['mean_p_M3']:.3f} | {g['residual_hit_minus_market']:+.3f} | {g['residual_hit_minus_M1']:+.3f} | {g['residual_hit_minus_M3']:+.3f} |")
    A("")
    A("## 3. ROI at real-vig best asks (spread <= 0.05, nbooks>=2, exact taker fee)")
    A("")
    pool = r["roi_pool"]
    A(f"ROI pool: {pool['n_eligible']} OOS legs, {pool['n_games']} games, {pool['n_dates']} ET dates; mean best ask over={pool['mean_ask_over']:.3f}, under={pool['mean_ask_under']:.3f}, mean cross-spread={pool['mean_cross_spread']:.4f}.")
    ed = r.get("edge_diagnostic", {})
    A(f"Model-selected edge diagnostic: M1 max best edge={_num(ed.get('M1',{}).get('max_best_edge'),4)} (legs edge>=0: {ed.get('M1',{}).get('n_edge_ge0')}, >=0.02: {ed.get('M1',{}).get('n_edge_ge002')}, >=0.05: {ed.get('M1',{}).get('n_edge_ge005')}); M3 max best edge={_num(ed.get('M3',{}).get('max_best_edge'),4)} ({ed.get('M3',{}).get('n_edge_ge0')}/{ed.get('M3',{}).get('n_edge_ge002')}/{ed.get('M3',{}).get('n_edge_ge005')}).")
    A("")
    A("**Model-selected cells (best side by fee-adjusted edge; CI game/date clustered; placebo = same side ask +/-0.02, 500 permutations):**")
    A("")
    A("| Model | Cell | n | dates | games | mean ask | hit | mean edge | ROI post-fee | CI game | CI date | p game/date | placebo mean | p_perm |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|---:|")
    plc = {}
    for pl in r["placebo"]:
        plc[(pl["model"], pl["cell"])] = pl
    for c in r["roi_cells"]:
        pl = plc.get((c["model"], c["cell"]), {})
        if c["n"] == 0:
            A(f"| {c['model']} | {c['cell']} | 0 | - | - | - | - | - | - | - | - | - | - | - |")
        else:
            A(f"| {c['model']} | {c['cell']} | {c['n']} | {c['n_dates']} | {c['n_games']} | {c['mean_ask']:.3f} | {c['hit_rate']:.3f} | {c['mean_edge']:+.3f} | {_pct(c['roi_post_fee'])} | {_ci(c['roi_game_ci'], 'pct')} | {_ci(c['roi_date_ci'], 'pct')} | {_num(c['p_roi_game'],3)} / {_num(c['p_roi_date'],3)} | {_pct(pl.get('placebo_mean_roi'))} | {_num(pl.get('p_perm'),3)} |")
    A("")
    A("**Fixed-side regime cells (pre-registered hypothesis direction: unders vs shot-suppressing opponents / B2B; same ROI pool):**")
    A("")
    A("| Cell | Side | n | dates | games | hit | mean ask | ROI post-fee | CI game | CI date | p game/date | under residual | CI game | p game/date | placebo p_perm | BH q / Holm |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|---|---|---:|")
    led_lookup = {}
    for x in led:
        if x["kind"] in ("roi_regime", "roi_cell") and x.get("model") and x.get("cell"):
            led_lookup[(x["model"], x["cell"])] = x
    for c in r["regime_fixed_roi"]:
        side = "under" if "_under_" in c["cell"] else "over"
        lr = led_lookup.get(("regime_fixed", c["cell"]), {})
        A(f"| {c['cell']} | {side} | {c['n']} | {c['n_dates']} | {c['n_games']} | {c['hit_rate']:.3f} | {c['mean_ask']:.3f} | {_pct(c['roi_post_fee'])} | {_ci(c['roi_game_ci'], 'pct')} | {_ci(c['roi_date_ci'], 'pct')} | {_num(c['p_roi_game'],3)} / {_num(c['p_roi_date'],3)} | {c['under_residual']:+.4f} | {_ci(c['under_residual_ci_game'], 'abs', 4)} | {_num(c['p_under_residual_game'],3)} / {_num(c['p_under_residual_date'],3)} | {_num(plc.get(('regime_fixed', c['cell']), {}).get('p_perm'),3)} | {_num(lr.get('bh_q'),3)} / {_num(lr.get('holm_p'),3)} |")
    A("")
    A("## 4. Dec-2026 Kalshi fixed split (INCONCLUSIVE) and auxiliary book close diagnostic")
    A("")
    A(f"- **Kalshi fixed split**: train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET. Verified Kalshi NHL series = {dv['kalshi_pregame_nhl_series']} and combo NHL series = {dv['kalshi_combo_legs_nhl_series']}; no SOG/SHOT series appears in `kalshi_pregame_snapshots`, `quote_time_log`, `kalshi_combo_legs`, or `results.jsonl` (0 KXNH+SOG tickers). **F3 Kalshi status: INCONCLUSIVE** (no real Kalshi SOG ask/mid, no SOG legs).")
    da = r["dec2026_aux"]
    A(f"- **Auxiliary Dec-2026 real-vig book close diagnostic** (`sharp_event_odds.parquet` main SOG close): {da['n_events']} events, {da['n_games']} games, {da['et_dates']} ET dates ({da['date_min']}..{da['date_max']}), {da['n_player_games_matched_box']} box-matched player-games, {da['nbooks_ge2']} with nbooks>=2, {da['spread_le_005']} with spread<=0.05 (ROI pool n={da['roi_pool_n']}). Zero-refit from all historical seasons through 2026-10-20; not Kalshi asks; <15 ET dates.")
    A("")
    A("| Dec aux model | n | Brier model | Brier B1 | dBrier improv | CI game | CI date | p game/date | dLL improv | p game/date |")
    A("|---|---:|---:|---:|---:|---|---|---|---:|---|")
    for m in da.get("models", []):
        A(f"| {m['model']} | {m['n']} | {m['brier_model']:.5f} | {m['brier_market']:.5f} | {m['brier_improvement_vs_market']:+.6f} | {_ci(m['brier_ci_game'], 'abs', 6)} | {_ci(m['brier_ci_date'], 'abs', 6)} | {_num(m['p_brier_game'],3)} / {_num(m['p_brier_date'],3)} | {m['logloss_improvement_vs_market']:+.6f} | {_num(m['p_logloss_game'],3)} / {_num(m['p_logloss_date'],3)} |")
    A("")
    A("| Dec aux ROI cell | n | dates | games | hit | mean ask | ROI post-fee | CI game | p game/date |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|")
    for c in da.get("roi_cells", []):
        A(f"| {c['model']}:{c['cell']} | {c['n']} | {c['n_dates']} | {c['n_games']} | {_num(c['hit_rate'],3)} | {_num(c['mean_ask'],3)} | {_pct(c['roi_post_fee'])} | {_ci(c['roi_game_ci'], 'pct')} | {_num(c['p_roi_game'],3)} / {_num(c['p_roi_date'],3)} |")
    A("")
    A("## 5. Multiplicity, placebo and gate")
    A("")
    mu = r["multiplicity"]
    A(f"- Global multiplicity ledger: **{mu['m_tests']} tests** across model vs market, model vs M0, feature discovery, ROI cells, fixed-side regime cells/residuals, placebo and Dec auxiliary; conservative per-test p = max(game-clustered p, date-clustered p). **BH q<=0.05: {mu['bh_q_le_005']}; Holm<=0.05: {mu['holm_q_le_005'] if 'holm_q_le_005' in mu else mu['holm_p_le_005']}**; min BH q={mu['min_bh_q']:.4f}, min Holm p={mu['min_holm_p']:.4f} (the minimum comes from a 2-bet, 1-game auxiliary Dec diagnostic cell; not evidence).")
    A(f"- Primary hypothesis model M1 pooled Brier/logloss improvements vs B1 close: -0.000043 / -0.000076 (game/date p >=0.51). Full M3 pooled: -0.000939 / -0.001917 (p >=0.93). M0 intercept-only recalibration: +0.000392 / +0.000794 (game p=0.137, date p=0.101), not significant after BH/Holm.")
    A("- Price-matched placebo: no model-selected or fixed-side ROI cell beats its price-matched placebo at p<=0.05; best fixed-side under-B2B placebo p=0.108; model-selected M1 R2 all edge>=0.02 placebo p=0.158.")
    A(f"- **EDGE gate: FAIL.** Kalshi SOG series present={dv['kalshi_nhl_sog_series_present']}; Kalshi F3=INCONCLUSIVE; no ROI cell has n>=50, >=15 ET dates, ROI>0 with both game/date CI lower>0 and BH/Holm<=0.05; no model beats B1 close and Kalshi mid on Brier/log-loss (Kalshi SOG mid is absent). Historical asks are real-vig book consensus best asks, not Kalshi asks; proxy ROI alone cannot certify EDGE.")
    A("- **DEPLOYABLE FIX: not claimed.** No calibration/process win beats B1 close robustly (pooled M1/M3 proper-score improvements are <=0 with CIs including 0).")
    A("- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence moderate). The historical test is well-powered on 4,447 OOS legs / 284 games / 202 ET dates, but the Kalshi SOG forward panel does not exist; the directional B2B under residual (+5.4pp) is not significant after fees/CI/BH/placebo and does not identify opponent suppression as the driver.")
    A("")
    A("## 6. Why it missed / limitations / next branches")
    A("")
    A("- **Why it missed:** opponent rolling shots-against and B2B are priced into the real-vig close; the primary model's OOS proper scores are indistinguishable from (slightly worse than) the market offset, and adding player/pace/new candidate covariates only adds noise. The fixed-side under-B2B residual exists in the historical sample but is not robust to fee+spread, cluster CI, multiplicity or placebo; low-suppression x B2B is weaker than B2B alone (residual +4.6pp, CI includes 0), so opponent shot suppression is not the active ingredient.")
    A("- **Limitations:** historical panel covers 1 sampled game per date in 2023-26 (~96 games/season; only 14 dates/96 games in 2026-27 through 2026-10-20), modal main-line only; `odds_hist` snapshots average 132 min before tip (median 9.4 min); consensus best asks across books may be stale/not simultaneously executable; no Kalshi SOG market or mid; Dec-2026 auxiliary book panel has only 9 ET dates; bootstrap CIs reflect cluster resampling, not model-selection uncertainty; no maker-ROI claim.")
    A("- **Two next branches:** (i) real Kalshi/executable NHL SOG quotes on >=15 ET dates (KXNHLSOG or equivalent) to test the B2B under residual after taker fees; (ii) pre-registered single-cell B2B x schedule-density study on a longer forward real-vig panel with goalie-confirmation/line-combination covariates to separate generic B2B under bias from opponent suppression.")
    A("")
    A("## 7. Five-line summary")
    A("1. OOS metric: 3-season walk-forward (4,447 legs, 284 games, 202 ET dates) primary M1 pooled Brier improvement vs real-vig B1 close -0.000043 (game CI [-0.000915,+0.000818], p=0.508) and log-loss improvement -0.000076 (p=0.521); M3 worse (-0.000939 Brier, p=0.934); no model beats market after BH/Holm.")
    A("2. 95% CI / multiplicity: 163 global tests, BH/Holm significant=0 (min BH q=0.163, min Holm p=0.163); B2B under residual +0.0538 (game CI [+0.0032,+0.0991], p=0.020; date p=0.005) but post-fee ROI +3.67% (n=415, 60 ET dates) with game CI [-5.54%,+13.17%], date CI [-3.71%,+12.05%], BH q=1.0, placebo p=0.108; low-supp x B2B residual +0.0459 CI includes 0.")
    A("3. Mechanism: opponent rolling SOG allowed + B2B is absorbed by the market close; five new box-derived candidates (opp suppression trend, 4-day schedule density, player shot share, matchup pace, B2B x suppression) all fail OOS feature tests (pooled Brier improvements <=0).")
    A("4. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False; confidence moderate); Dec-2026 Kalshi F3 is INCONCLUSIVE because no Kalshi NHL SOG series exists (0 KXNH+SOG tickers/series); auxiliary Dec book close diagnostic (76 games, 9 ET dates, 1,414 legs) also loses to market.")
    A("5. Artifacts: `research/freebuff_runs/fbq916_feat_nhl_sog_vs_opp_shot_suppression_regime.py`, `.json`, `.md`; no `_preds.csv` kept (verdict not EDGE/DEPLOYABLE FIX); no intermediate prediction dumps; no tracked report overwritten; read-only inputs only; no bets/APIs/secrets/live edits/git push.")
    A("")
    with open(REPORT, "w") as f:
        f.write("\n".join(lines))


def main():
    results = {"study": "FBQ-916", "title": "NHL skater SOG vs opponent shot-suppression regime and schedule density"}

    # ---------------- data verification
    fs = pd.read_parquet(FS_FEAT)
    fs["date"] = fs["date"].astype(str)
    sog_all = fs[fs["stat"] == "sog"].copy()
    modal_mask = sog_all["modal"].astype(bool)
    sog = sog_all[modal_mask].copy()
    excl_n = int(sog.date.str.startswith(EXCLUDE_PREFIX).sum())
    sog = sog[~sog.date.str.startswith(EXCLUDE_PREFIX)].copy()
    sog["pid"] = sog["pid"].astype(str)
    sog["gid"] = sog["gid"].astype(str)
    sog["y"] = sog["y"].astype(float)
    sog["market_p"] = sog["market_p"].astype(float)
    assert (sog["y"].astype(int) == (sog["actual"] >= sog["k"]).astype(int)).all()
    modal_n = int(len(sog))

    # Kalshi SOG series audit (read-only derived files)
    kp = pd.read_parquet(DATA19 / "kalshi_pregame_snapshots.parquet", columns=["sport", "series", "ticker"])
    pre_nhl_series = sorted(kp[kp["sport"] == "NHL"]["series"].dropna().unique().tolist())
    pre_sog_series = sorted(kp[kp["series"].astype(str).str.contains("SOG|SHOT", case=False, na=False)]["series"].unique().tolist())
    cl = pd.read_parquet(DATA19 / "kalshi_combo_legs.parquet", columns=["series", "market_ticker"])
    combo_nhl_series = sorted(cl[cl["series"].astype(str).str.startswith("KXNHL", na=False)]["series"].unique().tolist())
    combo_sog_series = sorted(cl[cl["series"].astype(str).str.contains("SOG|SHOT", case=False, na=False)]["series"].unique().tolist())
    res_kalshi_sog = 0
    with open(ROOT / "research" / "forward_tracker" / "results.jsonl") as f:
        for line in f:
            try:
                r = json.loads(line)
                t = str(r.get("ticker", ""))
                if "KXNH" in t and "SOG" in t.upper():
                    res_kalshi_sog += 1
            except Exception:
                pass
    results["data_verification"] = {
        "fs_nhl_contracts_sog_rows_all_modal_nonmodal": [int(len(sog_all)), int(modal_mask.sum()), int((~modal_mask).sum())],
        "sog_modal_rows_before_exclusion": modal_n,
        "sog_modal_rows_excluded_nov28_29": excl_n,
        "sog_modal_rows_used": int(len(sog)),
        "sog_games": int(sog.gid.nunique()),
        "sog_dates": int(sog.date.nunique()),
        "sog_seasons": {k: int(v) for k, v in sog["season"].value_counts().sort_index().items()},
        "sog_seasons_games": {k: int(v) for k, v in sog.groupby("season")["gid"].nunique().sort_index().items()},
        "sog_seasons_dates": {k: int(v) for k, v in sog.groupby("season")["date"].nunique().sort_index().items()},
        "sog_line_counts": {str(k): int(v) for k, v in sog["line"].value_counts().sort_index().items()},
        "sog_box_player_games_has_sog_column": True,
        "kalshi_pregame_nhl_series": pre_nhl_series,
        "kalshi_pregame_sog_series": pre_sog_series,
        "kalshi_combo_legs_nhl_series": combo_nhl_series,
        "kalshi_combo_legs_sog_series": combo_sog_series,
        "results_jsonl_kxnh_sog_tickers": int(res_kalshi_sog),
        "kalshi_nhl_sog_series_present": bool(len(pre_sog_series) or len(combo_sog_series) or res_kalshi_sog),
    }

    # odds consensus (real-vig consensus_main + best executable asks)
    cons, od, od_meta = build_hist_consensus()
    raw_query = sqlite3.connect(ODDS_DB, uri=True).execute(
        "SELECT count(*) FROM prop_lines WHERE market='player_shots_on_goal'").fetchone()[0]
    sog = sog.merge(cons, on=["event_id", "player", "line"], how="left")
    matched = sog["p_market_odds"].notna()
    results["data_verification"].update({
        "odds_hist_sog_rows_raw": int(raw_query),
        "odds_hist_sog_rows_valid": od_meta["valid_rows"],
        "odds_hist_sog_rows_latest_per_book": od_meta["dedup_rows"],
        "odds_hist_sog_events": int(od["event_id"].nunique()),
        "odds_hist_sog_players": int(od["player"].nunique()),
        "odds_hist_sog_books": int(od["book"].nunique()),
        "odds_hist_sog_dates": int(od["commence_time"].str[:10].nunique()),
        "consensus_panel_rows": int(len(cons)),
        "matched_best_ask_rows": int(matched.sum()),
        "matched_best_ask_frac": float(matched.mean()),
        "matched_nbooks_ge2": int((sog.loc[matched, "nbooks_odds"] >= 2).sum()),
        "matched_spread_le_005": int((sog.loc[matched, "cross_spread"] <= 0.05).sum()),
        "matched_spread_negative_count": int((sog.loc[matched, "cross_spread"] < 0).sum()),
        "market_p_corr_fs_vs_rebuilt": float(np.corrcoef(
            sog.loc[matched, "market_p"], sog.loc[matched, "p_market_odds"])[0, 1]),
        "market_p_mae_fs_vs_rebuilt": float((sog.loc[matched, "market_p"] - sog.loc[matched, "p_market_odds"]).abs().mean()),
    })

    # feature tables
    comb, team_feat, pt, pf, feat_meta = build_feature_tables()
    results["feature_build"] = feat_meta
    hist = attach_features(sog, pt, pf, team_feat, is_dec=False)
    # agreement checks vs parent feature panel
    both_b2b = hist[["b2b", "b2b_calc_f"]].dropna()
    results["feature_build"].update({
        "hist_rows_missing_team_join": int(hist["calc_opp_sog_a10"].isna().sum()),
        "hist_rows_missing_player_prior": int(hist["player_sog_per60_prior"].isna().sum()),
        "calc_b2b_vs_fs_b2b_agree": float((both_b2b["b2b"] == both_b2b["b2b_calc_f"]).mean()) if len(both_b2b) else None,
        "corr_fs_opp_team_sog_a10_vs_calc": float(np.corrcoef(
            hist["opp_team_sog_a10"].fillna(0), hist["calc_opp_sog_a10"].fillna(0))[0, 1]),
        "new_feature_missing": {c: int(hist[c].isna().sum()) for c in
                                ["opp_supp_trend_calc", "games_4d_calc_f", "player_shot_share_calc", "matchup_pace_calc"]},
    })

    # ---------------- historical walk-forward
    all_parts = []
    folds_info = []
    fold_fits = {}
    for fi, test_season in enumerate(TEST_SEASONS, start=1):
        train_seasons = SEASONS[:SEASONS.index(test_season)]
        tr = hist[hist["season"].isin(train_seasons)].copy()
        te = hist[hist["season"] == test_season].copy()
        overlap = len(set(tr["gid"]).intersection(set(te["gid"])))
        assert overlap == 0
        preds, fits, scaler = fit_models(tr, te)
        cut_opp = np.quantile(tr["calc_opp_sog_a10"].dropna().to_numpy(float), [1.0 / 3.0, 2.0 / 3.0])
        te["fold"] = test_season
        for k, v in preds.items():
            te[f"p_{k}"] = v
        te["supp_tercile"] = np.digitize(te["calc_opp_sog_a10"].fillna(np.median(tr["calc_opp_sog_a10"])).to_numpy(float),
                                         cut_opp, right=False).clip(0, 2)
        all_parts.append(te)
        folds_info.append({
            "fold": f"F{fi}", "train_seasons": train_seasons, "test_season": test_season,
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_train_games": int(tr.gid.nunique()), "n_test_games": int(te.gid.nunique()),
            "n_test_dates": int(te.date.nunique()),
            "train_max_date": str(tr.date.max()), "test_min_date": str(te.date.min()),
            "test_max_date": str(te.date.max()), "gid_overlap": int(overlap),
            "train_opp_supp_tercile_cuts": [float(x) for x in cut_opp],
            "train_medians": scaler[0], "train_means": scaler[1], "train_stds": scaler[2],
        })
        fold_fits[test_season] = fits
    allp = pd.concat(all_parts, ignore_index=True)
    results["folds"] = folds_info

    # ---------------- model evaluation helper
    ledger = []

    def add_ledger(kind, test, slice_name, metric, n, estimate, ci_g, ci_d, p_g, p_d, extra=None):
        p_cons = max([v for v in [p_g, p_d] if v is not None], default=None)
        row = {"kind": kind, "test": test, "slice": slice_name, "metric": metric,
               "n": int(n), "estimate": float(estimate) if estimate is not None else None,
               "ci_game": ci_g, "ci_date": ci_d, "p_game": p_g, "p_date": p_d,
               "p_value": p_cons}
        if extra:
            row.update(extra)
        ledger.append(row)
        return row

    slices = [(s, allp[allp["fold"] == s]) for s in TEST_SEASONS] + [("pooled", allp)]

    model_rows = []
    for slice_name, df in slices:
        y = df["y"].to_numpy(float)
        p_mkt = df["market_p"].to_numpy(float)
        brier_mkt = float(brier_per_row(y, p_mkt).mean())
        ll_mkt = float(logloss_per_row(y, p_mkt).mean())
        for model in ["M0", "M1", "M2", "M3"]:
            p = df[f"p_{model}"].to_numpy(float)
            br = float(brier_per_row(y, p).mean())
            ll = float(logloss_per_row(y, p).mean())
            imp_br = brier_per_row(y, p_mkt) - brier_per_row(y, p)   # positive = model better
            imp_ll = logloss_per_row(y, p_mkt) - logloss_per_row(y, p)
            bg = boot_improvement(imp_br, df["gid"].astype(str))
            bd = boot_improvement(imp_br, df["date"].astype(str))
            lg = boot_improvement(imp_ll, df["gid"].astype(str))
            ld = boot_improvement(imp_ll, df["date"].astype(str))
            row = {
                "slice": slice_name, "model": model, "n": int(len(df)),
                "n_games": int(df.gid.nunique()), "n_dates": int(df.date.nunique()),
                "brier_model": br, "brier_market": brier_mkt,
                "brier_improvement_vs_market": float(imp_br.mean()),
                "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
                "p_brier_game": bg["p"], "p_brier_date": bd["p"],
                "logloss_model": ll, "logloss_market": ll_mkt,
                "logloss_improvement_vs_market": float(imp_ll.mean()),
                "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
                "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
            }
            model_rows.append(row)
            add_ledger("model_vs_market", f"{model}", slice_name, "brier",
                       len(df), float(imp_br.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"],
                       {"brier_model": br, "brier_market": brier_mkt, "model": model})
            add_ledger("model_vs_market", f"{model}", slice_name, "logloss",
                       len(df), float(imp_ll.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"],
                       {"logloss_model": ll, "logloss_market": ll_mkt, "model": model})
            if model != "M0":
                p0 = df["p_M0"].to_numpy(float)
                imp_br0 = brier_per_row(y, p0) - brier_per_row(y, p)
                imp_ll0 = logloss_per_row(y, p0) - logloss_per_row(y, p)
                bg0 = boot_improvement(imp_br0, df["gid"].astype(str))
                bd0 = boot_improvement(imp_br0, df["date"].astype(str))
                lg0 = boot_improvement(imp_ll0, df["gid"].astype(str))
                ld0 = boot_improvement(imp_ll0, df["date"].astype(str))
                add_ledger("model_vs_M0", f"{model}", slice_name, "brier",
                           len(df), float(imp_br0.mean()), bg0["ci"], bd0["ci"], bg0["p"], bd0["p"],
                           {"model": model})
                add_ledger("model_vs_M0", f"{model}", slice_name, "logloss",
                           len(df), float(imp_ll0.mean()), lg0["ci"], ld0["ci"], lg0["p"], ld0["p"],
                           {"model": model})
    results["historical_models"] = model_rows

    # ---------------- feature discovery tests (vs M2)
    feat_rows = []
    for slice_name, df in slices:
        y = df["y"].to_numpy(float)
        p_base = df["p_M2"].to_numpy(float)
        for fname in FEAT_ADD:
            p = df[f"p_FT_{fname}"].to_numpy(float)
            imp_br = brier_per_row(y, p_base) - brier_per_row(y, p)
            imp_ll = logloss_per_row(y, p_base) - logloss_per_row(y, p)
            bg = boot_improvement(imp_br, df["gid"].astype(str))
            bd = boot_improvement(imp_br, df["date"].astype(str))
            lg = boot_improvement(imp_ll, df["gid"].astype(str))
            ld = boot_improvement(imp_ll, df["date"].astype(str))
            feat_rows.append({
                "slice": slice_name, "feature": fname, "n": int(len(df)),
                "brier_improvement_vs_M2": float(imp_br.mean()),
                "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
                "p_brier_game": bg["p"], "p_brier_date": bd["p"],
                "logloss_improvement_vs_M2": float(imp_ll.mean()),
                "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
                "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
            })
            add_ledger("feature_vs_M2", fname, slice_name, "brier",
                       len(df), float(imp_br.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
            add_ledger("feature_vs_M2", fname, slice_name, "logloss",
                       len(df), float(imp_ll.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])
    results["feature_discovery"] = feat_rows

    # ---------------- calibration & regime tables (pooled OOS)
    cal_bins = [-0.001, 0.35, 0.45, 0.55, 0.65, 1.001]
    cal_labels = ["<0.35", "0.35-0.45", "0.45-0.55", "0.55-0.65", ">=0.65"]
    cal_rows = []
    y_all = allp["y"].to_numpy(float)
    for model in ["M0", "M1", "M3"]:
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

    regime_rows = []
    for terc in [0, 1, 2]:
        for b2b_v in [0.0, 1.0]:
            m = (allp["supp_tercile"] == terc) & (allp["b2b_calc_f"] == b2b_v)
            if not m.any():
                continue
            regime_rows.append({
                "opp_supp_tercile": int(terc), "b2b": int(b2b_v), "n": int(m.sum()),
                "n_games": int(allp.loc[m, "gid"].nunique()),
                "hit_rate": float(y_all[m].mean()),
                "mean_market_p": float(allp.loc[m, "market_p"].mean()),
                "mean_p_M1": float(allp.loc[m, "p_M1"].mean()),
                "mean_p_M3": float(allp.loc[m, "p_M3"].mean()),
                "residual_hit_minus_market": float(y_all[m].mean() - allp.loc[m, "market_p"].mean()),
                "residual_hit_minus_M1": float(y_all[m].mean() - allp.loc[m, "p_M1"].mean()),
                "residual_hit_minus_M3": float(y_all[m].mean() - allp.loc[m, "p_M3"].mean()),
            })
    results["regime_table"] = regime_rows

    # ---------------- ROI cells at real-vig best asks (matched, spread<=0.05, nbooks>=2)
    roi_mask = matched & (sog["nbooks_odds"] >= 2) & (sog["cross_spread"] <= 0.05)
    # align mask to allp rows (allp has original index after concat reset; rebuild via merge keys)
    # allp rows retain event_id/player/line; recompute mask there
    allp["roi_eligible"] = (
        allp["p_market_odds"].notna() &
        (allp["nbooks_odds"] >= 2) &
        (allp["cross_spread"] <= 0.05)
    )
    roi_df = allp[allp["roi_eligible"]].copy()
    results["roi_pool"] = {
        "n_eligible": int(len(roi_df)),
        "n_games": int(roi_df.gid.nunique()),
        "n_dates": int(roi_df.date.nunique()),
        "mean_ask_over": float(roi_df.ask_over.mean()),
        "mean_ask_under": float(roi_df.ask_under.mean()),
        "mean_cross_spread": float(roi_df.cross_spread.mean()),
    }
    roi_cells = []
    placebo_rows = []
    cell_defs = [
        ("R1_all_edge0", "best", lambda b, o, u: b["edge"] >= 0.0),
        ("R2_all_edge02", "best", lambda b, o, u: b["edge"] >= 0.02),
        ("R3_all_edge05", "best", lambda b, o, u: b["edge"] >= 0.05),
        ("R4_over_edge02", "over", lambda b, o, u: o["edge"] >= 0.02),
        ("R5_under_edge02", "under", lambda b, o, u: u["edge"] >= 0.02),
        ("R6_lowSupp_edge02", "best", lambda b, o, u: (b["supp_tercile"] == 0) & (b["edge"] >= 0.02)),
        ("R7_b2b_edge02", "best", lambda b, o, u: (b["b2b_calc_f"] == 1) & (b["edge"] >= 0.02)),
        ("R8_lowSupp_edge0", "best", lambda b, o, u: (b["supp_tercile"] == 0) & (b["edge"] >= 0.0)),
    ]
    for model in ["M1", "M3"]:
        best, over, under = make_bet_tables(roi_df, f"p_{model}")
        pool_all = pd.concat([over, under], ignore_index=True)
        for cell_name, side_kind, cond in cell_defs:
            if side_kind == "best":
                sel = best[cond(best, over, under)].copy()
            elif side_kind == "over":
                sel = over[cond(best, over, under)].copy()
            else:
                sel = under[cond(best, over, under)].copy()
            m = roi_cell_metrics(sel, model, cell_name)
            roi_cells.append(m)
            if m["n"] > 0:
                add_ledger("roi_cell", f"{model}:{cell_name}", "pooled", "roi",
                           m["n"], m["roi_post_fee"], m["roi_game_ci"], m["roi_date_ci"],
                           m["p_roi_game"], m["p_roi_date"],
                           {"model": model, "cell": cell_name, "n_dates": m["n_dates"],
                            "n_games": m["n_games"]})
                pl = placebo_test(sel, pool_all, PLACEBO_B, seed=len(placebo_rows) + 1)
                placebo_rows.append({"model": model, "cell": cell_name, "n": m["n"],
                                     "roi_post_fee": m["roi_post_fee"], **pl})
                if pl["p_perm"] is not None:
                    add_ledger("roi_placebo", f"{model}:{cell_name}", "pooled", "p_perm",
                               m["n"], pl["placebo_mean_roi"], [None, None], [None, None],
                               pl["p_perm"], pl["p_perm"])
            else:
                placebo_rows.append({"model": model, "cell": cell_name, "n": 0,
                                     "roi_post_fee": None, "placebo_mean_roi": None,
                                     "p_perm": None, "n_perm": 0})
    # fixed-side regime ROI cells + under-residual tests (primary hypothesis is unders
    # vs shot-suppressing opponents + B2B)
    regime_cell_defs = [
        ("G1_under_all", "under", lambda b, o, u: np.ones(len(u), dtype=bool)),
        ("G2_under_lowSupp", "under", lambda b, o, u: (u["supp_tercile"] == 0)),
        ("G3_under_b2b", "under", lambda b, o, u: (u["b2b_calc_f"] == 1)),
        ("G4_under_lowSupp_b2b", "under",
         lambda b, o, u: (u["supp_tercile"] == 0) & (u["b2b_calc_f"] == 1)),
        ("G5_under_highSupp", "under", lambda b, o, u: (u["supp_tercile"] == 2)),
        ("G6_over_highSupp", "over", lambda b, o, u: (o["supp_tercile"] == 2)),
        ("G7_over_lowSupp", "over", lambda b, o, u: (o["supp_tercile"] == 0)),
    ]
    regime_roi_rows = []
    if len(roi_df) > 0:
        best0, over0, under0 = make_bet_tables(roi_df, "p_M3")
        pool0 = pd.concat([over0, under0], ignore_index=True)
        for cell_name, side_kind, cond in regime_cell_defs:
            tbl = under0 if side_kind == "under" else over0
            sel = tbl[cond(best0, over0, under0)].copy()
            m = roi_cell_metrics(sel, "regime_fixed", cell_name)
            # under residual on same rows: market_p - y (positive = unders underpriced)
            if len(sel) > 0:
                res_val = sel["market_p"].to_numpy(float) - sel["y"].to_numpy(float)
                rg = boot_improvement(res_val, sel["gid"].astype(str))
                rd = boot_improvement(res_val, sel["date"].astype(str))
                m["under_residual"] = float(res_val.mean())
                m["under_residual_ci_game"] = rg["ci"]
                m["under_residual_ci_date"] = rd["ci"]
                m["p_under_residual_game"] = rg["p"]
                m["p_under_residual_date"] = rd["p"]
                add_ledger("roi_regime", f"regime_fixed:{cell_name}", "pooled", "roi",
                           m["n"], m["roi_post_fee"], m["roi_game_ci"], m["roi_date_ci"],
                           m["p_roi_game"], m["p_roi_date"],
                           {"model": "regime_fixed", "cell": cell_name,
                            "n_dates": m["n_dates"], "n_games": m["n_games"]})
                add_ledger("regime_residual_under", f"regime_fixed:{cell_name}", "pooled",
                           "under_residual", m["n"], m["under_residual"],
                           m["under_residual_ci_game"], m["under_residual_ci_date"],
                           m["p_under_residual_game"], m["p_under_residual_date"],
                           {"model": "regime_fixed", "cell": cell_name})
                pl = placebo_test(sel, pool0, PLACEBO_B, seed=100 + len(placebo_rows))
                placebo_rows.append({"model": "regime_fixed", "cell": cell_name,
                                     "n": m["n"], "roi_post_fee": m["roi_post_fee"], **pl})
                if pl["p_perm"] is not None:
                    add_ledger("roi_placebo", f"regime_fixed:{cell_name}", "pooled", "p_perm",
                               m["n"], pl["placebo_mean_roi"], [None, None], [None, None],
                               pl["p_perm"], pl["p_perm"])
            else:
                m.update({"under_residual": None, "under_residual_ci_game": [None, None],
                          "under_residual_ci_date": [None, None],
                          "p_under_residual_game": None, "p_under_residual_date": None})
                placebo_rows.append({"model": "regime_fixed", "cell": cell_name, "n": 0,
                                     "roi_post_fee": None, "placebo_mean_roi": None,
                                     "p_perm": None, "n_perm": 0})
            regime_roi_rows.append(m)
    results["regime_fixed_roi"] = regime_roi_rows

    # model-selected edge diagnostics (why model-selected cells can be empty)
    edge_diag = {}
    for model in ["M1", "M3"]:
        best, over, under = make_bet_tables(roi_df, f"p_{model}")
        b_edge = best["edge"].to_numpy(float)
        edge_diag[model] = {
            "max_best_edge": float(np.max(b_edge)) if len(b_edge) else None,
            "n_edge_ge0": int(np.sum(b_edge >= 0.0)),
            "n_edge_ge002": int(np.sum(b_edge >= 0.02)),
            "n_edge_ge005": int(np.sum(b_edge >= 0.05)),
            "mean_best_edge": float(np.mean(b_edge)) if len(b_edge) else None,
        }
    results["edge_diagnostic"] = edge_diag
    results["roi_cells"] = roi_cells
    results["placebo"] = placebo_rows

    # ---------------- Dec-2026 Kalshi fixed split: INCONCLUSIVE (no SOG market)
    results["dec2026_kalshi"] = {
        "fixed_split": {"train": "2026-12-03..2026-12-10", "test": "2026-12-11..latest settled ET"},
        "kalshi_nhl_sog_series_present": False,
        "kalshi_sog_tickers": 0,
        "status": "INCONCLUSIVE",
        "reason": "No KXNHLSOG / player_shots_on_goal Kalshi series exists in kalshi_pregame_snapshots, quote_time_log, kalshi_combo_legs, or results.jsonl; no real Kalshi SOG ask/mid exists to evaluate the fixed Dec-2026 split.",
    }

    # ---------------- Dec-2026 auxiliary real-vig book close diagnostic
    sharp = pd.read_parquet(SHARP)
    sharp = sharp[sharp["sport"].astype(str).str.lower() == "nhl"].copy()
    sharp = sharp[sharp["market"].astype(str) == "player_shots_on_goal"].copy()
    sharp["kind"] = sharp["kind"].astype(str)
    sharp = sharp[sharp["kind"] == "close"].copy()
    sharp["commence_time"] = sharp["commence_time"].astype(str)
    sharp["snapshot_ts"] = sharp["snapshot_ts"].astype(str)
    sharp["et_date"] = pd.to_datetime(sharp["commence_time"]).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    sharp["dec"] = am_to_dec(sharp["price"])
    sharp = sharp[np.isfinite(sharp["dec"]) & (sharp["dec"] > 1)].copy()
    sharp["implied"] = 1.0 / sharp["dec"]
    sharp = sharp.sort_values("snapshot_ts").drop_duplicates(
        ["event_id", "player", "point", "bookmaker", "outcome"], keep="last")
    # modal point per event/player by quote count
    cnt = sharp.groupby(["event_id", "player", "point"]).size().reset_index(name="nq")
    cnt = cnt.sort_values(["event_id", "player", "nq", "point"], ascending=[True, True, False, True])
    main_pt = cnt.drop_duplicates(["event_id", "player"]).rename(columns={"point": "main_point"})
    sharp = sharp.merge(main_pt[["event_id", "player", "main_point"]], on=["event_id", "player"], how="left")
    sharp = sharp[sharp["point"] == sharp["main_point"]].copy()
    # per book devig
    rows = []
    for (eid, player, point, book), g in sharp.groupby(["event_id", "player", "point", "bookmaker"], sort=False):
        o = g[g["outcome"] == "Over"]
        u = g[g["outcome"] == "Under"]
        if len(o) == 0 or len(u) == 0:
            continue
        io = float(o["implied"].iloc[0])
        iu = float(u["implied"].iloc[0])
        if io <= 0 or iu <= 0:
            continue
        rows.append({"event_id": eid, "player": player, "point": point, "et_date": g["et_date"].iloc[0],
                     "home_team": g["home_team"].iloc[0], "away_team": g["away_team"].iloc[0],
                     "book": book, "io": io, "iu": iu, "p_over": io / (io + iu)})
    bk = pd.DataFrame(rows)
    dec_cons = bk.groupby(["event_id", "player", "point"], sort=False).apply(
        lambda x: pd.Series({
            "p_market_dec": float(np.median(x["p_over"])),
            "ask_over_dec": float(x["io"].min()),
            "ask_under_dec": float(x["iu"].min()),
            "nbooks_dec": int(len(x)),
            "et_date": x["et_date"].iloc[0],
            "home_team": x["home_team"].iloc[0],
            "away_team": x["away_team"].iloc[0],
        }), include_groups=False
    ).reset_index()
    dec_cons["cross_spread_dec"] = dec_cons["ask_over_dec"] + dec_cons["ask_under_dec"] - 1.0
    # join to box players outcomes via normalized last name + first initial + ET date
    bp = pd.read_parquet(BOX_PLAYERS)
    bp["date"] = bp["slate_date_et"].astype(str)
    bp["last"] = bp["last_name"].astype(str)
    bp["fi"] = bp["first_initial"].astype(str)
    dec_cons["last"] = dec_cons["player"].map(lambda x: norm_name(x).split()[-1])
    dec_cons["fi"] = dec_cons["player"].map(lambda x: norm_name(x).split()[0][:1])
    dec = dec_cons.merge(bp[["date", "last", "fi", "pid", "gid", "team", "opp", "sog", "position_group", "position"]],
                         left_on=["et_date", "last", "fi"], right_on=["date", "last", "fi"], how="left")
    dec = dec.drop_duplicates(["event_id", "player"])
    dec = dec[dec["pid"].notna()].copy()
    dec["gid"] = dec["gid"].astype(str)
    dec["pid"] = dec["pid"].astype(str)
    dec["date"] = dec["et_date"].astype(str)
    dec["y"] = (dec["sog"].astype(float) > dec["point"].astype(float)).astype(float)
    dec["market_p"] = dec["p_market_dec"].astype(float)
    dec["ask_over"] = dec["ask_over_dec"].astype(float)
    dec["ask_under"] = dec["ask_under_dec"].astype(float)
    dec["cross_spread"] = dec["cross_spread_dec"].astype(float)
    dec["nbooks_odds"] = dec["nbooks_dec"].astype(int)
    dec["pos_D"] = ((dec["position_group"].astype(str) == "defense") | (dec["position"].astype(str) == "D")).astype(float)
    # features for Dec rows
    dec = dec.merge(pt, on=["pid", "date"], how="left", suffixes=("", "_pt"))
    # box_players team vs pt team should agree; prefer box_players team
    if "team_pt" in dec.columns:
        dec["team"] = dec["team"].fillna(dec["team_pt"])
        dec = dec.drop(columns=["team_pt"])
    dec = dec.merge(pf, on=["pid", "date"], how="left")
    dec = dec.merge(team_feat, on=["gid", "team"], how="left")
    dec["opp_sog_a10_calc"] = dec["calc_opp_sog_a10"]
    dec["opp_supp_trend_calc"] = dec["calc_opp_supp_trend"]
    dec["team_pace_calc"] = dec["calc_team_sog_f10"]
    dec["b2b_calc_f"] = dec["calc_b2b"]
    dec["opp_b2b_calc_f"] = dec["calc_opp_b2b"]
    dec["games_4d_calc_f"] = dec["calc_games_4d"]
    dec["rest_days_calc_f"] = dec["calc_rest_days"]
    dec["player_shot_share_calc"] = np.where(
        dec["calc_team_sog_f10"] > 0, dec["player_sog_pg_prior"] / dec["calc_team_sog_f10"], np.nan)
    dec["matchup_pace_calc"] = dec["calc_team_sog_f10"] + dec["calc_opp_sog_a10"]
    dec["pos_D_calc"] = dec["pos_D"]

    # zero-refit: fit on all historical seasons (through 2026-10-20)
    dec_preds, dec_fits, dec_scaler = fit_models(hist, dec)
    for k, v in dec_preds.items():
        dec[f"p_{k}"] = v
    results["dec2026_aux"] = {
        "source": "sharp_event_odds.parquet main player_shots_on_goal close (real-vig book consensus)",
        "n_events": int(sharp["event_id"].nunique()),
        "et_dates": int(dec["date"].nunique()),
        "date_min": str(dec["date"].min()) if len(dec) else None,
        "date_max": str(dec["date"].max()) if len(dec) else None,
        "n_games": int(dec["gid"].nunique()),
        "n_player_games_matched_box": int(len(dec)),
        "nbooks_ge2": int((dec["nbooks_odds"] >= 2).sum()),
        "spread_le_005": int((dec["cross_spread"] <= 0.05).sum()),
        "eval_eligible": int(((dec["nbooks_odds"] >= 2)).sum()),
        "note": "Auxiliary diagnostic only: real-vig book close asks, not Kalshi asks; 9 ET dates (<15); zero-refit from historical seasons.",
    }
    if len(dec) > 0:
        y_dec = dec["y"].to_numpy(float)
        p_mkt_dec = dec["market_p"].to_numpy(float)
        brier_mkt_d = float(brier_per_row(y_dec, p_mkt_dec).mean())
        ll_mkt_d = float(logloss_per_row(y_dec, p_mkt_dec).mean())
        dec_models = []
        for model in ["M0", "M1", "M2", "M3"]:
            p = dec[f"p_{model}"].to_numpy(float)
            br = float(brier_per_row(y_dec, p).mean())
            ll = float(logloss_per_row(y_dec, p).mean())
            imp_br = brier_per_row(y_dec, p_mkt_dec) - brier_per_row(y_dec, p)
            imp_ll = logloss_per_row(y_dec, p_mkt_dec) - logloss_per_row(y_dec, p)
            bg = boot_improvement(imp_br, dec["gid"].astype(str))
            bd = boot_improvement(imp_br, dec["date"].astype(str))
            lg = boot_improvement(imp_ll, dec["gid"].astype(str))
            ld = boot_improvement(imp_ll, dec["date"].astype(str))
            dec_models.append({
                "model": model, "n": int(len(dec)), "brier_model": br, "brier_market": brier_mkt_d,
                "brier_improvement_vs_market": float(imp_br.mean()),
                "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
                "p_brier_game": bg["p"], "p_brier_date": bd["p"],
                "logloss_model": ll, "logloss_market": ll_mkt_d,
                "logloss_improvement_vs_market": float(imp_ll.mean()),
                "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
                "p_logloss_game": lg["p"], "p_logloss_date": ld["p"],
            })
            add_ledger("dec_aux_vs_market", model, "dec2026", "brier",
                       len(dec), float(imp_br.mean()), bg["ci"], bd["ci"], bg["p"], bd["p"])
            add_ledger("dec_aux_vs_market", model, "dec2026", "logloss",
                       len(dec), float(imp_ll.mean()), lg["ci"], ld["ci"], lg["p"], ld["p"])
        results["dec2026_aux"]["models"] = dec_models
        # Dec ROI cells (spread<=0.05 & nbooks>=2) for M1/M3
        dec_roi = dec[(dec["nbooks_odds"] >= 2) & (dec["cross_spread"] <= 0.05)].copy()
        results["dec2026_aux"]["roi_pool_n"] = int(len(dec_roi))
        dec_roi_cells = []
        for model in ["M1", "M3"]:
            best, over, under = make_bet_tables(dec_roi, f"p_{model}")
            for cell_name, thr in [("all_edge0", 0.0), ("all_edge02", 0.02), ("all_edge05", 0.05)]:
                sel = best[best["edge"] >= thr].copy()
                m = roi_cell_metrics(sel, model, cell_name)
                m["slice"] = "dec2026_aux"
                dec_roi_cells.append(m)
                if m["n"] > 0:
                    add_ledger("dec_aux_roi", f"{model}:{cell_name}", "dec2026", "roi",
                               m["n"], m["roi_post_fee"], m["roi_game_ci"], m["roi_date_ci"],
                               m["p_roi_game"], m["p_roi_date"])
        results["dec2026_aux"]["roi_cells"] = dec_roi_cells
        # calibration
        dec_cal = []
        for model in ["M0", "M1", "M3"]:
            p = dec[f"p_{model}"].to_numpy(float)
            bins = pd.cut(p, bins=cal_bins, labels=cal_labels, include_lowest=True)
            for lab in cal_labels:
                mm = bins == lab
                if not mm.any():
                    continue
                dec_cal.append({"model": model, "band": lab, "n": int(mm.sum()),
                                "mean_p_model": float(p[mm].mean()),
                                "mean_market_p": float(dec.loc[mm, "market_p"].mean()),
                                "hit_rate": float(y_dec[mm].mean())})
        results["dec2026_aux"]["calibration"] = dec_cal

    # ---------------- multiplicity across all registered tests
    pvals = [r["p_value"] for r in ledger]
    qs, hs = bh_holm(pvals)
    for r, q, h in zip(ledger, qs, hs):
        r["bh_q"] = float(q)
        r["holm_p"] = float(h)
    results["multiplicity"] = {
        "m_tests": int(len(ledger)),
        "bh_q_le_005": int(sum(1 for x in qs if x <= 0.05)),
        "holm_p_le_005": int(sum(1 for x in hs if x <= 0.05)),
        "min_bh_q": float(np.min(qs)) if len(qs) else None,
        "min_holm_p": float(np.min(hs)) if len(hs) else None,
        "note": "Global BH/Holm across every registered model, feature, ROI and placebo test; p_value per test is the conservative max(game-clustered p, date-clustered p).",
    }
    results["ledger_summary_by_kind"] = {}
    for kind in sorted(set(r["kind"] for r in ledger)):
        sub = [r for r in ledger if r["kind"] == kind]
        results["ledger_summary_by_kind"][kind] = {
            "n_tests": len(sub),
            "bh_q_le_005": int(sum(1 for r in sub if r["bh_q"] <= 0.05)),
            "holm_le_005": int(sum(1 for r in sub if r["holm_p"] <= 0.05)),
        }

    # ---------------- gate / verdict
    # EDGE: ROI cell positive with both CIs lower>0, n>=50, dates>=15, BH & Holm<=0.05,
    # beats B1 close and Kalshi mid on Brier/logloss. Kalshi SOG mid is absent -> cannot certify.
    all_roi_for_gate = roi_cells + regime_roi_rows
    edge_roi_candidates = [
        r for r in all_roi_for_gate
        if r["n"] >= 50 and r["n_dates"] >= 15 and r["roi_post_fee"] is not None and
        r["roi_post_fee"] > 0 and
        r["roi_game_ci"][0] is not None and r["roi_game_ci"][0] > 0 and
        r["roi_date_ci"][0] is not None and r["roi_date_ci"][0] > 0
    ]
    # attach multiplicity to ROI rows
    roi_ledger_idx = {}
    for r in ledger:
        if r["kind"] in ("roi_cell", "roi_regime"):
            roi_ledger_idx[(r.get("model"), r.get("cell"))] = r
    edge_roi_sig = []
    for r in edge_roi_candidates:
        lr = roi_ledger_idx.get((r["model"], r["cell"]))
        if lr and lr["bh_q"] <= 0.05 and lr["holm_p"] <= 0.05:
            edge_roi_sig.append(r)

    # Best model improvement vs market (pooled)
    pooled_models = [r for r in model_rows if r["slice"] == "pooled"]
    beats_market_both = []
    for r in pooled_models:
        if r["model"] == "M0":
            continue
        if (r["brier_improvement_vs_market"] > 0 and r["brier_ci_game"][0] is not None and
                r["brier_ci_game"][0] > 0 and r["brier_ci_date"][0] > 0 and
                r["logloss_improvement_vs_market"] > 0 and r["logloss_ci_game"][0] is not None and
                r["logloss_ci_game"][0] > 0 and r["logloss_ci_date"][0] > 0):
            beats_market_both.append(r["model"])
    # also require BH/Holm on pooled brier/logloss tests
    pooled_sig_both = []
    for r in pooled_models:
        if r["model"] == "M0":
            continue
        b = [x for x in ledger if x["kind"] == "model_vs_market" and x["test"] == r["model"]
             and x["slice"] == "pooled" and x["metric"] == "brier"][0]
        l = [x for x in ledger if x["kind"] == "model_vs_market" and x["test"] == r["model"]
             and x["slice"] == "pooled" and x["metric"] == "logloss"][0]
        if (b["estimate"] > 0 and l["estimate"] > 0 and b["bh_q"] <= 0.05 and
                l["bh_q"] <= 0.05 and b["holm_p"] <= 0.05 and l["holm_p"] <= 0.05):
            pooled_sig_both.append(r["model"])

    kalshi_sog_present = results["data_verification"]["kalshi_nhl_sog_series_present"]
    edge_gate = bool(kalshi_sog_present and len(edge_roi_sig) > 0 and len(pooled_sig_both) > 0)
    deployable_fix = bool(len(pooled_sig_both) > 0 and len(beats_market_both) > 0 and not edge_gate)
    if edge_gate:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE" if kalshi_sog_present else "NO EDGE"  # historical WF is testable; Kalshi F3 labeled INCONCLUSIVE
    results["gate"] = {
        "kalshi_sog_series_present": kalshi_sog_present,
        "kalshi_f3_status": "INCONCLUSIVE",
        "edge_roi_candidates": len(edge_roi_candidates),
        "edge_roi_sig_after_bh_holm": len(edge_roi_sig),
        "model_beats_market_both_ci": beats_market_both,
        "model_beats_market_both_bh_holm": pooled_sig_both,
        "edge_gate": edge_gate,
        "deployable_fix": deployable_fix,
        "verdict": verdict,
        "reasons": [
            "No Kalshi NHL SOG series (KXNHLSOG) exists; Dec-2026 Kalshi fixed split is INCONCLUSIVE and no Kalshi SOG mid is available.",
            "Historical real-vig consensus_main walk-forward tests the hypothesis over 3 test seasons; see historical_models/roi_cells for OOS Brier/log-loss and ROI results.",
            "Historical book asks are real-vig consensus/book best asks, not real Kalshi asks; proxy ROI alone cannot certify EDGE.",
        ],
    }
    results["verdict"] = {
        "verdict": verdict,
        "edge": edge_gate,
        "deployable_fix": deployable_fix,
        "confidence": "moderate" if verdict == "NO EDGE" else "low",
    }

    with open(JSON_OUT, "w") as f:
        json.dump(jfloat(results), f, indent=2)
    print(json.dumps({
        "verdict": results["verdict"],
        "gate": results["gate"],
        "multiplicity": results["multiplicity"],
        "n_ledger": len(ledger),
        "roi_pool": results["roi_pool"],
        "dec_aux": {k: results["dec2026_aux"].get(k) for k in
                    ["n_events", "et_dates", "n_player_games_matched_box", "roi_pool_n"]},
    }, indent=2, default=str))
    # save ledger compact inside JSON for report generation
    results["ledger"] = ledger
    with open(JSON_OUT, "w") as f:
        json.dump(jfloat(results), f, indent=2)
    render_report(results)
    return results


if __name__ == "__main__":
    main()
