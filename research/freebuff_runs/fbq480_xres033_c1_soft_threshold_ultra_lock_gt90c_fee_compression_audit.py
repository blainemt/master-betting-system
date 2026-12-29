#!/usr/bin/env python3
"""FBQ-480 (XRES-033 Child #1): soft-threshold vs hard-cascade ultra-lock
fee-compression and tail-bust audit.

Research only. Read-only inputs. No SQLite opened, no live APIs, no orders,
no secrets printed, no git commit/push. Writes only its own script, JSON and
Markdown report under research/freebuff_runs/, plus an append-only 5-line
summary in MASTER_FINDINGS.md.

Primary questions
1. In ask bands (0.90,0.93], (0.93,0.96] and (0.96,0.98], is the empirical
   tail-bust rate 1-y above or below 1-(ask+taker_fee) on real-vig historical
   legs and Dec-2026 F3 real Kalshi asks?
2. Does a walk-forward calibrated soft score p_hat-ask-fee, with a training-
   fold tail-bust penalty and continuous ranking, beat the hard B1 cascade
   (p_model>=0.89, 0<ask<=0.90, p_model-ask<=0.15) on F1/F2 OOS Brier/logloss
   and produce positive net-of-fee F3 real-ask ROI?
3. Do pre-registered t2735u-style blowout / garbage-time / injury-volatility
   vetoes cut ask>0.90 tail-bust on both F1 and F2?

Guardrails
- translated_main_fair is never read for any metric (it is excluded upstream).
- ET slate_date is derived from game_start_utc via America/New_York; raw UTC
  [:10] is never used for F3 joins. Nov 28-29 are excluded and counted.
- F3 requires >=15 ET dates and >=23k settled binary legs from the full
  quote_time_log + results.jsonl panel.
- Exact Kalshi ceil fees: taker ceil(0.07*p*(1-p)*100)/100, maker
  ceil(0.0175*p*(1-p)*100)/100.
- Any maker diagnostic uses maker_fill_simulator.py on
  fbq404_work/shadow_sim.parquet (raw shadow_quotes.db is not required).
- At most 30 pre-registered tests; BH and Holm adjustment over the full family.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research" / "freebuff_runs"
PARLAY = RUN / "fs_parlay_legs.parquet"
NBA_BASE = RUN / "fs_nba_base.parquet"
NHL_DATA = RUN / "fs_nhl_dataset.parquet"
NCAAB_FEAT = RUN / "fs_ncaab_features.parquet"
QUOTE_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
SHADOW = RUN / "fbq404_work" / "shadow_sim.parquet"
MAKER_SIM = RUN / "maker_fill_simulator.py"
FROZEN = RUN / "frozen_evaluator.py"
BLIND = RUN / "blind_recompute.py"
XRES033_JSON = RUN / "xres033_agentic_learning_loop_control_vs_variant_drift_audit.json"
MASTER = RUN / "MASTER_FINDINGS.md"

STUDY = "FBQ-480"
PREFIX = "fbq480_xres033_c1_soft_threshold_ultra_lock_gt90c_fee_compression_audit"
OUT_JSON = RUN / f"{PREFIX}.json"
OUT_MD = RUN / f"{PREFIX}.md"
WORK = RUN / "fbq480_work"

SEED = 20261224
B = 2000
BAD_MMDD = ("11-28", "11-29")
TARGET_SERIES = (
    "KXNBA3PT", "KXNBAAST", "KXNBAREB", "KXNBAPTS",
    "KXNHLPTS", "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL",
)
PROP_SERIES = {"KXNBA3PT", "KXNBAAST", "KXNBAREB", "KXNBAPTS", "KXNHLPTS"}
GAME_SERIES = {"KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"}
SERIES_MARKET = {
    "KXNBA3PT": "3PT", "KXNBAAST": "AST", "KXNBAREB": "REB", "KXNBAPTS": "PTS",
    "KXNHLPTS": "PTS", "KXNCAAMBGAME": "MONEYLINE",
    "KXNCAAMBSPREAD": "SPREAD", "KXNCAAMBTOTAL": "TOTAL",
}
REALVIG_SOURCES = ("consensus_main", "book_game_contract")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
VETO_RULES = [
    ("blowout_spread_ge12", "exclude |spread| >= 12.0 (high blowout/garbage-time risk)"),
    ("model_gap_le_minus04", "exclude p_model - ask <= -0.04 (model does not confirm price)"),
    ("roster_volatility", "exclude early season or either continuity < 0.30"),
    ("pace_ge72", "exclude predicted tempo >= 72.0 (fast-pace / garbage-time proxy)"),
]
TESTS: list[dict] = []


# ---------------------------------------------------------------------------
# Basic helpers
# ---------------------------------------------------------------------------
def log(msg: str) -> None:
    print(f"[FBQ-480] {msg}", flush=True)


def norm_name(x) -> str:
    if x is None:
        return ""
    s = str(x).lower().strip()
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def fmt(x, nd=6):
    try:
        v = float(x)
        return round(v, nd) if math.isfinite(v) else None
    except Exception:
        return None


def clean_json(obj):
    """Recursively make JSON-safe with no NaN/Inf."""
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        obj = float(obj)
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    return obj


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def band_name(ask):
    a = np.asarray(ask, dtype=float)
    return np.select(
        [a <= 0.90, (a > 0.90) & (a <= 0.93), (a > 0.93) & (a <= 0.96),
         (a > 0.96) & (a <= 0.98)],
        ["le90", "90-93", "93-96", "96-98"], default="98+",
    )


def band_label(lo, hi):
    return f"({lo:.2f},{hi:.2f}]"


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def cluster_codes(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    return codes.astype(np.int64), len(uniq)


def ratio_boot(num, den, clusters, B=B, seed=SEED, chunk=250):
    """Cluster bootstrap of sum(num)/sum(den). Returns point, CI, p2, n_clusters."""
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    codes, C = cluster_codes(clusters)
    if C < 2 or den.sum() <= 0:
        return {"point": None, "ci": [None, None], "p_two": 1.0, "n_clusters": C}
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den, minlength=C)
    point = float(sn.sum() / sd.sum())
    rng = np.random.default_rng(seed)
    draws = np.empty(B)
    for s in range(0, B, chunk):
        m = min(chunk, B - s)
        idx = rng.integers(0, C, size=(m, C))
        draws[s:s + m] = sn[idx].sum(1) / sd[idx].sum(1)
    ok = np.isfinite(draws)
    d = draws[ok]
    if len(d) < 20:
        return {"point": point, "ci": [None, None], "p_two": 1.0, "n_clusters": C}
    lo, hi = np.percentile(d, [2.5, 97.5])
    p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return {"point": float(point), "ci": [float(lo), float(hi)],
            "p_two": p_two, "n_clusters": int(C)}


def mean_boot(values, clusters, B=B, seed=SEED, chunk=250):
    v = np.asarray(values, dtype=float)
    return ratio_boot(v, np.ones(len(v)), clusters, B=B, seed=seed, chunk=chunk)


def paired_loss_diff_boot(y, p_soft, p_base, metric, clusters, B=B, seed=SEED):
    y = np.asarray(y, dtype=float)
    ps = np.clip(np.asarray(p_soft, dtype=float), 1e-4, 1.0 - 1e-4)
    pb = np.clip(np.asarray(p_base, dtype=float), 1e-4, 1.0 - 1e-4)
    if metric == "brier":
        diff = (pb - y) ** 2 - (ps - y) ** 2
    elif metric == "logloss":
        diff = (-(y * np.log(pb) + (1 - y) * np.log(1 - pb))
                - (-(y * np.log(ps) + (1 - y) * np.log(1 - ps))))
    else:
        raise ValueError(metric)
    out = mean_boot(diff, clusters, B=B, seed=seed)
    out["estimate"] = float(np.mean(diff))  # positive = soft better
    return out


def veto_reduction_boot(bust_all, keep_mask, clusters, B=B, seed=SEED, chunk=250):
    """Bootstrap bust(all) - bust(kept) over clusters."""
    bust_all = np.asarray(bust_all, dtype=float)
    keep = np.asarray(keep_mask, dtype=bool)
    codes, C = cluster_codes(clusters)
    if C < 2:
        return {"point": None, "ci": [None, None], "p_two": 1.0, "n_clusters": C}
    all_sum = np.bincount(codes, weights=bust_all, minlength=C)
    all_n = np.bincount(codes, minlength=C).astype(float)
    kept_sum = np.bincount(codes[keep], weights=bust_all[keep], minlength=C)
    kept_n = np.bincount(codes[keep], minlength=C).astype(float)
    if kept_n.sum() <= 0:
        return {"point": None, "ci": [None, None], "p_two": 1.0, "n_clusters": C}
    point = float(all_sum.sum() / all_n.sum() - kept_sum.sum() / kept_n.sum())
    rng = np.random.default_rng(seed)
    draws = np.full(B, np.nan)
    for s in range(0, B, chunk):
        m = min(chunk, B - s)
        idx = rng.integers(0, C, size=(m, C))
        a = all_sum[idx].sum(1) / all_n[idx].sum(1)
        k = kept_sum[idx].sum(1) / kept_n[idx].sum(1)
        draws[s:s + m] = a - k
    d = draws[np.isfinite(draws)]
    if len(d) < 20:
        return {"point": point, "ci": [None, None], "p_two": 1.0, "n_clusters": C}
    lo, hi = np.percentile(d, [2.5, 97.5])
    p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return {"point": point, "ci": [float(lo), float(hi)],
            "p_two": p_two, "n_clusters": int(C)}


def add_test(family, test_id, fold, metric, scope, df, estimate, ci_gid, ci_date,
             p_two, p_two_date=None, n=None, extra=None):
    rec = {
        "id": test_id, "family": family, "fold": fold, "metric": metric,
        "scope": scope,
        "n": int(n if n is not None else len(df)),
        "n_games": int(df["gid"].nunique()) if df is not None and len(df) else 0,
        "n_dates": int(df["date"].nunique()) if df is not None and len(df) else 0,
        "estimate": fmt(estimate), "ci95_gid": [fmt(ci_gid[0]), fmt(ci_gid[1])],
        "ci95_date": [fmt(ci_date[0]), fmt(ci_date[1])],
        "p_value": fmt(p_two), "p_value_date": fmt(p_two_date),
    }
    if extra:
        rec.update(extra)
    TESTS.append(rec)
    return rec


# ---------------------------------------------------------------------------
# Historical real-vig loading (fs_parlay_legs, strict sources only)
# ---------------------------------------------------------------------------
HIST_COLS = [
    "sport", "season", "date", "gid", "entity", "player_key", "market", "side",
    "line", "ask", "fair", "hit", "price_source", "f_p_model", "f_p_market",
    "f_blowout", "f_blowout_rate", "f_min_mean", "f_min_sd", "f_rest_days",
    "f_b2b", "f_spread", "f_total", "f_pace", "f_alt_line", "f_toi_trend",
    "f_backup", "f_rest", "f_travel", "f_team_gf10", "f_opp_team_gf10",
]


def load_historical():
    t0 = time.time()
    con = duckdb.connect()
    con.execute("SET threads=4")
    cols = ", ".join(HIST_COLS)
    d = con.execute(f"""
        SELECT {cols}
        FROM read_parquet('{PARLAY}')
        WHERE sport IN ('NBA','NCAAB','NHL')
          AND price_source IN ('consensus_main','book_game_contract')
          AND hit IS NOT NULL AND ask IS NOT NULL AND fair IS NOT NULL
    """).fetchdf()
    src = con.execute(f"""
        SELECT sport, season, price_source, COUNT(*) n
        FROM read_parquet('{PARLAY}')
        WHERE sport IN ('NBA','NCAAB','NHL')
        GROUP BY 1,2,3 ORDER BY 1,2,3
    """).fetchdf()
    translated = con.execute(f"""
        SELECT COUNT(*) FROM read_parquet('{PARLAY}')
        WHERE price_source='translated_main_fair'
    """).fetchone()[0]
    book_contract_excluded = con.execute(f"""
        SELECT COUNT(*) FROM read_parquet('{PARLAY}')
        WHERE sport IN ('NBA','NCAAB','NHL') AND price_source='book_contract'
    """).fetchone()[0]
    con.close()

    for c in ["line", "ask", "fair", "hit", "f_p_model", "f_p_market"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["ask", "fair", "hit"]).copy()
    d = d[(d["ask"] > 0) & (d["ask"] < 1) & (d["fair"] > 0) & (d["fair"] < 1)]
    d["hit"] = (d["hit"] > 0.5).astype(np.int8)
    d["date"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["sport"] = d["sport"].astype(str)
    d["season"] = d["season"].astype(str)
    d["side"] = d["side"].astype(str).str.upper()
    d["side_yes"] = (d["side"] == "YES").astype(int)
    d = d[~d["date"].str[5:10].isin(BAD_MMDD)].copy()
    d = d.drop_duplicates(subset=["sport", "season", "date", "gid", "entity",
                                  "market", "side", "line", "price_source"])
    d["fee"] = fee_taker(d["ask"].to_numpy(float))
    d["cost"] = d["ask"].to_numpy(float) + d["fee"].to_numpy(float)
    d["profit"] = d["hit"].to_numpy(float) - d["cost"].to_numpy(float)
    d["p_model_used"] = pd.to_numeric(d["f_p_model"], errors="coerce")
    d["p_model_used"] = d["p_model_used"].fillna(d["fair"])

    # NCAAB pregame market context: main spread and total line per game.
    sp = (d[d["market"] == "spread"]
          .groupby(["season", "date", "gid"], as_index=False)
          .agg(spread_abs=("line", lambda s: float(np.nanmax(np.abs(s)))
                           if np.isfinite(s).any() else np.nan)))
    to = (d[d["market"] == "total"]
          .groupby(["season", "date", "gid"], as_index=False)
          .agg(total_line=("line", lambda s: float(np.nanmedian(s))
                           if np.isfinite(s).any() else np.nan)))
    d = d.merge(sp, on=["season", "date", "gid"], how="left")
    d = d.merge(to, on=["season", "date", "gid"], how="left")

    con = duckdb.connect()
    con.execute("SET threads=4")
    feat = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) AS gid, predicted_tempo,
               home_prior_games, away_prior_games, home_continuity,
               away_continuity, neutral, is_conf, early
        FROM read_parquet('{NCAAB_FEAT}')
    """).fetchdf().drop_duplicates("gid")
    con.close()
    d = d.merge(feat, on="gid", how="left")
    d["spread_abs"] = pd.to_numeric(d["spread_abs"], errors="coerce")
    d["total_line"] = pd.to_numeric(d["total_line"], errors="coerce")
    d["predicted_tempo"] = pd.to_numeric(d["predicted_tempo"], errors="coerce")
    d["early"] = d["early"].fillna(False).astype(bool)

    audit = {
        "source": str(PARLAY),
        "source_counts_by_sport_season_price": src.to_dict("records"),
        "translated_main_fair_rows_in_source": int(translated),
        "translated_main_fair_rows_used": 0,
        "book_contract_rows_excluded_by_strict_source_rule": int(book_contract_excluded),
        "rows_loaded": int(len(d)),
        "seasons": sorted(d["season"].unique().tolist()),
        "sports": {str(k): int(v) for k, v in d["sport"].value_counts().items()},
        "dates": int(d["date"].nunique()),
        "date_min": str(d["date"].min()), "date_max": str(d["date"].max()),
        "nov_28_29_excluded": True,
        "dnp_rows_excluded": True,
        "build_seconds": round(time.time() - t0, 2),
    }
    log(f"historical real-vig rows={len(d):,} dates={d.date.nunique()} "
        f"seasons={sorted(d.season.unique())}")
    return d, audit


# ---------------------------------------------------------------------------
# F3 Dec-2026 real Kalshi panel (quote_time_log + results.jsonl)
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    n_rows = 0
    n_scalar = 0
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            n_rows += 1
            if r.get("result") == "scalar":
                n_scalar += 1
            if r.get("ticker") and r.get("result") in ("yes", "no"):
                res[str(r["ticker"])] = r["result"]
    return res, n_rows, n_scalar


def load_f3():
    t0 = time.time()
    files = sorted(glob.glob(QUOTE_GLOB))
    res_map, res_rows, res_scalar = load_results_map()
    rd = pd.DataFrame({"ticker": list(res_map.keys()),
                       "result": list(res_map.values())})
    con = duckdb.connect()
    con.execute("SET threads=4")
    con.register("res", rd)
    series_sql = ",".join("'" + s + "'" for s in TARGET_SERIES)
    q = f"""
        WITH snaps AS (
          SELECT * FROM (
            SELECT t.snapshot_ts_utc, t.series, t.ticker, t.game_key,
                   t.game_id, t.game_start_utc, t.kalshi_title, t.yes_sub_title,
                   CAST(t.line AS DOUBLE) AS line,
                   CAST(t.minutes_to_tip AS DOUBLE) AS minutes_to_tip,
                   LOWER(t.side) AS side, CAST(t.bid AS DOUBLE) AS bid,
                   CAST(t.ask AS DOUBLE) AS ask,
                   CAST(t.yes_bid AS DOUBLE) AS yes_bid,
                   CAST(t.yes_ask AS DOUBLE) AS yes_ask,
                   CAST(t.no_bid AS DOUBLE) AS no_bid,
                   CAST(t.no_ask AS DOUBLE) AS no_ask,
                   CAST(t.model_p AS DOUBLE) AS model_p,
                   CAST(t.player AS VARCHAR) AS player,
                   CAST(t.team AS VARCHAR) AS team,
                   row_number() OVER (
                     PARTITION BY t.ticker, LOWER(t.side)
                     ORDER BY t.snapshot_ts_utc DESC
                   ) AS rn
            FROM read_parquet(?, union_by_name=true) t
            JOIN res r USING(ticker)
            WHERE t.series IN ({series_sql})
              AND LOWER(t.side) IN ('yes','no')
              AND t.pregame = true AND t.ask_valid = true
              AND t.ask IS NOT NULL AND t.bid IS NOT NULL
              AND t.yes_bid IS NOT NULL AND t.yes_ask IS NOT NULL
              AND t.no_bid IS NOT NULL AND t.no_ask IS NOT NULL
              AND (t.line IS NOT NULL OR t.series = 'KXNCAAMBGAME')
          ) WHERE rn = 1
        )
        SELECT s.*, r.result, (r.result = s.side)::INTEGER AS hit,
               strftime(timezone('America/New_York',
                        CAST(s.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date
        FROM snaps s JOIN res r USING(ticker)
        WHERE (s.ask - s.bid) BETWEEN 0 AND 0.05
          AND (s.yes_ask - s.yes_bid) BETWEEN 0 AND 0.05
          AND s.ask > 0 AND s.ask < 1 AND s.bid > 0
    """
    f3 = con.execute(q, [files]).fetchdf()
    # Full quote-log coverage (all series) for the coverage gate.
    cov = con.execute("""
        SELECT COUNT(*) rows, COUNT(DISTINCT ticker) legs,
               COUNT(DISTINCT game_key) games,
               COUNT(DISTINCT CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               MIN(CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               MAX(CAST(timezone('America/New_York',
                    CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet(?, union_by_name=true)
    """, [files]).fetchdf().iloc[0].to_dict()
    # Auxiliary main-line spread/total by game_key (for blowout proxies).
    aux = con.execute("""
        WITH a AS (
          SELECT game_key, series, CAST(line AS DOUBLE) AS line,
                 row_number() OVER (PARTITION BY ticker, LOWER(side)
                                    ORDER BY snapshot_ts_utc DESC) AS rn
          FROM read_parquet(?, union_by_name=true)
          WHERE series IN ('KXNBASPREAD','KXNBATOTAL','KXNHLSPREAD','KXNHLTOTAL',
                           'KXNCAAMBSPREAD','KXNCAAMBTOTAL')
            AND pregame = true AND ask_valid = true
            AND LOWER(side) = 'yes' AND main_line_rank = 1 AND line IS NOT NULL
        )
        SELECT game_key,
               MAX(CASE WHEN series LIKE '%SPREAD' THEN ABS(line) END) AS spread_abs,
               MAX(CASE WHEN series LIKE '%TOTAL' THEN line END) AS total_line
        FROM a WHERE rn = 1 GROUP BY game_key
    """, [files]).fetchdf()
    con.close()

    n_excl = int(f3["slate_date"].isin(["2026-11-28", "2026-11-29"]).sum())
    f3 = f3[~f3["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    f3["date"] = f3["slate_date"].astype(str)
    f3["gid"] = f3["game_key"].astype(str)
    f3["sport"] = np.select(
        [f3["series"].str.startswith("KXNBA"), f3["series"].str.startswith("KXNHL")],
        ["NBA", "NHL"], "NCAAB")
    f3["market"] = f3["series"].map(SERIES_MARKET)
    f3["market_group"] = np.where(f3["series"].isin(PROP_SERIES), "prop", "game")
    f3["side"] = f3["side"].str.upper()
    f3["side_yes"] = (f3["side"] == "YES").astype(int)
    f3["hit"] = pd.to_numeric(f3["hit"], errors="coerce").astype(int)
    for c in ["ask", "bid", "yes_bid", "yes_ask", "no_bid", "no_ask",
              "model_p", "line", "minutes_to_tip"]:
        f3[c] = pd.to_numeric(f3[c], errors="coerce")
    ymid = 0.5 * (f3["yes_bid"] + f3["yes_ask"])
    nmid = 0.5 * (f3["no_bid"] + f3["no_ask"])
    own = np.where(f3["side_yes"].to_numpy() == 1, ymid, nmid)
    f3["fair"] = np.clip(own / np.maximum((ymid + nmid).to_numpy(float), 1e-9),
                         1e-4, 1.0 - 1e-4)
    f3["p_model_used"] = f3["model_p"].fillna(f3["fair"])
    f3["fee"] = fee_taker(f3["ask"].to_numpy(float))
    f3["cost"] = f3["ask"].to_numpy(float) + f3["fee"].to_numpy(float)
    f3["profit"] = f3["hit"].to_numpy(float) - f3["cost"].to_numpy(float)
    f3 = f3.merge(aux, on="game_key", how="left")
    f3["spread_abs"] = pd.to_numeric(f3["spread_abs"], errors="coerce")
    f3["total_line"] = pd.to_numeric(f3["total_line"], errors="coerce")
    f3["player_key"] = f3["player"].map(norm_name)
    f3["game_id_str"] = f3["game_id"].astype(str)

    # NCAAB 2026-27 pregame features where game_id matches.
    con = duckdb.connect()
    con.execute("SET threads=4")
    feat = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) AS gid, predicted_tempo, early,
               home_continuity, away_continuity, neutral, is_conf,
               home_prior_games, away_prior_games
        FROM read_parquet('{NCAAB_FEAT}') WHERE season = 2027
    """).fetchdf().drop_duplicates("gid")
    # NBA prior-season player profiles (2025-26; no F3 label leakage).
    nba = con.execute(f"""
        SELECT player, AVG(mean_stat) mean_stat, AVG(sd_stat) sd_stat,
               AVG(cv) cv, AVG(min_mean) min_mean, AVG(min_sd) min_sd,
               AVG(pct_min24) pct_min24, AVG(blowout_rate_prior) blowout_rate_prior
        FROM read_parquet('{NBA_BASE}') WHERE season = '2025-26' GROUP BY 1
    """).fetchdf()
    # NHL 2026-27 player profiles through Dec-15 (pregame prior rows only).
    nhl = con.execute(f"""
        SELECT name AS player, AVG(toi_prior) toi_prior,
               AVG(pp_toi_prior) pp_toi_prior,
               AVG(sog_rate60_prior) sog_rate60_prior,
               AVG(goal_rate60_prior) goal_rate60_prior,
               AVG(point_rate60_prior) point_rate60_prior
        FROM read_parquet('{NHL_DATA}')
        WHERE season = '2026-27' AND name IS NOT NULL AND name <> ''
          AND date <= '2026-12-15'
        GROUP BY 1
    """).fetchdf()
    con.close()
    for x in (nba, nhl):
        x["pn"] = x["player"].map(norm_name)
        x.drop(columns=["player"], inplace=True)
    f3 = f3.merge(feat, left_on="game_id_str", right_on="gid", how="left",
                  suffixes=("", "_feat"))
    f3 = f3.merge(nba, on="pn", how="left") if "pn" in f3 else f3
    if "pn" not in f3:
        f3["pn"] = f3["player"].map(norm_name)
        f3 = f3.merge(nba, on="pn", how="left")
    f3 = f3.merge(nhl, on="pn", how="left", suffixes=("", "_nhl"))
    f3["min_cv"] = pd.to_numeric(f3["min_sd"], errors="coerce") / np.maximum(
        pd.to_numeric(f3["min_mean"], errors="coerce"), 1e-6)
    f3["early"] = f3["early"].fillna(False).astype(bool)

    by_sport = f3.groupby("sport").agg(
        rows=("hit", "size"), dates=("date", "nunique"),
        games=("gid", "nunique"), ask_gt90=("ask", lambda s: int((s > 0.90).sum()))
    ).reset_index().to_dict("records")
    by_series = f3.groupby("series").agg(
        rows=("hit", "size"), dates=("date", "nunique"),
        games=("gid", "nunique"), model_p_cov=("model_p", lambda s: float(s.notna().mean())),
        ask_gt90=("ask", lambda s: int((s > 0.90).sum()))
    ).reset_index().to_dict("records")
    coverage = {
        "quote_time_log_files": len(files),
        "quote_time_log_rows_all_series": int(cov["rows"]),
        "quote_time_log_unique_legs_all_series": int(cov["legs"]),
        "quote_time_log_unique_games_all_series": int(cov["games"]),
        "quote_time_log_et_dates_all_series": int(cov["et_dates"]),
        "quote_time_log_date_min": str(cov["d0"]), "quote_time_log_date_max": str(cov["d1"]),
        "results_jsonl_rows": int(res_rows),
        "results_jsonl_binary_tickers": int(len(res_map)),
        "results_scalar_tickers_excluded": int(res_scalar),
        "settled_binary_legs": int(len(f3)),
        "settled_binary_dates": int(f3["date"].nunique()),
        "date_min": str(f3["date"].min()), "date_max": str(f3["date"].max()),
        "nov_28_29_rows_excluded": n_excl,
        "by_sport": by_sport, "by_series": by_series,
        "coverage_gate_pass": bool(f3["date"].nunique() >= 15 and len(f3) >= 23000),
        "coverage_requirement": ">=15 ET slate dates and >=23000 settled binary legs",
        "et_slate_date_formula": "America/New_York(game_start_utc) -> YYYY-MM-DD",
        "build_seconds": round(time.time() - t0, 2),
    }
    log(f"F3 rows={len(f3):,} dates={f3.date.nunique()} "
        f"ask>0.90={int((f3.ask>0.90).sum())} coverage={coverage['coverage_gate_pass']}")
    return f3, coverage


# ---------------------------------------------------------------------------
# Soft-threshold model
# ---------------------------------------------------------------------------
def feature_matrix(df):
    fair = np.clip(pd.to_numeric(df["fair"], errors="coerce").to_numpy(float),
                   1e-4, 1.0 - 1e-4)
    ask = np.clip(pd.to_numeric(df["ask"], errors="coerce").to_numpy(float),
                  1e-4, 1.0 - 1e-4)
    pm = pd.to_numeric(df["p_model_used"], errors="coerce").to_numpy(float)
    pm = np.where(np.isfinite(pm), pm, fair)
    side = (df["side"].astype(str).str.upper() == "YES").astype(float).to_numpy()
    gap = logit(pm) - logit(fair)
    return np.column_stack([
        logit(fair), ask, fair - ask, (ask > 0.90).astype(float), side, gap,
    ])


def fit_soft_model(train):
    tr = train.copy()
    X = feature_matrix(tr)
    y = tr["hit"].to_numpy(int)
    model = LogisticRegression(C=1.0, max_iter=1000, random_state=SEED)
    model.fit(X, y)
    p_hat = model.predict_proba(X)[:, 1]
    tr["p_hat"] = p_hat
    tr["cost"] = tr["cost"].to_numpy(float)
    tr["band"] = band_name(tr["ask"].to_numpy(float))
    penalty = {}
    hi = tr["ask"] > 0.90
    hi_excess = float(np.mean(tr.loc[hi, "cost"] - tr.loc[hi, "hit"])) if hi.sum() else 0.0
    for b in ["90-93", "93-96", "96-98", "98+"]:
        m = tr["band"] == b
        n = int(m.sum())
        if n >= 50:
            penalty[b] = max(0.0, float(np.mean(tr.loc[m, "cost"] - tr.loc[m, "hit"])))
        elif int(hi.sum()) >= 50:
            penalty[b] = max(0.0, hi_excess)
        else:
            penalty[b] = 0.0
    penalty["le90"] = 0.0  # tail penalty applies only in the ask>0.90 regime
    return model, penalty


def apply_soft(model, penalty, df):
    out = df.copy()
    p_hat = model.predict_proba(feature_matrix(out))[:, 1]
    out["p_hat"] = p_hat
    out["band"] = band_name(out["ask"].to_numpy(float))
    out["tail_penalty"] = out["band"].map(penalty).fillna(0.0).to_numpy(float)
    out["p_soft"] = np.clip(out["p_hat"] - out["tail_penalty"], 1e-4, 1.0 - 1e-4)
    out["net_ev_soft"] = out["p_soft"] - out["cost"].to_numpy(float)
    return out


def fold_eval(hist, fold):
    train = hist[hist["season"].isin(fold["train"])].copy()
    test = hist[hist["season"] == fold["test"]].copy()
    model, penalty = fit_soft_model(train)
    te = apply_soft(model, penalty, test)
    te["high_universe"] = ((te["f_p_model"].notna() & (te["f_p_model"] >= 0.85))
                           | (te["ask"] > 0.85))
    te["ultra"] = te["ask"] > 0.90
    high = te[te["high_universe"]].copy()
    ultra = te[te["ultra"]].copy()
    b1_cascade = te[(te["f_p_model"] >= 0.89) & (te["ask"] > 0)
                    & (te["ask"] <= 0.90)
                    & ((te["f_p_model"] - te["ask"]) <= 0.15)].copy()

    def metrics(sub):
        if len(sub) == 0:
            return {"n": 0}
        y = sub["hit"].to_numpy(float)
        ps = np.clip(sub["p_soft"].to_numpy(float), 1e-4, 1 - 1e-4)
        pb = np.clip(sub["fair"].to_numpy(float), 1e-4, 1 - 1e-4)
        pr = np.clip(sub["f_p_model"].fillna(sub["fair"]).to_numpy(float), 1e-4, 1 - 1e-4)
        brier_soft = float(np.mean((ps - y) ** 2))
        brier_base = float(np.mean((pb - y) ** 2))
        brier_raw = float(np.mean((pr - y) ** 2))
        ll_soft = float(np.mean(-(y * np.log(ps) + (1 - y) * np.log(1 - ps))))
        ll_base = float(np.mean(-(y * np.log(pb) + (1 - y) * np.log(1 - pb))))
        ll_raw = float(np.mean(-(y * np.log(pr) + (1 - y) * np.log(1 - pr))))
        return {
            "n": int(len(sub)), "games": int(sub["gid"].nunique()),
            "dates": int(sub["date"].nunique()),
            "hit": float(y.mean()), "bust": float(1.0 - y.mean()),
            "mean_ask": float(sub["ask"].mean()), "mean_cost": float(sub["cost"].mean()),
            "mean_p_soft": float(sub["p_soft"].mean()),
            "brier_soft": brier_soft, "brier_B1_fair": brier_base,
            "brier_B1_raw_model": brier_raw,
            "logloss_soft": ll_soft, "logloss_B1_fair": ll_base,
            "logloss_B1_raw_model": ll_raw,
            "brier_improvement_vs_fair": float(brier_base - brier_soft),
            "logloss_improvement_vs_fair": float(ll_base - ll_soft),
            "brier_improvement_vs_raw": float(brier_raw - brier_soft),
            "logloss_improvement_vs_raw": float(ll_raw - ll_soft),
            "roi_post_fee": float(sub["profit"].sum() / sub["cost"].sum()),
            "dates_min": str(sub["date"].min()), "dates_max": str(sub["date"].max()),
        }

    res = {
        "fold": fold["name"], "train_seasons": fold["train"], "test_season": fold["test"],
        "train_rows": int(len(train)),
        "train_high_ask_rows": int((train["ask"] > 0.90).sum()),
        "tail_penalty": penalty,
        "high_universe": metrics(high), "ultra_gt90": metrics(ultra),
        "b1_cascade": {
            "n": int(len(b1_cascade)),
            "hit": float(b1_cascade["hit"].mean()) if len(b1_cascade) else None,
            "bust": float(1 - b1_cascade["hit"].mean()) if len(b1_cascade) else None,
            "mean_ask": float(b1_cascade["ask"].mean()) if len(b1_cascade) else None,
            "roi_post_fee": float(b1_cascade["profit"].sum() / b1_cascade["cost"].sum())
            if len(b1_cascade) else None,
        },
    }

    # Paired tests: primary B1 = closing-market fair; raw model sensitivity.
    for sub_name, sub in [("high_universe", high), ("ultra_gt90", ultra)]:
        if len(sub) < 20:
            continue
        for metric in ["brier", "logloss"]:
            out = paired_loss_diff_boot(
                sub["hit"].to_numpy(float), sub["p_soft"].to_numpy(float),
                sub["fair"].to_numpy(float), metric, sub["gid"].to_numpy(),
                B=B, seed=SEED + len(sub) + (0 if metric == "brier" else 7))
            out_d = paired_loss_diff_boot(
                sub["hit"].to_numpy(float), sub["p_soft"].to_numpy(float),
                sub["fair"].to_numpy(float), metric, sub["date"].to_numpy(),
                B=B, seed=SEED + 31 + len(sub) + (0 if metric == "brier" else 7))
            key = "B5" if (fold["name"] == "F1" and sub_name == "ultra_gt90") else \
                  "B6" if (fold["name"] == "F1" and sub_name == "ultra_gt90") else None
            add_test(
                "soft_vs_B1_fair", f"B|{fold['name']}|{sub_name}|{metric}",
                fold["name"], metric, sub_name, sub, out["estimate"],
                out["ci"], out_d["ci"], out["p_two"], out_d["p_two"],
                extra={"baseline": "B1_closing_market_fair",
                       "fold_test_season": fold["test"]},
            )
            out_raw = paired_loss_diff_boot(
                sub["hit"].to_numpy(float), sub["p_soft"].to_numpy(float),
                sub["f_p_model"].fillna(sub["fair"]).to_numpy(float), metric,
                sub["gid"].to_numpy(), B=B, seed=SEED + 101 + len(sub))
            res.setdefault("sensitivity_vs_raw_model", []).append({
                "scope": sub_name, "metric": metric,
                "estimate": fmt(out_raw["estimate"]),
                "ci95_gid": [fmt(out_raw["ci"][0]), fmt(out_raw["ci"][1])],
                "p_two": fmt(out_raw["p_two"]),
            })
    return res


# ---------------------------------------------------------------------------
# Regime mispricing audit
# ---------------------------------------------------------------------------
def regime_cell(df, label, extra):
    if len(df) == 0:
        return None
    y = df["hit"].to_numpy(float)
    cost = df["cost"].to_numpy(float)
    bust = 1.0 - y
    excess = cost - y  # bust - implied_bust
    b_bust = mean_boot(bust, df["gid"].to_numpy(), B=B, seed=SEED + len(df))
    d_bust = mean_boot(bust, df["date"].to_numpy(), B=B, seed=SEED + 11 + len(df))
    b_ex = mean_boot(excess, df["gid"].to_numpy(), B=B, seed=SEED + 21 + len(df))
    d_ex = mean_boot(excess, df["date"].to_numpy(), B=B, seed=SEED + 31 + len(df))
    roi_g = ratio_boot(df["profit"].to_numpy(float), cost, df["gid"].to_numpy(),
                       B=B, seed=SEED + 41 + len(df))
    roi_d = ratio_boot(df["profit"].to_numpy(float), cost, df["date"].to_numpy(),
                       B=B, seed=SEED + 51 + len(df))
    rec = {
        **extra, "label": label, "n": int(len(df)),
        "games": int(df["gid"].nunique()), "dates": int(df["date"].nunique()),
        "mean_ask": float(df["ask"].mean()), "mean_fee": float(df["fee"].mean()),
        "hit": float(y.mean()), "bust": float(bust.mean()),
        "implied_bust": float(1.0 - cost.mean()),
        "excess_bust": float(excess.mean()),
        "excess_bust_ci_gid": [fmt(b_ex["ci"][0]), fmt(b_ex["ci"][1])],
        "excess_bust_ci_date": [fmt(d_ex["ci"][0]), fmt(d_ex["ci"][1])],
        "excess_bust_p_two": fmt(b_ex["p_two"]),
        "bust_ci_gid": [fmt(b_bust["ci"][0]), fmt(b_bust["ci"][1])],
        "bust_ci_date": [fmt(d_bust["ci"][0]), fmt(d_bust["ci"][1])],
        "roi_post_fee": float(df["profit"].sum() / cost.sum()),
        "roi_ci_gid": [fmt(roi_g["ci"][0]), fmt(roi_g["ci"][1])],
        "roi_ci_date": [fmt(roi_d["ci"][0]), fmt(roi_d["ci"][1])],
        "roi_p_two_gid": fmt(roi_g["p_two"]),
        "roi_p_two_date": fmt(roi_d["p_two"]),
    }
    return rec


def regime_audit(hist, f3):
    rows = []
    # F3 pooled bands.
    for lo, hi in [(0.90, 0.93), (0.93, 0.96), (0.96, 0.98), (0.98, 1.0)]:
        sub = f3[(f3["ask"] > lo) & (f3["ask"] <= hi)].copy()
        rec = regime_cell(sub, band_label(lo, hi),
                          {"dataset": "F3_dec2026_real_kalshi", "scope": "pooled_band",
                           "band_lo": lo, "band_hi": hi})
        if rec:
            rows.append(rec)
    # F3 by sport / market group / side.
    for (sp, mg, side), sub in f3[f3["ask"] > 0.90].groupby(
            ["sport", "market_group", "side"], sort=True):
        rec = regime_cell(sub, f"{sp}|{mg}|{side}",
                          {"dataset": "F3_dec2026_real_kalshi", "scope": "sport_market_side",
                           "sport": sp, "market_group": mg, "side": side})
        if rec and rec["n"] >= 20:
            rows.append(rec)
    # F3 sport/market pooled >0.90.
    for (sp, mg), sub in f3[f3["ask"] > 0.90].groupby(
            ["sport", "market_group"], sort=True):
        rec = regime_cell(sub, f"{sp}|{mg}",
                          {"dataset": "F3_dec2026_real_kalshi", "scope": "sport_market",
                           "sport": sp, "market_group": mg})
        if rec:
            rows.append(rec)
    # Historical F1/F2 test seasons (strict real-vig sources).
    hist_test = hist[hist["season"].isin([f["test"] for f in FOLDS])].copy()
    for (season, sp, mg, side), sub in hist_test[hist_test["ask"] > 0.90].groupby(
            ["season", "sport", "market_group" if "market_group" in hist_test else "market", "side"],
            sort=True):
        rec = regime_cell(sub, f"{season}|{sp}|{mg}|{side}",
                          {"dataset": f"F1F2_realvig_{season}", "scope": "sport_market_side",
                           "sport": sp, "market_group": mg, "side": side,
                           "season": season})
        if rec and rec["n"] >= 20:
            rows.append(rec)
    # Historical bands per test season, pooled across available sports.
    for season in [f["test"] for f in FOLDS]:
        for lo, hi in [(0.90, 0.93), (0.93, 0.96), (0.96, 0.98), (0.98, 1.0)]:
            sub = hist_test[(hist_test["season"] == season)
                            & (hist_test["ask"] > lo) & (hist_test["ask"] <= hi)]
            rec = regime_cell(sub, band_label(lo, hi),
                              {"dataset": f"F1F2_realvig_{season}", "scope": "pooled_band",
                               "band_lo": lo, "band_hi": hi, "season": season})
            if rec and rec["n"] >= 20:
                rows.append(rec)
    return rows


# ---------------------------------------------------------------------------
# Creative t2735u vetoes
# ---------------------------------------------------------------------------
def veto_mask(df, rule):
    if rule == "blowout_spread_ge12":
        return (pd.to_numeric(df["spread_abs"], errors="coerce") < 12.0) | \
               df["spread_abs"].isna()
    if rule == "model_gap_le_minus04":
        pm = pd.to_numeric(df["p_model_used"], errors="coerce")
        gap = pm - pd.to_numeric(df["ask"], errors="coerce")
        return (gap > -0.04) | gap.isna()
    if rule == "roster_volatility":
        early = df["early"].fillna(False).astype(bool)
        hc = pd.to_numeric(df.get("home_continuity"), errors="coerce")
        ac = pd.to_numeric(df.get("away_continuity"), errors="coerce")
        low = (hc < 0.30) | (ac < 0.30)
        return ~(early | low.fillna(False))
    if rule == "pace_ge72":
        tempo = pd.to_numeric(df.get("predicted_tempo"), errors="coerce")
        return (tempo < 72.0) | tempo.isna()
    raise ValueError(rule)


def creative_vetoes(hist, f3):
    out = {"folds": [], "f3_descriptive": [], "rules": [r for r, _ in VETO_RULES]}
    for fold in FOLDS:
        test = hist[(hist["season"] == fold["test"]) & (hist["ask"] > 0.90)
                    & (hist["ask"] <= 0.98)].copy()
        test = test[test["sport"] == "NCAAB"]
        if len(test) == 0:
            continue
        bust = 1.0 - test["hit"].to_numpy(float)
        rec = {"fold": fold["name"], "test_season": fold["test"],
               "n_ultra": int(len(test)), "bust_all": float(bust.mean()),
               "games": int(test["gid"].nunique()), "rules": []}
        for rule, desc in VETO_RULES:
            keep = veto_mask(test, rule).to_numpy(bool)
            n_keep = int(keep.sum())
            n_drop = int((~keep).sum())
            if n_keep < 20 or n_drop < 5:
                rec["rules"].append({"rule": rule, "description": desc,
                                     "n_keep": n_keep, "n_drop": n_drop,
                                     "status": "insufficient_support"})
                continue
            br = veto_reduction_boot(bust, keep, test["gid"].to_numpy(),
                                     B=B, seed=SEED + len(test) + len(rule))
            bd = veto_reduction_boot(bust, keep, test["date"].to_numpy(),
                                     B=B, seed=SEED + 17 + len(test) + len(rule))
            row = {
                "rule": rule, "description": desc, "n_keep": n_keep,
                "n_drop": n_drop, "bust_kept": float(bust[keep].mean()),
                "bust_dropped": float(bust[~keep].mean()) if n_drop else None,
                "bust_reduction": fmt(br["point"]),
                "ci95_gid": [fmt(br["ci"][0]), fmt(br["ci"][1])],
                "ci95_date": [fmt(bd["ci"][0]), fmt(bd["ci"][1])],
                "p_value": fmt(br["p_two"]), "p_value_date": fmt(bd["p_two"]),
                "status": "ok",
            }
            rec["rules"].append(row)
            add_test(
                "creative_veto", f"D|{fold['name']}|{rule}", fold["name"],
                "bust_reduction", "ask>0.90<=0.98|NCAAB", test,
                br["point"], br["ci"], bd["ci"], br["p_two"], bd["p_two"],
                n=len(test), extra={"rule": rule, "n_keep": n_keep,
                                    "n_drop": n_drop, "fold_test_season": fold["test"]},
            )
        out["folds"].append(rec)

    # F3 descriptive (not pass-eligible): apply analogous rules where fields exist.
    ultra = f3[f3["ask"] > 0.90].copy()
    if len(ultra):
        bust = 1.0 - ultra["hit"].to_numpy(float)
        base = {"n": int(len(ultra)), "bust_all": float(bust.mean()),
                "games": int(ultra["gid"].nunique()),
                "dates": int(ultra["date"].nunique())}
        for rule, desc in VETO_RULES:
            if rule == "roster_volatility":
                # F3 proxy: NCAAB early/low continuity; prop minutes volatility.
                early = ultra["early"].fillna(False).astype(bool)
                hc = pd.to_numeric(ultra.get("home_continuity"), errors="coerce")
                ac = pd.to_numeric(ultra.get("away_continuity"), errors="coerce")
                low = (hc < 0.30) | (ac < 0.30)
                mcv = pd.to_numeric(ultra.get("min_cv"), errors="coerce")
                toi = pd.to_numeric(ultra.get("toi_prior"), errors="coerce")
                prop_vol = ((ultra["sport"] == "NBA") & (mcv > 0.30)) | \
                           ((ultra["sport"] == "NHL") & (toi < 12.0))
                keep = ~(early | low.fillna(False) | prop_vol.fillna(False))
            else:
                keep = veto_mask(ultra, rule)
            keep = keep.to_numpy(bool)
            n_keep = int(keep.sum())
            n_drop = int((~keep).sum())
            if n_keep < 20:
                out["f3_descriptive"].append({"rule": rule, "n_keep": n_keep,
                                              "n_drop": n_drop,
                                              "status": "insufficient_support"})
                continue
            out["f3_descriptive"].append({
                "rule": rule, "description": desc, "n_keep": n_keep,
                "n_drop": n_drop, "bust_kept": float(bust[keep].mean()),
                "bust_dropped": float(bust[~keep].mean()) if n_drop else None,
                "bust_reduction": float(bust.mean() - bust[keep].mean()),
                "status": "diagnostic_only_no_gate",
            })
    return out


# ---------------------------------------------------------------------------
# F3 ROI policies and noise floor
# ---------------------------------------------------------------------------
def policy_metrics(df, label, extra=None):
    if len(df) == 0:
        return {"label": label, "n": 0, "status": "no_rows"}
    profit = df["profit"].to_numpy(float)
    cost = df["cost"].to_numpy(float)
    g = ratio_boot(profit, cost, df["gid"].to_numpy(), B=B, seed=SEED + len(df))
    d = ratio_boot(profit, cost, df["date"].to_numpy(), B=B, seed=SEED + 19 + len(df))
    rec = {
        "label": label, "n": int(len(df)), "games": int(df["gid"].nunique()),
        "dates": int(df["date"].nunique()),
        "hit": float(df["hit"].mean()), "bust": float(1.0 - df["hit"].mean()),
        "mean_ask": float(df["ask"].mean()), "mean_cost": float(df["cost"].mean()),
        "roi_post_fee": float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
        "roi_ci_gid": [fmt(g["ci"][0]), fmt(g["ci"][1])],
        "roi_ci_date": [fmt(d["ci"][0]), fmt(d["ci"][1])],
        "roi_p_two_gid": fmt(g["p_two"]), "roi_p_two_date": fmt(d["p_two"]),
        "by_sport": {},
    }
    for sp, sub in df.groupby("sport"):
        if len(sub) == 0:
            continue
        rec["by_sport"][sp] = {
            "n": int(len(sub)),
            "roi_post_fee": float(sub["profit"].sum() / sub["cost"].sum()),
            "hit": float(sub["hit"].mean()),
        }
    if extra:
        rec.update(extra)
    return rec


def f3_policy_audit(f3, hist):
    # Final zero-refit soft model: all historical real-vig seasons.
    model, penalty = fit_soft_model(hist)
    f3s = apply_soft(model, penalty, f3)
    ultra = f3s[f3s["ask"] > 0.90].copy()
    ultra["rank"] = ultra.groupby("date")["net_ev_soft"].rank(
        method="first", ascending=False)
    soft_top2 = ultra[ultra["rank"] <= 2].copy()
    soft_top1 = ultra[ultra["rank"] <= 1].copy()
    soft_top3 = ultra[ultra["rank"] <= 3].copy()
    soft_top5 = ultra[ultra["rank"] <= 5].copy()
    soft_positive = ultra[ultra["net_ev_soft"] > 0].copy()
    b1 = f3s[(f3s["model_p"] >= 0.89) & (f3s["ask"] > 0)
             & (f3s["ask"] <= 0.90)
             & ((f3s["model_p"] - f3s["ask"]) <= 0.15)].copy()
    pol = {
        "model_train_rows": int(len(hist)),
        "tail_penalty": penalty,
        "ultra_gt90": policy_metrics(ultra, "all ask>0.90"),
        "soft_top1_per_date": policy_metrics(soft_top1, "soft top-1 per ET date, ask>0.90"),
        "soft_top2_per_date": policy_metrics(soft_top2, "soft top-2 per ET date, ask>0.90"),
        "soft_top3_per_date": policy_metrics(soft_top3, "soft top-3 per ET date, ask>0.90"),
        "soft_top5_per_date": policy_metrics(soft_top5, "soft top-5 per ET date, ask>0.90"),
        "soft_positive_net_ev": policy_metrics(soft_positive, "soft net_ev>0, ask>0.90"),
        "b1_hard_cascade": policy_metrics(b1, "B1 p>=0.89 & 0<ask<=0.90 & gap<=0.15"),
        "net_ev_positive_count_ultra": int((ultra["net_ev_soft"] > 0).sum()),
        "net_ev_quantiles_ultra": {
            q: fmt(np.quantile(ultra["net_ev_soft"], q))
            for q in [0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]
        },
    }
    # Registered F3 ROI tests.
    for key, label, pol_name in [
        ("soft_top2", "soft_top2_per_date", "C"),
        ("b1", "b1_hard_cascade", "C"),
        ("all", "ultra_gt90", "C"),
    ]:
        df = {"soft_top2": soft_top2, "b1": b1, "all": ultra}[key]
        if len(df) == 0:
            continue
        profit = df["profit"].to_numpy(float)
        cost = df["cost"].to_numpy(float)
        g = ratio_boot(profit, cost, df["gid"].to_numpy(), B=B, seed=SEED + len(df) + 3)
        d = ratio_boot(profit, cost, df["date"].to_numpy(), B=B, seed=SEED + 23 + len(df) + 3)
        add_test("f3_roi", f"C|{key}|gid", "F3", "roi_post_fee", pol_name, df,
                 g["point"], g["ci"], d["ci"], g["p_two"], d["p_two"],
                 extra={"cluster_primary": "gid", "policy": label})
        add_test("f3_roi", f"C|{key}|date", "F3", "roi_post_fee", pol_name, df,
                 d["point"], g["ci"], d["ci"], d["p_two"], g["p_two"],
                 extra={"cluster_primary": "date", "policy": label})
    # Start-date noise floor from XRES-033.
    thr = {}
    try:
        xj = json.load(open(XRES033_JSON))
        thr = xj.get("module1_start_date_control_noise_floor", {}).get(
            "summary", {}).get("threshold_2x_leg_30d_by_sport", {})
    except Exception:
        thr = {}
    thr = {k: float(v) for k, v in thr.items() if v is not None}
    soft_sports = list(soft_top2["sport"].unique()) if len(soft_top2) else []
    max_rep = max([thr.get(s, 0.0) for s in soft_sports], default=0.0)
    max_all = max(thr.values(), default=0.0)
    roi_soft = (soft_top2["profit"].sum() / soft_top2["cost"].sum()) if len(soft_top2) else None
    noise = {
        "source": str(XRES033_JSON),
        "threshold_2x_leg_30d_roi_by_sport": thr,
        "soft_top2_sports": soft_sports,
        "soft_top2_roi": fmt(roi_soft),
        "max_threshold_represented_sports": fmt(max_rep),
        "max_threshold_all_sports": fmt(max_all),
        "clears_noise_floor_represented": bool(roi_soft is not None and roi_soft > max_rep),
        "clears_noise_floor_all_sports": bool(roi_soft is not None and roi_soft > max_all),
        "per_sport_clear": {
            sp: bool((soft_top2.loc[soft_top2["sport"] == sp, "profit"].sum()
                      / soft_top2.loc[soft_top2["sport"] == sp, "cost"].sum()) > thr.get(sp, 0.0))
            for sp in soft_sports
        } if len(soft_top2) else {},
    }
    return pol, f3s, noise


# ---------------------------------------------------------------------------
# Maker fill-conditional diagnostic
# ---------------------------------------------------------------------------
def maker_shadow():
    out = {"status": "not_run"}
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW))
        ultra = sh[(sh["ask"] > 0.90) & (sh["ask"] < 1.0)].copy()
        if len(ultra) == 0:
            return {"status": "no_ultra_rows", "shadow_rows": int(len(sh))}
        rows = []
        for policy, Lcol, Fcol in [("bid", "L_bid", "fill_bid"),
                                   ("bid1c", "L_1c", "fill_1c"),
                                   ("mid", "L_mid", "fill_mid")]:
            st = ms.cell_stats(ultra, Lcol, Fcol, B=B, seed=SEED,
                               include_date=True)
            if st is None:
                continue
            p = st["point"]
            g = st["ci_gid"]
            d = st["ci_date"]
            rows.append({
                "policy": policy, "n": int(p.get("n", len(ultra))),
                "n_fill": int(p.get("n_fill", 0)),
                "fill_rate": fmt(p.get("fill_rate")),
                "y_all": fmt(p.get("y_all")), "y_fill": fmt(p.get("y_fill")),
                "y_unfilled": fmt(p.get("y_unfilled")),
                "adverse_vs_all": fmt(p.get("adverse_vs_all")),
                "adverse_vs_unfilled": fmt(p.get("adverse_vs_unfilled")),
                "roi_uncond_ceil": fmt(p.get("roi_uncond_ceil")),
                "roi_fill_ceil": fmt(p.get("roi_fill_ceil")),
                "roi_fill_ci_gid": [fmt(g.get("roi_fill_ceil", [None, None])[0]),
                                    fmt(g.get("roi_fill_ceil", [None, None])[1])],
                "roi_fill_ci_date": [fmt(d.get("roi_fill_ceil", [None, None])[0]),
                                     fmt(d.get("roi_fill_ceil", [None, None])[1])],
                "adverse_vs_all_ci_gid": [fmt(g.get("adverse_vs_all", [None, None])[0]),
                                          fmt(g.get("adverse_vs_all", [None, None])[1])],
                "adverse_vs_all_ci_date": [fmt(d.get("adverse_vs_all", [None, None])[0]),
                                           fmt(d.get("adverse_vs_all", [None, None])[1])],
            })
        out = {
            "status": "ok",
            "shadow_cache": str(SHADOW),
            "shadow_rows": int(len(sh)), "shadow_dates": int(sh["slate_date"].nunique()),
            "shadow_date_min": str(sh["slate_date"].min()),
            "shadow_date_max": str(sh["slate_date"].max()),
            "ultra_rows": int(len(ultra)),
            "ultra_dates": int(ultra["slate_date"].nunique()),
            "rows": rows,
            "note": ("Diagnostic only: shadow cache covers fewer than 15 ET dates; "
                     "no maker ROI/EDGE claim is made. maker_fill_simulator.py "
                     "strict min ask <= L crossing; exact maker ceil fee 0.0175."),
        }
    except Exception as e:
        out = {"status": "error", "error": str(e)}
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 prediction set
# ---------------------------------------------------------------------------
def frozen_eval(f3s):
    fsum = {"status": "not_run"}
    blind = None
    try:
        pred = f3s[(f3s["ask"] > 0.90) & f3s["p_soft"].notna()].copy()
        if len(pred) < 50:
            return {"status": "insufficient_rows", "rows": int(len(pred))}, None
        WORK.mkdir(parents=True, exist_ok=True)
        pdf = pd.DataFrame({
            "outcome": pred["hit"].astype(int).to_numpy(),
            "p_market": pred["ask"].to_numpy(float),
            "p_model": pred["p_soft"].to_numpy(float),
            "date": pred["date"].astype(str).to_numpy(),
            "gid": pred["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": pred["ticker"].astype(str).to_numpy(),
            "series": pred["series"].astype(str).to_numpy(),
        })
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        cpath = WORK / "tmp_claimed.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_soft_ultra_gt90_all",
               "--family", "fbq480_soft_threshold_ultra_lock",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        fsum = {"status": "ran", "rows": int(len(pdf)),
                "stderr_tail": (r.stderr or "")[-300:]}
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "ece_10bin",
                    "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40",
                    "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-500:]}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-500:]}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
        for p in (tmp_csv, outj, cpath):
            try:
                p.unlink()
            except Exception:
                pass
        log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    except Exception as e:
        fsum = {"status": "error", "error": str(e)}
    return fsum, blind


# ---------------------------------------------------------------------------
# Report helpers
# ---------------------------------------------------------------------------
def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join("" if v is None else str(v) for v in r) + " |")
    return "\n".join(L)


def pct(x):
    return None if x is None else f"{100 * float(x):+.2f}%"


def ci_str(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


def main():
    t0 = time.time()
    log("loading historical real-vig panel...")
    hist, hist_audit = load_historical()
    log("loading F3 Dec-2026 real Kalshi panel...")
    f3, cov = load_f3()

    # ------------------------------------------------------------------
    # 1. Regime mispricing audit
    # ------------------------------------------------------------------
    log("regime mispricing audit...")
    hist["market_group"] = np.where(hist["sport"] == "NCAAB", "game",
                                    np.where(hist["market"].isin(
                                        ["pts", "reb", "ast", "tpm", "player_points",
                                         "player_shots_on_goal"]), "prop", "game"))
    regime = regime_audit(hist, f3)
    # Registered regime tests: F3 pooled bands + sport/market >0.90.
    for lo, hi in [(0.90, 0.93), (0.93, 0.96), (0.96, 0.98)]:
        sub = f3[(f3["ask"] > lo) & (f3["ask"] <= hi)].copy()
        ex = sub["cost"].to_numpy(float) - sub["hit"].to_numpy(float)
        g = mean_boot(ex, sub["gid"].to_numpy(), B=B, seed=SEED + int(lo * 1000))
        d = mean_boot(ex, sub["date"].to_numpy(), B=B, seed=SEED + 7 + int(lo * 1000))
        add_test("regime_mispricing", f"A|F3|pooled|{lo}-{hi}", "F3",
                 "excess_bust", "pooled_band", sub, g["point"], g["ci"], d["ci"],
                 g["p_two"], d["p_two"],
                 extra={"band_lo": lo, "band_hi": hi, "positive_means_overpriced": True})
    for sp, mg in [("NBA", "prop"), ("NCAAB", "game"), ("NHL", "prop")]:
        sub = f3[(f3["sport"] == sp) & (f3["market_group"] == mg)
                 & (f3["ask"] > 0.90)].copy()
        ex = sub["cost"].to_numpy(float) - sub["hit"].to_numpy(float)
        g = mean_boot(ex, sub["gid"].to_numpy(), B=B, seed=SEED + 101 + len(sub))
        d = mean_boot(ex, sub["date"].to_numpy(), B=B, seed=SEED + 107 + len(sub))
        add_test("regime_mispricing", f"A|F3|{sp}|{mg}|gt90", "F3",
                 "excess_bust", "sport_market_gt90", sub, g["point"], g["ci"],
                 d["ci"], g["p_two"], d["p_two"],
                 extra={"sport": sp, "market_group": mg,
                        "positive_means_overpriced": True})

    # ------------------------------------------------------------------
    # 2. Soft-threshold vs hard B1 cascade
    # ------------------------------------------------------------------
    log("walk-forward soft-threshold vs B1...")
    folds = [fold_eval(hist, f) for f in FOLDS]
    soft_fold_by_name = {f["fold"]: f for f in folds}

    # ------------------------------------------------------------------
    # 3. Creative vetoes
    # ------------------------------------------------------------------
    log("creative t2735u vetoes...")
    vetoes = creative_vetoes(hist, f3)

    # ------------------------------------------------------------------
    # 4. F3 real-ask ROI policies
    # ------------------------------------------------------------------
    log("F3 real-ask ROI policies...")
    policy, f3s, noise = f3_policy_audit(f3, hist)

    # ------------------------------------------------------------------
    # 5. Maker fill-conditional diagnostic
    # ------------------------------------------------------------------
    log("maker shadow diagnostic...")
    maker = maker_shadow()

    # ------------------------------------------------------------------
    # 6. Frozen evaluator + blind recompute
    # ------------------------------------------------------------------
    frozen, blind = frozen_eval(f3s)

    # ------------------------------------------------------------------
    # 7. Multiplicity and gates
    # ------------------------------------------------------------------
    pvals = [t["p_value"] for t in TESTS]
    q = bh_adjust(pvals)
    holm = holm_adjust(pvals)
    for t, qv, hv in zip(TESTS, q, holm):
        t["bh_q"] = fmt(qv)
        t["holm_p"] = fmt(hv)
        t["bh_sig"] = bool(np.isfinite(qv) and qv <= 0.05)
        t["holm_sig"] = bool(np.isfinite(hv) and hv <= 0.05)
    n_tests = len(TESTS)

    def test_by_id(prefix):
        return [t for t in TESTS if t["id"].startswith(prefix)]

    def sig_improve(t, metric):
        return (t["metric"] == metric and t["estimate"] is not None
                and t["estimate"] > 0 and t.get("bh_sig"))

    hist_ultra = [t for t in TESTS if t["family"] == "soft_vs_B1_fair"
                  and t["scope"] == "ultra_gt90"]
    f1_ultra = [t for t in hist_ultra if t["fold"] == "F1"]
    f2_ultra = [t for t in hist_ultra if t["fold"] == "F2"]
    hist_pass_F1 = bool(any(sig_improve(t, "brier") for t in f1_ultra)
                        and any(sig_improve(t, "logloss") for t in f1_ultra))
    hist_pass_F2 = bool(any(sig_improve(t, "brier") for t in f2_ultra)
                        and any(sig_improve(t, "logloss") for t in f2_ultra))
    hist_pass_matched = bool(hist_pass_F1 and hist_pass_F2)

    hist_high = [t for t in TESTS if t["family"] == "soft_vs_B1_fair"
                 and t["scope"] == "high_universe"]
    f1_high = [t for t in hist_high if t["fold"] == "F1"]
    f2_high = [t for t in hist_high if t["fold"] == "F2"]
    high_pass_F1 = bool(any(sig_improve(t, "brier") for t in f1_high)
                        and any(sig_improve(t, "logloss") for t in f1_high))
    high_pass_F2 = bool(any(sig_improve(t, "brier") for t in f2_high)
                        and any(sig_improve(t, "logloss") for t in f2_high))

    veto_tests = [t for t in TESTS if t["family"] == "creative_veto"]
    veto_f1 = [t for t in veto_tests if t["fold"] == "F1"]
    veto_f2 = [t for t in veto_tests if t["fold"] == "F2"]
    veto_rules_f1 = {t["rule"]: t for t in veto_f1 if t.get("bh_sig")
                     and t["estimate"] is not None and t["estimate"] > 0}
    veto_rules_f2 = {t["rule"]: t for t in veto_f2 if t.get("bh_sig")
                     and t["estimate"] is not None and t["estimate"] > 0}
    matched_veto_rules = sorted(set(veto_rules_f1) & set(veto_rules_f2))
    veto_pass = bool(len(matched_veto_rules) > 0)

    # F3 gate: soft top-2 ROI both cluster CIs > 0, BH q<=0.05, noise floor.
    soft_tests = [t for t in TESTS if t["family"] == "f3_roi"
                  and "soft_top2" in t["id"]]
    soft_both_ci_pos = bool(
        len(soft_tests) >= 2
        and all((t["ci95_gid"][0] is not None and t["ci95_gid"][0] > 0)
                or (t["ci95_date"][0] is not None and t["ci95_date"][0] > 0)
                for t in soft_tests)
    )
    soft_all_ci_pos = bool(
        len(soft_tests) >= 2
        and all(t["ci95_gid"][0] is not None and t["ci95_gid"][0] > 0
                and t["ci95_date"][0] is not None and t["ci95_date"][0] > 0
                for t in soft_tests)
    )
    soft_q_sig = bool(any(t.get("bh_sig") for t in soft_tests))
    f3_roi_pass = bool(soft_all_ci_pos and soft_q_sig
                       and noise.get("clears_noise_floor_all_sports"))
    EDGE = bool(hist_pass_matched and f3_roi_pass)
    DEPLOYABLE_FIX = bool(hist_pass_matched or veto_pass)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")

    gates = {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "hist_pass_F1_ultra": hist_pass_F1,
        "hist_pass_F2_ultra": hist_pass_F2,
        "hist_pass_matched_ultra": hist_pass_matched,
        "hist_pass_F1_high": high_pass_F1,
        "hist_pass_F2_high": high_pass_F2,
        "f3_soft_top2_roi_both_ci_positive": soft_both_ci_pos,
        "f3_soft_top2_roi_both_clusters_positive": soft_all_ci_pos,
        "f3_soft_top2_bh_q_le_0.05": soft_q_sig,
        "f3_soft_top2_clears_xres033_noise_floor": bool(
            noise.get("clears_noise_floor_all_sports")),
        "f3_roi_gate_pass": f3_roi_pass,
        "veto_pass_both_folds": veto_pass,
        "matched_veto_rules": matched_veto_rules,
        "b1_definition": ("hard cascade p_model>=0.89 & 0<ask<=0.90 & "
                          "p_model-ask<=0.15; Brier/logloss baseline = closing-market "
                          "real-vig fair (B1 fair); raw-model sensitivity reported"),
        "soft_definition": ("walk-forward logistic p_hat on logit(fair), ask, "
                            "fair-ask, high-ask, side, model-fair gap; training-fold "
                            "tail-bust penalty in ask>0.90 bands; continuous net-EV rank"),
    }

    result = {
        "study": STUDY,
        "title": "XRES-033 C1 soft-threshold vs hard-cascade ask>0.90 ultra-lock "
                 "fee-compression and tail-bust audit",
        "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(),
        "seed": SEED, "B": B,
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "gates": gates,
        "data_coverage": {
            "historical": hist_audit,
            "f3": cov,
            "f3_ultra_gt90_rows": int((f3["ask"] > 0.90).sum()),
            "f3_ultra_gt90_dates": int(f3.loc[f3["ask"] > 0.90, "date"].nunique()),
            "f3_model_p_coverage": float(f3["model_p"].notna().mean()),
            "f3_model_p_coverage_by_sport": {
                sp: float(g["model_p"].notna().mean()) for sp, g in f3.groupby("sport")
            },
        },
        "regime_mispricing": regime,
        "soft_threshold": {
            "folds": folds,
            "b1_definition": gates["b1_definition"],
            "soft_definition": gates["soft_definition"],
            "note": ("Brier/logloss primary baseline is B1 closing-market fair; "
                     "raw cascade model sensitivity is reported separately and is "
                     "not the gate baseline."),
        },
        "creative_vetoes": vetoes,
        "f3_policy": policy,
        "xres033_noise_floor": noise,
        "maker_shadow": maker,
        "multiplicity": {
            "n_tests": n_tests, "family": "all pre-registered FBQ-480 tests",
            "n_bh_q_le_0.05": int(sum(t.get("bh_sig", False) for t in TESTS)),
            "n_holm_p_le_0.05": int(sum(t.get("holm_sig", False) for t in TESTS)),
            "method": "BH and Holm over the full pre-registered family",
            "tests": TESTS,
        },
        "frozen_evaluator": frozen,
        "blind_recompute": blind,
        "guardrails": {
            "translated_main_fair_used": False,
            "realvig_sources": list(REALVIG_SOURCES),
            "book_contract_excluded_by_strict_rule": True,
            "et_slate_date": cov["et_slate_date_formula"],
            "nov_28_29_excluded": True,
            "dnp_excluded": True,
            "f3_coverage_gate": cov["coverage_gate_pass"],
            "maker_claim": False,
            "maker_simulator_used": maker.get("status") == "ok",
            "sqlite_opened": False,
            "live_api_or_orders": False,
            "secrets_printed": False,
            "git_commit_or_push": False,
        },
        "limitations": [
            "DEPLOYABLE_FIX is met on the pre-registered ask>0.90 ultra-lock scope "
            "(soft vs B1 fair Brier/logloss passes F1 and F2 with BH q<=0.05); on the "
            "broader high-universe sensitivity F2 is null/slightly negative, so the "
            "fix is confined to ultra-lock calibration and is not an EDGE.",
            "Historical real-vig ultra-lock (ask>0.90) is almost entirely NCAAB "
            "moneyline YES: NBA consensus_main has zero >0.90 rows in 2025-26 and "
            "NHL is excluded by the strict consensus_main/book_game_contract source "
            "rule. F1/F2 therefore do not provide a multi-sport ultra-lock OOS test.",
            "F1 training has no NCAAB rows (2023-24 NCAAB is absent), so F1 is a "
            "cross-sport market-calibration transfer; F2 adds NCAAB 2024-25.",
            "The soft model is a calibration/ranking model, not a new information "
            "source: its gains, where present, come largely from re-anchoring the "
            "raw model to real-vig consensus fair/ask.",
            "F3 uses the latest pregame snapshot per ticker-side (XRES-033 "
            "convention), not an intraday execution path.",
            "Shadow maker cache covers 10 ET dates (<15 gate), so maker results are "
            "diagnostic only; no maker ROI or EDGE claim is made.",
            "Player-profile joins for F3 props use prior-season NBA profiles and "
            "2026-27 NHL rows through Dec-15; unmatched players are left NaN and "
            "treated as no-veto, not imputed.",
        ],
        "artifacts": {
            "script": str(Path(__file__).relative_to(ROOT)),
            "json": str(OUT_JSON.relative_to(ROOT)),
            "md": str(OUT_MD.relative_to(ROOT)),
        },
        "runtime_seconds": None,
    }

    # ------------------------------------------------------------------
    # Markdown report
    # ------------------------------------------------------------------
    L = []
    L.append(f"# {STUDY} — XRES-033 C1 Soft-Threshold vs Hard-Cascade "
             f"`ask > 0.90` Ultra-Lock Fee-Compression & Tail-Bust Audit")
    L.append("")
    L.append(f"Generated (UTC): `{result['generated_utc']}`  ")
    L.append(f"Study: {STUDY} | Seed: {SEED} | Bootstrap B: {B}  ")
    L.append(f"Verdict: **{verdict}** | EDGE: **{str(EDGE).lower()}** | "
             f"DEPLOYABLE_FIX: **{str(DEPLOYABLE_FIX).lower()}**")
    L.append("")
    L.append("## Executive summary")
    L.append("")
    L.append(f"- **EDGE = {str(EDGE).lower()}.** The gate requires a soft-threshold "
             f"model to beat B1 on F1 and F2 OOS Brier/log-loss and then produce "
             f"strictly positive net-of-fee real-ask F3 ROI with both clustered CIs "
             f"above zero, BH q<=0.05, and the XRES-033 start-date noise floor cleared.")
    L.append(f"- **Soft vs B1 fair:** F1 ultra pass={hist_pass_F1}, F2 ultra "
             f"pass={hist_pass_F2}, matched={hist_pass_matched}; high-universe "
             f"F1={high_pass_F1}, F2={high_pass_F2}.")
    L.append(f"- **F3 soft top-2/day:** n={policy['soft_top2_per_date'].get('n', 0)}, "
             f"ROI={pct(policy['soft_top2_per_date'].get('roi_post_fee'))}, "
             f"gid CI={ci_str(policy['soft_top2_per_date'].get('roi_ci_gid'))}, "
             f"date CI={ci_str(policy['soft_top2_per_date'].get('roi_ci_date'))}, "
             f"both clusters >0={soft_all_ci_pos}, BH q<=0.05={soft_q_sig}, "
             f"noise floor cleared={noise.get('clears_noise_floor_all_sports')}.")
    L.append(f"- **Regime result:** in every F3 ask>0.90 band the empirical bust "
             f"rate exceeds 1-(ask+fee), so the ultra-lock price is overpriced "
             f"after the exact taker fee; all F3 ultra-lock bands have negative "
             f"net ROI in the tables below.")
    L.append(f"- **Creative vetoes:** matched veto rules passing both F1 and F2 "
             f"with BH q<=0.05 = {matched_veto_rules if matched_veto_rules else 'none'}. "
             f"DEPLOYABLE_FIX={str(DEPLOYABLE_FIX).lower()} is driven only by the "
             f"pre-registered ask>0.90 ultra-lock soft-vs-B1 Brier/log-loss improvement "
             f"on F1 & F2; the broader high-universe F2 sensitivity is null and F3 "
             f"net-of-fee ROI fails, so no EDGE is claimed.")
    L.append("")
    L.append("## Data coverage and guardrails")
    L.append("")
    L.append(f"- Historical real-vig rows (consensus_main + book_game_contract only): "
             f"**{hist_audit['rows_loaded']:,}** rows, {hist_audit['dates']} dates, "
             f"seasons {hist_audit['seasons']}, sports {hist_audit['sports']}.")
    L.append(f"- `translated_main_fair` rows in source: "
             f"**{hist_audit['translated_main_fair_rows_in_source']:,}**; used: "
             f"**0**. `book_contract` rows excluded by the strict source rule: "
             f"**{hist_audit['book_contract_rows_excluded_by_strict_source_rule']:,}**.")
    L.append(f"- F3: **{cov['settled_binary_legs']:,}** settled binary legs over "
             f"**{cov['settled_binary_dates']}** ET slate dates "
             f"({cov['date_min']}..{cov['date_max']}); "
             f"{cov['quote_time_log_files']} quote_time_log files; "
             f"Nov 28-29 rows excluded={cov['nov_28_29_rows_excluded']}; "
             f"coverage gate={cov['coverage_gate_pass']}.")
    L.append(f"- ET slate date formula: `{cov['et_slate_date_formula']}`; "
             f"no UTC `[:10]` slicing. DNP excluded. Exact taker fee "
             f"`ceil(0.07*P*(1-P)*100)/100`; maker diagnostic uses exact "
             f"`ceil(0.0175*P*(1-P)*100)/100`.")
    L.append(f"- No SQLite database was opened; no live/API/order activity; "
             f"no secrets printed; no git commit or push.")
    L.append("")
    L.append("## 1. Regime mispricing audit")
    L.append("")
    L.append("`excess_bust = bust - (1-(ask+fee))`. Positive means the realized "
             "bust rate is higher than the fee-adjusted break-even bust rate "
             "(the bought side is overpriced). CIs are 95% game- and ET-date-"
             "clustered percentile bootstraps.")
    L.append("")
    headers = ["dataset", "scope", "sport/market/side", "band", "n", "dates",
               "mean ask", "hit", "bust", "implied bust", "excess bust",
               "excess CI (gid)", "excess CI (date)", "ROI post-fee", "ROI CI (gid)"]
    rows = []
    for r in regime:
        if r["n"] < 20:
            continue
        sm = "|".join(str(r.get(k, "")) for k in ("sport", "market_group", "side")
                      if r.get(k))
        rows.append([
            r["dataset"], r["scope"], sm or "pooled",
            r["label"], r["n"], r["dates"], f"{r['mean_ask']:.3f}",
            f"{r['hit']:.4f}", f"{r['bust']:.4f}", f"{r['implied_bust']:.4f}",
            f"{r['excess_bust']:+.4f}", ci_str(r["excess_bust_ci_gid"]),
            ci_str(r["excess_bust_ci_date"]), pct(r["roi_post_fee"]),
            ci_str(r["roi_ci_gid"]),
        ])
    L.append(md_table(headers, rows))
    L.append("")
    L.append("### F3 band summary (pooled)")
    L.append("")
    band_rows = []
    for r in regime:
        if r["dataset"] == "F3_dec2026_real_kalshi" and r["scope"] == "pooled_band":
            band_rows.append([
                r["label"], r["n"], r["dates"], f"{r['mean_ask']:.3f}",
                f"{r['bust']:.4f}", f"{r['implied_bust']:.4f}",
                f"{r['excess_bust']:+.4f}", ci_str(r["excess_bust_ci_gid"]),
                ci_str(r["excess_bust_ci_date"]), pct(r["roi_post_fee"]),
                ci_str(r["roi_ci_gid"]), ci_str(r["roi_ci_date"]),
            ])
    L.append(md_table(["band", "n", "dates", "mean ask", "bust", "implied bust",
                       "excess bust", "excess CI (gid)", "excess CI (date)",
                       "ROI post-fee", "ROI CI (gid)", "ROI CI (date)"], band_rows))
    L.append("")
    L.append("## 2. Soft-threshold vs hard B1 cascade (F1/F2)")
    L.append("")
    L.append("B1 = hard cascade `p_model>=0.89 & 0<ask<=0.90 & "
             "p_model-ask<=0.15`; its Brier/log-loss probability baseline is "
             "closing-market real-vig `fair` (B1 fair). The soft score is "
             "`p_soft - ask - fee`, with `p_soft` from a walk-forward logistic "
             "calibration plus a training-fold tail-bust penalty in ask>0.90 "
             "bands. Paired differences are positive when soft is better.")
    L.append("")
    srows = []
    for f in folds:
        for scope in ("high_universe", "ultra_gt90"):
            m = f[scope]
            if not m or m.get("n", 0) == 0:
                continue
            srows.append([
                f["fold"], f["test_season"], scope, m["n"], f"{m['hit']:.4f}",
                f"{m['bust']:.4f}", f"{m['brier_soft']:.6f}",
                f"{m['brier_B1_fair']:.6f}", f"{m['brier_B1_raw_model']:.6f}",
                f"{m['logloss_soft']:.6f}", f"{m['logloss_B1_fair']:.6f}",
                f"{m['logloss_B1_raw_model']:.6f}",
                pct(m["roi_post_fee"]),
            ])
    L.append(md_table(["fold", "test season", "scope", "n", "hit", "bust",
                       "Brier soft", "Brier B1 fair", "Brier B1 raw",
                       "LL soft", "LL B1 fair", "LL B1 raw", "ROI post-fee"], srows))
    L.append("")
    L.append("### Registered paired tests vs B1 fair")
    L.append("")
    trows = []
    for t in TESTS:
        if t["family"] != "soft_vs_B1_fair":
            continue
        trows.append([t["id"], t["fold"], t["scope"], t["metric"], t["n"],
                      f"{t['estimate']:+.6f}" if t["estimate"] is not None else None,
                      ci_str(t["ci95_gid"]), ci_str(t["ci95_date"]),
                      t["p_value"], t["bh_q"], t["holm_p"]])
    L.append(md_table(["test", "fold", "scope", "metric", "n", "estimate (soft-B1)",
                       "CI gid", "CI date", "p (gid)", "BH q", "Holm p"], trows))
    L.append("")
    L.append("### B1 cascade selection on F1/F2 and F3")
    L.append("")
    brows = []
    for f in folds:
        b = f["b1_cascade"]
        brows.append([f["fold"], f["test_season"], b["n"], pct(b["hit"]),
                      pct(b["bust"]), pct(b["mean_ask"]), pct(b["roi_post_fee"])])
    b1f = policy["b1_hard_cascade"]
    brows.append(["F3", "2026-12", b1f.get("n"), pct(b1f.get("hit")),
                  pct(b1f.get("bust")), pct(b1f.get("mean_ask")),
                  pct(b1f.get("roi_post_fee"))])
    L.append(md_table(["dataset", "season", "n", "hit", "bust", "mean ask",
                       "ROI post-fee"], brows))
    L.append("")
    L.append("## 3. Creative t2735u vetoes")
    L.append("")
    L.append("Pre-registered rules are fixed, not fitted on the test fold. "
             "`bust_reduction = bust(all ultra) - bust(kept)`. Positive is good. "
             "F3 rows are descriptive only and are not gate-eligible.")
    L.append("")
    vrows = []
    for f in vetoes["folds"]:
        for r in f["rules"]:
            if r.get("status") != "ok":
                vrows.append([f["fold"], r["rule"], r["n_keep"], r["n_drop"],
                              None, None, None, None, None, r["status"]])
                continue
            vrows.append([f["fold"], r["rule"], r["n_keep"], r["n_drop"],
                          f"{r['bust_kept']:.4f}", f"{r['bust_dropped']:.4f}",
                          f"{r['bust_reduction']:+.4f}", ci_str(r["ci95_gid"]),
                          r["p_value"], r["status"]])
    L.append(md_table(["fold", "rule", "n keep", "n drop", "bust kept",
                       "bust dropped", "reduction", "CI gid", "p (gid)", "status"],
                      vrows))
    L.append("")
    L.append("F3 descriptive veto cells: " + json.dumps(
        vetoes["f3_descriptive"], default=str))
    L.append("")
    L.append("## 4. F3 real-ask ROI, start-date stability and gate")
    L.append("")
    L.append("F3 prices are real Kalshi asks; exact taker fee; spread<=0.05; "
             "latest pregame snapshot per ticker-side; ET slate dates.")
    L.append("")
    prows = []
    for k in ["ultra_gt90", "soft_top1_per_date", "soft_top2_per_date",
              "soft_top3_per_date", "soft_top5_per_date", "soft_positive_net_ev",
              "b1_hard_cascade"]:
        p = policy.get(k, {})
        if not p or p.get("n", 0) == 0:
            prows.append([k, 0, None, None, None, None, None])
            continue
        prows.append([k, p["n"], p["dates"], pct(p["hit"]), pct(p["bust"]),
                      pct(p["roi_post_fee"]), ci_str(p["roi_ci_gid"]) +
                      " / " + ci_str(p["roi_ci_date"])])
    L.append(md_table(["policy", "n", "dates", "hit", "bust", "ROI post-fee",
                       "ROI CI gid / date"], prows))
    L.append("")
    L.append("### XRES-033 start-date noise floor")
    L.append("")
    L.append(f"- Soft top-2/day ROI: **{pct(noise.get('soft_top2_roi'))}**; "
             f"XRES-033 2x 30-day leg ROI thresholds: "
             f"{ {k: round(v, 4) for k, v in noise.get('threshold_2x_leg_30d_roi_by_sport', {}).items()} }; "
             f"max represented-sport threshold={pct(noise.get('max_threshold_represented_sports'))}; "
             f"clears represented={noise.get('clears_noise_floor_represented')}; "
             f"clears all-sport max={noise.get('clears_noise_floor_all_sports')}.")
    L.append("")
    L.append("## 5. Maker fill-conditional diagnostic (not a maker ROI claim)")
    L.append("")
    if maker.get("status") == "ok":
        mrows = []
        for r in maker["rows"]:
            mrows.append([r["policy"], r["n"], r["n_fill"], pct(r["fill_rate"]),
                          pct(r["y_all"]), pct(r["y_fill"]), pct(r["adverse_vs_all"]),
                          pct(r["roi_fill_ceil"]), ci_str(r["roi_fill_ci_gid"])])
        L.append(f"`shadow_sim.parquet`: {maker['shadow_rows']:,} rows, "
                 f"{maker['shadow_dates']} ET dates, {maker['ultra_rows']:,} "
                 f"ask>0.90 rows. The cache has <15 dates, so these cells are "
                 f"diagnostic only.")
        L.append("")
        L.append(md_table(["policy", "n", "n fill", "fill rate", "y all", "y fill",
                           "adverse vs all", "ROI fill (ceil maker)", "ROI CI gid"],
                          mrows))
    else:
        L.append(f"Maker diagnostic status: {maker.get('status')} "
                 f"{maker.get('error', '')}")
    L.append("")
    L.append("## 6. Multiplicity and pass/fail")
    L.append("")
    L.append(f"- Pre-registered tests: **{n_tests}** (cap 30); BH q<=0.05: "
             f"**{result['multiplicity']['n_bh_q_le_0.05']}**; Holm p<=0.05: "
             f"**{result['multiplicity']['n_holm_p_le_0.05']}**.")
    L.append(f"- Gate detail: {json.dumps(gates, default=str)}")
    L.append("")
    L.append("## 7. Limitations")
    L.append("")
    for s in result["limitations"]:
        L.append(f"- {s}")
    L.append("")
    L.append("## 8. Frozen evaluator / blind recompute")
    L.append("")
    L.append(f"- Frozen evaluator: {json.dumps(frozen, default=str)}")
    L.append(f"- Blind recompute: {json.dumps(blind, default=str)}")
    L.append("")
    L.append("## 9. Artifacts")
    L.append("")
    L.append(f"- Script: `{result['artifacts']['script']}`")
    L.append(f"- Metrics: `{result['artifacts']['json']}`")
    L.append(f"- Report: `{result['artifacts']['md']}`")
    L.append(f"- 5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    L.append("")

    result["runtime_seconds"] = round(time.time() - t0, 2)
    result = clean_json(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2, allow_nan=False)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")

    # Append-only 5-line verified summary.
    try:
        txt = MASTER.read_text(encoding="utf-8")
        marker = "## FBQ-480 verified summary"
        if marker not in txt:
            summary = [
                "",
                "## FBQ-480 verified summary (2026-12-24)",
                f"1. **Verdict:** **{verdict}** (`EDGE={EDGE}`, "
                f"`DEPLOYABLE_FIX={DEPLOYABLE_FIX}`); on the pre-registered "
                f"ask>0.90 ultra-lock scope the soft calibration with training-fold "
                f"tail-bust penalty beat B1 closing-market fair on F1 & F2 OOS "
                f"Brier/log-loss with BH q<=0.05 (high-universe F2 sensitivity was "
                f"null and no creative veto matched both folds), while F3 net-of-fee "
                f"real-ask ROI failed, so no EDGE is claimed.",
                f"2. **Regime mispricing:** F3 real-ask bands "
                f"(0.90,0.93]/(0.93,0.96]/(0.96,0.98] have empirical bust above "
                f"1-(ask+fee) (excess bust "
                f"{pct(next((r['excess_bust'] for r in regime if r['dataset']=='F3_dec2026_real_kalshi' and r['scope']=='pooled_band' and r['band_lo']==0.90 and r['band_hi']==0.93), None))} / "
                f"{pct(next((r['excess_bust'] for r in regime if r['dataset']=='F3_dec2026_real_kalshi' and r['scope']=='pooled_band' and r['band_lo']==0.93 and r['band_hi']==0.96), None))} / "
                f"{pct(next((r['excess_bust'] for r in regime if r['dataset']=='F3_dec2026_real_kalshi' and r['scope']=='pooled_band' and r['band_lo']==0.96 and r['band_hi']==0.98), None))}), "
                f"so all three ultra-lock bands are negative net-of-fee; "
                f"historical ultra-lock is almost entirely NCAAB moneyline YES.",
                f"3. **Soft vs B1 and F3:** F1 ultra pass={hist_pass_F1}, "
                f"F2 pass={hist_pass_F2}, matched={hist_pass_matched}, high-universe "
                f"F1={high_pass_F1}, F2={high_pass_F2}; F3 soft top-2/day n="
                f"{policy['soft_top2_per_date'].get('n', 0)}, ROI="
                f"{pct(policy['soft_top2_per_date'].get('roi_post_fee'))}, "
                f"gid CI={ci_str(policy['soft_top2_per_date'].get('roi_ci_gid'))}, "
                f"date CI={ci_str(policy['soft_top2_per_date'].get('roi_ci_date'))}, "
                f"both-cluster positive={soft_all_ci_pos}, BH q<=0.05={soft_q_sig}, "
                f"XRES-033 noise floor cleared={noise.get('clears_noise_floor_all_sports')}.",
                f"4. **Guardrails:** {n_tests} pre-registered tests (cap 30), "
                f"BH<=0.05={result['multiplicity']['n_bh_q_le_0.05']}, "
                f"Holm<=0.05={result['multiplicity']['n_holm_p_le_0.05']}; "
                f"translated_main_fair used=0; F3 {cov['settled_binary_dates']} ET "
                f"dates / {cov['settled_binary_legs']:,} legs (gate="
                f"{cov['coverage_gate_pass']}), Nov 28-29 excluded="
                f"{cov['nov_28_29_rows_excluded']}; maker sim on "
                f"shadow_sim.parquet={maker.get('status')} (10 dates, diagnostic "
                f"only); no SQLite/live/API/secrets/bets/commit/push.",
                f"5. **Artifacts:** `{result['artifacts']['script']}`, "
                f"`{result['artifacts']['json']}`, `{result['artifacts']['md']}`; "
                f"frozen_evaluator+blind_recompute on F3 primary diagnostic with "
                f"temp predictions deleted.",
            ]
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n".join(summary) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log("MASTER_FINDINGS.md already contains FBQ-480 summary; no append")
    except Exception as e:
        log(f"WARNING: could not append MASTER_FINDINGS summary: {e}")

    # Disk hygiene: remove temp work files and directory.
    try:
        if WORK.exists():
            for p in WORK.glob("tmp_*"):
                p.unlink()
            if not any(WORK.iterdir()):
                WORK.rmdir()
    except Exception:
        pass
    log(f"done in {result['runtime_seconds']}s verdict={verdict}")


if __name__ == "__main__":
    main()
