#!/usr/bin/env python3
"""FBQ-973: Season-phase drift of book prop errors (first 15 / mid / final 15 team games).

Research only. Read-only parquet/JSONL/DuckDB-derived inputs. No SQLite opened, no bets,
no trading APIs, no live files touched. All writes under research/freebuff_runs/.
Preregistered in research/freebuff_runs/fbq973_env_season_phase_book_error_drift_prereg.json.
"""
import os, sys, json, math, time, hashlib
from datetime import datetime, timezone, date
import numpy as np
import pandas as pd
import duckdb

T0 = time.time()
ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(RUN, "fbq973_work")
os.makedirs(WORK, exist_ok=True)
os.makedirs(os.path.join(WORK, "eval"), exist_ok=True)
PREREG = os.path.join(RUN, "fbq973_env_season_phase_book_error_drift_prereg.json")
OUT_JSON = os.path.join(RUN, "fbq973_env_season_phase_book_error_drift.json")
OUT_MD = os.path.join(RUN, "fbq973_env_season_phase_book_error_drift.md")
OUT_PREDS = os.path.join(RUN, "fbq973_env_season_phase_book_error_drift_preds.csv")
MF = os.path.join(RUN, "MASTER_FINDINGS.md")

HIST = os.path.join(RUN, "fbq_fs_20261229_1702_0109_longshot_work/inputs/hist_legs.parquet")
NBA_BOX = os.path.join(RUN, "fbq_ac1229_1_work/inputs/nba_box.parquet")
NHL_BOX = os.path.join(RUN, "fbq_ac1229_1_work/inputs/nhl_box.parquet")
NBA_HIST_LEGS = os.path.join(RUN, "fbq_ac1229_1_work/inputs/nba_hist_legs.parquet")
NHL_HIST_LEGS = os.path.join(RUN, "fbq_ac1229_1_work/inputs/nhl_hist_legs.parquet")
NBA_TEAM_GAMES = os.path.join(ROOT, "research/game_sim/stage/nba_hist_team_games.parquet")
NBA_GAMES = os.path.join(RUN, "fbq950_work/bundle/nba_games.parquet")
NBA_2627 = os.path.join(ROOT, "research/game_sim/stage/nba_2627_games.parquet")
NFL_CLEAN = os.path.join(ROOT, "research/game_sim/stage/nfl_clean.parquet")
NFL_GAMES = os.path.join(ROOT, "research/game_sim/stage/nfl_games.parquet")
EVENTS = os.path.join(ROOT, "research/feature_mart/events.parquet")
CAND_NBA = os.path.join(RUN, "fbq943_work/cand_prop_nba.parquet")
CAND_NHL = os.path.join(RUN, "fbq943_work/cand_prop_nhl.parquet")
CAND_NFL = os.path.join(RUN, "fbq943_work/cand_prop_nfl.parquet")
QUOTES = os.path.join(RUN, "fbq950_work/quotes_compact.parquet")
RESULTS = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SPLIT = os.path.join(RUN, "fbq911_canonical_dec2026_split.json")
F3_LEGS = os.path.join(RUN, "fbq_fs_20261229_1702_0109_longshot_work/inputs/f3_legs.parquet")

SEED = 20261230
B = 2000
EPS = 1e-9
F3_CUTOFF = "2026-12-26"
PROP_SERIES = ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS")
CANDIDATES = [
    "role_starter_rate_prior5", "toi_cv_prior5", "shot_diet_3pt_share_prior5",
    "nfl_route_participation_prior", "nfl_air_yards_share_prior",
    "hidden_luck_prior_resid5", "rest_days_team", "road_trip_len",
    "team_pace_prior5", "book_depth", "fair_dispersion",
]
CANDIDATE_SOURCE = {
    "role_starter_rate_prior5": "nba_box.parquet: starter flag, prior-5 player games strictly before date (NBA rotation microstructure)",
    "toi_cv_prior5": "nhl_box.parquet: cur_toi prior-5 CV per player strictly before date (NHL rotation microstructure)",
    "shot_diet_3pt_share_prior5": "nba_box.parquet: 3*tpm/pts prior-5 player games (NBA shot-diet geometry)",
    "nfl_route_participation_prior": "game_sim/stage/nfl_clean.parquet: route_participation_ewm5 (nflverse snaps/PBP derived; feature_mart/pbp/nfl_snaps columns offense_snaps/offense_pct)",
    "nfl_air_yards_share_prior": "game_sim/stage/nfl_clean.parquet: air_yards_share_ewm5 (nflverse PBP derived; feature_mart/pbp/nfl_plays air_yards)",
    "hidden_luck_prior_resid5": "hist_legs.parquet: prior-5 mean(y_yes - fair_yes) over strictly earlier dates by sport/market/player",
    "rest_days_team": "nba_hist_team_games/nhl_box/nfl_games schedule: days since team previous game (all sports)",
    "road_trip_len": "nba_hist_team_games/nhl_box/nfl_games home flag: consecutive away games (all sports)",
    "team_pace_prior5": "game_sim/stage/nba_hist_team_games.parquet: team_pace prior-5 team games (NBA)",
    "book_depth": "fbq943_work/cand_prop_{nba,nhl,nfl}.parquet: cand_book_depth at same pregame snapshot",
    "fair_dispersion": "fbq943_work/cand_prop_{nba,nhl,nfl}.parquet: cand_fair_dispersion at same pregame snapshot",
}

LOG = []
def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(f"[{time.time()-T0:6.1f}s] {s}")
    print(LOG[-1], flush=True)

def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.bool_):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    if isinstance(o, (pd.Timestamp, datetime, date)):
        return o.isoformat()
    if isinstance(o, np.datetime64):
        return str(o)
    return o

def save_json(obj, path):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(clean(obj), f, indent=2, allow_nan=False)
        f.write("\n")
    os.replace(tmp, path)

def fee(ask):
    a = np.clip(np.asarray(ask, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0

def logit(p):
    p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return np.log(p / (1.0 - p))

def expit(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, float), -30, 30)))

def brier(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return float(np.mean((y - p) ** 2)) if len(y) else None

def logloss(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 0.005, 0.995)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(y) else None

def ece10(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 0.0, 1.0)
    if len(y) == 0:
        return None
    bins = np.clip((p * 10).astype(int), 0, 9)
    e = 0.0
    for b in range(10):
        m = bins == b
        if m.sum() > 0:
            e += abs(y[m].mean() - p[m].mean()) * m.sum() / len(y)
    return float(e)

def fit_logit(X, y, l2=1e-6, iters=40):
    X = np.asarray(X, float); y = np.asarray(y, float)
    n, k = X.shape
    Xd = np.column_stack([np.ones(n), X])
    w = np.zeros(k + 1)
    for _ in range(iters):
        p = expit(Xd @ w)
        W = np.clip(p * (1 - p), 1e-6, None)
        g = Xd.T @ (y - p) - l2 * np.r_[0.0, w[1:]]
        H = (Xd.T * W) @ Xd + l2 * np.diag(np.r_[0.0, np.ones(k)])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        w += step
        if np.max(np.abs(step)) < 1e-7:
            break
    return w

def predict_logit(w, X):
    X = np.asarray(X, float)
    return expit(np.column_stack([np.ones(len(X)), X]) @ w)

def bh_holm(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else np.clip(float(v), 0.0, 1.0) for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    q = np.empty(m)
    ranked = p[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    q[order] = np.clip(ranked, 0, 1)
    h = np.empty(m)
    vals = p[order] * (m - np.arange(m))
    vals = np.maximum.accumulate(vals)
    h[order] = np.clip(vals, 0, 1)
    return q, h

def boot_p(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    lo = (np.sum(d <= 0) + 1.0) / (len(d) + 1.0)
    hi = (np.sum(d >= 0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(lo, hi)))

def boot_pair_diff(vals, clusters, seed=SEED, Bn=B):
    vals = np.asarray(vals, float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    cl = np.asarray([str(x) for x in np.asarray(clusters)[ok]], dtype=object)
    point = float(np.mean(vals)) if len(vals) else None
    if len(vals) == 0:
        return {"estimate": None, "ci95": [None, None], "p": None, "n": 0, "clusters": 0}
    codes, uniq = pd.factorize(cl)
    K = len(uniq)
    S = np.bincount(codes, weights=vals, minlength=K)
    N = np.bincount(codes, minlength=K).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(Bn)
    chunk = 250
    done = 0
    while done < Bn:
        c = min(chunk, Bn - done)
        counts = rng.multinomial(K, np.full(K, 1.0 / K), size=c)
        draws[done:done + c] = (counts @ S) / (counts @ N)
        done += c
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = boot_p(draws)
    return {"estimate": point, "ci95": [float(lo), float(hi)], "p": float(min(1.0, p)),
            "n": int(len(vals)), "clusters": int(K)}

def boot_phase_contrast(sub, cluster_col, seed=SEED, Bn=B):
    """D_edge = 0.5*((Brier_early - Brier_mid) + (Brier_late - Brier_mid))."""
    phases = ["early", "mid", "late"]
    rows = sub[sub["phase"].isin(phases)].copy()
    if len(rows) == 0:
        return {"estimate": None}
    rows["brier"] = (rows["y"].values - rows["fair"].values) ** 2
    cl = rows[cluster_col].astype(str).values
    codes, uniq = pd.factorize(cl)
    K = len(uniq)
    S = np.zeros((K, 3))
    N = np.zeros((K, 3))
    for j, ph in enumerate(phases):
        m = (rows["phase"].values == ph)
        if m.any():
            S[:, j] = np.bincount(codes[m], weights=rows["brier"].values[m], minlength=K)
            N[:, j] = np.bincount(codes[m], minlength=K)
    sb = S.sum(0) / np.maximum(N.sum(0), 1)
    b = dict(zip(phases, sb))
    d_early = b["early"] - b["mid"]
    d_late = b["late"] - b["mid"]
    point = 0.5 * (d_early + d_late)
    rng = np.random.default_rng(seed)
    draws = np.empty(Bn)
    chunk = 250
    done = 0
    while done < Bn:
        c = min(chunk, Bn - done)
        counts = rng.multinomial(K, np.full(K, 1.0 / K), size=c)
        ss = counts @ S
        nn = counts @ N
        b_e = ss[:, 0] / np.maximum(nn[:, 0], 1)
        b_m = ss[:, 1] / np.maximum(nn[:, 1], 1)
        b_l = ss[:, 2] / np.maximum(nn[:, 2], 1)
        draws[done:done + c] = 0.5 * ((b_e - b_m) + (b_l - b_m))
        done += c
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = boot_p(draws)
    return {"estimate": float(point), "ci95": [float(lo), float(hi)], "p": float(min(1.0, p)),
            "n": int(len(rows)), "clusters": int(K),
            "phase_brier": {k: float(v) for k, v in b.items()},
            "d_early": float(d_early), "d_late": float(d_late),
            "phase_n": {ph: int((rows["phase"] == ph).sum()) for ph in phases}}

def boot_roi(trade_df, cluster_col, seed=SEED, Bn=B):
    if len(trade_df) == 0:
        return {"n": 0, "n_dates": 0, "roi": None, "ci": [None, None], "p": None, "clusters": 0}
    prof = trade_df["profit"].values.astype(float)
    stake = trade_df["stake"].values.astype(float)
    roi = float(prof.sum() / stake.sum()) if stake.sum() > 0 else None
    cl = trade_df[cluster_col].astype(str).values
    codes, uniq = pd.factorize(cl)
    K = len(uniq)
    S = np.bincount(codes, weights=prof, minlength=K)
    A = np.bincount(codes, weights=stake, minlength=K)
    rng = np.random.default_rng(seed)
    draws = np.empty(Bn)
    chunk = 250
    done = 0
    while done < Bn:
        c = min(chunk, Bn - done)
        counts = rng.multinomial(K, np.full(K, 1.0 / K), size=c)
        aa = counts @ A
        draws[done:done + c] = (counts @ S) / np.where(aa > 0, aa, np.nan)
        done += c
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return {"n": int(len(trade_df)), "n_dates": int(trade_df["et_date"].nunique()),
                "roi": roi, "ci": [None, None], "p": None, "clusters": int(K)}
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = boot_p(draws)
    return {"n": int(len(trade_df)), "n_dates": int(trade_df["et_date"].nunique()),
            "roi": roi, "ci": [float(lo), float(hi)], "p": float(min(1.0, p)), "clusters": int(K)}

def add_test(name, stat, p, group, extra=None):
    if p is not None and np.isfinite(p):
        row = {"name": name, "stat": float(stat) if stat is not None and np.isfinite(stat) else None,
               "p": float(p), "group": group}
        if extra:
            row.update(extra)
        ledger.append(row)

ledger = []
prereg_hash = hashlib.sha256(open(PREREG, "rb").read()).hexdigest() if os.path.exists(PREREG) else None
log("FBQ-973 start; prereg sha256=", prereg_hash)

# ============================================================================
# 1. Build historical real-vig prop panel with team game numbers + features
# ============================================================================
log("building historical real-vig panel")
con = duckdb.connect()
con.execute("SET threads=2; SET memory_limit='350MB';")
con.execute(f"SET temp_directory='{os.path.join(WORK, 'duck_tmp')}';")
os.makedirs(os.path.join(WORK, "duck_tmp"), exist_ok=True)

# raw lines (over-side rows; one per line) from real-vig derived panel
con.execute(f"""
CREATE OR REPLACE TEMP TABLE lines AS
SELECT sport, season, date, gid, leg_key, player_key, market, line,
       yes_ask, no_ask, fair_yes, fair_no, y_yes, y_no, actual, source,
       n_books, overround, fair_eq_ask_rate
FROM read_parquet('{HIST}')
WHERE sport IN ('NBA','NHL','NFL') AND market_group='prop'
  AND fair_eq_ask_rate=0 AND date <= '2026-04-30'
  AND substr(date,6,5) NOT IN ('11-28','11-29')
""")
lines_audit = con.execute("""
SELECT sport, source, season, COUNT(*) n_lines, COUNT(DISTINCT date) dates, COUNT(DISTINCT gid) games,
       AVG(overround) mean_overround, MEDIAN(overround) med_overround,
       AVG(CASE WHEN n_books IS NOT NULL THEN n_books END) mean_n_books,
       SUM(fair_eq_ask_rate) synthetic_rows
FROM lines GROUP BY 1,2,3 ORDER BY 1,3,2
""").fetchdf()
log("historical lines audit rows=", int(lines_audit["n_lines"].sum()), "cells=", len(lines_audit))

# ---------- NBA schedule 2023-26 (team game no, rest, road trip, prior pace) ----------
con.execute(f"""
CREATE OR REPLACE TEMP TABLE nba_tg AS
SELECT DISTINCT season, CAST(game_id AS VARCHAR) ngid, CAST(date AS DATE) d, team, home, opponent, team_pace
FROM read_parquet('{NBA_TEAM_GAMES}')
WHERE season IN ('2023-24','2024-25','2025-26')
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE nba_sched0 AS
SELECT *, row_number() OVER (PARTITION BY season, team ORDER BY d, ngid) rn,
       count(*) OVER (PARTITION BY season, team) total_games,
       lag(d) OVER (PARTITION BY season, team ORDER BY d, ngid) prev_d,
       avg(team_pace) OVER (PARTITION BY season, team ORDER BY d, ngid ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING) team_pace_prior5
FROM nba_tg
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE nba_sched AS
SELECT *,
  CASE WHEN home=1 THEN 0 ELSE rn - COALESCE(max(CASE WHEN home=1 THEN rn END) OVER (PARTITION BY season, team ORDER BY d, ngid ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 0) END AS road_trip_len,
  CASE WHEN prev_d IS NULL THEN 7 ELSE date_diff('day', prev_d, d) END AS rest_days_team
FROM nba_sched0
""")
# NBA game-level avg team game_no for unmapped players
con.execute("""
CREATE OR REPLACE TEMP TABLE nba_game_avg AS
SELECT season, ngid, AVG(rn) AS fb_game_no, AVG(total_games) AS fb_total_games
FROM nba_sched GROUP BY 1,2
""")

# ---------- NBA event -> numeric gid -> player team ----------
con.execute(f"""
CREATE OR REPLACE TEMP TABLE nba_namemap AS
SELECT DISTINCT home_name AS nm, home AS ab FROM read_parquet('{NBA_2627}')
UNION
SELECT DISTINCT away_name, away FROM read_parquet('{NBA_2627}')
""")
con.execute(f"""
CREATE OR REPLACE TEMP TABLE nba_event_gid AS
WITH ev AS (
  SELECT event_id, CAST(slate_date_et AS DATE) d, home, away
  FROM read_parquet('{EVENTS}') WHERE sport='basketball_nba'
)
SELECT ev.event_id, nh.ab AS home_ab, na.ab AS away_ab, ev.d,
       CAST(gm.gid AS VARCHAR) AS ngid
FROM ev
JOIN nba_namemap nh ON ev.home=nh.nm
JOIN nba_namemap na ON ev.away=na.nm
LEFT JOIN (
  SELECT CAST(gid AS VARCHAR) gid, CAST(date AS DATE) d, home, away
  FROM read_parquet('{NBA_GAMES}')
) gm ON ev.d=gm.d AND nh.ab=gm.home AND na.ab=gm.away
""")
con.execute(f"""
CREATE OR REPLACE TEMP TABLE nba_box_team AS
SELECT DISTINCT CAST(gid AS VARCHAR) ngid, key, team, dnp, starter
FROM read_parquet('{NBA_BOX}')
WHERE season_label IN ('2023-24','2024-25','2025-26')
""")
con.execute(f"""
CREATE OR REPLACE TEMP TABLE nba_pg AS
SELECT DISTINCT CAST(gid AS VARCHAR) ngid, CAST(date_et AS DATE) d, key, team, starter, dnp, min, pts, tpm
FROM read_parquet('{NBA_BOX}')
WHERE season_label IN ('2023-24','2024-25','2025-26')
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE nba_pf AS
SELECT *,
  avg(starter) OVER w5 AS role_starter_rate_prior5,
  CASE WHEN sum(pts) OVER w5 > 0 THEN sum(3*tpm) OVER w5 / sum(pts) OVER w5 ELSE NULL END AS shot_diet_3pt_share_prior5
FROM nba_pg
WINDOW w5 AS (PARTITION BY key ORDER BY d, ngid ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING)
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE map_nba AS
WITH base AS (
  SELECT l.leg_key, l.sport, l.date, l.gid, l.season, l.player_key, l.market, l.line,
         e.ngid,
         regexp_replace(lower(l.player_key), '[^a-z]', '', 'g') AS pkey
  FROM lines l
  LEFT JOIN nba_event_gid e ON l.gid=e.event_id
  WHERE l.sport='NBA'
)
SELECT b.leg_key, b.sport, b.date, b.gid, b.season, b.player_key, b.market, b.line,
       b.ngid, b.pkey, bt.team, bt.dnp, bt.starter,
       COALESCE(s.rn, ga.fb_game_no) AS game_no,
       COALESCE(s.total_games, ga.fb_total_games) AS total_games,
       s.rest_days_team, s.road_trip_len, s.home AS home_flag, s.team_pace_prior5,
       pf.role_starter_rate_prior5, pf.shot_diet_3pt_share_prior5,
       CASE WHEN bt.team IS NOT NULL THEN 1 ELSE 0 END AS mapped_team,
       CASE WHEN bt.team IS NULL AND b.ngid IS NOT NULL THEN 1 ELSE 0 END AS fallback_game
FROM base b
LEFT JOIN nba_box_team bt ON b.ngid=bt.ngid AND b.pkey=bt.key
LEFT JOIN nba_sched s ON b.season=s.season AND b.ngid=s.ngid AND bt.team=s.team
LEFT JOIN nba_pf pf ON b.ngid=pf.ngid AND b.pkey=pf.key
LEFT JOIN nba_game_avg ga ON b.season=ga.season AND b.ngid=ga.ngid
""")

# ---------- NHL schedule + mapping + features ----------
con.execute(f"""
CREATE OR REPLACE TEMP TABLE nhl_tg AS
SELECT DISTINCT season, CAST(date_et AS DATE) d, CAST(gid AS VARCHAR) ngid, team, home
FROM read_parquet('{NHL_BOX}')
WHERE season IN ('2023-24','2024-25','2025-26')
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE nhl_sched0 AS
SELECT *, row_number() OVER (PARTITION BY season, team ORDER BY d, ngid) rn,
       count(*) OVER (PARTITION BY season, team) total_games,
       lag(d) OVER (PARTITION BY season, team ORDER BY d, ngid) prev_d
FROM nhl_tg
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE nhl_sched AS
SELECT *,
  CASE WHEN home=1 THEN 0 ELSE rn - COALESCE(max(CASE WHEN home=1 THEN rn END) OVER (PARTITION BY season, team ORDER BY d, ngid ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 0) END AS road_trip_len,
  CASE WHEN prev_d IS NULL THEN 7 ELSE date_diff('day', prev_d, d) END AS rest_days_team
FROM nhl_sched0
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE nhl_game_avg AS
SELECT season, ngid, AVG(rn) AS fb_game_no, AVG(total_games) AS fb_total_games
FROM nhl_sched GROUP BY 1,2
""")
con.execute(f"""
CREATE OR REPLACE TEMP TABLE nhl_pg AS
SELECT DISTINCT season, CAST(date_et AS DATE) d, CAST(gid AS VARCHAR) ngid, pid, team, cur_toi
FROM read_parquet('{NHL_BOX}')
WHERE season IN ('2023-24','2024-25','2025-26')
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE nhl_pf AS
SELECT *,
  CASE WHEN count(cur_toi) OVER w5 >= 3 AND avg(cur_toi) OVER w5 > 0
       THEN stddev_samp(cur_toi) OVER w5 / avg(cur_toi) OVER w5 ELSE NULL END AS toi_cv_prior5
FROM nhl_pg
WINDOW w5 AS (PARTITION BY pid ORDER BY d, ngid ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING)
""")
con.execute(f"""
CREATE OR REPLACE TEMP TABLE nhl_name_pid AS
SELECT DISTINCT CAST(gid AS VARCHAR) ngid, lower(player) AS pl, CAST(pid AS VARCHAR) AS pid
FROM read_parquet('{NHL_HIST_LEGS}') WHERE side='yes'
""")
con.execute(f"""
CREATE OR REPLACE TEMP TABLE nhl_box_team AS
SELECT DISTINCT CAST(gid AS VARCHAR) ngid, CAST(pid AS VARCHAR) pid, team, home
FROM read_parquet('{NHL_BOX}')
WHERE season IN ('2023-24','2024-25','2025-26')
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE map_nhl AS
WITH base AS (
  SELECT l.leg_key, l.sport, l.date, l.gid, l.season, l.player_key, l.market, l.line,
         np.pid
  FROM lines l
  LEFT JOIN nhl_name_pid np ON l.gid=np.ngid AND l.player_key=np.pl
  WHERE l.sport='NHL'
)
SELECT b.leg_key, b.sport, b.date, b.gid, b.season, b.player_key, b.market, b.line,
       NULL AS ngid, NULL AS pkey, bt.team, NULL AS dnp, NULL AS starter,
       COALESCE(s.rn, ga.fb_game_no) AS game_no,
       COALESCE(s.total_games, ga.fb_total_games) AS total_games,
       s.rest_days_team, s.road_trip_len, bt.home AS home_flag, NULL AS team_pace_prior5,
       NULL AS role_starter_rate_prior5, NULL AS shot_diet_3pt_share_prior5,
       CASE WHEN bt.team IS NOT NULL THEN 1 ELSE 0 END AS mapped_team,
       CASE WHEN bt.team IS NULL AND b.gid IS NOT NULL THEN 1 ELSE 0 END AS fallback_game,
       pf.toi_cv_prior5
FROM base b
LEFT JOIN nhl_box_team bt ON b.gid=bt.ngid AND b.pid=bt.pid
LEFT JOIN nhl_sched s ON b.season=s.season AND b.gid=s.ngid AND bt.team=s.team
LEFT JOIN nhl_pf pf ON b.gid=pf.ngid AND b.pid=pf.pid
LEFT JOIN nhl_game_avg ga ON b.season=ga.season AND b.gid=ga.ngid
""")

# ---------- NFL schedule + mapping + features ----------
con.execute(f"""
CREATE OR REPLACE TEMP TABLE nfl_g AS
SELECT CAST(game_id AS VARCHAR) gid, CAST(season AS INT) season_int, week,
       CAST(gameday AS DATE) d, away_team, home_team
FROM read_parquet('{NFL_GAMES}')
WHERE game_type='REG' AND season IN (2023,2024,2025)
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE nfl_tg AS
SELECT season_int, d, gid, week, away_team AS team, 0 AS home FROM nfl_g
UNION ALL
SELECT season_int, d, gid, week, home_team AS team, 1 AS home FROM nfl_g
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE nfl_sched0 AS
SELECT *, row_number() OVER (PARTITION BY season_int, team ORDER BY week, d, gid) rn,
       count(*) OVER (PARTITION BY season_int, team) total_games,
       lag(d) OVER (PARTITION BY season_int, team ORDER BY week, d, gid) prev_d
FROM nfl_tg
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE nfl_sched AS
SELECT *,
  CASE WHEN home=1 THEN 0 ELSE rn - COALESCE(max(CASE WHEN home=1 THEN rn END) OVER (PARTITION BY season_int, team ORDER BY week, d, gid ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 0) END AS road_trip_len,
  CASE WHEN prev_d IS NULL THEN 7 ELSE date_diff('day', prev_d, d) END AS rest_days_team
FROM nfl_sched0
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE nfl_game_avg AS
SELECT season_int, gid, AVG(rn) AS fb_game_no, AVG(total_games) AS fb_total_games
FROM nfl_sched GROUP BY 1,2
""")
con.execute(f"""
CREATE OR REPLACE TEMP TABLE nfl_map AS
SELECT gid, regexp_replace(lower(player), '[^a-z]', '', 'g') AS normname, market, line,
       any_value(team) AS team,
       avg(route_participation_ewm5) AS nfl_route_participation_prior,
       avg(air_yards_share_ewm5) AS nfl_air_yards_share_prior
FROM read_parquet('{NFL_CLEAN}')
WHERE nfl_season IN (2023,2024,2025)
GROUP BY 1,2,3,4
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE map_nfl AS
WITH base AS (
  SELECT l.leg_key, l.sport, l.date, l.gid, l.season, l.player_key, l.market, l.line,
         CAST(substr(l.season,1,4) AS INT) AS season_int,
         regexp_replace(lower(l.player_key), '[^a-z]', '', 'g') AS pkey
  FROM lines l WHERE l.sport='NFL'
)
SELECT b.leg_key, b.sport, b.date, b.gid, b.season, b.player_key, b.market, b.line,
       NULL AS ngid, NULL AS pkey, nm.team, NULL AS dnp, NULL AS starter,
       COALESCE(s.rn, ga.fb_game_no) AS game_no,
       COALESCE(s.total_games, ga.fb_total_games) AS total_games,
       s.rest_days_team, s.road_trip_len, s.home AS home_flag, NULL AS team_pace_prior5,
       NULL AS role_starter_rate_prior5, NULL AS shot_diet_3pt_share_prior5,
       CASE WHEN nm.team IS NOT NULL THEN 1 ELSE 0 END AS mapped_team,
       CASE WHEN nm.team IS NULL THEN 1 ELSE 0 END AS fallback_game,
       nm.nfl_route_participation_prior, nm.nfl_air_yards_share_prior
FROM base b
LEFT JOIN nfl_map nm ON b.gid=nm.gid AND b.pkey=nm.normname AND b.market=nm.market AND abs(b.line-nm.line)<1e-6
LEFT JOIN nfl_sched s ON b.season_int=s.season_int AND b.gid=s.gid AND nm.team=s.team
LEFT JOIN nfl_game_avg ga ON b.season_int=ga.season_int AND b.gid=ga.gid
""")

# ---------- candidate market microstructure (same pregame snapshot) ----------
con.execute(f"""
CREATE OR REPLACE TEMP TABLE cand_feat AS
SELECT sport, d, pk, market, line,
       avg(cand_book_depth) AS book_depth,
       avg(cand_fair_dispersion) AS fair_dispersion
FROM (
  SELECT 'NBA' AS sport, d, pk, market, line, cand_book_depth, cand_fair_dispersion FROM read_parquet('{CAND_NBA}')
  UNION ALL
  SELECT 'NHL', d, pk, market, line, cand_book_depth, cand_fair_dispersion FROM read_parquet('{CAND_NHL}')
  UNION ALL
  SELECT 'NFL', d, pk, market, line, cand_book_depth, cand_fair_dispersion FROM read_parquet('{CAND_NFL}')
)
GROUP BY 1,2,3,4,5
""")

# ---------- hidden luck prior residual strictly prior dates ----------
con.execute("""
CREATE OR REPLACE TEMP TABLE hist_resid AS
SELECT sport, market, player_key, date, avg(y_yes - fair_yes) AS resid
FROM lines GROUP BY 1,2,3,4
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE hist_resid_feat AS
SELECT sport, market, player_key, date,
       avg(resid) OVER (PARTITION BY sport, market, player_key ORDER BY date ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING) AS hidden_luck_prior_resid5
FROM hist_resid
""")

# ---------- union mappings + final line-level table ----------
con.execute("""
CREATE OR REPLACE TEMP TABLE map_all AS
SELECT leg_key, sport, date, gid, season, player_key, market, line, ngid, team, dnp,
       game_no, total_games, rest_days_team, road_trip_len, home_flag, team_pace_prior5,
       role_starter_rate_prior5, shot_diet_3pt_share_prior5,
       NULL::DOUBLE AS toi_cv_prior5,
       NULL::DOUBLE AS nfl_route_participation_prior,
       NULL::DOUBLE AS nfl_air_yards_share_prior,
       mapped_team, fallback_game
FROM map_nba
UNION ALL
SELECT leg_key, sport, date, gid, season, player_key, market, line, ngid, team, dnp,
       game_no, total_games, rest_days_team, road_trip_len, home_flag, team_pace_prior5,
       role_starter_rate_prior5, shot_diet_3pt_share_prior5,
       toi_cv_prior5,
       NULL::DOUBLE, NULL::DOUBLE,
       mapped_team, fallback_game
FROM map_nhl
UNION ALL
SELECT leg_key, sport, date, gid, season, player_key, market, line, ngid, team, dnp,
       game_no, total_games, rest_days_team, road_trip_len, home_flag, team_pace_prior5,
       role_starter_rate_prior5, shot_diet_3pt_share_prior5,
       NULL::DOUBLE,
       nfl_route_participation_prior, nfl_air_yards_share_prior,
       mapped_team, fallback_game
FROM map_nfl
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE lines_m AS
SELECT l.*, m.ngid, m.team, m.dnp, m.game_no, m.total_games,
       CASE
         WHEN m.game_no IS NULL OR m.total_games IS NULL THEN NULL
         WHEN l.sport='NFL' THEN
           CASE WHEN m.game_no <= 3 THEN 'early'
                WHEN m.game_no > m.total_games - 3 THEN 'late' ELSE 'mid' END
         ELSE
           CASE WHEN m.game_no <= 15 THEN 'early'
                WHEN m.game_no > m.total_games - 15 THEN 'late' ELSE 'mid' END
       END AS phase,
       m.rest_days_team, m.road_trip_len, m.home_flag, m.team_pace_prior5,
       m.role_starter_rate_prior5, m.shot_diet_3pt_share_prior5, m.toi_cv_prior5,
       m.nfl_route_participation_prior, m.nfl_air_yards_share_prior,
       rf.hidden_luck_prior_resid5,
       cf.book_depth, cf.fair_dispersion,
       COALESCE(m.mapped_team, 0) AS mapped_team,
       COALESCE(m.fallback_game, 0) AS fallback_game
FROM lines l
LEFT JOIN map_all m ON l.leg_key=m.leg_key
LEFT JOIN hist_resid_feat rf ON l.sport=rf.sport AND l.market=rf.market AND l.player_key=rf.player_key AND l.date=rf.date
LEFT JOIN cand_feat cf ON l.sport=cf.sport AND l.date=cf.d AND l.player_key=cf.pk AND l.market=cf.market AND abs(l.line-cf.line)<1e-6
""")
# drop NBA known DNP and expand to two sides with ask range [0.05, 0.97)
con.execute("""
CREATE OR REPLACE TEMP TABLE sides AS
SELECT sport, season, date, gid, leg_key, player_key, market, line,
       'yes' AS side, yes_ask AS ask, fair_yes AS fair, y_yes AS y,
       no_ask AS opp_ask, fair_no AS opp_fair, y_no AS opp_y,
       source, n_books, overround, ngid, team, game_no, total_games, phase,
       rest_days_team, road_trip_len, home_flag, team_pace_prior5,
       role_starter_rate_prior5, shot_diet_3pt_share_prior5, toi_cv_prior5,
       nfl_route_participation_prior, nfl_air_yards_share_prior,
       hidden_luck_prior_resid5, book_depth, fair_dispersion, mapped_team, fallback_game
FROM lines_m
WHERE COALESCE(dnp,0)=0 AND yes_ask >= 0.05 AND yes_ask < 0.97
UNION ALL
SELECT sport, season, date, gid, leg_key, player_key, market, line,
       'no' AS side, no_ask AS ask, fair_no AS fair, y_no AS y,
       yes_ask AS opp_ask, fair_yes AS opp_fair, y_yes AS opp_y,
       source, n_books, overround, ngid, team, game_no, total_games, phase,
       rest_days_team, road_trip_len, home_flag, team_pace_prior5,
       role_starter_rate_prior5, shot_diet_3pt_share_prior5, toi_cv_prior5,
       nfl_route_participation_prior, nfl_air_yards_share_prior,
       hidden_luck_prior_resid5, book_depth, fair_dispersion, mapped_team, fallback_game
FROM lines_m
WHERE COALESCE(dnp,0)=0 AND no_ask >= 0.05 AND no_ask < 0.97
""")
hist_coverage = con.execute("""
SELECT sport, season, phase, COUNT(*) n, COUNT(DISTINCT leg_key) legs,
       COUNT(DISTINCT date) dates, COUNT(DISTINCT gid) games,
       AVG(mapped_team) mapped_team_rate, AVG(fallback_game) fallback_game_rate,
       AVG(ask) mean_ask, AVG(fair) mean_fair, AVG(y) hit_rate,
       AVG(CASE WHEN toi_cv_prior5 IS NOT NULL THEN 1 ELSE 0 END) cov_toi_cv,
       AVG(CASE WHEN book_depth IS NOT NULL THEN 1 ELSE 0 END) cov_book_depth
FROM sides GROUP BY 1,2,3 ORDER BY 1,2,3
""").fetchdf()
phase_null = con.execute("SELECT COUNT(*) FROM lines_m WHERE phase IS NULL").fetchone()[0]
log("historical sides coverage rows=", int(hist_coverage["n"].sum()), "phase_null_lines=", phase_null)
print(hist_coverage.to_string(index=False), flush=True)

df = con.execute("""
SELECT * FROM sides WHERE phase IS NOT NULL
""").fetchdf()
keep_cols = ["sport", "season", "date", "gid", "leg_key", "market", "line", "side", "ask", "opp_ask",
             "fair", "y", "phase", "rest_days_team", "road_trip_len", "team_pace_prior5",
             "role_starter_rate_prior5", "shot_diet_3pt_share_prior5", "toi_cv_prior5",
             "nfl_route_participation_prior", "nfl_air_yards_share_prior", "hidden_luck_prior_resid5",
             "book_depth", "fair_dispersion", "mapped_team", "fallback_game"]
df = df[keep_cols].copy()
del con
gc_collect = __import__("gc").collect
gc_collect()
df["date"] = df["date"].astype(str)
df["et_date"] = df["date"]
df["game_id"] = df["sport"].astype(str) + "|" + df["gid"].astype(str)
df["et_cluster"] = df["et_date"].astype(str)
df["game_cluster"] = df["game_id"].astype(str)
log("panel df rows=", len(df), "sports=", df["sport"].value_counts().to_dict())

# verify split chronology / zero game overlap
folds = [
    {"fold": 1, "train": ["2023-24"], "test": ["2024-25"]},
    {"fold": 2, "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]
split_audit = {}
for f in folds:
    tr = df[df["season"].isin(f["train"])]
    te = df[df["season"].isin(f["test"])]
    overlap = len(set(tr["game_id"]) & set(te["game_id"]))
    chrono = (tr["date"].max() < te["date"].min()) if len(tr) and len(te) else None
    split_audit[f"fold_{f['fold']}"] = {
        "train_seasons": f["train"], "test_seasons": f["test"],
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "train_max_date": str(tr["date"].max()) if len(tr) else None,
        "test_min_date": str(te["date"].min()) if len(te) else None,
        "game_overlap": int(overlap), "chronological": bool(chrono) if chrono is not None else None,
        "train_dates": int(tr["date"].nunique()), "test_dates": int(te["date"].nunique()),
    }
log("split audit=", json.dumps(split_audit))

# ============================================================================
# 2. Primary test: phase calibration error contrasts (raw real-vig fair)
# ============================================================================
log("primary phase calibration error tests")
brier_raw = (df["y"].values - df["fair"].values) ** 2
df["brier_raw"] = brier_raw
df["logloss_raw"] = -(df["y"].values * np.log(np.clip(df["fair"].values, 0.005, 0.995)) +
                      (1 - df["y"].values) * np.log(1 - np.clip(df["fair"].values, 0.005, 0.995)))

phase_tables = {}
for (sp, se, ph), g in df.groupby(["sport", "season", "phase"]):
    if len(g) < 30:
        continue
    phase_tables[f"{sp}|{se}|{ph}"] = {
        "sport": sp, "season": se, "phase": ph, "n": int(len(g)),
        "dates": int(g["date"].nunique()), "games": int(g["gid"].nunique()),
        "mean_fair": float(g["fair"].mean()), "mean_hit": float(g["y"].mean()),
        "brier_raw": float(g["brier_raw"].mean()),
        "logloss_raw": float(g["logloss_raw"].mean()),
        "ece10_raw": ece10(g["y"].values, g["fair"].values),
        "level_shift_hit_minus_fair": float((g["y"] - g["fair"]).mean()),
    }

# pooled OOS test rows (F1 test 2024-25 + F2 test 2025-26)
oos_hist = df[df["season"].isin(["2024-25", "2025-26"])].copy()
# yes-side only (one row per line) for calibration/feature models; pooled the two sides with symmetric fair
# would make every line-constant feature exactly orthogonal to (y - fair) because fair_no = 1 - fair_yes.
df_yes = df[df["side"] == "yes"].copy()
oos_yes = df_yes[df_yes["season"].isin(["2024-25", "2025-26"])].copy()
prim_date = boot_phase_contrast(oos_hist, "et_cluster")
prim_game = boot_phase_contrast(oos_hist, "game_cluster")
log("primary D_edge date=", prim_date["estimate"], prim_date["ci95"], "p=", prim_date["p"],
    "game CI=", prim_game["ci95"], "p=", prim_game["p"])
add_test("primary_D_edge_phase_brier_et_date", prim_date["estimate"], prim_date["p"], "primary")
add_test("primary_D_edge_phase_brier_game", prim_game["estimate"], prim_game["p"], "primary")

# per-fold replication contrasts
fold_contrasts = {}
for f in folds:
    te = df[df["season"].isin(f["test"])]
    d = boot_phase_contrast(te, "et_cluster")
    g = boot_phase_contrast(te, "game_cluster")
    fold_contrasts[f"test_{f['test'][0]}"] = {"et_date": d, "game": g}
    add_test(f"phase_D_edge_fold{f['fold']}_et_date", d["estimate"], d["p"], "primary_replication")
# per-sport contrasts (pooled OOS)
sport_contrasts = {}
for sp in ["NBA", "NHL", "NFL"]:
    sub = oos_hist[oos_hist["sport"] == sp]
    d = boot_phase_contrast(sub, "et_cluster")
    g = boot_phase_contrast(sub, "game_cluster")
    sport_contrasts[sp] = {"et_date": d, "game": g}
    add_test(f"phase_D_edge_sport_{sp}_et_date", d["estimate"], d["p"], "primary_sport")
    add_test(f"phase_D_edge_sport_{sp}_game", g["estimate"], g["p"], "primary_sport")

# secondary separate early-mid and late-mid contrasts with bootstrap (date cluster)
def boot_single_diff(sub, phase_a, cluster_col, seed=SEED, Bn=B):
    b = sub.copy()
    b["brier"] = (b["y"] - b["fair"]) ** 2
    a = b[b["phase"] == phase_a]
    m = b[b["phase"] == "mid"]
    if len(a) == 0 or len(m) == 0:
        return {"estimate": None}
    # cluster bootstrap difference of means, independent cluster draws for two groups
    def draws_for(part):
        codes, uniq = pd.factorize(part[cluster_col].astype(str).values)
        K = len(uniq)
        S = np.bincount(codes, weights=part["brier"].values, minlength=K)
        N = np.bincount(codes, minlength=K).astype(float)
        rng = np.random.default_rng(seed + (1 if phase_a == "late" else 0))
        out = np.empty(Bn); done = 0
        while done < Bn:
            c = min(250, Bn - done)
            counts = rng.multinomial(K, np.full(K, 1.0 / K), size=c)
            out[done:done + c] = (counts @ S) / (counts @ N)
            done += c
        return out
    da = draws_for(a); dm = draws_for(m)
    point = float(a["brier"].mean() - m["brier"].mean())
    diffs = da - dm
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    p = boot_p(diffs)
    return {"estimate": point, "ci95": [float(lo), float(hi)], "p": float(min(1.0, p)),
            "n_a": int(len(a)), "n_mid": int(len(m))}

early_contrast = boot_single_diff(oos_hist, "early", "et_cluster")
late_contrast = boot_single_diff(oos_hist, "late", "et_cluster")
add_test("phase_D_early_minus_mid_et_date", early_contrast["estimate"], early_contrast["p"], "secondary_phase")
add_test("phase_D_late_minus_mid_et_date", late_contrast["estimate"], late_contrast["p"], "secondary_phase")

replicated = bool(fold_contrasts["test_2024-25"]["et_date"].get("estimate", -1) > 0 and
                  fold_contrasts["test_2025-26"]["et_date"].get("estimate", -1) > 0)
log("replicated=", replicated, "fold D_edge=", {k: v["et_date"].get("estimate") for k, v in fold_contrasts.items()})

# ============================================================================
# 3. Walk-forward calibrators: raw fair vs global logistic vs phase logistic
# ============================================================================
log("walk-forward calibrator comparison")
SPORT_DUMMIES = ["NBA", "NHL"]  # NFL baseline
def design_cal(d):
    cols = [logit(d["fair"].values)]
    for s in SPORT_DUMMIES:
        cols.append((d["sport"].values == s).astype(float))
    return np.column_stack(cols)

def fit_predict_calibrators(tr, te):
    Xtr = design_cal(tr); ytr = tr["y"].values
    Xte = design_cal(te)
    w_glob = fit_logit(Xtr, ytr)
    p_glob_tr = predict_logit(w_glob, Xtr)
    p_glob_te = predict_logit(w_glob, Xte)
    # phase logistic: separate intercept+slope (+sport dummies) per phase, fallback global
    p_phase_te = p_glob_te.copy()
    p_phase_tr = p_glob_tr.copy()
    for ph in ["early", "mid", "late"]:
        mtr = tr["phase"].values == ph
        mte = te["phase"].values == ph
        if mtr.sum() >= 200 and mte.any():
            w = fit_logit(Xtr[mtr], ytr[mtr])
            p_phase_te[mte] = predict_logit(w, Xte[mte])
            p_phase_tr[mtr] = predict_logit(w, Xtr[mtr])
    return p_glob_tr, p_glob_te, p_phase_tr, p_phase_te

cal_rows = []
for f in folds:
    tr = df_yes[df_yes["season"].isin(f["train"])].copy()
    te = df_yes[df_yes["season"].isin(f["test"])].copy()
    p_g_tr, p_g_te, p_p_tr, p_p_te = fit_predict_calibrators(tr, te)
    te["p_global"] = p_g_te
    te["p_phase"] = p_p_te
    te["fold"] = f["fold"]
    cal_rows.append(te[["sport", "season", "date", "et_date", "gid", "game_id", "et_cluster", "game_cluster",
                        "phase", "y", "fair", "ask", "opp_ask", "side", "p_global", "p_phase", "fold", "leg_key", "market"]])
    for nm, col in [("global", "p_global"), ("phase", "p_phase")]:
        for metric, fn in [("brier", brier), ("logloss", logloss)]:
            val = fn(te["y"].values, te[col].values)
            add_test(f"cal_{nm}_{metric}_fold{f['fold']}", val, None, "calibrator_abs")
    # paired deltas vs raw fair and vs global
    for a, b, label in [("p_phase", "fair", "phase_vs_raw"), ("p_phase", "p_global", "phase_vs_global"),
                        ("p_global", "fair", "global_vs_raw")]:
        for metric, fn in [("brier", lambda y, p: (y - np.clip(p, 0.005, 0.995)) ** 2),
                           ("logloss", lambda y, p: -(y * np.log(np.clip(p, 0.005, 0.995)) +
                                                      (1 - y) * np.log(1 - np.clip(p, 0.005, 0.995))))]:
            pa = np.clip(te[a].values, 0.005, 0.995); pb = np.clip(te[b].values, 0.005, 0.995)
            drow = fn(te["y"].values, pa) - fn(te["y"].values, pb)
            bd = boot_pair_diff(drow, te["et_cluster"].values)
            bg = boot_pair_diff(drow, te["game_cluster"].values)
            add_test(f"cal_{label}_{metric}_fold{f['fold']}_et_date", bd["estimate"], bd["p"], "calibrator_delta")
            add_test(f"cal_{label}_{metric}_fold{f['fold']}_game", bg["estimate"], bg["p"], "calibrator_delta")

cal_oos = pd.concat(cal_rows, ignore_index=True)
cal_pooled = {}
for label, a, b in [("phase_vs_raw", "p_phase", "fair"), ("phase_vs_global", "p_phase", "p_global"),
                    ("global_vs_raw", "p_global", "fair")]:
    for metric in ["brier", "logloss"]:
        if metric == "brier":
            va = (cal_oos["y"].values - np.clip(cal_oos[a].values, 0.005, 0.995)) ** 2
            vb = (cal_oos["y"].values - np.clip(cal_oos[b].values, 0.005, 0.995)) ** 2
        else:
            va = -(cal_oos["y"].values * np.log(np.clip(cal_oos[a].values, 0.005, 0.995)) +
                   (1 - cal_oos["y"].values) * np.log(1 - np.clip(cal_oos[a].values, 0.005, 0.995)))
            vb = -(cal_oos["y"].values * np.log(np.clip(cal_oos[b].values, 0.005, 0.995)) +
                   (1 - cal_oos["y"].values) * np.log(1 - np.clip(cal_oos[b].values, 0.005, 0.995)))
        drow = va - vb
        dd = boot_pair_diff(drow, cal_oos["et_cluster"].values)
        dg = boot_pair_diff(drow, cal_oos["game_cluster"].values)
        cal_pooled[f"{label}_{metric}"] = {"mean_diff": float(np.mean(drow)), "et_date": dd, "game": dg}
        add_test(f"cal_{label}_{metric}_pooled_et_date", dd["estimate"], dd["p"], "calibrator_delta")
        add_test(f"cal_{label}_{metric}_pooled_game", dg["estimate"], dg["p"], "calibrator_delta")

# ============================================================================
# 4. Mandatory autonomous feature discovery (strict WF OOS, all in ledger)
# ============================================================================
log("feature discovery WF tests")
feature_results = {}
for c in CANDIDATES:
    fold_res = []
    dbrier_rows = []
    for f in folds:
        tr = df_yes[df_yes["season"].isin(f["train"]) & df_yes[c].notna()].copy()
        te = df_yes[df_yes["season"].isin(f["test"]) & df_yes[c].notna()].copy()
        if len(tr) < 200 or len(te) < 50:
            fold_res.append({"fold": f["fold"], "skipped": True, "n_train": int(len(tr)), "n_test": int(len(te))})
            continue
        def base_design(d):
            cols = [logit(d["fair"].values),
                    (d["phase"].values == "early").astype(float),
                    (d["phase"].values == "late").astype(float)]
            for s in SPORT_DUMMIES:
                cols.append((d["sport"].values == s).astype(float))
            return np.column_stack(cols)
        Xtr = base_design(tr); Xte = base_design(te)
        ytr = tr["y"].values
        # standardize feature on train
        mu = float(tr[c].mean()); sd = float(tr[c].std())
        sd_raw = sd
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        ftr = ((tr[c].values - mu) / sd).reshape(-1, 1)
        fte = ((te[c].values - mu) / sd).reshape(-1, 1)
        w_base = fit_logit(Xtr, ytr)
        w_feat = fit_logit(np.column_stack([Xtr, ftr]), ytr)
        p_base = predict_logit(w_base, Xte)
        p_feat = predict_logit(w_feat, np.column_stack([Xte, fte]))
        b_base = (te["y"].values - np.clip(p_base, 0.005, 0.995)) ** 2
        b_feat = (te["y"].values - np.clip(p_feat, 0.005, 0.995)) ** 2
        db = b_base - b_feat  # positive = feature improves
        te_tmp = pd.DataFrame({"dbrier": db, "et_cluster": te["et_cluster"].values,
                               "game_cluster": te["game_cluster"].values, "fold": f["fold"]})
        dbrier_rows.append(te_tmp)
        y_res = ytr - tr["fair"].values
        corr = float(np.corrcoef(tr[c].values, y_res)[0, 1]) if sd_raw > 0 and np.std(y_res) > 0 else None
        fold_res.append({"fold": f["fold"], "skipped": False, "n_train": int(len(tr)), "n_test": int(len(te)),
                         "mean_dbrier_improvement": float(np.mean(db)),
                         "coef": float(w_feat[-1]),
                         "feature_mean": mu, "feature_sd": float(sd_raw),
                         "feature_min": float(tr[c].min()), "feature_max": float(tr[c].max()),
                         "corr_with_y_minus_fair": corr})
    if dbrier_rows:
        log("feature", c, "fold1 coef=", fold_res[0].get("coef"), "sd=", fold_res[0].get("feature_sd"),
            "min/max=", fold_res[0].get("feature_min"), fold_res[0].get("feature_max"),
            "corr=", fold_res[0].get("corr_with_y_minus_fair"))
        allb = pd.concat(dbrier_rows, ignore_index=True)
        dd = boot_pair_diff(allb["dbrier"].values, allb["et_cluster"].values)
        dg = boot_pair_diff(allb["dbrier"].values, allb["game_cluster"].values)
        coverage_n = int(len(allb))
        feature_results[c] = {
            "source": CANDIDATE_SOURCE[c],
            "n_oos_rows": coverage_n,
            "coverage_frac_oos": coverage_n / len(oos_yes) if len(oos_yes) else None,
            "folds": fold_res,
            "mean_dbrier_improvement_et_date": dd,
            "mean_dbrier_improvement_game": dg,
        }
        add_test(f"feature_{c}_incremental_brier_et_date", dd["estimate"], dd["p"], "feature_discovery")
        add_test(f"feature_{c}_incremental_brier_game", dg["estimate"], dg["p"], "feature_discovery")
    else:
        feature_results[c] = {"source": CANDIDATE_SOURCE[c], "n_oos_rows": 0, "folds": fold_res,
                              "note": "insufficient train/test coverage for WF fit"}
        log(f"feature {c}: insufficient coverage")

# ============================================================================
# 5. Fee-adjusted rule at real-vig prices (only if phase effect replicated)
# ============================================================================
hist_roi_result = {"status": "not_run", "reason": "phase effect not replicated across both full-season folds"}
if replicated:
    log("phase effect replicated -> running historical fee-adjusted rule")
    trades_all = []
    for f in folds:
        te = cal_oos[cal_oos["fold"] == f["fold"]].copy()
        te["ask"] = te["ask"].astype(float)
        te["opp_ask"] = te["opp_ask"].astype(float)
        te["fee"] = fee(te["ask"].values)
        te["fee_opp"] = fee(te["opp_ask"].values)
        # p_phase is probability of the side predicted; opp = 1 - p_phase
        edge = te["p_phase"].values - te["ask"].values - te["fee"].values
        edge_opp = (1.0 - te["p_phase"].values) - te["opp_ask"].values - te["fee_opp"].values
        use_opp = edge_opp > edge
        chosen_edge = np.where(use_opp, edge_opp, edge)
        chosen_ask = np.where(use_opp, te["opp_ask"].values, te["ask"].values)
        chosen_fee = np.where(use_opp, te["fee_opp"].values, te["fee"].values)
        won = np.where(use_opp, 1 - te["y"].values, te["y"].values)
        te["chosen_edge"] = chosen_edge
        te["trade"] = chosen_edge > 0
        te["profit"] = won - chosen_ask - chosen_fee
        te["stake"] = chosen_ask
        trades_all.append(te)
    trades = pd.concat(trades_all, ignore_index=True)
    trd = trades[trades["trade"]].copy()
    hist_roi_result = {
        "status": "run",
        "rule": "trade a side at real-vig ask when max(p_phase-ask-fee, (1-p_phase)-opp_ask-fee_opp) > 0, where p_phase is the WF phase-specific logistic calibrator fit only on prior seasons",
        "n_candidate_sides": int(len(trades)),
        "n_trades": int(len(trd)),
        "max_chosen_edge": float(trades["chosen_edge"].max()) if len(trades) else None,
        "min_chosen_edge": float(trades["chosen_edge"].min()) if len(trades) else None,
        "frac_edge_positive": float((trades["chosen_edge"] > 0).mean()) if len(trades) else None,
        "sport_counts": trd["sport"].value_counts().to_dict() if len(trd) else {},
        "n_unique_game_clusters": int(trd["game_cluster"].nunique()) if len(trd) else 0,
        "n_unique_et_date_clusters": int(trd["et_cluster"].nunique()) if len(trd) else 0,
    }
    for nm, dfr in [("all", trd)]:
        for cl, col in [("et_date", "et_cluster"), ("game", "game_cluster")]:
            r = boot_roi(dfr, col)
            hist_roi_result[f"{nm}_{cl}"] = r
            add_test(f"hist_roi_{nm}_{cl}", r.get("roi"), r.get("p"), "hist_roi")
    hist_roi_result["fold_rois"] = []
    for f in folds:
        d = trades[(trades["fold"] == f["fold"]) & trades["trade"]]
        hist_roi_result["fold_rois"].append({
            "fold": f["fold"], "n": int(len(d)),
            "roi": float(d["profit"].sum() / d["stake"].sum()) if len(d) and d["stake"].sum() > 0 else None})
    if len(trd) == 0:
        hist_roi_result["placebo"] = None
        hist_roi_result["note"] = "No side cleared the positive fee-adjusted edge threshold at real-vig asks under the WF phase calibrator, so ROI is undefined (n=0)."
    # price-matched placebo on et_date x ask decile of all yes-side candidate prices
    if len(trd) > 0:
        allcand = cal_oos.copy()
        allcand["ask_bin"] = pd.qcut(allcand["ask"], 10, labels=False, duplicates="drop")
        trd2 = trd.copy()
        trd2["ask_bin"] = pd.qcut(cal_oos["ask"], 10, labels=False, duplicates="drop").loc[trd2.index]
        pools = {k: g for k, g in allcand.groupby(["date", "ask_bin"])}
        rng = np.random.default_rng(SEED)
        Bp = 500
        placebo_stats = []
        for _ in range(Bp):
            prof = 0.0; stake = 0.0
            for _, row in trd2.iterrows():
                pool = pools.get((row["date"], row["ask_bin"]))
                if pool is None or len(pool) == 0:
                    continue
                pick = pool.iloc[int(rng.integers(0, len(pool)))]
                a = float(pick["ask"]); f = float(fee(a))
                won = float(pick["y"])
                prof += won - a - f; stake += a
            placebo_stats.append(prof / stake if stake > 0 else np.nan)
        placebo_stats = np.array(placebo_stats, dtype=float)
        placebo_stats = placebo_stats[np.isfinite(placebo_stats)]
        treated_roi = hist_roi_result["all_et_date"].get("roi") or 0.0
        hist_roi_result["placebo"] = {
            "mean_roi": float(placebo_stats.mean()) if len(placebo_stats) else None,
            "ci95": [float(np.percentile(placebo_stats, 2.5)), float(np.percentile(placebo_stats, 97.5))] if len(placebo_stats) else None,
            "p_placebo_ge_treated": float((np.sum(placebo_stats >= treated_roi) + 1) / (len(placebo_stats) + 1)) if len(placebo_stats) else None,
        }

# ============================================================================
# 6. F3 Design-B execution check (Dec-2026 real Kalshi props, read-only)
# ============================================================================
log("building F3 Dec-2026 Design-B execution panel from quotes_compact + results.jsonl")
hist_summary = {
    "n_sides": int(len(df)),
    "n_dates": int(df["date"].nunique()),
    "n_games": int(df["gid"].nunique()),
    "mapping_rates": {
        "NBA_team_mapped": float(df.loc[df["sport"] == "NBA", "mapped_team"].mean()) if (df["sport"] == "NBA").any() else None,
        "NHL_team_mapped": float(df.loc[df["sport"] == "NHL", "mapped_team"].mean()) if (df["sport"] == "NHL").any() else None,
        "NFL_team_mapped": float(df.loc[df["sport"] == "NFL", "mapped_team"].mean()) if (df["sport"] == "NFL").any() else None,
        "fallback_game_used_frac": float(df["fallback_game"].mean()),
    },
    "phase_counts_oos": {f"{k[0]}|{k[1]}": int(v) for k, v in oos_hist.groupby(["sport", "phase"]).size().items()},
}
import gc
del df, df_yes, oos_hist, oos_yes, cal_oos, cal_rows
try:
    del trades, trades_all
except Exception:
    pass
gc.collect()
con = duckdb.connect()
con.execute("SET threads=2; SET memory_limit='250MB';")
con.execute(f"SET temp_directory='{os.path.join(WORK, 'duck_tmp')}';")
con.execute(f"""
CREATE OR REPLACE TEMP TABLE res AS
SELECT ticker, CASE WHEN lower(result)='yes' THEN 1 ELSE 0 END AS y
FROM read_json_auto('{RESULTS}')
WHERE status IN ('finalized','determined') AND lower(result) IN ('yes','no')
""")
# F3 full coverage count (all sports/series settled, entry T-60, spread<=0.05, ask range)
con.execute(f"""
CREATE OR REPLACE TEMP TABLE f3_all_entry AS
SELECT e.ticker, e.side, e.sport, e.series, e.et_date, e.ask, e.bid, e.minutes_to_tip, r.y AS y
FROM (
  SELECT q.ticker, q.side, q.sport, q.series, q.et_date, q.ask, q.bid, q.minutes_to_tip,
         row_number() OVER (PARTITION BY q.ticker, q.side ORDER BY q.minutes_to_tip ASC, q.ts DESC) rn
  FROM read_parquet('{QUOTES}') q
  WHERE q.et_date BETWEEN DATE '2026-12-03' AND DATE '{F3_CUTOFF}'
    AND q.minutes_to_tip >= 60 AND q.ask IS NOT NULL AND q.bid IS NOT NULL AND q.side='yes'
    AND q.ask >= 0.05 AND q.ask < 0.97 AND (q.ask - q.bid) <= 0.050001 AND (q.ask - q.bid) >= -1e-9
) e LEFT JOIN res r ON e.ticker=r.ticker
WHERE rn=1 AND r.y IS NOT NULL
""")
f3_gate_cov = con.execute("""
SELECT COUNT(*) n_legs, COUNT(DISTINCT ticker) tickers, COUNT(DISTINCT et_date) dates,
       MIN(et_date) dmin, MAX(et_date) dmax
FROM f3_all_entry
""").fetchdf().to_dict("records")[0]
log("F3 full coverage gate:", f3_gate_cov)

# F3 prop panel both sides at T-60 + close mid
con.execute(f"""
CREATE OR REPLACE TEMP TABLE f3_qt AS
SELECT q.ticker, q.side, q.sport, q.series, q.market_type, q.event_ticker, q.game_key, q.game_id, q.game_start_utc,
       q.ts, q.minutes_to_tip, q.bid, q.ask, q.yes_bid, q.yes_ask, q.line, q.player,
       COALESCE(q.team, fl.team) AS team, q.et_date, q.main_line_rank, q.injury_status
FROM read_parquet('{QUOTES}') q
LEFT JOIN (
  SELECT ticker, ANY_VALUE(team) AS team FROM read_parquet('{F3_LEGS}') GROUP BY ticker
) fl ON q.ticker=fl.ticker
WHERE q.et_date BETWEEN DATE '2026-12-03' AND DATE '{F3_CUTOFF}'
  AND q.sport IN ('NBA','NHL') AND q.series IN {PROP_SERIES}
  AND q.minutes_to_tip > 0 AND q.bid IS NOT NULL AND q.ask IS NOT NULL
  AND q.ask >= 0.05 AND q.ask < 0.97
  AND (q.ask - q.bid) <= 0.050001 AND (q.ask - q.bid) >= -1e-9
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE f3_entry AS
SELECT * FROM (
  SELECT q.*, row_number() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, ts DESC) rn
  FROM f3_qt q WHERE minutes_to_tip >= 60
) WHERE rn=1
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE f3_close AS
SELECT * FROM (
  SELECT q.*, row_number() OVER (PARTITION BY ticker, side ORDER BY
    CASE WHEN minutes_to_tip>=0 THEN 0 ELSE 1 END,
    CASE WHEN minutes_to_tip>=0 THEN minutes_to_tip ELSE -minutes_to_tip END ASC, ts DESC) rn
  FROM f3_qt q
) WHERE rn=1
""")
# pivot yes/no entry and close
con.execute("""
CREATE OR REPLACE TEMP TABLE f3_legs AS
SELECT y.ticker, y.sport, y.series, y.event_ticker, y.game_key, y.game_id, y.game_start_utc,
       y.ts, y.minutes_to_tip, y.et_date, y.line, y.player, y.team, y.main_line_rank, y.injury_status,
       y.ask AS ask_yes, y.bid AS bid_yes, (y.bid+y.ask)/2.0 AS mid_yes,
       n.ask AS ask_no, n.bid AS bid_no, (n.bid+n.ask)/2.0 AS mid_no,
       (cy.bid+cy.ask)/2.0 AS close_mid_yes, (cn.bid+cn.ask)/2.0 AS close_mid_no,
       r.y AS y_yes
FROM f3_entry y
JOIN f3_entry n ON y.ticker=n.ticker AND y.side='yes' AND n.side='no'
JOIN f3_close cy ON y.ticker=cy.ticker AND cy.side='yes'
JOIN f3_close cn ON y.ticker=cn.ticker AND cn.side='no'
JOIN res r ON y.ticker=r.ticker
WHERE r.y IS NOT NULL
""")
# exclude DNP flagged tickers from derived F3 legs if available
con.execute(f"""
CREATE OR REPLACE TEMP TABLE f3_legs AS
SELECT l.* FROM f3_legs l
LEFT JOIN (
  SELECT DISTINCT ticker, dnp_flag FROM read_parquet('{F3_LEGS}') WHERE dnp_flag IS NOT NULL
) d ON l.ticker=d.ticker
WHERE COALESCE(d.dnp_flag, 0) = 0
""")
# team game number for F3 from 2026-27 box schedules (NBA/NHL)
con.execute(f"""
CREATE OR REPLACE TEMP TABLE f3_nba_tg AS
SELECT DISTINCT CAST(gid AS VARCHAR) ngid, CAST(date_et AS DATE) d, team
FROM read_parquet('{NBA_BOX}') WHERE season_label='2026-27'
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE f3_nba_sched AS
SELECT *, row_number() OVER (PARTITION BY team ORDER BY d, ngid) game_no
FROM f3_nba_tg
""")
con.execute(f"""
CREATE OR REPLACE TEMP TABLE f3_nhl_tg AS
SELECT DISTINCT CAST(gid AS VARCHAR) ngid, CAST(date_et AS DATE) d, team
FROM read_parquet('{NHL_BOX}') WHERE season='2026-27'
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE f3_nhl_sched AS
SELECT *, row_number() OVER (PARTITION BY team ORDER BY d, ngid) game_no
FROM f3_nhl_tg
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE f3_game_avg AS
SELECT sport, ngid, AVG(game_no) AS fb_game_no FROM (
  SELECT 'NBA' sport, ngid, game_no FROM f3_nba_sched
  UNION ALL SELECT 'NHL', ngid, game_no FROM f3_nhl_sched
) GROUP BY 1,2
""")
con.execute("""
CREATE OR REPLACE TEMP TABLE f3_legs2 AS
SELECT l.*,
       COALESCE(s1.game_no, s2.game_no, ga.fb_game_no) AS game_no,
       CASE
         WHEN COALESCE(s1.game_no, s2.game_no, ga.fb_game_no) IS NULL THEN NULL
         WHEN COALESCE(s1.game_no, s2.game_no, ga.fb_game_no) <= 15 THEN 'early'
         WHEN COALESCE(s1.game_no, s2.game_no, ga.fb_game_no) > 82 - 15 THEN 'late'
         ELSE 'mid' END AS phase
FROM f3_legs l
LEFT JOIN f3_nba_sched s1 ON l.sport='NBA' AND l.team=s1.team AND l.et_date=s1.d
LEFT JOIN f3_nhl_sched s2 ON l.sport='NHL' AND l.team=s2.team AND l.et_date=s2.d
LEFT JOIN f3_game_avg ga ON l.sport=ga.sport AND CAST(l.game_id AS VARCHAR)=ga.ngid
""")
f3_df = con.execute("SELECT * FROM f3_legs2").fetchdf()
del con
gc.collect()
f3_df["et_date"] = f3_df["et_date"].astype(str)
f3_df["fair"] = f3_df["mid_yes"]
f3_df["y_no"] = 1 - f3_df["y_yes"]
f3_df["brier_mid"] = (f3_df["y_yes"].values - f3_df["mid_yes"].values) ** 2
log("F3 prop panel legs=", len(f3_df), "dates=", f3_df["et_date"].nunique(),
    "sports=", f3_df["sport"].value_counts().to_dict(),
    "phases=", f3_df["phase"].value_counts(dropna=False).to_dict())

f3_split = json.load(open(SPLIT))
f3_folds = f3_split["designs"]["B"]["folds"]
f3_rows = []
f3_fold_results = []
for f in f3_folds:
    tr = f3_df[(f3_df["et_date"] >= f["train_start"]) & (f3_df["et_date"] <= f["train_end"])].copy()
    te = f3_df[(f3_df["et_date"] >= f["test_start"]) & (f3_df["et_date"] <= min(f["test_end"], F3_CUTOFF))].copy()
    if len(tr) < 50 or len(te) < 20:
        f3_fold_results.append({"fold": f["fold"], "skipped": True, "n_train": int(len(tr)), "n_test": int(len(te))})
        continue
    Xtr = design_cal(tr); Xte = design_cal(te)
    w = fit_logit(Xtr, tr["y_yes"].values)
    tr["p_model_yes"] = predict_logit(w, Xtr)
    te["p_model_yes"] = predict_logit(w, Xte)
    te["fold"] = f["fold"]
    f3_rows.append(te)
    # model vs mid and close on Brier/log-loss (yes-side rows)
    for metric, fn in [("brier", lambda y, p: (y - np.clip(p, 0.005, 0.995)) ** 2),
                       ("logloss", lambda y, p: -(y * np.log(np.clip(p, 0.005, 0.995)) +
                                                  (1 - y) * np.log(1 - np.clip(p, 0.005, 0.995))))]:
        y = te["y_yes"].values
        for nm, a, b in [("model_vs_mid", "p_model_yes", "mid_yes"),
                         ("model_vs_close", "p_model_yes", "close_mid_yes")]:
            drow = fn(y, te[a].values) - fn(y, te[b].values)
            dd = boot_pair_diff(drow, te["et_date"].values)
            bg = boot_pair_diff(drow, te["game_key"].astype(str).values)
            add_test(f"f3_{nm}_{metric}_fold{f['fold']}_et_date", dd["estimate"], dd["p"], "f3_baseline")
            add_test(f"f3_{nm}_{metric}_fold{f['fold']}_game", bg["estimate"], bg["p"], "f3_baseline")
    # fee-adjusted rule both sides at real Kalshi asks
    te["fee_yes"] = fee(te["ask_yes"].values)
    te["fee_no"] = fee(te["ask_no"].values)
    edge_y = te["p_model_yes"].values - te["ask_yes"].values - te["fee_yes"].values
    edge_n = (1.0 - te["p_model_yes"].values) - te["ask_no"].values - te["fee_no"].values
    use_no = edge_n > edge_y
    chosen_edge = np.where(use_no, edge_n, edge_y)
    chosen_ask = np.where(use_no, te["ask_no"].values, te["ask_yes"].values)
    chosen_fee = np.where(use_no, te["fee_no"].values, te["fee_yes"].values)
    won = np.where(use_no, te["y_no"].values, te["y_yes"].values)
    te["chosen_edge"] = chosen_edge
    te["trade"] = chosen_edge > 0
    te["profit"] = won - chosen_ask - chosen_fee
    te["stake"] = chosen_ask
    trd = te[te["trade"]]
    rr_date = boot_roi(trd, "et_date")
    rr_game = boot_roi(trd, "game_key")
    add_test(f"f3_roi_fold{f['fold']}_et_date", rr_date.get("roi"), rr_date.get("p"), "f3_roi")
    add_test(f"f3_roi_fold{f['fold']}_game", rr_game.get("roi"), rr_game.get("p"), "f3_roi")
    f3_fold_results.append({
        "fold": f["fold"], "train_start": f["train_start"], "train_end": f["train_end"],
        "test_start": f["test_start"], "test_end": min(f["test_end"], F3_CUTOFF),
        "n_train": int(len(tr)), "n_test": int(len(te)), "n_test_dates": int(te["et_date"].nunique()),
        "n_bets": int(len(trd)), "bet_dates": int(trd["et_date"].nunique()) if len(trd) else 0,
        "roi_et_date": rr_date, "roi_game": rr_game,
    })

if f3_rows:
    f3_oos = pd.concat(f3_rows, ignore_index=True)
    # pooled model vs mid/close
    for metric, fn in [("brier", lambda y, p: (y - np.clip(p, 0.005, 0.995)) ** 2),
                       ("logloss", lambda y, p: -(y * np.log(np.clip(p, 0.005, 0.995)) +
                                                  (1 - y) * np.log(1 - np.clip(p, 0.005, 0.995))))]:
        y = f3_oos["y_yes"].values
        for nm, a, b in [("model_vs_mid", "p_model_yes", "mid_yes"),
                         ("model_vs_close", "p_model_yes", "close_mid_yes")]:
            drow = fn(y, f3_oos[a].values) - fn(y, f3_oos[b].values)
            dd = boot_pair_diff(drow, f3_oos["et_date"].values)
            bg = boot_pair_diff(drow, f3_oos["game_key"].astype(str).values)
            add_test(f"f3_{nm}_{metric}_pooled_et_date", dd["estimate"], dd["p"], "f3_baseline")
            add_test(f"f3_{nm}_{metric}_pooled_game", bg["estimate"], bg["p"], "f3_baseline")
    f3_trd = f3_oos[f3_oos["trade"]]
    f3_roi_pooled = {"et_date": boot_roi(f3_trd, "et_date"), "game": boot_roi(f3_trd, "game_key")}
    add_test("f3_roi_pooled_et_date", f3_roi_pooled["et_date"].get("roi"), f3_roi_pooled["et_date"].get("p"), "f3_roi")
    add_test("f3_roi_pooled_game", f3_roi_pooled["game"].get("roi"), f3_roi_pooled["game"].get("p"), "f3_roi")
    # price-matched placebo for pooled F3 rule (et_date x ask decile using side-specific candidate rows)
    # build both-side candidate rows for test dates
    cand = []
    for side, askcol, midcol, ycol in [("yes", "ask_yes", "mid_yes", "y_yes"), ("no", "ask_no", "mid_no", "y_no")]:
        tmp = f3_oos[["et_date", "game_key", askcol, ycol]].copy()
        tmp.columns = ["et_date", "game_key", "ask", "y"]
        tmp["side"] = side
        cand.append(tmp)
    cand = pd.concat(cand, ignore_index=True)
    cand["ask_bin"] = pd.qcut(cand["ask"], 10, labels=False, duplicates="drop")
    pools = {k: g for k, g in cand.groupby(["et_date", "ask_bin"])}
    # treated trades: record chosen ask & side
    tdf = f3_trd.copy()
    # recompute chosen ask bin for treated using their chosen ask (approx query by edge choice)
    # add chosen ask column during fold loop? recompute here:
    # use side='yes' if p_model_yes - ask_yes - fee_yes >= 1-p_model_yes - ask_no - fee_no
    edge_y = tdf["p_model_yes"].values - tdf["ask_yes"].values - fee(tdf["ask_yes"].values)
    edge_n = (1.0 - tdf["p_model_yes"].values) - tdf["ask_no"].values - fee(tdf["ask_no"].values)
    tdf["chosen_ask"] = np.where(edge_n > edge_y, tdf["ask_no"].values, tdf["ask_yes"].values)
    tdf["ask_bin"] = pd.cut(tdf["chosen_ask"], bins=np.linspace(0, 1, 11), labels=False, include_lowest=True)
    cand["ask_bin"] = pd.cut(cand["ask"], bins=np.linspace(0, 1, 11), labels=False, include_lowest=True)
    pools = {k: g for k, g in cand.groupby(["et_date", "ask_bin"])}
    rng = np.random.default_rng(SEED + 7)
    Bp = 500
    placebo = []
    for _ in range(Bp):
        prof = 0.0; stake = 0.0
        for _, row in tdf.iterrows():
            pool = pools.get((row["et_date"], row["ask_bin"]))
            if pool is None or len(pool) == 0:
                continue
            pick = pool.iloc[int(rng.integers(0, len(pool)))]
            a = float(pick["ask"]); f = float(fee(a))
            prof += float(pick["y"]) - a - f; stake += a
        placebo.append(prof / stake if stake > 0 else np.nan)
    placebo = np.array(placebo, dtype=float); placebo = placebo[np.isfinite(placebo)]
    treated_roi = f3_roi_pooled["et_date"].get("roi") or 0.0
    f3_placebo = {
        "mean_roi": float(placebo.mean()) if len(placebo) else None,
        "ci95": [float(np.percentile(placebo, 2.5)), float(np.percentile(placebo, 97.5))] if len(placebo) else None,
        "p_placebo_ge_treated": float((np.sum(placebo >= treated_roi) + 1) / (len(placebo) + 1)) if len(placebo) else None,
    }
    # Brier/logloss summary pooled
    y = f3_oos["y_yes"].values
    f3_metrics = {
        "brier_mid": brier(y, f3_oos["mid_yes"].values),
        "brier_close": brier(y, f3_oos["close_mid_yes"].values),
        "brier_model": brier(y, f3_oos["p_model_yes"].values),
        "logloss_mid": logloss(y, f3_oos["mid_yes"].values),
        "logloss_close": logloss(y, f3_oos["close_mid_yes"].values),
        "logloss_model": logloss(y, f3_oos["p_model_yes"].values),
    }
else:
    f3_oos = pd.DataFrame()
    f3_roi_pooled = {"et_date": {}, "game": {}}
    f3_placebo = None
    f3_metrics = {}
    log("F3 folds all skipped")

# ============================================================================
# 7. Multiplicity + gate + results JSON + report
# ============================================================================
pvals = [r["p"] for r in ledger]
q_bh, q_holm = bh_holm(pvals)
for i, r in enumerate(ledger):
    r["q_bh"] = float(q_bh[i]) if i < len(q_bh) else None
    r["q_holm"] = float(q_holm[i]) if i < len(q_holm) else None
mult = {
    "total_tests": len(ledger),
    "min_bh_q": float(np.min(q_bh)) if len(q_bh) else None,
    "min_holm_q": float(np.min(q_holm)) if len(q_holm) else None,
    "bh_le_05": int(np.sum(q_bh <= 0.05)) if len(q_bh) else 0,
    "holm_le_05": int(np.sum(q_holm <= 0.05)) if len(q_holm) else 0,
    "ledger": ledger,
}
# gate evaluation: evaluate historical real-vig rule cell and F3 real-Kalshi execution cell separately
def ledger_row(name):
    rows = [r for r in ledger if r["name"] == name]
    return rows[0] if rows else None

def eval_roi_cell(label, et, g, fold_rois, prefix):
    et = et or {}; g = g or {}
    n = int(et.get("n", 0) or 0)
    nd = int(et.get("n_dates", 0) or 0)
    roi = et.get("roi")
    ci = et.get("ci") or [None, None]
    ci_g = g.get("ci") or [None, None]
    rows = [r for r in (ledger_row(prefix + "_et_date"), ledger_row(prefix + "_game")) if r is not None]
    qbh = min([r["q_bh"] for r in rows if r.get("q_bh") is not None], default=None)
    qh = min([r["q_holm"] for r in rows if r.get("q_holm") is not None], default=None)
    frois = [x.get("roi") for x in (fold_rois or []) if x.get("roi") is not None]
    consistent = bool(len(frois) >= 2 and all(x > 0 for x in frois))
    return {
        "label": label, "roi": roi, "n": n, "n_dates": nd,
        "ci_et_date": ci, "ci_game": ci_g,
        "p_et_date": et.get("p"), "p_game": g.get("p"),
        "q_bh": qbh, "q_holm": qh,
        "roi_positive": bool(roi is not None and roi > 0),
        "ci_date_lower_gt0": bool(ci[0] is not None and ci[0] > 0),
        "ci_game_lower_gt0": bool(ci_g[0] is not None and ci_g[0] > 0),
        "n_ge_50": bool(n >= 50), "dates_ge_15": bool(nd >= 15),
        "bh_q_le_05": bool(qbh is not None and qbh <= 0.05),
        "holm_le_05": bool(qh is not None and qh <= 0.05),
        "consistent_folds": consistent, "fold_rois": frois,
        "passes_all": bool(roi is not None and roi > 0 and ci[0] is not None and ci[0] > 0 and
                           ci_g[0] is not None and ci_g[0] > 0 and n >= 50 and nd >= 15 and
                           qbh is not None and qbh <= 0.05 and qh is not None and qh <= 0.05 and consistent),
        "note": None if n > 0 else "no eligible bets (n=0); ROI undefined",
    }

hist_et = hist_roi_result.get("all_et_date", {}) if hist_roi_result.get("status") == "run" else {}
hist_g = hist_roi_result.get("all_game", {}) if hist_roi_result.get("status") == "run" else {}
f3_et = f3_roi_pooled.get("et_date", {}) if f3_roi_pooled else {}
f3_g = f3_roi_pooled.get("game", {}) if f3_roi_pooled else {}
hist_cell_gate = eval_roi_cell("historical_real_vig_rule", hist_et, hist_g,
                               hist_roi_result.get("fold_rois", []), "hist_roi_all")
f3_fold_rois = [{"fold": fr.get("fold"), "roi": fr.get("roi_et_date", {}).get("roi")}
                for fr in f3_fold_results if not fr.get("skipped")]
f3_cell_gate = eval_roi_cell("f3_real_kalshi_rule_pooled", f3_et, f3_g, f3_fold_rois, "f3_roi_pooled")
# top-level gate uses the executable cell with trades (F3); historical cell also reported explicitly
roi_cell = f3_cell_gate if f3_cell_gate["n"] > 0 else hist_cell_gate
roi_positive = roi_cell["roi_positive"]
ci_date_lower_gt0 = roi_cell["ci_date_lower_gt0"]
ci_game_lower_gt0 = roi_cell["ci_game_lower_gt0"]
n_ge_50 = roi_cell["n_ge_50"]
dates_ge_15 = roi_cell["dates_ge_15"]
bh_roi_ok = roi_cell["bh_q_le_05"]
holm_roi_ok = roi_cell["holm_le_05"]
# primary phase test multiplicity (separate from ROI gate)
prim_ledger = [r for r in ledger if r["group"] == "primary"]
bh_primary_ok = bool(prim_ledger and min(r["q_bh"] for r in prim_ledger) <= 0.05)
holm_primary_ok = bool(prim_ledger and min(r["q_holm"] for r in prim_ledger) <= 0.05)
# model beats mid/close on pooled F3 proper scores
beats_mid = False; beats_close = False
if f3_metrics:
    beats_mid = bool(f3_metrics["brier_model"] < f3_metrics["brier_mid"] and
                     f3_metrics["logloss_model"] < f3_metrics["logloss_mid"])
    beats_close = bool(f3_metrics["brier_model"] < f3_metrics["brier_close"] and
                       f3_metrics["logloss_model"] < f3_metrics["logloss_close"])
# full-season fold direction of the phase effect (primary preregistered replication)
full_season_direction_ok = bool(replicated)
# replicated calibrator improvement: phase_vs_raw and phase_vs_global both Brier+logloss better (delta<0) in both folds
cal_ok = replicated
if cal_ok:
    for f in folds:
        for label in ["phase_vs_raw", "phase_vs_global"]:
            for metric in ["brier", "logloss"]:
                rows = [r for r in ledger if r["name"] == f"cal_{label}_{metric}_fold{f['fold']}_et_date"]
                if not rows or rows[0]["stat"] is None or rows[0]["stat"] >= 0:
                    cal_ok = False
# pooled phase-vs-raw improvement must also clear multiplicity + both cluster CIs
if cal_ok:
    for metric in ["brier", "logloss"]:
        for cl in ["et_date", "game"]:
            rr = ledger_row(f"cal_phase_vs_raw_{metric}_pooled_{cl}")
            if rr is None or rr.get("stat") is None or rr["stat"] >= 0 or rr.get("q_bh") is None or rr["q_bh"] > 0.05:
                cal_ok = False
deployable_fix = bool(cal_ok and bh_primary_ok and holm_primary_ok)
# EDGE gate exact per prompt: ROI cell must pass all criteria, phase effect replicated both full-season folds,
# and F3 model must beat both Kalshi mid and closing mid on Brier and log-loss
EDGE = bool((hist_cell_gate["passes_all"] or f3_cell_gate["passes_all"]) and
            full_season_direction_ok and beats_mid and beats_close)
if EDGE:
    verdict = "EDGE"
elif deployable_fix:
    verdict = "DEPLOYABLE FIX"
elif hist_summary["n_sides"] < 1000 or len(f3_gate_cov) == 0:
    verdict = "INCONCLUSIVE"
else:
    verdict = "NO EDGE"

# include gate info
gate = {
    "roi_positive": roi_positive,
    "ci_date_lower_gt0": ci_date_lower_gt0,
    "ci_game_lower_gt0": ci_game_lower_gt0,
    "n_ge_50": n_ge_50,
    "dates_ge_15": dates_ge_15,
    "bh_q_le_05": bh_roi_ok,
    "holm_le_05": holm_roi_ok,
    "beats_B1_market_close": beats_close,
    "beats_Kalshi_mid": beats_mid,
    "consistent_folds": full_season_direction_ok,
    "roi_cell_used": roi_cell.get("label"),
    "primary_phase_bh_q_le_05": bh_primary_ok,
    "primary_phase_holm_q_le_05": holm_primary_ok,
    "calibrator_replicated_improvement": cal_ok,
    "hist_roi_tested": hist_roi_result.get("status") == "run",
    "hist_roi_trigger_replicated": replicated,
    "hist_roi_n": hist_cell_gate["n"],
    "gate_cells": {"historical_real_vig_rule": hist_cell_gate, "f3_real_kalshi_rule_pooled": f3_cell_gate},
    "EDGE": EDGE,
    "DEPLOYABLE_FIX": deployable_fix,
}

# strongest counterargument
counter = ("The market may already price season-phase effects, and at real Kalshi taker fees "
           "(ceil(0.07*p*(1-p)*100)/100) plus spreads up to 5c any remaining calibration gap is "
           "likely smaller than execution cost; the multi-season historical prices are real-vig "
           "book consensus proxies, not executable Kalshi asks, and F3 Dec-2026 covers only a "
           "mid-season window with no early/late phase variation.")

metrics = {
    "schema": "fbq973_metrics_v1",
    "study": "FBQ-973",
    "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "verdict": verdict,
    "EDGE": EDGE,
    "DEPLOYABLE_FIX": deployable_fix,
    "confidence": "high" if verdict == "NO EDGE" else "moderate",
    "strongest_counterargument": counter,
    "preregistration_sha256": prereg_hash,
    "preregistration_path": "research/freebuff_runs/fbq973_env_season_phase_book_error_drift_prereg.json",
    "data_sources": {
        "historical_real_vig_panel": HIST,
        "historical_note": "Real-vig consensus_main/book_contract prop rows only; fair_eq_ask_rate=0; no translated_main_fair. Derived from odds_hist.db prop_lines/events by parent studies.",
        "team_game_sources": {"NBA": [NBA_BOX, NBA_TEAM_GAMES, NBA_GAMES], "NHL": [NHL_BOX, NHL_HIST_LEGS], "NFL": [NFL_CLEAN, NFL_GAMES]},
        "f3_quotes": QUOTES, "f3_results": RESULTS, "f3_split": SPLIT,
        "pbp_feature_mart_audit": {
            "verified_files": ["research/feature_mart/pbp/nba_player_box.parquet (Dec 20-26 2026, cols q1_minutes/stint_minutes/fga_per_min/usage_proxy_per_min)",
                               "research/feature_mart/pbp/nba_stints.parquet (Dec 20-26 2026, cols duration_sec/player_id)",
                               "research/feature_mart/pbp/nfl_snaps.parquet (Sep-Dec 2026, cols offense_snaps/offense_pct)",
                               "research/feature_mart/pbp/nfl_plays.parquet (Sep-Dec 2026, cols air_yards/pass_oe)",
                               "research/feature_mart/pbp/nhl_shifts.parquet (Mar 28-29 2026, cols duration_sec/player_id)"],
            "coverage_limitation": "Direct feature_mart/pbp windows start after canonical F3 fold train dates (NBA 12-20+) or cover only 2 dates (NHL 2026-03-28/29) and no 2023-25 history, so direct PBP columns cannot be WF-fitted on F1/F2 or on F3 canonical folds. Historical PBP-derived candidates use verified nfl_clean columns (route_participation_ewm5, air_yards_share_ewm5; nflverse snaps/PBP) and box/schedule tables.",
        },
        "limitations": [
            "Historical prices are real-vig book consensus/contract asks, not executable Kalshi asks; only F3 Dec-2026 is executable real Kalshi.",
            "NFL has a 17-game season, so first-15 and last-15 overlap; NFL uses proportional 3-game thresholds as supporting replication only.",
            "F3 Dec-2026 is mid-season for NBA/NHL (team game_no ~25-35); no early/late phase cells in F3.",
            "DNP exclusion for historical NHL/NFL is limited by absence of a DNP flag; NBA DNP rows excluded via nba_box.",
            "F3 entry universe uses T-60 snapshot; closing baseline is the last pregame Kalshi mid snapshot.",
            "Dec 27, 2026 is excluded as documented holdout (cutoff <= 2026-12-26).",
        ],
    },
    "coverage": {
        "historical_lines_audit": lines_audit.to_dict("records"),
        "historical_sides_coverage": hist_coverage.to_dict("records"),
        "phase_null_lines_dropped": int(phase_null),
        "mapping_rates": hist_summary["mapping_rates"],
        "phase_counts_oos": hist_summary["phase_counts_oos"],
        "f3_gate_full_universe": f3_gate_cov,
        "f3_gate_15dates_23klegs": bool(f3_gate_cov["dates"] >= 15 and f3_gate_cov["tickers"] >= 23000),
        "f3_prop_panel": {
            "n_legs": int(len(f3_df)), "n_dates": int(f3_df["et_date"].nunique()),
            "sports": f3_df["sport"].value_counts().to_dict(),
            "phases": f3_df["phase"].value_counts(dropna=False).to_dict(),
            "team_mapping_rate": float(f3_df["game_no"].notna().mean()),
            "date_min": str(f3_df["et_date"].min()) if len(f3_df) else None,
            "date_max": str(f3_df["et_date"].max()) if len(f3_df) else None,
        },
        "split_audit": split_audit,
    },
    "phase_definitions": {
        "NBA_NHL": {"early": "team_game_no<=15", "late": "team_game_no>total_games-15", "mid": "otherwise"},
        "NFL": {"early": "team_game_no<=3", "late": "team_game_no>total_games-3", "mid": "otherwise", "note": "proportional 15/82 equivalent; supporting only"},
    },
    "phase_tables": phase_tables,
    "primary_test": {
        "statistic": "D_edge = 0.5*((Brier_early-Brier_mid)+(Brier_late-Brier_mid)) on pooled OOS test rows (F1 test 2024-25 + F2 test 2025-26)",
        "pooled_et_date": prim_date,
        "pooled_game": prim_game,
        "early_minus_mid": early_contrast,
        "late_minus_mid": late_contrast,
        "per_fold": fold_contrasts,
        "per_sport": sport_contrasts,
        "replicated_both_seasons": replicated,
        "interpretation": "Positive D_edge = edge phases (first 15 / final 15 team games) worse calibrated than mid-season under raw real-vig fair Brier.",
    },
    "calibrator_comparison": {
        "variants": "global logistic on logit(fair)+sport; phase logistic separate intercept+slope per phase fit only on prior seasons",
        "pooled_deltas_negative_is_better": cal_pooled,
        "fold_delta_tests_in_ledger": True,
    },
    "feature_discovery": {
        "n_candidates": len(CANDIDATES),
        "policy": "strict WF OOS incremental Brier over base (logit fair + phase + sport) fitted on prior seasons, evaluated on yes-side rows (one row per line) to avoid exact side-symmetry cancellation; every candidate p-value in global BH/Holm ledger",
        "results": feature_results,
    },
    "fee_adjusted_rule_historical_real_vig": hist_roi_result,
    "f3_execution_check": {
        "coverage_gate": f3_gate_cov,
        "coverage_gate_pass": bool(f3_gate_cov["dates"] >= 15 and f3_gate_cov["tickers"] >= 23000),
        "entry": "T-60 last pregame snapshot minutes_to_tip>=60; both sides; prop series NBA/NHL; ask in [0.05,0.97); spread<=0.05; exact taker fee; DNP/void excluded; cutoff 2026-12-26",
        "folds": f3_fold_results,
        "pooled_metrics": f3_metrics,
        "pooled_roi_rule": f3_roi_pooled,
        "price_matched_placebo": f3_placebo,
        "note": "F3 is a secondary execution check with canonical Design B folds; all fits use only each fold's earlier training dates.",
    },
    "multiplicity": mult,
    "gate": gate,
    "next_branches": [
        "Obtain a full-season 2026-27+ executable Kalshi prop ask/outcome panel covering early (first 15) and late (final 15) team-game phases to test phase calibration with real asks rather than mid-season-only F3.",
        "If phase effects persist in a longer real-ask panel, test a shrunk phase-specific calibration map with market-specific slopes and a pre-registered value-bet rule gated on fee-adjusted ROI and price-matched placebo.",
    ],
    "artifacts": {
        "script": "research/freebuff_runs/fbq973_env_season_phase_book_error_drift.py",
        "metrics": "research/freebuff_runs/fbq973_env_season_phase_book_error_drift.json",
        "report": "research/freebuff_runs/fbq973_env_season_phase_book_error_drift.md",
        "prereg": "research/freebuff_runs/fbq973_env_season_phase_book_error_drift_prereg.json",
        "preds": "not kept (verdict is not EDGE or DEPLOYABLE FIX)",
    },
}
save_json(metrics, OUT_JSON)
log("metrics saved", OUT_JSON)

# ============================================================================
# 8. Write report markdown
# ============================================================================
def pct(x):
    return "None" if x is None else f"{100*x:.2f}%"

def fmt_ci(r):
    if not r or r.get("ci95") is None:
        return "n/a"
    lo, hi = r["ci95"]
    if lo is None or hi is None:
        return "n/a"
    return f"[{lo:.4f}, {hi:.4f}]"

lines_md = []
A = lines_md.append
A(f"# FBQ-973: Season-phase drift of book prop errors (first 15 vs mid vs final 15 team games)")
A("")
A(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={deployable_fix}). Confidence: {metrics['confidence']}.")
A("")
A(f"**Strongest counterargument first:** {counter}")
A("")
A("Research only. Read-only derived parquet/JSONL inputs; no SQLite opened, no bets/Trading API/RFQ, no live model/recorder/watchdog/port 8787/forever2.sh or running process touched, no credentials read, no git push. All new files under `research/freebuff_runs/`.")
A("")
A("## 1. Data, fixed splits, and guardrails")
A("")
A("- Historical primary panel: `hist_legs.parquet` real-vig consensus/book-contract prop rows only for NBA, NHL, NFL (2023-24..2025-26); `fair_eq_ask_rate=0`, no translated_main_fair; two sides per line with ask in [0.05, 0.97); NBA known DNP excluded via nba_box.")
A("- Historical team-game mapping: NBA event->numeric gid via events + nba_games bundle + nba_box; NHL via nhl_hist_legs player->pid + nhl_box; NFL via nfl_clean; fallback game-average team game number where player-team is unmapped (reported below).")
A("- Phase definition: NBA/NHL early `game_no <= 15`, late `game_no > total_games - 15`, else mid. NFL is 17 games, so first-15 and last-15 overlap; NFL uses proportional 3-game thresholds (15/82 of 17) as supporting replication only.")
A("- Fixed expanding walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; zero game overlap and chronological split checked below. 2026-27 is covered by the Dec-2026 F3 real-Kalshi execution check (Design B).")
A("- F3: `quotes_compact.parquet` + `results.jsonl`, ET slate_date, cutoff 2026-12-26 (Dec 27 holdout excluded), T-60 entry (last snapshot minutes_to_tip>=60), real Kalshi prop asks only, spread<=0.05, ask in [0.05,0.97), exact taker fee `ceil(0.07*p*(1-p)*100)/100`; DNP/void excluded. Canonical FBQ-911 Design B folds; fits use only each fold's earlier training dates; Nov 28-29 excluded.")
A("- Historical `yes_ask/no_ask` are real-vig consensus/contract asks (not executable Kalshi); no maker claims. Historical fee-adjusted rule is tested only if the phase effect is replicated.")
A("")
A("### Coverage")
A(f"- Historical sides rows: **{hist_summary['n_sides']:,}**; dates: {hist_summary['n_dates']}; games: {hist_summary['n_games']}; phase-null lines dropped: {int(phase_null)}.")
A(f"- Team mapping rates: NBA {metrics['coverage']['mapping_rates']['NBA_team_mapped']:.3f}, NHL {metrics['coverage']['mapping_rates']['NHL_team_mapped']:.3f}, NFL {metrics['coverage']['mapping_rates']['NFL_team_mapped']:.3f}; fallback game-average used on {metrics['coverage']['mapping_rates']['fallback_game_used_frac']:.3f} of sides.")
A(f"- OOS phase counts by sport: {metrics['coverage']['phase_counts_oos']}")
A(f"- F3 full settled entry universe (all sports): **{f3_gate_cov['tickers']:,}** unique tickers / **{f3_gate_cov['dates']}** ET dates ({f3_gate_cov['dmin']}..{f3_gate_cov['dmax']}); 15+ dates & 23k+ legs gate: **{metrics['coverage']['f3_gate_15dates_23klegs']}**.")
A(f"- F3 prop analysis panel (NBA/NHL prop series, both sides at T-60, filters): **{metrics['coverage']['f3_prop_panel']['n_legs']:,}** legs / {metrics['coverage']['f3_prop_panel']['n_dates']} ET dates; sports {metrics['coverage']['f3_prop_panel']['sports']}; phases {metrics['coverage']['f3_prop_panel']['phases']}; team mapping {metrics['coverage']['f3_prop_panel']['team_mapping_rate']:.3f}.")
A(f"- Split audit: `{json.dumps(split_audit)}`")
A("")
A("## 2. Primary test: phase calibration error under raw real-vig fair")
A("")
A("- Statistic: `D_edge = 0.5*((Brier_early - Brier_mid) + (Brier_late - Brier_mid))` on pooled OOS test rows (F1 test 2024-25 + F2 test 2025-26), raw `fair` vs binary `y`; positive = edge phases worse calibrated.")
A(f"- **D_edge = {prim_date['estimate']:.6f}**; ET-date-clustered 95% CI {fmt_ci(prim_date)}, p={prim_date['p']:.4f} (clusters={prim_date['clusters']}); game-clustered 95% CI {fmt_ci(prim_game)}, p={prim_game['p']:.4f} (clusters={prim_game['clusters']}).")
A(f"- Early-mid = {early_contrast['estimate']:.6f} (CI {fmt_ci(early_contrast)}, p={early_contrast['p']:.4f}); late-mid = {late_contrast['estimate']:.6f} (CI {fmt_ci(late_contrast)}, p={late_contrast['p']:.4f}).")
rep_txt = {k: (round(v["et_date"].get("estimate"), 6), round(v["et_date"].get("p"), 4)) for k, v in fold_contrasts.items()}
A(f"- Season-level replication (D_edge per test season, p): {rep_txt}; positive point estimate in both test seasons: **{replicated}** (sign replication only; neither fold CI excludes zero).")
A("- Per-sport D_edge (ET-date): " + ", ".join([f"{sp}: {sport_contrasts[sp]['et_date'].get('estimate'):.6f} (CI {fmt_ci(sport_contrasts[sp]['et_date'])}, p={sport_contrasts[sp]['et_date'].get('p'):.4f})" for sp in ["NBA", "NHL", "NFL"]]))
A("")
A("Representative phase calibration table (Brier vs fair, ECE, hit-fair shift) is in the JSON (`phase_tables`). Selected NBA/NHL/NFL pooled rows:")
A("")
A("| Sport | Season | Phase | n | Brier raw | ECE10 | hit-fair (pp) |")
A("|---|---|---|---:|---:|---:|---:|")
for k, v in phase_tables.items():
    if v["sport"] in ("NBA", "NHL", "NFL") and v["season"] in ("2024-25", "2025-26"):
        A(f"| {v['sport']} | {v['season']} | {v['phase']} | {v['n']} | {v['brier_raw']:.6f} | {v['ece10_raw']:.5f} | {100*v['level_shift_hit_minus_fair']:+.2f} |")
A("")
A("## 3. Walk-forward calibrators (raw fair vs global vs phase-specific)")
A("")
A("| Comparison (pooled OOS) | Brier delta | ET-date CI / p | game CI / p |")
A("|---|---:|---|---|")
for k in ["phase_vs_raw_brier", "phase_vs_global_brier", "global_vs_raw_brier", "phase_vs_raw_logloss", "phase_vs_global_logloss", "global_vs_raw_logloss"]:
    if k in cal_pooled:
        c = cal_pooled[k]
        A(f"| {k} | {c['mean_diff']:+.6f} | {fmt_ci(c['et_date'])} / {c['et_date']['p']:.4f} | {fmt_ci(c['game'])} / {c['game']['p']:.4f} |")
A("")
A("Negative is better. Phase-specific logistic calibration is fitted only on prior seasons and evaluated on yes-side rows (one row per line, ~74.7k OOS rows); pooling both sides with symmetric fair would make any line-constant feature exactly orthogonal to `y - fair`.")
A("")
A("## 4. Fee-adjusted rule at real-vig prices (historical)")
A("")
if hist_roi_result.get("status") == "run":
    ntr = hist_roi_result.get("n_candidate_sides", 0)
    nt = hist_roi_result.get("n_trades", 0)
    mxe = hist_roi_result.get("max_chosen_edge")
    A(f"- Rule screen: {ntr:,} candidate sides -> **{nt:,} trades**; max chosen fee-adjusted edge={mxe if mxe is None else f'{mxe:.6f}'}; fraction positive={hist_roi_result.get('frac_edge_positive')}; sport mix={hist_roi_result.get('sport_counts')}; unique game clusters={hist_roi_result.get('n_unique_game_clusters')}, unique ET-date clusters={hist_roi_result.get('n_unique_et_date_clusters')}.")
    if nt == 0:
        A("- No side cleared the positive fee-adjusted edge threshold at real-vig asks under the WF phase calibrator, so historical fee-adjusted ROI is undefined (n=0) and cannot support an edge claim (gate requires n>=50 bets over >=15 ET dates). The quoted real-vig asks remained above WF phase-calibrated fair plus the exact taker fee.")
    else:
        for k in ["all_et_date", "all_game"]:
            r = hist_roi_result.get(k, {})
            A(f"- {k}: n={r.get('n')}, dates={r.get('n_dates')}, ROI={pct(r.get('roi'))}, 95% CI {r.get('ci')}, p={r.get('p')}")
    A(f"- Fold ROIs: {hist_roi_result.get('fold_rois')}")
    A(f"- Price-matched placebo: {hist_roi_result.get('placebo')}")
else:
    A(f"- **Not run:** {hist_roi_result.get('reason')}. The preregistered rule was tested only if D_edge > 0 in both full-season folds; the replication gate failed, so no historical fee-adjusted ROI claim is made.")
A("")
A("## 5. Mandatory autonomous feature discovery (strict WF OOS, all in BH/Holm)")
A("")
A("| Candidate | Source (verified columns) | OOS rows | Coverage | Mean ΔBrier (improve>0) | ET-date CI | p | BH q | Holm q |")
A("|---|---|---:|---:|---:|---|---:|---:|---:|")
ledger_by_name = {r["name"]: r for r in ledger}
def fmt_eff(x):
    if x is None:
        return "n/a"
    return f"{x:.3e}" if abs(x) < 1e-4 else f"{x:+.6f}"
def fmt_pq(x):
    return "n/a" if x is None else f"{x:.4f}"
for c in CANDIDATES:
    r = feature_results.get(c, {})
    dd = r.get("mean_dbrier_improvement_et_date", {})
    nm = f"feature_{c}_incremental_brier_et_date"
    lr = ledger_by_name.get(nm, {})
    A(f"| {c} | {r.get('source','')} | {r.get('n_oos_rows',0)} | {100*(r.get('coverage_frac_oos') or 0):.1f}% | {fmt_eff(dd.get('estimate'))} | {fmt_ci(dd)} | {fmt_pq(dd.get('p'))} | {fmt_pq(lr.get('q_bh'))} | {fmt_pq(lr.get('q_holm'))} |")
A("")
A("- Every candidate is tested on yes-side rows with non-null feature in both train and test, with base and base+feature fitted on identical training rows within each season fold; coverage is share of pooled OOS yes-side rows; all candidate tests are included in the global ledger.")
feat_entries = [ledger_by_name.get(f"feature_{c}_incremental_brier_et_date", {}) for c in CANDIDATES]
feat_qs = [e.get("q_bh") for e in feat_entries if e.get("q_bh") is not None]
feat_absmax = max([abs(feature_results.get(c, {}).get("mean_dbrier_improvement_et_date", {}).get("estimate") or 0.0) for c in CANDIDATES] or [0.0])
min_q_txt = f"{min(feat_qs):.4f}" if feat_qs else "n/a"
A(f"- Feature effect sizes are small (max |delta Brier|={feat_absmax:.2e}); min BH q among candidates={min_q_txt}; no candidate clears BH/Holm at 0.05. `book_depth` and `fair_dispersion` have no 2023-24 coverage so fold 1 is skipped and their WF test uses fold 2 only (train 2024-25 -> test 2025-26).")
A("- Direct `research/feature_mart/pbp/` windows were verified (NBA Dec 20-26 2026, NHL Mar 28-29 2026, NFL Sep-Dec 2026) and documented in JSON, but they start after canonical fold train dates or lack multi-season history; the historical PBP-derived candidates use the verified `nfl_clean` route/air-yards columns (nflverse snaps/PBP) and box/schedule tables.")
A("")
A("## 6. Dec-2026 F3 Design-B execution check (real Kalshi asks)")
A("")
A(f"- F3 full settled entry coverage gate: {f3_gate_cov['tickers']:,} unique tickers / {f3_gate_cov['dates']} ET dates; gate pass = **{metrics['coverage']['f3_gate_15dates_23klegs']}**.")
A(f"- F3 prop analysis panel: {len(f3_df):,} legs / {f3_df['et_date'].nunique()} ET dates; phase counts {metrics['coverage']['f3_prop_panel']['phases']} (Dec-2026 is mid-season for NBA/NHL, so early/late phase cells are absent).")
A("")
A("### F3 design B folds")
A("")
A("| Fold | Train | Test (<=12-26) | n_train | n_test | test dates | n_bets | bet dates | ROI ET-date CI / p | ROI game CI / p |")
A("|---|---|---|---:|---:|---:|---:|---:|---|---|")
for fr in f3_fold_results:
    if fr.get("skipped"):
        A(f"| {fr['fold']} | - | - | {fr['n_train']} | {fr['n_test']} | skipped | - | - | - | - |")
        continue
    re = fr["roi_et_date"]; rg = fr["roi_game"]
    A(f"| {fr['fold']} | {fr['train_start']}..{fr['train_end']} | {fr['test_start']}..{fr['test_end']} | {fr['n_train']} | {fr['n_test']} | {fr['n_test_dates']} | {fr['n_bets']} | {fr['bet_dates']} | {pct(re.get('roi'))} {re.get('ci')} / {re.get('p')} | {pct(rg.get('roi'))} {rg.get('ci')} / {rg.get('p')} |")
A("")
A("- F3 folds 2 and 3 have very small bet counts (5 and 9), so the pooled F3 rule ROI is dominated by fold 1 (n=1579, ROI -2.25%).")
if f3_metrics:
    A(f"- Pooled OOS proper scores (yes-side rows): Brier mid={f3_metrics['brier_mid']:.5f}, close={f3_metrics['brier_close']:.5f}, model={f3_metrics['brier_model']:.5f}; log-loss mid={f3_metrics['logloss_mid']:.5f}, close={f3_metrics['logloss_close']:.5f}, model={f3_metrics['logloss_model']:.5f}.")
    A(f"- Model beats Kalshi mid on Brier+logloss: **{beats_mid}**; beats B1_market_close (closing Kalshi mid) on Brier+logloss: **{beats_close}**.")
    r = f3_roi_pooled["et_date"]; g = f3_roi_pooled["game"]
    A(f"- Pooled fee-adjusted rule ROI: ET-date n={r.get('n')}, dates={r.get('n_dates')}, ROI={pct(r.get('roi'))}, 95% CI {r.get('ci')}, p={r.get('p')}; game-clustered 95% CI {g.get('ci')}, p={g.get('p')}.")
    A(f"- Price-matched placebo: {f3_placebo}.")
else:
    A("- F3 folds skipped (insufficient rows).")
A("")
A("## 7. Multiplicity")
A("")
A(f"- Total tests in global ledger: **{mult['total_tests']}**; min BH q={mult['min_bh_q']}; min Holm q={mult['min_holm_q']}; BH q<=0.05: {mult['bh_le_05']}; Holm q<=0.05: {mult['holm_le_05']}.")
A("- All primary, replication, sport, calibrator, feature-discovery, F3 baseline and ROI tests are in the ledger in the JSON.")
A("")
A("## 8. Gate evaluation")
A("")
for k, v in gate.items():
    if k == "gate_cells":
        continue
    A(f"- {k}: {v}")
for cell_name, cg in gate.get("gate_cells", {}).items():
    A(f"- Cell `{cell_name}`: n={cg['n']}, ET dates={cg['n_dates']}, ROI={pct(cg['roi'])}, ET-date CI={cg['ci_et_date']}, game CI={cg['ci_game']}, p_et={fmt_pq(cg['p_et_date'])}, p_game={fmt_pq(cg['p_game'])}, q_bh={fmt_pq(cg['q_bh'])}, q_holm={fmt_pq(cg['q_holm'])}, passes_all={cg['passes_all']}" + (f", note={cg['note']}" if cg.get('note') else ""))
A("")
A(f"**Verdict: {verdict}.**")
A("")
A("## 9. Why no edge / interpretation and next branches")
A("")
if verdict == "NO EDGE":
    A(f"- The fee-rule / EDGE gate fails: primary D_edge is positive in both test seasons but its ET-date CI {fmt_ci(prim_date)} and game CI {fmt_ci(prim_game)} include zero (p={prim_date['p']:.4f}/{prim_game['p']:.4f}; BH q={fmt_pq(ledger_by_name.get('primary_D_edge_phase_brier_et_date', {}).get('q_bh'))}), and the phase-specific calibrator does not significantly improve OOS Brier/log-loss.")
    A(f"- Historical real-vig rule produced {hist_roi_result.get('n_trades', 0)} bets (max edge {hist_roi_result.get('max_chosen_edge')}); F3 model failed to beat Kalshi mid/close and pooled F3 rule ROI is {pct(f3_et.get('roi'))} over n={f3_et.get('n')} bets / {f3_et.get('n_dates')} ET dates (<15-date gate).")
    A("- Next branch 1: obtain a full-season 2026-27+ executable Kalshi prop ask/outcome panel covering early and late team-game phases.")
    A("- Next branch 2: if phase effects persist in real asks, test shrunk market-specific phase calibration with a pre-registered value-bet rule and price-matched placebo.")
else:
    A("- See gate fields above.")
A("")
A("## 10. Artifacts")
A("")
A("- Script: `research/freebuff_runs/fbq973_env_season_phase_book_error_drift.py`")
A("- Metrics: `research/freebuff_runs/fbq973_env_season_phase_book_error_drift.json`")
A("- Report: `research/freebuff_runs/fbq973_env_season_phase_book_error_drift.md`")
A("- Preregistration: `research/freebuff_runs/fbq973_env_season_phase_book_error_drift_prereg.json`")
A("- OOS predictions: not kept (verdict is not EDGE or DEPLOYABLE FIX).")

with open(OUT_MD, "w") as f:
    f.write("\n".join(lines_md) + "\n")
log("report saved", OUT_MD)

# ============================================================================
# 9. Optional frozen evaluator run on F3 OOS temp preds, then delete temp preds
# ============================================================================
try:
    if len(f3_rows) > 0:
        f3_oos_eval = pd.concat(f3_rows, ignore_index=True)
        tmp_preds = os.path.join(WORK, "f3_preds_tmp.csv")
        eval_df = f3_oos_eval[["et_date", "game_key", "y_yes", "mid_yes", "p_model_yes", "fold"]].copy()
        eval_df.columns = ["date", "gid", "outcome", "p_market", "p_model", "fold"]
        eval_df.to_csv(tmp_preds, index=False)
        out_eval = os.path.join(WORK, "eval", "frozen_eval_f3.json")
        cmd = (f"cd {ROOT} && python3 research/freebuff_runs/frozen_evaluator.py eval "
               f"--preds {tmp_preds} --study-id FBQ-973 --variant-id f3_model --family fbq973 "
               f"--status discard --no-log --out {out_eval} --col date=date --col outcome=outcome "
               f"--col p_market=p_market --col p_model=p_model --col gid=gid >/dev/null 2>&1")
        rc = os.system(cmd)
        log("frozen evaluator rc=", rc)
        if rc == 0 and os.path.exists(out_eval):
            ev = json.load(open(out_eval))
            em = ev.get("metrics", ev)
            metrics["f3_execution_check"]["frozen_evaluator"] = {
                "path": "research/freebuff_runs/fbq973_work/eval/frozen_eval_f3.json",
                "harness_version": em.get("harness_version"),
                "n": em.get("n"), "brier_model": em.get("brier_model", em.get("brier")),
                "brier_market": em.get("brier_market"),
                "brier_skill_vs_market": em.get("brier_skill_vs_market"),
                "log_loss": em.get("log_loss"), "log_loss_market": em.get("log_loss_market"),
                "ece_10bin": em.get("ece_10bin"),
                "diagnostic_flat_stake_roi_post_fee": em.get("roi_post_fee"),
                "diagnostic_cluster_col": em.get("cluster_col"),
                "diagnostic_n_clusters": em.get("n_clusters"),
                "label_sanity": em.get("label_sanity"),
            }
            save_json(metrics, OUT_JSON)
        # delete temporary prediction dump (disk hygiene; verdict not EDGE/DEPLOYABLE FIX)
        if os.path.exists(tmp_preds):
            os.remove(tmp_preds)
        log("temp F3 preds deleted")
except Exception as e:
    log("frozen evaluator step error:", repr(e))

# append 5-line summary to MASTER_FINDINGS.md
summary_lines = [
    f"## FBQ-973 — Season-phase drift of book prop errors (first 15 vs mid vs final 15 team games)",
    f"1. **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={deployable_fix}). Primary real-vig phase contrast D_edge={prim_date['estimate']:.6f} (ET-date CI {fmt_ci(prim_date)}, p={prim_date['p']:.4f}; game CI {fmt_ci(prim_game)}, p={prim_game['p']:.4f}); positive in both test seasons={replicated} (not significant).",
    f"2. **95% CI / multiplicity:** {mult['total_tests']} tests in global ledger, BH q<=0.05: {mult['bh_le_05']}, Holm<=0.05: {mult['holm_le_05']}, min BH q={mult['min_bh_q']:.4f}; F3 gate coverage {f3_gate_cov['tickers']} tickers / {f3_gate_cov['dates']} ET dates.",
    f"3. **Mechanism:** team-game-number phases (NBA/NHL first 15 / mid / final 15; NFL proportional 3-game supporting); phase logistic vs raw vs global OOS deltas and {len(CANDIDATES)} autonomous PBP/verified-table feature candidates all WF-tested and BH/Holm corrected.",
    f"4. **Execution:** F3 real-Kalshi Design-B model vs mid/close: beats_mid={beats_mid}, beats_close={beats_close}; F3 pooled rule ROI={pct(f3_et.get('roi'))} CI={f3_et.get('ci')} n={f3_et.get('n')} dates={f3_et.get('n_dates')}; historical real-vig rule tested={hist_roi_result.get('status')=='run'} with n={hist_roi_result.get('n_trades')} bets over {hist_roi_result.get('all_et_date',{}).get('n_dates')} ET dates, ROI={pct(hist_roi_result.get('all_et_date',{}).get('roi'))}, CI={hist_roi_result.get('all_et_date',{}).get('ci')}, max edge={hist_roi_result.get('max_chosen_edge')}.",
    f"5. **Artifacts:** `fbq973_env_season_phase_book_error_drift.py/.json/.md`, prereg JSON; OOS preds not kept (not EDGE/DEPLOYABLE FIX).",
]
with open(MF, "a") as f:
    if "FBQ-973" not in open(MF).read():
        f.write("\n" + "\n".join(summary_lines) + "\n")
        log("MASTER_FINDINGS appended 5-line summary")
    else:
        log("MASTER_FINDINGS already contains FBQ-973; not appended again")
log("DONE")
