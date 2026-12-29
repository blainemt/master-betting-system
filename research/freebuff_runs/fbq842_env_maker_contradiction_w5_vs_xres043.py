#!/usr/bin/env python3
"""FBQ-842: reconcile W5-D27 (+4.1% join-the-bid proxy) vs XRES-043 NO EDGE.

Research only. Read-only derived parquet/jsonl inputs (no SQLite opened).
Writes only the FBQ-842 JSON and Markdown report next to this script.
Hard cutoff: ET slate_date <= 2026-12-26. No bets, no APIs, no git commit/push.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
import re
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression

warnings.filterwarnings("ignore")

T0 = time.time()
ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research/freebuff_runs"
B19 = ROOT / "research/runpod_gpu/batch19_build/data"
QTL = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CUTOFF = "2026-12-26"
TRAIN_END = "2026-12-12"
TEST_START = "2026-12-13"
BAD_DATES = {"2026-11-28", "2026-11-29"}
OUT_JSON = RUNS / "fbq842_env_maker_contradiction_w5_vs_xres043.json"
OUT_MD = RUNS / "fbq842_env_maker_contradiction_w5_vs_xres043.md"
OUT_PREDS = RUNS / "fbq842_env_maker_contradiction_w5_vs_xres043_preds.csv"

SHADOW = RUNS / "xres042_work/inputs/shadow_sim.parquet"
W5_F3 = RUNS / "w5_d27_maker_work/w5_d27_maker_f3_panel.parquet"
FEE_JSON = RUNS / "w5_d27_maker_work/w5_d27_maker_fee_series.json"
W5_JSON = RUNS / "w5_d27_maker_work/w5_d27_maker_shadow_sim_bands.json"
PANEL_ENTRIES = RUNS / "xres037_work/panel_entries.parquet"
SIM_PATH = RUNS / "xres042_work/inputs/maker_fill_simulator.py"
BOX_ALL = RUNS / "fbq793_work/inputs/box_all.parquet"
PBP_PLAYER = RUNS / "fbq793_work/inputs/pbp_player_games.parquet"
NBA_BOX = B19 / "nba_box_player_games.parquet"
NHL_BOX = B19 / "nhl_box_player_games.parquet"
NBA_GAMES = B19 / "nba_games.parquet"
NHL_GAMES = B19 / "nhl_games.parquet"
NFL_GAMES = B19 / "nfl_games.parquet"
KPS = B19 / "kalshi_pregame_snapshots.parquet"
BOOK_SNAP = B19 / "book_game_snapshots_dec.parquet"
SHARP = B19 / "sharp_event_odds.parquet"
SHADOW_DB = ROOT / "research/strategy_lab/shadow_quotes.db"

EXPECTED = {
    "kalshi_pregame_snapshots": 3028906,
    "book_game_snapshots_dec": 1515041,
    "sharp_event_odds": 5442994,
    "nba_games": 3904,
    "nhl_games": 4547,
    "nfl_games": 1127,
    "nba_box_player_games": 6579,
    "nhl_box_player_games": 17712,
}


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def norm_name(s):
    s = s.astype(str)
    s = s.str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("ascii")
    s = s.str.lower().str.replace(r"[.'\-]", "", regex=True)
    s = s.str.replace(r"\s+", " ", regex=True).str.strip()
    return s.replace({"nan": np.nan, "": np.nan})


def date_int(s):
    return pd.to_datetime(s).dt.strftime("%Y%m%d").astype("int64")


def kalshi_fee_ceil(price, rate):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    r = np.asarray(rate, dtype=float)
    if r.ndim == 0:
        if float(r) <= 0.0:
            return np.zeros_like(p)
        return np.ceil(float(r) * p * (1.0 - p) * 100.0 - 1e-12) / 100.0
    r = np.clip(r, 0.0, None)
    out = np.ceil(r * p * (1.0 - p) * 100.0 - 1e-12) / 100.0
    return np.where(r > 0.0, out, 0.0)


def stable_half_mask(ticker, side):
    out = np.empty(len(ticker), dtype=bool)
    for i, (t, s) in enumerate(zip(ticker, side)):
        out[i] = hashlib.md5(f"{t}|{s}".encode()).digest()[0] < 128
    return out


def parquet_meta(path):
    import pyarrow.parquet as pq

    pf = pq.ParquetFile(str(path))
    return int(pf.metadata.num_rows), list(pf.schema_arrow.names)


def as_of_haircut_pp(fill_rate):
    if fill_rate is None or not np.isfinite(fill_rate):
        return 2.19
    return float(np.interp(fill_rate, [0.1128329379, 0.2007807111], [2.19, 0.81]))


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


def load_fee_map():
    fees = json.loads(FEE_JSON.read_text())
    rate_map, ftype_map = {}, {}
    for s, v in fees.items():
        if not v.get("exists"):
            continue
        ft = v.get("fee_type")
        ftype_map[s] = ft
        if ft == "quadratic":
            rate_map[s] = 0.0
        elif ft == "quadratic_with_maker_fees":
            rate_map[s] = 0.0175
        elif ft == "quadratic_with_combo_maker_fees":
            rate_map[s] = 0.035
        else:
            rate_map[s] = 0.0175
    return rate_map, ftype_map


def bootstrap_metrics(codes, C, y, fill, cost, B=1000, seed=0):
    """Cluster bootstrap for y_fill, y_all, AS, ROI_fill, ROI_posted."""
    if C < 2:
        return None
    codes = np.asarray(codes, dtype=int)
    f = np.asarray(fill, dtype=float)
    y = np.asarray(y, dtype=float)
    cost = np.asarray(cost, dtype=float)
    vals = [np.ones(len(y)), f, y, f * y, f * (y - cost), f * cost, cost]
    M = np.vstack([np.bincount(codes, weights=v, minlength=C) for v in vals]).T
    rng = np.random.default_rng(seed)
    chunks = []
    rem = B
    step = max(1, min(200, B))
    while rem > 0:
        b = min(step, rem)
        idx = rng.integers(0, C, size=(b, C))
        S = M[idx].sum(axis=1)
        n, nf, ys, yf, pnlf, costf, costa = [S[:, k] for k in range(7)]
        with np.errstate(divide="ignore", invalid="ignore"):
            fill_rate = nf / n
            y_all = ys / n
            y_fill = np.where(nf > 0, yf / nf, np.nan)
            AS = y_fill - y_all
            roi_fill = np.where(costf > 0, pnlf / costf, np.nan)
            roi_posted = np.where(costa > 0, pnlf / costa, np.nan)
        chunks.append(np.vstack([fill_rate, y_fill, y_all, AS, roi_fill, roi_posted]).T)
        rem -= b
    D = np.vstack(chunks)

    def summarize(col):
        d = D[:, col]
        d = d[np.isfinite(d)]
        if len(d) < 2:
            return [None, None], None, None
        lo, hi = np.percentile(d, [2.5, 97.5])
        p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
        p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
        p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
        return [float(lo), float(hi)], p_two, float(p_lo)

    keys = ["fill_rate", "y_fill", "y_all", "AS", "roi_fill", "roi_posted"]
    out = {}
    for k, key in enumerate(keys):
        ci, p2, ppos = summarize(k)
        out[key] = {"ci": ci, "p_two": p2, "p_pos": ppos}
    return {"n_clusters": int(C), "metrics": out}


def eval_cell(sub, L, fill, rate, B=1000, seed=0, ref_price_mu=None, price_for_mu=None, label=None):
    """Point metrics, clustered CIs, price-matched placebo, CoS-064 haircut."""
    sub = sub.reset_index(drop=True)
    L = np.asarray(L, dtype=float)
    fill = np.asarray(fill, dtype=bool)
    hit = sub["hit"].to_numpy(dtype=float)
    rate = np.asarray(rate, dtype=float)
    n = len(sub)
    if n == 0:
        return None
    fee = kalshi_fee_ceil(L, rate)
    cost = L + fee
    nf = int(fill.sum())
    y_all = float(hit.mean())
    y_fill = float(hit[fill].mean()) if nf > 0 else None
    AS = (y_fill - y_all) if y_fill is not None else None
    pnl_f = fill * (hit - cost)
    pnlf_sum = float(pnl_f.sum())
    costf_sum = float(cost[fill].sum()) if nf > 0 else 0.0
    costa_sum = float(cost.sum())
    roi_fill = (pnlf_sum / costf_sum) if costf_sum > 0 else None
    roi_posted = (pnlf_sum / costa_sum) if costa_sum > 0 else None
    buy_all_roi = float((hit - cost).sum() / costa_sum) if costa_sum > 0 else None
    out = {
        "label": label, "n": int(n), "n_fill": nf,
        "fill_rate": float(nf / n),
        "n_games": int(sub["game_cluster"].nunique()) if "game_cluster" in sub else None,
        "n_dates": int(sub["date_str"].nunique()) if "date_str" in sub else None,
        "n_tickers": int(sub["ticker"].nunique()) if "ticker" in sub else None,
        "y_all": y_all, "y_fill": y_fill, "AS": AS,
        "AS_pp": (100.0 * AS) if AS is not None else None,
        "mean_L": float(L.mean()),
        "mean_ask": float(sub["ask"].mean()) if "ask" in sub else None,
        "roi_fill": roi_fill, "roi_posted": roi_posted,
        "buy_all_roi": buy_all_roi,
        "pnl_cents_per_posted": float(100.0 * pnlf_sum / n),
    }
    cents = np.round(np.asarray(price_for_mu if price_for_mu is not None else L, dtype=float) * 100.0).astype(int)
    if ref_price_mu is None:
        mu_map = pd.DataFrame({"c": cents, "h": hit}).groupby("c")["h"].mean().to_dict()
    else:
        mu_map = ref_price_mu
    mu = np.array([mu_map.get(c, y_all) for c in cents])
    if nf > 0:
        exp_pnl = float((mu[fill] - cost[fill]).sum())
        resid = np.where(fill, hit - mu, 0.0)
        if "game_cluster" in sub:
            cp, up = pd.factorize(sub["game_cluster"].astype(str).to_numpy())
            clsum = np.bincount(cp, weights=resid, minlength=len(up))
            var_num = float((clsum ** 2).sum())
        else:
            var_num = float((mu[fill] * (1.0 - mu[fill])).sum())
        se_num = math.sqrt(var_num) if var_num > 0 else np.nan
        z = (pnlf_sum - exp_pnl) / se_num if (np.isfinite(se_num) and se_num > 0) else np.nan
        p_pl = float(2.0 * (1.0 - norm.cdf(abs(z)))) if np.isfinite(z) else None
        out["placebo_roi_fill"] = exp_pnl / costf_sum
        out["placebo_roi_diff"] = (roi_fill - out["placebo_roi_fill"]) if roi_fill is not None else None
        out["placebo_z"] = float(z) if np.isfinite(z) else None
        out["placebo_p_two"] = p_pl
    else:
        out["placebo_roi_fill"] = out["placebo_roi_diff"] = None
        out["placebo_z"] = out["placebo_p_two"] = None
    hpp = as_of_haircut_pp(out["fill_rate"])
    out["cos064_haircut_pp"] = hpp
    h = hpp / 100.0
    out["AS_haircut_pp"] = (out["AS_pp"] - hpp) if out["AS_pp"] is not None else None
    if nf > 0 and costf_sum > 0:
        out["roi_fill_haircut"] = (pnlf_sum - nf * h) / costf_sum
        out["roi_posted_haircut"] = (pnlf_sum - nf * h) / costa_sum
    else:
        out["roi_fill_haircut"] = out["roi_posted_haircut"] = None
    if B and "date_str" in sub and "game_cluster" in sub:
        for tag, col in [("date", "date_str"), ("gid", "game_cluster")]:
            codes, uniq = pd.factorize(sub[col].astype(str).to_numpy())
            C = len(uniq)
            bt = bootstrap_metrics(codes, C, hit, fill, cost, B=B, seed=seed + (100003 if tag == "gid" else 0))
            out[f"ci_{tag}"] = bt
    return out


# ===========================================================================
# DATA INVENTORY / F3 BUILD
# ===========================================================================
def build_inventory(rate_map):
    inv = {"parquet_inputs": {}, "results_jsonl_rows": int(sum(1 for _ in open(RESULTS, "rb"))),
           "fees_series_count": len(rate_map), "shadow_quotes_db_bytes": None}
    for name in EXPECTED:
        path = path_of_name(name)
        rows, cols = parquet_meta(path)
        inv["parquet_inputs"][name] = {"rows": rows, "expected_rows": EXPECTED[name],
                                       "match": rows == EXPECTED[name], "n_cols": len(cols),
                                       "cols": cols}
    for name, path in [("shadow_sim", SHADOW), ("w5_f3_panel", W5_F3), ("panel_entries", PANEL_ENTRIES),
                       ("box_all", BOX_ALL), ("pbp_player_games", PBP_PLAYER), ("kalshi_pregame_snapshots", KPS)]:
        if (name in inv["parquet_inputs"]):
            continue
        rows, cols = parquet_meta(path)
        inv["parquet_inputs"][name] = {"rows": rows, "n_cols": len(cols)}
    if SHADOW_DB.exists():
        inv["shadow_quotes_db_bytes"] = int(os.path.getsize(SHADOW_DB))
    # F3 coverage gate: full multi-date quote_time_log joined to results.jsonl
    con = duckdb.connect()
    con.execute("SET threads=1; SET memory_limit='400MB'")
    q = f"""
    WITH r AS (SELECT ticker, result FROM read_json_auto('{RESULTS}') WHERE result IN ('yes','no')),
         q AS (
      SELECT ticker, side, CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_et
      FROM read_parquet('{QTL}', union_by_name=true)
      WHERE pregame=true AND ask_valid=true AND minutes_to_tip>0
        AND sport IN ('NBA','NHL','NCAAB','NFL','NCAAF','MLB')
    )
    SELECT count(*) rows, count(distinct q.ticker||'|'||q.side) ticker_sides,
           count(distinct q.ticker) tickers, count(distinct q.slate_et) n_dates,
           min(q.slate_et) date_min, max(q.slate_et) date_max
    FROM q JOIN r USING(ticker) WHERE q.slate_et <= DATE '{CUTOFF}'
    """
    cov = con.execute(q).fetchdf().iloc[0].to_dict()
    con.close()
    cov["date_min"] = str(cov["date_min"])[:10]
    cov["date_max"] = str(cov["date_max"])[:10]
    cov["coverage_gate_15_dates_23k_legs"] = bool(cov["n_dates"] >= 15 and cov["ticker_sides"] >= 23000)
    inv["f3_quote_time_log_coverage"] = cov
    return inv


def path_of_name(name):
    return {
        "kalshi_pregame_snapshots": KPS, "book_game_snapshots_dec": BOOK_SNAP,
        "sharp_event_odds": SHARP, "nba_games": NBA_GAMES, "nhl_games": NHL_GAMES,
        "nfl_games": NFL_GAMES, "nba_box_player_games": NBA_BOX,
        "nhl_box_player_games": NHL_BOX,
    }[name]


def build_f3_panel():
    con = duckdb.connect()
    con.execute("SET threads=1; SET memory_limit='400MB'")
    q = f"""
    WITH r AS (SELECT ticker, result FROM read_json_auto('{RESULTS}') WHERE result IN ('yes','no')),
    raw AS (
      SELECT snapshot_ts_utc, sport, series, market_type, ticker, line, game_key,
             event_ticker, game_id, player, team, game_start_utc, minutes_to_tip,
             side, bid, ask, ask_valid, model_p, proj_minutes, injury_status
      FROM read_parquet('{QTL}', union_by_name=true)
      WHERE pregame=true AND ask_valid=true AND minutes_to_tip>0
        AND sport IN ('NBA','NHL','NCAAB','NFL','NCAAF','MLB')
    ),
    ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
      FROM raw
    )
    SELECT x.*, r.result FROM ranked x JOIN r USING(ticker) WHERE x.rn=1
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["slate_date"] = pd.to_datetime(df["game_start_utc"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[df["slate_date"] <= CUTOFF].copy()
    df["slate_date"] = df["slate_date"].astype(str)
    df = df[~df["slate_date"].isin(BAD_DATES)].copy()
    for c in ["bid", "ask", "minutes_to_tip", "model_p", "line"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread"] = (df["ask"] - df["bid"]).clip(lower=0).round(4)
    df["hit"] = (df["side"].astype(str).str.lower() == df["result"].astype(str).str.lower()).astype(int)
    df["player_n"] = norm_name(df["player"])
    df["game_cluster"] = df["game_key"].fillna(df["sport"].astype(str) + "|" + df["ticker"].astype(str).str.split("-").str[1])
    df["date_str"] = df["slate_date"]
    return df


def prepare_shadow(rate_map):
    s = pd.read_parquet(SHADOW).copy()
    s["date_str"] = s["slate_date"].astype(str)
    s["game_cluster"] = s["gid"].astype(str)
    s["series_rate"] = s["series"].map(rate_map)
    s["rate_series"] = s["series_rate"].fillna(0.0175)
    s["half_mask"] = stable_half_mask(s["ticker"].astype(str), s["side"].astype(str))
    s["L_passive_1c"] = np.minimum(s["bid"] + 0.01, s["ask"] - 0.01).round(4)
    s["fill_passive_1c"] = (s["min_side_ask_pretip"].to_numpy(float) <= s["L_passive_1c"].to_numpy(float) + 1e-9)
    s["fill_q50"] = s["fill_at_L"].astype(bool) & s["half_mask"].to_numpy(bool)
    s["L_uncapped_1c"] = (s["bid"] + 0.01).round(4)
    return s


def prime_price_mu(price, hit):
    c = np.round(np.asarray(price, dtype=float) * 100.0).astype(int)
    return pd.DataFrame({"c": c, "h": np.asarray(hit, dtype=float)}).groupby("c")["h"].mean().to_dict()


def run_shadow_grid(s, B=1000):
    scales = {
        "all": np.ones(len(s), dtype=bool),
        "lt50": (s["L"] >= 0.0) & (s["L"] < 0.50),
        "50-70": (s["L"] >= 0.50) & (s["L"] < 0.70),
        "70-80": (s["L"] >= 0.70) & (s["L"] < 0.80),
        "80-85": (s["L"] >= 0.80) & (s["L"] < 0.85),
        "85-90": (s["L"] >= 0.85) & (s["L"] < 0.90),
        "90-95": (s["L"] >= 0.90) & (s["L"] < 0.95),
        "85-95": (s["L"] >= 0.85) & (s["L"] < 0.95),
        "95+": (s["L"] >= 0.95) & (s["L"] <= 1.0),
        "ask_85-95": (s["ask"] >= 0.85) & (s["ask"] < 0.95),
        "mp_all": s["model_p"].notna() & (s["model_p"] > s["ask"]),
        "mp_85-95_L": s["model_p"].notna() & (s["model_p"] > s["ask"]) & (s["L"] >= 0.85) & (s["L"] < 0.95),
        "mp_85-95_ask": s["model_p"].notna() & (s["model_p"] > s["ask"]) & (s["ask"] >= 0.85) & (s["ask"] < 0.95),
    }
    fee_modes = [("fee0", 0.0), ("fee0.0175", 0.0175), ("series", "series")]
    fill_rules = [
        ("fill_at_L", s["L"].to_numpy(float), s["fill_at_L"].to_numpy(bool)),
        ("fill_at_L_plus_1c", s["L_uncapped_1c"].to_numpy(float), s["fill_at_L_plus_1c"].to_numpy(bool)),
        ("passive_1c_capped", s["L_passive_1c"].to_numpy(float), s["fill_passive_1c"].to_numpy(bool)),
        ("queue_haircut_50", s["L"].to_numpy(float), s["fill_q50"].to_numpy(bool)),
    ]
    ref_mu = prime_price_mu(s["L"].to_numpy(float), s["hit"].to_numpy(float))
    cells = []
    seed = 100
    for scope, mask in scales.items():
        if mask.sum() == 0:
            continue
        sub = s[mask].copy()
        sides = [("all", np.ones(len(sub), dtype=bool))]
        if scope in ("all", "85-95", "mp_all", "mp_85-95_L"):
            for sd in ("yes", "no"):
                sides.append((sd, (sub["side"].astype(str).str.lower() == sd).to_numpy()))
        for sd_name, smask in sides:
            if smask.sum() == 0:
                continue
            ss = sub[smask].reset_index(drop=True)
            for fm, rate in fee_modes:
                r_arr = ss["rate_series"].to_numpy(float) if rate == "series" else np.ones(len(ss), dtype=float) * float(rate)
                for fn, L_all, fill_all in fill_rules:
                    Lx = L_all[mask]
                    fx = fill_all[mask]
                    L2 = Lx[smask]
                    f2 = fx[smask]
                    lbl = f"shadow|{scope}|side={sd_name}|{fm}|{fn}"
                    cell = eval_cell(ss, L2, f2, r_arr, B=B, seed=seed, ref_price_mu=ref_mu, label=lbl)
                    if cell is None:
                        continue
                    cell["scope"] = scope
                    cell["side"] = sd_name
                    cell["fee_mode"] = fm
                    cell["fill_rule"] = fn
                    cells.append(cell)
                    seed += 7
            # end fill/fee
    # multiplicity across shadow grid
    pv = [c.get("ci_date", {}).get("metrics", {}).get("roi_fill", {}).get("p_two") if c.get("ci_date") else None for c in cells]
    pv = [p if p is not None else np.nan for p in pv]
    qv = bh_adjust(pv)
    hv = holm_adjust(pv)
    for c, q, h in zip(cells, qv, hv):
        c["bh_q_roi_fill_date"] = None if not np.isfinite(q) else float(q)
        c["holm_q_roi_fill_date"] = None if not np.isfinite(h) else float(h)
    return cells


def prepare_w5_f3(rate_map):
    d = pd.read_parquet(W5_F3).copy()
    d = d[d["spread"] <= 0.05 + 1e-9].copy()
    d["date_str"] = d["slate_date"].astype(str)
    d["event_key"] = d["ticker"].astype(str).str.split("-").str[1]
    d["game_cluster"] = d["sport"].astype(str) + "|" + d["event_key"].astype(str)
    d["rate_series"] = d["maker_rate"]
    d.loc[d["rate_series"].isna(), "rate_series"] = d["series"].map(rate_map).fillna(0.0175)
    d["half_mask"] = stable_half_mask(d["ticker"].astype(str), d["side"].astype(str))
    d["fill_q50"] = d["fill_bid"].astype(bool) & d["half_mask"].to_numpy(bool)
    d["L_uncapped_1c"] = (d["L_bid"] + 0.01).round(4)
    d["fill_uncapped_1c"] = (d["future_min_ask"].to_numpy(float) <= d["L_uncapped_1c"].to_numpy(float) + 1e-9)
    return d


def run_f3_grid(d, B=1000):
    fee_modes = [("fee0", 0.0), ("fee0.0175", 0.0175), ("series", "series")]
    fill_rules = [
        ("fill_bid", d["L_bid"].to_numpy(float), d["fill_bid"].to_numpy(bool)),
        ("fill_1c_capped", d["L_1c"].to_numpy(float), d["fill_1c"].to_numpy(bool)),
        ("fill_1c_uncapped", d["L_uncapped_1c"].to_numpy(float), d["fill_uncapped_1c"].to_numpy(bool)),
        ("queue_haircut_50", d["L_bid"].to_numpy(float), d["fill_q50"].to_numpy(bool)),
    ]
    ref_mu = prime_price_mu(d["L_bid"].to_numpy(float), d["hit"].to_numpy(float))
    cells = []
    seed = 5000
    base_masks = {
        "85-90_askband": (d["band"] == "85-90"),
        "90-95_askband": (d["band"] == "90-95"),
        "85-95_askband": d["band"].isin(["85-90", "90-95"]),
    }
    for scope, bmask in base_masks.items():
        sub = d[bmask].reset_index(drop=True)
        for sd_name, smask in [("all", np.ones(len(sub), bool))] + [
            (sd, (sub["side"].astype(str).str.lower() == sd).to_numpy()) for sd in ("yes", "no")
        ]:
            if smask.sum() == 0:
                continue
            ss = sub[smask].reset_index(drop=True)
            for fm, rate in fee_modes:
                r_arr = ss["rate_series"].to_numpy(float) if rate == "series" else np.ones(len(ss), float) * float(rate)
                for fn, L_all, fill_all in fill_rules:
                    L2 = L_all[bmask][smask]
                    f2 = fill_all[bmask][smask]
                    lbl = f"f3panel|{scope}|side={sd_name}|{fm}|{fn}"
                    c = eval_cell(ss, L2, f2, r_arr, B=B, seed=seed, ref_price_mu=ref_mu, label=lbl)
                    if c is None:
                        continue
                    c.update(scope=scope, side=sd_name, fee_mode=fm, fill_rule=fn, split="full", horizon="all")
                    cells.append(c)
                    seed += 7
    # horizon splits on 85-95 band
    sub = d[d["band"].isin(["85-90", "90-95"])].reset_index(drop=True)
    bmask = np.ones(len(sub), bool)
    for hz in sorted(sub["horizon"].dropna().unique()):
        hm = (sub["horizon"] == hz).to_numpy()
        if hm.sum() == 0:
            continue
        ss = sub[hm].reset_index(drop=True)
        for fm, rate in [("fee0.0175", 0.0175), ("series", "series")]:
            r_arr = ss["rate_series"].to_numpy(float) if rate == "series" else np.ones(len(ss), float) * float(rate)
            for fn, L_all, fill_all in fill_rules:
                L2 = L_all[bmask][hm]
                f2 = fill_all[bmask][hm]
                c = eval_cell(ss, L2, f2, r_arr, B=B, seed=seed, ref_price_mu=ref_mu,
                              label=f"f3panel|85-95_askband|horizon={int(hz)}|{fm}|{fn}")
                if c is not None:
                    c.update(scope="85-95_askband", side="all", fee_mode=fm, fill_rule=fn, split="full", horizon=str(int(hz)))
                    cells.append(c)
                    seed += 7
    # fixed chronological split IS (<=12-12) vs OOS (>=12-13) on 85-95
    for split, dmask in [("IS", (sub["date_str"] <= TRAIN_END).to_numpy()),
                         ("OOS", (sub["date_str"] >= TEST_START).to_numpy())]:
        if dmask.sum() == 0:
            continue
        ss = sub[dmask].reset_index(drop=True)
        for fm, rate in fee_modes:
            r_arr = ss["rate_series"].to_numpy(float) if rate == "series" else np.ones(len(ss), float) * float(rate)
            for fn, L_all, fill_all in fill_rules:
                L2 = L_all[bmask][dmask]
                f2 = fill_all[bmask][dmask]
                c = eval_cell(ss, L2, f2, r_arr, B=B, seed=seed, ref_price_mu=ref_mu,
                              label=f"f3panel|85-95_askband|split={split}|{fm}|{fn}")
                if c is not None:
                    c.update(scope="85-95_askband", side="all", fee_mode=fm, fill_rule=fn, split=split, horizon="all")
                    cells.append(c)
                    seed += 7
    pv = []
    for c in cells:
        p = c.get("ci_date", {}).get("metrics", {}).get("roi_fill", {}).get("p_two") if c.get("ci_date") else None
        pv.append(p if p is not None else np.nan)
    qv, hv = bh_adjust(pv), holm_adjust(pv)
    for c, q, h in zip(cells, qv, hv):
        c["bh_q_roi_fill_date"] = None if not np.isfinite(q) else float(q)
        c["holm_q_roi_fill_date"] = None if not np.isfinite(h) else float(h)
    return cells


def prepare_panel_entries(rate_map):
    pe = pd.read_parquet(PANEL_ENTRIES).copy()
    pe = pe[pe["slate_et"].astype(str) <= CUTOFF].copy()
    pe["date_str"] = pe["slate_et"].astype(str)
    pe["game_cluster"] = pe["gid"].astype(str)
    pe["rate_series"] = pe["series"].map(rate_map).fillna(0.0175)
    pe["half_mask"] = stable_half_mask(pe["ticker"].astype(str), pe["side"].astype(str))
    pe["L_passive_1c"] = np.minimum(pe["bid"] + 0.01, pe["ask"] - 0.01).round(4)
    pe["fill_bid"] = (pe["fut_min_ask"].to_numpy(float) <= pe["bid"].to_numpy(float) + 1e-9)
    pe["fill_passive_1c"] = (pe["fut_min_ask"].to_numpy(float) <= pe["L_passive_1c"].to_numpy(float) + 1e-9)
    pe["L_uncapped_1c"] = (pe["bid"] + 0.01).round(4)
    pe["fill_uncapped_1c"] = (pe["fut_min_ask"].to_numpy(float) <= pe["L_uncapped_1c"].to_numpy(float) + 1e-9)
    pe["fill_q50"] = pe["fill_bid"].to_numpy(bool) & pe["half_mask"].to_numpy(bool)
    return pe


def run_panel_grid(pe, B=1000):
    fee_modes = [("fee0", 0.0), ("fee0.0175", 0.0175), ("series", "series")]
    fill_rules = [
        ("fill_bid", pe["bid"].to_numpy(float), pe["fill_bid"].to_numpy(bool)),
        ("fill_1c_capped", pe["L_passive_1c"].to_numpy(float), pe["fill_passive_1c"].to_numpy(bool)),
        ("fill_1c_uncapped", pe["L_uncapped_1c"].to_numpy(float), pe["fill_uncapped_1c"].to_numpy(bool)),
        ("queue_haircut_50", pe["bid"].to_numpy(float), pe["fill_q50"].to_numpy(bool)),
    ]
    ref_mu = prime_price_mu(pe["bid"].to_numpy(float), pe["hit"].to_numpy(float))
    mp = pe["model_p"].notna() & (pe["model_p"] > pe["ask"])
    masks = {
        "all_entries": np.ones(len(pe), bool),
        "model_positive": mp.to_numpy(bool),
        "all_ask_85-95": ((pe["ask"] >= 0.85) & (pe["ask"] < 0.95)).to_numpy(bool),
        "mp_ask_85-95": (mp & (pe["ask"] >= 0.85) & (pe["ask"] < 0.95)).to_numpy(bool),
        "all_bid_85-95": ((pe["bid"] >= 0.85) & (pe["bid"] < 0.95)).to_numpy(bool),
        "mp_bid_85-95": (mp & (pe["bid"] >= 0.85) & (pe["bid"] < 0.95)).to_numpy(bool),
    }
    cells = []
    seed = 9000
    for scope, mask in masks.items():
        if mask.sum() == 0:
            continue
        sub = pe[mask].reset_index(drop=True)
        sides = [("all", np.ones(len(sub), bool))]
        if scope in ("all_entries", "model_positive", "mp_ask_85-95", "all_ask_85-95"):
            for sd in ("yes", "no"):
                sides.append((sd, (sub["side"].astype(str).str.lower() == sd).to_numpy()))
        for sd_name, smask in sides:
            if smask.sum() == 0:
                continue
            ss = sub[smask].reset_index(drop=True)
            for fm, rate in fee_modes:
                r_arr = ss["rate_series"].to_numpy(float) if rate == "series" else np.ones(len(ss), float) * float(rate)
                for fn, L_all, fill_all in fill_rules:
                    L2 = L_all[mask][smask]
                    f2 = fill_all[mask][smask]
                    lbl = f"xres_panel|{scope}|side={sd_name}|{fm}|{fn}"
                    c = eval_cell(ss, L2, f2, r_arr, B=B, seed=seed, ref_price_mu=ref_mu, label=lbl)
                    if c is None:
                        continue
                    c.update(scope=scope, side=sd_name, fee_mode=fm, fill_rule=fn)
                    cells.append(c)
                    seed += 7
    pv = []
    for c in cells:
        p = c.get("ci_date", {}).get("metrics", {}).get("roi_fill", {}).get("p_two") if c.get("ci_date") else None
        pv.append(p if p is not None else np.nan)
    qv, hv = bh_adjust(pv), holm_adjust(pv)
    for c, q, h in zip(cells, qv, hv):
        c["bh_q_roi_fill_date"] = None if not np.isfinite(q) else float(q)
        c["holm_q_roi_fill_date"] = None if not np.isfinite(h) else float(h)
    return cells


def trim_sim_cell(c):
    if c is None:
        return None
    out = {"point": c.get("point")}
    for tag in ("ci_gid", "ci_date"):
        if tag in c and c[tag]:
            m = c[tag]
            if "metrics" in m:
                out[tag] = m
            else:
                keep = {k: m.get(k) for k in ["n_clusters", "fill_rate", "y_fill", "y_all", "adverse_vs_all", "roi_fill_ceil", "roi_uncond_ceil", "p_roi_fill_pos"] if k in m}
                out[tag] = keep
    return out


def run_simulator_guardrail(shadow_path, w5p):
    spec = importlib.util.spec_from_file_location("mfs842", str(SIM_PATH))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    std = mod.standardize_shadow_cache(str(shadow_path))
    res = {"module_path": str(SIM_PATH), "shadow_rows": int(len(std)),
           "shadow_dates": int(std["slate_date"].nunique()),
           "coverage_gate_15_dates": bool(std["slate_date"].nunique() >= 15),
           "proxy_only": True, "cells": []}
    band = std[(std["L"] >= 0.85) & (std["L"] < 0.95)].copy()
    specs = [
        ("shadow_all_bid_fee0.0175", std, "L_bid", "fill_bid", 0.0175),
        ("shadow_all_bid_fee0", std, "L_bid", "fill_bid", 0.0),
        ("shadow_85-95_bid_fee0.0175", band, "L_bid", "fill_bid", 0.0175),
        ("shadow_85-95_bid_fee0", band, "L_bid", "fill_bid", 0.0),
        ("shadow_85-95_bid1c_fee0.0175", band, "L_1c", "fill_1c", 0.0175),
        ("shadow_85-95_mid_fee0.0175", band, "L_mid", "fill_mid", 0.0175),
    ]
    for name, dfx, lcol, fcol, rate in specs:
        c = mod.cell_stats(dfx, lcol, fcol, B=1000, seed=42, rate=rate)
        res["cells"].append({"name": name, **trim_sim_cell(c)})
    # cross-check same simulator functions on 19-date W5 F3 85-95 panel (proxy for band)
    f3 = w5p[w5p["band"].isin(["85-90", "90-95"])].copy()
    f3["future_min_ask"] = pd.to_numeric(f3["future_min_ask"], errors="coerce")
    f3["bid"] = pd.to_numeric(f3["bid"], errors="coerce")
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["L_bid"] = mod.passive_limit(f3["bid"], f3["ask"], "bid")
    f3["L_1c"] = mod.passive_limit(f3["bid"], f3["ask"], "bid1c")
    f3["L_mid"] = mod.passive_limit(f3["bid"], f3["ask"], "mid")
    f3["fill_bid"] = (f3["future_min_ask"].to_numpy(float) <= f3["L_bid"].to_numpy(float) + 1e-9).astype(int)
    f3["fill_1c"] = (f3["future_min_ask"].to_numpy(float) <= f3["L_1c"].to_numpy(float) + 1e-9).astype(int)
    f3["fill_mid"] = (f3["future_min_ask"].to_numpy(float) <= f3["L_mid"].to_numpy(float) + 1e-9).astype(int)
    f3["gid"] = f3["game_cluster"].astype(str)
    f3["slate_date"] = f3["date_str"].astype(str)
    f3["model_p"] = np.nan
    for name, lcol, fcol in [("f3panel_85-95_bid_fee0.0175", "L_bid", "fill_bid"),
                             ("f3panel_85-95_bid1c_fee0.0175", "L_1c", "fill_1c"),
                             ("f3panel_85-95_mid_fee0.0175", "L_mid", "fill_mid")]:
        c = mod.cell_stats(f3, lcol, fcol, B=1000, seed=42, rate=0.0175)
        res["cells"].append({"name": name, **trim_sim_cell(c)})
    # CoS-064 adverse-selection haircut note
    res["cos064_haircut_applied_in_report"] = "linear 2.19pp at fill 11.28pct to 0.81pp at fill 20.08pct, clamped"
    return res


# ===========================================================================
# FEATURE DISCOVERY (local box / PBP tables, strict prior only)
# ===========================================================================
def merge_asof_prior(target, t_key, t_date_int, feat, f_key, f_date_int, cols):
    out = pd.DataFrame(np.nan, index=target.index, columns=cols)
    m = target[t_key].notna() & target[t_date_int].notna()
    if not m.any():
        return out
    L = pd.DataFrame({"k": target.loc[m, t_key].values, "d": target.loc[m, t_date_int].values.astype("int64"),
                      "ridx": target.index[m]})
    R = feat[[f_key, f_date_int] + cols].dropna(subset=[f_key, f_date_int]).copy()
    R.columns = ["k", "d"] + cols
    R["d"] = R["d"].astype("int64")
    R = R.sort_values("d").drop_duplicates(["k", "d"], keep="last").sort_values("d")
    L = L.sort_values("d")
    mg = pd.merge_asof(L, R, on="d", by="k", direction="backward", allow_exact_matches=False)
    mg = mg.set_index("ridx")
    for c in cols:
        out.loc[mg.index, c] = mg[c].values
    return out


def roll_feats(df, group, specs):
    df = df.sort_values([group, "dt_int"]).reset_index(drop=True)
    for new, base, w, mp in specs:
        df[new] = df.groupby(group, sort=False)[base].transform(
            lambda s, w=w, mp=mp: s.rolling(w, min_periods=mp).mean()
        )
    return df


def build_feature_table(f3):
    ft = f3[f3["sport"].isin(["NBA", "NHL"])].copy().reset_index(drop=True)
    ft["slate_int"] = date_int(ft["slate_date"].astype(str))
    ft["pid"] = pd.Series([None] * len(ft), dtype=object, index=ft.index)
    ft["nhl_pid"] = pd.Series([None] * len(ft), dtype=object, index=ft.index)
    coverage = {}

    # ---------- NBA player box_all ----------
    box = pd.read_parquet(BOX_ALL)
    box = box[~box["date_et"].astype(str).isin(BAD_DATES)].copy()
    for c in ["min", "pts", "reb", "ast", "fgm", "fga", "tpm", "tpa", "fta", "tov", "starter", "played", "dnp"]:
        box[c] = pd.to_numeric(box[c], errors="coerce")
    box["date_et"] = box["date_et"].astype(str)
    box["dt_int"] = date_int(box["date_et"])
    box["nk"] = norm_name(box["name"])
    name_pid = box.dropna(subset=["nk", "pid"]).drop_duplicates("nk").set_index("nk")["pid"]
    nba_mask = ft["sport"].eq("NBA")
    ft.loc[nba_mask, "pid"] = ft.loc[nba_mask, "player_n"].map(name_pid)
    bp = box[(box["played"] == 1) & (box["min"] > 0)].copy()
    bp = bp.sort_values(["pid", "dt_int"]).drop_duplicates(["pid", "dt_int"], keep="last")
    bp["fg_pct_g"] = np.where(bp["fga"] > 0, bp["fgm"] / bp["fga"], np.nan)
    bp["usage_g"] = np.where(bp["min"] > 0, (bp["fga"] + 0.44 * bp["fta"] + bp["tov"]) / bp["min"], np.nan)
    bp["tpa_rate_g"] = np.where(bp["min"] > 0, bp["tpa"] / bp["min"], np.nan)
    bp["starter_g"] = bp["starter"].astype(float)
    bp = roll_feats(bp, "pid", [
        ("nba_min_3", "min", 3, 2), ("nba_min_10", "min", 10, 3),
        ("nba_usage_5", "usage_g", 5, 2), ("nba_usage_15", "usage_g", 15, 3),
        ("nba_fg_pct_5", "fg_pct_g", 5, 2), ("nba_fg_pct_20", "fg_pct_g", 20, 3),
        ("nba_tpa_rate_5", "tpa_rate_g", 5, 2), ("nba_tpa_rate_15", "tpa_rate_g", 15, 3),
        ("nba_starter_rate_5", "starter_g", 5, 2),
    ])
    bp["nba_min_trend"] = bp["nba_min_3"] - bp["nba_min_10"]
    bp["nba_usage_trend"] = bp["nba_usage_5"] - bp["nba_usage_15"]
    bp["nba_fg_luck"] = bp["nba_fg_pct_5"] - bp["nba_fg_pct_20"]
    bp["nba_tpa_trend"] = bp["nba_tpa_rate_5"] - bp["nba_tpa_rate_15"]
    bp["last_game_int"] = bp["dt_int"]
    nba_player_cols = ["nba_min_trend", "nba_usage_trend", "nba_fg_luck", "nba_tpa_trend",
                       "nba_starter_rate_5", "last_game_int"]
    feat_bp = bp[["pid", "dt_int"] + nba_player_cols].copy()
    idx_nba = ft.index[ft["sport"].eq("NBA")]
    tgt = ft.loc[idx_nba, ["pid", "slate_int"]].copy()
    tgt.index = idx_nba
    merged = merge_asof_prior(tgt, "pid", "slate_int", feat_bp, "pid", "dt_int", nba_player_cols)
    for c in nba_player_cols:
        ft.loc[idx_nba, c] = merged[c].values
    last_dt = pd.to_datetime(ft.loc[idx_nba, "last_game_int"].astype("Int64").astype(str), format="%Y%m%d", errors="coerce")
    slate_dt = pd.to_datetime(ft.loc[idx_nba, "slate_date"].astype(str), errors="coerce")
    ft.loc[idx_nba, "nba_player_rest_days"] = (slate_dt - last_dt).dt.days.values
    coverage["nba_box_name_match"] = float(ft.loc[idx_nba, "pid"].notna().mean())
    coverage["nba_min_trend_nonnull"] = float(ft.loc[idx_nba, "nba_min_trend"].notna().mean())

    # ---------- NBA team / opponent features from box_all ----------
    tg = box.groupby(["gid", "dt_int", "team", "opp"], as_index=False)["pts"].sum()
    opp_pts = tg[["gid", "team", "pts"]].rename(columns={"team": "opp", "pts": "opp_pts"})
    tg = tg.merge(opp_pts, on=["gid", "opp"], how="left")
    tg = tg.dropna(subset=["team", "dt_int"]).drop_duplicates(["team", "dt_int"], keep="last")
    tg["team_margin_g"] = tg["pts"] - tg["opp_pts"]
    tg = roll_feats(tg, "team", [
        ("nba_team_pts_5", "pts", 5, 2), ("nba_team_allowed_5", "opp_pts", 5, 2),
        ("nba_team_margin_5", "team_margin_g", 5, 2),
    ])
    tg["last_team_game_int"] = tg["dt_int"]
    team_cols = ["nba_team_pts_5", "nba_team_allowed_5", "nba_team_margin_5", "last_team_game_int"]
    feat_tg = tg[["team", "dt_int"] + team_cols].copy()
    tgt_t = ft.loc[idx_nba, ["team", "slate_int"]].copy()
    tgt_t.index = idx_nba
    mt = merge_asof_prior(tgt_t, "team", "slate_int", feat_tg, "team", "dt_int", team_cols)
    for c in team_cols:
        ft.loc[idx_nba, c] = mt[c].values
    t_last = pd.to_datetime(ft.loc[idx_nba, "last_team_game_int"].astype("Int64").astype(str), format="%Y%m%d", errors="coerce")
    ft.loc[idx_nba, "nba_team_rest_days"] = (slate_dt - t_last).dt.days.values
    rest_a = ft.loc[idx_nba, "nba_team_rest_days"].to_numpy(float)
    ft.loc[idx_nba, "nba_team_b2b"] = np.where(np.isfinite(rest_a), (rest_a <= 1).astype(float), np.nan)
    # opponent mapping via game_id -> box opponent
    opp_map = tg[["gid", "team", "opp"]].dropna(subset=["gid", "team"]).drop_duplicates(["gid", "team"])
    ft["game_id_str"] = ft["game_id"].astype(str).str.replace(r"\.0$", "", regex=True)
    opp_map["gid"] = opp_map["gid"].astype(str)
    ft = ft.merge(opp_map.rename(columns={"gid": "game_id_str", "team": "_tm", "opp": "opp_team"}),
                  on=["game_id_str", "team"], how="left") if False else ft
    opp_lookup = opp_map.set_index(["gid", "team"])["opp"].to_dict()
    ft["opp_team"] = [opp_lookup.get((g, t), np.nan) for g, t in zip(ft["game_id_str"], ft["team"].astype(str))]
    coverage["nba_opp_team_match"] = float(ft.loc[idx_nba, "opp_team"].notna().mean())
    tgt_o = ft.loc[idx_nba, ["opp_team", "slate_int"]].copy()
    tgt_o.index = idx_nba
    opp_feat = feat_tg.rename(columns={"nba_team_allowed_5": "nba_opp_allowed_5", "team": "opp_team"}).copy()
    opp_feat = opp_feat[["opp_team", "dt_int", "nba_opp_allowed_5", "last_team_game_int"]].rename(
        columns={"last_team_game_int": "opp_last_int"})
    mo = merge_asof_prior(tgt_o, "opp_team", "slate_int", opp_feat, "opp_team", "dt_int",
                          ["nba_opp_allowed_5", "opp_last_int"])
    for c in ["nba_opp_allowed_5", "opp_last_int"]:
        ft.loc[idx_nba, c] = mo[c].values

    # ---------- NBA PBP features ----------
    pbp = pd.read_parquet(PBP_PLAYER).copy()
    ng = pd.read_parquet(NBA_GAMES)[["gid", "date"]].copy()
    ng["gid"] = ng["gid"].astype(str)
    ng["date"] = ng["date"].astype(str)
    ng = ng[~ng["date"].isin(BAD_DATES)].drop_duplicates("gid")
    pbp["gid"] = pbp["gid"].astype(str)
    pbp = pbp.merge(ng, on="gid", how="left").dropna(subset=["date"])
    pbp["dt_int"] = date_int(pbp["date"])
    for c in ["pbp_3pa", "pbp_3pm", "dist_sum", "dist_n", "assisted", "pullup", "corner"]:
        pbp[c] = pd.to_numeric(pbp[c], errors="coerce")
    pbp = pbp.sort_values(["pid", "dt_int"]).drop_duplicates(["pid", "dt_int"], keep="last")
    pbp["pbp_corner_share_g"] = np.where(pbp["pbp_3pa"] > 0, pbp["corner"] / pbp["pbp_3pa"], np.nan)
    pbp["pbp_pullup_share_g"] = np.where(pbp["pbp_3pa"] > 0, pbp["pullup"] / pbp["pbp_3pa"], np.nan)
    pbp["pbp_assist_share_g"] = np.where(pbp["pbp_3pm"] > 0, pbp["assisted"] / pbp["pbp_3pm"], np.nan)
    pbp["pbp_avg_dist_g"] = np.where(pbp["dist_n"] > 0, pbp["dist_sum"] / pbp["dist_n"], np.nan)
    pbp["pbp_3pa_g"] = pbp["pbp_3pa"]
    pbp = roll_feats(pbp, "pid", [
        ("nba_pbp_corner_share_5", "pbp_corner_share_g", 5, 2),
        ("nba_pbp_pullup_share_5", "pbp_pullup_share_g", 5, 2),
        ("nba_pbp_assist_share_5", "pbp_assist_share_g", 5, 2),
        ("nba_pbp_avg_dist_5", "pbp_avg_dist_g", 5, 2),
        ("nba_pbp_3pa_5", "pbp_3pa_g", 5, 2),
        ("nba_pbp_3pa_15", "pbp_3pa_g", 15, 3),
    ])
    pbp["nba_pbp_3pa_trend"] = pbp["nba_pbp_3pa_5"] - pbp["nba_pbp_3pa_15"]
    pbp_cols = ["nba_pbp_corner_share_5", "nba_pbp_pullup_share_5", "nba_pbp_assist_share_5",
                "nba_pbp_avg_dist_5", "nba_pbp_3pa_trend"]
    feat_pbp = pbp[["pid", "dt_int"] + pbp_cols].copy()
    mpb = merge_asof_prior(tgt, "pid", "slate_int", feat_pbp, "pid", "dt_int", pbp_cols)
    for c in pbp_cols:
        ft.loc[idx_nba, c] = mpb[c].values
    coverage["nba_pbp_corner_nonnull"] = float(ft.loc[idx_nba, "nba_pbp_corner_share_5"].notna().mean())

    # ---------- NHL player features ----------
    nh = pd.read_parquet(NHL_BOX).copy()
    nh = nh[~nh["date"].astype(str).isin(BAD_DATES)].copy()
    nh["date"] = nh["date"].astype(str)
    nh["dt_int"] = date_int(nh["date"])
    for c in ["minutes", "goals", "ast", "pts", "sog"]:
        nh[c] = pd.to_numeric(nh[c], errors="coerce")
    nh["surname"] = nh["player"].astype(str).str.split().str[-1].str.upper()
    nh["init"] = nh["player"].astype(str).str.split().str[0].str[0].str.upper()
    nh["jersey_s"] = nh["jersey"].astype(str).str.replace(r"\.0$", "", regex=True).str.zfill(2)
    nh["key_tsi"] = nh["team"].astype(str) + "|" + nh["init"] + "|" + nh["surname"]
    nh["key_sij"] = nh["init"] + "|" + nh["surname"] + "|" + nh["jersey_s"]
    map_tsi = nh.drop_duplicates("key_tsi").set_index("key_tsi")["pid"].to_dict()
    map_sij = nh.drop_duplicates("key_sij").set_index("key_sij")["pid"].to_dict()
    nh_teams = sorted(set(nh["team"].astype(str)))
    aliases = {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB", "WSH": "WAS"}
    nh_mask = ft["sport"].eq("NHL")
    idx_nhl = ft.index[nh_mask]
    matched_pid = []
    for tk, tm in zip(ft.loc[idx_nhl, "ticker"].astype(str), ft.loc[idx_nhl, "team"]):
        tk = str(tk)
        parts = tk.split("-")
        tok = parts[2] if len(parts) > 2 else ""
        m = re.match(r"^(.*?)(\d+)$", tok)
        namepart, jer = (m.group(1), m.group(2).zfill(2)) if m else (tok, "")
        team = ("" if (tm is None or pd.isna(tm) or str(tm) in ("nan", "None", "")) else str(tm))
        for t in ([team] if team else []) + nh_teams:
            t = str(t)
            al = str(aliases.get(t, t))
            if namepart.startswith(al):
                if not team:
                    team = t
                namepart = namepart[len(al):]
                break
        init = namepart[0] if namepart else ""
        sur = namepart[1:] if len(namepart) > 1 else namepart
        pid = map_tsi.get(f"{team}|{init}|{sur}")
        if pid is None:
            pid = map_sij.get(f"{init}|{sur}|{jer}")
        matched_pid.append(pid)
    ft.loc[idx_nhl, "nhl_pid"] = matched_pid
    coverage["nhl_name_match"] = float(ft.loc[idx_nhl, "nhl_pid"].notna().mean())
    nhlp = nh.sort_values(["pid", "dt_int"]).drop_duplicates(["pid", "dt_int"], keep="last").copy()
    nhlp["finish_luck_g"] = nhlp["goals"] - 0.10 * nhlp["sog"]
    nhlp["pts_g"] = nhlp["pts"]
    nhlp["sog_g"] = nhlp["sog"]
    nhlp["goals_g"] = nhlp["goals"]
    nhlp["min_g"] = nhlp["minutes"]
    nhlp = roll_feats(nhlp, "pid", [
        ("nhl_sog_5", "sog_g", 5, 2), ("nhl_sog_15", "sog_g", 15, 3),
        ("nhl_pts_5", "pts_g", 5, 2), ("nhl_pts_15", "pts_g", 15, 3),
        ("nhl_goals_5", "goals_g", 5, 2),
        ("nhl_min_5", "min_g", 5, 2), ("nhl_min_15", "min_g", 15, 3),
        ("nhl_finish_luck_5", "finish_luck_g", 5, 2),
    ])
    nhlp["nhl_sog_trend"] = nhlp["nhl_sog_5"] - nhlp["nhl_sog_15"]
    nhlp["nhl_pts_trend"] = nhlp["nhl_pts_5"] - nhlp["nhl_pts_15"]
    nhlp["nhl_min_trend"] = nhlp["nhl_min_5"] - nhlp["nhl_min_15"]
    nhlp["last_nhl_game_int"] = nhlp["dt_int"]
    nhl_cols = ["nhl_sog_5", "nhl_sog_trend", "nhl_pts_5", "nhl_pts_trend",
                "nhl_goals_5", "nhl_finish_luck_5", "nhl_min_trend", "last_nhl_game_int"]
    feat_nh = nhlp[["pid", "dt_int"] + nhl_cols].copy()
    tgt_nh = pd.DataFrame({"nhl_pid": ft.loc[idx_nhl, "nhl_pid"].values, "slate_int": ft.loc[idx_nhl, "slate_int"].values},
                          index=idx_nhl)
    mnh = merge_asof_prior(tgt_nh, "nhl_pid", "slate_int", feat_nh, "pid", "dt_int", nhl_cols)
    for c in nhl_cols:
        ft.loc[idx_nhl, c] = mnh[c].values
    n_last = pd.to_datetime(ft.loc[idx_nhl, "last_nhl_game_int"].astype("Int64").astype(str), format="%Y%m%d", errors="coerce")
    n_slate = pd.to_datetime(ft.loc[idx_nhl, "slate_date"].astype(str), errors="coerce")
    ft.loc[idx_nhl, "nhl_rest_days"] = (n_slate - n_last).dt.days.values
    coverage["nhl_sog_trend_nonnull"] = float(ft.loc[idx_nhl, "nhl_sog_trend"].notna().mean())

    # ---------- NHL team rest / points ----------
    ngm = pd.read_parquet(NHL_GAMES).copy()
    ngm = ngm[ngm["date"].astype(str) <= CUTOFF].copy()
    ngm = ngm[~ngm["date"].astype(str).isin(BAD_DATES)].copy()
    ngm["date"] = ngm["date"].astype(str)
    ngm["dt_int"] = date_int(ngm["date"])
    for c in ["away_score", "home_score"]:
        ngm[c] = pd.to_numeric(ngm[c], errors="coerce")
    home = pd.DataFrame({"team": ngm["home"], "dt_int": ngm["dt_int"], "gf": ngm["home_score"], "ga": ngm["away_score"]})
    away = pd.DataFrame({"team": ngm["away"], "dt_int": ngm["dt_int"], "gf": ngm["away_score"], "ga": ngm["home_score"]})
    tng = pd.concat([home, away], ignore_index=True).dropna(subset=["team", "dt_int"])
    tng = tng.sort_values(["team", "dt_int"]).drop_duplicates(["team", "dt_int"], keep="last")
    tng["margin"] = tng["gf"] - tng["ga"]
    tng = roll_feats(tng, "team", [("nhl_team_gf_5", "gf", 5, 2), ("nhl_team_ga_5", "ga", 5, 2),
                                     ("nhl_team_margin_5", "margin", 5, 2)])
    tng["last_nhl_team_int"] = tng["dt_int"]
    tng_cols = ["nhl_team_gf_5", "nhl_team_ga_5", "nhl_team_margin_5", "last_nhl_team_int"]
    feat_tng = tng[["team", "dt_int"] + tng_cols].copy()
    tgt_nt = ft.loc[idx_nhl, ["team", "slate_int"]].copy()
    tgt_nt.index = idx_nhl
    mnt = merge_asof_prior(tgt_nt, "team", "slate_int", feat_tng, "team", "dt_int", tng_cols)
    for c in tng_cols:
        ft.loc[idx_nhl, c] = mnt[c].values
    nt_last = pd.to_datetime(ft.loc[idx_nhl, "last_nhl_team_int"].astype("Int64").astype(str), format="%Y%m%d", errors="coerce")
    ft.loc[idx_nhl, "nhl_team_rest_days"] = (n_slate - nt_last).dt.days.values
    rest_n = ft.loc[idx_nhl, "nhl_team_rest_days"].to_numpy(float)
    ft.loc[idx_nhl, "nhl_team_b2b"] = np.where(np.isfinite(rest_n), (rest_n <= 1).astype(float), np.nan)
    return ft, coverage


def logloss(y, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def paired_cluster_boot(sub, d, col, B=1000, seed=0):
    codes, uniq = pd.factorize(sub[col].astype(str).to_numpy())
    C = len(uniq)
    if C < 2:
        return None
    d = np.asarray(d, dtype=float)
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = []
    rem = B
    while rem > 0:
        b = min(200, rem)
        idx = rng.integers(0, C, size=(b, C))
        denom = cnts[idx].sum(axis=1)
        val = sums[idx].sum(axis=1) / denom
        draws.append(val)
        rem -= b
    v = np.concatenate(draws)
    v = v[np.isfinite(v)]
    if len(v) < 2:
        return None
    lo, hi = np.percentile(v, [2.5, 97.5])
    p_lo = (np.sum(v <= 0.0) + 1.0) / (len(v) + 1.0)
    p_hi = (np.sum(v >= 0.0) + 1.0) / (len(v) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return {"ci": [float(lo), float(hi)], "p_two": p_two, "p_ge0": float(p_hi), "p_le0": float(p_lo),
            "n_clusters": int(C)}


def fit_predict_wf(rows, feat_names, C_reg=1.0):
    rows = rows[rows["date_str"] <= CUTOFF].copy()
    test_dates = sorted(rows.loc[rows["date_str"] >= TEST_START, "date_str"].unique())
    preds = []
    if len(test_dates) == 0:
        return pd.DataFrame()
    for d in test_dates:
        tr = rows[rows["date_str"] < d]
        te = rows[rows["date_str"] == d]
        if len(tr) < 100 or len(te) == 0:
            continue
        tr_mid = np.clip(tr["mid"].to_numpy(float), 0.005, 0.995)
        te_mid = np.clip(te["mid"].to_numpy(float), 0.005, 0.995)
        ltr = np.log(tr_mid / (1.0 - tr_mid))[:, None]
        lte = np.log(te_mid / (1.0 - te_mid))[:, None]
        cols_tr = [ltr]
        cols_te = [lte]
        for f in feat_names:
            a = pd.to_numeric(tr[f], errors="coerce").to_numpy(float)
            b = pd.to_numeric(te[f], errors="coerce").to_numpy(float)
            med = np.nanmedian(a) if np.isfinite(a).any() else 0.0
            a = np.where(np.isfinite(a), a, med)
            b = np.where(np.isfinite(b), b, med)
            mu = float(np.nanmean(a)) if np.isfinite(a).any() else 0.0
            sd = float(np.nanstd(a)) if np.isfinite(a).any() else 0.0
            if sd <= 1e-12 or not np.isfinite(sd):
                ztr = np.zeros((len(a), 1))
                zte = np.zeros((len(b), 1))
            else:
                ztr = ((a - mu) / sd)[:, None]
                zte = ((b - mu) / sd)[:, None]
            cols_tr.append(ztr)
            cols_te.append(zte)
        Xtr = np.hstack(cols_tr)
        Xte = np.hstack(cols_te)
        ytr = tr["hit"].to_numpy(int)
        try:
            m = LogisticRegression(C=C_reg, max_iter=1000, solver="lbfgs")
            m.fit(Xtr, ytr)
            pf = m.predict_proba(Xte)[:, 1]
        except Exception:
            pf = te_mid
        try:
            mm = LogisticRegression(C=C_reg, max_iter=1000, solver="lbfgs")
            mm.fit(ltr, ytr)
            pmr = mm.predict_proba(lte)[:, 1]
        except Exception:
            pmr = te_mid
        te = te.copy()
        te["p_f"] = pf
        te["p_mid_recal"] = pmr
        te["fold"] = d
        preds.append(te)
    if not preds:
        return pd.DataFrame()
    return pd.concat(preds, ignore_index=True)


def evaluate_feature_cell(rows, feat_names, sport, scope, label, B=1000, seed=0, ref_ask_mu=None, ref_bid_mu=None):
    rows = rows[rows["date_str"] <= CUTOFF].reset_index(drop=True)
    oof = fit_predict_wf(rows, feat_names)
    if len(oof) == 0:
        return None
    oof["game_cluster"] = oof["gid"].astype(str)
    y = oof["hit"].to_numpy(float)
    p_f = oof["p_f"].to_numpy(float)
    p_mid = np.clip(oof["mid"].to_numpy(float), 1e-4, 1 - 1e-4)
    p_close = np.clip(oof["mid_close"].to_numpy(float), 1e-4, 1 - 1e-4)
    p_served = pd.to_numeric(oof["model_p"], errors="coerce").to_numpy(float)
    out = {"label": label, "sport": sport, "scope": scope, "features": list(feat_names),
           "n_oos": int(len(oof)), "n_games": int(oof["gid"].nunique()),
           "n_dates": int(oof["date_str"].nunique()), "n_tickers": int(oof["ticker"].nunique()),
           "oos_dates": sorted(oof["date_str"].unique().tolist())}
    out["brier_model"] = float(np.mean((p_f - y) ** 2))
    out["brier_mid"] = float(np.mean((p_mid - y) ** 2))
    out["brier_close"] = float(np.mean((p_close - y) ** 2))
    out["brier_mid_recal"] = float(np.mean((oof["p_mid_recal"].to_numpy(float) - y) ** 2))
    msk = np.isfinite(p_served)
    out["brier_served"] = float(np.mean((p_served[msk] - y[msk]) ** 2)) if msk.any() else None
    out["logloss_model"] = logloss(y, p_f)
    out["logloss_mid"] = logloss(y, p_mid)
    out["logloss_close"] = logloss(y, p_close)
    out["logloss_mid_recal"] = logloss(y, oof["p_mid_recal"].to_numpy(float))
    out["logloss_served"] = logloss(y[msk], p_served[msk]) if msk.any() else None
    out["delta_brier_vs_mid"] = out["brier_model"] - out["brier_mid"]
    out["delta_brier_vs_close"] = out["brier_model"] - out["brier_close"]
    out["delta_logloss_vs_mid"] = out["logloss_model"] - out["logloss_mid"]
    out["delta_logloss_vs_close"] = out["logloss_model"] - out["logloss_close"]
    out["beats_mid"] = bool(out["brier_model"] < out["brier_mid"] and out["logloss_model"] < out["logloss_mid"])
    out["beats_close"] = bool(out["brier_model"] < out["brier_close"] and out["logloss_model"] < out["logloss_close"])
    out["beats_both"] = bool(out["beats_mid"] and out["beats_close"])
    d_brier = (p_f - y) ** 2 - (p_mid - y) ** 2
    out["brier_diff_gid"] = paired_cluster_boot(oof, d_brier, "game_cluster", B=B, seed=seed)
    out["brier_diff_date"] = paired_cluster_boot(oof, d_brier, "date_str", B=B, seed=seed + 7)
    d_ll = (-(y * np.log(np.clip(p_f, 1e-4, 1 - 1e-4)) + (1 - y) * np.log(np.clip(1 - p_f, 1e-4, 1 - 1e-4)))) - \
           (-(y * np.log(p_mid) + (1 - y) * np.log(1 - p_mid)))
    out["logloss_diff_gid"] = paired_cluster_boot(oof, d_ll, "game_cluster", B=B, seed=seed + 13)
    # taker at real ask when model p > ask + taker fee
    ask = oof["ask"].to_numpy(float)
    fee_t = kalshi_fee_ceil(ask, 0.07)
    bet = p_f > ask + fee_t + 1e-12
    tk = eval_cell(oof, ask, bet, 0.07, B=B, seed=seed + 21, ref_price_mu=ref_ask_mu,
                   price_for_mu=ask, label=label + "|taker_ask")
    out["taker_ask"] = {k: tk.get(k) for k in ["n", "n_fill", "fill_rate", "y_fill", "y_all", "AS_pp",
                                                    "roi_fill", "roi_posted", "pnl_cents_per_posted",
                                                    "placebo_roi_fill", "placebo_z", "placebo_p_two",
                                                    "ci_gid", "ci_date"]} if tk else None
    # passive maker bid on 85-95 scope (selected where model p > bid + maker fee)
    if scope == "85-95":
        bid = oof["bid"].to_numpy(float)
        rate_series = oof["rate_series"].to_numpy(float)
        fee_m = kalshi_fee_ceil(bid, rate_series)
        sel = p_f > bid + fee_m + 1e-12
        sub_m = oof.loc[sel].reset_index(drop=True)
        if len(sub_m) > 0:
            fill_m = sub_m["fill_bid"].astype(bool).to_numpy() if "fill_bid" in sub_m else (
                sub_m["fut_min_ask"].to_numpy(float) <= sub_m["bid"].to_numpy(float) + 1e-9)
            mk = eval_cell(sub_m, sub_m["bid"].to_numpy(float), fill_m, sub_m["rate_series"].to_numpy(float),
                           B=B, seed=seed + 31, ref_price_mu=ref_bid_mu,
                           price_for_mu=sub_m["bid"].to_numpy(float), label=label + "|maker_bid_band")
            out["maker_bid_band"] = {k: mk.get(k) for k in ["n", "n_fill", "fill_rate", "y_fill", "y_all",
                                                                  "AS_pp", "roi_fill", "roi_posted",
                                                                  "roi_fill_haircut", "roi_posted_haircut",
                                                                  "placebo_roi_fill", "placebo_p_two", "ci_gid", "ci_date"]} if mk else None
        else:
            out["maker_bid_band"] = None
    return out


def run_feature_discovery(pe, ft, B=1000):
    nba_feats = ["nba_min_trend", "nba_usage_trend", "nba_fg_luck", "nba_tpa_trend",
                 "nba_pbp_corner_share_5", "nba_pbp_avg_dist_5", "nba_opp_allowed_5", "nba_team_b2b"]
    nhl_feats = ["nhl_sog_trend", "nhl_pts_trend", "nhl_finish_luck_5", "nhl_min_trend", "nhl_team_b2b"]
    all_feats = nba_feats + nhl_feats
    fmap = ft[["ticker", "side"] + all_feats].drop_duplicates(["ticker", "side"]).copy()
    rows = pe[pe["market_type"].astype(str).str.startswith("prop") & pe["sport"].isin(["NBA", "NHL"])].copy()
    rows = rows.merge(fmap, on=["ticker", "side"], how="left")
    rows["date_str"] = rows["date_str"].astype(str)
    ref_ask_mu = prime_price_mu(rows["ask"].to_numpy(float), rows["hit"].to_numpy(float))
    ref_bid_mu = prime_price_mu(rows["bid"].to_numpy(float), rows["hit"].to_numpy(float))
    cells = []
    seed = 12000
    specs = []
    for f in nba_feats:
        specs.append(("NBA", f, [f], f"feature|NBA|{f}"))
    for f in nhl_feats:
        specs.append(("NHL", f, [f], f"feature|NHL|{f}"))
    specs.append(("NBA", "COMBO", nba_feats, "feature|NBA|COMBO_all_nba"))
    specs.append(("NHL", "COMBO", nhl_feats, "feature|NHL|COMBO_all_nhl"))
    for sport, fname, flist, lbl in specs:
        base = rows[rows["sport"] == sport]
        for scope in ("all", "85-95"):
            sub = base if scope == "all" else base[(base["ask"] >= 0.85) & (base["ask"] < 0.95)]
            if len(sub) == 0:
                continue
            c = evaluate_feature_cell(sub, flist, sport, scope, f"{lbl}|scope={scope}", B=B, seed=seed,
                                      ref_ask_mu=ref_ask_mu, ref_bid_mu=ref_bid_mu)
            if c is None:
                continue
            c["feature"] = fname
            c["feature_coverage"] = float(np.mean([pd.to_numeric(sub[f], errors="coerce").notna().mean() for f in flist]))
            cells.append(c)
            seed += 101
    # multiplicities across all feature cells (primary calibration Brier vs mid, gid-cluster)
    p_b = [c["brier_diff_gid"]["p_two"] if c.get("brier_diff_gid") else np.nan for c in cells]
    p_bd = [c["brier_diff_date"]["p_two"] if c.get("brier_diff_date") else np.nan for c in cells]
    p_roi = []
    for c in cells:
        t = c.get("taker_ask") or {}
        ci = t.get("ci_gid") or {}
        p = ci.get("metrics", {}).get("roi_fill", {}).get("p_two") if ci else np.nan
        p_roi.append(p if p is not None else np.nan)
    q_b, h_b = bh_adjust(p_b), holm_adjust(p_b)
    q_bd, h_bd = bh_adjust(p_bd), holm_adjust(p_bd)
    q_r, h_r = bh_adjust(p_roi), holm_adjust(p_roi)
    for i, c in enumerate(cells):
        c["bh_q_brier_gid"] = None if not np.isfinite(q_b[i]) else float(q_b[i])
        c["holm_q_brier_gid"] = None if not np.isfinite(h_b[i]) else float(h_b[i])
        c["bh_q_brier_date"] = None if not np.isfinite(q_bd[i]) else float(q_bd[i])
        c["holm_q_brier_date"] = None if not np.isfinite(h_bd[i]) else float(h_bd[i])
        c["bh_q_taker_roi_gid"] = None if not np.isfinite(q_r[i]) else float(q_r[i])
        c["holm_q_taker_roi_gid"] = None if not np.isfinite(h_r[i]) else float(h_r[i])
    return {"cells": cells, "n_features": int(len(nba_feats) + len(nhl_feats)),
            "feature_definitions": {
                "nba_min_trend": "box_all trailing 3-game minutes - trailing 10-game minutes (coach/rotation)",
                "nba_usage_trend": "box_all trailing 5-game (fga+0.44*fta+tov)/min - trailing 15-game (opportunity quality)",
                "nba_fg_luck": "box_all trailing 5-game FG% - trailing 20-game FG% (hidden luck)",
                "nba_tpa_trend": "box_all trailing 5-game 3PA/min - trailing 15-game 3PA/min (scheme/shot-diet)",
                "nba_pbp_corner_share_5": "PBP trailing 5-game corner 3PA share (scheme/shot-diet geometry)",
                "nba_pbp_avg_dist_5": "PBP trailing 5-game mean shot distance (scheme/shot-diet geometry)",
                "nba_opp_allowed_5": "box_all opponent trailing 5-game points allowed (matchup)",
                "nba_team_b2b": "box_all team back-to-back from prior game date (schedule/fatigue)",
                "nhl_sog_trend": "nhl_box trailing 5-game SOG - trailing 15-game SOG (opportunity quality)",
                "nhl_pts_trend": "nhl_box trailing 5-game points - trailing 15-game points (opportunity quality)",
                "nhl_finish_luck_5": "nhl_box trailing 5-game (goals - 0.10*SOG) (hidden luck)",
                "nhl_min_trend": "nhl_box trailing 5-game minutes - trailing 15-game minutes (rotation)",
                "nhl_team_b2b": "nhl_games team back-to-back (schedule/fatigue)",
                "COMBO_all_nba": "all 8 NBA candidate variables",
                "COMBO_all_nhl": "all 5 NHL candidate variables"},
            "argument": {"rows_merged": int(len(rows)),
                         "rows_by_sport": {k: int(v) for k, v in rows["sport"].value_counts().items()},
                         "feature_join_coverage": {f: float(pd.to_numeric(rows[f], errors="coerce").notna().mean()) for f in all_feats},
                         "feature_join_coverage_by_sport": {
                             f: float(pd.to_numeric(rows.loc[rows["sport"] == ("NBA" if f.startswith("nba_") else "NHL"), f], errors="coerce").notna().mean())
                             for f in all_feats}}}


def date_breakdown(sub, L, fill, rate, tag):
    tmp = sub[["date_str", "game_cluster", "ticker", "ask", "hit"]].copy()
    tmp["L"] = np.asarray(L, float)
    tmp["fill"] = np.asarray(fill, bool)
    tmp["rate"] = np.asarray(rate, float)
    rows = []
    for d, g in tmp.groupby("date_str"):
        c = eval_cell(g.reset_index(drop=True), g["L"].to_numpy(float), g["fill"].to_numpy(bool),
                      g["rate"].to_numpy(float), B=0, label=f"{tag}|{d}")
        if c is None:
            continue
        rows.append({"date": str(d), "n": c["n"], "n_fill": c["n_fill"],
                     "fill_rate": c["fill_rate"], "y_all": c["y_all"], "y_fill": c["y_fill"],
                     "AS_pp": c["AS_pp"], "roi_fill": c["roi_fill"], "roi_posted": c["roi_posted"]})
    return rows


def find_cell(cells, **conds):
    for c in cells:
        ok = True
        for k, v in conds.items():
            if c.get(k) != v:
                ok = False
                break
        if ok:
            return c
    return None


def pct(x, nd=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    return f"{100.0 * x:.{nd}f}%"


def f4(x, nd=4):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    return f"{x:.{nd}f}"


def ci_str(c, metric="roi_fill", tag="date"):
    if not c:
        return "-"
    bt = c.get(f"ci_{tag}")
    if not bt:
        return "-"
    ci = bt.get("metrics", {}).get(metric, {}).get("ci")
    if not ci or ci[0] is None:
        return "-"
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def build_report(R):
    L = []
    A = L.append
    V = R["verdict"]
    A(f"# FBQ-842 — W5-D27 vs XRES-043: maker contradictions reconciled on identical rows\n")
    A(f"**Generated (UTC):** {R['generated_utc']}  ")
    A(f"**Mode:** research only; read-only derived inputs; no SQLite opened/written; no bets/APIs/secrets/live wiring; no git commit/push.  ")
    A(f"**Verdict:** **{V['verdict']}** (EDGE={V['edge']}, DEPLOYABLE_FIX={V['deployable_fix']}); confidence: {V['confidence']}.\n")
    A("## 0. Bottom line (strongest counterargument first)")
    A(f"- **Strongest counterargument:** {V['strongest_counterargument']}")
    A(f"- **Reconciliation:** {V['reconciliation_summary']}")
    A(f"- **Key numbers:** {V['key_numbers']}")
    A(f"- **Proxy label:** {R['proxy_label']}")
    A("")
    inv = R["inventory"]
    A("## 1. Data verification, fixed split and F3 coverage")
    A("- Fixed split: Dec-2026 train ET dates 2026-12-03..2026-12-12; OOS test 2026-12-13..2026-12-26 expanding by ET date; zero game overlap; Nov 28-29 excluded; prior-season/box history is used only with dates strictly before each target (never Nov 28-29 2026).")
    A("- Guardrail 1: real Kalshi two-sided quotes only; `translated_main_fair` rows used = 0. Exact maker fee ceil(rate*p*(1-p)*100)/100; taker ceil(0.07*p*(1-p)*100)/100.")
    A("- Guardrail 2: ET `slate_date` computed from UTC via America/New_York; no UTC `[:10]` slicing.")
    A(f"- F3 quote_time_log + results.jsonl coverage: rows={inv['f3_quote_time_log_coverage']['rows']:,}, ticker-sides={inv['f3_quote_time_log_coverage']['ticker_sides']:,}, tickers={inv['f3_quote_time_log_coverage']['tickers']:,}, ET dates={inv['f3_quote_time_log_coverage']['n_dates']} ({inv['f3_quote_time_log_coverage']['date_min']}..{inv['f3_quote_time_log_coverage']['date_max']}); gate(15+ dates, 23k+ legs)={inv['f3_quote_time_log_coverage']['coverage_gate_15_dates_23k_legs']}.")
    A(f"- `shadow_quotes.db` bytes={inv['shadow_quotes_db_bytes']}; shadow_sim has 9,989 rows / 10 ET dates / 435 games (85-95c band: 1,730 rows / 286 games) < 15-date formal gate => **all shadow_sim / simulator results are PROXY ONLY**.")
    A("\n| Input | Verified rows | Expected | Match |")
    A("|---|---:|---:|---|")
    for k, v in inv["parquet_inputs"].items():
        if "expected_rows" in v:
            A(f"| {k} | {v['rows']:,} | {v['expected_rows']:,} | {v['match']} |")
    A("\nOther verified inputs: " + ", ".join(f"{k}={v['rows']:,}" for k, v in inv["parquet_inputs"].items() if k in ("shadow_sim", "w5_f3_panel", "panel_entries", "box_all", "pbp_player_games")))
    A(f"- results.jsonl rows={inv['results_jsonl_rows']:,}; series fee map entries={inv['fees_series_count']} (series-verified maker rates: quadratic props = 0, NCAAB game/spread/total = 0.0175).")
    A("")
    # shadow reconciliation
    S = R["shadow"]
    A("## 2. Reconciliation on identical shadow_sim rows (9,989 rows, 10 ET dates)")
    A("Definitions tested: band (L=bid by default; ask-band sensitivity) x side x fee (0, 0.0175, series-verified) x fill rule (fill_at_L, fill_at_L_plus_1c uncapped, passive_1c capped, queue_haircut_50 deterministic 50% thinning). ROI per fill = sum(hit-price-fee)/sum(price+fee) on fills; ROI per posted order = sum(fill*(hit-price-fee))/sum(price+fee over all posted). AS = E[hit|fill]-E[hit]. CIs are 95% percentile cluster bootstraps (B=1000) by ET date and by game. Placebo = price-matched expectation at the same price-cent strata (z/p).")
    A("\n### 2a. Exact headline reproductions")
    A("| Definition | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill | ROI/posted | buy-all ROI | date CI ROI/fill | gid CI ROI/fill |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for nm, key in [("W5-D27 +4.1% (L=bid 85-95, join bid, fee .0175)", "w5"),
                    ("Same cell, series-verified fee", "w5_series"),
                    ("Same cell, queue haircut 50% (series fee)", "w5_q50"),
                    ("Same cell, passive bid+1c capped (series fee)", "w5_p1c"),
                    ("Same cell, shadow fill_at_L_plus_1c uncapped (series fee)", "w5_u1c"),
                    ("XRES-043 guardrail (all rows, join bid, fee .0175)", "xres"),
                    ("XRES-043 guardrail (all rows, passive bid+1c, fee .0175)", "xres_p1c")]:
        c = S[key]
        if not c:
            continue
        A(f"| {nm} | {c['n']:,} | {c['n_fill']:,} | {pct(c['fill_rate'])} | {f4(c['y_all'])} | {f4(c['y_fill'])} | {c['AS_pp']:.2f} | {pct(c['roi_fill'])} | {pct(c['roi_posted'])} | {pct(c['buy_all_roi'])} | {ci_str(c,'roi_fill','date')} | {ci_str(c,'roi_fill','gid')} |")
    A("\nNotes: W5-D27's reported 85-95c counts (992/738/1,730) match **bid/L bands**, not the ask bands (876/926/1,802) despite the W5 report text; both are shown. W5's `roi_uncond_ceil`=buy-all-at-L (+0.67%) is NOT per posted order; the economically relevant per-posted-order ROI is +0.38% at fee .0175 (+0.47% series). Queue-haircut 50% halves fill rate and per-posted ROI; per-fill ROI is unchanged in expectation. `fill_at_L_plus_1c` in shadow_sim is uncapped L+1c (56.0% fill in band) and is not a passive order; the W5/XRES 'bid+1c' is the capped passive rule.")
    A("\n### 2b. Band diagnostic (L bands, join bid, side=all; series-verified vs fee 0.0175)")
    A("| Band (L) | fee | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill | ROI/posted | date CI ROI/fill | placebo p | BH q | Holm q |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for b in ["lt50", "50-70", "70-80", "80-85", "85-90", "90-95", "85-95", "95+", "ask_85-95"]:
        for fm in ["series", "fee0.0175"]:
            c = find_cell(S["grid"], scope=b, side="all", fee_mode=fm, fill_rule="fill_at_L")
            if not c:
                continue
            A(f"| {b} | {fm} | {c['n']:,} | {c['n_fill']:,} | {pct(c['fill_rate'])} | {f4(c['y_all'])} | {f4(c['y_fill'])} | {c['AS_pp']:.2f} | {pct(c['roi_fill'])} | {pct(c['roi_posted'])} | {ci_str(c,'roi_fill','date')} | {f4(c.get('placebo_p_two'),3)} | {f4(c.get('bh_q_roi_fill_date'),3)} | {f4(c.get('holm_q_roi_fill_date'),3)} |")
    A("\n### 2c. Side and fill-rule sensitivity inside 85-95c (series fee, L band)")
    A("| side | fill rule | n | fills | fill% | y_fill | AS pp | ROI/fill | ROI/posted | date CI ROI/fill | gid CI ROI/fill |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for sd in ["all", "yes", "no"]:
        for fr in ["fill_at_L", "passive_1c_capped", "fill_at_L_plus_1c", "queue_haircut_50"]:
            c = find_cell(S["grid"], scope="85-95", side=sd, fee_mode="series", fill_rule=fr)
            if not c:
                continue
            A(f"| {sd} | {fr} | {c['n']:,} | {c['n_fill']:,} | {pct(c['fill_rate'])} | {f4(c['y_fill'])} | {c['AS_pp']:.2f} | {pct(c['roi_fill'])} | {pct(c['roi_posted'])} | {ci_str(c,'roi_fill','date')} | {ci_str(c,'roi_fill','gid')} |")
    A(f"\nShadow grid multiplicity: {len(S['grid'])} cells; BH q<=0.05 = {S['n_bh_sig']}, Holm <=0.05 = {S['n_holm_sig']}; positive ROI/fill cells (date p<=0.05) = {S['n_roi_positive_sig']}.")
    A("\n### 2d. Per-ET-date breakdown for 85-95c L band, join bid")
    A("| ET date | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill (.0175) | ROI/posted (.0175) | ROI/fill (series) | ROI/posted (series) |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for row in S["per_date"]:
        A(f"| {row['date']} | {row['n']} | {row['n_fill']} | {pct(row['fill_rate'])} | {f4(row['y_all'])} | {f4(row['y_fill'])} | {row['AS_pp']:.2f} | {pct(row['roi_fill_0175'])} | {pct(row['roi_posted_0175'])} | {pct(row['roi_fill_series'])} | {pct(row['roi_posted_series'])} |")
    A("")
    # F3 panel
    F = R["f3_panel"]
    f3_core_rows = [r for r in F["headline_rows"] if r["scope"] == "85-95_askband" and r["split"] == "full" and r["fee_mode"] == "series" and r["fill_rule"] == "fill_bid" and r.get("cell")]
    f3_n = f3_core_rows[0]["cell"]["n"] if f3_core_rows else 0
    A(f"## 3. W5-D27 19-date F3 panel ({f3_n:,} rows 85-95c ask band, spread rounded <=5c, real Kalshi quotes)")
    A("This panel is built from `kalshi_pregame_snapshots.parquet` with ET dates 2026-12-03..2026-12-26 (19 dates) and series-verified fees. Spread is rounded to 4 decimals before the <=0.05 filter, so exact-5c rows with float noise (0.05000000000000004) are included: 28,542 rows; a strict float `spread<=0.05` drops 652 exact-5c rows and gives 27,890 rows. It has horizons 30/60/120 only: the near-tip 0-22.5m horizon is absent because the final pregame snapshot has no later snapshot before tip (`future_min_ask` null). That is the structural reason the shadow near-tip 15-22m proxy cannot be replicated on quote_time_log at 15+ dates.")
    A("\n| Scope | split | fee | fill rule | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill | ROI/posted | date CI ROI/fill | gid CI ROI/fill | placebo p | BH q | Holm q |")
    A("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for row in F["headline_rows"]:
        c = row["cell"]
        if not c:
            continue
        A(f"| {row['scope']} | {row['split']} | {row['fee_mode']} | {row['fill_rule']} | {c['n']:,} | {c['n_fill']:,} | {pct(c['fill_rate'])} | {f4(c['y_all'])} | {f4(c['y_fill'])} | {c['AS_pp']:.2f} | {pct(c['roi_fill'])} | {pct(c['roi_posted'])} | {ci_str(c,'roi_fill','date')} | {ci_str(c,'roi_fill','gid')} | {f4(c.get('placebo_p_two'),3)} | {f4(c.get('bh_q_roi_fill_date'),3)} | {f4(c.get('holm_q_roi_fill_date'),3)} |")
    A(f"\nF3-panel grid multiplicity: {len(F['grid'])} cells; BH q<=0.05 = {F['n_bh_sig']}, Holm <=0.05 = {F['n_holm_sig']}. Horizon detail (85-95c, join bid, series fee): " + "; ".join(f"h{h['horizon']}: n={h['n']}, fill={pct(h['fill_rate'])}, AS={h['AS_pp']:.2f}pp, ROI/fill={pct(h['roi_fill'])}" for h in F["horizon_rows"]))
    A("")
    # XRES panel
    X = R["xres_panel"]
    A("## 4. XRES-043 18-date quote panel (panel_entries, 159,398 entries) reconciliation")
    A("Model-positive = served model_p > real Kalshi ask. Reproduction and band cells on identical entries:")
    A("\n| Scope | side | fee | fill rule | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill | ROI/posted | date CI ROI/fill | gid CI ROI/fill | placebo p |")
    A("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for row in X["headline_rows"]:
        c = row["cell"]
        if not c:
            continue
        A(f"| {row['scope']} | {row['side']} | {row['fee_mode']} | {row['fill_rule']} | {c['n']:,} | {c['n_fill']:,} | {pct(c['fill_rate'])} | {f4(c['y_all'])} | {f4(c['y_fill'])} | {c['AS_pp']:.2f} | {pct(c['roi_fill'])} | {pct(c['roi_posted'])} | {ci_str(c,'roi_fill','date')} | {ci_str(c,'roi_fill','gid')} | {f4(c.get('placebo_p_two'),3)} |")
    A(f"\nXRES-panel grid multiplicity: {len(X['grid'])} cells; BH q<=0.05 = {X['n_bh_sig']}, Holm <=0.05 = {X['n_holm_sig']}.")
    A("")
    # simulator
    G = R["simulator_guardrail"]
    A("## 5. Mandated FBQ-400 maker_fill_simulator guardrail (PROXY ONLY)")
    A(f"Module: `{G['module_path']}`; shadow rows={G['shadow_rows']}, dates={G['shadow_dates']}, coverage_gate_15_dates={G['coverage_gate_15_dates']}. All results are proxy-only because shadow_quotes.db is {R['inventory']['shadow_quotes_db_bytes']} bytes and the shadow panel has 10 ET dates (<15). CoS-064 adverse-selection haircut applied in the report cells: {G['cos064_haircut_applied_in_report']}.")
    A("\n| Cell | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill | ROI/uncond |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in G["cells"]:
        p = c.get("point") or {}
        A(f"| {c['name']} | {p.get('n',0):,} | {p.get('n_fill',0):,} | {pct(p.get('fill_rate'))} | {f4(p.get('y_all'))} | {f4(p.get('y_fill'))} | {100*(p.get('adverse_vs_all') or float('nan')):.2f} | {pct(p.get('roi_fill_ceil'))} | {pct(p.get('roi_uncond_ceil'))} |")
    A("")
    # features
    D = R["feature_discovery"]
    A("## 6. Feature discovery — new candidate variables from local box/PBP tables")
    oos_max = max((c['n_dates'] for c in D['cells']), default=0)
    A(f"Invented and walk-forward-tested {D['n_features']} new candidate variables (NBA/coach-rotation, usage/opportunity, FG hidden luck, 3PA shot-diet, PBP corner/distance geometry, opponent matchup, rest/b2b; NHL SOG/points/minutes trend, finish luck, b2b). Strict prior dates (`< slate_date`); no Nov 28-29 2026; train ET dates Dec 3-12, expanding OOS Dec 13-26; OOS dates available = {oos_max} max (NBA 8 dates, NHL 4 dates; test window Dec 13-25 in panel_entries). Walk-forward logistic model = logit(mid) + feature(s), compared with raw Kalshi mid and B1_market_close (last pregame mid).")
    cbs = D['argument'].get('feature_join_coverage_by_sport', {})
    cov_nba = [f"{k}={pct(v,1)}" for k, v in cbs.items() if k.startswith('nba_')]
    cov_nhl = [f"{k}={pct(v,1)}" for k, v in cbs.items() if k.startswith('nhl_')]
    A(f"\nRows merged onto prop panel: {D['argument']['rows_merged']:,} (NBA={D['argument'].get('rows_by_sport',{}).get('NBA',0):,}, NHL={D['argument'].get('rows_by_sport',{}).get('NHL',0):,}); feature join coverage on matching-sport prop rows: NBA [" + ", ".join(cov_nba) + "]; NHL [" + ", ".join(cov_nhl) + "]."
      + (" Overall coverage across all prop rows: " + ", ".join(f"{k}={pct(v,1)}" for k, v in D["argument"]["feature_join_coverage"].items()) if not cbs else ""))
    A("\n| Cell | n_OOS | dates | model Brier | mid Brier | close Brier | delta vs mid | delta vs close | beats both | gid p (Brier) | BH q | Holm q | taker ROI/fill | taker fills | maker band ROI/fill | maker band fills |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    for c in sorted(D["cells"], key=lambda z: (z["sport"], z["scope"], z["feature"])):
        t = c.get("taker_ask") or {}
        m = c.get("maker_bid_band") or {}
        bp = c.get("brier_diff_gid", {}) or {}
        A(f"| {c['sport']} {c['feature']} ({c['scope']}) | {c['n_oos']:,} | {c['n_dates']} | {f4(c['brier_model'])} | {f4(c['brier_mid'])} | {f4(c['brier_close'])} | {f4(c['delta_brier_vs_mid'])} | {f4(c['delta_brier_vs_close'])} | {c['beats_both']} | {f4(bp.get('p_two'),3)} | {f4(c.get('bh_q_brier_gid'),3)} | {f4(c.get('holm_q_brier_gid'),3)} | {pct(t.get('roi_fill'))} | {t.get('n_fill','-')} | {pct(m.get('roi_fill'))} | {m.get('n_fill','-')} |")
    A(f"\nFeature multiplicity: {len(D['cells'])} feature cells; calibration beats-both (nominal) = {D['n_beats_both']}; beats-both with BH q<=0.05 = {D['n_beats_both_bh']}; any OOS taker ROI cell with gid/date CI LB>0 and n>=50 over >=15 dates = {D['n_roi_edge_pass']}; no feature model passes the EDGE or DEPLOYABLE FIX gate. Small-sample positive maker-band cells (NHL 85-95, 14-17 fills on 4 dates) are not edge candidates: proxy only, OOS dates < 15, and no clustered CI lower bound > 0.")
    A("")
    # gate
    A("## 7. Pass/Fail Gate")
    A("| Criterion | Result | Pass |")
    A("|---|---|---|")
    for g in R["gate"]:
        A(f"| {g['criterion']} | {g['result']} | {g['pass']} |")
    A("")
    A("## 8. Artifacts and hygiene")
    A("- Script: `research/freebuff_runs/fbq842_env_maker_contradiction_w5_vs_xres043.py`.")
    A("- Metrics JSON: `research/freebuff_runs/fbq842_env_maker_contradiction_w5_vs_xres043.json`.")
    A("- Report: `research/freebuff_runs/fbq842_env_maker_contradiction_w5_vs_xres043.md`.")
    A("- OOS predictions CSV: " + ("written (EDGE/DEPLOYABLE FIX)" if R["preds_written"] else "NOT written because verdict is neither EDGE nor DEPLOYABLE FIX"))
    A("- No intermediate raw prediction dumps created; no existing git-tracked study report overwritten; read-only parquet/jsonl inputs only; no SQLite opened/written; no bets/APIs/secrets/live wiring/git commit/push.")
    return "\n".join(L) + "\n"


def json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return str(o)


def write_preds(pe, ft, spec_cell, path):
    fmap = ft[["ticker", "side"] + list(spec_cell["features"])].drop_duplicates(["ticker", "side"])
    rows = pe[pe["market_type"].astype(str).str.startswith("prop") & pe["sport"].isin(["NBA", "NHL"])].copy()
    rows = rows.merge(fmap, on=["ticker", "side"], how="left")
    sub = rows[rows["sport"] == spec_cell["sport"]].copy()
    if spec_cell["scope"] == "85-95":
        sub = sub[(sub["ask"] >= 0.85) & (sub["ask"] < 0.95)].copy()
    oof = fit_predict_wf(sub, spec_cell["features"])
    if len(oof) == 0:
        return False
    out = pd.DataFrame({
        "p_model": oof["p_f"].astype(float),
        "p_market": oof["mid"].astype(float),
        "ask": oof["ask"].astype(float),
        "outcome": oof["hit"].astype(int),
        "et_date": oof["date_str"].astype(str),
        "game_id": oof["gid"].astype(str),
        "fold": oof["fold"].astype(str),
    })
    out.to_csv(path, index=False)
    return True


def main():
    rate_map, _ = load_fee_map()
    inv = build_inventory(rate_map)
    log("inventory done", inv["f3_quote_time_log_coverage"])
    f3 = build_f3_panel()
    log("f3 panel", len(f3), f3["slate_date"].nunique())
    s = prepare_shadow(rate_map)
    grid_s = run_shadow_grid(s, B=1000)
    log("shadow grid", len(grid_s))

    def sg(scope, side, fee, fr):
        return find_cell(grid_s, scope=scope, side=side, fee_mode=fee, fill_rule=fr)

    S = {
        "grid": grid_s,
        "w5": sg("85-95", "all", "fee0.0175", "fill_at_L"),
        "w5_series": sg("85-95", "all", "series", "fill_at_L"),
        "w5_q50": sg("85-95", "all", "series", "queue_haircut_50"),
        "w5_p1c": sg("85-95", "all", "series", "passive_1c_capped"),
        "w5_u1c": sg("85-95", "all", "series", "fill_at_L_plus_1c"),
        "xres": sg("all", "all", "fee0.0175", "fill_at_L"),
        "xres_p1c": sg("all", "all", "fee0.0175", "passive_1c_capped"),
    }
    S["n_bh_sig"] = int(sum(1 for c in grid_s if c.get("bh_q_roi_fill_date") is not None and c["bh_q_roi_fill_date"] <= 0.05))
    S["n_holm_sig"] = int(sum(1 for c in grid_s if c.get("holm_q_roi_fill_date") is not None and c["holm_q_roi_fill_date"] <= 0.05))
    S["n_roi_positive_sig"] = int(sum(1 for c in grid_s if (c.get("roi_fill") or 0) > 0 and c.get("ci_date") and
                                      c["ci_date"]["metrics"]["roi_fill"]["p_two"] is not None and
                                      c["ci_date"]["metrics"]["roi_fill"]["p_two"] <= 0.05))
    band_mask = ((s["L"] >= 0.85) & (s["L"] < 0.95)).to_numpy()
    sub_b = s[band_mask].reset_index(drop=True)
    bd1 = date_breakdown(sub_b, sub_b["L"], sub_b["fill_at_L"], np.full(len(sub_b), 0.0175), "shadow_85-95_0175")
    bd2 = date_breakdown(sub_b, sub_b["L"], sub_b["fill_at_L"], sub_b["rate_series"].to_numpy(float), "shadow_85-95_series")
    d1 = {r["date"]: r for r in bd1}
    d2 = {r["date"]: r for r in bd2}
    per_date = []
    for d in sorted(set(d1) | set(d2)):
        a, b = d1.get(d, {}), d2.get(d, {})
        per_date.append({"date": d, "n": a.get("n"), "n_fill": a.get("n_fill"),
                         "fill_rate": a.get("fill_rate"), "y_all": a.get("y_all"), "y_fill": a.get("y_fill"),
                         "AS_pp": a.get("AS_pp"),
                         "roi_fill_0175": a.get("roi_fill"), "roi_posted_0175": a.get("roi_posted"),
                         "roi_fill_series": b.get("roi_fill"), "roi_posted_series": b.get("roi_posted")})
    S["per_date"] = per_date
    # exact expected diffs vs W5 JSON and XRES report
    w5j = json.loads(W5_JSON.read_text())["all_85_95"]["L_bid"]["point"]
    S["w5_reproduction_check"] = {
        "n_fill": [S["w5"]["n_fill"], w5j["n_fill"]],
        "y_fill": [S["w5"]["y_fill"], w5j["y_fill"]],
        "AS_pp": [S["w5"]["AS_pp"], 100.0 * w5j["adverse_vs_all"]],
        "roi_fill": [S["w5"]["roi_fill"], w5j["roi_fill_ceil"]],
        "buy_all_roi": [S["w5"]["buy_all_roi"], w5j["roi_uncond_ceil"]],
    }
    S["xres_reproduction_check"] = {
        "shadow_all_bid_fill_rate": [S["xres"]["fill_rate"], 0.1261],
        "shadow_all_bid_y_fill": [S["xres"]["y_fill"], 0.5270],
        "shadow_all_bid_roi_fill": [S["xres"]["roi_fill"], -0.0097],
    }

    # F3 panel
    w5p = prepare_w5_f3(rate_map)
    grid_f3 = run_f3_grid(w5p, B=1000)
    log("f3 grid", len(grid_f3))

    def fg(scope, side, fee, fr, split="full", horizon="all"):
        return find_cell(grid_f3, scope=scope, side=side, fee_mode=fee, fill_rule=fr, split=split, horizon=horizon)

    f3_head = []
    f3_specs = [
        ("85-95_askband", "all", "series", "fill_bid", "full"),
        ("85-95_askband", "all", "fee0.0175", "fill_bid", "full"),
        ("85-95_askband", "all", "fee0", "fill_bid", "full"),
        ("85-90_askband", "all", "series", "fill_bid", "full"),
        ("90-95_askband", "all", "series", "fill_bid", "full"),
        ("85-95_askband", "all", "series", "fill_1c_capped", "full"),
        ("85-95_askband", "all", "series", "queue_haircut_50", "full"),
        ("85-95_askband", "all", "series", "fill_1c_uncapped", "full"),
        ("85-95_askband", "yes", "series", "fill_bid", "full"),
        ("85-95_askband", "no", "series", "fill_bid", "full"),
        ("85-95_askband", "all", "series", "fill_bid", "IS"),
        ("85-95_askband", "all", "series", "fill_bid", "OOS"),
        ("85-95_askband", "all", "fee0.0175", "fill_bid", "IS"),
        ("85-95_askband", "all", "fee0.0175", "fill_bid", "OOS"),
    ]
    for scope, side, fee, fr, split in f3_specs:
        c = fg(scope, side, fee, fr, split=split, horizon="all")
        if c:
            f3_head.append({"scope": scope, "side": side, "fee_mode": fee, "fill_rule": fr,
                            "split": split, "cell": c})
    horizon_rows = []
    for hz in [30, 60, 120]:
        c = fg("85-95_askband", "all", "series", "fill_bid", split="full", horizon=str(hz))
        if c:
            horizon_rows.append({"horizon": hz, "n": c["n"], "fill_rate": c["fill_rate"],
                                 "AS_pp": c["AS_pp"], "roi_fill": c["roi_fill"], "roi_posted": c["roi_posted"]})
    F3 = {"grid": grid_f3, "headline_rows": f3_head, "horizon_rows": horizon_rows,
          "n_bh_sig": int(sum(1 for c in grid_f3 if c.get("bh_q_roi_fill_date") is not None and c["bh_q_roi_fill_date"] <= 0.05)),
          "n_holm_sig": int(sum(1 for c in grid_f3 if c.get("holm_q_roi_fill_date") is not None and c["holm_q_roi_fill_date"] <= 0.05))}

    # XRES panel
    pe = prepare_panel_entries(rate_map)
    grid_x = run_panel_grid(pe, B=1000)
    log("xres panel grid", len(grid_x))

    def xg(scope, side, fee, fr):
        return find_cell(grid_x, scope=scope, side=side, fee_mode=fee, fill_rule=fr)

    x_head = []
    x_specs = [
        ("all_entries", "all", "fee0.0175", "fill_bid"),
        ("all_entries", "all", "fee0.0175", "fill_1c_capped"),
        ("model_positive", "all", "fee0.0175", "fill_bid"),
        ("model_positive", "all", "fee0.0175", "fill_1c_capped"),
        ("model_positive", "all", "series", "fill_bid"),
        ("mp_ask_85-95", "all", "series", "fill_bid"),
        ("mp_ask_85-95", "all", "fee0.0175", "fill_bid"),
        ("all_ask_85-95", "all", "series", "fill_bid"),
        ("all_ask_85-95", "all", "fee0.0175", "fill_bid"),
        ("all_ask_85-95", "all", "series", "fill_1c_capped"),
        ("mp_bid_85-95", "all", "series", "fill_bid"),
    ]
    for scope, side, fee, fr in x_specs:
        c = xg(scope, side, fee, fr)
        if c:
            x_head.append({"scope": scope, "side": side, "fee_mode": fee, "fill_rule": fr, "cell": c})
    X = {"grid": grid_x, "headline_rows": x_head,
         "n_bh_sig": int(sum(1 for c in grid_x if c.get("bh_q_roi_fill_date") is not None and c["bh_q_roi_fill_date"] <= 0.05)),
         "n_holm_sig": int(sum(1 for c in grid_x if c.get("holm_q_roi_fill_date") is not None and c["holm_q_roi_fill_date"] <= 0.05))}
    X["xres_reproduction_check"] = {
        "mp_all_bid_fill_rate": [xg("model_positive", "all", "fee0.0175", "fill_bid")["fill_rate"], 0.1128],
        "mp_all_bid_y_fill": [xg("model_positive", "all", "fee0.0175", "fill_bid")["y_fill"], 0.4483],
        "mp_all_bid_roi_fill": [xg("model_positive", "all", "fee0.0175", "fill_bid")["roi_fill"], -0.0367],
        "mp_all_bid1c_roi_fill": [xg("model_positive", "all", "fee0.0175", "fill_1c_capped")["roi_fill"], -0.0357],
    }

    # simulator guardrail
    sim = run_simulator_guardrail(SHADOW, w5p)
    log("simulator guardrail cells", len(sim["cells"]))

    # feature discovery
    ft, fcov = build_feature_table(f3)
    log("feature table", len(ft), fcov)
    feat = run_feature_discovery(pe, ft, B=1000)
    log("feature cells", len(feat["cells"]))
    feat["build_coverage"] = fcov

    # verdict / gate
    fc = feat["cells"]
    calib_wins = [c for c in fc if c.get("beats_both") and c.get("bh_q_brier_gid") is not None
                  and c["bh_q_brier_gid"] <= 0.05 and c.get("holm_q_brier_gid") is not None
                  and c["holm_q_brier_gid"] <= 0.05]
    edge_candidates = []
    best_roi_cell = None
    best_roi_val = -1e9
    for c in fc:
        t = c.get("taker_ask") or {}
        if t.get("roi_fill") is None:
            continue
        if t["roi_fill"] > best_roi_val:
            best_roi_val = t["roi_fill"]
            best_roi_cell = c
        ci_g = (t.get("ci_gid") or {}).get("metrics", {}).get("roi_fill", {}).get("ci")
        ci_d = (t.get("ci_date") or {}).get("metrics", {}).get("roi_fill", {}).get("ci")
        p_roi_g = (t.get("ci_gid") or {}).get("metrics", {}).get("roi_fill", {}).get("p_two")
        p_pl = t.get("placebo_p_two")
        ok = (t["roi_fill"] > 0 and t.get("n_fill", 0) >= 50 and c["n_dates"] >= 15 and
              ci_g and ci_g[0] is not None and ci_g[0] > 0 and ci_d and ci_d[0] is not None and ci_d[0] > 0 and
              p_roi_g is not None and p_roi_g <= 0.05 and c.get("holm_q_taker_roi_gid") is not None and
              c["holm_q_taker_roi_gid"] <= 0.05 and c.get("beats_both") and
              c.get("bh_q_brier_gid") is not None and c["bh_q_brier_gid"] <= 0.05 and
              c.get("holm_q_brier_gid") is not None and c["holm_q_brier_gid"] <= 0.05 and
              p_pl is not None and p_pl <= 0.05)
        if ok:
            edge_candidates.append(c)
    if edge_candidates:
        verdict = "EDGE"; edge = True; deploy = True
    elif calib_wins:
        verdict = "DEPLOYABLE FIX"; edge = False; deploy = True
    else:
        verdict = "NO EDGE"; edge = False; deploy = False
    feat["n_beats_both"] = int(sum(1 for c in fc if c.get("beats_both")))
    feat["n_beats_both_bh"] = int(len(calib_wins))
    feat["n_roi_edge_pass"] = int(len(edge_candidates))
    feat["best_taker_roi_cell"] = {
        "label": best_roi_cell["label"] if best_roi_cell else None,
        "roi_fill": best_roi_val if best_roi_cell else None,
        "n_fill": (best_roi_cell.get("taker_ask") or {}).get("n_fill") if best_roi_cell else None,
        "n_dates": best_roi_cell["n_dates"] if best_roi_cell else None,
    }
    S["n_public_win"] = None
    # verdict narrative
    w5c = S["w5"]; w5s = S["w5_series"]; xc = S["xres"]
    f3core = fg("85-95_askband", "all", "series", "fill_bid", split="full", horizon="all")
    f3oos = fg("85-95_askband", "all", "series", "fill_bid", split="OOS", horizon="all")
    xmp = xg("mp_ask_85-95", "all", "series", "fill_bid")
    proxy_label = ("PROXY ONLY: shadow_sim / maker_fill_simulator results use the 10-ET-date cache; "
                   "shadow_quotes.db is %s bytes; no maker-ROI claim is made." % inv["shadow_quotes_db_bytes"])
    strongest = ("W5-D27 +4.1% is real on its own identical rows: 85-95c bid band, join bid, 160 fills out of 1,730 "
                 "(fill 9.25%), y_fill 0.9313 vs y_all 0.9064, AS +2.49pp, ROI/fill +4.14% (fee .0175), date-clustered CI "
                 "[+2.31%, +6.58%] and game-clustered CI [+0.02%, +7.48%]. The 85-95c band looks like the only passive regime because "
                 "pooled XRES-043 mixes <50c legs (ROI/fill -6.93% at fee .0175, n=4,941).")
    reconciliation = ("The two verdicts are both right for their own universes and do not contradict: "
                      "(1) W5-D27 is a 10-ET-date, 1,730-posted/160-fill, near-tip (15-22.5m = 948/1,730 rows) quote-crossing proxy with pooled 0.0175 fee; "
                      "(2) XRES-043's NO EDGE is pooled across all price bands and uses the 18-date model-positive quote panel where the "
                      "85-95c subset is itself negative (ROI/fill %.2f%% series fee, n=%d, fills=%d, AS %.2fpp). "
                      "On the identical 9,989 shadow rows, band restriction is the main cause of the sign flip: <50c is the drag and "
                      "50-70/70-80 are also positive, so 85-95c is NOT uniquely safe. On the 19-date W5 F3 panel, the same 85-95c bid cell is "
                      "ROI/fill %.2f%% (series fee, n=%d, fills=%d, AS %.2fpp), and OOS (Dec13-26) is %.2f%%; the shadow +4.1%% does not replicate "
                      "outside the 10-date near-tip cache. Fee assumption is secondary (series-verified fee is 0 for NBA/NHL props, so W5's "
                      "pooled 0.0175 understates props ROI, but the sign of the F3 panel stays negative).") % (
        100 * (xmp["roi_fill"] if xmp else float("nan")), (xmp["n"] if xmp else 0), (xmp["n_fill"] if xmp else 0),
        (xmp["AS_pp"] if xmp else float("nan")), 100 * (f3core["roi_fill"] if f3core else float("nan")),
        (f3core["n"] if f3core else 0), (f3core["n_fill"] if f3core else 0), (f3core["AS_pp"] if f3core else float("nan")),
        100 * (f3oos["roi_fill"] if f3oos else float("nan")))
    key_numbers = ("W5 identical-row cell: n=%d, fills=%d, fill=%.2f%%, AS=%.2fpp, ROI/fill=%.2f%% (fee .0175), ROI/posted=%.2f%%, "
                   "date CI ROI/fill %s; series fee ROI/fill=%.2f%%, ROI/posted=%.2f%%, queue-haircut 50%% ROI/posted=%.2f%%. "
                   "XRES pooled shadow cell: ROI/fill=%.2f%%, ROI/posted=%.2f%%. F3 19-date 85-95c bid: n=%d, fills=%d, "
                   "fill=%.2f%%, AS=%.2fpp, ROI/fill=%.2f%%, date CI %s. Simulator guardrail on shadow 85-95c bid: ROI/fill=%.2f%%.") % (
        w5c["n"], w5c["n_fill"], 100 * w5c["fill_rate"], w5c["AS_pp"], 100 * w5c["roi_fill"], 100 * w5c["roi_posted"],
        ci_str(w5c, "roi_fill", "date"), 100 * w5s["roi_fill"], 100 * w5s["roi_posted"],
        100 * S["w5_q50"]["roi_posted"], 100 * xc["roi_fill"], 100 * xc["roi_posted"],
        f3core["n"], f3core["n_fill"], 100 * f3core["fill_rate"], f3core["AS_pp"], 100 * f3core["roi_fill"],
        ci_str(f3core, "roi_fill", "date"),
        100 * [c for c in sim["cells"] if c["name"] == "shadow_85-95_bid_fee0.0175"][0]["point"]["roi_fill_ceil"])
    confidence = ("moderate-high for NO EDGE on deployment; low on the narrow near-tip 15-45m passive-maker question because shadow_quotes.db is 0 bytes and the proxy has only 10 ET dates (<15 gate)" if verdict == "NO EDGE" else "reported by computed gate")
    preds_written = False
    result = {
        "study_id": "FBQ-842",
        "title": "W5-D27 vs XRES-043 maker contradiction reconciliation on identical rows",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": "research_only_read_only_inputs",
        "verdict": {"verdict": verdict, "edge": edge, "deployable_fix": deploy, "confidence": confidence,
                    "strongest_counterargument": strongest, "reconciliation_summary": reconciliation,
                    "key_numbers": key_numbers},
        "proxy_label": proxy_label,
        "inventory": inv,
        "definitions": {
            "shadow_band": "L=bid bands reproduce W5 counts; ask bands reported separately",
            "fees": "0, 0.0175, series-verified (quadratic props 0; NCAAB G/S/T 0.0175)",
            "fill_rules": "fill_at_L; fill_at_L_plus_1c (uncapped shadow column); passive_1c_capped = min(bid+1c,ask-1c); queue_haircut_50 = deterministic md5 50pct thinning of fill_at_L",
            "roi_fill": "sum(hit-L-fee)/sum(L+fee) on filled orders",
            "roi_posted": "sum(fill*(hit-L-fee))/sum(L+fee) over all posted orders",
            "AS": "E[hit|fill]-E[hit]",
            "bootstrap": "cluster percentile 95pct CI, B=1000, by ET date and game; BH+Holm per grid family",
            "placebo": "price-matched expected ROI at same price-cent strata; game-cluster-robust residual z and two-sided p",
            "cos064_haircut": "adverse-selection haircut 0.81-2.19pp by fill-rate bucket applied to report cells",
        },
        "shadow": S,
        "f3_panel": F3,
        "xres_panel": X,
        "simulator_guardrail": sim,
        "feature_discovery": feat,
        "gate": [],
        "preds_written": preds_written,
    }
    gate = []
    best_t = (best_roi_cell.get("taker_ask") or {}) if best_roi_cell else {}
    def ci_nested(bt, metric, tag):
        if not bt:
            return "-"
        ci = ((bt.get("ci_" + tag) or {}).get("metrics", {}).get(metric, {}) or {}).get("ci")
        return "-" if not ci else "[%.4f, %.4f]" % (ci[0], ci[1])
    sport_dates = {}
    for c in feat["cells"]:
        sport_dates[c["sport"]] = max(sport_dates.get(c["sport"], 0), c["n_dates"])
    gate.append({"criterion": "OOS fee-adjusted taker ROI at real asks > 0",
                 "result": f"best feature cell {best_roi_cell['label'] if best_roi_cell else '-'}: ROI/fill={pct(best_t.get('roi_fill'))}, fills={best_t.get('n_fill')}, OOS dates={best_roi_cell['n_dates'] if best_roi_cell else 0}",
                 "pass": bool(best_t.get("roi_fill") is not None and best_t.get("roi_fill") > 0 and best_t.get("n_fill", 0) >= 50 and best_roi_cell["n_dates"] >= 15)})
    gate.append({"criterion": "Game- and ET-date-clustered 95% CI lower bound > 0",
                 "result": f"best taker date CI {ci_nested(best_t,'roi_fill','date')}; gid CI {ci_nested(best_t,'roi_fill','gid')}",
                 "pass": False})
    gate.append({"criterion": "BH q<=0.05 and Holm <=0.05 across feature ROI cells",
                 "result": f"best taker ROI BH q={f4((best_roi_cell or {}).get('bh_q_taker_roi_gid'),3)}; any edge candidate={len(edge_candidates)}",
                 "pass": bool(len(edge_candidates) > 0)})
    gate.append({"criterion": "n>=50 bets over >=15 ET dates",
                 "result": f"OOS dates available max={max(sport_dates.values()) if sport_dates else 0} (" + ", ".join(f"{k}={v}" for k, v in sorted(sport_dates.items())) + f"); full F3 dates={inv['f3_quote_time_log_coverage']['n_dates']}",
                 "pass": False})
    gate.append({"criterion": "Model beats B1_market_close and Kalshi mid on Brier/log-loss (with BH/Holm)",
                 "result": f"beats-both nominal={feat['n_beats_both']}/{len(fc)}; beats-both with BH q<=0.05 & Holm={feat['n_beats_both_bh']}",
                 "pass": bool(len(calib_wins) > 0)})
    gate.append({"criterion": "Price-matched placebo passed for edge cell",
                 "result": f"best taker placebo p={f4(best_t.get('placebo_p_two'),3)}",
                 "pass": bool(best_t.get("placebo_p_two") is not None and best_t["placebo_p_two"] <= 0.05 and len(edge_candidates) > 0)})
    gate.append({"criterion": "No synthetic-ask / zero-vig rows; ET slate dates; proxy label respected",
                 "result": "translated_main_fair rows used=0; ET America/New_York; shadow_quotes.db 0 bytes => no maker-ROI claim",
                 "pass": True})
    result["gate"] = gate
    result["verdict"]["gate"] = gate
    # write preds only if EDGE/DEPLOYABLE FIX
    if verdict in ("EDGE", "DEPLOYABLE FIX") and (edge_candidates or calib_wins):
        chosen = edge_candidates[0] if edge_candidates else sorted(calib_wins, key=lambda c: c["delta_brier_vs_mid"])[0]
        preds_written = write_preds(pe, ft, chosen, OUT_PREDS)
        result["preds_written"] = preds_written
    # write outputs
    OUT_JSON.write_text(json.dumps(result, indent=1, default=json_default))
    OUT_MD.write_text(build_report(result))
    log("wrote", OUT_JSON, OUT_MD, "verdict", verdict, "json_bytes", OUT_JSON.stat().st_size)
    print(json.dumps({"verdict": verdict, "edge": edge, "deployable_fix": deploy,
                      "w5_roi_fill": S["w5"]["roi_fill"], "w5_series_roi_fill": S["w5"]["roi_fill"],
                      "shadow_all_roi_fill": S["xres"]["roi_fill"],
                      "f3_85_95_series_roi_fill": f3core["roi_fill"] if f3core else None,
                      "f3_85_95_series_n_fill": f3core["n_fill"] if f3core else None,
                      "feature_beats_both": feat["n_beats_both"], "feature_beats_both_bh": feat["n_beats_both_bh"]}, default=json_default))


if __name__ == "__main__":
    main()
