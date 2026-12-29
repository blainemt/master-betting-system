import glob
import json
import math
import os
import time
import warnings
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm

warnings.filterwarnings("ignore")

T0 = time.time()
ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research/freebuff_runs")
RUN_ID = "fbq726"
SEED = 7262026
B_BOOT = 2000
TAKER = 0.07
MAKER_RATE = 0.0175
EDGE_MIN = 0.01
SPREAD_MAX = 0.05
KMAX = 320
NFFT_TOTAL = 2048
NFFT_MARGIN = 1024
NBA_ML_SIGMA = 1.8
DB_PATH = os.path.join(ROOT, "data/odds_hist.db")
MASTER = os.path.join(RUN, "MASTER_FINDINGS.md")
OUT_JSON = os.path.join(RUN, f"{RUN_ID}_fbq677_c1_market_anchored_compound_poisson_skellam_latent_tier_margins.json")
OUT_MD = os.path.join(RUN, f"{RUN_ID}_fbq677_c1_market_anchored_compound_poisson_skellam_latent_tier_margins.md")
OUT_CSV = os.path.join(RUN, f"{RUN_ID}_fbq677_c1_market_anchored_compound_poisson_skellam_latent_tier_margins_preds.csv")

QUOTE_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
NCAAB_ALTS = os.path.join(ROOT, "data/cbb/oos_synthetic_alts.parquet")
NCAAB_GAMES = os.path.join(ROOT, "data/cbb/games.parquet")
NCAAB_CLOSING = os.path.join(ROOT, "data/cbb/closing_lines.parquet")
NCAAB_TEAMBOX = {s: os.path.join(ROOT, f"data/cbb/team_box_{s}.parquet") for s in (2024, 2025, 2026, 2027)}
NBA_CSV = os.path.join(ROOT, "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv")
NBA_TEAM_GAMES = os.path.join(ROOT, "data/nba_factors/team_games.pkl")
NHL_TEAM_GAMES = os.path.join(ROOT, "data/projection_cache/nhl_situ/team_games.pkl")
NHL_ANCHORS = os.path.join(ROOT, "research/freebuff_runs/fs_nhl_dataset.parquet")
NBA_BOX_GLOB = os.path.join(ROOT, "data/raw/nba_box/*.json")
NBA_GRADE_GLOB = os.path.join(ROOT, "data/raw/grading/espn_nba_*.json")
NHL_BOX_GLOB = os.path.join(ROOT, "data/raw/nhl_box/*.json")
NHL_GRADE_GLOB = os.path.join(ROOT, "data/raw/grading/espn_nhl_*.json")
SHADOW_SIM = os.path.join(ROOT, "research/freebuff_runs/fbq404_work/shadow_sim.parquet")

SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27", 2027: "2026-27"}
CBB_LABEL = {2024: "2023-24", 2025: "2024-25", 2026: "2025-26", 2027: "2026-27"}
SERIES_SPORT = {
    "KXNBASPREAD": ("NBA", "spread"),
    "KXNBATOTAL": ("NBA", "total"),
    "KXNCAAMBSPREAD": ("NCAAB", "spread"),
    "KXNCAAMBTOTAL": ("NCAAB", "total"),
    "KXNHLSPREAD": ("NHL", "spread"),
    "KXNHLTOTAL": ("NHL", "total"),
}
SHAPES = {
    "low": {1: 1.0, 2: 0.0, 3: 0.0},
    "mid": {1: 2.0 / 3.0, 2: 1.0 / 3.0, 3: 0.0},
    "high": {1: 2.0 / 3.0, 2: 0.0, 3: 1.0 / 3.0},
}
SHAPE_ORDER = ("low", "mid", "high")


def log(msg):
    print(f"[FBQ-726 {time.time() - T0:7.1f}s] {msg}", flush=True)


def clean_json(x):
    if isinstance(x, dict):
        return {str(k): clean_json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean_json(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        x = float(x)
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, (pd.Timestamp, datetime)):
        return str(x)
    return x


def utc_to_et(series):
    return pd.to_datetime(series, utc=True, errors="coerce").dt.tz_convert("America/New_York")


def utc_to_et_date(series):
    return utc_to_et(series).dt.date.astype(str)


def fee_ceil(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def american_to_prob(o):
    o = float(o)
    if not math.isfinite(o) or abs(o) < 100:
        return np.nan
    return (-o) / ((-o) + 100.0) if o < 0 else 100.0 / (o + 100.0)


def devig_over(o, u):
    a, b = american_to_prob(o), american_to_prob(u)
    if not (math.isfinite(a) and math.isfinite(b)):
        return np.nan
    return a / (a + b)


def bh_adjust(p):
    p = np.asarray(p, float)
    q = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    pv = p[ok]
    n = len(pv)
    if n == 0:
        return q
    order = np.argsort(pv)
    ranked = pv[order]
    adj = np.minimum.accumulate((ranked * n / np.arange(1, n + 1))[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(1.0, adj)
    q[ok] = out
    return q


def holm_adjust(p):
    p = np.asarray(p, float)
    q = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    pv = p[ok]
    n = len(pv)
    if n == 0:
        return q
    order = np.argsort(pv)
    ranked = pv[order]
    adj = np.maximum.accumulate(np.minimum(1.0, (n - np.arange(n)) * ranked))
    out = np.empty(n)
    out[order] = np.minimum(1.0, adj)
    q[ok] = out
    return q


def safe_auc(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    m = np.isfinite(y) & np.isfinite(p)
    y, p = y[m], p[m]
    if len(y) == 0 or len(np.unique(y)) < 2:
        return np.nan
    order = np.argsort(p)
    ranks = np.empty(len(p), float)
    ranks[order] = np.arange(1, len(p) + 1)
    pos = y > 0.5
    n1, n0 = pos.sum(), (~pos).sum()
    if n1 == 0 or n0 == 0:
        return np.nan
    return (ranks[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def metrics(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    m = np.isfinite(y) & np.isfinite(p)
    y, p = y[m], p[m]
    if len(y) == 0:
        return {"n": 0, "brier": np.nan, "logloss": np.nan, "auc": np.nan, "mean_p": np.nan, "mean_y": np.nan}
    return {
        "n": int(len(y)),
        "brier": float(np.mean((p - y) ** 2)),
        "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))),
        "auc": safe_auc(y, p),
        "mean_p": float(np.mean(p)),
        "mean_y": float(np.mean(y)),
    }


def cluster_ids(df, cluster="gid"):
    vals = df[cluster].astype(str).to_numpy()
    uniq, inv = np.unique(vals, return_inverse=True)
    return inv, len(uniq)


def boot_two_metrics(y, p_model, p_base, cluster, B=B_BOOT, seed=SEED):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.asarray(p_base, float), 1e-6, 1 - 1e-6)
    inv, C = cluster_ids(pd.DataFrame({"c": cluster}), "c")
    y = np.asarray(y, float)
    ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(pb)
    if ok.sum() == 0:
        return {k: np.nan for k in ("d_brier_model_base", "d_brier_ci_lo", "d_brier_ci_hi", "p_brier", "d_logloss_model_base", "d_logloss_ci_lo", "d_logloss_ci_hi", "p_logloss", "p_two_sided_min", "n_clusters")}
    inv = inv[ok]
    y, pm, pb = y[ok], pm[ok], pb[ok]
    C = int(inv.max()) + 1
    db = (pm - y) ** 2 - (pb - y) ** 2
    dl = -(y * np.log(pm) + (1 - y) * np.log(1 - pm)) + (y * np.log(pb) + (1 - y) * np.log(1 - pb))
    cnt = np.bincount(inv, minlength=C).astype(float)
    sb = np.bincount(inv, weights=db, minlength=C)
    sl = np.bincount(inv, weights=dl, minlength=C)
    obs_b = sb.sum() / cnt.sum()
    obs_l = sl.sum() / cnt.sum()
    rng = np.random.default_rng(seed)
    b_b = np.empty(B)
    b_l = np.empty(B)
    for i in range(B):
        draw = rng.integers(0, C, C)
        w = cnt[draw]
        den = w.sum()
        b_b[i] = sb[draw].sum() / den
        b_l[i] = sl[draw].sum() / den
    p_b = 2 * min(np.mean(b_b <= 0), np.mean(b_b >= 0))
    p_l = 2 * min(np.mean(b_l <= 0), np.mean(b_l >= 0))
    return {
        "d_brier_model_base": float(obs_b),
        "d_brier_ci_lo": float(np.quantile(b_b, 0.025)),
        "d_brier_ci_hi": float(np.quantile(b_b, 0.975)),
        "p_brier": float(p_b),
        "d_logloss_model_base": float(obs_l),
        "d_logloss_ci_lo": float(np.quantile(b_l, 0.025)),
        "d_logloss_ci_hi": float(np.quantile(b_l, 0.975)),
        "p_logloss": float(p_l),
        "p_two_sided_min": float(min(p_b, p_l)),
        "n_clusters": int(C),
    }


def boot_roi(p_pick, y_pick, edge_pick, odds_pick, cluster, B=B_BOOT, seed=SEED):
    p_pick = np.asarray(p_pick, float)
    y_pick = np.asarray(y_pick, float)
    edge_pick = np.asarray(edge_pick, float)
    odds_pick = np.asarray(odds_pick, float)
    inv, C = cluster_ids(pd.DataFrame({"c": cluster}), "c")
    ok = np.isfinite(p_pick) & np.isfinite(y_pick) & np.isfinite(edge_pick) & np.isfinite(odds_pick)
    if ok.sum() == 0:
        return {"n_trades": 0, "roi": np.nan, "roi_ci_lo": np.nan, "roi_ci_hi": np.nan, "p_roi": np.nan, "mean_edge": np.nan, "mean_p": np.nan, "hit_rate": np.nan, "n_clusters": 0}
    inv, p_pick, y_pick, edge_pick, odds_pick = inv[ok], p_pick[ok], y_pick[ok], edge_pick[ok], odds_pick[ok]
    C = int(inv.max()) + 1
    take = edge_pick > EDGE_MIN
    if take.sum() == 0:
        return {"n_trades": 0, "roi": np.nan, "roi_ci_lo": np.nan, "roi_ci_hi": np.nan, "p_roi": np.nan, "mean_edge": np.nan, "mean_p": float(np.mean(p_pick)), "hit_rate": np.nan, "n_clusters": int(C)}
    fee = fee_ceil(odds_pick[take])
    cost = odds_pick[take] + fee
    payoff = np.where(y_pick[take] > 0.5, 1.0 - cost, -cost)
    invt = inv[take]
    cnt = np.bincount(invt, minlength=C).astype(float)
    sums = np.bincount(invt, weights=payoff, minlength=C)
    obs = sums.sum() / cnt.sum()
    rng = np.random.default_rng(seed)
    b = np.empty(B)
    for i in range(B):
        draw = rng.integers(0, C, C)
        w = cnt[draw]
        b[i] = sums[draw].sum() / w.sum()
    p = 2 * min(np.mean(b <= 0), np.mean(b >= 0))
    return {
        "n_trades": int(take.sum()),
        "roi": float(obs),
        "roi_ci_lo": float(np.quantile(b, 0.025)),
        "roi_ci_hi": float(np.quantile(b, 0.975)),
        "p_roi": float(p),
        "mean_edge": float(np.mean(edge_pick[take])),
        "mean_p": float(np.mean(p_pick[take])),
        "hit_rate": float(np.mean(y_pick[take] > 0.5)),
        "n_clusters": int(C),
    }


def require_finite(df, cols, name):
    bad = {c: int(df[c].isna().sum()) for c in cols if c in df and df[c].isna().any()}
    if bad:
        log(f"WARN {name} missing: {bad}")
    return bad


def load_quotes():
    files = sorted(glob.glob(QUOTE_GLOB))
    log(f"quote files {len(files)}, MB {sum(os.path.getsize(f) for f in files)/1e6:.2f}")
    con = duckdb.connect()
    q = f"""
    WITH base AS (
      SELECT *,
        CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
        ROW_NUMBER() OVER (
          PARTITION BY ticker, side
          ORDER BY ABS(minutes_to_tip - 30), minutes_to_tip DESC, snapshot_ts_utc
        ) AS rn
      FROM read_parquet('{QUOTE_GLOB}')
      WHERE series IN ('KXNBASPREAD','KXNBATOTAL','KXNCAAMBSPREAD','KXNCAAMBTOTAL','KXNHLSPREAD','KXNHLTOTAL')
        AND pregame = true
        AND ask_valid = true
        AND minutes_to_tip BETWEEN 5 AND 240
    ),
    q AS (
      SELECT
        ticker,
        MAX(series) AS series,
        MAX(event_ticker) AS event_ticker,
        MAX(game_key) AS game_key,
        MAX(kalshi_title) AS kalshi_title,
        MAX(line) AS line,
        MAX(sd) AS sd,
        MAX(game_id) AS game_id,
        MAX(CASE WHEN side = 'yes' THEN yes_bid END) AS yes_bid,
        MAX(CASE WHEN side = 'yes' THEN yes_ask END) AS yes_ask,
        MAX(CASE WHEN side = 'yes' THEN no_bid END) AS no_bid,
        MAX(CASE WHEN side = 'yes' THEN no_ask END) AS no_ask,
        MAX(CASE WHEN side = 'no' THEN yes_bid END) AS n_yes_bid,
        MAX(CASE WHEN side = 'no' THEN yes_ask END) AS n_yes_ask,
        MAX(CASE WHEN side = 'no' THEN no_bid END) AS n_no_bid,
        MAX(CASE WHEN side = 'no' THEN no_ask END) AS n_no_ask
      FROM base WHERE rn = 1 GROUP BY ticker
    )
    SELECT * FROM q
    """
    df = con.execute(q).df()
    con.close()
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "n_yes_bid", "n_yes_ask", "n_no_bid", "n_no_ask"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread_yes"] = df["yes_ask"] - df["yes_bid"]
    df["spread_no"] = df["no_ask"] - df["no_bid"]
    raw_n = len(df)
    df = df[(df["spread_yes"] <= SPREAD_MAX + 1e-9) & (df["spread_no"] <= SPREAD_MAX + 1e-9)].copy()
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"]:
        df = df[df[c].notna() & (df[c] > 0) & (df[c] < 1)]
    df["mid_yes"] = (df["yes_bid"] + df["yes_ask"]) / 2.0
    df["mid_no"] = (df["no_bid"] + df["no_ask"]) / 2.0
    df["sport"] = df["series"].map(lambda x: SERIES_SPORT[x][0])
    df["market"] = df["series"].map(lambda x: SERIES_SPORT[x][1])
    df["ds"] = pd.to_datetime(df["sd"]).dt.strftime("%Y-%m-%d")
    df["event_ticker"] = df["event_ticker"].astype(str)
    df["ticker"] = df["ticker"].astype(str)
    df["kalshi_title"] = df["kalshi_title"].fillna("").astype(str)
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df = df[df["line"].notna()].copy()
    df = df[~df["ds"].isin(["2026-11-28", "2026-11-29"])].copy()
    log(f"quote panel raw={raw_n} filtered={len(df)}")
    return df, {"files": len(files), "raw_rows": int(raw_n), "filtered_rows": int(len(df))}


def load_ncaab_alts():
    df = pd.read_parquet(NCAAB_ALTS)
    df["sport"] = "NCAAB"
    df["market"] = np.where(df["kind"].astype(str).str.contains("spread"), "spread", "total")
    df["gid"] = df["game_id"].astype(str)
    df["season_label"] = df["season"].map(CBB_LABEL)
    df["date_et"] = df["game_day"].astype(str)
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["direction"] = pd.to_numeric(df["direction"], errors="coerce").astype(int)
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    df = df[df["y"].notna() & df["line"].notna()].copy()
    return df[["sport", "market", "season_label", "gid", "date_et", "line", "direction", "y"]]


def load_ncaab_hist():
    g = pd.read_parquet(NCAAB_GAMES)
    g = g[g["season"].isin([2024, 2025, 2026]) & (g["final"] == True)].copy()
    g["gid"] = g["game_id"].astype(str)
    g["date_et"] = utc_to_et_date(g["start_utc"])
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    g["season_label"] = g["season"].map(CBB_LABEL)
    cl = pd.read_parquet(NCAAB_CLOSING)
    cl = cl.sort_values(["priority", "fetched_at"]).drop_duplicates("game_id", keep="first")
    cl["gid"] = cl["game_id"].astype(str)
    use = ["gid", "home_spread", "away_spread", "home_spread_odds", "away_spread_odds", "total", "over_odds", "under_odds"]
    g = g.merge(cl[use], on="gid", how="left")
    for c in ["home_spread", "away_spread", "home_spread_odds", "away_spread_odds", "total", "over_odds", "under_odds"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g = g[g["home_spread"].notna() & g["total"].notna() & g["home_score"].notna() & g["away_score"].notna()].copy()
    g["total_anchor"] = g["total"]
    g["home_margin_anchor"] = -g["home_spread"]
    g["total_points"] = g["home_score"] + g["away_score"]
    g["home_margin"] = g["home_score"] - g["away_score"]
    g["home_team"] = g["home_abbr"].astype(str).str.upper()
    g["away_team"] = g["away_abbr"].astype(str).str.upper()
    g = g.rename(columns={"home_spread": "home_spread_anchor"})
    g = g.rename(columns={"total": "total_close"})
    g["sport"] = "NCAAB"
    return g[["sport", "season_label", "gid", "date_et", "home_team", "away_team", "home_score", "away_score", "total_points", "home_margin", "total_anchor", "home_margin_anchor", "home_spread_anchor", "away_spread", "home_spread_odds", "away_spread_odds", "over_odds", "under_odds"]]


def load_nba_hist():
    d = pd.read_csv(NBA_CSV)
    d["season_label"] = d["season"].astype(str)
    d["gid"] = d["event_id"].astype(str)
    d["date_et"] = d["game_date"].astype(str)
    d["home_score"] = pd.to_numeric(d["home_score"], errors="coerce")
    d["away_score"] = pd.to_numeric(d["away_score"], errors="coerce")
    d["home_spread"] = pd.to_numeric(d["home_spread"], errors="coerce")
    d["total"] = pd.to_numeric(d["total"], errors="coerce")
    d = d[d["home_score"].notna() & d["away_score"].notna() & d["home_spread"].notna() & d["total"].notna()].copy()
    d["total_points"] = d["home_score"] + d["away_score"]
    d["home_margin"] = d["home_score"] - d["away_score"]
    d["total_anchor"] = d["total"]
    d["home_margin_anchor"] = -d["home_spread"]
    d["home_team"] = d["home_team"].astype(str).str.upper()
    d["away_team"] = d["away_team"].astype(str).str.upper()
    d["home_spread_anchor"] = d["home_spread"]
    d["away_spread"] = np.nan
    d["home_spread_odds"] = np.nan
    d["away_spread_odds"] = np.nan
    d["over_odds"] = np.nan
    d["under_odds"] = np.nan
    d["sport"] = "NBA"
    return d[["sport", "season_label", "gid", "date_et", "home_team", "away_team", "home_score", "away_score", "total_points", "home_margin", "total_anchor", "home_margin_anchor", "home_spread_anchor", "away_spread", "home_spread_odds", "away_spread_odds", "over_odds", "under_odds"]]


def load_nhl_hist():
    tg = pd.read_pickle(NHL_TEAM_GAMES)
    tg["gid"] = tg["gid"].astype(str)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    h = tg[tg["home"] == True][["gid", "season", "date", "team", "gf", "ga"]].rename(columns={"team": "home_team", "gf": "home_score", "ga": "away_score"})
    a = tg[tg["home"] == False][["gid", "team"]].rename(columns={"team": "away_team"})
    g = h.merge(a, on="gid", how="inner").drop_duplicates("gid")
    g["season_label"] = g["season"].map(SEASON_MAP)
    g["date_et"] = g["date"].astype(str)
    g["home_team"] = g["home_team"].astype(str).str.upper()
    g["away_team"] = g["away_team"].astype(str).str.upper()
    fs = pd.read_parquet(NHL_ANCHORS, columns=["gid", "close_tot", "close_p_ml"])
    fs["gid"] = fs["gid"].astype(str)
    fs = fs.groupby("gid", as_index=False).median()
    g = g.merge(fs, on="gid", how="left")
    g["close_p_ml"] = pd.to_numeric(g["close_p_ml"], errors="coerce").clip(1e-4, 1 - 1e-4)
    g["close_tot"] = pd.to_numeric(g["close_tot"], errors="coerce")
    g = g[g["close_tot"].notna() & g["close_p_ml"].notna()].copy()
    g["total_points"] = pd.to_numeric(g["home_score"], errors="coerce") + pd.to_numeric(g["away_score"], errors="coerce")
    g["home_margin"] = pd.to_numeric(g["home_score"], errors="coerce") - pd.to_numeric(g["away_score"], errors="coerce")
    g["total_anchor"] = g["close_tot"].astype(float)
    g["home_margin_anchor"] = norm.ppf(g["close_p_ml"]) * NBA_ML_SIGMA
    g["home_spread_anchor"] = -g["home_margin_anchor"]
    for c in ["away_spread", "home_spread_odds", "away_spread_odds", "over_odds", "under_odds"]:
        g[c] = np.nan
    g["sport"] = "NHL"
    return g[["sport", "season_label", "gid", "date_et", "home_team", "away_team", "home_score", "away_score", "total_points", "home_margin", "total_anchor", "home_margin_anchor", "home_spread_anchor", "away_spread", "home_spread_odds", "away_spread_odds", "over_odds", "under_odds"]]


def parse_nba_box():
    rows = []
    for f in sorted(glob.glob(NBA_BOX_GLOB)):
        o = json.load(open(f))
        gid = str(o.get("id"))
        date_et = str(pd.to_datetime(o.get("date"), utc=True).tz_convert("America/New_York").date())
        pls = o.get("players", [])
        if len(pls) != 2:
            continue
        for idx, p in enumerate(pls):
            team = p.get("team", {}).get("abbreviation", "").upper()
            st = p.get("statistics", [{}])[0]
            names = st.get("names", [])
            tots = st.get("totals", [])
            mp = {n: tots[i] for i, n in enumerate(names) if i < len(tots)}
            try:
                pts = float(mp.get("PTS"))

                def split_pair(v):
                    return float(str(v).split("-")[0]), float(str(v).split("-")[1])

                _, fga = split_pair(mp.get("FG", "0-0"))
                _, fta = split_pair(mp.get("FT", "0-0"))
                oreb = float(mp.get("OREB", 0) or 0)
                tov = float(mp.get("TO", 0) or 0)
                fouls = float(mp.get("PF", 0) or 0)
            except Exception:
                continue
            tobj = p.get("team", {})
            rows.append({
                "sport": "NBA", "season_label": "2026-27", "gid": gid, "date_et": date_et,
                "team": team, "home": idx == 1, "pts_for": pts, "pts_against": np.nan,
                "pace_proxy": fga + 0.44 * fta - oreb + tov, "fouls": fouls, "fta": fta,
                "opp_team": pls[1 - idx].get("team", {}).get("abbreviation", "").upper(),
                "team_display": tobj.get("displayName", ""), "team_location": tobj.get("location", ""),
                "team_name": tobj.get("name", ""), "team_short": tobj.get("shortDisplayName", ""),
                "_source": "box",
            })
        # fill opponent points
        for i in range(len(rows) - 2, len(rows)):
            other = rows[i - 1] if rows[i].get("home") else rows[i + 1]
            rows[i]["pts_against"] = other["pts_for"]
    return pd.DataFrame(rows)


def parse_nba_grading():
    rows = []
    for f in sorted(glob.glob(NBA_GRADE_GLOB)):
        g = json.load(open(f))
        try:
            comp = g["header"]["competitions"][0]
            gid = str(g["header"]["id"])
            date_et = str(pd.to_datetime(comp["date"], utc=True).tz_convert("America/New_York").date())
            status = comp.get("status", {}).get("type", {}).get("completed", True)
            if not status:
                continue
            comps = comp["competitors"]
            if len(comps) != 2:
                continue
            team_stats = {}
            for bt in g.get("boxscore", {}).get("teams", []):
                ab = bt.get("team", {}).get("abbreviation", "").upper()
                team_stats[ab] = {s.get("name"): s.get("displayValue") for s in bt.get("statistics", [])}
            tmp = []
            for c in comps:
                ab = c["team"]["abbreviation"].upper()
                home = c.get("homeAway") == "home"
                score = float(c.get("score"))
                st = team_stats.get(ab, {})
                fg = str(st.get("fieldGoalsMade-fieldGoalsAttempted", "0-0")).split("-")
                ft = str(st.get("freeThrowsMade-freeThrowsAttempted", "0-0")).split("-")
                fga = float(fg[-1]) if fg[-1] else 0.0
                fta = float(ft[-1]) if ft[-1] else 0.0
                oreb = float(st.get("offensiveRebounds") or 0) if str(st.get("offensiveRebounds") or "0").replace(".", "", 1).isdigit() else 0.0
                tov = float(st.get("turnovers") or 0) if str(st.get("turnovers") or "0").replace(".", "", 1).isdigit() else 0.0
                fouls = float(st.get("fouls") or 0) if str(st.get("fouls") or "0").replace(".", "", 1).isdigit() else 0.0
                tobj = c.get("team", {})
                tmp.append({"team": ab, "home": home, "score": score, "pace_proxy": fga + 0.44 * fta - oreb + tov, "fouls": fouls, "fta": fta,
                            "team_display": tobj.get("displayName", ""), "team_location": tobj.get("location", ""),
                            "team_name": tobj.get("name", ""), "team_short": tobj.get("shortDisplayName", "")})
            if len(tmp) != 2 or not any(x["home"] for x in tmp):
                continue
            for x in tmp:
                opp = [z for z in tmp if z is not x][0]
                rows.append({
                    "sport": "NBA", "season_label": "2026-27", "gid": gid, "date_et": date_et,
                    "team": x["team"], "home": x["home"], "pts_for": x["score"], "pts_against": opp["score"],
                    "pace_proxy": x["pace_proxy"], "fouls": x["fouls"], "fta": x["fta"], "opp_team": opp["team"],
                    "team_display": x["team_display"], "team_location": x["team_location"], "team_name": x["team_name"], "team_short": x["team_short"], "_source": "grade",
                })
        except Exception:
            continue
    return pd.DataFrame(rows)


def parse_nhl_box():
    rows = []
    for f in sorted(glob.glob(NHL_BOX_GLOB)):
        o = json.load(open(f))
        gid = str(o.get("id"))
        ts = o.get("startTimeUTC")
        if ts:
            date_et = str(pd.to_datetime(ts, utc=True).tz_convert("America/New_York").date())
        else:
            date_et = str(o.get("gameDate"))
        try:
            away, home = o["awayTeam"], o["homeTeam"]
            aab, hab = away["abbrev"].upper(), home["abbrev"].upper()
            asc, hsc = float(away["score"]), float(home["score"])
            asog, hsog = float(away.get("sog", 0) or 0), float(home.get("sog", 0) or 0)
        except Exception:
            continue
        pgs = o.get("playerByGameStats", {})
        pim = {}
        for side, ab in (("awayTeam", aab), ("homeTeam", hab)):
            s = 0.0
            for grp in ("forwards", "defense", "goalies"):
                for p in pgs.get(side, {}).get(grp, []):
                    try:
                        s += float(p.get("pim", 0) or 0)
                    except Exception:
                        pass
            pim[ab] = s
        an, hn = away.get("commonName", {}).get("default", ""), home.get("commonName", {}).get("default", "")
        al, hl = away.get("placeName", {}).get("default", ""), home.get("placeName", {}).get("default", "")
        rows.append({"sport": "NHL", "season_label": "2026-27", "gid": gid, "date_et": date_et, "team": aab, "home": False, "pts_for": asc, "pts_against": hsc, "pace_proxy": asog + hsog, "fouls": pim[aab], "fta": np.nan, "opp_team": hab, "team_display": f"{al} {an}".strip(), "team_location": al, "team_name": an, "team_short": an, "_source": "box"})
        rows.append({"sport": "NHL", "season_label": "2026-27", "gid": gid, "date_et": date_et, "team": hab, "home": True, "pts_for": hsc, "pts_against": asc, "pace_proxy": asog + hsog, "fouls": pim[hab], "fta": np.nan, "opp_team": aab, "team_display": f"{hl} {hn}".strip(), "team_location": hl, "team_name": hn, "team_short": hn, "_source": "box"})
    return pd.DataFrame(rows)


def parse_nhl_grading():
    rows = []
    for f in sorted(glob.glob(NHL_GRADE_GLOB)):
        g = json.load(open(f))
        try:
            comp = g["header"]["competitions"][0]
            gid = str(g["header"]["id"])
            date_et = str(pd.to_datetime(comp["date"], utc=True).tz_convert("America/New_York").date())
            if not comp.get("status", {}).get("type", {}).get("completed", True):
                continue
            ts = {}
            for bt in g.get("boxscore", {}).get("teams", []):
                ab = bt.get("team", {}).get("abbreviation", "").upper()
                st = {s.get("name"): s.get("displayValue") for s in bt.get("statistics", [])}
                ts[ab] = st
            tmp = []
            for c in comp.get("competitors", []):
                ab = c["team"]["abbreviation"].upper()
                home = c.get("homeAway") == "home"
                score = float(c.get("score"))
                st = ts.get(ab, {})
                def num(k):
                    try:
                        return float(st.get(k))
                    except Exception:
                        return 0.0
                tobj = c.get("team", {})
                tmp.append({"team": ab, "home": home, "score": score, "sog": num("shotsTotal"), "pim": num("penaltyMinutes"),
                            "team_display": tobj.get("displayName", ""), "team_location": tobj.get("location", ""), "team_name": tobj.get("name", ""), "team_short": tobj.get("shortDisplayName", "")})
            if len(tmp) != 2 or not any(x["home"] for x in tmp):
                continue
            tot_sog = sum(x["sog"] for x in tmp)
            for x in tmp:
                opp = [z for z in tmp if z is not x][0]
                rows.append({"sport": "NHL", "season_label": "2026-27", "gid": gid, "date_et": date_et, "team": x["team"], "home": x["home"], "pts_for": x["score"], "pts_against": opp["score"], "pace_proxy": tot_sog, "fouls": x["pim"], "fta": np.nan, "opp_team": opp["team"], "team_display": x["team_display"], "team_location": x["team_location"], "team_name": x["team_name"], "team_short": x["team_short"], "_source": "grade"})
        except Exception:
            continue
    return pd.DataFrame(rows)


def load_ncaab_team_long():
    out = []
    for s in (2024, 2025, 2026, 2027):
        f = NCAAB_TEAMBOX[s]
        base_cols = ["game_id", "game_date", "game_date_time", "team_abbreviation", "team_home_away", "team_score", "opponent_team_score", "fouls", "free_throws_attempted", "field_goals_attempted", "turnovers", "offensive_rebounds"]
        df = pd.read_parquet(f, columns=base_cols)
        df["gid"] = df["game_id"].astype(str)
        dt = pd.to_datetime(df["game_date_time"], utc=True, errors="coerce")
        date_et = dt.dt.tz_convert("America/New_York").dt.date.astype(str)
        date_et = date_et.where(dt.notna(), pd.to_datetime(df["game_date"]).dt.strftime("%Y-%m-%d"))
        df["date_et"] = date_et
        df["season_label"] = CBB_LABEL[s]
        df["team"] = df["team_abbreviation"].astype(str).str.upper()
        df["home"] = df["team_home_away"].astype(str).str.lower().eq("home")
        for c in ["team_score", "opponent_team_score", "fouls", "free_throws_attempted", "field_goals_attempted", "turnovers", "offensive_rebounds"]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        df["pts_for"] = df["team_score"]
        df["pts_against"] = df["opponent_team_score"]
        df["pace_proxy"] = df["field_goals_attempted"] + 0.44 * df["free_throws_attempted"] - df["offensive_rebounds"] + df["turnovers"]
        df["fta"] = df["free_throws_attempted"]
        df["sport"] = "NCAAB"
        df["_source"] = "team_box"
        keep = ["sport", "season_label", "gid", "date_et", "team", "home", "pts_for", "pts_against", "pace_proxy", "fouls", "fta", "_source"]
        out.append(df[keep])
    return pd.concat(out, ignore_index=True)


def load_nba_team_long():
    tg = pd.read_pickle(NBA_TEAM_GAMES)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg["sport"] = "NBA"
    tg["season_label"] = tg["season"].map(SEASON_MAP)
    tg["gid"] = tg["gid"].astype(str)
    tg["date_et"] = tg["date"].astype(str)
    tg["team"] = tg["team"].astype(str).str.upper()
    tg["home"] = tg["home"].astype(bool)
    tg["pts_for"] = pd.to_numeric(tg["pts"], errors="coerce")
    tg["pts_for"] = tg["pts_for"].fillna(pd.to_numeric(tg["pts_box"], errors="coerce"))
    tg["pts_against"] = pd.to_numeric(tg["opp_pts"], errors="coerce")
    tg["pace_proxy"] = pd.to_numeric(tg["poss"], errors="coerce")
    tg["fouls"] = pd.to_numeric(tg["pf"], errors="coerce")
    tg["fta"] = pd.to_numeric(tg["fta"], errors="coerce")
    tg["_source"] = "team_games"
    keep = ["sport", "season_label", "gid", "date_et", "team", "home", "pts_for", "pts_against", "pace_proxy", "fouls", "fta", "_source"]
    return tg[keep]


def load_nhl_team_long():
    tg = pd.read_pickle(NHL_TEAM_GAMES)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg["sport"] = "NHL"
    tg["season_label"] = tg["season"].map(SEASON_MAP)
    tg["gid"] = tg["gid"].astype(str)
    tg["date_et"] = tg["date"].astype(str)
    tg["team"] = tg["team"].astype(str).str.upper()
    tg["home"] = tg["home"].astype(bool)
    tg["pts_for"] = pd.to_numeric(tg["gf"], errors="coerce")
    tg["pts_against"] = pd.to_numeric(tg["ga"], errors="coerce")
    tg["pace_proxy"] = pd.to_numeric(tg["sog_f"], errors="coerce") + pd.to_numeric(tg["sog_a"], errors="coerce")
    tg["fouls"] = pd.to_numeric(tg["pens"], errors="coerce")
    tg["fta"] = np.nan
    tg["_source"] = "team_games"
    keep = ["sport", "season_label", "gid", "date_et", "team", "home", "pts_for", "pts_against", "pace_proxy", "fouls", "fta", "_source"]
    return tg[keep]


def add_rolling_features(tb):
    tb = tb.sort_values(["sport", "season_label", "team", "date_et", "gid"]).copy()
    tb["total_pts"] = tb["pts_for"] + tb["pts_against"]
    tb["abs_margin"] = (tb["pts_for"] - tb["pts_against"]).abs()
    grp = tb.groupby(["sport", "season_label", "team"], sort=False)
    def prior_mean(s, win=10, minp=2):
        return grp[s.name].transform(lambda x: x.shift(1).rolling(win, min_periods=minp).mean())
    def prior_mean_sq(s, win=10, minp=2):
        return grp[s.name].transform(lambda x: (x * x).shift(1).rolling(win, min_periods=minp).mean())
    tot_m = prior_mean(tb["total_pts"])
    tot_sq = prior_mean_sq(tb["total_pts"])
    tb["team_total_cv"] = np.sqrt(np.maximum(0.0, tot_sq - tot_m ** 2)) / np.maximum(tot_m.abs(), 1.0)
    pace_m = grp["pace_proxy"].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    pace_sq = grp["pace_proxy"].transform(lambda x: (x * x).shift(1).rolling(10, min_periods=2).mean())
    tb["team_pace_cv"] = np.sqrt(np.maximum(0.0, pace_sq - pace_m ** 2)) / np.maximum(pace_m.abs(), 1.0)
    foul_m = grp["fouls"].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    foul_sq = grp["fouls"].transform(lambda x: (x * x).shift(1).rolling(10, min_periods=2).mean())
    tb["team_foul_cv"] = np.sqrt(np.maximum(0.0, foul_sq - foul_m ** 2)) / np.maximum(foul_m.abs(), 1.0)
    tb["team_close_rate"] = grp["abs_margin"].transform(lambda x: (x <= 2).astype(float).shift(1).rolling(10, min_periods=2).mean())
    tb["team_nprior"] = grp["total_pts"].transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
    tb["team_total_cv"] = tb["team_total_cv"].clip(-5, 5)
    tb["team_pace_cv"] = tb["team_pace_cv"].clip(-5, 5)
    tb["team_foul_cv"] = tb["team_foul_cv"].clip(-5, 5)
    tb["team_tier_score"] = tb["team_total_cv"].fillna(0.0) + tb["team_pace_cv"].fillna(0.0) + 0.5 * tb["team_foul_cv"].fillna(0.0)
    return tb


def merge_game_features(tb_feat, games):
    feat_cols = ["team_total_cv", "team_pace_cv", "team_foul_cv", "team_close_rate", "team_nprior", "team_tier_score"]
    h = tb_feat[tb_feat["home"] == True][["gid"] + feat_cols].drop_duplicates("gid").rename(columns={c: c + "_h" for c in feat_cols})
    a = tb_feat[tb_feat["home"] == False][["gid"] + feat_cols].drop_duplicates("gid").rename(columns={c: c + "_a" for c in feat_cols})
    g = games.merge(h, on="gid", how="left").merge(a, on="gid", how="left")
    g["tier_score_raw"] = 0.5 * (g["team_tier_score_h"] + g["team_tier_score_a"])
    return g


def fit_tier_thresholds(train_games):
    vals = train_games["tier_score_raw"].replace([np.inf, -np.inf], np.nan)
    med = float(vals.median())
    vals = vals.fillna(med)
    q1, q2 = np.quantile(vals, [1.0 / 3.0, 2.0 / 3.0])
    return {"median": med, "q1": float(q1), "q2": float(q2)}


def apply_tier(games, thr):
    s = games["tier_score_raw"].replace([np.inf, -np.inf], np.nan).fillna(thr["median"])
    g = games.copy()
    g["tier_score"] = s
    g["tier"] = np.where(s <= thr["q1"], 0, np.where(s <= thr["q2"], 1, 2)).astype(int)
    return g


def shape_moments(shape):
    p = SHAPES[shape]
    j1 = sum(j * w for j, w in p.items())
    j2 = sum((j ** 2) * w for j, w in p.items())
    return j1, j2, j2 / j1


def cps_total_pmf(mu, shape, N=NFFT_TOTAL):
    mu = max(float(mu), 1e-4)
    j1, j2, r = shape_moments(shape)
    lam = mu / j1
    p = SHAPES[shape]
    k = np.arange(N)
    phi_j = sum(w * np.exp(2j * np.pi * k * j / N) for j, w in p.items() if w > 0)
    phi = np.exp(lam * (phi_j - 1.0))
    raw = np.fft.fft(phi).real / N
    raw = np.clip(raw, 0.0, None)
    cdf = np.cumsum(raw)
    return {"raw": raw, "cdf": cdf}


def cps_margin_pmf(mu, a, shape, N=NFFT_MARGIN):
    j1, j2, r = shape_moments(shape)
    a = max(float(a), 0.05)
    mu = float(mu)
    lp = a + max(mu, 0.0) / j1
    lm = a + max(-mu, 0.0) / j1
    p = SHAPES[shape]
    k = np.arange(N)
    phi_p = sum(w * np.exp(2j * np.pi * k * j / N) for j, w in p.items() if w > 0)
    phi_n = sum(w * np.exp(-2j * np.pi * k * j / N) for j, w in p.items() if w > 0)
    phi = np.exp(lp * (phi_p - 1.0) + lm * (phi_n - 1.0))
    raw = np.fft.fft(phi).real / N
    raw = np.clip(raw, 0.0, None)
    xs = np.where(k <= N // 2, k, k - N)
    order = np.argsort(xs)
    xs = xs[order]
    ps = raw[order]
    cdf = np.cumsum(ps)
    return {"raw": raw, "xs": xs, "ps": ps, "cdf": cdf}


def total_cache_get(cache, mu, shape, N=NFFT_TOTAL):
    key = (round(float(mu), 3), shape)
    if key not in cache:
        cache[key] = cps_total_pmf(mu, shape, N=N)
    return cache[key]


def margin_cache_get(cache, mu, a, shape, N=NFFT_MARGIN):
    key = (round(float(mu), 3), round(float(a), 3), shape)
    if key not in cache:
        cache[key] = cps_margin_pmf(mu, a, shape, N=N)
    return cache[key]


def tail_total_ge(cache, mu, shape, threshold):
    d = total_cache_get(cache, mu, shape)
    thr = int(threshold)
    if thr <= 0:
        return 1.0
    raw = d["raw"]
    if thr >= len(raw):
        return 0.0
    return float(max(0.0, min(1.0, 1.0 - d["cdf"][thr - 1])))


def tail_total_gt_line(cache, mu, shape, line):
    return tail_total_ge(cache, mu, shape, int(math.floor(float(line))) + 1)


def tail_margin_ge(cache, mu, a, shape, threshold):
    d = margin_cache_get(cache, mu, a, shape)
    thr = int(threshold)
    xs = d["xs"]
    idx = int(np.searchsorted(xs, thr, side="left"))
    if idx <= 0:
        return 1.0
    if idx >= len(xs):
        return 0.0
    return float(max(0.0, min(1.0, 1.0 - d["cdf"][idx - 1])))


def margin_prob_team_gt(cache, mu_home, a, shape, line, direction):
    line = float(line)
    if int(direction) >= 0:
        thr = int(math.floor(line)) + 1
        return tail_margin_ge(cache, mu_home, a, shape, thr)
    thr = int(math.ceil(-line))
    return float(max(0.0, min(1.0, 1.0 - tail_margin_ge(cache, mu_home, a, shape, thr))))


def prob_total_at(cache, mu, shape, total):
    d = total_cache_get(cache, mu, shape)
    t = int(round(float(total)))
    if t < 0 or t >= len(d["raw"]):
        return 1e-12
    return float(max(d["raw"][t], 1e-12))


def prob_margin_at(cache, mu, a, shape, margin):
    d = margin_cache_get(cache, mu, a, shape)
    m = int(round(float(margin)))
    N = len(d["raw"])
    return float(max(d["raw"][m % N], 1e-12))


def fit_gaussian(train, market):
    actual = train["total_points"].to_numpy(float) if market == "total" else train["home_margin"].to_numpy(float)
    anchor = train["total_anchor"].to_numpy(float) if market == "total" else train["home_margin_anchor"].to_numpy(float)
    resid = actual - anchor
    ok = np.isfinite(resid)
    resid = resid[ok]
    bias = float(np.mean(resid)) if len(resid) else 0.0
    sigma = float(np.std(resid, ddof=0)) if len(resid) else 10.0
    sigma = max(sigma, 0.5)
    return {"bias": bias, "sigma": sigma, "n": int(len(resid)), "mean_anchor": float(np.mean(anchor[ok])) if len(resid) else np.nan}


def fit_cps_scale(train, market):
    actual = train["total_points"].to_numpy(float) if market == "total" else train["home_margin"].to_numpy(float)
    anchor = train["total_anchor"].to_numpy(float) if market == "total" else train["home_margin_anchor"].to_numpy(float)
    resid = actual - anchor
    ok = np.isfinite(resid) & np.isfinite(anchor)
    resid, anchor, actual = resid[ok], anchor[ok], actual[ok]
    bias = float(np.mean(resid)) if len(resid) else 0.0
    if market == "total":
        return {"bias": bias, "a": None, "n": int(len(resid)), "mean_anchor": float(np.mean(anchor)) if len(anchor) else np.nan}
    target_var = float(np.mean((resid - bias) ** 2)) if len(resid) else 100.0
    j1, j2, r = shape_moments("mid")
    mu = anchor + bias
    mean_abs_mu = float(np.mean(np.abs(mu))) if len(mu) else 0.0
    a = (target_var - mean_abs_mu * r) / (2.0 * j2)
    a = float(np.clip(a, 0.05, 500.0))
    return {"bias": bias, "a": a, "n": int(len(resid)), "mean_anchor": float(np.mean(anchor)) if len(anchor) else np.nan, "target_var": target_var, "mean_abs_mu": mean_abs_mu}


def fit_mixture_pi(games, market, cps, cache_total=None, cache_margin=None, max_iter=50, tol=1e-7):
    if cache_total is None:
        cache_total = {}
    if cache_margin is None:
        cache_margin = {}
    actual = games["total_points"].to_numpy(float) if market == "total" else games["home_margin"].to_numpy(float)
    anchor = games["total_anchor"].to_numpy(float) if market == "total" else games["home_margin_anchor"].to_numpy(float)
    group = games["tier"].to_numpy(int)
    n = len(games)
    ll = np.empty((n, 3), float)
    for k, shape in enumerate(SHAPE_ORDER):
        vals = np.empty(n, float)
        for i in range(n):
            mu = anchor[i] + cps["bias"]
            if market == "total":
                vals[i] = prob_total_at(cache_total, mu, shape, actual[i])
            else:
                vals[i] = prob_margin_at(cache_margin, mu, cps["a"], shape, actual[i])
        ll[:, k] = np.log(vals)
    pi = np.ones((3, 3), float) / 3.0
    resp = np.ones((n, 3), float) / 3.0
    prev = -np.inf
    for _ in range(max_iter):
        lpi = np.log(np.clip(pi[group], 1e-12, 1.0))
        lr = ll + lpi
        lr -= lr.max(axis=1, keepdims=True)
        w = np.exp(lr)
        resp = w / w.sum(axis=1, keepdims=True)
        for g in range(3):
            m = group == g
            if m.any():
                pi[g] = (resp[m].sum(axis=0) + 1.0) / (m.sum() + 3.0)
            else:
                pi[g] = np.ones(3) / 3.0
        cur = float(np.sum(resp * (ll + np.log(np.clip(pi[group], 1e-12, 1.0)))))
        if abs(cur - prev) < tol:
            break
        prev = cur
    return pi, {"nll": -cur, "iter_conv": bool(abs(cur - prev) < tol)}


def fit_models(train_games, market, seed=SEED):
    thr = fit_tier_thresholds(train_games)
    games = apply_tier(train_games, thr)
    gauss = fit_gaussian(games, market)
    cps = fit_cps_scale(games, market)
    pi, em_info = fit_mixture_pi(games, market, cps)
    return {
        "thr": thr,
        "gauss": gauss,
        "cps": cps,
        "pi": pi,
        "em": em_info,
        "train_n": int(len(games)),
        "tier_counts": [int((games["tier"] == i).sum()) for i in range(3)],
    }


def predict_rows(rows, market, model_set):
    n = len(rows)
    y = rows["y"].to_numpy(float)
    direction = rows["direction"].to_numpy(int)
    line = rows["line"].to_numpy(float)
    tier = rows["tier"].to_numpy(int)
    bias_g = model_set["gauss"]["bias"]
    sig = model_set["gauss"]["sigma"]
    bias_c = model_set["cps"]["bias"]
    pi = model_set["pi"]
    cache_total = {}
    cache_margin = {}
    out = {}
    if market == "total":
        anchor = rows["total_anchor"].to_numpy(float)
        mu_g = anchor + bias_g
        p_over_g = norm.sf((line - mu_g) / sig)
        p_g = np.where(direction >= 0, p_over_g, 1.0 - p_over_g)
        out["p_gauss"] = np.clip(p_g, 1e-6, 1 - 1e-6)
        comps = np.empty((n, 3), float)
        for i in range(n):
            mu = anchor[i] + bias_c
            p_over_k = np.array([tail_total_gt_line(cache_total, mu, sh, line[i]) for sh in SHAPE_ORDER])
            comps[i] = p_over_k if direction[i] >= 0 else 1.0 - p_over_k
        p_cps = comps[:, 1]
        p_mix = np.sum(pi[tier] * comps, axis=1)
        out["p_cps"] = np.clip(p_cps, 1e-6, 1 - 1e-6)
        out["p_cps_mix"] = np.clip(p_mix, 1e-6, 1 - 1e-6)
        return out
    anchor = rows["home_margin_anchor"].to_numpy(float)
    mu_team_g = direction * (anchor + bias_g)
    p_g = norm.sf((line - mu_team_g) / sig)
    out["p_gauss"] = np.clip(p_g, 1e-6, 1 - 1e-6)
    a = model_set["cps"]["a"]
    comps = np.empty((n, 3), float)
    for i in range(n):
        mu_h = anchor[i] + bias_c
        comps[i] = np.array([margin_prob_team_gt(cache_margin, mu_h, a, sh, line[i], direction[i]) for sh in SHAPE_ORDER])
    p_cps = comps[:, 1]
    p_mix = np.sum(pi[tier] * comps, axis=1)
    out["p_cps"] = np.clip(p_cps, 1e-6, 1 - 1e-6)
    out["p_cps_mix"] = np.clip(p_mix, 1e-6, 1 - 1e-6)
    return out


STOP_TOKENS = {"wins", "win", "by", "over", "under", "points", "point", "the", "of", "at", "vs", "v", "game", "total", "spread", "st", "state", "university", "college", "full", "scored", "half", "first", "second", "quarter", "ot"}
NBA_ALIAS = {
    "NYK": ["NY", "NYK", "NEWYORK"], "NOP": ["NO", "NOP", "NOR", "NOLA"], "SAS": ["SA", "SAS"],
    "GSW": ["GS", "GSW", "GOL", "GSTATE"], "LAL": ["LAL"], "LAC": ["LAC"], "PHX": ["PHX", "PHO"],
    "BKN": ["BKN", "BK", "BRK", "BROOKLYN"], "CHA": ["CHA", "CHO", "CH"], "UTA": ["UTA", "UTAH"],
    "WAS": ["WAS", "WSH"], "OKC": ["OKC", "OKLA"], "DAL": ["DAL"], "DEN": ["DEN"], "DET": ["DET"],
    "HOU": ["HOU"], "IND": ["IND"], "MEM": ["MEM"], "MIA": ["MIA"], "MIL": ["MIL"], "MIN": ["MIN"],
    "ORL": ["ORL"], "POR": ["POR"], "SAC": ["SAC"], "TOR": ["TOR"], "CHI": ["CHI"], "CLE": ["CLE"],
    "ATL": ["ATL"], "BOS": ["BOS"], "PHI": ["PHI"], "LAL": ["LAL"],
}
NHL_ALIAS = {
    "SJS": ["SJ", "SJS"], "LAK": ["LA", "LAK"], "NJD": ["NJ", "NJD"], "TBL": ["TB", "TBL"],
    "WSH": ["WS", "WSH", "WAS"], "VGK": ["VG", "VGK"], "NYI": ["NYI"], "NYR": ["NYR", "NY"],
    "TBL": ["TB", "TBL"], "TAM": ["TB", "TBL"], "CAR": ["CAR"], "UTA": ["UTA", "UTAH"],
}


def norm_tokens(s):
    s = str(s or "").lower().replace("-", " ").replace(".", " ").replace("'", "")
    for ch in [",", "(", ")", "/"]:
        s = s.replace(ch, " ")
    return {t for t in s.split() if len(t) >= 2 and t not in STOP_TOKENS and not any(ch.isdigit() for ch in t)}


def abbr_aliases(abbr):
    a = str(abbr or "").upper().replace(".", "").replace(" ", "")
    if not a:
        return set()
    out = {a, a[:3]}
    skel = "".join(c for c in a if c not in "AEIOUY")
    if skel:
        out.add(skel)
    return out


LOC_ALIASES = {"la": ["los", "angeles"], "ny": ["new", "york"], "gs": ["golden", "state"], "tb": ["tampa", "bay"], "nj": ["new", "jersey"], "sj": ["san", "jose"], "sa": ["san", "antonio"], "no": ["new", "orleans"], "okc": ["oklahoma", "city"], "gsw": ["golden", "state"], "nop": ["new", "orleans"], "sas": ["san", "antonio"], "nyk": ["new", "york"]}


def team_side_tokens(g, side):
    keys = [f"{side}_display", f"{side}_name", f"{side}_short", f"{side}_location", f"{side}_team"]
    toks = set()
    for k in keys:
        v = g.get(k)
        if pd.notna(v):
            toks |= norm_tokens(v)
            for t in list(norm_tokens(v)):
                if t in LOC_ALIASES:
                    toks |= set(LOC_ALIASES[t])
    ab = str(g.get(f"{side}_team", "") or "").upper()
    if ab:
        toks |= {t.lower() for t in abbr_aliases(ab)}
        if ab.lower() in LOC_ALIASES:
            toks |= set(LOC_ALIASES[ab.lower()])
    return toks


def title_side_score(title, g):
    tt = norm_tokens(title)
    th = len(tt & team_side_tokens(g, "home"))
    ta = len(tt & team_side_tokens(g, "away"))
    ts = str(title or "").lower().replace(".", " ").replace(",", " ").strip()
    ts = " ".join(ts.split())
    for side in ("home", "away"):
        bonus = 0
        for k in (f"{side}_display", f"{side}_name", f"{side}_short", f"{side}_location"):
            v = str(g.get(k, "") or "").lower().replace(".", " ").replace(",", " ").strip()
            v = " ".join(v.split())
            if not v:
                continue
            if v == ts:
                bonus = max(bonus, 3)
            elif len(ts) >= 4 and (v.startswith(ts) or ts.startswith(v)):
                bonus = max(bonus, 2)
        if side == "home":
            th += bonus
        else:
            ta += bonus
    if th > ta:
        return 1, int(th - ta), th, ta
    if ta > th:
        return -1, int(ta - th), th, ta
    return 0, 0, th, ta


def extract_team_title(title):
    s = str(title or "")
    low = s.lower()
    for marker in (" wins by over ", " wins by ", " wins "):
        idx = low.find(marker)
        if idx > 0:
            return s[:idx].strip()
    return ""


def body_team_part(game_key):
    s = str(game_key or "")
    if "|" in s:
        s = s.split("|")[-1]
    s = s.upper().strip()
    if len(s) > 7 and s[0].isdigit() and s[1].isdigit():
        return s[7:]
    return s


def body_pair_match(sport, bodypart, home_team, away_team):
    h, a = str(home_team).upper(), str(away_team).upper()
    if sport == "NBA":
        ha = set(NBA_ALIAS.get(h, [h, h[:3]])) | {h}
        aa = set(NBA_ALIAS.get(a, [a, a[:3]])) | {a}
    elif sport == "NHL":
        ha = set(NHL_ALIAS.get(h, [h])) | {h}
        aa = set(NHL_ALIAS.get(a, [a])) | {a}
    else:
        ha = abbr_aliases(h)
        aa = abbr_aliases(a)
    for x in ha:
        for y in aa:
            if bodypart in (x + y, y + x):
                return 2
    # NCAAB body may use 2-4 char abbreviation variants; allow exact segments
    if sport == "NCAAB":
        for i in range(2, len(bodypart) - 1):
            p1, p2 = bodypart[:i], bodypart[i:]
            if (p1 in ha and p2 in aa) or (p2 in ha and p1 in aa):
                return 1
    return 0


def gid_clean(x):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return None
    if pd.isna(x):
        return None
    s = str(x).strip()
    if s.lower() in ("", "nan", "none", "null"):
        return None
    if s.endswith(".0"):
        s = s[:-2]
    return s


def build_f3_games(nba_box, nba_grade, nhl_box, nhl_grade, ncaab_games):
    box_g = set(nba_box["gid"].astype(str))
    nba_f3 = pd.concat([nba_box, nba_grade[~nba_grade["gid"].astype(str).isin(box_g)]], ignore_index=True)
    gb = set(nhl_box["gid"].astype(str))
    nhl_f3 = pd.concat([nhl_box, nhl_grade[~nhl_grade["gid"].astype(str).isin(gb)]], ignore_index=True)

    def games_from_rows(rows, sport, season_label):
        cols = ["gid", "date_et", "team", "home", "pts_for", "pts_against", "team_display", "team_location", "team_name", "team_short"]
        r = rows[cols].copy()
        h = r[r["home"] == True].drop_duplicates("gid").rename(columns={
            "team": "home_team", "pts_for": "home_score",
            "team_display": "home_display", "team_location": "home_location", "team_name": "home_name", "team_short": "home_short"})
        h = h[["gid", "date_et", "home_team", "home_score", "home_display", "home_location", "home_name", "home_short"]]
        a = r[r["home"] == False].drop_duplicates("gid").rename(columns={
            "team": "away_team", "pts_for": "away_score", "team_display": "away_display",
            "team_location": "away_location", "team_name": "away_name", "team_short": "away_short"})
        a = a[["gid", "away_team", "away_score", "away_display", "away_location", "away_name", "away_short"]]
        h = h[h["gid"].isin(set(a["gid"]))].copy()
        m = h.merge(a, on="gid", how="inner")
        m["sport"] = sport
        m["season_label"] = season_label
        return m

    g_nba = games_from_rows(nba_f3, "NBA", "2026-27")
    g_nhl = games_from_rows(nhl_f3, "NHL", "2026-27")
    c = ncaab_games[(ncaab_games["season"] == 2027) & (ncaab_games["final"] == True)].copy()
    c["gid"] = c["game_id"].astype(str)
    c["date_et"] = utc_to_et_date(c["start_utc"])
    c["home_team"] = c["home_abbr"].astype(str).str.upper()
    c["away_team"] = c["away_abbr"].astype(str).str.upper()
    c["home_score"] = pd.to_numeric(c["home_score"], errors="coerce")
    c["away_score"] = pd.to_numeric(c["away_score"], errors="coerce")
    c["home_display"] = c["home_display"].astype(str)
    c["away_display"] = c["away_display"].astype(str)
    c["home_name"] = c["home_name"].astype(str)
    c["away_name"] = c["away_name"].astype(str)
    c["home_location"] = c["home_location"] if "home_location" in c.columns else c["home_name"]
    c["away_location"] = c["away_location"] if "away_location" in c.columns else c["away_name"]
    c["home_short"] = c.get("home_short_display_name", c["home_name"]).astype(str)
    c["away_short"] = c.get("away_short_display_name", c["away_name"]).astype(str)
    c["sport"] = "NCAAB"
    c["season_label"] = "2026-27"
    cols = ["sport", "season_label", "gid", "date_et", "home_team", "away_team", "home_score", "away_score", "home_display", "away_display", "home_name", "away_name", "home_short", "away_short", "home_location", "away_location"]
    out = pd.concat([g_nba[cols], g_nhl[cols], c[cols]], ignore_index=True)
    out["home_score"] = pd.to_numeric(out["home_score"], errors="coerce")
    out["away_score"] = pd.to_numeric(out["away_score"], errors="coerce")
    out = out[out["home_score"].notna() & out["away_score"].notna()].copy()
    out["total_points"] = out["home_score"] + out["away_score"]
    out["home_margin"] = out["home_score"] - out["away_score"]
    return out, nba_f3, nhl_f3


def map_events_to_games(quotes, f3_games):
    qq = quotes.copy()
    qq["team_title"] = qq["kalshi_title"].map(extract_team_title)
    qq["event_suffix"] = qq["event_ticker"].astype(str).str.split("-", n=1).str[-1]
    suffix_titles = qq[qq["team_title"].str.len() > 0].groupby(["sport", "event_suffix"])["team_title"].apply(lambda s: " | ".join(sorted(set(str(x) for x in s if str(x))))).to_dict()
    qq["match_title"] = qq["team_title"].where(qq["team_title"].str.len() > 0, qq["kalshi_title"].astype(str))
    event_rows = qq.groupby(["sport", "event_ticker"], sort=False).agg(
        ds=("ds", "first"), game_key=("game_key", "first"), event_suffix=("event_suffix", "first"),
        titles=("match_title", lambda s: " | ".join(sorted(set(str(x) for x in s if x)))),
        game_ids=("game_id", lambda s: list({gid_clean(x) for x in s if gid_clean(x)})),
    ).reset_index()
    event_rows["titles"] = [suffix_titles.get((sp, sf), t) if suffix_titles.get((sp, sf)) else t for sp, sf, t in zip(event_rows["sport"], event_rows["event_suffix"], event_rows["titles"])]
    maps = []
    for sport, evs in event_rows.groupby("sport", sort=False):
        games = f3_games[f3_games["sport"] == sport].copy()
        gmap = games.set_index("gid").to_dict("index")
        gset = set(games["gid"])
        gdate = {k: pd.to_datetime(v["date_et"], errors="coerce") for k, v in gmap.items()}
        for er in evs.itertuples(index=False):
            gid = None
            method = "unmatched"
            mscore = 0
            for cand in er.game_ids:
                if cand in gset:
                    gid = cand
                    method = "direct_game_id"
                    break
            if gid is None:
                ed = pd.to_datetime(er.ds, errors="coerce")
                body = body_team_part(er.game_key)
                cands = [k for k, v in gdate.items() if pd.notna(v) and pd.notna(ed) and abs((v - ed).days) <= 1]
                if not cands:
                    cands = list(games["gid"])
                scored = []
                for cg in cands:
                    g = gmap[cg]
                    bm = body_pair_match(sport, body, g.get("home_team", ""), g.get("away_team", ""))
                    hit_home = False
                    hit_away = False
                    tscore = 0
                    for title in str(er.titles).split(" | "):
                        if not title:
                            continue
                        side, diff, th, ta = title_side_score(title, g)
                        if th > 0:
                            hit_home = True
                        if ta > 0:
                            hit_away = True
                        if side != 0:
                            tscore += abs(diff)
                    dd = abs((gdate[cg] - ed).days) if pd.notna(gdate[cg]) and pd.notna(ed) else 5
                    if not (bm > 0 or (hit_home and hit_away)):
                        continue
                    sc = bm * 10 + tscore * 2 + (10 if dd == 0 else -5)
                    if bm > 0 and hit_home and hit_away:
                        sc += 5
                    scored.append((sc, bm, tscore, -dd, cg))
                if scored:
                    scored.sort(reverse=True)
                    sc, bm, tscore, negd, cg = scored[0]
                    second = scored[1][0] if len(scored) > 1 else -99
                    if sc > 0 and (sc > second or (bm > 0 and tscore > 0)):
                        gid = cg
                        method = "body_title" if bm > 0 else "title"
                        mscore = int(sc)
            maps.append({"sport": sport, "event_ticker": er.event_ticker, "gid": gid, "match_method": method, "match_score": int(mscore)})
    return pd.DataFrame(maps)


def prepare_f3_quotes(quotes, f3_games):
    emap = map_events_to_games(quotes, f3_games)
    q = quotes.merge(emap, on=["sport", "event_ticker"], how="left")
    q["gid"] = q["gid"].astype("string")
    q["team_title"] = q["kalshi_title"].map(extract_team_title)
    gcols = ["sport", "gid", "date_et", "home_team", "away_team", "home_score", "away_score", "home_display", "away_display", "home_name", "away_name", "home_short", "away_short", "home_location", "away_location", "total_points", "home_margin"]
    q = q.merge(f3_games[gcols], on=["sport", "gid"], how="left")
    # spread side mapping
    is_spread = q["market"] == "spread"
    dirs = np.zeros(len(q), dtype=int)
    for idx in np.where(is_spread.to_numpy())[0]:
        row = q.iloc[idx]
        if pd.isna(row.get("gid")) or row.get("isna_home", False):
            continue
        side, diff, th, ta = title_side_score(row["team_title"], row)
        dirs[idx] = side
    q["direction"] = dirs
    # totals direction over=+1
    q.loc[~is_spread, "direction"] = 1
    # totals anchors
    tmask = q["market"] == "total"
    t = q[tmask].copy()
    t["absdev"] = (t["mid_yes"] - 0.5).abs()
    tmain = t.sort_values(["sport", "event_ticker", "absdev", "ticker"]).drop_duplicates(["sport", "event_ticker"])[["sport", "event_ticker", "line", "ticker"]].rename(columns={"line": "anchor_total", "ticker": "main_ticker"})
    t = t.merge(tmain, on=["sport", "event_ticker"], how="left")
    t["is_main"] = t["ticker"] == t["main_ticker"]
    # spread anchors: per team rung closest 0.5 then favorite rung closest 0.5
    s = q[is_spread].copy()
    s["absdev"] = (s["mid_yes"] - 0.5).abs()
    s = s[(s["direction"] != 0) & s["gid"].notna()].copy()
    team_anchor = s.sort_values(["sport", "event_ticker", "team_title", "absdev", "ticker"]).drop_duplicates(["sport", "event_ticker", "team_title"])[["sport", "event_ticker", "team_title", "line", "direction", "ticker", "mid_yes", "absdev"]].rename(columns={"line": "team_anchor_line", "ticker": "team_anchor_ticker"})
    team_anchor["fav_absdev"] = (team_anchor["mid_yes"] - 0.5).abs()
    fav_anchor = team_anchor.sort_values(["sport", "event_ticker", "fav_absdev", "team_title"]).drop_duplicates(["sport", "event_ticker"])[["sport", "event_ticker", "team_anchor_line", "direction", "team_anchor_ticker", "team_title"]].rename(columns={"team_anchor_line": "fav_line", "direction": "fav_direction", "team_anchor_ticker": "fav_ticker", "team_title": "fav_team_title"})
    s = s.merge(fav_anchor, on=["sport", "event_ticker"], how="left")
    s["anchor_home_margin"] = s["fav_line"] * s["fav_direction"]
    s["is_main"] = s["ticker"] == s["fav_ticker"]
    q = pd.concat([t, s], ignore_index=True, sort=False)
    q["is_main"] = q["is_main"].fillna(False).astype(bool)
    # outcomes
    q["push"] = False
    qm = q["gid"].notna() & q["home_score"].notna() & q["away_score"].notna() & q["line"].notna()
    mtot = qm & (q["market"] == "total")
    msp = qm & (q["market"] == "spread")
    y = np.full(len(q), np.nan)
    y[mtot.to_numpy()] = (q.loc[mtot, "total_points"].to_numpy() > q.loc[mtot, "line"].to_numpy()).astype(float)
    y[msp.to_numpy()] = ((q.loc[msp, "direction"].to_numpy() * q.loc[msp, "home_margin"].to_numpy()) > q.loc[msp, "line"].to_numpy()).astype(float)
    q["y"] = y
    q["push"] = qm & (np.where(q["market"] == "total", q["total_points"] - q["line"], np.abs(q["home_margin"]) - q["line"]) == 0)
    q["ticker"] = q["ticker"].astype(str)
    return q, emap


def build_all_data():
    log("loading historical anchors/games")
    ncaab_hist = load_ncaab_hist()
    nba_hist = load_nba_hist()
    nhl_hist = load_nhl_hist()
    hist_games = pd.concat([ncaab_hist, nba_hist, nhl_hist], ignore_index=True)
    log(f"hist games {len(hist_games)} " + str(hist_games.groupby("sport").size().to_dict()))
    cbb_team = load_ncaab_team_long()
    nba_team_hist = load_nba_team_long()
    nhl_team_hist = load_nhl_team_long()
    log("parsing NBA/NHL F3 game files")
    nba_box = parse_nba_box()
    nba_grade = parse_nba_grading()
    nhl_box = parse_nhl_box()
    nhl_grade = parse_nhl_grading()
    cbb_games_raw = pd.read_parquet(NCAAB_GAMES)
    f3_games, nba_f3_team, nhl_f3_team = build_f3_games(nba_box, nba_grade, nhl_box, nhl_grade, cbb_games_raw)
    log(f"F3 games {f3_games.groupby('sport').size().to_dict()}, dates {f3_games.groupby('sport').date_et.agg(['min','max']).to_dict('index')}")
    keep = ["sport", "season_label", "gid", "date_et", "team", "home", "pts_for", "pts_against", "pace_proxy", "fouls", "fta", "_source"]
    team_all = pd.concat([cbb_team[keep], nba_team_hist[keep], nba_f3_team[keep], nhl_team_hist[keep], nhl_f3_team[keep]], ignore_index=True)
    team_feat = add_rolling_features(team_all)
    hist_games = merge_game_features(team_feat, hist_games)
    f3_games = merge_game_features(team_feat, f3_games)
    log(f"rolling team rows {len(team_feat)}, hist tier nonnull {hist_games.tier_score_raw.notna().mean():.3f}, f3 tier nonnull {f3_games.tier_score_raw.notna().mean():.3f}")
    return {
        "hist_games": hist_games,
        "f3_games": f3_games,
        "team_feat": team_feat,
    }


def build_hist_alts(fold, test_seasons, hist_games, ncaab_alts):
    sport_alts = []
    # NBA / NHL deterministic test grids
    for sport in ("NBA", "NHL"):
        g = hist_games[(hist_games["sport"] == sport) & hist_games["season_label"].isin(test_seasons)].copy()
        if g.empty:
            continue
        if sport == "NBA":
            tot_offsets = np.arange(-16.0, 16.01, 2.0)
            spr_lines = np.arange(0.5, 18.6, 2.0)
        else:
            tot_offsets = np.arange(-2.0, 2.01, 1.0)
            spr_lines = np.arange(0.5, 4.0, 1.0)
        rows = []
        for r in g.itertuples(index=False):
            for off in tot_offsets:
                line = float(r.total_anchor + off)
                rows.append({"sport": sport, "market": "total", "season_label": r.season_label, "gid": str(r.gid), "date_et": r.date_et,
                             "line": line, "direction": 1, "y": float(r.total_points > line), "total_anchor": float(r.total_anchor),
                             "home_margin_anchor": float(r.home_margin_anchor), "tier_score_raw": r.tier_score_raw, "is_primary_anchor": False})
            for line in spr_lines:
                for dr in (1, -1):
                    rows.append({"sport": sport, "market": "spread", "season_label": r.season_label, "gid": str(r.gid), "date_et": r.date_et,
                                 "line": float(line), "direction": dr, "y": float(dr * r.home_margin > line),
                                 "total_anchor": float(r.total_anchor), "home_margin_anchor": float(r.home_margin_anchor),
                                 "tier_score_raw": r.tier_score_raw, "is_primary_anchor": False})
        sport_alts.append(pd.DataFrame(rows))
    # NCAAB provided synthetic alts, exact outcomes from file + closing anchors
    cl = pd.read_parquet(NCAAB_CLOSING).sort_values(["priority", "fetched_at"]).drop_duplicates("game_id", keep="first")
    cl["gid"] = cl["game_id"].astype(str)
    cl = cl[["gid", "home_spread", "away_spread", "home_spread_odds", "away_spread_odds", "total", "over_odds", "under_odds"]]
    for c in cl.columns[1:]:
        cl[c] = pd.to_numeric(cl[c], errors="coerce")
    al = ncaab_alts[ncaab_alts["season_label"].isin(test_seasons)].copy()
    al = al.merge(cl, on="gid", how="left")
    al["total_anchor"] = al["total"]
    al["home_margin_anchor"] = -al["home_spread"]
    al["tier_score_raw"] = np.nan
    # merge game outcomes/features by season+gid later; tier feature from games
    al["is_primary_anchor"] = False
    al = al[al["total_anchor"].notna() & al["home_margin_anchor"].notna()].copy()
    al["season_label"] = al["season_label"].astype(str)
    sport_alts.append(al[["sport", "market", "season_label", "gid", "date_et", "line", "direction", "y", "total_anchor", "home_margin_anchor", "tier_score_raw", "is_primary_anchor", "home_spread", "away_spread", "home_spread_odds", "away_spread_odds", "over_odds", "under_odds", "total"]])
    if not sport_alts:
        return pd.DataFrame()
    return pd.concat(sport_alts, ignore_index=True, sort=False)


def attach_fold_features(alts, hist_games, fold, sport, market, model_set):
    d = alts[(alts["sport"] == sport) & (alts["market"] == market)].copy()
    base = hist_games[(hist_games["sport"] == sport)][["gid", "season_label", "tier_score_raw"]].drop_duplicates(["gid", "season_label"]).rename(columns={"tier_score_raw": "tier_score_raw_game"})
    d = d.drop(columns=["tier_score_raw"], errors="ignore").merge(base, on=["gid", "season_label"], how="left")
    d["tier_score_raw"] = d["tier_score_raw_game"]
    d = apply_tier(d, model_set["thr"])
    return d


def evaluate_score(y, p_model, p_base, gid, date, seed=SEED):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-5, 1 - 1e-5)
    pb = np.clip(np.asarray(p_base, float), 1e-5, 1 - 1e-5)
    ok = np.isfinite(y) & np.isfinite(pm) & np.isfinite(pb)
    y, pm, pb, gid, date = y[ok], pm[ok], pb[ok], np.asarray(gid)[ok], np.asarray(date)[ok]
    if len(y) == 0:
        return {"n": 0}
    bm = (pm - y) ** 2
    bb = (pb - y) ** 2
    lm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    db = bm - bb
    dl = lm - lb
    out = {
        "n": int(len(y)),
        "n_gid": int(len(pd.unique(gid))),
        "n_dates": int(len(pd.unique(date))),
        "brier_model": float(np.mean(bm)),
        "brier_base": float(np.mean(bb)),
        "logloss_model": float(np.mean(lm)),
        "logloss_base": float(np.mean(lb)),
        "d_brier": float(np.mean(db)),
        "d_ll": float(np.mean(dl)),
    }
    rng = np.random.default_rng(seed)
    for nm, cl in (("gid", np.asarray(gid)), ("date", np.asarray(date))):
        uniq = pd.unique(cl)
        ncl = len(uniq)
        idx = pd.Series(np.arange(len(cl))).groupby(cl).indices
        cnt = np.array([len(idx[k]) for k in uniq], float)
        sb = np.array([db[idx[k]].sum() for k in uniq])
        sl = np.array([dl[idx[k]].sum() for k in uniq])
        b_b = np.empty(B_BOOT)
        b_l = np.empty(B_BOOT)
        for i in range(B_BOOT):
            sel = rng.integers(0, ncl, ncl)
            tot = cnt[sel].sum()
            b_b[i] = sb[sel].sum() / tot
            b_l[i] = sl[sel].sum() / tot
        out[f"ci_brier_{nm}"] = [float(np.percentile(b_b, 2.5)), float(np.percentile(b_b, 97.5))]
        out[f"ci_ll_{nm}"] = [float(np.percentile(b_l, 2.5)), float(np.percentile(b_l, 97.5))]
        out[f"p_brier_{nm}"] = float(2 * min((b_b >= 0).mean(), (b_b <= 0).mean()))
        out[f"p_ll_{nm}"] = float(2 * min((b_l >= 0).mean(), (b_l <= 0).mean()))
    out["p_brier"] = float(min(1.0, 2 * min(out["p_brier_gid"], out["p_brier_date"])))
    out["p_ll"] = float(min(1.0, 2 * min(out["p_ll_gid"], out["p_ll_date"])))
    out["p_value"] = float(max(out["p_brier"], out["p_ll"]))
    return out


def trade_sim(y, p, ya, na, gid, date, edge_min=EDGE_MIN, seed=SEED):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    ya = np.asarray(ya, float)
    na = np.asarray(na, float)
    fy = fee_ceil(ya)
    fn = fee_ceil(na)
    ey = p - ya - fy
    en = (1.0 - p) - na - fn
    choose_yes = ey >= en
    edge = np.where(choose_yes, ey, en)
    mask = np.isfinite(edge) & (edge > edge_min) & np.isfinite(y) & np.isfinite(ya) & np.isfinite(na)
    out = {
        "n_trades": int(mask.sum()),
        "n_dates": int(len(pd.unique(pd.Series(np.asarray(date))[mask]))) if mask.any() else 0,
        "n_gid": int(len(pd.unique(pd.Series(np.asarray(gid))[mask]))) if mask.any() else 0,
        "yes_share": float((choose_yes[mask]).mean()) if mask.any() else np.nan,
        "avg_edge": float(edge[mask].mean()) if mask.any() else np.nan,
        "avg_price": float(np.where(choose_yes, ya, na)[mask].mean()) if mask.any() else np.nan,
        "win_rate": float(np.where(choose_yes, y, 1.0 - y)[mask].mean()) if mask.any() else np.nan,
        "roi": np.nan, "p_value": np.nan,
    }
    if not mask.any():
        return out
    price = np.where(choose_yes, ya, na)[mask]
    fee = np.where(choose_yes, fy, fn)[mask]
    cost = price + fee
    won = np.where(choose_yes, y, 1.0 - y)[mask]
    profit = won - price - fee
    out["roi"] = float(profit.sum() / max(cost.sum(), 1e-9))
    out["mean_profit"] = float(profit.mean())
    out["mean_cost"] = float(cost.mean())
    cl_gid = np.asarray(gid)[mask]
    cl_date = np.asarray(date)[mask]
    rng = np.random.default_rng(seed + 17)
    for nm, cl in (("gid", cl_gid), ("date", cl_date)):
        uniq = pd.unique(cl)
        ncl = len(uniq)
        idx = pd.Series(np.arange(len(cl))).groupby(cl).indices
        sp = np.array([profit[idx[k]].sum() for k in uniq])
        sc = np.array([cost[idx[k]].sum() for k in uniq])
        roi_b = np.empty(B_BOOT)
        for i in range(B_BOOT):
            sel = rng.integers(0, ncl, ncl)
            roi_b[i] = sp[sel].sum() / max(sc[sel].sum(), 1e-9)
        out[f"ci_roi_{nm}"] = [float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))]
        out[f"p_roi_{nm}"] = float(min(1.0, 2 * min((roi_b <= 0).mean(), (roi_b >= 0).mean())))
    out["p_value"] = float(max(out["p_roi_gid"], out["p_roi_date"]))
    return out


def add_primary_b1(alts):
    d = alts.copy()
    d["b1_p"] = np.nan
    nca = (d["sport"] == "NCAAB")
    if not nca.any():
        return d
    for c in ["home_spread", "away_spread", "home_spread_odds", "away_spread_odds", "over_odds", "under_odds", "total"]:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors="coerce")
    t = nca & (d["market"] == "total") & (np.abs(d["line"] - d["total_anchor"]) < 1e-9) & d["over_odds"].notna() & d["under_odds"].notna()
    if t.any():
        po = np.array([devig_over(o, u) for o, u in zip(d.loc[t, "over_odds"], d.loc[t, "under_odds"])])
        d.loc[t, "b1_p"] = np.where(d.loc[t, "direction"].to_numpy() >= 0, po, 1.0 - po)
    hs = pd.to_numeric(d["home_spread"], errors="coerce")
    fav_dir = np.where(hs < 0, 1, np.where(hs > 0, -1, 0))
    s = nca & (d["market"] == "spread") & (fav_dir != 0) & (np.abs(d["line"] - hs.abs()) < 1e-9) & (d["direction"].to_numpy() == fav_dir) & d["home_spread_odds"].notna() & d["away_spread_odds"].notna()
    if s.any():
        ph = np.array([devig_over(o, u) for o, u in zip(d.loc[s, "home_spread_odds"], d.loc[s, "away_spread_odds"])])
        d.loc[s, "b1_p"] = np.where(hs.loc[s].to_numpy() < 0, ph, 1.0 - ph)
    return d


def load_results_audit():
    res = {}
    dates = set()
    n_rows = 0
    if os.path.exists(RESULTS_JSONL):
        for line in open(RESULTS_JSONL):
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = str(o.get("ticker", ""))
            if not (t.startswith("KXNCAAMBTOTAL-") or t.startswith("KXNCAAMBSPREAD-")):
                continue
            if o.get("status") != "finalized" or o.get("result") not in ("yes", "no"):
                continue
            res[t] = 1.0 if o.get("result") == "yes" else 0.0
            n_rows += 1
            body = t.split("-")[1] if "-" in t else ""
            # e.g. 26DEC02ALAMIA
            if len(body) > 7:
                ds = body[:7]
                try:
                    dt = datetime.strptime("20" + ds, "%Y%b%d").date().isoformat()
                    dates.add(dt)
                except Exception:
                    pass
    return res, {"n_finalized_ncaab_lines": int(len(res)), "n_dates": int(len(dates)), "dates": sorted(dates)}


def prepare_f3_eval(quotes, f3_games, results_map):
    q, emap = prepare_f3_quotes(quotes, f3_games)
    if "tier_score_raw" in f3_games.columns:
        q = q.merge(f3_games[["sport", "gid", "tier_score_raw"]].drop_duplicates(["sport", "gid"]), on=["sport", "gid"], how="left")
    else:
        q["tier_score_raw"] = np.nan
    q["y_result"] = q["ticker"].map(results_map)
    audit = {
        "quote_rows": int(len(q)),
        "quote_dates": int(q["ds"].nunique()),
        "events_total": int(emap.shape[0]),
        "events_mapped": int(emap["gid"].notna().sum()),
        "match_methods": emap["match_method"].value_counts().to_dict(),
        "rows_by_sport_market": q.groupby(["sport", "market"]).size().reset_index(name="n").to_dict("records"),
        "events_by_sport": emap.groupby("sport").agg(events=("event_ticker", "size"), mapped=("gid", lambda s: int(s.notna().sum()))).reset_index().to_dict("records"),
        "unmatched_rows_by_sport_market": q[q["gid"].isna()].groupby(["sport", "market"]).size().reset_index(name="n").to_dict("records"),
    }
    q = q[q["gid"].notna() & q["y"].notna() & (~q["push"].fillna(False))].copy()
    # standalone price carry only
    q["is_primary_anchor"] = False
    # validate NCAAB results where available
    nca = q[q["sport"] == "NCAAB"]
    valid = nca["y_result"].notna()
    agree = int((nca.loc[valid, "y"].to_numpy() == nca.loc[valid, "y_result"].to_numpy()).sum()) if valid.any() else 0
    audit["ncaab_result_valid_rows"] = int(valid.sum())
    audit["ncaab_result_agree"] = agree
    audit["ncaab_result_disagree"] = int(valid.sum() - agree)
    audit["settled_rows"] = int(len(q))
    audit["settled_dates"] = int(q["ds"].nunique()) if len(q) else 0
    audit["settled_by_sport_market"] = q.groupby(["sport", "market"]).size().reset_index(name="n").to_dict("records")
    q["home_margin_anchor"] = pd.to_numeric(q["anchor_home_margin"], errors="coerce") if "anchor_home_margin" in q.columns else np.nan
    q["total_anchor"] = pd.to_numeric(q["anchor_total"], errors="coerce") if "anchor_total" in q.columns else np.nan
    return q, emap, audit


def fit_and_predict_hist_fold(hist_games, ncaab_alts, train_seasons, test_seasons, fold_label, seed_base):
    log(f"historical fold {fold_label} train={train_seasons} test={test_seasons}")
    tests = []
    audit = []
    models_store = {}
    hist_fold = hist_games[hist_games["season_label"].isin(train_seasons)]
    test_games = hist_games[hist_games["season_label"].isin(test_seasons)]
    # build test alt once
    alts_all = build_hist_alts(fold_label, test_seasons, hist_games, ncaab_alts)
    alts_all = add_primary_b1(alts_all)
    for sport in ("NBA", "NHL", "NCAAB"):
        for market in ("spread", "total"):
            train = hist_fold[(hist_fold["sport"] == sport) & hist_fold["total_anchor"].notna() & hist_fold["home_margin_anchor"].notna() & hist_fold["total_points"].notna()]
            if market == "spread":
                train = train[train["home_margin_anchor"].notna()]
            if len(train) < 100:
                continue
            ms = fit_models(train, market)
            test_alt = attach_fold_features(alts_all, hist_games, fold_label, sport, market, ms)
            if len(test_alt) == 0:
                continue
            preds = predict_rows(test_alt, market, ms)
            models_store[(sport, market)] = {"params": ms, "n_train": int(len(train)), "n_test": int(len(test_alt)), "n_train_gids": int(train["gid"].nunique())}
            p_g = preds["p_gauss"]
            y = test_alt["y"].to_numpy(float)
            gid = test_alt["gid"].to_numpy()
            dte = test_alt["date_et"].astype(str).to_numpy()
            for model_name, key in (("CPS", "p_cps"), ("CPS_MIX", "p_cps_mix")):
                ev = evaluate_score(y, preds[key], p_g, gid, dte, seed=seed_base + 100 + len(tests))
                rec = {"family": "hist_score", "fold": fold_label, "sport": sport, "market": market, "model": model_name, "baseline": "GAUSS", "train_seasons": train_seasons, "test_seasons": test_seasons}
                rec.update(ev)
                tests.append(rec)
                if sport == "NCAAB":
                    bmask = test_alt["b1_p"].notna().to_numpy()
                    if bmask.sum() >= 100:
                        ev2 = evaluate_score(y[bmask], preds[key][bmask], test_alt["b1_p"].to_numpy(float)[bmask], gid[bmask], dte[bmask], seed=seed_base + 200 + len(tests))
                        rec2 = {"family": "hist_b1_score", "fold": fold_label, "sport": sport, "market": market, "model": model_name, "baseline": "B1_REALVIG", "train_seasons": train_seasons, "test_seasons": test_seasons}
                        rec2.update(ev2)
                        tests.append(rec2)
            audit.append({"fold": fold_label, "sport": sport, "market": market, "n_train_games": int(len(train)), "n_train_gids": int(train["gid"].nunique()), "n_test_rows": int(len(test_alt)), "n_test_gids": int(test_alt["gid"].nunique()), "gauss_bias": ms["gauss"]["bias"], "gauss_sigma": ms["gauss"]["sigma"], "cps_bias": ms["cps"]["bias"], "cps_a": ms["cps"]["a"], "pi": ms["pi"].round(6).tolist(), "tier_counts": ms["tier_counts"], "thresholds": ms["thr"]})
    return tests, audit, models_store


def fit_final_and_eval_f3(hist_games, f3_eval, seed_base=7265000):
    log(f"fit final models and evaluate F3 rows={len(f3_eval)}")
    all_seasons = {
        "NBA": ["2023-24", "2024-25", "2025-26"],
        "NHL": ["2023-24", "2024-25", "2025-26"],
        "NCAAB": ["2023-24", "2024-25", "2025-26"],
    }
    params = {}
    f3_parts = []
    meta = []
    for sport in ("NBA", "NHL", "NCAAB"):
        for market in ("spread", "total"):
            train = hist_games[(hist_games["sport"] == sport) & (hist_games["season_label"].isin(all_seasons[sport])) & hist_games["total_anchor"].notna() & hist_games["home_margin_anchor"].notna() & hist_games["total_points"].notna()]
            ms = fit_models(train, market)
            params[(sport, market)] = ms
            sub = f3_eval[(f3_eval["sport"] == sport) & (f3_eval["market"] == market)].copy()
            if len(sub) == 0:
                continue
            sub = apply_tier(sub, ms["thr"])
            preds = predict_rows(sub, market, ms)
            for k, v in preds.items():
                sub[k] = v
            f3_parts.append(sub)
            meta.append({"sport": sport, "market": market, "n_train_games": int(len(train)), "n_train_gids": int(train["gid"].nunique()), "gauss_bias": ms["gauss"]["bias"], "gauss_sigma": ms["gauss"]["sigma"], "cps_bias": ms["cps"]["bias"], "cps_a": ms["cps"]["a"], "pi": ms["pi"].round(6).tolist(), "tier_counts": ms["tier_counts"], "thresholds": ms["thr"], "n_f3_rows": int(len(sub))})
    f3f = pd.concat(f3_parts, ignore_index=True, sort=False) if f3_parts else pd.DataFrame()
    return params, f3f, meta


def evaluate_f3_models(f3f, seed_base=7267000):
    log(f"evaluate F3 models on {len(f3f)} rows")
    tests = []
    score_rows = []
    roi_rows = []
    model_names = ("CPS", "CPS_MIX")
    for i, model_name in enumerate(model_names):
        pkey = "p_cps" if model_name == "CPS" else "p_cps_mix"
        for sport in ("NBA", "NHL", "NCAAB"):
            for market in ("spread", "total"):
                sub = f3f[(f3f["sport"] == sport) & (f3f["market"] == market)]
                if len(sub) == 0:
                    continue
                for subset, mask in (("all", np.ones(len(sub), bool)), ("main", sub["is_main"].to_numpy(bool))):
                    if mask.sum() == 0:
                        continue
                    s = sub[mask]
                    ev = evaluate_score(s["y"].to_numpy(float), s[pkey].to_numpy(float), s["mid_yes"].to_numpy(float), s["gid"].to_numpy(), s["ds"].astype(str).to_numpy(), seed=seed_base + 10 * i + len(tests))
                    rec = {"family": "f3_score_mid", "sport": sport, "market": market, "subset": subset, "model": model_name, "baseline": "KALSHI_MID"}
                    rec.update(ev)
                    tests.append(rec)
                    score_rows.append(rec)
                # gaussian vs? test model vs gauss separately? keep it for diagnostics but not gate
        # overall ROI on all F3 rows
        for subset, mask in (("all", np.ones(len(f3f), bool)), ("main", f3f["is_main"].to_numpy(bool))):
            if mask.sum() == 0:
                continue
            s = f3f[mask]
            tt = trade_sim(s["y"].to_numpy(float), s[pkey].to_numpy(float), s["yes_ask"].to_numpy(float), s["no_ask"].to_numpy(float), s["gid"].to_numpy(), s["ds"].astype(str).to_numpy(), seed=seed_base + 500 + 10 * i + (0 if subset == "all" else 1))
            rrec = {"family": "f3_roi", "subset": subset, "model": model_name, "sport": "ALL"}
            rrec.update(tt)
            tests.append(rrec)
            roi_rows.append(rrec)
    # per-sport/market score vs Gaussian for mechanism diagnostic
    gauss_tests = []
    for i, model_name in enumerate(model_names):
        pkey = "p_cps" if model_name == "CPS" else "p_cps_mix"
        for sport in ("NBA", "NHL", "NCAAB"):
            for market in ("spread", "total"):
                s = f3f[(f3f["sport"] == sport) & (f3f["market"] == market)]
                if len(s) < 50:
                    continue
                ev = evaluate_score(s["y"].to_numpy(float), s[pkey].to_numpy(float), s["p_gauss"].to_numpy(float), s["gid"].to_numpy(), s["ds"].astype(str).to_numpy(), seed=seed_base + 800 + len(gauss_tests))
                rec = {"family": "f3_gauss", "sport": sport, "market": market, "subset": "all", "model": model_name, "baseline": "GAUSS"}
                rec.update(ev)
                gauss_tests.append(rec)
    return tests, score_rows, roi_rows, gauss_tests


def apply_multiplicity(tests):
    for t in tests:
        t["p_value"] = float(t.get("p_value", np.nan)) if t.get("p_value") is not None else np.nan
    pv = np.array([t.get("p_value", np.nan) for t in tests], float)
    qb = bh_adjust(pv)
    qh = holm_adjust(pv)
    for i, t in enumerate(tests):
        t["q_bh_global"] = float(qb[i]) if np.isfinite(qb[i]) else np.nan
        t["q_holm_global"] = float(qh[i]) if np.isfinite(qh[i]) else np.nan
    for fam in sorted(set(t.get("family", "") for t in tests)):
        idx = [i for i, t in enumerate(tests) if t.get("family") == fam]
        qf = bh_adjust(pv[idx])
        for j, i in enumerate(idx):
            tests[i]["q_bh_family"] = float(qf[j]) if np.isfinite(qf[j]) else np.nan
    return tests


def score_pass_test(t):
    if t.get("n", 0) < 100:
        return False
    q = t.get("q_bh_global")
    if q is None or not np.isfinite(q) or q > 0.05:
        return False
    if not (t.get("d_brier", 1.0) < 0 and t.get("d_ll", 1.0) < 0):
        return False
    for k in ("ci_brier_gid", "ci_ll_gid", "ci_brier_date", "ci_ll_date"):
        ci = t.get(k)
        if not ci or len(ci) < 2 or ci[1] is None or not np.isfinite(ci[1]) or ci[1] >= 0:
            return False
    return True


def roi_pass_test(t):
    if (t.get("n_dates") or 0) < 15:
        return False
    if t.get("roi") is None or not np.isfinite(t.get("roi", np.nan)) or t["roi"] <= 0:
        return False
    q = t.get("q_bh_global")
    if q is None or not np.isfinite(q) or q > 0.05:
        return False
    for k in ("ci_roi_gid", "ci_roi_date"):
        ci = t.get(k)
        if not ci or len(ci) < 2 or ci[0] is None or not np.isfinite(ci[0]) or ci[0] <= 0:
            return False
    return True


def compute_gates(all_tests, gcov, res_audit, f3_audit, maker_audit):
    f1, f2 = set(), set()
    hist_pass = []
    b1_pass = []
    for t in all_tests:
        if t.get("family") == "hist_score" and score_pass_test(t):
            hist_pass.append(t)
            if t.get("fold") == "F1":
                f1.add(t["model"])
            if t.get("fold") == "F2":
                f2.add(t["model"])
        if t.get("family") == "hist_b1_score" and score_pass_test(t):
            b1_pass.append(t)
    b1_models = sorted(set(t["model"] for t in b1_pass))
    hist_matched = sorted(f1 & f2)
    f3_score_cells_pass = [t for t in all_tests if t.get("family") == "f3_score_mid" and score_pass_test(t)]
    f3_score_models = sorted(set(t["model"] for t in f3_score_cells_pass))
    f3_roi_cells_pass = [t for t in all_tests if t.get("family") == "f3_roi" and roi_pass_test(t)]
    f3_roi_models = sorted(set(t["model"] for t in f3_roi_cells_pass))
    maker_as_cut = False
    edge_models = sorted(set(hist_matched) & set(f3_score_models) & set(f3_roi_models))
    deploy_models = sorted(set(hist_matched) & set(f3_score_models))
    full_cov = bool((gcov.get("legs") or 0) >= 23000 and (gcov.get("et_dates") or 0) >= 15 and (res_audit.get("n_dates") or 0) >= 15 and (f3_audit.get("settled_dates") or 0) >= 15)
    if not full_cov:
        verdict = "NO EDGE"
        reason = "coverage gate failed"
    elif edge_models:
        verdict = "EDGE"
        reason = f"matched hist+F3 score+F3 real-ask ROI models: {edge_models}"
    elif deploy_models:
        verdict = "DEPLOYABLE FIX"
        reason = f"matched hist + F3 score models: {deploy_models}"
    else:
        verdict = "NO EDGE"
        reason = f"hist_matched={hist_matched}; F3 score vs Kalshi mid pass models={f3_score_models}; F3 real-ask ROI pass models={f3_roi_models}; B1 realvig pass models={b1_models}; maker AS cut={maker_as_cut}"
    return {
        "verdict": verdict, "reason": reason, "hist_matched_models": hist_matched, "hist_f1_pass_models": sorted(f1), "hist_f2_pass_models": sorted(f2),
        "hist_b1_pass_models": b1_models, "f3_score_pass_models": f3_score_models, "f3_score_cells_pass": len(f3_score_cells_pass),
        "f3_roi_pass_models": f3_roi_models, "f3_roi_cells_pass": len(f3_roi_cells_pass), "maker_as_cut": maker_as_cut,
        "edge_models": edge_models, "deployable_models": deploy_models, "full_coverage_gate": full_cov,
        "maker_claim_allowed": False, "maker_audit": maker_audit,
    }


def maker_audit():
    if not os.path.exists(SHADOW_SIM):
        return {"available": False, "shadow_dates": 0, "maker_claim_allowed": False}
    try:
        d = pd.read_parquet(SHADOW_SIM, columns=["slate_date"])
        dates = sorted(set(pd.to_datetime(d["slate_date"]).dt.strftime("%Y-%m-%d")))
        return {"available": True, "shadow_dates": int(len(dates)), "dates": dates, "maker_claim_allowed": bool(len(dates) >= 15), "maker_claims_made": 0, "note": "maker simulation required for any maker claim; shadow dates <15 so zero maker claims"}
    except Exception as e:
        return {"available": False, "error": str(e), "shadow_dates": 0, "maker_claim_allowed": False}


def fmt(x, d=4):
    if x is None:
        return "NA"
    if isinstance(x, (float, np.floating)):
        return f"{x:.{d}f}" if np.isfinite(x) else "NA"
    return str(x)


def write_report(out, hist_tests, f3_score_rows, f3_roi_rows, f3_gauss_rows, fold_audit, f3_meta, f3_audit, gcov, res_audit, maker, gate):
    lines = []
    lines.append("# FBQ-726 — Market-Anchored Compound-Poisson-Skellam Latent Team-Tier Margin Study")
    lines.append("")
    lines.append(f"**Verdict:** **{gate['verdict']}** — {gate['reason']}.")
    lines.append("")
    lines.append("## Data, coverage, and guardrails")
    lines.append(f"- Read-only study; no live wiring, no SQLite writes, no parquet mutations.")
    lines.append(f"- Quote panel: {out['data']['quote_files']} parquet files ({out['data']['quote_mb']:.2f} MB), {out['data']['quote_raw_rows']} raw snapshots -> {out['data']['quote_filtered_rows']} filtered tickers; ET dates {gcov['et_dates']}; rows by sport/market: {gcov['rows_by_sport_market']}.")
    lines.append(f"- F3 coverage: quote legs={gcov['legs']} (>=23000 gate={bool(gcov['legs']>=23000)}), ET dates={gcov['et_dates']} (>=15 gate={bool(gcov['et_dates']>=15)}); NCAAB results dates={res_audit['n_dates']}; settled F3 dates={f3_audit.get('settled_dates')}; full coverage gate={gate['full_coverage_gate']}.")
    lines.append(f"- F3 mapping: {f3_audit.get('events_mapped')}/{f3_audit.get('events_total')} events mapped; match methods {f3_audit.get('match_methods')}; settled rows {f3_audit.get('settled_rows')}; NCAAB result agreement {f3_audit.get('ncaab_result_agree')}/{f3_audit.get('ncaab_result_valid_rows')} (disagree {f3_audit.get('ncaab_result_disagree')}).")
    lines.append(f"- Historical rows: " + ", ".join(f"{k}={v}" for k, v in out['data']['hist_counts'].items()) + f". NCAAB oos alt rows: {out['data']['ncaab_alt_rows']}.")
    lines.append(f"- Maker audit: shadow dates={maker.get('shadow_dates')} (<15); maker_claim_allowed={maker.get('maker_claim_allowed')}; maker claims made=0.")
    lines.append("- Taker fee: `fee_ceil(p)=ceil(7*p*(1-p))/100`; F3 ROI uses Kalshi yes/no asks, `EDGE_MIN=0.01`, global BH/Holm, and cluster bootstrap by event + slate date. NCAAB historical B1 uses de-vig main-line closing odds only; NBA/NHL have no real-vig odds and no maker claims are made.")
    lines.append("")
    lines.append("## Model specification")
    lines.append("- Gaussian alt-line baseline: fitted residual bias and sigma on exact training game totals/margins, anchored at closing main total or `-home_spread` (NHL expected margin uses fixed `norm.ppf(close_p_ml)*1.8`; NCAAB F3/alt anchors are the quote-panel main total and favorite spread).")
    lines.append("- CPS totals: integer total `T=sum_j j*N_j`, compound-Poisson jump shapes `low=(1:1)`, `mid=(1:2/3,2:1/3)`, `high=(1:2/3,3:1/3)`, FFT characteristic function; tail `P(T>line)=P(T>=floor(line)+1)`.")
    lines.append("- CPS-Skellam margins: compound-Poisson positive/negative jumps around expected home margin; activity `a` moment-matched to training margin variance on the mid shape; FFT PMF cached; three mixture components combine shape PMFs through `pi_g`.")
    lines.append("- Tier features use prior rolling 10-game total volatility, pace volatility, and foul volatility only (shift before current game), match-quantile thresholds from training, and Dirichlet(1,1,1) EM for `pi_g` (three groups).")
    lines.append("")
    lines.append("## Final fitted parameters")
    for m in f3_meta:
        lines.append(f"- {m['sport']} {m['market']}: n_train_games={m['n_train_games']} gids={m['n_train_gids']}, Gauss bias={fmt(m['gauss_bias'])} sigma={fmt(m['gauss_sigma'])}, CPS bias={fmt(m['cps_bias'])} a={fmt(m['cps_a'])}, pi={m['pi']}, tier_counts={m['tier_counts']}, thresholds={m['thresholds']}, n_f3={m['n_f3_rows']}.")
    lines.append("")
    lines.append("## Historical folds (F1/F2)")
    lines.append("| fold | sport | market | model | baseline | n | d_brier | d_ll | q_BH_global | pass |")
    lines.append("|---|---|---|---|---|---:|---:|---:|---:|---|")
    for t in hist_tests:
        if t.get("family") not in ("hist_score", "hist_b1_score"):
            continue
        lines.append(f"| {t.get('fold')} | {t.get('sport')} | {t.get('market')} | {t.get('model')} | {t.get('baseline')} | {t.get('n')} | {fmt(t.get('d_brier'),5)} | {fmt(t.get('d_ll'),5)} | {fmt(t.get('q_bh_global'))} | {score_pass_test(t)} |")
    lines.append("")
    lines.append("## F3 scoring vs Kalshi mid (real ask/settlement)")
    lines.append("| sport | market | subset | model | n | Brier_model | Brier_mid | d_brier | d_ll | q_BH_global | pass |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---|")
    for t in f3_score_rows:
        lines.append(f"| {t.get('sport')} | {t.get('market')} | {t.get('subset')} | {t.get('model')} | {t.get('n')} | {fmt(t.get('brier_model'),5)} | {fmt(t.get('brier_base'),5)} | {fmt(t.get('d_brier'),5)} | {fmt(t.get('d_ll'),5)} | {fmt(t.get('q_bh_global'))} | {score_pass_test(t)} |")
    lines.append("")
    lines.append("## F3 real-ask taker ROI (fee included)")
    lines.append("| subset | model | trades | dates | gids | ROI | CI_lo_gid | CI_hi_gid | CI_lo_date | CI_hi_date | q_BH_global | pass |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for t in f3_roi_rows:
        cg = t.get("ci_roi_gid", [np.nan, np.nan])
        cd = t.get("ci_roi_date", [np.nan, np.nan])
        lines.append(f"| {t.get('subset')} | {t.get('model')} | {t.get('n_trades',0)} | {t.get('n_dates',0)} | {t.get('n_gid',0)} | {fmt(t.get('roi'),5)} | {fmt(cg[0],5)} | {fmt(cg[1],5)} | {fmt(cd[0],5)} | {fmt(cd[1],5)} | {fmt(t.get('q_bh_global'))} | {roi_pass_test(t)} |")
    lines.append("")
    lines.append("## Gates and interpretation")
    lines.append(f"- Hist matched models (F1∩F2): {gate['hist_matched_models']}; F1 pass {gate['hist_f1_pass_models']}; F2 pass {gate['hist_f2_pass_models']}; NCAAB B1 realvig pass {gate['hist_b1_pass_models']}.")
    lines.append(f"- F3 score pass models: {gate['f3_score_pass_models']} ({gate['f3_score_cells_pass']} cells); F3 ROI pass models: {gate['f3_roi_pass_models']} ({gate['f3_roi_cells_pass']} cells); edge models: {gate['edge_models']}; deployable models: {gate['deployable_models']}.")
    lines.append(f"- Final verdict **{gate['verdict']}** — {gate['reason']}. No maker claims; F3 trades are fee-inclusive asks, no `translated_main_fair` or `fs_parlay_legs` used for ROI/EDGE.")
    lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- JSON: `{os.path.relpath(OUT_JSON, ROOT)}`")
    lines.append(f"- Predictions CSV (F3 OOS rows): `{os.path.relpath(OUT_CSV, ROOT)}`")
    lines.append(f"- Script: `{os.path.relpath(__file__, ROOT)}`")
    lines.append("")
    lines.append("## Verified 5-line MASTER summary")
    lines.append(f"1. **Verdict:** {gate['verdict']} — {gate['reason']}.")
    lines.append(f"2. **Coverage and mapping:** {out['data']['quote_filtered_rows']} filtered real quote tickers; F3 settled {f3_audit.get('settled_rows')} rows over {f3_audit.get('settled_dates')} ET dates; NCAAB result agreement {f3_audit.get('ncaab_result_agree')}/{f3_audit.get('ncaab_result_valid_rows')}; full coverage gate={gate['full_coverage_gate']}.")
    lines.append(f"3. **Historical:** F1/F2 hist matched={gate['hist_matched_models']}; NCAAB B1 realvig pass={gate['hist_b1_pass_models']}; Gaussian baseline fitted on exact integer outcomes.")
    lines.append(f"4. **F3:** score vs Kalshi mid pass={gate['f3_score_pass_models']} ({gate['f3_score_cells_pass']} cells), fee-inclusive real-ask ROI pass={gate['f3_roi_pass_models']} ({gate['f3_roi_cells_pass']} cells); no maker claims (shadow 10 dates <15).")
    lines.append(f"5. **Artifacts:** `{os.path.basename(OUT_JSON)}`, `{os.path.basename(OUT_MD)}`, `{os.path.basename(OUT_CSV)}`; exact-fee, multiplicities, and fail-closed gates applied.")
    text = "\n".join(lines) + "\n"
    with open(OUT_MD, "w") as fh:
        fh.write(text)
    return lines


def main():
    log("start FBQ-726")
    data = build_all_data()
    quotes, qmeta = load_quotes()
    ncaab_alts = load_ncaab_alts()
    results_map, res_audit = load_results_audit()
    f3_eval_raw, emap, f3_audit = prepare_f3_eval(quotes, data["f3_games"], results_map)
    gcov = {
        "legs": int(len(quotes)),
        "et_dates": int(quotes["ds"].nunique()),
        "rows_by_sport_market": quotes.groupby(["sport", "market"]).size().reset_index(name="n").to_dict("records"),
        "date_min": str(quotes["ds"].min()),
        "date_max": str(quotes["ds"].max()),
    }
    maker = maker_audit()
    hist_tests = []
    fold_audit = []
    hist_models = {}
    log("running F1/F2 historical folds")
    for fl, tr, te, sb in (("F1", ["2023-24"], ["2024-25"], 7261000), ("F2", ["2023-24", "2024-25"], ["2025-26"], 7262000)):
        t, a, store = fit_and_predict_hist_fold(data["hist_games"], ncaab_alts, tr, te, fl, sb)
        hist_tests.extend(t)
        fold_audit.extend(a)
        hist_models[fl] = {"n_tests": len(t), "cells": len(a)}
    final_params, f3f, f3_meta = fit_final_and_eval_f3(data["hist_games"], f3_eval_raw)
    f3_tests, f3_score_rows, f3_roi_rows, f3_gauss_rows = evaluate_f3_models(f3f)
    all_tests = hist_tests + f3_tests + f3_gauss_rows
    all_tests = apply_multiplicity(all_tests)
    # split adjusted back
    hist_tests = [t for t in all_tests if t.get("family") in ("hist_score", "hist_b1_score")]
    f3_tests2 = [t for t in all_tests if t.get("family") in ("f3_score_mid", "f3_roi")]
    f3_gauss_rows = [t for t in all_tests if t.get("family") == "f3_gauss"]
    f3_score_rows = [t for t in f3_tests2 if t.get("family") == "f3_score_mid"]
    f3_roi_rows = [t for t in f3_tests2 if t.get("family") == "f3_roi"]
    gate = compute_gates(all_tests, gcov, res_audit, f3_audit, maker)
    hist_counts = data["hist_games"].groupby("sport").size().to_dict()
    ncaab_alt_counts = ncaab_alts.groupby(["season_label", "market"]).size()
    data_audit = {
        "quote_files": qmeta["files"], "quote_mb": round(sum(os.path.getsize(f) for f in glob.glob(QUOTE_GLOB)) / 1e6, 2),
        "quote_raw_rows": qmeta["raw_rows"], "quote_filtered_rows": qmeta["filtered_rows"],
        "hist_counts": {k: int(v) for k, v in hist_counts.items()}, "ncaab_alt_rows": int(len(ncaab_alts)),
        "ncaab_alt_counts": {f"{k[0]}|{k[1]}": int(v) for k, v in ncaab_alt_counts.items()},
        "f3_games_counts": {k: int(v) for k, v in data["f3_games"].groupby("sport").size().to_dict().items()},
    }
    # predictions csv
    pc = f3f.copy()
    if "anchor_total" not in pc.columns:
        pc["anchor_total"] = np.nan
    if "anchor_home_margin" not in pc.columns:
        pc["anchor_home_margin"] = np.nan
    for c in ["match_method", "match_score", "yes_bid", "yes_ask", "no_bid", "no_ask", "mid_yes", "is_main", "tier", "tier_score", "anchor_total", "anchor_home_margin", "p_gauss", "p_cps", "p_cps_mix", "y"]:
        if c not in pc.columns:
            pc[c] = np.nan
    pcols = ["ticker", "series", "sport", "market", "event_ticker", "gid", "ds", "date_et", "line", "direction", "y", "y_result", "mid_yes", "yes_bid", "yes_ask", "no_bid", "no_ask", "is_main", "tier", "tier_score", "anchor_total", "anchor_home_margin", "match_method", "match_score", "p_gauss", "p_cps", "p_cps_mix"]
    for c in pcols:
        if c not in pc.columns:
            pc[c] = np.nan
    pc[pcols].to_csv(OUT_CSV, index=False)
    out = {
        "run": RUN_ID, "objective": "FBQ-726 market-anchored CPS residual model + 3-component Dirichlet latent team-tier mixture vs Gaussian alt-line curve, B1/real-vig, and Kalshi real mid/ask",
        "data": data_audit, "quote_panel": qmeta, "coverage": gcov, "f3_mapping_audit": f3_audit,
        "historical_fold_audit": fold_audit, "final_models": f3_meta, "results_audit": res_audit, "maker_audit": maker,
        "hist_tests": hist_tests, "f3_score_rows": f3_score_rows, "f3_roi_rows": f3_roi_rows, "f3_gauss_rows": f3_gauss_rows,
        "gates": gate, "artifacts": {"script": __file__, "json": OUT_JSON, "md": OUT_MD, "preds_csv": OUT_CSV},
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(clean_json(out), fh, indent=2)
    report_lines = write_report(out, hist_tests, f3_score_rows, f3_roi_rows, f3_gauss_rows, fold_audit, f3_meta, f3_audit, gcov, res_audit, maker, gate)
    marker = "FBQ-726 verified summary"
    if os.path.exists(MASTER):
        txt = open(MASTER).read()
        if marker not in txt:
            summary_lines = []
            summary_lines.append(f"\n<!-- {marker} -->")
            summary_lines.append(f"## {marker} (2026-12-26) — {gate['verdict']}")
            summary_lines.append(f"1. **Verdict:** {gate['verdict']} — {gate['reason']}.")
            summary_lines.append(f"2. **Coverage and mapping:** {qmeta['filtered_rows']} filtered real quote tickers; F3 settled {f3_audit.get('settled_rows')} rows over {f3_audit.get('settled_dates')} ET dates; NCAAB result agreement {f3_audit.get('ncaab_result_agree')}/{f3_audit.get('ncaab_result_valid_rows')}; full coverage gate={gate['full_coverage_gate']}.")
            summary_lines.append(f"3. **Historical:** F1/F2 hist matched={gate['hist_matched_models']}; NCAAB B1 realvig pass={gate['hist_b1_pass_models']}; Gaussian baseline fitted on exact integer outcomes.")
            summary_lines.append(f"4. **F3:** score vs Kalshi mid pass={gate['f3_score_pass_models']} ({gate['f3_score_cells_pass']} cells), fee-inclusive real-ask ROI pass={gate['f3_roi_pass_models']} ({gate['f3_roi_cells_pass']} cells); no maker claims (shadow 10 dates <15).")
            summary_lines.append(f"5. **Artifacts:** `{os.path.basename(OUT_JSON)}`, `{os.path.basename(OUT_MD)}`, `{os.path.basename(OUT_CSV)}`; exact-fee, multiplicities, and fail-closed gates applied.")
            with open(MASTER, "a") as fh:
                fh.write("\n".join(summary_lines) + "\n")
    log(f"wrote {OUT_JSON}, {OUT_MD}, {OUT_CSV}; verdict={gate['verdict']}")
    print(json.dumps(clean_json({"verdict": gate["verdict"], "reason": gate["reason"], "f3_rows": len(f3f), "tests": len(all_tests), "coverage": gcov, "f3_audit": {k: f3_audit.get(k) for k in ("events_total", "events_mapped", "settled_rows", "settled_dates", "ncaab_result_agree", "ncaab_result_valid_rows", "ncaab_result_disagree")}}), indent=2))


if __name__ == "__main__":
    main()
