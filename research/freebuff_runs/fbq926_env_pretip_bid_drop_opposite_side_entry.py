#!/usr/bin/env python3
"""FBQ-926: Child of FBQ-903 (mirror of FBQ-925) -- after a pre-tip bid drop
(T-120 -> T-30) of >= X cents excluding spread-widening events, buy the
OPPOSITE side at its real T-30 ask, hold to settlement, vs a price-matched
no-drop placebo.

Research only.  Read-only inputs (derived parquet / jsonl).  All outputs are
written only under research/freebuff_runs/.  Local lightweight DuckDB + NumPy
(memory_limit 350 MB, 1 thread).  No SQLite opened, no bets, no RFQ/order API,
no secrets, no git commit/push.

Guardrails honoured:
  * CoS-064 (1): no translated_main_fair / zero-vig synthetic rows.  Real
    Kalshi bid/ask only; exact Kalshi taker fee $ceil(7*p*(1-p) cents)/100 on
    the bought (opposite) side's entry ask; spread <= 0.05; settled yes/no
    finalized only (void/DNP excluded).
  * CoS-064 (2): every UTC game_start_utc is converted to America/New_York ET
    slate_date before joining; F3 uses the FULL multi-date quote_time_log +
    results.jsonl Dec-2026 coverage (>=15 ET dates, >=23k legs), never a
    single-date slice.  Nov 28-29 excluded (not in window).
  * CoS-064 (3): taker-only; NO maker-ROI claim anywhere.

Design (pre-registered):
  * Trigger side: for each (ticker, side), first valid real quote in
    [T, T+45) minutes_to_tip (T = 120 min primary; 180/90/60 sensitivity),
    and entry quote in [30, 75) (30 min primary; 60 sensitivity).
    bid_drop_c = bid(start) - bid(entry).  Spread-widening events excluded:
    require start and entry spread <= 0.05 AND entry spread <= start spread
    (allow-widen sensitivity config reported separately).
  * Entry: when bid_drop_c >= X on the trigger side, buy the OPPOSITE side
    (same ticker, other side) at its own real T-30 ask; exact taker fee; hold
    to settlement (payout 1 if opposite side wins).
  * Threshold grid X in {1,2,3,4,5,7,10,15,20} cents, swept on train
    (ET 2026-12-03..2026-12-10), frozen on best train fee-adjusted ROI among
    thresholds with >= 50 train triggers (primary config), tested OOS
    (ET 2026-12-11..2026-12-27).
  * Placebo per cell: price-matched no-drop sides (bid_drop_c <= 0) matched
    within (ET date, bought-side entry ask cent) to the triggered ask-cent
    distribution (5c-bin / date / global fallbacks).
  * Statistics: two-way cluster bootstrap (ET date x game) 95% CIs and
    one-sided p; BH + Holm over the union family of all tested cells.
"""
import json
import math
import os
import time
import warnings

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = "/workspace/master-betting"
OUT_DIR = os.path.join(ROOT, "research/freebuff_runs")
STEM = "fbq926_env_pretip_bid_drop_opposite_side_entry"
OUT_JSON = os.path.join(OUT_DIR, STEM + ".json")
OUT_MD = os.path.join(OUT_DIR, STEM + ".md")
OUT_PREDS = os.path.join(OUT_DIR, STEM + "_preds.csv")

QTL_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
MANIFEST = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/manifest.jsonl")
RESULTS = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
DATA = os.path.join(ROOT, "research/runpod_gpu/batch19_build/data")
NBA_G = os.path.join(DATA, "nba_games.parquet")
NHL_G = os.path.join(DATA, "nhl_games.parquet")
NFL_G = os.path.join(DATA, "nfl_games.parquet")
NBA_BOX = os.path.join(DATA, "nba_box_player_games.parquet")
NHL_BOX = os.path.join(DATA, "nhl_box_player_games.parquet")
NBA_INJ = os.path.join(DATA, "nba_injury_snapshots.parquet")
PREGAME_SNAPS = os.path.join(DATA, "kalshi_pregame_snapshots.parquet")

DATE_MIN, DATE_MAX = "2026-12-03", "2026-12-27"
TRAIN_MIN, TRAIN_MAX = "2026-12-03", "2026-12-10"
TEST_MIN, TEST_MAX = "2026-12-11", "2026-12-27"
MAX_SPREAD = 0.05
THRESH_C = [1, 2, 3, 4, 5, 7, 10, 15, 20]
FREEZE_MIN_TRAIN_TRIGGERS = 50
REF_THRESH_C = 5
B_BOOT_PRIMARY = 2000
B_BOOT_SENS = 1000
B_FEAT = 1000
SEED = 20261228

CONFIGS = [
    {"tag": "W120_30_band05_95_nowiden", "ws": 120, "we": 30, "blo": 0.05, "bhi": 0.95, "nowiden": True, "primary": True},
    {"tag": "W180_30_band05_95_nowiden", "ws": 180, "we": 30, "blo": 0.05, "bhi": 0.95, "nowiden": True, "primary": False},
    {"tag": "W90_30_band05_95_nowiden", "ws": 90, "we": 30, "blo": 0.05, "bhi": 0.95, "nowiden": True, "primary": False},
    {"tag": "W120_60_band05_95_nowiden", "ws": 120, "we": 60, "blo": 0.05, "bhi": 0.95, "nowiden": True, "primary": False},
    {"tag": "W120_30_band35_80_nowiden", "ws": 120, "we": 30, "blo": 0.35, "bhi": 0.80, "nowiden": True, "primary": False},
    {"tag": "W120_30_band10_90_nowiden", "ws": 120, "we": 30, "blo": 0.10, "bhi": 0.90, "nowiden": True, "primary": False},
    {"tag": "W120_30_band05_95_allowwiden", "ws": 120, "we": 30, "blo": 0.05, "bhi": 0.95, "nowiden": False, "primary": False},
]

T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


# ------------------------------------------------------------------ helpers
def fee_arr(price_c):
    """Vectorised exact Kalshi taker fee (dollars) from integer-cent prices:
    $ceil(7*p*(1-p) cents)/100."""
    p = np.asarray(price_c, float) / 100.0
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def ci_of(a):
    return [float(np.quantile(a, 0.025)), float(np.quantile(a, 0.975))]


def twoway_boot(v, dates, games, B=B_BOOT_PRIMARY, seed=SEED, chunk=200):
    """Two-way cluster bootstrap (ET slate_date x game) on the mean of v.
    Returns point, 95% CI, one-sided p(H0: mean<=0)."""
    v = np.asarray(v, float)
    dates = np.asarray(dates).astype(str)
    games = np.asarray(games).astype(str)
    ok = np.isfinite(v)
    if ok.sum() < 2:
        return {"mean": float(np.nanmean(v)) if len(v) else float("nan"),
                "ci_low": float("nan"), "ci_high": float("nan"),
                "p_pos": float("nan"), "n": int(ok.sum())}
    v = v[ok]
    dates = dates[ok]
    games = games[ok]
    point = float(v.mean())
    d_u, d_inv = np.unique(dates, return_inverse=True)
    g_u, g_inv = np.unique(games, return_inverse=True)
    cell_key = d_inv.astype(np.int64) * len(g_u) + g_inv
    c_u, c_inv = np.unique(cell_key, return_inverse=True)
    c_sum = np.bincount(c_inv, weights=v, minlength=len(c_u))
    c_cnt = np.bincount(c_inv, minlength=len(c_u)).astype(float)
    c_di = (c_u // len(g_u)).astype(int)
    c_gi = (c_u % len(g_u)).astype(int)
    D, G = len(d_u), len(g_u)
    rng = np.random.default_rng(seed)
    bd = rng.integers(0, D, size=(B, D))
    bg = rng.integers(0, G, size=(B, G))
    rows_d = np.repeat(np.arange(B), D)
    bd_cnt = np.bincount(rows_d * D + bd.ravel(), minlength=B * D).reshape(B, D).astype(np.float32)
    rows_g = np.repeat(np.arange(B), G)
    bg_cnt = np.bincount(rows_g * G + bg.ravel(), minlength=B * G).reshape(B, G).astype(np.float32)
    boot = np.empty(B, dtype=float)
    for st in range(0, B, chunk):
        en = min(B, st + chunk)
        w = bd_cnt[st:en][:, c_di].astype(np.float64) * bg_cnt[st:en][:, c_gi].astype(np.float64)
        num = w @ c_sum
        den = w @ c_cnt
        boot[st:en] = num / np.maximum(den, 1e-12)
    p = float((np.sum(boot <= 0.0) + 1.0) / (B + 1.0))
    lo, hi = ci_of(boot)
    return {"mean": point, "ci_low": lo, "ci_high": hi, "p_pos": p, "n": int(len(v))}


def _rank_avg(a):
    a = np.asarray(a, float)
    n = len(a)
    order = np.argsort(a, kind="mergesort")
    ranks = np.empty(n, float)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and a[order[j + 1]] == a[order[i]]:
            j += 1
        r = 0.5 * (i + j) + 1.0
        ranks[order[i:j + 1]] = r
        i = j + 1
    return ranks


def spearman(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 10:
        return np.nan, int(ok.sum())
    rx = _rank_avg(x[ok])
    ry = _rank_avg(y[ok])
    rx = rx - rx.mean()
    ry = ry - ry.mean()
    den = math.sqrt((rx * rx).sum() * (ry * ry).sum())
    if den <= 1e-12:
        return np.nan, int(ok.sum())
    return float((rx * ry).sum() / den), int(ok.sum())


def spearman_date_boot(x, y, dates, B=B_FEAT, seed=SEED):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    dates = np.asarray(dates).astype(str)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 10:
        return np.nan, np.nan, int(ok.sum())
    x, y, dates = x[ok], y[ok], dates[ok]
    rx = _rank_avg(x)
    ry = _rank_avg(y)
    rx = rx - rx.mean()
    ry = ry - ry.mean()
    den0 = max(math.sqrt((rx * rx).sum() * (ry * ry).sum()), 1e-12)
    point = float((rx * ry).sum() / den0)
    c_u, c_idx = np.unique(dates, return_inverse=True)
    G = len(c_u)
    sxy = np.bincount(c_idx, weights=rx * ry, minlength=G)
    sxx = np.bincount(c_idx, weights=rx * rx, minlength=G)
    syy = np.bincount(c_idx, weights=ry * ry, minlength=G)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    num = sxy[idx].sum(axis=1)
    den = np.sqrt(np.maximum(sxx[idx].sum(axis=1) * syy[idx].sum(axis=1), 1e-12))
    boot = num / den
    p = float((np.sum(boot <= 0.0) + 1.0) / (B + 1.0))
    return point, p, int(ok.sum())


def bh_holm(items):
    items = [(k, float(p)) for k, p in items if p is not None and np.isfinite(p)]
    m = len(items)
    out = {}
    if m == 0:
        return out, 0, 0
    order = sorted(range(m), key=lambda i: items[i][1])
    q_bh = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        q = min(prev, items[i][1] * m / rank)
        prev = q
        q_bh[i] = q
    q_holm = [1.0] * m
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        pq = min(1.0, items[i][1] * (m - rank + 1))
        prev = max(prev, pq)
        q_holm[i] = prev
    for i, (k, p) in enumerate(items):
        out[k] = {"p": float(p), "q_bh": float(min(1.0, q_bh[i])),
                  "q_holm": float(min(1.0, q_holm[i]))}
    n_bh = sum(out[k]["q_bh"] <= 0.05 for k, _ in items)
    n_holm = sum(out[k]["q_holm"] <= 0.05 for k, _ in items)
    return out, n_bh, n_holm


# ------------------------------------------------------------------ data load
def load_results():
    res = {}
    n_rows = 0
    n_yesno = 0
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            n_rows += 1
            t = r.get("ticker")
            rv = str(r.get("result", "")).lower()
            st = str(r.get("status", "")).lower()
            if t and rv in ("yes", "no") and st in ("finalized", "determined"):
                res[t] = rv
                n_yesno += 1
    return res, n_rows, n_yesno


def load_manifest():
    n_files, n_rows = 0, 0
    dmin, dmax = None, None
    with open(MANIFEST) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                m = json.loads(line)
            except Exception:
                continue
            n_files += 1
            nr = m.get("rows") or m.get("n_rows") or m.get("row_count") or 0
            try:
                n_rows += int(nr)
            except Exception:
                pass
            ts = m.get("snapshot_ts_utc") or m.get("snapshot_id") or ""
            if ts:
                d = str(ts)[:10]
                dmin = d if dmin is None or d < dmin else dmin
                dmax = d if dmax is None or d > dmax else dmax
    return {
        "n_files": n_files, "rows_sum": n_rows,
        "ts_min": dmin, "ts_max": dmax}


def normalize_name(s):
    if s is None:
        return ""
    s = str(s).lower().strip()
    for ch in ["'", ".", ",", "-", "_"]:
        s = s.replace(ch, " ")
    s = " ".join(s.split())
    return s


def build_external_features():
    """Causal (strictly prior-date) box-score + schedule features."""
    ext = {}

    games_long = []
    try:
        g = pd.read_parquet(NBA_G)
        for _, r in g[["date", "home", "away"]].dropna(subset=["date"]).iterrows():
            games_long.append(("NBA", str(r["home"]), str(r["date"])))
            games_long.append(("NBA", str(r["away"]), str(r["date"])))
    except Exception:
        pass
    try:
        g = pd.read_parquet(NHL_G)
        for _, r in g[["date", "home", "away"]].dropna(subset=["date"]).iterrows():
            games_long.append(("NHL", str(r["home"]), str(r["date"])))
            games_long.append(("NHL", str(r["away"]), str(r["date"])))
    except Exception:
        pass
    try:
        g = pd.read_parquet(NFL_G)
        for _, r in g[["gameday", "home_team", "away_team"]].dropna(subset=["gameday"]).iterrows():
            games_long.append(("NFL", str(r["home_team"]), str(r["gameday"])))
            games_long.append(("NFL", str(r["away_team"]), str(r["gameday"])))
    except Exception:
        pass
    if games_long:
        gl = pd.DataFrame(games_long, columns=["sport", "team", "date"])
        gl = gl.drop_duplicates()
        gl["dt"] = pd.to_datetime(gl["date"], errors="coerce")
        gl = gl.dropna(subset=["dt"]).sort_values(["sport", "team", "dt"])
        gl["prev_dt"] = gl.groupby(["sport", "team"])["dt"].shift(1)
        gl["rest_days"] = (gl["dt"] - gl["prev_dt"]).dt.days
        gl["rest_days"] = gl["rest_days"].where(gl["rest_days"] <= 14)
        rest_map = {(r.sport, r.team, r.dt.strftime("%Y-%m-%d")): r.rest_days
                    for r in gl.itertuples() if pd.notna(r.rest_days)}
    else:
        rest_map = {}
    ext["rest_map"] = rest_map

    box_frames = []
    try:
        b = pd.read_parquet(NBA_BOX)
        b["sport"] = "NBA"
        b["player_n"] = b["player"].map(normalize_name)
        b["starter_f"] = b["starter"].astype(float)
        b["dnp_f"] = b["dnp"].astype(float)
        b["pts"] = pd.to_numeric(b["pts"], errors="coerce")
        b["reb"] = pd.to_numeric(b["reb"], errors="coerce")
        b["ast"] = pd.to_numeric(b["ast"], errors="coerce")
        b["tpm"] = pd.to_numeric(b["tpm"], errors="coerce")
        b["minutes"] = pd.to_numeric(b["minutes"], errors="coerce")
        box_frames.append(b[["sport", "player_n", "date", "team", "starter_f", "dnp_f",
                             "minutes", "pts", "reb", "ast", "tpm"]])
    except Exception:
        pass
    try:
        b = pd.read_parquet(NHL_BOX)
        b["sport"] = "NHL"
        b["player_n"] = b["player"].map(normalize_name)
        b["starter_f"] = np.nan
        b["dnp_f"] = np.nan
        b["pts"] = pd.to_numeric(b["pts"], errors="coerce")
        b["reb"] = np.nan
        b["ast"] = pd.to_numeric(b["ast"], errors="coerce")
        b["tpm"] = np.nan
        b["minutes"] = pd.to_numeric(b["minutes"], errors="coerce")
        b["sog"] = pd.to_numeric(b.get("sog"), errors="coerce") if "sog" in b.columns else np.nan
        box_frames.append(b[["sport", "player_n", "date", "team", "starter_f", "dnp_f",
                             "minutes", "pts", "reb", "ast", "tpm", "sog"]])
    except Exception:
        pass
    if box_frames:
        box = pd.concat(box_frames, ignore_index=True, sort=False)
        box["dt"] = pd.to_datetime(box["date"].astype(str), errors="coerce")
        box = box.dropna(subset=["dt", "player_n"])
        box = box[box["player_n"] != ""]
        box = box.sort_values(["sport", "player_n", "dt", "team"])
        box["team"] = box["team"].astype(str)
        box["date_s"] = box["dt"].dt.strftime("%Y-%m-%d")
        rolled = {}
        gcols = ["sport", "player_n"]
        for col in ["pts", "reb", "ast", "tpm", "sog", "minutes", "starter_f", "dnp_f"]:
            if col in box.columns:
                rolled[col + "_r5"] = (box.groupby(gcols)[col]
                                       .transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean()))
        for k, v in rolled.items():
            box[k] = v
        box["last_team"] = box.groupby(gcols)["team"].shift(1)
        ext["box"] = box[["sport", "player_n", "date_s", "team", "last_team"] +
                         [c for c in box.columns if c.endswith("_r5")]]
    else:
        ext["box"] = pd.DataFrame()
    return ext


# ------------------------------------------------------------------ entries
def load_entries_for_window(con, cfg, res, ver):
    """Load trigger-side bid paths, join the opposite side's real T-30 quote,
    and build opposite-side buy-at-ask entries."""
    ws, we, blo, bhi, tag = cfg["ws"], cfg["we"], cfg["blo"], cfg["bhi"], cfg["tag"]
    nowiden = bool(cfg["nowiden"])
    q = f"""
    WITH base AS (
      SELECT ticker, side, sport, series, market_type, game_key, game_id, player, team,
             line, game_start_utc, minutes_to_tip, bid, ask, yes_bid_size, yes_ask_size,
             volume, open_interest, model_p, injury_status,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date,
             CASE WHEN minutes_to_tip >= {ws} AND minutes_to_tip < {ws + 45} THEN 1 ELSE 2 END AS win
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND minutes_to_tip > 0
        AND ask_valid = true AND bid > 0 AND ask > 0 AND ask >= bid AND (ask - bid) <= {MAX_SPREAD}
        AND ( (minutes_to_tip >= {ws} AND minutes_to_tip < {ws + 45})
              OR (minutes_to_tip >= {we} AND minutes_to_tip < {we + 45}) )
        AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
            BETWEEN DATE '{DATE_MIN}' AND DATE '{DATE_MAX}'
    ), r AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side, win ORDER BY minutes_to_tip ASC) rn
      FROM base
    ), pv AS (
      SELECT ticker, side,
        MAX(CASE WHEN win=1 THEN minutes_to_tip END) AS start_mtt,
        MAX(CASE WHEN win=1 THEN bid END) AS bid_start,
        MAX(CASE WHEN win=1 THEN ask END) AS ask_start,
        MAX(CASE WHEN win=2 THEN minutes_to_tip END) AS entry_mtt,
        MAX(CASE WHEN win=2 THEN bid END) AS bid,
        MAX(CASE WHEN win=2 THEN ask END) AS ask,
        MAX(CASE WHEN win=2 THEN yes_bid_size END) AS yes_bid_size,
        MAX(CASE WHEN win=2 THEN yes_ask_size END) AS yes_ask_size,
        MAX(CASE WHEN win=2 THEN volume END) AS volume,
        MAX(CASE WHEN win=2 THEN open_interest END) AS open_interest,
        MAX(CASE WHEN win=2 THEN model_p END) AS model_p,
        MAX(CASE WHEN win=2 THEN injury_status END) AS injury_status,
        MAX(CASE WHEN win=2 THEN sport END) AS sport,
        MAX(CASE WHEN win=2 THEN series END) AS series,
        MAX(CASE WHEN win=2 THEN market_type END) AS market_type,
        MAX(CASE WHEN win=2 THEN game_key END) AS game_key,
        MAX(CASE WHEN win=2 THEN game_id END) AS game_id,
        MAX(CASE WHEN win=2 THEN player END) AS player,
        MAX(CASE WHEN win=2 THEN team END) AS team,
        MAX(CASE WHEN win=2 THEN line END) AS line,
        MAX(CASE WHEN win=2 THEN game_start_utc END) AS game_start_utc,
        MAX(CASE WHEN win=2 THEN slate_date END) AS slate_date
      FROM r
      WHERE rn = 1
      GROUP BY ticker, side
    )
    SELECT * FROM pv
    WHERE start_mtt IS NOT NULL AND bid_start IS NOT NULL AND ask_start IS NOT NULL
      AND entry_mtt IS NOT NULL AND bid IS NOT NULL AND ask IS NOT NULL
      AND start_mtt > entry_mtt
    """
    raw = con.execute(q).fetchdf()
    ver[f"valid_quotes_{tag}"] = int(len(raw))
    if len(raw) == 0:
        return pd.DataFrame()
    raw["slate_date"] = raw["slate_date"].astype(str)
    raw["side_l"] = raw["side"].astype(str).str.lower()
    for c in ["bid_start", "ask_start", "bid", "ask"]:
        raw[c + "_c"] = np.round(raw[c].astype(float) * 100).astype(int)
    raw["start_spread_c"] = raw["ask_start_c"] - raw["bid_start_c"]
    raw["entry_spread_c"] = raw["ask_c"] - raw["bid_c"]
    raw["bid_drop_c"] = raw["bid_start_c"] - raw["bid_c"]
    raw["ask_rise_c_trig"] = raw["ask_c"] - raw["ask_start_c"]
    raw["result"] = raw["ticker"].map(res)
    n_settled = int(raw["result"].isin(["yes", "no"]).sum())
    raw = raw[raw["result"].isin(["yes", "no"])].copy()
    ver[f"settled_{tag}"] = n_settled
    if len(raw) == 0:
        return pd.DataFrame()

    left = raw.copy()
    left["opp_side"] = np.where(left["side_l"] == "yes", "no", "yes")
    right = raw[["ticker", "side_l", "entry_mtt", "entry_spread_c", "ask_c", "bid_c",
                 "ask_start_c", "bid_start_c", "yes_bid_size", "yes_ask_size",
                 "model_p", "volume", "open_interest", "injury_status"]].copy()
    right = right.rename(columns={
        "side_l": "opp_side_r", "entry_mtt": "opp_entry_mtt",
        "entry_spread_c": "opp_entry_spread_c", "ask_c": "opp_ask_c",
        "bid_c": "opp_bid_c", "ask_start_c": "opp_ask_start_c",
        "bid_start_c": "opp_bid_start_c", "yes_bid_size": "opp_bid_size",
        "yes_ask_size": "opp_ask_size", "model_p": "opp_model_p",
        "volume": "opp_volume", "open_interest": "opp_open_interest",
        "injury_status": "opp_injury_status"})
    m = left.merge(right, left_on=["ticker", "opp_side"], right_on=["ticker", "opp_side_r"],
                   how="inner")
    m = m[(m["opp_entry_mtt"] - m["entry_mtt"]).abs() <= 1.5].copy()
    ver[f"matched_opp_{tag}"] = int(len(m))
    if len(m) == 0:
        return pd.DataFrame()
    if nowiden:
        keep = m["entry_spread_c"] <= m["start_spread_c"]
        ver[f"spread_widen_excluded_{tag}"] = int((~keep).sum())
        m = m[keep].copy()
    else:
        ver[f"spread_widen_excluded_{tag}"] = 0
    ver[f"after_nowiden_{tag}"] = int(len(m))
    blo_c, bhi_c = int(round(blo * 100)), int(round(bhi * 100))
    m = m[(m["opp_ask_c"] >= blo_c) & (m["opp_ask_c"] <= bhi_c)].copy()
    ver[f"after_band_{tag}"] = int(len(m))
    if len(m) == 0:
        return pd.DataFrame()

    m["opp_entry_spread_c"] = m["opp_entry_spread_c"].astype(int)
    m["start_spread_c"] = m["start_spread_c"].astype(int)
    m["entry_spread_c"] = m["entry_spread_c"].astype(int)
    m["bid_drop_c"] = m["bid_drop_c"].astype(int)
    m["opp_ask_rise_c"] = (m["opp_ask_c"] - m["opp_ask_start_c"]).astype(int)
    m["opp_bid_rise_c"] = (m["opp_bid_c"] - m["opp_bid_start_c"]).astype(int)
    m["ask_drop_c"] = (m["ask_start_c"] - m["ask_c"]).astype(int)
    m["spread_widen_c"] = (m["entry_spread_c"] - m["start_spread_c"]).astype(int)
    m["hit"] = (m["opp_side"].astype(str).str.lower() ==
                m["result"].astype(str).str.lower()).astype(int)
    m["sid"] = np.arange(len(m), dtype=np.int64)
    m["game_key"] = m["game_key"].fillna(m["game_id"].astype(str)).astype(str)
    m["player_n"] = m["player"].map(normalize_name).where(m["player"].notna(), "")
    m["stake"] = m["opp_ask_c"].to_numpy(float) / 100.0 + fee_arr(m["opp_ask_c"].to_numpy())
    m["pnl"] = m["hit"].to_numpy(float) - m["stake"].to_numpy()
    m["roi"] = m["pnl"].to_numpy(float) / m["stake"].to_numpy()
    m["mid"] = (m["opp_bid_c"].to_numpy(float) + m["opp_ask_c"].to_numpy(float)) / 200.0
    m["start_mtt"] = m["start_mtt"].astype(float)
    m["entry_mtt"] = m["entry_mtt"].astype(float)
    m["opp_entry_mtt"] = m["opp_entry_mtt"].astype(float)
    ver[f"entry_counts_{tag}"] = int(len(m))
    ver[f"entry_dates_{tag}"] = int(m["slate_date"].nunique())
    return m


def price_matched_no_drop(entries, trig_mask, ctrl_mask):
    """Price-matched placebo: for each triggered row, mean ROI of no-drop control
    rows in the same (ET date, bought-side entry ask cent); fall back to
    (date, 5c ask bin), then date, then global control mean.
    Returns idx_tr, matched, diff, levels."""
    idx_all = np.arange(len(entries))
    idx_tr = idx_all[trig_mask]
    roi = entries["roi"].to_numpy(float)
    d = entries["slate_date"].to_numpy()
    a = entries["opp_ask_c"].to_numpy(np.int64)
    ctrl = ctrl_mask & np.isfinite(roi)
    if len(idx_tr) == 0 or ctrl.sum() == 0:
        return idx_tr, np.full(len(idx_tr), np.nan), np.full(len(idx_tr), np.nan), np.zeros(len(idx_tr), int)
    cdf = pd.DataFrame({"d": d[ctrl], "a": a[ctrl], "a5": (a[ctrl] // 5) * 5,
                        "roi": roi[ctrl]})
    m1 = cdf.groupby(["d", "a"])["roi"].mean().rename("m1").reset_index()
    m2 = cdf.groupby(["d", "a5"])["roi"].mean().rename("m2").reset_index()
    m3 = cdf.groupby(["d"])["roi"].mean().rename("m3").reset_index()
    m0 = float(cdf["roi"].mean())
    tdf = pd.DataFrame({"idx": idx_tr, "d": d[idx_tr], "a": a[idx_tr],
                        "a5": (a[idx_tr] // 5) * 5})
    tdf = tdf.merge(m1, on=["d", "a"], how="left")
    tdf = tdf.merge(m2, on=["d", "a5"], how="left")
    tdf = tdf.merge(m3, on=["d"], how="left")
    lvl = np.where(tdf["m1"].notna(), 1,
                   np.where(tdf["m2"].notna(), 2,
                            np.where(tdf["m3"].notna(), 3, 4)))
    matched = tdf["m1"].where(tdf["m1"].notna(), tdf["m2"])
    matched = matched.where(matched.notna(), tdf["m3"])
    matched = matched.fillna(m0).to_numpy(float)
    diff = roi[idx_tr] - matched
    return idx_tr, matched, diff, lvl.astype(int)


def evaluate_config(entries, cfg, multi_tests, Bboot):
    """Evaluate all thresholds on one config.  Returns cells dict + context."""
    tag = cfg["tag"]
    n = len(entries)
    dates = entries["slate_date"].to_numpy()
    games = entries["game_key"].to_numpy()
    roi = entries["roi"].to_numpy(float)
    pnl = entries["pnl"].to_numpy(float)
    bid_drop = entries["bid_drop_c"].to_numpy(int)
    is_test = (dates >= TEST_MIN)
    is_train = (dates <= TRAIN_MAX)

    cells = {}
    for x in THRESH_C:
        trig = bid_drop >= x
        ctrl = bid_drop <= 0
        n_tr = int(trig.sum())
        if n_tr == 0:
            cells[x] = None
            continue
        idx_tr, matched, diff, lvl = price_matched_no_drop(entries, trig, ctrl)

        def summarize(mask_tr, mask_all, seed_off):
            m_t = mask_tr & mask_all
            if m_t.sum() == 0:
                return None
            bt_roi = twoway_boot(roi[m_t], dates[m_t], games[m_t], B=Bboot, seed=SEED + seed_off)
            sub = mask_all[trig]
            d_t = diff[sub]
            dd = dates[trig][sub]
            gg = games[trig][sub]
            bt_diff = twoway_boot(d_t, dd, gg, B=Bboot, seed=SEED + seed_off + 1)
            bt_pl = twoway_boot(matched[sub], dd, gg, B=Bboot, seed=SEED + seed_off + 2)
            return {
                "n_trigger": int(m_t.sum()),
                "n_subpop": int(mask_all.sum()),
                "trigger_rate": float(m_t.sum() / max(mask_all.sum(), 1)),
                "roi": bt_roi["mean"], "roi_ci": [bt_roi["ci_low"], bt_roi["ci_high"]],
                "roi_p_pos": bt_roi["p_pos"],
                "pnl_per_face": float(pnl[m_t].mean()),
                "std_roi": float(np.std(roi[m_t], ddof=1)) if m_t.sum() > 1 else 0.0,
                "placebo_matched_roi": bt_pl["mean"],
                "real_minus_placebo_roi": bt_diff["mean"],
                "real_minus_placebo_ci": [bt_diff["ci_low"], bt_diff["ci_high"]],
                "real_minus_placebo_p": bt_diff["p_pos"],
                "match_level1_frac": float(np.mean(lvl[sub] == 1)) if sub.sum() else float("nan"),
                "n_et_dates": int(pd.Series(dates[m_t]).nunique()),
                "n_games": int(pd.Series(games[m_t]).nunique()),
            }

        cell = {
            "tag": tag, "ws": cfg["ws"], "we": cfg["we"], "blo": cfg["blo"], "bhi": cfg["bhi"],
            "x_c": int(x),
            "train": summarize(trig, is_train, x * 10 + 1),
            "test": summarize(trig, is_test, x * 10 + 2),
            "all": summarize(trig, np.ones(n, dtype=bool), x * 10 + 3),
        }
        cells[x] = cell
        for split in ("train", "test"):
            s = cell[split]
            if s is None:
                continue
            multi_tests.append((f"cell|{tag}|x={x}|{split}_roi>0", s["roi_p_pos"]))
            multi_tests.append((f"placebo|{tag}|x={x}|{split}_real_minus_matched>0",
                                s["real_minus_placebo_p"]))
        ts = cell["test"]
        if ts is not None:
            log(f"{tag} x={x}c: test n={ts['n_trigger']} dates={ts['n_et_dates']} "
                f"roi={ts['roi']:+.4f} CI[{ts['roi_ci'][0]:+.4f},{ts['roi_ci'][1]:+.4f}] "
                f"placebo={ts['placebo_matched_roi']:+.4f} diff={ts['real_minus_placebo_roi']:+.4f}")
    ctx = {"entries": entries, "dates": dates, "games": games, "roi": roi,
           "is_test": is_test, "is_train": is_train}
    return cells, ctx


def add_entry_features(entries, ext):
    e = entries.copy()
    e["entry_spread_c"] = e["opp_entry_spread_c"].astype(float)
    e["spread_widen_c"] = e["spread_widen_c"].astype(float)
    e["ask_rise_c"] = e["opp_ask_rise_c"].astype(float)
    e["drop_speed_c_per_min"] = e["bid_drop_c"].astype(float) / np.maximum(e["start_mtt"] - e["entry_mtt"], 1.0)
    e["lockstep_gap_c"] = (e["opp_ask_rise_c"].astype(float) - e["bid_drop_c"].astype(float))
    e["lockstep_ratio"] = e["opp_ask_rise_c"].astype(float) / np.maximum(e["bid_drop_c"].astype(float), 1.0)
    e["entry_log_volume"] = np.log1p(pd.to_numeric(e["volume"], errors="coerce").clip(lower=0).fillna(0.0))
    e["model_edge_pp"] = (pd.to_numeric(e["opp_model_p"], errors="coerce") - e["mid"]) * 100.0
    bs = pd.to_numeric(e["yes_bid_size"], errors="coerce")
    as_ = pd.to_numeric(e["yes_ask_size"], errors="coerce")
    tot = bs + as_
    e["size_imbalance"] = ((bs - as_) / tot.where(tot > 0)).astype(float)
    inj = {"Not listed": 0.0, "Day-To-Day": 1.0, "Questionable": 2.0, "Out": 3.0}
    e["injury_flag"] = e["injury_status"].map(inj).astype(float)

    box = ext.get("box")
    if box is not None and len(box):
        e["sport_u"] = e["sport"].astype(str).str.upper()
        key = e[["sid", "sport_u", "player_n", "slate_date", "series", "line"]].copy()
        key = key[key["player_n"].fillna("") != ""].copy()
        key["dt"] = pd.to_datetime(key["slate_date"], errors="coerce")
        box2 = box.copy()
        box2["dt"] = pd.to_datetime(box2["date_s"], errors="coerce")
        box2 = box2.sort_values(["sport", "player_n", "dt"]).reset_index(drop=True)
        m = key.merge(box2, left_on=["sport_u", "player_n"], right_on=["sport", "player_n"],
                      how="inner", suffixes=("", "_b"))
        m = m[m["dt_b"] < m["dt"]]
        m = m.sort_values(["sid", "dt_b"]).groupby("sid", sort=False).tail(1)
        stat_map = {"KXNBAPTS": "pts_r5", "KXNBAREB": "reb_r5", "KXNBAAST": "ast_r5",
                    "KXNBA3PT": "tpm_r5", "KXNHLPTS": "pts_r5", "KXNHLSOG": "sog_r5"}
        m["stat_col"] = m["series"].astype(str).map(stat_map)
        m["stat_mean_r5"] = [row[col] if isinstance(col, str) and col in row and pd.notna(row[col]) else np.nan
                             for row, col in zip(m.to_dict("records"), m["stat_col"])]
        m["player_form_minus_line"] = m["stat_mean_r5"] - pd.to_numeric(m["line"], errors="coerce")
        m["starter_share5"] = m.get("starter_f_r5")
        m["dnp_share5"] = m.get("dnp_f_r5")
        m["minutes_r5"] = m.get("minutes_r5")
        m["player_team_prev"] = m.get("last_team")
        feat_cols = ["sid", "player_form_minus_line", "starter_share5", "dnp_share5",
                     "minutes_r5", "player_team_prev"]
        e = e.merge(m[feat_cols], on="sid", how="left")
        rest_map = ext.get("rest_map", {})
        if rest_map:
            def _rest(row):
                t = row.get("player_team_prev")
                if not isinstance(t, str) or t in ("", "nan"):
                    return np.nan
                return rest_map.get((row["sport_u"], t, row["slate_date"]), np.nan)
            e["rest_days"] = [_rest(r) for r in e.to_dict("records")]
        else:
            e["rest_days"] = np.nan
    else:
        e["player_form_minus_line"] = np.nan
        e["starter_share5"] = np.nan
        e["dnp_share5"] = np.nan
        e["minutes_r5"] = np.nan
        e["rest_days"] = np.nan
    e["b2b_flag"] = (pd.to_numeric(e["rest_days"], errors="coerce") <= 1).astype(float)
    return e


def lockstep_summary(entries, x_c):
    """Diagnostics on whether a trigger-side bid drop is just the opposite ask
    moving in lockstep (and spread widening)."""
    ents = entries
    d = ents["bid_drop_c"].to_numpy(int)
    oa = ents["opp_ask_rise_c"].to_numpy(int)
    ob = ents["opp_bid_rise_c"].to_numpy(int)
    sw = ents["spread_widen_c"].to_numpy(int)
    trig = d >= x_c
    out = {"n_entries": int(len(ents)), "n_trigger": int(trig.sum())}
    if trig.sum() > 0:
        dd = d[trig]
        oo = oa[trig]
        oo2 = ob[trig]
        ss = sw[trig]
        out.update({
            "mean_bid_drop_c": float(dd.mean()),
            "mean_opp_ask_rise_c": float(oo.mean()),
            "mean_opp_bid_rise_c": float(oo2.mean()),
            "mean_spread_widen_c": float(ss.mean()),
            "corr_bid_drop_vs_opp_ask_rise": float(np.corrcoef(dd, oo)[0, 1]) if dd.std() > 0 and oo.std() > 0 else float("nan"),
            "frac_opp_ask_rise_eq_bid_drop": float(np.mean(oo == dd)),
            "frac_abs_lockstep_gap_le_1c": float(np.mean(np.abs(oo - dd) <= 1)),
            "frac_abs_lockstep_gap_le_2c": float(np.mean(np.abs(oo - dd) <= 2)),
            "opp_ask_pass_through_ratio": float(oo.mean() / dd.mean()) if dd.mean() != 0 else float("nan"),
            "frac_trigger_spread_widened": float(np.mean(ss > 0)),
        })
    # all positive drops (before threshold)
    pos = d > 0
    if pos.sum() > 0:
        out["n_any_drop"] = int(pos.sum())
        out["frac_any_drop_spread_widened"] = float(np.mean(sw[pos] > 0))
        out["mean_any_drop_opp_ask_rise_c"] = float(oa[pos].mean())
        out["mean_any_drop_c"] = float(d[pos].mean())
        out["corr_any_drop_vs_opp_ask_rise"] = float(np.corrcoef(d[pos], oa[pos])[0, 1])
    return out


def main():
    ver = {}
    meta = {"study": "FBQ-926", "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    multi_tests = []

    log("loading results / manifest")
    res, n_res_rows, n_res_yesno = load_results()
    man = load_manifest()
    ver["results_rows"] = int(n_res_rows)
    ver["results_yesno_finalized"] = int(n_res_yesno)
    ver["results_unique_tickers"] = int(len(res))
    ver["manifest"] = man

    con = duckdb.connect()
    con.execute("SET memory_limit='350MB'; SET threads=1;")

    # F3 coverage on full multi-date quote_time_log + results.jsonl
    cov = con.execute(f"""
      SELECT COUNT(*) n_rows, COUNT(DISTINCT ticker) n_tickers,
             COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) n_dates,
             MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) dmin,
             MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) dmax
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND minutes_to_tip > 0
    """).fetchdf().iloc[0]
    cov = {k: (str(cov[k]) if k in ("dmin", "dmax") else int(cov[k])) for k in cov.index}
    qt_tickers = set(con.execute(f"""
      SELECT DISTINCT ticker FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND minutes_to_tip > 0
    """).fetchdf()["ticker"].astype(str))
    cov["matched_tickers"] = int(len(qt_tickers & set(res.keys())))
    cov["gate_15_et_dates"] = bool(cov["n_dates"] >= 15)
    cov["gate_23k_rows"] = bool(cov["n_rows"] >= 23000)
    cov["gate_23k_legs"] = bool(cov["matched_tickers"] >= 23000)
    cov["gate_pass"] = bool(cov["gate_15_et_dates"] and cov["gate_23k_rows"] and cov["gate_23k_legs"])
    cov["note"] = ("full multi-date quote_time_log joined to results.jsonl Dec-2026; "
                   "matched_tickers = distinct tickers in full quote_time_log also in results.jsonl")
    ver["f3_coverage"] = cov
    log("F3 coverage:", {k: cov[k] for k in ["n_rows", "n_tickers", "n_dates", "dmin", "dmax",
                                             "matched_tickers", "gate_pass"]})

    # band rows
    ver["band_rows_dec03_27_primary"] = int(con.execute(f"""
      SELECT COUNT(*) FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND minutes_to_tip > 0 AND ask_valid = true
        AND bid > 0 AND ask > 0 AND ask >= bid AND (ask - bid) <= {MAX_SPREAD}
        AND ask >= 0.05 AND ask <= 0.95
        AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
            BETWEEN '{DATE_MIN}' AND '{DATE_MAX}'
    """).fetchdf().iloc[0, 0])

    for nm, fp in [("nba_games_rows", NBA_G), ("nhl_games_rows", NHL_G), ("nfl_games_rows", NFL_G),
                   ("nba_box_rows", NBA_BOX), ("nhl_box_rows", NHL_BOX),
                   ("nba_injury_rows", NBA_INJ), ("kalshi_pregame_rows", PREGAME_SNAPS)]:
        try:
            ver[nm] = int(len(pd.read_parquet(fp)))
        except Exception:
            ver[nm] = None

    # historical walk-forward availability
    try:
        hp = pd.read_parquet(PREGAME_SNAPS, columns=["game_start_utc"])
        hd = pd.to_datetime(hp["game_start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.date
        ver["pregame_snapshots_date_min"] = str(hd.min())
        ver["pregame_snapshots_date_max"] = str(hd.max())
    except Exception:
        ver["pregame_snapshots_date_min"] = None
        ver["pregame_snapshots_date_max"] = None
    ver["historical_walkforward_estimable"] = False
    ver["historical_walkforward_note"] = (
        "no pre-tip Kalshi bid/ask path archive exists for 2023-24..2025-26; "
        "kalshi_pregame_snapshots.parquet and quote_time_log only cover Dec-2026, "
        "box-score parquets start 2026-10/11, so historical season folds are not estimable")

    log("building external box/schedule features")
    ext = build_external_features()

    all_cells = {}
    primary_ctx = None
    primary_cfg = None
    primary_entries = None
    for cfg in CONFIGS:
        tag = cfg["tag"]
        log(f"== config {tag}: loading entries (trigger bid windows {cfg['ws']}->{cfg['we']}, "
            f"opp ask band {cfg['blo']}-{cfg['bhi']}, nowiden={cfg['nowiden']})")
        e = load_entries_for_window(con, cfg, res, ver)
        log(f"{tag}: entries={len(e)} tickers={e['ticker'].nunique() if len(e) else 0} "
            f"dates={e['slate_date'].nunique() if len(e) else 0}")
        if len(e) == 0:
            all_cells[tag] = {}
            continue
        Bboot = B_BOOT_PRIMARY if cfg["primary"] else B_BOOT_SENS
        cells, ctx = evaluate_config(e, cfg, multi_tests, Bboot)
        all_cells[tag] = cells
        if cfg["primary"]:
            primary_ctx = ctx
            primary_cfg = cfg
            primary_entries = e
    con.close()
    log("all configs evaluated")

    # ---------------- freeze threshold on primary train
    ptag = primary_cfg["tag"]
    train_best_x = None
    train_best_val = -1e18
    for x in THRESH_C:
        cell = all_cells[ptag].get(x)
        if cell and cell["train"] and cell["train"]["n_trigger"] >= FREEZE_MIN_TRAIN_TRIGGERS:
            v = cell["train"]["roi"]
            if v > train_best_val:
                train_best_val = v
                train_best_x = x
    if train_best_x is None:
        train_best_x = REF_THRESH_C
    frozen_cell = all_cells[ptag][train_best_x]
    log(f"Frozen threshold (train argmax roi, {ptag}, train triggers>={FREEZE_MIN_TRAIN_TRIGGERS}): "
        f"x*={train_best_x}c train_roi={train_best_val:+.4f}")

    frozen = {
        "config_tag": ptag, "ws": primary_cfg["ws"], "we": primary_cfg["we"],
        "blo": primary_cfg["blo"], "bhi": primary_cfg["bhi"], "nowiden": primary_cfg["nowiden"],
        "x_c": int(train_best_x),
        "train": frozen_cell["train"], "test": frozen_cell["test"], "all": frozen_cell["all"],
    }

    # ---------------- lockstep / spread-widening diagnostic
    ls_all = lockstep_summary(primary_entries, train_best_x)
    is_te = primary_entries["slate_date"].to_numpy() >= TEST_MIN
    ls_test = lockstep_summary(primary_entries[is_te], train_best_x)
    lockstep = {"all": ls_all, "test": ls_test}
    ver["lockstep_all"] = ls_all
    ver["lockstep_test"] = ls_test
    log("lockstep:", {k: ls_all.get(k) for k in
                      ["n_trigger", "mean_bid_drop_c", "mean_opp_ask_rise_c",
                       "frac_opp_ask_rise_eq_bid_drop", "frac_abs_lockstep_gap_le_1c",
                       "opp_ask_pass_through_ratio", "frac_trigger_spread_widened"]})

    # ---------------- feature discovery on primary entries
    log("feature discovery on primary entries")
    ent = add_entry_features(primary_entries, ext)
    ent["trigger"] = (ent["bid_drop_c"].to_numpy(int) >= train_best_x).astype(int)
    feats = ["entry_spread_c", "spread_widen_c", "ask_rise_c", "drop_speed_c_per_min",
             "lockstep_gap_c", "lockstep_ratio", "entry_log_volume", "model_edge_pp",
             "size_imbalance", "entry_mtt", "rest_days", "b2b_flag",
             "player_form_minus_line", "starter_share5", "dnp_share5", "minutes_r5",
             "injury_flag"]
    targets = ["roi", "trigger"]
    tr_mask = (ent["slate_date"].to_numpy() <= TRAIN_MAX)
    te_mask = (ent["slate_date"].to_numpy() >= TEST_MIN)
    feat_rows = []
    for f in feats:
        xv = pd.to_numeric(ent[f], errors="coerce").to_numpy(float)
        if np.isfinite(xv[tr_mask]).sum() < 30 or np.isfinite(xv[te_mask]).sum() < 30:
            continue
        for t in targets:
            yv = pd.to_numeric(ent[t], errors="coerce").to_numpy(float)
            rho_tr, n_tr = spearman(xv[tr_mask], yv[tr_mask])
            rho_te, n_te = spearman(xv[te_mask], yv[te_mask])
            if not np.isfinite(rho_tr) or not np.isfinite(rho_te):
                continue
            sign = 1.0 if rho_tr >= 0 else -1.0
            signed_oos = sign * rho_te
            _, p_signed, n_te2 = spearman_date_boot(sign * xv[te_mask], yv[te_mask],
                                                    ent["slate_date"].to_numpy()[te_mask],
                                                    B=B_FEAT, seed=SEED + 7)
            name = f"feat|{f}|{t}|signed_rho>0"
            multi_tests.append((name, p_signed))
            feat_rows.append({
                "feature": f, "target": t,
                "train_rho": float(rho_tr), "train_sign": int(sign), "n_train": int(n_tr),
                "oos_signed_rho": float(signed_oos), "oos_p_pos": float(p_signed),
                "n_oos": int(n_te2),
            })
            log(f"feat {f} -> {t}: train rho={rho_tr:+.3f} oos signed={signed_oos:+.3f} p={p_signed:.4f}")

    # ---------------- Brier / log-loss gate (OOS test, primary entries)
    log("Brier/log-loss gate")
    con2 = duckdb.connect()
    con2.execute("SET memory_limit='350MB'; SET threads=1;")
    key = primary_ctx["entries"][["ticker", "opp_side", "entry_mtt"]].copy()
    key = key.rename(columns={"opp_side": "side"})
    con2.register("ent_key", key)
    cl = con2.execute(f"""
      WITH q AS (
        SELECT q.ticker, q.side, q.minutes_to_tip, q.bid, q.ask,
          ROW_NUMBER() OVER (PARTITION BY q.ticker, q.side ORDER BY q.minutes_to_tip ASC) rn
        FROM read_parquet('{QTL_GLOB}', union_by_name=true) q
        JOIN ent_key e ON q.ticker = e.ticker AND q.side = e.side
        WHERE q.pregame = true AND q.minutes_to_tip > 0 AND q.minutes_to_tip < e.entry_mtt
          AND q.ask_valid = true AND q.bid > 0 AND q.ask > 0 AND q.ask >= q.bid
          AND (q.ask - q.bid) <= {MAX_SPREAD}
      )
      SELECT ticker, side, (bid + ask) / 2.0 AS close_mid FROM q WHERE rn = 1
    """).fetchdf()
    con2.unregister("ent_key")
    con2.close()
    cl = cl.rename(columns={"side": "opp_side"})
    ent = ent.merge(cl, on=["ticker", "opp_side"], how="left")
    te = ent[ent["slate_date"].to_numpy() >= TEST_MIN].copy()
    te_mp = te[pd.to_numeric(te["opp_model_p"], errors="coerce").notna() &
               pd.to_numeric(te["close_mid"], errors="coerce").notna()].copy()
    brier_gate = {"n_legs": int(len(te_mp))}
    if len(te_mp) >= 50:
        y = te_mp["hit"].to_numpy(float)
        pm = np.clip(pd.to_numeric(te_mp["opp_model_p"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        pmid = np.clip(te_mp["mid"].to_numpy(float), 1e-6, 1 - 1e-6)
        pcl = np.clip(pd.to_numeric(te_mp["close_mid"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)

        def brier(p):
            return float(np.mean((p - y) ** 2))

        def logloss(p):
            return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

        brier_gate.update({
            "brier_model": brier(pm), "brier_kalshi_mid": brier(pmid), "brier_close_proxy": brier(pcl),
            "logloss_model": logloss(pm), "logloss_kalshi_mid": logloss(pmid),
            "logloss_close_proxy": logloss(pcl),
            "brier_delta_model_minus_mid": brier(pm) - brier(pmid),
            "brier_delta_model_minus_close": brier(pm) - brier(pcl),
            "model_beats_mid_brier": bool(brier(pm) < brier(pmid)),
            "model_beats_mid_logloss": bool(logloss(pm) < logloss(pmid)),
            "model_beats_close_brier": bool(brier(pm) < brier(pcl)),
            "model_beats_close_logloss": bool(logloss(pm) < logloss(pcl)),
            "b1_market_close_available": False,
            "b1_market_close_note": ("no separate closing-price vintage exists beyond the latest pregame "
                                     "snapshot; B1_market_close proxy = last valid pregame mid (spread<=0.05), "
                                     "so the two-baseline Brier gate cannot be separately certified"),
        })
        brier_gate["two_baseline_brier_gate_ok"] = bool(
            brier_gate["model_beats_mid_brier"] and brier_gate["model_beats_mid_logloss"] and
            brier_gate["model_beats_close_brier"] and brier_gate["model_beats_close_logloss"] and
            brier_gate["b1_market_close_available"])
    else:
        brier_gate["two_baseline_brier_gate_ok"] = False
    log("brier_gate:", {k: brier_gate.get(k) for k in
                        ["n_legs", "brier_model", "brier_kalshi_mid", "brier_close_proxy",
                         "brier_delta_model_minus_mid", "brier_delta_model_minus_close",
                         "two_baseline_brier_gate_ok"]})

    # ---------------- multiplicity BH/Holm over union family
    mult, n_bh, n_holm = bh_holm(multi_tests)
    ft = frozen["test"]
    frozen_roi_key = f"cell|{ptag}|x={train_best_x}|test_roi>0"
    frozen_pl_key = f"placebo|{ptag}|x={train_best_x}|test_real_minus_matched>0"
    frozen_q = {
        "roi_key": frozen_roi_key,
        "roi_test": mult.get(frozen_roi_key),
        "placebo_key": frozen_pl_key,
        "placebo_test": mult.get(frozen_pl_key),
    }
    q_bh_roi = mult.get(frozen_roi_key, {}).get("q_bh", float("nan"))
    q_holm_roi = mult.get(frozen_roi_key, {}).get("q_holm", float("nan"))
    log(f"multiplicity: n_tests={len(mult)} bh<=0.05={n_bh} holm<=0.05={n_holm} "
        f"frozen_roi q_bh={q_bh_roi:.4f} q_holm={q_holm_roi:.4f}")

    # ---------------- verdict gate
    if ft is None:
        edge_components = {
            "oos_n_ge_50": False, "oos_et_dates_ge_15": False,
            "oos_roi_pos_ci_low_gt_0": False,
            "oos_beats_price_matched_placebo_ci_low_gt_0": False,
            "bh_q_le_0_05_frozen_roi": False, "holm_q_le_0_05_frozen_roi": False,
            "brier_two_baseline_gate_ok": False,
        }
    else:
        edge_components = {
            "oos_n_ge_50": bool(ft["n_trigger"] >= 50),
            "oos_et_dates_ge_15": bool(ft["n_et_dates"] >= 15),
            "oos_roi_pos_ci_low_gt_0": bool(ft["roi"] > 0 and ft["roi_ci"][0] > 0),
            "oos_beats_price_matched_placebo_ci_low_gt_0": bool(
                ft["real_minus_placebo_roi"] > 0 and ft["real_minus_placebo_ci"][0] > 0),
            "bh_q_le_0_05_frozen_roi": bool(np.isfinite(q_bh_roi) and q_bh_roi <= 0.05),
            "holm_q_le_0_05_frozen_roi": bool(np.isfinite(q_holm_roi) and q_holm_roi <= 0.05),
            "brier_two_baseline_gate_ok": bool(brier_gate.get("two_baseline_brier_gate_ok", False)),
        }
    edge_ok = all(edge_components.values())
    calibr_ok = bool(brier_gate.get("model_beats_mid_brier") and brier_gate.get("model_beats_mid_logloss") and
                     brier_gate.get("model_beats_close_brier") and brier_gate.get("model_beats_close_logloss"))
    deployable_components = {
        "no_edge": not edge_ok,
        "calibration_beats_mid_and_close_proxy": calibr_ok,
        "two_baseline_brier_gate_ok": bool(brier_gate.get("two_baseline_brier_gate_ok", False)),
        "frozen_roi_ci_low_gt_minus_5pct": bool(ft is not None and ft["roi_ci"][0] > -0.05),
    }
    deployable_ok = bool((not edge_ok) and deployable_components["calibration_beats_mid_and_close_proxy"]
                         and deployable_components["two_baseline_brier_gate_ok"])
    if not cov["gate_pass"]:
        verdict = "INCONCLUSIVE"
    elif edge_ok:
        verdict = "EDGE"
    elif deployable_ok:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    preds_kept = verdict in ("EDGE", "DEPLOYABLE FIX")
    log("verdict:", verdict, "edge_components:", edge_components)

    # ---------------- slim helpers for report/json
    def fmt_pct(v):
        return "n/a" if v is None or (isinstance(v, float) and not math.isfinite(v)) else f"{v*100:+.2f}%"

    def fmt_ci(ci):
        if ci is None:
            return "n/a"
        return f"[{fmt_pct(ci[0])}, {fmt_pct(ci[1])}]"

    # ---------------- write JSON
    def _clean(o):
        if isinstance(o, dict):
            return {str(k): _clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [_clean(v) for v in o]
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
            return None
        return o

    out = {
        "meta": meta,
        "design": {
            "universe": "full multi-date quote_time_log real Kalshi pregame bid/ask + results.jsonl Dec-2026",
            "signal_window_primary": "trigger-side bid_start at first valid quote in [120,165) mtt -> entry bid/ask at first valid quote in [30,75) mtt",
            "signal": "bid_drop_c = bid(start) - bid(entry), integer cents; trigger bid_drop_c >= X; spread-widening events excluded (entry_spread <= start_spread, both <= 0.05)",
            "entry": "buy OPPOSITE side (same ticker, other side) at its own real T-30 ask, exact taker fee ceil(7*p*(1-p) cents)/100, hold to settlement",
            "primary_band": [0.05, 0.95],
            "sensitivity_windows": [[180, 30], [90, 30], [120, 60]],
            "sensitivity_bands": [[0.35, 0.80], [0.10, 0.90]],
            "sensitivity_nowiden": "allowwiden config (no spread-widening exclusion) reported and counted in multiplicity",
            "threshold_grid_c": THRESH_C,
            "freeze_rule": "argmax train fee-adjusted ROI among x with >=50 train triggers (primary config)",
            "split": {"train": [TRAIN_MIN, TRAIN_MAX], "test": [TEST_MIN, TEST_MAX]},
            "fees": "exact Kalshi taker fee $ceil(7*p*(1-p) cents)/100; taker-only, no maker-ROI claim",
            "placebo": ("price-matched no-drop sides (bid_drop<=0) matched within (ET date, bought-side entry ask cent) "
                        "to triggered ask-cent distribution; 5c-bin/date/global fallback"),
            "statistics": "two-way cluster bootstrap (ET slate_date x game), one-sided p; date-cluster bootstrap for features; BH+Holm over union family",
        },
        "data_verification": ver,
        "f3_coverage": cov,
        "frozen_threshold": frozen,
        "lockstep_diagnostic": lockstep,
        "all_cells": all_cells,
        "features": {
            "candidate_features": feats,
            "targets": targets,
            "n_cells": len(feat_rows),
            "table": feat_rows,
            "note": "sign learned on train (2026-12-03..12-10) Spearman; OOS signed rho on test (2026-12-11..12-27) with ET-date cluster bootstrap",
        },
        "brier_gate": brier_gate,
        "multiple_testing": {
            "n_tests": len(mult),
            "bh_q_le_0_05": int(n_bh),
            "holm_q_le_0_05": int(n_holm),
            "frozen_q": frozen_q,
            "table": mult,
        },
        "gate": {
            "verdict": verdict,
            "edge_components": edge_components,
            "deployable_components": deployable_components,
            "edge_ok": bool(edge_ok),
            "deployable_ok": bool(deployable_ok),
            "frozen_test_cell": ft,
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "synthetic_fair_rows_used": 0,
            "maker_roi_claims": 0,
            "et_slate_date_joins": True,
            "single_date_f3_slice": False,
            "nov_28_29_fitting": "excluded (window starts 2026-12-03)",
            "db_access": "parquet/jsonl only; no SQLite opened",
            "live_bets": 0, "rfq_calls": 0, "secrets_printed": 0,
            "preds_csv_kept": preds_kept,
            "intermediate_dumps_retained": 0,
        },
        "runtime_seconds": round(time.time() - T0, 1),
    }
    with open(OUT_JSON, "w") as f:
        json.dump(_clean(out), f, indent=1)

    # ---------------- preds CSV (only if EDGE or DEPLOYABLE FIX)
    if preds_kept and ft is not None:
        mask_te = (ent["slate_date"].to_numpy() >= TEST_MIN) & \
                  (ent["bid_drop_c"].to_numpy(int) >= train_best_x)
        pv = pd.DataFrame({
            "p_model": pd.to_numeric(ent["opp_model_p"], errors="coerce"),
            "p_market": ent["mid"],
            "ask": ent["opp_ask_c"].astype(float) / 100.0,
            "outcome": ent["hit"],
            "et_date": ent["slate_date"],
            "game_id": ent["game_key"],
            "fold": "test_dec2026",
        })[mask_te]
        pv.to_csv(OUT_PREDS, index=False)
    elif os.path.exists(OUT_PREDS):
        os.remove(OUT_PREDS)

    # ---------------- write Markdown report
    lines = []
    lines.append("# FBQ-926 - Pre-tip bid drop: is the opposite side underpriced at its real T-30 ask?")
    lines.append("")
    lines.append(f"- **Verdict:** **{verdict}** (confidence high on the Dec-2026 OOS test window; deployable_fix={deployable_ok}).")
    lines.append(f"- **Generated:** {meta['generated_utc']} (research only; no bets, no RFQs, no DB writes, no git push).")
    lines.append("- **Parent:** FBQ-903 (pre-tip take-profit sell-at-bid, NO EDGE); mirror sibling FBQ-925 (bid-rise continuation entry, NO EDGE).")
    lines.append("")
    lines.append("## 1. Strongest counterargument first")
    lines.append("")
    lines.append("A pre-tip bid drop is mostly spread widening or mechanical complement re-pricing, not information: the opposite side's ask moves in lockstep (no_ask = 1 - yes_bid at the same snapshot), so buying the opposite side after a drop pays the taker fee for exactly the price the market already moved to. The data confirm this lockstep: at the frozen threshold the mean trigger-side bid drop is "
                 f"{ls_all.get('mean_bid_drop_c', float('nan')):.2f}c and the mean opposite-side ask rise is "
                 f"{ls_all.get('mean_opp_ask_rise_c', float('nan')):.2f}c (pass-through ratio "
                 f"{ls_all.get('opp_ask_pass_through_ratio', float('nan')):.2f}; exact-cent lockstep on "
                 f"{ls_all.get('frac_opp_ask_rise_eq_bid_drop', float('nan')):.1%} of triggers; within 1c on "
                 f"{ls_all.get('frac_abs_lockstep_gap_le_1c', float('nan')):.1%}). Any apparent edge must survive the real ask, the exact taker fee, and the ask-cent-matched no-drop placebo.")
    lines.append("")
    lines.append("## 2. Design")
    lines.append("")
    lines.append("- **Universe:** full multi-date `research/model_continuous/quote_time_log` real Kalshi pregame bid/ask joined to `results.jsonl`; spread <= 0.05; settled yes/no finalized only (void/DNP excluded); both sides evaluated as trigger sides, each triggering a purchase of the opposite side as a $1-face contract at its own real ask.")
    lines.append("- **Signal window (primary):** trigger-side start bid = first valid pregame quote with minutes_to_tip in [120, 165); entry = first valid pregame quote in [30, 75) (T-30). `bid_drop_c = bid(start) - bid(entry)` in integer cents. **Spread-widening events excluded:** start spread <= 0.05, entry spread <= 0.05, and entry spread <= start spread (an allow-widen sensitivity config is reported and counted in multiplicity).")
    lines.append("- **Entry:** when `bid_drop_c >= X` on the trigger side, buy the **opposite side** (same ticker, other side) at its own real T-30 ask (valid ask, spread <= 0.05); pay exact Kalshi taker fee `ceil(7*p*(1-p)-1e-12)/100` dollars; hold to settlement (payout 1 if the opposite side wins). Primary bought-side ask band [0.05, 0.95]; sensitivity windows 180->30, 90->30, 120->60 and sensitivity bands [0.35, 0.80], [0.10, 0.90] all reported and counted in multiplicity.")
    lines.append(f"- **Sweep and freeze:** threshold grid `X in {THRESH_C}` cents; swept on train ET {TRAIN_MIN}..{TRAIN_MAX}; frozen on the best train fee-adjusted ROI among thresholds with >= {FREEZE_MIN_TRAIN_TRIGGERS} train triggers (primary config); tested OOS ET {TEST_MIN}..{TEST_MAX}.")
    lines.append("- **Placebo (every cell):** price-matched no-drop trigger sides (`bid_drop_c <= 0`, spread not widened), buying the opposite side at ask, matched within (ET slate_date, bought-side entry ask cent) to the triggered ask-cent distribution (5c-bin, date, global fallbacks), paired two-way cluster bootstrap (ET date x game).")
    lines.append("- **Statistics:** two-way cluster bootstrap (ET slate_date x game) B=2000 primary / B=1000 sensitivity, one-sided p; date-cluster bootstrap for feature Spearman; BH + Holm across the union family of all tested strategy, placebo and feature cells.")
    lines.append("- **Historical walk-forward:** no pre-tip Kalshi bid/ask path archive exists for 2023-24..2025-26 (only single closing prices / in-game snapshots), so historical folds are not estimable; the study is the Dec-2026 F3 test.")
    lines.append("")
    lines.append("## 3. Data verification")
    lines.append("")
    lines.append(f"- `quote_time_log` full pregame coverage: {cov['n_rows']} rows, {cov['n_tickers']} tickers, {cov['n_dates']} ET dates ({cov['dmin']}..{cov['dmax']}); matched tickers in results.jsonl = {cov['matched_tickers']}; F3 gate (>=15 ET dates, >=23k legs) = **{'PASS' if cov['gate_pass'] else 'FAIL'}**.")
    lines.append(f"- `results.jsonl`: {n_res_rows} rows; finalized yes/no unique tickers = {len(res)}; void/determined excluded = {n_res_rows - n_res_yesno}.")
    lines.append(f"- Band rows (primary 5-95c, spread<=0.05, Dec 03-27): {ver['band_rows_dec03_27_primary']}.")
    lines.append("- Entry counts per config:")
    for cfg in CONFIGS:
        tag = cfg["tag"]
        lines.append(f"  - `{tag}`: valid quotes={ver.get(f'valid_quotes_{tag}')}, settled={ver.get(f'settled_{tag}')}, "
                     f"matched opposite={ver.get(f'matched_opp_{tag}')}, spread-widen excluded={ver.get(f'spread_widen_excluded_{tag}')}, "
                     f"after band={ver.get(f'entry_counts_{tag}')}, ET dates={ver.get(f'entry_dates_{tag}')}")
    ft_dates = sorted(primary_ctx["entries"].loc[primary_ctx["is_test"], "slate_date"].unique().tolist())
    all_test_cal = [d.strftime("%Y-%m-%d") for d in pd.date_range(TEST_MIN, DATE_MAX)]
    ver["test_et_dates_primary"] = ft_dates
    ver["test_missing_et_dates_primary"] = [d for d in all_test_cal if d not in set(ft_dates)]
    lines.append(f"- Test-window ET dates at primary config: {len(ft_dates)} present -> {ft_dates}; missing calendar dates: {[d for d in all_test_cal if d not in set(ft_dates)]}.")
    lines.append(f"- Raw tables: NBA games {ver.get('nba_games_rows')}, NHL games {ver.get('nhl_games_rows')}, NFL games {ver.get('nfl_games_rows')}, NBA box {ver.get('nba_box_rows')}, NHL box {ver.get('nhl_box_rows')}, NBA injury {ver.get('nba_injury_rows')}, kalshi pregame snapshots {ver.get('kalshi_pregame_rows')}.")
    lines.append(f"- Historical season walk-forward: **not estimable** - {ver['historical_walkforward_note']}.")
    lines.append("")
    lines.append("## 4. Lockstep / spread-widening diagnostic")
    lines.append("")
    for nm, ls in (("all primary entries", ls_all), ("test-window primary entries", ls_test)):
        lines.append(f"- **{nm}** (trigger bid_drop >= {train_best_x}c, n={ls.get('n_trigger')}): mean trigger-side bid drop {ls.get('mean_bid_drop_c', float('nan')):.2f}c; mean opposite ask rise {ls.get('mean_opp_ask_rise_c', float('nan')):.2f}c; mean opposite bid rise {ls.get('mean_opp_bid_rise_c', float('nan')):.2f}c; pass-through ratio {ls.get('opp_ask_pass_through_ratio', float('nan')):.2f}; corr(drop, opposite ask rise) {ls.get('corr_bid_drop_vs_opp_ask_rise', float('nan')):.3f}; exact-cent lockstep {ls.get('frac_opp_ask_rise_eq_bid_drop', float('nan')):.1%}, within 1c {ls.get('frac_abs_lockstep_gap_le_1c', float('nan')):.1%}, within 2c {ls.get('frac_abs_lockstep_gap_le_2c', float('nan')):.1%}; spread widened on {ls.get('frac_trigger_spread_widened', float('nan')):.2%} of triggers.")
    lines.append(f"- Any positive drop (before threshold, n={ls_all.get('n_any_drop')}): mean drop {ls_all.get('mean_any_drop_c', float('nan')):.2f}c, mean opposite ask rise {ls_all.get('mean_any_drop_opp_ask_rise_c', float('nan')):.2f}c, corr {ls_all.get('corr_any_drop_vs_opp_ask_rise', float('nan')):.3f}, spread widened on {ls_all.get('frac_any_drop_spread_widened', float('nan')):.2%}.")
    lines.append("")
    lines.append("## 5. Main results - frozen threshold and sweep (fee-adjusted ROI, per $1 stake)")
    lines.append("")
    lines.append(f"**Frozen threshold (chosen on train): {primary_cfg['tag']} (trigger bid window {primary_cfg['ws']}->{primary_cfg['we']} min, bought-side band {primary_cfg['blo']}-{primary_cfg['bhi']}, nowiden={primary_cfg['nowiden']}), x*={train_best_x}c; train ROI {fmt_pct(frozen_cell['train']['roi'] if frozen_cell['train'] else None)}; OOS test ROI {fmt_pct(ft['roi'] if ft else None)}, CI {fmt_ci(ft['roi_ci'] if ft else None)}, n={ft['n_trigger'] if ft else 0}, ET dates={ft['n_et_dates'] if ft else 0}.**")
    lines.append("")
    lines.append("### OOS test cells (2026-12-11..2026-12-27), every config and threshold")
    lines.append("")
    lines.append("| config | x c | n | ET dates | trigger rate | ROI | ROI CI95 | Placebo ROI | Real-placebo diff | Diff CI95 | q_BH(roi) | q_Holm(roi) |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cfg in CONFIGS:
        tag = cfg["tag"]
        for x in THRESH_C:
            c = all_cells.get(tag, {}).get(x)
            if not c or not c["test"]:
                continue
            te = c["test"]
            rk = f"cell|{tag}|x={x}|test_roi>0"
            qb = mult.get(rk, {}).get("q_bh", float("nan"))
            qh = mult.get(rk, {}).get("q_holm", float("nan"))
            lines.append(f"| {tag} | {x} | {te['n_trigger']} | {te['n_et_dates']} | {te['trigger_rate']:.2%} | {fmt_pct(te['roi'])} | "
                         f"{fmt_ci(te['roi_ci'])} | {fmt_pct(te['placebo_matched_roi'])} | {fmt_pct(te['real_minus_placebo_roi'])} | "
                         f"{fmt_ci(te['real_minus_placebo_ci'])} | {qb:.3f} | {qh:.3f} |")
    lines.append("")
    lines.append("Frozen primary cell detail (train / test / all):")
    lines.append("")
    lines.append("| split | n | ET dates | games | trigger rate | ROI | ROI CI95 | Placebo ROI | Real-placebo diff | Diff CI95 | std ROI | pnl/face | match L1 frac |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for split in ("train", "test", "all"):
        s = frozen[split]
        if not s:
            continue
        lines.append(f"| {split} | {s['n_trigger']} | {s['n_et_dates']} | {s['n_games']} | {s['trigger_rate']:.2%} | {fmt_pct(s['roi'])} | "
                     f"{fmt_ci(s['roi_ci'])} | {fmt_pct(s['placebo_matched_roi'])} | {fmt_pct(s['real_minus_placebo_roi'])} | "
                     f"{fmt_ci(s['real_minus_placebo_ci'])} | {s['std_roi']:.3f} | {s['pnl_per_face']:+.4f} | {s['match_level1_frac']:.2f} |")
    lines.append("")
    lines.append("## 6. Placebos")
    lines.append("")
    lines.append("- Every cell above is compared to the price-matched no-drop placebo (control pool `bid_drop_c <= 0`, spread not widened, buying the opposite side at ask, matched within ET date x bought-side entry ask cent to the triggered ask-cent distribution). Paired two-way cluster bootstrap CIs are reported in the last columns.")
    lines.append(f"- Frozen test cell: real ROI {fmt_pct(ft['roi'] if ft else None)}, placebo ROI {fmt_pct(ft['placebo_matched_roi'] if ft else None)}, real-minus-placebo {fmt_pct(ft['real_minus_placebo_roi'] if ft else None)} (95% CI {fmt_ci(ft['real_minus_placebo_ci'] if ft else None)}, p={ft['real_minus_placebo_p'] if ft else float('nan'):.4f}).")
    lines.append("")
    lines.append("## 7. Feature discovery (>=2 new candidates, strict WF OOS + BH/Holm)")
    lines.append("")
    lines.append("- Candidate entry features on the opposite-side entry: `entry_spread_c` (bought-side spread), `spread_widen_c` (trigger spread widening), `ask_rise_c` (opposite ask momentum), `drop_speed_c_per_min` (new: trigger bid drop per minute), `lockstep_gap_c` (new: opposite ask rise minus trigger bid drop), `lockstep_ratio` (new: opposite ask rise / trigger drop, microstructure lockstep geometry), `entry_log_volume` (liquidity), `model_edge_pp` (model_p - mid for the bought side), `size_imbalance` (yes bid/ask size imbalance), `entry_mtt` (timing), `rest_days` (team schedule/fatigue), `b2b_flag` (new: back-to-back), `player_form_minus_line` (box trailing-5 form minus line), `starter_share5` (rotation microstructure), `dnp_share5` (new: box DNP share), `minutes_r5` (new: box minutes load), `injury_flag` (injury-status ordinal).")
    lines.append("- Direction learned on train (2026-12-03..12-10); signed Spearman OOS on test (2026-12-11..12-27) with ET-date cluster bootstrap; BH/Holm over all feature x target cells plus strategy/placebo cells.")
    lines.append("")
    lines.append("| Feature | Target | train rho | sign | OOS signed rho | OOS p | n train/OOS |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in feat_rows:
        lines.append(f"| {r['feature']} | {r['target']} | {r['train_rho']:+.3f} | {r['train_sign']:+d} | {r['oos_signed_rho']:+.3f} | {r['oos_p_pos']:.4f} | {r['n_train']}/{r['n_oos']} |")
    bh_pass_feats = [r for r in feat_rows if mult.get(f"feat|{r['feature']}|{r['target']}|signed_rho>0", {}).get("q_bh", 1.0) <= 0.05]
    holm_pass_feats = [r for r in feat_rows if mult.get(f"feat|{r['feature']}|{r['target']}|signed_rho>0", {}).get("q_holm", 1.0) <= 0.05]
    bh_pass_str = [r["feature"] + "|" + r["target"] for r in bh_pass_feats] or ["none"]
    holm_pass_str = [r["feature"] + "|" + r["target"] for r in holm_pass_feats] or ["none"]
    lines.append(f"- Feature cells passing BH q<=0.05: {bh_pass_str}; passing Holm q<=0.05: {holm_pass_str}.")
    lines.append("")
    lines.append("## 8. Brier / log-loss gate")
    lines.append("")
    lines.append("- " + json.dumps(_clean(brier_gate), sort_keys=True))
    lines.append("")
    lines.append("## 9. Multiple testing + gate")
    lines.append("")
    lines.append(f"- Registered cells: {len(mult)}; BH q<=0.05: {n_bh}; Holm q<=0.05: {n_holm}.")
    lines.append("- EDGE gate components: " + json.dumps(_clean(edge_components), sort_keys=True))
    lines.append("- DEPLOYABLE FIX components: " + json.dumps(_clean(deployable_components), sort_keys=True))
    lines.append("")
    lines.append("## 10. Verdict")
    lines.append("")
    if verdict == "NO EDGE":
        why = []
        if not edge_components["oos_roi_pos_ci_low_gt_0"]:
            why.append(f"the frozen cell's OOS test ROI is {fmt_pct(ft['roi'] if ft else None)} with 95% two-way cluster CI {fmt_ci(ft['roi_ci'] if ft else None)} (CI lower bound not > 0)")
        if not edge_components["oos_beats_price_matched_placebo_ci_low_gt_0"]:
            why.append(f"the real-minus-price-matched-no-drop-placebo difference is {fmt_pct(ft['real_minus_placebo_roi'] if ft else None)} with CI {fmt_ci(ft['real_minus_placebo_ci'] if ft else None)} (not positive with CI lower bound > 0)")
        if not edge_components["bh_q_le_0_05_frozen_roi"] or not edge_components["holm_q_le_0_05_frozen_roi"]:
            why.append(f"multiplicity fails (frozen ROI q_BH={q_bh_roi:.3f}, q_Holm={q_holm_roi:.3f} vs <=0.05)")
        if not edge_components["oos_et_dates_ge_15"]:
            why.append(f"test window has {ft['n_et_dates'] if ft else 0} eligible ET dates (<15 required)")
        if not edge_components["brier_two_baseline_gate_ok"]:
            why.append("the two-baseline Brier/log-loss gate cannot be certified (no separate B1_market_close vintage; model beats Kalshi mid on Brier=" + str(brier_gate.get("model_beats_mid_brier")) + ", log-loss=" + str(brier_gate.get("model_beats_mid_logloss")) + ")")
        lines.append(f"**{verdict}** - confidence high on the Dec-2026 OOS test window. The pre-tip bid-drop opposite-side entry did not clear the EDGE gate on the Dec-2026 OOS test window. At the frozen threshold ({primary_cfg['tag']}, x*={train_best_x}c) OOS test fee-adjusted ROI is {fmt_pct(ft['roi'] if ft else None)} (95% two-way cluster CI {fmt_ci(ft['roi_ci'] if ft else None)}) vs price-matched no-drop placebo {fmt_pct(ft['placebo_matched_roi'] if ft else None)}, difference {fmt_pct(ft['real_minus_placebo_roi'] if ft else None)} (CI {fmt_ci(ft['real_minus_placebo_ci'] if ft else None)}); n={ft['n_trigger'] if ft else 0} over {ft['n_et_dates'] if ft else 0} ET dates; BH q={q_bh_roi:.3f}, Holm q={q_holm_roi:.3f}; model beats both B1_market_close and Kalshi mid on Brier/log-loss = {edge_components['brier_two_baseline_gate_ok']}. Why it missed: " + "; ".join(why) + ". Next branches: (A) test a continuous multi-snapshot bid-slope / order-flow score (bid drop speed plus spread-tightening and size imbalance) as a ranking/filter on the same T-30 opposite-side entry universe with a longer quote_time_log window (>=15 test ET dates); (B) test pre-tip limit-order entry at the bid (maker) on the opposite side with the empirical maker fill-conditional adverse-selection simulator (`fbq667_work/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) so fill adverse selection is priced in.")
    elif verdict == "EDGE":
        lines.append(f"**EDGE** - the pre-tip bid-drop opposite-side entry cleared the full gate on the Dec-2026 OOS test window at frozen threshold {primary_cfg['tag']}, x*={train_best_x}c: OOS test ROI {fmt_pct(ft['roi'])} (95% CI {fmt_ci(ft['roi_ci'])}), price-matched no-drop placebo {fmt_pct(ft['placebo_matched_roi'])}, real-minus-placebo {fmt_pct(ft['real_minus_placebo_roi'])} (CI {fmt_ci(ft['real_minus_placebo_ci'])}), n={ft['n_trigger']} over {ft['n_et_dates']} ET dates, BH q={q_bh_roi:.3f}, Holm q={q_holm_roi:.3f}.")
    elif verdict == "DEPLOYABLE FIX":
        lines.append("**DEPLOYABLE FIX** - no ROI edge proven, but the model's calibration beats Kalshi mid and the close proxy on Brier/log-loss; capped at DEPLOYABLE FIX per gate.")
    else:
        lines.append("**INCONCLUSIVE** - F3 coverage gate failed (>=15 ET dates and >=23k legs required); no verdict on the signal.")
    lines.append("")
    lines.append(f"Artifacts: `research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}.md`, script `research/freebuff_runs/{STEM}.py`" +
                 (f", preds `research/freebuff_runs/{STEM}_preds.csv`." if preds_kept else " (no _preds.csv retained: verdict is not EDGE/DEPLOYABLE FIX)."))
    lines.append("")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines))

    log("written", OUT_JSON, OUT_MD, "verdict=", verdict, "frozen_x=", train_best_x)
    print(json.dumps(_clean({
        "verdict": verdict,
        "frozen_config": ptag, "frozen_x": int(train_best_x),
        "test_n": ft["n_trigger"] if ft else None,
        "test_dates": ft["n_et_dates"] if ft else None,
        "test_roi": ft["roi"] if ft else None,
        "test_roi_ci": ft["roi_ci"] if ft else None,
        "test_placebo_roi": ft["placebo_matched_roi"] if ft else None,
        "test_real_minus_placebo": ft["real_minus_placebo_roi"] if ft else None,
        "test_diff_ci": ft["real_minus_placebo_ci"] if ft else None,
        "q_bh_roi": q_bh_roi, "q_holm_roi": q_holm_roi,
        "n_tests": len(mult), "n_bh": n_bh, "n_holm": n_holm,
        "brier_gate_ok": brier_gate.get("two_baseline_brier_gate_ok"),
        "edge_components": edge_components,
        "deployable_components": deployable_components,
        "preds_kept": preds_kept,
        "runtime": round(time.time() - T0, 1),
    }), indent=1))


if __name__ == "__main__":
    main()
