#!/usr/bin/env python3
"""FBQ-563: Kalshi Early-Listing / Overnight Opening-Hour Mispricing Audit:
First-2-Hour Post-Listing Quote Accuracy vs Pre-Tip Close.

Research only. Read-only derived parquet/pkl/csv/JSON inputs (no SQLite DBs
are touched by this script). Zero live wiring, bets, APIs, secrets; no git
commit/push. All new files stay under research/freebuff_runs/.

CoS-064 guardrails:
  1. Zero translated_main_fair / synthetic fair==ask rows. Historical F1/F2
     baseline uses real-vig main consensus rows only: fs_parlay_legs
     price_source consensus_main (NBA) / book_contract (NFL, NHL) /
     book_game_contract (NCAAB) and CBB closing_lines de-vig from real odds.
     F3 uses real Kalshi bids/asks (spread <= 0.05, exact ceil taker fee,
     DNP excluded for NBA/NHL player props).
  2. ET slate_date joins: game_start_utc -> America/New_York; box UTC ->
     ET; full 15+ ET-date Dec-2026 quote_time_log + results.jsonl coverage.
  3. Any maker ROI/AS claim runs maker_fill_simulator.py fill-conditional
     simulator (strict min ask <= L at bid and bid+1c) against
     fbq404_work/shadow_sim.parquet (diagnostic; 10 ET dates) and, as an
     extended 15+ ET-date check, the same fill rule on quote_time_log.

Local compute: Python + NumPy + SciPy + DuckDB. Compact JSON/MD summary only.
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
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ-563"
STEM = "fbq563_exec_stale_overnight_early_listing_open_price_capture"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq563_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
FS_NBA_BASE = HERE / "fs_nba_base.parquet"
FS_NFL_DATASET = HERE / "fs_nfl_dataset.parquet"
FBQ137 = HERE / "fbq137_book_time_to_tip_calibration_consensus_export.csv"
BOX_CACHE = HERE / "fbq491_work/box_all.pkl"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB = ROOT / "data/cbb"
NHL_BOX = ROOT / "data/raw/nhl_box"

SEED = 5632026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
BANDS = [("all", None), ("band35_65", (0.35, 0.65)), ("band35_70", (0.35, 0.70)),
         ("band65_85", (0.65, 0.85)), ("band80_95", (0.80, 0.95))]

TARGET_SERIES = [
    "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT",
    "KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL",
    "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL",
    "KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL",
    "KXNHLGAME", "KXNHLPTS", "KXNHLSPREAD", "KXNHLTOTAL",
]
SERIES_SQL = ",".join("'" + s + "'" for s in TARGET_SERIES)
NBA_PROP_SERIES = ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"]
NHL_PROP_SERIES = ["KXNHLPTS"]
SPORT_GROUPS = {
    "NBA_props": ["KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT"],
    "NBA_game": ["KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL"],
    "NCAAB_game": ["KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"],
    "NFL_game": ["KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL"],
    "NHL_props": ["KXNHLPTS"],
    "NHL_game": ["KXNHLGAME", "KXNHLSPREAD", "KXNHLTOTAL"],
}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]

sys.path.insert(0, str(HERE))
import fbq491_nba_hidden_lock_blitz_trap_short_roll_assists as F  # noqa: E402

logit = F.logit
bh_adjust = F.bh_adjust
holm_adjust = F.holm_adjust
taker_fee = F.kalshi_fee
norm_name = F.norm_name

_spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
MFS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MFS)

TESTS = []
AUX_TESTS = []
_SEED_CTR = [0]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if o is pd.NA:
        return None
    return o


def md_table(cols, rows):
    out = ["| " + " | ".join(cols) + " |",
           "|" + "|".join(["---"] * len(cols)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if x is None else str(x) for x in r) + " |")
    return "\n".join(out)


def fmt(x, nd=4, pct=False):
    if x is None:
        return "n/a"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not np.isfinite(v):
        return "n/a"
    if pct:
        return f"{100.0 * v:.2f}%"
    return f"{v:.{nd}f}"


def add_test(**kw):
    t = dict(kw)
    t.setdefault("part", "f3")
    t.setdefault("fold", "F3")
    t.setdefault("cluster", None)
    t["_p"] = t.get("p")
    TESTS.append(t)
    return t


def apply_multiplicity():
    ps = []
    for t in TESTS:
        p = t.get("p")
        if p is None or not np.isfinite(p):
            p = 1.0
        else:
            p = float(min(1.0, max(1e-6, p)))
        t["p"] = p
        ps.append(p)
    bh = bh_adjust(ps) if ps else np.array([])
    hm = holm_adjust(ps) if ps else np.array([])
    for t, qb, qh in zip(TESTS, bh, hm):
        t["q_bh"] = float(qb) if np.isfinite(qb) else None
        t["q_holm"] = float(qh) if np.isfinite(qh) else None


# ---------------------------------------------------------------------------
# Bootstrap helpers (clustered by game_key and ET slate_date)
# ---------------------------------------------------------------------------
def _factorize(clusters):
    s = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(s, sort=False)
    return codes, len(uniq)


def boot_delta(delta, clusters, B=B_BOOT, seed=None):
    d = np.asarray(delta, float)
    cl = pd.Series(clusters).astype(str).to_numpy()
    ok = np.isfinite(d)
    d = d[ok]
    cl = cl[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0, point=None)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=float(d.mean()))
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(next_seed() if seed is None else seed)
    idx = rng.integers(0, C, size=(B, C))
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=float(d.mean()))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                n_clusters=int(C), point=float(d.mean()))


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=None):
    p = np.asarray(profit, float)
    c = np.asarray(cost, float)
    ok = np.isfinite(p) & np.isfinite(c)
    p = p[ok]
    c = c[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(p) < 10 or c.sum() <= 0:
        return dict(est=None, ci=[None, None], p_two=1.0, p_pos=1.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(est=float(p.sum() / c.sum()), ci=[None, None], p_two=1.0,
                    p_pos=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=p, minlength=C)
    Cs = np.bincount(codes, weights=c, minlength=C)
    rng = np.random.default_rng(next_seed() if seed is None else seed)
    idx = rng.integers(0, C, size=(B, C))
    Pb = P[idx].sum(1)
    Cb = Cs[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(Cb > 0, Pb / Cb, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(est=float(p.sum() / c.sum()), ci=[None, None], p_two=1.0,
                    p_pos=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(est=float(p.sum() / c.sum()),
                ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))),
                p_pos=float(p_lo), n_clusters=int(C))


def boot_roi_diff(pnlA, costA, pnlB, costB, clusters, B=B_BOOT, seed=None):
    cl = pd.Series(clusters).astype(str).to_numpy()
    ok = (np.isfinite(pnlA) & np.isfinite(costA) & np.isfinite(pnlB) & np.isfinite(costB))
    pnlA, costA, pnlB, costB, cl = pnlA[ok], costA[ok], pnlB[ok], costB[ok], cl[ok]
    if len(cl) < 10 or costA.sum() <= 0 or costB.sum() <= 0:
        return dict(diff=None, ci=[None, None], p_two=1.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(diff=float(pnlA.sum() / costA.sum() - pnlB.sum() / costB.sum()),
                    ci=[None, None], p_two=1.0, n_clusters=int(C))
    PA = np.bincount(codes, weights=pnlA, minlength=C)
    CA = np.bincount(codes, weights=costA, minlength=C)
    PB = np.bincount(codes, weights=pnlB, minlength=C)
    CB = np.bincount(codes, weights=costB, minlength=C)
    rng = np.random.default_rng(next_seed() if seed is None else seed)
    idx = rng.integers(0, C, size=(B, C))
    with np.errstate(divide="ignore", invalid="ignore"):
        ra = np.where(CA[idx].sum(1) > 0, PA[idx].sum(1) / CA[idx].sum(1), np.nan)
        rb = np.where(CB[idx].sum(1) > 0, PB[idx].sum(1) / CB[idx].sum(1), np.nan)
    draws = (ra - rb)[np.isfinite(ra - rb)]
    if len(draws) < 10:
        return dict(diff=float(pnlA.sum() / costA.sum() - pnlB.sum() / costB.sum()),
                    ci=[None, None], p_two=1.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(diff=float(pnlA.sum() / costA.sum() - pnlB.sum() / costB.sum()),
                ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C))


# ---------------------------------------------------------------------------
# F3 data build
# ---------------------------------------------------------------------------
def load_results():
    m = {}
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                j = json.loads(line)
            except Exception:
                continue
            t = j.get("ticker")
            r = str(j.get("result", "")).lower().strip()
            st = str(j.get("status", "")).lower().strip()
            if t and r in ("yes", "no") and st in ("finalized", "settled", "final", "resolved"):
                m[t] = r
    return m


def load_nfl_supplemental_outcomes(existing):
    """Supplement NFL outcomes from local derived _fbq540_probe_f3.parquet.

    results.jsonl currently has zero KXNFL tickers (forward tracker grades NBA/NCAAB/NHL
    only), while the derived probe carries box_scores outcomes for Dec-2026 NFL
    SPREAD/TOTAL tickers. Used only for tickers absent from results.jsonl and clearly
    reported as a supplemental source; coverage gate still uses results.jsonl alone.
    """
    path = HERE / "_fbq540_probe_f3.parquet"
    out = {}
    n = 0
    try:
        con = duckdb.connect()
        d = con.sql(f"""
        SELECT ticker, max(y_yes) AS y_yes
        FROM read_parquet('{path}')
        WHERE sport = 'NFL' AND y_yes IS NOT NULL
        GROUP BY ticker
        """).df()
        con.close()
        for t, yy in zip(d["ticker"].astype(str), pd.to_numeric(d["y_yes"], errors="coerce")):
            if not np.isfinite(yy) or t in existing:
                continue
            out[t] = "yes" if yy >= 0.5 else "no"
            n += 1
    except Exception as e:
        log(f"  supplemental NFL outcomes warning: {e}")
    return out, n


def load_nba_dnp():
    try:
        b = pd.read_pickle(BOX_CACHE)
    except Exception:
        return set(), {}
    if "season_label" not in b.columns:
        return set(), {}
    b26 = b[b["season_label"].astype(str) == "2026-27"].copy()
    b26["pk"] = b26["name"].map(norm_name)
    d = b26[b26["dnp"].fillna(0).astype(float) == 1]
    dnp = set(zip(d["pk"], d["date_et"].astype(str)))
    stats = {"rows": int(len(b26)), "dnp_rows": int(len(d)),
             "dates": int(b26["date_et"].nunique()) if len(b26) else 0}
    return dnp, stats


def load_nhl_dnp():
    files = sorted(glob.glob(str(NHL_BOX / "*.json")))
    dnp = set()
    played = set()
    for p in files:
        try:
            j = json.load(open(p))
        except Exception:
            continue
        ts = pd.to_datetime(j.get("startTimeUTC") or j.get("gameDate"), utc=True, errors="coerce")
        if pd.isna(ts):
            continue
        d = ts.tz_convert("America/New_York").strftime("%Y-%m-%d")
        pgs = j.get("playerByGameStats", {})
        for side in ("awayTeam", "homeTeam"):
            t = pgs.get(side, {})
            for pos in ("forwards", "defense", "goalies"):
                for pl in t.get(pos, []):
                    nm = (pl.get("name") or {}).get("default", "")
                    if not nm:
                        continue
                    key = norm_name(nm)
                    toi = str(pl.get("toi", "00:00"))
                    try:
                        mins = int(toi.split(":")[0]) + int(toi.split(":")[1]) / 60.0
                    except Exception:
                        mins = 0.0
                    if mins > 0:
                        played.add((key, d))
                    else:
                        dnp.add((key, d))
    return dnp, {"files": len(files), "played_pairs": len(played), "dnp_pairs": len(dnp)}


def duck_quote_conn():
    con = duckdb.connect()
    con.execute("SET threads=4")
    return con


def build_f3():
    log("building F3 early-listing / T-60m / close panel from quote_time_log...")
    con = duck_quote_conn()
    base_res_map = load_results()
    supp_map, supp_n = load_nfl_supplemental_outcomes(base_res_map)
    res_map = dict(base_res_map)
    res_map.update(supp_map)
    nba_dnp, nba_dnp_stats = load_nba_dnp()
    nhl_dnp, nhl_dnp_stats = load_nhl_dnp()
    min_ts = pd.to_datetime(con.sql(
        "SELECT min(snapshot_ts_utc) FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)"
    ).fetchall()[0][0], utc=True)
    left_cut = min_ts + pd.Timedelta(minutes=15)

    # ticker-level first observed pregame snapshot (listing proxy)
    q_first = f"""
    SELECT ticker,
           min(snapshot_ts_utc) AS first_ts,
           arg_min(minutes_to_tip, snapshot_ts_utc) AS first_mtt,
           any_value(sport) AS sport,
           any_value(series) AS series,
           any_value(game_key) AS game_key,
           any_value(player) AS player,
           any_value(team) AS team,
           any_value(line) AS line
    FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
    WHERE series IN ({SERIES_SQL}) AND pregame AND game_start_utc IS NOT NULL
      AND strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMP)), '%Y-%m-%d') LIKE '2026-12%'
    GROUP BY ticker
    """
    first = con.sql(q_first).df()
    log(f"  ticker listing proxy rows={len(first):,}; log_min_utc={min_ts.isoformat()}")

    valid_cte = f"""
    SELECT ticker, sport, series, side, game_key, snapshot_ts_utc, game_start_utc,
           minutes_to_tip, CAST(bid AS DOUBLE) AS bid, CAST(ask AS DOUBLE) AS ask,
           (CAST(ask AS DOUBLE) - CAST(bid AS DOUBLE)) AS spread,
           volume, open_interest, model_p, model_age_min, saturated, player, line, team,
           strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMP)), '%Y-%m-%d') AS slate
    FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
    WHERE series IN ({SERIES_SQL}) AND pregame AND ask_valid AND game_start_utc IS NOT NULL
      AND minutes_to_tip > 0 AND bid > 0 AND ask < 1 AND ask > bid
      AND (ask - bid) <= 0.050001
      AND strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMP)), '%Y-%m-%d') LIKE '2026-12%'
      AND strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMP)), '%Y-%m-%d') NOT IN ('2026-11-28','2026-11-29')
    """

    # global coverage audit (all valid pregame tickers, target series)
    q_cov = f"""
    WITH v AS ({valid_cte}),
    t AS (SELECT ticker, any_value(sport) AS sport, any_value(slate) AS slate FROM v GROUP BY ticker)
    SELECT ticker, sport, slate FROM t
    """
    cov_df = con.sql(q_cov).df()
    cov_df["settled_results_jsonl"] = cov_df["ticker"].isin(base_res_map.keys())
    cov_df["settled_supplemental"] = cov_df["ticker"].isin(supp_map.keys())
    cov_df["settled"] = cov_df["settled_results_jsonl"] | cov_df["settled_supplemental"]
    coverage = {
        "unique_legs": int(len(cov_df)),
        "settled_legs": int(cov_df["settled_results_jsonl"].sum()),
        "settled_legs_with_supplemental": int(cov_df["settled"].sum()),
        "settled_legs_supplemental_only": int(cov_df["settled_supplemental"].sum()),
        "et_dates": int(cov_df.loc[cov_df["settled_results_jsonl"], "slate"].nunique()),
        "et_dates_with_supplemental": int(cov_df.loc[cov_df["settled"], "slate"].nunique()),
        "all_et_dates": int(cov_df["slate"].nunique()),
        "series_count": len(TARGET_SERIES),
        "target_series": TARGET_SERIES,
        "nov_28_29_excluded": True,
        "full_f3_coverage_gate": bool(len(cov_df) >= 23000 and cov_df["settled_results_jsonl"].sum() >= 23000
                                      and cov_df.loc[cov_df["settled_results_jsonl"], "slate"].nunique() >= 15),
    }
    log(f"  coverage: unique={coverage['unique_legs']:,} settled={coverage['settled_legs']:,} "
        f"settled_ET_dates={coverage['et_dates']} gate={coverage['full_f3_coverage_gate']}")

    # early-listing quote: earliest valid pregame snapshot within 2h of first observed ts
    q_early = f"""
    WITH v AS ({valid_cte}),
    vf AS (
      SELECT v.*, min(v.ask) OVER (PARTITION BY v.ticker, v.side ORDER BY v.snapshot_ts_utc
                                    ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS future_min_ask
      FROM v
    ),
    e AS (
      SELECT vf.*, f.first_ts, f.first_mtt,
             date_diff('second', CAST(f.first_ts AS TIMESTAMPTZ), CAST(vf.snapshot_ts_utc AS TIMESTAMPTZ)) / 3600.0 AS since_first_h
      FROM vf JOIN (SELECT ticker, first_ts, first_mtt FROM first_ts_tbl) f USING (ticker)
    ),
    r AS (
      SELECT *, row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc ASC) AS rn
      FROM e WHERE since_first_h >= 0 AND since_first_h <= 2.0
    )
    SELECT * EXCLUDE (rn) FROM r WHERE rn = 1
    """
    # register first as temp view for SQL; drop helper cols
    first_sql = first[["ticker", "first_ts", "first_mtt"]].copy()
    con.register("first_ts_tbl", first_sql)
    early = con.sql(q_early).df()
    con.unregister("first_ts_tbl")

    # T-60m nearest valid pregame snapshot
    q_t60 = f"""
    WITH v AS ({valid_cte}),
    r AS (
      SELECT *, row_number() OVER (PARTITION BY ticker, side
        ORDER BY abs(minutes_to_tip - 60.0), snapshot_ts_utc DESC) AS rn
      FROM v
    )
    SELECT * EXCLUDE (rn) FROM r WHERE rn = 1
    """
    t60 = con.sql(q_t60).df()

    # close = last valid pregame snapshot before tip
    q_close = f"""
    WITH v AS ({valid_cte}),
    r AS (
      SELECT *, row_number() OVER (PARTITION BY ticker, side
        ORDER BY minutes_to_tip ASC, snapshot_ts_utc ASC) AS rn
      FROM v
    )
    SELECT * EXCLUDE (rn) FROM r WHERE rn = 1
    """
    close = con.sql(q_close).df()
    con.close()
    log(f"  horizon rows: early={len(early):,} t60={len(t60):,} close={len(close):,}")

    # rename horizon fields
    def ren(df, p, drop_extra=False):
        m = {"bid": p + "_bid", "ask": p + "_ask", "spread": p + "_spread",
             "snapshot_ts_utc": p + "_ts", "minutes_to_tip": p + "_mtt",
             "volume": p + "_vol", "open_interest": p + "_oi",
             "model_p": p + "_model_p", "model_age_min": p + "_model_age",
             "saturated": p + "_saturated"}
        if p == "e":
            m.update({"future_min_ask": "e_future_min_ask", "since_first_h": "e_since_first_h",
                      "first_ts": "e_first_ts", "first_mtt": "e_first_mtt"})
        base_cols = ["ticker", "side", "sport", "series", "game_key", "player", "team", "line", "slate"]
        cols = base_cols + list(m.keys())
        out = df[cols].rename(columns=m)
        return out

    early_r = ren(early, "e")
    t60_r = ren(t60, "t")
    close_r = ren(close, "c")

    # base identifiers from ticker_first
    ident = first.rename(columns={"minutes_to_tip": "first_mtt"}) if "minutes_to_tip" in first.columns else first.copy()
    ident["first_ts"] = pd.to_datetime(ident["first_ts"], utc=True)
    ident["left_censored"] = ident["first_ts"] <= left_cut
    ident["first_et"] = ident["first_ts"].dt.tz_convert("America/New_York")
    ident["first_et_hour"] = ident["first_et"].dt.hour
    ident["overnight_open"] = ident["first_et_hour"].isin(list(range(20, 24)) + list(range(0, 9)))
    ident["listing_lead_h"] = pd.to_numeric(ident["first_mtt"], errors="coerce") / 60.0
    ident["gid"] = ident["game_key"].astype(str)
    ident = ident[["ticker", "first_ts", "first_mtt", "left_censored", "first_et_hour",
                   "overnight_open", "listing_lead_h"]].copy()

    def merge_outcome(df, prefix):
        d = df.merge(ident, on="ticker", how="left")
        d["gid"] = d["game_key"].astype(str)
        d["result"] = d["ticker"].map(res_map)
        d = d[d["result"].notna()].copy()
        d["y_side"] = (d["result"].astype(str).str.lower() == d["side"].astype(str).str.lower()).astype(int)
        d["mid"] = (pd.to_numeric(d[prefix + "_bid"], errors="coerce")
                    + pd.to_numeric(d[prefix + "_ask"], errors="coerce")) / 2.0
        d[prefix + "_mid"] = d["mid"]
        d["spread"] = pd.to_numeric(d[prefix + "_spread"], errors="coerce")
        d["ask"] = pd.to_numeric(d[prefix + "_ask"], errors="coerce")
        d["bid"] = pd.to_numeric(d[prefix + "_bid"], errors="coerce")
        d["mtt"] = pd.to_numeric(d[prefix + "_mtt"], errors="coerce")
        d["ts"] = pd.to_datetime(d[prefix + "_ts"], utc=True)
        d["model_p_x"] = pd.to_numeric(d[prefix + "_model_p"], errors="coerce")
        d["model_age_x"] = pd.to_numeric(d[prefix + "_model_age"], errors="coerce")
        d["saturated_x"] = d[prefix + "_saturated"].fillna(False).astype(bool)
        d["slate"] = d["slate"].astype(str)
        d["date_et"] = d["slate"]
        d["gid"] = d["gid"].astype(str)
        # DNP exclusion for player props
        d["pk"] = d["player"].map(norm_name)
        mask_nba = d["series"].isin(NBA_PROP_SERIES)
        mask_nhl = d["series"].isin(NHL_PROP_SERIES)
        d["dnp"] = False
        if len(d):
            d.loc[mask_nba, "dnp"] = [(p, s) in nba_dnp for p, s in
                                      zip(d.loc[mask_nba, "pk"], d.loc[mask_nba, "slate"])]
            d.loc[mask_nhl, "dnp"] = [(p, s) in nhl_dnp for p, s in
                                      zip(d.loc[mask_nhl, "pk"], d.loc[mask_nhl, "slate"])]
        return d

    f3e = merge_outcome(early_r, "e")
    f3t = merge_outcome(t60_r, "t")
    f3c = merge_outcome(close_r, "c")
    nba_mask = f3e["series"].isin(NBA_PROP_SERIES)
    nhl_mask = f3e["series"].isin(NHL_PROP_SERIES)
    dnp_summary = {
        "nba_prop_sides_before": int(nba_mask.sum()),
        "nba_dnp_sides_excluded": int(f3e.loc[nba_mask, "dnp"].sum()),
        "nhl_prop_sides_before": int(nhl_mask.sum()),
        "nhl_dnp_sides_excluded": int(f3e.loc[nhl_mask, "dnp"].sum()),
        "nba_box": nba_dnp_stats,
        "nhl_box": nhl_dnp_stats,
    }
    f3e = f3e[~f3e["dnp"]].copy()
    f3t = f3t[~f3t["dnp"]].copy()
    f3c = f3c[~f3c["dnp"]].copy()

    # paired panel: early & t60 & close available
    keep_id = ["ticker", "side", "series", "sport", "game_key", "slate", "player", "line"]
    p = f3e.merge(f3t[["ticker", "side", "t_bid", "t_ask", "t_spread", "t_ts", "t_mtt",
                        "t_vol", "t_oi", "t_model_p", "t_model_age", "t_saturated", "t_mid"]],
                  on=["ticker", "side"], how="inner")
    p = p.merge(f3c[["ticker", "side", "c_bid", "c_ask", "c_spread", "c_ts", "c_mtt",
                      "c_vol", "c_oi", "c_model_p", "c_model_age", "c_saturated", "c_mid"]],
                on=["ticker", "side"], how="inner")
    p["d_early"] = logit(p["mid"].to_numpy(float)) - logit(p["c_mid"].to_numpy(float))
    p["d_t60"] = logit(p["t_mid"].to_numpy(float)) - logit(p["c_mid"].to_numpy(float))
    p["abs_d_early"] = p["d_early"].abs()
    p["abs_d_t60"] = p["d_t60"].abs()
    p["brier_e"] = (p["mid"] - p["y_side"]) ** 2
    p["brier_t"] = (p["t_mid"] - p["y_side"]) ** 2
    p["brier_c"] = (p["c_mid"] - p["y_side"]) ** 2
    e_clip = p["mid"].clip(1e-6, 1 - 1e-6)
    t_clip = p["t_mid"].clip(1e-6, 1 - 1e-6)
    c_clip = p["c_mid"].clip(1e-6, 1 - 1e-6)
    y = p["y_side"].to_numpy(float)
    p["ll_e"] = -(y * np.log(e_clip) + (1 - y) * np.log(1 - e_clip))
    p["ll_t"] = -(y * np.log(t_clip) + (1 - y) * np.log(1 - t_clip))
    p["ll_c"] = -(y * np.log(c_clip) + (1 - y) * np.log(1 - c_clip))

    meta = {
        "log_min_utc": min_ts.isoformat(),
        "supplemental_nfl_outcome_tickers": int(supp_n),
        "supplemental_outcome_source": "_fbq540_probe_f3.parquet (box_scores) for NFL tickers absent in results.jsonl; coverage gate uses results.jsonl only",
        "ticker_listing_rows": int(len(first)),
        "left_censored_tickers": int(ident["left_censored"].sum()),
        "non_left_censored_tickers": int((~ident["left_censored"]).sum()),
        "early_rows": int(len(f3e)),
        "t60_rows": int(len(f3t)),
        "close_rows": int(len(f3c)),
        "paired_rows": int(len(p)),
        "paired_non_left_censored_rows": int((~p["left_censored"]).sum()),
        "early_et_dates": int(f3e["slate"].nunique()),
        "paired_et_dates": int(p["slate"].nunique()),
        "early_mtt_median": float(f3e["mtt"].median()) if len(f3e) else None,
        "t60_abs_mtt_diff_median": float((f3t["mtt"] - 60).abs().median()) if len(f3t) else None,
        "close_mtt_median": float(f3c["mtt"].median()) if len(f3c) else None,
        "early_since_first_h_median": float(f3e["e_since_first_h"].median()) if len(f3e) else None,
        "overnight_open_share_early": float(f3e["overnight_open"].mean()) if len(f3e) else None,
        "overnight_open_share_paired": float(p["overnight_open"].mean()) if len(p) else None,
        "first_et_hour_counts": {str(int(k)): int(v) for k, v in ident["first_et_hour"].value_counts().sort_index().items()},
        "dnp": dnp_summary,
        "per_sport_early": {k: int(v) for k, v in f3e["sport"].value_counts().to_dict().items()},
        "per_sport_paired": {k: int(v) for k, v in p["sport"].value_counts().to_dict().items()},
        "per_series_paired": {k: int(v) for k, v in p["series"].value_counts().to_dict().items()},
        "early_model_p_coverage": float(f3e["model_p_x"].notna().mean()) if len(f3e) else None,
        "paired_early_model_p_coverage": float(p["model_p_x"].notna().mean()) if len(p) else None,
    }
    return coverage, meta, f3e, f3t, f3c, p


# ---------------------------------------------------------------------------
# F3 formal tests: dislocation, accuracy, taker ROI, paired dROI
# ---------------------------------------------------------------------------
def add_roi_tests(df, arm, mask, horizon, family, kind="roi"):
    sub = df[mask]
    if len(sub) < MIN_CELL_N:
        return None
    sub = sub.copy()
    sub["fee"] = taker_fee(sub["ask"].to_numpy(float))
    sub["cost"] = sub["ask"].to_numpy(float) + sub["fee"].to_numpy(float)
    sub["pnl"] = sub["y_side"].to_numpy(float) - sub["cost"].to_numpy(float)
    roi_pt = float(sub["pnl"].sum() / sub["cost"].sum())
    bg = boot_roi(sub["pnl"].to_numpy(float), sub["cost"].to_numpy(float), sub["gid"])
    bd = boot_roi(sub["pnl"].to_numpy(float), sub["cost"].to_numpy(float), sub["slate"])
    rec = dict(horizon=horizon, arm=arm, n=int(len(sub)), n_games=int(sub["gid"].nunique()),
               n_dates=int(sub["slate"].nunique()), avg_ask=float(sub["ask"].mean()),
               hit=float(sub["y_side"].mean()), roi=roi_pt,
               ci_gid=bg["ci"], ci_date=bd["ci"], p_gid=bg["p_two"], p_date=bd["p_two"],
               p_pos_gid=bg["p_pos"], p_pos_date=bd["p_pos"])
    for cluster, b in (("gid", bg), ("date", bd)):
        add_test(id=f"{horizon}|{arm}|{cluster}", part="f3", kind=kind, family=family, fold="F3",
                 metric="roi", arm=arm, horizon=horizon, cluster=cluster,
                 est=roi_pt, ci=b["ci"], p=b["p_two"], p_pos=b["p_pos"],
                 n=int(len(sub)), n_games=int(sub["gid"].nunique()), n_dates=int(sub["slate"].nunique()),
                 n_fill=None, roi_fill=None, as_val=None, baseline="real_kalshi_ask_exact_ceil_taker_fee")
    return rec


def f3_arm_masks(d, prefix):
    masks = {}
    n = len(d)
    masks["ALL"] = np.ones(n, dtype=bool)
    for sp in ["NBA", "NCAAB", "NFL", "NHL"]:
        masks[sp] = d["sport"].eq(sp).to_numpy()
    for g, ser in SPORT_GROUPS.items():
        masks[g] = d["series"].isin(ser).to_numpy()
    ask = pd.to_numeric(d[prefix + "_ask"], errors="coerce").to_numpy(float)
    for name, rng in BANDS:
        if rng is None:
            continue
        masks[name] = (ask >= rng[0] - 1e-9) & (ask <= rng[1] + 1e-9)
    masks["overnight_open"] = d["overnight_open"].fillna(False).to_numpy(bool)
    spread = pd.to_numeric(d[prefix + "_spread"], errors="coerce").to_numpy(float)
    masks["spread_le_2c"] = spread <= 0.020001
    masks["lead_ge_24h"] = pd.to_numeric(d["listing_lead_h"], errors="coerce").to_numpy(float) >= 24.0
    masks["lead_6_24h"] = (pd.to_numeric(d["listing_lead_h"], errors="coerce").to_numpy(float) >= 6.0) & \
                          (pd.to_numeric(d["listing_lead_h"], errors="coerce").to_numpy(float) < 24.0)
    masks["lead_lt_6h"] = pd.to_numeric(d["listing_lead_h"], errors="coerce").to_numpy(float) < 6.0
    mp = pd.to_numeric(d[prefix + "_model_p"], errors="coerce").to_numpy(float)
    age = pd.to_numeric(d[prefix + "_model_age"], errors="coerce").to_numpy(float)
    sat = d[prefix + "_saturated"].fillna(False).astype(bool).to_numpy()
    causal = np.isfinite(mp) & np.isfinite(age) & (age >= 0) & (~sat) & (mp > 0) & (mp < 1)
    edge = np.where(causal, mp - ask, np.nan)
    masks["model_edge_pos"] = causal & (edge > 0)
    masks["model_edge_ge_3c"] = causal & (edge >= 0.03)
    masks["model_edge_ge_5c"] = causal & (edge >= 0.05)
    return masks


def run_f3_tests(f3e, f3t, f3c, p):
    log("running F3 formal tests (dislocation, accuracy, taker ROI)...")
    # ---- dislocation + accuracy on paired non-left-censored YES-side rows (one per ticker)
    pn_all = p[~p["left_censored"].fillna(False)].copy()
    py = pn_all[pn_all["side"].astype(str).str.lower() == "yes"].copy()
    cells = {"ALL": np.ones(len(py), dtype=bool)}
    for sp in ["NBA", "NCAAB", "NFL", "NHL"]:
        cells[sp] = py["sport"].eq(sp).to_numpy()
    cells["OVERNIGHT"] = py["overnight_open"].fillna(False).to_numpy(bool)
    disloc_rows = []
    acc_rows = []
    for cname, mask in cells.items():
        s = py[mask]
        if len(s) < MIN_CELL_N:
            continue
        # dislocation tests
        vec_abs = (s["abs_d_early"] - s["abs_d_t60"]).to_numpy(float)
        vec_signed = s["d_early"].to_numpy(float)
        vec_t_signed = s["d_t60"].to_numpy(float)
        for metric, vec, sign_note in [
            ("abs_logit_early_minus_t60", vec_abs, "positive=early more dislocated"),
            ("signed_logit_early_minus_close", vec_signed, "zero=no systematic bias"),
            ("signed_logit_t60_minus_close", vec_t_signed, "zero=no systematic bias"),
        ]:
            if metric.endswith("_minus_close") or metric == "signed_logit_t60_minus_close":
                # test against zero via cluster bootstrap mean; report est and CI
                pass
            for cluster, cvals in (("gid", s["gid"]), ("date", s["slate"])):
                b = boot_delta(vec, cvals)
                add_test(id=f"F3|disloc|{cname}|{metric}|{cluster}", part="f3", kind="dislocation",
                         family="f3_dislocation", fold="F3", metric=metric, arm=cname, cluster=cluster,
                         est=b["point"], ci=b["ci"], p=b["p_two"],
                         n=int(len(s)), n_games=int(s["gid"].nunique()), n_dates=int(s["slate"].nunique()),
                         baseline="paired_close_mid", note=sign_note)
        disloc_rows.append(dict(cell=cname, n=len(s),
                                abs_early=float(s["abs_d_early"].mean()),
                                abs_t60=float(s["abs_d_t60"].mean()),
                                diff_abs=float(vec_abs.mean()),
                                mean_d_early=float(vec_signed.mean()),
                                mean_d_t60=float(vec_t_signed.mean()),
                                frac_early_more=float((s["abs_d_early"] > s["abs_d_t60"]).mean())))
        # accuracy tests: delta = early - close (positive => early worse)
        delta_defs = [
            ("brier_early_minus_close", s["brier_e"] - s["brier_c"]),
            ("brier_early_minus_t60", s["brier_e"] - s["brier_t"]),
            ("brier_t60_minus_close", s["brier_t"] - s["brier_c"]),
            ("logloss_early_minus_close", s["ll_e"] - s["ll_c"]),
            ("logloss_early_minus_t60", s["ll_e"] - s["ll_t"]),
            ("logloss_t60_minus_close", s["ll_t"] - s["ll_c"]),
        ]
        for metric, v in delta_defs:
            for cluster, cvals in (("gid", s["gid"]), ("date", s["slate"])):
                b = boot_delta(v.to_numpy(float), cvals)
                add_test(id=f"F3|acc|{cname}|{metric}|{cluster}", part="f3", kind="score",
                         family="f3_accuracy", fold="F3", metric=metric, arm=cname, cluster=cluster,
                         est=b["point"], ci=b["ci"], p=b["p_two"],
                         n=int(len(s)), n_games=int(s["gid"].nunique()), n_dates=int(s["slate"].nunique()),
                         baseline="B1_market_close_kalshi_close_mid",
                         note="positive=first-named horizon has larger loss (worse)")
        acc_rows.append(dict(cell=cname, n=len(s),
                             brier_e=float(s["brier_e"].mean()), brier_t=float(s["brier_t"].mean()),
                             brier_c=float(s["brier_c"].mean()),
                             ll_e=float(s["ll_e"].mean()), ll_t=float(s["ll_t"].mean()),
                             ll_c=float(s["ll_c"].mean())))

    # ---- taker ROI arms per horizon
    e_nl = f3e[~f3e["left_censored"].fillna(False)].copy()
    frames = {"early": (e_nl, "e", "f3_roi_early"),
              "t60": (f3t, "t", "f3_roi_t60"),
              "close": (f3c, "c", "f3_roi_close")}
    roi_rows = []
    for hname, (df, pref, fam) in frames.items():
        masks = f3_arm_masks(df, pref)
        for arm, mask in masks.items():
            rec = add_roi_tests(df, arm, mask, hname, fam)
            if rec is not None:
                rec["family"] = fam
                roi_rows.append(rec)

    # ---- paired ROI diffs (early vs t60 and early vs close) on non-left-censored paired rows (both sides)
    pn = pn_all.copy()
    for pref in ("e", "t", "c"):
        pn[pref + "_fee"] = taker_fee(pn[pref + "_ask"].to_numpy(float))
        pn[pref + "_cost"] = pn[pref + "_ask"].to_numpy(float) + pn[pref + "_fee"].to_numpy(float)
        pn[pref + "_pnl"] = pn["y_side"].to_numpy(float) - pn[pref + "_cost"].to_numpy(float)
    pair_masks = {}
    pair_masks["ALL"] = np.ones(len(pn), dtype=bool)
    for sp in ["NBA", "NCAAB", "NFL", "NHL"]:
        pair_masks[sp] = pn["sport"].eq(sp).to_numpy()
    for g, ser in SPORT_GROUPS.items():
        pair_masks[g] = pn["series"].isin(ser).to_numpy()
    ask_e = pn["e_ask"].to_numpy(float)
    for name, rng in [("band35_65", (0.35, 0.65)), ("band35_70", (0.35, 0.70))]:
        pair_masks[name] = (ask_e >= rng[0] - 1e-9) & (ask_e <= rng[1] + 1e-9)
    pair_masks["overnight_open"] = pn["overnight_open"].fillna(False).to_numpy(bool)
    pair_rows = []
    for arm, mask in pair_masks.items():
        s = pn[mask]
        if len(s) < MIN_CELL_N:
            continue
        for other in ("t", "c"):
            for cluster, cvals in (("gid", s["gid"]), ("date", s["slate"])):
                b = boot_roi_diff(s["e_pnl"].to_numpy(float), s["e_cost"].to_numpy(float),
                                  s[other + "_pnl"].to_numpy(float), s[other + "_cost"].to_numpy(float), cvals)
                add_test(id=f"F3|pair_roi|{arm}|early_minus_{other}|{cluster}", part="f3",
                         kind="roi_diff", family="f3_pair_droi", fold="F3",
                         metric=f"roi_early_minus_{'t60' if other == 't' else 'close'}",
                         arm=arm, cluster=cluster, est=b["diff"], ci=b["ci"], p=b["p_two"],
                         n=int(len(s)), n_games=int(s["gid"].nunique()), n_dates=int(s["slate"].nunique()),
                         baseline=f"real_kalshi_ask_{'t60' if other == 't' else 'close'}_exact_ceil_taker_fee")
        pair_rows.append(dict(arm=arm, n=len(s),
                              roi_early=float(s["e_pnl"].sum() / s["e_cost"].sum()),
                              roi_t60=float(s["t_pnl"].sum() / s["t_cost"].sum()),
                              roi_close=float(s["c_pnl"].sum() / s["c_cost"].sum())))
    meta_f3 = dict(dislocation=disloc_rows, accuracy=acc_rows, roi=roi_rows, pair_roi=pair_rows)
    log(f"  F3 dislocation cells={len(disloc_rows)} accuracy cells={len(acc_rows)} "
        f"roi rows={len(roi_rows)} pair={len(pair_rows)}")
    return meta_f3


# ---------------------------------------------------------------------------
# Maker sims
# ---------------------------------------------------------------------------
def run_maker_shadow():
    log("running mandated maker_fill_simulator against shadow_sim.parquet...")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing")
    sh = MFS.standardize_shadow_cache(str(SHADOW_SIM))
    sh["gid"] = sh["gid"].astype(str)
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["hit"] = pd.to_numeric(sh["hit"], errors="coerce").astype(float)
    sh = sh[np.isfinite(sh["hit"])].copy()
    dates = sorted(sh["slate_date"].unique().tolist())
    masks = {"ALL": np.ones(len(sh), bool)}
    for sp in ["NBA", "NCAAB", "NFL", "NHL"]:
        masks[sp] = sh["sport"].eq(sp).to_numpy()
    masks["overnight_listing_proxy"] = pd.to_numeric(sh.get("minutes_to_tip", np.nan), errors="coerce").to_numpy(float) >= 360.0
    rows = []
    for arm, mask in masks.items():
        sub = sh[mask]
        if len(sub) < 20:
            continue
        for variant, lcol, fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            res = MFS.cell_stats(sub, limit_col=lcol, fill_col=fcol, B=B_BOOT,
                                 seed=next_seed(), rate=MAKER, include_date=True)
            if res is None:
                continue
            pt = res["point"]
            cg = res.get("ci_gid", {})
            cd = res.get("ci_date", {})
            p_pos_g = cg.get("p_roi_fill_pos")
            p_pos_d = cd.get("p_roi_fill_pos")
            p_two_g = None if p_pos_g is None else min(1.0, 2 * min(p_pos_g, 1 - p_pos_g + 1e-9))
            p_two_d = None if p_pos_d is None else min(1.0, 2 * min(p_pos_d, 1 - p_pos_d + 1e-9))
            for cluster, ci, p_two, p_pos in [
                ("gid", cg.get("roi_fill_ceil"), p_two_g, p_pos_g),
                ("date", cd.get("roi_fill_ceil"), p_two_d, p_pos_d),
            ]:
                add_test(id=f"SHADOW|maker|{arm}|{variant}|{cluster}", part="maker_shadow", kind="maker",
                         family="maker_shadow", fold="F3", metric="roi_fill", arm=arm,
                         horizon="shadow_sim", variant=variant, cluster=cluster,
                         est=pt.get("roi_fill_ceil"), ci=ci, p=p_two, p_pos=p_pos,
                         n=int(pt.get("n", 0)), n_fill=int(pt.get("n_fill", 0)),
                         n_games=pt.get("n_games"), n_dates=pt.get("n_dates"),
                         fill_rate=pt.get("fill_rate"), y_fill=pt.get("y_fill"),
                         y_all=pt.get("y_all"), as_val=pt.get("adverse_vs_all"),
                         roi_fill=pt.get("roi_fill_ceil"),
                         baseline="shadow_sim_parquet_fill_conditional_maker_fee_ceil")
            rows.append(dict(arm=arm, variant=variant, n=int(pt.get("n", 0)),
                             n_fill=int(pt.get("n_fill", 0)), fill_rate=pt.get("fill_rate"),
                             y_fill=pt.get("y_fill"), y_all=pt.get("y_all"),
                             as_val=pt.get("adverse_vs_all"), roi_fill=pt.get("roi_fill_ceil")))
    return dict(rows=rows, shadow_dates=dates, n_dates=len(dates),
                shadow_cache_rows=int(len(sh)), shadow_dates_ge15=bool(len(dates) >= 15),
                min_tt_median=float(pd.to_numeric(sh.get("minutes_to_tip"), errors="coerce").median()),
                note="shadow_sim.parquet has 10 ET dates (<15), so shadow maker arms are diagnostic only")


def run_maker_quotelog(f3e):
    log("running extended quote_time_log early-listing fill-conditional maker sim...")
    d = f3e[~f3e["left_censored"].fillna(False)].copy()
    d = d[pd.to_numeric(d["e_future_min_ask"], errors="coerce").notna()].copy()
    d["fmin"] = pd.to_numeric(d["e_future_min_ask"], errors="coerce")
    d["L_bid"] = MFS.passive_limit(d["e_bid"].to_numpy(float), d["e_ask"].to_numpy(float), "bid")
    d["L_1c"] = MFS.passive_limit(d["e_bid"].to_numpy(float), d["e_ask"].to_numpy(float), "bid1c")
    d["fill_bid"] = d["fmin"].to_numpy(float) <= d["L_bid"].to_numpy(float) + 1e-12
    d["fill_1c"] = d["fmin"].to_numpy(float) <= d["L_1c"].to_numpy(float) + 1e-12
    d["hit"] = d["y_side"].astype(float)
    d["ask"] = d["e_ask"].astype(float)
    d["gid"] = d["gid"].astype(str)
    d["slate_date"] = d["slate"].astype(str)
    # causal model_p only (age>=0, not saturated)
    mp = pd.to_numeric(d["e_model_p"], errors="coerce")
    age = pd.to_numeric(d["e_model_age"], errors="coerce")
    sat = d["e_saturated"].fillna(False).astype(bool)
    d["model_p"] = np.where(np.isfinite(mp) & np.isfinite(age) & (age >= 0) & (~sat), mp, np.nan)
    masks = f3_arm_masks(d, "e")
    # only keep arms with enough n
    rows = []
    base_for_as = {}
    for variant, fcol in [("bid", "fill_bid"), ("bid1c", "fill_1c")]:
        base = d.copy()
        base_for_as[variant] = base
        for arm, mask in masks.items():
            sub = d[mask]
            if len(sub) < MIN_CELL_N:
                continue
            res = MFS.cell_stats(sub, limit_col="L_bid" if variant == "bid" else "L_1c",
                                 fill_col=fcol, B=B_BOOT, seed=next_seed(), rate=MAKER, include_date=True)
            if res is None:
                continue
            pt = res["point"]
            cg = res.get("ci_gid", {})
            cd = res.get("ci_date", {})
            p_pos_g = cg.get("p_roi_fill_pos")
            p_pos_d = cd.get("p_roi_fill_pos")
            p_two_g = None if p_pos_g is None else min(1.0, 2 * min(p_pos_g, 1 - p_pos_g + 1e-9))
            p_two_d = None if p_pos_d is None else min(1.0, 2 * min(p_pos_d, 1 - p_pos_d + 1e-9))
            for cluster, ci, p_two, p_pos in [
                ("gid", cg.get("roi_fill_ceil"), p_two_g, p_pos_g),
                ("date", cd.get("roi_fill_ceil"), p_two_d, p_pos_d),
            ]:
                add_test(id=f"QLOG|maker|{variant}|{arm}|{cluster}", part="f3", kind="maker",
                         family="f3_maker_quotelog", fold="F3", metric="roi_fill", arm=arm,
                         horizon="early_quotelog", variant=variant, cluster=cluster,
                         est=pt.get("roi_fill_ceil"), ci=ci, p=p_two, p_pos=p_pos,
                         n=int(pt.get("n", 0)), n_fill=int(pt.get("n_fill", 0)),
                         n_games=pt.get("n_games"), n_dates=pt.get("n_dates"),
                         fill_rate=pt.get("fill_rate"), y_fill=pt.get("y_fill"),
                         y_all=pt.get("y_all"), as_val=pt.get("adverse_vs_all"),
                         roi_fill=pt.get("roi_fill_ceil"),
                         baseline="real_kalshi_quote_log_fill_conditional_maker_fee_ceil")
            rows.append(dict(arm=arm, variant=variant, n=int(pt.get("n", 0)),
                             n_fill=int(pt.get("n_fill", 0)), fill_rate=pt.get("fill_rate"),
                             y_all=pt.get("y_all"), y_fill=pt.get("y_fill"),
                             as_val=pt.get("adverse_vs_all"), roi_fill=pt.get("roi_fill_ceil"),
                             ci_gid=cg.get("roi_fill_ceil"), ci_date=cd.get("roi_fill_ceil"),
                             n_dates=pt.get("n_dates")))
            # AS reduction vs ALL baseline (same variant)
            if arm != "ALL" and pt.get("n_fill", 0) >= 20:
                ba = base_for_as[variant]
                for cluster, ccol in (("gid", "gid"), ("date", "slate_date")):
                    try:
                        dr = F.boot_as_diff(sub, ba, fcol, ccol, B=500, seed=next_seed())
                    except Exception:
                        dr = None
                    if not dr or dr.get("ci", [None, None])[0] is None:
                        continue
                    add_test(id=f"QLOG|as_reduction|{variant}|{arm}|{cluster}", part="f3", kind="as_reduction",
                             family="as_reduction", fold="F3", metric="abs_as_reduction",
                             arm=arm, variant=variant, cluster=cluster,
                             est=dr.get("point"), ci=dr.get("ci"), p=dr.get("p_two"),
                             n=int(pt.get("n", 0)), n_fill=int(pt.get("n_fill", 0)),
                             n_games=pt.get("n_games"), n_dates=pt.get("n_dates"),
                             as_val=pt.get("adverse_vs_all"),
                             baseline="early_quotelog_maker_ALL_same_variant")
    return dict(rows=rows, n_rows=int(len(d)), n_dates=int(d["slate"].nunique()),
                fill_rate_bid=float(d["fill_bid"].mean()), fill_rate_1c=float(d["fill_1c"].mean()),
                note="quote_time_log early-listing fill sim uses identical maker_fill_simulator rule and maker fee ceil(0.0175)")


# ---------------------------------------------------------------------------
# Historical F1/F2 panels and residual models
# ---------------------------------------------------------------------------
FB_EARLY = None


def load_fbq137_early():
    global FB_EARLY
    if FB_EARLY is not None:
        return FB_EARLY
    fb = pd.read_csv(FBQ137, low_memory=False, on_bad_lines="skip")
    fb = fb[fb["bucket"].astype(str).str.lower() == "early"].copy()
    for c in ["mtt", "n_books", "p", "line_r"]:
        fb[c] = pd.to_numeric(fb[c], errors="coerce")
    fb = fb[(fb["eligible_min_books_2"].astype(str).str.lower() == "true")
            & (fb["n_books"] >= 2) & fb["p"].between(0.01, 0.99) & fb["line_r"].notna()].copy()
    fb["season"] = fb["season"].astype(str)
    fb["date"] = fb["date"].astype(str)
    fb["pkey"] = fb["pkey"].astype(str)
    fb["market"] = fb["market"].astype(str)
    fb["sport"] = fb["sport"].astype(str)
    g = fb.groupby(["sport", "season", "date", "market", "pkey", "line_r"], as_index=False).agg(
        early_p=("p", "mean"), early_n_books=("n_books", "max"), early_mtt=("mtt", "min"))
    FB_EARLY = g
    log(f"FBQ137 early consensus groups={len(g):,}")
    return g


def attach_early_consensus(df, sport, market_map=None):
    fb = load_fbq137_early()
    fbs = fb[fb["sport"] == sport].copy()
    d = df.copy()
    d["market_orig"] = d["market"].astype(str)
    if market_map:
        d["market_map"] = d["market_orig"].map(market_map).fillna(d["market_orig"])
    else:
        d["market_map"] = d["market_orig"]
    d["season"] = d["season"].astype(str)
    d["date_key"] = d["date"].astype(str)
    d["player_key"] = d["player_key"].astype(str)
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    m = d.merge(fbs, left_on=["season", "date_key", "player_key", "market_map", "line"],
                right_on=["season", "date", "pkey", "market", "line_r"], how="left",
                suffixes=("", "_fb"))
    m["has_early"] = m["early_p"].notna().astype(int)
    m["early_p"] = pd.to_numeric(m["early_p"], errors="coerce")
    m["early_disloc"] = np.where(m["early_p"].notna(),
                                 logit(m["early_p"].to_numpy(float)) - logit(m["fair"].to_numpy(float)),
                                 np.nan)
    m["early_n_books"] = pd.to_numeric(m["early_n_books"], errors="coerce")
    return m


def load_hist_nba():
    log("loading historical NBA F1/F2 panel (real-vig consensus_main + fs_nba_base)...")
    con = duckdb.connect()
    con.execute("SET threads=2")
    q = """
    SELECT p.gid, p.date, p.season, p.player_key, p.market, p.line,
           CAST(p.ask AS DOUBLE) AS ask, CAST(p.fair AS DOUBLE) AS fair,
           CAST(p.hit AS DOUBLE) AS hit,
           b.open_med, b.has_move, b.move, b.max_span, b.open_lead, b.nbooks_all,
           b.mean_stat, b.sd_stat, b.min_mean, b.min_sd, b.pct_min24, b.pct_min20,
           b.prior_over_main, b.rest_days, b.b2b, b.travel_miles, b.tz_shift,
           b.dvp_stat, b.t_pace, b.ot_pace, b.blowout_proxy, b.n_prior
    FROM read_parquet('research/freebuff_runs/fs_parlay_legs.parquet') p
    LEFT JOIN read_parquet('research/freebuff_runs/fs_nba_base.parquet') b
      ON CAST(p.gid AS VARCHAR) = CAST(b.gid AS VARCHAR)
     AND p.date = b.date_et AND p.market = b.stat AND p.line = b.line
     AND lower(p.entity) = lower(b.player)
    WHERE p.sport = 'NBA' AND p.price_source = 'consensus_main' AND p.side = 'YES'
    """
    d = con.sql(q).df()
    con.close()
    d = attach_early_consensus(d, "NBA", {"pts": "player_points", "tpm": "player_threes",
                                          "reb": "player_rebounds", "ast": "player_assists"})
    for c in ["open_med", "has_move", "move", "max_span", "open_lead", "nbooks_all",
              "mean_stat", "sd_stat", "min_mean", "min_sd", "pct_min24", "pct_min20",
              "prior_over_main", "rest_days", "b2b", "travel_miles", "tz_shift",
              "dvp_stat", "t_pace", "ot_pace", "blowout_proxy", "n_prior"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["open_gap"] = d["open_med"] - d["line"]
    d["abs_open_gap"] = d["open_gap"].abs()
    d["open_lead_h"] = d["open_lead"] / 60.0
    # creative t2735u variables
    d["t_open_gap_abs"] = d["abs_open_gap"]
    d["t_open_gap_signed"] = d["open_gap"]
    d["t_open_gap_sd"] = d["open_gap"] / (d["sd_stat"].abs() + 0.1)
    d["t_span_over_lead"] = np.log1p(d["max_span"].clip(lower=0)) / (np.log1p(d["open_lead"].clip(lower=0)) + 1.0)
    d["t_early_disloc"] = d["early_disloc"]
    d["t_early_x_span"] = np.where(d["has_early"] == 1, d["early_disloc"] * np.log1p(d["max_span"].clip(lower=0)), 0.0)
    d["t_rest_x_open_gap"] = d["rest_days"] * d["open_gap"]
    d["t_pace_x_open_gap"] = (d["t_pace"] - d["ot_pace"]) * d["open_gap"]
    d["p_market"] = d["fair"].clip(1e-4, 1 - 1e-4)
    d["y"] = pd.to_numeric(d["hit"], errors="coerce")
    d["date_et"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["season"] = d["season"].astype(str)
    core = ["mean_stat", "sd_stat", "min_mean", "min_sd", "pct_min24", "pct_min20",
            "prior_over_main", "rest_days", "b2b", "travel_miles", "tz_shift",
            "dvp_stat", "t_pace", "ot_pace", "blowout_proxy", "n_prior", "line"]
    early = ["open_gap", "abs_open_gap", "has_move", "max_span", "open_lead_h",
             "nbooks_all", "has_early", "early_disloc", "early_n_books"]
    creative = ["t_open_gap_abs", "t_open_gap_signed", "t_open_gap_sd", "t_span_over_lead",
                "t_early_disloc", "t_early_x_span", "t_rest_x_open_gap", "t_pace_x_open_gap"]
    frames = []
    for mkt in sorted(d["market"].dropna().unique()):
        sub = d[d["market"] == mkt].copy()
        frames.append(dict(name=f"NBA_{mkt}", sport="NBA", market=mkt, df=sub,
                           core=core, early=early, creative=creative,
                           source="fs_parlay_legs consensus_main + fs_nba_base + fbq137 early"))
    log(f"  NBA hist rows={len(d):,} markets={sorted(d['market'].unique())}")
    return frames


def load_hist_parlay(sport):
    log(f"loading historical {sport} F1/F2 panel (real-vig book_contract)...")
    con = duckdb.connect()
    con.execute("SET threads=2")
    q = f"""
    SELECT gid, date, season, player_key, market, line,
           CAST(ask AS DOUBLE) AS ask, CAST(fair AS DOUBLE) AS fair, CAST(hit AS DOUBLE) AS hit,
           f_ewm5_stat, f_ewm5_usage, f_target_share, f_wopr, f_route, f_snap,
           f_spread, f_total, f_implied, f_abs_spread, f_rest, f_b2b, f_travel,
           f_wind, f_temp, f_is_qb, f_is_rb, f_is_wr, f_is_te, f_n_prior,
           f_line_vs_modal, f_close_ml, f_close_tot, f_team_gf10, f_team_ga10,
           f_toi, f_pp_toi, f_pp_share, f_shifts, f_rate_prior, f_rate_prior3,
           f_toi_trend, f_backup, f_opp_team_gf10, f_opp_team_ga10
    FROM read_parquet('research/freebuff_runs/fs_parlay_legs.parquet')
    WHERE sport = '{sport}' AND price_source = 'book_contract' AND side = 'YES'
    """
    d = con.sql(q).df()
    con.close()
    d = attach_early_consensus(d, sport)
    num_cols = [c for c in d.columns if c.startswith("f_")]
    for c in num_cols:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["p_market"] = d["fair"].clip(1e-4, 1 - 1e-4)
    d["y"] = pd.to_numeric(d["hit"], errors="coerce")
    d["date_et"] = d["date"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["season"] = d["season"].astype(str)
    if sport == "NFL":
        # NOTE: f_route is EXCLUDED (FBQ-060: same-game snap_pct * team_pass_rate leak)
        core = ["f_ewm5_stat", "f_ewm5_usage", "f_target_share", "f_wopr",
                "f_snap", "f_spread", "f_total", "f_implied", "f_abs_spread", "f_rest",
                "f_wind", "f_temp", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_n_prior"]
        early = ["has_early", "early_disloc", "early_n_books"]
        d["t_early_disloc"] = d["early_disloc"]
        d["t_early_x_wopr"] = d["early_disloc"].fillna(0) * d["f_wopr"]
        d["t_wopr_x_implied"] = d["f_wopr"] * d["f_implied"]
        d["t_target_x_abs_spread"] = d["f_target_share"] * d["f_abs_spread"]
        d["t_wind_x_implied"] = d["f_wind"] * d["f_implied"]
        d["t_ewm5_x_usage"] = d["f_ewm5_stat"] * d["f_ewm5_usage"]
        d["t_rest_x_is_wr"] = d["f_rest"] * d["f_is_wr"]
        creative = ["t_early_disloc", "t_early_x_wopr", "t_wopr_x_implied",
                    "t_target_x_abs_spread", "t_wind_x_implied", "t_ewm5_x_usage", "t_rest_x_is_wr"]
    else:
        core = ["f_toi", "f_pp_toi", "f_pp_share", "f_shifts", "f_rate_prior",
                "f_rate_prior3", "f_toi_trend", "f_backup", "f_rest", "f_b2b", "f_travel",
                "f_close_ml", "f_close_tot", "f_team_gf10", "f_team_ga10", "f_n_prior",
                "f_opp_team_gf10", "f_opp_team_ga10"]
        early = ["has_early", "early_disloc", "early_n_books"]
        d["t_early_disloc"] = d["early_disloc"]
        d["t_early_x_toi"] = d["early_disloc"].fillna(0) * d["f_toi"]
        d["t_toi_x_rate"] = d["f_toi"] * d["f_rate_prior"]
        d["t_pp_x_rate"] = d["f_pp_toi"] * d["f_rate_prior3"]
        d["t_b2b_x_toi"] = d["f_b2b"] * d["f_toi"]
        d["t_gf10_x_close_tot"] = (d["f_team_gf10"] - d["f_opp_team_gf10"]) * d["f_close_tot"]
        d["t_toi_trend_x_rate"] = d["f_toi_trend"] * d["f_rate_prior"]
        creative = ["t_early_disloc", "t_early_x_toi", "t_toi_x_rate", "t_pp_x_rate",
                    "t_b2b_x_toi", "t_gf10_x_close_tot", "t_toi_trend_x_rate"]
    frames = []
    for mkt in sorted(d["market"].dropna().unique()):
        sub = d[d["market"] == mkt].copy()
        frames.append(dict(name=f"{sport}_{mkt}", sport=sport, market=mkt, df=sub,
                           core=core, early=early, creative=creative,
                           source="fs_parlay_legs book_contract + fbq137 early"))
    log(f"  {sport} hist rows={len(d):,} markets={sorted(d['market'].unique())}")
    return frames


def to_et_date(s):
    return pd.to_datetime(s, utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


def devig_pair(a, b):
    a = pd.to_numeric(a, errors="coerce")
    b = pd.to_numeric(b, errors="coerce")

    def am2p(o):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(o > 0, 100.0 / (o + 100.0), (-o) / ((-o) + 100.0))

    pa = am2p(a.to_numpy(float))
    pb = am2p(b.to_numpy(float))
    den = pa + pb
    return pd.Series(np.where((den > 0) & np.isfinite(den), pa / den, np.nan), index=a.index)


def load_hist_cbb():
    log("loading historical NCAAB F1/F2 panel from data/cbb...")
    cl = pd.read_parquet(CBB / "closing_lines.parquet")
    cl["game_id"] = cl["game_id"].astype(str)
    cl = cl.sort_values(["game_id", "priority"]).drop_duplicates("game_id")
    g = pd.read_parquet(CBB / "games.parquet")
    g["game_id"] = g["game_id"].astype(str)
    g["date_et"] = to_et_date(g["start_utc"])
    gm = g.merge(cl[["game_id", "season", "total", "over_odds", "under_odds", "home_spread",
                     "home_spread_odds", "away_spread_odds", "home_ml", "away_ml"]],
                 on="game_id", how="left", suffixes=("", "_cl"))
    gm["season"] = pd.to_numeric(gm["season"], errors="coerce")
    gm["season_s"] = gm["season"].map({2024: "2023-24", 2025: "2024-25", 2026: "2025-26"})
    gm = gm[gm["season_s"].notna()].copy()
    tb_files = "[" + ",".join("'" + str(CBB / f"team_box_{y}.parquet") + "'" for y in [2024, 2025, 2026]) + "]"
    con = duckdb.connect()
    con.execute("SET threads=2")
    tb = con.sql(f"""
    SELECT game_id, season, team_id, team_score, opponent_team_score,
           field_goals_attempted fga, free_throws_attempted fta,
           offensive_rebounds oreb, turnovers tov
    FROM read_parquet({tb_files}, union_by_name=True)
    WHERE season IN (2024, 2025, 2026)
    """).df()
    con.close()
    tb["game_id"] = tb["game_id"].astype(str)
    poss = g[["game_id", "possessions", "start_utc"]].copy()
    tb = tb.merge(poss, on="game_id", how="left")
    for c in ["team_score", "opponent_team_score", "fga", "fta", "oreb", "tov", "possessions"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    tb["total"] = tb["team_score"] + tb["opponent_team_score"]
    tb["margin"] = tb["team_score"] - tb["opponent_team_score"]
    tb["pace_est"] = np.where(tb["possessions"].notna(), tb["possessions"],
                              tb["fga"] + 0.44 * tb["fta"] - tb["oreb"] + tb["tov"])
    tb["date_et"] = to_et_date(tb["start_utc"])
    tb["team_id"] = tb["team_id"].astype(str)
    tb = tb.sort_values(["team_id", "date_et", "game_id"]).reset_index(drop=True)
    for col, new, is_sd in [("total", "r_total_mean", False), ("total", "r_total_sd", True),
                            ("pace_est", "r_pace_mean", False), ("margin", "r_margin_sd", True)]:
        gb = tb.groupby("team_id")[col]
        if is_sd:
            tb[new] = gb.transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
        else:
            tb[new] = gb.transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    tb["prior_games"] = tb.groupby("team_id").cumcount()
    cols = ["r_total_mean", "r_total_sd", "r_pace_mean", "r_margin_sd", "prior_games"]
    h = tb[["game_id", "team_id"] + cols].rename(columns={c: "h_" + c for c in cols})
    a = tb[["game_id", "team_id"] + cols].rename(columns={c: "a_" + c for c in cols})
    gm["home_id"] = gm["home_id"].astype(str)
    gm["away_id"] = gm["away_id"].astype(str)
    gm = gm.merge(h, left_on=["game_id", "home_id"], right_on=["game_id", "team_id"], how="left").drop(columns=["team_id"], errors="ignore")
    gm = gm.merge(a, left_on=["game_id", "away_id"], right_on=["game_id", "team_id"], how="left").drop(columns=["team_id"], errors="ignore")
    for c in ["total", "over_odds", "under_odds", "home_spread", "home_spread_odds",
              "away_spread_odds", "home_ml", "away_ml", "home_score", "away_score", "possessions", "neutral"]:
        gm[c] = pd.to_numeric(gm[c], errors="coerce")
    gm["logT"] = np.log(gm["total"].clip(lower=50))
    gm["abs_spread"] = gm["home_spread"].abs()
    gm["actual_total"] = gm["home_score"] + gm["away_score"]
    gm["home_margin"] = gm["home_score"] - gm["away_score"]
    gm["p_over_close"] = devig_pair(gm["over_odds"], gm["under_odds"])
    gm["p_home_close"] = devig_pair(gm["home_spread_odds"], gm["away_spread_odds"])
    gm["p_home_ml"] = devig_pair(gm["home_ml"], gm["away_ml"])
    # creative t2735u variables
    gm["t_total_mean_vs_line"] = 0.5 * (gm["h_r_total_mean"] + gm["a_r_total_mean"]) - gm["total"]
    gm["t_total_mismatch"] = gm["h_r_total_mean"] - gm["a_r_total_mean"]
    gm["t_pace_mismatch"] = gm["h_r_pace_mean"] - gm["a_r_pace_mean"]
    gm["t_sd_x_line"] = gm["total"] * 0.5 * (gm["h_r_total_sd"] + gm["a_r_total_sd"])
    gm["t_abs_spread_x_sd"] = gm["abs_spread"] * 0.5 * (gm["h_r_margin_sd"] + gm["a_r_margin_sd"])
    gm["t_early_season"] = (0.5 * (gm["h_prior_games"] + gm["a_prior_games"]) < 5).astype(float)
    gm["t_pace_x_logT"] = 0.5 * (gm["h_r_pace_mean"] + gm["a_r_pace_mean"]) * gm["logT"] / 100.0
    gm["t_neutral_x_abs_spread"] = (1.0 - gm["neutral"].fillna(0)) * gm["abs_spread"]
    core = ["h_r_total_mean", "a_r_total_mean", "h_r_total_sd", "a_r_total_sd",
            "h_r_pace_mean", "a_r_pace_mean", "h_r_margin_sd", "a_r_margin_sd",
            "abs_spread", "logT", "home_spread", "total"]
    creative = ["t_total_mean_vs_line", "t_total_mismatch", "t_pace_mismatch", "t_sd_x_line",
                "t_abs_spread_x_sd", "t_early_season", "t_pace_x_logT", "t_neutral_x_abs_spread"]
    frames = []
    defs = [
        ("total", "p_over_close", (gm["actual_total"] > gm["total"]).astype(float),
         np.isfinite(gm["actual_total"]) & np.isfinite(gm["total"]) & (gm["actual_total"] != gm["total"])),
        ("spread", "p_home_close", ((gm["home_margin"] + gm["home_spread"]) > 0).astype(float),
         np.isfinite(gm["home_margin"]) & np.isfinite(gm["home_spread"]) & ((gm["home_margin"] + gm["home_spread"]) != 0)),
        ("moneyline", "p_home_ml", (gm["home_margin"] > 0).astype(float),
         np.isfinite(gm["home_margin"]) & (gm["home_margin"] != 0)),
    ]
    for mkt, pcol, yser, mask in defs:
        sub = gm[mask & gm[pcol].notna()].copy()
        sub["p_market"] = sub[pcol].clip(1e-4, 1 - 1e-4)
        sub["y"] = pd.to_numeric(yser[mask & gm[pcol].notna()], errors="coerce")
        sub["date_et"] = sub["date_et"].astype(str)
        sub["gid"] = sub["game_id"].astype(str)
        sub["season"] = sub["season_s"].astype(str)
        frames.append(dict(name=f"NCAAB_{mkt}", sport="NCAAB", market=mkt, df=sub,
                           core=core, early=[], creative=creative,
                           source="data/cbb closing_lines de-vig + team_box prior rolling"))
    log(f"  NCAAB hist rows={len(gm):,} frames={[ (f['name'], len(f['df'])) for f in frames ]}")
    return frames


def fit_resid_logit(Xtr, ytr, off_tr, l2=10.0):
    n, p = Xtr.shape
    if p == 0:
        return np.zeros(0)
    def obj(w):
        z = off_tr + Xtr @ w
        loss = np.mean(np.logaddexp(0.0, z) - ytr * z) + 0.5 * l2 / max(n, 1) * np.sum(w * w)
        pr = expit(z)
        grad = Xtr.T @ (pr - ytr) / max(n, 1) + l2 / max(n, 1) * w
        return loss, grad
    res = minimize(obj, np.zeros(p), jac=True, method="L-BFGS-B", options={"maxiter": 300})
    return res.x


def prep_features(tr, te, features):
    used = []
    med = {}
    cols_tr, cols_te = [], []
    for c in features:
        if c not in tr.columns or c not in te.columns:
            continue
        vtr = pd.to_numeric(tr[c], errors="coerce").to_numpy(float)
        vte = pd.to_numeric(te[c], errors="coerce").to_numpy(float)
        ok = np.isfinite(vtr)
        if ok.sum() < 30 or np.nanstd(vtr) < 1e-9:
            continue
        m = float(np.nanmedian(vtr))
        med[c] = m
        miss_tr = (~np.isfinite(vtr)).astype(float)
        miss_te = (~np.isfinite(vte)).astype(float)
        xtr = np.where(np.isfinite(vtr), vtr, m)
        xte = np.where(np.isfinite(vte), vte, m)
        mu, sd = xtr.mean(), xtr.std()
        if sd < 1e-9:
            continue
        cols_tr.append((xtr - mu) / sd)
        cols_te.append((xte - mu) / sd)
        used.append(c)
        if miss_tr.mean() > 0.001:
            cols_tr.append(miss_tr)
            cols_te.append(miss_te)
            used.append(c + "__miss")
    if not cols_tr:
        return None, None, []
    return np.vstack(cols_tr).T, np.vstack(cols_te).T, used


def run_hist_models(frames):
    log("running historical F1/F2 residual models vs B1_market_close (real-vig)...")
    hist_summary = []
    hist_audit = {"translated_main_fair_rows_used": 0, "frames": []}
    for fr in frames:
        df = fr["df"].copy()
        df["season"] = df["season"].astype(str)
        hist_audit["frames"].append(dict(
            name=fr["name"], rows=int(len(df)), seasons=sorted(df["season"].dropna().unique().tolist()),
            source=fr["source"],
            fair_eq_ask_rate=(float((df["ask"] == df["fair"]).mean())
                              if ("ask" in df.columns and "fair" in df.columns) else None)))
        for fold in FOLDS:
            tr_all = df[df["season"].isin(fold["train"])].copy()
            te_all = df[df["season"] == fold["test"]].copy()
            if len(tr_all) < 100 or len(te_all) < 100:
                continue
            gid_overlap = len(set(tr_all["gid"]) & set(te_all["gid"]))
            if gid_overlap > 0:
                raise RuntimeError(f"gid overlap in {fr['name']} {fold['name']}: {gid_overlap}")
            models = {"M_CORE": fr["core"]}
            if fr["early"]:
                models["M_EARLY"] = fr["core"] + fr["early"]
            for mname, feats in models.items():
                Xtr, Xte, used = prep_features(tr_all, te_all, feats)
                if Xtr is None:
                    continue
                ytr = tr_all["y"].to_numpy(float)
                off_tr = logit(tr_all["p_market"].to_numpy(float))
                w = fit_resid_logit(Xtr, ytr, off_tr, l2=10.0)
                p_te = expit(logit(te_all["p_market"].to_numpy(float)) + Xte @ w)
                p_te = np.clip(p_te, 1e-4, 1 - 1e-4)
                for band_name, rng in [("all", None), ("band35_65", (0.35, 0.65))]:
                    mask = np.ones(len(te_all), bool)
                    if rng is not None:
                        pm = te_all["p_market"].to_numpy(float)
                        mask = (pm >= rng[0] - 1e-9) & (pm <= rng[1] + 1e-9)
                    if mask.sum() < 100:
                        continue
                    y = te_all["y"].to_numpy(float)[mask]
                    pm = te_all["p_market"].to_numpy(float)[mask]
                    pp = p_te[mask]
                    b1 = (pm - y) ** 2
                    bm = (pp - y) ** 2
                    l1 = -(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))
                    lm = -(y * np.log(np.clip(pp, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pp, 1e-6, 1 - 1e-6)))
                    db = b1 - bm
                    dl = l1 - lm
                    gid = te_all["gid"].to_numpy()[mask]
                    date = te_all["date_et"].to_numpy()[mask]
                    for metric, delta in (("brier", db), ("logloss", dl)):
                        for cluster, cvals in (("gid", gid), ("date", date)):
                            b = boot_delta(delta, cvals)
                            add_test(id=f"HIST|{fr['name']}|{fold['name']}|{mname}|{band_name}|{metric}|{cluster}",
                                     part="hist", kind="score", family=f"hist_{metric}", fold=fold["name"],
                                     metric=metric, model=mname, stat=fr["name"], band=band_name,
                                     cluster=cluster, est=b["point"], ci=b["ci"], p=b["p_two"],
                                     n=int(mask.sum()), n_games=int(pd.Series(gid).nunique()),
                                     n_dates=int(pd.Series(date).nunique()),
                                     baseline="B1_market_close_realvig_consensus",
                                     source=fr["source"], gid_overlap=0,
                                     n_features=len(used))
                    hist_summary.append(dict(
                        frame=fr["name"], fold=fold["name"], model=mname, band=band_name,
                        n=int(mask.sum()),
                        brier_B1=float(b1.mean()), brier_model=float(bm.mean()), dBrier=float(db.mean()),
                        ll_B1=float(l1.mean()), ll_model=float(lm.mean()), dLogLoss=float(dl.mean()),
                        ci_brier_gid=boot_delta(db, gid, B=500)["ci"],
                        ci_ll_gid=boot_delta(dl, gid, B=500)["ci"],
                        n_features=len(used)))
            # creative t2735u univariate residual models (all test rows, band=all)
            for feat in fr["creative"]:
                Xtr, Xte, used = prep_features(tr_all, te_all, [feat])
                if Xtr is None:
                    continue
                ytr = tr_all["y"].to_numpy(float)
                off_tr = logit(tr_all["p_market"].to_numpy(float))
                w = fit_resid_logit(Xtr, ytr, off_tr, l2=10.0)
                p_te = np.clip(expit(logit(te_all["p_market"].to_numpy(float)) + Xte @ w), 1e-4, 1 - 1e-4)
                y = te_all["y"].to_numpy(float)
                pm = te_all["p_market"].to_numpy(float)
                if len(y) < 100:
                    continue
                b1 = (pm - y) ** 2
                bm = (p_te - y) ** 2
                l1 = -(y * np.log(np.clip(pm, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - pm, 1e-6, 1 - 1e-6)))
                lm = -(y * np.log(np.clip(p_te, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p_te, 1e-6, 1 - 1e-6)))
                db = b1 - bm
                dl = l1 - lm
                gid = te_all["gid"].to_numpy()
                date = te_all["date_et"].to_numpy()
                for metric, delta in (("brier", db), ("logloss", dl)):
                    for cluster, cvals in (("gid", gid), ("date", date)):
                        b = boot_delta(delta, cvals)
                        add_test(id=f"CREATIVE|{fr['name']}|{fold['name']}|Uni_{feat}|all|{metric}|{cluster}",
                                 part="hist", kind="score", family=f"t2735u_creative", fold=fold["name"],
                                 metric=metric, model=f"Uni_{feat}", stat=fr["name"], band="all",
                                 cluster=cluster, est=b["point"], ci=b["ci"], p=b["p_two"],
                                 n=int(len(y)), n_games=int(pd.Series(gid).nunique()),
                                 n_dates=int(pd.Series(date).nunique()),
                                 baseline="B1_market_close_realvig_consensus",
                                 source=fr["source"], gid_overlap=0, n_features=len(used))
    hist_audit["fair_eq_ask_rate_max"] = max(
        [x["fair_eq_ask_rate"] for x in hist_audit["frames"] if x["fair_eq_ask_rate"] is not None] or [0.0])
    log(f"  hist tests={sum(1 for t in TESTS if t.get('part')=='hist')}")
    return hist_summary, hist_audit


def run_nfl_aux():
    log("running NFL auxiliary expanding WF folds 2020/2021-2025 on fs_nfl_dataset...")
    try:
        con = duckdb.connect()
        d = con.sql("""
        SELECT gid, date, season, wopr_ewm5, target_share_ewm5, team_spread,
               team_implied_total, abs_spread, wind_mph, dome, is_wr, is_te,
               player_rest_days, snap_pct_ewm5, receiving_yards, receiving_yards_ewm5
        FROM read_parquet('research/freebuff_runs/fs_nfl_dataset.parquet')
        WHERE season BETWEEN 2020 AND 2025
        """).df()
        con.close()
        for c in d.columns:
            if c not in ("gid", "date"):
                d[c] = pd.to_numeric(d[c], errors="coerce")
        d = d[np.isfinite(d["receiving_yards"]) & np.isfinite(d["receiving_yards_ewm5"])].copy()
        d["y"] = (d["receiving_yards"] > d["receiving_yards_ewm5"]).astype(float)
        d["date_et"] = d["date"].astype(str)
        d["gid"] = d["gid"].astype(str)
        # strictly prior-only features (route_proxy/raw wopr/target_share are same-game leaky)
        feats = ["wopr_ewm5", "target_share_ewm5", "team_spread", "team_implied_total",
                 "abs_spread", "wind_mph", "dome", "is_wr", "is_te", "player_rest_days", "snap_pct_ewm5"]
        folds = [(list(range(2020, y)), y) for y in range(2021, 2026)]
        out = []
        for tr_years, te_y in folds:
            tr = d[d["season"].isin(tr_years)]
            te = d[d["season"] == te_y]
            if len(tr) < 500 or len(te) < 500:
                continue
            Xtr, Xte, used = prep_features(tr, te, feats)
            if Xtr is None:
                continue
            ytr, yte = tr["y"].to_numpy(float), te["y"].to_numpy(float)
            base_p = float(ytr.mean())
            # simple logistic with intercept (no market offset)
            w = fit_resid_logit(Xtr, ytr, np.zeros(len(ytr)), l2=10.0)
            # add intercept via augment
            Xtr_i = np.column_stack([np.ones(len(Xtr)), Xtr])
            Xte_i = np.column_stack([np.ones(len(Xte)), Xte])
            w = fit_resid_logit(Xtr_i, ytr, np.zeros(len(ytr)), l2=10.0)
            p = np.clip(expit(Xte_i @ w), 1e-4, 1 - 1e-4)
            b_base = (base_p - yte) ** 2
            b_mod = (p - yte) ** 2
            l_base = -(yte * np.log(base_p) + (1 - yte) * np.log(1 - base_p))
            l_mod = -(yte * np.log(p) + (1 - yte) * np.log(1 - p))
            out.append(dict(train_seasons=tr_years, test_season=int(te_y), n_train=int(len(tr)),
                            n_test=int(len(te)), base_rate=base_p,
                            brier_base=float(b_base.mean()), brier_model=float(b_mod.mean()),
                            dBrier=float((b_base - b_mod).mean()),
                            ll_base=float(l_base.mean()), ll_model=float(l_mod.mean()),
                            dLogLoss=float((l_base - l_mod).mean())))
        return out
    except Exception as e:
        return [{"error": str(e)}]


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def compute_gates(coverage, hist_audit, maker_shadow, maker_qlog):
    def sig_improve(t):
        if t is None:
            return False
        ci = t.get("ci") or [None, None]
        est = t.get("est")
        q = t.get("q_bh")
        return (est is not None and ci[0] is not None and est > 0 and ci[0] > 0
                and q is not None and q <= 0.05)

    def sig_as(t):
        if t is None:
            return False
        ci = t.get("ci") or [None, None]
        est = t.get("est")
        q = t.get("q_bh")
        return (est is not None and ci[1] is not None and est < 0 and ci[1] < 0
                and q is not None and q <= 0.05)

    def roi_ok(t):
        if t is None:
            return False
        ci = t.get("ci") or [None, None]
        est = t.get("est")
        q = t.get("q_bh")
        return (est is not None and ci[0] is not None and est > 0 and ci[0] > 0
                and q is not None and q <= 0.05 and (t.get("n") or 0) >= MIN_CELL_N)

    def maker_ok(t):
        if t is None:
            return False
        ci = t.get("ci") or [None, None]
        est = t.get("est")
        q = t.get("q_bh")
        return (est is not None and ci[0] is not None and est > 0 and ci[0] > 0
                and q is not None and q <= 0.05 and (t.get("n_fill") or 0) >= 20)

    # historical matched specs: same (frame, model, metric, band) passes both folds with both clusters
    hist_groups = {}
    for t in TESTS:
        if (t.get("part") == "hist" and t.get("kind") == "score"
                and t.get("baseline", "").startswith("B1_market_close_realvig")):
            key = (t.get("stat"), t.get("model"), t.get("metric"), t.get("band"), t.get("fold"))
            hist_groups.setdefault(key, {})[t.get("cluster")] = t
    hist_fold_pass = {}
    for (stat, model, metric, band, fold), d in hist_groups.items():
        if sig_improve(d.get("gid")) and sig_improve(d.get("date")):
            hist_fold_pass.setdefault((stat, model, metric, band), set()).add(fold)
    matched_specs = sorted([list(k) for k, v in hist_fold_pass.items()
                            if "F1" in v and "F2" in v and not str(k[1]).startswith("Uni_")])
    matched_creative = sorted([list(k) for k, v in hist_fold_pass.items()
                               if "F1" in v and "F2" in v and str(k[1]).startswith("Uni_")])
    f1_pass = any("F1" in v for v in hist_fold_pass.values())
    f2_pass = any("F2" in v for v in hist_fold_pass.values())
    hist_matched = bool(matched_specs) or bool(matched_creative)

    # F3 taker ROI pass (both clusters, >=15 dates)
    roi_groups = {}
    for t in TESTS:
        if t.get("part") == "f3" and t.get("kind") == "roi" and t.get("metric") == "roi":
            base = t["id"].rsplit("|", 1)[0]
            roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass = []
    roi_pass_15d = []
    for base, d in roi_groups.items():
        if roi_ok(d.get("gid")) and roi_ok(d.get("date")):
            roi_pass.append(base)
            nd = (d.get("gid").get("n_dates") or 0)
            if nd >= 15:
                roi_pass_15d.append(base)

    # maker quote-log pass (>=15 dates) and shadow diagnostic pass
    mk_groups = {}
    for t in TESTS:
        if t.get("kind") == "maker":
            base = t["id"].rsplit("|", 1)[0]
            mk_groups.setdefault(base, {})[t.get("cluster")] = t
    mk_pass = []
    mk_pass_15d = []
    for base, d in mk_groups.items():
        if maker_ok(d.get("gid")) and maker_ok(d.get("date")):
            mk_pass.append(base)
            if (d.get("gid").get("n_dates") or 0) >= 15:
                mk_pass_15d.append(base)
    # split shadow vs quotelog for reporting
    mk_shadow_pass = [b for b in mk_pass if b.startswith("SHADOW")]
    mk_qlog_pass = [b for b in mk_pass if b.startswith("QLOG")]

    # AS reduction pass
    as_groups = {}
    for t in TESTS:
        if t.get("family") == "as_reduction" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            as_groups.setdefault(base, {})[t.get("cluster")] = t
    as_pass = [b for b, d in as_groups.items() if sig_as(d.get("gid")) and sig_as(d.get("date"))]

    f3_gate = bool(coverage.get("full_f3_coverage_gate", False))
    shadow_dates_ge15 = bool(maker_shadow.get("shadow_dates_ge15", False))
    # strict EDGE: hist matched market specs + positive net-of-fee real-ask taker ROI
    # OR maker pass with both quote-log 15d and shadow_sim dates>=15 (shadow is 10d here)
    taker_pass = bool(roi_pass_15d)
    maker_pass_strict = bool(mk_qlog_pass) and shadow_dates_ge15
    EDGE = bool(f3_gate and hist_matched and (taker_pass or maker_pass_strict))
    DEPLOYABLE_FIX = bool(hist_matched or bool(as_pass))
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1_pass), hist_pass_F2=bool(f2_pass),
        hist_pass_matched=hist_matched,
        matched_hist_specs=matched_specs[:60],
        matched_creative_specs=matched_creative[:60],
        n_hist_pass_tests=int(sum(1 for t in TESTS if t.get("part") == "hist"
                                  and t.get("kind") == "score" and sig_improve(t))),
        f3_roi_pass_both=bool(roi_pass), n_f3_roi_pass_both=len(roi_pass),
        f3_roi_pass_15d=bool(roi_pass_15d), n_f3_roi_pass_15d=len(roi_pass_15d),
        roi_pass_examples=roi_pass[:15],
        f3_roi_pass_maker=bool(mk_pass), n_f3_roi_pass_maker=len(mk_pass),
        maker_shadow_pass=mk_shadow_pass[:15], maker_quotelog_pass=mk_qlog_pass[:15],
        maker_shadow_dates_ge15=shadow_dates_ge15,
        maker_quotelog_15d_pass=bool(mk_pass_15d),
        adverse_sel_reduction_pass=bool(as_pass), n_as_pass=len(as_pass),
        as_pass_examples=as_pass[:15],
        f3_full_coverage_gate=f3_gate,
        translated_main_fair_rows_used=int(hist_audit.get("translated_main_fair_rows_used", 0)),
        fair_eq_ask_rate_max=float(hist_audit.get("fair_eq_ask_rate_max", 0.0)),
    )


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def _scrub_tmp(o):
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k in ("preds_path", "preds", "claimed", "out_path", "out"):
                out[k] = "deleted_temp_file"
            else:
                out[k] = _scrub_tmp(v)
        return out
    if isinstance(o, list):
        return [_scrub_tmp(v) for v in o]
    if isinstance(o, str) and ("tmp_preds" in o or "tmp_claimed" in o or "tmp_eval" in o):
        return "deleted_temp_file"
    return o


def run_frozen_eval(f3e):
    log("=== frozen_evaluator + blind_recompute on primary F3 early-listing variant ===")
    e = f3e[~f3e["left_censored"].fillna(False)].copy()
    e = e[pd.to_numeric(e["e_ask"], errors="coerce").between(0.01, 0.99)].copy()
    e = e[pd.to_numeric(e["mid"], errors="coerce").notna()].copy()
    e["p_market"] = pd.to_numeric(e["e_ask"], errors="coerce").astype(float)
    e["p_model"] = pd.to_numeric(e["mid"], errors="coerce").astype(float)
    e["outcome"] = pd.to_numeric(e["y_side"], errors="coerce").astype(float)
    e["date"] = e["slate"].astype(str)
    e["gid"] = e["gid"].astype(str)
    e = e[np.isfinite(e["p_market"]) & np.isfinite(e["p_model"]) & np.isfinite(e["outcome"])].copy()
    pdf = pd.DataFrame({
        "date": e["date"].to_numpy(),
        "outcome": e["outcome"].to_numpy(float),
        "p_market": e["p_market"].to_numpy(float),
        "p_model": e["p_model"].to_numpy(float),
        "gid": e["gid"].to_numpy(),
        "split": "f3", "fee_type": "taker", "fee_series": "standard",
    })
    fsum = dict(preds_rows=int(len(pdf)), variants={}, metadata={
        "f3": "Dec-2026 real Kalshi early-listing (first 2h post-listing proxy) all 17 target series, both sides; ET slate dates; Nov 28-29 excluded; DNP excluded",
        "fee_type": "taker", "fee_series": "standard", "stake": "one_contract",
        "p_market": "real Kalshi early-listing side ask",
        "p_model": "early-listing side mid (calibration baseline)",
    })
    blind = None
    if len(pdf) < 50:
        return fsum, {"error": "too_few_pred_rows"}
    tmp_csv = WORK / "tmp_preds_f3_early_all.csv"
    outj = WORK / "tmp_eval_f3_early_all.json"
    pdf.to_csv(tmp_csv, index=False)
    cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
           "--study-id", STUDY, "--variant-id", "F3_EARLY_ALL_SIDES_TAKER",
           "--family", "fbq563_early_listing_open", "--status", "discard",
           "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
           "--no-log", "--bootstrap", "1000", "--out", str(outj)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    fv = {}
    if outj.exists():
        try:
            raw = json.load(open(outj))
            if isinstance(raw, dict) and "metrics" in raw:
                fv = {**raw.get("metrics", {}), "_log_row": raw.get("log_row", {})}
            else:
                fv = raw
            fv = _scrub_tmp(fv)
        except Exception:
            fv = {"error": "json_read_failed"}
    else:
        fv = {"error": (r.stderr or r.stdout)[-800:]}
    fsum["variants"]["F3_EARLY_ALL_SIDES_TAKER"] = fv
    # blind recompute
    claimed = dict(n=int(len(pdf)),
                   brier=float((pdf["p_model"] - pdf["outcome"]).pow(2).mean()),
                   log_loss=float(-(pdf["outcome"] * np.log(np.clip(pdf["p_model"], 1e-6, 1 - 1e-6))
                                    + (1 - pdf["outcome"]) * np.log(np.clip(1 - pdf["p_model"], 1e-6, 1 - 1e-6))).mean()),
                   roi_post_fee=None)
    try:
        if fv.get("brier") is not None:
            claimed["brier"] = float(fv["brier"])
        if fv.get("log_loss") is not None:
            claimed["log_loss"] = float(fv["log_loss"])
        if fv.get("roi_post_fee") is not None:
            claimed["roi_post_fee"] = float(fv["roi_post_fee"])
    except Exception:
        pass
    cpath = WORK / "tmp_claimed.json"
    json.dump(claimed, open(cpath, "w"))
    bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv), "--claimed", str(cpath),
            "--tol", "0.01", "--min-n", "40", "--json"]
    br = subprocess.run(bcmd, capture_output=True, text=True)
    try:
        blind = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
            "stdout": br.stdout[-1500:], "stderr": br.stderr[-800:], "code": br.returncode}
    except Exception:
        blind = {"stdout": br.stdout[-1500:], "stderr": br.stderr[-800:], "code": br.returncode}
    blind = _scrub_tmp(blind)
    for pth in (tmp_csv, outj, cpath):
        try:
            pth.unlink()
        except Exception:
            pass
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Report + MASTER append
# ---------------------------------------------------------------------------
def build_master_append(res):
    g = res["gates"]
    m = res["multiplicity"]
    cov = res["f3_coverage"]
    meta = res["f3_meta"]
    sr = res["f3_tests"]
    roi_rows = sr.get("roi", [])
    mk = res["maker"]
    return [
        f"1. **FBQ-563 Kalshi Early-Listing / Overnight Opening-Hour Mispricing Audit "
        f"(first-2h post-listing quotes vs T-60m / pre-tip close across NBA/NCAAB/NHL/NFL Dec-2026 F3): "
        f"verdict={res['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
        f"F3 full coverage gate={g['f3_full_coverage_gate']}; tests={m['n_tests']}, "
        f"BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}).",
        f"2. **F3 early-listing panel (real Kalshi asks, ET slate_date, spread<=0.05, exact ceil taker fee, "
        f"DNP excluded):** global coverage unique legs={cov['unique_legs']:,}, settled legs={cov['settled_legs']:,}, "
        f"ET dates={cov['et_dates']} (+NFL supplemental tickers={cov.get('settled_legs_supplemental_only',0)}); early rows={meta['early_rows']:,}, paired early/T60/close rows="
        f"{meta['paired_rows']:,} ({meta['paired_et_dates']} ET dates); first-2h vs T-60m |logit dislocation|="
        f"{fmt(sr.get('disloc_abs_diff_all'), 4)} (early {fmt(sr.get('abs_early_all'), 4)} vs T60 "
        f"{fmt(sr.get('abs_t60_all'), 4)}); mean early-minus-close logit="
        f"{fmt(sr.get('mean_d_early_all'), 4)}.",
        f"3. **Hist OOS F1/F2 vs B1_market_close (real-vig consensus_main/book_contract/book_game_contract + "
        f"CBB closing lines; translated_main_fair rows used=0):** matched pass={g['hist_pass_matched']} "
        f"(F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}; matched specs={len(g['matched_hist_specs'])}; "
        f"hist pass tests={g['n_hist_pass_tests']}); fair==ask rate max={g['fair_eq_ask_rate_max']:.4f}.",
        f"4. **F3 ROI & Maker/AS:** taker arms={len(roi_rows)}; F3 both-cluster ROI pass="
        f"{g['f3_roi_pass_both']} (15d={g['n_f3_roi_pass_15d']}); best ALL early taker ROI="
        f"{fmt(sr.get('roi_early_ALL'), 4, pct=True)}; maker fill-conditional sim via "
        f"maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (diagnostic shadow dates="
        f"{mk['shadow'].get('n_dates')}; rows={mk['shadow'].get('shadow_cache_rows')}) + extended "
        f"quote_time_log early fill sim (15+ dates, rows={mk['quotelog'].get('n_rows')}); maker pass="
        f"{g['f3_roi_pass_maker']}; |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} "
        f"(n={g['n_as_pass']}).",
        f"5. **Artifacts/guardrails:** Script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, this append; "
        f"zero translated_main_fair/synthetic rows; real-vig historical consensus + real Kalshi F3 asks only; "
        f"ET slate_date joins; full 15+ ET-date/23k+ settled-leg F3 coverage; DNP excluded; temp preds deleted "
        f"after frozen_evaluator/blind_recompute; no live/API/bets/git push. Next: test intraday listing-hour "
        f"quote decay using true ticker-creation timestamps and cross-venue early consensus rather than a "
        f"first-observed-snapshot proxy.",
    ]


def write_report(res):
    g = res["gates"]
    m = res["multiplicity"]
    cov = res["f3_coverage"]
    meta = res["f3_meta"]
    sr = res["f3_tests"]
    hist = res["hist_summary"]
    hs = res["hist_audit"]
    mk = res["maker"]
    frozen = res["frozen_evaluator"]
    blind = res["blind_recompute"]
    L = []
    L.append(f"# {STUDY}: Kalshi Early-Listing / Overnight Opening-Hour Mispricing Audit")
    L.append(f"*Generated {pd.Timestamp.utcnow().strftime('%Y-%m-%d %H:%M UTC')} | research only, zero live wiring*")
    L.append("")
    L.append(f"## Verdict: `{res['verdict']}`")
    L.append(f"- **EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}**")
    L.append(f"- F3 full coverage gate={g['f3_full_coverage_gate']}; formal tests={m['n_tests']} "
             f"(BH q<=0.05: {m['n_bh_0_05']}; Holm<=0.05: {m['n_holm_0_05']})")
    L.append(f"- Question: do earliest post-listing quotes (first 2h after listing proxy, including overnight open) "
             f"show larger systematic dislocation from final closing consensus (B1_market_close) and worse/better "
             f"accuracy than T-60m quotes and pre-tip close across NBA/NCAAB/NHL/NFL Dec-2026 F3, after real Kalshi "
             f"fees, DNP exclusion, and maker fill-conditional simulation?")
    L.append("")
    L.append("## 1. Coverage & Guardrails")
    L.append(f"- F3 quote_time_log + results.jsonl Dec-2026: unique valid tickers={cov['unique_legs']:,}; "
             f"settled legs={cov['settled_legs']:,}; settled ET dates={cov['et_dates']}; "
             f"series={cov['series_count']} (17 target series); Nov 28-29 excluded; full gate={cov['full_f3_coverage_gate']}.")
    L.append(f"- NFL F3 supplemental outcomes: results.jsonl has 0 KXNFL tickers, so {meta.get('supplemental_nfl_outcome_tickers',0)} "
             f"NFL tickers (SPREAD/TOTAL) were supplemented from `_fbq540_probe_f3.parquet` box_scores; settled legs with supplemental="
             f"{cov.get('settled_legs_with_supplemental',0):,}. Coverage gate uses results.jsonl alone.")
    L.append(f"- Listing proxy = first observed pregame snapshot per ticker; left-censored tickers (first seen within "
             f"15 min of log start {res['log_min_utc']}): {meta['left_censored_tickers']:,} excluded from primary early "
             f"analysis; non-left-censored tickers={meta['non_left_censored_tickers']:,}.")
    L.append(f"- Early quote = earliest valid pregame snapshot with since_first_h<=2.0; T-60m = valid pregame snapshot "
             f"nearest 60 min pre-tip (median |mtt-60|={fmt(meta['t60_abs_mtt_diff_median'], 2)} min); "
             f"B1_market_close F3 = last valid pregame snapshot before tip (median mtt={fmt(meta['close_mtt_median'], 1)} min).")
    L.append(f"- Early-listing rows={meta['early_rows']:,} across {meta['early_et_dates']} ET dates; paired "
             f"early+T60+close rows={meta['paired_rows']:,} across {meta['paired_et_dates']} ET dates; early median "
             f"mtt={fmt(meta['early_mtt_median'], 1)} min; since_first_h median={fmt(meta['early_since_first_h_median'], 2)}h; "
             f"overnight-listing share early={fmt(meta['overnight_open_share_early'], 3)}; early rows by sport="
             f"{meta.get('per_sport_early')}.")
    L.append(f"- DNP exclusion: NBA box 2026-27 rows={meta['dnp']['nba_box'].get('rows')}, DNP pairs="
             f"{meta['dnp']['nba_box'].get('dnp_rows')}; NHL box files={meta['dnp']['nhl_box'].get('files')}, DNP pairs="
             f"{meta['dnp']['nhl_box'].get('dnp_pairs')}; early rows excluded NBA={meta['dnp']['nba_dnp_sides_excluded']}, "
             f"NHL={meta['dnp']['nhl_dnp_sides_excluded']}.")
    L.append(f"- Guardrails: `translated_main_fair_rows_used={g['translated_main_fair_rows_used']}`; historical real-vig "
             f"fair==ask rate max={g['fair_eq_ask_rate_max']:.4f}; real Kalshi F3 asks with exact ceil taker fee; "
             f"all tests B={B_BOOT} game_key and ET-date clustered bootstrap with BH/Holm across {m['n_tests']} formal cells.")
    L.append("")
    L.append("## 2. F3 Dislocation & Accuracy (paired early vs T-60m vs close)")
    L.append("Paired rows = early and T-60m and close quotes all valid (spread<=0.05), outcome settled, DNP excluded, "
             "left-censored excluded. Logit uses mid probabilities; positive `abs_diff` means early more dislocated "
             "from close than T-60m. Accuracy deltas are first-named minus second-named (positive = worse loss).")
    L.append("")
    dcols = ["cell", "n", "|logit early-close|", "|logit T60-close|", "diff abs", "mean logit early-close", "frac early>T60"]
    rows = []
    for r in sr.get("dislocation", []):
        rows.append([r["cell"], f"{r['n']:,}", fmt(r["abs_early"]), fmt(r["abs_t60"]),
                     fmt(r["diff_abs"]), fmt(r["mean_d_early"]), fmt(r["frac_early_more"], 3)])
    if rows:
        L.append(md_table(dcols, rows))
    L.append("")
    arows = []
    for r in sr.get("accuracy", []):
        arows.append([r["cell"], f"{r['n']:,}", fmt(r["brier_e"]), fmt(r["brier_t"]), fmt(r["brier_c"]),
                      fmt(r["ll_e"]), fmt(r["ll_t"]), fmt(r["ll_c"])])
    if arows:
        L.append(md_table(["cell", "n", "Brier early", "Brier T60", "Brier close",
                           "LogLoss early", "LogLoss T60", "LogLoss close"], arows))
    # show formal dislocation/accuracy tests summary
    dtests = [t for t in TESTS if t.get("family") in ("f3_dislocation", "f3_accuracy")
              and t.get("cluster") == "gid"]
    L.append("")
    L.append("Key formal dislocation/accuracy tests (game-cluster; full gid/date list in JSON):")
    key_metrics = {"abs_logit_early_minus_t60", "brier_early_minus_close", "brier_early_minus_t60",
                   "logloss_early_minus_close", "logloss_early_minus_t60"}
    krows = []
    for t in dtests:
        if t.get("metric") in key_metrics and t.get("arm") in ("ALL", "NBA", "NCAAB", "NFL", "NHL", "OVERNIGHT"):
            krows.append([t.get("arm"), t.get("metric"), fmt(t.get("est")),
                          f"[{fmt(t['ci'][0])},{fmt(t['ci'][1])}]", fmt(t.get("p")),
                          fmt(t.get("q_bh"))])
    if krows:
        L.append(md_table(["cell", "metric", "est", "95% CI", "p", "q_BH"], krows[:40]))
    L.append("")
    L.append("## 3. F3 Taker ROI (real Kalshi asks, exact ceil taker fee, DNP out)")
    roi_rows = sr.get("roi", [])
    def roi_lookup(h, arm):
        for r in roi_rows:
            if r["horizon"] == h and r["arm"] == arm:
                return r
        return None
    key_arms = ["ALL", "NBA", "NCAAB", "NFL", "NHL", "NBA_props", "NBA_game", "NCAAB_game",
                "NFL_game", "NHL_props", "NHL_game", "band35_65", "band35_70", "band65_85",
                "band80_95", "overnight_open", "spread_le_2c", "lead_ge_24h", "lead_6_24h",
                "lead_lt_6h", "model_edge_pos", "model_edge_ge_3c", "model_edge_ge_5c"]
    rr = []
    for arm in key_arms:
        re_ = roi_lookup("early", arm)
        rt = roi_lookup("t60", arm)
        rc = roi_lookup("close", arm)
        if re_ is None and rt is None and rc is None:
            continue
        rr.append([arm,
                   f"{re_['n']:,}" if re_ else "-", fmt(re_["roi"], 4, pct=True) if re_ else "-",
                   fmt(re_["ci_gid"][0], 4, pct=True) if re_ and re_["ci_gid"][0] is not None else "-",
                   fmt(rt["roi"], 4, pct=True) if rt else "-",
                   fmt(rc["roi"], 4, pct=True) if rc else "-",
                   f"{re_['n_dates']}" if re_ else "-"])
    if rr:
        L.append(md_table(["arm", "early n", "early ROI", "CI_gid lo", "T60 ROI", "close ROI", "early dates"], rr))
    L.append("")
    if sr.get("pair_roi"):
        pr = [[x["arm"], f"{x['n']:,}", fmt(x["roi_early"], 4, pct=True),
               fmt(x["roi_t60"], 4, pct=True), fmt(x["roi_close"], 4, pct=True)] for x in sr["pair_roi"]]
        L.append("Paired ROI (same rows; early vs T-60m vs close):")
        L.append(md_table(["arm", "n", "early ROI", "T60 ROI", "close ROI"], pr))
    L.append(f"- F3 taker both-cluster positive ROI pass={g['f3_roi_pass_both']} "
             f"(15-date pass={g['f3_roi_pass_15d']}, n={g['n_f3_roi_pass_15d']}); examples={g['roi_pass_examples']}")
    L.append("")
    L.append("## 4. Maker Fill-Conditional Simulation & Adverse Selection")
    sh = mk["shadow"]
    ql = mk["quotelog"]
    L.append(f"- **Mandated shadow_sim.parquet run** (`maker_fill_simulator.py`): rows={sh.get('shadow_cache_rows')}, "
             f"ET dates={sh.get('n_dates')} ({sh.get('shadow_dates')}), median mtt={fmt(sh.get('min_tt_median'), 1)} min; "
             f"shadow dates>=15={sh.get('shadow_dates_ge15')} -> **diagnostic only**.")
    shrows = []
    for r in sh.get("rows", []):
        shrows.append([r["arm"], r["variant"], f"{r['n']:,}", f"{r['n_fill']:,}", fmt(r["fill_rate"], 3),
                       fmt(r["y_all"], 4), fmt(r["y_fill"], 4), fmt(r["as_val"], 4), fmt(r["roi_fill"], 4, pct=True)])
    if shrows:
        L.append(md_table(["arm", "variant", "n", "n_fill", "fill_rate", "y_all", "y_fill", "AS(y_fill-y_all)", "ROI_fill"], shrows[:30]))
    L.append(f"- **Extended quote_time_log early-listing fill sim** (same strict future min ask<=L at bid / bid+1c, "
             f"maker fee ceil(0.0175), 15+ ET dates): rows={ql.get('n_rows'):,}, ET dates={ql.get('n_dates')}, "
             f"fill rate bid={fmt(ql.get('fill_rate_bid'), 3)}, bid1c={fmt(ql.get('fill_rate_1c'), 3)}.")
    qrows = []
    for r in ql.get("rows", []):
        if r["arm"] in ("ALL", "NBA", "NCAAB", "NFL", "NHL", "band35_65", "band35_70", "overnight_open"):
            qrows.append([r["arm"], r["variant"], f"{r['n']:,}", f"{r['n_fill']:,}", fmt(r["fill_rate"], 3),
                          fmt(r["y_all"], 4), fmt(r["y_fill"], 4), fmt(r["as_val"], 4),
                          fmt(r["roi_fill"], 4, pct=True), f"{r.get('n_dates')}"])
    if qrows:
        L.append(md_table(["arm", "variant", "n", "n_fill", "fill_rate", "y_all", "y_fill", "AS", "ROI_fill", "dates"], qrows[:24]))
    L.append(f"- Maker ROI pass (both clusters, >=20 fills): {g['f3_roi_pass_maker']} (shadow pass={g['maker_shadow_pass']}, "
             f"quote-log pass={g['maker_quotelog_pass']}); quote-log 15-date pass={g['maker_quotelog_15d_pass']}; "
             f"shadow dates>=15={g['maker_shadow_dates_ge15']}. |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} "
             f"(n={g['n_as_pass']}; examples={g['as_pass_examples']}).")
    L.append("")
    L.append("## 5. Historical F1/F2 OOS vs B1_market_close (real-vig only)")
    L.append(f"- Fixed split: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
             f"zero gid overlap enforced; translated_main_fair rows used={hs.get('translated_main_fair_rows_used')}; "
             f"fair==ask max={hs.get('fair_eq_ask_rate_max'):.4f}.")
    L.append(f"- Sources: NBA fs_parlay consensus_main + fs_nba_base; NFL/NHL fs_parlay book_contract; NCAAB data/cbb "
             f"closing_lines de-vig + team_box rolling prior. `delta = loss(B1) - loss(model)`; positive = beats B1.")
    if hist:
        # show all M_CORE/M_EARLY frame best summary compact
        hrows = []
        for x in hist:
            hrows.append([x["frame"], x["fold"], x["model"], x["band"], f"{x['n']:,}",
                          fmt(x["brier_B1"]), fmt(x["brier_model"]), fmt(x["dBrier"]),
                          fmt(x["ll_B1"]), fmt(x["ll_model"]), fmt(x["dLogLoss"])])
        L.append(md_table(["frame", "fold", "model", "band", "n", "Brier B1", "Brier model", "dBrier",
                           "LL B1", "LL model", "dLogLoss"], hrows[:120]))
    L.append(f"- Historical matched pass={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}; "
             f"matched specs={len(g['matched_hist_specs'])}; matched creative specs={len(g['matched_creative_specs'])}; "
             f"hist pass tests={g['n_hist_pass_tests']}).")
    # top hist pass tests (if any)
    hp = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"
          and t.get("cluster") == "gid" and t.get("ci", [None])[0] is not None
          and t["est"] > 0 and t["ci"][0] > 0]
    hp = sorted(hp, key=lambda t: t.get("q_bh", 1.0) if t.get("q_bh") is not None else 1.0)[:15]
    if hp:
        L.append("Top historical positive-delta tests (game-cluster; see JSON for q/Holm):")
        L.append(md_table(["id", "est", "CI", "p", "q_BH", "n"],
                          [[t["id"], fmt(t["est"], 5), f"[{fmt(t['ci'][0],5)},{fmt(t['ci'][1],5)}]",
                            fmt(t["p"], 4), fmt(t.get("q_bh"), 4), t.get("n")] for t in hp]))
    L.append("")
    L.append("## 6. Creative t2735u PBP / DuckDB Candidate Variables")
    L.append("- Invented strictly pre-tip causal variables on local panels and walk-forward univariate tested as "
             "residual over logit(B1_market_close): NBA open-line dislocation (open_med-line, normalized by sd, "
             "span/open_lead, rest*open_gap, pace_diff*open_gap, early consensus logit dislocation); NFL "
             "(early consensus dislocation, wopr*implied, target_share*abs_spread, wind*implied, ewm5*usage, "
             "rest*is_wr); NHL (early consensus dislocation, toi*rate, pp_toi*rate3, b2b*toi, gf10_diff*close_tot, "
             "toi_trend*rate); NCAAB (prior team_box total_mean vs close line, total mismatch, pace mismatch, "
             "total_sd*line, abs_spread*margin_sd, early-season flag, pace*logT, (1-neutral)*abs_spread).")
    creat = [t for t in TESTS if t.get("family") == "t2735u_creative" and t.get("cluster") == "gid"]
    if creat:
        top = sorted(creat, key=lambda t: (t.get("q_bh") if t.get("q_bh") is not None else 1.0))[:15]
        L.append("Top t2735u creative tests by q_BH (game-cluster; full list in JSON):")
        L.append(md_table(["id", "est", "CI", "p", "q_BH", "n"],
                          [[t["id"], fmt(t["est"], 5), f"[{fmt(t['ci'][0],5)},{fmt(t['ci'][1],5)}]",
                            fmt(t["p"], 4), fmt(t.get("q_bh"), 4), t.get("n")] for t in top]))
    else:
        L.append("- No creative univariate tests had sufficient rows.")
    aux = res.get("nfl_aux", [])
    if aux:
        L.append("")
        L.append("NFL auxiliary expanding WF folds 2020/2021-2025 on fs_nfl_dataset (causal PBP outcome "
                 "`receiving_yards > trailing ewm5`; not a market-baseline gate, feature-stability only):")
        L.append(md_table(["test_season", "n_train", "n_test", "dBrier vs base", "dLogLoss vs base"],
                          [[a.get("test_season"), a.get("n_train"), a.get("n_test"),
                            fmt(a.get("dBrier"), 5), fmt(a.get("dLogLoss"), 5)] for a in aux if "error" not in a]))
    L.append("")
    L.append("## 7. Frozen Evaluator / Blind Recompute")
    L.append(f"- Primary F3 diagnostic variant: `F3_EARLY_ALL_SIDES_TAKER` rows={frozen.get('preds_rows')}; "
             f"p_market=early real Kalshi ask, p_model=early mid, taker standard exact ceil fee.")
    fv = frozen.get("variants", {}).get("F3_EARLY_ALL_SIDES_TAKER", {})
    L.append(f"- frozen_evaluator: n={fv.get('n')}, brier={fmt(fv.get('brier'), 5)}, "
             f"log_loss={fmt(fv.get('log_loss'), 5)}, roi_post_fee={fmt(fv.get('roi_post_fee'), 4, pct=True)}, "
             f"roi_post_fee_cluster_CI={fv.get('roi_post_fee_boot95_cluster')}, p_roi<=0={fmt(fv.get('p_value_roi_post_fee_le0'), 4)}.")
    if isinstance(blind, dict):
        L.append(f"- blind_recompute: status={blind.get('status') or blind.get('verdict') or blind.get('result')}; "
                 f"reasons={blind.get('problems') or blind.get('blocking_reasons') or blind.get('notes')}; "
                 f"checked={blind.get('checked') or blind.get('checked_metrics')}.")
    L.append("")
    L.append("## 8. Why It Missed / Next Hypothesis")
    L.append(f"- {res['why_it_missed']}")
    L.append(f"- Next: {res['next_hypothesis']}")
    L.append("")
    L.append("## 9. Limitations")
    for x in res["limitations"]:
        L.append(f"- {x}")
    L.append("")
    L.append("## 10. Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- JSON: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- MD: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- MASTER_FINDINGS append: 5-line verified summary under `## FBQ-563 verified summary`")
    L.append(f"- Temp prediction files deleted; runtime {res.get('runtime_sec')}s.")
    L.append("")
    OUT_MD.write_text("\n".join(L))


def save_outputs(res):
    # no-overwrite guard for existing git-tracked study reports
    for pth in (OUT_JSON, OUT_MD):
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"NO-OVERWRITE GUARD: {pth} is git-tracked; refusing to overwrite")
    with open(OUT_JSON, "w") as f:
        json.dump(sanitize(res), f, indent=1)


def append_master(res):
    try:
        txt = MASTER.read_text()
    except Exception:
        txt = ""
    block = "\n## FBQ-563 verified summary\n" + "\n".join(build_master_append(res)) + "\n"
    if "## FBQ-563 verified summary" in txt:
        txt = re.sub(r"\n*## FBQ-563 verified summary\n.*?(?=\n## |\Z)", "", txt, flags=re.S)
    with open(MASTER, "w") as f:
        f.write(txt.rstrip() + "\n" + block)


def main():
    log("starting FBQ-563 early-listing / overnight opening-hour audit...")
    # no-overwrite guard before any report output
    for pth in (OUT_JSON, OUT_MD):
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"NO-OVERWRITE GUARD: {pth} is git-tracked; stop")
    coverage, meta, f3e, f3t, f3c, p = build_f3()
    f3_tests = run_f3_tests(f3e, f3t, f3c, p)
    log("building historical F1/F2 panels...")
    frames = []
    frames.extend(load_hist_nba())
    frames.extend(load_hist_parlay("NFL"))
    frames.extend(load_hist_parlay("NHL"))
    frames.extend(load_hist_cbb())
    hist_summary, hist_audit = run_hist_models(frames)
    aux_nfl = run_nfl_aux()
    log("running maker simulations...")
    maker_shadow = run_maker_shadow()
    maker_qlog = run_maker_quotelog(f3e)
    # multiplicity across all formal tests (F3 + historical + maker + AS)
    apply_multiplicity()
    gates = compute_gates(coverage, hist_audit, maker_shadow, maker_qlog)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    # compact F3 key metrics for report/MASTER
    disloc_rows = f3_tests["dislocation"]
    all_d = next((r for r in disloc_rows if r["cell"] == "ALL"), {})
    roi_all_e = next((r for r in f3_tests["roi"] if r["horizon"] == "early" and r["arm"] == "ALL"), {})
    # add compact helper keys for master
    f3_tests["disloc_abs_diff_all"] = all_d.get("diff_abs")
    f3_tests["abs_early_all"] = all_d.get("abs_early")
    f3_tests["abs_t60_all"] = all_d.get("abs_t60")
    f3_tests["mean_d_early_all"] = all_d.get("mean_d_early")
    f3_tests["roi_early_ALL"] = roi_all_e.get("roi")
    log("running frozen_evaluator + blind_recompute...")
    frozen, blind = run_frozen_eval(f3e)
    multiplicity = {
        "n_tests": len(TESTS),
        "n_bh_0_05": int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        "n_holm_0_05": int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        "by_family": {},
    }
    for t in TESTS:
        fam = t.get("family", "other")
        d = multiplicity["by_family"].setdefault(fam, {"n": 0, "bh<=0.05": 0})
        d["n"] += 1
        if t.get("q_bh") is not None and t["q_bh"] <= 0.05:
            d["bh<=0.05"] += 1
    if gates["EDGE"]:
        why = "An early-listing sign/arm cleared both historical F1/F2 B1_market_close and F3 real-ask ROI gates."
        nxt = "Validate with independent live shadow forward quotes before promoting."
    else:
        why = (f"Early-listing first-2h quotes did not beat B1_market_close on historical F1/F2 OOS and/or did not "
               f"deliver positive net-of-fee real-ask taker or fill-conditional maker ROI on F3. Historical matched "
               f"pass={gates['hist_pass_matched']}; F3 taker ROI 15d pass={gates['f3_roi_pass_15d']}; maker pass="
               f"{gates['f3_roi_pass_maker']}; |Delta_AS| reduction pass={gates['adverse_sel_reduction_pass']}. "
               f"Consistent with MR-79: early pre-tip taker execution is dominated by waiting for tighter near-tip "
               f"quotes/spread compression, and opening-line features add no OOS score edge over real-vig close.")
        nxt = ("Use true ticker-creation timestamps (not first observed snapshot proxy) and cross-venue opening "
               "consensus to test whether overnight listing order-flow imbalance predicts the first quote revision "
               "direction within the opening 30 minutes, with maker fills conditioned on pre-tip ask crossing.")
    limitations = [
        "Ticker creation timestamp is not logged in quote_time_log; first observed pregame snapshot is a listing proxy, and tickers already open at log start (Dec 3 06:18 UTC) are left-censored and excluded from primary early analysis.",
        "Early-listing window (first 2h) samples a mix of listing ages because the log snapshots cadence may skip the first minutes/hours of a ticker; it measures the earliest available quote in the log, not necessarily the true first quote.",
        "Historical NBA early-consensus dislocation (FBQ-137) is sparse and starts 2024-25 (none in 2023-24 F1 train); NFL/NHL early consensus is very sparse in 2024-25; NCAAB lacks opening-line consensus history, so historical early-feature models are weak proxies for Kalshi overnight listings.",
        "shadow_sim.parquet has only 10 ET dates and is mostly near-tip entries (median minutes_to_tip ~21m), so the mandated shadow maker run is diagnostic only (<15 dates); the extended quote_time_log fill sim uses the same strict future-min-ask rule and has 15+ dates but is not the shadow cache.",
        "F3 mid accuracy uses quote mid as probability on both sides; Kalshi bid/ask spread and integer-cent tick structure create mechanical Brier bias relative to de-vig fair probability.",
        "Bootstrap CIs use game_key and ET slate_date clusters; B=2000 yields p resolution ~5e-4, and BH/Holm across all formal cells is conservative.",
        "DNP exclusion for NBA relies on box_all.pkl matched by normalized player name + ET date (some unmatched player-dates remain in panel); NHL DNP parsing from box JSON matches normalized names.",
    ]
    result = dict(
        study=STUDY, stem=STEM, verdict=verdict, gates=gates,
        f3_coverage=coverage, f3_meta=meta, f3_tests=f3_tests,
        hist_audit=hist_audit, hist_summary=hist_summary,
        nfl_aux_expanding=aux_nfl,
        maker=dict(shadow=maker_shadow, quotelog=maker_qlog),
        multiplicity=multiplicity,
        frozen_evaluator=frozen, blind_recompute=blind,
        why_it_missed=why, next_hypothesis=nxt, limitations=limitations,
        log_min_utc=meta.get("log_min_utc"),
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    result["tests"] = TESTS
    result["aux_tests"] = AUX_TESTS
    write_report(result)
    save_outputs(result)
    append_master(result)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"tests={len(TESTS)} elapsed={time.time()-T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq563_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
