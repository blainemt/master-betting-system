#!/usr/bin/env python3
"""FBQ-397 / CoS-065 Track 3 #3: OT & Blowout Minute-Tail Hazards.

Research only. Read-only derived inputs; read-only SQLite only on
data/odds_hist.db and research/line_movement/shadow_logger/shadow_quotes.db
(the brief path research/strategy_lab/shadow_quotes.db does not exist) via
?mode=ro. No live APIs, no bets, no secrets, no writes outside this folder.

Hypothesis: close-spread/high-pace games carry elevated OT probability
(+5 extra minutes busting high-prob NO overs), while wide-spread mismatches
carry Q4 starter bench-pull hazard (-8 lost minutes busting high-prob YES
overs). A competing-risks OT/blowout minute-tail hazard filter vetoes YES
legs in high-blowout spots and NO legs in high-OT spots.

Outputs:
  fbq397_cos065_ot_blowout_minute_tail_hazards.json
  fbq397_cos065_ot_blowout_minute_tail_hazards.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import gc
import json
import math
import os
import re
import sqlite3
import unicodedata
import zlib
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
NBA_BASE = os.path.join(RUN, "fs_nba_base.parquet")
NHL_DATA = os.path.join(RUN, "fs_nhl_dataset.parquet")
NHL_CONTRACTS = os.path.join(RUN, "fs_nhl_contracts_features.parquet")
NBA_TG = os.path.join(ROOT, "data", "nba_factors", "team_games.pkl")
NHL_GAMES = os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl")
NBA_TH = os.path.join(ROOT, "research", "matchup_features", "cos065_tail_hazard", "nba_tail_hazard.parquet")
NHL_TH = os.path.join(ROOT, "research", "matchup_features", "cos065_tail_hazard", "nhl_tail_hazard.parquet")
ODDS_DB = os.path.join(ROOT, "data", "odds_hist.db")
SHADOW_DB = os.path.join(ROOT, "research", "line_movement", "shadow_logger", "shadow_quotes.db")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
OUT_STEM = "fbq397_cos065_ot_blowout_minute_tail_hazards"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")

SEED = 3972026
B_BOOT = 1000
BAD_MMDD = {"11-28", "11-29"}
FEE_TAKER = 0.07
FEE_MAKER = 0.0
FEE_MAKER_STRESS = 0.0175
SPREAD_MAX = 0.05
MIN_SEL = 20

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]

BANDS = {"band80_96": (0.80, 0.96), "band90_96": (0.90, 0.96)}
SENS_BANDS = {"ge80": (0.80, 1.0), "ge90": (0.90, 1.0)}

PROP_SERIES = {
    "KXNBAPTS": ("NBA", "points"),
    "KXNBAREB": ("NBA", "rebounds"),
    "KXNBAAST": ("NBA", "assists"),
    "KXNBA3PT": ("NBA", "threes"),
    "KXNHLPTS": ("NHL", "player_points"),
}
GAME_SERIES = ["KXNBASPREAD", "KXNBATOTAL", "KXNHLSPREAD", "KXNHLTOTAL",
               "KXNBAGAME", "KXNHLGAME"]

NBA_NAME_TO_CODE = {
    "Atlanta": "ATL", "Boston": "BOS", "Brooklyn": "BKN", "Charlotte": "CHA",
    "Chicago": "CHI", "Cleveland": "CLE", "Dallas": "DAL", "Denver": "DEN",
    "Detroit": "DET", "Golden State": "GS", "Houston": "HOU", "Indiana": "IND",
    "Los Angeles C": "LAC", "Los Angeles L": "LAL", "Memphis": "MEM",
    "Miami": "MIA", "Milwaukee": "MIL", "Minnesota": "MIN",
    "New Orleans": "NO", "New York": "NY", "Oklahoma City": "OKC",
    "Orlando": "ORL", "Philadelphia": "PHI", "Phoenix": "PHX",
    "Portland": "POR", "Sacramento": "SAC", "San Antonio": "SA",
    "Toronto": "TOR", "Utah": "UTAH", "Washington": "WSH",
}
NHL_NAME_TO_CODE = {
    "Anaheim": "ANA", "Boston": "BOS", "Buffalo": "BUF", "Calgary": "CGY",
    "Carolina": "CAR", "Chicago": "CHI", "Colorado": "COL", "Columbus": "CBJ",
    "Dallas": "DAL", "Detroit": "DET", "Edmonton": "EDM", "Florida": "FLA",
    "Los Angeles": "LAK", "Minnesota": "MIN", "Montreal": "MTL",
    "Nashville": "NSH", "New Jersey": "NJD", "New York I": "NYI",
    "New York R": "NYR", "Ottawa": "OTT", "Philadelphia": "PHI",
    "Pittsburgh": "PIT", "San Jose": "SJS", "Seattle": "SEA",
    "St. Louis": "STL", "Tampa Bay": "TBL", "Toronto": "TOR", "Utah": "UTA",
    "Vancouver": "VAN", "Vegas": "VGK", "Washington": "WSH",
    "Winnipeg": "WPG",
}


def log(msg):
    print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}", flush=True)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return "".join(toks)


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    return o


def dseed(*parts):
    s = "|".join(str(p) for p in parts)
    return (SEED + zlib.crc32(s.encode("utf-8"))) % (2**31 - 1)


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * n / rank)
        q[i] = prev
    return np.minimum(q, 1.0)


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        prev = min(1.0, max(prev, (n - rank + 1) * p[i]))
        q[i] = prev
    return q


def ceil_fee(price, rate):
    price = np.asarray(price, float)
    return np.ceil(rate * price * (1.0 - price) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, float), -35.0, 35.0)))


def losses(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return (p - y) ** 2, -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def cluster_codes(vals):
    codes, uniq = pd.factorize(pd.Series(vals))
    return np.asarray(codes, dtype=np.int64), len(uniq)


def boot_idx(k, seed):
    rng = np.random.default_rng(seed)
    return rng.integers(0, k, size=(B_BOOT, k))


def boot_mean_diff(diff, codes, k, idx, one_sided_positive=False):
    s = np.bincount(codes, weights=diff, minlength=k)
    c = np.bincount(codes, minlength=k).astype(float)
    est = s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    if one_sided_positive:
        pv = (np.sum(est <= 0) + 1) / (B_BOOT + 1)
    else:
        pv = 2.0 * min((np.sum(est <= 0) + 1) / (B_BOOT + 1),
                       (np.sum(est >= 0) + 1) / (B_BOOT + 1))
    return float(np.mean(diff)), [float(lo), float(hi)], float(min(1.0, pv))


def boot_ratio_ci(num, den, codes, k, idx):
    sn = np.bincount(codes, weights=num, minlength=k)
    sd = np.bincount(codes, weights=den, minlength=k)
    est = sn[idx].sum(axis=1) / np.maximum(sd[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = 2.0 * min((np.sum(est <= 0) + 1) / (B_BOOT + 1),
                   (np.sum(est >= 0) + 1) / (B_BOOT + 1))
    return [float(lo), float(hi)], float(min(1.0, pv))


def boot_bust_reduction(hit_all, gate_all, codes, k, idx):
    """bust_all - bust_gated (gated = kept or vetoed depending on mask)."""
    ba = np.bincount(codes, weights=(1.0 - hit_all), minlength=k)
    ca = np.bincount(codes, minlength=k).astype(float)
    m = gate_all.astype(bool)
    if not m.any():
        return float("nan"), [float("nan"), float("nan")], float("nan")
    bg = np.bincount(codes[m], weights=(1.0 - hit_all[m]), minlength=k)
    cg = np.bincount(codes[m], minlength=k).astype(float)
    num_a = ba[idx].sum(axis=1)
    den_a = ca[idx].sum(axis=1)
    num_g = bg[idx].sum(axis=1)
    den_g = cg[idx].sum(axis=1)
    ok = (den_a > 0) & (den_g > 0)
    est = np.full(idx.shape[0], np.nan)
    est[ok] = num_a[ok] / den_a[ok] - num_g[ok] / den_g[ok]
    est = est[np.isfinite(est)]
    obs = float((1.0 - hit_all).mean() - (1.0 - hit_all[m]).mean())
    if len(est) == 0:
        return obs, [float("nan"), float("nan")], float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = (np.sum(est <= 0) + 1) / (len(est) + 1)
    return obs, [float(lo), float(hi)], float(min(1.0, pv))


def boot_top_vs_rest(bust, top_mask, codes, k, idx):
    top = top_mask.astype(bool)
    rest = ~top
    if not top.any() or not rest.any():
        return float("nan"), [float("nan"), float("nan")], float("nan")
    bt = np.bincount(codes[top], weights=bust[top], minlength=k)
    ct = np.bincount(codes[top], minlength=k).astype(float)
    br = np.bincount(codes[rest], weights=bust[rest], minlength=k)
    cr = np.bincount(codes[rest], minlength=k).astype(float)
    d_t = ct[idx].sum(axis=1)
    d_r = cr[idx].sum(axis=1)
    ok = (d_t > 0) & (d_r > 0)
    est = np.full(idx.shape[0], np.nan)
    est[ok] = bt[idx].sum(axis=1)[ok] / d_t[ok] - br[idx].sum(axis=1)[ok] / d_r[ok]
    est = est[np.isfinite(est)]
    obs = float(bust[top].mean() - bust[rest].mean())
    if len(est) == 0:
        return obs, [float("nan"), float("nan")], float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = 2.0 * min((np.sum(est <= 0) + 1) / (len(est) + 1),
                   (np.sum(est >= 0) + 1) / (len(est) + 1))
    return obs, [float(lo), float(hi)], float(min(1.0, pv))


class StdLogit:
    """Small wrapper: median-impute, standardize, L2 logistic."""

    def __init__(self, features, C=1.0):
        self.features = list(features)
        self.C = C
        self.clf = None

    def fit(self, df, ycol):
        X = df[self.features].to_numpy(float)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        X = np.where(np.isfinite(X), X, self.med)
        self.mu = X.mean(axis=0)
        self.sd = X.std(axis=0)
        self.sd[self.sd < 1e-9] = 1.0
        y = df[ycol].to_numpy(int)
        self.clf = LogisticRegression(C=self.C, max_iter=2000, solver="lbfgs")
        self.clf.fit((X - self.mu) / self.sd, y)
        self.coef_ = {f: float(c) for f, c in zip(self.features, self.clf.coef_[0])}
        self.intercept_ = float(self.clf.intercept_[0])
        return self

    def predict(self, df):
        X = df[self.features].to_numpy(float)
        X = np.where(np.isfinite(X), X, self.med)
        return self.clf.predict_proba((X - self.mu) / self.sd)[:, 1]


def season_from_date(d):
    d = pd.to_datetime(d)
    year = d.year
    start = year if d.month >= 10 else year - 1
    return f"{start}-{str(start + 1)[-2:]}"


def mmdd_bad(dates):
    s = pd.Series(dates).astype(str)
    return s.str[5:10].isin(BAD_MMDD).to_numpy()


# =====================================================================
# Structure loaders: game outcomes + strictly causal pregame features
# =====================================================================
def load_nba_structure():
    log("loading NBA structure (team_games + tail_hazard + fs_nba_base)...")
    tg = pd.read_pickle(NBA_TG)
    tg["gid"] = tg["gid"].astype(str)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg["season_label"] = tg["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26"})
    tg["date"] = tg["date"].astype(str)
    th_cols = ["gid", "pid", "team", "slate_date", "season",
               "th_nba_team_spread", "th_nba_abs_spread", "th_nba_pregame_total",
               "th_nba_pace_env", "th_nba_team_pace_prior15", "th_nba_opp_pace_prior15"]
    th = pd.read_parquet(NBA_TH, columns=th_cols)
    th["gid"] = th["gid"].astype(str)
    th_g = th.groupby("gid", as_index=False).agg(
        abs_spread=("th_nba_abs_spread", "first"),
        total=("th_nba_pregame_total", "first"),
        pace_prior=("th_nba_pace_env", "first"),
        th_season=("season", "first"),
        th_date=("slate_date", "first"))
    # one game row from team_games (prefer home=1)
    g = tg.sort_values(["gid", "home"], ascending=[True, False]).drop_duplicates("gid").copy()
    g = g.merge(th_g, on="gid", how="inner")
    g["ot"] = (g["periods"] > 4).astype(int)
    g["fav_mag"] = np.nan
    g["pace"] = g["pace_prior"]
    games = g[["gid", "season_label", "date", "periods", "ot", "margin", "margin_q3",
               "garbage_secs", "starter_min", "bench_min", "garbage_game", "blowout_game",
               "close_game", "team", "home", "opp", "abs_spread", "total", "pace"]].copy()
    team = tg[["gid", "team", "season_label", "date", "home", "periods", "margin",
               "t_pull_when_leading", "t_pull_when_trailing",
               "t_q4_close_starter_min", "t_q4_lead_starter_min", "starter_min",
               "garbage_secs"]].copy()

    bcols = ["gid", "pid", "event_id", "date_et", "season", "market", "player",
             "min_mean", "min_sd", "min_actual", "margin_actual",
             "blowout_sens", "p_min_lt24", "pct_min24", "team", "opp"]
    b = pd.read_parquet(NBA_BASE, columns=bcols)
    b["gid"] = b["gid"].astype(str)
    b["season_label"] = b["season"].astype(str)
    b = b[b["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    pg = b.drop_duplicates(["gid", "pid"]).copy()
    pg["pkey"] = pg["player"].map(norm_name)
    pg["starter_tier"] = (pg["min_mean"] >= 28).astype(float)
    pg["pull"] = ((pg["min_mean"] >= 28) & (pg["min_actual"] > 0)
                   & (pg["min_actual"] <= 0.80 * pg["min_mean"])
                   & (pg["margin_actual"].abs() >= 15)).astype(int)
    pg = pg.merge(games[["gid", "abs_spread", "total", "pace"]], on="gid", how="left")
    pg = pg.merge(team[["gid", "team", "t_pull_when_leading", "t_pull_when_trailing"]],
                  on=["gid", "team"], how="left")
    pg["coach_pull"] = pg["t_pull_when_leading"]
    # Map (gid, normalized player) -> pid for leg panels
    pid_map = pg[["gid", "pid", "pkey", "team"]].drop_duplicates(["gid", "pkey"]).copy()
    audit = {
        "games": int(len(games)),
        "games_by_season": games.groupby("season_label").size().to_dict(),
        "ot_rate_by_season": games.groupby("season_label")["ot"].mean().round(5).to_dict(),
        "ot_events": int(games["ot"].sum()),
        "player_games": int(len(pg)),
        "player_games_by_season": pg.groupby("season_label").size().to_dict(),
        "pull_events": int(pg["pull"].sum()),
        "pull_rate_by_season": pg.groupby("season_label")["pull"].mean().round(5).to_dict(),
        "min_mean_missing": float(pg["min_mean"].isna().mean()),
        "coach_pull_missing": float(pg["coach_pull"].isna().mean()),
        "abs_spread_mean": float(games["abs_spread"].mean()),
        "total_mean": float(games["total"].mean()),
        "pace_mean": float(games["pace"].mean()),
    }
    return games, team, pg, pid_map, audit


def load_nhl_structure():
    log("loading NHL structure (games_analysis + fs_nhl_dataset)...")
    ncols = ["gid", "pid", "team", "opp", "date", "season", "cur_toi", "toi_prior",
             "toi_prior3", "toi_trend", "pp_share_prior", "pos_D",
             "team_gf10", "team_ga10", "team_sog_f10", "team_sog_a10"]
    n = pd.read_parquet(NHL_DATA, columns=ncols)
    n["gid"] = n["gid"].astype(str)
    n["season_label"] = n["season"].astype(str)
    g = pd.read_pickle(NHL_GAMES)[["gid", "ot", "margin", "close_p_ml", "close_tot",
                                   "season", "date"]].copy()
    g["gid"] = g["gid"].astype(str)
    g["season_label"] = g["season"].map({2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"})
    g["date"] = g["date"].astype(str)
    g = g[g["season"].isin([2023, 2024, 2025])].copy()
    # team prior shot environment (strictly prior rolling in fs_nhl_dataset)
    tt = n.drop_duplicates(["gid", "team"]).copy()
    tt["pace_team"] = (tt["team_sog_f10"] + tt["team_sog_a10"]) / 2.0
    pace = tt.groupby("gid")["pace_team"].mean()
    g["pace"] = g["gid"].map(pace)
    g["total"] = g["close_tot"]
    g["fav_mag"] = (g["close_p_ml"] - 0.5).abs()
    g["ot_flag"] = g["ot"].astype(int)
    games = g[["gid", "season_label", "date", "ot", "ot_flag", "margin",
               "close_p_ml", "close_tot", "fav_mag", "total", "pace"]].copy()

    pg = n[n["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    pg = pg.merge(g[['gid', 'ot', 'margin', 'fav_mag', 'total', 'pace']].rename(
        columns={"ot": "game_ot"}), on="gid", how="left")
    pg["game_date"] = pg["date"].astype(str)
    pg["tier"] = (pg["toi_prior"] >= 16).astype(int)
    pg["star_pull_cur"] = ((pg["toi_prior"] >= 16) & (pg["cur_toi"] > 0)
                            & (pg["cur_toi"] <= 0.75 * pg["toi_prior"])).astype(float)
    pg["pull"] = ((pg["toi_prior"] >= 16) & (pg["cur_toi"] > 0)
                  & (pg["cur_toi"] <= 0.75 * pg["toi_prior"])
                  & (pg["margin"].abs() >= 3)).astype(int)
    # strictly causal team coach pull rate = prior expanding mean of team star-pull fraction
    tg = pg.groupby(["gid", "team"], as_index=False).agg(
        pull_frac=("star_pull_cur", "mean"), game_date=("game_date", "first"))
    tg = tg.sort_values(["team", "game_date", "gid"]).reset_index(drop=True)
    tg["coach_pull"] = tg.groupby("team")["pull_frac"].transform(
        lambda s: s.shift(1).expanding(min_periods=3).mean())
    # last value in 2025-26 per team for F3 (causal: last completed season)
    team_last = tg.sort_values(["team", "game_date", "gid"]).groupby("team").tail(1)
    team_pull_f3 = team_last.set_index("team")["coach_pull"].to_dict()
    pg = pg.merge(tg[["gid", "team", "coach_pull"]], on=["gid", "team"], how="left")
    audit = {
        "games": int(len(games)),
        "games_by_season": games.groupby("season_label").size().to_dict(),
        "ot_rate_by_season": games.groupby("season_label")["ot_flag"].mean().round(5).to_dict(),
        "ot_events": int(games["ot_flag"].sum()),
        "player_games": int(len(pg)),
        "player_games_by_season": pg.groupby("season_label").size().to_dict(),
        "pull_events": int(pg["pull"].sum()),
        "pull_rate_by_season": pg.groupby("season_label")["pull"].mean().round(5).to_dict(),
        "fav_mag_missing": float(games["fav_mag"].isna().mean()),
        "total_missing": float(games["total"].isna().mean()),
        "coach_pull_missing": float(pg["coach_pull"].isna().mean()),
        "fav_mag_mean": float(games["fav_mag"].mean()),
        "total_mean": float(games["total"].mean()),
        "pace_mean": float(games["pace"].mean()),
    }
    return games, pg, team_pull_f3, audit


# =====================================================================
# Historical leg panels (real-vig and translated-fair, clearly separated)
# =====================================================================
def load_hist_panels(pid_map_nba, nhl_pid_map):
    log("loading fs_parlay_legs historical panels...")
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side", "line",
            "alt_dist", "ask", "fair", "hit", "price_source"]
    df = pd.read_parquet(LEGS_PATH, columns=cols)
    df["gid"] = df["gid"].astype(str)
    df["season_label"] = df["season"].astype(str)
    df = df[df["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    df["side"] = df["side"].astype(str).str.upper()
    for c in ["ask", "fair", "hit", "line", "alt_dist"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    bad = mmdd_bad(df["date"])
    df = df[~bad].copy()
    df["pkey"] = df["player_key"].map(norm_name)

    # ET slate_date maps by gid
    b = pd.read_parquet(NBA_BASE, columns=["gid", "date_et"])
    b["gid"] = b["gid"].astype(str)
    nba_date = b.drop_duplicates("gid").set_index("gid")["date_et"].astype(str).to_dict()
    g = pd.read_pickle(NHL_GAMES)[["gid", "date"]].copy()
    g["gid"] = g["gid"].astype(str)
    nhl_date = g.drop_duplicates("gid").set_index("gid")["date"].astype(str).to_dict()

    ok = (df["ask"].between(0.05, 0.98)) & (df["fair"].between(0.01, 0.99)) & df["hit"].isin([0, 1])
    base = df[ok].copy()

    # (a) NBA translated-main-fair alt lines: probability/bust evaluation ONLY (no ROI).
    nba_syn = base[(base["sport"] == "NBA") & (base["price_source"] == "translated_main_fair")].copy()
    nba_syn = nba_syn.merge(pid_map_nba[["gid", "pkey", "pid", "team"]], on=["gid", "pkey"], how="left")
    nba_syn["date"] = nba_syn["gid"].map(nba_date)
    nba_syn = nba_syn[nba_syn["date"].notna()].copy()
    nba_syn_audit = {
        "rows": int(len(nba_syn)), "pid_matched": float(nba_syn["pid"].notna().mean()),
        "by_side": nba_syn.groupby("side").size().to_dict(),
        "by_season": nba_syn.groupby("season_label").size().to_dict(),
        "band80_96": {s: int(nba_syn[(nba_syn.side == s) & nba_syn.ask.between(0.80, 0.96)].shape[0]) for s in ["YES", "NO"]},
        "band90_96": {s: int(nba_syn[(nba_syn.side == s) & nba_syn.ask.between(0.90, 0.96)].shape[0]) for s in ["YES", "NO"]},
    }

    # (b) NBA real-vig consensus_main (both sides; mostly main-line ~0.5).
    nba_rv = base[(base["sport"] == "NBA") & (base["price_source"] == "consensus_main")].copy()
    nba_rv = nba_rv.merge(pid_map_nba[["gid", "pkey", "pid", "team"]], on=["gid", "pkey"], how="left")
    nba_rv["date"] = nba_rv["gid"].map(nba_date)
    nba_rv = nba_rv[nba_rv["date"].notna()].copy()
    nba_rv_audit = {
        "rows": int(len(nba_rv)), "pid_matched": float(nba_rv["pid"].notna().mean()),
        "by_side": nba_rv.groupby("side").size().to_dict(),
        "band80_96": {s: int(nba_rv[(nba_rv.side == s) & nba_rv.ask.between(0.80, 0.96)].shape[0]) for s in ["YES", "NO"]},
    }

    # (c) NHL real-vig book_contract (both sides).
    nhl_rv = base[(base["sport"] == "NHL") & (base["price_source"] == "book_contract")].copy()
    nhl_rv = nhl_rv.merge(nhl_pid_map, on=["gid", "pkey"], how="left")
    nhl_rv["date"] = nhl_rv["gid"].map(nhl_date)
    nhl_rv = nhl_rv[nhl_rv["date"].notna()].copy()
    nhl_rv_audit = {
        "rows": int(len(nhl_rv)), "pid_matched": float(nhl_rv["pid"].notna().mean()),
        "by_side": nhl_rv.groupby("side").size().to_dict(),
        "band80_96": {s: int(nhl_rv[(nhl_rv.side == s) & nhl_rv.ask.between(0.80, 0.96)].shape[0]) for s in ["YES", "NO"]},
        "band90_96": {s: int(nhl_rv[(nhl_rv.side == s) & nhl_rv.ask.between(0.90, 0.96)].shape[0]) for s in ["YES", "NO"]},
    }
    del df, base
    gc.collect()
    return nba_syn, nba_rv, nhl_rv, {"nba_translated_fair": nba_syn_audit,
                                       "nba_consensus_main": nba_rv_audit,
                                       "nhl_book_contract": nhl_rv_audit}


def _am2imp(p):
    p = pd.to_numeric(p, errors="coerce")
    pv = p.to_numpy(float)
    out = np.full(len(pv), np.nan)
    pos = pv > 0
    neg = pv < 0
    out[pos] = 100.0 / (pv[pos] + 100.0)
    out[neg] = (-pv[neg]) / ((-pv[neg]) + 100.0)
    return out


def load_odds_hist_panel(pid_map_nba, nhl_pid_map, games_nba, games_nhl):
    """Real-vig consensus alt-line panel from odds_hist.db (read-only URI)."""
    log("loading real-vig consensus alt-line panel from data/odds_hist.db (?mode=ro)...")
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    audit = {}
    out_parts = []
    try:
        # ---- NBA ----
        d = pd.read_sql_query(
            "select event_id,commence_time,home,away,snapshot_ts,book,market,player,line,\n"
            "over_price,under_price from prop_lines where sport='basketball_nba'", con)
        audit["nba_raw_odds_rows"] = int(len(d))
        d["snap"] = pd.to_datetime(d["snapshot_ts"], utc=True)
        d["comm"] = pd.to_datetime(d["commence_time"], utc=True)
        d = d[d["snap"] <= d["comm"]].copy()
        d["snap_ts"] = d["snap"].astype("int64")
        d = d.loc[d.groupby(["event_id", "book", "market", "player", "line"])["snap_ts"].idxmax()].copy()
        d["imp_o"] = _am2imp(d["over_price"])
        d["imp_u"] = _am2imp(d["under_price"])
        d = d[np.isfinite(d.imp_o) & np.isfinite(d.imp_u) & (d.imp_o > 0) & (d.imp_u > 0)
              & (d.imp_o < 1) & (d.imp_u < 1)].copy()
        d["p_o"] = d.imp_o / (d.imp_o + d.imp_u)
        g = d.groupby(["event_id", "market", "player", "line"]).agg(
            nbooks=("book", "nunique"), fair_o=("p_o", "median"),
            ask_o=("imp_o", "median"), ask_u=("imp_u", "median"),
            comm=("comm", "first")).reset_index()
        g = g[(g["nbooks"] >= 2) & (np.abs(g["line"] - np.round(g["line"])) > 0.1)].copy()
        g["pkey"] = g["player"].map(norm_name)
        braw = pd.read_parquet(NBA_BASE, columns=["event_id", "gid", "pid", "date_et", "season", "player", "actual", "market"])
        braw["gid"] = braw["gid"].astype(str)
        braw["pkey"] = braw["player"].map(norm_name)
        braw = braw.drop_duplicates(["event_id", "market", "pkey"])
        m = g.merge(braw[["event_id", "market", "pkey", "gid", "pid", "date_et", "season", "actual"]],
                    on=["event_id", "market", "pkey"], how="left")
        audit["nba_consensus_lines"] = int(len(g))
        audit["nba_matched_outcome"] = int(m["gid"].notna().sum())
        mm = m[m["gid"].notna()].copy()
        mm["date_et"] = pd.to_datetime(mm["comm"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        mm["season_label"] = mm["season"].astype(str)
        mm = mm[mm["season_label"].isin(["2023-24", "2024-25", "2025-26"])]
        mm = mm[~mmdd_bad(mm["date_et"])]
        yes = mm.copy()
        yes["side"] = "YES"; yes["ask"] = yes["ask_o"]; yes["fair"] = yes["fair_o"]
        yes["hit"] = (yes["actual"] > yes["line"]).astype(int)
        no = mm.copy()
        no["side"] = "NO"; no["ask"] = no["ask_u"]; no["fair"] = 1.0 - no["fair_o"]
        no["hit"] = (no["actual"] < no["line"]).astype(int)
        pn = pd.concat([yes, no], ignore_index=True)
        pn["sport"] = "NBA"; pn["date"] = pn["date_et"]
        pn["price_source"] = "odds_hist_consensus"
        out_parts.append(pn[["sport", "season_label", "date", "gid", "pid", "side", "line",
                             "ask", "fair", "hit", "price_source"]])
        audit["nba_legs"] = int(len(pn))

        # ---- NHL ----
        d = pd.read_sql_query(
            "select event_id,commence_time,home,away,snapshot_ts,book,market,player,line,\n"
            "over_price,under_price from prop_lines where sport='icehockey_nhl'", con)
        audit["nhl_raw_odds_rows"] = int(len(d))
        d["snap"] = pd.to_datetime(d["snapshot_ts"], utc=True)
        d["comm"] = pd.to_datetime(d["commence_time"], utc=True)
        d = d[d["snap"] <= d["comm"]].copy()
        d["snap_ts"] = d["snap"].astype("int64")
        d = d.loc[d.groupby(["event_id", "book", "market", "player", "line"])["snap_ts"].idxmax()].copy()
        d["imp_o"] = _am2imp(d["over_price"])
        d["imp_u"] = _am2imp(d["under_price"])
        d = d[np.isfinite(d.imp_o) & np.isfinite(d.imp_u) & (d.imp_o > 0) & (d.imp_u > 0)
              & (d.imp_o < 1) & (d.imp_u < 1)].copy()
        d["p_o"] = d.imp_o / (d.imp_o + d.imp_u)
        g = d.groupby(["event_id", "market", "player", "line"]).agg(
            nbooks=("book", "nunique"), fair_o=("p_o", "median"),
            ask_o=("imp_o", "median"), ask_u=("imp_u", "median"),
            comm=("comm", "first")).reset_index()
        g = g[(g["nbooks"] >= 2) & (np.abs(g["line"] - np.round(g["line"])) > 0.1)].copy()
        g["pkey"] = g["player"].map(norm_name)
        c = pd.read_parquet(NHL_CONTRACTS, columns=["event_id", "player", "gid", "pid", "date", "season"])
        c["gid"] = c["gid"].astype(str)
        c["pkey"] = c["player"].map(norm_name)
        cmap = c[["event_id", "pkey", "gid", "pid"]].drop_duplicates(["event_id", "pkey"])
        m = g.merge(cmap, on=["event_id", "pkey"], how="left")
        audit["nhl_consensus_lines"] = int(len(g))
        audit["nhl_matched_player"] = int(m["pid"].notna().sum())
        mm = m[m["pid"].notna()].copy()
        nn = pd.read_parquet(NHL_DATA, columns=["gid", "pid", "y_goals", "y_assists", "y_points", "y_sog"])
        nn["gid"] = nn["gid"].astype(str); nn["pid"] = nn["pid"].astype(str)
        mm["pid"] = mm["pid"].astype(str)
        mm = mm.merge(nn.drop_duplicates(["gid", "pid"]), on=["gid", "pid"], how="left")
        mm["actual"] = np.where(mm["market"] == "player_points", mm["y_points"], mm["y_sog"])
        mm = mm[mm["actual"].notna()].copy()
        mm["date_et"] = pd.to_datetime(mm["comm"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        mm["season_label"] = mm["date_et"].map(season_from_date)
        mm = mm[mm["season_label"].isin(["2023-24", "2024-25", "2025-26"])]
        mm = mm[~mmdd_bad(mm["date_et"])]
        yes = mm.copy()
        yes["side"] = "YES"; yes["ask"] = yes["ask_o"]; yes["fair"] = yes["fair_o"]
        yes["hit"] = (yes["actual"] > yes["line"]).astype(int)
        no = mm.copy()
        no["side"] = "NO"; no["ask"] = no["ask_u"]; no["fair"] = 1.0 - no["fair_o"]
        no["hit"] = (no["actual"] < no["line"]).astype(int)
        pn = pd.concat([yes, no], ignore_index=True)
        pn["sport"] = "NHL"; pn["date"] = pn["date_et"]
        pn["price_source"] = "odds_hist_consensus"
        out_parts.append(pn[["sport", "season_label", "date", "gid", "pid", "side", "line",
                             "ask", "fair", "hit", "price_source"]])
        audit["nhl_legs"] = int(len(pn))
    finally:
        con.close()
    panel = pd.concat(out_parts, ignore_index=True)
    audit["total_legs"] = int(len(panel))
    for sp in ["NBA", "NHL"]:
        s = panel[panel["sport"] == sp]
        audit[f"{sp}_band80_96"] = {sd: int(s[(s.side == sd) & s.ask.between(0.80, 0.96)].shape[0]) for sd in ["YES", "NO"]}
        audit[f"{sp}_band90_96"] = {sd: int(s[(s.side == sd) & s.ask.between(0.90, 0.96)].shape[0]) for sd in ["YES", "NO"]}
    log(f"  odds_hist consensus panel rows={len(panel)}")
    return panel, audit


# =====================================================================
# Competing-risks hazard models
# =====================================================================
NBA_OT_FEATS = ["abs_spread", "total", "pace"]
NBA_PULL_FEATS = ["abs_spread", "coach_pull", "min_mean"]
NHL_OT_FEATS = ["fav_mag", "total", "pace"]
NHL_PULL_FEATS = ["fav_mag", "coach_pull", "toi_prior"]


def fit_fold_hazards(nba_games, nba_pg, nhl_games, nhl_pg):
    out = {}
    for fold in FOLDS:
        fn = fold["name"]
        tr = fold["train"]
        log(f"fitting hazard models {fn} train={tr}...")
        nba_g = nba_games.copy()
        nhl_g = nhl_games.copy()
        m_bot = StdLogit(NBA_OT_FEATS).fit(nba_g[nba_g.season_label.isin(tr)], "ot")
        nba_g["p_ot"] = m_bot.predict(nba_g)
        m_bpu = StdLogit(NBA_PULL_FEATS).fit(
            nba_pg[nba_pg.season_label.isin(tr) & nba_pg.min_mean.notna()], "pull")
        nba_p = nba_pg.copy()
        nba_p["p_pull"] = m_bpu.predict(nba_p)
        nba_pull_game = nba_p.groupby("gid")["p_pull"].max()
        nba_pull_game_tr = nba_p[nba_p.season_label.isin(tr)].groupby("gid")["p_pull"].max()
        q90_ot_nba = float(np.quantile(nba_g[nba_g.season_label.isin(tr)]["p_ot"], 0.90))
        q90_pull_nba = float(np.quantile(nba_pull_game_tr, 0.90))

        m_not = StdLogit(NHL_OT_FEATS).fit(nhl_g[nhl_g.season_label.isin(tr)], "ot_flag")
        nhl_g["p_ot"] = m_not.predict(nhl_g)
        m_npu = StdLogit(NHL_PULL_FEATS).fit(
            nhl_pg[nhl_pg.season_label.isin(tr) & nhl_pg.toi_prior.notna()], "pull")
        nhl_p = nhl_pg.copy()
        nhl_p["p_pull"] = m_npu.predict(nhl_p)
        nhl_pull_game = nhl_p.groupby("gid")["p_pull"].max()
        nhl_pull_game_tr = nhl_p[nhl_p.season_label.isin(tr)].groupby("gid")["p_pull"].max()
        q90_ot_nhl = float(np.quantile(nhl_g[nhl_g.season_label.isin(tr)]["p_ot"], 0.90))
        q90_pull_nhl = float(np.quantile(nhl_pull_game_tr, 0.90))
        out[fn] = {
            "models": {"nba_ot": m_bot, "nba_pull": m_bpu, "nhl_ot": m_not, "nhl_pull": m_npu},
            "nba_g": nba_g, "nba_p": nba_p, "nba_pull_game": nba_pull_game,
            "nhl_g": nhl_g, "nhl_p": nhl_p, "nhl_pull_game": nhl_pull_game,
            "q90_ot": {"NBA": q90_ot_nba, "NHL": q90_ot_nhl},
            "q90_pull": {"NBA": q90_pull_nba, "NHL": q90_pull_nhl},
            "coefs": {
                "nba_ot": {"coef": m_bot.coef_, "intercept": m_bot.intercept_},
                "nba_pull": {"coef": m_bpu.coef_, "intercept": m_bpu.intercept_},
                "nhl_ot": {"coef": m_not.coef_, "intercept": m_not.intercept_},
                "nhl_pull": {"coef": m_npu.coef_, "intercept": m_npu.intercept_},
            },
        }
        log(f"  {fn} q90 OT NBA={q90_ot_nba:.3f} NHL={q90_ot_nhl:.3f}; "
            f"q90 pull NBA={q90_pull_nba:.3f} NHL={q90_pull_nhl:.3f}")
    return out


def attach_hazards(panel, sport, fh):
    df = panel.copy()
    if sport == "NBA":
        g = fh["nba_g"][["gid", "p_ot"]]
        p = fh["nba_p"][["gid", "pid", "p_pull"]]
        df = df.merge(g, on="gid", how="left")
        df = df.merge(p, on=["gid", "pid"], how="left")
        df["p_pull_game"] = df["gid"].map(fh["nba_pull_game"])
    else:
        g = fh["nhl_g"][["gid", "p_ot"]]
        p = fh["nhl_p"][["gid", "pid", "p_pull"]]
        df = df.merge(g, on="gid", how="left")
        df = df.merge(p, on=["gid", "pid"], how="left")
        df["p_pull_game"] = df["gid"].map(fh["nhl_pull_game"])
    df["p_pull_game"] = df["p_pull_game"].fillna(df["p_pull"]).fillna(0.05)
    df["p_ot"] = df["p_ot"].fillna(0.05)
    df["p_pull"] = df["p_pull"].fillna(df["p_pull_game"])
    return df


def add_test(rows, family, test_id, fold, group, model, metric, cluster, n, est, ci, p, extra=None):
    r = {"family": family, "test_id": test_id, "fold": fold, "group": group,
         "model": model, "metric": metric, "cluster": cluster, "n": int(n),
         "estimate": float(est) if est is not None and np.isfinite(est) else None,
         "ci95": ci, "p": float(p) if p is not None and np.isfinite(p) else None,
         "draws": B_BOOT}
    if extra:
        r.update(extra)
    rows.append(r)


def run_hist_fold_eval(panel, panel_name, sport, fold_name, test_seasons,
                       q90_ot, q90_pull, out_metrics, out_tests):
    """Evaluate one historical panel/fold/sport (panel must already have hazards)."""
    df = panel.copy()
    df["logit_fair"] = logit(df["fair"])
    df["logit_pot"] = logit(df["p_ot"])
    df["logit_ppull"] = logit(df["p_pull_game"])
    test_base = df[df["season_label"].isin(test_seasons)].copy()
    train_base = df[df["season_label"].isin([s for f in FOLDS if f["name"] == fold_name for s in f["train"]])].copy()
    cells = {}
    for side in ["YES", "NO"]:
        tr = train_base[(train_base["side"] == side) & train_base["ask"].between(0.20, 0.96) & train_base["hit"].isin([0, 1])]
        cal_model = None
        if len(tr) >= 100 and tr["hit"].nunique() == 2:
            cal_model = StdLogit(["logit_fair", "logit_pot", "logit_ppull"], C=1.0).fit(tr, "hit")
        te_side = test_base[test_base["side"] == side].copy()
        if cal_model is not None:
            te_side["p_cal"] = cal_model.predict(te_side)
        else:
            te_side["p_cal"] = np.nan
        for bname, (lo, hi) in BANDS.items():
            sub = te_side[te_side["ask"].between(lo, hi)].copy()
            cid = f"{sport}|{side}|{bname}"
            if len(sub) < MIN_SEL:
                cells[cid] = {"n": int(len(sub)), "status": "insufficient_n"}
                continue
            y = sub["hit"].to_numpy(int)
            bust = 1.0 - y.astype(float)
            ask = sub["ask"].to_numpy(float)
            fair = sub["fair"].to_numpy(float)
            pc = sub["p_cal"].to_numpy(float)
            has_pc = np.isfinite(pc).all()
            q_ot = q90_ot[sport]
            q_pull = q90_pull[sport]
            if side == "NO":
                top = sub["p_ot"].to_numpy(float) >= q_ot
                hazard_col = "p_ot"
            else:
                top = sub["p_pull_game"].to_numpy(float) >= q_pull
                hazard_col = "p_pull_game"
            kept = ~top
            cm = {
                "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["date"].nunique()),
                "mean_ask": float(ask.mean()), "mean_fair_b1": float(fair.mean()),
                "mean_p_ot": float(sub["p_ot"].mean()),
                "mean_p_pull_game": float(sub["p_pull_game"].mean()),
                "mean_p_pull_leg": float(sub["p_pull"].mean()),
                "realized_hit": float(y.mean()), "bust_rate": float(bust.mean()),
                "realized_minus_ask": float(y.mean() - ask.mean()),
                "hazard_col": hazard_col, "q90_threshold": float(q_ot if side == "NO" else q_pull),
                "top_decile_share": float(top.mean()), "kept_share": float(kept.mean()),
                "bust_top_decile": float(bust[top].mean()) if top.any() else None,
                "bust_rest": float(bust[~top].mean()) if (~top).any() else None,
                "mean_p_cal": float(np.nanmean(pc)) if has_pc else None,
                "calibrated": bool(has_pc),
            }
            if has_pc:
                cm["p_cal_brier"] = float(losses(pc, y)[0].mean())
                cm["b1_brier"] = float(losses(fair, y)[0].mean())
                cm["p_cal_logloss"] = float(losses(pc, y)[1].mean())
                cm["b1_logloss"] = float(losses(fair, y)[1].mean())
            # elevation top vs rest
            for ctype, ckey in [("game", "gid"), ("date", "date")]:
                codes, k = cluster_codes(sub[ckey].to_numpy())
                idx = boot_idx(k, dseed("ELEV", panel_name, fold_name, cid, ctype))
                obs, ci, pv = boot_top_vs_rest(bust, top, codes, k, idx)
                cm[f"elevation_bust_{ctype}_ci"] = ci
                add_test(out_tests, f"hist_elevation_{panel_name}",
                         f"{panel_name}|{fold_name}|{cid}|elevation|{ctype}", fold_name, cid,
                         "hazard_top_decile", "bust_top_minus_rest", ctype, len(sub), obs, ci, pv)
                idx2 = boot_idx(k, dseed("BUST", panel_name, fold_name, cid, ctype))
                obs2, ci2, pv2 = boot_bust_reduction(y.astype(float), kept, codes, k, idx2)
                cm[f"bust_reduction_{ctype}_ci"] = ci2
                add_test(out_tests, f"hist_bust_{panel_name}",
                         f"{panel_name}|{fold_name}|{cid}|bust_reduction|{ctype}", fold_name, cid,
                         "hazard_filter", "bust_all_minus_kept", ctype, len(sub), obs2, ci2, pv2,
                         extra={"n_kept": int(kept.sum()), "coverage": float(kept.mean())})
            # OOS score vs B1
            if has_pc:
                b1b, b1ll = losses(fair, y)
                pcb, pcll = losses(pc, y)
                for metric, diff in [("brier", b1b - pcb), ("log_loss", b1ll - pcll)]:
                    for ctype, ckey in [("game", "gid"), ("date", "date")]:
                        codes, k = cluster_codes(sub[ckey].to_numpy())
                        idx = boot_idx(k, dseed("SCORE", panel_name, fold_name, cid, metric, ctype))
                        est, ci, pv = boot_mean_diff(diff, codes, k, idx)
                        cm[f"d{metric}_{ctype}_ci"] = ci
                        add_test(out_tests, f"hist_score_{panel_name}",
                                 f"{panel_name}|{fold_name}|{cid}|{metric}|{ctype}", fold_name, cid,
                                 "H_ot_pull_logit", f"d{metric}_vs_B1", ctype, len(sub), est, ci, pv)
            cells[cid] = cm
    out_metrics.update(cells)
    return out_metrics


# =====================================================================
# F3 Dec-2026 real Kalshi legs + game-script features
# =====================================================================
PROP_COLS = ["snapshot_ts_utc", "sport", "series", "ticker", "line", "game_key",
             "game_start_utc", "minutes_to_tip", "pregame", "side", "bid", "ask",
             "ask_valid", "no_bid", "no_ask", "yes_bid", "yes_ask", "player", "team"]
GAME_COLS = ["snapshot_ts_utc", "series", "game_key", "ticker", "line",
             "game_start_utc", "pregame", "ask_valid", "side", "yes_bid", "yes_ask",
             "no_bid", "no_ask", "yes_sub_title", "minutes_to_tip"]


def load_f3_legs_and_game():
    log("loading Dec-2026 F3 real Kalshi props + game lines from quote_time_log...")
    files = sorted(glob.glob(SNAP_GLOB))
    audit = {"snapshot_files": len(files)}
    # ---- prop legs ----
    parts = []
    for f in files:
        d = pd.read_parquet(f, columns=PROP_COLS)
        d = d[d["series"].isin(list(PROP_SERIES.keys()))]
        if len(d):
            parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    audit["prop_rows_raw"] = int(len(d))
    d = d[(d["ask_valid"] == True) & (d["pregame"] == True)].copy()
    for c in ["bid", "ask", "no_bid", "no_ask", "yes_bid", "yes_ask", "line", "minutes_to_tip"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["spread"] = d["ask"] - d["bid"]
    d["yes_spread"] = d["yes_ask"] - d["yes_bid"]
    d = d[(d["spread"] >= 0) & (d["spread"] <= SPREAD_MAX)
          & (d["yes_spread"] >= 0) & (d["yes_spread"] <= SPREAD_MAX)
          & np.isfinite(d["ask"]) & (d["ask"] > 0) & (d["ask"] < 1)
          & (d["bid"] > 0) & np.isfinite(d["line"])].copy()
    audit["prop_rows_spread05"] = int(len(d))
    d["ts"] = pd.to_datetime(d["snapshot_ts_utc"], utc=True)
    d = d.sort_values("ts").groupby(["ticker", "side"], as_index=False).tail(1).copy()
    audit["unique_ticker_side"] = int(len(d))
    audit["unique_tickers"] = int(d["ticker"].nunique())
    res_map = {}
    with open(RESULTS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                res_map[r.get("ticker")] = r
            except Exception:
                pass
    audit["results_rows"] = int(len(res_map))
    d["result"] = d["ticker"].map(lambda t: (res_map.get(t) or {}).get("result"))
    audit["result_counts"] = d["result"].value_counts(dropna=False).to_dict()
    d = d[d["result"].isin(["yes", "no"])].copy()  # DNP scalar settlements excluded
    d["hit"] = np.where(d["side"] == "yes", d["result"] == "yes", d["result"] == "no").astype(int)
    d["side"] = d["side"].str.upper()
    d["sport"] = d["series"].map(lambda s: PROP_SERIES[s][0])
    d["market"] = d["series"].map(lambda s: PROP_SERIES[s][1])
    d["gid"] = d["game_key"].astype(str)
    d["ts_utc"] = pd.to_datetime(d["game_start_utc"], utc=True)
    d["slate_date"] = d["ts_utc"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    d["date"] = d["slate_date"]
    d["player_key"] = d["player"].map(norm_name)
    # team code from ticker player segment (first 3 chars of segment 2)
    def _team_code(tk):
        try:
            return str(tk).split("-")[2][:3]
        except Exception:
            return None
    d["team_code"] = d["ticker"].map(_team_code)
    d["entry_ts"] = (d["ts"] - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds().round().astype("int64")
    # fair devigged mid for the side
    yes_mid = 0.5 * (d["yes_bid"] + d["yes_ask"])
    no_mid = 0.5 * (d["no_bid"] + d["no_ask"])
    fair_yes = np.clip(yes_mid / np.maximum(yes_mid + no_mid, 1e-9), 1e-4, 1.0 - 1e-4)
    d["fair"] = np.where(d["side"] == "YES", fair_yes, 1.0 - fair_yes)
    audit["settled_legs"] = int(len(d))
    audit["settled_dates"] = int(d["slate_date"].nunique())
    audit["settled_gids"] = int(d["gid"].nunique())
    audit["dates_min"] = str(d["slate_date"].min())
    audit["dates_max"] = str(d["slate_date"].max())
    audit["by_series_side"] = d.groupby(["series", "side"]).size().to_dict()
    for side in ["YES", "NO"]:
        audit[f"band80_96_{side}"] = int(d[(d.side == side) & d.ask.between(0.80, 0.96)].shape[0])
        audit[f"band90_96_{side}"] = int(d[(d.side == side) & d.ask.between(0.90, 0.96)].shape[0])

    # ---- game-line snapshot features ----
    gparts = []
    for f in files:
        x = pd.read_parquet(f, columns=GAME_COLS)
        x = x[x["series"].isin(GAME_SERIES)]
        if len(x):
            gparts.append(x)
    gd = pd.concat(gparts, ignore_index=True)
    audit["game_rows_raw"] = int(len(gd))
    gd = gd[(gd["side"] == "yes") & (gd["pregame"] == True) & (gd["ask_valid"] == True)].copy()
    for c in ["line", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip"]:
        gd[c] = pd.to_numeric(gd[c], errors="coerce")
    gd["ts"] = pd.to_datetime(gd["snapshot_ts_utc"], utc=True)
    gd = gd.sort_values("ts").groupby("ticker", as_index=False).tail(1).copy()
    gd["ymid"] = 0.5 * (gd["yes_bid"] + gd["yes_ask"])
    gd["nmid"] = 0.5 * (gd["no_bid"] + gd["no_ask"])
    # code -> base team code maps
    code_maps = {"NBA": {}, "NHL": {}}
    for ser, nm_map, sp in [("KXNBAGAME", NBA_NAME_TO_CODE, "NBA"), ("KXNHLGAME", NHL_NAME_TO_CODE, "NHL")]:
        s = gd[gd["series"] == ser].copy()
        s["code"] = s["ticker"].str.split("-").str[-1]
        for r in s[["code", "yes_sub_title"]].drop_duplicates().itertuples(index=False):
            if r.yes_sub_title in nm_map:
                code_maps[sp][str(r.code)] = nm_map[r.yes_sub_title]
    # spread/total = rung closest to 0.5
    game_feats = pd.DataFrame(index=pd.Index([], name="game_key"))
    for ser, col in [("KXNBASPREAD", "abs_spread"), ("KXNHLSPREAD", "spread_nhl"),
                     ("KXNBATOTAL", "total"), ("KXNHLTOTAL", "total")]:
        s = gd[gd["series"] == ser].copy()
        if len(s) == 0:
            continue
        s["gap"] = (s["ymid"] - 0.5).abs()
        idx = s.groupby("game_key")["gap"].idxmin()
        gg = s.loc[idx, ["game_key", "line"]].set_index("game_key").rename(columns={"line": col})
        if col == "total" and "total" in game_feats.columns:
            gg = gg.rename(columns={"total": "total_nhl"}) if ser == "KXNHLTOTAL" else gg
        game_feats = game_feats.join(gg, how="outer")
    # combine totals by sport
    game_feats["total_all"] = game_feats[[c for c in ["total", "total_nhl"] if c in game_feats.columns]].bfill(axis=1).iloc[:, 0]
    # NHL fav_mag from moneyline
    s = gd[gd["series"] == "KXNHLGAME"].copy()
    if len(s):
        s["p_yes"] = s["ymid"] / np.maximum(s["ymid"] + s["nmid"], 1e-9)
        s["dev"] = (s["p_yes"] - 0.5).abs()
        fm = s.groupby("game_key")["dev"].max().rename("fav_mag")
        game_feats = game_feats.join(fm, how="outer")
    game_feats = game_feats.reset_index()
    # away/home base codes from game_key suffix (last 6 chars = away3+home3)
    def _parts(gk):
        try:
            suf = str(gk).split("|")[-1]
            return suf[-6:-3], suf[-3:]
        except Exception:
            return None, None
    away_home = game_feats["game_key"].map(_parts)
    game_feats["away_code"] = [a for a, b in away_home]
    game_feats["home_code"] = [b for a, b in away_home]
    audit["game_feature_games"] = int(len(game_feats))
    audit["game_feature_merge"] = float(d["gid"].isin(set(game_feats["game_key"])).mean())
    log(f"  F3 settled legs={len(d)} dates={audit['settled_dates']} gids={audit['settled_gids']} "
        f"game_feat_match={audit['game_feature_merge']:.3f}")
    return d, game_feats, code_maps, audit


def build_f3_prior_maps(nba_games, nba_pg, team_df, nhl_games, nhl_pg, nhl_team_pull_f3):
    """Last-2025-26 causal prior maps for F3 zero-refit features."""
    log("building 2025-26 prior maps for F3...")
    # NBA team prior pace from tail hazard (2025-26 last by team)
    th = pd.read_parquet(NBA_TH, columns=["gid", "team", "slate_date", "season", "th_nba_team_pace_prior15"])
    th = th[th["season"] == 2025].copy()
    th = th.sort_values(["team", "slate_date", "gid"]).drop_duplicates("team", keep="last")
    nba_team_pace = th.set_index("team")["th_nba_team_pace_prior15"].to_dict()
    # NBA team prior coach pull from team_games 2025-26 last by team
    tg = team_df[team_df["season_label"] == "2025-26"].copy()
    tg = tg.sort_values(["team", "date", "gid"]).drop_duplicates("team", keep="last")
    nba_team_pull = tg.set_index("team")["t_pull_when_leading"].to_dict()
    # NBA player prior min_mean from fs_nba_base 2025-26 last by normalized name
    p = nba_pg[nba_pg["season_label"] == "2025-26"].copy()
    p = p.sort_values(["date_et", "gid"]).drop_duplicates("pkey", keep="last")
    nba_player_min = p.set_index("pkey")["min_mean"].to_dict()
    # NHL team prior pace from fs_nhl_dataset 2025-26 last team-game
    ncols = ["gid", "team", "date", "season", "team_sog_f10", "team_sog_a10"]
    nraw = pd.read_parquet(NHL_DATA, columns=ncols)
    nraw = nraw[nraw["season"] == "2025-26"].drop_duplicates(["gid", "team"]).copy()
    nraw["pace_team"] = (nraw["team_sog_f10"] + nraw["team_sog_a10"]) / 2.0
    nraw = nraw.sort_values(["team", "date", "gid"]).drop_duplicates("team", keep="last")
    nhl_team_pace = nraw.set_index("team")["pace_team"].to_dict()
    # NHL player prior TOI from contracts 2025-26 + fs_nhl_dataset last per pid
    c = pd.read_parquet(NHL_CONTRACTS, columns=["player", "pid", "season"])
    c = c[c["season"] == "2025-26"].copy()
    c["pkey"] = c["player"].map(norm_name)
    name_pid = c.drop_duplicates("pkey").set_index("pkey")["pid"].astype(str).to_dict()
    npg = nhl_pg[nhl_pg["season_label"] == "2025-26"].copy()
    npg = npg.sort_values(["game_date", "gid"]).drop_duplicates("pid", keep="last")
    pid_toi = npg.set_index("pid")["toi_prior"].to_dict()
    nhl_player_toi = {k: pid_toi[v] for k, v in name_pid.items() if v in pid_toi}
    med_nba_pace = float(np.nanmean(list(nba_team_pace.values()))) if nba_team_pace else float(nba_games["pace"].mean())
    med_nba_pull = float(np.nanmean(list(nba_team_pull.values()))) if nba_team_pull else float(nba_pg["coach_pull"].mean())
    med_nba_min = float(np.nanmedian(list(nba_player_min.values()))) if nba_player_min else float(nba_pg["min_mean"].median())
    med_nhl_pace = float(np.nanmean(list(nhl_team_pace.values()))) if nhl_team_pace else float(nhl_games["pace"].mean())
    med_nhl_pull = float(np.nanmean(list(nhl_team_pull_f3.values()))) if nhl_team_pull_f3 else float(nhl_pg["coach_pull"].mean())
    med_nhl_toi = float(np.nanmedian(list(nhl_player_toi.values()))) if nhl_player_toi else float(nhl_pg["toi_prior"].median())
    return {
        "nba_team_pace": nba_team_pace, "nba_team_pull": nba_team_pull,
        "nba_player_min": nba_player_min, "nhl_team_pace": nhl_team_pace,
        "nhl_team_pull": nhl_team_pull_f3, "nhl_player_toi": nhl_player_toi,
        "falls": {"nba_pace": med_nba_pace, "nba_pull": med_nba_pull, "nba_min": med_nba_min,
                  "nhl_pace": med_nhl_pace, "nhl_pull": med_nhl_pull, "nhl_toi": med_nhl_toi},
    }


def fit_full_hazards(nba_games, nba_pg, nhl_games, nhl_pg):
    log("fitting full-history (2023-26) zero-refit hazard models for F3...")
    nba_g = nba_games.copy(); nhl_g = nhl_games.copy()
    m_bot = StdLogit(NBA_OT_FEATS).fit(nba_g, "ot")
    nba_g["p_ot"] = m_bot.predict(nba_g)
    m_bpu = StdLogit(NBA_PULL_FEATS).fit(nba_pg[nba_pg.min_mean.notna()], "pull")
    nba_p = nba_pg.copy(); nba_p["p_pull"] = m_bpu.predict(nba_p)
    nba_pull_game = nba_p.groupby("gid")["p_pull"].max()
    m_not = StdLogit(NHL_OT_FEATS).fit(nhl_g, "ot_flag")
    nhl_g["p_ot"] = m_not.predict(nhl_g)
    m_npu = StdLogit(NHL_PULL_FEATS).fit(nhl_pg[nhl_pg.toi_prior.notna()], "pull")
    nhl_p = nhl_pg.copy(); nhl_p["p_pull"] = m_npu.predict(nhl_p)
    nhl_pull_game = nhl_p.groupby("gid")["p_pull"].max()
    return {
        "models": {"nba_ot": m_bot, "nba_pull": m_bpu, "nhl_ot": m_not, "nhl_pull": m_npu},
        "nba_g": nba_g, "nba_p": nba_p, "nba_pull_game": nba_pull_game,
        "nhl_g": nhl_g, "nhl_p": nhl_p, "nhl_pull_game": nhl_pull_game,
        "q90_ot": {"NBA": float(np.quantile(nba_g["p_ot"], 0.90)),
                   "NHL": float(np.quantile(nhl_g["p_ot"], 0.90))},
        "q90_pull": {"NBA": float(np.quantile(nba_pull_game, 0.90)),
                     "NHL": float(np.quantile(nhl_pull_game, 0.90))},
        "coefs": {
            "nba_ot": {"coef": m_bot.coef_, "intercept": m_bot.intercept_},
            "nba_pull": {"coef": m_bpu.coef_, "intercept": m_bpu.intercept_},
            "nhl_ot": {"coef": m_not.coef_, "intercept": m_not.intercept_},
            "nhl_pull": {"coef": m_npu.coef_, "intercept": m_npu.intercept_},
        },
    }


def attach_full_training_hazards(panel, sport, full_h):
    df = panel.copy()
    if sport == "NBA":
        df = df.merge(full_h["nba_g"][["gid", "p_ot"]], on="gid", how="left")
        df = df.merge(full_h["nba_p"][["gid", "pid", "p_pull"]], on=["gid", "pid"], how="left")
        df["p_pull_game"] = df["gid"].map(full_h["nba_pull_game"])
    else:
        df = df.merge(full_h["nhl_g"][["gid", "p_ot"]], on="gid", how="left")
        df = df.merge(full_h["nhl_p"][["gid", "pid", "p_pull"]], on=["gid", "pid"], how="left")
        df["p_pull_game"] = df["gid"].map(full_h["nhl_pull_game"])
    df["p_ot"] = df["p_ot"].fillna(0.05)
    df["p_pull_game"] = df["p_pull_game"].fillna(0.05)
    df["p_pull"] = df["p_pull"].fillna(df["p_pull_game"])
    return df


def attach_and_eval_f3(f3, game_feats, code_maps, full_h, full_maps, prior_maps,
                       nba_syn, nhl_rv, out_metrics, out_tests):
    log("attaching F3 game-script / hazard / calibrated features...")
    df = f3.copy()
    gf = game_feats.copy()
    gf["total_feat"] = gf["total_all"] if "total_all" in gf.columns else np.nan
    df = df.merge(gf, left_on="gid", right_on="game_key", how="left")

    falls = prior_maps["falls"]
    nba_spread_mean = float(full_h["nba_g"]["abs_spread"].mean())
    nba_total_mean = float(full_h["nba_g"]["total"].mean())
    nhl_fav_mean = float(full_h["nhl_g"]["fav_mag"].mean())
    nhl_total_mean = float(full_h["nhl_g"]["total"].mean())

    df["team_base"] = [code_maps.get(sp, {}).get(str(tc)) for sp, tc in zip(df["sport"], df["team_code"])]
    # team pace from away/home codes
    def _PaceMaps(row):
        sp = row["sport"]
        gc = code_maps.get(sp, {})
        tm = prior_maps["nba_team_pace"] if sp == "NBA" else prior_maps["nhl_team_pace"]
        fall = falls["nba_pace"] if sp == "NBA" else falls["nhl_pace"]
        vals = []
        for cc in [row.get("away_code"), row.get("home_code")]:
            base = gc.get(str(cc))
            if base is not None and base in tm and np.isfinite(tm[base]):
                vals.append(tm[base])
        return float(np.mean(vals)) if vals else float(fall)
    df["pace_feat"] = df.apply(_PaceMaps, axis=1)
    df["abs_spread_feat"] = np.where(df["sport"] == "NBA",
                                     df["abs_spread"].fillna(nba_spread_mean), np.nan)
    df["fav_mag_feat"] = np.where(df["sport"] == "NHL",
                                   df["fav_mag"].fillna(nhl_fav_mean), np.nan)
    df["total_feat"] = np.where(df["sport"] == "NBA",
                                df["total_feat"].fillna(nba_total_mean),
                                df["total_feat"].fillna(nhl_total_mean))

    # ---- game-level OT prediction ----
    g = df.drop_duplicates("gid")[["sport", "gid", "abs_spread_feat", "fav_mag_feat",
                                     "total_feat", "pace_feat"]].copy()
    g["abs_spread"] = g["abs_spread_feat"]
    g["total"] = g["total_feat"]
    g["pace"] = g["pace_feat"]
    g["fav_mag"] = g["fav_mag_feat"]
    g["p_ot"] = np.nan
    for sp, mkey in [("NBA", "nba_ot"), ("NHL", "nhl_ot")]:
        m = g["sport"] == sp
        if m.any():
            g.loc[m, "p_ot"] = full_h["models"][mkey].predict(g[m])
    df = df.drop(columns=["p_ot"], errors="ignore").merge(g[["gid", "p_ot"]], on="gid", how="left")

    # ---- player-level pull prediction ----
    # NBA: player prior min_mean by normalized name; coach pull by team
    nba_min = prior_maps["nba_player_min"]
    nhl_toi = prior_maps["nhl_player_toi"]
    df["min_mean"] = [nba_min.get(pk, falls["nba_min"]) if sp == "NBA" else np.nan
                      for sp, pk in zip(df["sport"], df["player_key"])]
    df["toi_prior"] = [nhl_toi.get(pk, falls["nhl_toi"]) if sp == "NHL" else np.nan
                       for sp, pk in zip(df["sport"], df["player_key"])]
    df["coach_pull"] = np.where(
        df["sport"] == "NBA",
        df["team_base"].map(lambda t: prior_maps["nba_team_pull"].get(t, falls["nba_pull"])),
        df["team_base"].map(lambda t: prior_maps["nhl_team_pull"].get(t, falls["nhl_pull"])))
    df["p_pull"] = np.nan
    for sp, mkey in [("NBA", "nba_pull"), ("NHL", "nhl_pull")]:
        m = df["sport"] == sp
        if m.any():
            df.loc[m, "p_pull"] = full_h["models"][mkey].predict(df[m])
    df["p_pull"] = df["p_pull"].fillna(0.05)
    df["p_pull_game"] = df.groupby("gid")["p_pull"].transform("max")

    # ---- p_cal: full-history market-anchored logistic per sport/side ----
    tr_syn = attach_full_training_hazards(nba_syn, "NBA", full_h)
    tr_nhl = attach_full_training_hazards(nhl_rv, "NHL", full_h)
    for sp_panel, sp in [(tr_syn, "NBA"), (tr_nhl, "NHL")]:
        sp_panel["logit_fair"] = logit(sp_panel["fair"])
        sp_panel["logit_pot"] = logit(sp_panel["p_ot"])
        sp_panel["logit_ppull"] = logit(sp_panel["p_pull_game"])
    df["logit_fair"] = logit(df["fair"])
    df["logit_pot"] = logit(df["p_ot"])
    df["logit_ppull"] = logit(df["p_pull_game"])
    df["p_cal"] = np.nan
    pcal_models = {}
    for sp, tr_panel in [("NBA", tr_syn), ("NHL", tr_nhl)]:
        for side in ["YES", "NO"]:
            tr = tr_panel[(tr_panel["side"] == side) & tr_panel["ask"].between(0.20, 0.96)
                          & tr_panel["hit"].isin([0, 1])]
            cal = None
            if len(tr) >= 100 and tr["hit"].nunique() == 2:
                cal = StdLogit(["logit_fair", "logit_pot", "logit_ppull"], C=1.0).fit(tr, "hit")
            pcal_models[f"{sp}|{side}"] = {
                "n_train": int(len(tr)),
                "fit": cal is not None,
                "coef": cal.coef_ if cal is not None else None,
            }
            if cal is not None:
                m = (df["sport"] == sp) & (df["side"] == side)
                if m.any():
                    df.loc[m, "p_cal"] = cal.predict(df[m])
    df["p_cal"] = df["p_cal"].fillna(df["fair"])
    calibrated_mask = df["p_cal"].notna()

    # ---- veto flags / thresholds ----
    q_ot = full_h["q90_ot"]; q_pull = full_h["q90_pull"]
    df["top_decile"] = np.where(
        df["side"] == "NO",
        df["p_ot"] >= df["sport"].map(q_ot),
        df["p_pull_game"] >= df["sport"].map(q_pull))
    df["kept"] = ~df["top_decile"]

    cells = {}
    # sensitivity bands summary
    sens = {}
    for sname, (lo, hi) in SENS_BANDS.items():
        for sp in ["NBA", "NHL"]:
            for side in ["YES", "NO"]:
                s = df[(df.sport == sp) & (df.side == side) & (df.ask >= lo) & (df.ask < hi)]
                if len(s) >= MIN_SEL:
                    sens[f"{sp}|{side}|{sname}"] = {
                        "n": int(len(s)), "dates": int(s.slate_date.nunique()),
                        "mean_ask": float(s.ask.mean()), "realized_hit": float(s.hit.mean()),
                        "bust_rate": float(1.0 - s.hit.mean()),
                    }
    for sp in ["NBA", "NHL"]:
        for side in ["YES", "NO"]:
            for bname, (lo, hi) in BANDS.items():
                sub = df[(df.sport == sp) & (df.side == side) & (df.ask.between(lo, hi))].copy()
                cid = f"{sp}|{side}|{bname}"
                if len(sub) < MIN_SEL:
                    cells[cid] = {"n": int(len(sub)), "status": "insufficient_n"}
                    continue
                y = sub["hit"].to_numpy(int)
                bust = 1.0 - y.astype(float)
                ask = sub["ask"].to_numpy(float)
                fair = sub["fair"].to_numpy(float)
                pc = sub["p_cal"].to_numpy(float)
                top = sub["top_decile"].to_numpy(bool)
                kept = ~top
                fee = ceil_fee(ask, FEE_TAKER)
                prof = y.astype(float) - ask - fee
                cm = {
                    "n": int(len(sub)), "n_games": int(sub["gid"].nunique()),
                    "n_dates": int(sub["slate_date"].nunique()),
                    "mean_ask": float(ask.mean()), "mean_fair_b1": float(fair.mean()),
                    "mean_p_cal": float(pc.mean()),
                    "realized_hit": float(y.mean()), "bust_rate": float(bust.mean()),
                    "realized_minus_ask": float(y.mean() - ask.mean()),
                    "top_decile_share": float(top.mean()), "kept_share": float(kept.mean()),
                    "bust_top_decile": float(bust[top].mean()) if top.any() else None,
                    "bust_rest": float(bust[~top].mean()) if (~top).any() else None,
                    "brier_b1": float(losses(fair, y)[0].mean()),
                    "brier_p_cal": float(losses(pc, y)[0].mean()),
                    "logloss_b1": float(losses(fair, y)[1].mean()),
                    "logloss_p_cal": float(losses(pc, y)[1].mean()),
                    "taker_roi_all": float(prof.sum() / max(ask.sum(), 1e-12)),
                }
                if kept.any():
                    cm["taker_roi_kept"] = float(prof[kept].sum() / max(ask[kept].sum(), 1e-12))
                    cm["n_kept"] = int(kept.sum())
                else:
                    cm["taker_roi_kept"] = None
                # tests
                for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                    codes, k = cluster_codes(sub[ckey].to_numpy())
                    idx = boot_idx(k, dseed("F3ELEV", cid, ctype))
                    obs, ci, pv = boot_top_vs_rest(bust, top, codes, k, idx)
                    cm[f"elevation_bust_{ctype}_ci"] = ci
                    add_test(out_tests, "f3_elevation", f"F3|{cid}|elevation|{ctype}", "F3", cid,
                             "hazard_top_decile", "bust_top_minus_rest", ctype, len(sub), obs, ci, pv)
                    idx2 = boot_idx(k, dseed("F3BUST", cid, ctype))
                    obs2, ci2, pv2 = boot_bust_reduction(y.astype(float), kept, codes, k, idx2)
                    cm[f"bust_reduction_{ctype}_ci"] = ci2
                    add_test(out_tests, "f3_bust", f"F3|{cid}|bust_reduction|{ctype}", "F3", cid,
                             "hazard_filter", "bust_all_minus_kept", ctype, len(sub), obs2, ci2, pv2,
                             extra={"n_kept": int(kept.sum()), "coverage": float(kept.mean())})
                    b1b, b1ll = losses(fair, y); pcb, pcll = losses(pc, y)
                    for metric, diff in [("brier", b1b - pcb), ("log_loss", b1ll - pcll)]:
                        idx3 = boot_idx(k, dseed("F3SCORE", cid, metric, ctype))
                        est, ci3, pv3 = boot_mean_diff(diff, codes, k, idx3)
                        cm[f"d{metric}_{ctype}_ci"] = ci3
                        add_test(out_tests, "f3_score", f"F3|{cid}|{metric}|{ctype}", "F3", cid,
                                 "H_ot_pull_logit", f"d{metric}_vs_B1", ctype, len(sub), est, ci3, pv3)
                    # taker ROI all / kept
                    for tag, mask in [("all", np.ones(len(sub), bool)), ("kept", kept)]:
                        if mask.sum() < MIN_SEL:
                            continue
                        cc, kk = cluster_codes(sub[ckey].to_numpy()[mask])
                        idxr = boot_idx(kk, dseed("F3ROI", cid, tag, ctype))
                        ci4, pv4 = boot_ratio_ci(prof[mask], ask[mask], cc, kk, idxr)
                        est4 = float(prof[mask].sum() / max(ask[mask].sum(), 1e-12))
                        cm[f"taker_roi_{tag}_{ctype}_ci"] = ci4
                        add_test(out_tests, "f3_roi_taker", f"F3|{cid}|taker_{tag}|{ctype}", "F3", cid,
                                 "taker_exact_fee", f"roi_{tag}", ctype, int(mask.sum()), est4, ci4, pv4,
                                 extra={"n_legs": int(mask.sum())})
                cells[cid] = cm
    out_metrics.update(cells)
    out_metrics["sensitivity_bands"] = sens
    out_metrics["pcal_models"] = {k: {"n_train": v["n_train"], "fit": v["fit"]} for k, v in pcal_models.items()}
    return df, out_metrics


# =====================================================================
# Shadow-quote fill-conditional maker adverse-selection simulation
# =====================================================================
def shadow_maker_sim(f3, out_tests, out_audit):
    if not os.path.exists(SHADOW_DB):
        out_audit["shadow_error"] = "shadow_quotes.db not found"
        return pd.DataFrame(), {"available": False}
    tickers = set(f3["ticker"].astype(str))
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    try:
        metas = pd.read_sql_query(
            "SELECT tid, ticker, series, sport, tip_ts FROM meta_ticker "
            "WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNHLPTS')", con)
    finally:
        con.close()
    metas = metas[metas["ticker"].isin(tickers)].copy()
    out_audit["shadow_meta_tickers"] = int(metas["ticker"].nunique())
    if len(metas) == 0:
        return pd.DataFrame(), {"available": True, "matched_tickers": 0}
    m = f3.merge(metas[["tid", "ticker", "tip_ts"]], on="ticker", how="inner")
    out_audit["shadow_legs_matched"] = int(len(m))
    out_audit["shadow_dates"] = int(m["slate_date"].nunique())
    tids = m["tid"].astype(int).unique().tolist()
    log(f"  shadow matched tickers={out_audit['shadow_meta_tickers']} legs={len(m)} dates={out_audit['shadow_dates']}")
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    try:
        chunks = []
        step = 400
        for j in range(0, len(tids), step):
            chunk = tids[j:j + step]
            ph = ",".join("?" for _ in chunk)
            q = ("SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask FROM kalshi_quotes "
                 f"WHERE tid IN ({ph})")
            chunks.append(pd.read_sql_query(q, con, params=chunk))
        kq = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame()
    finally:
        con.close()
    out_audit["shadow_quote_rows"] = int(len(kq))
    if len(kq) == 0:
        return pd.DataFrame(), {"available": True, "matched_tickers": out_audit["shadow_meta_tickers"], "quotes": 0}
    kq = kq.sort_values(["tid", "ts"])
    kq["tid"] = kq["tid"].astype(int)
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"]:
        kq[c] = pd.to_numeric(kq[c], errors="coerce")
    kq_g = {int(tid): grp for tid, grp in kq.groupby("tid", sort=False)}
    m = m.copy()
    m["tip_ts"] = pd.to_numeric(m["tip_ts"], errors="coerce")
    m["L"] = pd.to_numeric(m["bid"], errors="coerce")
    m = m[np.isfinite(m["L"]) & (m["L"] > 0.01) & (m["L"] < 0.99)
          & np.isfinite(m["tip_ts"]) & (m["tip_ts"] > m["entry_ts"])].copy()
    recs = []
    for r in m.itertuples(index=False):
        g = kq_g.get(int(r.tid))
        if g is None:
            continue
        ts = g["ts"].to_numpy(np.int64)
        acol = "yes_ask" if r.side == "YES" else "no_ask"
        av = g[acol].to_numpy(float)
        ok = (ts > int(r.entry_ts)) & (ts <= int(r.tip_ts)) & np.isfinite(av) & (av > 0)
        if not ok.any():
            continue
        min_ask = float(np.min(av[ok]))
        L = float(r.L)
        recs.append({
            "ticker": r.ticker, "tid": int(r.tid), "gid": r.gid,
            "slate_date": r.slate_date, "sport": r.sport, "side": r.side,
            "market": r.market, "entry_ts": int(r.entry_ts), "tip_ts": int(r.tip_ts),
            "minutes_to_tip": float((r.tip_ts - r.entry_ts) / 60.0),
            "L": L, "spread": float(r.spread), "ask": float(r.ask),
            "hit": int(r.hit), "fair": float(r.fair), "p_cal": float(r.p_cal), "p_ot": float(r.p_ot),
            "p_pull_game": float(r.p_pull_game), "kept": bool(r.kept),
            "min_side_ask_pretip": min_ask,
            "fill_at_L": bool(min_ask <= L + 1e-9),
            "fill_at_L_plus_1c": bool(min_ask <= L + 0.01 + 1e-9),
        })
    if not recs:
        return pd.DataFrame(), {"available": True, "matched_tickers": out_audit["shadow_meta_tickers"],
                                "sim_rows": 0}
    sd = pd.DataFrame(recs)
    out_audit["shadow_sim_rows"] = int(len(sd))
    out_audit["shadow_sim_tickers"] = int(sd["ticker"].nunique())
    out_audit["shadow_sim_dates"] = int(sd["slate_date"].nunique())
    summary = {"available": True, "matched_tickers": out_audit["shadow_meta_tickers"],
               "sim_rows": int(len(sd)), "sim_dates": int(sd["slate_date"].nunique()),
               "e_y_given_ask_crosses_bid_pretip": {}}
    sd["bid_bucket"] = pd.cut(sd["L"], [0, 0.80, 0.85, 0.90, 0.96, 1.0], include_lowest=True).astype(str)
    sd["spread_bucket"] = pd.cut(sd["spread"], [-1e-9, 0.01, 0.02, 0.03, 0.05], include_lowest=True).astype(str)
    sd["ttt_bucket"] = pd.cut(sd["minutes_to_tip"], [-1e-9, 30, 60, 120, 240, 1e9], include_lowest=True).astype(str)
    for tag, fcol in [("fill_at_L", "fill_at_L"), ("fill_at_L_plus_1c", "fill_at_L_plus_1c")]:
        f = sd[fcol].to_numpy(bool)
        ent = {
            "n": int(len(sd)), "fill_rate": float(f.mean()),
            "y_given_fill": float(sd.loc[f, "hit"].mean()) if f.any() else None,
            "y_given_no_fill": float(sd.loc[~f, "hit"].mean()) if (~f).any() else None,
            "y_all": float(sd["hit"].mean()),
            "mean_fair_given_fill": float(sd.loc[f, "fair"].mean()) if f.any() else None,
            "y_minus_fair_given_fill": float((sd.loc[f, "hit"] - sd.loc[f, "fair"]).mean()) if f.any() else None,
            "adverse_selection_fill_minus_fair": float((sd.loc[f, "hit"] - sd.loc[f, "fair"]).mean()) if f.any() else None,
            "adverse_selection_fill_minus_all": (
                float(sd.loc[f, "hit"].mean() - sd["hit"].mean()) if f.any() else None),
            "conditional_fill": {},
        }
        try:
            X = sd[["L", "spread", "minutes_to_tip"]].to_numpy(float)
            yf = f.astype(int)
            if len(set(yf)) == 2:
                mu = X.mean(axis=0); sdx = X.std(axis=0); sdx[sdx < 1e-9] = 1.0
                clf = LogisticRegression(max_iter=1000, solver="lbfgs").fit((X - mu) / sdx, yf)
                ent["fill_prob_model"] = {
                    "features": ["L", "spread", "minutes_to_tip"],
                    "coef": {k: float(v) for k, v in zip(["L", "spread", "minutes_to_tip"], clf.coef_[0])},
                    "intercept": float(clf.intercept_[0])}
        except Exception as e:
            ent["fill_prob_model"] = {"error": str(e)}
        for col in ["bid_bucket", "spread_bucket", "ttt_bucket"]:
            grp = {}
            for key, g in sd.groupby(col):
                gf = g[g[fcol]]
                grp[str(key)] = {"n": int(len(g)), "fill_rate": float(g[fcol].mean()),
                                 "mean_L": float(g["L"].mean()), "mean_fair": float(g["fair"].mean()),
                                 "y_given_fill": float(gf["hit"].mean()) if len(gf) else None,
                                 "y_minus_fair_given_fill": (
                                     float((gf["hit"] - gf["fair"]).mean()) if len(gf) else None)}
            ent["conditional_fill"][col] = grp
        summary[tag] = ent
        summary["e_y_given_ask_crosses_bid_pretip"][tag] = ent["y_given_fill"]
        # maker ROI by side/kept on filled legs
        if f.any():
            sub_f = sd[f].copy()
            for fee_tag, fee_rate in [("maker_fee0", FEE_MAKER), ("maker_stress_1.75c", FEE_MAKER_STRESS)]:
                fe = ceil_fee(sub_f["L"].to_numpy(float), fee_rate)
                prof = sub_f["hit"].to_numpy(float) - sub_f["L"].to_numpy(float) - fe
                Lv = sub_f["L"].to_numpy(float)
                for tag2, mask in [("all", np.ones(len(sub_f), bool)), ("kept", sub_f["kept"].to_numpy(bool))]:
                    if mask.sum() < MIN_SEL:
                        continue
                    est = float(prof[mask].sum() / max(Lv[mask].sum(), 1e-12))
                    s2 = sub_f[mask]
                    for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                        codes, k = cluster_codes(s2[ckey].to_numpy())
                        idx = boot_idx(k, dseed("SHADOWROI", tag, fee_tag, tag2, ctype))
                        ci, pv = boot_ratio_ci(prof[mask], Lv[mask], codes, k, idx)
                        add_test(out_tests, "f3_roi_maker",
                                 f"F3|shadow|{tag}|{fee_tag}|{tag2}|{ctype}", "F3",
                                 f"shadow|{tag2}", "maker_fill_conditional",
                                 f"roi_{tag2}", ctype,
                                 int(mask.sum()), est, ci, pv,
                                 extra={"n_filled": int(mask.sum()), "fill_tag": tag})
                # model-selected subset
                sel = (sub_f["p_cal"].to_numpy(float) - sub_f["L"].to_numpy(float) - fe) > 0
                if sel.sum() >= MIN_SEL:
                    est = float(prof[sel].sum() / max(Lv[sel].sum(), 1e-12))
                    s2 = sub_f[sel]
                    codes, k = cluster_codes(s2["slate_date"].to_numpy())
                    idx = boot_idx(k, dseed("SHADOWSEL", tag, fee_tag))
                    ci, pv = boot_ratio_ci(prof[sel], Lv[sel], codes, k, idx)
                    add_test(out_tests, "f3_roi_maker",
                             f"F3|shadow|{tag}|{fee_tag}|model_sel|date", "F3", "shadow|model_sel",
                             "maker_fill_conditional", "roi_model_sel", "date", int(sel.sum()),
                             est, ci, pv, extra={"n_filled": int(sel.sum()), "fill_tag": tag})
    # per-cell kept maker ROI (for EDGE gate)
    for sp in ["NBA", "NHL"]:
        for side in ["YES", "NO"]:
            for bname, (lo, hi) in BANDS.items():
                sub = sd[(sd.sport == sp) & (sd.side == side) & sd.ask.between(lo, hi) & sd.kept]
                if len(sub) < MIN_SEL:
                    continue
                for tag, fcol in [("fill_at_L", "fill_at_L"), ("fill_at_L_plus_1c", "fill_at_L_plus_1c")]:
                    fsub = sub[sub[fcol]]
                    if len(fsub) < MIN_SEL:
                        continue
                    for fee_tag, fee_rate in [("maker_fee0", FEE_MAKER), ("maker_stress_1.75c", FEE_MAKER_STRESS)]:
                        fe = ceil_fee(fsub["L"].to_numpy(float), fee_rate)
                        prof = fsub["hit"].to_numpy(float) - fsub["L"].to_numpy(float) - fe
                        Lv = fsub["L"].to_numpy(float)
                        est = float(prof.sum() / max(Lv.sum(), 1e-12))
                        cid = f"{sp}|{side}|{bname}"
                        for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                            codes, k = cluster_codes(fsub[ckey].to_numpy())
                            idx = boot_idx(k, dseed("SHADOWCELL", cid, tag, fee_tag, ctype))
                            ci, pv = boot_ratio_ci(prof, Lv, codes, k, idx)
                            add_test(out_tests, "f3_roi_maker",
                                     f"F3|shadow|{cid}|{tag}|{fee_tag}|kept|{ctype}", "F3", cid,
                                     "maker_fill_conditional", f"roi_kept_{tag}", ctype,
                                     int(len(fsub)), est, ci, pv,
                                     extra={"n_filled": int(len(fsub)), "fill_tag": tag})
    return sd, summary


# =====================================================================
# Multiplicity, gate, outputs
# =====================================================================
def apply_multiplicity(tests):
    valid = [t for t in tests if t.get("p") is not None and np.isfinite(t["p"])]
    for t in tests:
        t["bh_q"] = None
        t["holm_p"] = None
        t["bh_q_all"] = None
        t["holm_p_all"] = None
    for fam in sorted(set(t["family"] for t in valid)):
        rows = [t for t in valid if t["family"] == fam]
        p = np.array([t["p"] for t in rows], float)
        q = bh_adjust(p); h = holm_adjust(p)
        for r, qi, hi in zip(rows, q, h):
            r["bh_q"] = float(qi); r["holm_p"] = float(hi)
    if valid:
        p = np.array([t["p"] for t in valid], float)
        q = bh_adjust(p); h = holm_adjust(p)
        for r, qi, hi in zip(valid, q, h):
            r["bh_q_all"] = float(qi); r["holm_p_all"] = float(hi)
    return tests


def _lookup(tests, test_id):
    for t in tests:
        if t.get("test_id") == test_id:
            return t
    return None


def eval_gate(tests, hist_metrics, f3_metrics, f3_audit, shadow_audit):
    cells = [f"{sp}|{side}|{bn}" for sp in ["NBA", "NHL"] for side in ["YES", "NO"]
             for bn in BANDS.keys()]
    panel_for = {"NBA": "nba_translated_fair", "NHL": "nhl_book_contract"}
    f3_covered = (f3_audit.get("settled_dates", 0) >= 15 and f3_audit.get("settled_legs", 0) >= 23000)
    res = {"cells": {}, "f3_covered": bool(f3_covered)}; any_dep = False; any_edge = False; any_dep_game = False
    for cid in cells:
        sp, side, bn = cid.split("|")
        panel = panel_for[sp]
        def _score_ok(ctype_list):
            ok = True; rows = []
            for fold in ["F1", "F2"]:
                for metric in ["brier", "log_loss"]:
                    for ctype in ctype_list:
                        tid = f"{panel}|{fold}|{cid}|{metric}|{ctype}"
                        r = _lookup(tests, tid)
                        if r is None or r.get("estimate") is None or r["ci95"][0] is None:
                            ok = False; rows.append({"test_id": tid, "status": "missing"}); continue
                        passed = bool(r["estimate"] > 0 and r["ci95"][0] > 0 and r.get("bh_q") is not None and r["bh_q"] <= 0.05)
                        ok = ok and passed; rows.append({"test_id": tid, "estimate": r["estimate"], "ci95": r["ci95"], "bh_q": r.get("bh_q"), "pass": passed})
            return ok, rows
        def _bust_ok(ctype_list):
            ok = True; rows = []
            for fold in ["F1", "F2"]:
                for ctype in ctype_list:
                    tid = f"{panel}|{fold}|{cid}|bust_reduction|{ctype}"
                    r = _lookup(tests, tid)
                    if r is None or r.get("estimate") is None or r["ci95"][0] is None:
                        ok = False; rows.append({"test_id": tid, "status": "missing"}); continue
                    passed = bool(r["estimate"] > 0 and r["ci95"][0] > 0 and r.get("bh_q") is not None and r["bh_q"] <= 0.05)
                    ok = ok and passed; rows.append({"test_id": tid, "estimate": r["estimate"], "ci95": r["ci95"], "bh_q": r.get("bh_q"), "pass": passed})
            return ok, rows
        score_strict, sc_rows = _score_ok(["game", "date"])
        bust_strict, bu_rows = _bust_ok(["game", "date"])
        score_game, _ = _score_ok(["game"])
        bust_game, _ = _bust_ok(["game"])
        deploy_strict = bool(score_strict and bust_strict)
        deploy_game = bool(score_game and bust_game)
        # F3 ROI pass for same cell: taker kept OR maker kept fill-conditional
        roi_checks = []
        for ctype in ["game", "date"]:
            r = _lookup(tests, f"F3|{cid}|taker_kept|{ctype}")
            if r is not None and r.get("estimate") is not None:
                roi_checks.append({"kind": "taker_kept", "cluster": ctype, "estimate": r["estimate"],
                                   "ci95": r["ci95"], "bh_q": r.get("bh_q"),
                                   "pass": bool(r["estimate"] > 0 and r["ci95"][0] > 0 and r.get("bh_q") is not None and r["bh_q"] <= 0.05)})
        for tag in ["fill_at_L", "fill_at_L_plus_1c"]:
            for fee in ["maker_fee0", "maker_stress_1.75c"]:
                for ctype in ["game", "date"]:
                    tid = f"F3|shadow|{cid}|{tag}|{fee}|kept|{ctype}"
                    r = _lookup(tests, tid)
                    if r is not None and r.get("estimate") is not None:
                        roi_checks.append({"kind": f"maker_{tag}_{fee}", "cluster": ctype,
                                           "estimate": r["estimate"], "ci95": r["ci95"],
                                           "bh_q": r.get("bh_q"),
                                           "pass": bool(r["estimate"] > 0 and r["ci95"][0] > 0 and r.get("bh_q") is not None and r["bh_q"] <= 0.05)})
        # require both game/date for a given kind
        kinds = sorted(set(c["kind"] for c in roi_checks))
        f3_roi_pass = False
        for kd in kinds:
            sub = [c for c in roi_checks if c["kind"] == kd]
            if len(sub) >= 2 and all(c["pass"] for c in sub):
                f3_roi_pass = True
        if f3_covered and f3_roi_pass:
            f3_roi_pass = True
        else:
            f3_roi_pass = False
        edge = bool(deploy_strict and f3_roi_pass)
        any_dep = any_dep or deploy_strict
        any_dep_game = any_dep_game or deploy_game
        any_edge = any_edge or edge
        res["cells"][cid] = {
            "primary_panel": panel,
            "deployable_strict": deploy_strict, "deployable_game_cluster": deploy_game,
            "score_strict": score_strict, "bust_strict": bust_strict,
            "score_game_cluster": score_game, "bust_game_cluster": bust_game,
            "score_rows": sc_rows, "bust_rows": bu_rows,
            "f3_roi_pass": bool(f3_roi_pass), "f3_roi_checks": roi_checks,
            "edge": edge,
        }
    verdict = "EDGE" if any_edge else ("DEPLOYABLE FIX" if any_dep else "NO EDGE")
    res["EDGE"] = bool(any_edge)
    res["DEPLOYABLE_FIX"] = bool(any_dep)
    res["DEPLOYABLE_FIX_game_cluster_only"] = bool(any_dep_game)
    res["verdict"] = verdict
    res["caveat_nba_historical_bands"] = (
        "NBA F1/F2 >=80%/>=90% bands use fs_parlay_legs translated_main_fair zero-vig rows "
        "(fair==ask; NOT executable); no ROI/EDGE claim is made from them. Real-vig "
        "consensus_main has insufficient YES high-band rows. EDGE ROI gate is strictly F3 real Kalshi.")
    res["caveat_nhl_historical_bands"] = (
        "NHL historical high-band rows are sparse (book_contract); YES >=80% has <20 rows/fold.")
    return res


def build_md(res):
    L = []
    L.append("# FBQ-397 / CoS-065 Track 3 #3: OT & Blowout Minute-Tail Hazards")
    L.append("")
    L.append(f"- Generated: {res['timestamp_utc']}")
    L.append(f"- **Verdict: {res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}, DEPLOYABLE_FIX_game_cluster_only={res['gate']['DEPLOYABLE_FIX_game_cluster_only']})")
    L.append("")
    L.append("## Hypothesis & design")
    L.append("- Close-spread/high-pace games carry elevated OT probability (+5 min) which can bust high-probability NO overs; wide-spread mismatches carry Q4 starter bench-pull hazard (-8 min) which can bust high-probability YES overs.")
    L.append("- Strictly causal pregame competing-risks models: `P(OT | |spread|, total, pace)` at game level and `P(starter_Q4_pull | |spread|, coach_pull_rate, starter_tier)` at player-game level, for NBA and NHL.")
    L.append("- Fixed walk-forward folds: F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26), F3 Dec-2026 zero-refit real Kalshi asks (15+ ET dates). Nov 28-29 excluded; zero gid overlap.")
    L.append("- Filter: top-decile predicted OT hazard vetoes NO legs; top-decile predicted blowout-pull hazard vetoes YES legs; thresholds fixed from training-fold predictions only.")
    L.append("")
    L.append("## Data & guardrail compliance")
    L.append("- Read-only SQLite: `data/odds_hist.db?mode=ro` (real-vig consensus alt-line panel) and `research/line_movement/shadow_logger/shadow_quotes.db?mode=ro` (fill-conditional maker sim; the brief path `research/strategy_lab/shadow_quotes.db` does not exist). No writes to any DB.")
    L.append("- Guardrail 1: real-vig ROI claims use real-vig consensus_main/book_contract or real Kalshi asks with exact ceil fee `ceil(0.07*p*(1-p)*100)/100`, spread<=0.05 (F3), DNP scalar-settlement exclusion (F3 result in {yes,no}); `translated_main_fair` zero-vig rows are used for probability/bust metrics only and are never used for ROI or EDGE claims.")
    L.append("- Guardrail 2: ET `slate_date` from UTC `game_start_utc`/`commence_time` converted to America/New_York; F3 uses multi-date quote_time_log + results.jsonl.")
    L.append("- Guardrail 3: any maker-ROI claim is conditional on shadow_quotes.db fills (strict min ask <= bid L and <= L+1c before tip), with P(fill | bid, spread, time_to_tip) and E[y | ask_crosses_bid_pretip] reported.")
    L.append("")
    L.append("## F3 Dec-2026 coverage audit")
    fa = res['audit']['f3']
    L.append(f"- Snapshot files={fa.get('snapshot_files')}, settled binary prop legs={fa.get('settled_legs')}, ET dates={fa.get('settled_dates')} ({fa.get('dates_min')}..{fa.get('dates_max')}), gids={fa.get('settled_gids')}, result_counts={fa.get('result_counts')}.")
    L.append(f"- Bands: >=80-96 YES={fa.get('band80_96_YES')} NO={fa.get('band80_96_NO')}; >=90-96 YES={fa.get('band90_96_YES')} NO={fa.get('band90_96_NO')}.")
    L.append("")
    L.append("## Hazard model diagnostics")
    for tag, co in res['hazard_models']['full'].items():
        L.append(f"- full `{tag}` coef={ {k: round(v, 4) for k, v in co['coef'].items()} } intercept={round(co['intercept'], 4)}")
    for fn, fh in res['hazard_models']['folds'].items():
        L.append(f"- {fn} q90 OT={ {k: round(v, 4) for k, v in fh['q90_ot'].items()} } q90 pull={ {k: round(v, 4) for k, v in fh['q90_pull'].items()} }; coef={ {t: {k: round(v, 4) for k, v in c['coef'].items()} for t, c in fh['coefs'].items()} }")
    L.append("")
    L.append("## Historical OOS results (F1/F2) - probability/bust metrics")
    L.append("| Panel | Fold | Cell | n | mean_ask | mean_fair | mean_p_cal | hit | bust | d_Brier | d_LL | bust_red |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for panel, fdict in res['historical'].items():
        for fn, cells in fdict.items():
            for cid, cm in cells.items():
                if not isinstance(cm, dict) or cm.get('status') == 'insufficient_n' or 'n' not in cm:
                    continue
                db = cm.get('dbrier_game_ci')
                dl = cm.get('dlog_loss_game_ci')
                br = cm.get('bust_reduction_game_ci')
                def _u(ci):
                    return f"{ci[0]:+.4f}..{ci[1]:+.4f}" if (ci and ci[0] is not None and np.isfinite(ci[0])) else "NA"
                L.append(f"| {panel} | {fn} | {cid} | {cm['n']} | {cm.get('mean_ask', float('nan')):.4f} | {cm.get('mean_fair_b1', float('nan')):.4f} | {cm.get('mean_p_cal') if cm.get('mean_p_cal') is not None else float('nan'):.4f} | {cm.get('realized_hit', float('nan')):.4f} | {cm.get('bust_rate', float('nan')):.4f} | {_u(db)} | {_u(dl)} | {_u(br)} |")
    L.append("")
    L.append("## F3 Dec-2026 real Kalshi results (zero-refit)")
    L.append("| Cell | n | dates | mean_ask | mean_fair | mean_p_cal | hit | realized-ask | bust | d_Brier(g) | d_LL(g) | bust_red(g) | taker ROI all | taker ROI kept |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---:|")
    for cid, cm in res['f3'].items():
        if not isinstance(cm, dict) or 'mean_ask' not in cm:
            continue
        def _u(ci):
            return f"{ci[0]:+.4f}..{ci[1]:+.4f}" if (ci and ci[0] is not None and np.isfinite(ci[0])) else "NA"
        L.append(f"| {cid} | {cm['n']} | {cm.get('n_dates')} | {cm['mean_ask']:.4f} | {cm['mean_fair_b1']:.4f} | {cm['mean_p_cal']:.4f} | {cm['realized_hit']:.4f} | {cm['realized_minus_ask']:+.4f} | {cm['bust_rate']:.4f} | {_u(cm.get('dbrier_game_ci'))} | {_u(cm.get('dlog_loss_game_ci'))} | {_u(cm.get('bust_reduction_game_ci'))} | {cm.get('taker_roi_all', float('nan')):+.4f} | {cm.get('taker_roi_kept', float('nan')):+.4f} |")
    L.append("")
    L.append("## Shadow maker fill-conditional sim (F3)")
    ss = res.get('shadow_maker', {}) or {}
    L.append(f"- matched meta tickers={ss.get('matched_tickers')}, sim rows={ss.get('sim_rows')}, sim dates={ss.get('sim_dates')}.")
    for tag in ['fill_at_L', 'fill_at_L_plus_1c']:
        ent = ss.get(tag)
        if not ent:
            continue
        def _f(v):
            return f"{v:.4f}" if (v is not None and isinstance(v, (int, float)) and np.isfinite(v)) else "NA"
        L.append(f"- {tag}: n={ent['n']}, fill_rate={_f(ent['fill_rate'])}, y_given_fill={_f(ent['y_given_fill'])}, mean_fair_given_fill={_f(ent.get('mean_fair_given_fill'))}, y_minus_fair_given_fill={_f(ent.get('y_minus_fair_given_fill'))}, y_all={_f(ent['y_all'])}, E[y|ask_crosses_bid_pretip]={_f(ent['y_given_fill'])}.")
        fp = ent.get('fill_prob_model') or {}
        if fp.get('coef'):
            L.append(f"  - fill_prob logit coefs: { {k: round(v, 4) for k, v in fp['coef'].items()} } intercept={round(fp['intercept'], 4)}.")
        cf = (ent.get('conditional_fill') or {})
        for col in ['spread_bucket', 'ttt_bucket']:
            cells_s = cf.get(col) or {}
            parts = [f"{k}: n={v['n']} fill={_f(v['fill_rate'])} y_fill={_f(v['y_given_fill'])} y-fair={_f(v.get('y_minus_fair_given_fill'))}" for k, v in cells_s.items()]
            if parts:
                L.append(f"  - P(fill) by {col}: " + "; ".join(parts))
    sl = res.get('shadow_maker_roi_summary')
    if sl:
        L.append("- maker ROI (filled legs, fill-conditional): " + json.dumps(sl, sort_keys=True))
    L.append("")
    L.append("## Gate & verdict")
    L.append(f"- **EDGE={res['EDGE']}**, **DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}**, verdict={res['verdict']}.")
    L.append(f"- F3 coverage gate (dates>=15 & settled legs>=23000): {res['gate']['f3_covered']}.")
    for cid, gc in res['gate']['cells'].items():
        L.append(f"- {cid}: deployable={gc['deployable_strict']} (score={gc['score_strict']}, bust={gc['bust_strict']}), f3_roi_pass={gc['f3_roi_pass']}, edge={gc['edge']}.")
    L.append("")
    L.append("## Multiplicity")
    L.append(f"- Total tests={res['multiplicity']['n_tests']}, families={res['multiplicity']['family_counts']}, BH<=0.05={res['multiplicity']['n_bh_le_005']}, Holm<=0.05={res['multiplicity']['n_holm_le_005']}, min BH q={res['multiplicity']['min_bh_q']}, min Holm p={res['multiplicity']['min_holm_p']}.")
    L.append("")
    L.append("## Limitations")
    for x in res['limitations']:
        L.append(f"- {x}")
    L.append("")
    L.append("## Artifacts / hygiene")
    L.append(f"- Script `{OUT_STEM}.py`; JSON `{OUT_STEM}.json`; report `{OUT_STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    L.append("- No raw prediction dumps written or retained; no bets/APIs/secrets/live processes; no git commit/push; SQLite only via ?mode=ro.")
    return "\n".join(L) + "\n"


def update_master_findings(res):
    if not os.path.exists(MASTER_PATH):
        return
    with open(MASTER_PATH, "r", encoding="utf-8") as f:
        txt = f.read()
    heading = "## FBQ-397 verified summary (2026-12-23)"
    # remove existing FBQ-397 section if present
    pat = re.compile(r"\n## FBQ-397 verified summary \(2026-12-23\)\n.*?(?=\n## |\Z)", re.DOTALL)
    txt = pat.sub("", txt).rstrip() + "\n\n"
    fa = res['audit']['f3']
    f3_gate_cells = [c for c, g in res['gate']['cells'].items() if g['deployable_strict'] or g['f3_roi_pass'] or g['edge']]
    sm = res.get('shadow_maker', {}) or {}
    fl = sm.get('fill_at_L', {}) or {}
    def _r(v, nd=4):
        return round(v, nd) if (v is not None and isinstance(v, (int, float)) and np.isfinite(v)) else None
    lines = [
        heading,
        f"- **Verdict:** **{res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}); strictly causal pregame P(OT|abs_spread,total,pace) game-level + P(starter_Q4_pull|abs_spread,coach_pull_rate,starter_tier) player-level models; F1 2023-24->2024-25, F2 2023-24..2024-25->2025-26, F3 zero-refit Dec-2026; Nov 28-29 excluded, B=1000 game/date clustered bootstrap, BH/Holm over {res['multiplicity']['n_tests']} tests (min BH q={_r(res['multiplicity']['min_bh_q'])}, min Holm p={_r(res['multiplicity']['min_holm_p'])}).",
        f"- **Data/guardrails:** NBA F1/F2 bands use fs_parlay_legs translated_main_fair zero-vig rows for probability/bust metrics only (no ROI claim); real-vig consensus_main/book_contract + odds_hist.db consensus alt panel reported separately; all ROI claims are F3 real Kalshi asks (spread<=0.05, exact ceil fee, DNP excluded) or shadow_quotes.db fill-conditional maker fills (min ask<=bid/L+1c pretip, adverse selection priced).",
        f"- **F3 coverage & cells:** snapshot files={fa.get('snapshot_files')}, settled legs={fa.get('settled_legs')}, ET dates={fa.get('settled_dates')}, gids={fa.get('settled_gids')}, bands 80-96 YES/NO={fa.get('band80_96_YES')}/{fa.get('band80_96_NO')}, 90-96={fa.get('band90_96_YES')}/{fa.get('band90_96_NO')}; gate-relevant cells={f3_gate_cells if f3_gate_cells else 'none passed'}; F3 coverage gate={res['gate']['f3_covered']}.",
        f"- **Shadow maker sim:** matched meta tickers={sm.get('matched_tickers')}, sim rows={sm.get('sim_rows')}, sim dates={sm.get('sim_dates')}; fill_at_L rate={_r(fl.get('fill_rate'))}, E[y|ask_crosses_bid_pretip]={_r(fl.get('y_given_fill'))}, mean_fair_given_fill={_r(fl.get('mean_fair_given_fill'))}, adverse_selection(y-fair|fill)={_r(fl.get('y_minus_fair_given_fill'))}.",
        f"- **Artifacts/hygiene:** `{OUT_STEM}.py/.json/.md`; read-only SQLite only (odds_hist.db, shadow_quotes.db via ?mode=ro); no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git commit/push.",
    ]
    with open(MASTER_PATH, "w", encoding="utf-8") as f:
        f.write(txt + "\n".join(lines) + "\n")


def main():
    t0 = datetime.now(timezone.utc)
    log("=== FBQ-397 start ===")
    nba_games, nba_team, nba_pg, nba_pid_map, audit_nba = load_nba_structure()
    log(f"  NBA games={len(nba_games)} OT={audit_nba['ot_events']} player-games={len(nba_pg)} pull={audit_nba['pull_events']}")
    nhl_games, nhl_pg, nhl_team_pull_f3, audit_nhl = load_nhl_structure()
    log(f"  NHL games={len(nhl_games)} OT={audit_nhl['ot_events']} player-games={len(nhl_pg)} pull={audit_nhl['pull_events']}")
    c = pd.read_parquet(NHL_CONTRACTS, columns=["gid", "pid", "player"])
    c["gid"] = c["gid"].astype(str); c["pkey"] = c["player"].map(norm_name)
    nhl_pid_map = c.drop_duplicates(["gid", "pkey"])[["gid", "pkey", "pid"]].copy()
    del c

    nba_syn, nba_rv, nhl_rv, hist_audit = load_hist_panels(nba_pid_map, nhl_pid_map)
    log(f"  panels: nba_syn={len(nba_syn)} nba_rv={len(nba_rv)} nhl_rv={len(nhl_rv)}")
    odds_panel, odds_audit = load_odds_hist_panel(nba_pid_map, nhl_pid_map, nba_games, nhl_games)

    fold_h = fit_fold_hazards(nba_games, nba_pg, nhl_games, nhl_pg)
    hist_metrics = {}
    hist_tests = []
    panels = {
        "nba_translated_fair": (nba_syn, "NBA"),
        "nba_consensus_main": (nba_rv, "NBA"),
        "nhl_book_contract": (nhl_rv, "NHL"),
    }
    for panel_name, (panel, sport) in panels.items():
        hist_metrics[panel_name] = {}
    for sp in ["NBA", "NHL"]:
        hist_metrics[f"odds_hist_{sp}"] = {}
    keep_cols = {"sport", "season_label", "date", "gid", "pid", "side", "ask", "fair", "hit",
                 "line", "price_source", "pkey", "team"}
    for fold in FOLDS:
        fn = fold["name"]; fh = fold_h[fn]
        log(f"evaluating historical fold {fn} test={fold['test']}...")
        for panel_name, (panel, sport) in panels.items():
            cols = [x for x in panel.columns if x in keep_cols]
            out = {}
            try:
                att = attach_hazards(panel[cols], sport, fh)
                run_hist_fold_eval(att, panel_name, sport, fn, fold["test"],
                                   fh["q90_ot"], fh["q90_pull"], out, hist_tests)
            except Exception as e:
                log(f"  ERROR panel {panel_name} {fn}: {e}")
                out = {"error": str(e)}
            hist_metrics[panel_name][fn] = out
            log(f"  {panel_name} {fn}: cells={len(out)}")
        for sp in ["NBA", "NHL"]:
            pn = f"odds_hist_{sp}"
            out = {}
            try:
                sub = odds_panel[odds_panel["sport"] == sp].copy()
                att = attach_hazards(sub, sp, fh)
                run_hist_fold_eval(att, pn, sp, fn, fold["test"],
                                   fh["q90_ot"], fh["q90_pull"], out, hist_tests)
            except Exception as e:
                log(f"  ERROR panel {pn} {fn}: {e}")
                out = {"error": str(e)}
            hist_metrics[pn][fn] = out
            log(f"  {pn} {fn}: cells={len(out)}")

    # Full-history models for F3 zero-refit
    full_h = fit_full_hazards(nba_games, nba_pg, nhl_games, nhl_pg)
    prior_maps = build_f3_prior_maps(nba_games, nba_pg, nba_team, nhl_games, nhl_pg, nhl_team_pull_f3)
    f3_raw, game_feats, code_maps, f3_audit = load_f3_legs_and_game()
    f3_metrics = {}
    f3_tests = []
    f3_df, f3_metrics = attach_and_eval_f3(f3_raw, game_feats, code_maps, full_h, fold_h,
                                            prior_maps, nba_syn, nhl_rv, f3_metrics, f3_tests)
    shadow_tests = []
    shadow_audit = {}
    sd, shadow_summary = shadow_maker_sim(f3_df, shadow_tests, shadow_audit)

    all_tests = hist_tests + f3_tests + shadow_tests
    apply_multiplicity(all_tests)
    gate = eval_gate(all_tests, hist_metrics, f3_metrics, f3_audit, shadow_audit)

    # multiplicity summary
    valid = [t for t in all_tests if t.get("p") is not None and np.isfinite(t["p"])]
    fam_counts = {}
    for t in all_tests:
        fam_counts[t["family"]] = fam_counts.get(t["family"], 0) + 1
    multi = {
        "n_tests": int(len(all_tests)),
        "n_tests_finite": int(len(valid)),
        "family_counts": fam_counts,
        "n_bh_le_005": int(sum(1 for t in valid if t.get("bh_q") is not None and t["bh_q"] <= 0.05)),
        "n_holm_le_005": int(sum(1 for t in valid if t.get("holm_p") is not None and t["holm_p"] <= 0.05)),
        "min_bh_q": float(min([t["bh_q"] for t in valid if t.get("bh_q") is not None], default=float("nan"))),
        "min_holm_p": float(min([t["holm_p"] for t in valid if t.get("holm_p") is not None], default=float("nan"))),
        "n_bh_le_005_all": int(sum(1 for t in valid if t.get("bh_q_all") is not None and t["bh_q_all"] <= 0.05)),
    }

    # model diagnostics
    hazard_models = {
        "full": full_h["coefs"],
        "folds": {fn: {"coefs": fold_h[fn]["coefs"], "q90_ot": fold_h[fn]["q90_ot"],
                       "q90_pull": fold_h[fn]["q90_pull"]} for fn in fold_h},
        "full_q90": {"q90_ot": full_h["q90_ot"], "q90_pull": full_h["q90_pull"]},
    }

    res = {
        "study": "FBQ-397 / CoS-065 Track 3 #3 - OT & Blowout Minute-Tail Hazards",
        "timestamp_utc": t0.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": gate["verdict"], "EDGE": gate["EDGE"], "DEPLOYABLE_FIX": gate["DEPLOYABLE_FIX"],
        "audit": {"nba": audit_nba, "nhl": audit_nhl, "hist_panels": hist_audit,
                  "odds_hist": odds_audit, "f3": f3_audit, "shadow": shadow_audit},
        "hazard_models": hazard_models,
        "historical": hist_metrics,
        "f3": f3_metrics,
        "shadow_maker": shadow_summary,
        "gate": gate,
        "multiplicity": multi,
        "tests": all_tests,
        "shadow_maker_roi_summary": [
            {"test_id": t["test_id"], "n": t["n"], "estimate": t["estimate"], "ci95": t["ci95"],
             "p": t["p"], "bh_q": t["bh_q"]}
            for t in shadow_tests
            if t["family"] == "f3_roi_maker" and ("|shadow|fill_at_L|" in t["test_id"])
            and t["test_id"].endswith("|date")
        ],
        "limitations": [
            "NBA F1/F2 high-band probability/bust evaluation uses fs_parlay_legs translated_main_fair zero-vig rows (not executable; no ROI claim). Real-vig consensus_main high-band YES rows are absent (n=0) and NO rows are sparse.",
            "NHL historical real-vig high-band rows (book_contract) are sparse; YES >=80% has <20 rows per fold.",
            "NBA pull label = starter-tier (prior min_mean>=28) with >=20% minutes cut in a |margin|>=15 game; NHL pull label = top-tier (prior TOI>=16) with >=25% TOI cut in a |margin|>=3 game. Outcome-based candidate labels, causal pregame predictors.",
            "NBA historical odds_hist alt lines rarely reach >=0.80; real-vig odds_hist panel is used for probability/calibration checks, not ROI gate.",
            "F3 zero-refit uses last-2025-26 player/team priors and Kalshi game-line rungs (50/50 rung spread/total; moneyline fav_mag for NHL); unmatched players/teams fall back to league medians.",
            "Shadow maker sim covers only F3 tickers present in shadow_quotes.db (Dec 8-21); fills evaluated with strict min side ask <= L and L+1c before tip.",
            "No raw uncalibrated model_p is used: p_cal is prior-season/full-history market-anchored logistic on B1 fair plus causal hazards; B1=fair.",
        ],
    }
    res = safe(res)
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    md = build_md(res)
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write(md)
    update_master_findings(res)
    log(f"wrote {JSON_PATH} ({os.path.getsize(JSON_PATH)} bytes)")
    log(f"wrote {MD_PATH} ({os.path.getsize(MD_PATH)} bytes)")
    log(f"VERDICT={res['verdict']} EDGE={res['EDGE']} DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}")
    log(f"=== FBQ-397 done in {(datetime.now(timezone.utc)-t0).total_seconds():.1f}s ===")


if __name__ == "__main__":
    main()
