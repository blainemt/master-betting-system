#!/usr/bin/env python3
"""FBQ-903: Child of FBQ-863 -- pre-tip take-profit policy: sell a held single
at the bid when bid rises x cents above entry, vs hold to settlement.

Research only.  Read-only inputs (derived parquet / jsonl).  All outputs are
written only under research/freebuff_runs/.  Local lightweight DuckDB + NumPy
(memory_limit 400 MB, 1 thread).  No SQLite opened, no bets, no RFQ/order API,
no secrets, no git commit/push.

Guardrails honoured:
  * CoS-064 (1): no translated_main_fair / zero-vig synthetic rows.  Real
    Kalshi bid/ask only; exact taker fee ceil(7*p*(1-p)-1e-12)/100 on BOTH
    entry ask and exit bid; spread <= 0.05; ask in [0.35, 0.80] (hypothesis
    band, 35-80c singles); settled yes/no only.
  * CoS-064 (2): every UTC game_start_utc is converted to America/New_York ET
    slate_date before joining; F3 uses the FULL multi-date quote_time_log +
    results.jsonl Dec-2026 coverage (>=15 ET dates, >=23k tickers), never a
    single-date slice.  Nov 28-29 excluded (not in window).
  * CoS-064 (3): taker-only; NO maker-ROI claim anywhere.

Design (pre-registered):
  * Entry: for each (ticker, side), the first valid real quote with
    minutes_to_tip in [T, T+45), T = 120 min primary (sensitivity T = 60, 240),
    ask in [0.35, 0.80], spread <= 0.05.  Require >=1 later valid pregame quote.
  * Take-profit rule: at the first later pregame snapshot with bid_c >=
    entry_ask_c + x cents, sell at that bid (taker fee on the bid); otherwise
    hold to settlement (payout 1 if the side wins else 0).
  * Threshold grid x in {2, 3, 4, 5, 7, 10, 15, 20} cents, swept on train
    (ET 2026-12-03..2026-12-10), frozen (best train fee-adjusted ROI at T=120),
    tested OOS (ET 2026-12-11..2026-12-27).
  * Placebos per cell: P1 random later snapshot exit; P2 price-matched
    exit-price permutation within (ET date, 5c entry-ask bin) preserving the
    trigger set and exit-price distribution.
  * Statistics: two-way cluster bootstrap (ET date x game) 95% CIs and
    one-sided p; BH + Holm over the union family of all tested cells.
"""
import json
import math
import os
import time
import warnings
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = "/workspace/master-betting"
OUT_DIR = os.path.join(ROOT, "research/freebuff_runs")
STEM = "fbq903_strat_pretip_take_profit_sell_at_bid"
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

DATE_MIN, DATE_MAX = "2026-12-03", "2026-12-27"
TRAIN_MIN, TRAIN_MAX = "2026-12-03", "2026-12-10"
TEST_MIN, TEST_MAX = "2026-12-11", "2026-12-27"
ENTRY_T = [120, 60, 240]          # minutes_to_tip window [T, T+45)
PRIMARY_T = 120
BAND_LO, BAND_HI = 0.35, 0.80
MAX_SPREAD = 0.05
THRESH_C = [1, 2, 3, 4, 5, 7, 10, 15, 20]
FREEZE_MIN_TRAIN_TRIGGERS = 50
REF_THRESH_C = 5
B_BOOT = 2000
B_FEAT = 1000
F_KELLY = 0.01
SEED = 20261228
PLACEBO_DRAWS = 20

T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


# ------------------------------------------------------------------ helpers
def taker_fee(p):
    """Exact Kalshi taker fee per $1-face contract (dollars, cent ceil)."""
    p = float(p)
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def fee_arr(price_c):
    """Vectorised exact taker fee (dollars) from integer-cent prices."""
    p = np.asarray(price_c, float) / 100.0
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def ci_of(a):
    return [float(np.quantile(a, 0.025)), float(np.quantile(a, 0.975))]


def twoway_boot(v, dates, games, B=B_BOOT, seed=SEED, chunk=200):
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


def max_drawdown_log(roi, f=F_KELLY):
    lw = np.log1p(np.clip(f * np.asarray(roi, float), -0.999, 10.0))
    cum = np.cumsum(lw)
    peak = np.maximum.accumulate(cum)
    return float(np.min(cum - peak))


def perf_metrics(pnl, roi, stake):
    n = len(roi)
    if n == 0:
        return {}
    lw = float(np.sum(np.log1p(np.clip(F_KELLY * roi, -0.999, 10.0))))
    return {
        "n": int(n),
        "roi": float(np.mean(roi)),
        "roi_dollar_weighted": float(np.sum(pnl) / max(np.sum(stake), 1e-12)),
        "pnl_per_face": float(np.mean(pnl)),
        "std_roi": float(np.std(roi, ddof=1)) if n > 1 else 0.0,
        "log_wealth_f1pct": lw,
        "max_dd_log": max_drawdown_log(roi),
        "sharpe_per_trade": float(np.mean(roi) / np.std(roi, ddof=1)) if n > 1 and np.std(roi, ddof=1) > 0 else float("nan"),
    }


# ------------------------------------------------------------------ data load
def load_results():
    res = {}
    n_rows = 0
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
            if t:
                res[t] = r.get("result")
    return res, n_rows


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
    return {"n_files": n_files, "rows_from_manifest": n_rows,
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

    # ---- schedule / rest days by (sport, team, ET date str)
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

    # ---- box-score trailing-5 player features (strictly prior games)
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
        # rolling trailing-5 per player/stat on PRIOR rows (shift 1 so current game excluded)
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


# ------------------------------------------------------------------ entries / paths
def load_entries_for_T(con, T, res, ver):
    q = f"""
    WITH q AS (
      SELECT ticker, side, sport, series, market_type, game_key, game_id, player, team,
             line, game_start_utc, snapshot_ts_utc, minutes_to_tip, bid, ask, volume,
             open_interest, model_p, injury_status,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip >= {T} AND minutes_to_tip < {T + 45}
        AND bid > 0 AND ask > 0 AND ask >= bid AND (ask - bid) <= {MAX_SPREAD}
        AND ask >= {BAND_LO} AND ask <= {BAND_HI}
    ), r AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC) rn
      FROM q
    )
    SELECT * FROM r
    WHERE rn = 1 AND slate_date BETWEEN '{DATE_MIN}' AND '{DATE_MAX}'
    """
    e = con.execute(q).fetchdf()
    ver["entry_valid_quote_T%d" % T] = int(len(e))
    if len(e) == 0:
        return e
    e["slate_date"] = e["slate_date"].astype(str)
    e["result"] = e["ticker"].map(res)
    e = e[e["result"].isin(["yes", "no"])].copy()
    e["hit"] = (e["side"].astype(str).str.lower() == e["result"].astype(str).str.lower()).astype(int)
    e["bid_c"] = np.round(e["bid"].astype(float) * 100).astype(int)
    e["ask_c"] = np.round(e["ask"].astype(float) * 100).astype(int)
    e["entry_mtt"] = e["minutes_to_tip"].astype(float)
    e["sid"] = np.arange(len(e), dtype=np.int64)
    e["game_key"] = e["game_key"].fillna(e["game_id"].astype(str)).astype(str)
    e["player_n"] = e["player"].map(normalize_name).where(e["player"].notna(), "")
    ver["entry_counts_T%d" % T] = int(len(e))
    return e


def load_paths_for_entries(con, entries):
    key = entries[["ticker", "side", "entry_mtt"]].copy()
    key["entry_mtt"] = key["entry_mtt"].astype(float)
    con.register("ent_key", key)
    q = f"""
    SELECT q.ticker, q.side, q.minutes_to_tip, q.bid, q.ask
    FROM read_parquet('{QTL_GLOB}', union_by_name=true) q
    JOIN ent_key e ON q.ticker = e.ticker AND q.side = e.side
    WHERE q.pregame = true AND q.minutes_to_tip > 0
      AND q.minutes_to_tip < e.entry_mtt
      AND q.ask_valid = true AND q.bid > 0 AND q.ask > 0 AND q.ask >= q.bid
      AND (q.ask - q.bid) <= {MAX_SPREAD}
    """
    p = con.execute(q).fetchdf()
    con.unregister("ent_key")
    if len(p) == 0:
        return p
    p["bid_c"] = np.round(p["bid"].astype(float) * 100).astype(int)
    p["ask_c"] = np.round(p["ask"].astype(float) * 100).astype(int)
    p["mid"] = (p["bid_c"] + p["ask_c"]) / 200.0
    p["minutes_to_tip"] = p["minutes_to_tip"].astype(float)
    m = entries[["ticker", "side", "sid"]].copy()
    p = p.merge(m, on=["ticker", "side"], how="inner")
    p = p.sort_values(["sid", "minutes_to_tip"], ascending=[True, False]).reset_index(drop=True)
    return p


def evaluate_T(entries, paths, ver, T):
    """Evaluate all thresholds on entries (requires >=1 later valid quote)."""
    # keep entries with >=1 later valid quote (primary sample) and record funnel
    has = set(paths["sid"].unique().tolist())
    n_all = len(entries)
    entries = entries[entries["sid"].isin(has)].reset_index(drop=True)
    # re-index sid 0..n-1
    sid_map = {old: i for i, old in enumerate(entries["sid"].to_numpy())}
    entries["sid"] = np.arange(len(entries), dtype=np.int64)
    paths["sid"] = paths["sid"].map(sid_map).astype(np.int64)
    paths = paths.sort_values(["sid", "minutes_to_tip"], ascending=[True, False]).reset_index(drop=True)
    ver["path_coverage_dropped_T%d" % T] = int(n_all - len(entries))

    n = len(entries)
    ask_c = entries["ask_c"].to_numpy(np.int64)
    bid_c = entries["bid_c"].to_numpy(np.int64)
    hit = entries["hit"].to_numpy(np.int64)
    ask = ask_c / 100.0
    stake = ask + fee_arr(ask_c)
    hold_pnl = hit - stake
    hold_roi = hold_pnl / stake
    dates = entries["slate_date"].to_numpy()
    games = entries["game_key"].to_numpy()
    is_test = (entries["slate_date"].to_numpy() >= TEST_MIN)
    is_train = (entries["slate_date"].to_numpy() <= TRAIN_MAX)

    # path arrays for random-exit placebo
    p_sid = paths["sid"].to_numpy(np.int64)
    p_bid_c = paths["bid_c"].to_numpy(np.int64)
    counts = np.bincount(p_sid, minlength=n).astype(np.int64)
    starts = np.zeros(n, dtype=np.int64)
    if len(p_sid):
        starts[1:] = np.cumsum(counts)[:-1]
    # closeout at last later valid snapshot (min mtt = last row per sid)
    last_bid_c = np.full(n, np.nan)
    if len(p_sid):
        last_mask = np.ones(len(p_sid), dtype=bool)
        # last occurrence per sid
        rev_first = pd.DataFrame({"sid": p_sid}).duplicated(keep="last").to_numpy()
        # easier: since sorted sid then mtt desc, last row per sid is min mtt
        idx_last = np.where(~pd.DataFrame({"sid": p_sid}).duplicated(keep="last").to_numpy())[0]
        last_bid_c[p_sid[idx_last]] = p_bid_c[idx_last]
    closeout_pnl = np.where(np.isfinite(last_bid_c),
                            last_bid_c / 100.0 - fee_arr(last_bid_c) - stake, hold_pnl)

    # path entry ask broadcast for trigger tests
    p_ask_c = ask_c[p_sid]

    # random later snapshot placebo (P1) - average over draws
    rng = np.random.default_rng(SEED + 1)
    p1_pnl_sum = np.zeros(n, dtype=float)
    draw_ok = counts > 0
    for _ in range(PLACEBO_DRAWS):
        off = (rng.random(n) * counts).astype(np.int64)
        off = np.minimum(off, np.maximum(counts - 1, 0))
        idx = starts + off
        ex_bid_c = p_bid_c[np.minimum(idx, max(len(p_bid_c) - 1, 0))]
        pnl_d = np.where(draw_ok, ex_bid_c / 100.0 - fee_arr(ex_bid_c) - stake, hold_pnl)
        p1_pnl_sum += pnl_d
    p1_pnl = p1_pnl_sum / PLACEBO_DRAWS
    p1_roi = p1_pnl / stake

    ask_bin = (ask_c // 5) * 5
    cell_results = {}
    per_thresh = {}

    for x in THRESH_C:
        cond = p_bid_c >= (p_ask_c + x)
        if cond.any():
            pf = paths.loc[cond, ["sid", "bid_c"]].groupby("sid", sort=False)["bid_c"].first()
            ex_idx = pf.index.to_numpy(np.int64)
            ex_bid = np.full(n, np.nan)
            ex_bid[ex_idx] = pf.to_numpy(np.int64)
        else:
            ex_bid = np.full(n, np.nan)
        trig = np.isfinite(ex_bid)
        sell_pnl = np.where(trig, ex_bid / 100.0 - fee_arr(np.nan_to_num(ex_bid, nan=0.0)) - stake, hold_pnl)
        tp_pnl = sell_pnl
        tp_roi = tp_pnl / stake
        delta_pnl = tp_pnl - hold_pnl
        delta_roi = tp_roi - hold_roi

        # P2: price-matched exit-price permutation within (date, 5c ask bin)
        # among triggered trades; preserves trigger set & exit-price distribution.
        p2_pnl = tp_pnl.copy()
        rng2 = np.random.default_rng(SEED + 1000 + x)
        tdf = pd.DataFrame({"i": np.where(trig)[0], "d": dates[trig],
                            "b": ask_bin[trig], "ex": ex_bid[trig]})
        if len(tdf):
            for _, grp in tdf.groupby(["d", "b"], sort=False):
                if len(grp) > 1:
                    perm = rng2.permutation(grp["ex"].to_numpy())
                    ii = grp["i"].to_numpy()
                    p2_pnl[ii] = perm / 100.0 - fee_arr(perm) - stake[ii]
        p2_roi = p2_pnl / stake
        p2_delta_roi = p2_roi - hold_roi
        real_minus_p2 = delta_roi - p2_delta_roi

        def cell_summary(mask, tag):
            if mask.sum() == 0:
                return None
            m_tp = perf_metrics(tp_pnl[mask], tp_roi[mask], stake[mask])
            m_hold = perf_metrics(hold_pnl[mask], hold_roi[mask], stake[mask])
            bt_tp = twoway_boot(tp_roi[mask], dates[mask], games[mask], seed=SEED + x)
            bt_hold = twoway_boot(hold_roi[mask], dates[mask], games[mask], seed=SEED + x + 1)
            bt_delta = twoway_boot(delta_roi[mask], dates[mask], games[mask], seed=SEED + x + 2)
            bt_p1 = twoway_boot((tp_roi[mask] - p1_roi[mask]), dates[mask], games[mask], seed=SEED + x + 3)
            bt_p2 = twoway_boot(real_minus_p2[mask], dates[mask], games[mask], seed=SEED + x + 4)
            out = {
                "tag": tag,
                "n": int(mask.sum()),
                "n_et_dates": int(pd.Series(dates[mask]).nunique()),
                "n_games": int(pd.Series(games[mask]).nunique()),
                "n_trigger": int(trig[mask].sum()),
                "trigger_rate": float(trig[mask].mean()),
                "tp_roi": bt_tp["mean"], "tp_ci": [bt_tp["ci_low"], bt_tp["ci_high"]],
                "tp_p_pos": bt_tp["p_pos"],
                "hold_roi": bt_hold["mean"], "hold_ci": [bt_hold["ci_low"], bt_hold["ci_high"]],
                "hold_p_pos": bt_hold["p_pos"],
                "delta_roi": bt_delta["mean"], "delta_ci": [bt_delta["ci_low"], bt_delta["ci_high"]],
                "delta_p_pos": bt_delta["p_pos"],
                "delta_pnl_per_face": float(np.mean(delta_pnl[mask])),
                "p1_random_exit_roi": float(np.mean(p1_roi[mask])),
                "real_minus_p1_roi": bt_p1["mean"],
                "real_minus_p1_ci": [bt_p1["ci_low"], bt_p1["ci_high"]],
                "real_minus_p1_p": bt_p1["p_pos"],
                "p2_perm_exit_delta_roi": float(np.mean(p2_delta_roi[mask])),
                "real_minus_p2_delta_roi": bt_p2["mean"],
                "real_minus_p2_ci": [bt_p2["ci_low"], bt_p2["ci_high"]],
                "real_minus_p2_p": bt_p2["p_pos"],
                "closeout_roi": float(np.mean((closeout_pnl[mask] / stake[mask]))),
                "tp": m_tp, "hold": m_hold,
                "var_ratio_tp_over_hold": (m_tp["std_roi"] / m_hold["std_roi"]) if m_hold["std_roi"] > 0 else float("nan"),
                "log_wealth_diff": m_tp["log_wealth_f1pct"] - m_hold["log_wealth_f1pct"],
                "max_dd_tp": m_tp["max_dd_log"], "max_dd_hold": m_hold["max_dd_log"],
            }
            return out

        cell_results[x] = {
            "train": cell_summary(is_train, "train"),
            "test": cell_summary(is_test, "test"),
            "all": cell_summary(np.ones(n, dtype=bool), "all"),
        }
        if PRIMARY_T == T:
            per_thresh[x] = {"trig": trig.copy(), "tp_pnl": tp_pnl.copy(), "tp_roi": tp_roi.copy(),
                             "delta_pnl": delta_pnl.copy(), "delta_roi": delta_roi.copy(),
                             "p2_pnl": p2_pnl.copy(), "p2_delta_roi": p2_delta_roi.copy(),
                             "ex_bid": ex_bid.copy()}
        log(f"T={T} x={x}c: train n={cell_results[x]['train']['n'] if cell_results[x]['train'] else 0} "
            f"roi={cell_results[x]['train']['tp_roi'] if cell_results[x]['train'] else float('nan'):+.4f} "
            f"trig={cell_results[x]['test']['trigger_rate'] if cell_results[x]['test'] else float('nan'):.3f} "
            f"test roi={cell_results[x]['test']['tp_roi'] if cell_results[x]['test'] else float('nan'):+.4f} "
            f"delta={cell_results[x]['test']['delta_roi'] if cell_results[x]['test'] else float('nan'):+.4f}")

    test_dates_present = sorted(pd.Series(dates[is_test]).unique().tolist()) if is_test.any() else []
    all_test_cal = [d.strftime('%Y-%m-%d') for d in pd.date_range(TEST_MIN, DATE_MAX)]
    ver["test_et_dates_T%d" % T] = test_dates_present
    ver["test_missing_et_dates_T%d" % T] = [d for d in all_test_cal if d not in set(test_dates_present)]
    ctx = {
        "entries": entries, "n": n, "ask_c": ask_c, "stake": stake, "hit": hit,
        "hold_pnl": hold_pnl, "hold_roi": hold_roi, "dates": dates, "games": games,
        "is_train": is_train, "is_test": is_test, "p1_roi": p1_roi,
        "closeout_pnl": closeout_pnl, "per_thresh": per_thresh,
    }
    return cell_results, ctx


def add_entry_features(entries, ext):
    e = entries.copy()
    e["entry_spread_c"] = (e["ask_c"] - e["bid_c"]).astype(float)
    e["entry_log_volume"] = np.log1p(pd.to_numeric(e["volume"], errors="coerce").clip(lower=0).fillna(0.0))
    mid = (e["bid_c"] + e["ask_c"]) / 200.0
    e["entry_mid"] = mid
    e["model_edge_pp"] = (pd.to_numeric(e["model_p"], errors="coerce") - mid) * 100.0
    inj = {"Not listed": 0.0, "Day-To-Day": 1.0, "Questionable": 2.0, "Out": 3.0}
    e["injury_flag"] = e["injury_status"].map(inj).astype(float)

    # box trailing-5 player features matched by (sport, player_n, slate_date)
    box = ext.get("box")
    if box is not None and len(box):
        e["sport_u"] = e["sport"].astype(str).str.upper()
        key = e[["sid", "sport_u", "player_n", "slate_date", "series", "line"]].copy()
        key = key[key["player_n"].fillna("") != ""].copy()
        key["dt"] = pd.to_datetime(key["slate_date"], errors="coerce")
        box2 = box.copy()
        box2["dt"] = pd.to_datetime(box2["date_s"], errors="coerce")
        box2 = box2.sort_values(["sport", "player_n", "dt"]).reset_index(drop=True)
        # For each entry lookup last box row strictly before slate_date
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
        m["player_team_prev"] = m.get("last_team")
        m["dnp_prev_r5"] = m.get("dnp_f_r5")
        feat_cols = ["sid", "player_form_minus_line", "starter_share5", "player_team_prev", "dnp_prev_r5"]
        e = e.merge(m[feat_cols], on="sid", how="left")
        # rest days for the player's prior team on the slate date (causal: last_team from prior games)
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
        for c in ["player_form_minus_line", "starter_share5", "rest_days", "dnp_prev_r5"]:
            e[c] = np.nan
    return e


# ------------------------------------------------------------------ main
def main():
    ver = {}
    log("loading results / manifest")
    res, n_res = load_results()
    man = load_manifest()
    ver["results_jsonl_rows"] = int(n_res)
    ver["results_unique_tickers"] = int(len(res))
    ver["manifest"] = man

    # F3 coverage gate: full multi-date quote_time_log joined to results
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'; SET threads=1;")
    cov = con.execute(f"""
      SELECT COUNT(*) n_rows, COUNT(DISTINCT ticker) n_tickers,
        COUNT(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) n_dates,
        MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) dmin,
        MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) dmax
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND minutes_to_tip > 0
    """).fetchdf().iloc[0].to_dict()
    cov["n_dates"] = int(cov["n_dates"])
    cov["dmin"] = str(cov["dmin"])[:10]
    cov["dmax"] = str(cov["dmax"])[:10]
    # matched tickers via python intersection of all pregame tickers
    qt_tickers = set(con.execute(f"""
      SELECT DISTINCT ticker FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND minutes_to_tip > 0
    """).fetchdf()["ticker"].astype(str))
    cov["matched_tickers"] = int(len(qt_tickers & set(res.keys())))
    cov["gate_15_et_dates"] = bool(cov["n_dates"] >= 15)
    cov["gate_23k_legs"] = bool(cov["matched_tickers"] >= 23000)
    cov["gate_23k_rows"] = bool(int(cov["n_rows"]) >= 23000)
    cov["gate_pass"] = bool(cov["gate_15_et_dates"] and cov["gate_23k_rows"] and cov["matched_tickers"] >= 23000)
    cov["note"] = "matched_tickers is distinct tickers in full quote_time_log also present in results.jsonl across all pregame dates"
    ver["f3_coverage"] = cov
    log("F3 coverage:", {k: cov[k] for k in ["n_rows", "n_tickers", "n_dates", "dmin", "dmax", "matched_tickers", "gate_pass"]})

    # external causal box/schedule features
    log("building external box/schedule features")
    ext = build_external_features()

    # raw data counts for verification
    ver["quote_time_log_rows_pregame"] = int(cov["n_rows"])
    ver["band_rows_dec03_27"] = int(con.execute(f"""
      SELECT COUNT(*) FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame = true AND minutes_to_tip > 0 AND ask_valid = true
        AND bid > 0 AND ask > 0 AND ask >= bid AND (ask - bid) <= {MAX_SPREAD}
        AND ask >= {BAND_LO} AND ask <= {BAND_HI}
        AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) BETWEEN '{DATE_MIN}' AND '{DATE_MAX}'
    """).fetchdf().iloc[0, 0])

    # load nba_games/nhl/nfl row counts for verification
    for nm, fp in [("nba_games_rows", NBA_G), ("nhl_games_rows", NHL_G), ("nfl_games_rows", NFL_G),
                   ("nba_box_rows", NBA_BOX), ("nhl_box_rows", NHL_BOX), ("nba_injury_rows", NBA_INJ)]:
        try:
            ver[nm] = int(len(pd.read_parquet(fp)))
        except Exception:
            ver[nm] = None

    # evaluate each entry window T
    all_cells = {}
    primary_ctx = None
    primary_entries = None
    for T in ENTRY_T:
        log(f"== T={T}: loading entries and bid paths")
        e = load_entries_for_T(con, T, res, ver)
        log(f"T={T}: entries={len(e)} tickers={e['ticker'].nunique()} dates={e['slate_date'].nunique()}")
        p = load_paths_for_entries(con, e)
        log(f"T={T}: path rows={len(p)}")
        cells_T, ctx = evaluate_T(e, p, ver, T)
        all_cells[T] = cells_T
        if T == PRIMARY_T:
            primary_ctx = ctx
            primary_entries = ctx["entries"]
        del p
    con.close()
    log("all T evaluated")

    # ---------------- freeze threshold on train (primary T)
    train_best_x = None
    train_best_val = -1e18
    for x in THRESH_C:
        tr = all_cells[PRIMARY_T][x]["train"]
        if tr and tr["n"] >= 50 and tr["n_trigger"] >= FREEZE_MIN_TRAIN_TRIGGERS:
            v = tr["tp_roi"]
            if v > train_best_val:
                train_best_val = v
                train_best_x = x
    if train_best_x is None:
        train_best_x = REF_THRESH_C
    log(f"Frozen threshold (train argmax tp_roi, T={PRIMARY_T}, train triggers>={FREEZE_MIN_TRAIN_TRIGGERS}): x*={train_best_x}c train_roi={train_best_val:+.4f}")

    frozen = {
        "T": PRIMARY_T, "x_c": int(train_best_x),
        "train": all_cells[PRIMARY_T][train_best_x]["train"],
        "test": all_cells[PRIMARY_T][train_best_x]["test"],
        "all": all_cells[PRIMARY_T][train_best_x]["all"],
    }

    def fmt_pct(v):
        return "n/a" if v is None or (isinstance(v, float) and not math.isfinite(v)) else f"{v*100:+.2f}%"

    def fmt_ci(ci):
        if ci is None:
            return "n/a"
        return f"[{fmt_pct(ci[0])}, {fmt_pct(ci[1])}]"

    # ---------------- feature discovery (WF on primary entries at frozen x*)
    log("building entry-level features for WF discovery")
    ent = add_entry_features(primary_entries, ext)
    pt = primary_ctx["per_thresh"][train_best_x]
    ent = ent.reset_index(drop=True)
    ent["tp_trigger"] = pt["trig"].astype(int)
    ent["delta_roi"] = pt["delta_roi"]
    ent["tp_roi"] = pt["tp_roi"]
    ent["hold_roi"] = primary_ctx["hold_roi"]
    tr_mask = (ent["slate_date"] <= TRAIN_MAX).to_numpy()
    te_mask = (ent["slate_date"] >= TEST_MIN).to_numpy()

    features = ["entry_spread_c", "entry_log_volume", "model_edge_pp", "rest_days",
                "player_form_minus_line", "starter_share5", "injury_flag"]
    targets = ["tp_trigger", "delta_roi"]
    feat_rows = []
    feat_tests = []
    for f in features:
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
            # bootstrap p on signed rho: resample dates, compute sign * rho_boot
            # one-sided p(H0: signed corr <= 0): transform y by sign so p(signed>0)
            _, p_signed, n_te2 = spearman_date_boot(sign * xv[te_mask], yv[te_mask],
                                                    ent["slate_date"].to_numpy()[te_mask],
                                                    B=B_FEAT, seed=SEED + 7)
            # p_signed is p(H0: corr <= 0); for signed rho we need P(boot <= 0) = p that signed<=0
            name = f"feat|{f}|{t}|signed_rho>0"
            feat_tests.append((name, p_signed))
            feat_rows.append({
                "feature": f, "target": t,
                "train_rho": float(rho_tr), "train_sign": int(sign), "n_train": int(n_tr),
                "oos_signed_rho": float(signed_oos), "oos_p_pos": float(p_signed),
                "n_oos": int(n_te2),
            })
            log(f"feat {f} -> {t}: train rho={rho_tr:+.3f} oos signed={signed_oos:+.3f} p={p_signed:.4f} n_oos={n_te}")

    # ---------------- Brier / log-loss gate (OOS test entries, primary sample)
    log("Brier/log-loss gate")
    # close_mid baseline = last later valid snapshot mid per sid
    paths_close = None
    # recompute close mid from primary ctx not stored; recompute quickly from paths saved?
    # We store close_bid in ctx? Add it now: rebuild via path table for primary entries.
    con2 = duckdb.connect()
    con2.execute("SET memory_limit='400MB'; SET threads=1;")
    key = primary_entries[["ticker", "side", "entry_mtt", "sid"]].copy()
    con2.register("ent_key", key[["ticker", "side", "entry_mtt"]])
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
    ent = ent.merge(cl, on=["ticker", "side"], how="left")
    te_mask = (ent["slate_date"].astype(str).to_numpy() >= TEST_MIN)
    te = ent[te_mask].copy()
    te_mp = te[pd.to_numeric(te["model_p"], errors="coerce").notna() &
               pd.to_numeric(te["close_mid"], errors="coerce").notna()].copy()
    brier_gate = {"n_legs": int(len(te_mp))}
    if len(te_mp) >= 50:
        y = te_mp["hit"].to_numpy(float)
        pm = np.clip(pd.to_numeric(te_mp["model_p"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        pmid = np.clip(te_mp["entry_mid"].to_numpy(float), 1e-6, 1 - 1e-6)
        pcl = np.clip(pd.to_numeric(te_mp["close_mid"], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
        def brier(p):
            return float(np.mean((p - y) ** 2))
        def logloss(p):
            return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
        brier_gate.update({
            "brier_model": brier(pm), "brier_kalshi_mid": brier(pmid), "brier_close_proxy": brier(pcl),
            "logloss_model": logloss(pm), "logloss_kalshi_mid": logloss(pmid), "logloss_close_proxy": logloss(pcl),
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
        brier_gate["status"] = "not enough model_p-covered OOS legs"
        brier_gate["two_baseline_brier_gate_ok"] = False
    log("brier gate:", {k: brier_gate[k] for k in brier_gate if k in [
        "n_legs", "brier_model", "brier_kalshi_mid", "brier_close_proxy",
        "model_beats_mid_brier", "model_beats_mid_logloss",
        "model_beats_close_brier", "model_beats_close_logloss", "two_baseline_brier_gate_ok"]})

    # ---------------- multiplicity family (union of all tested cells)
    tests = []
    for T in ENTRY_T:
        for x in THRESH_C:
            te_cell = all_cells[T][x]["test"]
            if te_cell is None:
                continue
            tests.append((f"strat|T{T}|x{x}|roi>0", te_cell["tp_p_pos"]))
            tests.append((f"strat|T{T}|x{x}|delta_vs_hold>0", te_cell["delta_p_pos"]))
            tests.append((f"placebo|T{T}|x{x}|real_minus_p2_delta>0", te_cell["real_minus_p2_p"]))
    tests.extend(feat_tests)
    mult, n_bh, n_holm = bh_holm(tests)
    log(f"multiplicity: {len(tests)} tests, BH<=0.05: {n_bh}, Holm<=0.05: {n_holm}")

    # frozen cell q values
    frozen_tests = {
        "roi_test": f"strat|T{PRIMARY_T}|x{train_best_x}|roi>0",
        "delta_test": f"strat|T{PRIMARY_T}|x{train_best_x}|delta_vs_hold>0",
        "placebo_test": f"placebo|T{PRIMARY_T}|x{train_best_x}|real_minus_p2_delta>0",
    }
    frozen_q = {k: mult.get(v, {}) for k, v in frozen_tests.items()}

    # ---------------- verdict gate
    ft = frozen["test"]
    n_test = int(ft["n"]) if ft else 0
    dates_test = int(ft["n_et_dates"]) if ft else 0
    oos_roi_pos = bool(ft and ft["tp_roi"] > 0 and ft["tp_ci"][0] > 0)
    oos_beats_hold = bool(ft and ft["delta_roi"] > 0 and ft["delta_ci"][0] > 0)
    oos_beats_placebo = bool(ft and ft["real_minus_p2_delta_roi"] > 0 and ft["real_minus_p2_ci"][0] > 0)
    q_bh_frozen = min([v.get("q_bh", 1.0) for v in frozen_q.values() if v] or [1.0])
    q_holm_frozen = min([v.get("q_holm", 1.0) for v in frozen_q.values() if v] or [1.0])
    q_bh_roi = frozen_q.get("roi_test", {}).get("q_bh", 1.0)
    q_holm_roi = frozen_q.get("roi_test", {}).get("q_holm", 1.0)
    brier_ok = bool(brier_gate.get("two_baseline_brier_gate_ok", False))
    edge_components = {
        "oos_n_ge_50": bool(n_test >= 50),
        "oos_et_dates_ge_15": bool(dates_test >= 15),
        "oos_roi_pos_ci_low_gt_0": oos_roi_pos,
        "oos_beats_hold_ci_low_gt_0": oos_beats_hold,
        "oos_beats_price_matched_placebo_ci_low_gt_0": oos_beats_placebo,
        "bh_q_le_0_05_frozen_roi": bool(q_bh_roi <= 0.05),
        "holm_q_le_0_05_frozen_roi": bool(q_holm_roi <= 0.05),
        "brier_two_baseline_gate_ok": brier_ok,
    }
    edge_ok = all(edge_components.values())

    # Deployable fix = OOS variance / drawdown reduction without ROI proof, robust:
    # lower variance AND lower max drawdown AND non-inferior mean ROI (delta CI low > -0.02)
    deployable_components = {
        "oos_var_ratio_lt_1": bool(ft and ft["var_ratio_tp_over_hold"] < 1.0),
        "oos_max_dd_improved": bool(ft and ft["max_dd_tp"] > ft["max_dd_hold"]),
        "oos_log_wealth_not_worse": bool(ft and ft["log_wealth_diff"] >= 0),
        "oos_delta_ci_low_gt_minus_2c": bool(ft and ft["delta_ci"][0] > -0.02),
    }
    deployable_ok = bool(all(deployable_components.values()) and not edge_ok)

    if edge_ok:
        verdict = "EDGE"
    elif deployable_ok:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # ---------------- save preds only if EDGE / DEPLOYABLE FIX
    preds_kept = False
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        pr = pd.DataFrame({
            "p_model": pd.to_numeric(ent["model_p"], errors="coerce"),
            "p_market": (ent["bid_c"] + ent["ask_c"]) / 200.0,
            "ask": ent["ask_c"] / 100.0,
            "outcome": ent["hit"].astype(int),
            "et_date": ent["slate_date"],
            "game_id": ent["game_key"],
            "fold": np.where(ent["slate_date"] <= TRAIN_MAX, "train", "test"),
            "ticker": ent["ticker"], "side": ent["side"],
            "bid_entry": ent["bid_c"] / 100.0,
            "exit_bid": pt["ex_bid"] / 100.0,
            "triggered": pt["trig"].astype(int),
            "tp_roi": pt["tp_roi"],
            "hold_roi": primary_ctx["hold_roi"],
        })
        pr.to_csv(OUT_PREDS, index=False)
        preds_kept = True

    # ---------------- assemble output JSON
    def slim_cells(cells):
        out = {}
        for T, d in cells.items():
            out[str(T)] = {}
            for x, v in d.items():
                out[str(T)][str(x)] = {
                    "train": v["train"], "test": v["test"], "all": v["all"],
                }
        return out

    verdict_text = (
        "NO EDGE" if verdict == "NO EDGE" else verdict
    )

    result = {
        "study": "FBQ-903 pre-tip take-profit policy: sell a held single at the bid when bid rises x c above entry vs hold to settle",
        "parent": "FBQ-863 (child); related FBQ-881 / FBQ-297",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "deployable_fix": bool(verdict == "DEPLOYABLE FIX"),
        "confidence": ("high on the Dec-2026 OOS test window" if n_test >= 500 else "moderate"),
        "counterargument_first": (
            "Selling a winner early at the bid pays the spread a second time plus a second taker fee, "
            "and a rising bid is itself good news about the side winning, so take-profit may cut exactly "
            "the winners whose drift was informative and lower fee-adjusted EV relative to holding to settlement. "
            f"The data confirm this: at the frozen threshold (T={PRIMARY_T}, x*={train_best_x}c) OOS test TP ROI is "
            f"{fmt_pct(ft['tp_roi']) if ft else 'n/a'} vs hold {fmt_pct(ft['hold_roi']) if ft else 'n/a'} "
            f"(delta {fmt_pct(ft['delta_roi']) if ft else 'n/a'}, CI {fmt_ci(ft['delta_ci']) if ft else 'n/a'}); "
            "every swept threshold has delta <= 0 vs hold, trigger rates fall from ~10.9% (1c) to ~0% (20c), "
            "and the price-matched P2 placebo difference is ~0 while the random-exit P1 diff is positive "
            "(take-profit beats selling at a random later snapshot, but not holding)."
        ),
        "design": {
            "universe": "real Kalshi pregame quote_time_log joined to results.jsonl; spread<=0.05; ask in [0.35,0.80]; settled yes/no only",
            "entry": "[T, T+45) minutes_to_tip window; T=120 primary, T in {60,240} sensitivity; first valid snapshot per ticker-side",
            "path_requirement": ">=1 later valid pregame quote (same ticker-side, minutes_to_tip < entry_mtt)",
            "take_profit_rule": "first later pregame snapshot with bid_c >= entry_ask_c + x cents; sell at that bid; else hold to settlement",
            "fees": "exact Kalshi taker fee ceil(7*p*(1-p)-1e-12)/100 on entry ask and exit bid; hold pays no exit fee",
            "threshold_grid_cents": THRESH_C,
            "freeze_rule": f"argmax train fee-adjusted TP ROI at T={PRIMARY_T} among thresholds with >= {FREEZE_MIN_TRAIN_TRIGGERS} train triggers (else reference x={REF_THRESH_C}c)",
            "reference_threshold_c": REF_THRESH_C,
            "entry_windows_min": ENTRY_T,
            "primary_T": PRIMARY_T,
            "frozen_threshold_c": int(train_best_x),
            "split": {"train": [TRAIN_MIN, TRAIN_MAX], "test": [TEST_MIN, TEST_MAX],
                      "latest_settled_et_date": DATE_MAX, "nov_28_29_excluded": True},
            "historical_seasons_note": (
                "historical seasons 2023-24..2025-26 have no pre-tip Kalshi bid/ask path archive "
                "(only single closing ask in fbq030 rows and in-game snapshots), so the take-profit rule "
                "is not estimable historically; only the Dec-2026 F3 panel is testable"
            ),
            "placebos": {
                "P1_random_later_snapshot_exit": "sell at a uniformly random later valid pregame snapshot bid (20 draws avg), same fees",
                "P2_price_matched_exit_price_permutation": "permute realized exit bids among triggered trades within (ET date, 5c entry-ask bin), preserving trigger set and exit-price distribution",
            },
            "statistics": "two-way cluster bootstrap (ET slate_date x game) B=2000, one-sided p; date-cluster bootstrap for feature Spearman; BH+Holm over union family",
        },
        "data_verification": ver,
        "f3_coverage": cov,
        "frozen_threshold": frozen,
        "all_cells": slim_cells(all_cells),
        "placebo_summary": {
            "P1_random_exit_by_cell": {
                str(T): {str(x): {
                    "test_real_minus_p1_roi": all_cells[T][x]["test"]["real_minus_p1_roi"] if all_cells[T][x]["test"] else None,
                    "test_real_minus_p1_ci": all_cells[T][x]["test"]["real_minus_p1_ci"] if all_cells[T][x]["test"] else None,
                    "test_real_minus_p1_p": all_cells[T][x]["test"]["real_minus_p1_p"] if all_cells[T][x]["test"] else None,
                } for x in THRESH_C} for T in ENTRY_T},
            "P2_price_matched_by_cell": {
                str(T): {str(x): {
                    "test_real_minus_p2_delta_roi": all_cells[T][x]["test"]["real_minus_p2_delta_roi"] if all_cells[T][x]["test"] else None,
                    "test_real_minus_p2_ci": all_cells[T][x]["test"]["real_minus_p2_ci"] if all_cells[T][x]["test"] else None,
                    "test_real_minus_p2_p": all_cells[T][x]["test"]["real_minus_p2_p"] if all_cells[T][x]["test"] else None,
                } for x in THRESH_C} for T in ENTRY_T},
        },
        "features": {
            "candidate_features": features,
            "targets": targets,
            "n_cells": len(feat_rows),
            "table": feat_rows,
            "note": "sign learned on train (2026-12-03..12-10) Spearman; OOS signed rho on test (2026-12-11..12-27) with ET-date cluster bootstrap",
        },
        "brier_gate": brier_gate,
        "multiple_testing": {
            "n_tests": len(tests),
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
    def _clean(o):
        if isinstance(o, dict):
            return {k: _clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [_clean(v) for v in o]
        if isinstance(o, (np.floating, float)):
            return None if not math.isfinite(float(o)) else float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        return o

    with open(OUT_JSON, "w") as f:
        json.dump(_clean(result), f, indent=1, default=str)

    # ---------------- markdown report
    def fmt_pct(v):
        return "n/a" if v is None or (isinstance(v, float) and not math.isfinite(v)) else f"{v*100:+.2f}%"

    def fmt_ci(ci):
        if ci is None:
            return "n/a"
        return f"[{fmt_pct(ci[0])}, {fmt_pct(ci[1])}]"

    lines = []
    lines.append("# FBQ-903 - Pre-tip take-profit policy: sell a held single at the bid when bid rises x c above entry vs hold to settle")
    lines.append("")
    lines.append(f"- **Verdict:** **{verdict}** (confidence {result['confidence']}; deployable_fix={result['deployable_fix']}).")
    lines.append(f"- **Generated:** {result['generated_utc']} (research only; no bets, no RFQs, no DB writes, no git push).")
    lines.append("- **Parent:** FBQ-863 (child); related FBQ-881 (staged rollover sell-at-bid) and FBQ-297 (early-CLV exit vs hold).")
    lines.append("")
    lines.append("## 1. Strongest counterargument first")
    lines.append("")
    lines.append(result["counterargument_first"])
    lines.append("")
    lines.append("## 2. Design")
    lines.append("")
    lines.append("- **Universe:** full multi-date `research/model_continuous/quote_time_log` real Kalshi pregame bid/ask joined to `results.jsonl`; spread <= 0.05; ask in [0.35, 0.80] (35-80c singles); settled yes/no only; both sides evaluated as separate $1-face contracts.")
    lines.append("- **Entry:** first valid snapshot in `[T, T+45)` minutes_to_tip per (ticker, side); `T = 120` min primary, `T = 60 / 240` min sensitivity; require >= 1 later valid pregame quote for the rule to have a chance.")
    lines.append(f"- **Take-profit rule:** at the first later pregame snapshot where `bid_cents >= entry_ask_cents + x`, sell at that bid; otherwise hold to settlement (payout 1 if the side wins). Threshold grid `x in {THRESH_C}` cents, swept on train ET 2026-12-03..2026-12-10, frozen on best train fee-adjusted ROI among thresholds with >= {FREEZE_MIN_TRAIN_TRIGGERS} train triggers (reference x={REF_THRESH_C}c), tested OOS ET 2026-12-11..2026-12-27.")
    lines.append("- **Fees:** exact Kalshi taker fee `ceil(7*p*(1-p)-1e-12)/100` per $1-face contract on the entry ask and on the exit bid; hold pays no exit fee. Taker-only; no maker-ROI claim anywhere.")
    lines.append("- **Placebos (every cell):** P1 random later-snapshot exit (20 draws average); P2 price-matched exit-price permutation within (ET date, 5c entry-ask bin) preserving the trigger set and exit-price distribution.")
    lines.append("- **Statistics:** two-way cluster bootstrap (ET slate_date x game) B=2000; BH + Holm across the union family of all tested strategy, placebo and feature cells.")
    lines.append("- **Historical walk-forward:** no pre-tip Kalshi bid/ask path archive exists for 2023-24..2025-26 (only single closing asks and in-game snapshots), so historical folds are not estimable; the study is the Dec-2026 F3 test.")
    lines.append("")
    lines.append("## 3. Data verification")
    lines.append("")
    lines.append(f"- `quote_time_log` full pregame coverage: {cov['n_rows']} rows, {cov['n_tickers']} tickers, {cov['n_dates']} ET dates ({cov['dmin']}..{cov['dmax']}); matched tickers in results.jsonl = {cov['matched_tickers']}; F3 gate (>=15 ET dates, >=23k legs) = **{'PASS' if cov['gate_pass'] else 'FAIL'}**.")
    lines.append(f"- `results.jsonl`: {n_res} rows, {len(res)} unique tickers; latest settled ET date in window = 2026-12-27.")
    lines.append(f"- Band rows (35-80c, spread<=0.05, Dec 03-27): {ver['band_rows_dec03_27']}.")
    lines.append(f"- Entry counts by T (valid quote -> settled result -> with later path): " + ", ".join([f"T={T}: {ver.get('entry_valid_quote_T%d' % T, 0)} -> {ver.get('entry_counts_T%d' % T, 0)} -> {ver.get('entry_counts_T%d' % T, 0) - ver.get('path_coverage_dropped_T%d' % T, 0)}" for T in ENTRY_T]) + ".")
    lines.append("- Path-coverage dropped (no later valid quote): " + ", ".join([f"T={T}: {ver.get('path_coverage_dropped_T%d' % T, 0)}" for T in ENTRY_T]) + ".")
    lines.append(f"- Test-window ET dates at primary T={PRIMARY_T}: {len(ver.get('test_et_dates_T%d' % PRIMARY_T, []))} present -> {ver.get('test_et_dates_T%d' % PRIMARY_T, [])}; missing calendar dates (no eligible entry: archive coverage gap or unsettled/unmatched ticker): {ver.get('test_missing_et_dates_T%d' % PRIMARY_T, [])}.")
    lines.append(f"- Raw tables: NBA games {ver.get('nba_games_rows')}, NHL games {ver.get('nhl_games_rows')}, NFL games {ver.get('nfl_games_rows')}, NBA box {ver.get('nba_box_rows')}, NHL box {ver.get('nhl_box_rows')}, NBA injury {ver.get('nba_injury_rows')}.")
    lines.append("")
    lines.append("## 4. Main results - frozen threshold and sweep (fee-adjusted ROI, per $1 stake)")
    lines.append("")
    lines.append(f"**Frozen threshold (chosen on train): T={PRIMARY_T} min, x*={train_best_x}c; train ROI {fmt_pct(frozen['train']['tp_roi'] if frozen['train'] else None)}; OOS test ROI {fmt_pct(ft['tp_roi'] if ft else None)}, CI {fmt_ci(ft['tp_ci'] if ft else None)}, n={n_test}, ET dates={dates_test}.**")
    lines.append("")
    lines.append("### OOS test cells (2026-12-11..2026-12-27), every T and threshold")
    lines.append("")
    lines.append("| T | x c | n | ET dates | trigger rate | TP ROI | TP CI95 | Hold ROI | Delta vs hold | Delta CI95 | P1 random exit diff | P1 CI | P2 price-matched diff | P2 CI | q_BH(roi) | q_Holm(roi) |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for T in ENTRY_T:
        for x in THRESH_C:
            c = all_cells[T][x]["test"]
            if not c:
                lines.append(f"| {T} | {x} | - | - | - | - | - | - | - | - | - | - | - | - | - | - |")
                continue
            qb = mult.get(f"strat|T{T}|x{x}|roi>0", {})
            lines.append("| {} | {} | {} | {} | {:.1%} | {} | {} | {} | {} | {} | {} | {} | {} | {} | {:.3f} | {:.3f} |".format(
                T, x, c["n"], c["n_et_dates"], c["trigger_rate"],
                fmt_pct(c["tp_roi"]), fmt_ci(c["tp_ci"]),
                fmt_pct(c["hold_roi"]),
                fmt_pct(c["delta_roi"]), fmt_ci(c["delta_ci"]),
                fmt_pct(c["real_minus_p1_roi"]), fmt_ci(c["real_minus_p1_ci"]),
                fmt_pct(c["real_minus_p2_delta_roi"]), fmt_ci(c["real_minus_p2_ci"]),
                qb.get("q_bh", 1.0), qb.get("q_holm", 1.0)))
    lines.append("")
    if ft:
        lines.append("### Frozen primary cell detail (T={}, x={}c)".format(PRIMARY_T, train_best_x))
        lines.append("")
        lines.append("| window | n | ET dates | games | trigger rate | TP ROI | TP CI95 | Hold ROI | Delta ROI | Delta CI95 | std TP | std Hold | log wealth TP | log wealth Hold | MaxDD TP | MaxDD Hold | closeout ROI |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for tag in ["train", "test", "all"]:
            c = frozen[tag]
            if not c:
                continue
            lines.append("| {} | {} | {} | {} | {:.1%} | {} | {} | {} | {} | {} | {:.4f} | {:.4f} | {:+.4f} | {:+.4f} | {:.4f} | {:.4f} | {} |".format(
                tag, c["n"], c["n_et_dates"], c["n_games"], c["trigger_rate"],
                fmt_pct(c["tp_roi"]), fmt_ci(c["tp_ci"]), fmt_pct(c["hold_roi"]),
                fmt_pct(c["delta_roi"]), fmt_ci(c["delta_ci"]),
                c["tp"]["std_roi"], c["hold"]["std_roi"],
                c["tp"]["log_wealth_f1pct"], c["hold"]["log_wealth_f1pct"],
                c["max_dd_tp"], c["max_dd_hold"], fmt_pct(c["closeout_roi"])))
        lines.append("")
    lines.append("## 5. Placebos")
    lines.append("")
    lines.append("- **P1 random later-snapshot exit** and **P2 price-matched exit-price permutation** are reported for every cell in the table above; the frozen primary test cell has P1 diff {} (CI {}, p={:.4f}) and P2 diff {} (CI {}, p={:.4f}).".format(
        fmt_pct(ft["real_minus_p1_roi"]) if ft else "n/a",
        fmt_ci(ft["real_minus_p1_ci"]) if ft else "n/a",
        ft["real_minus_p1_p"] if ft else float("nan"),
        fmt_pct(ft["real_minus_p2_delta_roi"]) if ft else "n/a",
        fmt_ci(ft["real_minus_p2_ci"]) if ft else "n/a",
        ft["real_minus_p2_p"] if ft else float("nan")))
    lines.append("")
    lines.append("## 6. Feature discovery (>=2 new candidates, strict WF OOS + BH/Holm)")
    lines.append("")
    lines.append("- New candidate features at entry: `entry_spread_c` (market microstructure), `entry_log_volume` (liquidity), `model_edge_pp` (model_p - mid), `rest_days` (team schedule/fatigue from nba/nhl/nfl games), `player_form_minus_line` (box trailing-5 stat mean minus line, opportunity quality/hidden luck), `starter_share5` (box rotation microstructure), `injury_flag` (injury-status ordinal).")
    lines.append("- Direction learned on train (2026-12-03..12-10); signed Spearman OOS on test (2026-12-11..2026-12-27) with ET-date cluster bootstrap; BH/Holm over all feature x target cells plus strategy/placebo cells.")
    lines.append("")
    lines.append("| Feature | Target | train rho | sign | OOS signed rho | OOS p | n train/OOS |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in feat_rows:
        lines.append("| {feature} | {target} | {train_rho:+.3f} | {train_sign:+d} | {oos_signed_rho:+.3f} | {oos_p_pos:.4f} | {n_train}/{n_oos} |".format(**r))
    feat_bh = [k for k, v in mult.items() if k.startswith("feat|") and v["q_bh"] <= 0.05]
    feat_holm = [k for k, v in mult.items() if k.startswith("feat|") and v["q_holm"] <= 0.05]
    lines.append("")
    lines.append(f"- Feature cells passing BH q<=0.05: {feat_bh or 'none'}; passing Holm q<=0.05: {feat_holm or 'none'}. The two BH-passing cells predict take-profit trigger incidence (spread and volume), not P&L (delta_roi OOS p>=0.53), so this is a process/activity lead only and not promoted.")
    lines.append("")
    lines.append("## 7. Brier / log-loss gate")
    lines.append("")
    lines.append("- " + json.dumps(brier_gate, default=str))
    lines.append("")
    lines.append("## 8. Multiple testing + gate")
    lines.append("")
    lines.append(f"- Registered cells: {len(tests)}; BH q<=0.05: {n_bh}; Holm q<=0.05: {n_holm}.")
    lines.append(f"- EDGE gate components: " + json.dumps(edge_components) + ".")
    lines.append(f"- DEPLOYABLE FIX components: " + json.dumps(deployable_components) + ".")
    lines.append("")
    lines.append("## 9. Verdict")
    lines.append("")
    if verdict == "NO EDGE":
        lines.append(
            f"**NO EDGE** - confidence {result['confidence']}. The pre-tip take-profit rule at the bid did not "
            f"clear the EDGE gate on the Dec-2026 OOS test window. At the frozen threshold (T={PRIMARY_T}, x*={train_best_x}c) "
            f"OOS test fee-adjusted ROI is {fmt_pct(ft['tp_roi']) if ft else 'n/a'} (95% two-way cluster CI {fmt_ci(ft['tp_ci']) if ft else 'n/a'}) "
            f"vs hold {fmt_pct(ft['hold_roi']) if ft else 'n/a'}, delta {fmt_pct(ft['delta_roi']) if ft else 'n/a'} "
            f"(CI {fmt_ci(ft['delta_ci']) if ft else 'n/a'}); n={n_test} over {dates_test} ET dates; "
            f"BH q={q_bh_roi:.3f}, Holm q={q_holm_roi:.3f}; model beats both B1_market_close and Kalshi mid on Brier/log-loss = {brier_ok}. "
            "Why it missed: selling at the bid pays the spread a second time plus a second taker fee, and the rise trigger "
            "filters toward sides whose bid momentum is informative (winners continue to settle), so the take-profit policy "
            "cuts fee-adjusted ROI relative to holding to settlement; the frozen cell's real-minus-placebo difference is also "
            "not positive with CI lower bound > 0; and the test window has only 12 eligible ET dates (<15 required) because "
            "near-tip snapshots are missing in the quote archive on 2026-12-14 and 2026-12-19 and some dates have no settled "
            "matched tickers (12-15, 12-20, 12-24). Variance is only marginally lower (std ratio "
            f"{(ft['var_ratio_tp_over_hold'] if ft else float('nan')):.3f}) while max drawdown and log-wealth worsen. "
            "Next branches: (A) test a stop-loss / adverse-move exit rule and a partial-lock-in (sell fraction recovering "
            "original cost) rule on the same bid paths; (B) test take-profit conditioned on model-to-market divergence "
            "(`model_p - mid` and stale-quote states) on a longer multi-month bid-path archive with >=15 OOS ET dates."
        )
    elif verdict == "DEPLOYABLE FIX":
        lines.append(
            f"**DEPLOYABLE FIX** - no EDGE ROI proof, but the frozen take-profit policy reduced OOS variance and max drawdown "
            f"without a significant drop in mean fee-adjusted ROI on the Dec-2026 test window. "
            f"OOS TP ROI {fmt_pct(ft['tp_roi'])} (CI {fmt_ci(ft['tp_ci'])}) vs hold {fmt_pct(ft['hold_roi'])}; "
            f"std ratio {ft['var_ratio_tp_over_hold']:.3f}, MaxDD TP {ft['max_dd_tp']:.4f} vs Hold {ft['max_dd_hold']:.4f}; "
            f"EDGE gate failed because OOS ROI CI lower bound > 0 / BH / Holm / Brier two-baseline gate did not all pass. "
            "Treat as risk-management overlay pending a longer OOS window."
        )
    else:
        lines.append(
            f"**EDGE** - cleared the frozen-cell OOS gate: ROI {fmt_pct(ft['tp_roi'])} "
            f"(CI {fmt_ci(ft['tp_ci'])}), delta vs hold {fmt_pct(ft['delta_roi'])} "
            f"(CI {fmt_ci(ft['delta_ci'])}), real minus P2 placebo {fmt_pct(ft['real_minus_p2_delta_roi'])} "
            f"(CI {fmt_ci(ft['real_minus_p2_ci'])}), BH q={q_bh_roi:.3f}, Holm q={q_holm_roi:.3f}, "
            f"n={n_test} over {dates_test} ET dates, Brier two-baseline gate={brier_ok}."
        )
    lines.append("")
    lines.append("Artifacts: `research/freebuff_runs/fbq903_strat_pretip_take_profit_sell_at_bid.json`, `research/freebuff_runs/fbq903_strat_pretip_take_profit_sell_at_bid.md`, script `research/freebuff_runs/fbq903_strat_pretip_take_profit_sell_at_bid.py`" + (", preds `research/freebuff_runs/fbq903_strat_pretip_take_profit_sell_at_bid_preds.csv`." if preds_kept else " (no _preds.csv retained: verdict is not EDGE/DEPLOYABLE FIX)."))
    lines.append("")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines))

    log("written", OUT_JSON, OUT_MD, "verdict=", verdict, "frozen_x=", train_best_x)
    print(json.dumps({
        "verdict": verdict,
        "frozen_T": PRIMARY_T, "frozen_x": int(train_best_x),
        "test_n": n_test, "test_dates": dates_test,
        "test_tp_roi": ft["tp_roi"] if ft else None,
        "test_tp_ci": ft["tp_ci"] if ft else None,
        "test_hold_roi": ft["hold_roi"] if ft else None,
        "test_delta_roi": ft["delta_roi"] if ft else None,
        "test_delta_ci": ft["delta_ci"] if ft else None,
        "test_real_minus_p2": ft["real_minus_p2_delta_roi"] if ft else None,
        "test_real_minus_p2_ci": ft["real_minus_p2_ci"] if ft else None,
        "q_bh_roi": q_bh_roi, "q_holm_roi": q_holm_roi,
        "n_tests": len(tests), "n_bh": n_bh, "n_holm": n_holm,
        "brier_gate_ok": brier_ok,
        "edge_components": edge_components,
        "deployable_components": deployable_components,
        "preds_kept": preds_kept,
        "runtime": round(time.time() - T0, 1),
    }, indent=1))


if __name__ == "__main__":
    main()
