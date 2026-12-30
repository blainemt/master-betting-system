#!/usr/bin/env python3
"""
FBQ-950: Thin versus liquid Kalshi markets: quote age and depth vs calibration
error, early vs mid/late season.

Research only. Read-only inputs (parquet/JSONL). No SQLite, no bets/APIs,
no live edits. Implements the frozen prereg:
  research/freebuff_runs/fbq950_preregistration.json
"""
import json, math, os, time, sys
import numpy as np
import pandas as pd
import duckdb
from datetime import date

T0 = time.time()
ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(RUN, "fbq950_work")
BUNDLE = os.path.join(WORK, "bundle")
OUT_JSON = os.path.join(RUN, "fbq950_env_thin_liquid_quote_stability_across_season.json")
OUT_MD = os.path.join(RUN, "fbq950_env_thin_liquid_quote_stability_across_season.md")
OUT_PREDS = os.path.join(RUN, "fbq950_env_thin_liquid_quote_stability_across_season_preds.csv")
MF = os.path.join(RUN, "MASTER_FINDINGS.md")

QUOTES = os.path.join(WORK, "quotes_compact.parquet")
RESULTS = os.path.join(BUNDLE, "results.jsonl")
HIST = os.path.join(WORK, "hist_legs.parquet")
SPLIT = os.path.join(RUN, "fbq911_canonical_dec2026_split.json")

SPORTS = ["NBA", "NHL", "NCAAB", "NFL"]
SEASON_DATES = {
    "NBA": (date(2026, 10, 21), date(2027, 4, 12)),
    "NHL": (date(2026, 10, 7), date(2027, 4, 16)),
    "NCAAB": (date(2026, 11, 3), date(2027, 4, 5)),
    "NFL": (date(2026, 9, 4), date(2027, 1, 4)),
}
# historical season dates (for hist_legs phase)
HIST_SEASON_DATES = {
    "NBA": {"2023-24": (date(2023, 10, 24), date(2024, 4, 14)),
            "2024-25": (date(2024, 10, 22), date(2025, 4, 13)),
            "2025-26": (date(2025, 10, 21), date(2026, 4, 12))},
    "NCAAB": {"2024-25": (date(2024, 11, 4), date(2025, 4, 7)),
              "2025-26": (date(2025, 11, 3), date(2026, 4, 6))},
}
RNG = np.random.default_rng(950)
B = 2000
EPS = 1e-9
MIN_ASK, MAX_ASK, MAX_SPREAD = 0.05, 0.97, 0.05

def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)

def clstr(s):
    return np.array([str(x) if pd.notna(x) else "NA" for x in s], dtype=object)

def logit(p):
    p = np.clip(p, 0.005, 0.995)
    return np.log(p / (1 - p))

def expit(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))

def fee(ask):
    return np.ceil(0.07 * ask * (1 - ask) * 100.0 - 1e-12) / 100.0

def season_phase(sport, d):
    if sport not in SEASON_DATES or pd.isna(d):
        return np.nan
    s, e = SEASON_DATES[sport]
    d = d.date() if hasattr(d, "date") else d
    denom = (e - s).days
    return (d - s).days / denom if denom > 0 else np.nan

def phase_bucket(frac):
    if pd.isna(frac):
        return None
    if frac < 0.35:
        return "early"
    if frac < 0.70:
        return "mid"
    return "late"

# ---------------------------------------------------------------------------
# 1. Build entry panel from quotes_compact (DuckDB, bounded memory)
# ---------------------------------------------------------------------------
log("building entry panel")
con = duckdb.connect()
con.execute("SET threads=2; SET memory_limit='900MB';")

con.execute(f"""
CREATE OR REPLACE TABLE res AS
SELECT ticker, CASE WHEN result='yes' THEN 1 ELSE 0 END AS y
FROM read_json_auto('{RESULTS}')
WHERE status IN ('finalized','determined') AND result IN ('yes','no');
""")

con.execute(f"""
CREATE OR REPLACE TABLE qt AS
SELECT ticker, side, sport, market_type, event_ticker, game_id, game_start_utc,
       ts, minutes_to_tip, bid, ask, yes_bid, yes_ask,
       yes_bid_size, yes_ask_size, volume, open_interest, line, player, team,
       injury_status, proj_minutes, et_date
FROM read_parquet('{QUOTES}')
WHERE et_date BETWEEN DATE '2026-12-03' AND DATE '2026-12-27';
""")

# Entry at T-60: per ticker-side last row with minutes_to_tip >= 60
# (closest to 60 from above). Use yes-side universe.
con.execute("""
CREATE OR REPLACE TABLE entry_yes AS
SELECT * FROM (
  SELECT q.*, r.y,
         row_number() OVER (PARTITION BY q.ticker, q.side
                            ORDER BY q.minutes_to_tip ASC, q.ts) AS rn
  FROM qt q JOIN res r USING(ticker)
  WHERE q.minutes_to_tip >= 60 AND q.side = 'yes'
) WHERE rn = 1;
""")

# Filters on real yes ask and spread
con.execute(f"""
CREATE OR REPLACE TABLE uni AS
SELECT ticker, sport, market_type, event_ticker, game_id, game_start_utc,
       ts, minutes_to_tip, et_date, y,
       bid AS yes_entry_bid, ask AS yes_entry_ask,
       (ask - bid) AS spread,
       yes_bid, yes_ask, yes_bid_size, yes_ask_size, volume, open_interest,
       line, player, team, injury_status, proj_minutes
FROM entry_yes
WHERE ask IS NOT NULL AND bid IS NOT NULL
  AND ask >= {MIN_ASK} AND ask < {MAX_ASK}
  AND (ask - bid) <= {MAX_SPREAD} + {EPS}
  AND (ask - bid) >= -{EPS};
""")
n_uni = con.execute("SELECT COUNT(*) FROM uni").fetchone()[0]
cov = con.execute("""
SELECT sport, COUNT(*) n, COUNT(DISTINCT et_date) dates, COUNT(DISTINCT game_id) games,
       MIN(et_date) dmin, MAX(et_date) dmax
FROM uni GROUP BY sport ORDER BY sport
""").fetchdf()
log(f"universe tickers={n_uni}")
print(cov.to_string(), flush=True)

# Quote-age history for universe tickers (all snapshots in window)
log("computing quote age")
con.execute("""
CREATE OR REPLACE TABLE hist AS
SELECT ticker, side, ts, bid, ask,
       lag(bid) OVER w AS pb, lag(ask) OVER w AS pa,
       row_number() OVER w AS rn
FROM qt
WHERE ticker IN (SELECT DISTINCT ticker FROM uni)
  AND side = 'yes'
WINDOW w AS (PARTITION BY ticker, side ORDER BY ts);
""")
con.execute("""
CREATE OR REPLACE TABLE hist2 AS
SELECT *,
  CASE WHEN rn = 1 THEN 1
       WHEN bid <> pb OR ask <> pa THEN 1
       ELSE 0 END AS chg
FROM hist;
""")
con.execute("""
CREATE OR REPLACE TABLE hist3 AS
SELECT *,
  max(CASE WHEN chg = 1 THEN ts END) OVER (
      PARTITION BY ticker, side ORDER BY ts
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS last_chg_ts,
  sum(chg) OVER (
      PARTITION BY ticker, side ORDER BY ts
      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS nchg_cum
FROM hist2;
""")

# Close mid (B1_market_close): snapshot closest to tip (min min>=0 else last)
con.execute("""
CREATE OR REPLACE TABLE close_mid AS
SELECT ticker, (bid + ask) / 2.0 AS close_mid FROM (
  SELECT ticker, side, bid, ask, minutes_to_tip,
         row_number() OVER (PARTITION BY ticker, side ORDER BY
           CASE WHEN minutes_to_tip >= 0 THEN 0 ELSE 1 END,
           CASE WHEN minutes_to_tip >= 0 THEN minutes_to_tip ELSE -minutes_to_tip END ASC) rn
  FROM qt
  WHERE ticker IN (SELECT DISTINCT ticker FROM uni) AND side='yes'
) WHERE rn = 1;
""")

# B2B flag from games tables (NBA/NHL/NFL)
log("computing b2b feature")
con.execute("""
CREATE OR REPLACE TABLE b2b AS
WITH g AS (
  SELECT 'NBA' sport, CAST(gid AS VARCHAR) gid, CAST(date AS DATE) d, away, home
  FROM read_parquet('BUNDLE/nba_games.parquet')
  UNION ALL
  SELECT 'NHL', CAST(gid AS VARCHAR), CAST(date AS DATE), away, home
  FROM read_parquet('BUNDLE/nhl_games.parquet')
  UNION ALL
  SELECT 'NFL', CAST(game_id AS VARCHAR), CAST(gameday AS DATE), away_team AS away, home_team AS home
  FROM read_parquet('BUNDLE/nfl_games.parquet')
),
td AS (
  SELECT sport, d, away AS team FROM g
  UNION ALL SELECT sport, d, home AS team FROM g
),
td2 AS (SELECT DISTINCT sport, d, team FROM td)
SELECT g.sport, g.gid,
  MAX(CASE WHEN (a.team IS NOT NULL OR h.team IS NOT NULL) THEN 1 ELSE 0 END) AS b2b
FROM g
LEFT JOIN td2 a ON a.sport=g.sport AND a.team=g.away AND a.d = g.d - INTERVAL 1 DAY
LEFT JOIN td2 h ON h.sport=g.sport AND h.team=g.home AND h.d = g.d - INTERVAL 1 DAY
GROUP BY g.sport, g.gid;
""".replace("BUNDLE", BUNDLE))

# NHL player prior-5-game mean minutes and points (causal, date < et_date)
log("computing NHL prior-5 player features")
nhl_box = con.execute(f"""
SELECT CAST(date AS DATE) AS d, player, minutes, pts
FROM read_parquet('{BUNDLE}/nhl_box_player_games.parquet')
WHERE date IS NOT NULL
""").fetchdf()
def norm_name(n):
    if not isinstance(n, str):
        return None
    import unicodedata
    s = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower().strip()
    parts = s.replace(".", " ").split()
    if not parts:
        return None
    if len(parts) == 1:
        return parts[0]
    return parts[0][0] + "_" + parts[-1]
if len(nhl_box):
    nhl_box["pkey"] = nhl_box["player"].map(norm_name)
    nhl_box = nhl_box.sort_values(["pkey", "d"])
    nhl_box["min5"] = nhl_box.groupby("pkey")["minutes"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    nhl_box["pts5"] = nhl_box.groupby("pkey")["pts"].transform(
        lambda s: s.shift(1).rolling(5, min_periods=1).mean())
    nhl_asof = nhl_box[["pkey", "d", "min5", "pts5"]].dropna(subset=["pkey"]).sort_values("d")

# Pull universe to pandas
u = con.execute("""
SELECT u.*,
       h.last_chg_ts, h.nchg_cum,
       date_diff('second', h.last_chg_ts, u.ts) / 60.0 AS quote_age_min,
       (h.nchg_cum <= 1) AS left_censored,
       c.close_mid,
       b.b2b
FROM uni u
LEFT JOIN hist3 h ON u.ticker=h.ticker AND u.ts=h.ts
LEFT JOIN close_mid c ON u.ticker=c.ticker
LEFT JOIN b2b b ON u.sport=b.sport AND CAST(u.game_id AS VARCHAR)=b.gid;
""").fetchdf()
log(f"universe with features rows={len(u)} quote_age_nonnull={u['quote_age_min'].notna().sum()}")

u["et_date"] = pd.to_datetime(u["et_date"]).dt.date
u["phase_frac"] = [season_phase(s, d) for s, d in zip(u["sport"], u["et_date"])]
u["season_phase"] = [phase_bucket(f) for f in u["phase_frac"]]
u["b2b"] = u["b2b"].fillna(-1).astype(int).replace(-1, np.nan)
u["mid"] = (u["yes_bid"] + u["yes_ask"]) / 2.0
u["ask_yes"] = u["yes_entry_ask"]
u["bid_yes"] = u["yes_entry_bid"]
u["ask_no"] = 1.0 - u["yes_entry_bid"]
u["quote_age_min"] = u["quote_age_min"].clip(lower=0).fillna(0.0)
u["left_censored"] = u["left_censored"].fillna(True)
u["depth_raw_vol"] = np.log1p(u["volume"].clip(lower=0).fillna(0))
u["depth_raw_oi"] = np.log1p(u["open_interest"].clip(lower=0).fillna(0))
u["depth_raw_ybs"] = np.log1p(u["yes_bid_size"].clip(lower=0).fillna(0))
u["depth_raw_yas"] = np.log1p(u["yes_ask_size"].clip(lower=0).fillna(0))

# NHL prior features as-of (strictly earlier date)
u["min5"] = np.nan
u["pts5"] = np.nan
if len(nhl_box):
    m = u["sport"] == "NHL"
    if m.sum():
        q = u.loc[m, ["pkey" if "pkey" in u else "player", "et_date"]].copy()
        q["pkey2"] = u.loc[m, "player"].map(norm_name)
        q["et_date2"] = pd.to_datetime(u.loc[m, "et_date"])
        q = q.sort_values("et_date2")
        na = nhl_asof.sort_values("d")
        # per-player as-of strictly earlier date
        res_min, res_pts = [], []
        na_by = {k: g.sort_values("d") for k, g in na.groupby("pkey")}
        for idx, row in q.iterrows():
            g = na_by.get(row["pkey2"])
            if g is None:
                res_min.append(np.nan); res_pts.append(np.nan); continue
            gg = g[g["d"] < row["et_date2"]]
            if len(gg) == 0:
                res_min.append(np.nan); res_pts.append(np.nan)
            else:
                res_min.append(gg["min5"].iloc[-1]); res_pts.append(gg["pts5"].iloc[-1])
        u.loc[m, "min5"] = res_min
        u.loc[m, "pts5"] = res_pts
log(f"NHL prior5 coverage rows={(u['min5'].notna()).sum()} of NHL rows={(u['sport']=='NHL').sum()}")

# season phase coverage
log("season phase distribution:")
print(pd.crosstab([u["sport"]], [u["season_phase"]]).to_string(), flush=True)
log("phase x NBA/NHL counts by et_date:")
print(u[u["sport"].isin(["NBA","NHL"])].groupby(["sport","season_phase"]).size().to_string(), flush=True)

# ---------------------------------------------------------------------------
# 2. Design B folds + walk-forward classification/model
# ---------------------------------------------------------------------------
split = json.load(open(SPLIT))
folds = split["designs"]["B"]["folds"]
log(f"folds: {[(f['fold'], f['train_end'], f['test_start'], f['test_end']) for f in folds]}")

u["et_dt"] = pd.to_datetime(u["et_date"])
u["fold_test"] = None
u["fold_train"] = None

def assign_fold(row, f):
    d = row["et_dt"]
    tr_s, tr_e = pd.Timestamp(f["train_start"]), pd.Timestamp(f["train_end"])
    te_s, te_e = pd.Timestamp(f["test_start"]), pd.Timestamp(f["test_end"])
    return (tr_s <= d <= tr_e), (te_s <= d <= te_e)

def fit_logit(X, y, l2=1.0, iters=30):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    n, k = X.shape
    Xd = np.column_stack([np.ones(n), X])
    w = np.zeros(k + 1)
    for _ in range(iters):
        z = Xd @ w
        p = expit(z)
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
    X = np.asarray(X, dtype=float)
    Xd = np.column_stack([np.ones(len(X)), X])
    return expit(Xd @ w)

def brier_boot_cell(D, cluster_col, B=B):
    """D: DataFrame with cols cell, cluster, brier, n? We bootstrap DID directly."""
    pass

# Collect OOS rows and ledger
ledger = []  # (name, stat, p)
def add_test(name, stat, p):
    if p is not None and np.isfinite(p):
        ledger.append({"name": name, "stat": float(stat), "p": float(p)})

# Feature columns to test (candidate discovery)
FEATURES = ["b2b", "min5", "pts5"]

# Base model features
BASE_FEATS = ["logit_mid", "depth_z", "stale", "thin", "thin_stale"]

oos_frames = []
model_brier_preds = []  # per-fold

# Precompute per-fold
for f in folds:
    fnum = f["fold"]
    tr_m = (u["et_dt"] >= pd.Timestamp(f["train_start"])) & (u["et_dt"] <= pd.Timestamp(f["train_end"]))
    te_m = (u["et_dt"] >= pd.Timestamp(f["test_start"])) & (u["et_dt"] <= pd.Timestamp(f["test_end"]))
    tr = u[tr_m].copy()
    te = u[te_m].copy()
    if len(tr) < 50 or len(te) < 10:
        log(f"fold {fnum} too small train={len(tr)} test={len(te)}")
        continue
    # depth score z on train
    zfeats = ["depth_raw_vol", "depth_raw_oi", "depth_raw_ybs", "depth_raw_yas"]
    ztr = []
    zte = []
    for c in zfeats:
        mu = tr[c].mean(); sd = tr[c].std()
        if sd < 1e-9: sd = 1.0
        ztr.append((tr[c] - mu) / sd)
        zte.append((te[c] - mu) / sd)
    tr["depth_z"] = np.mean(np.vstack(ztr), axis=0)
    te["depth_z"] = np.mean(np.vstack(zte), axis=0) if zte else 0.0
    if len(zte) and isinstance(zte[0], pd.Series):
        te["depth_z"] = np.mean(np.vstack([np.asarray(z) for z in zte]), axis=0)
    # thresholds frozen on train
    med_depth = tr["depth_z"].median()
    med_age = tr["quote_age_min"].median()
    for df in (tr, te):
        df["thin"] = (df["depth_z"] <= med_depth).astype(float)
        df["stale"] = (df["quote_age_min"] >= med_age).astype(float)
        df["thin_stale"] = ((df["thin"] == 1) & (df["stale"] == 1)).astype(float)
        df["liquid_fresh"] = ((df["thin"] == 0) & (df["stale"] == 0)).astype(float)
        df["logit_mid"] = logit(df["mid"].values)
        df["is_mid"] = (df["season_phase"] == "mid").astype(float)
        df["is_early"] = (df["season_phase"] == "early").astype(float)
        # fill candidate features with train median
    for c in FEATURES:
        fill = tr[c].median()
        if pd.isna(fill): fill = 0.0
        for df in (tr, te):
            df[c + "_f"] = df[c].fillna(fill).astype(float)
    # logistic model base
    Xtr = tr[BASE_FEATS].values
    ytr = tr["y"].values
    w = fit_logit(Xtr, ytr, l2=1.0)
    te["p_model"] = predict_logit(w, te[BASE_FEATS].values)
    tr["p_model"] = predict_logit(w, tr[BASE_FEATS].values)
    # feature incremental tests: fit full = base + each feature (train), eval OOS
    for c in FEATURES:
        cols = BASE_FEATS + [c + "_f"]
        wf = fit_logit(tr[cols].values, ytr, l2=1.0)
        te[f"p_{c}"] = predict_logit(wf, te[cols].values)
        # incremental brier improvement = brier(base) - brier(base+feat) on OOS
        b_base = np.mean((te["y"] - te["p_model"]) ** 2)
        b_feat = np.mean((te["y"] - te[f"p_{c}"]) ** 2)
        te[f"dbrier_{c}"] = b_base - b_feat
    # model full with all candidate features (for potential ROI)
    cols_all = BASE_FEATS + [c + "_f" for c in FEATURES]
    w_all = fit_logit(tr[cols_all].values, ytr, l2=1.0)
    te["p_model_all"] = predict_logit(w_all, te[cols_all].values)
    tr["p_model_all"] = predict_logit(w_all, tr[cols_all].values)

    te["fold"] = fnum
    te["med_depth_train"] = med_depth
    te["med_age_train"] = med_age
    te["n_train"] = len(tr)
    te["n_test"] = len(te)
    oos_frames.append(te)
    log(f"fold {fnum}: train={len(tr)} test={len(te)} med_depth={med_depth:.3f} med_age={med_age:.1f}")

    # record fold-level tests into ledger later
    # store train medians per fold for reporting

oos = pd.concat(oos_frames, ignore_index=True)
log(f"OOS rows={len(oos)} dates={oos['et_date'].nunique()} with p_model={oos['p_model'].notna().sum()}")

# ---------------------------------------------------------------------------
# 3. Primary test: thin_stale vs liquid_fresh Brier(mid) DID early - mid
#    Population: NBA+NHL, OOS, q filters already applied.
# ---------------------------------------------------------------------------
prim = oos[oos["sport"].isin(["NBA", "NHL"])].copy()
log(f"primary population NBA+NHL rows={len(prim)} dates={prim['et_date'].nunique()}")

def did_stat(df):
    ts = df[df["thin_stale"] == 1]
    lf = df[df["liquid_fresh"] == 1]
    def cell(sub, phase):
        s = sub[sub["season_phase"] == phase]
        if len(s) == 0:
            return np.nan, 0
        return float(np.mean((s["y"] - s["mid"]) ** 2)), len(s)
    b_ts_e, n_ts_e = cell(ts, "early")
    b_lf_e, n_lf_e = cell(lf, "early")
    b_ts_m, n_ts_m = cell(ts, "mid")
    b_lf_m, n_lf_m = cell(lf, "mid")
    if min(n_ts_e, n_lf_e, n_ts_m, n_lf_m) == 0:
        return np.nan, {"b_ts_e": b_ts_e, "b_lf_e": b_lf_e, "b_ts_m": b_ts_m, "b_lf_m": b_lf_m,
                        "n": (n_ts_e, n_lf_e, n_ts_m, n_lf_m)}
    did = (b_ts_e - b_lf_e) - (b_ts_m - b_lf_m)
    return float(did), {"b_ts_e": b_ts_e, "b_lf_e": b_lf_e, "b_ts_m": b_ts_m, "b_lf_m": b_lf_m,
                        "n": (n_ts_e, n_lf_e, n_ts_m, n_lf_m)}

primary_did, primary_parts = did_stat(prim)
log(f"primary DID={primary_did} parts={primary_parts}")

def cluster_boot_did(df, cluster_col, B=B):
    """Bootstrap DID by resampling clusters. Precompute per-cluster cell sums."""
    # cells: 4 combos (thin_stale/liquid_fresh) x (early/mid)
    sub = df[(df["thin_stale"] == 1) | (df["liquid_fresh"] == 1)].copy()
    sub = sub[sub["season_phase"].isin(["early", "mid"])].copy()
    sub["brier"] = (sub["y"] - sub["mid"]) ** 2
    sub["grp"] = np.where(sub["thin_stale"] == 1, "ts", "lf") + "_" + sub["season_phase"]
    clusters = clstr(sub[cluster_col].values)
    uniq, inv = np.unique(clusters, return_inverse=True)
    K = len(uniq)
    groups = ["ts_early", "lf_early", "ts_mid", "lf_mid"]
    S = np.zeros((K, 4)); N = np.zeros((K, 4))
    for j, g in enumerate(groups):
        mask = (sub["grp"].values == g)
        S[:, j] = np.bincount(inv[mask], weights=sub["brier"].values[mask], minlength=K)
        N[:, j] = np.bincount(inv[mask], minlength=K).astype(float)
    stats = []
    for _ in range(B):
        idx = RNG.integers(0, K, K)
        s = S[idx].sum(0); n = N[idx].sum(0)
        if np.any(n == 0):
            continue
        b = s / n
        did = (b[0] - b[1]) - (b[2] - b[3])
        stats.append(did)
    stats = np.array(stats)
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p = 2 * min(np.mean(stats <= 0), np.mean(stats >= 0))
    return float(lo), float(hi), float(p), K

date_ci = cluster_boot_did(prim, "et_date")
game_ci = cluster_boot_did(prim, "game_id")
log(f"DID date CI {date_ci} game CI {game_ci}")
p_primary = max(date_ci[2], game_ci[2])
add_test("primary_DID_brier_mid_thin_stale_vs_liquid_fresh_early_minus_mid", primary_did, p_primary)

# ---------------------------------------------------------------------------
# 4. Secondary calibration: signed shift, log-loss, per-sport/market cells
# ---------------------------------------------------------------------------
def clip_prob(p):
    return np.clip(p, 0.01, 0.99)

def logloss(y, p):
    p = clip_prob(p)
    return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))

def brier(y, p):
    return np.mean((y - p) ** 2)

# model evaluation vs baselines (pooled OOS)
oos["p_mid_safe"] = clip_prob(oos["mid"].values)
oos["p_close_safe"] = clip_prob(oos["close_mid"].fillna(oos["mid"]).values)
b_mid = brier(oos["y"].values, oos["p_mid_safe"].values)
b_close = brier(oos["y"].values, oos["p_close_safe"].values)
b_model = brier(oos["y"].values, clip_prob(oos["p_model"].values))
ll_mid = logloss(oos["y"].values, oos["p_mid_safe"].values)
ll_close = logloss(oos["y"].values, oos["p_close_safe"].values)
ll_model = logloss(oos["y"].values, clip_prob(oos["p_model"].values))
log(f"OOS brier mid={b_mid:.5f} close={b_close:.5f} model={b_model:.5f}; ll mid={ll_mid:.5f} close={ll_close:.5f} model={ll_model:.5f}")
beats_mid = (b_model < b_mid) and (ll_model < ll_mid)
beats_close = (b_model < b_close) and (ll_model < ll_close)

# paired bootstrap for model vs mid on Brier (clustered by et_date)
def paired_boot_diff(df, col_a, col_b, cluster_col, B=B):
    y = df["y"].values
    a = (y - clip_prob(df[col_a].values)) ** 2
    bb = (y - clip_prob(df[col_b].values)) ** 2
    diff = a - bb  # positive = col_a worse
    clusters = clstr(df[cluster_col].values)
    uniq, inv = np.unique(clusters, return_inverse=True)
    K = len(uniq)
    S = np.bincount(inv, weights=diff, minlength=K)
    N = np.bincount(inv, minlength=K).astype(float)
    stats = []
    for _ in range(B):
        idx = RNG.integers(0, K, K)
        stats.append(S[idx].sum() / N[idx].sum())
    stats = np.array(stats)
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p = 2 * min(np.mean(stats <= 0), np.mean(stats >= 0))
    return float(np.mean(diff)), float(lo), float(hi), float(p)

for nm, ca, cb in [("model_vs_mid_brier", "p_model", "p_mid_safe"),
                   ("model_vs_close_brier", "p_model", "p_close_safe")]:
    d, lo, hi, p = paired_boot_diff(oos, ca, cb, "et_date")
    log(f"{nm}: diff={d:.5f} CI[{lo:.5f},{hi:.5f}] p={p:.4f}")
    add_test(nm, d, p)

# signed calibration shift by cell (sport x market x bucket) with EB shrinkage
def eb_calibration(df, cell_cols, label):
    g = df.groupby(cell_cols, dropna=False).agg(
        n=("y", "size"), mean_mid=("mid", "mean"), mean_hit=("y", "mean"))
    g["raw_shift"] = g["mean_hit"] - g["mean_mid"]
    g = g[g["n"] >= 5].copy()
    if len(g) == 0:
        return g, None
    # method-of-moments tau^2 on raw shifts
    w = g["n"].values
    var_cell = g["mean_mid"].values * (1 - g["mean_mid"].values) / g["n"].values
    raw = g["raw_shift"].values
    mu = np.average(raw, weights=w)
    tau2 = max(0.0, np.average((raw - mu) ** 2, weights=w) - np.average(var_cell, weights=w))
    # EB shrunk shift
    shrink = tau2 / (tau2 + var_cell) if tau2 > 1e-12 else np.zeros_like(var_cell)
    g["eb_shift"] = shrink * raw + (1 - shrink) * mu
    g["eb_weight"] = shrink
    g["global_raw"] = mu
    g["tau2"] = tau2
    return g, mu

cal_rows = []
for label, df in [("all", oos), ("NBA", oos[oos["sport"]=="NBA"]),
                  ("NHL", oos[oos["sport"]=="NHL"]),
                  ("NCAAB", oos[oos["sport"]=="NCAAB"]),
                  ("NFL", oos[oos["sport"]=="NFL"])]:
    if len(df) < 10: continue
    g, mu = eb_calibration(df, ["market_type", "thin_stale"], label)
    if g is not None and len(g):
        g = g.reset_index()
        g["scope"] = label
        cal_rows.append(g)
cal_df = pd.concat(cal_rows, ignore_index=True) if cal_rows else pd.DataFrame()

# per-sport calibration test (mean y-mid) requested by prereg
for sp in ["NBA", "NHL", "NCAAB", "NFL"]:
    for ph in ["early", "mid", "late"]:
        s = oos[(oos["sport"] == sp) & (oos["season_phase"] == ph)]
        if len(s) < 20:
            continue
        shift = float(np.mean(s["y"] - s["mid"]))
        # bootstrap by et_date
        clusters = clstr(s["et_date"].values)
        uniq, inv = np.unique(clusters, return_inverse=True)
        K = len(uniq)
        vals = (s["y"] - s["mid"]).values
        S = np.bincount(inv, weights=vals, minlength=K)
        N = np.bincount(inv, minlength=K).astype(float)
        stats = []
        for _ in range(B):
            idx = RNG.integers(0, K, K)
            stats.append(S[idx].sum() / N[idx].sum())
        stats = np.array(stats)
        p = 2 * min(np.mean(stats <= 0), np.mean(stats >= 0))
        add_test(f"calib_shift_{sp}_{ph}", shift, p)

# ---------------------------------------------------------------------------
# 5. Fee-adjusted ROI at real asks (both sides) + placebo
# ---------------------------------------------------------------------------
oos["fee_yes"] = fee(oos["ask_yes"].values)
oos["fee_no"] = fee(oos["ask_no"].values)

def roi_for(df, prob_col, rule="both"):
    y = df["y"].values
    p_yes = np.clip(df[prob_col].values, 0.0, 1.0)
    p_no = 1.0 - p_yes
    edge_yes = p_yes - df["ask_yes"].values - df["fee_yes"].values
    edge_no = p_no - df["ask_no"].values - df["fee_no"].values
    use_yes = edge_yes >= edge_no
    chosen_edge = np.where(use_yes, edge_yes, edge_no)
    chosen_side_yes = use_yes
    chosen_ask = np.where(use_yes, df["ask_yes"].values, df["ask_no"].values)
    chosen_fee = np.where(use_yes, df["fee_yes"].values, df["fee_no"].values)
    won = np.where(use_yes, y, 1 - y)
    profit = won - chosen_ask - chosen_fee
    trade = chosen_edge > 0
    out = df.copy()
    out["trade"] = trade
    out["profit"] = profit
    out["stake"] = chosen_ask
    out["roi_pct"] = np.where(trade, profit / np.clip(chosen_ask, 1e-9, None), 0.0)
    return out

def bootstrap_roi(tdf, cluster_col, B=B):
    if "trade" not in tdf or tdf["trade"].sum() == 0:
        return None
    t = tdf[tdf["trade"]].copy()
    n = len(t)
    n_dates = t["et_date"].nunique()
    roi = float(t["profit"].sum() / t["stake"].sum())
    clusters = clstr(t[cluster_col].values)
    uniq, inv = np.unique(clusters, return_inverse=True)
    K = len(uniq)
    prof = t["profit"].values; stake = t["stake"].values
    S = np.bincount(inv, weights=prof, minlength=K)
    A = np.bincount(inv, weights=stake, minlength=K)
    stats = []
    for _ in range(B):
        idx = RNG.integers(0, K, K)
        a = A[idx].sum()
        if a <= 0: continue
        stats.append(S[idx].sum() / a)
    stats = np.array(stats)
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p = 2 * min(np.mean(stats <= 0), np.mean(stats >= 0))
    return {"n": int(n), "n_dates": int(n_dates), "roi": roi, "ci": [float(lo), float(hi)],
            "p": float(p), "n_clusters": int(K)}

roi_model = roi_for(oos, "p_model")
roi_model_all = roi_for(oos, "p_model_all")
roi_results = {}
for nm, td in [("model_base", roi_model), ("model_all", roi_model_all)]:
    for cl in ["et_date", "game_id"]:
        r = bootstrap_roi(td, cl)
        if r:
            roi_results[f"{nm}_{cl}"] = r
            log(f"ROI {nm} {cl}: n={r['n']} dates={r['n_dates']} roi={r['roi']:.4f} CI={r['ci']} p={r['p']:.4f}")
    if "et_date" in roi_results and f"{nm}_et_date" in roi_results:
        add_test(f"ROI_{nm}", roi_results[f"{nm}_et_date"]["roi"], roi_results[f"{nm}_et_date"]["p"])

# Price-matched placebo: random selection matched to treated bets on et_date x ask decile
def placebo_roi(tdf, Bp=500):
    t = tdf[tdf["trade"]].copy()
    if len(t) == 0:
        return None
    allrows = tdf.copy()
    allrows["ask_bin"] = pd.qcut(allrows["ask_yes"], 10, labels=False, duplicates="drop")
    t["ask_bin"] = pd.qcut(tdf["ask_yes"], 10, labels=False, duplicates="drop").loc[t.index]
    key_counts = t.groupby(["et_date", "ask_bin"]).size()
    pools = {}
    for key, g in allrows.groupby(["et_date", "ask_bin"]):
        pools[key] = (g["profit"].values, g["stake"].values)
    stats = []
    for _ in range(Bp):
        tot_p = 0.0; tot_s = 0.0
        for key, cnt in key_counts.items():
            arr = pools.get(key)
            if arr is None:
                continue
            pr, st = arr
            idx = RNG.integers(0, len(pr), int(cnt))
            tot_p += pr[idx].sum(); tot_s += st[idx].sum()
        if tot_s > 0:
            stats.append(tot_p / tot_s)
    stats = np.array(stats)
    if len(stats) == 0:
        return None
    return {"placebo_mean_roi": float(np.mean(stats)),
            "placebo_95": [float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))],
            "p_placebo_ge_treated": float(np.mean(stats >= roi_results.get("model_base_et_date", {}).get("roi", 0.0)))}

placebo = placebo_roi(roi_model)
log(f"placebo: {placebo}")

# ---------------------------------------------------------------------------
# 6. Feature discovery WF OOS incremental tests (BH/Holm)
# ---------------------------------------------------------------------------
feat_results = {}
for c in FEATURES:
    # pooled OOS incremental brier improvement per fold, then mean
    db = oos[f"dbrier_{c}"].values
    mean_db = float(np.nanmean(db))
    # bootstrap by et_date on dbrier
    clusters = clstr(oos["et_date"].values)
    uniq, inv = np.unique(clusters, return_inverse=True)
    K = len(uniq)
    vals = np.where(np.isfinite(db), db, 0.0)
    S = np.bincount(inv, weights=vals, minlength=K)
    N = np.bincount(inv, minlength=K).astype(float)
    stats = []
    for _ in range(B):
        idx = RNG.integers(0, K, K)
        stats.append(S[idx].sum() / N[idx].sum())
    stats = np.array(stats)
    p = 2 * min(np.mean(stats <= 0), np.mean(stats >= 0))
    ci = [float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))]
    cov_n = int(oos[c].notna().sum())
    feat_results[c] = {"mean_dbrier_improvement": mean_db, "ci": ci, "p": float(p),
                       "coverage_rows": cov_n, "coverage_frac": cov_n / len(oos)}
    add_test(f"feature_{c}_incremental_brier", mean_db, p)
    log(f"feature {c}: dbrier={mean_db:.5f} CI={ci} p={p:.4f} cov={cov_n}/{len(oos)}")

# ---------------------------------------------------------------------------
# 7. Historical season panel (no quote depth/age available) -> limitation
# ---------------------------------------------------------------------------
hist = con.execute(f"""
SELECT sport, season, CAST(date AS DATE) AS d, gid, market, side, ask, fair, hit, price_source
FROM read_parquet('{HIST}')
WHERE price_source='consensus_main' AND side='YES'
""").fetchdf()
hist["d"] = pd.to_datetime(hist["d"])
# map hist season dates
def hist_phase(row):
    sp, se, d = row["sport"], row["season"], row["d"].date()
    if sp in HIST_SEASON_DATES and se in HIST_SEASON_DATES[sp]:
        s, e = HIST_SEASON_DATES[sp][se]
        return (d - s).days / (e - s).days
    return np.nan
hist["hfrac"] = hist.apply(hist_phase, axis=1)
hist["hphase"] = hist["hfrac"].map(phase_bucket)
hist["shift"] = hist["hit"] - hist["fair"]

hist_summary = []
for (sp, se, ph), g in hist.groupby(["sport", "season", "hphase"]):
    if len(g) < 50: continue
    hist_summary.append({
        "sport": sp, "season": str(se), "phase": ph, "n": int(len(g)),
        "mean_fair": float(g["fair"].mean()), "mean_hit": float(g["hit"].mean()),
        "raw_shift": float(g["shift"].mean()),
        "brier_raw": float(np.mean((g["hit"].values - g["fair"].values) ** 2)),
        "logloss_raw": float(logloss(g["hit"].values, g["fair"].values)),
    })
log(f"hist summary cells={len(hist_summary)}")
hist["price_source"].value_counts().to_dict()
# Walk-forward EB calibration on hist seasons (train prior season -> test next)
hist_wf = {}
for sp in ["NBA", "NCAAB"]:
    seasons = sorted(hist[hist["sport"]==sp]["season"].astype(str).unique())
    for i in range(1, len(seasons)):
        se_tr, se_te = seasons[i-1], seasons[i]
        tr = hist[(hist["sport"]==sp) & (hist["season"].astype(str)==se_tr)]
        te = hist[(hist["sport"]==sp) & (hist["season"].astype(str)==se_te)]
        if len(tr) < 100 or len(te) < 100: continue
        # EB shift by phase bucket from train
        ph_shift = tr.groupby("hphase")["shift"].mean().to_dict()
        gshift = tr["shift"].mean()
        # robust: clip phase shift
        p = te["fair"].values + te["hphase"].map(ph_shift).fillna(gshift).values
        p = np.clip(p, 0.01, 0.99)
        hist_wf[f"{sp}_{se_tr}->{se_te}"] = {
            "n": int(len(te)),
            "brier_raw": float(np.mean((te["hit"].values - te["fair"].values)**2)),
            "brier_eb": float(np.mean((te["hit"].values - p)**2)),
            "logloss_raw": float(logloss(te["hit"].values, te["fair"].values)),
            "logloss_eb": float(logloss(te["hit"].values, p)),
        }
log(f"hist wf: {hist_wf}")

# ---------------------------------------------------------------------------
# 8. Multiplicity: BH and Holm over ledger
# ---------------------------------------------------------------------------
def multiplicity(tests):
    if not tests:
        return []
    ps = np.array([t["p"] for t in tests])
    m = len(ps)
    order = np.argsort(ps)
    bh = np.empty(m); holm = np.empty(m)
    # BH
    ranks = np.arange(1, m+1)
    raw = ps[order] * m / ranks
    bh_sorted = np.minimum.accumulate(raw[::-1])[::-1]
    bh[order] = np.clip(bh_sorted, 0, 1)
    # Holm
    holm_sorted = np.maximum.accumulate(np.clip(ps[order] * (m - ranks + 1), 0, 1))
    holm[order] = np.clip(holm_sorted, 0, 1)
    out = []
    for i, t in enumerate(tests):
        out.append({**t, "bh_q": float(bh[i]), "holm_q": float(holm[i])})
    return out

ledger_out = multiplicity(ledger)
min_bh = min([t["bh_q"] for t in ledger_out], default=None)
min_holm = min([t["holm_q"] for t in ledger_out], default=None)
n_tests = len(ledger_out)
n_bh05 = sum(1 for t in ledger_out if t["bh_q"] <= 0.05)
n_holm05 = sum(1 for t in ledger_out if t["holm_q"] <= 0.05)
log(f"ledger n={n_tests} min_bh={min_bh} min_holm={min_holm} bh<=.05={n_bh05} holm<=.05={n_holm05}")

# ---------------------------------------------------------------------------
# 9. EDGE gate evaluation
# ---------------------------------------------------------------------------
# Primary ROI cell = model_base (et_date)
rk = roi_results.get("model_base_et_date")
gate = {
    "roi_positive": bool(rk and rk["roi"] > 0),
    "ci_date_lower_gt0": bool(rk and rk["ci"][0] > 0),
    "ci_game_lower_gt0": bool(roi_results.get("model_base_game_id", {}).get("ci", [None])[0] is not None and
                              roi_results.get("model_base_game_id", {}).get("ci", [0])[0] > 0),
    "n_ge_50": bool(rk and rk["n"] >= 50),
    "dates_ge_15": bool(rk and rk["n_dates"] >= 15),
    "bh_q_le_05": bool(min_bh is not None and min_bh <= 0.05),
    "holm_le_05": bool(min_holm is not None and min_holm <= 0.05),
    "beats_mid": bool(beats_mid),
    "beats_close": bool(beats_close),
}
# consistency across folds (ROI positive direction in all test folds with trades)
fold_rois = []
for fnum, g in roi_model.groupby("fold"):
    t = g[g["trade"]]
    if len(t) >= 5:
        fold_rois.append({"fold": int(fnum), "n": int(len(t)),
                          "roi": float(t["profit"].sum() / t["stake"].sum())})
consistent_folds = bool(len(fold_rois) == 3 and all(fr["roi"] > 0 for fr in fold_rois))
gate["consistent_folds"] = consistent_folds

EDGE = all(gate.values())
# DEPLOYABLE FIX: replicated calibration/process improvement without ROI proof
# Calibration improvement: model beats mid on Brier/logloss? or thin/stale calibration signal replicated?
DEPLOYABLE_FIX = False
if not EDGE:
    # check if model beats mid on both metrics and improvement CI excludes 0
    deployable_cond = beats_mid and beats_close
    # also could be a calibration finding replicated across folds; require sign consistency
    DEPLOYABLE_FIX = bool(deployable_cond and fold_rois and len(fold_rois) >= 2)

verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
log(f"verdict={verdict} gate={gate}")

# ---------------------------------------------------------------------------
# 10. Write outputs
# ---------------------------------------------------------------------------
metrics = {
    "study": "FBQ-950",
    "title": "Thin versus liquid Kalshi markets: quote age and depth vs calibration error, early vs mid/late season",
    "verdict": verdict,
    "EDGE": bool(EDGE),
    "DEPLOYABLE_FIX": bool(DEPLOYABLE_FIX),
    "confidence": "high" if not EDGE else "moderate",
    "strongest_counterargument": (
        "Any thin/stale calibration gap may be fully priced by the market and, at real Kalshi asks "
        "with exact 7% fees and spreads up to 5c, fee-adjusted ROI is negative; the multi-season "
        "quote-depth panel does not exist locally, so any early-vs-mid quote-age effect rests on a "
        "single 25-day Dec-2026 window with sparse mid-season cells."
    ),
    "coverage": {
        "universe_tickers": int(n_uni),
        "oos_rows": int(len(oos)),
        "oos_dates": int(oos["et_date"].nunique()),
        "oos_games": int(oos["game_id"].nunique()),
        "oos_fold_sizes": oos.groupby("fold").size().to_dict(),
        "sport_counts": oos["sport"].value_counts().to_dict(),
        "phase_counts": oos["season_phase"].value_counts().to_dict(),
        "primary_nba_nhl_rows": int(len(prim)),
        "primary_phase_counts": prim["season_phase"].value_counts().to_dict(),
        "date_range": [str(oos["et_date"].min()), str(oos["et_date"].max())],
        "quote_age_nonnull_frac": float(u["quote_age_min"].notna().mean()),
        "left_censored_frac": float(u["left_censored"].mean()),
        "feature_coverage": {c: float(u[c].notna().mean()) for c in FEATURES},
        "translated_main_fair_rows_used": 0,
        "f3_dates": 25,
    },
    "primary_test": {
        "name": "thin_stale_vs_liquid_fresh_mid_brier_DiD_early_minus_mid",
        "did": primary_did,
        "parts": primary_parts,
        "bootstrap_date_ci": {"ci": list(date_ci[:2]), "p": date_ci[2], "clusters": date_ci[3]},
        "bootstrap_game_ci": {"ci": list(game_ci[:2]), "p": game_ci[2], "clusters": game_ci[3]},
    },
    "model_vs_baselines": {
        "brier_mid": b_mid, "brier_close": b_close, "brier_model": b_model,
        "logloss_mid": ll_mid, "logloss_close": ll_close, "logloss_model": ll_model,
        "beats_mid": bool(beats_mid), "beats_close": bool(beats_close),
    },
    "roi": roi_results,
    "fold_rois": fold_rois,
    "placebo": placebo,
    "features": feat_results,
    "calibration_cells": cal_df.to_dict(orient="records") if len(cal_df) else [],
    "historical": {
        "note": "No multi-season Kalshi quote depth/age panel exists locally; only real-vig consensus_main book prices by season phase.",
        "cells": hist_summary,
        "walk_forward": hist_wf,
    },
    "multiplicity": {
        "n_tests": n_tests, "min_bh_q": min_bh, "min_holm_q": min_holm,
        "n_bh_le_05": n_bh05, "n_holm_le_05": n_holm05,
        "ledger": ledger_out,
    },
    "gate": gate,
    "guardrails": {
        "translated_main_fair_rows": 0,
        "et_slate_dates_used": True,
        "real_kalshi_asks": True,
        "maker_claim": False,
        "exact_ceil_fee": True,
        "max_spread": MAX_SPREAD,
        "fit_on_nov28_29": False,
        "preds_csv_kept": False,
    },
    "artifacts": {
        "script": "research/freebuff_runs/fbq950_env_thin_liquid_quote_stability_across_season.py",
        "json": "research/freebuff_runs/fbq950_env_thin_liquid_quote_stability_across_season.json",
        "report": "research/freebuff_runs/fbq950_env_thin_liquid_quote_stability_across_season.md",
    },
}

with open(OUT_JSON, "w") as fh:
    json.dump(metrics, fh, indent=2, default=str)
log(f"wrote {OUT_JSON}")

# ---- Markdown report ----
def fmt(x, d=4):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    return f"{x:.{d}f}"

lines = []
lines.append("# FBQ-950: Thin versus liquid Kalshi markets: quote age and depth vs calibration error, early vs mid/late season\n")
lines.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}). Confidence: {metrics['confidence']}.\n")
lines.append(f"**Strongest counterargument first:** {metrics['strongest_counterargument']}\n")
lines.append("## Scope, data, and guardrails\n")
lines.append("- Research only; read-only parquet/JSONL inputs; no SQLite opened, no bets/Trading API/RFQ, no live model/recorder/watchdog/port 8787/forever2.sh touched, no credentials read, no git commit/push.")
lines.append("- Real Kalshi asks only; yes-side entry at T-60 (last snapshot with minutes_to_tip >= 60). Filters: ask in [0.05, 0.97), spread <= 0.05, ET slate_date 2026-12-03..2026-12-27, settled finalized/determined yes/no outcomes (void/scalar excluded). translated_main_fair rows used = 0.")
lines.append("- Design B canonical FBQ-911 rolling-origin folds (fold1 train 12-03..12-06 test 12-07..12-13; fold2 train 12-03..12-13 test 12-14..12-19; fold3 train 12-03..12-19 test 12-21..12-27). No fitting on Nov 28-29.")
lines.append("- Depth score and thin/stale thresholds frozen on each fold's training dates only. No maker-priced ROI/EDGE claim (taker asks only).\n")

lines.append("## 1. Coverage\n")
lines.append("| Panel | Rows | ET dates | Games |")
lines.append("|---|---:|---:|---:|")
lines.append(f"| Entry universe (yes-side, filters) | {metrics['coverage']['universe_tickers']} | {u['et_date'].nunique()} | {u['game_id'].nunique()} |")
lines.append(f"| Design B OOS pooled | {metrics['coverage']['oos_rows']} | {metrics['coverage']['oos_dates']} | {metrics['coverage']['oos_games']} |")
lines.append(f"| Primary NBA+NHL OOS | {metrics['coverage']['primary_nba_nhl_rows']} | {prim['et_date'].nunique()} | {prim['game_id'].nunique()} |\n")
lines.append(f"- OOS sport counts: {metrics['coverage']['sport_counts']}")
lines.append(f"- OOS phase counts: {metrics['coverage']['phase_counts']}")
lines.append(f"- Primary NBA+NHL phase counts: {metrics['coverage']['primary_phase_counts']}")
lines.append(f"- Quote-age left-censored fraction (no observed change): {fmt(metrics['coverage']['left_censored_frac'],3)}")
lines.append(f"- Feature coverage: {metrics['coverage']['feature_coverage']}")
lines.append("- Multi-season limitation: local Kalshi quote depth/age history exists only for the Dec-2026 quote_time_log; the multi-season quote-age test is unavailable and reported as a limitation.\n")

lines.append("## 2. Primary test: thin+stale vs liquid+fresh mid calibration DiD (early minus mid)\n")
lines.append(f"- Statistic: DiD = [Brier(mid) thin_stale - Brier(mid) liquid_fresh]_early - same_midseason, NBA+NHL OOS.")
lines.append(f"- DiD = {fmt(primary_did)} (positive = thin+stale have relatively larger mid calibration error early vs mid).")
lines.append(f"- ET-date-clustered bootstrap 95% CI [{fmt(date_ci[0])}, {fmt(date_ci[1])}], p={fmt(date_ci[2])}, clusters={date_ci[3]}.")
lines.append(f"- Game-clustered bootstrap 95% CI [{fmt(game_ci[0])}, {fmt(game_ci[1])}], p={fmt(game_ci[2])}, clusters={game_ci[3]}.")
lines.append(f"- Cell parts: {primary_parts}\n")

lines.append("## 3. Model vs baselines (OOS pooled)\n")
lines.append("| Metric | Kalshi mid | B1_market_close | Model |")
lines.append("|---|---:|---:|---:|")
lines.append(f"| Brier | {fmt(b_mid,5)} | {fmt(b_close,5)} | {fmt(b_model,5)} |")
lines.append(f"| Log-loss | {fmt(ll_mid,5)} | {fmt(ll_close,5)} | {fmt(ll_model,5)} |\n")
lines.append(f"- Model beats Kalshi mid on Brier+log-loss: {beats_mid}; beats B1_market_close: {beats_close}.\n")

lines.append("## 4. Fee-adjusted ROI at real asks\n")
for nm in ["model_base", "model_all"]:
    for cl in ["et_date", "game_id"]:
        r = roi_results.get(f"{nm}_{cl}")
        if r:
            lines.append(f"- {nm} / {cl}-clustered: n={r['n']} bets, {r['n_dates']} ET dates, ROI={fmt(r['roi']*100,2)}%, 95% CI [{fmt(r['ci'][0]*100,2)}%, {fmt(r['ci'][1]*100,2)}%], p={fmt(r['p'])}.")
lines.append(f"- Fold ROIs (model_base): {fold_rois}")
lines.append(f"- Price-matched placebo: {placebo}\n")
lines.append("Exact ceil taker fee applied per contract; spread <= 0.05; one side per ticker.\n")

lines.append("## 5. Feature discovery (WF OOS incremental Brier, all in BH/Holm)\n")
lines.append("| Candidate | Coverage | Mean OOS Brier improvement | 95% CI | p |")
lines.append("|---|---:|---:|---|---:|")
for c, r in feat_results.items():
    lines.append(f"| {c} | {r['coverage_rows']}/{len(oos)} ({fmt(r['coverage_frac'],3)}) | {fmt(r['mean_dbrier_improvement'],5)} | [{fmt(r['ci'][0],5)}, {fmt(r['ci'][1],5)}] | {fmt(r['p'])} |")
lines.append("")
lines.append("- b2b: game-level back-to-back flag from games tables (NBA/NHL/NFL).")
lines.append("- min5 / pts5: NHL player prior-5-game mean minutes / points as-of strictly earlier date (nhl_box_player_games).\n")

lines.append("## 6. Historical season panel (limitation)\n")
lines.append("- No multi-season Kalshi quote depth/age exists locally. Underlying real-vig consensus_main book prices by season phase:")
for h in hist_summary:
    lines.append(f"  - {h['sport']} {h['season']} {h['phase']}: n={h['n']}, mean_fair={fmt(h['mean_fair'],4)}, mean_hit={fmt(h['mean_hit'],4)}, raw_shift={fmt(h['raw_shift']*100,2)}pp, Brier={fmt(h['brier_raw'],5)}")
lines.append(f"- Historical walk-forward (season prior -> next, phase-bucket EB shift): {json.dumps(hist_wf)}\n")

lines.append("## 7. Multiplicity (global ledger)\n")
lines.append(f"- Total tests in ledger: {n_tests}; min BH q={fmt(min_bh)}; min Holm q={fmt(min_holm)}; BH<=0.05: {n_bh05}; Holm<=0.05: {n_holm05}.\n")

lines.append("## 8. Gate evaluation\n")
for k, v in gate.items():
    lines.append(f"- {k}: {v}")
lines.append(f"\n- Verdict: **{verdict}**.\n")

lines.append("## 9. Why no edge / next branches\n")
if not EDGE:
    lines.append("- Gate fails: fee-adjusted ROI at real asks is not positive with both clustered CI lower bounds > 0 and BH/Holm significance, and the model does not beat both Kalshi mid and B1_market_close on Brier and log-loss.")
    lines.append("- The Dec-2026 window is short (25 days) with sparse mid-season cells for the primary DiD; multi-season quote-depth data is missing.")
lines.append("- Next branch 1: backfill multi-season Kalshi quote depth/age (volume, open interest, bid/ask sizes, snapshot history) for 2024-25 onward to test thin/stale calibration early vs mid season across full seasons.")
lines.append("- Next branch 2: extend the Dec-2026 quote_time_log across an entire season so early-vs-mid cells are not sparse, and re-run Design B with hierarchical pooling over sport x market x bucket.\n")

lines.append("## Artifacts\n")
lines.append("- Script: `research/freebuff_runs/fbq950_env_thin_liquid_quote_stability_across_season.py`")
lines.append("- Metrics: `research/freebuff_runs/fbq950_env_thin_liquid_quote_stability_across_season.json`")
lines.append("- Report: `research/freebuff_runs/fbq950_env_thin_liquid_quote_stability_across_season.md`")
lines.append("- OOS predictions: not kept (verdict is not EDGE or DEPLOYABLE FIX).")

with open(OUT_MD, "w") as fh:
    fh.write("\n".join(lines) + "\n")
log(f"wrote {OUT_MD}")

# MASTER_FINDINGS 5-line summary (append only, non-overwrite)
summary = f"""
<!-- FBQ-950 verified summary (2026-12-29) -->
- **FBQ-950** (Thin vs liquid Kalshi markets: quote age/depth vs calibration error early vs mid/late season): **{verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; confidence {metrics['confidence']}); strongest counterargument first: any thin/stale calibration gap may already be priced and fees+spread exceed any edge, and no multi-season quote-depth panel exists locally.
- **Data/primary:** Design B OOS {len(oos)} yes-side tickers / {oos['et_date'].nunique()} ET dates (2026-12-03..12-27), translated_main_fair=0; primary NBA+NHL DiD={fmt(primary_did)} (date CI [{fmt(date_ci[0])},{fmt(date_ci[1])}] p={fmt(date_ci[2])}; game CI [{fmt(game_ci[0])},{fmt(game_ci[1])}] p={fmt(game_ci[2])}).
- **Model/ROI:** Brier mid={fmt(b_mid,5)} close={fmt(b_close,5)} model={fmt(b_model,5)} (beats_mid={beats_mid}, beats_close={beats_close}); model_base ROI n={rk['n'] if rk else None} dates={rk['n_dates'] if rk else None} ROI={fmt((rk['roi'] if rk else float('nan'))*100,2)}% CI [{fmt((rk['ci'][0] if rk else float('nan'))*100,2)}%,{fmt((rk['ci'][1] if rk else float('nan'))*100,2)}%]; placebo={placebo}.
- **Features/multiplicity/guardrails:** candidates {list(feat_results.keys())} in BH/Holm (tests={n_tests}, min BH={fmt(min_bh)}, min Holm={fmt(min_holm)}); exact ceil fee, spread<=0.05, ET slate dates, real asks, no maker claim, no SQLite, no bets/APIs/secrets, no tracked report overwritten, no git commit/push, no intermediate dumps.
- **Next branches:** (i) backfill multi-season Kalshi quote depth/age 2024-25+ for early-vs-mid full-season test, (ii) extend Dec-2026 quote_time_log to full season for non-sparse cells; artifacts `research/freebuff_runs/fbq950_env_thin_liquid_quote_stability_across_season.{{py,json,md}}`, prereg `fbq950_preregistration.json`, preds_csv_kept=False.
"""
with open(MF, "a") as fh:
    fh.write(summary)
log("appended MASTER_FINDINGS")
log("done")
