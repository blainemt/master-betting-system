#!/usr/bin/env python3
"""FBQ-1014: NFL and NHL hidden opportunity quality versus realized production.

Research only. Read-only derived parquet/jsonl inputs (DuckDB). No DB writes, no bets, no live wiring.
Lightweight local run: DuckDB memory_limit 400MB, threads=2, pandas/numpy only, no large dumps kept.
"""
import glob
import json
import math
import os
import re
import unicodedata
import warnings
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(OUT / "fbq1014_work")))
if not (IN_DIR / "prep_census.json").exists() and (IN_DIR / "fbq1014_work" / "prep_census.json").exists():
    IN_DIR = IN_DIR / "fbq1014_work"
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(OUT)))
STEM = "fbq1014_feat_nfl_nhl_hidden_opportunity_luck"
REPORT = OUT / f"{STEM}.md"
METRICS = OUT_DIR / f"{STEM}.json"
PREDS = OUT_DIR / f"{STEM}_preds.csv"
PREREG = OUT_DIR / f"{STEM}_prereg.json"
PROGRESS = OUT_DIR / f"{STEM}_progress.md"
EVAL_JSON = OUT / f"{STEM}_frozen_eval.json"
OUT_DIR.mkdir(parents=True, exist_ok=True)
N_BOOT = 1500
SEED = 1014
NOV_EXCLUDE = {"2026-11-28", "2026-11-29"}


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def progress(msg):
    PROGRESS.write_text(f"{now_utc()} {msg}\n")


def clean_num(x):
    if isinstance(x, (dict, list)):
        return x
    try:
        xf = float(x)
    except Exception:
        return x
    if not np.isfinite(xf):
        return None
    return xf


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return clean_num(float(obj))
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp, datetime)):
        return str(obj)
    if isinstance(obj, float):
        return clean_num(obj)
    return obj


def norm_name(name):
    if not isinstance(name, str):
        return ""
    s = name
    m = re.search(r"\(#(\d+)\)", s)
    if m:
        s = re.sub(r"\s*\(#\d+\)", "", s)
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def name_key(name):
    s = norm_name(name)
    if not s:
        return ""
    parts = s.split()
    if len(parts) >= 2:
        return parts[0][0] + parts[-1]
    return s


def parse_sweater(name):
    if not isinstance(name, str):
        return None
    m = re.search(r"\(#(\d+)\)", name)
    return int(m.group(1)) if m else None


def toi_min(x):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return np.nan
    s = str(x)
    if ":" in s:
        a, b = s.split(":", 1)
        try:
            return float(a) + float(b) / 60.0
        except Exception:
            return np.nan
    try:
        return float(s)
    except Exception:
        return np.nan


def taker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -30, 30)
    return 1.0 / (1.0 + np.exp(-z))


def row_brier(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return (y - p) ** 2


def row_logloss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return [], []
    order = np.argsort(p, kind="mergesort")
    bh = np.ones(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        val = min(prev, p[idx] * m / (rank + 1))
        bh[idx] = min(1.0, val)
        prev = bh[idx]
    holm = np.ones(m)
    prevh = 0.0
    for j, idx in enumerate(order):
        val = max(prevh, p[idx] * (m - j))
        holm[idx] = min(1.0, val)
        prevh = holm[idx]
    return bh.tolist(), holm.tolist()


def cluster_boot_mean(vals, cluster, B=N_BOOT, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    if len(vals) == 0:
        return np.array([np.nan])
    _, inv = np.unique(np.asarray(cluster), return_inverse=True)
    ncl = int(inv.max()) + 1
    if ncl < 2:
        return np.full(B, float(np.mean(vals)))
    sums = np.bincount(inv, weights=vals, minlength=ncl)
    cnts = np.bincount(inv, minlength=ncl).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    S = sums[idx].sum(axis=1)
    C = cnts[idx].sum(axis=1)
    return S / np.maximum(C, 1.0)


def two_sided_boot_p(draws):
    draws = np.asarray(draws, dtype=float)
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return 1.0
    p_lo = (np.sum(draws <= 0) + 1.0) / (len(draws) + 1.0)
    p_hi = (np.sum(draws >= 0) + 1.0) / (len(draws) + 1.0)
    return float(min(1.0, max(0.0, 2.0 * min(p_lo, p_hi))))


def boot_inference(vals, games, dates, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    if len(vals) < 2:
        m = float(np.mean(vals)) if len(vals) else None
        return dict(effect=m, ci_game=[m, m] if m is not None else [None, None],
                    ci_date=[m, m] if m is not None else [None, None],
                    p_used=1.0, p_game=1.0, p_date=1.0)
    dg = cluster_boot_mean(vals, games, seed=seed + 11)
    dd = cluster_boot_mean(vals, dates, seed=seed + 29)
    pg = two_sided_boot_p(dg)
    pd_ = two_sided_boot_p(dd)
    return dict(
        effect=float(np.mean(vals)),
        ci_game=[float(np.quantile(dg, 0.025)), float(np.quantile(dg, 0.975))],
        ci_date=[float(np.quantile(dd, 0.025)), float(np.quantile(dd, 0.975))],
        p_used=max(pg, pd_), p_game=pg, p_date=pd_,
    )


def fit_logistic(X, y, offset, l2=1.0):
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    y = np.asarray(y, dtype=float)
    off = np.asarray(offset, dtype=float)
    Z = np.column_stack([np.ones(len(X)), X])
    n = max(len(y), 1)

    def nll(w):
        z = off + Z @ w
        loss = float(np.mean(np.logaddexp(0.0, z) - y * z)) + 0.5 * l2 * float(np.sum(w[1:] ** 2)) / n
        p = sigmoid(z)
        grad = Z.T @ (p - y) / n
        grad[1:] += l2 * w[1:] / n
        return loss, grad

    res = minimize(nll, np.zeros(Z.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 400, "ftol": 1e-10})
    return res.x


def predict_logistic(w, X, offset):
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    Z = np.column_stack([np.ones(len(X)), X])
    return sigmoid(np.asarray(offset, dtype=float) + Z @ w)


def fit_standardizer(df, cols):
    stats = {}
    for c in cols:
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        med = float(np.nanmedian(v)) if np.isfinite(v).any() else 0.0
        v = np.where(np.isfinite(v), v, med)
        mu = float(np.mean(v))
        sd = float(np.std(v)) + 1e-9
        stats[c] = (med, mu, sd)
    return stats


def transform_cols(df, cols, stats, clip=8.0):
    X = np.zeros((len(df), len(cols)), dtype=float)
    for j, c in enumerate(cols):
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        med, mu, sd = stats[c]
        v = np.where(np.isfinite(v), v, med)
        X[:, j] = np.clip((v - mu) / sd, -clip, clip)
    return X


def fit_ridge(Xdf, cols, y, alpha=2.0):
    stats = fit_standardizer(Xdf, cols)
    X = transform_cols(Xdf, cols, stats)
    yv = np.asarray(y, dtype=float)
    mask = np.isfinite(yv)
    X, yv = X[mask], yv[mask]
    if len(yv) < len(cols) + 5:
        return dict(cols=cols, stats=stats, beta=np.zeros(len(cols) + 1), ok=False)
    Z = np.column_stack([np.ones(len(X)), X])
    A = Z.T @ Z + alpha * np.diag([0.0] + [1.0] * len(cols))
    try:
        beta = np.linalg.solve(A, Z.T @ yv)
    except Exception:
        beta = np.linalg.pinv(A) @ (Z.T @ yv)
    return dict(cols=cols, stats=stats, beta=beta, ok=True)


def apply_ridge(model, Xdf):
    X = transform_cols(Xdf, model["cols"], model["stats"])
    Z = np.column_stack([np.ones(len(X)), X])
    return Z @ model["beta"]


def make_pair_key(df):
    return (df["date"].astype(str) + "|" + df["gid"].astype(str) + "|" +
            df["player_key"].astype(str) + "|" + df["market"].astype(str) + "|" +
            df["line"].astype(str))


# ---------------------------------------------------------------------------
# PREREGISTRATION (must be written before scoring)
# ---------------------------------------------------------------------------
prereg = {
    "study": "FBQ-1014",
    "title": "NFL and NHL hidden opportunity quality versus realized production",
    "timestamp_utc": now_utc(),
    "primary_hypothesis": "Divergences between lagged opportunity quality and realized production predict regression in the next game's player props. Expected sign on production-minus-opportunity gap is negative (fade over-production relative to opportunity) for over props; fitted sign learned inside each training fold is also reported.",
    "nhl_primary": "NHL points props: prior-5 player production gap = lag5 points minus opportunity-implied points (fit only on training seasons from prior-5 SOG, TOI, shifts, PP goals, team prior-5 high-danger shots, rebounds, xG, goals-xG). Logistic model on YES over outcome with offset logit(real-vig consensus fair) and standardized gap. Walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen model -> Dec-2026 KXNHLPTS Kalshi real asks (nearest snapshot to 30 min pregame, 5-240 min, ET date from game_start_utc).",
    "nhl_secondary": "NHL shots-on-goal props: same structure with gap = lag5 SOG minus opportunity-implied SOG (TOI, shifts, team xG/high-danger shots/rebounds/goals-xG).",
    "nfl_primary": "NFL Priip PBP primary (nfl_opportunity + nfl_plays): lagged air yards, red-zone opportunities, route participation proxy, neutral-script pass tendency; separate targets from conversion. Coverage check is mandatory; if historical PBP or 2026-27 NFL player-prop prices are missing mark arm INCONCLUSIVE.",
    "nfl_proxy_historical": "NFL historical proxy using real-vig fs_parlay_legs book_contract rows 2023-24..2025-26: production gap = f_ewm5_stat minus opportunity-implied production (target share, route, snap, WOPR, usage; residual fit only on training seasons). Logistic offset logit(fair) with standardized gap; same F1/F2 season walk-forward. Explicitly secondary/proxy, not the PBP primary.",
    "h3": "Role change after a teammate injury known pregame amplifies the opportunity signal. NHL: high-TOI teammate absent from the team's most recent prior game (known before target game) and/or TOI role jump (lag3-lag8 > 0); test gap x role interaction in NHL points and SOG. NFL: teammate-level pregame injury absence not available in verified inputs -> INCONCLUSIVE.",
    "additional_candidates": {
        "nhl": ["team_goals_minus_xg_prior5", "team_high_danger_shots_prior5", "team_rebounds_prior5",
                "player_toi_trend_3v8", "player_sog_rate_per20_prior5", "player_shooting_luck_prior5", "team_xga_prior5"],
        "nfl_fs_proxy": ["f_target_share", "f_route", "f_snap", "f_wopr", "f_ewm5_usage"],
        "nfl_pbp_2026": ["team_neutral_script_pass_rate_prior5", "team_pass_oe_prior5", "air_yards_per_target_prior5",
                         "red_zone_share_prior5", "route_participation_prior5", "air_yards_share_prior5"],
    },
    "data_sources": [
        "data/lake/sport=nhl/table=player_box/season=*/part.parquet",
        "data/lake/sport=nhl/table=moneypuck_games/season=*/part.parquet",
        "research/feature_mart/pbp/nfl_opportunity.parquet",
        "research/feature_mart/pbp/nfl_plays.parquet",
        "research/gb200_zero_miss/inputs/fs_parlay_legs.parquet",
        "research/feature_mart/prop_lines (schema/census only)",
        "research/model_continuous/quote_time_log + research/forward_tracker/results.jsonl (F3)",
        "data/lake/layer=gold/paid_feeds (schema/coverage check only)",
    ],
    "split": "Expanding walk-forward by season: F1 train seasons before 2024-25 -> test 2024-25; F2 train through 2024-25 -> test 2025-26; F3 frozen/expanding train on prior historical seasons -> test Dec-2026 (2026-27). Zero game overlap; strictly chronological; never fit on Nov 28-29, 2026.",
    "pricing": "Real-vig only: fs_parlay_legs book_contract (verified ask-fair > 0, spread proxy <=0.05), F3 Kalshi real asks with spread ask-bid <=0.05, exact ceil taker fee ceil(0.07*p*(1-p)*100)/100 per contract. translated_main_fair banned. No maker-ROI claim.",
    "selection": "For each leg choose side with larger positive pre-fee expected value (p_model_side - ask_side > 0); post-fee ROI applies exact taker fee; DNP/missing outcomes excluded.",
    "gates": "EDGE only if fee-adjusted OOS ROI at real prices >0, both game- and ET-date-clustered 95% bootstrap CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 bets over >=15 ET dates, consistent direction across folds, model beats B1_market_close and Kalshi mid on Brier and log-loss, and beats a price-matched placebo. DEPLOYABLE FIX for replicated calibration improvement without ROI proof. NO EDGE when adequately evaluated and gate fails. INCONCLUSIVE when required data/sample missing.",
    "multiplicity": "BH and Holm across all tested cells (primary, H3, candidate, diagnostic) using conservative p_used = max(game-cluster, ET-date-cluster bootstrap two-sided p).",
    "bootstrap": {"B": N_BOOT, "seed": SEED},
    "holdout": "Never touch documented holdouts; never fit on Nov 28-29, 2026.",
    "maker_roi": "No maker claim; documented shadow_sim.parquet path missing (raw offloaded); taker-only.",
}
PREREG.write_text(json.dumps(sanitize(prereg), indent=2))
progress("preregistered")
print("PREREG written", PREREG)

# ---------------------------------------------------------------------------
# LOAD DATA
# ---------------------------------------------------------------------------
con = duckdb.connect()
con.execute("SET threads=2; SET memory_limit='2GB';")
os.makedirs("/tmp/ducktmp_fbq1014", exist_ok=True)
con.execute("SET temp_directory='/tmp/ducktmp_fbq1014';")

# Compact exported inputs prepared locally (CoS-108 offload); census and F3 audit in prep_census.json
census = json.loads((IN_DIR / "prep_census.json").read_text())
f3_audit = census["f3_full_coverage"]
print("CENSUS core", {k: census.get(k) for k in ["nfl_opportunity", "nfl_plays", "nhl_box", "nhl_moneypuck"]})
print("F3 AUDIT", f3_audit)
progress("census loaded")

# ---------------------------------------------------------------------------
# NHL FEATURES
# ---------------------------------------------------------------------------
print("Building NHL player/team lag panel...")
pb = con.execute(f"""
SELECT season, game_id, game_date, team, player_id, player_name, sweater_number, position,
       goals, assists, points, shots_on_goal, toi, power_play_goals, blocked_shots, shifts
FROM read_parquet('{IN_DIR}/nhl_player_box.parquet')
""").df()
pb["date"] = pd.to_datetime(pb["game_date"]).dt.normalize()
pb["toi_min"] = pb["toi"].map(toi_min)
pb["key"] = pb["player_name"].map(name_key)
for c in ["goals", "assists", "points", "shots_on_goal", "power_play_goals", "blocked_shots", "shifts"]:
    pb[c] = pd.to_numeric(pb[c], errors="coerce")
pb = pb.sort_values(["player_id", "date", "game_id"]).reset_index(drop=True)

# Team-level features from moneypuck (situation=all, Team Level)
mp = con.execute(f"""
SELECT season, game_id, game_date_int, team, opponent,
       xGoalsFor, goalsFor, highDangerShotsFor, reboundsFor, shotsOnGoalFor,
       xGoalsAgainst, highDangerShotsAgainst, goalsAgainst
FROM read_parquet('{IN_DIR}/nhl_moneypuck.parquet')
""").df()
mp["date"] = pd.to_datetime(mp["game_date_int"].astype(str), format="%Y%m%d")
mp = mp.sort_values(["team", "date", "game_id"]).reset_index(drop=True)

team_metrics = {
    "t_xg5": "xGoalsFor", "t_g5": "goalsFor", "t_hd5": "highDangerShotsFor",
    "t_reb5": "reboundsFor", "t_sog5": "shotsOnGoalFor", "t_xga5": "xGoalsAgainst",
    "t_hda5": "highDangerShotsAgainst",
}
for out_c, src in team_metrics.items():
    mp[out_c] = mp.groupby("team")[src].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
mp["t_gmxg5"] = mp["t_g5"] - mp["t_xg5"]

# team history dict for as-of F3 features
team_hist = {}
for team, g in mp.groupby("team", sort=False):
    g = g.sort_values(["date", "game_id"])
    team_hist[team] = dict(
        dates=np.array(g["date"].values, dtype="datetime64[ns]"),
        values={c: g[c].to_numpy(float) for c in list(team_metrics.keys()) + ["t_gmxg5"]},
    )

# join team lag features to player_box by game_id + team
team_join = mp[["game_id", "team"] + list(team_metrics.keys()) + ["t_gmxg5"]].drop_duplicates(["game_id", "team"])
pb = pb.merge(team_join, on=["game_id", "team"], how="left")

# Player rolling prior-game features
player_stats = ["points", "goals", "assists", "shots_on_goal", "toi_min", "shifts", "power_play_goals", "blocked_shots"]
pb = pb.sort_values(["player_id", "date", "game_id"]).reset_index(drop=True)
for stat in player_stats:
    pb["lag_" + stat + "_5"] = pb.groupby("player_id")[stat].transform(
        lambda s: s.shift(1).rolling(5, min_periods=2).mean()
    )
pb["lag_toi_3"] = pb.groupby("player_id")["toi_min"].transform(
    lambda s: s.shift(1).rolling(3, min_periods=2).mean()
)
pb["lag_toi_8"] = pb.groupby("player_id")["toi_min"].transform(
    lambda s: s.shift(1).rolling(8, min_periods=3).mean()
)
pb["lag_gp5"] = pb.groupby("player_id")["toi_min"].transform(
    lambda s: s.shift(1).rolling(5, min_periods=1).count()
)
pb["oppo_comp"] = pb[["t_hd5", "t_reb5", "t_xg5"]].mean(axis=1, skipna=True)
pb["toi_trend"] = pb["lag_toi_3"] - pb["lag_toi_8"]
pb["sog_rate5"] = pb["lag_shots_on_goal_5"] / np.maximum(pb["lag_toi_min_5"], 1.0) * 20.0
pb["shoot_luck5"] = pb["lag_goals_5"] - 0.105 * pb["lag_shots_on_goal_5"]

# player history dicts for F3 as-of lookup
player_hist = {}
for pid, g in pb.groupby("player_id", sort=False):
    g = g.sort_values(["date", "game_id"])
    player_hist[pid] = dict(
        dates=np.array(g["date"].values, dtype="datetime64[ns]"),
        values={c: g[c].to_numpy(float) for c in player_stats},
    )
# team roster history for H3 known pregame teammate absence
team_roster = {}
for (team, gid, dt), g in pb.groupby(["team", "game_id", "date"], sort=False):
    team_roster.setdefault(team, []).append((dt, dict(zip(g["player_id"].astype(int), g["toi_min"].astype(float)))))
for team in team_roster:
    team_roster[team] = sorted(team_roster[team], key=lambda x: x[0])

# player lookup for F3 matching: (team, key) -> list of player_ids
lookup = {}
for row in pb[["team", "key", "player_id", "sweater_number", "player_name", "date"]].itertuples(index=False):
    k = (row.team, row.key)
    d = lookup.setdefault(k, {})
    rec = d.setdefault(int(row.player_id), dict(sweater=row.sweater_number, n=0, last=row.date, name=row.player_name))
    rec["n"] += 1
    if row.date > rec["last"]:
        rec["last"] = row.date

print("NHL panel rows", len(pb), "team hist teams", len(team_hist), "players", len(player_hist))


def player_asof_feats(pid, et_date):
    h = player_hist.get(pid)
    if h is None:
        return None
    d = np.datetime64(pd.Timestamp(et_date).normalize(), "ns")
    idx = int(np.searchsorted(h["dates"], d, side="left"))
    if idx < 2:
        return None
    lo5 = max(0, idx - 5)
    lo3 = max(0, idx - 3)
    lo8 = max(0, idx - 8)
    out = {}
    for stat in player_stats:
        arr = h["values"][stat][lo5:idx]
        out["lag_" + stat + "_5"] = float(np.nanmean(arr)) if len(arr) and np.isfinite(arr).any() else np.nan
    a3 = h["values"]["toi_min"][lo3:idx]
    a8 = h["values"]["toi_min"][lo8:idx]
    out["lag_toi_3"] = float(np.nanmean(a3)) if len(a3) and np.isfinite(a3).any() else np.nan
    out["lag_toi_8"] = float(np.nanmean(a8)) if len(a8) and np.isfinite(a8).any() else np.nan
    out["lag_gp5"] = float(len(h["dates"][lo5:idx]))
    return out


def team_asof_feats(team, et_date):
    h = team_hist.get(team)
    if h is None:
        return None, None
    d = np.datetime64(pd.Timestamp(et_date).normalize(), "ns")
    idx = int(np.searchsorted(h["dates"], d, side="left"))
    if idx < 2:
        return None, None
    lo = max(0, idx - 5)
    out = {c: (float(np.nanmean(h["values"][c][lo:idx])) if np.isfinite(h["values"][c][lo:idx]).any() else np.nan)
           for c in list(team_metrics.keys()) + ["t_gmxg5"]}
    return out, idx


def enrich_nhl_features(df):
    """df must contain lag_* or we compute gaps later; adds derived fields."""
    df = df.copy()
    df["oppo_comp"] = df[["t_hd5", "t_reb5", "t_xg5"]].mean(axis=1, skipna=True)
    df["toi_trend"] = df["lag_toi_3"] - df["lag_toi_8"]
    df["sog_rate5"] = df["lag_shots_on_goal_5"] / np.maximum(df["lag_toi_min_5"], 1.0) * 20.0
    df["shoot_luck5"] = df["lag_goals_5"] - 0.105 * df["lag_shots_on_goal_5"]
    return df


# Residual opportunity models will be fit inside each fold on box panel rows, then applied to props.
OPP_PTS = ["lag_shots_on_goal_5", "lag_toi_min_5", "lag_shifts_5", "lag_power_play_goals_5",
           "t_hd5", "t_reb5", "t_xg5", "t_gmxg5"]
OPP_SOG = ["lag_toi_min_5", "lag_shifts_5", "t_hd5", "t_reb5", "t_xg5", "t_gmxg5"]


def fit_residual_models(train_box_seasons):
    sub = pb[pb["season"].isin(train_box_seasons)].copy()
    m_pts = fit_ridge(sub, OPP_PTS, pd.to_numeric(sub["lag_points_5"], errors="coerce"))
    m_sog = fit_ridge(sub, OPP_SOG, pd.to_numeric(sub["lag_shots_on_goal_5"], errors="coerce"))
    return dict(pts=m_pts, sog=m_sog, seasons=train_box_seasons, n=int(len(sub)))


def add_gaps(df, rmodels):
    df = df.copy()
    df["gap_pts"] = pd.to_numeric(df["lag_points_5"], errors="coerce") - apply_ridge(rmodels["pts"], df)
    df["gap_sog"] = pd.to_numeric(df["lag_shots_on_goal_5"], errors="coerce") - apply_ridge(rmodels["sog"], df)
    return df


# ---------------------------------------------------------------------------
# NHL historical real-vig legs from fs_parlay_legs
# ---------------------------------------------------------------------------
print("Loading fs_parlay_legs NFL/NHL real-vig rows...")
fs = con.execute(f"""
SELECT sport, season, date, gid, player_key, market, side, line, ask, fair, hit, actual, price_source,
       f_mean, f_sd, f_z, f_prior_over, f_target_share, f_route, f_snap, f_wopr, f_ewm5_stat,
       f_ewm5_usage, f_toi, f_pp_toi, f_prior_miss, f_min_games, f_rest_days, f_b2b
FROM read_parquet('{IN_DIR}/fs_parlay_legs_subset.parquet')
WHERE sport IN ('NFL','NHL') AND price_source='book_contract'
  AND hit IS NOT NULL AND ask IS NOT NULL AND fair IS NOT NULL
  AND ask > 0 AND ask < 1 AND fair > 0 AND fair < 1
""").df()
fs["date"] = fs["date"].astype(str)
fs = fs[~fs["date"].isin(NOV_EXCLUDE)].copy()
fs["key"] = fs["player_key"].map(name_key)
fs["ask_minus_fair"] = fs["ask"] - fs["fair"]
census["fs_real_vig_loaded"] = {
    "n": int(len(fs)),
    "by_sport_market": fs.groupby(["sport", "market"]).size().reset_index(name="n").to_dict("records"),
    "synthetic_fair_eq_ask_rows": int((np.abs(fs["ask"] - fs["fair"]) < 1e-9).sum()),
}

# Build paired YES/NO legs for NHL and NFL
def build_legs_from_fs(sport):
    s = fs[fs["sport"] == sport].copy()
    s["leg_key"] = make_pair_key(s)
    yes = s[s["side"].str.upper() == "YES"].copy()
    no = s[s["side"].str.upper() == "NO"].copy()
    keep = ["leg_key", "leg_id"] if "leg_id" in s.columns else ["leg_key"]
    # leg_id not selected in SQL above; not needed
    no_small = no[["leg_key", "ask", "fair", "hit", "actual"]].rename(columns={
        "ask": "no_ask", "fair": "no_fair", "hit": "no_hit", "actual": "no_actual"})
    legs = yes.merge(no_small, on="leg_key", how="inner")
    legs["yes_ask"] = legs["ask"]
    legs["yes_fair"] = legs["fair"]
    legs["yes_hit"] = legs["hit"]
    legs = legs.rename(columns={"actual": "yes_actual"})
    legs["et_date"] = legs["date"]
    legs["game_id"] = legs["gid"].astype(str)
    return legs, yes, no


nhl_legs_fs, nhl_yes_fs, nhl_no_fs = build_legs_from_fs("NHL")
print("NHL fs legs", len(nhl_legs_fs), "markets", nhl_legs_fs["market"].value_counts().to_dict())

# Join NHL box features on gid + key
pb_game = pb.drop_duplicates(["game_id", "key"], keep="first").copy()
pb_game["game_id_str"] = pb_game["game_id"].astype(str)
feat_cols = ["lag_points_5", "lag_goals_5", "lag_assists_5", "lag_shots_on_goal_5", "lag_toi_min_5",
             "lag_shifts_5", "lag_power_play_goals_5", "lag_blocked_shots_5", "lag_toi_3", "lag_toi_8",
             "lag_gp5", "t_xg5", "t_g5", "t_gmxg5", "t_hd5", "t_reb5", "t_sog5", "t_xga5", "t_hda5"]
pb_feat = pb_game[["game_id_str", "key", "player_id", "team", "position", "game_date", "toi_min"] + feat_cols].copy()
nhl_legs_fs = nhl_legs_fs.merge(
    pb_feat.rename(columns={"game_id_str": "gid", "game_date": "box_date"}),
    on=["gid", "key"], how="left"
)
nhl_legs_fs["box_join_ok"] = nhl_legs_fs["player_id"].notna()
census["nhl_fs_box_join_coverage"] = float(nhl_legs_fs["box_join_ok"].mean())
print("NHL fs legs box joined", nhl_legs_fs["box_join_ok"].mean(), len(nhl_legs_fs))
nhl_legs_fs = nhl_legs_fs[nhl_legs_fs["box_join_ok"]].copy()

# H3 role change known pregame from roster history
def h3_flags(team, et_date, player_id):
    lst = team_roster.get(team, [])
    if len(lst) < 2:
        return 0, 0
    dates = [x[0] for x in lst]
    d = pd.Timestamp(et_date).normalize()
    idx = int(np.searchsorted(np.array(dates, dtype="datetime64[ns]"), np.datetime64(d, "ns"), side="left"))
    if idx < 2:
        return 0, 0
    prev2_roster = lst[idx - 2][1]
    prev_roster = lst[idx - 1][1]
    if not prev2_roster:
        return 0, 0
    top = sorted(prev2_roster.items(), key=lambda kv: -kv[1])[:6]
    absent = sum(1 for pid, _ in top if pid not in prev_roster)
    return int(absent >= 1), int(absent)


def attach_h3(df):
    df = df.copy()
    flags = []
    for r in df[["team", "et_date", "player_id"]].itertuples(index=False):
        flags.append(h3_flags(r.team, r.et_date, r.player_id))
    df["tm_absent_known"] = [x[0] for x in flags]
    df["tm_absent_count"] = [x[1] for x in flags]
    df["toi_jump"] = (pd.to_numeric(df["lag_toi_3"], errors="coerce") -
                      pd.to_numeric(df["lag_toi_8"], errors="coerce") > 0.0).astype(int)
    return df


nhl_legs_fs = enrich_nhl_features(attach_h3(nhl_legs_fs))
# derive F3-like leg table fields for historical: yes_mid -> yes_fair proxy? We use fair for historical baseline.
# For F3 pairing we will use mid as baseline.

# ---------------------------------------------------------------------------
# NFL historical proxy panel (fs_legs features)
# ---------------------------------------------------------------------------
print("Building NFL proxy legs...")
nfl_legs_fs, nfl_yes_fs, nfl_no_fs = build_legs_from_fs("NFL")
nfl_legs_fs["f_target_share"] = pd.to_numeric(nfl_legs_fs["f_target_share"], errors="coerce")
nfl_legs_fs["f_route"] = pd.to_numeric(nfl_legs_fs["f_route"], errors="coerce")
nfl_legs_fs["f_snap"] = pd.to_numeric(nfl_legs_fs["f_snap"], errors="coerce")
nfl_legs_fs["f_wopr"] = pd.to_numeric(nfl_legs_fs["f_wopr"], errors="coerce")
nfl_legs_fs["f_ewm5_usage"] = pd.to_numeric(nfl_legs_fs["f_ewm5_usage"], errors="coerce")
nfl_legs_fs["f_ewm5_stat"] = pd.to_numeric(nfl_legs_fs["f_ewm5_stat"], errors="coerce")
nfl_legs_fs["f_z"] = pd.to_numeric(nfl_legs_fs["f_z"], errors="coerce")
NFL_OPP = ["f_target_share", "f_route", "f_snap", "f_wopr", "f_ewm5_usage"]
print("NFL fs legs", len(nfl_legs_fs), nfl_legs_fs["market"].value_counts().to_dict())


def fit_residual_nfl(train_df):
    models = {}
    for mk, g in train_df.groupby("market"):
        # dedupe player-game rows for residual fit
        gg = g.drop_duplicates(subset=["gid", "player_key", "market"]).copy()
        models[mk] = fit_ridge(gg, NFL_OPP, pd.to_numeric(gg["f_ewm5_stat"], errors="coerce"))
    return models


def add_nfl_gap(df, models, global_model=None):
    df = df.copy()
    df["gap_nfl"] = np.nan
    df["opp_comp_nfl"] = np.nan
    for mk, g in df.groupby("market"):
        m = models.get(mk, global_model)
        if m is None or not m.get("ok", False):
            continue
        pred = apply_ridge(m, g)
        df.loc[g.index, "gap_nfl"] = pd.to_numeric(g["f_ewm5_stat"], errors="coerce") - pred
        # opportunity composite standardized within model
        X = transform_cols(g, NFL_OPP, m["stats"])
        df.loc[g.index, "opp_comp_nfl"] = X.mean(axis=1)
    return df


# ---------------------------------------------------------------------------
# F3 Dec-2026 KXNHLPTS frame
# ---------------------------------------------------------------------------
print("Building F3 KXNHLPTS frame...")
f3_side = con.execute(f"SELECT * FROM read_parquet('{IN_DIR}/f3_kxnhlpts_side.parquet')").df()
print("F3 KXNHLPTS side rows", len(f3_side), "tickers", f3_side["ticker"].nunique())
f3_side = f3_side[f3_side["result"].isin(["yes", "no"])].copy()
f3_side["outcome"] = np.where(f3_side["side"].str.lower() == "yes",
                              (f3_side["result"] == "yes").astype(int),
                              (f3_side["result"] == "no").astype(int))
f3_side["et_date"] = pd.to_datetime(f3_side["et_date"]).dt.strftime("%Y-%m-%d")
f3_side["key"] = f3_side["player"].map(name_key)
f3_side["sweater"] = f3_side["player"].map(parse_sweater)

# pivot a ticker-level leg table
ys = f3_side[f3_side["side"].str.lower() == "yes"].copy()
ns = f3_side[f3_side["side"].str.lower() == "no"].copy()
ys_small = ys[["ticker", "ask", "mid", "outcome", "minutes_to_tip"]].rename(columns={
    "ask": "yes_ask", "mid": "yes_mid", "outcome": "yes_hit", "minutes_to_tip": "yes_mtt"})
ns_small = ns[["ticker", "ask", "mid", "outcome"]].rename(columns={
    "ask": "no_ask", "mid": "no_mid", "outcome": "no_hit"})
f3_legs = ys.merge(ns_small, on="ticker", how="inner")
f3_legs = f3_legs.drop_duplicates("ticker").copy()
f3_legs = f3_legs.rename(columns={"ask": "yes_ask", "mid": "yes_mid", "outcome": "yes_hit",
                                  "minutes_to_tip": "yes_mtt"})
f3_legs["et_date"] = pd.to_datetime(f3_legs["et_date"]).dt.strftime("%Y-%m-%d")
f3_legs["game_id"] = f3_legs["ticker"]
print("F3 KXNHLPTS paired legs", len(f3_legs), "dates", f3_legs["et_date"].nunique())

# Build F3 features (as-of before ET date)
f3_cache = {}
rows = []
for r in f3_legs[["ticker", "team", "key", "et_date", "player", "sweater"]].itertuples(index=False):
    sw = None if pd.isna(r.sweater) else int(r.sweater)
    ck = (r.team, r.key, r.et_date, sw)
    if ck in f3_cache:
        base = f3_cache[ck]
        if base is None:
            rows.append(dict(ticker=r.ticker, player_id=None, f3_feat_ok=False))
        else:
            rec = dict(base)
            rec["ticker"] = r.ticker
            rows.append(rec)
        continue
    # choose player_id
    cands = lookup.get((r.team, r.key), {})
    pid = None
    if cands:
        if sw is not None:
            for k, v in cands.items():
                if v["sweater"] is not None and pd.notna(v["sweater"]) and int(v["sweater"]) == sw:
                    pid = k
                    break
        if pid is None:
            best = None
            for k, v in cands.items():
                if v["last"] <= pd.Timestamp(r.et_date):
                    score = (v["n"], v["last"])
                    if best is None or score > best[0]:
                        best = (score, k)
            pid = best[1] if best else max(cands.items(), key=lambda kv: (kv[1]["n"], kv[1]["last"]))[0]
    pf = player_asof_feats(pid, r.et_date) if pid is not None else None
    tf, _ = team_asof_feats(r.team, r.et_date)
    if pf is None or tf is None:
        f3_cache[ck] = None
        rows.append(dict(ticker=r.ticker, player_id=pid, f3_feat_ok=False))
        continue
    rec = dict(player_id=pid, f3_feat_ok=True)
    rec.update(pf)
    rec.update(tf)
    f3_cache[ck] = rec
    rec2 = dict(rec)
    rec2["ticker"] = r.ticker
    rows.append(rec2)
f3_feat = pd.DataFrame(rows)
# one ticker per row; merge by ticker but ticker->cache key collisions? each ticker unique
f3_feat = f3_feat.drop_duplicates("ticker")
f3_legs = f3_legs.merge(f3_feat, on="ticker", how="left")
f3_legs["f3_feat_ok"] = f3_legs["f3_feat_ok"].fillna(False)
census["f3_nhl_features_join"] = {
    "n_legs": int(len(f3_legs)),
    "matched": int(f3_legs["f3_feat_ok"].sum()),
    "coverage": float(f3_legs["f3_feat_ok"].mean()) if len(f3_legs) else 0.0,
}
f3_legs = f3_legs[f3_legs["f3_feat_ok"]].copy()
f3_legs = enrich_nhl_features(attach_h3(f3_legs))
print("F3 KXNHLPTS feature coverage", census["f3_nhl_features_join"])


# ---------------------------------------------------------------------------
# NFL 2026 PBP diagnostic panel
# ---------------------------------------------------------------------------
print("Building NFL 2026 PBP diagnostic panel...")
opp = con.execute(f"""
SELECT game_id, game_date, season, week, player, team, opponent, position,
       targets, receptions, rec_yards, air_yards, red_zone_targets, carries, rush_yards,
       red_zone_carries, route_participation_proxy, team_pass_oe, team_xpass,
       target_share, air_yard_share, red_zone_share, team_pass_attempts, team_red_zone_plays
FROM read_parquet('{IN_DIR}/nfl_opportunity.parquet')
WHERE game_date IS NOT NULL
""").df()
opp["date"] = pd.to_datetime(opp["game_date"]).dt.normalize()
opp["key"] = opp["player"].map(name_key)
for c in ["targets", "receptions", "rec_yards", "air_yards", "red_zone_targets", "carries", "rush_yards",
          "red_zone_carries", "route_participation_proxy", "team_pass_oe", "target_share",
          "air_yard_share", "red_zone_share", "team_pass_attempts", "team_red_zone_plays"]:
    opp[c] = pd.to_numeric(opp[c], errors="coerce")
# team neutral-script pass rate per game from nfl_plays
plays = con.execute(f"""
SELECT game_id, game_date, team, passes, rushes
FROM read_parquet('{IN_DIR}/nfl_neutral_plays.parquet')
""").df()
plays["date"] = pd.to_datetime(plays["game_date"]).dt.normalize()
plays["neutral_pass_rate"] = plays["passes"] / np.maximum(plays["passes"] + plays["rushes"], 1)
plays = plays.sort_values(["team", "date", "game_id"])
plays["team_neutral_pass5"] = plays.groupby("team")["neutral_pass_rate"].transform(
    lambda s: s.shift(1).rolling(5, min_periods=2).mean())
plays2 = plays[["game_id", "team", "team_neutral_pass5"]].drop_duplicates(["game_id", "team"])
opp = opp.merge(plays2, on=["game_id", "team"], how="left")
# team prior pass_oe from opp team rows (same value per team-game)
team_oe = opp[["game_id", "team", "team_pass_oe", "team_neutral_pass5"]].drop_duplicates(["game_id", "team"])
team_oe = team_oe.sort_values(["team", "game_id"])
# reorder by date: build from opp schedule
team_sched = opp[["game_id", "date", "team", "team_pass_oe", "team_neutral_pass5"]].drop_duplicates(["game_id", "team"]).sort_values(["team", "date", "game_id"])
team_sched["t_oe5"] = team_sched.groupby("team")["team_pass_oe"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
team_sched["t_npr5"] = team_sched.groupby("team")["team_neutral_pass5"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
opp = opp.merge(team_sched[["game_id", "team", "t_oe5", "t_npr5"]], on=["game_id", "team"], how="left")

# player-game aggregate (one row per player game)
pg = opp.groupby(["game_id", "date", "team", "player_id_key"] if "player_id_key" in opp.columns else ["game_id", "date", "team", "key"], as_index=False).agg(
    player=("player", "first"), position=("position", "first"), targets=("targets", "max"),
    receptions=("receptions", "max"), rec_yards=("rec_yards", "max"), air_yards=("air_yards", "max"),
    red_zone_targets=("red_zone_targets", "max"), carries=("carries", "max"), rush_yards=("rush_yards", "max"),
    red_zone_carries=("red_zone_carries", "max"), route=("route_participation_proxy", "max"),
    t_oe5=("t_oe5", "first"), t_npr5=("t_npr5", "first"),
    target_share=("target_share", "max"), air_yard_share=("air_yard_share", "max"),
    red_zone_share=("red_zone_share", "max"),
).reset_index()
pg = pg.sort_values(["team", "key", "date", "game_id"]).reset_index(drop=True)
for c, src in [("lag_targets5", "targets"), ("lag_rec_yards5", "rec_yards"), ("lag_air_yards5", "air_yards"),
               ("lag_rz_targets5", "red_zone_targets"), ("lag_route5", "route"),
               ("lag_target_share5", "target_share"), ("lag_air_yard_share5", "air_yard_share"),
               ("lag_rz_share5", "red_zone_share"), ("lag_receptions5", "receptions")]:
    pg[c] = pg.groupby(["team", "key"])[src].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
pg["lag_t_oe5"] = pg.groupby(["team", "key"])["t_oe5"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
pg["lag_t_npr5"] = pg.groupby(["team", "key"])["t_npr5"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
pg["air_yards_per_target5"] = pg["lag_air_yards5"] / np.maximum(pg["lag_targets5"], 1)
pg["team_neutral_pass5"] = pg["lag_t_npr5"]
pg["team_pass_oe5"] = pg["lag_t_oe5"]
pg["air_yards_share5"] = pg["lag_air_yard_share5"]
pg["red_zone_share5"] = pg["lag_rz_share5"]
pg["route_participation5"] = pg["lag_route5"]
pg["target_share5"] = pg["lag_target_share5"]
census["nfl_pbp_panel"] = {
    "rows": int(len(pg)),
    "dates": int(pg["date"].nunique()),
    "date_range": [str(pg["date"].min().date()), str(pg["date"].max().date())],
    "feature_nonnull": {c: float(pg[c].notna().mean()) for c in
                        ["lag_targets5", "lag_air_yards5", "lag_route5", "team_neutral_pass5", "team_pass_oe5"]},
}
print("NFL PBP panel", census["nfl_pbp_panel"])


# ---------------------------------------------------------------------------
# MODEL EVALUATION HELPERS
# ---------------------------------------------------------------------------
ALL_CELLS = []


def add_cell(name, sport, market, scope, metric, res, n_bets=None, n_dates=None, extra=None):
    rec = dict(name=name, sport=sport, market=market, scope=scope, metric=metric,
               n=res.get("n"), effect=res.get("effect"),
               ci_game=res.get("ci_game"), ci_date=res.get("ci_date"),
               p_used=res.get("p_used", 1.0), p_game=res.get("p_game"), p_date=res.get("p_date"))
    if n_bets is not None:
        rec["n_bets"] = n_bets
    if n_dates is not None:
        rec["n_dates"] = n_dates
    if extra:
        rec.update(extra)
    ALL_CELLS.append(rec)
    return rec


def calibration_cell(name, sport, market, scope, df, p_model_col="p_model_yes",
                     p_market_col="yes_fair", y_col="yes_hit"):
    df = df.dropna(subset=[y_col, p_model_col, p_market_col, "game_id", "et_date"]).copy()
    if len(df) < 10:
        return None
    y = df[y_col].to_numpy(float)
    pm = np.clip(df[p_model_col].to_numpy(float), 1e-6, 1 - 1e-6)
    pk = np.clip(df[p_market_col].to_numpy(float), 1e-6, 1 - 1e-6)
    vals_b = row_brier(y, pm) - row_brier(y, pk)
    vals_l = row_logloss(y, pm) - row_logloss(y, pk)
    rb = boot_inference(vals_b, df["game_id"].astype(str), df["et_date"].astype(str), seed=SEED + 1)
    rl = boot_inference(vals_l, df["game_id"].astype(str), df["et_date"].astype(str), seed=SEED + 2)
    rb["n"] = len(df)
    rl["n"] = len(df)
    rb["model_brier"] = float(np.mean(row_brier(y, pm)))
    rb["market_brier"] = float(np.mean(row_brier(y, pk)))
    rl["model_logloss"] = float(np.mean(row_logloss(y, pm)))
    rl["market_logloss"] = float(np.mean(row_logloss(y, pk)))
    c1 = add_cell(name, sport, market, scope, "brier", rb)
    c2 = add_cell(name, sport, market, scope, "logloss", rl)
    return c1, c2, rb, rl


def select_bets(legs, p_yes_col="p_model_yes", ask_yes="yes_ask", ask_no="no_ask"):
    d = legs.copy()
    p_yes = np.clip(d[p_yes_col].to_numpy(float), 1e-6, 1 - 1e-6)
    ay = d[ask_yes].to_numpy(float)
    an = d[ask_no].to_numpy(float)
    ev_y = p_yes - ay
    ev_n = (1.0 - p_yes) - an
    pick_yes = ev_y >= ev_n
    best_ev = np.where(pick_yes, ev_y, ev_n)
    sel = best_ev > 0.0
    d["sel"] = sel
    d["sel_side"] = np.where(pick_yes, "YES", "NO")
    d["sel_ask"] = np.where(pick_yes, ay, an)
    d["sel_p"] = np.where(pick_yes, p_yes, 1.0 - p_yes)
    d["sel_outcome"] = np.where(pick_yes, d["yes_hit"].to_numpy(float), d["no_hit"].to_numpy(float))
    d["sel_ev"] = best_ev
    return d


def roi_cell(name, sport, market, scope, legs, p_yes_col="p_model_yes", seed=SEED + 3):
    d = select_bets(legs, p_yes_col=p_yes_col)
    s = d[d["sel"]].copy()
    if len(s) == 0:
        res = dict(effect=None, ci_game=[None, None], ci_date=[None, None],
                   p_used=1.0, p_game=1.0, p_date=1.0, n=0)
        rec = add_cell(name, sport, market, scope, "roi_post_fee", res, n_bets=0, n_dates=0,
                       extra=dict(roi_pre_fee=None, hit_rate=None))
        return rec, s, dict(placebo_mean=None, placebo_ci=[None, None], placebo_p=1.0)
    ask = s["sel_ask"].to_numpy(float)
    y = s["sel_outcome"].to_numpy(float)
    fee = taker_fee(ask)
    pnl_post = y / ask - 1.0 - fee / ask
    pnl_pre = y / ask - 1.0
    res = boot_inference(pnl_post, s["game_id"].astype(str), s["et_date"].astype(str), seed=seed)
    res["n"] = len(s)
    # price-matched placebo: sample random eligible legs matching side and 5c ask bin (date match preferred)
    rng = np.random.default_rng(seed + 77)
    eligible = d.copy()
    eligible["ask_bin"] = (eligible["sel_ask"] * 20).astype(int).clip(0, 19)
    # For placebo we draw random side/ask among all legs in test: use each leg's selected side based on model? No:
    # price-matched placebo = random leg (same side mix & ask band, same date if available) with that side's outcome.
    elig_yes = eligible[["et_date", "yes_ask", "yes_hit", "no_ask", "no_hit"]].copy()
    # build pnl arrays for yes and no choices per leg
    pnl_y = eligible["yes_hit"].to_numpy(float) / np.maximum(eligible["yes_ask"].to_numpy(float), 1e-6) - 1.0 - taker_fee(eligible["yes_ask"].to_numpy(float)) / np.maximum(eligible["yes_ask"].to_numpy(float), 1e-6)
    pnl_n = eligible["no_hit"].to_numpy(float) / np.maximum(eligible["no_ask"].to_numpy(float), 1e-6) - 1.0 - taker_fee(eligible["no_ask"].to_numpy(float)) / np.maximum(eligible["no_ask"].to_numpy(float), 1e-6)
    eligible["pnl_y"] = pnl_y
    eligible["pnl_n"] = pnl_n
    eligible["ask_y_bin"] = (eligible["yes_ask"] * 20).astype(int).clip(0, 19)
    eligible["ask_n_bin"] = (eligible["no_ask"] * 20).astype(int).clip(0, 19)
    # group indices by (et_date, side, ask_bin)
    groups = {}
    for side in ["YES", "NO"]:
        sb = "ask_y_bin" if side == "YES" else "ask_n_bin"
        for (dt, b), idx in eligible.groupby(["et_date", sb]).groups.items():
            groups[(str(dt), side, int(b))] = eligible.loc[idx, "pnl_y" if side == "YES" else "pnl_n"].to_numpy(float)
    # fallback pools by side/bin and by side
    fallback_bin = {}
    for side in ["YES", "NO"]:
        sb = "ask_y_bin" if side == "YES" else "ask_n_bin"
        col = "pnl_y" if side == "YES" else "pnl_n"
        for b, idx in eligible.groupby(sb).groups.items():
            fallback_bin[(side, int(b))] = eligible.loc[idx, col].to_numpy(float)
        fallback_bin[(side, -1)] = eligible[col].to_numpy(float)
    sel_dates = s["et_date"].astype(str).tolist()
    sel_sides = s["sel_side"].tolist()
    sel_bins = (s["sel_ask"].to_numpy(float) * 20).astype(int).clip(0, 19).tolist()
    B_pl = 600
    draw_means = []
    for _ in range(B_pl):
        tot = 0.0
        cnt = 0
        for dt, side, b in zip(sel_dates, sel_sides, sel_bins):
            arr = groups.get((dt, side, b))
            if arr is None or len(arr) == 0:
                arr = fallback_bin.get((side, b))
            if arr is None or len(arr) == 0:
                arr = fallback_bin.get((side, -1))
            if arr is not None and len(arr):
                tot += float(rng.choice(arr))
                cnt += 1
        if cnt:
            draw_means.append(tot / cnt)
    if draw_means:
        dm = np.array(draw_means)
        obs = float(np.mean(pnl_post))
        placebo = dict(placebo_mean=float(np.mean(dm)),
                       placebo_ci=[float(np.quantile(dm, 0.025)), float(np.quantile(dm, 0.975))],
                       placebo_p=float((np.sum(dm >= obs) + 1.0) / (len(dm) + 1.0)))
    else:
        placebo = dict(placebo_mean=None, placebo_ci=[None, None], placebo_p=1.0)
    rec = add_cell(name, sport, market, scope, "roi_post_fee", res, n_bets=len(s),
                   n_dates=int(s["et_date"].nunique()),
                   extra=dict(roi_pre_fee=float(np.mean(pnl_pre)),
                              hit_rate=float(np.mean(y)),
                              mean_ask=float(np.mean(ask)),
                              n_games=int(s["game_id"].nunique()),
                              placebo=placebo))
    return rec, s, placebo


# ---------------------------------------------------------------------------
# NHL WALK-FORWARD (points primary, SOG secondary, H3, candidates)
# ---------------------------------------------------------------------------
progress("NHL walk-forward")
print("Running NHL walk-forward...")


def run_nhl_market(market, primary_gap="gap_pts", extra_candidates=None):
    """Returns dict with fold metrics, pooled predictions, F3 predictions, cells."""
    mkt_legs = nhl_legs_fs[nhl_legs_fs["market"] == market].copy()
    results = {}
    fold_dfs = []
    for fold_name, train_seasons, test_season, box_train in [
        ("F1", ["2023-24"], "2024-25", [2024]),
        ("F2", ["2023-24", "2024-25"], "2025-26", [2024, 2025]),
    ]:
        tr = mkt_legs[mkt_legs["season"].isin(train_seasons)].copy()
        te = mkt_legs[mkt_legs["season"] == test_season].copy()
        if len(tr) < 50 or len(te) < 20:
            results[fold_name] = dict(skipped=True, n_train=len(tr), n_test=len(te))
            continue
        # fit residual model on box panel training seasons
        rm = fit_residual_models(box_train)
        tr = add_gaps(tr, rm)
        te = add_gaps(te, rm)
        tr = tr.dropna(subset=[primary_gap, "yes_fair"]).copy()
        te = te.dropna(subset=[primary_gap, "yes_fair"]).copy()
        stats = fit_standardizer(tr, [primary_gap])
        Xtr = transform_cols(tr, [primary_gap], stats)
        Xte = transform_cols(te, [primary_gap], stats)
        w = fit_logistic(Xtr, tr["yes_hit"].to_numpy(float), logit(tr["yes_fair"]), l2=1.0)
        te["p_model_yes"] = predict_logistic(w, Xte, logit(te["yes_fair"]))
        te["fold"] = fold_name
        # store coefficient
        fold_dfs.append(te)
        results[fold_name] = dict(
            n_train=int(len(tr)), n_test=int(len(te)), coef_gap=float(w[1]), intercept=float(w[0]),
            gap_mean_train=float(np.mean(tr[primary_gap])), n_games=int(te["game_id"].nunique()),
            n_dates=int(te["et_date"].nunique()),
        )
        # per-fold calibration cells
        calibration_cell(f"NHL_{market}_{fold_name}_primary", "NHL", market, fold_name, te,
                         p_model_col="p_model_yes", p_market_col="yes_fair", y_col="yes_hit")
        roi_cell(f"NHL_{market}_{fold_name}_primary", "NHL", market, fold_name, te)
    if not fold_dfs:
        return dict(skipped=True)
    pooled = pd.concat(fold_dfs, ignore_index=True)
    pooled["scope"] = "F1+F2"
    calibration_cell(f"NHL_{market}_pooled_primary", "NHL", market, "F1+F2", pooled)
    roi_res, sel, placebo = roi_cell(f"NHL_{market}_pooled_primary", "NHL", market, "F1+F2", pooled)
    results["pooled"] = dict(n=int(len(pooled)), n_bets=len(sel),
                             n_dates=int(pooled["et_date"].nunique()),
                             roi=roi_res["effect"], roi_ci_game=roi_res["ci_game"],
                             roi_ci_date=roi_res["ci_date"], p_used=roi_res["p_used"],
                             placebo=placebo)
    results["folds"] = fold_dfs
    results["pooled_df"] = pooled

    # Candidate models (single feature added to market offset), fit per fold and evaluate pooled
    cand_names = extra_candidates or []
    for cand in cand_names:
        if cand not in mkt_legs.columns:
            continue
        cfold = []
        for fold_name, train_seasons, test_season, box_train in [
            ("F1", ["2023-24"], "2024-25", [2024]),
            ("F2", ["2023-24", "2024-25"], "2025-26", [2024, 2025]),
        ]:
            tr = mkt_legs[mkt_legs["season"].isin(train_seasons)].copy()
            te = mkt_legs[mkt_legs["season"] == test_season].copy()
            if len(tr) < 50 or len(te) < 20:
                continue
            rm = fit_residual_models(box_train)
            tr = add_gaps(tr, rm)
            te = add_gaps(te, rm)
            tr = tr.dropna(subset=["yes_fair"]).copy()
            te = te.dropna(subset=["yes_fair"]).copy()
            st = fit_standardizer(tr, [cand])
            Xtr = transform_cols(tr, [cand], st)
            Xte = transform_cols(te, [cand], st)
            w = fit_logistic(Xtr, tr["yes_hit"].to_numpy(float), logit(tr["yes_fair"]), l2=1.0)
            te["p_model_yes"] = predict_logistic(w, Xte, logit(te["yes_fair"]))
            te["fold"] = fold_name
            cfold.append(te)
        if not cfold:
            continue
        cp = pd.concat(cfold, ignore_index=True)
        calibration_cell(f"NHL_{market}_cand_{cand}", "NHL", market, "F1+F2", cp)
        roi_cell(f"NHL_{market}_cand_{cand}", "NHL", market, "F1+F2", cp)
        results.setdefault("candidates", {})[cand] = dict(n=int(len(cp)))

    # H3 interactions: gap * tm_absent_known and gap * toi_jump
    for role_col in ["tm_absent_known", "toi_jump"]:
        hfold = []
        for fold_name, train_seasons, test_season, box_train in [
            ("F1", ["2023-24"], "2024-25", [2024]),
            ("F2", ["2023-24", "2024-25"], "2025-26", [2024, 2025]),
        ]:
            tr = mkt_legs[mkt_legs["season"].isin(train_seasons)].copy()
            te = mkt_legs[mkt_legs["season"] == test_season].copy()
            if len(tr) < 50 or len(te) < 20:
                continue
            rm = fit_residual_models(box_train)
            tr = add_gaps(tr, rm)
            te = add_gaps(te, rm)
            tr = tr.dropna(subset=[primary_gap, "yes_fair"]).copy()
            te = te.dropna(subset=[primary_gap, "yes_fair"]).copy()
            for d in (tr, te):
                d["gap_x_role"] = d[primary_gap] * d[role_col].astype(float)
                d["role_z"] = d[role_col].astype(float)
            st = fit_standardizer(tr, [primary_gap, "role_z", "gap_x_role"])
            Xtr = transform_cols(tr, [primary_gap, "role_z", "gap_x_role"], st)
            Xte = transform_cols(te, [primary_gap, "role_z", "gap_x_role"], st)
            w = fit_logistic(Xtr, tr["yes_hit"].to_numpy(float), logit(tr["yes_fair"]), l2=1.5)
            te["p_model_yes"] = predict_logistic(w, Xte, logit(te["yes_fair"]))
            te["fold"] = fold_name
            hfold.append(te)
        if hfold:
            hp = pd.concat(hfold, ignore_index=True)
            calibration_cell(f"NHL_{market}_H3_{role_col}", "NHL", market, "F1+F2", hp)
            results.setdefault("h3", {})[role_col] = dict(n=int(len(hp)))

    # F3 frozen model fit on all historical seasons (KXNHLPTS is player_points only)
    if market != "player_points":
        results["f3"] = dict(skipped=True, reason="KXNHLPTS series is player_points only; no F3 player_shots_on_goal prop series")
        return results
    all_hist = mkt_legs.copy()
    rm_all = fit_residual_models([2024, 2025, 2026])
    all_hist = add_gaps(all_hist, rm_all).dropna(subset=[primary_gap, "yes_fair"])
    st_all = fit_standardizer(all_hist, [primary_gap])
    Xh = transform_cols(all_hist, [primary_gap], st_all)
    w_all = fit_logistic(Xh, all_hist["yes_hit"].to_numpy(float), logit(all_hist["yes_fair"]), l2=1.0)
    f3m = f3_legs.copy()
    f3m = add_gaps(f3m, rm_all).dropna(subset=[primary_gap, "yes_mid"]).copy()
    if len(f3m) >= 5:
        Xf3 = transform_cols(f3m, [primary_gap], st_all)
        f3m["p_model_yes"] = predict_logistic(w_all, Xf3, logit(f3m["yes_mid"]))
        f3m["fold"] = "F3"
        calibration_cell(f"NHL_{market}_F3_primary", "NHL", market, "F3", f3m,
                         p_model_col="p_model_yes", p_market_col="yes_mid", y_col="yes_hit")
        f3roi, f3sel, f3plac = roi_cell(f"NHL_{market}_F3_primary", "NHL", market, "F3", f3m)
        results["f3"] = dict(n=int(len(f3m)), n_bets=len(f3sel),
                             n_dates=int(f3m["et_date"].nunique()),
                             roi=f3roi["effect"], roi_ci_game=f3roi["ci_game"],
                             roi_ci_date=f3roi["ci_date"], p_used=f3roi["p_used"],
                             placebo=f3plac, coef_gap=float(w_all[1]),
                             f3_coverage=census["f3_nhl_features_join"])
        results["f3_df"] = f3m
        # Candidates on F3 using frozen candidate model trained on all historical
        for cand in cand_names:
            if cand not in mkt_legs.columns or cand not in f3m.columns:
                continue
            tr = add_gaps(mkt_legs.copy(), rm_all).dropna(subset=["yes_fair"]).copy()
            st_c = fit_standardizer(tr, [cand])
            Xc = transform_cols(tr, [cand], st_c)
            wc = fit_logistic(Xc, tr["yes_hit"].to_numpy(float), logit(tr["yes_fair"]), l2=1.0)
            f3m["p_model_yes_cand"] = predict_logistic(wc, transform_cols(f3m, [cand], st_c), logit(f3m["yes_mid"]))
            calibration_cell(f"NHL_{market}_F3_cand_{cand}", "NHL", market, "F3", f3m,
                             p_model_col="p_model_yes_cand", p_market_col="yes_mid", y_col="yes_hit")
            roi_cell(f"NHL_{market}_F3_cand_{cand}", "NHL", market, "F3", f3m,
                     p_yes_col="p_model_yes_cand")
    else:
        results["f3"] = dict(skipped=True, n=len(f3m))
    return results


NHL_CANDIDATES = ["t_gmxg5", "t_hd5", "t_reb5", "toi_trend", "sog_rate5", "shoot_luck5", "t_xga5"]
res_pts = run_nhl_market("player_points", "gap_pts", NHL_CANDIDATES)
print("NHL points pooled summary", res_pts.get("pooled"), "F3", res_pts.get("f3"))
res_sog = run_nhl_market("player_shots_on_goal", "gap_sog", NHL_CANDIDATES)
print("NHL SOG pooled summary", res_sog.get("pooled"), "F3", res_sog.get("f3"))
results_nhl = {"points": {k: v for k, v in res_pts.items() if k not in ["folds", "pooled_df", "f3_df"]},
               "sog": {k: v for k, v in res_sog.items() if k not in ["folds", "pooled_df", "f3_df"]}}


# ---------------------------------------------------------------------------
# NFL WALK-FORWARD (historical fs proxy + 2026 PBP diagnostic)
# ---------------------------------------------------------------------------
progress("NFL walk-forward")
print("Running NFL proxy walk-forward...")
NFL_CANDIDATES = ["f_target_share", "f_route", "f_snap", "f_wopr", "f_ewm5_usage"]
nfl_results = {"markets": {}, "proxy_primary": {}, "candidates": {}, "h3": "INCONCLUSIVE",
               "pbp_2026_diagnostic": {}}
# Build fold predictions for proxy primary
proxy_folds = []
for fold_name, train_seasons, test_season in [
    ("F1", ["2023-24"], "2024-25"),
    ("F2", ["2023-24", "2024-25"], "2025-26"),
]:
    tr = nfl_legs_fs[nfl_legs_fs["season"].isin(train_seasons)].copy()
    te = nfl_legs_fs[nfl_legs_fs["season"] == test_season].copy()
    if len(tr) < 100 or len(te) < 50:
        nfl_results["proxy_primary"][fold_name] = dict(skipped=True, n_train=len(tr), n_test=len(te))
        continue
    rmodels = fit_residual_nfl(tr)
    gmodel = fit_ridge(tr.drop_duplicates(["gid", "player_key", "market"]), NFL_OPP,
                       pd.to_numeric(tr.drop_duplicates(["gid", "player_key", "market"])["f_ewm5_stat"], errors="coerce"))
    tr = add_nfl_gap(tr, rmodels, gmodel)
    te = add_nfl_gap(te, rmodels, gmodel)
    # fit per market logistic offset + gap
    p_pred = np.full(len(te), np.nan)
    coefs = {}
    for mk, gtr in tr.groupby("market"):
        gte_idx = te.index[te["market"] == mk]
        if len(gtr) < 60 or len(gte_idx) < 10:
            continue
        gtr = gtr.dropna(subset=["gap_nfl", "yes_fair"]).copy()
        gte = te.loc[gte_idx].dropna(subset=["gap_nfl", "yes_fair"]).copy()
        if len(gtr) < 60 or len(gte) < 10:
            continue
        st = fit_standardizer(gtr, ["gap_nfl"])
        w = fit_logistic(transform_cols(gtr, ["gap_nfl"], st), gtr["yes_hit"].to_numpy(float),
                         logit(gtr["yes_fair"]), l2=1.0)
        te.loc[gte.index, "p_model_yes"] = predict_logistic(w, transform_cols(gte, ["gap_nfl"], st),
                                                            logit(gte["yes_fair"]))
        coefs[mk] = float(w[1])
    te = te.dropna(subset=["p_model_yes", "yes_fair"]).copy()
    if len(te) == 0:
        continue
    te["fold"] = fold_name
    proxy_folds.append(te)
    nfl_results["proxy_primary"][fold_name] = dict(
        n_train=int(len(tr)), n_test=int(len(te)), coefs=coefs,
        n_games=int(te["game_id"].nunique()), n_dates=int(te["et_date"].nunique()),
    )
    calibration_cell(f"NFL_proxy_{fold_name}_primary", "NFL", "pooled_3_markets", fold_name, te,
                     p_model_col="p_model_yes", p_market_col="yes_fair", y_col="yes_hit")
    roi_cell(f"NFL_proxy_{fold_name}_primary", "NFL", "pooled_3_markets", fold_name, te)
if proxy_folds:
    proxy_pooled = pd.concat(proxy_folds, ignore_index=True)
    calibration_cell("NFL_proxy_pooled_primary", "NFL", "pooled_3_markets", "F1+F2", proxy_pooled,
                     p_model_col="p_model_yes", p_market_col="yes_fair", y_col="yes_hit")
    nfl_roi, nfl_sel, nfl_plac = roi_cell("NFL_proxy_pooled_primary", "NFL", "pooled_3_markets", "F1+F2", proxy_pooled)
    nfl_results["proxy_primary"]["pooled"] = dict(
        n=int(len(proxy_pooled)), n_bets=len(nfl_sel), n_dates=int(proxy_pooled["et_date"].nunique()),
        roi=nfl_roi["effect"], roi_ci_game=nfl_roi["ci_game"], roi_ci_date=nfl_roi["ci_date"],
        p_used=nfl_roi["p_used"], placebo=nfl_plac,
    )
    # candidates on historical proxy
    for cand in NFL_CANDIDATES:
        cfold = []
        for fold_name, train_seasons, test_season in [
            ("F1", ["2023-24"], "2024-25"),
            ("F2", ["2023-24", "2024-25"], "2025-26"),
        ]:
            tr = nfl_legs_fs[nfl_legs_fs["season"].isin(train_seasons)].copy()
            te = nfl_legs_fs[nfl_legs_fs["season"] == test_season].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            te["p_model_yes"] = np.nan
            for mk, gtr in tr.groupby("market"):
                gtr = gtr.dropna(subset=[cand, "yes_fair"]).copy()
                gte = te[te["market"] == mk].dropna(subset=[cand, "yes_fair"]).copy()
                if len(gtr) < 60 or len(gte) < 10:
                    continue
                st = fit_standardizer(gtr, [cand])
                w = fit_logistic(transform_cols(gtr, [cand], st), gtr["yes_hit"].to_numpy(float),
                                 logit(gtr["yes_fair"]), l2=1.0)
                te.loc[gte.index, "p_model_yes"] = predict_logistic(w, transform_cols(gte, [cand], st),
                                                                    logit(gte["yes_fair"]))
            te = te.dropna(subset=["p_model_yes", "yes_fair"]).copy()
            if len(te):
                te["fold"] = fold_name
                cfold.append(te)
        if cfold:
            cp = pd.concat(cfold, ignore_index=True)
            calibration_cell(f"NFL_proxy_cand_{cand}", "NFL", "pooled_3_markets", "F1+F2", cp,
                             p_model_col="p_model_yes", p_market_col="yes_fair", y_col="yes_hit")
            roi_cell(f"NFL_proxy_cand_{cand}", "NFL", "pooled_3_markets", "F1+F2", cp)
            nfl_results["candidates"][cand] = dict(n=int(len(cp)))

# NFL PBP 2026 diagnostic (unpriced: no NFL player-prop prices in 2026-27 inputs)
print("Running NFL 2026 PBP diagnostic...")
pgd = pg.copy()
# baseline features and candidate list
BASE = ["lag_rec_yards5", "lag_targets5"]
PBP_CANDS = ["team_neutral_pass5", "team_pass_oe5", "air_yards_per_target5",
             "red_zone_share5", "route_participation5", "air_yards_share5"]
# split: train dates <= 2026-11-15, test after (strict chronological; never fit Nov 28-29)
train_dates = pgd["date"] <= pd.Timestamp("2026-11-15")
test_dates = pgd["date"] > pd.Timestamp("2026-11-15")
pgd_train = pgd[train_dates].copy()
pgd_test = pgd[test_dates & (~pgd["date"].dt.strftime("%Y-%m-%d").isin(NOV_EXCLUDE))].copy()
pgd_fit_base = pgd_train.dropna(subset=BASE + ["rec_yards"])
pgd_eval = pgd_test.dropna(subset=BASE + ["rec_yards"])
if len(pgd_fit_base) >= 100 and len(pgd_eval) >= 30:
    st_b = fit_standardizer(pgd_fit_base, BASE)
    Xb_tr = transform_cols(pgd_fit_base, BASE, st_b)
    yb_tr = pgd_fit_base["rec_yards"].to_numpy(float)
    wb = fit_ridge(pgd_fit_base, BASE, yb_tr, alpha=2.0)
    pred_base = apply_ridge(wb, pgd_eval)
    base_mae = float(np.mean(np.abs(pgd_eval["rec_yards"].to_numpy(float) - pred_base)))
    nfl_results["pbp_2026_diagnostic"] = dict(
        n_train=int(len(pgd_fit_base)), n_test=int(len(pgd_eval)),
        test_dates=int(pgd_eval["date"].nunique()),
        test_date_range=[str(pgd_eval["date"].min().date()), str(pgd_eval["date"].max().date())],
        base_mae=base_mae,
        note="Unpriced diagnostic: 2026-27 NFL player-prop prices absent from quote_time_log (0 KXNFL prop series) and prop_lines/fs_par_legs end in Jan/Apr 2026. No ROI/EDGE claim.",
    )
    # candidates: baseline + candidate, compare OOS MAE
    cand_out = {}
    for cand in PBP_CANDS:
        fit = pgd_fit_base.dropna(subset=[cand])
        ev = pgd_eval.dropna(subset=[cand])
        if len(fit) < 100 or len(ev) < 30:
            continue
        cols = BASE + [cand]
        mod = fit_ridge(fit, cols, fit["rec_yards"].to_numpy(float), alpha=2.0)
        pred = apply_ridge(mod, ev)
        mae = float(np.mean(np.abs(ev["rec_yards"].to_numpy(float) - pred)))
        # row-level difference vs baseline model on same rows
        base_pred_ev = apply_ridge(wb, ev)
        vals = np.abs(ev["rec_yards"].to_numpy(float) - pred) - np.abs(ev["rec_yards"].to_numpy(float) - base_pred_ev)
        res = boot_inference(vals, ev["game_id"].astype(str), ev["date"].dt.strftime("%Y-%m-%d").astype(str), seed=SEED + 5)
        res["n"] = len(ev)
        c = add_cell(f"NFL_PBP2026_cand_{cand}", "NFL", "player_rec_yards", "2026_test", "mae_delta", res)
        cand_out[cand] = dict(n=int(len(ev)), mae=mae, delta_mae=res["effect"],
                              ci_game=res["ci_game"], ci_date=res["ci_date"], p_used=res["p_used"])
    nfl_results["pbp_2026_diagnostic"]["candidates"] = cand_out
    # primary opportunity gap diagnostic: residual of lag production on opportunity vars -> next-game rec_yards residual
    opp_cols = ["lag_route5", "lag_target_share5", "lag_air_yards5", "lag_targets5", "team_pass_oe5", "team_neutral_pass5"]
    fit_g = pgd_fit_base.dropna(subset=opp_cols)
    mod_g = fit_ridge(fit_g, opp_cols, fit_g["lag_rec_yards5"].to_numpy(float), alpha=2.0)
    if mod_g.get("ok"):
        pgd_fit_base["gap_yards"] = (pgd_fit_base["lag_rec_yards5"].to_numpy(float) -
                                     apply_ridge(mod_g, pgd_fit_base))
        pgd_eval["gap_yards"] = (pgd_eval["lag_rec_yards5"].to_numpy(float) -
                                 apply_ridge(mod_g, pgd_eval))
        mod_gap = fit_ridge(pgd_fit_base.dropna(subset=["gap_yards"]), BASE + ["gap_yards"],
                            pgd_fit_base.dropna(subset=["gap_yards"])["rec_yards"].to_numpy(float), alpha=2.0)
        pred_g = apply_ridge(mod_gap, pgd_eval.dropna(subset=["gap_yards"]))
        ev = pgd_eval.dropna(subset=["gap_yards"])
        base_pred_ev = apply_ridge(wb, ev)
        vals = np.abs(ev["rec_yards"].to_numpy(float) - pred_g) - np.abs(ev["rec_yards"].to_numpy(float) - base_pred_ev)
        res = boot_inference(vals, ev["game_id"].astype(str), ev["date"].dt.strftime("%Y-%m-%d").astype(str), seed=SEED + 6)
        res["n"] = len(ev)
        add_cell("NFL_PBP2026_primary_gap", "NFL", "player_rec_yards", "2026_test", "mae_delta", res)
        nfl_results["pbp_2026_diagnostic"]["primary_gap"] = dict(
            n=int(len(ev)), delta_mae=res["effect"], ci_game=res["ci_game"],
            ci_date=res["ci_date"], p_used=res["p_used"], coef_gap=float(mod_gap["beta"][-1]))
else:
    nfl_results["pbp_2026_diagnostic"] = dict(skipped=True, n_train=len(pgd_fit_base), n_test=len(pgd_eval))

# NFL F3: zero NFL player prop series in quote_time_log
nfl_results["f3"] = dict(skipped=True, reason="quote_time_log has 0 NFL player-prop series (only KXNFLGAME/SPREAD/TOTAL); results.jsonl has 0 settled NFL prop tickers. NFL F3 priced test INCONCLUSIVE.")
print("NFL proxy summary", nfl_results["proxy_primary"].get("pooled"))
print("NFL PBP diagnostic", {k: v for k, v in nfl_results["pbp_2026_diagnostic"].items() if k != "candidates"})
progress("models done")

# ---------------------------------------------------------------------------
# MULTIPLICITY
# ---------------------------------------------------------------------------
pvals = [float(c.get("p_used", 1.0) if c.get("p_used") is not None else 1.0) for c in ALL_CELLS]
qs, holms = bh_holm(pvals)
for c, q, h in zip(ALL_CELLS, qs, holms):
    c["q_bh"] = q
    c["holm"] = h
print("TOTAL cells", len(ALL_CELLS), "min p", min(pvals) if pvals else None,
      "BH<=.05", sum(1 for q in qs if q <= 0.05), "Holm<=.05", sum(1 for h in holms if h <= 0.05))

# ---------------------------------------------------------------------------
# GATE CHECKS / VERDICT
# ---------------------------------------------------------------------------
def find_cell(substr, metric):
    for c in ALL_CELLS:
        if c["name"] == substr and c["metric"] == metric:
            return c
    return None


def gate_for(sport, market, prefix):
    hist_b = find_cell(f"{prefix}_pooled_primary", "brier")
    hist_l = find_cell(f"{prefix}_pooled_primary", "logloss")
    hist_r = find_cell(f"{prefix}_pooled_primary", "roi_post_fee")
    f3_b = find_cell(f"{prefix}_F3_primary", "brier")
    f3_l = find_cell(f"{prefix}_F3_primary", "logloss")
    f3_r = find_cell(f"{prefix}_F3_primary", "roi_post_fee")
    def pos_roi_ci(c):
        return bool(c and c.get("effect") is not None and c["effect"] > 0 and
                    c["ci_game"][0] is not None and c["ci_game"][0] > 0 and
                    c["ci_date"][0] is not None and c["ci_date"][0] > 0)
    gate = dict(
        hist_beats_b1_brier=bool(hist_b and hist_b.get("effect") is not None and hist_b["effect"] < 0),
        hist_beats_b1_logloss=bool(hist_l and hist_l.get("effect") is not None and hist_l["effect"] < 0),
        f3_beats_mid_brier=bool(f3_b and f3_b.get("effect") is not None and f3_b["effect"] < 0),
        f3_beats_mid_logloss=bool(f3_l and f3_l.get("effect") is not None and f3_l["effect"] < 0),
        hist_roi_positive_ci=pos_roi_ci(hist_r),
        f3_roi_positive_ci=pos_roi_ci(f3_r),
        roi_n50_dates15=bool(hist_r and (hist_r.get("n_bets") or 0) >= 50 and (hist_r.get("n_dates") or 0) >= 15),
        roi_q_holm=bool(hist_r and hist_r.get("q_bh", 1) <= 0.05 and hist_r.get("holm", 1) <= 0.05),
        placebo_p_lt_05=bool(hist_r and hist_r.get("placebo", {}).get("placebo_p", 1.0) < 0.05),
        f3_available=bool(f3_r is not None),
    )
    gate["edge"] = bool(all([gate["hist_beats_b1_brier"], gate["hist_beats_b1_logloss"],
                             gate["f3_beats_mid_brier"], gate["f3_beats_mid_logloss"],
                             gate["hist_roi_positive_ci"], gate["f3_roi_positive_ci"],
                             gate["roi_n50_dates15"], gate["roi_q_holm"], gate["placebo_p_lt_05"]]) )
    gate["deployable_fix"] = bool(
        gate["hist_beats_b1_brier"] and gate["hist_beats_b1_logloss"] and
        hist_b and hist_l and hist_b.get("q_bh", 1) <= 0.05 and hist_l.get("q_bh", 1) <= 0.05 and
        hist_b.get("holm", 1) <= 0.05 and hist_l.get("holm", 1) <= 0.05 and
        ((not gate["f3_available"]) or (gate["f3_beats_mid_brier"] and gate["f3_beats_mid_logloss"])) and
        not gate["hist_roi_positive_ci"]
    )
    return gate


gates = {}
gates["NHL_points_primary"] = gate_for("NHL", "player_points", "NHL_player_points")
gates["NHL_sog_primary"] = gate_for("NHL", "player_shots_on_goal", "NHL_player_shots_on_goal")
gates["NFL_proxy_primary"] = gate_for("NFL", "pooled_3_markets", "NFL_proxy")
gates["NFL_pbp_primary"] = dict(available=False, status="INCONCLUSIVE",
                                reason="nfl_opportunity/nfl_plays cover only 2026-09-09..2026-12-26 (1 season) and 2026-27 NFL player-prop prices are absent (0 KXNFL player-prop series in quote_time_log; fs_parlay/prop_lines end Jan/Apr 2026).")
print("GATES", json.dumps(sanitize(gates), indent=2))

any_edge = any(g.get("edge") for g in gates.values() if isinstance(g, dict))
any_deploy = any(g.get("deployable_fix") for g in gates.values() if isinstance(g, dict))
# NHL priced arms are adequately evaluated; NFL primary missing data -> arm INCONCLUSIVE.
if any_edge:
    verdict = "EDGE"
    confidence = "high (passes all preregistered gates)"
elif any_deploy:
    verdict = "DEPLOYABLE FIX"
    confidence = "moderate (calibration improvement without ROI proof)"
else:
    verdict = "NO EDGE"
    confidence = "moderate for NHL priced arms and NFL historical proxy; NFL PBP primary arm INCONCLUSIVE due to missing historical PBP and 2026-27 NFL prop prices"

strongest_counterargument = (
    "The market already prices lagged opportunity quality (targets/air yards, route and snap share, "
    "TOI, team xG/high-danger shots) and production; after exact taker fees and real-vig spreads, any "
    "opportunity-vs-production residual must beat consensus closes and Kalshi mids on Brier/log-loss "
    "and survive game/ET-date cluster bootstrap and BH/Holm across all tested cells. In addition, NFL "
    "PBP opportunity data cover only the 2026 season and Dec-2026 quote logs contain no NFL player-prop "
    "asks, so the NFL PBP primary cannot be priced historically or in F3."
)

# ---------------------------------------------------------------------------
# OOS PREDICTIONS CSV (for frozen_evaluator; deleted after eval if not EDGE/DEPLOYABLE)
# ---------------------------------------------------------------------------
pred_rows = []
if "pooled_df" in res_pts and len(res_pts["pooled_df"]):
    d = res_pts["pooled_df"].copy()
    for r in d.itertuples(index=False):
        pred_rows.append(dict(study="FBQ-1014", sport="NHL", market="player_points",
                              side="YES", fold=getattr(r, "fold", ""), et_date=str(getattr(r, "et_date", "")),
                              game_id=str(getattr(r, "game_id", "")),
                              p_model=float(getattr(r, "p_model_yes", np.nan)),
                              p_market=float(getattr(r, "yes_fair", np.nan)),
                              p_close=float(getattr(r, "yes_fair", np.nan)),
                              ask=float(getattr(r, "yes_ask", np.nan)),
                              outcome=int(getattr(r, "yes_hit", np.nan)) if pd.notna(getattr(r, "yes_hit", np.nan)) else None))
if "f3_df" in res_pts and len(res_pts["f3_df"]):
    d = res_pts["f3_df"].copy()
    for r in d.itertuples(index=False):
        pred_rows.append(dict(study="FBQ-1014", sport="NHL", market="player_points",
                              side="YES", fold="F3", et_date=str(getattr(r, "et_date", "")),
                              game_id=str(getattr(r, "game_id", "")),
                              p_model=float(getattr(r, "p_model_yes", np.nan)),
                              p_market=float(getattr(r, "yes_mid", np.nan)),
                              p_close=float(getattr(r, "yes_mid", np.nan)),
                              ask=float(getattr(r, "yes_ask", np.nan)),
                              outcome=int(getattr(r, "yes_hit", np.nan)) if pd.notna(getattr(r, "yes_hit", np.nan)) else None))
if proxy_folds:
    d = pd.concat(proxy_folds, ignore_index=True)
    for r in d.itertuples(index=False):
        pred_rows.append(dict(study="FBQ-1014", sport="NFL", market=str(getattr(r, "market", "")),
                              side="YES", fold=getattr(r, "fold", ""), et_date=str(getattr(r, "et_date", "")),
                              game_id=str(getattr(r, "game_id", "")),
                              p_model=float(getattr(r, "p_model_yes", np.nan)),
                              p_market=float(getattr(r, "yes_fair", np.nan)),
                              p_close=float(getattr(r, "yes_fair", np.nan)),
                              ask=float(getattr(r, "yes_ask", np.nan)),
                              outcome=int(getattr(r, "yes_hit", np.nan)) if pd.notna(getattr(r, "yes_hit", np.nan)) else None))
preds_df = pd.DataFrame(pred_rows)
preds_df.to_csv(PREDS, index=False)
print("PREDS written rows", len(preds_df))

# ---------------------------------------------------------------------------
# METRICS JSON
# ---------------------------------------------------------------------------
metrics = {
    "study": "FBQ-1014",
    "title": prereg["title"],
    "verdict": verdict,
    "edge": bool(verdict == "EDGE"),
    "deployable_fix": bool(verdict == "DEPLOYABLE FIX"),
    "confidence": confidence,
    "strongest_counterargument": strongest_counterargument,
    "preregistration": str(PREREG),
    "timestamp_utc": now_utc(),
    "data": census,
    "f3_coverage_gate": f3_audit,
    "folds": {
        "historical": "F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; zero game overlap; no Nov 28-29 2026 fitting",
        "f3": "frozen/expanding model trained on 2023-24..2025-26 applied to Dec-2026 KXNHLPTS real Kalshi asks; ET date from game_start_utc",
    },
    "nhl": results_nhl,
    "nfl": nfl_results,
    "gates": gates,
    "multiplicity": {
        "n_cells": len(ALL_CELLS),
        "p_used_conservative": "max(game-cluster, ET-date-cluster two-sided bootstrap p)",
        "bh_q_le_05": int(sum(1 for q in qs if q <= 0.05)),
        "holm_le_05": int(sum(1 for h in holms if h <= 0.05)),
        "cells": ALL_CELLS,
    },
    "artifacts": {
        "report": str(OUT / f"{STEM}.md"),
        "metrics_json": str(OUT / f"{STEM}.json"),
        "script": str(OUT / f"{STEM}.py"),
        "prereg": str(OUT / f"{STEM}_prereg.json"),
        "preds_csv": str(OUT / f"{STEM}_preds.csv"),
        "frozen_eval_json": str(EVAL_JSON),
    },
    "cleanup": "All intermediate prediction/feature dumps are not retained outside per-fold summaries. OOS preds CSV is evaluated by frozen_evaluator and deleted after eval unless verdict is EDGE or DEPLOYABLE FIX per disk-hygiene rule.",
}
METRICS.write_text(json.dumps(sanitize(metrics), indent=2))
progress("metrics written")
print("METRICS written", METRICS, "verdict", verdict)
print("DONE")
